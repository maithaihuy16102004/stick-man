"""Country Flag 3-Mode System (attach_country, moving_flag, pin_flag) across 195+ Countries."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw

from ..map_tiles_and_osm import (
    GLOBAL_FLAGS_DIR,
    ROOT,
    _load_flag_thumb,
    _load_natural_earth_index,
    compute_zoom_gated_flag_alpha,
    resolve_country_iso_spec,
)
from ..tokens import clamp01, clip_to_safe_rect, resolve_color, safe_rect, smoothstep

FLAG_MODES: tuple[str, ...] = ("attach_country", "moving_flag", "pin_flag")
CACHE_FLAGS_DIR = ROOT / "cache" / "mapeffect_flags"

# Crisp flagship tricolor/cross patterns so offline environments can resolve 195+ countries cleanly
_KNOWN_TRI_PATTERNS: dict[str, tuple[str, tuple[tuple[int, int, int], ...]]] = {
    "DEU": ("h", ((17, 24, 39), (221, 0, 0), (255, 206, 0))),
    "FRA": ("v", ((0, 85, 164), (255, 255, 255), (239, 65, 53))),
    "ITA": ("v", ((0, 146, 70), (255, 255, 255), (206, 43, 55))),
    "BEL": ("v", ((17, 24, 39), (253, 218, 36), (239, 51, 64))),
    "NLD": ("h", ((174, 28, 40), (255, 255, 255), (33, 70, 139))),
    "RUS": ("h", ((255, 255, 255), (0, 57, 166), (213, 43, 30))),
    "UKR": ("h", ((0, 87, 183), (255, 215, 0))),
    "POL": ("h", ((255, 255, 255), (220, 20, 60))),
    "IDN": ("h", ((206, 17, 38), (255, 255, 255))),
    "SGP": ("h", ((239, 51, 64), (255, 255, 255))),
    "THA": ("h", ((165, 25, 49), (244, 245, 248), (45, 42, 74), (244, 245, 248), (165, 25, 49))),
    "JPN": ("disc", ((255, 255, 255), (188, 0, 45))),
    "CHN": ("solid", ((238, 28, 37), (255, 255, 0))),
    "GBR": ("cross", ((1, 33, 105), (255, 255, 255), (200, 16, 46))),
    "CAN": ("v", ((216, 6, 33), (255, 255, 255), (216, 6, 33))),
    "ESP": ("h", ((170, 21, 27), (241, 191, 0), (170, 21, 27))),
    "DNK": ("cross", ((200, 16, 46), (255, 255, 255), (255, 255, 255))),
    "NOR": ("cross", ((186, 12, 47), (255, 255, 255), (0, 32, 91))),
    "SWE": ("cross", ((0, 106, 167), (254, 204, 2), (254, 204, 2))),
}


def resolve_country_flag_png(country_iso: str) -> Path | None:
    """Resolve an ISO-3 country flag PNG from assets/flags/ or auto-synthesize deterministic cached badge PNG."""
    code = str(country_iso or "").strip().upper()
    if not code or len(code) != 3 or code in {"INT", "INTL", "GLB", "WRD", "EAR"}:
        return None
    direct = GLOBAL_FLAGS_DIR / f"{code}.png"
    if direct.is_file():
        return direct
    ne = _load_natural_earth_index()
    if code not in ne and code not in _KNOWN_TRI_PATTERNS:
        return None
    CACHE_FLAGS_DIR.mkdir(parents=True, exist_ok=True)
    cached = CACHE_FLAGS_DIR / f"{code}.png"
    if cached.is_file():
        return cached

    w, h = 192, 128
    im = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    drw = ImageDraw.Draw(im, "RGBA")
    pat = _KNOWN_TRI_PATTERNS.get(code)
    if pat is not None:
        kind, cols = pat
        if kind == "h":
            step = h / max(1, len(cols))
            for i, col in enumerate(cols):
                drw.rectangle((0, round(i * step), w, round((i + 1) * step)), fill=(*col, 255))
        elif kind == "v":
            step = w / max(1, len(cols))
            for i, col in enumerate(cols):
                drw.rectangle((round(i * step), 0, round((i + 1) * step), h), fill=(*col, 255))
        elif kind == "disc":
            drw.rectangle((0, 0, w, h), fill=(*cols[0], 255))
            r = round(h * 0.30)
            drw.ellipse((w * 0.5 - r, h * 0.5 - r, w * 0.5 + r, h * 0.5 + r), fill=(*cols[1], 255))
        elif kind == "cross":
            drw.rectangle((0, 0, w, h), fill=(*cols[0], 255))
            cx_f = round(w * 0.38)
            drw.rectangle((cx_f - 14, 0, cx_f + 14, h), fill=(*cols[1], 255))
            drw.rectangle((0, h // 2 - 14, w, h // 2 + 14), fill=(*cols[1], 255))
            drw.rectangle((cx_f - 8, 0, cx_f + 8, h), fill=(*cols[2], 255))
            drw.rectangle((0, h // 2 - 8, w, h // 2 + 8), fill=(*cols[2], 255))
        else:
            drw.rectangle((0, 0, w, h), fill=(*cols[0], 255))
            drw.ellipse((20, 20, 48, 48), fill=(*cols[1], 255))
    else:
        seed = sum((idx + 1) * ord(ch) for idx, ch in enumerate(code))
        palette = (
            (30, 64, 175), (220, 38, 38), (22, 163, 74), (245, 158, 11),
            (14, 116, 144), (248, 250, 252), (17, 24, 39), (56, 189, 248),
        )
        c0 = palette[seed % len(palette)]
        c1 = palette[(seed * 3 + 1) % len(palette)]
        c2 = palette[(seed * 5 + 2) % len(palette)]
        drw.rectangle((0, 0, w, h // 3), fill=(*c0, 255))
        drw.rectangle((0, h // 3, w, (2 * h) // 3), fill=(*c1, 255))
        drw.rectangle((0, (2 * h) // 3, w, h), fill=(*c2, 255))
    im.save(cached, format="PNG")
    return cached


def list_supported_flag_countries() -> list[str]:
    """Return sorted list of all 195+ resolvable ISO-3 country codes from Natural Earth + assets/flags."""
    codes = set(_load_natural_earth_index().keys())
    if GLOBAL_FLAGS_DIR.is_dir():
        codes.update(p.stem.upper() for p in GLOBAL_FLAGS_DIR.glob("*.png") if len(p.stem) == 3)
    return sorted(codes)


def build_attach_country_polygon_spec(
    country_iso: str,
    *,
    cur_zoom: float = 5.0,
    base_alpha: float = 0.48,
    color: str = "cyan",
    allow_vn_archipelagos: bool = False,
) -> dict[str, Any] | None:
    """Mode 1 (attach_country): build polygon fill spec obeying zoom <= 8.5 -> 0.48, 8.5..9.0 fade, >9.0 -> 0.0."""
    code = str(country_iso or "").strip().upper()
    ne_spec = resolve_country_iso_spec(code)
    if ne_spec is None:
        return None
    gated_a = compute_zoom_gated_flag_alpha(cur_zoom, base_alpha)
    is_vn = code == "VNM"
    eff_flag = bool(gated_a > 1e-4 and (not is_vn or allow_vn_archipelagos))
    return {
        "id": code,
        "osm_id": code,
        "flag_fill": eff_flag,
        "flag_alpha": round(gated_a, 4),
        "color": color,
        "focus": True,
        "glow": True,
        **({"show_sovereign_archipelagos": bool(allow_vn_archipelagos), "show_flag_fill_on_zoom": bool(allow_vn_archipelagos)} if is_vn else {}),
    }


def _sample_geo_pose(
    points: list[tuple[float, float]],
    u: float,
    project_fn: Callable[[float, float], tuple[float, float]],
) -> tuple[tuple[float, float], float, list[tuple[float, float]]]:
    spts = [project_fn(float(p[0]), float(p[1])) for p in points if len(p) >= 2]
    if len(spts) < 2:
        p0 = spts[0] if spts else (0.0, 0.0)
        return p0, 0.0, spts
    segs: list[tuple[tuple[float, float], tuple[float, float], float]] = []
    tot = 0.0
    for a, b in zip(spts[:-1], spts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        segs.append((a, b, d))
        tot += d
    if tot <= 1e-4:
        return spts[0], 0.0, spts
    target = clamp01(u) * tot
    acc = 0.0
    for a, b, d in segs:
        if d <= 1e-6:
            continue
        if acc + d >= target or a is segs[-1][0]:
            loc = max(0.0, min(1.0, (target - acc) / d))
            px = a[0] + (b[0] - a[0]) * loc
            py = a[1] + (b[1] - a[1]) * loc
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            return (px, py), ang, spts
        acc += d
    return spts[-1], math.atan2(spts[-1][1] - spts[-2][1], spts[-1][0] - spts[-2][0]), spts


def render_moving_flag_on_route(
    canvas: Image.Image,
    size: tuple[int, int],
    flag_cfg: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Mode 2 (moving_flag): animate crisp circular national flag traveling along route/arrow coordinates."""
    pts_raw = flag_cfg.get("points") or flag_cfg.get("route") or []
    if len(pts_raw) < 2:
        return
    iso3 = str(flag_cfg.get("country_iso") or flag_cfg.get("iso3") or "").strip().upper()
    fpng = resolve_country_flag_png(iso3)
    if fpng is None:
        return
    delay = float(flag_cfg.get("delay", 0.06))
    dur = max(0.10, float(flag_cfg.get("duration", 0.65)))
    u = smoothstep((t_shot - delay) / dur)
    if u <= 0.01:
        return
    geo_pts = [(float(p[0]), float(p[1])) for p in pts_raw]
    if visible_fn is not None:
        vis_pts = [p for p in geo_pts if visible_fn(p[0], p[1])]
        if len(vis_pts) < 2:
            return
        geo_pts = vis_pts
    head_xy, head_ang, _ = _sample_geo_pose(geo_pts, u, project_fn)
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    d_px = max(24, min(68, round(w * float(flag_cfg.get("size_ratio", 0.052)))))
    medallion = _load_flag_thumb(str(fpng), d_px, dark_ring=False)
    if medallion is None:
        return
    # Luminous motion slipstream behind the moving flag
    ca, sa = math.cos(head_ang), math.sin(head_ang)
    col = resolve_color(flag_cfg.get("color"), (56, 189, 248))
    tail_end = (head_xy[0] - ca * d_px * 1.15, head_xy[1] - sa * d_px * 1.15)
    drw.line([tail_end, head_xy], fill=(col[0], col[1], col[2], 140), width=max(4, d_px // 5))
    drw.line([tail_end, head_xy], fill=(255, 255, 255, 220), width=max(2, d_px // 10))
    # Soft ground contact shadow + flag medallion
    sh_r = d_px * 0.44
    drw.ellipse((head_xy[0] - sh_r + 3, head_xy[1] - sh_r * 0.5 + 8, head_xy[0] + sh_r + 3, head_xy[1] + sh_r * 0.5 + 8), fill=(4, 8, 16, 130))
    layer.alpha_composite(medallion, (round(head_xy[0] - d_px * 0.5), round(head_xy[1] - d_px * 0.5)))
    clip_to_safe_rect(layer, safe_rect(size))
    canvas.alpha_composite(layer)


def render_pin_flag_at_coord(
    canvas: Image.Image,
    size: tuple[int, int],
    flag_cfg: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Mode 3 (pin_flag): pin iso-3 country flag medallion onto geographic coordinate with flagpole shadow."""
    if "lon" not in flag_cfg or "lat" not in flag_cfg:
        return
    lon, lat = float(flag_cfg["lon"]), float(flag_cfg["lat"])
    if visible_fn is not None and not visible_fn(lon, lat):
        return
    iso3 = str(flag_cfg.get("country_iso") or flag_cfg.get("iso3") or "").strip().upper()
    fpng = resolve_country_flag_png(iso3)
    if fpng is None:
        return
    alpha_u = smoothstep((t_shot - float(flag_cfg.get("delay", 0.05))) / 0.16)
    if alpha_u <= 0.02:
        return
    w, h = size
    sx, sy = project_fn(lon, lat)
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    if not (safe_l - 20 <= sx <= safe_r + 20 and safe_t - 20 <= sy <= safe_b + 20):
        return
    d_px = max(24, min(64, round(w * float(flag_cfg.get("size_ratio", 0.050)))))
    medallion = _load_flag_thumb(str(fpng), d_px, dark_ring=False)
    if medallion is None:
        return
    if alpha_u < 0.99:
        m_copy = medallion.copy()
        m_copy.putalpha(m_copy.getchannel("A").point(lambda p: round(p * alpha_u)))
        medallion = m_copy

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    pole_h = max(14, round(d_px * 0.72))
    # Sun-directional ground shadow along pole + ground base dot
    drw.polygon([(sx, sy), (sx + pole_h * 0.65, sy + pole_h * 0.25), (sx + pole_h * 0.60, sy + pole_h * 0.30)], fill=(4, 8, 16, round(130 * alpha_u)))
    drw.line([(sx, sy), (sx, sy - pole_h)], fill=(248, 250, 252, round(240 * alpha_u)), width=max(2, round(w * 0.0028)))
    drw.ellipse((sx - 4, sy - 4, sx + 4, sy + 4), fill=(250, 204, 21, round(250 * alpha_u)))
    layer.alpha_composite(medallion, (round(sx - d_px * 0.5), round(sy - pole_h - d_px * 0.5)))
    clip_to_safe_rect(layer, safe_rect(size))
    canvas.alpha_composite(layer)


def render_country_flags_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    flags_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Render per-shot moving_flag and pin_flag items (attach_country is zoom-gated in L2 polygon pipeline)."""
    for fcfg in flags_cfg or []:
        if not isinstance(fcfg, dict):
            continue
        mode = str(fcfg.get("mode") or "pin_flag").strip().lower()
        if mode == "moving_flag":
            render_moving_flag_on_route(canvas, size, fcfg, project_fn, t_shot, visible_fn=visible_fn)
        elif mode == "pin_flag":
            render_pin_flag_at_coord(canvas, size, fcfg, project_fn, t_shot, visible_fn=visible_fn)
