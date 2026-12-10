import datetime
import io

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Add_Train, Asehi, Book_ticket, Passenger, Register


class PublicPagesTests(TestCase):
    def test_public_pages_load(self):
        for name in ["nav", "about", "contact", "login_customer", "register_customer"]:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class LoginRequiredTests(TestCase):
    def test_protected_pages_redirect_to_login(self):
        for name in ["dashboard", "search_train", "my_booking", "view_train"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertRedirects(response, reverse("login_customer"), fetch_redirect_response=False)


class SampleDataTests(TestCase):
    fixtures = ["sample_trains"]

    def test_fixture_loads_trains_and_routes(self):
        self.assertEqual(Add_Train.objects.count(), 3)
        train = Add_Train.objects.get(train_no=59390)
        self.assertEqual(train.add_route_set.count(), 5)


class LoginTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(username="ravi", password="Secret#123", first_name="Ravi")
        Register.objects.create(user=user, mobile="9999999999", gender="Male")

    def test_customer_can_log_in_and_open_dashboard(self):
        self.assertTrue(self.client.login(username="ravi", password="Secret#123"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)


class SeatAvailabilityTests(TestCase):
    fixtures = ["sample_trains"]

    def setUp(self):
        user = User.objects.create_user(username="asha", password="Secret#123", first_name="Asha")
        self.register = Register.objects.create(user=user, mobile="8888888888", gender="Female")
        self.train = Add_Train.objects.get(train_no=59390)
        self.date = datetime.date(2026, 12, 25)

    def add_passenger(self, date=None):
        return Passenger.objects.create(user=self.register, train=self.train, name="P", age=30,
                                        gender="Female", route="Bhopal to Indore", fare=300,
                                        date1=date or self.date)

    def test_new_train_has_all_seats_free(self):
        self.assertEqual(self.train.seats_available(self.date), self.train.total_seats)

    def test_booking_reduces_available_seats_for_that_date_only(self):
        self.add_passenger()
        self.add_passenger()
        self.assertEqual(self.train.seats_available(self.date), self.train.total_seats - 2)
        self.assertEqual(self.train.seats_available(datetime.date(2026, 12, 26)), self.train.total_seats)

    def test_booking_is_refused_when_train_is_full(self):
        self.train.total_seats = 1
        self.train.save()
        self.add_passenger()
        search = Asehi.objects.create(fare=300, train_name="search", date3=self.date)
        self.client.login(username="asha", password="Secret#123")
        url = reverse("book_detail", args=[search.id, self.train.id, "Bhopal to Indore"])
        self.client.post(url, {"name": "Late", "age": 40, "gender": "Male"})
        self.assertEqual(Passenger.objects.filter(train=self.train, date1=self.date).count(), 1)


class CleanUrlTests(TestCase):
    def test_booking_urls_are_readable(self):
        self.assertEqual(reverse("book_detail", args=[3, 1, "Bhopal to Indore"]),
                         "/book_detail/3/1/Bhopal%20to%20Indore/")
        self.assertEqual(reverse("view_ticket", args=[5]), "/view_ticket/5/")


class DemoAccountsTests(TestCase):
    def test_seed_demo_creates_passenger_and_admin(self):
        call_command("seed_demo", stdout=io.StringIO())
        call_command("seed_demo", stdout=io.StringIO())  # safe to run twice
        self.assertTrue(self.client.login(username="demo", password="demo12345"))
        self.assertTrue(Register.objects.filter(user__username="demo").exists())
        self.assertTrue(User.objects.get(username="admin").is_staff)
        self.assertEqual(Register.objects.filter(user__username="demo").count(), 1)

    def test_demo_hint_only_in_demo_mode(self):
        url = reverse("login_customer")
        self.assertNotContains(self.client.get(url), "Demo accounts")
        with self.settings(DEMO_MODE=True):
            self.assertContains(self.client.get(url), "Demo accounts")


class AccessControlTests(TestCase):
    fixtures = ["sample_trains"]

    ADMIN_PAGES = [("admindashboard", []), ("add_train", []), ("add_route", []), ("view_train", []),
                   ("availableroute", []), ("viewbookings", []), ("view_regusers", []),
                   ("edittrain", [1]), ("editroute", [1]), ("change_image", [1])]

    def setUp(self):
        self.date = datetime.date(2026, 12, 25)
        self.train = Add_Train.objects.get(pk=1)
        self.owner = self.make_customer("owner")
        self.other = self.make_customer("other")
        self.passenger = Passenger.objects.create(user=self.owner, train=self.train, name="Owner", age=30,
                                                  gender="Female", route="A to B", fare=300, date1=self.date,
                                                  status="set")
        self.ticket = Book_ticket.objects.create(user=self.owner, passenger=self.passenger, route="A to B",
                                                 fare=300, date2=self.date)

    def make_customer(self, name):
        user = User.objects.create_user(username=name, password="Secret#123")
        return Register.objects.create(user=user, mobile="9000000000", gender="Female")

    def test_customers_cannot_open_admin_pages(self):
        self.client.login(username="other", password="Secret#123")
        for name, args in self.ADMIN_PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 403)

    def test_no_access_page_keeps_the_passenger_navbar(self):
        self.client.login(username="other", password="Secret#123")
        response = self.client.get(reverse("viewbookings"))
        self.assertContains(response, "have access to this page", status_code=403)
        self.assertContains(response, "Search trains", status_code=403)

    def test_customers_cannot_delete_trains_or_users(self):
        self.client.login(username="other", password="Secret#123")
        self.assertEqual(self.client.get(reverse("delete", args=[self.train.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("delete_user", args=[self.owner.user.pk])).status_code, 403)
        self.assertTrue(Add_Train.objects.filter(pk=self.train.pk).exists())
        self.assertTrue(User.objects.filter(username="owner").exists())

    def test_logged_out_visitors_are_sent_to_login(self):
        response = self.client.get(reverse("add_route"))
        self.assertRedirects(response, reverse("login_customer"), fetch_redirect_response=False)

    def test_staff_can_open_admin_pages(self):
        User.objects.create_user(username="boss", password="Secret#123", is_staff=True)
        self.client.login(username="boss", password="Secret#123")
        for name, args in self.ADMIN_PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)

    def test_owner_sees_their_own_ticket(self):
        self.client.login(username="owner", password="Secret#123")
        response = self.client.get(reverse("view_ticket", args=[self.passenger.pk]))
        self.assertContains(response, "Owner")

    def test_other_customers_cannot_view_or_cancel_a_ticket(self):
        self.client.login(username="other", password="Secret#123")
        self.assertEqual(self.client.get(reverse("view_ticket", args=[self.passenger.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("delte_my_booking", args=[self.passenger.pk])).status_code, 404)
        self.assertTrue(Passenger.objects.filter(pk=self.passenger.pk).exists())

    def test_booking_without_a_search_goes_back_to_search(self):
        self.client.login(username="owner", password="Secret#123")
        url = reverse("book_detail", args=[9999, self.train.pk, "A to B"])
        response = self.client.post(url, {"name": "X", "age": 20, "gender": "Male"})
        self.assertRedirects(response, reverse("search_train"), fetch_redirect_response=False)
