"""Render smoke tests for the costume-variant art layer: every new
headwear / garment kind draws without crashing, and each kind leaves
its own visible signature (colour or shape) on the frame. Also covers
the three-eye face trait end to end (derivation -> rig -> pixels).
"""
from __future__ import annotations

import unittest

import numpy as np
from PIL import Image, ImageDraw

from ai_clip_studio.animation.character_art import (
    GARMENT_KINDS,
    HEADWEAR_KINDS,
    draw_character_v4,
    make_character,
)
from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.trait_derivation import derive_render_traits

GOLD = "#D4A33D"
RED = "#A92D30"
BLUE = "#2E5FA3"


def _render(**kwargs):
    ch = make_character("male", height=560, **kwargs)
    img = Image.new("RGB", (1000, 1200), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    ch.set_pose(root_x=500, root_y=900, facing=1, thigh_l=0.05,
                thigh_r=-0.05, knee_l=0.1, knee_r=0.1, arm_l=0.05,
                arm_r=0.05, elbow_l=0.15, elbow_r=0.15, bob=0.0,
                torso_lean=0.0)
    ch.hand_target_l = None
    ch.hand_target_r = None
    joints = draw_character_v4(d, ch, expression="neutral",
                               view=kwargs.pop("view", "front"))
    return img, ch, joints


def _count(img, hex_color, box=None):
    arr = np.asarray(img).astype(int)
    if box is not None:
        x0, y0, x1, y1 = box
        arr = arr[y0:y1, x0:x1]
    rgb = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)])
    return int((np.abs(arr - rgb) < 12).all(axis=2).sum())


class TestHeadwearRenders(unittest.TestCase):
    def test_every_headwear_kind_renders(self):
        for kind in HEADWEAR_KINDS:
            with self.subTest(kind=kind):
                img, _, _ = _render(hat=kind, hat_color=GOLD,
                                    costume_trim=RED)
                self.assertIsNotNone(img)

    def test_crown_phoenix_gold_above_head(self):
        img, ch, joints = _render(hat="crown_phoenix", hat_color=GOLD,
                                  costume_trim=RED)
        head_y = int(joints["head"][1])
        gold = _count(img, GOLD, (300, head_y - 220, 700, head_y - 60))
        self.assertGreater(gold, 200,
                           "phoenix crown band/wings must be gold")

    def test_hat_official_wings(self):
        img, ch, joints = _render(hat="hat_official", hat_color="#1A1A1A",
                                  costume_trim=RED)
        head_x, head_y = (int(v) for v in joints["head"])
        # The side wings stick out past the head circle.
        dark = _count(img, "#1A1A1A",
                      (head_x - 200, head_y - 200, head_x + 200,
                       head_y - 80))
        self.assertGreater(dark, 300)

    def test_topknot_knot_above_head(self):
        img, _, joints = _render(hat="topknot", hair_color="#1A1A1A",
                                 costume_trim=GOLD)
        head_y = int(joints["head"][1])
        # The knot centres at hy - 1.08r (r ~ 95px at H=560).
        dark = _count(img, "#1A1A1A", (400, head_y - 160, 600,
                                       head_y - 60))
        self.assertGreater(dark, 100)


