"""R22-1 probe: ember dots in the anvil neighbourhood at late
burst ages, R22 render vs R21 delivered frames (counterfactual).

Window derives from the sparks projection + crop (spy), never
fixed coordinates. Ember mask: warm dots (R>170, G 50..170,
B<100, R-B>100); components >= 4 px. Strike 1 contact at
shot-local f18.3; secondary ages 16-21 land at f36-f38, where
the R21 tester measured the air window empty.
"""
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, "/home/hatch/workspace/agent")
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_burst_round9 import _delivered_shot

package, shot = _delivered_shot(3)
caps = {}
orig_env = pr.render_environment

def env_spy(pkg, cam, size, **kw):
    caps.setdefault("cam", cam)
    caps.setdefault("pkg", pkg)
    return orig_env(pkg, cam, size, **kw)

tmp = tempfile.mkdtemp(prefix="r22_ember_")
with mock.patch.object(pr, "render_environment", env_spy):
    result = _render_shot({"shot": shot, "package": package,
                           "out_dir": tmp, "still_only": False})
rect = result["crop_anchor"]["crop_rect"]
scale = 1920.0 / (rect[2] - rect[0])
sparks = next(e for e in caps["pkg"]["elements"]
              if e.get("kind") == "sparks")
sx, sy, _, _ = caps["cam"].project(sparks["center"], 1920, 1080)
ssx = (sx - rect[0]) * scale
ssy = (sy - rect[1]) * scale
print(f"crop={rect} scale={scale:.3f} contact delivered=({ssx:.1f},{ssy:.1f})")
r0, r1 = int(ssy - 260), int(ssy + 40)
c0, c1 = int(ssx - 160), int(ssx + 160)

def ember_dots(a):
    roi = a[max(0, r0):r1, max(0, c0):c1]
    mask = (roi[:, :, 0] > 170) & (roi[:, :, 1] > 50) \
        & (roi[:, :, 1] < 170) & (roi[:, :, 2] < 100) \
        & ((roi[:, :, 0] - roi[:, :, 2]) > 100)
    lab, cnt = ndimage.label(mask)
    sizes = []
    for j in range(1, cnt + 1):
        ys, xs = np.nonzero(lab == j)
        if len(xs) >= 4:
            sizes.append(len(xs))
    return sizes

out = Path(tmp) / "shot_003"
print("R22 render (shot-local frames):")
for fi in (6, 28, 32, 36, 38, 42):
    a = np.asarray(Image.open(out / f"f{fi:04d}.png").convert("RGB")).astype(int)
    print(f"  f{fi:02d}: dots={ember_dots(a)}")

# Counterfactual: R21 delivered frames, same delivered window.
tl = json.load(open("/home/hatch/workspace/agent/jobs/req_92bfac980854/timeline.json"))
start = None
clock = 0.0
for s in tl["shots"]:
    if s.get("index", 0) == 3 or clock == 0.0 and False:
        pass
    if tl["shots"].index(s) == 3:
        start = clock
    clock += float(s["duration"])
print(f"R21 delivered shot #3 start={start}s")
print("R21 delivered (same window):")
for fi in (6, 28, 32, 36, 38, 42):
    g = int(round(start * 24)) + fi
    a = np.asarray(Image.open(
        f"/home/hatch/workspace/agent/jobs/req_92bfac980854/flat_frames/f{g:04d}.png"
    ).convert("RGB")).astype(int)
    print(f"  f{fi:02d} (global f{g}): dots={ember_dots(a)}")
print("tmp:", tmp)
