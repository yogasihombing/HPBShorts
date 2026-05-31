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

`/api/autoshorts/run` default aman dengan `dry_run=true`.
Command publish diblokir jika `AUTOSHORTS_ALLOW_PUBLISH=false`.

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
