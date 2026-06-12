from django.apps import AppConfig
import logging

logger = logging.getLogger(__name__)


class TelemetryConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'telemetry'
    
    def ready(self):
        """
        Initialize MQTT client connection when Django app is ready.
        This is called once when the server starts.
        """
        # Prevent multiple connections in development mode with auto-reload
        import os
        if os.environ.get('RUN_MAIN') == 'true' or not os.environ.get('RUN_MAIN'):
            try:
                from .mqtt_client import mqtt_client
                from django.conf import settings
                
                # Only connect if MQTT is configured
                if settings.MQTT_BROKER_HOST:
                    logger.info(
                        f"🔌 Connecting to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}..."
                    )
                    mqtt_client.connect()
                    logger.info("✓ MQTT client initialized and connecting...")
                else:
                    logger.warning("⚠ MQTT broker not configured (MQTT_BROKER_HOST not set)")
            except Exception as e:
                logger.error(f"✗ Failed to initialize MQTT client on startup: {str(e)}", exc_info=True)
