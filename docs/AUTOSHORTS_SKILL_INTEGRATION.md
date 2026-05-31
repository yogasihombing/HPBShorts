# AutoShorts Skill Integration (Optional)

## Tujuan
Integrasi `skill-autoshorts` sebagai **external optional skill** untuk Agent AI HPBShorts tanpa mengganti pipeline Clip Generator utama.

Skill ini bukan pengganti Subtitle Accuracy Engine v2. Skill mengasumsikan video input sudah 9:16 dan tidak burn subtitle.

## Lokasi Skill
`external/skill-autoshorts`

## Cara Extract / Install
1. Pastikan folder skill ada:
```bash
ls external/skill-autoshorts
```
2. Buat venv khusus skill:
```bash
cd external/skill-autoshorts
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

## Setup .env Skill
Buat file:
`external/skill-autoshorts/.env`

Required keys:
- `GEMINI_API_KEY`
- `UPLOAD_POST_API_KEY`
- `UPLOAD_POST_PROFILE`
- `INPUT_FOLDER`
- `OUTPUT_FOLDER`
- `WHISPER_MODEL`
- `TIMEZONE`

## Env Optional di Project Utama
Tambahkan di `.env` utama (opsional):
```env
AUTOSHORTS_ENABLED=false
AUTOSHORTS_PATH=external/skill-autoshorts
AUTOSHORTS_TIMEOUT_SEC=120
AUTOSHORTS_ALLOW_PUBLISH=false
```

Default publish real tetap disabled.

## Cek ffmpeg
```bash
ffmpeg -version
```

## Endpoint Integrasi
- `GET /api/autoshorts/status`
- `POST /api/autoshorts/preflight`
- `POST /api/autoshorts/run`
- `GET /api/autoshorts/input-videos`
- `POST /api/autoshorts/import-video`

`/api/autoshorts/run` default aman dengan `dry_run=true`.
Command publish diblokir jika `AUTOSHORTS_ALLOW_PUBLISH=false`.

## AutoShorts Bridge Phase 1
Bridge phase 1 menambahkan import video lokal dari project utama ke folder input skill:

- copy only (tidak pernah move/delete source file)
- ekstensi didukung: `.mp4`, `.mov`, `.mkv`, `.m4v`, `.webm`
- sanitize filename + block path traversal
- jika `ffprobe` tersedia, backend mengembalikan:
  - `duration_sec`
  - `width`
  - `height`
  - `vertical_ok`
- jika tidak 9:16 (bukan vertical), sistem hanya warning (tidak blok import)

Contoh import:
```bash
curl -X POST http://localhost:8000/api/autoshorts/import-video \
  -H "Content-Type: application/json" \
  -d '{"source_path":"/absolute/path/video.mp4","overwrite":false}'
