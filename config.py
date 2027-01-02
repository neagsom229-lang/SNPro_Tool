import os
from datetime import timedelta

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")
    SEND_FILE_MAX_AGE_DEFAULT = 31536000

    # ---- Security: CSRF ----
    WTF_CSRF_ENABLED = os.environ.get("WTF_CSRF_ENABLED", "true").lower() in ("1", "true", "yes")

    # ---- HTTPS and secure cookies ----
    # Secure cookies are enabled when FORCE_HTTPS is set (recommended for
    # HTTPS deployments) or when SESSION_COOKIE_SECURE is explicitly enabled.
    # Never break local plain-HTTP development: secure cookies require HTTPS,
    # so both flags must be enabled deliberately.
    _force_https = os.environ.get("FORCE_HTTPS", "").strip().lower() in ("1", "true", "yes")
    _session_secure = os.environ.get("SESSION_COOKIE_SECURE", "false").strip().lower() in ("1", "true", "yes")
    SESSION_COOKIE_SECURE = _force_https or _session_secure
    REMEMBER_COOKIE_SECURE = _force_https or _session_secure
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax") or "Lax"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_PROTECTION = "auto"
    FORCE_HTTPS = _force_https
    # When deployed behind HTTPS (Render/production), generate https external URLs.
    PREFERRED_URL_SCHEME = "https" if _force_https else "http"
    # Sessions marked permanent expire after this many days (default 30).
    # NOTE: only sessions explicitly marked permanent use this lifetime; the
    # default Flask session lifetime is browser-session (expires on close).
    PERMANENT_SESSION_LIFETIME = timedelta(days=int(os.environ.get("PERMANENT_SESSION_LIFETIME_DAYS", "30")))

    # ---- Database ----
    _default_db_path = os.path.join(BASE_DIR, "instance", "snpro.db").replace("\\", "/")
    _db_url_env = os.environ.get("DATABASE_URL", "").strip()
    if not _db_url_env or _db_url_env.startswith("sqlite:///instance"):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{_default_db_path}"
    else:
        SQLALCHEMY_DATABASE_URI = _db_url_env
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Hosted Postgres (e.g. Supabase) drops idle connections; pre-ping and
    # recycling keep the pool healthy for the web app and Celery workers.
    # SQLite keeps its defaults.
    if not SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 1800,
            "pool_size": 5,
            "max_overflow": 10,
        }

    # ---- Celery / Redis ----
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

    # ---- Supabase Auth (Google sign-in) ----
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
    SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "").strip()

    # ---- Mail / SMTP ----
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() in ("1", "true", "yes")
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "false").lower() in ("1", "true", "yes")
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", MAIL_USERNAME)

    # ---- Storage ----
    _storage_env = os.environ.get("STORAGE_ROOT", "").strip()
    if not _storage_env or _storage_env == "storage":
        STORAGE_ROOT = os.path.join(BASE_DIR, "storage")
    elif os.path.isabs(_storage_env):
        STORAGE_ROOT = _storage_env
    else:
        STORAGE_ROOT = os.path.join(BASE_DIR, _storage_env)
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH_MB", 500)) * 1024 * 1024
    WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
    REMBG_MODEL = os.environ.get("REMBG_MODEL", "u2netp")

    # Per-user storage quota in MB.  None = unlimited (no quota enforced).
    # Set to a positive integer to limit total uploads+outputs per user.
    # (MAX_USER_STORAGE_MB is accepted as a legacy alias for the same setting.)
    PER_USER_STORAGE_QUOTA_MB = int(
        os.environ.get("PER_USER_STORAGE_QUOTA_MB", os.environ.get("MAX_USER_STORAGE_MB", "0"))
    ) or None

    # ---- Rate limiting ----
    _redis_url = os.environ.get("REDIS_URL", os.environ.get("CELERY_BROKER_URL", ""))
    RATELIMIT_STORAGE_URI = os.environ.get(
        "RATELIMIT_STORAGE_URI",
        _redis_url if _redis_url and "localhost" not in _redis_url else os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    )
    if not RATELIMIT_STORAGE_URI or RATELIMIT_STORAGE_URI == "memory://":
        if _redis_url:
            RATELIMIT_STORAGE_URI = _redis_url
    RATELIMIT_DEFAULT = "200 per hour"

    # ---- i18n / languages ----
    BABEL_DEFAULT_LOCALE = "en"
    BABEL_SUPPORTED_LOCALES = ["en", "km"]
    LANGUAGES = {"en": "English", "km": "?????"}
    BABEL_TRANSLATION_DIRECTORIES = os.path.join(BASE_DIR, "translations")

    # ---- Allowed file extensions (used by _ext_ok) ----
    ALLOWED_AUDIO_EXT = {
        "mp3", "wav", "m4a", "ogg", "flac",
        "aac", "wma", "aiff", "alac", "opus",
        "mp4",  # for videos that contain audio (extract later)
    }
    ALLOWED_VIDEO_EXT = {"mp4", "mov", "mkv", "avi", "webm"}
    ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "webp", "bmp"}
    ALLOWED_PDF_EXT = {"pdf"}

    # ---- Production‑safety check ----
    @classmethod
    def check_production_secrets(cls):
        if (not os.environ.get("FLASK_SECRET_KEY") and
                cls.SECRET_KEY == "dev-secret-change-me" and
                os.environ.get("FLASK_ENV") == "production"):
            raise RuntimeError(
                "SECRET_KEY is still the default value in production! "
                "Set FLASK_SECRET_KEY in your .env file."
            )


def user_dir(root, user_id, *parts):
    """Build a per‑user storage path and ensure it exists."""
    path = os.path.join(root, "users", str(user_id), *parts)
    os.makedirs(path, exist_ok=True)
    return path