import tempfile
import unittest
from pathlib import Path

from engine.gemini_runtime import GeminiRuntime, normalize_quality_mode


class GeminiRuntimeTests(unittest.TestCase):
    def test_quality_aliases_are_global_and_stable(self):
        self.assertEqual(normalize_quality_mode("Fast Preview"), "FAST")
        self.assertEqual(normalize_quality_mode("Balanced"), "BALANCED")
        self.assertEqual(normalize_quality_mode("Cinematic Production"), "MAX_QUALITY")

    def test_routes_roles_only_to_live_discovered_models(self):
        models = [
            {"name": "gemini-flash-lite-latest", "methods": ["generateContent"], "output_token_limit": 10},
            {"name": "gemini-flash-latest", "methods": ["generateContent"], "output_token_limit": 20},
            {"name": "gemini-pro-latest", "methods": ["generateContent"], "output_token_limit": 30},
            {"name": "gemini-3.1-flash-image", "methods": ["generateContent"], "output_token_limit": 40},
        ]
        with tempfile.TemporaryDirectory(dir="D:/stick-man") as temporary:
            runtime = GeminiRuntime(Path(temporary))
            self.assertEqual(runtime.route("fast", "MAX_QUALITY", models), "gemini-flash-lite-latest")
            self.assertEqual(runtime.route("reasoning", "MAX_QUALITY", models), "gemini-pro-latest")
            self.assertEqual(runtime.route("multimodal", "BALANCED", models), "gemini-flash-latest")
            self.assertEqual(runtime.route("image", "MAX_QUALITY", models), "gemini-3.1-flash-image")


if __name__ == "__main__":
    unittest.main()
