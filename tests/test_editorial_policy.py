import unittest

from engine.editorial_policy import POLICY, director_policy_prompt, policy_record


class EditorialPolicyTests(unittest.TestCase):
    def test_faceless_policy_preserves_core_global_guards(self):
        record = policy_record()
        self.assertEqual(record["profile"], "FACELESS_DISCOVERY_MAP_SHORTS")
        self.assertIn("no_repeated_zoom_cycle", record["negative_constraints"])
        self.assertIn("no_license_claim_from_visual_transformation", record["negative_constraints"])
        self.assertEqual(POLICY.max_principal_picture_inactivity, 2.5)
        self.assertIn("halo -> pin -> connector", director_policy_prompt())

    def test_reference_map_edit_policy_exposes_measured_cadence(self):
        record = policy_record()
        self.assertIn("reference_editing", record)
        editing = record["reference_editing"]
        self.assertEqual(editing["hook_interval_seconds"], [1.2, 2.0])
        self.assertEqual(editing["body_interval_seconds"], [1.8, 3.0])
        self.assertEqual(editing["max_principal_picture_inactivity_seconds"], 2.5)
        self.assertEqual(
            editing["meaningful_event_types"],
            ["country_reveal", "route_reveal", "marker_reveal", "evidence_reveal",
             "data_reveal", "comparison_reveal", "progress_change", "timeline_change"],
        )


if __name__ == "__main__":
    unittest.main()
