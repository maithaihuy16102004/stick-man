"""PART 1 — verify Mai's backwards-walk bug report on motion test v5.

Two independent methods, neither trusts the v5 audit (which measured
foot slide / cadence / bob / flight but NEVER checked facing):

A) RIG LEVEL: re-run the v5 pose closures (walk_to / run_to / bend_pick /
   give_to / wave / idle) in-process and record pose["facing"] + root_x
   per frame; compare facing sign vs travel velocity sign.
B) IMAGE LEVEL (ground truth of what Mai sees): on the actual rendered
   PNG frames, find the head circle (cream fill) and the dark eye pixels
   in the eye band; eye-centroid x minus head-centre x = the DRAWN face
   direction. Compare with travel direction from audit_v5_traj.json.
C) LIMB PHASE (from audit_v5_traj.json joints): which foot is ahead vs
   which hand is forward (contralateral = correct walk; ipsilateral =
   same-side swing, the classic backwards-walk tell), and knee-bend
   side during swing.
"""
import json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
from ai_clip_studio.animation.character_art import make_character_instance
from ai_clip_studio.animation.primitives import (
    walk_to, run_to, wave, give_to, idle, bend_pick, snapshot, apply_snapshot)
from ai_clip_studio.animation.rig import smoothstep

ACC = Path.home() / "workspace/acceptance_loop"
V5 = ACC / "motion_test_v5"
GY = 900  # ground_y from v5 (check against traj)
TRAJ = json.loads((V5 / "audit_v5_traj.json").read_text())
GY = TRAJ["ground_y"]
CHAR_H = TRAJ["char_h"]
print(f"ground_y={GY} char_h={CHAR_H} frames={len(TRAJ['frames'])}")

# ---------------------------------------------------------------- A: rig level
print("\n=== A. RIG LEVEL: pose['facing'] vs travel direction ===")
minh = make_character_instance("minh", height=CHAR_H)
lan = make_character_instance("lan", height=CHAR_H)
# v5 screen layout (from render_motion_test_v5.py)
WALK_FROM, WALK_TO, RUN_TO, HAND_X, LAN_X = 125, 570, 918, 1113, 1503
walk_fn = walk_to(minh, WALK_FROM, WALK_TO, 2.1, GY)
run_fn = run_to(minh, WALK_TO, RUN_TO, 1.1, GY)
walk_hold_fn = walk_to(minh, RUN_TO, HAND_X, 1.1, GY)

def facing_vs_travel(fn, label, dur, fps=24):
    rows = []
    for fi in range(int(dur * fps) + 1):
        t = fi / fps
        fn(t)
        rows.append((t, minh.pose["root_x"], minh.pose["facing"]))
    bad = 0
    for (t0, x0, f0), (t1, x1, f1) in zip(rows, rows[1:]):
        v = x1 - x0
        if abs(v) > 0.5:  # actually travelling
            if (v > 0) != (f1 > 0):
                bad += 1
    print(f"  {label}: frames={len(rows)} facing values={sorted(set(r[2] for r in rows))} "
          f"root_x {rows[0][1]:.0f}->{rows[-1][1]:.0f} BACKWARDS frames={bad}/{len(rows)-1}")
    return bad

tot_bad = 0
tot_bad += facing_vs_travel(walk_fn, "walk 125->570 (screen RIGHT)", 2.1)
tot_bad += facing_vs_travel(run_fn, "run 570->918 (screen RIGHT)", 1.1)
tot_bad += facing_vs_travel(walk_hold_fn, "walk_hold 918->1113 (screen RIGHT)", 1.1)
# reverse direction: walk right-to-left must face LEFT (-1)
minh2 = make_character_instance("minh", height=CHAR_H)
rev_fn = walk_to(minh2, 1113, 570, 1.5, GY)
rows = []
for fi in range(int(1.5 * 24) + 1):
    rev_fn(fi / 24)
    rows.append((minh2.pose["root_x"], minh2.pose["facing"]))
bad = sum(1 for (x0, f0), (x1, f1) in zip(rows, rows[1:])
          if abs(x1 - x0) > 0.5 and (x1 - x0 > 0) != (f1 > 0))
print(f"  walk REVERSE 1113->570 (screen LEFT): facing={sorted(set(r[1] for r in rows))} "
      f"BACKWARDS frames={bad}/{len(rows)-1}")
tot_bad += bad
print(f"  TOTAL rig-level backwards frames: {tot_bad}")

# handover / wave facing (static poses)
from ai_clip_studio.animation.rig import plant_feet
def standing(char, root_x, facing=1, lean=0.0):
    char.set_pose(root_x=root_x, root_y=GY - (char.u_leg + char.l_leg) * 0.93,
                  facing=facing, thigh_l=0.08, thigh_r=-0.08,
                  knee_l=0.12, knee_r=0.12, arm_l=0.08, arm_r=0.08,
                  elbow_l=0.15, elbow_r=0.15, bob=0.0,
                  torso_lean=lean, head_look=0.0)
    char.hand_target_l = None; char.hand_target_r = None
    plant_feet(char, GY)
    return char
