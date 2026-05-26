# Phase 6U Worker Modes Audit

Files audited:
- `worker_runner.py`
- `backend/app/workers/runner.py`
- `backend/app/workers/ai_video_worker.py`

## Modes

- `WORKER_MODE=ai_video`
  - Behavior: requires `AI_VIDEO_JOB_ID`, then runs modular `AiVideoJobRunner` path.
  - Source: `backend/app/workers/ai_video_worker.py` -> `AiVideoJobRunner`.
  - Status: modular source-of-truth.

- `WORKER_MODE=legacy` (default)
  - Behavior: delegates to `backend/app/workers/legacy_worker_adapter.py`.
  - Scope: non-AI legacy external queue flow.
  - Status: isolated technical debt.

## Entrypoints
- `worker_runner.py` is a thin wrapper to `backend.app.workers.runner.cli()`.
- Docker/runtime compatibility preserved.

## Recommendation
- Keep legacy mode documented and isolated for now.
- Deprecation warning added when legacy mode runs.
- Do not remove until ops confirms non-AI legacy queue no longer used.
