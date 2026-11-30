"""Character Design System v3.0 – Expressive cartoon stickman with personality.

Provides:
  - Bezier-based tapered limb rendering (not straight lines)
  - Expressive face system with eyebrows, varied eye shapes, emotion library
  - Proper hand & foot silhouettes (mitten hands, wedge feet)
  - Body proportion profiles with shoulder/waist articulation
  - Personality-driven pose and gait modifiers
  - All improvements are engine-global, zero episode-specific code

Design philosophy: Well-designed cartoon stickman with hand-drawn charm.
NOT 3D, NOT AI-generic, NOT overly polished. Think professional character
design sheets with personality expressed through proportions and posture.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


# ---------------------------------------------------------------------------
# Bezier curve utilities
# ---------------------------------------------------------------------------

def _cubic_bezier(p0: tuple[float, float], p1: tuple[float, float],
                  p2: tuple[float, float], p3: tuple[float, float],
                  num_points: int = 24) -> list[tuple[float, float]]:
    """Evaluate cubic Bezier curve, returning `num_points` evenly sampled."""
    pts = []
    for i in range(num_points):
        t = i / max(1, num_points - 1)
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def _tapered_stroke_polygon(points: list[tuple[float, float]],
                            width_start: float, width_end: float,
                            ) -> list[tuple[float, float]]:
    """Build a filled polygon that tapers from width_start to width_end along a polyline."""
    if len(points) < 2:
        return []
    left_side: list[tuple[float, float]] = []
    right_side: list[tuple[float, float]] = []
    n = len(points)
    for i, (px, py) in enumerate(points):
        t = i / max(1, n - 1)
        half_w = (width_start + (width_end - width_start) * t) * 0.5
        # Normal direction
        if i == 0:
            dx, dy = points[1][0] - px, points[1][1] - py
        elif i == n - 1:
            dx, dy = px - points[i - 1][0], py - points[i - 1][1]
        else:
            dx, dy = points[i + 1][0] - points[i - 1][0], points[i + 1][1] - points[i - 1][1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        left_side.append((px + nx * half_w, py + ny * half_w))
        right_side.append((px - nx * half_w, py - ny * half_w))
    return left_side + list(reversed(right_side))


# ---------------------------------------------------------------------------
# Emotion system
# ---------------------------------------------------------------------------

@dataclass
class EmotionState:
    """Describes a facial emotion with parameterized features."""
    eyebrow_angle: float = 0.0        # degrees: >0 = raised, <0 = furrowed
    eyebrow_height: float = 0.0       # offset above eyes: >0 = higher
    eye_openness: float = 1.0         # 0=closed, 1=normal, 1.3=wide
    eye_shape: str = "oval"           # oval, round, squint, wide
    pupil_size: float = 1.0           # relative to eye size
    pupil_offset_y: float = 0.0       # look up/down within eye
    mouth_shape: str = "neutral"      # neutral, smile, frown, O, D, smirk, flat
    mouth_openness: float = 0.0       # 0=closed, 1=fully open
    mouth_width: float = 1.0          # relative width
    cheek_puff: float = 0.0           # 0=none, 1=full puff


EMOTION_LIBRARY: dict[str, EmotionState] = {
    "neutral": EmotionState(
        eyebrow_angle=0, eyebrow_height=0.15, eye_openness=1.0,
        eye_shape="oval", mouth_shape="neutral", mouth_openness=0,
    ),
    "confident": EmotionState(
        eyebrow_angle=5, eyebrow_height=0.18, eye_openness=0.9,
        eye_shape="oval", mouth_shape="smirk", mouth_openness=0,
    ),
    "curious": EmotionState(
        eyebrow_angle=12, eyebrow_height=0.25, eye_openness=1.15,
        eye_shape="oval", mouth_shape="neutral", mouth_openness=0.1,
    ),
    "thinking": EmotionState(
        eyebrow_angle=-5, eyebrow_height=0.2, eye_openness=0.85,
        eye_shape="squint", mouth_shape="flat", mouth_openness=0,
    ),
    "skeptical": EmotionState(
        eyebrow_angle=-10, eyebrow_height=0.12, eye_openness=0.75,
        eye_shape="squint", mouth_shape="flat", mouth_openness=0,
    ),
    "confused": EmotionState(
        eyebrow_angle=8, eyebrow_height=0.22, eye_openness=1.1,
        eye_shape="oval", mouth_shape="frown", mouth_openness=0.15,
    ),
    "happy": EmotionState(
        eyebrow_angle=8, eyebrow_height=0.22, eye_openness=1.0,
        eye_shape="oval", mouth_shape="smile", mouth_openness=0.2,
        mouth_width=1.2, cheek_puff=0.3,
    ),
    "excited": EmotionState(
        eyebrow_angle=15, eyebrow_height=0.3, eye_openness=1.3,
        eye_shape="wide", pupil_size=1.2, mouth_shape="D", mouth_openness=0.7,
        mouth_width=1.3,
    ),
    "worried": EmotionState(
        eyebrow_angle=12, eyebrow_height=0.1, eye_openness=1.1,
        eye_shape="oval", pupil_size=0.9, mouth_shape="frown", mouth_openness=0.1,
    ),
    "scared": EmotionState(
        eyebrow_angle=20, eyebrow_height=0.35, eye_openness=1.4,
        eye_shape="wide", pupil_size=0.7, mouth_shape="O", mouth_openness=0.8,
    ),
    "angry": EmotionState(
        eyebrow_angle=-18, eyebrow_height=0.05, eye_openness=0.85,
        eye_shape="squint", mouth_shape="frown", mouth_openness=0.15,
        mouth_width=0.9,
    ),
    "shocked": EmotionState(
        eyebrow_angle=22, eyebrow_height=0.4, eye_openness=1.5,
        eye_shape="wide", pupil_size=0.6, mouth_shape="O", mouth_openness=1.0,
        mouth_width=1.1,
    ),
    "disappointed": EmotionState(
        eyebrow_angle=-3, eyebrow_height=0.08, eye_openness=0.8,
        eye_shape="oval", mouth_shape="frown", mouth_openness=0,
    ),
    "sarcastic": EmotionState(
        eyebrow_angle=-12, eyebrow_height=0.15, eye_openness=0.9,
        eye_shape="squint", mouth_shape="smirk", mouth_openness=0,
    ),
    "focused": EmotionState(
        eyebrow_angle=-6, eyebrow_height=0.12, eye_openness=0.9,
        eye_shape="oval", mouth_shape="flat", mouth_openness=0,
    ),
}

# Map actions to default emotions
ACTION_EMOTION_MAP: dict[str, str] = {
    "idle": "neutral",
    "walk": "confident",
    "run": "focused",
    "weight_shift": "curious",
    "anticipate_run": "focused",
    "sudden_stop": "worried",
    "impact": "shocked",
    "recoil": "shocked",
    "lose_balance": "scared",
    "pivot": "confused",
    "look": "curious",
    "point": "confident",
    "press": "focused",
    "reach": "focused",
    "react": "shocked",
    "surprise": "shocked",
    "recover": "confused",
}


# ---------------------------------------------------------------------------
# Personality profiles
# ---------------------------------------------------------------------------

@dataclass
class PersonalityProfile:
    """Character personality modifiers for pose and gait."""
    idle_stance: str = "relaxed"       # relaxed, confident, shy, casual, alert
    walk_style: str = "normal"         # normal, brisk, bouncy, slouchy, strut
    reaction_style: str = "moderate"   # subtle, moderate, dramatic
    posture_lean: float = 0.0          # habitual lean: + forward, - backward
    shoulder_tension: float = 0.0      # 0 relaxed, 1 tense/raised
    head_bob_scale: float = 1.0        # multiplier for walk head bob
    arm_swing_scale: float = 1.0       # multiplier for arm swing
    energy_level: float = 0.5          # 0 lethargic, 1 hyperactive


DEFAULT_PERSONALITY = PersonalityProfile()


# ---------------------------------------------------------------------------
# Body proportion system
# ---------------------------------------------------------------------------

@dataclass
class BodyProportions:
    """Defines the character's body proportions relative to total height."""
    head_ratio: float = 0.26           # head height / total
    torso_ratio: float = 0.30          # torso height / total
    leg_ratio: float = 0.38           # leg length / total
    shoulder_width_ratio: float = 0.38 # shoulder width / total height
    waist_width_ratio: float = 0.22    # waist width / total height
    hip_width_ratio: float = 0.20      # hip spread / total height
    arm_upper_ratio: float = 0.17      # upper arm / total
    arm_lower_ratio: float = 0.16      # forearm / total
    # Limb widths (at thickest point)
    arm_width_start: float = 0.040     # upper arm thickness / total height
    arm_width_end: float = 0.022       # wrist thickness / total height
    leg_width_start: float = 0.048     # thigh thickness / total height
    leg_width_end: float = 0.028       # ankle thickness / total height
    # Joint details
    knee_roundness: float = 0.6        # 0=sharp, 1=very round
    elbow_roundness: float = 0.5
    # Hand & foot
    hand_width: float = 0.038          # hand width / total height
    hand_height: float = 0.042         # hand height / total height
    foot_width: float = 0.055          # foot width / total height
    foot_height: float = 0.028         # foot height / total height
    # Face
    eye_size: float = 0.120            # eye width relative to head width
    eyebrow_thickness: float = 0.28    # relative to eye_size
    mouth_width: float = 0.32          # mouth width / head width


