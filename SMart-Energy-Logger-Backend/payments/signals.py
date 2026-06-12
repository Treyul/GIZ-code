"""
Signal handlers for payment events.
Publishes to MQTT when payments are completed.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender='payments.Payment')
def publish_token_to_mqtt_on_payment_completion(sender, instance, created, update_fields, **kwargs):
    """
    Publish token/kWh amount to MQTT when a payment is completed.
    
    This handles both token purchases and installment payments that result
    in token/energy allocation.
    """
    try:
        # Only process completed payments
        if instance.status != 'COMPLETED':
            return
        
        # Only process token purchases (not installment payments)
        if instance.purpose != 'TOKEN':
            return
        
        # Only process if meter has a valid serial number
        if not instance.meter or not instance.meter.serial_number:
            logger.warning(f"Cannot publish MQTT: Payment {instance.id} missing meter info")
            return
        
        # Calculate kWh based on meter billing mode
        kwh_amount = _calculate_kwh_from_payment(instance)
        
        if kwh_amount is None:
            logger.warning(f"Cannot calculate kWh for payment {instance.id}")
            return
        
        # Publish to MQTT
        if _publish_token_to_mqtt(instance.meter, kwh_amount):
            logger.info(
                f"✓ Published {kwh_amount} kWh to MQTT for meter {instance.meter.serial_number} "
                f"(Payment: {instance.reference_number})"
            )
        else:
            logger.error(
                f"✗ Failed to publish kWh to MQTT for meter {instance.meter.serial_number} "
                f"(Payment: {instance.reference_number})"
            )
    
    except Exception as e:
        logger.error(f"Error in MQTT token publish signal: {str(e)}", exc_info=True)


def _calculate_kwh_from_payment(payment):
    """
    Calculate kWh from payment amount based on meter billing mode.
    
    Returns:
        float: Amount of kWh (for ENERGY mode) or None if unable to calculate
    """
    try:
        if not payment.meter:
            return None
        
        # For energy-based meters: amount / TOKEN_ENERGY_PRICE = kWh
        if payment.meter.billing_mode == 'ENERGY':
            token_price = float(settings.TOKEN_ENERGY_PRICE)
            if token_price <= 0:
                logger.warning(f"TOKEN_ENERGY_PRICE is {token_price}, cannot calculate kWh")
                return None
            
            kwh = float(payment.amount) / token_price
            return float(kwh)  # Ensure float type
        
        # For time-based meters: calculate equivalent energy based on consumption
        # This is more complex and depends on historical consumption
        # For now, we can skip time-based or use a default conversion
        elif payment.meter.billing_mode == 'TIME':
            logger.info(f"Payment {payment.reference_number} is for TIME-based meter, skipping MQTT publish")
            return None
        
        # For installment meters, don't publish (handled separately)
        elif payment.meter.billing_mode == 'INSTALLMENT':
            logger.info(f"Payment {payment.reference_number} is for INSTALLMENT meter, skipping MQTT publish")
            return None
        
        return None
    
    except (ValueError, TypeError, AttributeError) as e:
        logger.error(f"Error calculating kWh from payment {payment.id}: {str(e)}")
        return None


def _publish_token_to_mqtt(meter, kwh_amount):
    """
    Publish kWh amount to MQTT broker.
    
    Args:
        meter: Meter instance
        kwh_amount: float, amount of kWh to publish
    
    Returns:
        bool: True if published successfully, False otherwise
    """
    try:
        from telemetry.mqtt_client import mqtt_client
        
        topic = getattr(settings, 'MQTT_TOKEN_TOPIC', 'DClogger/Token')
        
        # Create payload with meter serial and kWh amount as float
        payload = {
            'meter_serial': meter.serial_number,
            'kwh': float(kwh_amount),
            'timestamp': timezone.now().isoformat(),
        }
        
        # Publish using the global MQTT client
        return mqtt_client.publish(topic, payload)
    
    except Exception as e:
        logger.error(f"Error publishing to MQTT: {str(e)}")
        return False


# Import timezone after function definitions to avoid circular imports
from django.utils import timezone
