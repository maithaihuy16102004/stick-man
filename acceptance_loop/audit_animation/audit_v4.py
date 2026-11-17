"""Reference QA audit of motion test v4: replay the EXACT pose functions
from render_motion_test_v4.py (same screen coords, same segments) and
record every joint per frame. No rendering — joints are the ground truth
the renderer draws from. Outputs audit_v4_measurements.json."""
import json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop/motion_test_v4"))

import render_motion_test_v4 as R
from ai_clip_studio.animation.character_art import make_character_instance
from ai_clip_studio.animation.primitives import walk_to, run_to, wave, give_to
from ai_clip_studio.animation.rig import (
    Stickman, walk_pose, check_bone_lengths, plant_feet, head_track,
    smoothstep, lerp, bone_lengths, expected_bone_lengths,
)

FPS = 24
N = 192
GY = R.GROUND_Y
WALLET_SX, WALLET_SY = R.WALLET_SX, R.WALLET_SY

minh = make_character_instance("minh", height=R.CHAR_H)
lan = make_character_instance("lan", height=R.CHAR_H)
walk_fn = walk_to(minh, R.sx(-3.0), R.sx(-1.4), 1.8, GY)
run_fn = run_to(minh, R.sx(-1.4), R.sx(-0.75), 1.0, GY)
step_fn = walk_to(minh, R.sx(-0.75), R.sx(-0.45), 0.5, GY)
walk_hold_fn = R.walk_hold(minh, R.sx(-0.45), R.sx(0.55), 0.9, GY)
wave_minh_fn = wave(minh, 1.2)
wave_lan_fn = wave(lan, 1.2)

SEGMENTS = R.SEGMENTS

def seg_at(t):
    for name, a, b, label in SEGMENTS:
        if a <= t < b or (name == "wave" and t >= b):
            return name, a, b, label
    return SEGMENTS[-1]

traj = []  # per frame: {t, seg, minh: joints, lan: joints, minh_pose, lan_pose, wallet}
for fi in range(N):
    t = fi / FPS
    seg, a, b, label = seg_at(t)
    lt = t - a
    prop = {"x": 0, "y": 0}
    if seg == "walk":
        walk_fn(lt); R.standing(lan, R.sx(1.95), facing=-1)
    elif seg == "run":
        run_fn(lt); R.standing(lan, R.sx(1.95), facing=-1)
    elif seg == "bend_pick":
        if lt < 0.5:
            step_fn(lt)
        else:
            u = smoothstep((lt - 0.5) / 0.9)
            root_x = R.sx(-0.45)
            minh.set_pose(root_x=root_x, root_y=GY - 100, facing=1,
                          torso_lean=1.25 * u, thigh_l=0.0, thigh_r=0.0,
                          knee_l=0.0, knee_r=0.0, arm_l=0.1, arm_r=0.1,
                          elbow_l=0.2, elbow_r=0.15, bob=0.0, head_look=0.0)
            minh.foot_target_l = (root_x - 28, GY)
            minh.foot_target_r = (root_x + 28, GY)
            rest = (root_x + 60, minh.pose["root_y"] - 140)
            minh.hand_target_l = None
            minh.hand_target_r = (lerp(rest[0], WALLET_SX, u),
                                  lerp(rest[1], WALLET_SY, u))
            head_track(minh, (WALLET_SX, WALLET_SY))
        R.standing(lan, R.sx(1.95), facing=-1)
    elif seg == "walk_hold":
        if lt < 0.5:
            u = smoothstep(lt / 0.5)
            root_x = R.sx(-0.45)
            minh.set_pose(root_x=root_x,
                          root_y=lerp(GY - 100, GY - (minh.u_leg + minh.l_leg) * 0.93, u),
                          facing=1, torso_lean=lerp(1.25, 0.08, u),
                          thigh_l=0.0, thigh_r=0.0, knee_l=0.0, knee_r=0.0,
                          arm_l=0.08, arm_r=0.08, elbow_l=0.15, elbow_r=0.15,
                          bob=0.0, head_look=0.0)
            minh.foot_target_l = (root_x - 28, GY)
            minh.foot_target_r = (root_x + 28, GY)
            s = float(minh.H) / 560.0
            minh.hand_target_l = None
            minh.hand_target_r = (root_x + 40 * s, minh.pose["root_y"] - 60 * s)
        else:
            walk_hold_fn(lt - 0.5)
        R.standing(lan, R.sx(1.95), facing=-1)
    elif seg == "handover":
        R.standing(minh, R.sx(0.55), facing=1, lean=0.08)
        R.standing(lan, R.sx(1.95), facing=-1, lean=0.08)
        give_fn = give_to(minh, lan, prop, 1.2)
        give_fn(lt)
    else:
        R.standing(minh, R.sx(0.55), facing=1)
        R.standing(lan, R.sx(1.95), facing=-1)
        wave_minh_fn(lt); wave_lan_fn(lt)
        s = float(lan.H) / 560.0
        lan.hand_target_l = (lan.pose["root_x"] - 40 * s,
                             lan.pose["root_y"] - 60 * s)
    traj.append({"fi": fi, "t": round(t, 4), "seg": seg,
                 "minh": {k: (round(v[0], 2), round(v[1], 2)) for k, v in minh.joints().items() if k != "facing"},
                 "lan": {k: (round(v[0], 2), round(v[1], 2)) for k, v in lan.joints().items() if k != "facing"},
                 "minh_pose": {k: round(v, 4) for k, v in minh.pose.items() if isinstance(v, (int, float))},
                 "lan_pose": {k: round(v, 4) for k, v in lan.pose.items() if isinstance(v, (int, float))},
                 "prop": prop})

Path("audit_v4_traj.json").write_text(json.dumps(
    {"ground_y": GY, "char_h": R.CHAR_H, "wallet": (WALLET_SX, WALLET_SY),
     "traj": traj}, indent=1), encoding="utf-8")
print("traj saved:", len(traj), "frames; GROUND_Y=", GY, "CHAR_H=", R.CHAR_H,
      "wallet=", (WALLET_SX, WALLET_SY))
print("walk x range:", R.sx(-3.0), "->", R.sx(-1.4), " run ->", R.sx(-0.75),
      " bend", R.sx(-0.45), " handover minh", R.sx(0.55), "lan", R.sx(1.95))
