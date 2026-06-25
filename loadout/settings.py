"""
Django settings for the Loadout project.

Configuration is environment-driven (12-factor, spec §9). Sensible local
defaults are provided so the app runs out of the box in development, but every
deployment-relevant value can be overridden via environment variables:

    SECRET_KEY, DEBUG, ALLOWED_HOSTS, DATA_DIR, BASE_URL

The SQLite database and uploaded media both live under DATA_DIR, so a single
mounted Docker volume keeps all state across rebuilds (spec §9).
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    """Read an environment variable, falling back to a default."""
    return os.environ.get(name, default)


def env_bool(name, default=False):
    """Read a boolean environment variable (1/true/yes/on are truthy)."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=None):
    """Read a comma-separated environment variable into a list."""
    raw = os.environ.get(name)
    if not raw:
        return list(default or [])
    return [item.strip() for item in raw.split(",") if item.strip()]


# Where all mutable state lives (DB + media). One env var, one Docker volume.
DATA_DIR = Path(env("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)


# --- Security -------------------------------------------------------------

SECRET_KEY = env("SECRET_KEY", "django-insecure-dev-only-change-me")

DEBUG = env_bool("DEBUG", True)

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ["localhost", "127.0.0.1"])

# Public base URL used when encoding QR codes (spec §7.2). If unset, the
# resolver encodes the bare code instead of a full URL.
BASE_URL = env("BASE_URL", "")

# Numeric barcode bands (MS11 §8). Each entity draws numbers from its own band;
# the band a number falls in tells the resolver which table to look in. Bases
# are configurable; keep them far enough apart for expected volumes.
BARCODE_BANDS = {
    "asset": int(env("BARCODE_BASE_ASSET", 1_000_000)),
    "container": int(env("BARCODE_BASE_CONTAINER", 2_000_000)),
    "loan": int(env("BARCODE_BASE_LOAN", 3_000_000)),
    "picklist": int(env("BARCODE_BASE_PICKLIST", 4_000_000)),
    "bulk_type": int(env("BARCODE_BASE_BULK_TYPE", 5_000_000)),
}


# --- Applications ---------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party (MS9.5 API)
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    # Loadout apps (spec §10)
    "core",
    "assets",
    "locations",
    "containers",
    "loans",
    "service",
    "documents",
]

# --- REST framework (MS9.5) ----------------------------------------------
# Same-origin session auth + CSRF (no JWT); everything requires login;
# every list endpoint is paginated and filterable.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Loadout API",
    "DESCRIPTION": "REST API for the Loadout SPA (MS9.5).",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serves static + the SPA bundle same-origin (MS10).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "loadout.urls"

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
            ],
        },
    },
]

WSGI_APPLICATION = "loadout.wsgi.application"


# --- Database (SQLite + WAL, spec §9) -------------------------------------
# WAL and related pragmas are applied per-connection in core.db via the
# connection_created signal (see core/apps.py).

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": env("DB_PATH", DATA_DIR / "loadout.sqlite3"),
        "OPTIONS": {
            "timeout": 20,
        },
    }
}


# --- Auth -----------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Login is required everywhere (spec §9). The admin login is reused for now.
LOGIN_URL = "admin:login"
LOGIN_REDIRECT_URL = "/"


# --- Internationalization -------------------------------------------------
# UI is Danish (spec §2); da-dk also gives the Django admin in Danish for free.
# Store UTC, display Europe/Copenhagen (spec §9).

LANGUAGE_CODE = "da-dk"
TIME_ZONE = "Europe/Copenhagen"
USE_I18N = True
USE_TZ = True


# --- Static & media -------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The built React bundle (vite build, base "/static/") is collected too, so the
# whole app ships as one set of static files. The dir only exists after a build
# (production / CI); in dev the SPA is served by Vite, so include it only if
# present.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
STATICFILES_DIRS = [BASE_DIR / "static"]
if FRONTEND_DIST.exists():
    STATICFILES_DIRS.append(FRONTEND_DIST)

# WhiteNoise compresses static files. We use the non-manifest variant because
# Vite already content-hashes the SPA bundle; the manifest storage would hash
# again and break the hashed asset URLs already baked into index.html.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

MEDIA_URL = "media/"
MEDIA_ROOT = DATA_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
