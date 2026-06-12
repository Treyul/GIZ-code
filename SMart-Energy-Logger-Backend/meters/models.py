from django.db import models
from django.utils import timezone
from users.models import User
import uuid


class Meter(models.Model):
    BILLING_MODE_CHOICES = (
        ('ENERGY', 'Energy-Based'),
        ('TIME', 'Time-Based'),
        ('INSTALLMENT', 'Installment-Based'),
    )
    
    STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
        ('DISCONNECTED', 'Disconnected'),
        ('MAINTENANCE', 'Maintenance'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    serial_number = models.CharField(max_length=100, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meters')
    
    # Device information
    device_model = models.CharField(max_length=100, default='Smart-DC-Logger-v1')
    firmware_version = models.CharField(max_length=50, blank=True)
    
    # Billing configuration
    billing_mode = models.CharField(max_length=20, choices=BILLING_MODE_CHOICES, default='ENERGY')
    energy_rate = models.DecimalField(max_digits=10, decimal_places=2, default=20.00, help_text='Rate per kWh')
    time_rate = models.DecimalField(max_digits=10, decimal_places=2, default=10.00, help_text='Rate per hour')
    
    # Credit and usage
    credit_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_energy_consumed = models.DecimalField(max_digits=15, decimal_places=3, default=0.000, help_text='Total kWh consumed')
    total_time_used = models.DecimalField(max_digits=15, decimal_places=2, default=0.00, help_text='Total hours used')
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='INACTIVE')
    is_connected = models.BooleanField(default=False)
    load_connected = models.BooleanField(default=False)
    
    # Location (from device GPS)
    gps_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Timestamps
    installed_at = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(null=True, blank=True)
    last_token_update = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'meters'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['serial_number']),
            models.Index(fields=['user']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.serial_number} - {self.user.get_full_name()}"
    
    def update_last_seen(self):
        """Update last seen timestamp"""
        self.last_seen = timezone.now()
        self.is_connected = True
        self.save(update_fields=['last_seen', 'is_connected'])
    
    def deduct_credit(self, amount):
        """Deduct credit from balance"""
        if self.credit_balance >= amount:
            self.credit_balance -= amount
            self.save(update_fields=['credit_balance'])
            return True
        return False
    
    def add_credit(self, amount):
        """Add credit to balance"""
        self.credit_balance += amount
        self.save(update_fields=['credit_balance'])
    
    def disconnect_load(self):
        """Disconnect the load"""
        self.load_connected = False
        self.save(update_fields=['load_connected'])
    
    def connect_load(self):
        """Connect the load"""
        self.load_connected = True
        self.save(update_fields=['load_connected'])
    
    def is_credit_low(self):
        """Check if credit is below threshold"""
        return self.credit_balance < self.user.low_credit_threshold


class MeterTokenBalance(models.Model):
    ENTRY_TYPE_CHOICES = (
        ('CREDIT', 'Credit'),
        ('DEBIT', 'Debit'),
    )

    SOURCE_CHOICES = (
        ('TOKEN_APPLY', 'Token Apply'),
        ('TELEMETRY_ENERGY', 'Telemetry Energy Depletion'),
        ('TELEMETRY_TIME', 'Telemetry Time Depletion'),
        ('ADJUSTMENT', 'Manual Adjustment'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='token_balance_entries')
    token = models.ForeignKey('tokens.EnergyToken', on_delete=models.SET_NULL, null=True, blank=True, related_name='balance_entries')
    telemetry = models.ForeignKey('telemetry.TelemetryData', on_delete=models.SET_NULL, null=True, blank=True, related_name='balance_entries')

    entry_type = models.CharField(max_length=10, choices=ENTRY_TYPE_CHOICES)
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    balance_before = models.DecimalField(max_digits=12, decimal_places=2)
    balance_after = models.DecimalField(max_digits=12, decimal_places=2)

    energy_used_kwh = models.DecimalField(max_digits=12, decimal_places=5, null=True, blank=True)
    time_used_minutes = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    unit_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'meter_token_balances'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['meter', '-created_at']),
            models.Index(fields=['source']),
            models.Index(fields=['entry_type']),
        ]

    def __str__(self):
        return f"{self.meter.serial_number} - {self.entry_type} {self.amount} ({self.source})"


