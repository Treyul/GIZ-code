from django.core.exceptions import ValidationError
import re


def validate_phone_number(value):
    """Validate Kenyan phone number format"""
    pattern = r'^(254|\+254|0)?[17]\d{8}$'
    if not re.match(pattern, value):
        raise ValidationError(
            '%(value)s is not a valid Kenyan phone number',
            params={'value': value},
        )


def validate_serial_number(value):
    """Validate meter serial number format"""
    pattern = r'^[A-Z0-9]{8,20}$'
    if not re.match(pattern, value):
        raise ValidationError(
            'Serial number must be 8-20 characters long and contain only uppercase letters and numbers'
        )


def validate_gps_coordinate(value, coord_type='latitude'):
    """Validate GPS coordinates"""
    try:
        coord = float(value)
        if coord_type == 'latitude':
            if not -90 <= coord <= 90:
                raise ValidationError('Latitude must be between -90 and 90')
        elif coord_type == 'longitude':
            if not -180 <= coord <= 180:
                raise ValidationError('Longitude must be between -180 and 180')
    except (ValueError, TypeError):
        raise ValidationError(f'Invalid {coord_type} value')


def validate_token_code(value):
    """Validate token code format"""
    # Remove spaces and dashes
    clean_value = value.replace(' ', '').replace('-', '')
    
    if not clean_value.isdigit():
        raise ValidationError('Token code must contain only digits')
    
    if len(clean_value) != 9:
        raise ValidationError('Token code must be 9 digits long')