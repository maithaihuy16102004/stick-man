"""R16 probe: head rim-diff step structure on DELIVERED Loop 01
shot #14 frames (R15-D1 / R4-A5), for R16 job req_91d34c59d0c3
with the R15 job req_fda6b9c59f7e as control.

Method (the validated R16-3 method, applied to delivered
frames, NOT a re-render): 600x600 crop centred on Linh's head
(centre measured from the delivered pixels: largest cream
face-fill component in the left region of frame 0); per-pair
diff = sum |frame_t - frame_{t+1}| over the crop with the
feature box [190:410, 210:390] (eyes/brows/mouth) and the scarf
rows [500:600] masked to zero. Frozen = diff EXACTLY 0 (the
parent's regression definition). Wall-static control: a
wall-only patch inside the crop must read diff 0 on every pair
(fixed camera). Visual strips govern where numbers disagree.

Outputs: rimdiff.json, rimdiff.csv, overlay + strip PNGs.
"""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

FACE = np.array([247, 243, 232])
OUT = Path(__file__).resolve().parent
JOBS = {
    "R16": Path("/home/hatch/workspace/agent/jobs/req_91d34c59d0c3/frames/shot_014"),
    "R15": Path("/home/hatch/workspace/agent/jobs/req_fda6b9c59f7e/frames/shot_014"),
}


def head_centre(frame0):
    a = np.asarray(frame0.convert("RGB")).astype(int)
    cream = (np.abs(a - FACE).sum(axis=2) < 40)
    # Left region only: Linh's head (Ông Ba / Bé Nam are right).
    cream[:, 750:] = False
    cream[:120, :] = False
    cream[750:, :] = False
    lab, n = ndimage.label(cream)
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    cx, cy = int(xs.mean()), int(ys.mean())
    r = int((xs.max() - xs.min()) / 2)
    return cx, cy, r, (int(xs.min()), int(ys.min()),
                       int(xs.max()), int(ys.max()))


def run(tag, shot_dir):
    frames = sorted(shot_dir.glob("f*.png"))
    assert len(frames) == 86, (tag, len(frames))
    f0 = Image.open(frames[0])
    cx, cy, r, bbox = head_centre(f0)
    bx, by = max(0, cx - 300), max(0, cy - 300)
    # Wall patch (screen coords): plain wall inside the crop's
    # upper right, verified wall-only on f0 by the overlay.
    wall = (660, 150, 750, 280)  # x0,y0,x1,y1 screen
    wx0, wy0 = wall[0] - bx, wall[1] - by
    wx1, wy1 = wall[2] - bx, wall[3] - by
    diffs, wall_max = [], 0
    prev = None
    crops = []
    for i, fp in enumerate(frames):
        a = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        a = a[by:by + 600, bx:bx + 600]
        if prev is not None:
            dd = np.abs(a - prev).sum(axis=2)
            wall_max = max(wall_max, int(dd[wy0:wy1, wx0:wx1].max()))
            dd[190:410, 210:390] = 0
            dd[500:600, :] = 0
            diffs.append(int(dd.sum()))
        prev = a
        if i % 6 == 0:
            crops.append(a)
    diffs = np.array(diffs)
    # Overlay: box + masks on f0.
    ov = f0.convert("RGB").copy()
    d = ImageDraw.Draw(ov)
    d.rectangle([bx, by, bx + 600, by + 600], outline=(255, 0, 0),
                width=4)
    d.rectangle([bx + 210, by + 190, bx + 390, by + 410],
                outline=(0, 255, 0), width=3)
    d.rectangle([bx, by + 500, bx + 600, by + 600],
                outline=(0, 200, 255), width=3)
    d.rectangle(list(wall), outline=(255, 255, 0), width=3)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 0, 255),
              width=3)
    ov.save(OUT / f"rimdiff_overlay_{tag}.png")
    # Strip: head crops every 6 frames.
    strip = Image.new("RGB", (300 * len(crops), 300), (0, 0, 0))
    for i, c in enumerate(crops):
        im = Image.fromarray(c.astype("uint8")).resize((300, 300))
        strip.paste(im, (300 * i, 0))
    strip.save(OUT / f"rimdiff_strip_{tag}.png")
    # Dense strip f30-41 (fixed crop, as in R15).
    dense = []
    for i in range(30, 42):
        a = np.asarray(Image.open(frames[i]).convert("RGB")).astype(int)
        dense.append(a[by:by + 600, bx:bx + 600])
    dstrip = Image.new("RGB", (200 * len(dense), 200), (0, 0, 0))
    for i, c in enumerate(dense):
        im = Image.fromarray(c.astype("uint8")).resize((200, 200))
        dstrip.paste(im, (200 * i, 0))
    dstrip.save(OUT / f"rimdiff_dense30_41_{tag}.png")
    res = {
        "head_centre": [cx, cy], "head_r": r, "head_bbox": bbox,
        "box_origin": [bx, by], "n_frames": len(frames),
        "n_pairs": len(diffs),
        "frozen_eq0": int((diffs == 0).sum()),
        "median": int(np.median(diffs)), "mean": int(diffs.mean()),
        "max": int(diffs.max()), "min": int(diffs.min()),
        "wall_patch_maxdiff": wall_max,
        "diffs": [int(v) for v in diffs],
    }
    with open(OUT / f"rimdiff_{tag}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pair", "diff"])
        for i, v in enumerate(diffs):
            w.writerow([i, int(v)])
    print(f"{tag}: centre=({cx},{cy}) r={r} box=({bx},{by}) "
          f"frozen={res['frozen_eq0']}/{len(diffs)} "
          f"median={res['median']} max={res['max']} "
          f"wall_max={wall_max}")
    return res


if __name__ == "__main__":
    out = {tag: run(tag, d) for tag, d in JOBS.items()}
    with open(OUT / "rimdiff.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote rimdiff.json")
