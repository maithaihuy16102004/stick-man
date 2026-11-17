"""R17 probe 2b: window light pools on #11 — TESTER'S OWN boxes,
chosen from reading the delivered R17 #11 f50 frame (window at
x~1530-1660). Identical boxes both rounds; crops saved for content
verification. Gradient claim: pool brightens floor/rug near the
window, fading with distance; far-left floor unchanged.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R17 = Path("/home/hatch/workspace/agent/jobs/req_9c93585753df/frames")
R16 = Path("/home/hatch/workspace/agent/jobs/req_91d34c59d0c3/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r17_probes")

# (name, shot, frame, x0, y0, x1, y1)
BOXES = [
    ("pool_rug_right", 11, 50, 1150, 750, 1380, 870),   # rug, window side
    ("pool_rug_mid", 11, 50, 530, 720, 720, 800),       # rug, centre-left
    ("pool_floor_farleft", 11, 50, 60, 820, 280, 950),  # dark floor, far
    ("pool_wall_nearwin", 11, 50, 1360, 100, 1500, 210),  # wall by window
    ("pool_floor_right", 11, 50, 1560, 600, 1660, 720),   # wood floor, window side
]


def stats(arr, box):
    x0, y0, x1, y1 = box
    b = arr[y0:y1, x0:x1].astype(float)
    return {"R": round(float(b[:, :, 0].mean()), 1),
            "G": round(float(b[:, :, 1].mean()), 1),
            "B": round(float(b[:, :, 2].mean()), 1),
            "R/B": round(float(b[:, :, 0].mean() / b[:, :, 2].mean()), 3),
            "lum": round(float(b.mean()), 1)}


def main():
    res = {}
    for name, shot, fi, x0, y0, x1, y1 in BOXES:
        row = {}
        for label, job in (("R16", R16), ("R17", R17)):
            fp = job / f"shot_{shot:03d}" / f"f{fi:04d}.png"
            arr = np.asarray(Image.open(fp).convert("RGB"))
            row[label] = stats(arr, (x0, y0, x1, y1))
            crop = Image.open(fp).convert("RGB").crop((x0, y0, x1, y1))
            crop = crop.resize((crop.width * 3, crop.height * 3),
                               Image.NEAREST)
            crop.save(OUT / f"pool_{name}_{label}.png")
        row["d_R"] = round(row["R17"]["R"] - row["R16"]["R"], 1)
        row["d_lum"] = round(row["R17"]["lum"] - row["R16"]["lum"], 1)
        row["d_R/B"] = round(row["R17"]["R/B"] - row["R16"]["R/B"], 3)
        res[name] = row
        print(f"{name}: R16 R={row['R16']['R']} lum={row['R16']['lum']} "
              f"-> R17 R={row['R17']['R']} lum={row['R17']['lum']} "
              f"(dR={row['d_R']}, dlum={row['d_lum']}, dR/B={row['d_R/B']})",
              flush=True)
    json.dump(res, open(OUT / "s_pools.json", "w"), indent=1)


if __name__ == "__main__":
    main()
