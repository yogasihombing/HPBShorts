from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import subprocess
import json
import csv
import zipfile
import sys
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Inject skill dir into sys.path so autoshorts can be imported directly
_skill_dir = Path(__file__).parent.parent.parent.parent / "external" / "skill-autoshorts"
if str(_skill_dir) not in sys.path:
    sys.path.insert(0, str(_skill_dir))


SAFE_COMMANDS = {"pick", "list-processed", "transcribe", "analyze"}
SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".m4v", ".webm"}
KNOWN_COMMANDS = [
    "pick",
    "transcribe",
    "analyze",
    "extract",
    "hook",
    "preview",
    "publish",
    "learn",
    "reflect",
    "list-processed",
    "mark-processed",
]
REQUIRED_ENV_KEYS = [
    "GEMINI_API_KEY",
    "UPLOAD_POST_API_KEY",
    "UPLOAD_POST_PROFILE",
    "INPUT_FOLDER",
    "OUTPUT_FOLDER",
    "WHISPER_MODEL",
    "TIMEZONE",
]
REQUIRED_ENV_KEYS_CORE = [
    "INPUT_FOLDER",
    "OUTPUT_FOLDER",
    "WHISPER_MODEL",
    "TIMEZONE",
]
REQUIRED_ENV_KEYS_ANALYZE = [
    "GEMINI_API_KEY",
]
REQUIRED_ENV_KEYS_PUBLISH = [
    "UPLOAD_POST_API_KEY",
    "UPLOAD_POST_PROFILE",
]
ALLOWED_PUBLISH_PLATFORMS = {"tiktok", "instagram", "youtube"}


def _get_bool(name: str, default: bool) -> bool:
    raw = str(os.environ.get(name, str(default))).strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    try:
        val = int(str(os.environ.get(name, default)).strip())
    except Exception:
        return default
    return val if val > 0 else default


def _skill_path() -> Path:
    raw = os.environ.get("AUTOSHORTS_PATH", "external/skill-autoshorts")
    return Path(raw).expanduser()


def _safe_filename(name: str) -> str:
    base = Path(str(name or "")).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip().replace(" ", "_")
    cleaned = cleaned.lstrip(".")
    return cleaned or "video.mp4"


def _resolve_input_folder(skill_root: Path) -> Path:
    env_values = _read_skill_env_file(skill_root / ".env")
    raw = env_values.get("INPUT_FOLDER")
    if raw:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = (skill_root / candidate).resolve()
        return candidate
    return skill_root / "input"


def _resolve_output_folder(skill_root: Path) -> Path:
    env_values = _read_skill_env_file(skill_root / ".env")
    raw = env_values.get("OUTPUT_FOLDER")
    if raw:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = (skill_root / candidate).resolve()
        return candidate
    return skill_root / "output"


def _normalize_video_slug(path: Path) -> str:
    return path.stem.replace(" ", "_")


def _resolve_video_path(video_path: str, input_dir: Path) -> Path:
    raw = str(video_path or "").strip()
    if not raw:
        raise ValueError("video_path_required")
    src = Path(raw).expanduser().resolve()
    if src.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
        raise ValueError("unsupported_extension")
    if not src.exists() or not src.is_file():
        raise FileNotFoundError("video_path_not_found")
    input_root = input_dir.resolve()
    if not str(src).startswith(str(input_root) + os.sep):
        raise PermissionError("video_outside_input_folder")
    return src


def _resolve_video_path_for_command(args: Dict[str, Any], input_dir: Path) -> Path:
    return _resolve_video_path(str((args or {}).get("video_path") or ""), input_dir)


def _probe_video_metadata(path: Path) -> Dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {
            "ffprobe_available": False,
            "duration_sec": None,
            "width": None,
            "height": None,
            "vertical_ok": None,
            "warning": "ffprobe_not_available",
        }
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if proc.returncode != 0:
            return {
                "ffprobe_available": True,
                "duration_sec": None,
                "width": None,
                "height": None,
                "vertical_ok": None,
                "warning": "ffprobe_failed",
            }
        import json

        payload = json.loads(proc.stdout or "{}")
        streams = payload.get("streams") or []
        stream = streams[0] if streams else {}
        width = int(stream.get("width") or 0) or None
        height = int(stream.get("height") or 0) or None
        duration_raw = payload.get("format", {}).get("duration")
        duration = None
        try:
            duration = round(float(duration_raw), 3) if duration_raw is not None else None
        except Exception:
            duration = None
        vertical_ok = None
        if width and height:
            vertical_ok = (height >= width)
        return {
            "ffprobe_available": True,
            "duration_sec": duration,
            "width": width,
            "height": height,
            "vertical_ok": vertical_ok,
            "warning": None if (vertical_ok is None or vertical_ok) else "video_not_vertical_9_16_expected",
        }
    except Exception:
        return {
            "ffprobe_available": True,
            "duration_sec": None,
            "width": None,
            "height": None,
            "vertical_ok": None,
            "warning": "ffprobe_exception",
        }


def _read_skill_env_file(env_path: Path) -> Dict[str, str]:
    if not env_path.exists():
        return {}
    out: Dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip().strip("'").strip('"')
    return out


def sanitize_autoshorts_output(text: str) -> str:
    masked = str(text or "")
    # Generic key/token masks (including common prefixes).
    patterns = [
        r"(AIza[0-9A-Za-z_\-]{10,})",
        r"(sk-[0-9A-Za-z_\-]{10,})",
        r"(Apikey\s+[0-9A-Za-z_\-]{8,})",
        r"([A-Za-z0-9_\-]{24,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,})",
    ]
    for pat in patterns:
        masked = re.sub(pat, "[REDACTED]", masked)
    for key in ("GEMINI_API_KEY", "UPLOAD_POST_API_KEY", "OPENAI_API_KEY", "QWEN_API_KEY"):
        val = os.environ.get(key)
        if val and val in masked:
            masked = masked.replace(val, "[REDACTED]")
    return masked


def _resolve_python_exec(skill_root: Path) -> Tuple[Path | None, bool]:
    venv_python = skill_root / "venv" / "bin" / "python"
    if venv_python.exists():
        return venv_python, True
    return shutil.which("python3"), False


