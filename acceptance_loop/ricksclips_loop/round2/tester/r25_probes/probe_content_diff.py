"""R25 tester probe: content-matched SC06 diffs + #11/#13 head geometry.
Compares R25 shots against their R23 content counterparts (index shift
after the ECU: R25#23=R23#22, #24=#23, #25=#24, #26=#25, #27=#26, #28=#27).
Read-only."""
import json
import os

import numpy as np
from PIL import Image

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"
R23 = "req_7a5ef702f385"
R25 = "req_e6108a8a5c70"


def frame_diff(pa, pb):
    a = np.asarray(Image.open(pa).convert("RGB")).astype(int)
    b = np.asarray(Image.open(pb).convert("RGB")).astype(int)
    return int((np.abs(a - b).max(axis=2) > 30).sum())


PAIRS = [(23, 22), (24, 23), (25, 24), (26, 25), (27, 26), (28, 27),
         (11, 11), (13, 13), (14, 14)]

if __name__ == "__main__":
    out = {}
    for new_idx, old_idx in PAIRS:
        nd = os.path.join(JOBS, R25, "frames", f"shot_{new_idx:03d}")
        od = os.path.join(JOBS, R23, "frames", f"shot_{old_idx:03d}")
        nlist = sorted(os.listdir(nd))
        olist = sorted(os.listdir(od))
        diffs = []
        for i, name in enumerate(nlist):
            if i < len(olist):
                diffs.append(frame_diff(os.path.join(nd, name),
                                        os.path.join(od, olist[i])))
        diffs = np.array(diffs)
        out[f"r24_{new_idx}_vs_r23_{old_idx}"] = {
            "frames": len(diffs), "median_diff_px": int(np.median(diffs)),
            "max_diff_px": int(diffs.max()), "min_diff_px": int(diffs.min()),
            "identical_frames": int((diffs == 0).sum())}
        print(f"R25#{new_idx} vs R23#{old_idx}: n={len(diffs)} "
              f"median={int(np.median(diffs))} max={int(diffs.max())} "
              f"min={int(diffs.min())} identical={int((diffs == 0).sum())}")
    with open(os.path.join(OUT, "content_diffs_r25.json"), "w") as f:
        json.dump(out, f, indent=1)
