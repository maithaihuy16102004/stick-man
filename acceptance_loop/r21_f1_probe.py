"""R21 F1 instrumentation: Loop 02 timeline shot #18 (SC05_SH01)
contains the HAND_OVER event (58.94-60.44, An -> Ba Tu).

give_to executes via the hand_over wrapper on every frame of
the window. The machine shadows the prop dict on pixels, so
this probe verifies the R20 fix (prop tracks between the
DRAWN hands) on the render's internal state: wrap give_to,
and inside each fn call read the prop position plus both
drawn hands from the same chars at the same instant.
"""
import math
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, "/home/hatch/workspace/agent")
import ai_clip_studio.product_renderer as pr
import ai_clip_studio.animation.primitives as prim
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

package, shot = _delivered_shot(18, job="req_9525d57a99ee")
print("shot:", shot.get("directive_shot_id"), shot.get("shot_type"),
      "dur", shot.get("duration"), "start", shot.get("start_sec"))

calls = []
orig_give_to = prim.give_to


def give_to_spy(giver, receiver, prop, duration, **kw):
    base = orig_give_to(giver, receiver, prop, duration, **kw)
    rh = kw.get("receive_hand", "l")

    def fn(t):
        out = base(t)
        gj = giver.joints()
        rj = receiver.joints()
        calls.append({
            "t": float(t), "dur": float(duration),
            "prop": (float(prop["x"]), float(prop["y"])),
            "giver_hand": gj["hand_r"],
            "recv_hand": rj["hand_l"] if rh in ("l", "both")
            else rj["hand_r"],
            "recv_hand_r": rj["hand_r"],
            "rh": rh,
        })
        return out

    return fn


tmp = tempfile.mkdtemp(prefix="r21_f1_")
with mock.patch.object(prim, "give_to", side_effect=give_to_spy):
    with mock.patch.object(pr, "give_to", side_effect=give_to_spy):
        rep = pr._render_shot({"shot": shot, "package": package,
                               "out_dir": tmp, "still_only": False})
print("give_to fn calls:", len(calls))
durs = sorted({c["dur"] for c in calls})
print("durations:", durs)
# The transfer window: calls with 0 < t < dur (u in (0,1)).
win = [c for c in calls if 0.0 < c["t"] < c["dur"]]
print("in-window calls:", len(win))
if win:
    print("receive_hand:", win[0]["rh"],
          "t range:", round(win[0]["t"], 3), "->",
          round(win[-1]["t"], 3))


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - ax, py - ay), 0.0
    s = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    qx, qy = ax + s * dx, ay + s * dy
    return math.hypot(px - qx, py - qy), s


worst = 0.0
prog = []
for c in win:
    d, s = seg_dist(c["prop"], c["giver_hand"], c["recv_hand"])
    worst = max(worst, d)
    prog.append((c["t"] / c["dur"], s, d))
print("worst distance to hand segment: %.1f px" % worst)
for u, s, d in prog[::max(1, len(prog) // 10)]:
    print(f"u={u:.2f} along={s:.2f} dist={d:.1f}")
mono = all(prog[i + 1][1] >= prog[i][1] - 0.05
           for i in range(len(prog) - 1))
print("along-segment progress monotonic:", mono)
print("tmp:", tmp)
