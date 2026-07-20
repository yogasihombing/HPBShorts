"""ARCHIVED LEGACY APP - DO NOT USE IN RUNTIME.

This module is preserved for emergency rollback/reference only.
Runtime source-of-truth is `backend.app.main`.
"""

import os
import uuid
import subprocess
import threading
import json
import shutil
import glob
import time
import asyncio
import re
import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from typing import Dict, Optional, List, Protocol, Any, Tuple, TypedDict, cast
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request, Header, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pydantic import BaseModel
from s3_uploader import upload_job_artifacts, list_all_clips, upload_actor_to_s3, list_actor_gallery, upload_video_to_gallery, list_video_gallery
from backend.app.storage import (
    LocalStorageProvider as ModularLocalStorageProvider,
    S3CompatibleStorageProvider as ModularS3CompatibleStorageProvider,
    get_ai_video_storage as modular_get_ai_video_storage,
)
from backend.app.services.platform_packaging import (
    SUPPORTED_PLATFORMS as SUPPORTED_PACKAGE_PLATFORMS,
    build_platform_package_prompt,
    generate_platform_packages_for_clip,
    normalize_platform_package,
    parse_ai_platform_packages,
)
from backend.app.services.clip_count_policy import (
    ClipCountConfig,
    clip_rank_score,
    resolve_clip_count_config,
    resolve_clip_score_threshold_config,
    select_dynamic_clips,
    split_clips_by_score_threshold,
)
from backend.app.services.quality_gate_v2 import (
    evaluate_quality_gate_v2,
    resolve_quality_gate_config,
)
from backend.app.services.viral_score_policy import ensure_hook_variants, normalize_clip_scoring
from backend.app.providers.ai_video import (
    GoogleVeoVideoProvider as ModularGoogleVeoVideoProvider,
    get_ai_video_provider as modular_get_ai_video_provider,
)
from google import genai

class RequesterIdentity(TypedDict):
    user_id: Optional[str]
    requester_key: str


load_dotenv()

# Constants
UPLOAD_DIR = "uploads"
OUTPUT_DIR = "output"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
CACHE_INDEX_PATH = os.path.join(OUTPUT_DIR, ".clip_cache_index.json")
BUDGET_LEDGER_PATH = os.path.join(OUTPUT_DIR, ".daily_budget_ledger.json")
EXTERNAL_QUEUE_DIR = os.path.join(OUTPUT_DIR, "_queue")
EXTERNAL_PENDING_DIR = os.path.join(EXTERNAL_QUEUE_DIR, "pending")
EXTERNAL_STATUS_DIR = os.path.join(EXTERNAL_QUEUE_DIR, "status")
EXTERNAL_CANCEL_DIR = os.path.join(EXTERNAL_QUEUE_DIR, "cancelled")
EXTERNAL_PAUSED_DIR = os.path.join(EXTERNAL_QUEUE_DIR, "paused")
EXTERNAL_DELETED_DIR = os.path.join(EXTERNAL_QUEUE_DIR, "deleted")
os.makedirs(EXTERNAL_PENDING_DIR, exist_ok=True)
os.makedirs(EXTERNAL_STATUS_DIR, exist_ok=True)
os.makedirs(EXTERNAL_CANCEL_DIR, exist_ok=True)
os.makedirs(EXTERNAL_PAUSED_DIR, exist_ok=True)
os.makedirs(EXTERNAL_DELETED_DIR, exist_ok=True)

# Configuration
# Default to 1 if not set, but user can set higher for powerful servers
MAX_CONCURRENT_JOBS = int(os.environ.get("MAX_CONCURRENT_JOBS", "5"))
MAX_FILE_SIZE_MB = int(os.environ.get("MAX_FILE_SIZE_MB", "4096"))  # default 4GB, configurable
MAX_JOB_RETRIES = int(os.environ.get("MAX_JOB_RETRIES", "1"))
CACHE_REUSE_ENABLED = os.environ.get("CACHE_REUSE_ENABLED", "true").lower() in ("1", "true", "yes")

DAILY_BUDGET_TOTAL_USD = float(os.environ.get("DAILY_BUDGET_TOTAL_USD", "0") or 0)
DAILY_BUDGET_GEMINI_USD = float(os.environ.get("DAILY_BUDGET_GEMINI_USD", "0") or 0)
DAILY_BUDGET_OPENAI_USD = float(os.environ.get("DAILY_BUDGET_OPENAI_USD", "0") or 0)
DAILY_BUDGET_ELEVENLABS_USD = float(os.environ.get("DAILY_BUDGET_ELEVENLABS_USD", "0") or 0)
DAILY_BUDGET_ALERT_RATIO = float(os.environ.get("DAILY_BUDGET_ALERT_RATIO", "0.8") or 0.8)
ELEVENLABS_COST_PER_MIN_USD = float(os.environ.get("ELEVENLABS_COST_PER_MIN_USD", "0.30") or 0.30)
BACKGROUND_WORKER_MODE = os.environ.get("BACKGROUND_WORKER_MODE", "internal").strip().lower()
EXTERNAL_WORKER_ENABLED = BACKGROUND_WORKER_MODE == "external"
RUN_INTERNAL_WORKER = not EXTERNAL_WORKER_ENABLED
PUBLISH_QA_ENABLED = os.environ.get("PUBLISH_QA_ENABLED", "true").lower() in ("1", "true", "yes")
QA_BLACK_MAX_SEC = float(os.environ.get("QA_BLACK_MAX_SEC", "0.5") or 0.5)
QA_AUDIO_CLIP_DB = float(os.environ.get("QA_AUDIO_CLIP_DB", "-0.8") or -0.8)
QA_RATIO_TOLERANCE = float(os.environ.get("QA_RATIO_TOLERANCE", "0.03") or 0.03)
QA_TARGET_LUFS = float(os.environ.get("QA_TARGET_LUFS", "-14.0") or -14.0)
QA_LUFS_TOLERANCE = float(os.environ.get("QA_LUFS_TOLERANCE", "1.5") or 1.5)
QA_SUBTITLE_OVERFLOW_BLOCK = os.environ.get("QA_SUBTITLE_OVERFLOW_BLOCK", "false").lower() in ("1", "true", "yes")


def _host_load_snapshot() -> Dict[str, Optional[float]]:
    cpu_count = os.cpu_count() or 1
    try:
        load_1m = os.getloadavg()[0]
    except Exception:
        load_1m = 0.0
    load_ratio = (load_1m / cpu_count) if cpu_count > 0 else 0.0

    mem_available_gb = None
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            lines = f.readlines()
        mem_avail_line = next((ln for ln in lines if ln.startswith("MemAvailable:")), None)
        if mem_avail_line:
            kb = int(mem_avail_line.split()[1])
            mem_available_gb = kb / (1024 * 1024)
    except Exception:
        pass

    return {
        "cpu_count": cpu_count,
        "load_1m": load_1m,
        "load_ratio": load_ratio,
        "mem_available_gb": mem_available_gb,
    }


def _pick_auto_final_profile(duration_sec: float) -> Tuple[str, str]:
    snap = _host_load_snapshot()
    load_ratio = float(snap.get("load_ratio") or 0.0)
    mem_available_gb = snap.get("mem_available_gb")

    if load_ratio >= 0.90:
        return "hd", f"high_cpu_load:{load_ratio:.2f}"
    if mem_available_gb is not None and mem_available_gb < 2.0:
        return "hd", f"low_ram:{mem_available_gb:.2f}GB"

    if duration_sec <= 60 and load_ratio <= 0.60 and (mem_available_gb is None or mem_available_gb >= 6.0):
        return "4k", f"short_final:{duration_sec:.0f}s_healthy_host"
    if duration_sec <= 120 and load_ratio <= 0.50 and (mem_available_gb is None or mem_available_gb >= 8.0):
        return "4k", f"mid_final:{duration_sec:.0f}s_strong_host"
    return "hd", f"duration_or_load_guard:{duration_sec:.0f}s"
# NOTE: Keep draft/session data longer in memory (default 24h).
JOB_SESSION_RETENTION_SECONDS = int(os.environ.get("JOB_SESSION_RETENTION_SECONDS", "86400"))
# NOTE: Do NOT auto-delete generated clip folders by default. User can delete manually from UI.
AUTO_PURGE_OUTPUT = os.environ.get("AUTO_PURGE_OUTPUT", "false").lower() in ("1", "true", "yes")
# Temporary upload cleanup retention (default 24h).
UPLOAD_RETENTION_SECONDS = int(os.environ.get("UPLOAD_RETENTION_SECONDS", "86400"))
DISABLE_YOUTUBE_URL = os.environ.get("DISABLE_YOUTUBE_URL", "false").lower() in ("1", "true", "yes")
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5175").split(",") if o.strip()]
APP_ENV = os.environ.get("APP_ENV", "development").strip().lower()
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
ENABLE_API_DOCS = os.environ.get("ENABLE_API_DOCS", "true").lower() in ("1", "true", "yes")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

# Application State
job_queue = asyncio.Queue()
jobs: Dict[str, Dict] = {}
thumbnail_sessions: Dict[str, Dict] = {}
publish_jobs: Dict[str, Dict] = {}  # {publish_id: {status, result, error}}
# Semester to limit concurrency to MAX_CONCURRENT_JOBS
concurrency_semaphore = asyncio.Semaphore(MAX_CONCURRENT_JOBS)


def _now() -> float:
    return time.time()


def _set_stage(job_id: str, stage: str, progress: Optional[float] = None):
    job = jobs.get(job_id)
    if not job:
        return
    job["stage"] = stage
    job["last_activity_at"] = _now()
    if progress is not None:
        job["progress_pct"] = max(0.0, min(100.0, float(progress)))
    # Simple ETA estimator from elapsed/progress.
    started_at = job.get("started_at")
    pct = job.get("progress_pct", 0.0)
    if started_at and pct > 0:
        elapsed = max(0.0, _now() - started_at)
        remaining = max(0.0, (elapsed * (100.0 - pct) / pct))
        job["eta_seconds"] = int(remaining)
    else:
        job["eta_seconds"] = None


def _update_observability_from_log(job_id: str, line: str):
    text = (line or "").strip()
    if not text:
        return
    lower = text.lower()
    job = jobs.get(job_id)
    if not job:
        return

    # yt-dlp download progress: [download] 86.8% ...
    m_dl = re.search(r"\[download\]\s+(\d+(?:\.\d+)?)%", lower)
    if m_dl:
        pct = float(m_dl.group(1))
        _set_stage(job_id, "download", 5 + (pct * 0.20))  # 5..25
        return

    m_duration = re.search(r"source duration:\s*(\d+(?:\.\d+)?)s", lower)
    if not m_duration:
        m_duration = re.search(r"(?:[?&]|\b)dur=(\d+(?:\.\d+)?)", text)
    if m_duration:
        duration = float(m_duration.group(1))
        if duration > 0:
            job["source_duration_seconds"] = duration

    if "transcribing video with faster-whisper" in lower or "transcribing audio from" in lower:
        now_ts = _now()
        if not job.get("transcribe_started_at"):
            job["transcribe_started_at"] = now_ts
        job["transcribe_last_signal_at"] = now_ts
        _set_stage(job_id, "transcribe", max(job.get("progress_pct", 0.0), 28.0))
        return

    m_transcribe_segment = re.search(
        r"\[(\d+(?:\.\d+)?)s\s*->\s*(\d+(?:\.\d+)?)s\]",
        text,
    )
    if m_transcribe_segment:
        now_ts = _now()
        if not job.get("transcribe_started_at"):
            job["transcribe_started_at"] = now_ts
        job["transcribe_last_signal_at"] = now_ts
        end_sec = float(m_transcribe_segment.group(2))
        job["transcribe_last_end_seconds"] = max(
            float(job.get("transcribe_last_end_seconds", 0.0) or 0.0),
            end_sec,
        )
        duration = float(job.get("source_duration_seconds", 0.0) or 0.0)
        if duration > 0:
            transcribe_ratio = min(1.0, max(0.0, end_sec / duration))
            transcribe_progress = 28.0 + (transcribe_ratio * 28.0)  # 28..56
            _set_stage(
                job_id,
                "transcribe",
                max(job.get("progress_pct", 0.0), min(56.0, transcribe_progress)),
            )
        else:
            _set_stage(job_id, "transcribe", max(job.get("progress_pct", 0.0), 28.0))
        return

    if "analyzing with gemini" in lower or "analyzing with openai" in lower:
        _set_stage(job_id, "analyze", max(job.get("progress_pct", 0.0), 58.0))
        return

    if "found" in lower and "viral clips" in lower:
        _set_stage(job_id, "render", max(job.get("progress_pct", 0.0), 70.0))
        m_total = re.search(r"found\s+(\d+)\s+viral clips", lower)
        if m_total:
            job["total_clips"] = int(m_total.group(1))
            job["rendered_clips"] = 0
        return

    m_clip_start = re.search(r"processing clip\s+(\d+)", lower)
    if m_clip_start:
        idx = int(m_clip_start.group(1))
        total = max(1, int(job.get("total_clips") or idx))
        clip_progress = min(1.0, max(0.0, idx / total))
        _set_stage(job_id, "render", 70 + clip_progress * 25.0)  # 70..95
        return

    if "clip saved to" in lower or "clip " in lower and " ready:" in lower:
        rendered = int(job.get("rendered_clips", 0)) + 1
        job["rendered_clips"] = rendered
        total = max(1, int(job.get("total_clips") or rendered))
        clip_progress = min(1.0, rendered / total)
        _set_stage(job_id, "render", 72 + clip_progress * 24.0)  # 72..96
        return


def _apply_transcribe_progress_fallback(job_id: str, job: Dict[str, Any]):
    """Keep transcribe progress moving when whisper doesn't emit per-segment logs."""
    if str(job.get("stage") or "").lower() != "transcribe":
        return
    if str(job.get("status") or "").lower() not in ("processing", "queued", "retrying"):
        return

    current_pct = float(job.get("progress_pct", 0.0) or 0.0)
    if current_pct >= 56.0:
        return

    started_at = float(job.get("transcribe_started_at") or 0.0)
    if started_at <= 0:
        return

    source_duration = float(job.get("source_duration_seconds", 0.0) or 0.0)
    elapsed = max(0.0, _now() - started_at)
    # Conservative estimate on CPU path to avoid jumping too quickly.
    # For long videos this still gives visible movement instead of frozen 28%.
    expected_transcribe_seconds = max(180.0, source_duration * 0.60) if source_duration > 0 else 900.0
    ratio = min(1.0, elapsed / expected_transcribe_seconds)
    fallback_progress = 28.0 + (ratio * 28.0)  # 28..56
    if fallback_progress > current_pct:
        _set_stage(job_id, "transcribe", min(56.0, fallback_progress))

def _relocate_root_job_artifacts(job_id: str, job_output_dir: str) -> bool:
    """
    Backward-compat rescue:
    If main.py accidentally wrote metadata/clips into OUTPUT_DIR root (e.g. output/<jobid>_...),
    move them into output/<job_id>/ so the API can find and serve them.
    """
    try:
        os.makedirs(job_output_dir, exist_ok=True)
        root = OUTPUT_DIR
        pattern = os.path.join(root, f"{job_id}_*_metadata.json")
        meta_candidates = sorted(glob.glob(pattern), key=lambda p: os.path.getmtime(p), reverse=True)
        if not meta_candidates:
            return False

        # Move the newest metadata and its associated clips.
        metadata_path = meta_candidates[0]
        base_name = os.path.basename(metadata_path).replace("_metadata.json", "")

        # Move metadata
        dest_metadata = os.path.join(job_output_dir, os.path.basename(metadata_path))
        if os.path.abspath(metadata_path) != os.path.abspath(dest_metadata):
            shutil.move(metadata_path, dest_metadata)

        # Move any clips that match the same base_name into the job folder
        clip_pattern = os.path.join(root, f"{base_name}_clip_*.mp4")
        for clip_path in glob.glob(clip_pattern):
            dest_clip = os.path.join(job_output_dir, os.path.basename(clip_path))
            if os.path.abspath(clip_path) != os.path.abspath(dest_clip):
                shutil.move(clip_path, dest_clip)

        # Also move any temp_ clips that might remain
        temp_clip_pattern = os.path.join(root, f"temp_{base_name}_clip_*.mp4")
        for clip_path in glob.glob(temp_clip_pattern):
            dest_clip = os.path.join(job_output_dir, os.path.basename(clip_path))
            if os.path.abspath(clip_path) != os.path.abspath(dest_clip):
                shutil.move(clip_path, dest_clip)

        return True
    except Exception:
        return False

def _read_draft_from_disk(job_id: str) -> Optional[Dict]:
    """
    Load one clip-generator draft from output/<job_id> metadata (if available).
    Returns normalized clips with resolved /videos URLs.
    """
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        return None

    job_output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(job_output_dir):
        return None

    meta_files = sorted(
        glob.glob(os.path.join(job_output_dir, "*_metadata.json")),
        key=lambda p: os.path.getmtime(p),
        reverse=True,
    )
    if not meta_files:
        return None

    metadata_path = meta_files[0]
    try:
        with open(metadata_path, "r") as f:
            data = json.load(f)
    except Exception:
        backup_path = f"{metadata_path}.bak"
        if not os.path.exists(backup_path):
            return None
        try:
            with open(backup_path, "r") as f:
                data = json.load(f)
        except Exception:
            return None

    shorts = data.get("shorts", [])
    base_name = os.path.basename(metadata_path).replace("_metadata.json", "")
    clips: List[Dict] = []
    missing_clips = 0

    for idx, raw_clip in enumerate(shorts):
        clip = dict(raw_clip) if isinstance(raw_clip, dict) else {}
        video_url = clip.get("video_url")
        resolved_url = None
        if isinstance(video_url, str) and video_url.startswith("/videos/"):
            candidate_name = os.path.basename(video_url)
            if candidate_name and os.path.exists(os.path.join(job_output_dir, candidate_name)):
                resolved_url = video_url

        if not resolved_url:
            default_filename = f"{base_name}_clip_{idx + 1}.mp4"
            fallback_candidates = [
                default_filename,
                f"final_hd_{default_filename}",
                f"final_4k_{default_filename}",
                f"subtitled_{default_filename}",
                f"hook_{default_filename}",
                f"translated_id_{default_filename}",
            ]
            for candidate in fallback_candidates:
                candidate_path = os.path.join(job_output_dir, candidate)
                if os.path.exists(candidate_path) and os.path.getsize(candidate_path) > 0:
                    resolved_url = f"/videos/{safe_job_id}/{candidate}"
                    break
        if not resolved_url:
            missing_clips += 1
            continue

        clip["video_url"] = resolved_url
        clips.append(clip)

    updated_at = os.path.getmtime(metadata_path)
    created_at = os.path.getctime(metadata_path)

    return {
        "job_id": safe_job_id,
        "output_dir": job_output_dir,
        "metadata_path": metadata_path,
        "clips": clips,
        "missing_clips": missing_clips,
        "cost_analysis": data.get("cost_analysis"),
        "clip_provider_primary": data.get("clip_provider_primary"),
        "clip_provider_attempts": data.get("clip_provider_attempts"),
        "clip_provider_used": data.get("clip_provider_used"),
        "clip_provider_fallback_reason": data.get("clip_provider_fallback_reason"),
        "clip_provider_error_summary": data.get("clip_provider_error_summary"),
        "updated_at": updated_at,
        "created_at": created_at,
    }


def _clip_video_exists_for_job(job_id: str, clip: Dict) -> bool:
    if not isinstance(clip, dict):
        return False
    video_url = clip.get("video_url")
    if not isinstance(video_url, str) or "/videos/" not in video_url:
        return False
    filename = os.path.basename(video_url)
    if not filename:
        return False
    clip_path = os.path.join(OUTPUT_DIR, os.path.basename(job_id), filename)
    return os.path.exists(clip_path) and os.path.getsize(clip_path) > 0


def _load_cache_index() -> Dict[str, Dict]:
    try:
        if not os.path.exists(CACHE_INDEX_PATH):
            return {}
        with open(CACHE_INDEX_PATH, "r") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_cache_index(index: Dict[str, Dict]) -> None:
    try:
        with open(CACHE_INDEX_PATH, "w") as f:
            json.dump(index, f, indent=2)
    except Exception as e:
        print(f"⚠️ Failed saving cache index: {e}")


def _build_clip_cache_key(
    source_fingerprint: str,
    ai_provider: str,
) -> str:
    # Cache should separate provider + quality/transcribe settings because output can differ.
    parts = [
        f"src={source_fingerprint}",
        f"provider={ai_provider}",
        f"profile={os.environ.get('SHORTS_PROFILE', 'hd_fast')}",
        f"whisper_model={os.environ.get('WHISPER_MODEL_SIZE', 'small')}",
        f"whisper_speed_profile={os.environ.get('WHISPER_SPEED_PROFILE', 'fast')}",
        f"beam={os.environ.get('WHISPER_BEAM_SIZE', '1')}",
        f"best_of={os.environ.get('WHISPER_BEST_OF', '1')}",
        f"cond_prev={os.environ.get('WHISPER_CONDITION_ON_PREVIOUS_TEXT', 'false')}",
        f"language={os.environ.get('WHISPER_LANGUAGE_HINT', 'auto')}",
    ]
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _clone_cached_job_output(src_job_id: str, dst_job_id: str) -> Optional[Dict]:
    src = _read_draft_from_disk(src_job_id)
    if not src:
        return None

    src_dir = src["output_dir"]
    dst_dir = os.path.join(OUTPUT_DIR, dst_job_id)
    os.makedirs(dst_dir, exist_ok=True)

    for name in os.listdir(src_dir):
        src_path = os.path.join(src_dir, name)
        if not os.path.isfile(src_path):
            continue
        dst_path = os.path.join(dst_dir, name)
        try:
            # Try hardlink first for speed/storage; fallback to copy.
            os.link(src_path, dst_path)
        except Exception:
            shutil.copy2(src_path, dst_path)

    # Rehydrate normalized draft from cloned folder.
    return _read_draft_from_disk(dst_job_id)


def _today_key() -> str:
    return time.strftime("%Y-%m-%d")


def _load_budget_ledger() -> Dict[str, Dict]:
    try:
        if not os.path.exists(BUDGET_LEDGER_PATH):
            return {}
        with open(BUDGET_LEDGER_PATH, "r") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_budget_ledger(ledger: Dict[str, Dict]) -> None:
    try:
        with open(BUDGET_LEDGER_PATH, "w") as f:
            json.dump(ledger, f, indent=2)
    except Exception as e:
        print(f"⚠️ Failed saving budget ledger: {e}")


def _provider_limit(provider: str) -> float:
    p = (provider or "").lower().strip()
    if p == "gemini":
        return DAILY_BUDGET_GEMINI_USD
    if p == "openai":
        return DAILY_BUDGET_OPENAI_USD
    if p == "elevenlabs":
        return DAILY_BUDGET_ELEVENLABS_USD
    return 0.0


def _budget_snapshot(day: Optional[str] = None) -> Dict:
    date_key = day or _today_key()
    ledger = _load_budget_ledger()
    daily = ledger.get(date_key, {})
    providers = daily.get("providers", {})
    gemini_spend = float(providers.get("gemini", 0.0) or 0.0)
    openai_spend = float(providers.get("openai", 0.0) or 0.0)
    eleven_spend = float(providers.get("elevenlabs", 0.0) or 0.0)
    total_spend = float(daily.get("total", gemini_spend + openai_spend + eleven_spend) or 0.0)

    alerts = []
    def _maybe_alert(name: str, spent: float, limit: float):
        if limit <= 0:
            return
        ratio = spent / limit if limit > 0 else 0
        if ratio >= 1:
            alerts.append(f"{name} daily budget exceeded: ${spent:.2f}/${limit:.2f}")
        elif ratio >= DAILY_BUDGET_ALERT_RATIO:
            alerts.append(f"{name} near limit: ${spent:.2f}/${limit:.2f}")

    _maybe_alert("Gemini", gemini_spend, DAILY_BUDGET_GEMINI_USD)
    _maybe_alert("OpenAI", openai_spend, DAILY_BUDGET_OPENAI_USD)
    _maybe_alert("ElevenLabs", eleven_spend, DAILY_BUDGET_ELEVENLABS_USD)
    _maybe_alert("Total", total_spend, DAILY_BUDGET_TOTAL_USD)

    return {
        "date": date_key,
        "spent": {
            "total": round(total_spend, 6),
            "gemini": round(gemini_spend, 6),
            "openai": round(openai_spend, 6),
            "elevenlabs": round(eleven_spend, 6),
        },
        "limits": {
            "total": DAILY_BUDGET_TOTAL_USD,
            "gemini": DAILY_BUDGET_GEMINI_USD,
            "openai": DAILY_BUDGET_OPENAI_USD,
            "elevenlabs": DAILY_BUDGET_ELEVENLABS_USD,
        },
        "alerts": alerts,
    }


def _record_spend(provider: str, usd: float, job_id: Optional[str] = None, note: str = "") -> Dict:
    amount = max(0.0, float(usd or 0.0))
    if amount <= 0:
        return _budget_snapshot()
    date_key = _today_key()
    ledger = _load_budget_ledger()
    daily = ledger.setdefault(date_key, {"providers": {}, "total": 0.0, "entries": []})
    providers = daily.setdefault("providers", {})
    p = (provider or "unknown").lower().strip()
    providers[p] = float(providers.get(p, 0.0) or 0.0) + amount
    daily["total"] = float(daily.get("total", 0.0) or 0.0) + amount
    daily.setdefault("entries", []).append({
        "ts": _now(),
        "provider": p,
        "usd": amount,
        "job_id": job_id,
        "note": note,
    })
    _save_budget_ledger(ledger)
    return _budget_snapshot(date_key)


def _can_run_with_budget(provider: str) -> Tuple[bool, str]:
    snap = _budget_snapshot()
    spent = snap["spent"]
    limits = snap["limits"]
    p = (provider or "").lower().strip()
    if limits.get("total", 0) > 0 and spent.get("total", 0) >= limits["total"]:
        return False, f"Daily total budget reached (${spent['total']:.2f}/${limits['total']:.2f})."
    p_limit = limits.get(p, 0)
    p_spend = spent.get(p, 0)
    if p_limit > 0 and p_spend >= p_limit:
        return False, f"Daily {p} budget reached (${p_spend:.2f}/${p_limit:.2f})."
    return True, ""


def _run_cmd_capture(cmd: List[str]) -> str:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT)
        return out.decode(errors="ignore")
    except subprocess.CalledProcessError as e:
        return (e.output or b"").decode(errors="ignore")
    except Exception:
        return ""


def _qa_probe_video(file_path: str) -> Dict:
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json",
        file_path,
    ]
    raw = _run_cmd_capture(probe_cmd)
    try:
        data = json.loads(raw or "{}")
    except Exception:
        data = {}
    streams = data.get("streams", []) if isinstance(data, dict) else []
    fmt = data.get("format", {}) if isinstance(data, dict) else {}
    vstream = next((s for s in streams if "width" in s and "height" in s), {})
    width = int(vstream.get("width", 0) or 0)
    height = int(vstream.get("height", 0) or 0)
    duration = float(fmt.get("duration", 0) or 0)
    return {"width": width, "height": height, "duration": duration}


def _qa_black_frame_seconds(file_path: str) -> float:
    cmd = [
        "ffmpeg", "-hide_banner", "-i", file_path,
        "-vf", "blackdetect=d=0.1:pic_th=0.98",
        "-an", "-f", "null", "-"
    ]
    out = _run_cmd_capture(cmd)
    total = 0.0
    for m in re.finditer(r"black_duration:([0-9]+(?:\.[0-9]+)?)", out):
        try:
            total += float(m.group(1))
        except Exception:
            pass
    return total


def _qa_audio_peak_db(file_path: str) -> Optional[float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-i", file_path,
        "-af", "astats=metadata=1:reset=1",
        "-f", "null", "-"
    ]
    out = _run_cmd_capture(cmd)
    peaks = []
    for m in re.finditer(r"Peak level dB:\s*(-?[0-9]+(?:\.[0-9]+)?)", out):
        try:
            peaks.append(float(m.group(1)))
        except Exception:
            pass
    if not peaks:
        return None
    return max(peaks)


def _qa_audio_lufs(file_path: str) -> Dict:
    cmd = [
        "ffmpeg", "-hide_banner", "-i", file_path,
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-"
    ]
    out = _run_cmd_capture(cmd)
    m = re.search(r"\{[\s\S]*\"input_i\"[\s\S]*\}", out)
    if not m:
        return {"checked": False, "ok": True, "reason": "LUFS not measurable"}
    try:
        payload = json.loads(m.group(0))
        input_i = float(payload.get("input_i"))
        delta = abs(input_i - QA_TARGET_LUFS)
        ok = delta <= QA_LUFS_TOLERANCE
        return {
            "checked": True,
            "ok": ok,
            "input_lufs": input_i,
            "target_lufs": QA_TARGET_LUFS,
            "tolerance": QA_LUFS_TOLERANCE,
            "delta": delta,
        }
    except Exception:
        return {"checked": False, "ok": True, "reason": "LUFS parse error"}


def _qa_subtitle_overflow_risk(clip_data: Dict, transcript: Optional[Dict]) -> Dict:
    # Heuristic for overflow risk from transcript words within clip window.
    if not transcript or not isinstance(transcript, dict):
        return {"checked": False, "risk": "unknown", "reason": "Transcript not available"}
    start = float(clip_data.get("start", 0) or 0)
    end = float(clip_data.get("end", 0) or 0)
    words = []
    for seg in transcript.get("segments", []):
        for w in seg.get("words", []):
            ws = float(w.get("start", 0) or 0)
            we = float(w.get("end", ws) or ws)
            if we > start and ws < end:
                t = str(w.get("word", "")).strip()
                if t:
                    words.append(t)
    if not words:
        return {"checked": False, "risk": "unknown", "reason": "No words in clip"}
    long_word = max((len(w) for w in words), default=0)
    # Group by 6 words (same default in editor) and measure char density.
    groups = []
    for i in range(0, len(words), 6):
        groups.append(" ".join(words[i:i+6]))
    max_chars = max((len(g) for g in groups), default=0)
    risk = "ok"
    if long_word >= 22 or max_chars >= 46:
        risk = "high"
    elif long_word >= 18 or max_chars >= 38:
        risk = "medium"
    return {"checked": True, "risk": risk, "longest_word": long_word, "max_group_chars": max_chars}


