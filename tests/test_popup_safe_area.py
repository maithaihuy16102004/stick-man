"""Long scripted titles must stay inside the portrait text safe area."""
import unittest

from PIL import Image

from engine.overlay_engine import kinetic_popup


class PopupSafeAreaTests(unittest.TestCase):
    def test_long_unbroken_title_does_not_touch_screen_edges(self):
        frame = Image.new("RGBA", (720, 1280), (0, 0, 0, 255))
        kinetic_popup(frame, {"text": "W" * 90}, 1.0, 1.0)
        # Scrim is dark; bright pixels in this band are title glyphs.
        for x in list(range(0, 60)) + list(range(660, 720)):
            for y in range(0, 380):
                self.assertLess(max(frame.getpixel((x, y))[:3]), 180,
                                f"title overflow at {x},{y}")


if __name__ == "__main__":
    unittest.main()
