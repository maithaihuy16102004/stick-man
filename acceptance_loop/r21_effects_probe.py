"""R21 effects probe: Loop 01 #3 strike MCU.

1. Hammer per-frame displacement in the strike window (calibrate
   the widened speed-line gate from measurement, not a guess).
2. Anvil-neighbourhood ember presence at burst ages 13-20
   (frames ~f31-f38; primary dead at age 12) with the new ember
   rendering, vs the pre-fix behaviour (re-run after edits).
3. Save stills f16/f17/f18/f19/f24/f32/f36 for viewing.
"""
import sys
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

sys.path.insert(0, "/home/hatch/workspace/agent")
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.tests.test_burst_round9 import _delivered_shot

OUT = Path("/home/hatch/workspace/acceptance_loop/r21_effects_stills")
OUT.mkdir(exist_ok=True)

package, shot = _delivered_shot(3)
print("shot:", shot.get("shot_type"), "dur", shot.get("duration"),
      "start", shot.get("start_sec"))

hammer_xy = []
_orig_draw_prop = pr._draw_prop


def _spy(draw, x, y, kind="wallet", **kw):
    if kind == "hammer":
        hammer_xy.append((float(x), float(y)))
    return _orig_draw_prop(draw, x, y, kind=kind, **kw)


with mock.patch.object(pr, "_draw_prop", side_effect=_spy):
    rep = pr._render_shot({"shot": shot, "package": package,
                           "out_dir": str(OUT / "s3"),
                           "still_only": False})
print("frames:", len(hammer_xy), "hammer calls")
for i in range(1, min(len(hammer_xy), 30)):
    dx = hammer_xy[i][0] - hammer_xy[i - 1][0]
    dy = hammer_xy[i][1] - hammer_xy[i - 1][1]
    sp = (dx * dx + dy * dy) ** 0.5
    print(f"f{i:02d} hammer=({hammer_xy[i][0]:.1f},{hammer_xy[i][1]:.1f}) "
          f"dy={dy:+.1f} speed={sp:.1f}")
print("crop:", rep.get("crop_anchor"))

# Anvil neighbourhood (staging coords mapped through the crop):
# the R20 probe found sparks at staging (599, 813), crop
# [603,0,1803,675] x1.6. Recompute from this render's crop.
crop = rep["crop_anchor"]["crop_rect"]
scale = rep["crop_anchor"]["scale"]
print("crop_rect", crop, "scale", scale)
frames_dir = OUT / "s3" / "shot_003"
for f in (16, 17, 18, 19, 20, 24, 30, 32, 36, 40):
    p = frames_dir / f"f{f:04d}.png"
    if not p.exists():
        print(f, "MISSING", p)
        continue
    a = np.asarray(Image.open(p).convert("RGB")).astype(int)
    # Anvil neighbourhood in DELIVERED coords: rows 650-950,
    # cols 450-750 (tester R20 ROI).
    roi = a[650:950, 450:750]
    hot = (roi[:, :, 0] > 240) & (roi[:, :, 1] > 170) & (roi[:, :, 2] < 200)
    ember = (roi[:, :, 0] > 180) & (roi[:, :, 1] > 40) & (roi[:, :, 1] < 150) & (roi[:, :, 2] < 80)
    print(f"f{f:02d} hot={int(hot.sum())} emberish={int(ember.sum())}")
