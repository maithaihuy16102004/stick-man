"""Geo-Locked 3D Weather Effects (may_giong_set, mua, nang_mua, lua_khoi, may_troi) in point/circle/polygon regions."""
from __future__ import annotations

import math
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFilter

from ..tokens import clip_to_safe_rect, safe_rect, smoothstep
from engine.entity_3d.visual_context import weather_allowed

WEATHER_PRESETS: tuple[str, ...] = (
    "may_giong_set",
    "mua",
    "nang_mua",
    "lua_khoi",
    "may_troi",
    "tuyet",
    "suong_mu",
    "bao_xoay",
)
EXTRA_GEO_FX_PRESETS: tuple[str, ...] = ("dong_song", "song_bien")

WEATHER_REGION_TYPES: tuple[str, ...] = ("point", "circle", "polygon")


def _circle_geo_points(lon: float, lat: float, radius_km: float, steps: int = 32) -> list[tuple[float, float]]:
    r_km = max(2.0, float(radius_km))
    d_lat = r_km / 111.32
    d_lon = r_km / max(18.0, 111.32 * math.cos(math.radians(max(-80.0, min(80.0, lat)))))
    return [
        (lon + d_lon * math.cos(i * math.tau / steps), lat + d_lat * math.sin(i * math.tau / steps))
        for i in range(steps)
    ]


def _resolve_region_screen_poly(
    wcfg: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    size: tuple[int, int],
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> tuple[list[tuple[float, float]], tuple[float, float], float] | None:
    rtype = str(wcfg.get("region_type") or ("polygon" if wcfg.get("points") else ("circle" if wcfg.get("radius_km") else "point"))).strip().lower()
    if rtype == "polygon" and isinstance(wcfg.get("points"), list) and len(wcfg["points"]) >= 3:
        geo = [(float(p[0]), float(p[1])) for p in wcfg["points"]]
    else:
        ctr = wcfg.get("center") or [wcfg.get("lon", 0.0), wcfg.get("lat", 0.0)]
        clon, clat = float(ctr[0]), float(ctr[1])
        if visible_fn is not None and not visible_fn(clon, clat):
            return None
        r_km = float(wcfg.get("radius_km", 85.0 if rtype == "circle" else 42.0))
        geo = _circle_geo_points(clon, clat, r_km, steps=28)

    if visible_fn is not None:
        pts = [project_fn(ln, lt) for ln, lt in geo if visible_fn(ln, lt)]
    else:
        pts = [project_fn(ln, lt) for ln, lt in geo]
    if len(pts) < 3:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    rad = max(14.0, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys)))
    return pts, (cx, cy), rad


MAX_WEATHER_OPACITY = 0.30


