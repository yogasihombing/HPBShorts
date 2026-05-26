# Phase 6V Worker Usage Audit

## Findings (repo-level)

- `backend/app/workers/runner.py:18`
  - `WORKER_MODE` default currently falls back to `legacy` if env not set.
  - Runtime active: yes.
  - Risk if default changed: non-AI legacy queue may stop if still used.
  - Recommendation: `UNKNOWN_NEEDS_OPS_CONFIRMATION`.

- `backend/app/workers/runner.py:36-39`
  - Legacy mode dispatches to `legacy_worker_adapter` and logs deprecation warning.
  - Runtime active: conditional.
  - Recommendation: `KEEP_LEGACY_TEMPORARILY`.

- `.env.example`, `.env.staging.example`, `.env.production.example`
  - Added `WORKER_MODE=ai_video`, `LEGACY_WORKER_ENABLED=false` as recommended config.
  - Runtime active: templates/docs only.
  - Recommendation: `DOCS_ONLY_UPDATE`.

- `docker-compose*.yml`
  - No explicit worker service or `WORKER_MODE` override currently defined.
  - Runtime active: yes (compose files are active), but worker mode not pinned.
  - Risk: runtime depends on env defaults/ops process launch.
  - Recommendation: `UNKNOWN_NEEDS_OPS_CONFIRMATION`.

- `README.md` + refactor docs
  - Historical notes mention legacy worker migration/debt.
  - Runtime active: docs only.
  - Recommendation: `DOCS_ONLY_UPDATE`.

## Operational conclusion
- Repo indicates modular AI-video worker ready.
- Actual usage of legacy mode cannot be confirmed from repo only.
- Ops verification on server/process manager is required before default cutover enforcement.
