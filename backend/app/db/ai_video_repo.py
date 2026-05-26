from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.config import get_settings
from .session import connection_scope, initialize_database_if_needed


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_dict(row: Any) -> Dict[str, Any]:
    return dict(row) if row else {}


def _job_row_to_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "jobId": row.get("id"),
        "id": row.get("id"),
        "userId": row.get("user_id"),
        "requesterKey": row.get("requester_key"),
        "originalJobId": row.get("original_job_id"),
        "prompt": row.get("prompt"),
        "enhancedPrompt": row.get("enhanced_prompt"),
        "style": row.get("style"),
        "aspectRatio": row.get("aspect_ratio"),
        "duration": row.get("duration"),
        "resolution": row.get("resolution"),
        "withAudio": bool(row.get("with_audio")),
        "provider": row.get("provider"),
        "providerModel": row.get("provider_model"),
        "providerJobId": row.get("provider_operation_id"),
        "status": row.get("status"),
        "progress": row.get("progress"),
        "videoUrl": row.get("video_url"),
        "thumbnailUrl": row.get("thumbnail_url"),
        "storageKey": row.get("storage_key"),
        "thumbnailStorageKey": row.get("thumbnail_storage_key"),
        "errorCode": row.get("error_code"),
        "errorMessage": row.get("error_message"),
        "errorCategory": row.get("provider_error_category"),
        "providerErrorDetail": row.get("provider_error_detail"),
        "retryCount": row.get("retry_count") or 0,
        "costCredit": row.get("cost_credit") or 0,
        "createdAt": row.get("created_at"),
        "updatedAt": row.get("updated_at"),
        "completedAt": row.get("completed_at"),
        "failedAt": row.get("failed_at"),
    }


