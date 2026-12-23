"""Real A -> B Routing (OSRM cached road routes + offline spline fallback, duong_bay Great Circle, duong_bien sea lanes)."""
from __future__ import annotations

import hashlib
import json
import math
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw

from ..map_tiles_and_osm import _chaikin_smooth, _sample_polyline_slice
from ..tokens import ROOT, clamp01, clip_to_safe_rect, resolve_color, safe_rect, slerp_lonlat, smoothstep, get_font
from engine.entity_3d.visual_context import geo_at_screen_progress, validate_route_context, ROUTE_STYLES, bank_for_turn

ROUTE_CACHE_DIR = ROOT / "cache" / "mapeffect_routes"

TRANSPORT_MODES: dict[str, dict[str, Any]] = {
    "oto": {"osrm_profile": "driving", "default_color": "amber", "default_vehicle": "xe_con", "kind": "road"},
    "xe_may": {"osrm_profile": "bike", "default_color": "cyan", "default_vehicle": "xe_may", "kind": "road"},
    "di_bo": {"osrm_profile": "foot", "default_color": "emerald", "default_vehicle": "", "kind": "road"},
    "duong_bay": {"osrm_profile": "", "default_color": "gold", "default_vehicle": "may_bay", "kind": "air"},
    "duong_bien": {"osrm_profile": "", "default_color": "cyan", "default_vehicle": "tau_container", "kind": "sea"},
}

_MODE_ALIASES: dict[str, str] = {
    "car": "oto", "driving": "oto", "oto": "oto", "o_to": "oto",
    "motorbike": "xe_may", "bike": "xe_may", "xe_may": "xe_may",
    "walk": "di_bo", "foot": "di_bo", "walking": "di_bo", "di_bo": "di_bo",
    "air": "duong_bay", "flight": "duong_bay", "fly": "duong_bay", "duong_bay": "duong_bay",
    "sea": "duong_bien", "maritime": "duong_bien", "ship": "duong_bien", "duong_bien": "duong_bien",
}


def resolve_transport_mode(mode: str) -> str:
    raw = str(mode or "oto").strip().casefold().replace("-", "_").replace(" ", "_")
    return _MODE_ALIASES.get(raw, raw if raw in TRANSPORT_MODES else "oto")


def _great_circle_points(
    start_ll: tuple[float, float],
    end_ll: tuple[float, float],
    *,
    steps: int = 44,
    elevated_arc: bool = True,
) -> list[list[float]]:
    lon0, lat0 = float(start_ll[0]), float(start_ll[1])
    lon1, lat1 = float(end_ll[0]), float(end_ll[1])
    pts: list[list[float]] = []
    # Subtle visual arc bump perpendicular to azimuth for 3D flight readability on flat tiles
    d_deg = math.hypot(((lon1 - lon0 + 540.0) % 360.0) - 180.0, lat1 - lat0)
    arc_deg = min(3.8, d_deg * 0.08) if elevated_arc else 0.0
    for i in range(steps + 1):
        u = i / float(steps)
        clon, clat, _ = slerp_lonlat(lon0, lat0, lon1, lat1, u)
        if arc_deg > 1e-4:
            clat = max(-84.5, min(84.5, clat + math.sin(math.pi * u) * arc_deg * 0.35))
        pts.append([round(clon, 5), round(clat, 5)])
    return pts


def _smooth_fallback_spline(
    start_ll: tuple[float, float],
    end_ll: tuple[float, float],
    *,
    waypoints: list[tuple[float, float]] | None = None,
    curvature: float = 0.14,
) -> list[list[float]]:
    raw: list[tuple[float, float]] = [(float(start_ll[0]), float(start_ll[1]))]
    if waypoints:
        raw.extend((float(p[0]), float(p[1])) for p in waypoints if len(p) >= 2)
    raw.append((float(end_ll[0]), float(end_ll[1])))
    if len(raw) == 2:
        (x0, y0), (x1, y1) = raw
        dx = ((x1 - x0 + 540.0) % 360.0) - 180.0
        dy = y1 - y0
        nx, ny = -dy, dx
        c1 = (x0 + dx * 0.33 + nx * curvature, max(-84.5, min(84.5, y0 + dy * 0.33 + ny * curvature)))
        c2 = (x0 + dx * 0.67 - nx * curvature * 0.45, max(-84.5, min(84.5, y0 + dy * 0.67 - ny * curvature * 0.45)))
        raw = [raw[0], c1, c2, raw[1]]
    smoothed = _chaikin_smooth(raw, iterations=3)
    return [[round(p[0], 5), round(p[1], 5)] for p in smoothed]