DEFAULT_PROPORTIONS = BodyProportions()


# ---------------------------------------------------------------------------
# Expressive face renderer
# ---------------------------------------------------------------------------

def draw_expressive_face(draw: ImageDraw.ImageDraw, head_w: int, head_h: int,
                         skin_color: tuple[int, int, int],
                         ink_color: tuple[int, int, int],
                         emotion: EmotionState,
                         eye_y_norm: float, eye_dx_norm: float,
                         mouth_y_norm: float,
                         gaze_dx: float = 0.0, gaze_dy: float = 0.0,
                         is_blinking: bool = False,
                         talk_open: float = 0.0,
                         proportions: BodyProportions | None = None,
                         ) -> None:
    """Draw expressive cartoon face with eyebrows, shaped eyes, and emotion mouth."""
    props = proportions or DEFAULT_PROPORTIONS
    ink = (*ink_color, 255)
    white = (255, 255, 255, 255)
    
    # Eye geometry
    eye_w = max(4, round(head_w * props.eye_size * emotion.eye_openness))
    eye_h = max(3, round(eye_w * 0.90 * emotion.eye_openness))
    eye_y = head_h * eye_y_norm + gaze_dy
    eye_dx = head_w * eye_dx_norm
    pupil_r = max(2, round(eye_w * 0.36 * emotion.pupil_size))
    
    for side in (-1, 1):
        ex = head_w * 0.5 + side * eye_dx + gaze_dx
        
        if is_blinking:
            # Closed eye: curved line with lash tick
            lash_w = eye_w * 1.1
            draw.arc(
                (ex - lash_w * 0.5, eye_y - eye_h * 0.3,
                 ex + lash_w * 0.5, eye_y + eye_h * 0.7),
                start=200, end=340, fill=ink, width=max(2, round(eye_w * 0.18))
            )
            continue
        
        # Eye white (slightly larger oval)
        ew_pad = max(1, round(eye_w * 0.12))
        if emotion.eye_shape == "squint":
            eye_h_actual = max(2, round(eye_h * 0.6))
            draw.ellipse((ex - eye_w * 0.5 - ew_pad, eye_y - eye_h_actual * 0.4,
                          ex + eye_w * 0.5 + ew_pad, eye_y + eye_h_actual * 0.6),
                         fill=white, outline=ink, width=max(1, round(eye_w * 0.1)))
        elif emotion.eye_shape == "wide":
            eye_h_actual = max(3, round(eye_h * 1.2))
            draw.ellipse((ex - eye_w * 0.55 - ew_pad, eye_y - eye_h_actual * 0.55,
                          ex + eye_w * 0.55 + ew_pad, eye_y + eye_h_actual * 0.55),
                         fill=white, outline=ink, width=max(1, round(eye_w * 0.1)))
        else:  # oval or round
            draw.ellipse((ex - eye_w * 0.5 - ew_pad, eye_y - eye_h * 0.45,
                          ex + eye_w * 0.5 + ew_pad, eye_y + eye_h * 0.55),
                         fill=white, outline=ink, width=max(1, round(eye_w * 0.1)))
        
        # Pupil (dark circle with highlight)
        px = ex + gaze_dx * 0.6
        py = eye_y + emotion.pupil_offset_y * eye_h * 0.2 + gaze_dy * 0.3
        draw.ellipse((px - pupil_r, py - pupil_r, px + pupil_r, py + pupil_r), fill=ink)
        
        # Specular highlight dot
        hl_r = max(1, round(pupil_r * 0.35))
        hl_x = px - pupil_r * 0.3
        hl_y = py - pupil_r * 0.35
        draw.ellipse((hl_x - hl_r, hl_y - hl_r, hl_x + hl_r, hl_y + hl_r), fill=white)
        
        # --- EYEBROW ---
        brow_min_y = head_h * 0.18
        brow_y = max(brow_min_y, eye_y - eye_h * (0.52 + emotion.eyebrow_height * 0.55))
        brow_w = eye_w * 1.25
        brow_thick = max(2, round(eye_w * props.eyebrow_thickness))
        
        # Asymmetric angle for some emotions (e.g. skeptical: one brow up)
        angle_rad = math.radians(emotion.eyebrow_angle * side)
        bx0 = ex - brow_w * 0.5
        bx1 = ex + brow_w * 0.5
        by0 = brow_y + math.sin(angle_rad) * brow_w * 0.3
        by1 = brow_y - math.sin(angle_rad) * brow_w * 0.3
        
        # Slightly curved eyebrow using arc
        draw.line([(bx0, by0), (ex, brow_y - abs(emotion.eyebrow_angle) * 0.08),
                   (bx1, by1)], fill=ink, width=brow_thick, joint="curve")
    
    # --- MOUTH ---
    mx = head_w * 0.5 + gaze_dx * 0.3
    my = head_h * mouth_y_norm
    mw = max(6, round(head_w * props.mouth_width * emotion.mouth_width))
    m_stroke = max(2, round(mw * 0.12))
    
    # Combine emotion with talk_open for lip-sync blending
    effective_open = max(emotion.mouth_openness, talk_open * 0.8)
    shape = emotion.mouth_shape
    
    # Override shape if actively talking
    if talk_open > 0.4:
        shape = "D"
        effective_open = max(effective_open, talk_open * 0.7)
    elif talk_open > 0.15:
        shape = "smile" if emotion.mouth_shape in ("smile", "smirk") else "D"
        effective_open = max(effective_open, talk_open * 0.5)
    
    if shape == "O":
        # Surprised O: dark filled oval
        oh = max(4, round(mw * 0.5 * max(0.4, effective_open)))
        ow = max(4, round(mw * 0.4))
        draw.ellipse((mx - ow, my - oh * 0.5, mx + ow, my + oh * 0.5),
                     fill=ink, outline=ink)
    elif shape == "D":
        # Talking D-shape: open mouth with teeth hint
        oh = max(3, round(mw * 0.4 * max(0.3, effective_open)))
        # Dark mouth interior
        draw.chord((mx - mw * 0.45, my - oh * 0.3,
                     mx + mw * 0.45, my + oh * 1.0),
                    start=0, end=180, fill=ink)
        # White teeth row at top
        teeth_h = max(1, round(oh * 0.25))
        draw.rectangle((mx - mw * 0.3, my - oh * 0.1,
                        mx + mw * 0.3, my - oh * 0.1 + teeth_h),
                       fill=white)
    elif shape == "smile":
        # Warm smile: thick curved arc, optionally open
        if effective_open > 0.15:
            oh = max(3, round(mw * 0.3 * effective_open))
            draw.chord((mx - mw * 0.5, my - mw * 0.15,
                        mx + mw * 0.5, my + oh),
                       start=0, end=180, fill=ink)
        else:
            draw.arc((mx - mw * 0.5, my - mw * 0.3,
                      mx + mw * 0.5, my + mw * 0.3),
                     start=10, end=170, fill=ink, width=m_stroke)
    elif shape == "frown":
        # Sad/worried frown: inverted arc
        draw.arc((mx - mw * 0.45, my - mw * 0.2,
                  mx + mw * 0.45, my + mw * 0.35),
                 start=195, end=345, fill=ink, width=m_stroke)
    elif shape == "smirk":
        # Asymmetric half-smile
        draw.arc((mx - mw * 0.15, my - mw * 0.2,
                  mx + mw * 0.55, my + mw * 0.35),
                 start=10, end=170, fill=ink, width=m_stroke)
    elif shape == "flat":
        # Focused/neutral straight line
        draw.line((mx - mw * 0.35, my, mx + mw * 0.35, my),
                  fill=ink, width=m_stroke)
    else:  # "neutral"
        # Gentle neutral: very slight curve
        draw.arc((mx - mw * 0.4, my - mw * 0.12,
                  mx + mw * 0.4, my + mw * 0.18),
                 start=5, end=175, fill=ink, width=m_stroke)
    
    # Cheek puff (blush circles)
    if emotion.cheek_puff > 0.1:
        blush_alpha = round(emotion.cheek_puff * 80)
        blush_r = max(2, round(head_w * 0.06))
        blush_color = (255, 180, 160, blush_alpha)
        for side in (-1, 1):
            bx = head_w * 0.5 + side * eye_dx * 1.4
            by = (eye_y + my) * 0.55
            draw.ellipse((bx - blush_r, by - blush_r * 0.6,
                          bx + blush_r, by + blush_r * 0.6),
                         fill=blush_color)


