from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import Meter, MeterAlert, MeterEvent
from utils.notifications import send_device_offline_alert
import logging

logger = logging.getLogger(__name__)


@shared_task
def disconnect_expired_meters():
    """
    Disconnect meters that have exhausted their credit.
    Runs every 5 minutes.
    """
    meters_to_disconnect = Meter.objects.filter(
        billing_mode__in=['ENERGY', 'TIME'],
        credit_balance__lte=0,
        load_connected=True,
        status='ACTIVE'
    )
    
    count = 0
    for meter in meters_to_disconnect:
        meter.disconnect_load()
        
        # Create event
        MeterEvent.objects.create(
            meter=meter,
            event_type='CREDIT_EXHAUSTED',
            description='Load automatically disconnected due to insufficient credit'
        )
        
        # Create alert
        MeterAlert.objects.create(
            meter=meter,
            alert_type='NO_CREDIT',
            severity='CRITICAL',
            message='Your credit balance is zero. Please recharge to continue using energy.'
        )
        
        count += 1
        logger.info(f"Disconnected meter {meter.serial_number} due to zero credit")
    
    logger.info(f"Disconnected {count} meters with zero credit")
    return count


@shared_task
def check_offline_devices():
    """
    Check for devices that haven't been seen for more than 15 minutes.
    Create alerts for offline devices.
    """
    threshold_time = timezone.now() - timedelta(minutes=15)
    
    offline_meters = Meter.objects.filter(
        last_seen__lt=threshold_time,
        is_connected=True,
        status='ACTIVE'
    )
    
    count = 0
    for meter in offline_meters:
        meter.is_connected = False
        meter.save(update_fields=['is_connected'])
        
        # Check if alert already exists
        existing_alert = MeterAlert.objects.filter(
            meter=meter,
            alert_type='DEVICE_OFFLINE',
            is_resolved=False
        ).exists()
        
        if not existing_alert:
            # Create alert
            alert = MeterAlert.objects.create(
                meter=meter,
                alert_type='DEVICE_OFFLINE',
                severity='WARNING',
                message=f'Device {meter.serial_number} has been offline for more than 15 minutes.'
            )
            
            # Send notification
            try:
                send_device_offline_alert(meter.user, meter)
            except Exception as e:
                logger.error(f"Failed to send offline alert: {str(e)}")
            
            count += 1
            logger.warning(f"Device {meter.serial_number} marked as offline")
    
    logger.info(f"Found {count} new offline devices")
    return count


@shared_task
def update_meter_usage():
    """
    Update meter usage statistics.
    This can be used for periodic aggregation or cleanup tasks.
    """
    # Placeholder for future usage tracking logic
    pass