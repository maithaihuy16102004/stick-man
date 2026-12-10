"""Round 23: stocky bulk is a torso SILHOUETTE property.

The R22 width-scale bump (sturdy 1.15 -> 1.25) moved the
delivered torso by ~2px -- imperceptible next to a 0.34-ratio
head (tester R22). The torso polygon (a filled shape, not a
line) now gets its own bulk multiplier for sturdy/massive
builds (1.5 / 1.7), while limb line thickness stays on the
uniform width_scale rule. A sturdy male torso must measure
at least 1.8x a slim female torso at staging scale, in both
profile and front view.
"""
import unittest

from PIL import Image, ImageDraw

from ai_clip_studio.animation.character_art import (
    draw_character_v4, make_character)


def _torso_width(body_variant, template, height, view):
    ch = make_character(template, name="probe",
                        body_variant=body_variant,
                        height=height, suit="#3366cc")
    img = Image.new("RGB", (900, 1400), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    ch.pose.update({"root_x": 450.0, "root_y": 1000.0})
    draw_character_v4(draw, ch, view=view)
    px = img.load()
    target = (0x33, 0x66, 0xcc)
    best = 0
    for y in range(700, 1050):
        xs = [x for x in range(900) if px[x, y] == target]
        if xs:
            best = max(best, max(xs) - min(xs) + 1)
    return best


class TestStockyBulk(unittest.TestCase):
    def test_sturdy_torso_wider_than_slim(self):
        for view in ("profile", "front"):
            slim = _torso_width("slim", "female", 755, view)
            sturdy = _torso_width("sturdy", "male", 783, view)
            self.assertGreater(
                sturdy, 1.8 * slim,
                f"{view}: sturdy {sturdy}px vs slim {slim}px")

    def test_massive_bulks_more_than_sturdy(self):
        sturdy = _torso_width("sturdy", "male", 783, "front")
        massive = _torso_width("massive", "male", 783, "front")
        self.assertGreater(massive, sturdy)
