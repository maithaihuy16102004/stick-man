"""Measure motion-test trajectories with the SAME metrics the v4 audit
used, for the before/after table in BAO_CAO_AUDIT_ANIMATION.md.

v4 source: ~/workspace/acceptance_loop/audit_animation/audit_v4_traj.json
  {"ground_y", "char_h", "wallet": [x, y],
   "traj": [{"fi", "t", "seg", "minh": {...}, "lan": {...}}]}
v5 source: ~/workspace/acceptance_loop/motion_test_v5/audit_v5_traj.json
  {"ground_y", "char_h", "fps", "segments": [...],
   "frames": [{"fi", "t", "segment", "joints": {...}, "wallet": [...]}]}

Metrics: foot slip while planted, step length, cadence, bob phase +
amplitude, run flight frames, bend hip drop / lean / hand-hold,
handover hand convergence, wave axis + frequency, idle displacement,
segment-boundary single-frame joint jumps.
"""
import json
import math
from pathlib import Path

ACC = Path.home() / "workspace/acceptance_loop"

# v4 segment table (the v4 traj file carries no segment list).
V4_SEGMENTS = [("walk", 0.0, 1.8), ("run", 1.8, 2.8),
               ("bend_pick", 2.8, 4.2), ("walk_hold", 4.2, 5.6),
               ("handover", 5.6, 6.8), ("wave", 6.8, 8.0)]


def normalize(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    gy = raw["ground_y"]
    if "frames" in raw:  # v5 format
        segs = [(s["name"], s["start"], s["end"])
                for s in raw["segments"]]
        frames = []
        for f in raw["frames"]:
            frames.append({"t": f["t"], "segment": f["segment"],
                           "joints": f["joints"],
                           "wallet": f.get("wallet")})
        wallet = None
    else:  # v4 format
        segs = V4_SEGMENTS
        frames = []
        for f in raw["traj"]:
            frames.append({"t": f["t"], "segment": f["seg"],
                           "joints": {"minh": f["minh"], "lan": f["lan"]},
                           "wallet": raw["wallet"]})
        wallet = raw["wallet"]
    return {"ground_y": gy, "segments": segs, "frames": frames,
            "static_wallet": wallet}


def seg_start(traj, name):
    return next(s for s in traj["segments"] if s[0] == name)[1]


def frames_of(traj, char, seg=None):
    out = []
    for f in traj["frames"]:
        if seg is not None and f["segment"] != seg:
            continue
        out.append((f["t"], f["joints"][char], f))
    return out


def slip(frames, key, gy):
    s, n = 0.0, 0
    for (_, a, _), (_, b, _) in zip(frames, frames[1:]):
        if abs(a[key][1] - gy) < 0.5 and abs(b[key][1] - gy) < 0.5:
            s += abs(b[key][0] - a[key][0])
            n += 1
    return round(s, 1), n


def planted_xs(frames, key, gy):
    return sorted(set(round(f[key][0]) for _, f, _ in frames
                      if abs(f[key][1] - gy) < 0.5))


def max_joint_jump(frames):
    peak, where = 0.0, None
    for (t0, a, _), (t1, b, _) in zip(frames, frames[1:]):
        for k in a:
            d = math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1])
            if d > peak:
                peak, where = d, (round(t0, 2), round(t1, 2), k)
    return round(peak, 1), where


