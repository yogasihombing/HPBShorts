import asyncio
import json
import os
import time
from typing import Dict

# LEGACY NON-AI WORKER ADAPTER - isolated transitional dependency.


def _legacy():
    import backend.app.legacy_app as app

    return app


def _processing_dir() -> str:
    app = _legacy()
    path = os.path.join(app.EXTERNAL_QUEUE_DIR, "processing")
    os.makedirs(path, exist_ok=True)
    return path


def _cancel_or_pause_payload(job_id: str, provider: str, previous: Dict | None = None) -> Dict:
    app = _legacy()
    previous = previous or {}
    paused = app._read_paused_payload(job_id) or {}
    resume_from_stage = str(paused.get("resume_from_stage") or previous.get("failed_stage") or "download").lower()
    progress_pct = float(paused.get("progress_pct") or previous.get("progress_pct") or 0.0)
    rendered_clips = int(paused.get("rendered_clips") or previous.get("rendered_clips") or 0)
    total_clips = paused.get("total_clips", previous.get("total_clips"))
    source_url = paused.get("source_url") or previous.get("source_url")
    source_input_path = paused.get("source_input_path") or previous.get("source_input_path")

    if paused:
        logs = list(paused.get("logs") or previous.get("logs") or [])
        if not logs:
            logs = [f"Job {job_id} paused by user."]
        return {
            "status": "paused",
            "logs": logs,
            "result": previous.get("result"),
            "provider": provider,
            "stage": "paused",
            "progress_pct": progress_pct,
            "eta_seconds": None,
            "retry_count": 0,
            "max_retries": app.MAX_JOB_RETRIES,
            "queue_position": None,
            "rendered_clips": rendered_clips,
            "total_clips": total_clips,
            "cache_hit": previous.get("cache_hit", False),
            "budget": previous.get("budget") or app._budget_snapshot(),
            "failed_stage": resume_from_stage,
            "last_retry_from_stage": None,
            "retryable_stages": ["download", "transcribe", "analyze", "render"],
            "source_url": source_url,
            "source_input_path": source_input_path,
            "updated_at": app._now(),
        }

    return {
        "status": "cancelled",
        "logs": ["Job cancelled by user."],
        "result": previous.get("result"),
        "provider": provider,
        "stage": "cancelled",
        "progress_pct": 0.0,
        "eta_seconds": None,
        "retry_count": 0,
        "max_retries": app.MAX_JOB_RETRIES,
        "queue_position": None,
        "rendered_clips": previous.get("rendered_clips", 0),
        "total_clips": previous.get("total_clips"),
        "cache_hit": previous.get("cache_hit", False),
        "budget": previous.get("budget") or app._budget_snapshot(),
        "failed_stage": None,
        "last_retry_from_stage": None,
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "source_url": source_url,
        "source_input_path": source_input_path,
        "updated_at": app._now(),
    }


def _recover_orphaned_processing_jobs() -> None:
    app = _legacy()
    processing_dir = _processing_dir()
    recovered = 0
    for name in sorted(os.listdir(processing_dir)):
        if not name.endswith(".json"):
            continue

        src = os.path.join(processing_dir, name)
        dst = os.path.join(app.EXTERNAL_PENDING_DIR, name)
        try:
            with open(src, "r") as f:
                payload = json.load(f)
            job_id = payload.get("job_id")
            job_data = payload.get("job_data", {})

            if job_id and app._is_external_cancel_requested(job_id):
                os.remove(src)
                app._write_external_status(
                    job_id,
                    _cancel_or_pause_payload(job_id, job_data.get("provider", "gemini")),
                )
                continue

            if os.path.exists(dst):
                os.remove(src)
                continue

            os.rename(src, dst)
            recovered += 1

            if job_id:
                previous = app._read_external_status(job_id) or {}
                logs = list(previous.get("logs") or [])
                logs.append("Worker restarted; recovered orphaned processing job and re-queued it.")
                app._write_external_status(job_id, {
                    "status": "queued",
                    "logs": logs,
                    "result": previous.get("result"),
                    "provider": job_data.get("provider", previous.get("provider", "gemini")),
                    "stage": "queued",
                    "progress_pct": 0.0,
                    "eta_seconds": None,
                    "retry_count": previous.get("retry_count", 0),
                    "max_retries": app.MAX_JOB_RETRIES,
                    "queue_position": None,
                    "rendered_clips": previous.get("rendered_clips", 0),
                    "total_clips": previous.get("total_clips"),
                    "cache_hit": previous.get("cache_hit", False),
                    "budget": previous.get("budget") or app._budget_snapshot(),
                    "failed_stage": previous.get("failed_stage"),
                    "last_retry_from_stage": previous.get("last_retry_from_stage"),
                    "retryable_stages": ["download", "transcribe", "analyze", "render"],
                })
        except Exception as e:
            print(f"⚠️ Failed recovering orphaned processing job {name}: {e}")

    if recovered:
        print(f"♻️ Recovered {recovered} orphaned processing job(s).")


