"""Identify the teal oval in Loop 02 #12 (night sky). Render the
still, then list the environment elements + sky/sun specs."""
import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot
package, shot = _delivered_shot(12, job="req_db6a67ff9ca3")
print("shot:", shot.get("directive_shot_id"), shot.get("shot_type"),
      shot.get("camera_angle"), "tod:", shot.get("time_of_day"),
      "loc:", (shot.get("v1_location") or {}).get("name"))
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": "/home/hatch/workspace/acceptance_loop/r22_teal_stills_12",
                    "still_only": True})
print("still:", res.get("still"))
