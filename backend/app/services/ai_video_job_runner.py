from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional

from ..core.config import get_settings
from ..db.ai_video_repo import AiVideoRepository
from ..db.session import resolve_ai_video_db_path
from .credit_service import get_ai_video_credit_service
from . import legacy_ai_video_adapter as legacy


@dataclass
class AiVideoJobRunner:
    def _repo(self) -> AiVideoRepository:
        return AiVideoRepository(db_path=resolve_ai_video_db_path())

    def _get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self._repo().get_job(job_id)

    def write_transition_audit(
        self,
        job_id: str,
        previous_status: Optional[str],
        new_status: Optional[str],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        job = self._get_job(job_id) or {}
        self._repo().write_audit_log(
            job_id=job_id,
            user_id=job.get("userId"),
            action="status_transition",
            previous_status=previous_status,
            new_status=new_status,
            metadata=metadata or {},
        )

    def _persist_job(self, job_id: str, job: Dict[str, Any]) -> None:
        self._repo().update_job(job_id, job)
        legacy.write_ai_video_status(job_id)

    def mark_processing(self, job_id: str) -> Optional[Dict[str, Any]]:
        job = self._get_job(job_id)
        if not job:
            return None
        prev = job.get("status")
        job["status"] = "processing"
        job["progress"] = 15
        self._repo().update_job_status(job_id, "processing", progress=15)
        self.write_transition_audit(job_id, prev, "processing", {"source": "worker_start"})
        self._persist_job(job_id, job)
        return job

    async def submit_to_provider(self, job: Dict[str, Any], provider: Any) -> Dict[str, Any]:
        provider_request = {
            "duration": job["duration"],
            "resolution": job["resolution"],
            "aspectRatio": job["aspectRatio"],
            "withAudio": job["withAudio"],
            "style": job["style"],
        }
        return await provider.generate_video(provider_request, job["enhancedPrompt"], str(job["jobId"]))

    async def poll_provider(self, job: Dict[str, Any], operation_id: str, provider: Any) -> Dict[str, Any]:
        max_polls = 180
        final_status: Dict[str, Any] = {"status": "processing"}
        sleep_seconds = 3
        for _ in range(max_polls):
            provider_status = await provider.get_job_status(operation_id)
            final_status = provider_status
            if provider_status.get("status") in {"completed", "failed"}:
                break
            progress = int(provider_status.get("progress") or 0)
            job["progress"] = min(90, max(45, progress))
            self._repo().update_job_status(str(job["jobId"]), "processing", progress=int(job["progress"]))
            self._persist_job(str(job["jobId"]), job)
            await asyncio.sleep(sleep_seconds)
            sleep_seconds = min(10, sleep_seconds + 1)
        if final_status.get("status") != "completed":
            category = final_status.get("errorCategory") or "provider_timeout"
            message = final_status.get("errorMessage") or "Provider polling timeout"
            raise RuntimeError(f"{category}:{message}")

        if hasattr(provider, "_operations") and isinstance(getattr(provider, "_operations"), dict):
            op = provider._operations.get(operation_id, {})
            op["videoSourceUrl"] = final_status.get("videoSourceUrl")
            op["thumbnailSourceUrl"] = final_status.get("thumbnailSourceUrl")
            provider._operations[operation_id] = op
        return final_status

    async def save_result(self, job: Dict[str, Any], provider: Any, operation_id: str) -> Dict[str, Any]:
        result = await provider.download_result(
            provider_job_id=operation_id,
            output_dir=legacy.ai_video_output_dir(str(job["jobId"])),
            output_name="result.mp4",
        )
        storage = legacy.get_ai_video_storage_provider()
        local_video = str(result.get("localPath") or "")
        if not local_video:
            raise RuntimeError("provider_unknown_error:missing localPath")
        thumb_path = str(result.get("thumbnailPath") or "")
        saved_video = storage.save_video(local_video, str(job["jobId"]))
        saved_thumb = storage.save_thumbnail(thumb_path, str(job["jobId"]))
        return {
            "videoUrl": saved_video.get("url"),
            "thumbnailUrl": saved_thumb.get("url"),
            "storageKey": saved_video.get("storage_key"),
            "thumbnailStorageKey": saved_thumb.get("storage_key"),
        }

    def mark_completed(self, job_id: str, result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        job = self._get_job(job_id)
        if not job:
            return None
        job["videoUrl"] = result.get("videoUrl")
        job["thumbnailUrl"] = result.get("thumbnailUrl")
        job["storageKey"] = result.get("storageKey")
        job["thumbnailStorageKey"] = result.get("thumbnailStorageKey")
        job["status"] = "completed"
        job["progress"] = 100
        job["completedAt"] = legacy.now_iso()

        self._repo().set_job_result(
            job_id,
            video_url=job.get("videoUrl"),
            thumbnail_url=job.get("thumbnailUrl"),
            storage_key=job.get("storageKey"),
            thumbnail_storage_key=job.get("thumbnailStorageKey"),
        )
        self._repo().update_job_status(job_id, "completed", progress=100)
        self._repo().update_job(job_id, {"completedAt": job.get("completedAt")})
        self.write_transition_audit(job_id, "processing", "completed", {"operation_id": job.get("providerJobId")})
        self._persist_job(job_id, job)
        return job

    def maybe_refund_credit(self, job: Dict[str, Any], error_code: str, provider_started: bool) -> None:
        credit_svc = get_ai_video_credit_service()
        should_refund = (not provider_started and credit_svc.should_refund_for_error(error_code))
        if should_refund and int(job.get("costCredit") or 0) > 0:
            try:
                credit_svc.refund_credit(
                    {"requester_key": str(job.get("requesterKey") or "")},
                    int(job.get("costCredit") or 0),
                    reason="run_job_failure_refund",
                    job_id=str(job.get("jobId") or ""),
                )
            except Exception:
                pass

    def mark_failed(
        self,
        job_id: str,
        error_code: str,
        error_message: str,
        details: Optional[Dict[str, Any]] = None,
        provider_started: bool = False,
    ) -> Optional[Dict[str, Any]]:
        job = self._get_job(job_id)
        if not job:
            return None
        self.maybe_refund_credit(job, error_code, provider_started=provider_started)
        job["status"] = "failed"
        job["progress"] = 100
        job["errorMessage"] = error_message
        job["errorCode"] = error_code
        job["errorCategory"] = error_code
        job["providerErrorDetail"] = str((details or {}).get("providerErrorDetail") or "")[:1200]
        job["failedAt"] = legacy.now_iso()
        job["completedAt"] = legacy.now_iso()

        self._repo().update_job_status(job_id, "failed", progress=100, error_code=error_code, error_message=error_message)
        self._repo().update_job(
            job_id,
            {
                "errorCategory": error_code,
                "providerErrorDetail": job.get("providerErrorDetail"),
                "failedAt": job.get("failedAt"),
                "completedAt": job.get("completedAt"),
            },
        )
        self.write_transition_audit(
            job_id,
            "processing",
            "failed",
            {"provider_error_category": error_code, "refunded": (not provider_started and error_code not in {"safety_rejected"})},
        )

        from datetime import datetime, timezone

        day_key = datetime.now(timezone.utc).date().isoformat()
        self._repo().increment_usage(
            requester_key=str(job.get("requesterKey") or ""),
            user_id=job.get("userId"),
            date=day_key,
            failed_delta=1,
        )
        self._persist_job(job_id, job)
        return job

    async def run_job(self, job_id: str, provider: Optional[Any] = None) -> None:
        settings = get_settings()
        job = self.mark_processing(job_id)
        if not job:
            return
        provider_started = False
        try:
            active_provider = provider or legacy.get_ai_video_provider()
            print(f"[AI-VIDEO] job_id={job_id} provider={settings.ai_video_provider} status=queued->processing")

            provider_resp = await self.submit_to_provider(job, active_provider)
            provider_started = True
            provider_job_id = str(provider_resp.get("providerJobId") or "")
            if not provider_job_id:
                raise RuntimeError("provider_unknown_error:missing providerJobId")
            job["providerJobId"] = provider_job_id
            job["progress"] = 40
            self._repo().set_provider_operation(job_id, provider_job_id)
            self._repo().update_job_status(job_id, "processing", progress=40)
            self._persist_job(job_id, job)
            print(f"[AI-VIDEO] job_id={job_id} provider={settings.ai_video_provider} operation_id={provider_job_id} status=processing")

            await self.poll_provider(job, provider_job_id, active_provider)
            saved = await self.save_result(job, active_provider, provider_job_id)
            self.mark_completed(job_id, saved)
            print(f"[AI-VIDEO] job_id={job_id} provider={settings.ai_video_provider} status=completed completed_at={job.get('completedAt')}")
        except Exception as exc:
            message = str(exc)
            category = legacy.categorize_provider_error(message)
            mapped = legacy.map_ai_video_error_to_user_message(category)
            print(f"[AI-VIDEO] job_id={job_id} provider={settings.ai_video_provider} status=failed category={category} error={message[:180]}")
            self.mark_failed(
                job_id,
                error_code=category,
                error_message=mapped,
                details={"providerErrorDetail": message},
                provider_started=provider_started,
            )


@lru_cache(maxsize=1)
def get_ai_video_job_runner() -> AiVideoJobRunner:
    return AiVideoJobRunner()
