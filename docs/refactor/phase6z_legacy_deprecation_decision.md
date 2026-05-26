# Phase 6Z Legacy Deprecation Decision

## 1) Evidence report reviewed
- `worker_cutover_reports/worker_cutover_report_20260525_170125.md`
- `worker_cutover_reports/worker_cutover_report_20260525_161213.md`

## 2) Observation summary reviewed
- `docs/refactor/phase6y_observation_summary_20260525_170118.md`

## 3) Decision result
- **EXTEND_OBSERVATION**

## 4) Reasoning
- Available reports are `local` only; no staging/production evidence found.
- No 24-72h real environment observation window evidence has been submitted.
- No ops/PIC production confirmation that legacy worker path is unused.
- Per gate policy, deprecation cannot be finalized without real environment evidence.

## 5) Risks
- Hidden operational dependency on legacy worker mode may still exist in staging/production.
- Non-AI legacy flow may still rely on `legacy_worker_adapter.py`.
- Premature cleanup would remove rollback safety before operational sign-off.

## 6) Required next action
1. Run `scripts/collect_worker_cutover_evidence.sh` on staging.
2. Run `scripts/collect_worker_cutover_evidence.sh` on production.
3. Fill observation review template for 24-72h window.
4. Regenerate summary with `OPS_CONFIRMED_NO_LEGACY=true` only if real evidence confirms no legacy usage.
5. Re-run decision gate to decide `DEPRECATE_LEGACY_WORKER` vs `KEEP_LEGACY`.

## 7) Rollback instruction
- Keep rollback path active:
  - `WORKER_MODE=legacy`
  - `LEGACY_WORKER_ENABLED=true`
- Restart worker process/service according to deployment mode (compose/systemd/supervisor).

## 8) PIC/Sign-off Placeholder
- PIC Name:
- Role:
- Environment:
- Observation window:
- Sign-off date:
- Decision approved:
