"""Spy the environment draw calls of Loop 02 #12 to identify the
element that draws the teal oval at delivered ~(1100-1290, 245-365)."""
import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from unittest import mock
import ai_clip_studio.environment_v2 as ev
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

calls = []
orig_blob = ev._draw_blob
orig_cloud = ev._draw_cloud_blob
orig_box = ev._draw_box_element

def blob_spy(*a, **k):
    # _draw_blob(draw, x, y, rx, ry, colour, outline, ...)
    calls.append(("blob", a[1], a[2], a[3], a[4], a[5] if len(a) > 5 else k.get("colour")))
    return orig_blob(*a, **k)

def cloud_spy(*a, **k):
    calls.append(("cloud", a[1], a[2], a[3], a[4], a[5] if len(a) > 5 else k.get("colour")))
    return orig_cloud(*a, **k)

def box_spy(img, draw, el, *a, **k):
    calls.append(("box", el.get("id"), el.get("kind"), el.get("center"), el.get("size"), el.get("color")))
    return orig_box(img, draw, el, *a, **k)

package, shot = _delivered_shot(12, job="req_db6a67ff9ca3")
with mock.patch.object(ev, "_draw_blob", blob_spy), \
     mock.patch.object(ev, "_draw_cloud_blob", cloud_spy), \
     mock.patch.object(ev, "_draw_box_element", box_spy):
    res = _render_shot({"shot": shot, "package": package,
                        "out_dir": "/home/hatch/workspace/acceptance_loop/r22_teal_spy_out",
                        "still_only": True})
print("crop_anchor:", res.get("crop_anchor"))
for c in calls:
    print(c)
