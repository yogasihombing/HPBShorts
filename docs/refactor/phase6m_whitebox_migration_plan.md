# Phase 6M White-Box Migration Plan

## Summary
Target Phase 6M: kurangi ketergantungan test pada internal `app.py` dan alihkan ke endpoint/service/repo modular.

## Detailed Audit

| File | Internal Symbol `app.py` yang Dipakai | Modular Replacement | Status 6M | Priority | Risiko |
|---|---|---|---|---|---|
| `tests/test_ai_video.py` | `_init_ai_video_db`, `_db_fetchone`, `_db_execute`, `_db_now_iso`, `_get_credit_balance`, `_adjust_credit`, `_run_ai_video_job`, provider/storage class legacy | endpoint contract + `AiVideoRepository` + `AiVideoJobRunner` + provider/storage modular | keep as compatibility-heavy | keep as compatibility test | high (coverage legacy behavior luas) |
| `tests/test_ai_video_contract.py` | `_init_ai_video_db` | `initialize_database_if_needed` + TestClient modular | migrated now | P1 migrate now | low |
| `tests/test_ai_video_repo_contract.py` | `ai_video_jobs`, `_db_now_iso`, `_init_ai_video_db` | `AiVideoRepository.create_job` + `initialize_database_if_needed` | migrated now | P1 migrate now | low-medium |
| `tests/test_ai_video_job_runner.py` | `_init_ai_video_db`, `_db_now_iso`, `_db_get_ai_video_job`, `_write_ai_video_status` | `AiVideoRepository` + session init + runner direct call | mostly migrated (masih patch storage via legacy helper) | P1 migrate now | medium |
| `tests/test_ai_video_mutation_service.py` | `_init_ai_video_db`, `_db_execute`, `_db_now_iso`, `ai_video_jobs`, `_write_ai_video_status` | `AiVideoRepository` + `AiVideoService` | mostly migrated | P1 migrate now | medium |
| `tests/test_admin_mutation_service.py` | `_init_ai_video_db`, `_db_now_iso`, `ai_video_jobs`, `_write_ai_video_status` | `AiVideoRepository` + `AiVideoService` | mostly migrated | P1 migrate now | medium |
| `tests/test_credit_service.py` | `_init_ai_video_db`, `_db_execute`, constants credit di legacy | `AiVideoRepository` + `AiVideoCreditService` | partially migrated (constants masih legacy source-of-truth) | P2 migrate later | low |
| `tests/test_legacy_compatibility_wrappers.py` | import `app.py` symbols legacy | tetap compatibility test | keep | keep as compatibility test | low |

## Keep/Remove Guidance
- Keep sebagai compatibility test: `test_ai_video.py`, `test_legacy_compatibility_wrappers.py`.
- Candidate migrate next: sisa reference legacy di `test_ai_video.py` dan beberapa patch target di `test_ai_video_job_runner.py`.

## Next Cleanup Trigger
`app.py` bisa disiapkan thin wrapper final setelah:
1. `tests/test_ai_video.py` tidak lagi bergantung helper DB/credit internal.
2. patch test runner tidak lagi target `app._get_ai_video_storage_provider`.
3. readiness script menunjukkan tidak ada `from app import <internal_symbol>` yang kritikal.

## Phase 6N Progress Update
- `tests/test_ai_video.py`: migrated and reduced to placeholder (no internal `app.py` dependency).
- New split tests:
  - `tests/test_ai_video_endpoints.py`
  - `tests/test_ai_video_repository_flow.py`
  - `tests/test_ai_video_runner_integration.py`
  - `tests/test_ai_video_legacy_compatibility.py`
- `tests/test_ai_video_job_runner.py`: patch target cleanup from `app._get_ai_video_storage_provider` to modular runner method patch (`AiVideoJobRunner.save_result`).
