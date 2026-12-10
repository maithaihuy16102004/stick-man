"""NO_ACTOR fatality fixes (Wukong V4 preflight, 2026-11-17).

Six V4 ACTION sentences fated preflight with ACTOR_RESOLUTION_FAILED:
five phenomenon / unnamed-collective subjects that classified as
character actions, and one object-state sentence (the stone
cracking) whose CRACK classification can never name a character
actor. The fixes: phenomenon-subject vetoes for the English heads,
and object-state types (CRACK/ACTIVATE/EMIT) routing to the
environment stage instead of NO_ACTOR when no actor resolves.
The CRACK classification pins stay: "Viên đá nứt ra." still
classifies CRACK at the _classify level; only the compile outcome
for actor-less object-state sentences changes.
"""
from __future__ import annotations

import unittest

from ai_clip_studio.action_compiler import (
    _classify, _normalize, compile_actions,
)
from ai_clip_studio.production_errors import (
    check_compile_outcome, classify_unsupported,
)
from ai_clip_studio.tests.test_action_compiler import (
    _package, _scene,
)

_THIRD_PERSON_META = {
    "storytelling_mode": "THIRD_PERSON",
    "primary_character": "CHAR_ANA",
    "external_narrator": "NARRATOR",
}


def _classify_one(sentence):
    return _classify(_normalize(sentence), {})


class TestPhenomenonVetoes(unittest.TestCase):
    # The five Wukong V4 sentences, verbatim.
    VETOED = [
        "Clouds gather above mountain",
        "seasonal changes pass around stationary mountain",
        "A stylized time passage precedes PROP_010 opening magically",
        "celestial figures surround CHAR_001",
        "Celestial court reacts to CHAR_001 standing proudly amid "
        "drifting clouds",
    ]

    def test_phenomenon_subjects_veto_before_rules(self):
        for sentence in self.VETOED:
            action_type, category, _, info = _classify_one(sentence)
            self.assertIsNone(action_type, sentence)
            self.assertEqual(category, "ENVIRONMENT", sentence)
            self.assertEqual(info["mechanism"], "non_character",
                             sentence)

    def test_vietnamese_cloud_subject_vetoes(self):
        action_type, category, _, _ = _classify_one(
            "Mây tụ lại trên đỉnh núi.")
        self.assertIsNone(action_type)
        self.assertEqual(category, "ENVIRONMENT")

    def test_character_sentences_still_classify(self):
        # The veto is head-match only: a character subject with the
        # same verbs still classifies.
        self.assertEqual(_classify_one("Ana surrounds Ben.")[0],
                         "SURROUND")
        self.assertEqual(_classify_one("Ana reacts to Ben.")[0],
                         "REACT")


class TestCrackPinsPreserved(unittest.TestCase):
    def test_stone_crack_still_classifies_crack(self):
        self.assertEqual(_classify_one("Viên đá nứt ra.")[0], "CRACK")

    def test_character_crack_still_wins_over_appear(self):
        self.assertEqual(
            _classify_one("Ana xuất hiện vết nứt trên tường.")[0],
            "CRACK")


class TestObjectStateRouting(unittest.TestCase):
    def test_prop_crack_routes_to_environment(self):
        pkg = _package(
            [_scene("SC01_SH01",
                    ["PROP_001 cracks and separates magically"])],
            meta=_THIRD_PERSON_META)
        events, unsupported = compile_actions(pkg, {})
        self.assertEqual(events, [])
        self.assertEqual(len(unsupported), 1)
        self.assertEqual(unsupported[0]["category"], "ENVIRONMENT")
        result = check_compile_outcome(events, unsupported,
                                       stage="action_compile")
        self.assertEqual(result["counts"].get("ROUTED"), 1)
        self.assertEqual(result["counts"].get("NO_ACTOR", 0), 0)

    def test_character_action_without_actor_still_no_actor(self):
        pkg = _package(
            [_scene("SC01_SH01", ["Hắn đấm vào tường."])],
            meta=_THIRD_PERSON_META)
        events, unsupported = compile_actions(pkg, {})
        self.assertEqual(events, [])
        self.assertEqual(len(unsupported), 1)
        self.assertEqual(unsupported[0]["category"], "NO_ACTOR")
        with self.assertRaises(Exception):
            check_compile_outcome(events, unsupported,
                                  stage="action_compile")

    def test_classification_counts_route_not_error(self):
        entry = {"action_id": "SC01_SH01_ACT01",
                 "category": "ENVIRONMENT",
                 "directive_text": "PROP_001 cracks."}
        result = classify_unsupported([entry], None)
        self.assertEqual(
            result["entries"][0]["handling_class"], "ROUTED")


if __name__ == "__main__":
    unittest.main()
