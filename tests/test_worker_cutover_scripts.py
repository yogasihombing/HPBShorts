import os
import unittest
import subprocess


class WorkerCutoverScriptsTests(unittest.TestCase):
    def test_collect_script_exists_and_bash_n(self):
        path = "scripts/collect_worker_cutover_evidence.sh"
        self.assertTrue(os.path.exists(path))
        result = subprocess.run(["bash", "-n", path], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def test_required_docs_exist(self):
        self.assertTrue(os.path.exists("docs/refactor/phase6x_observation_window_template.md"))
        self.assertTrue(os.path.exists("docs/refactor/phase6x_production_cutover_checklist.md"))
        self.assertTrue(os.path.exists("docs/refactor/phase6x_worker_rollback_runbook.md"))

    def test_collect_script_has_no_hardcoded_secret(self):
        with open("scripts/collect_worker_cutover_evidence.sh", "r", encoding="utf-8") as fh:
            text = fh.read()
        forbidden = [
            "sk-",
            "AKIA",
            "SECRET_ACCESS_KEY=",
            "OPENAI_API_KEY=",
            "DATABASE_URL=postgres://",
            "DATABASE_URL=postgresql://",
        ]
        for token in forbidden:
            self.assertNotIn(token, text)

    def test_collect_script_supports_smoke_user_id(self):
        with open("scripts/collect_worker_cutover_evidence.sh", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("SMOKE_USER_ID", text)

    def test_collect_script_default_not_real_provider(self):
        with open("scripts/collect_worker_cutover_evidence.sh", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn('RUN_REAL_PROVIDER_SMOKE="${RUN_REAL_PROVIDER_SMOKE:-false}"', text)


if __name__ == "__main__":
    unittest.main()
