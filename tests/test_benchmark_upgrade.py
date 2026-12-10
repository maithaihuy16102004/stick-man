import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from engine import editorial_engine, editorial_policy, overlay_engine, sfx_engine
from engine.director_animation_compiler import compile_reference_edit_plan
from tools.benchmark_comparator import analyze_av_sync, wcag_contrast_from_rgb_array


ROOT = Path(__file__).resolve().parents[1]


class BenchmarkUpgradeTests(unittest.TestCase):
    def test_presets_and_rubric_validate(self):
        names = editorial_policy.list_presets()
        self.assertEqual(set(names), {"vebay_master", "geoglobe", "mapmath", "varykhampha"})
        for name in names:
            preset = editorial_policy.load_preset(name)
            self.assertFalse(preset["animation"]["allow_linear"])
            self.assertIn(preset["transitions"]["default"], editorial_engine.SUPPORTED_TRANSITIONS)
        rubric = json.loads((ROOT / "benchmark_rubric.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(p["max_points"] for p in rubric["pillars"].values()), 100)

    def test_sfx_library_synthesizes_and_plans_events(self):
        manifest = sfx_engine.ensure_sfx_library(ROOT)
        self.assertGreaterEqual(sfx_engine.SFX_SYNTH_VERSION, 2)
        self.assertGreaterEqual(int(manifest.get("version", 0)), 2)
        ids = {item["id"] for item in manifest["items"]}
        self.assertTrue({"whoosh", "pop", "tick", "bass_drop", "riser", "hit"} <= ids)
        for item in manifest["items"]:
            wav = ROOT / "assets" / "sfx" / item["file"]
            self.assertTrue(wav.is_file())
            self.assertGreater(wav.stat().st_size, 1000)
        planned = sfx_engine.plan_event_sfx(
            {
                "shots": [{
                    "id": "SHOT_01",
                    "start_seconds": 0.0,
                    "end_seconds": 4.5,
                    "events": [{"type": "data_reveal", "at_seconds": 1.2, "source": "data"}],
                }]
            },
            {"sfx": {"pre_climax_riser": True, "event_map": {"hook_open": "whoosh", "data_reveal": "pop"}}},
        )
        self.assertTrue(any(item.get("event_type") == "pre_climax_riser" and item.get("cue") == "riser" for item in planned))

    def test_new_transitions_and_easings_work(self):
        a = Image.new("RGB", (360, 640), (15, 35, 65))
        b = Image.new("RGB", (360, 640), (85, 25, 30))
        for kind in ("whip_pan", "impact_zoom", "cross_dissolve", "mask_wipe", "speed_ramp"):
            out = editorial_engine.transition_frame(a, b, kind, 0.5)
            self.assertEqual(out.size, (360, 640))
        self.assertGreater(overlay_engine.motion_ease(0.7, "easeOutBack"), 1.0)
        self.assertAlmostEqual(overlay_engine.motion_ease(1.0, "spring"), 1.0, places=5)
        self.assertAlmostEqual(overlay_engine.motion_ease(0.5, "easeInOutCubic"), 0.5, places=5)

    def test_keyword_badge_and_map_depth_grade_respect_safe_zone(self):
        rng = np.random.default_rng(7)
        arr = rng.integers(20, 120, size=(1920, 1080, 4), dtype=np.uint8)
        arr[..., 3] = 255
        canvas = Image.fromarray(arr)
        graded = overlay_engine.apply_map_depth_grade(
            canvas.copy(),
            {
                "relief_contrast": 1.15,
                "shadow_vignette": 0.30,
                "edge_dof_blur": 2.6,
                "specular_sweep": True,
                "atmospheric_particles": True,
            },
            progress=0.4,
            frame_idx=30,
            fps=60,
        )
        self.assertEqual(graded.size, (1080, 1920))
        self.assertFalse(np.array_equal(np.asarray(graded), arr))
        badge_layer = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.keyword_badge(
            badge_layer, {"text": "KHÔNG PHẢI ĐƯỜNG BAY", "x": 0.10, "y": 0.45}, 1.0, 1.0
        )
        bounds = badge_layer.getchannel("A").getbbox()
        self.assertIsNotNone(bounds)
        self.assertGreaterEqual(bounds[0], 108)
        self.assertGreaterEqual(bounds[1], 288)
        self.assertLessEqual(bounds[2], 972)
        self.assertLessEqual(bounds[3], 1536)

    def test_av_sync_and_wcag_contrast_helpers(self):
        sr = 48000
        audio = np.random.default_rng(1).standard_normal(sr * 3).astype(np.float32) * 0.002
        # Inject sharp transient at t=1.25s.
        idx = int(1.25 * sr)
        audio[idx:idx + 2400] += np.sin(2 * np.pi * 1800 * np.arange(2400) / sr).astype(np.float32) * 0.35
        sync = analyze_av_sync(audio, [1.25], sample_rate=sr)
        self.assertEqual(sync["matched_count"], 1)
        patch = np.zeros((40, 120, 3), dtype=np.uint8)
        patch[10:25, 20:90] = (255, 240, 200)
        self.assertGreater(wcag_contrast_from_rgb_array(patch), 10.0)


if __name__ == "__main__":
    unittest.main()