def render_geo_locked_weather_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    weather_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
    narration: str | None = None,
    protected_boxes: list[tuple[float, float, float, float]] | None = None,
) -> None:
    """Render L3 geo-locked atmospheric / hazard overlays tightly pinned to geographic coordinates under 3D camera."""
    if not weather_cfg:
        return
    w, h = size
    out_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    for idx, wc in enumerate(weather_cfg):
        if not isinstance(wc, dict):
            continue
        if narration is not None and not weather_allowed(wc, narration)[0]:
            continue
        kind = str(wc.get("kind") or wc.get("preset") or "may_troi").strip().lower()
        if kind not in WEATHER_PRESETS and kind not in EXTRA_GEO_FX_PRESETS:
            kind = "may_troi"
        delay = float(wc.get("delay", 0.05))
        alpha_u = smoothstep((t_shot - delay) / 0.18) * float(wc.get("intensity", 1.0))
        alpha_u = max(0.0, min(1.0, alpha_u))
        if kind in {"mua", "nang_mua", "may_troi", "may_giong_set", "suong_mu", "song_bien", "tuyet", "bao_xoay"}:
            alpha_u = min(alpha_u, MAX_WEATHER_OPACITY)
        if alpha_u <= 0.02:
            continue

        resolved = _resolve_region_screen_poly(wc, project_fn, size, visible_fn=visible_fn)
        if resolved is None:
            continue
        poly_pts, (cx, cy), rad = resolved
        xs = [p[0] for p in poly_pts]
        ys = [p[1] for p in poly_pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)

        # Clip mask keeps all particles/clouds strictly inside geo-locked shape
        region_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        rd = ImageDraw.Draw(region_layer, "RGBA")

        if kind in {"may_giong_set", "may_troi"}:
            # Dark storm deck or bright drifting cumulus clouds
            cloud_col = (71, 85, 105) if kind == "may_giong_set" else (241, 245, 249)
            fill_tint = (30, 41, 59, round(70 * alpha_u)) if kind == "may_giong_set" else (148, 163, 184, round(38 * alpha_u))
            rd.polygon(poly_pts, fill=fill_tint)
            drift_x = math.sin(t_shot * math.tau * 0.06 + idx) * rad * 0.08
            for k in range(5):
                ang = k * (math.tau / 5.0) + t_shot * 0.04
                px = cx + math.cos(ang) * rad * 0.34 + drift_x
                py = cy + math.sin(ang) * rad * 0.20
                rx_c, ry_c = max(12.0, rad * 0.38), max(8.0, rad * 0.22)
                rd.ellipse((px - rx_c, py - ry_c, px + rx_c, py + ry_c), fill=(cloud_col[0], cloud_col[1], cloud_col[2], round(135 * alpha_u)))
            if kind == "may_giong_set":
                # Animated jagged lightning bolt flashing periodically inside storm zone
                flash_p = ((t_shot * 2.1 + idx * 0.37) % 1.0)
                if flash_p < 0.45:
                    fa = round(235 * (1.0 - flash_p / 0.45) * alpha_u)
                    bx0, by0 = cx - rad * 0.08 + drift_x * 0.5, cy - rad * 0.22
                    bolt = [
                        (bx0, by0),
                        (bx0 + rad * 0.16, by0 + rad * 0.20),
                        (bx0 - rad * 0.05, by0 + rad * 0.22),
                        (bx0 + rad * 0.12, by0 + rad * 0.48),
                    ]
                    rd.line(bolt, fill=(250, 204, 21, round(fa * 0.75)), width=6, joint="curve")
                    rd.line(bolt, fill=(255, 255, 255, fa), width=2, joint="curve")

        elif kind in {"mua", "nang_mua"}:
            base_c = (56, 189, 248) if kind == "mua" else (250, 204, 21)
            rd.polygon(poly_pts, fill=(base_c[0], base_c[1], base_c[2], round((48 if kind == "mua" else 34) * alpha_u)))
            if kind == "nang_mua":
                # Golden diagonal sunbeams intersecting light rain
                for bi in range(3):
                    sx = x0 + (x1 - x0) * (0.22 + 0.26 * bi)
                    rd.polygon(
                        [(sx - 6, y0), (sx + 10, y0), (sx + 36, y1), (sx + 12, y1)],
                        fill=(254, 240, 138, round(58 * alpha_u)),
                    )
            n_drops = 14
            for di in range(n_drops):
                fx = 0.12 + ((di * 37) % 76) / 100.0
                fy = ((di * 0.17 + t_shot * 1.45) % 0.86) + 0.04
                px = x0 + (x1 - x0) * fx
                py = y0 + (y1 - y0) * fy
                dlen = max(8.0, rad * 0.18)
                rd.line([(px, py), (px - dlen * 0.35, py + dlen)], fill=(125, 211, 252, round(195 * alpha_u)), width=2)

        elif kind == "lua_khoi":
            eff_r = rad
            if wc.get("size_ratio") is not None:
                eff_r = max(22.0, min(rad, w * float(wc["size_ratio"]) * 0.72))
            is_point_fire = str(wc.get("region_type") or "").lower() == "point" or wc.get("size_ratio") is not None
            if is_point_fire:
                for k_f, (f_r, f_col, f_a) in enumerate((
                    (1.45, (185, 28, 28), 64),
                    (1.02, (239, 68, 68), 118),
                    (0.68, (249, 115, 22), 185),
                )):
                    rx_p, ry_p = eff_r * f_r * 1.05, eff_r * f_r * 0.80
                    rd.ellipse(
                        (cx - rx_p, cy - ry_p, cx + rx_p, cy + ry_p),
                        fill=(f_col[0], f_col[1], f_col[2], round(f_a * alpha_u)),
                    )
            else:
                rd.polygon(poly_pts, fill=(239, 68, 68, round(58 * alpha_u)), outline=(249, 115, 22, round(155 * alpha_u)), width=2)
            # Ember glow + rising dark-soot/amber smoke puffs
            for ei in range(8):
                ph = (t_shot * 1.15 + ei * 0.14) % 1.0
                px = cx + math.sin(ei * 2.2 + t_shot * 2.1) * eff_r * 0.34
                py = cy + eff_r * (0.14 - ph * 0.92)
                er = max(7.0, eff_r * (0.22 + 0.18 * ph))
                col_s = (249, 115, 22) if ph < 0.42 else ((51, 65, 85) if ph < 0.72 else (30, 41, 59))
                rd.ellipse((px - er, py - er * 0.76, px + er, py + er * 0.76), fill=(col_s[0], col_s[1], col_s[2], round((205 * (1.0 - ph * 0.88)) * alpha_u)))
            # Twin flicker flame tongues + incandescent core
            for dx_t, dy_t, sc_t in ((-0.16, -0.18, 0.34), (0.18, -0.10, 0.28)):
                frx, fry = max(6.0, eff_r * sc_t * 0.75), max(8.0, eff_r * sc_t * 1.15)
                fx_c = cx + eff_r * dx_t + math.sin(t_shot * 11.0 + dx_t * 5.0) * 2.5
                fy_c = cy + eff_r * dy_t
                rd.ellipse((fx_c - frx, fy_c - fry, fx_c + frx, fy_c + fry), fill=(251, 146, 60, round(220 * alpha_u)))
            cr = max(9.0, eff_r * (0.34 + 0.05 * math.sin(t_shot * 8.0)))
            rd.ellipse((cx - cr, cy - cr * 0.78, cx + cr, cy + cr * 0.78), fill=(254, 240, 138, round(235 * alpha_u)))

        elif kind == "dong_song":
            # MapEffect "Dòng sông": illuminated blue-silver current ribbons & specular shimmer along river bend
            bw = max(24.0, x1 - x0)
            bh = max(24.0, y1 - y0)
            bend_pts: list[tuple[float, float]] = []
            for si in range(25):
                u_s = si / 24.0
                px = x0 + bw * (0.12 + 0.76 * u_s) + math.sin(u_s * math.pi * 2.1) * bw * 0.14
                py = y0 + bh * (0.18 + 0.64 * u_s) - math.cos(u_s * math.pi * 1.6) * bh * 0.10
                bend_pts.append((px, py))
            lw_outer = max(6, round(w * 0.014))
            lw_core = max(2, round(w * 0.005))
            rd.line(bend_pts, fill=(14, 165, 233, round(115 * alpha_u)), width=lw_outer, joint="curve")
            rd.line(bend_pts, fill=(186, 230, 253, round(205 * alpha_u)), width=lw_core, joint="curve")
            for pi_s in range(5):
                u_dot = ((t_shot * 0.85 + pi_s * 0.20) % 1.0) * (len(bend_pts) - 1)
                idx0 = int(u_dot)
                idx1 = min(len(bend_pts) - 1, idx0 + 1)
                frac = u_dot - idx0
                sx = bend_pts[idx0][0] * (1.0 - frac) + bend_pts[idx1][0] * frac
                sy = bend_pts[idx0][1] * (1.0 - frac) + bend_pts[idx1][1] * frac
                rd.ellipse((sx - 5, sy - 3, sx + 5, sy + 3), fill=(240, 249, 255, round(235 * alpha_u)))

        elif kind == "song_bien":
            alpha_u = min(alpha_u, 0.30)
            # MapEffect "Sóng biển": translucent turquoise coastal sheen + rolling silver-aqua wave crests
            rd.polygon(poly_pts, fill=(14, 116, 144, round(38 * alpha_u)))
            bw = max(24.0, x1 - x0)
            bh = max(24.0, y1 - y0)
            lw_crest = max(2, round(w * 0.0042))
            for wi in range(5):
                u_band = 0.16 + 0.16 * wi
                drift_x = math.sin(t_shot * math.tau * 0.45 + wi * 1.1) * bw * 0.045
                drift_y = math.cos(t_shot * math.tau * 0.35 + wi * 0.9) * bh * 0.025
                w_pts: list[tuple[float, float]] = []
                for si in range(15):
                    u_s = si / 14.0
                    px = x0 + bw * (0.08 + 0.84 * u_s) + drift_x
                    py = y0 + bh * u_band + math.sin(u_s * math.pi * 3.0 + t_shot * 3.2 + wi) * max(3.0, bh * 0.032) + drift_y
                    w_pts.append((px, py))
                rd.line(w_pts, fill=(56, 189, 248, round(155 * alpha_u)), width=lw_crest + 2, joint="curve")
            region_layer = region_layer.filter(ImageFilter.GaussianBlur(max(1.0, w * 0.002)))

        elif kind == "tuyet":
            rd.polygon(poly_pts, fill=(186, 230, 253, round(38 * alpha_u)))
            for fi in range(18):
                fx = 0.10 + ((fi * 29) % 80) / 100.0 + math.sin(t_shot * 3.0 + fi) * 0.03
                fy = ((fi * 0.13 + t_shot * 0.85) % 0.88) + 0.04
                px = x0 + (x1 - x0) * fx
                py = y0 + (y1 - y0) * fy
                fr = max(2.0, rad * 0.035)
                rd.ellipse((px - fr, py - fr, px + fr, py + fr), fill=(248, 250, 252, round(225 * alpha_u)))

        elif kind == "suong_mu":
            rd.polygon(poly_pts, fill=(203, 213, 225, round(52 * alpha_u)))
            for bi in range(4):
                shift = math.sin(t_shot * math.tau * 0.4 + bi) * rad * 0.22
                by = y0 + (y1 - y0) * (0.22 + 0.18 * bi)
                rx_f, ry_f = max(14.0, rad * 0.62), max(8.0, rad * 0.18)
                rd.ellipse((cx + shift - rx_f, by - ry_f, cx + shift + rx_f, by + ry_f), fill=(226, 232, 240, round(92 * alpha_u)))

        elif kind == "bao_xoay":
            rd.polygon(poly_pts, fill=(14, 116, 144, round(56 * alpha_u)))
            ang0 = t_shot * math.tau * 1.4
            for arm in range(3):
                pts_a: list[tuple[float, float]] = []
                for step_i in range(14):
                    u_s = step_i / 13.0
                    a_s = ang0 + arm * (math.tau / 3.0) + u_s * 3.1
                    r_s = rad * (0.14 + 0.72 * u_s)
                    pts_a.append((cx + math.cos(a_s) * r_s, cy + math.sin(a_s) * r_s * 0.68))
                rd.line(pts_a, fill=(186, 230, 253, round(205 * alpha_u)), width=max(2, round(rad * 0.06)), joint="curve")
            eye_r = max(4.0, rad * 0.11)
            rd.ellipse((cx - eye_r, cy - eye_r * 0.7, cx + eye_r, cy + eye_r * 0.7), fill=(15, 23, 42, round(190 * alpha_u)), outline=(248, 250, 252, round(220 * alpha_u)), width=2)

        # Feathered polygon stencil ensures particles/clouds stay cleanly geo-locked inside target bounds
        mask = Image.new("L", (w, h), 0)
        if kind == "lua_khoi" and (str(wc.get("region_type") or "").lower() == "point" or wc.get("size_ratio") is not None):
            eff_r_m = rad
            if wc.get("size_ratio") is not None:
                eff_r_m = max(10.0, min(rad, w * float(wc["size_ratio"]) * 0.55))
            pad_r = max(14.0, eff_r_m * 1.45)
            ImageDraw.Draw(mask).ellipse((cx - pad_r, cy - pad_r, cx + pad_r, cy + pad_r), fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(radius=max(2.0, eff_r_m * 0.08)))
        else:
            ImageDraw.Draw(mask).polygon(poly_pts, fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(radius=max(2.0, rad * 0.06)))
        from PIL import ImageChops
        # Multiply feather masks (min() leaves overly opaque edges), then clear
        # title/card/target footprints. Masks are applied after blur, never before.
        clear = ImageDraw.Draw(mask)
        for box in protected_boxes or []:
            clear.rectangle(box, fill=0)
        if kind in {"may_troi", "may_giong_set", "suong_mu"}:
            region_layer = region_layer.filter(ImageFilter.GaussianBlur(max(2, w * .004)))
        region_layer.putalpha(ImageChops.multiply(region_layer.getchannel("A"), mask))
        out_layer.alpha_composite(region_layer)

    canvas.alpha_composite(out_layer)
