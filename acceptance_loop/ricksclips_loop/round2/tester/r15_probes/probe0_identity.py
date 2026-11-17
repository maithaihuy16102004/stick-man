"""R15 probe 0: identity check — R15 vs R14 mid-frame change
fractions per shot, end-card identity, frame counts."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R15 = Path("/home/hatch/workspace/agent/jobs/req_fda6b9c59f7e/frames")
R14 = Path("/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r15_probes")


def main():
    res = {}
    for shot in range(17):
        f14 = sorted((R15 / f"shot_{shot:03d}").glob("f*.png"))
        f13 = sorted((R14 / f"shot_{shot:03d}").glob("f*.png"))
        assert len(f14) == len(f13), (shot, len(f14), len(f13))
        mid = len(f14) // 2
        a = np.asarray(Image.open(f14[mid]).convert("RGB")).astype(float)
        b = np.asarray(Image.open(f13[mid]).convert("RGB")).astype(float)
        d = np.abs(a - b).mean(axis=2)
        frac = float((d > 15).mean())
        res[shot] = {"n": len(f14), "mid": mid,
                     "change_frac": round(frac, 3),
                     "mean_abs_diff": round(float(d.mean()), 2)}
        print(f"#{shot}: n={len(f14)} mid={mid} change={frac:.3f} "
              f"mad={d.mean():.2f}", flush=True)
    # End card: all frames identical?
    diffs = []
    for i, fp in enumerate(sorted((R15 / "shot_016").glob("f*.png"))):
        a = np.asarray(Image.open(fp).convert("RGB")).astype(float)
        b = np.asarray(Image.open(
            sorted((R14 / "shot_016").glob("f*.png"))[i]).convert("RGB")).astype(float)
        diffs.append(float(np.abs(a - b).mean()))
    res["endcard"] = {"max_mad": round(max(diffs), 3),
                      "frames": len(diffs)}
    print("ENDCARD max MAD:", max(diffs), "frames:", len(diffs))
    json.dump(res, open(OUT / "s_identity.json", "w"), indent=1)


if __name__ == "__main__":
    main()
