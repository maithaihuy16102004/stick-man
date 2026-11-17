"""R17-3 check: bag draw count over Loop 02 shot #1 (CARRY window)
+ birds-eye shot #6 (elevation guard)."""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_3_carry"
OUT.mkdir(parents=True, exist_ok=True)

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
import ai_clip_studio.product_renderer as pr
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

orig = pr._draw_prop
draws = []

def spy(draw, x, y, kind="wallet", w=None, h=None, **kw):
    draws.append(kind)
    return orig(draw, x, y, kind=kind, w=w, h=h, **kw)

pr._draw_prop = spy
for idx in (1, 6):
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    draws.clear()
    rep = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(OUT), "still_only": False})
    n = len(list((OUT / f"shot_{idx:03d}").glob("f*.png")))
    bags = draws.count("bag")
    print(f"shot #{idx} {shot.get('directive_shot_id')} start={shot['start_sec']:.2f} "
          f"dur={shot.get('duration')} frames={n} bag_draws={bags} "
          f"kinds={sorted(set(draws))}")
pr._draw_prop = orig
