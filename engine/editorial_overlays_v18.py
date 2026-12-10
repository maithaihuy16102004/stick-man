"""Shared VEBAY 18.0 documentary, scientific, and explainer overlay primitives."""
from __future__ import annotations

import html
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _font(size: int, bold: bool = False, display: bool = False) -> ImageFont.FreeTypeFont:
    from .overlay_engine import font
    return font(size, bold=bold, display=display)


def _safe_rect(size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    return (round(w * .10), round(h * .15), round(w * .90) - 1, round(h * .80) - 1)


def _fit(draw: ImageDraw.ImageDraw, text: str, max_w: int, max_lines: int,
         start_size: int, min_size: int = 18, bold: bool = True):
    from .overlay_engine import _fit_text_lines
    return _fit_text_lines(draw, text, max_width=max_w, max_lines=max_lines,
                           start_size=start_size, minimum_size=min_size, bold=bold)


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def sanitize_credit_text(raw: Any) -> str:
    """Decode HTML entities and collapse control/multiline whitespace for credit labels."""
    return " ".join(html.unescape(str(raw or "")).split())


def map_tape_label(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                   profile: dict[str, Any] | None = None) -> None:
    """Charcoal editorial tape label anchored to a circular pin + optional connector."""
    text = str(overlay.get("text") or "").strip().upper()
    if not text:
        return
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face, lines = _fit(draw, text, round(w * .72), 1, round(w * .029), min_size=max(10, round(w * .014)), bold=True)
    tb = draw.textbbox((0, 0), lines[0], font=face)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = round(w * .026), round(w * .014)
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    cx = max(safe_l + bw // 2, min(safe_r - bw // 2, round(w * float(overlay.get("x", .50)))))
    cy = max(safe_t + bh // 2, min(safe_b - bh // 2, round(h * float(overlay.get("y", .40)))))
    x0, y0 = round(cx - bw / 2), round(cy - bh / 2)
    accent = tuple(overlay.get("accent_color") or (255, 214, 72))
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))

    # Animated sonar/radar pin dot + progressive dark-halo editorial connector
    if "pin_x" in overlay and "pin_y" in overlay:
        px = max(safe_l, min(safe_r, round(w * float(overlay["pin_x"]))))
        py = max(safe_t, min(safe_b, round(h * float(overlay["pin_y"]))))
        conn_u = _smooth(min(1.0, max(0.0, float(t)) / 0.55))
        ex = round(px + (cx - px) * conn_u)
        ey = round(py + (cy - py) * conn_u)
        draw.line((px, py, ex, ey), fill=(2, 8, 16, round(190 * alpha * local)), width=max(4, round(w * .0055)))
        draw.line((px, py, ex, ey), fill=(255, 255, 255, round(225 * alpha * local)), width=max(2, round(w * .0025)))
        pr = max(7, round(w * .011))
        sonar_env = 1.0 - _smooth(max(0.0, min(1.0, (life - 0.32) / 0.18)))
        if sonar_env > 0.02:
            ring_p = min(1.0, life / 0.45)
            ring_r = pr + round(w * .018 * ring_p)
            ring_a = round(175 * (1.0 - ring_p) * sonar_env * alpha * local)
            if ring_a > 4:
                draw.ellipse(
                    (px - ring_r, py - ring_r, px + ring_r, py + ring_r),
                    outline=accent + (ring_a,),
                    width=max(1, round(w * .0022)),
                )
        draw.ellipse((px - pr, py - pr, px + pr, py + pr),
                     fill=accent + (round(245 * alpha * local),),
                     outline=(255, 255, 255, round(255 * alpha * local)), width=2)

    ease_out = 1.0 - (1.0 - max(0.0, min(1.0, float(t)))) ** 3
    reveal_w = max(max(8, round(w * .005) + 4), round(bw * ease_out))
    tape = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow, "RGBA").rectangle(
        (x0 + 3, y0 + 5, x0 + bw + 3, y0 + bh + 5), fill=(0, 0, 0, round(180 * alpha * local))
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))
    tape.alpha_composite(shadow)
    draw = ImageDraw.Draw(tape, "RGBA")
    draw.rectangle((x0, y0, x0 + bw, y0 + bh), fill=(12, 16, 22, round(235 * alpha * local)),
                   outline=(255, 255, 255, round(55 * alpha * local)), width=1)
    draw.rectangle((x0, y0, x0 + max(4, round(w * .005)), y0 + bh), fill=accent + (round(255 * alpha * local),))
    draw.text((x0 + (bw - tw) / 2 - tb[0], y0 + (bh - th) / 2 - tb[1]),
              lines[0], font=face, fill=(248, 250, 252, round(255 * alpha * local)))
    crop_left = max(0, x0 - 6)
    crop_right = min(w, x0 + reveal_w + (6 if reveal_w >= bw else 0))
    if crop_right > crop_left:
        revealed = tape.crop((crop_left, 0, crop_right, h))
        layer.alpha_composite(revealed, (crop_left, 0))
    if reveal_w < bw:
        lead_draw = ImageDraw.Draw(layer, "RGBA")
        lead_draw.rectangle((max(x0, x0 + reveal_w - 3), y0, min(w - 1, x0 + reveal_w), y0 + bh),
                            fill=accent + (round(230 * alpha * local),))
    from .overlay_engine import _clip_to_safe_rect
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def tectonic_divergence(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                        profile: dict[str, Any] | None = None) -> None:
    """Animated lithospheric plate-splitting cross-section with magma upwelling + safe labels."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    raw_t = max(0.0, min(1.0, float(t)))
    # Anticipation pinch (0..0.15) -> physical block split (0.15..0.82) -> settle overshoot
    if raw_t < 0.15:
        split_u = -0.05 * math.sin(math.pi * (raw_t / 0.15))
    elif raw_t < 0.82:
        split_u = _smooth((raw_t - 0.15) / 0.67) * 1.04
    else:
        split_u = 1.04 - 0.04 * _smooth((raw_t - 0.82) / 0.18)

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    cw = min(safe_r - safe_l - 8, round(w * .78))
    ch = round(h * .215)
    cx = max(safe_l + cw // 2 + 4, min(safe_r - cw // 2 - 4, round(w * float(overlay.get("x", .50)))))
    cy = max(safe_t + ch // 2 + 4, min(safe_b - ch // 2 - 4, round(h * float(overlay.get("y", .30)))))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2

    vis = min(1.0, local * 2.2) * alpha
    # Upper scientific card backdrop
    draw.rounded_rectangle((x0, y0, x1, y1), radius=14,
                           fill=(10, 22, 36, round(226 * vis)),
                           outline=(255, 218, 152, round(230 * vis)), width=max(2, round(w * .004)))
    badge = str(overlay.get("disclosure") or "SƠ ĐỒ MẶT CẮT: TÁCH GIÃN MẢNG").upper()
    b_face, b_lines = _fit(draw, badge, cw - 24, 1, round(w * .023), max(9, round(w * .013)), True)
    bb = draw.textbbox((0, 0), b_lines[0], font=b_face)
    draw.text((cx - (bb[2] - bb[0]) / 2, y0 + round(ch * .05)), b_lines[0], font=b_face,
              fill=(255, 226, 172, round(255 * vis)))

    stage_top = y0 + round(ch * .21)
    stage_bot = y1 - round(ch * .22)
    slab_h = stage_bot - stage_top
    slide_px = round(cw * .115 * max(-0.04, split_u))
    half_gap = max(2, round(cw * .008) + slide_px)
    magma_u = _smooth(max(0.0, (raw_t - 0.10) / 0.72))

    # Central glowing magma chamber & rising dike plume inside the widening rift
    plume_w = half_gap + round(cw * .035)
    plume_top = round(stage_bot - slab_h * (0.25 + 0.68 * magma_u))
    draw.polygon([(cx - plume_w, stage_bot), (cx - max(4, half_gap // 2), plume_top),
                  (cx + max(4, half_gap // 2), plume_top), (cx + plume_w, stage_bot)],
                 fill=(242, 92, 38, round(235 * vis)))
    draw.polygon([(cx - max(3, plume_w // 2), stage_bot), (cx - 2, round(plume_top + slab_h * .12)),
                  (cx + 2, round(plume_top + slab_h * .12)), (cx + max(3, plume_w // 2), stage_bot)],
                 fill=(255, 218, 92, round(250 * vis)))

    # Two physical lithospheric plate slabs moving apart
    slab_w = max(44, round(cw * .33))
    crust_h = round(slab_h * .30)
    left_label = str(overlay.get("left_label") or "MẢNG BẮC MỸ").upper()
    right_label = str(overlay.get("right_label") or "MẢNG Á–ÂU").upper()
    l_face = _font(max(11, round(w * .020)), bold=True)
    for sign, label, top_col in ((-1, left_label, (56, 152, 236)), (1, right_label, (238, 134, 54))):
        edge_in = cx + sign * half_gap
        edge_out = max(x0 + 10, min(x1 - 10, edge_in + sign * slab_w))
        sx0, sx1 = min(edge_in, edge_out), max(edge_in, edge_out)
        draw.rectangle((sx0, stage_top + crust_h, sx1, stage_bot), fill=(48, 62, 78, round(248 * vis)),
                       outline=(226, 236, 248, round(200 * vis)), width=1)
        draw.rectangle((sx0, stage_top, sx1, stage_top + crust_h), fill=(*top_col, round(250 * vis)),
                       outline=(255, 250, 235, round(230 * vis)), width=1)
        # Opposing velocity chevron on slab
        ay = stage_top + crust_h + round((slab_h - crust_h) * .50)
        ax0 = round((sx0 + sx1) / 2 - sign * max(8, slab_w * .14))
        ax1 = round((sx0 + sx1) / 2 + sign * max(12, slab_w * .24))
        draw.line((ax0, ay, ax1, ay), fill=(255, 224, 96, round(255 * vis)), width=max(3, round(w * .006)))
        tip = ax1 + sign * round(w * .018)
        hh = max(5, round(w * .015))
        draw.polygon([(tip, ay), (ax1, ay - hh), (ax1, ay + hh)], fill=(255, 224, 96, round(255 * vis)))
        tb = draw.textbbox((0, 0), label, font=l_face)
        tw = tb[2] - tb[0]
        lx = max(x0 + 10, min(x1 - 10 - tw, cx + sign * (cw * .24) - tw / 2))
        draw.text((lx, stage_bot + round(ch * .04)), label, font=l_face,
                  fill=(255, 248, 232, round(255 * vis)), stroke_width=2, stroke_fill=(6, 12, 20, round(240 * vis)))

    from .overlay_engine import _clip_to_safe_rect
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def scientific_flow_field(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                          profile: dict[str, Any] | None = None) -> None:
    """Animated directional wind/ocean particles + conceptual thermal/ice band + legend."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    mode = str(overlay.get("mode") or "el_nino").lower()
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    x0 = round(w * float(overlay.get("x", .11)))
    y0 = round(h * float(overlay.get("y", .33)))
    x1 = round(w * float(overlay.get("x1", .89)))
    y1 = round(h * float(overlay.get("y1", .61)))
    x0, x1 = max(safe_l, x0), min(safe_r - 1, x1)
    y0, y1 = max(safe_t, y0), min(safe_b - 1, y1)

    pad_x = max(10, round(w * .012))
    pad_y = max(8, round(w * .010))
    leg_h = max(28, round(w * .048))
    lx = x0 + pad_x
    ly = y0 + pad_y
    leg_r = max(lx + 80, x1 - pad_x)
    plot_y0 = min(y1 - 24, ly + leg_h + pad_y)
    plot_y1 = max(plot_y0 + 24, y1 - pad_y)
    arrow_x0 = x0 + max(18, round(w * .028))
    arrow_x1 = max(arrow_x0 + 36, x1 - max(18, round(w * .028)))
    arrow_len = max(18, round(w * .034))
    head_half = max(6, round(w * .0095))

    # Frosted dark glass panel keeps arrows, blobs, and legend >= 8.0 WCAG contrast on both dark ocean and bright maps
    draw.rounded_rectangle(
        (x0, y0, x1, y1), radius=max(12, round(w * .018)),
        fill=(5, 13, 24, round(218 * alpha * local)),
        outline=(148, 242, 255, round(238 * alpha * local)),
        width=max(3, round(w * .0032)),
    )
    for g_frac in (0.34, 0.67):
        gy = plot_y0 + round((plot_y1 - plot_y0) * g_frac)
        draw.line(
            (x0 + pad_x, gy, x1 - pad_x, gy),
            fill=(120, 200, 235, round(42 * alpha * local)),
            width=max(1, round(w * .0015)),
        )

    from .overlay_engine import _clip_to_safe_rect
    heat = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(heat, "RGBA")
    arrows = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ad = ImageDraw.Draw(arrows, "RGBA")
    core_w = max(2, round(w * .0028))
    if mode == "sea_ice":
        # Cold cyan-white sea-ice extent polygon over Arctic band + 2 continuous streamlined wind ribbons (zero clutter)
        ice_y = plot_y0 + round((plot_y1 - plot_y0) * .54)
        hd.ellipse((arrow_x0, plot_y0 + 4, arrow_x1, ice_y),
                   fill=(165, 232, 255, round(92 * alpha * local)))
        heat = heat.filter(ImageFilter.GaussianBlur(max(6, round(w * .014))))
        _clip_to_safe_rect(heat, (x0 + 4, plot_y0, x1 - 4, plot_y1))
        layer.alpha_composite(heat)
        settle_life = _smooth(min(1.0, life / 0.62))
        outer_w = max(5, round(w * .0068))
        stream_span = max(40, arrow_x1 - arrow_x0)
        for row in range(2):
            ry = plot_y0 + round((plot_y1 - plot_y0) * (.32 + row * .38))
            wave_amp = max(4, round((plot_y1 - plot_y0) * .09))
            tail_x = arrow_x0 + round(stream_span * 0.14)
            head_x = arrow_x0 + round(stream_span * (0.42 + 0.44 * settle_life))
            mid_x = (tail_x + head_x) // 2
            pts = [
                (tail_x, ry + wave_amp * (1 if row == 0 else -1)),
                (mid_x, ry - wave_amp * (1 if row == 0 else -1)),
                (head_x, ry),
            ]
            ad.line(pts, fill=(165, 240, 255, round(245 * alpha * local)), width=outer_w, joint="curve")
            ad.line(pts, fill=(248, 252, 255, round(252 * alpha * local)), width=core_w, joint="curve")
            tip_x = head_x + head_half + 4
            ad.polygon([(tip_x, ry), (head_x - 2, ry - head_half), (head_x - 2, ry + head_half)],
                       fill=(225, 250, 255, round(255 * alpha * local)))
        legend_items = overlay.get("legend") or [
            ("BĂNG BIỂN BẮC CỰC", [165, 232, 255]),
            ("GIÓ / DÒNG LẠNH", [220, 248, 255]),
        ]
    else:
        # El Nino warm-water shift: before (west warm, east cool) -> after (warm shifts east)
        phase_shift = float(overlay.get("shift_phase", _smooth(max(0.0, (life - 0.35) / 0.55))))
        warm_cx = round(arrow_x0 + (arrow_x1 - arrow_x0) * (.26 + .44 * phase_shift))
        warm_rx = round((arrow_x1 - arrow_x0) * (.26 + .10 * phase_shift))
        warm_cy = (plot_y0 + plot_y1) // 2
        warm_ry = max(12, round((plot_y1 - plot_y0) * .30))
        hd.ellipse((warm_cx - warm_rx, warm_cy - warm_ry, warm_cx + warm_rx, warm_cy + warm_ry),
                   fill=(255, 92, 44, round(122 * alpha * local)))
        cool_cx = round(arrow_x0 + (arrow_x1 - arrow_x0) * (.76 - .46 * phase_shift))
        cool_rx = max(16, round((arrow_x1 - arrow_x0) * .18))
        hd.ellipse((cool_cx - cool_rx, warm_cy - warm_ry, cool_cx + cool_rx, warm_cy + warm_ry),
                   fill=(52, 168, 245, round(92 * alpha * local)))
        heat = heat.filter(ImageFilter.GaussianBlur(max(6, round(w * .016))))
        _clip_to_safe_rect(heat, (x0 + 4, plot_y0, x1 - 4, plot_y1))
        layer.alpha_composite(heat)

        direction = -1 if phase_shift < 0.45 else 1
        settle_life = _smooth(min(1.0, life / 0.62))
        p_color = (145, 242, 255) if direction < 0 else (255, 220, 122)
        outer_w = max(5, round(w * .0068))
        for row in range(3):
            ry = plot_y0 + round((plot_y1 - plot_y0) * (.20 + row * .30))
            for k in range(3):
                prog = 0.08 + ((k / 3.0 + direction * settle_life * 0.42) % 0.84)
                px = arrow_x0 + round((arrow_x1 - arrow_x0) * prog)
                x_tail = px - direction * arrow_len
                x_tip = px + direction * (head_half + 4)
                ad.line((x_tail, ry, px, ry), fill=p_color + (round(248 * alpha * local),), width=outer_w)
                ad.line((x_tail + direction * 2, ry, px, ry),
                        fill=(250, 253, 255, round(252 * alpha * local)), width=core_w)
                ad.polygon([(x_tip, ry), (px, ry - head_half), (px, ry + head_half)],
                           fill=p_color + (round(255 * alpha * local),))
                inner_h = max(3, round(head_half * 0.56))
                ad.polygon([(x_tip - direction * 2, ry), (px + direction * 1, ry - inner_h),
                            (px + direction * 1, ry + inner_h)],
                           fill=(250, 253, 255, round(255 * alpha * local)))
        legend_items = overlay.get("legend") or [
            ("NƯỚC ẤM DỊCH CHUYỂN", [255, 102, 54]),
            ("GIÓ / DÒNG ĐỔI HƯỚNG", [255, 210, 108]),
        ]

    _clip_to_safe_rect(arrows, (x0 + 6, plot_y0 + 2, x1 - 6, plot_y1 - 2))
    layer.alpha_composite(arrows)
    draw = ImageDraw.Draw(layer, "RGBA")

    # Clean high-contrast scientific legend header bar spanning cleanly inside top of panel
    dot_r = max(5, round(w * .008))
    dot_pad = dot_r * 2 + max(6, round(w * .008))
    max_leg_w = max(80, leg_r - lx)
    f_size = max(12, round(w * .021))
    face = _font(f_size, bold=True)
    while f_size > max(9, round(w * .011)):
        req_w = sum((draw.textbbox((0, 0), str(lbl), font=face)[2] - draw.textbbox((0, 0), str(lbl), font=face)[0]) + dot_pad + max(14, round(w * .018)) for lbl, _ in legend_items) + 16
        if req_w <= max_leg_w:
            break
        f_size -= 1
        face = _font(f_size, bold=True)
    draw.rounded_rectangle((lx, ly, leg_r, ly + leg_h),
                           radius=max(6, round(w * .009)),
                           fill=(8, 18, 32, round(242 * alpha * local)),
                           outline=(175, 244, 255, round(215 * alpha * local)),
                           width=max(2, round(w * .002)))
    stripe_h = max(3, round(w * .0038))
    draw.rectangle((lx + 6, ly + 2, max(lx + 12, leg_r - 6), ly + 2 + stripe_h),
                   fill=(195, 248, 255, round(245 * alpha * local)))
    cx = lx + max(10, round(w * .012))
    dot_cy = ly + (leg_h + stripe_h) // 2
    for lbl, col in legend_items:
        draw.ellipse((cx, dot_cy - dot_r, cx + dot_r * 2, dot_cy + dot_r),
                     fill=tuple(col) + (round(252 * alpha * local),))
        inner_r = max(2, dot_r // 3)
        dot_cx = cx + dot_r
        draw.ellipse((dot_cx - inner_r, dot_cy - inner_r, dot_cx + inner_r, dot_cy + inner_r),
                     fill=(250, 253, 255, round(235 * alpha * local)))
        cx += dot_pad
        lb = draw.textbbox((0, 0), str(lbl), font=face)
        ty = ly + stripe_h // 2 + max(1, (leg_h - (lb[3] - lb[1])) // 2) - lb[1]
        if cx + (lb[2] - lb[0]) <= leg_r - 6:
            draw.text((cx, ty), str(lbl), font=face, fill=(250, 253, 255, round(255 * alpha * local)))
        cx += (lb[2] - lb[0]) + max(14, round(w * .018))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def timezone_calendar_gag(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                          profile: dict[str, Any] | None = None) -> None:
    """Verified UTC calendar flip cards + brief contextual original visual reaction."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    y = max(safe_t, round(h * float(overlay.get("y", .43))))
    cw = round(w * .36)
    ch = round(w * .20)
    left_x = safe_l
    right_x = safe_r - cw
    cards = [
        (left_x, str(overlay.get("left_title") or "SAMOA (UTC+13)"),
         str(overlay.get("left_day") or "THỨ BẢY"), (68, 224, 224)),
        (right_x, str(overlay.get("right_title") or "MỸ SAMOA (UTC-11)"),
         str(overlay.get("right_day") or "THỨ SÁU"), (255, 206, 74)),
    ]
    t_face = _font(round(w * .022), bold=True)
    d_face = _font(round(w * .044), bold=True, display=True)
    for x, title, day_txt, accent in cards:
        draw.rounded_rectangle((x, y, x + cw, y + ch), radius=14,
                               fill=(6, 14, 25, round(232 * alpha * local)),
                               outline=accent + (round(220 * alpha * local),), width=2)
        draw.rectangle((x, y, x + cw, y + round(w * .055)), fill=accent + (round(235 * alpha * local),))
        tb = draw.textbbox((0, 0), title, font=t_face)
        draw.text((x + (cw - (tb[2] - tb[0])) / 2, y + round(w * .013)), title, font=t_face,
                  fill=(8, 15, 22, round(255 * alpha * local)))
        db = draw.textbbox((0, 0), day_txt, font=d_face)
        draw.text((x + (cw - (db[2] - db[0])) / 2, y + round(w * .095)), day_txt, font=d_face,
                  fill=(250, 252, 255, round(255 * alpha * local)))

    # Brief contextual visual reaction badge (original vector gag, no detached clipart)
    gag_text = str(overlay.get("gag_text") or "CÙNG MỘT BIỂN · CÁCH NHAU 24 GIỜ!")
    gag_in = _smooth((life - 0.45) / 0.18)
    gag_out = _smooth((0.96 - life) / 0.12)
    gag_a = alpha * min(gag_in, gag_out)
    if gag_a > 0.05:
        g_face = _font(round(w * .028), bold=True, display=True)
        gb = draw.textbbox((0, 0), gag_text, font=g_face)
        gw = gb[2] - gb[0] + round(w * .06)
        gh = (gb[3] - gb[1]) + round(w * .03)
        gx = round((w - gw) / 2)
        gy = min(safe_b - gh, y + ch + round(w * .03))
        draw.rounded_rectangle((gx, gy, gx + gw, gy + gh), radius=14,
                               fill=(255, 214, 58, round(245 * gag_a)),
                               outline=(8, 14, 22, round(245 * gag_a)), width=3)
        draw.text((gx + (gw - (gb[2] - gb[0])) / 2, gy + round(w * .013)),
                  gag_text, font=g_face, fill=(10, 16, 24, round(255 * gag_a)))
    from .overlay_engine import _clip_to_safe_rect
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def canal_lock_diagram(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                       profile: dict[str, Any] | None = None) -> None:
    """Multi-layer animated canal-lock cross-section: gates, water mask, synced vessel."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    raw_life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    p0 = float(overlay.get("phase_start", 0.0))
    p1 = float(overlay.get("phase_end", 1.0))
    life = max(0.0, min(1.0, p0 + (p1 - p0) * raw_life))
    if local <= 0.01:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    x0 = safe_l
    x1 = safe_r
    y0 = max(safe_t, round(h * float(overlay.get("top", .28))))
    y1 = min(safe_b - round(h * .14), y0 + round(h * .36))
    bw = x1 - x0
    bh = y1 - y0
    draw.rounded_rectangle((x0, y0, x1, y1), radius=18,
                           fill=(7, 16, 28, round(238 * alpha * local)),
                           outline=(80, 216, 236, round(180 * alpha * local)), width=2)

    # Coordinate geometry of lower basin -> lock chamber -> upper basin
    cham_l = x0 + round(bw * .30)
    cham_r = x0 + round(bw * .70)
    floor_y = y0 + round(bh * .84)
    low_water_y = y0 + round(bh * .68)
    high_water_y = y0 + round(bh * .44)

    # Timeline stages across life [0..1]:
    # 0.00-0.25: lower gate open, ship enters chamber
    # 0.25-0.38: lower gate closes
    # 0.38-0.70: water fills & rises smoothly, lifting ship vertically
    # 0.70-0.82: upper gate opens
    # 0.82-1.00: ship sails out into upper basin
    enter_u = _smooth(life / 0.25)
    low_gate_closed = _smooth((life - 0.24) / 0.12)
    fill_u = _smooth((life - 0.36) / 0.32)
    high_gate_open = _smooth((life - 0.68) / 0.12)
    exit_u = _smooth((life - 0.80) / 0.20)

    water_y = round(low_water_y + (high_water_y - low_water_y) * fill_u)
    ship_x = round((x0 + round(bw * .08)) + (bw * .42) * enter_u + (bw * .38) * exit_u)
    ship_water_y = water_y if life < 0.78 else high_water_y

    # Water basins (clipped cleanly inside concrete floor/walls)
    draw.rectangle((x0 + 8, low_water_y, cham_l, floor_y), fill=(26, 132, 198, round(220 * alpha * local)))
    draw.rectangle((cham_r, high_water_y, x1 - 8, floor_y), fill=(26, 152, 216, round(225 * alpha * local)))
    # Lock chamber water column (animates smoothly from low_water_y to high_water_y)
    cham_col = (56, 188, 240, round(230 * alpha * local)) if fill_u > 0.02 else (26, 132, 198, round(220 * alpha * local))
    draw.rectangle((cham_l, water_y, cham_r, floor_y), fill=cham_col)
    if 0.02 < fill_u < 0.98:
        for k in range(5):
            wy = water_y + round((floor_y - water_y) * ((k / 5.0 + life * 3) % 1.0))
            draw.line((cham_l + 8, wy, cham_r - 8, wy), fill=(195, 246, 255, round(155 * alpha)), width=2)

    # Concrete steps & floor
    wall_col = (94, 108, 126, round(245 * alpha * local))
    draw.rectangle((x0 + 8, floor_y, x1 - 8, y1 - 8), fill=(62, 74, 88, round(245 * alpha * local)))
    draw.rectangle((cham_r - 8, high_water_y + 24, x1 - 8, floor_y), fill=wall_col)

    # Mechanical gates (slide vertically / pivot down when open)
    low_gate_top = round(low_water_y - 36 + (1.0 - low_gate_closed) * 58)
    high_gate_top = round(high_water_y - 36 + high_gate_open * 58)
    draw.rectangle((cham_l - 6, low_gate_top, cham_l + 6, floor_y), fill=(255, 198, 72, round(245 * alpha * local)))
    draw.rectangle((cham_r - 6, high_gate_top, cham_r + 6, floor_y), fill=(255, 198, 72, round(245 * alpha * local)))

    # Cargo vessel parented to ship_water_y
    sw, sh = round(bw * .16), round(bh * .11)
    hull = [(ship_x - sw // 2, ship_water_y - 6), (ship_x + sw // 2, ship_water_y - 6),
            (ship_x + sw // 2 - 12, ship_water_y + 10), (ship_x - sw // 2 + 10, ship_water_y + 10)]
    draw.polygon(hull, fill=(224, 92, 62, round(255 * alpha * local)), outline=(255, 255, 255, round(220 * alpha)))
    draw.rectangle((ship_x - sw // 3, ship_water_y - sh, ship_x + sw // 4, ship_water_y - 6),
                   fill=(242, 214, 132, round(255 * alpha * local)))
    draw.rectangle((ship_x - sw // 3 + 6, ship_water_y - sh - 12, ship_x - sw // 6, ship_water_y - sh),
                   fill=(248, 250, 252, round(255 * alpha * local)))

    stage_label = (
        "1. TÀU VÀO BUỒNG ÂU" if life < 0.25 else
        "2. ĐÓNG CỬA & BƠM NƯỚC DÂNG" if life < 0.70 else
        "3. MỞ CỬA TRÊN & TÀU RA KÊNH"
    )
    face = _font(round(w * .025), bold=True)
    draw.text((x0 + 22, y0 + 18), f"SƠ ĐỒ ÂU TÀU: {stage_label}", font=face,
              fill=(255, 220, 102, round(255 * alpha * local)))
    from .overlay_engine import _clip_to_safe_rect
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def _laea_projector(lon0_deg: float, lat0_deg: float):
    """Spherical Lambert Azimuthal Equal-Area (LAEA) centered on (lon0_deg, lat0_deg)."""
    import numpy as np

    radius = 6371007.181
    lon0 = math.radians(lon0_deg)
    lat0 = math.radians(lat0_deg)
    sin_lat0, cos_lat0 = math.sin(lat0), math.cos(lat0)

    def _transform(xs, ys, zs=None):
        is_scalar = np.ndim(xs) == 0
        lam = np.radians(np.asarray(xs, dtype=np.float64))
        phi = np.radians(np.asarray(ys, dtype=np.float64))
        dlam = lam - lon0
        sin_phi = np.sin(phi)
        cos_phi = np.cos(phi)
        cos_dlam = np.cos(dlam)
        denom = np.maximum(1.0 + sin_lat0 * sin_phi + cos_lat0 * cos_phi * cos_dlam, 1e-9)
        k = np.sqrt(2.0 / denom)
        ox = radius * k * cos_phi * np.sin(dlam)
        oy = radius * k * (cos_lat0 * sin_phi - sin_lat0 * cos_phi * cos_dlam)
        if is_scalar:
            ox_out, oy_out = float(ox), float(oy)
        else:
            ox_out, oy_out = ox, oy
        return (ox_out, oy_out) if zs is None else (ox_out, oy_out, zs)

    return _transform


@lru_cache(maxsize=16)
def compute_equal_area_shapes(geojson_path: str, iso_a: str, iso_b: str) -> dict[str, Any]:
    """Project two Natural Earth countries via Lambert Azimuthal Equal-Area (LAEA)."""
    import numpy as _np
    import shapely
    from shapely.geometry import shape

    data = json.loads(Path(geojson_path).read_text(encoding="utf-8"))
    by_iso = {
        str((f.get("properties") or {}).get("ADM0_A3") or "").upper(): f
        for f in data.get("features") or []
    }
    fa, fb = by_iso.get(iso_a.upper()), by_iso.get(iso_b.upper())
    if not fa or not fb:
        raise ValueError(f"missing country polygons for equal-area comparison: {iso_a}, {iso_b}")

    disp_path = Path(geojson_path).parent / "ne_10m_admin_0_disputed_areas.geojson"
    vnm_archipelagos = []
    if disp_path.is_file() and "VNM" in (iso_a.upper(), iso_b.upper()):
        from shapely.ops import unary_union
        disp_data = json.loads(disp_path.read_text(encoding="utf-8"))
        for df in disp_data.get("features") or []:
            dp = df.get("properties") or {}
            dlbl = f"{dp.get('NAME', '')} {dp.get('BRK_NAME', '')}".casefold()
            if "paracel" in dlbl or "spratly" in dlbl:
                vnm_archipelagos.append(shape(df["geometry"]))

    results = {}
    for iso, feat in ((iso_a.upper(), fa), (iso_b.upper(), fb)):
        geom = shape(feat["geometry"])
        if iso == "VNM" and vnm_archipelagos:
            from shapely.ops import unary_union
            geom = unary_union([geom, *vnm_archipelagos])
        anchor = max(geom.geoms, key=lambda g: g.area) if geom.geom_type == "MultiPolygon" else geom
        rep = anchor.representative_point()
        proj_fn = _laea_projector(rep.x, rep.y)
        ea_geom = shapely.transform(geom, lambda coords: _np.column_stack(proj_fn(coords[:, 0], coords[:, 1])))
        area_km2 = ea_geom.area / 1_000_000.0
        results[iso] = {"geom": ea_geom, "area_km2": area_km2}
    return results


def equal_area_comparison(canvas: Image.Image, folder: Path, overlay: dict,
                          t: float, alpha: float) -> None:
    """Render two equal-area projected country silhouettes with verified km2 metrics."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    geojson_rel = str(overlay.get("boundary_dataset") or "assets/natural_earth/ne_10m_admin_0_countries.geojson").strip()
    rel_p = Path(geojson_rel)
    if not geojson_rel or "\x00" in geojson_rel or rel_p.is_absolute() or rel_p.drive or ".." in rel_p.parts:
        raise ValueError(f"Unsafe boundary_dataset outside episode dir: {geojson_rel!r}")
    folder_res = folder.resolve()
    walk = folder
    for part in rel_p.parts:
        walk = walk / part
        if walk.exists():
            attrs = getattr(os.lstat(walk), "st_file_attributes", 0)
            if walk.is_symlink() or (attrs & 0x400):
                raise ValueError(f"Symlink/reparse boundary_dataset not allowed: {geojson_rel!r}")
    geojson_path = (folder / rel_p).resolve()
    if not geojson_path.is_relative_to(folder_res) or geojson_path == folder_res:
        raise ValueError(f"boundary_dataset escapes episode dir: {geojson_rel!r}")
    iso_a = str(overlay.get("iso_a") or "AUS").upper()
    iso_b = str(overlay.get("iso_b") or "GRL").upper()
    shapes = compute_equal_area_shapes(str(geojson_path), iso_a, iso_b)

    geom_a, geom_b = shapes[iso_a]["geom"], shapes[iso_b]["geom"]
    minx_a, miny_a, maxx_a, maxy_a = geom_a.bounds
    minx_b, miny_b, maxx_b, maxy_b = geom_b.bounds
    span = max(maxx_a - minx_a, maxy_a - miny_a, maxx_b - minx_b, maxy_b - miny_b, 1.0)

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    box_l, box_r = safe_l, safe_r
    box_t = max(safe_t, round(h * float(overlay.get("top", .24))))
    card_h = max(.28, min(.42, float(overlay.get("height", .35))))
    box_b = min(safe_b - round(h * .12), box_t + round(h * card_h))
    draw.rounded_rectangle((box_l, box_t, box_r, box_b), radius=16,
                           fill=(5, 14, 24, round(226 * alpha * local)),
                           outline=(84, 224, 232, round(180 * alpha * local)), width=2)

    title = str(overlay.get("title") or "SO SÁNH CÙNG TỶ LỆ DIỆN TÍCH (EQUAL-AREA)").upper()
    t_face = _font(round(w * .024), bold=True)
    draw.text((box_l + 20, box_t + 14), title, font=t_face, fill=(255, 214, 72, round(255 * alpha * local)))

    avail_w = (box_r - box_l) * 0.42
    avail_h = (box_b - box_t) * 0.54
    px_per_m = min(avail_w, avail_h) / span * local
    centers = [
        (box_l + round((box_r - box_l) * .28), box_t + round((box_b - box_t) * .46),
         geom_a, (68, 220, 218), str(overlay.get("label_a") or iso_a), shapes[iso_a]["area_km2"]),
        (box_l + round((box_r - box_l) * .72), box_t + round((box_b - box_t) * .46),
         geom_b, (255, 168, 86), str(overlay.get("label_b") or iso_b), shapes[iso_b]["area_km2"]),
    ]

    lbl_face = _font(round(w * .026), bold=True)
    num_face = _font(round(w * .030), bold=True, display=True)
    for cx, cy, geom, col, lbl, area_km2 in centers:
        gminx, gminy, gmaxx, gmaxy = geom.bounds
        gcx, gcy = (gminx + gmaxx) / 2.0, (gminy + gmaxy) / 2.0
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for poly in polys:
            coords = [
                (cx + (px - gcx) * px_per_m, cy - (py - gcy) * px_per_m)
                for px, py in poly.exterior.coords
            ]
            if len(coords) >= 3:
                draw.polygon(coords, fill=col + (round(185 * alpha * local),),
                             outline=(255, 255, 255, round(230 * alpha * local)))
        lb = draw.textbbox((0, 0), lbl, font=lbl_face)
        draw.text((cx - (lb[2] - lb[0]) / 2, box_b - round(w * .095)), lbl, font=lbl_face,
                  fill=(248, 250, 252, round(255 * alpha * local)))
        val = f"{round(area_km2 * local):,} km2".replace(",", ".")
        vb = draw.textbbox((0, 0), val, font=num_face)
        draw.text((cx - (vb[2] - vb[0]) / 2, box_b - round(w * .055)), val, font=num_face,
                  fill=col + (round(255 * alpha * local),))
    from .overlay_engine import _clip_to_safe_rect
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def _radial_scrim(size: tuple[int, int], cx: int, cy: int, rx: int, ry: int, alpha_peak: int) -> Image.Image:
    """Smooth quartic radial falloff scrim that reaches strictly zero inside ellipse bounds."""
    import numpy as _np

    w, h = max(1, int(size[0])), max(1, int(size[1]))
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if alpha_peak <= 0 or rx <= 2 or ry <= 2:
        return scrim
    x0, x1 = max(0, cx - rx), min(w, cx + rx + 1)
    y0, y1 = max(0, cy - ry), min(h, cy + ry + 1)
    if x1 <= x0 or y1 <= y0:
        return scrim
    yy, xx = _np.mgrid[y0:y1, x0:x1].astype(_np.float32)
    dx = (xx - float(cx)) / float(rx)
    dy = (yy - float(cy)) / float(ry)
    d2 = dx * dx + dy * dy
    falloff = _np.clip(1.0 - d2, 0.0, 1.0) ** 2.4
    patch_arr = _np.zeros((y1 - y0, x1 - x0, 4), dtype=_np.uint8)
    patch_arr[..., 0] = 4
    patch_arr[..., 1] = 9
    patch_arr[..., 2] = 17
    patch_arr[..., 3] = _np.round(max(0, min(255, alpha_peak)) * falloff).astype(_np.uint8)
    scrim.paste(Image.fromarray(patch_arr), (x0, y0))
    return scrim


def _apply_frosted_stage(
    canvas: Image.Image,
    layer: Image.Image,
    box: tuple[int, int, int, int],
    *,
    alpha_scale: float,
    local: float,
    tint_rgb: tuple[int, int, int] = (4, 11, 22),
    accent_rgb: tuple[int, int, int] = (122, 215, 240),
) -> None:
    """Render a seamless frosted cutaway stage with deep backdrop blur & soft cinema rim accents."""
    from .overlay_engine import _draw_frosted_plate

    w = max(1, canvas.size[0])
    x0, y0, x1, y1 = box
    rad = max(12, round(w * 0.020))
    _draw_frosted_plate(
        canvas,
        layer,
        box,
        radius=rad,
        fill_rgba=tint_rgb + (round(248 * alpha_scale * min(1.0, local * 1.30)),),
        outline_rgba=None,
        outline_width=0,
        blur_radius=max(24, round(w * 0.048)),
        shadow_cfg={"offset": [0, 10], "blur": 20, "alpha": 175},
        alpha_scale=alpha_scale,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    span = max(20, x1 - x0)
    bar_l = x0 + round(span * 0.14)
    bar_r = x1 - round(span * 0.14)
    draw.line((bar_l, y0 + 1, bar_r, y0 + 1), fill=accent_rgb + (round(128 * alpha_scale * local),), width=max(1, round(w * 0.002)))
    draw.line((bar_l, y1 - 1, bar_r, y1 - 1), fill=accent_rgb + (round(92 * alpha_scale * local),), width=max(1, round(w * 0.002)))


def map_linear_scale(
    value: float,
    domain_min: float,
    domain_max: float,
    px_start: float,
    px_end: float,
) -> float:
    """Map numeric measurement strictly proportionally to screen pixel coordinates."""
    span = float(domain_max) - float(domain_min)
    if abs(span) <= 1e-9:
        return float(px_start)
    frac = max(0.0, min(1.0, (float(value) - float(domain_min)) / span))
    return float(px_start) + (float(px_end) - float(px_start)) * frac


def _parse_metric_number(text: Any, default: float) -> float:
    """Extract numeric magnitude from formatted Vietnamese/ASCII metric labels."""
    raw = str(text or "")
    m = re.search(r"(\d+(?:[.,]\d{3})*(?:[.,]\d+)?)", raw)
    if not m:
        return float(default)
    tok = m.group(1)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", tok):
        return float(tok.replace(".", ""))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", tok):
        return float(tok.replace(",", ""))
    return float(tok.replace(",", "."))


def _format_countup_stat(stat_txt: str, count_u: float) -> str:
    """Animate leading integer/decimal numeral smoothly while preserving exact punctuation and unit."""
    if count_u >= 0.995:
        return stat_txt
    m = re.match(r"^([−-]?)(\d+(?:[.,]\d{3})*(?:[.,]\d+)?)(.*)$", stat_txt)
    if not m:
        return stat_txt
    sign, num_str, tail = m.groups()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num_str):
        target_i = int(num_str.replace(".", ""))
        cur_i = max(0, round(target_i * count_u))
        cur_str = f"{cur_i:,}".replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", num_str):
        target_i = int(num_str.replace(",", ""))
        cur_str = f"{max(0, round(target_i * count_u)):,}"
    elif "," in num_str:
        decimals = len(num_str.split(",")[1])
        val = float(num_str.replace(",", ".")) * count_u
        cur_str = f"{val:.{decimals}f}".replace(".", ",")
    elif "." in num_str:
        decimals = len(num_str.split(".")[1])
        val = float(num_str) * count_u
        cur_str = f"{val:.{decimals}f}"
    else:
        cur_str = str(max(0, round(int(num_str) * count_u)))
    return f"{sign}{cur_str}{tail}"


def _sample_quad_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    steps: int = 24,
) -> list[tuple[float, float]]:
    """Sample a smooth quadratic Bézier curve from p0 via control point p1 to p2."""
    out: list[tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / max(1, steps)
        iu = 1.0 - u
        x = iu * iu * p0[0] + 2.0 * iu * u * p1[0] + u * u * p2[0]
        y = iu * iu * p0[1] + 2.0 * iu * u * p1[1] + u * u * p2[1]
        out.append((x, y))
    return out


def _is_ce(overlay: dict[str, Any] | None, profile: dict[str, Any] | None) -> bool:
    from .curious_earth_tokens import is_curious_earth
    return is_curious_earth(overlay) or is_curious_earth(profile)


def _draw_pill_text(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    text: str,
    face: ImageFont.FreeTypeFont,
    *,
    fill_rgb: tuple[int, int, int],
    text_rgb: tuple[int, int, int],
    border_rgb: tuple[int, int, int] | None = None,
    alpha: float = 1.0,
    anchor_center_x: bool = False,
) -> None:
    bb = draw.textbbox((0, 0), text, font=face)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x = max(8, round(th * 0.52))
    pad_y = max(4, round(th * 0.28))
    x0 = (pos[0] - (tw + pad_x * 2) // 2) if anchor_center_x else pos[0]
    y0 = pos[1]
    x1 = x0 + tw + pad_x * 2
    y1 = y0 + th + pad_y * 2
    a255 = max(0, min(255, round(242 * alpha)))
    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=max(6, (y1 - y0) // 2),
        fill=fill_rgb + (a255,),
        outline=(border_rgb + (a255,)) if border_rgb else None,
        width=2 if border_rgb else 0,
    )
    draw.text(
        (x0 + pad_x - bb[0], y0 + pad_y - bb[1]),
        text,
        font=face,
        fill=text_rgb + (max(0, min(255, round(255 * alpha))),),
    )


def editorial_stat_hero(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                        profile: dict[str, Any] | None = None) -> None:
    """Monumental box-free editorial hero numeral with eased count-up over soft feathered scrim."""
    from .curious_earth_tokens import rgb as ce_rgb
    from .curious_earth_vectors import draw_cargo_pictogram_grid
    from .overlay_engine import _clip_to_safe_rect

    is_ce = _is_ce(overlay, profile)
    raw_val = sanitize_credit_text(overlay.get("value_text") or overlay.get("text") or "")
    raw_sub = sanitize_credit_text(overlay.get("subtitle") or overlay.get("label") or "")
    subtitle = raw_sub if (is_ce and overlay.get("preserve_case")) else raw_sub.upper()
    if not raw_val:
        return
    # Separate monumental numeric stat ("2.688 KM", "30%", "6.650 KM") from trailing context words.
    stat_txt = raw_val.upper()
    m_stat = re.match(
        r"^([~≈>+-−]?\s*\d+(?:[.,]\d{3})*(?:[.,]\d+)?\+?\s*(?:%|KM²|KM/H|KM|M|TỶ|TRIỆU|NGHÌN|TẤN|LẦN|GIỜ|NĂM)?)\s+(.+)$",
        stat_txt,
        re.I,
    )
    if m_stat:
        stat_txt = m_stat.group(1).strip().upper()
        extra_sub = m_stat.group(2).strip(" \t—–-·:|").upper()
        if extra_sub and extra_sub not in subtitle.upper():
            subtitle = f"{extra_sub} · {subtitle}" if subtitle else extra_sub
    elif len(stat_txt) > 14:
        m_tail = re.match(
            r"^(.+?)\s+((?:NĂM\s+)?[~≈>+-−]?\s*\d+(?:[.,]\d{3})*(?:[.,]\d+)?\+?\s*(?:%|KM²|KM/H|KM|M|TỶ\s*USD|TỶ\s*ĐỒNG|TỶ|TRIỆU|NGHÌN|TẤN|LẦN|GIỜ|NĂM|USD)?)$",
            stat_txt,
            re.I,
        )
        if m_tail:
            extra_sub = m_tail.group(1).strip(" \t—–-·:|").upper()
            stat_txt = m_tail.group(2).strip().upper()
            if extra_sub and extra_sub not in subtitle.upper():
                subtitle = f"{extra_sub} · {subtitle}" if subtitle else extra_sub
    m_approx = re.match(r"^[~≈]\s*(.+)$", stat_txt)
    if m_approx:
        stat_txt = m_approx.group(1).strip()
        if not any(tok in subtitle.upper() for tok in ("KHOẢNG", "XẤP XỈ", "GẦN")):
            subtitle = f"KHOẢNG · {subtitle}" if subtitle else "KHOẢNG"

    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", 1.0 if t >= 0.99 else local))))
    count_u = 1.0 - (1.0 - max(0.0, min(1.0, life / 0.42))) ** 3 if overlay.get("_lifetime_t") is not None else local
    display_stat = _format_countup_stat(stat_txt, count_u)
    dy = round(h * 0.016 * (1.0 - local))
    top_y = max(safe_t + 6, min(safe_b - round(h * 0.17), round(h * float(overlay.get("top", 0.155))))) + dy
    cx = (safe_l + safe_r) // 2
    cy_scrim = top_y + round(h * 0.076)
    rx_scrim = max(20, min(round(w * 0.36), cx - safe_l - 6, safe_r - cx - 6))
    ry_scrim = max(16, min(round(h * 0.082), cy_scrim - safe_t - 4, safe_b - cy_scrim - 4))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    scrim_img = _radial_scrim(
        canvas.size, cx, cy_scrim,
        rx_scrim, ry_scrim, round((176 if is_ce else 136) * alpha * local),
    )
    if is_ce:
        # Tint scrim toward ink_navy (#203B53) instead of pure black
        import numpy as _np
        s_arr = _np.asarray(scrim_img).copy()
        s_arr[..., 0], s_arr[..., 1], s_arr[..., 2] = ce_rgb("ink_navy")
        scrim_img = Image.fromarray(s_arr)
    layer.alpha_composite(scrim_img)
    draw = ImageDraw.Draw(layer, "RGBA")
    hero_ratio = 0.140 if len(stat_txt) <= 8 else (0.120 if len(stat_txt) <= 11 else 0.102)
    max_text_w = round(w * 0.76)
    try:
        val_face, _ = _fit(
            draw, stat_txt, max_text_w, 1,
            max(26, round(w * hero_ratio)), min_size=max(16, round(w * 0.034)), bold=True,
        )
        val_lines = [display_stat]
    except ValueError:
        val_face, val_lines = _fit(
            draw, display_stat, max_text_w, 2,
            max(22, round(w * 0.064)), min_size=max(14, round(w * 0.026)), bold=True,
        )
    line_gap_v = max(4, round(h * 0.005))
    val_boxes = [draw.textbbox((0, 0), ln, font=val_face) for ln in val_lines]
    vw = max((bb[2] - bb[0] for bb in val_boxes), default=0)
    line_heights_v = [max(1, bb[3] - bb[1]) for bb in val_boxes]
    vh = sum(line_heights_v) + line_gap_v * max(0, len(val_lines) - 1)
    accent = tuple(overlay.get("accent_color") or (ce_rgb("sun_gold") if is_ce else (242, 201, 107)))
    primary = tuple(overlay.get("primary_color") or (ce_rgb("cream_card") if is_ce else (248, 250, 252)))
    stroke_col = ce_rgb("ink_navy") if is_ce else (4, 10, 18)
    cur_y_v = top_y + max(2, round(h * 0.004))
    for ln, bb, lh in zip(val_lines, val_boxes, line_heights_v):
        lw = bb[2] - bb[0]
        vx = cx - lw // 2 - bb[0]
        vy = cur_y_v - bb[1]
        for sh_dy, sh_a in ((round(w * 0.009), 100), (round(w * 0.0045), 185)):
            draw.text((vx, vy + sh_dy), ln, font=val_face, fill=stroke_col + (round(sh_a * alpha * local),))
        draw.text(
            (vx, vy), ln, font=val_face,
            fill=primary + (round(255 * alpha * local),),
            stroke_width=max(2, round(w * (0.0045 if is_ce else 0.0035))),
            stroke_fill=stroke_col + (round(240 * alpha * local),),
        )
        cur_y_v += lh + line_gap_v
    bar_y = top_y + max(4, round(h * 0.008)) + vh + max(5, round(h * 0.006))
    has_life = overlay.get("_lifetime_t") is not None
    sub_local = _smooth(max(0.0, min(1.0, (life - 0.18) / 0.16))) * local if has_life else local
    bar_half = round(min(w * 0.12, max(24, vw * 0.28)) * sub_local)
    if bar_half > 4 and bar_y + 4 < safe_b:
        draw.line((cx - bar_half, bar_y, cx + bar_half, bar_y),
                  fill=accent + (round(230 * alpha * sub_local),), width=max(2, round(w * 0.0030)))
    sub_bottom_y = bar_y + 6
    if subtitle and sub_local > 0.01:
        try:
            sub_face, sub_lines = _fit(
                draw, subtitle, max_text_w, 1,
                max(13, round(w * 0.025)), min_size=max(10, round(w * 0.015)), bold=True,
            )
        except ValueError:
            sub_face, sub_lines = _fit(
                draw, subtitle, max_text_w, 2,
                max(13, round(w * 0.023)), min_size=max(10, round(w * 0.013)), bold=True,
            )
        sub_dy = round(h * 0.008 * (1.0 - sub_local / max(1e-6, local))) if has_life else 0
        line_gap_s = max(3, round(h * 0.003))
        cur_y_s = bar_y + max(6, round(h * 0.007)) + sub_dy
        for sln in sub_lines:
            sb = draw.textbbox((0, 0), sln, font=sub_face)
            sw = sb[2] - sb[0]
            sline_h = sb[3] - sb[1]
            sy = cur_y_s - sb[1]
            if cur_y_s + sline_h <= safe_b - 4:
                draw.text(
                    (cx - sw // 2 - sb[0], sy + 2), sln, font=sub_face,
                    fill=stroke_col + (round(185 * alpha * sub_local),),
                )
                draw.text(
                    (cx - sw // 2 - sb[0], sy), sln, font=sub_face,
                    fill=accent + (round(252 * alpha * sub_local),),
                    stroke_width=max(2 if is_ce else 1, round(w * 0.0022)),
                    stroke_fill=stroke_col + (round(235 * alpha * sub_local),),
                )
                sub_bottom_y = sy + sb[3] + max(6, round(h * 0.006))
            cur_y_s += sline_h + line_gap_s

    pic_frac = overlay.get("pictogram_share")
    if is_ce and pic_frac is not None:
        try:
            frac_f = float(pic_frac)
        except (TypeError, ValueError):
            frac_f = 0.0
        if 0.0 < frac_f <= 1.0 and sub_local > 0.02:
            grid_h = max(24, round(h * 0.050))
            grid_y0 = sub_bottom_y + max(4, round(h * 0.004))
            grid_y1 = min(safe_b - 6, grid_y0 + grid_h)
            if grid_y1 - grid_y0 >= 20:
                gw = round(min(w * 0.54, (safe_r - safe_l) * 0.72))
                gx0 = cx - gw // 2
                draw.rounded_rectangle(
                    (gx0 - 6, grid_y0 - 3, gx0 + gw + 6, grid_y1 + 3),
                    radius=max(8, grid_h // 4),
                    fill=ce_rgb("sky_azure") + (round(230 * alpha * sub_local),),
                    outline=ce_rgb("coastal_glow") + (round(210 * alpha * sub_local),),
                    width=2,
                )
                draw_cargo_pictogram_grid(
                    layer, (gx0, grid_y0, gx0 + gw, grid_y1),
                    filled_fraction=frac_f, total_units=20,
                    t=sub_local, alpha=alpha * sub_local,
                )

    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def ocean_depth_profile(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                        profile: dict[str, Any] | None = None) -> None:
    """Bathymetric cutaway with linear depth ruler, proportional Eiffel silhouette, plus Curious Earth ocean life."""
    from .curious_earth_tokens import rgb as ce_rgb
    from .curious_earth_vectors import draw_blue_whale, draw_eiffel_mini, draw_explorer_boat
    from .overlay_engine import _clip_to_safe_rect

    is_ce = _is_ce(overlay, profile)
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    x0 = max(safe_l + 4, round(w * 0.11))
    x1 = min(safe_r - 4, round(w * 0.89))
    y0 = max(safe_t + 6, round(h * float(overlay.get("top", 0.35))))
    y1 = min(safe_b - 6, y0 + round(h * 0.42))
    if y1 - y0 < 120:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _apply_frosted_stage(
        canvas, layer, (x0, y0, x1, y1),
        alpha_scale=alpha, local=local,
        tint_rgb=ce_rgb("ocean_deep") if is_ce else (4, 12, 26),
        accent_rgb=ce_rgb("coastal_glow") if is_ce else (92, 206, 242),
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    pad = max(12, round(w * 0.024))
    raw_title = sanitize_credit_text(overlay.get("title") or ("Độ sâu đại dương — Sâu đến mức nào?" if is_ce else "MẶT CẮT ĐỘ SÂU ĐÁY BIỂN"))
    title = raw_title if is_ce else raw_title.upper()
    t_face, t_lines = _fit(draw, title, x1 - x0 - pad * 2, 1, round(w * 0.026), max(11, round(w * 0.016)), True)
    draw.text((x0 + pad, y0 + max(8, round(h * 0.010))), t_lines[0], font=t_face,
              fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(250 * alpha * local),))

    surf_y = y0 + round((y1 - y0) * 0.20)
    bed_y = y1 - round((y1 - y0) * 0.15)
    col_l = x0 + pad + round((x1 - x0) * 0.25)
    col_r = x1 - pad
    bands = (
        (
            (0.0, 0.25, ce_rgb("ocean_shallow")),
            (0.25, 0.50, ce_rgb("ocean_deep")),
            (0.50, 0.78, (20, 79, 135)),
            (0.78, 1.0, (16, 58, 107)),
        )
        if is_ce
        else (
            (0.0, 0.25, (19, 98, 146)),
            (0.25, 0.50, (12, 58, 102)),
            (0.50, 0.78, (6, 30, 62)),
            (0.78, 1.0, (3, 14, 32)),
        )
    )
    for b0, b1, col_rgb in bands:
        by0 = round(surf_y + (bed_y - surf_y) * b0)
        by1 = round(surf_y + (bed_y - surf_y) * b1)
        draw.rectangle((col_l, by0, col_r, by1), fill=col_rgb + (round(225 * alpha * local),))

    for ray_i, (rx0, rx1, rw0, rw1) in enumerate(((0.18, 0.05, 0.28, 0.42), (0.48, 0.34, 0.58, 0.72), (0.76, 0.62, 0.88, 0.94))):
        ray_a = round(((34 if is_ce else 26) - ray_i * 5) * alpha * local)
        px_a = round(col_l + (col_r - col_l) * rx0)
        px_b = round(col_l + (col_r - col_l) * rw0)
        px_c = round(col_l + (col_r - col_l) * rw1)
        px_d = round(col_l + (col_r - col_l) * rx1)
        ry_end = round(surf_y + (bed_y - surf_y) * 0.54)
        draw.polygon([(px_a, surf_y), (px_b, surf_y), (px_c, ry_end), (px_d, ry_end)],
                     fill=(ce_rgb("coastal_glow") if is_ce else (128, 226, 255)) + (ray_a,))

    wave_pts = [
        (col_l + round((col_r - col_l) * i / 22),
         surf_y + round(math.sin(i * 0.85 + life * 4.5) * max(2, round(w * 0.0045))))
        for i in range(23)
    ]
    draw.line(wave_pts, fill=(ce_rgb("cream_card") if is_ce else (175, 244, 255)) + (round(248 * alpha * local),), width=max(2, round(w * 0.004)))

    seabed_pts = [(col_l, bed_y + 20), (col_l, bed_y - 4)]
    crest_pts = [(col_l, bed_y - 4)]
    for idx, frac in enumerate((0.15, 0.32, 0.50, 0.68, 0.84, 1.0)):
        px = round(col_l + (col_r - col_l) * frac)
        py = bed_y + (-8 if idx % 2 else 6)
        seabed_pts.append((px, py))
        crest_pts.append((px, py))
    seabed_pts.append((col_r, bed_y + 20))
    draw.polygon(seabed_pts, fill=((198, 168, 120) if is_ce else (28, 36, 48)) + (round(245 * alpha * local),))
    draw.line(crest_pts, fill=(ce_rgb("desert_sand") if is_ce else (138, 178, 210)) + (round(215 * alpha * local),), width=max(2, round(w * 0.0025)))

    # Strict linear numeric-to-pixel depth ruler + proportional 330 m Eiffel silhouette (8.25% of 4.000 m)
    gauge_x = col_l - 8
    prog_y = round(surf_y + (bed_y - surf_y) * _smooth(local))
    draw.line((gauge_x, surf_y, gauge_x, prog_y),
              fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(245 * alpha * local),),
              width=max(2, round(w * 0.004)))
    depth_val = sanitize_credit_text(overlay.get("depth_label") or "4.000 M").upper()
    max_depth_m = max(400.0, _parse_metric_number(depth_val, 4000.0))
    eiffel_m = 330.0
    eiffel_y = round(map_linear_scale(eiffel_m, 0.0, max_depth_m, surf_y, bed_y))
    ruler_ticks = (
        (0.0, "0 M"),
        (1000.0 / max_depth_m, "1.000 M"),
        (2000.0 / max_depth_m, "2.000 M"),
        (1.0, depth_val),
    )
    longest_tick = max((txt for _, txt in ruler_ticks), key=len)
    lbl_face, _ = _fit(
        draw, longest_tick, max(72, gauge_x - x0 - pad - 4), 1,
        max(10, round(w * 0.022)), max(7, round(w * 0.011)), True,
    )
    eif_x = col_l + max(20, round((col_r - col_l) * 0.12))
    eif_h = max(8, eiffel_y - surf_y)
    half_base = max(5, round(eif_h * 0.34))
    if is_ce:
        draw_eiffel_mini(layer, eif_x, eiffel_y, eif_h, alpha=alpha * local)
    else:
        eif_col = (242, 201, 107, round(215 * alpha * local))
        eif_hi = (255, 248, 224, round(240 * alpha * local))
        draw.polygon(
            [
                (eif_x, surf_y + 1),
                (eif_x - max(2, half_base // 3), surf_y + round(eif_h * 0.55)),
                (eif_x - half_base, eiffel_y),
                (eif_x + half_base, eiffel_y),
                (eif_x + max(2, half_base // 3), surf_y + round(eif_h * 0.55)),
            ],
            fill=eif_col, outline=eif_hi,
        )
    draw.line((eif_x - half_base - 3, eiffel_y, gauge_x, eiffel_y), fill=(255, 220, 128, round(215 * alpha * local)), width=max(1, round(w * 0.002)))
    eif_lbl = "330 M · EIFFEL"
    eif_face, eif_lines = _fit(
        draw, eif_lbl, max(78, col_r - eif_x - half_base - 20), 1,
        max(10, round(w * 0.020)), max(7, round(w * 0.011)), True,
    )
    eif_ty = max(surf_y + 4, eiffel_y - round(eif_face.size * 0.45))
    draw.line((eif_x + half_base + 2, eiffel_y, eif_x + half_base + 14, eiffel_y),
              fill=(242, 201, 107, round(215 * alpha * local)), width=1)
    draw.text((eif_x + half_base + 18, eif_ty), eif_lines[0], font=eif_face,
              fill=(ce_rgb("cream_card") if is_ce else (255, 232, 165)) + (round(252 * alpha * local),),
              stroke_width=1, stroke_fill=(ce_rgb("ink_navy") if is_ce else (3, 8, 16)) + (round(220 * alpha * local),))

    if is_ce:
        # Playful magnified 12x loupe callout + explorer boat on surface + blue whale mid-water
        loupe_r = max(18, round((col_r - col_l) * 0.088))
        loupe_x = col_r - loupe_r - max(8, round(w * 0.012))
        loupe_y = surf_y + loupe_r + max(6, round(h * 0.006))
        draw.ellipse(
            (loupe_x - loupe_r, loupe_y - loupe_r, loupe_x + loupe_r, loupe_y + loupe_r),
            fill=ce_rgb("sky_azure") + (round(210 * alpha * local),),
            outline=ce_rgb("sun_gold") + (round(240 * alpha * local),), width=2,
        )
        draw_eiffel_mini(layer, loupe_x, loupe_y + round(loupe_r * 0.55), loupe_r * 1.15, alpha=alpha * local)
        lp_face = _font(max(9, round(w * 0.016)), bold=True)
        draw.text((loupe_x - loupe_r, loupe_y + loupe_r + 2), "SOI 12X", font=lp_face,
                  fill=ce_rgb("sun_gold") + (round(248 * alpha * local),))
        boat_x = col_l + round((col_r - col_l) * 0.52)
        draw_explorer_boat(layer, boat_x, surf_y - max(6, round(h * 0.006)), max(12, round(w * 0.028)), bob_phase=life * 2.0, alpha=alpha * local)
        whale_x = col_l + round((col_r - col_l) * (0.28 + 0.06 * math.sin(life * 2.4)))
        whale_y = surf_y + round((bed_y - surf_y) * 0.52)
        draw_blue_whale(layer, whale_x, whale_y, max(14, round(w * 0.036)), swim_phase=life * 2.2, alpha=alpha * local)

    for frac, txt in ruler_ticks:
        ty = round(surf_y + (bed_y - surf_y) * frac)
        if ty <= prog_y + 8:
            draw.line((gauge_x - 6, ty, gauge_x + 8, ty), fill=(248, 250, 252, round(235 * alpha * local)), width=2)
            draw.text((x0 + pad, ty - max(7, lbl_face.size // 2)), txt, font=lbl_face,
                      fill=((ce_rgb("sun_gold") if is_ce else (242, 201, 107)) if frac == 1.0 else (ce_rgb("cream_card") if is_ce else (206, 230, 248))) + (round(250 * alpha * local),))
    draw.line((gauge_x - 5, eiffel_y, gauge_x + 7, eiffel_y), fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(245 * alpha * local),), width=2)

    sc_cx = round(col_l + (col_r - col_l) * 0.64)
    sc_cy = round(surf_y + (bed_y - surf_y - 24) * _smooth(min(1.0, 0.32 + local * 0.72)))
    for s_off in (0.0, 0.5):
        sp = (life * 1.4 + s_off) % 1.0
        sr_x = max(10, round((col_r - col_l) * 0.14 * sp))
        sr_y = max(4, round(sr_x * 0.35))
        sa = round(170 * (1.0 - sp) * alpha * local)
        if sa > 5:
            draw.ellipse((sc_cx - sr_x, bed_y - sr_y, sc_cx + sr_x, bed_y + sr_y),
                         outline=(ce_rgb("coastal_glow") if is_ce else (122, 215, 240)) + (sa,), width=2)

    sc_w = max(34, round((col_r - col_l) * 0.24))
    sc_h = max(14, round(sc_w * 0.30))
    draw.polygon([(sc_cx - 4, surf_y + 6), (sc_cx + 4, surf_y + 6), (sc_cx + sc_w // 4, sc_cy - sc_h // 2), (sc_cx - sc_w // 4, sc_cy - sc_h // 2)],
                 fill=(ce_rgb("coral_pop") if is_ce else (255, 148, 72)) + (round(74 * alpha * local),))
    wing_span = round(sc_w * 0.92)
    draw.line((sc_cx - wing_span, sc_cy, sc_cx + wing_span, sc_cy), fill=(255, 253, 245, round(240 * alpha * local)), width=max(2, round(w * 0.003)))
    for wx_off in (-0.82, -0.58, 0.58, 0.82):
        wx = sc_cx + round(wing_span * wx_off)
        wp = max(3, round(sc_w * 0.09))
        hp = max(9, round(sc_w * 0.22))
        draw.rectangle((wx - wp, sc_cy - hp, wx + wp, sc_cy + hp),
                       fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(240 * alpha * local),),
                       outline=(ce_rgb("ocean_shallow") if is_ce else (56, 189, 248)) + (round(220 * alpha * local),), width=1)
    draw.rounded_rectangle((sc_cx - sc_w // 2, sc_cy - sc_h // 2, sc_cx + sc_w // 2, sc_cy + sc_h // 2),
                           radius=max(4, sc_h // 2), fill=(255, 253, 245, round(252 * alpha * local)),
                           outline=(ce_rgb("coral_pop") if is_ce else (255, 120, 79)) + (round(240 * alpha * local),), width=2)
    draw.ellipse((sc_cx - max(5, sc_h // 2), sc_cy - max(5, sc_h // 2), sc_cx + max(5, sc_h // 2), sc_cy + max(5, sc_h // 2)),
                 fill=(255, 253, 245, round(255 * alpha * local)),
                 outline=(ce_rgb("mint_spark") if is_ce else (92, 206, 242)) + (round(240 * alpha * local),), width=2)

    raw_note = sanitize_credit_text(overlay.get("subtitle") or "NGHĨA ĐỊA TÀU VŨ TRỤ")
    note = raw_note if is_ce else raw_note.upper()
    n_face, n_lines = _fit(draw, note, col_r - col_l - 12, 1, round(w * 0.023), max(7, round(w * 0.011)), True)
    draw.text((col_l + 8, y1 - max(24, round(h * 0.028))), n_lines[0], font=n_face,
              fill=(ce_rgb("cream_card") if is_ce else (248, 250, 252)) + (round(252 * alpha * local),),
              stroke_width=(1 if is_ce else 0),
              stroke_fill=ce_rgb("ink_navy") + (round(240 * alpha * local),))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def orbital_altitude_diagram(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                             profile: dict[str, Any] | None = None) -> None:
    """Deep-space orbital contrast scene with waving astronaut, explorer boat, ~400 km ISS vs 2.688 km land."""
    from .curious_earth_tokens import rgb as ce_rgb
    from .curious_earth_vectors import draw_explorer_boat, draw_mini_astronaut
    from .overlay_engine import _clip_to_safe_rect

    is_ce = _is_ce(overlay, profile)
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    x0 = max(safe_l + 4, round(w * 0.11))
    x1 = min(safe_r - 4, round(w * 0.89))
    y0 = max(safe_t + 6, round(h * float(overlay.get("top", 0.35))))
    y1 = min(safe_b - 6, y0 + round(h * 0.41))
    if y1 - y0 < 120:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _apply_frosted_stage(
        canvas, layer, (x0, y0, x1, y1),
        alpha_scale=alpha, local=local,
        tint_rgb=ce_rgb("space_indigo") if is_ce else (3, 9, 22),
        accent_rgb=ce_rgb("sun_gold") if is_ce else (92, 206, 242),
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    orb_y = y0 + round((y1 - y0) * 0.32)
    for st_i in range(28):
        sx = x0 + 14 + round((x1 - x0 - 28) * (((st_i * 0.754877666) + 0.17) % 1.0))
        sy = y0 + 28 + round((y1 - y0 - 70) * (((st_i * 0.569840291) + 0.31) % 1.0) * 0.65)
        if orb_y - 22 <= sy <= orb_y + 42:
            continue
        tw = 0.5 + 0.5 * math.sin(life * 5.0 + st_i * 1.9)
        sr = 2 if (is_ce and st_i % 3 == 0) else (1 if st_i % 4 else 2)
        star_rgb = (ce_rgb("sun_gold") if st_i % 2 == 0 else ce_rgb("coastal_glow")) if is_ce else (220, 240, 255)
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr),
                     fill=star_rgb + (round((115 + 125 * tw) * alpha * local),))

    pad = max(12, round(w * 0.024))
    raw_title = sanitize_credit_text(overlay.get("title") or ("Trạm ISS ngay trên đầu?!" if is_ce else "KHOẢNG CÁCH QUỸ ĐẠO · KHI BAY QUA"))
    title = raw_title if is_ce else raw_title.upper()
    t_face, t_lines = _fit(draw, title, x1 - x0 - pad * 2, 1, round(w * 0.025), max(7, round(w * 0.011)), True)
    draw.text((x0 + pad, y0 + max(8, round(h * 0.010))), t_lines[0], font=t_face,
              fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(252 * alpha * local),))

    base_y = y1 - round((y1 - y0) * 0.24)
    nemo_x = x0 + pad + round((x1 - x0 - pad * 2) * 0.20)
    land_x = x1 - pad - round((x1 - x0 - pad * 2) * 0.10)
    rim_specs = (
        ((10, ce_rgb("ocean_deep") + (120,)), (6, ce_rgb("ocean_shallow") + (210,)), (3, ce_rgb("coastal_glow") + (250,)))
        if is_ce
        else ((8, (30, 118, 198, 70)), (4, (86, 196, 255, 165)), (2, (195, 242, 255, 240)))
    )
    for rim_w, col in rim_specs:
        draw.arc((x0 - 60, base_y - 10, x1 + 60, base_y + 150), 192, 348,
                 fill=col[:3] + (round(col[3] * alpha * local),), width=max(1, rim_w))

    hx = round(nemo_x + (land_x - nemo_x) * local)
    draw.line((nemo_x, base_y, hx, base_y),
              fill=(ce_rgb("coral_pop") if is_ce else (255, 120, 79)) + (round(248 * alpha * local),),
              width=max(3, round(w * 0.0045)))
    if is_ce:
        draw.chord((land_x - 16, base_y - 12, land_x + 16, base_y + 14), 180, 360,
                   fill=ce_rgb("land_warm") + (round(250 * alpha * local),),
                   outline=ce_rgb("cream_card") + (round(230 * alpha * local),), width=1)
        draw_explorer_boat(layer, nemo_x, base_y - max(5, round(h * 0.005)), max(12, round(w * 0.028)), bob_phase=life * 2.0, alpha=alpha * local)
    else:
        draw.ellipse((nemo_x - 7, base_y - 7, nemo_x + 7, base_y + 7), fill=(242, 201, 107, round(255 * alpha * local)))
        draw.ellipse((land_x - 6, base_y - 6, land_x + 6, base_y + 6), fill=(122, 215, 240, round(245 * alpha * local)))

    arc_box = (x0 - 50, orb_y - 6, x1 + 50, orb_y + 146)
    for d_i in range(0, 14, 2):
        a0 = 200 + round(140 * (d_i / 14.0))
        a1 = 200 + round(140 * ((d_i + 1) / 14.0))
        draw.arc(arc_box, a0, a1, fill=(ce_rgb("coastal_glow") if is_ce else (122, 215, 240)) + (round(150 * alpha * local),), width=max(1, round(w * 0.0024)))

    vy = round(base_y - (base_y - orb_y) * local)
    draw.line((nemo_x, base_y, nemo_x, vy),
              fill=(ce_rgb("coastal_glow") if is_ce else (122, 215, 240)) + (round(248 * alpha * local),),
              width=max(3, round(w * 0.004)))
    settle_life = _smooth(min(1.0, life / 0.64))
    if local > 0.2:
        ping_y = round(base_y - (base_y - vy) * ((settle_life * 1.35) % 1.0))
        pr_t = max(4, round(w * 0.006))
        draw.ellipse((nemo_x - pr_t, ping_y - pr_t, nemo_x + pr_t, ping_y + pr_t), fill=(255, 253, 245, round(242 * alpha * local)))

    iss_x = round(nemo_x + math.sin((settle_life - 0.5) * 1.4) * (x1 - x0) * 0.10)
    truss_half = max(36, round((x1 - x0) * 0.105))
    draw.line((iss_x - truss_half, orb_y, iss_x + truss_half, orb_y),
              fill=(255, 253, 245, round(255 * alpha * local)), width=max(3, round(w * 0.005)))
    for ox_frac in (-0.84, -0.52, 0.52, 0.84):
        px = iss_x + round(truss_half * ox_frac)
        pw_s = max(4, round(truss_half * 0.14))
        ph_s = max(14, round(truss_half * 0.44))
        draw.rectangle((px - pw_s, orb_y - ph_s, px + pw_s, orb_y + ph_s),
                       fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(245 * alpha * local),),
                       outline=(ce_rgb("ocean_shallow") if is_ce else (56, 189, 248)) + (round(220 * alpha * local),), width=1)
        draw.line((px - pw_s + 1, orb_y, px + pw_s - 1, orb_y), fill=(10, 28, 46, round(200 * alpha * local)), width=1)
    draw.rounded_rectangle((iss_x - 9, orb_y - 6, iss_x + 9, orb_y + 6), radius=3,
                           fill=(255, 253, 245, round(255 * alpha * local)),
                           outline=(ce_rgb("coral_pop") if is_ce else (255, 120, 79)) + (round(240 * alpha * local),), width=1)
    if is_ce:
        astro_x = max(x0 + pad + 32, min(x1 - pad - 32, iss_x + truss_half + max(24, round(w * 0.036))))
        draw_mini_astronaut(layer, astro_x, orb_y - 4, max(18, round(w * 0.044)), wave_phase=settle_life * 2.0, alpha=alpha * local)

    v_txt_raw = sanitize_credit_text(overlay.get("altitude_label") or "ISS BAY QUA: KHOẢNG 400 KM").upper()
    v_txt = re.sub(r"[~≈]\s*(?=\d)", "KHOẢNG ", v_txt_raw)
    h_txt = sanitize_credit_text(overlay.get("distance_label") or "ĐẤT LIỀN: 2.688 KM").upper()
    lbl_face, _ = _fit(draw, max((v_txt, h_txt), key=len), max(120, x1 - nemo_x - 24), 1,
                       round(w * 0.025), max(7, round(w * 0.011)), True)
    draw.text((nemo_x + 16, orb_y + 20), v_txt, font=lbl_face, fill=(ce_rgb("coastal_glow") if is_ce else (122, 215, 240)) + (round(255 * alpha * local),))
    draw.text((nemo_x + 14, base_y + 10), h_txt, font=lbl_face, fill=(ce_rgb("sun_gold") if is_ce else (255, 162, 126)) + (round(255 * alpha * local),))
    scale_note = sanitize_credit_text(overlay.get("scale_disclosure") or "TỶ LỆ NÉN MINH HỌA (400 KM VS 2.688 KM)").upper()
    sc_face, sc_lines = _fit(draw, scale_note, max(120, x1 - x0 - pad * 2), 1,
                             round(w * 0.019), max(7, round(w * 0.011)), True)
    sc_bb = draw.textbbox((0, 0), sc_lines[0], font=sc_face)
    draw.text((x1 - pad - (sc_bb[2] - sc_bb[0]), y1 - max(20, sc_face.size + 6)), sc_lines[0], font=sc_face,
              fill=(ce_rgb("cream_card") if is_ce else (176, 198, 220)) + (round(225 * alpha * local),))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def strait_width_caliper(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                         profile: dict[str, Any] | None = None) -> None:
    """Rich aerial strait scene with sunny coasts, turquoise shipping channel, cargo ship & 2,8 km caliper."""
    from .curious_earth_tokens import rgb as ce_rgb
    from .curious_earth_vectors import draw_cargo_ship, draw_oasis_trees_and_houses
    from .overlay_engine import _clip_to_safe_rect

    is_ce = _is_ce(overlay, profile)
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    x0 = max(safe_l + 4, round(w * 0.11))
    x1 = min(safe_r - 4, round(w * 0.89))
    y0 = max(safe_t + 6, round(h * float(overlay.get("top", 0.35))))
    y1 = min(safe_b - 6, y0 + round(h * 0.41))
    if y1 - y0 < 120:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _apply_frosted_stage(
        canvas, layer, (x0, y0, x1, y1),
        alpha_scale=alpha, local=local,
        tint_rgb=ce_rgb("ocean_deep") if is_ce else (5, 20, 38),
        accent_rgb=ce_rgb("sun_gold") if is_ce else (92, 206, 242),
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    pad = max(12, round(w * 0.024))
    chan_l = x0 + round((x1 - x0) * 0.27)
    chan_r = x1 - round((x1 - x0) * 0.27)
    mid_x = (chan_l + chan_r) // 2
    draw.rectangle((chan_l - 8, y0 + 8, chan_r + 8, y1 - 8),
                   fill=(ce_rgb("ocean_shallow") if is_ce else (11, 52, 86)) + (round(215 * alpha * local),))
    draw.rectangle((mid_x - (chan_r - chan_l) // 4, y0 + 8, mid_x + (chan_r - chan_l) // 4, y1 - 8),
                   fill=(ce_rgb("ocean_deep") if is_ce else (6, 32, 60)) + (round(225 * alpha * local),))

    left_poly = [(x0 + 4, y0 + 8), (chan_l - 12, y0 + 8), (chan_l + 6, y0 + round((y1 - y0) * 0.48)), (chan_l - 14, y1 - 8), (x0 + 4, y1 - 8)]
    right_poly = [(x1 - 4, y0 + 8), (chan_r + 12, y0 + 8), (chan_r - 6, y0 + round((y1 - y0) * 0.48)), (chan_r + 14, y1 - 8), (x1 - 4, y1 - 8)]
    draw.polygon(left_poly, fill=(ce_rgb("land_warm") if is_ce else (24, 34, 42)) + (round(246 * alpha * local),))
    draw.polygon(right_poly, fill=(ce_rgb("land_warm") if is_ce else (24, 34, 42)) + (round(246 * alpha * local),))
    draw.line(left_poly[1:4], fill=(ce_rgb("desert_sand") if is_ce else (242, 201, 107)) + (round(235 * alpha * local),), width=max(3 if is_ce else 2, round(w * 0.004)))
    draw.line(right_poly[1:4], fill=(ce_rgb("desert_sand") if is_ce else (242, 201, 107)) + (round(235 * alpha * local),), width=max(3 if is_ce else 2, round(w * 0.004)))

    cal_y = y0 + round((y1 - y0) * 0.24)
    half = round((chan_r - chan_l) * 0.5 * local)
    draw.line((mid_x - half, cal_y, mid_x + half, cal_y),
              fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(252 * alpha * local),), width=max(3, round(w * 0.0045)))
    if half > 16:
        for sx in (mid_x - half, mid_x + half):
            draw.line((sx, cal_y - 11, sx, cal_y + 11), fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(252 * alpha * local),), width=max(2, round(w * 0.003)))
    width_txt = sanitize_credit_text(overlay.get("width_label") or overlay.get("text") or "PHILLIP CHANNEL · 2,8 KM").upper()
    w_face, w_lines = _fit(draw, width_txt, x1 - x0 - pad * 2, 1, round(w * 0.030), max(7, round(w * 0.011)), True)
    wb = draw.textbbox((0, 0), w_lines[0], font=w_face)
    if is_ce:
        _draw_pill_text(
            draw, (mid_x, y0 + max(8, round(h * 0.008))), w_lines[0], w_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("sun_gold"), alpha=alpha * local, anchor_center_x=True,
        )
    else:
        draw.text((mid_x - (wb[2] - wb[0]) // 2 - wb[0], y0 + max(10, round(h * 0.012)) - wb[1]),
                  w_lines[0], font=w_face, fill=(242, 201, 107, round(255 * alpha * local)),
                  stroke_width=1, stroke_fill=(3, 8, 16, round(220 * alpha * local)))

    ship_h = max(44, round((y1 - y0) * 0.26))
    ship_w = max(17, round(ship_h * 0.36))
    ship_y = round(y1 - 68 - max(18, (y1 - y0 - ship_h - 108)) * (0.12 + 0.66 * _smooth(life)))
    if is_ce:
        draw_oasis_trees_and_houses(
            layer,
            x0 + round((chan_l - x0) * 0.44),
            y0 + round((y1 - y0) * 0.62),
            max(13, round(w * 0.030)),
            alpha=alpha * local,
        )
        ship_size = max(22, round(ship_h * 0.50))
        ship_x = mid_x - max(14, round((chan_r - chan_l) * 0.15))
        wake_start_y = ship_y + ship_size - 4
        wake_end_y = min(y1 - 44, wake_start_y + max(22, round(ship_h * 0.30)))
        for wake_w, wake_spread, wake_a in ((4, 1.9, 130), (2, 1.4, 220)):
            draw.line((ship_x, wake_start_y, ship_x - round(ship_w * wake_spread), wake_end_y),
                      fill=ce_rgb("cream_card") + (round(wake_a * alpha * local),), width=wake_w)
            draw.line((ship_x, wake_start_y, ship_x + round(ship_w * wake_spread), wake_end_y),
                      fill=ce_rgb("cream_card") + (round(wake_a * alpha * local),), width=wake_w)
        draw_cargo_ship(layer, ship_x, ship_y, ship_size, bob_phase=life * 2.0, alpha=alpha * local, vertical=True)
        sb_x = ship_x + round(ship_size * 0.58) + 6
    else:
        ship_x = mid_x - max(10, round((chan_r - chan_l) * 0.14))
        for wake_w, wake_spread, wake_a in ((4, 2.2, 85), (2, 1.7, 195)):
            wake_end_y = min(y1 - 44, ship_y + ship_h // 2 + 26)
            draw.line((ship_x, ship_y + ship_h // 2 - 4, ship_x - round(ship_w * wake_spread), wake_end_y),
                      fill=(205, 245, 255, round(wake_a * alpha * local)), width=wake_w)
            draw.line((ship_x, ship_y + ship_h // 2 - 4, ship_x + round(ship_w * wake_spread), wake_end_y),
                      fill=(205, 245, 255, round(wake_a * alpha * local)), width=wake_w)
        draw.polygon([
            (ship_x + 4, ship_y - ship_h // 2 + 4),
            (ship_x + ship_w // 2 + 4, ship_y - ship_h // 4 + 4),
            (ship_x + ship_w // 2 + 4, ship_y + ship_h // 2 + 4),
            (ship_x - ship_w // 2 + 4, ship_y + ship_h // 2 + 4),
            (ship_x - ship_w // 2 + 4, ship_y - ship_h // 4 + 4),
        ], fill=(2, 6, 14, round(150 * alpha * local)))
        draw.polygon([
            (ship_x, ship_y - ship_h // 2),
            (ship_x + ship_w // 2, ship_y - ship_h // 4),
            (ship_x + ship_w // 2, ship_y + ship_h // 2),
            (ship_x - ship_w // 2, ship_y + ship_h // 2),
            (ship_x - ship_w // 2, ship_y - ship_h // 4),
        ], fill=(42, 54, 68, round(252 * alpha * local)), outline=(248, 250, 252, round(245 * alpha * local)))
        bay_cols = ((242, 114, 72), (242, 201, 107), (92, 206, 242), (220, 74, 82))
        bay_top = ship_y - ship_h // 5
        bay_h = max(4, round(ship_h * 0.13))
        for r_i, col_rgb in enumerate(bay_cols):
            by = bay_top + r_i * (bay_h + 2)
            if by + bay_h < ship_y + ship_h // 2 - 10:
                draw.rectangle((ship_x - ship_w // 2 + 3, by, ship_x + ship_w // 2 - 3, by + bay_h),
                               fill=col_rgb + (round(240 * alpha * local),))
        draw.rectangle((ship_x - ship_w // 2 + 2, ship_y + ship_h // 2 - max(8, ship_h // 6),
                        ship_x + ship_w // 2 - 2, ship_y + ship_h // 2 - 3),
                       fill=(248, 250, 252, round(252 * alpha * local)))
        draw.ellipse((ship_x - 3, ship_y - ship_h // 2 - 2, ship_x + 3, ship_y - ship_h // 2 + 4),
                     fill=(255, 246, 178, round(250 * alpha * local)))
        sb_x = ship_x + ship_w // 2 + max(8, round(w * 0.015))

    sb_top = ship_y - ship_h // 2
    sb_bot = ship_y + ship_h // 2
    draw.line((sb_x, sb_top, sb_x, sb_bot), fill=(ce_rgb("cream_card") if is_ce else (122, 215, 240)) + (round(235 * alpha * local),), width=max(1, round(w * 0.0025)))
    draw.line((sb_x - 4, sb_top, sb_x + 4, sb_top), fill=(ce_rgb("cream_card") if is_ce else (122, 215, 240)) + (round(235 * alpha * local),), width=max(1, round(w * 0.0025)))
    draw.line((sb_x - 4, sb_bot, sb_x + 4, sb_bot), fill=(ce_rgb("cream_card") if is_ce else (122, 215, 240)) + (round(235 * alpha * local),), width=max(1, round(w * 0.0025)))
    ship_lbl_txt = "TÀU 400 M"
    sl_face, _ = _fit(draw, ship_lbl_txt, max(44, chan_r - sb_x - 6), 1, round(w * 0.020), max(7, round(w * 0.011)), True)
    sl_bb = draw.textbbox((0, 0), ship_lbl_txt, font=sl_face)
    draw.text((sb_x + 7, ship_y - (sl_bb[3] - sl_bb[1]) // 2 - sl_bb[1]),
              ship_lbl_txt, font=sl_face, fill=(ce_rgb("sun_gold") if is_ce else (176, 232, 252)) + (round(248 * alpha * local),),
              stroke_width=1, stroke_fill=(ce_rgb("ink_navy") if is_ce else (3, 8, 16)) + (round(220 * alpha * local),))

    sub = sanitize_credit_text(overlay.get("subtitle") or "TÀU CONTAINER QUA KÊNH HẸP").upper()
    s_face, s_lines = _fit(draw, sub, x1 - x0 - pad * 2, 1, round(w * 0.022), max(7, round(w * 0.011)), True)
    if is_ce:
        _draw_pill_text(
            draw, (mid_x, y1 - max(28, round(h * 0.032))), s_lines[0], s_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("coastal_glow"), alpha=alpha * local, anchor_center_x=True,
        )
    else:
        sb = draw.textbbox((0, 0), s_lines[0], font=s_face)
        draw.text((mid_x - (sb[2] - sb[0]) // 2 - sb[0], y1 - max(22, round(h * 0.026)) - sb[1]),
                  s_lines[0], font=s_face, fill=(248, 250, 252, round(248 * alpha * local)))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def river_confluence_diagram(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                             profile: dict[str, Any] | None = None) -> None:
    """Sahara vs emerald Nile confluence explainer with playful water droplets, Khartoum spark & oasis."""
    from .curious_earth_tokens import rgb as ce_rgb
    from .curious_earth_vectors import draw_oasis_trees_and_houses, draw_water_droplet
    from .overlay_engine import _clip_to_safe_rect

    is_ce = _is_ce(overlay, profile)
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    x0 = max(safe_l + 4, round(w * 0.11))
    x1 = min(safe_r - 4, round(w * 0.89))
    y0 = max(safe_t + 6, round(h * float(overlay.get("top", 0.35))))
    y1 = min(safe_b - 6, y0 + round(h * 0.41))
    if y1 - y0 < 120:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _apply_frosted_stage(
        canvas, layer, (x0, y0, x1, y1),
        alpha_scale=alpha, local=local,
        tint_rgb=ce_rgb("desert_sand") if is_ce else (22, 17, 12),
        accent_rgb=ce_rgb("land_warm") if is_ce else (242, 201, 107),
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    for arc_off in (-0.18, 0.10, 0.38):
        ay = y0 + round((y1 - y0) * (0.28 + arc_off))
        draw.arc((x0 - 20, ay, x1 + 20, ay + 90), 195, 345,
                 fill=((198, 152, 86) if is_ce else (138, 102, 58)) + (round(75 * alpha * local),), width=2)

    pad = max(12, round(w * 0.024))
    title = sanitize_credit_text(overlay.get("title") or ("Hai nhánh sông gặp nhau ở Khartoum!" if is_ce else "HỢP LƯU NILE TRẮNG & NILE XANH"))
    if not is_ce:
        title = title.upper()
    t_face, t_lines = _fit(draw, title, x1 - x0 - pad * 2, 1, round(w * 0.025), max(11, round(w * 0.015)), True)
    if is_ce:
        _draw_pill_text(
            draw, (x0 + pad, y0 + max(8, round(h * 0.008))), t_lines[0], t_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("land_warm"), alpha=alpha * local,
        )
    else:
        draw.text((x0 + pad, y0 + max(8, round(h * 0.010))), t_lines[0], font=t_face,
                  fill=(242, 201, 107, round(250 * alpha * local)))

    conf_x = x0 + round((x1 - x0) * 0.49)
    conf_y = y0 + round((y1 - y0) * 0.56)
    north_y = y0 + round((y1 - y0) * 0.24)
    white_pts = _sample_quad_bezier(
        (x0 + round((x1 - x0) * 0.22), y1 - 26),
        (x0 + round((x1 - x0) * 0.38), y0 + round((y1 - y0) * 0.72)),
        (conf_x, conf_y),
    )
    blue_pts = _sample_quad_bezier(
        (x1 - round((x1 - x0) * 0.15), y1 - 24),
        (x1 - round((x1 - x0) * 0.24), y0 + round((y1 - y0) * 0.64)),
        (conf_x, conf_y),
    )
    main_pts = _sample_quad_bezier(
        (conf_x, conf_y),
        (conf_x + round((x1 - x0) * 0.05), y0 + round((y1 - y0) * 0.37)),
        (conf_x - round((x1 - x0) * 0.02), north_y),
    )
    stroke_w = max(5, round(w * 0.008))
    if local > 0.05:
        for pts in (white_pts, blue_pts, main_pts):
            draw.line(pts, fill=(ce_rgb("land_warm") if is_ce else (46, 146, 92)) + (round(150 * alpha * local),), width=stroke_w * 3, joint="curve")
        delta_w = round((x1 - x0) * 0.14)
        draw.polygon([(conf_x - 2, north_y + 18), (conf_x - delta_w, north_y - 8), (conf_x + delta_w, north_y - 8)],
                     fill=(ce_rgb("land_warm") if is_ce else (54, 168, 102)) + (round(165 * alpha * local),))
        draw.line(white_pts, fill=(ce_rgb("mint_spark") if is_ce else (168, 238, 250)) + (round(248 * alpha * local),), width=max(4, round(stroke_w * 0.90)), joint="curve")
        draw.line(blue_pts, fill=(ce_rgb("ocean_deep") if is_ce else (68, 152, 248)) + (round(250 * alpha * local),), width=max(6, round(stroke_w * 1.25)), joint="curve")
        draw.line(main_pts, fill=(ce_rgb("ocean_shallow") if is_ce else (108, 220, 245)) + (round(252 * alpha * local),), width=max(stroke_w + 3, round(w * 0.011)), joint="curve")
        if is_ce:
            draw_oasis_trees_and_houses(layer, conf_x - round((x1 - x0) * 0.16), y0 + round((y1 - y0) * 0.38), max(12, round(w * 0.032)), alpha=alpha * local)
            for branch_pts, tint_name, offsets in (
                (white_pts, "mint", (0.28, 0.72)),
                (blue_pts, "cobalt", (0.20, 0.65)),
                (main_pts, "azure", (0.40, 0.82)),
            ):
                for off in offsets:
                    u = (life * 1.15 + off) % 1.0
                    f_idx = u * (len(branch_pts) - 1)
                    i0 = min(len(branch_pts) - 2, int(f_idx))
                    frac = f_idx - i0
                    px = round(branch_pts[i0][0] + (branch_pts[i0 + 1][0] - branch_pts[i0][0]) * frac)
                    py = round(branch_pts[i0][1] + (branch_pts[i0 + 1][1] - branch_pts[i0][1]) * frac)
                    draw_water_droplet(layer, px, py, max(9, round(w * 0.023)), tint=tint_name, alpha=alpha * local)
        else:
            for branch_pts, col in ((white_pts, (248, 252, 255)), (blue_pts, (192, 232, 255)), (main_pts, (242, 201, 107))):
                for offset in (0.0, 0.25, 0.50, 0.75):
                    u = (life * 1.4 + offset) % 1.0
                    f_idx = u * (len(branch_pts) - 1)
                    i0 = min(len(branch_pts) - 2, int(f_idx))
                    frac = f_idx - i0
                    px = round(branch_pts[i0][0] + (branch_pts[i0 + 1][0] - branch_pts[i0][0]) * frac)
                    py = round(branch_pts[i0][1] + (branch_pts[i0 + 1][1] - branch_pts[i0][1]) * frac)
                    pr = max(4, round(w * 0.0055))
                    draw.ellipse((px - pr, py - pr, px + pr, py + pr), fill=col + (round(248 * alpha * local),))
        draw.ellipse((conf_x - 14, conf_y - 14, conf_x + 14, conf_y + 14),
                     fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(105 * alpha * local),))
        draw.ellipse((conf_x - 8, conf_y - 8, conf_x + 8, conf_y + 8),
                     fill=(ce_rgb("sun_gold") if is_ce else (242, 201, 107)) + (round(255 * alpha * local),),
                     outline=(ce_rgb("ink_navy") if is_ce else (255, 255, 255)) + (round(248 * alpha * local),), width=2)

    lbl_face, _ = _fit(draw, "KHARTOUM (HỢP LƯU)", max(90, x1 - conf_x - 24), 1, round(w * 0.022), max(7, round(w * 0.011)), True)
    wx_txt = "NILE TRẮNG (~15% LŨ)"
    bx_txt = "NILE XANH (~85% LŨ)"
    max_trib_w = max(72, round((x1 - x0 - pad * 3) * 0.44))
    trib_face, _ = _fit(draw, max((wx_txt, bx_txt), key=len), max_trib_w, 1, round(w * 0.019), max(7, round(w * 0.011)), True)
    trib_y = y1 - round((y1 - y0) * 0.16)
    if is_ce:
        _draw_pill_text(
            draw, (conf_x + 12, conf_y - 14), "KHARTOUM (HỢP LƯU)", lbl_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("sun_gold"), alpha=alpha * local,
        )
        _draw_pill_text(
            draw, (x0 + pad, trib_y), wx_txt, trib_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("mint_spark"), alpha=alpha * local,
        )
        bb = draw.textbbox((0, 0), bx_txt, font=trib_face)
        bx_pill_w = (bb[2] - bb[0]) + max(8, round((bb[3] - bb[1]) * 0.52)) * 2
        _draw_pill_text(
            draw, (x1 - pad - bx_pill_w, trib_y), bx_txt, trib_face,
            fill_rgb=ce_rgb("cream_card"), text_rgb=ce_rgb("ink_navy"),
            border_rgb=ce_rgb("ocean_deep"), alpha=alpha * local,
        )
    else:
        draw.text((conf_x + 14, conf_y - 10), "KHARTOUM (HỢP LƯU)", font=lbl_face,
                  fill=(242, 201, 107, round(252 * alpha * local)))
        draw.text((x0 + pad, trib_y), wx_txt, font=trib_face,
                  fill=(175, 234, 248, round(248 * alpha * local)))
        bb = draw.textbbox((0, 0), bx_txt, font=trib_face)
        draw.text((x1 - pad - (bb[2] - bb[0]), trib_y), bx_txt, font=trib_face,
                  fill=(128, 194, 255, round(248 * alpha * local)))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)


def _select_subject_crop_top(img: Image.Image, crop_h: int) -> int:
    """Choose a vertical crop top emphasizing high-contrast subject detail over blank sky or dark void."""
    import numpy as _np

    max_top = max(0, img.height - crop_h)
    if max_top <= 8 or img.width < 16 or img.height < 16:
        return max_top // 2
    sw = 96
    sh = max(24, round(sw * img.height / max(1, img.width)))
    win_h = max(4, min(sh, round(sh * crop_h / max(1, img.height))))
    if sh <= win_h:
        return max_top // 2
    arr = _np.asarray(img.convert("RGB").resize((sw, sh), Image.Resampling.BILINEAR)).astype(_np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    sat = _np.maximum(_np.maximum(r, g), b) - _np.minimum(_np.minimum(r, g), b)
    dx = _np.abs(_np.diff(luma, axis=1, prepend=luma[:, :1]))
    dy = _np.abs(_np.diff(luma, axis=0, prepend=luma[:1, :]))
    row_edge = dx.mean(axis=1) + dy.mean(axis=1)
    row_sat = sat.mean(axis=1)
    row_luma = luma.mean(axis=1)
    sky_pen = _np.clip(row_luma - 165.0, 0.0, 85.0) * _np.clip((45.0 - row_sat) / 20.0, 0.0, 1.0) * _np.clip((10.0 - row_edge) / 6.0, 0.25, 1.0)
    dark_pen = _np.clip(22.0 - row_luma, 0.0, 22.0) * 1.1
    subject_bonus = _np.clip(165.0 - row_luma, 0.0, 90.0) * 0.18
    row_score = 1.65 * row_edge + 0.90 * row_sat + subject_bonus - 1.35 * sky_pen - dark_pen
    cs = _np.concatenate((_np.array([0.0], dtype=_np.float64), _np.cumsum(row_score, dtype=_np.float64)))
    best_i = 0
    best_val = -1e18
    for i in range(0, sh - win_h + 1):
        center_frac = (i + win_h * 0.5) / float(sh)
        win_mean = (cs[i + win_h] - cs[i]) / float(win_h) - 1.5 * abs(center_frac - 0.62)
        if win_mean > best_val:
            best_val = win_mean
            best_i = i
    mapped = round(best_i * img.height / float(sh))
    return max(0, min(max_top, mapped))


def documentary_photo_callout(canvas: Image.Image, folder: Path, overlay: dict,
                              t: float, alpha: float) -> None:
    """Map-anchored framed or seamlessly feathered editorial documentary photograph."""
    in_vid_attr = overlay.get(
        "in_video_attribution",
        (overlay.get("style") or {}).get("in_video_attribution", True),
    )
    if in_vid_attr is False:
        lic = f"{overlay.get('license') or ''} {overlay.get('credit') or ''}".strip().lower()
        if not lic or any(tok in lic for tok in ("cc by", "cc-by", "odbl", "attribution", "unknown")):
            raise PermissionError(
                f"documentary_photo_callout blocked under in_video_attribution=False: "
                f"license/credit '{lic}' requires visible attribution"
            )
    from .overlay_engine import _clip_to_safe_rect, _episode_image
    import numpy as _np

    img = _episode_image(folder, str(overlay.get("path") or ""))
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _safe_rect(canvas.size)
    local = _smooth(min(1.0, t))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    pad = max(3, round(w * .004))
    footer_h = max(24, round(w * .034))
    max_box_h = round(h * float(overlay.get("box_height", .18)))
    cw = max(48, min(safe_r - safe_l - pad * 2, round(w * float(overlay.get("width", .44)))))
    raw_ch = round(cw * float(overlay.get("aspect", .58)))
    ch = max(32, min(raw_ch, max_box_h - footer_h - pad * 2))
    x = max(safe_l + pad, min(safe_r - cw - pad - 1, round(w * float(overlay.get("x", .46)))))
    y = max(safe_t + pad, min(safe_b - ch - footer_h - pad - 1, round(h * float(overlay.get("y", .44)))))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    editorial_masked = str(overlay.get("compose_style") or "") == "editorial_masked"
    if not editorial_masked:
        shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow, "RGBA").rounded_rectangle(
            (x - pad + 3, y - pad + 6, x + cw + pad + 3, y + ch + footer_h + 6),
            radius=12, fill=(0, 0, 0, round(185 * alpha * local)),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(3, round(w * .006))))
        _clip_to_safe_rect(shadow, (safe_l, safe_t, safe_r - 1, safe_b - 1))
        layer.alpha_composite(shadow)

    draw = ImageDraw.Draw(layer, "RGBA")
    if "pin_x" in overlay and "pin_y" in overlay:
        px = max(safe_l, min(safe_r, round(w * float(overlay["pin_x"]))))
        py = max(safe_t, min(safe_b, round(h * float(overlay["pin_y"]))))
        anchor_x = x if px < x else (x + cw if px > x + cw else x + cw // 2)
        anchor_y = (y + round(ch * 0.28)) if (editorial_masked and py < y) else max(y + 8, min(y + ch - 8, py))
        conn_u = _smooth(min(1.0, max(0.0, float(t)) / 0.6))
        ex = round(px + (anchor_x - px) * conn_u)
        ey = round(py + (anchor_y - py) * conn_u)
        draw.line((px, py, ex, ey), fill=(2, 8, 16, round(190 * alpha * local)), width=max(4, round(w * .005)))
        draw.line((px, py, ex, ey), fill=(255, 224, 120, round(235 * alpha * local)), width=max(2, round(w * .0025)))
        pr = max(6, round(w * .009))
        for ring_off in (0.0, 0.5):
            rp = (life * 1.6 + ring_off) % 1.0
            rr = pr + round(w * .016 * rp)
            ra = round(170 * (1.0 - rp) * alpha * local)
            if ra > 4:
                draw.ellipse((px - rr, py - rr, px + rr, py + rr),
                             outline=(78, 232, 232, ra), width=max(1, round(w * .002)))
        draw.ellipse((px - pr, py - pr, px + pr, py + pr),
                     fill=(255, 214, 72, round(255 * alpha * local)),
                     outline=(255, 255, 255, round(255 * alpha)), width=2)

    src_ratio = img.width / max(1, img.height)
    base_kb = (1.30 if src_ratio < 1.50 else 1.08) if editorial_masked else 1.05
    kb_zoom = (base_kb + 0.10 * _smooth(life)) if editorial_masked else (base_kb + 0.09 * _smooth(life))
    kb_pan_x = (_smooth(life) - 0.5) * 0.14
    dst_ratio = cw / max(1, ch)
    if src_ratio > dst_ratio:
        base_crop_w = round(img.height * dst_ratio)
        crop_w = max(8, min(img.width, round(base_crop_w / kb_zoom)))
        crop_h = max(8, min(img.height, round(img.height / kb_zoom)))
    else:
        base_crop_h = round(img.width / dst_ratio)
        crop_w = max(8, min(img.width, round(img.width / kb_zoom)))
        crop_h = max(8, min(img.height, round(base_crop_h / kb_zoom)))
    cx_norm = max(0.0, min(1.0, 0.5 + kb_pan_x))
    left = max(0, min(img.width - crop_w, round((img.width - crop_w) * cx_norm)))
    if overlay.get("crop_y") is not None:
        top = max(0, min(img.height - crop_h, round((img.height - crop_h) * float(overlay["crop_y"]))))
    elif editorial_masked:
        top = _select_subject_crop_top(img, crop_h)
    else:
        top = max(0, min(img.height - crop_h, (img.height - crop_h) // 2))
    cropped = img.crop((left, top, left + crop_w, top + crop_h))
    resized = cropped.resize((max(16, cw), max(16, ch)), Image.Resampling.LANCZOS).convert("RGBA")
    img_rad = max(6, round(w * .012))

    if editorial_masked:
        # Super-ellipse perimeter feather + sky-aware upper atmospheric blend so overcast skies melt cleanly into sea/map.
        p_arr = _np.asarray(resized).astype(_np.float32)
        pw_img, ph_img = resized.size
        yy, xx = _np.mgrid[0:ph_img, 0:pw_img].astype(_np.float32)
        dx = _np.abs(xx - pw_img * 0.50) / max(1.0, pw_img * 0.48)
        dy = _np.abs(yy - ph_img * 0.51) / max(1.0, ph_img * 0.47)
        super_rad = (dx ** 2.6 + dy ** 2.6) ** (1.0 / 2.6)
        u_rad = _np.clip((0.97 - super_rad) / 0.22, 0.0, 1.0)
        alpha_matte = u_rad * u_rad * (3.0 - 2.0 * u_rad)

        y_frac = yy / max(1.0, float(ph_img))
        r_c, g_c, b_c = p_arr[..., 0], p_arr[..., 1], p_arr[..., 2]
        pix_luma = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
        pix_sat = _np.maximum(_np.maximum(r_c, g_c), b_c) - _np.minimum(_np.minimum(r_c, g_c), b_c)
        edge_y = _np.abs(_np.diff(pix_luma, axis=0, prepend=pix_luma[:1, :]))
        edge_x = _np.abs(_np.diff(pix_luma, axis=1, prepend=pix_luma[:, :1]))
        smooth_tex = _np.clip((18.0 - (edge_x + edge_y)) / 12.0, 0.28, 1.0)
        cool_overcast = _np.clip((b_c - r_c + 12.0) / 22.0, 0.0, 1.0)
        neutral_haze = _np.clip((36.0 - pix_sat) / 18.0, 0.0, 1.0) * _np.clip((pix_luma - 134.0) / 36.0, 0.0, 1.0)
        sky_tint = _np.maximum(cool_overcast * _np.clip((58.0 - pix_sat) / 24.0, 0.0, 1.0), neutral_haze)
        sky_y = _np.clip((0.68 - y_frac) / 0.50, 0.0, 1.0)
        sky_y_s = sky_y * sky_y * (3.0 - 2.0 * sky_y)
        sky_flat = _np.clip((pix_luma - 140.0) / 34.0, 0.0, 1.0) * smooth_tex * sky_tint
        sky_bleed = sky_y_s * sky_flat
        top_t = _np.clip((0.28 - y_frac) / 0.28, 0.0, 1.0)
        top_s = top_t * top_t * (3.0 - 2.0 * top_t)
        alpha_matte = alpha_matte * (1.0 - 0.98 * sky_bleed) * (1.0 - 0.45 * top_s * sky_tint)

        # Preserve natural daylight colors without adding a dark charcoal cap across bright skies.
        vig = 1.0 - 0.12 * (_np.clip(super_rad - 0.52, 0.0, 0.55) ** 1.4)
        p_arr[..., 0] = _np.clip((r_c * 1.03) * vig, 0.0, 255.0)
        p_arr[..., 1] = _np.clip((g_c * 1.01) * vig, 0.0, 255.0)
        p_arr[..., 2] = _np.clip((b_c * 0.99 + 1.0) * vig, 0.0, 255.0)
        resized = Image.fromarray(p_arr.astype(_np.uint8))

        mask_arr = _np.round(_np.clip(alpha_matte, 0.0, 1.0) * 255.0 * alpha * local).astype(_np.uint8)
        if mask_arr.shape[0] > 8 and mask_arr.shape[1] > 8:
            mask_arr[:3, :] = 0
            mask_arr[-3:, :] = 0
            mask_arr[:, :3] = 0
            mask_arr[:, -3:] = 0
        img_mask = Image.fromarray(mask_arr).filter(
            ImageFilter.GaussianBlur(max(3, round(min(pw_img, ph_img) * 0.035)))
        )
        m_arr = _np.asarray(img_mask).copy()
        if m_arr.shape[0] > 8 and m_arr.shape[1] > 8:
            m_arr[:3, :] = 0
            m_arr[-3:, :] = 0
            m_arr[:, :3] = 0
            m_arr[:, -3:] = 0
        img_mask = Image.fromarray(m_arr)
        from PIL import ImageChops
        resized.putalpha(ImageChops.darker(resized.getchannel("A"), img_mask))
        # Soft contoured drop-shadow following super-ellipse img_mask — never a rectangular dark frame.
        base_alpha_sample = canvas.crop((x, y, x + cw, y + ch)).getchannel("A")
        if base_alpha_sample.getextrema()[1] > 10:
            shadow_alpha = img_mask.filter(
                ImageFilter.GaussianBlur(max(4, round(min(cw, ch) * 0.04)))
            ).point(lambda v: round(v * 0.58))
            s_arr = _np.asarray(shadow_alpha).copy()
            if s_arr.shape[0] > 8 and s_arr.shape[1] > 8:
                s_arr[:3, :] = 0
                s_arr[-3:, :] = 0
                s_arr[:, :3] = 0
                s_arr[:, -3:] = 0
            shadow_patch = Image.new("RGBA", (cw, ch), (4, 10, 20, 255))
            shadow_patch.putalpha(Image.fromarray(s_arr))
            layer.alpha_composite(shadow_patch, (x, y))
    else:
        archival_polaroid = str(overlay.get("compose_style") or "") == "archival_polaroid"
        img_mask = Image.new("L", resized.size, 0)
        ImageDraw.Draw(img_mask).rounded_rectangle(
            (0, 0, resized.width - 1, resized.height - 1), radius=max(4, img_rad // 2) if archival_polaroid else img_rad, fill=255
        )
        from PIL import ImageChops
        resized.putalpha(ImageChops.darker(resized.getchannel("A"), img_mask).point(lambda v: round(v * alpha * local)))
        if archival_polaroid:
            pad_p = max(6, round(w * .009))
            draw.rounded_rectangle(
                (x - pad_p, y - pad_p, x + cw + pad_p, y + ch + footer_h + 2),
                radius=max(6, img_rad),
                fill=(247, 243, 232, round(246 * alpha * local)),
                outline=(218, 208, 186, round(235 * alpha * local)),
                width=2,
            )
            tape_w = max(24, round(cw * 0.17))
            tape_h = max(10, round(w * 0.016))
            tape_fill = (238, 219, 172, round(208 * alpha * local))
            tape_edge = (212, 190, 140, round(170 * alpha * local))
            draw.polygon([
                (x - pad_p - 4, y - pad_p + tape_h),
                (x - pad_p + tape_w, y - pad_p - 5),
                (x - pad_p + tape_w + 6, y - pad_p + tape_h - 4),
                (x - pad_p + 2, y - pad_p + tape_h * 2 - 2),
            ], fill=tape_fill, outline=tape_edge)
            rx_p = x + cw + pad_p
            draw.polygon([
                (rx_p - tape_w, y - pad_p - 5),
                (rx_p + 4, y - pad_p + tape_h),
                (rx_p - 2, y - pad_p + tape_h * 2 - 2),
                (rx_p - tape_w - 6, y - pad_p + tape_h - 4),
            ], fill=tape_fill, outline=tape_edge)
            draw.rounded_rectangle(
                (x, y + ch + 2, x + cw, y + ch + footer_h - 1),
                radius=max(4, round(w * .006)),
                fill=(14, 23, 36, round(238 * alpha * local)),
            )
            bar_w = max(3, round(w * .004))
            draw.rounded_rectangle(
                (x + 3, y + ch + 5, x + 3 + bar_w, y + ch + footer_h - 4),
                radius=max(1, bar_w // 2),
                fill=(255, 213, 79, round(248 * alpha * local)),
            )
        else:
            draw.rounded_rectangle((x - pad, y - pad, x + cw + pad, y + ch + footer_h), radius=img_rad + 4,
                                   fill=(6, 13, 22, round(242 * alpha * local)),
                                   outline=(255, 220, 108, round(225 * alpha * local)), width=2)
    layer.alpha_composite(resized, (x, y))
    draw = ImageDraw.Draw(layer, "RGBA")
    role_badge = sanitize_credit_text(
        overlay.get("role_badge")
        or ("ẢNH MINH HỌA" if overlay.get("needs_illustrative_label") else "")
    ).upper()
    if role_badge:
        rb_face, rb_lines = _fit(draw, role_badge, max(40, cw - 16), 1,
                                 round(w * .017), max(9, round(w * .010)), True)
        rb_bb = draw.textbbox((0, 0), rb_lines[0], font=rb_face)
        rw, rh = rb_bb[2] - rb_bb[0] + 14, rb_bb[3] - rb_bb[1] + 8
        if editorial_masked:
            rx0 = max(x + 8, x + (cw - rw) // 2)
            rx1 = min(x + cw - 8, rx0 + rw)
            ry0 = y + ch - rh - 4
            draw.rounded_rectangle((rx0, ry0, rx1, ry0 + rh), radius=6,
                                   fill=(5, 11, 20, round(210 * alpha * local)),
                                   outline=(242, 201, 107, round(175 * alpha * local)), width=1)
        else:
            rx1 = x + cw - 8
            rx0 = max(x + 8, rx1 - rw)
            ry0 = y + 8
            draw.rounded_rectangle((rx0, ry0, rx1, ry0 + rh), radius=6,
                                   fill=(5, 11, 20, round(215 * alpha * local)),
                                   outline=(242, 201, 107, round(190 * alpha * local)), width=1)
        draw.text((rx0 + 7 - rb_bb[0], ry0 + 4 - rb_bb[1]), rb_lines[0], font=rb_face,
                  fill=(242, 201, 107, round(250 * alpha * local)))
    caption = sanitize_credit_text(overlay.get("caption") or "")
    credit = sanitize_credit_text(overlay.get("credit") or overlay.get("caption") or "")
    if caption and caption != credit and not editorial_masked:
        cap_draw = ImageDraw.Draw(layer, "RGBA")
        cap_dot_r = max(3, round(w * .004))
        cap_max_w = max(40, cw - 20 - cap_dot_r * 2)
        cap_face = None
        cap_lines = [caption]
        for cap_try in (caption, caption[:28].rstrip() + "..." if len(caption) > 28 else caption, caption[:16]):
            try:
                cap_face, cap_lines = _fit(cap_draw, cap_try, cap_max_w, 1,
                                           round(w * .020), max(9, round(w * .011)), True)
                break
            except ValueError:
                continue
        if cap_face is None:
            cap_face = _font(max(9, round(w * .011)), bold=True)
            cap_lines = [caption[:14]]
        cap_bb = cap_draw.textbbox((0, 0), cap_lines[0], font=cap_face)
        cap_tw = cap_bb[2] - cap_bb[0]
        cap_th = cap_bb[3] - cap_bb[1]
        cap_pad_x = max(7, round(w * .008))
        cap_pad_y = max(4, round(w * .0045))
        px0 = x + 8
        py0 = y + 8
        px1 = min(x + cw - 8, px0 + cap_pad_x * 2 + cap_dot_r * 2 + 6 + cap_tw)
        py1 = min(y + ch - 8, py0 + cap_pad_y * 2 + cap_th)
        if px1 > px0 + 18 and py1 > py0 + 12:
            cap_draw.rounded_rectangle((px0, py0, px1, py1), radius=max(6, round(w * .008)),
                                       fill=(6, 14, 26, round(228 * alpha * local)),
                                       outline=(255, 214, 72, round(215 * alpha * local)), width=1)
            dot_cy = (py0 + py1) // 2
            dot_cx = px0 + cap_pad_x + cap_dot_r
            cap_draw.ellipse((dot_cx - cap_dot_r, dot_cy - cap_dot_r, dot_cx + cap_dot_r, dot_cy + cap_dot_r),
                             fill=(255, 214, 72, round(250 * alpha * local)))
            cap_ty = py0 + max(1, ((py1 - py0) - cap_th) // 2) - cap_bb[1]
            cap_draw.text((dot_cx + cap_dot_r + 6, cap_ty), cap_lines[0], font=cap_face,
                          fill=(248, 252, 255, round(255 * alpha * local)),
                          stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
    if credit:
        if len(credit) > 40:
            credit = credit[:37].rstrip() + "..."
        dot_r = max(3, round(w * .005))
        dot_y = y + ch + footer_h // 2
        draw = ImageDraw.Draw(layer, "RGBA")
        c_face = None
        c_lines = [credit]
        for attempt_txt in (credit, credit[:26].rstrip() + "...", credit[:16].rstrip() + "...", credit[:10]):
            try:
                c_face, c_lines = _fit(draw, attempt_txt, max(24, cw - dot_r * 2 - 18), 1,
                                       round(w * .022), max(10, round(w * .014)), True)
                break
            except ValueError:
                continue
        if c_face is None:
            c_face = _font(max(9, round(w * .011)), bold=True)
            c_lines = [credit[:12]]
        cb = draw.textbbox((0, 0), c_lines[0], font=c_face)
        ty = y + ch + max(2, (footer_h - (cb[3] - cb[1])) // 2) - cb[1]
        if editorial_masked:
            cw_txt = cb[2] - cb[0]
            group_w = dot_r * 2 + 8 + cw_txt
            gx = x + max(4, (cw - group_w) // 2)
            pill_h = max(footer_h - 2, (cb[3] - cb[1]) + 8)
            pill_y0 = y + ch + max(1, (footer_h - pill_h) // 2)
            draw.rounded_rectangle(
                (max(safe_l + 4, gx - 8), pill_y0, min(safe_r - 4, gx + group_w + 8), pill_y0 + pill_h),
                radius=max(6, pill_h // 2),
                fill=(5, 11, 20, round(212 * alpha * local)),
            )
            draw.ellipse((gx, dot_y - dot_r, gx + dot_r * 2, dot_y + dot_r),
                         fill=(78, 232, 232, round(245 * alpha * local)))
            draw.text((gx + dot_r * 2 + 8 - cb[0], ty), c_lines[0], font=c_face,
                      fill=(242, 247, 250, round(255 * alpha * local)),
                      stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
        else:
            draw.ellipse((x + 6, dot_y - dot_r, x + 6 + dot_r * 2, dot_y + dot_r),
                         fill=(78, 232, 232, round(245 * alpha * local)))
            draw.text((x + 12 + dot_r * 2, ty), c_lines[0], font=c_face,
                      fill=(242, 247, 250, round(255 * alpha * local)),
                      stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r - 1, safe_b - 1))
    canvas.alpha_composite(layer)
