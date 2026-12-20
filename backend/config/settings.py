import warnings
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env.bool("DJANGO_DEBUG", default=False)
SECRET_KEY = env("DJANGO_SECRET_KEY", default="" if not DEBUG else "django-insecure-local-development-only-change-me")
if not SECRET_KEY or (
    not DEBUG
    and (
        SECRET_KEY.startswith("django-insecure-")
        or len(SECRET_KEY) < 50
        or "replace-with" in SECRET_KEY.lower()
        or "change-me" in SECRET_KEY.lower()
    )
):
    raise ImproperlyConfigured("Set a unique DJANGO_SECRET_KEY of at least 50 characters in backend/.env.")

if DEBUG:
    ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["127.0.0.1", "localhost"])
else:
    if not env("DJANGO_ALLOWED_HOSTS", default="").strip():
        raise ImproperlyConfigured(
            "Set DJANGO_ALLOWED_HOSTS in production to the comma-separated host names served by this API."
        )
    ALLOWED_HOSTS = [host.strip() for host in env.list("DJANGO_ALLOWED_HOSTS") if host.strip()]
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must list explicit host names and cannot contain '*'."
        )


def _production_origins(name):
    if not env(name, default="").strip():
        raise ImproperlyConfigured(
            f"Set {name} in production to a comma-separated list of full frontend origins."
        )
    origins = [origin.strip() for origin in env.list(name) if origin.strip()]
    if not origins:
        raise ImproperlyConfigured(f"Set {name} in production to at least one full frontend origin.")
    for origin in origins:
        parsed = urlparse(origin)
        if origin == "*" or parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ImproperlyConfigured(
                f"{name} must contain full origins with http:// or https:// and cannot contain '*'."
            )
        if origin.endswith("/"):
            raise ImproperlyConfigured(f"{name} origins must not end with '/'.")
    return origins

INSTALLED_APPS = [
    "apps.core.admin_config.CodepulseAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "apps.accounts",
    "apps.core",
    "apps.problems",
    "apps.goals",
    "apps.reviews",
    "apps.contests",
    "apps.integrations",
    "apps.notifications",
    "apps.groups",
    "apps.daily",
    "apps.learning",
    "apps.competition",
    "apps.friends",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.core.middleware.ModuleAccessMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

# A host such as Vercel or Neon gives one DATABASE_URL. Use it when it is set,
# otherwise read the separate POSTGRES_* values (local development).
if env("DATABASE_URL", default=""):
    DATABASES = {"default": env.db_url("DATABASE_URL")}
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("POSTGRES_CONN_MAX_AGE", default=60)
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="codepulse"),
        "USER": env("POSTGRES_USER", default="postgres"),
        "PASSWORD": env("POSTGRES_PASSWORD", default=""),
        "HOST": env("POSTGRES_HOST", default="127.0.0.1"),
        "PORT": env("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": env.int("POSTGRES_CONN_MAX_AGE", default=60),
    }}
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
LANGUAGES = [
    ("en", "English"),
    ("fa", "Persian"),
]
TIME_ZONE = env("DJANGO_TIME_ZONE", default="UTC")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
# Vercel Functions have a read-only filesystem except for temporary files in /tmp.
# Local development stores uploads under backend/media.
default_media_root = "/tmp/codepulse-media" if env.bool("VERCEL", default=False) else str(BASE_DIR / "media")
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", default=default_media_root))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


def _validate_http_url(name, value, allow_path=False):
    parsed = urlparse(value)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.params
        or parsed.query
        or parsed.fragment
    ):
        raise ImproperlyConfigured(f"{name} must be a full http:// or https:// URL without credentials or query strings.")
    if not allow_path and parsed.path not in ("", "/"):
        raise ImproperlyConfigured(f"{name} must be an origin without a path, for example https://storage.example.com.")
    if value.endswith("/"):
        raise ImproperlyConfigured(f"{name} must not end with '/'.")


def _optional_storage_setting(name):
    value = env(name, default="").strip()
    if not value or "change-me" in value.lower() or "replace-with" in value.lower():
        return ""
    return value


_configured_storage_backend = env(
    "DJANGO_STORAGE_BACKEND", default="filesystem" if DEBUG else "s3"
).strip().lower()
if _configured_storage_backend not in {"filesystem", "s3"}:
    raise ImproperlyConfigured("DJANGO_STORAGE_BACKEND must be 'filesystem' or 's3'.")

