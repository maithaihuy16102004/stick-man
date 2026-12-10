import tempfile
import unittest
from pathlib import Path

from engine.gemini_runtime import GeminiRuntime, normalize_quality_mode

ROOT = Path(__file__).resolve().parents[1]


class GeminiRuntimeTests(unittest.TestCase):
    def test_quality_aliases_are_global_and_stable(self):
        self.assertEqual(normalize_quality_mode("Fast Preview"), "FAST")
        self.assertEqual(normalize_quality_mode("Balanced"), "BALANCED")
        self.assertEqual(normalize_quality_mode("Cinematic Production"), "MAX_QUALITY")

    def test_routes_roles_only_to_live_discovered_models(self):
        models = [
            {"name": "meta-llama/llama-3.3-70b-instruct:free", "input_modalities": ["text"], "context_length": 131072},
            {"name": "google/gemma-3-27b-it:free", "input_modalities": ["text", "image"], "context_length": 96000},
            {"name": "qwen/qwen2.5-vl-72b-instruct:free", "input_modalities": ["text", "image"], "context_length": 32768},
        ]
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            runtime = GeminiRuntime(Path(temporary))
            for role in ("fast", "reasoning", "multimodal", "image"):
                self.assertEqual(runtime.route(role, "MAX_QUALITY", models), "openrouter/free")
            self.assertEqual(
                runtime.route_candidates("reasoning", "MAX_QUALITY", models),
                [
                    "openrouter/free",
                    "meta-llama/llama-3.3-70b-instruct:free",
                    "google/gemma-3-27b-it:free",
                    "qwen/qwen2.5-vl-72b-instruct:free",
                ],
            )
            self.assertEqual(
                runtime.route_candidates("multimodal", "BALANCED", models),
                [
                    "openrouter/free",
                    "google/gemma-3-27b-it:free",
                    "qwen/qwen2.5-vl-72b-instruct:free",
                ],
            )
            with self.assertRaisesRegex(RuntimeError, "OPENROUTER_KEY_REQUIRED"):
                runtime.route_candidates("image", "MAX_QUALITY", [models[0]])


if __name__ == "__main__":
    unittest.main()