class AiVideoRepository:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path
        initialize_database_if_needed(db_path=self.db_path)

    def _fetchone(self, query: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        with connection_scope(db_path=self.db_path) as conn:
            row = conn.execute(query, params).fetchone()
            return _row_to_dict(row) if row else None

    def _fetchall(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        with connection_scope(db_path=self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [_row_to_dict(r) for r in rows]

    def _execute(self, query: str, params: tuple = ()) -> None:
        with connection_scope(db_path=self.db_path) as conn:
            conn.execute(query, params)

    def create_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        self._execute(
            """
            INSERT INTO ai_video_jobs(
              id, user_id, requester_key, original_job_id, prompt, enhanced_prompt, style, aspect_ratio, duration, resolution, with_audio,
              provider, provider_model, provider_operation_id, status, progress, video_url, thumbnail_url, storage_key, thumbnail_storage_key,
              error_code, error_message, provider_error_category, provider_error_detail, retry_count, cost_credit, created_at, updated_at, completed_at, failed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_data.get("jobId") or job_data.get("id"),
                job_data.get("userId"),
                job_data.get("requesterKey"),
                job_data.get("originalJobId"),
                job_data.get("prompt"),
                job_data.get("enhancedPrompt"),
                job_data.get("style"),
                job_data.get("aspectRatio"),
                int(job_data.get("duration") or 0),
                job_data.get("resolution"),
                1 if job_data.get("withAudio") else 0,
                job_data.get("provider") or "google_veo",
                job_data.get("providerModel") or get_settings().ai_video_model,
                job_data.get("providerJobId"),
                job_data.get("status") or "queued",
                int(job_data.get("progress") or 0),
                job_data.get("videoUrl"),
                job_data.get("thumbnailUrl"),
                job_data.get("storageKey"),
                job_data.get("thumbnailStorageKey"),
                job_data.get("errorCode"),
                job_data.get("errorMessage"),
                job_data.get("errorCategory"),
                job_data.get("providerErrorDetail"),
                int(job_data.get("retryCount") or 0),
                int(job_data.get("costCredit") or 0),
                job_data.get("createdAt") or now,
                now,
                job_data.get("completedAt"),
                job_data.get("failedAt"),
            ),
        )
        return self.get_job(str(job_data.get("jobId") or job_data.get("id"))) or {}

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        row = self._fetchone("SELECT * FROM ai_video_jobs WHERE id=?", (job_id,))
        return _job_row_to_dict(row) if row else None

    def update_job(self, job_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not updates:
            return self.get_job(job_id)
        mapping = {
            "providerJobId": "provider_operation_id",
            "status": "status",
            "progress": "progress",
            "videoUrl": "video_url",
            "thumbnailUrl": "thumbnail_url",
            "storageKey": "storage_key",
            "thumbnailStorageKey": "thumbnail_storage_key",
            "errorCode": "error_code",
            "errorMessage": "error_message",
            "errorCategory": "provider_error_category",
            "providerErrorDetail": "provider_error_detail",
            "retryCount": "retry_count",
            "costCredit": "cost_credit",
            "completedAt": "completed_at",
            "failedAt": "failed_at",
        }
        sets = []
        values: List[Any] = []
        for k, v in updates.items():
            col = mapping.get(k)
            if not col:
                continue
            sets.append(f"{col}=?")
            values.append(v)
        if not sets:
            return self.get_job(job_id)
        sets.append("updated_at=?")
        values.append(_now_iso())
        values.append(job_id)
        self._execute(f"UPDATE ai_video_jobs SET {', '.join(sets)} WHERE id=?", tuple(values))
        return self.get_job(job_id)

    def update_job_status(
        self,
        job_id: str,
        status: str,
        progress: Optional[int] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        updates: Dict[str, Any] = {"status": status}
        if progress is not None:
            updates["progress"] = progress
        if error_code is not None:
            updates["errorCode"] = error_code
        if error_message is not None:
            updates["errorMessage"] = error_message
        return self.update_job(job_id, updates)

    def set_provider_operation(self, job_id: str, provider_operation_id: str, provider: Optional[str] = None) -> None:
        updates: Dict[str, Any] = {"providerJobId": provider_operation_id}
        if provider:
            self._execute("UPDATE ai_video_jobs SET provider=?, provider_operation_id=?, updated_at=? WHERE id=?", (provider, provider_operation_id, _now_iso(), job_id))
            return
        self.update_job(job_id, updates)

    def set_job_result(
        self,
        job_id: str,
        video_url: Optional[str] = None,
        thumbnail_url: Optional[str] = None,
        storage_key: Optional[str] = None,
        thumbnail_storage_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        return self.update_job(
            job_id,
            {
                "videoUrl": video_url,
                "thumbnailUrl": thumbnail_url,
                "storageKey": storage_key,
                "thumbnailStorageKey": thumbnail_storage_key,
            },
        )

    def list_history(self, requester_key: Optional[str] = None, user_id: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(100, int(limit)))
        if requester_key:
            rows = self._fetchall(
                "SELECT * FROM ai_video_jobs WHERE requester_key=? ORDER BY created_at DESC LIMIT ?",
                (requester_key, safe_limit),
            )
        elif user_id:
            rows = self._fetchall(
                "SELECT * FROM ai_video_jobs WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
                (user_id, safe_limit),
            )
        else:
            rows = self._fetchall("SELECT * FROM ai_video_jobs ORDER BY created_at DESC LIMIT ?", (safe_limit,))
        return [_job_row_to_dict(r) for r in rows]

    def get_usage(self, requester_key: Optional[str] = None, user_id: Optional[str] = None, date: Optional[str] = None) -> Dict[str, Any]:
        date_key = date or datetime.now(timezone.utc).date().isoformat()
        if requester_key:
            row = self._fetchone(
                "SELECT * FROM ai_video_usage WHERE requester_key=? AND date=?",
                (requester_key, date_key),
            )
        elif user_id:
            row = self._fetchone(
                "SELECT * FROM ai_video_usage WHERE user_id=? AND date=?",
                (user_id, date_key),
            )
        else:
            row = None
        return row or {}

    def increment_usage(
        self,
        requester_key: str,
        user_id: Optional[str] = None,
        date: Optional[str] = None,
        generated_delta: int = 0,
        failed_delta: int = 0,
        credit_delta: int = 0,
    ) -> Dict[str, Any]:
        date_key = date or datetime.now(timezone.utc).date().isoformat()
        existing = self._fetchone("SELECT id FROM ai_video_usage WHERE requester_key=? AND date=?", (requester_key, date_key))
        now = _now_iso()
        if not existing:
            self._execute(
                """
                INSERT INTO ai_video_usage(user_id, requester_key, date, total_generated, total_failed, total_credit_used, created_at, updated_at)
                VALUES (?, ?, ?, 0, 0, 0, ?, ?)
                """,
                (user_id, requester_key, date_key, now, now),
            )
        self._execute(
            """
            UPDATE ai_video_usage
            SET total_generated=total_generated+?, total_failed=total_failed+?, total_credit_used=total_credit_used+?, updated_at=?
            WHERE requester_key=? AND date=?
            """,
            (generated_delta, failed_delta, credit_delta, now, requester_key, date_key),
        )
        return self.get_usage(requester_key=requester_key, date=date_key)

    def get_or_create_wallet(self, requester_key: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
        del user_id
        key = str(requester_key or "")
        row = self._fetchone("SELECT requester_key, balance, updated_at FROM ai_video_credit_wallets WHERE requester_key=?", (key,))
        if row:
            return row
        default_credit = int(get_settings().ai_video_default_credit)
        now = _now_iso()
        self._execute(
            "INSERT INTO ai_video_credit_wallets(requester_key, balance, updated_at) VALUES (?, ?, ?)",
            (key, default_credit, now),
        )
        return {"requester_key": key, "balance": default_credit, "updated_at": now}

    def get_credit_balance(self, requester_key: Optional[str] = None, user_id: Optional[str] = None) -> int:
        wallet = self.get_or_create_wallet(requester_key=requester_key, user_id=user_id)
        return int(wallet.get("balance") or 0)

    def deduct_credit(self, requester_key: Optional[str] = None, user_id: Optional[str] = None, amount: int = 0, reason: Optional[str] = None) -> Dict[str, Any]:
        del reason
        key = str(requester_key or "")
        current = self.get_credit_balance(requester_key=key, user_id=user_id)
        next_val = current - int(amount)
        if next_val < 0:
            raise ValueError("insufficient_credit")
        self._execute(
            "UPDATE ai_video_credit_wallets SET balance=?, updated_at=? WHERE requester_key=?",
            (next_val, _now_iso(), key),
        )
        return {"requester_key": key, "balance": next_val}

    def refund_credit(self, requester_key: Optional[str] = None, user_id: Optional[str] = None, amount: int = 0, reason: Optional[str] = None) -> Dict[str, Any]:
        del reason
        key = str(requester_key or "")
        current = self.get_credit_balance(requester_key=key, user_id=user_id)
        next_val = current + int(amount)
        self._execute(
            "UPDATE ai_video_credit_wallets SET balance=?, updated_at=? WHERE requester_key=?",
            (next_val, _now_iso(), key),
        )
        return {"requester_key": key, "balance": next_val}

    def write_audit_log(
        self,
        job_id: str,
        action: str,
        previous_status: Optional[str] = None,
        new_status: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
    ) -> None:
        self._execute(
            """
            INSERT INTO ai_video_audit_logs(job_id, user_id, action, previous_status, new_status, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                user_id,
                action,
                previous_status,
                new_status,
                json.dumps(metadata or {}, ensure_ascii=False),
                _now_iso(),
            ),
        )

    def list_admin_jobs(
        self,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        filters = []
        params: List[Any] = []
        if status:
            filters.append("status=?")
            params.append(status)
        if date_from:
            filters.append("created_at>=?")
            params.append(date_from)
        if date_to:
            filters.append("created_at<=?")
            params.append(date_to)
        where = f"WHERE {' AND '.join(filters)}" if filters else ""
        total_row = self._fetchone(f"SELECT COUNT(*) AS total FROM ai_video_jobs {where}", tuple(params)) or {"total": 0}
        rows = self._fetchall(
            f"SELECT * FROM ai_video_jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            tuple(params + [max(1, min(200, int(limit))), max(0, int(offset))]),
        )
        summary_rows = self._fetchall(
            f"SELECT status, COUNT(*) AS count FROM ai_video_jobs {where} GROUP BY status",
            tuple(params),
        )
        return {
            "jobs": [_job_row_to_dict(r) for r in rows],
            "total": int(total_row.get("total") or 0),
            "summary": summary_rows,
        }

    def get_admin_job_detail(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.get_job(job_id)

    def cancel_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        job = self.get_job(job_id)
        if not job:
            return None
        if job.get("status") in {"completed", "failed"}:
            return job
        self.update_job(
            job_id,
            {
                "status": "failed",
                "errorCode": "cancelled",
                "errorMessage": "Job dibatalkan admin.",
                "failedAt": _now_iso(),
                "completedAt": _now_iso(),
            },
        )
        return self.get_job(job_id)

    def cleanup_old_jobs(self, retention_days: int) -> Dict[str, Any]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=int(retention_days))
        rows = self._fetchall("SELECT id, status, created_at FROM ai_video_jobs")
        scanned = 0
        removed = 0
        with connection_scope(db_path=self.db_path) as conn:
            for row in rows:
                scanned += 1
                created_raw = row.get("created_at")
                if not created_raw:
                    continue
                try:
                    created_at = datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
                except Exception:
                    continue
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                if created_at >= cutoff:
                    continue
                if str(row.get("status")) in {"queued", "processing"}:
                    continue
                conn.execute("DELETE FROM ai_video_jobs WHERE id=?", (row.get("id"),))
                removed += 1
        return {"scanned": scanned, "removed": removed}
