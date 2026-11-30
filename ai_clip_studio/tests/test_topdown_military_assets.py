import unittest

from ai_clip_studio.topdown_military_assets import TOPDOWN_DESIGNS, render_topdown_asset


class TestTopdownMilitaryAssets(unittest.TestCase):
    def test_all_registered_designs_render_transparent_detailed_assets(self):
        signatures = set()
        for kind, expected_design in TOPDOWN_DESIGNS.items():
            image, design = render_topdown_asset(kind, 240, animation_phase=.25)
            self.assertEqual(design, expected_design)
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.width, 240)
            alpha = image.getchannel("A")
            self.assertEqual(alpha.getextrema()[0], 0)
            self.assertGreater(alpha.getbbox()[2] - alpha.getbbox()[0], 150)
            signatures.add(image.tobytes())
        self.assertEqual(len(signatures), len(TOPDOWN_DESIGNS))

    def test_helicopter_rotor_changes_with_animation_phase(self):
        first, _ = render_topdown_asset("helicopter", 260, animation_phase=0)
        second, _ = render_topdown_asset("helicopter", 260, animation_phase=.125)
        self.assertNotEqual(first.tobytes(), second.tobytes())

    def test_unknown_kind_fails_loudly(self):
        with self.assertRaisesRegex(ValueError, "no top-down military design"):
            render_topdown_asset("unknown", 200)


if __name__ == "__main__":
    unittest.main()
