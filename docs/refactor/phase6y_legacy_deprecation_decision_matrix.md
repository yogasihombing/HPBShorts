# Phase 6Y Legacy Deprecation Decision Matrix

## A) KEEP_LEGACY
Condition:
- legacy worker still used by cron/systemd/supervisor/manual ops
- legacy logs appear during observation
- non-AI queue still depends on it

Action:
- keep `legacy_worker_adapter.py`
- document owner and usage path
- revisit after non-AI worker migration

## B) EXTEND_OBSERVATION
Condition:
- evidence incomplete
- health/smoke pass but process evidence unclear
- observation duration below minimum window

Action:
- extend observation 24-72h
- collect more logs/evidence
- do not cleanup legacy path

## C) DEPRECATE_LEGACY_WORKER
Condition:
- ai_video mode stable
- no legacy worker logs
- no cron/systemd/supervisor references
- no queue backlog

Action:
- keep code but mark deprecated
- update operational docs
- retain explicit legacy gate: `LEGACY_WORKER_ENABLED=true`

## D) READY_FOR_LEGACY_CLEANUP
Condition:
- deprecation window completed
- no external dependency
- rollback not used
- owner sign-off complete

Action:
- allow next phase to remove/archive legacy worker adapter
- evaluate legacy archive deletion steps
