import hashlib
import hmac
from datetime import datetime
from django.conf import settings
from utils.token_encryption import TokenEncryptionManager


# OpenPAYGo Token Implementation (SipHash-2-4 based)
# This is a simplified implementation. For production, use the official OpenPAYGo library.

SECRET_KEY = getattr(settings, 'TOKEN_SECRET_KEY', settings.SECRET_KEY).encode()


def generate_openpaygo_token(serial_number, value, token_type='ENERGY'):
    """
    Generate OpenPAYGo compatible token
    
    Args:
        serial_number: Device serial number
        value: Credit value (KES or hours)
        token_type: 'ENERGY' or 'TIME'
    
    Returns:
        dict: {
            'token_code': 9-digit code,
            'encrypted_data': encrypted metadata,
            'checksum': verification checksum
        }
    """
    # Create payload for OpenPAYGo code generation
    payload = f"{serial_number}:{value}:{token_type}:{datetime.now().timestamp()}"
    
    # Generate HMAC
    signature = hmac.new(
        SECRET_KEY,
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    
    # Take first 9 characters and convert to numeric
    token_numeric = ''.join([str(ord(c) % 10) for c in signature[:9]])
    
    # Format as XXX-XXX-XXX
    token_code = f"{token_numeric[:3]}-{token_numeric[3:6]}-{token_numeric[6:9]}"
    
    # Encrypt metadata with token encryption manager
    encrypted_metadata = TokenEncryptionManager.encrypt_token_data(
        amount=value,
        token_type=token_type,
        meter_serial=serial_number
    )
    
    return {
        'token_code': token_code,
        'encrypted_data': encrypted_metadata['encrypted_data'],
        'checksum': encrypted_metadata['checksum'],
    }


def verify_openpaygo_token(token_code, serial_number):
    """
    Verify OpenPAYGo token
    
    Args:
        token_code: Token code to verify
        serial_number: Device serial number
    
    Returns:
        Tuple: (is_valid, value, token_type)
    """
    # Remove formatting
    token_numeric = token_code.replace('-', '').replace(' ', '')
    
    if len(token_numeric) != 9 or not token_numeric.isdigit():
        return False, None, None
    
    # Check token in database
    from .models import EnergyToken
    from meters.models import Meter
    
    try:
        meter = Meter.objects.get(serial_number=serial_number)
        token = EnergyToken.objects.get(
            token_code=token_code,
            meter=meter,
            status='GENERATED'
        )
        
        if token.is_valid():
            return True, float(token.value), token.token_type
        else:
            return False, None, None
    
    except (Meter.DoesNotExist, EnergyToken.DoesNotExist):
        return False, None, None


def decrypt_token_metadata(encrypted_data):
    """
    Decrypt token metadata (for backend use only)
    Hardware chip has separate decryption logic
    
    Args:
        encrypted_data: Encrypted string from token
    
    Returns:
        dict: Decrypted payload with amount, timestamp, token_type
    """
    return TokenEncryptionManager.decrypt_token_data(encrypted_data)


def verify_token_checksum(encrypted_data, checksum):
    """
    Verify token checksum for data integrity
    
    Args:
        encrypted_data: Encrypted string
        checksum: Checksum to verify
    
    Returns:
        bool: True if checksum is valid
    """
    return TokenEncryptionManager.verify_token_checksum(encrypted_data, checksum)


def generate_simple_token(value, length=9):
    """
    Generate simple numeric token (fallback method)
    
    Args:
        value: Credit value
        length: Token length (default 9)
    
    Returns:
        Numeric token code
    """
    import random
    import string
    
    # Generate random numeric token
    token = ''.join(random.choices(string.digits, k=length))
    
    # Format as XXX-XXX-XXX for 9-digit tokens
    if length == 9:
        return f"{token[:3]}-{token[3:6]}-{token[6:9]}"
    
    return token