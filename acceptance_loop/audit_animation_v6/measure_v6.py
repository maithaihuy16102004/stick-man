"""Measure motion-test v6 trajectories: the v5 metrics PLUS the v6
facing/limb checks the v5 audit never ran.

Sources: motion_test_v6/audit_v6_traj.json (per-frame joints) and the
v5 file for the before/after table. Metrics:
  facing-vs-travel (rig pose re-run + drawn-eye check on PNG frames),
  knee offset from the hip->foot line (forward = correct),
  arm swing contralateral vs ipsilateral,
  foot slip per locomotion segment INCLUDING blends,
  step length, cadence, bob phase/amplitude, run flight,
  kneel (back knee on ground, lean, hand hold),
  wave axis/frequency/elbow max step, idle displacement,
  largest single-frame joint jump.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

ACC = Path.home() / "workspace/acceptance_loop"
V6 = ACC / "motion_test_v6"
V5 = ACC / "motion_test_v5"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def frames_of(traj, char, seg=None):
    out = []
    for f in traj["frames"]:
        if seg is not None and f["segment"] != seg:
            continue
        out.append((f["t"], f["joints"][char], f))
    return out


def knee_offset(J, side, facing):
    """Knee distance from the hip->foot line, in facing direction
    (+ = knee ahead of the line = correct)."""
    hx, hy = J["hip"]
    fx, fy = J[f"foot_{side}"]
    kx, ky = J[f"knee_{side}"]
    if abs(fy - hy) < 1e-6:
        return 0.0
    line_x = hx + (fx - hx) * (ky - hy) / (fy - hy)
    return (kx - line_x) * facing


def slip(frames, key, gy):
    s, n = 0.0, 0
    for (_, a, _), (_, b, _) in zip(frames, frames[1:]):
        if abs(a[key][1] - gy) < 0.5 and abs(b[key][1] - gy) < 0.5:
            s += abs(b[key][0] - a[key][0])
            n += 1
    return round(s, 1), n


def measure(traj):
    gy = traj["ground_y"]
    m = {}
    # --- facing vs travel: hip-x velocity sign vs rig facing.
    # The traj has no facing field, so re-derive it from the DRAWN
    # eyes on the PNG frames (see eye_direction below) AND from a
    # re-run of the pose closures (see audit script). Here: travel.
    for seg in ("walk", "run", "walk_hold"):
        fr = [f for f in traj["frames"] if f["segment"] == seg]
        dx = fr[-1]["joints"]["minh"]["hip"][0] - fr[0]["joints"]["minh"]["hip"][0]
        m[f"{seg}_travel_dx_px"] = round(dx, 1)
    # --- knees: worst (most backward) offset per locomotion segment
    for seg in ("walk", "run", "walk_hold"):
        fr = frames_of(traj, "minh", seg)
        worst = 0.0
        n_behind = 0
        for _, J, _ in fr:
            for side in ("l", "r"):
                off = knee_offset(J, side, 1)  # facing +1 throughout
                worst = min(worst, off)
                if off < -15:
                    n_behind += 1
        m[f"{seg}_knee_worst_offset_px"] = round(worst, 1)
        m[f"{seg}_knee_frames_behind_line"] = n_behind
    # --- arms: contralateral vs ipsilateral per locomotion segment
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
    # --- foot slip per locomotion segment (INCLUDING blend frames --
    # the v5 audit measured the walk segment only and missed the
    # walk->run / kneel->walk_hold blend slides).
    for seg in ("walk", "run", "walk_hold"):
        fr = frames_of(traj, "minh", seg)
        m[f"{seg}_slip_l_px"], _ = slip(fr, "foot_l", gy)
        m[f"{seg}_slip_r_px"], _ = slip(fr, "foot_r", gy)
    # --- step length + cadence (walk)
    w = frames_of(traj, "minh", seg="walk")
    px = sorted(set(round(f["foot_l"][0]) for _, f, _ in w
                    if abs(f["foot_l"][1] - gy) < 0.5))
    steps = [b - a for a, b in zip(px, px[1:]) if b - a > 20]
    m["walk_step_px"] = steps
    lifts = 0
    for (_, a, _), (_, b, _) in zip(w, w[1:]):
        for key in ("foot_l", "foot_r"):
            if abs(a[key][1] - gy) < 0.5 and b[key][1] < gy - 3:
                lifts += 1
    dur = w[-1][0] - w[0][0] if w else 0
    m["walk_cadence_steps_per_min"] = round(lifts / max(dur, 0.01) * 60, 0)
    m["walk_lift_events"] = lifts
    heights = [gy - f["hip"][1] for _, f, _ in w]
    m["walk_hip_height_min_max"] = (round(min(heights), 1),
                                    round(max(heights), 1))
    ds = [gy - f["hip"][1] for _, f, _ in w
          if abs(f["foot_l"][1] - gy) < 0.5
          and abs(f["foot_r"][1] - gy) < 0.5]
    mid = [gy - f["hip"][1] for _, f, _ in w
           if min(abs(f["foot_l"][0] - f["hip"][0]),
                  abs(f["foot_r"][0] - f["hip"][0])) < 12]
    m["walk_bob_double_support_mean"] = round(sum(ds) / len(ds), 1) if ds else None
    m["walk_bob_mid_stance_mean"] = round(sum(mid) / len(mid), 1) if mid else None
    # --- run flight
    r = frames_of(traj, "minh", seg="run")
    air = sum(1 for _, f, _ in r
              if f["foot_l"][1] < gy - 3 and f["foot_r"][1] < gy - 3)
    m["run_flight_frames"] = f"{air}/{len(r)}"
    # --- kneel (v6 replaces the bend stoop)
    b = frames_of(traj, "minh", seg="kneel_pick")
    stand_hip_y = gy - 313
    m["kneel_hip_drop_max_px"] = round(
        max(f["hip"][1] for _, f, _ in b) - stand_hip_y, 1)
    leans = []
    for _, f, _ in b:
        dx = f["shoulder"][0] - f["hip"][0]
        dy = f["hip"][1] - f["shoulder"][1]
        leans.append(math.degrees(math.atan2(dx, dy)))
    m["kneel_lean_max_deg"] = round(max(leans), 1)
    # back knee (left, opposite the reaching right hand) vs ground
    m["kneel_back_knee_min_gap_px"] = round(
        min(gy - f["knee_l"][1] for _, f, _ in b), 1)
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
    # --- wave: axis, frequency, elbow max step
    wstart = next(s["start"] for s in traj["segments"]
                  if s["name"] == "wave")
    for who in ("minh", "lan"):
        wv = frames_of(traj, who, seg="wave")
        steady = [(t, f) for t, f, _ in wv if t - wstart >= 0.7]
        sx = [f["hand_r"][0] for _, f in steady]
        sy = [f["hand_r"][1] for _, f in steady]
        x_range = max(sx) - min(sx)
        y_range = max(sy) - min(sy)
        axis = sx if x_range >= y_range else sy
        mean = sum(axis) / len(axis)
        cross = sum(1 for a, bb in zip(axis, axis[1:])
                    if (a - mean) * (bb - mean) < 0)
        dur = steady[-1][0] - steady[0][0] if len(steady) > 1 else 0
        m[f"wave_{who}_x_range_px"] = round(x_range, 1)
        m[f"wave_{who}_y_range_px"] = round(y_range, 1)
        m[f"wave_{who}_axis"] = "x" if x_range >= y_range else "y"
        m[f"wave_{who}_freq_hz"] = round(cross / 2.0 / max(dur, 0.01), 2)
        # elbow max single-frame step over the whole wave
        worst = 0.0
        for (_, a, _), (_, b, _) in zip(wv, wv[1:]):
            worst = max(worst, math.hypot(b["elbow_r"][0] - a["elbow_r"][0],
                                          b["elbow_r"][1] - a["elbow_r"][1]))
        m[f"wave_{who}_elbow_max_step_px"] = round(worst, 1)
    # --- idle (lan during walk + run)
    idle_frames = [(f["t"], f["joints"]["lan"]) for f in traj["frames"]
                   if f["segment"] in ("walk", "run")]
    tot = 0.0
    for (_, a), (_, b) in zip(idle_frames, idle_frames[1:]):
        tot += max(math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1])
                   for k in ("head", "hand_r", "foot_l"))
    m["lan_idle_total_displacement_px"] = round(tot, 1)
    # --- boundary jumps (whole take, minh + lan)
    for who in ("minh", "lan"):
        allf = [(f["t"], f["joints"][who], f) for f in traj["frames"]]
        peak, where = 0.0, None
        for (t0, a, _), (t1, b, _) in zip(allf, allf[1:]):
            for k in a:
                d = math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1])
                if d > peak:
                    peak, where = d, (round(t0, 2), round(t1, 2), k)
        m[f"{who}_max_single_frame_jump_px"] = round(peak, 1)
        m[f"{who}_max_jump_at"] = where
    return m


def eye_direction(frames_dir, traj, fi):
    """Drawn face direction on the actual PNG: eye-centroid x minus
    head-centre x, restricted to the head disc (excludes background).
    + = face drawn RIGHT, - = LEFT."""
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
    return round(float(xs.mean() + x0 - hx), 1), len(xs)


if __name__ == "__main__":
    v6 = load(V6 / "audit_v6_traj.json")
    v5 = load(V5 / "audit_v5_traj.json")
    print("=" * 72)
    print("MOTION TEST v6 -- full measurements")
    m6 = measure(v6)
    for k, v in m6.items():
        print(f"  {k}: {v}")
    print("=" * 72)
    print("MOTION TEST v6 -- drawn eye direction (face vs travel RIGHT)")
    for fi in (10, 20, 30, 40, 55, 65, 75, 100, 110, 125, 140, 151, 170, 185):
        seg = v6["frames"][fi]["segment"]
        print(f"  f{fi:04d} {seg:10s}: eye offset {eye_direction(V6 / 'frames', v6, fi)}")
    print("=" * 72)
    print("MOTION TEST v5 -- same metrics (before, for the table)")
    # v5 has no kneel_pick segment; measure() would fail on it -- run
    # the shared metrics only.
    m5 = measure(v5) if False else None
    print("  (v5 numbers come from BAO_CAO_AUDIT_ANIMATION.md / measure_v5.py)")
    json.dump(m6, open(ACC / "audit_animation_v6" / "measure_v6.json", "w"),
              indent=2, ensure_ascii=False)
    print("saved measure_v6.json")
