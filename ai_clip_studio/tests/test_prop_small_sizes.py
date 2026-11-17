"""Small-prop drawing regression tests.

A Round-27 shrink (floor 0.15) drives a generic prop's 76x50
footprint to 11x8 px, whose 2/3 box (7x5 px) is smaller than the
fixed rounded_rectangle radius 8 -- PIL raises ValueError and
killed the Wukong 480p render mid-shot (req_3ce33e500bb4,
shot_044). _draw_prop must never raise at any positive size, and
the radius clamp must be invisible at normal sizes.
"""
import unittest

from PIL import Image, ImageDraw

from ai_clip_studio.product_renderer import (
    _draw_geometry_prop,
    _draw_prop,
    _safe_rounded_rectangle,
    _shrink_scale_at,
)

KINDS = ["wallet", "ticket", "bag", "lock", "generic", "book", "key",
         "cup", "flower", "pen", "envelope", "newspaper", "letter",
         "peach", "raft", "gourd", "furnace", "cloud", "plaque",
         "pill"]


def _blank():
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    return img, ImageDraw.Draw(img)


class TestSmallPropDraws(unittest.TestCase):
    def test_shrink_floor_sizes_do_not_raise(self):
        scale = _shrink_scale_at([(0.0, 1.0)], 2.0)
        self.assertEqual(scale, 0.15)
        for kind in KINDS:
            img, d = _blank()
            _draw_prop(d, 100, 100, kind=kind,
                       w=76.0 * scale, h=50.0 * scale)

    def test_tiny_sizes_do_not_raise(self):
        for kind in KINDS:
            for (w, h) in ((2.0, 2.0), (1.0, 1.0), (5.0, 3.0)):
                img, d = _blank()
                _draw_prop(d, 100, 100, kind=kind, w=w, h=h)

    def test_normal_size_still_draws(self):
        for kind in KINDS:
            img, d = _blank()
            _draw_prop(d, 100, 100, kind=kind, w=76.0, h=50.0)
            self.assertNotEqual(
                img.getpixel((100, 100)), (255, 255, 255),
                f"{kind} drew nothing at normal size")

    def test_geometry_staff_at_shrink_floor(self):
        img, d = _blank()
        _draw_geometry_prop(d, 100, 100, "staff",
                            76.0 * 0.15, 170.0 * 0.15)


class TestSafeRoundedRectangle(unittest.TestCase):
    def test_radius_unchanged_at_normal_size(self):
        seen = {}

        class FakeDraw:
            def rounded_rectangle(self, box, radius, **kw):
                seen["box"] = box
                seen["radius"] = radius

        _safe_rounded_rectangle(FakeDraw(), [0, 0, 100, 60], 8)
        self.assertEqual(seen["radius"], 8)

    def test_radius_clamped_to_small_box(self):
        seen = {}

        class FakeDraw:
            def rounded_rectangle(self, box, radius, **kw):
                seen["radius"] = radius

        _safe_rounded_rectangle(FakeDraw(), [0, 0, 7, 5], 8)
        self.assertAlmostEqual(seen["radius"], 1.5)

    def test_degenerate_box_draws_nothing(self):
        calls = []

        class FakeDraw:
            def rounded_rectangle(self, box, radius, **kw):
                calls.append(box)

        _safe_rounded_rectangle(FakeDraw(), [10, 10, 5, 5], 8)
        _safe_rounded_rectangle(FakeDraw(), [0, 10, 10, 5], 8)
        self.assertEqual(calls, [])

    def test_zero_radius_degrades_to_plain_rectangle(self):
        # Pillow's rounded_rectangle crashes when exactly one box
        # dimension is <= 1 px even at radius 0 (the full_x/full_y
        # corner-join reassigns the radius); the guard must route
        # such boxes to draw.rectangle instead.
        calls = []

        class FakeDraw:
            def rounded_rectangle(self, box, radius, **kw):
                calls.append(("rounded", box))

            def rectangle(self, box, **kw):
                calls.append(("rect", box))

        _safe_rounded_rectangle(FakeDraw(), [0, 0, 10, 0.5], 4)
        _safe_rounded_rectangle(FakeDraw(), [0, 0, 0.5, 10], 4)
        self.assertEqual([c[0] for c in calls], ["rect", "rect"])


if __name__ == "__main__":
    unittest.main()
