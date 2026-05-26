# Phase 6X Observation Window Template (24–72 Hours)

## Observation Metadata
1. Start time:
2. End time:
3. Environment: `staging` / `production`
4. Worker mode: `WORKER_MODE=ai_video`, `LEGACY_WORKER_ENABLED=false`

## Monitoring Schedule
5. Health check schedule (example: every 30m):
6. Smoke test schedule (example: every 2h):

## Evidence Collection
7. Logs reviewed:
8. AI Video jobs generated:
9. Failed jobs count:
10. Any legacy worker log found? (yes/no + evidence):
11. Any queue backlog? (yes/no + evidence):
12. Any user-facing issue? (yes/no + summary):
13. Rollback needed? (yes/no + reason):

## Final Decision
14. Decision:
- continue ai_video
- rollback legacy
- extend observation
- deprecate legacy mode candidate

## Recommended Commands During Observation
```bash
docker compose logs --since 1h backend
# if worker service exists
docker compose logs --since 1h worker
curl -sS http://localhost:8080/api/health/ready
SMOKE_USER_ID=smoke_observe_$(date +%s) SMOKE_BASE_URL=http://localhost:8080 ./.venv/bin/python scripts/smoke_ai_video.py
```
