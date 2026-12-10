"""Round 25 (R24-D2): the wave must RELEASE after its window.

The sequencer freezes a window's fn at its end pose after the
window, so the v9 wave held the arm raised indefinitely past its
window (3.6 s in Loop 02 SC06_SH03 -- the tester flagged a "held
wave"). The wave now lowers back to the hang position over 0.7 s
past the window end (same duration as the rise, so the v6 elbow
step budget holds in reverse), damps the sway, and restores the
incoming lean / look / elbow. The fn carries ``_release_after`` so
``_sequence_fns`` advances it into the release tail; fns without
the marker freeze exactly as before. In-window motion (t <=
duration) is unchanged -- the v8/v6 motion pins still apply.
"""
import math
import unittest

from ai_clip_studio.animation.primitives import (
    _WAVE_RELEASE_S,
    standing,
    wave,
)
from ai_clip_studio.animation.character_art import (
    make_character_instance,
)
from ai_clip_studio.product_renderer import _sequence_fns

GY = 900
H = 783


def _char(name="minh", height=H):
    return make_character_instance(name, height=height)


def _stand(c, x=500):
    standing(c, x, GY, facing=1)
    return c


def _hand(c):
    return c.joints()["hand_r"]


class TestWaveRelease(unittest.TestCase):
    def test_release_marker(self):
        c = _stand(_char())
        fn = wave(c, 1.2)
        self.assertEqual(fn._release_after, _WAVE_RELEASE_S)
        self.assertEqual(_WAVE_RELEASE_S, 0.7)

    def test_hand_returns_to_hang_after_window(self):
        c = _stand(_char())
        fn = wave(c, 1.2)
        fn(0.0)
        start = _hand(c)
        fn(1.2)
        raised = _hand(c)
        # Raised well above the hang position at the window end.
        self.assertLess(raised[1], start[1] - 100.0)
        # Mid-release: between raised and hang.
        fn(1.55)
        mid = _hand(c)
        self.assertGreater(mid[1], raised[1] + 20.0)
        self.assertLess(mid[1], start[1] - 20.0)
        # End of the release tail: back at the hang position.
        fn(1.9)
        end = _hand(c)
        self.assertLess(math.hypot(end[0] - start[0],
                                   end[1] - start[1]), 5.0)
        # Settled: further calls hold the hang position.
        fn(3.0)
        settled = _hand(c)
        self.assertLess(math.hypot(settled[0] - start[0],
                                   settled[1] - start[1]), 5.0)

    def test_pose_restored_after_release(self):
        c = _stand(_char())
        # Capture the INCOMING pose before the first wave call: the
        # wave itself sets elbow_r=0.6 even at t=0.
        lean0 = c.pose.get("torso_lean", 0.0)
        look0 = c.pose.get("head_look", 0.0)
        elbow0 = c.pose.get("elbow_r", 0.0)
        fn = wave(c, 1.2)
        fn(0.0)
        fn(1.2)
        self.assertAlmostEqual(c.pose.get("elbow_r"), 0.6)
        fn(1.9)
        self.assertAlmostEqual(c.pose.get("torso_lean"), lean0)
        self.assertAlmostEqual(c.pose.get("head_look"), look0)
        self.assertAlmostEqual(c.pose.get("elbow_r"), elbow0)

    def test_release_elbow_step_budget(self):
        # The 0.7 s release retraces the rise in reverse: the elbow
        # step over rise + release must stay under the v6 70 px
        # budget, same as the rise alone.
        c = _stand(_char())
        fn = wave(c, 1.2)
        prev = None
        worst = 0.0
        for fi in range(int(1.9 * 24) + 1):
            fn(fi / 24.0)
            cur = c.joints()["elbow_r"]
            if prev is not None:
                worst = max(worst, math.hypot(cur[0] - prev[0],
                                              cur[1] - prev[1]))
            prev = cur
        self.assertLess(worst, 70.0,
                        f"wave release elbow swings {worst:.1f}px/frame")


class TestSequencerRelease(unittest.TestCase):
    def test_wave_releases_past_window_in_sequence(self):
        c = _stand(_char())
        wfn = wave(c, 1.2)
        seq = _sequence_fns([(0.0, 1.2, wfn)], [], None)
        seq(0.0)
        start = _hand(c)
        seq(1.2)
        raised = _hand(c)
        self.assertLess(raised[1], start[1] - 100.0)
        # 3.6 s past the window (the R24-D2 hold): the arm is down.
        seq(4.8)
        end = _hand(c)
        self.assertLess(math.hypot(end[0] - start[0],
                                   end[1] - start[1]), 5.0)

    def test_wave_releases_in_gap_before_next_window(self):
        c = _stand(_char())
        wfn = wave(c, 1.2)
        calls = []

        def _next(t):
            calls.append(t)

        seq = _sequence_fns([(0.0, 1.2, wfn), (3.0, 4.0, _next)],
                            [], None)
        seq(0.0)
        start = _hand(c)
        # Mid-gap, past the release tail: the arm is down and the
        # next window has not started.
        seq(2.5)
        end = _hand(c)
        self.assertLess(math.hypot(end[0] - start[0],
                                   end[1] - start[1]), 5.0)
        self.assertEqual(calls, [])
        # The next window takes over at its start.
        seq(3.0)
        self.assertEqual(calls, [0.0])

    def test_unmarked_fn_freezes_unchanged(self):
        # A fn without _release_after keeps the exact old behaviour:
        # frozen at its end pose after the window.
        seen = []

        def _fn(t):
            seen.append(round(t, 3))

        seq = _sequence_fns([(1.0, 2.0, _fn)], [], None)
        seq(0.5)
        seq(1.5)
        seq(2.0)
        seq(5.0)
        self.assertEqual(seen, [0.0, 0.5, 1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
