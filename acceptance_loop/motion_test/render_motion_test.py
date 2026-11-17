"""Motion test 5-10s: PREMIUM_STICKMAN v3 + renderer 2.5D (fallback).

Standalone render with REAL code only (no AI clip, no slideshow, no
Ken Burns). One continuous 9.0s take, 24fps, 1920x1080:
  S1 0.0-2.0  Minh di bo (walk_to)
  S2 2.0-3.2  Minh chay (run_to)
  S3 3.2-4.8  Minh buoc toi + cui xuong nhat vi (IK tay -> vi)
  S4 4.8-6.6  Minh dung day + di bo cam vi toi Lan
  S5 6.6-7.8  Trao vi Minh -> Lan (give_to, ca hai tay cham vi)
  S6 7.8-9.0  Ca hai vay tay (wave), Lan cam vi

Environment is the real 2.5D perspective renderer
(ai_clip_studio/renderer25d): sky + projected ground grid + solid
boxes shaded by the light rig + contact shadows. Characters are
drawn by character_art v3 (draw_character_v3) at the projected
feet/head positions, so their screen size comes from the perspective
camera. Camera is STATIC for this take; parallax is proven separately
by render_proof_frames (3 camera positions) in shot_report.json.

Rig validation runs on EVERY frame (bone lengths, foot sinking,
hand-wallet contact at handoff) and lands in motion_report.json.
Status after render: CHARACTER_ART_REVIEW_REQUIRED (no Creative PASS).
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.animation.character_art import (  # noqa: E402
    CHARACTER_STYLE, STYLE_VERSION, HEAD_RATIO,
    make_character_instance, draw_character_v3,
)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    walk_to, run_to, wave, give_to,
)
from ai_clip_studio.animation.rig import (  # noqa: E402
    Stickman, walk_pose, check_bone_lengths, plant_feet,
    head_track, smoothstep, lerp,
)
from ai_clip_studio.renderer25d.camera import PerspectiveCamera  # noqa: E402
from ai_clip_studio.renderer25d.scene import (  # noqa: E402
    Box3D, CharacterAnchor, Scene25D,
)
from ai_clip_studio.renderer25d.render import (  # noqa: E402
    render_frame, render_proof_frames,
)

OUT = Path.home() / "workspace/acceptance_loop/motion_test"
FRAMES = OUT / "frames"
FPS = 24
DURATION = 9.0
N_FRAMES = int(DURATION * FPS)  # 216
W, H = 1920, 1080

WALLET = (138, 90, 43)
INK_RGB = (23, 32, 51)
WORLD_Z = 0.5
WALLET_WORLD_X = -0.15

# --- camera + world (numbers verified by projection probe) ------------
CAM = PerspectiveCamera(position=(0.0, 2.0, 4.8), target=(0.0, 1.2, 0.0))
_fx, GROUND_Y, _, _ = CAM.project((0.0, 0.0, WORLD_Z), W, H)
_hx, _hy, _, _ = CAM.project((0.0, 1.7, WORLD_Z), W, H)
CHAR_H = int(round(GROUND_Y - _hy))  # 474 px on screen
GROUND_Y = int(round(GROUND_Y))


def sx(world_x):
    """World x -> screen x at the character plane."""
    x, _, _, _ = CAM.project((world_x, 0.0, WORLD_Z), W, H)
    return int(round(x))


WALLET_SX = sx(WALLET_WORLD_X)
WALLET_SY = GROUND_Y - 6

SEGMENTS = [
    ("walk", 0.0, 2.0, "1. DI BO"),
    ("run", 2.0, 3.2, "2. CHAY"),
    ("bend_pick", 3.2, 4.8, "3. CUI XUONG - NHAT VI"),
    ("walk_hold", 4.8, 6.6, "4. DI BO - CAM VI"),
    ("handover", 6.6, 7.8, "5. TRAO VI MINH -> LAN"),
    ("wave", 7.8, 9.0, "6. VAY TAY"),
]


def segment_at(t):
    for name, a, b, label in SEGMENTS:
        if a <= t < b or (name == "wave" and t >= b):
            return name, a, b, label
    return SEGMENTS[-1]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def draw_wallet(draw, x, y, w=76, h=50):
    draw.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2],
                           radius=9, fill=WALLET, outline=INK_RGB, width=3)
    draw.line([(x - w / 2 + 8, y), (x + w / 2 - 8, y)],
              fill=INK_RGB, width=3)


def standing(char, root_x, facing=1, lean=0.0):
    # root_y uses the 0.93 factor (as walk_to does): hip at exactly one
    # full leg length forces perfectly straight legs, so any foot
    # spread makes the IK target unreachable and the feet float ~6px
    # (found by the per-frame validation on the first render pass).
    char.set_pose(root_x=root_x,
                  root_y=GROUND_Y - (char.u_leg + char.l_leg) * 0.93,
                  facing=facing, thigh_l=0.08, thigh_r=-0.08,
                  knee_l=0.12, knee_r=0.12, arm_l=0.08, arm_r=0.08,
                  elbow_l=0.15, elbow_r=0.15, bob=0.0,
                  torso_lean=lean, head_look=0.0)
    char.hand_target_l = None
    char.hand_target_r = None
    plant_feet(char, GROUND_Y)
    return char


def walk_hold(char, from_x, to_x, duration, ground_y):
    """Walk cycle while the right hand holds a prop at the waist (IK).

    walk_to() clears hand targets, so this is a dedicated variant:
    same leg cycle / foot IK as walk_to, right arm IK-held at the waist.
    """
    def fn(t):
        u = smoothstep(min(1.0, max(0.0, t / duration)))
        x = lerp(from_x, to_x, u)
        phase = (x - from_x) / 55.0 * math.pi
        pose = dict(walk_pose(phase))
        pose["root_x"] = x
        pose["root_y"] = ground_y - (char.u_leg + char.l_leg) * 0.93
        pose["facing"] = 1 if to_x >= from_x else -1
        char.set_pose(**pose)
        s = float(char.H) / 560.0
        char.foot_target_l = (x + 65 * s * math.sin(phase),
                              ground_y - 45 * s * max(0, math.cos(phase)))
        char.foot_target_r = (x - 65 * s * math.sin(phase),
                              ground_y - 45 * s * max(0, -math.cos(phase)))
        char.hand_target_l = None
        # wallet held at the waist, within arm reach (IK, no stretch)
        char.hand_target_r = (x + 40 * s,
                              char.pose["root_y"] - 60 * s)
        return char
    return fn


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    print(f"camera: pos={CAM.position} target={CAM.target}")
    print(f"CHAR_H={CHAR_H}px ground_y={GROUND_Y} wallet=({WALLET_SX},{WALLET_SY})")
    print("screen x: walk", sx(-3.0), "->", sx(-1.4),
          "| run ->", sx(-0.75), "| bend", sx(-0.45),
          "| handover minh", sx(0.9), "lan", sx(1.7))

    minh = make_character_instance("minh", height=CHAR_H)
    lan = make_character_instance("lan", height=CHAR_H)

    # Per-segment pose functions (screen space; camera is static).
    walk_fn = walk_to(minh, sx(-3.0), sx(-1.4), 2.0, GROUND_Y)
    run_fn = run_to(minh, sx(-1.4), sx(-0.75), 1.2, GROUND_Y)
    step_fn = walk_to(minh, sx(-0.75), sx(-0.45), 0.5, GROUND_Y)
    walk_hold_fn = walk_hold(minh, sx(-0.45), sx(0.9), 1.2, GROUND_Y)
    give_fn = None  # built per frame after roots are set (needs pose)
    wave_minh_fn = wave(minh, 1.2)
    wave_lan_fn = wave(lan, 1.2)

    scene = Scene25D(
        boxes=[
            # Background buildings: narrow + far so sky stays visible
            # (v1 staging put two giant slabs across 2/3 of the frame).
            Box3D(center=(-5.5, 2.0, -9.0), size=(3.5, 4.0, 2.5),
                  color=(96, 78, 62), name="building_left"),
            Box3D(center=(5.5, 2.5, -10.0), size=(4.0, 5.0, 2.5),
                  color=(110, 88, 66), name="building_right"),
            # Bench moved LEFT: v1 put it directly behind Lan, cutting
            # her torso visually in half.
            Box3D(center=(-2.8, 0.45, -2.0), size=(1.8, 0.9, 0.7),
                  color=(120, 84, 50), name="bench"),
            # Foreground crate, right edge (must be |x|<~1.5 at z=2.8 to
            # stay in frame: v1 FG props were off-screen entirely).
            Box3D(center=(1.35, 0.4, 2.8), size=(0.45, 0.5, 0.45),
                  color=(110, 84, 54), name="crate_fg"),
        ],
        characters=[
            CharacterAnchor(world_pos=(-3.0, 0.0, WORLD_Z), height=1.7,
                            label="minh"),
            CharacterAnchor(world_pos=(1.7, 0.0, WORLD_Z), height=1.7,
                            label="lan"),
        ],
        camera=CAM,
        sky_top=(18, 30, 58), sky_bottom=(110, 124, 150),
        ground_color=(64, 58, 52), ground_extent=30.0,
    )
    # World x of each anchor per frame (drives the contact shadow).
    anchor_x = {"minh": -3.0, "lan": 1.7}

    joints_now = {}
    expressions = {}
    report = {"total_frames": N_FRAMES, "fps": FPS, "duration_sec": DURATION,
              "width": W, "height": H, "character_style": CHARACTER_STYLE,
              "style_version": STYLE_VERSION, "head_ratio": HEAD_RATIO,
              "renderer": "renderer25d fallback (PerspectiveCamera + PIL)",
              "violations": [], "per_segment_motion": {},
              "frames": []}
    seg_motion = {name: [] for name, _, _, _ in SEGMENTS}
    prev_joints = None

    for fi in range(N_FRAMES):
        t = fi / FPS
        seg, seg_a, seg_b, seg_label = segment_at(t)
        lt = t - seg_a
        dur = seg_b - seg_a
        prop = {"x": 0, "y": 0}
        wallet_mode = "ground"

        # ---- poses --------------------------------------------------
        if seg == "walk":
            walk_fn(lt)
            anchor_x["minh"] = lerp(-3.0, -1.4, smoothstep(lt / 2.0))
            standing(lan, sx(1.7), facing=-1)
            expressions = {"minh": ("neutral", None), "lan": ("neutral", None)}
        elif seg == "run":
            run_fn(lt)
            anchor_x["minh"] = lerp(-1.4, -0.75, smoothstep(lt / 1.2))
            standing(lan, sx(1.7), facing=-1)
            expressions = {"minh": ("neutral", None), "lan": ("neutral", None)}
        elif seg == "bend_pick":
            if lt < 0.5:
                step_fn(lt)
                anchor_x["minh"] = lerp(-0.75, -0.45, smoothstep(lt / 0.5))
                expressions = {"minh": ("neutral", None),
                               "lan": ("neutral", None)}
            else:
                u = smoothstep((lt - 0.5) / 1.1)
                root_x = sx(-0.45)
                anchor_x["minh"] = -0.45
                # deep squat + bow: hip drops to ground-100 so the
                # shoulder gets within arm reach (185px) of the wallet.
                minh.set_pose(
                    root_x=root_x, root_y=GROUND_Y - 100,
                    facing=1, torso_lean=1.25 * u,
                    thigh_l=0.0, thigh_r=0.0, knee_l=0.0, knee_r=0.0,
                    arm_l=0.1, arm_r=0.1, elbow_l=0.2, elbow_r=0.15,
                    bob=0.0, head_look=0.0)
                minh.foot_target_l = (root_x - 28, GROUND_Y)
                minh.foot_target_r = (root_x + 28, GROUND_Y)
                rest = (root_x + 60, minh.pose["root_y"] - 140)
                minh.hand_target_l = None
                minh.hand_target_r = (
                    lerp(rest[0], WALLET_SX, u),
                    lerp(rest[1], WALLET_SY, u))
                head_track(minh, (WALLET_SX, WALLET_SY))
                if u > 0.85:
                    wallet_mode = "hand_minh"
                expressions = {"minh": ("thinking",
                                         ("surprised", max(0.0, (u - 0.7) / 0.3))),
                               "lan": ("neutral", None)}
            standing(lan, sx(1.7), facing=-1)
        elif seg == "walk_hold":
            if lt < 0.6:
                u = smoothstep(lt / 0.6)  # stand back up (reverse bend)
                root_x = sx(-0.45)
                anchor_x["minh"] = -0.45
                minh.set_pose(
                    root_x=root_x,
                    root_y=lerp(GROUND_Y - 100,
                                GROUND_Y - (minh.u_leg + minh.l_leg) * 0.93, u),
                    facing=1, torso_lean=lerp(1.25, 0.08, u),
                    thigh_l=0.0, thigh_r=0.0, knee_l=0.0, knee_r=0.0,
                    arm_l=0.08, arm_r=0.08, elbow_l=0.15, elbow_r=0.15,
                    bob=0.0, head_look=0.0)
                minh.foot_target_l = (root_x - 28, GROUND_Y)
                minh.foot_target_r = (root_x + 28, GROUND_Y)
                s = float(minh.H) / 560.0
                minh.hand_target_l = None
                minh.hand_target_r = (root_x + 40 * s,
                                      minh.pose["root_y"] - 60 * s)
                wallet_mode = "hand_minh"
                expressions = {"minh": ("neutral", None),
                               "lan": ("neutral", None)}
            else:
                walk_hold_fn(lt - 0.6)
                anchor_x["minh"] = lerp(-0.45, 0.9,
                                        smoothstep((lt - 0.6) / 1.2))
                wallet_mode = "hand_minh"
                expressions = {"minh": ("happy", None),
                               "lan": ("neutral", None)}
            standing(lan, sx(1.7), facing=-1)
        elif seg == "handover":
            u = smoothstep(lt / 1.2)
            standing(minh, sx(0.9), facing=1, lean=0.08)
            standing(lan, sx(1.7), facing=-1, lean=0.08)
            anchor_x["minh"] = 0.9
            give_fn = give_to(minh, lan, prop, 1.2)
            give_fn(lt)
            wallet_mode = "prop"
            expressions = {"minh": ("happy", None),
                           "lan": ("surprised",
                                   ("happy", max(0.0, (u - 0.5) / 0.5)))}
        else:  # wave
            standing(minh, sx(0.9), facing=1)
            standing(lan, sx(1.7), facing=-1)
            anchor_x["minh"] = 0.9
            wave_minh_fn(lt)
            wave_lan_fn(lt)
            # Lan keeps the wallet in her left hand while waving right.
            s = float(lan.H) / 560.0
            lan.hand_target_l = (lan.pose["root_x"] - 40 * s,
                                 lan.pose["root_y"] - 60 * s)
            wallet_mode = "hand_lan"
            expressions = {"minh": ("happy", None), "lan": ("happy", None)}

        # ---- render ---------------------------------------------------
        scene.characters[0].world_pos = (anchor_x["minh"], 0.0, WORLD_Z)
        scene.characters[1].world_pos = (anchor_x["lan"], 0.0, WORLD_Z)
        chars = {"minh": minh, "lan": lan}
        joints_now.clear()

        def _draw(img, feet_xy, head_xy, height_px, anchor,
                  _chars=chars, _expr=expressions, _joints=joints_now):
            ch = _chars[anchor.label]
            d = ImageDraw.Draw(img, "RGBA")
            expr, blend = _expr[anchor.label]
            _joints[anchor.label] = draw_character_v3(
                d, ch, expression=expr, expression_blend=blend,
                view="profile")
            return _joints[anchor.label]

        img = render_frame(scene, W, H, draw_character=_draw)
        d = ImageDraw.Draw(img, "RGBA")

        # ---- wallet (drawn at the real hand / prop position) -----------
        if wallet_mode == "ground":
            wx, wy = WALLET_SX, WALLET_SY
        elif wallet_mode == "hand_minh":
            hx, hy = joints_now["minh"]["hand_r"]
            wx, wy = hx + 10, hy + 14
        elif wallet_mode == "hand_lan":
            hx, hy = joints_now["lan"]["hand_l"]
            wx, wy = hx - 10, hy + 14
        else:  # prop (handover midpoint)
            wx, wy = prop["x"], prop["y"]
        draw_wallet(d, wx, wy)

        # ---- caption bar ------------------------------------------------
        d.rectangle([0, H - 64, W, H], fill=(0, 0, 0, 140))
        d.text((28, H - 52),
               f"MOTION TEST v3  •  {seg_label}  •  {t:04.1f}s / {DURATION:.1f}s"
               f"  •  frame {fi + 1}/{N_FRAMES}",
               fill=(255, 255, 255, 255), font=font(30, bold=True))
        d.text((W - 560, H - 52), "PREMIUM_STICKMAN v3  •  renderer 2.5D",
               fill=(255, 211, 78, 255), font=font(26))

        # ---- per-frame rig validation ----------------------------------
        frame_violations = []
        for name, ch in chars.items():
            J = joints_now[name]
            frame_violations += [f"{name}: {v}" for v in
                                 check_bone_lengths(J, ch, tol=2.0)]
            # feet must never sink below the ground line
            for side in ("l", "r"):
                fy = J[f"foot_{side}"][1]
                if fy > GROUND_Y + 3:
                    frame_violations.append(
                        f"{name}: foot_{side} sinks {fy - GROUND_Y:.1f}px")
            # planted segments: both feet on the ground
            if seg in ("handover", "wave"):
                for side in ("l", "r"):
                    fy = J[f"foot_{side}"][1]
                    if abs(fy - GROUND_Y) > 3:
                        frame_violations.append(
                            f"{name}: foot_{side} off ground "
                            f"{fy - GROUND_Y:.1f}px in {seg}")
        if seg == "handover" and lt >= 1.2 - 1 / FPS:
            for who, hand in (("minh", "hand_r"), ("lan", "hand_l")):
                hx, hy = joints_now[who][hand]
                dist = math.hypot(hx - prop["x"], hy - prop["y"])
                if dist > 12:
                    frame_violations.append(
                        f"handover end: {who} {hand} {dist:.1f}px from wallet")
        if frame_violations:
            report["violations"].append({"frame": fi, "t": round(t, 3),
                                         "segment": seg,
                                         "issues": frame_violations})

        # ---- motion magnitude (proof frames are not static) ------------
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

        img.save(FRAMES / f"f{fi:04d}.png")
        if fi % 48 == 0 or fi == N_FRAMES - 1:
            print(f"  frame {fi + 1}/{N_FRAMES} t={t:.2f}s seg={seg} "
                  f"violations_so_far={len(report['violations'])}", flush=True)

    for name, vals in seg_motion.items():
        if vals:
            report["per_segment_motion"][name] = {
                "frames": len(vals),
                "mean_joint_displacement_px_per_frame": round(sum(vals) / len(vals), 3),
                "min_px": round(min(vals), 3),
                "max_px": round(max(vals), 3),
            }
    report["total_violation_frames"] = len(report["violations"])
    (OUT / "motion_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("motion report:", json.dumps(report["per_segment_motion"], indent=2))
    print("violation frames:", report["total_violation_frames"])

    # ---- parallax proof: same scene, 3 camera positions ---------------
    scene.characters[0].world_pos = (0.9, 0.0, WORLD_Z)
    scene.characters[1].world_pos = (1.7, 0.0, WORLD_Z)
    standing(minh, sx(0.9), facing=1)
    standing(lan, sx(1.7), facing=-1)
    chars = {"minh": minh, "lan": lan}

    def _draw2(img, feet_xy, head_xy, height_px, anchor):
        d = ImageDraw.Draw(img, "RGBA")
        draw_character_v3(d, chars[anchor.label], expression="happy",
                          view="profile")

    proof = render_proof_frames(scene, OUT / "proof_frames",
                                width=960, height=540, draw_character=_draw2)
    print("proof frames:", [str(p) for p in proof])
    # numeric parallax: near vs far point shift across the 3 cameras
    near_pt, far_pt = (1.35, 0.65, 2.8), (5.5, 2.5, -10.0)
    shifts = {}
    for name, dx in (("cam_left", -1.5), ("cam_center", 0.0),
                     ("cam_right", 1.5)):
        moved = CAM.moved(dpos=(dx, 0.0, 0.0), dtarget=(dx, 0.0, 0.0))
        nx, _, _, _ = moved.project(near_pt, 960, 540)
        fx2, _, _, _ = moved.project(far_pt, 960, 540)
        shifts[name] = {"near_crate_x": round(nx, 1),
                        "far_building_x": round(fx2, 1)}
    shot_report = {
        "take": "single continuous take, static camera",
        "camera": {"position": list(CAM.position), "target": list(CAM.target),
                   "fov_deg": CAM.fov_deg, "aspect": CAM.aspect},
        "segments": [{"name": n, "start": a, "end": b, "label": l}
                     for n, a, b, l in SEGMENTS],
        "characters": ["minh (male, #2E5FA3)", "lan (female, #47BD75)"],
        "world": scene.to_dict(),
        "parallax_proof_frames": [str(p) for p in proof],
        "parallax_pixel_shift_960px": shifts,
        "parallax_note": "Near crate corner (z=2.8) shifts more than far "
                         "building (z=-10.0) when the camera moves +-1.5: "
                         "real perspective, not a per-layer multiplier.",
        "motion_report": "motion_report.json",
        "status": "CHARACTER_ART_REVIEW_REQUIRED",
    }
    (OUT / "shot_report.json").write_text(
        json.dumps(shot_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("parallax shifts:", json.dumps(shifts, indent=2))
    print("DONE frames ->", FRAMES)


if __name__ == "__main__":
    main()