standing(minh, HAND_X, facing=1)
standing(lan, LAN_X, facing=-1)
print(f"  handover: minh facing={minh.pose['facing']} (Lan is to his RIGHT -> should be +1); "
      f"lan facing={lan.pose['facing']} (Minh is to her LEFT -> should be -1)")

# ---------------------------------------------------------------- B: image level
print("\n=== B. IMAGE LEVEL: drawn eye direction vs travel direction ===")
from PIL import Image
import numpy as np
FR = V5 / "frames"
def eye_direction(fi):
    """Return (head_cx, eye_centroid_x - head_cx, n_eye_px) for Minh in frame fi."""
    f = TRAJ["frames"][fi]
    hx, hy = f["joints"]["minh"]["head"]
    r = CHAR_H * 0.34 / 2  # head radius
    img = np.asarray(Image.open(FR / f"f{fi:04d}.png").convert("RGB")).astype(int)
    # head disc: cream fill (247,243,232) +- tolerance, around rig head pos
    x0, x1 = int(hx - r - 5), int(hx + r + 5)
    y0, y1 = int(hy - r - 5), int(hy + r + 5)
    crop = img[y0:y1, x0:x1]
    cream = (np.abs(crop - np.array([247, 243, 232])).sum(axis=2) < 60)
    ys, xs = np.where(cream)
    if len(xs) < 100:
        return None
    cx = xs.mean() + x0
    cy = ys.mean() + y0
    # eye band: dark ink pixels within +-0.35r of the head centre line,
    # inside the head disc (eyes are the only dark marks there; the hair
    # cap is above, the mouth is below).
    band = crop[int(cy - y0 - 0.35 * r):int(cy - y0 + 0.35 * r), :]
    dark = (band.sum(axis=2) < 200)
    ys2, xs2 = np.where(dark)
    if len(xs2) < 5:
        return (cx, None, 0)
    return (cx, xs2.mean() + x0 - cx, len(xs2))

for fi in (10, 20, 30, 40, 55, 65, 75, 100, 110, 125, 140):
    seg = TRAJ["frames"][fi]["segment"]
    res = eye_direction(fi)
    if res is None:
        print(f"  f{fi:04d} {seg:10s}: head not found")
        continue
    cx, off, n = res
    d = "RIGHT" if (off or 0) > 0 else ("LEFT" if (off or 0) < 0 else "?")
    print(f"  f{fi:04d} {seg:10s}: eye-centroid offset {off if off is None else round(off,1)}px "
          f"({n}px) -> face drawn {d}")
# travel direction from traj hip x
for seg in ("walk", "run", "walk_hold"):
    fr = [f for f in TRAJ["frames"] if f["segment"] == seg]
    dx = fr[-1]["joints"]["minh"]["hip"][0] - fr[0]["joints"]["minh"]["hip"][0]
    print(f"  {seg}: hip x {fr[0]['joints']['minh']['hip'][0]:.0f} -> {fr[-1]['joints']['minh']['hip'][0]:.0f} "
          f"(dx={dx:+.0f} -> travelling {'RIGHT' if dx > 0 else 'LEFT'})")

# ---------------------------------------------------------------- C: limb phase
print("\n=== C. LIMB PHASE: arm swing vs leg (from audit_v5_traj.json) ===")
print("Correct walk = CONTRALATERAL: forward foot on one side, forward hand on the OTHER.")
for seg in ("walk", "run", "walk_hold"):
    fr = [f for f in TRAJ["frames"] if f["segment"] == seg]
    contra = ipsi = und = 0
    knee_wrong = 0
    for f in fr:
        J = f["joints"]["minh"]
        hip_x, sh_x = J["hip"][0], J["shoulder"][0]
        # leading foot = the foot further ahead of the hip
        lead = "r" if J["foot_r"][0] > J["foot_l"][0] else "l"
        # forward hand = the hand further ahead of the shoulder
        fwd = "r" if J["hand_r"][0] > J["hand_l"][0] else "l"
        if abs(J["foot_r"][0] - J["foot_l"][0]) < 15 or abs(J["hand_r"][0] - J["hand_l"][0]) < 15:
            und += 1
        elif lead != fwd:
            contra += 1
        else:
            ipsi += 1
        # knee side during swing: the swinging knee should be on the
        # FACING side of the hip->foot line (forward), not trailing behind.
        # Signed cross product of (foot-hip) x (knee-hip): for a leg
        # pointing down-forward, knee forward of the line => cross < 0
        # in screen coords (y down). Check the airborne foot's knee.
        for side in ("l", "r"):
            fx, fy = J[f"foot_{side}"]
            if fy < GY - 3:  # airborne = swinging
                kx, ky = J[f"knee_{side}"]
                hx2, hy2 = J["hip"]
                cross = (fx - hx2) * (ky - hy2) - (fy - hy2) * (kx - hx2)
                # facing is +1 (moving right): knee should be to the +x
                # side of the hip->foot line -> cross < 0 with y-down
                if cross > 0:
                    knee_wrong += 1
    n = len(fr)
    print(f"  {seg}: frames={n} contralateral={contra} ipsilateral={ipsi} "
          f"undecided={und} | swing-knee-on-wrong-side={knee_wrong}")
