"""R18 probes: night + identity (D5 clouds, D16 windows, D12,
D13 heights, D9 hat/stocky). All on DELIVERED pixels, R18 vs
R17 control. Visuals govern; these are the numbers.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(arr, min_area=1500):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < min_area:
            continue
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                    "top": int(ys.min()), "bottom": int(ys.max()),
                    "left": int(xs.min()), "right": int(xs.max()),
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def figure_extent(arr, disc):
    x0 = max(0, int(disc["cx"] - disc["diam"] * 0.7))
    x1 = min(arr.shape[1], int(disc["cx"] + disc["diam"] * 0.7))
    band = arr[disc["bottom"]:, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    ys, _ = np.where(dark)
    if len(ys) == 0:
        return None
    foot_y = int(ys.max()) + disc["bottom"]
    return {"foot_y": foot_y, "extent": foot_y - disc["top"]}


def box_med(arr, x0, y0, x1, y1):
    b = arr[y0:y1, x0:x1].reshape(-1, 3)
    return tuple(int(v) for v in np.median(b, axis=0))


def warm_frac_box(arr, x0, y0, x1, y1):
    b = arr[y0:y1, x0:x1]
    m = (b[:, :, 0] > 200) & (b[:, :, 1] > 140) & (b[:, :, 0] - b[:, :, 2] > 60)
    return round(float(m.mean()), 4)


def main():
    res = {}
    # ---- D16: hut window samples + ground pools ----
    # Boxes placed from the viewed R18 frames (#14 f64, #11 f48,
    # #12 f40); same boxes both rounds.
    win_boxes = {
        14: [(1020, 280, 1080, 350), (145, 355, 215, 425)],
        11: [(1010, 300, 1065, 365), (1670, 275, 1730, 335)],
        12: [(580, 490, 650, 585), (1450, 450, 1510, 525)],
    }
    shot_f = {14: 64, 11: 48, 12: 40}
    for shot, boxes in win_boxes.items():
        for job in ("R17", "R18"):
            arr = frame(job, shot, shot_f[shot])
            row = {}
            for i, (x0, y0, x1, y1) in enumerate(boxes):
                row[f"win{i}_med"] = box_med(arr, x0, y0, x1, y1)
                row[f"win{i}_warmfrac"] = warm_frac_box(arr, x0, y0, x1, y1)
            res[f"D16_shot{shot}_{job}"] = row
            print(f"D16 shot{shot} {job}: {row}")
    # Ground pools: warm fraction in the ground band in front of
    # the huts (#14: rows 460-540, full width minus characters).
    for job in ("R17", "R18"):
        arr = frame(job, 14, 64)
        row = {"ground_warmfrac": warm_frac_box(arr, 0, 460, 1920, 540),
               "ground_med": box_med(arr, 850, 470, 1200, 530)}
        res[f"D16_pool14_{job}"] = row
        print(f"D16 pool #14 {job}: {row}")
    # ---- D5: cloud aspect ratios in the night sky ----
    # Sky band rows 0-220. Cloud silhouette = pixels warmer than
    # the cool sky (R-B > 4) and dark (mean < 110), excluding the
    # moon disc (bright) and the top FG blur strip. Components
    # with area >= 800; aspect = bbox w / h.
    for shot, f in ((14, 64), (12, 40), (13, 44)):
        for job in ("R17", "R18"):
            arr = frame(job, shot, f)
            sky = arr[0:220, :, :]
            lum = sky.mean(axis=2)
            warm = (sky[:, :, 0].astype(int) - sky[:, :, 2].astype(int)) > 4
            mask = warm & (lum < 110) & (lum > 15)
            lab, n = ndimage.label(mask)
            comps = []
            for i in range(1, n + 1):
                ys, xs = np.where(lab == i)
                if len(xs) < 800:
                    continue
                w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
                comps.append({"bbox": [int(xs.min()), int(ys.min()),
                                       int(xs.max()), int(ys.max())],
                              "w": int(w), "h": int(h),
                              "aspect": round(w / h, 2),
                              "area": int(len(xs))})
            comps.sort(key=lambda c: -c["area"])
            res[f"D5_shot{shot}_{job}"] = {"clouds": comps}
            print(f"D5 shot{shot} {job}: " +
                  ", ".join(f"a={c['aspect']} {c['w']}x{c['h']}"
                            for c in comps[:6]))
    # ---- D13: disc diameters + extents, #17 f27 and #22 f58 ----
    for shot, f in ((17, 27), (22, 58)):
        for job in ("R17", "R18"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            for d in ds:
                d.update(figure_extent(arr, d) or {})
            res[f"D13_shot{shot}_{job}"] = {"discs": ds}
            print(f"D13 shot{shot} f{f} {job}: " +
                  ", ".join(f"cx={d['cx']:.0f} d={d['diam']:.0f} "
                            f"ext={d.get('extent')}" for d in ds))
    # Design heights from the job's character_design.json.
    for job, jid in JOBS.items():
        d = json.loads((BASE / jid / "character_design.json").read_text())
        res[f"D13_design_{job}"] = [
            {"name": c["name"], "template": c["template"],
             "body_variant": c["body_variant"],
             "height_px": c["height_px"],
             "scale_ratio": c.get("scale_ratio"),
             "head_ratio": c["head_ratio"]} for c in d]
        print(f"D13 design {job}: {[(c['name'], c['height_px']) for c in d]}")
    # ---- D9: brim ratio (followup method) + hat colour + torso ----
    for shot, f in ((11, 48), (14, 64)):
        for job in ("R17", "R18"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            sau = ds[-1]
            d = sau["diam"]
            x0 = max(0, int(sau["cx"] - 1.6 * d))
            x1 = min(arr.shape[1], int(sau["cx"] + 1.6 * d))
            y0 = max(0, sau["top"] - 30)
            band = arr[y0:sau["top"], x0:x1]
            bg = np.median(arr[:60, :], axis=(0, 1))
            fg = np.abs(band - bg).sum(axis=2) > 60
            widths = []
            for row in fg:
                xs = np.where(row)[0]
                if len(xs):
                    widths.append(xs.max() - xs.min())
            w = max(widths) if widths else 0
            # Hat colour: median of the brim band's foreground px.
            hat_px = band[fg] if fg.any() else np.zeros((0, 3))
            hat_med = tuple(int(v) for v in np.median(hat_px, axis=0)) \
                if len(hat_px) else None
            row = {"brim_width": int(w), "diam": round(d, 1),
                   "brim_ratio": round(w / d, 2),
                   "hat_band_med": hat_med}
            # Torso taper: near-white top mask below the beard.
            # Sau's suit is #f3f0e8; use the figure x-band, rows
            # from head-bottom+10 to +1.2 diam; width at the top
            # quarter vs the bottom quarter of that band.
            suit = np.array([243, 240, 232])
            y_top = sau["bottom"] + 10
            y_bot = min(arr.shape[0], int(y_top + 1.2 * d))
            tx0 = max(0, int(sau["cx"] - d))
            tx1 = min(arr.shape[1], int(sau["cx"] + d))
            torso = arr[y_top:y_bot, tx0:tx1]
            m = np.abs(torso - suit).sum(axis=2) < 45
            h = m.shape[0]
            def band_w(m2):
                xs = np.where(m2.any(axis=0))[0]
                return int(xs.max() - xs.min()) if len(xs) else 0
            w_top = band_w(m[:h // 4, :])
            w_bot = band_w(m[3 * h // 4:, :])
            row["torso_w_top"] = w_top
            row["torso_w_bottom"] = w_bot
            row["torso_top_over_bottom"] = round(w_top / w_bot, 2) if w_bot else None
            res[f"D9_shot{shot}_{job}"] = row
            print(f"D9 shot{shot} {job}: {row}")
    # ---- D12 forest: ridge correlation #4 vs #1 (as R17) ----
    def ridge_profile(arr):
        lum = arr[100:300, :, :].mean(axis=(0, 2))
        k = np.ones(25) / 25
        sm = np.convolve(lum, k, mode="same")
        peaks = int(((sm[1:-1] > sm[:-2]) & (sm[1:-1] > sm[2:])).sum())
        return sm, peaks
    for job in ("R17", "R18"):
        p4, pk4 = ridge_profile(frame(job, 4, 40))
        p1, pk1 = ridge_profile(frame(job, 1, 40))
        corr = float(np.corrcoef(p4, p1)[0, 1])
        res[f"D12forest_{job}"] = {"ridge_corr_4_vs_1": round(corr, 3),
                                   "peaks_4": pk4, "peaks_1": pk1}
        print(f"D12 forest {job}: corr={corr:.3f} peaks {pk4} vs {pk1}")
    # ---- D12 kitchen: colour inventory #17 f27 ----
    for job in ("R17", "R18"):
        arr = frame(job, 17, 27)
        px = arr.reshape(-1, 3)
        cols, counts = np.unique(px // 16 * 16, axis=0, return_counts=True)
        top = sorted(zip(counts.tolist(), cols.tolist()), reverse=True)[:8]
        res[f"D12kitchen_{job}"] = {"dominant_quant16": [
            {"rgb": c, "frac": round(n / len(px), 3)} for n, c in top]}
        print(f"D12 kitchen {job}: {res[f'D12kitchen_{job}']}")
    (OUT / "night_identity.json").write_text(json.dumps(res, indent=1))
    print("wrote night_identity.json")


if __name__ == "__main__":
    main()
