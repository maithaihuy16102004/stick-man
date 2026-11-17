"""R17 D11 diagnosis: why does the FG trunk occlude An in Loop 02 shot #3?

Spy on clear_foreground_from_subjects during a _render_shot still of
shot #3 (FOREST, An RUNS rightward 12.7-13.9s). Records: was the clearer
called, with what subject boxes / visible rect, how many FG elements,
and the FG screen bboxes before/after. Distinguishes:
  H1: clearer never called / no FG elements on this path
  H2: clearer ran on static boxes, runner crosses the FG element mid-shot
  H3: clearer ran but max_steps budget exhausted (best-effort)
"""
import json
import sys
from pathlib import Path

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_d11_probe"
OUT.mkdir(parents=True, exist_ok=True)

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
import ai_clip_studio.product_renderer as pr
from ai_clip_studio import environment_v2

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
shot = dict(shots[3])
shot["index"] = 3
shot["start_sec"] = starts[id(shots[3])]
print("shot #3:", shot.get("directive_shot_id"), shot.get("kind"),
      "start", shot["start_sec"], "dur", shot.get("duration"))

calls = []
orig = environment_v2.clear_foreground_from_subjects

def spy(pkg, camera, size=(1920, 1080), subject_boxes=None, **kw):
    fg_before = [dict(center=list(el.get("center", [])),
                      size=list(el.get("size", [])),
                      kind=el.get("kind"))
                 for el in pkg.get("elements", []) if el.get("layer") == "FG"]
    out = orig(pkg, camera, size=size, subject_boxes=subject_boxes, **kw)
    fg_after = [dict(center=list(el.get("center", [])),
                     size=list(el.get("size", [])),
                     kind=el.get("kind"))
                for el in out.get("elements", []) if el.get("layer") == "FG"]
    calls.append({"subject_boxes": subject_boxes,
                  "visible_rect": kw.get("visible_rect"),
                  "fg_before": fg_before, "fg_after": fg_after,
                  "outcome": out.get("foreground_clearance") or out.get("clearance")})
    return out

pr.clear_foreground_from_subjects = spy
environment_v2.clear_foreground_from_subjects = spy
rep = pr._render_shot({"shot": shot, "package": package,
                       "out_dir": str(OUT), "still_only": True})
pr.clear_foreground_from_subjects = orig
environment_v2.clear_foreground_from_subjects = orig

summary = {"calls": len(calls), "call_detail": calls,
           "joints_last_frame": {k: {jk: [round(float(v), 1) for v in jv] if isinstance(jv, (list, tuple)) else jv
                                   for jk, jv in (joints.items() if isinstance(joints, dict) else [])}
                                 for k, joints in (rep.get("joints_last_frame") or {}).items()},
           "crop_anchor": rep.get("crop_anchor")}
(OUT / "spy.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
print("clearer calls:", len(calls))
for c in calls:
    print(" subject_boxes:", c["subject_boxes"])
    print(" visible_rect:", c["visible_rect"])
    print(" FG before:", c["fg_before"])
    print(" FG after:", c["fg_after"])
    print(" outcome:", c["outcome"])
print("joints:", json.dumps(summary["joints_last_frame"], default=str)[:600])
