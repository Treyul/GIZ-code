from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib


def get_encryption_key():
    """Get or generate encryption key"""
    # Use SECRET_KEY to generate consistent encryption key
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return base64.urlsafe_b64encode(key)


def encrypt_data(data):
    """Encrypt sensitive data"""
    try:
        f = Fernet(get_encryption_key())
        encrypted = f.encrypt(str(data).encode())
        return encrypted.decode()
    except Exception as e:
        import logging
        logging.error(f"Encryption error: {str(e)}")
        return None


def decrypt_data(encrypted_data):
    """Decrypt sensitive data"""
    try:
        f = Fernet(get_encryption_key())
        decrypted = f.decrypt(encrypted_data.encode())
        return decrypted.decode()
    except Exception as e:
        import logging
        logging.error(f"Decryption error: {str(e)}")
        return None


def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()


def verify_hash(data, hashed_data):
    """Verify hashed data"""
    return hash_password(data) == hashed_data