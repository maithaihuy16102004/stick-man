"""Renderer wiring tests for the costume system: plan_shots attaches
the resolved per-shot art spec to each shot, and map_character
applies it to the Stickman. The V4 Wukong package is the fixture.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from ai_clip_studio.costume_system import (
    costume_kwargs_for_art,
    map_variant_to_art,
    resolve_package_costumes,
)
from ai_clip_studio.product_renderer import map_character, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

V4_PATH = (Path(__file__).resolve().parents[3] / "acceptance_loop"
           / "wukong_check" / "WUKONG_EP001_V4.studio.md")
HERO = "Tôn Ngộ Không"


def _v4_package():
    return adapt_document(parse_studio_script_v1(
        V4_PATH.read_text(encoding="utf-8")))


def _v4_shots(package):
    shots = plan_shots(
        package,
        [{"line_index": i + 1, "duration": 3.0} for i in range(54)])
    for i, shot in enumerate(shots):
        shot["index"] = i
    return shots


class TestPlanShotsAttachment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = _v4_package()
        cls.shots = _v4_shots(cls.package)
        cls.by_directive = {
            s["directive_shot_id"]: s for s in cls.shots
            if s.get("directive_shot_id")}

    def test_hero_costume_changes_across_shots(self):
        sh01 = self.by_directive["SC10_SH01"]["costume_variants"][HERO]
        sh02 = self.by_directive["SC10_SH02"]["costume_variants"][HERO]
        sh03 = self.by_directive["SC10_SH03"]["costume_variants"][HERO]
        # SC10_SH01: WK05 hero armour; SH02: the WK04 change takes
        # effect; SH03: the change PERSISTS (no revert).
        self.assertEqual(sh01["garment"], "armor_chainmail")
        self.assertEqual(sh01["headwear"], "crown_phoenix")
        self.assertEqual(sh02["headwear"], "hat_official")
        self.assertEqual(sh02["garment"], "robe_simple")
        self.assertEqual(sh03["headwear"], "hat_official")
        self.assertEqual(sh03["garment"], "robe_simple")

    def test_single_variant_characters_wear_it_everywhere(self):
        for sid in ("SC01_SH01", "SC12_SH01", "SC21_SH01"):
            art = self.by_directive[sid]["costume_variants"]["Như Lai"]
            self.assertEqual(art["garment"], "robe_kasaya")

    def test_no_costume_package_gets_no_key(self):
        shots = plan_shots(
            {"characters": [{"name": "A", "id": "C1"}],
             "scenes": [{"number": 1, "lines": [
                 {"speaker": "A", "text": "Hi"}]}],
             "shot_directives": []},
            [{"line_index": 1, "duration": 3.0}])
        for shot in shots:
            self.assertNotIn("costume_variants", shot)


class TestMapCharacterVariant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = _v4_package()
        cls.plan = resolve_package_costumes(cls.package)
        cls.hero = next(c for c in cls.package["characters"]
                        if c["name"] == HERO)

    def test_variant_applies_to_stickman(self):
        art = self.plan["by_name"][HERO]["SC09_SH02"]
        char = map_character(self.hero, 0, costume_variant=art)
        self.assertEqual(char.hat, "crown_phoenix")
        self.assertEqual(char.costume, "armor_chainmail")
        self.assertEqual(char.costume_color, "#D4A33D")
        self.assertEqual(char.shoes, "shoes_cloud")

    def test_variant_wins_over_scene_override(self):
        art = self.plan["by_name"][HERO]["SC09_SH02"]
        char = map_character(self.hero, 0, costume_override="dress",
                             costume_variant=art)
        self.assertEqual(char.costume, "armor_chainmail")

    def test_no_variant_keeps_override_behavior(self):
        char = map_character(self.hero, 0, costume_override="dress")
        self.assertEqual(char.costume, "dress")

    def test_kwargs_mapping(self):
        art = map_variant_to_art(
            {"id": "T", "slots": {
                "headwear": ["Phoenix crown, gold"],
                "armor": ["Gold chainmail"],
                "shoes": ["Cloud-walking shoes"]}})
        kwargs = costume_kwargs_for_art(art)
        self.assertEqual(kwargs["hat"], "crown_phoenix")
        self.assertEqual(kwargs["costume"], "armor_chainmail")
        self.assertEqual(kwargs["costume_color"], "#D4A33D")
        self.assertEqual(kwargs["shoes"], "shoes_cloud")


if __name__ == "__main__":
    unittest.main()
