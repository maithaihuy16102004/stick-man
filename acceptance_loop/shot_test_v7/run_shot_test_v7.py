#!/usr/bin/env python3
"""Shot/framing test v7 -- PROOF that the safe_frame planner fix works
on REAL frames.

Inputs: the Chiếc Ví v4 (22 shots) + Eiffel v5 (14 shots) shot lists,
reconstructed by audit_animation_v7/framing_data.py (the same
reconstruction the v6 framing audit and the v7 rubric use, so the
before/after comparison is apples-to-apples).

For each shot that was defective under the OLD planner we render TWO
crops of the same real motion-test-v7 frame:
  BEFORE -- old planner: validate_framing() (shift-only) + apply_camera()
            at the planned scale (the v4/v5 behaviour).
  AFTER  -- v7 planner: CameraPlanner.safe_frame() (zoom-out ladder +
            other fully-in-or-out) + apply_camera_safe().
The framing decisions come from the rubric's own old_frame_fn /
new_frame_fn, so the shot test and the rubric A-scores agree exactly.

The base frame is a real v7 motion-test frame (same scene the
characters were rendered in): frame 24 (walk), 96 (kneel) or 150
(handover/wave) depending on the shot's scene number, so the crop
shows the characters roughly where the reconstruction puts them.

Outputs (in this dir):
  shot_test_v7_before_after.png -- contact sheet: every defective
    shot, before crop over after crop, labelled with video/scene/type
    and scale.
  headroom.json -- per-shot headroom (topmost subject head's clearance
    from the crop top, as a fraction of crop height) for the rubric's A9.
  shot_test_report.json -- per-shot: before issues, after issues,
    scale before/after, headroom after.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop/audit_animation_v7")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ai_clip_studio.camera_planner import (  # noqa: E402
    apply_camera, apply_camera_safe)
from framing_data import all_entries, crop_rect  # noqa: E402
from rubric_v7 import old_frame_fn, new_frame_fn  # noqa: E402

ACC = Path("/home/hatch/workspace/acceptance_loop")
OUT = ACC / "shot_test_v7"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080

SMALL = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)


def _frame_for(entry):
    """Real v7 motion-test frame for the shot's scene: S1/S2 walk
    (frame 24, Minh mid-walk), S3 kneel (frame 96), S4+ handover/wave
    (frame 150, both visible). Eiffel scenes map the same way."""
    scene = entry["shot"].get("scene_number", 1)
    if scene in (1, 2):
        return 24
    if scene == 3:
        return 96
    return 150


def _label(entry):
    s = entry["shot"]
    return (f"{entry['video']} S{s.get('scene_number','?')} "
            f"{s.get('shot_type','?')} @{s.get('start','?')}s")


def _tile(crop, tag, scale, issues):
    t = crop.resize((640, 360))
    d = ImageDraw.Draw(t)
    d.rectangle([0, 0, 640, 44], fill=(0, 0, 0))
    d.text((8, 6), f"{tag}  x{scale}", font=SMALL, fill=(255, 255, 255))
    status = "OK" if not issues else f"{len(issues)} issue(s)"
    d.text((8, 330), status, font=SMALL,
           fill=(0, 255, 0) if not issues else (255, 80, 80))
    return t


def _headroom(entry, after_focus, after_scale):
    """Topmost subject head's clearance from the after-crop's top edge,
    as a fraction of the crop height (rubric A9). The crop window is
    crop_rect(shot, focus, scale) in full-frame coords."""
    rect = crop_rect(entry["shot"], after_focus, after_scale)
    left, top, right, bottom = rect
    ch = bottom - top
    best = None
    for s in entry["subjects"]:
        frac = (s["head_y"] - top) / ch
        if best is None or frac < best:
            best = frac
    return None if best is None else round(float(best), 3)


def run():
    entries = all_entries()
    # Defective under the OLD planner (same definition as the rubric).
    defective = []
    for e in entries:
        issues, _f, _s = old_frame_fn(
            e["shot"], e["focus"], e["subjects"], e["others"])
        if issues:
            defective.append((e, issues))
    print(f"defective under old planner: {len(defective)} of {len(entries)}")
    before_tiles, after_tiles, report = [], [], []
    for e, b_issues in defective:
        shot, focus = e["shot"], e["focus"]
        frame_no = _frame_for(e)
        base = Image.open(
            ACC / f"motion_test_v7/frames/f{frame_no:04d}.png").convert("RGB")
        b_issues2, b_focus, b_scale = old_frame_fn(
            shot, focus, e["subjects"], e["others"])
        b_crop = apply_camera(base, shot, b_focus)
        a_issues, a_focus, a_scale = new_frame_fn(
            shot, focus, e["subjects"], e["others"])
        a_crop, a_shot, a_focus2, a_notes = apply_camera_safe(
            base, shot, focus, e["subjects"], e["others"])
        assert a_scale == a_shot["camera"]["scale"], (
            a_scale, a_shot["camera"]["scale"])
        headroom = _headroom(e, a_focus2, a_scale)
        report.append({
            "video": e["video"], "scene": shot.get("scene_number"),
            "shot_type": shot.get("shot_type"), "start": shot.get("start"),
            "scale_before": b_scale, "scale_after": a_scale,
            "before_issues": b_issues2, "after_issues": a_issues,
            "headroom_frac_after": headroom, "frame": frame_no,
        })
        before_tiles.append(_tile(b_crop, "BEFORE", b_scale, b_issues2))
        after_tiles.append(_tile(a_crop, "AFTER", a_scale, a_issues))
    # Contact sheet: before over after per shot, 3 per row. Each
    # shot block is 800 px tall: a 36 px label strip (shot id) on
    # top, then the before tile, a 44 px gap, then the after tile.
    # (The first version drew the shot label at the same y as the
    # tile's own BEFORE/AFTER bar, so the two texts overlapped.)
    cols = 3
    rows = (len(defective) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 640, rows * 800), (20, 20, 24))
    d = ImageDraw.Draw(sheet)
    for i, (e, _b) in enumerate(defective):
        r, c = divmod(i, cols)
        x, y = c * 640, r * 800
        d.text((x + 8, y + 6), _label(e), font=SMALL,
               fill=(255, 255, 255))
        sheet.paste(before_tiles[i], (x, y + 36))
        sheet.paste(after_tiles[i], (x, y + 440))
    sheet.save(OUT / "shot_test_v7_before_after.png")
    headrooms = {f"{r['video']}/S{r['scene']}/{r['shot_type']}@{r['start']}":
                 r["headroom_frac_after"] for r in report}
    # The rubric's A9 reads the minimum headroom across all
    # after-crops (a close-up must leave >= 5% of the crop height
    # above the topmost subject head). None values (a shot with no
    # measurable subject) are excluded, never counted as 0.
    _vals = [v for v in headrooms.values() if v is not None]
    headrooms["min_headroom_frac"] = (
        round(min(_vals), 3) if _vals else None)
    headrooms["n_measured"] = len(_vals)
    (OUT / "headroom.json").write_text(json.dumps(headrooms, indent=2))
    (OUT / "shot_test_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))
    n_fixed = sum(1 for r in report if not r["after_issues"])
    n_zoomed = sum(1 for r in report
                   if r["scale_after"] != r["scale_before"])
    print(f"after safe_frame: {n_fixed}/{len(report)} clean, "
          f"{n_zoomed} zoomed out")
    print("sheet:", OUT / "shot_test_v7_before_after.png")
    return report


if __name__ == "__main__":
    run()
