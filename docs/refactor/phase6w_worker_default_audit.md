# Phase 6W Worker Default Audit

## Current runtime logic (before 6W change)
- File: `backend/app/workers/runner.py`
- `WORKER_MODE` default when env missing: `legacy`.
- `ai_video` mode: dispatch to modular `run_ai_video_job`.
- `legacy`/unknown mode: fell back to legacy adapter with warning.

## Compose/env behavior
- Compose files (`docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.override.yml`) do not define a dedicated worker service.
- No explicit `WORKER_MODE` passed by compose runtime for a worker process.
- Env templates already recommend:
  - `WORKER_MODE=ai_video`
  - `LEGACY_WORKER_ENABLED=false`

## Docs/ops commands
- Existing docs already mention cutover to `WORKER_MODE=ai_video` and rollback path to `legacy`.
- Manual worker command path still depends on environment values.

## Risks if internal default changes to ai_video
- If worker is started without `AI_VIDEO_JOB_ID`, ai_video mode exits with clear error (expected behavior).
- Legacy non-AI flow must now be explicit and gated to prevent accidental execution.
- Ops must set explicit env when intentionally running legacy mode.

## Rollback command (ke legacy)
- `WORKER_MODE=legacy LEGACY_WORKER_ENABLED=true python3 worker_runner.py`
- Or equivalent env in service manager before restart.
