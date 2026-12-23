"""VEBAY V23.4 Contextual 3D Globe / Camera Trajectory, Transitions & Geo-Audit Spec Builder."""
from __future__ import annotations

import math
import re
from typing import Any, Callable

from .geo_accuracy_audit import (
    V23_4_ZOOM_TIERS,
    V23_5_FEATURE_ZOOM_RANGES,
    point_in_country_geofence,
    strip_forbidden_source_text,
)
from .tokens import clamp01, ease_in_out_cubic, ease_out_expo, slerp_lonlat

V23_4_CAMERA_MODES: tuple[str, ...] = (
    "globe_spin_dive",
    "parabolic_fly_to",
    "aerial_orbit_3d",
    "corridor_tracking",
    "topdown_tactical_reveal",
    "orbital_pullout",
)

V23_4_TRANSITIONS: tuple[str, ...] = (
    "globe_arc",
    "whip_pan_blur",
    "speed_ramp_zoom",
    "split_compare_wipe",
    "beacon_match_cut",
)

_TIER_DEFAULT_ZOOM: dict[str, float] = {
    "globe": 3.4,
    "macro_globe": 3.4,
    "regional": 6.4,
    "regional_corridor": 6.6,
    "natural_broad": 8.6,
    "urban": 11.4,
    "urban_area": 11.4,
    "facility_closeup": 14.6,
    "point_facility": 14.6,
}

_CORRIDOR_HINT_RE = re.compile(
    r"(?:dãy\s*núi|great\s*dividing|bờ\s*(?:đông|tây|biển)|tuyến|hành\s*lang|dòng\s*sông|"
    r"sông\s+|kênh\s+|đại\s*lộ|cao\s*tốc|đường\s*(?:sắt|ray|biên)|trục\s*nối|vịnh)",
    re.I,
)
_TACTICAL_HINT_RE = re.compile(
    r"(?:mảnh\s*đất|enclave|ranh\s*giới|biên\s*giới|hình\s*(?:dạng|khối)|bản\s*đồ|sáp\s*nhập|"
    r"gộp|so\s*sánh|trống\s*trơn|\d+\s*%|phân\s*bố|34\s*tỉnh|22\s*mảnh)",
    re.I,
)
_COMPARE_TRANS_RE = re.compile(
    r"(?:trong\s*khi|ngược\s*lại|đối\s*lập|so\s*với|tuy\s*nhiên|trớ\s*trêu|nhưng\s+|"
    r"mùa\s*(?:khô|mưa)|từ\s+.*\s+sang|gần\s*như\s*trống|gấp\s*\d+|22\s*mảnh|chỉ\s*còn)",
    re.I,
)
_POINT_FACILITY_RE = re.compile(
    r"(?:sân\s*bay|cảng\s*(?:hàng\s*không|biển|nước\s*sâu|cái\s*mép|lạch\s*huyện|changi|suvarnabhumi|[a-zà-ỹ0-9_-]+)|"
    r"nhà\s*ga|đường\s*băng|đường\s*lăn|tháp\s*không\s*lưu|công\s*trường|bến\s*phà|phà\s+|"
    r"cầu\s+|cống\s*đập|đập\s+|tòa\s*nhà|trụ\s*sở|cung\s*điện|cửa\s*khẩu|nút\s*giao|"
    r"khu\s*bay|sân\s*đỗ|quốc\s*hội|capitol|christiansborg|berlaymont|airport|terminal|runway|bridge|dam|harbor|port\s+of)",
    re.I,
)
_NATURAL_BROAD_RE = re.compile(
    r"(?:hồ\s*muối|biển\s*hồ|\bhồ\s+\w+|sa\s*mạc|hoang\s*mạc|outback|dãy\s*núi|great\s*dividing|"
    r"đồng\s*bằng|châu\s*thổ|eo\s*biển|kênh\s*đào|tonle\s*sap|eyre|uluru|tasmania|"
    r"bán\s*đảo|cao\s*nguyên|thung\s*lũng|lưu\s*vực|rừng\s*ngập\s*mặn|dải\s*đất|"
    r"\bvịnh\b|vùng\s*lõi\s*khô|\blake\b|\bdesert\b|\bstrait\b|\bdelta\b|\bpeninsula\b)",
    re.I,
)
_URBAN_AREA_RE = re.compile(
    r"(?:thành\s*phố|đô\s*thị|thủ\s*đô|nội\s*đô|quận\s+|đặc\s*khu|trung\s*tâm\s*hành\s*chính|"
    r"sydney|melbourne|canberra|perth|adelaide|brussels|copenhagen|singapore|washington|"
    r"bangkok|phnom\s*penh|tp\.?\s*hcm|sài\s*gòn|hà\s*nội|hải\s*phòng|bắc\s*ninh|cần\s*giờ|baarle)",
    re.I,
)
_MACRO_GLOBE_RE = re.compile(
    r"(?:toàn\s*cảnh|toàn\s*lãnh\s*thổ|quốc\s*gia|lục\s*địa|châu\s*lục|địa\s*cầu|bán\s*cầu|trái\s*đất|"
    r"hành\s*tinh|dải\s*đất\s*chữ\s*s|bản\s*đồ\s*việt\s*nam|nước\s*úc|liên\s*lục\s*địa)",
    re.I,
)