# ---------------------------------------------------------------------------
# Tapered limb renderer
# ---------------------------------------------------------------------------

def draw_tapered_limb(draw: ImageDraw.ImageDraw,
                      p0: tuple[float, float], p1: tuple[float, float],
                      width_start: float, width_end: float,
                      color: tuple[int, int, int, int],
                      curvature: float = 0.0,
                      segments: int = 16) -> None:
    """Draw a tapered, slightly curved limb segment using Bezier interpolation.
    
    Args:
        p0: Start point (e.g. shoulder/hip)
        p1: End point (e.g. elbow/knee)
        width_start: Width at p0
        width_end: Width at p1
        color: RGBA fill
        curvature: Perpendicular offset for the control point (muscle bulge)
        segments: Bezier resolution
    """
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return
    
    # Perpendicular direction for curvature
    nx, ny = -dy / length, dx / length
    
    # Control points for cubic Bezier with natural muscle curve
    mid_x = (p0[0] + p1[0]) * 0.5 + nx * curvature
    mid_y = (p0[1] + p1[1]) * 0.5 + ny * curvature
    
    cp1 = (p0[0] + dx * 0.33 + nx * curvature * 0.7,
           p0[1] + dy * 0.33 + ny * curvature * 0.7)
    cp2 = (p0[0] + dx * 0.67 + nx * curvature * 0.7,
           p0[1] + dy * 0.67 + ny * curvature * 0.7)
    
    path = _cubic_bezier(p0, cp1, cp2, p1, segments)
    polygon = _tapered_stroke_polygon(path, width_start, width_end)
    if len(polygon) >= 3:
        draw.polygon(polygon, fill=color)
    
    # Smooth joint cap at both ends
    r0 = width_start * 0.5
    r1 = width_end * 0.5
    draw.ellipse((p0[0] - r0, p0[1] - r0, p0[0] + r0, p0[1] + r0), fill=color)
    draw.ellipse((p1[0] - r1, p1[1] - r1, p1[0] + r1, p1[1] + r1), fill=color)


