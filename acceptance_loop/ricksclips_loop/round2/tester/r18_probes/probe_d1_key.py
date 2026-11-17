"""R18 probe: R17-D1 key-hand attachment in Loop 02 shot #15.

Method (delivered pixels, R18 vs R17 control, all 41 frames):
- Key = largest brass (203,160,72) component.
- Hand proximity = distance from the key centroid to the nearest
  INK pixel EXCLUDING the key's own outline ring (brass mask
  dilated 10px). In R17 the key floats against the wood panel,
  far from any limb ink; in R18 the fingers overlap the shaft,
  so the distance collapses. Also records the key centroid
  track (R17: frozen at the meeting point).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

BRASS = np.array([203, 160, 72])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def key_component(arr):
    mask = np.abs(arr - BRASS).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    if n == 0:
        return None, mask
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    return {"cx": float(xs.mean()), "cy": float(ys.mean()),
            "left": int(xs.min()), "right": int(xs.max()),
            "top": int(ys.min()), "bottom": int(ys.max()),
            "area": int(sizes[k])}, mask


def main():
    res = {}
    for job in ("R17", "R18"):
        rows = []
        for f in range(41):
            arr = frame(job, 15, f)
            key, mask = key_component(arr)
            if key is None:
                rows.append({"f": f, "key": None})
                continue
            # Ink excluding the key's own outline ring.
            dil = ndimage.binary_dilation(mask, iterations=10)
            ink = (np.abs(arr - INK).sum(axis=2) < 90) & (~dil)
            dist = ndimage.distance_transform_edt(~ink)
            d = float(dist[int(round(key["cy"])), int(round(key["cx"]))])
            rows.append({"f": f, "key": {k: (round(v, 1)
                                            if isinstance(v, float) else v)
                                         for k, v in key.items()},
                         "dist_to_limb_ink": round(d, 1)})
        cxs = [r["key"]["cx"] for r in rows if r["key"]]
        cys = [r["key"]["cy"] for r in rows if r["key"]]
        ds = [r["dist_to_limb_ink"] for r in rows if r["key"]]
        res[f"D1_shot15_{job}"] = {
            "n_frames_with_key": len(cxs),
            "key_cx_range": [round(min(cxs), 1), round(max(cxs), 1)],
            "key_cy_range": [round(min(cys), 1), round(max(cys), 1)],
            "key_travel_x": round(max(cxs) - min(cxs), 1),
            "key_travel_y": round(max(cys) - min(cys), 1),
            "dist_median": round(float(np.median(ds)), 1),
            "dist_max": round(max(ds), 1),
            "dist_min": round(min(ds), 1),
            "frames_dist_gt_100": int(sum(1 for d in ds if d > 100)),
            "rows": rows,
        }
        print(f"D1 #15 {job}: key cx {min(cxs):.0f}-{max(cxs):.0f} "
              f"cy {min(cys):.0f}-{max(cys):.0f} dist med={np.median(ds):.1f} "
              f"max={max(ds):.1f} frames>100px={sum(1 for d in ds if d > 100)}")
    (OUT / "d1_key.json").write_text(json.dumps(res, indent=1))
    print("wrote d1_key.json")


if __name__ == "__main__":
    main()
