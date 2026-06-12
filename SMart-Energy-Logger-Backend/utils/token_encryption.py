"""
Enhanced Token Encryption Module
Provides encryption/decryption of token data with embedded metadata (amount, timestamp, checksum)
"""

from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib
import json
from datetime import datetime
import os


class TokenEncryptionManager:
    """Manages token encryption with embedded metadata"""
    
    @staticmethod
    def get_master_key():
        """
        Get master encryption key from environment
        For production, consider using Hardware Security Module (HSM)
        """
        # Try custom secure key first, fallback to environment variable
        key_source = os.getenv('TOKEN_MASTER_KEY')
        
        if key_source:
            # If key is provided directly, use it
            key = key_source.encode() if isinstance(key_source, str) else key_source
        else:
            # Fallback: derive from SECRET_KEY
            key = settings.SECRET_KEY.encode()
        
        # Generate Fernet-compatible key
        derived_key = hashlib.sha256(key).digest()
        return base64.urlsafe_b64encode(derived_key)
    
    @staticmethod
    def encrypt_token_data(amount, token_type='ENERGY', meter_serial=None):
        """
        Encrypt token data with metadata
        
        Args:
            amount: Token amount (credit value or hours)
            token_type: 'ENERGY' or 'TIME'
            meter_serial: Meter serial number (for additional verification)
        
        Returns:
            dict: {
                'encrypted_data': encrypted string,
                'checksum': verification checksum
            }
        """
        try:
            master_key = TokenEncryptionManager.get_master_key()
            f = Fernet(master_key)
            
            # Create payload with metadata
            payload = {
                'amount': float(amount),
                'token_type': token_type,
                'timestamp': datetime.utcnow().isoformat(),
                'meter_serial': meter_serial,
            }
            
            payload_json = json.dumps(payload)
            
            # Encrypt the payload
            encrypted = f.encrypt(payload_json.encode())
            encrypted_str = encrypted.decode()
            
            # Create checksum for verification
            checksum = hashlib.sha256(payload_json.encode()).hexdigest()[:16]
            
            return {
                'encrypted_data': encrypted_str,
                'checksum': checksum,
                'payload': payload  # Store payload for reference (optional)
            }
        except Exception as e:
            import logging
            logging.error(f"Token encryption error: {str(e)}")
            return None
    
    @staticmethod
    def decrypt_token_data(encrypted_data):
        """
        Decrypt token data
        Note: Only backend can decrypt. Hardware chip has separate decryption logic.
        
        Args:
            encrypted_data: Encrypted string from token
        
        Returns:
            dict: Decrypted payload with amount, timestamp, token_type
        """
        try:
            master_key = TokenEncryptionManager.get_master_key()
            f = Fernet(master_key)
            
            decrypted = f.decrypt(encrypted_data.encode())
            payload = json.loads(decrypted.decode())
            
            return payload
        except Exception as e:
            import logging
            logging.error(f"Token decryption error: {str(e)}")
            return None
    
    @staticmethod
    def verify_token_checksum(encrypted_data, checksum):
        """
        Verify token checksum
        
        Args:
            encrypted_data: Encrypted string
            checksum: Checksum to verify against
        
        Returns:
            bool: True if checksum is valid
        """
        try:
            payload = TokenEncryptionManager.decrypt_token_data(encrypted_data)
            if not payload:
                return False
            
            payload_json = json.dumps(payload, sort_keys=True)
            computed_checksum = hashlib.sha256(payload_json.encode()).hexdigest()[:16]
            
            return computed_checksum == checksum
        except Exception as e:
            import logging
            logging.error(f"Checksum verification error: {str(e)}")
            return False
