"""Proof renders for the light-payoff system (round-2 system 5).

Garden CRACK burst (milestone frames) + forge strike reaction +
forge ACTIVATE sustain. Prints effect records + warmth numbers;
the frames themselves are the verdict (look at them).
"""

import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from PIL import Image  # noqa: E402

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    _render_shot, plan_shots)
from ai_clip_studio.studio_script_v1 import (  # noqa: E402
    parse_studio_script_v1)
from ai_clip_studio.studio_script_v1_adapter import (  # noqa: E402
    adapt_document)
from ai_clip_studio.tests.test_insert_two_pass import (  # noqa: E402
    EXAMPLES, _zeus_package_and_shots)

ROOT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop"
            "/round2/effects_proof")
FIXTURE = Path("/home/hatch/workspace/agent/ai_clip_studio/tests"
               "/fixtures/unseen_garden_key.studio.md")


def compile_package(package, n_lines):
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(n_lines)])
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
    return shots


def warmth(img, box):
    data = list(img.crop(box).convert("RGB").getdata())
    return sum(r - b for r, _g, b in data) / max(len(data), 1)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)

    # --- 1. Garden CRACK burst -------------------------------------
    text = FIXTURE.read_text(encoding="utf-8")
    anchor = "* Bà Tư cúi xuống nhặt chìa khóa lên."
    text = text.replace(
        anchor, anchor + "\n* Chìa khóa nứt ra, ánh sáng tỏa ra.", 1)
    package = adapt_document(parse_studio_script_v1(text))
    shots = compile_package(package, 5)
    shot = next(s for s in shots
                if s.get("directive_shot_id") == "SC01_SH03")
    crack = next(e for e in package["compiled_actions"]["events"]
                 if e["action_type"] == "CRACK")
    out = ROOT / "garden_crack"
    result = _render_shot(
        {"shot": shot, "package": package, "out_dir": str(out)})
    print("CRACK records:", result["effect_records"])
    print("CRACK fallback:", result["action_dispatch_fallback"])
    start, end = float(crack["start_time"]), float(crack["end_time"])
    t0 = float(shot.get("start_sec", start))
    pre_f = 5
    peak_f = int((start + 0.7 * (end - start) - t0) * 24)
    end_f = result["n_frames"] - 1
    print("frames: pre", pre_f, "peak", peak_f, "end", end_f)
    sdir = out / f"shot_{shot['index']:03d}"
    tel = result["grip_telemetry"]
    draws = [d for d in tel[peak_f]["draws"]
             if d.get("pid") == "prop_key"]
    kx, ky = draws[0]["x"], draws[0]["y"]
    box = (kx - 60, ky - 60, kx + 60, ky + 60)
    for label, fi in (("pre", pre_f), ("peak", peak_f),
                      ("end", end_f)):
        img = Image.open(sdir / f"f{fi:04d}.png")
        print(f"  {label} f{fi}: key warmth "
              f"{warmth(img, box):.1f} (key at {kx:.0f},{ky:.0f})")
    # Milestone sheet: pre / peak / end side by side.
    sheet = Image.new("RGB", (1920 * 3 // 2, 540), (0, 0, 0))
    for i, fi in enumerate((pre_f, peak_f, end_f)):
        img = Image.open(sdir / f"f{fi:04d}.png").resize((960, 540))
        sheet.paste(img, (i * 960, 0))
    sheet.save(ROOT / "crack_sheet.png")
    print("saved crack_sheet.png")

    # --- 2. Forge strike reaction ----------------------------------
    package, shots = _zeus_package_and_shots()
    shot = next(s for s in shots
                if s.get("directive_shot_id") == "SC08_SH01")
    out = ROOT / "forge_strike"
    result = _render_shot(
        {"shot": shot, "package": package, "out_dir": str(out)})
    print("STRIKE records:", result["effect_records"])
    strikes = [e for e in package["compiled_actions"]["events"]
               if e["action_type"] == "HAMMER_STRIKE"
               and e.get("shot_id") == "SC08_SH01"]
    start = float(strikes[0]["start_time"])
    t0 = float(shot.get("start_sec", start))
    strike_f = int((start + 0.45 - t0) * 24)
    print("frames: pre 2, strike", strike_f)
    sdir = out / f"shot_{shot['index']:03d}"
    sheet = Image.new("RGB", (1920, 540), (0, 0, 0))
    for i, fi in enumerate((2, strike_f)):
        img = Image.open(sdir / f"f{fi:04d}.png").resize((960, 540))
        sheet.paste(img, (i * 960, 0))
    sheet.save(ROOT / "strike_sheet.png")
    print("saved strike_sheet.png")

    # --- 3. Forge ACTIVATE sustain ---------------------------------
    text = (EXAMPLES
            / "zeus_ep01_fall_of_cronus.studio.md").read_text(
                encoding="utf-8")
    anchor = "* Một người giữ vật liệu."
    text = text.replace(anchor, anchor + "\n* Tôi kích hoạt lò rèn.",
                        1)
    package = adapt_document(parse_studio_script_v1(text))
    shots = compile_package(package, 40)
    shot = next(s for s in shots
                if s.get("directive_shot_id") == "SC08_SH01")
    out = ROOT / "forge_activate"
    result = _render_shot(
        {"shot": shot, "package": package, "out_dir": str(out)})
    print("ACTIVATE records:", result["effect_records"])
    sdir = out / f"shot_{shot['index']:03d}"
    last = result["n_frames"] - 1
    Image.open(sdir / f"f{last:04d}.png").save(
        ROOT / "activate_sustain.png")
    print("saved activate_sustain.png (frame", last, ")")


if __name__ == "__main__":
    main()
