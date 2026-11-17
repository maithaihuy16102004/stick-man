"""R17 D7/D3 diagnosis (read-only): prop states + positions at the
still time for Loop 02 shots #0, #11, #17, #18, via a transform_at
spy. Saves stills for viewing."""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_d7d3_probe"
OUT.mkdir(parents=True, exist_ok=True)

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.prop_system import PropStateMachine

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

orig = PropStateMachine.transform_at
calls = []

def spy(self, pid, t, joints):
    r = orig(self, pid, t, joints)
    calls.append((pid, round(float(t), 3), r[3], round(r[0], 1), round(r[1], 1), r[4]))
    return r

PropStateMachine.transform_at = spy
for idx in (0, 11, 17, 18):
    shot = dict(shots[idx])
    shot["index"] = idx
    shot["start_sec"] = starts[id(shots[idx])]
    calls.clear()
    rep = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(OUT / f"shot_{idx:03d}"),
                        "still_only": True})
    print(f"--- shot #{idx} {shot.get('directive_shot_id')} kind={shot.get('kind')} "
          f"start={shot['start_sec']:.2f} dur={shot.get('duration')}")
    seen = {}
    for pid, t, state, x, y, hand in calls:
        seen.setdefault(pid, []).append((t, state, x, y, hand))
    for pid, recs in seen.items():
        # still renders one frame; show the distinct states seen
        uniq = []
        for r in recs:
            if r[1:] not in [u[1:] for u in uniq]:
                uniq.append(r)
        print(" ", pid, uniq[:6])
    print("  joints:", {k: (round(v["hip"][0]), round(v["hip"][1])) if isinstance(v, dict) else v
                        for k, v in (rep.get("joints_last_frame") or {}).items()})
PropStateMachine.transform_at = orig
print("stills in", OUT)
