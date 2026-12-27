import datetime
import io

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FareQuote, Passenger, Register, Ticket, Train

# A travel date that is always in the future, so booking tests keep working.
SOON = timezone.localdate() + datetime.timedelta(days=30)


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
        self.assertEqual(Train.objects.count(), 3)
        train = Train.objects.get(train_no=59390)
        self.assertEqual(train.route_set.count(), 5)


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
        self.train = Train.objects.get(train_no=59390)
        self.date = SOON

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
        self.assertEqual(self.train.seats_available(SOON + datetime.timedelta(days=1)), self.train.total_seats)

    def test_booking_is_refused_when_train_is_full(self):
        self.train.total_seats = 1
        self.train.save()
        self.add_passenger()
        search = FareQuote.objects.create(fare=300, train_name="search", date3=self.date)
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
        self.date = SOON
        self.train = Train.objects.get(pk=1)
        self.owner = self.make_customer("owner")
        self.other = self.make_customer("other")
        self.passenger = Passenger.objects.create(user=self.owner, train=self.train, name="Owner", age=30,
                                                  gender="Female", route="A to B", fare=300, date1=self.date,
                                                  status="set")
        self.ticket = Ticket.objects.create(user=self.owner, passenger=self.passenger, route="A to B",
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
        self.assertEqual(self.client.post(reverse("delete", args=[self.train.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("delete_user", args=[self.owner.user.pk])).status_code, 403)
        self.assertTrue(Train.objects.filter(pk=self.train.pk).exists())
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
        self.assertEqual(self.client.post(reverse("delete_my_booking", args=[self.passenger.pk])).status_code, 404)
        self.assertTrue(Passenger.objects.filter(pk=self.passenger.pk).exists())

    def test_booking_without_a_search_goes_back_to_search(self):
        self.client.login(username="owner", password="Secret#123")
        url = reverse("book_detail", args=[9999, self.train.pk, "A to B"])
        response = self.client.post(url, {"name": "X", "age": 20, "gender": "Male"})
        self.assertRedirects(response, reverse("search_train"), fetch_redirect_response=False)


class FixesTests(TestCase):
    """Bugs found in the code cleanup, kept fixed."""
    fixtures = ["sample_trains"]

    def setUp(self):
        self.train = Train.objects.get(pk=1)
        user = User.objects.create_user(username="rider", password="Secret#123")
        self.rider = Register.objects.create(user=user, mobile="9000000000", gender="Male")
        self.staff = User.objects.create_user(username="boss", password="Secret#123", is_staff=True)

    def test_deletes_only_accept_post(self):
        self.client.login(username="boss", password="Secret#123")
        for name in ["delete", "delete_route", "delete_user", "deletebooking"]:
            with self.subTest(url=name):
                self.assertEqual(self.client.get(reverse(name, args=[1])).status_code, 405)
        self.assertTrue(Train.objects.filter(pk=1).exists())

    def test_staff_delete_redirects_back_to_the_list_with_a_message(self):
        self.client.login(username="boss", password="Secret#123")
        response = self.client.post(reverse("delete", args=[self.train.pk]), follow=True)
        self.assertRedirects(response, reverse("view_train"))
        self.assertContains(response, "Train deleted")
        self.assertFalse(Train.objects.filter(pk=self.train.pk).exists())

    def test_staff_cannot_delete_another_staff_account(self):
        self.client.login(username="boss", password="Secret#123")
        other = User.objects.create_user(username="boss2", password="Secret#123", is_staff=True)
        self.assertEqual(self.client.post(reverse("delete_user", args=[other.pk])).status_code, 404)

    def test_editing_a_train_saves_its_travel_time(self):
        self.client.login(username="boss", password="Secret#123")
        form = {"busname": "Express", "bus_no": 12345, "fcity": "Bhopal", "tcity": "Indore",
                "dtime": "06:00", "atime": "11:30", "ttime": "5h 30m", "dis": 190}
        self.client.post(reverse("edittrain", args=[self.train.pk]), form)
        self.train.refresh_from_db()
        self.assertEqual(self.train.travel_time, "5h 30m")
        self.assertEqual(self.train.trainname, "Express")

    def test_register_with_a_taken_username_shows_a_message(self):
        form = {"uname": "Rider", "fname": "R", "lname": "S", "email": "", "add": "Bhopal",
                "mobile": "9000000001", "male": "Male", "birth": "2000-01-01", "pwd": "Secret#123"}
        response = self.client.post(reverse("register_customer"), form)
        self.assertContains(response, "already taken")
        self.assertEqual(User.objects.filter(username__iexact="rider").count(), 1)

    def test_register_then_login(self):
        form = {"uname": "newbie", "fname": "N", "lname": "B", "email": "", "add": "Bhopal",
                "mobile": "9000000002", "male": "Female", "birth": "2000-01-01", "pwd": "Secret#123"}
        response = self.client.post(reverse("register_customer"), form)
        self.assertRedirects(response, reverse("login_customer"), fetch_redirect_response=False)
        self.assertTrue(Register.objects.filter(user__username="newbie").exists())

    def test_login_sends_each_user_to_the_right_dashboard(self):
        response = self.client.post(reverse("login_customer"), {"uname": "rider", "pwd": "Secret#123"})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.client.logout()
        response = self.client.post(reverse("login_customer"), {"uname": "boss", "pwd": "Secret#123"})
        self.assertRedirects(response, reverse("admindashboard"), fetch_redirect_response=False)

    def test_wrong_password_shows_an_error(self):
        response = self.client.post(reverse("login_customer"), {"uname": "rider", "pwd": "nope"})
        self.assertContains(response, "Incorrect username or password")

    def test_search_with_unknown_stops_shows_no_trains(self):
        self.client.login(username="rider", password="Secret#123")
        response = self.client.post(reverse("search_train"), {"fcity": "Nowhere", "tcity": "Elsewhere",
                                                              "date": SOON.isoformat()})
        self.assertContains(response, "No direct trains")

    def test_search_links_to_its_own_fare_quote(self):
        self.client.login(username="rider", password="Secret#123")
        FareQuote.objects.create(fare=1, train_name="old", date3=datetime.date(2026, 1, 1)).delete()
        response = self.client.post(reverse("search_train"), {"fcity": "Bhopal", "tcity": "Indore",
                                                              "date": SOON.isoformat()})
        quote = FareQuote.objects.latest("id")
        self.assertEqual(response.context["quote_id"], quote.id)
        self.assertGreater(quote.fare, 0)

    def test_removing_a_passenger_returns_to_the_same_booking(self):
        self.client.login(username="rider", password="Secret#123")
        quote = FareQuote.objects.create(fare=250, train_name="search", date3=SOON)
        booking = reverse("book_detail", args=[quote.id, self.train.pk, "Bhopal to Indore"])
        self.client.post(booking, {"name": "Asha", "age": 30, "gender": "Female"})
        passenger = Passenger.objects.get(name="Asha")
        self.assertEqual(Ticket.objects.get(passenger=passenger).fare, 250)
        url = reverse("delete_passenger", args=[passenger.pk, quote.id, self.train.pk, "Bhopal to Indore"])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), booking, fetch_redirect_response=False)
        self.assertFalse(Passenger.objects.filter(pk=passenger.pk).exists())

    def test_invalid_age_is_refused(self):
        self.client.login(username="rider", password="Secret#123")
        quote = FareQuote.objects.create(fare=250, train_name="search", date3=SOON)
        booking = reverse("book_detail", args=[quote.id, self.train.pk, "Bhopal to Indore"])
        self.client.post(booking, {"name": "Asha", "age": "abc", "gender": "Female"})
        self.assertFalse(Passenger.objects.exists())

    def test_payment_confirms_pending_tickets(self):
        self.client.login(username="rider", password="Secret#123")
        Passenger.objects.create(user=self.rider, train=self.train, name="A", age=30, fare=200,
                                 date1=SOON)
        page = self.client.get(reverse("card_detail"))
        self.assertEqual(page.context["total"], 200)
        response = self.client.post(reverse("card_detail"))
        self.assertRedirects(response, reverse("my_booking"), fetch_redirect_response=False)
        self.assertEqual(Passenger.objects.get(name="A").status, "set")

    def test_customer_can_cancel_their_booking(self):
        self.client.login(username="rider", password="Secret#123")
        passenger = Passenger.objects.create(user=self.rider, train=self.train, name="A", age=30, fare=200)
        response = self.client.post(reverse("delete_my_booking", args=[passenger.pk]), follow=True)
        self.assertContains(response, "Booking cancelled")
        self.assertFalse(Passenger.objects.filter(pk=passenger.pk).exists())


class TravelDateTests(TestCase):
    """Searches and bookings must be for today or a later date."""
    fixtures = ["sample_trains"]

    def setUp(self):
        user = User.objects.create_user(username="meera", password="Secret#123")
        Register.objects.create(user=user, mobile="9111111111", gender="Female")
        self.client.login(username="meera", password="Secret#123")
        self.train = Train.objects.get(pk=1)

    def search(self, date):
        return self.client.post(reverse("search_train"), {"fcity": "Bhopal", "tcity": "Indore", "date": date})

    def test_search_for_a_past_date_is_refused(self):
        yesterday = timezone.localdate() - datetime.timedelta(days=1)
        response = self.search(yesterday.isoformat())
        self.assertContains(response, "Tickets can&#x27;t be booked for past dates")
        self.assertFalse(FareQuote.objects.exists())

    def test_search_for_today_is_allowed(self):
        response = self.search(timezone.localdate().isoformat())
        self.assertTrue(response.context["searched"])
        self.assertEqual(FareQuote.objects.get().date3, timezone.localdate())

    def test_empty_or_invalid_date_shows_a_message_instead_of_crashing(self):
        for value in ["", "not-a-date", "2026-02-30"]:
            response = self.search(value)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Please choose a travel date.")
        self.assertFalse(FareQuote.objects.exists())

    def test_date_picker_starts_at_today(self):
        response = self.client.get(reverse("search_train"))
        self.assertContains(response, f'min="{timezone.localdate().isoformat()}"')

    def test_booking_for_a_past_date_is_refused(self):
        past = FareQuote.objects.create(fare=300, train_name="search", date3=datetime.date(2020, 1, 1))
        url = reverse("book_detail", args=[past.id, self.train.id, "Bhopal to Indore"])
        response = self.client.post(url, {"name": "Old", "age": 30, "gender": "Male"})
        self.assertRedirects(response, reverse("search_train"), fetch_redirect_response=False)
        self.assertFalse(Passenger.objects.exists())
