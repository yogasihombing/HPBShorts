"""DEPRECATED COMPAT SHIM - no legacy_app dependency.

Phase 6T: passthrough now delegates to modular service boundary.
"""

from __future__ import annotations

from typing import Any


async def legacy_generate(req: Any, request: Any) -> Any:
    from ..ai_video_service import AiVideoService

    return await AiVideoService().generate_video(req, request)


async def legacy_retry(job_id: str, request: Any) -> Any:
    from ..ai_video_service import AiVideoService

    return await AiVideoService().retry_job(job_id, request)


async def legacy_webhook(request: Any) -> Any:
    from ..ai_video_service import AiVideoService

    return await AiVideoService().handle_webhook(request)


async def legacy_admin_retry(job_id: str, request: Any) -> Any:
    from ..ai_video_service import AiVideoService

    return await AiVideoService().retry_admin_job(job_id, request)
