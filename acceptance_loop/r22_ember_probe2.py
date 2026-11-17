"""R22-1 probe v2: drag ON vs drag OFF (tau -> inf == R21
ballistic) renders of the SAME helper shot. The diff isolates
the drag effect: dots that hover near the contact in the ON
render but sail away in the OFF render. Control: f06 (pre-
strike) must diff ~0.
"""
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, "/home/hatch/workspace/agent")
import ai_clip_studio.product_renderer as pr
import ai_clip_studio.environment_v2 as ev
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_burst_round9 import _delivered_shot

package, shot = _delivered_shot(3)
caps = {}
orig_env = pr.render_environment

def env_spy(pkg, cam, size, **kw):
    caps.setdefault("cam", cam)
    caps.setdefault("pkg", pkg)
    return orig_env(pkg, cam, size, **kw)

def render(tau):
    tmp = tempfile.mkdtemp(prefix="r22_drag_")
    with mock.patch.object(pr, "render_environment", env_spy):
        with mock.patch.object(ev, "_EMBER_DRAG_TAU", tau):
            res = _render_shot({"shot": shot, "package": package,
                                "out_dir": tmp, "still_only": False})
    return Path(tmp) / "shot_003", res

on_dir, res = render(8.0)
rect = res["crop_anchor"]["crop_rect"]
scale = 1920.0 / (rect[2] - rect[0])
sparks = next(e for e in caps["pkg"]["elements"]
              if e.get("kind") == "sparks")
sx, sy, _, _ = caps["cam"].project(sparks["center"], 1920, 1080)
ssx = (sx - rect[0]) * scale
ssy = (sy - rect[1]) * scale
off_dir, _ = render(1e9)
print(f"contact delivered=({ssx:.1f},{ssy:.1f})")
r0, r1 = int(ssy - 260), int(ssy + 40)
c0, c1 = int(ssx - 160), int(ssx + 160)

def load(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(int)

for fi in (6, 28, 32, 36, 38, 42, 46):
    a = load(on_dir / f"f{fi:04d}.png")
    b = load(off_dir / f"f{fi:04d}.png")
    d = np.abs(a - b).sum(axis=2)
    roi = d[max(0, r0):r1, max(0, c0):c1]
    mask = roi > 30
    lab, cnt = ndimage.label(mask)
    comps = []
    for j in range(1, cnt + 1):
        ys, xs = np.nonzero(lab == j)
        if len(xs) >= 4:
            comps.append((len(xs), round(float(xs.mean()) + c0),
                          round(float(ys.mean()) + r0)))
    comps.sort(reverse=True)
    print(f"f{fi:02d}: diffpx={int(mask.sum())} comps={comps[:6]}")
print("on:", on_dir, "off:", off_dir)
