from __future__ import annotations

from typing import Optional

from ..core.config import Settings, get_settings
from ..core.errors import AppError
from .base import AiVideoStorage
from .local import LocalStorageProvider
from .s3 import S3CompatibleStorageProvider


def get_ai_video_storage(settings: Optional[Settings] = None) -> AiVideoStorage:
    s = settings or get_settings()
    provider = (s.ai_video_storage_provider or "local").strip().lower()

    if provider == "local":
        return LocalStorageProvider(output_dir=s.output_dir)

    if provider == "s3":
        return S3CompatibleStorageProvider(
            bucket=s.ai_video_storage_bucket,
            region=s.ai_video_storage_region,
            endpoint_url=s.ai_video_storage_endpoint_url,
            access_key_id=s.ai_video_storage_access_key_id,
            secret_access_key=s.ai_video_storage_secret_access_key,
            public_base_url=s.ai_video_storage_public_base_url,
            signed_url_expiry=s.ai_video_signed_url_expires_seconds,
        )

    raise AppError(
        error_code="config_error",
        message="Storage provider tidak dikenal.",
        status_code=500,
        details={"provider": provider},
    )
