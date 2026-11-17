"""Framing proof: wallet close-up (D1), map shot with forced visible
cast (D2), map shot with subtitle (D4). Renders stills through the
real _render_shot path and assembles a labeled sheet."""
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import (
    _anchor_tier_for_shot,
    _render_shot,
    _shot_action_events,
    plan_shots,
)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

ROOT = Path("/home/hatch/workspace/agent")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round1")
OUT.mkdir(parents=True, exist_ok=True)


def build():
    text = (ROOT / "examples/hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(9)])
    for i, s in enumerate(shots):
        s["index"] = i
    spans = {}
    clock = 0.0
    for s in shots:
        did = s.get("directive_shot_id")
        if did:
            span = spans.setdefault(str(did), [clock, clock])
            span[1] = clock + float(s["duration"])
        clock += float(s["duration"])
    events, unsupported = compile_actions(
        package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None,
    }
    return package, shots


def render_still(package, shot, tmp):
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": tmp, "still_only": True})
    path = Path(tmp) / f"shot_{shot['index']:03d}" / "still.png"
    return Image.open(path).convert("RGB"), report


def main():
    package, shots = build()
    hitler = next(c["name"] for c in package["characters"]
                  if "Hitler" in c["name"])
    wallet_shot = None
    map_shot = None
    for shot in shots:
        _, events, _, _, _, _ = _shot_action_events(
            package, shot, float(shot["duration"]))
        if wallet_shot is None and _anchor_tier_for_shot(
                events, shot) == "head_hands":
            wallet_shot = dict(shot)
            wallet_shot["shot_type"] = "close_up"
        traits = shot.get("v1_location") or {}
        if map_shot is None and traits.get("type") == (
                "Historical animated map"):
            map_shot = dict(shot)
    assert wallet_shot is not None and map_shot is not None
    map_forced = dict(map_shot)
    map_forced["visible"] = [hitler]
    map_forced["text"] = ""
    map_sub = dict(map_shot)
    map_sub["text"] = "Cuối năm 1914, châu Âu chìm trong khói lửa."
    cases = [
        ("D1 wallet close_up (tier=head_hands)", wallet_shot),
        ("D2 map + forced visible cast", map_forced),
        ("D4 map + subtitle (lift=80)", map_sub),
    ]
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    W, H = 960, 540
    sheet = Image.new("RGB", (W, H * 3 + 90), (20, 34, 43))
    draw = ImageDraw.Draw(sheet)
    with tempfile.TemporaryDirectory() as tmp:
        for i, (label, shot) in enumerate(cases):
            img, report = render_still(package, shot, tmp)
            print(label, "-> tier=", report["anchor_tier"],
                  "scale=", report["applied_scale"],
                  "suppressed=", report["characters_suppressed_for_map"],
                  "lift=", report["subtitle_lift_px"])
            y = i * (H + 30)
            draw.text((10, y + 4), label, fill=(255, 255, 255),
                      font=font)
            sheet.paste(img.resize((W, H)), (0, y + 30))
    out = OUT / "framing_proof_d1_d2_d4.png"
    sheet.save(out)
    print("SAVED", out)


if __name__ == "__main__":
    main()
