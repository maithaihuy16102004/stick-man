"""Round 22: hanging pots keep_visible.

The kitchen hanging pots hang on the back wall, so the
dressing-rect trim rule (self or any attachment ancestor is
wall trim) excluded them from the dressing loop entirely:
the loop had no knowledge of the pots and could push a head
onto one. The builder flags the pots extra["keep_visible"];
_dressing_rects honours the flag and treats them as protected
dressing.
"""
import tempfile
import unittest
from unittest import mock

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.environment_v2 import build_environment
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import (
    _delivered_shot,
)
from ai_clip_studio.tests.test_night_identity_round17 import (
    TestKitchenAndForest,
)


class TestHangingPotFlag(unittest.TestCase):
    def test_builder_flags_pots_keep_visible(self):
        pkg = build_environment(TestKitchenAndForest.KITCHEN,
                                time_of_day="evening")
        pots = [el for el in pkg["elements"]
                if el["kind"] == "hanging_pot"]
        self.assertEqual(len(pots), 3)
        for el in pots:
            self.assertTrue(el["extra"].get("keep_visible"))
        # Wall trim itself is never flagged.
        trims = [el for el in pkg["elements"]
                 if el["kind"] in ("room_wall", "pilaster", "window")]
        self.assertTrue(trims)
        for el in trims:
            self.assertFalse(el["extra"].get("keep_visible"))


class TestDressingRectsKeepVisible(unittest.TestCase):
    def test_pots_in_rects_on_real_path(self):
        seen = []
        orig = pr._dressing_rects

        def spy(pkg, camera, W, H):
            rects = orig(pkg, camera, W, H)
            seen.extend(rects)
            return rects

        package, shot = _delivered_shot(17, job="req_db6a67ff9ca3")
        with mock.patch.object(pr, "_dressing_rects", spy):
            with tempfile.TemporaryDirectory() as tmp:
                _render_shot({"shot": shot, "package": package,
                              "out_dir": tmp, "still_only": True})
        ids = {r["id"] for r in seen}
        # The rightmost pot (x +2.6) is in this shot's view.
        self.assertIn("hanging_pot_2", ids)
        # Trim stays excluded.
        self.assertNotIn("room_pilaster_1", ids)
        self.assertNotIn("room_win_0", ids)
        self.assertNotIn("room_win_1", ids)
