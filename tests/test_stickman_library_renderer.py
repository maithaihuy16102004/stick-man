import unittest

from PIL import Image

from engine.stickman_library_renderer import fit_placement, render_stickman, resolve_view


class StickmanLibraryRendererTest(unittest.TestCase):
    def test_action_view_keeps_expression_readable(self):
        self.assertEqual(resolve_view("impact", "back"), "three_quarter")
        self.assertEqual(resolve_view("run", "front"), "profile")
        self.assertEqual(resolve_view("impact", "back", "back"), "back")

    def test_placement_fits_action_safe_frame(self):
        x, y, height = fit_placement(5, 1900, 1200, 1080, 1920)
        self.assertGreater(x, 100)
        self.assertLessEqual(height, round(1920 * .36))
        self.assertLessEqual(y, 1920 * .94)

    def test_real_library_draws_multiple_views(self):
        boxes = []
        for view in ("front", "three_quarter", "profile", "back"):
            canvas = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
            result = render_stickman(canvas, character_id="GENERIC", identity={},
                                     anchor_x=270, anchor_y=850, height_px=420,
                                     action="idle", phase=0, view=view, facing="right",
                                     explicit_view=view)
            boxes.append(result["bbox"])
            self.assertIsNotNone(canvas.getchannel("A").getbbox())
        self.assertGreater(len({tuple(box) for box in boxes}), 1)