def measure(traj):
    gy = traj["ground_y"]
    m = {}
    # --- walk (minh) ---
    w = frames_of(traj, "minh", seg="walk")
    m["walk_slip_l_px"] = slip(w, "foot_l", gy)[0]
    m["walk_slip_r_px"] = slip(w, "foot_r", gy)[0]
    px = planted_xs(w, "foot_l", gy)
    steps = [b - a for a, b in zip(px, px[1:]) if b - a > 20]
    m["walk_step_px"] = steps
    m["walk_planted_l"] = px
    m["walk_planted_r"] = planted_xs(w, "foot_r", gy)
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
    # cadence from LIFT events (a foot leaving the ground starts a
    # step). Counting planted-x values does not work for v4: the feet
    # slide, so planted x jitters frame to frame.
    lifts = 0
    for (_, a, _), (_, b, _) in zip(w, w[1:]):
        for key in ("foot_l", "foot_r"):
            if abs(a[key][1] - gy) < 0.5 and b[key][1] < gy - 3:
                lifts += 1
    dur = w[-1][0] - w[0][0] if w else 0
    m["walk_cadence_steps_per_min"] = round(lifts / max(dur, 0.01) * 60, 0) if lifts else None
    m["walk_lift_events"] = lifts
    # --- run (minh) ---
    r = frames_of(traj, "minh", seg="run")
    air = sum(1 for _, f, _ in r
              if f["foot_l"][1] < gy - 3 and f["foot_r"][1] < gy - 3)
    m["run_flight_frames"] = f"{air}/{len(r)}"
    # --- bend (minh) ---
    b = frames_of(traj, "minh", seg="bend_pick")
    stand_hip_y = gy - 313  # H=783 standing hip (0.93 * leg 336)
    m["bend_hip_drop_max_px"] = round(
        max(f["hip"][1] for _, f, _ in b) - stand_hip_y, 1)
    leans = []
    for _, f, _ in b:
        dx = f["shoulder"][0] - f["hip"][0]
        dy = f["hip"][1] - f["shoulder"][1]
        leans.append(math.degrees(math.atan2(dx, dy)))
    m["bend_lean_max_deg"] = round(max(leans), 1)
    # hand within 15 px of the wallet, whole bend segment. The wallet
    # position is the GROUND position (first bend frame) -- after the
    # pick the wallet follows the hand, so measuring against the drawn
    # wallet would only ever see the fixed hand offset.
    ground_wallet = None
    for fr in traj["frames"]:
        if fr["segment"] == "bend_pick":
            ground_wallet = fr["wallet"]
            break
    hold = 0
    best_run = run = 0
    for fr in traj["frames"]:
        if fr["segment"] != "bend_pick":
            continue
        wx, wy = ground_wallet
        hx, hy = fr["joints"]["minh"]["hand_r"]
        if math.hypot(hx - wx, hy - wy) < 15:
            hold += 1
            run += 1
            best_run = max(best_run, run)
        else:
            run = 0
    m["bend_hand_within_15px_frames"] = hold
    m["bend_hand_hold_longest_run_frames"] = best_run
    # --- wave (minh + lan): steady state only (lt >= 0.5 s) ---
    # The wave axis is whichever moves more (v4 flapped in Y, v5
    # sways in X); frequency is measured on that axis.
    wstart = seg_start(traj, "wave")
    for who in ("minh", "lan"):
        wv = frames_of(traj, who, seg="wave")
        steady = [(t, f) for t, f, _ in wv if t - wstart >= 0.5]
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
    # --- idle (lan during walk + run) ---
    idle_frames = [(f["t"], f["joints"]["lan"]) for f in traj["frames"]
                   if f["segment"] in ("walk", "run")]
    tot = 0.0
    for (_, a), (_, b) in zip(idle_frames, idle_frames[1:]):
        tot += max(math.hypot(b[k][0] - a[k][0], b[k][1] - a[k][1])
                   for k in ("head", "hand_r", "foot_l"))
    m["lan_idle_total_displacement_px"] = round(tot, 1)
    # --- boundary snaps (whole take, minh + lan) ---
    for who in ("minh", "lan"):
        allf = [(f["t"], f["joints"][who], f) for f in traj["frames"]]
        m[f"{who}_max_single_frame_jump_px"], m[f"{who}_max_jump_at"] = \
            max_joint_jump(allf)
    return m


if __name__ == "__main__":
    for name in ("audit_animation/audit_v4_traj.json",
                 "motion_test_v5/audit_v5_traj.json"):
        print("=" * 72)
        print(name)
        try:
            traj = normalize(ACC / name)
        except FileNotFoundError as e:
            print("  MISSING:", e)
            continue
        m = measure(traj)
        for k, v in m.items():
            print(f"  {k}: {v}")
