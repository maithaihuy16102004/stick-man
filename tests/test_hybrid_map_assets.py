import hashlib
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from ai_clip_studio.map_renderer import _fit_framing_aspect
from engine.cinematic_earth_renderer import build_runtime_config
from engine.geographic_integrity import audit_geographic_integrity
from engine.hybrid_map_assets import ensure_hybrid_map_layer
from engine.overlay_engine import compose

ROOT = Path(__file__).resolve().parents[1]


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
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            scene = ensure_hybrid_map_layer(folder, {}, [{
                "id": "SHOT_01", "scene_type": "map_studio_stage",
                "motion_rule": "reveal, zoom_in, hold",
            }])
            layer = scene["map_layer"]
            self.assertEqual(layer["renderer"], "SATELLITE_TILE_MAP")
            self.assertEqual(scene["render_pipeline"], "CINEMATIC_EARTH_MAP_ONLY")
            self.assertEqual(scene["geographic_renderer"], "CINEMATIC_EARTH_CESIUM_V1")
            self.assertEqual(layer["imagery"]["provider"], "auto")
            self.assertEqual(layer["render_size"], [1080, 1920])
            self.assertEqual(layer["layout"], "fullscreen_9_16")
            self.assertEqual(layer["shots"]["SHOT_01"]["projection"], "globe")
            self.assertTrue((folder / layer["asset"]).is_file())
            self.assertTrue((folder / layer["archival_master"]).is_file())
            self.assertTrue((folder / layer["boundary_dataset"]).is_file())

    def test_map_layer_requires_cinematic_earth_base_frame(self):
        timeline = {
            "width": 100, "height": 100, "fps": 30,
            "scene": {"map_layer": {"renderer": "NASA_RASTER_WAR_MAP"}},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 30,
                "scene_type": "seoul_subway_shelter", "characters": [],
                "overlays": [], "actions": {}, "popup": "",
            }],
        }
        image = compose(Image.new("RGB", (100, 100)), timeline, Path("."), {},
                        [0.0] * 30, 0,
                        {"geographic_base_ready": True,
                         "render_path": "CINEMATIC_EARTH_CESIUM_V1"})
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

    def test_country_flags_and_tiny_equipment_are_episode_local_browser_assets(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            scene = ensure_hybrid_map_layer(folder, {}, [{
                "id": "SHOT_01", "scene_type": "map_studio_stage",
                "motion_rule": "reveal, hold",
            }])
            assets = folder / "assets"
            assets.mkdir(exist_ok=True)
            Image.new("RGBA", (32, 20), (220, 30, 40, 255)).save(assets / "flag.png")
            Image.new("RGBA", (32, 32), (90, 120, 80, 255)).save(assets / "tank.png")
            flag_sha256 = hashlib.sha256((assets / "flag.png").read_bytes()).hexdigest()
            scene["map_layer"]["countries"] = [{
                "name": "Norway", "iso_a3": "NOR",
                "flag_path": "assets/flag.png", "flag_sha256": flag_sha256,
            }]
            scene["map_layer"]["military_assets"] = [{
                "id": "tiny_tank", "kind": "tank", "path": [[10, 60], [11, 60]],
                "sprite_path": "assets/tank.png", "size": 18,
            }]
            timeline = {
                "width": 360, "height": 640, "fps": 60, "total_frames": 60,
                "scene": scene,
                "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 60}],
            }
            audit_geographic_integrity(folder, timeline)
            runtime = build_runtime_config(folder, timeline)
            self.assertEqual(runtime["map"]["countries"][0]["flag_url"],
                             "/episode/assets/flag.png")
            self.assertEqual(runtime["map"]["military_assets"][0]["sprite_url"],
                             "/episode/assets/tank.png")


if __name__ == "__main__":
    unittest.main()
