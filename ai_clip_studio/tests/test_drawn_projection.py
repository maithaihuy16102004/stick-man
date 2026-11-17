"""Drawn-space projection: project_drawn_point + the head_drawn joint.

Framing math must test the head where the circle is PAINTED. The
elevation/squash projection moves the drawn head away from the rig
joint (at 32 deg elevation, ~70 px for a 704 px figure); a guard
testing rig-space discs believed shot-44 heads were clear while
the painted chins were cut by the crop edge (job
req_9e34a777e4a2).
"""
import math
import unittest

from PIL import Image, ImageDraw

from ai_clip_studio.animation.character_art import (
    STYLE_LOCK, draw_character_v4, make_character,
    project_drawn_point,
)


def _hex(rgb):
    if isinstance(rgb, str):
        rgb = rgb.lstrip("#")
        return tuple(int(rgb[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(rgb)


class TestProjectDrawnPoint(unittest.TestCase):
    def test_identity_at_zero_elevation_profile_no_squash(self):
        pt = project_drawn_point(
            (100.0, 200.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=0.0, view="profile", squash=0.0)
        self.assertEqual(pt, (100.0, 200.0))

    def test_elevation_drops_toward_ground_line(self):
        # 32 deg: cos = 0.848; a point 600 above the ground line
        # drops to 600 * 0.848 above it.
        pt = project_drawn_point(
            (100.0, 300.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=32.0, view="profile", squash=0.0)
        self.assertAlmostEqual(pt[0], 100.0)
        self.assertAlmostEqual(pt[1], 900.0 - 600.0 * math.cos(
            math.radians(32.0)), places=6)

    def test_ground_line_point_unchanged(self):
        pt = project_drawn_point(
            (100.0, 900.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=32.0, view="profile", squash=0.2)
        self.assertEqual(pt, (100.0, 900.0))

    def test_three_quarter_compresses_x_toward_hip(self):
        pt = project_drawn_point(
            (200.0, 300.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=0.0, view="three_quarter", squash=0.0)
        self.assertAlmostEqual(pt[0], 180.0)
        self.assertAlmostEqual(pt[1], 300.0)

    def test_squash_compresses_and_widens(self):
        pt = project_drawn_point(
            (200.0, 300.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=0.0, view="profile", squash=0.2)
        self.assertAlmostEqual(pt[0], 100.0 + 100.0 * 1.12)
        self.assertAlmostEqual(pt[1], 900.0 - 600.0 * 0.8)

    def test_squash_clamped(self):
        lo = project_drawn_point(
            (100.0, 300.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=0.0, view="profile", squash=9.0)
        hi = project_drawn_point(
            (100.0, 300.0), hip=(100.0, 500.0), ground_ref=900.0,
            elevation_deg=0.0, view="profile", squash=0.35)
        self.assertEqual(lo, hi)


class TestHeadDrawnJoint(unittest.TestCase):
    def _draw(self, view, elev, sq):
        ch = make_character(template="male", H=704.0)
        ch.pose["root_x"] = 960.0
        ch.pose["root_y"] = 900.0
        if sq:
            ch.pose["squash"] = sq
        img = Image.new("RGB", (1920, 1080), (135, 180, 220))
        d = ImageDraw.Draw(img)
        joints = draw_character_v4(d, ch, view=view,
                                   elevation_deg=elev)
        return img, ch, joints

    def test_head_drawn_matches_projection(self):
        for view, elev, sq in (
                ("profile", 32.0, 0.0),
                ("three_quarter", 32.0, 0.2),
                ("profile", 9.5, 0.0),
                ("front", 32.0, -0.1),
                ("profile", 0.0, 0.0)):
            _, ch, joints = self._draw(view, elev, sq)
            self.assertIn("head_drawn", joints)
            ground_ref = max(joints["foot_l"][1],
                             joints["foot_r"][1])
            # Front view adjusts the head x before projecting;
            # replicate the adjustment the draw applies.
            head = joints["head"]
            if view == "front":
                head = (joints["hip"][0] + float(
                    ch.pose.get("head_sway_x", 0.0) or 0.0),
                    head[1])
            expected = project_drawn_point(
                head, hip=joints["hip"], ground_ref=ground_ref,
                elevation_deg=elev, view=view, squash=sq)
            self.assertAlmostEqual(joints["head_drawn"][0],
                                   expected[0], places=6)
            self.assertAlmostEqual(joints["head_drawn"][1],
                                   expected[1], places=6)

    def test_head_drawn_matches_painted_circle(self):
        # The painted face pixels' bounding-box centre sits on
        # head_drawn (the ink outline insets the fill from the
        # disc edge on all sides), far below the rig joint's
        # centre at 32 deg elevation.
        img, ch, joints = self._draw("profile", 32.0, 0.0)
        face = _hex(STYLE_LOCK["face_fill"])
        px = img.load()
        r = float(ch.head_r)
        ys = []
        for y in range(img.height):
            for x in range(img.width):
                if px[x, y] == face:
                    ys.append(y)
        self.assertTrue(ys, "no face pixels painted")
        centre = (min(ys) + max(ys)) / 2.0
        self.assertLess(abs(centre - joints["head_drawn"][1]),
                        0.1 * r)
        self.assertGreater(abs(centre - joints["head"][1]), 40.0)

    def test_rig_map_untouched(self):
        _, _, joints = self._draw("profile", 32.0, 0.0)
        # The rig head joint is unchanged by the draw; only the
        # extra head_drawn key carries the projection.
        self.assertAlmostEqual(joints["head"][1], 675.4, places=1)
        self.assertGreater(joints["head_drawn"][1],
                           joints["head"][1] + 50.0)


if __name__ == "__main__":
    unittest.main()
