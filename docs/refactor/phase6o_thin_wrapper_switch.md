# Phase 6O Thin Wrapper Switch

## Perubahan Utama
1. `app.py` di-root project diubah menjadi thin compatibility wrapper.
2. Isi legacy `app.py` dipindahkan ke `backend/app/legacy_app.py` sebagai arsip/rollback path.
3. `backend/app/main.py` tidak lagi mount legacy app (`app.mount('/', legacy.app)` dihapus).
4. `/videos` static serving dipasang langsung di modular app (`backend/app/main.py`) agar URL publik tetap kompatibel.

## Status Setelah Switch
- `app.py` sekarang hanya entrypoint kompatibilitas (`app:app`) + re-export symbol compatibility terbatas.
- Source-of-truth runtime endpoint: `backend.app.main:app`.
- Duplicate route legacy AI Video/Admin tidak aktif lagi di runtime utama.

## Compatibility Exports
Dari `backend/app/compat/legacy_exports.py`:
- `GoogleVeoVideoProvider`
- `LocalStorageProvider`
- `S3CompatibleStorageProvider`
- `_run_ai_video_job`
- `_ai_error_response`
- `_map_ai_video_error_to_user_message`

## Endpoint Critical Verification
Endpoint critical tetap tersedia dan dimiliki modular routes:
- Health
- AI Video (generate/status/history/usage/retry/webhook)
- Admin AI Video (jobs/detail/retry/cancel/cleanup)

## /videos Serving
- Tetap di URL: `/videos/ai_video_<job_id>/result.mp4`
- Di-serve dari output directory yang sama (`output/`).

## Rollback
Lihat: `docs/refactor/phase6o_rollback_plan.md`.
