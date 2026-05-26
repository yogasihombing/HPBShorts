#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "refactor" / "phase6v_worker_mode_repo_report.md"
KEYWORDS = [
    "WORKER_MODE",
    "worker_runner.py",
    "legacy_worker_adapter",
    "legacy worker",
]

SCAN_PATHS = [
    "backend",
    "scripts",
    "deploy",
    "docs",
    "tests",
    "README.md",
    "docker-compose.yml",
    "docker-compose.prod.yml",
    "docker-compose.override.yml",
    ".env.example",
    ".env.staging.example",
    ".env.production.example",
]


@dataclass
class Finding:
    path: str
    line: int
    text: str
    category: str
    recommendation: str


def categorize(path: str) -> str:
    if path.startswith("backend/"):
        return "code"
    if path.startswith("scripts/"):
        return "scripts"
    if path.startswith("tests/"):
        return "tests"
    if path.startswith("docs/") or path == "README.md":
        return "docs"
    if path.startswith("docker-compose"):
        return "docker/compose"
    if path.startswith(".env"):
        return "env template"
    if path.startswith("deploy/"):
        return "docker/compose"
    return "manual review"


def recommendation(path: str, text: str) -> str:
    low = text.lower()
    if path.startswith(".env"):
        if "worker_mode=legacy" in low:
            return "update default"
        return "keep"
    if "legacy_worker_adapter" in low or "legacy worker mode" in low:
        return "manual review"
    if "worker_mode" in low:
        return "keep"
    return "docs update" if path.startswith("docs/") or path == "README.md" else "manual review"


def iter_files() -> Iterable[Path]:
    for item in SCAN_PATHS:
        p = ROOT / item
        if not p.exists():
            continue
        if p.is_file():
            yield p
            continue
        for f in p.rglob("*"):
            if f.is_file():
                yield f


def scan() -> List[Finding]:
    out: List[Finding] = []
    for f in iter_files():
        rel = str(f.relative_to(ROOT))
        if ".git/" in rel or "node_modules/" in rel or "__pycache__/" in rel:
            continue
        try:
            lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            if any(k.lower() in line.lower() for k in KEYWORDS):
                out.append(
                    Finding(
                        path=rel,
                        line=i,
                        text=line.strip(),
                        category=categorize(rel),
                        recommendation=recommendation(rel, line),
                    )
                )
    return out


def write_report(findings: List[Finding]) -> None:
    grouped = {}
    for f in findings:
        grouped.setdefault(f.category, []).append(f)
    lines = [
        "# Phase 6V Worker Mode Repo Report",
        "",
        f"Total findings: {len(findings)}",
        "",
    ]
    for cat in ["code", "docker/compose", "env template", "scripts", "docs", "tests", "manual review"]:
        items = grouped.get(cat, [])
        if not items:
            continue
        lines.append(f"## {cat}")
        for it in items:
            lines.append(f"- `{it.path}:{it.line}` | `{it.text}` | recommendation: `{it.recommendation}`")
        lines.append("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    findings = scan()
    write_report(findings)
    print(f"[worker-mode-report] wrote {OUT}")
    print(f"[worker-mode-report] findings={len(findings)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

