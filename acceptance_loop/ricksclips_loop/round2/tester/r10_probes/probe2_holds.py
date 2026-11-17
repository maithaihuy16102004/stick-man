"""R10 probe 2: sparks, insert, head intrusion, bun, scarf, wall MAD.
Read-only on delivered frames. Positive control for the intrusion
detector: R8 job frames (R8-D1 defect must reproduce there).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R8 = Path("/home/hatch/workspace/agent/jobs/req_97c74b74a13f/frames")
R9 = Path("/home/hatch/workspace/agent/jobs/req_76dd3116401c/frames")
R10 = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r10_probes")
FACE = np.array([247, 243, 232])


def load(job, shot, f):
    return np.asarray(Image.open(job / f"shot_{shot:03d}" / f"f{f:04d}.png").convert("RGB"))


def heads_in(arr):
    d = np.abs(arr.astype(np.int16) - FACE).sum(axis=2)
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
        sub = lab[sl] == i
        ys, xs = np.where(sub)
        out.append({"cx": float(xs.mean() + sl[1].start),
                    "cy": float(ys.mean() + sl[0].start),
                    "r": (w + h) / 4.0, "w": w, "h": h,
                    "top": sl[0].start, "bottom": sl[0].stop})
    return sorted(out, key=lambda t: t["cx"])


# ---- 1. Sparks: R9 method, #3 f0-40 ----
spark = {}
sigs = []
for f in range(41):
    a = load(R10, 3, f)[650:820, 450:700].astype(int)
    mask = (a[:, :, 0] > 240) & (a[:, :, 1] > 170) & (a[:, :, 2] < 200)
    spark[f] = int(mask.sum())
    sigs.append(mask.tobytes())
spark_out = {"series": spark, "ambient_max_f0_19": max(spark[f] for f in range(20)),
             "pulse_max": max(spark.values()),
             "pulse_argmax": max(spark, key=spark.get),
             "n_distinct_sigs": len(set(sigs)), "n_frames": len(sigs)}
print("SPARKS", json.dumps(spark_out))

# ---- 2. Insert: #4 all 24 frames ----
f0 = load(R10, 4, 0).astype(int)
ins = []
for f in range(24):
    a = load(R10, 4, f).astype(int)
    face = int((np.abs(a - FACE).sum(axis=2) < 40).sum())
    navy = int(((a.sum(axis=2) < 200) & (a[:, :, 2] > a[:, :, 0] + 10)).sum())
    diff = np.abs(a - f0).sum(axis=2)
    br = int((diff[540:, 960:] > 0).sum())
    ins.append({"f": f, "face_px": face, "navy_px": navy,
                "diff_vs_f0": int((diff > 0).sum()), "br_change": br})
print("INSERT face max", max(i["face_px"] for i in ins),
      "navy range", min(i["navy_px"] for i in ins), max(i["navy_px"] for i in ins),
      "br max", max(i["br_change"] for i in ins))

# ---- 3. Head intrusion: grey-stone px inside head discs, #0 ----
def intrusion(job, shot, frames):
    out = {}
    for f in frames:
        a = load(job, shot, f)
        ai = a.astype(int)
        grey = ((ai.max(axis=2) - ai.min(axis=2)) < 10) & (ai[:, :, 0] > 80) & \
               (ai[:, :, 0] < 200) & (ai.sum(axis=2) < 550)
        lab, n = ndimage.label(grey)
        sizes = np.bincount(lab.ravel()) if n else np.array([0])
        res = []
        for h in heads_in(a):
            yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
            disc = (xx - h["cx"]) ** 2 + (yy - h["cy"]) ** 2 <= (h["r"] * 0.95) ** 2
            ids, cnt = np.unique(lab[disc], return_counts=True)
            best = 0
            for i, c in zip(ids, cnt):
                if i > 0 and sizes[i] >= 20:
                    best = max(best, int(c))
            res.append({"cx": round(h["cx"]), "cy": round(h["cy"]),
                        "largest": best})
        out[f] = res
    return out

r10_intr = intrusion(R10, 0, range(115))
mx = max(h["largest"] for v in r10_intr.values() for h in v)
win = max((max(h["largest"] for h in v) for f, v in r10_intr.items() if 12 <= f <= 23), default=0)
print("INTRUSION R10 #0 max largest:", mx, "| R8-D1 window f12-23 max:", win)
ctrl = None
if R8.exists():
    ctrl = intrusion(R8, 0, [13, 15, 21])
    print("CONTROL R8:", {f: [h["largest"] for h in v] for f, v in ctrl.items()})
else:
    print("CONTROL: R8 job dir missing")

# ---- 4. Bun: topmost navy px above Linh's head, #3 ----
bun = []
for f in range(91):
    a = load(R10, 3, f)
    hs = heads_in(a)
    if not hs:
        bun.append(None)
        continue
    h = hs[0]  # Linh, leftmost
    ai = a.astype(int)
    x0, x1 = int(h["cx"] - 0.4 * h["r"]), int(h["cx"] + 0.4 * h["r"])
    col = ai[:max(0, h["top"]), x0:x1]
    navy = (col.sum(axis=2) < 220) & (col[:, :, 2] > col[:, :, 0] + 5)
    ys = np.where(navy.any(axis=1))[0]
    bun.append(int(ys[0]) if len(ys) else None)
bun_ok = [b for b in bun if b is not None]
print("BUN #3 top y: min", min(bun_ok), "max", max(bun_ok), "n", len(bun_ok))

# ---- 5. Scarf: yellow bbox vs head disc, R9 vs R10 ----
def scarf(job, shot, f, pick=0):
    a = load(job, shot, f)
    ai = a.astype(int)
    hs = heads_in(a)
    h = hs[pick]
    yel = (ai[:, :, 0] > 200) & (ai[:, :, 1] > 150) & (ai[:, :, 2] < 100) & \
          (ai[:, :, 0] > ai[:, :, 2] + 80)
    # restrict to a window around/below Linh's head
    x0, x1 = int(h["cx"] - 1.2 * h["r"]), int(h["cx"] + 1.2 * h["r"])
    y0, y1 = int(h["cy"] - 0.5 * h["r"]), int(h["cy"] + 1.6 * h["r"])
    sub = yel[y0:y1, x0:x1]
    ys, xs = np.where(sub)
    if len(xs) == 0:
        return None
    return {"head_bottom": h["bottom"], "head_r": round(h["r"], 1),
            "yel_top": int(ys.min() + y0), "yel_bottom": int(ys.max() + y0),
            "yel_width": int(xs.max() - xs.min() + 1),
            "width_over_r": round(float((xs.max() - xs.min() + 1) / h["r"]), 2),
            "overlap_px": int(h["bottom"] - (ys.min() + y0))}

scarf_out = {}
for shot, f in ((3, 45), (9, 44), (11, 50)):
    scarf_out[f"#{shot}f{f}"] = {"R9": scarf(R9, shot, f), "R10": scarf(R10, shot, f)}
print("SCARF", json.dumps(scarf_out, indent=1))

# ---- 6. Wall MAD: fixed camera within shots ----
def wall_mad(job, shot, box, step=6):
    y0, y1, x0, x1 = box
    files = sorted((job / f"shot_{shot:03d}").glob("f*.png"))
    base = np.asarray(Image.open(files[0]).convert("RGB")).astype(float)[y0:y1, x0:x1]
    out = []
    for i in range(0, len(files), step):
        a = np.asarray(Image.open(files[i]).convert("RGB")).astype(float)[y0:y1, x0:x1]
        out.append(round(float(np.abs(a - base).mean()), 2))
    return out

mad = {
    "#11_wall": wall_mad(R10, 11, (130, 280, 560, 820)),
    "#12_wall": wall_mad(R10, 12, (100, 300, 750, 1150)),
    "#9_sidewall": wall_mad(R10, 9, (100, 300, 1500, 1800)),
    "#3_forgewall": wall_mad(R10, 3, (150, 280, 1200, 1600), step=6),
}
for k, v in mad.items():
    print("MAD", k, "max", max(v), "series", v)

json.dump({"sparks": spark_out, "insert": ins,
           "intrusion_max": mx, "intrusion_window_max": win,
           "control_R8": {str(f): [h["largest"] for h in v] for f, v in ctrl.items()} if ctrl else None,
           "bun": {"min": min(bun_ok), "max": max(bun_ok), "series": bun},
           "scarf": scarf_out, "wall_mad": mad},
          open(OUT / "s_holds.json", "w"), indent=1)
print("WROTE s_holds.json")
