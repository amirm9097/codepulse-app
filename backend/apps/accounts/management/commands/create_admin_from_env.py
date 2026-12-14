import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    """Create or update the control-center owner from environment variables.

    Reads ADMIN_EMAIL and ADMIN_PASSWORD. Safe to run on every deploy: it does
    nothing when the email or the password is missing.
    """

    help = "Create or update a superuser from ADMIN_EMAIL and ADMIN_PASSWORD."

    def handle(self, *args, **options):
        email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if not email or not password:
            self.stdout.write("ADMIN_EMAIL or ADMIN_PASSWORD is not set. Nothing to do.")
            return
        user, created = User.objects.get_or_create(
            email=email,
            defaults={"username": email.split("@")[0][:150]},
        )
        if created:
            user.set_password(password)
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        if not user.has_usable_password():
            user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Admin account is ready: {email}"))
