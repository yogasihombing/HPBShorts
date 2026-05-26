"""Modular AI Video worker helpers."""

from __future__ import annotations

import asyncio

from ..services.ai_video_job_runner import AiVideoJobRunner


async def run_ai_video_job(job_id: str) -> None:
    await AiVideoJobRunner().run_job(job_id)


def run_ai_video_job_sync(job_id: str) -> None:
    asyncio.run(run_ai_video_job(job_id))
