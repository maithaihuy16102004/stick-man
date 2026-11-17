"""R19 probe: per-shot frame-diff map, R19 vs R18 control.

Loop 02 has an identical timeline both rounds, so every frame
pair is content-aligned: the diff map shows exactly where R19
changed the drawing (staging, arms, nod, lean) and which shots
are untouched (holds). Loop 01 re-flowed; only matched
directive+duration shots are diffed (#0, #3, #4, and R19 #6 vs
R18 #7, both 2.8s tracking).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent
L02 = {"R18": "req_c9c37b84b269", "R19": "req_db6a67ff9ca3"}
L01 = {"R18": "req_013ab41d5b88", "R19": "req_020fca22ae34"}


def frames(job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    return sorted(d.glob("f*.png"))


def diff_series(job_a, shot_a, job_b, shot_b, step=1):
    fa, fb = frames(job_a, shot_a), frames(job_b, shot_b)
    n = min(len(fa), len(fb))
    out = []
    for i in range(0, n, step):
        a = np.asarray(Image.open(fa[i]).convert("RGB")).astype(int)
        b = np.asarray(Image.open(fb[i]).convert("RGB")).astype(int)
        dd = np.abs(a - b).sum(axis=2)
        out.append({"f": i, "changed_px": int((dd > 30).sum()),
                    "mean_abs": round(float(dd.mean()), 3)})
    return {"n_a": len(fa), "n_b": len(fb), "series": out,
            "max_changed": max(r["changed_px"] for r in out),
            "median_changed": int(np.median([r["changed_px"] for r in out])),
            "frames_identical": sum(1 for r in out if r["changed_px"] == 0)}


def main():
    res = {}
    print("=== Loop 02: all 27 shots, every frame ===")
    for shot in range(27):
        r = diff_series(L02["R18"], shot, L02["R19"], shot)
        res[f"L02_shot{shot}"] = r
        print(f"  #{shot}: n={r['n_a']}/{r['n_b']} max_chg={r['max_changed']} "
              f"med_chg={r['median_changed']} identical={r['frames_identical']}")
    print("=== Loop 01 matched shots ===")
    for sa, sb, label in ((0, 0, "L01_shot0"), (3, 3, "L01_shot3_strike"),
                          (4, 4, "L01_shot4_insert"), (7, 6, "L01_track_R18s7_R19s6")):
        r = diff_series(L01["R18"], sa, L01["R19"], sb)
        res[label] = r
        print(f"  {label}: n={r['n_a']}/{r['n_b']} max_chg={r['max_changed']} "
              f"med_chg={r['median_changed']} identical={r['frames_identical']}")
    (OUT / "diffmap.json").write_text(json.dumps(res, indent=1))
    print("wrote diffmap.json")


if __name__ == "__main__":
    main()
