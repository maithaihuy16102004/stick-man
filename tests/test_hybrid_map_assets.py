import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from ai_clip_studio.map_renderer import _fit_framing_aspect
from engine.hybrid_map_assets import ensure_hybrid_map_layer
from engine.overlay_engine import compose


class HybridMapAssetsTests(unittest.TestCase):
    def test_vertical_framing_expands_crop_without_geographic_stretch(self):
        framing = _fit_framing_aspect(
            {"lon_min": 122.0, "lon_max": 132.0, "lat_min": 34.0, "lat_max": 44.0},
            (2160, 3840),
        )
        ratio = ((framing["lon_max"] - framing["lon_min"])
                 / (framing["lat_max"] - framing["lat_min"]))
        self.assertAlmostEqual(ratio, 9 / 16, places=6)

    def test_map_shot_gets_verified_episode_local_nasa_layer(self):
        with tempfile.TemporaryDirectory(dir="D:/stick-man") as temporary:
            folder = Path(temporary)
            scene = ensure_hybrid_map_layer(folder, {}, [{
                "id": "SHOT_01", "scene_type": "map_studio_stage",
                "motion_rule": "reveal, zoom_in, hold",
            }])
            layer = scene["map_layer"]
            self.assertEqual(layer["renderer"], "SATELLITE_TILE_MAP")
            self.assertEqual(layer["imagery"]["provider"], "auto")
            self.assertEqual(layer["render_size"], [1080, 1920])
            self.assertEqual(layer["layout"], "fullscreen_9_16")
            self.assertEqual(layer["shots"]["SHOT_01"]["projection"], "globe")
            self.assertTrue((folder / layer["asset"]).is_file())
            self.assertTrue((folder / layer["archival_master"]).is_file())
            self.assertTrue((folder / layer["boundary_dataset"]).is_file())

    def test_map_layer_is_not_composited_over_blender_scene(self):
        timeline = {
            "width": 100, "height": 100, "fps": 30,
            "scene": {"map_layer": {"renderer": "NASA_RASTER_WAR_MAP"}},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 30,
                "scene_type": "seoul_subway_shelter", "characters": [],
                "overlays": [], "actions": {}, "popup": "",
            }],
        }
        with patch("engine.overlay_engine.composite_war_map", side_effect=AssertionError("map leak")):
            image = compose(Image.new("RGB", (100, 100)), timeline, Path("."), {}, [0.0] * 30, 0, {})
        self.assertEqual(image.size, (100, 100))

    def test_map_shot_without_layer_fails_instead_of_rendering_empty_stage(self):
        timeline = {
            "width": 100, "height": 100, "fps": 30, "scene": {},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 30,
                "scene_type": "map_studio_stage", "characters": [],
                "overlays": [], "actions": {}, "popup": "",
            }],
        }
        with self.assertRaisesRegex(FileNotFoundError, "NASA raster asset"):
            compose(Image.new("RGB", (100, 100)), timeline, Path("."), {}, [0.0] * 30, 0, {})


if __name__ == "__main__":
    unittest.main()
