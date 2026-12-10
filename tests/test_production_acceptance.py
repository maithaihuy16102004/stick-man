from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.production_acceptance import evaluate_episode


class ProductionAcceptanceTest(unittest.TestCase):
    def make_episode(self, mode: str) -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        (folder / "script.json").write_text("{}", encoding="utf-8")
        (folder / "final_output.mp4").write_bytes(b"video")
        manifest = {
            "episode_id": "EP_TEST", "mode": mode, "output": "final_output.mp4",
            "delivery_profile": {"name": "TEST", "min_duration_seconds": 9, "max_duration_seconds": 11,
                                 "width": 1080, "height": 1920, "fps": 30},
            "assets": [{"role": "script", "path": "script.json",
                        "sha256": hashlib.sha256(b"{}").hexdigest(), "source": "episode package", "license": "original"}],
        }
        (folder / "production_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return folder

    @patch("engine.production_acceptance._probe")
    def test_smoke_test_uses_its_profile(self, probe) -> None:
        probe.return_value = {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "r_frame_rate": "30/1"}], "format": {"duration": "10"}}
        self.assertEqual(evaluate_episode(self.make_episode("SMOKE_TEST"))["status"], "PASS")

    @patch("engine.production_acceptance._probe")
    def test_regression_requires_real_cases(self, probe) -> None:
        probe.return_value = {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "r_frame_rate": "30/1"}], "format": {"duration": "10"}}
        self.assertEqual(evaluate_episode(self.make_episode("REGRESSION"))["status"], "FAIL")

    @patch("engine.production_acceptance._probe")
    def test_mp4_and_manifest_alone_cannot_release(self, probe) -> None:
        probe.return_value = {"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "r_frame_rate": "30/1"}, {"codec_type": "audio"}], "format": {"duration": "10"}}
        result = evaluate_episode(self.make_episode("PRODUCTION_RELEASE"))
        self.assertEqual(result["status"], "FAIL")
        self.assertFalse(result["checks"]["blender_execution"])
        self.assertFalse(result["checks"]["motion_canvas_execution"])
        self.assertFalse(result["checks"]["character_identity"])
        self.assertFalse(result["checks"]["reports"])
        self.assertEqual(result["acceptance_stage"], "TECHNICAL_PASS")


if __name__ == "__main__":
    unittest.main()
