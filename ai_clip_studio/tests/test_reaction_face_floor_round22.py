"""Round 22: reaction face-size floor.

A reaction shot frames ALL names as subjects, so a wide group
pulls the crop back until the lead face is small (Loop 02 #22).
When the fitted lead face is below the floor, the shot refits
with the lead alone as the subject (others become safe_frame
others) and keeps the refit only when it enlarges the lead face.
Values below are measured in the _delivered_shot helper, which
stages differently from delivered frames: the tests assert
relations and the helper-measured record, never delivered
pixels.
"""
import tempfile
import unittest
from unittest import mock

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot
from ai_clip_studio.tests.test_nod_quantize_round16 import _delivered_shots


def _still(package, shot):
    with tempfile.TemporaryDirectory() as tmp:
        return _render_shot({"shot": shot, "package": package,
                             "out_dir": tmp, "still_only": True})


class TestReactionFaceFloor(unittest.TestCase):
    def test_22_refit_enlarges_lead_face(self):
        package, shot = _delivered_shot(22, job="req_db6a67ff9ca3")
        res = _still(package, shot)
        rec = res["reaction_face_floor"]
        self.assertEqual(rec["lead"], "Bé Tí")
        self.assertTrue(rec["applied"])
        self.assertGreater(rec["face_px_after"], rec["face_px_before"])
        self.assertGreaterEqual(rec["face_px_after"], 240.0)

    def test_floor_disabled_keeps_wide_fit(self):
        package, shot = _delivered_shot(22, job="req_db6a67ff9ca3")
        with mock.patch.object(pr, "_REACTION_FACE_FLOOR_PX", 0.0):
            res = _still(package, shot)
        rec = res["reaction_face_floor"]
        self.assertFalse(rec["applied"])
        self.assertNotIn("face_px_after", rec)
        self.assertEqual(res["crop_anchor"]["scale"], 1.0)

    def test_floor_enabled_beats_disabled_scale(self):
        package, shot = _delivered_shot(22, job="req_db6a67ff9ca3")
        res = _still(package, shot)
        self.assertEqual(res["crop_anchor"]["scale"], 1.6)

    def test_narrow_reactions_untouched(self):
        package, shots = _delivered_shots()
        # #13: below the floor but the refit cannot enlarge the
        # face, so the guard keeps the first fit. #14: the floor
        # is already met, so no refit is attempted.
        for idx, lead in ((13, "Bé Nam"), (14, "Linh")):
            with self.subTest(shot=idx):
                res = _still(package, shots[idx])
                rec = res["reaction_face_floor"]
                self.assertEqual(rec["lead"], lead)
                self.assertFalse(rec["applied"])

    def test_non_reaction_has_no_record(self):
        package, shot = _delivered_shot(17, job="req_db6a67ff9ca3")
        res = _still(package, shot)
        self.assertIsNone(res["reaction_face_floor"])