def run_publish_qa(
    file_path: str,
    clip_data: Optional[Dict] = None,
    transcript: Optional[Dict] = None,
) -> Dict:
    probe = _qa_probe_video(file_path)
    width = probe["width"]
    height = probe["height"]
    ratio = (width / height) if width and height else 0
    target_ratio = 9 / 16
    ratio_ok = abs(ratio - target_ratio) <= QA_RATIO_TOLERANCE

    black_sec = _qa_black_frame_seconds(file_path)
    black_ok = black_sec <= QA_BLACK_MAX_SEC

    peak_db = _qa_audio_peak_db(file_path)
    audio_ok = True if peak_db is None else (peak_db <= QA_AUDIO_CLIP_DB)
    lufs = _qa_audio_lufs(file_path)
    lufs_ok = bool(lufs.get("ok", True))

    sub = _qa_subtitle_overflow_risk(clip_data or {}, transcript)
    subtitle_risk = str(sub.get("risk") or "unknown").lower()
    subtitle_ok = True if not QA_SUBTITLE_OVERFLOW_BLOCK else (subtitle_risk != "high")

    checks = {
        "safe_area_9_16": {"ok": ratio_ok, "ratio": ratio, "width": width, "height": height},
        "black_frame": {"ok": black_ok, "black_seconds": black_sec, "max_allowed": QA_BLACK_MAX_SEC},
        "audio_clipping": {"ok": audio_ok, "peak_db": peak_db, "limit_db": QA_AUDIO_CLIP_DB},
        "audio_loudness_lufs": lufs,
        "subtitle_overflow": {"ok": subtitle_ok, "blocking": QA_SUBTITLE_OVERFLOW_BLOCK, **sub},
    }
    errors = []
    if not ratio_ok:
        errors.append("Video aspect ratio is not within 9:16 safe tolerance.")
    if not black_ok:
        errors.append(f"Black frames detected: {black_sec:.2f}s (max {QA_BLACK_MAX_SEC:.2f}s).")
    if not audio_ok:
        errors.append(f"Audio clipping risk: peak {peak_db:.2f} dB (limit {QA_AUDIO_CLIP_DB:.2f} dB).")
    if not lufs_ok:
        errors.append(
            f"Audio loudness out of target: {lufs.get('input_lufs', 0):.2f} LUFS "
            f"(target {QA_TARGET_LUFS:.1f} ± {QA_LUFS_TOLERANCE:.1f})."
        )
    if QA_SUBTITLE_OVERFLOW_BLOCK and not subtitle_ok:
        errors.append("Subtitle overflow risk is high.")

    return {
        "pass": len(errors) == 0,
        "checks": checks,
        "errors": errors,
    }


def _external_status_path(job_id: str) -> str:
    return os.path.join(EXTERNAL_STATUS_DIR, f"{job_id}.json")


def _external_cancel_path(job_id: str) -> str:
    return os.path.join(EXTERNAL_CANCEL_DIR, f"{job_id}.cancel")


def _external_paused_payload_path(job_id: str) -> str:
    return os.path.join(EXTERNAL_PAUSED_DIR, f"{job_id}.json")


def _external_deleted_path(job_id: str) -> str:
    return os.path.join(EXTERNAL_DELETED_DIR, f"{job_id}.deleted")


def _is_external_deleted(job_id: str) -> bool:
    return os.path.exists(_external_deleted_path(job_id))


def _mark_external_deleted(job_id: str) -> None:
    with open(_external_deleted_path(job_id), "w") as f:
        f.write(str(_now()))


def _clear_external_deleted(job_id: str) -> None:
    try:
        os.remove(_external_deleted_path(job_id))
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"⚠️ Failed clearing deleted marker for {job_id}: {e}")


def _cleanup_orphan_temp_clips(output_dir: Optional[str], job_id: Optional[str] = None) -> int:
    """
    Delete orphan temporary clips (temp_*.mp4) left behind by failed clip jobs.
    Returns number of deleted files.
    """
    if not output_dir or not os.path.isdir(output_dir):
        return 0
    deleted = 0
    for temp_path in glob.glob(os.path.join(output_dir, "temp_*.mp4")):
        try:
            os.remove(temp_path)
            deleted += 1
        except Exception:
            pass
    if deleted > 0 and job_id:
        print(f"🧹 Cleaned {deleted} orphan temp clips for job {job_id}.")
    return deleted


def _write_paused_payload(job_id: str, payload: Dict) -> None:
    try:
        p = _external_paused_payload_path(job_id)
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "w") as f:
            json.dump(payload, f, indent=2)
        os.replace(tmp, p)
    except Exception as e:
        print(f"⚠️ Failed writing paused payload for {job_id}: {e}")


def _read_paused_payload(job_id: str) -> Optional[Dict]:
    p = _external_paused_payload_path(job_id)
    if not os.path.exists(p):
        return None

    for attempt in range(3):
        try:
            with open(p, "r") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            if attempt < 2:
                time.sleep(0.05)
                continue
            return None
        except Exception:
            return None
    return None


def _clear_paused_payload(job_id: str) -> None:
    try:
        os.remove(_external_paused_payload_path(job_id))
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"⚠️ Failed clearing paused payload for {job_id}: {e}")


def _snapshot_job_data_from_memory(job: Dict) -> Optional[Dict]:
    cmd = list(job.get("cmd") or [])
    output_dir = job.get("output_dir")
    if not cmd or not output_dir:
        return None

    env = job.get("env")
    if not isinstance(env, dict):
        env = os.environ.copy()

    return {
        "cmd": cmd,
        "env": env,
        "output_dir": output_dir,
        "provider": job.get("provider", "gemini"),
        "created_at": job.get("created_at") or _now(),
        "cache_key": job.get("cache_key"),
        "source_url": job.get("source_url"),
        "source_input_path": job.get("source_input_path"),
    }


def _read_external_queue_job_data(job_id: str) -> Optional[Dict]:
    for queue_path in (
        os.path.join(EXTERNAL_PENDING_DIR, f"{job_id}.json"),
        os.path.join(EXTERNAL_QUEUE_DIR, "processing", f"{job_id}.json"),
    ):
        if not os.path.exists(queue_path):
            continue
        try:
            with open(queue_path, "r") as f:
                payload = json.load(f)
            job_data = payload.get("job_data")
            if isinstance(job_data, dict):
                return job_data
        except Exception:
            continue
    return None


def _collect_resume_job_data(job_id: str) -> Optional[Dict]:
    paused = _read_paused_payload(job_id)
    if paused and isinstance(paused.get("job_data"), dict):
        return paused["job_data"]

    queue_job_data = _read_external_queue_job_data(job_id)
    if queue_job_data:
        return queue_job_data

    if job_id in jobs:
        return _snapshot_job_data_from_memory(jobs[job_id])

    return None


def _reconstruct_resume_job_data(job_id: str, *, mem: Dict, ext: Dict) -> Optional[Dict]:
    mem = mem or {}
    ext = ext or {}

    logs = list(mem.get("logs") or ext.get("logs") or [])
    source_url = mem.get("source_url") or ext.get("source_url") or _infer_source_url_from_logs(logs)
    source_input_path = mem.get("source_input_path") or ext.get("source_input_path")
    output_dir = mem.get("output_dir") or ext.get("output_dir") or os.path.join(OUTPUT_DIR, job_id)
    provider = str(mem.get("provider") or ext.get("provider") or "gemini")

    cmd = list(mem.get("cmd") or ext.get("cmd") or [])
    if not cmd:
        cmd = ["python", "-u", "main.py"]
        if source_input_path:
            cmd.extend(["-i", source_input_path])
        elif source_url:
            cmd.extend(["-u", source_url, "--keep-original"])
        else:
            return None
        cmd.extend(["-o", output_dir])

    if not output_dir:
        return None

    env = mem.get("env")
    if not isinstance(env, dict):
        env = os.environ.copy()

    return {
        "cmd": cmd,
        "env": env,
        "output_dir": output_dir,
        "provider": provider,
        "created_at": mem.get("created_at") or ext.get("created_at") or _now(),
        "cache_key": mem.get("cache_key") or ext.get("cache_key"),
        "source_url": source_url,
        "source_input_path": source_input_path,
    }


def _request_external_cancel(job_id: str) -> None:
    with open(_external_cancel_path(job_id), "w") as f:
        f.write(str(_now()))


def _clear_external_cancel(job_id: str) -> None:
    try:
        os.remove(_external_cancel_path(job_id))
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"⚠️ Failed clearing cancel marker for {job_id}: {e}")


def _is_external_cancel_requested(job_id: str) -> bool:
    return os.path.exists(_external_cancel_path(job_id)) or _is_external_deleted(job_id)


def _write_external_status(job_id: str, payload: Dict) -> None:
    if _is_external_deleted(job_id):
        return

    paused_payload = _read_paused_payload(job_id)
    if paused_payload:
        status = str(payload.get("status") or "").lower()
        if status in ("queued", "processing", "cancelled"):
            return

    try:
        status_path = _external_status_path(job_id)
        tmp_path = f"{status_path}.{os.getpid()}.tmp"
        with open(tmp_path, "w") as f:
            json.dump(payload, f, indent=2)
        os.replace(tmp_path, status_path)
    except Exception as e:
        print(f"⚠️ Failed writing external status for {job_id}: {e}")


def _read_external_status(job_id: str) -> Optional[Dict]:
    p = _external_status_path(job_id)
    if not os.path.exists(p):
        return None

    for attempt in range(3):
        try:
            with open(p, "r") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            if attempt < 2:
                time.sleep(0.05)
                continue
            return None
        except Exception:
            return None

    return None


def _external_status_mtime(job_id: str) -> float:
    try:
        return os.path.getmtime(_external_status_path(job_id))
    except Exception:
        return _now()


def _infer_source_url_from_logs(logs: List[str]) -> Optional[str]:
    for line in logs:
        text = str(line or "")
        match = re.search(r"Extracting URL:\s*(https?://\S+)", text)
        if match:
            return match.group(1).strip()

        match = re.search(r"Downloading video from YouTube:\s*(https?://\S+)", text)
        if match:
            return match.group(1).strip()

        match = re.search(r"\[youtube\]\s+([A-Za-z0-9_-]{11}):\s+Downloading", text)
        if match:
            return f"https://youtu.be/{match.group(1)}"

    return None


def _active_status_fields(payload: Dict) -> Dict:
    raw_logs = payload.get("logs")
    logs: List[str] = [str(item) for item in raw_logs] if isinstance(raw_logs, list) else []
    source_url = payload.get("source_url") or _infer_source_url_from_logs(logs)
    return {
        "logs": logs,
        "eta_seconds": payload.get("eta_seconds"),
        "retry_count": payload.get("retry_count", 0),
        "max_retries": payload.get("max_retries", MAX_JOB_RETRIES),
        "queue_position": payload.get("queue_position"),
        "rendered_clips": payload.get("rendered_clips", 0),
        "total_clips": payload.get("total_clips"),
        "budget": payload.get("budget") or _budget_snapshot(),
        "failed_stage": payload.get("failed_stage"),
        "last_retry_from_stage": payload.get("last_retry_from_stage"),
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "last_log": logs[-1] if logs else None,
        "source_url": source_url,
        "source_input_path": payload.get("source_input_path"),
    }

def _restore_job_to_memory(draft: Dict) -> None:
    """Rehydrate in-memory job state from a disk draft so existing edit APIs can keep working."""
    job_id = draft["job_id"]
    now = time.time()
    jobs[job_id] = {
        "status": "completed",
        "logs": ["Draft restored from disk."],
        "result": {
            "clips": draft["clips"],
            "cost_analysis": draft.get("cost_analysis"),
        },
        "output_dir": draft["output_dir"],
        "created_at": draft.get("created_at", now),
        "completed_at": draft.get("updated_at", now),
        "last_activity_at": now,
        "restored_from_disk": True,
    }

async def cleanup_jobs():
    """Background task to remove old jobs and files."""
    import time
    print("🧹 Cleanup task started.")
    while True:
        try:
            await asyncio.sleep(300) # Check every 5 minutes
            now = time.time()

            def is_expired(entry: Dict) -> bool:
                # Keep completed/failed jobs for JOB_SESSION_RETENTION_SECONDS since their last activity.
                last_activity = (
                    entry.get("last_activity_at")
                    or entry.get("completed_at")
                    or entry.get("failed_at")
                    or entry.get("created_at")
                    or now
                )
                return now - last_activity > JOB_SESSION_RETENTION_SECONDS

            # Optional auto purge for output clips (disabled by default).
            if AUTO_PURGE_OUTPUT:
                for folder_name in os.listdir(OUTPUT_DIR):
                    folder_path = os.path.join(OUTPUT_DIR, folder_name)
                    if os.path.isdir(folder_path):
                        try:
                            if now - os.path.getmtime(folder_path) > JOB_SESSION_RETENTION_SECONDS:
                                print(f"🧹 Auto-purging output folder: {folder_name}")
                                shutil.rmtree(folder_path, ignore_errors=True)
                        except Exception:
                            pass

            # Cleanup clip job state from memory (keep files unless AUTO_PURGE_OUTPUT=true)
            expired_jobs = [
                jid for jid, jdata in list(jobs.items())
                if jdata.get("status") in ("completed", "failed")
                and is_expired(jdata)
            ]
            for jid in expired_jobs:
                del jobs[jid]

            # Cleanup SaaSShorts job state from memory
            try:
                saas_expired = [
                    jid for jid, jdata in list(saas_jobs.items())
                    if jdata.get("status") in ("completed", "failed")
                    and is_expired(jdata)
                ]
                for jid in saas_expired:
                    del saas_jobs[jid]
            except NameError:
                pass

            # Cleanup thumbnail sessions from memory
            expired_sessions = [
                sid for sid, sdata in list(thumbnail_sessions.items())
                if now - sdata.get("created_at", now) > JOB_SESSION_RETENTION_SECONDS
            ]
            for sid in expired_sessions:
                del thumbnail_sessions[sid]

            # Cleanup thumbnail publish status entries from memory
            expired_publish = [
                pid for pid, pdata in list(publish_jobs.items())
                if now - pdata.get("created_at", now) > JOB_SESSION_RETENTION_SECONDS
            ]
            for pid in expired_publish:
                del publish_jobs[pid]

            # Cleanup temporary uploads
            for filename in os.listdir(UPLOAD_DIR):
                file_path = os.path.join(UPLOAD_DIR, filename)
                try:
                    if now - os.path.getmtime(file_path) > UPLOAD_RETENTION_SECONDS:
                        os.remove(file_path)
                except Exception:
                    pass

        except Exception as e:
            print(f"⚠️ Cleanup error: {e}")

async def process_queue():
    """Background worker to process jobs from the queue with concurrency limit."""
    print(f"🚀 Job Queue Worker started with {MAX_CONCURRENT_JOBS} concurrent slots.")
    while True:
        try:
            # Wait for a job
            job_id = await job_queue.get()
            
            # Acquire semaphore slot (waits if max jobs are running)
            await concurrency_semaphore.acquire()
            print(f"🔄 Acquired slot for job: {job_id}")
            _set_stage(job_id, "starting", max(jobs.get(job_id, {}).get("progress_pct", 0.0), 1.0))

            # Process in background task to not block the loop (allowing other slots to fill)
            asyncio.create_task(run_job_wrapper(job_id))
            
        except Exception as e:
            print(f"❌ Queue dispatch error: {e}")
            await asyncio.sleep(1)

async def run_job_wrapper(job_id):
    """Wrapper to run job and release semaphore"""
    try:
        job = jobs.get(job_id)
        if job:
            await run_job(job_id, job)
    except Exception as e:
         print(f"❌ Job wrapper error {job_id}: {e}")
    finally:
        # Always release semaphore and mark queue task done
        concurrency_semaphore.release()
        job_queue.task_done()
        print(f"✅ Released slot for job: {job_id}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start worker and cleanup
    worker_task = None
    if RUN_INTERNAL_WORKER:
        worker_task = asyncio.create_task(process_queue())
    else:
        print("🧵 Internal queue worker disabled (external worker mode).")
    cleanup_task = asyncio.create_task(cleanup_jobs())
    yield
    # Cleanup (optional: cancel worker)

app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if ENABLE_API_DOCS else None,
    redoc_url="/redoc" if ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS if ALLOWED_ORIGINS else ["http://localhost:5175"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:16]
    request.state.request_id = request_id
    started = time.time()
    status_code = 500
    response = await call_next(request)
    status_code = response.status_code
    response.headers["X-Request-Id"] = request_id
    duration_ms = round((time.time() - started) * 1000, 2)
    print(f"[REQ] request_id={request_id} method={request.method} path={request.url.path} status_code={status_code} duration_ms={duration_ms}")
    return response

# Mount static files for serving videos
app.mount("/videos", StaticFiles(directory=OUTPUT_DIR), name="videos")

# Mount static files for serving thumbnails
THUMBNAILS_DIR = os.path.join(OUTPUT_DIR, "thumbnails")
os.makedirs(THUMBNAILS_DIR, exist_ok=True)
app.mount("/thumbnails", StaticFiles(directory=THUMBNAILS_DIR), name="thumbnails")

class ProcessRequest(BaseModel):
    url: str


class RetryStageRequest(BaseModel):
    stage: Optional[str] = None  # download | transcribe | analyze | render


class ResumeJobRequest(BaseModel):
    stage: Optional[str] = None  # optional override stage for resume
    provider: Optional[str] = None
    gemini_key: Optional[str] = None
    openai_key: Optional[str] = None
    qwen_key: Optional[str] = None


RESUMABLE_STAGES = {"download", "transcribe", "analyze", "render"}


def _resolve_resume_stage(value: Optional[str], fallback: str = "download") -> str:
    candidate = str(value or "").strip().lower()
    if candidate in RESUMABLE_STAGES:
        return candidate
    return fallback if fallback in RESUMABLE_STAGES else "download"


def _infer_resume_stage_from_logs(logs: List[str], fallback: str = "download") -> str:
    """Infer safest resume stage from recent logs to avoid unnecessary full restart."""
    tail = [str(x or "").lower() for x in (logs or [])[-200:]]
    if not tail:
        return _resolve_resume_stage(fallback, fallback="download")

    joined = "\n".join(tail)
    if "render" in joined or "clip_" in joined or "ffmpeg" in joined:
        return "render"
    if "analy" in joined or "gemini" in joined or "qwen" in joined or "openai" in joined:
        return "analyze"
    if "transcrib" in joined or "whisper" in joined:
        return "transcribe"
    if "download completed" in joined or "[download] 100" in joined:
        return "transcribe"
    return _resolve_resume_stage(fallback, fallback="download")


def _build_paused_status_payload(
    job_id: str,
    *,
    provider: str,
    logs: List[str],
    progress_pct: float,
    resume_from_stage: str,
    rendered_clips: int = 0,
    total_clips: Optional[int] = None,
    source_url: Optional[str] = None,
    source_input_path: Optional[str] = None,
) -> Dict:
    return {
        "status": "paused",
        "stage": "paused",
        "progress_pct": max(0.0, min(100.0, float(progress_pct or 0.0))),
        "eta_seconds": None,
        "retry_count": 0,
        "max_retries": MAX_JOB_RETRIES,
        "queue_position": None,
        "rendered_clips": int(rendered_clips or 0),
        "total_clips": total_clips,
        "provider": provider or "gemini",
        "logs": logs,
        "result": None,
        "cache_hit": False,
        "budget": _budget_snapshot(),
        "failed_stage": resume_from_stage,
        "last_retry_from_stage": None,
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "source_url": source_url,
        "source_input_path": source_input_path,
        "updated_at": _now(),
    }


def enqueue_output(out, job_id):
    """Reads output from a subprocess and appends it to jobs logs."""
    try:
        for line in iter(out.readline, b''):
            decoded_line = line.decode('utf-8').strip()
            if decoded_line:
                print(f"📝 [Job Output] {decoded_line}")
                if job_id in jobs:
                    jobs[job_id]['logs'].append(decoded_line)
                    _update_observability_from_log(job_id, decoded_line)
    except Exception as e:
        print(f"Error reading output for job {job_id}: {e}")
    finally:
        out.close()


def _mark_job_cancelled(job_id: str) -> None:
    if job_id not in jobs:
        return
    paused_payload = _read_paused_payload(job_id)
    if paused_payload:
        resume_from_stage = _resolve_resume_stage(
            paused_payload.get("resume_from_stage"),
            fallback=str(jobs[job_id].get("stage") or "download").lower(),
        )
        jobs[job_id]['status'] = 'paused'
        jobs[job_id]['paused_at'] = _now()
        jobs[job_id]['last_activity_at'] = jobs[job_id]['paused_at']
        jobs[job_id]['eta_seconds'] = None
        jobs[job_id]['stage'] = 'paused'
        jobs[job_id]['failed_stage'] = resume_from_stage
        jobs[job_id]['logs'].append(f"Job paused by user at stage: {resume_from_stage}.")
        return

    jobs[job_id]['status'] = 'cancelled'
    jobs[job_id]['cancelled_at'] = _now()
    jobs[job_id]['last_activity_at'] = jobs[job_id]['cancelled_at']
    jobs[job_id]['eta_seconds'] = None
    _set_stage(job_id, "cancelled", jobs[job_id].get("progress_pct", 0.0))
    jobs[job_id]['logs'].append("Job cancelled by user.")


def _terminate_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)

async def run_job(job_id, job_data):
    """Executes the subprocess for a specific job."""
    
    cmd = job_data['cmd']
    env = job_data['env']
    output_dir = job_data['output_dir']
    
    jobs[job_id]['status'] = 'processing'
    jobs[job_id]['started_at'] = _now()
    jobs[job_id]['last_activity_at'] = jobs[job_id]['started_at']
    jobs[job_id]['retry_count'] = 0
    jobs[job_id]['max_retries'] = MAX_JOB_RETRIES
    _set_stage(job_id, "starting", 2)
    jobs[job_id]['logs'].append("Job started by worker.")
    print(f"🎬 [run_job] Executing command for {job_id}: {' '.join(cmd)}")

    try:
        attempt = 0
        returncode = 1
        jobs[job_id]['failed_stage'] = None
        while attempt <= MAX_JOB_RETRIES:
            if _is_external_cancel_requested(job_id):
                _mark_job_cancelled(job_id)
                return

            if attempt > 0:
                jobs[job_id]['retry_count'] = attempt
                jobs[job_id]['logs'].append(f"Retry attempt {attempt}/{MAX_JOB_RETRIES}")
                _set_stage(job_id, "retrying", max(jobs[job_id].get("progress_pct", 0.0), 3.0))

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, # Merge stderr to stdout
                env=env,
                cwd=os.getcwd()
            )

            # We need to capture logs in a thread because Popen isn't async
            t_log = threading.Thread(target=enqueue_output, args=(process.stdout, job_id))
            t_log.daemon = True
            t_log.start()

            # Async wait for process with incremental updates
            while process.poll() is None:
                if _is_external_cancel_requested(job_id):
                    _terminate_process(process)
                    t_log.join(timeout=2)
                    _mark_job_cancelled(job_id)
                    return

                await asyncio.sleep(2)

                # Check for partial results every 2 seconds
                try:
                    json_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
                    if json_files:
                        target_json = json_files[0]
                        if os.path.getsize(target_json) > 0:
                            with open(target_json, 'r') as f:
                                data = json.load(f)

                            base_name = os.path.basename(target_json).replace('_metadata.json', '')
                            clips = data.get('shorts', [])
                            cost_analysis = data.get('cost_analysis')

                            ready_clips = []
                            for i, clip in enumerate(clips):
                                clip_filename = f"{base_name}_clip_{i+1}.mp4"
                                clip_path = os.path.join(output_dir, clip_filename)
                                if os.path.exists(clip_path) and os.path.getsize(clip_path) > 0:
                                    clip['video_url'] = f"/videos/{job_id}/{clip_filename}"
                                    ready_clips.append(clip)

                            if ready_clips:
                                jobs[job_id]['result'] = {'clips': ready_clips, 'cost_analysis': cost_analysis}
                                jobs[job_id]['last_activity_at'] = _now()
                                _set_stage(job_id, "render", max(jobs[job_id].get("progress_pct", 0.0), 75.0))
                except Exception:
                    pass

            returncode = process.returncode
            if returncode == 0:
                break
            attempt += 1

        if returncode == 0:
            jobs[job_id]['status'] = 'completed'
            jobs[job_id]['completed_at'] = _now()
            jobs[job_id]['last_activity_at'] = jobs[job_id]['completed_at']
            jobs[job_id]['eta_seconds'] = 0
            _set_stage(job_id, "completed", 100)
            jobs[job_id]['logs'].append("Process finished successfully.")
            
            # Start S3 upload in background (silent, non-blocking)
            loop = asyncio.get_event_loop()
            loop.run_in_executor(None, upload_job_artifacts, output_dir, job_id)
            
            # Find result JSON
            json_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
            if not json_files:
                # Backward-compat rescue if outputs were written to OUTPUT_DIR root
                if _relocate_root_job_artifacts(job_id, output_dir):
                    json_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
            if json_files:
                target_json = json_files[0] 
                with open(target_json, 'r') as f:
                    data = json.load(f)
                
                # Enhance result with video URLs
                base_name = os.path.basename(target_json).replace('_metadata.json', '')
                clips = data.get('shorts', [])
                cost_analysis = data.get('cost_analysis')

                for i, clip in enumerate(clips):
                     clip_filename = f"{base_name}_clip_{i+1}.mp4"
                     clip['video_url'] = f"/videos/{job_id}/{clip_filename}"
                
                jobs[job_id]['result'] = {'clips': clips, 'cost_analysis': cost_analysis}
                jobs[job_id]['last_activity_at'] = time.time()
                if isinstance(cost_analysis, dict):
                    provider_for_cost = str(cost_analysis.get("provider") or jobs[job_id].get("provider") or "").lower()
                    total_cost = float(cost_analysis.get("total_cost", 0.0) or 0.0)
                    if total_cost > 0:
                        budget = _record_spend(provider_for_cost, total_cost, job_id=job_id, note="clip_analysis")
                        jobs[job_id]["budget"] = budget

                # Register successful run in cache index for reuse.
                cache_key = jobs[job_id].get("cache_key")
                if cache_key:
                    cache_index = _load_cache_index()
                    cache_index[cache_key] = {
                        "job_id": job_id,
                        "updated_at": _now(),
                    }
                    _save_cache_index(cache_index)
            else:
                 jobs[job_id]['status'] = 'failed'
                 jobs[job_id]['failed_at'] = _now()
                 jobs[job_id]['last_activity_at'] = jobs[job_id]['failed_at']
                 _set_stage(job_id, "failed", jobs[job_id].get("progress_pct", 0.0))
                 jobs[job_id]['logs'].append("No metadata file generated.")
                 _cleanup_orphan_temp_clips(output_dir, job_id=job_id)
        else:
            jobs[job_id]['status'] = 'failed'
            jobs[job_id]['failed_at'] = _now()
            jobs[job_id]['last_activity_at'] = jobs[job_id]['failed_at']
            jobs[job_id]['failed_stage'] = jobs[job_id].get("stage", "unknown")
            _set_stage(job_id, "failed", jobs[job_id].get("progress_pct", 0.0))
            jobs[job_id]['logs'].append(f"Process failed with exit code {returncode}")
            _cleanup_orphan_temp_clips(output_dir, job_id=job_id)
            
    except Exception as e:
        jobs[job_id]['status'] = 'failed'
        jobs[job_id]['failed_at'] = _now()
        jobs[job_id]['last_activity_at'] = jobs[job_id]['failed_at']
        jobs[job_id]['failed_stage'] = jobs[job_id].get("stage", "unknown")
        _set_stage(job_id, "failed", jobs[job_id].get("progress_pct", 0.0))
        jobs[job_id]['logs'].append(f"Execution error: {str(e)}")
        _cleanup_orphan_temp_clips(output_dir, job_id=job_id)

@app.get("/api/config")
async def get_config():
    return {
        "youtubeUrlEnabled": not DISABLE_YOUTUBE_URL,
        "maxFileSizeMb": MAX_FILE_SIZE_MB,
        "serverKeys": {
            "gemini": bool(os.environ.get("GEMINI_API_KEY")),
            "openai": bool(os.environ.get("OPENAI_API_KEY")),
            "qwen": bool(os.environ.get("QWEN_API_KEY")),
            "elevenlabs": bool(os.environ.get("ELEVENLABS_API_KEY")),
            "fal": bool(os.environ.get("FAL_KEY")),
            "uploadpost": bool(os.environ.get("UPLOAD_POST_API_KEY")),
        },
    }


@app.get("/api/storage/usage")
async def get_storage_usage():
    """
    Lightweight storage summary for Settings UI.
    """
    total_bytes = 0
    total_files = 0
    total_dirs = 0
    try:
        for root, dirs, files in os.walk(OUTPUT_DIR):
            total_dirs += len(dirs)
            for name in files:
                path = os.path.join(root, name)
                try:
                    total_bytes += os.path.getsize(path)
                    total_files += 1
                except Exception:
                    continue
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate storage usage: {e}")

    deleted_markers = len(glob.glob(os.path.join(EXTERNAL_DELETED_DIR, "*.deleted")))
    return {
        "output_dir": OUTPUT_DIR,
        "total_bytes": total_bytes,
        "total_files": total_files,
        "total_dirs": total_dirs,
        "deleted_markers": deleted_markers,
        "updated_at": _now(),
    }


@app.get("/api/budget/status")
async def get_budget_status():
    """Return daily spend/limit snapshot with alerts."""
    return _budget_snapshot()

