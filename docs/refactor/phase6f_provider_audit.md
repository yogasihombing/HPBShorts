# Phase 6F Provider Audit

## Scope
Audit provider AI Video untuk migrasi dari `app.py` ke `backend/app/providers/ai_video/*` tanpa mengubah kontrak endpoint.

## Komponen Legacy yang Ditemukan

### 1) `AiVideoProvider` (Protocol)
- Lokasi lama: `app.py` (sekitar blok AI Video)
- Input/Output:
  - `generate_video(request_payload, enhanced_prompt, job_id) -> {providerJobId, status, ...}`
  - `get_job_status(provider_job_id) -> {status, progress?, errorCategory?, errorMessage?, videoSourceUrl?, thumbnailSourceUrl?}`
  - `download_result(provider_job_id, output_dir, output_name) -> {localPath, thumbnailPath}`
- Dipakai oleh flow: `_run_ai_video_job`
- Risiko: rendah (kontrak internal jelas)
- Keputusan: aman dipindah sekarang sebagai interface modular.

### 2) `GoogleVeoVideoProvider`
- Lokasi lama: `app.py` `class GoogleVeoVideoProvider`
- Env terkait:
  - `AI_VIDEO_PROVIDER_API_KEY`
  - `AI_VIDEO_MODEL`
  - `AI_VIDEO_USE_FALLBACK`
- Input/Output:
  - Submit operation (`generateVideos`) -> operation id (`providerJobId`)
  - Polling operation (`/{operation_id}`) -> processing/completed/failed
  - Download hasil provider URL -> simpan lokal
- Error code yang dihasilkan:
  - `unsupported_parameter`
  - `provider_config_error`
  - `provider_timeout`
  - `provider_network_error`
  - `quota_exceeded`
  - `safety_rejected`
  - `invalid_prompt`
  - `provider_unknown_error`
- Job flow pemakai:
  - `ai_video_generate` membuat instance provider
  - `_run_ai_video_job` polling + download
- Risiko: sedang
  - sangat terikat ke shape hasil polling dan `_operations` cache in-memory.
- Keputusan: dipindah sekarang dengan kontrak method lama yang sama + `_operations` dipertahankan.

### 3) Fallback demo flow
- Lokasi lama: di dalam `GoogleVeoVideoProvider` (`use_fallback=True`)
- Demo asset: `demo-openshorts.mp4`
- Output path final tetap ditentukan run loop/storage layer (`result.mp4` di output job folder)
- Error saat demo tidak ada: `provider_unknown_error:demo_fallback_not_found`
- Risiko: rendah
- Keputusan: dipisah ke provider fallback modular, lalu digunakan oleh factory/provider wrapper agar behavior tetap.

### 4) Provider factory/helper
- Lokasi lama: implicit di endpoint `ai_video_generate` (langsung instantiate `GoogleVeoVideoProvider`)
- Env dipakai:
  - `AI_VIDEO_PROVIDER`
  - `AI_VIDEO_PROVIDER_API_KEY`
  - `AI_VIDEO_MODEL`
  - `AI_VIDEO_USE_FALLBACK`
- Risiko: sedang
  - jika logic selection berubah bisa mengubah behavior retry/generate.
- Keputusan: tambahkan `backend/app/providers/ai_video/factory.py`, lalu app.py delegasi dengan fallback behavior sama.

### 5) Error categorization helper
- Lokasi lama: `app.py::_categorize_provider_error`
- Dipakai oleh: `_run_ai_video_job` saat exception
- Risiko: rendah
- Keputusan: tetap di app.py untuk sekarang (phase ini fokus provider layer, bukan service boundary) dan kompatibel dengan pesan error modular.

## Ringkasan Risiko Kompatibilitas
- Kontrak endpoint publik tidak berubah karena route handler tetap di `app.py`/adapter.
- Risiko utama ada pada run loop yang membaca `provider._operations`; mitigasi: `_operations` tetap ada di provider modular dengan struktur kompatibel.
- Real provider call tidak dijalankan di unit test; semua test provider Google memakai mock.
