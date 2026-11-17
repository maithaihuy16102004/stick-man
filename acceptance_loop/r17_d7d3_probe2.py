"""R17 D7/D3 diagnosis part 2 (read-only): what draws the dark box
in shot #0, what rest kind the bag gets, and why shots #11/#17 have
no machine (incoming-holder check for the key)."""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))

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
all_events = events

# Part 1: _draw_prop spy on shot #0 still.
orig_draw = pr._draw_prop
draws = []

def spy_draw(draw, x, y, kind="wallet", w=None, h=None, **kw):
    draws.append((kind, round(float(x), 1), round(float(y), 1), w, h))
    return orig_draw(draw, x, y, kind=kind, w=w, h=h, **kw)

pr._draw_prop = spy_draw
shot0 = dict(shots[0])
shot0["index"] = 0
shot0["start_sec"] = starts[id(shots[0])]
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    _render_shot({"shot": shot0, "package": package,
                  "out_dir": tmp, "still_only": True})
pr._draw_prop = orig_draw
print("shot #0 _draw_prop calls:")
for d in draws:
    print("  ", d)

# Part 2: incoming holder for the key at shots #11/#17 starts.
from ai_clip_studio.product_renderer import _incoming_holder
id_to_name = {}
for c in package.get("characters") or []:
    if isinstance(c, dict) and c.get("id"):
        id_to_name[str(c["id"])] = str(c.get("name"))
for idx in (11, 17):
    t0 = starts[id(shots[idx])]
    for pid in ("chiếc_chìa_khóa_đồng", "túi_thư"):
        h = _incoming_holder(all_events, pid, t0)
        print(f"shot #{idx} t0={t0:.2f} {pid}: incoming_holder={h} "
              f"({id_to_name.get(str(h))})")

# Part 3: machine-builder return for #11/#17 (pids? shot_events?).
from ai_clip_studio.product_renderer import _shot_action_events
for idx in (11, 17):
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    per_actor, shot_events, _fk, _bt, _t0b, _idn, _nid = _shot_action_events(
        package, shot, float(shot.get("duration")))
    print(f"shot #{idx}: shot_events={len(shot_events)} "
          f"shot.props={shot.get('props')} prop_holder={shot.get('prop_holder')} "
          f"kind={shot.get('kind')} has_prop={bool(shot.get('props'))}")
    for e in shot_events:
        print("   ev:", e.get("action_type"), e.get("actor_id"), e.get("prop_id"),
              e.get("start_time"), "-", e.get("end_time"))
