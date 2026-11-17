"""Tests for the general costume-variant system (costume_system.py):
variant parsing, per-shot state resolution, slot->art mapping, and
continuity validation. The Wukong V4 fixture test resolves CHAR_001's
54 shots against the continuity table from Mai's V4 order,
hand-written here independently of the resolver.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from ai_clip_studio.costume_system import (
    collect_costume_variants,
    costume_id_from_fields,
    costume_palette_from_fields,
    costume_transitions,
    map_variant_to_art,
    parse_costume_variant,
    resolve_costume_states,
    validate_costume_states,
)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1

V4_PATH = (Path(__file__).resolve().parents[3] / "acceptance_loop"
           / "wukong_check" / "WUKONG_EP001_V4.studio.md")

# Mai's V4 continuity table, expanded to all 54 shots. A change takes
# effect at its position and persists until the next change.
# SC11_SH01 wears WK04B (WK04 robe, hat removed): the 9-test probe
# showed the WK04 headwear rendering in SC11 because no prop-state
# mechanism drives headwear, so the removal is a variant change.
EXPECTED_HERO_STATES = {
    "SC01_SH01": "WK06", "SC01_SH02": "WK06", "SC01_SH03": "WK06",
    "SC02_SH01": "WK01", "SC02_SH02": "WK01", "SC02_SH03": "WK01",
    "SC03_SH01": "WK01", "SC03_SH02": "WK02",
    "SC04_SH01": "WK02", "SC04_SH02": "WK02", "SC04_SH03": "WK02",
    "SC05_SH01": "WK03", "SC05_SH02": "WK03",
    "SC06_SH01": "WK03", "SC06_SH02": "WK03", "SC06_SH03": "WK03",
    "SC06_SH04": "WK03", "SC06_SH05": "WK03",
    "SC07_SH01": "WK03", "SC07_SH02": "WK03",
    "SC08_SH01": "WK02", "SC08_SH02": "WK02", "SC08_SH03": "WK02",
    "SC09_SH01": "WK05", "SC09_SH02": "WK05",
    "SC10_SH01": "WK05", "SC10_SH02": "WK04", "SC10_SH03": "WK04",
    "SC11_SH01": "WK04B",
    "SC12_SH01": "WK05",
    "SC13_SH01": "WK05", "SC13_SH02": "WK05", "SC13_SH03": "WK05",
    "SC13_SH04": "WK05",
    "SC14_SH01": "WK05",
    "SC15_SH01": "WK05", "SC15_SH02": "WK05",
    "SC16_SH01": "WK05",
    "SC17_SH01": "WK05",
    "SC18_SH01": "WK05", "SC18_SH02": "WK05",
    "SC19_SH01": "WK05", "SC19_SH02": "WK05", "SC19_SH03": "WK05",
    "SC19_SH04": "WK05", "SC19_SH05": "WK05", "SC19_SH06": "WK05",
    "SC20_SH01": "WK05", "SC20_SH02": "WK06", "SC20_SH03": "WK06",
    "SC20_SH04": "WK06",
    "SC21_SH01": "WK06", "SC21_SH02": "WK06", "SC21_SH03": "WK06",
}


class TestVariantParsing(unittest.TestCase):
    def test_slots_notes_forbidden(self):
        rec = parse_costume_variant("WK05", [
            "HEADWEAR: Phoenix crown, gold",
            "ARMOR: Gold chainmail",
            "A plain design note",
            "FORBIDDEN: No golden circlet",
        ])
        self.assertEqual(rec["id"], "WK05")
        self.assertEqual(rec["slots"]["headwear"],
                         ["Phoenix crown, gold"])
        self.assertEqual(rec["slots"]["armor"], ["Gold chainmail"])
        self.assertEqual(rec["notes"], ["A plain design note"])
        self.assertEqual(rec["forbidden"], ["No golden circlet"])

    def test_string_value_becomes_one_bullet(self):
        rec = parse_costume_variant("X1", "ROBE: Simple robe")
        self.assertEqual(rec["slots"]["robe"], ["Simple robe"])

    def test_collect_excludes_non_variants(self):
        fields = {
            "COSTUME": ["summary"],
            "COSTUME_CHANGE": ["SCENE 1: WK01"],
            "COSTUME_CIVILIAN": ["civilian clothes"],
            "COSTUME_MILITARY": ["uniform"],
            "COSTUME_ID": "WK01",
            "COSTUME_PALETTE": "Gold #D4A33D",
            "COSTUME_WK01": ["STATE: Stone monkey"],
            "COSTUME_BD01": ["ROBE: Ivory robe"],
        }
        variants = collect_costume_variants(fields)
        self.assertEqual(sorted(variants), ["BD01", "WK01"])
        self.assertEqual(costume_id_from_fields(fields), "WK01")

    def test_palette_hex_parsing(self):
        palette = costume_palette_from_fields({
            "COSTUME_PALETTE":
                "Golden brown #A66A32; Crimson #A92D30; No hex here",
        })
        self.assertEqual(palette["golden brown"], "#A66A32")
        self.assertEqual(palette["crimson"], "#A92D30")


class TestResolution(unittest.TestCase):
    ORDER = [(1, "S1A"), (1, "S1B"), (2, "S2A"), (2, "S2B"), (3, "S3A")]

    def test_carry_forward_and_shot_persist(self):
        changes = [
            {"scene_number": 1, "outfit": "A"},
            {"shot_id": "S2A", "outfit": "B"},
            {"scene_number": 3, "outfit": "C"},
        ]
        states, gaps = resolve_costume_states(changes, self.ORDER)
        self.assertEqual(gaps, [])
        # The shot change at S2A persists into S2B: a state never
        # reverts on its own.
        self.assertEqual(states, {"S1A": "A", "S1B": "A", "S2A": "B",
                                  "S2B": "B", "S3A": "C"})

    def test_no_change_yet_is_none(self):
        states, _ = resolve_costume_states(
            [{"scene_number": 2, "outfit": "B"}], self.ORDER)
        self.assertIsNone(states["S1A"])
        self.assertEqual(states["S2A"], "B")

    def test_unknown_position_is_gap_not_crash(self):
        states, gaps = resolve_costume_states(
            [{"shot_id": "NOPE", "outfit": "B"}], self.ORDER)
        self.assertEqual(len(gaps), 1)
        self.assertTrue(all(v is None for v in states.values()))

    def test_transitions(self):
        states = {"S1A": "A", "S1B": "A", "S2A": "B",
                  "S2B": "B", "S3A": "C"}
        self.assertEqual(costume_transitions(states, self.ORDER),
                         [("S2A", "A", "B"), ("S3A", "B", "C")])

    def test_validation_flags_undeclared_and_missing(self):
        states = {"S1A": None, "S1B": "ZZ", "S2A": "A",
                  "S2B": "A", "S3A": "A"}
        report = validate_costume_states(
            states, {"A": {}}, self.ORDER)
        self.assertFalse(report["ok"])
        issues = {(i["shot_id"], i["issue"]) for i in report["issues"]}
        self.assertIn(("S1A", "no_costume_state"), issues)
        self.assertIn(("S1B", "undeclared_variant"), issues)


class TestArtMapping(unittest.TestCase):
    def _art(self, bullets):
        return map_variant_to_art(parse_costume_variant("T", bullets))

    def test_hero_armor(self):
        art = self._art([
            "HEADWEAR: Phoenix crown, gold with red wings",
            "ARMOR: Gold chainmail with red trim",
            "SHOES: Cloud-walking shoes with curled toes",
            "WEAPON: Staff PROP_004",
        ])
        self.assertEqual(art["headwear"], "crown_phoenix")
        self.assertEqual(art["garment"], "armor_chainmail")
        self.assertEqual(art["shoes"], "shoes_cloud")
        self.assertEqual(art["weapon_prop"], "PROP_004")
        self.assertEqual(art["gaps"], [])

    def test_forbidden_wins_over_slots(self):
        art = self._art([
            "HEADWEAR: Phoenix crown",
            "ARMOR: Aged chainmail",
            "FORBIDDEN: No crown, no bright gold",
        ])
        self.assertEqual(art["headwear"], "none")
        self.assertTrue(art["weathered"])

    def test_kasaya_and_topknot(self):
        art = self._art([
            "HEADWEAR: White topknot with a wooden pin",
            "ROBE: Grey Taoist robe",
        ])
        self.assertEqual(art["headwear"], "topknot")
        self.assertEqual(art["garment"], "robe_taoist")
        art2 = self._art(["ROBE: Golden ochre kasaya panels"])
        self.assertEqual(art2["garment"], "robe_kasaya")

    def test_sash_only_and_unknown_slot_gap(self):
        art = self._art(["ACCESSORY: Red royal sash, signature"])
        self.assertEqual(art["garment"], "sash_only")
        self.assertEqual(art["sash"]["color"], "red")
        art2 = self._art(["HEADWEAR: Quantum diadem of stars"])
        self.assertEqual(art2["headwear"], None)
        self.assertEqual(len(art2["gaps"]), 1)
        self.assertEqual(art2["gaps"][0]["slot"], "headwear")

    def test_palette_hex_resolution(self):
        palette = {"antique gold": "#D4A33D", "crimson": "#A92D30",
                   "_raw": ""}
        art = map_variant_to_art(parse_costume_variant(
            "T", ["ARMOR: Antique gold chainmail",
                  "INNER: Crimson tunic"]), palette)
        self.assertEqual(art["color_hex"]["antique gold"], "#D4A33D")
        self.assertEqual(art["color_hex"]["crimson"], "#A92D30")


class TestV4Fixture(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.doc = parse_studio_script_v1(
            V4_PATH.read_text(encoding="utf-8"))
        cls.order = [(s.number, sh.id) for s in cls.doc.scenes
                     for sh in s.shots]

    def test_hero_states_match_continuity_table(self):
        hero = next(c for c in self.doc.characters
                    if c.id == "CHAR_001")
        states, gaps = resolve_costume_states(
            hero.costume_changes, self.order)
        self.assertEqual(gaps, [])
        self.assertEqual(len(states), 54)
        self.assertEqual(states, EXPECTED_HERO_STATES)

    def test_all_v4_variants_parse_and_map(self):
        for char in self.doc.characters:
            variants = collect_costume_variants(char.fields)
            self.assertTrue(variants, char.id)
            palette = costume_palette_from_fields(char.fields)
            for variant in variants.values():
                art = map_variant_to_art(variant, palette)
                # Every V4 variant must map without art gaps: the
                # vocabulary covers the spec's slot language.
                self.assertEqual(art["gaps"], [],
                                 (char.id, variant["id"], art["gaps"]))

    def test_hero_validation_clean(self):
        hero = next(c for c in self.doc.characters
                    if c.id == "CHAR_001")
        variants = collect_costume_variants(hero.fields)
        states, _ = resolve_costume_states(
            hero.costume_changes, self.order)
        report = validate_costume_states(states, variants, self.order)
        self.assertTrue(report["ok"], report["issues"])
        # 9 transitions: the 8 of the original table plus
        # WK04 -> WK04B at SC11_SH01 (hat removal).
        self.assertEqual(len(report["transitions"]), 9)


if __name__ == "__main__":
    unittest.main()


class TestWordBoundariesAndForbidden(unittest.TestCase):
    def test_weathered_does_not_yield_red(self):
        # "red" inside "weathered" must not match: substring
        # matching was the bug (WK06 rendered red armour).
        art = map_variant_to_art(parse_costume_variant(
            "T", ["ARMOR: Aged armor, weathered and dull"]))
        self.assertNotIn("red", art["colors"])
        self.assertTrue(art["weathered"])

    def test_forbidden_text_feeds_no_inference(self):
        art = map_variant_to_art(parse_costume_variant(
            "T", ["ARMOR: Plain armor",
                  "FORBIDDEN: No bright gold, no PROP_004"]))
        self.assertNotIn("gold", art["colors"])
        self.assertIsNone(art["weapon_prop"])

    def test_no_crown_keeps_topknot(self):
        art = map_variant_to_art(parse_costume_variant(
            "T", ["HEADWEAR: White topknot with a wooden pin",
                  "FORBIDDEN: No crown, no armor"]))
        self.assertEqual(art["headwear"], "topknot")

    def test_no_crown_cancels_crown(self):
        art = map_variant_to_art(parse_costume_variant(
            "T", ["HEADWEAR: Phoenix crown, gold",
                  "FORBIDDEN: No crown"]))
        self.assertEqual(art["headwear"], "none")

    def test_plural_forms_match(self):
        art = map_variant_to_art(parse_costume_variant(
            "T", ["HEADWEAR: Silver helmets with a small crest"]))
        self.assertEqual(art["headwear"], "helmet")

    def test_text_order_colors(self):
        art = map_variant_to_art(parse_costume_variant(
            "T", ["ROBE: Ivory robe with pale blue trim"]))
        self.assertEqual(art["colors"][0], "ivory")
        self.assertEqual(art["slot_colors"]["robe"], "#FFFFF0")


class TestInheritanceAndDefaults(unittest.TestCase):
    def test_aged_variant_inherits_base(self):
        base = parse_costume_variant("WK05", [
            "HEADWEAR: Phoenix crown, gold",
            "ARMOR: Gold chainmail",
            "SHOES: Cloud-walking shoes"])
        aged = parse_costume_variant("WK06", [
            "ARMOR: Aged WK05 armor, weathered and dull",
            "FORBIDDEN: No crown"])
        art = map_variant_to_art(
            aged, None, base_art=map_variant_to_art(base))
        # Chainmail + cloud shoes inherit; the crown does not
        # (forbidden); weathered is set.
        self.assertEqual(art["garment"], "armor_chainmail")
        self.assertEqual(art["headwear"], "none")
        self.assertEqual(art["shoes"], "shoes_cloud")
        self.assertTrue(art["weathered"])

    def test_single_variant_default_state(self):
        from ai_clip_studio.costume_system import (
            resolve_package_costumes)
        package = {
            "shot_directives": [
                {"scene": 1, "shot_id": "SC01_SH01"},
                {"scene": 1, "shot_id": "SC01_SH02"}],
            "characters": [{
                "name": "Solo",
                "costume_variants": {
                    "S1": parse_costume_variant(
                        "S1", ["ROBE: Simple robe"])},
                "costume_changes": [],
                "costume_palette": {}}]}
        plan = resolve_package_costumes(package)
        self.assertEqual(plan["states"]["Solo"],
                         {"SC01_SH01": "S1", "SC01_SH02": "S1"})
        self.assertEqual(plan["gaps"], [])

    def test_art_gaps_deduplicated_per_variant(self):
        from ai_clip_studio.costume_system import (
            resolve_package_costumes)
        package = {
            "shot_directives": [
                {"scene": 1, "shot_id": "SC01_SH01"},
                {"scene": 1, "shot_id": "SC01_SH02"}],
            "characters": [{
                "name": "Solo",
                "costume_variants": {
                    "S1": parse_costume_variant(
                        "S1", ["HEADWEAR: Quantum diadem"])},
                "costume_changes": [],
                "costume_palette": {}}]}
        plan = resolve_package_costumes(package)
        self.assertEqual(len(plan["gaps"]), 1)
        self.assertEqual(plan["gaps"][0]["issue"], "art_gap")
