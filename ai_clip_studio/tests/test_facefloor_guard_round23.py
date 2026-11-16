"""Round 23 (R22-D1): the reaction face-floor refit must respect
fully-in-or-fully-out for non-lead heads.

R22's keep-guard checked only lead enlargement, so Loop 02 #25
shipped a refit that half-cut Bé Tí's head at the right edge on
all 72 delivered frames. The guard now rejects the refit when
any other (walk-path-widened) head box straddles the refit crop
rect, and the first fit stands. The containment test is BARE
(see _box_in_or_out): safe_frame's _other_status adds
composition margins that flag a fully visible head near the top
edge as partial (Loop 02 #22's Bà Tư), which would reject the
good two-shot refit too.
"""
import tempfile
import unittest

from ai_clip_studio.product_renderer import (
    _box_in_or_out,
    _render_shot,
)
from ai_clip_studio.tests.test_cue_coverage_round18 import (
    _delivered_shot,
)

RECT = [400.0, 0.0, 1600.0, 675.0]


def _box(cx, half_w, head_y, foot_y):
    return {"cx": cx, "half_w": half_w,
            "head_y": head_y, "foot_y": foot_y}


class TestBoxInOrOut(unittest.TestCase):
    def test_fully_inside(self):
        self.assertTrue(_box_in_or_out(
            _box(587, 134, 19, 537), RECT))

    def test_fully_outside_each_side(self):
        self.assertTrue(_box_in_or_out(
            _box(230, 168, -32, 553), RECT))  # left
        self.assertTrue(_box_in_or_out(
            _box(1800, 100, 19, 537), RECT))  # right
        self.assertTrue(_box_in_or_out(
            _box(800, 100, -200, -10), RECT))  # above
        self.assertTrue(_box_in_or_out(
            _box(800, 100, 700, 900), RECT))  # below

    def test_straddling_each_edge(self):
        self.assertFalse(_box_in_or_out(
            _box(1314, 144, -15, 556),
            [551.0, 0.0, 1289.0, 415.0]))  # right (#25)
        self.assertFalse(_box_in_or_out(
            _box(450, 100, 19, 537), RECT))  # left
        self.assertFalse(_box_in_or_out(
            _box(800, 100, -50, 300), RECT))  # top
        self.assertFalse(_box_in_or_out(
            _box(800, 100, 300, 700), RECT))  # bottom

    def test_one_px_inside_fails_safe(self):
        # A box ending 1px inside the edge is not safely in.
        self.assertFalse(_box_in_or_out(
            _box(1599, 100, 19, 537), RECT))


class TestRefitGuard(unittest.TestCase):
    def _still_report(self, index):
        package, shot = _delivered_shot(
            index, job="req_db6a67ff9ca3")
        with tempfile.TemporaryDirectory() as tmp:
            return _render_shot(
                {"shot": shot, "package": package,
                 "out_dir": tmp, "still_only": True})

    def test_shot_25_refit_rejected(self):
        res = self._still_report(25)
        rec = res["reaction_face_floor"]
        self.assertFalse(rec["applied"])
        self.assertEqual(rec["rejected"], "partial_other_heads")
        self.assertTrue(rec["clipped"])
        self.assertEqual(res["crop_anchor"]["scale"], 1.0)

    def test_shot_22_refit_kept(self):
        res = self._still_report(22)
        rec = res["reaction_face_floor"]
        self.assertTrue(rec["applied"])
        self.assertGreater(rec["face_px_after"],
                           rec["face_px_before"])
        self.assertEqual(res["crop_anchor"]["scale"], 1.6)