@app.post("/api/process")
async def process_endpoint(
    request: Request,
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    acknowledged: Optional[str] = Form(None),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
    x_openai_key: Optional[str] = Header(None, alias="X-OpenAI-Key"),
    x_qwen_key: Optional[str] = Header(None, alias="X-Qwen-Key"),
):
    ai_provider = (x_ai_provider or "openai").strip().lower()
    if ai_provider not in ("gemini", "openai", "qwen"):
        raise HTTPException(status_code=400, detail="Unsupported AI provider. Use 'gemini', 'openai', or 'qwen'.")

    if ai_provider == "gemini":
        provider_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    elif ai_provider == "qwen":
        provider_key = x_qwen_key or os.environ.get("QWEN_API_KEY")
    else:
        provider_key = x_openai_key or os.environ.get("OPENAI_API_KEY")

    ack_flag = str(acknowledged).lower() in ("1", "true", "yes")

    # Handle JSON body manually for URL payload
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        url = body.get("url")
        ack_flag = bool(body.get("acknowledged"))
        body_provider = str(body.get("provider", "")).strip().lower()
        if body_provider:
            ai_provider = body_provider
            if ai_provider not in ("gemini", "openai", "qwen"):
                raise HTTPException(status_code=400, detail="Unsupported AI provider. Use 'gemini', 'openai', or 'qwen'.")
        if ai_provider == "gemini":
            provider_key = body.get("gemini_key") or provider_key
        elif ai_provider == "qwen":
            provider_key = body.get("qwen_key") or provider_key
        else:
            provider_key = body.get("openai_key") or provider_key

    if not provider_key:
        if ai_provider == "gemini":
            raise HTTPException(status_code=400, detail="Missing Gemini API Key (X-Gemini-Key)")
        if ai_provider == "qwen":
            raise HTTPException(status_code=400, detail="Missing Qwen API Key (X-Qwen-Key)")
        raise HTTPException(status_code=400, detail="Missing OpenAI API Key (X-OpenAI-Key)")

    budget_ok, budget_msg = _can_run_with_budget(ai_provider)
    if not budget_ok:
        raise HTTPException(status_code=402, detail=budget_msg)

    if not url and not file:
        raise HTTPException(status_code=400, detail="Must provide URL or File")

    if not ack_flag:
        raise HTTPException(status_code=400, detail="You must confirm you own the content or have rights to process it.")

    if url and DISABLE_YOUTUBE_URL:
        raise HTTPException(status_code=403, detail="YouTube URL ingest is disabled on this deployment. Please upload a file you own.")

    # Capture attestation context for legal record (IP + timestamp + UA)
    client_ip = request.client.host if request.client else "unknown"
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        client_ip = fwd.split(",")[0].strip()
    user_agent = request.headers.get("user-agent", "")
    attestation = {
        "acknowledged": True,
        "ip": client_ip,
        "user_agent": user_agent,
        "timestamp": time.time(),
        "source": "url" if url else "file",
    }

    job_id = str(uuid.uuid4())
    job_output_dir = os.path.join(OUTPUT_DIR, job_id)
    os.makedirs(job_output_dir, exist_ok=True)

    # Prepare Command
    cmd = ["python", "-u", "main.py"] # -u for unbuffered
    env = os.environ.copy()
    env["AI_PROVIDER"] = "openai" if ai_provider == "qwen" else ai_provider
    if ai_provider == "gemini":
        env["GEMINI_API_KEY"] = provider_key # Override with key from request
    else:
        env["OPENAI_API_KEY"] = provider_key # Override with key from request

    source_fingerprint = None
    source_url = None
    source_input_path = None
    if url:
        source_fingerprint = f"url:{url.strip()}"
        source_url = url.strip()
        # URL ingest (typically longer videos) can use a dedicated whisper profile.
        # Default to "auto" so long videos downgrade to fast while shorter ones can stay balanced.
        env["WHISPER_SPEED_PROFILE"] = os.environ.get("YOUTUBE_WHISPER_SPEED_PROFILE", "balanced").strip() or "balanced"
        # Let clip render profile adapt per source duration (main.py auto picker).
        if not (env.get("SHORTS_PROFILE") or "").strip():
            env["SHORTS_PROFILE"] = os.environ.get("YOUTUBE_SHORTS_PROFILE", "auto").strip() or "auto"
        cmd.extend(["-u", url])
        # Keep original download so retry-from-stage can skip re-download safely.
        cmd.append("--keep-original")
    else:
        # Save uploaded file with size limit check
        if file is None:
            raise HTTPException(status_code=400, detail="Must provide URL or File")
        safe_filename = file.filename or "upload.bin"
        input_path = os.path.join(UPLOAD_DIR, f"{job_id}_{safe_filename}")

        # Read file in chunks to check size
        size = 0
        limit_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
        hasher = hashlib.sha256()

        with open(input_path, "wb") as buffer:
            while content := await file.read(1024 * 1024): # Read 1MB chunks
                size += len(content)
                if size > limit_bytes:
                    os.remove(input_path)
                    shutil.rmtree(job_output_dir)
                    raise HTTPException(status_code=413, detail=f"File too large. Max size {MAX_FILE_SIZE_MB}MB")
                hasher.update(content)
                buffer.write(content)

        # Validate that the uploaded file contains a decodable video stream.
        # Only reject if ffprobe runs successfully AND confirms it's NOT a video.
        # If ffprobe is unavailable or times out, skip validation and let the pipeline handle it.
        try:
            result = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-select_streams", "v:0",
                    "-show_entries", "stream=codec_type",
                    "-of", "csv=p=0",
                    input_path,
                ],
                capture_output=True,
                timeout=15,
            )
            probe_out = result.stdout.decode().strip()
            if result.returncode != 0:
                raise subprocess.CalledProcessError(result.returncode, "ffprobe")
            first_stream_type = probe_out.splitlines()[0].strip().rstrip(",") if probe_out else ""
            if first_stream_type and first_stream_type != "video":
                os.remove(input_path)
                shutil.rmtree(job_output_dir, ignore_errors=True)
                raise HTTPException(
                    status_code=400,
                    detail="File yang diunggah bukan video yang valid atau tidak dapat dibaca. Pastikan format video didukung (MP4, MOV, dll.).",
                )
        except HTTPException:
            raise
        except Exception:
            # ffprobe not available or failed — skip validation, let the pipeline handle it.
            pass

        source_fingerprint = f"file:{hasher.hexdigest()}"
        source_input_path = input_path
        cmd.extend(["-i", input_path])

    cmd.extend(["-o", job_output_dir])

    print(f"[attestation] job={job_id} ip={attestation['ip']} source={attestation['source']} ack=true")

    cache_key = _build_clip_cache_key(source_fingerprint or f"job:{job_id}", ai_provider=ai_provider)
    if CACHE_REUSE_ENABLED:
        cache_index = _load_cache_index()
        cache_entry = cache_index.get(cache_key)
        if cache_entry:
            cached_job_id = cache_entry.get("job_id")
            if cached_job_id and cached_job_id != job_id:
                cloned_draft = _clone_cached_job_output(cached_job_id, job_id)
                if cloned_draft:
                    jobs[job_id] = {
                        'status': 'completed',
                        'logs': [
                            f"Job {job_id} served from cache.",
                            f"Cache hit from previous job {cached_job_id}. Skipped transcribe/analyze/render."
                        ],
                        'result': {
                            'clips': cloned_draft["clips"],
                            'cost_analysis': cloned_draft.get("cost_analysis"),
                        },
                        'provider': ai_provider,
                        'output_dir': cloned_draft["output_dir"],
                        'created_at': _now(),
                        'completed_at': _now(),
                        'last_activity_at': _now(),
                        'cache_key': cache_key,
                        'cache_hit': True,
                        'stage': 'completed',
                        'progress_pct': 100.0,
                        'eta_seconds': 0,
                        'retry_count': 0,
                        'max_retries': MAX_JOB_RETRIES,
                        'rendered_clips': len(cloned_draft["clips"]),
                        'total_clips': len(cloned_draft["clips"]),
                    }
                    return {"job_id": job_id, "status": "completed", "provider": ai_provider, "cache_hit": True}

    # Enqueue Job
    jobs[job_id] = {
        'status': 'queued',
        'logs': [f"Job {job_id} queued."],
        'cmd': cmd,
        'env': env,
        'output_dir': job_output_dir,
        'provider': ai_provider,
        'attestation': attestation,
        'created_at': _now(),
        'stage': 'queued',
        'progress_pct': 0.0,
        'eta_seconds': None,
        'retry_count': 0,
        'max_retries': MAX_JOB_RETRIES,
        'rendered_clips': 0,
        'total_clips': None,
        'cache_key': cache_key,
        'cache_hit': False,
        'source_url': source_url,
        'source_input_path': source_input_path,
        'failed_stage': None,
        'last_retry_from_stage': None,
    }

    if EXTERNAL_WORKER_ENABLED:
        payload = {
            "job_id": job_id,
            "job_data": {
                "cmd": cmd,
                "env": env,
                "output_dir": job_output_dir,
                "provider": ai_provider,
                "created_at": _now(),
                "cache_key": cache_key,
                "source_url": source_url,
                "source_input_path": source_input_path,
            },
        }
        pending_file = os.path.join(EXTERNAL_PENDING_DIR, f"{job_id}.json")
        with open(pending_file, "w") as f:
            json.dump(payload, f, indent=2)
        _write_external_status(job_id, {
            "status": "queued",
            "stage": "queued",
            "progress_pct": 0.0,
            "eta_seconds": None,
            "retry_count": 0,
            "max_retries": MAX_JOB_RETRIES,
            "queue_position": None,
            "rendered_clips": 0,
            "total_clips": None,
            "provider": ai_provider,
            "logs": [f"Job {job_id} queued (external worker)."],
            "result": None,
            "cache_hit": False,
            "budget": _budget_snapshot(),
            "source_url": source_url,
            "source_input_path": source_input_path,
        })
        return {"job_id": job_id, "status": "queued", "provider": ai_provider}

    await job_queue.put(job_id)

    return {"job_id": job_id, "status": "queued", "provider": ai_provider}

@app.get("/api/status/{job_id}")
async def get_status(job_id: str):
    if _is_external_deleted(job_id):
        raise HTTPException(status_code=404, detail="Job not found")

    if EXTERNAL_WORKER_ENABLED:
        ext = _read_external_status(job_id)
        if ext:
            if str(ext.get("status") or "").lower() == "cancelled":
                raise HTTPException(status_code=404, detail="Job not found")
            return {**ext, **_active_status_fields(ext)}

        paused = _read_paused_payload(job_id)
        if paused:
            resume_from_stage = _resolve_resume_stage(paused.get("resume_from_stage"), fallback="download")
            logs = list(paused.get("logs") or [f"Job {job_id} paused by user."])
            synth = _build_paused_status_payload(
                job_id,
                provider=str(paused.get("provider") or "gemini"),
                logs=logs,
                progress_pct=float(paused.get("progress_pct") or 0.0),
                resume_from_stage=resume_from_stage,
                rendered_clips=int(paused.get("rendered_clips") or 0),
                total_clips=paused.get("total_clips"),
                source_url=paused.get("source_url"),
                source_input_path=paused.get("source_input_path"),
            )
            return {**synth, **_active_status_fields(synth)}

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    _apply_transcribe_progress_fallback(job_id, job)
    if str(job.get("status") or "").lower() == "cancelled":
        raise HTTPException(status_code=404, detail="Job not found")
    queue_position = None
    if job.get("status") == "queued":
        queued_ids = [jid for jid, jdata in jobs.items() if jdata.get("status") == "queued"]
        if job_id in queued_ids:
            queue_position = queued_ids.index(job_id) + 1

    return {
        "status": job['status'],
        "logs": job['logs'],
        "result": job.get('result'),
        "provider": job.get('provider', 'gemini'),
        "stage": job.get("stage", "unknown"),
        "progress_pct": job.get("progress_pct", 0.0),
        "eta_seconds": job.get("eta_seconds"),
        "retry_count": job.get("retry_count", 0),
        "max_retries": job.get("max_retries", MAX_JOB_RETRIES),
        "queue_position": queue_position,
        "rendered_clips": job.get("rendered_clips", 0),
        "total_clips": job.get("total_clips"),
        "cache_hit": job.get("cache_hit", False),
        "budget": job.get("budget") or _budget_snapshot(),
        "failed_stage": job.get("failed_stage"),
        "last_retry_from_stage": job.get("last_retry_from_stage"),
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "source_url": job.get("source_url"),
        "source_input_path": job.get("source_input_path"),
    }


@app.post("/api/process/{job_id}/rerank")
async def rerank_candidates(job_id: str, body: Dict[str, Any]):
    if isinstance(body, RerankRequest):
        req = body
    else:
        req = RerankRequest(**(body or {}))
    safe_job_id, _output_dir, metadata_path, data, clips, mem_job = _load_batch_context(job_id)
    duration = 0.0
    for clip in clips:
        try:
            duration = max(duration, float(clip.get("end") or 0.0))
        except Exception:
            continue

    reranked = _sort_and_rerank_clips(
        clips=clips,
        duration_sec=duration,
        override_mode=req.clip_mode,
        override_min_score=req.min_score,
    )

    data["shorts"] = reranked["surfaced"]
    data["fallback_shorts"] = reranked["fallback"]
    data["rerank_meta"] = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        **reranked["config"],
    }

    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)

    if mem_job and isinstance(mem_job.get("result"), dict):
        mem_job["result"]["clips"] = reranked["surfaced"]
        mem_job["result"]["fallback_clips"] = reranked["fallback"]
        mem_job["last_activity_at"] = time.time()

    return {
        "job_id": safe_job_id,
        "ok": True,
        "action": "rerank",
        "clip_mode": reranked["config"]["clip_mode"],
        "result": {
            "clips": reranked["surfaced"],
            "fallback_clips": reranked["fallback"],
        },
    }


@app.post("/api/job/{job_id}/stop")
async def stop_job(job_id: str):
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    if _is_external_deleted(safe_job_id):
        raise HTTPException(status_code=404, detail="Job not found")

    ext = _read_external_status(safe_job_id) or {}
    mem = jobs.get(safe_job_id, {})
    pending_path = os.path.join(EXTERNAL_PENDING_DIR, f"{safe_job_id}.json")
    processing_path = os.path.join(EXTERNAL_QUEUE_DIR, "processing", f"{safe_job_id}.json")
    paused_payload_existing = _read_paused_payload(safe_job_id)
    output_dir_existing = os.path.isdir(os.path.join(OUTPUT_DIR, safe_job_id))
    known_job = (
        bool(mem)
        or bool(ext)
        or paused_payload_existing is not None
        or os.path.exists(pending_path)
        or os.path.exists(processing_path)
        or output_dir_existing
    )
    if not known_job:
        raise HTTPException(status_code=404, detail="Job not found")

    status_now = str((mem.get("status") or ext.get("status") or "")).lower()
    has_live_queue_artifact = os.path.exists(pending_path) or os.path.exists(processing_path)
    if not status_now and not has_live_queue_artifact:
        raise HTTPException(status_code=400, detail="Job is not active and cannot be stopped.")

    if status_now in ("completed", "failed", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Job cannot be stopped from state: {status_now or 'unknown'}")

    if status_now == "paused":
        resume_from_stage = _resolve_resume_stage(
            mem.get("failed_stage") or ext.get("failed_stage"),
            fallback="download",
        )
        progress_raw = mem.get("progress_pct") if mem else ext.get("progress_pct")
        progress_pct = float(progress_raw or 0.0)
        return {
            "job_id": safe_job_id,
            "status": "paused",
            "progress_pct": progress_pct,
            "resume_from_stage": resume_from_stage,
            "message": "Job already paused.",
        }

    stage_hint = _resolve_resume_stage(
        mem.get("stage") or ext.get("stage"),
        fallback="download",
    )
    progress_raw = mem.get("progress_pct") if mem else ext.get("progress_pct")
    progress_pct = float(progress_raw or 0.0)
    provider = str(mem.get("provider") or ext.get("provider") or "gemini")
    logs_raw = mem.get("logs") or ext.get("logs") or []
    logs = [str(item) for item in logs_raw] if isinstance(logs_raw, list) else []
    resume_from_stage = _infer_resume_stage_from_logs(logs, fallback=stage_hint)
    logs.append(f"Pause requested by user at stage: {resume_from_stage}.")
    rendered_raw = mem.get("rendered_clips") if mem else ext.get("rendered_clips")
    rendered_clips = int(rendered_raw or 0)
    total_clips = mem.get("total_clips") if mem else ext.get("total_clips")
    source_url = mem.get("source_url") or ext.get("source_url")
    source_input_path = mem.get("source_input_path") or ext.get("source_input_path")

    resume_job_data = _collect_resume_job_data(safe_job_id)
    if not resume_job_data:
        resume_job_data = _reconstruct_resume_job_data(safe_job_id, mem=mem, ext=ext)
    resumable = resume_job_data is not None
    if not resumable:
        logs.append("Pause requested without resume payload. This job may not be resumable.")

    paused_payload = {
        "job_id": safe_job_id,
        "paused_at": _now(),
        "resume_from_stage": resume_from_stage,
        "progress_pct": progress_pct,
        "provider": provider,
        "logs": logs,
        "rendered_clips": rendered_clips,
        "total_clips": total_clips,
        "source_url": source_url,
        "source_input_path": source_input_path,
        "resumable": resumable,
    }
    if resume_job_data:
        paused_payload["job_data"] = resume_job_data
    _write_paused_payload(safe_job_id, paused_payload)

    pending_removed = False
    if os.path.exists(pending_path):
        try:
            os.remove(pending_path)
            pending_removed = True
        except Exception:
            pass

    _request_external_cancel(safe_job_id)

    if safe_job_id in jobs:
        jobs[safe_job_id]["status"] = "paused"
        jobs[safe_job_id]["stage"] = "paused"
        jobs[safe_job_id]["progress_pct"] = progress_pct
        jobs[safe_job_id]["eta_seconds"] = None
        jobs[safe_job_id]["failed_stage"] = resume_from_stage
        jobs[safe_job_id]["last_activity_at"] = _now()
        jobs[safe_job_id]["logs"] = logs

    paused_status = _build_paused_status_payload(
        safe_job_id,
        provider=provider,
        logs=logs,
        progress_pct=progress_pct,
        resume_from_stage=resume_from_stage,
        rendered_clips=rendered_clips,
        total_clips=total_clips,
        source_url=source_url,
        source_input_path=source_input_path,
    )
    _write_external_status(safe_job_id, paused_status)

    return {
        "job_id": safe_job_id,
        "status": "paused",
        "progress_pct": progress_pct,
        "resume_from_stage": resume_from_stage,
        "pending_removed": pending_removed,
        "resumable": resumable,
    }


@app.post("/api/job/{job_id}/resume")
async def resume_job(job_id: str, body: ResumeJobRequest):
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    if _is_external_deleted(safe_job_id):
        raise HTTPException(status_code=404, detail="Job not found")

    paused_payload = _read_paused_payload(safe_job_id) or {}
    job_data = _collect_resume_job_data(safe_job_id)
    if not job_data:
        if paused_payload and paused_payload.get("resumable") is False:
            raise HTTPException(
                status_code=400,
                detail="This paused job cannot be resumed because resume payload is missing. Start a new job.",
            )
        raise HTTPException(status_code=400, detail="Resume payload not found.")

    resume_from_stage = _resolve_resume_stage(
        body.stage or paused_payload.get("resume_from_stage"),
        fallback="download",
    )
    paused_progress = float(paused_payload.get("progress_pct") or 0.0)
    paused_rendered = int(paused_payload.get("rendered_clips") or 0)
    paused_total = paused_payload.get("total_clips")

    base_cmd = list(job_data.get("cmd") or [])
    if not base_cmd:
        raise HTTPException(status_code=400, detail="Original command not available")

    cleaned_cmd = []
    skip_next = False
    for part in base_cmd:
        if skip_next:
            skip_next = False
            continue
        if part == "--resume-from":
            skip_next = True
            continue
        cleaned_cmd.append(part)
    base_cmd = cleaned_cmd

    if resume_from_stage != "download":
        base_cmd.extend(["--resume-from", resume_from_stage])

    output_dir = job_data.get("output_dir")
    if not output_dir:
        raise HTTPException(status_code=400, detail="Output dir missing for resume")

    if resume_from_stage in {"transcribe", "analyze", "render"} and job_data.get("source_url"):
        if not os.path.isdir(output_dir):
            raise HTTPException(status_code=400, detail="Output dir missing for resume")
        source_candidates = [
            p for p in glob.glob(os.path.join(output_dir, "*.mp4"))
            if "_clip_" not in os.path.basename(p)
            and not os.path.basename(p).startswith("temp_")
            and "_vertical" not in os.path.basename(p)
            and not os.path.basename(p).startswith("final_")
            and not os.path.basename(p).startswith("subtitled_")
        ]
        if not source_candidates:
            raise HTTPException(
                status_code=400,
                detail="Cannot resume from this stage because source video is missing. Resume from download.",
            )

    provider = str(job_data.get("provider") or "gemini").strip().lower()
    requested_provider = str(body.provider or "").strip().lower()
    if requested_provider:
        if requested_provider not in ("gemini", "openai", "qwen"):
            raise HTTPException(status_code=400, detail="Unsupported AI provider. Use 'gemini', 'openai', or 'qwen'.")
        provider = requested_provider

    resumed_env = job_data.get("env") if isinstance(job_data.get("env"), dict) else os.environ.copy()
    resumed_env = dict(resumed_env)

    # Keep resume provider aligned with current UI selection when explicitly provided.
    resumed_env["AI_PROVIDER"] = "openai" if provider == "qwen" else provider
    if provider == "gemini":
        gemini_key = (body.gemini_key or "").strip()
        if gemini_key:
            resumed_env["GEMINI_API_KEY"] = gemini_key
    else:
        provider_key = (body.qwen_key if provider == "qwen" else body.openai_key) or ""
        provider_key = provider_key.strip()
        if provider_key:
            resumed_env["OPENAI_API_KEY"] = provider_key

    resumed_logs = [f"Resume requested from stage: {resume_from_stage}", f"Job {safe_job_id} re-queued."]

    _clear_external_cancel(safe_job_id)
    _clear_paused_payload(safe_job_id)

    jobs[safe_job_id] = {
        "status": "queued",
        "logs": resumed_logs,
        "cmd": base_cmd,
        "env": resumed_env,
        "output_dir": output_dir,
        "provider": provider,
        "created_at": job_data.get("created_at") or _now(),
        "stage": "queued",
        "progress_pct": paused_progress,
        "eta_seconds": None,
        "retry_count": 0,
        "max_retries": MAX_JOB_RETRIES,
        "rendered_clips": paused_rendered,
        "total_clips": paused_total,
        "cache_key": job_data.get("cache_key"),
        "cache_hit": False,
        "source_url": job_data.get("source_url"),
        "source_input_path": job_data.get("source_input_path"),
        "failed_stage": None,
        "last_retry_from_stage": resume_from_stage,
        "last_activity_at": _now(),
    }

    if EXTERNAL_WORKER_ENABLED:
        payload = {
            "job_id": safe_job_id,
            "job_data": {
                "cmd": jobs[safe_job_id]["cmd"],
                "env": jobs[safe_job_id]["env"],
                "output_dir": jobs[safe_job_id]["output_dir"],
                "provider": jobs[safe_job_id]["provider"],
                "created_at": jobs[safe_job_id]["created_at"],
                "cache_key": jobs[safe_job_id].get("cache_key"),
                "source_url": jobs[safe_job_id].get("source_url"),
                "source_input_path": jobs[safe_job_id].get("source_input_path"),
            },
        }
        pending_file = os.path.join(EXTERNAL_PENDING_DIR, f"{safe_job_id}.json")
        with open(pending_file, "w") as f:
            json.dump(payload, f, indent=2)
        _write_external_status(safe_job_id, {
            "status": "queued",
            "stage": "queued",
            "progress_pct": paused_progress,
            "eta_seconds": None,
            "retry_count": 0,
            "max_retries": MAX_JOB_RETRIES,
            "queue_position": None,
            "rendered_clips": paused_rendered,
            "total_clips": paused_total,
            "provider": provider,
            "logs": resumed_logs,
            "result": None,
            "cache_hit": False,
            "budget": _budget_snapshot(),
            "failed_stage": None,
            "last_retry_from_stage": resume_from_stage,
            "source_url": jobs[safe_job_id].get("source_url"),
            "source_input_path": jobs[safe_job_id].get("source_input_path"),
            "updated_at": _now(),
        })
    else:
        await job_queue.put(safe_job_id)

    return {"job_id": safe_job_id, "status": "queued", "resume_from_stage": resume_from_stage}


@app.post("/api/retry/{job_id}")
async def retry_job_from_stage(job_id: str, body: RetryStageRequest):
    if _is_external_deleted(job_id):
        raise HTTPException(status_code=404, detail="Job not found")

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]
    if job.get("status") != "failed":
        raise HTTPException(status_code=400, detail="Job is not in failed state")

    requested_stage = _resolve_resume_stage(body.stage or job.get("failed_stage"), fallback="download")
    if requested_stage not in RESUMABLE_STAGES:
        raise HTTPException(status_code=400, detail="Invalid retry stage")

    base_cmd = list(job.get("cmd") or [])
    if not base_cmd:
        raise HTTPException(status_code=400, detail="Original command not available")

    # Remove previous retry flag if any.
    cleaned_cmd = []
    skip_next = False
    for i, part in enumerate(base_cmd):
        if skip_next:
            skip_next = False
            continue
        if part == "--resume-from":
            skip_next = True
            continue
        cleaned_cmd.append(part)
    base_cmd = cleaned_cmd

    if requested_stage != "download":
        base_cmd.extend(["--resume-from", requested_stage])

    # For URL-based jobs, resume from transcribe/analyze/render needs preserved source download.
    if requested_stage in {"transcribe", "analyze", "render"} and job.get("source_url"):
        output_dir = job.get("output_dir")
        if not output_dir or not os.path.isdir(output_dir):
            raise HTTPException(status_code=400, detail="Output dir missing for resume")
        source_candidates = [
            p for p in glob.glob(os.path.join(output_dir, "*.mp4"))
            if "_clip_" not in os.path.basename(p)
            and not os.path.basename(p).startswith("temp_")
            and "_vertical" not in os.path.basename(p)
            and not os.path.basename(p).startswith("final_")
            and not os.path.basename(p).startswith("subtitled_")
        ]
        if not source_candidates:
            raise HTTPException(
                status_code=400,
                detail="Cannot resume from this stage yet because source video is missing. Retry from download."
            )

    _clear_external_cancel(job_id)
    _clear_paused_payload(job_id)
    job["cmd"] = base_cmd
    job["status"] = "queued"
    job["stage"] = "queued"
    job["progress_pct"] = 0.0
    job["eta_seconds"] = None
    job["rendered_clips"] = 0
    job["total_clips"] = None
    job["result"] = None
    job["failed_stage"] = None
    job["last_retry_from_stage"] = requested_stage
    job["retry_count"] = 0
    job["last_activity_at"] = _now()
    job["logs"] = [
        f"Retry requested from stage: {requested_stage}",
        f"Job {job_id} re-queued."
    ]

    if EXTERNAL_WORKER_ENABLED:
        payload = {
            "job_id": job_id,
            "job_data": {
                "cmd": job["cmd"],
                "env": job.get("env", os.environ.copy()),
                "output_dir": job.get("output_dir"),
                "provider": job.get("provider"),
                "created_at": _now(),
                "cache_key": job.get("cache_key"),
                "source_url": job.get("source_url"),
                "source_input_path": job.get("source_input_path"),
            },
        }
        pending_file = os.path.join(EXTERNAL_PENDING_DIR, f"{job_id}.json")
        with open(pending_file, "w") as f:
            json.dump(payload, f, indent=2)
        _write_external_status(job_id, {
            "status": "queued",
            "stage": "queued",
            "progress_pct": 0.0,
            "eta_seconds": None,
            "retry_count": 0,
            "max_retries": MAX_JOB_RETRIES,
            "queue_position": None,
            "rendered_clips": 0,
            "total_clips": None,
            "provider": job.get("provider", "gemini"),
            "logs": job["logs"],
            "result": None,
            "cache_hit": False,
            "budget": _budget_snapshot(),
            "last_retry_from_stage": requested_stage,
            "source_url": job.get("source_url"),
            "source_input_path": job.get("source_input_path"),
        })
    else:
        await job_queue.put(job_id)

    return {"job_id": job_id, "status": "queued", "retry_from_stage": requested_stage}

