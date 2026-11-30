import unittest
from engine.character_surface import surface_depth


class SurfaceTest(unittest.TestCase):
    def test_center_and_profile(self):
        self.assertAlmostEqual(surface_depth(0, 0, (1, 2, 1)), 2.002)
        self.assertAlmostEqual(surface_depth(1, 0, (1, 2, 1)), .002)
        self.assertLess(surface_depth(.5, .5, (1, 2, 1)), surface_depth(0, 0, (1, 2, 1)))

    def test_invalid_anchor_fails(self):
        for x in (2, float('nan')):
            with self.assertRaises(ValueError):
                surface_depth(x, 0, (1, 1, 1))
