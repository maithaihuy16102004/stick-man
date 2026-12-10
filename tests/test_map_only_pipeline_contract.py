import inspect
import json
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

from engine import production_pipeline
from engine.cinematic_earth_renderer import build_runtime_config
from engine.imagery_providers import provider
from engine.satellite_tile_engine import plan_camera_path

ROOT = Path(__file__).resolve().parents[1]


class MapOnlyPipelineContractTests(unittest.TestCase):
    def test_render_does_not_launch_blender(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertNotIn("scene_3d_factory.py", source)
        self.assertNotIn("_blender(", source)
        self.assertIn("CINEMATIC_EARTH_MAP_ONLY", source)
        self.assertIn("render_cinematic_earth_frames", source)

    def test_render_pipeline_rejects_legacy_renderer_fallback(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertIn('render_pipeline != "CINEMATIC_EARTH_MAP_ONLY"', source)
        self.assertIn("has no legacy fallback", source)

    def test_delivery_dimensions_are_locked(self):
        source = inspect.getsource(production_pipeline.render)
        self.assertIn('"9:16": (1080, 1920)', source)
        self.assertIn('"16:9": (1920, 1080)', source)
        self.assertIn("invalid delivery canvas", source)

    def test_spoken_wav_extends_and_keeps_timeline_contiguous(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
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

    def test_spoken_wav_extension_retimes_editorial_effects(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            (folder / "audio").mkdir()
            for shot_id, seconds in (("SHOT_01", 1.5), ("SHOT_02", .4)):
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
                "editorial": {"effects": [
                    {"kind": "freeze_frame", "start_frame": 75, "duration_frames": 12},
                ]},
            }
            locked = production_pipeline.lock_timeline_to_spoken_wav(folder, timeline)
            self.assertEqual(locked["shots"][1]["start_frame"], 99)
            self.assertEqual(locked["editorial"]["effects"][0]["start_frame"], 114)
            self.assertEqual(timeline["editorial"]["effects"][0]["start_frame"], 75)

    def test_cinematic_tiles_are_clipped_to_preflighted_camera_rectangle(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary) / "episodes" / "EP_TEST"
            assets = folder / "assets"
            cache = Path(temporary) / "cache"
            assets.mkdir(parents=True)
            (cache / "nasa_gibs_blue_marble" / "7").mkdir(parents=True)
            Image.new("RGB", (64, 32), "#124060").save(assets / "earth.jpg")
            (assets / "countries.geojson").write_text(
                json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
            timeline = {
                "width": 720, "height": 1280, "fps": 60, "total_frames": 60,
                "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 60}],
                "scene": {"map_layer": {
                    "globe_asset": "assets/earth.jpg",
                    "boundary_dataset": "assets/countries.geojson",
                    "imagery_runtime": {
                        "cache_root": str(cache), "provider_id": "nasa_gibs_blue_marble",
                        "tile_format": "jpeg", "plans": {"SHOT_01": {
                            "render_zoom": 7,
                            "keyframes": [
                                {"framing": {"lon_min": -20, "lon_max": 50,
                                             "lat_min": 40, "lat_max": 80}},
                                {"framing": {"lon_min": 4, "lon_max": 31,
                                             "lat_min": 55.5, "lat_max": 73.5}},
                            ],
                        }},
                    },
                }},
            }
            runtime = build_runtime_config(folder, timeline)
            self.assertEqual(runtime["tiles"]["rectangle"], {
                "west": -20.0, "east": 50.0, "south": 40.0, "north": 80.0})

    def test_cinematic_camera_defaults_resolve_before_content_hold(self):
        runtime = (Path(__file__).parents[1] / "engine" / "cinematic_earth_web" /
                   "runtime.js").read_text(encoding="utf-8")
        self.assertIn("camera.globe_to_map_start:.03", runtime)
        self.assertIn("camera.globe_to_map_end:.36", runtime)
        self.assertIn("const shotChanged=!hasRenderedFrame||state.shot!==lastShotId", runtime)
        self.assertIn("scene.globe.tilesLoaded", runtime)
        self.assertIn("scene.globe.tileCacheSize=1024", runtime)
        self.assertIn("scene.msaaSamples=", runtime)
        self.assertIn("if(globalTileLayer){globalTileLayer.alpha=1;globalTileLayer.show=true;}", runtime)
        self.assertIn("const minLvl=Math.max(5,Number(bounds?.min_level??(config.tiles.full_world_low_zoom?5:", runtime)
        self.assertIn("performance.now()-startedAt>=maxWaitMs", runtime)
        driver = (Path(__file__).parents[1] / "scripts" / "render_cinematic_earth.mjs").read_text(encoding="utf-8")
        self.assertIn("envInt('VEBAY_EARTH_FRAME_TIMEOUT_MS',90000,5000,600000)", driver)

    def test_high_latitude_portrait_tile_guard_exceeds_mid_latitude_guard(self):
        selected = provider("nasa_gibs_blue_marble")
        high = plan_camera_path(selected, [{
            "lon_min": 4, "lon_max": 31, "lat_min": 42, "lat_max": 85.05112878,
        }], 1080, 1920)["keyframes"][0]
        middle = plan_camera_path(selected, [{
            "lon_min": 4, "lon_max": 31, "lat_min": 20, "lat_max": 63,
        }], 1080, 1920)["keyframes"][0]
        self.assertGreater(
            high["coverage_guard"]["longitude_fraction"],
            middle["coverage_guard"]["longitude_fraction"],
        )
        self.assertLessEqual(high["coverage_framing"]["lat_max"], 85.05112878)
        self.assertEqual(high["coverage_guard"]["output_size"], [1080, 1920])

    def test_low_latitude_landscape_guard_is_not_overexpanded(self):
        selected = provider("nasa_gibs_blue_marble")
        keyframe = plan_camera_path(selected, [{
            "lon_min": 95, "lon_max": 125, "lat_min": -12, "lat_max": 12,
        }], 1920, 1080)["keyframes"][0]
        self.assertGreaterEqual(keyframe["coverage_guard"]["longitude_fraction"], .25)
        self.assertLess(keyframe["coverage_guard"]["longitude_fraction"], .40)


if __name__ == "__main__":
    unittest.main()
