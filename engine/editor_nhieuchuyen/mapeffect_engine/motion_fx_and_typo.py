"""PRO MAX Documentary Charts (4 types), 6 Intros, 10 Active Motion FX, 6 3D Arrows, 5 Callouts (incl. Magnifier), 6 Map Text Styles & 8 Kinetic Text FX."""
from __future__ import annotations

import math
from typing import Any, Callable

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..canvases_and_widgets import (
    compute_cut_safe_text_alpha,
    draw_section_header,
    draw_split_flap_counter_card,
    render_widget,
)
from ..tokens import clamp01, clip_to_safe_rect, get_font, normalize_render_glyphs, resolve_color, safe_rect, smoothstep
from .media_tools import load_media_frame_at_time, remove_media_background, render_media_polygon_zone, render_tracked_media_attachment
from .moving_objects_3d import clamp_asset_size_ratio
from .stroke_icons_100 import render_stroke_draw_icon_100

CHART_TYPES: tuple[str, ...] = ("column", "horizontal_bar", "line", "donut")

INTRO_ALIAS_MAP: dict[str, str] = {
    "tactical_globe_lock": "satellite_lock_in",
}

ACTIVE_FX_ALIAS_MAP: dict[str, str] = {
    "glow_sweep": "light_sweep_sheen",
}

CALLOUT_ALIAS_MAP: dict[str, str] = {
    "callout_kinh_lup": "magnifier_zoom_lens",
}

KINETIC_TEXT_ALIAS_MAP: dict[str, str] = {
    "punch_scale": "impact_slam",
    "clean_wipe": "highlight_sweep",
    "tactical_type": "typewriter_tactical",
    "telemetry_counter": "hud_decode",
    "glow_badge": "word_pop_gold",
}

_MAGNIFIER_CUTOUT_CACHE: dict[tuple[int, tuple[int, int], str, bool], Image.Image] = {}

INTRO_TEMPLATES: dict[str, dict[str, Any]] = {
    "geo_dossier": {"label": "Hồ sơ địa chính trị", "accent": "gold", "reticle": True, "grid": True},
    "tactical_radar_brief": {"label": "Bản tin radar tác chiến", "accent": "cyan", "reticle": True, "scanline": True},
    "satellite_lock_in": {"label": "Khóa tọa độ vệ tinh", "accent": "cyan", "corners": True, "reticle": True},
    "breaking_geopolitics": {"label": "Nóng địa chính trị", "accent": "red", "flash_bar": True, "corners": True},
    "expedition_compass": {"label": "La bàn thám hiểm", "accent": "gold", "compass": True},
    "classified_grid": {"label": "Hồ sơ mật", "accent": "amber", "grid": True, "corners": True},
}

ACTIVE_MOTION_FX_PRESETS: tuple[str, ...] = (
    "pulse_shockwave",
    "radar_sweep_hud",
    "ember_particles",
    "digital_scanlines",
    "light_sweep_sheen",
    "alert_red_pulse",
    "seismic_ripple",
    "satellite_grid_lock",
    "data_stream_ticks",
    "focus_vignette_breathe",
)

ARROW_3D_STYLES: tuple[str, ...] = (
    "3d_ribbon_arc",
    "tactical_tapered",
    "dashed_flow",
    "chevron_stream",
    "double_headed",
    "multi_branch_split",
)

CALLOUT_STYLES: tuple[str, ...] = (
    "elbow_leader_text",
    "photo_leader_card",
    "magnifier_zoom_lens",
    "stat_leader_badge",
    "warning_alert_callout",
)

MAP_TEXT_STYLES: tuple[str, ...] = (
    "3d_extruded",
    "neon_glow",
    "gold_metallic",
    "glass_pill",
    "outline_stamp",
    "editorial_clean",
)

KINETIC_TEXT_PRESETS: dict[str, str] = {
    "typewriter_tactical": "Gõ từng ký tự quân sự",
    "word_pop_gold": "Bật từng từ khóa vàng",
    "split_reveal": "Tách đôi dải sáng",
    "hud_decode": "Giải mã tọa độ HUD",
    "impact_slam": "Đóng dấu nhấn mạnh",
    "clean_fade_up": "Trượt mượt báo chí",
    "highlight_sweep": "Quét nền nhấn dòng",
    "minimal_press": "Tiêu đề tối giản",
}


