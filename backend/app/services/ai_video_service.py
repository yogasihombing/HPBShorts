"""AI Video service boundary (Phase 6H).

Compatibility-first: delegates to legacy adapter while stabilizing modular call boundaries.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional

from fastapi.responses import JSONResponse
from fastapi import HTTPException

from ..core.config import get_settings
from ..core.security import require_admin
from ..db.ai_video_repo import AiVideoRepository
from ..db.session import resolve_ai_video_db_path
from .credit_service import get_ai_video_credit_service
from . import legacy_ai_video_adapter as legacy


@dataclass
class AiVideoService:
    def format_error(self, error_code: str, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        # Keep legacy-compatible payload shape.
        message = "Video gagal dibuat. Silakan coba lagi."
        try:
            from ..core.errors import get_user_message

            message = get_user_message(error_code, message)
        except Exception:
            pass
        return {
            "errorCode": error_code,
            "message": message,
            "details": details,
            "detail": message,
        }

    def format_job_response(self, job: Dict[str, Any]) -> Dict[str, Any]:
        return legacy.legacy_format_ai_video_response(job)

    async def generate_video(self, request_data: Any, requester_request: Any, background_tasks: Any = None) -> Any:
        if not hasattr(requester_request, "headers") or not hasattr(request_data, "prompt"):
            return legacy.ai_error_response(400, "invalid_prompt", "Request tidak valid", requester_request)
        settings = get_settings()

        req = request_data
        prompt = legacy.sanitize_prompt(getattr(req, "prompt", ""))
        if len(prompt) < 10:
            return legacy.ai_error_response(400, "invalid_prompt", "Prompt minimal 10 karakter", requester_request)
        if len(prompt) > 1000:
            return legacy.ai_error_response(400, "invalid_prompt", "Prompt maksimal 1000 karakter", requester_request)
        if req.style not in {"cinematic", "realistic", "animation", "product_promo", "social_media"}:
            return legacy.ai_error_response(400, "unsupported_parameter", "Style tidak valid", requester_request)
        if req.aspectRatio not in {"9:16", "16:9", "1:1"}:
            return legacy.ai_error_response(400, "unsupported_parameter", "Aspect ratio tidak valid", requester_request)
        if req.duration not in {5, 8, 10}:
            return legacy.ai_error_response(400, "unsupported_parameter", "Durasi tidak valid", requester_request)
        if req.resolution not in {"720p", "1080p"}:
            return legacy.ai_error_response(400, "unsupported_parameter", "Resolusi tidak valid", requester_request)
        if settings.ai_video_provider != "google_veo":
            return legacy.ai_error_response(400, "unsupported_parameter", "Provider AI video belum didukung", requester_request)

        moderation_error = legacy.moderate_prompt(prompt)
        if moderation_error:
            return legacy.ai_error_response(400, "safety_rejected", moderation_error, requester_request)

        identity = legacy.get_requester_identity(requester_request)
        day_key = datetime.now(timezone.utc).date().isoformat()
        repo = AiVideoRepository(db_path=resolve_ai_video_db_path())
        repo.increment_usage(requester_key=identity["requester_key"], user_id=identity.get("user_id"), date=day_key)
        if not legacy.legacy_check_daily_limit(identity["requester_key"], day_key):
            return legacy.ai_error_response(429, "daily_limit_exceeded", "Batas generate video harian sudah tercapai.", requester_request)

        estimated_credit = legacy.legacy_calculate_credit(req.duration, req.resolution, req.withAudio)
        credit_svc = get_ai_video_credit_service()
        estimated_credit = credit_svc.estimate_cost(req.duration, req.resolution, req.withAudio)
        if settings.ai_video_require_credit:
            if not credit_svc.check_sufficient_credit(identity, estimated_credit):
                return legacy.ai_error_response(402, "insufficient_credit", "Credit Anda tidak cukup untuk membuat video ini.", requester_request)

        enhanced_prompt = legacy.build_enhanced_video_prompt(
            prompt,
            req.style,
            req.aspectRatio,
            req.withAudio,
        )

        job_id = str(uuid.uuid4())
        now_iso = legacy.now_iso()
        job = {
            "jobId": job_id,
            "id": job_id,
            "userId": identity.get("user_id"),
            "requesterKey": identity["requester_key"],
            "originalJobId": None,
            "prompt": prompt,
            "enhancedPrompt": enhanced_prompt,
            "style": req.style,
            "aspectRatio": req.aspectRatio,
            "duration": req.duration,
            "resolution": req.resolution,
            "withAudio": req.withAudio,
            "provider": settings.ai_video_provider,
            "providerModel": settings.ai_video_model,
            "status": "queued",
            "progress": 0,
            "videoUrl": None,
            "thumbnailUrl": None,
            "errorMessage": None,
            "errorCode": None,
            "retryCount": 0,
            "costCredit": estimated_credit,
            "createdAt": now_iso,
            "completedAt": None,
        }
        repo.create_job(job)
        legacy.audit_ai_video(job_id, identity.get("user_id"), "create_job", None, "queued", {"cost_credit": estimated_credit})

        api_key = settings.ai_video_provider_api_key
        if not api_key and not settings.ai_video_use_fallback:
            return legacy.ai_error_response(500, "provider_config_error", "AI Video provider belum dikonfigurasi. Hubungi admin.", requester_request)

        if settings.ai_video_require_credit and estimated_credit > 0:
            credit_svc.deduct_credit(identity, estimated_credit, reason="generate_accept", job_id=job_id)

        repo.increment_usage(
            requester_key=identity["requester_key"],
            user_id=identity.get("user_id"),
            date=day_key,
            generated_delta=1,
            credit_delta=(estimated_credit if settings.ai_video_require_credit else 0),
        )

        provider = legacy.get_ai_video_provider()
        if background_tasks is not None and hasattr(background_tasks, "add_task"):
            background_tasks.add_task(legacy.legacy_dispatch_background_job, job_id, provider)
        else:
            legacy.legacy_dispatch_background_job(job_id, provider)
        return {"jobId": job_id, "status": "queued"}

    async def get_status(self, job_id: str, requester_request: Any = None) -> Any:
        return await legacy.legacy_status(job_id, requester_request)

    async def get_history(self, requester_request: Any = None, limit: int = 20) -> Any:
        return await legacy.legacy_history(limit=limit, request=requester_request)

    async def get_usage(self, requester_request: Any = None) -> Any:
        return await legacy.legacy_usage(requester_request)

    async def retry_job(self, job_id: str, requester_request: Any = None) -> Any:
        if requester_request is None or not hasattr(requester_request, "headers"):
            return legacy.ai_error_response(400, "invalid_state", "Request tidak valid", requester_request)

        settings = get_settings()
        identity = legacy.get_requester_identity(requester_request)
        repo = AiVideoRepository(db_path=resolve_ai_video_db_path())
        source_job = repo.get_job(job_id)
        if not source_job or source_job.get("requesterKey") != identity["requester_key"]:
            return legacy.ai_error_response(404, "not_found", "Job tidak ditemukan", requester_request)
        if source_job.get("status") != "failed":
            return legacy.ai_error_response(400, "invalid_state", "Hanya job failed yang bisa di-retry", requester_request)
        if source_job.get("errorCategory") in {"safety_rejected", "invalid_prompt"}:
            return legacy.ai_error_response(400, "retry_not_allowed", "Job ini tidak bisa di-retry otomatis", requester_request)
        if int(source_job.get("retryCount") or 0) >= settings.ai_video_max_retry:
            return legacy.ai_error_response(400, "retry_limit_exceeded", "Batas retry tercapai", requester_request)

        req = type("Req", (), {})()
        req.prompt = source_job["prompt"]
        req.style = source_job["style"]
        req.aspectRatio = source_job["aspectRatio"]
        req.duration = int(source_job["duration"])
        req.resolution = source_job["resolution"]
        req.withAudio = bool(source_job["withAudio"])

        result = await self.generate_video(req, requester_request)
        if isinstance(result, JSONResponse):
            return result
        legacy.legacy_create_retry_job(result["jobId"], source_job["jobId"])
        return result

    async def handle_webhook(self, request: Any, headers: Any = None) -> Any:
        del headers
        settings = get_settings()
        secret = (request.headers.get("X-AI-Video-Webhook-Secret", "") or "").strip()
        if not settings.ai_video_webhook_secret or secret != settings.ai_video_webhook_secret:
            raise HTTPException(status_code=403, detail="Webhook secret tidak valid")
        payload = await request.json()
        return {"ok": True, "received": True, "event": payload.get("event")}

    async def run_job(self, job_id: str) -> None:
        from .ai_video_job_runner import get_ai_video_job_runner

        await get_ai_video_job_runner().run_job(job_id)

    async def list_admin_jobs(
        self,
        request: Any,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Any:
        return await legacy.legacy_admin_jobs(
            request=request,
            status=status,
            limit=limit,
            offset=offset,
            date_from=date_from,
            date_to=date_to,
        )

    async def get_admin_job_detail(self, job_id: str, request: Any) -> Any:
        return await legacy.legacy_admin_job_detail(job_id, request)

    async def retry_admin_job(self, job_id: str, request: Any) -> Any:
        require_admin(request)
        return await self.retry_job(job_id, request)

    async def cancel_admin_job(self, job_id: str, request: Any) -> Any:
        require_admin(request)
        repo = AiVideoRepository(db_path=resolve_ai_video_db_path())
        job = repo.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        prev = job.get("status")
        if prev in {"completed", "failed"}:
            return {"jobId": job_id, "status": prev}
        now = datetime.now(timezone.utc).isoformat()
        job["status"] = "failed"
        job["errorCode"] = "cancelled"
        job["errorMessage"] = "Job dibatalkan admin."
        job["failedAt"] = now
        job["completedAt"] = now
        repo.update_job(
            job_id,
            {
                "status": "failed",
                "errorCode": "cancelled",
                "errorMessage": "Job dibatalkan admin.",
                "failedAt": now,
                "completedAt": now,
            },
        )
        repo.write_audit_log(job_id, "admin_cancel", previous_status=prev, new_status="failed", metadata={}, user_id=job.get("userId"))
        legacy.write_ai_video_status(job_id)
        return {"jobId": job_id, "status": "failed"}

    async def cleanup_old_jobs(self, request: Any) -> Any:
        import os
        import shutil

        settings = get_settings()
        require_admin(request)
        cutoff = datetime.now(timezone.utc) - timedelta(days=settings.ai_video_retention_days)
        removed = 0
        scanned = 0
        repo = AiVideoRepository(db_path=resolve_ai_video_db_path())
        for name in os.listdir(settings.output_dir):
            if not name.startswith("ai_video_"):
                continue
            scanned += 1
            full = os.path.join(settings.output_dir, name)
            if not os.path.isdir(full):
                continue
            mtime = datetime.fromtimestamp(os.path.getmtime(full), timezone.utc)
            if mtime < cutoff:
                this_job_id = name.replace("ai_video_", "")
                job = repo.get_job(this_job_id)
                if job and job.get("status") in {"queued", "processing"}:
                    continue
                shutil.rmtree(full, ignore_errors=True)
                removed += 1
        return {"scanned": scanned, "removed": removed}


@lru_cache(maxsize=1)
def get_ai_video_service() -> AiVideoService:
    return AiVideoService()


# Route compatibility façade used by current routers.
async def generate(req: Any, request: Any) -> Any:
    return await get_ai_video_service().generate_video(req, request)


async def status(job_id: str, request: Any) -> Any:
    return await get_ai_video_service().get_status(job_id, request)


async def history(limit: int, request: Any) -> Any:
    return await get_ai_video_service().get_history(request, limit=limit)


async def usage(request: Any) -> Any:
    return await get_ai_video_service().get_usage(request)


async def retry(job_id: str, request: Any) -> Any:
    return await get_ai_video_service().retry_job(job_id, request)


async def webhook(request: Any) -> Any:
    return await get_ai_video_service().handle_webhook(request)


async def admin_jobs(
    request: Any,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> Any:
    return await get_ai_video_service().list_admin_jobs(
        request=request,
        status=status,
        limit=limit,
        offset=offset,
        date_from=date_from,
        date_to=date_to,
    )


async def admin_job_detail(job_id: str, request: Any) -> Any:
    return await get_ai_video_service().get_admin_job_detail(job_id, request)


async def admin_retry(job_id: str, request: Any) -> Any:
    return await get_ai_video_service().retry_admin_job(job_id, request)


async def admin_cancel(job_id: str, request: Any) -> Any:
    return await get_ai_video_service().cancel_admin_job(job_id, request)


async def admin_cleanup(request: Any) -> Any:
    return await get_ai_video_service().cleanup_old_jobs(request)
