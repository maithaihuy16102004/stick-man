"""R18 probe: D13 child heights at the CORRECTED expectation.

R17 closeout wrongly claimed delivered frames were 559 while
the design record said 419 -- both were 419 (double-counted
scale). R18 retires the implicit child 0.75. Verify on
DELIVERED frames: the child's measured extent / head diameter
vs the adults in the SAME shared frames, R18 vs R17 control,
plus the design record from character_design.json.

Frames: Loop 02 #17 f27 + #22 f58; Loop 01 #1 f38 + #7 f34.
The design ratio H/height_px = 400/560 = 0.714 applies once;
delivered H varies with staging depth, so the governing check
is the RELATIVE height in shared frames + the design record.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"L02_R18": "req_c9c37b84b269", "L02_R19": "req_db6a67ff9ca3",
        "L01_R18": "req_013ab41d5b88", "L01_R19": "req_020fca22ae34"}
OUT = Path(__file__).resolve().parent


def frame(jid, shot, f):
    p = BASE / jid / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(arr, min_area=1500):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < min_area:
            continue
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                    "top": int(ys.min()), "bottom": int(ys.max()),
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def extent(arr, disc):
    x0 = max(0, int(disc["cx"] - disc["diam"] * 0.7))
    x1 = min(arr.shape[1], int(disc["cx"] + disc["diam"] * 0.7))
    band = arr[disc["bottom"]:, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    ys, _ = np.where(dark)
    if len(ys) == 0:
        return None
    return int(ys.max()) + disc["bottom"] - disc["top"]


def main():
    res = {}
    for tag, jid in JOBS.items():
        d = json.loads((BASE / jid / "character_design.json").read_text())
        res[f"design_{tag}"] = [
            {"name": c["name"], "template": c["template"],
             "height_px": c["height_px"],
             "scale_ratio": c.get("scale_ratio"),
             "head_ratio": c["head_ratio"]} for c in d]
        print(f"design {tag}: {[(c['name'], c['height_px'], c.get('scale_ratio')) for c in d]}")
    shots = {"L02": ((17, 27), (22, 58)), "L01": ((1, 38), (6, 34))}
    # Loop 01 tracking remap: R18 shot 7 == R19 shot 6 (re-flow).
    for loop, sfs in shots.items():
        for shot, f in sfs:
            for tag in (f"{loop}_R18", f"{loop}_R19"):
                if loop == "L01" and shot == 6 and tag.endswith("R18"):
                    shot_eff = 7
                else:
                    shot_eff = shot
                arr = frame(JOBS[tag], shot_eff, f)
                ds = discs(arr)
                for d in ds:
                    d["extent"] = extent(arr, d)
                res[f"shot{shot_eff}_{tag}"] = {"discs": [
                    {k: (round(v, 1) if isinstance(v, float) else v)
                     for k, v in d.items()} for d in ds]}
                print(f"{loop} shot{shot_eff} f{f} {tag}: " +
                      ", ".join(f"cx={d['cx']:.0f} d={d['diam']:.0f} "
                                f"ext={d['extent']}" for d in ds))
    (OUT / "child_height.json").write_text(json.dumps(res, indent=1))
    print("wrote child_height.json")


if __name__ == "__main__":
    main()
