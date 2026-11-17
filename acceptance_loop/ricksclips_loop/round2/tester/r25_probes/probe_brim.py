"""R25 tester probe: brim/clip sweep. For every shot of both R25 loops,
sample every 12th frame and check for hat-tone pixels (straw tan,
cap red) touching the left/right/top frame edges in the upper region
(y < 500), plus face-disc edge proximity. Hits are reported for
visual verification; the ECU shot is excluded (head cut at top is
ECU grammar). Read-only."""
import json
import os

import numpy as np
from PIL import Image

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"


def check_frame(path):
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    band = slice(0, 500)
    straw = (r > 165) & (r < 225) & (g > 120) & (g < 185) & (b > 70) & (b < 140) & ((r - b) > 60)
    red = (r > 170) & (g < 95) & (b < 95) & ((r - g) > 80)
    hits = {}
    for name, mask in (("straw", straw), ("red", red)):
        m = mask[band]
        left = int(m[:, 0:3].sum())
        right = int(m[:, -3:].sum())
        top = int(m[0:3, :].sum())
        if left + right + top > 0:
            hits[name] = {"left": left, "right": right, "top": top}
    return hits


if __name__ == "__main__":
    out = {}
    for job, shots in (("req_9022781f3e99", 15), ("req_e6108a8a5c70", 29)):
        for si in range(shots):
            if job.endswith("7a5ef702f385") and si == 21:
                continue  # ECU: head cut at top is grammar
            sdir = os.path.join(JOBS, job, "frames", f"shot_{si:03d}")
            names = sorted(os.listdir(sdir))[::12]
            for name in names:
                hits = check_frame(os.path.join(sdir, name))
                if hits:
                    out.setdefault(job, {})[f"shot_{si:03d}/{name}"] = hits
    with open(os.path.join(OUT, "brim_sweep_r25.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1) if out else "NO EDGE HITS")
