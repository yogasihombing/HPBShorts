# Phase 6AA Deprecation Status

## 1) Evidence report reviewed
- `worker_cutover_reports/worker_cutover_report_20260525_170125.md`
- `worker_cutover_reports/worker_cutover_report_20260525_161213.md`

## 2) Observation summary reviewed
- `docs/refactor/phase6y_observation_summary_20260525_170920.md`

## 3) Decision
- **EXTEND_OBSERVATION**

## 4) Reasoning
- Evidence reports available are **local only** (`Environment label: local`).
- No staging report submitted.
- No production report submitted.
- No 24–72h real environment observation + sign-off available.
- Per decision rules, deprecation cannot be finalized without staging/production evidence.

## 5) Risks
- Potential hidden operational dependency on legacy mode in real environments.
- Non-AI legacy worker flow may still be needed by ops tooling.
- Premature deprecation marking could cause confusion before operational confirmation.

## 6) Rollback instruction
- Keep rollback path unchanged:
  - `WORKER_MODE=legacy`
  - `LEGACY_WORKER_ENABLED=true`
- Restart worker process/service per deployment mode.

## 7) PIC/Sign-off placeholder
- PIC Name:
- Role:
- Environment:
- Observation window:
- Sign-off date:
- Decision approved:

## 8) Next action
1. Collect **staging** evidence report using `scripts/collect_worker_cutover_evidence.sh`.
2. Collect **production** evidence report using `scripts/collect_worker_cutover_evidence.sh`.
3. Run 24–72h observation and fill review template.
4. Regenerate summary with ops confirmation.
5. Re-run decision gate for `DEPRECATE_LEGACY_WORKER` or `KEEP_LEGACY`.
