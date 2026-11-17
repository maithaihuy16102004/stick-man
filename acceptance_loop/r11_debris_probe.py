"""R11-4 frame verification: full _render_shot of delivered shot
#3 (hammer strike), then warm-pixel counts in the anvil floor band
vs the R10 delivered frames at the same indices, plus saved
frames for reading (strike+5, +20, +35, +55 local frames).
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

idx = 3
out = Path("/home/hatch/workspace/acceptance_loop/r11_delivered_shot3")
out.mkdir(parents=True, exist_ok=True)
shot = dict(shots[idx])
shot["index"] = idx
shot["start_sec"] = starts[id(shots[idx])]
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": out, "still_only": False})
(out / "result.json").write_text(json.dumps(res, indent=1, default=str))
frames = sorted(out.rglob("f*.png"))
r10 = sorted((JOB / "frames" / f"shot_{idx:03d}").glob("f*.png"))
print("n_frames:", len(frames), "R10:", len(r10))

import numpy as np
from PIL import Image

def warm_count(path, band):
    arr = np.asarray(Image.open(path).convert("RGB")).astype(float)
    x0, y0, x1, y1 = band
    b = arr[y0:y1, x0:x1]
    return int(((b[:, :, 0] > 170) & (b[:, :, 0] - b[:, :, 2] > 40)).sum())

# Floor band under the anvil (same band the R10 pool probe used).
band = (450, 880, 750, 1000)
for fi in (10, 20, 30, 40, 50, 60, 70, 80):
    if fi < len(frames) and fi < len(r10):
        print(f"f{fi}: R11 warm={warm_count(frames[fi], band)}  R10 warm={warm_count(r10[fi], band)}")
print("DONE")