@app.get("/api/drafts")
async def list_drafts(limit: int = 50, offset: int = 0):
    """
    List previously generated clip drafts from disk (output/<job_id> folders).
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")

    draft_summaries: List[Dict] = []
    seen_job_ids = set()
    deleted_job_ids = {
        os.path.basename(path).replace(".deleted", "")
        for path in glob.glob(os.path.join(EXTERNAL_DELETED_DIR, "*.deleted"))
    }

    for entry in os.listdir(OUTPUT_DIR):
        folder_path = os.path.join(OUTPUT_DIR, entry)
        if not os.path.isdir(folder_path):
            continue

        # Skip non clip-generator folders.
        if entry in ("thumbnails",) or entry.startswith("saas_"):
            continue
        if entry in deleted_job_ids:
            continue

        draft = _read_draft_from_disk(entry)
        if not draft:
            continue
        if len(draft["clips"]) == 0:
            # Auto-hide broken drafts (metadata exists but every clip file is missing/invalid).
            try:
                _mark_external_deleted(draft["job_id"])
            except Exception:
                pass
            continue

        clips = draft["clips"]
        first_clip = clips[0] if clips else {}
        title = first_clip.get("video_title_for_youtube_short") or f"Draft {entry[:8]}"

        draft_summaries.append({
            "job_id": draft["job_id"],
            "title": title,
            "clip_count": len(clips),
            "preview_video_url": first_clip.get("video_url"),
            "updated_at": draft["updated_at"],
            "created_at": draft["created_at"],
            "cost_analysis": draft.get("cost_analysis"),
            "status": "completed",
            "stage": "completed",
            "progress_pct": 100,
        })
        seen_job_ids.add(draft["job_id"])

    # Include in-memory active jobs (queued/processing/failed) so user can see ongoing drafts.
    for jid, jdata in jobs.items():
        if jid in deleted_job_ids:
            continue
        if jid in seen_job_ids:
            continue
        status = str(jdata.get("status") or "").lower()
        if status not in ("queued", "processing", "failed", "paused"):
            continue
        title = f"Draft {jid[:8]}"
        result = jdata.get("result") if isinstance(jdata.get("result"), dict) else {}
        clips = result.get("clips") if isinstance(result, dict) else []
        first_clip = clips[0] if isinstance(clips, list) and clips else {}
        active_fields = _active_status_fields(jdata)
        draft_summaries.append({
            "job_id": jid,
            "title": title,
            "clip_count": len(clips) if isinstance(clips, list) else 0,
            "preview_video_url": first_clip.get("video_url") if isinstance(first_clip, dict) else None,
            "updated_at": jdata.get("last_activity_at") or jdata.get("failed_at") or jdata.get("created_at") or _now(),
            "created_at": jdata.get("created_at") or _now(),
            "cost_analysis": result.get("cost_analysis") if isinstance(result, dict) else None,
            "status": status,
            "stage": jdata.get("stage", "unknown"),
            "progress_pct": jdata.get("progress_pct", 0),
            "eta_seconds": active_fields["eta_seconds"],
            "retry_count": active_fields["retry_count"],
            "max_retries": active_fields["max_retries"],
            "queue_position": active_fields["queue_position"],
            "rendered_clips": active_fields["rendered_clips"],
            "total_clips": active_fields["total_clips"],
            "failed_stage": active_fields["failed_stage"],
            "last_log": active_fields["last_log"],
            "source_url": active_fields["source_url"],
            "source_input_path": active_fields["source_input_path"],
        })

    # Include external-worker status files (important after backend restart when in-memory jobs are empty).
    if EXTERNAL_WORKER_ENABLED:
        for status_file in glob.glob(os.path.join(EXTERNAL_STATUS_DIR, "*.json")):
            jid = os.path.basename(status_file).replace(".json", "")
            if jid in deleted_job_ids:
                continue
            if jid in seen_job_ids or any(d.get("job_id") == jid for d in draft_summaries):
                continue
            ext = _read_external_status(jid) or {}
            estatus = str(ext.get("status") or "").lower()
            if estatus not in ("queued", "processing", "failed", "completed", "paused"):
                continue
            clips = []
            if isinstance(ext.get("result"), dict):
                clips = ext["result"].get("clips") or []
            if estatus == "completed":
                valid_external_clips = [
                    c for c in clips
                    if _clip_video_exists_for_job(jid, c)
                ]
                if not valid_external_clips:
                    try:
                        _mark_external_deleted(jid)
                    except Exception:
                        pass
                    continue
                clips = valid_external_clips
            first_clip = clips[0] if clips else {}
            active_fields = _active_status_fields(ext)
            status_mtime = _external_status_mtime(jid)
            draft_summaries.append({
                "job_id": jid,
                "title": f"Draft {jid[:8]}",
                "clip_count": len(clips) if isinstance(clips, list) else 0,
                "preview_video_url": first_clip.get("video_url") if isinstance(first_clip, dict) else None,
                "updated_at": ext.get("updated_at") or ext.get("completed_at") or ext.get("failed_at") or status_mtime,
                "created_at": ext.get("created_at") or status_mtime,
                "cost_analysis": ext.get("result", {}).get("cost_analysis") if isinstance(ext.get("result"), dict) else None,
                "status": estatus,
                "stage": ext.get("stage", "unknown"),
                "progress_pct": ext.get("progress_pct", 0),
                "eta_seconds": active_fields["eta_seconds"],
                "retry_count": active_fields["retry_count"],
                "max_retries": active_fields["max_retries"],
                "queue_position": active_fields["queue_position"],
                "rendered_clips": active_fields["rendered_clips"],
                "total_clips": active_fields["total_clips"],
                "failed_stage": active_fields["failed_stage"],
                "last_log": active_fields["last_log"],
                "source_url": active_fields["source_url"],
                "source_input_path": active_fields["source_input_path"],
            })

    draft_summaries.sort(key=lambda d: d.get("updated_at", 0), reverse=True)
    total = len(draft_summaries)
    items = draft_summaries[offset:offset + limit]

    return {
        "drafts": items,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + limit < total,
    }


@app.get("/api/drafts/{job_id}")
async def get_draft(job_id: str):
    """
    Load one draft from disk and restore it into in-memory job cache so edit APIs can be reused.
    """
    if _is_external_deleted(job_id):
        raise HTTPException(status_code=404, detail="Draft not found")

    draft = _read_draft_from_disk(job_id)
    if not draft:
        # Fallback for active in-memory jobs that have not produced disk metadata yet.
        if job_id in jobs:
            j = jobs[job_id]
            jstatus = j.get("status", "processing")
            if str(jstatus).lower() == "cancelled":
                raise HTTPException(status_code=404, detail="Draft not found")
            return {
                "job_id": job_id,
                "status": jstatus,
                "stage": j.get("stage", "unknown"),
                "progress_pct": j.get("progress_pct", 0),
                "updated_at": j.get("last_activity_at") or j.get("created_at") or _now(),
                "created_at": j.get("created_at") or _now(),
                "result": j.get("result") if isinstance(j.get("result"), dict) else {"clips": [], "cost_analysis": None},
                **_active_status_fields(j),
            }
        # Fallback for external worker status cache.
        if EXTERNAL_WORKER_ENABLED:
            ext = _read_external_status(job_id)
            if ext:
                if str(ext.get("status") or "").lower() == "cancelled":
                    raise HTTPException(status_code=404, detail="Draft not found")
                if str(ext.get("status") or "").lower() == "completed":
                    ext_result = ext.get("result") if isinstance(ext.get("result"), dict) else {}
                    ext_clips = ext_result.get("clips") if isinstance(ext_result, dict) else []
                    ext_clips = ext_clips if isinstance(ext_clips, list) else []
                    valid_ext_clips = [c for c in ext_clips if _clip_video_exists_for_job(job_id, c)]
                    if not valid_ext_clips:
                        try:
                            _mark_external_deleted(job_id)
                        except Exception:
                            pass
                        raise HTTPException(status_code=404, detail="Draft is invalid (no playable clips found)")
                    ext = dict(ext)
                    ext_result_dict: Dict[str, Any] = cast(Dict[str, Any], ext_result)
                    ext_result_dict["clips"] = valid_ext_clips
                    ext["result"] = ext_result_dict
                status_mtime = _external_status_mtime(job_id)
                return {
                    "job_id": job_id,
                    "status": ext.get("status", "processing"),
                    "stage": ext.get("stage", "unknown"),
                    "progress_pct": ext.get("progress_pct", 0),
                    "updated_at": ext.get("updated_at") or ext.get("completed_at") or ext.get("failed_at") or status_mtime,
                    "created_at": ext.get("created_at") or status_mtime,
                    "result": ext.get("result") if isinstance(ext.get("result"), dict) else {"clips": [], "cost_analysis": None},
                    **_active_status_fields(ext),
                }
            paused = _read_paused_payload(job_id)
            if paused:
                resume_from_stage = _resolve_resume_stage(paused.get("resume_from_stage"), fallback="download")
                logs = list(paused.get("logs") or [f"Job {job_id} paused by user."])
                synth = _build_paused_status_payload(
                    job_id,
                    provider=str(paused.get("provider") or "gemini"),
                    logs=logs,
                    progress_pct=float(paused.get("progress_pct") or 0.0),
                    resume_from_stage=resume_from_stage,
                    rendered_clips=int(paused.get("rendered_clips") or 0),
                    total_clips=paused.get("total_clips"),
                    source_url=paused.get("source_url"),
                    source_input_path=paused.get("source_input_path"),
                )
                status_mtime = _external_status_mtime(job_id)
                return {
                    "job_id": job_id,
                    "status": "paused",
                    "stage": "paused",
                    "progress_pct": synth.get("progress_pct", 0),
                    "updated_at": synth.get("updated_at") or status_mtime,
                    "created_at": paused.get("created_at") or status_mtime,
                    "result": {"clips": [], "cost_analysis": None},
                    **_active_status_fields(synth),
                }
        raise HTTPException(status_code=404, detail="Draft not found")
    if len(draft["clips"]) == 0:
        try:
            _mark_external_deleted(job_id)
        except Exception:
            pass
        raise HTTPException(status_code=404, detail="Draft is invalid (no playable clips found)")

    _restore_job_to_memory(draft)

    return {
        "job_id": draft["job_id"],
        "status": "completed",
        "stage": "completed",
        "progress_pct": 100,
        "result": {
            "clips": draft["clips"],
            "cost_analysis": draft.get("cost_analysis"),
        },
        "updated_at": draft["updated_at"],
        "created_at": draft["created_at"],
        "logs": ["Draft completed."],
        "eta_seconds": None,
        "retry_count": 0,
        "max_retries": MAX_JOB_RETRIES,
        "queue_position": None,
        "rendered_clips": len(draft["clips"]),
        "total_clips": len(draft["clips"]),
        "budget": _budget_snapshot(),
        "failed_stage": None,
        "last_retry_from_stage": None,
        "retryable_stages": ["download", "transcribe", "analyze", "render"],
        "source_url": None,
        "source_input_path": None,
    }


@app.delete("/api/clip/{job_id}/{clip_index}")
async def delete_clip(job_id: str, clip_index: int):
    """Delete one generated clip manually and update metadata/results."""
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    if clip_index < 0:
        raise HTTPException(status_code=400, detail="clip_index must be >= 0")

    output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(output_dir):
        raise HTTPException(status_code=404, detail="Job output folder not found")

    metadata_path = None
    data = None
    clips: List[Dict] = []

    json_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
    if json_files:
        metadata_path = json_files[0]
        with open(metadata_path, "r") as f:
            data = json.load(f)
        clips = data.get("shorts", [])
    elif safe_job_id in jobs and jobs[safe_job_id].get("result", {}).get("clips"):
        clips = jobs[safe_job_id]["result"]["clips"]
    else:
        raise HTTPException(status_code=404, detail="Clip metadata not found")

    if clip_index >= len(clips):
        raise HTTPException(status_code=404, detail="Clip not found")

    clip = clips[clip_index]
    deleted_files: List[str] = []
    failed_files: List[str] = []

    filename = os.path.basename(str(clip.get("video_url", "")).split("/")[-1])
    candidate_files = set()

    if filename:
        candidate_files.add(filename)
        # Also try to delete derivative files chained from this clip
        candidate_files.add(f"edited_{filename}")
        candidate_files.add(f"subtitled_{filename}")
        candidate_files.add(f"hook_{filename}")
        base_name, ext = os.path.splitext(filename)
        for translated_path in glob.glob(os.path.join(output_dir, f"translated_*_{base_name}{ext}")):
            candidate_files.add(os.path.basename(translated_path))
    elif metadata_path:
        base_name = os.path.basename(metadata_path).replace("_metadata.json", "")
        candidate_files.add(f"{base_name}_clip_{clip_index + 1}.mp4")

    for file_name in candidate_files:
        file_path = os.path.join(output_dir, file_name)
        if not os.path.exists(file_path):
            continue
        try:
            os.remove(file_path)
            deleted_files.append(file_name)
        except Exception:
            failed_files.append(file_name)

    # Remove clip entry from metadata/list
    del clips[clip_index]

    if data is not None and metadata_path:
        data["shorts"] = clips
        with open(metadata_path, "w") as f:
            json.dump(data, f, indent=2)

    # Keep in-memory job result in sync
    if safe_job_id in jobs and jobs[safe_job_id].get("result", {}).get("clips"):
        mem_clips = jobs[safe_job_id]["result"]["clips"]
        if clip_index < len(mem_clips):
            del mem_clips[clip_index]
        jobs[safe_job_id]["last_activity_at"] = time.time()

    return {
        "success": True,
        "remaining_clips": len(clips),
        "deleted_files": deleted_files,
        "failed_files": failed_files,
    }


@app.delete("/api/job/{job_id}")
async def delete_job_output(job_id: str):
    """Delete an entire generated clip job and its queue/status records manually."""
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    # Tombstone first so worker updates cannot resurrect this draft in list/status.
    _mark_external_deleted(safe_job_id)

    # Delete all safe aliases for the same job id so stale folders do not remain.
    # Examples:
    # - clip generator: output/<job_id>
    # - ai video style: output/ai_video_<job_id>
    alias_job_ids = {safe_job_id}
    if safe_job_id.startswith("ai_video_"):
        alias_job_ids.add(safe_job_id[len("ai_video_"):])
    else:
        alias_job_ids.add(f"ai_video_{safe_job_id}")

    deleted_folders: List[str] = []
    cancel_requested = False

    if EXTERNAL_WORKER_ENABLED:
        ext = _read_external_status(safe_job_id) or {}
        ext_status = str(ext.get("status") or "").lower()
        processing_file = os.path.join(EXTERNAL_QUEUE_DIR, "processing", f"{safe_job_id}.json")
        pending_file = os.path.join(EXTERNAL_PENDING_DIR, f"{safe_job_id}.json")
        if ext_status in ("queued", "processing") or os.path.exists(processing_file) or os.path.exists(pending_file):
            try:
                _request_external_cancel(safe_job_id)
                cancel_requested = True
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to request job cancellation: {e}")

    for alias_id in alias_job_ids:
        job_dir = os.path.join(OUTPUT_DIR, alias_id)
        if not os.path.isdir(job_dir):
            continue
        try:
            shutil.rmtree(job_dir, ignore_errors=False)
            deleted_folders.append(alias_id)
        except FileNotFoundError:
            continue
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete job folder '{alias_id}': {e}")

    if safe_job_id in jobs:
        del jobs[safe_job_id]

    deleted_queue_files: List[str] = []
    for queue_dir in (
        EXTERNAL_PENDING_DIR,
        os.path.join(EXTERNAL_QUEUE_DIR, "processing"),
        EXTERNAL_STATUS_DIR,
        EXTERNAL_PAUSED_DIR,
    ):
        queue_path = os.path.join(queue_dir, f"{safe_job_id}.json")
        if not os.path.exists(queue_path):
            continue
        try:
            os.remove(queue_path)
            deleted_queue_files.append(os.path.relpath(queue_path, OUTPUT_DIR))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete queue status: {e}")

    _clear_external_cancel(safe_job_id)

    return {
        "success": True,
        "deleted_job_id": safe_job_id,
        "deleted_folder": len(deleted_folders) > 0,
        "deleted_folders": deleted_folders,
        "deleted_queue_files": deleted_queue_files,
        "cancel_requested": cancel_requested,
        "deleted_marker": True,
    }

from editor import VideoEditor
from subtitles import generate_srt, burn_subtitles, generate_srt_from_video
from hooks import add_hook_to_video
from translate import translate_video, get_supported_languages
from thumbnail import analyze_video_for_titles, refine_titles, generate_thumbnail, generate_youtube_description

class EditRequest(BaseModel):
    job_id: str
    clip_index: int
    api_key: Optional[str] = None
    input_filename: Optional[str] = None

class FinalExportRequest(BaseModel):
    job_id: str
    clip_index: int
    input_filename: Optional[str] = None
    profile: Optional[str] = None

def _pick_latest_metadata_path(output_dir: str) -> str:
    json_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
    if not json_files:
        raise HTTPException(status_code=404, detail="Metadata not found")
    return sorted(json_files, key=os.path.getmtime, reverse=True)[0]

def _load_clip_action_context(job_id: str, clip_index: int):
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(output_dir):
        raise HTTPException(status_code=404, detail="Job output folder not found")

    metadata_path = _pick_latest_metadata_path(output_dir)
    with open(metadata_path, "r") as f:
        data = json.load(f)

    clips = data.get("shorts", [])
    if clip_index < 0 or clip_index >= len(clips):
        raise HTTPException(status_code=404, detail="Clip not found")

    clip_data = clips[clip_index]
    mem_job = jobs.get(safe_job_id)
    return safe_job_id, output_dir, metadata_path, data, clips, clip_data, mem_job

def _resolve_action_filename(clip_data: Dict, clip_index: int, metadata_path: str, input_filename: Optional[str]):
    if input_filename:
        return os.path.basename(input_filename)
    filename = os.path.basename(str(clip_data.get("video_url", "")).split("/")[-1])
    if filename:
        return filename
    base_name = os.path.basename(metadata_path).replace("_metadata.json", "")
    return f"{base_name}_clip_{clip_index + 1}.mp4"

@app.post("/api/edit")
async def edit_clip(
    req: EditRequest,
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    # Determine API Key
    final_api_key = req.api_key or x_gemini_key or os.environ.get("GEMINI_API_KEY")
    
    if not final_api_key:
        raise HTTPException(status_code=400, detail="Missing Gemini API Key (Header or Body)")

    try:
        safe_job_id, output_dir, metadata_path, data, clips, clip_data, mem_job = _load_clip_action_context(req.job_id, req.clip_index)

        # Resolve Input Path: Prefer explict input_filename from frontend (chaining edits)
        filename = _resolve_action_filename(clip_data, req.clip_index, metadata_path, req.input_filename)
        input_path = os.path.join(output_dir, filename)
        
        if not os.path.exists(input_path):
             raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")

        # Define output path for edited video
        edited_filename = f"edited_{filename}"
        output_path = os.path.join(output_dir, edited_filename)
        
        # Run editing in a thread to avoid blocking main loop
        # Since VideoEditor uses blocking calls (subprocess, API wait)
        def run_edit():
            editor = VideoEditor(api_key=final_api_key)
            
            # SAFE FILE RENAMING STRATEGY (Avoid UnicodeEncodeError in Docker)
            # Create a safe ASCII filename in the same directory
            safe_filename = f"temp_input_{safe_job_id}.mp4"
            safe_input_path = os.path.join(output_dir, safe_filename)
            
            # Copy original file to safe path
            # (Copy is safer than rename if something crashes, we keep original)
            shutil.copy(input_path, safe_input_path)
            
            try:
                # 1. Upload (using safe path)
                vid_file = editor.upload_video(safe_input_path)
                
                # 2. Get duration
                import cv2
                cap = cv2.VideoCapture(safe_input_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                duration = frame_count / fps if fps else 0
                cap.release()
                
                # Load transcript from metadata
                transcript = None
                try:
                    meta_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
                    if meta_files:
                        with open(meta_files[0], 'r') as f:
                            data = json.load(f)
                            transcript = data.get('transcript')
                except Exception as e:
                    print(f"⚠️ Could not load transcript for editing context: {e}")

                # 3. Get Plan (Filter String)
                filter_data = editor.get_ffmpeg_filter(vid_file, duration, fps=int(fps), width=width, height=height, transcript=transcript)
                
                # 4. Apply
                # Use safe output name first
                safe_output_path = os.path.join(output_dir, f"temp_output_{safe_job_id}.mp4")
                editor.apply_edits(safe_input_path, safe_output_path, filter_data)
                
                # Move result to final destination (rename works even if dest name has unicode if filesystem supports it, 
                # but python might still struggle if locale is broken? No, os.rename usually handles it better than subprocess args)
                # Actually, output_path is defined above: f"edited_{filename}"
                # If filename has unicode, output_path has unicode.
                # Let's hope shutil.move / os.rename works.
                if os.path.exists(safe_output_path):
                    shutil.move(safe_output_path, output_path)
                
                return filter_data
            finally:
                # Cleanup temp safe input
                if os.path.exists(safe_input_path):
                    os.remove(safe_input_path)

        # Run in thread pool
        loop = asyncio.get_event_loop()
        plan = await loop.run_in_executor(None, run_edit)
        
        # Update clip URL in the job result? 
        # Or return new URL and let frontend handle it?
        # Updating job result allows persistence if page refreshes.
        
        new_video_url = f"/videos/{safe_job_id}/{edited_filename}"
        clips[req.clip_index]["video_url"] = new_video_url
        data["shorts"] = clips
        with open(metadata_path, "w") as f:
            json.dump(data, f, indent=4)
        if mem_job and mem_job.get("result", {}).get("clips") and req.clip_index < len(mem_job["result"]["clips"]):
            mem_job["result"]["clips"][req.clip_index]["video_url"] = new_video_url
            mem_job["last_activity_at"] = time.time()
        
        # Start a new "edited" clip entry or just update the current one?
        # Let's update the current one's video_url but keep backup?
        # Or return the new URL to the frontend to display.
        
        return {
            "success": True, 
            "new_video_url": new_video_url,
            "edit_plan": plan
        }

    except Exception as e:
        print(f"❌ Edit Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/final-export")
async def final_export_clip(req: FinalExportRequest):
    """
    Create a final-quality export for one selected clip only.
    Default target is vertical 4K (2160x3840), configurable via env.
    """
    safe_job_id = os.path.basename(req.job_id)
    if safe_job_id != req.job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")

    output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(output_dir):
        raise HTTPException(status_code=404, detail="Job output folder not found")

    metadata_path = _pick_latest_metadata_path(output_dir)
    with open(metadata_path, "r") as f:
        data = json.load(f)

    clips = data.get("shorts", [])
    if req.clip_index < 0 or req.clip_index >= len(clips):
        raise HTTPException(status_code=404, detail="Clip not found")

    clip_data = clips[req.clip_index]
    if req.input_filename:
        filename = os.path.basename(req.input_filename)
    else:
        filename = os.path.basename(str(clip_data.get("video_url", "")).split("/")[-1])
        if not filename:
            base_name = os.path.basename(metadata_path).replace("_metadata.json", "")
            filename = f"{base_name}_clip_{req.clip_index + 1}.mp4"

    input_path = os.path.join(output_dir, filename)
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")

    requested_profile = (req.profile or os.getenv("SHORTS_FINAL_PROFILE", "hd")).strip().lower()
    clip_duration_sec = max(0.0, float(clip_data.get("end", 0) - clip_data.get("start", 0)))
    if clip_duration_sec <= 0:
        try:
            probe_cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                input_path,
            ]
            probe_raw = subprocess.check_output(probe_cmd, stderr=subprocess.DEVNULL).decode().strip()
            clip_duration_sec = float(probe_raw or 0)
        except Exception:
            clip_duration_sec = 0.0

    if requested_profile == "auto":
        auto_profile, reason = _pick_auto_final_profile(clip_duration_sec)
        print(f"🤖 Final export auto profile -> {auto_profile} ({reason})")
        requested_profile = auto_profile

    # Probe once for resolution/codecs so we can choose a faster path when possible.
    src_width = 0
    src_height = 0
    src_vcodec = ""
    src_acodec = ""
    try:
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,codec_name",
            "-show_entries", "format=duration",
            "-of", "json",
            input_path,
        ]
        probe_json = subprocess.check_output(probe_cmd, stderr=subprocess.DEVNULL).decode().strip()
        probe_data = json.loads(probe_json or "{}")
        v_stream = (probe_data.get("streams") or [{}])[0]
        src_width = int(v_stream.get("width") or 0)
        src_height = int(v_stream.get("height") or 0)
        src_vcodec = str(v_stream.get("codec_name") or "").lower()
        # audio codec (if present)
        probe_a_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name",
            "-of", "default=noprint_wrappers=1:nokey=1",
            input_path,
        ]
        src_acodec = subprocess.check_output(probe_a_cmd, stderr=subprocess.DEVNULL).decode().strip().lower()
    except Exception:
        pass

    ffmpeg_threads = str(int(os.getenv("SHORTS_FFMPEG_THREADS", "0") or 0))

    if requested_profile in {"4k", "4k_max", "uhd"}:
        profile_name = "4k"
        width = int(os.getenv("SHORTS_FINAL_4K_WIDTH", "2160"))
        height = int(os.getenv("SHORTS_FINAL_4K_HEIGHT", "3840"))
        preset = os.getenv("SHORTS_FINAL_4K_PRESET", "medium")
        crf = os.getenv("SHORTS_FINAL_4K_CRF", "18")
        audio_bitrate = os.getenv("SHORTS_FINAL_4K_AUDIO_BITRATE", "192k")
    elif requested_profile in {"hd", "hd_fast", "1080p"}:
        profile_name = "hd"
        width = int(os.getenv("SHORTS_FINAL_HD_WIDTH", "1080"))
        height = int(os.getenv("SHORTS_FINAL_HD_HEIGHT", "1920"))
        preset = os.getenv("SHORTS_FINAL_HD_PRESET", "medium")
        crf = os.getenv("SHORTS_FINAL_HD_CRF", "18")
        audio_bitrate = os.getenv("SHORTS_FINAL_HD_AUDIO_BITRATE", "192k")
    else:
        raise HTTPException(status_code=400, detail="Invalid final export profile. Use 'auto', 'hd' or '4k'.")

    output_filename = f"final_{profile_name}_{filename}"
    output_path = os.path.join(output_dir, output_filename)

    # Fast path: for HD output, if source is already target resolution + h264/aac, remux only.
    can_fast_remux_hd = (
        profile_name == "hd"
        and src_width == width
        and src_height == height
        and src_vcodec in {"h264", "avc1"}
        and src_acodec in {"aac", "mp4a"}
    )

    if can_fast_remux_hd:
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
            "-c", "copy",
            "-threads", ffmpeg_threads,
            "-movflags", "+faststart",
            output_path,
        ]
    else:
        vf_filter = (
            f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black"
        )
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", crf,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", audio_bitrate,
            "-threads", ffmpeg_threads,
            "-movflags", "+faststart",
            output_path,
        ]

    loop = asyncio.get_event_loop()
    last_err = ""
    for attempt in range(2):
        try:
            await loop.run_in_executor(
                None,
                lambda: subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE),
            )
            last_err = ""
            break
        except subprocess.CalledProcessError as e:
            last_err = e.stderr.decode("utf-8", errors="ignore")[-1500:]
            if attempt == 0:
                print("⚠️ Final export ffmpeg failed (attempt 1/2), retrying...")
                await asyncio.sleep(0.8)
                continue
            print(f"❌ Final export failed: {last_err}")
            raise HTTPException(status_code=500, detail="Final export failed")

    new_video_url = f"/videos/{safe_job_id}/{output_filename}"

    # Persist selected final export as current clip output.
    clips[req.clip_index]["video_url"] = new_video_url
    data["shorts"] = clips
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=2)

    if safe_job_id in jobs and jobs[safe_job_id].get("result", {}).get("clips"):
        mem_clips = jobs[safe_job_id]["result"]["clips"]
        if req.clip_index < len(mem_clips):
            mem_clips[req.clip_index]["video_url"] = new_video_url
        jobs[safe_job_id]["last_activity_at"] = time.time()

    return {
        "success": True,
        "new_video_url": new_video_url,
        "download_url": f"/api/final-export/download/{safe_job_id}/{output_filename}",
        "saved_path": output_path,
        "profile": profile_name,
        "resolution": {"width": width, "height": height},
    }


@app.get("/api/final-export/download/{job_id}/{filename}")
async def final_export_download(job_id: str, filename: str):
    safe_job_id = os.path.basename(job_id)
    safe_filename = os.path.basename(filename)
    if safe_job_id != job_id or safe_filename != filename:
        raise HTTPException(status_code=400, detail="Invalid download path")

    file_path = os.path.join(OUTPUT_DIR, safe_job_id, safe_filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=safe_filename,
    )


def _find_source_video_path(job_id: str) -> Optional[str]:
    """Resolve the retained YouTube source video without exposing arbitrary files."""
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        return None

    output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(output_dir):
        return None

    metadata_files = sorted(
        glob.glob(os.path.join(output_dir, "*_metadata.json")),
        key=os.path.getmtime,
        reverse=True,
    )
    for metadata_path in metadata_files:
        metadata_suffix = "_metadata.json"
        metadata_name = os.path.basename(metadata_path)
        if not metadata_name.endswith(metadata_suffix):
            continue
        source_name = f"{metadata_name[:-len(metadata_suffix)]}.mp4"
        source_path = os.path.join(output_dir, source_name)
        if os.path.isfile(source_path) and os.path.getsize(source_path) > 0:
            return source_path
    return None


@app.get("/api/source-video/download/{job_id}")
async def source_video_download(job_id: str):
    safe_job_id = os.path.basename(job_id)
    if safe_job_id != job_id:
        raise HTTPException(status_code=400, detail="Invalid job ID")

    source_path = _find_source_video_path(safe_job_id)
    if not source_path:
        raise HTTPException(status_code=404, detail="Source video not found for this job")

    return FileResponse(
        path=source_path,
        media_type="video/mp4",
        filename=os.path.basename(source_path),
    )

class SubtitleRequest(BaseModel):
    job_id: str
    clip_index: int
    position: str = "bottom" # top, middle, bottom
    font_size: int = 16
    font_name: str = "Verdana"
    font_color: str = "#FFFFFF"
    border_color: str = "#000000"
    border_width: int = 2
    bg_color: str = "#000000"
    bg_opacity: float = 0.0
    input_filename: Optional[str] = None


@app.get("/api/clip/{job_id}/{clip_index}/transcript")
async def get_clip_transcript(job_id: str, clip_index: int):
    """Return word-level captions for a specific clip, formatted for Remotion."""
    safe_job_id, output_dir, _metadata_path, data, clips, _clip_data, _mem_job = _load_clip_action_context(job_id, clip_index)

    transcript = data.get('transcript')
    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript not found in metadata")

    clip_data = clips[clip_index]
    clip_start = clip_data.get('start', 0)
    clip_end = clip_data.get('end', 0)

    # Extract words within clip range and convert to CaptionWord format.
    # Normalize tokens and clamp timings so preview/render stay in sync.
    captions = []
    duration_sec = max(0.0, clip_end - clip_start)
    min_word_ms = 40
    min_word_conf = float(os.getenv("SUBTITLE_MIN_WORD_CONFIDENCE", "0.35") or 0.35)
    for segment in transcript.get('segments', []):
        for word_info in segment.get('words', []):
            w_start = float(word_info.get('start', 0.0))
            w_end = float(word_info.get('end', w_start))
            if w_end > clip_start and w_start < clip_end:
                w_prob = float(word_info.get('probability', 1.0) or 1.0)
                if w_prob < min_word_conf:
                    continue
                raw_word = str(word_info.get('word', ''))
                cleaned_word = " ".join(raw_word.strip().split())
                cleaned_word = re.sub(r"\s+", " ", cleaned_word)
                cleaned_word = re.sub(r"^[^\w]+|[^\w]+$", "", cleaned_word, flags=re.UNICODE)
                if not cleaned_word:
                    continue
                start_ms = int(max(0.0, min(duration_sec, w_start - clip_start)) * 1000)
                end_ms = int(max(0.0, min(duration_sec, w_end - clip_start)) * 1000)
                if end_ms <= start_ms:
                    end_ms = min(int(duration_sec * 1000), start_ms + min_word_ms)
                if end_ms <= start_ms:
                    continue
                captions.append({
                    "text": cleaned_word,
                    "startMs": start_ms,
                    "endMs": end_ms,
                })
    captions.sort(key=lambda c: (c["startMs"], c["endMs"]))

    return {
        "captions": captions,
        "durationSec": duration_sec,
        "language": transcript.get('language', 'en'),
    }


# --- Remotion Render Proxy ---
RENDER_SERVICE_URL = os.getenv("RENDER_SERVICE_URL", "http://renderer:3100")

@app.post("/api/render")
async def proxy_render(request: Request):
    """Proxy render requests to the Node.js Remotion render service."""
    import httpx
    body = await request.json()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{RENDER_SERVICE_URL}/render", json=body)
            return resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Render service unavailable: {e}")

@app.get("/api/render/{render_id}")
async def proxy_render_status(render_id: str):
    """Proxy render status polling to the Node.js Remotion render service."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{RENDER_SERVICE_URL}/render/{render_id}")
            return resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Render service unavailable: {e}")


