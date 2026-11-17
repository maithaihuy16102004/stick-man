"""R12 probe 5: holds — sparks, insert, head intrusion (validated
stone-colour detector + R8 positive control), bun, scarf, wall MAD,
staging variety, walk travel, subtitles, audio. Read-only."""
import json
import math
import wave
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R8 = Path("/home/hatch/workspace/agent/jobs/req_97c74b74a13f/frames")
R11 = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e/frames")
R12 = Path("/home/hatch/workspace/agent/jobs/req_e07ea01471d1/frames")
JOB11 = Path("/home/hatch/workspace/agent/jobs/req_e07ea01471d1")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r12_probes")
FACE = np.array([247, 243, 232])
STONE = np.array([140, 136, 128])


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


out = {}

# ---- 1. Sparks: R9/R11 method, #3 f0-40 ----
spark = {}
sigs = []
for f in range(41):
    a = load(R12, 3, f)[650:820, 450:700].astype(int)
    mask = (a[:, :, 0] > 240) & (a[:, :, 1] > 170) & (a[:, :, 2] < 200)
    spark[f] = int(mask.sum())
    sigs.append(mask.tobytes())
out["sparks"] = {"series": spark,
                 "ambient_max_f0_19": max(spark[f] for f in range(20)),
                 "pulse_max": max(spark.values()),
                 "pulse_argmax": max(spark, key=spark.get),
                 "n_distinct_sigs": len(set(sigs)), "n_frames": len(sigs)}
print("SPARKS", json.dumps(out["sparks"]), flush=True)

# ---- 2. Insert: #4 all 24 frames ----
ins = []
for f in range(24):
    a = load(R12, 4, f).astype(int)
    face = int((np.abs(a - FACE).sum(axis=2) < 40).sum())
    ins.append(face)
out["insert_face_px_max"] = max(ins)
print("INSERT face px max:", max(ins), flush=True)

# ---- 3. Head intrusion: stone-colour detector, #0 ----
def intrusion(job, shot, frames):
    res = {}
    for f in frames:
        a = load(job, shot, f)
        ai = a.astype(int)
        stone = np.abs(ai - STONE).sum(axis=2) < 30
        lab, n = ndimage.label(stone)
        sizes = np.bincount(lab.ravel()) if n else np.array([0])
        per = []
        for h in heads_in(a):
            yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
            disc = (xx - h["cx"]) ** 2 + (yy - h["cy"]) ** 2 <= (h["r"] * 0.95) ** 2
            ids, cnt = np.unique(lab[disc], return_counts=True)
            best = 0
            for i, c in zip(ids, cnt):
                if i > 0 and sizes[i] >= 20:
                    best = max(best, int(c))
            per.append(best)
        res[f] = per
    return res

ctrl = intrusion(R8, 0, [13, 15, 21])
print("CONTROL R8:", ctrl, flush=True)
r11_intr = intrusion(R12, 0, range(115))
mx = max(max(v) for v in r11_intr.values() if v)
win = max(max(r11_intr[f]) for f in range(12, 24) if r11_intr[f])
out["intrusion"] = {"control_R8": {str(k): v for k, v in ctrl.items()},
                    "R12_max": mx, "R12_window_f12_23_max": win}
print("INTRUSION R12 #0 max:", mx, "window:", win, flush=True)

# ---- 4. Bun: #3 ----
bun = []
for f in range(91):
    a = load(R12, 3, f)
    hs = heads_in(a)
    if not hs:
        bun.append(None)
        continue
    h = hs[0]
    ai = a.astype(int)
    x0, x1 = int(h["cx"] - 0.4 * h["r"]), int(h["cx"] + 0.4 * h["r"])
    col = ai[:max(0, h["top"]), x0:x1]
    navy = (col.sum(axis=2) < 220) & (col[:, :, 2] > col[:, :, 0] + 5)
    ys = np.where(navy.any(axis=1))[0]
    bun.append(int(ys[0]) if len(ys) else None)
bok = [b for b in bun if b is not None]
out["bun"] = {"min": min(bok), "max": max(bok), "n": len(bok)}
print("BUN #3 top y min/max:", min(bok), max(bok), flush=True)

# ---- 5. Scarf: R11 vs R12 ----
def scarf(job, shot, f, pick=0):
    a = load(job, shot, f)
    ai = a.astype(int)
    hs = heads_in(a)
    h = hs[pick]
    yel = (ai[:, :, 0] > 200) & (ai[:, :, 1] > 150) & (ai[:, :, 2] < 100) & \
          (ai[:, :, 0] > ai[:, :, 2] + 80)
    x0, x1 = int(h["cx"] - 1.2 * h["r"]), int(h["cx"] + 1.2 * h["r"])
    y0, y1 = int(h["cy"] - 0.5 * h["r"]), int(h["cy"] + 1.6 * h["r"])
    sub = yel[y0:y1, x0:x1]
    ys, xs = np.where(sub)
    if len(xs) == 0:
        return None
    return {"head_bottom": h["bottom"], "head_r": round(h["r"], 1),
            "yel_top": int(ys.min() + y0),
            "width_over_r": round(float((xs.max() - xs.min() + 1) / h["r"]), 2),
            "gap_px": int((ys.min() + y0) - h["bottom"])}

sc = {}
for shot, f in ((3, 45), (9, 44), (11, 50)):
    sc[f"#{shot}f{f}"] = {"R11": scarf(R11, shot, f),
                          "R12": scarf(R12, shot, f)}
