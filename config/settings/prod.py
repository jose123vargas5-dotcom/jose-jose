"""Configuración de producción: hereda de `base` y endurece seguridad, caché y estáticos."""

from copy import deepcopy

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "Falta la variable de entorno ALLOWED_HOSTS en producción. "
        "Defínela en el archivo .env (ver .env.example)."
    )

if not ADMIN_URL or ADMIN_URL == 'admin/':
    raise ImproperlyConfigured(
        "Falta configurar una ruta oculta en ADMIN_URL para producción "
        "(distinta de 'admin/'). Defínela en el archivo .env (ver .env.example)."
    )

# Proxy inverso TLS y endurecimiento HTTPS/HSTS/cookies
if env.bool('USE_X_FORWARDED_PROTO', default=True):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', default=True)
SECURE_HSTS_PRELOAD = env.bool('SECURE_HSTS_PRELOAD', default=True)
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

# Archivos estáticos con manifiesto hash (requiere `manage.py collectstatic`)
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage',
    },
}

# Caché compartida entre workers WSGI para que RateLimitMiddleware sea consistente
_redis_url = env('REDIS_URL', default='').strip()
if _redis_url:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': _redis_url,
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
            'LOCATION': env('CACHE_DIR', default=str(BASE_DIR / '.cache')),
        }
    }

# Correo de producción vía MAILERS (Django 6.1)
_email_use_ssl = env.bool('EMAIL_USE_SSL', default=False)
_email_use_tls = env.bool('EMAIL_USE_TLS', default=not _email_use_ssl)
if _email_use_ssl and _email_use_tls:
    raise ImproperlyConfigured(
        "EMAIL_USE_TLS y EMAIL_USE_SSL no pueden estar ambos activos al mismo tiempo "
        "(ver .env.example)."
    )

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {
            'host': env('EMAIL_HOST', default='localhost'),
            'port': env.int('EMAIL_PORT', default=465 if _email_use_ssl else 587),
            'username': env('EMAIL_HOST_USER', default=''),
            'password': env('EMAIL_HOST_PASSWORD', default=''),
            'use_tls': _email_use_tls,
            'use_ssl': _email_use_ssl,
            'timeout': env.int('EMAIL_TIMEOUT', default=10),
        },
    },
}
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='no-reply@localhost')
SERVER_EMAIL = env('SERVER_EMAIL', default=DEFAULT_FROM_EMAIL)

LOGGING = deepcopy(LOGGING)
LOGGING['root']['level'] = 'WARNING'
