"""Contract tests for source-driven episodes without Blender or TTS."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.production_pipeline import audit
from engine.universal_script_parser import parse_script


class UniversalEpisodeContractTest(unittest.TestCase):
    def make_folder(self, shot_header: str = "SHOT 01 — 00:00–00:02") -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / "EP_CONTRACT"
        (folder / "characters" / "ACTOR_Z").mkdir(parents=True)
        (folder / "audio").mkdir()
        Image.new("RGBA", (16, 24), "white").save(folder / "characters" / "ACTOR_Z" / "idle.png")
        (folder / "script.md").write_text(
            "EPISODE_ID: EP_CONTRACT\nFORMAT: 9:16\nFPS: 30\nSCENE_TYPE: void_stage_explainer\n"
            f"\n## {shot_header}\nVOICE: Xin chào.\nHÌNH ẢNH: ACTOR_Z nhìn vào vật thể.\n"
            "SFX: click\nMOTION RULE: look\nCAMERA RULE: push\n", encoding="utf-8")
        (folder / "episode_config.json").write_text(json.dumps({
            "scene": {"type": "void_stage_explainer", "props": [{"id": "switch", "center": [0, 0, 1], "size": [1, 1, 1]}]},
            "actions": {"SHOT_01": {"ACTOR_Z": [{"at": 0, "action": "idle", "target": "switch"}]}}
        }), encoding="utf-8")
        return folder

    def test_character_assets_and_actions_are_disabled_in_map_only_mode(self) -> None:
        folder = self.make_folder()
        timeline = parse_script(folder)
        self.assertEqual(timeline["shots"][0]["characters"], [])
        self.assertEqual(timeline["pose_library"], {})
        self.assertEqual(timeline["characters"], {})
        self.assertEqual(timeline["scene"]["character_render_mode"], "DISABLED")
        report = audit(folder, timeline)
        self.assertEqual(report["rows"][0]["action_contract"], {})
        self.assertFalse(report["rows"][0]["sfx"]["click"])

    def test_rejects_noncontiguous_start(self) -> None:
        folder = self.make_folder("SHOT 01 — 00:01–00:03")
        with self.assertRaisesRegex(ValueError, "contiguous"):
            parse_script(folder)

    def test_explicit_character_is_recorded_but_not_rendered(self) -> None:
        folder = self.make_folder()
        with (folder / "script.md").open("a", encoding="utf-8") as stream:
            stream.write("CHARACTERS: UNKNOWN_ACTOR\n")
        timeline = parse_script(folder)
        self.assertEqual(timeline["shots"][0]["characters"], [])
        self.assertEqual(timeline["shots"][0]["source_characters"], ["UNKNOWN_ACTOR"])

    def test_character_continuity_audit_is_empty(self) -> None:
        folder = self.make_folder()
        timeline = parse_script(folder)
        first = timeline["shots"][0]
        second = {**first, "id": "SHOT_02", "start_frame": 60, "end_frame": 120,
                  "actions": {}, "characters": []}
        timeline["shots"] = [first, second]
        report = audit(folder, timeline)
        self.assertEqual(report["continuity"], [])

    def test_map_editorial_defaults_are_smooth_and_vertical_safe(self) -> None:
        folder = self.make_folder("SHOT 01 — 00:00–00:02")
        with (folder / "script.md").open("a", encoding="utf-8") as stream:
            stream.write(
                "\n## SHOT 02 — 00:02–00:04\nVOICE: Tiếp theo.\n"
                "HÌNH ẢNH: Bản đồ tiếp tục.\nSFX:\nMOTION RULE: zoom_out, hold\n"
                "CAMERA RULE: wide_reveal\nSCENE TYPE: map_studio_stage\n"
            )
        timeline = parse_script(folder)
        transition = timeline["shots"][1]["transition_in"]
        self.assertEqual(transition["kind"], "speed_ramp")
        self.assertGreaterEqual(transition["duration_frames"], 2)
        self.assertEqual(timeline["editorial"]["safe_text_zone"]["bottom"], .18)


if __name__ == "__main__":
    unittest.main()
