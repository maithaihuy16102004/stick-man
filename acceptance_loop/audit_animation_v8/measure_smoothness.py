"""Measure gesture smoothness from a motion-test trajectory (v7 or v8).

For every joint, per segment: velocity v[i] = |p[i+1]-p[i]| (px/frame),
jerk j[i] = |v[i+1]-v[i]| (px/frame^2, speed change per frame).
Also: velocity at segment start/end (ease-in/out), hand-path arc
deviation from the straight chord, direction reversals, and head-vs-hip
lag (secondary motion).

Usage: python3 measure_smoothness.py [7|8]  (default 7)
Writes smoothness_v{version}.json next to this file and prints the table.
"""
import json, math, sys
from pathlib import Path

ACC = Path.home() / "workspace/acceptance_loop"
JOINTS = ("head", "shoulder", "hip", "knee_l", "knee_r", "foot_l", "foot_r",
          "elbow_l", "elbow_r", "hand_l", "hand_r")


def _d(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def measure(version):
    traj = json.loads((ACC / f"motion_test_v{version}/audit_v{version}_traj.json").read_text())
    frames = traj["frames"]
    segs = [(s["name"], s["start"], s["end"]) for s in traj["segments"]]
    out = {"version": version, "segments": {}, "hands": {}, "overall": {}}
    # per-segment, per-joint velocity/jerk (within-segment consecutive frames only)
    for who in ("minh", "lan"):
        for seg, _, _ in segs:
            fs = [f for f in frames if f["segment"] == seg]
            for k in JOINTS:
                pts = [f["joints"][who][k] for f in fs]
                vs = [_d(a, b) for a, b in zip(pts, pts[1:])]
                js = [abs(b - a) for a, b in zip(vs, vs[1:])]
                if not vs:
                    continue
                d = out["segments"].setdefault(seg, {}).setdefault(who, {})
                d[k] = {
                    "max_v": round(max(vs), 1),
                    "mean_v": round(sum(vs) / len(vs), 2),
                    "max_jerk": round(max(js), 1) if js else 0.0,
                    "mean_jerk": round(sum(js) / len(js), 2) if js else 0.0,
                    "v_first3": round(sum(vs[:3]) / max(len(vs[:3]), 1), 1),
                    "v_last3": round(sum(vs[-3:]) / max(len(vs[-3:]), 1), 1),
                }
    # hand-path arcs: kneel reach (minh hand_r), handover (both hands),
    # wave rise (minh hand_r first 0.7s). Deviation of the path from the
    # straight chord start->end, and velocity direction reversals.
    def path_stats(pts):
        if len(pts) < 3:
            return {"max_dev_px": 0.0, "reversals": 0}
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        dev = max(abs((x - x0) * dy - (y - y0) * dx) / L for x, y in pts)
        rev = 0
        prev = None
        for a, b in zip(pts, pts[1:]):
            v = (b[0] - a[0], b[1] - a[1])
            if prev is not None and v[0] * prev[0] + v[1] * prev[1] < -0.5:
                rev += 1
            if math.hypot(*v) > 0.5:
                prev = v
        return {"max_dev_px": round(dev, 1), "reversals": rev}

    def seg_frames(seg, who="minh"):
        return [f for f in frames if f["segment"] == seg]

    # kneel reach: hand_r from kneel start to deepest point (first 50% of seg)
    kf = seg_frames("kneel_pick")
    half = kf[: max(3, len(kf) // 2)]
    out["hands"]["kneel_reach_minh_hand_r"] = path_stats([f["joints"]["minh"]["hand_r"] for f in half])
    # handover: both hands over the whole segment
    hf = seg_frames("handover")
    out["hands"]["handover_minh_hand_r"] = path_stats([f["joints"]["minh"]["hand_r"] for f in hf])
    out["hands"]["handover_lan_hand_l"] = path_stats([f["joints"]["lan"]["hand_l"] for f in hf])
    # wave rise: minh hand_r first 0.7s of wave (17 frames)
    wf = seg_frames("wave")
    out["hands"]["wave_rise_minh_hand_r"] = path_stats([f["joints"]["minh"]["hand_r"] for f in wf[:17]])
    out["hands"]["wave_sway_minh_hand_r"] = path_stats([f["joints"]["minh"]["hand_r"] for f in wf[17:]])
    # head-vs-hip lag in walk: zero-crossings of head-x velocity vs hip-x velocity
    wf_frames = seg_frames("walk")
    def vel_series(key, who="minh"):
        pts = [f["joints"][who][key][0] for f in wf_frames]
        return [b - a for a, b in zip(pts, pts[1:])]
    hip_v = vel_series("hip")
    head_v = vel_series("head")
    # lag = shift of head series (in frames) that maximises correlation with hip series
    best_lag, best_corr = 0, -2
    for lag in range(-6, 7):
        pairs = [(hip_v[i], head_v[i + lag]) for i in range(len(hip_v)) if 0 <= i + lag < len(head_v)]
        if len(pairs) < 10:
            continue
        mh = sum(p[0] for p in pairs) / len(pairs)
        md = sum(p[1] for p in pairs) / len(pairs)
        num = sum((a - mh) * (b - md) for a, b in pairs)
        den = math.sqrt(sum((a - mh) ** 2 for a, b in pairs) * sum((b - md) ** 2 for a, b in pairs)) or 1
        c = num / den
        if c > best_corr:
            best_corr, best_lag = c, lag
    out["overall"]["head_vs_hip_lag_frames_walk"] = best_lag
    out["overall"]["head_vs_hip_corr_walk"] = round(best_corr, 2)
    # worst jerk per joint across all segments (minh + lan)
    worst = {}
    for seg, m in out["segments"].items():
        for who, jm in m.items():
            for k, v in jm.items():
                if k not in worst or v["max_jerk"] > worst[k]["max_jerk"]:
                    worst[k] = {"max_jerk": v["max_jerk"], "seg": seg, "who": who,
                                "max_v": v["max_v"]}
    out["overall"]["worst_jerk_per_joint"] = worst
    # worst velocity step at segment starts/ends (ease-in/out): ratio of
    # first-3-frame mean velocity to segment peak velocity, per segment
    out["overall"]["ease_in_out"] = {}
    for seg in out["segments"]:
        for who in ("minh",):
            d = out["segments"][seg][who]
            peak = max(v["max_v"] for v in d.values())
            first = max(v["v_first3"] for v in d.values())
            last = max(v["v_last3"] for v in d.values())
            out["overall"]["ease_in_out"][seg] = {
                "peak_v": peak, "first3_v": first, "last3_v": last,
                "start_ratio": round(first / max(peak, 1e-9), 2),
                "end_ratio": round(last / max(peak, 1e-9), 2)}
    return out


if __name__ == "__main__":
    version = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    res = measure(version)
    print(f"=== SMOOTHNESS v{version} ===")
    print("--- worst jerk per joint (px/frame^2) ---")
    for k, v in sorted(res["overall"]["worst_jerk_per_joint"].items(),
                       key=lambda kv: -kv[1]["max_jerk"]):
        print(f"  {k:10s} max_jerk={v['max_jerk']:6.1f}  max_v={v['max_v']:6.1f}  ({v['who']}, {v['seg']})")
    print("--- ease-in/out (start/end velocity as fraction of segment peak) ---")
    for seg, e in res["overall"]["ease_in_out"].items():
        print(f"  {seg:10s} peak={e['peak_v']:6.1f} first3={e['first3_v']:6.1f} "
              f"({e['start_ratio']:.2f}) last3={e['last3_v']:6.1f} ({e['end_ratio']:.2f})")
    print(f"--- head-vs-hip lag (walk): {res['overall']['head_vs_hip_lag_frames_walk']} frames "
          f"(corr {res['overall']['head_vs_hip_corr_walk']}) ---")
    print("--- hand-path arcs ---")
    for k, v in res["hands"].items():
        print(f"  {k:28s} max_dev={v['max_dev_px']:6.1f}px reversals={v['reversals']}")
    out_path = ACC / f"audit_animation_v8/smoothness_v{version}.json"
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"saved {out_path}")
