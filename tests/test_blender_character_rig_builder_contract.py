import unittest
from pathlib import Path


class BlenderCharacterRigBuilderContractTest(unittest.TestCase):
    def test_builder_keeps_review_gate_and_has_no_episode_names(self):
        source = Path("engine/blender_character_rig_builder.py").read_text(encoding="utf-8")
        self.assertIn('"NEEDS_REVIEW"', source)
        self.assertIn('production_eligible"] = False', source)
        self.assertNotIn("EP_056", source)
        self.assertNotIn("char_hitler", source)


if __name__ == "__main__":
    unittest.main()
