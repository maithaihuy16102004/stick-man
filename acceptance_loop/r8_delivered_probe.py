"""Round-8 probe: render a shot from the DELIVERED R7 job plan
(timeline.json["shots"]) with the current tree, so the shot's
events (including the retreat walk in delivered shot #3) match
the delivered job exactly. The plan-based probes build a
different shot layout from the same timeline lines.

Usage: cd ~/workspace/agent && python3 ../acceptance_loop/r8_delivered_probe.py 3
Writes frames + result JSON under ~/workspace/acceptance_loop/r8_delivered_shot<N>/.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.action_compiler import compile_actions

JOB = Path("/home/hatch/workspace/agent/jobs/req_3ee64748a857")
SHOT_INDEX = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OUT = Path("/home/hatch/workspace/acceptance_loop/"
           f"r8_delivered_shot{SHOT_INDEX}")
OUT.mkdir(parents=True, exist_ok=True)

script = Path("/home/hatch/workspace/agent/examples/"
              "loop_test_01_fire_stone.studio.md").read_text()
doc = parse_studio_script_v1(script)
package = adapt_document(doc)
timeline = json.loads((JOB / "timeline.json").read_text())
shots = timeline["shots"]
# The persisted shot records carry no start times; shots are
# sequential, so cumulative durations give the delivered starts
# (shot #3 starts at 11.58 = 4.8 + 3.21 + 3.57). Without the
# real start_sec, _shot_action_events clips to [0, duration]
# and the shot falls back to the LEGACY cue path -- a different
# mechanism from the delivered job.
starts = {}
_t = 0.0
for s in shots:
    starts[id(s)] = _t
    _t += float(s["duration"])
shot = dict(shots[SHOT_INDEX])
shot["index"] = SHOT_INDEX
shot["start_sec"] = starts[id(shots[SHOT_INDEX])]
print("shot:", shot.get("directive_shot_id"), shot["shot_type"],
      "dur", shot["duration"], "actor", shot.get("actor"),
      "start_sec", shot["start_sec"])

spans = {}
for s in shots:
    sid = s.get("directive_shot_id")
    if sid:
        st = starts[id(s)]
        en = st + float(s["duration"])
        if sid in spans:
            spans[sid][1] = max(spans[sid][1], en)
        else:
            spans[sid] = [st, en]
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
print("crop_anchor:", json.dumps(res.get("crop_anchor")))
print("camera_radius_scale:", res.get("camera_radius_scale"))
print("anchor_tier:", res.get("anchor_tier"),
      "capped:", res.get("anchor_tier_capped"))