def draw_smooth_joint(draw: ImageDraw.ImageDraw,
                      point: tuple[float, float],
                      radius: float,
                      color: tuple[int, int, int, int],
                      roundness: float = 0.6) -> None:
    """Draw a rounded joint at an articulation point (knee, elbow)."""
    r = radius * (0.6 + 0.4 * roundness)
    draw.ellipse((point[0] - r, point[1] - r, point[0] + r, point[1] + r), fill=color)


# ---------------------------------------------------------------------------
# Hand & foot silhouettes
# ---------------------------------------------------------------------------

def draw_hand(draw: ImageDraw.ImageDraw,
              wrist: tuple[float, float],
              angle_rad: float,
              size: float,
              color: tuple[int, int, int, int],
              hand_shape: str = "mitten") -> None:
    """Draw a stylized mitten/paddle hand silhouette.
    
    Args:
        wrist: Position of the wrist
        angle_rad: Direction the forearm is pointing (radians from vertical)
        size: Overall hand size in pixels
        color: RGBA fill
        hand_shape: "mitten" or "paddle"
    """
    w = size * 0.9
    h = size * 1.05
    
    # Hand center offset from wrist along arm direction
    cx = wrist[0] - math.sin(angle_rad) * h * 0.45
    cy = wrist[1] + math.cos(angle_rad) * h * 0.45
    
    cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
    
    if hand_shape == "mitten":
        # Rounded mitten shape: oval with thumb bump
        points = []
        for i in range(12):
            t = i / 12 * 2 * math.pi
            rx = w * 0.48 * math.cos(t)
            ry = h * 0.5 * math.sin(t)
            # Add thumb bump on one side
            if 1.8 < t < 3.2:
                rx += w * 0.15
            # Rotate to arm direction
            px = cx + rx * cos_a - ry * sin_a
            py = cy + rx * sin_a + ry * cos_a
            points.append((px, py))
        if len(points) >= 3:
            draw.polygon(points, fill=color)
    else:
        # Simple paddle: rounded rectangle
        r = size * 0.35
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)