def _decimate_geo_polyline(pts: list[list[float]] | list[tuple[float, float]], max_points: int = 360) -> list[list[float]]:
    """Reduce oversized road polylines (e.g. 60k OSRM overview=full points) while keeping bends & endpoints exact."""
    n = len(pts)
    cap = max(8, int(max_points))
    if n <= cap:
        return [[round(float(p[0]), 5), round(float(p[1]), 5)] for p in pts]
    # Fast initial stride down to <= cap*4 before iterative Visvalingam-style corner pruning
    pre_cap = cap * 4
    if n > pre_cap:
        idxs = sorted({0, n - 1, *[round(k * (n - 1) / (pre_cap - 1)) for k in range(pre_cap)]})
        work = [(float(pts[i][0]), float(pts[i][1])) for i in idxs]
    else:
        work = [(float(p[0]), float(p[1])) for p in pts]
    # Keep top `cap` points by turning deviation score while preserving endpoints
    while len(work) > cap:
        m = len(work)
        scores: list[tuple[float, int]] = []
        for i in range(1, m - 1):
            ax, ay = work[i - 1]
            bx, by = work[i]
            cx, cy = work[i + 1]
            area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay))
            scores.append((area, i))
        scores.sort(key=lambda item: item[0])
        drop_cnt = min(len(scores), max(1, (m - cap + 1) // 2 if (m - cap) > 64 else (m - cap)))
        drop_set = {scores[k][1] for k in range(drop_cnt)}
        work = [pt for idx_w, pt in enumerate(work) if idx_w not in drop_set]
    return [[round(p[0], 5), round(p[1], 5)] for p in work]


def _query_osrm_route(
    coords: list[tuple[float, float]],
    profile: str,
    *,
    timeout_s: float = 2.5,
) -> list[list[float]] | None:
    coord_str = ";".join(f"{float(ln):.5f},{float(lt):.5f}" for ln, lt in coords)
    url = f"https://router.project-osrm.org/route/v1/{profile}/{coord_str}?overview=full&geometries=geojson"
    req = urllib.request.Request(url, headers={"User-Agent": "VEBAY-GeoEngine/23.5.2"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        routes = data.get("routes") or []
        if routes and isinstance(routes[0], dict):
            geom = routes[0].get("geometry") or {}
            pts = geom.get("coordinates") or []
            if len(pts) >= 2:
                return _decimate_geo_polyline(pts, max_points=360)
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        return None
    return None


def solve_real_route(
    start_lonlat: tuple[float, float] | list[float],
    end_lonlat: tuple[float, float] | list[float],
    *,
    mode: str = "oto",
    waypoints: list[tuple[float, float]] | list[list[float]] | None = None,
    allow_network: bool = True,
    color: str | None = None,
    vehicle: str | None = None,
    dashed: bool | None = None,
) -> dict[str, Any]:
    """Resolve real road/air/maritime route points A -> B using OSRM+cache or offline Great Circle / smooth spline."""
    eff_mode = resolve_transport_mode(mode)
    meta = TRANSPORT_MODES[eff_mode]
    s_ll = (float(start_lonlat[0]), float(start_lonlat[1]))
    e_ll = (float(end_lonlat[0]), float(end_lonlat[1]))
    wp_clean = [(float(p[0]), float(p[1])) for p in (waypoints or []) if len(p) >= 2]
    all_stops = [s_ll, *wp_clean, e_ll]

    source = "offline_spline"
    pts: list[list[float]] = []

    if eff_mode == "duong_bay":
        if wp_clean:
            pts = []
            for a, b in zip(all_stops[:-1], all_stops[1:]):
                seg = _great_circle_points(a, b, steps=24)
                pts.extend(seg if not pts else seg[1:])
        else:
            pts = _great_circle_points(s_ll, e_ll, steps=44)
        source = "great_circle"
    elif eff_mode == "duong_bien":
        pts = _smooth_fallback_spline(s_ll, e_ll, waypoints=wp_clean, curvature=0.18)
        source = "maritime_sea_lane"
    else:
        key_payload = json.dumps({"mode": eff_mode, "stops": [[round(a, 4), round(b, 4)] for a, b in all_stops]})
        ckey = hashlib.sha1(key_payload.encode("utf-8")).hexdigest()[:20]
        ROUTE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_p = ROUTE_CACHE_DIR / f"{ckey}.json"
        if cache_p.is_file():
            try:
                cached = json.loads(cache_p.read_text(encoding="utf-8"))
                if isinstance(cached, dict) and len(cached.get("points") or []) >= 2:
                    pts = _decimate_geo_polyline(cached["points"], max_points=360)
                    source = "osrm_cache"
            except (OSError, ValueError):
                pts = []
        if not pts and allow_network and meta["osrm_profile"]:
            osrm_pts = _query_osrm_route(all_stops, str(meta["osrm_profile"]))
            if osrm_pts:
                pts = osrm_pts
                source = "osrm_live_cached"
                try:
                    cache_p.write_text(json.dumps({"mode": eff_mode, "points": pts}), encoding="utf-8")
                except OSError:
                    pass
        if not pts:
            pts = _smooth_fallback_spline(s_ll, e_ll, waypoints=wp_clean, curvature=0.12)
            source = "offline_road_spline"

    out: dict[str, Any] = {
        "mode": eff_mode,
        "source": source,
        "points": pts,
        "color": color or meta["default_color"],
        "vehicle": meta["default_vehicle"] if vehicle is None else vehicle,
        "dashed": bool(dashed) if dashed is not None else (eff_mode == "duong_bien"),
        "animated_arrow": True,
        "moving_arrows": True,
        "white_core": True,
        "glow": True,
    }
    if source in {"osrm_cache", "osrm_live_cached"}:
        out["route_source"] = f"osrm:{meta['osrm_profile']}"
        out["surface_verified"] = True
    return out


def sample_route_pose(
    points: list[list[float]] | list[tuple[float, float]],
    progress_u: float,
    project_fn: Callable[[float, float], tuple[float, float]],
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> tuple[list[tuple[float, float]], tuple[float, float], tuple[float, float], float]:
    """Return (drawn_screen_pts, head_lonlat, head_screen_xy, heading_rad) at normalized progress_u in [0, 1]."""
    geo_pts = [(float(p[0]), float(p[1])) for p in (points or []) if len(p) >= 2]
    if visible_fn is not None and not all(visible_fn(*p) for p in geo_pts):
        # Never join disjoint visible parts across the hidden side of a globe.
        return [], (0.0, 0.0), (0.0, 0.0), 0.0
    if len(geo_pts) < 2:
        fallback_ll = geo_pts[0] if geo_pts else (0.0, 0.0)
        return [], fallback_ll, project_fn(*fallback_ll), 0.0

    u = clamp01(progress_u)
    spts = [project_fn(ln, lt) for ln, lt in geo_pts]
    drawn, head_xy, _ = _sample_polyline_slice(spts, 0.0, u)
    from .moving_objects_3d import evaluate_polyline_screen_pose
    sx, sy, heading = evaluate_polyline_screen_pose(spts, u)
    return drawn, geo_at_screen_progress(geo_pts, spts, u), (sx, sy), math.radians(heading)


def render_real_route_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    routes_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> list[dict[str, Any]]:
    """Render L3 glowing progressive routes and return head pose metadata for L4 moving objects / moving flags."""
    if not routes_cfg:
        return []
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    poses: list[dict[str, Any]] = []

    for rspec in routes_cfg:
        if not isinstance(rspec, dict):
            continue
        if validate_route_context(rspec):
            continue
        style = ROUTE_STYLES.get(rspec.get("semantic"), {})
        rspec = {**rspec, **style}
        pts = rspec.get("points") or []
        if len(pts) < 2 and rspec.get("from") and rspec.get("to"):
            solved = solve_real_route(
                rspec["from"],
                rspec["to"],
                mode=str(rspec.get("mode") or "oto"),
                waypoints=rspec.get("waypoints"),
                allow_network=bool(rspec.get("allow_network", False)),
                color=rspec.get("color"),
                vehicle=rspec.get("vehicle"),
                dashed=rspec.get("dashed"),
            )
            pts = solved["points"]
        if len(pts) < 2:
            continue
        if len(pts) > 420:
            pts = _decimate_geo_polyline(pts, max_points=360)
        delay = float(rspec.get("delay", 0.05))
        draw_dur = max(0.08, float(rspec.get("draw_duration", 0.58)))
        start_p = float(rspec.get("start_progress", 0.04))
        prog = start_p + (1.0 - start_p) * smoothstep((t_shot - delay) / draw_dur)
        if prog <= 0.01:
            continue

        # Single-pass projection (instead of 3x sample_route_pose calls per frame)
        geo_pts = [(float(p[0]), float(p[1])) for p in pts if len(p) >= 2]
        if visible_fn is not None and not all(visible_fn(*p) for p in geo_pts):
            continue
        if len(geo_pts) < 2:
            continue
        spts = [project_fn(ln, lt) for ln, lt in geo_pts]
        drawn_raw, _, _ = _sample_polyline_slice(spts, 0.0, prog)
        if len(drawn_raw) < 2:
            continue
        from .moving_objects_3d import evaluate_polyline_screen_pose
        sx_h, sy_h, hd_deg = evaluate_polyline_screen_pose(spts, prog)
        head_ll = geo_at_screen_progress(geo_pts, spts, prog)
        head_xy = (sx_h, sy_h)
        head_ang = math.radians(hd_deg)
        dt = .02
        hb_deg = evaluate_polyline_screen_pose(spts, max(0.0, prog - dt))[2]
        ha_deg = evaluate_polyline_screen_pose(spts, min(1.0, prog + dt))[2]

        # Skip sub-pixel (<1.5 px) segments before expensive PIL joint="curve"
        drawn = [drawn_raw[0]]
        for pt_d in drawn_raw[1:-1]:
            if math.hypot(pt_d[0] - drawn[-1][0], pt_d[1] - drawn[-1][1]) >= 1.5:
                drawn.append(pt_d)
        drawn.append(drawn_raw[-1])
        rcol = resolve_color(rspec.get("color"), (56, 189, 248))
        lw = max(3, round(w * float(rspec.get("width_ratio", 0.0052))))
        drw.line(drawn, fill=(rcol[0], rcol[1], rcol[2], 82), width=lw + 9, joint="curve")
        if bool(rspec.get("dashed", False)):
            d_len, g_len = max(12.0, w * 0.017), max(7.0, w * 0.010)
            cum = 0.0
            for pa, pb in zip(drawn[:-1], drawn[1:]):
                seg_d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                if seg_d <= 0.5:
                    continue
                cur = 0.0
                while cur < seg_d:
                    mod_p = cum + cur
                    rem = (d_len + g_len) - (mod_p % (d_len + g_len))
                    step = min(seg_d - cur, rem)
                    if (mod_p % (d_len + g_len)) < d_len:
                        u0, u1 = cur / seg_d, (cur + step) / seg_d
                        drw.line(
                            [(pa[0] + (pb[0] - pa[0]) * u0, pa[1] + (pb[1] - pa[1]) * u0),
                             (pa[0] + (pb[0] - pa[0]) * u1, pa[1] + (pb[1] - pa[1]) * u1)],
                            fill=(rcol[0], rcol[1], rcol[2], 242),
                            width=lw + 1,
                            joint="curve",
                        )
                    cur += max(0.5, step)
                cum += seg_d
        else:
            drw.line(drawn, fill=(8, 12, 20, 185), width=lw + 6, joint="curve")
            drw.line(drawn, fill=(rcol[0], rcol[1], rcol[2], 250), width=lw + 2, joint="curve")
            drw.line(drawn, fill=(255, 255, 255, 165), width=max(1, lw // 3), joint="curve")

        if style.get("arrow") and len(drawn) >= 2:
            ax, ay = head_xy
            length = max(10, w * .014)
            side = length * .5
            dx, dy = math.cos(head_ang), math.sin(head_ang)
            drw.polygon([(ax, ay), (ax - length*dx + side*dy, ay - length*dy - side*dx),
                         (ax - length*dx - side*dy, ay - length*dy + side*dx)], fill=(*rcol[:3], 245))
        semantic = str(rspec.get("semantic") or "")
        if semantic:
            caption = ("MÔ PHỎNG GIẢ ĐỊNH" if rspec.get("scenario") == "hypothetical"
                       else f"{semantic.upper()} · {rspec.get('effective_date', '')}")
            font = get_font(max(11, round(w*.02)))
            drw.text((w*.08, h*.77), caption, font=font, fill=(240, 245, 250, 240),
                     stroke_width=max(1, round(w/540)), stroke_fill=(8, 14, 24, 230))
        poses.append({
            **{key: rspec[key] for key in ("physical_span_m", "dimensions_source", "altitude_m",
                                          "environment", "route_source", "surface_verified", "scenario",
                                          "schematic", "aircraft_class") if key in rspec},
            "route_id": str(rspec.get("id") or f"rt_{len(poses)}"),
            "mode": str(rspec.get("mode") or "oto"),
            "vehicle": str(rspec.get("vehicle") or ""),
            "head_lonlat": head_ll,
            "head_xy": head_xy,
            "heading_rad": head_ang,
            "heading_deg": math.degrees(head_ang),
            "progress": prog,
            "bank_deg": bank_for_turn(hb_deg, ha_deg,
                                      2*dt*draw_dur*float(rspec.get("shot_dur_s") or 5)),
        })

    canvas.alpha_composite(layer)
    return poses
