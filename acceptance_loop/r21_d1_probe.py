"""R21-D1 probe: Loop 02 #21 ECU reframe — R19 vs R20 vs R20-no-dressing.

Renders shot #21 (SC06_SH01 ECU) from the R19 and R20 job timelines and
prints the staging/crop/insert report fields that govern the delivered
frame, plus a counterfactual with the dressing loop disabled.
"""
import json
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, "/home/hatch/workspace/agent")
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

OUT = Path("/home/hatch/workspace/acceptance_loop/r21_d1_stills")
OUT.mkdir(exist_ok=True)


def render(job, tag, patch_dressing=False):
    package, shot = _delivered_shot(21, job=job)
    out = OUT / tag
    if patch_dressing:
        with mock.patch.object(pr, "_dressing_rects", return_value=[]):
            rep = pr._render_shot(
                {"shot": shot, "package": package, "out_dir": str(out),
                 "still_only": False})
    else:
        rep = pr._render_shot(
            {"shot": shot, "package": package, "out_dir": str(out),
             "still_only": False})
    print(f"===== {tag} (job {job}) =====")
    for key in ("head_clearance", "crop_anchor", "insert_anchor",
                "character_boxes", "lock_anchors", "bystander_clearance"):
        print(f"-- {key}:", json.dumps(rep.get(key), ensure_ascii=False)[:600])
    print("-- crop_notes:", json.dumps(rep.get("crop_notes"), ensure_ascii=False)[:300])
    return rep


render("req_db6a67ff9ca3", "r19")
render("req_9525d57a99ee", "r20")
render("req_9525d57a99ee", "r20_nodress", patch_dressing=True)
print("stills under", OUT)
