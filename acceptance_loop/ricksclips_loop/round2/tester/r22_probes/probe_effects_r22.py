"""R22 probe: Loop 01 #3 effects on delivered frames, R21 vs R22.

Same anchors as R21 (contact ~(585,815); sparks projection
(598.8, 812.6)) — verified against the R22 crop by the f06
control: if the pre-strike frame differs only in character
pixels, the anchors hold. Decisive persistence measurement:
R21->R22 diff in the air window (rows 500-900, cols 400-800).
R21 verdict: embers gone by ~f34 (air-window diff exactly 0 at
f35+). R22 claim: dots persist to ~f47 (30-frame gate + drag).
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21": "req_92bfac980854", "R22": "req_51209f418a59"}
OUT = Path(__file__).resolve().parent / "effects_r22.json"
FACE = np.array([247, 243, 232])


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def spark_mask(a):
    return ((a[:, :, 0] > 200) & (a[:, :, 1] > 90) & (a[:, :, 1] < 210)
            & (a[:, :, 2] < 120))


def bright_mask(a):
    face = np.abs(a - FACE).sum(axis=2) < 40
    bright = ((a[:, :, 0] > 240) & (a[:, :, 1] > 235) & (a[:, :, 2] > 210))
    return bright & ~face


def tan_mask(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return ((r >= 90) & (r <= 200) & (g >= 70) & (g <= 170)
            & (b >= 50) & (b <= 130) & ((r - b) > 15))


def components(mask, min_area):
    lab, n = ndimage.label(mask)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    boxes = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if sizes[i] < min_area:
            continue
        sl = boxes[i - 1]
        ys, xs = sl
        sub = lab[sl] == i
        yy, xx = np.where(sub)
        w, h = xs.stop - xs.start, ys.stop - ys.start
        out.append({"cx": round(float(xx.mean() + xs.start), 1),
                    "cy": round(float(yy.mean() + ys.start), 1),
                    "w": w, "h": h, "area": int(sizes[i]),
                    "aspect": round(max(w, h) / max(min(w, h), 1), 2)})
    return out


def main():
    res = {}
    # ---- crop/anchor control: pre-strike f06 diff ----
    a06, b06 = frame("R21", 3, 6), frame("R22", 3, 6)
    d06 = int((np.any(a06 != b06, axis=2)).sum())
    res["f06_diff_px"] = d06
    print("f06 R21->R22 diff px:", d06)
    # ---- ring/star: anvil neighbourhood bright px ----
    for job in ("R21", "R22"):
        ring = {}
        for f in (6, 17, 18, 19, 20, 21, 22, 30):
            b = bright_mask(frame(job, 3, f))
            ring[f] = int(b[650:950, 450:750].sum())
        res[f"ring_{job}"] = ring
        print(job, "ring anvil-nbhd:", ring)
    # ---- embers: track + R21->R22 air-window diff series ----
    for job in ("R21", "R22"):
        track = []
        for f in (24, 28, 30, 32, 34, 36, 38, 40, 42, 44, 46, 48, 50, 52):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:500, :] = False; m[900:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            comps = components(m, 5)
            rounds = [c for c in comps if c["aspect"] <= 1.5]
            track.append({"f": f, "spark_px": int(m.sum()),
                          "n": len(comps), "n_round": len(rounds),
                          "areas": sorted(c["area"] for c in comps),
                          "round_comps": rounds})
        res[f"ember_track_{job}"] = track
        for t in track:
            print(job, "f%(f)2d spark_px=%(spark_px)5d n=%(n)2d round=%(n_round)2d areas=%(areas)s" % t)
    air = {}
    for f in list(range(26, 54)):
        a, b = frame("R21", 3, f), frame("R22", 3, f)
        d = np.any(a != b, axis=2)
        d[:500, :] = False; d[900:, :] = False
        d[:, :400] = False; d[:, 800:] = False
        air[f] = int(d.sum())
    res["air_window_diff_R21_R22"] = air
    print("air-window R21->R22 diff:", air)
    # ---- debris: ground window components ----
    for job in ("R21", "R22"):
        for f in (28, 32, 40):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:860, :] = False; m[1000:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            comps = components(m, 5)
            res[f"debris_f{f}_{job}"] = {
                "n": len(comps),
                "areas": sorted(c["area"] for c in comps)}
            print(job, f"debris f{f}: n={len(comps)} areas={sorted(c['area'] for c in comps)}")
    # ---- glow/dust tan-lift, below-contact band ----
    ssx, ssy = 598.8, 812.6
    r0, r1 = int(ssy + 10), int(ssy + 140)
    c0, c1 = int(ssx - 120), int(ssx + 120)
    for job in ("R21", "R22"):
        lift = {}
        for f in (6, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 32, 36, 48):
            a = frame(job, 3, f)
            lift[f] = int(tan_mask(a)[r0:r1, c0:c1].sum())
        res[f"tanlift_{job}"] = lift
        print(job, "tan-lift:", lift)
    # ---- dust tail: R21->R22 diff in the below-contact band ----
    band = {}
    for f in list(range(16, 40)):
        a, b = frame("R21", 3, f), frame("R22", 3, f)
        d = np.any(a != b, axis=2)
        band[f] = int(d[r0:r1, c0:c1].sum())
    res["dust_band_diff_R21_R22"] = band
    print("dust-band R21->R22 diff:", band)
    json.dump(res, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
