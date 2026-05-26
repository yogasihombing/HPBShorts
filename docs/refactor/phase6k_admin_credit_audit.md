# Phase 6K Admin + Credit Consolidation Audit

## Remaining Legacy Write Paths (Before 6K)

### Admin cancel
- Legacy fn: `app.py::admin_ai_video_cancel`
- Table: `ai_video_jobs`, `ai_video_audit_logs`
- Behavior:
  - 404 when missing
  - if already completed/failed return existing status
  - active -> set failed + cancelled error + timestamps + audit
- Response: `{jobId, status}`
- Risk: medium (state transition consistency)

### Admin cleanup
- Legacy fn: `app.py::admin_ai_video_cleanup` + `_cleanup_old_ai_video_files`
- Table/read: `ai_video_jobs` (guard active jobs)
- FS write: remove old `output/ai_video_*` folders
- Response: `{scanned, removed}`
- Risk: high (destructive filesystem)

### Credit balance/deduct/refund
- Legacy helper: `_get_credit_balance`, `_adjust_credit`, `_estimate_credit_cost`
- Table: `ai_video_credit_wallets`
- Usage tie-in: `ai_video_usage.total_credit_used`
- Semantics:
  - insufficient credit -> `ValueError("insufficient_credit")`
  - refund only certain failure conditions in runner
- Risk: high (billing semantics)

### Daily limit/usage
- Helpers: `_upsert_usage_row`, usage queries/update
- Table: `ai_video_usage`
- Semantics: daily limit before queueing
- Risk: medium (429 behavior and counters)

### Audit writes
- Helper: `_audit_ai_video`
- Table: `ai_video_audit_logs`
- Risk: low-medium (observability/compliance)

## Repository Coverage Available
- `AiVideoRepository` already has:
  - wallet get/create/balance/deduct/refund
  - usage increment/get
  - write_audit_log
  - cancel_job
  - cleanup_old_jobs (DB only, not FS)

## 6K Migration Decision
- Credit source-of-truth moved to new `AiVideoCreditService` backed by repository.
- Generate deduct + runner refund paths use credit service.
- Admin cancel moved to service+repository write path.
- Admin cleanup moved to service-level orchestration with repository job-status guard + FS cleanup (legacy-equivalent behavior).
- Keep legacy helpers as compatibility fallback; no deletion in this phase.
