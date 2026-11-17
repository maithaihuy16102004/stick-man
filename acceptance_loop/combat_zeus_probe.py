"""Render Zeus SC09 shots 71/72 (THROW+DODGE / FIRE) via the delivered-shot recipe."""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot

AGENT = Path("/home/hatch/workspace/agent")
text = (AGENT / "examples" / "zeus_ep01_fall_of_cronus.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
timeline = json.loads((AGENT / "jobs" / "req_b2287c8ab641" / "timeline.json").read_text(encoding="utf-8"))
shots = timeline["shots"]
print("timeline shots:", len(shots))
starts = {}
clock = 0.0
for s in shots:
    starts[id(s)] = clock
    clock += float(s["duration"])
spans = {}
for s in shots:
    did = s.get("directive_shot_id")
    if did:
        st = starts[id(s)]
        span = spans.setdefault(str(did), [st, st])
        span[1] = max(span[1], st + float(s["duration"]))
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
for e in events:
    if e["action_id"].startswith(("SC09_SH03", "SC09_SH05")):
        print("EV", e["action_id"], e["action_type"], e["actor_id"], "->", e.get("target_id"),
              round(e["start_time"], 2), round(e["end_time"], 2),
              (e.get("required_pose") or {}).get("primitive"))
out = Path("/home/hatch/workspace/acceptance_loop/combat_zeus_renders")
out.mkdir(exist_ok=True)
for index in (71, 72):
    shot = dict(shots[index])
    shot["index"] = index
    shot["start_sec"] = starts[id(shots[index])]
    print("shot", index, shot.get("directive_shot_id"), shot.get("shot_type"),
          "start", round(shot["start_sec"], 2), "dur", shot["duration"])
    res = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(out), "still_only": False})
    print("rendered", index, "frames:", res.get("n_frames"))
