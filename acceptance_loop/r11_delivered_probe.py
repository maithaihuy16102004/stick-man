"""R11-1 frame verification: full _render_shot of delivered shots
#1 (village establishing) and #5 (forge establishing) from the R10
job plan, with the elevation cap live. Writes mid-frames for
reading + a sky-band measurement vs the R10 delivered frames.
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

def sky_band(path):
    arr = np.asarray(Image.open(path).convert("RGB")).astype(float)
    rows = 0
    for y in range(0, 1080, 20):
        m = arr[y:y+20].reshape(-1, 3).mean(axis=0)
        if m[2] > m[0] + 15:
            rows += 1
        else:
            break
    return rows * 20

for idx in (1, 5):
    out = Path(f"/home/hatch/workspace/acceptance_loop/r11_delivered_shot{idx}")
    out.mkdir(parents=True, exist_ok=True)
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    res = _render_shot({"shot": shot, "package": package,
                        "out_dir": out, "still_only": False})
    (out / "result.json").write_text(json.dumps(res, indent=1, default=str))
    frames = sorted(out.rglob("f*.png"))
    mid = frames[len(frames) // 2]
    print(f"shot #{idx}: n_frames={len(frames)} elev={res.get('camera_elevation_deg')} "
          f"capped={res.get('camera_elevation_capped')} mid={mid.name} sky_band={sky_band(mid)}px")
    # R10 delivered comparison: same shot dir, middle frame
    r10 = sorted((JOB / "frames" / f"shot_{idx:03d}").glob("f*.png"))
    if r10:
        r10mid = r10[len(r10)//2]
        print(f"   R10 delivered mid={r10mid.name} sky_band={sky_band(r10mid)}px")
print("DONE")
