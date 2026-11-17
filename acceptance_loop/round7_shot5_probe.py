"""Round-7 probe: render Loop-01 shot #5 (SC02_SH02, the hammer shot)
with the current tree and report the R6-D1 fix evidence.

Usage: cd ~/workspace/agent && python3 ../acceptance_loop/round7_shot5_probe.py
Writes frames + result JSON under ~/workspace/acceptance_loop/round7_probe_shot5/.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.product_renderer import plan_shots, _render_shot
from ai_clip_studio.action_compiler import compile_actions

JOB = Path("/home/hatch/workspace/agent/jobs/req_ca4d2c6d1959")
SHOT_INDEX = int(sys.argv[1]) if len(sys.argv) > 1 else 5
OUT = Path("/home/hatch/workspace/acceptance_loop/"
           f"round7_probe_shot{SHOT_INDEX}")
OUT.mkdir(parents=True, exist_ok=True)

script = Path("/home/hatch/workspace/agent/examples/"
              "loop_test_01_fire_stone.studio.md").read_text()
doc = parse_studio_script_v1(script)
package = adapt_document(doc)
timeline = json.loads((JOB / "timeline.json").read_text())["lines"]
shots = plan_shots(package, timeline)
for i, s in enumerate(shots):
    s["index"] = i
shot = shots[SHOT_INDEX]
print("shot:", shot.get("directive_shot_id"), shot["shot_type"],
      "dur", shot["duration"], "actor", shot.get("actor"))

# Spans dict {directive_shot_id: [start, end]} from the probe's own
# plan; duplicate ids (split shots) cover the union span.
spans = {}
t = 0.0
for s in shots:
    d = float(s["duration"])
    sid = s.get("directive_shot_id")
    if sid:
        if sid in spans:
            spans[sid][1] = t + d
        else:
            spans[sid] = [t, t + d]
    t += d
events, unsupported = compile_actions(
    package, timeline={"spans": spans})
package["compiled_actions"] = {
    "events": events, "unsupported": unsupported,
    "spans_supplied": True, "compile_error": None}

res = _render_shot({"shot": shot, "package": package,
                    "out_dir": OUT, "still_only": False})
(OUT / "result.json").write_text(json.dumps(res, indent=1, default=str))
print("bystander_clearance:", json.dumps(res.get("bystander_clearance")))
print("head_intrusion_count:", res.get("head_intrusion_count"))
print("head_intrusions:", json.dumps(res.get("head_intrusions"))[:500])
print("hammer_contact_snaps:", json.dumps(res.get("hammer_contact_snaps")))
print("anvil_staging:", json.dumps(res.get("anvil_staging")))
print("staging_fit_steps:", res.get("staging_fit_steps"))
print("camera_radius_scale:", res.get("camera_radius_scale"),
      "pullback:", res.get("camera_pullback"))
print("anchor_tier:", res.get("anchor_tier"),
      "capped:", res.get("anchor_tier_capped"))
print("joints_last_frame heads:",
      {n: (round(j["head"][0], 1), round(j["head"][1], 1))
       for n, j in (res.get("joints_last_frame") or {}).items()})
print("frames:", sorted(p.name for p in OUT.glob("*.png"))[:3],
      "...", len(list(OUT.glob("*.png"))))
