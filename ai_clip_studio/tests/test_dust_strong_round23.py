"""Round 23: the impact dust holds a STRONG phase for 10+ frames.

The R22 fade fell below half strength after ~6 frames, so the
tail read as faint haze (tester R22). The R23 curve holds full
alpha (165) for ages 0-10, then fades to zero at the lifetime
end. Verified on rendered frames: the dust-only deviation
(ON-vs-OFF mean absolute difference over differing pixels)
stays strong (mean >= 40) from age 1 through age 15 -- 15
frames -- then fades (ages 16-17 below age 15) and is gone by
frame 37. The OFF render (gate 0) draws no beat at all, so the
deviation in the pure-dust window (age >= 8, glow/ring/star
self-gated) is dust alone; ages 1-7 carry glow too, but the
dust is at full alpha there by construction and the composite
deviation stays high.

Fixture: the Loop 01 forge shot (job req_3ee64748a857,
timeline frozen), one HAMMER_STRIKE, contact at shot-local
0.76s (frame 18), truncated to 1.6s -- the R22 fixture.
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


def _render_truncated(gate):
    package, shot = _delivered_shot(3)
    shot = dict(shot)
    shot["duration"] = 1.6
    tmp = tempfile.mkdtemp(prefix="dust_strong_")
    with mock.patch.object(pr, "_DUST_LIFETIME", gate):
        _render_shot({"shot": shot, "package": package,
                      "out_dir": tmp, "still_only": False})
    return Path(tmp) / "shot_003"


def _mean_deviations(on_dir, off_dir, n_frames):
    devs = []
    for i in range(n_frames):
        a = np.asarray(Image.open(on_dir / f"f{i:04d}.png")
                       .convert("RGB")).astype(int)
        b = np.asarray(Image.open(off_dir / f"f{i:04d}.png")
                       .convert("RGB")).astype(int)
        d = np.abs(a - b).sum(axis=2)
        m = d > 0
        devs.append(float(d[m].mean()) if m.any() else 0.0)
    return devs


class TestDustStrongPhase(unittest.TestCase):
    def test_strong_phase_ten_plus_frames(self):
        on_dir = _render_truncated(18.0)
        off_dir = _render_truncated(0.0)
        devs = _mean_deviations(on_dir, off_dir, 38)
        # Ages 1-15: strong dust in every frame (15 frames).
        for age in range(1, 16):
            self.assertGreaterEqual(
                devs[CONTACT_FRAME + age], 40.0,
                f"age {age} dust too faint: {devs[CONTACT_FRAME + age]}")
        # The tail fades after the strong phase...
        self.assertLess(devs[CONTACT_FRAME + 17],
                        devs[CONTACT_FRAME + 15])
        # ...and is gone by frame 37.
        self.assertEqual(devs[37], 0.0)
