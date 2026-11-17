"""R18 probe: D12 kitchen readability on delivered Loop 02
shot #17 f27 (R18 vs R17 control).

- Stove: brick-colour (74,58,52) cluster in the stove zone
  (x400-820, y440-620). A cluster (largest component), not a
  raw count, governs -- the wall/floor speckle also matches.
- Flue pipe: dark vertical run in the pipe zone (x540-720,
  y120-500): longest continuous dark run per column.
- Pot: light pixels (rim + highlight) inside the hanging-pot
  disc bbox (x1395-1480, y125-235).
- Lamp: warm shade (255,220,140) component centroid.
Visual crops govern; these are the numbers.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

BRICK = np.array([74, 58, 52])
SHADE = np.array([255, 220, 140])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def largest_component(mask):
    lab, n = ndimage.label(mask)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    return {"area": int(sizes[k]),
            "bbox": [int(xs.min()), int(ys.min()),
                     int(xs.max()), int(ys.max())],
            "cx": round(float(xs.mean()), 1),
            "cy": round(float(ys.mean()), 1)}


def main():
    res = {}
    for job in ("R17", "R18"):
        arr = frame(job, 17, 27)
        row = {}
        # Stove zone brick cluster.
        zone = arr[440:620, 400:820]
        mask = np.abs(zone - BRICK).sum(axis=2) < 45
        comp = largest_component(mask)
        if comp:
            comp["bbox"] = [comp["bbox"][0] + 400, comp["bbox"][1] + 440,
                            comp["bbox"][2] + 400, comp["bbox"][3] + 440]
            comp["cx"] += 400
            comp["cy"] += 440
        row["stove_brick_px"] = int(mask.sum())
        row["stove_largest_cluster"] = comp
        # Pipe zone: dark pixels, longest vertical run per column.
        pipe = arr[120:500, 540:720]
        dark = (pipe.sum(axis=2) < 260)
        best = (0, 0)
        for x in range(dark.shape[1]):
            col = dark[:, x]
            run, mx = 0, 0
            for v in col:
                run = run + 1 if v else 0
                mx = max(mx, run)
            if mx > best[0]:
                best = (mx, x + 540)
        row["pipe_longest_dark_run"] = {"length": best[0], "x": best[1]}
        row["pipe_dark_px"] = int(dark.sum())
        # Pot disc: light pixels inside the bbox.
        pot = arr[125:235, 1395:1480]
        light = (pot.sum(axis=2) > 330)
        row["pot_light_px"] = int(light.sum())
        row["pot_light_frac"] = round(float(light.mean()), 3)
        # Lamp shade centroid (whole frame).
        sm = np.abs(arr - SHADE).sum(axis=2) < 60
        comp = largest_component(sm)
        row["lamp_shade"] = comp
        res[f"kitchen17_{job}"] = row
        print(f"kitchen #17 {job}: brick_px={row['stove_brick_px']} "
              f"cluster={comp and row['stove_largest_cluster']} "
              f"pipe_run={row['pipe_longest_dark_run']} "
              f"pot_light={row['pot_light_px']} lamp={comp}")
    (OUT / "kitchen.json").write_text(json.dumps(res, indent=1))
    print("wrote kitchen.json")


if __name__ == "__main__":
    main()
