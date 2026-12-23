"""Focused regressions for cached Esri imagery and same-site edits."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import numpy as np

from engine.editor_nhieuchuyen.camera_v23_4 import pick_v23_4_transition
from engine.editor_nhieuchuyen.map_tiles_and_osm import (
    _esri_equirectangular, _fetch_tile_bytes, fetch_tile, lonlat_to_px,
    project_lonlat_to_frame, render_globe_3d_frame, render_satellite_map_frame,
)


class EsriCacheAndEditTests(unittest.TestCase):
    def test_hybrid_camera_scale_at_dateline_with_tilt_and_bearing(self):
        center, size = (179.98, 64.), (240, 400)
        pyramid = tuple(np.full((64>>i,128>>i,3), 80, np.uint8) for i in range(4))
        px, py = lonlat_to_px(*center, 7)
        meta = dict(zoom=7, tx0=int(px//256)-2, ty0=int(py//256)-2, sha256="dateline-fixture")
        with patch("engine.editor_nhieuchuyen.map_tiles_and_osm._load_esri_globe_mipmaps",
                   return_value=pyramid):
            for z in (5.65, 5.8, 5.95):
                cfg = dict(trajectory_fn=lambda _, z=z: (*center,z,18.,24.),
                           match_terrain_camera=True)
                surface = dict(cfg)
                render_globe_3d_frame(size, {}, cfg, 0.)
                render_satellite_map_frame(size, Image.new("RGB",(1280,1280)), meta, {}, surface, 0.)
                for point in (center, (-179.99,64.), (179.98,64.04)):
                    a = project_lonlat_to_frame(*point,cfg["_live_camera_state"])
                    b = project_lonlat_to_frame(*point,surface["_live_camera_state"])
                    self.assertLess(np.linalg.norm(np.subtract(a,b)), 1.0, (z,point,a,b))

    def test_orthographic_globe_draws_the_native_detail_patch(self):
        cfg = dict(projection="orthographic", center=[0., 0.], auto_phase_a_push=False,
                   detail_map_ids=["region"])
        pyramid = tuple(np.full((64>>i, 128>>i, 3), 35, np.uint8) for i in range(4))
        with patch("engine.editor_nhieuchuyen.map_tiles_and_osm._load_esri_globe_mipmaps",
                   return_value=pyramid):
            base = render_globe_3d_frame((240,320), {}, cfg, 0.5)
            detailed = render_globe_3d_frame((240,320), {}, cfg, 0.5,
                loaded_mosaics={"region": Image.new("RGB", (512,512), (220,40,30))},
                mosaic_metas={"region": dict(zoom=4, tx0=7, ty0=7, sha256="ortho-fixture")})
        self.assertGreater(detailed.getpixel((120,160))[0], base.getpixel((120,160))[0] + 60)

    def test_globe_reprojection_preserves_tile_orientation_and_polar_extent(self):
        def tile(z, x, y, *, preferred_provider):
            self.assertEqual((z, preferred_provider), (2, "esri_world"))
            return Image.new("RGB", (256, 256), (40*x, 40*y, 200)), preferred_provider

        with patch("engine.editor_nhieuchuyen.map_tiles_and_osm.fetch_tile", side_effect=tile) as fetch:
            earth = _esri_equirectangular(2)
        self.assertEqual(fetch.call_count, 16)
        self.assertEqual(earth.shape, (512, 1024, 3))
        for lat, tile_y in ((80., 0), (45., 1), (-45., 2), (-80., 3)):
            row = round((90-lat)/180*511)
            for x in range(4):
                self.assertTupleEqual(tuple(earth[row, x*256 + 128]), (40*x, 40*tile_y, 200))
        self.assertTrue(np.all(earth[[0,-1]] == 0))
        covered = np.abs(np.linspace(90., -90., 512)) <= 85.05112878
        self.assertTrue(np.all(earth[covered,:,2] == 200))

    def test_incomplete_globe_names_the_missing_native_tile(self):
        with patch("engine.editor_nhieuchuyen.map_tiles_and_osm.fetch_tile",
                   side_effect=OSError("unavailable")):
            with self.assertRaisesRegex(RuntimeError, "World_Imagery globe missing tile z=2, x=0, y=0"):
                _esri_equirectangular(2)

    def test_missing_native_tile_does_not_substitute_a_parent(self):
        with patch("engine.editor_nhieuchuyen.map_tiles_and_osm._fetch_tile_bytes",
                   side_effect=OSError("missing tile")) as fetch:
            with self.assertRaisesRegex(OSError, "missing tile"):
                fetch_tile(15, 10, 20, preferred_provider="esri_world")
            fetch.assert_called_once_with("esri_world", 15, 10, 20)

    def test_corrupt_cached_tile_is_fetched_again(self):
        fresh = io.BytesIO()
        Image.new("RGB", (256, 256), (35, 90, 45)).save(fresh, format="JPEG")

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return fresh.getvalue()

        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp) / "esri_world" / "14" / "1" / "2.jpg"
            cache.parent.mkdir(parents=True)
            cache.write_bytes(b"broken" * 100)
            with patch("engine.editor_nhieuchuyen.map_tiles_and_osm.TILE_CACHE_DIR", Path(temp)), patch(
                "engine.editor_nhieuchuyen.map_tiles_and_osm.urllib.request.urlopen", return_value=Response()
            ) as fetch:
                self.assertEqual(_fetch_tile_bytes("esri_world", 14, 1, 2), fresh.getvalue())
                self.assertEqual(cache.read_bytes(), fresh.getvalue())
                fetch.assert_called_once()

    def test_same_site_small_zoom_uses_clean_cut(self):
        kind, duration, _ = pick_v23_4_transition(
            1, prev_state={"center": [105.8, 21.0], "zoom": 12.0},
            prev_transition="whip_pan_blur", used_transitions=set(),
            cur_lon=105.81, cur_lat=21.0, cur_zoom=12.3,
            cur_tier="urban", country_changed=False,
            camera_mode="corridor_tracking", text_all="cùng một địa điểm",
        )
        self.assertEqual((kind, duration), ("none", 0.0))


if __name__ == "__main__":
    unittest.main()
