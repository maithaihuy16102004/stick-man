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


if __name__ == "__main__":
    unittest.main()
