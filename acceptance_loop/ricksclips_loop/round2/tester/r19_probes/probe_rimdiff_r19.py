"""R19 probe: R15-D1 head rim-diff step structure on DELIVERED
frames, R19 Loop 01 #12 (Linh narrates, voice == duration, no
events) vs the R18 control shot #14 (same content, same crop:
Linh's disc at (453,470) in both). Same method as the R18
probe_rimdiff.py: fixed 600x600 crop on Linh's head, mouth
FULLY masked (extended mask), wall-static control. The
criterion is head-RIM stillness with the mouth excluded.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R18": BASE / "req_013ab41d5b88" / "frames" / "shot_014",
        "R19": BASE / "req_020fca22ae34" / "frames" / "shot_012"}
MASKS = {"old": ((190, 410), (210, 390)),
         "ext": ((190, 420), (210, 430))}
OUT = Path(__file__).resolve().parent
WALL = (660, 190, 750, 280)  # screen coords, wall-only in both


def head_centre(frame0):
    a = np.asarray(frame0.convert("RGB")).astype(int)
    cream = (np.abs(a - FACE).sum(axis=2) < 40)
    cream[:, 750:] = False
    cream[:120, :] = False
    cream[750:, :] = False
    lab, n = ndimage.label(cream)
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    return int(xs.mean()), int(ys.mean())


def run(tag, shot_dir):
    frames = sorted(shot_dir.glob("f*.png"))
    f0 = Image.open(frames[0])
    cx, cy = head_centre(f0)
    bx, by = max(0, cx - 300), max(0, cy - 300)
    wx0, wy0 = WALL[0] - bx, WALL[1] - by
    wx1, wy1 = WALL[2] - bx, WALL[3] - by
    series = {name: [] for name in MASKS}
    wall_max = 0
    prev = None
    for fp in frames:
        a = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        a = a[by:by + 600, bx:bx + 600]
        if prev is not None:
            dd = np.abs(a - prev).sum(axis=2)
            wall_max = max(wall_max, int(dd[wy0:wy1, wx0:wx1].max()))
            for name, ((r0, r1), (c0, c1)) in MASKS.items():
                m = dd.copy()
                m[r0:r1, c0:c1] = 0
                m[500:600, :] = 0
                series[name].append(int(m.sum()))
        prev = a
    res = {"crop_origin": [bx, by], "head_centre": [cx, cy],
           "n_frames": len(frames), "wall_max": wall_max}
    for name, s in series.items():
        arr = np.array(s)
        res[name] = {"n_pairs": len(s),
                     "frozen_lt1000": int((arr < 1000).sum()),
                     "median": int(np.median(arr)),
                     "mean": round(float(arr.mean()), 1),
                     "max": int(arr.max()),
                     "series": [int(v) for v in s]}
        print(f"{tag} {name}: pairs={len(s)} frozen(<1000)="
              f"{res[name]['frozen_lt1000']} median={res[name]['median']} "
              f"mean={res[name]['mean']} max={res[name]['max']} "
              f"wall_max={wall_max}")
    return res


def main():
    res = {tag: run(tag, d) for tag, d in JOBS.items()}
    (OUT / "rimdiff_r19.json").write_text(json.dumps(res, indent=1))
    print("wrote rimdiff_r19.json")


if __name__ == "__main__":
    main()
