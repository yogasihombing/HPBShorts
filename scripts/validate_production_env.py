import os
import sys
from urllib.parse import urlparse

PLACEHOLDER_TOKENS = (
    "changeme",
    "change_me",
    "your-key",
    "your_key",
    "your-domain",
    "your-domain.com",
    "example",
    "dummy",
)


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def _is_placeholder(value: str) -> bool:
    v = value.strip().lower()
    if not v:
        return True
    return any(token in v for token in PLACEHOLDER_TOKENS)


def _fail(errors, msg):
    errors.append(msg)


def main() -> int:
    errors = []
    warnings = []

    app_env = _env("APP_ENV")
    public_base_url = _env("PUBLIC_BASE_URL")
    allowed_origins = _env("ALLOWED_ORIGINS")
    admin_api_key = _env("ADMIN_API_KEY")
    provider_key = _env("AI_VIDEO_PROVIDER_API_KEY")
    fallback = _env("AI_VIDEO_USE_FALLBACK", "false").lower() in ("1", "true", "yes")
    database_url = _env("DATABASE_URL")
    storage_provider = _env("AI_VIDEO_STORAGE_PROVIDER", "local").lower()
    enable_api_docs = _env("ENABLE_API_DOCS", "true").lower()
    webhook_enabled = _env("AI_VIDEO_WEBHOOK_ENABLED", "false").lower() in ("1", "true", "yes")
    webhook_secret = _env("AI_VIDEO_WEBHOOK_SECRET")

    if app_env != "production":
        _fail(errors, "APP_ENV harus 'production'.")

    if not public_base_url.startswith("https://"):
        _fail(errors, "PUBLIC_BASE_URL harus diawali https://")
    else:
        parsed = urlparse(public_base_url)
        if not parsed.netloc:
            _fail(errors, "PUBLIC_BASE_URL tidak valid (domain kosong).")

    if not allowed_origins:
        _fail(errors, "ALLOWED_ORIGINS wajib diisi.")
    else:
        origins = [x.strip() for x in allowed_origins.split(",") if x.strip()]
        if any(o == "*" for o in origins):
            _fail(errors, "ALLOWED_ORIGINS tidak boleh wildcard '*'.")
        for origin in origins:
            if not origin.startswith("https://"):
                _fail(errors, f"ALLOWED_ORIGINS hanya boleh HTTPS untuk production: {origin}")

    if len(admin_api_key) < 16 or _is_placeholder(admin_api_key):
        _fail(errors, "ADMIN_API_KEY wajib kuat (minimal 16 karakter, bukan placeholder).")

    if not fallback and (not provider_key or _is_placeholder(provider_key)):
        _fail(errors, "AI_VIDEO_PROVIDER_API_KEY wajib diisi valid jika AI_VIDEO_USE_FALLBACK=false.")

    if not database_url:
        _fail(errors, "DATABASE_URL wajib diisi.")
    elif "sqlite" in database_url.lower():
        _fail(errors, "DATABASE_URL production tidak boleh SQLite, gunakan PostgreSQL.")

    if storage_provider not in ("local", "s3"):
        _fail(errors, "AI_VIDEO_STORAGE_PROVIDER hanya boleh 'local' atau 's3'.")

    if storage_provider == "s3":
        required = [
            "AI_VIDEO_STORAGE_BUCKET",
            "AI_VIDEO_STORAGE_REGION",
            "AI_VIDEO_STORAGE_ACCESS_KEY_ID",
            "AI_VIDEO_STORAGE_SECRET_ACCESS_KEY",
        ]
        for key in required:
            val = _env(key)
            if not val or _is_placeholder(val):
                _fail(errors, f"{key} wajib diisi untuk storage S3.")

    if enable_api_docs != "false":
        _fail(errors, "ENABLE_API_DOCS harus false di production.")

    if webhook_enabled and (not webhook_secret or _is_placeholder(webhook_secret)):
        _fail(errors, "AI_VIDEO_WEBHOOK_SECRET wajib diisi jika webhook diaktifkan.")

    # Global placeholder scan for critical keys.
    critical_keys = [
        "POSTGRES_PASSWORD",
        "DATABASE_URL",
        "ADMIN_API_KEY",
        "AI_VIDEO_PROVIDER_API_KEY",
        "AI_VIDEO_STORAGE_ACCESS_KEY_ID",
        "AI_VIDEO_STORAGE_SECRET_ACCESS_KEY",
    ]
    for key in critical_keys:
        val = _env(key)
        if val and _is_placeholder(val):
            warnings.append(f"{key} terlihat seperti placeholder, cek ulang.")

    if warnings:
        print("[WARN]")
        for w in warnings:
            print(f"- {w}")

    if errors:
        print("[ERROR] Validasi environment production gagal:")
        for e in errors:
            print(f"- {e}")
        return 1

    print("[OK] Environment production valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
