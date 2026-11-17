"""R19 probe: strike squash (Loop 01 #3, MCU SC02_SH02).

HAMMER_STRIKE runs shot-local 0-1.27s; contact at u=0.60 of the
0.9s cycle -> t=0.54s -> frame ~13. The R19 squash peaks ~2
frames after contact (MAG 0.08), overshoots into stretch, and
settles by the cycle end (~f22). The R18 control has the same
directive shot, duration, events and (verified) identical crop,
so the R19-minus-R18 head-track difference isolates the squash:
a constant staging offset is harmless, only the time-varying
deviation matters.

Per frame f0..f40: Linh's head-disc centre/diameter (leftmost
face disc), head-top y, and the ink-column bottom under her
(feet-planted check). Also the full-shot head-cy series for the
second strike cycle (cycles = duration/0.9).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_020fca22ae34", "R20": "req_c15fc20a2a07"}
OUT = Path(__file__).resolve().parent


def head_disc(arr):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    mask[:, 900:] = False  # Linh only (Ông Ba is right/foreground)
    lab, n = ndimage.label(mask)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    return {"cx": float(xs.mean()), "cy": float(ys.mean()),
            "top": int(ys.min()), "bottom": int(ys.max()),
            "left": int(xs.min()), "right": int(xs.max()),
            "diam": float(((xs.max() - xs.min()) + (ys.max() - ys.min())) / 2),
            "area": int(sizes[k])}


def series(job, n=41):
    out = []
    for f in range(n):
        p = BASE / JOBS[job] / "frames" / "shot_003" / f"f{f:04d}.png"
        arr = np.asarray(Image.open(p).convert("RGB")).astype(int)
        d = head_disc(arr)
        # Ink-column bottom under the head (feet + contact shadow).
        ink = (arr.sum(axis=2) < 150)
        x0, x1 = int(d["cx"]) - 60, int(d["cx"]) + 60
        col = ink[:, x0:x1]
        ys = np.where(col.any(axis=1))[0]
        foot_y = int(ys.max()) if len(ys) else None
        out.append({"f": f, "cx": round(d["cx"], 1), "cy": round(d["cy"], 1),
                    "top": d["top"], "diam": round(d["diam"], 1),
                    "area": d["area"], "foot_y": foot_y})
    return out


def main():
    res = {}
    for job in ("R19", "R20"):
        s = series(job)
        res[job] = s
        print(job, "cy f0..f36:", [r["cy"] for r in s[:37]])
        print(job, "diam min/max:", min(r["diam"] for r in s),
              max(r["diam"] for r in s),
              "foot_y set:", sorted(set(r["foot_y"] for r in s)))
    diff = [round(res["R20"][i]["cy"] - res["R19"][i]["cy"], 1)
            for i in range(41)]
    res["cy_diff_R20_minus_R19"] = diff
    print("cy diff (R20-R19) f0..f40:", diff)
    base = float(np.median(diff[:8]))
    print("baseline (median f0..f7):", base)
    print("deviation from baseline:", [round(v - base, 1) for v in diff])
    (OUT / "squash_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote squash_r20.json")


if __name__ == "__main__":
    main()
