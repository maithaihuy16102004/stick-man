import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from engine.imagery_providers import ImageryProvider, resolve_provider
from engine.satellite_imagery import (
    _hd_source_planning_size,
    finalize_satellite_encode_quality,
    finalize_satellite_frame_quality,
    prepare_satellite_imagery,
    visual_scale,
)
from engine.satellite_tile_engine import (
    TileRef,
    cache_path,
    choose_zoom,
    fit_framing_aspect,
    render_cached_viewport,
    visible_tiles,
    plan_camera_path,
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

    def test_preview_still_plans_satellite_source_at_master_hd(self):
        self.assertEqual(_hd_source_planning_size((540, 960)), (1080, 1920))
        self.assertEqual(_hd_source_planning_size((1080, 1920)), (1080, 1920))
        self.assertEqual(_hd_source_planning_size((1920, 1080)), (1920, 1080))

    def test_registry_is_nasa_only_and_requires_no_vendor_key(self):
        with patch.dict(os.environ, {}, clear=True):
            result = resolve_provider(visual_scale="local", requested_provider="auto")
        self.assertEqual(result["status"], "READY")
        self.assertEqual(result["provider"]["provider_id"], "nasa_gibs_blue_marble")
        self.assertIsNone(result["provider"]["credential_env"])

    def test_non_nasa_provider_is_not_registered(self):
        with self.assertRaisesRegex(ValueError, "unknown imagery provider"):
            resolve_provider(visual_scale="regional", requested_provider="non_nasa_provider")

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

    def test_camera_path_uses_one_temporally_stable_lod(self):
        framings = [
            {"lon_min": 103.5, "lon_max": 104.2, "lat_min": .9, "lat_max": 1.7},
            {"lon_min": 103.7, "lon_max": 104.0, "lat_min": 1.15, "lat_max": 1.45},
        ]
        plan = plan_camera_path(self.provider, framings, 540)
        self.assertEqual({item["render_zoom"] for item in plan["keyframes"]},
                         {plan["render_zoom"]})

    def test_quality_gate_writes_blocker_for_nasa_overzoom(self):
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
            self.assertTrue(report["shots"][0]["overzoom"])

    def test_frame_and_encode_quality_are_measured_from_real_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp)
            frames = episode / "renders" / "composed_frames"
            frames.mkdir(parents=True)
            (episode / "reports").mkdir()
            report = {"schema": "vebay.satellite-quality.v1", "status": "READY",
                      "shots": [{"shot_id": "SHOT_01"}]}
            (episode / "reports" / "satellite_quality_report.json").write_text(
                json.dumps(report), encoding="utf-8")
            for index, color in enumerate(((20, 40, 80), (30, 55, 90), (40, 70, 100))):
                Image.new("RGB", (64, 96), color).save(frames / f"frame_{index:04d}.png")
            timeline = {"shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 3}]}
            measured = finalize_satellite_frame_quality(episode, timeline, frames)
            self.assertEqual(measured["frame_quality_status"], "MEASURED_LOSSLESS_SOURCE_FRAMES")
            self.assertEqual(measured["shots"][0]["representative_frames"], [0, 1, 2])
            probe = {"streams": [{"codec_type": "video", "codec_name": "h264",
                                   "profile": "High", "pix_fmt": "yuv420p",
                                   "r_frame_rate": "60/1", "bit_rate": "16000000",
                                   "color_primaries": "bt709", "color_transfer": "bt709",
                                   "color_space": "bt709"}], "format": {}}
            encoded = finalize_satellite_encode_quality(episode, probe, preview=False)
            self.assertEqual(encoded["status"], "PASS")
            self.assertTrue(encoded["encode"]["minimum_master_bitrate_pass"])


if __name__ == "__main__":
    unittest.main()
