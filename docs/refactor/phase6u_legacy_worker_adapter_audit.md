# Phase 6U Legacy Worker Adapter Audit

File audited: `backend/app/workers/legacy_worker_adapter.py`

## Summary
- Scope: non-AI external queue worker flow.
- AI Video runtime: not used.
- Legacy dependency: lazy import `backend.app.legacy_app` via `_legacy()` helper only.

## Function-level audit

- `_legacy()`
  - Purpose: lazy import legacy app module.
  - Risk: hard dependency to archived legacy logic.
  - Recommendation: KEEP_ISOLATED.

- `_processing_dir()`
  - Purpose: resolve/create legacy processing dir from `EXTERNAL_QUEUE_DIR`.
  - Uses legacy symbols: yes (indirect).
  - Recommendation: KEEP_ISOLATED.

- `_cancel_or_pause_payload()`
  - Purpose: status payload for cancel/pause path.
  - Flow: non-AI job queue state.
  - Recommendation: KEEP_ISOLATED.

- `_recover_orphaned_processing_jobs()`
  - Purpose: recover orphaned jobs after restart.
  - I/O: file operations on external queue dirs + external status writes.
  - Recommendation: KEEP_ISOLATED.

- `_status_from_job()`
  - Purpose: snapshot legacy in-memory job state.
  - Recommendation: KEEP_ISOLATED.

- `_run_one()`
  - Purpose: execute one legacy queue item and keep status updates.
  - Calls: `app.run_job(...)` legacy non-AI pipeline.
  - Recommendation: KEEP_ISOLATED.

- `main()`
  - Purpose: long-running legacy worker loop.
  - Recommendation: DEPRECATE (keep runtime-compatible).

## Runtime usage
- Called only when `WORKER_MODE != ai_video` via `backend/app/workers/runner.py`.
- Not part of API endpoint request path.

## Env/config touched (via legacy)
- `EXTERNAL_QUEUE_DIR`, `EXTERNAL_PENDING_DIR`, `MAX_JOB_RETRIES`, external status/cancel helpers.

## Paths touched
- External queue JSON files (`pending`, `processing`) and status artifacts via legacy helpers.

## Risk if removed now
- Could break existing non-AI external worker jobs still relying on legacy queue files.

## Recommendation
- KEEP_ISOLATED now.
- Add deprecation warning (done in worker runner).
- Plan Phase 6V to confirm ops usage before migration/removal.
