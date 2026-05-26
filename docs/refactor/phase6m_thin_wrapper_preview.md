# Phase 6M Thin Wrapper Preview

## Target `app.py` Final Shape
```python
from backend.app.main import app
```

## Compatibility Exports Potentially Still Needed
Berdasarkan scan test saat ini, symbol berikut masih diimport/diakses langsung dari `app.py`:
- `AI_VIDEO_DB_PATH`, `OUTPUT_DIR`, `AI_VIDEO_REQUIRE_CREDIT`, `AI_VIDEO_USE_FALLBACK`, `AI_VIDEO_PROVIDER`, `AI_VIDEO_STORAGE_PROVIDER`, `ADMIN_API_KEY`
- `ai_video_jobs`
- `_init_ai_video_db`, `_db_execute`, `_db_fetchone`, `_db_now_iso`, `_db_get_ai_video_job`, `_write_ai_video_status`
- `_get_credit_balance`, `_adjust_credit`
- `_run_ai_video_job`
- `GoogleVeoVideoProvider`, `LocalStorageProvider`, `S3CompatibleStorageProvider`
- `_get_ai_video_storage_provider`

## Readiness Status (Phase 6M)
- Thin wrapper switch permanent: **NOT_READY**
- Reason: white-box tests masih memakai internal symbol di atas.

## Before Final Switch
1. Migrasikan `tests/test_ai_video.py` dari internal DB/credit helper ke repo/service.
2. Ubah `tests/test_ai_video_job_runner.py` agar tidak patch helper storage legacy.
3. Jalankan readiness script hingga tidak ada import critical internal.
