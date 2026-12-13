import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_domain_name, validate_ipv4_address

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("SIS_SECRET", "")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5:
    raise ImproperlyConfigured(
        "Set SIS_SECRET to a strong random key of at least 50 characters."
    )
if os.getenv("SIS_LOCAL", "0") not in {"0", "1"}:
    raise ImproperlyConfigured("SIS_LOCAL must be 0 or 1.")
host = os.getenv("SIS_HOST", "localhost").lower()
if host != "localhost":
    try:
        if host.replace(".", "").isdigit():
            validate_ipv4_address(host)
        else:
            validate_domain_name(host)
    except ValidationError as exc:
        raise ImproperlyConfigured(
            "Use a qualified SIS_HOST hostname or IPv4 address."
        ) from exc
ALLOWED_HOSTS = [host, "127.0.0.1"]
TIME_ZONE = os.getenv("SIS_ZONE", "UTC")
try:
    ZoneInfo(TIME_ZONE)
except (ValueError, ZoneInfoNotFoundError) as exc:
    raise ImproperlyConfigured("Use an IANA SIS_ZONE time zone.") from exc
USE_TZ = True
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("PGDATABASE", "sis"),
        "OPTIONS": {
            "connect_timeout": 4,
            "options": "-c statement_timeout=5000 -c lock_timeout=2000",
        },
    }
}
INSTALLED_APPS = ["django.contrib.postgres", "django.contrib.staticfiles", "sis"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ROOT_URLCONF = "sis.views"
STATIC_URL = "/assets/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "assets"]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
    }
]
MIDDLEWARE = [
    "sis.observability.metrics",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
DATA_UPLOAD_MAX_MEMORY_SIZE = 65536
SECURE = os.getenv("SIS_LOCAL") != "1"
SECURE_SSL_REDIRECT = SECURE
SECURE_HSTS_SECONDS = 3600 if SECURE else 0
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE = SECURE
CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "sis.views.csrf_error"
SECURE_REFERRER_POLICY = "no-referrer"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "sis.requests": {"handlers": ["console"], "level": "INFO", "propagate": False}
    },
}
