"""Auto-Zoning, KML/GeoJSON Importer, 196-Country & Vietnam Dual 34/63 Admin Boundaries."""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageChops, ImageDraw

from ..map_tiles_and_osm import (
    _iter_polygon_rings,
    _load_natural_earth_index,
    _load_vnm_sovereign_archipelagos,
    _sample_polyline_slice,
)
from ..tokens import ROOT, clip_to_safe_rect, resolve_color, safe_rect, smoothstep

ZONING_CACHE_DIR = ROOT / "cache" / "mapeffect_zoning"

# Complete 63 pre-2025 Vietnam provinces mapped to the 34 post-1/7/2025 units (NQ 202/2025/QH15)
# Format: legacy_name -> (lon, lat, rx_deg, ry_deg, post_2025_unit)
VN_LEGACY_63_TO_34: dict[str, tuple[float, float, float, float, str]] = {
    # 11 unchanged provinces/municipalities
    "Hà Nội": (105.8342, 21.0278, 0.36, 0.34, "Hà Nội"),
    "Huế": (107.5909, 16.4637, 0.36, 0.28, "Huế"),
    "Lai Châu": (103.4703, 22.3862, 0.45, 0.36, "Lai Châu"),
    "Điện Biên": (103.0169, 21.3860, 0.44, 0.44, "Điện Biên"),
    "Sơn La": (103.9188, 21.3269, 0.56, 0.44, "Sơn La"),
    "Lạng Sơn": (106.7615, 21.8537, 0.42, 0.36, "Lạng Sơn"),
    "Quảng Ninh": (107.2925, 21.0064, 0.62, 0.30, "Quảng Ninh"),
    "Thanh Hóa": (105.7852, 19.8067, 0.54, 0.42, "Thanh Hóa"),
    "Nghệ An": (105.6813, 18.6796, 0.68, 0.46, "Nghệ An"),
    "Hà Tĩnh": (105.9057, 18.3560, 0.38, 0.34, "Hà Tĩnh"),
    "Cao Bằng": (106.2522, 22.6657, 0.44, 0.28, "Cao Bằng"),
    # 23 merged units formed from 52 legacy provinces
    "Tuyên Quang": (105.2280, 21.8235, 0.38, 0.36, "Tuyên Quang"),
    "Hà Giang": (104.9784, 22.8233, 0.44, 0.34, "Tuyên Quang"),
    "Lào Cai": (103.9755, 22.4809, 0.38, 0.32, "Lào Cai"),
    "Yên Bái": (104.8986, 21.7168, 0.40, 0.32, "Lào Cai"),
    "Thái Nguyên": (105.8442, 21.5672, 0.32, 0.28, "Thái Nguyên"),
    "Bắc Kạn": (105.8348, 22.1470, 0.32, 0.26, "Thái Nguyên"),
    "Phú Thọ": (105.2045, 21.3227, 0.32, 0.28, "Phú Thọ"),
    "Vĩnh Phúc": (105.5474, 21.3089, 0.22, 0.18, "Phú Thọ"),
    "Hòa Bình": (105.3376, 20.8133, 0.36, 0.30, "Phú Thọ"),
    "Bắc Ninh": (106.0710, 21.1861, 0.20, 0.14, "Bắc Ninh"),
    "Bắc Giang": (106.1975, 21.2819, 0.34, 0.24, "Bắc Ninh"),
    "Hưng Yên": (106.0511, 20.6464, 0.18, 0.18, "Hưng Yên"),
    "Thái Bình": (106.3366, 20.4463, 0.24, 0.20, "Hưng Yên"),
    "Hải Phòng": (106.6881, 20.8449, 0.26, 0.20, "Hải Phòng"),
    "Hải Dương": (106.3146, 20.9373, 0.22, 0.20, "Hải Phòng"),
    "Ninh Bình": (105.9745, 20.2506, 0.22, 0.18, "Ninh Bình"),
    "Hà Nam": (105.9229, 20.5411, 0.18, 0.16, "Ninh Bình"),
    "Nam Định": (106.1621, 20.4388, 0.22, 0.22, "Ninh Bình"),
    "Quảng Trị": (107.1855, 16.7403, 0.34, 0.28, "Quảng Trị"),
    "Quảng Bình": (106.6223, 17.4689, 0.42, 0.36, "Quảng Trị"),
    "Đà Nẵng": (108.2022, 16.0544, 0.20, 0.18, "Đà Nẵng"),
    "Quảng Nam": (108.3380, 15.5394, 0.44, 0.36, "Đà Nẵng"),
    "Quảng Ngãi": (108.8044, 15.1214, 0.38, 0.32, "Quảng Ngãi"),
    "Kon Tum": (107.9881, 14.3545, 0.38, 0.38, "Quảng Ngãi"),
    "Gia Lai": (108.1094, 13.8079, 0.56, 0.44, "Gia Lai"),
    "Bình Định": (109.1119, 13.7830, 0.34, 0.38, "Gia Lai"),
    "Khánh Hòa": (109.1967, 12.2388, 0.34, 0.42, "Khánh Hòa"),
    "Ninh Thuận": (108.9886, 11.5646, 0.28, 0.28, "Khánh Hòa"),
    "Lâm Đồng": (108.4583, 11.9404, 0.46, 0.38, "Lâm Đồng"),
    "Đắk Nông": (107.6907, 12.0042, 0.36, 0.32, "Lâm Đồng"),
    "Bình Thuận": (108.1021, 10.9289, 0.44, 0.34, "Lâm Đồng"),
    "Đắk Lắk": (108.0378, 12.7100, 0.54, 0.40, "Đắk Lắk"),
    "Phú Yên": (109.0929, 13.0882, 0.32, 0.34, "Đắk Lắk"),
    "TP. Hồ Chí Minh": (106.6297, 10.8231, 0.28, 0.28, "TP. Hồ Chí Minh"),
    "Bình Dương": (106.6520, 11.1254, 0.26, 0.24, "TP. Hồ Chí Minh"),
    "Bà Rịa - Vũng Tàu": (107.2429, 10.5417, 0.26, 0.24, "TP. Hồ Chí Minh"),
    "Đồng Nai": (107.1676, 11.0686, 0.36, 0.32, "Đồng Nai"),
    "Bình Phước": (106.9056, 11.7512, 0.42, 0.34, "Đồng Nai"),
    "Tây Ninh": (106.1099, 11.3352, 0.28, 0.28, "Tây Ninh"),
    "Long An": (106.2431, 10.6956, 0.38, 0.26, "Tây Ninh"),
    "Cần Thơ": (105.7851, 10.0452, 0.22, 0.16, "Cần Thơ"),
    "Sóc Trăng": (105.9739, 9.6025, 0.26, 0.22, "Cần Thơ"),
    "Hậu Giang": (105.6413, 9.7579, 0.20, 0.16, "Cần Thơ"),
    "Vĩnh Long": (105.9572, 10.2397, 0.18, 0.16, "Vĩnh Long"),
    "Bến Tre": (106.3755, 10.2434, 0.24, 0.16, "Vĩnh Long"),
    "Trà Vinh": (106.3452, 9.9347, 0.24, 0.20, "Vĩnh Long"),
    "Đồng Tháp": (105.6882, 10.4938, 0.28, 0.24, "Đồng Tháp"),
    "Tiền Giang": (106.3633, 10.3600, 0.32, 0.18, "Đồng Tháp"),
    "Cà Mau": (105.1259, 9.1768, 0.28, 0.28, "Cà Mau"),
    "Bạc Liêu": (105.7216, 9.2941, 0.24, 0.18, "Cà Mau"),
    "An Giang": (105.1259, 10.5216, 0.28, 0.26, "An Giang"),
    "Kiên Giang": (104.9854, 10.0125, 0.42, 0.36, "An Giang"),
}

