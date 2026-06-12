from .base import *
from django.core.exceptions import ImproperlyConfigured

DEBUG = True

ALLOWED_HOSTS = [host.strip() for host in config('ALLOWED_HOSTS', default='').split(',') if host.strip()]

# SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
# USE_X_FORWARDED_HOST = True

# Security settings
# SECURE_SSL_REDIRECT = True
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True
# SECURE_BROWSER_XSS_FILTER = True
# SECURE_CONTENT_TYPE_NOSNIFF = True
# X_FRAME_OPTIONS = 'DENY'

# HSTS settings
# SECURE_HSTS_SECONDS = 31536000
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_HSTS_PRELOAD = True

# Render production: require a PostgreSQL DATABASE_URL to avoid mixed DB_* configs.
if not DATABASE_URL:
    raise ImproperlyConfigured('DATABASE_URL must be set in production.')

# Force PostgreSQL in production.
if DATABASES['default'].get('ENGINE') != 'django.db.backends.postgresql':
    raise ImproperlyConfigured('DATABASE_URL must use a PostgreSQL scheme (postgres:// or postgresql://).')