"""CharacterPerformanceSystem: VaryAstronautRig (8 expressions, 10 IK poses, eye_gaze, blink), CountryActor & EntityActor props."""
from __future__ import annotations

import math
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from engine.character_design import EMOTION_LIBRARY
from engine.character_interaction import solve_arm
from engine.curious_earth_tokens import hex_to_rgb, rgb


def _rgba(token: str, alpha: float = 1.0, scale: int = 255) -> tuple[int, int, int, int]:
    r, g, b = rgb(token)
    return (r, g, b, max(0, min(255, round(scale * max(0.0, min(1.0, alpha))))))


def _paste_supersampled(canvas: Image.Image, hi: Image.Image, dest_x: int, dest_y: int) -> None:
    tw = max(1, hi.width // 2)
    th = max(1, hi.height // 2)
    sprite = hi.resize((tw, th), Image.Resampling.LANCZOS)
    canvas.alpha_composite(sprite, (int(dest_x), int(dest_y)))


def compute_eye_gaze_offset(
    actor_xy: tuple[float, float],
    focal_xy: tuple[float, float] | None,
    max_shift_ratio: float = 0.24,
) -> tuple[float, float]:
    """Compute unit-scaled normalized pupil offset locked onto the beat's focal_subject."""
    if focal_xy is None:
        return (0.0, 0.0)
    dx = float(focal_xy[0]) - float(actor_xy[0])
    dy = float(focal_xy[1]) - float(actor_xy[1])
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        return (0.0, 0.0)
    # Saturate smoothly within a quarter canvas diagonal
    mag = min(1.0, dist / 220.0) * max_shift_ratio
    return (dx / dist * mag, dy / dist * mag)


def _draw_facial_expression(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    eye_span: float,
    s: float,
    *,
    expression: str,
    gaze: tuple[float, float],
    is_blinking: bool,
    dark_visor: bool,
    alpha: float,
) -> None:
    """Draw readable cartoon eyes, eyebrows, mouth, and comic cues tuned for mobile silhouette."""
    expr = str(expression or "neutral").lower()
    emo_state = EMOTION_LIBRARY.get(
        {"surprised": "shocked", "proud": "happy", "annoyed": "angry", "relieved": "confident"}.get(expr, expr),
        EMOTION_LIBRARY["neutral"],
    )
    white = _rgba("cream_card", alpha)
    ink = _rgba("ink_navy", alpha)
    eye_bg = white
    pupil_col = ink
    brow_col = _rgba("sun_gold", alpha) if dark_visor else ink
    mouth_col = white if dark_visor else ink
    coral = _rgba("coral_pop", alpha)
    cyan = _rgba("coastal_glow", alpha)

    eye_r = max(3.5, s * 0.088 * (1.24 if expr == "surprised" else (0.92 if expr in {"annoyed", "skeptical"} else 1.0)))
    gx = gaze[0] * eye_r * 1.15
    gy = gaze[1] * eye_r * 1.05
    lw = max(2, round(s * 0.042))

    for side in (-1, 1):
        ex = cx + side * eye_span
        ey = cy - s * 0.03
        # Eyebrow angle & height
        ang = emo_state.eyebrow_angle * 0.25
        if expr == "curious":
            brow_lift = s * (0.14 if side == 1 else 0.09)
            ang = 0.22 * side
        elif expr == "skeptical":
            brow_lift = s * (0.14 if side == 1 else 0.08)
            ang = -0.20 if side == -1 else 0.26
        elif expr == "worried":
            brow_lift = s * 0.10
            ang = -0.28 * side
        elif expr == "annoyed":
            brow_lift = s * 0.075
            ang = 0.34 * side
        elif expr == "surprised":
            brow_lift = s * 0.165
            ang = 0.0
        else:
            brow_lift = s * 0.12
            ang = 0.10 * side if expr in {"proud", "relieved"} else 0.0

        by = ey - brow_lift
        bw = eye_r * 1.25
        draw.line(
            [(ex - bw, by - ang * bw * 0.6), (ex + bw, by + ang * bw * 0.6)],
            fill=brow_col, width=max(2, round(s * 0.038)),
        )

        if is_blinking or expr == "relieved":
            # Curved happy/closed eyelid arc
            arc_y0 = ey - eye_r * 0.35
            arc_y1 = ey + eye_r * 0.55
            start_deg, end_deg = (195, 345) if expr == "relieved" else (15, 165)
            draw.arc((ex - eye_r, arc_y0, ex + eye_r, arc_y1), start_deg, end_deg, fill=eye_bg, width=lw)
            continue

        if expr == "proud":
            draw.arc((ex - eye_r, ey - eye_r * 0.55, ex + eye_r, ey + eye_r * 0.75), 185, 355, fill=eye_bg, width=max(3, lw + 1))
            continue

        # Sclera oval
        squash_y = 0.68 if (expr == "skeptical" and side == -1) or expr == "annoyed" else (1.18 if expr == "surprised" else 1.0)
        er_y = eye_r * squash_y
        draw.ellipse((ex - eye_r, ey - er_y, ex + eye_r, ey + er_y), fill=eye_bg, outline=ink, width=max(1, lw // 2))
        if expr == "annoyed":
            draw.rectangle((ex - eye_r - 1, ey - er_y - 1, ex + eye_r + 1, ey - er_y * 0.15), fill=(26, 86, 138, round(240 * alpha)) if dark_visor else _rgba("cream_card", alpha))
        # Target-locked pupil + catchlight sparkle
        pr = max(1.8, eye_r * (0.44 if expr == "surprised" else 0.58))
        px = max(ex - eye_r + pr + 1, min(ex + eye_r - pr - 1, ex + gx))
        py = max(ey - er_y + pr + 1, min(ey + er_y - pr - 1, ey + gy))
        draw.ellipse((px - pr, py - pr, px + pr, py + pr), fill=pupil_col)
        draw.ellipse((px - pr * 0.45, py - pr * 0.55, px + pr * 0.05, py - pr * 0.05), fill=white)

    # Mouth inside lower visor
    my = cy + s * 0.145
    mw = s * 0.12
    if expr in {"proud", "relieved"}:
        draw.arc((cx - mw * 1.1, my - s * 0.07, cx + mw * 1.1, my + s * 0.09), 12, 168, fill=mouth_col, width=max(2, lw))
    elif expr == "surprised":
        draw.ellipse((cx - mw * 0.48, my - s * 0.055, cx + mw * 0.48, my + s * 0.075), fill=coral, outline=mouth_col, width=max(1, lw // 2))
    elif expr in {"worried", "annoyed"}:
        draw.arc((cx - mw, my - s * 0.01, cx + mw, my + s * 0.11), 195, 345, fill=mouth_col, width=max(2, lw))
        if expr == "worried":
            # Cartoon sweat drop at upper-right temple
            sx_d, sy_d = cx + eye_span + s * 0.14, cy - s * 0.16
            draw.polygon([(sx_d, sy_d - s * 0.06), (sx_d - s * 0.035, sy_d + s * 0.02), (sx_d + s * 0.035, sy_d + s * 0.02)], fill=cyan)
            draw.ellipse((sx_d - s * 0.035, sy_d - s * 0.01, sx_d + s * 0.035, sy_d + s * 0.055), fill=cyan)
    elif expr == "curious":
        draw.ellipse((cx - mw * 0.32, my - s * 0.03, cx + mw * 0.32, my + s * 0.045), fill=coral, outline=mouth_col, width=max(1, lw // 2))
    elif expr == "skeptical":
        draw.line([(cx - mw * 0.85, my + s * 0.02), (cx + mw * 0.90, my - s * 0.03)], fill=mouth_col, width=max(2, lw))
    else:
        draw.arc((cx - mw * 0.8, my - s * 0.04, cx + mw * 0.8, my + s * 0.05), 18, 162, fill=mouth_col, width=max(2, lw))


def draw_vary_astronaut_rig(
    canvas: Image.Image,
    cx: float,
    cy: float,
    size_px: float,
    *,
    expression: str = "curious",
    pose: str = "point",
    focal_xy: tuple[float, float] | None = None,
    phase_info: dict[str, Any] | None = None,
    prop_in_hand: str | None = None,
    alpha: float = 1.0,
) -> tuple[int, int, int, int]:
    """Render VEBAY's original 2x-supersampled modular VaryAstronautRig actor with IK arms & expressions.

    Returns approximate composite bounding box `(x0, y0, x1, y1)` on canvas.
    """
    if alpha <= 0.02 or size_px < 12:
        return (round(cx), round(cy), round(cx), round(cy))

    pinfo = phase_info or {}
    sx_stretch, sy_stretch = pinfo.get("scale_xy", (1.0, 1.0))
    tilt_deg = float(pinfo.get("rotation_deg", 0.0))
    is_blinking = bool(pinfo.get("is_blinking", False))
    pos_t = float(pinfo.get("pos_t", 1.0))

    # Minimum silhouette size guarantee + squash/stretch
    u = max(24.0, float(size_px))
    bw = max(64, int(round(u * 2.8)) * 2)
    bh = max(72, int(round(u * 3.1)) * 2)
    hi = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")

    s = u * 1.35 * ((sx_stretch + sy_stretch) * 0.5)
    # Apply slight acting bounce inside box
    rx = bw * 0.50
    ry = bh * 0.52 - (pos_t - 0.5) * u * 0.08
    ol = max(3, round(s * 0.052))

    navy = _rgba("ink_navy", alpha)
    cream = _rgba("cream_card", alpha)
    gold = _rgba("sun_gold", alpha)
    coral = _rgba("coral_pop", alpha)
    mint = _rgba("mint_spark", alpha)
    visor_bg = (22, 68, 114, round(250 * alpha))
    glow = _rgba("coastal_glow", alpha)

    # Soft ground contact shadow so actor grounds onto Earth / story stage
    sh_y = ry + s * 0.92
    d.ellipse((rx - s * 0.44, sh_y - s * 0.11, rx + s * 0.44, sh_y + s * 0.11), fill=(16, 38, 62, round(92 * alpha)))

    # Backpack
    d.rounded_rectangle(
        (rx - s * 0.46, ry - s * 0.06, rx - s * 0.16, ry + s * 0.52),
        radius=max(6, round(s * 0.10)),
        fill=coral, outline=navy, width=ol,
    )

    # Hover/stance boots
    stance_spread = s * (0.20 if pose in {"dodge", "recoil", "celebrate"} else 0.15)
    for side in (-1, 1):
        foot_lift = s * 0.08 if (pose in {"celebrate", "dodge"} and side == 1) else 0.0
        bx = rx + side * stance_spread
        d.rounded_rectangle(
            (bx - s * 0.11, ry + s * 0.50 - foot_lift, bx + s * 0.11, ry + s * 0.78 - foot_lift),
            radius=max(5, round(s * 0.08)),
            fill=coral, outline=navy, width=ol,
        )
        d.ellipse(
            (bx - s * 0.13, ry + s * 0.68 - foot_lift, bx + s * 0.13, ry + s * 0.84 - foot_lift),
            fill=gold, outline=navy, width=max(2, ol - 1),
        )

    # Torso with squash & stretch dimensions
    tw = s * 0.30 * sx_stretch
    th_top = s * 0.08 * sy_stretch
    th_bot = s * 0.56 * sy_stretch
    d.rounded_rectangle(
        (rx - tw, ry - th_top, rx + tw, ry + th_bot),
        radius=max(8, round(s * 0.14)),
        fill=cream, outline=navy, width=ol,
    )
    # Ambient warm left-rim highlight + chest emblem
    d.rounded_rectangle(
        (rx - s * 0.13, ry + s * 0.14, rx + s * 0.13, ry + s * 0.34),
        radius=max(4, round(s * 0.06)),
        fill=mint, outline=navy, width=max(2, ol // 2),
    )

    # Helmet + Antenna
    head_y = ry - s * 0.36 + (0.04 * s if pose == "recoil" else 0.0)
    d.line([(rx, head_y - s * 0.38), (rx, head_y - s * 0.56)], fill=navy, width=max(3, ol))
    d.ellipse((rx - s * 0.09, head_y - s * 0.66, rx + s * 0.09, head_y - s * 0.48), fill=gold, outline=navy, width=max(2, ol // 2))
    d.ellipse((rx - s * 0.44, head_y - s * 0.44, rx + s * 0.44, head_y + s * 0.40), fill=cream, outline=navy, width=ol)
    # Visor
    d.rounded_rectangle(
        (rx - s * 0.33, head_y - s * 0.30, rx + s * 0.33, head_y + s * 0.24),
        radius=max(10, round(s * 0.18)),
        fill=visor_bg, outline=navy, width=max(2, ol // 2),
    )
    # Specular crescent on upper-left visor
    d.arc((rx - s * 0.28, head_y - s * 0.24, rx + s * 0.18, head_y + s * 0.14), 198, 285, fill=glow, width=max(2, round(s * 0.04)))

    gaze = compute_eye_gaze_offset((cx, cy), focal_xy)
    _draw_facial_expression(
        d, rx, head_y - s * 0.04, s * 0.14, s * 0.92,
        expression=expression, gaze=gaze, is_blinking=is_blinking,
        dark_visor=True, alpha=alpha,
    )

    # Two-bone IK arms (solve_arm) across all 10 poses
    sh_l = (rx - tw * 0.90, ry + s * 0.14)
    sh_r = (rx + tw * 0.90, ry + s * 0.14)
    pose_l = str(pose or "point").lower()
    if pose_l == "point":
        gx_dir = 1.0 if (focal_xy is None or focal_xy[0] >= cx) else -1.0
        tgt_r = (rx + s * 0.72 * gx_dir, ry - s * (0.28 if (focal_xy and focal_xy[1] < cy - 40) else 0.06))
        tgt_l = (rx - s * 0.46, ry + s * 0.34)
    elif pose_l == "inspect":
        tgt_r = (rx + s * 0.44, ry - s * 0.14)
        tgt_l = (rx - s * 0.40, ry + s * 0.30)
    elif pose_l == "celebrate":
        tgt_r = (rx + s * 0.56, ry - s * 0.46)
        tgt_l = (rx - s * 0.56, ry - s * 0.46)
    elif pose_l == "facepalm":
        tgt_r = (rx + s * 0.12, head_y + s * 0.04)
        tgt_l = (rx - s * 0.40, ry + s * 0.34)
    elif pose_l == "pull":
        tgt_r = (rx + s * 0.60, ry + s * 0.04)
        tgt_l = (rx + s * 0.25, ry + s * 0.18)
    elif pose_l == "push":
        tgt_r = (rx + s * 0.68, ry + s * 0.06)
        tgt_l = (rx + s * 0.50, ry + s * 0.22)
    elif pose_l == "hold":
        tgt_r = (rx + s * 0.50, ry - s * 0.02)
        tgt_l = (rx - s * 0.42, ry + s * 0.20)
    elif pose_l == "compare":
        tgt_r = (rx + s * 0.58, ry - s * 0.04)
        tgt_l = (rx - s * 0.58, ry - s * 0.04)
    elif pose_l in {"dodge", "recoil"}:
        tgt_r = (rx - s * 0.44, ry - s * 0.26)
        tgt_l = (rx + s * 0.48, ry - s * 0.20)
    else:
        tgt_r = (rx + s * 0.52, ry + s * 0.10)
        tgt_l = (rx - s * 0.50, ry + s * 0.24)

    arm_upper, arm_lower = s * 0.32, s * 0.30
    for shoulder, target, bend_dir in ((sh_l, tgt_l, -1), (sh_r, tgt_r, 1)):
        sol = solve_arm(shoulder, target, arm_upper, arm_lower, bend=bend_dir)
        pts = [sol["shoulder"], sol["elbow"], sol["wrist"]]
        d.line(pts, fill=navy, width=max(6, round(s * 0.17)), joint="curve")
        d.line(pts, fill=cream, width=max(3, round(s * 0.10)), joint="curve")
        wx, wy = sol["wrist"]
        gr = max(4, round(s * 0.09))
        d.ellipse((wx - gr, wy - gr, wx + gr, wy + gr), fill=gold, outline=navy, width=max(2, ol // 2))

    # Prop right in actor's active hand when requested
    if prop_in_hand:
        hand_x, hand_y = solve_arm(sh_r, tgt_r, arm_upper, arm_lower, bend=1)["wrist"]
        _draw_hand_prop(d, hand_x, hand_y, s * 0.34, prop_in_hand, alpha=alpha)

    if abs(tilt_deg) > 0.2:
        hi = hi.rotate(-tilt_deg, resample=Image.Resampling.BICUBIC, center=(rx, ry))

    dx0 = round(cx - (bw // 4))
    dy0 = round(cy - (bh // 4))
    _paste_supersampled(canvas, hi, dx0, dy0)
    return (dx0, dy0, dx0 + bw // 2, dy0 + bh // 2)


def _draw_hand_prop(draw: ImageDraw.ImageDraw, x: float, y: float, ps: float, prop: str, *, alpha: float) -> None:
    navy = _rgba("ink_navy", alpha)
    gold = _rgba("sun_gold", alpha)
    coral = _rgba("coral_pop", alpha)
    mint = _rgba("coastal_glow", alpha)
    cream = _rgba("cream_card", alpha)
    ol = max(2, round(ps * 0.09))
    kind = prop.lower()
    if "loupe" in kind or "magnif" in kind or "binoc" in kind:
        draw.line([(x, y), (x + ps * 0.55, y - ps * 0.55)], fill=navy, width=max(3, ol + 1))
        r = ps * 0.48
        cx, cy = x + ps * 0.72, y - ps * 0.72
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=mint, outline=gold, width=max(3, ol))
        draw.ellipse((cx - r * 0.4, cy - r * 0.4, cx - r * 0.05, cy - r * 0.05), fill=cream)
    elif "scissor" in kind or "shovel" in kind:
        draw.line([(x - ps * 0.1, y + ps * 0.2), (x + ps * 1.15, y - ps * 0.75)], fill=gold, width=max(4, ol + 1))
        draw.line([(x + ps * 0.05, y - ps * 0.35), (x + ps * 1.10, y - ps * 0.20)], fill=cream, width=max(4, ol + 1))
        draw.ellipse((x - ps * 0.30, y - ps * 0.05, x + ps * 0.05, y + ps * 0.30), outline=coral, width=ol)
        draw.ellipse((x - ps * 0.25, y - ps * 0.52, x + ps * 0.10, y - ps * 0.17), outline=coral, width=ol)
    elif "whistle" in kind:
        draw.rounded_rectangle((x + ps * 0.10, y - ps * 0.24, x + ps * 0.75, y + ps * 0.22), radius=max(4, round(ps * 0.15)), fill=gold, outline=navy, width=ol)
        draw.ellipse((x + ps * 0.45, y - ps * 0.26, x + ps * 0.85, y + ps * 0.24), fill=coral, outline=navy, width=ol)
    elif "shield" in kind or "key" in kind:
        draw.polygon([(x + ps * 0.45, y - ps * 0.45), (x + ps * 0.85, y - ps * 0.25), (x + ps * 0.75, y + ps * 0.35), (x + ps * 0.45, y + ps * 0.55), (x + ps * 0.15, y + ps * 0.35), (x + ps * 0.05, y - ps * 0.25)], fill=mint, outline=navy, width=ol)


def draw_country_actor(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale_px: float,
    *,
    expression: str = "worried",
    focal_xy: tuple[float, float] | None = None,
    phase_info: dict[str, Any] | None = None,
    alpha: float = 1.0,
) -> tuple[int, int, int, int]:
    """Render CountryActor expressive eyes, brows, and cartoon hand gesture anchored to a territory."""
    if alpha <= 0.02 or scale_px < 10:
        return (round(cx), round(cy), round(cx), round(cy))
    pinfo = phase_info or {}
    sx, sy = pinfo.get("scale_xy", (1.0, 1.0))
    is_blinking = bool(pinfo.get("is_blinking", False))
    u = max(18.0, float(scale_px))
    bw = max(56, int(round(u * 2.4)) * 2)
    bh = max(48, int(round(u * 1.9)) * 2)
    hi = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    rx, ry = bw * 0.5, bh * 0.52
    s = u * 1.15 * ((sx + sy) * 0.5)
    ol = max(2, round(s * 0.06))
    navy = _rgba("ink_navy", alpha)
    gold = _rgba("sun_gold", alpha)
    cream = _rgba("cream_card", alpha)

    # Subtle bright backing pill behind eyes so country face pops against satellite terrain
    d.rounded_rectangle((rx - s * 0.46, ry - s * 0.32, rx + s * 0.46, ry + s * 0.32), radius=max(8, round(s * 0.18)), fill=cream, outline=navy, width=ol)
    gaze = compute_eye_gaze_offset((cx, cy), focal_xy)
    _draw_facial_expression(
        d, rx, ry - s * 0.02, s * 0.17, s * 0.92,
        expression=expression, gaze=gaze, is_blinking=is_blinking,
        dark_visor=False, alpha=alpha,
    )
    # Expressive little waving glove on side
    gx = rx + s * 0.58
    gy = ry + s * 0.10
    d.line([(rx + s * 0.40, ry + s * 0.12), (gx, gy)], fill=navy, width=max(3, ol + 1))
    d.ellipse((gx - s * 0.11, gy - s * 0.11, gx + s * 0.11, gy + s * 0.11), fill=gold, outline=navy, width=max(2, ol // 2))

    dx0 = round(cx - (bw // 4))
    dy0 = round(cy - (bh // 4))
    _paste_supersampled(canvas, hi, dx0, dy0)
    return (dx0, dy0, dx0 + bw // 2, dy0 + bh // 2)


def draw_metaphor_prop(
    canvas: Image.Image,
    prop_spec: dict[str, Any],
    w: int,
    h: int,
    *,
    phase_info: dict[str, Any] | None = None,
    alpha: float = 1.0,
) -> tuple[int, int, int, int] | None:
    """Render clean 2x-supersampled metaphor props & EntityActors reacting in real time."""
    kind = str((prop_spec or {}).get("kind") or "").lower()
    if not kind or alpha <= 0.02:
        return None
    pinfo = phase_info or {}
    pt = float(pinfo.get("prop_t", 1.0))
    pos_t = float(pinfo.get("pos_t", 1.0))
    anchor = prop_spec.get("anchor") or [0.52, 0.48]
    cx = float(anchor[0]) * w
    cy = float(anchor[1]) * h
    size = float(prop_spec.get("size_ratio", 0.11)) * w
    u = max(20.0, size * (0.45 + 0.55 * min(1.12, max(0.0, pt))))
    bw = max(64, int(round(u * 2.8)) * 2)
    bh = max(64, int(round(u * 2.4)) * 2)
    hi = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    rx, ry = bw * 0.5, bh * 0.5
    s = u * 1.45
    ol = max(3, round(s * 0.055))
    navy = _rgba("ink_navy", alpha)
    cream = _rgba("cream_card", alpha)
    gold = _rgba("sun_gold", alpha)
    coral = _rgba("coral_pop", alpha)
    mint = _rgba("mint_spark", alpha)
    sky = _rgba("ocean_shallow", alpha)
    deep = _rgba("ocean_deep", alpha)

    if kind == "explorer_boat_binoculars":
        bob = math.sin(pos_t * math.tau) * s * 0.05
        ry += bob
        # Gentle ocean ripples
        for r_i in (-1, 1):
            d.arc((rx - s * 0.85, ry + s * 0.25, rx + s * 0.85, ry + s * 0.55), 15, 165, fill=cream, width=max(2, ol // 2))
        d.polygon([(rx - s * 0.72, ry - s * 0.04), (rx + s * 0.78, ry - s * 0.04), (rx + s * 0.52, ry + s * 0.34), (rx - s * 0.52, ry + s * 0.34)], fill=gold, outline=navy, width=ol)
        d.rounded_rectangle((rx - s * 0.35, ry - s * 0.30, rx + s * 0.22, ry - s * 0.02), radius=max(5, round(s * 0.10)), fill=coral, outline=navy, width=ol)
        d.ellipse((rx - s * 0.15, ry - s * 0.22, rx + s * 0.05, ry - s * 0.08), fill=mint, outline=navy, width=max(2, ol // 2))
    elif kind == "isolation_ring_push":
        rad = s * (0.55 + 0.42 * min(1.0, pt))
        d.ellipse((rx - rad, ry - rad, rx + rad, ry + rad), outline=coral, width=max(4, ol))
        d.ellipse((rx - rad * 0.65, ry - rad * 0.65, rx + rad * 0.65, ry + rad * 0.65), outline=gold, width=max(3, ol - 1))
        for deg in (0, 90, 180, 270):
            th = math.radians(deg)
            ax = rx + math.cos(th) * (rad + s * 0.12)
            ay = ry + math.sin(th) * (rad + s * 0.12)
            d.ellipse((ax - s * 0.09, ay - s * 0.09, ax + s * 0.09, ay + s * 0.09), fill=gold, outline=navy, width=max(2, ol // 2))
    elif kind == "iss_orbit_actor":
        # Truss + solar wings + smiling crew cupola
        d.line([(rx - s * 0.85, ry), (rx + s * 0.85, ry)], fill=cream, width=max(4, ol))
        for ox in (-0.72, -0.45, 0.45, 0.72):
            px = rx + ox * s
            d.rounded_rectangle((px - s * 0.08, ry - s * 0.36, px + s * 0.08, ry + s * 0.36), radius=3, fill=gold, outline=navy, width=max(2, ol // 2))
        d.rounded_rectangle((rx - s * 0.22, ry - s * 0.16, rx + s * 0.22, ry + s * 0.16), radius=6, fill=mint, outline=navy, width=ol)
        # Cute little eyes on ISS hub
        d.ellipse((rx - s * 0.10, ry - s * 0.06, rx - s * 0.03, ry + s * 0.02), fill=navy)
        d.ellipse((rx + s * 0.03, ry - s * 0.06, rx + s * 0.10, ry + s * 0.02), fill=navy)
    elif kind in {"cargo_ship_squeeze", "golden_padlock_gate"}:
        if "padlock" in kind:
            d.arc((rx - s * 0.30, ry - s * 0.66, rx + s * 0.30, ry + s * 0.04), 180, 360, fill=navy, width=max(6, ol * 2))
            d.arc((rx - s * 0.30, ry - s * 0.66, rx + s * 0.30, ry + s * 0.04), 180, 360, fill=cream, width=max(3, ol))
            d.rounded_rectangle((rx - s * 0.44, ry - s * 0.20, rx + s * 0.44, ry + s * 0.50), radius=max(8, round(s * 0.14)), fill=gold, outline=navy, width=ol)
            d.ellipse((rx - s * 0.10, ry + s * 0.02, rx + s * 0.10, ry + s * 0.22), fill=navy)
            d.polygon([(rx, ry + s * 0.12), (rx - s * 0.08, ry + s * 0.34), (rx + s * 0.08, ry + s * 0.34)], fill=navy)
        else:
            wob = math.sin(pos_t * math.pi * 3.0) * s * 0.04
            d.polygon([(rx - s * 0.72 + wob, ry), (rx + s * 0.56 + wob, ry), (rx + s * 0.78 + wob, ry - s * 0.24), (rx + s * 0.50 + wob, ry + s * 0.28), (rx - s * 0.58 + wob, ry + s * 0.28)], fill=deep, outline=navy, width=ol)
            for idx_c, col_c in enumerate((coral, gold, mint)):
                cx_c = rx - s * 0.44 + idx_c * s * 0.28 + wob
                d.rounded_rectangle((cx_c, ry - s * 0.26, cx_c + s * 0.24, ry - s * 0.02), radius=3, fill=col_c, outline=navy, width=max(2, ol // 2))
    elif kind == "blazing_sahara_sun":
        spin = pos_t * 0.45
        for k in range(10):
            ang = spin + k * (math.tau / 10.0)
            x1 = rx + math.cos(ang) * s * 0.44
            y1 = ry + math.sin(ang) * s * 0.44
            x2 = rx + math.cos(ang) * s * 0.70
            y2 = ry + math.sin(ang) * s * 0.70
            d.line([(x1, y1), (x2, y2)], fill=coral, width=max(4, ol))
        d.ellipse((rx - s * 0.40, ry - s * 0.40, rx + s * 0.40, ry + s * 0.40), fill=gold, outline=navy, width=ol)
        _draw_facial_expression(d, rx, ry - s * 0.02, s * 0.13, s * 0.85, expression="annoyed", gaze=(0.0, 0.15), is_blinking=False, dark_visor=False, alpha=alpha)
    elif kind == "twin_droplets_highfive":
        for side, col_d, off_x in ((-1, sky, -0.34), (1, deep, 0.34)):
            dcx = rx + off_x * s * (1.0 - 0.30 * min(1.0, pt))
            d.polygon([(dcx, ry - s * 0.48), (dcx - s * 0.28, ry + s * 0.04), (dcx + s * 0.28, ry + s * 0.04)], fill=col_d)
            d.ellipse((dcx - s * 0.28, ry - s * 0.14, dcx + s * 0.28, ry + s * 0.42), fill=col_d, outline=navy, width=ol)
            d.ellipse((dcx - s * 0.10, ry + s * 0.04, dcx - s * 0.02, ry + s * 0.14), fill=cream)
            d.ellipse((dcx + s * 0.04, ry + s * 0.04, dcx + s * 0.12, ry + s * 0.14), fill=cream)
        # Merge sparkle between them
        d.ellipse((rx - s * 0.12, ry - s * 0.26, rx + s * 0.12, ry - s * 0.02), fill=gold, outline=navy, width=max(2, ol // 2))
    elif kind == "sea_level_balance_scale":
        d.line([(rx - s * 0.64, ry), (rx + s * 0.64, ry)], fill=gold, width=max(5, ol + 1))
        d.line([(rx, ry - s * 0.36), (rx, ry + s * 0.44)], fill=navy, width=max(5, ol + 1))
        for side in (-1, 1):
            px = rx + side * s * 0.60
            d.rounded_rectangle((px - s * 0.22, ry + s * 0.08, px + s * 0.22, ry + s * 0.34), radius=6, fill=sky, outline=navy, width=ol)
    elif kind == "red_detour_cross":
        d.line([(rx - s * 0.45, ry - s * 0.45), (rx + s * 0.45, ry + s * 0.45)], fill=coral, width=max(7, ol * 2))
        d.line([(rx - s * 0.45, ry + s * 0.45), (rx + s * 0.45, ry - s * 0.45)], fill=coral, width=max(7, ol * 2))
    elif kind == "oasis_lotus_bloom":
        for ang_deg, petal_col in ((-35, mint), (0, gold), (35, mint)):
            dx = math.sin(math.radians(ang_deg)) * s * 0.32
            d.ellipse((rx + dx - s * 0.22, ry - s * 0.36, rx + dx + s * 0.22, ry + s * 0.20), fill=petal_col, outline=navy, width=ol)
        d.chord((rx - s * 0.56, ry + s * 0.06, rx + s * 0.56, ry + s * 0.46), 0, 180, fill=sky, outline=navy, width=ol)
    else:
        return None

    dx0 = round(cx - (bw // 4))
    dy0 = round(cy - (bh // 4))
    _paste_supersampled(canvas, hi, dx0, dy0)
    return (dx0, dy0, dx0 + bw // 2, dy0 + bh // 2)