class EffectsGenerateRequest(BaseModel):
    job_id: str
    clip_index: int
    input_filename: Optional[str] = None

@app.post("/api/effects/generate")
async def generate_effects_config(
    req: EffectsGenerateRequest,
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    """Generate structured EffectsConfig JSON for Remotion rendering via Gemini AI."""
    final_api_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")

    if not final_api_key:
        raise HTTPException(status_code=400, detail="Missing Gemini API Key (Header)")

    try:
        safe_job_id, output_dir, metadata_path, data, clips, clip_data, _mem_job = _load_clip_action_context(req.job_id, req.clip_index)
        # Resolve input path
        filename = _resolve_action_filename(clip_data, req.clip_index, metadata_path, req.input_filename)
        input_path = os.path.join(output_dir, filename)

        if not os.path.exists(input_path):
            raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")

        def run_effects_generation():
            editor = VideoEditor(api_key=final_api_key)

            # Create safe ASCII filename to avoid encoding issues
            safe_filename = f"temp_effects_{safe_job_id}.mp4"
            safe_input_path = os.path.join(output_dir, safe_filename)
            shutil.copy(input_path, safe_input_path)

            try:
                # Upload video to Gemini
                vid_file = editor.upload_video(safe_input_path)

                # Get video metadata via ffprobe
                probe_cmd = [
                    'ffprobe', '-v', 'error',
                    '-select_streams', 'v:0',
                    '-show_entries', 'stream=width,height,r_frame_rate,duration',
                    '-show_entries', 'format=duration',
                    '-of', 'json',
                    safe_input_path
                ]
                probe_result = subprocess.check_output(probe_cmd).decode().strip()
                probe_data = json.loads(probe_result)

                stream = probe_data.get('streams', [{}])[0]
                width = int(stream.get('width', 1080))
                height = int(stream.get('height', 1920))

                # Parse fps from r_frame_rate (e.g. "30/1")
                r_frame_rate = stream.get('r_frame_rate', '30/1')
                num, den = r_frame_rate.split('/')
                fps = round(int(num) / int(den), 2)

                # Get duration from stream or format
                duration = float(stream.get('duration', 0))
                if duration == 0:
                    duration = float(probe_data.get('format', {}).get('duration', 0))

                # Load transcript from metadata
                transcript = None
                try:
                    meta_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
                    if meta_files:
                        with open(meta_files[0], 'r') as f:
                            data = json.load(f)
                            transcript = data.get('transcript')
                except Exception as e:
                    print(f"⚠️ Could not load transcript for effects config: {e}")

                # Generate effects config
                effects_config = editor.get_effects_config(
                    vid_file, duration, fps=int(fps), width=width, height=height, transcript=transcript
                )

                return effects_config
            finally:
                if os.path.exists(safe_input_path):
                    os.remove(safe_input_path)

        loop = asyncio.get_event_loop()
        effects_config = await loop.run_in_executor(None, run_effects_generation)

        if effects_config is None:
            raise HTTPException(status_code=500, detail="Failed to generate effects config from Gemini")

        return {"effects": effects_config}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Effects Generation Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/subtitle")
async def add_subtitles(req: SubtitleRequest):
    safe_job_id, output_dir, metadata_path, data, clips, clip_data, mem_job = _load_clip_action_context(req.job_id, req.clip_index)
    transcript = data.get('transcript')
    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript not found in metadata. Please process a new video.")
    
    # Video Path
    filename = _resolve_action_filename(clip_data, req.clip_index, metadata_path, req.input_filename)
         
    input_path = os.path.join(output_dir, filename)
    if not os.path.exists(input_path):
        # Try looking for edited version if url implied it?
        # Just fail if not found.
        raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")
        
    # Define outputs
    srt_filename = f"subs_{req.clip_index}_{int(time.time())}.srt"
    srt_path = os.path.join(output_dir, srt_filename)
    
    # Output video
    # We create a new file "subtitled_..."
    output_filename = f"subtitled_{filename}"
    output_path = os.path.join(output_dir, output_filename)
    
    try:
        # 1. Generate SRT
        # Check if this is a dubbed video - if so, transcribe it fresh
        is_dubbed = filename.startswith("translated_")

        if is_dubbed:
            print(f"🎙️ Dubbed video detected, transcribing audio for subtitles...")
            def run_transcribe_srt():
                return generate_srt_from_video(input_path, srt_path)

            loop = asyncio.get_event_loop()
            success = await loop.run_in_executor(None, run_transcribe_srt)
        else:
            success = generate_srt(transcript, clip_data['start'], clip_data['end'], srt_path)

        if not success:
             raise HTTPException(status_code=400, detail="No words found for this clip range.")

        # 2. Burn Subtitles
        # Run in thread pool
        def run_burn():
             burn_subtitles(input_path, srt_path, output_path,
                           alignment=cast(Any, req.position), fontsize=req.font_size,
                           font_name=req.font_name, font_color=req.font_color,
                           border_color=req.border_color, border_width=req.border_width,
                           bg_color=req.bg_color, bg_opacity=req.bg_opacity)
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, run_burn)
        
    except Exception as e:
        print(f"❌ Subtitle Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
        
    # 3. Update Result and Metadata
    # Update InMemory Jobs
    if mem_job and req.clip_index < len(mem_job.get('result', {}).get('clips', [])):
         mem_job['result']['clips'][req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"
    
    # Update Metadata on Disk (Persistence)
    try:
        if req.clip_index < len(clips):
            clips[req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"
            # Update the main data structure
            data['shorts'] = clips
            
            # Write back
            with open(metadata_path, 'w') as f:
                json.dump(data, f, indent=4)
                print(f"✅ Metadata updated with subtitled video for clip {req.clip_index}")
    except Exception as e:
        print(f"⚠️ Failed to update metadata.json: {e}")
        # Non-critical, but good for persistence

    return {
        "success": True,
        "new_video_url": f"/videos/{safe_job_id}/{output_filename}"
    }

class HookRequest(BaseModel):
    job_id: str
    clip_index: int
    text: str
    input_filename: Optional[str] = None
    position: Optional[str] = "top" # top, center, bottom
    size: Optional[str] = "M" # S, M, L


class SelectHookRequest(BaseModel):
    job_id: str
    clip_index: int
    hook_id: str

@app.post("/api/hook")
async def add_hook(req: HookRequest):
    safe_job_id, output_dir, metadata_path, data, clips, clip_data, mem_job = _load_clip_action_context(req.job_id, req.clip_index)
    
    # Video Path
    filename = _resolve_action_filename(clip_data, req.clip_index, metadata_path, req.input_filename)
         
    input_path = os.path.join(output_dir, filename)
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")
        
    # Output video
    output_filename = f"hook_{filename}"
    output_path = os.path.join(output_dir, output_filename)
    
    # Map Size to Scale
    size_map = {"S": 0.8, "M": 1.0, "L": 1.3}
    hook_size = req.size or "M"
    font_scale = size_map.get(hook_size, 1.0)
    hook_position = req.position or "top"
    
    try:
        # Run in thread pool
        def run_hook():
             add_hook_to_video(input_path, req.text, output_path, position=hook_position, font_scale=font_scale)
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, run_hook)
        
    except Exception as e:
        print(f"❌ Hook Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
        
    # Update Persistence (Same logic as subtitles)
    # Update InMemory Jobs
    if mem_job and req.clip_index < len(mem_job.get('result', {}).get('clips', [])):
         mem_job['result']['clips'][req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"
    
    # Update Metadata on Disk
    try:
        if req.clip_index < len(clips):
            clips[req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"
            data['shorts'] = clips
            with open(metadata_path, 'w') as f:
                json.dump(data, f, indent=4)
                print(f"✅ Metadata updated with hook video for clip {req.clip_index}")
    except Exception as e:
        print(f"⚠️ Failed to update metadata.json: {e}")

    return {
        "success": True,
        "new_video_url": f"/videos/{safe_job_id}/{output_filename}"
    }


@app.post("/api/clip/hook/select")
async def select_hook_variant(req: SelectHookRequest):
    safe_job_id, _output_dir, metadata_path, data, clips, clip_data, mem_job = _load_clip_action_context(req.job_id, req.clip_index)
    variants = clip_data.get("hook_variants")
    if not isinstance(variants, list) or not variants:
        raise HTTPException(status_code=422, detail="hook_variants_not_available")
    selected = next((v for v in variants if isinstance(v, dict) and str(v.get("id")) == str(req.hook_id)), None)
    if not selected:
        raise HTTPException(status_code=422, detail="invalid_hook_id")

    clip_data["selected_hook_id"] = str(selected["id"])
    clip_data["viral_hook_text"] = str(selected.get("text") or clip_data.get("viral_hook_text") or "")
    clips[req.clip_index] = clip_data
    data["shorts"] = clips
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)

    if mem_job and mem_job.get("result", {}).get("clips") and req.clip_index < len(mem_job["result"]["clips"]):
        mem_job["result"]["clips"][req.clip_index] = clip_data
        mem_job["last_activity_at"] = time.time()

    return {"success": True, "clip": clip_data, "selected_hook_id": clip_data["selected_hook_id"]}

class TranslateRequest(BaseModel):
    job_id: str
    clip_index: int
    target_language: str
    source_language: Optional[str] = None
    input_filename: Optional[str] = None

@app.get("/api/translate/languages")
async def get_languages():
    """Return supported languages for translation."""
    return {"languages": get_supported_languages()}

@app.post("/api/translate")
async def translate_clip(
    req: TranslateRequest,
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key")
):
    """Translate a video clip to a different language using ElevenLabs dubbing."""
    if not x_elevenlabs_key:
        raise HTTPException(status_code=400, detail="Missing X-ElevenLabs-Key header")

    budget_ok, budget_msg = _can_run_with_budget("elevenlabs")
    if not budget_ok:
        raise HTTPException(status_code=402, detail=budget_msg)

    safe_job_id, output_dir, metadata_path, data, clips, clip_data, mem_job = _load_clip_action_context(req.job_id, req.clip_index)
    clip_duration_sec = max(1.0, float(clip_data.get("end", 0) - clip_data.get("start", 0)))

    # Video Path
    filename = _resolve_action_filename(clip_data, req.clip_index, metadata_path, req.input_filename)

    input_path = os.path.join(output_dir, filename)
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail=f"Video file not found: {input_path}")

    # Output video with language suffix
    base, ext = os.path.splitext(filename)
    output_filename = f"translated_{req.target_language}_{base}{ext}"
    output_path = os.path.join(output_dir, output_filename)

    try:
        # Run translation in thread pool (blocking API calls)
        def run_translate():
            return translate_video(
                video_path=input_path,
                output_path=output_path,
                target_language=req.target_language,
                api_key=x_elevenlabs_key,
                source_language=req.source_language,
            )

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, run_translate)
        est_cost = (clip_duration_sec / 60.0) * ELEVENLABS_COST_PER_MIN_USD
        budget = _record_spend("elevenlabs", est_cost, job_id=safe_job_id, note=f"translate:{req.target_language}")
        if safe_job_id in jobs:
            jobs[safe_job_id]["budget"] = budget

    except Exception as e:
        print(f"❌ Translation Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    # Update InMemory Jobs
    if mem_job and req.clip_index < len(mem_job.get('result', {}).get('clips', [])):
         mem_job['result']['clips'][req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"

    # Update Metadata on Disk
    try:
        if req.clip_index < len(clips):
            clips[req.clip_index]['video_url'] = f"/videos/{safe_job_id}/{output_filename}"
            data['shorts'] = clips
            with open(metadata_path, 'w') as f:
                json.dump(data, f, indent=4)
                print(f"✅ Metadata updated with translated video for clip {req.clip_index}")
    except Exception as e:
        print(f"⚠️ Failed to update metadata.json: {e}")

    return {
        "success": True,
        "new_video_url": f"/videos/{safe_job_id}/{output_filename}"
    }

class SocialPostRequest(BaseModel):
    job_id: str
    clip_index: int
    api_key: str
    user_id: str
    platforms: List[str] # ["tiktok", "instagram", "youtube"]
    # Optional overrides if frontend wants to edit them
    title: Optional[str] = None
    description: Optional[str] = None
    scheduled_date: Optional[str] = None # ISO-8601 string
    timezone: Optional[str] = "UTC"

import httpx


class BatchApproveRequest(BaseModel):
    job_id: str
    clip_ids: List[str]
    approved: bool = True


class BatchSubtitleRequest(BaseModel):
    job_id: str
    clip_ids: List[str]
    preset: str = "default"


class BatchHookRequest(BaseModel):
    job_id: str
    clip_ids: List[str]
    preset: str = "default"


class BatchPublishRequest(BaseModel):
    job_id: str
    clip_ids: List[str]
    api_key: str
    user_id: str
    platforms: List[str]
    schedule_at: Optional[str] = None
    idempotency_key: Optional[str] = None


class RerankRequest(BaseModel):
    clip_mode: Optional[str] = None
    min_score: Optional[float] = None


class PlatformPackagesGenerateRequest(BaseModel):
    job_id: str
    clip_ids: List[str]
    platforms: List[str] = ["tiktok", "instagram", "youtube"]
    force_regenerate: bool = False


class PlatformPackagesUpdateRequest(BaseModel):
    job_id: str
    clip_id: str
    platform: str
    package: Dict[str, Any]


_BATCH_SUBTITLE_PRESETS: Dict[str, Dict[str, Any]] = {
    "default": {
        "position": "bottom",
        "font_size": 16,
        "font_name": "Verdana",
        "font_color": "#FFFFFF",
        "border_color": "#000000",
        "border_width": 2,
        "bg_color": "#000000",
        "bg_opacity": 0.0,
    },
    "bold": {
        "position": "bottom",
        "font_size": 20,
        "font_name": "Arial",
        "font_color": "#FFFFFF",
        "border_color": "#000000",
        "border_width": 3,
        "bg_color": "#000000",
        "bg_opacity": 0.2,
    },
}

_BATCH_HOOK_PRESETS: Dict[str, Dict[str, Any]] = {
    "default": {"text": "HOOK", "position": "top", "size": "M"},
    "bold": {"text": "HOOK", "position": "top", "size": "L"},
}

_SUPPORTED_BATCH_PLATFORMS = {"tiktok", "instagram", "youtube"}


def _resolve_rerank_clip_config(override_mode: Optional[str]) -> ClipCountConfig:
    cfg = resolve_clip_count_config(os.environ)
    mode = str(override_mode or cfg.mode).strip().lower()
    if mode not in ("quality_first", "balanced", "volume"):
        mode = cfg.mode
    return ClipCountConfig(min_per_job=cfg.min_per_job, max_per_job=min(cfg.max_per_job, 4), mode=mode)


def _sort_and_rerank_clips(
    clips: List[Dict[str, Any]],
    duration_sec: float,
    override_mode: Optional[str] = None,
    override_min_score: Optional[float] = None,
) -> Dict[str, Any]:
    normalized = []
    for clip in clips:
        if not isinstance(clip, dict):
            continue
        item = normalize_clip_scoring(clip)
        item = ensure_hook_variants(item)
        normalized.append(item)

    cfg = _resolve_rerank_clip_config(override_mode)
    selected, _target = select_dynamic_clips(normalized, cfg, video_duration_sec=duration_sec)
    threshold_cfg = resolve_clip_score_threshold_config(os.environ)
    min_score = threshold_cfg.min_score_to_surface
    if isinstance(override_min_score, (int, float)):
        min_score = max(0.0, min(100.0, float(override_min_score)))
    threshold_cfg = type(threshold_cfg)(
        min_score_to_surface=min_score,
        hard_reject_below=threshold_cfg.hard_reject_below,
    )
    surfaced, fallback = split_clips_by_score_threshold(selected, threshold_cfg)
    surfaced_sorted = sorted(surfaced, key=clip_rank_score, reverse=True)[:4]
    fallback_sorted = sorted(fallback, key=clip_rank_score, reverse=True)
    return {
        "surfaced": surfaced_sorted,
        "fallback": fallback_sorted,
        "config": {
            "clip_mode": cfg.mode,
            "min_score_to_surface": threshold_cfg.min_score_to_surface,
            "hard_reject_below": threshold_cfg.hard_reject_below,
            "max_clip_per_job": 4,
        },
    }


def _normalize_clip_ids(raw_clip_ids: Any) -> List[str]:
    if not isinstance(raw_clip_ids, list):
        raise HTTPException(status_code=422, detail="clip_ids harus berupa list")
    deduped: List[str] = []
    seen = set()
    for raw in raw_clip_ids:
        clip_id = str(raw or "").strip()
        if not clip_id or clip_id in seen:
            continue
        seen.add(clip_id)
        deduped.append(clip_id)
    if not deduped:
        raise HTTPException(status_code=422, detail="clip_ids wajib diisi")
    return deduped


def _clip_index_from_clip_id(clip_id: str) -> Optional[int]:
    value = str(clip_id or "").strip().lower()
    if value.startswith("clip_"):
        value = value[5:]
    if value.isdigit():
        idx = int(value)
        if idx > 0:
            idx -= 1
        return idx
    return None


def _safe_error_reason(exc: Exception) -> str:
    if isinstance(exc, HTTPException):
        detail = exc.detail
        if isinstance(detail, dict):
            return str(detail.get("message") or detail.get("error") or "request_failed")
        return str(detail)
    return str(exc) or exc.__class__.__name__


def _append_batch_history(data: Dict[str, Any], entry: Dict[str, Any]) -> None:
    history = data.get("batch_action_history")
    if not isinstance(history, list):
        history = []
    history.append(entry)
    data["batch_action_history"] = history


def _batch_summary(results: List[Dict[str, Any]]) -> Dict[str, int]:
    summary = {"success": 0, "failed": 0, "skipped": 0}
    for item in results:
        status = str(item.get("status") or "").lower()
        if status in summary:
            summary[status] += 1
        else:
            summary["skipped"] += 1
    return summary


def _load_batch_context(job_id: str):
    safe_job_id = os.path.basename(job_id or "")
    if safe_job_id != (job_id or ""):
        raise HTTPException(status_code=400, detail="Invalid job_id")
    output_dir = os.path.join(OUTPUT_DIR, safe_job_id)
    if not os.path.isdir(output_dir):
        raise HTTPException(status_code=404, detail="Job output folder not found")
    metadata_path = _pick_latest_metadata_path(output_dir)
    with open(metadata_path, "r") as f:
        data = json.load(f)
    clips = data.get("shorts", [])
    if not isinstance(clips, list):
        clips = []
    mem_job = jobs.get(safe_job_id)
    return safe_job_id, output_dir, metadata_path, data, clips, mem_job


def _resolve_batch_clip_indexes(clips: List[Dict[str, Any]], clip_ids: List[str]):
    resolved: List[Tuple[str, int]] = []
    not_found: List[str] = []
    for clip_id in clip_ids:
        clip_index = _clip_index_from_clip_id(clip_id)
        if clip_index is None or clip_index < 0 or clip_index >= len(clips):
            not_found.append(clip_id)
            continue
        resolved.append((clip_id, clip_index))
    return resolved, not_found


def _normalize_platform_list(platforms: List[str], allowed: set[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for raw in platforms or []:
        name = str(raw or "").strip().lower()
        if not name or name in seen:
            continue
        seen.add(name)
        if name in allowed:
            out.append(name)
    return out


def _merge_caption_and_hashtags(caption: str, hashtags: List[str]) -> str:
    clean_caption = str(caption or "").strip()
    tags = [str(t or "").strip() for t in hashtags or [] if str(t or "").strip()]
    if not tags:
        return clean_caption
    suffix = " ".join(tags)
    if not clean_caption:
        return suffix
    if suffix.lower() in clean_caption.lower():
        return clean_caption
    return f"{clean_caption} {suffix}".strip()


def _generate_ai_platform_package_payload(clip: Dict[str, Any], platforms: List[str]) -> Optional[Dict[str, Dict[str, Any]]]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        prompt = build_platform_package_prompt(clip, platforms)
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=model_name, contents=prompt)
        packages = parse_ai_platform_packages(str(getattr(response, "text", "") or ""))
        return packages or None
    except Exception as exc:
        print(f"⚠️ Platform package AI generation skipped: {exc}")
        return None


@app.get("/api/qa/{job_id}/{clip_index}")
async def qa_clip_before_publish(job_id: str, clip_index: int):
    job = jobs.get(job_id)

    # External-worker mode may keep the latest result only on disk/status cache
    # after backend restarts. Build a lightweight job-like object from those sources.
    if not job or 'result' not in job or 'clips' not in (job.get('result') or {}):
        ext = _read_external_status(job_id) if EXTERNAL_WORKER_ENABLED else None
        ext_result = ext.get("result") if isinstance(ext, dict) else None
        if isinstance(ext_result, dict) and isinstance(ext_result.get("clips"), list):
            job = {"result": ext_result}
        else:
            draft = _read_draft_from_disk(job_id)
            if draft:
                job = {
                    "result": {
                        "clips": draft.get("clips") or [],
                        "cost_analysis": draft.get("cost_analysis"),
                    }
                }

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if 'result' not in job or 'clips' not in (job.get('result') or {}):
        raise HTTPException(status_code=400, detail="Job result not available")
    if clip_index < 0 or clip_index >= len(job['result']['clips']):
        raise HTTPException(status_code=404, detail="Clip not found")

    clip = job['result']['clips'][clip_index]
    filename = clip['video_url'].split('/')[-1]
    file_path = os.path.join(OUTPUT_DIR, job_id, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"Video file not found: {file_path}")

    transcript = None
    try:
        meta_files = glob.glob(os.path.join(OUTPUT_DIR, job_id, "*_metadata.json"))
        if meta_files:
            with open(meta_files[0], "r") as f:
                m = json.load(f)
                transcript = m.get("transcript")
    except Exception:
        transcript = None

    qa_result = run_publish_qa(file_path=file_path, clip_data=clip, transcript=transcript)

    # Persist latest QA snapshot so frontend can render instantly after hard refresh.
    try:
        meta_files = glob.glob(os.path.join(OUTPUT_DIR, job_id, "*_metadata.json"))
        if meta_files:
            metadata_path = meta_files[0]
            with open(metadata_path, "r") as f:
                metadata = json.load(f)
            shorts = metadata.get("shorts", [])
            if 0 <= clip_index < len(shorts) and isinstance(shorts[clip_index], dict):
                shorts[clip_index]["qa_last"] = qa_result
                metadata["shorts"] = shorts
                with open(metadata_path, "w") as f:
                    json.dump(metadata, f, indent=4)
    except Exception as e:
        print(f"⚠️ Failed persisting qa_last for {job_id} clip {clip_index}: {e}")

    try:
        mem_job = jobs.get(job_id)
        if mem_job and mem_job.get("result", {}).get("clips") and 0 <= clip_index < len(mem_job["result"]["clips"]):
            mem_job["result"]["clips"][clip_index]["qa_last"] = qa_result
            mem_job["last_activity_at"] = time.time()
    except Exception as e:
        print(f"⚠️ Failed updating in-memory qa_last for {job_id} clip {clip_index}: {e}")

    return qa_result

@app.post("/api/social/post")
async def post_to_socials(req: SocialPostRequest):
    try:
        _safe_job_id, output_dir, metadata_path, data, clips, clip, mem_job = _load_clip_action_context(req.job_id, req.clip_index)
        # Video URL is relative /videos/..., we need absolute file path
        # clip['video_url'] is like "/videos/{job_id}/{filename}"
        # We constructed it as: f"/videos/{job_id}/{clip_filename}"
        # And file is at f"{OUTPUT_DIR}/{job_id}/{clip_filename}"
        
        filename = clip['video_url'].split('/')[-1]
        file_path = os.path.join(output_dir, filename)
        
        if not os.path.exists(file_path):
             raise HTTPException(status_code=404, detail=f"Video file not found: {file_path}")

        quality_cfg = resolve_quality_gate_config(os.environ)
        qa_v2_result = evaluate_quality_gate_v2(clip, quality_cfg)
        quality_by_platform = clip.get("quality_gate_v2_by_platform")
        if not isinstance(quality_by_platform, dict):
            quality_by_platform = {}
        for platform in req.platforms:
            quality_by_platform[str(platform)] = {
                "last_run_at": datetime.now(timezone.utc).isoformat(),
                "status": qa_v2_result.get("status"),
                "summary": qa_v2_result.get("summary"),
                "checks": qa_v2_result.get("checks"),
                "platform": str(platform),
                "action": "publish",
            }
        clip["quality_gate_v2_by_platform"] = quality_by_platform
        data["shorts"] = clips

        if qa_v2_result.get("status") == "blocked":
            data_history = data.get("batch_action_history")
            if not isinstance(data_history, list):
                data_history = []
            data_history.append(
                {
                    "action_type": "publish_quality_gate_blocked",
                    "clip_id": f"clip_{req.clip_index + 1}",
                    "status": "failed",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "platforms": req.platforms,
                    "error_reason": "quality_gate_v2_blocked",
                    "quality_gate_v2": qa_v2_result,
                }
            )
            data["batch_action_history"] = data_history
            with open(metadata_path, "w") as f:
                json.dump(data, f, indent=4)
            if mem_job and mem_job.get("result", {}).get("clips") and req.clip_index < len(mem_job["result"]["clips"]):
                mem_job["result"]["clips"][req.clip_index]["quality_gate_v2_by_platform"] = quality_by_platform
                mem_job["last_activity_at"] = time.time()
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Publish blocked by Quality Gate v2",
                    "quality_gate_v2": qa_v2_result,
                    "qa_status": "blocked",
                },
            )

        if PUBLISH_QA_ENABLED:
            transcript = None
            try:
                meta_files = glob.glob(os.path.join(output_dir, "*_metadata.json"))
                if meta_files:
                    with open(meta_files[0], "r") as f:
                        m = json.load(f)
                        transcript = m.get("transcript")
            except Exception:
                transcript = None
            qa = run_publish_qa(file_path=file_path, clip_data=clip, transcript=transcript)
            if not qa["pass"]:
                raise HTTPException(status_code=422, detail={"message": "Publish blocked by QA gate", "qa": qa})

        # Construct parameters for Upload-Post API
        # Fallbacks + platform package (additive, non-breaking)
        final_title = req.title or clip.get('title', 'Viral Short')
        final_description = req.description or clip.get('video_description_for_instagram') or clip.get('video_description_for_tiktok') or "Check this out!"
        platform_packages = clip.get("platform_packages") if isinstance(clip.get("platform_packages"), dict) else {}
        
        # Prepare form data
        url = "https://api.upload-post.com/api/upload"
        headers = {
            "Authorization": f"Apikey {req.api_key}"
        }
        
        # Prepare data as dict (httpx handles lists for multiple values)
        data_payload = {
            "user": req.user_id,
            "title": final_title,
            "platform[]": req.platforms, # Pass list directly
            "async_upload": "true"  # Enable async upload
        }

        # Add scheduling if present
        if req.scheduled_date:
            data_payload["scheduled_date"] = req.scheduled_date
            if req.timezone:
                data_payload["timezone"] = req.timezone
        
        # Add Platform specifics
        if "tiktok" in req.platforms:
             p = platform_packages.get("tiktok") if isinstance(platform_packages.get("tiktok"), dict) else {}
             data_payload["tiktok_title"] = _merge_caption_and_hashtags(
                 p.get("caption", final_description),
                 p.get("hashtags", []),
             )
             
        if "instagram" in req.platforms:
             p = platform_packages.get("instagram") if isinstance(platform_packages.get("instagram"), dict) else {}
             data_payload["instagram_title"] = _merge_caption_and_hashtags(
                 p.get("caption", final_description),
                 p.get("hashtags", []),
             )
             data_payload["media_type"] = "REELS"

        if "youtube" in req.platforms:
             p = platform_packages.get("youtube") if isinstance(platform_packages.get("youtube"), dict) else {}
             yt_title = req.title or p.get("title") or clip.get('video_title_for_youtube_short', final_title)
             yt_desc = _merge_caption_and_hashtags(
                 p.get("caption", final_description),
                 p.get("hashtags", []),
             )
             data_payload["youtube_title"] = yt_title
             data_payload["youtube_description"] = yt_desc
             data_payload["privacyStatus"] = "public"

        # Send File
        # httpx AsyncClient requires async file reading or bytes. 
        # Since we have MAX_FILE_SIZE_MB, reading into memory is safe-ish.
        with open(file_path, "rb") as f:
            file_content = f.read()
            
        files = {
            "video": (filename, file_content, "video/mp4")
        }

        # Switch to synchronous Client to avoid "sync request with AsyncClient" error with multipart/files
        with httpx.Client(timeout=120.0) as client:
            print(f"📡 Sending to Upload-Post for platforms: {req.platforms}")
            response = client.post(url, headers=headers, data=data_payload, files=files)
            
        if response.status_code not in [200, 201, 202]: # Added 201
             print(f"❌ Upload-Post Error: {response.text}")
             raise HTTPException(status_code=response.status_code, detail=f"Vendor API Error: {response.text}")

        response_json = response.json()
        response_json["qa_status"] = str(qa_v2_result.get("status") or "passed")
        response_json["quality_gate_v2"] = qa_v2_result
        with open(metadata_path, "w") as f:
            json.dump(data, f, indent=4)
        if mem_job and mem_job.get("result", {}).get("clips") and req.clip_index < len(mem_job["result"]["clips"]):
            mem_job["result"]["clips"][req.clip_index]["quality_gate_v2_by_platform"] = quality_by_platform
            mem_job["last_activity_at"] = time.time()
        return response_json

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Social Post Exception: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/batch/approve")
async def batch_approve(req: BatchApproveRequest):
    clip_ids = _normalize_clip_ids(req.clip_ids)
    safe_job_id, _output_dir, metadata_path, data, clips, mem_job = _load_batch_context(req.job_id)
    resolved, not_found = _resolve_batch_clip_indexes(clips, clip_ids)

    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, Any]] = []

    for clip_id, clip_index in resolved:
        clip = clips[clip_index]
        clip["approved"] = bool(req.approved)
        clip["approved_at"] = now_iso
        _append_batch_history(
            data,
            {
                "action_type": "approve",
                "clip_id": clip_id,
                "status": "success",
                "timestamp": now_iso,
                "approved": bool(req.approved),
            },
        )
        results.append({"clip_id": clip_id, "status": "success", "reason": None})

    for clip_id in not_found:
        _append_batch_history(
            data,
            {
                "action_type": "approve",
                "clip_id": clip_id,
                "status": "failed",
                "timestamp": now_iso,
                "approved": bool(req.approved),
                "error_reason": "clip_not_found",
            },
        )
        results.append({"clip_id": clip_id, "status": "failed", "reason": "clip_not_found"})

    data["shorts"] = clips
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)

    if mem_job and isinstance(mem_job.get("result", {}).get("clips"), list):
        mem_clips = mem_job["result"]["clips"]
        for _clip_id, clip_index in resolved:
            if 0 <= clip_index < len(mem_clips):
                mem_clips[clip_index]["approved"] = bool(req.approved)
                mem_clips[clip_index]["approved_at"] = now_iso
        mem_job["last_activity_at"] = time.time()

    return {
        "job_id": safe_job_id,
        "action": "approve",
        "summary": _batch_summary(results),
        "results": results,
    }


