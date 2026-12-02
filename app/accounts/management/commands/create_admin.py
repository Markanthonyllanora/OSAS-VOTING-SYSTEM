
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from app.accounts.models import Profile

User = get_user_model()


class Command(BaseCommand):
    help = "Create the single OSAS Admin account."

    @transaction.atomic
    def handle(self, *args, **options):
        id_number = os.environ.get("OSAS_ADMIN_ID_NUMBER")
        password = os.environ.get("OSAS_ADMIN_PASSWORD")

        if not id_number or not password:
            raise CommandError(
                "Set OSAS_ADMIN_ID_NUMBER and OSAS_ADMIN_PASSWORD first."
            )

        existing_admin = (
            User.objects.filter(is_superuser=True).exists()
            or Profile.objects.filter(role="admin").exists()
        )

        if existing_admin:
            raise CommandError(
                "An Admin account already exists. No new account created."
            )

        if User.objects.filter(username=id_number).exists():
            raise CommandError("That ID Number is already in use.")

        validate_password(password)

        user = User.objects.create_superuser(
            username=id_number,
            password=password,
        )

        Profile.objects.create(
            user=user,
            role="admin",
        )

        self.stdout.write(
            self.style.SUCCESS("OSAS Admin account created successfully.")
        )
