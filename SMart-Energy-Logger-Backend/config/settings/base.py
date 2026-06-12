import os
from pathlib import Path
from datetime import timedelta
from urllib.parse import parse_qs, unquote, urlparse
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _csv_env(name, default=''):
    return [item.strip() for item in config(name, default=default).split(',') if item.strip()]

SECRET_KEY = config('SECRET_KEY', default='django-insecure-change-this-in-production')

DEBUG = config('DEBUG', default=False, cast=bool)

ALLOWED_HOSTS = _csv_env('ALLOWED_HOSTS', default='localhost,127.0.0.1')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_yasg',
    
    # Local apps
    'users.apps.UsersConfig',
    'meters.apps.MetersConfig',
    'telemetry.apps.TelemetryConfig',
    'payments.apps.PaymentsConfig',
    'tokens.apps.TokensConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
USE_SQLITE = config('USE_SQLITE', default=True, cast=bool)
DATABASE_URL = config('DATABASE_URL', default='')


def _database_config_from_url(database_url):
    parsed = urlparse(database_url)
    scheme = (parsed.scheme or '').lower()

    if scheme in ('postgres', 'postgresql', 'pgsql'):
        engine = 'django.db.backends.postgresql'
    elif scheme == 'sqlite':
        engine = 'django.db.backends.sqlite3'
    else:
        raise ValueError(f'Unsupported DATABASE_URL scheme: {scheme}')

    if engine == 'django.db.backends.sqlite3':
        db_name = parsed.path or '/db.sqlite3'
        return {
            'ENGINE': engine,
            'NAME': db_name,
        }

    query = parse_qs(parsed.query)
    options = {}
    sslmode = query.get('sslmode', [None])[0]
    if sslmode:
        options['sslmode'] = sslmode

    config_map = {
        'ENGINE': engine,
        'NAME': (parsed.path or '').lstrip('/'),
        'USER': unquote(parsed.username or ''),
        'PASSWORD': unquote(parsed.password or ''),
        'HOST': parsed.hostname or '',
        'PORT': str(parsed.port or '5432'),
    }
    if options:
        config_map['OPTIONS'] = options
    return config_map

if DATABASE_URL:
    DATABASES = {
        'default': _database_config_from_url(DATABASE_URL)
    }
elif USE_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME', default='smart_energy_db'),
            'USER': config('DB_USER', default='postgres'),
            'PASSWORD': config('DB_PASSWORD', default='postgres'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
        }
    }

# Cache with Redis (optional - falls back to local memory cache if Redis not available)
REDIS_AVAILABLE = config('REDIS_AVAILABLE', default=False, cast=bool)

if REDIS_AVAILABLE:
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': config('REDIS_URL', default='redis://127.0.0.1:6379/1'),
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            }
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-snowflake',
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 8,
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Nairobi'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom User Model
AUTH_USER_MODEL = 'users.User'

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': (
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ),
    'DEFAULT_RENDERER_CLASSES': (
        'rest_framework.renderers.JSONRenderer',
    ),
    'DATETIME_FORMAT': '%Y-%m-%d %H:%M:%S',
}

# JWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# CORS Settings
CORS_ALLOWED_ORIGINS = _csv_env(
    'CORS_ALLOWED_ORIGINS',
    default='http://localhost:3000,http://localhost:5173'
)

CORS_ALLOW_CREDENTIALS = True

