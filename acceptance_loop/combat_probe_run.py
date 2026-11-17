"""Render the combat probe script (2 shots) + report compiled events."""
import json, sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot

text = open("/home/hatch/workspace/acceptance_loop/combat_probe.studio.md", encoding="utf-8").read()
doc = parse_studio_script_v1(text)
print("doc type:", type(doc).__name__, "attrs:", [a for a in dir(doc) if not a.startswith("_")][:12])
package = adapt_document(doc)
print("package keys:", sorted(package.keys()))
scenes = package.get("scenes") or []
print("n scenes:", len(scenes))
for sc in scenes:
    print("scene keys:", sorted(sc.keys()))
    for sh in sc.get("shots") or []:
        print("shot keys:", sorted(sh.keys()))
        print("  shot:", {k: sh.get(k) for k in ("id", "camera", "shot_type") if k in sh})
        print("  v1_location:", bool(sh.get("v1_location")), "| scene v1_location:", bool(sc.get("v1_location")))
spans = {"SC01_SH01": (0.0, 3.0), "SC01_SH02": (3.0, 6.0)}
events, unsupported = compile_actions(package, timeline={"spans": spans})
print("unsupported:", [(u.get("directive_text"), u.get("category")) for u in unsupported])
for e in events:
    print("EV", e["action_id"], e["action_type"], e["actor_id"], "->", e.get("target_id"),
          round(e["start_time"], 2), round(e["end_time"], 2),
          (e.get("required_pose") or {}).get("primitive"))
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
import pathlib
out = pathlib.Path("/home/hatch/workspace/acceptance_loop/combat_probe_renders")
out.mkdir(exist_ok=True)
loc = scenes[0].get("location") or {}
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
    print("rendered", shot["directive_shot_id"], "->", res.get("out_dir") or res.get("frames_dir") or list(res.keys())[:6])
