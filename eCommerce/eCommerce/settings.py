"""
Core Django settings for the project.

Notes:
* Development defaults: DEBUG on, open hosts list, file email backend.
* MariaDB in normal runs, auto-switch to SQLite for test runs (faster
    and avoids external dependency in CI / local tests).
* Media stored under project /media; static served from app static dirs.
* Secrets: replace SECRET_KEY and DB creds for production. Kept inline
    here for the training environment.
"""

from pathlib import Path
from dotenv import load_dotenv
import sys as _sys
import os

# Project base directory (repo root).
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env file if present.
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip() in {"1", "true", "True", "yes", "on"}


def env_list(name, default=None):
    v = os.getenv(name)
    if not v:
        return default or []
    return [p.strip() for p in v.split(",") if p.strip()]


# SECURITY: Get Secret Key from env or use a hardcoded one for dev.
SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-uws8p+z8v)k6w^jwdkvk+^7rvw1map8kd@1%9=x6ts^9mw%*4l",
)

X_CONSUMER_KEY = os.getenv("X_CONSUMER_KEY", "")
X_CONSUMER_SECRET = os.getenv("X_CONSUMER_SECRET", "")

# DO NOT enable DEBUG in production.
DEBUG = os.getenv("DEBUG", "0") == "1"


### PRODUCTION SETTINGS (set in .env)
# Use ''manage.py setup --prod'' to generate settings for production.
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ["127.0.0.1", "localhost"])
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", [])
SITE_URL = os.getenv("SITE_URL", "").rstrip("/")

SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", False)

SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0") or "0")
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS", False
)
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)

_proxy = os.getenv("SECURE_PROXY_SSL_HEADER", "")
if _proxy:
    try:
        name, value = [p.strip() for p in _proxy.split(",", 1)]
        SECURE_PROXY_SSL_HEADER = (name, value)
    except Exception:
        SECURE_PROXY_SSL_HEADER = None
else:
    SECURE_PROXY_SSL_HEADER = None

USE_X_FORWARDED_HOST = env_bool("USE_X_FORWARDED_HOST", False)

# Apps: add third-party apps below when introduced.

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "stores.apps.StoresConfig",
    "django_cryptography",
    "rest_framework",
]

MIDDLEWARE = [  # Order matters; keep security/session first.
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "eCommerce.urls"

TEMPLATES = [  # No global DIRS yet; app templates only.
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "stores.context_processors.cart_count",
            ],
        },
    },
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.BasicAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
}

MEDIA_URL = "/media/"  # Public media URL (served by dev server only)
MEDIA_ROOT = BASE_DIR / "media"  # Where uploads land

WSGI_APPLICATION = "eCommerce.wsgi.application"

EMAIL_BACKEND = (
    "django.core.mail.backends.filebased.EmailBackend"  # Dev: capture
)
EMAIL_FILE_PATH = BASE_DIR / "emails"  # Stored outbound mails


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

ENGINE = os.getenv("DB_ENGINE", "django.db.backends.sqlite3")
if ENGINE.endswith("sqlite3"):
    DATABASES = {
        "default": {
            "ENGINE": ENGINE,
            "NAME": os.getenv("DB_NAME", BASE_DIR / "db.sqlite3"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": ENGINE,
            "NAME": os.getenv("DB_NAME", ""),
            "USER": os.getenv("DB_USER", ""),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "CONN_MAX_AGE": 60,
        }
    }

# Auto-switch to SQLite for test runs (faster, isolated, no external DB).
if any(arg.startswith("test") for arg in _sys.argv):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(BASE_DIR / "test_db.sqlite3"),
    }


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [  # Keep defaults; extend with custom rules if needed.
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "stores" / "static"]  # Extra static sources

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"  # Global PK type
