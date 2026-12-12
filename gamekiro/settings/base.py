from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY", default="django-insecure-changeme-in-prod")

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@gamekiro.local")
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
SITE_URL = env("SITE_URL", default="http://localhost:8000")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# --- Google sign-in -------------------------------------------------------------
# "Continue with Google" is hidden on the login/signup pages whenever either of
# these is unset — see accounts/google_oauth.py for the OAuth flow.
GOOGLE_OAUTH_CLIENT_ID = env("GOOGLE_OAUTH_CLIENT_ID", default=None)
GOOGLE_OAUTH_CLIENT_SECRET = env("GOOGLE_OAUTH_CLIENT_SECRET", default=None)


DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "django.contrib.postgres",
    "django.contrib.sitemaps",
    "django_htmx",
    "taggit",
    "widget_tweaks",
    "django_celery_beat",
    "django_celery_results",
    "axes",
]

LOCAL_APPS = [
    "core",
    "accounts",
    "forum",
    "reactions",
    "moderation",
    "social",
    "messaging",
    "notifications",
    "reputation",
    "gamification",
    "games",
    "news",
    "marketplace",
    "tournaments",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.WWWRedirectMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

ROOT_URLCONF = "gamekiro.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.seo",
            ],
        },
    },
]

WSGI_APPLICATION = "gamekiro.wsgi.application"
ASGI_APPLICATION = "gamekiro.asgi.application"


DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
    )
}

# select_for_update() is a SILENT no-op on SQLite (no exception — the whole clause is
# skipped), and the marketplace's checkout transaction reads then writes in the same
# atomic block. SQLite's default BEGIN DEFERRED only takes a lock on first write, so a
# read-then-write can fail an immediate SQLITE_BUSY without honouring busy_timeout.
# BEGIN IMMEDIATE takes the write lock up front instead. WAL lets readers proceed
# during a writer. This only matters for dev/CI — production must run PostgreSQL
# (see marketplace/checks.py).
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    DATABASES["default"].setdefault("OPTIONS", {}).update(
        {
            "transaction_mode": "IMMEDIATE",
            "init_command": (
                "PRAGMA journal_mode=WAL;"
                "PRAGMA synchronous=NORMAL;"
                "PRAGMA busy_timeout=5000;"
                "PRAGMA foreign_keys=ON;"
            ),
        }
    )


LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "core:home"


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o644

AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
AXES_RESET_ON_SUCCESS = True

ADMIN_URL = env("DJANGO_ADMIN_URL", default="admin/")


CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = "django-db"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# --- Marketplace ---------------------------------------------------------------
MARKETPLACE_ENABLED = env.bool("MARKETPLACE_ENABLED", default=False)
MARKETPLACE_CURRENCY = env("MARKETPLACE_CURRENCY", default="USD")
MARKETPLACE_KEY_ENC_KEY = env("MARKETPLACE_KEY_ENC_KEY", default=None)
MARKETPLACE_SUPPORT_EMAIL = env("MARKETPLACE_SUPPORT_EMAIL", default="support@gamekiro.local")
MARKETPLACE_USE_CELERY = env.bool("MARKETPLACE_USE_CELERY", default=False)
MARKETPLACE_RESERVATION_TTL_MINUTES = env.int("MARKETPLACE_RESERVATION_TTL_MINUTES", default=35)
MARKETPLACE_ALLOW_SQLITE = env.bool("MARKETPLACE_ALLOW_SQLITE", default=False)
MARKETPLACE_ALLOW_MOCK = False
MARKETPLACE_MOCK_WEBHOOK_SECRET = env("MARKETPLACE_MOCK_WEBHOOK_SECRET", default=None)

PAYMENT_PROVIDERS_ENABLED = env.list("PAYMENT_PROVIDERS_ENABLED", default=[])

STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default=None)
STRIPE_WEBHOOK_SECRETS = [s for s in env.list("STRIPE_WEBHOOK_SECRETS", default=[]) if s]
STRIPE_API_VERSION = env("STRIPE_API_VERSION", default=None)

PAYPAL_ENV = env("PAYPAL_ENV", default="sandbox")
PAYPAL_CLIENT_ID = env("PAYPAL_CLIENT_ID", default=None)
PAYPAL_CLIENT_SECRET = env("PAYPAL_CLIENT_SECRET", default=None)
PAYPAL_WEBHOOK_ID = env("PAYPAL_WEBHOOK_ID", default=None)

# --- Marketplace fraud & abuse controls ---------------------------------------
# How many reverse proxies in front of this app append to X-Forwarded-For.
# 0 (default) means: never trust X-Forwarded-For, use REMOTE_ADDR only — the
# safe default, since a client can put anything in that header themselves.
MARKETPLACE_TRUSTED_PROXY_COUNT = env.int("MARKETPLACE_TRUSTED_PROXY_COUNT", default=0)
MARKETPLACE_REQUIRE_VERIFIED_EMAIL = env.bool("MARKETPLACE_REQUIRE_VERIFIED_EMAIL", default=True)
MARKETPLACE_MAX_ORDERS_PER_DAY = env.int("MARKETPLACE_MAX_ORDERS_PER_DAY", default=20)
MARKETPLACE_MAX_PAYMENT_FAILURES = env.int("MARKETPLACE_MAX_PAYMENT_FAILURES", default=5)
MARKETPLACE_PAYMENT_FAILURE_COOLDOWN_MINUTES = env.int(
    "MARKETPLACE_PAYMENT_FAILURE_COOLDOWN_MINUTES", default=30
)
MARKETPLACE_HIGH_VALUE_REVIEW_MINOR = env.int("MARKETPLACE_HIGH_VALUE_REVIEW_MINOR", default=20000)
MARKETPLACE_FIRST_ORDER_REVIEW_MINOR = env.int("MARKETPLACE_FIRST_ORDER_REVIEW_MINOR", default=5000)
MARKETPLACE_WEBHOOK_MAX_BODY_BYTES = env.int("MARKETPLACE_WEBHOOK_MAX_BODY_BYTES", default=262144)