# Celery Configuration (optional - only if Redis/Celery available)
CELERY_BROKER_URL = config('CELERY_BROKER_URL', default='redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default='redis://127.0.0.1:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Africa/Nairobi'

# MQTT Configuration
MQTT_BROKER_HOST = config('MQTT_BROKER_HOST', default='localhost')
MQTT_BROKER_PORT = config('MQTT_BROKER_PORT', default=1883, cast=int)
MQTT_USERNAME = config('MQTT_USERNAME', default='')
MQTT_PASSWORD = config('MQTT_PASSWORD', default='')
MQTT_TOPIC_PREFIX = config('MQTT_TOPIC_PREFIX', default='energy_logger')
MQTT_CONTROL_TOPIC_TEMPLATE = config('MQTT_CONTROL_TOPIC_TEMPLATE', default=f'{MQTT_TOPIC_PREFIX}/{{serial_number}}/control')
MQTT_TRANSPORT = config('MQTT_TRANSPORT', default='tcp')
MQTT_WS_PATH = config('MQTT_WS_PATH', default='/mqtt')
MQTT_USE_TLS = config('MQTT_USE_TLS', default=False, cast=bool)
MQTT_TLS_INSECURE = config('MQTT_TLS_INSECURE', default=False, cast=bool)
MQTT_POWER_TOPIC = config('MQTT_POWER_TOPIC', default='logger/power')
MQTT_ENV_TOPIC = config('MQTT_ENV_TOPIC', default='logger/env')
MQTT_TOKEN_TOPIC = config('MQTT_TOKEN_TOPIC', default='DClogger/Token')
MQTT_DEFAULT_METER_SERIAL = config('MQTT_DEFAULT_METER_SERIAL', default='')
MQTT_REQUIRE_METER_IDENTIFIER = config('MQTT_REQUIRE_METER_IDENTIFIER', default=True, cast=bool)

# M-Pesa Configuration
MPESA_ENVIRONMENT = config('MPESA_ENVIRONMENT', default='sandbox')
MPESA_CONSUMER_KEY = config('MPESA_CONSUMER_KEY', default='')
MPESA_CONSUMER_SECRET = config('MPESA_CONSUMER_SECRET', default='')
MPESA_SHORTCODE = config('MPESA_SHORTCODE', default=174379, cast=int)
MPESA_PASSKEY = config('MPESA_PASSKEY', default='')
MPESA_CALLBACK_URL = config('MPESA_CALLBACK_URL', default='')

# Email Configuration
EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='noreply@smartenergy.com')
FRONTEND_URL = config('FRONTEND_URL', default='')
TOKEN_SECRET_KEY = config('TOKEN_SECRET_KEY', default=SECRET_KEY)
AUTO_VERIFY_USERS = config('AUTO_VERIFY_USERS', default=False, cast=bool)
ENABLE_API_DOCS = config('ENABLE_API_DOCS', default=False, cast=bool)

# SMS Configuration (Africa's Talking)
SMS_API_KEY = config('SMS_API_KEY', default='')
SMS_USERNAME = config('SMS_USERNAME', default='')
SMS_SENDER_ID = config('SMS_SENDER_ID', default='SMARTENERGY')

# Logging
LOG_TO_FILE = config('LOG_TO_FILE', default=False, cast=bool)

log_handlers = {
    'console': {
        'level': 'INFO',
        'class': 'logging.StreamHandler',
        'formatter': 'verbose'
    },
}

if LOG_TO_FILE:
    logs_dir = BASE_DIR / 'logs'
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_handlers['file'] = {
        'level': 'INFO',
        'class': 'logging.handlers.RotatingFileHandler',
        'filename': logs_dir / 'django.log',
        'maxBytes': 1024 * 1024 * 15,  # 15MB
        'backupCount': 10,
        'formatter': 'verbose',
    }

default_logger_handlers = ['console']
if LOG_TO_FILE:
    default_logger_handlers.append('file')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': log_handlers,
    'loggers': {
        'django': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
            'propagate': True,
        },
        'users': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
        },
        'meters': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
        },
        'telemetry': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
        },
        'payments': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
        },
        'tokens': {
            'handlers': default_logger_handlers,
            'level': 'INFO',
        },
    },
}

# System Configuration
LOW_CREDIT_THRESHOLD = config('LOW_CREDIT_THRESHOLD', default=50.0, cast=float)
ENERGY_PRICE_PER_KWH = config('ENERGY_PRICE_PER_KWH', default=20.0, cast=float)
TIME_PRICE_PER_HOUR = config('TIME_PRICE_PER_HOUR', default=10.0, cast=float)
TOKEN_MINIMUM_UNIT = config('TOKEN_MINIMUM_UNIT', default=0.1, cast=float)
TOKEN_ENERGY_PRICE = config('TOKEN_ENERGY_PRICE', default=5.0, cast=float)
TOKEN_TIME_PRICE = config('TOKEN_TIME_PRICE', default=5.0, cast=float)
TOKEN_TIME_MINUTES = config('TOKEN_TIME_MINUTES', default=1, cast=int)

# Swagger Settings
SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header'
        }
    },
    'USE_SESSION_AUTH': False,
    'JSON_EDITOR': True,
}