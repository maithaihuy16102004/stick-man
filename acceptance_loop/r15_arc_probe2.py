"""Round 15 (R15-5) measurement v2: head-tracked arc series.

v1's fixed crop caught non-arc blobs (head outline, brows) on
some frames. v2 locates Linh's head per frame (largest pale
component, left half), then measures the arcs in head-relative
coordinates: lean (shape, translation-invariant by
construction), relative arc centroid (gaze translation only),
and the head centre itself (head motion).
"""
import numpy as np
from PIL import Image
from scipy import ndimage

JOB = "/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/flat_frames"


def head_centre(img):
    arr = np.asarray(img.convert("RGB")).astype(int)
    # Pale face fill; Linh is left of x=700, above y=700.
    region = arr[100:700, 100:700]
    pale = ((region[:, :, 0] > 215) & (region[:, :, 1] > 200)
            & (region[:, :, 2] > 180)
            & ((region[:, :, 0] - region[:, :, 2]) < 45))
    lab, n = ndimage.label(pale)
    best, best_n = None, 0
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) > best_n:
            best_n, best = len(xs), (xs, ys)
    if best is None or best_n < 5000:
        return None
    xs, ys = best
    return (xs.mean() + 100, ys.mean() + 100, best_n)


def arc_stats(img, hx, hy):
    arr = np.asarray(img.convert("RGB")).astype(int)
    # Linh faces right (3/4): both eyes sit right of the head
    # centre. The crop covers the turned face, not a symmetric
    # window (v2's symmetric crop missed the far eye).
    x0, x1 = int(hx - 40), int(hx + 175)
    y0, y1 = int(hy - 55), int(hy + 25)
    crop = arr[y0:y1, x0:x1]
    ink = (crop.sum(axis=2) < 180)
    lab, n = ndimage.label(ink)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) < 12:
            continue
        comps.append((len(xs), xs, ys))
    comps.sort(key=lambda t: t[0], reverse=True)
    if len(comps) < 2:
        return None
    out = []
    for _, xs, ys in comps[:2]:
        top = ys <= np.percentile(ys, 33)
        lean = xs[top].mean() - xs[~top].mean()
        out.append((xs.mean() + x0 - hx, ys.mean() + y0 - hy,
                    lean, len(xs)))
    out.sort(key=lambda t: t[0])
    return out


def main():
    rows = []
    for fi in range(1226, 1313):
        img = Image.open(f"{JOB}/f{fi:04d}.png")
        hc = head_centre(img)
        if hc is None:
            print(fi, "NO_HEAD")
            continue
        hx, hy, hn = hc
        st = arc_stats(img, hx, hy)
        if st is None:
            print(fi, "NO_ARCS", f"head=({hx:.1f},{hy:.1f})")
            continue
        rows.append((fi, hx, hy, st))
    print(f"frames: {len(rows)}")
    hx = np.array([r[1] for r in rows])
    hy = np.array([r[2] for r in rows])
    print(f"head x: range={hx.min():.2f}..{hx.max():.2f} "
          f"median|d|={np.median(np.abs(np.diff(hx))):.3f}")
    print(f"head y: range={hy.min():.2f}..{hy.max():.2f} "
          f"median|d|={np.median(np.abs(np.diff(hy))):.3f}")
    lean = np.array([r[3][0][2] for r in rows])
    rcx = np.array([r[3][0][0] for r in rows])
    dlean = np.abs(np.diff(lean))
    drcx = np.abs(np.diff(rcx))
    dhx = np.abs(np.diff(hx))
    print(f"lean: median|d|={np.median(dlean):.3f} "
          f"mean|d|={dlean.mean():.3f} max|d|={dlean.max():.3f} "
          f"range={lean.min():.2f}..{lean.max():.2f}")
    print(f"rel_cx: median|d|={np.median(drcx):.3f} "
          f"range={rcx.min():.2f}..{rcx.max():.2f}")
    runs, run = [], 1
    for d in dlean:
        if d < 0.25:
            run += 1
        else:
            runs.append(run)
            run = 1
    runs.append(run)
    print(f"lean hold runs (|d|<0.25): {runs}")
    print(f"corr(dLean, dHeadX)={np.corrcoef(dlean, dhx)[0,1]:.3f} "
          f"corr(lean, headX)={np.corrcoef(lean, hx)[0,1]:.3f}")
    print("lean series (6-frame blocks):")
    for i in range(0, len(lean), 6):
        print(" ", " ".join(f"{v:5.2f}" for v in lean[i:i + 6]))
    print("rel_cx series (6-frame blocks):")
    for i in range(0, len(rcx), 6):
        print(" ", " ".join(f"{v:6.2f}" for v in rcx[i:i + 6]))


if __name__ == "__main__":
    main()
