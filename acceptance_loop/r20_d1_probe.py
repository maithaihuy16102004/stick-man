"""R20-D1 diagnosis: kitchen lamp occluded by Ba Tu in Loop 02 #17.

Captures, on a re-render of shot #17 with R19 code: the
head_clearance record, Ba Tu's drawn joints (staging coords),
the lamp element's projected position, and the crop mapping --
so the fix can decide between occlusion-aware separation and
dressing-element clearing, with numbers.
"""
import tempfile
from unittest import mock

import ai_clip_studio.environment_v2 as ev
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import (
    _delivered_shot,
)

package, shot = _delivered_shot(17, job="req_db6a67ff9ca3")
lamps = []
orig_box = ev._draw_box_element
orig_blob = ev._draw_blob


def box_spy(img, draw, el, camera, rig, width, height, *a, **k):
    if "lamp" in el.get("id", ""):
        x, y, scale, vis = camera.project(el["center"], width, height)
        lamps.append(("box", el["id"], el["center"], round(x, 1),
                      round(y, 1), round(scale, 1), vis))
    return orig_box(img, draw, el, camera, rig, width, height, *a, **k)


def blob_spy(img, draw, el, camera, rig, width, height, *a, **k):
    if "lamp" in el.get("id", ""):
        x, y, scale, vis = camera.project(el["center"], width, height)
        lamps.append(("blob", el["id"], el["center"], round(x, 1),
                      round(y, 1), round(scale, 1), vis))
    return orig_blob(img, draw, el, camera, rig, width, height, *a, **k)


joints = {}
orig_draw = pr.draw_character_v4


def draw_spy(draw, char, **kw):
    j = orig_draw(draw, char, **kw)
    joints[char.name] = (j["head"], j["hip"], j["shoulder"], char.H)
    return j


with mock.patch.object(ev, "_draw_box_element", box_spy), \
        mock.patch.object(ev, "_draw_blob", blob_spy), \
        mock.patch.object(pr, "draw_character_v4", draw_spy):
    with tempfile.TemporaryDirectory() as tmp:
        res = _render_shot({"shot": shot, "package": package,
                            "out_dir": tmp, "still_only": True})

print("head_clearance:", res.get("head_clearance"))
print("crop_anchor:", res.get("crop_anchor"))
print("character_boxes:", res.get("character_boxes"))
print("lamp projections:", lamps)
for name, (head, hip, sh, H) in joints.items():
    print(name, "head", tuple(round(v, 1) for v in head),
          "hip", tuple(round(v, 1) for v in hip), "H", round(H, 1))