def clamp_zoom_for_tier(z: float, tier: str) -> float:
    lo, hi = V23_4_ZOOM_TIERS.get(tier, (1.8, 16.5))
    return round(max(lo, min(hi, float(z))), 2)


def classify_geo_feature_type(
    text_all: str,
    *,
    target_name: str = "",
    zoom_loc_txt: str = "",
    hero_kind: str = "",
    zoom_mode: str = "",
    is_globe_zoom: bool = False,
    is_regional_zoom: bool = False,
    is_urban_zoom: bool = False,
    is_facility_closeup: bool = False,
    has_corridor: bool = False,
) -> str:
    """Classify VEBAY V23.5 geographic feature scale so broad natural landmarks never over-zoom."""
    loc_focus = strip_forbidden_source_text(f"{target_name} {zoom_loc_txt}".strip())
    full_txt = strip_forbidden_source_text(f"{loc_focus} {text_all}".strip())

    if is_globe_zoom or zoom_mode == "globe" or _MACRO_GLOBE_RE.search(loc_focus):
        return "macro_globe"

    loc_facility = bool(_POINT_FACILITY_RE.search(loc_focus))
    loc_natural = bool(_NATURAL_BROAD_RE.search(loc_focus))
    loc_urban = bool(_URBAN_AREA_RE.search(loc_focus))
    loc_corridor = bool(_CORRIDOR_HINT_RE.search(loc_focus))

    if loc_natural and not loc_facility:
        return "natural_broad"
    if loc_facility:
        return "point_facility"
    if loc_urban:
        if zoom_mode == "facility_closeup" or is_facility_closeup:
            return "point_facility"
        if (is_regional_zoom or zoom_mode in {"regional", "overview"}) and (loc_corridor or has_corridor):
            return "regional_corridor"
        return "urban_area"
    if is_regional_zoom or zoom_mode in {"regional", "overview"}:
        return "regional_corridor"
    if is_urban_zoom or zoom_mode == "urban":
        return "urban_area"
    if is_facility_closeup or zoom_mode == "facility_closeup":
        return "point_facility"
    if bool(_POINT_FACILITY_RE.search(full_txt)) or hero_kind == "facility":
        if bool(_NATURAL_BROAD_RE.search(full_txt)):
            return "natural_broad"
        return "point_facility"
    if bool(_NATURAL_BROAD_RE.search(full_txt)):
        return "natural_broad"
    if has_corridor:
        return "regional_corridor"
    if bool(_URBAN_AREA_RE.search(full_txt)):
        return "urban_area"
    return "regional_corridor"


