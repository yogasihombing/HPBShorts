# Worker Cutover Evidence Report

## Summary
- Generated at: 2026-05-25T16:12:13+07:00
- Environment label: local
- Public base URL: http://localhost:8080
- Expected worker mode: ai_video
- Overall status: READY

## Checklist
| Check | Result | Notes |
|---|---|---|
| Worker mode ai_video | PASS | Effective mode ai_video |
| Legacy mode not active | PASS | No legacy mode logs found |
| App health live | PASS | HTTP 200 |
| App health ready | PASS | HTTP 200 |
| Frontend root | PASS | HTTP 200 |
| Smoke AI video | PASS | Smoke completed |
| Video serving | PASS | http://localhost:8080/videos/ai_video_dfa7b654-d438-4016-b316-19f1fb064acc/result.mp4 200 |
| Scanner readiness | PASS | Both scanners READY |
| Docker/process evidence | PASS | NO DEDICATED WORKER SERVICE FOUND |

## Raw Outputs

### Server Info: date
```bash
date
```
```text
Mon May 25 16:12:13 WIB 2026
```

### Server Info: hostname
```bash
hostname
```
```text
MacBook-Pro-PensiunKu.local
```

### Server Info: uname
```bash
uname -a
```
```text
Darwin MacBook-Pro-PensiunKu.local 25.5.0 Darwin Kernel Version 25.5.0: Mon Apr 27 20:31:18 PDT 2026; root:xnu-12377.121.6~2/RELEASE_X86_64 x86_64
```

### Server Info: docker version
```bash
docker --version
```
```text
Docker version 29.4.3, build 055a478
```

### Server Info: docker compose version
```bash
docker compose version
```
```text
Docker Compose version v5.1.4
```

### Server Info: disk
```bash
df -h
```
```text
Filesystem        Size    Used   Avail Capacity iused ifree %iused  Mounted on
/dev/disk1s1s1   466Gi    12Gi   182Gi     7%    459k  1.9G    0%   /
devfs            194Ki   194Ki     0Bi   100%     672     0  100%   /dev
/dev/disk1s3     466Gi   2.7Gi   182Gi     2%    1.5k  1.9G    0%   /System/Volumes/Preboot
/dev/disk1s5     466Gi   6.0Gi   182Gi     4%       6  1.9G    0%   /System/Volumes/VM
/dev/disk1s6     466Gi   3.5Mi   182Gi     1%      34  1.9G    0%   /System/Volumes/Update
/dev/disk1s2     466Gi   262Gi   182Gi    59%    1.9M  1.9G    0%   /System/Volumes/Data
map auto_home      0Bi     0Bi     0Bi   100%       0     0     -   /System/Volumes/Data/home
/dev/disk3s1      22Gi    21Gi   551Mi    98%    608k  5.6M   10%   /Library/Developer/CoreSimulator/Volumes/iOS_23D8133
```

### Server Info: memory
```bash
free -h
```
```text
./scripts/collect_worker_cutover_evidence.sh: line 57: free: command not found
```

### Docker Compose PS
```bash
bash -lc docker compose -p 'hpb_ai_video' -f docker-compose.yml -f docker-compose.prod.yml ps
```
```text
NAME                      IMAGE                   COMMAND                  SERVICE    CREATED          STATUS                    PORTS
hpb_ai_video-backend-1    hpb_ai_video-backend    "sh -c 'uvicorn app:…"   backend    52 seconds ago   Up 49 seconds (healthy)   8000/tcp
hpb_ai_video-db-1         postgres:16-alpine      "docker-entrypoint.s…"   db         7 hours ago      Up 2 hours (healthy)      5432/tcp
hpb_ai_video-frontend-1   hpb_ai_video-frontend   "/docker-entrypoint.…"   frontend   52 seconds ago   Up 50 seconds (healthy)   80/tcp, 8080/tcp
hpb_ai_video-nginx-1      nginx:1.27-alpine       "/docker-entrypoint.…"   nginx      7 hours ago      Up 2 hours (healthy)      127.0.0.1:8080->80/tcp
```

