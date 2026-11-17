"""R20 probe: per-shot frame-diff map, R20 vs R19 control.
Timelines identical both rounds (TTS cache-pinned), so every
frame pair is content-aligned in BOTH loops."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent
JOBS = {"L01": ("req_020fca22ae34", "req_c15fc20a2a07"),
        "L02": ("req_db6a67ff9ca3", "req_9525d57a99ee")}

def frames(job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    return sorted(d.glob("f*.png"))

def diff_series(ja, jb, shot, step=1):
    fa, fb = frames(ja, shot), frames(jb, shot)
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
    for loop, (ja, jb) in JOBS.items():
        nshots = 15 if loop == "L01" else 27
        print(f"=== {loop}: all {nshots} shots, every frame ===", flush=True)
        for shot in range(nshots):
            r = diff_series(ja, jb, shot)
            res[f"{loop}_shot{shot}"] = r
            print(f"  #{shot}: n={r['n_a']}/{r['n_b']} max_chg={r['max_changed']} "
                  f"med_chg={r['median_changed']} identical={r['frames_identical']}", flush=True)
    (OUT / "diffmap.json").write_text(json.dumps(res, indent=1))
    print("wrote diffmap.json")

if __name__ == "__main__":
    main()
