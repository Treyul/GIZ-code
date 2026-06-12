import paho.mqtt.client as mqtt
import json
import uuid
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import TelemetryData
from meters.models import Meter
import logging

logger = logging.getLogger(__name__)


class MQTTClient:
    def __init__(self):
        self.client = mqtt.Client(transport=settings.MQTT_TRANSPORT)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

        if settings.MQTT_TRANSPORT == 'websockets':
            self.client.ws_set_options(path=settings.MQTT_WS_PATH)

        if settings.MQTT_USE_TLS:
            self.client.tls_set()
            self.client.tls_insecure_set(settings.MQTT_TLS_INSECURE)
        
        if settings.MQTT_USERNAME and settings.MQTT_PASSWORD:
            self.client.username_pw_set(
                settings.MQTT_USERNAME,
                settings.MQTT_PASSWORD
            )
    
    @staticmethod
    def _is_valid_uuid(value):
        """Check if a value is a valid UUID"""
        if not value:
            return False
        try:
            uuid.UUID(str(value))
            return True
        except (ValueError, AttributeError, TypeError):
            return False
    
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info("Connected to MQTT broker")

            subscriptions = [
                f"{settings.MQTT_TOPIC_PREFIX}/+/telemetry",
                settings.MQTT_POWER_TOPIC,
                settings.MQTT_ENV_TOPIC,
            ]

            seen = set()
            for topic in subscriptions:
                if not topic or topic in seen:
                    continue
                seen.add(topic)
                client.subscribe(topic)
                logger.info(f"Subscribed to topic: {topic}")
        else:
            logger.error(f"Failed to connect to MQTT broker. Return code: {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            logger.warning(f"Unexpected MQTT disconnection. Return code: {rc}")
            logger.info("Attempting to reconnect...")

    @staticmethod
    def _normalize_payload(payload):
        """Normalize incoming MQTT payload keys across publisher variants."""
        if not isinstance(payload, dict):
            return {}

        normalized = dict(payload)

        # Coerce supported identifier keys to strings for stable matching.
        for key in ('metre', 'serial_number', 'meter_serial', 'serial', 'serialNumber', 'meterSerial'):
            if key in normalized and normalized.get(key) is not None:
                normalized[key] = str(normalized.get(key)).strip()

        # Accept British spelling used by publisher payloads.
        if 'metre' in normalized and 'serial_number' not in normalized:
            normalized['serial_number'] = normalized.get('metre')

        if 'temp' in normalized and 'temperature' not in normalized:
            normalized['temperature'] = normalized.get('temp')

        return normalized

    @staticmethod
    def _parse_timestamp(raw_timestamp):
        if not raw_timestamp:
            return timezone.now()

        if hasattr(raw_timestamp, 'tzinfo'):
            return raw_timestamp

        parsed = parse_datetime(str(raw_timestamp))
        if parsed:
            return parsed

        return timezone.now()

    @staticmethod
    def _extract_serial_from_topic(topic):
        if not topic:
            return None

        parts = topic.split('/')
        if len(parts) >= 3 and parts[0] == 'logger' and parts[1] in {'power', 'env'}:
            return parts[2]

        return None

    @staticmethod
    def _get_meter_from_payload(payload, topic=None):
        serial_number = (
            payload.get('serial_number')
            or payload.get('meter_serial')
            or payload.get('serial')
            or payload.get('metre')
            or payload.get('serialNumber')
            or payload.get('meterSerial')
        )
        meter_id = payload.get('meter_id') or payload.get('meter') or payload.get('meterId')

        if not serial_number:
            serial_number = MQTTClient._extract_serial_from_topic(topic)

        meter_by_serial = None
        meter_by_id = None

        if serial_number:
            try:
                meter_by_serial = Meter.objects.get(serial_number=str(serial_number))
            except Meter.DoesNotExist:
                logger.error(f"Meter not found for serial: {serial_number}")
                return None

        # Only attempt meter_id lookup if it's a valid UUID
        if meter_id and MQTTClient._is_valid_uuid(meter_id):
            try:
                meter_by_id = Meter.objects.get(pk=meter_id)
            except Meter.DoesNotExist:
                logger.error(f"Meter not found for id: {meter_id}")
                return None
        elif meter_id and not MQTTClient._is_valid_uuid(meter_id):
            # If meter_id is not a valid UUID, try to verify it as a serial_number in the database
            try:
                meter_by_id = Meter.objects.get(serial_number=str(meter_id))
                logger.info(f"Meter found using meter_id as serial_number: {meter_id}")
            except Meter.DoesNotExist:
                logger.warning(f"Invalid meter_id format (not UUID) and no meter found with serial_number: {meter_id}")
                meter_by_id = None

        if meter_by_serial and meter_by_id and meter_by_serial.pk != meter_by_id.pk:
            logger.error(
                "Meter identifier mismatch in payload: "
                f"serial={serial_number} id={meter_id}"
            )
            return None

        if meter_by_serial:
            return meter_by_serial

        if meter_by_id:
            return meter_by_id

        if settings.MQTT_REQUIRE_METER_IDENTIFIER:
            logger.error(
                "Meter identifier required in payload. "
                "Provide serial_number/meter_serial/serial/metre or meter_id/meter."
            )
            return None

        if settings.MQTT_DEFAULT_METER_SERIAL:
            try:
                return Meter.objects.get(serial_number=settings.MQTT_DEFAULT_METER_SERIAL)
            except Meter.DoesNotExist:
                logger.error(
                    "Default MQTT meter serial does not match any meter: "
                    f"{settings.MQTT_DEFAULT_METER_SERIAL}"
                )

        return None

    @staticmethod
    def _get_meter_from_legacy_topic(topic):
        topic_parts = topic.split('/')
        if len(topic_parts) < 3:
            return None

        serial_number = topic_parts[1]
        try:
            return Meter.objects.get(serial_number=serial_number)
        except Meter.DoesNotExist:
            logger.error(f"Meter not found: {serial_number}")
            return None

    def _create_power_telemetry(self, meter, payload):
        voltage = payload.get('Voltage')
        current = payload.get('current')
        power = payload.get('power')
        energy = payload.get('energy')

        # Validate required fields
        if voltage is None or current is None:
            logger.warning(f"Skipping power payload for {meter.serial_number}: missing voltage or current")
            return
        
        # Calculate missing required fields if not provided
        if power is None:
            power = TelemetryData.calculate_power_watts(voltage, current)
        
        if energy is None:
            energy = 0  # Default to 0 if not provided

        timestamp = self._parse_timestamp(payload.get('timestamp'))

        try:
            TelemetryData.objects.create(
                meter=meter,
                ingest_source='MQTT',
                voltage=voltage,
                current=current,
                power=power,
                energy=energy,
                temperature=payload.get('Temp') or payload.get('temp'),
                humidity=payload.get('Humidity') or payload.get('humidity'),
                pressure=payload.get('Pressure'),
                battery_voltage=payload.get('battery_voltage'),
                battery_percentage=payload.get('battery_percentage'),
                load_status=payload.get('load_status', True),
                device_uptime=payload.get('uptime', 0),
                gps_latitude=payload.get('gps_latitude'),
                gps_longitude=payload.get('gps_longitude'),
                signal_strength=payload.get('signal_strength'),
                firmware_version=payload.get('firmware_version', ''),
                device_timestamp=timestamp,
            )
            meter.update_last_seen()
        except Exception as e:
            logger.error(f"Failed to create power telemetry for {meter.serial_number}: {str(e)}")

    def _create_env_telemetry(self, meter, payload):
        latest = TelemetryData.objects.filter(meter=meter).order_by('-server_timestamp').first()
        timestamp = self._parse_timestamp(payload.get('timestamp'))

        voltage = payload.get('voltage')
        current = payload.get('current')
        power = payload.get('power')
        energy = payload.get('energy')

        if voltage is None:
            voltage = latest.voltage if latest else 0
        if current is None:
            current = latest.current if latest else 0
        if power is None:
            power = TelemetryData.calculate_power_watts(voltage, current)
        if energy is None:
            energy = latest.energy if latest else 0

        try:
            TelemetryData.objects.create(
                meter=meter,
                ingest_source='MQTT',
                voltage=voltage,
                current=current,
                power=power,
                energy=energy,
                temperature=payload.get('temperature') or payload.get('Temp'),
                humidity=payload.get('Humidity'),
                pressure=payload.get('Pressure'),
                battery_voltage=payload.get('battery_voltage') or (latest.battery_voltage if latest else None),
                battery_percentage=payload.get('battery_percentage') or (latest.battery_percentage if latest else None),
                load_status=payload.get('load_status', latest.load_status if latest else True),
                device_uptime=payload.get('uptime', latest.device_uptime if latest else 0),
                gps_latitude=payload.get('gps_latitude') or (latest.gps_latitude if latest else None),
                gps_longitude=payload.get('gps_longitude') or (latest.gps_longitude if latest else None),
                signal_strength=payload.get('signal_strength') or (latest.signal_strength if latest else None),
                firmware_version=payload.get('firmware_version') or (latest.firmware_version if latest else ''),
                device_timestamp=timestamp,
            )
            meter.update_last_seen()
        except Exception as e:
            logger.error(f"Failed to create env telemetry for {meter.serial_number}: {str(e)}")
    
    def on_message(self, client, userdata, msg):
        try:
            # Parse JSON payload
            payload = self._normalize_payload(json.loads(msg.payload.decode()))

            logger.info(f"Received telemetry on topic: {msg.topic}")

            if msg.topic == settings.MQTT_POWER_TOPIC:
                meter = self._get_meter_from_payload(payload, msg.topic)
                if not meter:
                    logger.error("Skipping power payload: meter could not be resolved")
                    return
                self._create_power_telemetry(meter, payload)
                logger.info(f"Power telemetry saved for {meter.serial_number}")
                return

            if msg.topic == settings.MQTT_ENV_TOPIC:
                meter = self._get_meter_from_payload(payload, msg.topic)
                if not meter:
                    logger.error("Skipping env payload: meter could not be resolved")
                    return
                self._create_env_telemetry(meter, payload)
                logger.info(f"Environment telemetry saved for {meter.serial_number}")
                return

            meter = self._get_meter_from_legacy_topic(msg.topic)
            if not meter:
                logger.error(f"Skipping telemetry payload: invalid or unknown meter topic {msg.topic}")
                return

            self._create_power_telemetry(meter, payload)
            logger.info(f"Telemetry data saved for {meter.serial_number}")
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode JSON: {str(e)}")
        except ValueError as e:
            logger.error(f"Validation error processing MQTT message: {str(e)}")
        except Exception as e:
            logger.error(f"Error processing MQTT message: {str(e)}", exc_info=True)
    
    def connect(self):
        try:
            logger.info(f"Attempting to connect to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}")
            self.client.connect(
                settings.MQTT_BROKER_HOST,
                settings.MQTT_BROKER_PORT,
                60
            )
            self.client.loop_start()
            logger.info(f"MQTT client loop started. Broker: {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}")
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}: {str(e)}")
    
    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()
        logger.info("Disconnected from MQTT broker")
    
    def publish(self, topic, payload):
        """Publish message to MQTT broker"""
        try:
            if not self.client or self.client._sock is None:
                logger.warning("MQTT client not connected. Attempting to reconnect...")
                self.connect()
            
            result = self.client.publish(topic, json.dumps(payload))
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"Published to {topic}: {json.dumps(payload)[:100]}...")
                return True
            else:
                logger.error(f"Failed to publish to {topic}. Return code: {result.rc}")
                return False
        except Exception as e:
            logger.error(f"Error publishing to MQTT on topic {topic}: {str(e)}")
            return False


# Global MQTT client instance
mqtt_client = MQTTClient()
