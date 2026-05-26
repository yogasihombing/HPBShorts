import json
import os
import time
from urllib import request, error

BASE_URL = os.environ.get('SMOKE_BASE_URL', 'http://localhost:8080').rstrip('/')
TIMEOUT_SECONDS = int(os.environ.get('SMOKE_TIMEOUT_SECONDS', '300'))
EXPECT_HTTPS = os.environ.get('SMOKE_EXPECT_HTTPS', 'false').lower() in ('1', 'true', 'yes')
SKIP_GENERATE = os.environ.get('SMOKE_SKIP_GENERATE', 'false').lower() in ('1', 'true', 'yes')
USE_FALLBACK_PROMPT = os.environ.get('SMOKE_USE_FALLBACK_PROMPT', 'true').lower() in ('1', 'true', 'yes')
USE_REAL_PROVIDER = os.environ.get('SMOKE_USE_REAL_PROVIDER', 'false').lower() in ('1', 'true', 'yes')
SMOKE_USER_ID = os.environ.get('SMOKE_USER_ID') or f"smoke_{int(time.time())}"


def _log(title, payload):
    print(f'[{title}] {payload}')


def _headers():
    return {'X-User-Id': SMOKE_USER_ID}


def _http_get(path, timeout=30):
    req = request.Request(f"{BASE_URL}{path}", method='GET', headers=_headers())
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            return resp.status, body
    except error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='replace')
    except Exception as e:
        return 0, str(e)


def _http_post_json(path, payload, timeout=60):
    data = json.dumps(payload).encode('utf-8')
    req = request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method='POST',
        headers={'Content-Type': 'application/json', **_headers()},
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            return resp.status, body
    except error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='replace')
    except Exception as e:
        return 0, str(e)


def main():
    _log('CONFIG', {
        'base_url': BASE_URL,
        'timeout': TIMEOUT_SECONDS,
        'expect_https': EXPECT_HTTPS,
        'skip_generate': SKIP_GENERATE,
        'use_real_provider': USE_REAL_PROVIDER,
        'smoke_user_id': SMOKE_USER_ID,
    })

    if EXPECT_HTTPS and not BASE_URL.startswith('https://'):
        _log('ERROR', 'SMOKE_EXPECT_HTTPS=true but base URL is not https')
        return 1

    status, body = _http_get('/')
    _log('/', {'status': status, 'body': body[:160]})
    if status != 200:
        return 1

    for path in ['/api/health/live', '/api/health/ready', '/api/ai-video/usage']:
        status, body = _http_get(path)
        _log(path, {'status': status, 'body': body[:300]})
        if status != 200 and path != '/api/ai-video/usage':
            return 1

    if SKIP_GENERATE:
        _log('SKIP', 'SMOKE_SKIP_GENERATE=true, stop after health/usage checks.')
        return 0

    if USE_REAL_PROVIDER:
        # Keep real-provider prompt short/cost-aware.
        prompt = 'Video pendek suasana pagi di taman kota Indonesia, kamera smooth, gaya realistis.'
    else:
        prompt = (
            'Seorang pensiunan Indonesia tersenyum sambil menggunakan aplikasi di ruang tamu, suasana hangat, kamera bergerak pelan.'
            if USE_FALLBACK_PROMPT
            else 'Video product promo modern untuk aplikasi mobile, kamera smooth, pencahayaan natural.'
        )
    payload = {
        'prompt': prompt,
        'style': 'cinematic',
        'aspectRatio': '9:16',
        'duration': 5,
        'resolution': '720p',
        'withAudio': True,
    }
    g_status, g_body = _http_post_json('/api/ai-video/generate', payload)
    _log('GENERATE', {'status': g_status, 'body': g_body[:400]})
    if g_status != 200:
        return 1

    try:
        job_id = json.loads(g_body).get('jobId')
    except Exception:
        _log('ERROR', 'Invalid generate response')
        return 1

    _log('JOB_ID', job_id)
    if not job_id:
        return 1

    deadline = time.time() + TIMEOUT_SECONDS
    while time.time() < deadline:
        s_status, s_body = _http_get(f'/api/ai-video/status/{job_id}')
        if s_status != 200:
            _log('POLL_ERROR', {'status': s_status, 'body': s_body[:300]})
            return 1
        try:
            body = json.loads(s_body)
        except Exception:
            _log('POLL_ERROR', {'status': s_status, 'body': s_body[:300]})
            return 1
        st = body.get('status')
        _log('POLL', {'status': st, 'progress': body.get('progress')})
        if st in ('completed', 'failed'):
            _log('FINAL', {
                'status': st,
                'videoUrl': body.get('videoUrl'),
                'errorCode': body.get('errorCode'),
                'errorMessage': body.get('errorMessage'),
            })
            return 0 if st == 'completed' else 1
        time.sleep(5)

    _log('TIMEOUT', f'No final status after {TIMEOUT_SECONDS}s')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
