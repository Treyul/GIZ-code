from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import Payment
from meters.models import Meter, MeterAlert
from utils.notifications import send_low_credit_alert
import logging

logger = logging.getLogger(__name__)


@shared_task
def check_low_credit_alerts():
    """
    Check for meters with low credit and send alerts.
    Runs every 30 minutes.
    """
    meters = Meter.objects.filter(
        status='ACTIVE',
        load_connected=True
    )
    
    count = 0
    for meter in meters:
        if meter.is_credit_low():
            # Check if alert already exists (unresolved)
            existing_alert = MeterAlert.objects.filter(
                meter=meter,
                alert_type='LOW_CREDIT',
                is_resolved=False
            ).exists()
            
            if not existing_alert:
                # Create alert
                MeterAlert.objects.create(
                    meter=meter,
                    alert_type='LOW_CREDIT',
                    severity='WARNING',
                    message=f'Your credit balance is low: KES {meter.credit_balance}. Please recharge to avoid disconnection.'
                )
                
                # Send notification
                try:
                    send_low_credit_alert(meter.user, meter)
                    count += 1
                    logger.info(f"Low credit alert sent for meter {meter.serial_number}")
                except Exception as e:
                    logger.error(f"Failed to send low credit alert: {str(e)}")
    
    logger.info(f"Checked low credit for all meters. Sent {count} new alerts.")
    return count


@shared_task
def check_pending_payments():
    """
    Check pending payments that are older than 5 minutes.
    Mark them as failed if still pending.
    """
    cutoff_time = timezone.now() - timedelta(minutes=5)
    
    pending_payments = Payment.objects.filter(
        status='PENDING',
        created_at__lt=cutoff_time
    )
    
    count = 0
    for payment in pending_payments:
        # Try to query payment status from M-Pesa
        from .mpesa_integration import query_mpesa_payment
        
        if payment.mpesa_transaction_id:
            result = query_mpesa_payment(payment.mpesa_transaction_id)
            
            if result.get('success'):
                result_code = result.get('result_code')
                if result_code == '0':
                    # Payment successful
                    from .views import _complete_payment_by_purpose
                    _complete_payment_by_purpose(payment)
                    logger.info(f"Payment {payment.reference_number} marked as completed")
                elif result_code in ['1032', '1037']:  # User cancelled or timeout
                    payment.status = 'CANCELLED'
                    payment.save(update_fields=['status'])
                    logger.info(f"Payment {payment.reference_number} cancelled")
                else:
                    payment.mark_as_failed()
                    logger.info(f"Payment {payment.reference_number} marked as failed")
            else:
                # Query failed, mark as failed
                payment.mark_as_failed()
        else:
            # No transaction ID, mark as failed
            payment.mark_as_failed()
        
        count += 1
    
    logger.info(f"Checked {count} pending payments")
    return count