S3_BUCKET = ""
S3_REGION = ""
S3_ACCESS_KEY_ID = ""
S3_SECRET_ACCESS_KEY = ""
S3_ENDPOINT_URL = ""
S3_CUSTOM_DOMAIN = ""
_s3_ready = False
if _configured_storage_backend == "s3":
    _s3_required = {
        "DJANGO_S3_BUCKET": _optional_storage_setting("DJANGO_S3_BUCKET"),
        "DJANGO_S3_REGION": _optional_storage_setting("DJANGO_S3_REGION"),
        "DJANGO_S3_ACCESS_KEY_ID": _optional_storage_setting("DJANGO_S3_ACCESS_KEY_ID"),
        "DJANGO_S3_SECRET_ACCESS_KEY": _optional_storage_setting("DJANGO_S3_SECRET_ACCESS_KEY"),
    }
    _missing_s3 = [name for name, value in _s3_required.items() if not value]
    if _missing_s3:
        warnings.warn(
            "S3 storage settings are incomplete (" + ", ".join(_missing_s3) + "). "
            "Using local filesystem storage; uploaded avatars will not persist on Vercel until S3 is configured.",
            RuntimeWarning,
            stacklevel=2,
        )
    else:
        S3_BUCKET = _s3_required["DJANGO_S3_BUCKET"]
        S3_REGION = _s3_required["DJANGO_S3_REGION"]
        S3_ACCESS_KEY_ID = _s3_required["DJANGO_S3_ACCESS_KEY_ID"]
        S3_SECRET_ACCESS_KEY = _s3_required["DJANGO_S3_SECRET_ACCESS_KEY"]
        S3_ENDPOINT_URL = env("DJANGO_S3_ENDPOINT_URL", default="").strip()
        if S3_ENDPOINT_URL:
            _validate_http_url("DJANGO_S3_ENDPOINT_URL", S3_ENDPOINT_URL, allow_path=True)
        S3_CUSTOM_DOMAIN = env("DJANGO_S3_CUSTOM_DOMAIN", default="").strip()
        if S3_CUSTOM_DOMAIN:
            if (
                "://" in S3_CUSTOM_DOMAIN
                or S3_CUSTOM_DOMAIN.startswith("/")
                or S3_CUSTOM_DOMAIN.endswith("/")
                or "//" in S3_CUSTOM_DOMAIN
                or "?" in S3_CUSTOM_DOMAIN
                or "#" in S3_CUSTOM_DOMAIN
                or "@" in S3_CUSTOM_DOMAIN
                or any(char.isspace() for char in S3_CUSTOM_DOMAIN)
            ):
                raise ImproperlyConfigured(
                    "DJANGO_S3_CUSTOM_DOMAIN must be a host name with an optional bucket path, without "
                    "http:// or a trailing slash, for example pub-xxxxx.r2.dev."
                )
        _s3_ready = True

# Compressed static files come from Whitenoise, so the API can serve the admin
# panel without a separate web server.
if _s3_ready:
    _s3_options = {
        "bucket_name": S3_BUCKET,
        "region_name": S3_REGION,
        "access_key": S3_ACCESS_KEY_ID,
        "secret_key": S3_SECRET_ACCESS_KEY,
        "querystring_auth": False,
        "file_overwrite": False,
    }
    if S3_ENDPOINT_URL:
        _s3_options["endpoint_url"] = S3_ENDPOINT_URL
    if S3_CUSTOM_DOMAIN:
        _s3_options["custom_domain"] = S3_CUSTOM_DOMAIN
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": _s3_options},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

if DEBUG:
    CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000", "http://127.0.0.1:3000"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)
else:
    CORS_ALLOWED_ORIGINS = _production_origins("CORS_ALLOWED_ORIGINS")
    CSRF_TRUSTED_ORIGINS = _production_origins("CSRF_TRUSTED_ORIGINS")