def infer_shot_zoom_tier(
    zoom_mode: str,
    target_zoom_override: float | None,
    hero_kind: str,
    hero_close_zoom: float,
    is_facility_closeup: bool,
    is_urban_zoom: bool,
    is_regional_zoom: bool,
    is_globe_zoom: bool,
    idx: int,
    n_shots: int,
    feature_type: str = "",
) -> str:
    """Resolve strict V23.4/V23.5 zoom bucket, protecting broad natural landmarks from closeup distortion."""
    if target_zoom_override is not None:
        tz = float(target_zoom_override)
        if tz >= 13.5:
            return "facility_closeup"
        if 7.5 <= tz <= 10.0 and feature_type == "natural_broad":
            return "natural_broad"
        if tz >= 9.5:
            return "urban"
        if tz >= 4.5:
            return "regional"
        return "globe"
    if feature_type == "natural_broad" and not is_globe_zoom and zoom_mode != "globe":
        return "natural_broad"
    if is_globe_zoom or zoom_mode == "globe" or feature_type == "macro_globe":
        return "globe"
    if is_facility_closeup or zoom_mode == "facility_closeup":
        return "facility_closeup"
    if is_urban_zoom or zoom_mode == "urban":
        return "urban"
    if is_regional_zoom or zoom_mode in {"regional", "overview"}:
        return "regional"
    if feature_type == "point_facility" or hero_kind == "facility":
        return "facility_closeup"
    if hero_close_zoom >= 13.5 and 0 < idx < n_shots - 1:
        return "facility_closeup"
    if hero_close_zoom >= 9.5 or feature_type == "urban_area":
        return "urban"
    if hero_close_zoom < 4.4:
        return "globe"
    return "regional"


def extract_admin_region(zoom_loc_txt: str, hero_label: str, country_label: str) -> str:
    """Extract province/state/region metadata string from explicit tag or landmark label."""
    loc = strip_forbidden_source_text(zoom_loc_txt)
    if loc:
        parts = [p.strip() for p in loc.split(",") if p.strip()]
        if len(parts) >= 2:
            return ", ".join(parts[-2:])[:64]
        return loc[:64]
    lbl = strip_forbidden_source_text(hero_label)
    if "·" in lbl:
        rhs = lbl.split("·", 1)[1].strip()
        if rhs:
            return rhs[:64]
    if lbl:
        return lbl[:64]
    return country_label or "International Region"


def _circular_lon_diff(a: float, b: float) -> float:
    return ((float(a) - float(b) + 540.0) % 360.0) - 180.0


def _geo_dist_deg(lon0: float, lat0: float, lon1: float, lat1: float) -> float:
    return math.hypot(_circular_lon_diff(lon1, lon0), float(lat1) - float(lat0))


def pick_v23_4_camera_mode(
    idx: int,
    n_shots: int,
    *,
    prev_mode: str,
    used_modes: set[str],
    zoom_tier: str,
    dist_from_prev_deg: float,
    country_changed: bool,
    has_corridor: bool,
    text_all: str,
    cam_rule: str = "",
    feature_type: str = "",
) -> str:
    """Select one of the 6 V23.4/V23.5 camera modes, banning consecutive duplicates and same-site bounce."""
    if idx == 0:
        return "globe_spin_dive"
    if idx == n_shots - 1 and n_shots >= 2:
        if prev_mode != "orbital_pullout":
            return "orbital_pullout"

    same_site = (not country_changed) and dist_from_prev_deg < 0.08
    low = str(text_all or "").lower()
    scores: dict[str, float] = {
        "parabolic_fly_to": 1.0,
        "aerial_orbit_3d": 1.0,
        "corridor_tracking": 1.0,
        "topdown_tactical_reveal": 1.0,
    }
    if same_site:
        # Ban fly-away bounce on consecutive shots sharing the exact same landmark/site
        scores["parabolic_fly_to"] -= 9.0
    elif zoom_tier in {"globe", "regional"} or dist_from_prev_deg >= 2.5 or country_changed:
        scores["parabolic_fly_to"] += 4.2
    if zoom_tier in {"urban", "facility_closeup"} or "orbit" in cam_rule:
        scores["aerial_orbit_3d"] += 4.0
    if zoom_tier == "natural_broad" or has_corridor or _CORRIDOR_HINT_RE.search(low) or "fly" in cam_rule or "pan" in cam_rule:
        scores["corridor_tracking"] += 4.4
    if _TACTICAL_HINT_RE.search(low) or "locked" in cam_rule or feature_type == "natural_broad":
        scores["topdown_tactical_reveal"] += 4.3

    # Unused-mode diversity bonus so an 8-shot episode naturally showcases all 6 modes
    for mode_k in list(scores.keys()):
        if mode_k not in used_modes and not (same_site and mode_k == "parabolic_fly_to"):
            scores[mode_k] += 2.6

    rotation = (
        "corridor_tracking",
        "aerial_orbit_3d",
        "topdown_tactical_reveal",
        "parabolic_fly_to",
    )
    rot_m = rotation[idx % len(rotation)]
    if not (same_site and rot_m == "parabolic_fly_to"):
        scores[rot_m] += 0.35

    candidates = [m for m in scores if m != prev_mode]
    return max(candidates, key=lambda m: scores[m])


