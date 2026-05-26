# Phase 6V Worker Cutover Plan

## Stage 0 — Discovery
- Jalankan checklist ops (`phase6v_ops_worker_verification_checklist.md`).
- Kumpulkan bukti apakah `WORKER_MODE=legacy` masih aktif.

## Stage 1 — Staging cutover
- Set `WORKER_MODE=ai_video` di staging.
- Jalankan health/smoke.
- Verifikasi log worker tidak mengakses legacy queue.

## Stage 2 — Production shadow check
- Deploy tanpa menghapus legacy mode.
- Simpan fallback env `WORKER_MODE=legacy`.
- Observasi log 24–72 jam.

## Stage 3 — Production cutover
- Set `WORKER_MODE=ai_video`.
- Restart worker/container.
- Jalankan smoke AI Video + health checks.
- Pastikan tidak ada queue legacy yang stuck.

## Stage 4 — Rollback
- Kembalikan `WORKER_MODE=legacy`.
- Restart worker.
- Verifikasi log dan dokumentasikan incident.

## Stage 5 — Deprecation
- Jika observasi stabil, tandai `legacy_worker_adapter` sebagai cleanup candidate.
- Simpan rollback window sebelum hapus artefak legacy.
