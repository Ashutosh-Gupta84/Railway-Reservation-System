from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Add_Train, Register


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
