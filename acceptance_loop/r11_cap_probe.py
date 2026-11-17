"""R11-1 cap probe: render the village env from the establishing
viewpoint at candidate elevations (12/15/18 deg) to pick the largest
cap that keeps a real sky band + visible hills/clouds. Cameras built
manually (no production change needed): radius 7.5, target (0,1.2,0).
"""
import json, math, sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.environment_v2 import build_environment, render_environment
from ai_clip_studio.renderer25d.camera import PerspectiveCamera

job = "/home/hatch/workspace/agent/jobs/req_f28d511157dc"
timeline = json.load(open(f"{job}/timeline.json"))
shot1 = timeline["shots"][1]
env = build_environment(shot1["v1_location"], time_of_day="morning",
                        style={"mood": "warm"})

def cam_for(elev_deg, radius=7.5, target=(0.0, 1.2, 0.0)):
    el = math.radians(elev_deg)
    off = (0.0, radius * math.sin(el), radius * math.cos(el))
    pos = (target[0] + off[0], target[1] + off[1], target[2] + off[2])
    return PerspectiveCamera(position=pos, target=target, fov_deg=46.0,
                             aspect=16.0 / 9.0)

import numpy as np
from PIL import Image
for elev in (32.0, 18.0, 15.0, 12.0):
    img = render_environment(env, cam_for(elev), (1920, 1080))
    path = f"/home/hatch/workspace/acceptance_loop/r11_cap_{int(elev)}.png"
    img.save(path)
    arr = np.asarray(img.convert("RGB")).astype(float)
    # sky band: rows whose mean blue clearly exceeds red (sky gradient)
    sky_rows = 0
    for y in range(0, 1080, 20):
        m = arr[y:y + 20].reshape(-1, 3).mean(axis=0)
        if m[2] > m[0] + 15:
            sky_rows += 1
        else:
            break
    print(f"elev {elev}: sky rows(20px units from top)={sky_rows} "
          f"-> sky band ~{sky_rows * 20}px, saved {path}")
print("DONE")