### Docker Compose Config Worker Mode
```bash
bash -lc docker compose -p 'hpb_ai_video' -f docker-compose.yml -f docker-compose.prod.yml config | grep -i WORKER_MODE -n || true
```
```text
23:      BACKGROUND_WORKER_MODE: external
105:      BACKGROUND_WORKER_MODE: external
184:      BACKGROUND_WORKER_MODE: external
264:      BACKGROUND_WORKER_MODE: external
```

### Docker PS names/command
```bash
bash -lc docker ps --format '{{.Names}} {{.Command}}'
```
```text
hpb_ai_video-backend-1 "sh -c 'uvicorn app:…"
hpb_ai_video-frontend-1 "/docker-entrypoint.…"
hpb_ai_video-nginx-1 "/docker-entrypoint.…"
hpb_ai_video-db-1 "docker-entrypoint.s…"
openshorts-nginx-1 "/docker-entrypoint.…"
openshorts-backend-1 "sh -c 'uvicorn app:…"
openshorts-db-1 "docker-entrypoint.s…"
openshorts-frontend-1 "/docker-entrypoint.…"
```

### Docker Logs backend
```bash
bash -lc docker compose -p 'hpb_ai_video' -f docker-compose.yml -f docker-compose.prod.yml logs --tail=120 backend || true
```
```text
backend-1  | INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
backend-1  | INFO:     Started parent process [7]
backend-1  | INFO:     Started server process [9]
backend-1  | INFO:     Waiting for application startup.
backend-1  | INFO:     Started server process [10]
backend-1  | INFO:     Waiting for application startup.
backend-1  | INFO:     Application startup complete.
backend-1  | INFO:     Application startup complete.
backend-1  | INFO:     127.0.0.1:47248 - "GET /api/health/live HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/health/ready HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/health/live HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/health/live HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/health/ready HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/ai-video/usage HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "POST /api/ai-video/generate HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/ai-video/status/6109cccc-bf87-40a4-ad95-7272fdcc69f6 HTTP/1.1" 200 OK
backend-1  | [AI-VIDEO] job_id=6109cccc-bf87-40a4-ad95-7272fdcc69f6 provider=google_veo status=queued->processing
backend-1  | [AI-VIDEO] job_id=6109cccc-bf87-40a4-ad95-7272fdcc69f6 provider=google_veo operation_id=fallback_6109cccc-bf87-40a4-ad95-7272fdcc69f6 status=processing
backend-1  | [AI-VIDEO] job_id=6109cccc-bf87-40a4-ad95-7272fdcc69f6 provider=google_veo status=completed completed_at=None
backend-1  | INFO:     127.0.0.1:34026 - "GET /api/health/live HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.1:0 - "GET /api/ai-video/status/6109cccc-bf87-40a4-ad95-7272fdcc69f6 HTTP/1.1" 200 OK
backend-1  | INFO:     172.20.0.5:37422 - "HEAD /videos/ai_video_6109cccc-bf87-40a4-ad95-7272fdcc69f6/result.mp4 HTTP/1.0" 200 OK
```

### Docker Logs worker
NO DEDICATED WORKER SERVICE FOUND

### Process: worker_runner
```bash
bash -lc ps aux | grep worker_runner | grep -v grep || true
```
```text
```

### Process: python
```bash
bash -lc ps aux | grep python | grep -v grep || true
```
```text
macpensiunku      1733   0.0  0.5 1492460308  78116   ??  S     2:07PM   0:11.19 /Applications/Visual Studio Code.app/Contents/Frameworks/Code Helper (Plugin).app/Contents/MacOS/Code Helper (Plugin) /Users/macpensiunku/.vscode/extensions/ms-python.vscode-pylance-2026.2.1/dist/server.bundle.js --cancellationReceive=file:91f10d0629367f5ff775752bc4949226cec4d78aa9 --node-ipc --clientProcessId=1176
macpensiunku      1567   0.0  0.0 33686636   2284   ??  S     2:07PM   0:00.29 /Users/macpensiunku/.vscode/extensions/ms-python.vscode-python-envs-1.30.0-darwin-x64/python-env-tools/bin/pet server
macpensiunku      1236   0.0  0.0 33686196   2128   ??  S     2:07PM   0:00.64 /Users/macpensiunku/.vscode/extensions/ms-python.python-2026.4.0-darwin-x64/python-env-tools/bin/pet server
```

