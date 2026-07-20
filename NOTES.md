# NOTES HPBShorts

## Ringkasan Clip Generator v2
- Dynamic clip count (max 4): `CLIP_MIN_PER_JOB`, `CLIP_MAX_PER_JOB`, `CLIP_MODE`.
- Explainable scoring: `score_breakdown`, `selection_reason`.
- Provider fallback: `CLIP_PROVIDER_PRIMARY`, `CLIP_PROVIDER_FALLBACKS`, `CLIP_PROVIDER_TIMEOUT_SEC`.
- Batch action: approve/subtitle/hook/publish (idempotent).
- Platform packages: template TikTok/Reels/Shorts + edit manual.
- Quality Gate v2 pre-publish: pass/warning/blocked.
- Observability: `/api/ops/metrics`, `/api/ops/health` + tab Monitoring.

## Rutinitas Harian
```bash
cd /Users/macpensiunku/Desktop/OpenShorts/openshorts
docker compose up --build -d
docker compose ps
docker compose logs -f
```
setelah refacktor update code:
docker compose down
docker compose up --build -d

## Workflow Operasional
1. Generate klip dari `Generator Klip`.
2. Setelah status `complete`, klik `Re-generate Candidates (Top Score 4)` untuk rerank mode `quality_first`.
3. Terapkan filter kualitas default permanen:
   - Ambil `4` klip dengan `total_score` tertinggi.
   - Prioritas utama `score >= 80`.
   - `score < 40` = hard reject (jangan publish).
   - `score 40-59` = fallback/internal, jangan publish kecuali darurat.
4. Review skor di card (`Score`, `Top`, `Focus`, `QA`), lalu gunakan batch action `approve/subtitle/hook`.
5. Publish wajib lewat QA:
   - `QA Passed`: lanjut publish.
   - `QA Warning`: lanjut publish + catat warning.
   - `QA Blocked`: wajib perbaiki dulu (subtitle/audio/black frame), lalu publish ulang.
6. Jangan publish massal sebelum rerank + filter score + QA.

## SOP Default Permanen (Generator Clip)
Gunakan ini sebagai standar harian:
1. Generate selesai (`status=complete`).
2. Rerank kandidat (`quality_first`).
3. Pilih top score `4` klip.
4. QA gate per klip.
5. Publish hanya klip `passed/warning`.
6. Klip `blocked` atau score rendah ditahan.

## Monitoring Harian
1. Buka tab `Monitoring`.
2. Pilih window `24h/7d/30d/all`.
3. Cek:
   - `success_rate`,
   - `blocked_publish`,
   - `failure_reasons`,
   - `provider_usage`.
4. Endpoint cepat:
```bash
curl -H "X-Admin-Api-Key: <ADMIN_API_KEY>" "http://localhost:8000/api/ops/metrics?window=24h"
curl -H "X-Admin-Api-Key: <ADMIN_API_KEY>" "http://localhost:8000/api/ops/health"
```

## Rollback Feature Flags (tanpa ubah code)
- Disable Quality Gate v2: `QUALITY_GATE_V2_ENABLED=false`
- Kembali ke provider tunggal: kosongkan `CLIP_PROVIDER_FALLBACKS`
- Minimalkan packaging impact: publish tetap fallback field lama jika package kosong
- Sembunyikan Monitoring (opsional cepat): nonaktifkan menu/tab di frontend build release berikutnya

## Integrasi Skill AutoShorts (Opsional)
- Dokumen setup lengkap: `docs/AUTOSHORTS_SKILL_INTEGRATION.md`

## Shutdown
```bash
docker compose down
```
