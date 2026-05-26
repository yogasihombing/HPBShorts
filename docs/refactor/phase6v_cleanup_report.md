# Phase 6V Cleanup Report

## Scope
- Verify legacy worker operational usage signals in repository.
- Prepare safe cutover plan from `WORKER_MODE=legacy` to `WORKER_MODE=ai_video`.
- Keep fallback path and legacy worker adapter intact.

## Repo Usage Findings
- `worker_runner.py` is a thin wrapper to modular worker boundary.
- `backend/app/workers/runner.py` still defaults to `legacy` when `WORKER_MODE` is absent.
- `backend/app/workers/legacy_worker_adapter.py` remains isolated non-AI transitional dependency.
- Compose files do not explicitly pin `WORKER_MODE`, so runtime default behavior may still depend on env/image startup context.
- Env templates now recommend `WORKER_MODE=ai_video` and `LEGACY_WORKER_ENABLED=false`.

## Server Verification Assets Added
- Ops checklist: `docs/refactor/phase6v_ops_worker_verification_checklist.md`.
- Repo scan report script: `scripts/report_worker_mode_usage.py`.
- Generated scan output: `docs/refactor/phase6v_worker_mode_repo_report.md`.

## Config Changes
- Updated templates:
  - `.env.example`
  - `.env.staging.example`
  - `.env.production.example`
- Added recommended values:
  - `WORKER_MODE=ai_video`
  - `LEGACY_WORKER_ENABLED=false`

## Scanner Policy Outcome
- `scripts/check_legacy_export_usage.py` includes worker-mode review policy:
  - `READY` only if no forbidden legacy imports and no forced legacy worker mode in templates/compose.
  - `NEEDS_REVIEW` if legacy defaults/config remain in key template/compose files.
  - `NOT_READY` for forbidden runtime legacy imports.

## Cutover Recommendation
1. Run ops checklist on real server(s) to confirm whether legacy mode is still active.
2. Cut over staging to `WORKER_MODE=ai_video` first.
3. Observe logs + smoke for 24-72h equivalent window.
4. Promote to production with rollback toggle preserved (`WORKER_MODE=legacy`).

## Validation Result Summary
- readiness checker: pass
- legacy usage scanner: pass
- backend unit tests: pass
- frontend build + e2e: pass
- docker smoke + `/videos` access: pass

## Next Recommended Phase
- Phase 6W: Production cutover execution + observation window + conditional legacy worker deprecation gate.
