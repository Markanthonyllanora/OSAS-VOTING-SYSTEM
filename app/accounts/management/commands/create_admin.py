
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from getpass import getpass

from app.accounts.models import Profile


class Command(BaseCommand):
    help = "Create the first VoteHub administrator account"

    def handle(self, *args, **options):

        User = get_user_model()

        # Check if an administrator already exists
        if Profile.objects.filter(role="admin").exists():
            raise CommandError(
                "An administrator account already exists."
            )

        self.stdout.write("=== VoteHub Admin Account Setup ===")

        username = input("Admin Username: ").strip()
        email = input("Admin Email: ").strip()

        if not username or not email:
            raise CommandError("Username and email are required.")

        if User.objects.filter(username=username).exists():
            raise CommandError("Username already exists.")

        if User.objects.filter(email=email).exists():
            raise CommandError("Email already exists.")

        password = getpass("Admin Password: ")
        confirm_password = getpass("Confirm Password: ")

        if password != confirm_password:
            raise CommandError("Passwords do not match.")

        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError("; ".join(error.messages))

        with transaction.atomic():

            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            user.is_staff = True
            user.is_superuser = False
            user.save()

            profile, created = Profile.objects.get_or_create(
                user=user
            )

            profile.role = "admin"
            profile.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Admin account '{username}' created successfully!"
            )
        )
