"""R17 probe 5b: finish the holds (sparks/insert/intrusion/bun
re-run with full output saved) + subtitles/audio checks written
for the ACTUAL subtitles.json structure (list of 7 cues, each
with a 'phrases' list and 'windows'; no 'text'/'font_px' keys —
the adapted probe5 walk found nothing, so this pass measures
from the real structure plus mp4_verification + mix levels).
"""
import json
import math
import wave
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R8 = Path("/home/hatch/workspace/agent/jobs/req_97c74b74a13f/frames")
R17 = Path("/home/hatch/workspace/agent/jobs/req_9c93585753df/frames")
JOB = Path("/home/hatch/workspace/agent/jobs/req_9c93585753df")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r17_probes")
FACE = np.array([247, 243, 232])
STONE = np.array([140, 136, 128])
out = {}


def load(job, shot, f):
    return np.asarray(Image.open(job / f"shot_{shot:03d}" / f"f{f:04d}.png").convert("RGB"))


def heads_in(arr):
    d = np.abs(arr.astype(np.int16) - FACE).sum(axis=2)
    lab, n = ndimage.label(d < 40)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    objs = ndimage.find_objects(lab)
    res = []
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
        res.append({"cx": float(xs.mean() + sl[1].start),
                    "cy": float(ys.mean() + sl[0].start),
                    "r": (w + h) / 4.0, "top": sl[0].start,
                    "bottom": sl[0].stop})
    return sorted(res, key=lambda t: t["cx"])


# Sparks.
spark, sigs = {}, []
for f in range(41):
    a = load(R17, 3, f)[650:820, 450:700].astype(int)
    mask = (a[:, :, 0] > 240) & (a[:, :, 1] > 170) & (a[:, :, 2] < 200)
    spark[f] = int(mask.sum())
    sigs.append(mask.tobytes())
out["sparks"] = {"ambient_max_f0_19": max(spark[f] for f in range(20)),
                 "pulse_max": max(spark.values()),
                 "pulse_argmax": max(spark, key=spark.get),
                 "n_distinct_sigs": len(set(sigs)), "n_frames": len(sigs)}
print("SPARKS", json.dumps(out["sparks"]), flush=True)

# Insert.
ins = []
for f in range(24):
    a = load(R17, 4, f).astype(int)
    ins.append(int((np.abs(a - FACE).sum(axis=2) < 40).sum()))
out["insert_face_px_max"] = max(ins)
print("INSERT face px max:", max(ins), flush=True)

# Intrusion.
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
r12_intr = intrusion(R17, 0, range(115))
mx = max(max(v) for v in r12_intr.values() if v)
win = max(max(r12_intr[f]) for f in range(12, 24) if r12_intr[f])
out["intrusion"] = {"control_R8": {str(k): v for k, v in ctrl.items()},
                    "R13_max": mx, "R13_window_f12_23_max": win}
print("CONTROL R8:", ctrl, "INTRUSION R17 max:", mx, "window:", win, flush=True)

# Bun.
bun = []
for f in range(91):
    a = load(R17, 3, f)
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

# Subtitles (real structure).
subs = json.load(open(JOB / "subtitles.json"))
phrases, wins = [], []
for cue in subs:
    phrases.extend(cue.get("phrases", []))
    wins.extend(cue.get("windows", []))
durs = [w["end"] - w["start"] for w in wins]
out["subtitles"] = {"n_cues": len(subs), "n_phrases": len(phrases),
                    "max_chars": max(len(p) for p in phrases),
                    "min_window_s": round(min(durs), 3),
                    "phrases": phrases}
print("SUBS:", len(subs), "cues,", len(phrases), "phrases, max",
      max(len(p) for p in phrases), "chars, min window",
      round(min(durs), 3), "s", flush=True)
# Font size: check manifest / job data for the subtitle font.
man = json.load(open(JOB / "manifest.json"))
out["manifest_subtitle_keys"] = str(man)[:200]

# Audio.
mv = json.load(open(JOB / "mp4_verification.json"))
out["mp4_verification"] = {"passed": mv.get("passed"),
                           "failures": mv.get("failures")}
print("MP4VER:", mv.get("passed"), mv.get("failures"), flush=True)
mix = JOB / "audio" / "mix.wav"
w = wave.open(str(mix))
n = w.getnframes()
raw = w.readframes(n)
sr, sw, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
arr = np.frombuffer(raw, dtype=np.int16 if sw == 2 else np.int8)
arr = arr.reshape(-1, ch).mean(axis=1) / (32768.0 if sw == 2 else 128.0)
peak = 20 * math.log10(max(np.abs(arr).max(), 1e-9))
rms = 20 * math.log10(max(np.sqrt((arr ** 2).mean()), 1e-9))
tail = arr[int(58.6 * sr):]
tail_rms = 20 * math.log10(max(np.sqrt((tail ** 2).mean()), 1e-9))
out["mix"] = {"peak_db": round(peak, 1), "rms_db": round(rms, 1),
              "tail_after_58.6_rms_db": round(tail_rms, 1),
              "duration_s": round(n / sr, 2)}
print("MIX peak/rms/tail:", round(peak, 1), round(rms, 1),
      round(tail_rms, 1), flush=True)
vm = json.load(open(JOB / "voices_manifest.json"))
out["voices"] = str(vm)[:300]
print("VOICES:", str(vm)[:200], flush=True)

json.dump(out, open(OUT / "s_holds2.json", "w"), indent=1, default=str)
print("WROTE s_holds2.json")
