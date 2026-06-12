from django.db import models
from django.utils import timezone
from meters.models import Meter
import uuid


class EnergyToken(models.Model):
    TOKEN_TYPE_CHOICES = (
        ('ENERGY', 'Energy-Based'),
        ('TIME', 'Time-Based'),
    )
    
    STATUS_CHOICES = (
        ('GENERATED', 'Generated'),
        ('APPLIED', 'Applied'),
        ('EXPIRED', 'Expired'),
        ('INVALID', 'Invalid'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='tokens')
    
    # Token details
    token_code = models.CharField(max_length=20, unique=True)
    token_type = models.CharField(max_length=10, choices=TOKEN_TYPE_CHOICES)
    value = models.DecimalField(max_digits=12, decimal_places=4, help_text='Credit value or hours')
    
    # Status
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='GENERATED')
    
    # Timestamps
    generated_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    applied_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    generated_by = models.CharField(max_length=100, blank=True, help_text='System or user that generated token')
    metadata = models.JSONField(
        default=dict, 
        blank=True, 
        help_text='Encrypted token data and checksum'
    )
    
    class Meta:
        db_table = 'energy_tokens'
        ordering = ['-generated_at']
        indexes = [
            models.Index(fields=['meter', '-generated_at']),
            models.Index(fields=['token_code']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.token_code} - {self.meter.serial_number}"
    
    def is_valid(self):
        """Check if token is valid"""
        return (
            self.status == 'GENERATED' and
            timezone.now() < self.expires_at
        )
    
    def apply_token(self):
        """Apply token to meter"""
        if not self.is_valid():
            self.status = 'EXPIRED' if timezone.now() >= self.expires_at else 'INVALID'
            self.save(update_fields=['status'])
            return False

        balance_before = self.meter.credit_balance

        # Add credit to meter
        self.meter.add_credit(self.value)
        balance_after = self.meter.credit_balance
        
        # Update token status
        self.status = 'APPLIED'
        self.applied_at = timezone.now()
        self.save(update_fields=['status', 'applied_at'])
        
        # Update meter's last token update
        self.meter.last_token_update = timezone.now()
        self.meter.save(update_fields=['last_token_update'])

        from meters.models import MeterTokenBalance
        MeterTokenBalance.objects.create(
            meter=self.meter,
            token=self,
            entry_type='CREDIT',
            source='TOKEN_APPLY',
            amount=self.value,
            balance_before=balance_before,
            balance_after=balance_after,
            note=f'Token {self.token_code} applied',
        )
        
        # Create meter event
        from meters.models import MeterEvent
        MeterEvent.objects.create(
            meter=self.meter,
            event_type='TOKEN_APPLIED',
            description=f'Token {self.token_code} applied successfully. Credit added: {self.value}'
        )
        
        # Connect load if it was disconnected
        if not self.meter.load_connected and self.meter.credit_balance > 0:
            self.meter.connect_load()
            MeterEvent.objects.create(
                meter=self.meter,
                event_type='LOAD_ON',
                description='Load automatically connected after token application'
            )
        
        return True
    
    def save(self, *args, **kwargs):
        # Set expiration if not set (30 days from generation)
        if not self.expires_at:
            from datetime import timedelta
            self.expires_at = timezone.now() + timedelta(days=30)
        
        super().save(*args, **kwargs)