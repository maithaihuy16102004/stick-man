"""W8 head-width scan: measure the rendered head's pixel width on real
frames, with the search window grounded in the still render's joints
(the same staging/camera as the video path). The detector finds the
head outline (leftmost/rightmost dark clusters per row) and is
verified visually via overlay sheets before any number is trusted.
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
SEQ = Path("/home/hatch/workspace/acceptance_loop/camera_audit/sequences")
OUT = Path("/home/hatch/workspace/acceptance_loop/camera_audit")
TMP = OUT / "headscan_tmp"


def scan_head(img: Image.Image, cx: float, cy: float):
    """Find the head outline near (cx, cy). Returns (x0, x1, y0, y1)
    or None."""
    arr = np.asarray(img.convert("RGB")).astype(np.int16)
    # The head outline is dark NAVY (blue channel ~85), not near-black,
    # so the test is max-channel darkness, not all-channels < 80 (which
    # caught only the eyes/moustache).
    dark = arr.max(axis=2) < 120
    x0w, x1w = int(max(0, cx - 280)), int(min(1920, cx + 280))
    y0w, y1w = int(max(0, cy - 320)), int(min(1080, cy + 320))
    rows = []
    for y in range(y0w, y1w):
        xs = np.flatnonzero(dark[y, x0w:x1w]) + x0w
        if len(xs) < 2:
            continue
        # Cluster with gap > 4.
        breaks = np.flatnonzero(np.diff(xs) > 4)
        starts = np.concatenate([[xs[0]], xs[breaks + 1]])
        ends = np.concatenate([xs[breaks], [xs[-1]]])
        if len(starts) < 2:
            continue
        gap = ends[-1] - starts[0]
        if 120 <= gap <= 450:
            rows.append((y, int(starts[0]), int(ends[-1]), gap))
    if not rows:
        return None
    # Longest consecutive run of rows with consistent edges.
    best, run = [], []
    for row in rows:
        if run and row[0] != run[-1][0] + 1:
            if len(run) > len(best):
                best = run
            run = []
        run.append(row)
    if len(run) > len(best):
        best = run
    if len(best) < 20:
        return None
    widths = [r[3] for r in best]
    lefts = [r[1] for r in best]
    rights = [r[2] for r in best]
    return (int(np.median(lefts)), int(np.median(rights)),
            best[0][0], best[-1][0], float(np.median(widths)))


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
    report = {}
    overlays = []
    for idx in (1, 4, 10):
        shot = shots[idx]
        still = _render_shot({"shot": shot, "package": package,
                              "out_dir": str(TMP), "still_only": True})
        joints = (still.get("joints_last_frame") or {})
        head = None
        for _name, joints_now in joints.items():
            if isinstance(joints_now, dict) and "head" in joints_now:
                head = joints_now["head"]
                break
        if head is None:
            print(f"shot {idx}: no head joint in still return; skipped")
            continue
        frames = sorted((SEQ / f"shot_{idx:03d}").glob("f*.png"))
        picks = [0, len(frames) // 2, len(frames) - 1]
        boxes, widths = [], []
        for fi in picks:
            img = Image.open(frames[fi]).convert("RGB")
            found = scan_head(img, head[0], head[1])
            if found is None:
                print(f"shot {idx} frame {fi}: head NOT FOUND")
                boxes.append(None)
                continue
            x0, x1, y0, y1, w = found
            boxes.append([x0, x1, y0, y1])
            widths.append(w)
            overlay = img.copy()
            draw = ImageDraw.Draw(overlay)
            draw.rectangle([x0, y0, x1, y1], outline=(255, 0, 0), width=6)
            overlays.append((f"shot{idx}_f{fi}", overlay))
            print(f"shot {idx} frame {fi}: head x[{x0},{x1}] "
                  f"y[{y0},{y1}] width {w:.1f}")
        stability = head_width_stability(
            [(b[0], b[1]) for b in boxes if b]) if widths else None
        report[idx] = {"head_joint": head, "boxes": boxes,
                       "widths": widths, "stability": stability}
        print(f"shot {idx} stability: {stability}")
    sheet = Image.new("RGB", (960 * 3, 540 * 3), "white")
    for i, (label, im) in enumerate(overlays):
        sheet.paste(im.resize((960, 540)), ((i % 3) * 960, (i // 3) * 540))
    sheet.save(OUT / "headscan_overlays.png")
    (OUT / "headscan.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")
    print("wrote headscan_overlays.png + headscan.json")


if __name__ == "__main__":
    main()
