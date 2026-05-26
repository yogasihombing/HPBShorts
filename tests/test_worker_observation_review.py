import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class WorkerObservationReviewTests(unittest.TestCase):
    def _write_report(self, directory: str, overall: str, checks: dict[str, str]) -> Path:
        p = Path(directory) / "worker_cutover_report_test.md"
        content = [
            "# Worker Cutover Evidence Report",
            "",
            "## Summary",
            f"- Overall status: {overall}",
            "",
            "## Checklist",
            "| Check | Result | Notes |",
            "|---|---|---|",
        ]
        ordered = [
            "Worker mode ai_video",
            "Legacy mode not active",
            "App health live",
            "App health ready",
            "Smoke AI video",
            "Video serving",
            "Scanner readiness",
            "Docker/process evidence",
        ]
        for k in ordered:
            content.append(f"| {k} | {checks.get(k, 'PASS')} | test |")
        p.write_text("\n".join(content) + "\n", encoding="utf-8")
        return p

    def test_review_needs_evidence_if_no_report(self):
        with tempfile.TemporaryDirectory() as td:
            cmd = ["python3", "scripts/review_worker_cutover_evidence.py", os.path.join(td, "missing.md")]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 3)
            self.assertIn("status=NEEDS_EVIDENCE", r.stdout)

    def test_review_parses_ready_report(self):
        with tempfile.TemporaryDirectory() as td:
            checks = {
                "Worker mode ai_video": "PASS",
                "Legacy mode not active": "PASS",
                "App health live": "PASS",
                "App health ready": "PASS",
                "Smoke AI video": "PASS",
                "Video serving": "PASS",
                "Scanner readiness": "PASS",
                "Docker/process evidence": "PASS",
            }
            p = self._write_report(td, "READY", checks)
            r = subprocess.run(["python3", "scripts/review_worker_cutover_evidence.py", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("status=READY", r.stdout)

    def test_review_needs_review_if_docker_needs_review(self):
        with tempfile.TemporaryDirectory() as td:
            checks = {
                "Docker/process evidence": "NEEDS_REVIEW",
            }
            p = self._write_report(td, "READY", checks)
            r = subprocess.run(["python3", "scripts/review_worker_cutover_evidence.py", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("status=NEEDS_REVIEW", r.stdout)

    def test_review_not_ready_if_health_ready_failed(self):
        with tempfile.TemporaryDirectory() as td:
            checks = {
                "App health ready": "FAIL",
            }
            p = self._write_report(td, "NOT_READY", checks)
            r = subprocess.run(["python3", "scripts/review_worker_cutover_evidence.py", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("status=NOT_READY", r.stdout)

    def test_summary_extend_observation_if_ops_false(self):
        env = os.environ.copy()
        env.update(
            {
                "OBSERVATION_ENV": "local",
                "OBSERVATION_HOURS": "24",
                "LEGACY_LOG_FOUND": "false",
                "ROLLBACK_USED": "false",
                "OPS_CONFIRMED_NO_LEGACY": "false",
            }
        )
        r = subprocess.run(["python3", "scripts/generate_worker_observation_summary.py"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("decision=EXTEND_OBSERVATION", r.stdout)

    def test_summary_keep_legacy_if_legacy_log_found(self):
        env = os.environ.copy()
        env.update(
            {
                "OBSERVATION_ENV": "local",
                "OBSERVATION_HOURS": "24",
                "LEGACY_LOG_FOUND": "true",
                "ROLLBACK_USED": "false",
                "OPS_CONFIRMED_NO_LEGACY": "true",
            }
        )
        r = subprocess.run(["python3", "scripts/generate_worker_observation_summary.py"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("decision=KEEP_LEGACY", r.stdout)

    def test_summary_deprecate_if_ready_and_confirmed(self):
        with tempfile.TemporaryDirectory() as td:
            checks = {
                "Worker mode ai_video": "PASS",
                "Legacy mode not active": "PASS",
                "App health live": "PASS",
                "App health ready": "PASS",
                "Smoke AI video": "PASS",
                "Video serving": "PASS",
                "Scanner readiness": "PASS",
                "Docker/process evidence": "PASS",
            }
            p = self._write_report(td, "READY", checks)
            env = os.environ.copy()
            env.update(
                {
                    "EVIDENCE_REPORT_PATH": str(p),
                    "LEGACY_LOG_FOUND": "false",
                    "ROLLBACK_USED": "false",
                    "OPS_CONFIRMED_NO_LEGACY": "true",
                }
            )
            r = subprocess.run(["python3", "scripts/generate_worker_observation_summary.py"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0)
            self.assertIn("decision=DEPRECATE_LEGACY_WORKER", r.stdout)

    def test_scripts_no_hardcoded_secret_and_no_real_provider_default(self):
        for path in [
            "scripts/review_worker_cutover_evidence.py",
            "scripts/generate_worker_observation_summary.py",
        ]:
            text = Path(path).read_text(encoding="utf-8")
            self.assertNotIn("sk-", text)
            self.assertNotIn("OPENAI_API_KEY=", text)
        text2 = Path("scripts/collect_worker_cutover_evidence.sh").read_text(encoding="utf-8")
        self.assertIn('RUN_REAL_PROVIDER_SMOKE="${RUN_REAL_PROVIDER_SMOKE:-false}"', text2)


if __name__ == "__main__":
    unittest.main()
