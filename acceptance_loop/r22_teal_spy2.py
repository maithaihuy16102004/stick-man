"""Pin the teal oval: sample its pixels + project every blob/cloud
element through the shot crop to delivered coords."""
import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from unittest import mock
import numpy as np
from PIL import Image
import ai_clip_studio.environment_v2 as ev
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

arr = np.asarray(Image.open(
    "/home/hatch/workspace/acceptance_loop/r22_teal_stills_12/shot_012/still.png"
    ).convert("RGB")).astype(int)
for (x, y) in [(1195, 305), (1170, 290), (1120, 330), (1260, 320)]:
    print("pixel", (x, y), tuple(arr[y, x]))

seen = []
orig_blob = ev._draw_blob
orig_cloud = ev._draw_cloud_blob
def blob_spy(img, draw, el, camera, rig, W, H, *a, **k):
    x, y, s, vis = camera.project(el["center"], W, H)
    seen.append(("blob", el["id"], el["kind"], round(x, 1), round(y, 1),
                 round(s, 1), vis, el["color"], el["size"][:2]))
    return orig_blob(img, draw, el, camera, rig, W, H, *a, **k)
def cloud_spy(*a, **k):
    seen.append(("cloud-call", str(a[1])[:60] if len(a) > 1 else ""))
    return orig_cloud(*a, **k)

package, shot = _delivered_shot(12, job="req_db6a67ff9ca3")
with mock.patch.object(ev, "_draw_blob", blob_spy), \
     mock.patch.object(ev, "_draw_cloud_blob", cloud_spy):
    res = _render_shot({"shot": shot, "package": package,
                        "out_dir": "/home/hatch/workspace/acceptance_loop/r22_teal_spy2_out",
                        "still_only": True})
ca = res.get("crop_anchor") or {}
print("crop_anchor:", ca)
rect = ca.get("crop_rect") or ca.get("rect")
scale = ca.get("scale")
print("rect:", rect, "scale:", scale)
if rect and scale:
    ox, oy = rect[0], rect[1]
    for kind, elid, elkind, x, y, s, vis, col, size in [c for c in seen if c[0] == "blob"]:
        dx, dy = (x - ox) * scale, (y - oy) * scale
        if 900 < dx < 1450 and 150 < dy < 450:
            print("CANDIDATE", elid, elkind, "staging", (x, y), "delivered",
                  (round(dx), round(dy)), "rx~", round(size[0] * s * scale / 2),
                  "ry~", round(size[1] * s * scale / 2), "color", col, "vis", vis)
