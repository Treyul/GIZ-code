from django.contrib import admin
from .models import Meter, MeterEvent, MeterAlert, MeterTokenBalance
from payments.models import InstallmentPlan


class InstallmentPlanInline(admin.StackedInline):
    model = InstallmentPlan
    fk_name = 'meter'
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


@admin.register(Meter)
class MeterAdmin(admin.ModelAdmin):
    list_display = (
        'serial_number', 'user', 'billing_mode', 'credit_balance',
        'status', 'is_connected', 'load_connected', 'last_seen'
    )
    list_filter = ('billing_mode', 'status', 'is_connected', 'load_connected')
    search_fields = ('serial_number', 'user__email', 'user__first_name', 'user__last_name')
    readonly_fields = (
        'id', 'total_energy_consumed', 'total_time_used',
        'last_seen', 'created_at', 'updated_at'
    )
    inlines = [InstallmentPlanInline]
    
    fieldsets = (
        ('Device Information', {
            'fields': ('id', 'serial_number', 'user', 'device_model', 'firmware_version')
        }),
        ('Billing Configuration', {
            'fields': ('billing_mode', 'energy_rate', 'time_rate', 'credit_balance')
        }),
        ('Usage Statistics', {
            'fields': ('total_energy_consumed', 'total_time_used')
        }),
        ('Status', {
            'fields': ('status', 'is_connected', 'load_connected')
        }),
        ('Timestamps', {
            'fields': ('installed_at', 'last_seen', 'last_token_update', 'created_at', 'updated_at')
        }),
    )


@admin.register(MeterEvent)
class MeterEventAdmin(admin.ModelAdmin):
    list_display = ('meter', 'event_type', 'timestamp')
    list_filter = ('event_type', 'timestamp')
    search_fields = ('meter__serial_number', 'description')
    readonly_fields = ('id', 'timestamp')
    date_hierarchy = 'timestamp'


@admin.register(MeterAlert)
class MeterAlertAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'alert_type', 'severity',
        'is_acknowledged', 'is_resolved', 'created_at'
    )
    list_filter = ('alert_type', 'severity', 'is_acknowledged', 'is_resolved')
    search_fields = ('meter__serial_number', 'message')
    readonly_fields = ('id', 'created_at', 'acknowledged_at', 'resolved_at')
    date_hierarchy = 'created_at'
    
    actions = ['mark_as_acknowledged', 'mark_as_resolved']
    
    def mark_as_acknowledged(self, request, queryset):
        for alert in queryset:
            alert.acknowledge()
        self.message_user(request, f"{queryset.count()} alerts marked as acknowledged")
    
    def mark_as_resolved(self, request, queryset):
        for alert in queryset:
            alert.resolve()
        self.message_user(request, f"{queryset.count()} alerts marked as resolved")
    
    mark_as_acknowledged.short_description = "Mark selected alerts as acknowledged"
    mark_as_resolved.short_description = "Mark selected alerts as resolved"


@admin.register(MeterTokenBalance)
class MeterTokenBalanceAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'entry_type', 'source', 'amount',
        'balance_before', 'balance_after', 'created_at'
    )
    list_filter = ('entry_type', 'source', 'created_at')
    search_fields = ('meter__serial_number', 'note', 'token__token_code')
    readonly_fields = ('id', 'created_at')
    date_hierarchy = 'created_at'