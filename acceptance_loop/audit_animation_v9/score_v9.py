"""Combined rubric score for motion test v9 (A-F, same thresholds and
weighting as rubric_v8.build_scores_v8).

  A-D: rubric_v7.build_scores(9)  (saved audit_animation_v9/rubric_v9.json)
  E:   rubric_v8.measure_smoothness(9) + the E1-E10 thresholds
  F:   measure_distinctiveness_v9.py + the F1-F10 thresholds

Overall = mean of the six category scores; target >= 90% overall and
>= 85% per category (same as v8).

Usage: python3 score_v9.py
Writes rubric_v9_full.json into this directory.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop/audit_animation_v7"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop/audit_animation_v8"))
sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

import rubric_v8  # noqa: E402
from measure_distinctiveness_v9 import main as _dist_main  # noqa: E402

ACC = Path.home() / "workspace/acceptance_loop"
V9 = ACC / "audit_animation_v9"


def main():
    ad = json.loads((V9 / "rubric_v9.json").read_text())
    cats = {c: ad["categories"][c] for c in ("A", "B", "C", "D")}
    sm = rubric_v8.measure_smoothness(9)
    # F data (also writes distinctiveness_v9.json).
    _dist_main()
    dist = json.loads((V9 / "distinctiveness_v9.json").read_text())

    checks = {"E": [], "F": []}

    def add(cat, cid, passed, detail):
        checks[cat].append((cid, bool(passed) if passed is not None else None,
                            detail))

    add("E", "E1 run anticipation foot lift <= 10px (both feet on ground)",
        sm["run_anticipation_max_foot_lift_px"] <= 10,
        f"max lift {sm['run_anticipation_max_foot_lift_px']}px (v7: 44)")
    add("E", "E2 run anticipation max knee jerk <= 20 px/frame^2",
        sm["run_anticipation_max_knee_jerk"] <= 20,
        f"max knee jerk {sm['run_anticipation_max_knee_jerk']} (v7: ~30)")
    add("E", "E3 walk_hold hand handoff max velocity <= 30 px/frame",
        sm["walk_hold_hand_r_max_v"] <= 30,
        f"hand_r max v {sm['walk_hold_hand_r_max_v']} (v7: 65.9)")
    add("E", "E4 walk_hold max elbow jerk <= 25 px/frame^2",
        sm["walk_hold_max_elbow_jerk"] <= 25,
        f"max elbow jerk {sm['walk_hold_max_elbow_jerk']} (v7: 58.9)")
    add("E", "E5 blend-end elbow velocity <= 30 px/frame (kneel->walk_hold)",
        sm["blend_end_max_elbow_v"] <= 30,
        f"L={sm['blend_end_elbow_l_v']} R={sm['blend_end_elbow_r_v']} (v7: 60.0)")
    add("E", "E6 handover foot swap max velocity <= 25 px/frame",
        sm["handover_max_foot_v"] <= 25,
        f"max foot v {sm['handover_max_foot_v']} (v7: 59.3)")
    add("E", "E7 run settle max foot velocity <= 30 px/frame",
        sm["run_settle_max_foot_v"] <= 30,
        f"max foot v {sm['run_settle_max_foot_v']} (v7: 42.5)")
    add("E", "E8 wave rise arc deviation >= 10px (not a straight line)",
        sm["wave_rise_arc_dev_px"] >= 10,
        f"arc dev {sm['wave_rise_arc_dev_px']}px, reversals "
        f"{sm['wave_rise_reversals']} (v7: 0.1)")
    add("E", "E9 head whip in the run settle: head max velocity "
             "<= travel head velocity (no snap-back faster than the run)",
        sm["run_settle_head_max_v"] <= sm["run_travel_head_max_v"],
        f"settle head {sm['run_settle_head_max_v']} vs travel head "
        f"{sm['run_travel_head_max_v']} (v7: 25.1 vs ~22)")
    add("E", "E10 ease-in/out: every segment start/end ratio <= 0.60",
        sm["ease_max_ratio"] <= 0.60,
        f"worst {sm['ease_max_ratio']} ({sm['ease_worst_segment']}) "
        f"(v7 worst: 0.81 handover; v8 worst: 0.84 wave)")

    add("F", "F1 Great Wall: >=5 segments + >=2 watchtowers, still span >=60%",
        dist["great_wall_wall_segments"] >= 5
        and dist["great_wall_watchtowers"] >= 2
        and dist["great_wall_pixel_span_frac"] >= 0.60,
        f"{dist['great_wall_wall_segments']} segments, "
        f"{dist['great_wall_watchtowers']} towers, span "
        f"{dist['great_wall_pixel_span_frac']:.0%} of frame")
    add("F", "F2 Eiffel: >=3 tiers + lattice, base >=2x top, height >=50%",
        dist["eiffel_tiers"] >= 3 and dist["eiffel_boxes"] >= 10
        and dist["eiffel_base_top_ratio"] >= 2.0
        and dist["eiffel_height_frac"] >= 0.50,
        f"{dist['eiffel_tiers']} tiers, {dist['eiffel_boxes']} boxes, "
        f"base/top {dist['eiffel_base_top_ratio']:.1f}x, height "
        f"{dist['eiffel_height_frac']:.0%}")
    add("F", "F3 rainy street: >=5 features + rain streaks >=20 in still",
        dist["rainy_street_features"] >= 5
        and dist["rainy_street_rain_px_top_band"] >= 20,
        f"{dist['rainy_street_features']} features, rain px "
        f"{dist['rainy_street_rain_px_top_band']}")
    n_feat = len(dist["motion_test_street_features"])
    sign_px = dist["motion_test_sign_px_frame0"]
    signs_visible = sum(1 for v in sign_px.values() if v > 200)
    add("F", "F4 motion-test scene: >=5 Vietnamese street details + "
             ">=2 shop signs visible in frame 0",
        n_feat >= 5 and signs_visible >= 2,
        f"{n_feat} features {dist['motion_test_street_features'][:4]}..., "
        f"signs visible {signs_visible}/3 {sign_px}")
    layers = dist["layers"]
    add("F", "F5 FG/MG/BG layers in the motion-test frame",
        layers["foreground_boxes_z_gt_0"] >= 1
        and layers["midground_boxes"] >= 1
        and layers["background_boxes_z_lt_-6"] >= 1,
        f"FG={layers['foreground_boxes_z_gt_0']} "
        f"MG={layers['midground_boxes']} BG={layers['background_boxes_z_lt_-6']}")
    add("F", "F6 visible ground lines in the motion-test frame",
        dist["ground_line_bright_px"] > 500,
        f"{dist['ground_line_bright_px']} bright px in ground band")
    pairs = dist["silhouette_pairs"]
    worst_pair = max(pairs, key=pairs.get)
    add("F", "F7 silhouette-only identity: every pair IoU <= 0.78",
        all(v <= 0.78 for v in pairs.values()),
        f"{len(pairs)} pairs, worst {worst_pair}={pairs[worst_pair]} "
        f"(v7 set: minh/lan/lustig only; v8 adds the officer)")
    add("F", "F8 toothbrush moustache present (centre dark px >30, narrow)",
        dist["officer_moustache_centre_px"] > 30
        and dist["officer_moustache_side_px"] < dist["officer_moustache_centre_px"],
        f"centre {dist['officer_moustache_centre_px']}px side "
        f"{dist['officer_moustache_side_px']}px (v7: no moustache system)")
    add("F", "F9 >=3 moustache styles in the accessory system",
        len(dist["moustache_styles"]) >= 3,
        f"{dist['moustache_styles']} (v7: none)")
    add("F", "F10 landmark library >=3 landmarks, parametric",
        len(dist["landmark_names"]) >= 3,
        f"{dist['landmark_names']} (v7: none)")

    out = {"version": 9, "categories": cats,
           "smoothness": sm, "distinctiveness": dist}
    for cat, lst in checks.items():
        measured = [(cid, p, d) for cid, p, d in lst if p is not None]
        passed = sum(1 for _, p, _ in measured if p)
        score = round(100.0 * passed / len(measured), 1) if measured else None
        out["categories"][cat] = {
            "score": score, "passed": passed, "measured": len(measured),
            "total": len(lst),
            "checks": [{"id": cid, "passed": p, "detail": d}
                       for cid, p, d in lst],
        }
    scores = [c["score"] for c in out["categories"].values()
              if c["score"] is not None]
    out["overall"] = round(sum(scores) / len(scores), 1) if scores else None
    out["target_met"] = (out["overall"] is not None and out["overall"] >= 90
                         and all(c["score"] is not None and c["score"] >= 85
                                 for c in out["categories"].values()))
    (V9 / "rubric_v9_full.json").write_text(
        json.dumps(rubric_v8._jsonable(out), indent=2, ensure_ascii=False),
        encoding="utf-8")
    print("=" * 78)
    print("RUBRIC v9 -- motion test v9 (target >= 90% overall, >= 85% per category)")
    print("=" * 78)
    for cat in ("A", "B", "C", "D", "E", "F"):
        c = out["categories"][cat]
        print(f"[{cat}] score {c['score']}% ({c['passed']}/{c['measured']} measured)")
        for ch in c["checks"]:
            if not ch["passed"]:
                print(f"  FAIL {ch['id']}: {ch['detail']}")
    print("=" * 78)
    print(f"OVERALL: {out['overall']}%  target_met={out['target_met']}")
    print("saved rubric_v9_full.json")


if __name__ == "__main__":
    main()
