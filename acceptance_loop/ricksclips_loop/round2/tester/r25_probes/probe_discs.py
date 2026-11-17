"""R25 tester probe: face-disc scanner. Face fill (247,243,232),
min area 1500px, connected components on a step-2 grid (same method
as R23). Reports disc bboxes, diameters, edge-touching discs.
Read-only."""
import json
import os
from collections import deque

import numpy as np
from PIL import Image

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"
FACE = (247, 243, 232)


def scan_frame(path, tol=12, min_area=1500):
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    mask = ((np.abs(img[:, :, 0] - FACE[0]) <= tol)
            & (np.abs(img[:, :, 1] - FACE[1]) <= tol)
            & (np.abs(img[:, :, 2] - FACE[2]) <= tol))
    H, W = mask.shape
    seen = np.zeros((H, W), dtype=bool)
    discs = []
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if mask[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                xs, ys = [], []
                while q:
                    cy, cx = q.popleft()
                    xs.append(cx)
                    ys.append(cy)
                    for dy, dx in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                area = len(xs) * 4
                if area >= min_area:
                    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
                    discs.append({"x0": x0, "x1": x1, "y0": y0, "y1": y1,
                                  "w": x1 - x0, "h": y1 - y0,
                                  "area": area,
                                  "edge_touch": x0 <= 2 or x1 >= W - 3
                                  or y0 <= 2 or y1 >= H - 3})
    discs.sort(key=lambda d: d["x0"])
    return discs


def scan_shot(job, shot_idx, step=1, frames=None):
    sdir = os.path.join(JOBS, job, "frames", f"shot_{shot_idx:03d}")
    names = sorted(os.listdir(sdir))
    if frames is not None:
        names = [names[i] for i in frames]
    else:
        names = names[::step]
    out = {}
    for name in names:
        out[name] = scan_frame(os.path.join(sdir, name))
    return out


if __name__ == "__main__":
    job = "req_e6108a8a5c70"
    res = {}
    # Face-floor shot #23 (all 117), guard shot #26 (all 73),
    # ECU #21 (all 29), fragment #22 (every 5th), front shot #27 (every 5th + wave window all)
    res["s23_all"] = scan_shot(job, 23)
    res["s26_all"] = scan_shot(job, 26)
    res["s21_all"] = scan_shot(job, 21)
    res["s22_step5"] = scan_shot(job, 22, step=5)
    res["s27_step5"] = scan_shot(job, 27, step=5)
    wave = scan_shot(job, 27, frames=list(range(20, 58)))
    res["s27_wave_window"] = wave
    with open(os.path.join(OUT, "disc_scans_r25.json"), "w") as f:
        json.dump(res, f)
    for k, v in res.items():
        from collections import Counter
        hist = Counter(len(d) for d in v.values())
        edge = sum(1 for d in v.values() for disc in d if disc["edge_touch"])
        print(k, "frames:", len(v), "disc-count hist:", dict(hist),
              "edge-touching discs:", edge)
