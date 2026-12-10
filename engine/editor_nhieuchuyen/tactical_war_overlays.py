"""System-wide VEBAY V23.5 Tactical War Animation Pack on modern 3D satellite/globe layers.

Reads purely data-driven per-shot configurations (`tactical_arrows`, `frontline_fill`,
`unit_blocks`, `clash_pulse`, `live_timeline_bar`) with zero episode/battle hardcoding.
All layers reset cleanly between shots and obey Safe-Zone (x: 0.08..0.84, y: 0.20..0.68).
"""
from __future__ import annotations

import math
from typing import Any, Callable

from PIL import Image, ImageDraw

from .tokens import (
    clamp01,
    clip_to_safe_rect,
    ease_in_out_cubic,
    ease_out_cubic,
    get_font,
    normalize_render_glyphs,
    resolve_color,
    safe_rect,
    smoothstep,
)

TACTICAL_FACTION_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (239, 68, 68),       # #EF4444
    "blue": (56, 189, 248),     # #38BDF8
    "gold": (250, 204, 21),     # #FACC15
    "emerald": (34, 197, 94),   # #22C55E
}


def resolve_faction_color(val: Any, fallback: tuple[int, int, int] = (239, 68, 68)) -> tuple[int, int, int]:
    """Resolve standardized faction RGB color ('red', 'blue', 'gold', 'emerald', or hex)."""
    if isinstance(val, str):
        key = val.strip().lower()
        if key in TACTICAL_FACTION_COLORS:
            return TACTICAL_FACTION_COLORS[key]
    return resolve_color(val, fallback)


def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int], pad: int = 6) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _nudge_box_inside_safe(
    cx: float,
    cy: float,
    bw: int,
    bh: int,
    bounds: tuple[int, int, int, int],
    avoid_boxes: list[tuple[int, int, int, int]],
) -> tuple[int, int]:
    """Keep box center close to anchor while avoiding collisions and staying strictly in bounds."""
    sl, st, sr, sb = bounds
    min_x = sl + 4
    max_x = max(min_x, sr - bw - 4)
    min_y = st + 4
    max_y = max(min_y, sb - bh - 4)

    base_x = max(min_x, min(max_x, round(cx - bw * 0.5)))
    base_y = max(min_y, min(max_y, round(cy - bh * 0.5)))
    if not avoid_boxes:
        return base_x, base_y

    best_xy = (base_x, base_y)
    best_score = float("inf")
    step_x = max(12, round(bw * 0.65))
    step_y = max(12, round(bh * 0.90))
    offsets = (
        (0, 0),
        (0, -step_y), (0, step_y), (-step_x, 0), (step_x, 0),
        (0, -step_y * 2), (0, step_y * 2), (-step_x, -step_y), (step_x, step_y),
    )
    for dx, dy in offsets:
        x0 = max(min_x, min(max_x, base_x + dx))
        y0 = max(min_y, min(max_y, base_y + dy))
        cand = (x0, y0, x0 + bw, y0 + bh)
        ov = sum(
            max(0, min(cand[2], ab[2] + 6) - max(cand[0], ab[0] - 6))
            * max(0, min(cand[3], ab[3] + 6) - max(cand[1], ab[1] - 6))
            for ab in avoid_boxes
        )
        if ov == 0:
            return x0, y0
        dist_pen = math.hypot(x0 - base_x, y0 - base_y) * 0.1
        if ov + dist_pen < best_score:
            best_score = ov + dist_pen
            best_xy = (x0, y0)
    return best_xy


