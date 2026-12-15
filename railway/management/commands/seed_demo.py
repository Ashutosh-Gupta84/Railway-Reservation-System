import datetime
import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from railway.models import Register


class Command(BaseCommand):
    help = "Create (or reset) the demo passenger and demo admin accounts."

    def handle(self, *args, **options):
        passenger_pwd = os.environ.get("DEMO_PASSWORD", "demo12345")
        admin_pwd = os.environ.get("DEMO_ADMIN_PASSWORD", "admin12345")

        user, _ = User.objects.get_or_create(
            username="demo", defaults={"first_name": "Demo", "last_name": "Passenger", "email": "demo@example.com"})
        user.set_password(passenger_pwd)
        user.save()
        Register.objects.get_or_create(user=user, defaults={
            "mobile": "9876543210", "add": "Bhopal", "dob": datetime.date(1999, 1, 1), "gender": "Male"})

        admin, _ = User.objects.get_or_create(
            username="admin", defaults={"first_name": "Demo", "last_name": "Admin", "email": "admin@example.com"})
        admin.is_staff = True
        admin.set_password(admin_pwd)
        admin.save()

        self.stdout.write(self.style.SUCCESS("Demo accounts ready: demo (passenger) and admin (admin)."))
