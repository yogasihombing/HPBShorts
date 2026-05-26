# Phase 6O Rollback Plan

Gunakan rollback hanya jika endpoint/smoke modular gagal dan perbaikan cepat tidak memungkinkan.

## Langkah Rollback
1. Restore `app.py` lama dari `backend/app/legacy_app.py`.
2. Re-enable legacy mount di `backend/app/main.py` jika benar-benar dibutuhkan sementara:
   - `app.mount("/", legacy.app)`
3. Jalankan ulang validasi penuh:
   - readiness checker
   - py_compile
   - unittest
   - frontend build + e2e
   - docker smoke + health curls + smoke script
4. Dokumentasikan penyebab rollback sebelum lanjut perubahan berikutnya.

## Catatan
- Jangan rollback parsial tanpa re-run validasi penuh.
- Jangan ubah kontrak endpoint selama rollback.
