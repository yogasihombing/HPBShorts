# RELEASE CLIP GENERATOR V2

## A. Ringkasan Release
- STEP 2: Dynamic Clip Count (`CLIP_MIN_PER_JOB`, `CLIP_MAX_PER_JOB`, `CLIP_MODE`, hard max 6).
- STEP 3: Explainable Viral Scoring (`score_breakdown`, `selection_reason` additive).
- STEP 4: UI score badge Result/Gallery (optional-safe).
- STEP 5: Provider auto fallback + metadata `clip_provider_*`.
- STEP 6: Batch actions + publish idempotent + `batch_action_history` + `publish_status`.
- STEP 7: Platform packaging templates + manual edit + publish consume package if available.
- STEP 8: Quality Gate v2 pre-publish (`passed/warning/blocked`).
- STEP 9: Observability metrics/health endpoint + monitoring UI.

## B. Env Baru
- `CLIP_MIN_PER_JOB`
- `CLIP_MAX_PER_JOB`
- `CLIP_MODE`
- `CLIP_PROVIDER_PRIMARY`
- `CLIP_PROVIDER_FALLBACKS`
- `CLIP_PROVIDER_TIMEOUT_SEC`
- `QUALITY_GATE_V2_ENABLED`
- `QG_SUBTITLE_SAFE_ZONE_ENABLED`
- `QG_SUBTITLE_MAX_CHARS_PER_LINE`
- `QG_AUDIO_CLIPPING_THRESHOLD`
- `QG_BLACK_FRAME_THRESHOLD`
- `QG_BLACK_FRAME_EDGE_SECONDS`
- `ADMIN_API_KEY` (untuk akses endpoint observability)

## C. Migration Notes
- Tidak ada database migration wajib.
- Semua field metadata baru bersifat additive.
- Draft/history lama tanpa field STEP 2–9 tetap bisa dibaca.
- Endpoint lama dipertahankan (compat routes tetap aktif).

## D. Rollback Plan
1. Rollback code:
   - checkout ke commit stabil sebelumnya.
2. Disable Quality Gate v2:
   - `QUALITY_GATE_V2_ENABLED=false`.
3. Disable provider fallback:
   - kosongkan `CLIP_PROVIDER_FALLBACKS`.
4. Kembalikan publish behavior lama:
   - tetap otomatis fallback karena packaging hanya additive; package kosong pakai field lama.
5. Sembunyikan Monitoring tab:
   - release frontend patch tanpa tab observability.
6. Restore backup metadata/output:
   - restore folder `output/` dari backup sebelum deploy.

## E. Deployment Checklist
### Sebelum Deploy
- Backup `output/` dan metadata.
- Audit `.env` production vs `.env.example`.
- Pastikan `ADMIN_API_KEY` production benar.
- Build backend/frontend.
- Jalankan regression test suite.

### Saat Deploy
- Deploy backend + frontend artifact.
- Restart service bertahap.
- Jalankan smoke test generate ringan.
- Jalankan smoke test publish mock/internal.

### Setelah Deploy
- Cek `/api/ops/health`.
- Cek `/api/ops/metrics`.
- Cek tab Monitoring.
- Pantau `blocked_publish`, `failure_reasons`, `provider_usage`.

## F. Known Risks
- False positive Quality Gate v2.
- Inconsistency hasil antar provider fallback.
- Metrics best-effort jika metadata lama tidak lengkap.
- Publish idempotency race sederhana pada klik paralel ekstrem.
- Endpoint observability butuh `ADMIN_API_KEY` valid.

## G. Go-Live Checklist Final
- [ ] Backup metadata/output selesai.
- [ ] Env baru tervalidasi.
- [ ] Regression tests PASS.
- [ ] Smoke generate PASS.
- [ ] Smoke publish PASS (passed/warning/blocked terverifikasi).
- [ ] Batch publish idempotent PASS.
- [ ] Monitoring endpoint PASS.
- [ ] Monitoring UI PASS.
- [ ] Rollback plan disetujui tim ops.

## Risiko Aktif + Mitigasi + Owner
- Quality gate false-positive
  - Dampak: publish tertahan.
  - Mitigasi: tuning threshold via env; temporary disable `QUALITY_GATE_V2_ENABLED`.
  - Owner: Backend/Ops.
- Provider fallback output variance
  - Dampak: kualitas caption/clip selection bervariasi.
  - Mitigasi: set provider priority dan fallback chain konservatif.
  - Owner: AI Backend.
- Metrics incomplete on legacy drafts
  - Dampak: angka dashboard tidak penuh.
  - Mitigasi: best-effort parsing + monitor trend bukan nilai absolut.
  - Owner: Ops/Backend.
