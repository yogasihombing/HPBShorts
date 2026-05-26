import glob
import os
import re
import sys

REPORT_DIR = "go_live_reports"


def find_latest_report() -> str:
    files = sorted(glob.glob(os.path.join(REPORT_DIR, "go_live_report_*.md")))
    if not files:
        raise FileNotFoundError("No go-live report found in go_live_reports/")
    return files[-1]


def parse_checklist(md: str):
    rows = {}
    in_table = False
    for line in md.splitlines():
        if line.strip() == "## Checklist Result":
            in_table = True
            continue
        if in_table and line.startswith("## "):
            break
        if not in_table:
            continue
        if not line.startswith("|"):
            continue
        if "---" in line:
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 3:
            continue
        check, result, notes = parts[0], parts[1], parts[2]
        if check.lower() == "check":
            continue
        rows[check] = {"result": result, "notes": notes}
    return rows


def main() -> int:
    try:
        report = find_latest_report()
    except FileNotFoundError as exc:
        print(str(exc))
        return 2

    with open(report, "r", encoding="utf-8") as f:
        content = f.read()

    rows = parse_checklist(content)
    critical = [
        "Docker stack running",
        "Internal health ready",
        "Public HTTPS ready",
        "Fallback smoke",
        "Backup check",
        "Env validation",
    ]

    failed = []
    for name in critical:
        res = rows.get(name, {}).get("result", "MISSING")
        if res != "PASS":
            failed.append((name, res))

    real_provider = rows.get("Real provider smoke", {}).get("result", "SKIPPED")

    if failed:
        status = "NOT READY"
        code = 2
    elif real_provider == "PASS":
        status = "READY"
        code = 0
    elif real_provider == "SKIPPED":
        status = "NEEDS REVIEW"
        code = 1
    elif real_provider == "FAIL":
        status = "NEEDS REVIEW"
        code = 1
    else:
        status = "NEEDS REVIEW"
        code = 1

    print(f"Report: {report}")
    print(f"Status: {status}")
    if failed:
        print("Failed critical checks:")
        for name, res in failed:
            print(f"- {name}: {res}")

    return code


if __name__ == "__main__":
    raise SystemExit(main())