def pick_v23_4_transition(
    idx: int,
    *,
    prev_state: dict[str, Any] | None,
    prev_transition: str,
    used_transitions: set[str],
    cur_lon: float,
    cur_lat: float,
    cur_zoom: float,
    cur_tier: str,
    country_changed: bool,
    camera_mode: str,
    text_all: str,
) -> tuple[str, float, tuple[float, float]]:
    """Return contextual (transition_in, duration_s, whip_direction_xy) for shot idx."""
    if idx == 0 or prev_state is None:
        return "none", 0.0, (1.0, 0.0)

    p_lon, p_lat = float(prev_state["center"][0]), float(prev_state["center"][1])
    p_z = float(prev_state["zoom"])
    dist_deg = _geo_dist_deg(p_lon, p_lat, cur_lon, cur_lat)
    dz = cur_zoom - p_z
    dlon = _circular_lon_diff(cur_lon, p_lon)
    dlat = cur_lat - p_lat
    mag = max(1e-4, math.hypot(dlon, dlat))
    dir_xy = (dlon / mag, -dlat / mag) if mag > 0.01 else (1.0, 0.0)

    same_site = (not country_changed) and dist_deg < 0.08
    domestic_short_hop = (not country_changed) and dist_deg < 12.0

    low = str(text_all or "").lower()
    if same_site and abs(dz) < 0.7 and not _COMPARE_TRANS_RE.search(low):
        return "none", 0.0, dir_xy
    scores: dict[str, float] = {k: 1.0 for k in V23_4_TRANSITIONS}
    if (country_changed or p_z < 5.8 or cur_zoom < 5.8 or (not domestic_short_hop and dist_deg >= 4.0) or camera_mode == "orbital_pullout") and not same_site:
        scores["globe_arc"] += 4.2
    elif domestic_short_hop and camera_mode == "parabolic_fly_to":
        # Domestic city-to-city hops stay regional rather than bouncing to outer-space globe arc
        scores["whip_pan_blur"] += 3.2
    if dist_deg < 4.5 and (cur_tier in {"urban", "facility_closeup", "natural_broad"} or camera_mode == "corridor_tracking"):
        scores["whip_pan_blur"] += 4.1
    if (not same_site) and (dz >= 1.5 or (prev_state.get("zoom_tier") in {"globe", "regional"} and cur_tier in {"urban", "facility_closeup"})):
        scores["speed_ramp_zoom"] += 4.5
    if _COMPARE_TRANS_RE.search(low) or camera_mode == "topdown_tactical_reveal":
        scores["split_compare_wipe"] += 4.4
    if dz <= -1.0 or dist_deg < 1.2 or camera_mode in {"aerial_orbit_3d", "orbital_pullout"}:
        scores["beacon_match_cut"] += 3.9

    for tk in V23_4_TRANSITIONS:
        if tk not in used_transitions:
            scores[tk] += 2.3

    if same_site:
        # Strict Anti-Zoom-Replay ban on consecutive same-site cuts
        banned = {"speed_ramp_zoom", "globe_arc"}
        pool = [tk for tk in V23_4_TRANSITIONS if tk != prev_transition and tk not in banned]
        if not pool:
            pool = [tk for tk in V23_4_TRANSITIONS if tk not in banned]
    else:
        pool = [tk for tk in V23_4_TRANSITIONS if tk != prev_transition]

    ordered = sorted(pool, key=lambda k: scores[k], reverse=True)
    chosen = ordered[0] if ordered else "beacon_match_cut"
    dur_map = {
        "globe_arc": 0.40,
        "whip_pan_blur": 0.25,
        "speed_ramp_zoom": 0.34,
        "split_compare_wipe": 0.32,
        "beacon_match_cut": 0.30,
    }
    return chosen, dur_map.get(chosen, 0.32), dir_xy


