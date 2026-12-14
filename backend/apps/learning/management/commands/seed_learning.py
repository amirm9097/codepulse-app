from django.core.management.base import BaseCommand

from apps.learning.services import sync_content


class Command(BaseCommand):
    help = "Create or update the built-in learning paths and topics."

    def handle(self, *args, **options):
        count = sync_content()
        self.stdout.write(self.style.SUCCESS(f"Learning content ready: {count} topics."))