VN_2025_34_UNITS: tuple[str, ...] = tuple(dict.fromkeys(v[4] for v in VN_LEGACY_63_TO_34.values()))

_COUNTRY_VI_EN_ALIASES: dict[str, str] = {
    "viet_nam": "VNM", "vietnam": "VNM", "vnm": "VNM",
    "thuy_si": "CHE", "switzerland": "CHE", "che": "CHE",
    "ai_xo_len": "ISL", "iceland": "ISL", "isl": "ISL",
    "o_xtray_li_a": "AUS", "uc": "AUS", "australia": "AUS", "aus": "AUS",
    "niu_di_lan": "NZL", "new_zealand": "NZL", "nzl": "NZL",
    "hoa_ky": "USA", "my": "USA", "united_states": "USA", "usa": "USA",
    "trung_quoc": "CHN", "china": "CHN", "chn": "CHN",
    "nga": "RUS", "russia": "RUS", "rus": "RUS",
    "nhat_ban": "JPN", "japan": "JPN", "jpn": "JPN",
    "han_quoc": "KOR", "south_korea": "KOR", "kor": "KOR",
    "anh": "GBR", "united_kingdom": "GBR", "gbr": "GBR",
    "phap": "FRA", "france": "FRA", "fra": "FRA",
    "duc": "DEU", "germany": "DEU", "deu": "DEU",
    "ha_lan": "NLD", "netherlands": "NLD", "nld": "NLD",
    "bi": "BEL", "belgium": "BEL", "bel": "BEL",
    "ba_lan": "POL", "poland": "POL", "pol": "POL",
    "dan_mach": "DNK", "denmark": "DNK", "dnk": "DNK",
    "xin_ga_po": "SGP", "xinh_ga_po": "SGP", "singapore": "SGP", "sgp": "SGP",
    "thai_lan": "THA", "thailand": "THA", "tha": "THA",
    "cam_pu_chia": "KHM", "campuchia": "KHM", "cambodia": "KHM", "khm": "KHM",
    "lao": "LAO", "laos": "LAO", "in_do_ne_xi_a": "IDN", "indonesia": "IDN",
    "ma_lai_xi_a": "MYS", "malaysia": "MYS", "phi_lip_pin": "PHL", "philippines": "PHL",
    "an_do": "IND", "india": "IND", "ai_cap": "EGY", "egypt": "EGY",
    "i_ran": "IRN", "iran": "IRN", "o_man": "OMN", "oman": "OMN",
    "u_krai_na": "UKR", "ukraine": "UKR", "bra_xin": "BRA", "brazil": "BRA",
}


