# Phase 6Q Cleanup Report

## Dependencies Removed
- `app.py` no longer exports `_run_ai_video_job`.
- `backend/app/compat/legacy_exports.py` now has no exported symbols.
- `worker_runner.py` no longer imports `app.py`/`legacy_app.py` directly.

## Dependencies Kept
- `backend.app.legacy_app` imports in transitional services/adapters and some tests.
- `backend/app/workers/legacy_worker_adapter.py` retained for non-AI legacy worker fallback.

## Why Kept
- Needed to preserve existing behavior and avoid risky big-bang rewrite of non-AI legacy worker/runtime helpers.

## Validation
- Readiness checker: READY
- Legacy dependency scanner: NEEDS_REVIEW (transitional legacy_app imports remain)
- backend/frontend/docker validations: pass

## Next Cleanup Target
- Replace service-level `legacy_app` imports with modular config/repo/security helpers.
- Migrate legacy worker adapter internals gradually.
