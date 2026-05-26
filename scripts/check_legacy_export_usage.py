#!/usr/bin/env python3
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]

ALLOWLIST_APP_IMPORT = {
    "tests/test_legacy_compatibility_wrappers.py",
    "tests/test_ai_video_legacy_compatibility.py",
    "tests/test_modular_endpoint_ownership.py",
}
ALLOWLIST_LEGACY_APP = {
    "tests/test_legacy_compatibility_wrappers.py",
    "tests/test_ai_video_legacy_compatibility.py",
    "tests/test_modular_endpoint_ownership.py",
}
ALLOWLIST_WORKER_LEGACY = {
    "backend/app/workers/legacy_worker_adapter.py",
}
REVIEW_ALLOWLIST_LEGACY_APP = set()

TARGET_DIRS = ["tests", "scripts", "backend"]
TARGET_FILES = ["app.py", "worker_runner.py"]


def iter_files():
    seen = set()
    for d in TARGET_DIRS:
        p = ROOT / d
        if p.exists():
            for f in p.rglob("*.py"):
                rp = str(f.relative_to(ROOT))
                if rp not in seen:
                    seen.add(rp)
                    yield f
    for f in TARGET_FILES:
        p = ROOT / f
        if p.exists():
            rp = str(p.relative_to(ROOT))
            if rp not in seen:
                seen.add(rp)
                yield p


def read_lines(path: Path) -> List[str]:
    return path.read_text(encoding="utf-8", errors="ignore").splitlines()


def check_app_exports() -> Tuple[bool, str]:
    app_file = ROOT / "app.py"
    if not app_file.exists():
        return False, "app.py missing"
    tree = ast.parse(app_file.read_text(encoding="utf-8"), filename=str(app_file))
    all_list = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "__all__":
                    if isinstance(node.value, (ast.List, ast.Tuple)):
                        all_list = []
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                all_list.append(elt.value)
    if all_list is None:
        return False, "app.py __all__ not found"
    if all_list != ["app"]:
        return False, f"app.py __all__ must be ['app'], got {all_list}"
    return True, "ok"


def main() -> int:
    findings: List[str] = []
    allowed_legacy: List[str] = []
    not_ready: List[str] = []
    needs_review: List[str] = []

    # Rule 1: app.py exports app only.
    ok, msg = check_app_exports()
    if not ok:
        not_ready.append(f"app.py export violation: {msg}")

    # Rule 2: main.py must not import legacy_app.
    main_text = "\n".join(read_lines(ROOT / "backend/app/main.py"))
    if "legacy_app" in main_text:
        not_ready.append("backend/app/main.py imports legacy_app")

    for f in iter_files():
        rel = str(f.relative_to(ROOT))
        if rel == "scripts/check_legacy_export_usage.py":
            continue
        lines = read_lines(f)
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if s.startswith("#"):
                continue
            if re.search(r"^import\s+app\b", s) or re.search(r"^from\s+app\s+import\s+", s):
                findings.append(f"{rel}:{i} import app -> use backend.app.main app")
                if rel not in ALLOWLIST_APP_IMPORT:
                    not_ready.append(f"{rel}:{i} disallowed import app")
            if re.search(r"^from\s+backend\.app\.compat\.legacy_exports\s+import\s+|^import\s+backend\.app\.compat\.legacy_exports\b", s):
                findings.append(f"{rel}:{i} compat import")
                if rel != "app.py":
                    not_ready.append(f"{rel}:{i} disallowed compat import")
            if re.search(r"^from\s+backend\.app\.legacy_app\s+import\s+|^import\s+backend\.app\.legacy_app\b", s):
                findings.append(f"{rel}:{i} legacy_app import")
                if rel in ALLOWLIST_WORKER_LEGACY:
                    allowed_legacy.append(f"{rel}:{i} (isolated non-AI legacy worker flow)")
                elif rel.startswith("backend/app/workers") and rel not in ALLOWLIST_WORKER_LEGACY:
                    not_ready.append(f"{rel}:{i} worker imports legacy_app outside adapter")
                elif rel.startswith("scripts/"):
                    needs_review.append(f"{rel}:{i} legacy_app import in scripts")
                elif rel in REVIEW_ALLOWLIST_LEGACY_APP:
                    needs_review.append(f"{rel}:{i} legacy_app transitional import (migrate next)")
                elif rel not in ALLOWLIST_LEGACY_APP and rel not in ALLOWLIST_WORKER_LEGACY:
                    not_ready.append(f"{rel}:{i} disallowed legacy_app import")

    # Rule 5: legacy_ai_video_adapter.py must not import legacy_app anymore.
    adapter_file = ROOT / "backend/app/services/legacy_ai_video_adapter.py"
    if adapter_file.exists():
        adapter_text = "\n".join(read_lines(adapter_file))
        if re.search(r"^from\s+backend\.app\.legacy_app\s+import\s+|^import\s+backend\.app\.legacy_app\b", adapter_text, re.MULTILINE):
            not_ready.append("backend/app/services/legacy_ai_video_adapter.py still imports legacy_app")

    # Rule 6: ai_video_compat transitional shim must not import legacy_app.
    compat_file = ROOT / "backend/app/services/legacy/ai_video_compat.py"
    if compat_file.exists():
        compat_text = "\n".join(read_lines(compat_file))
        if re.search(r"^from\s+backend\.app\.legacy_app\s+import\s+|^import\s+backend\.app\.legacy_app\b", compat_text, re.MULTILINE):
            not_ready.append("backend/app/services/legacy/ai_video_compat.py still imports legacy_app")

    # Rule 4: worker_runner.py must not import app/legacy for AI video path.
    wr = "\n".join(read_lines(ROOT / "worker_runner.py"))
    if "import app" in wr or "legacy_app" in wr:
        not_ready.append("worker_runner.py imports app/legacy_app")

    # Rule 7: worker mode default must not explicitly stay on legacy in templates/compose.
    worker_mode_files = [
        ".env.example",
        ".env.staging.example",
        ".env.production.example",
        "docker-compose.yml",
        "docker-compose.prod.yml",
        "docker-compose.override.yml",
    ]
    for rel in worker_mode_files:
        p = ROOT / rel
        if not p.exists():
            continue
        text = "\n".join(read_lines(p)).lower()
        if "worker_mode=legacy" in text or "worker_mode: legacy" in text:
            needs_review.append(f"{rel} sets WORKER_MODE=legacy")

    # Rule 8: runner internal default should be ai_video, not legacy.
    runner_file = ROOT / "backend/app/workers/runner.py"
    if runner_file.exists():
        runner_text = "\n".join(read_lines(runner_file)).lower()
        if 'os.environ.get("worker_mode") or "legacy"' in runner_text:
            needs_review.append("backend/app/workers/runner.py internal default still legacy")

    print("[Legacy Runtime Dependency Scan]")
    for item in findings:
        print("-", item)
    if allowed_legacy:
        print("\n[Allowed legacy dependency reason]")
        for item in allowed_legacy:
            print("-", item)

    if not_ready:
        print("\nNOT_READY")
        for item in not_ready:
            print("-", item)
        return 2

    if needs_review:
        print("\nNEEDS_REVIEW")
        for item in needs_review:
            print("-", item)
        return 1

    print("\nREADY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
