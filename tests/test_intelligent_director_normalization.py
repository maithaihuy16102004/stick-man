import unittest

from pydantic import ValidationError

from engine.intelligent_director import (
    DirectorPlan,
    _normalize_director_payload,
)


def _payload(style: str) -> dict:
    beat = {
        "id": "beat_one", "start": 0.0, "end": 2.0,
        "narration_anchor": "Greenland", "purpose": "hook", "composition": "satellite",
        "camera": [{"at": 0.0, "action": "zoom_in", "target": "Greenland", "duration": 1.0}],
        "graphics": [{"at": 0.2, "kind": "marker", "target": "Greenland",
                      "style": style, "duration": 1.0}],
        "audio": [{"at": 0.2, "cue": "pop", "volume_db": -8.0, "purpose": "emphasis"}],
    }
    return {
        "schema_version": "vebay.ai-director.v1", "language": "vi",
        "visual_thesis": "Dùng bản đồ vệ tinh để giải thích tỷ lệ địa lý rõ ràng.",
        "research_questions": [{"id": "greenland_area", "question": "Diện tích Greenland là bao nhiêu?",
                                "preferred_sources": ["government"], "required_for_claim": True}],
        "asset_requests": [], "beats": [beat, {**beat, "id": "beat_two", "start": 2.0, "end": 4.0,
                                              "purpose": "conclusion", "camera": [], "graphics": [], "audio": []}],
        "typography": "documentary_clean", "bgm_intensity": "restrained",
        "review_focus": ["geography", "text", "rhythm"],
    }


class DirectorNormalizationTests(unittest.TestCase):
    def test_known_gemini_aliases_are_normalized_and_audited(self):
        normalized, notes = _normalize_director_payload(_payload("pulse"))
        plan = DirectorPlan.model_validate(normalized)
        self.assertEqual(plan.beats[0].graphics[0].style, "fade")
        self.assertEqual(plan.beats[0].camera[0].action, "push_in")
        self.assertEqual(plan.beats[0].audio[0].cue, "soft_pop")
        self.assertTrue(any("pulse->fade" in note for note in notes))

    def test_unknown_style_still_fails_closed(self):
        normalized, notes = _normalize_director_payload(_payload("laser_blast"))
        self.assertEqual(notes, [
            "beats[0].camera[0].action:zoom_in->push_in",
            "beats[0].audio[0].cue:pop->soft_pop",
        ])
        with self.assertRaises(ValidationError):
            DirectorPlan.model_validate(normalized)


if __name__ == "__main__":
    unittest.main()