def _sample_bezier_curve(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    n_steps: int = 32,
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(n_steps + 1):
        u = i / float(n_steps)
        mu = 1.0 - u
        lon = mu * mu * p0[0] + 2.0 * mu * u * p1[0] + u * u * p2[0]
        lat = mu * mu * p0[1] + 2.0 * mu * u * p1[1] + u * u * p2[1]
        pts.append((lon, lat))
    return pts


def _trim_polyline(pts: list[tuple[float, float]], frac: float) -> tuple[list[tuple[float, float]], tuple[float, float], float]:
    if len(pts) < 2 or frac <= 0.01:
        p0 = pts[0] if pts else (0.0, 0.0)
        return [], p0, 0.0
    segs = []
    tot = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        segs.append((a, b, d))
        tot += d
    if tot <= 1e-4:
        return [], pts[0], 0.0
    target = tot * clamp01(frac)
    acc = 0.0
    out = [pts[0]]
    end_xy = pts[0]
    ang = 0.0
    for a, b, d in segs:
        if d <= 1e-5:
            continue
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        if acc + d < target:
            out.append(b)
            end_xy = b
            acc += d
        else:
            r = max(0.0, min(1.0, (target - acc) / d))
            px = a[0] + (b[0] - a[0]) * r
            py = a[1] + (b[1] - a[1]) * r
            out.append((px, py))
            end_xy = (px, py)
            break
    return out, end_xy, ang


def _auto_curve_control(p0: tuple[float, float], p2: tuple[float, float], offset_deg: float) -> tuple[float, float]:
    mx = 0.5 * (p0[0] + p2[0])
    my = 0.5 * (p0[1] + p2[1])
    dx = p2[0] - p0[0]
    dy = p2[1] - p0[1]
    mag = max(1e-5, math.hypot(dx, dy))
    nx, ny = -dy / mag, dx / mag
    return (mx + nx * offset_deg, my + ny * offset_deg)


def _resample_ring(ring: list[tuple[float, float]], target_n: int) -> list[tuple[float, float]]:
    if not ring:
        return []
    out: list[tuple[float, float]] = []
    n = len(ring)
    for k in range(target_n):
        pos = (k / float(max(1, target_n))) * n
        i0 = int(pos) % n
        i1 = (i0 + 1) % n
        f = pos - int(pos)
        out.append((ring[i0][0] * (1.0 - f) + ring[i1][0] * f, ring[i0][1] * (1.0 - f) + ring[i1][1] * f))
    return out


def draw_frontline_fill(
    layer: Image.Image,
    frontlines_spec: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    visible_fn: Callable[[float, float], bool] | None,
    t_shot: float,
    size: tuple[int, int],
) -> None:
    """Render translucent territory control zones with animating advance/retreat/encirclement fronts."""
    if not frontlines_spec:
        return
    w, _ = size
    draw = ImageDraw.Draw(layer, "RGBA")
    for spec in frontlines_spec:
        if not isinstance(spec, dict):
            continue
        pts_raw = spec.get("points") or []
        if len(pts_raw) < 3:
            continue
        delay = float(spec.get("delay", 0.04))
        dur = max(0.08, float(spec.get("duration", 0.65)))
        u = ease_in_out_cubic(clamp01((t_shot - delay) / dur))
        if u <= 0.02:
            continue

        mode = str(spec.get("mode") or "advance").strip().lower()
        col = resolve_faction_color(spec.get("faction") or spec.get("color"), TACTICAL_FACTION_COLORS["red"])
        alpha_norm = max(0.22, min(0.34, float(spec.get("alpha", 0.28))))
        end_ring = [(float(p[0]), float(p[1])) for p in pts_raw]

        if mode == "encirclement":
            ctr_raw = spec.get("center")
            if isinstance(ctr_raw, (list, tuple)) and len(ctr_raw) >= 2:
                cx_ll, cy_ll = float(ctr_raw[0]), float(ctr_raw[1])
            else:
                cx_ll = sum(p[0] for p in end_ring) / len(end_ring)
                cy_ll = sum(p[1] for p in end_ring) / len(end_ring)
            # Sweeping pincer encirclement closing around pocket
            k_count = max(3, min(len(end_ring), round(3 + (len(end_ring) - 3) * u)))
            active_geo = []
            for p_geo in end_ring[:k_count]:
                scale_in = 1.25 - 0.25 * u
                active_geo.append((cx_ll + (p_geo[0] - cx_ll) * scale_in, cy_ll + (p_geo[1] - cy_ll) * scale_in))
            if u >= 0.96:
                active_geo = end_ring
        else:
            start_raw = spec.get("start_points")
            if isinstance(start_raw, (list, tuple)) and len(start_raw) >= 3:
                start_ring = _resample_ring([(float(p[0]), float(p[1])) for p in start_raw], len(end_ring))
            elif mode == "retreat":
                # Contract inward toward baseline anchor edge [0..1]
                ax0, ay0 = end_ring[0]
                ax1, ay1 = end_ring[1]
                start_ring = end_ring
                end_ring = [
                    (ax0 + (ax1 - ax0) * (k / float(max(1, len(start_ring) - 1))), ay0 + (ay1 - ay0) * (k / float(max(1, len(start_ring) - 1))))
                    for k in range(len(start_ring))
                ]
            else:
                # Advance forward from anchor baseline edge toward target polygon
                ax0, ay0 = end_ring[0]
                ax1, ay1 = end_ring[1]
                start_ring = [
                    (ax0 + (ax1 - ax0) * (k / float(max(1, len(end_ring) - 1))), ay0 + (ay1 - ay0) * (k / float(max(1, len(end_ring) - 1))))
                    for k in range(len(end_ring))
                ]
            active_geo = [
                (
                    s_pt[0] + (e_pt[0] - s_pt[0]) * u,
                    s_pt[1] + (e_pt[1] - s_pt[1]) * u,
                )
                for s_pt, e_pt in zip(start_ring, end_ring)
            ]

        if visible_fn is not None:
            screen_pts = [project_fn(ln, lt) for ln, lt in active_geo if visible_fn(ln, lt)]
        else:
            screen_pts = [project_fn(ln, lt) for ln, lt in active_geo]
        if len(screen_pts) < 3:
            continue

        fill_a = round(alpha_norm * 255.0 * min(1.0, u * 1.4))
        edge_a = round(235.0 * min(1.0, u * 1.4))
        glow_w = max(6, round(w * 0.011))
        line_w = max(2, round(w * 0.0040))
        draw.polygon(screen_pts, fill=(col[0], col[1], col[2], fill_a))
        closed = screen_pts + [screen_pts[0]]
        draw.line(closed, fill=(col[0], col[1], col[2], round(edge_a * 0.34)), width=glow_w, joint="curve")
        draw.line(closed, fill=(col[0], col[1], col[2], edge_a), width=line_w, joint="curve")


def draw_tactical_arrows(
    layer: Image.Image,
    arrows_spec: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    visible_fn: Callable[[float, float], bool] | None,
    t_shot: float,
    size: tuple[int, int],
) -> list[dict[str, Any]]:
    """Render thick tapered military advance/pincer arrows along 3D/2.5D Bezier curves."""
    if not arrows_spec:
        return []
    w, _ = size
    draw = ImageDraw.Draw(layer, "RGBA")
    active_heads: list[dict[str, Any]] = []

    for idx, spec in enumerate(arrows_spec):
        if not isinstance(spec, dict):
            continue
        p_from = spec.get("from")
        p_to = spec.get("to")
        if not (isinstance(p_from, (list, tuple)) and len(p_from) >= 2 and isinstance(p_to, (list, tuple)) and len(p_to) >= 2):
            continue
        p0 = (float(p_from[0]), float(p_from[1]))
        p2 = (float(p_to[0]), float(p_to[1]))
        ctrl = spec.get("control")
        if isinstance(ctrl, (list, tuple)) and len(ctrl) >= 2:
            p1 = (float(ctrl[0]), float(ctrl[1]))
        else:
            chord = math.hypot(p2[0] - p0[0], p2[1] - p0[1])
            sign = 1.0 if (idx % 2 == 0) else -1.0
            off_deg = float(spec.get("curve_offset_deg", sign * max(0.08, chord * 0.18)))
            p1 = _auto_curve_control(p0, p2, off_deg)

        delay = float(spec.get("delay", 0.06))
        dur = max(0.10, float(spec.get("duration", 0.58)))
        prog = ease_out_cubic(clamp01((t_shot - delay) / dur))
        if prog <= 0.03:
            continue

        geo_curve = _sample_bezier_curve(p0, p1, p2, n_steps=34)
        if visible_fn is not None:
            scr_curve = [project_fn(ln, lt) for ln, lt in geo_curve if visible_fn(ln, lt)]
        else:
            scr_curve = [project_fn(ln, lt) for ln, lt in geo_curve]
        if len(scr_curve) < 3:
            continue

        sub_pts, head_xy, head_ang = _trim_polyline(scr_curve, prog)
        if len(sub_pts) < 2:
            continue

        col = resolve_faction_color(spec.get("faction") or spec.get("color"), TACTICAL_FACTION_COLORS["red"])
        faction_key = str(spec.get("faction") or spec.get("color") or "red").strip().lower()
        body_hw = max(4.0, w * float(spec.get("width_ratio", 0.011)))
        dashed = bool(spec.get("dashed", False))
        alpha_u = min(1.0, prog * 2.2)

        # Reserve tip for arrowhead so tapered shaft joins cleanly into arrowhead notch
        head_len = max(14.0, body_hw * 2.65)
        ca, sa = math.cos(head_ang), math.sin(head_ang)
        tip = head_xy
        notch = (tip[0] - ca * head_len * 0.72, tip[1] - sa * head_len * 0.72)
        base_l = (tip[0] - ca * head_len - sa * (body_hw * 1.95), tip[1] - sa * head_len + ca * (body_hw * 1.95))
        base_r = (tip[0] - ca * head_len + sa * (body_hw * 1.95), tip[1] - sa * head_len - ca * (body_hw * 1.95))

        if dashed:
            dash_step = max(2, len(sub_pts) // 8)
            for k in range(0, len(sub_pts) - 1, dash_step * 2):
                seg = sub_pts[k: min(len(sub_pts), k + dash_step + 1)]
                if len(seg) >= 2:
                    draw.line(seg, fill=(col[0], col[1], col[2], round(90 * alpha_u)), width=round(body_hw * 2.3), joint="curve")
                    draw.line(seg, fill=(col[0], col[1], col[2], round(240 * alpha_u)), width=round(body_hw * 1.5), joint="curve")
                    draw.line(seg, fill=(255, 255, 255, round(220 * alpha_u)), width=max(2, round(body_hw * 0.55)), joint="curve")
        else:
            # Build thick tapered left/right contour polygon along sub_pts
            left_pts: list[tuple[float, float]] = []
            right_pts: list[tuple[float, float]] = []
            n_s = len(sub_pts)
            for si in range(n_s):
                if si == 0:
                    tx = sub_pts[1][0] - sub_pts[0][0]
                    ty = sub_pts[1][1] - sub_pts[0][1]
                elif si == n_s - 1:
                    tx = sub_pts[si][0] - sub_pts[si - 1][0]
                    ty = sub_pts[si][1] - sub_pts[si - 1][1]
                else:
                    tx = sub_pts[si + 1][0] - sub_pts[si - 1][0]
                    ty = sub_pts[si + 1][1] - sub_pts[si - 1][1]
                mag = max(1e-4, math.hypot(tx, ty))
                nx, ny = -ty / mag, tx / mag
                t_u = si / float(max(1, n_s - 1))
                hw_i = body_hw * (0.48 + 0.54 * t_u)
                left_pts.append((sub_pts[si][0] + nx * hw_i, sub_pts[si][1] + ny * hw_i))
                right_pts.append((sub_pts[si][0] - nx * hw_i, sub_pts[si][1] - ny * hw_i))
            shaft_poly = left_pts + list(reversed(right_pts))
            draw.line(sub_pts, fill=(col[0], col[1], col[2], round(82 * alpha_u)), width=max(10, round(body_hw * 3.1)), joint="curve")
            draw.polygon(shaft_poly, fill=(col[0], col[1], col[2], round(238 * alpha_u)))
            draw.line(sub_pts, fill=(255, 250, 224, round(225 * alpha_u)), width=max(2, round(body_hw * 0.42)), joint="curve")

        # Glowing sharp arrowhead
        draw.polygon([tip, base_l, notch, base_r], fill=(col[0], col[1], col[2], round(248 * alpha_u)), outline=(255, 255, 255, round(240 * alpha_u)))

        head_ll = geo_curve[min(len(geo_curve) - 1, max(0, round(prog * (len(geo_curve) - 1))))]
        active_heads.append({
            "screen": head_xy,
            "lon": head_ll[0],
            "lat": head_ll[1],
            "faction": faction_key,
            "progress": prog,
        })
    return active_heads


def _draw_nato_symbol_icon(
    draw: ImageDraw.ImageDraw,
    unit_type: str,
    bx0: int,
    by0: int,
    bw: int,
    bh: int,
    alpha_byte: int,
) -> None:
    ut = str(unit_type or "infantry").strip().lower()
    pad_x = max(5, round(bw * 0.16))
    pad_y = max(4, round(bh * 0.20))
    ix0, iy0, ix1, iy1 = bx0 + pad_x, by0 + pad_y, bx0 + bw - pad_x, by0 + bh - pad_y
    cx, cy = (ix0 + ix1) * 0.5, (iy0 + iy1) * 0.5
    fg = (255, 255, 255, alpha_byte)
    lw = max(2, round(min(bw, bh) * 0.11))

    if ut in {"armor", "tank", "mechanized", "armored"}:
        draw.rounded_rectangle((ix0, iy0 + round((iy1 - iy0) * 0.15), ix1, iy1 - round((iy1 - iy0) * 0.15)), radius=max(4, round((iy1 - iy0) * 0.35)), outline=fg, width=lw)
    elif ut in {"naval", "navy", "fleet", "ship"}:
        w_n = (ix1 - ix0) * 0.40
        h_n = (iy1 - iy0) * 0.36
        draw.polygon([(cx - w_n, cy - h_n * 0.3), (cx + w_n, cy - h_n * 0.3), (cx + w_n * 0.55, cy + h_n), (cx - w_n * 0.55, cy + h_n)], outline=fg, width=lw)
        draw.line([(cx, cy - h_n), (cx, cy - h_n * 0.3)], fill=fg, width=lw)
    elif ut in {"air", "aircraft", "airforce"}:
        w_a = (ix1 - ix0) * 0.42
        h_a = (iy1 - iy0) * 0.35
        draw.polygon([(cx - w_a, cy - h_a), (cx - w_a, cy + h_a), (cx, cy)], fill=fg)
        draw.polygon([(cx + w_a, cy - h_a), (cx + w_a, cy + h_a), (cx, cy)], fill=fg)
    else:  # NATO Infantry 'X'
        draw.line([(ix0, iy0), (ix1, iy1)], fill=fg, width=lw)
        draw.line([(ix0, iy1), (ix1, iy0)], fill=fg, width=lw)


def draw_unit_blocks_and_clashes(
    layer: Image.Image,
    units_spec: list[dict[str, Any]],
    clashes_spec: list[dict[str, Any]],
    arrow_heads: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    visible_fn: Callable[[float, float], bool] | None,
    t_shot: float,
    shot_dur_s: float,
    size: tuple[int, int],
    avoid_boxes: list[tuple[int, int, int, int]],
) -> None:
    """Render modern NATO unit blocks sliding along paths & 0.4s clash shockwave rings."""
    w, h = size
    srect = safe_rect(size)
    draw = ImageDraw.Draw(layer, "RGBA")
    placed_boxes = list(avoid_boxes)
    unit_heads: list[dict[str, Any]] = []

    for spec in units_spec:
        if not isinstance(spec, dict):
            continue
        path = spec.get("path") or ([spec.get("pos")] if spec.get("pos") else [])
        pts = [(float(p[0]), float(p[1])) for p in path if isinstance(p, (list, tuple)) and len(p) >= 2]
        if not pts:
            continue
        delay = float(spec.get("delay", 0.08))
        dur = max(0.10, float(spec.get("duration", 0.65)))
        u = ease_out_cubic(clamp01((t_shot - delay) / dur))
        alpha_u = smoothstep((t_shot - max(0.0, delay - 0.04)) / 0.12)
        if alpha_u <= 0.03:
            continue

        if len(pts) == 1:
            lon, lat = pts[0]
        else:
            fpos = u * (len(pts) - 1)
            i0 = min(len(pts) - 2, int(fpos))
            frac = fpos - i0
            lon = pts[i0][0] * (1.0 - frac) + pts[i0 + 1][0] * frac
            lat = pts[i0][1] * (1.0 - frac) + pts[i0 + 1][1] * frac
        if visible_fn is not None and not visible_fn(lon, lat):
            continue
        sx, sy = project_fn(lon, lat)
        bw = max(32, round(w * 0.044))
        bh = max(22, round(bw * 0.66))
        bx, by = _nudge_box_inside_safe(sx, sy, bw, bh, srect, placed_boxes)
        placed_boxes.append((bx, by, bx + bw, by + bh))

        col = resolve_faction_color(spec.get("faction") or spec.get("color"), TACTICAL_FACTION_COLORS["blue"])
        a_byte = round(242 * alpha_u)
        draw.rounded_rectangle(
            (bx - 2, by - 2, bx + bw + 2, by + bh + 2),
            radius=7,
            fill=(8, 12, 20, round(155 * alpha_u)),
        )
        draw.rounded_rectangle(
            (bx, by, bx + bw, by + bh),
            radius=6,
            fill=(col[0], col[1], col[2], a_byte),
            outline=(255, 255, 255, a_byte),
            width=2,
        )
        _draw_nato_symbol_icon(draw, str(spec.get("unit_type") or spec.get("type") or "infantry"), bx, by, bw, bh, a_byte)

        lbl = normalize_render_glyphs(str(spec.get("label") or "").strip()).upper()[:14]
        if lbl:
            fnt = get_font(max(10, round(w * 0.0145)), "extrabold")
            bb = draw.textbbox((0, 0), lbl, font=fnt)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            lx, ly = _nudge_box_inside_safe(bx + bw * 0.5, by + bh + th * 0.5 + 8, tw + 10, th + 6, srect, placed_boxes)
            placed_boxes.append((lx, ly, lx + tw + 10, ly + th + 6))
            draw.rounded_rectangle((lx, ly, lx + tw + 10, ly + th + 6), radius=5, fill=(10, 16, 28, round(215 * alpha_u)), outline=(col[0], col[1], col[2], round(190 * alpha_u)), width=1)
            draw.text((lx + 5 - bb[0], ly + 3 - bb[1]), lbl, font=fnt, fill=(248, 250, 252, a_byte))

        unit_heads.append({
            "lon": lon,
            "lat": lat,
            "screen": (bx + bw * 0.5, by + bh * 0.5),
            "faction": str(spec.get("faction") or spec.get("color") or "blue").strip().lower(),
        })

    # Collect explicit + auto-detected clash points
    resolved_clashes: list[dict[str, Any]] = []
    for cl in clashes_spec or []:
        if isinstance(cl, dict) and "lon" in cl and "lat" in cl:
            resolved_clashes.append({
                "lon": float(cl["lon"]),
                "lat": float(cl["lat"]),
                "trigger_t": float(cl.get("trigger_t", 0.52)),
            })

    if not resolved_clashes:
        all_movers = [h_item for h_item in arrow_heads if h_item.get("progress", 0.0) >= 0.65] + unit_heads
        for i in range(len(all_movers)):
            for j in range(i + 1, len(all_movers)):
                a, b = all_movers[i], all_movers[j]
                if a["faction"] != b["faction"] and math.hypot(a["lon"] - b["lon"], a["lat"] - b["lat"]) <= 0.14:
                    resolved_clashes.append({
                        "lon": 0.5 * (a["lon"] + b["lon"]),
                        "lat": 0.5 * (a["lat"] + b["lat"]),
                        "trigger_t": min(0.75, float(t_shot)),
                    })
                    break
            if resolved_clashes:
                break

    dur_norm = min(0.45, max(0.08, 0.40 / max(1.2, float(shot_dur_s))))
    sl, st, sr, sb = srect
    for cl in resolved_clashes:
        if visible_fn is not None and not visible_fn(cl["lon"], cl["lat"]):
            continue
        t0_c = float(cl["trigger_t"])
        if t_shot < t0_c or t_shot > t0_c + dur_norm:
            continue
        cu = clamp01((t_shot - t0_c) / dur_norm)
        cx_s, cy_s = project_fn(cl["lon"], cl["lat"])
        cx_s = max(sl + 12, min(sr - 12, cx_s))
        cy_s = max(st + 12, min(sb - 12, cy_s))
        fade = 1.0 - ease_out_cubic(cu)
        r_outer = max(14.0, w * (0.022 + 0.068 * ease_out_cubic(cu)))
        r_inner = max(8.0, w * (0.010 + 0.036 * cu))
        draw.ellipse((cx_s - r_outer, cy_s - r_outer, cx_s + r_outer, cy_s + r_outer), outline=(239, 68, 68, round(240 * fade)), width=max(3, round(w * 0.0045)))
        draw.ellipse((cx_s - r_inner, cy_s - r_inner, cx_s + r_inner, cy_s + r_inner), outline=(250, 204, 21, round(248 * fade)), width=max(2, round(w * 0.0032)))
        flash_r = max(6.0, w * 0.020 * (1.0 - cu * 0.65))
        draw.ellipse((cx_s - flash_r, cy_s - flash_r, cx_s + flash_r, cy_s + flash_r), fill=(250, 204, 21, round(215 * fade)))


def draw_live_timeline_bar(
    canvas: Image.Image,
    bar_spec: dict[str, Any] | None,
    t_shot: float,
    size: tuple[int, int],
) -> int:
    """Render ultra-slim live tactical timeline bar strictly inside Safe-Zone top y=[20%..23%]."""
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    if not isinstance(bar_spec, dict) or not bar_spec:
        return safe_t
    start_lbl = normalize_render_glyphs(str(bar_spec.get("start_label") or "").strip()).upper()
    end_lbl = normalize_render_glyphs(str(bar_spec.get("end_label") or "").strip()).upper()
    if not start_lbl and not end_lbl:
        return safe_t

    delay = float(bar_spec.get("delay", 0.02))
    rev = smoothstep((t_shot - delay) / 0.12)
    if rev <= 0.02:
        return round(h * 0.232)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    y0 = max(safe_t + 2, round(h * 0.201))
    bar_h = max(26, min(round(h * 0.028), round(h * 0.230) - y0))
    y1 = min(round(h * 0.232), y0 + bar_h)
    x0 = safe_l + round(w * 0.006)
    x1 = safe_r - round(w * 0.006)

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=bar_h // 2,
        fill=(10, 16, 28, round(214 * rev)),
        outline=(255, 255, 255, round(68 * rev)),
        width=1,
    )
    fnt = get_font(max(11, round(w * 0.0155)), "extrabold")
    pad_x = round(w * 0.016)
    cy = (y0 + y1) * 0.5
    bb_s = draw.textbbox((0, 0), start_lbl, font=fnt) if start_lbl else (0, 0, 0, 0)
    bb_e = draw.textbbox((0, 0), end_lbl, font=fnt) if end_lbl else (0, 0, 0, 0)
    sw = bb_s[2] - bb_s[0]
    ew = bb_e[2] - bb_e[0]

    if start_lbl:
        draw.text((x0 + pad_x - bb_s[0], cy - (bb_s[3] - bb_s[1]) * 0.5 - bb_s[1]), start_lbl, font=fnt, fill=(226, 232, 240, round(242 * rev)))
    if end_lbl:
        draw.text((x1 - pad_x - ew - bb_e[0], cy - (bb_e[3] - bb_e[1]) * 0.5 - bb_e[1]), end_lbl, font=fnt, fill=(250, 204, 21, round(248 * rev)))

    track_x0 = x0 + pad_x + sw + round(w * 0.016)
    track_x1 = x1 - pad_x - ew - round(w * 0.016)
    if track_x1 > track_x0 + 24:
        ty0 = round(cy - max(3, bar_h * 0.14))
        ty1 = round(cy + max(3, bar_h * 0.14))
        draw.rounded_rectangle((track_x0, ty0, track_x1, ty1), radius=3, fill=(255, 255, 255, round(42 * rev)))
        fill_u = ease_out_cubic(clamp01(t_shot / 0.92))
        col = resolve_faction_color(bar_spec.get("faction") or bar_spec.get("color"), TACTICAL_FACTION_COLORS["gold"])
        cur_x = round(track_x0 + (track_x1 - track_x0) * fill_u)
        if cur_x > track_x0 + 2:
            draw.rounded_rectangle((track_x0, ty0, cur_x, ty1), radius=3, fill=(col[0], col[1], col[2], round(245 * rev)))
        kr = max(5, round(bar_h * 0.24))
        draw.ellipse((cur_x - kr, cy - kr, cur_x + kr, cy + kr), fill=(255, 255, 255, round(252 * rev)), outline=(col[0], col[1], col[2], round(252 * rev)), width=2)

    clip_to_safe_rect(layer, safe_rect(size))
    canvas.alpha_composite(layer)
    return y1 + round(h * 0.008)


def detect_tactical_clash_cues(tactical_cfg: dict[str, Any] | None, shot_dur_s: float) -> list[dict[str, Any]]:
    """Return shot-relative SFX triggers ('sub_hit', 'radar_ping') synced to clash pulses."""
    if not isinstance(tactical_cfg, dict) or not tactical_cfg:
        return []
    out: list[dict[str, Any]] = []
    clashes = tactical_cfg.get("clash_pulse") or tactical_cfg.get("clashes") or []
    for cl in clashes:
        if isinstance(cl, dict):
            trig = clamp01(float(cl.get("trigger_t", 0.52)))
            out.append({"cue": "sub_hit", "at_s": round(trig * max(1.0, float(shot_dur_s)), 3)})
            out.append({"cue": "radar_ping", "at_s": round(max(0.05, trig * max(1.0, float(shot_dur_s)) - 0.12), 3)})
    if not out and (tactical_cfg.get("tactical_arrows") or tactical_cfg.get("unit_blocks")):
        # Auto detect opposing-faction convergence timing hint
        arrows = [a for a in (tactical_cfg.get("tactical_arrows") or []) if isinstance(a, dict)]
        factions = {str(a.get("faction") or a.get("color") or "red").lower() for a in arrows}
        if len(factions) >= 2 and any(
            math.hypot(float(a["to"][0]) - float(b["to"][0]), float(a["to"][1]) - float(b["to"][1])) <= 0.20
            for i, a in enumerate(arrows)
            for b in arrows[i + 1:]
            if isinstance(a.get("to"), (list, tuple)) and isinstance(b.get("to"), (list, tuple))
        ):
            out.append({"cue": "sub_hit", "at_s": round(0.55 * max(1.0, float(shot_dur_s)), 3)})
    return out


def render_tactical_war_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    project_fn: Callable[[float, float], tuple[float, float]],
    visible_fn: Callable[[float, float], bool] | None,
    tactical_cfg: dict[str, Any] | None,
    t_shot: float,
    *,
    shot_dur_s: float = 5.0,
    avoid_boxes: list[tuple[int, int, int, int]] | None = None,
    inset_bounds: tuple[int, int, int, int] | None = None,
) -> None:
    """Stateless per-shot tactical war compositor; fresh transparent layer avoids any cross-shot leak."""
    if not isinstance(tactical_cfg, dict) or not tactical_cfg:
        return
    frontlines = list(tactical_cfg.get("frontline_fill") or tactical_cfg.get("frontlines") or [])
    arrows = list(tactical_cfg.get("tactical_arrows") or tactical_cfg.get("arrows") or [])
    units = list(tactical_cfg.get("unit_blocks") or tactical_cfg.get("units") or [])
    clashes = list(tactical_cfg.get("clash_pulse") or tactical_cfg.get("clashes") or [])
    if not (frontlines or arrows or units or clashes):
        return

    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_frontline_fill(layer, frontlines, project_fn, visible_fn, t_shot, size)
    heads = draw_tactical_arrows(layer, arrows, project_fn, visible_fn, t_shot, size)
    draw_unit_blocks_and_clashes(
        layer,
        units,
        clashes,
        heads,
        project_fn,
        visible_fn,
        t_shot,
        shot_dur_s,
        size,
        list(avoid_boxes or ()),
    )
    clip_to_safe_rect(layer, inset_bounds or safe_rect(size))
    canvas.alpha_composite(layer)