# In development, allow any local port so `next dev` can pick a free one.
CORS_ALLOWED_ORIGIN_REGEXES = env.list(
    "CORS_ALLOWED_ORIGIN_REGEXES",
    default=[r"^http://localhost:\d+$", r"^http://127\.0\.0\.1:\d+$"] if DEBUG else [],
)
CORS_ALLOW_CREDENTIALS = False

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/hour",
        "user": "3000/hour",
        "auth": "20/minute",
        "register": "10/hour",
        "sync": "12/hour",
        "public": "60/hour",
    },
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "CODEPULSE API",
    "DESCRIPTION": "Competitive programming progress platform API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

CACHES = {"default": {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "codepulse-cache",
    "TIMEOUT": 300,
}}

# Email delivery. Uses SMTP when production settings are complete; otherwise
# falls back to the console backend so the build and API still start.
EMAIL_BACKEND = env(
    "DJANGO_EMAIL_BACKEND",
    default=(
        "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend"
    ),
).strip()
EMAIL_HOST = env("DJANGO_EMAIL_HOST", default="").strip()
EMAIL_PORT = env.int("DJANGO_EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("DJANGO_EMAIL_USER", default="").strip()
EMAIL_HOST_PASSWORD = env("DJANGO_EMAIL_PASSWORD", default="").strip()
EMAIL_USE_TLS = env.bool("DJANGO_EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env(
    "DJANGO_DEFAULT_FROM_EMAIL",
    default="CODEPULSE <noreply@codepulse.local>" if DEBUG else "",
).strip()
FRONTEND_URL = env(
    "FRONTEND_URL",
    default="http://localhost:3000" if DEBUG else "",
).strip().rstrip("/")
if not DEBUG:
    _smtp_values = (EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL)
    _smtp_placeholders = any(
        "change-me" in value.lower() or "replace-with" in value.lower()
        for value in _smtp_values
    )
    if (
        EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend"
        or not all(_smtp_values)
        or _smtp_placeholders
        or EMAIL_PORT < 1
    ):
        EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
        if not DEFAULT_FROM_EMAIL or _smtp_placeholders:
            DEFAULT_FROM_EMAIL = "CODEPULSE <noreply@codepulse.local>"
        warnings.warn(
            "SMTP email settings are incomplete. Using the console email backend; "
            "password reset emails will not be delivered until SMTP is configured.",
            RuntimeWarning,
            stacklevel=2,
        )
    if not FRONTEND_URL:
        raise ImproperlyConfigured(
            "Set FRONTEND_URL in production to the public frontend base URL, for example https://app.example.com."
        )
    parsed_frontend = urlparse(FRONTEND_URL)
    if parsed_frontend.scheme not in ("http", "https") or not parsed_frontend.netloc:
        raise ImproperlyConfigured("FRONTEND_URL must be a full http:// or https:// URL.")
    frontend_origin = f"{parsed_frontend.scheme}://{parsed_frontend.netloc}"
    if frontend_origin not in CORS_ALLOWED_ORIGINS:
        raise ImproperlyConfigured(
            "CORS_ALLOWED_ORIGINS must include the FRONTEND_URL origin so the frontend can call the API."
        )

# Codeforces public API is used for supported synchronization.
CODEFORCES_API_BASE = env("CODEFORCES_API_BASE", default="https://codeforces.com/api")
# The profile page holds the all-time solved total. This mirror serves the same page
# and does not block automated requests. Direct codeforces.com profile requests return 403.
CODEFORCES_PROFILE_BASE = env("CODEFORCES_PROFILE_BASE", default="https://codeforces.me/profile")
# Automatic sync runs when the app loads. 0 means every load (reload or F5) syncs.
# Set a number of minutes to skip accounts that were synced more recently.
AUTO_SYNC_MIN_INTERVAL_MINUTES = env.int("AUTO_SYNC_MIN_INTERVAL_MINUTES", default=0)

# A connected Codeforces account that never passes verification is removed.
UNVERIFIED_ACCOUNT_GRACE_HOURS = env.int("UNVERIFIED_ACCOUNT_GRACE_HOURS", default=72)
# Upcoming Codeforces contests are refreshed from the official API at this rate.
UPCOMING_CONTEST_SYNC_HOURS = env.int("UPCOMING_CONTEST_SYNC_HOURS", default=12)

# Private admin site. Only superusers can open it. Change the path in .env to keep it hidden.
ADMIN_URL_PATH = env("ADMIN_URL_PATH", default="control-panel")

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
