# Phase 6N Audit: `tests/test_ai_video.py` Migration

## Ringkasan
File lama `tests/test_ai_video.py` berisi campuran endpoint/DB/service/runner/provider/storage yang heavily white-box terhadap `app.py` internal.

## Per-Test Audit

| Legacy Test | Internal Symbol Dipakai | Behavior yang Diuji | Replacement Modular | Migrasi 6N |
|---|---|---|---|---|
| `test_create_job_persisted_in_database` | `_db_fetchone` | generate membuat job row | Endpoint `TestClient` + `AiVideoRepository.get_job` | moved -> `test_ai_video_endpoints.py` |
| `test_daily_limit_exceeded` | `AI_VIDEO_DAILY_LIMIT` | limit harian 429 | Endpoint `TestClient` (tetap set config legacy untuk compat) | moved -> `test_ai_video_endpoints.py` |
| `test_insufficient_credit` | `_db_execute`, `_db_now_iso`, `AI_VIDEO_REQUIRE_CREDIT` | credit insufficient -> 402 | `AiVideoRepository` wallet + endpoint | moved -> `test_ai_video_endpoints.py` |
| `test_credit_deduct_when_queued` | `_get_credit_balance`, `_db_execute` | credit deduct saat queued | `AiVideoCreditService.get_balance` + endpoint | moved -> `test_ai_video_endpoints.py` |
| `test_history_only_requester` | none (except app client setup) | filter history requester | Endpoint `TestClient` | moved -> `test_ai_video_endpoints.py` |
| `test_admin_endpoint_requires_key` | none | admin auth required | Endpoint `TestClient` | moved -> `test_ai_video_endpoints.py` |
| `test_retry_failed_job_success` | `ai_video_jobs`, `_write_ai_video_status`, `_db_now_iso` | retry failed allowed | seed via `AiVideoRepository.create_job` + endpoint | moved -> `test_ai_video_endpoints.py` |
| `test_retry_safety_rejected_blocked` | `ai_video_jobs`, `_write_ai_video_status`, `_db_now_iso` | retry blocked for safety | seed via repo + endpoint | moved -> `test_ai_video_endpoints.py` |
| `test_usage_endpoint_remaining_today` | none | usage field shape | Endpoint `TestClient` | moved -> `test_ai_video_endpoints.py` |
| `test_fallback_mode_true` | `GoogleVeoVideoProvider` legacy class | fallback provider op id | provider modular `FallbackAiVideoProvider` / factory test | moved -> `test_ai_video_runner_integration.py` |
| `test_refund_when_provider_fail_before_start` | `_run_ai_video_job`, `_adjust_credit`, `_get_credit_balance`, `ai_video_jobs`, `_db_execute` | refund on fail-before-start | `AiVideoJobRunner.run_job` + `AiVideoCreditService` + repo | moved -> `test_ai_video_runner_integration.py` |
| `test_local_storage_save_video` | `LocalStorageProvider` legacy class | local storage URL | `backend.app.storage.local.LocalStorageProvider` | moved -> `test_ai_video_repository_flow.py` |
| `test_s3_storage_missing_config` | `S3CompatibleStorageProvider` + `AI_VIDEO_STORAGE_*` | invalid S3 config raises | `backend.app.storage.s3.S3CompatibleStorageProvider` | moved -> `test_ai_video_repository_flow.py` |

## Keputusan
- `tests/test_ai_video.py` tidak lagi jadi source test behavior utama.
- Behavior dipindah ke:
  - `tests/test_ai_video_endpoints.py`
  - `tests/test_ai_video_repository_flow.py`
  - `tests/test_ai_video_runner_integration.py`
  - compatibility minimal: `tests/test_ai_video_legacy_compatibility.py`

## Risiko
- Karena runtime transisi masih menggunakan beberapa constant legacy (`app.py`), endpoint tests masih set beberapa env/constant via legacy module untuk isolasi DB/output. Ini masih diterima selama test tidak memakai helper internal symbol kritikal.
