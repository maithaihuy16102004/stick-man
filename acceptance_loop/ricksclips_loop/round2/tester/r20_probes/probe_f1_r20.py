"""R20 probe: R18-F1 give_to prop tracking (Loop 02 #15,
object_insert, 41 frames), R20 vs R19 control.

The key (brass) must travel hand-to-hand: in R19 the legacy
give_to parked the prop at the meeting point from u=0 (flat
early track); in R20 it must lerp between the drawn hands.
Measure the brass centroid track (largest brass component in
the frame centre band) per frame, both rounds, plus viewed
strips at f0/f10/f20/f30/f40.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BRASS = np.array([203, 160, 72])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee"}
OUT = Path(__file__).resolve().parent

def key_track(job):
    d = BASE / JOBS[job] / "frames" / "shot_015"
    files = sorted(d.glob("f*.png"))
    rows = []
    for i, fp in enumerate(files):
        arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        mask = np.abs(arr - BRASS).sum(axis=2) < 40
        lab, n = ndimage.label(mask)
        if n == 0:
            rows.append({"f": i, "key": None, "brass_px": 0})
            continue
        sizes = np.bincount(lab.ravel())
        sizes[0] = 0
        k = int(sizes.argmax())
        ys, xs = np.where(lab == k)
        rows.append({"f": i, "key": {"cx": round(float(xs.mean()), 1),
                                     "cy": round(float(ys.mean()), 1),
                                     "area": int(sizes[k])},
                     "brass_px": int(mask.sum())})
    return rows

def main():
    res = {}
    for job in ("R19", "R20"):
        rows = key_track(job)
        res[job] = rows
        xs = [r["key"]["cx"] if r["key"] else None for r in rows]
        print(f"{job} key cx track: {xs}")
        print(f"{job} key cy track: {[r['key']['cy'] if r['key'] else None for r in rows]}")
        print(f"{job} brass px: {[r['brass_px'] for r in rows]}")
    (OUT / "f1_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote f1_r20.json")

if __name__ == "__main__":
    main()