```

## AutoShorts Bridge Phase 2 (Safe Run)
Phase 2 menambah workflow aman dari UI Agent AI untuk menjalankan command berikut:
- `pick` (dry-run default)
- `list-processed` (dry-run default)
- `transcribe` (manual click, butuh video terpilih)
- `analyze` (manual click, butuh video terpilih)

Catatan penting:
- Tidak ada tombol extract/hook/preview/publish di phase ini.
- Publish tetap disabled default (`AUTOSHORTS_ALLOW_PUBLISH=false`).
- `analyze` dapat memanggil Gemini jika env skill sudah dikonfigurasi.

Payload endpoint tetap backward-compatible:
```json
{
  "command": "transcribe",
  "args": { "video_path": "/abs/path/di/external/skill-autoshorts/input/video.mp4" },
  "dry_run": false
}
```

Validasi keamanan:
- `video_path` wajib untuk `transcribe`/`analyze`.
- `video_path` harus file yang berada di folder input skill.
- output command disanitasi agar token/key tidak terekspos.

Artifact yang dideteksi setelah command:
- `output/<slug>/transcript.json`
- `output/<slug>/clips.json`

`<slug>` berasal dari nama file video tanpa ekstensi (spasi diganti `_`).

## AutoShorts Bridge Phase 3 (Artifact Viewer)
Phase 3 menambahkan viewer read-only untuk melihat artifact yang sudah ada:

- `GET /api/autoshorts/artifacts?video_path=...`
- `GET /api/autoshorts/transcript?video_path=...&limit=20`
- `GET /api/autoshorts/clips?video_path=...&limit=20`

Perilaku:
- Tidak ada Gemini call otomatis.
- Tidak ada Upload-Post call.
- Tidak ada publish/extract/hook/preview.
- Jika file belum ada, response aman (`ok=false` + reason), bukan error 500.

Kapan artifact muncul:
- `transcript.json` tersedia setelah **Transcribe Selected** sukses.
- `clips.json` tersedia setelah **Analyze Selected** sukses.

Lokasi artifact:
- `output/<slug>/transcript.json`
- `output/<slug>/clips.json`

UI Agent AI menampilkan:
- daftar segment transcript (`start`, `end`, `text`)
- daftar kandidat clip (`id`, `start`, `end`, `duration`, `hook_text`, `viral_score`, `reason`)

## AutoShorts Bridge Phase 4 (Manual Candidate Actions)
Phase 4 menambah aksi manual berbasis kandidat dari `clips.json`:

- `POST /api/autoshorts/extract`
- `POST /api/autoshorts/hook`
- `POST /api/autoshorts/preview`

Payload:
```json
{
  "video_path": "/abs/path/di/input/video.mp4",
  "clip_id": 1
}
```

Flow manual QA:
1. Pilih video input.
2. `View Clip Candidates`.
3. Pilih satu candidate (`Select Candidate`).
4. Jalankan `Extract Candidate`.
5. Jalankan `Add Hook Overlay`.
6. Jalankan `Generate Preview Frame`.

Artifact path yang dihasilkan (per clip):
- `output/<slug>/clip_<id>_raw.mp4`
- `output/<slug>/clip_<id>_final.mp4`
- `output/<slug>/preview_clip_<id>_final.png`

Catatan:
- Tetap **tidak ada publish** di phase ini.
- Tidak ada Upload-Post call.
- Tidak ada Gemini call otomatis.
- `preview` hanya bisa dijalankan setelah final clip tersedia.

## AutoShorts Bridge Phase 5 (Candidate Artifact Status + Inline Preview)
Phase 5 menambah status read-only per candidate:

- `GET /api/autoshorts/candidate-artifacts?video_path=...&clip_id=...`

Response berisi status:
- `raw_clip`
- `final_clip`
- `preview_image`

Jika file belum ada, backend mengembalikan `exists=false` (tidak error 500).

Untuk preview image, backend menyediakan URL read-only:
- `GET /api/autoshorts/preview-image?video_path=...&clip_id=...`

UI Agent AI:
- tombol `Refresh Candidate Artifacts`
- status artifact + ukuran file
- inline render preview image jika tersedia
- fallback ke path copyable jika image belum ada

Catatan:
- tetap read-only untuk pengecekan status
- tidak ada publish
- tidak ada Upload-Post call

## AutoShorts Bridge Phase 6 (Approval List)
Phase 6 menambah approval operator untuk kandidat clip tanpa publish:

- `GET /api/autoshorts/approvals?video_path=...`
- `POST /api/autoshorts/approval`
- `POST /api/autoshorts/approvals/bulk`

File approval disimpan di:
- `external/skill-autoshorts/output/<slug>/approvals.json`

Schema:
```json
{
  "video": "...",
  "updated_at": "...",
  "approvals": [
    {
      "clip_id": 1,
      "approved": true,
      "note": "",
      "updated_at": "..."
    }
  ]
}
```

UI Agent AI:
- toggle `Approve / Reject` per candidate
- note opsional (maks 500 karakter)
- badge status `Approved / Rejected / Pending`
- filter `All / Approved / Rejected / Pending`
- tombol `Save Approvals` (bulk save)

Catatan:
- publish tetap disabled
- tidak ada Gemini call tambahan
- tidak ada Upload-Post call

## AutoShorts Bridge Phase 7 (Approval Summary + Export Review Report)
Phase 7 menambah ringkasan approval dan export report editorial:

- `GET /api/autoshorts/approval-summary?video_path=...`
- `POST /api/autoshorts/approval-report`

Ringkasan berisi:
- `total_candidates`
- `approved`
- `rejected`
- `pending`

Export report (JSON) disimpan di:
- `external/skill-autoshorts/output/<slug>/approval_report.json`

Isi report meliputi:
- clip candidate (`clip_id`, `start`, `end`, `duration`, `hook_text`, `viral_score`, `reason`)
- approval (`approved`, `note`)
- artifact status (`raw_clip_exists`, `final_clip_exists`, `preview_image_exists`)

UI Agent AI:
- kartu summary Approved / Rejected / Pending / Total
- tombol `Export Approval Report`
- menampilkan path file report hasil export

## AutoShorts Bridge Phase 8 (Draft Publish Plan Lokal)
Phase 8 menambah draft publish plan lokal dari candidate yang sudah approved:

- `GET /api/autoshorts/publish-plan?video_path=...`
- `POST /api/autoshorts/publish-plan`
- `POST /api/autoshorts/publish-plan/item`

File plan disimpan di:
- `external/skill-autoshorts/output/<slug>/publish_plan.json`

Catatan:
- Hanya menyusun rencana lokal, tidak upload/publish.
- Jika final clip belum ada, item tetap masuk plan dengan warning.
- Default schedule dibuat harian (1 item per hari) mulai besok jam 10:00 timezone lokal.

## AutoShorts Bridge Phase 9 (Review Bundle Export)
Phase 9 menambah export bundle review lokal untuk candidate approved:

- `POST /api/autoshorts/review-bundle`
- `GET /api/autoshorts/review-bundle?video_path=...`

Lokasi bundle:
- `external/skill-autoshorts/output/<slug>/review_bundle/`

Isi bundle:
- `manifest.json` (wajib)
- `approval_report.json` (jika tersedia)
- `publish_plan.json` (jika tersedia)
- preview image untuk candidate approved (jika tersedia)
- `README.txt`

Catatan penting:
- Read/write hanya lokal filesystem, tanpa network eksternal.
- Jika file report/plan/preview belum ada, status jadi warning, bukan crash.
- Publish/upload tetap disabled.

## AutoShorts Bridge Phase 10 (Hardening + ZIP Review Bundle)
Phase 10 menambah hardening ringan + ZIP export dari bundle review yang sudah ada:

- `POST /api/autoshorts/review-bundle/zip`
- `GET /api/autoshorts/review-bundle/zip?video_path=...`
- `GET /api/autoshorts/bridge-ready?video_path=...`

Lokasi ZIP:
- `external/skill-autoshorts/output/<slug>/review_bundle.zip`

Aturan ZIP:
- Hanya file di dalam folder `review_bundle/`.
- Tidak memasukkan source video dari luar bundle.
- Overwrite ZIP lama secara aman.
- Jika `review_bundle` atau `manifest.json` belum ada, backend return error aman.

Checklist readiness (`bridge-ready`):
- `input_video_exists`
- `clips_json_exists`
- `approvals_exists`
- `approved_candidates`
- `publish_plan_exists`
- `review_bundle_exists`
- `preview_images_ready`

Final internal QA flow (tanpa publish):
1. Import video ke input.
2. Transcribe + Analyze (manual).
3. Approve candidates.
4. Export approval report.
5. Build draft publish plan.
6. Export review bundle.
7. Check bridge readiness.
8. Create + download ZIP review bundle.

Catatan:
- Publish tetap disabled.
- Tidak ada Upload-Post call.
- Tidak ada network eksternal.

Catatan:
- publish tetap disabled
- tidak ada Upload-Post call
- tidak ada Gemini call tambahan

## AutoShorts Bridge Phase 8 (Draft Publish Plan)
Phase 8 menambahkan draft publish plan lokal dari candidate yang sudah approved:

- `GET /api/autoshorts/publish-plan?video_path=...`
- `POST /api/autoshorts/publish-plan`
- `POST /api/autoshorts/publish-plan/item`

File plan disimpan di:
- `external/skill-autoshorts/output/<slug>/publish_plan.json`

Aturan:
- hanya candidate approved yang masuk plan
- default schedule: 1 item per hari, mulai besok jam 10:00 (timezone lokal, default `Asia/Jakarta`)
- jika final clip belum ada, item tetap masuk dengan warning
- title awal dari `hook_text`
- description awal dari `reason`/note approval

UI Agent AI:
- tombol `Build Draft Publish Plan`
- panel item plan untuk review/edit:
  - title
  - description
  - schedule_at
  - platforms
  - final clip status/path
  - preview path
- warning jelas: draft only, tidak melakukan publish/upload

Catatan:
- publish tetap disabled
- tidak ada Upload-Post call
- tidak ada Gemini call

## Jalankan CLI Manual (Aman)
```bash
cd external/skill-autoshorts
./venv/bin/python autoshorts.py --help
./venv/bin/python autoshorts.py pick
./venv/bin/python autoshorts.py list-processed
./venv/bin/python autoshorts.py transcribe <video>
./venv/bin/python autoshorts.py analyze <video>
```

## Catatan Risiko
- Video wajib vertical 9:16.
- Tidak melakukan crop/reformat/burn subtitle.
- Butuh Gemini API + Upload-Post profile.
- First run Whisper bisa download model.
- Publish real harus diuji manual dan tetap disabled by default.

## Rollback
1. Set `AUTOSHORTS_ENABLED=false`.
2. Restart backend/frontend.
3. Jika perlu, hapus folder:
```bash
rm -rf external/skill-autoshorts
```
