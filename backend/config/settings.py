
"""
Django settings for config project.
"""

import os
import sys
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

# --------------------------------------------------
# BASE DIRECTORY AND ENVIRONMENT
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# SECURITY
# --------------------------------------------------

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")

DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# True only on the real server (see DEPLOYMENT.md). It switches on HTTPS
# redirects, secure cookies and HSTS, which would break local development.
PRODUCTION = os.getenv("PRODUCTION", "False").lower() == "true"

# True while running `manage.py test`.
TESTING = "test" in sys.argv

ALLOWED_HOSTS = os.getenv(
    "ALLOWED_HOSTS", "localhost,127.0.0.1"
).split(",")


# --------------------------------------------------
# APPLICATIONS
# --------------------------------------------------

INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "rest_framework",

    "users",
    "jobs",
    "resumes",
    "assessments",
    "interviews",
    "applications",
    "dashboard",

    "rest_framework_simplejwt.token_blacklist",
]


# --------------------------------------------------
# MIDDLEWARE
# --------------------------------------------------

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Serves the admin's static files in production (no separate web server).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# --------------------------------------------------
# URL AND TEMPLATE CONFIGURATION
# --------------------------------------------------

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv("DB_NAME", "crestline_db"),
        "USER": os.getenv("DB_USER", "root"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
        },
    }
}

# Same MySQL backend for MySQL-compatible hosts. Some hosts (for example
# TiDB Cloud) require an encrypted connection: set DB_SSL_CA to the path of
# the CA certificate file (on Linux: /etc/ssl/certs/ca-certificates.crt).
DATABASES["default"]["ENGINE"] = os.getenv(
    "DB_ENGINE", DATABASES["default"]["ENGINE"]
)

if os.getenv("DB_SSL_CA"):
    DATABASES["default"]["OPTIONS"]["ssl"] = {"ca": os.environ["DB_SSL_CA"]}


# --------------------------------------------------
# PASSWORD HASHING
# --------------------------------------------------

# Django's real password hashing is deliberately slow. While running tests
# only, use a fast hasher so the suite takes minutes instead of tens of
# minutes. This never applies when the app runs normally.
if TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


# --------------------------------------------------
# PASSWORD VALIDATION
# --------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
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


# --------------------------------------------------
# INTERNATIONALIZATION
# --------------------------------------------------

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# --------------------------------------------------
# STATIC AND MEDIA FILES
# --------------------------------------------------

STATIC_URL = "static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

# WhiteNoise warns when this folder does not exist yet (before the first
# collectstatic). Create it in development and tests to keep the output clean.
if DEBUG or TESTING:
    STATIC_ROOT.mkdir(exist_ok=True)

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"

# Where uploaded resumes are kept:
#   filesystem - the media folder (local development)
#   database   - inside the database, for hosts whose disk is wiped on every
#                restart (free tiers). Files are never served publicly in
#                either mode; owners download them through the API.
FILE_STORAGE = os.getenv("FILE_STORAGE", "filesystem").lower()

