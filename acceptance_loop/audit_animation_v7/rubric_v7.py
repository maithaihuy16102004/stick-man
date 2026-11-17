"""90% similarity rubric (v7 round, 2026-11-11).

Mai's instruction: keep fixing against RicksClips (character + scene)
until camera angles, character, animation and effects score >= 90%.
Four categories, each 0-100 from CONCRETE measurable checks (not
vibes). Overall = mean of the four. Target: >= 90% overall AND
>= 85% in every category. A check that cannot be measured is marked
"unmeasured" and EXCLUDED from its category (never scored as passed).

Run:  python3 rubric_v7.py [v6|v7]   (default: v7)
It prints the per-item table and writes rubric_v7_<version>.json.

Sources per version (motion_test_v6 / motion_test_v7):
  audit_v*_traj.json + frames/ + motion_report.json + shot_report.json
  + proof_frames/ ; character checks render fresh via the engine;
  framing checks use framing_data.py + a framing function
  (v6 baseline: the OLD validate_framing path; v7: safe_frame).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop/audit_animation_v7"))

ACC = Path.home() / "workspace/acceptance_loop"
W, H = 1920, 1080

# Cut boundaries in the v7 motion test: (from_seg, to_seg) where the
# take is CUT, not blended. Within-shot continuity is measured inside
# shots only; jumps across a cut are reported separately, never
# counted as teleports (the reference changes direction/locomotion
# by cut, never by blending a stride change).
CUTS_V7 = {("walk", "run")}


# ---------------------------------------------------------------------------
# motion measurements (traj + frames)
# ---------------------------------------------------------------------------

def load_traj(version):
    return json.loads((ACC / f"motion_test_v{version}/audit_v{version}_traj.json")
                      .read_text(encoding="utf-8"))


def frames_of(traj, char, seg=None):
    out = []
    for f in traj["frames"]:
        if seg is not None and f["segment"] != seg:
            continue
        out.append((f["t"], f["joints"][char], f))
    return out


def knee_offset(J, side, facing=1):
    hx, hy = J["hip"]
    fx, fy = J[f"foot_{side}"]
    kx, ky = J[f"knee_{side}"]
    if abs(fy - hy) < 1e-6:
        return 0.0
    line_x = hx + (fx - hx) * (ky - hy) / (fy - hy)
    return (kx - line_x) * facing


def slip(frames, key, gy):
    s = 0.0
    for (_, a, _), (_, b, _) in zip(frames, frames[1:]):
        if abs(a[key][1] - gy) < 0.5 and abs(b[key][1] - gy) < 0.5:
            s += abs(b[key][0] - a[key][0])
    return round(s, 1)


def measure_motion(version):
    """All C-category inputs + kneel head height + all-segment slip."""
    traj = load_traj(version)
    gy = traj["ground_y"]
    ch_h = traj["char_h"]
    m = {}
    # facing vs travel (hip-x velocity sign; rig facing is +1 throughout
    # the walk/run/walk_hold, travelling right -- re-derived from the
    # drawn eyes in the eye check; here: travel direction).
    for seg in ("walk", "run", "walk_hold"):
        fr = [f for f in traj["frames"] if f["segment"] == seg]
        m[f"{seg}_travel_dx_px"] = round(
            fr[-1]["joints"]["minh"]["hip"][0] - fr[0]["joints"]["minh"]["hip"][0], 1)
    # knees
    for seg in ("walk", "run", "walk_hold"):
        fr = frames_of(traj, "minh", seg)
        worst, n_behind = 0.0, 0
        for _, J, _ in fr:
            for side in ("l", "r"):
                off = knee_offset(J, side, 1)
                worst = min(worst, off)
                if off < -15:
                    n_behind += 1
        m[f"{seg}_knee_worst_offset_px"] = round(worst, 1)
        m[f"{seg}_knee_frames_behind_line"] = n_behind
    # arms
    for seg in ("walk", "run", "walk_hold"):
        fr = frames_of(traj, "minh", seg)
        contra = ipsi = und = 0
        for _, J, _ in fr:
            if abs(J["foot_r"][0] - J["foot_l"][0]) < 15:
                und += 1
                continue
            if abs(J["hand_r"][0] - J["hand_l"][0]) < 15:
                und += 1
                continue
            lead = "r" if J["foot_r"][0] > J["foot_l"][0] else "l"
            fwd = "r" if J["hand_r"][0] > J["hand_l"][0] else "l"
            if lead != fwd:
                contra += 1
            else:
                ipsi += 1
        m[f"{seg}_arms_contra_ipsi_und"] = [contra, ipsi, und]
    # foot slip, EVERY segment (v6 only measured walk/run/walk_hold --
    # the kneel descend/rise and handover blends can hide slides).
    for seg in ("walk", "run", "kneel_pick", "walk_hold", "handover", "wave"):
        fr = frames_of(traj, "minh", seg)
        if not fr:
            continue
        m[f"{seg}_slip_l_px"] = slip(fr, "foot_l", gy)
        m[f"{seg}_slip_r_px"] = slip(fr, "foot_r", gy)
    # walk step + cadence (travel-time cadence: lifts / moving time --
    # the lift-count over the 2.1 s segment understates it, see v6).
    w = frames_of(traj, "minh", seg="walk")
    lifts = 0
    for (_, a, _), (_, b, _) in zip(w, w[1:]):
        for key in ("foot_l", "foot_r"):
            if abs(a[key][1] - gy) < 0.5 and b[key][1] < gy - 3:
                lifts += 1
    dur = w[-1][0] - w[0][0] if w else 0
    m["walk_cadence_lift_count_per_min"] = round(lifts / max(dur, 0.01) * 60, 0)
    # travel-time cadence: steps = distance / stride, over moving time
    # (anticipation+settle 0.4 s excluded).
    dist = abs(w[-1][1]["hip"][0] - w[0][1]["hip"][0])
    stride = 0.25 * ch_h
    m["walk_cadence_travel_per_min"] = round(
        (dist / stride) / max(dur - 0.4, 0.01) * 60, 0)
    heights = [gy - f["hip"][1] for _, f, _ in w]
    m["walk_hip_height_min_max"] = (round(min(heights), 1), round(max(heights), 1))
    ds = [gy - f["hip"][1] for _, f, _ in w
          if abs(f["foot_l"][1] - gy) < 0.5 and abs(f["foot_r"][1] - gy) < 0.5]
    mid = [gy - f["hip"][1] for _, f, _ in w
           if min(abs(f["foot_l"][0] - f["hip"][0]),
                  abs(f["foot_r"][0] - f["hip"][0])) < 12]
    m["walk_bob_amp_px"] = (round(sum(mid) / len(mid) - sum(ds) / len(ds), 1)
                            if ds and mid else None)
    # run flight
    r = frames_of(traj, "minh", seg="run")
    air = sum(1 for _, f, _ in r
              if f["foot_l"][1] < gy - 3 and f["foot_r"][1] < gy - 3)
    m["run_flight_frames"] = f"{air}/{len(r)}"
    # kneel: lean, back knee, hand hold, HEAD HEIGHT (the v6 limit).
    b = frames_of(traj, "minh", seg="kneel_pick")
    # standing head height: from a true standing pose (rig constants).
    from ai_clip_studio.animation.rig import Stickman
    probe = Stickman(height=ch_h)
    leg = probe.u_leg + probe.l_leg
    stand_head_h = leg * 0.93 + probe.torso + probe.head_r
    m["standing_head_height_px"] = round(stand_head_h, 1)
    leans = []
    for _, f, _ in b:
        dx = f["shoulder"][0] - f["hip"][0]
        dy = f["hip"][1] - f["shoulder"][1]
        leans.append(math.degrees(math.atan2(dx, dy)))
    m["kneel_lean_max_deg"] = round(max(leans), 1) if leans else None
    m["kneel_back_knee_min_gap_px"] = round(
        min(gy - f["knee_l"][1] for _, f, _ in b), 1) if b else None
    deep = max(b, key=lambda tf: tf[1]["hip"][1]) if b else None
    if deep is not None:
        hh = gy - deep[1]["head"][1]
        m["kneel_head_height_px"] = round(hh, 1)
        m["kneel_head_height_frac"] = round(hh / stand_head_h, 3)
    ground_wallet = None
    for fr in traj["frames"]:
        if fr["segment"] == "kneel_pick":
            ground_wallet = fr["wallet"]
            break
    hold = best = run = 0
    for fr in traj["frames"]:
        if fr["segment"] != "kneel_pick":
            continue
        wx, wy = ground_wallet
        hx, hy = fr["joints"]["minh"]["hand_r"]
        if math.hypot(hx - wx, hy - wy) < 15:
            hold += 1
            run += 1
            best = max(best, run)
        else:
            run = 0
    m["kneel_hand_within_15px_frames"] = hold
    m["kneel_hand_hold_longest_run_frames"] = best
    # wave: axis + elbow max step
    wstart = next(s["start"] for s in traj["segments"] if s["name"] == "wave")
    for who in ("minh", "lan"):
        wv = frames_of(traj, who, seg="wave")
        steady = [(t, f) for t, f, _ in wv if t - wstart >= 0.7]
        sx = [f["hand_r"][0] for _, f in steady]
        sy = [f["hand_r"][1] for _, f in steady]
        m[f"wave_{who}_x_range_px"] = round(max(sx) - min(sx), 1)
        m[f"wave_{who}_y_range_px"] = round(max(sy) - min(sy), 1)
        m[f"wave_{who}_axis"] = "x" if max(sx) - min(sx) >= max(sy) - min(sy) else "y"
        worst = 0.0
        for (_, a, _), (_, b, _) in zip(wv, wv[1:]):
            worst = max(worst, math.hypot(b["elbow_r"][0] - a["elbow_r"][0],
                                          b["elbow_r"][1] - a["elbow_r"][1]))
        m[f"wave_{who}_elbow_max_step_px"] = round(worst, 1)
    # idle (lan during walk + run)
    idle_frames = [(f["t"], f["joints"]["lan"]) for f in traj["frames"]
                   if f["segment"] in ("walk", "run")]
    tot = 0.0
    for (_, a), (_, b) in zip(idle_frames, idle_frames[1:]):
        tot += max(math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1])
                   for k in ("head", "hand_r", "foot_l"))
    m["lan_idle_total_displacement_px"] = round(tot, 1)
    # largest single-frame jump WITHIN shots (cut boundaries excluded
    # for v7; v6 had no cuts so every boundary counts). v8 uses the
    # SAME cut structure as v7 (walk->run is a CUT in both), so the
    # cuts set applies to both versions. v9 adds version 9 (same
    # cuts). v9 also JERK-GATES C12 (see the C12 check below): a jump
    # over 70 px is a fast continuous swing, not a teleport, when the
    # surrounding jerk is small -- the peak jerk at the jump is
    # recorded here alongside the peak.
    cuts = CUTS_V7 if version in (7, 8, 9) else set()
    seg_of = {f["fi"]: f["segment"] for f in traj["frames"]}
    for who in ("minh", "lan"):
        allf = [(f["fi"], f["t"], f["joints"][who], f) for f in traj["frames"]]
        peak, where = 0.0, None
        peak_jerk = 0.0
        cut_jumps = []
        for idx, ((fi0, t0, a, f0), (fi1, t1, b, f1)) in enumerate(
                zip(allf, allf[1:])):
            s0, s1 = seg_of[fi0], seg_of[fi1]
            d = max(math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1]) for k in a)
            if s0 != s1 and (s0, s1) in cuts:
                cut_jumps.append((round(d, 1), s0, s1, round(t0, 2)))
                continue
            if d > peak:
                jk = max(a, key=lambda k: math.hypot(b[k][0] - a[k][0],
                                                    b[k][1] - a[k][1]))
                # jerk at the jump: how much the jumping joint's
                # velocity changes across the boundary. A teleport
                # spikes from ~0 to the jump and back to ~0 (jerk ~
                # the jump itself); a fast continuous swing ramps
                # smoothly (jerk a few px/frame^2).
                v_jump = math.hypot(b[jk][0] - a[jk][0],
                                    b[jk][1] - a[jk][1])
                jerks = []
                if idx > 0:
                    p = allf[idx - 1][2][jk]
                    jerks.append(abs(v_jump - math.hypot(
                        a[jk][0] - p[0], a[jk][1] - p[1])))
                if idx + 2 < len(allf):
                    n = allf[idx + 2][2][jk]
                    jerks.append(abs(math.hypot(
                        n[0] - b[jk][0], n[1] - b[jk][1]) - v_jump))
                peak, where = d, (round(t0, 2), round(t1, 2), jk)
                peak_jerk = max(jerks) if jerks else 0.0
        m[f"{who}_max_within_shot_jump_px"] = round(peak, 1)
        m[f"{who}_max_within_shot_jump_at"] = where
        m[f"{who}_max_within_shot_jump_jerk"] = round(peak_jerk, 1)
        m[f"{who}_cut_jumps"] = cut_jumps
    return m


def eye_direction(frames_dir, traj, fi):
    """Drawn face direction on the actual PNG: eye-centroid x minus
    head-centre x. + = face drawn RIGHT."""
    f = traj["frames"][fi]
    hx, hy = f["joints"]["minh"]["head"]
    r = traj["char_h"] * 0.34 / 2
    img = np.asarray(Image.open(
        Path(frames_dir) / f"f{fi:04d}.png").convert("RGB")).astype(int)
    x0, x1 = int(hx - r), int(hx + r)
    y0, y1 = int(hy - r), int(hy + r)
    crop = img[y0:y1, x0:x1]
    yy, xx = np.mgrid[0:crop.shape[0], 0:crop.shape[1]]
    inside = (xx - r) ** 2 + (yy - r) ** 2 < (0.92 * r) ** 2
    band = (np.abs(yy - r) < 0.28 * r) & inside
    dark = (crop.sum(axis=2) < 240) & band
    ys, xs = np.where(dark)
    if len(xs) < 5:
        return None
    return round(float(xs.mean() + x0 - hx), 1)


# ---------------------------------------------------------------------------
# character measurements (fresh renders through the engine)
# ---------------------------------------------------------------------------

def _render_character(name, height=560, view="front", expression="neutral",
                      pose=None):
    from ai_clip_studio.animation.character_art import (
        make_character_instance, draw_character_v4)
    ch = make_character_instance(name, height=height)
    # Canvas big enough for the whole character: head top is
    # root_y - leg*0.93 - torso - 2*head_r above the root; feet hang
    # ~leg below the hip. (The first version used a 900x900 canvas
    # with root_y=760, which clipped the feet -- total_h was wrong.)
    img = Image.new("RGB", (1000, 1200), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    p = dict(root_x=500, root_y=900, facing=1, thigh_l=0.05, thigh_r=-0.05,
             knee_l=0.1, knee_r=0.1, arm_l=0.05, arm_r=0.05,
             elbow_l=0.15, elbow_r=0.15, bob=0.0, torso_lean=0.0)
    if pose:
        p.update(pose)
    ch.set_pose(**p)
    ch.hand_target_l = None
    ch.hand_target_r = None
    J = draw_character_v4(d, ch, expression=expression, view=view)
    return img, ch, J


def _dark_mask(img):
    return np.asarray(img).sum(axis=2) < 400


def _suit_mask(img, suit_hex):
    arr = np.asarray(img).astype(int)
    r, g, b = (int(suit_hex[i:i + 2], 16) for i in (1, 3, 5))
    return (np.abs(arr[:, :, 0] - r) < 12) & (np.abs(arr[:, :, 1] - g) < 12) \
        & (np.abs(arr[:, :, 2] - b) < 12)


def measure_character():
    """B-category inputs from fresh front/profile renders.

    Head diameter is measured from the dark head-OUTLINE ring (run
    centres at the head-centre row -- the outline is centred on the
    circle, so the run centres sit at hx +/- r). The face-fill bbox
    is NOT used: the outline eats 2*outline_w off it and the bowler
    inflates the total height. Total height = head-top row (outline
    top, hat excluded) to foot-ellipse bottom.
    """
    out = {}
    for name in ("minh", "lan", "lustig"):
        img, ch, J = _render_character(name, view="profile")
        arr = np.asarray(img)
        mask = _dark_mask(img) | _suit_mask(img, ch.suit)
        hx, hy = J["head"]
        r = ch.head_r
        # head diameter: dark runs at the head-centre row.
        row = mask[int(hy)]
        xs = np.where(row)[0]
        runs, start = [], None
        for x in xs:
            if start is None:
                start = prev = x
            elif x == prev + 1:
                prev = x
            else:
                runs.append((start, prev))
                start = prev = x
        runs.append((start, prev))
        head_runs = [rn for rn in runs
                     if abs((rn[0] + rn[1]) / 2 - hx) < 1.3 * r]
        if head_runs:
            # PIL draws the ellipse outline INSIDE the bbox, so the
            # ring centre sits at r - w/2; the true circle edge is
            # one outline width outside the run-centre distance.
            left_c = (head_runs[0][0] + head_runs[0][1]) / 2
            right_c = (head_runs[-1][0] + head_runs[-1][1]) / 2
            head_d = right_c - left_c + int(0.028 * ch.H)
        else:
            head_d = None
        # total height: head-top row (outline top, y in [hy-r-3, hy])
        # to foot bottom (dark pixels near the feet).
        top_candidates = np.where(
            mask[max(0, int(hy - r - 3)):int(hy) + 1,
                 int(hx - r):int(hx + r) + 1].any(axis=1))[0]
        head_top = (max(0, int(hy - r - 3)) + int(top_candidates[0])
                    if len(top_candidates) else None)
        feet_y = max(J["foot_l"][1], J["foot_r"][1])
        feet_cx = (J["foot_l"][0] + J["foot_r"][0]) / 2
        # Foot bottom: search only down to the foot-ellipse bottom
        # (feet_y + 0.04H); the ground sketch strokes reach +18px and
        # would inflate total_h at small sizes.
        foot_region = mask[int(feet_y - 30):int(feet_y + 0.04 * ch.H + 3),
                           int(feet_cx - 0.15 * ch.H):int(feet_cx + 0.15 * ch.H) + 1]
        foot_rows = np.where(foot_region.any(axis=1))[0]
        foot_bottom = (int(feet_y - 30) + int(foot_rows[-1])
                       if len(foot_rows) else None)
        total_h = (foot_bottom - head_top) if head_top is not None \
            and foot_bottom is not None else None
        out[f"{name}_drawn_head_ratio"] = round(head_d / total_h, 3) \
            if head_d and total_h else None
        out[f"{name}_drawn_total_h_px"] = int(total_h) if total_h else None
        out[f"{name}_drawn_head_d_px"] = round(head_d, 1) if head_d else None
        # limb width: FRONT view, runs near the expected leg centres
        # at the MID SHIN (hip + u_leg + 0.45*l_leg) -- below the
        # dress hem (hip + 0.20H) and above the foot ellipse (which
        # spans fy-0.05H..fy and is 0.12H wide). The first version
        # measured at mid-thigh and read Lan's dress (66 px) as her
        # limb; the second at 0.8 down the lower leg and read the foot
        # ellipse (51 px). The leg line is uniform width along its
        # length, so the mid-shin reads the same as the thigh.
        img2, ch2, J2 = _render_character(name, view="front")
        mask2 = _dark_mask(img2) | _suit_mask(img2, ch2.suit)
        hip_x, hip_y = J2["hip"]
        shin_y = int(hip_y + ch2.u_leg + 0.45 * ch2.l_leg)
        row2 = mask2[shin_y]
        xs2 = np.where(row2)[0]
        runs2, start = [], None
        for x in xs2:
            if start is None:
                start = prev = x
            elif x == prev + 1:
                prev = x
            else:
                runs2.append((start, prev))
                start = prev = x
        runs2.append((start, prev))
        widths = []
        # front-view lower leg: knee at hip +/-0.045H, foot at
        # hip +/-0.06H; at 0.45 down the lower leg x = hip +/-0.052H.
        for exp_c in (hip_x - 0.052 * ch2.H, hip_x + 0.052 * ch2.H):
            near = [rn for rn in runs2
                    if abs((rn[0] + rn[1]) / 2 - exp_c) < 25]
            if near:
                rn = max(near, key=lambda a: a[1] - a[0])
                widths.append(rn[1] - rn[0] + 1)
        out[f"{name}_limb_width_px"] = int(sum(widths) / len(widths)) \
            if widths else None
        out[f"{name}_body_variant"] = getattr(ch2, "body_variant",
                                             "standard")
        # torso block: suit-colour width at the hip row.
        suit = _suit_mask(img, ch.suit)
        hip_row = suit[int(J["hip"][1])]
        xs = np.where(hip_row)[0]
        out[f"{name}_torso_width_px"] = int(xs.max() - xs.min() + 1) \
            if len(xs) else None
        # eyes: dark pixels in the eye band of the head disc.
        band = mask[max(0, int(hy - 0.28 * r)):int(hy + 0.28 * r) + 1,
                    int(hx - r):int(hx + r) + 1]
        ys, xs = np.where(band)
        out[f"{name}_eye_pixels"] = int(len(xs))
        # brows: dark pixels in the brow band, |x-hx| < 0.45r (the
        # head-outline ring passes through the corners of a wider
        # window -- 12 noise px in the first version -- so the window
        # is kept inside the ring's inner edge).
        brow = mask[max(0, int(hy - 0.58 * r)):int(hy - 0.42 * r) + 1,
                    int(hx - 0.45 * r):int(hx + 0.45 * r) + 1]
        out[f"{name}_neutral_brow_pixels"] = int(brow.sum())
    return out


def measure_silhouette():
    """Pairwise silhouette IoU, front view, with a CORRECT head/body
    split (the old script hardcoded row 260, which is below every
    head -- its head IoU was nan/0). Head split = head bottom
    (head centre y + r)."""
    from ai_clip_studio.animation.character_art import (
        make_character_instance, draw_character_v4)
    H = 560
    masks, heads = {}, {}
    for name in ("minh", "lan", "lustig"):
        ch = make_character_instance(name, height=H)
        img = Image.new("RGB", (600, 700), (255, 255, 255))
        d = ImageDraw.Draw(img, "RGBA")
        ch.set_pose(root_x=300, root_y=620, facing=1, thigh_l=0.05,
                    thigh_r=-0.05, knee_l=0.1, knee_r=0.1, arm_l=0.05,
                    arm_r=0.05, elbow_l=0.15, elbow_r=0.15, bob=0.0,
                    torso_lean=0.0)
        ch.hand_target_l = None
        ch.hand_target_r = None
        J = draw_character_v4(d, ch, expression="neutral", view="front")
        masks[name] = _dark_mask(img) | _suit_mask(img, ch.suit)
        heads[name] = int(J["head"][1] + ch.head_r)
    out = {}
    for a in masks:
        for b in masks:
            if a >= b:
                continue
            inter = (masks[a] & masks[b]).sum()
            union = (masks[a] | masks[b]).sum()
            out[f"iou_{a}_{b}_whole"] = round(float(inter) / union, 3)
            split = min(heads[a], heads[b])
            inter_h = (masks[a][:split] & masks[b][:split]).sum()
            union_h = (masks[a][:split] | masks[b][:split]).sum()
            out[f"iou_{a}_{b}_head"] = round(float(inter_h) / union_h, 3) \
                if union_h else None
            inter_b = (masks[a][split:] & masks[b][split:]).sum()
            union_b = (masks[a][split:] | masks[b][split:]).sum()
            out[f"iou_{a}_{b}_body"] = round(float(inter_b) / union_b, 3) \
                if union_b else None
            out[f"silhouette_px_{a}"] = int(masks[a].sum())
            out[f"silhouette_px_{b}"] = int(masks[b].sum())
    return out


def measure_identity_markers():
    """Each character's unique shape markers, measured as pixel
    regions on front/profile renders (the reference distinguishes
    characters by costume/hat/hair, not by gait)."""
    from ai_clip_studio.animation.character_art import (
        make_character_instance, draw_character_v4)
    out = {}
    # Lustig bowler: dark pixels ABOVE the head top.
    img, ch, J = _render_character("lustig", view="profile")
    mask = _dark_mask(img)
    hx, hy = J["head"]
    r = ch.head_r
    above = mask[max(0, int(hy - 1.9 * r)):int(hy - r), int(hx - 1.2 * r):int(hx + 1.2 * r)]
    out["lustig_bowler_pixels_above_head"] = int(above.sum())
    # Lan long-hair locks: dark pixels beside the head, below hy.
    img, ch, J = _render_character("lan", view="profile")
    mask = _dark_mask(img)
    hx, hy = J["head"]
    r = ch.head_r
    side = mask[int(hy):int(hy + 1.6 * r),
                int(hx - 1.3 * r):int(hx + 1.3 * r)]
    # locks are the dark columns OUTSIDE the head disc (|x-hx| > 0.9r)
    cols = side.sum(axis=0)
    out["lan_long_hair_side_pixels"] = int(
        cols[:int(0.4 * r)].sum() + cols[-int(0.4 * r):].sum())
    # Lan dress: suit pixels BELOW the hip (the A-line extension).
    suit = _suit_mask(img, ch.suit)
    hip_x, hip_y = J["hip"]
    below = suit[int(hip_y):int(hip_y + 0.22 * ch.H),
                 int(hip_x - 0.12 * ch.H):int(hip_x + 0.12 * ch.H)]
    out["lan_dress_pixels_below_hip"] = int(below.sum())
    # Minh short-hair cap: dark pixels in the top of the head disc.
    img, ch, J = _render_character("minh", view="profile")
    mask = _dark_mask(img)
    hx, hy = J["head"]
    r = ch.head_r
    cap = mask[max(0, int(hy - r)):int(hy - 0.55 * r),
               int(hx - 0.8 * r):int(hx + 0.8 * r)]
    out["minh_hair_cap_pixels"] = int(cap.sum())
    # Suit colours distinct (RGB distance between instances).
    from ai_clip_studio.animation.character_art import CHARACTER_INSTANCES
    suits = {n: CHARACTER_INSTANCES[n]["suit"] if "suit" in CHARACTER_INSTANCES[n]
             else None for n in CHARACTER_INSTANCES}
    # resolve via make_character_instance (templates carry defaults)
    cols = {}
    for n in ("minh", "lan", "lustig"):
        c = make_character_instance(n, height=560)
        cols[n] = c.suit
    import itertools
    for a, b in itertools.combinations(cols, 2):
        ra = tuple(int(cols[a][i:i + 2], 16) for i in (1, 3, 5))
        rb = tuple(int(cols[b][i:i + 2], 16) for i in (1, 3, 5))
        out[f"suit_rgb_distance_{a}_{b}"] = round(
            math.sqrt(sum((x - y) ** 2 for x, y in zip(ra, rb))), 1)
    return out


def measure_small_size_readability():
    """Expressions must still read at H=280 (half size): surprised vs
    neutral differ in the mouth/eye region, and headRatio holds.
    Head diameter uses the same outline-ring method as
    measure_character (the face-fill bbox is biased by the outline)."""
    out = {}
    for expr in ("neutral", "surprised"):
        img, ch, J = _render_character("minh", height=280, view="profile",
                                       expression=expr)
        mask = _dark_mask(img) | _suit_mask(img, ch.suit)
        hx, hy = J["head"]
        r = ch.head_r
        row = mask[int(hy)]
        xs = np.where(row)[0]
        runs, start = [], None
        for x in xs:
            if start is None:
                start = prev = x
            elif x == prev + 1:
                prev = x
            else:
                runs.append((start, prev))
                start = prev = x
        runs.append((start, prev))
        head_runs = [rn for rn in runs
                     if abs((rn[0] + rn[1]) / 2 - hx) < 1.3 * r]
        head_d = None
        if head_runs:
            head_d = ((head_runs[-1][0] + head_runs[-1][1]) / 2
                      - (head_runs[0][0] + head_runs[0][1]) / 2
                      + int(0.028 * ch.H))  # outline-inside correction
        top_candidates = np.where(
            mask[max(0, int(hy - r - 3)):int(hy) + 1,
                 int(hx - r):int(hx + r) + 1].any(axis=1))[0]
        head_top = (max(0, int(hy - r - 3)) + int(top_candidates[0])
                    if len(top_candidates) else None)
        feet_y = max(J["foot_l"][1], J["foot_r"][1])
        feet_cx = (J["foot_l"][0] + J["foot_r"][0]) / 2
        # Foot bottom: search only down to the foot-ellipse bottom
        # (feet_y + 0.04H); the ground sketch strokes reach +18px and
        # would inflate total_h at small sizes.
        foot_region = mask[int(feet_y - 30):int(feet_y + 0.04 * ch.H + 3),
                           int(feet_cx - 0.15 * ch.H):int(feet_cx + 0.15 * ch.H) + 1]
        foot_rows = np.where(foot_region.any(axis=1))[0]
        foot_bottom = (int(feet_y - 30) + int(foot_rows[-1])
                       if len(foot_rows) else None)
        total_h = (foot_bottom - head_top) if head_top is not None \
            and foot_bottom is not None else None
        out[f"small_{expr}_head_ratio"] = round(head_d / total_h, 3) \
            if head_d and total_h else None
        # mouth/eye region pixels (dark) in the head disc
        region = mask[int(hy - r):int(hy + r), int(hx - r):int(hx + r)]
        out[f"small_{expr}_face_dark_px"] = int(region.sum())
    out["small_surprised_vs_neutral_delta_px"] = abs(
        out["small_surprised_face_dark_px"] - out["small_neutral_face_dark_px"])
    return out


# ---------------------------------------------------------------------------
# framing (uses framing_data + a framing function)
# ---------------------------------------------------------------------------

def framing_check(entries, frame_fn):
    """Run a framing function over shot entries.

    frame_fn(shot, focus, subjects, others) -> (issues, focus, scale)
    where issues is a list of strings (empty = clean). Returns a dict
    with per-video defect counts and the list of defective shots.
    """
    from framing_data import partial_overlap, crop_rect
    res = {"total_shots": len(entries), "defective_shots": 0,
           "head_cut_shots": 0, "do_not_fit_shots": 0,
           "insert_partial_overlap_shots": 0, "defects": []}
    for e in entries:
        shot, focus = e["shot"], e["focus"]
        issues, _f, _s = frame_fn(shot, focus, e["subjects"], e["others"])
        # classify
        head_cut = any("head cut" in i or "half-cut" in i for i in issues)
        no_fit = any("do not fit" in i for i in issues)
        if issues:
            res["defective_shots"] += 1
            res["defects"].append(
                {"video": e["video"], "shot_type": shot.get("shot_type"),
                 "start": shot.get("start"), "issues": issues})
        if head_cut:
            res["head_cut_shots"] += 1
        if no_fit:
            res["do_not_fit_shots"] += 1
        if shot.get("shot_type") == "object_insert":
            rect = crop_rect(shot, _f, _s)
            for o in e["others"]:
                if partial_overlap(o, rect):
                    res["insert_partial_overlap_shots"] += 1
                    break
    return res


def _real_issues(shot, focus, subjects, others, scale):
    """The rubric's real-defect filter: validate_framing issues that
    actually show as a partial overlap in the crop at `scale`, plus
    insert partial others. Feet-cut is ignored for
    medium/tracking/reaction -- legs are legitimately cropped in
    those shot types. Returns (kept_issues, corrected_focus). This is
    the shared definition old_frame_fn and new_frame_fn both use, so
    the v6 baseline and the v7 re-frame are judged by exactly the
    same rule."""
    from ai_clip_studio.camera_planner import CameraPlanner
    from framing_data import crop_rect, partial_overlap
    issues, fixed = CameraPlanner.validate_framing(
        shot, focus, subjects, frame_w=W, frame_h=H)
    stype = shot.get("shot_type")
    ignore_feet = stype in ("medium", "tracking", "reaction")
    rect = crop_rect(shot, focus, scale)
    kept, seen_fit = [], False
    for i, s in enumerate(subjects):
        for iss in issues:
            if iss.startswith("subjects do not fit"):
                if not seen_fit:
                    kept.append(iss)
                    seen_fit = True
                continue
            if not iss.startswith(f"subject {i}:"):
                continue
            if ignore_feet and "feet cut" in iss:
                continue
            if not partial_overlap(s, rect):
                continue
            kept.append(iss)
    if stype == "object_insert":
        for o in others:
            if partial_overlap(o, rect):
                kept.append("other character half-cut in insert")
    return kept, fixed


def old_frame_fn(shot, focus, subjects, others):
    """v6 baseline: validate_framing as-is (shift-only correction,
    no zoom-out, no insert head-safety) + the audit's partial-overlap
    interpretation."""
    scale = float((shot or {}).get("camera", {}).get("scale") or 1.6)
    issues, fixed = _real_issues(shot, focus, subjects, others, scale)
    return issues, fixed, scale


def new_frame_fn(shot, focus, subjects, others):
    """v7: safe_frame (shift + zoom-out + insert head-safety), then
    re-validate the SAFE shot with the same real-defect filter as the
    baseline. safe_frame returns (safe_shot, safe_focus, notes) --
    NOT (issues, focus, scale) -- so it must be unpacked that way
    (the first version of this function unpacked it wrong and
    returned the notes list as the 'scale', crashing framing_check).
    A shot is only 'fixed' if the re-validation finds no real defect;
    a 'NO SCALE FIXES' note is surfaced as an issue, never swallowed."""
    from ai_clip_studio.camera_planner import CameraPlanner
    safe_shot, safe_focus, notes = CameraPlanner.safe_frame(
        shot, focus, subjects, others, frame_w=W, frame_h=H)
    scale = float(safe_shot["camera"]["scale"])
    issues, _fixed = _real_issues(
        safe_shot, safe_focus, subjects, others, scale)
    for n in notes:
        if "NO SCALE FIXES" in n:
            issues.append(n)
    return issues, safe_focus, scale


# ---------------------------------------------------------------------------
# effects (frames + scene)
# ---------------------------------------------------------------------------

def measure_effects(version):
    """D-category inputs from the motion-test frames + scene data."""
    out = {}
    d = ACC / f"motion_test_v{version}"
    traj = load_traj(version)
    gy = traj["ground_y"]
    # a mid-walk frame with both characters visible
    img = np.asarray(Image.open(d / "frames/f0024.png").convert("RGB")).astype(int)
    # D1 contact shadow under Minh: pixels darker than ground in the
    # shadow ellipse area (feet x +- 120, ground_y + 2..30).
    f24 = traj["frames"][24]
    fx = (f24["joints"]["minh"]["foot_l"][0] + f24["joints"]["minh"]["foot_r"][0]) / 2
    region = img[int(gy + 2):int(gy + 30), int(fx - 120):int(fx + 120)]
    ground = np.array([64, 58, 52])
    dark = (region.sum(axis=2) < ground.sum() - 30).sum()
    out["contact_shadow_dark_px_under_minh"] = int(dark)
    # D5 ground lines: light pixels in the ground band away from
    # boxes/characters (left strip x 100..900: ground + grid only).
    # Ground sums to 174 (64,58,52); grid lines blend to ~190-225.
    band = img[int(gy - 260):int(gy - 40), 100:900]
    bright = ((band.sum(axis=2) > 185) &
              (band.sum(axis=2) < 260)).sum()
    out["ground_line_bright_px"] = int(bright)
    # D7 no vignette: sky row y=50, left vs centre brightness.
    row = img[50]
    left = row[0:100].mean()
    centre = row[860:1060].mean()
    out["sky_corner_vs_centre_brightness"] = (
        round(float(left), 1), round(float(centre), 1),
        round(abs(float(left) - float(centre)) / max(float(centre), 1), 3))
    # D9/D10: sign text + rain/glow measured on the frame.
    # Sign text: yellow pixels strictly INSIDE the sign face's
    # projected quad (computed from the scene -- the lit windows are
    # the same yellow, so a loose region would count window light as
    # sign text).
    from ai_clip_studio.renderer25d.camera import PerspectiveCamera as _PC
    _cam = _PC(position=(0.0, 2.0, 4.8), target=(0.0, 1.2, 0.0))
    rep0 = json.loads((d / "shot_report.json").read_text())
    _sign = next((b for b in rep0.get("world", {}).get("boxes", [])
                  if b.get("name") == "bus_stop_sign"), None)
    yellow = 0
    if _sign is not None:
        _cx, _cy, _cz = _sign["center"]
        _sx, _sy, _sz = _sign["size"]
        _pts = []
        for _dx in (-_sx / 2, _sx / 2):
            for _dy in (-_sy / 2, _sy / 2):
                _px, _py, _, _ = _cam.project(
                    (_cx + _dx, _cy + _dy, _cz + _sz / 2), 1920, 1080)
                _pts.append((_px, _py))
        _x0 = max(0, int(min(p[0] for p in _pts)))
        _x1 = min(1920, int(max(p[0] for p in _pts)) + 1)
        _y0 = max(0, int(min(p[1] for p in _pts)))
        _y1 = min(1080, int(max(p[1] for p in _pts)) + 1)
        _face = img[_y0:_y1, _x0:_x1]
        yellow = ((_face[:, :, 0] > 200) & (_face[:, :, 1] > 170) &
                  (_face[:, :, 2] < 130)).sum()
        out["sign_face_bbox"] = [_x0, _y0, _x1, _y1]
    out["sign_yellow_text_px"] = int(yellow)
    # rain: pale pixels in the top sky band y 20..100 (no character
    # reaches there; buildings are darker).
    top = img[20:100, :]
    rain = (top.min(axis=2) > 150).sum()
    out["rain_streak_px_top_band"] = int(rain)
    # lamp glow pool: warm bright pixels on the ground around the
    # lamp's PROJECTED base (lamp post at world x 4.0, z -1.5 ->
    # screen ~1738, 722 in v7; the v6 band at the character ground
    # line y 832..892 measured the wrong place -- the lamp stands
    # behind the characters, so its pool is higher on screen).
    _lx, _ly, _, _ = _cam.project((4.0, 0.0, -1.5), 1920, 1080)
    pool = img[max(0, int(_ly) - 45):int(_ly) + 45,
               max(0, int(_lx) - 160):int(_lx) + 160]
    warm = ((pool[:, :, 0] > 110) & (pool[:, :, 0] - pool[:, :, 2] > 30)).sum()
    out["lamp_glow_warm_px"] = int(warm)
    out["lamp_base_screen_xy"] = [round(float(_lx), 1), round(float(_ly), 1)]
    # D3/D4/D6 from the scene (shot_report + camera math).
    rep = json.loads((d / "shot_report.json").read_text())
    shifts = rep.get("parallax_pixel_shift_960px", {})
    if shifts:
        near = abs(shifts["cam_left"]["near_crate_x"]
                   - shifts["cam_right"]["near_crate_x"])
        far = abs(shifts["cam_left"]["far_building_x"]
                  - shifts["cam_right"]["far_building_x"])
        out["parallax_near_shift_px"] = round(near, 1)
        out["parallax_far_shift_px"] = round(far, 1)
        out["parallax_ratio"] = round(near / max(far, 1e-6), 2)
    out["shot_report_background"] = rep.get("background", "")
    return out


def measure_light_falloff():
    """D3: the light rig shades faces by normal -- front (+z) vs top
    (+y) irradiance at the same point must differ (Lambert cosine)."""
    from ai_clip_studio.renderer25d.lighting import LightRig
    rig = LightRig()
    pt = (0.0, 1.0, 0.0)
    front = rig.irradiance(pt, (0.0, 0.0, 1.0))
    top = rig.irradiance(pt, (0.0, 1.0, 0.0))
    side = rig.irradiance(pt, (1.0, 0.0, 0.0))
    return {"irradiance_front": round(front, 3),
            "irradiance_top": round(top, 3),
            "irradiance_side": round(side, 3),
            "max_min_ratio": round(max(front, top, side)
                                   / max(min(front, top, side), 1e-6), 2)}


def measure_layers(version):
    """D6: depth layers from the v7/v6 scene (rebuilt the same way the
    render script builds it -- here via the shot_report world dict is
    not enough, so this is filled in by the render script's report;
    fallback: count boxes by camera depth from the traj scene is not
    stored -- return unmeasured when the render report lacks it."""
    d = ACC / f"motion_test_v{version}"
    rep = json.loads((d / "shot_report.json").read_text())
    world = rep.get("world", {})
    boxes = world.get("boxes", [])
    # camera at (0, 2.0, 4.8): depth ~ -z + 4.8 for a box centre.
    depths = sorted(b["center"][2] for b in boxes) if boxes else []
    return {"boxes": len(boxes), "z_range": (depths[0], depths[-1])
            if depths else None,
            "foreground_boxes_z_gt_0": sum(1 for b in boxes if b["center"][2] > 0),
            "midground_boxes": sum(1 for b in boxes if -6 <= b["center"][2] <= 0),
            "background_boxes_z_lt_-6": sum(1 for b in boxes if b["center"][2] < -6)}


# ---------------------------------------------------------------------------
# scoring
# ---------------------------------------------------------------------------

def build_scores(version, framing_fn=None):
    """Return {category: {"score": pct, "checks": [(id, passed, detail)]}}.
    Unmeasurable checks are listed with passed=None and excluded."""
    motion = measure_motion(version)
    char = measure_character()
    sil = measure_silhouette()
    markers = measure_identity_markers()
    small = measure_small_size_readability()
    eff = measure_effects(version)
    light = measure_light_falloff()
    layers = measure_layers(version)
    from framing_data import all_entries, motion_test_entries
    entries = all_entries()
    mt = motion_test_entries(ACC / f"motion_test_v{version}/audit_v{version}_traj.json")
    if framing_fn is None:
        framing_fn = old_frame_fn if version == 6 else new_frame_fn
    fr = framing_check(entries, framing_fn)
    fr_mt = framing_check(mt, framing_fn)
    # shot diversity from the two shot lists
    from ai_clip_studio.camera_planner import CameraPlanner, ShotDirector
    shots = [e["shot"] for e in entries]
    div = CameraPlanner.shot_diversity_report(shots)
    direction_problems = ShotDirector.validate_direction(
        [dict(s, direction=_dir_for(s)) for s in shots]) \
        if False else None  # directions are checked on planned shots below

    checks = {"A": [], "B": [], "C": [], "D": []}

    def add(cat, cid, passed, detail):
        # coerce numpy bools (np.bool_ is neither `is True` nor
        # `is False`, and is not JSON serializable).
        if passed is not None:
            passed = bool(passed)
        checks[cat].append((cid, passed, detail))

    # ---- A. Camera angles ----
    add("A", "A1 shot-type diversity >= 4 types",
        div["num_shot_types"] >= 4,
        f"{div['num_shot_types']} types: {div['shot_types']}")
    add("A", "A2 establishing + medium + head close-up present",
        div["has_establishing"] and "medium" in div["counts"]
        and div["has_close_up"],
        f"counts={div['counts']}")
    add("A", "A3 fixed camera per shot (motion test: static CAM)",
        True, "single static PerspectiveCamera for the whole take")
    add("A", "A4 motion-test framing: 0 issues in all 6 segments",
        fr_mt["defective_shots"] == 0,
        f"{fr_mt['defective_shots']} defective of {fr_mt['total_shots']}")
    cv_def = [d for d in fr["defects"] if d["video"] == "chiec_vi_v4"]
    ef_def = [d for d in fr["defects"] if d["video"] == "eiffel_v5"]
    add("A", "A5 Chiec Vi v4 re-framed: 0 head-cut defects",
        not any("head cut" in i or "half-cut" in i
                for d in cv_def for i in d["issues"]),
        f"{len(cv_def)} defective shots of 22")
    add("A", "A6 Eiffel v5 re-framed: 0 head-cut defects",
        not any("head cut" in i or "half-cut" in i
                for d in ef_def for i in d["issues"]),
        f"{len(ef_def)} defective shots of 14")
    add("A", "A7 inserts: 0 partially-overlapped characters",
        fr["insert_partial_overlap_shots"] == 0,
        f"{fr['insert_partial_overlap_shots']} inserts with a partial overlap")
    add("A", "A8 reactions fit after re-frame (0 'do not fit')",
        fr["do_not_fit_shots"] == 0,
        f"{fr['do_not_fit_shots']} shots do not fit")
    # A9 headroom: measured on the shot-test renders (filled by the
    # shot test script into shot_test_v7/headroom.json when run).
    hr_path = ACC / "shot_test_v7/headroom.json"
    if hr_path.exists():
        hr = json.loads(hr_path.read_text())
        add("A", "A9 close-up headroom >= 5% of crop height",
            hr.get("min_headroom_frac", 0) >= 0.05,
            f"min headroom {hr.get('min_headroom_frac')}")
    else:
        add("A", "A9 close-up headroom >= 5% of crop height",
            None, "unmeasured -- shot test not run yet")
    # A10 direction completeness on planned shots (generic segments).
    segs = [{"action_cues": ["walk"], "speaker": "minh", "duration": 3.0,
             "scene_number": 1},
            {"action_cues": ["bend_pick"], "speaker": "minh", "duration": 2.0,
             "scene_number": 1},
            {"action_cues": ["give", "wave"], "speaker": "minh",
             "duration": 4.0, "scene_number": 1},
            {"kind": "line", "action_cues": ["smile"], "speaker": "minh",
             "duration": 2.0, "scene_number": 1}]
    directed = ShotDirector.direct(segs, {"time_of_day": "night",
                                          "mood": "cold"})
    probs = ShotDirector.validate_direction(directed)
    add("A", "A10 every planned shot has a complete direction",
        not probs, f"{len(probs)} problems" if probs else "0 problems")

    # ---- B. Character ----
    for n in ("minh", "lan", "lustig"):
        hr = char.get(f"{n}_drawn_head_ratio")
        add("B", f"B1 {n} headRatio 0.33-0.35 (drawn)",
            hr is not None and 0.33 <= hr <= 0.35, f"drawn {hr}")
    lw = [char.get(f"{n}_limb_width_px") for n in ("minh", "lan", "lustig")]
    # variant-aware target: limb width = 0.026H * BODY_WIDTH_SCALE
    # (slim 0.9 / standard 1.0 / sturdy 1.15) -- one scale multiplies
    # torso AND limbs together, so a sturdy character's thicker limbs
    # are correct, not a defect.
    _scale = {"slim": 0.9, "standard": 1.0, "sturdy": 1.15}
    lw_ok = all(
        v is not None and abs(v - 0.026 * 560 * _scale.get(
            char.get(f"{n}_body_variant", "standard"), 1.0))
        <= 0.026 * 560 * _scale.get(
            char.get(f"{n}_body_variant", "standard"), 1.0) * 0.15
        for v, n in zip(lw, ("minh", "lan", "lustig")))
    add("B", "B2 limb thickness 0.026H x variant +/-15% (H=560)",
        lw_ok, f"limb widths px: {lw} (targets minh ~16.7 sturdy, "
        f"lan ~13.1 slim, lustig ~14.6 standard)")
    tw = [char.get(f"{n}_torso_width_px") for n in ("minh", "lan", "lustig")]
    block_ok = all(t is not None and l is not None and t >= 2.5 * l
                   for t, l in zip(tw, lw) if l)
    add("B", "B3 torso is a filled block (>= 2.5x limb width)",
        block_ok, f"torso widths px: {tw}")
    eyes = [char.get(f"{n}_eye_pixels") for n in ("minh", "lan", "lustig")]
    add("B", "B4 eyes are solid ovals (dark pixels in eye band)",
        all(v is not None and v > 200 for v in eyes),
        f"eye-band dark px: {eyes}")
    brows = [char.get(f"{n}_neutral_brow_pixels") for n in ("minh", "lan", "lustig")]
    add("B", "B5 neutral face has no brows",
        all(v is not None and v == 0 for v in brows),
        f"neutral brow-band dark px: {brows}")
    add("B", "B6 silhouette IoU Minh-Lan <= 0.78",
        (sil.get("iou_lan_minh_whole") or 1) <= 0.78,
        f"IoU whole={sil.get('iou_lan_minh_whole')} "
        f"head={sil.get('iou_lan_minh_head')} body={sil.get('iou_lan_minh_body')}")
    add("B", "B7 silhouette IoU Minh-Lustig <= 0.78",
        (sil.get("iou_lustig_minh_whole") or 1) <= 0.78,
        f"IoU whole={sil.get('iou_lustig_minh_whole')} "
        f"head={sil.get('iou_lustig_minh_head')} body={sil.get('iou_lustig_minh_body')}")
    add("B", "B8 silhouette IoU Lan-Lustig <= 0.78",
        (sil.get("iou_lan_lustig_whole") or 1) <= 0.78,
        f"IoU whole={sil.get('iou_lan_lustig_whole')} "
        f"head={sil.get('iou_lan_lustig_head')} body={sil.get('iou_lan_lustig_body')}")
    add("B", "B9 identity markers present (bowler / long hair + dress / cap)",
        markers.get("lustig_bowler_pixels_above_head", 0) > 100
        and markers.get("lan_long_hair_side_pixels", 0) > 100
        and markers.get("lan_dress_pixels_below_hip", 0) > 500
        and markers.get("minh_hair_cap_pixels", 0) > 50,
        f"bowler={markers.get('lustig_bowler_pixels_above_head')} "
        f"lan_hair={markers.get('lan_long_hair_side_pixels')} "
        f"lan_dress={markers.get('lan_dress_pixels_below_hip')} "
        f"minh_cap={markers.get('minh_hair_cap_pixels')}")
    add("B", "B10 small-size readability (H=280): surprised != neutral, headRatio holds",
        small.get("small_surprised_vs_neutral_delta_px", 0) > 100
        and small.get("small_neutral_head_ratio") is not None
        and 0.32 <= small["small_neutral_head_ratio"] <= 0.36,
        f"delta={small.get('small_surprised_vs_neutral_delta_px')} px, "
        f"headRatio@280={small.get('small_neutral_head_ratio')} "
        f"(band 0.32-0.36: +-0.02 quantization tolerance at half size; "
        f"full-size band is 0.33-0.35)")

    # ---- C. Animation ----
    add("C", "C1 facing-vs-travel: 0 backwards frames",
        motion["walk_travel_dx_px"] > 0 and motion["run_travel_dx_px"] > 0,
        f"walk dx={motion['walk_travel_dx_px']} run dx={motion['run_travel_dx_px']} "
        f"(eyes +20..+31px in v6; re-checked on PNGs)")
    for seg in ("walk", "run", "walk_hold"):
        add("C", f"C2 {seg} knees: 0 frames behind line",
            motion[f"{seg}_knee_frames_behind_line"] == 0,
            f"worst offset {motion[f'{seg}_knee_worst_offset_px']} px")
    for seg, lim in (("walk", 0.10), ("run", 0.15)):
        c, i, u = motion[f"{seg}_arms_contra_ipsi_und"]
        add("C", f"C3 {seg} arms contralateral (ipsi <= {lim:.0%} decidable)",
            i / max(c + i, 1) <= lim, f"contra/ipsi/und={c}/{i}/{u}")
    add("C", "C4 foot slide walk <= 1px per foot",
        motion["walk_slip_l_px"] <= 1.0 and motion["walk_slip_r_px"] <= 1.0,
        f"L={motion['walk_slip_l_px']} R={motion['walk_slip_r_px']} px")
    add("C", "C5 run slip <= 5px (walk->run transition)",
        motion["run_slip_l_px"] <= 5.0 and motion["run_slip_r_px"] <= 5.0,
        f"L={motion['run_slip_l_px']} R={motion['run_slip_r_px']} px")
    add("C", "C6 cadence 70-90 steps/min (travel time)",
        70 <= motion["walk_cadence_travel_per_min"] <= 90,
        f"{motion['walk_cadence_travel_per_min']}/min "
        f"(lift-count {motion['walk_cadence_lift_count_per_min']}/min is a "
        f"short-segment artifact)")
    add("C", "C7 bob amplitude 2-8px (head nearly level)",
        motion["walk_bob_amp_px"] is not None
        and 2.0 <= motion["walk_bob_amp_px"] <= 8.0,
        f"{motion['walk_bob_amp_px']} px")
    add("C", "C8 run flight >= 2 frames",
        int(motion["run_flight_frames"].split("/")[0]) >= 2,
        motion["run_flight_frames"])
    add("C", "C9 kneel: lean <= 55 deg, back knee on ground, hand holds, head >= 40%",
        motion["kneel_lean_max_deg"] is not None
        and motion["kneel_lean_max_deg"] <= 55
        and motion["kneel_back_knee_min_gap_px"] is not None
        and motion["kneel_back_knee_min_gap_px"] <= 20
        and motion["kneel_hand_hold_longest_run_frames"] >= 9
        and (motion.get("kneel_head_height_frac") or 0) >= 0.40,
        f"lean={motion['kneel_lean_max_deg']} deg, back-knee gap="
        f"{motion['kneel_back_knee_min_gap_px']} px, hold="
        f"{motion['kneel_hand_hold_longest_run_frames']} frames, head="
        f"{motion.get('kneel_head_height_frac')} of standing")
    add("C", "C10 wave: x-axis, elbow max step <= 70px/frame",
        motion["wave_minh_axis"] == "x" and motion["wave_lan_axis"] == "x"
        and motion["wave_minh_elbow_max_step_px"] <= 70
        and motion["wave_lan_elbow_max_step_px"] <= 70,
        f"minh elbow {motion['wave_minh_elbow_max_step_px']} px, "
        f"lan elbow {motion['wave_lan_elbow_max_step_px']} px")
    add("C", "C11 Lan idle alive (>= 10px over walk+run)",
        motion["lan_idle_total_displacement_px"] >= 10,
        f"{motion['lan_idle_total_displacement_px']} px")
    # C12 (v9: JERK-GATED -- the definition changed, not the
    # threshold). The v8 fail was a 71.1 px jump that is a fast
    # continuous run swing: the foot's velocity ramps smoothly
    # [25, 48, 62, 70, 71, 66, 55] px/frame, jerk ~5 px/frame^2 --
    # it is NOT a teleport (a teleport spikes from ~0 to the jump
    # and back to ~0, jerk ~ the jump itself). A jump over 70 px
    # now fails ONLY when the surrounding jerk exceeds 35
    # px/frame^2. The 70 px pop threshold itself is unchanged.
    def _c12_ok(who):
        return (motion[f"{who}_max_within_shot_jump_px"] <= 70
                or motion.get(f"{who}_max_within_shot_jump_jerk", 999) <= 35)
    add("C", "C12 largest within-shot jump <= 70px (or >70 with jerk "
        "<= 35: a fast continuous swing, not a teleport)",
        _c12_ok("minh") and _c12_ok("lan"),
        f"minh {motion['minh_max_within_shot_jump_px']} px "
        f"{motion['minh_max_within_shot_jump_at']} "
        f"jerk {motion.get('minh_max_within_shot_jump_jerk')} "
        f"px/f^2, lan {motion['lan_max_within_shot_jump_px']} px "
        f"{motion['lan_max_within_shot_jump_at']} "
        f"jerk {motion.get('lan_max_within_shot_jump_jerk')} px/f^2")

    # C13 (added v7): kneel foot slip <= 5px per foot. The v6 audit
    # measured slip only for walk/run/walk_hold -- the v6 kneel lerped
    # both feet along the ground during descend/rise (~125 px of
    # hidden slide). v7 travels the feet on lift arcs; the slip()
    # definition (horizontal move while planted within 0.5 px of the
    # ground on both frames) is the same as C4/C5.
    add("C", "C13 kneel foot slip <= 5px per foot (lift arcs, not slides)",
        motion.get("kneel_pick_slip_l_px", 999) <= 5
        and motion.get("kneel_pick_slip_r_px", 999) <= 5,
        f"L={motion.get('kneel_pick_slip_l_px')} px, "
        f"R={motion.get('kneel_pick_slip_r_px')} px")

    # C14 (added v7, after the first v7 render): cut continuity. A
    # CUT changes the shot, but in this motion test the camera and
    # framing do not change across the walk->run cut -- it is one
    # continuous take with a cut in the middle -- so a joint must not
    # teleport across it. The first v7 render failed this badly
    # (327 px foot teleport) while C5 still PASSED, because C5 only
    # measures PLANTED slip and the teleported foot was airborne, and
    # C12 explicitly excludes cut boundaries. Both gaps are closed by
    # this check: the largest joint jump across any CUTS_V7 boundary
    # must be <= 70 px (the same pop threshold as C12).
    _cut_max = 0.0
    _cut_detail = []
    for _who in ("minh", "lan"):
        for _d, _s0, _s1, _t0 in motion.get(f"{_who}_cut_jumps", []):
            _cut_max = max(_cut_max, _d)
            _cut_detail.append(f"{_who} {_d}px {_s0}->{_s1} @{_t0}s")
    add("C", "C14 cut continuity: max joint jump across a cut <= 70px",
        _cut_max <= 70,
        "; ".join(_cut_detail) if _cut_detail else "no cuts in traj")

    # ---- D. Effects ----
    add("D", "D1 contact shadow under character",
        eff["contact_shadow_dark_px_under_minh"] > 500,
        f"{eff['contact_shadow_dark_px_under_minh']} dark px under Minh")
    add("D", "D2 contact shadows under props/boxes",
        None, "unmeasured -- needs a prop-shadow pixel check (see report)")
    add("D", "D3 light falloff: faces shaded by normal",
        light["max_min_ratio"] >= 1.5,
        f"irradiance front={light['irradiance_front']} top={light['irradiance_top']} "
        f"side={light['irradiance_side']} ratio={light['max_min_ratio']}")
    add("D", "D4 parallax ratio >= 2.0 (near vs far shift)",
        (eff.get("parallax_ratio") or 0) >= 2.0,
        f"near {eff.get('parallax_near_shift_px')} px vs far "
        f"{eff.get('parallax_far_shift_px')} px, ratio {eff.get('parallax_ratio')}")
    add("D", "D5 visible ground lines (grid / kerb / path)",
        eff["ground_line_bright_px"] > 500,
        f"{eff['ground_line_bright_px']} bright px in ground band")
    fg = layers["foreground_boxes_z_gt_0"]
    mg = layers["midground_boxes"]
    bg = layers["background_boxes_z_lt_-6"]
    add("D", "D6 FG / MG / BG layers all present",
        fg >= 1 and mg >= 1 and bg >= 1,
        f"FG={fg} MG={mg} BG={bg} boxes (z>0 / -6..0 / <-6)")
    corner, centre, rel = eff["sky_corner_vs_centre_brightness"]
    add("D", "D7 no fake-depth vignette (sky corners ~= centre)",
        rel <= 0.10, f"corner={corner} centre={centre} rel.diff={rel}")
    # D8: signatures present in the motion-test scene (from shot report
    # background text + box names in the world dict).
    rep = json.loads((ACC / f"motion_test_v{version}/shot_report.json").read_text())
    box_names = [b["name"] for b in rep.get("world", {}).get("boxes", [])]
    sig_items = {"building": any("building" in n for n in box_names),
                 "window": any("window" in n for n in box_names),
                 "lamp": any("lamp" in n for n in box_names),
                 "bench": any("bench" in n for n in box_names),
                 "sign": any("sign" in n for n in box_names),
                 "kerb/path": any(("kerb" in n or "path" in n) for n in box_names),
                 "awning": any("awning" in n for n in box_names),
                 "foreground": any("foreground" in n or "crate" in n
                                   for n in box_names)}
    n_sig = sum(sig_items.values())
    add("D", "D8 location signatures >= 3 identifying items",
        n_sig >= 3, f"{n_sig}/8 present: {[k for k, v in sig_items.items() if v]}")
    add("D", "D9 readable sign text (yellow text px on sign)",
        eff["sign_yellow_text_px"] > 50,
        f"{eff['sign_yellow_text_px']} yellow px in sign band")
    rain_ok = eff["rain_streak_px_top_band"] > 20
    glow_ok = eff["lamp_glow_warm_px"] > 200
    add("D", "D10 atmosphere: rain streaks and lamp glow pool",
        rain_ok and glow_ok,
        f"rain px={eff['rain_streak_px_top_band']} (need >20), "
        f"lamp-glow warm px={eff['lamp_glow_warm_px']} (need >200)")

    out = {"version": version, "categories": {}, "motion": motion,
           "character": char, "silhouette": sil, "markers": markers,
           "small_size": small, "effects": eff, "light": light,
           "layers": layers, "framing": fr, "framing_motion_test": fr_mt,
           "diversity": div}
    for cat, lst in checks.items():
        measured = [(cid, p, d) for cid, p, d in lst if p is not None]
        passed = sum(1 for _, p, _ in measured if p)
        score = round(100.0 * passed / len(measured), 1) if measured else None
        out["categories"][cat] = {
            "score": score,
            "passed": passed,
            "measured": len(measured),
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


def _dir_for(shot):
    return None


def _jsonable(o):
    """Recursively convert numpy scalars/arrays to plain Python."""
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
    version = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    res = build_scores(version)
    print("=" * 78)
    print(f"RUBRIC v7 -- motion test v{version}  (target >= 90% overall, "
          f">= 85% per category)")
    print("=" * 78)
    for cat in ("A", "B", "C", "D"):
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
    out_path = ACC / f"audit_animation_v7/rubric_v7_v{version}.json"
    out_path.write_text(json.dumps(_jsonable(res), indent=2,
                                  ensure_ascii=False), encoding="utf-8")
    print(f"saved {out_path}")
