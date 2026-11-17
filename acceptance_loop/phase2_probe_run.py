"""Render the Phase-2 probe script (10 shots) + report compiled events.

Each shot is 3.0s at 24fps (72 frames) rendered in-process via
_render_shot. Output: acceptance_loop/phase2_probe_renders/<shot>/.
"""
import pathlib
import sys

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot

text = open("/home/hatch/workspace/acceptance_loop/phase2_probe.studio.md",
            encoding="utf-8").read()
doc = parse_studio_script_v1(text)
assert not doc.validation_errors, doc.validation_errors
package = adapt_document(doc)
spans = {f"SC01_SH{i:02d}": (3.0 * (i - 1), 3.0 * i) for i in range(1, 11)}
events, unsupported = compile_actions(package, timeline={"spans": spans})
print("unsupported:", [(u.get("directive_text"), u.get("category"))
                       for u in unsupported])
for e in events:
    print("EV", e["action_id"], e["action_type"], e["actor_id"], "->",
          e.get("target_id"), round(e["start_time"], 2),
          round(e["end_time"], 2),
          (e.get("required_pose") or {}).get("primitive"),
          (e.get("required_pose") or {}).get("params"))
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
out = pathlib.Path("/home/hatch/workspace/acceptance_loop/phase2_probe_renders")
out.mkdir(exist_ok=True)
scenes = package.get("scenes") or []
loc = scenes[0].get("location") or {} if scenes else {}
for i, directive in enumerate(package["shot_directives"]):
    shot = dict(directive)
    shot["directive_shot_id"] = directive.get("shot_id")
    shot["duration"] = 3.0
    shot["start_sec"] = 3.0 * i
    shot["index"] = i
    shot["kind"] = "action"
    shot["scene"] = directive.get("scene", "SC01")
    shot["speaker"] = None
    shot["actor"] = None
    shot["text"] = ""
    shot["v1_location"] = loc.get("v1_location")
    shot["time_of_day"] = loc.get("time_of_day", "day")
    shot["mood"] = loc.get("mood", "warm")
    res = _render_shot({"shot": shot, "package": package,
                        "out_dir": str(out), "still_only": False})
    print("rendered", shot["directive_shot_id"], "->",
          res.get("out_dir") or res.get("frames_dir")
          or list(res.keys())[:6])
