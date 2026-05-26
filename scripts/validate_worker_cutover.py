#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import sys
import types
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "backend" / "app" / "workers" / "runner.py"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _ensure_pkg(name: str) -> None:
    if name in sys.modules:
        return
    mod = types.ModuleType(name)
    mod.__path__ = []  # package marker
    sys.modules[name] = mod


def _load_runner_module():
    _ensure_pkg("backend")
    _ensure_pkg("backend.app")
    _ensure_pkg("backend.app.workers")

    ai_mod = types.ModuleType("backend.app.workers.ai_video_worker")

    async def run_ai_video_job(_job_id: str):
        return None

    ai_mod.run_ai_video_job = run_ai_video_job
    sys.modules["backend.app.workers.ai_video_worker"] = ai_mod

    legacy_mod = types.ModuleType("backend.app.workers.legacy_worker_adapter")

    async def legacy_main():
        return None

    legacy_mod.main = legacy_main
    sys.modules["backend.app.workers.legacy_worker_adapter"] = legacy_mod

    module_name = "backend.app.workers.runner"
    spec = importlib.util.spec_from_file_location(module_name, RUNNER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load worker runner module")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


async def _run_case(mode: str | None, legacy_enabled: str | None, expect_code: int, expect_text: str | None = None) -> bool:
    runner = _load_runner_module()

    env = {}
    if mode is not None:
        env["WORKER_MODE"] = mode
    else:
        env.pop("WORKER_MODE", None)
    env["AI_VIDEO_JOB_ID"] = "cutover-job"
    if legacy_enabled is not None:
        env["LEGACY_WORKER_ENABLED"] = legacy_enabled

    buf = io.StringIO()
    with redirect_stdout(buf):
        old = os.environ.copy()
        try:
            os.environ.update(env)
            if mode is None and "WORKER_MODE" in os.environ:
                del os.environ["WORKER_MODE"]
            code = await runner.run()
        finally:
            os.environ.clear()
            os.environ.update(old)

    output = buf.getvalue()
    if code != expect_code:
        return False
    if expect_text and expect_text not in output:
        return False
    return True


def main() -> int:
    mode = os.environ.get("WORKER_MODE", "")
    legacy_enabled = os.environ.get("LEGACY_WORKER_ENABLED", "")
    validate_legacy = _truthy(os.environ.get("VALIDATE_LEGACY_WORKER"))

    print(f"[cutover] WORKER_MODE={mode or '<unset>'}")
    print(f"[cutover] LEGACY_WORKER_ENABLED={legacy_enabled or '<unset>'}")
    print(f"[cutover] VALIDATE_LEGACY_WORKER={validate_legacy}")

    checks = [
        asyncio.run(_run_case(None, "false", 0)),
        asyncio.run(_run_case("ai_video", "false", 0)),
        asyncio.run(_run_case("invalid_mode", "false", 1, "Unsupported WORKER_MODE")),
    ]

    if validate_legacy:
        checks.extend(
            [
                asyncio.run(_run_case("legacy", "false", 1, "LEGACY_WORKER_ENABLED must be true")),
                asyncio.run(_run_case("legacy", "true", 0, "Legacy worker mode is isolated/deprecated")),
            ]
        )

    if all(checks):
        print("[cutover] PASS")
        return 0

    print("[cutover] FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