def render_intro_overlay(
    canvas: Image.Image,
    size: tuple[int, int],
    intro_cfg: dict[str, Any] | str,
    t_shot: float,
    *,
    shot_dur_s: float = 5.0,
) -> None:
    """Render one of 6 documentary/military intro templates inside Safe-Zone fading out cleanly."""
    if not intro_cfg:
        return
    raw_key = str(intro_cfg if isinstance(intro_cfg, str) else (intro_cfg.get("preset") or "geo_dossier")).strip().lower()
    preset_id = INTRO_ALIAS_MAP.get(raw_key, raw_key)
    tpl = INTRO_TEMPLATES.get(preset_id, INTRO_TEMPLATES["geo_dossier"])
    t_sec = clamp01(t_shot) * max(1.0, float(shot_dur_s))
    if t_sec > 2.4:
        return
    env = 1.0 - smoothstep((t_sec - 1.6) / 0.6)
    if env <= 0.02:
        return

    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    col = resolve_color(None, {"gold": (250, 204, 21), "cyan": (56, 189, 248), "red": (239, 68, 68), "amber": (245, 158, 11)}.get(str(tpl["accent"]), (250, 204, 21)))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    a = round(185 * env)

    if tpl.get("grid"):
        step = max(36, (safe_r - safe_l) // 6)
        for gx in range(safe_l, safe_r, step):
            drw.line([(gx, safe_t), (gx, safe_b)], fill=(col[0], col[1], col[2], round(28 * env)), width=1)
        for gy in range(safe_t, safe_b, step):
            drw.line([(safe_l, gy), (safe_r, gy)], fill=(col[0], col[1], col[2], round(28 * env)), width=1)
    if tpl.get("corners"):
        ck = max(18, round((safe_r - safe_l) * 0.055))
        for cx, cy, dx, dy in ((safe_l + 8, safe_t + 8, 1, 1), (safe_r - 8, safe_t + 8, -1, 1), (safe_l + 8, safe_b - 8, 1, -1), (safe_r - 8, safe_b - 8, -1, -1)):
            drw.line([(cx, cy + dy * ck), (cx, cy), (cx + dx * ck, cy)], fill=(col[0], col[1], col[2], a), width=3)
    if tpl.get("reticle") or tpl.get("compass"):
        cx_m, cy_m = 0.5 * (safe_l + safe_r), 0.5 * (safe_t + safe_b)
        rr = (safe_r - safe_l) * (0.24 + 0.06 * smoothstep(t_sec / 0.6))
        rot = t_sec * 65.0
        for ai in range(3):
            drw.arc((cx_m - rr, cy_m - rr, cx_m + rr, cy_m + rr), rot + ai * 120.0, rot + ai * 120.0 + 70.0, fill=(col[0], col[1], col[2], round(165 * env)), width=2)
    if tpl.get("flash_bar"):
        bw = round((safe_r - safe_l) * smoothstep(t_sec / 0.35))
        drw.rectangle((safe_l + 8, safe_t + 6, safe_l + 8 + bw, safe_t + 12), fill=(239, 68, 68, a))

    clip_to_safe_rect(layer, safe_rect(size))
    canvas.alpha_composite(layer)


def render_active_motion_fx(
    canvas: Image.Image,
    size: tuple[int, int],
    fx_cfg: list[dict[str, Any] | str] | dict[str, Any] | str,
    t_shot: float,
    *,
    project_fn: Callable[[float, float], tuple[float, float]] | None = None,
) -> None:
    """PRO MAX 'Hieu ung dong': 10 non-cluttering ambient & HUD motion FX inside Safe-Zone."""
    items = list(fx_cfg) if isinstance(fx_cfg, (list, tuple)) else ([fx_cfg] if fx_cfg else [])
    if not items:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    for idx, raw in enumerate(items[:2]):
        cfg = {"preset": raw} if isinstance(raw, str) else dict(raw or {})
        raw_kind = str(cfg.get("preset") or cfg.get("kind") or "pulse_shockwave").strip().lower()
        kind = ACTIVE_FX_ALIAS_MAP.get(raw_kind, raw_kind)
        col = resolve_color(cfg.get("color"), (239, 68, 68) if "alert" in kind or "ember" in kind else (56, 189, 248))
        alpha_u = smoothstep((t_shot - float(cfg.get("delay", 0.04))) / 0.18)
        if alpha_u <= 0.02:
            continue
        if "lon" in cfg and "lat" in cfg and project_fn is not None:
            cx, cy = project_fn(float(cfg["lon"]), float(cfg["lat"]))
        else:
            cx = float(cfg.get("x", 0.50)) * w
            cy = float(cfg.get("y", 0.46)) * h

        if kind in {"pulse_shockwave", "seismic_ripple", "alert_red_pulse"}:
            max_r = max(24.0, w * float(cfg.get("radius_ratio", 0.16)))
            n_r = 3 if kind == "seismic_ripple" else 2
            for ri in range(n_r):
                u_r = (t_shot * 1.35 + ri / float(n_r)) % 1.0
                rr = max(6.0, max_r * u_r)
                ra = round(215 * (1.0 - u_r) * alpha_u)
                drw.ellipse((cx - rr, cy - rr * 0.72, cx + rr, cy + rr * 0.72), outline=(col[0], col[1], col[2], ra), width=max(2, round(w * 0.004)))
        elif kind == "radar_sweep_hud":
            rr = max(32.0, (safe_r - safe_l) * 0.34)
            cx_m, cy_m = 0.5 * (safe_l + safe_r), 0.5 * (safe_t + safe_b)
            a0 = (t_shot * 140.0 + idx * 45.0) % 360.0
            drw.arc((cx_m - rr, cy_m - rr, cx_m + rr, cy_m + rr), a0, a0 + 68.0, fill=(col[0], col[1], col[2], round(160 * alpha_u)), width=3)
        elif kind == "ember_particles":
            for ei in range(12):
                px = safe_l + ((ei * 73 + round(math.sin(t_shot * 3.0 + ei) * 24)) % max(20, safe_r - safe_l))
                py = safe_b - ((ei * 0.11 + t_shot * 0.75) % 1.0) * (safe_b - safe_t)
                er = max(2, round(w * 0.005))
                drw.ellipse((px - er, py - er, px + er, py + er), fill=(251, 146, 60, round(200 * alpha_u)))
        elif kind == "digital_scanlines":
            for sy_i in range(safe_t, safe_b, max(6, round(h * 0.012))):
                drw.line([(safe_l, sy_i), (safe_r, sy_i)], fill=(56, 189, 248, round(22 * alpha_u)), width=1)
        elif kind == "light_sweep_sheen":
            sx_l = safe_l + ((t_shot * 1.4) % 1.0) * (safe_r - safe_l)
            drw.polygon([(sx_l - 22, safe_t), (sx_l + 6, safe_t), (sx_l + 52, safe_b), (sx_l + 20, safe_b)], fill=(255, 255, 255, round(48 * alpha_u)))
        elif kind == "satellite_grid_lock":
            step = max(44, (safe_r - safe_l) // 5)
            for gx in range(safe_l, safe_r, step):
                drw.line([(gx, safe_t), (gx, safe_b)], fill=(56, 189, 248, round(36 * alpha_u)), width=1)
        elif kind == "data_stream_ticks":
            for di in range(8):
                tx = safe_l + 10 + di * 22
                th = 10 + round(14 * abs(math.sin(t_shot * 8.0 + di)))
                drw.rectangle((tx, safe_b - th - 6, tx + 8, safe_b - 6), fill=(col[0], col[1], col[2], round(170 * alpha_u)))
        else:  # focus_vignette_breathe
            pulse_a = round((36 + 18 * math.sin(t_shot * math.tau)) * alpha_u)
            drw.rectangle((safe_l + 2, safe_t + 2, safe_r - 2, safe_b - 2), outline=(col[0], col[1], col[2], pulse_a), width=4)

    clip_to_safe_rect(layer, safe_rect(size))
    canvas.alpha_composite(layer)


def _draw_single_3d_arrow(
    drw: ImageDraw.ImageDraw,
    w: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    u: float,
    style: str,
    col: tuple[int, int, int],
    curve: float,
    lw: int,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    dist = max(1e-3, math.hypot(dx, dy))
    nx, ny = -dy / dist, dx / dist
    cx, cy = 0.5 * (x0 + x1) + nx * dist * curve, 0.5 * (y0 + y1) + ny * dist * curve

    steps = 20
    n_draw = max(2, round(steps * u))
    pts: list[tuple[float, float]] = []
    for i in range(n_draw + 1):
        st = i / float(steps)
        mu = 1.0 - st
        pts.append((mu * mu * x0 + 2 * mu * st * cx + st * st * x1, mu * mu * y0 + 2 * mu * st * cy + st * st * y1))

    sh_pts = [(px + 4, py + 7) for px, py in pts]
    drw.line(sh_pts, fill=(4, 8, 16, 125), width=lw + 4, joint="curve")

    if style == "dashed_flow":
        for i in range(0, len(pts) - 1, 2):
            drw.line([pts[i], pts[i + 1]], fill=(col[0], col[1], col[2], 235), width=lw, joint="curve")
    elif style == "chevron_stream":
        drw.line(pts, fill=(col[0], col[1], col[2], 140), width=max(3, lw // 2), joint="curve")
        for i in range(2, len(pts) - 1, 3):
            a_p, b_p = pts[i - 1], pts[i]
            ang_c = math.atan2(b_p[1] - a_p[1], b_p[0] - a_p[0])
            ca_c, sa_c = math.cos(ang_c), math.sin(ang_c)
            drw.line([(b_p[0] - ca_c * 9 - sa_c * 7, b_p[1] - sa_c * 9 + ca_c * 7), b_p,
                      (b_p[0] - ca_c * 9 + sa_c * 7, b_p[1] - sa_c * 9 - ca_c * 7)], fill=(255, 255, 255, 235), width=3)
    elif style == "3d_ribbon_arc":
        # Thick glowing extruded ribbon
        rib_a = [(px, py - lw * 0.4) for px, py in pts]
        rib_b = [(px, py + lw * 0.4) for px, py in reversed(pts)]
        drw.polygon(rib_a + rib_b, fill=(col[0], col[1], col[2], 215), outline=(255, 255, 255, 210))
    else:  # tactical_tapered, double_headed, multi_branch_split
        drw.line(pts, fill=(col[0], col[1], col[2], 232), width=lw, joint="curve")
        drw.line(pts, fill=(255, 255, 255, 195), width=max(2, lw // 3), joint="curve")

    # Tip arrowhead
    pa, pb = pts[-2], pts[-1]
    ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
    ca, sa = math.cos(ang), math.sin(ang)
    hl, hw_a = max(16.0, lw * 2.2), max(11.0, lw * 1.35)
    tip = (pb[0] + ca * hl * 0.45, pb[1] + sa * hl * 0.45)
    wl = (pb[0] - ca * hl * 0.45 - sa * hw_a, pb[1] - sa * hl * 0.45 + ca * hw_a)
    wr = (pb[0] - ca * hl * 0.45 + sa * hw_a, pb[1] - sa * hl * 0.45 - ca * hw_a)
    drw.polygon([tip, wl, wr], fill=(col[0], col[1], col[2], 250), outline=(255, 255, 255, 235))

    if style == "double_headed" and len(pts) >= 2:
        p0a, p0b = pts[1], pts[0]
        ang0 = math.atan2(p0b[1] - p0a[1], p0b[0] - p0a[0])
        ca0, sa0 = math.cos(ang0), math.sin(ang0)
        tip0 = (p0b[0] + ca0 * hl * 0.45, p0b[1] + sa0 * hl * 0.45)
        wl0 = (p0b[0] - ca0 * hl * 0.45 - sa0 * hw_a, p0b[1] - sa0 * hl * 0.45 + ca0 * hw_a)
        wr0 = (p0b[0] - ca0 * hl * 0.45 + sa0 * hw_a, p0b[1] - sa0 * hl * 0.45 - ca0 * hw_a)
        drw.polygon([tip0, wl0, wr0], fill=(col[0], col[1], col[2], 250), outline=(255, 255, 255, 235))


def render_3d_directional_arrow(
    canvas: Image.Image,
    size: tuple[int, int],
    arrows_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """PRO MAX 'Mui ten': render any of 6 3D directional tactical arrow styles in L3."""
    if not arrows_cfg:
        return
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    for arr in arrows_cfg:
        if not isinstance(arr, dict):
            continue
        p0 = arr.get("from")
        if not (isinstance(p0, (list, tuple)) and len(p0) >= 2):
            continue
        style = str(arr.get("style") or "tactical_tapered").strip().lower()
        targets = list(arr.get("targets") or ([arr["to"]] if arr.get("to") else []))
        if not targets:
            continue
        delay = float(arr.get("delay", 0.06))
        u = smoothstep((t_shot - delay) / max(0.12, float(arr.get("duration", 0.48))))
        if u <= 0.02:
            continue
        col = resolve_color(arr.get("color"), (239, 68, 68))
        lw = max(5, round(w * float(arr.get("width_ratio", 0.011))))
        curve = float(arr.get("curve", 0.14))

        for ti, p1 in enumerate(targets[:3]):
            if not (isinstance(p1, (list, tuple)) and len(p1) >= 2):
                continue
            if visible_fn is not None and not (visible_fn(float(p0[0]), float(p0[1])) and visible_fn(float(p1[0]), float(p1[1]))):
                continue
            x0, y0 = project_fn(float(p0[0]), float(p0[1]))
            x1, y1 = project_fn(float(p1[0]), float(p1[1]))
            c_dir = curve if (ti % 2 == 0) else -curve
            _draw_single_3d_arrow(drw, w, x0, y0, x1, y1, u, style, col, c_dir, lw)

    canvas.alpha_composite(layer)


def render_stroke_draw_icon(
    canvas: Image.Image,
    size: tuple[int, int],
    icon_cfg: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Delegate stroke-draw documentary icon rendering to the complete 100-icon PRO MAX library."""
    render_stroke_draw_icon_100(canvas, size, icon_cfg, project_fn, t_shot, visible_fn=visible_fn)


def render_on_map_chart(
    canvas: Image.Image,
    chart_cfg: dict[str, Any],
    *,
    content_top: int,
    t_shot: float,
    dark_canvas: bool = True,
    cur_zoom: float = 11.0,
) -> None:
    """PRO MAX 'Bieu do': render 4 Safe-Zone chart types (column, horizontal_bar, line, donut) in Layer L6."""
    if not isinstance(chart_cfg, dict):
        return
    ctype = str(chart_cfg.get("chart_type") or chart_cfg.get("type") or "column").strip().lower()
    rows = list(chart_cfg.get("rows") or chart_cfg.get("series") or [])
    if ctype == "comparison_bar_card" or (ctype == "horizontal_bar" and rows and isinstance(rows[0], dict) and "left" in rows[0]):
        payload = {
            "type": "comparison_bar_card",
            "title": str(chart_cfg.get("title") or "CHỈ SỐ ĐỐI CHIẾU"),
            "rows": rows,
            "x": float(chart_cfg.get("x", 0.08)),
            "y": float(chart_cfg.get("y", 0.45)),
            "width": float(chart_cfg.get("width", 0.68)),
            "delay": float(chart_cfg.get("delay", 0.10)),
        }
        render_widget(canvas, payload, content_top=content_top, t_shot=t_shot, photos={}, dark_canvas=dark_canvas)
        return

    if not rows:
        return
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    alpha_u = smoothstep((t_shot - float(chart_cfg.get("delay", 0.08))) / 0.24)
    if alpha_u <= 0.02:
        return

    if ctype == "column":
        sf_groups: list[dict[str, Any]] = []
        for idx_r, r in enumerate(rows[:3]):
            if not isinstance(r, dict):
                continue
            raw_v = r.get("value", 0.0)
            try:
                vf = float(raw_v)
                v_disp = f"{round(vf)}" if abs(vf - round(vf)) < 0.05 else f"{vf:.1f}"
            except (TypeError, ValueError):
                v_disp = str(raw_v or "0")
            sf_groups.append({
                "label": normalize_render_glyphs(str(r.get("label") or f"M{idx_r + 1}").strip().upper()),
                "value": str(r.get("display") or v_disp).strip(),
                "digit_color": "#F59E0B",
            })
        if sf_groups:
            layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            drw = ImageDraw.Draw(layer, "RGBA")
            ch_title = normalize_render_glyphs(str(chart_cfg.get("title") or "").strip())
            note_txt = ch_title if (ch_title and ch_title.upper() not in {"BIỂU ĐỒ DỮ LIỆU", "CỘT"}) else ""
            raw_w = chart_cfg.get("width_ratio") if chart_cfg.get("width_ratio") is not None else chart_cfg.get("width")
            eff_w = clamp_asset_size_ratio("card", float(raw_w) if raw_w is not None else None, cur_zoom)
            req_x = float(chart_cfg["x"]) if chart_cfg.get("x") is not None else max(0.44, 0.82 - eff_w)
            max_x_pos = max(0.44, 0.84 - eff_w)
            eff_x = max(0.44, min(max_x_pos, req_x))
            draw_split_flap_counter_card(
                canvas,
                layer,
                drw,
                sf_groups,
                content_top=content_top,
                t_shot=t_shot,
                delay=float(chart_cfg.get("delay", 0.08)),
                rev=alpha_u,
                x=eff_x,
                y=float(chart_cfg.get("y", 0.36)),
                width=eff_w,
                max_height=0.31,
                tile_scale=0.055,
                note=note_txt,
            )
            clip_to_safe_rect(layer, safe_rect(canvas.size))
            canvas.alpha_composite(layer)
            return

    card_w = min(safe_r - safe_l - 8, max(160, round(w * float(chart_cfg.get("width", 0.68)))))
    card_h = max(130, min(safe_b - max(safe_t, content_top) - 8, round(h * float(chart_cfg.get("height", 0.22)))))
    cx0 = max(safe_l + 4, min(safe_r - card_w - 4, round(float(chart_cfg.get("x", 0.08)) * w)))
    cy0 = max(max(safe_t + 4, content_top), min(safe_b - card_h - 4, round(float(chart_cfg.get("y", 0.44)) * h)))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    bg_a = round(212 * alpha_u)
    drw.rounded_rectangle((cx0, cy0, cx0 + card_w, cy0 + card_h), radius=14, fill=(8, 15, 28, bg_a), outline=(56, 189, 248, round(195 * alpha_u)), width=2)

    title = normalize_render_glyphs(str(chart_cfg.get("title") or "BIỂU ĐỒ DỮ LIỆU").strip().upper())
    fnt_t = get_font(max(12, round(w * 0.021)), "extrabold")
    fnt_v = get_font(max(11, round(w * 0.017)), "bold")
    drw.text((cx0 + 14, cy0 + 10), title, font=fnt_t, fill=(250, 204, 21, round(248 * alpha_u)))

    vals = [float(r.get("value", 0.0)) for r in rows[:6] if isinstance(r, dict)]
    lbls = [normalize_render_glyphs(str(r.get("label") or f"M{i+1}")) for i, r in enumerate(rows[:6]) if isinstance(r, dict)]
    cols = [resolve_color(r.get("color"), [(56, 189, 248), (250, 204, 21), (34, 197, 94), (239, 68, 68), (168, 85, 247), (249, 115, 22)][i % 6]) for i, r in enumerate(rows[:6]) if isinstance(r, dict)]
    if not vals:
        return
    max_v = max(1e-3, max(vals))
    grow_u = smoothstep((t_shot - float(chart_cfg.get("delay", 0.08))) / 0.42)

    px0, py0 = cx0 + 16, cy0 + 38
    pw, ph = card_w - 32, max(48, card_h - 54)

    if ctype == "horizontal_bar":
        row_h = ph / max(1, len(vals))
        for i, (val, lbl, col) in enumerate(zip(vals, lbls, cols)):
            by = py0 + i * row_h + 4
            bh = max(10, round(row_h * 0.56))
            bw = max(4, round((val / max_v) * pw * 0.62 * grow_u))
            drw.text((px0, by), lbl[:14], font=fnt_v, fill=(226, 232, 240, round(240 * alpha_u)))
            bx_s = px0 + round(pw * 0.34)
            drw.rounded_rectangle((bx_s, by, bx_s + bw, by + bh), radius=4, fill=(col[0], col[1], col[2], round(235 * alpha_u)))

    elif ctype == "line":
        pts_l: list[tuple[float, float]] = []
        n_v = max(2, len(vals))
        for i, val in enumerate(vals):
            lx = px0 + (i / max(1, n_v - 1)) * pw
            ly = py0 + ph - 18 - (val / max_v) * max(16, ph - 26)
            pts_l.append((lx, ly))
        n_draw = max(2, round(len(pts_l) * grow_u)) if len(pts_l) >= 2 else len(pts_l)
        sub_l = pts_l[:n_draw]
        if len(sub_l) >= 2:
            drw.line(sub_l, fill=(56, 189, 248, round(240 * alpha_u)), width=4, joint="curve")
        for lx, ly in sub_l:
            drw.ellipse((lx - 4, ly - 4, lx + 4, ly + 4), fill=(250, 204, 21, round(250 * alpha_u)))

    elif ctype == "donut":
        tot = max(1e-3, sum(max(0.0, v) for v in vals))
        r_d = max(22, min(pw // 4, ph // 2 - 4))
        dcx, dcy = px0 + r_d + 8, py0 + ph * 0.5
        a_cur = -90.0
        for val, lbl, col in zip(vals, lbls, cols):
            span = (max(0.0, val) / tot) * 360.0 * grow_u
            if span > 1.0:
                drw.pieslice((dcx - r_d, dcy - r_d, dcx + r_d, dcy + r_d), a_cur, a_cur + span, fill=(col[0], col[1], col[2], round(235 * alpha_u)))
            a_cur += span
        ir = round(r_d * 0.54)
        drw.ellipse((dcx - ir, dcy - ir, dcx + ir, dcy + ir), fill=(8, 15, 28, bg_a))
        for i, (lbl, val, col) in enumerate(zip(lbls[:4], vals[:4], cols[:4])):
            ly = py0 + i * 20 + 6
            lx = dcx + r_d + 18
            drw.rectangle((lx, ly + 3, lx + 10, ly + 13), fill=(col[0], col[1], col[2], round(245 * alpha_u)))
            drw.text((lx + 16, ly), f"{lbl[:12]} ({round(val * 100 / tot)}%)", font=fnt_v, fill=(241, 245, 249, round(240 * alpha_u)))

    else:  # column
        fnt_num = get_font(max(10, round(w * 0.017)), "extrabold")
        fnt_cat = get_font(max(8, round(w * 0.0135)), "bold")
        slot_w = pw / max(1, len(vals))
        bar_w = max(14, round(slot_w * 0.48))
        top_pad = 18
        bot_pad = 24
        base_y = py0 + ph - bot_pad
        avail_h = max(18, ph - top_pad - bot_pad)
        drw.line([(px0, base_y), (px0 + pw, base_y)], fill=(148, 163, 184, round(130 * alpha_u)), width=1)
        for i, (val, lbl, col) in enumerate(zip(vals, lbls, cols)):
            cx_col = px0 + (i + 0.5) * slot_w
            bx = cx_col - bar_w * 0.5
            bh = max(8, round((val / max_v) * avail_h * grow_u))
            drw.rounded_rectangle((bx, base_y - bh, bx + bar_w, base_y), radius=5, fill=(col[0], col[1], col[2], round(238 * alpha_u)))
            drw.line([(bx + 2, base_y - bh + 2), (bx + bar_w - 2, base_y - bh + 2)], fill=(255, 255, 255, round(150 * alpha_u)), width=2)
            cur_v = val * grow_u
            v_str = f"{round(cur_v)}" if abs(val - round(val)) < 0.05 else f"{cur_v:.1f}"
            tv = drw.textbbox((0, 0), v_str, font=fnt_num)
            vx = round(cx_col - (tv[2] - tv[0]) * 0.5 - tv[0])
            vy = max(py0, round(base_y - bh - (tv[3] - tv[1]) - 5 - tv[1]))
            drw.text((vx, vy), v_str, font=fnt_num, fill=(250, 204, 21, round(250 * alpha_u)))
            tc = drw.textbbox((0, 0), lbl, font=fnt_cat)
            if (tc[2] - tc[0]) <= slot_w - 3 or " " not in lbl:
                lx = max(cx0 + 4, min(cx0 + card_w - (tc[2] - tc[0]) - 4, round(cx_col - (tc[2] - tc[0]) * 0.5 - tc[0])))
                drw.text((lx, base_y + 4 - tc[1]), lbl, font=fnt_cat, fill=(226, 232, 240, round(240 * alpha_u)))
            else:
                parts_c = lbl.split()
                mid_c = max(1, len(parts_c) // 2)
                for li, line_c in enumerate((" ".join(parts_c[:mid_c]), " ".join(parts_c[mid_c:]))):
                    tl = drw.textbbox((0, 0), line_c, font=fnt_cat)
                    lx = max(cx0 + 4, min(cx0 + card_w - (tl[2] - tl[0]) - 4, round(cx_col - (tl[2] - tl[0]) * 0.5 - tl[0])))
                    drw.text((lx, base_y + 3 + li * 10 - tl[1]), line_c, font=fnt_cat, fill=(226, 232, 240, round(240 * alpha_u)))

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)


def render_leader_photo_callout(
    canvas: Image.Image,
    callout_cfg: dict[str, Any],
    *,
    content_top: int,
    t_shot: float,
    photos: dict[str, Image.Image],
    dark_canvas: bool = True,
) -> None:
    """Render a verified photo callout with thin leader line inside Safe-Zone (Layer L6)."""
    if not isinstance(callout_cfg, dict):
        return
    widget = {"type": "side_photo_card", **callout_cfg}
    render_widget(canvas, widget, content_top=content_top, t_shot=t_shot, photos=photos, dark_canvas=dark_canvas)


def render_callout_layer(
    canvas: Image.Image,
    callout_cfg: dict[str, Any],
    *,
    project_fn: Callable[[float, float], tuple[float, float]] | None,
    content_top: int,
    t_shot: float,
    photos: dict[str, Image.Image] | None = None,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """PRO MAX 'Call out': 5 leader styles including magnifier_zoom_lens & photo_leader_card inside Safe-Zone L6."""
    if not isinstance(callout_cfg, dict):
        return
    raw_style = str(callout_cfg.get("style") or callout_cfg.get("type") or "elbow_leader_text").strip().lower()
    style = CALLOUT_ALIAS_MAP.get(raw_style, raw_style)
    if style == "photo_leader_card" and not callout_cfg.get("media_path"):
        render_leader_photo_callout(canvas, callout_cfg, content_top=content_top, t_shot=t_shot, photos=photos or {}, dark_canvas=True)
        return

    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    alpha_u = smoothstep((t_shot - float(callout_cfg.get("delay", 0.06))) / 0.18)
    if alpha_u <= 0.02:
        return

    if project_fn is not None and "lon" in callout_cfg and "lat" in callout_cfg:
        lon, lat = float(callout_cfg["lon"]), float(callout_cfg["lat"])
        if visible_fn is not None and not visible_fn(lon, lat):
            return
        ax, ay = project_fn(lon, lat)
    elif isinstance(callout_cfg.get("anchor_xy"), (list, tuple)) and len(callout_cfg["anchor_xy"]) >= 2:
        ax, ay = float(callout_cfg["anchor_xy"][0]), float(callout_cfg["anchor_xy"][1])
    else:
        ax = float(callout_cfg.get("anchor_x", 0.45)) * w
        ay = float(callout_cfg.get("anchor_y", 0.50)) * h

    col = resolve_color(callout_cfg.get("color"), (239, 68, 68) if style == "warning_alert_callout" else (245, 158, 11))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    if style == "magnifier_zoom_lens":
        pid = str(callout_cfg.get("photo_id") or "").strip()
        src_im = photos.get(pid) if (pid and isinstance(photos, dict)) else None
        cap = normalize_render_glyphs(str(callout_cfg.get("label") or callout_cfg.get("title") or "").strip())

        if src_im is not None:
            # Render real press photos intact inside a clean Editorial Glass Card (zero GrabCut artifacts)
            card_w = min(safe_r - safe_l - 14, max(168, round(w * float(callout_cfg.get("card_width", 0.42)))))
            img_h = max(92, round(card_w * 0.62))
            fnt_cap = get_font(max(11, round(w * 0.018)), "extrabold")
            tb_c = drw.textbbox((0, 0), cap.upper(), font=fnt_cap) if cap else (0, 0, 0, 0)
            foot_h = (tb_c[3] - tb_c[1]) + 18 if cap else 8
            card_h = img_h + foot_h
            lo_y = max(safe_t + 6, content_top + 8)
            hi_y = max(lo_y, safe_b - card_h - 6)
            lx_pref = float(callout_cfg.get("lens_x", 0.63)) * w
            ly_pref = float(callout_cfg.get("lens_y", 0.48)) * h
            bx = max(safe_l + 6, min(safe_r - card_w - 6, round(lx_pref - card_w * 0.5)))
            by = max(lo_y, min(hi_y, round(ly_pref - card_h * 0.5)))

            edge_x = bx + (6 if ax < bx + card_w * 0.5 else card_w - 6)
            edge_y = by + card_h * 0.5
            drw.line([(ax, ay), (edge_x, edge_y)], fill=(255, 255, 255, round(155 * alpha_u)), width=max(2, round(w * 0.0032)))
            drw.line([(ax, ay), (edge_x, edge_y)], fill=(245, 158, 11, round(242 * alpha_u)), width=max(1, round(w * 0.0020)))
            drw.ellipse((ax - 9, ay - 9, ax + 9, ay + 9), fill=(245, 158, 11, round(70 * alpha_u)))
            drw.ellipse((ax - 5, ay - 5, ax + 5, ay + 5), fill=(245, 158, 11, round(250 * alpha_u)), outline=(255, 255, 255, round(245 * alpha_u)), width=2)

            halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(halo, "RGBA").rounded_rectangle(
                (max(0, bx - 10), max(0, by - 8), min(w, bx + card_w + 10), min(h, by + card_h + 10)),
                radius=14,
                fill=(6, 11, 20, round(155 * alpha_u)),
            )
            layer.alpha_composite(halo.filter(ImageFilter.GaussianBlur(8)))

            drw.rounded_rectangle(
                (bx, by, bx + card_w, by + card_h),
                radius=12,
                fill=(11, 18, 32, round(238 * alpha_u)),
                outline=(245, 158, 11, round(215 * alpha_u)),
                width=max(1, round(w * 0.0020)),
            )
            in_w, in_h = max(40, card_w - 6), max(40, img_h - 4)
            kb = 1.00 + 0.06 * smoothstep(t_shot)
            src_rgb = src_im.convert("RGB")
            sc_fit = max(in_w / float(max(1, src_rgb.width)), in_h / float(max(1, src_rgb.height))) * kb
            rw = max(in_w, round(src_rgb.width * sc_fit))
            rh = max(in_h, round(src_rgb.height * sc_fit))
            resized = src_rgb.resize((rw, rh), Image.Resampling.LANCZOS)
            cx_c = (rw - in_w) // 2
            cy_c = (rh - in_h) // 2
            cropped = resized.crop((cx_c, cy_c, cx_c + in_w, cy_c + in_h)).convert("RGBA")
            mask_p = Image.new("L", (in_w, in_h), 0)
            ImageDraw.Draw(mask_p).rounded_rectangle((0, 0, in_w - 1, in_h - 1), radius=9, fill=round(255 * alpha_u))
            cropped.putalpha(mask_p)
            layer.alpha_composite(cropped, (bx + 3, by + 3))
            if cap:
                drw.text((bx + 12 - tb_c[0], by + img_h + 6 - tb_c[1]), cap.upper(), font=fnt_cap, fill=(248, 250, 252, round(248 * alpha_u)))
        else:
            lens_r = max(44, round(w * float(callout_cfg.get("radius_ratio", 0.14))))
            zoom_f = max(1.4, min(3.2, float(callout_cfg.get("zoom_factor", 2.0))))
            crop_r = max(12, round(lens_r / zoom_f))
            cap_pad = 30 if cap else 6
            lo_y = max(safe_t + lens_r + 6, content_top + lens_r + 6)
            hi_y = max(lo_y, safe_b - lens_r - cap_pad)
            lx = max(safe_l + lens_r + 6, min(safe_r - lens_r - 6, round(float(callout_cfg.get("lens_x", 0.63)) * w if "lens_x" in callout_cfg else ax)))
            ly = max(lo_y, min(hi_y, round(float(callout_cfg.get("lens_y", 0.48)) * h if "lens_y" in callout_cfg else ay)))
            ax_c = max(crop_r, min(w - crop_r, ax))
            ay_c = max(crop_r, min(h - crop_r, ay))
            cx0 = max(0, min(w - crop_r * 2, round(ax_c - crop_r)))
            cy0 = max(0, min(h - crop_r * 2, round(ay_c - crop_r)))
            patch = canvas.crop((cx0, cy0, cx0 + crop_r * 2, cy0 + crop_r * 2)).resize((lens_r * 2, lens_r * 2), Image.Resampling.BICUBIC).convert("RGBA")

            mask = Image.new("L", (lens_r * 2, lens_r * 2), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, lens_r * 2 - 1, lens_r * 2 - 1), fill=round(255 * alpha_u))
            if math.hypot(lx - ax, ly - ay) > lens_r:
                drw.line([(ax, ay), (lx, ly)], fill=(col[0], col[1], col[2], round(235 * alpha_u)), width=2)
                drw.ellipse((ax - 6, ay - 6, ax + 6, ay + 6), fill=(col[0], col[1], col[2], round(245 * alpha_u)), outline=(255, 255, 255, round(240 * alpha_u)), width=2)
            layer.paste(patch, (lx - lens_r, ly - lens_r), mask)
            drw.ellipse((lx - lens_r - 3, ly - lens_r - 3, lx + lens_r + 3, ly + lens_r + 3), outline=(56, 189, 248, round(130 * alpha_u)), width=2)
            drw.ellipse((lx - lens_r, ly - lens_r, lx + lens_r, ly + lens_r), outline=(col[0], col[1], col[2], round(248 * alpha_u)), width=3)
            drw.arc((lx - lens_r + 6, ly - lens_r + 6, lx + lens_r - 6, ly + lens_r - 6), 205, 275, fill=(255, 255, 255, round(160 * alpha_u)), width=2)
            for tx_d, ty_d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                drw.line([(lx + tx_d * (lens_r - 4), ly + ty_d * (lens_r - 4)), (lx + tx_d * (lens_r + 6), ly + ty_d * (lens_r + 6))], fill=(250, 204, 21, round(235 * alpha_u)), width=2)
            if cap:
                fnt = get_font(max(11, round(w * 0.019)), "extrabold")
                tb = drw.textbbox((0, 0), cap, font=fnt)
                bw, bh = (tb[2] - tb[0]) + 14, (tb[3] - tb[1]) + 8
                bx = max(safe_l + 4, min(safe_r - bw - 4, lx - bw // 2))
                by = min(safe_b - bh - 4, ly + lens_r + 6)
                drw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6, fill=(10, 18, 32, round(230 * alpha_u)), outline=(col[0], col[1], col[2], round(240 * alpha_u)), width=2)
                drw.text((bx + 7 - tb[0], by + 4 - tb[1]), cap, font=fnt, fill=(248, 250, 252, round(245 * alpha_u)))
    else:
        title = normalize_render_glyphs(str(callout_cfg.get("title") or callout_cfg.get("label") or "ĐIỂM NÓNG").strip().upper())
        sub = normalize_render_glyphs(str(callout_cfg.get("subtitle") or callout_cfg.get("value") or "").strip())
        fnt_t = get_font(max(12, round(w * 0.022)), "extrabold")
        fnt_s = get_font(max(11, round(w * 0.018)), "bold")
        tb_t = drw.textbbox((0, 0), title, font=fnt_t)
        tb_s = drw.textbbox((0, 0), sub, font=fnt_s) if sub else (0, 0, 0, 0)
        bw = max(tb_t[2] - tb_t[0], tb_s[2] - tb_s[0]) + 24
        bh = (tb_t[3] - tb_t[1]) + ((tb_s[3] - tb_s[1]) + 6 if sub else 0) + 18
        bx = max(safe_l + 6, min(safe_r - bw - 6, round(ax + w * 0.08 if ax < 0.52 * w else ax - bw - w * 0.08)))
        by = max(max(safe_t + 6, content_top + 6), min(safe_b - bh - 6, round(ay - bh - h * 0.05)))
        mid_x = 0.5 * (ax + bx + (0 if ax < bx else bw))
        drw.line([(ax, ay), (mid_x, by + bh * 0.5), (bx if ax < bx else bx + bw, by + bh * 0.5)], fill=(col[0], col[1], col[2], round(240 * alpha_u)), width=2)
        drw.ellipse((ax - 5, ay - 5, ax + 5, ay + 5), fill=(col[0], col[1], col[2], round(250 * alpha_u)), outline=(255, 255, 255, round(245 * alpha_u)), width=2)
        bg_c = (45, 10, 14, round(232 * alpha_u)) if style == "warning_alert_callout" else (11, 18, 32, round(236 * alpha_u))
        drw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=10, fill=bg_c, outline=(col[0], col[1], col[2], round(240 * alpha_u)), width=2)
        drw.text((bx + 12 - tb_t[0], by + 8 - tb_t[1]), title, font=fnt_t, fill=(250, 204, 21, round(248 * alpha_u)))
        if sub:
            drw.text((bx + 12 - tb_s[0], by + 14 + (tb_t[3] - tb_t[1]) - tb_s[1]), sub, font=fnt_s, fill=(241, 245, 249, round(240 * alpha_u)))

    canvas.alpha_composite(layer)


def render_map_text_layer(
    canvas: Image.Image,
    texts_cfg: list[dict[str, Any]],
    t_shot: float,
    *,
    project_fn: Callable[[float, float], tuple[float, float]] | None = None,
    shot_dur_s: float = 5.0,
) -> None:
    """PRO MAX 'Chu': render 6 typographic styles inside Safe-Zone L7 obeying 0.15s cut-safe guard."""
    if not texts_cfg:
        return
    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    for tc in texts_cfg[:2]:
        if not isinstance(tc, dict):
            continue
        raw_txt = normalize_render_glyphs(str(tc.get("text") or "").strip())
        if not raw_txt:
            continue
        cut_a = compute_cut_safe_text_alpha(
            t_shot,
            float(tc.get("shot_dur_s") or shot_dur_s),
            is_first_shot=bool(tc.get("is_first_shot", False)),
            is_last_shot=bool(tc.get("is_last_shot", False)),
            trans_in_s=float(tc.get("trans_in_s") or 0.0),
        )
        if cut_a <= 0.01:
            continue
        style = str(tc.get("style") or "editorial_clean").strip().lower()
        fnt = get_font(max(14, round(w * float(tc.get("scale", 0.032)))), "extrabold")
        tb = drw.textbbox((0, 0), raw_txt, font=fnt)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        if "lon" in tc and "lat" in tc and project_fn is not None:
            sx, sy = project_fn(float(tc["lon"]), float(tc["lat"]))
            tx = max(safe_l + 8, min(safe_r - tw - 8, round(sx - tw * 0.5)))
            ty = max(safe_t + 8, min(safe_b - th - 8, round(sy - th * 0.5)))
        else:
            tx = max(safe_l + 8, min(safe_r - tw - 8, round(float(tc.get("x", 0.10)) * w)))
            ty = max(safe_t + 8, min(safe_b - th - 8, round(float(tc.get("y", 0.34)) * h)))

        a = round(250 * cut_a)
        col = resolve_color(tc.get("color"), (250, 204, 21) if style == "gold_metallic" else ((56, 189, 248) if style == "neon_glow" else (248, 250, 252)))

        if style == "3d_extruded":
            for d_off in range(4, 0, -1):
                drw.text((tx + d_off, ty + d_off), raw_txt, font=fnt, fill=(15, 23, 42, round(a * 0.72)))
        elif style == "neon_glow":
            glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(glow, "RGBA").text((tx, ty), raw_txt, font=fnt, fill=(col[0], col[1], col[2], round(a * 0.85)))
            layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)))
        elif style == "glass_pill":
            drw.rounded_rectangle((tx - 12, ty - 7, tx + tw + 12, ty + th + 7), radius=10, fill=(10, 18, 32, round(a * 0.78)), outline=(255, 255, 255, round(a * 0.68)), width=2)
        elif style == "outline_stamp":
            drw.rounded_rectangle((tx - 10, ty - 6, tx + tw + 10, ty + th + 6), radius=5, outline=(239, 68, 68, a), width=3)
            col = (239, 68, 68)

        drw.text((tx - tb[0] + 2, ty - tb[1] + 2), raw_txt, font=fnt, fill=(4, 8, 16, round(a * 0.75)))
        drw.text((tx - tb[0], ty - tb[1]), raw_txt, font=fnt, fill=(col[0], col[1], col[2], a))

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)


def render_kinetic_text_fx(
    canvas: Image.Image,
    header_cfg: dict[str, Any],
    *,
    top_y: int,
    t_shot: float,
    preset: str = "clean_fade_up",
    dark_canvas: bool = True,
) -> int:
    """PRO MAX 'Hieu ung chu': render L7 kinetic text using all 8 distinct presets obeying 0.15s Zero Text Ghosting."""
    if not header_cfg:
        return top_y
    raw_preset = str(preset or "clean_fade_up").strip().lower()
    preset_id = KINETIC_TEXT_ALIAS_MAP.get(raw_preset, raw_preset)
    if preset_id not in KINETIC_TEXT_PRESETS:
        preset_id = "clean_fade_up"

    shot_dur_s = float(header_cfg.get("shot_dur_s") or 5.0)
    cut_a = compute_cut_safe_text_alpha(
        t_shot,
        shot_dur_s,
        is_first_shot=bool(header_cfg.get("is_first_shot", False)),
        is_last_shot=bool(header_cfg.get("is_last_shot", False)),
        trans_in_s=float(header_cfg.get("trans_in_s") or 0.0),
    )
    if cut_a <= 0.005:
        return top_y

    eff_hdr = dict(header_cfg)
    eff_hdr["enforce_cut_guard"] = True
    headline = str(eff_hdr.get("headline") or "").strip()
    eff_top = top_y

    if preset_id == "split_reveal" and headline:
        prog = smoothstep(t_shot / 0.28)
        eff_hdr["headline"] = headline
        hdr_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        out_top = draw_section_header(hdr_layer, eff_hdr, top_y=eff_top, t_shot=t_shot, dark_canvas=dark_canvas)
        if prog >= 0.992:
            canvas.alpha_composite(hdr_layer)
        elif prog > 0.02:
            w_c, _h_c = canvas.size
            safe_l_c, _, safe_r_c, _ = safe_rect(canvas.size)
            cx_c = round((safe_l_c + safe_r_c) * 0.5)
            half_px = max(6, round((safe_r_c - safe_l_c) * 0.54 * prog))
            feather = max(6, round(w_c * 0.015))
            import numpy as np
            arr_m = np.array(hdr_layer)
            xs = np.arange(w_c, dtype=np.float32)
            dx = np.abs(xs - float(cx_c))
            x_mask = np.clip(1.0 - (dx - max(0.0, float(half_px - feather))) / float(feather), 0.0, 1.0)
            arr_m[..., 3] = np.clip(arr_m[..., 3].astype(np.float32) * x_mask[None, :], 0, 255).astype(np.uint8)
            canvas.alpha_composite(Image.fromarray(arr_m))
        return out_top

    if preset_id == "typewriter_tactical" and headline:
        prog = smoothstep(t_shot / 0.36)
        if prog >= 0.985:
            eff_hdr["headline"] = headline
        else:
            n_chars = max(1, round(len(headline) * prog))
            eff_hdr["headline"] = headline[:n_chars] + "|"
    elif preset_id == "word_pop_gold" and headline:
        words = headline.split()
        prog = smoothstep(t_shot / 0.34)
        n_words = len(words) if prog >= 0.985 else max(1, round(len(words) * prog))
        eff_hdr["headline"] = " ".join(words[:n_words])
        eff_hdr.setdefault("highlight_keyword", True)
    elif preset_id == "hud_decode" and headline:
        prog = smoothstep((t_shot - 0.02) / 0.14)
        words_h = headline.split()
        if len(words_h) > 1 and prog < 0.985:
            n_show = max(1, min(len(words_h), math.ceil(len(words_h) * prog)))
            eff_hdr["headline"] = " ".join(words_h[:n_show])
        else:
            eff_hdr["headline"] = headline
    elif preset_id == "impact_slam":
        eff_hdr["headline_scale"] = float(eff_hdr.get("headline_scale", 0.044)) * (1.16 - 0.16 * smoothstep(t_shot / 0.20))
    elif preset_id == "clean_fade_up":
        eff_top = top_y + round((1.0 - smoothstep(t_shot / 0.22)) * 14.0)
    elif preset_id == "highlight_sweep":
        w, h = canvas.size
        safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
        sweep_u = smoothstep(t_shot / 0.30)
        bar_w = round((safe_r - safe_l) * 0.62 * sweep_u)
        if bar_w > 6:
            bar_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(bar_im, "RGBA").rounded_rectangle(
                (safe_l + 6, eff_top, safe_l + 6 + bar_w, min(safe_b, eff_top + round(h * 0.042))),
                radius=6,
                fill=(250, 204, 21, round(46 * cut_a)),
            )
            canvas.alpha_composite(bar_im)
    elif preset_id == "minimal_press":
        eff_hdr["headline_scale"] = float(eff_hdr.get("headline_scale", 0.044)) * 0.94

    return draw_section_header(canvas, eff_hdr, top_y=eff_top, t_shot=t_shot, dark_canvas=dark_canvas)


def render_historical_stamp_template(
    canvas: Image.Image,
    stamp_cfg: dict[str, Any],
    *,
    content_top: int,
    t_shot: float,
    shot_dur_s: float = 5.0,
) -> None:
    """Render MapEffect 'templates: ls_moc' documentary milestone stamp + progressive golden marker oval."""
    if not isinstance(stamp_cfg, dict):
        return
    txt_raw = normalize_render_glyphs(str(stamp_cfg.get("text") or "").strip())
    if not txt_raw:
        return
    cut_a = compute_cut_safe_text_alpha(
        t_shot,
        float(stamp_cfg.get("shot_dur_s") or shot_dur_s),
        is_first_shot=bool(stamp_cfg.get("is_first_shot", False)),
        is_last_shot=bool(stamp_cfg.get("is_last_shot", False)),
        trans_in_s=float(stamp_cfg.get("trans_in_s") or 0.0),
    )
    pop_a = smoothstep((t_shot - float(stamp_cfg.get("delay", 0.08))) / 0.16)
    alpha_u = cut_a * pop_a
    if alpha_u <= 0.02:
        return

    w, h = canvas.size
    safe_l, safe_t, safe_r, safe_b = safe_rect(canvas.size)
    raw_r = stamp_cfg.get("asset_size_ratio") if stamp_cfg.get("asset_size_ratio") is not None else stamp_cfg.get("size_ratio")
    eff_r = clamp_asset_size_ratio("stamp", float(raw_r) if raw_r is not None else None, 7.0)
    stamp_w = min(safe_r - safe_l - 12, max(120, round(w * eff_r)))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    f_sz = max(14, round(stamp_w * 0.17))
    fnt_date = get_font(f_sz, "extrabold")
    tb = drw.textbbox((0, 0), txt_raw, font=fnt_date)
    while (tb[2] - tb[0]) > stamp_w - 28 and f_sz > 12:
        f_sz -= 1
        fnt_date = get_font(f_sz, "extrabold")
        tb = drw.textbbox((0, 0), txt_raw, font=fnt_date)

    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    box_w = max(stamp_w, tw + 28)
    box_h = max(round(th * 2.05), 36)
    bx1 = safe_r - 8
    bx0 = max(safe_l + 6, bx1 - box_w)
    by0 = max(safe_t + 8, min(safe_b - box_h - 10, content_top + round(h * 0.008)))
    by1 = by0 + box_h

    a_bg = round(224 * alpha_u)
    drw.rounded_rectangle(
        (bx0, by0, bx1, by1),
        radius=12,
        fill=(24, 21, 16, a_bg),
        outline=(250, 204, 21, round(130 * alpha_u)),
        width=2,
    )
    tx = bx0 + (box_w - tw) * 0.5 - tb[0]
    ty = by0 + (box_h - th) * 0.5 - tb[1]
    drw.text((tx + 2, ty + 2), txt_raw, font=fnt_date, fill=(0, 0, 0, round(185 * alpha_u)))
    drw.text((tx, ty), txt_raw, font=fnt_date, fill=(254, 249, 231, round(250 * alpha_u)))

    # Progressive hand-drawn golden highlighter oval (signature ls_moc look)
    draw_u = smoothstep((t_shot - float(stamp_cfg.get("delay", 0.10))) / 0.38)
    if draw_u > 0.04:
        cx_o = 0.5 * (bx0 + bx1)
        cy_o = 0.5 * (by0 + by1)
        rx_o = box_w * 0.45
        ry_o = box_h * 0.41
        steps = 36
        end_i = max(2, round(steps * draw_u))
        loop_pts: list[tuple[float, float]] = []
        for i in range(end_i + 1):
            ang = -math.pi * 0.72 + (i / float(steps)) * (math.tau * 1.06)
            wob = 1.0 + 0.03 * math.sin(ang * 3.0)
            loop_pts.append((cx_o + math.cos(ang) * rx_o * wob, cy_o + math.sin(ang) * ry_o * wob))
        drw.line(loop_pts, fill=(250, 204, 21, round(242 * alpha_u)), width=max(3, round(w * 0.0046)), joint="curve")

    clip_to_safe_rect(layer, safe_rect(canvas.size))
    canvas.alpha_composite(layer)
