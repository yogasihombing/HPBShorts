# Phase 6-FREEZE Baseline (Modular Refactor Stabilization)

## Status Ringkas
- Phase terakhir dijalankan: **Phase 6AA**.
- Keputusan terakhir: **EXTEND_OBSERVATION**.
- Local modular baseline: **STABLE** untuk development fitur lanjutan.

## Alasan 6AA Tidak Lanjut Deprecation
- Evidence yang tersedia masih local-only.
- Belum ada evidence staging/production.
- Belum ada observation window real 24–72 jam + sign-off ops/PIC.
- Karena itu cleanup legacy ditunda.

## Area yang Sudah Modular (Source-of-Truth)
- App entrypoint runtime: `backend/app/main.py` (root `app.py` hanya thin wrapper).
- API routes: `backend/app/api/routes/*`.
- Core config/errors/security/identity: `backend/app/core/*`.
- Schemas: `backend/app/schemas/*`.
- Services orchestration: `backend/app/services/*`.
- DB boundary/repository: `backend/app/db/*`.
- Provider layer: `backend/app/providers/*`.
- Storage layer: `backend/app/storage/*`.
- Worker modular path: `backend/app/workers/runner.py`, `backend/app/workers/ai_video_worker.py`.
- Frontend feature structure: `dashboard/src/features/*`.

## Area Legacy/Archive yang Masih Dipertahankan
- `backend/app/workers/legacy_worker_adapter.py`:
  - isolated non-AI legacy dependency,
  - fallback operasional emergency,
  - **jangan dihapus** sebelum evidence real lengkap.
- `backend/app/legacy_app.py`:
  - archive/rollback reference,
  - **jangan dihapus** sebelum final sign-off.

## Aturan Pengembangan Fitur Baru
- Fitur baru wajib mengikuti struktur modular (routes/schemas/services/db/providers/storage/workers).
- Jangan menambah logic baru di file legacy/archive.
- Jangan ubah kontrak endpoint lama tanpa migration plan eksplisit.
- Jangan commit secret asli.

## Folder Source-of-Truth
- `backend/app/api/routes/`
- `backend/app/schemas/`
- `backend/app/services/`
- `backend/app/db/`
- `backend/app/providers/`
- `backend/app/storage/`
- `backend/app/workers/`
- `dashboard/src/features/`

## File/Folder yang Tidak Boleh Ditambah Logic Baru
- `app.py` (root): thin wrapper only.
- `backend/app/legacy_app.py`: archive/rollback only.
- `backend/app/workers/legacy_worker_adapter.py`: non-AI legacy isolation only.

## Validasi Wajib Sebelum Merge/Deploy
```bash
python3 scripts/check_app_py_thin_wrapper_readiness.py
python3 scripts/check_legacy_export_usage.py
python3 -m py_compile app.py
python3 -m py_compile backend/app/main.py
./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
cd dashboard && npm run build
cd dashboard && npm run test:e2e
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
curl http://localhost:8080/api/health/live
curl http://localhost:8080/api/health/ready
SMOKE_USER_ID=smoke_dev_$(date +%s) SMOKE_BASE_URL=http://localhost:8080 ./.venv/bin/python scripts/smoke_ai_video.py
```
