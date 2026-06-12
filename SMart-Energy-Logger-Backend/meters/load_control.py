"""
Load Control Service
Handles remote load switching via MQTT and API
"""

import logging
from django.conf import settings
from django.utils import timezone
from .models import LoadSwitchAuditLog, Meter
import paho.mqtt.client as mqtt
import json

logger = logging.getLogger(__name__)


class LoadControlService:
    """Service for remote load control"""
    
    @staticmethod
    def send_load_command(meter, action, user=None, reason=''):
        """
        Send load control command via MQTT
        
        Args:
            meter: Meter instance
            action: 'ON' or 'OFF'
            user: User who initiated the action
            reason: Reason for action
        
        Returns:
            LoadSwitchAuditLog: Audit log entry
        """
        
        if action not in ['ON', 'OFF']:
            raise ValueError("Action must be 'ON' or 'OFF'")
        
        # Create audit log entry
        audit_log = LoadSwitchAuditLog.objects.create(
            meter=meter,
            action=action,
            triggered_by=user,
            reason=reason,
            status='PENDING'
        )
        
        try:
            # Prepare MQTT topic and payload
            topic = f"{settings.MQTT_TOPIC_PREFIX}/{meter.serial_number}/control/load"
            payload = {
                'action': action,
                'timestamp': timezone.now().isoformat(),
                'initiated_by': user.email if user else 'SYSTEM',
            }
            
            # Send via MQTT
            success = LoadControlService._publish_mqtt_command(
                topic=topic,
                payload=payload
            )
            
            if success:
                audit_log.mqtt_topic = topic
                audit_log.mqtt_payload = payload
                audit_log.mark_success()
                
                # Update meter load status
                if action == 'ON':
                    meter.connect_load()
                else:
                    meter.disconnect_load()
                
                logger.info(f"Load switch {action} sent for meter {meter.serial_number}")
            else:
                audit_log.mark_failed("MQTT publish failed")
                logger.error(f"Failed to send load switch command to {meter.serial_number}")
        
        except Exception as e:
            audit_log.mark_failed(str(e))
            logger.error(f"Error in load control: {str(e)}")
        
        return audit_log
    
    @staticmethod
    def _publish_mqtt_command(topic, payload):
        """
        Publish command via MQTT
        
        Args:
            topic: MQTT topic
            payload: Payload dict
        
        Returns:
            bool: True if successful
        """
        try:
            client = mqtt.Client(transport=settings.MQTT_TRANSPORT)
            
            if settings.MQTT_USE_TLS:
                client.tls_set()
                client.tls_insecure_set(settings.MQTT_TLS_INSECURE)
            
            if settings.MQTT_USERNAME and settings.MQTT_PASSWORD:
                client.username_pw_set(
                    settings.MQTT_USERNAME,
                    settings.MQTT_PASSWORD
                )
            
            client.connect(
                settings.MQTT_BROKER_HOST,
                settings.MQTT_BROKER_PORT,
                keepalive=60
            )
            
            # Send message
            result = client.publish(
                topic,
                json.dumps(payload),
                qos=1
            )
            
            client.disconnect()
            
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        
        except Exception as e:
            logger.error(f"MQTT publish error: {str(e)}")
            return False
