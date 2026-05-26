#!/usr/bin/env python3
"""Check whether tests are ready for `app.py` thin-wrapper switch."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Dict, List, Set

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

ALLOWLIST = {
    "tests/test_legacy_compatibility_wrappers.py",
    "tests/test_modular_endpoint_ownership.py",
    "tests/test_ai_video_legacy_compatibility.py",
}

CRITICAL = {
    "_init_ai_video_db",
    "_db_execute",
    "_db_fetchone",
    "_db_fetchall",
    "_db_now_iso",
    "_db_get_ai_video_job",
    "_write_ai_video_status",
    "_get_credit_balance",
    "_adjust_credit",
    "_run_ai_video_job",
    "_get_ai_video_storage_provider",
    "ai_video_jobs",
    "GoogleVeoVideoProvider",
    "LocalStorageProvider",
    "S3CompatibleStorageProvider",
}

SUGGESTIONS = {
    "_init_ai_video_db": "use backend.app.db.session.initialize_database_if_needed",
    "_db_execute": "use AiVideoRepository methods",
    "_db_fetchone": "use AiVideoRepository.get_job/get_usage",
    "_db_fetchall": "use AiVideoRepository.list_history/list_admin_jobs",
    "_db_now_iso": "use datetime.now(timezone.utc).isoformat()",
    "_db_get_ai_video_job": "use AiVideoRepository.get_job",
    "_write_ai_video_status": "assert via repository/endpoint response instead",
    "_get_credit_balance": "use AiVideoCreditService.get_balance",
    "_adjust_credit": "use AiVideoCreditService.deduct_credit/refund_credit",
    "_run_ai_video_job": "use AiVideoJobRunner.run_job",
    "_get_ai_video_storage_provider": "patch backend.app.storage.factory.get_ai_video_storage or runner methods",
    "ai_video_jobs": "seed data via AiVideoRepository.create_job",
    "GoogleVeoVideoProvider": "use backend.app.providers.ai_video.google_veo.GoogleVeoVideoProvider",
    "LocalStorageProvider": "use backend.app.storage.local.LocalStorageProvider",
    "S3CompatibleStorageProvider": "use backend.app.storage.s3.S3CompatibleStorageProvider",
}


def scan_file(path: Path) -> Dict[str, Set[str]]:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    imported_from_app: Set[str] = set()
    app_aliases: Set[str] = set()
    app_attrs: Set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for name in node.names:
                if name.name == "app":
                    app_aliases.add(name.asname or "app")
        elif isinstance(node, ast.ImportFrom):
            if node.module == "app":
                for name in node.names:
                    imported_from_app.add(name.name)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id in app_aliases:
                app_attrs.add(node.attr)

    return {
        "from_app": imported_from_app,
        "app_attrs": app_attrs,
    }


def main() -> int:
    findings: List[str] = []
    critical_hits: List[str] = []

    for test_file in sorted(TESTS.glob("test_*.py")):
        rel = str(test_file.relative_to(ROOT))
        result = scan_file(test_file)
        symbols = sorted(result["from_app"] | result["app_attrs"])
        if symbols:
            findings.append(f"{rel}: {', '.join(symbols)}")

        if rel in ALLOWLIST:
            continue

        bad = sorted(set(symbols) & CRITICAL)
        if bad:
            for symbol in bad:
                suggestion = SUGGESTIONS.get(symbol, "migrate to modular layer")
                critical_hits.append(f"{rel}: {symbol} -> {suggestion}")

    print("[ThinWrapper Readiness] app.py imports/usages in tests")
    if findings:
        for line in findings:
            print("-", line)
    else:
        print("- none")

    print("\n[Critical Legacy Symbol Hits (non-allowlist)]")
    if critical_hits:
        for line in critical_hits:
            print("-", line)
        print("\nNOT_READY")
        return 1

    print("- none")
    print("\nREADY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
