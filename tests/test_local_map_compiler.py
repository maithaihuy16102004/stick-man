import json
import tempfile
import unittest
from pathlib import Path

from engine.local_map_compiler import MapCompileError, compile_script_file, compile_script_text
from engine.universal_script_parser import parse_script


ROOT = Path(__file__).resolve().parents[1]


class LocalMapCompilerTests(unittest.TestCase):
    def test_supplied_korea_script_is_fixture_not_engine_logic(self):
        plan = compile_script_file(ROOT / "tests/fixtures/local_map_korea_example.md")
        self.assertEqual(plan["job_id"], "EP_KOREA_WAR_001")
        self.assertEqual(plan["map_animation_fps"], 60)
        self.assertEqual(plan["requested_fps"], 30)
        self.assertEqual(plan["output_fps"], 60)
        self.assertIn("60fps", plan["fps_override_reason"])
        self.assertEqual(len(plan["shots"]), 8)
        self.assertEqual(plan["shots"][3]["route"], "map")
        self.assertEqual(plan["shots"][4]["route"], "map")
        self.assertTrue(all(not shot["characters"] for shot in plan["shots"]))
        self.assertEqual(plan["renderer_ownership"]["characters"], "DISABLED")
        self.assertTrue(plan["serious_subject"])
        self.assertEqual(plan["meme_policy"], "blocked_for_serious_subject")
        self.assertTrue(all(shot["sound"]["policy"] == "explicit_silence"
                            for shot in plan["shots"]))
        self.assertFalse(plan["renderable"])
        self.assertTrue(any(item["primitive"] == "reveal_boundary"
                            for item in plan["missing_dependencies"]))

        sourced = compile_script_file(
            ROOT / "tests/fixtures/local_map_korea_example.md",
            map_data_path=ROOT / "tests/fixtures/local_map_korea_example.map_data.json",
            strict_geometry=True,
        )
        self.assertTrue(sourced["renderable"])

    def test_fact_sensitive_animation_requires_coordinates(self):
        script = """EPISODE_ID: EP_TEST\nFORMAT: 9:16\nFPS: 60\n\n## SHOT 01 — 00:00–00:02\nVOICE: Test.\nHÌNH ẢNH: Hypothetical aircraft.\nMOTION RULE: aircraft_fly, bomb_drop\nSCENE TYPE: map_studio_stage\n"""
        with self.assertRaises(MapCompileError):
            compile_script_text(script, strict_geometry=True)
        data = {"events": {"SHOT_01": {
            "aircraft_fly": {"fact_status": "hypothetical", "path": [[0, 0], [1, 1]]},
            "bomb_drop": {"fact_status": "hypothetical", "target": [1, 1]},
        }}}
        plan = compile_script_text(script, map_data=data, strict_geometry=True)
        self.assertTrue(plan["renderable"])

    def test_unknown_map_motion_fails_closed(self):
        script = """EPISODE_ID: EP_TEST\nFORMAT: 9:16\nFPS: 30\n\n## SHOT 01 — 00:00–00:02\nVOICE: Test.\nHÌNH ẢNH: Map.\nMOTION RULE: magical_war_simulator\nSCENE TYPE: map_studio_stage\n"""
        with self.assertRaisesRegex(MapCompileError, "unsupported map motion"):
            compile_script_text(script)

    def test_production_parser_applies_global_60fps_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "EP_TEST"
            folder.mkdir()
            (folder / "script.md").write_text(
                """EPISODE_ID: EP_TEST\nFORMAT: 9:16\nFPS: 30\n\n## SHOT 01 — 00:00–00:02\nVOICE: Test.\nHÌNH ẢNH: NASA map.\nCHARACTERS:\nPOPUP:\nSFX: none\nMOTION RULE: zoom_in, hold\nCAMERA RULE: wide_reveal\nSCENE TYPE: map_studio_stage\n""",
                encoding="utf-8",
            )
            (folder / "episode_config.json").write_text(
                json.dumps({"media_auto": False, "scene": {"type": "map_studio_stage"}}),
                encoding="utf-8",
            )
            timeline = parse_script(folder)
            self.assertEqual(timeline["requested_fps"], 30)
            self.assertEqual(timeline["fps"], 60)
            self.assertEqual(timeline["total_frames"], 120)
            self.assertIn("60fps", timeline["fps_override_reason"])


if __name__ == "__main__":
    unittest.main()
