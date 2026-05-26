#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, Tuple

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "worker_cutover_reports"

CHECK_NAMES = {
    "worker_mode": "Worker mode ai_video",
    "legacy_mode": "Legacy mode not active",
    "health_live": "App health live",
    "health_ready": "App health ready",
    "smoke": "Smoke AI video",
    "video": "Video serving",
    "scanner": "Scanner readiness",
    "docker": "Docker/process evidence",
}

CRITICAL_KEYS = ["worker_mode", "legacy_mode", "health_live", "health_ready", "scanner"]


def latest_report() -> Path | None:
    files = sorted(REPORT_DIR.glob("worker_cutover_report_*.md"))
    return files[-1] if files else None


def parse_report(path: Path) -> Tuple[str | None, Dict[str, str]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    overall_match = re.search(r"- Overall status:\s*([A-Z_]+)", text)
    overall = overall_match.group(1).strip() if overall_match else None

    checks: Dict[str, str] = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) < 2:
            continue
        check_name = cols[0]
        result = cols[1].upper()
        for key, expected in CHECK_NAMES.items():
            if check_name == expected:
                checks[key] = result
    return overall, checks


def evaluate(overall: str | None, checks: Dict[str, str]) -> Tuple[str, str, int]:
    if overall is None or not checks:
        return "NEEDS_EVIDENCE", "Report missing or incomplete checklist", 3

    for key in CRITICAL_KEYS:
        if checks.get(key) != "PASS":
            return "NOT_READY", f"Critical check failed: {CHECK_NAMES[key]}={checks.get(key, 'MISSING')}", 2

    smoke_result = checks.get("smoke", "MISSING")
    if smoke_result not in {"PASS", "SKIPPED"}:
        return "NOT_READY", f"Smoke check not acceptable: {smoke_result}", 2

    video_result = checks.get("video", "MISSING")
    if video_result not in {"PASS", "SKIPPED"}:
        return "NOT_READY", f"Video serving check not acceptable: {video_result}", 2

    docker_result = checks.get("docker", "MISSING")
    if docker_result == "NEEDS_REVIEW":
        return "NEEDS_REVIEW", "Docker/process evidence requires manual review", 1
    if docker_result == "FAIL":
        return "NOT_READY", "Docker/process evidence failed", 2

    if overall == "READY":
        return "READY", "All critical checks PASS", 0
    if overall == "NEEDS_REVIEW":
        return "NEEDS_REVIEW", "Overall report requires review", 1
    if overall == "NOT_READY":
        return "NOT_READY", "Overall report not ready", 2

    return "NEEDS_EVIDENCE", f"Unknown overall status: {overall}", 3


def main() -> int:
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_report()
    if arg is None or not arg.exists():
        print("status=NEEDS_EVIDENCE")
        print("reason=No worker cutover report found")
        return 3

    overall, checks = parse_report(arg)
    status, reason, code = evaluate(overall, checks)

    print(f"report={arg}")
    print(f"overall={overall or 'MISSING'}")
    for key, label in CHECK_NAMES.items():
        print(f"check.{key}={checks.get(key, 'MISSING')}")
    print(f"status={status}")
    print(f"reason={reason}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