### Cron check
```bash
bash -lc crontab -l 2>/dev/null || true
```
```text
```

### Root cron check
```bash
bash -lc sudo crontab -l 2>/dev/null || true
```
```text
```

### Cron grep
```bash
bash -lc grep -R 'worker_runner' /etc/cron* /var/spool/cron 2>/dev/null || true
```
```text
```

### Systemd check
```bash
bash -lc systemctl list-units --type=service 2>/dev/null | grep -i worker || true
```
```text
```

### Systemd grep
```bash
bash -lc grep -R 'worker_runner' /etc/systemd/system /lib/systemd/system 2>/dev/null || true
```
```text
```

### Supervisor check
```bash
bash -lc sudo supervisorctl status 2>/dev/null || true
```
```text
```

### Supervisor grep
```bash
bash -lc grep -R 'worker_runner' /etc/supervisor* 2>/dev/null || true
```
```text
```

### Health live
```bash
curl -sS http://localhost:8080/api/health/live
```
```text
{"status":"ok","timestamp":"2026-05-25T09:12:15.633050+00:00"}```

### Health ready
```bash
curl -sS http://localhost:8080/api/health/ready
```
```text
{"status":"ok","appEnv":"production","database":"ok","storage":"ok","providerConfigured":true,"timestamp":"2026-05-25T09:12:15.661288+00:00"}```

