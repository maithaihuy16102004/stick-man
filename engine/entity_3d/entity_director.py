"""EntityDirector: compiles spline kinematics, LOD switching, velocity-coupled wakes, 3D calipers, and performance telemetry."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any

from . import Caliper3DSpec, EntityCue

EARTH_RADIUS_M = 6_371_000.0
DEFAULT_SEED = 23056
VERIFIED_HEADING_OFFSET_DEG = 90.0  # Empirically calibrated via scripts/verify_cesium_glb_roundtrip.mjs


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _smoothstep(value: float) -> float:
    t = _clamp01(value)
    return t * t * (3.0 - 2.0 * t)


def _haversine_m(lon0: float, lat0: float, lon1: float, lat1: float) -> float:
    p0, p1 = math.radians(lat0), math.radians(lat1)
    dp = p1 - p0
    dl = math.radians(lon1 - lon0)
    a = math.sin(dp * 0.5) ** 2 + math.cos(p0) * math.cos(p1) * math.sin(dl * 0.5) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def _bearing_deg(lon0: float, lat0: float, lon1: float, lat1: float) -> float:
    p0, p1 = math.radians(lat0), math.radians(lat1)
    dl = math.radians(lon1 - lon0)
    y = math.sin(dl) * math.cos(p1)
    x = math.cos(p0) * math.sin(p1) - math.sin(p0) * math.cos(p1) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _angle_diff_deg(a_deg: float, b_deg: float) -> float:
    return ((b_deg - a_deg + 540.0) % 360.0) - 180.0


def _dense_chaikin(points: list[list[float]], passes: int = 2) -> list[tuple[float, float]]:
    pts = [(float(p[0]), float(p[1])) for p in points if len(p) >= 2]
    if len(pts) < 2:
        return pts
    for _ in range(passes):
        nxt = [pts[0]]
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            nxt.append((0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by))
            nxt.append((0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by))
        nxt.append(pts[-1])
        pts = nxt
    return pts


def _build_arc_table(points: list[tuple[float, float]]) -> tuple[list[tuple[float, float]], list[float], float]:
    cum = [0.0]
    for i in range(1, len(points)):
        d = _haversine_m(points[i - 1][0], points[i - 1][1], points[i][0], points[i][1])
        cum.append(cum[-1] + max(1.0, d))
    return points, cum, cum[-1]


def _point_at_dist(points: list[tuple[float, float]], cum_m: list[float], d: float) -> tuple[float, float]:
    d = max(0.0, min(cum_m[-1], d))
    idx = 0
    while idx < len(cum_m) - 2 and cum_m[idx + 1] < d:
        idx += 1
    seg = max(1e-6, cum_m[idx + 1] - cum_m[idx])
    frac = _clamp01((d - cum_m[idx]) / seg)
    return (
        points[idx][0] + (points[idx + 1][0] - points[idx][0]) * frac,
        points[idx][1] + (points[idx + 1][1] - points[idx][1]) * frac,
    )


def sample_spline_at_distance(
    points: list[tuple[float, float]],
    cum_m: list[float],
    dist_m: float,
) -> dict[str, float]:
    total = cum_m[-1]
    d = max(0.0, min(total, float(dist_m)))
    idx = 0
    while idx < len(cum_m) - 2 and cum_m[idx + 1] < d:
        idx += 1
    seg_len = max(1e-6, cum_m[idx + 1] - cum_m[idx])
    frac = _clamp01((d - cum_m[idx]) / seg_len)
    lon = points[idx][0] + (points[idx + 1][0] - points[idx][0]) * frac
    lat = points[idx][1] + (points[idx + 1][1] - points[idx][1]) * frac
    d_back = max(0.0, d - 1800.0)
    d_fwd = min(total, d + 1800.0)
    p_back = _point_at_dist(points, cum_m, d_back)
    p_fwd = _point_at_dist(points, cum_m, d_fwd)
    hdg = _bearing_deg(p_back[0], p_back[1], p_fwd[0], p_fwd[1])

    p_b2 = _point_at_dist(points, cum_m, max(0.0, d - 3200.0))
    p_f2 = _point_at_dist(points, cum_m, min(total, d + 3200.0))
    hdg_prev = _bearing_deg(p_b2[0], p_b2[1], lon, lat) if d > 200 else hdg
    hdg_next = _bearing_deg(lon, lat, p_f2[0], p_f2[1]) if total - d > 200 else hdg
    turn_rate = _angle_diff_deg(hdg_prev, hdg_next)
    return {
        "lon": round(lon, 6),
        "lat": round(lat, 6),
        "heading_deg": round(hdg, 3),
        "turn_delta_deg": round(turn_rate, 3),
    }


def compute_vessel_speed_profile(t_norm: float) -> float:
    """Velocity curve: high-speed corridor cruise -> channel pinch braking -> SHOT_03 settle by 12.48s."""
    t = _clamp01(t_norm)
    if t < 0.12:
        return 8.5 + 9.4 * _smoothstep(t / 0.12)
    if t < 0.34:
        return 17.9 + 0.6 * math.sin(math.pi * (t - 0.12) / 0.22)
    if t < 0.62:
        return 17.9 - 4.4 * _smoothstep((t - 0.34) / 0.28)
    # 0.62..0.70 (10.75..12.13s): rapid emergency braking into crisp V-jam settle
    if t < 0.70:
        return 13.5 * (1.0 - _smoothstep((t - 0.62) / 0.08))
    return 0.0


def select_lod_tier(range_m: float, *, role: str, switch_distance_m: float = 4500.0) -> str:
    if role != "hero":
        return "lod_low"
    return "lod_hero" if float(range_m) <= float(switch_distance_m) else "lod_low"


def wake_geometry_for_speed(speed_mps: float, ship_length_m: float = 400.0) -> dict[str, float]:
    speed = max(0.0, float(speed_mps))
    factor = min(1.35, speed / 14.0)
    if speed <= 0.2:
        return {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0}
    return {
        "length_m": round(ship_length_m * (0.45 + 1.35 * factor), 2),
        "width_m": round(59.0 * (1.2 + 1.15 * factor), 2),
        "opacity": round(min(0.88, 0.22 + 0.56 * factor), 3),
    }


def scale_for_camera_range(range_m: float, scale_mode: str) -> float:
    """Physical 1.0x near hero/caliper views; calibrated exaggeration only from continental/orbital views."""
    if scale_mode == "physical" or range_m <= 28000.0:
        return 1.0
    ratio = math.log10(max(28000.0, float(range_m)) / 28000.0)
    return round(min(38.0, 1.0 + 18.0 * (ratio ** 1.35)), 3)


def _offset_deg(lon: float, lat: float, brg_deg: float, dist_m: float) -> tuple[float, float]:
    rad = math.radians(brg_deg)
    dlat = (dist_m * math.cos(rad)) / 111320.0
    dlon = (dist_m * math.sin(rad)) / (111320.0 * max(0.2, math.cos(math.radians(lat))))
    return (round(lon + dlon, 6), round(lat + dlat, 6))


def build_malacca_coastal_stage(anchor_lon: float, anchor_lat: float, channel_bearing_deg: float) -> dict[str, Any]:
    """Build western approach headlands, dredged trench, shoal shelves & 3D bluffs around the 2,800m Phillip Channel."""
    perp_n_deg = (channel_bearing_deg - 90.0) % 360.0
    perp_s_deg = (channel_bearing_deg + 90.0) % 360.0

    north_shore = _offset_deg(anchor_lon, anchor_lat, perp_n_deg, 1400.0)
    south_shore = _offset_deg(anchor_lon, anchor_lat, perp_s_deg, 1400.0)

    def island_ring(
        c_lon: float,
        c_lat: float,
        along_m: float,
        across_m: float,
        shift_out_deg: float,
        shift_out_m: float,
        bearing_deg: float = channel_bearing_deg,
    ) -> list[list[float]]:
        mid_lon, mid_lat = _offset_deg(c_lon, c_lat, shift_out_deg, shift_out_m)
        ring = []
        for idx in range(10):
            th = (idx / 10.0) * math.pi * 2.0
            rx = along_m * 0.5 * math.cos(th)
            ry = across_m * 0.5 * math.sin(th)
            b = math.radians(bearing_deg)
            east_m = rx * math.sin(b) + ry * math.cos(b)
            north_m = rx * math.cos(b) - ry * math.sin(b)
            ring.append([
                round(mid_lon + east_m / (111320.0 * max(0.2, math.cos(math.radians(mid_lat)))), 6),
                round(mid_lat + north_m / 111320.0, 6),
            ])
        ring.append(ring[0])
        return ring

    return {
        "geometry_mode": "schematic_extrusion_over_wgs84",
        "reference_dataset": "Natural Earth 1:10m Public Domain + GEBCO WGS84 Anchor",
        "schematic_disclosure_required": True,
        "schematic_disclosure_text": "ĐỊA HÌNH 3D MINH HỌA TỈ LỆ · WGS84",
        "north_shore_point": list(north_shore),
        "south_shore_point": list(south_shore),
        "caliper_width_m": 2800.0,
        "trench_ring": island_ring(anchor_lon, anchor_lat, 24000.0, 920.0, perp_n_deg, 0.0),
        "shoal_rings": [
            {
                "id": "north_shallow_shelf",
                "ring": island_ring(north_shore[0], north_shore[1], 24000.0, 1450.0, perp_n_deg, 480.0),
                "color_css": "#22A699",
            },
            {
                "id": "south_shallow_shelf",
                "ring": island_ring(south_shore[0], south_shore[1], 24000.0, 1550.0, perp_s_deg, 520.0),
                "color_css": "#26A18E",
            },
        ],
        "land_extrusions": [
            {
                "id": "north_entry_shoal_schematic",
                "ring": island_ring(*_offset_deg(103.7185, 1.1386, 353.0, 480.0), 1350.0, 460.0, perp_n_deg, 0.0, bearing_deg=83.0),
                "height_m": 28.0,
                "sand_ring": island_ring(*_offset_deg(103.7185, 1.1386, 353.0, 480.0), 1520.0, 560.0, perp_n_deg, 0.0, bearing_deg=83.0),
                "sand_height_m": 0.9,
                "color_css": "#33916D",
                "sand_css": "#E2D29B",
                "label": "NORTH ENTRY SHOAL (SCHEMATIC)",
            },
            {
                "id": "south_entry_shoal_schematic",
                "ring": island_ring(*_offset_deg(103.7185, 1.1386, 173.0, 480.0), 1350.0, 460.0, perp_s_deg, 0.0, bearing_deg=83.0),
                "height_m": 28.0,
                "sand_ring": island_ring(*_offset_deg(103.7185, 1.1386, 173.0, 480.0), 1520.0, 560.0, perp_s_deg, 0.0, bearing_deg=83.0),
                "sand_height_m": 0.9,
                "color_css": "#2F8564",
                "sand_css": "#E2D29B",
                "label": "SOUTH ENTRY SHOAL (SCHEMATIC)",
            },
            {
                "id": "north_approach_bank_schematic",
                "ring": island_ring(103.675, 1.158, 2200.0, 780.0, perp_n_deg, 580.0, bearing_deg=108.0),
                "height_m": 32.0,
                "sand_ring": island_ring(103.675, 1.158, 2450.0, 940.0, perp_n_deg, 580.0, bearing_deg=108.0),
                "sand_height_m": 0.9,
                "color_css": "#2F8A66",
                "sand_css": "#E2D29B",
                "label": "NORTH APPROACH BANK (SCHEMATIC)",
            },
            {
                "id": "south_approach_bank_schematic",
                "ring": island_ring(103.666, 1.126, 2350.0, 820.0, perp_s_deg, 620.0, bearing_deg=108.0),
                "height_m": 44.0,
                "sand_ring": island_ring(103.666, 1.126, 2600.0, 980.0, perp_s_deg, 620.0, bearing_deg=108.0),
                "sand_height_m": 0.9,
                "color_css": "#297B5A",
                "sand_css": "#DFCF97",
                "label": "SOUTH APPROACH BANK (SCHEMATIC)",
            },
            {
                "id": "north_channel_shoal_schematic",
                "ring": island_ring(north_shore[0], north_shore[1], 2100.0, 720.0, perp_n_deg, 40.0),
                "height_m": 28.0,
                "sand_ring": island_ring(north_shore[0], north_shore[1], 2340.0, 860.0, perp_n_deg, 40.0),
                "sand_height_m": 0.9,
                "color_css": "#33916D",
                "sand_css": "#E2D29B",
                "label": "NORTH CHANNEL SHOAL (SCHEMATIC)",
            },
            {
                "id": "south_channel_bank_schematic",
                "ring": island_ring(south_shore[0], south_shore[1], 2500.0, 900.0, perp_s_deg, 80.0),
                "height_m": 56.0,
                "sand_ring": island_ring(south_shore[0], south_shore[1], 2750.0, 1060.0, perp_s_deg, 80.0),
                "sand_height_m": 0.9,
                "color_css": "#2F8564",
                "sand_css": "#E2D29B",
                "label": "SOUTH CHANNEL BANK (SCHEMATIC)",
            },
            {
                "id": "eastern_channel_bluff_schematic",
                "ring": island_ring(103.855, 1.132, 2600.0, 1100.0, perp_s_deg, 1750.0),
                "height_m": 62.0,
                "sand_ring": island_ring(103.855, 1.132, 2850.0, 1260.0, perp_s_deg, 1750.0),
                "sand_height_m": 0.9,
                "color_css": "#2C7E5E",
                "sand_css": "#D8C792",
                "label": "EASTERN CHANNEL BLUFF (SCHEMATIC)",
            },
        ],
    }


def build_malacca_stage_effects(timeline: dict[str, Any], *, channel_lon: float, channel_lat: float) -> dict[str, Any]:
    """Compile purely time-driven 3D stage effects: Frame-0 hook gate, pinch funnel, cutaway card, incident choke & causal global cascade."""
    fps = max(1, int(timeline.get("fps") or 30))
    total_s = max(1, int(timeline.get("total_frames") or 520)) / fps
    shots = list(timeline.get("shots") or [])
    s1_end = float(shots[0]["end_frame"]) / fps if len(shots) >= 1 else 5.167
    s2_end = float(shots[1]["end_frame"]) / fps if len(shots) >= 2 else 11.167

    return {
        "hook_gate": {
            "lon": 103.7185,
            "lat": 1.1386,
            "bearing_deg": 83.0,
            "start_s": 0.0,
            "end_s": 1.10,
            "label": "SIÊU TÀU CHUI KHE BIỂN HẸP?",
        },
        "pinch_target": {
            "lon": channel_lon,
            "lat": channel_lat,
            "start_s": 1.14,
            "end_s": 1.90,
            "label": "EO BIỂN MALACCA",
        },
        "approach_tag": {
            "lon": channel_lon,
            "lat": channel_lat,
            "start_s": 3.83,
            "end_s": 3.92,
            "label": "VÀO KHÚC CUA PHILLIP · 2,8 KM",
        },
        "turn_squeeze_tag": {
            "lon": channel_lon,
            "lat": channel_lat,
            "start_s": round(s2_end - 2.98, 3),
            "end_s": round(s2_end - 1.66, 3),
            "label": "KHÚC CUA GẮT · DỄ MẮC CẠN",
        },
        "cutaway_card": {
            "start_s": round(s2_end - 1.60, 3),
            "end_s": round(s2_end - 0.05, 3),
            "title": "MẶT CẮT ĐÁY BIỂN PHILLIP",
            "left_label": "BÃI CẠN BẮC",
            "mid_label": "RÃNH TÀU CHẠY HẸP",
            "ship_note": "MỚN NƯỚC SÂU 16 M",
            "right_label": "ĐÁ NGẦM NAM",
        },
        "incident_alert": {
            "lon": 103.756,
            "lat": 1.139,
            "start_s": round(s2_end + 0.08, 3),
            "end_s": round(s2_end + 2.06, 3),
            "label": "TÀU CHẮN NGANG · TẮC NGHẼN LUỒNG!",
        },
        "blockade_cross": {
            "lon": channel_lon,
            "lat": channel_lat,
            "start_s": round(s2_end + 2.12, 3),
            "pill_end_s": round(s2_end + 2.72, 3),
            "end_s": round(total_s + 0.05, 3),
            "label": "ĐÓNG NÚT THẮT MALACCA",
        },
        "shockwave_arteries": [
            {
                "id": "artery_east_asia",
                "start_s": round(s2_end + 2.12, 3),
                "trigger_s": round(total_s - 3.05, 3),
                "pill_end_s": round(total_s - 2.32, 3),
                "end_s": round(total_s + 0.05, 3),
                "pill_text": "ĐÔNG Á · DỒN TÀU TẮC CẢNG",
                "points": [[103.75, 1.14], [107.8, 7.6], [111.5, 14.8], [114.2, 22.3]],
            },
            {
                "id": "artery_middle_east",
                "start_s": round(s2_end + 2.12, 3),
                "trigger_s": round(total_s - 2.28, 3),
                "pill_end_s": round(total_s - 1.58, 3),
                "end_s": round(total_s + 0.05, 3),
                "pill_text": "TRUNG ĐÔNG · ĐỨT MẠCH DẦU",
                "points": [[103.75, 1.14], [91.0, 6.8], [74.0, 15.2], [56.4, 25.4]],
            },
            {
                "id": "artery_europe_suez",
                "start_s": round(s2_end + 2.12, 3),
                "trigger_s": round(total_s - 1.54, 3),
                "pill_end_s": round(total_s - 0.88, 3),
                "end_s": round(total_s + 0.05, 3),
                "pill_text": "CHÂU ÂU · ĐỘI CƯỚC VẬN TẢI",
                "points": [[103.75, 1.14], [86.0, 6.5], [60.0, 12.2], [38.5, 21.5]],
            },
        ],
        "conclusion_banner": {
            "start_s": round(total_s - 0.84, 3),
            "end_s": round(total_s + 0.08, 3),
            "text": "MALACCA TẮC NGHẼN → TÊ LIỆT CẢNG Á - ÂU",
        },
    }


def compile_malacca_entities(
    timeline: dict[str, Any],
    *,
    hero_asset_id: str = "vebay_container_ship_generic_400m",
    low_asset_id: str = "vebay_container_ship_generic_lod_low",
) -> tuple[list[EntityCue], list[Caliper3DSpec], dict[str, Any]]:
    layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    routes = list(layer.get("routes") or [])
    malacca_route = next(
        (r for r in routes if "malacca" in str(r.get("id") or "").lower() or str(r.get("type") or "") == "shipping"),
        None,
    )
    if not malacca_route or len(malacca_route.get("points") or []) < 2:
        raise ValueError("Malacca 3D vertical slice requires a shipping route with >= 2 points in map_data.json")

    fps = max(1, int(timeline.get("fps") or 30))
    total_frames = max(1, int(timeline.get("total_frames") or 520))
    total_s = total_frames / fps

    dense_pts = _dense_chaikin(list(malacca_route["points"]), passes=2)
    pts, cum_m, total_len_m = _build_arc_table(dense_pts)

    channel_lon, channel_lat = 103.75, 1.14
    best_i = min(range(len(pts)), key=lambda i: _haversine_m(pts[i][0], pts[i][1], channel_lon, channel_lat))
    phillip_dist_m = cum_m[best_i]
    phillip_sample = sample_spline_at_distance(pts, cum_m, phillip_dist_m)
    channel_bearing = float(phillip_sample["heading_deg"])

    seg_start_m = max(0.0, phillip_dist_m - 3600.0)
    seg_end_m = min(total_len_m, phillip_dist_m + 2400.0)

    shots = list(timeline.get("shots") or [])
    s2_end_s = float(shots[1]["end_frame"]) / fps if len(shots) >= 2 else 11.0
    t_s3 = _clamp01(s2_end_s / max(1e-6, total_s))

    def compile_states(
        offset_m: float,
        base_speed_scale: float,
        *,
        max_roll: float,
        is_hero: bool,
        convoy_idx: int = 0,
        cap_dists: list[float] | None = None,
        min_gap_m: float = 0.0,
    ) -> tuple[list[dict[str, Any]], list[float]]:
        samples = 129
        states: list[dict[str, Any]] = []
        dists_out: list[float] = []
        raw_vels: list[float] = []
        t_h_start = max(0.40, t_s3 + 0.006)
        t_h_end = min(0.94, t_s3 + 0.072)
        for i in range(samples):
            tn = i / (samples - 1)
            if convoy_idx == 0:
                if tn < t_h_start:
                    raw_vels.append(compute_vessel_speed_profile(tn / max(0.45, t_h_start) * 0.58) * base_speed_scale)
                elif tn < t_h_end:
                    u_b = _smoothstep((tn - t_h_start) / max(1e-4, t_h_end - t_h_start))
                    raw_vels.append(15.2 * base_speed_scale * (1.0 - u_b))
                else:
                    raw_vels.append(0.0)
            elif convoy_idx == 1:
                t_c1_b = t_s3 + 0.026
                t_c1_e = min(0.95, t_s3 + 0.080)
                if tn < t_c1_b:
                    raw_vels.append(16.9 * base_speed_scale)
                elif tn < t_c1_e:
                    raw_vels.append(16.9 * base_speed_scale * (1.0 - _smoothstep((tn - t_c1_b) / max(1e-4, t_c1_e - t_c1_b))))
                else:
                    raw_vels.append(0.0)
            else:
                t_c2_b = t_s3 + 0.042
                t_c2_e = min(0.96, t_s3 + 0.088)
                if tn < t_c2_b:
                    raw_vels.append(17.2 * base_speed_scale)
                elif tn < t_c2_e:
                    raw_vels.append(17.2 * base_speed_scale * (1.0 - _smoothstep((tn - t_c2_b) / max(1e-4, t_c2_e - t_c2_b))))
                else:
                    raw_vels.append(0.0)
        cum_travel = [0.0]
        for i in range(1, samples):
            cum_travel.append(cum_travel[-1] + 0.5 * (raw_vels[i - 1] + raw_vels[i]))
        span_t = max(1e-6, cum_travel[-1])
        for i in range(samples):
            t_norm = i / (samples - 1)
            progress = cum_travel[i] / span_t
            raw_dist = (seg_start_m + offset_m) + (seg_end_m - seg_start_m) * progress
            if cap_dists is not None and i < len(cap_dists):
                raw_dist = min(raw_dist, cap_dists[i] - min_gap_m)
            dist = max(0.0, min(total_len_m, raw_dist))
            dists_out.append(dist)
            spl = sample_spline_at_distance(pts, cum_m, dist)
            speed = raw_vels[i]
            # 3-beat SHOT_03 grounding -> convoy evasive swerve & braking wakes -> settled 3-ship V-jam before globe cut.
            yaw_incident = 0.0
            cross_m = 0.0
            if is_hero and t_norm >= t_h_start:
                u_inc = _smoothstep((t_norm - t_h_start) / max(1e-4, t_h_end - t_h_start))
                yaw_incident = 58.0 * u_inc
                cross_m = 166.0 * u_inc
            elif convoy_idx == 1 and t_norm >= t_s3 + 0.026:
                u_c1 = _smoothstep((t_norm - (t_s3 + 0.026)) / 0.054)
                yaw_incident = -40.0 * u_c1
                cross_m = -148.0 * u_c1
            elif convoy_idx == 2 and t_norm >= t_s3 + 0.042:
                u_c2 = _smoothstep((t_norm - (t_s3 + 0.042)) / 0.046)
                yaw_incident = 33.0 * u_c2
                cross_m = 126.0 * u_c2
            base_hdg = float(spl["heading_deg"])
            lon_pos, lat_pos = (
                _offset_deg(spl["lon"], spl["lat"], (base_hdg + 90.0) % 360.0, cross_m)
                if abs(cross_m) > 0.1
                else (spl["lon"], spl["lat"])
            )
            hdg = (base_hdg + yaw_incident) % 360.0
            roll_deg = max(-max_roll, min(max_roll, float(spl["turn_delta_deg"]) * 0.14 - yaw_incident * 0.04))
            pitch_deg = -0.45 if (is_hero and t_h_start <= t_norm <= t_h_end) else (0.25 if (0.12 <= t_norm <= 0.34) else (-0.20 if 0.34 <= t_norm <= t_h_start else 0.04))
            wake = wake_geometry_for_speed(speed)
            states.append({
                "t_norm": round(t_norm, 5),
                "time_s": round(t_norm * total_s, 4),
                "lon": lon_pos,
                "lat": lat_pos,
                "alt_m": 0.0,
                "heading_deg": round(hdg, 3),
                "pitch_deg": round(pitch_deg, 3),
                "roll_deg": round(roll_deg, 3),
                "speed_mps": round(speed, 3),
                "wake": wake,
                "radar_deg": round((t_norm * 360.0 * 4.5) % 360.0, 2) if (is_hero and speed > 0.5) else 0.0,
            })
        return states, dists_out

    hero_url = f"/episode/assets/3d/{hero_asset_id}.glb"
    low_url = f"/episode/assets/3d/{low_asset_id}.glb"

    hero_states, hero_dists = compile_states(0.0, 1.0, max_roll=1.8, is_hero=True, convoy_idx=0)
    bg1_states, _ = compile_states(-340.0, 1.05, max_roll=1.2, is_hero=False, convoy_idx=1, cap_dists=hero_dists, min_gap_m=205.0)
    bg2_states, _ = compile_states(-610.0, 1.04, max_roll=1.2, is_hero=False, convoy_idx=2, cap_dists=hero_dists, min_gap_m=380.0)

    hero_cue = EntityCue(
        entity_id="MALACCA_HERO_SHIP_01",
        asset_id=hero_asset_id,
        role="hero",
        lod_tier="lod_hero",
        model_url=hero_url,
        low_lod_model_url=low_url,
        scale_mode="editorial_exaggerated",
        motion_profile="vessel_lane_follow",
        route_id=str(malacca_route.get("id") or "MALACCA_SHIPPING_LANE"),
        start_s=0.0,
        end_s=round(total_s, 4),
        waterline_alt_m=0.0,
        waterline_offset_m=0.0,
        max_roll_deg=1.8,
        has_wake=True,
        has_contact_shadow=True,
        key_states=hero_states,
    )

    bg_ship_1 = EntityCue(
        entity_id="MALACCA_BG_CONVOY_01",
        asset_id=low_asset_id,
        role="background",
        lod_tier="lod_low",
        model_url=low_url,
        low_lod_model_url=low_url,
        scale_mode="physical",
        motion_profile="congested_convoy_stagger",
        route_id=str(malacca_route.get("id") or "MALACCA_SHIPPING_LANE"),
        start_s=0.0,
        end_s=round(total_s, 4),
        waterline_alt_m=0.0,
        waterline_offset_m=0.0,
        max_roll_deg=1.2,
        has_wake=True,
        has_contact_shadow=True,
        key_states=bg1_states,
    )
    bg_ship_2 = EntityCue(
        entity_id="MALACCA_BG_CONVOY_02",
        asset_id=low_asset_id,
        role="background",
        lod_tier="lod_low",
        model_url=low_url,
        low_lod_model_url=low_url,
        scale_mode="physical",
        motion_profile="congested_convoy_stagger",
        route_id=str(malacca_route.get("id") or "MALACCA_SHIPPING_LANE"),
        start_s=0.0,
        end_s=round(total_s, 4),
        waterline_alt_m=0.0,
        waterline_offset_m=0.0,
        max_roll_deg=1.2,
        has_wake=True,
        has_contact_shadow=True,
        key_states=bg2_states,
    )

    shots = list(timeline.get("shots") or [])
    s1 = shots[0] if len(shots) >= 1 else {"start_frame": 0, "end_frame": 150}
    s2 = shots[1] if len(shots) >= 2 else {"start_frame": 150, "end_frame": 331}
    s2_start_s = min(float(s1["end_frame"]) / fps - 1.04, 3.96)
    s2_end_s = float(s2["end_frame"]) / fps - 3.05

    caliper = Caliper3DSpec(
        caliper_id="PHILLIP_CHANNEL_WIDTH_2800M",
        shot_id="SHOT_02",
        anchor_lon=channel_lon,
        anchor_lat=channel_lat,
        channel_bearing_deg=round(channel_bearing, 3),
        channel_width_m=2800.0,
        ship_length_m=400.0,
        width_label="EO HẸP: 2,8 KM",
        ship_label="TÀU DÀI 400 M",
        start_s=round(s2_start_s, 3),
        end_s=round(max(s2_start_s + 1.4, s2_end_s), 3),
    )

    coastal_stage = build_malacca_coastal_stage(channel_lon, channel_lat, channel_bearing)
    return [hero_cue, bg_ship_1, bg_ship_2], [caliper], coastal_stage


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * max(0.0, min(1.0, pct / 100.0))
    lo = int(idx)
    hi = min(len(ordered) - 1, lo + 1)
    frac = idx - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def summarize_browser_performance(browser_report_path: Path, *, ffprobe_info: dict[str, Any] | None = None) -> dict[str, Any]:
    if not browser_report_path.is_file():
        raise FileNotFoundError(f"missing browser report: {browser_report_path}")
    data = json.loads(browser_report_path.read_text(encoding="utf-8"))
    trace = data.get("camera_trace") or []
    info = data.get("info") or {}
    e3d_info = info.get("entity3d") or {}

    frame_ms = [float(t["eval_ms"]) for t in trace if isinstance(t.get("eval_ms"), (int, float))]
    tris = [int(t["active_triangles"]) for t in trace if isinstance(t.get("active_triangles"), (int, float))]
    draws = [int(t["active_draw_calls"]) for t in trace if isinstance(t.get("active_draw_calls"), (int, float))]
    waterline_errs = [abs(float(t["hero_waterline_error_m"])) for t in trace if t.get("hero_waterline_error_m") is not None]
    hero_heights = [float(t["hero_screen_height_frac"]) for t in trace if isinstance(t.get("hero_screen_height_frac"), (int, float))]
    hud_collisions = [int(t["hud_collisions"]) for t in trace if isinstance(t.get("hud_collisions"), (int, float))]
    overzoom_frames = sum(1 for t in trace if t.get("effective_raster_overzoom") is True)
    heap_mb = [float(t["js_heap_used_mb"]) for t in trace if isinstance(t.get("js_heap_used_mb"), (int, float))]

    return {
        "schema": "vebay.perf-report.v1",
        "status": data.get("status"),
        "trace_frames": len(trace),
        "frame_time_ms_p50": round(_percentile(frame_ms, 50.0), 2),
        "frame_time_ms_p95": round(_percentile(frame_ms, 95.0), 2),
        "frame_time_ms_max": round(max(frame_ms), 2) if frame_ms else 0.0,
        "model_preload_decode_ms": e3d_info.get("model_preload_decode_ms"),
        "triangles_peak": max(tris) if tris else int(e3d_info.get("total_model_triangles", 0)),
        "draw_calls_peak": max(draws) if draws else int(e3d_info.get("total_model_draw_calls", 0)),
        "texture_memory_bytes_estimate": e3d_info.get("texture_memory_bytes_estimate"),
        "tiles_missing": len(data.get("missing_tile_requests") or []),
        "unloaded_frame_count": int(data.get("unloaded_frame_count", 0)),
        "effective_overzoom_frames": overzoom_frames,
        "overzoom": overzoom_frames > 0,
        "hud_collision_frames": sum(1 for c in hud_collisions if c > 0),
        "hero_waterline_max_error_m": round(max(waterline_errs), 5) if waterline_errs else 0.0,
        "hero_screen_height_max_frac": round(max(hero_heights), 4) if hero_heights else 0.0,
        "js_heap_used_mb_peak": round(max(heap_mb), 2) if heap_mb else None,
        "browser_errors": data.get("errors") or [],
        "encode": ffprobe_info,
    }


def _probe_video(video_path: Path) -> dict[str, Any]:
    if not video_path.is_file():
        raise FileNotFoundError(f"missing rendered video: {video_path}")
    probe = json.loads(
        subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate,nb_frames,sample_rate,channels",
                "-of", "json", str(video_path),
            ],
            capture_output=True, text=True, check=True,
        ).stdout
    )
    h = hashlib.sha256()
    with video_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return {
        "path": str(video_path),
        "sha256": h.hexdigest(),
        "bytes": video_path.stat().st_size,
        "ffprobe": probe,
    }


def write_slice_performance_report(
    *,
    run_id: str,
    episode_id: str,
    telemetry_540: Path,
    video_540: Path,
    telemetry_1080: Path,
    video_1080: Path,
    out_path: Path,
    leaked_render_workers: bool = False,
) -> dict[str, Any]:
    report = {
        "schema": "vebay.performance-gate.v1",
        "run_id": run_id,
        "episode_id": episode_id,
        "resource_leak_after_render": bool(leaked_render_workers),
        "profiles": {
            "540x960_30fps": summarize_browser_performance(telemetry_540, ffprobe_info=_probe_video(video_540)),
            "1080x1920_60fps": summarize_browser_performance(telemetry_1080, ffprobe_info=_probe_video(video_1080)),
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
