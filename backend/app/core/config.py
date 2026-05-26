"""Config core for modular backend (Phase 6C).

No hard failure on missing env; defaults preserve current behavior.
"""

from dataclasses import dataclass
from functools import lru_cache
import os
from typing import List, Optional


def is_truthy(value: object) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def mask_secret(value: Optional[str], visible: int = 4) -> str:
    text = str(value or "")
    if not text:
        return ""
    if len(text) <= visible:
        return "*" * len(text)
    return ("*" * (len(text) - visible)) + text[-visible:]


def parse_allowed_origins(value: Optional[str]) -> List[str]:
    raw = value if value is not None else "http://localhost:5175"
    return [o.strip() for o in str(raw).split(",") if o.strip()]


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)) or default)
    except Exception:
        return default


def _get_str(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    app_env: str
    log_level: str
    public_base_url: str
    allowed_origins: List[str]
    enable_api_docs: bool
    database_url: str
    admin_api_key: str
    forwarded_allow_ips: str

    output_dir: str
    upload_dir: str
    ai_video_db_path: str

    ai_video_provider: str
    ai_video_provider_api_key: str
    ai_video_model: str
    ai_video_use_fallback: bool
    ai_video_daily_limit: int
    ai_video_require_credit: bool
    ai_video_default_credit: int
    ai_video_cost_5s: int
    ai_video_cost_8s: int
    ai_video_cost_10s: int
    ai_video_cost_1080p_multiplier: int
    ai_video_with_audio_extra: int
    ai_video_max_retry: int
    ai_video_retention_days: int

    ai_video_storage_provider: str
    ai_video_storage_bucket: str
    ai_video_storage_region: str
    ai_video_storage_endpoint_url: str
    ai_video_storage_access_key_id: str
    ai_video_storage_secret_access_key: str
    ai_video_storage_public_base_url: str
    ai_video_signed_url_expires_seconds: int
    ai_video_webhook_secret: str

    @property
    def fallback_enabled(self) -> bool:
        return bool(self.ai_video_use_fallback)

    @property
    def storage_mode(self) -> str:
        return (self.ai_video_storage_provider or "local").strip().lower()

    @property
    def admin_enabled(self) -> bool:
        return bool(self.admin_api_key)

    @property
    def provider_configured(self) -> bool:
        return bool(self.ai_video_provider_api_key) or self.fallback_enabled


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    output_dir = "output"
    upload_dir = "uploads"
    return Settings(
        app_env=_get_str("APP_ENV", "development").lower(),
        log_level=_get_str("LOG_LEVEL", "INFO").upper(),
        public_base_url=_get_str("PUBLIC_BASE_URL", ""),
        allowed_origins=parse_allowed_origins(os.environ.get("ALLOWED_ORIGINS")),
        enable_api_docs=is_truthy(os.environ.get("ENABLE_API_DOCS", "true")),
        database_url=_get_str("DATABASE_URL", ""),
        admin_api_key=_get_str("ADMIN_API_KEY", ""),
        forwarded_allow_ips=_get_str("FORWARDED_ALLOW_IPS", "*"),
        output_dir=output_dir,
        upload_dir=upload_dir,
        ai_video_db_path=os.path.join(output_dir, "ai_video.db"),
        ai_video_provider=_get_str("AI_VIDEO_PROVIDER", "google_veo").lower(),
        ai_video_provider_api_key=_get_str("AI_VIDEO_PROVIDER_API_KEY", ""),
        ai_video_model=_get_str("AI_VIDEO_MODEL", "veo-3.1-generate-preview"),
        ai_video_use_fallback=is_truthy(os.environ.get("AI_VIDEO_USE_FALLBACK", os.environ.get("AI_VIDEO_USE_DEMO_FALLBACK", "true"))),
        ai_video_daily_limit=_get_int("AI_VIDEO_DAILY_LIMIT", 20),
        ai_video_require_credit=is_truthy(os.environ.get("AI_VIDEO_REQUIRE_CREDIT", "false")),
        ai_video_default_credit=_get_int("AI_VIDEO_DEFAULT_CREDIT", 10),
        ai_video_cost_5s=_get_int("AI_VIDEO_COST_5S", 1),
        ai_video_cost_8s=_get_int("AI_VIDEO_COST_8S", 2),
        ai_video_cost_10s=_get_int("AI_VIDEO_COST_10S", 3),
        ai_video_cost_1080p_multiplier=_get_int("AI_VIDEO_COST_1080P_MULTIPLIER", 2),
        ai_video_with_audio_extra=_get_int("AI_VIDEO_WITH_AUDIO_EXTRA", 1),
        ai_video_max_retry=_get_int("AI_VIDEO_MAX_RETRY", 2),
        ai_video_retention_days=_get_int("AI_VIDEO_RETENTION_DAYS", 30),
        ai_video_storage_provider=_get_str("AI_VIDEO_STORAGE_PROVIDER", "local").lower(),
        ai_video_storage_bucket=_get_str("AI_VIDEO_STORAGE_BUCKET", ""),
        ai_video_storage_region=_get_str("AI_VIDEO_STORAGE_REGION", ""),
        ai_video_storage_endpoint_url=_get_str("AI_VIDEO_STORAGE_ENDPOINT_URL", ""),
        ai_video_storage_access_key_id=_get_str("AI_VIDEO_STORAGE_ACCESS_KEY_ID", ""),
        ai_video_storage_secret_access_key=_get_str("AI_VIDEO_STORAGE_SECRET_ACCESS_KEY", ""),
        ai_video_storage_public_base_url=_get_str("AI_VIDEO_STORAGE_PUBLIC_BASE_URL", ""),
        ai_video_signed_url_expires_seconds=_get_int("AI_VIDEO_SIGNED_URL_EXPIRES_SECONDS", 3600),
        ai_video_webhook_secret=_get_str("AI_VIDEO_WEBHOOK_SECRET", ""),
    )


settings = get_settings()
