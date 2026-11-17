"""R21 turn-exercise probe: Loop 02 timeline shot #0 (SC01_SH02).

The new line "* An quay người lại." compiles to a TURN event
(1.8-2.2s, no target -> facing flip). Spy the pose per frame
(turn_u, torso_lean, facing) and track the delivered head disc
(face-fill mask) to prove the front-view lean window is
exercised: turn_u through (0.35, 0.65) == front view, lean
peaking mid-turn, head cx stable while cy dips.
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
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

package, shot = _delivered_shot(0, job="req_9525d57a99ee")
print("shot:", shot.get("directive_shot_id"), shot.get("shot_type"),
      "dur", shot.get("duration"), "start", shot.get("start_sec"))

poses = []
orig_draw = pr.draw_character_v4


def draw_spy(*a, **k):
    char = a[1] if len(a) > 1 else k.get("char")
    out = orig_draw(*a, **k)
    poses.append({
        "name": getattr(char, "name", "?"),
        "turn_u": float(char.pose.get("turn_u", 0.0) or 0.0),
        "lean": float(char.pose.get("torso_lean", 0.0) or 0.0),
        "facing": char.pose.get("facing"),
        "head": out.get("head"), "hip": out.get("hip"),
    })
    return out


views = []
has_resolve = hasattr(pr, "resolve_view")
print("pr.resolve_view:", has_resolve)
if has_resolve:
    orig_resolve = pr.resolve_view

    def resolve_spy(char, default):
        v = orig_resolve(char, default)
        views.append(v)
        return v
    patches = [mock.patch.object(pr, "draw_character_v4",
                                 side_effect=draw_spy),
               mock.patch.object(pr, "resolve_view",
                                 side_effect=resolve_spy)]
else:
    patches = [mock.patch.object(pr, "draw_character_v4",
                                 side_effect=draw_spy)]

tmp = tempfile.mkdtemp(prefix="r21_turn_")
from contextlib import ExitStack
with ExitStack() as stack:
    for p in patches:
        stack.enter_context(p)
    rep = pr._render_shot({"shot": shot, "package": package,
                           "out_dir": tmp, "still_only": False})
print("draw calls:", len(poses), "views:", len(views))
names = sorted({p["name"] for p in poses})
print("chars:", names)
n = len(poses) // max(1, len(names))
print("frames:", n)
# Frame-major: chunk by number of staged chars (verify order stable).
per_frame = [poses[i * len(names):(i + 1) * len(names)]
             for i in range(n)]
an = [next(p for p in fr if p["name"] == "An") for fr in per_frame]
for i, p in enumerate(an):
    t = i / 24.0
    mark = "TURN" if 0.0 < p["turn_u"] < 1.0 else ""
    if mark or i % 12 == 0:
        print(f"f{i:03d} t={t:.2f} turn_u={p['turn_u']:.3f} "
              f"lean={p['lean']:+.3f} facing={p['facing']} {mark}")
if views:
    from collections import Counter
    print("view counts:", Counter(views))
    # views align with draw calls; An's view per frame:
    an_views = []
    for i in range(n):
        fr_views = views[i * len(names):(i + 1) * len(names)]
        an_views.append(fr_views[[p["name"] for p in per_frame[i]].index("An")])
    for i, v in enumerate(an_views):
        if v == "front":
            print(f"f{i:03d} FRONT turn_u={an[i]['turn_u']:.3f} lean={an[i]['lean']:+.3f}")

# Delivered head-disc track (face fill #F7F3E8).
frames_dir = Path(tmp) / "shot_000"
print("frames dir:", frames_dir, "exists:", frames_dir.exists())
for i in range(0, n, 1):
    p = frames_dir / f"f{i:04d}.png"
    if not p.exists():
        continue
    a = np.asarray(Image.open(p).convert("RGB")).astype(int)
    mask = (np.abs(a - np.array([247, 243, 232])).sum(axis=2) < 40)
    lab, cnt = ndimage.label(mask)
    best = None
    for j in range(1, cnt + 1):
        ys, xs = np.nonzero(lab == j)
        if len(xs) >= 3000 and (best is None or len(xs) > best[0]):
            best = (len(xs), float(xs.mean()), float(ys.mean()))
    if best and 35 <= i <= 60:
        print(f"f{i:03d} disc n={best[0]} cx={best[1]:.1f} cy={best[2]:.1f} "
              f"turn_u={an[i]['turn_u']:.3f}")
print("tmp:", tmp)
