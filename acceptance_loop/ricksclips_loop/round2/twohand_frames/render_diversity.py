"""Two-hand frame-diversity set (round 2, frame-first verification).

Renders the two-hand handling across different characters, actions
and angles from REAL scripts, so the verdict comes from looking at
frames -- not from the test suite. Outputs one directory per shot
under this folder; a contact sheet is composed at the end.
"""

import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from PIL import Image

from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.tests.test_insert_two_pass import (
    _zeus_package_and_shots)
from ai_clip_studio.tests.test_hero_prop_insert import (
    _ep1_package_and_shots)

BASE = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop"
            "/round2/twohand_frames")
BASE.mkdir(parents=True, exist_ok=True)

FIXTURE = Path("/home/hatch/workspace/agent/ai_clip_studio/tests"
               "/fixtures/unseen_garden_key.studio.md")


def _render(name, shot, package):
    out = BASE / name
    result = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(out)})
    frames = sorted(out.rglob("f*.png"))
    print(f"{name}: {len(frames)} frames, "
          f"shot={shot.get('directive_shot_id')} "
          f"type={shot.get('shot_type')}")
    return result, frames


# 1. Zeus SC03_SH04: Cronus (giant) receives the bundle with both
#    hands -- medium two-shot, transfer pair animation.
zpkg, zshots = _zeus_package_and_shots()
zshot = next(s for s in zshots
             if s.get("directive_shot_id") == "SC03_SH04")
_render("zeus_receive", zshot, zpkg)

# 2. Ep1 wallet open: "Mở ví bằng hai tay" -- close control case.
epkg, eshots = _ep1_package_and_shots()
eshoot = next(s for s in eshots
              if s.get("directive_shot_id") == "SC01_SH02")
_render("ep1_wallet_open", eshoot, epkg)

# 3. Garden fixture: Ba Tu lifts the key with both hands -- medium
#    shot, elderly character, lift from the pocket.
text = FIXTURE.read_text(encoding="utf-8")
anchor = "* Bà Tư hơi cúi đầu suy nghĩ."
text = text.replace(
    anchor, anchor + "\n* Bà Tư nhấc chìa khóa lên bằng hai tay.", 1)
fpackage = adapt_document(parse_studio_script_v1(text))
fshots = plan_shots(
    fpackage, [{"line_index": i + 1, "duration": 3.0}
               for i in range(5)])
for i, s in enumerate(fshots):
    s["index"] = i
spans = {}
clock = 0.0
for s in fshots:
    did = s.get("directive_shot_id")
    if did:
        span = spans.setdefault(str(did), [clock, clock])
        span[1] = clock + float(s["duration"])
    clock += float(s["duration"])
events, unsupported = compile_actions(
    fpackage, timeline={"spans": spans})
fpackage["compiled_actions"] = {
    "events": events, "unsupported": unsupported,
    "spans_supplied": True, "compile_error": None,
}
fshot = next(s for s in fshots
             if s.get("directive_shot_id") == "SC01_SH01")
_render("garden_lift", fshot, fpackage)

# Contact sheet: mid + late frame of each shot, stacked.
picks = []
for name in ("zeus_receive", "ep1_wallet_open", "garden_lift"):
    frames = sorted((BASE / name).rglob("f*.png"))
    picks.append(frames[len(frames) // 2])
    picks.append(frames[-1])
imgs = [Image.open(p) for p in picks]
w, h = imgs[0].size
scale = 640 / w
tw, th = 640, int(h * scale)
sheet = Image.new("RGB", (tw, th * len(imgs)), "white")
for i, im in enumerate(imgs):
    sheet.paste(im.resize((tw, th)), (0, i * th))
sheet.save(BASE / "sheet.png")
print("sheet:", BASE / "sheet.png")
