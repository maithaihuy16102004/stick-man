"""Round 25 (R24-D1): the reaction face-floor refit must not drop a
partner that was fully visible in the first fit.

R24's refit for Loop 02 #23 (SC06_SH02) satisfied the R23
fully-in-or-fully-out gate by pushing both An and Ba Tu fully OUT,
turning the two-shot into a Bé Tí solo for +16px of delivered face
(218 -> 234px, still short of the 320px floor). The refit is now
rejected when any other head fully inside the first fit's crop is
not fully inside the refit crop ("dropped_visible_partner"), and
the first fit stands. Heads already out (or straddling) in the
first fit impose no constraint, so the good two-shot refit (R19
job shot 22, covered by the R23 guard tests) still applies.
"""
import tempfile
import unittest

from ai_clip_studio.product_renderer import (
    _box_fully_in,
    _render_shot,
)
from ai_clip_studio.tests.test_cue_coverage_round18 import (
    _delivered_shot,
)

RECT = [400.0, 0.0, 1600.0, 675.0]


def _box(cx, half_w, head_y, foot_y):
    return {"cx": cx, "half_w": half_w,
            "head_y": head_y, "foot_y": foot_y}


class TestBoxFullyIn(unittest.TestCase):
    def test_fully_inside(self):
        self.assertTrue(_box_fully_in(
            _box(587, 134, 19, 537), RECT))

    def test_fully_outside_is_not_in(self):
        self.assertFalse(_box_fully_in(
            _box(230, 168, -32, 553), RECT))  # left
        self.assertFalse(_box_fully_in(
            _box(1800, 100, 19, 537), RECT))  # right
        self.assertFalse(_box_fully_in(
            _box(800, 100, -200, -10), RECT))  # above
        self.assertFalse(_box_fully_in(
            _box(800, 100, 700, 900), RECT))  # below

    def test_straddling_is_not_in(self):
        self.assertFalse(_box_fully_in(
            _box(450, 100, 19, 537), RECT))  # left edge
        self.assertFalse(_box_fully_in(
            _box(800, 100, -50, 300), RECT))  # top edge
        self.assertFalse(_box_fully_in(
            _box(800, 100, 300, 700), RECT))  # bottom edge

    def test_one_px_inside_is_not_in(self):
        # Same 2px inset as _box_in_or_out's "in" branch: a box
        # ending 1px inside the edge is not safely in.
        self.assertFalse(_box_fully_in(
            _box(1599, 100, 19, 537), RECT))


class TestPartnerPreservation(unittest.TestCase):
    def test_shot_23_refit_rejected_partner_dropped(self):
        # R24 delivered this shot as a Bé Tí solo (refit applied,
        # 282.3px model). The refit drops An + Ba Tu, both fully
        # visible in the first fit, so it must be rejected and
        # the wide first fit (scale 1.0) must stand.
        package, shot = _delivered_shot(
            23, job="req_7a5ef702f385")
        with tempfile.TemporaryDirectory(
                dir="/home/hatch/workspace/acceptance_loop/"
                    "r25_probes") as tmp:
            res = _render_shot(
                {"shot": shot, "package": package,
                 "out_dir": tmp, "still_only": True})
        rec = res["reaction_face_floor"]
        self.assertFalse(rec["applied"])
        self.assertEqual(rec["rejected"],
                         "dropped_visible_partner")
        self.assertEqual(rec["dropped"], ["An", "Bà Tư"])
        self.assertEqual(res["crop_anchor"]["scale"], 1.0)


if __name__ == "__main__":
    unittest.main()
