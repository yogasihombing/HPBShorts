# Phase 6P Compatibility Exports Audit

## Scope
Audit symbol pada `backend/app/compat/legacy_exports.py`:
- GoogleVeoVideoProvider
- LocalStorageProvider
- S3CompatibleStorageProvider
- _run_ai_video_job
- _ai_error_response
- _map_ai_video_error_to_user_message

## Result

| Symbol | Modular/Archive Source | Current Usage | Recommendation | Decision |
|---|---|---|---|---|
| `GoogleVeoVideoProvider` | `backend.app.legacy_app` (alias ke modular provider) | hanya compatibility tests lama | REMOVE_NOW | removed in 6P |
| `LocalStorageProvider` | `backend.app.legacy_app` (alias ke modular storage) | hanya compatibility tests lama | REMOVE_NOW | removed in 6P |
| `S3CompatibleStorageProvider` | `backend.app.legacy_app` (alias ke modular storage) | hanya compatibility tests lama | REMOVE_NOW | removed in 6P |
| `_ai_error_response` | `backend.app.legacy_app` | hanya compatibility tests lama | REMOVE_NOW | removed in 6P |
| `_map_ai_video_error_to_user_message` | `backend.app.legacy_app` | hanya compatibility tests lama | REMOVE_NOW | removed in 6P |
| `_run_ai_video_job` | `backend.app.legacy_app` wrapper ke modular runner | masih dibutuhkan compatibility allowlist tests | KEEP | kept |

## Notes
- Tidak ada endpoint/runtime yang bergantung pada symbol compatibility di atas selain path compatibility tests.
- Pengurangan dilakukan bertahap: helper internal non-kritis dihapus dulu, `_run_ai_video_job` dipertahankan sampai fase berikutnya.