def get_autoshorts_status() -> Dict[str, Any]:
    enabled = _get_bool("AUTOSHORTS_ENABLED", False)
    skill_root = _skill_path()
    autoshorts_py = skill_root / "autoshorts.py"
    env_path = skill_root / ".env"
    ffmpeg_available = shutil.which("ffmpeg") is not None
    python_exec, venv_available = _resolve_python_exec(skill_root)
    env_values = _read_skill_env_file(env_path)
    missing_env = [key for key in REQUIRED_ENV_KEYS if not env_values.get(key)]
    missing_env_core = [key for key in REQUIRED_ENV_KEYS_CORE if not env_values.get(key)]
    missing_env_analyze = [key for key in REQUIRED_ENV_KEYS_ANALYZE if not env_values.get(key)]
    missing_env_publish = [key for key in REQUIRED_ENV_KEYS_PUBLISH if not env_values.get(key)]

    installed = skill_root.exists() and autoshorts_py.exists()
    safe_to_run = bool(enabled and installed and ffmpeg_available and venv_available and len(missing_env_core) == 0)
    analyze_ready = bool(safe_to_run and len(missing_env_analyze) == 0)
    publish_ready = bool(safe_to_run and len(missing_env_publish) == 0 and _get_bool("AUTOSHORTS_ALLOW_PUBLISH", False))
    return {
        "enabled": enabled,
        "installed": installed,
        "skill_path": str(skill_root),
        "ffmpeg_available": ffmpeg_available,
        "venv_available": venv_available,
        "python_available": bool(python_exec),
        "env_available": env_path.exists(),
        "missing_env": missing_env,
        "missing_env_core": missing_env_core,
        "missing_env_analyze": missing_env_analyze,
        "missing_env_publish": missing_env_publish,
        "commands_available": KNOWN_COMMANDS,
        "safe_commands": sorted(SAFE_COMMANDS),
        "safe_to_run": safe_to_run,
        "analyze_ready": analyze_ready,
        "publish_ready": publish_ready,
        "allow_publish": _get_bool("AUTOSHORTS_ALLOW_PUBLISH", False),
        "timeout_sec": _get_int("AUTOSHORTS_TIMEOUT_SEC", 120),
    }


def list_autoshorts_input_videos() -> Dict[str, Any]:
    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    files: List[Dict[str, Any]] = []
    if input_dir.exists() and input_dir.is_dir():
        for p in sorted(input_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file():
                continue
            if p.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
                continue
            probe = _probe_video_metadata(p)
            files.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "size_bytes": p.stat().st_size,
                    "modified_at": int(p.stat().st_mtime),
                    **probe,
                }
            )
    return {
        "input_folder": str(input_dir),
        "supported_extensions": sorted(SUPPORTED_VIDEO_EXTENSIONS),
        "count": len(files),
        "videos": files,
    }


def import_video_to_autoshorts_input(source_path: str, overwrite: bool = False) -> Dict[str, Any]:
    src = Path(str(source_path or "")).expanduser().resolve()
    if not src.exists() or not src.is_file():
        raise FileNotFoundError("source_not_found")
    ext = src.suffix.lower()
    if ext not in SUPPORTED_VIDEO_EXTENSIONS:
        raise ValueError("unsupported_extension")

    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    if not skill_root.exists():
        raise FileNotFoundError("skill_not_installed")
    input_dir = _resolve_input_folder(skill_root)
    input_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _safe_filename(src.name)
    dst = (input_dir / safe_name).resolve()
    if not str(dst).startswith(str(input_dir.resolve())):
        raise ValueError("path_traversal_blocked")
    if dst.exists() and not overwrite:
        raise FileExistsError("destination_exists")
    shutil.copy2(src, dst)

    probe = _probe_video_metadata(dst)
    return {
        "ok": True,
        "copied": True,
        "source_path": str(src),
        "destination_path": str(dst),
        "filename": safe_name,
        "overwrite": bool(overwrite),
        **probe,
    }


def import_uploaded_video_to_autoshorts_input(filename: str, content: bytes, overwrite: bool = False) -> Dict[str, Any]:
    safe_name = _safe_filename(filename or "video.mp4")
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_VIDEO_EXTENSIONS:
        raise ValueError("unsupported_extension")
    if not content:
        raise ValueError("empty_file")

    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    if not skill_root.exists():
        raise FileNotFoundError("skill_not_installed")
    input_dir = _resolve_input_folder(skill_root)
    input_dir.mkdir(parents=True, exist_ok=True)

    dst = (input_dir / safe_name).resolve()
    if not str(dst).startswith(str(input_dir.resolve()) + os.sep):
        raise ValueError("path_traversal_blocked")
    if dst.exists() and not overwrite:
        raise FileExistsError("destination_exists")
    dst.write_bytes(content)

    probe = _probe_video_metadata(dst)
    return {
        "ok": True,
        "copied": True,
        "source_path": None,
        "destination_path": str(dst),
        "filename": safe_name,
        "overwrite": bool(overwrite),
        **probe,
    }


def run_autoshorts_preflight() -> Dict[str, Any]:
    status = get_autoshorts_status()
    checks = {
        "installed": status["installed"],
        "ffmpeg": status["ffmpeg_available"],
        "venv": status["venv_available"],
        "env_file": status["env_available"],
        "required_env_complete": len(status.get("missing_env_core") or []) == 0,
        "enabled": status["enabled"],
    }
    return {
        "ok": bool(all(checks.values())),
        "checks": checks,
        "missing_env": status["missing_env"],
        "safe_to_run": status["safe_to_run"],
    }


def get_autoshorts_output_dir() -> str:
    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    return str(_resolve_output_folder(skill_root))


def get_autoshorts_slug_for_video(video_path: str) -> str:
    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    return _normalize_video_slug(src)


