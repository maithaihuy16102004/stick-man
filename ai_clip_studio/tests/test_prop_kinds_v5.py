"""Cycle 15: the 8 V5 prop kinds resolve identically in both
inference tables (trait_derivation.derive_prop_kind, the adapter
path, and product_renderer.infer_prop_kind, the kind-less
fallback), and the ordering edges hold. No script ids, no V5
text beyond the prop names/types themselves: the tables are
vocabulary, the props are data."""

import unittest

from ai_clip_studio.product_renderer import infer_prop_kind
from ai_clip_studio.trait_derivation import derive_prop_kind

# (name, description) pairs in the adapter's shape: description
# is the TYPE + MATERIAL text the parser forwards.
V5_PROPS = [
    ("Chổi quét sân", "Broom Bamboo and straw", "broom"),
    ("Bình rượu tiên", "Wine vessel Ceramic", "bottle"),
    ("Pháp thiếp", "Sacred mountain seal Sacred paper", "talisman"),
    ("Năm cột thần", "Divine finger illusion Divine illusion",
     "pillar"),
    ("Bàn tay Như Lai", "Divine hand Divine manifestation", "palm"),
    ("Bàn tiệc", "Banquet furniture Wood and gold", "table"),
    ("Binh khí thiên binh", "Celestial spear Wood and metal",
     "spear"),
    ("Ngựa trời", "Animated celestial horse Organic", "horse"),
]


class TestCycle15KindAgreement(unittest.TestCase):
    def test_derive_and_infer_agree_on_v5_props(self):
        for name, desc, want in V5_PROPS:
            with self.subTest(name=name):
                self.assertEqual(
                    derive_prop_kind(name, desc), want)
                self.assertEqual(
                    infer_prop_kind({"name": name,
                                     "description": desc}), want)

    def test_palm_beats_table(self):
        # "bàn tay" must claim before bare "bàn" in BOTH
        # matchers, or the hand becomes furniture.
        for text in ("Bàn tay", "Open palm", "Buddha palm"):
            with self.subTest(text=text):
                self.assertEqual(derive_prop_kind(text, ""), "palm")
                self.assertEqual(
                    infer_prop_kind({"name": text}), "palm")
        self.assertEqual(derive_prop_kind("Bàn tiệc", ""), "table")
        self.assertEqual(
            infer_prop_kind({"name": "Bàn tiệc"}), "table")

    def test_pillar_compound_beats_stone(self):
        self.assertEqual(
            derive_prop_kind("Cột đá", "Stone"), "pillar")
        self.assertEqual(
            infer_prop_kind({"name": "Cột đá",
                             "description": "Stone"}), "pillar")

    def test_bare_pillar_with_stone_type_is_stone(self):
        # Documented edge: a bare "Cột" with a stone TYPE loses
        # to the longer "stone" word. The name must carry the
        # pillar compound ("cột thần", "cột đá").
        self.assertEqual(derive_prop_kind("Cột", "Stone"), "stone")

    def test_lesson_plan_is_not_a_spear(self):
        # Bare "giáo" would claim "giáo án" (lesson plan); the
        # spear row carries only spear compounds for "giáo".
        self.assertNotEqual(
            derive_prop_kind("Giáo án", ""), "spear")
        self.assertNotEqual(
            infer_prop_kind({"name": "Giáo án"}), "spear")

    def test_brush_claimed_by_table_is_documented(self):
        # Known wart: "bàn chải" (brush) matches bare "bàn".
        # A future brush kind must add the compound ahead of
        # the table row, the palm/table pattern. Pinned so the
        # wart is visible, not silent.
        self.assertEqual(derive_prop_kind("Bàn chải", ""), "table")

    def test_container_beats_content_still_holds(self):
        # Cycle-7 ordering invariants, re-pinned: the basket
        # stays a basket, the gourd stays a gourd.
        self.assertEqual(derive_prop_kind("Giỏ đào", ""), "bag")
        self.assertEqual(
            derive_prop_kind("Hồ lô tiên đan", ""), "gourd")
        self.assertEqual(
            infer_prop_kind({"name": "Giỏ đào"}), "bag")
        self.assertEqual(
            infer_prop_kind({"name": "Hồ lô tiên đan"}), "gourd")

    def test_peach_never_matches_blade(self):
        # Exact orthography: "đào" (peach) never matches "đao"
        # (blade), in either direction.
        self.assertEqual(derive_prop_kind("Quả đào", ""), "peach")
        self.assertEqual(
            derive_prop_kind("Tam tiêm lưỡng nhận đao", ""),
            "sword")


if __name__ == "__main__":
    unittest.main()