def _status_from_job(job_id: str) -> Dict:
    app = _legacy()
    job = app.jobs.get(job_id, {})
    return {
        "status": job.get("status", "queued"),
        "logs": job.get("logs", []),
        "result": job.get("result"),
        "provider": job.get("provider", "gemini"),
        "stage": job.get("stage", "unknown"),
        "progress_pct": job.get("progress_pct", 0.0),
        "eta_seconds": job.get("eta_seconds"),
        "retry_count": job.get("retry_count", 0),
        "max_retries": job.get("max_retries", app.MAX_JOB_RETRIES),
        "queue_position": None,
        "rendered_clips": job.get("rendered_clips", 0),
        "total_clips": job.get("total_clips"),
        "cache_hit": job.get("cache_hit", False),
        "budget": job.get("budget") or app._budget_snapshot(),
        "failed_stage": job.get("failed_stage"),
        "last_retry_from_stage": job.get("last_retry_from_stage"),
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "source_url": job.get("source_url"),
        "source_input_path": job.get("source_input_path"),
    }


async def _run_one(processing_file: str):
    app = _legacy()
    with open(processing_file, "r") as f:
        payload = json.load(f)
    job_id = payload["job_id"]
    job_data = payload["job_data"]
    if app._is_external_cancel_requested(job_id):
        app._write_external_status(
            job_id,
            _cancel_or_pause_payload(job_id, job_data.get("provider", "gemini")),
        )
        try:
            os.remove(processing_file)
        except Exception:
            pass
        return

    app.jobs[job_id] = {
        "status": "queued",
        "logs": [f"Worker picked job {job_id}."],
        **job_data,
        "stage": "queued",
        "progress_pct": 0.0,
        "eta_seconds": None,
        "retry_count": 0,
        "max_retries": app.MAX_JOB_RETRIES,
        "rendered_clips": 0,
        "total_clips": None,
        "cache_hit": False,
    }
    app._write_external_status(job_id, _status_from_job(job_id))

    task = asyncio.create_task(app.run_job(job_id, app.jobs[job_id]))
    while not task.done():
        app._write_external_status(job_id, _status_from_job(job_id))
        await asyncio.sleep(1)
    await task
    app._write_external_status(job_id, _status_from_job(job_id))

    try:
        os.remove(processing_file)
    except Exception:
        pass


async def main():
    app = _legacy()
    processing_dir = _processing_dir()
    print("🚀 External worker started.")
    _recover_orphaned_processing_jobs()
    while True:
        pending = sorted(
            [f for f in os.listdir(app.EXTERNAL_PENDING_DIR) if f.endswith(".json")]
        )
        if not pending:
            await asyncio.sleep(1)
            continue

        next_name = pending[0]
        src = os.path.join(app.EXTERNAL_PENDING_DIR, next_name)
        dst = os.path.join(processing_dir, next_name)
        try:
            os.rename(src, dst)
        except FileNotFoundError:
            await asyncio.sleep(0.1)
            continue
        except Exception:
            await asyncio.sleep(0.2)
            continue

        try:
            await _run_one(dst)
        except Exception as e:
            print(f"❌ Worker job failed unexpectedly: {e}")
            try:
                with open(dst, "r") as f:
                    p = json.load(f)
                job_id = p.get("job_id")
                output_dir = p.get("job_data", {}).get("output_dir")
                if job_id:
                    try:
                        app._cleanup_orphan_temp_clips(output_dir, job_id=job_id)
                    except Exception:
                        pass
                    app._write_external_status(job_id, {
                        "status": "failed",
                        "logs": [f"Worker crash: {e}"],
                        "result": None,
                        "provider": p.get("job_data", {}).get("provider", "gemini"),
                        "stage": "failed",
                        "progress_pct": 0.0,
                        "eta_seconds": None,
                        "retry_count": 0,
                        "max_retries": app.MAX_JOB_RETRIES,
                        "queue_position": None,
                        "rendered_clips": 0,
                        "total_clips": None,
                        "cache_hit": False,
                        "budget": app._budget_snapshot(),
                        "failed_stage": "unknown",
                        "last_retry_from_stage": None,
                        "retryable_stages": ["download", "transcribe", "analyze", "render"],
                    })
            except Exception:
                pass
            try:
                os.remove(dst)
            except Exception:
                pass


if __name__ == "__main__":
    asyncio.run(main())
