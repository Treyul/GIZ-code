from django.contrib import admin
from .models import Payment, CreditTransaction, InstallmentPlan


class InstallmentPlanInline(admin.StackedInline):
    model = InstallmentPlan
    extra = 0
    can_delete = False
    verbose_name = 'Installment Plan Details'
    verbose_name_plural = 'Installment Plan Details'
    fields = (
        'total_cost',
        'initial_deposit',
        'term_days',
        'start_date',
        'status',
        'completed_at',
    )
    readonly_fields = ('status', 'completed_at')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'reference_number', 'user', 'meter', 'amount',
        'payment_method', 'purpose', 'status', 'created_at', 'completed_at'
    )
    list_filter = ('payment_method', 'purpose', 'status', 'created_at')
    search_fields = (
        'reference_number', 'mpesa_receipt_number',
        'user__email', 'meter__serial_number'
    )
    readonly_fields = (
        'id', 'reference_number', 'mpesa_transaction_id',
        'mpesa_merchant_request_id', 'mpesa_receipt_number',
        'mpesa_result_code', 'mpesa_result_desc', 'mpesa_transaction_date',
        'created_at', 'completed_at', 'updated_at'
    )
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('id', 'reference_number', 'user', 'meter', 'amount', 'payment_method', 'purpose', 'status', 'installment_plan')
        }),
        ('M-Pesa Details', {
            'fields': ('mpesa_phone_number', 'mpesa_transaction_id', 'mpesa_merchant_request_id', 'mpesa_receipt_number', 'mpesa_result_code', 'mpesa_result_desc', 'mpesa_transaction_date')
        }),
        ('Additional Info', {
            'fields': ('description',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'completed_at', 'updated_at')
        }),
    )


@admin.register(CreditTransaction)
class CreditTransactionAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'transaction_type', 'amount',
        'balance_before', 'balance_after', 'timestamp'
    )
    list_filter = ('transaction_type', 'timestamp')
    search_fields = ('meter__serial_number', 'description')
    readonly_fields = ('id', 'timestamp')
    date_hierarchy = 'timestamp'


@admin.register(InstallmentPlan)
class InstallmentPlanAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'total_cost', 'initial_deposit', 'term_days',
        'status', 'start_date', 'completed_at'
    )
    list_filter = ('status', 'start_date', 'completed_at')
    search_fields = ('meter__serial_number', 'meter__user__email')
    readonly_fields = ('id', 'created_at', 'updated_at', 'completed_at')