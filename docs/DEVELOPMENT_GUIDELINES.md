# Development Guidelines (Post-Phase 6-FREEZE)

## Core Rules
- Jangan tambah logic baru di `app.py`.
- Jangan tambah logic baru di `backend/app/legacy_app.py`.
- Jangan gunakan `backend/app/workers/legacy_worker_adapter.py` untuk fitur AI Video baru.
- Jangan ubah kontrak endpoint lama tanpa migration plan.
- Jangan commit secret asli.

## Backend Placement Rules
- Route baru: `backend/app/api/routes/`
- Schema baru: `backend/app/schemas/`
- Business logic/service: `backend/app/services/`
- DB access/repository: `backend/app/db/`
- Provider integration: `backend/app/providers/`
- Storage logic: `backend/app/storage/`
- Worker logic baru: `backend/app/workers/`

## Frontend Placement Rules
- Fitur baru: `dashboard/src/features/`

## Testing Rules
- Setiap fitur baru wajib punya test yang relevan.
- Pertahankan compatibility endpoint existing.

## Validation Checklist (Required)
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
