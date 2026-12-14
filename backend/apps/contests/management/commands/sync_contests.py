"""Refresh the shared list of upcoming Codeforces contests."""
from django.core.management.base import BaseCommand, CommandError

from apps.contests.upcoming import sync_upcoming_contests
from apps.integrations.codeforces import CodeforcesError


class Command(BaseCommand):
    help = "Sync upcoming Codeforces contests. Runs at most once per interval."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Ignore the 12-hour guard.")

    def handle(self, *args, **options):
        try:
            result = sync_upcoming_contests(force=options["force"])
        except CodeforcesError as exc:
            raise CommandError(f"Codeforces did not answer: {exc}") from exc
        if result["skipped"]:
            self.stdout.write("Contest list is fresh. Nothing to do.")
        else:
            self.stdout.write(f"Synced {result['synced']} upcoming contest(s).")
