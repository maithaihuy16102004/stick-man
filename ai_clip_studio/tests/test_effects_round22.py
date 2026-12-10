"""Round 22-1: ember persistence -- the round-21 secondary
spray rendered as dots with a 24-frame life, but TWO defects
kept it invisible past ~f34 on delivered frames:

1. The renderer gated ``burst_age_frames`` to the PRIMARY
   12-frame lifetime, so _draw_sparks never saw the secondary
   past burst age 12 -- the persistence window existed only
   in direct canvas tests. The gate now covers delay + 24.
2. The dots rose and drifted out of the burst neighbourhood
   (gravity is far too weak vs vy for them to fall) and
   cooled dark. They now drag (effective time saturates) and
   cool quadratically, so they hover near the contact and
   stay bright.

The primary stream is byte-untouched by both changes.
"""
import math
import unittest

import numpy as np
from PIL import Image, ImageDraw

from ai_clip_studio.environment_v2 import (
    _EMBER_COOL,
    _EMBER_HOT,
    _SPARK_GRAVITY,
    _draw_ember,
    burst_positions,
)

EL = {"center": (0.6, 0.95, -3.2),
      "extra": {"spark_seed": 20261112}}


class TestEmberDrag(unittest.TestCase):
    def _disp(self, age):
        out = []
        for pos, _, _ in burst_positions(EL, age, 0,
                                         secondary=True):
            out.append(math.dist(pos, EL["center"]))
        return out

    def test_secondary_displacement_saturates(self):
        d8 = max(self._disp(8))
        d23 = max(self._disp(23))
        self.assertLess(d23, 0.65)
        self.assertLess(d23 / d8, 1.5)

    def test_secondary_stays_near_contact(self):
        for age in (14, 20, 23):
            for d in self._disp(age):
                self.assertLess(d, 0.65)

    def test_secondary_lifetime_intact(self):
        self.assertEqual(
            len(burst_positions(EL, 23, 0, secondary=True)), 6)
        self.assertEqual(
            burst_positions(EL, 24, 0, secondary=True), [])

    def test_primary_stays_exactly_ballistic(self):
        ox, oy, oz = EL["center"]
        for age in (3, 5, 9, 11):
            for pos, _, (vx, vy, vz) in burst_positions(
                    EL, age, 0, secondary=False):
                self.assertAlmostEqual(pos[0], ox + vx * age)
                self.assertAlmostEqual(
                    pos[1],
                    oy + vy * age - 0.5 * _SPARK_GRAVITY * age * age)
                self.assertAlmostEqual(pos[2], oz + vz * age)


class _StubCamera:
    def project(self, pos, width, height):
        return (50.0, 50.0, 1.0, True)


class TestEmberCooling(unittest.TestCase):
    def _dot(self, age_frac):
        img = Image.new("RGB", (100, 100), (30, 30, 30))
        _draw_ember(ImageDraw.Draw(img), _StubCamera(),
                    (0.0, 0.0, 0.0), age_frac, 100, 100, 4.0)
        return img.getpixel((50, 50)), img.getpixel((52, 50))

    def test_cooling_holds_hot_longer_than_linear(self):
        centre, _ = self._dot(0.75)
        linear_g = int(round(_EMBER_HOT[1] * 0.25
                             + _EMBER_COOL[1] * 0.75))
        self.assertGreater(centre[1], linear_g)

    def test_bright_core_to_age_frac_0_6(self):
        centre, _ = self._dot(0.55)
        self.assertEqual(centre, (255, 240, 200))
        centre, _ = self._dot(0.65)
        self.assertNotEqual(centre, (255, 240, 200))


class TestEmberRenderRound22(unittest.TestCase):
    """Loop 01 #3, delivered render: with the gate fix, ember
    dots render at burst ages 13-29 (frames f32-f46); with
    drag disabled (tau -> infinity == round-21 ballistic)
    the same frames differ by >800 px in the anvil
    neighbourhood -- the dots hover instead of sailing away.
    On round-21 code both renders gate the burst out past
    age 12, so the f36/f38 diffs are exactly 0."""

    @classmethod
    def setUpClass(cls):
        import shutil
        import tempfile
        from pathlib import Path
        from unittest import mock
        import ai_clip_studio.environment_v2 as ev
        import ai_clip_studio.product_renderer as pr
        from ai_clip_studio.product_renderer import _render_shot
        from ai_clip_studio.tests.test_burst_round9 import (
            _delivered_shot)
        package, shot = _delivered_shot(3)
        cls._tmps = []
        caps = {}
        orig_env = pr.render_environment

        def env_spy(pkg, cam, size, **kw):
            caps.setdefault("cam", cam)
            caps.setdefault("pkg", pkg)
            return orig_env(pkg, cam, size, **kw)

        def render(tau):
            tmp = tempfile.mkdtemp(
                dir="/home/hatch/workspace/acceptance_loop")
            cls._tmps.append(tmp)
            with mock.patch.object(pr, "render_environment",
                                   env_spy):
                with mock.patch.object(ev, "_EMBER_DRAG_TAU", tau):
                    res = _render_shot(
                        {"shot": shot, "package": package,
                         "out_dir": tmp, "still_only": False})
            return Path(tmp) / "shot_003", res

        cls.on_dir, res = render(8.0)
        cls.off_dir, _ = render(1e9)
        rect = res["crop_anchor"]["crop_rect"]
        scale = 1920.0 / (rect[2] - rect[0])
        sparks = next(e for e in caps["pkg"]["elements"]
                      if e.get("kind") == "sparks")
        sx, sy, _, _ = caps["cam"].project(sparks["center"],
                                           1920, 1080)
        ssx = (sx - rect[0]) * scale
        ssy = (sy - rect[1]) * scale
        cls.r0, cls.r1 = int(ssy - 260), int(ssy + 40)
        cls.c0, cls.c1 = int(ssx - 160), int(ssx + 160)

    @classmethod
    def tearDownClass(cls):
        import shutil
        for tmp in cls._tmps:
            shutil.rmtree(tmp, ignore_errors=True)

    def _diff_px(self, fi):
        a = np.asarray(Image.open(
            self.on_dir / f"f{fi:04d}.png").convert("RGB")).astype(int)
        b = np.asarray(Image.open(
            self.off_dir / f"f{fi:04d}.png").convert("RGB")).astype(int)
        d = np.abs(a - b).sum(axis=2)
        roi = d[max(0, self.r0):self.r1,
                max(0, self.c0):self.c1]
        return int((roi > 30).sum())

    def test_pre_strike_frames_identical(self):
        self.assertEqual(self._diff_px(6), 0)

    def test_late_ember_frames_differ(self):
        self.assertGreater(self._diff_px(36), 800)
        self.assertGreater(self._diff_px(38), 800)


if __name__ == "__main__":
    unittest.main()