def draw_foot(draw: ImageDraw.ImageDraw,
              ankle: tuple[float, float],
              facing_sign: float,
              size: float,
              color: tuple[int, int, int, int],
              foot_shape: str = "wedge",
              is_grounded: bool = True) -> None:
    """Draw a stylized foot/shoe silhouette.
    
    Args:
        ankle: Position of the ankle joint
        facing_sign: 1.0 for right, -1.0 for left
        size: Overall foot size in pixels
        color: RGBA fill
        foot_shape: "wedge" or "oval"
        is_grounded: Whether foot is on ground (affects angle)
    """
    fw = size * 1.6
    fh = size * 0.65
    
    if foot_shape == "wedge":
        # Wedge shoe shape: flat bottom, rounded toe
        # Toe extends forward in facing direction
        heel_x = ankle[0] - facing_sign * fw * 0.15
        toe_x = ankle[0] + facing_sign * fw * 0.75
        top_y = ankle[1] - fh * 0.4
        bot_y = ankle[1] + fh * 0.6 if is_grounded else ankle[1] + fh * 0.3
        
        points = [
            (heel_x, top_y),                       # heel top
            (heel_x, bot_y),                       # heel bottom
            (toe_x - facing_sign * fw * 0.1, bot_y),  # sole
            (toe_x, bot_y - fh * 0.1),             # toe tip
            (toe_x - facing_sign * fw * 0.05, top_y + fh * 0.15),  # toe top
            (ankle[0], top_y),                     # ankle
        ]
        if len(points) >= 3:
            draw.polygon(points, fill=color)
    else:
        # Simple oval for elevated foot
        draw.ellipse((ankle[0] - fw * 0.35, ankle[1] - fh * 0.35,
                      ankle[0] + fw * 0.5 * facing_sign + fw * 0.15, ankle[1] + fh * 0.45),
                     fill=color)


