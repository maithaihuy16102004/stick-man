"""Pre-fix evidence: are the kitchen hanging pots in _dressing_rects,
and do heads overlap them on the Loop 02 #17/#19 stills?"""
import sys, tempfile
sys.path.insert(0, "/home/hatch/workspace/agent")
from unittest import mock
import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import _delivered_shot

for index in (17, 19):
    seen = []
    orig = pr._dressing_rects
    def spy(pkg, camera, W, H, _seen=seen):
        rects = orig(pkg, camera, W, H)
        _seen.extend(rects)
        return rects
    package, shot = _delivered_shot(index, job="req_db6a67ff9ca3")
    out = f"/home/hatch/workspace/acceptance_loop/r22_pot_stills_{index}"
    with mock.patch.object(pr, "_dressing_rects", spy):
        res = _render_shot({"shot": shot, "package": package,
                            "out_dir": out, "still_only": True})
    ids = sorted(r["id"] for r in seen)
    pots = [i for i in ids if i.startswith("hanging_pot")]
    print(f"shot #{index}: {len(ids)} rects, hanging pots in rects: {pots}")
    print("  head_clearance:", res.get("head_clearance"))
    print("  still:", res.get("still"))
