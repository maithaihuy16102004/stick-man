"""R17-4b verification: full Loop 02 shots #4 + #19 (O1 frames)."""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_4b_o1"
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

for idx in (4, 19):
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    rep = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(OUT), "still_only": False})
    print(f"shot #{idx} {shot.get('directive_shot_id')}: "
          f"machine={rep.get('prop_machine') is not None} "
          f"head_intrusion_count={rep.get('head_intrusion_count')} "
          f"n_frames={rep.get('n_frames')}")
    for intr in (rep.get("head_intrusions") or [])[:6]:
        print("   ", intr)
