import os
import tempfile
import unittest
from unittest.mock import patch

from backend.app import legacy_app


class SourceVideoDownloadTest(unittest.TestCase):
    def test_finds_source_video_matching_metadata_name(self):
        with tempfile.TemporaryDirectory() as output_dir:
            job_id = "job-123"
            job_dir = os.path.join(output_dir, job_id)
            os.makedirs(job_dir)
            source_path = os.path.join(job_dir, "Original_Title.mp4")
            with open(source_path, "wb") as handle:
                handle.write(b"source-video")
            with open(os.path.join(job_dir, "Original_Title_metadata.json"), "w") as handle:
                handle.write("{}")
            with open(os.path.join(job_dir, "Original_Title_clip_1.mp4"), "wb") as handle:
                handle.write(b"clip")

            with patch.object(legacy_app, "OUTPUT_DIR", output_dir):
                self.assertEqual(legacy_app._find_source_video_path(job_id), source_path)

    def test_rejects_path_traversal_and_missing_source(self):
        with tempfile.TemporaryDirectory() as output_dir:
            with patch.object(legacy_app, "OUTPUT_DIR", output_dir):
                self.assertIsNone(legacy_app._find_source_video_path("../output"))
                self.assertIsNone(legacy_app._find_source_video_path("missing-job"))


if __name__ == "__main__":
    unittest.main()