@app.post("/api/platform-packages/generate")
async def generate_platform_packages(req: PlatformPackagesGenerateRequest):
    clip_ids = _normalize_clip_ids(req.clip_ids)
    platforms = _normalize_platform_list(req.platforms, set(SUPPORTED_PACKAGE_PLATFORMS))
    if not platforms:
        raise HTTPException(status_code=422, detail="platforms wajib diisi")
    safe_job_id, _output_dir, metadata_path, data, clips, _mem_job = _load_batch_context(req.job_id)
    resolved, not_found = _resolve_batch_clip_indexes(clips, clip_ids)
    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, Any]] = []

    for clip_id, clip_index in resolved:
        clip = clips[clip_index]
        existing = clip.get("platform_packages") if isinstance(clip.get("platform_packages"), dict) else {}
        generated = dict(existing)
        status = "success"
        platforms_to_generate: List[str] = []
        for platform in platforms:
            if (not req.force_regenerate) and isinstance(existing.get(platform), dict):
                continue
            platforms_to_generate.append(platform)
        ai_payload = _generate_ai_platform_package_payload(clip, platforms_to_generate) if platforms_to_generate else None
        for platform in platforms_to_generate:
            produced = generate_platform_packages_for_clip(clip, [platform], ai_result=ai_payload)
            generated[platform] = produced[platform]
        clip["platform_packages"] = generated
        _append_batch_history(
            data,
            {
                "action_type": "platform_package_generate",
                "clip_id": clip_id,
                "status": status,
                "timestamp": now_iso,
                "platforms": platforms,
                "force_regenerate": bool(req.force_regenerate),
                "source": "ai" if ai_payload else "static_fallback",
            },
        )
        results.append(
            {
                "clip_id": clip_id,
                "status": status,
                "reason": None,
                "platforms": {p: generated.get(p) for p in platforms},
            }
        )

    for clip_id in not_found:
        results.append({"clip_id": clip_id, "status": "failed", "reason": "clip_not_found", "platforms": {}})
        _append_batch_history(
            data,
            {
                "action_type": "platform_package_generate",
                "clip_id": clip_id,
                "status": "failed",
                "timestamp": now_iso,
                "platforms": platforms,
                "error_reason": "clip_not_found",
            },
        )

    data["shorts"] = clips
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)
    return {"job_id": safe_job_id, "action": "platform_packages_generate", "summary": _batch_summary(results), "results": results}


@app.post("/api/platform-packages/update")
async def update_platform_package(req: PlatformPackagesUpdateRequest):
    safe_job_id, _output_dir, metadata_path, data, clips, mem_job = _load_batch_context(req.job_id)
    platform = str(req.platform or "").strip().lower()
    if platform not in SUPPORTED_PACKAGE_PLATFORMS:
        raise HTTPException(status_code=422, detail="platform tidak valid")
    clip_index = _clip_index_from_clip_id(req.clip_id)
    if clip_index is None or clip_index < 0 or clip_index >= len(clips):
        raise HTTPException(status_code=404, detail="clip tidak ditemukan")
    clip = clips[clip_index]
    normalized = normalize_platform_package(platform, req.package or {}, clip)
    normalized["source"] = "manual"

    packages = clip.get("platform_packages") if isinstance(clip.get("platform_packages"), dict) else {}
    packages[platform] = normalized
    clip["platform_packages"] = packages
    data["shorts"] = clips
    _append_batch_history(
        data,
        {
            "action_type": "platform_package_update",
            "clip_id": req.clip_id,
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "platform": platform,
        },
    )
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)
    if mem_job and isinstance(mem_job.get("result", {}).get("clips"), list) and clip_index < len(mem_job["result"]["clips"]):
        mem_job["result"]["clips"][clip_index]["platform_packages"] = packages
        mem_job["last_activity_at"] = time.time()

    return {"job_id": safe_job_id, "clip_id": req.clip_id, "platform": platform, "package": normalized}


@app.get("/api/platform-packages/{job_id}/{clip_id}")
async def get_platform_packages(job_id: str, clip_id: str):
    _safe_job_id, _output_dir, _metadata_path, _data, clips, _mem_job = _load_batch_context(job_id)
    clip_index = _clip_index_from_clip_id(clip_id)
    if clip_index is None or clip_index < 0 or clip_index >= len(clips):
        raise HTTPException(status_code=404, detail="clip tidak ditemukan")
    clip = clips[clip_index]
    packages = clip.get("platform_packages") if isinstance(clip.get("platform_packages"), dict) else {}
    return {"job_id": job_id, "clip_id": clip_id, "platform_packages": packages}


@app.post("/api/batch/subtitle")
async def batch_subtitle(req: BatchSubtitleRequest):
    clip_ids = _normalize_clip_ids(req.clip_ids)
    preset = str(req.preset or "default").strip().lower()
    if preset not in _BATCH_SUBTITLE_PRESETS:
        raise HTTPException(status_code=422, detail="preset subtitle tidak valid")
    safe_job_id, _output_dir, metadata_path, data, clips, _mem_job = _load_batch_context(req.job_id)
    resolved, not_found = _resolve_batch_clip_indexes(clips, clip_ids)
    preset_config = _BATCH_SUBTITLE_PRESETS[preset]
    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, Any]] = []

    for clip_id, clip_index in resolved:
        try:
            subtitle_req = SubtitleRequest(
                job_id=safe_job_id,
                clip_index=clip_index,
                **preset_config,
            )
            await add_subtitles(subtitle_req)
            results.append({"clip_id": clip_id, "status": "success", "reason": None})
            _append_batch_history(
                data,
                {
                    "action_type": "subtitle",
                    "clip_id": clip_id,
                    "status": "success",
                    "timestamp": now_iso,
                    "preset": preset,
                },
            )
        except Exception as exc:
            reason = _safe_error_reason(exc)
            results.append({"clip_id": clip_id, "status": "failed", "reason": reason})
            _append_batch_history(
                data,
                {
                    "action_type": "subtitle",
                    "clip_id": clip_id,
                    "status": "failed",
                    "timestamp": now_iso,
                    "preset": preset,
                    "error_reason": reason,
                },
            )

    for clip_id in not_found:
        results.append({"clip_id": clip_id, "status": "failed", "reason": "clip_not_found"})
        _append_batch_history(
            data,
            {
                "action_type": "subtitle",
                "clip_id": clip_id,
                "status": "failed",
                "timestamp": now_iso,
                "preset": preset,
                "error_reason": "clip_not_found",
            },
        )

    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)
    return {"job_id": safe_job_id, "action": "subtitle", "summary": _batch_summary(results), "results": results}


@app.post("/api/batch/hook")
async def batch_hook(req: BatchHookRequest):
    clip_ids = _normalize_clip_ids(req.clip_ids)
    preset = str(req.preset or "default").strip().lower()
    if preset not in _BATCH_HOOK_PRESETS:
        raise HTTPException(status_code=422, detail="preset hook tidak valid")
    safe_job_id, _output_dir, metadata_path, data, clips, _mem_job = _load_batch_context(req.job_id)
    resolved, not_found = _resolve_batch_clip_indexes(clips, clip_ids)
    preset_config = _BATCH_HOOK_PRESETS[preset]
    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, Any]] = []

    for clip_id, clip_index in resolved:
        try:
            hook_req = HookRequest(
                job_id=safe_job_id,
                clip_index=clip_index,
                **preset_config,
            )
            await add_hook(hook_req)
            results.append({"clip_id": clip_id, "status": "success", "reason": None})
            _append_batch_history(
                data,
                {
                    "action_type": "hook",
                    "clip_id": clip_id,
                    "status": "success",
                    "timestamp": now_iso,
                    "preset": preset,
                },
            )
        except Exception as exc:
            reason = _safe_error_reason(exc)
            results.append({"clip_id": clip_id, "status": "failed", "reason": reason})
            _append_batch_history(
                data,
                {
                    "action_type": "hook",
                    "clip_id": clip_id,
                    "status": "failed",
                    "timestamp": now_iso,
                    "preset": preset,
                    "error_reason": reason,
                },
            )

    for clip_id in not_found:
        results.append({"clip_id": clip_id, "status": "failed", "reason": "clip_not_found"})
        _append_batch_history(
            data,
            {
                "action_type": "hook",
                "clip_id": clip_id,
                "status": "failed",
                "timestamp": now_iso,
                "preset": preset,
                "error_reason": "clip_not_found",
            },
        )

    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)
    return {"job_id": safe_job_id, "action": "hook", "summary": _batch_summary(results), "results": results}


@app.post("/api/batch/publish")
async def batch_publish(req: BatchPublishRequest):
    clip_ids = _normalize_clip_ids(req.clip_ids)
    if not req.api_key or not str(req.api_key).strip():
        raise HTTPException(status_code=422, detail="api_key wajib")
    if not req.user_id or not str(req.user_id).strip():
        raise HTTPException(status_code=422, detail="user_id wajib")
    normalized_platforms = []
    for p in req.platforms or []:
        name = str(p or "").strip().lower()
        if not name:
            continue
        normalized_platforms.append(name)
    normalized_platforms = list(dict.fromkeys(normalized_platforms))
    if not normalized_platforms:
        raise HTTPException(status_code=422, detail="platforms wajib diisi")
    invalid_platforms = [p for p in normalized_platforms if p not in _SUPPORTED_BATCH_PLATFORMS]
    if invalid_platforms:
        raise HTTPException(status_code=422, detail=f"platform tidak valid: {','.join(invalid_platforms)}")

    scheduled_date = None
    timezone_name = "UTC"
    if req.schedule_at:
        raw_dt = str(req.schedule_at).strip()
        try:
            parsed = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
            scheduled_date = parsed.isoformat()
            timezone_name = str(parsed.tzinfo or "UTC")
        except Exception as exc:
            raise HTTPException(status_code=422, detail="schedule_at harus format ISO-8601") from exc

    safe_job_id, _output_dir, metadata_path, data, clips, _mem_job = _load_batch_context(req.job_id)
    resolved, not_found = _resolve_batch_clip_indexes(clips, clip_ids)
    now_iso = datetime.now(timezone.utc).isoformat()
    results: List[Dict[str, Any]] = []

    for clip_id, clip_index in resolved:
        clip = clips[clip_index]
        clip_publish_state = clip.get("publish_status")
        if not isinstance(clip_publish_state, dict):
            clip_publish_state = {}
            clip["publish_status"] = clip_publish_state

        result_platforms = []
        publish_payload_platforms = []
        for platform in normalized_platforms:
            state = clip_publish_state.get(platform) or {}
            existing_status = str(state.get("status") or "").lower()
            is_scheduled = bool(scheduled_date)
            if is_scheduled and existing_status == "scheduled":
                result_platforms.append({"platform": platform, "status": "already_scheduled", "reason": None})
                continue
            if (not is_scheduled) and existing_status == "published":
                result_platforms.append({"platform": platform, "status": "already_published", "reason": None})
                continue
            publish_payload_platforms.append(platform)

        if not publish_payload_platforms:
            results.append(
                {
                    "clip_id": clip_id,
                    "status": "skipped",
                    "reason": "already_published_or_scheduled",
                    "platforms": result_platforms,
                }
            )
            _append_batch_history(
                data,
                {
                    "action_type": "publish",
                    "clip_id": clip_id,
                    "status": "skipped",
                    "timestamp": now_iso,
                    "platforms": normalized_platforms,
                    "error_reason": "already_published_or_scheduled",
                },
            )
            continue

        try:
            post_req = SocialPostRequest(
                job_id=safe_job_id,
                clip_index=clip_index,
                api_key=req.api_key.strip(),
                user_id=req.user_id.strip(),
                platforms=publish_payload_platforms,
                scheduled_date=scheduled_date,
                timezone=timezone_name,
            )
            await post_to_socials(post_req)
            for platform in publish_payload_platforms:
                new_status = "scheduled" if scheduled_date else "published"
                clip_publish_state[platform] = {
                    "status": new_status,
                    "updated_at": now_iso,
                    "idempotency_key": req.idempotency_key,
                }
                result_platforms.append({"platform": platform, "status": new_status, "reason": None})
            qa_status = "passed"
            for platform in publish_payload_platforms:
                platform_qg = (clip.get("quality_gate_v2_by_platform") or {}).get(platform) if isinstance(clip.get("quality_gate_v2_by_platform"), dict) else None
                status_value = str((platform_qg or {}).get("status") or "").lower()
                if status_value == "warning":
                    qa_status = "warning"
            results.append({"clip_id": clip_id, "status": "success", "reason": None, "qa_status": qa_status, "platforms": result_platforms})
            _append_batch_history(
                data,
                {
                    "action_type": "publish",
                    "clip_id": clip_id,
                    "status": "success",
                    "timestamp": now_iso,
                    "platforms": publish_payload_platforms,
                    "schedule_at": scheduled_date,
                },
            )
        except Exception as exc:
            reason = _safe_error_reason(exc)
            qa_status = None
            if "Quality Gate v2" in reason or "quality_gate_v2" in reason:
                qa_status = "blocked"
                for platform in publish_payload_platforms:
                    clip_publish_state[platform] = {
                        "status": "blocked",
                        "updated_at": now_iso,
                        "idempotency_key": req.idempotency_key,
                        "reason": "quality_gate_v2_blocked",
                    }
            results.append({"clip_id": clip_id, "status": "failed", "reason": reason, "qa_status": qa_status, "platforms": result_platforms})
            _append_batch_history(
                data,
                {
                    "action_type": "publish",
                    "clip_id": clip_id,
                    "status": "failed",
                    "timestamp": now_iso,
                    "platforms": publish_payload_platforms,
                    "schedule_at": scheduled_date,
                    "error_reason": reason,
                },
            )

    for clip_id in not_found:
        results.append({"clip_id": clip_id, "status": "failed", "reason": "clip_not_found", "platforms": []})
        _append_batch_history(
            data,
            {
                "action_type": "publish",
                "clip_id": clip_id,
                "status": "failed",
                "timestamp": now_iso,
                "platforms": normalized_platforms,
                "schedule_at": scheduled_date,
                "error_reason": "clip_not_found",
            },
        )

    data["shorts"] = clips
    with open(metadata_path, "w") as f:
        json.dump(data, f, indent=4)
    return {"job_id": safe_job_id, "action": "publish", "summary": _batch_summary(results), "results": results}

@app.get("/api/social/user")
async def get_social_user(api_key: str = Header(..., alias="X-Upload-Post-Key")):
    """Proxy to fetch user ID from Upload-Post"""
    if not api_key:
         raise HTTPException(status_code=400, detail="Missing X-Upload-Post-Key header")
         
    url = "https://api.upload-post.com/api/uploadposts/users"
    print(f"🔍 Fetching User ID from: {url}")
    headers = {"Authorization": f"Apikey {api_key}"}
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                print(f"❌ Upload-Post User Fetch Error: {resp.text}")
                raise HTTPException(status_code=resp.status_code, detail=f"Failed to fetch user: {resp.text}")
            
            data = resp.json()
            print(f"🔍 Upload-Post User Response: {data}")
            
            user_id = None
            # The structure is {'success': True, 'profiles': [{'username': '...'}, ...]}
            profiles_list = []
            if isinstance(data, dict):
                 raw_profiles = data.get('profiles', [])
                 if isinstance(raw_profiles, list):
                     for p in raw_profiles:
                         username = p.get('username')
                         if username:
                             # Determine connected platforms
                             socials = p.get('social_accounts', {})
                             connected = []
                             # Check typical platforms
                             for platform in ['tiktok', 'instagram', 'youtube']:
                                 account_info = socials.get(platform)
                                 # If it's a dict and typically has data, or just not empty string
                                 if isinstance(account_info, dict):
                                     connected.append(platform)
                             
                             profiles_list.append({
                                 "username": username,
                                 "connected": connected
                             })
            
            if not profiles_list:
                # Fallback if no profiles found
                return {"profiles": [], "error": "No profiles found"}
                
            return {"profiles": profiles_list}
            
            
        except Exception as e:
             raise HTTPException(status_code=500, detail=str(e))

# --- Thumbnail Studio Endpoints ---

@app.post("/api/thumbnail/upload")
async def thumbnail_upload(
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
):
    """Upload video and start background Whisper transcription immediately."""
    if not url and not file:
        raise HTTPException(status_code=400, detail="Must provide URL or File")

    session_id = str(uuid.uuid4())
    transcript_event = asyncio.Event()

    # Save file if uploaded directly
    video_path = None
    if file:
        video_path = os.path.join(UPLOAD_DIR, f"thumb_{session_id}_{file.filename}")
        with open(video_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)

    # Initialize session
    thumbnail_sessions[session_id] = {
        "created_at": time.time(),
        "video_path": video_path,
        "transcript_event": transcript_event,
        "transcript_ready": False,
        "transcript": None,
        "transcript_segments": [],
        "video_duration": 0,
        "language": "en",
        "context": "",
        "titles": [],
        "conversation": [],
        "_url": url,  # Store URL for deferred download
    }

    async def run_background_whisper():
        try:
            vpath = video_path
            # Download YouTube video if URL was provided
            if not vpath and url:
                from main import download_youtube_video
                loop = asyncio.get_event_loop()
                vpath, _ = await loop.run_in_executor(None, download_youtube_video, url, UPLOAD_DIR)
                thumbnail_sessions[session_id]["video_path"] = vpath

            from main import transcribe_video
            loop = asyncio.get_event_loop()
            transcript = await loop.run_in_executor(None, transcribe_video, vpath)
            segments = transcript.get("segments", [])
            duration = segments[-1]["end"] if segments else 0

            thumbnail_sessions[session_id].update({
                "transcript_ready": True,
                "transcript": transcript,
                "transcript_segments": segments,
                "video_duration": duration,
                "language": transcript.get("language", "en"),
            })
            print(f"✅ [Thumbnail] Background Whisper complete for session {session_id}")
        except Exception as e:
            print(f"❌ [Thumbnail] Background Whisper failed: {e}")
            thumbnail_sessions[session_id]["transcript_error"] = str(e)
        finally:
            transcript_event.set()

    asyncio.create_task(run_background_whisper())

    return {"session_id": session_id}


