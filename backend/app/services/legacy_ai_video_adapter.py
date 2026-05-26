"""AI Video compatibility adapter.

Phase 6S: split by concern; this module itself must not import legacy_app directly.
Transitional legacy passthroughs are isolated in `backend.app.services.legacy.ai_video_compat`.
"""

from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from ..core.config import get_settings
from ..core.errors import get_user_message, make_error_payload
from ..core.identity import get_requester_identity
from ..core.security import require_admin
from ..db.ai_video_repo import AiVideoRepository
from ..db.session import resolve_ai_video_db_path
from ..providers.ai_video.factory import get_ai_video_provider as get_modular_ai_video_provider
from ..services.ai_video_prompt_service import build_enhanced_video_prompt, sanitize_prompt
from ..storage.factory import get_ai_video_storage as get_modular_ai_video_storage
from .legacy import ai_video_compat


def _repo() -> AiVideoRepository:
    return AiVideoRepository(db_path=resolve_ai_video_db_path())


def ai_error_response(status_code: int, error_code: str, detail: str, request: Any = None) -> JSONResponse:
    payload = make_error_payload(error_code, detail or get_user_message(error_code), None, legacy_detail=True)
    return JSONResponse(status_code=status_code, content=payload)


def moderate_prompt(prompt: str) -> Optional[str]:
    lower = str(prompt or "").lower()
    blocked_tokens = ["terrorism", "child sexual", "self-harm instruction"]
    for token in blocked_tokens:
        if token in lower:
            return "Prompt ditolak oleh pemeriksaan keamanan konten."
    return None


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def get_output_dir() -> str:
    return get_settings().output_dir


def get_ai_video_provider():
    return get_modular_ai_video_provider()


def get_ai_video_storage_provider():
    return get_modular_ai_video_storage()


def ai_video_output_dir(job_id: str) -> str:
    base = os.path.join(get_output_dir(), f"ai_video_{job_id}")
    os.makedirs(base, exist_ok=True)
    return base


def write_ai_video_status(job_id: str) -> None:
    job = _repo().get_job(job_id)
    if not job:
        return
    out_dir = ai_video_output_dir(job_id)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "status.json")
    try:
        import json

        with open(path, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False)
    except Exception:
        pass