out["scarf"] = sc
print("SCARF", json.dumps(sc, indent=1), flush=True)

# ---- 6. Wall MAD ----
def wall_mad(job, shot, box, step=6):
    y0, y1, x0, x1 = box
    files = sorted((job / f"shot_{shot:03d}").glob("f*.png"))
    base = np.asarray(Image.open(files[0]).convert("RGB")).astype(float)[y0:y1, x0:x1]
    vals = []
    for i in range(0, len(files), step):
        a = np.asarray(Image.open(files[i]).convert("RGB")).astype(float)[y0:y1, x0:x1]
        vals.append(round(float(np.abs(a - base).mean()), 2))
    return vals

mad = {
    "#11_wall": wall_mad(R12, 11, (130, 280, 560, 820)),
    "#9_sidewall": wall_mad(R12, 9, (100, 300, 1500, 1800)),
    "#3_forgewall": wall_mad(R12, 3, (150, 280, 1200, 1600)),
}
out["wall_mad"] = {k: {"max": max(v), "series": v} for k, v in mad.items()}
for k, v in mad.items():
    print("MAD", k, "max", max(v), flush=True)

# ---- 7. Staging variety: mid-frame pairs ----
mids = []
for shot in range(16):
    files = sorted((R12 / f"shot_{shot:03d}").glob("f*.png"))
    a = np.asarray(Image.open(files[len(files) // 2]).convert("RGB")
                   ).astype(float)
    mids.append(a[::4, ::4])
low = []
mn = 1e9
for i in range(16):
    for j in range(i + 1, 16):
        m = float(np.abs(mids[i] - mids[j]).mean())
        mn = min(mn, m)
        if m < 20:
            low.append((i, j, round(m, 2)))
out["staging"] = {"pairs_below_20": low, "min_mad": round(mn, 2)}
print("STAGING pairs<20:", low, "min MAD:", round(mn, 2), flush=True)

# ---- 8. Walk travel #7: red-centroid ----
def red_cx(job, shot, f):
    a = load(job, shot, f).astype(int)
    m = (a[:, :, 0] > 150) & (a[:, :, 0] - a[:, :, 2] > 60) & (a[:, :, 1] < 120)
    ys, xs = np.where(m)
    return float(xs.mean()) if len(xs) else float("nan")

c0, c1 = red_cx(R12, 7, 0), red_cx(R12, 7, 67)
out["walk_#7"] = {"f0_cx": round(c0, 1), "f67_cx": round(c1, 1),
                  "travel": round(c1 - c0, 1)}
print("WALK #7 travel:", round(c1 - c0, 1), flush=True)

# ---- 9. Subtitles ----
subs = json.load(open(JOB11 / "subtitles.json"))
phrases = []
font_set = set()


def walk(o):
    if isinstance(o, dict):
        if "text" in o and isinstance(o["text"], str):
            phrases.append(o["text"])
        if "font_px" in o:
            font_set.add(o["font_px"])
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)


walk(subs)
out["subtitles"] = {"n_phrases": len(phrases),
                    "max_chars": max(len(p) for p in phrases),
                    "font_px": sorted(font_set),
                    "phrases": phrases}
print("SUBS:", len(phrases), "phrases, max", max(len(p) for p in phrases),
      "chars, fonts", sorted(font_set), flush=True)

# ---- 10. Audio ----
mv = json.load(open(JOB11 / "mp4_verification.json"))
out["mp4_verification"] = {"passed": mv.get("passed"),
                           "failures": mv.get("failures"),
                           "detail": str(mv)[:400]}
mix = JOB11 / "audio" / "mix.wav"
if mix.exists():
    w = wave.open(str(mix))
    n = w.getnframes()
    raw = w.readframes(n)
    sr = w.getframerate()
    sw = w.getsampwidth()
    ch = w.getnchannels()
    arr = np.frombuffer(raw, dtype=np.int16 if sw == 2 else np.int8)
    arr = arr.reshape(-1, ch).mean(axis=1) / (32768.0 if sw == 2 else 128.0)
    peak = 20 * math.log10(max(np.abs(arr).max(), 1e-9))
    rms = 20 * math.log10(max(np.sqrt((arr ** 2).mean()), 1e-9))
    # silence after 58.6s (end card)
    tail = arr[int(58.6 * sr):]
    tail_rms = 20 * math.log10(max(np.sqrt((tail ** 2).mean()), 1e-9))
    out["mix"] = {"peak_db": round(peak, 1), "rms_db": round(rms, 1),
                  "tail_after_58.6_rms_db": round(tail_rms, 1),
                  "duration_s": round(n / sr, 2)}
    print("MIX peak/rms/tail:", round(peak, 1), round(rms, 1),
          round(tail_rms, 1), flush=True)
else:
    out["mix"] = None
    print("MIX: no mix.wav", flush=True)
vm = json.load(open(JOB11 / "voices_manifest.json"))
out["voices"] = str(vm)[:300]
fs = json.load(open(JOB11 / "foley_sync.json"))
out["foley_count"] = len(fs) if isinstance(fs, list) else str(fs)[:100]
print("VOICES:", str(vm)[:200], flush=True)
print("FOLEY:", out["foley_count"], flush=True)

json.dump(out, open(OUT / "s_holds.json", "w"), indent=1, default=str)
print("WROTE s_holds.json")
