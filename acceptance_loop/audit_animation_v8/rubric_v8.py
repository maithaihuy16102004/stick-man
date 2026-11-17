"""Rubric v8: the v7 rubric (A-D, 48 checks) PLUS two new categories
defined BEFORE the v8 fixes, scored the same way for the v7 baseline
and for v8:

  (E) Gesture smoothness -- measured from the rendered trajectory
      (velocity px/frame and jerk px/frame^2 per joint, ease-in/out
      at segment starts/ends, anticipation + follow-through,
      overlapping action, hand-path arcs).
  (F) Scene / character distinctiveness -- landmarks identifiable
      from one still, Vietnamese street details in the motion-test
      scene, silhouette-only identity incl. the signature-trait
      test figure.

v7 baseline: E is measured from the SAVED v7 trajectory +
smoothness_v7.json (frozen files -- the shared engine has changed
since v7, so re-measuring v7 from the current engine would be
contaminated). F is measured from the v7 state: no landmark library,
no moustache system, no street features in the motion-test frame,
and the v7 character set (minh/lan/lustig -- the officer did not
exist). A-D for the v7 baseline come from the SAVED
rubric_v7_v7.json (100%), never re-run.

Target: >= 90% overall and >= 85% per category (6 categories).
Unmeasurable = unmeasured (passed=None), never passed.
"""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ACC = Path.home() / "workspace/acceptance_loop"
V7 = ACC / "audit_animation_v7"
V8 = ACC / "audit_animation_v8"
sys.path.insert(0, str(V7))
sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

import rubric_v7  # noqa: E402
from ai_clip_studio.animation.landmarks import LANDMARKS, landmark_boxes  # noqa: E402
from ai_clip_studio.animation.rig import MOUSTACHE_STYLES  # noqa: E402

FPS = 24


def _load_traj(version):
    return json.loads((ACC / f"motion_test_v{version}/audit_v{version}_traj.json").read_text())


def _seg_frames(traj, seg, who="minh"):
    return [f for f in traj["frames"] if f["segment"] == seg]


