"""Procedural skeletal & layered 2D stickman animation engine v3.0.

Preserves each character's original identity (head, hair, skin, torso, sash, ink)
while driving articulated tapered limbs, expressive facial acting (eyebrows,
pupils, highlights, varied mouth shapes, emotions), body acting, eye tracking,
blinking, lip-sync, and IK interactions without alpha-crossfade ghosting.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .character_design import (
    BodyProportions,
    DEFAULT_PROPORTIONS,
    DEFAULT_PERSONALITY,
    EmotionState,
    PersonalityProfile,
    apply_personality,
    draw_expressive_face,
    draw_foot,
    draw_hand,
    draw_smooth_joint,
    draw_tapered_limb,
    get_emotion_for_action,
)
from .character_interaction import solve_arm


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t)) - 1.0
    return 1.0 + 2.70158 * (t ** 3) + 1.70158 * (t ** 2)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def _draw_capsule(draw: ImageDraw.ImageDraw, p0: tuple[float, float], p1: tuple[float, float],
                  width: int, color: tuple[int, int, int, int]) -> None:
    """Draw a smooth limb segment with rounded joint caps (backward compatibility)."""
    draw.line((p0, p1), fill=color, width=width)
    r = width / 2.0
    for px, py in (p0, p1):
        draw.ellipse((px - r, py - r, px + r, py + r), fill=color)


def _solve_2bone(root: tuple[float, float], target: tuple[float, float],
                 l1: float, l2: float, bend_dir: int = 1) -> tuple[tuple[float, float], tuple[float, float]]:
    res = solve_arm(root, target, l1, l2, bend=bend_dir)
    return res["elbow"], res["wrist"]


@dataclass
class CharacterRigParts:
    head_clean: Image.Image
    torso_clean: Image.Image
    head_ratio: float
    torso_ratio: float
    leg_ratio: float
    skin_color: tuple[int, int, int]
    ink_color: tuple[int, int, int]
    eye_y_norm: float
    eye_dx_norm: float
    mouth_y_norm: float
    torso_width_norm: float
    decomposed: bool = True
    proportions: BodyProportions = field(default_factory=BodyProportions)
    personality: PersonalityProfile = field(default_factory=PersonalityProfile)


_RIG_CACHE: dict[int, CharacterRigParts] = {}


def extract_character_parts(sprite: Image.Image, default_ink: tuple[int, int, int] = (19, 17, 19)) -> CharacterRigParts:
    """Automatically decompose a VEBAY stickman sprite into reusable identity parts."""
    key = id(sprite)
    if key in _RIG_CACHE:
        return _RIG_CACHE[key]

    rgba = sprite.convert("RGBA")
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 20)
    if len(ys) == 0:
        parts = CharacterRigParts(
            rgba, rgba, 0.28, 0.34, 0.34, (255, 228, 188), default_ink,
            0.52, 0.16, 0.72, 0.45, False
        )
        _RIG_CACHE[key] = parts
        return parts

    y_min, y_max = int(ys.min()), int(ys.max())
    x_min, x_max = int(xs.min()), int(xs.max())
    body_h = max(1, y_max - y_min)

    # Locate neck gap between head and torso (typically 22%..48% down from top).
    search_start = y_min + int(body_h * 0.22)
    search_end = y_min + int(body_h * 0.48)
    row_alpha = alpha[search_start:search_end, x_min:x_max + 1].sum(axis=1)
    if len(row_alpha) == 0:
        parts = CharacterRigParts(
            rgba, rgba, 0.28, 0.34, 0.34, (255, 228, 188), default_ink,
            0.52, 0.16, 0.72, 0.45, False
        )
        _RIG_CACHE[key] = parts
        return parts

    neck_rel = int(np.argmin(row_alpha))
    neck_y = search_start + neck_rel

    # Find colored torso region below neck_y (non-dark, opaque pixels).
    rgb = arr[:, :, :3].astype(np.int32)
    bright = rgb.max(axis=2)
    below_mask = (alpha > 128) & (bright > 55)
    below_mask[:neck_y + 2, :] = False
    tys, txs = np.where(below_mask)
    if len(tys) < 20:
        parts = CharacterRigParts(
            rgba, rgba, 0.28, 0.34, 0.34, (255, 228, 188), default_ink,
            0.52, 0.16, 0.72, 0.45, False
        )
        _RIG_CACHE[key] = parts
        return parts

    ty0, ty1 = int(tys.min()), int(tys.max())
    tx0, tx1 = int(txs.min()), int(txs.max())
    torso_w = max(8, tx1 - tx0)
    outline_pad = max(3, int(torso_w * 0.13))

    # Extract clean head crop and sample skin + ink colors.
    head_crop = rgba.crop((x_min, y_min, x_max + 1, neck_y + 1))
    h_arr = np.array(head_crop)
    h_alpha = h_arr[:, :, 3] > 128
    h_bright = h_arr[:, :, :3].max(axis=2)
    skin_mask = h_alpha & (h_bright > 140)
    if skin_mask.sum() > 15:
        skin_rgb = np.median(h_arr[:, :, :3][skin_mask], axis=0)
        skin_color = (int(skin_rgb[0]), int(skin_rgb[1]), int(skin_rgb[2]))
    else:
        skin_color = (255, 228, 188)

    ink_mask = h_alpha & (h_bright < 55)
    if ink_mask.sum() > 15:
        ink_rgb = np.median(h_arr[:, :, :3][ink_mask], axis=0)
        ink_color = (int(ink_rgb[0]), int(ink_rgb[1]), int(ink_rgb[2]))
    else:
        ink_color = default_ink

    # Find face bounding area (skin region inside head) to paint clean face plate for live eyes/mouth.
    sys_idx, sxs_idx = np.where(skin_mask)
    hw, hh = head_crop.size
    if len(sys_idx) > 15:
        fy0, fy1 = int(sys_idx.min()), int(sys_idx.max())
        fx0, fx1 = int(sxs_idx.min()), int(sxs_idx.max())
        eye_y = (fy0 + (fy1 - fy0) * 0.43) / hh
        mouth_y = (fy0 + (fy1 - fy0) * 0.70) / hh
        eye_dx = ((fx1 - fx0) * 0.20) / hw
        # Paint over static inner eyes & mouth on head_clean so live expressive facial rig renders cleanly.
        head_clean = head_crop.copy()
        draw_h = ImageDraw.Draw(head_clean)
        face_cx = (fx0 + fx1) / 2.0
        face_w = fx1 - fx0
        face_h = fy1 - fy0
        # Erase inner eye dots and mouth only (keep outer outline & hair untouched).
        draw_h.ellipse((face_cx - face_w * 0.36, fy0 + face_h * 0.24,
                        face_cx + face_w * 0.36, fy0 + face_h * 0.86),
                       fill=(*skin_color, 255))
    else:
        head_clean = head_crop
        eye_y, eye_dx, mouth_y = 0.50, 0.18, 0.72

    # Extract clean pill torso (mask out static arms/legs outside the pill silhouette).
    cx0 = max(0, tx0 - outline_pad)
    cy0 = max(0, ty0 - outline_pad)
    cx1 = min(rgba.width, tx1 + outline_pad + 1)
    cy1 = min(rgba.height, ty1 + outline_pad + 1)
    torso_crop = rgba.crop((cx0, cy0, cx1, cy1))
    tw, th = torso_crop.size
    pill_mask = Image.new("L", (tw, th), 0)
    pm_draw = ImageDraw.Draw(pill_mask)
    pm_draw.rounded_rectangle((0, 0, tw - 1, th - 1), radius=max(4, tw // 2), fill=255)
    torso_clean = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    torso_clean.paste(torso_crop, (0, 0), mask=pill_mask)

    head_ratio = head_clean.height / body_h
    torso_ratio = torso_clean.height / body_h
    leg_ratio = max(0.26, (y_max - (cy1 - 2)) / body_h)
    torso_width_norm = tw / max(1, x_max - x_min)

    parts = CharacterRigParts(
        head_clean=head_clean,
        torso_clean=torso_clean,
        head_ratio=head_ratio,
        torso_ratio=torso_ratio,
        leg_ratio=leg_ratio,
        skin_color=skin_color,
        ink_color=ink_color,
        eye_y_norm=eye_y,
        eye_dx_norm=eye_dx,
        mouth_y_norm=mouth_y,
        torso_width_norm=torso_width_norm,
        decomposed=True,
    )
    _RIG_CACHE[key] = parts
    return parts


def _action_pose_params(action: str, phase_t: float, frame: int, fps: int,
                        amplitude: float, anim_prof: dict[str, Any],
                        personality: PersonalityProfile | None = None) -> dict[str, float]:
    """Compute canonical joint angles & offsets for any action with personality modifiers."""
    t_sec = frame / max(1, fps)
    breath = math.sin(2.0 * math.pi * float(anim_prof["idle_breath_hz"]) * t_sec)
    nod = float(anim_prof["idle_head_nod_deg"]) * amplitude * math.sin(t_sec * 9.0)

    params = {
        "pelvis_dy": breath * float(anim_prof["idle_breath_amp"]),
        "torso_lean": breath * 0.8,
        "head_tilt": nod + breath * 0.7,
        "l_arm_upper_deg": 18.0 + breath * 2.0,
        "l_arm_lower_deg": 24.0,
        "r_arm_upper_deg": -18.0 - breath * 2.0,
        "r_arm_lower_deg": -24.0,
        "l_foot_dx": -0.22,
        "l_foot_dy": 0.0,
        "r_foot_dx": 0.22,
        "r_foot_dy": 0.0,
        "mouth_emotion": 0.2,
        "eye_scale": 1.0,
    }

    if action == "walk":
        hz = float(anim_prof["walk_cycle_hz"])
        phi = 2.0 * math.pi * hz * t_sec
        stride = float(anim_prof["walk_stride_ratio"]) * 1.45
        bob = float(anim_prof["walk_bob_ratio"])
        arm_swing = float(anim_prof["walk_arm_swing_deg"])

        l_sin = math.sin(phi)
        r_sin = math.sin(phi + math.pi)
        # Preserve a readable two-leg silhouette instead of allowing an X-cross.
        swing = math.cos(phi)
        params["l_foot_dx"] = -0.08 - stride * 0.72 * max(0.0, swing)
        params["r_foot_dx"] = 0.08 + stride * 0.72 * max(0.0, -swing)
        params["l_foot_dy"] = max(0.0, l_sin) * 0.14
        params["r_foot_dy"] = max(0.0, r_sin) * 0.14
        params["pelvis_dy"] = abs(math.cos(phi)) * bob
        params["torso_lean"] = float(anim_prof["walk_lean_deg"]) + 1.2 * math.sin(phi * 2.0)
        params["head_tilt"] = -1.5 + 1.5 * math.sin(phi * 2.0) + nod
        params["l_arm_upper_deg"] = arm_swing * math.cos(phi)
        params["l_arm_lower_deg"] = 22.0 + 14.0 * max(0.0, math.cos(phi))
        params["r_arm_upper_deg"] = arm_swing * math.cos(phi + math.pi)
        params["r_arm_lower_deg"] = -22.0 - 14.0 * max(0.0, math.cos(phi + math.pi))

    elif action == "run":
        phi = 2.0 * math.pi * 3.05 * t_sec
        swing = math.cos(phi)
        flight = max(0.0, -math.sin(phi * 2.0))
        params["l_foot_dx"] = -0.10 - 0.27 * max(0.0, swing)
        params["r_foot_dx"] = 0.10 + 0.27 * max(0.0, -swing)
        params["l_foot_dy"] = max(0.0, math.sin(phi)) * .23 + flight * .035
        params["r_foot_dy"] = max(0.0, -math.sin(phi)) * .23 + flight * .035
        params["pelvis_dy"] = .025 + flight * .045
        params["torso_lean"] = 14.0 + 2.5 * math.sin(phi * 2.0)
        params["head_tilt"] = -5.0 + 2.0 * math.sin(phi * 2.0) + nod
        params["l_arm_upper_deg"] = 48.0 * swing
        params["r_arm_upper_deg"] = -48.0 * swing
        params["l_arm_lower_deg"] = 48.0 + 28.0 * max(0.0, swing)
        params["r_arm_lower_deg"] = -48.0 - 28.0 * max(0.0, -swing)
        params["mouth_emotion"] = .35

    elif action == "weight_shift":
        settle = ease_in_out(min(1.0, phase_t / .3))
        params["pelvis_dy"] = -.018 * math.sin(math.pi * settle)
        params["torso_lean"] = 6.0 * settle
        params["head_tilt"] = -5.0 * settle
        params["l_foot_dx"], params["r_foot_dx"] = -.28, .14

    elif action == "anticipate_run":
        load = ease_in_out(min(1.0, phase_t / .24))
        params["pelvis_dy"] = -.055 * load
        params["torso_lean"] = 13.0 * load
        params["head_tilt"] = -7.0 * load
        params["l_arm_upper_deg"] = 35.0 * load
        params["r_arm_upper_deg"] = -52.0 * load
        params["l_foot_dx"], params["r_foot_dx"] = -.25, .12

    elif action == "sudden_stop":
        stop = ease_out_back(min(1.0, phase_t / .22))
        params["pelvis_dy"] = -.04 * (1.0 - min(1.0, stop))
        params["torso_lean"] = 24.0 - 12.0 * min(1.0, stop)
        params["head_tilt"] = 9.0
        params["l_foot_dx"], params["r_foot_dx"] = -.33, .32
        params["l_arm_upper_deg"], params["r_arm_upper_deg"] = 80.0, -62.0

    elif action in ("impact", "recoil"):
        hit = math.sin(math.pi * min(1.0, phase_t / .22))
        params["pelvis_dy"] = .025 * hit
        params["torso_lean"] = -18.0 * hit
        params["head_tilt"] = -16.0 * hit
        params["l_arm_upper_deg"] = 105.0 + 18.0 * hit
        params["r_arm_upper_deg"] = -105.0 - 18.0 * hit
        params["l_arm_lower_deg"], params["r_arm_lower_deg"] = 38.0, -38.0
        params["l_foot_dx"], params["r_foot_dx"] = -.30, .30
        params["mouth_emotion"], params["eye_scale"] = 1.0, 1.3

    elif action == "lose_balance":
        wobble = math.sin(min(1.0, phase_t / .5) * math.pi * 1.5)
        params["pelvis_dy"] = -.025 * abs(wobble)
        params["torso_lean"] = 23.0 * wobble
        params["head_tilt"] = -12.0 * wobble
        params["l_arm_upper_deg"], params["r_arm_upper_deg"] = 120.0, -132.0
        params["l_foot_dx"], params["r_foot_dx"] = -.36, .22
        params["mouth_emotion"] = .9

    elif action == "pivot":
        turn = ease_in_out(min(1.0, phase_t / .32))
        params["pelvis_dy"] = -.035 * math.sin(math.pi * turn)
        params["torso_lean"] = 9.0 * math.sin(math.pi * turn)
        params["head_tilt"] = -10.0 * (1.0 - turn)
        params["l_foot_dx"], params["r_foot_dx"] = -.08, .26
        params["l_arm_upper_deg"], params["r_arm_upper_deg"] = 42.0, -28.0

    elif action == "look":
        params["torso_lean"] = 3.5
        params["head_tilt"] = -4.5 + nod
        params["l_arm_upper_deg"] = 28.0
        params["l_arm_lower_deg"] = 58.0
        params["r_arm_upper_deg"] = -14.0
        params["r_arm_lower_deg"] = -18.0
        params["mouth_emotion"] = 0.05

    elif action == "point":
        params["torso_lean"] = 5.0
        params["head_tilt"] = -2.0 + nod
        params["l_arm_upper_deg"] = 22.0
        params["l_arm_lower_deg"] = 40.0
        params["r_arm_upper_deg"] = -78.0
        params["r_arm_lower_deg"] = -10.0
        params["mouth_emotion"] = 0.35

    elif action in ("reach", "press"):
        params["torso_lean"] = 7.5
        params["head_tilt"] = 3.0 + nod
        params["l_arm_upper_deg"] = 24.0
        params["l_arm_lower_deg"] = 28.0
        params["r_arm_upper_deg"] = -65.0
        params["r_arm_lower_deg"] = -15.0
        params["mouth_emotion"] = 0.0

    elif action in ("react", "surprise"):
        pop = math.sin(math.pi * min(1.0, phase_t / 0.25))
        params["pelvis_dy"] = 0.045 * pop
        params["torso_lean"] = -6.0 * (0.6 + 0.4 * pop)
        params["head_tilt"] = -8.0 * (0.6 + 0.4 * pop)
        params["l_arm_upper_deg"] = 128.0 + 12.0 * pop
        params["l_arm_lower_deg"] = 32.0
        params["r_arm_upper_deg"] = -128.0 - 12.0 * pop
        params["r_arm_lower_deg"] = -32.0
        params["l_foot_dx"] = -0.27
        params["r_foot_dx"] = 0.27
        params["mouth_emotion"] = 1.0
        params["eye_scale"] = 1.25

    elif action == "recover":
        settle = ease_out_back(min(1.0, phase_t / 0.35))
        params["pelvis_dy"] = (1.0 - settle) * 0.02
        params["torso_lean"] = lerp(-5.0, 0.0, settle)
        params["l_arm_upper_deg"] = lerp(90.0, 18.0, settle)
        params["r_arm_upper_deg"] = lerp(-90.0, -18.0, settle)
        params["mouth_emotion"] = 0.4

    elif action == "think":
        params["torso_lean"] = -2.0
        params["head_tilt"] = -5.0 + nod
        params["l_arm_upper_deg"] = 30.0
        params["l_arm_lower_deg"] = 65.0
        params["r_arm_upper_deg"] = -45.0
        params["r_arm_lower_deg"] = -95.0
        params["mouth_emotion"] = 0.0

    elif action == "wave":
        wave_cycle = math.sin(t_sec * 8.0)
        params["torso_lean"] = 1.5
        params["head_tilt"] = 3.0 + nod
        params["l_arm_upper_deg"] = 15.0
        params["l_arm_lower_deg"] = 20.0
        params["r_arm_upper_deg"] = -110.0
        params["r_arm_lower_deg"] = -50.0 + wave_cycle * 25.0
        params["mouth_emotion"] = 0.6

    elif action == "shrug":
        params["pelvis_dy"] = 0.015
        params["torso_lean"] = 0.0
        params["head_tilt"] = -4.0 + nod
        params["l_arm_upper_deg"] = 55.0
        params["l_arm_lower_deg"] = 70.0
        params["r_arm_upper_deg"] = -55.0
        params["r_arm_lower_deg"] = -70.0
        params["mouth_emotion"] = 0.1

    elif action == "cross_arms":
        params["torso_lean"] = -1.0
        params["head_tilt"] = 2.0 + nod
        params["l_arm_upper_deg"] = 40.0
        params["l_arm_lower_deg"] = 85.0
        params["r_arm_upper_deg"] = -40.0
        params["r_arm_lower_deg"] = -85.0
        params["mouth_emotion"] = 0.2

    if personality:
        params = apply_personality(params, personality, action)

    return params


def render_animated_character(
    canvas: Image.Image,
    sprite: Image.Image,
    anchor_x: float,
    anchor_y: float,
    width_px: int,
    action: str,
    next_action: str | None,
    blend: float,
    phase_t: float,
    facing: str,
    frame: int,
    fps: int,
    amplitude: float,
    profile: dict[str, Any],
    ik_target: tuple[float, float] | None = None,
    look_target: tuple[float, float] | None = None,
    light_color: tuple[int, int, int] = (255, 255, 255),
    light_gain: float = 0.0,
    warmth: float = 0.0,
    centered: bool = False,
    emotion_override: EmotionState | None = None,
) -> None:
    """Render articulated VEBAY stickman with expressive design v3.0 onto canvas."""
    parts = extract_character_parts(sprite, tuple(profile["character"]["default_ink"]))
    anim_prof = profile["animation"]
    char_prof = profile["character"]
    props = parts.proportions
    pers = parts.personality

    # Compute & blend skeletal pose parameters (NO alpha crossfade ghosting!).
    p_cur = _action_pose_params(action, phase_t, frame, fps, amplitude, anim_prof, pers)
    if next_action and blend > 0.0:
        p_nxt = _action_pose_params(next_action, 0.0, frame, fps, amplitude, anim_prof, pers)
        b = ease_in_out(blend)
        pose = {k: lerp(p_cur[k], p_nxt[k], b) for k in p_cur}
        pose["pelvis_dy"] -= float(anim_prof["anticipation_squash"]) * 0.35 * math.sin(math.pi * b)
    else:
        pose = p_cur

    char_h = max(48, round(width_px * 1.95))
    stroke = max(3, round(width_px * float(char_prof["stroke_width_ratio"])))
    ink = (*parts.ink_color, 255)
    facing_sign = -1.0 if facing == "left" else 1.0

    # Ground anchor: if centered (no 3D floor anchor), place feet below center.
    foot_y = anchor_y + (char_h * 0.48 if centered else 0.0)
    foot_x = anchor_x

    # Torso lean toward IK target when reaching/pressing/pointing.
    if ik_target is not None:
        dx_target = ik_target[0] - foot_x
        lean_add = max(-float(anim_prof["body_lean_max_deg"]),
                       min(float(anim_prof["body_lean_max_deg"]), dx_target / max(1.0, width_px) * 9.0))
        pose["torso_lean"] += lean_add * facing_sign

    # Scale torso & head preserving original character proportions.
    torso_h = max(20, round(char_h * parts.torso_ratio))
    torso_w = max(14, round(torso_h * (parts.torso_clean.width / max(1, parts.torso_clean.height))))
    head_h = max(18, round(char_h * parts.head_ratio))
    head_w = max(18, round(head_h * (parts.head_clean.width / max(1, parts.head_clean.height))))
    leg_len = max(18, round(char_h * parts.leg_ratio))
    arm_upper_len = max(12, round(torso_h * 0.58))
    arm_lower_len = max(12, round(torso_h * 0.54))

    # Tapered limb widths for professional cartoon silhouette
    leg_w_thigh = max(stroke + 2, round(stroke * 1.35))
    leg_w_knee = max(stroke + 1, round(stroke * 1.15))
    leg_w_ankle = max(stroke, round(stroke * 0.90))

    arm_w_shoulder = max(stroke + 1, round(stroke * 1.25))
    arm_w_elbow = max(stroke, round(stroke * 1.05))
    arm_w_wrist = max(2, round(stroke * 0.85))

    # Pelvis position above ground.
    pelvis_x = foot_x
    pelvis_y = foot_y - leg_len * 0.94 - pose["pelvis_dy"] * char_h

    lean_rad = math.radians(pose["torso_lean"] * facing_sign)
    sin_l, cos_l = math.sin(lean_rad), math.cos(lean_rad)

    torso_top_x = pelvis_x + sin_l * torso_h
    torso_top_y = pelvis_y - cos_l * torso_h
    torso_cx = (pelvis_x + torso_top_x) / 2.0
    torso_cy = (pelvis_y + torso_top_y) / 2.0

    # Draw onto a local padded RGBA layer so lighting/tint applies cleanly to the whole actor.
    pad = round(char_h * 1.15)
    ox, oy = round(foot_x - pad), round(foot_y - pad * 1.45)
    layer = Image.new("RGBA", (pad * 2, round(pad * 1.85)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    def L(pt: tuple[float, float]) -> tuple[float, float]:
        return (pt[0] - ox, pt[1] - oy)

    # 1. Articulated Legs with tapered Bezier limbs, smooth knees & wedge shoe feet.
    hip_spread = torso_w * 0.28
    for side, dx_norm, dy_norm in ((-1, pose["l_foot_dx"], pose["l_foot_dy"]),
                                   (1, pose["r_foot_dx"], pose["r_foot_dy"])):
        hip = (pelvis_x + side * hip_spread * cos_l, pelvis_y + side * hip_spread * sin_l)
        # Keep screen-space leg lanes stable when the actor turns. Flipping the
        # longitudinal offsets made the legs swap lanes and form an X.
        fx = foot_x + dx_norm * width_px
        fy = foot_y - dy_norm * char_h
        # A screen-space knee lane keeps the silhouette readable through turns
        # and prevents the solver choosing the opposite leg's branch.
        ankle = (fx, fy)
        knee = ((hip[0] + fx) * .5 + side * width_px * .075,
                (hip[1] + fy) * .5 - abs(dx_norm) * char_h * .025)

        # Tapered thigh (hip -> knee) with subtle curve
        draw_tapered_limb(draw, L(hip), L(knee), leg_w_thigh, leg_w_knee, ink, curvature=2.0 * facing_sign)
        draw_smooth_joint(draw, L(knee), leg_w_knee * 0.55, ink, roundness=0.7)
        # Tapered calf (knee -> ankle)
        draw_tapered_limb(draw, L(knee), L(ankle), leg_w_knee, leg_w_ankle, ink, curvature=1.2 * facing_sign)
        # Wedge shoe foot
        foot_size = max(stroke * 2.2, width_px * 0.08)
        draw_foot(draw, L(ankle), facing_sign, foot_size, ink, foot_shape="wedge", is_grounded=(dy_norm < 0.03))

    # 2. Back Arm (left/trailing arm with tapered Bezier & mitten hand).
    sh_y_offset = torso_h * 0.14
    l_shoulder = (torso_top_x - sin_l * sh_y_offset - torso_w * 0.42 * cos_l,
                  torso_top_y + cos_l * sh_y_offset - torso_w * 0.42 * sin_l)
    r_shoulder = (torso_top_x - sin_l * sh_y_offset + torso_w * 0.42 * cos_l,
                  torso_top_y + cos_l * sh_y_offset + torso_w * 0.42 * sin_l)
    if facing_sign < 0:
        l_shoulder, r_shoulder = r_shoulder, l_shoulder

    def draw_fk_arm(shoulder: tuple[float, float], upper_deg: float, lower_deg: float) -> None:
        u_rad = math.radians(upper_deg * facing_sign) + lean_rad
        elbow = (shoulder[0] - math.sin(u_rad) * arm_upper_len,
                 shoulder[1] + math.cos(u_rad) * arm_upper_len)
        l_rad = u_rad + math.radians(lower_deg * facing_sign)
        wrist = (elbow[0] - math.sin(l_rad) * arm_lower_len,
                 elbow[1] + math.cos(l_rad) * arm_lower_len)

        # Tapered upper arm
        draw_tapered_limb(draw, L(shoulder), L(elbow), arm_w_shoulder, arm_w_elbow, ink, curvature=1.5 * facing_sign)
        draw_smooth_joint(draw, L(elbow), arm_w_elbow * 0.55, ink, roundness=0.6)
        # Tapered forearm
        draw_tapered_limb(draw, L(elbow), L(wrist), arm_w_elbow, arm_w_wrist, ink, curvature=1.0 * facing_sign)
        # Mitten hand oriented with forearm direction
        hand_size = max(stroke * 1.5, width_px * 0.065)
        draw_hand(draw, L(wrist), l_rad, hand_size, ink, hand_shape="mitten")

    draw_fk_arm(l_shoulder, pose["l_arm_upper_deg"], pose["l_arm_lower_deg"])

    # 3. Torso (exact character identity pill + sash, rotated by lean, with shoulder socket caps).
    torso_sprite = parts.torso_clean.resize((torso_w, torso_h), Image.Resampling.LANCZOS)
    if facing == "left":
        torso_sprite = torso_sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    torso_rot = torso_sprite.rotate(-pose["torso_lean"] * facing_sign, Image.Resampling.BICUBIC, expand=True)
    tc_local = L((torso_cx, torso_cy))
    layer.alpha_composite(torso_rot, (round(tc_local[0] - torso_rot.width / 2),
                                      round(tc_local[1] - torso_rot.height / 2)))

    # Subtle shoulder sockets connecting limbs to torso naturally
    draw_smooth_joint(draw, L(l_shoulder), arm_w_shoulder * 0.5, ink, roundness=0.8)
    draw_smooth_joint(draw, L(r_shoulder), arm_w_shoulder * 0.5, ink, roundness=0.8)

    # 4. Head + Expressive Cartoon Facial Rig v3.0 (Eyebrows, Pupils, Highlights, Mouth Expressions).
    head_sprite = parts.head_clean.resize((head_w, head_h), Image.Resampling.LANCZOS)
    if facing == "left":
        head_sprite = head_sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    h_draw = ImageDraw.Draw(head_sprite)
    t_sec = frame / max(1, fps)
    blink_period = float(anim_prof["blink_interval_sec"])
    blink_dur = float(anim_prof["blink_duration_sec"])
    is_blinking = ((t_sec + 1.2) % blink_period) < blink_dur

    # Eye tracking offset toward look_target or ik_target
    gaze_target = look_target or ik_target
    gaze_dx, gaze_dy = 0.0, 0.0
    if anim_prof.get("eye_tracking", True) and gaze_target is not None:
        gx = (gaze_target[0] - torso_top_x) / max(1.0, width_px * 2.5)
        gy = (gaze_target[1] - (torso_top_y - head_h * 0.5)) / max(1.0, width_px * 2.5)
        gaze_dx = max(-1.0, min(1.0, gx)) * head_w * 0.04
        gaze_dy = max(-1.0, min(1.0, gy)) * head_h * 0.03
    else:
        gaze_dx = facing_sign * head_w * 0.018

    # Determine expressive emotion for current action
    emotion = emotion_override or get_emotion_for_action(action, pers)
    talk_open = max(0.0, (amplitude - 0.14) / 0.86) if anim_prof.get("facial_lip_sync", True) else 0.0

    # Draw expressive face with eyebrows, pupils, specular highlights, and emotion mouth
    draw_expressive_face(
        draw=h_draw,
        head_w=head_w,
        head_h=head_h,
        skin_color=parts.skin_color,
        ink_color=parts.ink_color,
        emotion=emotion,
        eye_y_norm=parts.eye_y_norm,
        eye_dx_norm=parts.eye_dx_norm,
        mouth_y_norm=parts.mouth_y_norm,
        gaze_dx=gaze_dx,
        gaze_dy=gaze_dy,
        is_blinking=is_blinking,
        talk_open=talk_open,
        proportions=props,
    )

    head_rot = head_sprite.rotate(-(pose["torso_lean"] + pose["head_tilt"]) * facing_sign,
                                  Image.Resampling.BICUBIC, expand=True)
    gap = char_h * float(char_prof["head_torso_gap_ratio"])
    head_cx = torso_top_x + sin_l * (gap + head_h * 0.5)
    head_cy = torso_top_y - cos_l * (gap + head_h * 0.5)
    hc_local = L((head_cx, head_cy))
    layer.alpha_composite(head_rot, (round(hc_local[0] - head_rot.width / 2),
                                     round(hc_local[1] - head_rot.height / 2)))

    # 5. Front Arm (IK toward target when pressing/reaching, else FK acting).
    if ik_target is not None:
        reach_max = (arm_upper_len + arm_lower_len) * 0.96
        dx, dy = ik_target[0] - r_shoulder[0], ik_target[1] - r_shoulder[1]
        dist = math.hypot(dx, dy)
        clamped_target = ik_target
        if dist > reach_max and dist > 1e-6:
            clamped_target = (r_shoulder[0] + dx / dist * reach_max,
                              r_shoulder[1] + dy / dist * reach_max)
        elbow, wrist = _solve_2bone(r_shoulder, clamped_target, arm_upper_len, arm_lower_len,
                                    bend_dir=int(facing_sign))
        draw_tapered_limb(draw, L(r_shoulder), L(elbow), arm_w_shoulder, arm_w_elbow, ink, curvature=1.2 * facing_sign)
        draw_smooth_joint(draw, L(elbow), arm_w_elbow * 0.55, ink, roundness=0.6)
        draw_tapered_limb(draw, L(elbow), L(wrist), arm_w_elbow, arm_w_wrist, ink, curvature=0.8 * facing_sign)
        hand_angle = math.atan2(wrist[0] - elbow[0], wrist[1] - elbow[1])
        hand_size = max(stroke * 1.5, width_px * 0.065)
        draw_hand(draw, L(wrist), hand_angle, hand_size, ink, hand_shape="mitten")
    else:
        draw_fk_arm(r_shoulder, pose["r_arm_upper_deg"], pose["r_arm_lower_deg"])

    # Apply scene lighting & warmth tint to the whole composed character cleanly.
    if warmth > 0:
        mixed = Image.blend(layer.convert("RGB"), Image.new("RGB", layer.size, (255, 178, 103)), warmth)
        mixed.putalpha(layer.getchannel("A"))
        layer = mixed
    if light_gain > 0:
        max_gain = float(profile["lighting"]["character_tint_max_gain"])
        gain = max(0.0, min(max_gain, light_gain))
        arr = np.array(layer, dtype=np.float32)
        rgb = arr[:, :, :3]
        lum = rgb.max(axis=2, keepdims=True)
        ink_weight = np.clip((lum - 40.0) / 80.0, 0.25, 1.0)
        tint = np.array(light_color, dtype=np.float32).reshape(1, 1, 3)
        arr[:, :, :3] = np.clip(rgb * (1.0 - gain * ink_weight) + tint * (gain * ink_weight), 0, 255)
        layer = Image.fromarray(arr.astype(np.uint8))

    canvas.alpha_composite(layer, (ox, oy))
