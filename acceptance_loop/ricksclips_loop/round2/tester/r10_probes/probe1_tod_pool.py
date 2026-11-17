"""R10 probe 1: TOD identical boxes, light pool, R9->R10 change, staging, head sizes.
Read-only on delivered frames. Writes JSON + crops under r10_probes/.
Boxes were chosen from READING the frames (see scorecard): plain wall in
both rounds. Cave box caveat: #9's camera changed in R10, so the cave box
is a different physical wall patch of the same material in each round.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R9 = Path("/home/hatch/workspace/agent/jobs/req_76dd3116401c/frames")
R10 = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r10_probes")
OUT.mkdir(parents=True, exist_ok=True)


def arr(job, shot, f):
    return np.asarray(Image.open(job / f"shot_{shot:03d}" / f"f{f:04d}.png").convert("RGB")).astype(float)


def rb(a):
    m = a.reshape(-1, 3).mean(axis=0)
    return {"mean_rgb": [round(float(v), 1) for v in m],
            "R/B": round(float(m[0] / m[2]), 3), "lum": round(float(m.mean()), 1)}


# ---- 1. TOD identical boxes ----
# (y0, y1, x0, x1). Forge: same camera both rounds. Cave: camera moved;
# boxes verified plain-wall in both rounds by crop inspection.
BOXES = {
    "forge_wall_#3f45": (3, 45, (150, 280, 1200, 1600)),
    "forge_floor_#3f05": (3, 5, (1000, 1060, 700, 950)),
    "cave_wallA_#9f44": (9, 44, (30, 130, 600, 850)),
    "cave_wallB_#9f44": (9, 44, (20, 120, 150, 400)),
    "cave_floor_#9f44": (9, 44, (950, 1050, 600, 950)),
}
tod = {}
for name, (shot, f, (y0, y1, x0, x1)) in BOXES.items():
    tod[name] = {}
    for tag, job in (("R9", R9), ("R10", R10)):
        a = arr(job, shot, f)[y0:y1, x0:x1]
        tod[name][tag] = rb(a)
        Image.fromarray(arr(job, shot, f)[y0:y1, x0:x1].astype(np.uint8)).save(
            OUT / f"tod_{name}_{tag}.png")
    a9 = arr(R9, shot, f)[y0:y1, x0:x1]
    a10 = arr(R10, shot, f)[y0:y1, x0:x1]
    tod[name]["changed_frac"] = round(float((np.abs(a9 - a10).sum(axis=2) > 0).mean()), 3)
    tod[name]["gap_delta"] = None
print(json.dumps(tod, indent=1))

# ---- 2. Light pool: floor band under anvil, #3, f5..f80 ----
pool = {}
for f in [5, 10, 20, 30, 40, 45, 50, 55, 60, 65, 70, 75, 80]:
    pool[f] = {}
    for tag, job in (("R9", R9), ("R10", R10)):
        a = arr(job, 3, f)[880:1000, 450:750]
        pool[f][tag] = rb(a)
print("POOL", json.dumps(pool, indent=1))

# ---- 3. R9->R10 mid-frame change fractions ----
change = {}
for shot in range(17):
    files = sorted((R10 / f"shot_{shot:03d}").glob("f*.png"))
    mid = files[len(files) // 2].name
    a = np.asarray(Image.open(R9 / f"shot_{shot:03d}" / mid).convert("RGB")).astype(int)
    b = np.asarray(Image.open(R10 / f"shot_{shot:03d}" / mid).convert("RGB")).astype(int)
    d = np.abs(a - b).sum(axis=2)
    change[shot] = {"frame": mid, "changed_frac": round(float((d > 0).mean()), 3),
                    "mean_diff": round(float(np.abs(a - b).mean()), 2)}
print("CHANGE", json.dumps(change, indent=1))

# ---- 4. Staging duplication: pairwise MAD on 480x270 grey mid-frames ----
mids = []
for shot in range(17):
    files = sorted((R10 / f"shot_{shot:03d}").glob("f*.png"))
    im = Image.open(files[len(files) // 2]).convert("L").resize((480, 270))
    mids.append(np.asarray(im).astype(float))
pairs, mn = [], 1e9
for i in range(17):
    for j in range(i + 1, 17):
        mad = float(np.abs(mids[i] - mids[j]).mean())
        pairs.append(mad)
        mn = min(mn, mad)
dup = {"n_pairs": len(pairs), "min_mad": round(mn, 2),
       "pairs_below_20": sum(1 for p in pairs if p < 20)}
print("DUP", json.dumps(dup))

# ---- 5. Head sizes at mid-frames (face-blob detector, same as gaze probe) ----
from scipy import ndimage
FACE = np.array([247, 243, 232])


def heads_in(a):
    d = np.abs(a.astype(np.int16) - FACE).sum(axis=2)
    lab, n = ndimage.label(d < 40)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    objs = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if sizes[i] < 800:
            continue
        sl = objs[i - 1]
        h = sl[0].stop - sl[0].start
        w = sl[1].stop - sl[1].start
        if w < 40 or h < 40 or abs(w - h) / max(w, h) > 0.35:
            continue
        out.append((w, h))
    return sorted(out)


heads = {}
for shot in range(17):
    files = sorted((R10 / f"shot_{shot:03d}").glob("f*.png"))
    a = np.asarray(Image.open(files[len(files) // 2]).convert("RGB"))
    hs = heads_in(a)
    heads[shot] = {"n": len(hs), "widths": [w for w, _ in hs]}
print("HEADS", json.dumps(heads, indent=1))

json.dump({"tod": tod, "pool": pool, "change": change, "dup": dup,
           "heads": heads}, open(OUT / "s_tod_pool_change.json", "w"), indent=1)
print("WROTE s_tod_pool_change.json")
