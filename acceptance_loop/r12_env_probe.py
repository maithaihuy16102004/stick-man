"""R12-1 frame verification: full _render_shot of delivered shot
#1 (establishing, capped camera) with the R11 job's timeline --
exercises the real path incl. the blurred FG pass. Read the mid
frame: layered ridges, skyline silhouettes, FG foliage blur.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.action_compiler import compile_actions

JOB = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e")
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

idx = 1
out = Path("/home/hatch/workspace/acceptance_loop/r12_delivered_shot1")
out.mkdir(parents=True, exist_ok=True)
shot = dict(shots[idx])
shot["index"] = idx
shot["start_sec"] = starts[id(shots[idx])]
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": out, "still_only": False})
print("n_frames:", res["n_frames"], "elev:", res.get("camera_elevation_deg"),
      "capped:", res.get("camera_elevation_capped"))
print("DONE")
