# Phase 6L White-Box Test Dependency Audit

Tujuan: identifikasi test yang masih bergantung internal `app.py` agar thin-wrapper switch bisa aman.

## Dependensi Internal `app.py`

| Test File | Internal Legacy yang Dipakai | Modular Replacement | Prioritas |
|---|---|---|---|
| `tests/test_ai_video.py` | `_init_ai_video_db`, `_db_fetchone`, `_db_execute`, `_db_now_iso`, `_get_credit_balance`, `_adjust_credit`, `_run_ai_video_job`, provider/storage classes | `AiVideoRepository`, `AiVideoCreditService`, `AiVideoJobRunner`, provider/storage modular | High |
| `tests/test_ai_video_contract.py` | `AI_VIDEO_DB_PATH`, `OUTPUT_DIR`, `_init_ai_video_db` | repo/session helper + endpoint fixtures modular | High |
| `tests/test_ai_video_repo_contract.py` | `ai_video_jobs`, `_db_now_iso`, `_init_ai_video_db` | pure repo fixtures + contract via `backend.app.main` | High |
| `tests/test_ai_video_job_runner.py` | patch `app._get_ai_video_storage_provider`, `_db_get_ai_video_job` | patch provider/storage factory modular + repo fixture | Medium |
| `tests/test_admin_mutation_service.py` | import `app as legacy` constants/helpers | service+repo fixture modular | Medium |
| `tests/test_ai_video_mutation_service.py` | import `app as legacy` | service/repo/credit fixtures modular | Medium |
| `tests/test_credit_service.py` | import `app as legacy` for DB/config coupling | direct repo fixture + settings | Medium |

## Migration Guidance
- `High`: pindahkan dulu test yang mengunci thin-wrapper (`test_ai_video.py`, `test_ai_video_contract.py`, `test_ai_video_repo_contract.py`).
- `Medium`: update patch target ke modul baru (`backend.app.storage.*`, `backend.app.providers.*`, `backend.app.db.*`).
- `Low`: test yang sudah endpoint-level (`TestClient backend.app.main`) bisa dipertahankan.

## Catatan
- Pada phase 6L, tidak ada rewrite test besar; hanya audit + penambahan coverage ownership/compatibility.