def audit_ai_video(
    job_id: str,
    user_id: Optional[str],
    action: str,
    previous_status: Optional[str],
    new_status: Optional[str],
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    _repo().write_audit_log(job_id, action, previous_status=previous_status, new_status=new_status, metadata=metadata or {}, user_id=user_id)


def categorize_provider_error(error_text: str) -> str:
    lower = str(error_text or "").lower()
    if "unsupported_parameter" in lower:
        return "unsupported_parameter"
    if "timeout" in lower:
        return "provider_timeout"
    if "quota" in lower or "resource_exhausted" in lower:
        return "quota_exceeded"
    if "safety" in lower or "blocked" in lower:
        return "safety_rejected"
    if "invalid_prompt" in lower or "invalid" in lower:
        return "invalid_prompt"
    if "network" in lower or "connect" in lower or "http" in lower:
        return "provider_network_error"
    return "provider_unknown_error"


def map_ai_video_error_to_user_message(error_code: str) -> str:
    return get_user_message(error_code)


def require_admin_request(request: Any) -> None:
    require_admin(request)


def legacy_check_daily_limit(requester_key: str, day_key: str) -> bool:
    del day_key
    settings = get_settings()
    usage_row = _repo().get_usage(requester_key=requester_key, date=datetime.now(timezone.utc).date().isoformat()) or {}
    used_today = int(usage_row.get("total_generated") or 0)
    return used_today < int(settings.ai_video_daily_limit)


def legacy_calculate_credit(duration: int, resolution: str, with_audio: bool) -> int:
    settings = get_settings()
    base = settings.ai_video_cost_5s
    if int(duration) == 8:
        base = settings.ai_video_cost_8s
    elif int(duration) == 10:
        base = settings.ai_video_cost_10s
    if str(resolution) == "1080p":
        base *= max(1, int(settings.ai_video_cost_1080p_multiplier))
    if bool(with_audio):
        base += max(0, int(settings.ai_video_with_audio_extra))
    return max(1, int(base))


def legacy_deduct_credit(requester_key: str, amount: int) -> int:
    result = _repo().deduct_credit(requester_key=requester_key, amount=int(amount))
    return int(result.get("balance") or 0)


def legacy_dispatch_background_job(job_id: str, provider: Any):
    from .ai_video_job_runner import get_ai_video_job_runner

    return asyncio.create_task(get_ai_video_job_runner().run_job(job_id, provider=provider))


def _format_ai_video_response(job: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "jobId": job.get("jobId"),
        "status": job.get("status"),
        "progress": job.get("progress", 0),
        "videoUrl": job.get("videoUrl"),
        "thumbnailUrl": job.get("thumbnailUrl"),
        "errorMessage": job.get("errorMessage"),
        "errorCode": job.get("errorCode"),
        "retryCount": job.get("retryCount", 0),
        "createdAt": job.get("createdAt"),
        "completedAt": job.get("completedAt"),
        "prompt": job.get("prompt"),
    }


async def legacy_status(job_id: str, request: Any) -> Any:
    identity = get_requester_identity(request)
    job = _repo().get_job(job_id)
    if not job:
        return ai_error_response(404, "not_found", "AI video job not found", request)
    if job.get("requesterKey") and job.get("requesterKey") != identity["requester_key"]:
        return ai_error_response(404, "not_found", "AI video job not found", request)

    settings = get_settings()
    if settings.ai_video_storage_provider == "s3" and job.get("storageKey"):
        try:
            storage = get_ai_video_storage_provider()
            storage_key = str(job.get("storageKey") or "")
            if storage_key:
                job["videoUrl"] = storage.get_signed_url(storage_key)
            thumb_key = str(job.get("thumbnailStorageKey") or "")
            if thumb_key:
                job["thumbnailUrl"] = storage.get_signed_url(thumb_key)
        except Exception:
            pass
    return _format_ai_video_response(job)


async def legacy_history(limit: int, request: Any) -> Any:
    identity = get_requester_identity(request)
    jobs = _repo().list_history(requester_key=identity["requester_key"], limit=limit)
    settings = get_settings()
    if settings.ai_video_storage_provider == "s3":
        try:
            storage = get_ai_video_storage_provider()
            for job in jobs:
                storage_key = str(job.get("storageKey") or "")
                if storage_key:
                    job["videoUrl"] = storage.get_signed_url(storage_key)
                thumb_key = str(job.get("thumbnailStorageKey") or "")
                if thumb_key:
                    job["thumbnailUrl"] = storage.get_signed_url(thumb_key)
        except Exception:
            pass
    return {"jobs": [_format_ai_video_response(item) for item in jobs]}


async def legacy_usage(request: Any) -> Any:
    settings = get_settings()
    identity = get_requester_identity(request)
    day_key = datetime.now(timezone.utc).date().isoformat()
    repo = _repo()
    repo.increment_usage(requester_key=identity["requester_key"], user_id=identity.get("user_id"), date=day_key)
    usage_row = repo.get_usage(requester_key=identity["requester_key"], date=day_key) or {}
    used_today = int(usage_row.get("total_generated") or 0)
    remaining = max(0, int(settings.ai_video_daily_limit) - used_today)
    balance = repo.get_credit_balance(requester_key=identity["requester_key"])
    return {
        "dailyLimit": int(settings.ai_video_daily_limit),
        "usedToday": used_today,
        "remainingToday": remaining,
        "creditBalance": balance,
        "requireCredit": bool(settings.ai_video_require_credit),
    }


async def legacy_admin_jobs(
    request: Any,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> Any:
    require_admin_request(request)
    data = _repo().list_admin_jobs(
        status=status,
        limit=limit,
        offset=offset,
        date_from=date_from,
        date_to=date_to,
    )
    return {
        "jobs": [_format_ai_video_response(j) for j in data.get("jobs", [])],
        "total": int(data.get("total") or 0),
        "summary": data.get("summary") or [],
    }


async def legacy_admin_job_detail(job_id: str, request: Any) -> Any:
    require_admin_request(request)
    job = _repo().get_admin_job_detail(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _format_ai_video_response(job)


async def legacy_generate(req: Any, request: Any) -> Any:
    return await ai_video_compat.legacy_generate(req, request)


async def legacy_retry(job_id: str, request: Any) -> Any:
    return await ai_video_compat.legacy_retry(job_id, request)


def legacy_create_retry_job(new_job_id: str, source_job_id: str) -> None:
    source = _repo().get_job(source_job_id)
    new_job = _repo().get_job(new_job_id)
    if not source or not new_job:
        return
    _repo().update_job(
        new_job_id,
        {
            "retryCount": int(source.get("retryCount") or 0) + 1,
            "errorCode": None,
            "errorMessage": None,
            "status": "queued",
            "progress": 0,
        },
    )


async def legacy_webhook(request: Any) -> Any:
    return await ai_video_compat.legacy_webhook(request)


async def legacy_admin_retry(job_id: str, request: Any) -> Any:
    return await ai_video_compat.legacy_admin_retry(job_id, request)


async def legacy_admin_cancel(job_id: str, request: Any) -> Any:
    raise HTTPException(status_code=410, detail="Deprecated: use modular service")


async def legacy_admin_cleanup(request: Any) -> Any:
    raise HTTPException(status_code=410, detail="Deprecated: use modular service")


# Compatibility aliases
legacy_get_requester_identity = get_requester_identity
legacy_format_ai_video_response = _format_ai_video_response
