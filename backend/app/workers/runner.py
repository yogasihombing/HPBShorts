"""Worker runner boundary.

Modes:
- ai_video: runs modular AI Video job runner for one job id.
- legacy: delegates to archived legacy worker adapter.
"""

from __future__ import annotations

import asyncio
import os
from typing import Optional

from .ai_video_worker import run_ai_video_job


def _worker_mode() -> str:
    return (os.environ.get("WORKER_MODE") or "ai_video").strip().lower()


def _is_truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _legacy_enabled() -> bool:
    return _is_truthy(os.environ.get("LEGACY_WORKER_ENABLED"))


def _job_id() -> Optional[str]:
    return (os.environ.get("AI_VIDEO_JOB_ID") or "").strip() or None


async def run() -> int:
    mode = _worker_mode()
    if mode == "ai_video":
        job_id = _job_id()
        if not job_id:
            print("[worker] AI_VIDEO_JOB_ID is required when WORKER_MODE=ai_video")
            return 1
        await run_ai_video_job(job_id)
        return 0

    if mode == "legacy":
        if not _legacy_enabled():
            print(
                "[worker] LEGACY_WORKER_ENABLED must be true when WORKER_MODE=legacy. "
                "Set WORKER_MODE=ai_video for modular worker mode."
            )
            return 1
        # Legacy non-AI-video flow remains available during transition.
        print("[worker] WARNING: Legacy worker mode is isolated/deprecated. Prefer WORKER_MODE=ai_video.")
        from . import legacy_worker_adapter

        await legacy_worker_adapter.main()
        return 0

    print(
        f"[worker] Unsupported WORKER_MODE={mode!r}. "
        "Supported values: ai_video, legacy."
    )
    return 1


def cli() -> int:
    return asyncio.run(run())
