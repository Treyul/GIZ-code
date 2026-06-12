from django.core.management.base import BaseCommand
from payments.tasks import check_pending_payments


class Command(BaseCommand):
    help = 'Check and update pending payments'
    
    def handle(self, *args, **options):
        self.stdout.write('Checking pending payments...')
        count = check_pending_payments()
        self.stdout.write(
            self.style.SUCCESS(f'Checked {count} pending payments')
        )