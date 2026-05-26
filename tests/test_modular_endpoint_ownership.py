import unittest

import app as legacy_app
from backend.app.main import app as modular_app


CRITICAL_ENDPOINTS = [
    ("GET", "/api/health"),
    ("GET", "/api/health/live"),
    ("GET", "/api/health/ready"),
    ("POST", "/api/ai-video/generate"),
    ("GET", "/api/ai-video/status/{job_id}"),
    ("GET", "/api/ai-video/history"),
    ("GET", "/api/ai-video/usage"),
    ("POST", "/api/ai-video/jobs/{job_id}/retry"),
    ("POST", "/api/ai-video/webhook/google-veo"),
    ("GET", "/api/admin/ai-video/jobs"),
    ("GET", "/api/admin/ai-video/jobs/{job_id}"),
    ("POST", "/api/admin/ai-video/jobs/{job_id}/retry"),
    ("POST", "/api/admin/ai-video/jobs/{job_id}/cancel"),
    ("POST", "/api/admin/ai-video/cleanup"),
]


def _collect_routes(fastapi_app):
    routes = {}
    for route in fastapi_app.routes:
        methods = getattr(route, "methods", None)
        path = getattr(route, "path", None)
        endpoint = getattr(route, "endpoint", None)
        if not methods or not path or endpoint is None:
            continue
        for method in methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            routes[(method, path)] = {
                "module": getattr(endpoint, "__module__", ""),
                "name": getattr(endpoint, "__name__", ""),
            }
    return routes


class ModularEndpointOwnershipTests(unittest.TestCase):
    def test_critical_endpoints_exist_in_modular_app(self):
        modular_routes = _collect_routes(modular_app)
        missing = [item for item in CRITICAL_ENDPOINTS if item not in modular_routes]
        self.assertEqual(missing, [], f"Missing critical modular routes: {missing}")

    def test_critical_endpoints_owned_by_modular_route_modules(self):
        modular_routes = _collect_routes(modular_app)
        bad = []
        for key in CRITICAL_ENDPOINTS:
            info = modular_routes.get(key, {})
            module = info.get("module", "")
            if not module.startswith("backend.app.api.routes"):
                bad.append((key, module, info.get("name")))
        self.assertEqual(bad, [], f"Non-modular endpoint ownership found: {bad}")

    def test_duplicate_routes_detected_as_warning_only(self):
        self.assertIs(legacy_app.app, modular_app)

    def test_no_legacy_mount_active(self):
        has_root_mount = any(
            getattr(route, "path", "") == "/" and route.__class__.__name__ == "Mount"
            for route in modular_app.routes
        )
        self.assertFalse(has_root_mount, "Legacy root mount should be removed")

    def test_videos_mount_active(self):
        has_videos_mount = any(
            getattr(route, "path", "") == "/videos" and route.__class__.__name__ == "Mount"
            for route in modular_app.routes
        )
        self.assertTrue(has_videos_mount, "/videos mount must stay active")


if __name__ == "__main__":
    unittest.main()
