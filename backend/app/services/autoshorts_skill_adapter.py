from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple


SAFE_COMMANDS = {"pick", "list-processed"}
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
    python_exec, _venv = _resolve_python_exec(skill_root)
    if not python_exec:
        raise RuntimeError("python_not_found")

    command_line: List[str] = [str(python_exec), str(skill_root / "autoshorts.py"), cmd]
    # conservative arg encoding: only allow --key value pairs from scalar values.
    for key, value in sorted(args.items()):
        safe_key = re.sub(r"[^a-zA-Z0-9_\-]", "", str(key))
        if not safe_key:
            continue
        if isinstance(value, bool):
            if value:
                command_line.append(f"--{safe_key}")
        else:
            command_line.extend([f"--{safe_key}", str(value)])

    if dry_run:
        return {"ok": True, "dry_run": True, "command": command_line, "stdout": "", "stderr": ""}

    timeout_sec = _get_int("AUTOSHORTS_TIMEOUT_SEC", 120)
    proc = subprocess.run(
        command_line,
        cwd=str(skill_root),
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        env={**os.environ},
    )
    return {
        "ok": proc.returncode == 0,
        "dry_run": False,
        "command": command_line,
        "returncode": proc.returncode,
        "stdout": sanitize_autoshorts_output(proc.stdout),
        "stderr": sanitize_autoshorts_output(proc.stderr),
    }

