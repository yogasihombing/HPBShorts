# Phase 6E Audit - AI Video Storage Layer

## Storage logic ditemukan

### 1) `LocalStorageProvider`
- Lokasi lama: `app.py` (class)
- Dipakai oleh:
  - `_get_ai_video_storage_provider`
  - `_run_ai_video_job` (save video + thumbnail)
  - status/history path signed-url branch (S3 only)
- Input/output:
  - `save_video(local_path, job_id)` -> dict `{url, storage_key}`
  - `save_thumbnail(local_path, job_id)` -> dict `{url, storage_key}` (nullable values)
  - `get_signed_url(storage_key)` -> local `/videos/...`
  - `delete(storage_key)` -> remove local file basename
- Env yang dipakai: implicit `OUTPUT_DIR`
- Risiko compatibility: medium (tests/flow bergantung `.get("url")` dict-like)
- Strategi Phase 6E: pindah ke `backend/app/storage/local.py` + return object yang tetap dict-like (`get`) untuk kompatibilitas.

### 2) `S3CompatibleStorageProvider`
- Lokasi lama: `app.py` (class)
- Dipakai oleh:
  - `_get_ai_video_storage_provider` saat `AI_VIDEO_STORAGE_PROVIDER=s3`
  - status/history untuk presigned/public URL
- Input/output:
  - `_upload(local_path, key, content_type)` -> dict `{url, storage_key}`
  - `save_video` / `save_thumbnail` / `get_signed_url` / `delete`
- Env yang dipakai:
  - `AI_VIDEO_STORAGE_BUCKET`
  - `AI_VIDEO_STORAGE_REGION`
  - `AI_VIDEO_STORAGE_ENDPOINT_URL`
  - `AI_VIDEO_STORAGE_ACCESS_KEY_ID`
  - `AI_VIDEO_STORAGE_SECRET_ACCESS_KEY`
  - `AI_VIDEO_STORAGE_PUBLIC_BASE_URL`
  - `AI_VIDEO_SIGNED_URL_EXPIRES_SECONDS`
- Risiko compatibility: medium-high (boto3 optional, config error messaging)
- Strategi: pindah ke `backend/app/storage/s3.py`, import boto3 lokal modul ini, config error tanpa bocor secret.

### 3) Factory/helper
- Lokasi lama: `_get_ai_video_storage_provider` di `app.py`
- Behavior lama:
  - `s3` -> `S3CompatibleStorageProvider`
  - lainnya -> `LocalStorageProvider`
- Risiko compatibility: low
- Strategi: pindah keputusan provider ke `backend/app/storage/factory.py`; helper lama tetap ada tapi delegasi ke factory.

### 4) URL/path compatibility kritikal
- Local URL harus tetap `/videos/ai_video_<job_id>/<filename>`.
- Smoke check bergantung `videoUrl` berbentuk `/videos/ai_video_<job_id>/result.mp4`.
- Runtime file tetap di `output/ai_video_<job_id>/`.
- Tidak memindahkan static mount `/videos` dan path docker.

### 5) Storage error mapping
- Error config S3 lama: `RuntimeError("S3 storage config belum lengkap")`.
- Dipertahankan agar kompatibel pada test lama.

## Keputusan migrasi 6E
- Implement storage modular penuh di `backend/app/storage/*`.
- app.py tetap mempertahankan nama kelas lama, tapi internalnya delegasi ke provider modular.
- `_get_ai_video_storage_provider` delegasi ke modular factory.
- Tidak mengubah flow business logic/provider/db/routes.
