"""R20 probe: R19-D2 key/bag occlusion (Loop 02 #11), R20 vs
R19 control, delivered pixels.

Brass (203,160,72) near An: total brass px within An's figure
window (disc x +/- 1.5 diam, below head bottom to +2.2 diam),
largest brass component (the key), and the key-centre vs worn
bag rect test: bag rect from bag-colour (150,130,90) components
near An's hip; the key centre must never fall inside the drawn
bag rect (expanded by 6px). Sampled every 6th frame + the R19
extremes f48/f54/f60.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BRASS = np.array([203, 160, 72])
BAG = np.array([150, 130, 90])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee"}
OUT = Path(__file__).resolve().parent

def components(mask, min_area):
    lab, n = ndimage.label(mask)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    boxes = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if sizes[i] < min_area:
            continue
        sl = boxes[i - 1]
        ys, xs = sl
        sub = lab[sl] == i
        yy, xx = np.where(sub)
        out.append({"cx": float(xx.mean() + xs.start),
                    "cy": float(yy.mean() + ys.start),
                    "left": int(xs.start), "right": int(xs.stop - 1),
                    "top": int(ys.start), "bottom": int(ys.stop - 1),
                    "area": int(sizes[i])})
    return out

def discs(arr, min_area=1500):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    out = []
    for d in components(mask, min_area):
        w = d["right"] - d["left"]; h = d["bottom"] - d["top"]
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        d["diam"] = float((w + h) / 2)
        out.append(d)
    return sorted(out, key=lambda d: d["cx"])

def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)

def measure(job, f):
    arr = frame(job, 11, f)
    ds = discs(arr)
    if not ds:
        return {"f": f, "discs": 0}
    an = ds[0]  # An leftmost in #11
    x0 = max(0, int(an["cx"] - 1.5 * an["diam"]))
    x1 = min(1920, int(an["cx"] + 1.5 * an["diam"]))
    y0 = int(an["bottom"]); y1 = min(1080, int(an["bottom"] + 2.2 * an["diam"]))
    win = arr[y0:y1, x0:x1]
    brass_mask = np.abs(win - BRASS).sum(axis=2) < 40
    brass_px = int(brass_mask.sum())
    # Key = largest brass component in the window.
    br = components(brass_mask, 20)
    key = None
    if br:
        k = max(br, key=lambda c: c["area"])
        key = {"cx": round(k["cx"] + x0, 1), "cy": round(k["cy"] + y0, 1),
               "area": k["area"],
               "bbox": [k["left"] + x0, k["top"] + y0, k["right"] + x0, k["bottom"] + y0]}
    # Bag rect: bag-colour components near An's hip.
    bag_mask = np.abs(arr - BAG).sum(axis=2) < 60
    bags = [b for b in components(bag_mask, 200)
            if abs(b["cx"] - an["cx"]) < 1.5 * an["diam"]
            and an["bottom"] - 40 < b["cy"] < an["bottom"] + 2.2 * an["diam"]]
    bag_rect = None
    if bags:
        b = max(bags, key=lambda c: c["area"])
        bag_rect = [b["left"], b["top"], b["right"], b["bottom"]]
    inside = None
    if key and bag_rect:
        l, t, r, btm = bag_rect
        inside = (l - 6 <= key["cx"] <= r + 6 and t - 6 <= key["cy"] <= btm + 6)
    return {"f": f, "an_cx": round(an["cx"], 1), "an_diam": round(an["diam"], 1),
            "brass_px_window": brass_px, "key": key, "bag_rect": bag_rect,
            "key_centre_inside_bag_rect": inside}

def main():
    res = {}
    frames = sorted(set(list(range(0, 96, 6)) + [48, 54, 60]))
    for job in ("R19", "R20"):
        rows = [measure(job, f) for f in frames]
        res[job] = rows
        vals = [(r["f"], r["brass_px_window"]) for r in rows]
        ins = [r["f"] for r in rows if r.get("key_centre_inside_bag_rect")]
        print(f"{job} brass px: {vals}")
        print(f"{job} key centre inside bag rect at frames: {ins}")
        for r in rows:
            if r["f"] in (48, 54, 60):
                print(f"  {job} f{r['f']}: brass={r['brass_px_window']} key={r['key']} bag={r['bag_rect']} inside={r['key_centre_inside_bag_rect']}")
    (OUT / "d2_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote d2_r20.json")

if __name__ == "__main__":
    main()
