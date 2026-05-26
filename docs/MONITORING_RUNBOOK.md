# RUNBOOK - Observability Dashboard & Monitoring

## Tujuan
Runbook ini membantu tim operasi memantau kesehatan Clip Generator pipeline secara real-time menggunakan Observability Dashboard.

---

## 1. Cara Membuka Dashboard Observability

### Via Dashboard Frontend
1. Buka aplikasi dashboard (http://localhost:5173)
2. Login dengan akun yang sesuai
3. Di sidebar kiri, cari tombol **"Monitoring"** (icon dengan tren naik)
4. Klik tombol "Monitoring" untuk membuka Observability Dashboard

### Via API (Command Line)
```bash
# Pastikan ADMIN_API_KEY sudah dikonfigurasi di .env atau environment variable
# Contoh: export ADMIN_API_KEY="your-secure-admin-key"

# Test endpoint metrics
curl -H "X-Admin-Api-Key: your-secure-admin-key" http://localhost:8000/api/ops/metrics?window=7d

# Test endpoint health
curl -H "X-Admin-Api-Key: your-secure-admin-key" http://localhost:8000/api/ops/health
```

---

## 2. Membaca Dashboard Metrics

### 2.1 Summary Cards (Ringkasan)

Menampilkan metrik tingkat tinggi dalam 7 hari terakhir (atau window yang dipilih):

| Metrik | Penjelasan | Target |
|--------|-----------|--------|
| **Total Jobs** | Jumlah job yang dijalankan | Semakin tinggi, semakin produktif |
| **Success Rate** | Persentase job yang berhasil (completed) | ≥ 95% adalah target |
| **Total Clips** | Jumlah klip yang dihasilkan dari semua job | Semakin tinggi, semakin banyak output |
| **Published Clips** | Jumlah klip yang berhasil dipublikasikan | Harus > 0 jika ada publish attempts |
| **QA Blocked** | Jumlah klip diblokir karena quality gate HIGH severity | Harus ≤ 5% dari total clips |
| **QA Warning** | Jumlah klip dengan quality gate WARNING | Boleh, tapi perlu monitoring |
| **Jobs Failed** | Jumlah job gagal | Harus rendah, idealnya ≤ 5% |

**Interpretasi:**
- Success rate < 80%: Ada masalah di pipeline. Lihat "Top Failure Reasons"
- QA Blocked > 10%: Ada masalah quality gate, periksa "Top Failed Checks"
- Published Clips = 0: Cek integrasi publish/social media API

---

### 2.2 Stage Metrics Table

Menampilkan success rate per tahap pemrosesan.

**Tahap-tahap:**
- `download` - Download source video
- `transcribe` - Transkripsi audio
- `analyze` - Analisis momen viral dengan AI
- `render` - Render klip video
- `subtitle` - Tambah subtitle
- `hook` - Tambah text hook overlay
- `packaging` - Platform packaging
- `quality_gate` - Quality gate check
- `publish` - Publish ke social media

**Interpretasi:**
- Jika stage tertentu success rate < 80%: Investigasi stage tersebut
- `avg_duration_ms` tinggi: Stage memakan banyak waktu, cek konfigurasi atau resource

**Contoh Investigasi:**
```
- Download success_rate 70%: Mungkin ada masalah YouTube link atau network
- Transcribe success_rate 85%: Cek Whisper model atau audio quality
- Analyze success_rate 60%: Cek Gemini API quota atau token limit
- Quality_gate success_rate 50%: Terlalu banyak klip diblokir, relax threshold?
```

---

### 2.3 Top Failure Reasons

Menampilkan top 10 alasan kegagalan job, di-aggregate dan di-normalize.

**Contoh:**
```
Quota exceeded - 5 kali
Operation timeout - 3 kali
Insufficient credit - 2 kali
Provider network error - 1 kali
Job cancelled - 2 kali
```

**Aksi:**
- "Quota exceeded": Tambah limit atau tunggu reset
- "Operation timeout": Tingkatkan CLIP_PROVIDER_TIMEOUT_SEC atau gunakan fallback provider
- "Insufficient credit": Top-up credit di platform provider
- "Provider network error": Cek koneksi internet atau retry
- "Job cancelled": Normal, user membatalkan job

---

### 2.4 Provider Usage

Menampilkan statistik per AI provider (e.g., Gemini, OpenAI, Qwen).

**Kolom:**
- `Provider` - Nama provider (e.g., gemini, openai, qwen)
- `Success` - Jumlah job berhasil
- `Failed` - Jumlah job gagal
- `Total` - Total attempt
- `Success Rate` - Persentase berhasil
- `Fallback` - Berapa kali fallback digunakan

**Interpretasi:**
- Success rate per provider < 80%: Provider tidak stabil, tambahkan fallback
- Fallback count tinggi: Fallback policy sedang aktif, bagus (resiliency)
- Provider dengan success 0%: Kemungkinan API key expired atau config salah

**Aksi:**
- Jika 1 provider sering timeout: Tambahkan ke CLIP_PROVIDER_FALLBACKS
- Jika semua provider berhasil: Good! Keep current config
- Jika primary provider fail > 3 kali berturut-turut: Switch primary provider saat itu

---

### 2.5 Quality Gate Metrics

Menampilkan hasil quality gate check untuk semua klip.

**Kolom:**
- `Passed` - Klip lulus semua check
- `Warning` - Klip ada warning (boleh publish)
- `Blocked` - Klip diblokir (tidak boleh publish high severity)

**Top Failed Checks:** Ranking alasan check gagal
- `audio_clipping_threshold` - Audio clipping terdeteksi
- `subtitle_safe_zone` - Subtitle keluar safe zone
- `max_chars_per_line` - Subtitle char terlalu panjang
- `black_frame_threshold` - Black frame di awal/akhir
- dll

**Interpretasi:**
- Blocked > 10%: Relax threshold atau perbaiki video quality
- `audio_clipping_threshold` sering fail: Cek audio level atau lower threshold
- `subtitle_safe_zone` sering fail: Adjust safe zone atau AI cropping

**Aksi:**
- Untuk check sering fail: Turunkan severity dari HIGH ke WARNING (di config quality_gate_v2.py)
- Untuk check false positive: Disable check sementara sambil develop perbaikan

---

### 2.6 Platform Metrics

Menampilkan publish result per platform (TikTok, Instagram, YouTube Shorts).

**Kolom:**
- `Platform` - Nama platform
- `Published` - Klip successfully published
- `Scheduled` - Klip scheduled untuk publish nanti
- `Blocked` - Klip blocked (quality gate)
- `Failed` - Publish failed (API error, quota, etc)
- `Already Published` - Klip sudah dipublikasikan sebelumnya

**Interpretasi:**
- Published = 0: Cek Upload-Post API key atau platform credentials
- Failed > 5: Ada masalah publish API, cek error di logs
- Blocked > Published: Quality gate terlalu strict atau video quality kurang

---

### 2.7 Window Filter & Recent Jobs

- **Window**: Ubah window (24h / 7d / 30d / all) untuk melihat metrik dalam periode berbeda
- **Recent Jobs**: Toggle untuk melihat detail job terbaru (max 100 jobs)
- **Refresh**: Tombol untuk refresh data tanpa reload page

---

## 3. Investigasi Masalah Umum

### 3.1 Success Rate Turun (e.g., dari 95% ke 70%)

**Steps:**
1. Cek "Top Failure Reasons" - apa saja top 3 alasan?
2. Lihat "Stage Metrics" - stage mana yang fail?
3. Cek recent logs:
   ```bash
   docker compose logs backend -f --tail 100
   ```
4. Cek provider status:
   - Gemini: Login ke Google Cloud console, cek API quota
   - OpenAI: Check OpenAI dashboard, cek rate limits
   - Qwen: Check Alibaba Cloud

**Mitigasi:**
- Jika provider quota exceed: Upgrade plan atau tunggu reset
- Jika timeout tinggi: Tambahkan fallback provider
- Jika invalid config: Update .env dan restart

---

### 3.2 QA Blocked Tinggi (>20% klip)

**Steps:**
1. Lihat "Quality Gate Metrics" -> "Top Failed Checks"
2. Identifikasi check mana yang paling sering fail
3. Cek konfigurasi di `backend/app/services/quality_gate_v2.py`

**Mitigasi:**
- Jika audio_clipping: Reduce audio level di FFmpeg atau raise threshold
- Jika subtitle_safe_zone: Adjust crop area atau relax safe zone boundary
- Jika black_frame: Adjust video encoding atau relax threshold

---

### 3.3 Provider Fallback Tinggi (>30%)

**Steps:**
1. Lihat "Provider Usage" -> `Fallback` count
2. Cek `Top Failure Reasons` - apa trigger fallback?

**Interpretasi:**
- Fallback policy berfungsi = bagus (resiliency aktif)
- Jika fallback ke provider lain yang juga fail: Primary + fallback keduanya bermasalah
- Jika fallback selalu berhasil: Primary provider memang bermasalah

**Mitigasi:**
- Tingkatkan CLIP_PROVIDER_TIMEOUT_SEC jika timeout sering
- Ubah CLIP_PROVIDER_PRIMARY ke provider yang lebih stabil
- Jika fallback chain all fail: Perlu manual intervention (cek API keys, quota, etc)

---

### 3.4 Publish Failure Tinggi (>20% published failed)

**Steps:**
1. Lihat "Platform Metrics" -> `Failed` count per platform
2. Cek Upload-Post API status:
   ```bash
   curl -H "X-Upload-Post-Key: your-key" https://api.upload-post.com/status
   ```
3. Cek social media platform limits (TikTok rate limit, Instagram API quota, etc)

**Mitigasi:**
- Jika TikTok quota: Wait untuk reset atau upgrade plan
- Jika Instagram hashtag limit: Reduce hashtag per clip
- Jika YouTube network error: Retry later atau check network

---

### 3.5 Avg Duration Per Stage Tinggi

**Steps:**
1. Lihat "Stage Metrics" -> `avg_duration_ms` untuk stage lambat
2. Contoh interpretasi:
   - Download: 5000ms (5s) = normal untuk video besar
   - Transcribe: 30000ms (30s) = normal untuk audio panjang
   - Analyze: 20000ms (20s) = normal untuk AI call
   - Render: 60000ms (60s) = lambat untuk video pendek, cek FFmpeg

**Mitigasi:**
- Cek hardware (CPU, GPU, memory)
- Parallel processing: Increase MAX_CONCURRENT_JOBS jika ada resource
- Optimize FFmpeg filters

---

## 4. Checklist Harian Ops

### Pagi (Setiap 09:00 atau shift start)

- [ ] Buka Observability Dashboard
- [ ] Cek Success Rate (target ≥ 95%)
- [ ] Cek QA Blocked (target < 5%)
- [ ] Cek Top Failure Reasons (ada yang baru?)
- [ ] Cek Provider Usage (ada fallback?)
- [ ] Cek Platform Metrics (publish rate OK?)
- [ ] Jika ada alert: Document di incident log

### Siang (Setiap 13:00 atau mid-shift)

- [ ] Refresh dashboard
- [ ] Spot check recent jobs via "Recent Jobs" panel
- [ ] Monitor stage metrics (khususnya tahap yang paling sering fail)
- [ ] Jika success rate turun: Investigate top failure reasons

### Sore (Setiap 17:00 atau end of shift)

- [ ] Final check success rate untuk hari ini
- [ ] Document any anomalies
- [ ] Prepare untuk shift berikutnya

---

## 5. Checklist Mingguan Ops

### Tiap Hari Jumat atau end-of-week

- [ ] Generate report: Buka window "7d", screenshot summary
- [ ] Analyze trend: Success rate trend (up/down)?
- [ ] Quality gate: Apakah blocked rate stable?
- [ ] Provider: Ada provider yang consistently fail?
- [ ] Platform: Publish distribution merata? Ada platform khusus yang fail?
- [ ] Recommendation: Apa action items untuk minggu depan?
- [ ] Escalate: Jika ada critical issue, report ke tech lead

---

## 6. Response Time SLA

Gunakan Observability Dashboard untuk measure & track:

| Metric | SLA | Check di Dashboard |
|--------|-----|-------------------|
| Success Rate | ≥ 95% | Summary: `success_rate` |
| QA Blocked | < 5% | Summary: `blocked_publish / total_clips` |
| Publish Rate | ≥ 90% | Platform Metrics: `published / total` |
| Avg Duration (Full Job) | < 2 min | Stage Metrics: sum of all stages |
| Provider Availability | ≥ 99% | Provider Usage: `success_rate` per provider |

---

## 7. Privacy & Security Notes

### Jangan Expose:
- ❌ API keys / tokens di metrics
- ❌ Stack trace mentah
- ❌ Internal IP addresses
- ❌ Password atau credentials

### Sanitasi Data:
- ✅ Failure reasons di-normalize & trimmed
- ✅ Provider details generic (nama provider saja, bukan config)
- ✅ Job IDs OK untuk log tracing
- ✅ User IDs OK untuk analytics

### Access Control:
- Observability Dashboard memerlukan `X-Admin-Api-Key` header
- Config `ADMIN_API_KEY` di `.env` atau environment variable
- Jangan share admin key via email/chat, gunakan secure vault

---

## 8. Troubleshooting Dashboard

### Dashboard blank atau tidak load metrics

**Solusi:**
1. Cek browser console untuk error (F12)
2. Verify ADMIN_API_KEY di .env:
   ```bash
   echo $ADMIN_API_KEY
   ```
3. Test endpoint langsung:
   ```bash
   curl -H "X-Admin-Api-Key: $ADMIN_API_KEY" http://localhost:8000/api/ops/metrics
   ```
4. Cek backend logs:
   ```bash
   docker compose logs backend -f
   ```

### Metrics menunjukkan 0 di semua field

**Solusi:**
1. Cek apakah ada job yang sudah selesai
   ```bash
   docker compose exec backend python -c "
   from backend.app.db.ai_video_repo import AiVideoRepository
   repo = AiVideoRepository()
   jobs = repo.list_history(limit=10)
   print(f'Found {len(jobs)} jobs')
   for j in jobs[:3]:
       print(f\"  {j.get('jobId')}: {j.get('status')}\")"
   ```
2. Jika 0 jobs: System baru / belum ada job
3. Jika ada jobs: Cek backend logs untuk error

### Metrics outdated / tidak refresh

**Solusi:**
1. Klik tombol "Refresh" di dashboard
2. Clear browser cache (Ctrl+Shift+Del)
3. Restart backend:
   ```bash
   docker compose restart backend
   ```

---

## 9. Emergency Contacts

Jika ada issue kritis:
- Tech Lead: [contact]
- DevOps: [contact]
- On-call: [contact]

---

## 10. Useful Links

- Backend API Docs: http://localhost:8000/docs
- Metrics endpoint: http://localhost:8000/api/ops/metrics
- Health endpoint: http://localhost:8000/api/ops/health
- GitHub: https://github.com/mutonby/openshorts
- STEP 9 Plan: ../ROADMAP_CLIP_GENERATOR.md (STEP 9 section)

---

**Last Updated:** 27 May 2026
**Version:** 1.0 (STEP 9 - Observability Dashboard)
