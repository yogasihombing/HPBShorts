# Phase 6L Legacy Cleanup Audit

Tujuan: inventaris legacy di `app.py` dan boundary modular untuk readiness menuju thin-wrapper, tanpa menghapus helper/route legacy.

## Kategori
- `ACTIVE_LEGACY`: masih dipakai langsung runtime/test.
- `WRAPPER_ONLY`: fungsi lama sudah hanya delegasi ke modular layer.
- `COMPATIBILITY_FALLBACK`: sengaja dipertahankan sebagai safety path.
- `CANDIDATE_CLEANUP`: kandidat dibersihkan setelah migrasi test.
- `UNKNOWN`: butuh review manual tambahan.

## Inventory

### ACTIVE_LEGACY
- `app.py::ai_video_generate`, `ai_video_retry`, `admin_ai_video_cancel`, `admin_ai_video_cleanup`
  - Call-site: route legacy pada `legacy.app`, white-box tests masih akses helper di sekitar flow ini.
  - Risiko hapus: tinggi, bisa memutus compatibility ketika mount fallback dipakai.
- `app.py::_init_ai_video_db`, `_db_execute`, `_db_fetchone`, `_db_fetchall`, `_db_now_iso`, `_db_get_ai_video_job`
  - Call-site: `tests/test_ai_video.py`, `tests/test_ai_video_contract.py`, `tests/test_ai_video_repo_contract.py`, `tests/test_ai_video_job_runner.py`.
  - Risiko hapus: tinggi, test suite gagal.
- `app.py::_get_credit_balance`, `_adjust_credit`
  - Call-site: `tests/test_ai_video.py` dan path compatibility tertentu.
  - Risiko hapus: medium-high (semantics credit regression).
- `app.py::GoogleVeoVideoProvider`, `LocalStorageProvider`, `S3CompatibleStorageProvider`
  - Call-site: white-box tests legacy provider/storage import.
  - Risiko hapus: medium.

### WRAPPER_ONLY
- `app.py::_run_ai_video_job`
  - Status: wrapper ke `backend.app.services.ai_video_job_runner`.
  - Risiko hapus: medium (masih dipanggil route/generate legacy dan tests).
- `backend/app/services/legacy_ai_video_adapter.py::legacy_admin_cancel`, `legacy_admin_cleanup`, `legacy_deduct_credit`
  - Status: wrapper deprecated ke legacy implementation.
  - Risiko hapus: low setelah call-site service selesai migrasi total.

### COMPATIBILITY_FALLBACK
- `backend/app/main.py::app.mount("/", legacy.app)`
  - Tujuan: endpoint non-migrated tetap hidup.
  - Risiko hapus sekarang: tinggi.
- Route legacy AI Video/Admin di `app.py`
  - Tujuan: fallback path saat transisi.
  - Risiko hapus sekarang: tinggi (belum ada cut-over final).
- Helper mapping error legacy: `_ai_error_response`, `_map_ai_video_error_to_user_message`, `_categorize_provider_error`
  - Tujuan: backward-compatible error shape.
  - Risiko hapus sekarang: medium-high.

### CANDIDATE_CLEANUP
- Duplikasi route AI Video/Admin yang sudah ada di modular router dan legacy app.
  - Kondisi: aman cleanup setelah verifikasi ownership + migrasi white-box test.
- Helper provider/storage alias lama di `app.py` jika semua call-site sudah via modular service.
- Duplikasi helper credit/daily-limit jika service + repo jadi source-of-truth tunggal.

### UNKNOWN
- Helper non-AI-video di `app.py` yang tidak termasuk scope 6L.
  - Alasan: belum diaudit mendalam pada phase ini karena fokus endpoint AI Video/Admin.

## Rekomendasi Tindakan
1. Tahan semua helper `ACTIVE_LEGACY` sampai white-box tests dipindahkan (Phase 6M).
2. Prioritaskan migrasi test dari import internal `app.py` ke service/repo/endpoint contract.
3. Setelah route ownership confirmed stabil, matikan duplicate route legacy AI Video/Admin bertahap dengan guard.
