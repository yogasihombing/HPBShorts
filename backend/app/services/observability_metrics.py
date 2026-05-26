"""Read-only observability metrics aggregator.

Collects operational metrics from existing DB jobs and clip metadata files
without mutating any runtime state or persisted artifacts.
"""

from __future__ import annotations

import glob
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..core.config import get_settings
from ..db.ai_video_repo import AiVideoRepository
from ..db.session import resolve_ai_video_db_path


def _parse_dt(raw: Any) -> Optional[datetime]:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except Exception:
        return None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ObservabilityMetricsService:
    def __init__(self, db_path: Optional[str] = None):
        self.repo = AiVideoRepository(db_path=db_path or resolve_ai_video_db_path())
        self.settings = get_settings()

    def get_metrics(self, window: str = "7d", limit: int = 100, include_jobs: bool = False) -> Dict[str, Any]:
        now = _utc_now()
        since = self._window_since(window, now)
        date_from = since.isoformat() if since else None
        date_to = now.isoformat()

        db_jobs = self._get_jobs_in_window(date_from=date_from, date_to=date_to)
        clip_records = self._get_clip_records_from_metadata(since=since)

        summary = self._calculate_summary_metrics(db_jobs, clip_records)
        stage_metrics = self._calculate_stage_metrics(db_jobs)
        failure_reasons = self._calculate_failure_reasons(db_jobs)
        provider_usage = self._calculate_provider_usage(db_jobs, clip_records)
        quality_gate = self._calculate_quality_gate_metrics(clip_records)
        platform_metrics = self._calculate_platform_metrics(clip_records)

        result: Dict[str, Any] = {
            "window": window if window in {"24h", "7d", "30d", "all"} else "7d",
            "generated_at": now.isoformat(),
            "summary": summary,
            "stage_metrics": stage_metrics,
            "failure_reasons": failure_reasons,
            "provider_usage": provider_usage,
            "quality_gate": quality_gate,
            "platform_metrics": platform_metrics,
        }
        if include_jobs:
            result["recent_jobs"] = db_jobs[: max(0, min(limit, 100))]
        return result

    def get_health(self) -> Dict[str, Any]:
        now = _utc_now()
        output_dir_found = os.path.isdir(self.settings.output_dir)
        metadata_readable = True
        try:
            _ = self._get_clip_records_from_metadata(since=now - timedelta(days=30))
        except Exception:
            metadata_readable = False
        db_readable = True
        try:
            self.repo.list_history(limit=1)
        except Exception:
            db_readable = False
        status = "ok" if (output_dir_found and metadata_readable and db_readable) else "degraded"
        return {
            "status": status,
            "generated_at": now.isoformat(),
            "checks": {
                "metadata_readable": metadata_readable,
                "output_dir_found": output_dir_found,
                "db_readable": db_readable,
            },
        }

    def _window_since(self, window: str, now: datetime) -> Optional[datetime]:
        if window == "24h":
            return now - timedelta(hours=24)
        if window == "7d":
            return now - timedelta(days=7)
        if window == "30d":
            return now - timedelta(days=30)
        if window == "all":
            return None
        return now - timedelta(days=7)

    def _get_jobs_in_window(self, date_from: Optional[str], date_to: Optional[str]) -> List[Dict[str, Any]]:
        try:
            result = self.repo.list_admin_jobs(
                status=None,
                limit=1000,
                offset=0,
                date_from=date_from,
                date_to=date_to,
            )
            jobs = result.get("jobs", [])
            return jobs if isinstance(jobs, list) else []
        except Exception:
            all_jobs = self.repo.list_history(limit=1000)
            jobs = all_jobs if isinstance(all_jobs, list) else []
            if not date_from and not date_to:
                return jobs
            dt_from = _parse_dt(date_from)
            dt_to = _parse_dt(date_to)
            out = []
            for job in jobs:
                created = _parse_dt(job.get("createdAt"))
                if not created:
                    continue
                if dt_from and created < dt_from:
                    continue
                if dt_to and created > dt_to:
                    continue
                out.append(job)
            return out

    def _get_clip_records_from_metadata(self, since: Optional[datetime]) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        output_dir = self.settings.output_dir
        if not os.path.isdir(output_dir):
            return records

        pattern = os.path.join(output_dir, "*", "*_metadata.json")
        for meta_path in glob.glob(pattern):
            try:
                if since:
                    mtime = datetime.fromtimestamp(os.path.getmtime(meta_path), tz=timezone.utc)
                    if mtime < since:
                        continue
                with open(meta_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                shorts = data.get("shorts")
                if not isinstance(shorts, list):
                    continue
                for clip in shorts:
                    if not isinstance(clip, dict):
                        continue
                    records.append(
                        {
                            "clip": clip,
                            "batch_action_history": data.get("batch_action_history", []),
                            "meta_path": meta_path,
                        }
                    )
            except Exception:
                continue
        return records

    def _calculate_summary_metrics(self, jobs: List[Dict[str, Any]], clips: List[Dict[str, Any]]) -> Dict[str, Any]:
        total_jobs = len(jobs)
        success_jobs = sum(1 for j in jobs if j.get("status") == "completed")
        failed_jobs = sum(1 for j in jobs if j.get("status") == "failed")
        partial_jobs = sum(1 for j in jobs if j.get("status") in {"queued", "processing"})
        success_rate = (success_jobs / total_jobs) if total_jobs > 0 else 0.0

        total_clips = len(clips)
        published_clips = 0
        blocked_publish = 0
        warning_publish = 0

        for rec in clips:
            clip = rec["clip"]
            pub = clip.get("publish_status")
            if isinstance(pub, dict):
                for state in pub.values():
                    status = str((state or {}).get("status") or "").lower()
                    if status == "published":
                        published_clips += 1
                    elif status == "blocked":
                        blocked_publish += 1
            qa = clip.get("quality_gate_v2_by_platform")
            if isinstance(qa, dict):
                for platform_data in qa.values():
                    qstatus = str((platform_data or {}).get("status") or "").lower()
                    if qstatus == "blocked":
                        blocked_publish += 1
                    elif qstatus == "warning":
                        warning_publish += 1

        return {
            "total_jobs": total_jobs,
            "success_jobs": success_jobs,
            "failed_jobs": failed_jobs,
            "partial_jobs": partial_jobs,
            "success_rate": round(success_rate, 3),
            "total_clips": total_clips,
            "published_clips": published_clips,
            "blocked_publish": blocked_publish,
            "warning_publish": warning_publish,
        }

    def _calculate_stage_metrics(self, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        stages = ["download", "transcribe", "analyze", "render", "subtitle", "hook", "packaging", "quality_gate", "publish"]
        success_jobs = sum(1 for j in jobs if j.get("status") == "completed")
        failed_jobs = sum(1 for j in jobs if j.get("status") == "failed")
        out: List[Dict[str, Any]] = []
        for stage in stages:
            total = success_jobs + failed_jobs
            out.append(
                {
                    "stage": stage,
                    "success": success_jobs,
                    "failed": failed_jobs,
                    "success_rate": round((success_jobs / total) if total > 0 else 0.0, 3),
                    "avg_duration_ms": None,
                }
            )
        return out

    def _calculate_failure_reasons(self, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        counts: Dict[str, int] = {}
        for job in jobs:
            if job.get("status") != "failed":
                continue
            reason = str(job.get("errorMessage") or job.get("errorCode") or "unknown").strip()
            if not reason:
                reason = "unknown"
            if len(reason) > 120:
                reason = reason[:120] + "..."
            lower = reason.lower()
            if "quota" in lower or "limit" in lower:
                reason = "Quota exceeded"
            elif "timeout" in lower:
                reason = "Operation timeout"
            elif "network" in lower:
                reason = "Network error"
            elif "safety" in lower:
                reason = "Safety policy violation"
            elif "credit" in lower:
                reason = "Insufficient credit"
            counts[reason] = counts.get(reason, 0) + 1
        rows = [{"reason": k, "count": v} for k, v in counts.items()]
        rows.sort(key=lambda x: x["count"], reverse=True)
        return rows

    def _calculate_provider_usage(self, jobs: List[Dict[str, Any]], clips: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        stats: Dict[str, Dict[str, int]] = {}
        for job in jobs:
            provider = str(job.get("provider") or "unknown").lower()
            if provider not in stats:
                stats[provider] = {"success": 0, "failed": 0, "total": 0, "fallback_count": 0}
            stats[provider]["total"] += 1
            if job.get("status") == "completed":
                stats[provider]["success"] += 1
            elif job.get("status") == "failed":
                stats[provider]["failed"] += 1
        for rec in clips:
            clip = rec["clip"]
            used = str(clip.get("clip_provider_used") or "unknown").lower()
            if used not in stats:
                stats[used] = {"success": 0, "failed": 0, "total": 0, "fallback_count": 0}
            stats[used]["total"] += 1
            if clip.get("clip_provider_fallback_reason") or clip.get("clip_provider_attempts"):
                stats[used]["fallback_count"] += 1

        out = []
        for provider, row in stats.items():
            total = row["total"]
            out.append(
                {
                    "provider": provider,
                    "success": row["success"],
                    "failed": row["failed"],
                    "total": total,
                    "fallback_count": row["fallback_count"],
                    "success_rate": round((row["success"] / total) if total > 0 else 0.0, 3),
                }
            )
        out.sort(key=lambda x: x["total"], reverse=True)
        return out

    def _calculate_quality_gate_metrics(self, clips: List[Dict[str, Any]]) -> Dict[str, Any]:
        passed = 0
        warning = 0
        blocked = 0
        check_counts: Dict[str, int] = {}
        blocked_reasons: Dict[str, int] = {}

        for rec in clips:
            clip = rec["clip"]
            qa = clip.get("quality_gate_v2_by_platform")
            if not isinstance(qa, dict):
                continue
            for pdata in qa.values():
                if not isinstance(pdata, dict):
                    continue
                status = str(pdata.get("status") or "").lower()
                if status == "passed":
                    passed += 1
                elif status == "warning":
                    warning += 1
                elif status == "blocked":
                    blocked += 1
                checks = pdata.get("checks")
                if isinstance(checks, list):
                    for c in checks:
                        if not isinstance(c, dict):
                            continue
                        cid = str(c.get("id") or c.get("check_id") or "unknown")
                        cstatus = str(c.get("status") or "").lower()
                        if cstatus in {"fail", "failed", "warning"}:
                            check_counts[cid] = check_counts.get(cid, 0) + 1
                        if status == "blocked" and cstatus in {"fail", "failed"}:
                            reason = str(c.get("reason") or cid)
                            blocked_reasons[reason] = blocked_reasons.get(reason, 0) + 1

        top_failed_checks = [{"check_id": k, "count": v} for k, v in sorted(check_counts.items(), key=lambda kv: kv[1], reverse=True)[:10]]
        blocked_reason_leaderboard = [{"reason": k, "count": v} for k, v in sorted(blocked_reasons.items(), key=lambda kv: kv[1], reverse=True)[:10]]
        return {
            "passed": passed,
            "warning": warning,
            "blocked": blocked,
            "top_failed_checks": top_failed_checks,
            "blocked_reason_leaderboard": blocked_reason_leaderboard,
        }

    def _calculate_platform_metrics(self, clips: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        stats: Dict[str, Dict[str, int]] = {}
        for rec in clips:
            clip = rec["clip"]
            pub = clip.get("publish_status")
            if not isinstance(pub, dict):
                continue
            for platform, state in pub.items():
                p = str(platform or "unknown").lower()
                s = str((state or {}).get("status") or "").lower()
                if p not in stats:
                    stats[p] = {"published": 0, "scheduled": 0, "blocked": 0, "failed": 0, "already_published": 0}
                if s in stats[p]:
                    stats[p][s] += 1
        out = [{"platform": p, **v} for p, v in stats.items()]
        out.sort(key=lambda x: x["platform"])
        return out


def get_observability_metrics_service() -> ObservabilityMetricsService:
    return ObservabilityMetricsService()

