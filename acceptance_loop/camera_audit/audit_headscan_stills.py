"""W8 head-width stability, grounded version: render the same shot as
stills at three durations (different poses/times, same camera) and
measure the head outline width in a tight window around the still's
OWN head joint (coordinates map directly for stills). Verifies the
no-zoom-pump claim (F2) per shot type. Overlays verify the detector.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")

from PIL import Image, ImageDraw  # noqa: E402

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.camera_planner import head_width_stability  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

REPO = Path("/home/hatch/workspace/video-16x9-v2")
OUT = Path("/home/hatch/workspace/acceptance_loop/camera_audit")
TMP = OUT / "headscan_stills"


def scan_head(img, cx, cy):
    arr = np.asarray(img.convert("RGB")).astype(np.int16)
    dark = arr.max(axis=2) < 120
    x0w, x1w = int(max(0, cx - 200)), int(min(1920, cx + 200))
    y0w, y1w = int(max(0, cy - 200)), int(min(1080, cy + 200))
    rows = []
    for y in range(y0w, y1w):
        xs = np.flatnonzero(dark[y, x0w:x1w]) + x0w
        if len(xs) < 2:
            continue
        breaks = np.flatnonzero(np.diff(xs) > 4)
        starts = np.concatenate([[xs[0]], xs[breaks + 1]])
        ends = np.concatenate([xs[breaks], [xs[-1]]])
        if len(starts) < 2:
            continue
        gap = ends[-1] - starts[0]
        if 80 <= gap <= 450:
            rows.append((y, int(starts[0]), int(ends[-1]), int(gap)))
    if not rows:
        return None
    best, run = [], []
    for row in rows:
        if run and row[0] != run[-1][0] + 1:
            if len(run) > len(best):
                best = run
            run = []
        run.append(row)
    if len(run) > len(best):
        best = run
    if len(best) < 15:
        return None
    return (int(np.median([r[1] for r in best])),
            int(np.median([r[2] for r in best])),
            best[0][0], best[-1][0],
            float(np.median([r[3] for r in best])))


def main() -> None:
    text = (REPO / "examples/hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0} for i in range(9)])
    for i, shot in enumerate(shots):
        shot["index"] = i
    spans: dict[str, list] = {}
    for shot in shots:
        did = shot.get("directive_shot_id")
        if did:
            slot = spans.setdefault(str(did),
                                    [shot["start_sec"], shot["start_sec"]])
            slot[1] = shot["start_sec"] + float(shot["duration"])
    events, unsupported = compile_actions(package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None}
    TMP.mkdir(parents=True, exist_ok=True)
    report, overlays = {}, []
    for idx in (1, 4, 10):
        boxes = []
        for dur in (1.5, 3.0, 4.5):
            shot = dict(shots[idx])
            shot["duration"] = dur
            result = _render_shot({"shot": shot, "package": package,
                                   "out_dir": str(TMP), "still_only": True})
            still_path = result.get("still")
            joints = result.get("joints_last_frame") or {}
            head = None
            for joints_now in joints.values():
                if isinstance(joints_now, dict) and "head" in joints_now:
                    head = joints_now["head"]
                    break
            img = Image.open(still_path).convert("RGB")
            found = scan_head(img, head[0], head[1]) if head else None
            if found is None:
                print(f"shot {idx} dur {dur}: head NOT FOUND "
                      f"(joint {head})")
                boxes.append(None)
                continue
            x0, x1, y0, y1, w = found
            boxes.append([x0, x1])
            overlay = img.copy()
            ImageDraw.Draw(overlay).rectangle(
                [x0, y0, x1, y1], outline=(255, 0, 0), width=6)
            overlays.append((f"shot{idx}_d{dur}", overlay))
            print(f"shot {idx} dur {dur}: head width {w:.1f} "
                  f"(scale {result.get('applied_scale')})")
        stability = head_width_stability([b for b in boxes if b])
        report[idx] = {"boxes": boxes, "stability": stability,
                       "shot_type": shots[idx]["shot_type"]}
        print(f"shot {idx} stability: {stability}")
    sheet = Image.new("RGB", (960 * 3, 540 * 3), "white")
    for i, (_label, im) in enumerate(overlays):
        sheet.paste(im.resize((960, 540)), ((i % 3) * 960, (i // 3) * 540))
    sheet.save(OUT / "headscan_stills_overlays.png")
    (OUT / "headscan_stills.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")
    print("wrote headscan_stills_overlays.png + headscan_stills.json")


if __name__ == "__main__":
    main()
