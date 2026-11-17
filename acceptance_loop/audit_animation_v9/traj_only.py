"""Trajectory-only motion test: the SAME 6-segment pose timeline as
render_motion_test_v9.py, but WITHOUT drawing any frames.

Purpose: iterate movement polish (wave rise, settle lean return) in
seconds instead of re-rendering 192 frames each time. The joints
come from ``char.joints()`` -- the same map ``draw_character_v4``
returns in the real render -- so the trajectory is identical to the
rendered one up to float rounding; the helper is validated by
diffing its output against the real render's audit_v9_traj.json
(max joint delta must be < 0.5 px).

Writes audit_v9_traj.json (same format as the render) and
traj_summary.json (violations + per-segment motion). Run:
    python3 traj_only.py [--out DIR] [--tag NAME]
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop"
                       "/motion_test_v9"))

from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character_instance)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    walk_to, run_to, kneel_pick, wave, give_to, idle, standing,
    snapshot, apply_snapshot)
from ai_clip_studio.animation.rig import (  # noqa: E402
    check_bone_lengths, smoothstep, lerp)
import render_motion_test_v9 as R  # noqa: E402  (constants only; main guarded)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(R.OUT))
    ap.add_argument("--tag", default="traj_only")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    GROUND_Y = R.GROUND_Y
    CHAR_H = R.CHAR_H
    SEGMENTS = R.SEGMENTS
    BLEND = R.BLEND
    CUTS_V7 = R.CUTS_V7
    N_FRAMES = R.N_FRAMES
    FPS = R.FPS

    minh = make_character_instance("minh", height=CHAR_H)
    lan = make_character_instance("lan", height=CHAR_H)
    chars = {"minh": minh, "lan": lan}

    walk_fn = walk_to(minh, R.MINH_WALK_FROM, R.MINH_WALK_TO, 2.1, GROUND_Y)
    run_fn = run_to(minh, R.MINH_WALK_TO, R.MINH_RUN_TO, 1.1, GROUND_Y)
    bend_fn = kneel_pick(minh, (R.WALLET_SX, R.WALLET_SY), 1.4, GROUND_Y)
    walk_hold_fn = walk_to(minh, R.MINH_RUN_TO, R.MINH_HANDOVER_X, 1.1,
                           GROUND_Y)
    give_fn = None
    wave_minh_fn = wave(minh, 1.1)
    wave_lan_fn = wave(lan, 1.1)
    idle_lan_fn = idle(lan, 99.0, GROUND_Y)
    prop_shared = {"x": 0, "y": 0}

    standing(minh, R.MINH_WALK_FROM, GROUND_Y, facing=1)
    walk_fn(0.0)
    run_fn(0.0)
    standing(minh, R.MINH_RUN_TO, GROUND_Y, facing=1)
    bend_fn(0.0)
    walk_hold_fn(0.0)
    standing(minh, R.MINH_HANDOVER_X, GROUND_Y, facing=1)
    standing(lan, R.LAN_X, GROUND_Y, facing=-1)
    give_fn = give_to(minh, lan, prop_shared, 1.2)
    give_fn(0.0)
    wave_minh_fn(0.0)
    wave_lan_fn(0.0)
    standing(lan, R.LAN_X, GROUND_Y, facing=-1)
    idle_lan_fn(0.0)

    def pose_segment(seg, lt, t_global):
        prop = {"x": 0, "y": 0}
        wallet_mode = "ground"
        if seg == "walk":
            walk_fn(lt)
            idle_lan_fn(t_global)
            return wallet_mode, prop
        if seg == "run":
            run_fn(lt)
            idle_lan_fn(t_global)
            return wallet_mode, prop
        if seg == "kneel_pick":
            bend_fn(lt)
            idle_lan_fn(t_global)
            if lt >= 0.5 * 1.4:
                wallet_mode = "hand_minh"
            return wallet_mode, prop
        if seg == "walk_hold":
            walk_hold_fn(lt)
            s = float(minh.H) / 560.0
            minh.hand_target_r = (minh.pose["root_x"] + 40 * s,
                                  minh.pose["root_y"] - 60 * s)
            idle_lan_fn(t_global)
            return "hand_minh", prop
        if seg == "handover":
            standing(minh, R.MINH_HANDOVER_X, GROUND_Y, facing=1, lean=0.08)
            standing(lan, R.LAN_X, GROUND_Y, facing=-1, lean=0.08)
            s = float(minh.H) / 560.0
            minh.hand_target_r = (minh.pose["root_x"] + 40 * s,
                                  minh.pose["root_y"] - 60 * s)
            give_fn(lt)
            return "prop", prop_shared
        standing(minh, R.MINH_HANDOVER_X, GROUND_Y, facing=1)
        standing(lan, R.LAN_X, GROUND_Y, facing=-1)
        give_fn(1.2)
        wave_minh_fn(lt)
        wave_lan_fn(lt)
        s = float(lan.H) / 560.0
        hold = (lan.pose["root_x"] - 40 * s, lan.pose["root_y"] - 60 * s)
        hu = smoothstep(min(1.0, lt / 0.3))
        lan.hand_target_l = (lerp(prop_shared["x"], hold[0], hu),
                             lerp(prop_shared["y"], hold[1], hu))
        return "hand_lan", prop

    def segment_at(t):
        for i, (name, a, b, label) in enumerate(SEGMENTS):
            if a <= t < b or (i == len(SEGMENTS) - 1 and t >= b):
                return i, name, a, b, label
        return len(SEGMENTS) - 1, *SEGMENTS[-1]

    traj = {"ground_y": GROUND_Y, "char_h": CHAR_H, "fps": FPS,
            "segments": [{"name": n, "start": a, "end": b}
                         for n, a, b, _ in SEGMENTS],
            "frames": []}
    violations = []
    seg_motion = {name: [] for name, _, _, _ in SEGMENTS}
    prev_joints = None

    for fi in range(N_FRAMES):
        t = fi / FPS
        seg_i, seg, seg_a, seg_b, _label = segment_at(t)
        lt = t - seg_a
        if seg_i > 0 and lt < BLEND and \
                (SEGMENTS[seg_i - 1][0], seg) not in CUTS_V7:
            prev_name, prev_a, prev_b, _ = SEGMENTS[seg_i - 1]
            pose_segment(prev_name, prev_b - prev_a, t)
            snap_prev = {n: snapshot(c) for n, c in chars.items()}
            wallet_mode, prop = pose_segment(seg, lt, t)
            snap_cur = {n: snapshot(c) for n, c in chars.items()}
            u = smoothstep(lt / BLEND)
            for n, c in chars.items():
                apply_snapshot(c, snap_prev[n], snap_cur[n], u)
        else:
            wallet_mode, prop = pose_segment(seg, lt, t)

        joints_now = {n: c.joints() for n, c in chars.items()}

        if wallet_mode == "ground":
            wx, wy = R.WALLET_SX, R.WALLET_SY
        elif wallet_mode == "hand_minh":
            hx, hy = joints_now["minh"]["hand_r"]
            wx, wy = hx + 10, hy + 14
        elif wallet_mode == "hand_lan":
            hx, hy = joints_now["lan"]["hand_l"]
            wx, wy = hx - 10, hy + 14
        else:
            wx, wy = prop["x"], prop["y"]

        frame_violations = []
        for name, ch in chars.items():
            J = joints_now[name]
            frame_violations += [f"{name}: {v}" for v in
                                 check_bone_lengths(J, ch, tol=2.0)]
            for side in ("l", "r"):
                fy = J[f"foot_{side}"][1]
                if fy > GROUND_Y + 3:
                    frame_violations.append(
                        f"{name}: foot_{side} sinks {fy - GROUND_Y:.1f}px")
            if seg in ("handover", "wave") and lt >= BLEND:
                for side in ("l", "r"):
                    fy = J[f"foot_{side}"][1]
                    if abs(fy - GROUND_Y) > 3:
                        frame_violations.append(
                            f"{name}: foot_{side} off ground "
                            f"{fy - GROUND_Y:.1f}px in {seg}")
        if seg == "handover" and lt >= 1.2 - 1 / FPS:
            for who, hand in (("minh", "hand_r"), ("lan", "hand_l")):
                hx, hy = joints_now[who][hand]
                if (abs(hx - prop["x"]) > 38 + 6
                        or abs(hy - prop["y"]) > 25 + 6):
                    frame_violations.append(
                        f"handover end: {who} {hand} at ({hx:.0f},{hy:.0f}) "
                        f"outside wallet rect around ({prop['x']:.0f},"
                        f"{prop['y']:.0f})")
        if frame_violations:
            violations.append({"frame": fi, "t": round(t, 3),
                               "segment": seg, "issues": frame_violations})

        if prev_joints is not None:
            disp = 0.0
            n = 0
            for name in chars:
                for k, v in joints_now[name].items():
                    if k == "facing":
                        continue
                    x, y = v
                    px, py = prev_joints[name][k]
                    disp += math.hypot(x - px, y - py)
                    n += 1
            seg_motion[seg].append(disp / max(n, 1))
        prev_joints = {k: dict(v) for k, v in joints_now.items()}
        traj["frames"].append({
            "fi": fi, "t": round(t, 3), "segment": seg,
            "joints": {n: {k: [round(v[0], 1), round(v[1], 1)]
                            for k, v in J.items() if k != "facing"}
                       for n, J in joints_now.items()},
            "wallet": [round(wx, 1), round(wy, 1)],
            "wallet_mode": wallet_mode,
        })

    (out / "audit_v9_traj.json").write_text(
        json.dumps(traj, indent=1, ensure_ascii=False), encoding="utf-8")
    summary = {
        "tag": args.tag,
        "violation_frames": len(violations),
        "violations": violations[:20],
        "per_segment_motion": {
            name: {"frames": len(vals),
                   "mean_px": round(sum(vals) / len(vals), 3),
                   "max_px": round(max(vals), 3)} if vals else {}
            for name, vals in seg_motion.items()},
    }
    (out / "traj_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{args.tag}] frames={N_FRAMES} violations={len(violations)}")
    print(json.dumps(summary["per_segment_motion"], indent=2))


if __name__ == "__main__":
    main()
