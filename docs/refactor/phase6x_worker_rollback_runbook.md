# Phase 6X Worker Rollback Runbook

## Kapan rollback dilakukan
- Health/smoke gagal pasca cutover.
- Error AI Video meningkat signifikan.
- Ada indikasi flow non-AI legacy masih dibutuhkan segera.

## Rollback (Docker)
1. Set env rollback:
   - `WORKER_MODE=legacy`
   - `LEGACY_WORKER_ENABLED=true`
2. Recreate service:
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## Rollback (systemd/supervisor)
- systemd:
```bash
sudo systemctl restart <worker-service>
```
- supervisor:
```bash
sudo supervisorctl restart <program>
```

## Validasi setelah rollback
1. `python3 scripts/validate_worker_cutover.py` (opsional `VALIDATE_LEGACY_WORKER=true`)
2. `curl /api/health/live`
3. `curl /api/health/ready`
4. `SMOKE_USER_ID=smoke_rollback_$(date +%s) ... scripts/smoke_ai_video.py`
5. cek log worker/backend

## Kembali ke ai_video
- Setelah akar masalah jelas dan mitigasi siap:
  - `WORKER_MODE=ai_video`
  - `LEGACY_WORKER_ENABLED=false`
  - restart worker

## Catatan penting
- Rollback ini hanya mengubah mode worker.
- Endpoint/API contract dan app entrypoint tidak diubah.
