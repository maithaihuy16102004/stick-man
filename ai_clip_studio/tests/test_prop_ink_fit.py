"""Tests for _prop_ink_fit (inscription fit, CYCLE_12).

The inscription paste scales to the prop's VISIBLE shape, measured
by rendering the kind once and reading the ink bbox. These tests
pin the measured fractions for representative kinds and the
graceful fallbacks.
"""

import unittest

from ai_clip_studio.product_renderer import _prop_ink_fit
from ai_clip_studio.prop_system import geometry_footprint


class PropInkFitTest(unittest.TestCase):
    def test_book_fills_box(self):
        w, h = geometry_footprint("book")
        frac_w, cx, cy = _prop_ink_fit("book", w, h)
        self.assertGreater(frac_w, 0.9)
        self.assertLessEqual(frac_w, 1.1)
        self.assertAlmostEqual(cx, 0.5, delta=0.08)
        self.assertAlmostEqual(cy, 0.5, delta=0.08)

    def test_staff_is_narrow(self):
        w, h = geometry_footprint("staff")
        frac_w, cx, cy = _prop_ink_fit("staff", w, h)
        self.assertLess(frac_w, 0.25)
        self.assertGreater(frac_w, 0.0)
        self.assertAlmostEqual(cx, 0.5, delta=0.08)

    def test_generic_partial_fill(self):
        w, h = geometry_footprint("generic")
        frac_w, cx, cy = _prop_ink_fit("generic", w, h)
        self.assertGreater(frac_w, 0.3)
        self.assertLessEqual(frac_w, 1.1)
        self.assertAlmostEqual(cx, 0.5, delta=0.08)

    def test_unknown_kind_falls_back_without_crash(self):
        frac_w, cx, cy = _prop_ink_fit("not_a_real_kind", 76.0, 50.0)
        self.assertGreater(frac_w, 0.0)
        self.assertLessEqual(frac_w, 1.1)
        self.assertGreaterEqual(cx, 0.0)
        self.assertLessEqual(cx, 1.0)

    def test_degenerate_size_does_not_crash(self):
        frac_w, cx, cy = _prop_ink_fit("book", 0.5, 0.5)
        self.assertGreater(frac_w, 0.0)
        self.assertLessEqual(frac_w, 1.1)


if __name__ == "__main__":
    unittest.main()
