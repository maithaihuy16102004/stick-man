"""Render the front-hold probe: one front-facing shot, one wave."""
import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot

text = open("/home/hatch/workspace/acceptance_loop/front_hold_probe.studio.md", encoding="utf-8").read()
doc = parse_studio_script_v1(text)
print("valid:", doc.is_valid)
package = adapt_document(doc)
spans = {"SC01_SH01": (0.0, 3.0)}
events, unsupported = compile_actions(package, timeline={"spans": spans})
print("unsupported:", [(u.get("directive_text"), u.get("category")) for u in unsupported])
for e in events:
    print("EV", e["action_id"], e["action_type"], round(e["start_time"], 2), round(e["end_time"], 2),
          (e.get("required_pose") or {}).get("primitive"))
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
scenes = package.get("scenes") or []
loc = scenes[0].get("location") or {}
directive = package["shot_directives"][0]
shot = dict(directive)
shot["directive_shot_id"] = directive.get("shot_id")
shot["duration"] = 3.0
shot["start_sec"] = 0.0
shot["index"] = 0
shot["kind"] = "action"
shot["scene"] = directive.get("scene", "SC01")
shot["speaker"] = None
shot["actor"] = None
shot["text"] = ""
shot["v1_location"] = loc.get("v1_location")
shot["time_of_day"] = loc.get("time_of_day", "day")
shot["mood"] = loc.get("mood", "warm")
print("shot character_view:", shot.get("character_view"))
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": "/home/hatch/workspace/acceptance_loop/front_hold_renders",
                    "still_only": False})
print("rendered:", res.get("out_dir") or res.get("frames_dir") or list(res.keys())[:8])
