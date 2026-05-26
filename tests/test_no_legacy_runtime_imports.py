import inspect
import unittest
from pathlib import Path

import backend.app.main as main_mod
import backend.app.api.routes.ai_video as route_ai
import backend.app.api.routes.admin_ai_video as route_admin
import backend.app.api.routes.health as route_health
import backend.app.db.ai_video_repo as repo_mod
import backend.app.db.session as session_mod
import backend.app.services.ai_video_service as svc_mod
import backend.app.services.ai_video_job_runner as runner_mod
import backend.app.services.credit_service as credit_mod
import backend.app.services.legacy_ai_video_adapter as legacy_adapter_mod
import backend.app.services.legacy.ai_video_compat as legacy_compat_mod
import worker_runner as worker_runner_mod

LEGACY_TOKEN = ".".join(["backend", "app", "legacy_app"])


class NoLegacyRuntimeImportsTests(unittest.TestCase):
    def test_main_module_no_legacy_import(self):
        self.assertNotIn("legacy_app", inspect.getsource(main_mod))

    def test_services_no_legacy_import(self):
        for mod in (svc_mod, runner_mod, credit_mod, legacy_adapter_mod, legacy_compat_mod):
            self.assertNotIn(LEGACY_TOKEN, inspect.getsource(mod))

    def test_api_no_legacy_import(self):
        for mod in (route_ai, route_admin, route_health):
            self.assertNotIn(LEGACY_TOKEN, inspect.getsource(mod))

    def test_db_no_legacy_import(self):
        for mod in (repo_mod, session_mod):
            self.assertNotIn(LEGACY_TOKEN, inspect.getsource(mod))

    def test_worker_runner_no_legacy_import(self):
        self.assertNotIn("legacy_app", inspect.getsource(worker_runner_mod))
        self.assertNotIn("import app", inspect.getsource(worker_runner_mod))

    def test_app_exports_only_app(self):
        app_file = Path(__file__).resolve().parents[1] / "app.py"
        text = app_file.read_text(encoding="utf-8")
        self.assertIn("__all__", text)
        self.assertIn("\"app\"", text)


if __name__ == "__main__":
    unittest.main()
