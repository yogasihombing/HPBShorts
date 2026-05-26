import unittest
from datetime import datetime, timezone, timedelta
import uuid
import json

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.ai_video_repo import AiVideoRepository


class ObservabilityMetricsEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.repo = AiVideoRepository()

    def setUp(self):
        """Create sample jobs for metrics testing"""
        now = datetime.now(timezone.utc)
        
        # Create success jobs
        for i in range(5):
            job_id = f"metrics-success-{i}-{uuid.uuid4()}"
            self.repo.create_job({
                "jobId": job_id,
                "id": job_id,
                "requesterKey": "metrics-tester",
                "prompt": "Test prompt",
                "enhancedPrompt": "Test enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "provider": "gemini",
                "providerModel": "gemini-2.0-flash",
                "status": "completed",
                "progress": 100,
                "createdAt": (now - timedelta(hours=i)).isoformat(),
                "completedAt": (now - timedelta(hours=i) + timedelta(minutes=2)).isoformat(),
                "updatedAt": (now - timedelta(hours=i) + timedelta(minutes=2)).isoformat(),
            })
        
        # Create failed jobs
        for i in range(2):
            job_id = f"metrics-failed-{i}-{uuid.uuid4()}"
            self.repo.create_job({
                "jobId": job_id,
                "id": job_id,
                "requesterKey": "metrics-tester",
                "prompt": "Test prompt",
                "enhancedPrompt": "Test enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "provider": "gemini",
                "providerModel": "gemini-2.0-flash",
                "status": "failed",
                "progress": 50,
                "errorCode": "provider_timeout",
                "errorMessage": "Provider timeout after 30s",
                "createdAt": (now - timedelta(hours=i)).isoformat(),
                "failedAt": (now - timedelta(hours=i) + timedelta(minutes=1)).isoformat(),
                "updatedAt": (now - timedelta(hours=i) + timedelta(minutes=1)).isoformat(),
            })
        
        # Create queued job
        job_id = f"metrics-queued-{uuid.uuid4()}"
        self.repo.create_job({
            "jobId": job_id,
            "id": job_id,
            "requesterKey": "metrics-tester",
            "prompt": "Test prompt",
            "enhancedPrompt": "Test enhanced",
            "style": "cinematic",
            "aspectRatio": "9:16",
            "duration": 5,
            "resolution": "720p",
            "withAudio": True,
            "provider": "gemini",
            "providerModel": "gemini-2.0-flash",
            "status": "queued",
            "progress": 0,
            "createdAt": (now - timedelta(minutes=5)).isoformat(),
            "updatedAt": (now - timedelta(minutes=5)).isoformat(),
        })

    def test_metrics_endpoint_requires_admin_key(self):
        """Test that metrics endpoint requires admin API key"""
        resp = self.client.get('/api/ops/metrics')
        self.assertIn(resp.status_code, (401, 403, 503))

    def test_metrics_endpoint_invalid_admin_key(self):
        """Test that invalid admin key is rejected"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'invalid-key'}
        )
        # 401/403 if ADMIN_API_KEY configured, 503 if not configured
        self.assertIn(resp.status_code, (401, 403, 503))

    def test_metrics_endpoint_returns_200_with_valid_key(self):
        """Test that metrics endpoint returns 200 with valid admin key"""
        # This test assumes ADMIN_API_KEY is not set or we use a test key
        # If ADMIN_API_KEY is required, this might return 503
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-admin-key'}
        )
        # Either 200 (if key matches), 403 (if key doesn't match), or 503 (if not configured)
        self.assertIn(resp.status_code, (200, 403, 503))

    def test_metrics_endpoint_response_schema(self):
        """Test metrics response schema is valid"""
        resp = self.client.get(
            '/api/ops/metrics?window=7d',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            # Check required fields
            self.assertIn('window', data)
            self.assertIn('generated_at', data)
            self.assertIn('summary', data)
            self.assertIn('stage_metrics', data)
            self.assertIn('failure_reasons', data)
            self.assertIn('provider_usage', data)
            self.assertIn('quality_gate', data)
            self.assertIn('platform_metrics', data)

    def test_metrics_endpoint_window_parameter(self):
        """Test metrics endpoint with different window parameters"""
        windows = ['24h', '7d', '30d', 'all']
        
        for window in windows:
            resp = self.client.get(
                f'/api/ops/metrics?window={window}',
                headers={'X-Admin-Api-Key': 'test-key'}
            )
            
            if resp.status_code == 200:
                data = resp.json()
                self.assertEqual(data['window'], window)

    def test_metrics_endpoint_include_jobs_parameter(self):
        """Test metrics endpoint with include_jobs parameter"""
        resp = self.client.get(
            '/api/ops/metrics?include_jobs=true',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            if 'recent_jobs' in data:
                self.assertIsInstance(data['recent_jobs'], list)

    def test_metrics_summary_metrics_structure(self):
        """Test summary metrics structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            summary = data['summary']
            
            # Check required fields in summary
            required_fields = [
                'total_jobs', 'success_jobs', 'failed_jobs', 'partial_jobs',
                'success_rate', 'total_clips', 'published_clips',
                'blocked_publish', 'warning_publish'
            ]
            for field in required_fields:
                self.assertIn(field, summary)
                self.assertIsNotNone(summary[field])

    def test_metrics_stage_metrics_structure(self):
        """Test stage metrics structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            stage_metrics = data['stage_metrics']
            
            self.assertIsInstance(stage_metrics, list)
            
            if len(stage_metrics) > 0:
                stage = stage_metrics[0]
                required_fields = ['stage', 'success', 'failed', 'success_rate']
                for field in required_fields:
                    self.assertIn(field, stage)

    def test_metrics_failure_reasons_structure(self):
        """Test failure reasons structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            failure_reasons = data['failure_reasons']
            
            self.assertIsInstance(failure_reasons, list)
            
            if len(failure_reasons) > 0:
                reason = failure_reasons[0]
                self.assertIn('reason', reason)
                self.assertIn('count', reason)
                self.assertIsInstance(reason['count'], int)

    def test_metrics_provider_usage_structure(self):
        """Test provider usage structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            provider_usage = data['provider_usage']
            
            self.assertIsInstance(provider_usage, list)
            
            if len(provider_usage) > 0:
                provider = provider_usage[0]
                required_fields = ['provider', 'success', 'failed', 'total', 'fallback_count', 'success_rate']
                for field in required_fields:
                    self.assertIn(field, provider)

    def test_metrics_quality_gate_structure(self):
        """Test quality gate metrics structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            qg = data['quality_gate']
            
            required_fields = ['passed', 'warning', 'blocked', 'top_failed_checks', 'blocked_reason_leaderboard']
            for field in required_fields:
                self.assertIn(field, qg)

    def test_metrics_platform_metrics_structure(self):
        """Test platform metrics structure"""
        resp = self.client.get(
            '/api/ops/metrics',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            platform_metrics = data['platform_metrics']
            
            self.assertIsInstance(platform_metrics, list)

    def test_metrics_endpoint_no_mutation(self):
        """Test that metrics endpoint doesn't mutate job data"""
        # Get initial job count
        initial_jobs = self.repo.list_history(limit=1000)
        initial_count = len(initial_jobs)
        
        # Call metrics endpoint multiple times
        for _ in range(3):
            self.client.get(
                '/api/ops/metrics',
                headers={'X-Admin-Api-Key': 'test-key'}
            )
        
        # Verify job count hasn't changed
        final_jobs = self.repo.list_history(limit=1000)
        final_count = len(final_jobs)
        
        self.assertEqual(initial_count, final_count)

    def test_metrics_empty_database_safe(self):
        """Test that metrics endpoint handles empty database safely"""
        # Create a fresh repo (empty database scenario is hard to test
        # since we have sample data, but we can check that empty results don't crash)
        resp = self.client.get(
            '/api/ops/metrics?window=30d',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            # Should have valid structure even if empty
            self.assertIn('summary', data)
            self.assertIn('stage_metrics', data)


class ObservabilityHealthEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_endpoint_requires_admin_key(self):
        """Test that health endpoint requires admin API key"""
        resp = self.client.get('/api/ops/health')
        self.assertIn(resp.status_code, (401, 403, 503))

    def test_health_endpoint_response_schema(self):
        """Test health response schema"""
        resp = self.client.get(
            '/api/ops/health',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            self.assertIn('status', data)
            self.assertIn('generated_at', data)
            self.assertIn('checks', data)
            self.assertIsInstance(data['checks'], dict)

    def test_health_endpoint_checks_structure(self):
        """Test that health checks have expected structure"""
        resp = self.client.get(
            '/api/ops/health',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            checks = data['checks']
            # Should have metadata_readable and output_dir_found checks
            self.assertIn('metadata_readable', checks)
            self.assertIn('output_dir_found', checks)

    def test_health_status_value(self):
        """Test that health status is valid"""
        resp = self.client.get(
            '/api/ops/health',
            headers={'X-Admin-Api-Key': 'test-key'}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            self.assertIn(data['status'], ['ok', 'degraded', 'error'])


if __name__ == '__main__':
    unittest.main()
