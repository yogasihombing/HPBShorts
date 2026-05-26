# ROADMAP CLIP GENERATOR (HPBShorts)

Dokumen ini jadi acuan kerja upgrade fitur Clip Generator agar lebih canggih, stabil, dan berguna untuk operasional harian.

## Aturan Eksekusi

- Jalankan per step, urut dari STEP 1 sampai STEP 10.
- Tiap step wajib output:
  1. file yang diubah,
  2. test/build yang dijalankan,
  3. cara tes manual,
  4. risiko perubahan.
- Jaga backward compatibility endpoint lama.

---

## STEP 1 - Baseline Audit (Wajib)

Tujuan:
- Audit teknis end-to-end Clip Generator (ingest, transcription, scene detect, clip select, render, subtitle/hook/effects, draft, publish, retry/resume, cache, budget, QA).

Output wajib:
1. Arsitektur aktual berdasarkan code saat ini.
2. Bottleneck utama (latency, fail point, UX pain).
3. Quick wins (impact tinggi, effort rendah).
4. Perubahan berisiko (butuh tes ekstra).

---

## STEP 2 - Dynamic Clip Count (Dibatasi Maksimal 6)

Tujuan:
- Mengganti fixed clip count menjadi adaptif, tapi tetap praktis dipakai.

Kebutuhan:
1. Tambahkan env config:
   - `CLIP_MIN_PER_JOB` (default `3`)
   - `CLIP_MAX_PER_JOB` (default `6`)
   - `CLIP_MODE` (`quality_first|balanced|volume`, default `balanced`)
2. Logic selection adaptif berdasarkan durasi source + confidence score.
3. Backward-compatible jika env tidak diisi.
4. Update `.env.example` + README section terkait.
5. Tambahkan unit test untuk mode `quality_first`, `balanced`, `volume`.

Keputusan final:
- Maksimum clip per job **6** (tidak lebih).

---

## STEP 3 - Explainable Viral Scoring

Tujuan:
- Tiap clip punya alasan pemilihan yang transparan.

Kebutuhan:
1. Simpan score breakdown per clip:
   - `hook_strength`
   - `emotion_shift`
   - `clarity`
   - `cta_presence`
   - `novelty`
   - `total_score`
2. Simpan `selection_reason` (1 kalimat ringkas).
3. Metadata ikut tersimpan di draft/history.
4. Endpoint tetap additive (tanpa merusak payload lama).
5. Tambah schema/contract test.

---

## STEP 4 - UI Score Badge (Result + Gallery)

Tujuan:
- Biar user cepat menilai kualitas tiap clip.

Kebutuhan:
1. ResultCard: tampilkan `total_score` + 2 komponen tertinggi.
2. GalleryCard: badge kualitas (`High/Medium/Low`) dari `total_score`.
3. Tooltip/alasan: `selection_reason`.
4. Fallback aman jika metadata lama belum ada.
5. Ikuti style UI existing (tanpa redesign besar).

---

## STEP 5 - Provider Auto Fallback Policy

Tujuan:
- Stabil walau provider utama timeout/rate-limit.

Kebutuhan:
1. Tambah env policy:
   - `CLIP_PROVIDER_PRIMARY`
   - `CLIP_PROVIDER_FALLBACKS` (comma-separated)
   - `CLIP_PROVIDER_TIMEOUT_SEC`
2. Auto fallback untuk timeout/429/5xx.
3. Simpan provider final yang dipakai ke metadata job.
4. Log alasan fallback secara jelas.
5. Tambahkan test timeout/quota.

---

## STEP 6 - Batch Actions (Approve/Edit/Publish)

Tujuan:
- Mempercepat workflow review dan distribusi.

Kebutuhan:
1. Endpoint batch minimal:
   - batch approve,
   - batch apply subtitle preset,
   - batch apply hook preset,
   - batch publish/schedule.
2. Validasi input robust.
3. UI multi-select + trigger batch action.
4. Publish idempotent.
5. Tambah API test + minimal 1 e2e.

---

## STEP 7 - Platform Packaging Templates

Tujuan:
- 1 clip siap didistribusikan lintas platform dengan paket native.

Kebutuhan:
1. Template caption/title/hashtag per platform.
2. Simpan paket output di draft agar bisa diedit.
3. Default tone:
   - TikTok: hook first,
   - Reels: storytelling ringan,
   - Shorts: title clarity + keyword.
4. Fallback template statis jika AI gagal.
5. Contract test payload publish.

---

## STEP 8 - Quality Gate v2 (Pre-Publish)

Tujuan:
- Kurangi konten jelek lolos publish.

Kebutuhan:
1. Tambah cek:
   - subtitle safe zone,
   - max chars per line,
   - audio clipping threshold,
   - black frame opening/ending threshold.
2. Blok publish jika severity high; warning jika medium.
3. Tampilkan reason di UI sebelum publish.
4. Threshold configurable via env.
5. Tambah pass/fail tests.

---

## STEP 9 - Observability Dashboard (Ops)

Tujuan:
- Pantau kesehatan pipeline secara operasional.

Kebutuhan:
1. Endpoint metrics:
   - success rate per stage,
   - avg duration per stage,
   - top failure reasons,
   - provider usage.
2. Panel admin sederhana di frontend.
3. Data source dari job logs/status metadata existing.
4. Update runbook monitoring.
5. Tambah test endpoint metrics.

---

## STEP 10 - Hardening + Release Checklist

Tujuan:
- Siap rilis aman dengan regression minimum.

Kebutuhan:
1. Audit backward compatibility endpoint.
2. Regression tests flow utama:
   - generate,
   - retry/resume,
   - subtitle/hook/effects,
   - publish.
3. Update `NOTES.md` dengan SOP baru.
4. Buat `RELEASE_CLIP_GENERATOR_V2.md`:
   - fitur baru,
   - env baru,
   - migration notes,
   - rollback plan.
5. Daftar risiko tersisa + mitigasi.

---

## Prompt Penutup (Setelah Semua Step Selesai)

Gunakan prompt ini untuk final report:

"Buat final report implementasi roadmap Clip Generator v2.
Format:
1. Fitur selesai (done)
2. Fitur tertunda (pending)
3. Hasil test & build
4. Risiko aktif
5. Rekomendasi prioritas 30 hari
6. Checklist go-live final"

