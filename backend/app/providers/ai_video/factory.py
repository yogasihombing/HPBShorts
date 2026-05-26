from __future__ import annotations

from typing import Optional

from ...core.config import Settings, get_settings
from ...core.errors import AppError
from .base import AiVideoProvider
from .fallback import FallbackAiVideoProvider
from .google_veo import GoogleVeoVideoProvider


def get_ai_video_provider(settings: Optional[Settings] = None) -> AiVideoProvider:
    s = settings or get_settings()
    provider = (s.ai_video_provider or "google_veo").strip().lower()

    if s.ai_video_use_fallback:
        return FallbackAiVideoProvider()

    if provider == "google_veo":
        if not s.ai_video_provider_api_key:
            raise AppError(
                error_code="provider_config_error",
                message="AI Video provider belum dikonfigurasi. Hubungi admin.",
                status_code=500,
            )
        return GoogleVeoVideoProvider(
            api_key=s.ai_video_provider_api_key,
            model=s.ai_video_model,
            use_fallback=False,
            settings=s,
        )

    raise AppError(
        error_code="provider_config_error",
        message="Provider AI video belum didukung",
        status_code=400,
        details={"provider": provider},
    )
