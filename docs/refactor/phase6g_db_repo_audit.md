# Phase 6G DB Repository Audit

## Scope
Migrasi akses DB AI Video ke repository modular dengan pendekatan bertahap dan compatibility-first.

## Helper Koneksi/Session Legacy
- `_ai_video_db_conn` (`app.py`): buka sqlite connection ke `AI_VIDEO_DB_PATH`.
- `_db_execute`, `_db_fetchone`, `_db_fetchall` (`app.py`): helper raw SQL thread-locked.
- `_init_ai_video_db` (`app.py`): inisialisasi tabel `ai_video_jobs`, `ai_video_usage`, `ai_video_audit_logs`, `ai_video_credit_wallets`.
- `_database_health` (`app.py`): readiness check; PostgreSQL dicek via SQLAlchemy `SELECT 1`, data path tetap SQLite.

Risiko:
- Tinggi bila langsung dipindah write path karena dipakai lintas generate/run/retry/admin.

## Job Persistence
- `_persist_ai_video_job`, `_write_ai_video_status`, `_db_get_ai_video_job`, `_job_row_to_dict`.
- Tabel: `ai_video_jobs`.
- Dipakai: generate, run loop, status, history, admin list/detail/cancel.

Aman dipindah sekarang:
- Read-only query (`get status/history/admin list/detail`) aman.
- Write full-path belum dipindah total (run loop masih legacy).

## Usage & Wallet
- `_upsert_usage_row`, `_get_credit_balance`, `_adjust_credit`.
- Tabel: `ai_video_usage`, `ai_video_credit_wallets`.
- Dipakai: generate limit check, usage endpoint, refund/deduct.

Aman dipindah sekarang:
- Read-only usage + wallet read aman.
- Deduct/refund write path di generate/run loop tetap legacy untuk hindari perubahan semantik.

## Audit Log
- `_audit_ai_video`.
- Tabel: `ai_video_audit_logs`.
- Dipakai: create/status transition/admin cancel.

Aman dipindah sekarang:
- Helper repo write tersedia, tapi call-site write utama belum diubah massal.

## Admin Queries
- `admin_ai_video_jobs`, `admin_ai_video_job_detail`.
- Tabel: `ai_video_jobs` + summary aggregation.

Aman dipindah sekarang:
- Ya, read-only query dapat dialihkan via repository tanpa ubah contract.

## Cleanup
- `_cleanup_old_ai_video_files` pakai filesystem + status DB guard.
- Potensial destructive; tetap legacy.

## Keputusan 6G
- Implement `backend/app/db/session.py` dan `backend/app/db/ai_video_repo.py` raw SQL compatibility.
- Migrasi read-only path via `legacy_ai_video_adapter` untuk:
  - status
  - history
  - usage
  - admin list/detail
- Write path kritikal (generate/run loop/retry mutation/credit refund orchestration) tetap legacy.

## Risiko Compatibility
- Dual path in-memory + DB pada status endpoint tetap ada (untuk job yang baru dibuat belum flush penuh).
- Cleanup masih legacy (by design, safety first).
- White-box tests ke `app.py` tetap aktif.