STORAGES = {
    "default": {
        "BACKEND": (
            "resumes.storage.DatabaseStorage"
            if FILE_STORAGE == "database"
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

# Resume uploads: maximum stored resumes per user.
MAX_RESUMES_PER_USER = int(os.getenv("MAX_RESUMES_PER_USER", "5"))


# --------------------------------------------------
# EMAIL
# --------------------------------------------------

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"


# --------------------------------------------------
# CUSTOM USER MODEL
# --------------------------------------------------

AUTH_USER_MODEL = "users.User"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --------------------------------------------------
# DJANGO REST FRAMEWORK
# --------------------------------------------------

def _rate(env_name, default):
    # Throttling is switched off (very high limit) while running tests,
    # except in the tests that check it on purpose.
    return "100000/min" if TESTING else os.getenv(env_name, default)


REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": _rate("THROTTLE_ANON", "120/min"),
        "user": _rate("THROTTLE_USER", "600/min"),
        "login": _rate("THROTTLE_LOGIN", "10/min"),
        "register": _rate("THROTTLE_REGISTER", "5/hour"),
        "token_refresh": _rate("THROTTLE_REFRESH", "60/min"),
        "password_change": _rate("THROTTLE_PASSWORD_CHANGE", "5/hour"),
        "resume_analyze": _rate("THROTTLE_RESUME_ANALYZE", "30/hour"),
        "voice_transcribe": _rate("THROTTLE_VOICE_TRANSCRIBE", "60/hour"),
    },
    # Secure by default: every view requires login unless it explicitly
    # sets permission_classes (register, login, token refresh, job browsing).
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# Use local, TiDB-compatible migrations for SimpleJWT's token blacklist app.
# Upstream 0001 adds the OneToOneField (UNIQUE) with a separate ALTER TABLE,
# which TiDB rejects (error 8200). Local copies keep the same migration names
# and final state, so existing databases stay in sync.
MIGRATION_MODULES = {
    "token_blacklist": "config.token_blacklist_migrations",
}


# --------------------------------------------------
# GEMINI AI CONFIGURATION
# --------------------------------------------------

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

GEMINI_MODEL = (
    os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
)

INTERVIEW_EVALUATION_PROVIDER = os.getenv(
    "INTERVIEW_EVALUATION_PROVIDER",
    "mock",
).lower()

# Built-in rule-based review ("mock") or real AI ("gemini").
RESUME_ANALYSIS_PROVIDER = os.getenv(
    "RESUME_ANALYSIS_PROVIDER",
    "mock",
).strip().lower()

# OCR for scanned PDFs: "off" refuses them with a clear message;
# "gemini" reads them with Gemini (needs GEMINI_API_KEY).
RESUME_OCR_PROVIDER = os.getenv(
    "RESUME_OCR_PROVIDER",
    "off",
).strip().lower()

# Server-side transcription for recorded voice answers: "off" or "gemini".
# Browsers with the Web Speech API can dictate answers without this.
VOICE_TRANSCRIPTION_PROVIDER = os.getenv(
    "VOICE_TRANSCRIPTION_PROVIDER",
    "off",
).strip().lower()

# Largest voice recording accepted for transcription, in bytes.
VOICE_MAX_AUDIO_BYTES = int(
    os.getenv("VOICE_MAX_AUDIO_BYTES", str(10 * 1024 * 1024))
)

if TESTING:
    # Automated tests must never call paid external AI services.
    RESUME_ANALYSIS_PROVIDER = "mock"
    RESUME_OCR_PROVIDER = "off"
    VOICE_TRANSCRIPTION_PROVIDER = "off"

# --------------------------------------------------
# PRODUCTION SECURITY AND LOGGING
# --------------------------------------------------

# How many proxies sit in front of the app (Render: 1). Used to find the real
# visitor address for rate limiting. 0 means "use the connection address".
# DRF reads this from its own settings block.
REST_FRAMEWORK["NUM_PROXIES"] = int(os.getenv("NUM_PROXIES", "0")) or None

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

if PRODUCTION:
    # The host terminates HTTPS and tells us through this header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    # The host's health check calls this over plain HTTP.
    SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Start short; raise it once HTTPS works everywhere (see DEPLOYMENT.md).
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "plain",
            # Expected "Bad Request" warnings from tests would only be noise.
            "level": "CRITICAL" if TESTING else "DEBUG",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "CRITICAL" if TESTING else os.getenv("LOG_LEVEL", "INFO"),
    },
}


# --------------------------------------------------
# CORS
# --------------------------------------------------

CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:5174",
    ).split(",")
    if origin.strip()
]


# --------------------------------------------------
# LIVE JOB PROVIDERS
# --------------------------------------------------


ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")
ADZUNA_COUNTRY = os.getenv("ADZUNA_COUNTRY", "in")

def _int_env(name, default):
    raw = os.getenv(name, "")
    raw = (raw or "").strip()

    if not raw:
        return default

    try:
        return int(raw)
    except ValueError:
        return default


# Jobs older than this are not stored or shown (days since posted).
JOB_MAX_AGE_DAYS = _int_env("JOB_MAX_AGE_DAYS", 60)

# Jobs not seen by any sync for this many days are marked inactive.
JOB_EXPIRY_DAYS = _int_env("JOB_EXPIRY_DAYS", 30)

# A sync may not deactivate more than this share (%) of a provider's active
# jobs unless --force-expire is given.
JOB_EXPIRY_MAX_PERCENT = _int_env("JOB_EXPIRY_MAX_PERCENT", 25)


def _csv_env(name, default):
    raw = os.getenv(name)

    if raw is None or not raw.strip():
        raw = default

    return [item.strip() for item in raw.split(",") if item.strip()]


# Default searches used by `manage.py sync_jobs` when none are given.
JOB_SYNC_KEYWORDS = _csv_env(
    "JOB_SYNC_KEYWORDS",
    (
        "Software Developer fresher,Java Developer,Full Stack Developer,"
        "Frontend Developer,Backend Developer,Data Analyst,QA Engineer,"
        "Business Analyst,Digital Marketing Executive,HR Recruiter,"
        "Customer Support Executive,Operations Executive,Python Developer,"
        "Django Developer,Technical Support Engineer"
    ),
)
JOB_SYNC_LOCATIONS = _csv_env("JOB_SYNC_LOCATIONS", "India")

JOOBLE_API_KEY = os.getenv("JOOBLE_API_KEY", "")
JOOBLE_API_URL = os.getenv(
    "JOOBLE_API_URL",
    "https://in.jooble.org/api/",
)
JOBICY_API_URL = os.getenv(
    "JOBICY_API_URL",
    "https://jobicy.com/api/jobs",
)