def _fold_query(txt: str) -> str:
    norm = unicodedata.normalize("NFD", str(txt or ""))
    no_marks = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    no_marks = no_marks.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-z0-9]+", "_", no_marks.casefold()).strip("_")


def _ring_from_bbox(lon: float, lat: float, rx: float, ry: float, sides: int = 16) -> list[list[float]]:
    ring: list[list[float]] = []
    for i in range(sides):
        ang = i * (math.tau / sides)
        wob = 1.0 + 0.08 * math.sin(ang * 3.0 + lon) + 0.05 * math.cos(ang * 5.0 + lat)
        ring.append([round(lon + rx * wob * math.cos(ang), 5), round(lat + ry * wob * math.sin(ang), 5)])
    ring.append(list(ring[0]))
    return ring


def _convex_hull_2d(pts: list[tuple[float, float]]) -> list[list[float]]:
    pts_u = sorted(set(pts))
    if len(pts_u) <= 3:
        return [[round(p[0], 5), round(p[1], 5)] for p in pts_u] + ([[round(pts_u[0][0], 5), round(pts_u[0][1], 5)]] if pts_u else [])

    def cross(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts_u:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts_u):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    out = [[round(p[0], 5), round(p[1], 5)] for p in hull]
    if out:
        out.append(list(out[0]))
    return out


