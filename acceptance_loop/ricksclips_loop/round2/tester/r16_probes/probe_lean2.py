"""R16 probe: walk-lean sign v2 (R16-4), torso-colour centroid method.

probe_walklean's band-median lean was contaminated (subtitle text
+ frame-bottom cropping + background dark elements). This probe
uses the character's DISTINCT TOP COLOUR: Be Ti's yellow top in
#19, An's blue top in #8/#3. Lean proxy = torso-colour centroid
x minus head-disc centre x, per frame, in the band below the
head. Leftward run, FORWARD lean: torso hangs down-right, proxy
> 0. Rightward, FORWARD lean: torso hangs down-left, proxy < 0.
Head tracks are reused from walklean.json. Also saves a
head-stabilised strip for #19 (visual governs).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R15": "req_80be4e5ca4dd", "R16": "req_b0fe5da148b7"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def torso_mask(arr, kind):
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    if kind == "yellow":
        return (r > 170) & (g > 120) & (b < 120) & ((r - b) > 80)
    return (b > 110) & ((b - r) > 40) & ((b - g) > 15) & (r < 130)


def main():
    walk = json.loads((OUT / "walklean.json").read_text())
    res = {}
    strips = {}
    for key, kind, direction in (("shot19", "yellow", "left"),
                                 ("shot8", "blue", "right"),
                                 ("shot3", "blue", "right")):
        shot = int(key[4:])
        for job in ("R15", "R16"):
            series = walk[f"{key}_{job}"]["series"]
            rows = []
            crops = []
            for s in series:
                arr = frame(job, shot, s["f"])
                cx, d = s["cx"], s["diam"]
                y0 = int(s["cy"] + d / 2)
                x0 = max(0, int(cx - 1.2 * d))
                x1 = min(arr.shape[1], int(cx + 1.2 * d))
                y1 = min(arr.shape[0], int(y0 + 1.2 * d))
                m = torso_mask(arr, kind)[y0:y1, x0:x1]
                ys, xs = np.where(m)
                if len(xs) < 100:
                    rows.append({"f": s["f"], "n": int(len(xs)), "proxy": None})
                    continue
                tcx = float(xs.mean()) + x0
                rows.append({"f": s["f"], "n": int(len(xs)),
                             "head_cx": round(cx, 1),
                             "torso_cx": round(tcx, 1),
                             "proxy": round(tcx - cx, 1)})
                if key == "shot19" and s["f"] % 4 == 0:
                    im = Image.open(BASE / JOBS[job] / "frames" /
                                    f"shot_{shot:03d}" / f"f{s['f']:04d}.png")
                    cx0 = max(0, int(cx) - 250)
                    crops.append(im.crop((cx0, max(0, int(s["cy"]) - 300),
                                          min(1920, cx0 + 500),
                                          min(1080, int(s["cy"]) + 300))))
            vals = [r["proxy"] for r in rows if r["proxy"] is not None]
            mid = vals[3:-3] if len(vals) > 8 else vals
            correct = [(v > 0) if direction == "left" else (v < 0) for v in mid]
            res[f"{key}_{job}"] = {
                "direction": direction, "n": len(vals),
                "median_proxy": round(float(np.median(mid)), 1) if mid else None,
                "frac_forward": round(float(np.mean(correct)), 2) if correct else None,
                "rows": rows}
            print(f"{key} {job}: n={len(vals)} median_proxy={res[f'{key}_{job}']['median_proxy']} "
                  f"frac_forward={res[f'{key}_{job}']['frac_forward']}")
            if crops:
                strips[job] = crops
    # Stabilised strip for #19: R15 row over R16 row.
    if strips:
        w, h = strips["R15"][0].size
        n = min(len(strips["R15"]), len(strips["R16"]))
        canvas = Image.new("RGB", (w * n, h * 2), (255, 255, 255))
        for j, job in enumerate(("R15", "R16")):
            for i in range(n):
                canvas.paste(strips[job][i], (i * w, j * h))
        canvas.save(OUT / "lean_strip_19.png")
        print(f"wrote lean_strip_19.png ({n} frames/row)")
    (OUT / "lean2.json").write_text(json.dumps(res, indent=1))
    print("wrote lean2.json")


if __name__ == "__main__":
    main()
