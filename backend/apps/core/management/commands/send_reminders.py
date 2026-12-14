from django.core.management.base import BaseCommand

from apps.core.services.reminders import run_reminders


class Command(BaseCommand):
    help = "Send due review and upcoming contest reminders to users who turned on email notices."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count what would be sent without sending email or creating notifications.",
        )

    def handle(self, *args, **options):
        result = run_reminders(dry_run=options["dry_run"])
        prefix = "dry run: " if options["dry_run"] else ""
        self.stdout.write(
            f"{prefix}checked {result['checked']} users, "
            f"review emails {result['review_emails']}, "
            f"contest emails {result['contest_emails']}"
        )
