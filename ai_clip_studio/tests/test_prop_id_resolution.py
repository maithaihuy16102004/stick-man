"""PROP_nnn script-ID resolution tests.

V1 scripts reference props by ID ("PROP_004 shrinks magically"),
but package props carry name ids -- the ID token matched nothing
and "hand-sized form" resolved to the ledger prop via the bridged
vocabulary word "form", so the Wukong 480p render shrank the wrong
prop (and then crashed on its small generic box). _prop_index must
add each v1_props script ID to the same-named prop's terms, so an
explicit ID reference wins the longest match.
"""
import unittest

from ai_clip_studio.action_compiler import (
    _normalize,
    _prop_index,
    _resolve_prop,
)


def _package():
    return {
        "props": [
            {"id": "như_ý_kim_cô_bổng", "name": "Như Ý Kim Cô Bổng",
             "kind": "staff", "description": ""},
            {"id": "sổ_sinh_tử", "name": "Sổ sinh tử",
             "kind": "generic", "description": "Ledger Paper",
             "fields": {"NAME": "Sổ sinh tử", "TYPE": "Ledger"}},
        ],
        "v1_props": [
            {"id": "PROP_004", "name": "Như Ý Kim Cô Bổng"},
            {"id": "PROP_005", "name": "Sổ sinh tử"},
        ],
    }


class TestPropIdResolution(unittest.TestCase):
    def test_script_id_beats_vocabulary_guess(self):
        _props, terms = _prop_index(_package())
        normed = _normalize(
            "PROP_004 shrinks magically to hand-sized form")
        self.assertEqual(
            _resolve_prop(normed, terms, "SHRINK_PROP"),
            "như_ý_kim_cô_bổng")

    def test_id_term_added_for_each_v1_prop(self):
        _props, terms = _prop_index(_package())
        self.assertIn("prop_004", terms["như_ý_kim_cô_bổng"])
        self.assertIn("prop_005", terms["sổ_sinh_tử"])

    def test_without_v1_props_no_id_terms(self):
        pkg = _package()
        del pkg["v1_props"]
        _props, terms = _prop_index(pkg)
        self.assertNotIn("prop_004", terms["như_ý_kim_cô_bổng"])
        # The old vocabulary behaviour is unchanged: "form" still
        # matches the ledger prop when no ID is present.
        normed = _normalize("hand-sized form")
        self.assertEqual(
            _resolve_prop(normed, terms, "SHRINK_PROP"), "sổ_sinh_tử")

    def test_non_prop_ids_ignored(self):
        pkg = _package()
        pkg["v1_props"].append({"id": "CHAR_001", "name": "Sổ sinh tử"})
        pkg["v1_props"].append({"id": "weird", "name": "Sổ sinh tử"})
        _props, terms = _prop_index(pkg)
        self.assertNotIn("char_001", terms["sổ_sinh_tử"])
        self.assertNotIn("weird", terms["sổ_sinh_tử"])

    def test_unmatched_v1_name_adds_nothing(self):
        pkg = _package()
        pkg["v1_props"].append(
            {"id": "PROP_099", "name": "Không tồn tại"})
        _props, terms = _prop_index(pkg)
        self.assertTrue(all("prop_099" not in words
                            for words in terms.values()))

    def test_two_ids_first_mentioned_wins(self):
        # SC08_SH02 (Wukong V4): the sentence names PROP_006 (brush,
        # the verb's object) before PROP_005 (ledger). Both ID terms
        # are the same length; the first-mentioned must win, not
        # whichever prop happens to come first in the package.
        pkg = _package()
        pkg["props"].append(
            {"id": "bút", "name": "Bút", "kind": "brush",
             "description": ""})
        pkg["v1_props"].append({"id": "PROP_006", "name": "Bút"})
        _props, terms = _prop_index(pkg)
        normed = _normalize(
            "CHAR_001 takes PROP_006 from desk with right hand and "
            "marks rows in PROP_005; ledger remains on desk; brush "
            "returned to desk.")
        self.assertEqual(_resolve_prop(normed, terms, "TAKE"), "bút")

    def test_longer_match_beats_earlier_short_match(self):
        _props, terms = _prop_index(_package())
        # "prop_004" (8 chars) comes first, but the ledger's
        # underscored id form (10 chars) comes later and must
        # still win: length beats position.
        normed = _normalize(
            "PROP_004 is placed near the sổ_sinh_tử")
        self.assertEqual(
            _resolve_prop(normed, terms, "RELEASE"), "sổ_sinh_tử")

    def test_equal_length_tie_earliest_position_wins(self):
        terms = {"prop_a": {"apple"}, "prop_b": {"grape"}}
        normed = _normalize("grape and apple on the table")
        self.assertEqual(
            _resolve_prop(normed, terms, "PICK_UP"), "prop_b")


if __name__ == "__main__":
    unittest.main()