def list_autoshorts_artifacts(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    transcript = (output_dir / slug / "transcript.json").resolve()
    clips = (output_dir / slug / "clips.json").resolve()
    return {
        "ok": True,
        "video_path": str(src),
        "slug": slug,
        "output_dir": str(output_dir),
        "artifacts": {
            "transcript": {
                "path": str(transcript),
                "exists": transcript.exists(),
            },
            "clips": {
                "path": str(clips),
                "exists": clips.exists(),
            },
        },
    }


def read_autoshorts_transcript(video_path: str, limit_segments: int = 20) -> Dict[str, Any]:
    try:
        safe_limit = max(1, min(int(limit_segments or 20), 100))
    except Exception:
        safe_limit = 20
    info = list_autoshorts_artifacts(video_path)
    transcript_meta = info["artifacts"]["transcript"]
    path = Path(transcript_meta["path"])
    if not transcript_meta["exists"]:
        return {**info, "ok": False, "reason": "transcript_not_found", "segments": [], "count": 0, "limit": safe_limit}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {**info, "ok": False, "reason": "transcript_malformed_json", "segments": [], "count": 0, "limit": safe_limit}
    segments_raw = payload.get("segments") if isinstance(payload, dict) else []
    if not isinstance(segments_raw, list):
        segments_raw = []
    out: List[Dict[str, Any]] = []
    for row in segments_raw[:safe_limit]:
        if not isinstance(row, dict):
            continue
        out.append(
            {
                "start": row.get("start"),
                "end": row.get("end"),
                "text": sanitize_autoshorts_output(str(row.get("text") or ""))[:500],
            }
        )
    return {**info, "ok": True, "reason": None, "segments": out, "count": len(out), "limit": safe_limit}


def read_autoshorts_clips(video_path: str, limit_clips: int = 20) -> Dict[str, Any]:
    try:
        safe_limit = max(1, min(int(limit_clips or 20), 100))
    except Exception:
        safe_limit = 20
    info = list_autoshorts_artifacts(video_path)
    clips_meta = info["artifacts"]["clips"]
    path = Path(clips_meta["path"])
    if not clips_meta["exists"]:
        return {**info, "ok": False, "reason": "clips_not_found", "clips": [], "count": 0, "limit": safe_limit}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {**info, "ok": False, "reason": "clips_malformed_json", "clips": [], "count": 0, "limit": safe_limit}
    clips_raw = payload if isinstance(payload, list) else payload.get("clips", []) if isinstance(payload, dict) else []
    if not isinstance(clips_raw, list):
        clips_raw = []
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(clips_raw[:safe_limit], start=1):
        if not isinstance(row, dict):
            continue
        start = row.get("start")
        end = row.get("end")
        duration = row.get("duration")
        if duration is None and isinstance(start, (int, float)) and isinstance(end, (int, float)):
            duration = round(max(0.0, float(end) - float(start)), 3)
        out.append(
            {
                "id": row.get("id") or f"clip_{idx}",
                "start": start,
                "end": end,
                "duration": duration,
                "hook_text": sanitize_autoshorts_output(str(row.get("hook_text") or row.get("hook") or ""))[:500],
                "viral_score": row.get("viral_score") or row.get("score"),
                "reason": sanitize_autoshorts_output(str(row.get("reason") or row.get("selection_reason") or ""))[:500],
            }
        )
    return {**info, "ok": True, "reason": None, "clips": out, "count": len(out), "limit": safe_limit}


def _call_skill_direct(argv: List[str], skill_root: Path) -> Dict[str, Any]:
    """Call autoshorts command directly via Python module import instead of subprocess."""
    skill_str = str(skill_root)
    if skill_str not in sys.path:
        sys.path.insert(0, skill_str)

    env_values = _read_skill_env_file(skill_root / ".env")
    saved_env: Dict[str, Any] = {}
    for k, v in env_values.items():
        saved_env[k] = os.environ.get(k)
        if v:
            os.environ[k] = v

    try:
        import autoshorts as _autoshorts  # type: ignore[import]

        # Refresh module-level path globals from current env so pick/transcribe/analyze
        # use the correct INPUT_FOLDER and OUTPUT_FOLDER.
        _autoshorts.INPUT_FOLDER = Path(
            os.getenv("INPUT_FOLDER", str(skill_root / "input"))
        ).expanduser()
        _autoshorts.OUTPUT_FOLDER = Path(
            os.getenv("OUTPUT_FOLDER", str(skill_root / "output"))
        ).expanduser()

        parser = _autoshorts.build_parser()
        parsed = parser.parse_args(argv)

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        returncode = 0
        try:
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                parsed.func(parsed)
        except SystemExit as exc:
            code = exc.code
            if code is None or code == 0:
                returncode = 0
            else:
                returncode = 1
                if isinstance(code, str):
                    stderr_buf.write(code + "\n")
        except Exception as exc:
            returncode = 1
            stderr_buf.write(f"{type(exc).__name__}: {exc}\n")

        return {
            "ok": returncode == 0,
            "stdout": sanitize_autoshorts_output(stdout_buf.getvalue()),
            "stderr": sanitize_autoshorts_output(stderr_buf.getvalue()),
            "returncode": returncode,
        }
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _run_skill_cli(command_line: List[str], skill_root: Path) -> Dict[str, Any]:
    timeout_sec = _get_int("AUTOSHORTS_TIMEOUT_SEC", 120)
    try:
        proc = subprocess.run(
            command_line,
            cwd=str(skill_root),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env={**os.environ},
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"command_timeout:{timeout_sec}") from exc
    return {
        "ok": proc.returncode == 0,
        "stdout": sanitize_autoshorts_output(proc.stdout),
        "stderr": sanitize_autoshorts_output(proc.stderr),
        "returncode": proc.returncode,
    }


def _resolve_action_context(video_path: str) -> Tuple[Path, Path, Path, Path, str]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    if not status["env_available"]:
        raise RuntimeError("skill_env_missing")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    return skill_root, input_dir, output_dir, src, slug


def _candidate_paths(output_dir: Path, slug: str, clip_id: Any) -> Dict[str, Path]:
    clip_num = str(clip_id).strip()
    base_dir = (output_dir / slug).resolve()
    return {
        "base_dir": base_dir,
        "raw_clip": (base_dir / f"clip_{clip_num}_raw.mp4").resolve(),
        "final_clip": (base_dir / f"clip_{clip_num}_final.mp4").resolve(),
        "preview_image": (base_dir / f"preview_clip_{clip_num}_final.png").resolve(),
    }


def _file_meta(path: Path, url: str | None = None) -> Dict[str, Any]:
    exists = path.exists() and path.is_file()
    size_mb = round((path.stat().st_size / 1_000_000), 3) if exists else 0
    payload: Dict[str, Any] = {
        "exists": exists,
        "path": str(path),
        "size_mb": size_mb,
    }
    if url:
        payload["url"] = url if exists else None
    return payload


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_autoshorts_clip_candidate(video_path: str, clip_id: Any, require_range: bool = True) -> Dict[str, Any]:
    if clip_id is None or str(clip_id).strip() == "":
        raise ValueError("clip_id_required")
    clips_data = read_autoshorts_clips(video_path, limit_clips=500)
    if not clips_data.get("ok"):
        reason = clips_data.get("reason") or "clips_not_ready"
        raise RuntimeError(reason)
    target = str(clip_id).strip()
    candidate = next((c for c in clips_data.get("clips", []) if str(c.get("id")) == target), None)
    if candidate is None:
        raise FileNotFoundError("clip_id_not_found")
    if require_range and (candidate.get("start") is None or candidate.get("end") is None):
        raise RuntimeError("clip_range_missing")
    return {
        "video_path": clips_data.get("video_path"),
        "slug": clips_data.get("slug"),
        "candidate": candidate,
    }


def get_autoshorts_approval_file(video_path: str) -> str:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    return str((output_dir / slug / "approvals.json").resolve())


def _load_approvals_payload(approvals_path: Path, video_path: str) -> Dict[str, Any]:
    if not approvals_path.exists():
        return {"video": video_path, "updated_at": None, "approvals": []}
    try:
        payload = json.loads(approvals_path.read_text(encoding="utf-8"))
    except Exception:
        return {"video": video_path, "updated_at": None, "approvals": []}
    approvals = payload.get("approvals", []) if isinstance(payload, dict) else []
    if not isinstance(approvals, list):
        approvals = []
    return {
        "video": str(payload.get("video") or video_path) if isinstance(payload, dict) else video_path,
        "updated_at": payload.get("updated_at") if isinstance(payload, dict) else None,
        "approvals": [a for a in approvals if isinstance(a, dict)],
    }


def _normalize_note(note: Any) -> str:
    text = str(note or "").strip()
    if len(text) > 500:
        raise ValueError("note_too_long")
    return sanitize_autoshorts_output(text)


def _normalize_short_text(value: Any, max_len: int, field_name: str) -> str:
    text = sanitize_autoshorts_output(str(value or "").strip())
    if len(text) > max_len:
        raise ValueError(f"{field_name}_too_long")
    return text


def _normalize_platforms(platforms: Any) -> List[str]:
    if platforms is None:
        return ["tiktok", "instagram", "youtube"]
    if not isinstance(platforms, list) or len(platforms) == 0:
        raise ValueError("invalid_platforms")
    normalized = []
    for p in platforms:
        v = str(p or "").strip().lower()
        if v not in ALLOWED_PUBLISH_PLATFORMS:
            raise ValueError("invalid_platforms")
        if v not in normalized:
            normalized.append(v)
    return normalized


def _validate_iso_datetime(value: Any) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:
        raise ValueError("invalid_schedule_at")
    return dt.isoformat()


def read_autoshorts_approvals(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    approvals_path = Path(get_autoshorts_approval_file(str(src)))
    payload = _load_approvals_payload(approvals_path, str(src))
    return {
        "ok": True,
        "video": str(src),
        "approval_file": str(approvals_path),
        "updated_at": payload.get("updated_at"),
        "approvals": payload.get("approvals", []),
    }


def update_autoshorts_approval(video_path: str, clip_id: Any, approved: bool, note: Any = None) -> Dict[str, Any]:
    candidate_info = read_autoshorts_clip_candidate(video_path, clip_id, require_range=False)
    src = candidate_info["video_path"]
    cid = str(candidate_info["candidate"]["id"])
    safe_note = _normalize_note(note)
    approvals_path = Path(get_autoshorts_approval_file(src))
    payload = _load_approvals_payload(approvals_path, src)
    approval_items = payload.get("approvals", [])
    now = _now_iso()
    updated = False
    for row in approval_items:
        if str(row.get("clip_id")) == cid:
            row["approved"] = bool(approved)
            row["note"] = safe_note
            row["updated_at"] = now
            updated = True
            break
    if not updated:
        approval_items.append(
            {
                "clip_id": cid,
                "approved": bool(approved),
                "note": safe_note,
                "updated_at": now,
            }
        )
    final_payload = {
        "video": src,
        "updated_at": now,
        "approvals": approval_items,
    }
    approvals_path.parent.mkdir(parents=True, exist_ok=True)
    approvals_path.write_text(json.dumps(final_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, **final_payload, "approval_file": str(approvals_path)}


def bulk_update_autoshorts_approvals(video_path: str, approvals: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(approvals, list) or len(approvals) == 0:
        raise ValueError("approvals_required")
    result = None
    updated_rows: List[Dict[str, Any]] = []
    for row in approvals:
        if not isinstance(row, dict):
            raise ValueError("approval_item_invalid")
        result = update_autoshorts_approval(
            video_path=video_path,
            clip_id=row.get("clip_id"),
            approved=bool(row.get("approved", False)),
            note=row.get("note", ""),
        )
        updated_rows.append(
            {
                "clip_id": str(row.get("clip_id")),
                "approved": bool(row.get("approved", False)),
            }
        )
    return {
        "ok": True,
        "video": result["video"] if result else video_path,
        "updated_at": result["updated_at"] if result else _now_iso(),
        "approval_file": result["approval_file"] if result else get_autoshorts_approval_file(video_path),
        "updated": updated_rows,
        "approvals": result["approvals"] if result else [],
    }


def list_autoshorts_approved_candidates(video_path: str) -> Dict[str, Any]:
    approvals_data = read_autoshorts_approvals(video_path)
    approved = [a for a in approvals_data.get("approvals", []) if bool(a.get("approved"))]
    rejected = [a for a in approvals_data.get("approvals", []) if not bool(a.get("approved"))]
    return {
        "ok": True,
        "video": approvals_data["video"],
        "updated_at": approvals_data.get("updated_at"),
        "approval_file": approvals_data["approval_file"],
        "approved_count": len(approved),
        "rejected_count": len(rejected),
        "approvals": approvals_data.get("approvals", []),
    }


def get_autoshorts_publish_plan_file(video_path: str) -> str:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    return str((output_dir / slug / "publish_plan.json").resolve())


def get_autoshorts_review_bundle_dir(video_path: str) -> str:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    return str((output_dir / slug / "review_bundle").resolve())


def _load_publish_plan(path: Path, video_path: str) -> Dict[str, Any]:
    if not path.exists():
        return {
            "video": video_path,
            "created_at": None,
            "updated_at": None,
            "timezone": os.getenv("TIMEZONE", "Asia/Jakarta"),
            "platforms": ["tiktok", "instagram", "youtube"],
            "items": [],
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "video": video_path,
            "created_at": None,
            "updated_at": None,
            "timezone": os.getenv("TIMEZONE", "Asia/Jakarta"),
            "platforms": ["tiktok", "instagram", "youtube"],
            "items": [],
        }
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        items = []
    return {
        "video": str(payload.get("video") or video_path) if isinstance(payload, dict) else video_path,
        "created_at": payload.get("created_at") if isinstance(payload, dict) else None,
        "updated_at": payload.get("updated_at") if isinstance(payload, dict) else None,
        "timezone": str(payload.get("timezone") or os.getenv("TIMEZONE", "Asia/Jakarta")) if isinstance(payload, dict) else os.getenv("TIMEZONE", "Asia/Jakarta"),
        "platforms": payload.get("platforms") if isinstance(payload, dict) else ["tiktok", "instagram", "youtube"],
        "items": [i for i in items if isinstance(i, dict)],
    }


def build_autoshorts_publish_plan(video_path: str, platforms: Any = None, start_at: Any = None, timezone: Any = None) -> Dict[str, Any]:
    approved_data = list_autoshorts_approved_candidates(video_path)
    approved_items = [a for a in approved_data.get("approvals", []) if bool(a.get("approved"))]
    if len(approved_items) == 0:
        raise RuntimeError("no_approved_candidates")

    target_platforms = _normalize_platforms(platforms)
    tz = str(timezone or os.getenv("TIMEZONE", "Asia/Jakarta")).strip() or "Asia/Jakarta"
    start_iso = _validate_iso_datetime(start_at)
    if start_iso:
        start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    else:
        local_now = datetime.now().astimezone()
        tomorrow = local_now.date().toordinal() + 1
        start_date = datetime.fromordinal(tomorrow).date()
        start_dt = datetime.combine(start_date, datetime.min.time().replace(hour=10), tzinfo=local_now.tzinfo)

    rows = build_autoshorts_review_rows(video_path)
    row_by_id = {str(r.get("clip_id")): r for r in rows}
    out_items: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for idx, ap in enumerate(approved_items):
        cid = str(ap.get("clip_id"))
        row = row_by_id.get(cid)
        if not row:
            continue
        sched = (start_dt + timedelta(days=idx)).isoformat()
        if not row.get("final_clip_exists"):
            warnings.append(f"final_clip_missing:{cid}")
        status = get_autoshorts_candidate_artifacts(video_path, cid)
        final_path = status.get("artifacts", {}).get("final_clip", {}).get("path")
        preview_path = status.get("artifacts", {}).get("preview_image", {}).get("path")
        out_items.append(
            {
                "clip_id": cid,
                "status": "draft",
                "platforms": target_platforms,
                "schedule_at": sched,
                "title": _normalize_short_text(row.get("hook_text", ""), 200, "title"),
                "description": _normalize_short_text((row.get("reason") or ap.get("note") or ""), 2000, "description"),
                "hook_text": _normalize_short_text(row.get("hook_text", ""), 500, "hook_text"),
                "source_final_clip": final_path,
                "preview_image": preview_path,
                "note": _normalize_note(ap.get("note", "")),
            }
        )

    plan_file = Path(get_autoshorts_publish_plan_file(video_path))
    now = _now_iso()
    payload = {
        "video": approved_data["video"],
        "created_at": now,
        "updated_at": now,
        "timezone": tz,
        "platforms": target_platforms,
        "items": out_items,
    }
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    plan_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, **payload, "plan_file": str(plan_file), "warnings": warnings}


def read_autoshorts_publish_plan(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    path = Path(get_autoshorts_publish_plan_file(str(src)))
    payload = _load_publish_plan(path, str(src))
    return {"ok": True, **payload, "plan_file": str(path)}


def read_autoshorts_review_bundle_manifest(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    bundle_dir = Path(get_autoshorts_review_bundle_dir(str(src)))
    manifest_path = (bundle_dir / "manifest.json").resolve()
    if not manifest_path.exists():
        return {
            "ok": False,
            "video": str(src),
            "bundle_dir": str(bundle_dir),
            "manifest_path": str(manifest_path),
            "reason": "bundle_manifest_not_found",
            "files": [],
            "warnings": ["bundle_not_exported"],
        }
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "ok": False,
            "video": str(src),
            "bundle_dir": str(bundle_dir),
            "manifest_path": str(manifest_path),
            "reason": "bundle_manifest_malformed_json",
            "files": [],
            "warnings": ["bundle_manifest_invalid"],
        }
    return {
        "ok": True,
        "video": str(payload.get("video") or str(src)),
        "created_at": payload.get("created_at"),
        "approved_count": int(payload.get("approved_count") or 0),
        "files": payload.get("files") if isinstance(payload.get("files"), list) else [],
        "warnings": payload.get("warnings") if isinstance(payload.get("warnings"), list) else [],
        "bundle_dir": str(bundle_dir),
        "manifest_path": str(manifest_path),
    }


def update_autoshorts_publish_plan_item(video_path: str, clip_id: Any, updates: Dict[str, Any]) -> Dict[str, Any]:
    if clip_id is None or str(clip_id).strip() == "":
        raise ValueError("clip_id_required")
    plan = read_autoshorts_publish_plan(video_path)
    cid = str(clip_id).strip()
    approved = list_autoshorts_approved_candidates(video_path)
    approved_ids = {str(a.get("clip_id")) for a in approved.get("approvals", []) if bool(a.get("approved"))}
    if cid not in approved_ids:
        raise RuntimeError("clip_not_approved")
    items = plan.get("items", [])
    target = next((i for i in items if str(i.get("clip_id")) == cid), None)
    if target is None:
        raise FileNotFoundError("plan_item_not_found")
    up = updates if isinstance(updates, dict) else {}
    if "title" in up:
        target["title"] = _normalize_short_text(up.get("title"), 200, "title")
    if "description" in up:
        target["description"] = _normalize_short_text(up.get("description"), 2000, "description")
    if "schedule_at" in up:
        target["schedule_at"] = _validate_iso_datetime(up.get("schedule_at"))
    if "platforms" in up:
        target["platforms"] = _normalize_platforms(up.get("platforms"))
    now = _now_iso()
    plan["updated_at"] = now
    path = Path(plan["plan_file"])
    save_payload = {
        "video": plan.get("video"),
        "created_at": plan.get("created_at") or now,
        "updated_at": now,
        "timezone": plan.get("timezone") or "Asia/Jakarta",
        "platforms": plan.get("platforms") or ["tiktok", "instagram", "youtube"],
        "items": items,
    }
    path.write_text(json.dumps(save_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, **save_payload, "plan_file": str(path)}


def build_autoshorts_review_bundle(video_path: str, include_previews: bool = True) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)

    approved_data = list_autoshorts_approved_candidates(str(src))
    approved_ids = [str(a.get("clip_id")) for a in approved_data.get("approvals", []) if bool(a.get("approved"))]
    if len(approved_ids) == 0:
        raise RuntimeError("no_approved_candidates")

    out_dir = (output_dir / slug).resolve()
    bundle_dir = Path(get_autoshorts_review_bundle_dir(str(src)))
    bundle_dir.mkdir(parents=True, exist_ok=True)

    files: List[Dict[str, Any]] = []
    warnings: List[str] = []

    report_src = (out_dir / "approval_report.json").resolve()
    report_dst = (bundle_dir / "approval_report.json").resolve()
    report_exists = report_src.exists() and report_src.is_file()
    if report_exists:
        shutil.copy2(report_src, report_dst)
    else:
        warnings.append("approval_report_missing")
    files.append({"type": "approval_report", "path": str(report_dst), "exists": report_exists})

    plan_src = (out_dir / "publish_plan.json").resolve()
    plan_dst = (bundle_dir / "publish_plan.json").resolve()
    plan_exists = plan_src.exists() and plan_src.is_file()
    if plan_exists:
        shutil.copy2(plan_src, plan_dst)
    else:
        warnings.append("publish_plan_missing")
    files.append({"type": "publish_plan", "path": str(plan_dst), "exists": plan_exists})

    if include_previews:
        for cid in approved_ids:
            preview_src = (out_dir / f"preview_clip_{cid}_final.png").resolve()
            preview_dst = (bundle_dir / preview_src.name).resolve()
            exists = preview_src.exists() and preview_src.is_file()
            if exists:
                shutil.copy2(preview_src, preview_dst)
            else:
                warnings.append(f"preview_missing:{cid}")
            files.append({"type": "preview_image", "clip_id": cid, "path": str(preview_dst), "exists": exists})

    readme_path = (bundle_dir / "README.txt").resolve()
    readme_path.write_text(
        "AutoShorts Review Bundle\n"
        "- Ini bundle review lokal (bukan publish).\n"
        "- File berisi kandidat approved + artifact pendukung.\n"
        "- Pastikan publish tetap lewat workflow utama yang aman.\n",
        encoding="utf-8",
    )
    files.append({"type": "readme", "path": str(readme_path), "exists": True})

    manifest = {
        "video": str(src),
        "created_at": _now_iso(),
        "approved_count": len(approved_ids),
        "files": files,
        "warnings": warnings,
    }
    manifest_path = (bundle_dir / "manifest.json").resolve()
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        **manifest,
        "bundle_dir": str(bundle_dir),
        "manifest_path": str(manifest_path),
        "include_previews": bool(include_previews),
    }


def get_autoshorts_review_bundle_zip_path(video_path: str) -> str:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    return str((output_dir / slug / "review_bundle.zip").resolve())


def build_autoshorts_review_bundle_zip(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    bundle_dir = Path(get_autoshorts_review_bundle_dir(str(src)))
    if not bundle_dir.exists() or not bundle_dir.is_dir():
        raise FileNotFoundError("review_bundle_not_found")
    manifest_path = (bundle_dir / "manifest.json").resolve()
    if not manifest_path.exists() or not manifest_path.is_file():
        raise RuntimeError("bundle_manifest_not_found")

    zip_path = Path(get_autoshorts_review_bundle_zip_path(str(src)))
    bundle_root = bundle_dir.resolve()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(bundle_root.rglob("*")):
            if not file_path.is_file():
                continue
            resolved = file_path.resolve()
            if not str(resolved).startswith(str(bundle_root) + os.sep):
                continue
            rel = resolved.relative_to(bundle_root)
            zf.write(resolved, arcname=str(rel))
    return {
        "ok": True,
        "video": str(src),
        "bundle_dir": str(bundle_dir),
        "zip_path": str(zip_path),
        "zip_exists": zip_path.exists(),
        "size_bytes": zip_path.stat().st_size if zip_path.exists() else 0,
    }


def validate_autoshorts_bridge_ready(video_path: str) -> Dict[str, Any]:
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    out_dir = (output_dir / slug).resolve()

    clips_path = (out_dir / "clips.json").resolve()
    approvals_path = (out_dir / "approvals.json").resolve()
    publish_plan_path = (out_dir / "publish_plan.json").resolve()
    bundle_dir = (out_dir / "review_bundle").resolve()

    approved_candidates = 0
    preview_images_ready = False
    warnings: List[str] = []

    if approvals_path.exists():
        try:
            approvals_payload = json.loads(approvals_path.read_text(encoding="utf-8"))
            approvals = approvals_payload.get("approvals", []) if isinstance(approvals_payload, dict) else []
            approved_ids = [str(a.get("clip_id")) for a in approvals if isinstance(a, dict) and bool(a.get("approved"))]
            approved_candidates = len(approved_ids)
            preview_images_ready = all((out_dir / f"preview_clip_{cid}_final.png").exists() for cid in approved_ids) if approved_ids else False
            if approved_ids and not preview_images_ready:
                warnings.append("some_preview_images_missing")
        except Exception:
            warnings.append("approvals_malformed_json")
    else:
        warnings.append("approvals_missing")

    checks = {
        "input_video_exists": src.exists(),
        "clips_json_exists": clips_path.exists(),
        "approvals_exists": approvals_path.exists(),
        "approved_candidates": approved_candidates,
        "publish_plan_exists": publish_plan_path.exists(),
        "review_bundle_exists": bundle_dir.exists() and bundle_dir.is_dir(),
        "preview_images_ready": preview_images_ready,
    }
    ready = bool(
        checks["input_video_exists"]
        and checks["clips_json_exists"]
        and checks["approvals_exists"]
        and checks["approved_candidates"] > 0
    )
    return {
        "ok": True,
        "ready": ready,
        "video": str(src),
        "checks": checks,
        "warnings": warnings,
    }


def build_autoshorts_review_rows(video_path: str) -> List[Dict[str, Any]]:
    clips_data = read_autoshorts_clips(video_path, limit_clips=500)
    if not clips_data.get("ok"):
        reason = clips_data.get("reason") or "clips_not_found"
        raise RuntimeError(reason)
    approvals_data = read_autoshorts_approvals(video_path)
    approval_map = {
        str(a.get("clip_id")): a for a in (approvals_data.get("approvals") or []) if isinstance(a, dict)
    }
    rows: List[Dict[str, Any]] = []
    for clip in clips_data.get("clips", []):
        clip_id = str(clip.get("id"))
        ap = approval_map.get(clip_id)
        approved_val = ap.get("approved") if ap is not None else None
        note_val = str(ap.get("note") or "") if ap is not None else ""
        status = get_autoshorts_candidate_artifacts(video_path, clip_id)
        rows.append(
            {
                "clip_id": clip_id,
                "approved": approved_val,
                "note": note_val,
                "start": clip.get("start"),
                "end": clip.get("end"),
                "duration": clip.get("duration"),
                "hook_text": clip.get("hook_text"),
                "viral_score": clip.get("viral_score"),
                "reason": clip.get("reason"),
                "raw_clip_exists": bool(status.get("artifacts", {}).get("raw_clip", {}).get("exists")),
                "final_clip_exists": bool(status.get("artifacts", {}).get("final_clip", {}).get("exists")),
                "preview_image_exists": bool(status.get("artifacts", {}).get("preview_image", {}).get("exists")),
            }
        )
    return rows


def get_autoshorts_approval_summary(video_path: str) -> Dict[str, Any]:
    rows = build_autoshorts_review_rows(video_path)
    approved = sum(1 for r in rows if r.get("approved") is True)
    rejected = sum(1 for r in rows if r.get("approved") is False)
    pending = sum(1 for r in rows if r.get("approved") is None)
    return {
        "ok": True,
        "video": video_path,
        "summary": {
            "total_candidates": len(rows),
            "approved": approved,
            "rejected": rejected,
            "pending": pending,
        },
    }


def export_autoshorts_approval_report(video_path: str, format: str = "json") -> Dict[str, Any]:
    fmt = str(format or "json").strip().lower()
    if fmt not in {"json", "csv"}:
        raise ValueError("unsupported_report_format")
    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)
    src = _resolve_video_path(video_path, input_dir)
    slug = _normalize_video_slug(src)
    rows = build_autoshorts_review_rows(str(src))
    summary = get_autoshorts_approval_summary(str(src))["summary"]
    out_dir = (output_dir / slug).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = (out_dir / "approval_report.json").resolve()
    payload = {
        "video": str(src),
        "slug": slug,
        "generated_at": _now_iso(),
        "summary": summary,
        "rows": rows,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = None
    if fmt == "csv":
        csv_path = (out_dir / "approval_report.csv").resolve()
        fieldnames = [
            "clip_id", "approved", "note", "start", "end", "duration",
            "hook_text", "viral_score", "reason",
            "raw_clip_exists", "final_clip_exists", "preview_image_exists",
        ]
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    return {
        "ok": True,
        "video": str(src),
        "summary": summary,
        "format": fmt,
        "report_path": str(csv_path if fmt == "csv" else json_path),
        "json_report_path": str(json_path),
        "csv_report_path": str(csv_path) if csv_path else None,
        "rows_count": len(rows),
    }


def run_autoshorts_extract(video_path: str, clip_id: Any) -> Dict[str, Any]:
    skill_root, _input_dir, output_dir, src, slug = _resolve_action_context(video_path)
    candidate_info = read_autoshorts_clip_candidate(video_path, clip_id)
    candidate = candidate_info["candidate"]

    paths = _candidate_paths(output_dir, slug, candidate["id"])
    paths["base_dir"].mkdir(parents=True, exist_ok=True)
    argv = [
        "extract",
        str(src),
        "--start", str(candidate["start"]),
        "--end", str(candidate["end"]),
        "--output", str(paths["raw_clip"]),
    ]
    result = _call_skill_direct(argv, skill_root)
    return {
        "ok": result["ok"],
        "command": "extract",
        "clip_id": candidate["id"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "warnings": [],
        "artifacts": [
            {"type": "raw_clip", "path": str(paths["raw_clip"]), "exists": paths["raw_clip"].exists()},
            {"type": "final_clip", "path": str(paths["final_clip"]), "exists": paths["final_clip"].exists()},
            {"type": "preview_image", "path": str(paths["preview_image"]), "exists": paths["preview_image"].exists()},
        ],
    }


def run_autoshorts_hook(video_path: str, clip_id: Any) -> Dict[str, Any]:
    skill_root, _input_dir, output_dir, _src, slug = _resolve_action_context(video_path)
    candidate_info = read_autoshorts_clip_candidate(video_path, clip_id)
    candidate = candidate_info["candidate"]

    paths = _candidate_paths(output_dir, slug, candidate["id"])
    if not paths["raw_clip"].exists():
        raise FileNotFoundError("raw_clip_not_found")
    hook_text = str(candidate.get("hook_text") or "").strip() or "Hook"
    duration = candidate.get("duration")
    if not isinstance(duration, (int, float)) or duration <= 0:
        start = candidate.get("start")
        end = candidate.get("end")
        if isinstance(start, (int, float)) and isinstance(end, (int, float)):
            duration = max(1.0, min(5.0, float(end) - float(start)))
        else:
            duration = 3.0

    argv = [
        "hook",
        str(paths["raw_clip"]),
        "--text", hook_text,
        "--duration", str(duration),
        "--output", str(paths["final_clip"]),
    ]
    result = _call_skill_direct(argv, skill_root)
    return {
        "ok": result["ok"],
        "command": "hook",
        "clip_id": candidate["id"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "warnings": [],
        "artifacts": [
            {"type": "raw_clip", "path": str(paths["raw_clip"]), "exists": paths["raw_clip"].exists()},
            {"type": "final_clip", "path": str(paths["final_clip"]), "exists": paths["final_clip"].exists()},
            {"type": "preview_image", "path": str(paths["preview_image"]), "exists": paths["preview_image"].exists()},
        ],
    }


def run_autoshorts_preview(video_path: str, clip_id: Any) -> Dict[str, Any]:
    skill_root, _input_dir, output_dir, _src, slug = _resolve_action_context(video_path)
    candidate_info = read_autoshorts_clip_candidate(video_path, clip_id)
    candidate = candidate_info["candidate"]

    paths = _candidate_paths(output_dir, slug, candidate["id"])
    if not paths["final_clip"].exists():
        raise FileNotFoundError("final_clip_not_found")
    argv = [
        "preview",
        str(paths["final_clip"]),
        "--output", str(paths["preview_image"]),
    ]
    result = _call_skill_direct(argv, skill_root)
    return {
        "ok": result["ok"],
        "command": "preview",
        "clip_id": candidate["id"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "warnings": [],
        "artifacts": [
            {"type": "raw_clip", "path": str(paths["raw_clip"]), "exists": paths["raw_clip"].exists()},
            {"type": "final_clip", "path": str(paths["final_clip"]), "exists": paths["final_clip"].exists()},
            {"type": "preview_image", "path": str(paths["preview_image"]), "exists": paths["preview_image"].exists()},
        ],
    }


def get_autoshorts_candidate_artifacts(video_path: str, clip_id: Any) -> Dict[str, Any]:
    candidate_info = read_autoshorts_clip_candidate(video_path, clip_id)
    slug = candidate_info["slug"]
    candidate = candidate_info["candidate"]
    status = get_autoshorts_status()
    skill_root = Path(status["skill_path"])
    output_dir = _resolve_output_folder(skill_root)
    paths = _candidate_paths(output_dir, slug, candidate["id"])
    preview_url = f"/api/autoshorts/preview-image?video_path={quote(str(video_path), safe='')}&clip_id={quote(str(candidate['id']), safe='')}"
    warnings: List[str] = []
    if not paths["raw_clip"].exists():
        warnings.append("raw_clip_missing")
    if not paths["final_clip"].exists():
        warnings.append("final_clip_missing")
    if not paths["preview_image"].exists():
        warnings.append("preview_image_missing")
    return {
        "ok": True,
        "clip_id": candidate["id"],
        "video_path": candidate_info["video_path"],
        "slug": slug,
        "artifacts": {
            "raw_clip": _file_meta(paths["raw_clip"]),
            "final_clip": _file_meta(paths["final_clip"]),
            "preview_image": _file_meta(paths["preview_image"], url=preview_url),
        },
        "warnings": warnings,
    }


def read_autoshorts_preview_image(video_path: str, clip_id: Any) -> Dict[str, Any]:
    data = get_autoshorts_candidate_artifacts(video_path, clip_id)
    preview = data["artifacts"]["preview_image"]
    if not preview.get("exists"):
        return {
            "ok": False,
            "reason": "preview_image_not_found",
            "clip_id": data["clip_id"],
            "path": preview.get("path"),
        }
    return {
        "ok": True,
        "clip_id": data["clip_id"],
        "path": preview.get("path"),
        "content_type": "image/png",
    }


def run_autoshorts_command(command: str, args: Dict[str, Any] | None = None, dry_run: bool = True) -> Dict[str, Any]:
    args = args or {}
    cmd = str(command or "").strip().lower()
    if cmd not in KNOWN_COMMANDS:
        raise ValueError("invalid_command")
    if cmd == "publish" and not _get_bool("AUTOSHORTS_ALLOW_PUBLISH", False):
        raise PermissionError("publish_blocked")
    if cmd not in SAFE_COMMANDS:
        raise PermissionError("unsafe_command")

    status = get_autoshorts_status()
    if not status["installed"]:
        raise FileNotFoundError("skill_not_installed")
    if not status["env_available"]:
        raise RuntimeError("skill_env_missing")

    skill_root = Path(status["skill_path"])
    input_dir = _resolve_input_folder(skill_root)
    output_dir = _resolve_output_folder(skill_root)

    argv: List[str] = [cmd]
    selected_video: Path | None = None
    if cmd in {"transcribe", "analyze"}:
        selected_video = _resolve_video_path_for_command(args, input_dir)
        argv.append(str(selected_video))

    if dry_run:
        artifacts: List[str] = []
        if selected_video is not None:
            slug = _normalize_video_slug(selected_video)
            if cmd == "transcribe":
                artifacts.append(str((output_dir / slug / "transcript.json").resolve()))
            if cmd == "analyze":
                artifacts.append(str((output_dir / slug / "clips.json").resolve()))
        return {"ok": True, "dry_run": True, "command": cmd, "stdout": "", "stderr": "", "artifacts": artifacts, "argv": argv}

    result = _call_skill_direct(argv, skill_root)

    artifacts: List[str] = []
    if selected_video is not None:
        slug = _normalize_video_slug(selected_video)
        transcript = (output_dir / slug / "transcript.json").resolve()
        clips = (output_dir / slug / "clips.json").resolve()
        if transcript.exists():
            artifacts.append(str(transcript))
        if clips.exists():
            artifacts.append(str(clips))
    return {
        "ok": result["ok"],
        "dry_run": False,
        "command": cmd,
        "argv": argv,
        "returncode": result["returncode"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "artifacts": artifacts,
    }
