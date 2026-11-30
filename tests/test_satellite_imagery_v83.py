import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from engine.imagery_providers import ImageryProvider, resolve_provider
from engine.satellite_imagery import prepare_satellite_imagery, visual_scale
from engine.satellite_tile_engine import (
    TileRef,
    cache_path,
    choose_zoom,
    fit_framing_aspect,
    render_cached_viewport,
    visible_tiles,
)


class SatelliteImageryV83Tests(unittest.TestCase):
    def setUp(self):
        self.provider = ImageryProvider(
            provider_id="fixture", display_name="Fixture", access_mode="test",
            tile_size=256, min_zoom=0, max_zoom=20, tile_format="png",
            tile_url=None, metadata_url="https://example.test/metadata",
            credential_env=None, attribution="Fixture attribution",
            license_status="test_only", caching_policy="fixture",
            commercial_usage="not_applicable", availability="local_fixture",
            allowed_scales=("earth", "continental", "regional", "city", "local"),
        )

    def test_visual_scale_and_lod_are_data_driven(self):
        regional = {"lon_min": -5.0, "lon_max": 2.0, "lat_min": 48.0, "lat_max": 52.0}
        local = {"lon_min": -.75, "lon_max": -.72, "lat_min": 49.34, "lat_max": 49.37}
        self.assertEqual(visual_scale(regional), "regional")
        self.assertEqual(visual_scale(local), "local")
        self.assertGreater(choose_zoom(self.provider, local, 1080)["actual_zoom"],
                           choose_zoom(self.provider, regional, 1080)["actual_zoom"])

    def test_registry_never_silently_uses_nasa_for_local_detail(self):
        with patch.dict(os.environ, {}, clear=True):
            result = resolve_provider(visual_scale="local", requested_provider="auto")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("MAPTILER_API_KEY", " ".join(result["blockers"]))

    def test_nasa_fallback_override_when_explicitly_configured(self):
        with patch.dict(os.environ, {"ALLOW_NASA_FALLBACK": "1"}, clear=True):
            result = resolve_provider(visual_scale="local", requested_provider="auto")
        self.assertEqual(result["status"], "READY")
        self.assertEqual(result["provider"]["provider_id"], "nasa_bmng_legacy")

    def test_cached_viewport_uses_child_tiles_without_gaps(self):
        framing = fit_framing_aspect(
            {"lon_min": -5.0, "lon_max": 5.0, "lat_min": 45.0, "lat_max": 55.0},
            (360, 640),
        )
        zoom = choose_zoom(self.provider, framing, 360)["actual_zoom"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = visible_tiles(framing, zoom, self.provider.tile_size)
            for index, ref in enumerate(refs):
                target = cache_path(root, self.provider, ref)
                target.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (256, 256),
                          (40 + index * 13 % 180, 80 + index * 17 % 150, 100)).save(target)
            image = render_cached_viewport(self.provider, framing, zoom, (360, 640), root)
            self.assertEqual(image.size, (360, 640))

    def test_quality_gate_writes_blocker_for_unlicensed_local_render(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            episode = Path(tmp) / "workspace" / "episodes" / "EP_TEST"
            episode.mkdir(parents=True)
            timeline = {
                "width": 540, "height": 960,
                "scene": {"map_layer": {
                    "renderer": "SATELLITE_TILE_MAP", "render_size": [540, 960],
                    "imagery": {"provider": "auto"},
                    "shots": {"SHOT_01": {
                        "projection": "equirectangular",
                        "framing": {"lon_min": 103.7, "lon_max": 104.0,
                                    "lat_min": 1.15, "lat_max": 1.45},
                    }},
                }},
            }
            with self.assertRaisesRegex(RuntimeError, "Satellite Quality Gate"):
                prepare_satellite_imagery(episode, timeline, final=True)
            report = json.loads((episode / "reports" / "satellite_quality_report.json").read_text())
            self.assertEqual(report["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
