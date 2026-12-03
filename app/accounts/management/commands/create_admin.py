
import os

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from app.accounts.models import Profile


class Command(BaseCommand):
    help = "Create the first VoteHub administrator account"

    def handle(self, *args, **options):
        User = get_user_model()

        if Profile.objects.filter(role="admin").exists():
            self.stdout.write("An administrator already exists.")
            return

        username = os.environ.get("VOTEHUB_ADMIN_USERNAME")
        email = os.environ.get("VOTEHUB_ADMIN_EMAIL")
        password = os.environ.get("VOTEHUB_ADMIN_PASSWORD")

        if not username or not email or not password:
            raise CommandError(
                "Set VOTEHUB_ADMIN_USERNAME, "
                "VOTEHUB_ADMIN_EMAIL, and VOTEHUB_ADMIN_PASSWORD."
            )

        if User.objects.filter(username=username).exists():
            raise CommandError("Username already exists.")

        if User.objects.filter(email=email).exists():
            raise CommandError("Email already exists.")

        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError("; ".join(error.messages))

        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                is_staff=True,
                is_superuser=False,
            )

            Profile.objects.update_or_create(
                user=user,
                defaults={"role": "admin"},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Admin account '{username}' created successfully!"
            )
        )
