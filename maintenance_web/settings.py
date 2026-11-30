import os
import sys
from pathlib import Path

from maintenance_planning.config import Settings

BASE_DIR = Path(__file__).resolve().parent.parent
APP_SETTINGS = Settings.from_env(BASE_DIR / ".env")
MAINTENANCE_DB_PATH = BASE_DIR / "data" / "maintenance.sqlite"

SECRET_KEY = os.getenv(
    "MAINTENANCE_SECRET_KEY",
    "django-insecure-local-development-key",
)
DEBUG = APP_SETTINGS.debug
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "homepage.apps.HomepageConfig",
    "devices.apps.DevicesConfig",
    "maintenance_tasks.apps.MaintenanceTasksConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "maintenance_web.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "homepage.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "maintenance_web.wsgi.application"
ASGI_APPLICATION = "maintenance_web.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "ru-RU"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


INTERNAL_IPS = ["127.0.0.1", "::1"]
DEBUG_TOOLBAR_ENABLED = (
    DEBUG and "pytest" not in sys.modules and "test" not in sys.argv
)
if DEBUG_TOOLBAR_ENABLED:
    INSTALLED_APPS.append("debug_toolbar")
    MIDDLEWARE.insert(1, "debug_toolbar.middleware.DebugToolbarMiddleware")
