import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.editorial_engine import render_edited_sequence, transition_frame


class EditorialEngineTests(unittest.TestCase):
    def test_transition_families_render_exact_size(self):
        left = Image.new("RGB", (320, 180), (220, 30, 30))
        right = Image.new("RGB", (320, 180), (30, 80, 220))
        for kind in ("hard_cut", "match_cut", "whip_pan", "masking", "speed_ramp"):
            image = transition_frame(left, right, kind, .5, {"direction": "right"})
            self.assertEqual(image.size, left.size)

    def test_sequence_keeps_pristine_source_and_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "edited"
            source.mkdir()
            for index in range(8):
                Image.new("RGB", (160, 90), (index * 20, 40, 80)).save(
                    source / f"frame_{index:04d}.png")
            timeline = {"fps": 30, "total_frames": 8, "shots": [
                {"id": "SHOT_01", "start_frame": 0, "end_frame": 4},
                {"id": "SHOT_02", "start_frame": 4, "end_frame": 8,
                 "transition_in": {"kind": "whip_pan", "duration_frames": 3,
                                   "audio_cut": "j_cut"}},
            ], "editorial": {"effects": []}}
            report = render_edited_sequence(source, target, timeline)
            self.assertEqual(report["status"], "PASS")
            self.assertTrue((target / "frame_0007.png").is_file())
            self.assertTrue((target / "editorial_report.json").is_file())
            self.assertTrue((source / "frame_0004.png").is_file())


if __name__ == "__main__":
    unittest.main()
