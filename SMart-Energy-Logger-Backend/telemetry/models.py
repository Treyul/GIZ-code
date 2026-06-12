from decimal import Decimal
from django.db import models
from django.utils import timezone
from meters.models import Meter
import uuid


class TelemetryData(models.Model):
    INGEST_SOURCE_CHOICES = (
        ('MQTT', 'MQTT'),
        ('API', 'API'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='telemetry_data')
    
    # Electrical measurements
    voltage = models.DecimalField(max_digits=6, decimal_places=2, help_text='Voltage in volts')
    current = models.DecimalField(max_digits=8, decimal_places=3, help_text='Current in amperes')
    power = models.DecimalField(max_digits=10, decimal_places=2, help_text='Instantaneous power in watts')
    energy = models.DecimalField(max_digits=12, decimal_places=3, help_text='Cumulative energy in kWh')
    
    # Environmental data
    temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text='Temperature in Celsius')
    humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text='Humidity in percentage')
    pressure = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, help_text='Pressure reading')
    
    # Battery data (for backup)
    battery_voltage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    battery_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # System status
    load_status = models.BooleanField(default=True)
    device_uptime = models.IntegerField(default=0, help_text='Uptime in seconds')
    
    # GPS location (if available)
    gps_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Signal strength
    signal_strength = models.IntegerField(null=True, blank=True, help_text='GSM signal strength')
    
    # Metadata
    firmware_version = models.CharField(max_length=50, blank=True)
    ingest_source = models.CharField(max_length=10, choices=INGEST_SOURCE_CHOICES, default='API')
    
    # Timestamps
    device_timestamp = models.DateTimeField(help_text='Timestamp from device')
    server_timestamp = models.DateTimeField(auto_now_add=True, help_text='Timestamp when received by server')
    
    class Meta:
        db_table = 'telemetry_data'
        ordering = ['-server_timestamp']
        indexes = [
            models.Index(fields=['meter', '-server_timestamp']),
            models.Index(fields=['-server_timestamp']),
            models.Index(fields=['device_timestamp']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - {self.server_timestamp}"

    @staticmethod
    def calculate_power_watts(voltage, current):
        """Calculate instantaneous power in watts from voltage and current."""
        return Decimal(str(voltage or 0)) * Decimal(str(current or 0))

    @staticmethod
    def calculate_energy_increment_kwh(voltage, current, elapsed_seconds):
        """Calculate energy added in kWh over the elapsed time."""
        if elapsed_seconds is None or elapsed_seconds <= 0:
            return Decimal('0')

        power_watts = TelemetryData.calculate_power_watts(voltage, current)
        elapsed_hours = Decimal(str(elapsed_seconds)) / Decimal('3600')
        return (power_watts / Decimal('1000')) * elapsed_hours

    @staticmethod
    def calculate_elapsed_seconds(previous_reading, current_reading):
        """Calculate elapsed time between readings in seconds."""
        if previous_reading is None:
            return None

        if previous_reading.device_timestamp and current_reading.device_timestamp:
            return (current_reading.device_timestamp - previous_reading.device_timestamp).total_seconds()

        if previous_reading.device_uptime is not None and current_reading.device_uptime is not None:
            return current_reading.device_uptime - previous_reading.device_uptime

        return None

    def _apply_usage_depletion(self, elapsed_seconds, energy_increment_kwh):
        """Deduct token balance based on billing mode and create balance ledger entry."""
        if not self.meter_id or elapsed_seconds is None or elapsed_seconds <= 0:
            return

        meter = self.meter

        if meter.load_connected != self.load_status:
            meter.load_connected = self.load_status
            meter.save(update_fields=['load_connected'])

        # Deplete only while simulated load is on.
        if not self.load_status:
            return

        if meter.billing_mode == 'INSTALLMENT':
            if energy_increment_kwh and energy_increment_kwh > 0:
                meter.total_energy_consumed = (meter.total_energy_consumed or Decimal('0')) + Decimal(str(energy_increment_kwh))

            usage_hours = Decimal(str(elapsed_seconds)) / Decimal('3600')
            if usage_hours > 0:
                meter.total_time_used = (meter.total_time_used or Decimal('0')) + usage_hours

            meter.save(update_fields=['total_energy_consumed', 'total_time_used'])
            return

        balance_before = meter.credit_balance or Decimal('0')

        if meter.billing_mode == 'TIME':
            usage_hours = Decimal(str(elapsed_seconds)) / Decimal('3600')
            if usage_hours <= 0:
                return

            rate = Decimal(str(meter.time_rate or 0))
            debit_amount = (usage_hours * rate).quantize(Decimal('0.01'))
            source = 'TELEMETRY_TIME'
            energy_used_kwh = None
            time_used_minutes = (usage_hours * Decimal('60')).quantize(Decimal('0.01'))

            meter.total_time_used = (meter.total_time_used or Decimal('0')) + usage_hours
        else:
            usage_kwh = Decimal(str(energy_increment_kwh or 0))
            if usage_kwh <= 0:
                return

            rate = Decimal(str(meter.energy_rate or 0))
            debit_amount = (usage_kwh * rate).quantize(Decimal('0.01'))
            source = 'TELEMETRY_ENERGY'
            energy_used_kwh = usage_kwh.quantize(Decimal('0.00001'))
            time_used_minutes = None

            meter.total_energy_consumed = (meter.total_energy_consumed or Decimal('0')) + usage_kwh

        if debit_amount <= 0:
            return

        balance_after = balance_before - debit_amount
        if balance_after < 0:
            balance_after = Decimal('0')

        meter.credit_balance = balance_after

        update_fields = ['credit_balance']
        if meter.billing_mode == 'TIME':
            update_fields.append('total_time_used')
        else:
            update_fields.append('total_energy_consumed')

        # Disconnect load immediately when credit is exhausted.
        if balance_after <= 0 and meter.load_connected:
            meter.load_connected = False
            update_fields.append('load_connected')

        meter.save(update_fields=update_fields)

        from meters.models import MeterTokenBalance, MeterEvent

        MeterTokenBalance.objects.create(
            meter=meter,
            telemetry=self,
            entry_type='DEBIT',
            source=source,
            amount=debit_amount,
            balance_before=balance_before,
            balance_after=balance_after,
            energy_used_kwh=energy_used_kwh,
            time_used_minutes=time_used_minutes,
            unit_rate=rate,
            note='Automatic depletion from telemetry usage',
        )

        if balance_after <= 0:
            MeterEvent.objects.create(
                meter=meter,
                event_type='CREDIT_EXHAUSTED',
                description='Load automatically disconnected after credit depletion from telemetry usage',
            )

    def save(self, *args, **kwargs):
        is_new_record = self._state.adding

        if self.voltage is not None and self.current is not None:
            self.power = self.calculate_power_watts(self.voltage, self.current)

        if is_new_record and self.meter_id and self.voltage is not None and self.current is not None:
            previous_reading = TelemetryData.objects.filter(meter=self.meter).order_by('-server_timestamp').first()
            elapsed_seconds = self.calculate_elapsed_seconds(previous_reading, self)
            energy_increment = Decimal('0')

            if previous_reading:
                energy_increment = self.calculate_energy_increment_kwh(
                    self.voltage,
                    self.current,
                    elapsed_seconds,
                )
                previous_energy = previous_reading.energy or Decimal('0')
                self.energy = previous_energy + energy_increment
            elif self.energy is None:
                self.energy = Decimal('0')

            self._pending_elapsed_seconds = elapsed_seconds
            self._pending_energy_increment = energy_increment

        super().save(*args, **kwargs)

        if is_new_record and self.meter_id and hasattr(self, '_pending_elapsed_seconds'):
            self._apply_usage_depletion(self._pending_elapsed_seconds, self._pending_energy_increment)


class TelemetryAggregate(models.Model):
    """Aggregated telemetry data for faster queries"""
    PERIOD_CHOICES = (
        ('HOURLY', 'Hourly'),
        ('DAILY', 'Daily'),
        ('WEEKLY', 'Weekly'),
        ('MONTHLY', 'Monthly'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='aggregates')
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES)
    
    # Aggregated values
    avg_voltage = models.DecimalField(max_digits=6, decimal_places=2)
    avg_current = models.DecimalField(max_digits=8, decimal_places=3)
    avg_power = models.DecimalField(max_digits=10, decimal_places=2)
    total_energy = models.DecimalField(max_digits=12, decimal_places=3)
    max_power = models.DecimalField(max_digits=10, decimal_places=2)
    min_voltage = models.DecimalField(max_digits=6, decimal_places=2)
    max_voltage = models.DecimalField(max_digits=6, decimal_places=2)
    
    # Environmental
    avg_temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    avg_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Count
    sample_count = models.IntegerField(default=0)
    
    # Period
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'telemetry_aggregates'
        ordering = ['-period_start']
        unique_together = ('meter', 'period', 'period_start')
        indexes = [
            models.Index(fields=['meter', 'period', '-period_start']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - {self.period} - {self.period_start}"


class DeviceDiagnostic(models.Model):
    """Diagnostic information from devices"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='diagnostics')
    
    # System info
    free_memory = models.IntegerField(null=True, blank=True, help_text='Free RAM in bytes')
    cpu_usage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Error codes
    error_code = models.CharField(max_length=50, blank=True)
    error_message = models.TextField(blank=True)
    
    # Sensor status
    voltage_sensor_ok = models.BooleanField(default=True)
    current_sensor_ok = models.BooleanField(default=True)
    temp_sensor_ok = models.BooleanField(default=True)
    rtc_ok = models.BooleanField(default=True)
    gsm_ok = models.BooleanField(default=True)
    
    # Storage
    sd_card_present = models.BooleanField(default=True)
    sd_card_free_space = models.BigIntegerField(null=True, blank=True, help_text='Free space in bytes')
    
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'device_diagnostics'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['meter', '-timestamp']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - Diagnostic at {self.timestamp}"