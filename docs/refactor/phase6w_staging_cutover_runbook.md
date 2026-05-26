# Phase 6W Staging Cutover Runbook

## 1) Set staging env
- `WORKER_MODE=ai_video`
- `LEGACY_WORKER_ENABLED=false`

## 2) Recreate stack
```bash
docker compose -p hpb_ai_video -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## 3) Verify env in runtime
If worker service exists:
```bash
docker compose exec <worker_service> env | grep -E 'WORKER_MODE|LEGACY_WORKER_ENABLED'
```
If no dedicated worker service exists, verify the command runner env in the process manager used by ops.

## 4) Validate worker cutover policy
```bash
python3 scripts/validate_worker_cutover.py
```
Optional legacy validation:
```bash
VALIDATE_LEGACY_WORKER=true python3 scripts/validate_worker_cutover.py
```

## 5) Health checks
```bash
curl http://localhost:8080/api/health/live
curl http://localhost:8080/api/health/ready
```

## 6) AI Video smoke
```bash
SMOKE_USER_ID=smoke_staging_$(date +%s) SMOKE_BASE_URL=http://localhost:8080 ./.venv/bin/python scripts/smoke_ai_video.py
```

## 7) Logs
```bash
docker compose logs --tail=100 backend
# if worker service exists
docker compose logs --tail=100 worker
```

## 8) Rollback
```bash
WORKER_MODE=legacy
LEGACY_WORKER_ENABLED=true
# restart worker process/service
```

## 9) Observation window
- Monitor 24–72 jam (sesuaikan traffic).
- Confirm tidak ada queue/task legacy yang tertinggal.
