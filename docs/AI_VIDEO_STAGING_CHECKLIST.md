# AI Video Staging Checklist

## 1) Environment wajib
- `AI_VIDEO_PROVIDER`
- `AI_VIDEO_PROVIDER_API_KEY`
- `AI_VIDEO_MODEL`
- `AI_VIDEO_USE_FALLBACK`
- `AI_VIDEO_DAILY_LIMIT`
- `AI_VIDEO_REQUIRE_CREDIT`
- `AI_VIDEO_STORAGE_PROVIDER`
- `ADMIN_API_KEY`
- `ALLOWED_ORIGINS`

## 2) Mode fallback
- `AI_VIDEO_USE_FALLBACK=true`: wajib bisa generate demo.
- `AI_VIDEO_USE_FALLBACK=false`: wajib pakai provider real.

## 3) Google Veo API key
- Key valid dan model aktif.
- Pastikan quota provider cukup.

## 4) Storage local/S3/R2
- Local: file tersimpan `output/ai_video_<jobId>/result.mp4`.
- S3/R2: upload sukses + URL playable.

## 5) Admin API key
- Semua endpoint `/api/admin/ai-video/*` wajib reject saat key salah.

## 6) Daily limit
- Uji response `daily_limit_exceeded`.

## 7) Credit mode
- Uji `insufficient_credit` saat saldo kurang.
- Uji deduct/refund flow.

## 8) Manual smoke test
- Generate -> processing -> completed/failed.
- Status/history/usage tampil benar.

## 9) Error scenario
- `quota_exceeded`
- `safety_rejected`
- `provider_network_error`
- `unsupported_parameter`

## 10) Cleanup old files
- Jalankan `POST /api/admin/ai-video/cleanup`.
- Pastikan job aktif tidak terhapus.

## 11) Backup database
- Backup `output/ai_video.db` rutin.

## 12) Monitoring/logging
- Simpan log status transition, request id, provider operation id.

## 13) Security notes
- Jangan log API key/secret/signed URL panjang.
- Batasi `ALLOWED_ORIGINS` sesuai domain.

## 14) Cost control notes
- Sesuaikan `AI_VIDEO_DAILY_LIMIT`.
- Aktifkan `AI_VIDEO_REQUIRE_CREDIT` jika perlu.
- Monitor biaya per model/provider.
