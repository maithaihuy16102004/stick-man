"""Head-ratio comparison 0.30 / 0.34 / 0.36 -- VALIDATION ONLY.

Mai approved the v8 character design as-is (2026-11-11 23:05) and the
head-ratio lock in the code is 0.33-0.35 (HEAD_RATIO = 0.34, measured
0.3388 from the RicksClips reference image). This script does NOT
change the lock and does NOT edit character_art.py / rig.py: it
patches ``rig.HEAD_RATIO`` IN MEMORY before constructing instances,
renders the same character (Minh) at the three ratios in the same
poses/views, and measures from the rendered pixels:

  * head diameter / total drawn height (front standing view)
  * face readability at full size and at 25% (small-size: eye height
    in px, ink pixels inside the head circle)
  * silhouette IoU vs the 0.34 mask (how much the silhouette moves)
  * identity distinctness: Minh-vs-Lan silhouette IoU per ratio
  * pose stability: joint positions at the same walk time across
    ratios (only the head may move)

Recommendation rule (decided BEFORE measuring): keep 0.34 unless
another ratio clearly wins on the combined evidence -- closest to
the measured reference 0.3388, best small-size readability, and no
silhouette/identity collapse. The recommendation is reported with
the numbers; the lock is changed only if Mai approves a new value.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop"
                       "/audit_animation_v7"))

import ai_clip_studio.animation.rig as rig  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character_instance, draw_character_v4)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    walk_to, kneel_pick, wave, standing)
from rubric_v7 import _render_character, _dark_mask, _suit_mask  # noqa: E402

OUT = Path.home() / "workspace/acceptance_loop/head_ratio_comparison"
RATIOS = (0.30, 0.34, 0.36)
REFERENCE_MEASURED = 0.3388  # from the RicksClips reference image
H = 560


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def _mask(img, ch):
    return _dark_mask(img) | _suit_mask(img, ch.suit)


def _head_diam(mask, head_y, head_x, head_r, H):
    """Head diameter, rubric_v7 method (copied faithfully -- the
    reference head ratio 0.3388 was measured this way): dark runs at
    the head-centre row whose centres sit within 1.3r of the head
    centre; diameter = right run centre - left run centre + one
    outline width. The eyes sit ON the centre row, so a naive span
    between the outermost ink pixels reads the eyes, not the head."""
    row = mask[int(head_y)]
    xs = np.where(row)[0]
    if len(xs) == 0:
        return 0.0
    runs, start = [], None
    for x in xs:
        x = int(x)
        if start is None:
            start = prev = x
        elif x == prev + 1:
            prev = x
        else:
            runs.append((start, prev))
            start = prev = x
    runs.append((start, prev))
    head_runs = [rn for rn in runs
                 if abs((rn[0] + rn[1]) / 2 - head_x) < 1.3 * head_r]
    if not head_runs:
        return 0.0
    left_c = (head_runs[0][0] + head_runs[0][1]) / 2
    right_c = (head_runs[-1][0] + head_runs[-1][1]) / 2
    return float(right_c - left_c + 0.028 * H)


def _total_h(mask, head_x, head_y, head_r, J, H):
    """Total drawn height, rubric_v7 method: head-top row (outline
    top, hat excluded) to foot-ellipse bottom (ground sketch strokes
    excluded)."""
    top_band = mask[max(0, int(head_y - head_r - 3)):int(head_y) + 1,
                    int(head_x - head_r):int(head_x + head_r) + 1]
    top_candidates = np.where(top_band.any(axis=1))[0]
    if len(top_candidates) == 0:
        return None
    head_top = max(0, int(head_y - head_r - 3)) + int(top_candidates[0])
    feet_y = max(J["foot_l"][1], J["foot_r"][1])
    feet_cx = (J["foot_l"][0] + J["foot_r"][0]) / 2
    foot_region = mask[int(feet_y - 30):int(feet_y + 0.04 * H + 3),
                       int(feet_cx - 0.15 * H):int(feet_cx + 0.15 * H) + 1]
    foot_rows = np.where(foot_region.any(axis=1))[0]
    if len(foot_rows) == 0:
        return None
    foot_bottom = int(feet_y - 30) + int(foot_rows[-1])
    return int(foot_bottom - head_top)


def _bbox(mask):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def _iou(m1, m2):
    inter = np.logical_and(m1, m2).sum()
    union = np.logical_or(m1, m2).sum()
    return float(inter / union) if union else 0.0


def _pose_image(name, ratio, kind):
    """Render Minh at `ratio` in a pose, on a 1000x1200 canvas.
    Returns (img, char, joints)."""
    rig.HEAD_RATIO = ratio
    ch = make_character_instance(name, height=H)
    img = Image.new("RGB", (1000, 1200), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    gy = 900
    if kind == "walk":
        fn = walk_to(ch, 400, 600, 1.1, gy)
        standing(ch, 400, gy, facing=1)
        fn(0.0)
        fn(0.55)
        view = "profile"
        expr = "neutral"
    elif kind == "kneel":
        fn = kneel_pick(ch, (560, gy - 6), 1.4, gy)
        standing(ch, 500, gy, facing=1)
        fn(0.0)
        fn(0.7)
        view = "profile"
        expr = "thinking"
    elif kind == "wave":
        standing(ch, 500, gy, facing=1)
        fn = wave(ch, 1.1)
        fn(0.0)
        fn(0.55)
        view = "profile"
        expr = "happy"
    else:
        raise ValueError(kind)
    J = draw_character_v4(d, ch, expression=expr, view=view)
    return img, ch, J


def _measure_front(name, ratio):
    """Front standing view: head %, readability, silhouette mask."""
    rig.HEAD_RATIO = ratio
    img, ch, J = _render_character(name, height=H, view="front")
    mask = _mask(img, ch)
    hx, hy = J["head"]
    head_d = _head_diam(mask, hy, hx, ch.head_r, H)
    total_h = _total_h(mask, hx, hy, ch.head_r, J, H)
    # face readability: ink pixels inside the head circle, full size
    # and at 25% scale (small-size test).
    yy, xx = np.mgrid[0:1200, 0:1000]
    in_head = (xx - hx) ** 2 + (yy - hy) ** 2 <= (ch.head_r * 0.95) ** 2
    face_ink = int(np.logical_and(mask, in_head).sum())
    small = np.asarray(img.resize((250, 300), Image.LANCZOS))
    small_mask = small.sum(axis=2) < 400
    # eye height at 25%: the eyes sit ON the head-centre line at
    # hx +/- 0.315r (STYLE_LOCK). Measure the dark run at the NEAR
    # eye's column in the small image -- >= 2 px means the eye is
    # still readable at small size. (The first version measured the
    # head-centre column, which falls BETWEEN the eyes: 0 px.)
    r = ch.head_r
    ex = hx + 0.315 * r
    sx = int(ex * 0.25)
    sy = int(hy * 0.25)
    col = small_mask[max(0, sy - 6):sy + 7, sx]
    best = cur = 0
    for v in col:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    eye_h_25 = int(best)
    # eye band at 25%: rows around the head centre, dark pixels
    eye_band = small_mask[max(0, sy - 4):sy + 5, :]
    eye_px = int(eye_band.sum())
    return {
        "head_diam_px": round(head_d, 1),
        "total_h_px": total_h,
        "head_ratio_measured": round(head_d / total_h, 4)
        if total_h else 0,
        "head_r_px": round(ch.head_r, 1),
        "face_ink_px": face_ink,
        "eye_px_25pct": eye_px,
        "eye_h_25pct_px": eye_h_25,
        "mask": mask,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    masks = {}
    for ratio in RATIOS:
        m = _measure_front("minh", ratio)
        lan = _measure_front("lan", ratio)
        m["lan_iou"] = round(_iou(m["mask"], lan["mask"]), 3)
        masks[f"{ratio:.2f}"] = m["mask"]
        # pose stability: walk joints at the same time, vs 0.34
        _, _, J = _pose_image("minh", ratio, "walk")
        m["walk_joints"] = {k: [round(v[0], 1), round(v[1], 1)]
                            for k, v in J.items() if k != "facing"}
        m.pop("mask")
        lan.pop("mask")
        results[f"{ratio:.2f}"] = {"minh": m,
                                   "lan_head_ratio": lan["head_ratio_measured"]}
        print(f"ratio {ratio}: head {m['head_ratio_measured']} "
              f"(ref 0.3388), eye_h@25% {m['eye_h_25pct_px']}px, "
              f"eye_px@25% {m['eye_px_25pct']}, "
              f"minh-lan IoU {m['lan_iou']}")
    # second pass: IoU vs 0.34 (needs the 0.34 mask, built last in
    # iteration order only if 0.34 came first -- it does not).
    for ratio in RATIOS:
        key = f"{ratio:.2f}"
        results[key]["minh"]["iou_vs_034"] = round(
            _iou(masks[key], masks["0.34"]), 3)
        print(f"ratio {ratio}: IoU vs 0.34 "
              f"{results[key]['minh']['iou_vs_034']}")
    # pose stability deltas vs 0.34
    base_j = results["0.34"]["minh"]["walk_joints"]
    for ratio in ("0.30", "0.36"):
        deltas = {}
        for k, v in results[ratio]["minh"]["walk_joints"].items():
            b = base_j[k]
            deltas[k] = round(((v[0] - b[0]) ** 2 + (v[1] - b[1]) ** 2) ** 0.5, 1)
        results[ratio]["minh"]["walk_joint_delta_vs_034_px"] = deltas
        print(f"ratio {ratio} walk joint deltas vs 0.34: max "
              f"{max(deltas.values())}px (head: {deltas.get('head')}px)")

    # ---- recommendation (rule decided before measuring) --------------
    def score(r):
        m = results[f"{r:.2f}"]["minh"]
        closeness = 1.0 - abs(m["head_ratio_measured"] - REFERENCE_MEASURED) / 0.05
        readability = min(1.0, m["eye_h_25pct_px"] / 4.0)
        stability = m["iou_vs_034"]
        identity = 1.0 - m["lan_iou"]  # lower minh-lan IoU = more distinct
        return round(0.4 * closeness + 0.25 * readability
                     + 0.2 * stability + 0.15 * identity, 3)
    scores = {r: score(r) for r in RATIOS}
    best = max(scores, key=scores.get)
    rec = ("KEEP 0.34 (lock unchanged)" if best == 0.34
           else f"CONSIDER {best} -- evidence must be reviewed by Mai "
                "before any lock change")
    results["recommendation"] = {
        "scores": scores, "best": best, "text": rec,
        "rule": "keep 0.34 unless another ratio clearly wins on "
                "closeness-to-reference + readability + stability + "
                "identity; lock change needs Mai's approval",
    }
    print("scores:", scores, "->", rec)
    (OUT / "head_ratio_measurements.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8")

    # ---- sheets --------------------------------------------------------
    # per-ratio sheet: 4 views (top) + 3 poses (bottom)
    for ratio in RATIOS:
        sheet = Image.new("RGB", (1920, 1080), (245, 244, 240))
        d = ImageDraw.Draw(sheet)
        d.rectangle([0, 0, 1920, 84], fill=(23, 32, 51))
        d.text((28, 22), f"HEAD RATIO {ratio}  •  MINH  •  validation only "
               f"-- lock stays 0.34 unless Mai approves a change",
               fill=(255, 255, 255), font=font(34, bold=True))
        d.text((28, 100), "VIEWS (front / 3-4 / profile / back)",
               fill=(23, 32, 51), font=font(26, bold=True))
        x = 28
        for view in ("front", "three_quarter", "profile", "back"):
            rig.HEAD_RATIO = ratio
            img, _, _ = _render_character("minh", height=560, view=view)
            crop = img.crop((200, 250, 800, 1000)).resize((420, 525))
            sheet.paste(crop, (x, 140))
            d.text((x + 8, 140 + 525 + 6), view, fill=(23, 32, 51),
                   font=font(24, bold=True))
            x += 452
        d.text((28, 730), "POSES (walk mid-stride / kneel pick-up / wave)",
               fill=(23, 32, 51), font=font(26, bold=True))
        x = 28
        for kind, label in (("walk", "walk"), ("kneel", "kneel_pick"),
                            ("wave", "wave")):
            img, _, _ = _pose_image("minh", ratio, kind)
            crop = img.crop((200, 250, 800, 1000)).resize((420, 525))
            # poses are drawn lower on the canvas; keep the same crop
            sheet.paste(crop, (x, 770))
            d.text((x + 8, 770 + 525 - 30), label, fill=(23, 32, 51),
                   font=font(24, bold=True))
            x += 452
        # measured head % annotation
        m = results[f"{ratio:.2f}"]["minh"]
        d.text((1200, 730),
               f"measured head {m['head_ratio_measured']}  •  "
               f"eye@25% {m['eye_px_25pct']}px  •  "
               f"IoU vs 0.34 {m['iou_vs_034']}",
               fill=(23, 32, 51), font=font(24, bold=True))
        sheet.save(OUT / f"head_ratio_{ratio:.2f}.png")
        print("sheet:", OUT / f"head_ratio_{ratio:.2f}.png")

    # comparison sheet: 3 ratios side by side, same two poses
    comp = Image.new("RGB", (1920, 1080), (245, 244, 240))
    d = ImageDraw.Draw(comp)
    d.rectangle([0, 0, 1920, 84], fill=(23, 32, 51))
    d.text((28, 22), "HEAD RATIO COMPARISON  •  0.30 vs 0.34 (locked) "
           "vs 0.36  •  same character, same poses",
           fill=(255, 255, 255), font=font(34, bold=True))
    x = 28
    for ratio in RATIOS:
        m = results[f"{ratio:.2f}"]["minh"]
        d.text((x + 8, 100), f"{ratio}  —  measured {m['head_ratio_measured']}",
               fill=(23, 32, 51), font=font(28, bold=True))
        rig.HEAD_RATIO = ratio
        img, _, _ = _render_character("minh", height=560, view="front")
        comp.paste(img.crop((250, 250, 750, 1000)).resize((280, 420)),
                   (x, 140))
        d.text((x + 8, 570), "front standing", fill=(23, 32, 51),
               font=font(22))
        img2, _, _ = _pose_image("minh", ratio, "walk")
        comp.paste(img2.crop((200, 250, 800, 1000)).resize((280, 420)),
                   (x + 300, 140))
        d.text((x + 308, 570), "walk mid-stride", fill=(23, 32, 51),
               font=font(22))
        x += 620
    d.text((28, 1020),
           f"RECOMMENDATION: {results['recommendation']['text']}  •  "
           f"scores {results['recommendation']['scores']}",
           fill=(23, 32, 51), font=font(24, bold=True))
    comp.save(OUT / "head_ratio_comparison.png")
    print("comparison:", OUT / "head_ratio_comparison.png")
    print("DONE")


if __name__ == "__main__":
    main()
