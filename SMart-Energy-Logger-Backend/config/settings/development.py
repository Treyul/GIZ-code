from .base import *

DEBUG = True
AUTO_VERIFY_USERS = True
ENABLE_API_DOCS = True

ALLOWED_HOSTS = ['*']

# Development-specific settings
INTERNAL_IPS = [
    '127.0.0.1',
]

# Email backend for development
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Disable password validators in development
AUTH_PASSWORD_VALIDATORS = []