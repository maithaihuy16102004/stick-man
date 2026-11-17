"""R18 probe: Loop 02 shot #0 phantom bend check (cue-coverage
gate side effect). A legacy bend_pick stages a deep stoop: the
head disc drops ~100px+ and the figure extent collapses. Track
An's head-disc centre + figure extent across all 125 frames of
shot #0 in R18 vs R17; a phantom bend shows as a head dip with
no pick event covering the span. Visual strips govern.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def head_disc(arr):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    if len(xs) < 1500:
        return None
    return {"cx": float(xs.mean()), "cy": float(ys.mean()),
            "top": int(ys.min()), "bottom": int(ys.max()),
            "diam": float((xs.max() - xs.min() + ys.max() - ys.min()) / 2)}


def extent(arr, disc):
    x0 = max(0, int(disc["cx"] - disc["diam"] * 0.7))
    x1 = min(arr.shape[1], int(disc["cx"] + disc["diam"] * 0.7))
    band = arr[disc["bottom"]:, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    ys, _ = np.where(dark)
    if len(ys) == 0:
        return None
    return int(ys.max()) + disc["bottom"] - disc["top"]


def main():
    res = {}
    for job in ("R17", "R18"):
        rows = []
        frames = sorted(
            (BASE / JOBS[job] / "frames" / "shot_000").glob("f*.png"))
        for fp in frames:
            f = int(fp.stem[1:])
            arr = frame(job, 0, f)
            d = head_disc(arr)
            if d is None:
                rows.append({"f": f, "head": None})
                continue
            rows.append({"f": f, "cy": round(d["cy"], 1),
                         "cx": round(d["cx"], 1),
                         "diam": round(d["diam"], 1),
                         "extent": extent(arr, d)})
        cys = np.array([r["cy"] for r in rows if r.get("cy") is not None])
        exts = np.array([r["extent"] for r in rows
                         if r.get("extent") is not None], dtype=float)
        med_cy = float(np.median(cys))
        med_ext = float(np.median(exts))
        res[f"shot0_{job}"] = {
            "head_cy_median": round(med_cy, 1),
            "head_cy_min": round(float(cys.min()), 1),
            "head_cy_max": round(float(cys.max()), 1),
            "head_cy_range": round(float(cys.max() - cys.min()), 1),
            "max_dip_below_median": round(float(cys.max() - med_cy), 1),
            "extent_median": round(med_ext, 1),
            "extent_min": round(float(exts.min()), 1),
            "extent_max": round(float(exts.max()), 1),
            "rows": rows,
        }
        print(f"shot0 {job}: head_cy med={med_cy:.0f} range={cys.min():.0f}-{cys.max():.0f} "
              f"dip={cys.max() - med_cy:.0f} extent med={med_ext:.0f} min={exts.min():.0f}")
    (OUT / "shot0_gate.json").write_text(json.dumps(res, indent=1))
    print("wrote shot0_gate.json")


if __name__ == "__main__":
    main()
