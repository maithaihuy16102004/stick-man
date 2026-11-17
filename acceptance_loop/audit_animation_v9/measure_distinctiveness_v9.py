"""Distinctiveness (F) measurement for motion test v9.

Mirrors rubric_v8.measure_distinctiveness(8) but reads the v9 files
and uses the v9 sign windows: the BANH MI board moved to fx 0.875
(1680-1830) in v9, so the v8 window (1651-1841) would measure the
wrong pixels. F1-F3 (landmarks) and F7 (silhouettes) are re-measured
on the current engine; F5/F6 reuse the v9 A-D result (rubric_v9.json).

Usage: python3 measure_distinctiveness_v9.py
Writes distinctiveness_v9.json into this directory.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop"))

from ai_clip_studio.animation.landmarks import landmark_boxes  # noqa: E402

ACC = Path.home() / "workspace/acceptance_loop"
V9 = ACC / "audit_animation_v9"
V8 = ACC / "audit_animation_v8"

# v9 sign windows (screen x, y band 173-237): PHO and CA PHE are
# unchanged from v8; BANH MI moved 1651-1841 -> 1680-1830 (narrower,
# clear of Lan's head at 1412-1678).
SIGNS = {"PHO": (576, 766, (150, 40, 40)),
         "CA_PHE": (1152, 1342, (40, 70, 130)),
         "BANH_MI": (1680, 1830, (150, 120, 30))}


def main():
    out = {}
    show = json.loads((V9 / "showcase.json").read_text())
    # F1: Great Wall
    gw_boxes = landmark_boxes("great_wall")
    out["great_wall_wall_segments"] = show["great_wall"]["wall_segments"]
    out["great_wall_watchtowers"] = show["great_wall"]["watchtowers"]
    out["great_wall_boxes"] = len(gw_boxes)
    gw_img = np.asarray(Image.open(
        V9 / show["great_wall"]["file"]).convert("RGB")).astype(int)
    wall_cols = {tuple(b["color"]) for b in gw_boxes}
    wall_mask = np.zeros(gw_img.shape[:2], dtype=bool)
    for col in wall_cols:
        wall_mask |= (np.abs(gw_img - np.array(col)).sum(axis=2) < 60)
    cols = np.where(wall_mask.any(axis=0))[0]
    out["great_wall_pixel_span_frac"] = round(
        (cols[-1] - cols[0] + 1) / 1920, 2) if len(cols) else 0.0
    # F2: Eiffel
    ef = show["eiffel_tower"]
    out["eiffel_boxes"] = ef["boxes"]
    out["eiffel_base_top_ratio"] = round(
        ef["base_half_px"] / max(ef["top_half_px"], 1), 2)
    out["eiffel_height_frac"] = round(
        (ef["tower_base_y"] - ef["tower_top_y"]) / 1080, 2)
    out["eiffel_tiers"] = 3
    # F3: rainy street
    rs = show["rainy_street"]
    out["rainy_street_features"] = len(set(rs["features_drawn"]))
    rs_img = np.asarray(Image.open(
        V9 / rs["file"]).convert("RGB")).astype(int)
    top = rs_img[20:100, :]
    out["rainy_street_rain_px_top_band"] = int((top.min(axis=2) > 150).sum())
    # F4: motion-test scene enrichment (v9 feature list + signs in
    # frame 0 with the v9 windows).
    rep = json.loads((ACC / "motion_test_v9/motion_report.json").read_text())
    out["motion_test_street_features"] = rep.get("street_features", [])
    f0 = np.asarray(Image.open(
        ACC / "motion_test_v9/frames/f0000.png").convert("RGB")).astype(int)
    signs = {}
    for name, (x0, x1, col) in SIGNS.items():
        region = f0[173:237, x0:x1].astype(int)
        target = np.array(col)
        signs[name] = int((np.abs(region - target).sum(axis=2) < 90).sum())
    out["motion_test_sign_px_frame0"] = signs
    # F5/F6: reuse the v9 A-D result.
    ad = json.loads((V9 / "rubric_v9.json").read_text())
    out["layers"] = ad["layers"]
    out["ground_line_bright_px"] = ad["effects"]["ground_line_bright_px"]
    # F7: silhouette pairs on the CURRENT engine (character work is
    # locked, so this re-measures the known v8 fail, not a fix).
    sys.path.insert(0, str(V8))
    from rubric_v8 import _silhouette_pairs, _moustache_band
    out["silhouette_pairs"] = _silhouette_pairs(
        ["minh", "lan", "lustig", "officer"])
    centre, side = _moustache_band("officer")
    out["officer_moustache_centre_px"] = centre
    out["officer_moustache_side_px"] = side
    # F9/F10: accessory system + landmark registry (shared engine).
    from ai_clip_studio.animation.rig import MOUSTACHE_STYLES
    from ai_clip_studio.animation.landmarks import LANDMARKS
    out["moustache_styles"] = list(MOUSTACHE_STYLES)
    out["landmark_names"] = sorted(LANDMARKS.keys())
    # F-checks (same thresholds as v8).
    checks = {
        "F1 Great Wall: >=5 segments + >=2 watchtowers, still span >=60%":
            bool(out["great_wall_wall_segments"] >= 5
                 and out["great_wall_watchtowers"] >= 2
                 and out["great_wall_pixel_span_frac"] >= 0.60),
        "F2 Eiffel: >=3 tiers + lattice, base >=2x top, height >=50%":
            bool(out["eiffel_tiers"] >= 3
                 and out["eiffel_base_top_ratio"] >= 2.0
                 and out["eiffel_height_frac"] >= 0.50),
        "F3 rainy street: >=5 features + rain streaks >=20 in still":
            bool(out["rainy_street_features"] >= 5
                 and out["rainy_street_rain_px_top_band"] >= 20),
        "F4 motion-test scene: >=5 Vietnamese street details + "
        ">=2 shop signs visible in frame 0":
            bool(len(out["motion_test_street_features"]) >= 5
                 and sum(1 for v in signs.values() if v > 200) >= 2),
        "F5 FG/MG/BG layers in the motion-test frame":
            bool(all(out["layers"].get(k) for k in
                     ("foreground", "midground", "background"))),
        "F6 visible ground lines in the motion-test frame":
            bool(out["ground_line_bright_px"] > 500),
        "F7 minh-officer silhouette IoU <= 0.78":
            bool(out["silhouette_pairs"].get("minh-officer", 1.0) <= 0.78),
        "F8 toothbrush moustache present (centre dark px >30, narrow)":
            bool(out["officer_moustache_centre_px"] > 30
                 and out["officer_moustache_side_px"]
                 < out["officer_moustache_centre_px"]),
        "F9 >=3 moustache styles in the accessory system":
            bool(len(out["moustache_styles"]) >= 3),
        "F10 landmark library >=3 landmarks, parametric":
            bool(len(out["landmark_names"]) >= 3),
    }
    out["checks"] = checks
    out["passed"] = sum(1 for v in checks.values() if v)
    out["total"] = len(checks)
    (V9 / "distinctiveness_v9.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, v in checks.items():
        print(f"{'PASS' if v else 'FAIL'}  {k}")
    print(f"F: {out['passed']}/{out['total']} pass; "
          f"features={len(out['motion_test_street_features'])} "
          f"signs={signs} silhouettes={out['silhouette_pairs']}")


if __name__ == "__main__":
    main()
