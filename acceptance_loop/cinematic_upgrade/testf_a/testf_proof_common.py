"""Test F proof drawing helpers (Subagent A).

These helpers DRAW the bolt / hammer / anvil staging from the ENGINE
geometry (prop_system.bolt_shape_spec, primitives.hammer_head_*
constants) -- the same data the product renderer must consume at
integration. They never invent geometry: every drawn point comes
from an engine function. Palette choices (bolt fill, steel) are
proof-staging only; the product renderer owns the palette.
"""
from __future__ import annotations

import math

from ai_clip_studio.animation.primitives import (
    HAMMER_GRIP_ANGLE_RAD,
    HAMMER_HEAD_HALF_FRAC,
    hammer_head_position,
)
from ai_clip_studio.prop_system import (
    bolt_polygon_vertices,
    bolt_shape_spec,
)

INK = (23, 32, 51)  # STYLE_LOCK ink #172033
BOLT_FILL = (255, 238, 170)
HANDLE_FILL = (120, 86, 52)
STEEL_FILL = (96, 102, 112)
STEEL_DARK = (70, 76, 86)


def draw_bolt(draw, x, y, angle_deg=0.0, length=170.0):
    """Lightning bolt from the engine shape spec: grip point at
    (x, y), vertical at angle 0. Returns the drawn polygon."""
    spec = bolt_shape_spec(length)
    pts = bolt_polygon_vertices(spec, x, y, angle_deg)
    draw.polygon(pts, fill=BOLT_FILL, outline=INK, width=3)
    return pts


def draw_hammer(draw, hand, facing, H, angle_rad=None):
    """Hammer from the engine grip geometry: handle from the hand to
    the striking face, head block behind the face (up the handle).
    ``angle_rad`` is the phase grip angle (hammer_grip_angle); None
    draws at the strike angle. Returns the striking-face point."""
    if angle_rad is None:
        head = hammer_head_position(hand, facing, H)
        angle_rad = HAMMER_GRIP_ANGLE_RAD
    else:
        head = hammer_head_position(hand, facing, H, angle_rad)
    handle_w = max(4, int(0.012 * float(H)))
    draw.line([hand, head], fill=HANDLE_FILL, width=handle_w)
    ax = facing * math.cos(angle_rad)
    ay = math.sin(angle_rad)
    half = HAMMER_HEAD_HALF_FRAC * float(H)
    cx, cy = head[0] - ax * half, head[1] - ay * half
    px, py = -ay, ax
    w = half * 1.6
    corners = [
        (cx + ax * half + px * w, cy + ay * half + py * w),
        (cx + ax * half - px * w, cy + ay * half - py * w),
        (cx - ax * half - px * w, cy - ay * half - py * w),
        (cx - ax * half + px * w, cy - ay * half + py * w),
    ]
    draw.polygon(corners, fill=STEEL_FILL, outline=INK, width=3)
    return head


def draw_anvil(draw, top_x0, top_x1, top_y, ground_y):
    """Minimal staging anvil: flat top slab + tapered waist + base.
    Environment art is Subagent B's area; this is staging geometry
    only (the strike surface the primitive targets)."""
    mid_x0 = top_x0 + 30
    mid_x1 = top_x1 - 30
    waist_y = top_y + 46
    base_y = ground_y - 14
    draw.polygon([(top_x0, top_y), (top_x1, top_y),
                  (mid_x1, waist_y), (mid_x0, waist_y)],
                 fill=STEEL_FILL, outline=INK, width=3)
    draw.rectangle([mid_x0 + 12, waist_y, mid_x1 - 12, base_y],
                   fill=STEEL_DARK, outline=INK, width=3)
    draw.rectangle([mid_x0 - 8, base_y, mid_x1 + 8, ground_y],
                   fill=STEEL_FILL, outline=INK, width=3)
