from decimal import Decimal
from datetime import datetime, timedelta
from django.utils import timezone
import random
import string


def format_phone_number(phone):
    """Format phone number to 254XXXXXXXXX"""
    if not phone:
        return None
    
    # Remove any non-digit characters
    phone = ''.join(filter(str.isdigit, phone))
    
    # Convert to 254 format
    if phone.startswith('0'):
        return '254' + phone[1:]
    elif phone.startswith('254'):
        return phone
    elif phone.startswith('+254'):
        return phone[1:]
    elif len(phone) == 9:
        return '254' + phone
    
    return phone


def calculate_energy_cost(energy_kwh, rate_per_kwh):
    """Calculate energy cost"""
    return Decimal(str(energy_kwh)) * Decimal(str(rate_per_kwh))


def calculate_time_cost(hours, rate_per_hour):
    """Calculate time-based cost"""
    return Decimal(str(hours)) * Decimal(str(rate_per_hour))


def generate_reference_number(prefix='REF'):
    """Generate unique reference number"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"{prefix}-{timestamp}-{random_str}"


def calculate_date_range(period='daily'):
    """Calculate date range for statistics"""
    end_date = timezone.now()
    
    if period == 'hourly':
        start_date = end_date - timedelta(hours=24)
    elif period == 'daily':
        start_date = end_date - timedelta(days=30)
    elif period == 'weekly':
        start_date = end_date - timedelta(weeks=12)
    elif period == 'monthly':
        start_date = end_date - timedelta(days=365)
    else:
        start_date = end_date - timedelta(days=7)
    
    return start_date, end_date


def format_currency(amount):
    """Format currency for display"""
    return f"KES {amount:,.2f}"


def format_energy(kwh):
    """Format energy for display"""
    return f"{kwh:.3f} kWh"


def format_power(watts):
    """Format power for display"""
    if watts >= 1000:
        return f"{watts/1000:.2f} kW"
    return f"{watts:.0f} W"


def format_duration(hours):
    """Format duration for display"""
    if hours < 1:
        minutes = int(hours * 60)
        return f"{minutes} minutes"
    elif hours < 24:
        return f"{hours:.1f} hours"
    else:
        days = int(hours / 24)
        remaining_hours = hours % 24
        return f"{days} days, {remaining_hours:.0f} hours"


def is_business_hours():
    """Check if current time is within business hours (8 AM - 6 PM EAT)"""
    now = timezone.now()
    return 8 <= now.hour < 18


def get_next_business_day():
    """Get next business day (Monday-Friday)"""
    now = timezone.now()
days_ahead = 1

while True:
    next_day = now + timedelta(days=days_ahead)
    if next_day.weekday() < 5:  # Monday-Friday
        return next_day.replace(hour=8, minute=0, second=0, microsecond=0)
    days_ahead += 1
    def paginate_queryset(queryset, page, page_size=20):
"""Simple pagination helper"""
start = (page - 1) * page_size
end = start + page_size
return {
    'results': list(queryset[start:end]),
    'count': queryset.count(),
    'page': page,
    'page_size': page_size,
    'total_pages': (queryset.count() + page_size - 1) // page_size
}