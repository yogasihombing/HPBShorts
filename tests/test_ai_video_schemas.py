import unittest

from backend.app.schemas.ai_video import (
    AiVideoErrorResponse,
    AiVideoGenerateRequest,
    AiVideoStatusResponse,
    AiVideoUsageResponse,
)


class AiVideoSchemaTests(unittest.TestCase):
    def test_generate_request_valid_payload(self):
        payload = {
            'prompt': 'Ini prompt valid untuk pengujian schema AI Video.',
            'style': 'cinematic',
            'aspectRatio': '9:16',
            'duration': 5,
            'resolution': '720p',
            'withAudio': True,
        }
        req = AiVideoGenerateRequest(**payload)
        self.assertEqual(req.prompt, payload['prompt'])
        self.assertEqual(req.aspectRatio, '9:16')
        self.assertTrue(req.withAudio)

    def test_generate_request_camelcase_fields(self):
        req = AiVideoGenerateRequest(
            prompt='abcdeabcde',
            style='realistic',
            aspectRatio='16:9',
            duration=8,
            resolution='1080p',
            withAudio=False,
        )
        dumped = req.model_dump()
        self.assertIn('aspectRatio', dumped)
        self.assertIn('withAudio', dumped)

    def test_status_response_fields(self):
        status = AiVideoStatusResponse(
            jobId='j1',
            status='completed',
            progress=100,
            videoUrl='/videos/x.mp4',
            thumbnailUrl='/videos/x.jpg',
            errorMessage=None,
            createdAt='2025-01-01T00:00:00+00:00',
            completedAt='2025-01-01T00:01:00+00:00',
        )
        dumped = status.model_dump()
        for k in ['jobId', 'status', 'progress', 'videoUrl', 'thumbnailUrl', 'errorMessage', 'createdAt', 'completedAt']:
            self.assertIn(k, dumped)

    def test_usage_response_fields(self):
        usage = AiVideoUsageResponse(
            dailyLimit=20,
            usedToday=1,
            remainingToday=19,
            creditBalance=10,
            requireCredit=False,
        )
        dumped = usage.model_dump()
        for k in ['dailyLimit', 'usedToday', 'remainingToday', 'creditBalance', 'requireCredit']:
            self.assertIn(k, dumped)

    def test_error_response_fields(self):
        err = AiVideoErrorResponse(errorCode='invalid_prompt', message='bad', details=None, detail='bad')
        dumped = err.model_dump()
        for k in ['errorCode', 'message', 'details', 'detail']:
            self.assertIn(k, dumped)

    def test_schema_permissive_optional_fields(self):
        status = AiVideoStatusResponse(status='queued')
        self.assertEqual(status.status, 'queued')


if __name__ == '__main__':
    unittest.main()
