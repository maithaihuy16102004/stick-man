import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.director_animation_compiler import (
    _choreograph_sfx,
    _compile_camera_events,
    _compile_global_camera_timeline,
    _viewer_text,
    _stagger_photo_after_marker,
    compile_director_plan,
)
from engine.intelligent_director import DirectorPlan, _validate_timeline
from engine import director_animation_compiler as compiler_module

ROOT = Path(__file__).resolve().parents[1]


class DirectorAnimationCompilerTests(unittest.TestCase):
    def test_reference_edit_plan_flags_camera_only_and_uses_phase_cadence(self):
        self.assertTrue(hasattr(compiler_module, "compile_reference_edit_plan"))
        plan = compiler_module.compile_reference_edit_plan(
            {"fps": 60, "shots": [
                {"id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                 "camera_rule": "slow_push"},
                {"id": "SHOT_02", "start_frame": 300, "end_frame": 720},
            ]},
            {"SHOT_01": [], "SHOT_02": [
                {"type": "data_callout", "text": "24°C", "delay": .25, "end": .65},
                {"type": "reference_photo", "path": "evidence.jpg", "delay": .50, "end": .92},
            ]},
            {"shots": {"SHOT_01": {"director_camera_events": [{"action": "push_in"}]}}},
        )
        first, second = plan["shots"]
        self.assertEqual(first["phase"], "hook")
        self.assertEqual(first["allowed_interval_seconds"], [1.2, 2.0])
        self.assertEqual(first["status"], "FAIL")
        self.assertIn("camera_only_progress", first["violations"])
        self.assertEqual(second["phase"], "hook")
        self.assertEqual(second["status"], "PASS")

    def test_reference_edit_plan_preserves_authored_progress_without_inventing_it(self):
        self.assertTrue(hasattr(compiler_module, "compile_reference_edit_plan"))
        overlays = {"SHOT_01": [], "SHOT_02": []}
        plan = compiler_module.compile_reference_edit_plan(
            {"fps": 60, "shots": [
                {"id": "SHOT_01", "start_frame": 0, "end_frame": 180,
                 "progress": {"current": 7, "total": 50, "label": "BANG"}},
                {"id": "SHOT_02", "start_frame": 180, "end_frame": 360},
            ]},
            overlays,
            {"countries": [
                {"name": "A", "reveal_shot": "SHOT_01", "reveal_start": .1},
                {"name": "B", "reveal_shot": "SHOT_02", "reveal_start": .1},
            ]},
        )
        self.assertEqual(plan["shots"][0]["progress"],
                         {"current": 7, "total": 50, "label": "BANG"})
        self.assertIsNone(plan["shots"][1]["progress"])
        self.assertEqual(overlays["SHOT_01"][-1]["type"], "progress_hud")
        self.assertFalse(any(item.get("type") == "progress_hud"
                             for item in overlays["SHOT_02"]))
        self.assertIn("layout", plan["shots"][0])
        self.assertEqual(plan["shots"][0]["layout"][-1],
                         {"type": "progress_hud", "bounds": [.1, .155, .9, .25]})

    @staticmethod
    def _country_plan(*, include_flag: bool) -> DirectorPlan:
        graphics = [{"at": .4, "kind": "border_trace", "target": "Vietnam border",
                     "country": "Vietnam", "style": "line_draw", "duration": 1.0}]
        assets = []
        if include_flag:
            assets.append({"id": "flag_vietnam", "kind": "flag", "query": "Vietnam flag",
                           "spoken_trigger": "Việt Nam", "purpose": "country identity",
                           "required": True})
            graphics.append({"at": .55, "kind": "flag_territory", "target": "Vietnam",
                             "country": "Vietnam", "asset_id": "flag_vietnam",
                             "style": "soft_fill", "duration": 1.2})
        return DirectorPlan.model_validate({
            "schema_version": "vebay.ai-director.v1", "language": "vi",
            "visual_thesis": "A sourced country identity reveal with persistent geography.",
            "research_questions": [{"id": "q_vietnam", "question": "What is the verified boundary?",
                                    "preferred_sources": ["natural_earth"]}],
            "asset_requests": assets,
            "beats": [
                {"id": "beat_01", "start": 0, "end": 2, "narration_anchor": "Việt Nam",
                 "purpose": "hook", "composition": "country_isolation", "camera": [],
                 "graphics": graphics, "audio": []},
                {"id": "beat_02", "start": 2, "end": 4, "narration_anchor": "Bối cảnh",
                 "purpose": "context", "composition": "satellite", "camera": [],
                 "graphics": [{"at": 2.2, "kind": "marker", "target": "Hà Nội",
                               "style": "tracking_label", "duration": 1}], "audio": []},
            ],
            "typography": "documentary_clean", "bgm_intensity": "restrained",
            "review_focus": ["geography", "flags", "continuity"],
        })

    def test_country_focus_requires_sourced_flag_identity(self):
        with self.assertRaisesRegex(ValueError, "missing flag_territory"):
            _validate_timeline(self._country_plan(include_flag=False), 4.0)
        _validate_timeline(self._country_plan(include_flag=True), 4.0)

    def test_global_camera_inherits_previous_end_and_allows_one_globe(self):
        timeline = {"shots": [{"id": "SHOT_01"}, {"id": "SHOT_02"}, {"id": "SHOT_03"}]}
        layer = {"shots": {
            "SHOT_01": {"projection": "globe", "director_camera_events": [{"action": "earth_reveal"}],
                        "framing_start": {"lon_min": -30, "lon_max": 30, "lat_min": -20, "lat_max": 40},
                        "framing_end": {"lon_min": -10, "lon_max": 10, "lat_min": 0, "lat_max": 20}},
            "SHOT_02": {"projection": "globe", "director_camera_events": [{"action": "hold"}],
                        "framing_start": {"lon_min": 40, "lon_max": 80, "lat_min": 0, "lat_max": 40},
                        "framing_end": {"lon_min": 50, "lon_max": 70, "lat_min": 10, "lat_max": 30}},
            "SHOT_03": {"projection": "equirectangular", "director_camera_events": [],
                        "framing_start": {"lon_min": 90, "lon_max": 120, "lat_min": 0, "lat_max": 30},
                        "framing_end": {"lon_min": 95, "lon_max": 115, "lat_min": 5, "lat_max": 25}},
        }}
        record = _compile_global_camera_timeline(layer, timeline)
        self.assertEqual(layer["shots"]["SHOT_02"]["projection"], "equirectangular")
        self.assertEqual(layer["shots"]["SHOT_02"]["framing_start"],
                         layer["shots"]["SHOT_01"]["framing_end"])
        self.assertEqual(layer["shots"]["SHOT_03"]["framing_start"],
                         layer["shots"]["SHOT_02"]["framing_end"])
        self.assertEqual(record["projection_transition"], "matched_radial_wipe")

    def test_viewer_text_never_falls_back_to_internal_target(self):
        self.assertEqual(_viewer_text({"target": "CME Arrival Time", "label": "30–72 GIỜ"}),
                         "30–72 GIỜ")
        self.assertEqual(_viewer_text({"target": "Aurora Evidence"}), "")
        with self.assertRaisesRegex(ValueError, "internal/debug"):
            _viewer_text({"target": "x", "label": "M ERROR LABEL"})
    def test_sfx_choreography_caps_and_separates_foreground_cues(self):
        config = {"audio": {"sfx_offsets": {"SHOT_01": {
            "route_trace": .2, "impact_low": .2, "whoosh_transition": .2,
        }}}}
        timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0,
                                             "end_frame": 240}]}
        cues = {"SHOT_01": ["whoosh_transition", "impact_low", "route_trace"]}
        report = _choreograph_sfx(config, timeline, cues)
        self.assertEqual(len(cues["SHOT_01"]), 2)
        scheduled = report["shots"][0]["scheduled"]
        self.assertGreaterEqual(scheduled[1]["offset_sec"] - scheduled[0]["offset_sec"], .75)
        self.assertIn("whoosh_transition", report["shots"][0]["suppressed"])

    def test_map_shot_drops_legacy_auto_cue_when_directed_cue_exists(self):
        config = {"audio": {"sfx_offsets": {"SHOT_01": {}}}}
        timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0,
                    "end_frame": 240, "scene_type": "map_studio_stage"}]}
        cues = {"SHOT_01": ["AUTO_SHOT_01_reveal_deadbe", "route_trace"]}
        report = _choreograph_sfx(config, timeline, cues)
        self.assertEqual(cues["SHOT_01"], ["route_trace"])
        self.assertEqual(report["shots"][0]["suppressed"],
                         ["AUTO_SHOT_01_reveal_deadbe"])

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
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            episode = Path(temporary)
            (episode / "ai").mkdir()
            (episode / "generated/gemini").mkdir(parents=True)
            (episode / "assets/research").mkdir(parents=True)
            (episode / "assets/geo").mkdir(parents=True)
            (episode / "assets/geo/boundaries.geojson").write_text(json.dumps({
                "type": "FeatureCollection", "features": [{"type": "Feature",
                "properties": {"ADMIN": "Testland", "ISO_A3": "TST"},
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}]
            }), encoding="utf-8")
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
                        "scene": {"map_layer": {"markers": [{"id": "x"}],
                                                "boundary_dataset": "assets/geo/boundaries.geojson"}}}
            with self.assertRaisesRegex(FileNotFoundError, "sourced geometry"):
                compile_director_plan(episode, timeline)
            report = json.loads((episode / "reports/animation_execution.json").read_text(encoding="utf-8"))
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
            photo = config["overlays"]["SHOT_01"][0]
            self.assertAlmostEqual(photo["entrance_sec"], .42, places=2)
            self.assertGreaterEqual(photo["minimum_hold_sec"], 2.0)
            self.assertAlmostEqual(photo["exit_sec"], .42, places=2)
            self.assertLess(photo["reveal"], .1)
            self.assertEqual(config["shot_sfx"]["SHOT_01"], ["whoosh_transition"])
            self.assertEqual(config["audio"]["bgm"], "audio/bgm_documentary_original.wav")
            self.assertTrue((episode / config["audio"]["bgm"]).is_file())
            first_framing = config["scene"]["map_layer"]["shots"]["SHOT_01"]["framing_end"]
            with self.assertRaisesRegex(FileNotFoundError, "sourced geometry"):
                compile_director_plan(episode, timeline)
            repeated = json.loads((episode / "episode_config.json").read_text(encoding="utf-8"))
            self.assertEqual(first_framing,
                             repeated["scene"]["map_layer"]["shots"]["SHOT_01"]["framing_end"])
            route = next(item for item in report["events"] if item["kind"] == "route")
            self.assertEqual(route["status"], "SKIPPED")
            self.assertIn("zoom fallback forbidden", route["reason"])

    def test_explicit_sfx_none_is_respected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            episode = Path(temporary)
            (episode / "ai").mkdir()
            (episode / "assets/geo").mkdir(parents=True)
            (episode / "assets/geo/boundaries.geojson").write_text(json.dumps({
                "type": "FeatureCollection", "features": [{"type": "Feature",
                "properties": {"ADMIN": "Testland", "ISO_A3": "TST"},
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}]
            }), encoding="utf-8")
            director = {"provider": "gemini", "model": "x", "fallback_used": False,
                        "plan": {"asset_requests": [], "beats": [{"id": "beat_01", "start": 0,
                        "end": 2, "purpose": "hook", "camera": [], "graphics": [],
                        "audio": [{"at": 0, "cue": "whoosh", "volume_db": -10, "purpose": "open"}]}]}}
            (episode / "ai/director_plan.json").write_text(json.dumps(director), encoding="utf-8")
            (episode / "ai/research_report.json").write_text(json.dumps({"assets": []}), encoding="utf-8")
            (episode / "episode_config.json").write_text("{}", encoding="utf-8")
            timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 120,
                                                "sfx_policy": "explicit_none"}], "scene": {"map_layer": {
                                                    "boundary_dataset": "assets/geo/boundaries.geojson"}}}
            report = compile_director_plan(episode, timeline)
            audio = next(item for item in report["events"] if item["kind"] == "audio")
            self.assertEqual(audio["status"], "SKIPPED")
            config = json.loads((episode / "episode_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["shot_sfx"]["SHOT_01"], [])


if __name__ == "__main__":
    unittest.main()
