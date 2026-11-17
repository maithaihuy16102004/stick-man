"""R18 probe: birds-eye character read (L02-D1) on DELIVERED pixels.

Loop 02 shot #6 (0.8 s, 19 frames). R17: frontal billboard (face
visible from above). R18: top-down head (hat disc, no face) and a
foreshortened body. Annulus composition + figure extent ratio.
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


def frame(job, f):
    p = BASE / JOBS[job] / "frames" / "shot_006" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def find_head(arr, job):
    """Both rounds: largest red hat disc (top-down head). The R17
    control already has the top-down path; the cream-mask branch
    from the R15 comparison no longer applies."""
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    mask = (r > 140) & (g < 110) & (b < 110)
    lab, n = ndimage.label(mask)
    best = None
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < 800:
            continue
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if max(w, h) / max(min(w, h), 1) > 1.5:
            continue
        if best is None or len(xs) > best[0]:
            best = (len(xs), xs, ys)
    _, xs, ys = best
    return {"cx": float(xs.mean()), "cy": float(ys.mean()),
            "r": float(((xs.max() - xs.min()) + (ys.max() - ys.min())) / 4),
            "top": int(ys.min()), "bottom": int(ys.max()),
            "left": int(xs.min()), "right": int(xs.max())}


def annulus(arr, head):
    cx, cy, r = head["cx"], head["cy"], head["r"]
    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    ring = (d >= 0.35) & (d <= 0.8)
    px = arr[ring]
    face = (np.abs(px - FACE).sum(axis=1) < 40).mean()
    ink = (np.abs(px - INK).sum(axis=1) < 90).mean()
    red = ((px[:, 0] > 140) & (px[:, 1] < 110) & (px[:, 2] < 110)).mean()
    centre = arr[int(cy), int(cx)].tolist()
    brim = arr[int(cy), int(cx + 1.05 * r)].tolist()
    return {"face_frac": round(float(face), 3),
            "ink_frac": round(float(ink), 3),
            "red_frac": round(float(red), 3),
            "centre_rgb": centre, "brim_1.05r_rgb": brim}


def extent(arr, head):
    x0 = max(0, int(head["cx"] - head["r"] * 1.2))
    x1 = min(arr.shape[1], int(head["cx"] + head["r"] * 1.2))
    band = arr[head["bottom"]:, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    ys, _ = np.where(dark)
    if len(ys) == 0:
        return None
    foot_y = int(ys.max()) + head["bottom"]
    total = foot_y - head["top"]
    return {"foot_y": foot_y, "extent_over_diam": round(total / (2 * head["r"]), 2)}


def main():
    res = {}
    for job in ("R17", "R18"):
        for f in (4, 9, 14):
            arr = frame(job, f)
            head = find_head(arr, job)
            row = {"head": head, "annulus": annulus(arr, head),
                   "extent": extent(arr, head)}
            res[f"{job}_f{f}"] = row
            print(job, f"f{f}", "head", {k: round(v, 1) if isinstance(v, float) else v for k, v in head.items()},
                  row["annulus"], row["extent"])
    (OUT / "birdseye.json").write_text(json.dumps(res, indent=1))
    print("wrote birdseye.json")


if __name__ == "__main__":
    main()
