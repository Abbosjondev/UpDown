import os
import sys
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def env_list(name: str, default: str = '') -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


TESTING = len(sys.argv) > 1 and sys.argv[1] == 'test'

DEBUG = env_bool('DEBUG', False)
PROD = not (DEBUG or TESTING)

SECRET_KEY = os.getenv('SECRET_KEY', '')
if not SECRET_KEY:
    if PROD:
        raise ImproperlyConfigured(
            'SECRET_KEY berilmagan. Yarating: python -c "import secrets; print(secrets.token_urlsafe(50))"'
        )
    SECRET_KEY = 'insecure-dev-key-do-not-use-in-production'
elif PROD and len(SECRET_KEY) < 32:
    raise ImproperlyConfigured('SECRET_KEY juda qisqa (kamida 32 belgi bo\'lsin).')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

BOT_TOKEN = os.getenv('BOT_TOKEN', '')
TELEGRAM_WEBHOOK_SECRET = os.getenv('TELEGRAM_WEBHOOK_SECRET', '')
TELEGRAM_API_URL = os.getenv('TELEGRAM_API_URL', 'https://api.telegram.org').rstrip('/')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'rest_framework',
    'rest_framework_simplejwt',

    'monitors',
    'users',
    'tgbot',
    'checker',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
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
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

if os.getenv('DB_NAME'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME'),
            'USER': os.getenv('DB_USER', ''),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', 'localhost'),
            'PORT': os.getenv('DB_PORT', '5432'),
            'CONN_MAX_AGE': env_int('DB_CONN_MAX_AGE', 60),
            'CONN_HEALTH_CHECKS': True,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_USER_MODEL = 'users.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')

if TESTING:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
        }
    }

# --- Reverse proxy (Caddy/nginx) orqasida ---------------------------------------------------
# NUM_PROXIES — ilova oldidagi ishonchli proksilar soni (Caddy/nginx = 1; Cloudflare + nginx = 2).
# Bu qiymat bo'lmasa, throttling hamma foydalanuvchini bitta (proksi) IP deb hisoblaydi yoki
# soxta X-Forwarded-For ga aldanadi.
NUM_PROXIES = env_int('NUM_PROXIES', 1)
if env_bool('USE_X_FORWARDED_PROTO', PROD):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# --- HTTPS / cookie xavfsizligi (faqat productionda) -----------------------------------------
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', PROD)
SECURE_REDIRECT_EXEMPT = [r'^api/v1/health/$']  # docker healthcheck HTTP bilan keladi
SECURE_HSTS_SECONDS = env_int('SECURE_HSTS_SECONDS', 2592000 if PROD else 0)  # 30 kun
SESSION_COOKIE_SECURE = PROD
CSRF_COOKIE_SECURE = PROD
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_RENDERER_CLASSES': (
        ['rest_framework.renderers.JSONRenderer']
        + (['rest_framework.renderers.BrowsableAPIRenderer'] if DEBUG else [])
    ),
    'NUM_PROXIES': NUM_PROXIES,
    'DEFAULT_THROTTLE_RATES': {
        'otp': os.getenv('OTP_THROTTLE_RATE', '10/min'),
        'login': os.getenv('LOGIN_THROTTLE_RATE', '10/min'),
        'refresh': os.getenv('REFRESH_THROTTLE_RATE', '60/min'),
        'public_check': os.getenv('PUBLIC_CHECK_RATE', '30/min'),
        'user': os.getenv('USER_THROTTLE_RATE', '300/min'),
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    # Har yangilashda yangi refresh token beriladi: faol foydalanuvchi qayta kirishga majbur bo'lmaydi.
    'ROTATE_REFRESH_TOKENS': True,
    'UPDATE_LAST_LOGIN': False,
}

# Frontend (components/login) ham 6 xonali kod kutadi.
OTP_LENGTH = env_int('OTP_LENGTH', 6)
OTP_TTL_SECONDS = env_int('OTP_TTL_SECONDS', 600)

MONITOR_FAILURE_THRESHOLD = env_int('MONITOR_FAILURE_THRESHOLD', 3)
MAX_MONITORS_PER_USER = env_int('MAX_MONITORS_PER_USER', 50)
PINGLOG_RETENTION_DAYS = env_int('PINGLOG_RETENTION_DAYS', 30)
PUBLICCHECK_RETENTION_DAYS = env_int('PUBLICCHECK_RETENTION_DAYS', 3)

# --- Ommaviy tekshiruv (landing) -------------------------------------------------------------
PUBLIC_CHECK_TIMEOUT = env_int('PUBLIC_CHECK_TIMEOUT', 10)
PUBLIC_CHECK_HOST_LIMIT = env_int('PUBLIC_CHECK_HOST_LIMIT', 10)  # bitta saytni daqiqasiga ko'pi bilan
CHECKER_USER_AGENT = os.getenv('CHECKER_USER_AGENT', 'UpDownBot/1.0 (+https://updown.devlabs.uz)')
# Server joylashuvi uchun .mmdb bazalar (ixtiyoriy). Bo'sh bo'lsa faqat IP ko'rsatiladi.
GEOIP_CITY_DB = os.getenv('GEOIP_CITY_DB', '')
GEOIP_ASN_DB = os.getenv('GEOIP_ASN_DB', '')

CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL') or REDIS_URL
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND') or REDIS_URL
# Cron jadvallar (masalan "har kuni 09:00") shu vaqt zonasida hisoblanadi. Frontend ham "Toshkent vaqti" deb ko'rsatadi.
CELERY_TIMEZONE = os.getenv('MONITOR_TIMEZONE', 'Asia/Tashkent')
CELERY_TASK_TIME_LIMIT = 120
CELERY_TASK_ALWAYS_EAGER = env_bool('CELERY_TASK_ALWAYS_EAGER', False)  # faqat lokal sinov uchun (worker/Redis broker'siz)
CELERY_TASK_IGNORE_RESULT = True  # natijalar hech qayerda o'qilmaydi: Redis to'lib ketmasin
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

CELERY_BEAT_SCHEDULE = {
    'check-all-monitors-every-minute': {
        'task': 'monitors.tasks.check_all_monitors',
        'schedule': 60.0,
    },
    'cleanup-old-ping-logs-daily': {
        'task': 'monitors.tasks.cleanup_old_ping_logs',
        'schedule': 24 * 60 * 60.0,
    },
    'cleanup-old-public-checks-daily': {
        'task': 'monitors.tasks.cleanup_old_public_checks',
        'schedule': 24 * 60 * 60.0,
    },
}

LANGUAGE_CODE = 'uz'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '%(asctime)s %(levelname)s [%(name)s] %(message)s'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
    },
    'root': {'handlers': ['console'], 'level': os.getenv('LOG_LEVEL', 'INFO')},
    'loggers': {
        # INFO darajasida httpx har so'rovning to'liq URL ini yozadi, jumladan Telegram bot tokenini (/bot<TOKEN>/...).
        'httpx': {'level': 'WARNING'},
        'httpcore': {'level': 'WARNING'},
    },
}