class TestGarmentRenders(unittest.TestCase):
    def test_every_garment_kind_renders(self):
        for kind in GARMENT_KINDS:
            with self.subTest(kind=kind):
                img, _, _ = _render(costume=kind, costume_color=GOLD,
                                    costume_trim=RED,
                                    costume_inner=BLUE)
                self.assertIsNotNone(img)

    def test_armor_trim_at_shoulders(self):
        img, _, joints = _render(costume="armor_chainmail",
                                 costume_color=GOLD, costume_trim=RED)
        sh_y = int(joints["shoulder"][1])
        red = _count(img, RED, (350, sh_y - 40, 650, sh_y + 40))
        self.assertGreater(red, 100, "shoulder plates must be trim red")

    def test_robe_skirt_below_hip(self):
        img, _, joints = _render(costume="robe_flowing",
                                 costume_color=BLUE, costume_trim=GOLD)
        hip_y = int(joints["hip"][1])
        blue = _count(img, BLUE, (350, hip_y + 30, 650, hip_y + 130))
        self.assertGreater(blue, 500, "robe skirt must extend below hip")

    def test_kasaya_drape_band(self):
        img, _, joints = _render(costume="robe_kasaya",
                                 costume_color=GOLD, costume_trim=RED,
                                 costume_inner=BLUE)
        sh_y, hip_y = (int(joints["shoulder"][1]),
                       int(joints["hip"][1]))
        blue = _count(img, BLUE, (350, sh_y, 650, hip_y))
        self.assertGreater(blue, 200, "kasaya drape band must be inner blue")

    def test_sash_diagonal_band(self):
        img, _, joints = _render(costume="sash_only", suit="#A66A32",
                                 sash_color=RED)
        sh_y, hip_y = (int(joints["shoulder"][1]),
                       int(joints["hip"][1]))
        red = _count(img, RED, (350, sh_y, 650, hip_y))
        self.assertGreater(red, 200, "sash band must cross the torso")

    def test_belt_band(self):
        img, _, joints = _render(costume="robe_simple",
                                 costume_color=BLUE, belt_color=RED)
        hip_y = int(joints["hip"][1])
        red = _count(img, RED, (350, hip_y - 30, 650, hip_y + 30))
        self.assertGreater(red, 100, "belt band must sit at the waist")

    def test_weathered_armor_dulled(self):
        plain, _, _ = _render(costume="armor_chainmail",
                              costume_color=GOLD)
        aged, _, joints = _render(costume="armor_chainmail",
                                  costume_color=GOLD, weathered=True)
        sh_y, hip_y = (int(joints["shoulder"][1]),
                       int(joints["hip"][1]))
        gold_plain = _count(plain, GOLD, (350, sh_y, 650, hip_y))
        gold_aged = _count(aged, GOLD, (350, sh_y, 650, hip_y))
        self.assertGreater(gold_plain, 200)
        self.assertLess(gold_aged, gold_plain // 2,
                        "weathered armour must not keep the bright gold")

    def test_unknown_costume_falls_back_to_suit(self):
        img, ch, joints = _render(costume="not_a_kind", suit=BLUE)
        sh_y, hip_y = (int(joints["shoulder"][1]),
                       int(joints["hip"][1]))
        blue = _count(img, BLUE, (350, sh_y, 650, hip_y))
        self.assertGreater(blue, 200)


class TestShoesAndEyes(unittest.TestCase):
    def test_cloud_shoes_colored_with_hook(self):
        img, _, joints = _render(shoes="shoes_cloud",
                                 shoes_color=GOLD)
        foot_y = max(int(joints["foot_l"][1]), int(joints["foot_r"][1]))
        gold = _count(img, GOLD, (350, foot_y - 60, 650, foot_y + 20))
        self.assertGreater(gold, 100, "cloud shoes must be gold")

    def test_unknown_shoes_rejected(self):
        with self.assertRaises(ValueError):
            Stickman(shoes="sneakers")

    def test_three_eye_derivation(self):
        traits = derive_render_traits(
            "Erlang", "deity", "", "", [],
            "", fields={"EYES": "Three eyes; the third eye on the "
                               "forehead, always drawn"})
        self.assertEqual(traits["eye_count"], 3)

    def test_three_eye_pixels_on_forehead(self):
        two, _, j2 = _render(eye_count=2)
        three, _, j3 = _render(eye_count=3)
        head_x, head_y = (int(v) for v in j3["head"])
        # Forehead band: the third eye centres at eye_y - 0.58r
        # (eye_y is ~head_y, r ~ 95px at H=560). Count dark pixels
        # by luminance: the ink is dark navy, not a fixed hex.
        # Brow pixels fall in both renders and cancel.
        band = (head_x - 30, head_y - 75, head_x + 30, head_y - 35)
        x0, y0, x1, y1 = band
        dark_two = int((np.asarray(two).astype(int)[y0:y1, x0:x1]
                        .sum(axis=2) < 150).sum())
        dark_three = int((np.asarray(three).astype(int)[y0:y1, x0:x1]
                          .sum(axis=2) < 150).sum())
        self.assertGreater(dark_three, dark_two + 50,
                           "third eye must add ink on the forehead")


if __name__ == "__main__":
    unittest.main()
