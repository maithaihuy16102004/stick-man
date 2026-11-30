import inspect
import tempfile
import unittest
import wave
from pathlib import Path

from engine import production_pipeline


class MapOnlyPipelineContractTests(unittest.TestCase):
    def test_render_does_not_launch_blender(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertNotIn("scene_3d_factory.py", source)
        self.assertNotIn("_blender(", source)
        self.assertIn("SATELLITE_MAP_ONLY", source)
        self.assertIn("NASA_MAP_ONLY", source)

    def test_render_pipeline_accepts_satellite_and_legacy_nasa_alias(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertIn('{"SATELLITE_MAP_ONLY", "NASA_MAP_ONLY"}', source)

    def test_delivery_dimensions_are_locked(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertIn('"9:16": (1080, 1920)', source)
        self.assertIn('"16:9": (1920, 1080)', source)
        self.assertIn("invalid delivery canvas", source)

    def test_spoken_wav_extends_and_keeps_timeline_contiguous(self):
        with tempfile.TemporaryDirectory(dir="D:/stick-man") as temporary:
            folder = Path(temporary)
            (folder / "audio").mkdir()
            for shot_id, seconds in (("SHOT_01", .5), ("SHOT_02", 1.2)):
                with wave.open(str(folder / "audio" / f"{shot_id}.wav"), "wb") as target:
                    target.setnchannels(1)
                    target.setsampwidth(2)
                    target.setframerate(1000)
                    target.writeframes(b"\0\0" * round(seconds * 1000))
            timeline = {
                "fps": 60, "total_frames": 120,
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 60},
                    {"id": "SHOT_02", "start_frame": 60, "end_frame": 120},
                ],
            }
            locked = production_pipeline.lock_timeline_to_spoken_wav(folder, timeline)
            self.assertEqual(locked["shots"][0]["end_frame"], 60)
            self.assertEqual(locked["shots"][1]["start_frame"], 60)
            self.assertEqual(locked["shots"][1]["end_frame"], 141)
            self.assertEqual(locked["total_frames"], 141)
            self.assertTrue((folder / "audio" / "timeline_lock.json").is_file())


if __name__ == "__main__":
    unittest.main()
