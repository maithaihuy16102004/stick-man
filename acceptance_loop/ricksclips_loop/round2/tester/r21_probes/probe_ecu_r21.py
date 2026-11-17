"""R21 probe: Loop 02 #21 ECU reframe (R20-D1) + #16 object_insert.

Face mask: face-fill (247,243,232), abs-diff-sum < 40.
Brass mask: (203,160,72), abs-diff-sum < 60 (R20 d2 method used
brass near the hand; here whole-frame brass + lock-region brass).
Right margin: 1920 - (rightmost brass px in the lock region).
Lock region: rows 300-900, cols 900-1920 (calibrated on R19 f14).
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee",
        "R21": "req_7fb12d9d28be"}
OUT = Path(__file__).resolve().parent / "ecu_r21.json"
FACE = np.array([247, 243, 232])
BRASS = np.array([203, 160, 72])


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def face_px(a):
    return int((np.abs(a - FACE).sum(axis=2) < 40).sum())


def brass_stats(a, rows=slice(300, 900), cols=slice(900, 1920)):
    m = np.abs(a - BRASS).sum(axis=2) < 60
    sub = m[rows, cols]
    ys, xs = np.where(sub)
    if len(xs) == 0:
        return {"px": 0, "cx": None, "cy": None, "right_margin": None,
                "xmax": None}
    xs = xs + cols.start
    return {"px": int(sub.sum()), "cx": round(float(xs.mean()), 1),
            "cy": round(float(ys.mean() + rows.start), 1),
            "right_margin": int(1920 - xs.max()), "xmax": int(xs.max())}


def head_disc(a):
    """Largest face-fill component >= 3000px: (cx, cy, area, bbox)."""
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    best = None
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= 3000 and (best is None or len(xs) > best[0]):
            best = (len(xs), float(xs.mean()), float(ys.mean()),
                    int(xs.min()), int(xs.max()), int(ys.min()),
                    int(ys.max()))
    return best


def main():
    res = {}
    for job in ("R19", "R20", "R21"):
        # #21: all 29 frames, face px + brass stats; f14 detail
        series = []
        for f in range(29):
            a = frame(job, 21, f)
            series.append({"f": f, "face_px": face_px(a),
                           **brass_stats(a)})
        a14 = frame(job, 21, 14)
        disc = head_disc(a14)
        res[f"s21_{job}"] = {
            "face_px_f14": face_px(a14),
            "face_px_min": min(s["face_px"] for s in series),
            "face_px_max": max(s["face_px"] for s in series),
            "brass_f14": brass_stats(a14),
            "brass_cx_min": min(s["cx"] for s in series if s["cx"]),
            "brass_cx_max": max(s["cx"] for s in series if s["cx"]),
            "right_margin_min": min(s["right_margin"] for s in series
                                    if s["right_margin"] is not None),
            "head_disc_f14": disc,
            "series": series}
        print(job, "#21 f14 face_px", face_px(a14),
              "brass", brass_stats(a14), "disc", disc)
        # #16: all 27 frames: face px + brass (key) + head disc presence
        s16 = []
        for f in range(27):
            a = frame(job, 16, f)
            s16.append({"f": f, "face_px": face_px(a),
                        **brass_stats(a, slice(0, 1080), slice(0, 1920))})
        a16 = frame(job, 16, 13)
        res[f"s16_{job}"] = {
            "face_px_f13": face_px(a16),
            "face_px_range": [min(s["face_px"] for s in s16),
                              max(s["face_px"] for s in s16)],
            "brass_f13": brass_stats(a16, slice(0, 1080), slice(0, 1920)),
            "head_disc_f13": head_disc(a16),
            "series": s16}
        print(job, "#16 f13 face_px", face_px(a16),
              "brass", brass_stats(a16, slice(0, 1080), slice(0, 1920)),
              "disc", head_disc(a16))
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
