"""Tests for prop_state_specs: membership validation + initial-state
classification (CYCLE_14, V5 gap (d))."""

import unittest

from ai_clip_studio.prop_state_specs import (
    classify_initial_state,
    declared_fields,
    fold_state,
    initial_state_matches,
    parse_supported_states,
)


# The 24 V5 prop declarations (initial, supported): every one
# must validate. Pinned here so a matcher regression fails
# loudly instead of blocking the V5 draft at preflight.
V5_PROP_STATES = [
    ("Intact", "Intact, cracking, broken"),
    ("Floating", "Floating, rocking"),
    ("Giant pillar", "Giant, normal, miniature"),
    ("Available", "Held, resting"),
    ("Closed", "Closed, open, crossed-out"),
    ("Resting", "Resting, held, writing"),
    ("Rolled", "Rolled, open"),
    ("Attached to tree", "Attached, held, bitten, eaten"),
    ("Empty", "Empty, held, filled"),
    ("Full", "Full, held, pouring, empty"),
    ("Closed", "Closed, open, empty"),
    ("Stored", "Stored, poured, eaten"),
    ("Held", "Held, airborne, impact"),
    ("Open", "Open, closed, burning, overturned"),
    ("Unplaced", "Unplaced, attached"),
    ("Unmarked", "Unmarked, inscribed, revealed"),
    ("Palm open", "Open, marked, overturned"),
    ("Absent", "Absent, summoned, moving"),
    ("Prepared", "Prepared, disturbed"),
    ("Held", "Held, attached, released"),
    ("Worn", "Worn, held, on desk"),
    ("Held", "Held, attacking, dropped"),
    ("Standing", "Standing, walking, eating"),
    ("Held", "Held, attacking, blocking"),
]


class MembershipTest(unittest.TestCase):
    def test_v5_declarations_all_match(self):
        for initial, supported in V5_PROP_STATES:
            with self.subTest(initial=initial):
                self.assertTrue(
                    initial_state_matches(initial, supported))

    def test_word_containment_both_ways(self):
        self.assertTrue(initial_state_matches(
            "Giant pillar", "Giant, normal"))
        self.assertTrue(initial_state_matches(
            "Open", "Palm open, closed"))

    def test_no_substring_false_positives(self):
        self.assertFalse(initial_state_matches("Reopened", "Open"))
        self.assertFalse(initial_state_matches("Withheld", "Held"))
        self.assertFalse(initial_state_matches("Opening", "Open"))

    def test_rest_synonym_equivalence(self):
        self.assertTrue(initial_state_matches("Available", "Resting"))
        self.assertTrue(initial_state_matches("At rest", "Available"))

    def test_genuine_mismatch_fails(self):
        self.assertFalse(initial_state_matches("Burning", "Held, resting"))
        self.assertFalse(initial_state_matches("Flying", "Held, resting"))

    def test_empty_sides_match_nothing(self):
        self.assertFalse(initial_state_matches("", "Held"))
        self.assertFalse(initial_state_matches("Held", ""))
        self.assertFalse(initial_state_matches("Held", []))
        self.assertFalse(initial_state_matches(None, "Held"))

    def test_case_and_diacritic_folded(self):
        self.assertTrue(initial_state_matches("HÉLD", "held"))
        self.assertEqual(fold_state("Đang Cầm"), "dang cam")

    def test_parse_supported_states(self):
        self.assertEqual(parse_supported_states("A, B;C"),
                         ["A", "B", "C"])
        self.assertEqual(parse_supported_states(["A, B", "C"]),
                         ["A", "B", "C"])
        self.assertEqual(parse_supported_states(None), [])
        self.assertEqual(parse_supported_states("  "), [])


class ClassificationTest(unittest.TestCase):
    def test_world_rest_states(self):
        for initial in ("Intact", "Floating", "Resting", "Available",
                        "Standing", "Prepared", "Rolled", "Empty",
                        "Full", "Unmarked", "Attached to tree"):
            with self.subTest(initial=initial):
                result = classify_initial_state(initial)
                self.assertEqual(result["rest"], "world")

    def test_held_states(self):
        for initial in ("Held", "Carried", "In hand"):
            with self.subTest(initial=initial):
                self.assertEqual(
                    classify_initial_state(initial)["rest"], "held")

    def test_worn_is_held_plus_flag(self):
        result = classify_initial_state("Worn")
        self.assertEqual(result["rest"], "held")
        self.assertTrue(result["worn"])
        self.assertFalse(classify_initial_state("Held")["worn"])

    def test_hidden_states(self):
        for initial in ("Absent", "Unmanifested", "Hidden"):
            with self.subTest(initial=initial):
                self.assertEqual(
                    classify_initial_state(initial)["rest"], "hidden")

    def test_ambiguous_states_are_unknown(self):
        for initial in ("Stored", "Unplaced", "Disturbed",
                        "Something entirely novel"):
            with self.subTest(initial=initial):
                result = classify_initial_state(initial)
                self.assertIsNone(result["rest"])
                self.assertIsNone(result["scale"])

    def test_scale_words(self):
        self.assertEqual(
            classify_initial_state("Giant pillar")["scale"], 2.0)
        self.assertEqual(
            classify_initial_state("Miniature")["scale"], 0.35)
        self.assertEqual(
            classify_initial_state("Large crate")["scale"], 1.5)
        self.assertIsNone(classify_initial_state("Normal")["scale"])
        self.assertIsNone(classify_initial_state("Held")["scale"])

    def test_conditions_recorded(self):
        result = classify_initial_state("Cracking")
        self.assertEqual(result["conditions"], ["cracking"])
        result = classify_initial_state("Open")
        self.assertEqual(result["conditions"], ["open"])
        self.assertEqual(
            classify_initial_state("Held")["conditions"], [])

    def test_empty_is_unknown(self):
        result = classify_initial_state("")
        self.assertIsNone(result["rest"])
        self.assertIsNone(result["scale"])
        self.assertFalse(result["worn"])
        self.assertEqual(result["conditions"], [])


class DeclaredFieldsTest(unittest.TestCase):
    def test_reads_fields(self):
        prop = {"fields": {"INITIAL_STATE": "Held",
                           "SUPPORTED_STATES": "Held, resting"}}
        initial, supported = declared_fields(prop)
        self.assertEqual(initial, "Held")
        self.assertEqual(supported, ["Held", "resting"])

    def test_missing_fields_yields_empty(self):
        self.assertEqual(declared_fields({}), ("", []))
        self.assertEqual(declared_fields({"fields": None}), ("", []))
        self.assertEqual(declared_fields(None), ("", []))


if __name__ == "__main__":
    unittest.main()
