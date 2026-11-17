"""R25 tester probe: ECU analysis (Loop 02 shot #21, all frames).
Per-frame: face-fill px, brass px + centroid, consecutive-frame diff.
Brass: R>170, 110<G<190, B<110, R-B>90 (same detector as prior rounds).
Read-only."""
import json
import os

import numpy as np
from PIL import Image

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"
FACE = (247, 243, 232)


def analyze(job, shot_idx):
    sdir = os.path.join(JOBS, job, "frames", f"shot_{shot_idx:03d}")
    names = sorted(os.listdir(sdir))
    rows = []
    prev = None
    for name in names:
        img = np.asarray(Image.open(os.path.join(sdir, name)).convert("RGB")).astype(int)
        r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
        face = ((np.abs(r - FACE[0]) <= 12) & (np.abs(g - FACE[1]) <= 12)
                & (np.abs(b - FACE[2]) <= 12)).sum()
        brass = (r > 170) & (g > 110) & (g < 190) & (b < 110) & (r - b > 90)
        n = int(brass.sum())
        ys, xs = np.where(brass)
        cx = float(xs.mean()) if n else None
        cy = float(ys.mean()) if n else None
        diff = None
        if prev is not None:
            diff = int((np.abs(img - prev).max(axis=2) > 30).sum())
        prev = img
        rows.append({"frame": name, "face_px": int(face), "brass_px": n,
                     "brass_cx": cx, "brass_cy": cy, "diff_px": diff})
    return rows


if __name__ == "__main__":
    out = {}
    out["r24_ecu"] = analyze("req_e6108a8a5c70", 21)
    out["r23_ecu"] = analyze("req_7a5ef702f385", 21)
    with open(os.path.join(OUT, "ecu_r25.json"), "w") as f:
        json.dump(out, f, indent=1)
    for k, rows in out.items():
        print("==", k, "frames:", len(rows))
        for row in rows:
            print(" ", row)