### Frontend root
```bash
curl -sS http://localhost:8080/
```
```text
<!doctype html>
<html lang="en">

<head>
  <meta charset="UTF-8" />
  <link rel="icon" type="image/png" href="/logo-hpb.png" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />

  <!-- Primary SEO Meta Tags -->
  <title>Hits Pemuda Batak - Free Open Source Clip Generator & AI UGC Video Creator | TikTok, Reels & Shorts</title>
    <meta name="description" content="Free open source clip generator & AI UGC video creator. Turn your long-form videos into viral shorts or generate marketing videos with AI actors for any business. From $0.65/video." />
  <meta name="keywords"
    content="free clip generator, open source clip generator, AI clip generator, free video clip generator, AI video clipping tool, AI short video generator, vertical video maker, open source video editor, YouTube Shorts maker, Instagram Reels creator, video repurposing tool, AI viral moment detection, auto subtitle generator, AI voice dubbing, Opus Clip alternative free, free YouTube thumbnail generator, AI YouTube title generator, free YouTube description generator" />
  <meta name="author" content="Hits Pemuda Batak" />
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1" />
  <link rel="canonical" href="https://www.instagram.com/hitspemudabatak/" />

  <!-- Open Graph / Facebook -->
  <meta property="og:type" content="website" />
  <meta property="og:url" content="https://www.instagram.com/hitspemudabatak/" />
  <meta property="og:title"
    content="Hits Pemuda Batak - Free Clip Generator & AI UGC Video Creator" />
  <meta property="og:description"
    content="3 free tools in 1: clip generator, AI UGC video creator with AI actors, and YouTube Studio. Turn videos into viral shorts or generate marketing videos for any business. Open source, self-hosted." />
  <meta property="og:image" content="/og-image.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:site_name" content="Hits Pemuda Batak" />
  <meta property="og:locale" content="en_US" />

  <!-- Twitter Cards -->
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:url" content="https://www.instagram.com/hitspemudabatak/" />
  <meta name="twitter:title"
    content="Hits Pemuda Batak - Free Clip Generator & AI UGC Video Creator" />
  <meta name="twitter:description"
    content="3 free tools in 1: clip generator, AI UGC video creator with AI actors, and YouTube Studio. Open source, self-hosted, no watermarks." />
  <meta name="twitter:image" content="/og-image.png" />

  <!-- JSON-LD Structured Data -->
  <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "WebPage",
          "name": "Hits Pemuda Batak - Free Open Source Clip Generator",
          "description": "Free open source clip generator that turns your long-form videos into viral TikTok, Instagram Reels & YouTube Shorts automatically with AI-powered viral moment detection, smart cropping, and a free AI YouTube thumbnail studio.",
          "url": "https://www.instagram.com/hitspemudabatak/",
          "datePublished": "2024-06-01",
          "dateModified": "2026-03-20",
          "inLanguage": "en-US",
          "speakable": {
            "@type": "SpeakableSpecification",
            "cssSelector": ["h1", ".hero-description", ".faq-answer"]
          }
        },
        {
          "@type": "SoftwareApplication",
          "name": "Hits Pemuda Batak",
          "alternateName": "Hits Pemuda Batak Free Clip Generator",
          "description": "Free open source AI clip generator. Transforms your long-form videos into viral-ready short clips for TikTok, Instagram Reels, and YouTube Shorts using Google Gemini AI. Includes free AI YouTube thumbnail generator, title suggestions, description writer, and direct YouTube publishing.",
          "applicationCategory": "MultimediaApplication",
          "operatingSystem": "Cross-platform (Docker)",
          "url": "https://www.instagram.com/hitspemudabatak/",
          "downloadUrl": "https://www.instagram.com/hitspemudabatak/",
          "softwareVersion": "2.0",
          "screenshot": "/og-image.png",
          "featureList": [
            "Free AI clip generator with viral moment detection",
            "Open source clip generator — self-hosted with Docker",
            "AI viral moment detection with Google Gemini 3.0 Flash",
            "Smart 9:16 vertical cropping with face tracking",
            "Automatic subtitle generation with word-level timestamps",
            "AI voice dubbing in 30+ languages via ElevenLabs",
            "Local video file upload support",
            "Hook text overlays with styled fonts",
            "AI-generated video effects via FFmpeg",
            "Direct social media posting",
            "Free AI YouTube thumbnail generator",
            "Free AI YouTube title generator with 10 viral suggestions",
            "Free AI YouTube description generator with chapter timestamps",
            "YouTube Studio: thumbnails, titles, descriptions & direct publishing — all free",
            "AI UGC video creator with AI actors and lip-sync",
            "Generate marketing videos for any business from $0.65",
            "Shared AI avatar gallery",
            "Public video gallery with SEO pages",
            "S3 cloud backup",
            "Self-hosted Docker deployment"
          ],
          "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock"
          },
          "author": {
            "@type": "Organization",
            "name": "Hits Pemuda Batak",
            "url": "https://www.instagram.com/hitspemudabatak/"
          }
        },
        {
          "@type": "FAQPage",
          "mainEntity": [
            {
              "@type": "Question",
              "name": "What is Hits Pemuda Batak?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Hits Pemuda Batak is a free, open source AI clip generator that automatically transforms your long-form videos — podcasts, webinars, livestreams, vlogs, interviews — into viral-ready short clips (9:16 vertical format) for TikTok, Instagram Reels, and YouTube Shorts. It uses Google Gemini 3.0 Flash AI to detect the most engaging viral moments, then applies smart cropping with MediaPipe face tracking, automatic subtitles via faster-whisper, and optional AI voice dubbing in over 30 languages via ElevenLabs. According to HubSpot's 2025 State of Marketing report, short-form video delivers the highest ROI of any content format."
              }
            },
            {
              "@type": "Question",
              "name": "How does Hits Pemuda Batak detect viral moments in videos?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Hits Pemuda Batak uses a multi-step AI pipeline: first, it transcribes the video with word-level timestamps using faster-whisper. Then, PySceneDetect identifies scene boundaries. Finally, Google Gemini 3.0 Flash AI analyzes the transcript and scene data to identify the 3 to 15 most engaging moments (15-60 seconds each), scoring them for viral potential based on emotional impact, hook strength, and shareability."
              }
            },
            {
              "@type": "Question",
              "name": "Is Hits Pemuda Batak really free? What's the catch?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Hits Pemuda Batak is 100% free and open source. You self-host it using Docker on your own machine or server. It uses three external APIs — all with free tiers. Google Gemini API (required) powers AI analysis, viral moment detection, and thumbnail generation — free tier includes 1,500 requests per day. ElevenLabs API (optional) enables AI voice dubbing in 30+ languages — free tier included. Upload-Post API (optional) allows direct publishing to YouTube, TikTok, and Instagram — also free tier. There are no watermarks, no usage limits, and no subscription fees."
              }
            },
            {
              "@type": "Question",
              "name": "How does the AI vertical cropping work?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Hits Pemuda Batak offers two intelligent cropping modes. TRACK mode uses MediaPipe face detection with YOLOv8 fallback to follow a single subject with stabilized 'Heavy Tripod' camera movement, preventing jitter. GENERAL mode handles group shots and landscapes by creating a blurred background layout that preserves the full width. A SpeakerTracker prevents rapid switching between subjects for smooth, professional results."
              }
            },
            {
              "@type": "Question",
              "name": "Is there a free alternative to Opus Clip?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Yes. Hits Pemuda Batak is a free, open source alternative to Opus Clip that you can self-host. Unlike Opus Clip's $15-228/month pricing, Hits Pemuda Batak is completely free with no watermarks or usage limits. It offers comparable AI viral moment detection powered by Google Gemini, smart vertical cropping with face tracking, automatic subtitles, and AI voice dubbing — all running on your own infrastructure with full data privacy."
              }
            },
            {
              "@type": "Question",
              "name": "Can Hits Pemuda Batak add subtitles and translate videos?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Yes. Hits Pemuda Batak automatically generates subtitles using faster-whisper with word-level timestamps and burns them into the video using FFmpeg. For translation, it integrates with ElevenLabs AI dubbing to translate and dub video audio into over 30 languages, preserving the original speaker's voice characteristics. The dubbed video is automatically re-transcribed and subtitled in the new language."
              }
            },
            {
              "@type": "Question",
              "name": "Can Hits Pemuda Batak generate YouTube thumbnails and titles for free?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Yes. Hits Pemuda Batak includes a free AI YouTube thumbnail generator, a free AI YouTube title generator, and a free AI YouTube description generator — all powered by Google Gemini 3.0 Flash. Upload your video and the AI suggests 10 viral title options with an interactive refinement chat. Then it generates multiple thumbnail designs using AI image generation — upload a face photo and background for personalized results. The studio also auto-generates YouTube descriptions with chapter timestamps and lets you publish directly to YouTube. Everything is 100% free with the Gemini free tier."
              }
            },
            {
              "@type": "Question",
              "name": "Is there a free open source clip generator?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Yes — Hits Pemuda Batak is a 100% free, open source clip generator. Unlike paid clip generators like Opus Clip ($15-228/month) or Kapwing ($24-79/month), Hits Pemuda Batak lets you generate unlimited clips with no watermarks, no usage limits, and no subscription fees. It also includes a free AI YouTube thumbnail generator, free AI YouTube title generator, and free AI YouTube description generator — features that other clip generators charge extra for. You self-host it with Docker on your own machine for full privacy and control."
              }
            }
          ]
        },
        {
          "@type": "Organization",
          "name": "Hits Pemuda Batak",
          "url": "https://www.instagram.com/hitspemudabatak/",
          "logo": "/logo-hpb.png",
          "sameAs": [
            "https://www.facebook.com/HitsPemudaBatak",
            "https://www.instagram.com/hitspemudabatak/",
            "https://www.tiktok.com/@hitspemudabatak",
            "https://www.youtube.com/@hitspemudabatakofficial"
          ]
        }
      ]
    }
    </script>
  <script type="module" crossorigin src="/assets/index-43734971.js"></script>
  <link rel="stylesheet" href="/assets/index-1c586f77.css">
</head>

<body>
  <div id="root"></div>
  
</body>

</html>
```

