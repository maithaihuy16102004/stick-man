"""Reusable 2D actor and information graphics over rendered 3D frames."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import numpy as np

from .curious_earth_tokens import hex_to_rgb, rgb, soft_pop_scale
from .quality_profiles import resolve_quality_profile
from .editorial_overlays_v18 import (
    canal_lock_diagram,
    documentary_photo_callout,
    editorial_stat_hero,
    equal_area_comparison,
    map_tape_label,
    ocean_depth_profile,
    orbital_altitude_diagram,
    river_confluence_diagram,
    scientific_flow_field,
    strait_width_caliper,
    tectonic_divergence,
    timezone_calendar_gag,
)


def smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def back(t: float, overshoot: float = 1.70158) -> float:
    t = max(0.0, min(1.0, float(t))) - 1.0
    return 1.0 + (overshoot + 1.0) * (t ** 3) + overshoot * (t ** 2)


def spring(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return 1.0 - math.exp(-6.5 * t) * math.cos(2.0 * math.pi * 1.65 * t)


def motion_ease(t: float, name: str, overshoot: float = 1.70158) -> float:
    t = max(0.0, min(1.0, float(t)))
    key = str(name or "smoothstep").strip()
    lowered = key.lower()
    if lowered == "linear":
        return t
    if lowered == "ease_out":
        return 1.0 - (1.0 - t) ** 3
    if lowered in {"easeinoutcubic", "ease_in_out_cubic", "cubic"}:
        return ease_in_out_cubic(t)
    if lowered in {"easeoutback", "ease_out_back", "back"}:
        return back(t, overshoot)
    if lowered in {"soft_pop", "softpop"}:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        return (soft_pop_scale(t) - 0.15) / 0.85
    if lowered == "spring":
        return spring(t)
    return smooth(t)


_VIGNETTE_CACHE: dict[tuple[int, int, float], Image.Image] = {}
_DOF_MASK_CACHE: dict[tuple[int, int, float], Image.Image] = {}
_NOIR_SCRIM_CACHE: dict[int, np.ndarray] = {}
_SPECULAR_DIAG_CACHE: dict[tuple[int, int], np.ndarray] = {}

_U8_F32 = np.arange(256, dtype=np.float32)
_SAT_ADD8_U8 = np.minimum(np.arange(256, dtype=np.uint16) + 8, 255).astype(np.uint8)
_SAT_ADD10_U8 = np.minimum(np.arange(256, dtype=np.uint16) + 10, 255).astype(np.uint8)
_LUM_R_LUT = np.float32(0.2126) * _U8_F32
_LUM_G_LUT = np.float32(0.7152) * _U8_F32
_LUM_B_LUT = np.float32(0.0722) * _U8_F32
_ALPHA_IDENTITY_LUT = list(range(256))

_NOIR_OCEAN_R_LUT = np.clip((_U8_F32 - 26.0) * 1.18 + 24.0, 0.0, 255.0) * np.float32(0.74)
_NOIR_OCEAN_G_LUT = np.clip((_U8_F32 - 26.0) * 1.18 + 26.0, 0.0, 255.0) * np.float32(0.88)
_NOIR_OCEAN_B_LUT = np.clip((_U8_F32 - 26.0) * 1.18 + 30.0, 0.0, 255.0) * np.float32(1.04)
_NOIR_LAND_R_LUT = _U8_F32 * np.float32(1.10)
_NOIR_LAND_G_LUT = _U8_F32 * np.float32(1.02)
_NOIR_LAND_B_LUT = _U8_F32 * np.float32(0.86)

_CE_OCEAN_POINT_TABLE = (
    np.clip(_U8_F32 * 0.96 + 8.0, 0.0, 255.0).astype(np.uint8).tolist()
    + np.clip(_U8_F32 * 1.10 + 14.0, 0.0, 255.0).astype(np.uint8).tolist()
    + np.clip(_U8_F32 * 1.15 + 18.0, 0.0, 255.0).astype(np.uint8).tolist()
    + _ALPHA_IDENTITY_LUT
)
_CE_LAND_POINT_TABLE = (
    np.clip(_U8_F32 * 1.07 + 6.0, 0.0, 255.0).astype(np.uint8).tolist()
    + np.clip(_U8_F32 * 1.08 + 7.0, 0.0, 255.0).astype(np.uint8).tolist()
    + np.clip(_U8_F32 * 0.96 + 2.0, 0.0, 255.0).astype(np.uint8).tolist()
    + _ALPHA_IDENTITY_LUT
)


def apply_map_depth_grade(
    canvas: Image.Image,
    map_visuals: dict[str, Any] | None,
    *,
    progress: float = 0.0,
    frame_idx: int = 0,
    fps: int = 60,
) -> Image.Image:
    """Enhance relief micro-contrast, outer-edge DOF, specular sweep, bokeh particles, and vignette."""
    if not map_visuals:
        return canvas
    canvas = canvas if canvas.mode == "RGBA" else canvas.convert("RGBA")
    w, h = canvas.size
    grade = str(map_visuals.get("cinematic_grade") or "").strip().lower()
    if grade == "noir_documentary" and w >= 16 and h >= 16:
        arr = np.array(canvas, dtype=np.uint8, copy=True)
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        lum = np.add(_LUM_R_LUT[r], _LUM_G_LUT[g])
        lum += _LUM_B_LUT[b]
        # Deepen oceanic blues & sculpt bathymetry contrast while lending warm relief separation to land.
        is_ocean = (b > _SAT_ADD10_U8[r]) & (lum < 150.0)
        scrim = _NOIR_SCRIM_CACHE.get(h)
        if scrim is None:
            if len(_NOIR_SCRIM_CACHE) >= 16:
                _NOIR_SCRIM_CACHE.clear()
            yy_norm = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
            scrim = 1.0 - 0.22 * np.clip((0.24 - yy_norm) / 0.24, 0.0, 1.0) - 0.18 * np.clip((yy_norm - 0.74) / 0.26, 0.0, 1.0)
            _NOIR_SCRIM_CACHE[h] = scrim
        arr[..., 0] = np.clip(np.where(is_ocean, _NOIR_OCEAN_R_LUT[r], _NOIR_LAND_R_LUT[r]) * scrim, 0.0, 255.0).astype(np.uint8)
        arr[..., 1] = np.clip(np.where(is_ocean, _NOIR_OCEAN_G_LUT[g], _NOIR_LAND_G_LUT[g]) * scrim, 0.0, 255.0).astype(np.uint8)
        arr[..., 2] = np.clip(np.where(is_ocean, _NOIR_OCEAN_B_LUT[b], _NOIR_LAND_B_LUT[b]) * scrim, 0.0, 255.0).astype(np.uint8)
        canvas = Image.fromarray(arr)
    elif grade == "curious_earth" and w >= 16 and h >= 16:
        ocean_img = canvas.point(_CE_OCEAN_POINT_TABLE)
        land_img = canvas.point(_CE_LAND_POINT_TABLE)
        arr = np.asarray(canvas)
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        lum = np.add(_LUM_R_LUT[r], _LUM_G_LUT[g])
        lum += _LUM_B_LUT[b]
        # Curious Earth: bright sunny sky-azure oceans (#1769AA -> #35B8E5) and warm sunlit lands
        is_ocean = (b > _SAT_ADD8_U8[r]) & (lum < 175.0)
        ocean_mask = Image.fromarray(is_ocean.astype(np.uint8, copy=False) * np.uint8(255))
        canvas = Image.composite(ocean_img, land_img, ocean_mask)

    relief = float(map_visuals.get("relief_contrast", 1.0))
    if abs(relief - 1.0) > 1e-3:
        rgb = ImageEnhance.Contrast(canvas.convert("RGB")).enhance(max(0.8, min(1.35, relief))).convert("RGBA")
        rgb.putalpha(canvas.getchannel("A"))
        canvas = rgb

    edge_dof = max(0.0, min(6.0, float(map_visuals.get("edge_dof_blur", 0.0))))
    if edge_dof > 0.2 and w >= 16 and h >= 16:
        dof_key = (w, h, round(edge_dof, 2))
        mask_img = _DOF_MASK_CACHE.get(dof_key)
        if mask_img is None:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            nx = (xx - w * 0.5) / max(1.0, w * 0.52)
            ny = (yy - h * 0.5) / max(1.0, h * 0.52)
            dist = np.clip(np.sqrt(nx * nx + ny * ny), 0.0, 1.5)
            falloff = np.clip((dist - 0.52) / 0.72, 0.0, 1.0) ** 1.6
            strength = min(0.75, 0.16 * edge_dof)
            mask_arr = np.round(falloff * 255.0 * strength).astype(np.uint8)
            mask_img = Image.fromarray(mask_arr)
            _DOF_MASK_CACHE[dof_key] = mask_img
        blur_r = max(1.0, edge_dof * max(0.5, w / 1080.0))
        hw, hh = max(16, w // 2), max(16, h // 2)
        blurred = (
            canvas.resize((hw, hh), Image.Resampling.BILINEAR)
            .filter(ImageFilter.GaussianBlur(radius=max(0.8, blur_r * 0.5)))
            .resize((w, h), Image.Resampling.BILINEAR)
        )
        canvas = Image.composite(blurred, canvas, mask_img)

    t_sec = (float(frame_idx) / max(1, int(fps))) + float(progress) * 1.5
    if map_visuals.get("specular_sweep") and w >= 16 and h >= 16:
        qw, qh = max(32, w // 4), max(32, h // 4)
        phase = ((t_sec * 0.22) % 1.55) - 0.28 if (frame_idx > 0 or progress > 0) else 0.42
        diag = _SPECULAR_DIAG_CACHE.get((qw, qh))
        if diag is None:
            if len(_SPECULAR_DIAG_CACHE) >= 16:
                _SPECULAR_DIAG_CACHE.clear()
            yy, xx = np.mgrid[0:qh, 0:qw].astype(np.float32)
            diag = (xx * 0.72 + yy * 0.69) / max(1.0, float(qw * 0.72 + qh * 0.69))
            _SPECULAR_DIAG_CACHE[(qw, qh)] = diag
        band = np.exp(-((diag - phase) / 0.11) ** 2)
        sweep_arr = np.zeros((qh, qw, 4), dtype=np.uint8)
        sweep_arr[..., 0] = 205
        sweep_arr[..., 1] = 236
        sweep_arr[..., 2] = 255
        sweep_arr[..., 3] = np.round(band * 22.0).astype(np.uint8)
        sweep_img = Image.fromarray(sweep_arr).resize((w, h), Image.Resampling.BILINEAR)
        canvas.alpha_composite(sweep_img)

    if map_visuals.get("atmospheric_particles") and w >= 32 and h >= 32:
        qw, qh = max(32, w // 4), max(32, h // 4)
        p_layer = Image.new("RGBA", (qw, qh), (0, 0, 0, 0))
        p_draw = ImageDraw.Draw(p_layer, "RGBA")
        for idx in range(16):
            seed_x = ((idx * 0.61803398875 + 0.17) % 1.0)
            seed_y = ((idx * 0.38196601125 + 0.29) % 1.0)
            drift_x = 0.04 * math.sin(t_sec * 0.55 + idx * 1.7)
            drift_y = -((t_sec * (0.018 + (idx % 3) * 0.006)) % 1.0)
            px = ((seed_x + drift_x) % 1.0) * qw
            py = ((seed_y + drift_y) % 1.0) * qh
            # Bias bokeh brightness toward perimeter so center caption contrast stays pristine.
            dist_c = math.hypot((px / qw) - 0.5, (py / qh) - 0.5)
            perim = max(0.25, min(1.0, dist_c * 1.7))
            twinkle = 0.55 + 0.45 * math.sin(t_sec * 1.8 + idx * 2.3)
            pr = max(1, round((qw / 270.0) * (1.2 + (idx % 3) * 0.65)))
            alpha_p = round(26.0 * perim * twinkle)
            if alpha_p > 2:
                color_p = (210, 240, 255, alpha_p) if idx % 3 else (255, 224, 150, alpha_p)
                p_draw.ellipse((px - pr, py - pr, px + pr, py + pr), fill=color_p)
        p_layer = p_layer.filter(ImageFilter.GaussianBlur(radius=1)).resize((w, h), Image.Resampling.BILINEAR)
        canvas.alpha_composite(p_layer)

    vignette_strength = max(0.0, min(0.65, float(map_visuals.get("shadow_vignette", 0.0))))
    if vignette_strength > 0.01:
        key = (w, h, round(vignette_strength, 3))
        vignette = _VIGNETTE_CACHE.get(key)
        if vignette is None:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            nx = (xx - w * 0.5) / max(1.0, w * 0.55)
            ny = (yy - h * 0.48) / max(1.0, h * 0.55)
            dist = np.clip(np.sqrt(nx * nx + ny * ny), 0.0, 1.4)
            mask = np.clip((dist - 0.55) / 0.85, 0.0, 1.0) ** 1.7
            alpha_arr = np.round(mask * 255.0 * vignette_strength).astype(np.uint8)
            rgba = np.zeros((h, w, 4), dtype=np.uint8)
            tint = map_visuals.get("atmosphere_tint") or [4, 10, 20]
            rgba[..., 0] = int(tint[0]) // 2
            rgba[..., 1] = int(tint[1]) // 2
            rgba[..., 2] = int(tint[2]) // 2
            rgba[..., 3] = alpha_arr
            vignette = Image.fromarray(rgba)
            _VIGNETTE_CACHE[key] = vignette
        canvas.alpha_composite(vignette)
    if map_visuals.get("cinema_hud_frame") and w >= 64 and h >= 64:
        sl, st, sr, sb = _short_safe_rect((w, h))
        arm = max(12, round(w * 0.026))
        lw = max(1, round(w * 0.0022))
        hud_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hud_l, "RGBA")
        col = (145, 228, 255, 76)
        hd.line([(sl, st + arm), (sl, st), (sl + arm, st)], fill=col, width=lw)
        hd.line([(sr - arm, st), (sr, st), (sr, st + arm)], fill=col, width=lw)
        hd.line([(sl, sb - arm), (sl, sb), (sl + arm, sb)], fill=col, width=lw)
        hd.line([(sr - arm, sb), (sr, sb), (sr, sb - arm)], fill=col, width=lw)
        cx = w // 2
        tick_w = max(10, round(w * 0.024))
        hd.line([(cx - tick_w, sb), (cx - 4, sb)], fill=(145, 228, 255, 58), width=lw)
        hd.line([(cx + 4, sb), (cx + tick_w, sb)], fill=(145, 228, 255, 58), width=lw)
        pip_span = max(2, tick_w - 4)
        pip_x = max(sl + 2, min(sr - 2, round(cx + math.sin(t_sec * 2.2) * pip_span)))
        pip_r = max(1, min(3, round(w * 0.0028)))
        pip_y = min(sb - pip_r, max(st + pip_r, sb - pip_r))
        hd.ellipse((pip_x - pip_r, pip_y - pip_r, pip_x + pip_r, pip_y + pip_r), fill=(255, 214, 72, 168))
        canvas.alpha_composite(hud_l)
    return canvas


def _clip_to_safe_rect(layer: Image.Image, safe_rect: tuple[int, int, int, int]) -> Image.Image:
    """Clamp blur/shadow bleed inside Shorts safe-zone bounds."""
    safe_mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(safe_mask).rectangle(safe_rect, fill=255)
    layer.putalpha(ImageChops.darker(layer.getchannel("A"), safe_mask))
    return layer


def _draw_frosted_plate(canvas: Image.Image, layer: Image.Image,
                        box: tuple[int, int, int, int], *,
                        radius: int, fill_rgba: tuple[int, int, int, int],
                        outline_rgba: tuple[int, int, int, int] | None = None,
                        outline_width: int = 2,
                        blur_radius: int = 0,
                        shadow_cfg: dict[str, Any] | None = None,
                        alpha_scale: float = 1.0) -> None:
    """Render soft drop shadow + optional backdrop blur + rounded plate inside layer."""
    left, top, right, bottom = box
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = _short_safe_rect(canvas.size)
    draw = ImageDraw.Draw(layer, "RGBA")
    if shadow_cfg:
        ox, oy = shadow_cfg.get("offset", [0, 4])
        s_alpha = round(float(shadow_cfg.get("alpha", 180)) * alpha_scale)
        if s_alpha > 2:
            shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            s_draw = ImageDraw.Draw(shadow_layer, "RGBA")
            s_box = (left + int(ox), top + int(oy), right + int(ox), bottom + int(oy) + 2)
            s_draw.rounded_rectangle(s_box, radius=radius + 2, fill=(0, 0, 0, s_alpha))
            s_blur = max(0, int(shadow_cfg.get("blur", 5)))
            if s_blur:
                shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(s_blur))
            # Never bleed drop-shadow pixels outside Shorts UI safe-zone boundaries.
            _clip_to_safe_rect(shadow_layer, (safe_l, safe_t, safe_r, safe_b))
            layer.alpha_composite(shadow_layer)
    if blur_radius > 0 and alpha_scale > 0.05:
        c_box = (max(0, left), max(0, top), min(w, right), min(h, bottom))
        if c_box[2] > c_box[0] + 4 and c_box[3] > c_box[1] + 4:
            crop = canvas.crop(c_box).convert("RGBA").filter(ImageFilter.GaussianBlur(blur_radius))
            mask = Image.new("L", (c_box[2] - c_box[0], c_box[3] - c_box[1]), 0)
            m_draw = ImageDraw.Draw(mask)
            m_draw.rounded_rectangle((0, 0, mask.width - 1, mask.height - 1),
                                     radius=radius, fill=round(255 * alpha_scale))
            crop.putalpha(mask)
            layer.alpha_composite(crop, (c_box[0], c_box[1]))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rounded_rectangle(
        box, radius=radius, fill=fill_rgba,
        outline=outline_rgba, width=outline_width if outline_rgba else 0,
    )


def font(size: int, bold: bool = False, display: bool = False,
         family_name: str | None = None) -> ImageFont.FreeTypeFont:
    fonts_root = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    vietnam_dir = fonts_root / "be_vietnam_pro"
    baloo_dir = fonts_root / "baloo_2"
    requested = str(family_name or "").strip().lower()
    use_baloo = (
        requested in {"baloo", "baloo2", "baloo_2"}
        or (display and requested not in {"bevietnampro", "be_vietnam_pro"})
    )
    if use_baloo:
        preferred = baloo_dir / ("Baloo2-ExtraBold.ttf" if display or bold else "Baloo2-Bold.ttf")
        if not preferred.is_file():
            preferred = baloo_dir / "Baloo2-Bold.ttf"
        if not preferred.is_file():
            preferred = vietnam_dir / ("BeVietnamPro-ExtraBold.ttf" if display else "BeVietnamPro-Bold.ttf")
    else:
        preferred = vietnam_dir / ("BeVietnamPro-ExtraBold.ttf" if display else
                                   "BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Regular.ttf")
    candidates = (preferred,) + (
        (vietnam_dir / "BeVietnamPro-Bold.ttf", Path("C:/Windows/Fonts/arialbd.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
        if bold or display else
        (vietnam_dir / "BeVietnamPro-Regular.ttf", Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    )
    for candidate in candidates + (Path("C:/Windows/Fonts/arial.ttf"),):
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def kinetic_popup(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    text = str(overlay.get("text", "")).strip()
    if not text:
        return
    mg = (profile or resolve_quality_profile())["motion_graphics"]
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    face = font(round(width * 0.061), bold=True, display=True)
    words = text.split()
    lines: list[str] = []
    max_width = width * .78
    while True:
        lines = []
        current = ""
        for word in words:
            proposal = f"{current} {word}".strip()
            if current and draw.textbbox((0, 0), proposal, font=face)[2] > max_width:
                lines.append(current)
                current = ""
            elif current:
                current += " "
            # Split a single long token rather than centering it off-screen.
            for character in word:
                candidate = current + character
                if current and draw.textbbox((0, 0), candidate, font=face)[2] > max_width:
                    lines.append(current)
                    current = character
                else:
                    current = candidate
        if current:
            lines.append(current)
        if len(lines) <= 3 and all(draw.textbbox((0, 0), line, font=face)[2] <= max_width
                                   for line in lines):
            break
        if face.size <= max(12, round(width * .018)):
            raise ValueError(f"popup title cannot fit in three safe-area lines: {text[:80]}")
        face = font(face.size - 2, bold=True, display=True)

    pop = back(min(1.0, t))
    top = round(height * float(overlay.get("top", mg["popup_top_default"])) + height * 0.035 * (1.0 - pop))
    widest = max(draw.textbbox((0, 0), line, font=face)[2] for line in lines)
    left = round((width - widest) / 2)
    row_height = round(face.size * 1.19)
    # Documentary title treatment: text belongs to the geographic frame,
    # rather than sitting in the same dashboard pill on every shot.  A soft
    # full-width scrim protects contrast over snow and bright coastlines.
    scrim = Image.new("RGBA", (width, max(1, round(height * .30))), (0, 0, 0, 0))
    scrim_alpha = Image.new("L", scrim.size, 0)
    scrim_draw = ImageDraw.Draw(scrim_alpha)
    for y in range(scrim.height):
        distance = (y - height * .13) / max(1, height * .085)
        opacity = round(168 * math.exp(-.5 * distance * distance))
        scrim_draw.line((0, y, width, y), fill=opacity)
    scrim.putalpha(scrim_alpha)
    layer.alpha_composite(scrim)
    text_color = tuple(mg["popup_text_color"]) + (255,)
    stroke_color = (5, 11, 19, 225)
    stroke_w = max(2, round(width * .004))
    for index, line in enumerate(lines):
        extent = draw.textbbox((0, 0), line, font=face)[2]
        draw.text(
            ((width - extent) / 2, top + index * row_height),
            line,
            font=face,
            fill=text_color,
            stroke_width=stroke_w,
            stroke_fill=stroke_color,
        )
    accent_y = min(height - 1, top + row_height * len(lines) + round(width * .018))
    accent_half = round(min(width * .14, widest * .25))
    draw.rounded_rectangle((width // 2 - accent_half, accent_y,
                            width // 2 + accent_half, accent_y + max(2, round(width * .004))),
                           radius=2, fill=(247, 210, 98, 225))
    layer.putalpha(layer.getchannel("A").point(lambda value: round(value * alpha)))
    canvas.alpha_composite(layer)


def data_callout(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    """Count-up editorial number with overshoot pop and staggered label reveal."""
    raw = str(overlay.get("text", "")).strip()
    match = re.search(r"(-?\d+(?:[., ]\d+)*)(\s*\+)?(\s*%)?", raw)
    if not match:
        kinetic_popup(canvas, overlay, t, alpha, profile)
        return
    token = match.group(1)
    has_plus = bool(match.group(2))
    has_pct = bool(match.group(3))
    if re.fullmatch(r"-?\d{1,3}(?:[. ]\d{3})+", token):
        normalized = token.replace(".", "").replace(" ", "")
        decimals = 0
    else:
        normalized = token.replace(",", ".")
        decimals = len(normalized.split(".", 1)[1]) if "." in normalized else 0
    target = float(normalized)
    # Accelerated ease-out counter roll-up while allowing spring/back overshoot on card scale.
    count_t = max(0.0, min(1.0, t))
    eased_count = 1.0 - (1.0 - count_t) ** 3
    value = target * eased_count
    is_bare_year = (
        decimals == 0
        and not has_plus
        and not has_pct
        and 1800 <= round(target) <= 2100
        and "." not in token
        and " " not in token
    )
    num_str = f"{round(value):d}" if is_bare_year else f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")
    number = num_str + ("+" if has_plus else "") + ("%" if has_pct else "")
    suffix = (raw[match.end():].strip() or raw[:match.start()].strip()).upper()
    width, height = canvas.size
    style = dict(overlay.get("style") or {})
    stroke_w = max(2, int(style.get("stroke_width_px", 2)))
    blur_r = int(style.get("backdrop_blur_radius", 0))
    box_alpha = int(style.get("backdrop_box_alpha", 242 if overlay.get("contrast_boost", True) else 218))
    surface_rgb = tuple(style.get("surface_color") or (3, 9, 17))
    accent_rgb = tuple(style.get("accent_color") or (255, 209, 73))
    primary_rgb = tuple(style.get("primary_color") or (242, 247, 250))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    scale_bump = 1.0 + 0.08 * max(0.0, float(t) - 1.0) * 3.0 if t > 1.0 else (0.90 + 0.10 * min(1.0, t))
    number_face = font(max(24, round(width * .105 * scale_bump)), bold=True, display=True)
    label_face = font(max(18, round(width * .032)), bold=True)
    nw = draw.textbbox((0, 0), number, font=number_face)[2]
    lw = draw.textbbox((0, 0), suffix, font=label_face)[2] if suffix else 0
    content_w = max(nw, lw)
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    top = round(height * float(overlay.get("top", .18)))
    pad = round(width * .035)
    card_h = round(width * .16) + pad
    top = min(safe_bottom - card_h + pad, max(safe_top + pad, top))
    box = (max(safe_left, round((width - content_w) / 2 - pad)), top - pad,
           min(safe_right, round((width + content_w) / 2 + pad)), top + round(width * .16))
    boost = bool(overlay.get("contrast_boost", True))
    _draw_frosted_plate(
        canvas, layer, box,
        radius=round(width * .025),
        fill_rgba=surface_rgb + (box_alpha,),
        outline_rgba=(accent_rgb + (185,)) if boost else None,
        outline_width=max(2, round(width * .0025)),
        blur_radius=blur_r,
        shadow_cfg=style.get("drop_shadow") if boost else None,
        alpha_scale=alpha,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", count_t))))
    card_w_px = max(1, box[2] - box[0])
    sheen_x = box[0] + round((card_w_px - max(18, round(card_w_px * 0.25))) * ((life * 1.35) % 1.0))
    draw.rounded_rectangle(
        (sheen_x, box[1] + 2, min(box[2] - 2, sheen_x + max(18, round(card_w_px * 0.25))), box[1] + max(4, round(width * .0045))),
        radius=2,
        fill=accent_rgb + (round(180 * alpha * count_t),),
    )
    draw.text(((width - nw) / 2, top), number, font=number_face,
              fill=accent_rgb + (255,), stroke_width=stroke_w, stroke_fill=(0, 0, 0, 240))
    if bool(overlay.get("left_accent_bar") or style.get("left_accent_bar")):
        bar_w = max(4, round(width * 0.0055))
        bar_x = box[0] + round(width * 0.010)
        if box[3] - box[1] > 20 and bar_x + bar_w < box[2]:
            draw.rounded_rectangle(
                (bar_x, box[1] + 8, bar_x + bar_w, box[3] - 8),
                radius=max(2, bar_w // 2),
                fill=accent_rgb + (round(245 * alpha),),
            )
    if suffix:
        div_half = max(12, min((box[2] - box[0]) // 2 - round(pad * 0.4), round(content_w * 0.42)))
        div_y = top + round(width * .103)
        draw.line(
            ((width / 2) - div_half, div_y, (width / 2) + div_half, div_y),
            fill=accent_rgb + (round(145 * smooth(count_t * 1.4 - .15)),),
            width=max(1, round(width * .002)),
        )
        draw.text(((width - lw) / 2, top + round(width * .112)), suffix,
                  font=label_face, fill=primary_rgb + (round(255 * smooth(count_t * 1.4 - .25)),),
                  stroke_width=max(1, stroke_w - 1), stroke_fill=(0, 0, 0, 225))
    _clip_to_safe_rect(layer, (safe_left, safe_top, safe_right, safe_bottom))
    layer.putalpha(layer.getchannel("A").point(lambda value_: round(value_ * alpha)))
    canvas.alpha_composite(layer)


def switch_panel(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    labels = [str(value) for value in overlay.get("items", [])]
    if not labels:
        return
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    portrait = height > width
    face = font(round(width * (0.026 if portrait else 0.032)), bold=True)
    for index, label in enumerate(labels):
        local = smooth(t * 1.65 - index * .20)
        if local <= 0:
            continue
        if portrait:
            card_width = round(width * .39)
            card_height = round(width * .066)
            x = round(width * (.09 + (index % 2) * .43))
            y = round(height * .17 + (index // 2) * width * .09)
        else:
            card_width = round(width * .8)
            card_height = round(width * .058)
            x = round(width * .1)
            y = round(height * (.18 + index * .072))
        draw.rounded_rectangle((x, y, x + card_width, y + card_height),
                               radius=max(8, round(width * .012)),
                               fill=(7, 21, 33, round(alpha * 195 * local)))
        draw.rounded_rectangle((x, y, x + round(width * .006), y + card_height),
                               radius=2, fill=(65, 221, 219, round(alpha * 245 * local)))
        label_face = face
        max_text = card_width - round(width * .055)
        while label_face.size > 16 and draw.textbbox((0, 0), label, font=label_face)[2] > max_text:
            label_face = font(label_face.size - 1, bold=True)
        text_box = draw.textbbox((0, 0), label, font=label_face)
        text_y = y + (card_height - (text_box[3] - text_box[1])) / 2 - text_box[1]
        draw.text((x + round(width * .025), text_y), label, font=label_face,
                  fill=(238, 248, 246, round(alpha * 255 * local)),
                  stroke_width=1, stroke_fill=(6, 14, 22, round(alpha * 210 * local)))


def force_vectors(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    origin = overlay.get("origin", [0.5, 0.5])
    x0, y0 = width * origin[0], height * origin[1]
    for vector in overlay.get("vectors", []):
        dx, dy = vector.get("direction", [0, -1])
        length = width * float(vector.get("length", 0.2)) * smooth(t)
        norm = max(math.hypot(dx, dy), 0.001)
        x1, y1 = x0 + dx / norm * length, y0 + dy / norm * length
        color = tuple(vector.get("color", [255, 201, 102])) + (round(255 * alpha),)
        draw.line((x0, y0, x1, y1), fill=color, width=max(4, round(width * 0.007)))
        draw.ellipse((x1 - 8, y1 - 8, x1 + 8, y1 + 8), fill=color)


def split_screen_chart(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                       profile: dict[str, Any] | None = None) -> None:
    values = [float(value) for value in overlay.get("values", [])]
    if len(values) < 2:
        return
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    top = height * float(overlay.get("top", 0.64))
    bottom = height * 0.91
    draw.rounded_rectangle((width * 0.08, top, width * 0.92, bottom), radius=18,
                           fill=(6, 20, 31, round(225 * alpha)),
                           outline=(77, 229, 225, round(150 * alpha)), width=2)
    maximum = max(max(values), 0.001)
    count = max(2, math.ceil(len(values) * smooth(t)))
    points = [(width * (0.13 + 0.74 * i / (len(values) - 1)),
               bottom - 28 - (bottom - top - 58) * values[i] / maximum) for i in range(count)]
    draw.line(points, fill=(77, 229, 225, round(255 * alpha)), width=max(4, round(width * 0.007)), joint="curve")
    for px, py in points:
        draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(255, 240, 180, round(255 * alpha)))
    if overlay.get("label"):
        draw.text((width * 0.13, top + 12), str(overlay["label"]), font=font(round(width * 0.03), bold=True),
                  fill=(235, 250, 248, round(255 * alpha)))


def comparison_bars(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                    profile: dict[str, Any] | None = None) -> None:
    """Compare two authored values without inventing a unit or distance."""
    items = list(overlay.get("items") or [])
    if len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
        raise ValueError("comparison_bars requires two positive authored values")
    width, height = canvas.size
    safe_l, safe_t, safe_r, safe_b = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    surface_rgb = tuple(style.get("surface_color") or (4, 13, 23))
    secondary_rgb = tuple(style.get("secondary_color") or (78, 232, 232))
    local = max(0.0, min(1.0, smooth(min(1.0, float(t)))))
    if local <= 0.01:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    left, right = safe_l, safe_r
    box_h = min(safe_b - safe_t, round(height * float(overlay.get("height", .170))))
    top = max(safe_t, min(safe_b - box_h, round(height * float(overlay.get("top", .615)))))
    bottom = min(safe_b, top + box_h)
    _draw_frosted_plate(
        canvas, layer, (left, top, right, bottom),
        radius=max(10, round(width * .020)),
        fill_rgba=surface_rgb + (round(234 * alpha * local),),
        outline_rgba=secondary_rgb + (round(125 * alpha * local),),
        outline_width=2,
        blur_radius=int(style.get("backdrop_blur_radius", 0)),
        shadow_cfg=style.get("drop_shadow"),
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    pad_x = round((right - left) * .045)
    title = str(overlay.get("title") or "SO SÁNH").upper()
    title_face, title_lines = _fit_text_lines(
        draw, title, max_width=max(48, (right - left) - pad_x * 2), max_lines=1,
        start_size=max(12, round(width * .028)), minimum_size=max(9, round(width * .014)),
    )
    small_face = font(max(9, round(width * .019)), bold=True)
    label_face = font(max(10, round(width * .023)), bold=True)
    title_y = top + max(8, round(box_h * .07))
    draw.text((left + pad_x, title_y), title_lines[0],
              font=title_face, fill=(255, 214, 58, round(255 * alpha * local)),
              stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
    maximum = max(float(item["value"]) for item in items)
    bar_left = left + pad_x
    bar_right = right - pad_x
    bar_width = max(32, bar_right - bar_left)
    row_start = title_y + title_face.size + max(8, round(box_h * .06))
    row_step = max(label_face.size + 18, round((bottom - row_start - (18 if overlay.get("footer") else 8)) / 2))
    for index, item in enumerate(items):
        progress = smooth(t * 1.38 - index * .26)
        y = row_start + index * row_step
        label = str(item.get("label") or "").upper()
        display = str(item.get("display") or item["value"])
        color = tuple(item.get("color") or ([81, 212, 231] if index else [246, 195, 103]))
        disp_face, disp_lines = _fit_text_lines(
            draw, display, max_width=max(32, bar_width // 2), max_lines=1,
            start_size=label_face.size, minimum_size=max(9, round(width * .014)),
        )
        disp_w = draw.textbbox((0, 0), disp_lines[0], font=disp_face)[2]
        lbl_face, lbl_lines = _fit_text_lines(
            draw, label or "-", max_width=max(32, bar_width - disp_w - 14), max_lines=1,
            start_size=label_face.size, minimum_size=max(9, round(width * .014)),
        )
        draw.text((bar_left, y), lbl_lines[0], font=lbl_face,
                  fill=(242, 246, 247, round(255 * alpha * progress * local)))
        draw.text((bar_right - disp_w, y), disp_lines[0], font=disp_face,
                  fill=color + (round(255 * alpha * progress * local),))
        by = y + max(lbl_face.size, disp_face.size) + max(4, round(width * .006))
        bar_h = max(6, round(width * .014))
        if by + bar_h < bottom - 4:
            draw.rounded_rectangle((bar_left, by, bar_right, by + bar_h),
                                   radius=max(3, bar_h // 2), fill=(60, 76, 85, round(145 * alpha * local)))
            fill_right = bar_left + round(bar_width * float(item["value"]) / maximum * progress)
            if fill_right > bar_left:
                draw.rounded_rectangle((bar_left, by, fill_right, by + bar_h),
                                       radius=max(3, bar_h // 2), fill=color + (round(250 * alpha * local),))
    footer = str(overlay.get("footer") or "").strip()
    if footer:
        draw.text((bar_left, bottom - small_face.size - 8), footer,
                  font=small_face, fill=(255, 224, 144, round(255 * alpha * smooth(t * 1.35 - .36))))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def surface_albedo_comparison(canvas: Image.Image, overlay: dict, t: float,
                              alpha: float, profile: dict[str, Any] | None = None) -> None:
    """Qualitative two-surface mechanism; never invents an albedo percentage."""
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    x0, x1 = round(width * .08), round(width * .92)
    y0, y1 = round(height * .42), round(height * .78)
    enter = smooth(t * 2.2)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=round(width * .03),
                           fill=(3, 12, 23, round(230 * alpha * enter)),
                           outline=(236, 242, 244, round(45 * alpha * enter)), width=2)
    title = str(overlay.get("title", "MUỘI THAN VÀ BĂNG")).upper()
    title_face = font(round(width * .037), bold=True)
    tw = draw.textbbox((0, 0), title, font=title_face)[2]
    draw.text(((width - tw) / 2, y0 + round(width * .025)), title,
              font=title_face, fill=(246, 249, 250, round(255 * alpha * enter)))
    centers = [round(width * .31), round(width * .69)]
    surface_y = round(y0 + (y1 - y0) * .60)
    half = round(width * .15)
    ray = smooth((t - .18) * 2.7)
    labels = list(overlay.get("labels") or ["BĂNG SẠCH", "BĂNG BÁM MUỘI"])
    effects = list(overlay.get("effects") or ["PHẢN XẠ ÁNH SÁNG", "HẤP THỤ NHIỆT"])
    for index, cx in enumerate(centers):
        bright = index == 0
        color = (220, 244, 251) if bright else (90, 108, 119)
        outline = (115, 221, 244) if bright else (246, 173, 104)
        draw.rounded_rectangle((cx-half, surface_y, cx+half, surface_y+round(width*.075)),
                               radius=round(width*.012), fill=color+(round(255*alpha*enter),),
                               outline=outline+(round(255*alpha*enter),), width=max(2, round(width*.004)))
        for offset in (-.055, .055):
            sx = cx + round(width * offset)
            upper = surface_y - round(width * (.17 * ray))
            draw.line((sx-round(width*.036), upper, sx, surface_y-round(width*.018)),
                      fill=(255, 227, 144, round(240*alpha*ray)), width=max(2, round(width*.004)))
        response = smooth((t - .47) * 2.6)
        if bright:
            end_y = surface_y - round(width * (.16 * response))
            for offset in (-.05, .05):
                sx = cx + round(width*offset)
                draw.line((sx, surface_y-round(width*.015), sx+round(width*.035), end_y),
                          fill=(123, 228, 247, round(245*alpha*response)), width=max(2, round(width*.005)))
        else:
            end_y = surface_y + round(width * (.045 * response))
            draw.line((cx, surface_y-round(width*.015), cx, end_y),
                      fill=(255, 163, 93, round(250*alpha*response)), width=max(2, round(width*.006)))
        label_face = font(round(width*.025), bold=True)
        effect_face = font(round(width*.022), bold=True)
        label = str(labels[index]) if index < len(labels) else ""
        effect = str(effects[index]) if index < len(effects) else ""
        for text_value, face, yy, rgb in ((label, label_face, surface_y+round(width*.095), (243,247,249)),
                                           (effect, effect_face, surface_y+round(width*.14), outline)):
            text_width = draw.textbbox((0, 0), text_value, font=face)[2]
            draw.text((cx-text_width/2, yy), text_value, font=face,
                      fill=rgb+(round(255*alpha*response),))
    canvas.alpha_composite(layer)


def _safe_episode_image(overlay: dict, rel_key: str) -> Image.Image | None:
    """Safely open an optional episode-relative image path referenced by an overlay."""
    rel = str(overlay.get(rel_key) or "").strip()
    ep_root = str(overlay.get("_episode_folder") or "").strip()
    if not rel or not ep_root:
        return None
    base = Path(ep_root).resolve()
    source = (base / rel).resolve()
    if not source.is_relative_to(base) or not source.is_file():
        return None
    try:
        with Image.open(source) as opened:
            return opened.convert("RGBA")
    except Exception:
        return None


def _draw_rounded_flag(layer: Image.Image, flag_img: Image.Image,
                       x: int, y: int, fw: int, fh: int, alpha_scale: float) -> None:
    """Composite a crisp rounded miniature country flag onto layer."""
    resized = flag_img.resize((max(8, fw), max(6, fh)), Image.Resampling.LANCZOS)
    mask = Image.new("L", resized.size, 0)
    rad = max(2, min(fw, fh) // 6)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, fw - 1, fh - 1), radius=rad, fill=255)
    resized.putalpha(ImageChops.darker(resized.getchannel("A"), mask).point(lambda v: round(v * alpha_scale)))
    layer.alpha_composite(resized, (x, y))
    ImageDraw.Draw(layer, "RGBA").rounded_rectangle(
        (x, y, x + fw, y + fh), radius=rad,
        outline=(255, 255, 255, round(210 * alpha_scale)), width=1,
    )


def meme_asset(canvas: Image.Image, folder: Path, overlay: dict, t: float, alpha: float) -> None:
    relative = str(overlay.get("path", ""))
    source = (folder / relative).resolve()
    if not source.is_relative_to(folder.resolve()) or not source.is_file():
        raise FileNotFoundError(f"meme overlay missing: {relative}")
    width, height = canvas.size
    safe_l, safe_t, safe_r, safe_b = _short_safe_rect(canvas.size)
    local = max(0.0, min(1.0, smooth(min(1.0, float(t)))))
    if local <= 0.01:
        return
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    with Image.open(source) as opened:
        n_frames = int(getattr(opened, "n_frames", 1) or 1)
        if getattr(opened, "is_animated", False) and n_frames > 1:
            step_cycles = n_frames * 2 + 1
            f_idx = int(life * step_cycles) % n_frames
            try:
                opened.seek(f_idx)
            except EOFError:
                opened.seek(0)
        image = opened.convert("RGBA")

    mw = max(.18, min(.44, float(overlay.get("width", .34))))
    mh = max(.11, min(.22, float(overlay.get("max_height", .175))))
    pop_scale = min(1.0, 0.85 + 0.15 * back(min(1.0, float(t))))
    card_w = max(64, min(safe_r - safe_l, round(width * mw * pop_scale)))
    card_h = max(48, min(safe_b - safe_t, round(height * mh * pop_scale)))
    cx = max(safe_l + card_w // 2, min(safe_r - card_w // 2, round(width * float(overlay.get("x", .70)))))
    cy = max(safe_t + card_h // 2, min(safe_b - card_h // 2, round(height * float(overlay.get("y", .485)))))
    x0, y0 = round(cx - card_w / 2), round(cy - card_h / 2)
    x1, y1 = min(safe_r, x0 + card_w), min(safe_b, y0 + card_h)

    style = dict(overlay.get("style") or {})
    surface_rgb = tuple(style.get("surface_color") or (6, 13, 24))
    accent_rgb = tuple(style.get("accent_color") or (255, 214, 58))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _draw_frosted_plate(
        canvas, layer, (x0, y0, x1, y1),
        radius=max(10, round(width * .018)),
        fill_rgba=surface_rgb + (round(238 * alpha * local),),
        outline_rgba=accent_rgb + (round(232 * alpha * local),),
        outline_width=2,
        blur_radius=int(style.get("backdrop_blur_radius", 8)),
        shadow_cfg=style.get("drop_shadow") or {"offset": [0, 5], "blur": 6, "alpha": 210},
        alpha_scale=alpha * local,
    )

    pad = max(5, round(width * .006))
    tag_h = max(18, round(width * .025))
    inner_w = max(24, (x1 - x0) - pad * 2)
    inner_h = max(20, (y1 - y0) - pad * 2 - tag_h)
    scale = min(inner_w / max(1, image.width), inner_h / max(1, image.height))
    tw = max(16, round(image.width * scale))
    th = max(16, round(image.height * scale))
    resized = image.resize((tw, th), Image.Resampling.LANCZOS)
    rad = max(6, round(width * .010))
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=rad, fill=255)
    resized.putalpha(ImageChops.darker(resized.getchannel("A"), mask).point(lambda v: round(v * alpha * local)))
    ix = x0 + ((x1 - x0) - tw) // 2
    iy = y0 + pad + (inner_h - th) // 2
    layer.alpha_composite(resized, (ix, iy))

    caption = str(overlay.get("caption") or overlay.get("label") or "PHẢN ỨNG").strip().upper()
    draw = ImageDraw.Draw(layer, "RGBA")
    if caption:
        if len(caption) > 22:
            caption = caption[:19].rstrip() + "..."
        c_face = font(max(9, round(width * .016)), bold=True)
        for cand in (caption, caption[:14].rstrip() + "...", caption[:8]):
            try:
                c_face, c_lines = _fit_text_lines(
                    draw, cand, max_width=max(24, inner_w - 8), max_lines=1,
                    start_size=max(10, round(width * .017)), minimum_size=max(8, round(width * .010)),
                )
                break
            except ValueError:
                c_lines = [cand]
        cb = draw.textbbox((0, 0), c_lines[0], font=c_face)
        tx = x0 + ((x1 - x0) - (cb[2] - cb[0])) // 2 - cb[0]
        ty = y1 - tag_h + max(1, (tag_h - (cb[3] - cb[1])) // 2) - cb[1]
        draw.text((tx, ty), c_lines[0], font=c_face,
                  fill=accent_rgb + (round(255 * alpha * local),),
                  stroke_width=1, stroke_fill=(0, 0, 0, round(235 * alpha * local)))
    _clip_to_safe_rect(layer, (safe_l, safe_t, safe_r, safe_b))
    canvas.alpha_composite(layer)


def _episode_image(folder: Path, relative: str) -> Image.Image:
    source = (folder / relative).resolve()
    if not source.is_relative_to(folder.resolve()) or not source.is_file():
        raise FileNotFoundError(f"episode image overlay missing: {relative}")
    with Image.open(source) as opened:
        return opened.convert("RGBA")


def reference_photo(canvas: Image.Image, folder: Path, overlay: dict,
                    t: float, alpha: float) -> None:
    """Episode-local sourced evidence image, including map-anchored expansion."""
    image = _episode_image(folder, str(overlay.get("path", "")))
    width, height = canvas.size
    reveal_t = max(0.0, min(1.0, t))
    lifetime_t = max(0.0, min(1.0, float(overlay.get("_lifetime_t", reveal_t))))
    presentation = str(overlay.get("presentation", "side_card"))
    if presentation == "card":
        presentation = "side_card"
    anchored = presentation == "marker_expansion"
    if anchored:
        # The evidence grows out of its geographic anchor, then settles as a
        # full-screen documentary cutaway. This keeps photo and map in one
        # visual sentence instead of producing a detached slideshow card.
        expansion = smooth(min(1.0, reveal_t / .72))
        target_width = max(32, round(width * (.18 + .82 * expansion)))
        target_height = max(24, round(height * (.12 + .88 * expansion)))
    else:
        width_fraction = float(overlay.get("width", .72))
        height_fraction = float(overlay.get("height", .32))
        if presentation == "side_card" and height > width:
            width_fraction = min(width_fraction, .70)
            height_fraction = min(height_fraction, .28)
        target_width = max(32, round(width * width_fraction * (.88 + .12 * back(reveal_t))))
        target_height = max(24, round(height * height_fraction))
    fit_mode = str(overlay.get("fit_mode", "cover")).lower()
    scale = (min(target_width / image.width, target_height / image.height)
             if fit_mode == "contain" else max(target_width / image.width, target_height / image.height))
    motion_model = str(overlay.get("motion_model", "documentary_parallax"))
    parallax = motion_model in {"documentary_parallax", "geographic_parallax"} and fit_mode != "contain"
    if parallax:
        # Overscan creates genuine crop room. The sharp source then travels on
        # an opposing eased path for the whole evidence hold—not only during
        # its entrance—so a sourced still becomes an editorial camera move.
        landscape_to_portrait = image.width > image.height and target_height > target_width
        overscan = 1.20 if landscape_to_portrait else 1.10
        # A 3% crop drift disappears on a phone and was repeatedly judged as
        # a static hold. Use a restrained but visible documentary push over
        # the full lifetime; this is principal-picture motion, not an entrance.
        scale *= overscan + .14 * smooth(lifetime_t)
    resized = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    if fit_mode == "contain":
        fitted = Image.new("RGBA", (target_width, target_height), (3, 8, 14, 255))
        fitted.alpha_composite(resized, ((target_width - resized.width) // 2,
                                         (target_height - resized.height) // 2))
        resized = fitted
    else:
        crop_anchor = overlay.get("crop_anchor") or [.5, .5]
        crop_x = max(0.0, min(1.0, float(crop_anchor[0])))
        crop_y = max(0.0, min(1.0, float(crop_anchor[1])))
        if parallax:
            drift = smooth(lifetime_t) - .5
            direction = -1.0 if crop_x > .55 else 1.0
            crop_x = max(.08, min(.92, crop_x + direction * drift * .20))
            crop_y = max(.08, min(.92, crop_y - drift * .10))
        left = max(0, min(resized.width - target_width,
                          round(resized.width * crop_x - target_width * crop_x)))
        top = max(0, min(resized.height - target_height,
                         round(resized.height * crop_y - target_height * crop_y)))
        resized = resized.crop((left, top, left + target_width, top + target_height))
    radius = (0 if presentation in {"full_bleed_cutaway", "split_screen_top", "marker_expansion"} else
              max(12, round(width * .025)))
    mask = Image.new("L", resized.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, resized.width - 1, resized.height - 1), radius=radius, fill=255)
    use_wipe = (presentation in {"editorial_strip", "split_screen_top"} or
                (presentation == "full_bleed_cutaway" and str(overlay.get("mask", "none")) == "wipe"))
    if use_wipe:
        # A real mask reveal plus a small opposing image pan avoids a detached
        # slideshow-card entrance while keeping the source crop deterministic.
        visible_width = max(1, round(resized.width * smooth(reveal_t)))
        reveal_mask = Image.new("L", resized.size, 0)
        ImageDraw.Draw(reveal_mask).rectangle((0, 0, visible_width, resized.height), fill=255)
        mask = ImageChops.multiply(mask, reveal_mask)
    if str(overlay.get("mask", "none")) == "iris" and not anchored and reveal_t < .24:
        iris = Image.new("L", resized.size, 0)
        iris_draw = ImageDraw.Draw(iris)
        radius_x = max(1, round(resized.width * smooth(reveal_t / .24)))
        radius_y = max(1, round(resized.height * smooth(reveal_t / .24)))
        cx, cy = resized.width // 2, resized.height // 2
        iris_draw.ellipse((cx - radius_x, cy - radius_y, cx + radius_x, cy + radius_y), fill=255)
        mask = ImageChops.multiply(mask, iris)
    # Marker expansion already reveals through geometry. Fading the pixels at
    # the same time lets the map bleed through the evidence image and creates
    # an amateur "ghost" composite. Keep the growing image opaque.
    image_alpha = 1.0 if anchored else alpha
    resized.putalpha(ImageChops.multiply(resized.getchannel("A"), mask).point(
        lambda value: round(value * image_alpha)))
    anchor_x = float(overlay.get("x", .5))
    anchor_y = float(overlay.get("y", .64))
    if anchored:
        expansion = smooth(min(1.0, reveal_t / .72))
        center_x = anchor_x + (.5 - anchor_x) * expansion
        center_y = anchor_y + (.5 - anchor_y) * expansion
    else:
        center_x, center_y = anchor_x, anchor_y
    x = round(width * center_x - target_width / 2)
    entrance = 1.0 - smooth(max(0.0, min(1.0, t)))
    slide_distance = .08 if str(overlay.get("reveal_style", "fade")) == "slide" else .035
    y = round(height * center_y - target_height / 2 + height * slide_distance * entrance)
    if presentation == "side_card":
        x += round(width * .05 * entrance)
    # A researched image remains attached to the geographic story.  Reveal a
    # restrained pin pulse and routed connector before the card settles.  The
    # line is deliberately drawn behind the card and uses a two-segment path so
    # it stays legible over detailed satellite imagery.
    if bool(overlay.get("geographic_connector")) and presentation in {"side_card", "split_screen_top"}:
        source_x = round(width * max(.04, min(.96, float(overlay.get("source_x", .5)))))
        source_y = round(height * max(.06, min(.94, float(overlay.get("source_y", .5)))))
        card_edge_x = x if source_x <= x + target_width / 2 else x + target_width
        card_edge_y = max(y + 20, min(y + target_height - 20, source_y))
        elbow_x = round(source_x + (card_edge_x - source_x) * .46)
        connector_t = smooth(min(1.0, reveal_t / .68))
        points = [(source_x, source_y), (elbow_x, source_y), (card_edge_x, card_edge_y)]
        lengths = [abs(elbow_x - source_x), abs(card_edge_x - elbow_x) + abs(card_edge_y - source_y)]
        remaining = (sum(lengths) or 1) * connector_t
        visible = [points[0]]
        for start_point, end_point, segment_length in zip(points, points[1:], lengths):
            if remaining <= 0:
                break
            ratio = min(1.0, remaining / max(1, segment_length))
            visible.append((round(start_point[0] + (end_point[0] - start_point[0]) * ratio),
                            round(start_point[1] + (end_point[1] - start_point[1]) * ratio)))
            remaining -= segment_length
            if ratio < 1.0:
                break
        connector = ImageDraw.Draw(canvas, "RGBA")
        if len(visible) >= 2:
            connector.line(visible, fill=(2, 8, 14, round(210 * alpha)),
                           width=max(5, round(width * .009)), joint="curve")
            connector.line(visible, fill=(255, 207, 72, round(245 * alpha)),
                           width=max(2, round(width * .004)), joint="curve")
        pulse = max(4, round(width * (.012 + .014 * (1.0 - connector_t))))
        connector.ellipse((source_x - pulse, source_y - pulse, source_x + pulse, source_y + pulse),
                          outline=(255, 207, 72, round(245 * alpha)),
                          width=max(2, round(width * .004)))
        connector.ellipse((source_x - 3, source_y - 3, source_x + 3, source_y + 3),
                          fill=(255, 247, 220, round(255 * alpha)))
    repaired = bool(overlay.get("repair_shadow_boost", False))
    if presentation not in {"full_bleed_cutaway", "split_screen_top", "marker_expansion"}:
        shadow = Image.new("RGBA", resized.size, (0, 0, 0, 190 if repaired else 150))
        shadow_strength = .85 if repaired else .65
        shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(max(5, width * .018))).point(
            lambda value: round(value * alpha * shadow_strength)))
        canvas.alpha_composite(shadow, (x + 8, y + 14))
    canvas.alpha_composite(resized, (x, y))
    draw = ImageDraw.Draw(canvas, "RGBA")
    caption = str(overlay.get("caption", "")).strip()
    if caption:
        # Size against the card, not the delivery canvas, so long captions do
        # not spill out when a phone-safe inset is intentionally small.
        estimated = target_width / max(1.0, len(caption) * .62)
        face = font(max(13, min(round(width * .028), round(estimated))), bold=True)
        caption_bottom = (y + target_height - round(height * .08)
                          if presentation == "full_bleed_cutaway" else y + target_height - 10)
        caption_top = caption_bottom - 48
        draw.rounded_rectangle((x + 12, caption_top - 2, x + target_width - 12, caption_bottom),
                               radius=12, fill=(3, 10, 18, round(210 * alpha)))
        caption_width = draw.textbbox((0, 0), caption, font=face)[2]
        draw.text((x + (target_width - caption_width) / 2, caption_top + 6), caption, font=face,
                  fill=(255, 247, 220, round(255 * alpha)))
    credit = str(overlay.get("credit", "")).strip() if overlay.get("draw_credit", True) else ""
    if credit:
        credit_face = font(max(10, min(round(width * .017),
                                       round(target_width / max(1.0, len(credit) * .55)))))
        draw.text((x + 8, y + target_height + 6), credit, font=credit_face,
                  fill=(225, 232, 238, round(215 * alpha)), stroke_width=2,
                  stroke_fill=(2, 7, 12, round(230 * alpha)))


def flag_comparison(canvas: Image.Image, folder: Path, overlay: dict,
                    t: float, alpha: float) -> None:
    """Two sourced flag cards; national identity remains episode data."""
    items = list(overlay.get("items") or [])
    if len(items) != 2:
        raise ValueError("flag_comparison requires exactly two items")
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    card_w, card_h = round(width * .37), round(width * .235)
    gap = round(width * .045)
    total = card_w * 2 + gap
    start_x = round((width - total) / 2)
    y = round(height * float(overlay.get("y", .18)))
    for index, item in enumerate(items):
        local = smooth(t * 1.4 - index * .18)
        x = start_x + index * (card_w + gap)
        draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=18,
                               fill=(4, 13, 23, round(225 * alpha * local)),
                               outline=(255, 255, 255, round(90 * alpha * local)), width=2)
        flag = _episode_image(folder, str(item.get("path", "")))
        fw, fh = card_w - 28, round((card_w - 28) / 2)
        flag = flag.resize((fw, fh), Image.Resampling.LANCZOS)
        flag.putalpha(flag.getchannel("A").point(lambda value: round(value * alpha * local)))
        canvas.alpha_composite(flag, (x + 14, y + 14))
        label = str(item.get("label", ""))
        label_face = font(max(17, round(width * .027)), bold=True)
        extent = draw.textbbox((0, 0), label, font=label_face)[2]
        draw.text((x + (card_w - extent) / 2, y + fh + 22), label, font=label_face,
                  fill=(248, 250, 252, round(255 * alpha * local)), stroke_width=2,
                  stroke_fill=(2, 7, 12, round(240 * alpha * local)))


def flag_badge(canvas: Image.Image, folder: Path, overlay: dict,
               t: float, alpha: float) -> None:
    """Small sourced identity badge; never paints a flag over the territory."""
    width, height = canvas.size
    flag = _episode_image(folder, str(overlay.get("path", "")))
    badge_w = round(width * float(overlay.get("width", .18)))
    flag_h = round(badge_w * .52)
    label = str(overlay.get("label", "")).upper()
    label_face = font(max(15, round(width * .025)), bold=True)
    label_w = ImageDraw.Draw(canvas).textbbox((0, 0), label, font=label_face)[2] if label else 0
    card_w = badge_w + (label_w + round(width * .045) if label else 0)
    card_h = flag_h + round(width * .034)
    scale = .88 + .12 * back(min(1.0, t))
    card_w = round(card_w * scale); card_h = round(card_h * scale)
    x = round(width * float(overlay.get("x", .5)) - card_w / 2)
    y = round(height * float(overlay.get("y", .22)) - card_h / 2)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=max(10, round(width * .018)),
                           fill=(3, 10, 18, round(205 * alpha)),
                           outline=(255, 255, 255, round(65 * alpha)), width=1)
    fw = min(badge_w, card_w - 18)
    fh = round(flag.height * fw / max(1, flag.width))
    if fh > flag_h:
        fh = flag_h
        fw = round(flag.width * fh / max(1, flag.height))
    flag = flag.resize((fw, fh), Image.Resampling.LANCZOS)
    flag.putalpha(flag.getchannel("A").point(lambda value: round(value * alpha)))
    layer.alpha_composite(flag, (x + 9, y + (card_h - fh) // 2))
    if label:
        draw.text((x + fw + round(width * .026), y + (card_h - label_face.size) / 2 - 3), label,
                  font=label_face, fill=(250, 248, 242, round(255 * alpha)),
                  stroke_width=1, stroke_fill=(1, 6, 10, round(230 * alpha)))
    canvas.alpha_composite(layer)


def area_comparison(canvas: Image.Image, overlay: dict,
                    t: float, alpha: float, profile: dict | None = None) -> None:
    """Area-honest comparison using circles whose areas match authored values."""
    items = list(overlay.get("items") or [])
    if len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
        raise ValueError("area_comparison requires two positive values")
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    panel = (round(width * .055), round(height * float(overlay.get("top", .29))),
             round(width * .945), round(height * float(overlay.get("bottom", .81))))
    draw.rounded_rectangle(panel, radius=round(width * .035), fill=(3, 10, 17, round(222 * alpha)),
                           outline=(255, 255, 255, round(48 * alpha)), width=1)
    title = str(overlay.get("title", "SO SÁNH DIỆN TÍCH THỰC")).upper()
    title_face = font(round(width * .032), bold=True)
    draw.text((panel[0] + 25, panel[1] + 24), title, font=title_face,
              fill=(238, 243, 246, round(245 * alpha)))
    values = [float(item["value"]) for item in items]
    maximum = max(values)
    max_r = min(width * .245, (panel[3] - panel[1]) * .27)
    centers = [(width * .29, panel[1] + (panel[3] - panel[1]) * .56),
               (width * .71, panel[1] + (panel[3] - panel[1]) * .56)]
    for index, (item, value, center) in enumerate(zip(items, values, centers)):
        local = smooth(t * 1.8 - index * .22)
        radius = max_r * math.sqrt(value / maximum) * local
        color = tuple(item.get("color", [91, 206, 232] if index == 0 else [255, 190, 74]))
        cx, cy = center
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=color + (round(82 * alpha),), outline=color + (round(245 * alpha),),
                     width=max(2, round(width * .005)))
        label = str(item.get("label", "")).upper()
        value_text = str(item.get("display", value))
        label_face = font(round(width * .028), bold=True)
        number_face = font(round(width * .036), bold=True)
        lw = draw.textbbox((0, 0), label, font=label_face)[2]
        nw = draw.textbbox((0, 0), value_text, font=number_face)[2]
        draw.text((cx - lw / 2, panel[3] - 105), label, font=label_face,
                  fill=(245, 247, 248, round(255 * alpha * local)))
        draw.text((cx - nw / 2, panel[3] - 68), value_text, font=number_face,
                  fill=color + (round(255 * alpha * local),))
    ratio = str(overlay.get("ratio_label", "")).strip()
    if ratio:
        ratio_face = font(round(width * .045), bold=True)
        rw = draw.textbbox((0, 0), ratio, font=ratio_face)[2]
        draw.text(((width - rw) / 2, panel[1] + 75), ratio, font=ratio_face,
                  fill=(255, 223, 126, round(255 * alpha * smooth(t * 1.5 - .4))),
                  stroke_width=2, stroke_fill=(2, 7, 12, round(225 * alpha)))
    canvas.alpha_composite(layer)


def kinetic_headline(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                     profile: dict[str, Any] | None = None) -> None:
    """Documentary / Curious Earth headline with staggered words and animated accent rule."""
    raw_text = str(overlay.get("text", "")).strip()
    if not raw_text:
        return
    style = dict(overlay.get("style") or {})
    prof_ov = (profile or {}).get("overlay_profile") if isinstance(profile, dict) else {}
    is_ce = bool(
        overlay.get("preserve_case")
        or str(overlay.get("art_direction") or style.get("art_direction") or "").strip().lower() == "curious_earth"
        or str((profile or {}).get("art_direction_profile") or "").strip().lower() == "curious_earth"
        or str((prof_ov or {}).get("art_direction_profile") or "").strip().lower() == "curious_earth"
    )
    text = raw_text if is_ce else raw_text.upper()
    words = text.split()
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    pad_x = round(width * .02)
    max_width = max(48, (safe_right - safe_left) - pad_x * 2)
    centered = bool(overlay.get("center", False))
    borderless = bool(overlay.get("borderless", True))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .052))), bold=True, display=True)
    accent = tuple(
        overlay.get("accent_color")
        or style.get("accent_color")
        or (rgb("sun_gold") if is_ce else (255, 214, 58))
    )
    stroke_w = max(3, int(style.get("stroke_width_px", max(4 if is_ce else 3, round(width * (.0050 if is_ce else .0045))))))

    def balanced_rows(typeface: ImageFont.FreeTypeFont) -> list[list[str]]:
        whole = draw.textbbox((0, 0), " ".join(words), font=typeface)[2]
        if whole <= max_width or len(words) < 2:
            return [words]
        candidates = []
        for split in range(1, len(words)):
            left, right = words[:split], words[split:]
            left_w = draw.textbbox((0, 0), " ".join(left), font=typeface)[2]
            right_w = draw.textbbox((0, 0), " ".join(right), font=typeface)[2]
            orphan_penalty = 9999 if len(right) == 1 and len(words) > 3 else 0
            candidates.append((max(left_w, right_w) + abs(left_w - right_w) * .18 + orphan_penalty,
                               left_w, right_w, [left, right]))
        return min(candidates, key=lambda item: item[0])[3]

    min_font_px = max(12, round(width * .020))
    rows = balanced_rows(face)
    while face.size > min_font_px and any(draw.textbbox((0, 0), " ".join(row), font=face)[2] > max_width
                                          for row in rows):
        face = font(face.size - 2, bold=True, display=True)
        rows = balanced_rows(face)
    row_widths = [draw.textbbox((0, 0), " ".join(row), font=face)[2] for row in rows]
    plate_width = min(max_width, max(row_widths) if row_widths else max_width)
    row_h = round(face.size * 1.18)
    raw_eyebrow = str(overlay.get("eyebrow") or "").strip()
    eyebrow = raw_eyebrow if is_ce else raw_eyebrow.upper()
    eyebrow_face = font(max(9, round(width * .018)), bold=True) if eyebrow else None
    eyebrow_h = (eyebrow_face.size + max(10, round(width * .014))) if eyebrow_face else 0
    disclosure = str(overlay.get("disclosure") or "").strip()
    total_h = (eyebrow_h + (round(width * .008) if eyebrow else 0)
               + len(rows) * row_h + round(width * .028) + (round(width * .04) if disclosure else 0))
    y = max(safe_top + round(width * .006), min(safe_bottom - total_h, round(height * float(overlay.get("top", .275)))))
    x = (max(safe_left, (safe_left + safe_right - plate_width) // 2) if centered
         else max(safe_left + pad_x, min(safe_right - plate_width - pad_x, round(width * float(overlay.get("left", .10))))))

    plate = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate, "RGBA")
    if borderless:
        gx0 = max(safe_left, x - pad_x)
        gy0 = max(safe_top, y - round(width * .012))
        gx1 = min(safe_right, x + plate_width + pad_x)
        gy1 = min(safe_bottom, y + total_h)
        halo_rgb = rgb("ink_navy") if is_ce else (2, 8, 16)
        halo_alpha = round((224 if is_ce else 185) * alpha)
        if is_ce:
            plate_draw.rounded_rectangle(
                (max(safe_left, gx0 - round(pad_x * 0.25)),
                 max(safe_top, gy0 - round(width * .004)),
                 min(safe_right, gx1 + round(pad_x * 0.25)),
                 min(safe_bottom, gy1 + round(width * .004))),
                radius=max(12, round((gy1 - gy0) * 0.45)),
                fill=halo_rgb + (halo_alpha,),
            )
        else:
            plate_draw.ellipse((gx0, gy0, gx1, gy1), fill=halo_rgb + (halo_alpha,))
        blurred = plate.filter(ImageFilter.GaussianBlur(max(6, round(width * (.011 if is_ce else .016)))))
        _clip_to_safe_rect(blurred, (safe_left, safe_top, safe_right, safe_bottom))
        layer.alpha_composite(blurred)
    else:
        card_rgb = rgb("cream_card") if is_ce else (2, 8, 15)
        card_alpha = round((236 if is_ce else 150) * alpha)
        _draw_frosted_plate(
            canvas, layer,
            (max(safe_left, x - pad_x), max(safe_top, y - 10),
             min(safe_right, x + plate_width + pad_x), min(safe_bottom, y + total_h)),
            radius=20 if is_ce else 16, fill_rgba=card_rgb + (card_alpha,),
            blur_radius=int(style.get("backdrop_blur_radius", 0)), alpha_scale=alpha,
        )

    draw = ImageDraw.Draw(layer, "RGBA")
    if eyebrow and eyebrow_face is not None:
        sec_rgb = tuple(style.get("secondary_color") or (rgb("mint_spark") if is_ce else (78, 232, 232)))
        eb_face, eb_lines = _fit_text_lines(
            draw, eyebrow, max_width=max(48, plate_width), max_lines=1,
            start_size=eyebrow_face.size, minimum_size=max(8, round(width * .012)),
        )
        ebb = draw.textbbox((0, 0), eb_lines[0], font=eb_face)
        epw = (ebb[2] - ebb[0]) + round(width * .028)
        eph = eyebrow_h - round(width * .004)
        epx = max(safe_left, (safe_left + safe_right - epw) // 2) if centered else x
        epy = y
        eb_local = smooth(min(1.0, t * 1.8))
        if eb_local > 0.02:
            eb_fill = (rgb("cream_card") + (round(240 * alpha * eb_local),)) if is_ce else (4, 12, 22, round(228 * alpha * eb_local))
            eb_text = (rgb("ink_navy") + (round(255 * alpha * eb_local),)) if is_ce else (sec_rgb + (round(255 * alpha * eb_local),))
            draw.rounded_rectangle(
                (epx, epy, min(safe_right, epx + epw), epy + eph),
                radius=max(6, eph // 2),
                fill=eb_fill,
                outline=sec_rgb + (round((235 if is_ce else 205) * alpha * eb_local),),
                width=2 if is_ce else 1,
            )
            draw.text(
                (epx + (epw - (ebb[2] - ebb[0])) // 2 - ebb[0], epy + (eph - (ebb[3] - ebb[1])) // 2 - ebb[1]),
                eb_lines[0], font=eb_face,
                fill=eb_text,
                stroke_width=0 if is_ce else 1,
                stroke_fill=None if is_ce else (0, 0, 0, round(210 * alpha * eb_local)),
            )
    text_y = y + (eyebrow_h + round(width * .006) if eyebrow else 0)
    cursor_y = text_y
    word_index = 0
    ce_navy = rgb("ink_navy")
    ce_cream = rgb("cream_card")
    base_text_rgb = (ce_navy if (is_ce and not borderless) else ce_cream) if is_ce else (250, 251, 248)
    stroke_rgb = ce_cream if (is_ce and not borderless) else (ce_navy if is_ce else (2, 7, 14))
    for row_index, row in enumerate(rows):
        row_str_w = draw.textbbox((0, 0), " ".join(row), font=face)[2]
        cursor_x = (max(safe_left, (safe_left + safe_right - row_str_w) // 2) if centered else x)
        cursor_y = text_y + row_index * row_h
        for word in row:
            token = word + " "
            token_w = draw.textbbox((0, 0), token, font=face)[2]
            raw_w = max(0.0, min(1.0, t * 1.65 - word_index * .11))
            local = smooth(raw_w)
            pop_u = soft_pop_scale(raw_w) if is_ce else back(raw_w, 1.25)
            if local > 0:
                rise = round(width * .034 * (1.0 - pop_u))
                accent_hit = word_index in set(overlay.get("accent_words", []))
                if is_ce and not borderless and accent_hit:
                    color = rgb("coral_pop")
                else:
                    color = accent if accent_hit else base_text_rgb
                draw.text((cursor_x + 2, cursor_y + rise + 3), word, font=face,
                          fill=(17, 41, 65, round(120 * alpha * local)) if is_ce else (0, 0, 0, round(160 * alpha * local)))
                draw.text((cursor_x, cursor_y + rise), word, font=face,
                          fill=color + (round(255 * alpha * local),),
                          stroke_width=stroke_w, stroke_fill=stroke_rgb + (round(240 * alpha * local),))
            cursor_x += token_w
            word_index += 1
    rule_t = smooth(t * 1.45 - .35)
    rule_w = max(12, round(plate_width * rule_t))
    rule_x = max(safe_left, (safe_left + safe_right - rule_w) // 2) if centered else x
    rule_h = max(5, round(width * (.0075 if is_ce else .006)))
    rule_y = min(safe_bottom - rule_h - 4, cursor_y + row_h + 6)
    rule_rx = min(safe_right, rule_x + rule_w)
    if disclosure:
        detail_face = font(round(width * .024), bold=True)
        rule_y = min(safe_bottom - detail_face.size - rule_h - 16, cursor_y + row_h + 6)
    if bool(overlay.get("finale", False)) and rule_rx - rule_x >= 28:
        mid_x = (rule_x + rule_rx) // 2
        gap_mid = max(8, round(width * .014))
        if mid_x - gap_mid > rule_x + 4:
            draw.rounded_rectangle((rule_x, rule_y, mid_x - gap_mid, rule_y + rule_h), radius=rule_h // 2, fill=accent + (round(245 * alpha),))
        if rule_rx > mid_x + gap_mid + 4:
            draw.rounded_rectangle((mid_x + gap_mid, rule_y, rule_rx, rule_y + rule_h), radius=rule_h // 2, fill=accent + (round(245 * alpha),))
        dr = max(5, round(width * .0085))
        dcy = rule_y + rule_h // 2
        diamond = [(mid_x, max(safe_top, dcy - dr)), (min(safe_right, mid_x + dr), dcy), (mid_x, min(safe_bottom, dcy + dr)), (max(safe_left, mid_x - dr), dcy)]
        draw.polygon(diamond, fill=(rgb("mint_spark") if is_ce else (255, 244, 190)) + (round(255 * alpha),), outline=accent + (round(255 * alpha),))
    else:
        draw.rounded_rectangle((rule_x, rule_y, rule_rx, rule_y + rule_h),
                               radius=max(4, rule_h // 2), fill=accent + (round(245 * alpha),))
        life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", t))))
        if rule_rx - rule_x >= 18 and alpha > 0.2:
            glint_w = max(8, round((rule_rx - rule_x) * 0.16))
            gx0 = rule_x + round(max(0, (rule_rx - rule_x) - glint_w) * ((life * 1.4) % 1.0))
            gx1 = min(rule_rx, gx0 + glint_w)
            glint_rgb = rgb("mint_spark") if is_ce else (255, 248, 215)
            draw.rounded_rectangle((gx0, rule_y, gx1, rule_y + rule_h), radius=max(3, rule_h // 2),
                                   fill=glint_rgb + (round(230 * alpha),))
    if disclosure:
        dx = max(safe_left, (safe_left + safe_right - draw.textbbox((0, 0), disclosure, font=detail_face)[2]) // 2) if centered else x
        draw.text((dx, min(safe_bottom - detail_face.size - 4, rule_y + rule_h + 8)), disclosure,
                  font=detail_face, fill=(ce_cream if is_ce else (231, 236, 232)) + (round(240 * alpha),),
                  stroke_width=2, stroke_fill=(ce_navy if is_ce else (2, 8, 15)) + (round(220 * alpha),))
    _clip_to_safe_rect(layer, (safe_left, safe_top, safe_right, safe_bottom))
    canvas.alpha_composite(layer)


def _short_safe_rect(size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = size
    return (round(width * .10), round(height * .15),
            round(width * .90) - 1, round(height * .80) - 1)


def _fit_text_lines(draw: ImageDraw.ImageDraw, text: str,
                    *, max_width: int, max_lines: int,
                    start_size: int, minimum_size: int = 20,
                    bold: bool = True) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """Fit semantic text without clipping or mechanical word-count splits."""
    size = start_size
    while True:
        face = font(size, bold=bold)
        lines: list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if current and draw.textbbox((0, 0), candidate, font=face)[2] > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        if len(lines) <= max_lines and all(
                draw.textbbox((0, 0), line, font=face)[2] <= max_width for line in lines):
            return face, lines
        if size <= minimum_size:
            raise ValueError(f"text cannot fit safe zone in {max_lines} lines: {text[:80]}")
        size -= 2


def semantic_caption(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                     profile: dict[str, Any] | None = None) -> None:
    """Clause-sized caption kept clear of Shorts/TikTok interface regions."""
    text = str(overlay.get("text") or "").strip()
    if not text:
        return
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    stroke_w = max(2, int(style.get("stroke_width_px", max(2, round(width * .0025)))))
    blur_r = int(style.get("backdrop_blur_radius", 0))
    box_alpha = int(style.get("backdrop_box_alpha", 212))
    surface_rgb = tuple(style.get("surface_color") or (2, 8, 14))
    primary_rgb = tuple(style.get("primary_color") or (249, 250, 247))
    accent_rgb = tuple(style.get("accent_color") or (255, 214, 58))
    karaoke = bool(style.get("karaoke_highlight", False) or overlay.get("karaoke_highlight", False))
    # Dynamic scale adjustment by character length to avoid cramped long clauses or sparse short phrases.
    length_factor = 1.08 if len(text) <= 18 else (1.0 if len(text) <= 28 else (0.92 if len(text) <= 44 else 0.84))
    start_size = round(width * .044 * length_factor)

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    max_width = safe_right - safe_left - round(width * .08)
    face, lines = _fit_text_lines(
        draw, text, max_width=max_width, max_lines=2,
        start_size=start_size, minimum_size=max(10, round(width * .018)),
    )
    row_height = round(face.size * 1.28)
    plate_height = row_height * len(lines) + round(width * .055)
    requested_top = round(height * float(overlay.get("top", .68)))
    top = min(max(safe_top, requested_top), safe_bottom - plate_height)
    plate = (safe_left, top, safe_right, top + plate_height)
    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    if str(style.get("mode") or "") != "editorial_documentary":
        _draw_frosted_plate(
            canvas, layer, plate,
            radius=round(width * .022),
            fill_rgba=surface_rgb + (round(box_alpha * alpha * local),),
            outline_rgba=(255, 255, 255, round(42 * alpha * local)),
            outline_width=max(1, round(width * .002)),
            blur_radius=blur_r,
            shadow_cfg=style.get("drop_shadow"),
            alpha_scale=alpha * local,
        )
    else:
        # Cinema documentary subtitle: tight soft shadow band hugging text lines.
        line_widths = [
            draw.textbbox((0, 0), line, font=face, stroke_width=stroke_w)[2]
            for line in lines
        ]
        max_lw = max(line_widths, default=round(width * .30))
        pad_x = round(width * .045)
        sx0 = max(safe_left, round((width - max_lw) / 2 - pad_x))
        sx1 = min(safe_right, round((width + max_lw) / 2 + pad_x))
        scrim_top = max(safe_top, top - round(width * .006))
        scrim = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(scrim, "RGBA")
        s_draw.rounded_rectangle((sx0, scrim_top, sx1, min(safe_bottom, top + plate_height - round(width * .006))),
                                 radius=round(width * .026), fill=(3, 8, 15, round(92 * alpha * local)))
        scrim = scrim.filter(ImageFilter.GaussianBlur(max(4, round(width * .014))))
        _clip_to_safe_rect(scrim, (safe_left, safe_top, safe_right, safe_bottom))
        layer.alpha_composite(scrim)
    draw = ImageDraw.Draw(layer, "RGBA")
    y = top + round(width * .022)
    line_tokens = [[tok for tok in line.split(" ") if tok] for line in lines]
    total_words = sum(len(toks) for toks in line_tokens)
    word_progress = max(0.0, min(1.0, float(overlay.get("_word_progress", overlay.get("_lifetime_t", local)))))
    active_word = (
        min(total_words - 1, int(word_progress * total_words * 0.999))
        if (karaoke and total_words > 1 and local > 0.05)
        else -1
    )
    word_cursor = 0
    for line, toks in zip(lines, line_tokens):
        if active_word >= 0 and toks:
            space_w = float(draw.textlength(" ", font=face))
            tok_widths = [float(draw.textlength(tok, font=face)) for tok in toks]
            total_w = sum(tok_widths) + space_w * max(0, len(toks) - 1)
            cursor_x = (width - total_w) / 2.0
            pad_h = max(3, round(width * .006))
            for tok, tw in zip(toks, tok_widths):
                is_active = word_cursor == active_word
                if is_active:
                    pill = (
                        round(cursor_x - pad_h),
                        y + max(1, round(row_height * 0.04)),
                        round(cursor_x + tw + pad_h),
                        y + row_height - max(2, round(row_height * 0.12)),
                    )
                    draw.rounded_rectangle(
                        pill,
                        radius=max(4, round(face.size * 0.24)),
                        fill=accent_rgb + (round(44 * alpha * local),),
                        outline=accent_rgb + (round(145 * alpha * local),),
                        width=max(1, round(width * .0015)),
                    )
                    fill_rgb = accent_rgb
                    word_alpha = round(255 * alpha * local)
                elif word_cursor < active_word:
                    fill_rgb = primary_rgb
                    word_alpha = round(255 * alpha * local)
                else:
                    fill_rgb = primary_rgb
                    word_alpha = round(238 * alpha * local)
                draw.text(
                    (cursor_x, y), tok, font=face,
                    fill=fill_rgb + (word_alpha,),
                    stroke_width=stroke_w,
                    stroke_fill=(0, 0, 0, round(242 * alpha * local)),
                )
                cursor_x += tw + space_w
                word_cursor += 1
        else:
            if bool(style.get("highlight_keywords")):
                space_w = float(draw.textlength(" ", font=face))
                tok_widths = [float(draw.textlength(tok, font=face)) for tok in toks]
                total_w = sum(tok_widths) + space_w * max(0, len(toks) - 1)
                cursor_x = (width - total_w) / 2.0
                accent_set = {int(i) for i in (overlay.get("accent_word_indices") or []) if isinstance(i, int) or str(i).isdigit()}
                for tok_idx, (tok, tw) in enumerate(zip(toks, tok_widths)):
                    is_hl = (
                        any(ch.isdigit() for ch in tok)
                        or (tok_idx > 0 and tok[:1].isalpha() and tok[:1].isupper())
                        or word_cursor in accent_set
                    )
                    draw.text(
                        (cursor_x, y), tok, font=face,
                        fill=(accent_rgb if is_hl else primary_rgb) + (round(255 * alpha * local),),
                        stroke_width=stroke_w,
                        stroke_fill=(2, 8, 16, round(244 * alpha * local)),
                    )
                    cursor_x += tw + space_w
                    word_cursor += 1
            else:
                bounds = draw.textbbox((0, 0), line, font=face, stroke_width=stroke_w)
                text_width = bounds[2] - bounds[0]
                draw.text(((width - text_width) / 2, y), line, font=face,
                          fill=primary_rgb + (round(255 * alpha * local),),
                          stroke_width=stroke_w,
                          stroke_fill=(0, 0, 0, round(242 * alpha * local)))
                word_cursor += len(toks)
        y += row_height
    canvas.alpha_composite(layer)


def progress_hud(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    """MapMath-style progress rhythm using only explicit authored values."""
    if "current" not in overlay or "total" not in overlay:
        raise ValueError("progress_hud requires authored current and total")
    current, total = int(overlay["current"]), int(overlay["total"])
    if total <= 0 or current < 0 or current > total:
        raise ValueError("progress_hud requires 0 <= current <= authored total")
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    blur_r = int(style.get("backdrop_blur_radius", 0))
    compact = bool(style.get("compact_hud", False) or overlay.get("compact", False))
    box_alpha = int(style.get("backdrop_box_alpha", 224))
    if compact:
        box_alpha = min(218, box_alpha)
    surface_rgb = tuple(style.get("surface_color") or (2, 9, 15))
    accent_rgb = tuple(style.get("accent_color") or (255, 215, 72))
    secondary_rgb = tuple(style.get("secondary_color") or (68, 220, 218))
    stroke_w = max(2, int(style.get("stroke_width_px", 2)))
    segmented = bool(style.get("segmented_hud", True))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    panel_height = max(38, round(width * .082)) if compact else round(width * .17)
    top = min(safe_bottom - panel_height,
              max(safe_top, round(height * float(overlay.get("top", .155 if compact else .16)))))
    panel = (safe_left, top, safe_right, top + panel_height)
    _draw_frosted_plate(
        canvas, layer, panel,
        radius=round(width * (.014 if compact else .02)),
        fill_rgba=surface_rgb + (round(box_alpha * alpha * local),),
        outline_rgba=secondary_rgb + (round((96 if compact else 72) * alpha * local),),
        outline_width=max(1, round(width * .002)),
        blur_radius=blur_r,
        shadow_cfg=style.get("drop_shadow"),
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    label = str(overlay.get("label") or "TIẾN ĐỘ").strip().upper()
    label_face = font(max(10, round(width * (.022 if compact else .026))), bold=True)
    counter_face = font(max(13, round(width * (.034 if compact else .068))), bold=True, display=True)
    draw.text((safe_left + round(width * .025), top + round(width * (.011 if compact else .018))), label,
              font=label_face, fill=(241, 245, 245, round(248 * alpha * local)),
              stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
    counter = f"{current}/{total}"
    counter_box = draw.textbbox((0, 0), counter, font=counter_face)
    draw.text((safe_right - (counter_box[2] - counter_box[0]) - round(width * .025),
               top + round(width * (.006 if compact else .006))), counter, font=counter_face,
              fill=accent_rgb + (round(255 * alpha * local),),
              stroke_width=stroke_w, stroke_fill=(0, 0, 0, round(235 * alpha * local)))
    bar_left, bar_right = safe_left + round(width * .025), safe_right - round(width * .025)
    bar_top = top + panel_height - round(width * (.021 if compact else .038))
    bar_bottom = bar_top + max(5 if compact else 8, round(width * (.008 if compact else .013)))
    bar_t = ease_in_out_cubic(min(1.0, float(overlay.get("_lifetime_t", local)) * 2.2))
    fill_ratio = max(0.0, min(1.0, (current / total) * max(local, bar_t)))
    if segmented and (bar_right - bar_left) > 40:
        seg_count = max(2, min(12, total if 2 <= total <= 12 else 8))
        gap = max(3, min(8, round(width * .006)))
        seg_w = (bar_right - bar_left - gap * (seg_count - 1)) / seg_count
        lead_idx = max(0, min(seg_count - 1, math.ceil(fill_ratio * seg_count) - 1))
        for seg_idx in range(seg_count):
            sx0 = round(bar_left + seg_idx * (seg_w + gap))
            sx1 = round(sx0 + seg_w) if seg_idx < seg_count - 1 else bar_right
            draw.rounded_rectangle(
                (sx0, bar_top, sx1, bar_bottom), radius=5,
                fill=(255, 255, 255, round(46 * alpha * local)),
            )
            seg_fill = max(0.0, min(1.0, fill_ratio * seg_count - seg_idx))
            if seg_fill > 0.03:
                fx1 = max(sx0 + 4, min(sx1, sx0 + round((sx1 - sx0) * seg_fill)))
                draw.rounded_rectangle(
                    (sx0, bar_top, fx1, bar_bottom), radius=5,
                    fill=secondary_rgb + (round(255 * alpha * local),),
                )
                if seg_idx == lead_idx and fill_ratio > 0.02:
                    spark_left = max(sx0, fx1 - max(4, round(width * .006)))
                    spark_right = min(bar_right, fx1 + max(1, round(width * .002)))
                    draw.rounded_rectangle(
                        (spark_left, max(bar_top - 1, top), spark_right, bar_bottom + 1),
                        radius=4,
                        fill=accent_rgb + (round(255 * alpha * local),),
                    )
    else:
        draw.rounded_rectangle((bar_left, bar_top, bar_right, bar_bottom), radius=8,
                               fill=(255, 255, 255, round(52 * alpha * local)))
        fill_right = bar_left + round((bar_right - bar_left) * fill_ratio)
        if fill_right > bar_left:
            draw.rounded_rectangle((bar_left, bar_top, fill_right, bar_bottom), radius=8,
                                   fill=secondary_rgb + (round(255 * alpha * local),))
    canvas.alpha_composite(layer)


def teaser_strip(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    text = str(overlay.get("text") or "").strip().upper()
    if not text:
        return
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    accent_rgb = tuple(style.get("accent_color") or (255, 210, 60))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face, lines = _fit_text_lines(draw, text, max_width=safe_right-safe_left-round(width*.08),
                                  max_lines=1, start_size=round(width*.031),
                                  minimum_size=max(10, round(width*.017)))
    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    top = min(safe_bottom - round(width * .075),
              max(safe_top, round(height * float(overlay.get("top", .28)))))
    plate = (safe_left, top, safe_right, top + round(width * .075))
    _draw_frosted_plate(
        canvas, layer, plate,
        radius=round(width * .014),
        fill_rgba=accent_rgb + (round(240 * alpha * local),),
        shadow_cfg=style.get("drop_shadow"),
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    text_box = draw.textbbox((0, 0), lines[0], font=face)
    draw.text(((width - (text_box[2]-text_box[0]))/2,
               top + (plate[3]-top-face.size)/2 - 2), lines[0], font=face,
              fill=(7, 14, 20, round(255 * alpha * local)))
    canvas.alpha_composite(layer)


def location_data_label(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                        profile: dict[str, Any] | None = None) -> None:
    label = str(overlay.get("label") or "").strip().upper()
    value = str(overlay.get("value") or "").strip().upper()
    if not label and not value:
        return
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    blur_r = int(style.get("backdrop_blur_radius", 0))
    box_alpha = int(style.get("backdrop_box_alpha", 230))
    surface_rgb = tuple(style.get("surface_color") or (3, 11, 19))
    accent_rgb = tuple(style.get("accent_color") or (255, 211, 74))
    secondary_rgb = tuple(style.get("secondary_color") or (72, 218, 235))
    stroke_w = max(1, int(style.get("stroke_width_px", 2)) - 1)

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    card_w_frac = max(.28, min(.80, float(overlay.get("width", .42))))
    card_width, card_height = round(width * card_w_frac), round(width * .17)
    x = min(safe_right - card_width,
            max(safe_left, round(width * float(overlay.get("x", .10)))))
    y = min(safe_bottom - card_height,
            max(safe_top, round(height * float(overlay.get("y", .45)))))
    _draw_frosted_plate(
        canvas, layer, (x, y, x + card_width, y + card_height),
        radius=round(width * .02),
        fill_rgba=surface_rgb + (round(box_alpha * alpha * local),),
        outline_rgba=secondary_rgb + (round(205 * alpha * local),),
        outline_width=2,
        blur_radius=blur_r,
        shadow_cfg=style.get("drop_shadow"),
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    spine_x = x + round(width * .010)
    spine_w = max(3, round(width * .0045))
    spine_pad = round(width * .018)
    draw.rounded_rectangle(
        (spine_x, y + spine_pad, spine_x + spine_w, y + card_height - spine_pad),
        radius=max(2, spine_w // 2),
        fill=accent_rgb + (round(235 * alpha * local),),
    )
    pulse_r = max(3, round(width * .0052))
    content_x = spine_x + spine_w + round(width * .014)
    flag_img = _safe_episode_image(overlay, "flag_path")
    flag_w = max(20, round(width * .044)) if flag_img is not None else 0
    flag_h = max(14, round(flag_w * .66)) if flag_img is not None else 0
    flag_gap = round(width * .010) if flag_img is not None else 0
    label_x = content_x + (flag_w + flag_gap if flag_img is not None else (pulse_r * 2 + round(width * .008)))
    label_max = (x + card_width - round(width * .020)) - label_x
    value_max = (x + card_width - round(width * .020)) - content_x
    label_face, label_lines = _fit_text_lines(
        draw, label, max_width=max(24, label_max), max_lines=1,
        start_size=round(width * .028), minimum_size=max(9, round(width * .014)),
    )
    value_face, value_lines = _fit_text_lines(
        draw, value, max_width=max(24, value_max), max_lines=1,
        start_size=round(width * .052), minimum_size=max(11, round(width * .018)),
    )
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    sheen_w = max(14, round(card_width * .24))
    sheen_x = x + round(max(0, card_width - sheen_w) * ((life * 1.45) % 1.0))
    draw.rounded_rectangle(
        (sheen_x, y + 2, min(x + card_width - 2, sheen_x + sheen_w), y + max(3, round(width * .004))),
        radius=2, fill=secondary_rgb + (round(170 * alpha * local),),
    )
    if flag_img is not None:
        fy = y + round(width * .020)
        _draw_rounded_flag(layer, flag_img, content_x, fy, flag_w, flag_h, alpha * local)
        draw = ImageDraw.Draw(layer, "RGBA")
    else:
        pulse_y = y + round(width * .022) + max(4, round(label_face.size * 0.52))
        draw.ellipse(
            (content_x - 2, pulse_y - pulse_r - 2, content_x + pulse_r * 2 + 2, pulse_y + pulse_r + 2),
            fill=secondary_rgb + (round(72 * alpha * local),),
        )
        draw.ellipse(
            (content_x, pulse_y - pulse_r, content_x + pulse_r * 2, pulse_y + pulse_r),
            fill=secondary_rgb + (round(255 * alpha * local),),
        )
    draw.text((label_x, y + round(width * .022)), label_lines[0],
              font=label_face, fill=(242, 248, 248, round(250 * alpha * local)),
              stroke_width=1, stroke_fill=(0, 0, 0, round(210 * alpha * local)))
    draw.text((content_x, y + round(width * .072)), value_lines[0],
              font=value_face, fill=accent_rgb + (round(255 * alpha * local),),
              stroke_width=stroke_w, stroke_fill=(0, 0, 0, round(235 * alpha * local)))
    _clip_to_safe_rect(layer, (safe_left, safe_top, safe_right, safe_bottom))
    canvas.alpha_composite(layer)


def _draw_badge_vector_icon(
    draw: ImageDraw.ImageDraw,
    text: str,
    cx: float,
    cy: float,
    size: float,
    accent_rgb: tuple[int, int, int],
    secondary_rgb: tuple[int, int, int],
    alpha_val: int,
) -> None:
    """Draw a crisp vector emblem matching badge semantics without missing font glyphs."""
    r = max(4.0, size * 0.45)
    upper = text.upper()
    is_stat = any(ch.isdigit() for ch in upper) or any(
        tok in upper for tok in ("%", "KM", "TRIỆU", "TỶ", "GẤP", "SỐC", "KỶ LỤC", "TĂNG", "GIẢM", "NGÀY")
    )
    is_geo = any(
        tok in upper for tok in (
            "ĐẢO", "BIỂN", "ĐẠI DƯƠNG", "EO", "KÊNH", "VỊNH", "CẢNG", "BÁN ĐẢO",
            "CHÂU", "LỤC ĐỊA", "CỰC", "VĨ ĐỘ", "KINH ĐỘ", "BIÊN GIỚI", "LÃNH THỔ",
            "NÚI", "SÔNG", "HỒ", "QUỐC GIA", "BẢN ĐỒ", "TUYẾN", "HÀNH LANG",
            "ISLAND", "SEA", "STRAIT", "CANAL", "PORT", "OCEAN", "BORDER",
        )
    )
    draw.ellipse((cx - r * 1.15, cy - r * 1.15, cx + r * 1.15, cy + r * 1.15),
                 fill=(secondary_rgb if is_geo else accent_rgb) + (round(alpha_val * 0.22),))
    if is_stat:
        pts = [
            (cx + r * 0.12, cy - r * 0.92),
            (cx - r * 0.56, cy + r * 0.08),
            (cx - r * 0.04, cy + r * 0.08),
            (cx - r * 0.18, cy + r * 0.92),
            (cx + r * 0.56, cy - r * 0.12),
            (cx + r * 0.05, cy - r * 0.12),
        ]
        draw.polygon(pts, fill=accent_rgb + (alpha_val,))
    elif is_geo:
        draw.ellipse((cx - r * 0.56, cy - r * 0.88, cx + r * 0.56, cy + r * 0.24), fill=secondary_rgb + (alpha_val,))
        draw.polygon([(cx - r * 0.48, cy - r * 0.12), (cx + r * 0.48, cy - r * 0.12), (cx, cy + r * 0.88)],
                     fill=secondary_rgb + (alpha_val,))
        draw.ellipse((cx - r * 0.22, cy - r * 0.54, cx + r * 0.22, cy - r * 0.10), fill=(8, 16, 28, alpha_val))
    else:
        pts = [
            (cx - r * 0.48, cy - r * 0.62),
            (cx + r * 0.56, cy),
            (cx - r * 0.48, cy + r * 0.62),
            (cx - r * 0.16, cy),
        ]
        draw.polygon(pts, fill=accent_rgb + (alpha_val,))


def keyword_badge(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    """High-retention Vietnamese keyword/icon badge with spring pop and heavy stroke."""
    text = str(overlay.get("text") or "").strip().upper()
    if not text:
        return
    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    stroke_w = max(2, int(style.get("stroke_width_px", 4)))
    accent_rgb = tuple(style.get("accent_color") or (255, 214, 58))
    secondary_rgb = tuple(style.get("secondary_color") or (84, 236, 232))
    surface_rgb = tuple(style.get("surface_color") or (8, 16, 28))
    badge_bg = tuple(overlay.get("bg_color") or surface_rgb)
    text_rgb = tuple(overlay.get("text_color") or accent_rgb)
    use_icon = bool(style.get("badge_icons", True))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    pop_scale = 0.85 + 0.15 * float(t)
    pad_x, pad_y = round(width * .026), round(width * .018)
    icon_slot = max(14, round(width * .034)) if use_icon else 0
    icon_gap = round(width * .012) if use_icon else 0
    face, lines = _fit_text_lines(
        draw, text,
        max_width=max(40, round((safe_right - safe_left) * .56) - icon_slot - icon_gap),
        max_lines=1,
        start_size=max(16, round(width * .038 * max(0.82, min(1.25, pop_scale)))),
        minimum_size=max(10, round(width * .016)),
    )
    tb = draw.textbbox((0, 0), lines[0], font=face, stroke_width=stroke_w)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    badge_w = min(safe_right - safe_left, tw + icon_slot + icon_gap + pad_x * 2)
    badge_h = max(th + pad_y * 2, (icon_slot + pad_y) if use_icon else 0)
    x = min(safe_right - badge_w, max(safe_left, round(width * float(overlay.get("x", .10)))))
    y = min(safe_bottom - badge_h, max(safe_top, round(height * float(overlay.get("y", .49)))))
    local = max(0.0, min(1.0, float(t)))
    _draw_frosted_plate(
        canvas, layer, (x, y, x + badge_w, y + badge_h),
        radius=round(width * .018),
        fill_rgba=badge_bg + (round(232 * alpha * local),),
        outline_rgba=accent_rgb + (round(235 * alpha * local),),
        outline_width=max(2, round(width * .003)),
        blur_radius=int(style.get("backdrop_blur_radius", 8)),
        shadow_cfg=style.get("drop_shadow") or {"offset": [0, 4], "blur": 6, "alpha": 210},
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    if use_icon:
        _draw_badge_vector_icon(
            draw, lines[0],
            cx=x + pad_x + icon_slot * 0.45,
            cy=y + badge_h * 0.5,
            size=float(icon_slot),
            accent_rgb=accent_rgb,
            secondary_rgb=secondary_rgb,
            alpha_val=round(255 * alpha * local),
        )
    text_area_x = x + pad_x + icon_slot + icon_gap
    text_area_w = max(1, badge_w - (pad_x * 2 + icon_slot + icon_gap))
    tx = text_area_x + max(0, (text_area_w - tw) / 2) - tb[0]
    ty = y + (badge_h - th) / 2 - tb[1]
    draw.text((tx, ty), lines[0], font=face, fill=text_rgb + (round(255 * alpha * local),),
              stroke_width=stroke_w, stroke_fill=(0, 0, 0, round(245 * alpha * local)))
    canvas.alpha_composite(layer)


_STAT_UNITS = frozenset({
    "%", "KM", "M", "MÉT", "TẤN", "TỶ", "TRIỆU", "NGHÌN", "NGÀN", "VẠN",
    "GIỜ", "PHÚT", "GIÂY", "NGÀY", "THÁNG", "NĂM", "KM/H", "KM²", "KM2",
    "LẦN", "°", "°C", "°F", "TÀU", "CHUYẾN", "DÂN", "ĐỘ",
})


def _split_stat_tokens(text: str) -> tuple[str, str]:
    tokens = str(text or "").strip().split()
    if not tokens:
        return "", ""
    digit_idx = next((idx for idx, tok in enumerate(tokens) if any(ch.isdigit() for ch in tok)), -1)
    if digit_idx < 0:
        return tokens[0], " ".join(tokens[1:])
    start_idx = digit_idx
    if start_idx > 0 and tokens[start_idx - 1] in {"~", ">", "<", "+", "±"}:
        start_idx -= 1
    end_idx = digit_idx + 1
    if end_idx + 1 < len(tokens) and f"{tokens[end_idx]} {tokens[end_idx + 1]}".upper() in {"HẢI LÝ", "TRIỆU TẤN", "KM VUÔNG"}:
        cand = " ".join(tokens[start_idx:end_idx + 2])
        if len(cand) <= 14:
            end_idx += 2
    elif end_idx < len(tokens) and tokens[end_idx].upper() in _STAT_UNITS:
        cand = " ".join(tokens[start_idx:end_idx + 1])
        if len(cand) <= 12:
            end_idx += 1
    hero = " ".join(tokens[start_idx:end_idx])
    rest = " ".join(tokens[:start_idx] + tokens[end_idx:])
    return hero, rest


def radial_stat_gauge(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                      profile: dict[str, Any] | None = None) -> None:
    """Animated circular percentage / metric ring with counting hero numeral."""
    raw_val = str(overlay.get("value") or "").strip()
    raw_lbl = str(overlay.get("label") or "").strip()
    if not raw_val:
        raw_val, inferred_lbl = _split_stat_tokens(str(overlay.get("text") or ""))
        if not raw_lbl:
            raw_lbl = inferred_lbl
    raw_val = raw_val.strip().upper()
    raw_lbl = raw_lbl.strip().upper()
    if not raw_val and not raw_lbl:
        return

    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    surface_rgb = tuple(style.get("surface_color") or (4, 11, 20))
    accent_rgb = tuple(style.get("accent_color") or (255, 214, 58))
    secondary_rgb = tuple(style.get("secondary_color") or (78, 232, 232))
    stroke_w = max(2, int(style.get("stroke_width_px", 3)))

    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    if local <= 0.01:
        return
    anim_p = 1.0 - (1.0 - max(0.0, min(1.0, float(t) * 1.1))) ** 3
    life = max(0.0, min(1.0, float(overlay.get("_lifetime_t", local))))
    radius = max(36, min((safe_right - safe_left) // 4, (safe_bottom - safe_top) // 4, round(min(width, height) * .125)))
    cx = max(safe_left + radius + 4, min(safe_right - radius - 4, round(width * float(overlay.get("x", .30)))))
    cy = max(safe_top + radius + 4, min(safe_bottom - radius - 4, round(height * float(overlay.get("y", .39)))))

    m_val = re.match(r"^\s*([~><±]?)\s*(\d{1,3}(?:[., ]\d{3})+|\d+(?:[.,]\d+)?)\s*(\+?)(.*)$", raw_val)
    target_ratio = 0.82
    display_val = raw_val
    if m_val:
        prefix, num_str, plus_tok, unit_tail = m_val.groups()
        unit_tail_clean = unit_tail.strip()
        use_dot_thousands = bool(re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num_str))
        use_space_thousands = bool(re.fullmatch(r"\d{1,3}(?: \d{3})+", num_str))
        use_comma_dec = ("," in num_str and not re.fullmatch(r"\d{1,3}(?:,\d{3})+", num_str))
        try:
            if use_dot_thousands:
                num_f = float(num_str.replace(".", ""))
                decimals = 0
            elif use_space_thousands:
                num_f = float(num_str.replace(" ", ""))
                decimals = 0
            elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", num_str):
                num_f = float(num_str.replace(",", ""))
                decimals = 0
            else:
                norm_f = num_str.replace(",", ".")
                num_f = float(norm_f)
                decimals = len(norm_f.split(".", 1)[1]) if "." in norm_f else 0
            cur_f = num_f * anim_p
            if "%" in raw_val:
                target_ratio = max(0.10, min(1.0, num_f / 100.0))
            if decimals > 0:
                formatted_num = f"{cur_f:.{decimals}f}"
                if use_comma_dec:
                    formatted_num = formatted_num.replace(".", ",")
            else:
                cur_i = round(cur_f)
                if use_dot_thousands:
                    formatted_num = f"{cur_i:,}".replace(",", ".")
                elif use_space_thousands:
                    formatted_num = f"{cur_i:,}".replace(",", " ")
                else:
                    formatted_num = str(cur_i)
            if unit_tail_clean == "%":
                display_val = f"{prefix}{formatted_num}{plus_tok}%"
            elif unit_tail_clean:
                display_val = f"{prefix}{formatted_num}{plus_tok} {unit_tail_clean}".strip()
            else:
                display_val = f"{prefix}{formatted_num}{plus_tok}"
        except ValueError:
            pass

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow, "RGBA").ellipse(
        (cx - radius - 2, cy - radius + 3, cx + radius + 2, cy + radius + 7),
        fill=(0, 0, 0, round(185 * alpha * local)),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(4, round(radius * .08))))
    _clip_to_safe_rect(shadow, (safe_left, safe_top, safe_right, safe_bottom))
    layer.alpha_composite(shadow)

    draw = ImageDraw.Draw(layer, "RGBA")
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=surface_rgb + (round(228 * alpha * local),),
        outline=(255, 255, 255, round(46 * alpha * local)),
        width=max(1, round(width * .002)),
    )

    ring_pad = max(6, round(radius * .13))
    arc_w = max(4, round(radius * .115))
    ring_box = (cx - radius + ring_pad, cy - radius + ring_pad, cx + radius - ring_pad, cy + radius - ring_pad)
    tick_outer = radius - ring_pad - arc_w - 1
    tick_inner = max(8, tick_outer - max(3, round(radius * .045)))
    for step_idx in range(12):
        ang = math.radians(step_idx * 30.0)
        draw.line(
            (cx + tick_inner * math.cos(ang), cy + tick_inner * math.sin(ang),
             cx + tick_outer * math.cos(ang), cy + tick_outer * math.sin(ang)),
            fill=(255, 255, 255, round(52 * alpha * local)),
            width=1,
        )
    draw.arc(ring_box, start=0, end=360, fill=(255, 255, 255, round(44 * alpha * local)), width=arc_w)
    sweep_deg = max(8.0, 360.0 * target_ratio * anim_p)
    draw.arc(ring_box, start=-90, end=-90 + sweep_deg,
             fill=secondary_rgb + (round(68 * alpha * local),), width=arc_w + max(2, round(arc_w * .45)))
    draw.arc(ring_box, start=-90, end=-90 + sweep_deg,
             fill=secondary_rgb + (round(255 * alpha * local),), width=arc_w)

    end_rad = math.radians(-90.0 + sweep_deg)
    track_r = radius - ring_pad - arc_w * 0.5
    tip_x = cx + track_r * math.cos(end_rad)
    tip_y = cy + track_r * math.sin(end_rad)
    tip_r = max(3, round(arc_w * 0.65))
    halo_r = tip_r + max(2, round(arc_w * 0.42 * (0.6 + 0.4 * math.sin(life * 8.0))))
    draw.ellipse((tip_x - halo_r, tip_y - halo_r, tip_x + halo_r, tip_y + halo_r),
                 fill=accent_rgb + (round(92 * alpha * local),))
    draw.ellipse((tip_x - tip_r, tip_y - tip_r, tip_x + tip_r, tip_y + tip_r),
                 fill=accent_rgb + (round(255 * alpha * local),))

    inner_w = max(36, round(radius * 1.42))
    val_face, val_lines = _fit_text_lines(
        draw, display_val, max_width=inner_w, max_lines=1,
        start_size=max(16, round(radius * .46)), minimum_size=max(11, round(radius * .22)),
    )
    vb = draw.textbbox((0, 0), val_lines[0], font=val_face)
    vw, vh = vb[2] - vb[0], vb[3] - vb[1]
    val_y = cy - vh // 2 - (round(radius * .16) if raw_lbl else 0) - vb[1]
    draw.text((cx - vw // 2 - vb[0], val_y), val_lines[0], font=val_face,
              fill=accent_rgb + (round(255 * alpha * local),),
              stroke_width=max(2, stroke_w - 1), stroke_fill=(0, 0, 0, round(235 * alpha * local)))

    if raw_lbl:
        lbl_face, lbl_lines = _fit_text_lines(
            draw, raw_lbl, max_width=inner_w, max_lines=2,
            start_size=max(10, round(radius * .21)), minimum_size=max(9, round(radius * .14)),
        )
        line_h = round(lbl_face.size * 1.15)
        ly = cy + round(radius * .10)
        for line in lbl_lines:
            lb = draw.textbbox((0, 0), line, font=lbl_face)
            lw_px = lb[2] - lb[0]
            draw.text((cx - lw_px // 2 - lb[0], ly - lb[1]), line, font=lbl_face,
                      fill=(248, 250, 252, round(248 * alpha * local)),
                      stroke_width=1, stroke_fill=(0, 0, 0, round(215 * alpha * local)))
            ly += line_h

    _clip_to_safe_rect(layer, (safe_left, safe_top, safe_right, safe_bottom))
    canvas.alpha_composite(layer)


def corridor_compare_banner(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                            profile: dict[str, Any] | None = None) -> None:
    """Animated dual-node route comparison strip with moving directional flow."""
    left_label = str(overlay.get("left_label") or "").strip().upper()
    right_label = str(overlay.get("right_label") or "").strip().upper()
    if not (left_label and right_label):
        raw = str(overlay.get("text") or "").strip().upper()
        for sep in ("->", "→", "—", "–", "-"):
            if sep in raw:
                parts = [p.strip() for p in raw.split(sep, 1)]
                left_label = left_label or parts[0]
                right_label = right_label or (parts[1] if len(parts) > 1 else "")
                break
        if not left_label:
            left_label = raw
    if not left_label and not right_label:
        return

    width, height = canvas.size
    safe_left, safe_top, safe_right, safe_bottom = _short_safe_rect(canvas.size)
    style = dict(overlay.get("style") or {})
    surface_rgb = tuple(style.get("surface_color") or (4, 11, 20))
    accent_rgb = tuple(style.get("accent_color") or (255, 214, 58))
    secondary_rgb = tuple(style.get("secondary_color") or (78, 232, 232))
    box_alpha = max(210, int(style.get("backdrop_box_alpha", 226)))

    local = max(0.0, min(1.0, ease_in_out_cubic(min(1.0, float(t)))))
    if local <= 0.01:
        return
    banner_h = max(48, min(round((safe_bottom - safe_top) * .22), round(min(width, height) * .125)))
    top = max(safe_top, min(safe_bottom - banner_h - 1, round(height * float(overlay.get("top", .675)))))
    panel = (safe_left, top, safe_right - 1, min(safe_bottom - 1, top + banner_h))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _draw_frosted_plate(
        canvas, layer, panel,
        radius=max(10, round(width * .018)),
        fill_rgba=surface_rgb + (round(box_alpha * alpha * local),),
        outline_rgba=secondary_rgb + (round(92 * alpha * local),),
        outline_width=max(1, round(width * .002)),
        blur_radius=int(style.get("backdrop_blur_radius", 0)),
        shadow_cfg=style.get("drop_shadow"),
        alpha_scale=alpha * local,
    )
    draw = ImageDraw.Draw(layer, "RGBA")
    pad_x = round((safe_right - safe_left) * .035)
    left_flag = _safe_episode_image(overlay, "left_flag_path")
    right_flag = _safe_episode_image(overlay, "right_flag_path")
    flag_w = max(22, round(min(width, height) * .044))
    flag_h = max(14, round(flag_w * .66))
    node_max_w = max(48, round((safe_right - safe_left) * .31))
    cy = top + banner_h // 2

    dot_r = max(4, round(min(width, height) * .006))
    halo_r = dot_r + max(2, round(min(width, height) * .004))
    halo_w = max(1, round(min(width, height) * .002))
    if left_flag is not None:
        fx = safe_left + pad_x
        _draw_rounded_flag(layer, left_flag, fx, cy - flag_h // 2, flag_w, flag_h, alpha * local)
        draw = ImageDraw.Draw(layer, "RGBA")
        lx_text = fx + flag_w + max(8, round(width * .010))
    else:
        lx = safe_left + pad_x + dot_r
        draw.ellipse((lx - halo_r, cy - halo_r, lx + halo_r, cy + halo_r),
                     outline=secondary_rgb + (round(115 * alpha * local),), width=halo_w)
        draw.ellipse((lx - dot_r, cy - dot_r, lx + dot_r, cy + dot_r),
                     fill=secondary_rgb + (round(255 * alpha * local),))
        lx_text = lx + dot_r + 8
    l_face, l_lines = _fit_text_lines(
        draw, left_label, max_width=max(40, node_max_w - (flag_w if left_flag is not None else 0)), max_lines=2,
        start_size=max(12, round(min(width, height) * .026)),
        minimum_size=max(10, round(min(width, height) * .016)),
    )
    lh = round(l_face.size * 1.14)
    ly = cy - (lh * len(l_lines)) // 2
    left_end_x = lx_text
    for line in l_lines:
        lb = draw.textbbox((0, 0), line, font=l_face)
        draw.text((lx_text, ly - lb[1]), line, font=l_face,
                  fill=(248, 250, 252, round(255 * alpha * local)),
                  stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
        left_end_x = max(left_end_x, lx_text + (lb[2] - lb[0]))
        ly += lh

    right_start_x = safe_right - pad_x
    if right_label:
        if right_flag is not None:
            rfx = safe_right - pad_x - flag_w
            _draw_rounded_flag(layer, right_flag, rfx, cy - flag_h // 2, flag_w, flag_h, alpha * local)
            draw = ImageDraw.Draw(layer, "RGBA")
            rx_text_end = rfx - max(8, round(width * .010))
        else:
            rx = safe_right - pad_x - dot_r
            draw.ellipse((rx - halo_r, cy - halo_r, rx + halo_r, cy + halo_r),
                         outline=accent_rgb + (round(115 * alpha * local),), width=halo_w)
            draw.ellipse((rx - dot_r, cy - dot_r, rx + dot_r, cy + dot_r),
                         fill=accent_rgb + (round(255 * alpha * local),))
            rx_text_end = rx - dot_r - 8
        r_face, r_lines = _fit_text_lines(
            draw, right_label, max_width=max(40, node_max_w - (flag_w if right_flag is not None else 0)), max_lines=2,
            start_size=max(12, round(min(width, height) * .026)),
            minimum_size=max(10, round(min(width, height) * .016)),
        )
        rh = round(r_face.size * 1.14)
        ry = cy - (rh * len(r_lines)) // 2
        for line in r_lines:
            rb = draw.textbbox((0, 0), line, font=r_face)
            rw = rb[2] - rb[0]
            tx = rx_text_end - rw
            right_start_x = min(right_start_x, tx)
            draw.text((tx - rb[0], ry - rb[1]), line, font=r_face,
                      fill=accent_rgb + (round(255 * alpha * local),),
                      stroke_width=1, stroke_fill=(0, 0, 0, round(220 * alpha * local)))
            ry += rh

    bridge_x0 = left_end_x + max(8, round(width * .012))
    bridge_x1 = right_start_x - max(8, round(width * .012))
    if bridge_x1 - bridge_x0 >= 24:
        draw.line((bridge_x0, cy, bridge_x1, cy),
                  fill=secondary_rgb + (round(145 * alpha * local),),
                  width=max(2, round(min(width, height) * .003)))
        phase = (float(overlay.get("_lifetime_t", local)) * 1.75) % 1.0
        for tail_off, tail_scale, tail_a in ((0.12, 0.52, 110), (0.06, 0.72, 175)):
            t_pos = phase - tail_off
            if t_pos >= 0.0:
                tx_p = bridge_x0 + (bridge_x1 - bridge_x0) * t_pos
                tr = max(2, round(min(width, height) * .0055 * tail_scale))
                draw.ellipse((tx_p - tr, cy - tr, tx_p + tr, cy + tr),
                             fill=secondary_rgb + (round(tail_a * alpha * local),))
        px = bridge_x0 + (bridge_x1 - bridge_x0) * phase
        pr = max(4, round(min(width, height) * .0055))
        glow_pr = pr + max(2, round(min(width, height) * .0035))
        draw.ellipse((px - glow_pr, cy - glow_pr, px + glow_pr, cy + glow_pr),
                     fill=accent_rgb + (round(90 * alpha * local),))
        draw.ellipse((px - pr, cy - pr, px + pr, cy + pr),
                     fill=accent_rgb + (round(255 * alpha * local),))
        aw = max(6, round(min(width, height) * .008))
        draw.polygon([(bridge_x1, cy), (bridge_x1 - aw, cy - aw // 2), (bridge_x1 - aw, cy + aw // 2)],
                     fill=accent_rgb + (round(240 * alpha * local),))

    metric = str(overlay.get("metric") or overlay.get("tag") or "").strip().upper()
    if metric and bridge_x1 - bridge_x0 >= 44:
        m_face, m_lines = _fit_text_lines(
            draw, metric, max_width=max(32, bridge_x1 - bridge_x0), max_lines=1,
            start_size=max(10, round(min(width, height) * .019)),
            minimum_size=max(9, round(min(width, height) * .014)),
        )
        mb = draw.textbbox((0, 0), m_lines[0], font=m_face)
        mw = mb[2] - mb[0]
        mx = (bridge_x0 + bridge_x1 - mw) // 2
        draw.text((mx - mb[0], top + max(4, round(banner_h * .12)) - mb[1]),
                  m_lines[0], font=m_face, fill=(241, 245, 245, round(240 * alpha * local)),
                  stroke_width=1, stroke_fill=(0, 0, 0, round(210 * alpha * local)))

    _clip_to_safe_rect(layer, (safe_left, safe_top, safe_right - 1, safe_bottom - 1))
    canvas.alpha_composite(layer)


OVERLAYS = {
    "kinetic_popup": kinetic_popup,
    "data_callout": data_callout,
    "switch_panel": switch_panel,
    "force_vectors": force_vectors,
    "split_screen_chart": split_screen_chart,
    "comparison_bars": comparison_bars,
    "surface_albedo_comparison": surface_albedo_comparison,
    "area_comparison": area_comparison,
    "kinetic_headline": kinetic_headline,
    "semantic_caption": semantic_caption,
    "progress_hud": progress_hud,
    "teaser_strip": teaser_strip,
    "location_data_label": location_data_label,
    "keyword_badge": keyword_badge,
    "map_tape_label": map_tape_label,
    "radial_stat_gauge": radial_stat_gauge,
    "corridor_compare_banner": corridor_compare_banner,
    "tectonic_divergence": tectonic_divergence,
    "scientific_flow_field": scientific_flow_field,
    "timezone_calendar_gag": timezone_calendar_gag,
    "canal_lock_diagram": canal_lock_diagram,
    "editorial_stat_hero": editorial_stat_hero,
    "ocean_depth_profile": ocean_depth_profile,
    "orbital_altitude_diagram": orbital_altitude_diagram,
    "strait_width_caliper": strait_width_caliper,
    "river_confluence_diagram": river_confluence_diagram,
}

ASSET_OVERLAYS = {
    "meme_asset": meme_asset,
    "reference_photo": reference_photo,
    "flag_comparison": flag_comparison,
    "flag_badge": flag_badge,
    "equal_area_comparison": equal_area_comparison,
    "documentary_photo_callout": documentary_photo_callout,
}


def _event_pair(events: list[dict], progress: float, transition_window: float = 0.08) -> tuple[dict, dict | None, float, float]:
    if not events:
        return {"action": "idle"}, None, 0.0, progress
    ordered = sorted(events, key=lambda item: float(item.get("at", 0)))
    current = ordered[0]
    upcoming = None
    for event in ordered[1:]:
        if progress >= float(event.get("at", 0)):
            current = event
        else:
            upcoming = event
            break
    phase_t = max(0.0, progress - float(current.get("at", 0)))
    if upcoming is None:
        return current, None, 0.0, phase_t
    half_win = transition_window * 0.5
    start = float(upcoming.get("at", 0)) - half_win
    blend = smooth((progress - start) / max(0.001, transition_window))
    return current, upcoming, blend, phase_t


def _fallback_actor_image(pose: Image.Image, width: int, scale_y: float,
                         tilt: float, facing: str, warmth: float,
                         light_color: tuple[int, int, int] = (255, 255, 255),
                         light_gain: float = 0.0) -> Image.Image:
    image = pose.resize((width, round(pose.height * width / pose.width * scale_y)), Image.Resampling.LANCZOS)
    if facing == "left":
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if warmth:
        mixed = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, (255, 178, 103)), warmth)
        mixed.putalpha(image.getchannel("A"))
        image = mixed
    if light_gain:
        lit = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, light_color),
                          max(0.0, min(0.35, light_gain)))
        lit.putalpha(image.getchannel("A"))
        image = lit
    image = image.rotate(tilt, Image.Resampling.BICUBIC, expand=True)
    bounds = image.getchannel("A").getbbox()
    return image.crop(bounds) if bounds else image


def compose(background: Image.Image, timeline: dict, folder: Path,
            sprites: dict[str, dict[str, Image.Image]], envelope: list[float],
            frame: int, frame_meta: dict | None = None) -> Image.Image:
    width, height, fps = timeline["width"], timeline["height"], timeline["fps"]
    profile = resolve_quality_profile(timeline)
    canvas = background.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")
    shot = next(shot for shot in timeline["shots"] if shot["start_frame"] <= frame < shot["end_frame"])
    progress = (frame - shot["start_frame"]) / max(1, (shot["end_frame"] - shot["start_frame"]))
    amplitude = envelope[frame]
    frame_meta = frame_meta or {}
    lighting = frame_meta.get("lighting", {})
    light_color = tuple(round(max(0, min(1, value)) * 255)
                        for value in lighting.get("color", [1, 1, 1]))
    light_gain = float(lighting.get("gain", 0))

    map_layer = timeline.get("scene", {}).get("map_layer")
    is_map_shot = shot.get("scene_type") == "map_studio_stage"
    if is_map_shot and not map_layer:
        raise FileNotFoundError(
            f"{shot['id']}: map_studio_stage requires scene.map_layer with a NASA raster asset"
        )
    if is_map_shot and not frame_meta.get("geographic_base_ready"):
        raise RuntimeError(
            "map_studio_stage requires a rendered CINEMATIC_EARTH_CESIUM_V1 base frame; "
            "the legacy flat/zoom map renderer has been removed from production"
        )

    # Render overlays first or after? Overlays stay crisp on top of character/scene.
    positions = timeline["scene"].get("character_positions", {})
    char_prof = profile["character"]
    anim_prof = profile["animation"]

    render_mode = str(timeline.get("scene", {}).get("character_render_mode", "DISABLED")).upper()
    if render_mode != "DISABLED" or shot.get("characters"):
        raise ValueError("NASA map-only compositor rejects character rendering")
    # Legacy actor drawing code below is intentionally unreachable and imports
    # no character renderer. It remains temporarily for old timeline review,
    # while the production path is hard-locked to the map compositor.
    for index, actor in enumerate(()):
        poses = sprites[actor]
        layout = positions.get(actor, {})
        anchor = frame_meta.get("anchors", {}).get(actor)
        if anchor:
            x = width * float(anchor["x"])
            y = height * float(anchor["y"])
            distance = max(0.1, float(anchor["distance"]))
            scale = min(1.5, max(0.68, float(layout.get("reference_distance", distance)) / distance))
        else:
            x = width * float(layout.get("x", 0.28 + index * 0.28))
            y = height * float(layout.get("y", 0.68))
            scale = 1.0
        raw_x, raw_y = x, y
        desired_height = height * float(layout.get("height", .34)) * scale
        if render_mode == "STICKMAN_LIBRARY":
            x, y, library_height = fit_placement(x, y, desired_height, width, height)
        width_px = round(width * float(layout.get("width", 0.19)) * scale)
        current, upcoming, blend, phase_t = _event_pair(
            shot.get("actions", {}).get(actor, []),
            progress,
            float(anim_prof["transition_window"]),
        )
        action = str(current.get("action", "idle"))
        next_action = str(upcoming.get("action", action)) if upcoming else None
        facing = str(current.get("facing", layout.get("facing", "right")))
        warmth = float(current.get("warmth", 0))

        # Grounded contact shadow.
        if anchor:
            blur = max(3, width_px // int(char_prof["contact_shadow_blur_divisor"]))
            radius = width_px * float(char_prof["contact_shadow_width_ratio"])
            pad = round(radius + 3 * blur)
            shadow = Image.new("RGBA", (2 * pad, 2 * pad), (0, 0, 0, 0))
            shadow_draw = ImageDraw.Draw(shadow)
            shadow_draw.ellipse(
                (pad - radius, pad - width_px * 0.048, pad + radius, pad + width_px * 0.048),
                fill=(0, 0, 0, int(char_prof["contact_shadow_alpha"])),
            )
            canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur)),
                                   (round(x - pad), round(y - pad)))

        # Resolve prop target for IK & eye tracking.
        ik_target = None
        look_target = None
        if current.get("target"):
            prop = frame_meta.get("props", {}).get(current["target"])
            if prop:
                pt = (width * float(prop["x"]), height * float(prop["y"]))
                look_target = pt
                if current.get("interaction") == "press" or action in ("press", "reach", "point"):
                    ik_target = pt

        if render_mode == "STICKMAN_LIBRARY":
            identity = timeline.get("scene", {}).get("character_identities", {}).get(actor, {})
            library_audit = render_stickman(
                canvas, character_id=actor, identity=identity, anchor_x=x, anchor_y=y,
                height_px=library_height,
                action=action, phase=phase_t,
                view=str(anchor.get("view", "profile") if anchor else "profile"),
                facing=str(anchor.get("screen_facing", facing) if anchor else facing),
                elevation_deg=float(anchor.get("elevation_deg", 0) if anchor else 0),
                look_target=look_target,
                explicit_view=str(current["view"]) if current.get("view") else None,
            )
            library_audit.update({
                "render_source": "ai_clip_studio.animation.character_art.draw_character_v4",
                "anchor_shift_px": [round(x - raw_x, 2), round(y - raw_y, 2)],
                "action": action,
            })
            frame_meta.setdefault("character_render_audit", {})[actor] = library_audit
            continue

        # Pick canonical reference sprite (prefer rig_base or idle) for identity decomposition.
        ref_sprite = poses.get("rig_base") or poses.get("idle") or next(iter(poses.values()))
        parts = extract_character_parts(ref_sprite, tuple(char_prof["default_ink"]))
        if parts.decomposed:
            render_animated_character(
                canvas=canvas,
                sprite=ref_sprite,
                anchor_x=x,
                anchor_y=y,
                width_px=width_px,
                action=action,
                next_action=next_action,
                blend=blend,
                phase_t=phase_t,
                facing=facing,
                frame=frame,
                fps=fps,
                amplitude=amplitude,
                profile=profile,
                ik_target=ik_target,
                look_target=look_target,
                light_color=light_color,
                light_gain=light_gain,
                warmth=warmth,
                centered=not bool(anchor),
            )
        else:
            # Zero-ghosting hard snap at blend >= 0.5 for non-decomposable custom sprites.
            chosen = next_action if (upcoming and blend >= 0.5) else action
            pose_img = poses.get(chosen, ref_sprite)
            breath = 1.0 + 0.015 * math.sin(2 * math.pi * frame / max(1, fps) * 0.85) + 0.016 * amplitude
            tilt = 1.3 * math.sin(frame / max(1, fps) * 2) + 2.0 * amplitude
            actor_img = _fallback_actor_image(pose_img, width_px, breath, tilt, facing, warmth, light_color, light_gain)
            top = y - actor_img.height if anchor else y - actor_img.height / 2
            canvas.alpha_composite(actor_img, (round(x - actor_img.width / 2), round(top)))

        # Subtle interactive contact glow at prop when pressing/activating.
        if ik_target is not None and action in ("press", "point"):
            px, py = ik_target
            contact = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            c_draw = ImageDraw.Draw(contact)
            pulse = 1.0 + 0.28 * math.sin(frame * 0.4)
            radius = width * 0.011 * pulse
            c_draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                           fill=(91, 239, 235, 165))
            canvas.alpha_composite(contact.filter(ImageFilter.GaussianBlur(width * 0.007)))

    preset_cfg = timeline.get("preset_config") or {}
    is_v23 = bool(preset_cfg.get("enable_v23")) or str(timeline.get("editorial_mode") or "") == "v23_story_performance"
    if preset_cfg.get("map_visuals"):
        canvas = apply_map_depth_grade(
            canvas, preset_cfg.get("map_visuals"),
            progress=progress, frame_idx=frame, fps=fps,
        )
    if is_v23:
        from engine.v23.render_layers import render_v23_pre_overlays
        canvas = render_v23_pre_overlays(canvas, timeline, shot, frame=frame, fps=fps, shot_progress=progress)
    anim_cfg = preset_cfg.get("animation") or {}
    if anim_cfg.get("camera_micro_shake"):
        punch_t: float | None = None
        for ov in shot.get("overlays", []):
            ov_kind = ov.get("type")
            if ov_kind in {"data_callout", "keyword_badge", "radial_stat_gauge", "kinetic_headline"}:
                ov_delay = float(ov.get("delay", 0.12))
                dt = progress - ov_delay
                if 0.0 <= dt <= 0.09 and (punch_t is None or dt < punch_t):
                    punch_t = dt
        if punch_t is not None:
            sw = max(width + 4, round(width * 1.018))
            sh = max(height + 4, round(height * 1.018))
            decay = max(0.0, 1.0 - punch_t / 0.09) ** 2
            max_dx = max(1, (sw - width) // 2 - 1)
            max_dy = max(1, (sh - height) // 2 - 1)
            dx = round(math.sin(punch_t * 95.0 + 0.35) * max_dx * 0.72 * decay)
            dy = round(math.cos(punch_t * 78.0) * max_dy * 0.65 * decay)
            cx0 = max(0, min(sw - width, (sw - width) // 2 + dx))
            cy0 = max(0, min(sh - height, (sh - height) // 2 + dy))
            canvas = canvas.resize((sw, sh), Image.Resampling.BILINEAR).crop((cx0, cy0, cx0 + width, cy0 + height))

    typo_cfg = preset_cfg.get("typography") or {}
    overlay_prof = preset_cfg.get("overlay_profile") or {}
    subtitles_enabled = True if "overlay_profile" not in preset_cfg else bool(overlay_prof.get("subtitles", False))
    progress_hud_enabled = True if "overlay_profile" not in preset_cfg else bool(overlay_prof.get("show_progress_hud", True))
    preset_style = {}
    art_dir_name = str(
        preset_cfg.get("art_direction_profile")
        or overlay_prof.get("art_direction_profile")
        or ""
    ).strip().lower()
    if typo_cfg or overlay_prof or art_dir_name:
        palette = typo_cfg.get("palette") or {}
        preset_style = {
            "mode": typo_cfg.get("mode", ""),
            "art_direction": art_dir_name,
            "preserve_case": bool(typo_cfg.get("preserve_case", False)),
            "stroke_width_px": typo_cfg.get("stroke_width_px", 3),
            "drop_shadow": typo_cfg.get("drop_shadow"),
            "backdrop_blur_radius": typo_cfg.get("backdrop_blur_radius", 0),
            "backdrop_box_alpha": typo_cfg.get("backdrop_box_alpha", 215),
            "karaoke_highlight": bool(typo_cfg.get("karaoke_highlight", False)),
            "badge_icons": bool(overlay_prof.get("badge_icons", True)),
            "segmented_hud": bool(overlay_prof.get("segmented_hud", True)),
            "compact_hud": bool(overlay_prof.get("compact_hud", False)),
            "primary_color": palette.get("primary"),
            "accent_color": palette.get("accent"),
            "secondary_color": palette.get("secondary"),
            "surface_color": palette.get("surface"),
        }

    for overlay in shot.get("overlays", []):
        kind = overlay.get("type")
        if kind == "semantic_caption" and not subtitles_enabled:
            continue
        if kind == "progress_hud" and not progress_hud_enabled:
            continue
        if kind not in OVERLAYS and kind not in ASSET_OVERLAYS:
            raise ValueError(f"unsupported overlay type: {kind}")
        # The opening headline must be readable during the hook, not spend
        # the first second half-transparent over a moving globe.
        default_delay = 0.02 if kind == "kinetic_popup" else 0.12
        default_reveal = 0.10 if kind == "kinetic_popup" else 0.18
        delay = float(overlay.get("delay", default_delay))
        end = float(overlay.get("end", 1.0))
        span = max(0.005, end - delay)
        reveal_duration = max(0.01, min(float(overlay.get("reveal", default_reveal)), span * 0.30))
        reveal = (progress - delay) / reveal_duration
        shot_seconds = max(1.0, float(int(shot["end_frame"]) - int(shot["start_frame"])) / max(1, int(fps)))
        default_exit = max(0.08, min(0.24, 0.34 / shot_seconds))
        exit_duration = max(0.06, min(max(float(overlay.get("exit", default_exit)), default_exit), span * 0.32))
        transition_out = str(overlay.get("transition_out", "")).lower()
        if transition_out in {"hold", "persistent", "match_cut_to_map"}:
            if end >= 0.99:
                opacity = smooth(reveal) if progress <= 1.001 else 0.0
            else:
                opacity = smooth(reveal) * smooth((end - progress) / exit_duration)
        else:
            opacity = smooth(reveal) * smooth((end - progress) / exit_duration)
        if opacity > 0:
            default_easing = (
                anim_cfg.get("popup_easing", "easeOutBack")
                if kind in {"data_callout", "kinetic_popup", "radial_stat_gauge", "kinetic_headline", "corridor_compare_banner", "meme_asset"}
                else anim_cfg.get("icon_easing", "spring")
                if kind in {"keyword_badge", "map_tape_label"}
                else anim_cfg.get("camera_easing", "easeInOutCubic")
            ) if anim_cfg else "smoothstep"
            easing_name = str(overlay.get("easing", default_easing))
            overshoot = float(anim_cfg.get("overshoot", 1.15)) if anim_cfg else 1.15
            motion_t = motion_ease(reveal, easing_name, overshoot=1.0 + (overshoot - 1.0) * 6.0)
            render_overlay = dict(overlay)
            if preset_style and "style" not in render_overlay:
                render_overlay["style"] = preset_style
            if art_dir_name and "art_direction" not in render_overlay:
                render_overlay["art_direction"] = art_dir_name
            if preset_style.get("preserve_case") and "preserve_case" not in render_overlay:
                render_overlay["preserve_case"] = True
            render_overlay["_episode_folder"] = str(folder)
            lifetime_t = max(0.0, min(1.0, (progress - delay) / max(.001, end - delay)))
            render_overlay["_lifetime_t"] = lifetime_t
            if kind == "semantic_caption" and envelope:
                shot_len = max(1, int(shot["end_frame"]) - int(shot["start_frame"]))
                ov_s = max(0, min(len(envelope) - 1, int(shot["start_frame"]) + int(delay * shot_len)))
                ov_e = max(ov_s + 1, min(len(envelope), int(shot["start_frame"]) + int(end * shot_len)))
                cur_f = max(ov_s, min(ov_e, frame + 1))
                if ov_e - ov_s >= 2 and len(envelope) >= ov_e:
                    weights = [0.18 + max(0.0, float(v)) for v in envelope[ov_s:ov_e]]
                    total_w = sum(weights)
                    done_w = sum(weights[: max(0, cur_f - ov_s)])
                    render_overlay["_word_progress"] = max(0.0, min(1.0, done_w / max(1e-6, total_w)))
                else:
                    render_overlay["_word_progress"] = lifetime_t
            if kind in ASSET_OVERLAYS:
                ASSET_OVERLAYS[kind](canvas, folder, render_overlay, motion_t, opacity)
            else:
                OVERLAYS[kind](canvas, render_overlay, motion_t, opacity, profile)

    if is_v23:
        from engine.v23.render_layers import render_v23_post_overlays
        canvas = render_v23_post_overlays(
            canvas, timeline, shot,
            frame=frame, fps=fps, shot_progress=progress, envelope=envelope,
        )

    return canvas.convert("RGB")
