"""Canvases, persistent 4-step HUD, radial zoom-blur transition, and all 9 @editornhieuchuyen widgets."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from .tokens import (
    PALETTE,
    clamp01,
    clip_to_safe_rect,
    draw_frosted_glass_panel,
    ease_in_out_cubic,
    ease_out_cubic,
    ease_out_expo,
    get_font,
    normalize_render_glyphs,
    quintic_in_out,
    render_text_sprite,
    resolve_color,
    safe_rect,
    sanitize_card_title,
    smoothstep,
    soft_pop,
    summarize_card_caption,
)


@lru_cache(maxsize=12)
def _cached_blueprint_bg(w: int, h: int) -> Image.Image:
    base = Image.new("RGB", (w, h), PALETTE["navy_blueprint"])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / max(1.0, w * 0.52)
    ny = (yy - h * 0.45) / max(1.0, h * 0.52)
    dist = np.sqrt(nx * nx + ny * ny)
    vign = np.clip(1.08 - 0.34 * (dist ** 1.45), 0.55, 1.08)[..., None]
    arr = np.asarray(base, dtype=np.float32) * vign
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")

    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid, "RGBA")
    step = max(24, round(w * 0.044))
    line_col = (255, 255, 255, 16)
    for x in range(0, w, step):
        gd.line([(x, 0), (x, h)], fill=line_col, width=1)
    for y in range(0, h, step):
        gd.line([(0, y), (w, y)], fill=line_col, width=1)
    bg.alpha_composite(grid)
    return bg


@lru_cache(maxsize=12)
def _cached_cream_bg(w: int, h: int) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / max(1.0, w * 0.56)
    ny = (yy - h * 0.5) / max(1.0, h * 0.56)
    dist = np.sqrt(nx * nx + ny * ny)
    vign = np.clip(1.02 - 0.14 * (dist ** 1.6), 0.84, 1.02)[..., None]
    rng = np.random.default_rng(2026)
    grain = rng.normal(0.0, 2.2, (h, w, 1)).astype(np.float32)
    paper = np.zeros((h, w, 3), dtype=np.float32)
    paper[..., 0] = PALETTE["cream_paper"][0]
    paper[..., 1] = PALETTE["cream_paper"][1]
    paper[..., 2] = PALETTE["cream_paper"][2]
    arr = paper * vign + grain
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def _drift_curve(t: float) -> float:
    """Smooth non-linear camera/card drift maintaining momentum across 0..1."""
    u = clamp01(t)
    return 0.30 * ease_out_cubic(u) + 0.70 * smoothstep(u)


def render_canvas_backdrop(
    size: tuple[int, int],
    mode: str,
    *,
    photo_img: Image.Image | None = None,
    t_shot: float = 0.0,
    brightness: float = 0.28,
    blur_radius: float = 20.0,
) -> Image.Image:
    """Render one of the 4 deterministic @editornhieuchuyen canvas backdrops."""
    w, h = size
    key = str(mode or "dark_blueprint_grid").strip().lower()
    if key == "warm_cream_paper":
        return _cached_cream_bg(w, h).copy()
    if key == "blurred_photo_backdrop" and photo_img is not None:
        # Smooth Ken Burns drift on the blurred editorial photo backdrop
        drift = _drift_curve(t_shot)
        zoom = 1.02 + 0.10 * drift
        src_rgb = photo_img.convert("RGB")
        target_ratio = w / float(h)
        src_ratio = src_rgb.width / float(max(1, src_rgb.height))
        if src_ratio > target_ratio:
            crop_h = src_rgb.height / zoom
            crop_w = crop_h * target_ratio
        else:
            crop_w = src_rgb.width / zoom
            crop_h = crop_w / target_ratio
        cx = max(crop_w * 0.5, min(src_rgb.width - crop_w * 0.5, src_rgb.width * (0.45 + 0.10 * drift)))
        cy = max(crop_h * 0.5, min(src_rgb.height - crop_h * 0.5, src_rgb.height * (0.48 + 0.04 * smoothstep(t_shot))))
        cropped = src_rgb.crop((cx - crop_w * 0.5, cy - crop_h * 0.5, cx + crop_w * 0.5, cy + crop_h * 0.5))
        scaled = cropped.resize((w, h), Image.Resampling.BICUBIC)
        if blur_radius > 0.2:
            scaled = scaled.filter(ImageFilter.GaussianBlur(radius=max(1.0, blur_radius * (w / 1080.0))))
        dark = ImageEnhance.Brightness(scaled).enhance(max(0.14, min(0.75, float(brightness))))
        canvas = dark.convert("RGBA")
        # Subtle top/bottom cinematic scrim
        scrim = np.zeros((h, w, 4), dtype=np.uint8)
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        edge = np.maximum(np.clip((0.35 - yy) / 0.35, 0.0, 1.0), np.clip((yy - 0.65) / 0.35, 0.0, 1.0)) ** 1.4
        scrim[..., 0] = 6
        scrim[..., 1] = 10
        scrim[..., 2] = 18
        scrim[..., 3] = np.round(edge * 165.0).astype(np.uint8)
        canvas.alpha_composite(Image.fromarray(scrim))
        return canvas
    return _cached_blueprint_bg(w, h).copy()


def draw_chapter_breadcrumb(
    canvas: Image.Image,
    chapters: list[str],
    *,
    active_index: int,
    t_shot: float = 1.0,
) -> int:
    """Render persistent 4-step breadcrumb pill bar cleanly inside safe-zone top [15.4%..18%]."""
    if not chapters or active_index < 0:
        return round(canvas.height * 0.165)
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    n = min(4, len(chapters))
    bar_x0 = safe_l + round(w * 0.008)
    bar_x1 = safe_r - round(w * 0.008)
    gap = max(6, round(w * 0.008))
    pill_w = (bar_x1 - bar_x0 - gap * (n - 1)) // n
    pill_h = max(34, round(h * 0.025))
    y0 = safe_t + round(h * 0.006)
    y1 = y0 + pill_h

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    alpha_u = 0.78 + 0.22 * smoothstep(t_shot / 0.08)
    fnt = get_font(max(11, round(w * 0.0155)), "extrabold")

    for idx in range(n):
        title = str(chapters[idx]).strip().upper()
        x0 = bar_x0 + idx * (pill_w + gap)
        x1 = x0 + pill_w
        is_done = idx < active_index
        is_active = idx == active_index

        if is_done:
            bg = (248, 250, 252, round(244 * alpha_u))
            bd = (255, 255, 255, round(255 * alpha_u))
            fg = (17, 24, 39, round(255 * alpha_u))
            circ_bg = (22, 163, 74, round(255 * alpha_u))
            circ_fg = (255, 255, 255, round(255 * alpha_u))
        elif is_active:
            pop_s = soft_pop(min(1.0, t_shot / 0.25), overshoot=1.06) if t_shot < 0.25 else 1.0
            dy_off = round((1.0 - pop_s) * 14)
            y0_a, y1_a = y0 + dy_off, y1 + dy_off
            bg = (245, 158, 11, round(252 * alpha_u))
            bd = (254, 240, 138, round(240 * alpha_u))
            fg = (17, 24, 39, round(255 * alpha_u))
            circ_bg = (17, 24, 39, round(245 * alpha_u))
            circ_fg = (255, 255, 255, round(255 * alpha_u))
        else:
            bg = (12, 19, 32, round(192 * alpha_u))
            bd = (255, 255, 255, round(92 * alpha_u))
            fg = (226, 232, 240, round(215 * alpha_u))
            circ_bg = (255, 255, 255, round(46 * alpha_u))
            circ_fg = (248, 250, 252, round(220 * alpha_u))

        py0, py1 = (y0_a, y1_a) if is_active else (y0, y1)
        draw.rounded_rectangle((x0, py0, x1, py1), radius=max(6, pill_h // 4), fill=bg, outline=bd, width=2)

        # Left badge circle (checkmark or step digit)
        cr = max(8, round(pill_h * 0.28))
        cx = x0 + cr + max(8, round(pill_w * 0.055))
        cy = (py0 + py1) * 0.5
        draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=circ_bg)
        if is_done:
            draw.line(
                [(cx - cr * 0.45, cy + cr * 0.05), (cx - cr * 0.08, cy + cr * 0.40), (cx + cr * 0.48, cy - cr * 0.36)],
                fill=circ_fg,
                width=max(2, round(cr * 0.28)),
                joint="curve",
            )
        else:
            num_txt = str(idx + 1)
            fnt_num = get_font(max(10, round(cr * 1.25)), "extrabold")
            nb = draw.textbbox((0, 0), num_txt, font=fnt_num)
            draw.text((cx - (nb[2] - nb[0]) * 0.5 - nb[0], cy - (nb[3] - nb[1]) * 0.5 - nb[1]), num_txt, font=fnt_num, fill=circ_fg)

        # Fit label text cleanly inside remaining pill width
        text_left = cx + cr + max(5, round(pill_w * 0.035))
        avail_w = max(20, x1 - text_left - 6)
        lbl_fnt = fnt
        lbl_bb = draw.textbbox((0, 0), title, font=lbl_fnt)
        if lbl_bb[2] - lbl_bb[0] > avail_w:
            for sz in range(max(9, lbl_fnt.size - 1), 8, -1):
                tf = get_font(sz, "extrabold")
                tbb = draw.textbbox((0, 0), title, font=tf)
                if tbb[2] - tbb[0] <= avail_w:
                    lbl_fnt, lbl_bb = tf, tbb
                    break
        draw.text(
            (text_left - lbl_bb[0], cy - (lbl_bb[3] - lbl_bb[1]) * 0.5 - lbl_bb[1]),
            title, font=lbl_fnt, fill=fg,
        )

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)
    return y1


def compute_cut_safe_text_alpha(
    t_shot: float,
    shot_dur_s: float,
    *,
    is_first_shot: bool = False,
    is_last_shot: bool = False,
    trans_in_s: float = 0.0,
    guard_s: float = 0.15,
    fade_s: float = 0.16,
) -> float:
    """Enforce zero text ghosting across cuts: fade-out finishes 0.15s before cut, fade-in starts 0.15s after cut."""
    dur = max(0.6, float(shot_dur_s))
    u = clamp01(t_shot)
    t_el = u * dur
    t_rem = (1.0 - u) * dur
    # Reserve at least 88% of the shot for fully readable title content.
    out_guard = min(max(0.0, float(guard_s)), dur * 0.03)
    in_guard = min(max(float(guard_s), float(trans_in_s)), dur * 0.03)
    eff_fade_in = max(1e-6, min(max(0.0, float(fade_s)), dur * 0.06 - in_guard))
    eff_fade_out = max(1e-6, min(max(0.0, float(fade_s)), dur * 0.06 - out_guard))

    if is_first_shot:
        in_a = 1.0
    elif t_el <= in_guard:
        in_a = 0.0
    else:
        in_a = smoothstep((t_el - in_guard) / eff_fade_in)

    if is_last_shot:
        out_a = 1.0
    elif t_rem <= out_guard:
        out_a = 0.0
    else:
        out_a = smoothstep((t_rem - out_guard) / eff_fade_out)
    return float(max(0.0, min(1.0, in_a * out_a)))


def draw_section_header(
    canvas: Image.Image,
    header: dict[str, Any],
    *,
    top_y: int,
    t_shot: float,
    dark_canvas: bool = True,
) -> int:
    """Render context pill/kicker + bold editorial headline (#FFD400/#FF4D4F accent) inside safe-zone."""
    if not header:
        return top_y
    cut_a = 1.0
    if bool(header.get("enforce_cut_guard", False)):
        cut_a = compute_cut_safe_text_alpha(
            t_shot,
            float(header.get("shot_dur_s") or 5.0),
            is_first_shot=bool(header.get("is_first_shot", False)),
            is_last_shot=bool(header.get("is_last_shot", False)),
            trans_in_s=float(header.get("trans_in_s") or 0.0),
        )
        if cut_a <= 0.005:
            return top_y
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    safe_cx = (safe_l + safe_r) * 0.5
    max_w = min(round(w * 0.82), (safe_r - safe_l) - round(w * 0.03))
    cur_y = top_y + round(h * 0.006)
    instant = bool(header.get("instant_cover", False))
    rev = (1.0 if instant else (0.72 + 0.28 * smoothstep(t_shot / 0.10))) * cut_a
    pop = 1.0 if instant else soft_pop(t_shot / 0.16, overshoot=1.05)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    pill = str(header.get("pill") or "").strip().upper()
    if pill:
        pill_col = resolve_color(header.get("pill_color"), PALETTE["amber"])
        pill_txt_col = resolve_color(
            header.get("pill_text_color"),
            (255, 255, 255) if sum(pill_col) < 420 else PALETTE["ink_dark"],
        )
        fnt_pill = get_font(max(13, round(w * 0.022)), "extrabold")
        pb = draw.textbbox((0, 0), pill, font=fnt_pill)
        pw = min(max_w, (pb[2] - pb[0]) + round(w * 0.056))
        ph = (pb[3] - pb[1]) + round(h * 0.011)
        px0 = max(safe_l + 4, min(safe_r - pw - 4, round(safe_cx - pw * 0.5)))
        py0 = cur_y + round((1.0 - pop) * 10)
        draw.rounded_rectangle(
            (px0, py0, px0 + pw, py0 + ph),
            radius=ph // 2,
            fill=(pill_col[0], pill_col[1], pill_col[2], round(248 * rev)),
        )
        draw.text(
            (px0 + (pw - (pb[2] - pb[0])) * 0.5 - pb[0], py0 + (ph - (pb[3] - pb[1])) * 0.5 - pb[1]),
            pill, font=fnt_pill, fill=(pill_txt_col[0], pill_txt_col[1], pill_txt_col[2], round(255 * rev)),
        )
        cur_y += ph + round(h * 0.008)

    kicker = str(header.get("kicker") or "").strip()
    if kicker:
        k_col = resolve_color(header.get("kicker_color"), PALETTE["white"] if dark_canvas else PALETTE["ink_dark"])
        ks = render_text_sprite(
            kicker, max_w, start_size=round(w * 0.024), min_size=14, max_lines=1,
            weight="bold", color=k_col, alpha=rev, shadow=dark_canvas,
        )
        kx = max(safe_l + 4, min(safe_r - ks.width - 4, round(safe_cx - ks.width * 0.5)))
        layer.alpha_composite(ks, (kx, cur_y))
        cur_y += ks.height + round(h * 0.006)

    headline = str(header.get("headline") or "").strip()
    raw_title_lines = [
        str(ln or "").strip()
        for ln in (header.get("title_lines") or [])
        if str(ln or "").strip()
    ][:2]
    if len(raw_title_lines) >= 2:
        h_col = resolve_color(header.get("headline_color"), PALETTE["white"] if dark_canvas else PALETTE["ink_dark"])
        acc_rgb = resolve_color(header.get("accent_color"), (250, 204, 21))
        h_size = int(header.get("headline_size") or round(w * float(header.get("headline_scale", 0.044))))
        is_hook = bool(header.get("is_hook", False))
        if is_hook:
            shot_dur_s = max(1.0, float(header.get("shot_dur_s") or 5.0))
            t_sec = clamp01(t_shot) * shot_dur_s
            u_hook = ease_out_cubic(min(1.0, t_sec / 0.25))
            h_alpha = max(0.84, min(1.0, 0.84 + 0.16 * u_hook)) * cut_a
            h_scale = 0.94 + 0.06 * u_hook
        else:
            h_alpha = rev
            h_scale = 1.0
        sp1 = render_text_sprite(
            raw_title_lines[0], max_w, start_size=max(22, round(h_size * 0.90)), min_size=18,
            max_lines=1, weight="extrabold", color=h_col, alpha=h_alpha,
            italic=bool(header.get("italic", False)), shadow=dark_canvas, highlight_keyword=False,
        )
        sp2 = render_text_sprite(
            raw_title_lines[1], max_w, start_size=h_size, min_size=18,
            max_lines=1, weight="extrabold", color=acc_rgb, alpha=h_alpha,
            italic=bool(header.get("italic", False)), shadow=dark_canvas, highlight_keyword=False,
        )
        comb_w = max(sp1.width, sp2.width)
        gap_lines = max(4, round(h * 0.004))
        hs = Image.new("RGBA", (comb_w, sp1.height + gap_lines + sp2.height), (0, 0, 0, 0))
        hs.alpha_composite(sp1, ((comb_w - sp1.width) // 2, 0))
        hs.alpha_composite(sp2, ((comb_w - sp2.width) // 2, sp1.height + gap_lines))
        if abs(h_scale - 1.0) >= 0.004:
            hs = hs.resize(
                (max(1, round(hs.width * h_scale)), max(1, round(hs.height * h_scale))),
                Image.Resampling.BICUBIC,
            )
        hx = max(safe_l + 4, min(safe_r - hs.width - 4, round(safe_cx - hs.width * 0.5)))
        hy = cur_y + round((1.0 - pop) * 12)
        if dark_canvas:
            scrim_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            pad_x_s = round(w * 0.045)
            pad_y_s = round(h * 0.018)
            ImageDraw.Draw(scrim_l, "RGBA").ellipse(
                (
                    max(safe_l - 8, hx - pad_x_s),
                    max(safe_t - 6, hy - pad_y_s),
                    min(safe_r + 8, hx + hs.width + pad_x_s),
                    min(safe_b, hy + hs.height + pad_y_s),
                ),
                fill=(6, 11, 20, round(132 * h_alpha)),
            )
            layer.alpha_composite(scrim_l.filter(ImageFilter.GaussianBlur(max(16, round(w * 0.024)))))
        layer.alpha_composite(hs, (hx, hy))
        cur_y += hs.height + round(h * 0.006)
    elif headline:
        h_col = resolve_color(header.get("headline_color"), PALETTE["white"] if dark_canvas else PALETTE["ink_dark"])
        h_size = int(header.get("headline_size") or round(w * float(header.get("headline_scale", 0.044))))
        acc_rgb = resolve_color(header.get("accent_color"), (250, 204, 21)) if header.get("accent_color") else None
        is_hook = bool(header.get("is_hook", False))
        if is_hook:
            shot_dur_s = max(1.0, float(header.get("shot_dur_s") or 5.0))
            t_sec = clamp01(t_shot) * shot_dur_s
            u_hook = ease_out_cubic(min(1.0, t_sec / 0.25))
            h_alpha = max(0.84, min(1.0, 0.84 + 0.16 * u_hook)) * cut_a
            h_scale = 0.94 + 0.06 * u_hook
        else:
            h_alpha = rev
            h_scale = 1.0
        hs = render_text_sprite(
            headline, max_w, start_size=h_size, min_size=20,
            max_lines=min(2, int(header.get("max_lines", 2))),
            weight="extrabold", color=h_col, alpha=h_alpha,
            italic=bool(header.get("italic", False)),
            shadow=dark_canvas,
            accent_color=acc_rgb,
            highlight_keyword=header.get("highlight_keyword", False),
        )
        if abs(h_scale - 1.0) >= 0.004:
            hs = hs.resize(
                (max(1, round(hs.width * h_scale)), max(1, round(hs.height * h_scale))),
                Image.Resampling.BICUBIC,
            )
        hx = max(safe_l + 4, min(safe_r - hs.width - 4, round(safe_cx - hs.width * 0.5)))
        hy = cur_y + round((1.0 - pop) * 12)
        if dark_canvas:
            # Soft Gaussian radial scrim (no opaque solid box) for readability over bright clouds/deserts
            scrim_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            pad_x_s = round(w * 0.045)
            pad_y_s = round(h * 0.018)
            ImageDraw.Draw(scrim_l, "RGBA").ellipse(
                (
                    max(safe_l - 8, hx - pad_x_s),
                    max(safe_t - 6, hy - pad_y_s),
                    min(safe_r + 8, hx + hs.width + pad_x_s),
                    min(safe_b, hy + hs.height + pad_y_s),
                ),
                fill=(6, 11, 20, round(132 * h_alpha)),
            )
            layer.alpha_composite(scrim_l.filter(ImageFilter.GaussianBlur(max(16, round(w * 0.024)))))
        layer.alpha_composite(hs, (hx, hy))
        cur_y += hs.height + round(h * 0.006)

    subtitle = str(header.get("subtitle") or "").strip()
    if subtitle:
        s_col = resolve_color(header.get("subtitle_color"), PALETTE["white"] if dark_canvas else PALETTE["ink_dark"])
        ss = render_text_sprite(
            subtitle, max_w, start_size=round(w * 0.028), min_size=16,
            max_lines=2, weight="bold", color=s_col, alpha=rev * 0.95, shadow=dark_canvas,
        )
        sx = max(safe_l + 4, min(safe_r - ss.width - 4, round(safe_cx - ss.width * 0.5)))
        layer.alpha_composite(ss, (sx, cur_y))
        cur_y += ss.height + round(h * 0.006)

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)
    return cur_y


def draw_micro_citation(canvas: Image.Image, text: str, *, dark_canvas: bool = True, t_shot: float = 1.0) -> None:
    """Render discreet bottom-left credit line inside TikTok & V23 safe-zone floor (y <= 79.5%)."""
    txt = " ".join(str(text or "").split())
    if not txt:
        return
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    rev = 0.55 + 0.45 * smoothstep(t_shot / 0.12)
    col = (226, 232, 240) if dark_canvas else (71, 85, 105)
    sprite = render_text_sprite(
        txt, (safe_r - safe_l) - round(w * 0.02),
        start_size=max(12, round(w * 0.0175)), min_size=11, max_lines=1,
        weight="regular", color=col, alpha=rev * 0.86, align="left", shadow=dark_canvas,
    )
    x = safe_l + round(w * 0.010)
    y = safe_b - sprite.height - round(h * 0.006)
    canvas.alpha_composite(sprite, (x, max(safe_t, y)))


def draw_disclaimer_badge(
    canvas: Image.Image,
    text: str,
    *,
    t_shot: float = 1.0,
    pos: str = "bottom_right",
) -> None:
    """Render compact hypothesis/schematic disclaimer pill strictly inside safe-zone."""
    txt = " ".join(str(text or "").split()).upper()
    if not txt:
        return
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    rev = 0.65 + 0.35 * smoothstep(t_shot / 0.10)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    fnt = get_font(max(11, round(w * 0.0165)), "extrabold")
    bb = draw.textbbox((0, 0), txt, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = max(10, round(w * 0.014)), max(5, round(h * 0.0045))
    bw = min(safe_r - safe_l - 12, tw + pad_x * 2)
    bh = th + pad_y * 2
    x0 = safe_r - bw - round(w * 0.008)
    if str(pos).lower() == "top_right":
        y0 = safe_t + round(h * 0.036)
    else:
        y0 = safe_b - bh - round(h * 0.026)
    draw.rounded_rectangle(
        (x0, y0, x0 + bw, y0 + bh),
        radius=max(6, bh // 2),
        fill=(12, 19, 34, round(228 * rev)),
        outline=(245, 166, 35, round(215 * rev)),
        width=2,
    )
    draw.text((x0 + (bw - tw) * 0.5 - bb[0], y0 + (bh - th) * 0.5 - bb[1]), txt, font=fnt, fill=(254, 240, 138, round(250 * rev)))
    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)


def _draw_vector_icon(draw: ImageDraw.ImageDraw, kind: str, cx: float, cy: float, r: float, color: tuple[int, int, int, int]) -> None:
    """Draw crisp geometric flat vector icons matching @editornhieuchuyen & scientific explainers."""
    k = str(kind or "airplane").lower()
    if k == "airplane":
        # Stylized top-down plane matching screenshot pastel fleet
        wing = [
            (cx, cy - r * 0.25),
            (cx + r * 0.92, cy + r * 0.08),
            (cx + r * 0.92, cy + r * 0.24),
            (cx + r * 0.14, cy + r * 0.16),
            (cx + r * 0.12, cy + r * 0.62),
            (cx + r * 0.42, cy + r * 0.82),
            (cx + r * 0.42, cy + r * 0.94),
            (cx, cy + r * 0.82),
            (cx - r * 0.42, cy + r * 0.94),
            (cx - r * 0.42, cy + r * 0.82),
            (cx - r * 0.12, cy + r * 0.62),
            (cx - r * 0.14, cy + r * 0.16),
            (cx - r * 0.92, cy + r * 0.24),
            (cx - r * 0.92, cy + r * 0.08),
        ]
        body = (cx - r * 0.13, cy - r * 0.92, cx + r * 0.13, cy + r * 0.84)
        draw.ellipse(body, fill=color)
        draw.polygon(wing, fill=color)
    elif k == "hourglass":
        top_bar = (cx - r * 0.56, cy - r * 0.72, cx + r * 0.56, cy - r * 0.54)
        bot_bar = (cx - r * 0.56, cy + r * 0.54, cx + r * 0.56, cy + r * 0.72)
        draw.rectangle(top_bar, fill=color)
        draw.rectangle(bot_bar, fill=color)
        draw.polygon([(cx - r * 0.44, cy - r * 0.54), (cx + r * 0.44, cy - r * 0.54), (cx, cy)], fill=(245, 158, 11, color[3]))
        draw.polygon([(cx, cy), (cx - r * 0.44, cy + r * 0.54), (cx + r * 0.44, cy + r * 0.54)], fill=color)
    elif k == "check":
        lw = max(3, round(r * 0.28))
        draw.line([(cx - r * 0.52, cy + r * 0.02), (cx - r * 0.12, cy + r * 0.44), (cx + r * 0.56, cy - r * 0.40)], fill=color, width=lw, joint="curve")
    elif k in {"cargo", "box"}:
        draw.rounded_rectangle((cx - r * 0.64, cy - r * 0.56, cx + r * 0.64, cy + r * 0.56), radius=max(3, round(r * 0.14)), outline=color, width=max(3, round(r * 0.18)))
        draw.line([(cx - r * 0.62, cy - r * 0.12), (cx + r * 0.62, cy - r * 0.12)], fill=color, width=max(2, round(r * 0.14)))
        draw.line([(cx, cy - r * 0.54), (cx, cy - r * 0.12)], fill=color, width=max(2, round(r * 0.14)))
    elif k == "person":
        draw.ellipse((cx - r * 0.34, cy - r * 0.85, cx + r * 0.34, cy - r * 0.17), fill=color)
        draw.pieslice((cx - r * 0.72, cy - r * 0.05, cx + r * 0.72, cy + r * 1.15), start=180, end=360, fill=color)
    elif k in {"flame", "coal"}:
        draw.polygon([(cx, cy - r * 0.82), (cx + r * 0.62, cy + r * 0.15), (cx + r * 0.42, cy + r * 0.72), (cx - r * 0.42, cy + r * 0.72), (cx - r * 0.62, cy + r * 0.15)], fill=color)
        draw.ellipse((cx - r * 0.28, cy - r * 0.05, cx + r * 0.28, cy + r * 0.56), fill=(250, 204, 21, color[3]))
    elif k == "wrench":
        lw = max(4, round(r * 0.32))
        draw.line([(cx - r * 0.50, cy + r * 0.50), (cx + r * 0.36, cy - r * 0.36)], fill=color, width=lw)
        draw.ellipse((cx + r * 0.10, cy - r * 0.74, cx + r * 0.74, cy - r * 0.10), fill=color)
        draw.ellipse((cx + r * 0.30, cy - r * 0.58, cx + r * 0.66, cy - r * 0.22), fill=(15, 23, 38, color[3]))
    elif k in {"heart", "health"}:
        draw.ellipse((cx - r * 0.66, cy - r * 0.58, cx - r * 0.02, cy + r * 0.06), fill=color)
        draw.ellipse((cx + r * 0.02, cy - r * 0.58, cx + r * 0.66, cy + r * 0.06), fill=color)
        draw.polygon([(cx - r * 0.64, cy - r * 0.16), (cx + r * 0.64, cy - r * 0.16), (cx, cy + r * 0.70)], fill=color)
    elif k == "ice":
        draw.polygon([(cx - r * 0.58, cy + r * 0.52), (cx - r * 0.24, cy - r * 0.56), (cx + r * 0.18, cy - r * 0.24), (cx + r * 0.48, cy - r * 0.68), (cx + r * 0.66, cy + r * 0.52)], fill=(186, 230, 253, color[3]), outline=color)
    elif k == "shield":
        draw.polygon([(cx, cy - r * 0.76), (cx + r * 0.62, cy - r * 0.48), (cx + r * 0.52, cy + r * 0.28), (cx, cy + r * 0.76), (cx - r * 0.52, cy + r * 0.28), (cx - r * 0.62, cy - r * 0.48)], fill=color)
    elif k == "calendar":
        draw.rounded_rectangle((cx - r * 0.64, cy - r * 0.52, cx + r * 0.64, cy + r * 0.64), radius=max(3, round(r * 0.16)), outline=color, width=max(3, round(r * 0.18)))
        draw.rectangle((cx - r * 0.62, cy - r * 0.50, cx + r * 0.62, cy - r * 0.16), fill=color)
        draw.ellipse((cx - r * 0.20, cy + r * 0.06, cx + r * 0.20, cy + r * 0.46), fill=(245, 158, 11, color[3]))
    elif k in {"satellite", "bolt", "radio"}:
        draw.polygon([(cx + r * 0.12, cy - r * 0.78), (cx - r * 0.44, cy + r * 0.08), (cx - r * 0.02, cy + r * 0.08), (cx - r * 0.14, cy + r * 0.78), (cx + r * 0.44, cy - r * 0.08), (cx + r * 0.02, cy - r * 0.08)], fill=color)
    elif k in {"droplet", "water"}:
        draw.polygon([(cx, cy - r * 0.78), (cx + r * 0.52, cy + r * 0.12), (cx - r * 0.52, cy + r * 0.12)], fill=color)
        draw.ellipse((cx - r * 0.52, cy - r * 0.18, cx + r * 0.52, cy + r * 0.72), fill=color)
    elif k in {"plant", "crop"}:
        lw = max(3, round(r * 0.20))
        draw.line([(cx, cy + r * 0.72), (cx, cy - r * 0.35)], fill=color, width=lw)
        draw.ellipse((cx - r * 0.66, cy - r * 0.44, cx, cy + r * 0.06), fill=color)
        draw.ellipse((cx, cy - r * 0.64, cx + r * 0.66, cy - r * 0.14), fill=color)
    else:
        # Generic geometric badge/train front
        draw.rounded_rectangle((cx - r * 0.55, cy - r * 0.72, cx + r * 0.55, cy + r * 0.58), radius=max(4, round(r * 0.22)), fill=color)
        draw.rectangle((cx - r * 0.36, cy - r * 0.48, cx + r * 0.36, cy - r * 0.05), fill=(15, 23, 38, color[3]))
        draw.ellipse((cx - r * 0.36, cy + r * 0.18, cx - r * 0.16, cy + r * 0.38), fill=(250, 204, 21, color[3]))
        draw.ellipse((cx + r * 0.16, cy + r * 0.18, cx + r * 0.36, cy + r * 0.38), fill=(250, 204, 21, color[3]))


CRAWL_PHOTO_CARD_STYLES: tuple[str, ...] = (
    "editorial_glass_card",
    "baotn",
    "baonb",
    "pc_bao",
    "hl_framephoto",
    "hl_stackphoto",
    "lc_photo",
    "ls_hoso",
    "ls_anh",
)


def canonical_photo_card_style(raw: str | None) -> str:
    """Normalize any VEBAY crawl photo style / preset id into a canonical card style key."""
    low = str(raw or "").strip().lower()
    if low.startswith("baotn"):
        return "baotn"
    if low.startswith("baonb"):
        return "baonb"
    if low in {"pc_bao", "hl_framephoto", "hl_stackphoto", "lc_photo", "ls_hoso", "ls_anh", "editorial_glass_card"}:
        return low
    return "editorial_glass_card"


def detect_white_background_diagram(img_or_path: Image.Image | str | Path) -> dict[str, Any]:
    """Detect harsh white-paper diagrams unsuitable for direct pasting onto satellite terrain."""
    close_after = False
    if isinstance(img_or_path, Image.Image):
        im = img_or_path
    else:
        im = Image.open(img_or_path)
        close_after = True
    try:
        rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
    finally:
        if close_after:
            im.close()
    h_im, w_im = rgb.shape[:2]
    if h_im < 4 or w_im < 4:
        return {"is_white_diagram": False, "white_all_ratio": 0.0, "white_border_ratio": 0.0}
    c_min = rgb.min(axis=2)
    c_max = rgb.max(axis=2)
    white_mask = (c_min >= 238) & ((c_max - c_min) <= 18)
    white_all = float(np.mean(white_mask))
    m_y = max(2, round(h_im * 0.12))
    m_x = max(2, round(w_im * 0.12))
    border = np.zeros((h_im, w_im), dtype=bool)
    border[:m_y, :] = True
    border[-m_y:, :] = True
    border[:, :m_x] = True
    border[:, -m_x:] = True
    white_border = float(np.mean(white_mask[border]))
    is_diag = bool(white_all >= 0.35 and white_border >= 0.45)
    return {
        "is_white_diagram": is_diag,
        "white_all_ratio": round(white_all, 4),
        "white_border_ratio": round(white_border, 4),
    }


def fit_raster_no_upscale(
    photo: Image.Image,
    target_w: int,
    target_h: int,
    *,
    zoom_req: float = 1.0,
    drift: float = 0.0,
    v_drift: float = 0.0,
    matte_rgb: tuple[int, int, int] = (11, 18, 32),
) -> tuple[Image.Image, float]:
    """Fit raster photo into target slot strictly without upscaling (> 1.0x), keeping small sources native."""
    cw = max(16, int(target_w))
    ch = max(16, int(target_h))
    src = photo if photo.mode == "RGB" else photo.convert("RGB")
    sw, sh = max(1, src.width), max(1, src.height)

    if sw >= cw and sh >= ch:
        target_ratio = cw / float(ch)
        src_ratio = sw / float(sh)
        max_safe_zoom = min(sw / float(cw), sh / float(ch))
        eff_zoom = max(1.0, min(float(zoom_req), max_safe_zoom))
        if src_ratio > target_ratio:
            crop_h = max(float(ch), sh / eff_zoom)
            crop_w = max(float(cw), crop_h * target_ratio)
        else:
            crop_w = max(float(cw), sw / eff_zoom)
            crop_h = max(float(ch), crop_w / target_ratio)
        crop_w = min(float(sw), crop_w)
        crop_h = min(float(sh), crop_h)
        cx = max(crop_w * 0.5, min(sw - crop_w * 0.5, sw * (0.46 + 0.08 * clamp01(drift))))
        cy = max(crop_h * 0.5, min(sh - crop_h * 0.5, sh * (0.48 + 0.03 * clamp01(v_drift))))
        cropped = src.crop((cx - crop_w * 0.5, cy - crop_h * 0.5, cx + crop_w * 0.5, cy + crop_h * 0.5))
        eff_scale = min(1.0, max(cw / max(1.0, cropped.width), ch / max(1.0, cropped.height)))
        out = cropped.resize((cw, ch), Image.Resampling.LANCZOS).convert("RGBA")
        return out, round(float(eff_scale), 4)

    # Small source guard: never upscale above 1.0x; downsample only oversized axes if asymmetric
    down_scale = min(1.0, cw / float(sw), ch / float(sh))
    if down_scale < 0.999:
        rw = max(1, min(cw, round(sw * down_scale)))
        rh = max(1, min(ch, round(sh * down_scale)))
        native_im = src.resize((rw, rh), Image.Resampling.LANCZOS).convert("RGBA")
        eff_scale = down_scale
    else:
        native_im = src.convert("RGBA")
        eff_scale = 1.0

    matte = Image.new("RGBA", (cw, ch), (matte_rgb[0], matte_rgb[1], matte_rgb[2], 255))
    mdrw = ImageDraw.Draw(matte, "RGBA")
    px = max(0, (cw - native_im.width) // 2)
    py = max(0, (ch - native_im.height) // 2)
    matte.alpha_composite(native_im, (px, py))
    mdrw.rectangle((px, py, min(cw - 1, px + native_im.width - 1), min(ch - 1, py + native_im.height - 1)), outline=(255, 255, 255, 48), width=1)
    return matte, round(float(eff_scale), 4)


def _round_card_mask(w: int, h: int, radius: int) -> Image.Image:
    hi = Image.new("L", (max(2, w * 2), max(2, h * 2)), 0)
    ImageDraw.Draw(hi).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=max(1, radius * 2), fill=255)
    return hi.resize((max(1, w), max(1, h)), Image.Resampling.LANCZOS)


def _draw_shadowed_photo_card(
    layer: Image.Image,
    photo: Image.Image,
    box: tuple[int, int, int, int],
    *,
    radius: int = 14,
    border_px: int = 3,
    ken_burns_t: float = 0.0,
    alpha: float = 1.0,
    matte_rgb: tuple[int, int, int] = (11, 18, 32),
) -> None:
    x0, y0, x1, y1 = box
    cw, ch = max(40, x1 - x0), max(40, y1 - y0)
    a_byte = round(255 * clamp01(alpha))
    if a_byte <= 4:
        return
    # Soft drop shadow blurred locally instead of over full frame canvas
    pad_sh = 32
    sh_w, sh_h = cw + pad_sh * 2, ch + pad_sh * 2
    sh_local = Image.new("RGBA", (sh_w, sh_h), (0, 0, 0, 0))
    ImageDraw.Draw(sh_local, "RGBA").rounded_rectangle(
        (pad_sh + 4, pad_sh + 10, pad_sh + 4 + cw, pad_sh + 14 + ch),
        radius=radius + 2,
        fill=(0, 0, 0, round(155 * alpha)),
    )
    sh_local = sh_local.filter(ImageFilter.GaussianBlur(10))
    lx0, ly0 = x0 - pad_sh, y0 - pad_sh
    dx, dy = max(0, lx0), max(0, ly0)
    sx0, sy0 = dx - lx0, dy - ly0
    sx1, sy1 = min(sh_w, layer.width - lx0), min(sh_h, layer.height - ly0)
    if sx1 > sx0 and sy1 > sy0:
        layer.alpha_composite(sh_local, (dx, dy), (sx0, sy0, sx1, sy1))

    # Ken Burns smooth internal crop without ever upscaling raster > 1.0x
    drift = _drift_curve(ken_burns_t)
    zoom = 1.00 + 0.06 * drift
    fitted, _ = fit_raster_no_upscale(
        photo, cw, ch, zoom_req=zoom, drift=drift, v_drift=smoothstep(ken_burns_t), matte_rgb=matte_rgb
    )
    mask = _round_card_mask(cw, ch, radius)
    if alpha < 0.99:
        mask = mask.point(lambda p: round(p * alpha))
    fitted.putalpha(mask)
    layer.alpha_composite(fitted, (x0, y0))

    if border_px > 0:
        ImageDraw.Draw(layer, "RGBA").rounded_rectangle(
            (x0, y0, x1, y1), radius=radius, outline=(248, 250, 252, round(242 * alpha)), width=border_px
        )


def _format_stat_number(
    value: float,
    *,
    decimals: int = 0,
    decimal_sep: str = ",",
    thousands_sep: str = ".",
) -> str:
    if decimals > 0:
        raw = f"{value:,.{decimals}f}"
        whole, frac = raw.split(".", 1)
        return f"{whole.replace(',', thousands_sep)}{decimal_sep}{frac}"
    return f"{round(value):,}".replace(",", thousands_sep)


def compute_widget_bounds(
    size: tuple[int, int],
    widget: dict[str, Any] | None,
    content_top: int,
) -> tuple[int, int, int, int] | None:
    """Estimate widget safe-zone rectangle (x0, y0, x1, y1) for pin occlusion & backdrop scrims."""
    if not isinstance(widget, dict) or not widget:
        return None
    kind = str(widget.get("type") or "").strip().lower()
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    safe_w = safe_r - safe_l
    safe_cx = (safe_l + safe_r) * 0.5
    if kind == "editorial_big_stat":
        cw = min(safe_w - 16, round(w * float(widget.get("width", 0.44))))
        ch = min(round(h * 0.14), max(84, round(h * 0.125)))
        cx0 = max(safe_l + 6, min(safe_r - cw - 6, round(w * float(widget.get("x", 0.08)))))
        cy0 = max(content_top + round(h * 0.012), min(safe_b - ch - round(h * 0.014), round(h * float(widget.get("y", 0.49)))))
        return (cx0, cy0, cx0 + cw, cy0 + ch)
    if kind == "science_mechanism_card":
        cw = min(safe_w - 16, max(240, round(w * float(widget.get("width", 0.72)))))
        ch = min(round(h * 0.26), max(145, round(h * float(widget.get("height", 0.235)))))
        cx0 = max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
        cy0 = max(content_top + round(h * 0.014), min(safe_b - ch - round(h * 0.018), round(h * float(widget.get("y", 0.43)))))
        return (cx0, cy0, cx0 + cw, cy0 + ch)
    if kind == "comparison_bar_card":
        rows = list(widget.get("rows") or [])[:4]
        if not rows:
            return None
        cw = min(safe_w - 16, round(w * float(widget.get("width", 0.72))))
        row_stride = round(h * (0.048 if len(rows) >= 4 else 0.058))
        ch = round(h * 0.016) * 2 + len(rows) * row_stride
        raw_x = widget.get("x")
        cx0 = (
            max(safe_l + 6, min(safe_r - cw - 6, round(w * float(raw_x))))
            if raw_x is not None
            else max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
        )
        cy0 = max(content_top + round(h * 0.016), min(safe_b - ch - round(h * 0.018), round(h * float(widget.get("y", 0.50)))))
        return (cx0, cy0, cx0 + cw, cy0 + ch)
    if kind == "side_photo_card":
        card_w = min(safe_w - 18, max(round(w * 0.34), round(w * max(0.34, float(widget.get("width", 0.39))))))
        img_h = min(round(h * 0.185), max(100, round(card_w * float(widget.get("aspect", 0.62)))))
        tot_h = img_h + round(h * 0.095)
        x0 = max(safe_l + 6, min(safe_r - card_w - 6, round(w * float(widget.get("x", 0.43)))))
        y0 = max(content_top + round(h * 0.012), min(safe_b - tot_h - round(h * 0.016), round(h * float(widget.get("y", 0.40)))))
        return (x0, y0, x0 + card_w, y0 + tot_h)
    if kind == "split_flap_counters":
        groups = list(widget.get("groups") or [])[:2]
        if not groups:
            return None
        cy0 = max(content_top + round(h * 0.016), round(h * float(widget.get("y", 0.33))))
        tscale = float(widget.get("tile_scale", 0.080))
        tile_w = max(48, round(w * tscale))
        tile_h = round(tile_w * 1.24)
        cw = min(safe_w - 18, round(w * 0.72))
        ch = len(groups) * (tile_h + round(h * 0.065)) + (round(h * 0.048) if widget.get("note") else round(h * 0.018))
        cx0 = max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
        cy0 = min(cy0, max(safe_t + 8, safe_b - ch - 12))
        return (cx0, max(safe_t, cy0 - 10), cx0 + cw, min(safe_b - 6, cy0 + ch))
    if kind == "staggered_checklist":
        items = list(widget.get("items") or [])[:5]
        if not items:
            return None
        start_y = max(content_top + round(h * 0.016), round(h * float(widget.get("y", 0.38))))
        compact = bool(widget.get("compact", False))
        stride = round(h * (0.048 if compact else 0.058))
        x0 = safe_l + round(w * 0.030)
        x1 = safe_r - round(w * 0.024)
        y1 = min(safe_b - round(h * 0.012), start_y + len(items) * stride + (round(h * 0.048) if widget.get("footer") else 8))
        return (x0, start_y - 6, x1, y1)
    if kind == "horizontal_node_timeline":
        nodes = list(widget.get("nodes") or [])
        if not nodes:
            return None
        ty = max(content_top + round(h * 0.045), round(h * float(widget.get("y", 0.45))))
        line_y = min(safe_b - round(h * 0.13), ty)
        return (safe_l + round(w * 0.025), line_y - round(w * 0.020), safe_r - round(w * 0.025), min(safe_b - round(h * 0.010), line_y + round(h * 0.125)))
    return None


def draw_split_flap_counter_card(
    canvas: Image.Image,
    layer: Image.Image,
    draw: ImageDraw.ImageDraw,
    groups: list[dict[str, Any]],
    *,
    content_top: int,
    t_shot: float,
    delay: float = 0.04,
    rev: float = 1.0,
    x: float | None = None,
    y: float = 0.36,
    width: float = 0.68,
    max_height: float | None = None,
    tile_scale: float = 0.080,
    note: str = "",
    anchor_xy: tuple[float, float] | None = None,
    instant: bool = False,
) -> tuple[int, int, int, int] | None:
    """Shared @editor_nhieuchuyen mechanical Split-Flap Counter (#0B1220 navy card, 1px gold rim, #1B2436 tiles, #F59E0B digits)."""
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    safe_w = safe_r - safe_l
    safe_cx = (safe_l + safe_r) * 0.5
    grp_list = [dict(g) for g in (groups or [])[:3] if isinstance(g, dict)]
    if not grp_list:
        return None

    card_max_w = min(safe_w - 16, round(w * float(width)))
    tile_w = max(26, min(64, round(w * float(tile_scale))))
    max_chars = max(len(str(g.get("value") or "0")) for g in grp_list)
    tile_gap = max(3, min(8, round(tile_w * 0.14)))
    avail_row_w = max(90, card_max_w - 28)
    fit_tw = max(18, int((avail_row_w - max(0, max_chars - 1) * tile_gap) // max(1, max_chars)))
    tile_w = min(tile_w, fit_tw)
    tile_h = max(26, round(tile_w * 1.24))

    max_h_px = round(h * float(max_height)) if max_height is not None else round(h * 0.34)
    if len(grp_list) >= 3:
        est_row_h = tile_h + round(h * 0.036)
        if est_row_h * len(grp_list) + 24 > max_h_px:
            scale_k = max(0.58, (max_h_px - 24) / float(max(1, est_row_h * len(grp_list))))
            tile_w = max(18, round(tile_w * scale_k))
            tile_h = max(24, round(tile_w * 1.22))
            tile_gap = max(3, round(tile_w * 0.13))

    fnt_tile = get_font(max(14, round(tile_h * 0.66)), "extrabold")
    lbl_start_sz = max(11, min(round(w * 0.025), round(card_max_w * 0.056)))
    grp_layouts: list[tuple[dict[str, Any], Image.Image | None, Image.Image | None, int]] = []
    tot_inner_h = 0
    max_inner_w = round(card_max_w * 0.72)

    for gidx, grp in enumerate(grp_list):
        g_delay = 0.0 if instant else (delay + gidx * 0.14)
        g_rev = rev if (instant or g_delay <= 0.02) else rev * smoothstep((t_shot - g_delay) / 0.14)
        g_lbl = str(grp.get("label") or "").strip().upper()
        ls = (
            render_text_sprite(
                g_lbl, card_max_w - 28, start_size=lbl_start_sz, min_size=10,
                max_lines=1, weight="extrabold", color=PALETTE["white"],
                alpha=max(0.02, g_rev), shadow=True,
            )
            if g_lbl else None
        )
        sub_txt = str(grp.get("sublabel") or "").strip().upper()
        ss = (
            render_text_sprite(
                sub_txt, card_max_w - 28, start_size=max(10, round(w * 0.017)), min_size=10,
                max_lines=1, weight="bold", color=(203, 213, 225),
                alpha=max(0.02, g_rev * 0.94), shadow=True,
            )
            if sub_txt else None
        )
        val_str = str(grp.get("value") or "0")
        row_w = len(val_str) * tile_w + max(0, len(val_str) - 1) * tile_gap
        max_inner_w = max(max_inner_w, row_w + 20, (ls.width + 20) if ls else 0, (ss.width + 20) if ss else 0)
        lbl_gap = round(h * 0.008) if ls else 0
        sub_gap = (ss.height + round(h * 0.006)) if ss else 0
        row_gap = round(h * 0.014) if gidx + 1 < len(grp_list) else 0
        tot_inner_h += (ls.height + lbl_gap if ls else 0) + tile_h + sub_gap + row_gap
        grp_layouts.append((grp, ls, ss, row_w))

    ns = (
        render_text_sprite(
            note.strip(), card_max_w - 28, start_size=round(w * 0.0185), min_size=11,
            max_lines=2, weight="bold", color=(248, 250, 252), alpha=1.0, italic=True, shadow=True,
        )
        if note and note.strip() else None
    )
    if ns is not None:
        max_inner_w = max(max_inner_w, ns.width + 22)
        tot_inner_h += round(h * 0.014) + ns.height

    eff_panel_w = min(safe_w - 16, card_max_w) if (x is not None and float(width) <= 0.45) else min(safe_w - 16, max(card_max_w if x is not None else round(w * 0.44), max_inner_w + round(w * 0.036)))
    panel_w = eff_panel_w
    pad_panel_v = max(10, round(h * 0.013))
    panel_h = tot_inner_h + pad_panel_v * 2
    cur_y = max(content_top + round(h * 0.012), round(h * float(y)))
    if cur_y + panel_h > safe_b - round(h * 0.012):
        cur_y = max(content_top + round(h * 0.008), safe_b - round(h * 0.012) - panel_h)
    if x is not None:
        px0 = max(safe_l + 6, min(safe_r - panel_w - 6, round(w * float(x))))
    else:
        px0 = max(safe_l + 6, min(safe_r - panel_w - 6, round(safe_cx - panel_w * 0.5)))
    panel_cx = px0 + panel_w * 0.5

    if anchor_xy is not None:
        ax, ay = float(anchor_xy[0]), float(anchor_xy[1])
        ex = px0 + panel_w - 4 if ax >= panel_cx else px0 + 4
        ey = cur_y + panel_h * 0.5
        draw.line([(ax, ay), (ex, ey)], fill=(255, 255, 255, round(155 * rev)), width=max(2, round(w * 0.0032)))
        draw.line([(ax, ay), (ex, ey)], fill=(245, 158, 11, round(240 * rev)), width=max(1, round(w * 0.0020)))
        draw.ellipse((ax - 10, ay - 10, ax + 10, ay + 10), fill=(245, 158, 11, round(72 * rev)))
        draw.ellipse((ax - 5, ay - 5, ax + 5, ay + 5), fill=(245, 158, 11, round(248 * rev)), outline=(255, 255, 255, round(245 * rev)), width=2)

    draw.rounded_rectangle((px0 + 3, cur_y + 6, px0 + panel_w + 3, cur_y + panel_h + 8), radius=14, fill=(0, 0, 0, round(136 * rev)))
    draw_frosted_glass_panel(
        canvas,
        layer,
        (px0, cur_y, px0 + panel_w, cur_y + panel_h),
        radius=14,
        blur_px=13.0,
        tint_rgba=(11, 18, 32, 192),
        border_rgba=(245, 158, 11, 225),
        border_w=max(1, round(w * 0.0018)),
        alpha_mul=rev,
    )

    y_run = cur_y + pad_panel_v
    for gidx, (grp, ls, ss, row_w) in enumerate(grp_layouts):
        g_delay = 0.0 if instant else (delay + gidx * 0.08)
        g_rev = rev if (instant or g_delay <= 0.02) else rev * smoothstep((t_shot - g_delay) / 0.12)
        if ls is not None:
            if g_rev > 0.02:
                layer.alpha_composite(ls, (round(panel_cx - ls.width * 0.5), y_run))
            y_run += ls.height + round(h * 0.008)

        val_str = str(grp.get("value") or "0")
        roll_u = 1.0 if instant else ease_out_cubic(min(1.0, max(0.0, t_shot - g_delay) / 0.18))
        d_col = resolve_color(grp.get("digit_color"), (245, 158, 11))
        rx0 = round(panel_cx - row_w * 0.5)
        for ci, ch in enumerate(val_str):
            tx0 = rx0 + ci * (tile_w + tile_gap)
            if ch.isascii() and ch.isdigit() and roll_u < 0.98:
                target_d = int(ch)
                disp_ch = str((target_d + round((1.0 - roll_u) * (7 + ci * 3))) % 10)
            else:
                disp_ch = ch
            draw.rounded_rectangle((tx0 + 2, y_run + 3, tx0 + tile_w + 2, y_run + tile_h + 3), radius=8, fill=(0, 0, 0, round(150 * g_rev)))
            draw.rounded_rectangle(
                (tx0, y_run, tx0 + tile_w, y_run + tile_h),
                radius=8,
                fill=(27, 36, 54, round(248 * g_rev)),
                outline=(255, 255, 255, round(54 * g_rev)),
                width=1,
            )
            db = draw.textbbox((0, 0), disp_ch, font=fnt_tile)
            draw.text(
                (tx0 + (tile_w - (db[2] - db[0])) * 0.5 - db[0], y_run + (tile_h - (db[3] - db[1])) * 0.5 - db[1]),
                disp_ch,
                font=fnt_tile,
                fill=(d_col[0], d_col[1], d_col[2], round(255 * g_rev)),
            )
            mid_y = y_run + tile_h // 2
            draw.line([(tx0 + 2, mid_y), (tx0 + tile_w - 2, mid_y)], fill=(8, 12, 20, round(220 * g_rev)), width=max(2, round(tile_h * 0.045)))
        y_run += tile_h
        if ss is not None:
            y_run += round(h * 0.005)
            if g_rev > 0.02:
                layer.alpha_composite(ss, (round(panel_cx - ss.width * 0.5), y_run))
            y_run += ss.height
        y_run += round(h * 0.014) if gidx + 1 < len(grp_list) else round(h * 0.008)

    if ns is not None:
        n_delay = 0.0 if instant else min(0.70, max(0.56, delay + 0.18))
        n_rev = rev if instant else rev * smoothstep((t_shot - n_delay) / 0.10)
        if n_rev > 0.02:
            ns_r = render_text_sprite(
                note.strip(), card_max_w - 32, start_size=round(w * 0.0185), min_size=11,
                max_lines=2, weight="bold", color=PALETTE["gold"], alpha=n_rev * 0.98, italic=True, shadow=True,
            )
            nx = round(panel_cx - ns_r.width * 0.5)
            ny = y_run
            draw.rounded_rectangle((nx - 12, ny - 4, nx + ns_r.width + 12, ny + ns_r.height + 4), radius=8, fill=(18, 28, 48, round(235 * n_rev)), outline=(245, 158, 11, round(155 * n_rev)), width=1)
            layer.alpha_composite(ns_r, (nx, ny))

    return (px0, cur_y, px0 + panel_w, cur_y + panel_h)


def render_widget(
    canvas: Image.Image,
    widget: dict[str, Any],
    *,
    content_top: int,
    t_shot: float,
    photos: dict[str, Image.Image],
    dark_canvas: bool = True,
) -> None:
    """Render any of the 9 @editornhieuchuyen widgets cleanly inside safe-zone."""
    if not widget:
        return
    kind = str(widget.get("type") or "").strip().lower()
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    safe_w = safe_r - safe_l
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    delay = float(widget.get("delay", 0.04))
    local_t = clamp01((t_shot - delay) / max(0.08, 1.0 - delay))
    if kind == "editorial_big_stat" and delay <= 0.02:
        rev = 0.88 + 0.12 * smoothstep(t_shot / 0.10)
    else:
        rev = (0.58 + 0.42 * smoothstep((t_shot - delay) / 0.10)) if delay <= 0.06 else smoothstep((t_shot - delay) / 0.14)
    if rev <= 0.01:
        return

    # 1. Framed News/Documentary Photo Card (+ optional green progress bar + left amber-bar quote)
    if kind == "framed_photo_card":
        y_cur = max(content_top + round(h * 0.012), round(h * float(widget.get("y", 0.28))))
        safe_cx = (safe_l + safe_r) * 0.5
        pbar = widget.get("progress_bar")
        if isinstance(pbar, dict):
            pct = max(0.0, min(100.0, float(pbar.get("percent", 74.4)))) * ease_out_cubic(min(1.0, max(0.0, t_shot - delay) / 0.56))
            bw = min(safe_w - 24, round(w * 0.68))
            bh = max(14, round(h * 0.010))
            bx0 = max(safe_l + 6, min(safe_r - bw - 6, round(safe_cx - bw * 0.5)))
            draw.rounded_rectangle((bx0, y_cur, bx0 + bw, y_cur + bh), radius=bh // 2, fill=(15, 23, 38, round(220 * rev)), outline=(255, 255, 255, round(55 * rev)), width=1)
            fill_w = max(bh, round(bw * (pct / 100.0)))
            pcol = resolve_color(pbar.get("color"), PALETTE["green_bar"])
            draw.rounded_rectangle((bx0, y_cur, bx0 + fill_w, y_cur + bh), radius=bh // 2, fill=(pcol[0], pcol[1], pcol[2], round(250 * rev)))
            y_cur += bh + round(h * 0.014)

        pid = str(widget.get("photo_id") or "")
        photo = photos.get(pid)
        card_w = min(safe_w - 20, round(w * float(widget.get("width", 0.68))))
        card_h = min(round(h * 0.22), round(card_w * float(widget.get("aspect", 0.56))))
        if y_cur + card_h > safe_b - round(h * 0.115):
            card_h = max(round(h * 0.14), safe_b - round(h * 0.115) - y_cur)
        cx0 = max(safe_l + 6, min(safe_r - card_w - 6, round(safe_cx - card_w * 0.5)))
        pop_u = soft_pop((t_shot - delay) / 0.20, overshoot=1.03)
        dy_pop = round((1.0 - pop_u) * 14)
        if photo is not None:
            _draw_shadowed_photo_card(
                layer, photo, (cx0, y_cur + dy_pop, cx0 + card_w, y_cur + dy_pop + card_h),
                radius=12, border_px=max(2, round(w * 0.0025)), ken_burns_t=t_shot, alpha=rev,
            )
        y_cur += card_h + round(h * 0.018)

        raw_lead = str(widget.get("quote_lead") or "").strip()
        quote_lead = sanitize_card_title(raw_lead) if raw_lead else ""
        quote = summarize_card_caption(
            str(widget.get("quote") or ""),
            title=quote_lead,
            card_caption=str(widget.get("card_caption") or ""),
            max_words=7,
        )
        if quote or quote_lead:
            bar_x = cx0 + round(w * 0.020)
            text_max_w = max(120, card_w - round(w * 0.080))
            q_card_rev = smoothstep((t_shot - max(delay, 0.44)) / 0.028)
            q1_rev = q_card_rev
            q2_rev = smoothstep((t_shot - max(delay, 0.46)) / 0.032)
            q_sprites = []
            if quote_lead and q1_rev > 0.02:
                q_sprites.append((render_text_sprite(
                    quote_lead, text_max_w, start_size=round(w * 0.028), min_size=14, max_lines=1,
                    weight="extrabold", color=PALETTE["white"], alpha=q1_rev, align="left", shadow=True,
                ), q1_rev))
            if quote and q2_rev > 0.02:
                q_sprites.append((render_text_sprite(
                    quote, text_max_w, start_size=round(w * 0.022), min_size=12, max_lines=2,
                    weight="bold", color=(226, 232, 240), alpha=q2_rev * 0.98, align="left", shadow=True,
                ), q2_rev))
            if q_sprites:
                tot_qh = sum(s.height for s, _ in q_sprites) + max(0, (len(q_sprites) - 1) * 6)
                pad_v = max(12, round(h * 0.012))
                box_h = min(max(44, safe_b - (y_cur - pad_v) - 6), max(round(h * 0.068), tot_qh + pad_v * 2))
                card_top = min(y_cur - pad_v, safe_b - box_h - 6)
                draw.rounded_rectangle(
                    (cx0, card_top, cx0 + card_w, card_top + box_h),
                    radius=12,
                    fill=(10, 16, 28, round(238 * q_card_rev)),
                    outline=(245, 166, 35, round(215 * q_card_rev)),
                    width=2,
                )
                bar_col = resolve_color(widget.get("bar_color"), PALETTE["amber"])
                bar_grow = ease_out_cubic(min(1.0, max(0.0, t_shot - 0.44) / 0.14))
                bar_h = max(12, min(box_h - 14, round(tot_qh * bar_grow)))
                bar_w = max(5, round(w * 0.0055))
                qy_start = card_top + max(6, (box_h - tot_qh) // 2)
                draw.rounded_rectangle((bar_x, qy_start, bar_x + bar_w, qy_start + bar_h), radius=2, fill=(bar_col[0], bar_col[1], bar_col[2], round(252 * q_card_rev)))
                qy = qy_start
                for sp, _sp_a in q_sprites:
                    layer.alpha_composite(sp, (bar_x + bar_w + round(w * 0.018), qy))
                    qy += sp.height + 6

    # 2. Tilted Polaroid Portrait Card + Dramatic Split-Color Hook
    elif kind == "polaroid_portrait_card":
        safe_cx = (safe_l + safe_r) * 0.5
        pid = str(widget.get("photo_id") or "")
        photo = photos.get(pid)
        pw = round(w * 0.26)
        ph = round(pw * 1.12)
        border = max(6, round(w * 0.010))
        if photo is not None:
            card_raw = Image.new("RGBA", (pw + border * 2, ph + border * 2), (248, 250, 252, 255))
            p_rgb, _ = fit_raster_no_upscale(photo, pw, ph, matte_rgb=(24, 30, 42))
            card_raw.alpha_composite(p_rgb, (border, border))
            rot = card_raw.rotate(float(widget.get("tilt_deg", -2.6)), resample=Image.Resampling.BICUBIC, expand=True)
            px = max(safe_l + 6, min(safe_r - rot.width - 6, round(safe_cx - rot.width * 0.5)))
            py = max(safe_t + 10, content_top + round(h * 0.012))
            layer.alpha_composite(rot, (px, py))
            cur_y = py + rot.height + round(h * 0.010)
        else:
            cur_y = content_top + round(h * 0.08)
        pcred = str(widget.get("photo_credit") or "").strip()
        if pcred:
            cs = render_text_sprite(pcred, safe_w - 16, start_size=round(w * 0.017), min_size=11, max_lines=1, weight="regular", color=(226, 232, 240), alpha=rev)
            layer.alpha_composite(cs, (round(safe_cx - cs.width * 0.5), cur_y))
            cur_y += cs.height + round(h * 0.014)
        hook_accent = str(widget.get("accent_title") or "").strip()
        hook_sub = str(widget.get("sub_title") or "").strip()
        if hook_accent:
            hs = render_text_sprite(hook_accent, safe_w - 16, start_size=round(w * 0.056), min_size=26, max_lines=2, weight="extrabold", color=PALETTE["amber"], alpha=rev)
            layer.alpha_composite(hs, (round(safe_cx - hs.width * 0.5), cur_y))
            cur_y += hs.height + 4
        if hook_sub:
            ss = render_text_sprite(hook_sub, safe_w - 16, start_size=round(w * 0.038), min_size=20, max_lines=2, weight="bold", color=PALETTE["white"], alpha=rev)
            layer.alpha_composite(ss, (round(safe_cx - ss.width * 0.5), min_y := min(safe_b - ss.height - 6, cur_y)))

    # 3. Stacked Photo Cards + Animated Right Arrows + Reasons
    elif kind == "stacked_photo_cards":
        items = list(widget.get("items") or [])[:3]
        if items:
            start_y = max(content_top + round(h * 0.014), round(h * 0.28))
            avail_h = max(180, safe_b - start_y - round(h * 0.02))
            row_h = min(round(h * 0.135), avail_h // max(1, len(items)))
            card_w = round(w * 0.30)
            card_h = max(76, round(row_h * 0.68))
            x_card = safe_l + round(w * 0.015)
            x_text = x_card + card_w + round(w * 0.065)
            text_w = max(120, safe_r - x_text - round(w * 0.01))
            for idx, item in enumerate(items):
                step_d = delay + idx * 0.18
                item_rev = smoothstep((t_shot - step_d) / 0.18)
                if item_rev <= 0.02:
                    continue
                ry = start_y + idx * row_h
                badge = str(item.get("badge") or "").strip().upper()
                b_col = resolve_color(item.get("badge_color"), PALETTE["amber"])
                if badge:
                    fnt_b = get_font(max(12, round(w * 0.020)), "extrabold")
                    bb = draw.textbbox((0, 0), badge, font=fnt_b)
                    bw = (bb[2] - bb[0]) + 20
                    bh = (bb[3] - bb[1]) + 10
                    draw.rounded_rectangle((x_card, ry, x_card + bw, ry + bh), radius=6, fill=(b_col[0], b_col[1], b_col[2], round(245 * item_rev)))
                    draw.text((x_card + 10 - bb[0], ry + 5 - bb[1]), badge, font=fnt_b, fill=(17, 24, 39, round(255 * item_rev)))
                cy_card = ry + round(h * 0.024)
                photo = photos.get(str(item.get("photo_id") or ""))
                if photo is not None:
                    _draw_shadowed_photo_card(layer, photo, (x_card, cy_card, x_card + card_w, cy_card + card_h), radius=10, border_px=2, ken_burns_t=local_t, alpha=item_rev)
                # Arrow ->
                arrow_u = ease_out_cubic(min(1.0, (t_shot - step_d) / 0.25))
                ax0 = x_card + card_w + 10
                ax1 = round(ax0 + (x_text - ax0 - 10) * arrow_u)
                ay = cy_card + card_h // 2
                if ax1 > ax0 + 6:
                    draw.line([(ax0, ay), (ax1, ay)], fill=(250, 204, 21, round(240 * item_rev)), width=3)
                    draw.polygon([(ax1 + 6, ay), (ax1 - 5, ay - 6), (ax1 - 5, ay + 6)], fill=(250, 204, 21, round(240 * item_rev)))
                reason = str(item.get("reason") or "").strip()
                if reason:
                    rs = render_text_sprite(reason, text_w, start_size=round(w * 0.026), min_size=16, max_lines=3, weight="bold", color=PALETTE["white"], alpha=item_rev, align="left", shadow=True)
                    layer.alpha_composite(rs, (x_text, max(ry, ay - rs.height // 2)))

    # 4. Icon Matrix Grid (hook 34-plane grid + bottom thesis OR warm cream split groups + timeline)
    elif kind == "icon_matrix_grid":
        sub_style = str(widget.get("style") or "blueprint_hook").lower()
        safe_cx = (safe_l + safe_r) * 0.5
        if sub_style == "split_groups":
            groups = list(widget.get("groups") or [])[:2]
            gy = max(content_top + round(h * 0.012), round(h * 0.25))
            gx_centers = [safe_l + safe_w * 0.27, safe_l + safe_w * 0.73] if len(groups) == 2 else [safe_cx]
            max_grid_bottom = gy
            for gidx, grp in enumerate(groups):
                cx_g = gx_centers[gidx]
                g_rev = 1.0 if gidx == 0 else smoothstep((t_shot - 0.36) / 0.026)
                if g_rev <= 0.02:
                    continue
                pill_txt = str(grp.get("label") or "").upper()
                pcol = resolve_color(grp.get("color"), PALETTE["amber"] if gidx == 0 else PALETTE["crimson"])
                fnt_gp = get_font(max(14, round(w * 0.025)), "extrabold")
                gb = draw.textbbox((0, 0), pill_txt, font=fnt_gp)
                pw, ph = (gb[2] - gb[0]) + round(w * 0.048), (gb[3] - gb[1]) + round(h * 0.011)
                px0 = round(cx_g - pw * 0.5)
                draw.rounded_rectangle((px0, gy, px0 + pw, gy + ph), radius=ph // 2, fill=(pcol[0], pcol[1], pcol[2], round(248 * g_rev)))
                ptxt_col = PALETTE["ink_dark"] if sum(pcol) > 420 else PALETTE["white"]
                draw.text((px0 + (pw - (gb[2] - gb[0])) * 0.5 - gb[0], gy + (ph - (gb[3] - gb[1])) * 0.5 - gb[1]), pill_txt, font=fnt_gp, fill=(ptxt_col[0], ptxt_col[1], ptxt_col[2], round(255 * g_rev)))

                cnt = max(1, min(36, int(grp.get("count", 10))))
                cols = int(grp.get("cols", 6 if cnt > 12 else 5))
                cell = round(w * 0.042)
                grid_w = cols * cell
                g_rows = math.ceil(cnt / max(1, cols))
                gx0 = cx_g - grid_w * 0.5 + cell * 0.5
                gy0 = gy + ph + round(h * 0.024)
                panel_pad_x, panel_pad_y = round(w * 0.016), round(h * 0.010)
                bar_h = round(h * 0.018)
                panel_x0 = max(safe_l + 4, round(cx_g - grid_w * 0.5 - panel_pad_x))
                panel_x1 = min(safe_r - 4, round(cx_g + grid_w * 0.5 + panel_pad_x))
                panel_y0 = round(gy0 - cell * 0.45 - panel_pad_y)
                panel_y1 = min(safe_b - round(h * 0.145), round(gy0 + (g_rows - 0.5) * cell + panel_pad_y + bar_h))
                draw.rounded_rectangle(
                    (panel_x0, panel_y0, panel_x1, panel_y1),
                    radius=12,
                    fill=(236, 229, 214, round(240 * g_rev)),
                    outline=(20, 30, 48, round(238 * g_rev)),
                    width=max(2, round(w * 0.003)),
                )
                draw.rounded_rectangle(
                    (panel_x0, panel_y1 - bar_h, panel_x1, panel_y1),
                    radius=10,
                    fill=(20, 30, 48, round(242 * g_rev)),
                )
                draw.rounded_rectangle(
                    (panel_x0 + 14, panel_y1 - bar_h + bar_h // 3, panel_x1 - 14, panel_y1 - bar_h // 3),
                    radius=3,
                    fill=(pcol[0], pcol[1], pcol[2], round(235 * g_rev)),
                )
                icon_col = resolve_color(grp.get("icon_color"), (30, 58, 95) if gidx == 0 else (192, 57, 43))
                icon_name = str(grp.get("icon") or "airplane")
                base_pop = 0.00 if gidx == 0 else 0.36
                for i in range(cnt):
                    ir, ic = divmod(i, cols)
                    i_pop = 1.0 if gidx == 0 else soft_pop((t_shot - (base_pop + ir * 0.020 + ic * 0.006)) / 0.045, overshoot=1.10)
                    if i_pop <= 0.02:
                        continue
                    _draw_vector_icon(draw, icon_name, gx0 + ic * cell, gy0 + ir * cell, (cell * 0.35) * i_pop, (icon_col[0], icon_col[1], icon_col[2], round(248 * g_rev)))
                max_grid_bottom = max(max_grid_bottom, panel_y1)

            tl_nodes = list(widget.get("timeline_nodes") or [])
            if tl_nodes:
                _draw_timeline_nodes(layer, draw, tl_nodes, max(max_grid_bottom + round(h * 0.028), round(h * 0.54)), t_shot, dark_canvas=dark_canvas)
        else:
            cnt = max(1, min(42, int(widget.get("count", 34))))
            cols = int(widget.get("cols", 6))
            pastel = [
                (224, 159, 90), (244, 143, 177), (125, 211, 252),
                (165, 180, 252), (192, 132, 252), (226, 232, 240),
            ]
            cell_x = round((safe_w - round(w * 0.09)) / max(1, cols))
            cell_y = round(cell_x * 0.62)
            rows = math.ceil(cnt / cols)
            start_x = round(safe_cx - (cols - 1) * cell_x * 0.5)
            start_y = max(content_top + round(h * 0.012), round(h * 0.28))
            icon_name = str(widget.get("icon") or "airplane")
            for i in range(cnt):
                ir, ic = divmod(i, cols)
                ipop = soft_pop((t_shot - (delay + i * 0.011)) / 0.15, overshoot=1.14)
                if ipop <= 0.02:
                    continue
                c_rgb = pastel[(i + ir * 2) % len(pastel)]
                _draw_vector_icon(draw, icon_name, start_x + ic * cell_x, start_y + ir * cell_y, (cell_x * 0.32) * ipop, (c_rgb[0], c_rgb[1], c_rgb[2], 242))

            band = widget.get("bottom_band")
            if isinstance(band, dict):
                b_main = str(band.get("headline") or "").strip()
                b_sub = str(band.get("subtext") or "").strip()
                b_rev_main = smoothstep((t_shot - 0.24) / 0.15)
                b_rev_sub = smoothstep((t_shot - 0.56) / 0.16)
                ms = render_text_sprite(b_main, safe_w - 32, start_size=round(w * 0.036), min_size=18, max_lines=2, weight="extrabold", color=PALETTE["white"], alpha=max(0.01, b_rev_main), italic=True, shadow=True) if b_main else None
                ss = render_text_sprite(b_sub, safe_w - 32, start_size=round(w * 0.026), min_size=15, max_lines=1, weight="extrabold", color=PALETTE["gold"], alpha=max(0.01, b_rev_sub * 0.98), italic=True, shadow=True) if b_sub else None
                pad_v = round(h * 0.012)
                gap_v = round(h * 0.008)
                needed_h = pad_v * 2 + (ms.height if ms is not None else 0) + ((gap_v + ss.height) if ss is not None else 0) + round(h * 0.008)
                grid_bot = start_y + (rows - 1) * cell_y + round(cell_y * 0.52)
                band_y0 = max(grid_bot, round(h * 0.53))
                if band_y0 + needed_h > safe_b - round(h * 0.010):
                    band_y0 = max(content_top + round(h * 0.12), safe_b - round(h * 0.010) - needed_h)
                band_y1 = min(safe_b - round(h * 0.008), band_y0 + max(round(h * 0.095), needed_h))
                b_rev_bg = smoothstep((t_shot - 0.20) / 0.14)
                if b_rev_bg > 0.02:
                    draw.rounded_rectangle(
                        (safe_l + 6, band_y0, safe_r - 6, band_y1),
                        radius=14,
                        fill=(8, 13, 22, round(226 * b_rev_bg)),
                        outline=(245, 166, 35, round(115 * b_rev_bg)),
                        width=2,
                    )
                by_cur = band_y0 + pad_v
                if ms is not None and b_rev_main > 0.02:
                    layer.alpha_composite(ms, (round(safe_cx - ms.width * 0.5), by_cur))
                    by_cur += ms.height + gap_v
                elif ms is not None:
                    by_cur += ms.height + gap_v
                if ss is not None and b_rev_sub > 0.02:
                    layer.alpha_composite(ss, (round(safe_cx - ss.width * 0.5), by_cur))
                    ul_u = ease_out_cubic(b_rev_sub)
                    ul_w = round(ss.width * ul_u)
                    ul_x0 = round(safe_cx - ul_w * 0.5)
                    ul_y = by_cur + ss.height + 3
                    if ul_w > 6 and ul_y + 3 < band_y1:
                        draw.rounded_rectangle((ul_x0, ul_y, ul_x0 + ul_w, ul_y + 3), radius=2, fill=(250, 204, 21, round(235 * b_rev_sub)))

    # 5. Standalone Horizontal Node Timeline
    elif kind == "horizontal_node_timeline":
        nodes = list(widget.get("nodes") or [])
        if nodes:
            ty = max(content_top + round(h * 0.045), round(h * float(widget.get("y", 0.45))))
            _draw_timeline_nodes(layer, draw, nodes, ty, t_shot - delay, dark_canvas=dark_canvas)

    # 6. Dual Liquid Capacity Cups (overflow metaphor)
    elif kind == "dual_liquid_cups":
        left_c = widget.get("left") or {}
        right_c = widget.get("right") or {}
        cup_h = round(h * 0.105)
        cup_y0 = max(content_top + round(h * 0.06), min(safe_b - cup_h - round(h * 0.08), round(h * float(widget.get("y", 0.46)))))
        cup_top_w = round(w * 0.19)
        cup_bot_w = round(w * 0.145)
        lx, rx = round(safe_l + safe_w * 0.28), round(safe_l + safe_w * 0.72)

        fill_u = ease_out_cubic(min(1.0, max(0.0, t_shot - delay) / 0.48))
        l_ratio = min(1.02, float(left_c.get("fill", 1.35)) * fill_u)
        r_ratio = max(0.0, min(1.0, float(right_c.get("fill", 0.0)) * fill_u))
        l_col = resolve_color(left_c.get("color"), PALETTE["red_bright"])
        r_col = resolve_color(right_c.get("color"), PALETTE["cyan"])

        for cx, ratio, liq_col in ((lx, l_ratio, l_col), (rx, r_ratio, r_col)):
            # Cup dark translucent body
            body = [
                (cx - cup_top_w * 0.5, cup_y0),
                (cx + cup_top_w * 0.5, cup_y0),
                (cx + cup_bot_w * 0.5, cup_y0 + cup_h),
                (cx - cup_bot_w * 0.5, cup_y0 + cup_h),
            ]
            draw.polygon(body, fill=(10, 16, 26, round(155 * rev)))
            # Liquid trapezoid clipped to fill height
            if ratio > 0.02:
                frac = min(1.0, ratio)
                ly_top = cup_y0 + cup_h * (1.0 - frac)
                lw_top = cup_bot_w + (cup_top_w - cup_bot_w) * frac
                liq_poly = [
                    (cx - lw_top * 0.5 + 3, ly_top),
                    (cx + lw_top * 0.5 - 3, ly_top),
                    (cx + cup_bot_w * 0.5 - 3, cup_y0 + cup_h - 3),
                    (cx - cup_bot_w * 0.5 + 3, cup_y0 + cup_h - 3),
                ]
                draw.polygon(liq_poly, fill=(liq_col[0], liq_col[1], liq_col[2], round(220 * rev)))
            draw.polygon(body, outline=(248, 250, 252, round(242 * rev)), width=max(3, round(w * 0.004)))

        # Spill overflow stream from left cup into puddle!
        if l_ratio >= 0.96:
            spill_u = smoothstep((t_shot - (delay + 0.36)) / 0.28)
            sx0 = lx + cup_top_w * 0.45
            sy0 = cup_y0 + 4
            puddle_cx = round((lx + rx) * 0.5)
            puddle_cy = cup_y0 + cup_h + 4
            stream_pts = []
            steps = 12
            for si in range(steps + 1):
                su = si / steps
                if su > spill_u:
                    break
                px_s = sx0 + (puddle_cx - sx0) * (su ** 0.72)
                py_s = sy0 + (puddle_cy - sy0) * (su ** 1.65)
                stream_pts.append((px_s, py_s))
            if len(stream_pts) >= 2:
                draw.line(stream_pts, fill=(l_col[0], l_col[1], l_col[2], round(235 * rev)), width=max(8, round(w * 0.011)), joint="curve")
            if spill_u > 0.45:
                prx = round(w * 0.072 * smoothstep((spill_u - 0.45) / 0.55))
                pry = round(prx * 0.32)
                draw.ellipse((puddle_cx - prx, puddle_cy - pry, puddle_cx + prx, puddle_cy + pry), fill=(l_col[0], l_col[1], l_col[2], round(220 * rev)))

        lbl_y = cup_y0 + cup_h + round(h * 0.022)
        for cx, cdict in ((lx, left_c), (rx, right_c)):
            col_w = round(w * 0.34)
            t1 = render_text_sprite(str(cdict.get("label") or ""), col_w, start_size=round(w * 0.029), min_size=16, max_lines=1, weight="extrabold", color=PALETTE["white"], alpha=rev, shadow=True)
            layer.alpha_composite(t1, (round(cx - t1.width * 0.5), lbl_y))
            sub = str(cdict.get("sublabel") or "").strip()
            if sub:
                t2 = render_text_sprite(sub, col_w, start_size=round(w * 0.020), min_size=13, max_lines=2, weight="regular", color=(226, 232, 240), alpha=rev * 0.92, shadow=True)
                layer.alpha_composite(t2, (round(cx - t2.width * 0.5), lbl_y + t1.height + 6))

    # 7. Dark Navy Floating Horizontal Comparison Bar Card
    elif kind == "comparison_bar_card":
        rows = list(widget.get("rows") or [])[:4]
        if rows:
            safe_cx = (safe_l + safe_r) * 0.5
            cw = min(safe_w - 16, round(w * float(widget.get("width", 0.72))))
            row_stride = round(h * (0.048 if len(rows) >= 4 else 0.058))
            pad_x, pad_y = round(w * 0.028), round(h * 0.016)
            ch = pad_y * 2 + len(rows) * row_stride
            raw_x = widget.get("x")
            cx0 = (
                max(safe_l + 6, min(safe_r - cw - 6, round(w * float(raw_x))))
                if raw_x is not None
                else max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
            )
            cy0 = max(content_top + round(h * 0.016), min(safe_b - ch - round(h * 0.018), round(h * float(widget.get("y", 0.50)))))
            pop_y = round((1.0 - soft_pop((t_shot - delay) / 0.24, overshoot=1.05)) * 16)
            cy0 = min(safe_b - ch - 8, cy0 + pop_y)
            # Shadow + card
            sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(sh, "RGBA").rounded_rectangle((cx0 + 4, cy0 + 8, cx0 + cw + 4, cy0 + ch + 10), radius=16, fill=(0, 0, 0, round(140 * rev)))
            layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
            draw_frosted_glass_panel(
                canvas,
                layer,
                (cx0, cy0, cx0 + cw, cy0 + ch),
                radius=16,
                blur_px=13.0,
                tint_rgba=(12, 18, 30, 186),
                border_rgba=(255, 255, 255, 96),
                border_w=2,
                alpha_mul=rev,
            )

            fnt_rl = get_font(max(12, round(w * (0.0185 if len(rows) >= 4 or cw < round(w * 0.58) else 0.021))), "bold")
            max_val = max(1.0, max(float(r.get("value", 1.0)) for r in rows))
            bar_max_w = cw - pad_x * 2
            bar_h = max(10, round(h * 0.009))
            for idx, r in enumerate(rows):
                r_delay = min(0.68, delay + idx * 0.15)
                ru = ease_out_cubic(min(1.0, max(0.0, t_shot - r_delay) / 0.24))
                ry = cy0 + pad_y + idx * row_stride
                lbl_txt = normalize_render_glyphs(str(r.get("label") or "").strip())
                val_txt = normalize_render_glyphs(str(r.get("display") or r.get("value") or "").strip())
                if lbl_txt:
                    draw.text((cx0 + pad_x, ry), f"{lbl_txt}: {val_txt}" if val_txt else lbl_txt, font=fnt_rl, fill=(248, 250, 252, round(245 * rev)))
                by = ry + round(fnt_rl.size * 1.44)
                draw.rounded_rectangle((cx0 + pad_x, by, cx0 + pad_x + bar_max_w, by + bar_h), radius=bar_h // 2, fill=(255, 255, 255, round(30 * rev)))
                ratio = max(0.05, min(1.0, float(r.get("value", 1.0)) / max_val)) * ru
                fw = max(bar_h, round(bar_max_w * ratio))
                rcol = resolve_color(r.get("color"), PALETTE["red_bright"] if idx == 0 else PALETTE["amber"])
                draw.rounded_rectangle((cx0 + pad_x, by, cx0 + pad_x + fw, by + bar_h), radius=bar_h // 2, fill=(rcol[0], rcol[1], rcol[2], round(250 * rev)))

    # 8. Staggered Checklist (square vector icons illuminating sequentially)
    elif kind == "staggered_checklist":
        items = list(widget.get("items") or [])[:5]
        if items:
            safe_cx = (safe_l + safe_r) * 0.5
            start_y = max(content_top + round(h * 0.016), round(h * float(widget.get("y", 0.38))))
            compact = bool(widget.get("compact", False))
            stride = round(h * (0.048 if compact else 0.058))
            box_sz = max(32 if compact else 40, round(w * (0.042 if compact else 0.050)))
            x0 = safe_l + round(w * 0.045)
            row_r = safe_r - round(w * 0.024)
            lbl_max_w = max(140, row_r - (x0 + box_sz + round(w * 0.032)) - 12)
            step_stride = min(0.14, 0.28 / max(1, len(items) - 1)) if len(items) > 1 else 0.0
            for idx, item in enumerate(items):
                step_t = min(0.76, max(0.02, delay) + idx * step_stride)
                active_u = smoothstep((t_shot - step_t) / 0.045)
                if active_u <= 0.02:
                    continue
                item_alpha = active_u * rev
                pop_s = 0.94 + 0.06 * soft_pop((t_shot - step_t) / 0.055, overshoot=1.08)
                ry = start_y + idx * stride
                if ry + box_sz + 6 > safe_b - round(h * 0.055 if widget.get("footer") else 8):
                    continue
                draw.rounded_rectangle(
                    (x0 - round(w * 0.016), ry - 5, row_r, ry + box_sz + 5),
                    radius=12,
                    fill=(12, 19, 34, round(240 * item_alpha)),
                    outline=(245, 166, 35, round(230 * item_alpha)),
                    width=2,
                )
                bsz = round(box_sz * pop_s)
                bx0 = x0 + (box_sz - bsz) // 2
                by0 = ry + (box_sz - bsz) // 2
                draw.rounded_rectangle((bx0, by0, bx0 + bsz, by0 + bsz), radius=max(7, bsz // 5), fill=(248, 250, 252, round(246 * item_alpha)))
                _draw_vector_icon(draw, str(item.get("icon") or "hourglass"), bx0 + bsz * 0.5, by0 + bsz * 0.5, bsz * 0.34, (30, 41, 59, round(252 * item_alpha)))
                ls = render_text_sprite(
                    str(item.get("label") or "").upper(), lbl_max_w,
                    start_size=round(w * (0.023 if compact else 0.028)), min_size=14, max_lines=1,
                    weight="extrabold", color=PALETTE["white"], alpha=item_alpha, align="left", shadow=True,
                )
                layer.alpha_composite(ls, (x0 + box_sz + round(w * 0.024), ry + (box_sz - ls.height) // 2))
            footer = str(widget.get("footer") or "").strip()
            if footer:
                f_delay = min(0.72, max(0.56, delay + 0.20))
                f_rev = smoothstep((t_shot - f_delay) / 0.06)
                if f_rev > 0.02:
                    fy = min(safe_b - round(h * 0.044), start_y + len(items) * stride + round(h * 0.010))
                    fs = render_text_sprite(footer, safe_w - 48, start_size=round(w * 0.021), min_size=13, max_lines=1, weight="bold", color=PALETTE["gold"], alpha=f_rev * 0.98, shadow=True)
                    fx = round(safe_cx - fs.width * 0.5)
                    draw.rounded_rectangle((fx - 16, fy - 5, fx + fs.width + 16, fy + fs.height + 5), radius=10, fill=(12, 19, 34, round(238 * f_rev)), outline=(245, 166, 35, round(190 * f_rev)), width=2)
                    layer.alpha_composite(fs, (fx, fy))

    # 9. Mechanical Split-Flap Counter Cards + Numbered Option Card
    elif kind == "split_flap_counters":
        anchor = widget.get("anchor_xy")
        if not anchor and isinstance(widget.get("anchor_norm"), (list, tuple)) and len(widget["anchor_norm"]) >= 2:
            anchor = (float(widget["anchor_norm"][0]) * w, float(widget["anchor_norm"][1]) * h)
        draw_split_flap_counter_card(
            canvas,
            layer,
            draw,
            list(widget.get("groups") or []),
            content_top=content_top,
            t_shot=t_shot,
            delay=delay,
            rev=rev,
            x=float(widget["x"]) if widget.get("x") is not None else None,
            y=float(widget.get("y", 0.33)),
            width=float(widget.get("width", 0.72)),
            tile_scale=float(widget.get("tile_scale", 0.080)),
            note=str(widget.get("note") or ""),
            anchor_xy=(float(anchor[0]), float(anchor[1])) if anchor is not None else None,
            instant=bool(widget.get("instant", False)),
        )

    elif kind == "numbered_option_card":
        safe_cx = (safe_l + safe_r) * 0.5
        cw = min(safe_w - 24, round(w * 0.66))
        ch = round(h * 0.175)
        cx0 = max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
        cy0 = max(content_top + round(h * 0.03), min(safe_b - ch - 12, round(h * float(widget.get("y", 0.42)))))
        pop_u = soft_pop((t_shot - delay) / 0.24, overshoot=1.06)
        cy0 = min(safe_b - ch - 8, cy0 + round((1.0 - pop_u) * 18))
        draw.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + ch), radius=16, fill=(15, 23, 38, round(238 * rev)), outline=(245, 166, 35, round(245 * rev)), width=2)
        cr = round(w * 0.032)
        ccx, ccy = cx0 + cw // 2, cy0 + cr + round(h * 0.018)
        draw.ellipse((ccx - cr, ccy - cr, ccx + cr, ccy + cr), fill=(245, 158, 11, round(250 * rev)))
        fnt_n = get_font(round(cr * 1.1), "extrabold")
        ntxt = str(widget.get("number", 1))
        nb = draw.textbbox((0, 0), ntxt, font=fnt_n)
        draw.text((ccx - (nb[2] - nb[0]) * 0.5 - nb[0], ccy - (nb[3] - nb[1]) * 0.5 - nb[1]), ntxt, font=fnt_n, fill=(255, 255, 255, round(255 * rev)))
        ts = render_text_sprite(str(widget.get("title") or ""), cw - 36, start_size=round(w * 0.036), min_size=18, max_lines=1, weight="extrabold", color=PALETTE["white"], alpha=rev)
        layer.alpha_composite(ts, (round(safe_cx - ts.width * 0.5), ccy + cr + round(h * 0.012)))
        sub = str(widget.get("subtitle") or "").strip()
        if sub:
            ss = render_text_sprite(sub, cw - 38, start_size=round(w * 0.022), min_size=14, max_lines=2, weight="regular", color=(203, 213, 225), alpha=rev * 0.92)
            layer.alpha_composite(ss, (round(safe_cx - ss.width * 0.5), ccy + cr + round(h * 0.018) + ts.height))

    # 10. Editorial Photo Card (2-3s Ken Burns zoom + 9 diversified 2x HiDPI LANCZOS crawl frames)
    elif kind == "side_photo_card":
        win = widget.get("show_window")
        w0 = float(win[0]) if isinstance(win, (list, tuple)) and len(win) >= 2 else delay
        w1 = float(win[1]) if isinstance(win, (list, tuple)) and len(win) >= 2 else 0.80
        retract_span = 0.13
        retract_enabled = bool(widget.get("retract_to_map", True))
        if t_shot < w0:
            return
        if retract_enabled and t_shot > w1 + retract_span:
            return
        if t_shot <= w1:
            card_scale = 0.90 + 0.10 * soft_pop((t_shot - w0) / 0.14, overshoot=1.03)
            card_alpha = rev
        else:
            r_u = smoothstep((t_shot - w1) / retract_span)
            card_scale = 1.0 - 0.34 * r_u
            card_alpha = rev * (1.0 - r_u)
        if card_alpha <= 0.02:
            return

        c_style = str(widget.get("callout_style") or "").strip().lower()
        t_style = str(widget.get("template_style") or "").strip().lower()
        card_style = canonical_photo_card_style(widget.get("card_style") or t_style or c_style)
        entry_fx = str(widget.get("entry_fx") or "").strip().lower()

        min_card_w = round(w * 0.34)
        base_w = min(safe_w - 18, max(min_card_w, round(w * max(0.34, float(widget.get("width", 0.39))))))
        base_img_h = min(round(h * 0.185), max(100, round(base_w * float(widget.get("aspect", 0.62)))))
        raw_lead = str(widget.get("quote_lead") or "").strip()
        lead_txt = sanitize_card_title(raw_lead) if raw_lead else ""
        cap_txt = summarize_card_caption(
            str(widget.get("quote") or ""),
            title=lead_txt,
            card_caption=str(widget.get("card_caption") or ""),
            max_words=7,
        )
        cred_txt = str(widget.get("credit") or "").strip()
        src_lbl = normalize_render_glyphs(str(widget.get("source_label") or "").strip())
        date_lbl = normalize_render_glyphs(str(widget.get("date_label") or "").strip())
        cap_delay = min(0.68, w0 + 0.03)
        cap_rev = card_alpha * smoothstep((t_shot - cap_delay) / 0.10)

        is_paper_clip = card_style in {"baotn", "baonb", "pc_bao"}
        is_dossier = card_style in {"ls_hoso", "ls_anh"}
        is_polaroid = card_style in {"hl_framephoto", "hl_stackphoto"}
        is_sepia_hist = card_style == "ls_anh"

        lead_col = (15, 23, 42) if is_paper_clip else ((245, 158, 11) if is_sepia_hist else ((15, 23, 42) if is_polaroid else (250, 204, 21)))
        cap_col = (51, 65, 85) if (is_paper_clip or is_polaroid) else (248, 250, 252)
        cred_col = (71, 85, 105) if (is_paper_clip or is_polaroid) else (203, 213, 225)
        txt_box_w = max(120, base_w - 28)
        sp_lead = render_text_sprite(lead_txt, txt_box_w, start_size=max(14, round(w * 0.0205)), min_size=12, max_lines=2, weight="extrabold", color=lead_col, alpha=max(0.01, card_alpha), align="left", shadow=(not is_paper_clip and not is_polaroid)) if lead_txt else None
        sp_cap = render_text_sprite(cap_txt, txt_box_w, start_size=max(12, round(w * 0.0185)), min_size=11, max_lines=2, weight="bold", color=cap_col, alpha=max(0.01, min(1.0, card_alpha * 0.96)), align="left", shadow=(not is_paper_clip and not is_polaroid)) if cap_txt else None
        sp_cred = render_text_sprite(cred_txt, txt_box_w, start_size=max(11, round(w * 0.014)), min_size=10, max_lines=1, weight="regular", color=cred_col, alpha=max(0.01, cap_rev * 0.90), align="left") if cred_txt else None

        head_chrome_h = round(h * 0.022) if (is_paper_clip or is_dossier) else 0
        footer_h = 20 + (sp_lead.height + 4 if sp_lead else 0) + (sp_cap.height + 4 if sp_cap else 0) + (sp_cred.height + 3 if sp_cred else 0)
        base_tot_h = head_chrome_h + base_img_h + footer_h
        card_w = max(min_card_w if card_scale >= 0.98 else 120, round(base_w * card_scale))
        img_h = max(68, round(base_img_h * card_scale))
        head_h = round(head_chrome_h * card_scale)
        tot_h = max(90, round(base_tot_h * card_scale))

        x0 = max(safe_l + 6, min(safe_r - base_w - 6, round(w * float(widget.get("x", 0.45)))))
        y0 = max(content_top + round(h * 0.012), min(safe_b - base_tot_h - round(h * 0.014), round(h * float(widget.get("y", 0.40)))))
        anchor = widget.get("anchor_xy")
        if not anchor and isinstance(widget.get("anchor_norm"), (list, tuple)) and len(widget["anchor_norm"]) >= 2:
            anchor = (float(widget["anchor_norm"][0]) * w, float(widget["anchor_norm"][1]) * h)
        if card_scale < 0.99:
            drift_k = (1.0 - card_scale) / 0.34
            tgt_cx = float(anchor[0]) if anchor is not None else (x0 + base_w * 0.5)
            tgt_cy = float(anchor[1]) if anchor is not None else (y0 + base_tot_h * 0.5)
            cx_cur = (x0 + base_w * 0.5) * (1.0 - drift_k * 0.38) + tgt_cx * (drift_k * 0.38)
            cy_cur = (y0 + base_tot_h * 0.5) * (1.0 - drift_k * 0.38) + tgt_cy * (drift_k * 0.38)
            x0 = max(safe_l + 6, min(safe_r - card_w - 6, round(cx_cur - card_w * 0.5)))
            y0 = max(content_top + 6, min(safe_b - tot_h - 6, round(cy_cur - tot_h * 0.5)))

        is_tech_card = c_style in {"ca_congnghe", "ca_radarquet"}
        is_gold_card = c_style == "ca_vangkim"
        is_press_badge = card_style == "pc_bao" or t_style == "pc_bao"
        accent_rgb = (56, 189, 248) if is_tech_card else ((239, 68, 68) if is_press_badge else ((245, 158, 11) if (is_gold_card or is_dossier) else (255, 212, 0)))
        border_rgb = (56, 189, 248) if (is_tech_card or card_style == "lc_photo") else ((245, 158, 11) if (is_gold_card or is_paper_clip or is_dossier) else (241, 245, 249))

        # Geo-connected leader line for lc_photo (or explicit anchor) using single camera projection
        if anchor is not None and (card_style == "lc_photo" or not is_polaroid):
            ax, ay = float(anchor[0]), float(anchor[1])
            cx_edge = x0 + 6 if ax < x0 + card_w * 0.5 else x0 + card_w - 6
            cy_edge = y0 + tot_h * 0.45
            mid_x = 0.5 * (ax + cx_edge)
            pts_ldr = [(ax, ay), (mid_x, cy_edge), (cx_edge, cy_edge)] if card_style == "lc_photo" else [(ax, ay), (cx_edge, cy_edge)]
            draw.line(pts_ldr, fill=(255, 255, 255, round(155 * card_alpha)), width=max(2, round(w * 0.0036)))
            draw.line(pts_ldr, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], round(242 * card_alpha)), width=max(1, round(w * 0.0022)))
            draw.ellipse((ax - 9, ay - 9, ax + 9, ay + 9), fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], round(75 * card_alpha)))
            draw.ellipse((ax - 5, ay - 5, ax + 5, ay + 5), fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], round(248 * card_alpha)), outline=(255, 255, 255, round(245 * card_alpha)), width=2)

        halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(halo, "RGBA").rounded_rectangle(
            (max(safe_l, x0 - 12), max(safe_t, y0 - 10), min(safe_r, x0 + card_w + 12), min(safe_b, y0 + tot_h + 12)),
            radius=16, fill=(6, 11, 20, round(144 * card_alpha)),
        )
        layer.alpha_composite(halo.filter(ImageFilter.GaussianBlur(9)))

        photo = photos.get(str(widget.get("photo_id") or ""))
        glb_preview_id = str(widget.get("glb_preview_asset_id") or "").strip()
        if glb_preview_id and bool(widget.get("white_bg_diagram_detected", False)) and not is_paper_clip:
            # Render crisp 3D .GLB preview on frosted dark matte instead of pasting harsh white diagrams
            from .mapeffect_engine.moving_objects_3d import resolve_3d_object_sprite
            spr_sz = max(96, min(card_w - 8, img_h - 4) * 2)
            spr_3d = resolve_3d_object_sprite(
                glb_preview_id,
                heading_deg=(t_shot * 42.0) % 360.0,
                tilt_deg=28.0,
                size_px=spr_sz,
                model_path=str(widget.get("glb_preview_model_path") or "") or None,
            )
            matte_w, matte_h = max(40, card_w - 4), max(40, img_h - 4)
            photo = Image.new("RGB", (matte_w, matte_h), (11, 18, 32))
            spr_fit = spr_3d.copy()
            spr_fit.thumbnail((max(32, matte_w - 12), max(32, matte_h - 12)), Image.Resampling.LANCZOS)
            p_rgba = photo.convert("RGBA")
            p_rgba.alpha_composite(spr_fit, ((matte_w - spr_fit.width) // 2, (matte_h - spr_fit.height) // 2))
            photo = p_rgba.convert("RGB")
        t_kb = min(1.0, max(0.0, (t_shot - w0) / max(0.18, w1 - w0)))

        if is_paper_clip:
            # baotn / baonb / pc_bao: 2x HiDPI torn-edge newspaper clipping with masthead + yellow highlighter
            card_hi = Image.new("RGBA", (card_w * 2, tot_h * 2), (0, 0, 0, 0))
            dh = ImageDraw.Draw(card_hi, "RGBA")
            cw2, ch2 = card_w * 2, tot_h * 2
            paper_col = (246, 240, 224, round(250 * card_alpha))
            pts_poly: list[tuple[float, float]] = []
            teeth = max(12, cw2 // 28)
            for ti in range(teeth + 1):
                px_t = cw2 * (ti / float(teeth))
                py_t = 4.0 + (6.0 if ti % 2 == 1 else 0.0)
                pts_poly.append((px_t, py_t))
            for ti in range(teeth, -1, -1):
                px_b = cw2 * (ti / float(teeth))
                py_b = ch2 - 4.0 - (6.0 if ti % 2 == 1 else 0.0)
                pts_poly.append((px_b, py_b))
            dh.polygon(pts_poly, fill=paper_col, outline=(203, 193, 172, round(240 * card_alpha)))
            mast_h2 = max(32, head_h * 2)
            dh.rectangle((0, 8, cw2, mast_h2), fill=(15, 23, 42, round(245 * card_alpha)))
            dh.rectangle((0, mast_h2 - 4, cw2, mast_h2 + 2), fill=(220, 38, 38, round(245 * card_alpha)) if is_press_badge else (245, 158, 11, round(245 * card_alpha)))
            mast_txt = (src_lbl or ("BÁO CHÍ · ĐỐI NGOẠI" if is_press_badge else "TIN BÁO CHÍ")).upper()
            if date_lbl:
                mast_txt = f"{mast_txt} · {date_lbl}"
            fnt_mast = get_font(max(18, round(w * 0.0145) * 2), "extrabold")
            dh.text((22, 16), mast_txt[:36], font=fnt_mast, fill=(250, 204, 21, round(252 * card_alpha)))
            if card_style in {"baonb", "pc_bao"} and lead_txt:
                hl_u = smoothstep((t_shot - w0) / 0.28)
                hl_y0 = mast_h2 + img_h * 2 + 12
                hl_w = max(24, round((cw2 - 44) * hl_u))
                dh.rounded_rectangle((22, hl_y0, 22 + hl_w, min(ch2 - 14, hl_y0 + 36)), radius=6, fill=(250, 204, 21, round(155 * card_alpha)))
            card_lo = card_hi.resize((card_w, tot_h), Image.Resampling.LANCZOS)
            layer.alpha_composite(card_lo, (x0, y0))
            if photo is not None and card_scale >= 0.65:
                _draw_shadowed_photo_card(layer, photo, (x0 + 8, y0 + head_h + 4, x0 + card_w - 8, y0 + head_h + img_h), radius=6, border_px=1, ken_burns_t=t_kb, alpha=card_alpha, matte_rgb=(235, 228, 210))

        elif is_dossier:
            # ls_hoso / ls_anh: 2x HiDPI archival dossier tab or sepia timeline photo card
            card_hi = Image.new("RGBA", (card_w * 2, tot_h * 2), (0, 0, 0, 0))
            dh = ImageDraw.Draw(card_hi, "RGBA")
            cw2, ch2 = card_w * 2, tot_h * 2
            tab_h2 = max(34, head_h * 2)
            bg_dos = (29, 25, 20, round(242 * card_alpha)) if is_sepia_hist else (24, 30, 42, round(244 * card_alpha))
            rim_dos = (217, 169, 92, round(235 * card_alpha)) if is_sepia_hist else (245, 158, 11, round(235 * card_alpha))
            if card_style == "ls_hoso":
                dh.rounded_rectangle((4, 4, round(cw2 * 0.56), tab_h2 + 14), radius=14, fill=(46, 38, 28, round(248 * card_alpha)), outline=rim_dos, width=3)
                dh.rounded_rectangle((4, tab_h2 - 2, cw2 - 4, ch2 - 4), radius=18, fill=bg_dos, outline=rim_dos, width=3)
                tab_txt = (src_lbl or "HỒ SƠ LƯU TRỮ").upper()
                fnt_tab = get_font(max(18, round(w * 0.0135) * 2), "extrabold")
                dh.text((22, 12), tab_txt[:22], font=fnt_tab, fill=(250, 204, 21, round(252 * card_alpha)))
                if date_lbl:
                    dh.rounded_rectangle((cw2 - 190, tab_h2 + 8, cw2 - 20, tab_h2 + 46), radius=8, outline=(239, 68, 68, round(225 * card_alpha)), width=3)
                    dh.text((cw2 - 178, tab_h2 + 14), date_lbl[:12], font=fnt_tab, fill=(239, 68, 68, round(235 * card_alpha)))
            else:
                dh.rounded_rectangle((4, 4, cw2 - 4, ch2 - 4), radius=18, fill=bg_dos, outline=rim_dos, width=3)
                rail_x = 24
                dh.line([(rail_x, 28), (rail_x, ch2 - 28)], fill=(245, 158, 11, round(200 * card_alpha)), width=4)
                dh.ellipse((rail_x - 10, tab_h2 + 12, rail_x + 10, tab_h2 + 32), fill=(250, 204, 21, round(250 * card_alpha)), outline=(255, 255, 255, round(220 * card_alpha)), width=2)
                fnt_hist = get_font(max(17, round(w * 0.0135) * 2), "extrabold")
                dh.text((rail_x + 22, 14), (date_lbl or src_lbl or "TƯ LIỆU LỊCH SỬ").upper()[:28], font=fnt_hist, fill=(250, 204, 21, round(248 * card_alpha)))
            layer.alpha_composite(card_hi.resize((card_w, tot_h), Image.Resampling.LANCZOS), (x0, y0))
            if photo is not None and card_scale >= 0.65:
                ph_use = photo
                if is_sepia_hist:
                    sep = ImageOps.colorize(photo.convert("L"), black="#24190F", white="#F2DEC0").convert("RGB")
                    ph_use = Image.blend(photo.convert("RGB"), sep, 0.55)
                x_pad_d = 18 if is_sepia_hist else 8
                _draw_shadowed_photo_card(layer, ph_use, (x0 + x_pad_d, y0 + head_h + 4, x0 + card_w - 8, y0 + head_h + img_h), radius=8, border_px=1, ken_burns_t=t_kb, alpha=card_alpha, matte_rgb=(28, 24, 18))

        elif is_polaroid:
            # hl_framephoto / hl_stackphoto: 2x HiDPI tilted Polaroid / stacked document card (2-4 deg) + top metallic clip
            raw_tilt = float(widget.get("tilt_deg") if widget.get("tilt_deg") is not None else (-3.0 if card_style == "hl_framephoto" else 2.8))
            sgn = -1.0 if raw_tilt < 0 else 1.0
            tilt_deg = sgn * max(2.0, min(4.0, abs(raw_tilt)))
            pol_card = Image.new("RGBA", (card_w, tot_h), (0, 0, 0, 0))
            chrome_hi = Image.new("RGBA", (card_w * 2, tot_h * 2), (0, 0, 0, 0))
            dc = ImageDraw.Draw(chrome_hi, "RGBA")
            dc.rounded_rectangle((0, 0, card_w * 2 - 1, tot_h * 2 - 1), radius=20, fill=(248, 250, 252, round(248 * card_alpha)), outline=(203, 213, 225, round(245 * card_alpha)), width=4)
            pol_card.alpha_composite(chrome_hi.resize((card_w, tot_h), Image.Resampling.LANCZOS), (0, 0))
            if photo is not None and card_scale >= 0.65:
                p_slot_w, p_slot_h = max(36, card_w - 16), max(36, img_h - 8)
                p_fit, _ = fit_raster_no_upscale(photo, p_slot_w, p_slot_h, zoom_req=1.00 + 0.05 * _drift_curve(t_kb), drift=_drift_curve(t_kb), matte_rgb=(22, 30, 44))
                p_fit.putalpha(_round_card_mask(p_slot_w, p_slot_h, 6))
                pol_card.alpha_composite(p_fit, (8, 8))
            if card_style == "hl_stackphoto":
                # Frosted lower glass caption bar inside stacked frame
                bar_y0 = max(img_h - 4, 48)
                ImageDraw.Draw(pol_card, "RGBA").rounded_rectangle((6, bar_y0, card_w - 6, tot_h - 6), radius=8, fill=(11, 18, 32, round(220 * card_alpha)), outline=(56, 189, 248, round(185 * card_alpha)), width=1)
                if sp_lead is not None:
                    sp_lead = render_text_sprite(lead_txt, txt_box_w, start_size=max(14, round(w * 0.020)), min_size=12, max_lines=2, weight="extrabold", color=(250, 204, 21), alpha=max(0.01, card_alpha), align="left", shadow=True)
                if sp_cap is not None:
                    sp_cap = render_text_sprite(cap_txt, txt_box_w, start_size=max(12, round(w * 0.018)), min_size=11, max_lines=2, weight="bold", color=(248, 250, 252), alpha=max(0.01, card_alpha * 0.96), align="left", shadow=True)
            ty_p = img_h + 6
            for sp, sa in ((sp_lead, card_alpha), (sp_cap, max(card_alpha * 0.92, cap_rev)), (sp_cred, cap_rev)):
                if sp is not None and sa > 0.02 and ty_p + sp.height <= tot_h - 4:
                    pol_card.alpha_composite(sp, (14, ty_p))
                    ty_p += sp.height + 3
            if card_style == "hl_stackphoto":
                back_sheet = Image.new("RGBA", (card_w, tot_h), (226, 232, 240, round(215 * card_alpha)))
                back_rot = back_sheet.rotate(-tilt_deg * 0.85, resample=Image.Resampling.BICUBIC, expand=True)
                layer.alpha_composite(back_rot, (max(safe_l, x0 - 6), max(safe_t, y0 - 4)))
            pol_rot = pol_card.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
            px_p = max(safe_l + 4, min(safe_r - pol_rot.width - 4, round(x0 + (card_w - pol_rot.width) * 0.5)))
            py_p = max(content_top + 4, min(safe_b - pol_rot.height - 4, round(y0 + (tot_h - pol_rot.height) * 0.5)))
            layer.alpha_composite(pol_rot, (px_p, py_p))
            # 2x HiDPI metallic binder clip / pin centered on top edge
            clip_w, clip_h = max(24, round(card_w * 0.14)), max(22, round(card_w * 0.12))
            clip_hi = Image.new("RGBA", (clip_w * 2, clip_h * 2), (0, 0, 0, 0))
            dcl = ImageDraw.Draw(clip_hi, "RGBA")
            cw_h, ch_h = clip_w * 2, clip_h * 2
            dcl.rounded_rectangle((cw_h * 0.18, 6, cw_h * 0.82, ch_h - 4), radius=8, fill=(148, 163, 184, round(248 * card_alpha)), outline=(248, 250, 252, round(245 * card_alpha)), width=3)
            dcl.rounded_rectangle((cw_h * 0.30, 2, cw_h * 0.70, ch_h * 0.52), radius=10, outline=(226, 232, 240, round(240 * card_alpha)), width=3)
            dcl.ellipse((cw_h * 0.42, ch_h * 0.58, cw_h * 0.58, ch_h * 0.74), fill=(30, 41, 59, round(240 * card_alpha)))
            clip_lo = clip_hi.resize((clip_w, clip_h), Image.Resampling.LANCZOS)
            layer.alpha_composite(clip_lo, (round(px_p + pol_rot.width * 0.5 - clip_w * 0.5), max(safe_t, py_p - clip_h // 3)))
            clip_to_safe_rect(layer, safe_rect(canvas.size))
            canvas.alpha_composite(layer)
            return

        else:
            # editorial_glass_card / lc_photo / ca_congNghe / ca_vangKim: Frosted Glassmorphism + 2x LANCZOS chrome
            draw_frosted_glass_panel(
                canvas,
                layer,
                (x0, y0, x0 + card_w, y0 + tot_h),
                radius=12,
                blur_px=13.0,
                tint_rgba=(11, 18, 32, 192),
                border_rgba=(border_rgb[0], border_rgb[1], border_rgb[2], 235),
                border_w=max(2 if (is_tech_card or is_gold_card or card_style == "lc_photo") else 1, round(w * 0.0025)),
                alpha_mul=card_alpha,
            )
            if is_tech_card or is_gold_card or card_style == "lc_photo":
                tk = max(10, round(card_w * 0.08))
                t_col = (125, 211, 252, round(250 * card_alpha)) if (is_tech_card or card_style == "lc_photo") else (250, 204, 21, round(250 * card_alpha))
                for bx, by, dx_t, dy_t in ((x0 - 2, y0 - 2, 1, 1), (x0 + card_w + 2, y0 - 2, -1, 1), (x0 - 2, y0 + tot_h + 2, 1, -1), (x0 + card_w + 2, y0 + tot_h + 2, -1, -1)):
                    draw.line([(bx, by + dy_t * tk), (bx, by), (bx + dx_t * tk, by)], fill=t_col, width=3)
            if photo is not None and card_scale >= 0.65:
                _draw_shadowed_photo_card(layer, photo, (x0 + 2, y0 + 2, x0 + card_w - 2, y0 + img_h), radius=10, border_px=0, ken_burns_t=t_kb, alpha=card_alpha)

        arch_txt = str(widget.get("archive_label") or "").strip()
        if arch_txt and card_scale >= 0.80:
            f_ar = get_font(max(9, round(w * 0.0135)), "extrabold")
            tb_ar = draw.textbbox((0, 0), arch_txt, font=f_ar)
            ar_w = min(card_w - 16, (tb_ar[2] - tb_ar[0]) + 14)
            ar_h = (tb_ar[3] - tb_ar[1]) + 8
            ar_y = y0 + head_h + max(8, img_h - ar_h - 8)
            draw.rounded_rectangle((x0 + 8, ar_y, x0 + 8 + ar_w, ar_y + ar_h), radius=5, fill=(11, 18, 32, round(238 * card_alpha)), outline=(250, 204, 21, round(242 * card_alpha)), width=1)
            draw.text((x0 + 15 - tb_ar[0], ar_y + 4 - tb_ar[1]), arch_txt, font=f_ar, fill=(250, 204, 21, round(254 * card_alpha)))
        if entry_fx == "sabervao" and w0 <= t_shot <= w0 + 0.42:
            su = clamp01((t_shot - w0) / 0.42)
            s_a = round(235 * (1.0 - su) * card_alpha)
            if s_a > 6:
                seg_x = x0 + card_w * min(1.0, su * 1.4)
                draw.line([(x0, y0), (seg_x, y0)], fill=(125, 211, 252, s_a), width=4)
                draw.line([(x0 + card_w, y0 + tot_h), (x0 + card_w - card_w * min(1.0, su * 1.4), y0 + tot_h)], fill=(250, 204, 21, s_a), width=4)
        if card_scale >= 0.86:
            bar_h = max(10, footer_h - 14)
            ty_foot = y0 + head_h + img_h + 6
            draw.rounded_rectangle((x0 + 8, ty_foot, x0 + 13, ty_foot + bar_h), radius=2, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], round(248 * card_alpha)))
            ty = ty_foot
            for sp, sa in ((sp_lead, card_alpha), (sp_cap, max(card_alpha * 0.92, cap_rev)), (sp_cred, cap_rev)):
                if sp is not None and sa > 0.02 and ty + sp.height <= y0 + tot_h - 2:
                    layer.alpha_composite(sp, (x0 + 19, ty))
                    ty += sp.height + 4

    # 10b. Editorial Big Stat Callout -> Shared Split-Flap Counter Card (#0B1220 navy, 1px gold rim, #1B2436 tiles, #F59E0B digits)
    elif kind == "editorial_big_stat":
        anchor = widget.get("anchor_xy")
        if not anchor and isinstance(widget.get("anchor_norm"), (list, tuple)) and len(widget["anchor_norm"]) >= 2:
            anchor = (float(widget["anchor_norm"][0]) * w, float(widget["anchor_norm"][1]) * h)

        target_num = float(widget.get("number", 0.0))
        decs = max(0, int(widget.get("decimals", 0)))
        if bool(widget.get("instant", False)):
            cur_val = target_num
        else:
            shot_dur_s = max(1.5, float(widget.get("shot_dur_s", 5.0)))
            count_span = float(widget.get("count_up_frac", min(0.32, 0.35 / shot_dur_s)))
            cu = ease_out_cubic(min(1.0, max(0.0, t_shot - delay) / max(0.05, count_span)))
            cur_val = target_num * (0.28 + 0.72 * cu)
        num_str = _format_stat_number(
            cur_val,
            decimals=decs,
            decimal_sep=str(widget.get("decimal_sep") or ","),
            thousands_sep=str(widget.get("thousands_sep") or "."),
        )
        prefix_str = str(widget.get("prefix") or "").strip().upper()
        disp_num_str = f"{prefix_str} {num_str}".strip() if prefix_str else num_str
        unit_str = str(widget.get("unit") or "").strip().upper()
        cap_str = str(widget.get("caption") or "").strip().upper()
        top_title = cap_str or unit_str or "SỐ LIỆU TRỌNG TÂM"
        sub_line = unit_str if (cap_str and unit_str and unit_str not in cap_str) else ""
        acc_key = str(widget.get("accent") or "gold").lower()
        d_col = (245, 158, 11) if acc_key not in {"coral", "red", "red_bright", "alert"} else (249, 115, 22)

        draw_split_flap_counter_card(
            canvas,
            layer,
            draw,
            [{
                "label": top_title,
                "value": disp_num_str,
                **({"sublabel": sub_line} if sub_line else {}),
                "digit_color": d_col,
            }],
            content_top=content_top,
            t_shot=t_shot,
            delay=delay,
            rev=rev,
            x=float(widget.get("x", 0.08)) if widget.get("x") is not None else None,
            y=float(widget.get("y", 0.49)),
            width=float(widget.get("width", 0.48)),
            max_height=0.19,
            tile_scale=0.068,
            anchor_xy=(float(anchor[0]), float(anchor[1])) if anchor is not None else None,
            instant=bool(widget.get("instant", False)),
        )

    # 11. Data-Driven Scientific Mechanism Diagram Card (transparent over map upper/sides)
    elif kind == "science_mechanism_card":
        safe_cx = (safe_l + safe_r) * 0.5
        cw = min(safe_w - 16, max(240, round(w * float(widget.get("width", 0.72)))))
        ch = min(round(h * 0.26), max(145, round(h * float(widget.get("height", 0.235)))))
        cx0 = max(safe_l + 6, min(safe_r - cw - 6, round(safe_cx - cw * 0.5)))
        cy0 = max(content_top + round(h * 0.014), min(safe_b - ch - round(h * 0.018), round(h * float(widget.get("y", 0.43)))))
        pop_u = soft_pop((t_shot - delay) / 0.22, overshoot=1.04)
        cy0 = min(safe_b - ch - 8, cy0 + round((1.0 - pop_u) * 14))
        t_anim = min(max(delay, t_shot), 0.78)

        draw.rounded_rectangle((cx0 + 3, cy0 + 8, cx0 + cw + 3, cy0 + ch + 10), radius=16, fill=(0, 0, 0, round(135 * rev)))
        draw_frosted_glass_panel(
            canvas,
            layer,
            (cx0, cy0, cx0 + cw, cy0 + ch),
            radius=16,
            blur_px=13.0,
            tint_rgba=(10, 17, 30, 188),
            border_rgba=(56, 189, 248, 175),
            border_w=2,
            alpha_mul=rev,
        )

        mode = str(widget.get("mode") or "network_redundancy").lower()
        pad_x = round(cw * 0.04)
        top_cur = cy0 + round(ch * 0.05)
        title = str(widget.get("title") or "").strip().upper()
        if title:
            ts = render_text_sprite(title, cw - pad_x * 2, start_size=max(14, round(w * 0.023)), min_size=13, max_lines=1, weight="extrabold", color=PALETTE["gold"], alpha=rev, shadow=True)
            layer.alpha_composite(ts, (round(cx0 + (cw - ts.width) * 0.5), top_cur))
            top_cur += ts.height + 6

        caveat = str(widget.get("caveat") or "").strip()
        cav_h = 0
        cs = None
        if caveat:
            cs = render_text_sprite(caveat, cw - pad_x * 2, start_size=max(11, round(w * 0.016)), min_size=11, max_lines=1, weight="bold", color=(203, 213, 225), alpha=rev * 0.94)
            cav_h = cs.height + 10
            layer.alpha_composite(cs, (round(cx0 + (cw - cs.width) * 0.5), cy0 + ch - cav_h))

        gx0, gy0 = cx0 + pad_x, top_cur + 4
        gx1, gy1 = cx0 + cw - pad_x, cy0 + ch - cav_h - 8
        gw, gh = max(100, gx1 - gx0), max(80, gy1 - gy0)
        fnt_s = get_font(max(11, round(w * 0.0175)), "extrabold")
        a_byte = round(245 * rev)

        if mode == "network_redundancy":
            mid_x = gx0 + gw // 2
            draw.line([(mid_x, gy0 + 4), (mid_x, gy1 - 4)], fill=(255, 255, 255, round(55 * rev)), width=2)
            l_lbl = str(widget.get("left_label") or "MẠNG ĐA TUYẾN (ĐI VÒNG)")
            r_lbl = str(widget.get("right_label") or "MỘT TUYẾN DUY NHẤT")
            draw.text((gx0 + 6, gy0 + 2), l_lbl, font=fnt_s, fill=(52, 211, 153, a_byte))
            draw.text((mid_x + 12, gy0 + 2), r_lbl, font=fnt_s, fill=(255, 121, 107, a_byte))
            # Left multi-path reroute animation
            ln0 = (gx0 + gw * 0.08, gy0 + gh * 0.56)
            ln1 = (gx0 + gw * 0.42, gy0 + gh * 0.56)
            lmid_a = (gx0 + gw * 0.25, gy0 + gh * 0.34)
            lmid_b = (gx0 + gw * 0.25, gy0 + gh * 0.80)
            draw.line([ln0, lmid_a, ln1], fill=(239, 68, 68, round(155 * rev)), width=3)
            draw.line([ln0, lmid_b, ln1], fill=(34, 197, 94, a_byte), width=4)
            pu = (t_anim * 1.6) % 1.0
            px_d = ln0[0] + (lmid_b[0] - ln0[0]) * (pu * 2.0) if pu < 0.5 else lmid_b[0] + (ln1[0] - lmid_b[0]) * ((pu - 0.5) * 2.0)
            py_d = ln0[1] + (lmid_b[1] - ln0[1]) * (pu * 2.0) if pu < 0.5 else lmid_b[1] + (ln1[1] - lmid_b[1]) * ((pu - 0.5) * 2.0)
            draw.ellipse((px_d - 6, py_d - 6, px_d + 6, py_d + 6), fill=(255, 255, 255, a_byte))
            for pt in (ln0, lmid_b, ln1):
                draw.ellipse((pt[0] - 6, pt[1] - 6, pt[0] + 6, pt[1] + 6), fill=(248, 250, 252, a_byte))
            # Right single cable cut (or restored if widget.get("restored"))
            rn0 = (mid_x + gw * 0.08, gy0 + gh * 0.58)
            rn1 = (gx1 - gw * 0.06, gy0 + gh * 0.58)
            restored = bool(widget.get("restored", False))
            if restored:
                draw.line([rn0, rn1], fill=(56, 189, 248, a_byte), width=4)
                px_r = rn0[0] + (rn1[0] - rn0[0]) * pu
                draw.ellipse((px_r - 6, rn0[1] - 6, px_r + 6, rn0[1] + 6), fill=(255, 255, 255, a_byte))
            else:
                rmid = 0.5 * (rn0[0] + rn1[0])
                draw.line([rn0, (rmid - 12, rn0[1])], fill=(239, 68, 68, a_byte), width=4)
                draw.line([(rmid + 12, rn0[1]), rn1], fill=(148, 163, 184, round(180 * rev)), width=4)
                px_s = rn0[0] + (rmid - 18 - rn0[0]) * min(1.0, (t_anim * 1.4) % 1.0)
                draw.ellipse((px_s - 5, rn0[1] - 5, px_s + 5, rn0[1] + 5), fill=(251, 191, 36, a_byte))
                draw.line([(rmid - 7, rn0[1] - 9), (rmid + 7, rn0[1] + 9)], fill=(255, 89, 100, a_byte), width=4)
                draw.line([(rmid + 7, rn0[1] - 9), (rmid - 7, rn0[1] + 9)], fill=(255, 89, 100, a_byte), width=4)
            for pt in (rn0, rn1):
                draw.ellipse((pt[0] - 6, pt[1] - 6, pt[0] + 6, pt[1] + 6), fill=(248, 250, 252, a_byte))

        elif mode == "ice_albedo":
            mid_x = gx0 + gw // 2
            draw.line([(mid_x, gy0 + 6), (mid_x, gy1 - 6)], fill=(255, 255, 255, round(55 * rev)), width=2)
            # Clean bright ice left -> strong upward reflection
            col_w = max(80, gw // 2 - 20)
            l_hdr = render_text_sprite("BĂNG TRẮNG · PHẢN XẠ MẠNH", col_w, start_size=max(11, round(w * 0.0175)), min_size=11, max_lines=1, weight="extrabold", color=(186, 230, 253), alpha=rev, align="left")
            r_hdr = render_text_sprite("MUỘI THAN · HẤP THỤ NHIỆT", col_w, start_size=max(11, round(w * 0.0175)), min_size=11, max_lines=1, weight="extrabold", color=(251, 146, 60), alpha=rev, align="left")
            layer.alpha_composite(l_hdr, (gx0 + 8, gy0 + 2))
            layer.alpha_composite(r_hdr, (mid_x + 12, gy0 + 2))
            draw.rounded_rectangle((gx0 + 14, gy1 - 28, mid_x - 14, gy1 - 6), radius=6, fill=(224, 242, 254, a_byte))
            # Sooty dark ice right -> absorbed thermal rays
            draw.rounded_rectangle((mid_x + 14, gy1 - 28, gx1 - 14, gy1 - 6), radius=6, fill=(120, 128, 138, a_byte))
            for k in range(4):
                sx_d = mid_x + 28 + k * ((gw * 0.42) / 4.0)
                draw.ellipse((sx_d - 3, gy1 - 22, sx_d + 3, gy1 - 14), fill=(15, 23, 38, a_byte))
            ray_u = (t_anim * 1.4) % 1.0
            for lx_base, is_clean in ((gx0 + gw * 0.25, True), (mid_x + gw * 0.25, False)):
                in_p0 = (lx_base - 48, gy0 + 28)
                hit_p = (lx_base, gy1 - 30)
                draw.line([in_p0, hit_p], fill=(250, 204, 21, a_byte), width=4)
                if is_clean:
                    out_p = (lx_base + 54, gy0 + 26)
                    draw.line([hit_p, out_p], fill=(125, 211, 252, a_byte), width=5)
                else:
                    out_p = (lx_base + 24, gy0 + 62)
                    draw.line([hit_p, out_p], fill=(249, 115, 22, round(125 * rev)), width=2)
                    # Thermal absorption pulse dot into ice slab
                    py_ab = hit_p[1] + 12 * ray_u
                    draw.ellipse((lx_base - 6, py_ab - 6, lx_base + 6, py_ab + 6), fill=(239, 68, 68, a_byte))

        elif mode == "ionosphere_gps":
            # 3 GPS satellites top + curved ionosphere band + bent signal rays -> 70m receiver offset
            band_y0, band_y1 = gy0 + round(gh * 0.30), gy0 + round(gh * 0.56)
            draw.rectangle((gx0 + 6, band_y0, gx1 - 6, band_y1), fill=(56, 189, 248, round(58 * rev)), outline=(56, 189, 248, round(155 * rev)), width=2)
            draw.text((gx0 + 12, band_y0 + 4), "TẦNG ĐIỆN LY RỐI LOẠN", font=fnt_s, fill=(125, 211, 252, a_byte))
            rx_ref = (gx0 + gw * 0.42, gy1 - 14)
            rx_meas = (gx0 + gw * 0.64, gy1 - 14)
            shift_x = round(math.sin(t_anim * math.tau * 0.7) * 14)
            for k in range(3):
                sx = gx0 + gw * (0.20 + k * 0.30) + shift_x
                sy = gy0 + 14
                draw.rounded_rectangle((sx - 12, sy - 6, sx + 12, sy + 6), radius=3, fill=(245, 158, 11, a_byte))
                draw.rectangle((sx - 5, sy - 8, sx + 5, sy + 8), fill=(248, 250, 252, a_byte))
                bend_pt = (sx + gw * 0.08, 0.5 * (band_y0 + band_y1) + 4 * math.sin(t_anim * 6.0 + k))
                draw.line([(sx, sy + 8), bend_pt], fill=(56, 189, 248, a_byte), width=3)
                draw.line([bend_pt, rx_meas], fill=(251, 191, 36, a_byte), width=3)
            draw.ellipse((rx_ref[0] - 6, rx_ref[1] - 6, rx_ref[0] + 6, rx_ref[1] + 6), fill=(34, 197, 94, a_byte), outline=(255, 255, 255, a_byte), width=2)
            draw.ellipse((rx_meas[0] - 6, rx_meas[1] - 6, rx_meas[0] + 6, rx_meas[1] + 6), fill=(239, 68, 68, a_byte), outline=(255, 255, 255, a_byte), width=2)
            draw.line([rx_ref, rx_meas], fill=(250, 204, 21, a_byte), width=3)
            draw.text((rx_meas[0] + 12, rx_meas[1] - 12), "~70 M (PPP)", font=fnt_s, fill=(250, 204, 21, a_byte))

        elif mode == "leo_drag":
            # Thermosphere contour expansion + orbiting satellite + drag arrow + green->amber badge
            exp = smoothstep((t_anim - max(delay, 0.12)) / 0.30)
            arc_r = round(gh * (0.34 + 0.16 * exp))
            draw.arc((gx0 + 20, gy1 - arc_r, gx1 - 20, gy1 + arc_r), start=185, end=355, fill=(249, 115, 22, round(190 * rev)), width=4)
            draw.text((gx0 + 12, gy0 + 4), "KHÍ QUYỂN TRÊN CAO GIÃN NỞ (SCHEMATIC)", font=fnt_s, fill=(253, 186, 116, a_byte))
            sat_u = clamp01((t_anim - delay) / max(0.20, 0.78 - delay))
            sx = gx0 + gw * (0.28 + 0.34 * sat_u)
            sy = gy0 + gh * 0.45
            draw.rectangle((sx - 18, sy - 6, sx + 18, sy + 6), fill=(245, 158, 11, a_byte))
            draw.rectangle((sx - 7, sy - 10, sx + 7, sy + 10), fill=(248, 250, 252, a_byte))
            # Drag vector opposing motion (left arrow)
            draw.line([(sx - 24, sy), (sx - 86, sy)], fill=(239, 68, 68, a_byte), width=5)
            draw.polygon([(sx - 94, sy), (sx - 80, sy - 8), (sx - 80, sy + 8)], fill=(239, 68, 68, a_byte))
            draw.text((sx - 110, sy + 12), "DRAG +", font=fnt_s, fill=(255, 121, 107, a_byte))
            status_amber = t_anim >= min(0.66, delay + 0.22)
            st_col = (245, 158, 11, a_byte) if status_amber else (34, 197, 94, a_byte)
            st_txt = "ĐIỆN TỬ: CẢNH BÁO" if status_amber else "ĐIỆN TỬ: BÌNH THƯỜNG"
            sb = draw.textbbox((0, 0), st_txt, font=fnt_s)
            spad_x, spad_y = 14, 7
            sbw = min(gw - 16, (sb[2] - sb[0]) + spad_x * 2)
            sbh = (sb[3] - sb[1]) + spad_y * 2
            bx1 = gx1 - 8
            bx0 = max(gx0 + 8, bx1 - sbw)
            by0 = gy0 + 28
            draw.rounded_rectangle((bx0, by0, bx1, by0 + sbh), radius=8, fill=st_col)
            draw.text((bx0 + (bx1 - bx0 - (sb[2] - sb[0])) * 0.5 - sb[0], by0 + (sbh - (sb[3] - sb[1])) * 0.5 - sb[1]), st_txt, font=fnt_s, fill=(17, 24, 39, a_byte))

        elif mode == "power_grid_gic":
            # Borderless schematic transmission grid + GIC current pulses + G5 localized node warning
            nodes = [
                (gx0 + gw * 0.14, gy0 + gh * 0.34), (gx0 + gw * 0.38, gy0 + gh * 0.30),
                (gx0 + gw * 0.62, gy0 + gh * 0.36), (gx0 + gw * 0.86, gy0 + gh * 0.32),
                (gx0 + gw * 0.24, gy0 + gh * 0.72), (gx0 + gw * 0.52, gy0 + gh * 0.74),
                (gx0 + gw * 0.78, gy0 + gh * 0.70),
            ]
            edges = [(0, 1), (1, 2), (2, 3), (0, 4), (1, 5), (2, 6), (4, 5), (5, 6)]
            warn_nodes = {2, 6} if t_anim >= min(0.65, delay + 0.18) else set()
            for u, v in edges:
                ec = (245, 158, 11, a_byte) if (u in warn_nodes or v in warn_nodes) else (100, 116, 139, a_byte)
                draw.line([nodes[u], nodes[v]], fill=ec, width=4)
                pu = (t_anim * 1.8 + u * 0.17) % 1.0
                px = nodes[u][0] + (nodes[v][0] - nodes[u][0]) * pu
                py = nodes[u][1] + (nodes[v][1] - nodes[u][1]) * pu
                draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(254, 240, 138, a_byte))
            for idx, (nx, ny) in enumerate(nodes):
                nc = (239, 68, 68, a_byte) if idx in warn_nodes else (56, 189, 248, a_byte)
                draw.ellipse((nx - 9, ny - 9, nx + 9, ny + 9), fill=nc, outline=(255, 255, 255, a_byte), width=2)
            g5_txt = "CẤP G5 · CỤM QUÁ TẢI"
            gb = draw.textbbox((0, 0), g5_txt, font=fnt_s)
            gbw = min(gw - 16, (gb[2] - gb[0]) + 24)
            gbh = (gb[3] - gb[1]) + 12
            draw.rounded_rectangle((gx0 + 8, gy0 + 2, gx0 + 8 + gbw, gy0 + 2 + gbh), radius=7, fill=(239, 68, 68, round(220 * rev)))
            draw.text((gx0 + 8 + (gbw - (gb[2] - gb[0])) * 0.5 - gb[0], gy0 + 2 + (gbh - (gb[3] - gb[1])) * 0.5 - gb[1]), g5_txt, font=fnt_s, fill=(255, 255, 255, a_byte))
        def _draw_status_pill(px: float, py: float, max_w: float, txt: str, bg: tuple[int, int, int], fg: tuple[int, int, int], *, align_right: bool = False) -> None:
            bb = draw.textbbox((0, 0), txt, font=fnt_s)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            pw, ph = min(max_w, tw + 18), th + 10
            rx0 = (px - pw) if align_right else px
            draw.rounded_rectangle((rx0, py, rx0 + pw, py + ph), radius=7, fill=(bg[0], bg[1], bg[2], round(225 * rev)))
            draw.text((rx0 + (pw - tw) * 0.5 - bb[0], py + (ph - th) * 0.5 - bb[1]), txt, font=fnt_s, fill=(fg[0], fg[1], fg[2], a_byte))

        if False:
            pass
        elif mode == "basin_evaporation":
            ev = smoothstep((t_anim - (delay + 0.12)) / 0.85)
            drop = clamp01(ev)
            top0, bed_y = gy0 + gh * 0.25, gy0 + gh * 0.82
            ax0, ax1 = gx0 + gw * 0.03, gx0 + gw * 0.26
            dx0, dx1 = ax1 + 4, ax1 + 4 + max(16.0, gw * 0.08)
            mx0, mx1 = dx1 + 4, gx0 + gw * 0.96
            draw.rectangle((ax0, top0, ax1, bed_y), fill=(29, 78, 216, round(215 * rev)))
            draw.line([(ax0, top0), (ax1, top0)], fill=(125, 211, 252, a_byte), width=3)
            draw.text((ax0 + 6, top0 + 8), "ATLANTIC", font=fnt_s, fill=(241, 245, 249, a_byte))
            draw.polygon([(dx0, bed_y), (dx0 + 2, gy0 + gh * 0.16), (dx1 - 2, gy0 + gh * 0.16), (dx1, bed_y)], fill=(148, 163, 184, round(240 * rev)))
            draw.rectangle((dx0, gy0 + gh * 0.16, dx1, gy0 + gh * 0.22), fill=(239, 68, 68, round(235 * rev)))
            cur_y = top0 + (bed_y - top0) * (0.70 * drop)
            salt_h = max(8.0, gh * (0.06 + 0.10 * drop))
            draw.rectangle((mx0, bed_y - salt_h, mx1, bed_y), fill=(254, 243, 199, round((110 + 130 * drop) * rev)))
            if cur_y < bed_y - salt_h:
                draw.rectangle((mx0, cur_y, mx1, bed_y - salt_h), fill=(14, 116, 144, round(200 * rev)))
                draw.line([(mx0, cur_y), (mx1, cur_y)], fill=(56, 189, 248, a_byte), width=3)
            for sx in range(round(mx0 + 6), round(mx1 - 8), 16):
                draw.line([(sx, top0), (sx + 8, top0)], fill=(148, 163, 184, round(155 * rev)), width=2)
            for wi in range(3):
                wx = mx0 + (mx1 - mx0) * (0.20 + 0.28 * wi)
                phase = (t_anim * 0.9 + wi * 0.33) % 1.0
                wy0 = cur_y - 4 - phase * (cur_y - gy0 - gh * 0.12)
                wy1 = max(gy0 + gh * 0.10, wy0 - gh * 0.14)
                wa = round(230 * (1.0 - phase) * rev)
                draw.line([(wx, wy0), (wx, wy1)], fill=(251, 191, 36, wa), width=3)
                draw.polygon([(wx, wy1 - 6), (wx - 5, wy1 + 3), (wx + 5, wy1 + 3)], fill=(251, 191, 36, wa))
            _draw_status_pill(mx1 - 4, gy0 + 4, gw * 0.62, f"-{round(200 * drop)}M · MUỐI KHÔ" if drop > 0.25 else "BỐC HƠI > BÙ", (245, 158, 11), (15, 23, 42), align_right=True)
        elif mode == "rotational_inertia":
            shift_u = smoothstep((t_anim - (delay + 0.14)) / 0.80)
            omega = 1.0 - 0.38 * shift_u
            spin = t_anim * 2.5 * omega
            cx, cy = gx0 + gw * 0.26, gy0 + gh * 0.52
            rad = min(gw * 0.21, gh * 0.34)
            tilt = 0.38
            dx_ax, dy_ax = math.sin(tilt) * (rad * 1.28), -math.cos(tilt) * (rad * 1.28)
            draw.line([(cx - dx_ax, cy - dy_ax), (cx + dx_ax, cy + dy_ax)], fill=(125, 211, 252, round(185 * rev)), width=2)
            draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(30, 64, 175, round(225 * rev)), outline=(96, 165, 250, a_byte), width=3)
            mer_x = math.sin(spin) * rad * 0.85
            draw.arc((cx - abs(mer_x) - 3, cy - rad, cx + abs(mer_x) + 3, cy + rad), start=270 if mer_x >= 0 else 90, end=90 if mer_x >= 0 else 270, fill=(147, 197, 253, round(210 * rev)), width=2)
            wob = 5.0 * shift_u
            draw.ellipse((cx + dx_ax + wob - 4, cy + dy_ax - 4, cx + dx_ax + wob + 4, cy + dy_ax + 4), fill=(250, 204, 21, a_byte))
            mx, my = cx + rad * (0.85 + 0.38 * shift_u), cy - rad * 0.28
            draw.line([(cx + rad * 0.55, my), (mx, my)], fill=(251, 191, 36, a_byte), width=3)
            draw.polygon([(mx + 7, my), (mx - 3, my - 5), (mx - 3, my + 5)], fill=(251, 191, 36, a_byte))
            rx0, rx1 = gx0 + gw * 0.52, gx1 - 8
            rw, bar_h = rx1 - rx0, max(12.0, gh * 0.14)
            draw.text((rx0, gy0 + gh * 0.08), "I QUÁN TÍNH ↑", font=fnt_s, fill=(251, 191, 36, a_byte))
            draw.rounded_rectangle((rx0, gy0 + gh * 0.24, rx0 + rw * (0.45 + 0.48 * shift_u), gy0 + gh * 0.24 + bar_h), radius=6, fill=(245, 158, 11, round(225 * rev)))
            draw.text((rx0, gy0 + gh * 0.44), "ω TỐC ĐỘ QUAY ↓", font=fnt_s, fill=(125, 211, 252, a_byte))
            draw.rounded_rectangle((rx0, gy0 + gh * 0.60, rx0 + rw * omega, gy0 + gh * 0.60 + bar_h), radius=6, fill=(56, 189, 248, round(215 * rev)))
            _draw_status_pill(rx0, gy1 - max(24.0, gh * 0.18), rw, "+0.06 µs / NGÀY", (239, 68, 68), (255, 255, 255))
        elif mode == "radiation_belt_dip":
            dip_u = smoothstep((t_anim - (delay + 0.10)) / 0.78)
            pts_n, bx0, bx1 = 28, gx0 + 10, gx1 - 10
            base_y = gy1 - gh * 0.14
            earth_pts = [(bx0 + (bx1 - bx0) * (i / pts_n), base_y + (gh * 0.10) * (((i / pts_n) - 0.5) * 2.0) ** 2) for i in range(pts_n + 1)]
            draw.line(earth_pts, fill=(56, 189, 248, round(235 * rev)), width=4)
            for li, top_r in enumerate((0.20, 0.32, 0.44)):
                mag_pts = [
                    (
                        bx0 + (bx1 - bx0) * (i / pts_n),
                        gy0 + gh * top_r + (-math.sin(math.pi * (i / pts_n)) * gh * (0.28 - 0.05 * li)) * 0.35 + math.exp(-(((i / pts_n) - 0.52) / 0.14) ** 2) * gh * (0.36 - 0.04 * li) * dip_u,
                    )
                    for i in range(pts_n + 1)
                ]
                col = (249, 115, 22, round((220 - 30 * li) * rev)) if dip_u > 0.45 and li >= 1 else (34, 211, 238, round((210 - 30 * li) * rev))
                draw.line(mag_pts, fill=col, width=3 if li == 2 else 2)
            sat_u = 0.52 + 0.26 * math.sin(t_anim * 1.55)
            sx, sy = bx0 + (bx1 - bx0) * sat_u, gy0 + gh * 0.56
            draw.rectangle((sx - 18, sy - 4, sx - 6, sy + 4), fill=(59, 130, 246, a_byte))
            draw.rectangle((sx + 6, sy - 4, sx + 18, sy + 4), fill=(59, 130, 246, a_byte))
            draw.rectangle((sx - 6, sy - 6, sx + 6, sy + 6), fill=(226, 232, 240, a_byte))
            for pi in range(4):
                px = bx0 + (bx1 - bx0) * (0.44 + 0.05 * pi)
                pphase = (t_anim * 1.3 + pi * 0.25) % 1.0
                py = gy0 + gh * 0.14 + pphase * gh * 0.52
                draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(239, 68, 68, round(240 * (1.0 - pphase * 0.4) * rev)))
            if abs(sat_u - 0.52) < 0.16 and dip_u > 0.35:
                draw.line([(sx - 12, sy - 12), (sx + 12, sy + 12)], fill=(250, 204, 21, a_byte), width=2)
                draw.line([(sx - 12, sy + 12), (sx + 12, sy - 12)], fill=(250, 204, 21, a_byte), width=2)
            _draw_status_pill(gx0 + 8, gy0 + 4, gw - 16, "200 KM · NHIỄU BỨC XẠ", (239, 68, 68), (255, 255, 255))

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)


def _draw_timeline_nodes(
    layer: Image.Image,
    draw: ImageDraw.ImageDraw,
    nodes: list[dict[str, Any]],
    y_center: int,
    t_local: float,
    *,
    dark_canvas: bool = False,
) -> None:
    if not nodes:
        return
    w, h = layer.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(layer.size)
    n = min(4, len(nodes))
    x0 = safe_l + round(w * 0.07)
    x1 = safe_r - round(w * 0.07)
    span = max(120, x1 - x0)
    line_y = min(safe_b - round(h * 0.135), y_center)
    base_track = (248, 250, 252, 65) if dark_canvas else (15, 23, 38, 55)
    draw.line([(x0, line_y), (x1, line_y)], fill=base_track, width=max(3, round(w * 0.004)))
    track_col = (245, 166, 35, 225) if dark_canvas else (30, 41, 59, 235)
    prog_u = ease_out_cubic(min(1.0, max(0.0, t_local) / 0.34))
    draw.line([(x0, line_y), (round(x0 + span * prog_u), line_y)], fill=track_col, width=max(4, round(w * 0.005)))

    node_r = max(10, round(w * 0.013))
    col_w = round(span / max(1, n - 1) * 0.85) if n > 1 else round(w * 0.4)
    title_col = PALETTE["white"]
    sub_col = (203, 213, 225)
    outline_c = (248, 250, 252, 240) if dark_canvas else (17, 24, 39, 245)

    for idx, node in enumerate(nodes[:n]):
        nx = round(x0 + (span * idx / max(1, n - 1))) if n > 1 else round((safe_l + safe_r) * 0.5)
        n_start = 0.04 + idx * 0.11
        npop = soft_pop((t_local - n_start) / 0.06, overshoot=1.12)
        card_rev = smoothstep((t_local - n_start) / 0.05)
        if npop <= 0.02 or card_rev <= 0.02:
            continue
        ncol = resolve_color(node.get("color"), PALETTE["red_bright"] if idx == 0 else PALETTE["amber"])
        rr = round(node_r * npop)
        draw.ellipse((nx - rr, line_y - rr, nx + rr, line_y + rr), fill=(ncol[0], ncol[1], ncol[2], 250), outline=outline_c, width=3)
        t_txt = str(node.get("title") or "").upper()
        s_txt = str(node.get("subtitle") or "")
        card_w = min(round(span / max(1, n - 1) * 0.92), round(w * 0.25)) if n > 1 else round(w * 0.40)
        card_w = max(96, card_w)
        txt_max_w = max(72, card_w - 14)
        ts = render_text_sprite(t_txt, txt_max_w, start_size=round(w * 0.019), min_size=11, max_lines=1, weight="extrabold", color=title_col, alpha=card_rev, shadow=True) if t_txt else None
        ss = render_text_sprite(s_txt, txt_max_w, start_size=round(w * 0.015), min_size=10, max_lines=2, weight="regular", color=sub_col, alpha=card_rev, shadow=True) if s_txt else None
        txt_h = (ts.height if ts is not None else 0) + ((3 + ss.height) if ss is not None else 0)
        card_top = line_y + node_r + round(h * 0.010)
        card_h = min(max(44, safe_b - card_top - round(h * 0.010)), max(round(h * 0.072), txt_h + 14))
        cx0 = max(safe_l + 4, min(safe_r - card_w - 4, round(nx - card_w * 0.5)))
        draw.rounded_rectangle(
            (cx0, card_top, cx0 + card_w, min(safe_b - round(h * 0.010), card_top + card_h)),
            radius=10,
            fill=(12, 19, 34, round(240 * card_rev)) if dark_canvas else (20, 30, 48, round(242 * card_rev)),
            outline=(ncol[0], ncol[1], ncol[2], round(235 * card_rev)),
            width=2,
        )
        ty_cur = card_top + max(8, (card_h - txt_h) // 2)
        if ts is not None:
            layer.alpha_composite(ts, (round(cx0 + (card_w - ts.width) * 0.5), ty_cur))
            ty_cur += ts.height + 4
        if ss is not None:
            layer.alpha_composite(ss, (round(cx0 + (card_w - ss.width) * 0.5), ty_cur))


def radial_zoom_blur_transition(prev_frame: Image.Image, next_frame: Image.Image, t: float) -> Image.Image:
    """Apply signature @editornhieuchuyen radial zoom-blur punch between scenes."""
    u = clamp01(t)
    w, h = prev_frame.size
    env = math.sin(math.pi * u) ** 1.1
    base = Image.blend(prev_frame.convert("RGB"), next_frame.convert("RGB"), quintic_in_out(u))
    if env <= 0.04:
        return base
    arr_acc = np.asarray(base, dtype=np.float32) * 0.42
    weights = (0.24, 0.20, 0.14)
    scales = (1.0 + 0.035 * env, 1.0 + 0.075 * env, 1.0 + 0.12 * env)
    for weight, sc in zip(weights, scales):
        zw, zh = max(2, round(w * sc)), max(2, round(h * sc))
        dx, dy = (zw - w) // 2, (zh - h) // 2
        zoomed = base.resize((zw, zh), Image.Resampling.BILINEAR).crop((dx, dy, dx + w, dy + h))
        arr_acc += np.asarray(zoomed, dtype=np.float32) * weight
    return Image.fromarray(np.clip(arr_acc, 0.0, 255.0).astype(np.uint8))


def _scale_crop_center(arr: np.ndarray, scale: float) -> np.ndarray:
    h, w = arr.shape[:2]
    if abs(scale - 1.0) < 1e-3:
        return arr
    if scale > 1.0:
        zw, zh = max(2, round(w * scale)), max(2, round(h * scale))
        dx, dy = (zw - w) // 2, (zh - h) // 2
        up = cv2.resize(arr, (zw, zh), interpolation=cv2.INTER_LINEAR)
        return up[dy:dy + h, dx:dx + w]
    zw, zh = max(2, round(w * scale)), max(2, round(h * scale))
    down = cv2.resize(arr, (zw, zh), interpolation=cv2.INTER_AREA)
    pad_l = (w - zw) // 2
    pad_t = (h - zh) // 2
    out = np.zeros_like(arr)
    # Soft zoom-in fill from clamped borders + centered next frame
    bg = cv2.GaussianBlur(arr, (0, 0), sigmaX=max(4.0, w * 0.015))
    out[:] = bg
    out[pad_t:pad_t + zh, pad_l:pad_l + zw] = down
    return out


def apply_shot_transition(
    kind: str,
    prev_frame: Image.Image,
    next_frame: Image.Image,
    t: float,
    *,
    direction: tuple[float, float] = (1.0, 0.0),
) -> Image.Image:
    """Render one of the 5 contextual V23.4 transitions (globe_arc, whip_pan_blur, speed_ramp_zoom, split_compare_wipe, beacon_match_cut)."""
    k = str(kind or "radial_zoom_blur").strip().lower()
    u = clamp01(t)
    w, h = prev_frame.size
    prev_rgb = prev_frame.convert("RGB")
    next_rgb = next_frame.convert("RGB")

    if k in {"none", "hard_cut"}:
        return next_rgb if u >= 0.5 else prev_rgb
    if k == "radial_zoom_blur":
        return radial_zoom_blur_transition(prev_rgb, next_rgb, u)

    p_arr = np.asarray(prev_rgb, dtype=np.float32)
    n_arr = np.asarray(next_rgb, dtype=np.float32)
    e = ease_in_out_cubic(u)
    env = math.sin(math.pi * u) ** 1.15

    if k == "speed_ramp_zoom":
        # Push outgoing frame cleanly without shrinking incoming shot below 1.0 (zero zoom-replay)
        p_z = _scale_crop_center(p_arr, 1.0 + 0.06 * e)
        n_z = n_arr
        mix = p_z * (1.0 - e) + n_z * e
        return Image.fromarray(np.clip(mix, 0.0, 255.0).astype(np.uint8))

    if k == "whip_pan_blur":
        dx, dy = float(direction[0]), float(direction[1])
        d_mag = max(1e-6, math.hypot(dx, dy))
        ux, uy = dx / d_mag, dy / d_mag
        shift_px = round(max(w, h) * 0.22)
        sx_prev = -round(ux * shift_px * e)
        sy_prev = -round(uy * shift_px * e)
        sx_next = round(ux * shift_px * (1.0 - e))
        sy_next = round(uy * shift_px * (1.0 - e))
        M_prev = np.float32([[1.0, 0.0, sx_prev], [0.0, 1.0, sy_prev]])
        M_next = np.float32([[1.0, 0.0, sx_next], [0.0, 1.0, sy_next]])
        wp = cv2.warpAffine(p_arr, M_prev, (w, h), borderMode=cv2.BORDER_REPLICATE)
        wn = cv2.warpAffine(n_arr, M_next, (w, h), borderMode=cv2.BORDER_REPLICATE)
        mix = wp * (1.0 - e) + wn * e
        k_len = max(3, int(round(env * max(9.0, w * 0.028))) | 1)
        if k_len >= 5:
            ker = np.zeros((k_len, k_len), dtype=np.float32)
            mid = k_len // 2
            for i in range(k_len):
                off = i - mid
                kx = max(0, min(k_len - 1, round(mid + off * ux)))
                ky = max(0, min(k_len - 1, round(mid + off * uy)))
                ker[ky, kx] += 1.0
            ker /= max(1.0, float(ker.sum()))
            mix = cv2.filter2D(mix, -1, ker, borderType=cv2.BORDER_REPLICATE)
        return Image.fromarray(np.clip(mix, 0.0, 255.0).astype(np.uint8))

    if k == "split_compare_wipe":
        split_x = max(0, min(w, round(w * e)))
        out = p_arr.copy()
        if split_x > 0:
            out[:, :split_x] = n_arr[:, :split_x]
        bar_col = np.array([255.0, 212.0, 0.0], dtype=np.float32)
        glow_col = np.array([56.0, 189.0, 248.0], dtype=np.float32)
        gw = max(6, round(w * 0.012))
        x_a, x_b = max(0, split_x - gw), min(w, split_x + gw)
        if x_b > x_a:
            xs = np.arange(x_a, x_b, dtype=np.float32)[None, :, None]
            d = np.abs(xs - float(split_x)) / max(1.0, float(gw))
            ga = (np.clip(1.0 - d, 0.0, 1.0) ** 1.6) * (0.65 * env)
            out[:, x_a:x_b] = out[:, x_a:x_b] * (1.0 - ga) + glow_col[None, None, :] * ga
        core_w = max(2, round(w * 0.0028))
        ca, cb = max(0, split_x - core_w), min(w, split_x + core_w)
        if cb > ca:
            out[:, ca:cb] = bar_col[None, None, :]
        return Image.fromarray(np.clip(out, 0.0, 255.0).astype(np.uint8))

    if k == "beacon_match_cut":
        mix = p_arr * (1.0 - e) + n_arr * e
        out_im = Image.fromarray(np.clip(mix, 0.0, 255.0).astype(np.uint8)).convert("RGBA")
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov, "RGBA")
        bx, by = round(w * 0.50), round(h * 0.46)
        r_ring = max(18, round(w * (0.045 + 0.14 * e)))
        alpha_r = round(230 * env)
        if alpha_r > 4:
            od.ellipse((bx - r_ring, by - r_ring, bx + r_ring, by + r_ring), outline=(255, 212, 0, alpha_r), width=max(3, round(w * 0.004)))
            r_in = max(8, round(w * (0.025 + 0.04 * (1.0 - u))))
            od.ellipse((bx - r_in, by - r_in, bx + r_in, by + r_in), outline=(56, 189, 248, round(alpha_r * 0.9)), width=2)
            od.ellipse((bx - 6, by - 6, bx + 6, by + 6), fill=(255, 255, 255, alpha_r))
        out_im.alpha_composite(ov)
        return out_im.convert("RGB")

    # globe_arc: Crisp Great-Circle spherical arc cross-dissolve preserving high-zoom tile sharpness
    e_sharp = smoothstep(min(1.0, u * 1.15))
    p_z = _scale_crop_center(p_arr, 1.0 + 0.05 * env)
    n_z = n_arr
    mix = p_z * (1.0 - e_sharp) + n_z * e_sharp
    return Image.fromarray(np.clip(mix, 0.0, 255.0).astype(np.uint8))
