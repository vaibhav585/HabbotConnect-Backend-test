from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "HABOTCONNECT_SECRET_KEY", "django-insecure-assessment-only"
)
DEBUG = os.environ.get("HABOTCONNECT_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "bookings",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "bookings.logging.RequestIdMiddleware",
]

ROOT_URLCONF = "habotconnect.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "habotconnect.wsgi.application"
ASGI_APPLICATION = "habotconnect.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": os.environ.get(
            "HABOTCONNECT_DB_ENGINE", "django.db.backends.sqlite3"
        ),
        "NAME": os.environ.get("HABOTCONNECT_DB_NAME", str(BASE_DIR / "db.sqlite3")),
        "USER": os.environ.get("HABOTCONNECT_DB_USER", ""),
        "PASSWORD": os.environ.get("HABOTCONNECT_DB_PASSWORD", ""),
        "HOST": os.environ.get("HABOTCONNECT_DB_HOST", ""),
        "PORT": os.environ.get("HABOTCONNECT_DB_PORT", ""),
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "bookings.logging.JsonFormatter",
        }
    },
    "filters": {
        "request_id": {
            "()": "bookings.logging.RequestIdFilter",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_id"],
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}
