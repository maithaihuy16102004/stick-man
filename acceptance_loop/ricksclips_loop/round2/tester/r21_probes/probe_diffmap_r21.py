"""R21 diffmap: R20 vs R21 delivered flat_frames, every frame, both loops."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

JOBS = Path("/home/hatch/workspace/agent/jobs")
PAIRS = [("req_c15fc20a2a07", "req_92bfac980854"),
         ("req_9525d57a99ee", "req_7fb12d9d28be")]
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r21_probes/diffmap_r21.json")


def shot_bounds(job):
    t = json.load(open(JOBS / job / "timeline.json"))
    bounds, clock = [], 0
    for s in t["shots"]:
        n = int(round(float(s["duration"]) * 24))
        bounds.append((clock, clock + n, s.get("directive_shot_id"),
                       s.get("shot_type")))
        clock += n
    return bounds, clock


def main():
    result = {}
    for old, new in PAIRS:
        bounds, total = shot_bounds(new)
        diffs = []
        for i in range(total):
            a = np.asarray(Image.open(JOBS / old / "flat_frames" / f"f{i:04d}.png"))
            b = np.asarray(Image.open(JOBS / new / "flat_frames" / f"f{i:04d}.png"))
            d = int((np.any(a != b, axis=2)).sum())
            diffs.append(d)
        per_shot = []
        for si, (s0, s1, did, st) in enumerate(bounds):
            seg = diffs[s0:s1]
            changed = [s0 + k for k, d in enumerate(seg) if d > 0]
            per_shot.append({"shot": si, "directive": did, "type": st,
                             "frames": s1 - s0,
                             "changed_frames": len(changed),
                             "changed_idx": [c - s0 for c in changed],
                             "median_diff": int(np.median(seg)) if seg else 0,
                             "max_diff": int(max(seg)) if seg else 0})
        result[new] = {"total": total, "changed_total": sum(d > 0 for d in diffs),
                       "shots": per_shot}
        print(new, "total", total, "changed", sum(d > 0 for d in diffs))
        for ps in per_shot:
            if ps["changed_frames"]:
                print("  shot", ps["shot"], ps["directive"], ps["type"],
                      "changed", ps["changed_frames"], "median", ps["median_diff"],
                      "max", ps["max_diff"], "idx", ps["changed_idx"][:12],
                      "..." if len(ps["changed_idx"]) > 12 else "")
    json.dump(result, open(OUT, "w"), indent=1)


if __name__ == "__main__":
    main()
