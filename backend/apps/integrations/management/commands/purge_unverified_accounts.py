"""Delete Codeforces connections that were never verified.

Run this from cron or a task scheduler. The API also calls the same function
when the user opens the integrations page, so a stale row cannot stay forever.
"""
from django.core.management.base import BaseCommand

from apps.integrations.verification import purge_unverified_accounts


class Command(BaseCommand):
    help = "Delete Codeforces accounts that were never verified."

    def handle(self, *args, **options):
        count = purge_unverified_accounts()
        self.stdout.write(f"Removed {count} unverified account(s).")
