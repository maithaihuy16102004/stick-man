"""Measure the Phase 2 fixes on REAL pipeline renders (no engine edits).

Usage: python3 measure_phase2.py <job_dir> <label>
  <job_dir> contains frames/motion_report.json + frames/shot_XXX/fNNNN.png
  <label>   e.g. testc_phase2 / chiecvi_phase2

Measurements (same methods as Phase 1's measure_v12.py, so before/after
numbers are directly comparable):
  1. Head diameter (cream-blob width) per frame for the bend_pick shot
     and the two-shot: size in px, % of frame height, and constancy
     (max-min across the shot -- the zoom pump shows up as a 130px swing).
  2. Bus features on the board shot's middle frame, sampled at the
     CAM-projected overlay positions (wheel hub, headlight, sign,
     stripe, door) -- the same positions the F6 regression test uses.
  3. Applied scale per shot from the motion report (last-frame scale).

Writes <label>_measure.json next to this script.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.product_renderer import (
    BUS_BODY_CENTER, BUS_BODY_SIZE, BUS_WHEEL_X, BUS_DOOR_X, CAM)
from ai_clip_studio.animation.rig import HEAD_RATIO  # noqa: F401  (pin 0.34)

HERE = Path(__file__).resolve().parent


def cream_blobs(img):
    """Cream face-blob bounding boxes (R>235, G>230, B>215), 4-connected."""
    from scipy import ndimage
    arr = np.asarray(img.convert("RGB")).astype(int)
    mask = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 230) & (arr[:, :, 2] > 215)
    lab, n = ndimage.label(mask)
    blobs = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= 500:  # a face is thousands of px; rain specks are not
            blobs.append((int(xs.min()), int(xs.max()),
                          int(ys.min()), int(ys.max()), len(xs)))
    return sorted(blobs, key=lambda b: -b[4])


def head_series(shot_dir):
    """Cream-blob widths, sampled every 4th frame (6 fps -- a zoom pump
    lasting half a second spans 3 samples). Largest blob per frame."""
    frames = sorted(shot_dir.glob("f*.png"))[::4]
    widths, heights = [], []
    for f in frames:
        blobs = cream_blobs(Image.open(f))
        if blobs:
            x0, x1, y0, y1, _ = blobs[0]
            widths.append(x1 - x0 + 1)
            heights.append(y1 - y0 + 1)
    return sorted(shot_dir.glob("f*.png")), widths, heights


def bus_features(frame_path):
    """Sample the F6 overlay features at the EXACT positions
    _draw_bus_details draws them (same CAM.project calls, same
    fractions). Returns raw sampled colours -- the caller judges
    them against the known overlay colours, noting that a boarding
    character may occlude a feature."""
    img = Image.open(frame_path).convert("RGB")
    arr = np.asarray(img).astype(int)
    W, H = 1920, 1080
    cx, cy, cz = BUS_BODY_CENTER
    sx_, sy_, sz_ = BUS_BODY_SIZE
    zf = cz + sz_ / 2.0
    pts = [CAM.project((cx + dx * sx_ / 2.0, cy + dy * sy_ / 2.0, zf), W, H)
           for dx in (-1, 1) for dy in (-1, 1)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    w, h = right - left, bottom - top

    def sample(px, py, r=3):
        px, py = int(round(px)), int(round(py))
        patch = arr[max(0, py - r):py + r + 1, max(0, px - r):px + r + 1]
        return [round(float(v), 1) for v in patch.mean(axis=(0, 1))] if patch.size else []

    out = {"bus_bbox": [round(left), round(right), round(top), round(bottom)]}
    # Wheels: hubcap centres, colour (200,205,215).
    for i, wx in enumerate(BUS_WHEEL_X):
        wcx, _, _, _ = CAM.project((wx, 0.15, zf), W, H)
        wcy = bottom - 0.02 * h
        out[f"wheel{i}_hub"] = sample(wcx, wcy, 2)
        out[f"wheel{i}_at"] = [round(wcx), round(wcy)]
    # Headlight centre, colour (255,244,200).
    hlx, hly = left + 0.045 * w, bottom - 0.10 * h
    out["headlight"] = sample(hlx, hly, 2)
    # Taillight, colour (255,80,70).
    out["taillight"] = sample(right - 0.05 * w, hly, 2)
    # Sign, colour (255,200,90) -- sample off-centre (left quarter)
    # to avoid the "01" glyphs.
    sx0, sy0 = left + 0.05 * w, top + 0.06 * h
    out["sign"] = sample(sx0 + 0.03 * w, sy0 + 0.037 * h, 2)
    # Stripe, colour (220,230,240) -- sample at 3/4 width (away from
    # the door and the boarding character's start side).
    out["stripe"] = sample(left + 0.75 * w, top + 0.52 * h + 0.027 * h, 2)
    # Door frame (left edge), colour (220,230,240).
    dx0, _, _, _ = CAM.project((BUS_DOOR_X - 0.25, 0.2, zf), W, H)
    _, dy0, _, _ = CAM.project((BUS_DOOR_X, 1.6, zf), W, H)
    _, dy1, _, _ = CAM.project((BUS_DOOR_X, 0.2, zf), W, H)
    out["door_frame"] = sample(dx0, (dy0 + dy1) / 2, 1)
    return out


def main():
    job_dir = Path(sys.argv[1])
    label = sys.argv[2]
    frames_dir = job_dir / "frames"
    report = json.loads((frames_dir / "motion_report.json").read_text())
    shots = report["shots"] if isinstance(report, dict) else report
    # Action cues live in animation_plan.json, not the motion report.
    plan_path = job_dir / "animation_plan.json"
    cues_by_index = {}
    if plan_path.exists():
        plan = json.loads(plan_path.read_text())
        for i, s in enumerate(plan):
            cues_by_index[i] = list(s.get("action_cues") or [])
    result = {"label": label, "job": str(job_dir), "shots": {}}
    for shot in shots:
        idx = shot.get("index")
        cues = cues_by_index.get(idx, shot.get("action_cues") or [])
        kind = shot.get("kind")
        sdir = frames_dir / f"shot_{idx:03d}"
        if not sdir.exists():
            continue
        entry = {"kind": kind, "cues": cues,
                 "applied_scale": shot.get("applied_scale")}
        frames, widths, heights = head_series(sdir)
        if widths:
            entry["n_frames"] = len(frames)
            entry["head_w_min"] = min(widths)
            entry["head_w_max"] = max(widths)
            entry["head_w_mean"] = round(sum(widths) / len(widths), 1)
            entry["head_w_spread"] = max(widths) - min(widths)
            entry["head_pct_frame_h_max"] = round(100 * max(widths) / 1080, 1)
        if "board" in cues or "bus" in cues:
            # First frame (bus fully visible) + middle frame (boarding
            # character may occlude part of it).
            entry["bus_first"] = bus_features(frames[0])
            entry["bus_mid"] = bus_features(frames[len(frames) // 2])
            entry["bus_frames"] = [frames[0].name,
                                   frames[len(frames) // 2].name]
        result["shots"][f"shot_{idx:03d}"] = entry
    out = HERE / f"{label}_measure.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"wrote {out}")
    for name, e in result["shots"].items():
        print(name, e.get("kind"), e.get("cues"),
              "scale", e.get("applied_scale"),
              "head", e.get("head_w_min"), "-", e.get("head_w_max"),
              "spread", e.get("head_w_spread"))


if __name__ == "__main__":
    main()
