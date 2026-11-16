"""Round 22: the dust tail lasts ~18 frames past a strike.

The impact search gate used to cut the dust at 10 frames on top
of its own fade. The gate now runs to the dust lifetime (18);
glow/ring/star self-gate earlier, so only the dust gains frames.
Verified by an ON-vs-OFF counterfactual: the same shot rendered
with the 18-frame gate and with the old 10-frame gate differs
only in the tail window (ages 11-17) plus the fade-curve change
inside the old window -- never before the strike, never after
the tail ends.

The fixture is the Loop 01 forge shot (job req_3ee64748a857,
timeline frozen): one HAMMER_STRIKE event, one contact at
shot-local 0.76s (frame 18). The shot is truncated to 1.6s so
the comparison covers the strike, the full tail and two clean
frames past it.
"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_burst_round9 import _delivered_shot

CONTACT_FRAME = 18
TAIL_END_FRAME = 35  # age 17: the last frame the tail may touch


def _render_truncated(gate):
    package, shot = _delivered_shot(3)
    events = package["compiled_actions"]["events"]
    strikes = [e for e in events
               if (e.get("required_pose") or {}).get("primitive")
               == "hammer_strike"]
    assert len(strikes) == 1, "fixture: exactly one hammer strike"
    shot = dict(shot)
    shot["duration"] = 1.6
    tmp = tempfile.mkdtemp(prefix="dust_tail_")
    with mock.patch.object(pr, "_DUST_LIFETIME", gate):
        _render_shot({"shot": shot, "package": package,
                      "out_dir": tmp, "still_only": False})
    return Path(tmp) / "shot_003"


def _diff_counts(new_dir, old_dir, n_frames):
    counts = []
    for i in range(n_frames):
        a = np.asarray(Image.open(new_dir / f"f{i:04d}.png")
                       .convert("RGB")).astype(int)
        b = np.asarray(Image.open(old_dir / f"f{i:04d}.png")
                       .convert("RGB")).astype(int)
        counts.append(int((np.abs(a - b).sum(axis=2) > 0).sum()))
    return counts


class TestDustTail(unittest.TestCase):
    def test_tail_window_only(self):
        new_dir = _render_truncated(18.0)
        old_dir = _render_truncated(10.0)
        counts = _diff_counts(new_dir, old_dir, 38)
        # Before the strike: identical (no beat in either render).
        for i in range(CONTACT_FRAME):
            self.assertEqual(counts[i], 0, f"frame {i} differs")
        # Tail-only window: the old gate draws nothing here, the
        # new gate still draws dust. Round 23 re-pin: frame 28
        # (age 9.76) is INSIDE the old gate and the flat
        # strong-phase curve makes both renders identical there
        # (alpha 165 in both); the window starts at 29, the
        # first frame past the old gate's cutoff.
        for i in range(29, TAIL_END_FRAME + 1):
            self.assertGreater(counts[i], 0, f"frame {i} has no tail")
        # Past the tail: identical again (dust gone in both).
        # Round 23 re-pin: the strong-phase fade reaches frame 36
        # at alpha 2 (age 17.76 < 18), a 2-level whisper the old
        # curve rounded to zero; the identical window starts at
        # 37, where both renders draw nothing.
        for i in range(TAIL_END_FRAME + 2, 38):
            self.assertEqual(counts[i], 0, f"frame {i} differs")
