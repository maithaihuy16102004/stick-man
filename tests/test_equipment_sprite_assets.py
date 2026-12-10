import hashlib
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.equipment_sprite_assets import validate_sprite_asset
from engine.map_geometry import equipment_motion_state
from ai_clip_studio.map_renderer import render_map, MapSpecError


class EquipmentSpriteAssetTests(unittest.TestCase):
    def test_motion_keyframes_support_acceleration_hold_and_restart(self):
        asset = {"motion_keyframes": [
            {"at": 0, "progress": 0}, {"at": .35, "progress": .45},
            {"at": .55, "progress": .45}, {"at": 1, "progress": 1},
        ]}
        moving = equipment_motion_state(asset, .18)
        holding = equipment_motion_state(asset, .45)
        restarted = equipment_motion_state(asset, .8)
        self.assertGreater(moving["speed"], 0)
        self.assertTrue(holding["stopped"])
        self.assertAlmostEqual(holding["progress"], .45)
        self.assertGreater(restarted["progress"], .45)
    def test_validates_episode_local_transparent_sprite(self):
        with tempfile.TemporaryDirectory() as temporary:
            episode = Path(temporary)
            target = episode / "assets/equipment/tank.png"
            target.parent.mkdir(parents=True)
            Image.new("RGBA", (24, 24), (30, 70, 40, 255)).save(target)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            result = validate_sprite_asset({"kind": "tank", "sprite_path": "assets/equipment/tank.png",
                                            "sprite_sha256": digest}, episode)
            self.assertTrue(result["sprite_sha256_verified"])
            self.assertTrue(Path(result["sprite_path"]).is_absolute())

    def test_rejects_unsupported_3d_kind(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "limited|must be"):
                validate_sprite_asset({"kind": "soldier"}, Path(temporary))

    def test_rejects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            episode = Path(temporary)
            target = episode / "ship.png"
            Image.new("RGBA", (8, 8), (1, 2, 3, 255)).save(target)
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                validate_sprite_asset({"kind": "ship", "sprite_path": "ship.png",
                                       "sprite_sha256": "0" * 64}, episode)

    def test_map_composites_3d_sprite_and_rejects_people(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raster = root / "map.png"
            sprite = root / "tank.png"
            Image.new("RGB", (180, 90), (20, 55, 80)).save(raster)
            Image.new("RGBA", (64, 48), (38, 90, 48, 255)).save(sprite)
            spec = {"mode": "nasa_raster", "raster_path": str(raster),
                    "provenance": {"source_url": "fixture", "sha256": "fixture",
                                   "credit_line": "fixture"},
                    "size": [180, 320],
                    "framing": {"lon_min": 0, "lon_max": 20, "lat_min": 0, "lat_max": 20},
                    "military_assets": [{"id": "tank", "kind": "tank", "lod": "3d_sprite",
                                         "sprite_path": str(sprite), "sprite_sha256_verified": True,
                                         "path": [[2, 2], [12, 12]], "progress_t": .5}]}
            _, report = render_map(spec)
            self.assertEqual(report["military_assets"][0]["render_mode"],
                             "blender_transparent_sprite")
            self.assertTrue(report["military_assets"][0]["sprite_sha256_verified"])
            spec["military_assets"][0]["kind"] = "soldier"
            with self.assertRaisesRegex(MapSpecError, "limited"):
                render_map(spec)

    def test_regional_raster_bounds_preserve_geographic_projection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raster = root / "regional.png"
            Image.new("RGB", (300, 400), (30, 60, 80)).save(raster)
            spec = {"mode": "nasa_raster", "raster_path": str(raster),
                    "raster_bounds": {"lon_min": 120, "lon_max": 135,
                                      "lat_min": 28, "lat_max": 48},
                    "provenance": {"source_url": "fixture", "sha256": "fixture",
                                   "credit_line": "fixture"},
                    "size": [180, 320],
                    "framing": {"lon_min": 124, "lon_max": 131,
                                "lat_min": 33, "lat_max": 43}}
            image, report = render_map(spec)
            self.assertEqual(image.size, (180, 320))
            self.assertEqual(report["projection"], "equirectangular")
            spec["framing"]["lon_min"] = 110
            with self.assertRaisesRegex(MapSpecError, "escapes regional raster bounds"):
                render_map(spec)


if __name__ == "__main__":
    unittest.main()
