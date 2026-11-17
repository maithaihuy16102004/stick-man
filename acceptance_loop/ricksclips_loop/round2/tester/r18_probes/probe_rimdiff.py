"""R18 probe: head rim-diff step structure on DELIVERED Loop 01
shot #14 frames (R15-D1), for R18 job req_013ab41d5b88 with the
R17 job req_9c93585753df as control.

MEASUREMENT CORRECTION (R18): the R17 dwell floor (~50-130K/pair)
was isolated by the parent to the MOUTH -- Linh is speaking and
the mouth correctly moves; the old feature mask [190:410,
210:390] let the mouth corner leak past its right edge. This
probe computes BOTH series: the old mask (comparability) and an
EXTENDED mask [190:420, 210:430] that fully covers the mouth.
The head disc (centre ~(300,300), r~160 in crop coords) keeps
its rim outside both masks (rim at x~460/y~460; mask edges at
430/420), so head-rim stillness is still measured. The criterion
is HEAD-RIM stillness with the mouth excluded; the mouth must
NOT freeze. Wall-static control + visual strips govern.

Outputs: rimdiff.json, rimdiff_{old,ext}_{tag}.csv, overlays + strips.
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
    "R18": Path("/home/hatch/workspace/agent/jobs/req_013ab41d5b88/frames/shot_014"),
    "R17": Path("/home/hatch/workspace/agent/jobs/req_9c93585753df/frames/shot_014"),
}
MASKS = {
    "old": ((190, 410), (210, 390)),
    "ext": ((190, 420), (210, 430)),
}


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
    wall = {"R18": (660, 190, 750, 280),
            "R17": (660, 150, 750, 280)}[tag]  # screen coords, wall-only
    wx0, wy0 = wall[0] - bx, wall[1] - by
    wx1, wy1 = wall[2] - bx, wall[3] - by
    series = {name: [] for name in MASKS}
    wall_max = 0
    prev = None
    crops = []
    for i, fp in enumerate(frames):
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
        if i % 6 == 0:
            crops.append(a)
    res = {"head_centre": [cx, cy], "head_r": r, "head_bbox": bbox,
           "box_origin": [bx, by], "n_frames": len(frames),
           "wall_patch_maxdiff": wall_max}
    for name, diffs in series.items():
        diffs = np.array(diffs)
        res[name] = {
            "n_pairs": len(diffs),
            "frozen_eq0": int((diffs == 0).sum()),
            "pairs_lt100k": int((diffs < 100000).sum()),
            "median": int(np.median(diffs)), "mean": int(diffs.mean()),
            "max": int(diffs.max()), "min": int(diffs.min()),
            "diffs": [int(v) for v in diffs],
        }
        with open(OUT / f"rimdiff_{name}_{tag}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["pair", "diff"])
            for i, v in enumerate(diffs):
                w.writerow([i, int(v)])
        print(f"{tag} mask={name}: frozen={res[name]['frozen_eq0']}/{len(diffs)} "
              f"lt100k={res[name]['pairs_lt100k']} median={res[name]['median']} "
              f"max={res[name]['max']} wall_max={wall_max}")
    # Overlay with BOTH masks on f0.
    ov = f0.convert("RGB").copy()
    d = ImageDraw.Draw(ov)
    d.rectangle([bx, by, bx + 600, by + 600], outline=(255, 0, 0), width=4)
    d.rectangle([bx + 210, by + 190, bx + 390, by + 410],
                outline=(0, 255, 0), width=3)
    d.rectangle([bx + 210, by + 190, bx + 430, by + 420],
                outline=(255, 165, 0), width=3)
    d.rectangle([bx, by + 500, bx + 600, by + 600],
                outline=(0, 200, 255), width=3)
    d.rectangle(list(wall), outline=(255, 255, 0), width=3)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 0, 255),
              width=3)
    ov.save(OUT / f"rimdiff_overlay_{tag}.png")
    strip = Image.new("RGB", (300 * len(crops), 300), (0, 0, 0))
    for i, c in enumerate(crops):
        im = Image.fromarray(c.astype("uint8")).resize((300, 300))
        strip.paste(im, (300 * i, 0))
    strip.save(OUT / f"rimdiff_strip_{tag}.png")
    dense = []
    for i in range(30, 42):
        a = np.asarray(Image.open(frames[i]).convert("RGB")).astype(int)
        dense.append(a[by:by + 600, bx:bx + 600])
    dstrip = Image.new("RGB", (200 * len(dense), 200), (0, 0, 0))
    for i, c in enumerate(dense):
        im = Image.fromarray(c.astype("uint8")).resize((200, 200))
        dstrip.paste(im, (200 * i, 0))
    dstrip.save(OUT / f"rimdiff_dense30_41_{tag}.png")
    return res


if __name__ == "__main__":
    out = {tag: run(tag, d) for tag, d in JOBS.items()}
    with open(OUT / "rimdiff.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote rimdiff.json")
