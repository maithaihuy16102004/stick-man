"""R11-3 frame verification: full _render_shot of delivered shot
#11 (house, dusk) with the strengthened TOD response; measures a
wall box identically on the probe frame and the R10 delivered
frame, and saves the mid-frame for reading.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.action_compiler import compile_actions

JOB = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc")
script = Path("/home/hatch/workspace/agent/examples/loop_test_01_fire_stone.studio.md").read_text()
package = adapt_document(parse_studio_script_v1(script))
timeline = json.loads((JOB / "timeline.json").read_text())
shots = timeline["shots"]
starts = {}
_t = 0.0
for s in shots:
    starts[id(s)] = _t
    _t += float(s["duration"])
spans = {}
for s in shots:
    sid = s.get("directive_shot_id")
    if sid:
        st = starts[id(s)]
        en = st + float(s["duration"])
        spans[sid] = [st, max(spans[sid][1], en)] if sid in spans else [st, en]
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}

import numpy as np
from PIL import Image

idx = 11
out = Path("/home/hatch/workspace/acceptance_loop/r13_delivered_shot11")
out.mkdir(parents=True, exist_ok=True)
shot = dict(shots[idx])
shot["index"] = idx
shot["start_sec"] = starts[id(shots[idx])]
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": out, "still_only": False})
frames = sorted(out.rglob("f*.png"))
mid = frames[len(frames) // 2]
r10 = sorted((JOB / "frames" / f"shot_{idx:03d}").glob("f*.png"))
r10mid = r10[len(r10) // 2]

def box_rb(path, box):
    arr = np.asarray(Image.open(path).convert("RGB")).astype(float)
    x0, y0, x1, y1 = box
    m = arr[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)
    return m[0] / max(1.0, m[2]), m.mean()

# Wall region: upper-middle wall, clear of characters/windows in #11.
for box in [(700, 150, 1100, 300), (300, 150, 600, 300)]:
    print(f"box {box}: R11 R/B,lum={box_rb(mid, box)}  R10 R/B,lum={box_rb(r10mid, box)}")
print("mid:", mid, "n_frames:", len(frames))
print("DONE")
