"""R11 probe 1: sky band on #1 (R10-D1) + mid-frame change fractions
R11 vs R10 for all shots (identity / fresh-code check)."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R11 = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e/frames")
R10 = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r11_probes")


def sky_band(arr):
    """Count 20px row blocks from the top whose mean B > R + 15."""
    n = 0
    for y in range(0, 1080, 20):
        band = arr[y:y + 20].astype(float)
        if band[:, :, 2].mean() > band[:, :, 0].mean() + 15:
            n += 20
        else:
            break
    return n


def main():
    res = {}
    # Sky band on #1: every 8th frame + mid, both rounds.
    for label, job in (("R11", R11), ("R10", R10)):
        d = job / "shot_001"
        files = sorted(d.glob("f*.png"))
        vals = []
        for fi in list(range(0, len(files), 8)) + [len(files) // 2]:
            arr = np.asarray(Image.open(files[fi]).convert("RGB"))
            vals.append(sky_band(arr))
        res[f"sky_#1_{label}"] = vals
        print(f"sky #1 {label}: {vals}", flush=True)

    # Mid-frame change fractions, all shots.
    changes = {}
    for shot in range(17):
        d11 = R11 / f"shot_{shot:03d}"
        d10 = R10 / f"shot_{shot:03d}"
        f11 = sorted(d11.glob("f*.png"))
        f10 = sorted(d10.glob("f*.png"))
        mid = len(f11) // 2
        a = np.asarray(Image.open(f11[mid]).convert("RGB")).astype(float)
        b = np.asarray(Image.open(f10[mid]).convert("RGB")).astype(float)
        diff = np.abs(a - b).sum(axis=2)
        frac = float((diff > 30).mean())
        mean = float(diff.mean())
        changes[shot] = {"change_frac": round(frac, 3),
                         "mean_diff": round(mean, 2),
                         "n_frames": len(f11)}
        print(f"shot #{shot}: change_frac={frac:.3f} mean_diff={mean:.2f} "
              f"n={len(f11)}", flush=True)
    res["mid_changes"] = changes
    json.dump(res, open(OUT / "s_sky_change.json", "w"), indent=1)


if __name__ == "__main__":
    main()