def build_cam_v23_4_params(
    *,
    camera_mode: str,
    zoom_tier: str,
    lon: float,
    lat: float,
    base_zoom: float,
    prev_lon: float | None = None,
    prev_lat: float | None = None,
    prev_zoom: float | None = None,
    corridor_points: list[list[float]] | None = None,
    shot_idx: int = 0,
    country_iso: str = "",
    prev_country_iso: str = "",
    prev_bearing_end: float | None = None,
    same_site_streak: int = 0,
    feature_type: str = "",
    explicit_zoom_start: float | None = None,
    explicit_zoom_mid: float | None = None,
    explicit_zoom_end: float | None = None,
    explicit_pitch: float | None = None,
    explicit_bearing_start: float | None = None,
    explicit_bearing_end: float | None = None,
) -> dict[str, Any]:
    """Compute bounded telemetry (zoom_start, zoom_end, pitch, bearing, centers) for a V23.4/V23.5 camera mode."""
    lo_t, hi_t = V23_4_ZOOM_TIERS.get(zoom_tier, (4.5, 7.5))
    feat_norm = str(feature_type or "").strip().lower()
    if feat_norm in V23_5_FEATURE_ZOOM_RANGES and camera_mode != "orbital_pullout" and zoom_tier != "globe":
        f_lo, f_hi = V23_5_FEATURE_ZOOM_RANGES[feat_norm]
        inter_lo, inter_hi = max(lo_t, f_lo), min(hi_t, f_hi)
        if inter_lo <= inter_hi:
            lo_t, hi_t = inter_lo, inter_hi
    mid_t = 0.5 * (lo_t + hi_t)
    raw_def = _TIER_DEFAULT_ZOOM.get(feat_norm if feat_norm in _TIER_DEFAULT_ZOOM and zoom_tier != "globe" else zoom_tier, mid_t)
    cand_z = base_zoom if lo_t <= base_zoom <= hi_t else raw_def
    t_zoom = round(max(lo_t, min(hi_t, float(cand_z))), 2)

    has_prev = prev_lon is not None and prev_lat is not None
    dist_prev = _geo_dist_deg(prev_lon, prev_lat, lon, lat) if has_prev else 999.0
    same_country = bool(country_iso and prev_country_iso and country_iso.upper() == prev_country_iso.upper())
    same_site = has_prev and dist_prev < 0.08 and (not prev_country_iso or same_country)
    domestic_short_hop = has_prev and same_country and dist_prev < 12.0

    c0 = [round(float(lon), 5), round(float(lat), 5)]
    c1 = [round(float(lon), 5), round(float(lat), 5)]
    z0, z1 = t_zoom, t_zoom
    b0, b1 = 0.0, 0.0
    t0, t1 = 20.0, 22.0
    mid_dip = 0.0

    # Safe macro neighbor spin-in offset leaning toward mid-latitudes (avoids blank polar ice cap)
    spin_lon_off = 14.0 if (lon >= 0) else -14.0
    spin_lat_off = 10.0 if (lat <= 0) else -8.0

    def _clamp_eff(z: float) -> float:
        return round(max(lo_t, min(hi_t, float(z))), 2)

    if camera_mode == "globe_spin_dive":
        c0 = [round(float(lon) - spin_lon_off, 4), round(max(-62.0, min(62.0, float(lat) + spin_lat_off)), 4)]
        c1 = [round(float(lon), 5), round(float(lat), 5)]
        z0 = clamp_zoom_for_tier(2.6 if zoom_tier != "facility_closeup" else 3.2, "globe")
        z1 = _clamp_eff(max(lo_t + 0.35, min(hi_t - 0.15, t_zoom)))
        if zoom_tier == "globe":
            z0, z1 = 2.2, clamp_zoom_for_tier(max(3.4, t_zoom), "globe")
        b0, b1 = -16.0, 4.0
        t0, t1 = 18.0, 48.0
    elif camera_mode == "parabolic_fly_to":
        if same_site:
            c0 = [round(float(prev_lon), 5), round(float(prev_lat), 5)]
        elif has_prev and dist_prev >= 0.08:
            c0 = [round(float(prev_lon), 5), round(float(prev_lat), 5)]
        else:
            c0 = [round(float(lon) - 4.2, 5), round(max(-75.0, min(75.0, float(lat) - 2.6)), 5)]
        c1 = [round(float(lon), 5), round(float(lat), 5)]
        z1 = _clamp_eff(t_zoom)
        if prev_zoom is not None:
            z0 = round(max(1.8, min(16.5, float(prev_zoom))), 2)
        else:
            z0 = max(2.8, z1 - 2.4)
        arc_dist = _geo_dist_deg(c0[0], c0[1], c1[0], c1[1])
        # V23.5.2: Lock 1 smooth monotonic easeInOutCubic zoom curve (zero double-zoom dip unless zoom_mid explicit)
        mid_dip = 0.0
        b0, b1 = -8.0, 4.0
        t0, t1 = 24.0, 49.0
    elif camera_mode == "aerial_orbit_3d":
        z0 = _clamp_eff(min(hi_t - 0.20, max(lo_t, t_zoom - 0.12)))
        z1 = _clamp_eff(z0 + 0.10)
        sweep = 16.0 if (shot_idx % 2 == 0) else -16.0
        b0 = -sweep * 0.45
        b1 = sweep * 0.55
        t0, t1 = 46.0, 52.0
    elif camera_mode == "corridor_tracking":
        pts = [p for p in (corridor_points or []) if isinstance(p, (list, tuple)) and len(p) >= 2]
        valid_pts = [p for p in pts if (not country_iso or point_in_country_geofence(country_iso, float(p[0]), float(p[1])))]
        if len(valid_pts) >= 2 and zoom_tier in {"globe", "regional", "natural_broad"}:
            c0 = [round(float(valid_pts[0][0]), 5), round(float(valid_pts[0][1]), 5)]
            c1 = [round(float(valid_pts[-1][0]), 5), round(float(valid_pts[-1][1]), 5)]
        else:
            span_deg = 0.012 if zoom_tier == "facility_closeup" else (0.08 if zoom_tier == "urban" else (0.55 if zoom_tier == "natural_broad" else 1.8))
            c0 = [round(float(lon) - span_deg * 0.5, 5), round(float(lat) - span_deg * 0.25, 5)]
            c1 = [round(float(lon) + span_deg * 0.5, 5), round(float(lat) + span_deg * 0.25, 5)]
        z0 = _clamp_eff(min(hi_t - 0.2, max(lo_t, t_zoom - 0.15)))
        z1 = _clamp_eff(z0 + 0.22)
        hdg = math.degrees(math.atan2(_circular_lon_diff(c1[0], c0[0]), max(1e-4, abs(c1[1] - c0[1]))))
        b_base = max(-22.0, min(22.0, hdg * 0.25))
        b0, b1 = round(b_base - 4.0, 1), round(b_base + 5.0, 1)
        t0, t1 = 49.0, 53.0
    elif camera_mode == "topdown_tactical_reveal":
        z0 = _clamp_eff(min(hi_t - 0.25, max(lo_t, t_zoom - 0.18)))
        z1 = _clamp_eff(z0 + 0.22)
        b0, b1 = -3.0, 4.0
        t0, t1 = 12.0, 18.0
    else:  # orbital_pullout
        z_start = _clamp_eff(max(lo_t + 0.35, min(hi_t, t_zoom + 0.45)))
        z_end_target = 3.2 if zoom_tier == "globe" else 4.75
        if zoom_tier in {"urban", "facility_closeup"}:
            z_end_target = 4.95
        z0 = round(z_start, 2)
        z1 = round(z_end_target, 2)
        b0, b1 = -6.0, 8.0
        t0, t1 = 42.0, 26.0

    # Same-site zoom & bearing continuity relay (never rewind zoom/angle backward on same landmark)
    if same_site and camera_mode in {"aerial_orbit_3d", "corridor_tracking", "topdown_tactical_reveal"}:
        if prev_zoom is not None and explicit_zoom_start is None and (lo_t - 0.6) <= prev_zoom <= (hi_t + 0.6):
            z0 = _clamp_eff(prev_zoom)
            if explicit_zoom_end is None:
                step = 0.28 if same_site_streak <= 1 else 0.18
                z1 = _clamp_eff(z0 + step if (z0 + step <= hi_t) else (z0 - step))
        if prev_bearing_end is not None and explicit_bearing_start is None and camera_mode in {"aerial_orbit_3d", "topdown_tactical_reveal"}:
            b0 = round(float(prev_bearing_end), 1)
            delta_b = (14.0 if (shot_idx % 2 == 0) else -14.0) if camera_mode == "aerial_orbit_3d" else 6.0
            b1 = round(b0 + delta_b, 1)

    if explicit_zoom_start is not None:
        z0 = round(max(1.8, min(16.5, float(explicit_zoom_start))), 2)
    if explicit_zoom_end is not None:
        z1 = round(max(1.8, min(16.5, float(explicit_zoom_end))), 2)

    # Anti-Zoom-Replay clamp on middle-shot domestic hops (e.g. EP_AIRPORT_01 Shot 4, EP_AIRPORT_02 Shot 5)
    if domestic_short_hop and shot_idx > 0 and camera_mode not in {"globe_spin_dive", "orbital_pullout"} and zoom_tier not in {"globe", "macro_globe"}:
        if prev_zoom is not None and prev_zoom >= 6.0 and z0 < 5.8:
            z0 = 6.15

    if explicit_zoom_mid is not None:
        z_m = max(1.8, min(16.5, float(explicit_zoom_mid)))
        if domestic_short_hop and shot_idx > 0 and camera_mode not in {"globe_spin_dive", "orbital_pullout"} and zoom_tier not in {"globe", "macro_globe"}:
            z_m = max(6.15, z_m)
            # Bound dip so uneven ease/arc combinations never drop below 6.15 mid-flight
            mid_dip = round(max(0.0, min(z0, z1) - z_m), 2)
        else:
            mid_dip = round(max(0.0, 0.5 * (z0 + z1) - z_m), 2)
    if camera_mode == "parabolic_fly_to" and mid_dip <= 1e-4 and min(z0, z1) >= 5.85:
        eff_z_ref = max(min(z0, z1), max(z0, z1) - 1.8)
        max_approach_deg = max(0.08, min(2.0, 180.0 / (2.0 ** max(2.0, eff_z_ref - 1.2))))
        cur_span = _geo_dist_deg(c0[0], c0[1], c1[0], c1[1])
        if cur_span > max_approach_deg:
            u_start = max(0.0, 1.0 - (max_approach_deg / cur_span))
            s_lon, s_lat, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], u_start)
            c0 = [round(float(s_lon), 5), round(float(s_lat), 5)]
    if explicit_pitch is not None:
        ep = round(max(0.0, min(55.0, float(explicit_pitch))), 1)
        if camera_mode == "globe_spin_dive":
            t0, t1 = round(max(14.0, ep * 0.55), 1), ep
        elif camera_mode == "parabolic_fly_to":
            t0, t1 = round(max(18.0, ep * 0.65), 1), ep
        elif camera_mode == "orbital_pullout":
            t0, t1 = round(min(54.0, ep + 14.0), 1), ep
        else:
            t0, t1 = round(max(8.0, ep - 4.0), 1), ep
    if explicit_bearing_start is not None:
        b0 = round(float(explicit_bearing_start), 1)
        b1 = round(float(explicit_bearing_end if explicit_bearing_end is not None else b0), 1)
        if abs(b1 - b0) < 0.5 and camera_mode == "aerial_orbit_3d":
            b1 = round(b0 + 12.0, 1)

    # Anti-static guarantee (> 0 movement across 0..1)
    if abs(z1 - z0) < 0.08:
        if z1 + 0.12 <= min(16.5, hi_t if explicit_zoom_end is None else 16.5):
            z1 = round(z1 + 0.12, 2)
        else:
            z0 = round(max(lo_t if explicit_zoom_start is None else 1.8, z0 - 0.12), 2)

    return {
        "camera_mode": camera_mode,
        "zoom_tier": zoom_tier,
        "feature_type": feat_norm or zoom_tier,
        "center": c0,
        "end_center": c1,
        "zoom_start": round(float(z0), 2),
        "zoom_end": round(float(z1), 2),
        "mid_dip": round(float(mid_dip), 2),
        "bearing_start": round(float(b0), 1),
        "bearing_end": round(float(b1), 1),
        "pitch_start": round(float(t0), 1),
        "pitch_end": round(float(t1), 1),
    }


