"""VEBAY V23.4 Pre-render Geographic Accuracy, Sovereignty & Camera Audit Gate."""
from __future__ import annotations

import json
import math
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

from .tokens import SAFE_B_RATIO, SAFE_L_RATIO, SAFE_R_RATIO, SAFE_T_RATIO

ROOT = Path(__file__).resolve().parents[2]
NATURAL_EARTH_COUNTRIES_PATH = (
    ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
)

V23_5_FEATURE_ZOOM_RANGES: dict[str, tuple[float, float]] = {
    "point_facility": (13.5, 15.5),
    "urban_area": (10.5, 12.5),
    "natural_broad": (7.5, 10.0),
    "regional_corridor": (5.8, 7.5),
    "macro_globe": (1.8, 5.79),
}

V23_4_ZOOM_TIERS: dict[str, tuple[float, float]] = {
    "globe": (1.8, 4.2),
    "regional": (4.5, 7.5),
    "urban": (9.5, 12.5),
    "facility_closeup": (13.5, 16.5),
    "point_facility": V23_5_FEATURE_ZOOM_RANGES["point_facility"],
    "urban_area": V23_5_FEATURE_ZOOM_RANGES["urban_area"],
    "natural_broad": V23_5_FEATURE_ZOOM_RANGES["natural_broad"],
    "regional_corridor": V23_5_FEATURE_ZOOM_RANGES["regional_corridor"],
    "macro_globe": V23_5_FEATURE_ZOOM_RANGES["macro_globe"],
}

VALID_CAMERA_MODES: frozenset[str] = frozenset({
    "globe_spin_dive",
    "parabolic_fly_to",
    "aerial_orbit_3d",
    "corridor_tracking",
    "topdown_tactical_reveal",
    "orbital_pullout",
})

VALID_TRANSITIONS: frozenset[str] = frozenset({
    "none",
    "globe_arc",
    "whip_pan_blur",
    "speed_ramp_zoom",
    "split_compare_wipe",
    "beacon_match_cut",
})

FORBIDDEN_SOURCE_TEXT_RE = re.compile(
    r"(?:^|\b)(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:|\bTheo\s+báo\s+cáo\b",
    re.IGNORECASE,
)

# Standardized regional / multi-box geofences (lon_min, lat_min, lon_max, lat_max)
_STANDARD_GEOFENCES: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    "VNM": ((101.8, 6.5, 117.8, 23.8),),  # Mainland + Hoàng Sa & Trường Sa archipelago waters
    "AUS": ((112.0, -44.5, 154.5, -9.5),),
    "KHM": ((102.0, 9.8, 108.0, 14.9),),
    "LAO": ((99.8, 13.7, 108.0, 22.7),),
    "THA": ((97.0, 5.4, 106.0, 20.8),),
    "MYS": ((99.0, 0.7, 119.5, 7.6),),
    "SGP": ((103.5, 1.10, 104.2, 1.52),),
    "IDN": ((94.8, -11.2, 141.2, 6.2),),
    "PHL": ((116.5, 4.4, 127.0, 21.3),),
    "CHN": ((73.2, 18.0, 135.2, 53.8),),
    "TWN": ((119.0, 21.7, 122.4, 25.5),),
    "JPN": ((122.5, 24.0, 146.5, 45.8),),
    "KOR": ((124.4, 33.0, 131.2, 38.8),),
    "IND": ((68.0, 6.5, 97.6, 35.8),),
    "IRN": ((43.8, 24.8, 63.6, 40.0),),
    "OMN": ((51.8, 16.4, 60.2, 26.6),),
    "ARE": ((51.3, 22.4, 56.6, 26.3),),
    "SAU": ((34.3, 16.0, 56.0, 32.4),),
    "YEM": ((42.3, 12.0, 54.8, 19.2),),
    "ISR": ((34.0, 29.3, 36.1, 33.5),),
    "EGY": ((24.5, 21.8, 37.1, 31.9),),
    "LBY": ((9.2, 19.3, 25.6, 35.2),),
    "ZAF": ((16.2, -35.0, 33.2, -22.0),),
    "BEL": ((2.4, 49.4, 6.6, 51.6),),
    "NLD": ((3.2, 50.6, 7.4, 53.7),),
    "DEU": ((5.7, 47.1, 15.2, 55.2),),
    "FRA": ((-5.4, 41.2, 9.8, 51.3),),
    "ESP": ((-9.6, 35.8, 4.6, 44.0),),
    "GBR": ((-8.4, 49.8, 2.0, 61.0),),
    "DNK": ((7.8, 54.4, 15.4, 57.9),),
    "NOR": ((4.4, 57.8, 31.4, 71.4),),
    "ISL": ((-24.8, 63.2, -13.2, 66.8),),
    "CHE": ((5.8, 45.7, 10.6, 47.9),),
    "NZL": ((166.0, -47.6, 179.0, -34.0),),
    "GRC": ((19.2, 34.7, 29.8, 41.9),),
    "UKR": ((22.0, 44.2, 40.4, 52.5),),
    "RUS": ((19.4, 41.0, 180.0, 82.0), (-180.0, 63.8, -168.5, 72.2)),
    "USA": (
        (-125.2, 24.3, -66.7, 49.6),
        (-179.9, 51.0, -129.8, 71.7),
        (-160.8, 18.7, -154.6, 22.5),
    ),
    "PER": ((-81.6, -18.6, -68.4, 0.2),),
    "BRA": ((-74.2, -34.0, -34.5, 5.5),),
    "PRY": ((-62.9, -27.8, -54.0, -19.1),),
    "PAN": ((-83.2, 7.0, -77.0, 9.8),),
}


