# Phase 6U Legacy Worker Status

## Current status
- `legacy_worker_adapter.py` is isolated and not part of AI Video runtime path.
- `worker_runner.py` remains thin wrapper to modular worker boundary.
- Legacy mode is still available for non-AI transitional jobs.

## Runtime usage
- AI Video mode (`WORKER_MODE=ai_video`) uses modular worker only.
- Legacy mode (`WORKER_MODE=legacy`) delegates to isolated adapter.

## Allowed import reason
- `backend/app/workers/legacy_worker_adapter.py` imports `legacy_app` lazily to support non-AI transitional worker queue.

## Deprecation recommendation
- Keep legacy mode for now with warning log.
- Plan ops verification and cutoff date before removal.

## Validation summary
- Scanner READY and test/build/smoke checks pass.
