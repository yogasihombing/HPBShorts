# Phase 6I Run Job Orchestration Audit

## Legacy Flow Source
- Fungsi lama: `_run_ai_video_job(job_id, provider)`
- Lokasi: `app.py`
- Input: `job_id`, instance provider kompatibel (`generate_video`, `get_job_status`, `download_result`)
- Output: `None` (side effects ke memory/DB/status file/audit)

## Status Transition Lama
- `queued -> processing`
- `processing -> completed`
- `processing -> failed`

## Langkah Orkestrasi Lama
1. Ambil job dari memory (`ai_video_jobs`) atau DB (`_db_get_ai_video_job`).
2. Set `status=processing`, `progress=15`, tulis audit transition, persist status.
3. Submit ke provider (`generate_video`) dengan payload job.
4. Simpan `providerJobId`, set `progress=40`, persist status.
5. Polling provider:
   - loop max `180`
   - delay backoff `3s` naik sampai `10s`
   - update progress `45..90` selama processing
6. Bila completed:
   - simpan `videoSourceUrl`/`thumbnailSourceUrl` ke operation cache provider
   - `download_result` ke `output/ai_video_<job_id>/result.mp4`
   - simpan via storage provider (`save_video`, `save_thumbnail`)
   - set `videoUrl`, `thumbnailUrl`, `storageKey`, `thumbnailStorageKey`
   - set `status=completed`, `progress=100`, `completedAt`
   - tulis audit + persist status
7. Bila gagal/exception:
   - mapping error category via `_categorize_provider_error`
   - mapping message user via `_map_ai_video_error_to_user_message`
   - condition refund: `not provider_started` dan bukan `safety_rejected`
   - set `status=failed`, `progress=100`, `errorMessage`, `errorCode`, `errorCategory`, `providerErrorDetail`, `failedAt`, `completedAt`
   - audit failure + increment `ai_video_usage.total_failed`
   - persist status

## DB Writes yang Terlibat
- `ai_video_jobs` (upsert via `_write_ai_video_status` -> `_persist_ai_video_job`)
- `ai_video_audit_logs` (via `_audit_ai_video`)
- `ai_video_usage` (increment `total_failed`)
- `ai_video_credit_wallets` (refund via `_adjust_credit`)

## Provider Calls
- `provider.generate_video`
- `provider.get_job_status`
- `provider.download_result`

## Storage Calls
- `_get_ai_video_storage_provider()`
- `save_video(localPath, job_id)`
- `save_thumbnail(thumbnailPath, job_id)`

## Error Mapping yang Dipakai
- `unsupported_parameter`
- `provider_timeout`
- `quota_exceeded`
- `safety_rejected`
- `invalid_prompt`
- `provider_network_error`
- `provider_unknown_error`

## Fallback Behavior
- Bila provider fallback aktif, `providerJobId` prefiks `fallback_`.
- Polling langsung completed.
- Hasil akhir tetap `videoUrl=/videos/ai_video_<job_id>/result.mp4` untuk local.

## Retry Behavior
- Retry endpoint tetap di jalur terpisah; runner tidak mengubah policy retry.

## Timeout/Backoff
- Poll maksimum: 180 iterasi.
- Sleep: 3s naik bertahap sampai 10s.

## Diagram Flow (Text)
- `queued -> processing -> provider submit -> polling -> download/save -> completed`
- `queued/processing -> exception/provider_failed -> failed`
- `safety_rejected -> failed (no refund)`
- `quota/network/timeout -> failed (refund hanya jika provider belum start)`
- `storage_error-like failure -> failed`

## Risiko Compatibility
- Coupling tinggi antara memory state + DB upsert + status file.
- Credit/refund semantics sensitif terhadap timing `provider_started`.
- Progress/timestamp format dipakai frontend dan test existing.