class MeterEvent(models.Model):
    EVENT_TYPE_CHOICES = (
        ('CONNECTION', 'Device Connected'),
        ('DISCONNECTION', 'Device Disconnected'),
        ('LOAD_ON', 'Load Connected'),
        ('LOAD_OFF', 'Load Disconnected'),
        ('CREDIT_LOW', 'Low Credit Alert'),
        ('CREDIT_EXHAUSTED', 'Credit Exhausted'),
        ('TOKEN_APPLIED', 'Token Applied'),
        ('FIRMWARE_UPDATE', 'Firmware Updated'),
        ('ERROR', 'Error Occurred'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='events')
    event_type = models.CharField(max_length=30, choices=EVENT_TYPE_CHOICES)
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'meter_events'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['meter', 'timestamp']),
            models.Index(fields=['event_type']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - {self.event_type} at {self.timestamp}"


class MeterAlert(models.Model):
    ALERT_TYPE_CHOICES = (
        ('LOW_CREDIT', 'Low Credit'),
        ('NO_CREDIT', 'No Credit'),
        ('DEVICE_OFFLINE', 'Device Offline'),
        ('HIGH_TEMPERATURE', 'High Temperature'),
        ('HIGH_HUMIDITY', 'High Humidity'),
        ('OVERVOLTAGE', 'Overvoltage'),
        ('UNDERVOLTAGE', 'Undervoltage'),
        ('OVERCURRENT', 'Overcurrent'),
    )
    
    SEVERITY_CHOICES = (
        ('INFO', 'Information'),
        ('WARNING', 'Warning'),
        ('CRITICAL', 'Critical'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=30, choices=ALERT_TYPE_CHOICES)
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default='INFO')
    message = models.TextField()
    is_acknowledged = models.BooleanField(default=False)
    is_resolved = models.BooleanField(default=False)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'meter_alerts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['meter', 'is_resolved']),
            models.Index(fields=['alert_type']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - {self.alert_type}"
    
    def acknowledge(self):
        """Mark alert as acknowledged"""
        self.is_acknowledged = True
        self.acknowledged_at = timezone.now()
        self.save(update_fields=['is_acknowledged', 'acknowledged_at'])
    
    def resolve(self):
        """Mark alert as resolved"""
        self.is_resolved = True
        self.resolved_at = timezone.now()
        self.save(update_fields=['is_resolved', 'resolved_at'])


class LoadSwitchAuditLog(models.Model):
    """Audit log for remote load control actions"""
    
    ACTION_CHOICES = (
        ('ON', 'Load Switch ON'),
        ('OFF', 'Load Switch OFF'),
    )
    
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='load_switch_logs')
    action = models.CharField(max_length=10, choices=ACTION_CHOICES, help_text='Load switch action')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    
    # User info
    triggered_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='load_switches')
    
    # Additional details
    reason = models.TextField(blank=True, help_text='Reason for load switch')
    mqtt_topic = models.CharField(max_length=255, blank=True, help_text='MQTT topic used for control')
    mqtt_payload = models.JSONField(default=dict, blank=True, help_text='MQTT payload sent')
    
    # Error tracking
    error_message = models.TextField(blank=True)
    
    # Timestamps
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        db_table = 'load_switch_audit_logs'
        ordering = ['-initiated_at']
        indexes = [
            models.Index(fields=['meter', '-initiated_at']),
            models.Index(fields=['status']),
            models.Index(fields=['action']),
            models.Index(fields=['triggered_by']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - Load {self.action} at {self.initiated_at}"
    
    def mark_success(self):
        """Mark as successfully executed"""
        self.status = 'SUCCESS'
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
    
    def mark_failed(self, error_msg=None):
        """Mark as failed"""
        self.status = 'FAILED'
        self.completed_at = timezone.now()
        if error_msg:
            self.error_message = error_msg
        self.save(update_fields=['status', 'completed_at', 'error_message'])