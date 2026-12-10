"""Modular 2x-supersampled toybook vector illustrations for VEBAY 22.0 Curious Earth."""
from __future__ import annotations

import math
from typing import Any

from PIL import Image, ImageDraw

from .curious_earth_tokens import rgb


def _alpha_byte(alpha: float, value: int = 255) -> int:
    return max(0, min(255, round(value * max(0.0, min(1.0, float(alpha))))))


def _paste_2x(canvas: Image.Image, hi_res: Image.Image, dest_x: int, dest_y: int) -> None:
    w = max(1, hi_res.width // 2)
    h = max(1, hi_res.height // 2)
    sprite = hi_res.resize((w, h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(sprite, (int(dest_x), int(dest_y)))


def draw_mini_astronaut(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    wave_phase: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Draw a friendly waving mini-astronaut at 2x supersampling."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    box_w = max(32, int(round(u * 2.8)) * 2)
    box_h = max(32, int(round(u * 2.8)) * 2)
    hi = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx, sy = box_w * 0.5, box_h * 0.52
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    cream = rgb("cream_card") + (a(),)
    gold = rgb("sun_gold") + (a(),)
    coral = rgb("coral_pop") + (a(),)
    sky = rgb("ocean_shallow") + (a(),)
    glow = rgb("coastal_glow") + (a(),)
    mint = rgb("mint_spark") + (a(),)
    ol = max(2, round(s * 0.08))

    # Backpack
    d.rounded_rectangle(
        (sx - s * 0.44, sy - s * 0.16, sx - s * 0.16, sy + s * 0.34),
        radius=max(3, round(s * 0.10)),
        fill=coral, outline=navy, width=ol,
    )
    # Boots
    for side in (-1, 1):
        bx = sx + side * s * 0.15
        d.rounded_rectangle(
            (bx - s * 0.10, sy + s * 0.34, bx + s * 0.10, sy + s * 0.54),
            radius=max(3, round(s * 0.08)),
            fill=coral, outline=navy, width=ol,
        )
    # Torso
    d.rounded_rectangle(
        (sx - s * 0.28, sy - s * 0.02, sx + s * 0.28, sy + s * 0.40),
        radius=max(4, round(s * 0.14)),
        fill=cream, outline=navy, width=ol,
    )
    # Chest badge
    d.rounded_rectangle(
        (sx - s * 0.12, sy + s * 0.08, sx + s * 0.12, sy + s * 0.24),
        radius=max(2, round(s * 0.05)),
        fill=mint, outline=navy, width=max(1, ol // 2),
    )
    # Left arm (resting wave)
    d.line(
        [(sx - s * 0.25, sy + s * 0.08), (sx - s * 0.46, sy + s * 0.26)],
        fill=navy, width=max(4, round(s * 0.20)),
    )
    d.line(
        [(sx - s * 0.25, sy + s * 0.08), (sx - s * 0.46, sy + s * 0.26)],
        fill=cream, width=max(2, round(s * 0.12)),
    )
    # Right waving arm
    ang = -0.75 + 0.38 * math.sin(wave_phase * math.tau)
    wx = sx + s * 0.24 + math.cos(ang) * s * 0.34
    wy = sy + s * 0.04 + math.sin(ang) * s * 0.34
    d.line([(sx + s * 0.24, sy + s * 0.04), (wx, wy)], fill=navy, width=max(4, round(s * 0.20)))
    d.line([(sx + s * 0.24, sy + s * 0.04), (wx, wy)], fill=cream, width=max(2, round(s * 0.12)))
    d.ellipse((wx - s * 0.09, wy - s * 0.09, wx + s * 0.09, wy + s * 0.09), fill=gold, outline=navy, width=max(1, ol // 2))

    # Antenna + Gold bobble
    d.line([(sx, sy - s * 0.56), (sx, sy - s * 0.72)], fill=navy, width=max(2, ol))
    d.ellipse((sx - s * 0.09, sy - s * 0.80, sx + s * 0.09, sy - s * 0.64), fill=gold, outline=navy, width=max(1, ol // 2))

    # Helmet
    d.ellipse(
        (sx - s * 0.38, sy - s * 0.62, sx + s * 0.38, sy + s * 0.06),
        fill=cream, outline=navy, width=ol,
    )
    # Visor glass
    d.rounded_rectangle(
        (sx - s * 0.26, sy - s * 0.48, sx + s * 0.26, sy - s * 0.08),
        radius=max(4, round(s * 0.16)),
        fill=sky, outline=navy, width=max(1, ol // 2),
    )
    # Specular crescent inside visor
    d.arc(
        (sx - s * 0.20, sy - s * 0.42, sx + s * 0.16, sy - s * 0.14),
        start=200, end=295, fill=glow, width=max(2, round(s * 0.06)),
    )
    # Cute happy eyes inside visor
    for side in (-1, 1):
        ex = sx + side * s * 0.10
        ey = sy - s * 0.26
        d.ellipse((ex - s * 0.04, ey - s * 0.04, ex + s * 0.04, ey + s * 0.04), fill=cream)

    _paste_2x(canvas, hi, round(cx - box_w // 4), round(cy - box_h // 4))


def draw_explorer_boat(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    bob_phase: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Draw a cheerful yellow-and-coral explorer boat at 2x supersampling."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    box_w = max(40, int(round(u * 3.4)) * 2)
    box_h = max(32, int(round(u * 2.4)) * 2)
    hi = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx = box_w * 0.5
    sy = box_h * 0.56 + math.sin(bob_phase * math.tau) * (u * 0.08)
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    cream = rgb("cream_card") + (a(),)
    gold = rgb("sun_gold") + (a(),)
    coral = rgb("coral_pop") + (a(),)
    mint = rgb("mint_spark") + (a(),)
    glow = rgb("coastal_glow") + (a(),)
    ol = max(2, round(s * 0.075))

    # Mast + pennants
    d.line([(sx - s * 0.10, sy - s * 0.08), (sx - s * 0.10, sy - s * 0.62)], fill=navy, width=max(2, ol))
    d.polygon(
        [(sx - s * 0.08, sy - s * 0.60), (sx + s * 0.26, sy - s * 0.50), (sx - s * 0.08, sy - s * 0.40)],
        fill=coral, outline=navy, width=max(1, ol // 2),
    )
    # Sunny cabin
    d.rounded_rectangle(
        (sx - s * 0.42, sy - s * 0.24, sx + s * 0.22, sy + s * 0.06),
        radius=max(3, round(s * 0.09)),
        fill=gold, outline=navy, width=ol,
    )
    for wx in (-s * 0.24, -s * 0.02):
        d.ellipse(
            (sx + wx - s * 0.07, sy - s * 0.15, sx + wx + s * 0.07, sy - s * 0.01),
            fill=glow, outline=navy, width=max(1, ol // 2),
        )
    # Boat hull
    hull_pts = [
        (sx - s * 0.80, sy + s * 0.02),
        (sx + s * 0.85, sy + s * 0.02),
        (sx + s * 0.62, sy + s * 0.34),
        (sx - s * 0.64, sy + s * 0.34),
    ]
    d.polygon(hull_pts, fill=navy, outline=navy, width=ol)
    # Coral waterline stripe + mint life buoy
    d.polygon(
        [
            (sx - s * 0.72, sy + s * 0.04),
            (sx + s * 0.76, sy + s * 0.04),
            (sx + s * 0.68, sy + s * 0.16),
            (sx - s * 0.68, sy + s * 0.16),
        ],
        fill=coral,
    )
    d.ellipse((sx + s * 0.30, sy + s * 0.06, sx + s * 0.48, sy + s * 0.24), fill=cream, outline=mint, width=max(2, ol // 2))
    # Water ripples
    d.arc((sx - s * 0.90, sy + s * 0.26, sx - s * 0.20, sy + s * 0.44), 10, 170, fill=cream, width=max(2, ol // 2))
    d.arc((sx + s * 0.10, sy + s * 0.26, sx + s * 0.92, sy + s * 0.44), 10, 170, fill=cream, width=max(2, ol // 2))

    _paste_2x(canvas, hi, round(cx - box_w // 4), round(cy - box_h // 4))


def draw_blue_whale(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    swim_phase: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Draw a friendly swimming Blue Whale at 2x supersampling."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    box_w = max(44, int(round(u * 4.2)) * 2)
    box_h = max(32, int(round(u * 2.4)) * 2)
    hi = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx, sy = box_w * 0.48, box_h * 0.56
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    sky = rgb("ocean_shallow") + (a(),)
    cream = rgb("cream_card") + (a(),)
    glow = rgb("coastal_glow") + (a(),)
    ol = max(2, round(s * 0.07))
    tail_lift = math.sin(swim_phase * math.tau) * s * 0.10

    # Tail fluke (right)
    d.polygon(
        [
            (sx + s * 0.68, sy + tail_lift),
            (sx + s * 1.18, sy - s * 0.30 + tail_lift),
            (sx + s * 1.04, sy + s * 0.02 + tail_lift),
            (sx + s * 1.16, sy + s * 0.28 + tail_lift),
        ],
        fill=sky, outline=navy, width=ol,
    )
    # Main whale body
    d.chord(
        (sx - s * 0.96, sy - s * 0.46, sx + s * 0.86, sy + s * 0.46),
        start=0, end=360, fill=sky, outline=navy, width=ol,
    )
    # Cream grooved belly
    d.chord(
        (sx - s * 0.90, sy - s * 0.04, sx + s * 0.55, sy + s * 0.42),
        start=5, end=180, fill=cream, outline=navy, width=max(1, ol // 2),
    )
    # Little dorsal bump + cheerful eye + blush + spout
    d.ellipse((sx - s * 0.62, sy - s * 0.12, sx - s * 0.48, sy + s * 0.02), fill=navy)
    d.ellipse((sx - s * 0.55, sy - s * 0.08, sx - s * 0.50, sy - s * 0.03), fill=cream)
    for spout_dx in (-s * 0.08, s * 0.08):
        d.arc(
            (sx - s * 0.35 + spout_dx - s * 0.12, sy - s * 0.80,
             sx - s * 0.35 + spout_dx + s * 0.12, sy - s * 0.42),
            start=190, end=340, fill=glow, width=max(2, round(s * 0.065)),
        )
    _paste_2x(canvas, hi, round(cx - box_w // 4), round(cy - box_h // 4))


def draw_cargo_ship(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    bob_phase: float = 0.0,
    alpha: float = 1.0,
    vertical: bool = False,
) -> None:
    """Draw a colorful toybook container ship (horizontal left->right, or upward when vertical=True)."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    box_w = max(48, int(round(u * 4.4)) * 2)
    box_h = max(32, int(round(u * 2.4)) * 2)
    hi = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx = box_w * 0.50
    sy = box_h * 0.60 + math.sin(bob_phase * math.tau) * (u * 0.05)
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    cream = rgb("cream_card") + (a(),)
    coral = rgb("coral_pop") + (a(),)
    gold = rgb("sun_gold") + (a(),)
    mint = rgb("mint_spark") + (a(),)
    sky = rgb("ocean_shallow") + (a(),)
    ol = max(2, round(s * 0.065))

    # Stacked cargo containers
    palette_cycle = (coral, gold, mint, sky, coral, gold)
    cols = 4
    cw = s * 0.24
    ch = s * 0.16
    base_x = sx - s * 0.62
    for row in range(2):
        for col in range(cols - row):
            x0 = base_x + col * (cw + s * 0.02) + row * s * 0.04
            y0 = sy - (row + 1) * (ch + s * 0.02)
            col_fill = palette_cycle[(col + row * 2) % len(palette_cycle)]
            d.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), radius=max(2, round(s * 0.03)), fill=col_fill, outline=navy, width=max(1, ol // 2))
    # Stern bridge tower
    d.rounded_rectangle(
        (sx - s * 0.92, sy - s * 0.44, sx - s * 0.68, sy),
        radius=max(2, round(s * 0.05)),
        fill=cream, outline=navy, width=ol,
    )
    d.rectangle((sx - s * 0.87, sy - s * 0.36, sx - s * 0.72, sy - s * 0.24), fill=sky, outline=navy, width=1)
    # Hull + coral lower trim
    d.polygon(
        [
            (sx - s * 0.98, sy),
            (sx + s * 1.02, sy),
            (sx + s * 0.78, sy + s * 0.28),
            (sx - s * 0.86, sy + s * 0.28),
        ],
        fill=navy, outline=navy, width=ol,
    )
    d.polygon(
        [
            (sx - s * 0.92, sy + s * 0.14),
            (sx + s * 0.90, sy + s * 0.14),
            (sx + s * 0.78, sy + s * 0.28),
            (sx - s * 0.86, sy + s * 0.28),
        ],
        fill=coral,
    )
    if vertical:
        hi = hi.rotate(90, expand=True)
        w = max(1, hi.width // 2)
        h = max(1, hi.height // 2)
        sprite = hi.resize((w, h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(sprite, (round(cx - w * 0.5), round(cy - h * 0.5)))
        return
    _paste_2x(canvas, hi, round(cx - box_w // 4), round(cy - box_h // 4))


def draw_water_droplet(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    tint: str = "mint",
    alpha: float = 1.0,
) -> None:
    """Draw a cheerful stylized water droplet character at 2x supersampling."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    box = max(32, int(round(u * 2.4)) * 2)
    hi = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx, sy = box * 0.5, box * 0.54
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    cream = rgb("cream_card") + (a(),)
    fill_key = {"mint": "mint_spark", "cobalt": "ocean_deep", "azure": "ocean_shallow", "gold": "sun_gold"}.get(tint, "ocean_shallow")
    body = rgb(fill_key) + (a(),)
    ol = max(2, round(s * 0.08))

    pts = [
        (sx, sy - s * 0.58),
        (sx + s * 0.38, sy + s * 0.04),
        (sx + s * 0.28, sy + s * 0.42),
        (sx, sy + s * 0.50),
        (sx - s * 0.28, sy + s * 0.42),
        (sx - s * 0.38, sy + s * 0.04),
    ]
    d.polygon(pts, fill=body)
    d.ellipse((sx - s * 0.38, sy - s * 0.10, sx + s * 0.38, sy + s * 0.50), fill=body)
    # Bold navy border around droplet silhouette
    d.line(pts + [pts[0]], fill=navy, width=ol, joint="curve")
    # Highlight + happy eyes
    d.arc((sx - s * 0.28, sy - s * 0.02, sx - s * 0.04, sy + s * 0.32), 145, 240, fill=cream, width=max(2, ol // 2))
    eye_col = cream if tint == "cobalt" else navy
    for side in (-1, 1):
        ex = sx + side * s * 0.12
        ey = sy + s * 0.12
        d.ellipse((ex - s * 0.05, ey - s * 0.05, ex + s * 0.05, ey + s * 0.05), fill=eye_col)
    d.arc((sx - s * 0.10, sy + s * 0.16, sx + s * 0.10, sy + s * 0.30), 15, 165, fill=eye_col, width=max(2, round(s * 0.05)))
    _paste_2x(canvas, hi, round(cx - box // 4), round(cy - box // 4))


def draw_eiffel_mini(
    canvas: Image.Image,
    x_center: float,
    y_base: float,
    total_height_px: float,
    alpha: float = 1.0,
) -> None:
    """Draw an iconic sun-gold Eiffel Tower silhouette strictly spanning total_height_px."""
    h_px = max(14.0, float(total_height_px))
    w_px = max(10.0, h_px * 0.46)
    hi_w = max(24, int(math.ceil(w_px * 2.4)))
    hi_h = max(32, int(math.ceil(h_px * 2.2)))
    hi = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx = hi_w * 0.5
    yb = hi_h - max(4, round(hi_h * 0.04))
    ht = h_px * 2.0
    yt = yb - ht
    a = lambda v=255: _alpha_byte(alpha, v)
    gold = rgb("sun_gold") + (a(),)
    navy = rgb("ink_navy") + (a(),)
    ol = max(2, round(min(w_px, h_px) * 0.08))

    bw = w_px
    pts = [
        (sx - bw * 0.50, yb),
        (sx - bw * 0.24, yb - ht * 0.34),
        (sx - bw * 0.13, yb - ht * 0.62),
        (sx - bw * 0.04, yb - ht * 0.90),
        (sx, yt),
        (sx + bw * 0.04, yb - ht * 0.90),
        (sx + bw * 0.13, yb - ht * 0.62),
        (sx + bw * 0.24, yb - ht * 0.34),
        (sx + bw * 0.50, yb),
        (sx + bw * 0.24, yb),
        (sx + bw * 0.14, yb - ht * 0.16),
        (sx - bw * 0.14, yb - ht * 0.16),
        (sx - bw * 0.24, yb),
    ]
    d.polygon(pts, fill=gold, outline=navy, width=ol)
    # Platform decks
    for frac in (0.34, 0.62):
        dy = yb - ht * frac
        dw = bw * (0.34 if frac < 0.5 else 0.20)
        d.rounded_rectangle((sx - dw, dy - 3, sx + dw, dy + 3), radius=2, fill=navy)
    _paste_2x(canvas, hi, round(x_center - hi_w // 4), round(y_base - yb * 0.5))


def draw_oasis_trees_and_houses(
    canvas: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    alpha: float = 1.0,
) -> None:
    """Draw bright green date palms and tiny sunlit houses for rivers/oases."""
    if alpha <= 0.02 or scale <= 0.05:
        return
    u = max(4.0, float(scale))
    bw = max(48, int(round(u * 4.2)) * 2)
    bh = max(36, int(round(u * 2.6)) * 2)
    hi = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi, "RGBA")
    sx, yb = bw * 0.5, bh * 0.86
    s = u * 2.0
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    green = rgb("land_warm") + (a(),)
    cream = rgb("cream_card") + (a(),)
    coral = rgb("coral_pop") + (a(),)
    gold = rgb("sun_gold") + (a(),)
    ol = max(2, round(s * 0.06))

    # Ground hill
    d.chord((sx - s * 1.15, yb - s * 0.34, sx + s * 1.15, yb + s * 0.28), 180, 360, fill=green, outline=navy, width=ol)
    # Two little houses
    for hx, hw, hh, roof_col in ((-s * 0.42, s * 0.36, s * 0.28, coral), (s * 0.16, s * 0.30, s * 0.24, gold)):
        d.rectangle((sx + hx, yb - hh - s * 0.08, sx + hx + hw, yb - s * 0.08), fill=cream, outline=navy, width=max(1, ol // 2))
        d.polygon(
            [(sx + hx - s * 0.04, yb - hh - s * 0.08), (sx + hx + hw * 0.5, yb - hh - s * 0.24), (sx + hx + hw + s * 0.04, yb - hh - s * 0.08)],
            fill=roof_col, outline=navy, width=max(1, ol // 2),
        )
    # Palm tree
    tx = sx + s * 0.68
    d.line([(tx, yb - s * 0.06), (tx - s * 0.08, yb - s * 0.62)], fill=navy, width=max(3, ol))
    for fx, fy in ((-s * 0.34, -s * 0.54), (-s * 0.26, -s * 0.78), (s * 0.20, -s * 0.76), (s * 0.30, -s * 0.54)):
        d.chord((tx - s * 0.08 + min(0, fx), yb - s * 0.64 + min(0, fy) * 0.35, tx - s * 0.08 + max(0.08 * s, fx) + s * 0.24, yb - s * 0.40), 170, 360, fill=green, outline=navy, width=max(1, ol // 2))
    _paste_2x(canvas, hi, round(cx - bw // 4), round(cy - yb * 0.5))


def draw_cargo_pictogram_grid(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    filled_fraction: float,
    total_units: int = 20,
    t: float = 1.0,
    alpha: float = 1.0,
) -> None:
    """Render a compact 2x10 container-icon pictogram showing % global share visually."""
    x0, y0, x1, y1 = box
    w = max(20, x1 - x0)
    h = max(16, y1 - y0)
    if alpha <= 0.02 or w < 30 or h < 18:
        return
    cols = 10
    rows = max(1, (total_units + cols - 1) // cols)
    pad_x = max(4, round(w * 0.03))
    pad_y = max(3, round(h * 0.06))
    cell_w = max(8, (w - pad_x * (cols + 1)) // cols)
    cell_h = max(8, min(round(cell_w * 0.72), (h - pad_y * (rows + 1)) // rows))
    grid_w = cols * cell_w + (cols - 1) * pad_x
    grid_h = rows * cell_h + (rows - 1) * pad_y
    gx = x0 + (w - grid_w) // 2
    gy = y0 + (h - grid_h) // 2

    draw = ImageDraw.Draw(canvas, "RGBA")
    exact_units = max(0.0, min(float(total_units), float(filled_fraction) * total_units))
    anim_units = exact_units * max(0.0, min(1.0, t * 1.85))
    a = lambda v=255: _alpha_byte(alpha, v)
    navy = rgb("ink_navy") + (a(),)
    gold = rgb("sun_gold") + (a(),)
    coral = rgb("coral_pop") + (a(),)
    idle_fill = rgb("sky_azure") + (a(150),)
    idle_edge = rgb("coastal_glow") + (a(215),)

    idx = 0
    for r in range(rows):
        for c in range(cols):
            if idx >= total_units:
                break
            cx0 = gx + c * (cell_w + pad_x)
            cy0 = gy + r * (cell_h + pad_y)
            cx1 = cx0 + cell_w
            cy1 = cy0 + cell_h
            rad = max(2, min(5, cell_h // 4))
            frac_fill = max(0.0, min(1.0, anim_units - idx))
            draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=rad, fill=idle_fill, outline=idle_edge, width=1)
            if frac_fill > 0.05:
                fill_col = coral if (idx % 2 == 0) else gold
                fx1 = cx0 + max(3, round((cx1 - cx0) * frac_fill))
                draw.rounded_rectangle((cx0, cy0, fx1, cy1), radius=rad, fill=fill_col, outline=navy, width=1)
                # Subtle container ribbing
                if fx1 - cx0 >= 10:
                    mid_x = (cx0 + fx1) // 2
                    draw.line([(mid_x, cy0 + 2), (mid_x, cy1 - 2)], fill=navy, width=1)
            idx += 1
