"""R21 probe: Loop 01 #3 effects on delivered frames, R20 vs R21.

Crop is identical R20->R21 (diffmap: only strike-window frames
differ), so R20 anchors apply to both rounds. Contact ~(585,815)
(R20 scorecard); sparks projection (598.8, 812.6) per ATLAS probe.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R20": "req_c15fc20a2a07", "R21": "req_92bfac980854"}
OUT = Path(__file__).resolve().parent / "effects_r21.json"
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
    # ---- ring/star: anvil neighbourhood bright px ----
    for job in ("R20", "R21"):
        ring = {}
        for f in (6, 17, 18, 19, 20, 21, 22, 30):
            b = bright_mask(frame(job, 3, f))
            ring[f] = int(b[650:950, 450:750].sum())
        res[f"ring_{job}"] = ring
        print(job, "ring anvil-nbhd:", ring)
    # ---- embers: persistence window. Burst region rows 500-900,
    # cols 400-800, spark mask + warm-dot mask. Primary dead after
    # ~f30 (contact f18.3 + 12f lifetime); secondary embers live
    # to ~f48 (delay 6 + 24f lifetime). ----
    for job in ("R20", "R21"):
        track = []
        for f in (24, 28, 30, 32, 36, 40, 44, 48, 52):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:500, :] = False; m[900:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            comps = components(m, 5)
            rounds = [c for c in comps if c["aspect"] <= 1.5]
            track.append({"f": f, "spark_px": int(m.sum()),
                          "n": len(comps),
                          "n_round": len(rounds),
                          "areas": sorted(c["area"] for c in comps),
                          "aspects": sorted(c["aspect"] for c in comps),
                          "round_comps": rounds})
        res[f"ember_track_{job}"] = track
        for t in track:
            print(job, "f%(f)2d spark_px=%(spark_px)5d n=%(n)2d round=%(n_round)2d areas=%(areas)s" % t)
    # ---- ember colours at f36: mean colour of round comps ----
    for job in ("R20", "R21"):
        a = frame(job, 3, 36)
        m = spark_mask(a)
        m[:500, :] = False; m[900:, :] = False
        m[:, :400] = False; m[:, 800:] = False
        comps = components(m, 5)
        cols = []
        for c in comps:
            if c["aspect"] <= 1.5:
                patch = a[max(0, int(c["cy"]) - 2):int(c["cy"]) + 3,
                          max(0, int(c["cx"]) - 2):int(c["cx"]) + 3]
                cols.append([round(float(patch[:, :, k].mean()), 0)
                             for k in range(3)])
        res[f"ember_colours_f36_{job}"] = cols
        print(job, "f36 round-comp colours:", cols)
    # ---- debris: ground window (y > 860) components f28/f32/f40 ----
    for job in ("R20", "R21"):
        for f in (28, 32, 40):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:860, :] = False; m[1000:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            comps = components(m, 5)
            res[f"debris_f{f}_{job}"] = {
                "n": len(comps),
                "areas": sorted(c["area"] for c in comps),
                "aspects": sorted(c["aspect"] for c in comps)}
            print(job, f"debris f{f}: n={len(comps)} areas={sorted(c['area'] for c in comps)}")
    # ---- glow/dust tan-lift, below-contact band ----
    ssx, ssy = 598.8, 812.6
    r0, r1 = int(ssy + 10), int(ssy + 140)
    c0, c1 = int(ssx - 120), int(ssx + 120)
    for job in ("R20", "R21"):
        lift = {}
        for f in (6, 18, 19, 20, 21, 22, 23, 24, 26, 28, 30, 48):
            a = frame(job, 3, f)
            lift[f] = int(tan_mask(a)[r0:r1, c0:c1].sum())
        res[f"tanlift_{job}"] = lift
        print(job, "tan-lift:", lift)
    json.dump(res, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
