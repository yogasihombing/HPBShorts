#!/usr/bin/env python3
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "worker_cutover_reports"
OUT_DIR = ROOT / "docs" / "refactor"


def latest_report() -> Path | None:
    files = sorted(REPORT_DIR.glob("worker_cutover_report_*.md"))
    return files[-1] if files else None


def parse_overall(report_path: Path | None) -> str:
    if report_path is None or not report_path.exists():
        return "NEEDS_EVIDENCE"
    text = report_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"- Overall status:\s*([A-Z_]+)", text)
    if not m:
        return "NEEDS_EVIDENCE"
    return m.group(1).strip().upper()


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def decide(evidence_status: str, rollback_used: bool, legacy_log_found: bool, ops_confirmed: bool) -> tuple[str, str]:
    if evidence_status == "NEEDS_EVIDENCE":
        return "NEEDS_EVIDENCE", "Evidence report missing or incomplete"
    if rollback_used:
        return "KEEP_LEGACY", "Rollback was used during observation"
    if legacy_log_found:
        return "KEEP_LEGACY", "Legacy worker log detected during observation"
    if evidence_status == "NOT_READY":
        return "EXTEND_OBSERVATION", "Evidence not ready"
    if not ops_confirmed:
        return "EXTEND_OBSERVATION", "Ops confirmation not completed"
    if evidence_status == "READY" and not legacy_log_found and ops_confirmed:
        return "DEPRECATE_LEGACY_WORKER", "Stable evidence with no legacy usage and ops confirmation"
    return "EXTEND_OBSERVATION", "Additional observation required"


def main() -> int:
    obs_env = os.environ.get("OBSERVATION_ENV", "staging")
    obs_hours = os.environ.get("OBSERVATION_HOURS", "24")
    legacy_log_found = truthy(os.environ.get("LEGACY_LOG_FOUND"))
    rollback_used = truthy(os.environ.get("ROLLBACK_USED"))
    ops_confirmed = truthy(os.environ.get("OPS_CONFIRMED_NO_LEGACY"))

    report_path_env = os.environ.get("EVIDENCE_REPORT_PATH")
    report_path = Path(report_path_env) if report_path_env else latest_report()

    evidence_status = parse_overall(report_path)
    decision, reason = decide(evidence_status, rollback_used, legacy_log_found, ops_confirmed)

    risk_level = "high"
    if decision in {"DEPRECATE_LEGACY_WORKER", "READY_FOR_LEGACY_CLEANUP"}:
        risk_level = "low"
    elif decision == "EXTEND_OBSERVATION":
        risk_level = "medium"

    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUT_DIR / f"phase6y_observation_summary_{ts}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Phase 6Y Observation Summary",
        "",
        f"- Generated at: {dt.datetime.now().isoformat()}",
        f"- Observation environment: {obs_env}",
        f"- Observation duration (hours): {obs_hours}",
        f"- Evidence report: {report_path if report_path else 'MISSING'}",
        f"- Evidence status: {evidence_status}",
        f"- Legacy log found: {legacy_log_found}",
        f"- Rollback used: {rollback_used}",
        f"- Ops confirmed no legacy: {ops_confirmed}",
        f"- Risk level: {risk_level}",
        "",
        "## Decision",
        f"- Recommended decision: {decision}",
        f"- Reason: {reason}",
        "",
        "## Next Steps",
    ]

    if decision == "NEEDS_EVIDENCE":
        lines.append("- Collect staging/production evidence report first.")
    elif decision == "KEEP_LEGACY":
        lines.append("- Keep legacy worker path active and assign owner for non-AI flow migration.")
    elif decision == "EXTEND_OBSERVATION":
        lines.append("- Extend observation 24-72h and collect additional logs/evidence.")
    elif decision == "DEPRECATE_LEGACY_WORKER":
        lines.append("- Mark legacy worker mode deprecated, keep rollback toggle available.")
    else:
        lines.append("- Proceed to final cleanup gate after sign-off.")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"summary={out_path}")
    print(f"decision={decision}")
    print(f"evidence_status={evidence_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
