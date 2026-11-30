import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.director_animation_compiler import (
    _compile_camera_events,
    _stagger_photo_after_marker,
    compile_director_plan,
)


class DirectorAnimationCompilerTests(unittest.TestCase):
    def test_regional_fly_to_does_not_reset_to_globe(self):
        config = {
            "projection": "equirectangular",
            "framing_start": {"lon_min": 10, "lon_max": 30, "lat_min": 20, "lat_max": 40},
            "framing_end": {"lon_min": 12, "lon_max": 28, "lat_min": 22, "lat_max": 38},
        }
        _compile_camera_events(config, [{"action": "fly_to"}], 4.0)
        self.assertEqual(config["projection"], "equirectangular")
        self.assertNotIn("globe_to_map_start", config)

    def test_photo_waits_for_complete_location_ping(self):
        base = {"delay": .20, "end": .72, "reveal": .24}
        result = _stagger_photo_after_marker(base, marker_at=4.0,
                                             shot_start=4.0, shot_duration=4.0)
        self.assertGreaterEqual(result["delay"], .18)
        self.assertLessEqual(result["delay"], .24)
        self.assertGreater(result["end"], result["delay"])

    def test_researched_photo_is_compiled_and_unsourced_route_is_skipped(self):
        with tempfile.TemporaryDirectory(dir="D:/stick-man") as temporary:
            episode = Path(temporary)
            (episode / "ai").mkdir()
            (episode / "generated/gemini").mkdir(parents=True)
            (episode / "assets/research").mkdir(parents=True)
            Image.new("RGB", (640, 400), "navy").save(episode / "assets/research/photo.jpg")
            director = {
                "provider": "gemini", "model": "gemini-test", "fallback_used": False,
                "plan": {"asset_requests": [{"id": "photo", "kind": "historical_photo"}],
                         "beats": [{"id": "beat_01", "start": 0, "end": 5, "purpose": "hook",
                                    "camera": [{"at": 0, "action": "push_in", "target": "x", "duration": 5}],
                                    "graphics": [
                                        {"at": .5, "kind": "photo_popup", "target": "Archive Visual", "style": "fade", "duration": 3},
                                        {"at": .7, "kind": "kinetic_headline", "target": "Header Text", "title": "REAL HEADLINE", "style": "slide", "duration": 2},
                                        {"at": 1, "kind": "route", "target": "Advance", "style": "line_draw", "duration": 3},
                                    ], "audio": [{"at": .2, "cue": "whoosh", "volume_db": -10, "purpose": "open"}]}]},
            }
            research = {"assets": [{"id": "photo", "status": "READY", "path": "assets/research/photo.jpg"}]}
            (episode / "ai/director_plan.json").write_text(json.dumps(director), encoding="utf-8")
            (episode / "ai/research_report.json").write_text(json.dumps(research), encoding="utf-8")
            (episode / "episode_config.json").write_text("{}", encoding="utf-8")
            (episode / "generated/gemini/map_direction_analysis.json").write_text(json.dumps({
                "shots": {"SHOT_01": {"projection": "equirectangular",
                    "framing_start": {"lon_min": 0, "lon_max": 20, "lat_min": 0, "lat_max": 20},
                    "framing_end": {"lon_min": 4, "lon_max": 16, "lat_min": 4, "lat_max": 16}}}
            }), encoding="utf-8")
            timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                                                "sfx_policy": "auto"}],
                        "scene": {"map_layer": {"markers": [{"id": "x"}]}}}
            report = compile_director_plan(episode, timeline)
            config = json.loads((episode / "episode_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["overlays"]["SHOT_01"][0]["type"], "reference_photo")
            self.assertEqual(config["overlays"]["SHOT_01"][0]["presentation"],
                             "split_screen_top")
            self.assertEqual(config["overlays"]["SHOT_01"][0]["motion_model"],
                             "documentary_parallax")
            self.assertEqual(config["overlays"]["SHOT_01"][0]["caption"], "ARCHIVE")
            headline = next(item for item in config["overlays"]["SHOT_01"]
                            if item["type"] == "kinetic_headline")
            self.assertEqual(headline["text"], "REAL HEADLINE")
            self.assertNotIn("_", config["overlays"]["SHOT_01"][0]["caption"])
            self.assertGreater(config["overlays"]["SHOT_01"][0]["end"],
                               config["overlays"]["SHOT_01"][0]["delay"])
            self.assertEqual(config["shot_sfx"]["SHOT_01"], ["whoosh_transition"])
            self.assertEqual(config["audio"]["bgm"], "audio/bgm_documentary_original.wav")
            self.assertTrue((episode / config["audio"]["bgm"]).is_file())
            first_framing = config["scene"]["map_layer"]["shots"]["SHOT_01"]["framing_end"]
            compile_director_plan(episode, timeline)
            repeated = json.loads((episode / "episode_config.json").read_text(encoding="utf-8"))
            self.assertEqual(first_framing,
                             repeated["scene"]["map_layer"]["shots"]["SHOT_01"]["framing_end"])
            route = next(item for item in report["events"] if item["kind"] == "route")
            self.assertEqual(route["status"], "SKIPPED")
            self.assertIn("zoom fallback forbidden", route["reason"])

    def test_explicit_sfx_none_is_respected(self):
        with tempfile.TemporaryDirectory(dir="D:/stick-man") as temporary:
            episode = Path(temporary)
            (episode / "ai").mkdir()
            director = {"provider": "gemini", "model": "x", "fallback_used": False,
                        "plan": {"asset_requests": [], "beats": [{"id": "beat_01", "start": 0,
                        "end": 2, "purpose": "hook", "camera": [], "graphics": [],
                        "audio": [{"at": 0, "cue": "whoosh", "volume_db": -10, "purpose": "open"}]}]}}
            (episode / "ai/director_plan.json").write_text(json.dumps(director), encoding="utf-8")
            (episode / "ai/research_report.json").write_text(json.dumps({"assets": []}), encoding="utf-8")
            (episode / "episode_config.json").write_text("{}", encoding="utf-8")
            timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 120,
                                                "sfx_policy": "explicit_none"}], "scene": {"map_layer": {}}}
            report = compile_director_plan(episode, timeline)
            audio = next(item for item in report["events"] if item["kind"] == "audio")
            self.assertEqual(audio["status"], "SKIPPED")
            config = json.loads((episode / "episode_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["shot_sfx"]["SHOT_01"], [])


if __name__ == "__main__":
    unittest.main()