class GeoAccuracyError(ValueError):
    """Raised when pre-render geo-accuracy, zoom tier, sovereignty, or safe-zone verification fails."""


_STRIP_PAREN_SRC_RE = re.compile(
    r"\(\s*(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:[^)]*\)",
    re.IGNORECASE,
)
_STRIP_THEO_RE = re.compile(
    r"\bTheo\s+báo\s+cáo(?:\s+[^\d,:;.!?\n]{1,40})?\s*[:,]?\s*",
    re.IGNORECASE,
)
_STRIP_PREFIX_SRC_RE = re.compile(
    r"(?:^|\b)(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:\s*(?:[A-Za-zÀ-ỹ._-]+\s+){1,4}(?=\d)"
    r"|(?:^|\b)(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:\s*[^|•\n]*?(?=\s*(?:\||•|$))",
    re.IGNORECASE,
)


def strip_forbidden_source_text(text: Any) -> str:
    """Remove forbidden attribution tags ('NASA:', 'USGS:', 'Nguồn:', 'Theo báo cáo...') cleanly."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    cleaned = _STRIP_PAREN_SRC_RE.sub(" ", raw)
    cleaned = _STRIP_PREFIX_SRC_RE.sub(" ", cleaned)
    cleaned = _STRIP_THEO_RE.sub(" ", cleaned)
    for arr in ("→", "➔", "➜", "⟶", "⇒"):
        cleaned = cleaned.replace(arr, " -> ")
    cleaned = re.sub(r"\s*[|•]\s*", " | ", cleaned)
    return " ".join(cleaned.split()).strip(" ,;:-|•")


@lru_cache(maxsize=1)
def _load_country_bboxes() -> dict[str, tuple[tuple[float, float, float, float], ...]]:
    """Build multi-box geofence table merged from standardized marine/overseas boxes + Natural Earth 10m."""
    boxes: dict[str, list[tuple[float, float, float, float]]] = {
        k: list(v) for k, v in _STANDARD_GEOFENCES.items()
    }
    if not NATURAL_EARTH_COUNTRIES_PATH.is_file():
        return {k: tuple(v) for k, v in boxes.items()}
    try:
        raw = json.loads(NATURAL_EARTH_COUNTRIES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {k: tuple(v) for k, v in boxes.items()}
    pad = 0.50
    for feat in raw.get("features") or []:
        props = feat.get("properties") or {}
        iso = ""
        for k in ("ADM0_A3", "ISO_A3", "ADM0_A3_US"):
            val = str(props.get(k) or "").strip().upper()
            if val and val != "-99":
                iso = val
                break
        if not iso:
            continue
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        polys = [geom.get("coordinates") or []] if gtype == "Polygon" else (geom.get("coordinates") or [] if gtype == "MultiPolygon" else [])
        lst = boxes.setdefault(iso, [])
        for poly in polys:
            if not poly or not poly[0]:
                continue
            xs = [float(p[0]) for p in poly[0]]
            ys = [float(p[1]) for p in poly[0]]
            if not xs or not ys:
                continue
            bx0, by0, bx1, by1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
            # Filter tiny distant island territories that break regional mainland checks unless explicitly standardized
            if iso in _STANDARD_GEOFENCES and any(
                (bx0 > b[2] + 6.0 or bx1 < b[0] - 6.0 or by0 > b[3] + 6.0 or by1 < b[1] - 6.0)
                for b in _STANDARD_GEOFENCES[iso]
            ):
                continue
            lst.append((round(bx0, 3), round(by0, 3), round(bx1, 3), round(by1, 3)))
    return {k: tuple(v) for k, v in boxes.items()}


_ISO2_TO_ISO3: dict[str, str] = {
    "VN": "VNM", "AU": "AUS", "KH": "KHM", "LA": "LAO", "TH": "THA",
    "MY": "MYS", "SG": "SGP", "ID": "IDN", "PH": "PHL", "CN": "CHN",
    "TW": "TWN", "JP": "JPN", "KR": "KOR", "IN": "IND", "IR": "IRN",
    "OM": "OMN", "AE": "ARE", "SA": "SAU", "YE": "YEM", "IL": "ISR",
    "EG": "EGY", "ZA": "ZAF", "BE": "BEL", "NL": "NLD", "DE": "DEU",
    "FR": "FRA", "ES": "ESP", "GB": "GBR", "DK": "DNK", "NO": "NOR",
    "IS": "ISL", "CH": "CHE", "NZ": "NZL", "GR": "GRC", "UA": "UKR",
    "RU": "RUS", "US": "USA", "PE": "PER", "BR": "BRA", "PY": "PRY",
    "PA": "PAN", "LY": "LBY", "SY": "SYR", "IQ": "IRQ", "TR": "TUR",
    "QA": "QAT", "DZ": "DZA", "TN": "TUN", "MA": "MAR", "SD": "SDN",
    "ET": "ETH", "PL": "POL", "LT": "LTU", "LV": "LVA", "EE": "EST",
    "BY": "BLR", "FI": "FIN", "SE": "SWE", "SK": "SVK", "CZ": "CZE",
    "RO": "ROU", "BG": "BGR", "HU": "HUN",
    "PK": "PAK", "AF": "AFG", "BD": "BGD", "NP": "NPL", "LK": "LKA",
}


def normalize_country_iso(code: Any) -> str:
    """Normalize 2-letter or 3-letter ISO country codes to uppercase ISO3."""
    raw = str(code or "").strip().upper()
    return _ISO2_TO_ISO3.get(raw, raw)


def point_in_country_geofence(country_iso: str, lon: float, lat: float) -> bool:
    """Return True if (lon, lat) lies within standardized geofence bounding boxes for country_iso."""
    iso = normalize_country_iso(country_iso)
    if iso in {"GLOBAL", "EARTH", "WORLD", "SEA", "INTL"}:
        return -180.0 <= lon <= 180.0 and -89.5 <= lat <= 89.5
    table = _load_country_bboxes()
    cboxes = table.get(iso)
    if not cboxes:
        return True
    # Handle 180th meridian (e.g. Bering / Diomede crossing ±180)
    lon_norm = ((float(lon) + 180.0) % 360.0) - 180.0
    lat_f = float(lat)
    if iso == "USA" and -178.5 <= lon_norm <= -154.0 and -15.0 <= lat_f <= 29.0:
        return True
    for bx0, by0, bx1, by1 in cboxes:
        if (bx0 - 0.85) <= lon_norm <= (bx1 + 0.85) and (by0 - 0.85) <= lat_f <= (by1 + 0.85):
            return True
    # Open ocean / international waters (not inside any other country's bounding box)
    if not any(bx0 <= lon_norm <= bx1 and by0 <= lat_f <= by1 for boxes in table.values() for bx0, by0, bx1, by1 in boxes):
        return True
    return False


def point_in_allowed_corridor_geofence(
    country_iso: str,
    allowed_isos: list[str] | tuple[str, ...],
    lon: float,
    lat: float,
    *,
    zoom_min: float = 99.0,
) -> bool:
    """Allow globe/macro shots (< 6.5 zoom) that frame an explicit multi-country transit corridor between allowed ISOs."""
    if point_in_country_geofence(country_iso, lon, lat):
        return True
    if not math.isfinite(float(zoom_min)) or float(zoom_min) >= 6.5:
        return False
    norm_allowed = [
        normalize_country_iso(c)
        for c in (allowed_isos or ())
        if normalize_country_iso(c)
    ]
    if len(set(norm_allowed)) < 2:
        return False
    table = _load_country_bboxes()
    lon_norm = ((float(lon) + 180.0) % 360.0) - 180.0
    lat_f = float(lat)
    boxes_a = table.get(normalize_country_iso(country_iso)) or ()
    for oth_iso in norm_allowed:
        if oth_iso == normalize_country_iso(country_iso):
            continue
        if point_in_country_geofence(oth_iso, lon, lat):
            return True
        for b1 in boxes_a:
            for b2 in (table.get(oth_iso) or ()):
                hx0, hx1 = min(b1[0], b2[0]), max(b1[2], b2[2])
                hy0, hy1 = min(b1[1], b2[1]), max(b1[3], b2[3])
                if (hx1 - hx0) <= 120.0 and hx0 <= lon_norm <= hx1 and hy0 <= lat_f <= hy1:
                    return True
    return False


def _circular_deg_dist(a: float, b: float) -> float:
    return abs(((float(a) - float(b) + 540.0) % 360.0) - 180.0)


def _zoom_in_tier(z: float, tier: str) -> bool:
    lo, hi = V23_4_ZOOM_TIERS.get(tier, (1.8, 16.5))
    return (lo - 0.01) <= float(z) <= (hi + 0.01)


def _check_safe_zone_constants() -> list[str]:
    errs: list[str] = []
    if SAFE_T_RATIO < 0.20 - 1e-6 or SAFE_B_RATIO > 0.68 + 1e-6:
        errs.append(f"safe_zone_y_out_of_bounds:[{SAFE_T_RATIO},{SAFE_B_RATIO}] not in [0.20,0.68]")
    if SAFE_L_RATIO < 0.08 - 1e-6 or SAFE_R_RATIO > 0.84 + 1e-6:
        errs.append(f"safe_zone_x_out_of_bounds:[{SAFE_L_RATIO},{SAFE_R_RATIO}] not in [0.08,0.84]")
    return errs


def audit_shot_geo_accuracy(
    shots_spec: list[dict[str, Any]],
    *,
    episode_id: str = "",
    ep_dir: Path | None = None,
    write_report: bool = True,
) -> dict[str, Any]:
    """Run strict V23.4 pre-render geo-accuracy, zoom tier, camera variety, sovereignty & safe-zone gate."""
    required_keys = (
        "target_name",
        "admin_region",
        "country_iso",
        "lat",
        "lon",
        "zoom_start",
        "zoom_end",
        "pitch",
        "bearing",
        "camera_mode",
        "transition_in",
    )
    if not shots_spec:
        raise GeoAccuracyError("audit_shot_geo_accuracy: empty shot list")

    safe_errs = _check_safe_zone_constants()
    shot_reports: list[dict[str, Any]] = []
    all_failures: list[str] = list(safe_errs)
    prev_cam_mode = ""

    for idx, sh in enumerate(shots_spec):
        sid = str(sh.get("shot_id") or f"SHOT_{idx + 1:02d}")
        viol: list[str] = list(safe_errs)

        for key in required_keys:
            val = sh.get(key)
            if val is None or (isinstance(val, str) and not val.strip()):
                viol.append(f"missing_field:{key}")

        target_name = str(sh.get("target_name") or "").strip()
        admin_region = str(sh.get("admin_region") or "").strip()
        country_iso = normalize_country_iso(sh.get("country_iso"))
        expected_iso = normalize_country_iso(sh.get("expected_country_iso"))
        zoom_tier = str(sh.get("zoom_tier") or "regional").strip().lower()
        cam_mode = str(sh.get("camera_mode") or "").strip()
        trans_in = str(sh.get("transition_in") or "").strip()
        scripted_zoom = bool(sh.get("scripted_zoom", False))
        z_mid_raw = sh.get("zoom_mid")
        z_min_raw = sh.get("zoom_min")

        try:
            lat = float(sh.get("lat"))
            lon = float(sh.get("lon"))
            z0 = float(sh.get("zoom_start"))
            z1 = float(sh.get("zoom_end"))
            z_mid = float(z_mid_raw) if z_mid_raw is not None else None
            z_min_traj = float(z_min_raw) if z_min_raw is not None else min(z0, z1, *( [z_mid] if z_mid is not None else [] ))
            pitch = float(sh.get("pitch"))
            bearing = float(sh.get("bearing"))
        except (TypeError, ValueError):
            lat = lon = z0 = z1 = pitch = bearing = float("nan")
            z_mid = None
            z_min_traj = float("nan")
            viol.append("non_numeric_telemetry")

        if any(not math.isfinite(v) for v in (lat, lon, z0, z1, pitch, bearing)):
            viol.append("non_finite_coordinates_or_camera")
        else:
            if not (-89.5 <= lat <= 89.5 and -180.0 <= lon <= 180.0):
                viol.append(f"coords_out_of_wgs84:({lat},{lon})")
            elif country_iso and max(z0, z1) >= 5.8 and not point_in_allowed_corridor_geofence(
                country_iso,
                sh.get("allowed_country_isos") or [country_iso],
                lon,
                lat,
                zoom_min=z_min_traj,
            ):
                viol.append(f"geofence_mismatch:({lat:.4f},{lon:.4f}) outside {country_iso} ({target_name})")

            if expected_iso and country_iso and expected_iso != country_iso:
                # Allow cross-border corridor / shared border enclaves only if explicitly declared in allowed_isos
                allowed = {normalize_country_iso(x) for x in (sh.get("allowed_country_isos") or [country_iso])}
                if expected_iso not in allowed:
                    viol.append(f"dialogue_country_mismatch:expected={expected_iso},got={country_iso}")

            # Optional explicit landmark proximity check when expected anchor provided
            exp_ll = sh.get("expected_anchor_lonlat")
            if isinstance(exp_ll, (list, tuple)) and len(exp_ll) >= 2:
                dlon = _circular_deg_dist(lon, float(exp_ll[0]))
                dlat = abs(lat - float(exp_ll[1]))
                max_deg = float(sh.get("anchor_tolerance_deg", 1.8 if zoom_tier in {"urban", "facility_closeup"} else 5.0))
                if dlon > max_deg or dlat > max_deg:
                    viol.append(f"anchor_drift:({lon:.3f},{lat:.3f}) vs expected=({exp_ll[0]},{exp_ll[1]})")

            # Strict 4-tier / scripted zoom boundaries
            z_all = [z0, z1] + ([z_mid] if z_mid is not None else [])
            if any(zv < 1.8 - 1e-6 or zv > 16.5 + 1e-6 for zv in z_all):
                viol.append(f"zoom_out_of_global_bounds:{z0:.2f}->{z1:.2f}")
            elif scripted_zoom:
                if cam_mode == "globe_spin_dive" and min(z_all) >= 5.8 - 1e-6:
                    viol.append(f"globe_spin_dive_not_globe:{z0:.2f}")
                if cam_mode == "orbital_pullout" and zoom_tier == "globe" and z1 >= 5.8 - 1e-6:
                    viol.append(f"orbital_pullout_end_not_globe:{z1:.2f}>=5.8")
            elif zoom_tier in V23_4_ZOOM_TIERS:
                if cam_mode == "globe_spin_dive":
                    if not _zoom_in_tier(z0, "globe"):
                        viol.append(f"globe_spin_dive_start_not_globe:{z0:.2f}")
                    if not _zoom_in_tier(z1, zoom_tier):
                        viol.append(f"zoom_end_outside_{zoom_tier}:{z1:.2f}")
                elif cam_mode == "parabolic_fly_to":
                    if not _zoom_in_tier(z1, zoom_tier):
                        viol.append(f"zoom_end_outside_{zoom_tier}:{z1:.2f}")
                elif cam_mode == "orbital_pullout":
                    if z1 >= 5.8 - 1e-6:
                        viol.append(f"orbital_pullout_end_not_globe:{z1:.2f}>=5.8")
                else:
                    if not (_zoom_in_tier(z0, zoom_tier) and _zoom_in_tier(z1, zoom_tier)):
                        lo, hi = V23_4_ZOOM_TIERS[zoom_tier]
                        viol.append(f"zoom_outside_{zoom_tier}[{lo},{hi}]:{z0:.2f}->{z1:.2f}")
                feat_t = str(sh.get("feature_type") or "").strip().lower()
                feat_t = {
                    "urban_metro": "urban_area",
                    "urban": "urban_area",
                    "natural_large_feature": "natural_broad",
                    "natural_large": "natural_broad",
                }.get(feat_t, feat_t)
                if feat_t in V23_5_FEATURE_ZOOM_RANGES and cam_mode != "orbital_pullout":
                    f_lo, f_hi = V23_5_FEATURE_ZOOM_RANGES[feat_t]
                    if not (f_lo - 0.05 <= z1 <= f_hi + 0.05):
                        viol.append(f"feature_scale_mismatch:{feat_t}[{f_lo},{f_hi}]:{z1:.2f}")

        if cam_mode not in VALID_CAMERA_MODES:
            viol.append(f"invalid_camera_mode:{cam_mode}")
        elif prev_cam_mode and cam_mode == prev_cam_mode:
            viol.append(f"consecutive_duplicate_camera_mode:{cam_mode}")
        prev_cam_mode = cam_mode

        if trans_in not in VALID_TRANSITIONS:
            viol.append(f"invalid_transition_in:{trans_in}")

        # Sovereignty checks
        active_polys = {str(p).upper() for p in (sh.get("active_polygons") or [])}
        sov_labels = [str(x) for x in (sh.get("sovereignty_labels") or [])]
        pin_flags = {str(f).lower() for f in (sh.get("pin_flags") or []) if f}
        pin_labels_up = [str(l).upper() for l in (sh.get("pin_labels") or [])]
        sov_status = "NA"
        is_vn_overview = (country_iso == "VNM") and (zoom_tier in {"globe", "regional"} or min(z0, z1) < 9.5)
        if is_vn_overview and bool(sh.get("requires_vn_sovereignty", False)):
            has_hs = any("hoàng sa (việt nam)" in lb.lower() for lb in sov_labels)
            has_ts = any("trường sa (việt nam)" in lb.lower() for lb in sov_labels)
            if not (has_hs and has_ts):
                viol.append("missing_vn_sovereignty_archipelago_labels")
                sov_status = "FAIL"
            else:
                sov_status = "PASS_VN_FULL"
        elif country_iso and country_iso != "VNM":
            if "VNM" in active_polys or "vn" in pin_flags or any(
                tok in lb for lb in pin_labels_up for tok in ("VIỆT NAM", "HOÀNG SA", "TRƯỜNG SA")
            ):
                viol.append(f"foreign_shot_leaked_vnm:{country_iso}")
                sov_status = "FAIL_VNM_LEAK"
            else:
                sov_status = "PASS_ISOLATED"

        # Source-string & safe-zone widget checks
        for txt_field in sh.get("overlay_texts") or []:
            if FORBIDDEN_SOURCE_TEXT_RE.search(str(txt_field or "")):
                viol.append(f"forbidden_source_text:{str(txt_field)[:48]}")
        for box in sh.get("widget_boxes_norm") or []:
            if isinstance(box, (list, tuple)) and len(box) >= 4:
                bx0, by0, bx1, by1 = (float(box[0]), float(box[1]), float(box[2]), float(box[3]))
                if bx0 < 0.08 - 0.005 or bx1 > 0.84 + 0.005 or by0 < 0.20 - 0.005 or by1 > 0.68 + 0.005:
                    viol.append(f"widget_outside_safe_zone:[{bx0:.2f},{by0:.2f},{bx1:.2f},{by1:.2f}]")

        status = "PASS" if not viol else "FAIL"
        for item in viol:
            all_failures.append(f"{sid}:{item}")
        proj_val = "globe" if (math.isfinite(z_min_traj) and z_min_traj < 5.8) else (
            "perspective_3d" if (math.isfinite(pitch) and pitch >= 10.0) else "top_down"
        )
        z_trans_str = (
            f"{z0:.2f} -> {z_mid:.2f} -> {z1:.2f}"
            if (z_mid is not None and math.isfinite(z_mid) and math.isfinite(z0) and math.isfinite(z1))
            else (f"{z0:.2f} -> {z1:.2f}" if (math.isfinite(z0) and math.isfinite(z1)) else "")
        )
        shot_reports.append({
            "shot_id": sid,
            "timestamp": str(sh.get("timestamp") or ""),
            "start_s": round(float(sh.get("start_s") or 0.0), 3),
            "end_s": round(float(sh.get("end_s") or 0.0), 3),
            "target_name": target_name,
            "admin_region": admin_region,
            "country_iso": country_iso,
            "lat": round(lat, 5) if math.isfinite(lat) else None,
            "lon": round(lon, 5) if math.isfinite(lon) else None,
            "zoom_tier": zoom_tier,
            "zoom_start": round(z0, 2) if math.isfinite(z0) else None,
            "zoom_end": round(z1, 2) if math.isfinite(z1) else None,
            "zoom_transition": z_trans_str,
            "pitch": round(pitch, 1) if math.isfinite(pitch) else None,
            "bearing": round(bearing, 1) if math.isfinite(bearing) else None,
            "projection": proj_val,
            "camera_mode": cam_mode,
            "transition_in": trans_in,
            "sovereignty_status": sov_status,
            "geofence_status": status,
            "violations": viol,
        })

    overall = "PASS" if not all_failures else "FAIL"
    report: dict[str, Any] = {
        "schema": "vebay.audit-camera-report.v23.4",
        "episode_id": episode_id or (ep_dir.name if ep_dir else ""),
        "overall_status": overall,
        "shot_count": len(shot_reports),
        "safe_zone": {
            "x_min": SAFE_L_RATIO,
            "x_max": SAFE_R_RATIO,
            "y_min": SAFE_T_RATIO,
            "y_max": SAFE_B_RATIO,
        },
        "globe_threshold_zoom": 5.8,
        "camera_modes_used": sorted({r["camera_mode"] for r in shot_reports if r.get("camera_mode")}),
        "transitions_used": sorted({r["transition_in"] for r in shot_reports if r.get("transition_in") and r["transition_in"] != "none"}),
        "errors": all_failures,
        "shots": shot_reports,
    }
    if write_report and ep_dir is not None:
        rep_dir = Path(ep_dir) / "reports"
        rep_dir.mkdir(parents=True, exist_ok=True)
        target = rep_dir / "audit_camera_report.json"
        tmp = target.with_name(f".{target.stem}.{uuid.uuid4().hex[:8]}.tmp.json")
        try:
            tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)

    if all_failures:
        raise GeoAccuracyError(
            "ZERO_WRONG_ZOOM_GUARDRAIL_FAILED: " + " | ".join(all_failures[:6])
        )
    return report


__all__ = [
    "FORBIDDEN_SOURCE_TEXT_RE",
    "GeoAccuracyError",
    "V23_4_ZOOM_TIERS",
    "V23_5_FEATURE_ZOOM_RANGES",
    "VALID_CAMERA_MODES",
    "VALID_TRANSITIONS",
    "audit_shot_geo_accuracy",
    "normalize_country_iso",
    "point_in_country_geofence",
    "strip_forbidden_source_text",
]
