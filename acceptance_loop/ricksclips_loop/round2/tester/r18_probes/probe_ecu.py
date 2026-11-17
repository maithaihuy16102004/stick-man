"""R18 probe: ECU key-into-lock (L02-D2) on DELIVERED pixels.

Loop 02 shot #21. R17: face fills the frame, no key/lock. R18:
padlock on wooden panel, key inserted, shackle opens. Brass/wood
counts, lock-body geometry, shackle-open proxy (brass centroid
shift + brass left of the body), face-intrusion area.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

BRASS = np.array([203, 160, 72])
WOOD = np.array([150, 110, 70])
FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
OUT = Path(__file__).resolve().parent
FRAMES = {"R17": (0, 14, 27), "R18": (0, 14, 27)}


def frame(job, f):
    p = BASE / JOBS[job] / "frames" / "shot_021" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def close_mask(arr, colour, tol=40):
    return np.abs(arr - colour).sum(axis=2) < tol


def main():
    res = {}
    for job in ("R17", "R18"):
        for f in FRAMES[job]:
            arr = frame(job, f)
            brass = close_mask(arr, BRASS)
            wood = close_mask(arr, WOOD)
            face = close_mask(arr, FACE)
            row = {"brass_px": int(brass.sum()),
                   "wood_px": int(wood.sum()),
                   "face_px": int(face.sum())}
            # Lock body: largest brass component near frame centre.
            lab, n = ndimage.label(brass)
            best = None
            for i in range(1, n + 1):
                ys, xs = np.where(lab == i)
                if len(xs) < 200:
                    continue
                if best is None or len(xs) > best[0]:
                    best = (len(xs), xs, ys)
            if best:
                _, xs, ys = best
                row["lock_body"] = {"bbox": [int(xs.min()), int(ys.min()),
                                             int(xs.max()), int(ys.max())],
                                    "w": int(xs.max() - xs.min()),
                                    "h": int(ys.max() - ys.min()),
                                    "px": int(len(xs)),
                                    "cx": round(float(xs.mean()), 1),
                                    "cy": round(float(ys.mean()), 1)}
                # Shackle proxy: brass ABOVE the body, and brass LEFT
                # of the body (open shackle swings up-left).
                above = brass[:int(ys.min()), int(xs.min()):int(xs.max())].sum()
                left = brass[int(ys.min()):int(ys.max()), :int(xs.min())].sum()
                row["brass_above_body"] = int(above)
                row["brass_left_of_body"] = int(left)
            # Face intrusion: face-fill components in the top-right
            # quadrant (Ba Tu) and anywhere (An leaning in).
            lab, n = ndimage.label(face)
            comps = []
            for i in range(1, n + 1):
                ys, xs = np.where(lab == i)
                if len(xs) < 1500:
                    continue
                comps.append({"bbox": [int(xs.min()), int(ys.min()),
                                       int(xs.max()), int(ys.max())],
                              "px": int(len(xs)),
                              "cx": round(float(xs.mean()), 1),
                              "cy": round(float(ys.mean()), 1)})
            row["face_components"] = sorted(comps, key=lambda c: -c["px"])
            res[f"{job}_f{f}"] = row
            print(job, f"f{f}", {k: v for k, v in row.items()
                                 if k != "face_components"},
                  "faces:", [(c["px"], c["bbox"]) for c in row["face_components"]])
    (OUT / "ecu.json").write_text(json.dumps(res, indent=1))
    print("wrote ecu.json")


if __name__ == "__main__":
    main()
