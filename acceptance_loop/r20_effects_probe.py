"""Probe R20-3b/3c on Loop 01 #3: localized ring / speed-line /
smoke measurements from the real render."""
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.animation.primitives import (
    hammer_cycles, hammer_strike_times)
from ai_clip_studio.tests.test_burst_round9 import _delivered_shot

package, shot = _delivered_shot(3)
caps = {}
orig = pr.render_environment


def spy(pkg, cam, size, **kw):
    caps.setdefault("cam", cam)
    caps.setdefault("pkg", pkg)
    return orig(pkg, cam, size, **kw)


with tempfile.TemporaryDirectory() as tmp:
    with mock.patch.object(pr, "render_environment", spy):
        res = pr._render_shot({"shot": shot, "package": package,
                               "out_dir": tmp, "still_only": False})
    out = Path(tmp) / "shot_003"
    cam = caps["cam"]
    rect = res["crop_anchor"]["crop_rect"]
    scale = 1920.0 / (rect[2] - rect[0])
    print("crop:", rect, "display scale:", round(scale, 3))
    sparks = next(e for e in caps["pkg"]["elements"]
                  if e.get("kind") == "sparks")
    sx, sy, _, _ = cam.project(sparks["center"], 1920, 1080)
    ssx, ssy = (sx - rect[0]) * scale, (sy - rect[1]) * scale
    print("sparks staging:", (round(sx), round(sy)),
          "screen:", (round(ssx), round(ssy)))
    # Strike moments: HAMMER_STRIKE events clipped to this shot.
    t0 = float(shot["start_sec"])
    moments = []
    for e in package["compiled_actions"]["events"]:
        if e.get("action_type") == "HAMMER_STRIKE" and \
                e.get("directive_shot_id") == shot.get("directive_shot_id"):
            dur = float(e["end_time"]) - float(e["start_time"])
            for rel in hammer_strike_times(dur, hammer_cycles(dur)):
                moments.append(float(e["start_time"]) + rel - t0)
    print("strike moments (shot-local s):",
          [round(m, 3) for m in moments],
          "frames:", [round(m * 24) for m in moments])
    frames = sorted(out.glob("f*.png"))
    print("n frames:", len(frames))
    H, W = 1080, 1920
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt((xx - ssx) ** 2 + ((yy - ssy) / 0.62) ** 2)
    ring_band = (dist >= 10) & (dist <= 48)
    corridor = np.zeros((H, W), bool)
    corridor[int(max(0, ssy - 320)):int(ssy) + 10,
             int(max(0, ssx - 120)):int(ssx) + 120] = True
    for fi in range(len(frames)):
        a = np.asarray(Image.open(
            out / f"f{fi:04d}.png").convert("RGB")).astype(int)
        white = (a[:, :, 0] > 245) & (a[:, :, 1] > 240) \
            & (a[:, :, 2] > 220)
        ring = int((white & ring_band).sum())
        pale = (a[:, :, 0] > 240) & (a[:, :, 1] > 235) \
            & (a[:, :, 2] > 210)
        corr = int((pale & corridor & ~ring_band).sum())
        print(f"f{fi:02d} ring={ring:5d} corridor={corr:5d}")