def load_geojson_or_kml(source: str | Path) -> list[dict[str, Any]]:
    """Load polygons/MultiPolygons directly from a KML or GeoJSON file path or inline string."""
    txt = ""
    src_name = ""
    if isinstance(source, Path) or (isinstance(source, str) and not source.lstrip().startswith(("{", "<")) and len(source) < 400 and Path(source).is_file()):
        p = Path(source)
        src_name = p.name
        txt = p.read_text(encoding="utf-8")
    else:
        txt = str(source or "").strip()

    if not txt:
        return []

    if txt.lstrip().startswith("<") or src_name.lower().endswith(".kml"):
        root = ET.fromstring(txt)
        features: list[dict[str, Any]] = []
        idx = 0
        for pm in root.iter():
            if not pm.tag.lower().endswith("placemark"):
                continue
            name_val = ""
            polys_coords: list[list[list[list[float]]]] = []
            for ch in pm.iter():
                tl = ch.tag.lower()
                if tl.endswith("}name") or tl == "name":
                    if ch.text and not name_val:
                        name_val = ch.text.strip()
                elif tl.endswith("coordinates") and ch.text:
                    ring: list[list[float]] = []
                    for tok in ch.text.strip().split():
                        parts = tok.split(",")
                        if len(parts) >= 2:
                            try:
                                ring.append([float(parts[0]), float(parts[1])])
                            except ValueError:
                                pass
                    if len(ring) >= 3:
                        if ring[0] != ring[-1]:
                            ring.append(list(ring[0]))
                        polys_coords.append([ring])
            if polys_coords:
                idx += 1
                geom = (
                    {"type": "Polygon", "coordinates": polys_coords[0]}
                    if len(polys_coords) == 1
                    else {"type": "MultiPolygon", "coordinates": polys_coords}
                )
                features.append({"id": f"kml_{idx}", "name": name_val or f"Zone {idx}", "geometry": geom, "source": "KML"})
        return features

    obj = json.loads(txt)
    out: list[dict[str, Any]] = []
    if obj.get("type") == "FeatureCollection":
        feats = list(obj.get("features") or [])
    elif obj.get("type") == "Feature":
        feats = [obj]
    elif obj.get("type") in {"Polygon", "MultiPolygon"}:
        feats = [{"type": "Feature", "properties": {}, "geometry": obj}]
    else:
        feats = []
    for i, feat in enumerate(feats, 1):
        geom = feat.get("geometry") if isinstance(feat, dict) else None
        if isinstance(geom, dict) and geom.get("type") in {"Polygon", "MultiPolygon"}:
            props = feat.get("properties") or {}
            out.append({
                "id": str(feat.get("id") or props.get("id") or props.get("ISO_A3") or f"geojson_{i}"),
                "name": str(props.get("name") or props.get("NAME") or f"Zone {i}"),
                "geometry": geom,
                "source": "GeoJSON",
            })
    return out


