"""Environment-driven settings. Local development defaults never apply to production."""
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("MANUS_DEBUG", "0") == "1"
TESTING = os.environ.get("MANUS_TESTING", "0") == "1"
# An isolated synthetic staging instance uses production cookie/security settings.
MANUS_OFFLINE_STAGING = os.environ.get("MANUS_OFFLINE_STAGING") == "1"
if MANUS_OFFLINE_STAGING and os.environ.get("MANUS_LIVE_ENABLED") == "1":
    raise ImproperlyConfigured("Offline staging cannot enable the live provider")
MANUS_ALLOW_MOCK = DEBUG or TESTING or MANUS_OFFLINE_STAGING
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or (
    "local-only-insecure-key-not-for-production" if DEBUG or TESTING else ""
)
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required")
ALLOWED_HOSTS = [x.strip() for x in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if x.strip()]
CSRF_TRUSTED_ORIGINS = [x.strip() for x in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if x.strip()]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.staticfiles", "rest_framework", "drf_spectacular", "apps.core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]
if os.environ.get("POSTGRES_HOST"):
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "manusasync"),
        "USER": os.environ.get("POSTGRES_USER", "manusasync"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ["POSTGRES_HOST"], "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 0,
    }}
elif DEBUG or TESTING:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    raise ImproperlyConfigured("POSTGRES_HOST is required outside development/test")
LANGUAGE_CODE = "fa"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/ManusAsync/static/"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not (DEBUG or TESTING)
CSRF_COOKIE_SECURE = not (DEBUG or TESTING)
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}
SPECTACULAR_SETTINGS = {"TITLE": "ManusAsync API", "VERSION": "0.1.0"}

AUTH_USER_MODEL = "core.User"
DATA_UPLOAD_MAX_MEMORY_SIZE = 11 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
MIDDLEWARE.insert(0,"apps.api.errors.CorrelationMiddleware")
CSRF_FAILURE_VIEW = "apps.api.errors.csrf_failure"
MANUS_EMAIL_ENABLED = os.environ.get("MANUS_EMAIL_ENABLED") == "1"
MANUS_PUBLIC_BASE_URL = os.environ.get("MANUS_PUBLIC_BASE_URL","")
if MANUS_PUBLIC_BASE_URL and not MANUS_PUBLIC_BASE_URL.startswith("https://"):
    raise ImproperlyConfigured("MANUS_PUBLIC_BASE_URL must use HTTPS")
EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND","django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST","localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT","587"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_USER","")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_PASSWORD","")
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_FROM_EMAIL","noreply@example.invalid")
PASSWORD_RESET_TIMEOUT = 1800
if os.environ.get("MANUS_TRUST_TLS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO","https")