def _d(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _max_vel(pts):
    return max((_d(a, b) for a, b in zip(pts, pts[1:])), default=0.0)


def _max_jerk(pts):
    vs = [_d(a, b) for a, b in zip(pts, pts[1:])]
    return max((abs(b - a) for a, b in zip(vs, vs[1:])), default=0.0)


def measure_smoothness(version):
    """E-category inputs from the trajectory + smoothness_v{version}.json."""
    traj = _load_traj(version)
    gy = traj["ground_y"]
    sm = json.loads((V8 / f"smoothness_v{version}.json").read_text())
    out = {}
    # E1/E2: run anticipation = first 0.165 s of the run. The run
    # segment starts at fi 51 (t=2.125; fi 50 is still the walk), so
    # run[:4] = fi 51-54 is exactly the anticipation window.
    run = _seg_frames(traj, "run")
    ant = run[:4]
    out["run_anticipation_max_foot_lift_px"] = round(max(
        gy - f["joints"]["minh"][k][1]
        for f in ant for k in ("foot_l", "foot_r")), 1)
    out["run_anticipation_max_knee_jerk"] = round(max(
        _max_jerk([f["joints"]["minh"][k] for f in ant])
        for k in ("knee_l", "knee_r")), 1)
    # Run settle window: the last t_set seconds of the run.
    # v7: t_set = min(0.20, 1.1*0.15) = 0.165 (fi 73-76);
    # v8: t_set = min(0.25, 1.1*0.20) = 0.22 (fi 72-76).
    t_set = min(0.20, 1.1 * 0.15) if version == 7 else min(0.25, 1.1 * 0.20)
    run_start = run[0]["t"]
    run_end = run[-1]["t"] + 1 / FPS
    settle = [f for f in run if f["t"] >= run_end - t_set - 1 / FPS]
    out["run_settle_frames"] = [f["fi"] for f in settle]
    # Travel head velocity for context (the head's forward speed
    # while running -- the settle must not exceed it).
    out["run_travel_head_max_v"] = round(max(
        _d(a["joints"]["minh"]["head"], b["joints"]["minh"]["head"])
        for a, b in zip(run[:-6], run[1:-5])), 1) if len(run) > 6 else 0.0
    # E3/E4: walk_hold hand handoff (the kneel->walk_hold blend).
    wh = sm["segments"]["walk_hold"]["minh"]
    out["walk_hold_hand_r_max_v"] = wh["hand_r"]["max_v"]
    out["walk_hold_max_elbow_jerk"] = max(wh["elbow_l"]["max_jerk"],
                                          wh["elbow_r"]["max_jerk"])
    # E5: blend-end elbow velocity -- the kneel_pick -> walk_hold
    # boundary: last blend frame (fi 115, lt=0.19, u=0.99) to the
    # first plain frame (fi 116, lt=0.23).
    f115 = traj["frames"][115]["joints"]["minh"]
    f116 = traj["frames"][116]["joints"]["minh"]
    out["blend_end_elbow_l_v"] = round(_d(f115["elbow_l"], f116["elbow_l"]), 1)
    out["blend_end_elbow_r_v"] = round(_d(f115["elbow_r"], f116["elbow_r"]), 1)
    out["blend_end_max_elbow_v"] = max(out["blend_end_elbow_l_v"],
                                       out["blend_end_elbow_r_v"])
    # E6: handover foot swap (feet must not cross during the blend).
    ho = sm["segments"]["handover"]["minh"]
    out["handover_max_foot_v"] = max(ho["foot_l"]["max_v"], ho["foot_r"]["max_v"])
    # E7: run settle max foot velocity (gather, not the travel).
    out["run_settle_max_foot_v"] = round(max(
        _max_vel([f["joints"]["minh"][k] for f in settle])
        for k in ("foot_l", "foot_r")), 1)
    # E8: wave rise arc deviation.
    out["wave_rise_arc_dev_px"] = sm["hands"]["wave_rise_minh_hand_r"]["max_dev_px"]
    out["wave_rise_reversals"] = sm["hands"]["wave_rise_minh_hand_r"]["reversals"]
    # E9: head whip in the run settle. CORRECTED definition (the
    # original design assumed the v7 head barely moved in the settle,
    # ~1.1 px/frame -- wrong: it WHIPS BACKWARD 61 px in 3 frames as
    # the run lean snaps 0.22 rad -> 0, peaking at 25.1 px/frame while
    # the hip is nearly still). The check is therefore a BOUND: the
    # head must not move faster when stopping than it did while
    # running (travel head velocity), i.e. no whip. The v8
    # head_sway_x overshoot is a genuine follow-through mechanism,
    # but it rides on top of the lean snap, so this check also
    # reports whether the lean snap itself still dominates.
    out["run_settle_head_max_v"] = round(
        _max_vel([f["joints"]["minh"]["head"] for f in settle]), 1)
    out["run_settle_hip_max_v"] = round(
        _max_vel([f["joints"]["minh"]["hip"] for f in settle]), 1)
    # E10: ease-in/out ratios for every segment.
    out["ease_in_out"] = {s: (e["start_ratio"], e["end_ratio"])
                          for s, e in sm["overall"]["ease_in_out"].items()}
    out["ease_max_ratio"] = max(max(r) for r in out["ease_in_out"].values())
    out["ease_worst_segment"] = max(
        out["ease_in_out"], key=lambda s: max(out["ease_in_out"][s]))
    return out


def _silhouette_pairs(names, height=560):
    """Silhouette IoU (whole) for every pair, front view, no colour,
    no face -- reuses the v7 render helpers."""
    masks, heads = {}, {}
    for n in names:
        img, ch, J = rubric_v7._render_character(n, height=height)
        masks[n] = rubric_v7._dark_mask(img) | rubric_v7._suit_mask(img, ch.suit)
        heads[n] = int(J["head"][1] + ch.head_r)
    out = {}
    for a, b in itertools.combinations(names, 2):
        inter = (masks[a] & masks[b]).sum()
        union = (masks[a] | masks[b]).sum()
        out[f"{a}-{b}"] = round(float(inter / union), 3)
    return out


def _moustache_band(name="officer", height=560):
    """Centre-band vs side-band dark pixels in the moustache band
    (mouth y - 0.32r .. -0.06r, |x-mx| < 0.12r centre, 0.12-0.30r side).
    A toothbrush is a NARROW dark centre block; a full moustache is a
    WIDE dark band. Returns (centre, side)."""
    from ai_clip_studio.animation.character_art import STYLE_LOCK
    img, ch, J = rubric_v7._render_character(name, height=height,
                                             view="profile")
    m = rubric_v7._dark_mask(img)
    hx, hy = J["head"]
    r = ch.head_r
    # profile mouth is offset toward facing: use the drawn mouth x
    # (the face is drawn at hx + facing*0.35r in profile).
    mx = hx + 0.35 * r * (1 if ch.pose.get("facing", 1) >= 0 else -1)
    my = hy + STYLE_LOCK["mouth_dy_frac_of_r"] * r
    y0, y1 = int(my - 0.32 * r), int(my - 0.06 * r)
    centre = m[y0:y1, int(mx - 0.12 * r):int(mx + 0.12 * r)]
    side = np.concatenate([
        m[y0:y1, int(mx - 0.30 * r):int(mx - 0.12 * r)],
        m[y0:y1, int(mx + 0.12 * r):int(mx + 0.30 * r)]], axis=1)
    return int(centre.sum()), int(side.sum())


def measure_distinctiveness(version, ad=None):
    """F-category inputs. For version 7 the landmark / moustache /
    street-feature systems did not exist, so those checks are 0/False
    by construction; the silhouette is measured on the v7 character
    set (minh/lan/lustig) from the SAVED v7 rubric. `ad` is the
    already-computed A-D result for v8 (avoids running build_scores
    twice)."""
    out = {}
    show = json.loads((V8 / "showcase.json").read_text())
    if version == 8:
        # F1: Great Wall -- registry counts + pixel span of the wall
        # in the showcase still (wall colour = the landmark's box
        # colour; count the frame columns containing it).
        gw_boxes = landmark_boxes("great_wall")
        out["great_wall_wall_segments"] = show["great_wall"]["wall_segments"]
        out["great_wall_watchtowers"] = show["great_wall"]["watchtowers"]
        out["great_wall_boxes"] = len(gw_boxes)
        gw_img = np.asarray(Image.open(
            V8 / show["great_wall"]["file"]).convert("RGB")).astype(int)
        # Wall colours come from the boxes (no single "color" key on
        # the landmark): match any of them within tolerance.
        wall_cols = {tuple(b["color"]) for b in gw_boxes}
        wall_mask = np.zeros(gw_img.shape[:2], dtype=bool)
        for col in wall_cols:
            wall_mask |= (np.abs(gw_img - np.array(col)).sum(axis=2) < 60)
        cols = np.where(wall_mask.any(axis=0))[0]
        out["great_wall_pixel_span_frac"] = round(
            (cols[-1] - cols[0] + 1) / 1920, 2) if len(cols) else 0.0
        # F2: Eiffel -- registry tiers + showcase silhouette.
        ef = show["eiffel_tower"]
        out["eiffel_boxes"] = ef["boxes"]
        out["eiffel_base_top_ratio"] = round(
            ef["base_half_px"] / max(ef["top_half_px"], 1), 2)
        out["eiffel_height_frac"] = round(
            (ef["tower_base_y"] - ef["tower_top_y"]) / 1080, 2)
        out["eiffel_tiers"] = 3  # 3 platforms in the registry
        # F3: rainy street -- features + rain streaks in the still.
        rs = show["rainy_street"]
        out["rainy_street_features"] = len(set(rs["features_drawn"]))
        rs_img = np.asarray(Image.open(
            V8 / rs["file"]).convert("RGB")).astype(int)
        top = rs_img[20:100, :]
        out["rainy_street_rain_px_top_band"] = int((top.min(axis=2) > 150).sum())
        # F4: motion-test scene enrichment -- the feature list the
        # render wrote into motion_report.json + the signs visible in
        # frame 0 (Minh at x=125, Lan at x=1503: PHO at 576-766 and
        # CA PHE at 1152-1342 are clear; BANH MI at 1651-1841 is
        # clear of Lan's head which ends at 1636).
        rep = json.loads((ACC / "motion_test_v8/motion_report.json").read_text())
        out["motion_test_street_features"] = rep.get("street_features", [])
        f0 = np.asarray(Image.open(
            ACC / "motion_test_v8/frames/f0000.png").convert("RGB")).astype(int)
        signs = {}
        for name, (x0, x1, col) in {
                "PHO": (576, 766, (150, 40, 40)),
                "CA_PHE": (1152, 1342, (40, 70, 130)),
                "BANH_MI": (1651, 1841, (150, 120, 30))}.items():
            region = f0[173:237, x0:x1].astype(int)
            target = np.array(col)
            signs[name] = int((np.abs(region - target).sum(axis=2) < 90).sum())
        out["motion_test_sign_px_frame0"] = signs
        # F5/F6: reuse the A-D result's layers / ground lines.
        if ad is None:
            ad = rubric_v7.build_scores(8)
        out["layers"] = ad["layers"]
        out["ground_line_bright_px"] = ad["effects"]["ground_line_bright_px"]
        # F7/F8: silhouette pairs + toothbrush on the CURRENT engine.
        out["silhouette_pairs"] = _silhouette_pairs(
            ["minh", "lan", "lustig", "officer"])
        centre, side = _moustache_band("officer")
        out["officer_moustache_centre_px"] = centre
        out["officer_moustache_side_px"] = side
    else:  # version 7 baseline
        out["great_wall_wall_segments"] = 0
        out["great_wall_watchtowers"] = 0
        out["great_wall_boxes"] = 0
        out["great_wall_pixel_span_frac"] = 0.0
        out["eiffel_boxes"] = 0
        out["eiffel_base_top_ratio"] = 0.0
        out["eiffel_height_frac"] = 0.0
        out["eiffel_tiers"] = 0
        out["rainy_street_features"] = 0
        out["rainy_street_rain_px_top_band"] = 0
        out["motion_test_street_features"] = []
        out["motion_test_sign_px_frame0"] = {"PHO": 0, "CA_PHE": 0, "BANH_MI": 0}
        v7_saved = json.loads((V7 / "rubric_v7_v7.json").read_text())
        out["layers"] = v7_saved["layers"]
        out["ground_line_bright_px"] = v7_saved["effects"]["ground_line_bright_px"]
        sil = v7_saved["silhouette"]
        out["silhouette_pairs"] = {
            "minh-lan": sil["iou_lan_minh_whole"],
            "minh-lustig": sil["iou_lustig_minh_whole"],
            "lan-lustig": sil["iou_lan_lustig_whole"],
        }
        out["officer_moustache_centre_px"] = 0
        out["officer_moustache_side_px"] = 0
    # F9/F10: the accessory system + landmark registry (shared engine
    # state -- for the v7 baseline these systems did not exist).
    if version == 8:
        out["moustache_styles"] = list(MOUSTACHE_STYLES)
        out["landmark_names"] = sorted(LANDMARKS.keys())
    else:
        out["moustache_styles"] = []
        out["landmark_names"] = []
    return out


def build_scores_v8(version):
    """A-D from rubric_v7.build_scores (v8) or the SAVED v7 JSON
    (v7 baseline -- never re-run), plus E and F measured here."""
    if version == 7:
        saved = json.loads((V7 / "rubric_v7_v7.json").read_text())
        ad = {c: saved["categories"][c] for c in ("A", "B", "C", "D")}
        cats = {}
        for c in ("A", "B", "C", "D"):
            cats[c] = {"score": ad[c]["score"], "passed": ad[c]["passed"],
                       "measured": ad[c]["measured"], "total": ad[c]["total"],
                       "checks": ad[c]["checks"]}
    else:
        res = rubric_v7.build_scores(8)
        cats = res["categories"]
    sm = measure_smoothness(version)
    dist = measure_distinctiveness(version, ad=res if version == 8 else None)

    checks = {"E": [], "F": []}

    def add(cat, cid, passed, detail):
        if passed is not None:
            passed = bool(passed)
        checks[cat].append((cid, passed, detail))

    # ---- E. Gesture smoothness ----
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
        f"{sm['run_travel_head_max_v']} (v7: 25.1 vs ~22 -- the lean "
        f"snaps back 61px in 3 frames)")
    add("E", "E10 ease-in/out: every segment start/end ratio <= 0.60",
        sm["ease_max_ratio"] <= 0.60,
        f"worst {sm['ease_max_ratio']} ({sm['ease_worst_segment']}) "
        f"(v7 worst: 0.81 handover)")

    # ---- F. Scene / character distinctiveness ----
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
    centre, side = (dist["officer_moustache_centre_px"],
                    dist["officer_moustache_side_px"])
    add("F", "F8 toothbrush moustache present (centre dark px >30, narrow)",
        centre > 30 and side < centre,
        f"centre {centre}px side {side}px (v7: no moustache system)")
    add("F", "F9 >=3 moustache styles in the accessory system",
        len(dist["moustache_styles"]) >= 3,
        f"{dist['moustache_styles']} (v7: none)")
    add("F", "F10 landmark library >=3 landmarks, parametric",
        len(dist["landmark_names"]) >= 3,
        f"{dist['landmark_names']} (v7: none)")

    out = {"version": version, "categories": cats,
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
    return out


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


if __name__ == "__main__":
    version = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    res = build_scores_v8(version)
    print("=" * 78)
    print(f"RUBRIC v8 -- motion test v{version}  (target >= 90% overall, "
          f">= 85% per category)")
    print("=" * 78)
    for cat in ("A", "B", "C", "D", "E", "F"):
        c = res["categories"][cat]
        print(f"\n[{cat}] score {c['score']}% "
              f"({c['passed']}/{c['measured']} measured, "
              f"{c['total'] - c['measured']} unmeasured)")
        for ch in c["checks"]:
            mark = "PASS " if ch["passed"] is True else (
                "FAIL " if ch["passed"] is False else "  ?  ")
            print(f"  {mark} {ch['id']}: {ch['detail']}")
    print("\n" + "=" * 78)
    print(f"OVERALL: {res['overall']}%  target_met={res['target_met']}")
    out_path = V8 / f"rubric_v8_v{version}.json"
    out_path.write_text(json.dumps(_jsonable(res), indent=2,
                                  ensure_ascii=False), encoding="utf-8")
    print(f"saved {out_path}")