def make_trajectory_fn(cam_params: dict[str, Any]) -> Callable[[float], tuple[float, float, float, float, float]]:
    """Return smooth non-static trajectory_fn(u in [0, 1]) -> (lon, lat, zoom, bearing, pitch)."""
    mode = str(cam_params.get("camera_mode") or "aerial_orbit_3d")
    c0 = [float(x) for x in (cam_params.get("center") or [0.0, 0.0])]
    c1 = [float(x) for x in (cam_params.get("end_center") or c0)]
    z0 = float(cam_params.get("zoom_start", 6.0))
    z1 = float(cam_params.get("zoom_end", z0))
    mid_dip = float(cam_params.get("mid_dip", 0.0))
    b0 = float(cam_params.get("bearing_start", 0.0))
    b1 = float(cam_params.get("bearing_end", b0))
    t0 = float(cam_params.get("pitch_start", 20.0))
    t1 = float(cam_params.get("pitch_end", t0))

    def _traj(u_raw: float) -> tuple[float, float, float, float, float]:
        u = clamp01(float(u_raw))
        if mode == "globe_spin_dive":
            e = 0.88 * ease_out_expo(min(1.0, u / 0.85)) + 0.12 * u
            lon_u, lat_u, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], e)
            z_u = z0 + (z1 - z0) * e
            b_u = b0 + (b1 - b0) * e
            t_u = t0 + (t1 - t0) * e
        elif mode == "parabolic_fly_to":
            e = 0.92 * ease_in_out_cubic(u) + 0.08 * u
            lon_u, lat_u, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], e)
            if mid_dip <= 1e-4:
                # Single strictly monotonic easeInOutCubic zoom curve (zero double-zoom / reverse bounce)
                z_u = z0 + (z1 - z0) * e
            else:
                arc = math.sin(math.pi * u) ** 1.15
                z_u = (z0 + (z1 - z0) * e) - mid_dip * arc
            b_u = b0 + (b1 - b0) * e
            t_u = t0 + (t1 - t0) * e
        elif mode in {"aerial_orbit_3d", "topdown_tactical_reveal"}:
            e = 0.72 * ease_in_out_cubic(u) + 0.28 * u
            lon_u, lat_u, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], e)
            z_u = z0 + (z1 - z0) * e
            b_u = b0 + (b1 - b0) * e
            t_u = t0 + (t1 - t0) * e
        elif mode == "corridor_tracking":
            e = 0.78 * ease_in_out_cubic(u) + 0.22 * u
            lon_u, lat_u, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], e)
            z_u = z0 + (z1 - z0) * e
            b_u = b0 + (b1 - b0) * math.sin(math.pi * 0.5 * e)
            t_u = t0 + (t1 - t0) * e
        else:  # orbital_pullout
            e = 0.82 * ease_in_out_cubic(u) + 0.18 * u
            lon_u, lat_u, _ = slerp_lonlat(c0[0], c0[1], c1[0], c1[1], e)
            z_u = z0 + (z1 - z0) * e
            b_u = b0 + (b1 - b0) * e
            t_u = t0 + (t1 - t0) * e
        return (float(lon_u), float(lat_u), float(z_u), float(b_u), max(0.0, min(55.0, float(t_u))))

    return _traj


def hydrate_map_or_globe_trajectories(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return transient shallow-copied specs with callable `trajectory_fn` attached where `cam_v23_4` exists."""
    out: list[dict[str, Any]] = []
    for item in specs:
        cp = item.get("cam_v23_4")
        if isinstance(cp, dict) and cp.get("camera_mode"):
            cloned = dict(item)
            cloned["trajectory_fn"] = make_trajectory_fn(cp)
            out.append(cloned)
        else:
            out.append(item)
    return out