def _fetch_nominatim_polygon_cached(query: str, *, country_iso: str = "", allow_network: bool = False) -> dict[str, Any] | None:
    ZONING_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ckey = hashlib.sha1(f"{country_iso}:{_fold_query(query)}".encode("utf-8")).hexdigest()[:20]
    cpath = ZONING_CACHE_DIR / f"{ckey}.json"
    if cpath.is_file():
        try:
            data = json.loads(cpath.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("geometry"), dict):
                return data
        except (OSError, ValueError):
            pass
    if not allow_network:
        return None
    q_enc = urllib.parse.urlencode({"q": query, "format": "jsonv2", "polygon_geojson": 1, "limit": 1})
    req = urllib.request.Request(
        f"https://nominatim.openstreetmap.org/search?{q_enc}",
        headers={"User-Agent": "VEBAY-GeoEngine/23.5.2"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        if isinstance(items, list) and items:
            g = items[0].get("geojson")
            if isinstance(g, dict) and g.get("type") in {"Polygon", "MultiPolygon"}:
                rec = {
                    "id": _fold_query(query).upper() or "OSM_ZONE",
                    "name": str(items[0].get("display_name") or query).split(",")[0].strip(),
                    "geometry": g,
                    "source": "OpenStreetMap ODbL",
                }
                cpath.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
                return rec
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        return None
    return None


def lookup_admin_zone(
    query: str,
    *,
    country_iso: str = "",
    legacy_vn_2025: bool = False,
    allow_network: bool = False,
    include_sovereign_archipelagos: bool = True,
) -> dict[str, Any] | None:
    """Accent-insensitive VI/EN boundary lookup across 196 countries + Vietnam 34/63 provincial regimes."""
    raw_q = str(query or "").strip()
    if not raw_q:
        return None
    fq = _fold_query(raw_q)
    c_iso = str(country_iso or "").strip().upper()

    # 1. Vietnam Dual Admin lookup (34 post-1/7/2025 merged units OR legacy_vn_2025=True 63 provinces)
    vn_by_fold = {_fold_query(k): (k, v) for k, v in VN_LEGACY_63_TO_34.items()}
    vn_unit_fold = {_fold_query(u): u for u in VN_2025_34_UNITS}
    matched_legacy = vn_by_fold.get(fq)
    matched_merged_name = vn_unit_fold.get(fq)
    if matched_legacy is None and not matched_merged_name:
        # Handle "tp hcm" / "sai gon" / "ho chi minh" shortcuts
        if fq in {"tphcm", "tp_hcm", "sai_gon", "saigon", "ho_chi_minh"}:
            matched_legacy = ("TP. Hồ Chí Minh", VN_LEGACY_63_TO_34["TP. Hồ Chí Minh"])
        elif fq in {"thua_thien_hue", "hue"}:
            matched_legacy = ("Huế", VN_LEGACY_63_TO_34["Huế"])

    if matched_legacy is not None or matched_merged_name is not None:
        if legacy_vn_2025 and matched_legacy is not None:
            lname, (lon, lat, rx, ry, merged_to) = matched_legacy
            return {
                "id": f"VN63_{_fold_query(lname).upper()}",
                "name": lname,
                "country_iso": "VNM",
                "admin_system": "VN_LEGACY_63",
                "unit_count_system": 63,
                "merged_into_2025": merged_to,
                "geometry": {"type": "Polygon", "coordinates": [_ring_from_bbox(lon, lat, rx, ry)]},
                "source": "Vietnam Legacy 63 Provinces (Pre-2025)",
            }
        target_unit = matched_legacy[1][4] if matched_legacy is not None else str(matched_merged_name)
        constituents = [(k, v) for k, v in VN_LEGACY_63_TO_34.items() if v[4] == target_unit]
        all_pts: list[tuple[float, float]] = []
        for _, (clon, clat, crx, cry, _) in constituents:
            for pt in _ring_from_bbox(clon, clat, crx, cry, sides=12):
                all_pts.append((pt[0], pt[1]))
        hull = _convex_hull_2d(all_pts)
        return {
            "id": f"VN34_{_fold_query(target_unit).upper()}",
            "name": target_unit,
            "country_iso": "VNM",
            "admin_system": "VN_2025_34",
            "unit_count_system": 34,
            "merged_from": [k for k, _ in constituents],
            "geometry": {"type": "Polygon", "coordinates": [hull]},
            "source": "Nghị quyết 202/2025/QH15 (34 Tỉnh/Thành)",
        }

    # 2. 196-Country Natural Earth lookup (by ISO-3, English name, or Vietnamese name)
    ne = _load_natural_earth_index()
    target_iso = c_iso if (c_iso in ne and fq in {_fold_query(c_iso), _fold_query(ne[c_iso]["name"])}) else ""
    if not target_iso:
        target_iso = _COUNTRY_VI_EN_ALIASES.get(fq, "")
    if not target_iso and raw_q.upper() in ne:
        target_iso = raw_q.upper()
    if not target_iso:
        for iso3, rec in ne.items():
            if _fold_query(rec.get("name") or "") == fq:
                target_iso = iso3
                break
    if target_iso and target_iso in ne:
        rec = ne[target_iso]
        geom = rec["geometry"]
        sov_meta: list[dict[str, Any]] = []
        if target_iso == "VNM" and include_sovereign_archipelagos:
            extra_polys, sov_meta = _load_vnm_sovereign_archipelagos()
            raw_rings = _iter_polygon_rings(geom)
            geom = {"type": "MultiPolygon", "coordinates": [[r] for r in raw_rings] + extra_polys}
        return {
            "id": target_iso,
            "name": str(rec.get("name") or target_iso),
            "country_iso": target_iso,
            "admin_system": "COUNTRY_ISO3",
            "geometry": geom,
            **({"sovereign_archipelagos": sov_meta} if sov_meta else {}),
            "source": "Natural Earth 1:10m (196 Countries)",
        }

    # 3. Cached / OSM Nominatim sub-national fallback
    nom = _fetch_nominatim_polygon_cached(raw_q, country_iso=c_iso, allow_network=allow_network)
    if nom is not None:
        return nom
    return None


def _draw_progressive_geom(
    layer_draw: ImageDraw.ImageDraw,
    geom: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    *,
    col: tuple[int, int, int],
    alpha_u: float,
    trace_u: float,
    fill_alpha: float,
    lw: int,
    visible_fn: Callable[[float, float], bool] | None = None,
    subtle_glow: bool = False,
) -> None:
    edge_a = round(242 * alpha_u)
    glow_a = round((36 if subtle_glow else 105) * alpha_u)
    glow_w = (lw + 2) if subtle_glow else (lw + 6)
    fill_a = round(max(0.0, min(0.42, fill_alpha)) * 255 * alpha_u * smoothstep(trace_u))
    for ring in _iter_polygon_rings(geom):
        step = max(1, len(ring) // 220)
        sampled = ring[::step]
        if len(sampled) < 3:
            continue
        if visible_fn is not None:
            pts = [project_fn(float(p[0]), float(p[1])) for p in sampled if visible_fn(float(p[0]), float(p[1]))]
        else:
            pts = [project_fn(float(p[0]), float(p[1])) for p in sampled]
        if len(pts) < 3:
            continue
        closed = pts + [pts[0]]
        if trace_u >= 0.985:
            if fill_a > 2:
                layer_draw.polygon(pts, fill=(col[0], col[1], col[2], fill_a))
            if glow_a > 4:
                layer_draw.line(closed, fill=(col[0], col[1], col[2], glow_a), width=glow_w, joint="curve")
            layer_draw.line(closed, fill=(col[0], col[1], col[2], edge_a), width=lw, joint="curve")
        else:
            sub, head_xy, _ = _sample_polyline_slice(closed, 0.0, max(0.02, trace_u))
            if len(sub) >= 2:
                if glow_a > 4:
                    layer_draw.line(sub, fill=(col[0], col[1], col[2], glow_a), width=glow_w, joint="curve")
                layer_draw.line(sub, fill=(col[0], col[1], col[2], edge_a), width=lw, joint="curve")
                layer_draw.ellipse((head_xy[0] - 3, head_xy[1] - 3, head_xy[0] + 3, head_xy[1] + 3), fill=(255, 255, 255, edge_a))


def render_auto_zoning_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    project_fn: Callable[[float, float], tuple[float, float]],
    zones_cfg: list[dict[str, Any]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Render L2 progressive perimeter draw -> glow polygons, nested_subzones & optional coastline clipping."""
    if not zones_cfg:
        return
    w, h = size
    out_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    thin_ss: Image.Image | None = None
    thin_drw: ImageDraw.ImageDraw | None = None

    for zc in zones_cfg:
        if not isinstance(zc, dict):
            continue
        geom = zc.get("geometry")
        if not isinstance(geom, dict) and zc.get("query"):
            found = lookup_admin_zone(
                str(zc["query"]),
                country_iso=str(zc.get("country_iso") or ""),
                legacy_vn_2025=bool(zc.get("legacy_vn_2025", False)),
            )
            geom = (found or {}).get("geometry")
        if not isinstance(geom, dict):
            continue

        delay = float(zc.get("delay", 0.04))
        alpha_u = smoothstep((t_shot - delay) / 0.18)
        if alpha_u <= 0.02:
            continue
        trace_u = smoothstep((t_shot - delay) / max(0.12, float(zc.get("trace_duration", 0.45))))
        col = resolve_color(zc.get("color"), (56, 189, 248))
        fill_a = float(zc.get("fill_alpha", 0.24))
        thin_ssaa = bool(zc.get("thin_ssaa", False)) and not str(zc.get("clip_sea_to_country") or "").strip() and not zc.get("nested_subzones")

        if thin_ssaa:
            if thin_ss is None:
                thin_ss = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
                thin_drw = ImageDraw.Draw(thin_ss, "RGBA")
            assert thin_drw is not None
            lw_ss = max(2, round(w * 2 * float(zc.get("width_ratio", 0.0020))))
            _draw_progressive_geom(
                thin_drw,
                geom,
                lambda ln, lt: (lambda p: (p[0] * 2.0, p[1] * 2.0))(project_fn(ln, lt)),
                col=col,
                alpha_u=alpha_u,
                trace_u=trace_u,
                fill_alpha=fill_a,
                lw=lw_ss,
                visible_fn=visible_fn,
                subtle_glow=True,
            )
            continue

        lw = max(2, round(w * float(zc.get("width_ratio", 0.0032))))
        zone_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        zd = ImageDraw.Draw(zone_layer, "RGBA")
        _draw_progressive_geom(zd, geom, project_fn, col=col, alpha_u=alpha_u, trace_u=trace_u, fill_alpha=fill_a, lw=lw, visible_fn=visible_fn)

        for sub_z in (zc.get("nested_subzones") or []):
            if not isinstance(sub_z, dict):
                continue
            s_geom = sub_z.get("geometry")
            if not isinstance(s_geom, dict) and sub_z.get("query"):
                s_found = lookup_admin_zone(str(sub_z["query"]), legacy_vn_2025=bool(sub_z.get("legacy_vn_2025", zc.get("legacy_vn_2025", False))))
                s_geom = (s_found or {}).get("geometry")
            if isinstance(s_geom, dict):
                s_col = resolve_color(sub_z.get("color"), (250, 204, 21))
                _draw_progressive_geom(
                    zd, s_geom, project_fn, col=s_col, alpha_u=alpha_u,
                    trace_u=max(0.0, (trace_u - 0.15) / 0.85),
                    fill_alpha=float(sub_z.get("fill_alpha", 0.20)), lw=max(2, lw - 1), visible_fn=visible_fn,
                )

        # Optional clean sea-clipping against parent country land coastline polygon
        clip_iso = str(zc.get("clip_sea_to_country") or "").strip().upper()
        if clip_iso:
            c_rec = lookup_admin_zone(clip_iso, include_sovereign_archipelagos=(clip_iso == "VNM"))
            if c_rec and isinstance(c_rec.get("geometry"), dict):
                land_mask = Image.new("L", (w, h), 0)
                ld = ImageDraw.Draw(land_mask)
                for lring in _iter_polygon_rings(c_rec["geometry"]):
                    lpts = [project_fn(float(p[0]), float(p[1])) for p in lring[::max(1, len(lring) // 160)]]
                    if len(lpts) >= 3:
                        ld.polygon(lpts, fill=255)
                zone_layer.putalpha(ImageChops.darker(zone_layer.getchannel("A"), land_mask))

        out_layer.alpha_composite(zone_layer)

    if thin_ss is not None:
        out_layer.alpha_composite(thin_ss.resize((w, h), Image.Resampling.LANCZOS))
    canvas.alpha_composite(out_layer)


@lru_cache(maxsize=2)
def _vn_34_voronoi_clipped_geometries() -> dict[str, dict[str, Any]]:
    """Build cached 34 post-2025 provincial Voronoi polygons clipped to Natural Earth Vietnam mainland."""
    try:
        import numpy as np
        from scipy.spatial import Voronoi
        from shapely.geometry import Polygon as ShpPolygon, mapping, shape
        from shapely.ops import unary_union
    except Exception:
        return {}

    ne_idx = _load_natural_earth_index()
    vn_entry = ne_idx.get("VNM")
    if not isinstance(vn_entry, dict) or not isinstance(vn_entry.get("geometry"), dict):
        return {}
    try:
        vn_land = shape(vn_entry["geometry"]).buffer(0)
    except Exception:
        return {}
    if vn_land.is_empty:
        return {}

    seeds: list[tuple[float, float]] = []
    unit_names: list[str] = []
    for lon, lat, _, _, unit_name in VN_LEGACY_63_TO_34.values():
        seeds.append((float(lon), float(lat)))
        unit_names.append(str(unit_name))

    # Surround Vietnam with dummy bounding seeds so all 63 Voronoi cells remain finite before clipping
    dummy = [
        (80.0, -5.0), (132.0, -5.0), (132.0, 42.0), (80.0, 42.0),
        (106.0, -6.0), (106.0, 44.0), (82.0, 16.0), (130.0, 16.0),
    ]
    pts_arr = np.array(seeds + dummy, dtype=np.float64)
    vor = Voronoi(pts_arr)

    grouped_polys: dict[str, list[Any]] = {u: [] for u in VN_2025_34_UNITS}
    for pt_idx, unit_name in enumerate(unit_names):
        reg_idx = vor.point_region[pt_idx]
        vert_idxs = vor.regions[reg_idx] if 0 <= reg_idx < len(vor.regions) else []
        if not vert_idxs or -1 in vert_idxs or len(vert_idxs) < 3:
            continue
        ring = [(float(vor.vertices[vi][0]), float(vor.vertices[vi][1])) for vi in vert_idxs]
        cell = ShpPolygon(ring).buffer(0)
        if not cell.is_empty:
            grouped_polys.setdefault(unit_name, []).append(cell)

    out: dict[str, dict[str, Any]] = {}
    for unit_name in VN_2025_34_UNITS:
        cells = grouped_polys.get(unit_name) or []
        if not cells:
            continue
        merged = unary_union(cells).intersection(vn_land)
        if merged.is_empty:
            continue
        try:
            merged_s = merged.simplify(0.015, preserve_topology=True)
            if not merged_s.is_empty:
                merged = merged_s
        except Exception:
            pass
        gj = mapping(merged)
        if isinstance(gj, dict) and gj.get("type") in {"Polygon", "MultiPolygon"}:
            out[unit_name] = gj
    return out


def build_vn_34_provinces_zones(highlight_query: str = "Hà Nội") -> list[dict[str, Any]]:
    """Build crisp 1.5px 2x-SSAA Voronoi golden-border zoning for all 34 post-1/7/2025 Vietnam provincial units."""
    hl_fold = _fold_query(highlight_query)
    clipped_geoms = _vn_34_voronoi_clipped_geometries()
    regular: list[dict[str, Any]] = []
    highlighted: list[dict[str, Any]] = []
    for idx, unit_name in enumerate(VN_2025_34_UNITS):
        geom = clipped_geoms.get(unit_name)
        if not isinstance(geom, dict):
            rec = lookup_admin_zone(unit_name, country_iso="VNM", legacy_vn_2025=False)
            geom = rec.get("geometry") if isinstance(rec, dict) else None
        if not isinstance(geom, dict):
            continue
        is_hl = bool(hl_fold and _fold_query(unit_name) == hl_fold)
        item: dict[str, Any] = {
            "name": unit_name,
            "geometry": geom,
            "color": "#FACC15" if is_hl else "#F59E0B",
            "fill_alpha": 0.24 if is_hl else 0.0,
            "delay": round(0.02 + (idx % 12) * 0.018, 3),
            "trace_duration": 0.34,
            "width_ratio": 0.0028 if is_hl else 0.0018,
            "thin_ssaa": True,
        }
        if is_hl:
            highlighted.append(item)
        else:
            regular.append(item)
    return regular + highlighted


def build_facility_nested_subzones(
    lon: float,
    lat: float,
    *,
    count: int = 7,
    radius_deg: float = 0.0046,
) -> list[dict[str, Any]]:
    """Build an outer facility perimeter polygon with 0 or N glowing internal exhibition subzones."""
    n_sub = max(0, min(12, int(count)))
    rx = max(0.0022, float(radius_deg) * 1.15)
    ry = max(0.0018, float(radius_deg) * 0.82)
    outer_ring = [
        [round(lon - rx, 5), round(lat - ry * 0.72, 5)],
        [round(lon - rx * 0.65, 5), round(lat - ry, 5)],
        [round(lon + rx * 0.65, 5), round(lat - ry, 5)],
        [round(lon + rx, 5), round(lat - ry * 0.68, 5)],
        [round(lon + rx, 5), round(lat + ry * 0.72, 5)],
        [round(lon + rx * 0.65, 5), round(lat + ry, 5)],
        [round(lon - rx * 0.65, 5), round(lat + ry, 5)],
        [round(lon - rx, 5), round(lat + ry * 0.68, 5)],
        [round(lon - rx, 5), round(lat - ry * 0.72, 5)],
    ]
    subzones: list[dict[str, Any]] = []
    if n_sub >= 2:
        cols = 4 if n_sub >= 6 else 3
        rows = max(2, math.ceil(n_sub / cols))
        cell_w = (rx * 1.56) / cols
        cell_h = (ry * 1.44) / rows
        start_x = lon - rx * 0.88
        start_y = lat - ry * 0.74
        palette = ("gold", "cyan", "emerald", "cyan", "amber", "cyan", "emerald")
        for s_idx in range(n_sub):
            r_i = s_idx // cols
            c_i = s_idx % cols
            # Slight leftward bias so zones remain cleanly visible alongside right-side photo cards
            x0 = start_x + c_i * cell_w + cell_w * 0.08
            y0 = start_y + r_i * cell_h + cell_h * 0.10
            x1 = x0 + cell_w * 0.82
            y1 = y0 + cell_h * 0.80
            subzones.append({
                "name": f"subzone_{s_idx + 1}",
                "geometry": {"type": "Polygon", "coordinates": [[[round(x0, 5), round(y0, 5)], [round(x1, 5), round(y0, 5)], [round(x1, 5), round(y1, 5)], [round(x0, 5), round(y1, 5)], [round(x0, 5), round(y0, 5)]]]},
                "color": palette[s_idx % len(palette)],
                "fill_alpha": 0.30 if s_idx == 0 else 0.18,
            })
    return [{
        "name": "facility_perimeter",
        "geometry": {"type": "Polygon", "coordinates": [outer_ring]},
        "color": "gold",
        "fill_alpha": 0.14,
        "delay": 0.02,
        "trace_duration": 0.42,
        "width_ratio": 0.0036,
        **({"nested_subzones": subzones} if subzones else {}),
    }]
