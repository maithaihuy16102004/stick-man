import json
import unittest
from pathlib import Path

from engine.director_animation_compiler import compile_reference_edit_plan
from tools.audit_reference_edit import audit_plan


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "reference_editing_profiles.json"


class ReferenceEditingProfileTests(unittest.TestCase):
    def test_three_reference_profiles_compile_to_passing_plans(self):
        profiles = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(
            {item["profile"] for item in profiles},
            {"narrative_map", "vietnamese_keyword", "data_progress"},
        )
        for item in profiles:
            overlays = {key: list(value) for key, value in item["overlays"].items()}
            plan = compile_reference_edit_plan(
                item["timeline"], overlays, item["map_layer"]
            )
            audit = audit_plan(plan)
            self.assertEqual(audit["status"], "PASS", item["profile"])
            self.assertTrue(all(shot["events"] for shot in plan["shots"]))

    def test_profiles_cover_route_keyword_evidence_and_progress_hud(self):
        profiles = json.loads(FIXTURE.read_text(encoding="utf-8"))
        by_name = {item["profile"]: item for item in profiles}
        narrative = by_name["narrative_map"]
        self.assertTrue(narrative["map_layer"]["routes"])
        route = narrative["map_layer"]["routes"][0]
        self.assertTrue(route["start_label"] and route["end_label"])
        keyword_types = {
            overlay["type"]
            for values in by_name["vietnamese_keyword"]["overlays"].values()
            for overlay in values
        }
        self.assertIn("data_callout", keyword_types)
        self.assertIn("location_data_label", keyword_types)
        progress = by_name["data_progress"]["timeline"]["shots"]
        self.assertEqual([shot["progress"]["current"] for shot in progress], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
