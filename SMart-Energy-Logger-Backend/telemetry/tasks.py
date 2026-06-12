from celery import shared_task
from django.utils import timezone
from django.db.models import Avg, Max, Min, Sum, Count
from datetime import timedelta
from .models import TelemetryData, TelemetryAggregate
from meters.models import Meter
import logging

logger = logging.getLogger(__name__)


@shared_task
def generate_hourly_aggregates():
    """Generate hourly aggregates for all meters"""
    now = timezone.now()
    hour_ago = now - timedelta(hours=1)
    
    meters = Meter.objects.filter(status='ACTIVE')
    count = 0
    
    for meter in meters:
        # Check if aggregate already exists
        if TelemetryAggregate.objects.filter(
            meter=meter,
            period='HOURLY',
            period_start=hour_ago.replace(minute=0, second=0, microsecond=0)
        ).exists():
            continue
        
        # Get telemetry data for the hour
        telemetry = TelemetryData.objects.filter(
            meter=meter,
            server_timestamp__gte=hour_ago,
            server_timestamp__lt=now
        )
        
        if not telemetry.exists():
            continue
        
        # Calculate aggregates
        stats = telemetry.aggregate(
            avg_voltage=Avg('voltage'),
            avg_current=Avg('current'),
            avg_power=Avg('power'),
            total_energy=Sum('energy'),
            max_power=Max('power'),
            min_voltage=Min('voltage'),
            max_voltage=Max('voltage'),
            avg_temperature=Avg('temperature'),
            avg_humidity=Avg('humidity'),
            sample_count=Count('id')
        )
        
        # Create aggregate
        TelemetryAggregate.objects.create(
            meter=meter,
            period='HOURLY',
            avg_voltage=stats['avg_voltage'] or 0,
            avg_current=stats['avg_current'] or 0,
            avg_power=stats['avg_power'] or 0,
            total_energy=stats['total_energy'] or 0,
            max_power=stats['max_power'] or 0,
            min_voltage=stats['min_voltage'] or 0,
            max_voltage=stats['max_voltage'] or 0,
            avg_temperature=stats['avg_temperature'],
            avg_humidity=stats['avg_humidity'],
            sample_count=stats['sample_count'],
            period_start=hour_ago.replace(minute=0, second=0, microsecond=0),
            period_end=now
        )
        
        count += 1
    
    logger.info(f"Generated {count} hourly aggregates")
    return count


@shared_task
def generate_daily_aggregates():
    """Generate daily aggregates for all meters"""
    now = timezone.now()
    yesterday = now - timedelta(days=1)
    
    meters = Meter.objects.filter(status='ACTIVE')
    count = 0
    
    for meter in meters:
        # Check if aggregate already exists
        if TelemetryAggregate.objects.filter(
            meter=meter,
            period='DAILY',
            period_start=yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
        ).exists():
            continue
        
        # Get telemetry data for the day
        telemetry = TelemetryData.objects.filter(
            meter=meter,
            server_timestamp__gte=yesterday.replace(hour=0, minute=0, second=0, microsecond=0),
            server_timestamp__lt=now.replace(hour=0, minute=0, second=0, microsecond=0)
        )
        
        if not telemetry.exists():
            continue
        
        # Calculate aggregates
        stats = telemetry.aggregate(
            avg_voltage=Avg('voltage'),
            avg_current=Avg('current'),
            avg_power=Avg('power'),
            total_energy=Sum('energy'),
            max_power=Max('power'),
            min_voltage=Min('voltage'),
            max_voltage=Max('voltage'),
            avg_temperature=Avg('temperature'),
            avg_humidity=Avg('humidity'),
            sample_count=Count('id')
        )
        
        # Create aggregate
        TelemetryAggregate.objects.create(
            meter=meter,
            period='DAILY',
            avg_voltage=stats['avg_voltage'] or 0,
            avg_current=stats['avg_current'] or 0,
            avg_power=stats['avg_power'] or 0,
            total_energy=stats['total_energy'] or 0,
            max_power=stats['max_power'] or 0,
            min_voltage=stats['min_voltage'] or 0,
            max_voltage=stats['max_voltage'] or 0,
            avg_temperature=stats['avg_temperature'],
            avg_humidity=stats['avg_humidity'],
            sample_count=stats['sample_count'],
            period_start=yesterday.replace(hour=0, minute=0, second=0, microsecond=0),
            period_end=now.replace(hour=0, minute=0, second=0, microsecond=0)
        )
        
        count += 1
    
    logger.info(f"Generated {count} daily aggregates")
    return count


@shared_task
def cleanup_old_telemetry():
    """Delete telemetry data older than 90 days"""
    cutoff_date = timezone.now() - timedelta(days=90)
    
    deleted_count = TelemetryData.objects.filter(
        server_timestamp__lt=cutoff_date
    ).delete()[0]
    
    logger.info(f"Deleted {deleted_count} old telemetry records")
    return deleted_count


@shared_task
def generate_daily_reports():
    """Generate daily usage reports for all users"""
    # This can be expanded to generate PDF reports
    from payments.tasks import check_low_credit_alerts
    check_low_credit_alerts.delay()
    
    logger.info("Daily reports generation completed")