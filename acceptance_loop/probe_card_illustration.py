"""Probe: render an illustrated pop-up card for a fictional location
(Hoa Qua Son, LOC_002) with the production environment painter:
build_environment(v1_location) + render_environment at card size,
fixed CAM camera. Validates the illustration path before wiring.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.environment_v2 import (
    build_environment, render_environment)
from ai_clip_studio.product_renderer import CAM

pkg = json.loads(Path("/home/hatch/workspace/agent/jobs/req_3ce33e500bb4/"
                      "scene_package.json").read_text(encoding="utf-8"))
loc = [l for l in pkg["v1_locations"] if l["id"] == "LOC_002"][0]
print("location:", loc["name"], "| period:", loc["period"],
      "| type:", loc["type"])
env = build_environment(loc, time_of_day="morning")
print("archetype:", env.get("archetype"),
      "| elements:", len(env.get("elements", [])),
      "| layers:", {k: len(v) for k, v in env.get("layers", {}).items()})
img = render_environment(env, CAM, (1240, 760),
                         draw_layers=("BG", "MG", "FG"))
out = Path("/home/hatch/workspace/acceptance_loop/card_probe_hoaqua.png")
img.save(out)
print("saved:", out, img.size, img.mode)
# Non-blank check: distinct colors.
print("colors:", len(img.convert("RGB").getcolors(1240 * 760) or []))