# ---------------------------------------------------------------------------
# Torso silhouette with shoulder-waist taper
# ---------------------------------------------------------------------------

def draw_torso_silhouette(draw: ImageDraw.ImageDraw,
                          top_center: tuple[float, float],
                          bottom_center: tuple[float, float],
                          shoulder_width: float,
                          waist_width: float,
                          color: tuple[int, int, int, int],
                          outline_color: tuple[int, int, int, int] | None = None,
                          outline_width: int = 2) -> None:
    """Draw a torso shape with shoulder→waist taper and smooth curves."""
    tx, ty = top_center
    bx, by = bottom_center
    h = by - ty
    
    # Build smooth torso outline with shoulder→waist taper
    sw = shoulder_width * 0.5
    ww = waist_width * 0.5
    
    # Left side (from shoulder down to waist)
    left_points = [
        (tx - sw * 0.85, ty + h * 0.05),   # shoulder curve start
        (tx - sw, ty + h * 0.15),           # shoulder widest
        (tx - sw * 0.95, ty + h * 0.4),     # mid-torso
        (bx - ww * 0.95, by - h * 0.15),   # waist approach
        (bx - ww * 0.85, by),               # hip
    ]
    # Right side (mirror)
    right_points = [
        (bx + ww * 0.85, by),
        (bx + ww * 0.95, by - h * 0.15),
        (tx + sw * 0.95, ty + h * 0.4),
        (tx + sw, ty + h * 0.15),
        (tx + sw * 0.85, ty + h * 0.05),
    ]
    # Neck connection (rounded top)
    neck_points = [
        (tx - sw * 0.3, ty),
        (tx + sw * 0.3, ty),
    ]
    
    all_points = neck_points[:1] + left_points + right_points + neck_points[1:]
    if len(all_points) >= 3:
        draw.polygon(all_points, fill=color, outline=outline_color, width=outline_width if outline_color else 0)


