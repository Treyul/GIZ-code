from django.contrib import admin
from .models import EnergyToken


@admin.register(EnergyToken)
class EnergyTokenAdmin(admin.ModelAdmin):
    list_display = (
        'token_code', 'meter', 'token_type', 'value',
        'status', 'generated_at', 'applied_at'
    )
    list_filter = ('token_type', 'status', 'generated_at')
    search_fields = ('token_code', 'meter__serial_number')
    readonly_fields = ('id', 'generated_at', 'applied_at')
    date_hierarchy = 'generated_at'
    
    fieldsets = (
        ('Token Information', {
            'fields': ('id', 'token_code', 'meter', 'token_type', 'value')
        }),
        ('Status', {
            'fields': ('status', 'expires_at')
        }),
        ('Timestamps', {
            'fields': ('generated_at', 'applied_at')
        }),
        ('Metadata', {
            'fields': ('generated_by',)
        }),
    )