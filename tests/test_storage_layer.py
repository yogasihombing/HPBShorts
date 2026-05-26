import os
import tempfile
import unittest
from unittest.mock import MagicMock

from backend.app.core.config import get_settings
from backend.app.storage.factory import get_ai_video_storage
from backend.app.storage.local import LocalStorageProvider
from backend.app.storage.s3 import S3CompatibleStorageProvider


class StorageLayerTests(unittest.TestCase):
    def test_local_save_video_and_thumbnail(self):
        with tempfile.TemporaryDirectory() as td:
            video = os.path.join(td, 'result.mp4')
            thumb = os.path.join(td, 'thumbnail.jpg')
            with open(video, 'wb') as f:
                f.write(b'123')
            with open(thumb, 'wb') as f:
                f.write(b'456')

            p = LocalStorageProvider(output_dir=td)
            v = p.save_video(video, 'job1')
            t = p.save_thumbnail(thumb, 'job1')
            self.assertEqual(v.get('url'), '/videos/ai_video_job1/result.mp4')
            self.assertEqual(v.get('storage_key'), 'ai_video_job1/result.mp4')
            self.assertEqual(t.get('url'), '/videos/ai_video_job1/thumbnail.jpg')

    def test_local_signed_url_delete_health(self):
        with tempfile.TemporaryDirectory() as td:
            p = LocalStorageProvider(output_dir=td)
            self.assertEqual(p.get_signed_url('ai_video_x/result.mp4'), '/videos/ai_video_x/result.mp4')
            self.assertFalse(p.delete(''))
            health = p.health_check()
            self.assertEqual(health.get('status'), 'ok')

    def test_factory_local(self):
        old = os.environ.get('AI_VIDEO_STORAGE_PROVIDER')
        try:
            os.environ['AI_VIDEO_STORAGE_PROVIDER'] = 'local'
            get_settings.cache_clear()
            s = get_ai_video_storage(get_settings())
            self.assertIsInstance(s, LocalStorageProvider)
        finally:
            if old is None:
                os.environ.pop('AI_VIDEO_STORAGE_PROVIDER', None)
            else:
                os.environ['AI_VIDEO_STORAGE_PROVIDER'] = old
            get_settings.cache_clear()

    def test_factory_unknown_provider(self):
        old = os.environ.get('AI_VIDEO_STORAGE_PROVIDER')
        try:
            os.environ['AI_VIDEO_STORAGE_PROVIDER'] = 'unknown_provider'
            get_settings.cache_clear()
            with self.assertRaises(Exception) as ctx:
                get_ai_video_storage(get_settings())
            self.assertIn('Storage provider tidak dikenal', str(ctx.exception))
        finally:
            if old is None:
                os.environ.pop('AI_VIDEO_STORAGE_PROVIDER', None)
            else:
                os.environ['AI_VIDEO_STORAGE_PROVIDER'] = old
            get_settings.cache_clear()

    def test_s3_mock_upload_and_presign(self):
        mock_client = MagicMock()
        mock_client.generate_presigned_url.return_value = 'https://signed-url.example'

        p = S3CompatibleStorageProvider(
            bucket='b',
            region='r',
            endpoint_url='https://r2.example',
            access_key_id='AKIA_TEST',
            secret_access_key='SECRET_TEST',
            public_base_url='',
            signed_url_expiry=120,
            client=mock_client,
        )

        with tempfile.TemporaryDirectory() as td:
            video = os.path.join(td, 'result.mp4')
            with open(video, 'wb') as f:
                f.write(b'123')
            res = p.save_video(video, 'job2')
            self.assertEqual(res.get('storage_key'), 'ai-video/job2/result.mp4')
            mock_client.upload_file.assert_called()
            p.get_signed_url('ai-video/job2/result.mp4')
            mock_client.generate_presigned_url.assert_called()

    def test_s3_missing_config_no_secret_leak(self):
        with self.assertRaises(RuntimeError) as ctx:
            S3CompatibleStorageProvider(
                bucket='',
                region='r',
                endpoint_url='',
                access_key_id='',
                secret_access_key='TOPSECRET',
                public_base_url='',
                signed_url_expiry=3600,
                client=MagicMock(),
            )
        self.assertIn('S3 storage config belum lengkap', str(ctx.exception))
        self.assertNotIn('TOPSECRET', str(ctx.exception))


if __name__ == '__main__':
    unittest.main()
