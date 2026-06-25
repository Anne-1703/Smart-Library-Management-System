from django.core.management.base import BaseCommand
from app.utils import send_due_date_reminders


class Command(BaseCommand):
    help = "Sends due-date reminder notifications/emails for books due in 2 days. Schedule this daily via cron."

    def handle(self, *args, **options):
        count = send_due_date_reminders()
        self.stdout.write(self.style.SUCCESS(f"Sent {count} due-date reminder(s)."))
