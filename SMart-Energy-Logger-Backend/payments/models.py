from django.db import models
from django.utils import timezone
from django.db.models import Sum
from meters.models import Meter
from users.models import User
import uuid


class InstallmentPlan(models.Model):
    STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('COMPLETED', 'Completed'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.OneToOneField(Meter, on_delete=models.CASCADE, related_name='installment_plan')
    total_cost = models.DecimalField(max_digits=12, decimal_places=2)
    initial_deposit = models.DecimalField(max_digits=12, decimal_places=2)
    term_days = models.PositiveIntegerField(help_text='Installment period in days')
    start_date = models.DateField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'installment_plans'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['meter']),
        ]

    def __str__(self):
        return f"Installment plan - {self.meter.serial_number}"

    @property
    def total_paid(self):
        return (
            self.installment_payments.filter(status='COMPLETED').aggregate(total=Sum('amount'))['total']
            or 0
        )

    @property
    def remaining_amount(self):
        remaining = self.total_cost - self.total_paid
        return remaining if remaining > 0 else 0

    @property
    def progress_percent(self):
        if self.total_cost <= 0:
            return 0
        return float((self.total_paid / self.total_cost) * 100)

    def refresh_status(self):
        if self.remaining_amount <= 0 and self.status != 'COMPLETED':
            self.status = 'COMPLETED'
            self.completed_at = timezone.now()
            self.save(update_fields=['status', 'completed_at'])


class Payment(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    )
    
    PAYMENT_METHOD_CHOICES = (
        ('MPESA', 'M-Pesa'),
        ('CARD', 'Credit/Debit Card'),
        ('BANK', 'Bank Transfer'),
        ('CASH', 'Cash'),
    )

    PURPOSE_CHOICES = (
        ('TOKEN', 'Token Purchase'),
        ('INSTALLMENT', 'Installment Payment'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='payments')
    
    # Payment details
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='MPESA')
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES, default='TOKEN')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    installment_plan = models.ForeignKey(
        InstallmentPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='installment_payments'
    )
    
    # M-Pesa specific fields
    mpesa_transaction_id = models.CharField(max_length=100, blank=True)
    mpesa_merchant_request_id = models.CharField(max_length=100, blank=True)
    mpesa_phone_number = models.CharField(max_length=15, blank=True)
    mpesa_receipt_number = models.CharField(max_length=100, blank=True)
    mpesa_result_code = models.CharField(max_length=20, blank=True)
    mpesa_result_desc = models.TextField(blank=True)
    mpesa_transaction_date = models.DateTimeField(null=True, blank=True)
    
    # Reference
    reference_number = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['meter', '-created_at']),
            models.Index(fields=['status']),
            models.Index(fields=['reference_number']),
        ]
    
    def __str__(self):
        return f"{self.user.email} - {self.amount} - {self.status}"
    
    def mark_as_completed(self):
        """Mark payment as completed"""
        self.status = 'COMPLETED'
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
    
    def mark_as_failed(self):
        """Mark payment as failed"""
        self.status = 'FAILED'
        self.save(update_fields=['status'])
    
    @staticmethod
    def generate_reference():
        """Generate unique reference number"""
        import random
        import string
        timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"PAY-{timestamp}-{random_str}"


class CreditTransaction(models.Model):
    TRANSACTION_TYPE_CHOICES = (
        ('PURCHASE', 'Credit Purchase'),
        ('DEDUCTION', 'Credit Deduction'),
        ('REFUND', 'Refund'),
        ('ADJUSTMENT', 'Manual Adjustment'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    meter = models.ForeignKey(Meter, on_delete=models.CASCADE, related_name='credit_transactions')
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    balance_before = models.DecimalField(max_digits=10, decimal_places=2)
    balance_after = models.DecimalField(max_digits=10, decimal_places=2)
    
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'credit_transactions'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['meter', '-timestamp']),
            models.Index(fields=['transaction_type']),
        ]
    
    def __str__(self):
        return f"{self.meter.serial_number} - {self.transaction_type} - {self.amount}"