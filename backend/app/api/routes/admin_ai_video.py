from typing import Optional

from fastapi import APIRouter, Request
from ...schemas.ai_video import (
    AdminAiVideoActionResponse,
    AdminAiVideoCleanupResponse,
    AdminAiVideoJobDetail,
    AdminAiVideoJobsResponse,
)
from ...services import ai_video_service

router = APIRouter(tags=["admin-ai-video"])


@router.get("/api/admin/ai-video/jobs")
async def admin_ai_video_jobs(
    request: Request,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> AdminAiVideoJobsResponse:
    return await ai_video_service.admin_jobs(
        request=request,
        status=status,
        limit=limit,
        offset=offset,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/api/admin/ai-video/jobs/{job_id}")
async def admin_ai_video_job_detail(job_id: str, request: Request) -> AdminAiVideoJobDetail:
    return await ai_video_service.admin_job_detail(job_id, request)


@router.post("/api/admin/ai-video/jobs/{job_id}/retry")
async def admin_ai_video_retry(job_id: str, request: Request):
    return await ai_video_service.admin_retry(job_id, request)


@router.post("/api/admin/ai-video/jobs/{job_id}/cancel")
async def admin_ai_video_cancel(job_id: str, request: Request) -> AdminAiVideoActionResponse:
    return await ai_video_service.admin_cancel(job_id, request)


@router.post("/api/admin/ai-video/cleanup")
async def admin_ai_video_cleanup(request: Request) -> AdminAiVideoCleanupResponse:
    return await ai_video_service.admin_cleanup(request)