@app.post("/api/thumbnail/analyze")
async def thumbnail_analyze(
    request: Request,
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    """Analyze a video and suggest viral YouTube titles."""
    api_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing X-Gemini-Key header")

    pre_transcript = None

    # Check for pre-existing session with background Whisper
    if session_id and session_id in thumbnail_sessions:
        session = thumbnail_sessions[session_id]

        # Wait for background Whisper to complete
        transcript_event = session.get("transcript_event")
        if transcript_event:
            print(f"⏳ [Thumbnail] Waiting for background Whisper to finish...")
            await transcript_event.wait()

        if session.get("transcript_error"):
            raise HTTPException(status_code=500, detail=f"Transcription failed: {session['transcript_error']}")

        video_path = session["video_path"]
        if not video_path or not os.path.exists(video_path):
            raise HTTPException(status_code=404, detail="Video file not found in session")

        if session.get("transcript_ready"):
            pre_transcript = session["transcript"]
    else:
        # No pre-existing session — need file or URL
        if not url and not file:
            raise HTTPException(status_code=400, detail="Must provide URL, File, or session_id")

        session_id = str(uuid.uuid4())

        if url:
            from main import download_youtube_video
            video_path, _ = download_youtube_video(url, UPLOAD_DIR)
        else:
            if file is None:
                raise HTTPException(status_code=400, detail="File is required when URL is empty")
            safe_filename = file.filename or "thumbnail_upload.bin"
            video_path = os.path.join(UPLOAD_DIR, f"thumb_{session_id}_{safe_filename}")
            with open(video_path, "wb") as buffer:
                content = await file.read()
                buffer.write(content)

    try:
        # Run analysis in thread pool (skips Whisper if pre_transcript is available)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, analyze_video_for_titles, api_key, video_path, pre_transcript)

        # Store/update session context
        if session_id not in thumbnail_sessions:
            thumbnail_sessions[session_id] = {"created_at": time.time()}

        thumbnail_sessions[session_id].update({
            "context": result.get("transcript_summary", ""),
            "titles": result.get("titles", []),
            "language": result.get("language", "en"),
            "conversation": thumbnail_sessions[session_id].get("conversation", []),
            "video_path": video_path,
            "transcript_segments": result.get("segments", []),
            "video_duration": result.get("video_duration", 0)
        })

        return {
            "session_id": session_id,
            "titles": result.get("titles", []),
            "context": result.get("transcript_summary", ""),
            "language": result.get("language", "en"),
            "recommended": result.get("recommended", [])
        }

    except Exception as e:
        print(f"❌ Thumbnail Analyze Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class ThumbnailTitlesRequest(BaseModel):
    session_id: Optional[str] = None
    message: Optional[str] = None
    title: Optional[str] = None

@app.post("/api/thumbnail/titles")
async def thumbnail_titles(
    req: ThumbnailTitlesRequest,
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    """Refine title suggestions or accept a manual title."""
    api_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing X-Gemini-Key header")

    # Manual title mode - just create a session with the user's title
    if req.title:
        session_id = req.session_id or str(uuid.uuid4())
        if session_id not in thumbnail_sessions:
            thumbnail_sessions[session_id] = {
                "created_at": time.time(),
                "context": "",
                "titles": [req.title],
                "language": "en",
                "conversation": []
            }
        return {"session_id": session_id, "titles": [req.title]}

    # Refinement mode
    if not req.session_id or req.session_id not in thumbnail_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    if not req.message:
        raise HTTPException(status_code=400, detail="Must provide message or title")

    session = thumbnail_sessions[req.session_id]

    # Add user message to conversation history
    session["conversation"].append({"role": "user", "content": req.message})

    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            refine_titles,
            api_key,
            session["context"],
            req.message,
            session["conversation"]
        )

        new_titles = result.get("titles", [])
        session["titles"] = new_titles
        session["conversation"].append({"role": "assistant", "content": json.dumps(new_titles)})

        return {"titles": new_titles}

    except Exception as e:
        print(f"❌ Thumbnail Titles Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/thumbnail/generate")
async def thumbnail_generate(
    request: Request,
    session_id: str = Form(...),
    title: str = Form(...),
    extra_prompt: str = Form(""),
    count: int = Form(3),
    face: Optional[UploadFile] = File(None),
    background: Optional[UploadFile] = File(None),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    """Generate YouTube thumbnails with Gemini image generation."""
    api_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing X-Gemini-Key header")

    # Clamp count
    count = min(max(1, count), 6)

    # Save optional uploaded images
    face_path = None
    bg_path = None
    thumb_upload_dir = os.path.join(UPLOAD_DIR, f"thumb_{session_id}")
    os.makedirs(thumb_upload_dir, exist_ok=True)

    try:
        if face and face.filename:
            face_path = os.path.join(thumb_upload_dir, f"face_{face.filename}")
            with open(face_path, "wb") as f:
                f.write(await face.read())

        if background and background.filename:
            bg_path = os.path.join(thumb_upload_dir, f"bg_{background.filename}")
            with open(bg_path, "wb") as f:
                f.write(await background.read())

        # Get video context from session (transcript summary from analysis step)
        video_context = ""
        if session_id in thumbnail_sessions:
            video_context = thumbnail_sessions[session_id].get("context", "")

        # Run generation in thread pool
        loop = asyncio.get_event_loop()
        thumbnails = await loop.run_in_executor(
            None,
            generate_thumbnail,
            api_key,
            title,
            session_id,
            face_path,
            bg_path,
            extra_prompt,
            count,
            video_context
        )

        if not thumbnails:
            raise HTTPException(status_code=500, detail="Thumbnail generation failed. Please check your Gemini API key has access to image generation (gemini-3.1-flash-image-preview model).")

        return {"thumbnails": thumbnails}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Thumbnail Generate Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class ThumbnailDescribeRequest(BaseModel):
    session_id: str
    title: str

@app.post("/api/thumbnail/describe")
async def thumbnail_describe(
    req: ThumbnailDescribeRequest,
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key")
):
    """Generate a YouTube description with chapters from the transcript."""
    api_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing X-Gemini-Key header")

    if req.session_id not in thumbnail_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = thumbnail_sessions[req.session_id]
    segments = session.get("transcript_segments", [])
    if not segments:
        raise HTTPException(status_code=400, detail="No transcript segments available. Please analyze a video first.")

    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            generate_youtube_description,
            api_key,
            req.title,
            segments,
            session.get("language", "en"),
            session.get("video_duration", 0)
        )
        return {"description": result.get("description", "")}

    except Exception as e:
        print(f"❌ Thumbnail Describe Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/thumbnail/publish")
async def thumbnail_publish(
    background_tasks: BackgroundTasks,
    session_id: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    thumbnail_url: str = Form(...),
    api_key: str = Form(...),
    user_id: str = Form(...),
):
    """Kick off a background upload to YouTube via Upload-Post and return immediately."""
    if session_id not in thumbnail_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = thumbnail_sessions[session_id]
    video_path = session.get("video_path")
    if not video_path or not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Original video file not found")

    # Resolve thumbnail path from URL
    thumb_relative = thumbnail_url.lstrip("/")
    if thumb_relative.startswith("thumbnails/"):
        thumb_path = os.path.join(OUTPUT_DIR, thumb_relative)
    else:
        thumb_path = os.path.join(THUMBNAILS_DIR, thumb_relative)

    if not os.path.exists(thumb_path):
        raise HTTPException(status_code=404, detail=f"Thumbnail file not found: {thumb_path}")

    # Generate a unique ID for this publish job so the frontend can poll
    publish_id = str(uuid.uuid4())
    publish_jobs[publish_id] = {
        "status": "uploading",
        "result": None,
        "error": None,
        "created_at": time.time(),
    }

    def do_upload():
        """Runs in a thread via BackgroundTasks — does the actual multipart upload."""
        try:
            upload_url = "https://api.upload-post.com/api/upload"
            headers = {"Authorization": f"Apikey {api_key}"}
            data_payload = {
                "user": user_id,
                "platform[]": ["youtube"],
                "title": title,          # required base field (fallback)
                "async_upload": "true",
                "youtube_title": title,
                "youtube_description": description,
                "privacyStatus": "public",
            }
            video_filename = os.path.basename(video_path)
            thumb_filename = os.path.basename(thumb_path)

            print(f"📡 [Thumbnail] Publishing to YouTube via Upload-Post... (publish_id={publish_id})")
            with open(video_path, "rb") as vf, open(thumb_path, "rb") as tf:
                files = {
                    "video": (video_filename, vf.read(), "video/mp4"),
                    "thumbnail": (thumb_filename, tf.read(), "image/jpeg"),
                }

            # Use a long timeout — video uploads can take several minutes
            with httpx.Client(timeout=600.0) as client:
                response = client.post(upload_url, headers=headers, data=data_payload, files=files)

            if response.status_code not in [200, 201, 202]:
                err = f"Upload-Post API Error ({response.status_code}): {response.text}"
                print(f"❌ {err}")
                publish_jobs[publish_id]["status"] = "failed"
                publish_jobs[publish_id]["error"] = err
            else:
                print(f"✅ [Thumbnail] Published successfully (publish_id={publish_id})")
                publish_jobs[publish_id]["status"] = "done"
                publish_jobs[publish_id]["result"] = response.json()

        except Exception as e:
            err = str(e)
            print(f"❌ Thumbnail Publish Background Error: {err}")
            publish_jobs[publish_id]["status"] = "failed"
            publish_jobs[publish_id]["error"] = err

    background_tasks.add_task(do_upload)
    return {"publish_id": publish_id, "status": "uploading"}


@app.get("/api/thumbnail/publish/status/{publish_id}")
async def thumbnail_publish_status(publish_id: str):
    """Poll the status of a background publish job."""
    if publish_id not in publish_jobs:
        raise HTTPException(status_code=404, detail="Publish job not found")
    return publish_jobs[publish_id]


# @app.get("/api/gallery/clips")
# async def get_gallery_clips(limit: int = 20, offset: int = 0, refresh: bool = False):
#     """
#     Fetch clips from S3 for the gallery with pagination.
#
#     Args:
#         limit: Number of clips to return (default 20, max 100)
#         offset: Starting position for pagination
#         refresh: Force refresh cache
#     """
#     try:
#         # Clamp limit to reasonable values
#         limit = min(max(1, limit), 100)
#
#         # Get clips (uses cache internally)
#         all_clips = list_all_clips(limit=limit + offset, force_refresh=refresh)
#
#         # Apply offset for pagination
#         clips = all_clips[offset:offset + limit]
#
#         return {
#             "clips": clips,
#             "total": len(all_clips),
#             "limit": limit,
#             "offset": offset,
#             "has_more": len(all_clips) > offset + limit
#         }
#     except Exception as e:
#         print(f"❌ Gallery Error: {e}")
#         raise HTTPException(status_code=500, detail=str(e))


# ═══════════════════════════════════════════════════════════════════════
# SaaSShorts: AI UGC Video Generator for SaaS Products
# ═══════════════════════════════════════════════════════════════════════

from saasshorts import (
    scrape_website,
    research_saas_online,
    analyze_saas,
    generate_scripts,
    generate_full_video,
    generate_actor_images,
    get_elevenlabs_voices,
    DEFAULT_VOICES,
)

# State for SaaSShorts jobs (separate from video processing jobs)
saas_jobs: Dict[str, Dict] = {}
SAAS_STATUS_FILENAME = "saas_status.json"

# AI Video Generator state
ai_video_jobs: Dict[str, Dict[str, Any]] = {}
AI_VIDEO_STATUS_FILENAME = "ai_video_status.json"
AI_VIDEO_DAILY_LIMIT = int(os.environ.get("AI_VIDEO_DAILY_LIMIT", "20") or 20)
AI_VIDEO_PROVIDER = os.environ.get("AI_VIDEO_PROVIDER", "google_veo").strip().lower()
AI_VIDEO_MODEL = os.environ.get("AI_VIDEO_MODEL", "veo-3.1-generate-preview").strip()
AI_VIDEO_USE_FALLBACK = os.environ.get("AI_VIDEO_USE_FALLBACK", os.environ.get("AI_VIDEO_USE_DEMO_FALLBACK", "true")).lower() in ("1", "true", "yes")
AI_VIDEO_REQUIRE_CREDIT = os.environ.get("AI_VIDEO_REQUIRE_CREDIT", "false").lower() in ("1", "true", "yes")
AI_VIDEO_DEFAULT_CREDIT = int(os.environ.get("AI_VIDEO_DEFAULT_CREDIT", "10") or 10)
AI_VIDEO_COST_5S = int(os.environ.get("AI_VIDEO_COST_5S", "1") or 1)
AI_VIDEO_COST_8S = int(os.environ.get("AI_VIDEO_COST_8S", "2") or 2)
AI_VIDEO_COST_10S = int(os.environ.get("AI_VIDEO_COST_10S", "3") or 3)
AI_VIDEO_COST_1080P_MULTIPLIER = int(os.environ.get("AI_VIDEO_COST_1080P_MULTIPLIER", "2") or 2)
AI_VIDEO_WITH_AUDIO_EXTRA = int(os.environ.get("AI_VIDEO_WITH_AUDIO_EXTRA", "1") or 1)
AI_VIDEO_MAX_RETRY = int(os.environ.get("AI_VIDEO_MAX_RETRY", "2") or 2)
AI_VIDEO_RETENTION_DAYS = int(os.environ.get("AI_VIDEO_RETENTION_DAYS", "30") or 30)
AI_VIDEO_STORAGE_PROVIDER = os.environ.get("AI_VIDEO_STORAGE_PROVIDER", "local").strip().lower()
AI_VIDEO_STORAGE_BUCKET = os.environ.get("AI_VIDEO_STORAGE_BUCKET", "").strip()
AI_VIDEO_STORAGE_REGION = os.environ.get("AI_VIDEO_STORAGE_REGION", "").strip()
AI_VIDEO_STORAGE_ENDPOINT_URL = os.environ.get("AI_VIDEO_STORAGE_ENDPOINT_URL", "").strip()
AI_VIDEO_STORAGE_ACCESS_KEY_ID = os.environ.get("AI_VIDEO_STORAGE_ACCESS_KEY_ID", "").strip()
AI_VIDEO_STORAGE_SECRET_ACCESS_KEY = os.environ.get("AI_VIDEO_STORAGE_SECRET_ACCESS_KEY", "").strip()
AI_VIDEO_STORAGE_PUBLIC_BASE_URL = os.environ.get("AI_VIDEO_STORAGE_PUBLIC_BASE_URL", "").strip()
AI_VIDEO_SIGNED_URL_EXPIRES_SECONDS = int(os.environ.get("AI_VIDEO_SIGNED_URL_EXPIRES_SECONDS", "3600") or 3600)
AI_VIDEO_WEBHOOK_SECRET = os.environ.get("AI_VIDEO_WEBHOOK_SECRET", "").strip()
ADMIN_API_KEY = os.environ.get("ADMIN_API_KEY", "").strip()
_ai_video_usage_counter: Dict[str, Dict[str, int]] = {}


def _saas_output_dir(job_id: str) -> str:
    return os.path.join(OUTPUT_DIR, f"saas_{job_id}")


def _saas_status_path(job_id: str) -> str:
    return os.path.join(_saas_output_dir(job_id), SAAS_STATUS_FILENAME)


def _write_saas_status(job_id: str) -> None:
    job = saas_jobs.get(job_id)
    if not job:
        return
    try:
        os.makedirs(job.get("output_dir") or _saas_output_dir(job_id), exist_ok=True)
        payload = {
            "status": job.get("status", "processing"),
            "logs": job.get("logs", []),
            "result": job.get("result"),
            "updated_at": time.time(),
        }
        with open(_saas_status_path(job_id), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    except Exception:
        pass


def _read_saas_status(job_id: str) -> Optional[Dict]:
    path = _saas_status_path(job_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("status"):
            return data
    except Exception:
        return None
    return None


def _recover_saas_result_from_output(job_id: str) -> Optional[Dict]:
    out_dir = _saas_output_dir(job_id)
    if not os.path.isdir(out_dir):
        return None
    final_files = [
        f for f in os.listdir(out_dir)
        if f.endswith("_final.mp4") and os.path.getsize(os.path.join(out_dir, f)) > 0
    ]
    if not final_files:
        return None
    final_files.sort(key=lambda n: os.path.getmtime(os.path.join(out_dir, n)), reverse=True)
    filename = final_files[0]
    return {
        "status": "completed",
        "logs": ["Recovered completed job from output artifacts after server restart."],
        "result": {
            "video_url": f"/videos/saas_{job_id}/{filename}",
            "video_filename": filename,
        },
    }


class SaaSAnalyzeRequest(BaseModel):
    url: Optional[str] = None
    description: Optional[str] = None  # Manual product/business description
    num_scripts: int = 3
    style: str = "ugc"
    language: str = "en"
    actor_gender: str = "female"


@app.post("/api/saasshorts/analyze")
async def saasshorts_analyze(
    req: SaaSAnalyzeRequest,
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    """Analyze a URL or manual description and generate video scripts."""
    gemini_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        raise HTTPException(status_code=400, detail="Missing Gemini API Key")

    if not req.url and not req.description:
        raise HTTPException(status_code=400, detail="Provide a URL or a product description")

    try:
        loop = asyncio.get_event_loop()

        def run_analysis():
            web_research = None

            if req.url and req.url.strip():
                # URL provided: full scrape + research pipeline
                scraped = scrape_website(req.url)
                web_research = research_saas_online(req.url, gemini_key)
                analysis = analyze_saas(scraped, gemini_key, web_research=web_research)
            else:
                # Manual description: build analysis from description
                analysis = {
                    "product_name": req.description.split(",")[0].strip()[:60] if req.description else "Product",
                    "description": req.description,
                    "value_proposition": req.description,
                    "target_audience": "general audience",
                    "key_features": [req.description],
                    "pain_points": [],
                    "tone": "casual and authentic",
                }

            scripts = generate_scripts(analysis, gemini_key, req.num_scripts, req.style, req.language, req.actor_gender)
            return {
                "analysis": analysis,
                "scripts": scripts,
                "web_research": web_research,
            }

        result = await loop.run_in_executor(None, run_analysis)
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class SaaSActorRequest(BaseModel):
    actor_description: str
    num_options: int = 3
    product_description: Optional[str] = None


@app.post("/api/saasshorts/actor-upload")
async def saasshorts_actor_upload(file: UploadFile = File(...)):
    """Upload a custom actor image (stored locally only, not S3)."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    try:
        content = await file.read()

        # Validate minimum size
        if len(content) < 1000:
            raise HTTPException(status_code=400, detail="File too small to be a valid image")

        upload_id = uuid.uuid4().hex[:8]
        upload_dir = os.path.join(OUTPUT_DIR, "actor_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        filename = f"custom_{upload_id}.png"
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb") as f:
            f.write(content)

        return {"url": f"/videos/actor_uploads/{filename}"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/saasshorts/actor-options")
async def saasshorts_actor_options(
    req: SaaSActorRequest,
    x_fal_key: Optional[str] = Header(None, alias="X-Fal-Key"),
):
    """Generate multiple actor image options for the user to choose from."""
    fal_key = x_fal_key
    if not fal_key:
        raise HTTPException(status_code=400, detail="Missing fal.ai API Key")

    try:
        job_id = str(uuid.uuid4())
        out_dir = os.path.join(OUTPUT_DIR, f"saas_actors_{job_id}")
        os.makedirs(out_dir, exist_ok=True)

        loop = asyncio.get_running_loop()
        import functools
        paths = await loop.run_in_executor(
            None,
            functools.partial(
                generate_actor_images,
                req.actor_description, fal_key, out_dir, "actor", req.num_options,
                product_description=req.product_description or "",
            ),
        )

        # Upload each actor image to public S3 with description
        desc = req.actor_description
        if req.product_description:
            desc += f" (holding {req.product_description})"
        urls = []
        for p in paths:
            s3_url = upload_actor_to_s3(p, description=desc)
            if s3_url:
                urls.append(s3_url)
            else:
                # Fallback to local URL if S3 fails
                urls.append(f"/videos/saas_actors_{job_id}/{os.path.basename(p)}")

        return {"images": urls}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/saasshorts/gallery")
async def saasshorts_video_gallery(limit: int = 50):
    """List all UGC videos from the public gallery."""
    try:
        loop = asyncio.get_running_loop()
        videos = await loop.run_in_executor(None, list_video_gallery, limit)
        return {"videos": videos, "total": len(videos)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class SaaSPostRequest(BaseModel):
    job_id: str
    api_key: str
    user_id: str
    platforms: List[str]
    title: Optional[str] = None
    description: Optional[str] = None
    scheduled_date: Optional[str] = None
    timezone: Optional[str] = "UTC"


@app.post("/api/saasshorts/post")
async def saasshorts_post_to_socials(req: SaaSPostRequest):
    """Post an AI Shorts video to social media via Upload-Post."""
    if req.job_id not in saas_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = saas_jobs[req.job_id]
    result = job.get("result")
    if not result or not result.get("video_url"):
        raise HTTPException(status_code=400, detail="No video available for this job")

    try:
        # Resolve video file path
        video_url = result["video_url"]  # e.g. /videos/saas_xxx/slug_final.mp4
        rel_path = video_url.replace("/videos/", "")
        file_path = os.path.join(OUTPUT_DIR, rel_path)

        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"Video file not found")

        if PUBLISH_QA_ENABLED:
            qa = run_publish_qa(file_path=file_path, clip_data=None, transcript=None)
            if not qa["pass"]:
                raise HTTPException(
                    status_code=422,
                    detail={"message": "Publish blocked by QA gate", "qa": qa},
                )

        script = result.get("script", {})
        final_title = req.title or script.get("title", "AI Short")
        final_description = req.description or script.get("caption", "")
        if not final_description:
            final_description = script.get("full_narration", "Check this out!")

        url = "https://api.upload-post.com/api/upload"
        headers = {"Authorization": f"Apikey {req.api_key}"}

        data_payload = {
            "user": req.user_id,
            "title": final_title,
            "platform[]": req.platforms,
            "async_upload": "true",
        }

        if req.scheduled_date:
            data_payload["scheduled_date"] = req.scheduled_date
            if req.timezone:
                data_payload["timezone"] = req.timezone

        if "tiktok" in req.platforms:
            data_payload["tiktok_title"] = final_description
        if "instagram" in req.platforms:
            data_payload["instagram_title"] = final_description
            data_payload["media_type"] = "REELS"
        if "youtube" in req.platforms:
            data_payload["youtube_title"] = final_title
            data_payload["youtube_description"] = final_description
            data_payload["privacyStatus"] = "public"

        filename = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            file_content = f.read()

        files = {"video": (filename, file_content, "video/mp4")}

        with httpx.Client(timeout=120.0) as client:
            print(f"📡 [AI Shorts] Sending to Upload-Post: {req.platforms}")
            response = client.post(url, headers=headers, data=data_payload, files=files)

        if response.status_code not in [200, 201, 202]:
            raise HTTPException(status_code=response.status_code, detail=f"Upload-Post Error: {response.text}")

        return response.json()

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ [AI Shorts] Post Exception: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/gallery", response_class=HTMLResponse)
async def gallery_html_page():
    """SEO gallery page with all generated UGC videos."""
    import html as html_mod
    loop = asyncio.get_running_loop()
    videos = await loop.run_in_executor(None, list_video_gallery, 100)

    cards_html = ""
    ld_items = []
    for i, v in enumerate(videos):
        title = html_mod.escape(v.get("title", "Untitled"))
        video_url = v.get("video_url", "")
        actor_url = v.get("actor_url", "")
        video_id = v.get("video_id", "")
        duration = v.get("duration", 0)
        mode = v.get("video_mode", "")
        product = html_mod.escape(v.get("product_name", ""))
        caption = html_mod.escape(v.get("caption", "")[:120])

        mode_badge = '<span style="background:#22c55e;color:#000;padding:2px 8px;border-radius:9999px;font-size:10px;font-weight:700">LOW COST</span>' if mode == "lowcost" else '<span style="background:#8b5cf6;color:#fff;padding:2px 8px;border-radius:9999px;font-size:10px;font-weight:700">PREMIUM</span>'

        cards_html += f'''
        <a href="/video/{video_id}" style="text-decoration:none;color:inherit">
          <div style="background:#18181b;border-radius:16px;overflow:hidden;border:1px solid #27272a;transition:transform 0.2s" onmouseover="this.style.transform='scale(1.02)'" onmouseout="this.style.transform='scale(1)'">
            <div style="position:relative;aspect-ratio:9/16;background:#000">
              <video src="{video_url}" poster="{actor_url}" muted playsinline preload="metadata"
                     onmouseenter="this.play()" onmouseleave="this.pause();this.currentTime=0"
                     style="width:100%;height:100%;object-fit:cover"></video>
              <div style="position:absolute;top:8px;right:8px">{mode_badge}</div>
            </div>
            <div style="padding:12px">
              <h2 style="font-size:14px;font-weight:600;margin:0 0 4px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{title}</h2>
              <p style="font-size:11px;color:#71717a;margin:0">{duration:.0f}s · {product}</p>
            </div>
          </div>
        </a>'''

        ld_items.append(f'{{"@type":"ListItem","position":{i+1},"url":"https://hitspemudabatak.com/video/{video_id}","name":"{title}"}}')

    ld_json = f'{{"@context":"https://schema.org","@type":"CollectionPage","name":"AI UGC Video Gallery","mainEntity":{{"@type":"ItemList","numberOfItems":{len(videos)},"itemListElement":[{",".join(ld_items)}]}}}}'

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI UGC Video Gallery | Hits Pemuda Batak</title>
<meta name="description" content="Browse {len(videos)} AI-generated UGC marketing videos. Create viral TikTok and Instagram Reels for your SaaS product.">
<meta name="robots" content="index, follow">
<meta property="og:title" content="AI UGC Video Gallery | Hits Pemuda Batak">
<meta property="og:type" content="website">
<meta property="og:description" content="Browse AI-generated UGC marketing videos for SaaS products.">
<script type="application/ld+json">{ld_json}</script>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0a0a0c;color:#e4e4e7;font-family:-apple-system,BlinkMacSystemFont,sans-serif}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:20px;padding:20px;max-width:1400px;margin:0 auto}}
nav{{padding:20px 40px;border-bottom:1px solid #27272a;display:flex;align-items:center;justify-content:space-between}}
h1{{font-size:28px;font-weight:700;padding:40px 20px 0;text-align:center}}
.subtitle{{text-align:center;color:#71717a;font-size:14px;padding:8px 20px 20px}}
.cta{{display:inline-block;background:#8b5cf6;color:#fff;padding:10px 24px;border-radius:12px;text-decoration:none;font-weight:600;font-size:14px}}
</style>
</head>
<body>
<nav><strong style="font-size:18px">Hits Pemuda Batak</strong><a href="/" class="cta">Create Your Video</a></nav>
<h1>AI-Generated UGC Videos</h1>
<p class="subtitle">{len(videos)} videos generated · Low Cost & Premium modes</p>
<div class="grid">{cards_html}</div>
<div style="text-align:center;padding:40px"><a href="/" class="cta">Create Your Own UGC Video</a></div>
</body></html>'''


@app.get("/video/{video_id}", response_class=HTMLResponse)
async def video_html_page(video_id: str):
    """SEO individual video page with og:video meta tags."""
    import html as html_mod
    loop = asyncio.get_running_loop()
    videos = await loop.run_in_executor(None, list_video_gallery, 200)
    meta = next((v for v in videos if v.get("video_id") == video_id), None)
    if not meta:
        raise HTTPException(status_code=404, detail="Video not found")

    title = html_mod.escape(meta.get("title", "Untitled"))
    caption = html_mod.escape(meta.get("caption", ""))
    narration = html_mod.escape(meta.get("full_narration", ""))
    video_url = meta.get("video_url", "")
    actor_url = meta.get("actor_url", "")
    duration = meta.get("duration", 0)
    mode = meta.get("video_mode", "")
    product = html_mod.escape(meta.get("product_name", ""))
    product_url = html_mod.escape(meta.get("product_url", ""))
    language = meta.get("language", "en")
    hashtags = " ".join(meta.get("hashtags", []))
    cost = meta.get("cost_estimate", {}).get("total", 0)
    created = meta.get("created_at", "")
    actor_desc = html_mod.escape(meta.get("actor_description", ""))

    ld_json = f'{{"@context":"https://schema.org","@type":"VideoObject","name":"{title}","description":"{caption}","thumbnailUrl":"{actor_url}","contentUrl":"{video_url}","uploadDate":"{created}","duration":"PT{int(duration)}S","width":1080,"height":1920,"inLanguage":"{language}"}}'

    mode_label = "Low Cost" if mode == "lowcost" else "Premium"

    return f'''<!DOCTYPE html>
<html lang="{language}">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} - AI UGC Video | Hits Pemuda Batak</title>
<meta name="description" content="{caption} {hashtags}">
<meta property="og:type" content="video.other">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{caption}">
<meta property="og:video" content="{video_url}">
<meta property="og:video:type" content="video/mp4">
<meta property="og:video:width" content="1080">
<meta property="og:video:height" content="1920">
<meta property="og:image" content="{actor_url}">
<meta name="twitter:card" content="player">
<meta name="twitter:title" content="{title}">
<meta name="twitter:image" content="{actor_url}">
<script type="application/ld+json">{ld_json}</script>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0a0a0c;color:#e4e4e7;font-family:-apple-system,BlinkMacSystemFont,sans-serif}}
nav{{padding:20px 40px;border-bottom:1px solid #27272a;display:flex;align-items:center;gap:16px}}
nav a{{color:#a1a1aa;text-decoration:none;font-size:14px}}
.container{{max-width:1000px;margin:0 auto;padding:40px 20px;display:grid;grid-template-columns:1fr 1fr;gap:40px}}
@media(max-width:768px){{.container{{grid-template-columns:1fr}}}}
video{{width:100%;border-radius:16px;background:#000}}
h1{{font-size:22px;font-weight:700;margin-bottom:8px}}
.meta{{color:#71717a;font-size:13px;margin-bottom:20px}}
.section{{margin-bottom:20px}}
.section h2{{font-size:13px;color:#71717a;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}}
.section p{{font-size:14px;line-height:1.6}}
.badge{{display:inline-block;padding:3px 10px;border-radius:9999px;font-size:11px;font-weight:700}}
.cta{{display:inline-block;background:#8b5cf6;color:#fff;padding:10px 24px;border-radius:12px;text-decoration:none;font-weight:600;font-size:14px;margin-top:20px}}
</style>
</head>
<body>
<nav><strong>Hits Pemuda Batak</strong><a href="/gallery">Gallery</a><span style="color:#3f3f46">›</span><span style="color:#e4e4e7;font-size:14px">{title}</span></nav>
<div class="container">
<div><video src="{video_url}" poster="{actor_url}" controls autoplay playsinline style="aspect-ratio:9/16;object-fit:cover"></video></div>
<div>
<h1>{title}</h1>
<p class="meta">{duration:.0f}s · {mode_label} · ${cost:.2f} · {product}</p>
<div class="section"><h2>Caption</h2><p>{caption}</p><p style="color:#8b5cf6;margin-top:4px">{hashtags}</p></div>
<div class="section"><h2>Script</h2><p>{narration}</p></div>
<div class="section"><h2>Actor</h2><p>{actor_desc}</p></div>
{f'<div class="section"><h2>Product</h2><p><a href="{product_url}" style="color:#8b5cf6" target="_blank">{product}</a></p></div>' if product_url else ''}
<a href="/gallery">← Back to Gallery</a>
<br><a href="/" class="cta">Create Your Own</a>
</div>
</div>
</body></html>'''


@app.get("/api/saasshorts/actor-gallery")
async def saasshorts_actor_gallery():
    """List all previously generated actor images from public S3."""
    try:
        loop = asyncio.get_running_loop()
        images = await loop.run_in_executor(None, list_actor_gallery)
        return {"images": images}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class SaaSGenerateRequest(BaseModel):
    script: dict
    voice_id: Optional[str] = None
    actor_description: Optional[str] = None
    selected_actor_url: Optional[str] = None  # Pre-selected actor image URL
    retry_job_id: Optional[str] = None
    video_mode: str = "lowcost"  # "lowcost" or "premium"


@app.post("/api/saasshorts/generate")
async def saasshorts_generate(
    req: SaaSGenerateRequest,
    x_fal_key: Optional[str] = Header(None, alias="X-Fal-Key"),
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key"),
):
    """Generate a SaaS UGC video from a script. Returns a job_id for polling."""
    fal_key = x_fal_key
    elevenlabs_key = x_elevenlabs_key

    if not fal_key:
        raise HTTPException(status_code=400, detail="Missing fal.ai API Key (X-Fal-Key header)")
    if not elevenlabs_key:
        raise HTTPException(status_code=400, detail="Missing ElevenLabs API Key (X-ElevenLabs-Key header)")

    # Support retry: reuse output_dir so cached assets (image, voice, head, broll) are kept
    reused = False
    if req.retry_job_id:
        # Check memory first, then disk
        old_dir = os.path.join(OUTPUT_DIR, f"saas_{req.retry_job_id}")
        if req.retry_job_id in saas_jobs:
            old_dir = saas_jobs[req.retry_job_id]["output_dir"]

        if os.path.isdir(old_dir):
            job_id = req.retry_job_id
            job_output_dir = old_dir
            reused = True
            # Clear the 0-byte final video so pipeline re-generates it
            for f in os.listdir(old_dir):
                fp = os.path.join(old_dir, f)
                if f.endswith("_final.mp4") and os.path.getsize(fp) == 0:
                    os.remove(fp)
            saas_jobs[job_id] = {
                "status": "processing",
                "logs": [f"Retrying job {job_id[:8]}... reusing cached assets from disk."],
                "result": None,
                "output_dir": job_output_dir,
                "created_at": time.time(),
                "last_activity_at": time.time(),
            }
            _write_saas_status(job_id)

    job_id = ""
    job_output_dir = ""

    if not reused:
        job_id = str(uuid.uuid4())
        job_output_dir = os.path.join(OUTPUT_DIR, f"saas_{job_id}")
        os.makedirs(job_output_dir, exist_ok=True)
        saas_jobs[job_id] = {
            "status": "processing",
            "logs": ["SaaSShorts job started."],
            "result": None,
            "output_dir": job_output_dir,
            "created_at": time.time(),
            "last_activity_at": time.time(),
        }
        _write_saas_status(job_id)
    if not job_id or not job_output_dir:
        raise HTTPException(status_code=500, detail="Failed to initialize SaaSShorts job context")

    # If user selected a pre-generated actor, resolve it to a local path
    selected_actor_path = None
    if req.selected_actor_url:
        if req.selected_actor_url.startswith("http"):
            # Download from S3 public URL to job output dir
            import httpx
            try:
                actor_local = os.path.join(job_output_dir, "selected_actor.png")
                with httpx.Client(timeout=30.0) as client:
                    resp = client.get(req.selected_actor_url)
                    if resp.status_code == 200:
                        with open(actor_local, "wb") as f:
                            f.write(resp.content)
                        selected_actor_path = actor_local
            except Exception:
                pass
        else:
            src = os.path.join(OUTPUT_DIR, req.selected_actor_url.replace("/videos/", ""))
            if os.path.exists(src):
                selected_actor_path = src

    config = {
        "fal_key": fal_key,
        "elevenlabs_key": elevenlabs_key,
        "voice_id": req.voice_id or "21m00Tcm4TlvDq8ikWAM",
        "actor_description": req.actor_description,
        "selected_actor_path": selected_actor_path,
        "video_mode": req.video_mode,
    }

    async def run_generation():
        await concurrency_semaphore.acquire()
        try:
            loop = asyncio.get_running_loop()

            def log_msg(msg):
                print(f"[SaaSShorts Job {job_id[:8]}] {msg}")
                if job_id in saas_jobs:
                    saas_jobs[job_id]["logs"].append(msg)
                    saas_jobs[job_id]["last_activity_at"] = time.time()

            def run():
                return generate_full_video(req.script, config, job_output_dir, log_msg)

            result = await loop.run_in_executor(None, run)

            if job_id in saas_jobs:
                video_filename = result["video_filename"]
                saas_jobs[job_id]["status"] = "completed"
                saas_jobs[job_id]["completed_at"] = time.time()
                saas_jobs[job_id]["last_activity_at"] = saas_jobs[job_id]["completed_at"]
                saas_jobs[job_id]["result"] = {
                    "video_url": f"/videos/saas_{job_id}/{video_filename}",
                    "video_filename": video_filename,
                    "duration": result.get("duration", 0),
                    "cost_estimate": result.get("cost_estimate", {}),
                    "script": req.script,
                }
                saas_jobs[job_id]["logs"].append("Video generation completed!")
                _write_saas_status(job_id)

                # Upload to public gallery (non-blocking)
                try:
                    gallery_meta = {
                        "title": req.script.get("title", "Untitled"),
                        "hook_text": req.script.get("hook_text", ""),
                        "caption": req.script.get("caption", ""),
                        "hashtags": req.script.get("hashtags", []),
                        "full_narration": req.script.get("full_narration", ""),
                        "actor_description": req.script.get("actor_description", ""),
                        "style": req.script.get("style", "ugc"),
                        "language": req.script.get("language", "en"),
                        "duration": result.get("duration", 0),
                        "video_mode": req.video_mode,
                        "product_name": req.script.get("_product_name", ""),
                        "product_url": req.script.get("_product_url", ""),
                        "segments": req.script.get("segments", []),
                        "cost_estimate": result.get("cost_estimate", {}),
                    }
                    gallery_result = upload_video_to_gallery(
                        video_path=result["video_path"],
                        actor_image_path=result.get("actor_image", ""),
                        metadata=gallery_meta,
                        video_id=job_id[:8],
                    )
                    if gallery_result:
                        saas_jobs[job_id]["result"]["gallery_video_id"] = gallery_result["video_id"]
                        log_msg("📤 Uploaded to public gallery.")
                        _write_saas_status(job_id)
                except Exception as gallery_err:
                    log_msg(f"⚠️ Gallery upload skipped: {gallery_err}")

        except Exception as e:
            print(f"[SaaSShorts] ❌ Job {job_id} failed: {e}")
            if job_id in saas_jobs:
                saas_jobs[job_id]["status"] = "failed"
                saas_jobs[job_id]["failed_at"] = time.time()
                saas_jobs[job_id]["last_activity_at"] = saas_jobs[job_id]["failed_at"]
                saas_jobs[job_id]["logs"].append(f"Error: {str(e)}")
                _write_saas_status(job_id)
        finally:
            concurrency_semaphore.release()

    asyncio.create_task(run_generation())

    return {"job_id": job_id, "status": "processing"}


@app.get("/api/saasshorts/status/{job_id}")
async def saasshorts_status(job_id: str):
    """Poll SaaSShorts job status."""
    if job_id not in saas_jobs:
        recovered = _read_saas_status(job_id) or _recover_saas_result_from_output(job_id)
        if recovered:
            return {
                "status": recovered.get("status", "processing"),
                "logs": recovered.get("logs", []),
                "result": recovered.get("result"),
            }
        raise HTTPException(status_code=404, detail="SaaSShorts job not found")

    job = saas_jobs[job_id]
    return {
        "status": job["status"],
        "logs": job["logs"],
        "result": job.get("result"),
    }


# ═══════════════════════════════════════════════════════════════════════
# AI Video Generator (Provider-abstracted backend proxy)
# ═══════════════════════════════════════════════════════════════════════

class AiVideoGenerateRequest(BaseModel):
    prompt: str
    style: str = "cinematic"
    aspectRatio: str = "9:16"
    duration: int = 5
    resolution: str = "720p"
    withAudio: bool = True


class AiVideoGenerationJob(BaseModel):
    id: str
    prompt: str
    enhancedPrompt: str
    style: str
    aspectRatio: str
    duration: int
    resolution: str
    withAudio: bool
    status: str
    progress: int
    videoUrl: Optional[str] = None
    thumbnailUrl: Optional[str] = None
    errorMessage: Optional[str] = None
    createdAt: str
    completedAt: Optional[str] = None


class AiVideoProvider(Protocol):
    async def generate_video(self, request_payload: Dict[str, Any], enhanced_prompt: str, job_id: str) -> Dict[str, Any]:
        ...

    async def get_job_status(self, provider_job_id: str) -> Dict[str, Any]:
        ...

    async def download_result(self, provider_job_id: str, output_dir: str, output_name: str) -> Dict[str, Any]:
        ...


class AiVideoStorage(Protocol):
    def save_video(self, local_path: str, job_id: str) -> Dict[str, Optional[str]]:
        ...

    def save_thumbnail(self, local_path: str, job_id: str) -> Dict[str, Optional[str]]:
        ...

    def get_signed_url(self, storage_key: str) -> Optional[str]:
        ...

    def delete(self, storage_key: str) -> None:
        ...


class LocalStorageProvider(ModularLocalStorageProvider):
    """Compatibility alias to modular local storage provider."""
    pass


class S3CompatibleStorageProvider(ModularS3CompatibleStorageProvider):
    """Compatibility alias to modular S3-compatible storage provider."""
    pass


class GoogleVeoVideoProvider(ModularGoogleVeoVideoProvider):
    """Compatibility alias to modular Google Veo provider."""
    pass


def _ai_video_output_dir(job_id: str) -> str:
    return os.path.join(OUTPUT_DIR, f"ai_video_{job_id}")


def _ai_video_status_path(job_id: str) -> str:
    return os.path.join(_ai_video_output_dir(job_id), AI_VIDEO_STATUS_FILENAME)


AI_VIDEO_DB_PATH = os.path.join(OUTPUT_DIR, "ai_video.db")
_ai_video_db_lock = threading.Lock()


def _db_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_requester_identity(request: Request) -> RequesterIdentity:
    # TODO: Integrate with global JWT/session auth when available.
    # Priority: authenticated user -> X-User-Id -> IP+UA hash fallback.
    user_id = ""
    if request.headers.get("X-User-Id"):
        user_id = request.headers.get("X-User-Id", "").strip()
    ip = (request.client.host if request.client else "unknown").strip()
    ua = request.headers.get("User-Agent", "").strip()
    requester_key = user_id or hashlib.sha256(f"{ip}|{ua}".encode("utf-8")).hexdigest()[:40]
    return {"user_id": (user_id or None), "requester_key": requester_key}


def _ai_video_db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(AI_VIDEO_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _init_ai_video_db() -> None:
    with _ai_video_db_lock:
        conn = _ai_video_db_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_video_jobs (
                  id TEXT PRIMARY KEY,
                  user_id TEXT NULL,
                  requester_key TEXT NOT NULL,
                  original_job_id TEXT NULL,
                  prompt TEXT NOT NULL,
                  enhanced_prompt TEXT NOT NULL,
                  style TEXT NOT NULL,
                  aspect_ratio TEXT NOT NULL,
                  duration INTEGER NOT NULL,
                  resolution TEXT NOT NULL,
                  with_audio INTEGER NOT NULL,
                  provider TEXT NOT NULL,
                  provider_model TEXT NOT NULL,
                  provider_operation_id TEXT NULL,
                  status TEXT NOT NULL,
                  progress INTEGER NOT NULL DEFAULT 0,
                  video_url TEXT NULL,
                  thumbnail_url TEXT NULL,
                  storage_key TEXT NULL,
                  thumbnail_storage_key TEXT NULL,
                  error_code TEXT NULL,
                  error_message TEXT NULL,
                  provider_error_category TEXT NULL,
                  provider_error_detail TEXT NULL,
                  retry_count INTEGER NOT NULL DEFAULT 0,
                  cost_credit INTEGER NOT NULL DEFAULT 0,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  completed_at TEXT NULL,
                  failed_at TEXT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_video_usage (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id TEXT NULL,
                  requester_key TEXT NOT NULL,
                  date TEXT NOT NULL,
                  total_generated INTEGER NOT NULL DEFAULT 0,
                  total_failed INTEGER NOT NULL DEFAULT 0,
                  total_credit_used INTEGER NOT NULL DEFAULT 0,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  UNIQUE(requester_key, date)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_video_audit_logs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  job_id TEXT NOT NULL,
                  user_id TEXT NULL,
                  action TEXT NOT NULL,
                  previous_status TEXT NULL,
                  new_status TEXT NULL,
                  metadata_json TEXT NULL,
                  created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_video_credit_wallets (
                  requester_key TEXT PRIMARY KEY,
                  balance INTEGER NOT NULL DEFAULT 0,
                  updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def _db_execute(query: str, params: tuple = ()) -> None:
    with _ai_video_db_lock:
        conn = _ai_video_db_conn()
        try:
            conn.execute(query, params)
            conn.commit()
        finally:
            conn.close()


def _db_fetchone(query: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    with _ai_video_db_lock:
        conn = _ai_video_db_conn()
        try:
            row = conn.execute(query, params).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def _db_fetchall(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    with _ai_video_db_lock:
        conn = _ai_video_db_conn()
        try:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def _sanitize_prompt(text: str) -> str:
    cleaned = re.sub(r"[\x00-\x1F\x7F]", " ", str(text or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _ensure_ai_video_db_ready() -> None:
    if not os.path.exists(AI_VIDEO_DB_PATH):
        _init_ai_video_db()


def _database_health() -> str:
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            # Readiness check for production DB URL; app data layer is currently file-based SQLite.
            import sqlalchemy  # pyright: ignore[reportMissingImports]
            from sqlalchemy import text  # pyright: ignore[reportMissingImports]
            eng = sqlalchemy.create_engine(DATABASE_URL.replace("+asyncpg", "+psycopg2"), pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            eng.dispose()
            return "ok"
        _ensure_ai_video_db_ready()
        row = _db_fetchone("SELECT 1 as ok")
        return "ok" if row else "error"
    except Exception:
        return "error"


def _storage_health() -> str:
    try:
        if AI_VIDEO_STORAGE_PROVIDER == "s3":
            _ = S3CompatibleStorageProvider()
            return "ok"
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        return "ok"
    except Exception:
        return "error"
    else:
        # safe migration path with CREATE TABLE IF NOT EXISTS
        _init_ai_video_db()


def _moderate_prompt(text: str) -> Optional[str]:
    lower = text.lower()
    blocked_tokens = ["terrorism", "child sexual", "self-harm instruction"]
    for token in blocked_tokens:
        if token in lower:
            return "Prompt ditolak oleh pemeriksaan keamanan konten."
    return None


def build_enhanced_video_prompt(payload: Dict[str, Any]) -> str:
    user_prompt = str(payload.get("userPrompt") or "").strip()
    style = str(payload.get("style") or "cinematic").strip()
    aspect_ratio = str(payload.get("aspectRatio") or "9:16").strip()
    with_audio = bool(payload.get("withAudio", True))
    audio_direction = (
        "Include natural ambient audio and subtle cinematic sound design."
        if with_audio else
        "No audio track, visual-only output."
    )
    return (
        f"{user_prompt}. Style: {style}. Aspect ratio: {aspect_ratio}. "
        "Add clear scene composition, gentle camera movement, coherent mood, and high visual detail. "
        f"{audio_direction}"
    )


def _write_ai_video_status(job_id: str) -> None:
    job = ai_video_jobs.get(job_id)
    if not job:
        return
    try:
        out_dir = _ai_video_output_dir(job_id)
        os.makedirs(out_dir, exist_ok=True)
        with open(_ai_video_status_path(job_id), "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False)
    except Exception:
        pass
    _persist_ai_video_job(job)


def _read_ai_video_status(job_id: str) -> Optional[Dict[str, Any]]:
    path = _ai_video_status_path(job_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("jobId"):
            return data
    except Exception:
        return None
    return None


def _persist_ai_video_job(job: Dict[str, Any]) -> None:
    _ensure_ai_video_db_ready()
    now = _db_now_iso()
    _db_execute(
        """
        INSERT INTO ai_video_jobs(
          id, user_id, requester_key, original_job_id, prompt, enhanced_prompt, style, aspect_ratio, duration, resolution, with_audio,
          provider, provider_model, provider_operation_id, status, progress, video_url, thumbnail_url, storage_key, thumbnail_storage_key,
          error_code, error_message, provider_error_category, provider_error_detail, retry_count, cost_credit, created_at, updated_at, completed_at, failed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
          provider_operation_id=excluded.provider_operation_id,
          status=excluded.status,
          progress=excluded.progress,
          video_url=excluded.video_url,
          thumbnail_url=excluded.thumbnail_url,
          storage_key=excluded.storage_key,
          thumbnail_storage_key=excluded.thumbnail_storage_key,
          error_code=excluded.error_code,
          error_message=excluded.error_message,
          provider_error_category=excluded.provider_error_category,
          provider_error_detail=excluded.provider_error_detail,
          retry_count=excluded.retry_count,
          cost_credit=excluded.cost_credit,
          updated_at=excluded.updated_at,
          completed_at=excluded.completed_at,
          failed_at=excluded.failed_at
        """,
        (
            job.get("jobId"),
            job.get("userId"),
            job.get("requesterKey"),
            job.get("originalJobId"),
            job.get("prompt"),
            job.get("enhancedPrompt"),
            job.get("style"),
            job.get("aspectRatio"),
            int(job.get("duration") or 0),
            job.get("resolution"),
            1 if job.get("withAudio") else 0,
            job.get("provider") or AI_VIDEO_PROVIDER,
            job.get("providerModel") or AI_VIDEO_MODEL,
            job.get("providerJobId"),
            job.get("status"),
            int(job.get("progress") or 0),
            job.get("videoUrl"),
            job.get("thumbnailUrl"),
            job.get("storageKey"),
            job.get("thumbnailStorageKey"),
            job.get("errorCode"),
            job.get("errorMessage"),
            job.get("errorCategory"),
            job.get("providerErrorDetail"),
            int(job.get("retryCount") or 0),
            int(job.get("costCredit") or 0),
            job.get("createdAt") or now,
            now,
            job.get("completedAt"),
            job.get("failedAt"),
        ),
    )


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


def _db_get_ai_video_job(job_id: str) -> Optional[Dict[str, Any]]:
    _ensure_ai_video_db_ready()
    row = _db_fetchone("SELECT * FROM ai_video_jobs WHERE id=?", (job_id,))
    return _job_row_to_dict(row) if row else None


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


def _map_ai_video_error_to_user_message(error_category: str) -> str:
    try:
        from backend.app.core.errors import get_user_message
        return get_user_message(error_category, "Video gagal dibuat. Silakan coba lagi.")
    except Exception:
        mapping = {
            "invalid_prompt": "Prompt tidak valid.",
            "provider_timeout": "Video gagal dibuat karena koneksi ke provider bermasalah.",
            "quota_exceeded": "Kuota generate video sedang habis.",
            "safety_rejected": "Prompt ditolak oleh sistem keamanan AI.",
            "unsupported_parameter": "Konfigurasi video belum didukung.",
            "provider_network_error": "Video gagal dibuat karena koneksi ke provider bermasalah.",
            "provider_unknown_error": "Video gagal dibuat. Silakan coba lagi.",
        }
        return mapping.get(error_category, mapping["provider_unknown_error"])


def _get_ai_video_storage_provider() -> AiVideoStorage:
    try:
        return modular_get_ai_video_storage()
    except Exception:
        # Preserve legacy fallback behavior.
        if AI_VIDEO_STORAGE_PROVIDER == "s3":
            return S3CompatibleStorageProvider()
        return LocalStorageProvider()


def _get_ai_video_provider() -> AiVideoProvider:
    try:
        return cast(AiVideoProvider, modular_get_ai_video_provider())
    except Exception:
        # Preserve legacy constructor behavior.
        return GoogleVeoVideoProvider(
            api_key=os.environ.get("AI_VIDEO_PROVIDER_API_KEY"),
            model=AI_VIDEO_MODEL,
            use_fallback=AI_VIDEO_USE_FALLBACK,
        )


def _audit_ai_video(job_id: str, user_id: Optional[str], action: str, previous_status: Optional[str], new_status: Optional[str], metadata: Optional[Dict[str, Any]] = None) -> None:
    _db_execute(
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
            _db_now_iso(),
        ),
    )


def _upsert_usage_row(user_id: Optional[str], requester_key: str, date_key: str) -> None:
    row = _db_fetchone("SELECT id FROM ai_video_usage WHERE requester_key=? AND date=?", (requester_key, date_key))
    if row:
        return
    now = _db_now_iso()
    _db_execute(
        """
        INSERT INTO ai_video_usage(user_id, requester_key, date, total_generated, total_failed, total_credit_used, created_at, updated_at)
        VALUES (?, ?, ?, 0, 0, 0, ?, ?)
        """,
        (user_id, requester_key, date_key, now, now),
    )


def _get_credit_balance(requester_key: str) -> int:
    row = _db_fetchone("SELECT balance FROM ai_video_credit_wallets WHERE requester_key=?", (requester_key,))
    if not row:
        now = _db_now_iso()
        _db_execute("INSERT INTO ai_video_credit_wallets(requester_key, balance, updated_at) VALUES (?, ?, ?)", (requester_key, AI_VIDEO_DEFAULT_CREDIT, now))
        return AI_VIDEO_DEFAULT_CREDIT
    return int(row.get("balance") or 0)


def _adjust_credit(requester_key: str, delta: int) -> int:
    current = _get_credit_balance(requester_key)
    next_val = current + int(delta)
    if next_val < 0:
        raise ValueError("insufficient_credit")
    _db_execute("UPDATE ai_video_credit_wallets SET balance=?, updated_at=? WHERE requester_key=?", (next_val, _db_now_iso(), requester_key))
    return next_val


def _estimate_credit_cost(duration: int, resolution: str, with_audio: bool) -> int:
    base = AI_VIDEO_COST_5S
    if duration == 8:
        base = AI_VIDEO_COST_8S
    elif duration == 10:
        base = AI_VIDEO_COST_10S
    if resolution == "1080p":
        base *= max(1, AI_VIDEO_COST_1080P_MULTIPLIER)
    if with_audio:
        base += max(0, AI_VIDEO_WITH_AUDIO_EXTRA)
    return max(1, base)


def _categorize_provider_error(error_text: str) -> str:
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


def _ai_error_response(status_code: int, error_code: str, message: str, request: Optional[Request] = None, details: Optional[Dict[str, Any]] = None):
    payload = {
        "errorCode": error_code,
        "message": message,
        "details": details,
        "detail": message,
    }
    headers = {"X-Error-Code": error_code}
    if request is not None and getattr(request.state, "request_id", None):
        headers["X-Request-Id"] = request.state.request_id
    return JSONResponse(status_code=status_code, content=payload, headers=headers)


def _check_ai_video_rate_limit(identity: str) -> None:
    day_key = time.strftime("%Y-%m-%d")
    identity_counts = _ai_video_usage_counter.setdefault(day_key, {})
    current = int(identity_counts.get(identity, 0))
    if current >= AI_VIDEO_DAILY_LIMIT:
        raise HTTPException(status_code=429, detail="Batas generate harian tercapai")
    identity_counts[identity] = current + 1


async def _run_ai_video_job(job_id: str, provider: AiVideoProvider) -> None:
    from backend.app.services.ai_video_job_runner import get_ai_video_job_runner

    await get_ai_video_job_runner().run_job(job_id, provider=provider)


@app.post("/api/ai-video/generate")
async def ai_video_generate(req: AiVideoGenerateRequest, request: Request):
    _ensure_ai_video_db_ready()
    prompt = _sanitize_prompt(req.prompt)
    if len(prompt) < 10:
        return _ai_error_response(400, "invalid_prompt", "Prompt minimal 10 karakter", request)
    if len(prompt) > 1000:
        return _ai_error_response(400, "invalid_prompt", "Prompt maksimal 1000 karakter", request)
    if req.style not in {"cinematic", "realistic", "animation", "product_promo", "social_media"}:
        return _ai_error_response(400, "unsupported_parameter", "Style tidak valid", request)
    if req.aspectRatio not in {"9:16", "16:9", "1:1"}:
        return _ai_error_response(400, "unsupported_parameter", "Aspect ratio tidak valid", request)
    if req.duration not in {5, 8, 10}:
        return _ai_error_response(400, "unsupported_parameter", "Durasi tidak valid", request)
    if req.resolution not in {"720p", "1080p"}:
        return _ai_error_response(400, "unsupported_parameter", "Resolusi tidak valid", request)
    if AI_VIDEO_PROVIDER != "google_veo":
        return _ai_error_response(400, "unsupported_parameter", "Provider AI video belum didukung", request)

    moderation_error = _moderate_prompt(prompt)
    if moderation_error:
        return _ai_error_response(400, "safety_rejected", moderation_error, request)
    identity = _get_requester_identity(request)
    day_key = datetime.now(timezone.utc).date().isoformat()
    _upsert_usage_row(identity.get("user_id"), identity["requester_key"], day_key)
    usage_row = _db_fetchone("SELECT total_generated FROM ai_video_usage WHERE requester_key=? AND date=?", (identity["requester_key"], day_key)) or {}
    used_today = int(usage_row.get("total_generated") or 0)
    if used_today >= AI_VIDEO_DAILY_LIMIT:
        return _ai_error_response(429, "daily_limit_exceeded", "Batas generate video harian sudah tercapai.", request)

    estimated_credit = _estimate_credit_cost(req.duration, req.resolution, req.withAudio)
    if AI_VIDEO_REQUIRE_CREDIT:
        balance = _get_credit_balance(identity["requester_key"])
        if balance < estimated_credit:
            return _ai_error_response(402, "insufficient_credit", "Credit Anda tidak cukup untuk membuat video ini.", request)

    enhanced_prompt = build_enhanced_video_prompt({
        "userPrompt": prompt,
        "style": req.style,
        "aspectRatio": req.aspectRatio,
        "withAudio": req.withAudio,
    })

    job_id = str(uuid.uuid4())
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    ai_video_jobs[job_id] = {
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
        "provider": AI_VIDEO_PROVIDER,
        "providerModel": AI_VIDEO_MODEL,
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
    _write_ai_video_status(job_id)
    _audit_ai_video(job_id, identity.get("user_id"), "create_job", None, "queued", {"cost_credit": estimated_credit})

    api_key = os.environ.get("AI_VIDEO_PROVIDER_API_KEY")
    if not api_key and not AI_VIDEO_USE_FALLBACK:
        return _ai_error_response(500, "provider_config_error", "AI Video provider belum dikonfigurasi. Hubungi admin.", request)

    # Deduct credit once job is accepted into queue/provider flow.
    if AI_VIDEO_REQUIRE_CREDIT and estimated_credit > 0:
        _adjust_credit(identity["requester_key"], -estimated_credit)
    _db_execute(
        "UPDATE ai_video_usage SET total_generated=total_generated+1, total_credit_used=total_credit_used+?, updated_at=? WHERE requester_key=? AND date=?",
        (estimated_credit if AI_VIDEO_REQUIRE_CREDIT else 0, _db_now_iso(), identity["requester_key"], day_key),
    )

    provider = _get_ai_video_provider()
    asyncio.create_task(_run_ai_video_job(job_id, provider))
    return {"jobId": job_id, "status": "queued"}


@app.get("/api/ai-video/status/{job_id}")
async def ai_video_status(job_id: str, request: Request):
    identity = _get_requester_identity(request)
    job = ai_video_jobs.get(job_id) or _db_get_ai_video_job(job_id) or _read_ai_video_status(job_id)
    if not job:
        return _ai_error_response(404, "not_found", "AI video job not found", request)
    if job.get("requesterKey") and job.get("requesterKey") != identity["requester_key"]:
        return _ai_error_response(404, "not_found", "AI video job not found", request)
    if AI_VIDEO_STORAGE_PROVIDER == "s3" and job.get("storageKey"):
        try:
            storage = _get_ai_video_storage_provider()
            storage_key = str(job.get("storageKey") or "")
            if storage_key:
                job["videoUrl"] = storage.get_signed_url(storage_key)
            if job.get("thumbnailStorageKey"):
                thumb_key = str(job.get("thumbnailStorageKey") or "")
                if thumb_key:
                    job["thumbnailUrl"] = storage.get_signed_url(thumb_key)
        except Exception:
            pass
    return _format_ai_video_response(job)


@app.get("/api/ai-video/history")
async def ai_video_history(request: Request, limit: int = 20):
    identity = _get_requester_identity(request)
    limit = max(1, min(100, int(limit)))
    rows = _db_fetchall(
        "SELECT * FROM ai_video_jobs WHERE requester_key=? ORDER BY created_at DESC LIMIT ?",
        (identity["requester_key"], limit),
    )
    jobs = [_job_row_to_dict(r) for r in rows]
    if AI_VIDEO_STORAGE_PROVIDER == "s3":
        try:
            storage = _get_ai_video_storage_provider()
            for job in jobs:
                if job.get("storageKey"):
                    storage_key = str(job.get("storageKey") or "")
                    if storage_key:
                        job["videoUrl"] = storage.get_signed_url(storage_key)
                if job.get("thumbnailStorageKey"):
                    thumb_key = str(job.get("thumbnailStorageKey") or "")
                    if thumb_key:
                        job["thumbnailUrl"] = storage.get_signed_url(thumb_key)
        except Exception:
            pass
    sliced = [_format_ai_video_response(item) for item in jobs]
    return {"jobs": sliced}


@app.get("/api/ai-video/usage")
async def ai_video_usage(request: Request):
    identity = _get_requester_identity(request)
    day_key = datetime.now(timezone.utc).date().isoformat()
    _upsert_usage_row(identity.get("user_id"), identity["requester_key"], day_key)
    row = _db_fetchone("SELECT total_generated FROM ai_video_usage WHERE requester_key=? AND date=?", (identity["requester_key"], day_key)) or {}
    used_today = int(row.get("total_generated") or 0)
    remaining = max(0, AI_VIDEO_DAILY_LIMIT - used_today)
    balance = _get_credit_balance(identity["requester_key"])
    return {
        "dailyLimit": AI_VIDEO_DAILY_LIMIT,
        "usedToday": used_today,
        "remainingToday": remaining,
        "creditBalance": balance,
        "requireCredit": AI_VIDEO_REQUIRE_CREDIT,
    }


@app.get("/api/health/live")
async def health_live():
    return {"status": "ok", "timestamp": _db_now_iso()}


@app.get("/api/health/ready")
async def health_ready():
    db_status = _database_health()
    storage_status = _storage_health()
    provider_configured = bool(os.environ.get("AI_VIDEO_PROVIDER_API_KEY")) or AI_VIDEO_USE_FALLBACK
    overall = "ok" if db_status == "ok" and storage_status == "ok" and provider_configured else "error"
    return {
        "status": overall,
        "appEnv": APP_ENV,
        "database": db_status,
        "storage": storage_status,
        "providerConfigured": provider_configured,
        "timestamp": _db_now_iso(),
    }


@app.get("/api/health")
async def health_full():
    return await health_ready()


def _require_admin(request: Request) -> None:
    if not ADMIN_API_KEY:
        raise HTTPException(status_code=503, detail="Admin API key belum dikonfigurasi")
    key = request.headers.get("X-Admin-Api-Key", "")
    if not key:
        raise HTTPException(status_code=401, detail="Missing admin key")
    if key != ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid admin key")


@app.post("/api/ai-video/jobs/{job_id}/retry")
async def ai_video_retry(job_id: str, request: Request):
    identity = _get_requester_identity(request)
    source_job = _db_get_ai_video_job(job_id)
    if not source_job or source_job.get("requesterKey") != identity["requester_key"]:
        return _ai_error_response(404, "not_found", "Job tidak ditemukan", request)
    if source_job.get("status") != "failed":
        return _ai_error_response(400, "invalid_state", "Hanya job failed yang bisa di-retry", request)
    if source_job.get("errorCategory") in {"safety_rejected", "invalid_prompt"}:
        return _ai_error_response(400, "retry_not_allowed", "Job ini tidak bisa di-retry otomatis", request)
    if int(source_job.get("retryCount") or 0) >= AI_VIDEO_MAX_RETRY:
        return _ai_error_response(400, "retry_limit_exceeded", "Batas retry tercapai", request)

    req = AiVideoGenerateRequest(
        prompt=source_job["prompt"],
        style=source_job["style"],
        aspectRatio=source_job["aspectRatio"],
        duration=int(source_job["duration"]),
        resolution=source_job["resolution"],
        withAudio=bool(source_job["withAudio"]),
    )
    result = await ai_video_generate(req, request)
    if isinstance(result, JSONResponse):
        return result
    new_id = result["jobId"]
    if new_id in ai_video_jobs:
        ai_video_jobs[new_id]["originalJobId"] = source_job["jobId"]
        ai_video_jobs[new_id]["retryCount"] = int(source_job.get("retryCount") or 0) + 1
        _write_ai_video_status(new_id)
    return result


@app.get("/api/admin/ai-video/jobs")
async def admin_ai_video_jobs(
    request: Request,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    _require_admin(request)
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
    total_row = _db_fetchone(f"SELECT COUNT(*) AS total FROM ai_video_jobs {where}", tuple(params)) or {"total": 0}
    rows = _db_fetchall(
        f"SELECT * FROM ai_video_jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        tuple(params + [max(1, min(200, limit)), max(0, offset)]),
    )
    summary_rows = _db_fetchall(f"SELECT status, COUNT(*) AS count FROM ai_video_jobs {where} GROUP BY status", tuple(params))
    return {"jobs": [_format_ai_video_response(_job_row_to_dict(r)) for r in rows], "total": int(total_row.get("total") or 0), "summary": summary_rows}


@app.get("/api/admin/ai-video/jobs/{job_id}")
async def admin_ai_video_job_detail(job_id: str, request: Request):
    _require_admin(request)
    job = _db_get_ai_video_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _format_ai_video_response(job)


@app.post("/api/admin/ai-video/jobs/{job_id}/retry")
async def admin_ai_video_retry(job_id: str, request: Request):
    _require_admin(request)
    source = _db_get_ai_video_job(job_id)
    if not source:
        raise HTTPException(status_code=404, detail="Job not found")
    return await ai_video_retry(job_id, request)


@app.post("/api/admin/ai-video/jobs/{job_id}/cancel")
async def admin_ai_video_cancel(job_id: str, request: Request):
    _require_admin(request)
    job = ai_video_jobs.get(job_id) or _db_get_ai_video_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    prev = job.get("status")
    if prev in {"completed", "failed"}:
        return {"jobId": job_id, "status": prev}
    job["status"] = "failed"
    job["errorCode"] = "cancelled"
    job["errorMessage"] = "Job dibatalkan admin."
    job["failedAt"] = _db_now_iso()
    job["completedAt"] = _db_now_iso()
    ai_video_jobs[job_id] = job
    _write_ai_video_status(job_id)
    _audit_ai_video(job_id, job.get("userId"), "admin_cancel", prev, "failed", {})
    return {"jobId": job_id, "status": "failed"}


def _cleanup_old_ai_video_files() -> Dict[str, int]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=AI_VIDEO_RETENTION_DAYS)
    removed = 0
    scanned = 0
    for name in os.listdir(OUTPUT_DIR):
        if not name.startswith("ai_video_"):
            continue
        scanned += 1
        full = os.path.join(OUTPUT_DIR, name)
        if not os.path.isdir(full):
            continue
        mtime = datetime.fromtimestamp(os.path.getmtime(full), timezone.utc)
        if mtime < cutoff:
            job_id = name.replace("ai_video_", "")
            job = _db_get_ai_video_job(job_id)
            if job and job.get("status") in {"queued", "processing"}:
                continue
            shutil.rmtree(full, ignore_errors=True)
            removed += 1
    return {"scanned": scanned, "removed": removed}


@app.post("/api/admin/ai-video/cleanup")
async def admin_ai_video_cleanup(request: Request):
    _require_admin(request)
    return _cleanup_old_ai_video_files()


@app.post("/api/ai-video/webhook/google-veo")
async def ai_video_google_veo_webhook(request: Request):
    # Webhook placeholder for future provider push events.
    # Keep polling as primary mechanism until webhook contract is finalized.
    secret = request.headers.get("X-AI-Video-Webhook-Secret", "")
    if not AI_VIDEO_WEBHOOK_SECRET or secret != AI_VIDEO_WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Webhook secret tidak valid")
    payload = await request.json()
    return {"ok": True, "received": True, "event": payload.get("event")}


@app.get("/api/saasshorts/voices")
async def saasshorts_voices(
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key"),
):
    """List available ElevenLabs voices."""
    if x_elevenlabs_key:
        try:
            loop = asyncio.get_event_loop()
            voices = await loop.run_in_executor(
                None, get_elevenlabs_voices, x_elevenlabs_key
            )
            if voices:
                return {"voices": voices, "source": "elevenlabs"}
        except Exception:
            pass

    # Fallback to default voices
    return {
        "voices": [
            {"voice_id": vid, "name": name, "category": "default"}
            for name, vid in DEFAULT_VOICES.items()
        ],
        "source": "defaults",
    }
