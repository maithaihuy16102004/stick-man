"""R25 tester probe: wave release in Loop 02 shot #27 (SC06_SH03).

Two measurements on delivered frames:
1. Raised-arm zone pixel count: dark limb/outline pixels in the box
   beside Chú Sáu's head (x 460-560, y 230-400) where the raised
   forearm/hand passes but the lowered arm never reaches. High when
   the arm is up, near-zero when down (sky background).
2. Frame-to-frame diff in the same zone (motion curve): oscillation
   in the wave window, lowering motion during the release, idle-only
   after.

Read-only. Writes wave_r25.json.
"""
import json
import os

import numpy as np
from PIL import Image

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"
JOB = "req_e6108a8a5c70"
X0, X1, Y0, Y1 = 460, 560, 230, 400


def zone_stats(path):
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    z = img[Y0:Y1, X0:X1]
    dark = ((z[:, :, 0] < 90) & (z[:, :, 1] < 90) & (z[:, :, 2] < 110)).sum()
    return img, int(dark)


def main():
    sdir = os.path.join(JOBS, JOB, "frames", "shot_027")
    names = sorted(os.listdir(sdir))
    names = [n for n in names if n.endswith(".png")]
    counts, diffs = [], []
    prev = None
    for name in names:
        img, dark = zone_stats(os.path.join(sdir, name))
        counts.append(dark)
        z = img[Y0:Y1, X0:X1]
        if prev is not None:
            diffs.append(int((np.abs(z.astype(int) - prev.astype(int)).sum(axis=2) > 30).sum()))
        else:
            diffs.append(0)
        prev = z
    res = {"frames": names, "dark_counts": counts, "zone_diffs": diffs,
           "zone": [X0, X1, Y0, Y1]}
    with open(os.path.join(OUT, "wave_r25.json"), "w") as f:
        json.dump(res, f)
    # Summary by phase: pre-window f0-23, window f24-53, release f54-70, tail f71-140
    def seg(a, b, key):
        vals = res[key][a:b + 1]
        return {"min": min(vals), "max": max(vals),
                "median": sorted(vals)[len(vals) // 2]}
    for label, a, b in (("pre-window", 0, 23), ("window", 24, 53),
                        ("release", 54, 70), ("tail", 71, 140)):
        print(label, "dark:", seg(a, b, "dark_counts"),
              "diff:", seg(a, b, "zone_diffs"))
    print("dark f30,f39,f48:", counts[30], counts[39], counts[48])
    print("dark f54,f60,f65,f70:", counts[54], counts[60], counts[65], counts[70])
    print("dark f80,f100,f120,f140:", counts[80], counts[100], counts[120], counts[140])
    print("diff f36,f42,f48:", diffs[36], diffs[42], diffs[48])
    print("diff f55,f60,f65,f70:", diffs[55], diffs[60], diffs[65], diffs[70])


if __name__ == "__main__":
    main()
