import unittest

from engine.intelligent_director import _prompt


class GeoGlobeTalesDirectionPolicyTest(unittest.TestCase):
    def test_prompt_preserves_map_continuity_and_script_duration(self):
        prompt = _prompt("VOICE: Một tuyến đường được vẽ trên bản đồ.", 12.0)
        self.assertIn("same geographic map", prompt)
        self.assertIn("Do not change the authored duration", prompt)
        self.assertIn("Do not add a sound cue at a fixed interval", prompt)
        self.assertIn("question that challenges an assumption", prompt)
        self.assertIn("like/subscribe CTA unless the script explicitly requests one", prompt)
        self.assertIn("Never stretch or trim", prompt)


if __name__ == "__main__":
    unittest.main()
