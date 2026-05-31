from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple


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


def _resolve_video_path_for_command(args: Dict[str, Any], input_dir: Path) -> Path:
    raw = str((args or {}).get("video_path") or "").strip()
    if not raw:
        raise ValueError("video_path_required")
    src = Path(raw).expanduser().resolve()
    if not src.exists() or not src.is_file():
        raise FileNotFoundError("video_path_not_found")
    if src.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
        raise ValueError("unsupported_extension")
    input_root = input_dir.resolve()
    if not str(src).startswith(str(input_root) + os.sep) and str(src) != str(input_root):
        raise PermissionError("video_outside_input_folder")
    return src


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

    installed = skill_root.exists() and autoshorts_py.exists()
    safe_to_run = bool(enabled and installed and ffmpeg_available and venv_available and len(missing_env) == 0)
    return {
        "enabled": enabled,
        "installed": installed,
        "skill_path": str(skill_root),
        "ffmpeg_available": ffmpeg_available,
        "venv_available": venv_available,
        "python_available": bool(python_exec),
        "env_available": env_path.exists(),
        "missing_env": missing_env,
        "commands_available": KNOWN_COMMANDS,
        "safe_commands": sorted(SAFE_COMMANDS),
        "safe_to_run": safe_to_run,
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


def run_autoshorts_preflight() -> Dict[str, Any]:
    status = get_autoshorts_status()
    checks = {
        "installed": status["installed"],
        "ffmpeg": status["ffmpeg_available"],
        "venv": status["venv_available"],
        "env_file": status["env_available"],
        "required_env_complete": len(status["missing_env"]) == 0,
        "enabled": status["enabled"],
    }
    return {
        "ok": bool(all(checks.values())),
        "checks": checks,
        "missing_env": status["missing_env"],
        "safe_to_run": status["safe_to_run"],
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
    python_exec, _venv = _resolve_python_exec(skill_root)
    if not python_exec:
        raise RuntimeError("python_not_found")

    command_line: List[str] = [str(python_exec), str(skill_root / "autoshorts.py"), cmd]
    selected_video: Path | None = None
    if cmd in {"transcribe", "analyze"}:
        selected_video = _resolve_video_path_for_command(args, input_dir)
        command_line.append(str(selected_video))

    if dry_run:
        artifacts: List[str] = []
        if selected_video is not None:
            slug = _normalize_video_slug(selected_video)
            if cmd == "transcribe":
                artifacts.append(str((output_dir / slug / "transcript.json").resolve()))
            if cmd == "analyze":
                artifacts.append(str((output_dir / slug / "clips.json").resolve()))
        return {"ok": True, "dry_run": True, "command": cmd, "stdout": "", "stderr": "", "artifacts": artifacts, "argv": command_line}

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
        "ok": proc.returncode == 0,
        "dry_run": False,
        "command": cmd,
        "argv": command_line,
        "returncode": proc.returncode,
        "stdout": sanitize_autoshorts_output(proc.stdout),
        "stderr": sanitize_autoshorts_output(proc.stderr),
        "artifacts": artifacts,
    }