### Worker cutover validator
```bash
bash -lc python3 scripts/validate_worker_cutover.py
```
```text
[cutover] WORKER_MODE=<unset>
[cutover] LEGACY_WORKER_ENABLED=<unset>
[cutover] VALIDATE_LEGACY_WORKER=False
[cutover] PASS
```

### Thin wrapper readiness scanner
```bash
bash -lc python3 scripts/check_app_py_thin_wrapper_readiness.py
```
```text
[ThinWrapper Readiness] app.py imports/usages in tests
- tests/test_ai_video_legacy_compatibility.py: app
- tests/test_legacy_compatibility_wrappers.py: app
- tests/test_modular_endpoint_ownership.py: app

[Critical Legacy Symbol Hits (non-allowlist)]
- none

READY
```

### Legacy export usage scanner
```bash
bash -lc python3 scripts/check_legacy_export_usage.py
```
```text
[Legacy Runtime Dependency Scan]
- tests/test_ai_video_legacy_compatibility.py:3 import app -> use backend.app.main app
- tests/test_modular_endpoint_ownership.py:3 import app -> use backend.app.main app
- tests/test_legacy_compatibility_wrappers.py:3 import app -> use backend.app.main app
- backend/app/workers/legacy_worker_adapter.py:11 legacy_app import

[Allowed legacy dependency reason]
- backend/app/workers/legacy_worker_adapter.py:11 (isolated non-AI legacy worker flow)

READY
```

