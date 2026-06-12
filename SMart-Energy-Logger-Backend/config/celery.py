import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.production')

app = Celery('smart_energy_logger')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Periodic tasks
app.conf.beat_schedule = {
    'check-low-credit-alerts': {
        'task': 'payments.tasks.check_low_credit_alerts',
        'schedule': crontab(minute='*/30'),  # Every 30 minutes
    },
    'disconnect-expired-meters': {
        'task': 'meters.tasks.disconnect_expired_meters',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    'generate-daily-reports': {
        'task': 'telemetry.tasks.generate_daily_reports',
        'schedule': crontab(hour=0, minute=0),  # Daily at midnight
    },
}