# ---------------------------------------------------------------------------
# Personality-driven pose modifiers
# ---------------------------------------------------------------------------

def apply_personality(params: dict[str, float],
                      personality: PersonalityProfile,
                      action: str) -> dict[str, float]:
    """Apply personality-based modifications to pose parameters."""
    p = params.copy()
    
    # Idle stance variations
    if action == "idle":
        if personality.idle_stance == "confident":
            p["torso_lean"] += 2.0
            p["l_arm_upper_deg"] += 10.0
            p["r_arm_upper_deg"] -= 5.0
        elif personality.idle_stance == "shy":
            p["torso_lean"] -= 2.0
            p["l_arm_upper_deg"] -= 5.0
            p["r_arm_upper_deg"] += 5.0
            p["head_tilt"] -= 3.0
        elif personality.idle_stance == "alert":
            p["l_foot_dx"] = -0.18
            p["r_foot_dx"] = 0.26
    
    # Walk gait modifiers
    if action == "walk":
        if personality.walk_style == "bouncy":
            p["pelvis_dy"] *= 1.6
            p["head_tilt"] *= 1.3
        elif personality.walk_style == "slouchy":
            p["torso_lean"] += 4.0
            p["head_tilt"] -= 2.0
        elif personality.walk_style == "strut":
            p["torso_lean"] -= 2.0
            p["l_arm_upper_deg"] *= 1.4
            p["r_arm_upper_deg"] *= 1.4
        p["head_tilt"] *= personality.head_bob_scale
        p["l_arm_upper_deg"] *= personality.arm_swing_scale
        p["r_arm_upper_deg"] *= personality.arm_swing_scale
    
    # Reaction intensity
    if action in ("react", "surprise"):
        if personality.reaction_style == "dramatic":
            for key in ("l_arm_upper_deg", "r_arm_upper_deg"):
                p[key] *= 1.3
            p["pelvis_dy"] *= 1.5
            p["torso_lean"] *= 1.3
        elif personality.reaction_style == "subtle":
            for key in ("l_arm_upper_deg", "r_arm_upper_deg"):
                p[key] *= 0.6
            p["pelvis_dy"] *= 0.5
    
    # General posture
    p["torso_lean"] += personality.posture_lean
    
    return p


def get_emotion_for_action(action: str, personality: PersonalityProfile | None = None) -> EmotionState:
    """Get the appropriate emotion for an action, with personality influence."""
    base_name = ACTION_EMOTION_MAP.get(action, "neutral")
    emotion = EMOTION_LIBRARY.get(base_name, EMOTION_LIBRARY["neutral"])
    
    # Personality-based emotion tuning
    if personality and personality.energy_level > 0.7:
        emotion = EmotionState(
            eyebrow_angle=emotion.eyebrow_angle * 1.2,
            eyebrow_height=emotion.eyebrow_height * 1.1,
            eye_openness=emotion.eye_openness * 1.1,
            eye_shape=emotion.eye_shape,
            pupil_size=emotion.pupil_size,
            pupil_offset_y=emotion.pupil_offset_y,
            mouth_shape=emotion.mouth_shape,
            mouth_openness=min(1.0, emotion.mouth_openness * 1.2),
            mouth_width=emotion.mouth_width * 1.1,
            cheek_puff=emotion.cheek_puff,
        )
    
    return emotion