### AI Video smoke
```bash
bash -lc SMOKE_USER_ID='smoke_cutover_20260525_161213' SMOKE_TIMEOUT_SECONDS='300' SMOKE_BASE_URL='http://localhost:8080' ./.venv/bin/python scripts/smoke_ai_video.py
```
```text
[CONFIG] {'base_url': 'http://localhost:8080', 'timeout': 300, 'expect_https': False, 'skip_generate': False, 'use_real_provider': False, 'smoke_user_id': 'smoke_cutover_20260525_161213'}
[/] {'status': 200, 'body': '<!doctype html>\n<html lang="en">\n\n<head>\n  <meta charset="UTF-8" />\n  <link rel="icon" type="image/png" href="/logo-hpb.png" />\n  <meta name="viewport" content='}
[/api/health/live] {'status': 200, 'body': '{"status":"ok","timestamp":"2026-05-25T09:12:16.931917+00:00"}'}
[/api/health/ready] {'status': 200, 'body': '{"status":"ok","appEnv":"production","database":"ok","storage":"ok","providerConfigured":true,"timestamp":"2026-05-25T09:12:16.936178+00:00"}'}
[/api/ai-video/usage] {'status': 200, 'body': '{"dailyLimit":20,"usedToday":0,"remainingToday":20,"creditBalance":10,"requireCredit":false}'}
[GENERATE] {'status': 200, 'body': '{"jobId":"11192916-cecb-4739-802c-ab11255cd92d","status":"queued"}'}
[JOB_ID] 11192916-cecb-4739-802c-ab11255cd92d
[POLL] {'status': 'processing', 'progress': 15}
[POLL] {'status': 'completed', 'progress': 100}
[FINAL] {'status': 'completed', 'videoUrl': '/videos/ai_video_11192916-cecb-4739-802c-ab11255cd92d/result.mp4', 'errorCode': None, 'errorMessage': None}
```

### Video HEAD
```bash
curl -I 'http://localhost:8080/videos/ai_video_dfa7b654-d438-4016-b316-19f1fb064acc/result.mp4'
```
```text
HTTP/1.1 200 OK
Server: nginx/1.27.5
Date: Mon, 25 May 2026 09:12:27 GMT
Content-Type: video/mp4
Content-Length: 5597258
Connection: keep-alive
accept-ranges: bytes
last-modified: Mon, 25 May 2026 09:12:22 GMT
etag: "d2e539b8f4fe01d50f1e8e529ed09aa5"
X-Content-Type-Options: nosniff
X-Frame-Options: SAMEORIGIN
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()

```

