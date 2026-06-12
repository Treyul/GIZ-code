from django.contrib import admin
from .models import TelemetryData, TelemetryAggregate, DeviceDiagnostic


@admin.register(TelemetryData)
class TelemetryDataAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'voltage', 'current', 'power', 'energy',
        'temperature', 'humidity', 'pressure', 'load_status', 'server_timestamp'
    )
    list_filter = ('load_status', 'server_timestamp')
    search_fields = ('meter__serial_number',)
    readonly_fields = ('id', 'server_timestamp')
    date_hierarchy = 'server_timestamp'
    
    def has_add_permission(self, request):
        return False


@admin.register(TelemetryAggregate)
class TelemetryAggregateAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'period', 'avg_voltage', 'avg_current',
        'total_energy', 'sample_count', 'period_start'
    )
    list_filter = ('period', 'period_start')
    search_fields = ('meter__serial_number',)
    readonly_fields = ('id', 'created_at')
    date_hierarchy = 'period_start'


@admin.register(DeviceDiagnostic)
class DeviceDiagnosticAdmin(admin.ModelAdmin):
    list_display = (
        'meter', 'error_code', 'voltage_sensor_ok', 'current_sensor_ok',
        'gsm_ok', 'sd_card_present', 'timestamp'
    )
    list_filter = (
        'voltage_sensor_ok', 'current_sensor_ok', 'gsm_ok',
        'sd_card_present', 'timestamp'
    )
    search_fields = ('meter__serial_number', 'error_code', 'error_message')
    readonly_fields = ('id', 'timestamp')
    date_hierarchy = 'timestamp'