import json
import tempfile
import unittest
from pathlib import Path

from engine.faceless_qa import audit_artistic_output

ROOT = Path(__file__).resolve().parents[1]


class ArtisticQATests(unittest.TestCase):
    def test_non_release_vision_verdict_stays_revise(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            episode = Path(temporary)
            director = {"plan": {"beats": [
                {"composition": "globe", "camera": [{"action": "earth_reveal"}]},
                {"composition": "satellite", "camera": [{"action": "pan"}]},
                {"composition": "photo_cutaway", "camera": [{"action": "match_cut"}]},
            ]}}
            timeline = {"shots": [{"overlays": [{
                "type": "reference_photo", "presentation": "full_bleed_cutaway",
                "motion_model": "documentary_parallax",
            }]}]}
            review = {"review": {
                "verdict": "IMPROVED_NOT_RELEASE_READY",
                "highest_priority_fix": "Improve layer choreography",
            }}
            result = audit_artistic_output(episode, director, timeline, review)
            self.assertEqual(result["status"], "REVISE")
            saved = json.loads((episode / "reports/artistic_qa.json").read_text(encoding="utf-8"))
            self.assertFalse(saved["checks"]["vision_review_release_candidate"])

    def test_zoom_only_and_unsupported_layout_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            episode = Path(temporary)
            director = {"plan": {"beats": [
                {"composition": "satellite", "camera": [{"action": "push_in"}]},
                {"composition": "satellite", "camera": [{"action": "pull_back"}]},
            ]}}
            timeline = {"shots": [{"overlays": [{
                "type": "reference_photo", "presentation": "detached_card",
            }]}]}
            review = {"review": {"verdict": "RELEASE_CANDIDATE",
                                   "highest_priority_fix": "None"}}
            result = audit_artistic_output(episode, director, timeline, review)
            self.assertEqual(result["status"], "REVISE")
            self.assertFalse(result["checks"]["camera_not_zoom_only"])
            self.assertFalse(result["checks"]["photos_use_supported_evidence_layout"])
            self.assertFalse(result["checks"]["photos_have_lifetime_motion"])


if __name__ == "__main__":
    unittest.main()
