"""R17-4a verification: full Loop 02 shot #21 (ECU) render."""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_4a_ecu"
OUT.mkdir(parents=True, exist_ok=True)

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot

JOB = AGENT / "jobs" / "req_b0fe5da148b7"
text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
timeline = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
shots = timeline["shots"]
starts, _t = {}, 0.0
for s in shots:
    starts[id(s)] = _t
    _t += float(s["duration"])
spans = {}
for s in shots:
    sid = s.get("directive_shot_id")
    if sid:
        st, en = starts[id(s)], starts[id(s)] + float(s["duration"])
        spans[sid] = [min(spans[sid][0], st), max(spans[sid][1], en)] if sid in spans else [st, en]
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}

shot = dict(shots[21])
shot["index"] = 21
shot["start_sec"] = starts[id(shots[21])]
rep = _render_shot({"shot": shot, "package": package,
                    "out_dir": str(OUT), "still_only": False})
for k in ("crop_rect", "anchor", "insert_anchor", "anchor_record",
          "deferred_anchor", "framing"):
    if k in rep:
        print(k, "=", json.dumps(rep[k], default=str)[:600])
print("report keys:", sorted(rep.keys()))
print("frames:", len(list((OUT / "shot_021").glob("f*.png"))))
