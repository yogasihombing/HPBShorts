import unittest

from backend.app.services.ai_video_prompt_service import (
    build_enhanced_video_prompt,
    sanitize_prompt,
    validate_prompt,
    validate_video_options,
)


class AiVideoPromptServiceTests(unittest.TestCase):
    def test_sanitize_prompt(self):
        self.assertEqual(sanitize_prompt("abc\n\tdef"), "abc def")

    def test_validate_prompt_bounds(self):
        self.assertFalse(validate_prompt("short").ok)
        self.assertTrue(validate_prompt("ini prompt valid sangat panjang").ok)

    def test_validate_video_options(self):
        class Req:
            style = "cinematic"
            aspectRatio = "9:16"
            duration = 5
            resolution = "720p"
            withAudio = True

        self.assertTrue(validate_video_options(Req()).ok)

    def test_build_enhanced_prompt(self):
        out = build_enhanced_video_prompt("hello", "cinematic", "9:16", True)
        self.assertIn("Style: cinematic", out)


if __name__ == "__main__":
    unittest.main()
