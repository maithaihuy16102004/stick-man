"""R11-1 diagnosis: why is the R10 sky dressing (clouds/hills) out of
the DELIVERED #1 establishing frame? Projects dressing element
centres through the establishing camera and compares with the
delivered frame's sky band. Read-only probe; writes one env render.
"""
import json, sys
sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.environment_v2 import build_environment, render_environment
from ai_clip_studio.renderer25d.camera import PerspectiveCamera

job = "/home/hatch/workspace/agent/jobs/req_f28d511157dc"
timeline = json.load(open(f"{job}/timeline.json"))
shot1 = timeline["shots"][1]
print("shot1 keys:", sorted(shot1.keys()))
loc = shot1["v1_location"]
print("location:", loc.get("name"), "tod:", shot1.get("time_of_day"), shot1.get("tod"))

env = build_environment(loc, time_of_day=shot1.get("time_of_day", "morning"),
                        style={"mood": "warm"})
els = env["elements"] if isinstance(env, dict) else env.elements
print("total elements:", len(els))
cam = PerspectiveCamera(position=(0, 2.0, 4.8), target=(0, 1.2, -3.0), fov_deg=50)
for el in els:
    kind = el.get("kind", "")
    gid = el.get("id", "")
    if kind in ("cloud", "distant_hill", "treeline") or "cloud" in gid or "hill" in gid or "treeline" in gid:
        c = el.get("center", el.get("position"))
        x, y, s, vis = cam.project(tuple(c), 1920, 1080)
        print(f"{gid} kind={kind} center={c} size={el.get('size')} -> screen=({x:.0f},{y:.0f}) s={s:.2f} vis={vis}")

img = render_environment(env, cam, (1920, 1080))
img.save("/home/hatch/workspace/acceptance_loop/r11_env_village_est.png")
print("env render saved")

# Delivered #1 frame: how much sky is visible at the top?
import numpy as np
from PIL import Image
fr = np.asarray(Image.open(f"{job}/frames/shot_001/f0038.png").convert("RGB")).astype(float)
for y0 in (0, 20, 40, 60, 80, 100, 140, 180):
    band = fr[y0:y0 + 20, :, :].reshape(-1, 3).mean(axis=0)
    print(f"delivered #1 rows {y0}-{y0 + 20}: mean RGB=({band[0]:.0f},{band[1]:.0f},{band[2]:.0f})")
print("DONE")
