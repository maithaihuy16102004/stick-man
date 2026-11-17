"""R18 probe: pose persistence (L02-D8) on DELIVERED pixels.

Crop-invariant discriminator: within one frame, compare An's head
disc centre against Chú Sáu's (who stands in both rounds), and
An's figure extent against Sau's. A seated An has her head LOWER
than Sau's and a SHORTER figure extent; a standing An is level.
Shots: #11 (control, both stand), #13/#14 (sit must hold),
#17 (control, next scene, both stand).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee"}
SHOTS = {11: 48, 13: 44, 14: 64, 17: 27}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(arr):
    """Cream head discs: connected components of face-fill."""
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < 3000:
            continue
        if ys.mean() > 720:  # below the head band
            continue
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if w < 60 or h < 60 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                    "top": int(ys.min()), "bottom": int(ys.max()),
                    "left": int(xs.min()), "right": int(xs.max()),
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def figure_extent(arr, disc):
    """Lowest dark-limb pixel in the disc's x-band below the disc."""
    x0 = max(0, int(disc["cx"] - disc["diam"] * 0.7))
    x1 = min(arr.shape[1], int(disc["cx"] + disc["diam"] * 0.7))
    band = arr[disc["bottom"]:, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    ys, _ = np.where(dark)
    if len(ys) == 0:
        return None
    foot_y = int(ys.max()) + disc["bottom"]
    return {"foot_y": foot_y, "extent": foot_y - disc["top"]}


def main():
    res = {}
    for shot, f in SHOTS.items():
        for job in ("R19", "R20"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            row = {"discs": ds}
            for d in ds:
                d.update(figure_extent(arr, d) or {})
            # An = leftmost disc, Sau = rightmost disc (staging verified
            # visually for #11/#13/#14; #17 has 3 discs, An leftmost).
            if len(ds) >= 2:
                an, sau = ds[0], ds[-1]
                row["an_sau_dcy_over_diam"] = round(
                    (an["cy"] - sau["cy"]) / sau["diam"], 3)
                if "extent" in an and "extent" in sau:
                    row["an_sau_extent_ratio"] = round(
                        an["extent"] / sau["extent"], 3)
            res[f"shot{shot}_{job}"] = row
            print(f"shot {shot} f{f} {job}: " +
                  ", ".join(f"cx={d['cx']:.0f} cy={d['cy']:.0f} "
                            f"d={d['diam']:.0f} ext={d.get('extent')}"
                            for d in ds) +
                  f" | dcy/d={row.get('an_sau_dcy_over_diam')} "
                  f"ext_ratio={row.get('an_sau_extent_ratio')}")
    (OUT / "sit_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote sit_r20.json")


if __name__ == "__main__":
    main()
