"""R17-2 verification: key draws at An's hand in Loop 02 shots #11/#17."""
import json
import math
import sys
import tempfile
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_2_probe"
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
    draws.append((kind, float(x), float(y)))
    return orig(draw, x, y, kind=kind, w=w, h=h, **kw)

pr._draw_prop = spy
for idx in (11, 17):
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    draws.clear()
    rep = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(OUT), "still_only": True})
    joints = rep["joints_last_frame"]
    print(f"shot #{idx} draws:", [(k, round(x, 1), round(y, 1)) for k, x, y in draws])
    for k, x, y in draws:
        if k != "key":
            continue
        for name, j in joints.items():
            hx, hy = j["hand_r"]
            print(f"  key->hand_r[{name}] dist:",
                  round(math.hypot(x - hx, y - hy), 1),
                  f"(hand at {round(hx, 1)}, {round(hy, 1)})")
pr._draw_prop = orig
print("stills in", OUT)
