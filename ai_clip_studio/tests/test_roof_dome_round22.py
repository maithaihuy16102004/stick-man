"""Round 22: the Mediterranean dome reads as a roof dome, not a
floating teal oval (Loop 02 #12 night sky).

_draw_dome_blob draws a complete ellipse + highlight; the lower
half showed against the sky and read as a balloon. A roof dome
is the ellipse clipped at a base chord set by the builder.
Coal/boulder keep the heap draw.
"""
import unittest

from PIL import Image, ImageDraw

from ai_clip_studio.environment_v2 import (
    _draw_dome_blob,
    _draw_roof_dome,
    build_environment,
)
from ai_clip_studio.tests.test_environment_v2 import TRAITS

BG = (10, 10, 40)
DOME = (52, 98, 168)
OUTLINE = (30, 58, 100)


def _canvas(fn, **kw):
    img = Image.new("RGB", (400, 300), BG)
    draw = ImageDraw.Draw(img)
    fn(draw, 200.0, 150.0, 96.0, 60.0, DOME, OUTLINE, **kw)
    return img.load()


class TestRoofDomeDraw(unittest.TestCase):
    def test_no_fill_below_chord(self):
        px = _canvas(_draw_roof_dome, base_frac=0.68)
        # Chord at y = 150 + 0.68*60 = 190.8; well below it the
        # canvas stays background.
        self.assertEqual(px[200, 230], BG)
        self.assertEqual(px[120, 230], BG)
        # Just above the chord at the centre the dome is filled
        # (the highlight cap ends at y ~147).
        self.assertEqual(px[200, 185], DOME)

    def test_half_dome_default(self):
        px = _canvas(_draw_roof_dome)
        self.assertEqual(px[200, 160], BG)
        # Inside the upper half, clear of the highlight cap.
        self.assertEqual(px[235, 130], DOME)

    def test_heap_draw_unchanged(self):
        # Coal/boulder keep the full ellipse: fill below centre.
        px = _canvas(_draw_dome_blob)
        self.assertEqual(px[200, 185], DOME)


class TestIslandDomeFlag(unittest.TestCase):
    def test_builder_sets_base_frac(self):
        pkg = build_environment(TRAITS["MEDITERRANEAN_ISLAND"],
                                time_of_day="night")
        domes = [el for el in pkg["elements"] if el["kind"] == "dome"]
        self.assertEqual(len(domes), 1)
        self.assertEqual(domes[0]["extra"].get("base_frac"), 0.68)
