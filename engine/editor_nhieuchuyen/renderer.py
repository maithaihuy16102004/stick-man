"""End-to-end @editornhieuchuyen compiler, compositor, ducked audio mixer, and MP4 exporter."""
from __future__ import annotations

import collections
import copy
import json
import math
import os
import re
import shutil
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageDraw

from engine.audio_ducking import mix_and_export_ducked_stems
from engine.delivery_policy import DELIVERY_FPS
from engine.editorial_policy import load_preset
from engine.geographic_integrity import audit_geographic_integrity
from engine.original_bgm import generate_documentary_bed
from engine.production_pipeline import (
    DEFAULT_SFX_ROLE_GAIN_DB,
    _export_audio_stems,
    _master_video_encode_options,
    _normalize_delivery_audio,
    _nvenc_video_encode_options,
    _probe_nvenc_ready,
    lock_timeline_to_spoken_wav,
)
from engine.quality_profiles import resolve_quality_profile
from engine.sfx_engine import materialize_episode_sfx
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import (
    OWNER_VOICE_ID,
    is_owner_voice_id,
    load_config as _load_voice_cfg,
    owner_voice_audit_fields,
    require_owner_voice,
    save_config as _save_voice_cfg,
    synthesize_episode,
    voice_outputs_current,
    write_voice_audit_report,
)

from .canvases_and_widgets import (
    apply_shot_transition,
    canonical_photo_card_style,
    compute_widget_bounds,
    detect_white_background_diagram,
    draw_chapter_breadcrumb,
    draw_disclaimer_badge,
    draw_micro_citation,
    draw_section_header,
    radial_zoom_blur_transition,
    render_canvas_backdrop,
    render_widget,
)
from .camera_v23_4 import (
    build_cam_v23_4_params,
    classify_geo_feature_type,
    extract_admin_region,
    hydrate_map_or_globe_trajectories,
    infer_shot_zoom_tier,
    make_trajectory_fn,
    pick_v23_4_camera_mode,
    pick_v23_4_transition,
)
from .geo_accuracy_audit import (
    audit_shot_geo_accuracy,
    strip_forbidden_source_text,
)
from .map_tiles_and_osm import (
    SINGLE_CANONICAL_MAP_LOCK,
    TILE_PROVIDERS,
    _load_esri_globe_mipmaps,
    globe_to_map_handoff,
    prepare_episode_maps,
    project_lonlat_to_frame,
    render_globe_3d_frame,
    render_satellite_map_frame,
    resolve_country_iso_spec,
)
from .photo_crawler import resolve_episode_photos
from .mapeffect_engine import VisualHarmonyCoordinator
from .tactical_war_overlays import detect_tactical_clash_cues, draw_live_timeline_bar
from .tokens import (
    safe_rect as _safe_rect,
    sanitize_card_title,
    smoothstep as _smoothstep,
    summarize_card_caption,
)

ROOT = Path(__file__).resolve().parents[2]
_NUM_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(%|km|m|triệu|tỷ|nghìn|năm|giờ|chuyến|hãng|ngày|tỉnh|lần)?", re.I)


@lru_cache(maxsize=1)
def _natural_earth_land_rings() -> tuple[tuple[float, float, float, float, list[tuple[float, float]]], ...]:
    from .map_tiles_and_osm import _iter_polygon_rings, _load_natural_earth_index
    idx = _load_natural_earth_index()
    seen_ids: set[int] = set()
    out: list[tuple[float, float, float, float, list[tuple[float, float]]]] = []
    for rec in idx.values():
        geom = rec.get("geometry") or {}
        gid = id(geom)
        if gid in seen_ids:
            continue
        seen_ids.add(gid)
        for ring in _iter_polygon_rings(geom):
            if len(ring) < 3:
                continue
            pts = [(float(p[0]), float(p[1])) for p in ring if len(p) >= 2]
            if len(pts) < 3:
                continue
            lons = [p[0] for p in pts]
            lats = [p[1] for p in pts]
            out.append((min(lons), max(lons), min(lats), max(lats), pts))
    return tuple(out)


def _point_in_ne_ring(lon: float, lat: float, pts: list[tuple[float, float]]) -> bool:
    inside = False
    x1, y1 = pts[-1]
    for x2, y2 in pts:
        if ((y2 > lat) != (y1 > lat)) and (lon < (x1 - x2) * (lat - y2) / ((y1 - y2) or 1e-12) + x2):
            inside = not inside
        x1, y1 = x2, y2
    return inside


def _point_on_land_ne(lon: float, lat: float) -> bool:
    for min_x, max_x, min_y, max_y, pts in _natural_earth_land_rings():
        if min_x <= lon <= max_x and min_y <= lat <= max_y and _point_in_ne_ring(lon, lat, pts):
            return True
    return False


def _point_near_land_ne(lon: float, lat: float, tol_deg: float = 0.045) -> bool:
    if _point_on_land_ne(lon, lat):
        return True
    for scale in (0.5, 1.0):
        d = tol_deg * scale
        for dx, dy in ((d, 0.0), (-d, 0.0), (0.0, d), (0.0, -d), (d, d), (d, -d), (-d, d), (-d, -d)):
            if _point_on_land_ne(lon + dx, lat + dy):
                return True
    return False


def _hydrate_mapeffect_surface_and_scale(me_layers: dict[str, Any]) -> None:
    """Hydrate physical dimensions and Natural Earth 10m surface checks on authored coordinates."""
    from .mapeffect_engine.moving_objects_3d import _lookup_3d_spec
    from engine.entity_3d.visual_context import entity_environment

    def _hydrate_item(item: dict[str, Any], aid_key: str, *, osrm_rt: dict[str, Any] | None = None) -> None:
        aid_s = str(item.get(aid_key) or "").strip().lower()
        if aid_s:
            spec_s = _lookup_3d_spec(aid_s) or {}
            if spec_s.get("physical_span_m") and not item.get("physical_span_m"):
                item["physical_span_m"] = float(spec_s["physical_span_m"])
                if spec_s.get("dimensions_source"):
                    item.setdefault("dimensions_source", spec_s["dimensions_source"])
        env = entity_environment({**item, "asset_id": aid_s or item.get("asset_id") or item.get("kind") or ""})
        if env not in {"road", "rail", "sea"} or item.get("surface_verified") is True:
            return
        pts_raw = item.get("points") or item.get("route")
        sample_pts: list[tuple[float, float]] = []
        if isinstance(pts_raw, list) and len(pts_raw) >= 2:
            raw_coords = [(float(p[0]), float(p[1])) for p in pts_raw if isinstance(p, (list, tuple)) and len(p) >= 2]
            if len(raw_coords) >= 2:
                idxs = sorted({0, len(raw_coords) // 4, len(raw_coords) // 2, (3 * len(raw_coords)) // 4, len(raw_coords) - 1})
                sample_pts = [raw_coords[i] for i in idxs]
        elif "lon" in item and "lat" in item:
            sample_pts = [(float(item["lon"]), float(item["lat"]))]
        if not sample_pts:
            return
        if osrm_rt and osrm_rt.get("surface_verified") is True and osrm_rt.get("route_source"):
            item.setdefault("route_source", osrm_rt["route_source"])
            item["surface_verified"] = True
            return
        if env in {"road", "rail"}:
            if all(_point_near_land_ne(ln, lt, 0.045) for ln, lt in sample_pts):
                item.setdefault("route_source", "natural_earth_10m_land_mask")
                item["surface_verified"] = True
        elif env == "sea":
            if any(not _point_on_land_ne(ln, lt) for ln, lt in sample_pts):
                item.setdefault("route_source", "natural_earth_10m_marine_mask")
                item["surface_verified"] = True

    first_rt = (me_layers.get("real_routes") or [None])[0]
    first_rt_d = first_rt if isinstance(first_rt, dict) else None
    for mo in (me_layers.get("moving_objects_3d") or []):
        if isinstance(mo, dict):
            same_rt = first_rt_d if (first_rt_d and mo.get("points") == first_rt_d.get("points")) else None
            _hydrate_item(mo, "asset_id" if mo.get("asset_id") else "kind", osrm_rt=same_rt)
    for rt in (me_layers.get("real_routes") or []):
        if isinstance(rt, dict) and rt.get("vehicle"):
            _hydrate_item(rt, "vehicle", osrm_rt=rt)

    for wc in (me_layers.get("weather") or []):
        if not isinstance(wc, dict):
            continue
        wkind = str(wc.get("kind") or wc.get("preset") or "")
        if wkind in {"may_troi", "may_giong_set", "suong_mu"}:
            wc.setdefault("satellite_clouds_present", False)
        if wkind == "song_bien" and wc.get("surface") != "water":
            w_samples: list[tuple[float, float]] = []
            w_pts = wc.get("points") or []
            if isinstance(w_pts, list) and len(w_pts) >= 3:
                w_samples = [(float(p[0]), float(p[1])) for p in w_pts if isinstance(p, (list, tuple)) and len(p) >= 2]
            elif isinstance(wc.get("center"), (list, tuple)) and len(wc["center"]) >= 2:
                w_samples = [(float(wc["center"][0]), float(wc["center"][1]))]
            elif "lon" in wc and "lat" in wc:
                w_samples = [(float(wc["lon"]), float(wc["lat"]))]
            has_water = any(not _point_on_land_ne(ln, lt) for ln, lt in w_samples)
            if not has_water and w_samples:
                ln0, lt0 = w_samples[0]
                for rad_d in (0.04, 0.10):
                    if any(
                        not _point_on_land_ne(ln0 + rad_d * math.cos(a), lt0 + rad_d * math.sin(a))
                        for a in (k * math.tau / 8.0 for k in range(8))
                    ):
                        has_water = True
                        break
            if has_water:
                wc["surface"] = "water"


def _auto_photo_queries(shot: dict[str, Any], map_layer: dict[str, Any]) -> list[str]:
    try:
        from engine.visual_asset_matcher import build_photo_search_query
        q, _, variants = build_photo_search_query(shot, map_layer=map_layer)
        return [item for item in (q, *variants) if str(item or "").strip()]
    except Exception:
        return []


_SIG_COUNTRY_GAZETTEER: tuple[tuple[str, str, str, str, bool], ...] = (
    (r"việt\s*nam|bắc[\s–-]nam|hà\s*nội|ba\s*đình|nhà\s*quốc\s*hội|tp\.?\s*hcm|sài\s*gòn|đà\s*nẵng|lào\s*cai|hải\s*phòng|lạch\s*huyện|phú\s*quốc|apec.*2027|long\s*thành|tân\s*sơn\s*nhất|cái\s*mép|quảng\s*bình|đồng\s*hới|cha\s*lo|biển\s*đông|hoàng\s*sa|trường\s*sa|thủ\s*thiêm|lộc\s*ninh|tuyên\s*quang|hà\s*giang|an\s*giang|kiên\s*giang|ninh\s*thuận|phước\s*dinh|vĩnh\s*hải|trần\s*đề|ngọc\s*hồi|mỹ\s*đình|đồng\s*bằng\s*sông\s*cửu\s*long|cần\s*giờ|ba\s*lai|ba\s*thắc|cù\s*lao\s*dung|bến\s*tre|tiền\s*giang|sóc\s*trăng|sông\s*tiền|sông\s*hậu|định\s*an|bình\s*khánh|soài\s*rạp|vàm\s*sát|mũi\s*danh\s*vọng|đảo\s*mặt\s*trời", "VNM", "vn", "VIỆT NAM", True),
    (r"trung\s*quốc|côn\s*minh|thượng\s*hải|bắc\s*kinh|vạn\s*lý\s*trường\s*thành|thâm\s*quyến|shenzhen|phúc\s*điền|quảng\s*đông|phúc\s*kiến|đập\s*tam\s*hiệp", "CHN", "cn", "TRUNG QUỐC", False),
    (r"đài\s*loan|taiwan|tân\s*trúc|hsinchu|đài\s*nam|tainan|tsmc", "TWN", "tw", "ĐÀI LOAN", False),
    (r"hàn\s*quốc|south\s*korea|seoul|geoje", "KOR", "kr", "HÀN QUỐC", False),
    (r"campuchia|cambodia|funan\s*techo|kandal|koh\s*thom|kean\s*svay|takeo|\bkep\b|phnom\s*penh|sông\s*bassac|tonle\s*sap|biển\s*hồ|siem\s*reap|chaktomuk", "KHM", "kh", "CAMPUCHIA", False),
    (r"nước\s*lào|\blào\b(?!\s*cai)|viêng\s*chăn|vientiane|cha\s*lo", "LAO", "la", "LÀO", False),
    (r"thái\s*lan|bangkok|suvarnabhumi", "THA", "th", "THÁI LAN", False),
    (r"malaysia|kuala\s*lumpur", "MYS", "my", "MALAYSIA", False),
    (r"singapore", "SGP", "sg", "SINGAPORE", False),
    (r"australia|nước\s*úc|ô[\s-]*xtrây[\s-]*li[\s-]*a|\búc\b|outback|uluru|great\s*dividing|hồ\s*.*eyre|sydney|melbourne|brisbane|canberra|perth|adelaide|tasmania|bờ\s*tây.*úc|bờ\s*đông.*úc", "AUS", "au", "AUSTRALIA", False),
    (r"new\s*zealand|niu\s*di[\s-]*lân|queenstown|auckland|southern\s*alps", "NZL", "nz", "NEW ZEALAND", False),
    (r"thụy\s*sĩ|switzerland|lucerne|\balps\b", "CHE", "ch", "THỤY SĨ", False),
    (r"iceland|ai[\s-]*xơ[\s-]*len|băng\s*đảo", "ISL", "is", "ICELAND", False),
    (r"peru|chancay|lima", "PER", "pe", "PERU", False),
    (r"brazil|brasil|foz\s*do\s*iguaçu|sông\s*paraná", "BRA", "br", "BRAZIL", False),
    (r"paraguay|hernandarias", "PRY", "py", "PARAGUAY", False),
    (r"iran|bandar\s*abbas|qeshm|hormozgan", "IRN", "ir", "IRAN", False),
    (r"\boman\b|musandam|khasab", "OMN", "om", "OMAN", False),
    (r"\buae\b|dubai|abu\s*dhabi|fujairah", "ARE", "ae", "UAE", False),
    (r"ả\s*rập\s*xê\s*út|saudi|riyadh", "SAU", "sa", "Ả RẬP XÊ ÚT", False),
    (r"ấn\s*độ(?!\s*dương)|mumbai|mundra", "IND", "in", "ẤN ĐỘ", False),
    (r"israel|haifa", "ISR", "il", "ISRAEL", False),
    (r"hy\s*lạp|piraeus", "GRC", "gr", "HY LẠP", False),
    (r"đan\s*mạch|denmark|copenhagen|christiansborg", "DNK", "dk", "ĐAN MẠCH", False),
    (r"nước\s*bỉ|\bbỉ\b(?=\s*và|\s*,|\s*-|\s*\.)|của\s*nước\s*bỉ|brussels|berlaymont|baarle[\s-]*hertog|antwerp", "BEL", "be", "BỈ", False),
    (r"nước\s*đức|\bđức\b|magdeburg|sông\s*elbe|mittelland|elbe[\s-]*havel|berlin|sông\s*rhine", "DEU", "de", "ĐỨC", False),
    (r"nước\s*nga|hải\s*quân\s*nga|murmansk|bán\s*đảo\s*kola|giếng\s*khoan\s*kola|kremlin|moscow|yamal|sabetta|chukotka|diomede|\bnga\b\s*[-–,.]|của\s*nga\b|với\s*nga\b|từ\s*nga\b", "RUS", "ru", "NGA", False),
    (r"na\s*uy|norway", "NOR", "no", "NA UY", False),
    (r"hoa\s*kỳ|nước\s*mỹ|bắc\s*mỹ|\bmỹ\b(?!\s*lệ)(?!\s*đình)|new\s*york|manhattan|đập\s*hoover|alaska|nome|washington|capitol|nhà\s*trắng|santa\s*clara|nvidia|silicon\s*valley|san\s*jose|phoenix|arizona", "USA", "us", "HOA KỲ", False),
    (r"ai\s*cập|giza|kim\s*tự\s*tháp|kênh\s*đào\s*suez|\bsuez\b", "EGY", "eg", "AI CẬP", False),
    (r"nam\s*phi|mũi\s*hảo\s*vọng", "ZAF", "za", "NAM PHI", False),
    (r"ukraine|kyiv|kiev|chernobyl|pripyat|merkuri|angara", "UKR", "ua", "UKRAINE", False),
    (r"libya|benghazi|tripoli|bắc\s*phi", "LBY", "ly", "LIBYA", False),
    (r"hà\s*lan|the\s*hague|\bicc\b|baarle[\s-]*nassau|ijsselmeer|afsluitdijk|zuiderzee|wieringermeer|noordoostpolder|flevoland|almere|lelystad|polder|biển\s*bắc", "NLD", "nl", "HÀ LAN", False),
    (r"nước\s*pháp|pheasant|bidasoa|pháp\s*và\s*tây\s*ban\s*nha", "FRA", "fr", "PHÁP", False),
    (r"tây\s*ban\s*nha|pheasant|bidasoa|irun", "ESP", "es", "TÂY BAN NHA", False),
    (r"vương\s*quốc\s*anh|nước\s*anh|xứ\s*wales|anglesey|llanfair|\blondon\b|\banh\b\s+2025", "GBR", "gb", "ANH", False),
    (r"iceland|băng\s*đảo", "ISL", "is", "ICELAND", False),
    (r"nhật\s*bản|tokyo|kansai|osaka", "JPN", "jp", "NHẬT BẢN", False),
    (r"ba\s*lan|poland|warsaw|suwalki", "POL", "pl", "BA LAN", False),
    (r"litva|lithuania|vilnius", "LTU", "lt", "LITVA", False),
    (r"latvia|\briga\b", "LVA", "lv", "LATVIA", False),
    (r"estonia|tallinn", "EST", "ee", "ESTONIA", False),
    (r"belarus|minsk|grodno", "BLR", "by", "BELARUS", False),
    (r"pakistan|islamabad|peshawar|đèo\s*khyber|khyber", "PAK", "pk", "PAKISTAN", False),
    (r"afghanistan|kabul|kandahar|taliban|hindu\s*kush", "AFG", "af", "AFGHANISTAN", False),
)

_SIG_LANDMARK_GAZETTEER: tuple[tuple[str, float, float, float, str, str], ...] = (
    (r"ga\s*ngọc\s*hồi", 105.844, 20.922, 12.6, "GA NGỌC HỒI (HÀ NỘI)", "land"),
    (r"ga\s*thủ\s*thiêm|thủ\s*thiêm", 106.752, 10.785, 12.6, "GA THỦ THIÊM (TP.HCM)", "land"),
    (r"tân\s*sơn\s*nhất", 106.659, 10.818, 12.8, "TÂN SƠN NHẤT", "land"),
    (r"long\s*thành", 107.001, 10.783, 12.6, "SÂN BAY LONG THÀNH", "land"),
    (r"cái\s*mép|thị\s*vải", 107.028, 10.512, 12.4, "CẢNG CÁI MÉP - THỊ VẢI", "port"),
    (r"cảng\s*(?:biển\s*)?hải\s*phòng|lạch\s*huyện", 106.895, 20.812, 8.8, "CẢNG LẠCH HUYỆN · HẢI PHÒNG", "port"),
    (r"đồng\s*bằng\s*sông\s*hồng|châu\s*thổ\s*sông\s*hồng", 106.380, 20.760, 8.2, "ĐỒNG BẰNG SÔNG HỒNG", "port"),
    (r"cống\s*đập\s*ba\s*lai", 106.6780, 10.0780, 15.0, "CỐNG ĐẬP BA LAI · BẾN TRE", "facility"),
    (r"sông\s*ba\s*lai|cù\s*lao\s*an\s*hóa", 106.6650, 10.1050, 12.2, "SÔNG BA LAI · BẾN TRE", "sea"),
    (r"cù\s*lao\s*dung|cửa\s*ba\s*thắc|ba\s*thắc", 106.210, 9.560, 14.2, "CỬA BA THẮC · CÙ LAO DUNG", "facility"),
    (r"ngã\s*ba\s*sông\s*tiền.*sông\s*hậu|sông\s*tiền\s*và\s*sông\s*hậu", 105.236, 10.800, 8.2, "SÔNG TIỀN – SÔNG HẬU", "sea"),
    (r"tiền\s*giang.*bến\s*tre.*sóc\s*trăng", 106.450, 10.050, 8.4, "CHÍN CỬA SÔNG CỬU LONG", "sea"),
    (r"cửa\s*(?:biển\s*)?trần\s*đề.*định\s*an|định\s*an", 106.220, 9.480, 11.8, "CỬA TRẦN ĐỀ – ĐỊNH AN", "sea"),
    (r"phà\s*bình\s*khánh", 106.7605, 10.6730, 15.2, "PHÀ BÌNH KHÁNH · SOÀI RẠP", "facility"),
    (r"cầu\s*cần\s*giờ", 106.768, 10.670, 12.6, "CẦU CẦN GIỜ · SOÀI RẠP", "land"),
    (r"mũi\s*danh\s*vọng", 106.9420, 10.3880, 14.8, "MŨI DANH VỌNG · CẦN GIỜ", "facility"),
    (r"đảo\s*mặt\s*trời|đại\s*lộ\s*thời\s*đại|vịnh\s*tiên", 106.9350, 10.3910, 14.8, "ĐẢO MẶT TRỜI · CẦN GIỜ", "facility"),
    (r"rừng\s*ngập\s*mặn\s*cần\s*giờ|vàm\s*sát", 106.872, 10.485, 12.2, "RỪNG NGẬP MẶN CẦN GIỜ", "land"),
    (r"lấn\s*biển\s*cần\s*giờ|cần\s*giờ", 106.9420, 10.3880, 12.8, "ĐÔ THỊ BIỂN CẦN GIỜ", "port"),
    (r"chaktomuk|phnom\s*penh", 104.938, 11.564, 12.4, "CHAKTOMUK · PHNOM PENH", "land"),
    (r"làng\s*nổi.*tonle\s*sap|siem\s*reap", 103.970, 13.190, 14.5, "LÀNG NỔI · BIỂN HỒ", "facility"),
    (r"sông\s*tonle\s*sap", 104.620, 12.150, 8.2, "SÔNG TONLE SAP · CAMPUCHIA", "sea"),
    (r"biển\s*hồ(?:\s*tonle\s*sap)?|rút\s*nước.*đồng\s*bằng", 104.060, 12.880, 7.8, "BIỂN HỒ TONLE SAP", "sea"),
    (r"lào\s*cai", 103.970, 22.485, 11.8, "LÀO CAI", "land"),
    (r"sân\s*bay\s*(?:quốc\s*tế\s*)?phú\s*quốc|cảng\s*hkqt\s*phú\s*quốc", 103.9931, 10.1697, 13.6, "SÂN BAY QUỐC TẾ PHÚ QUỐC", "facility"),
    (r"(?:tổ\s*hợp\s*)?(?:trung\s*tâm\s*)?hội\s*nghị\s*(?:apec|phía\s*nam)(?:\s*phú\s*quốc)?", 103.9950, 10.1150, 13.0, "TRUNG TÂM HỘI NGHỊ APEC", "facility"),
    (r"lão\s*long\s*đầu|sơn\s*hải\s*quan|bột\s*hải", 119.7918, 39.9675, 13.0, "SƠN HẢI QUAN · LÃO LONG ĐẦU", "facility"),
    (r"bát\s*đạt\s*lĩnh", 116.0169, 40.3597, 12.6, "BÁT ĐẠT LĨNH · BẮC KINH", "facility"),
    (r"gia\s*dục\s*quan|sa\s*mạc\s*gobi|gô-?bi", 98.2147, 39.8017, 9.0, "GIA DỤC QUAN · GOBI", "land"),
    (r"lop\s*nur|lốp\s*nơ|tân\s*cương", 91.0000, 40.5000, 7.2, "LOP NUR · TÂN CƯƠNG", "land"),
    (r"hoàng\s*thổ|sơn\s*tây.*thiểm\s*tây", 111.8000, 39.2000, 9.2, "CAO NGUYÊN HOÀNG THỔ", "land"),
    (r"phú\s*quốc", 103.963, 10.222, 11.4, "ĐẢO PHÚ QUỐC", "port"),
    (r"cha\s*lo", 105.772, 17.682, 11.6, "CỬA KHẨU CHA LO", "land"),
    (r"đồng\s*hới|quảng\s*bình", 106.622, 17.469, 11.2, "QUẢNG BÌNH · ĐỒNG HỚI", "land"),
    (r"đà\s*nẵng", 108.212, 16.054, 12.0, "ĐÀ NẴNG", "land"),
    (r"(?<!tây ban )\bnha\s*trang\b", 109.196, 12.238, 12.0, "NHA TRANG", "land"),
    (r"\bvinh\b|nghệ\s*an", 105.681, 18.679, 11.8, "TP. VINH", "land"),
    (r"thừa\s*thiên\s*huế|\bhuế\b", 107.591, 16.463, 12.0, "TP. HUẾ", "land"),
    (r"trung\s*tâm\s*hành\s*chính\s*hà\s*nội|hà\s*nội", 105.841, 21.028, 12.0, "HÀ NỘI", "land"),
    (r"tp\.?\s*hcm|sài\s*gòn", 106.705, 10.776, 12.2, "TP.HCM", "land"),
    (r"lộc\s*ninh", 106.592, 11.841, 11.4, "LỘC NINH", "land"),
    (r"côn\s*minh", 102.712, 25.041, 11.2, "CÔN MINH", "land"),
    (r"thượng\s*hải|shanghai", 121.473, 31.230, 11.4, "THƯỢNG HẢI", "port"),
    (r"viêng\s*chăn|vientiane", 102.633, 17.975, 11.6, "VIÊNG CHĂN", "land"),
    (r"bangkok", 100.502, 13.756, 11.6, "BANGKOK", "land"),
    (r"kuala\s*lumpur", 101.686, 3.139, 11.6, "KUALA LUMPUR", "land"),
    (r"singapore", 103.820, 1.352, 11.8, "SINGAPORE", "port"),
    (r"chancay", -77.273, -11.589, 12.8, "CẢNG CHANCAY", "port"),
    (r"\blima\b", -77.043, -12.046, 11.6, "LIMA · PERU", "land"),
    (r"vịnh\s*ba\s*tư|hormuz", 56.250, 26.560, 8.6, "EO BIỂN HORMUZ", "sea"),
    (r"bandar\s*abbas", 56.272, 27.183, 11.8, "BANDAR ABBAS", "port"),
    (r"dubai|jebel\s*ali", 55.271, 25.205, 11.8, "DUBAI", "port"),
    (r"ả\s*rập\s*(?:saudi|xê\s*út)", 45.080, 23.880, 6.6, "Ả RẬP SAUDI", "land"),
    (r"rừng\s*peru|amazon|\bperu\b", -75.200, -10.500, 7.4, "PERU · NAM MỸ", "land"),
    (r"\bbrazil\b|nam\s*mỹ", -51.900, -14.200, 6.4, "BRAZIL · NAM MỸ", "land"),
    (r"nam\s*phi", 22.940, -30.560, 6.8, "NAM PHI", "land"),
    (r"kênh\s*đào\s*suez|\bsuez\b", 32.550, 29.967, 10.2, "KÊNH ĐÀO SUEZ", "sea"),
    (r"biển\s*đỏ|bab\s*el-mandeb", 43.350, 12.650, 8.4, "EO BAB EL-MANDEB", "sea"),
    (r"mũi\s*hảo\s*vọng", 18.474, -34.356, 8.2, "MŨI HẢO VỌNG", "sea"),
    (r"malacca", 100.800, 2.500, 8.2, "EO BIỂN MALACCA", "sea"),
    (r"mumbai", 72.878, 19.076, 11.6, "MUMBAI", "port"),
    (r"haifa", 34.990, 32.819, 12.2, "CẢNG HAIFA", "port"),
    (r"piraeus", 23.642, 37.943, 12.2, "CẢNG PIRAEUS", "port"),
    (r"murmansk|\bnsr\b", 33.083, 68.970, 10.4, "MURMANSK · BẮC CỰC", "port"),
    (r"bering", -169.00, 65.80, 6.4, "EO BIỂN BERING", "sea"),
    (r"mariana|challenger", 142.200, 11.350, 6.8, "RÃNH MARIANA", "sea"),
    (r"sống\s*núi.*đại\s*tây\s*dương", -29.50, 25.00, 5.8, "SỐNG NÚI ĐẠI TÂY DƯƠNG", "sea"),
    (r"manhattan|new\s*york", -74.006, 40.713, 12.4, "MANHATTAN · NEW YORK", "land"),
    (r"hoover", -114.738, 36.016, 13.0, "ĐẬP HOOVER", "land"),
    (r"chernobyl|pripyat", 30.057, 51.405, 12.4, "CHERNOBYL · PRIPYAT", "land"),
    (r"giza|kim\s*tự\s*tháp", 31.134, 29.979, 13.0, "KIM TỰ THÁP GIZA", "land"),
    (r"vạn\s*lý\s*trường\s*thành", 116.570, 40.432, 12.8, "VẠN LÝ TRƯỜNG THÀNH", "land"),
    (r"trung\s*tâm\s*thị\s*trấn\s*baarle|khu\s*vực\s*nội\s*địa\s*lồng|tuyến\s*phố\s*mua\s*sắm.*baarle|ngã\s*tư\s*nhà\s*phố.*baarle", 4.9317, 51.4436, 15.0, "BAARLE-HERTOG · NASSAU", "facility"),
    (r"antwerp.*brabant|vùng\s*biên\s*giới.*antwerp", 4.9320, 51.4440, 8.2, "ANTWERP – BẮC BRABANT", "land"),
    (r"baarle", 4.932, 51.444, 12.8, "BAARLE-HERTOG / NASSAU", "land"),
    (r"cảng\s*sydney|nhà\s*hát\s*con\s*sò", 151.2153, -33.8568, 15.0, "CẢNG SYDNEY · AUSTRALIA", "facility"),
    (r"hồ\s*muối.*eyre|lake\s*eyre", 137.350, -28.600, 14.2, "HỒ MUỐI EYRE · AUSTRALIA", "facility"),
    (r"thủ\s*đô\s*canberra|canberra", 149.1280, -35.2980, 11.4, "CANBERRA · AUSTRALIA", "land"),
    (r"outback|uluru", 131.0369, -25.3444, 6.2, "OUTBACK · ULURU", "land"),
    (r"great\s*dividing", 149.800, -32.000, 6.4, "DÃY GREAT DIVIDING", "land"),
    (r"brisbane.*sydney.*melbourne", 150.200, -33.200, 5.9, "BỜ ĐÔNG AUSTRALIA", "land"),
    (r"melbourne", 144.9631, -37.8136, 11.2, "MELBOURNE · AUSTRALIA", "land"),
    (r"brisbane", 153.0251, -27.4698, 11.2, "BRISBANE · AUSTRALIA", "land"),
    (r"perth", 115.8605, -31.9505, 11.2, "PERTH · AUSTRALIA", "land"),
    (r"alice\s*springs", 133.8807, -23.6980, 10.8, "ALICE SPRINGS · OUTBACK", "land"),
    (r"lục\s*địa\s*australia|toàn\s*bộ\s*lục\s*địa\s*australia", 134.500, -25.500, 4.9, "AUSTRALIA", "land"),
    (r"cầu\s*nước\s*magdeburg|thân\s*cầu\s*nước\s*magdeburg|nhịp\s*chính.*sông\s*elbe|đầu\s*cầu.*magdeburg|mặt\s*kênh.*magdeburg", 11.7014, 52.2308, 15.2, "CẦU NƯỚC MAGDEBURG · ĐỨC", "facility"),
    (r"mittelland.*elbe-havel", 11.7050, 52.2250, 12.6, "MITTELLAND – ELBE-HAVEL", "land"),
    (r"berlin.*rhine|hành\s*lang\s*đường\s*thủy.*berlin", 12.4000, 52.3500, 7.2, "HÀNH LANG BERLIN – RHINE", "sea"),
    (r"magdeburg", 11.7014, 52.2308, 12.8, "MAGDEBURG · ĐỨC", "land"),
    (r"little\s*diomede", -168.9470, 65.7580, 14.8, "LITTLE DIOMEDE · ALASKA", "facility"),
    (r"big\s*diomede", -169.0620, 65.7850, 12.8, "BIG DIOMEDE · NGA", "land"),
    (r"cống\s*xả\s*lũ.*afsluitdijk", 5.3370, 53.0730, 15.0, "CỐNG ĐÊ AFSLUITDIJK", "facility"),
    (r"đê\s*biển\s*afsluitdijk|afsluitdijk", 5.1795, 53.0045, 14.2, "ĐÊ BIỂN AFSLUITDIJK · HÀ LAN", "facility"),
    (r"almere|lelystad", 5.2220, 52.3710, 14.6, "ALMERE – LELYSTAD · HÀ LAN", "facility"),
    (r"wieringermeer|noordoostpolder", 5.6800, 52.7100, 12.2, "WIERINGERMEER · POLDER", "land"),
    (r"flevoland", 5.5200, 52.5200, 8.4, "TỈNH FLEVOLAND · HÀ LAN", "land"),
    (r"ijsselmeer|bờ\s*biển\s*phía\s*bắc.*hà\s*lan|polder.*hà\s*lan", 5.3200, 52.7200, 7.6, "HỒ IJSSELMEER · HÀ LAN", "sea"),
    (r"hồ\s*chứa\s*itaipu", -54.4500, -24.8500, 8.0, "HỒ CHỨA ITAIPU · 170 KM", "sea"),
    (r"foz\s*do\s*iguaçu|hernandarias", -54.5950, -25.4150, 12.4, "FOZ DO IGUAÇU – HERNANDARIAS", "land"),
    (r"đập\s*(?:thủy\s*điện\s*)?itaipu|cửa\s*xả\s*lũ.*itaipu|nhà\s*máy\s*thủy\s*điện.*itaipu", -54.5889, -25.4081, 15.0, "ĐẬP THỦY ĐIỆN ITAIPU", "facility"),
    (r"đông\s*nam\s*brazil", -46.6000, -23.5000, 6.2, "ĐÔNG NAM BRAZIL", "land"),
    (r"paraguay", -58.0000, -23.5000, 6.2, "PARAGUAY", "land"),
    (r"nhà\s*ga\s*chính.*kansai|nhà\s*ga\s*t1.*kansai|đê\s*chắn\s*sóng.*kansai", 135.2439, 34.4352, 15.2, "NHÀ GA T1 · SÂN BAY KANSAI", "facility"),
    (r"sky\s*gate\s*bridge", 135.2760, 34.4150, 12.8, "CẦU SKY GATE · OSAKA", "land"),
    (r"kansai|vịnh\s*osaka", 135.2328, 34.4342, 12.8, "SÂN BAY KANSAI · VỊNH OSAKA", "port"),
    (r"pheasant|bidasoa", -1.765, 43.343, 13.2, "ĐẢO PHEASANT · BIDASOA", "land"),
    (r"llanfair|anglesey|wales", -4.203, 53.222, 12.8, "LLANFAIRPG · WALES", "land"),
    (r"\bkola\b", 30.609, 69.396, 11.8, "GIẾNG KHOAN KOLA", "land"),
    (r"iceland|băng\s*đảo", -19.020, 64.963, 7.2, "ICELAND · ĐỊA NHIỆT", "land"),
    (r"tokyo", 139.692, 35.689, 11.6, "TOKYO", "land"),
    # --- Facility / Micro-Structure Precision Gazetteer (Z14–Z16 Esri) ---
    (r"sân\s*bay\s*(?:quốc\s*tế\s*)?gia\s*bình|khu\s*bay.*gia\s*bình|nhà\s*khách\s*vip.*gia\s*bình|gia\s*bình", 106.21083, 21.07389, 14.8, "SÂN BAY GIA BÌNH · BẮC NINH", "facility"),
    (r"sân\s*bay\s*gia\s*lâm|gia\s*lam\s*air", 105.8861, 21.0410, 15.3, "SÂN BAY GIA LÂM", "facility"),
    (r"sân\s*bay\s*(?:quốc\s*tế\s*)?tân\s*sơn\s*nhất|tân\s*sơn\s*nhất|tan\s*son\s*nhat", 106.65186, 10.81879, 14.5, "SÂN BAY TÂN SƠN NHẤT", "facility"),
    (r"sân\s*bay\s*(?:quốc\s*tế\s*)?nội\s*bài|nội\s*bài", 105.80718, 21.22119, 14.5, "SÂN BAY NỘI BÀI", "facility"),
    (r"sân\s*bay\s*(?:quốc\s*tế\s*)?long\s*thành|nhà\s*ga.*long\s*thành|long\s*thành", 107.04528, 10.77250, 14.8, "SÂN BAY LONG THÀNH", "facility"),
    (r"changi|nhà\s*ga\s*t5", 103.99153, 1.36442, 14.2, "SÂN BAY CHANGI · SINGAPORE", "facility"),
    (r"suvarnabhumi", 100.75011, 13.68999, 14.2, "SÂN BAY SUVARNABHUMI · BANGKOK", "facility"),
    (r"đập\s*tam\s*hiệp|tam\s*hiệp|three\s*gorges", 111.0031, 30.8231, 15.0, "ĐẬP TAM HIỆP", "facility"),
    (r"đập\s*hoover|hoover\s*dam", -114.7377, 36.0161, 15.2, "ĐẬP HOOVER", "facility"),
    (r"đập\s*hòa\s*bình", 105.3242, 20.8086, 15.0, "ĐẬP HÒA BÌNH", "facility"),
    (r"đập\s*sơn\s*la", 103.9972, 21.4969, 15.0, "ĐẬP SƠN LA", "facility"),
    (r"cảng\s*cái\s*mép|cái\s*mép(?:\s*[-–]\s*thị\s*vải)?", 107.0147, 10.5067, 15.0, "CẢNG CÁI MÉP", "facility"),
    (r"cảng\s*lạch\s*huyện|lạch\s*huyện", 106.9125, 20.8053, 15.0, "CẢNG LẠCH HUYỆN", "facility"),
    (r"cảng\s*tuas|tuas\s*port", 103.6267, 1.2422, 14.6, "CẢNG TUAS", "facility"),
    (r"đảo\s*pheasant|pheasant\s*island|đảo\s*hội\s*nghị|bidasoa", -1.7652, 43.3435, 15.8, "ĐẢO PHEASANT", "facility"),
    (r"baarle", 4.9295, 51.4418, 14.8, "BAARLE", "facility"),
    (r"tháp\s*eiffel|eiffel", 2.2945, 48.8584, 15.6, "THÁP EIFFEL", "facility"),
    (r"kim\s*tự\s*tháp\s*giza|kim\s*tự\s*tháp", 31.1342, 29.9792, 15.3, "KIM TỰ THÁP GIZA", "facility"),
    (r"ga\s*ngọc\s*hồi", 105.8475, 20.9310, 14.8, "GA NGỌC HỒI", "facility"),
    (r"ga\s*thủ\s*thiêm|nút\s*giao\s*an\s*phú|thủ\s*thiêm", 106.7520, 10.7870, 14.6, "GA THỦ THIÊM", "facility"),
    (r"cầu\s*bạch\s*đằng", 106.7686, 20.8736, 15.0, "CẦU BẠCH ĐẰNG", "facility"),
    (r"cầu\s*tân\s*vũ", 106.8467, 20.8189, 14.8, "CẦU TÂN VŨ - LẠCH HUYỆN", "facility"),
    # --- Additional Specific Sites for 10 Politics & Geopolitics Episodes ---
    (r"đồi\s*capitol|capitol\s*hill|tòa\s*nhà\s*quốc\s*hội\s*(?:mỹ|hoa\s*kỳ)", -77.0090, 38.8899, 15.2, "ĐỒI CAPITOL · WASHINGTON", "facility"),
    (r"nhà\s*trắng|pennsylvania", -77.0365, 38.8977, 15.3, "NHÀ TRẮNG · WASHINGTON", "facility"),
    (r"nhà\s*quốc\s*hội\s*(?:việt\s*nam|ba\s*đình)?(?!(?:\s*(?:mỹ|hoa\s*kỳ)))|quảng\s*trường\s*ba\s*đình|trụ\s*sở\s*chính\s*phủ|ba\s*đình", 105.8369, 21.0369, 15.4, "NHÀ QUỐC HỘI · BA ĐÌNH", "facility"),
    (r"trung\s*tâm\s*hội\s*nghị\s*quốc\s*gia|mỹ\s*đình", 105.7867, 21.0067, 15.0, "TT HỘI NGHỊ QUỐC GIA", "facility"),
    (r"phước\s*dinh|ninh\s*thuận\s*1", 109.0086, 11.4481, 14.8, "PHƯỚC DINH · NINH THUẬN 1", "facility"),
    (r"vĩnh\s*hải|ninh\s*thuận\s*2", 109.1900, 11.7100, 14.8, "VĨNH HẢI · NINH THUẬN 2", "facility"),
    (r"trần\s*đề|cửa\s*biển\s*trần\s*đề", 106.2080, 9.4860, 12.6, "CẢNG TRẦN ĐỀ · SÓC TRĂNG", "port"),
    (r"christiansborg|copenhagen", 12.5799, 55.6763, 15.2, "CHRISTIANSBORG · COPENHAGEN", "facility"),
    (r"berlaymont|brussels", 4.3826, 50.8437, 15.2, "ỦY BAN CHÂU ÂU · BRUSSELS", "facility"),
    (r"bộ\s*tư\s*pháp\s*mỹ", -77.0247, 38.8929, 15.2, "BỘ TƯ PHÁP HOA KỲ", "facility"),
    (r"bộ\s*thương\s*mại\s*mỹ|herbert\s*c\.\s*hoover", -77.0329, 38.8942, 15.2, "BỘ THƯƠNG MẠI HOA KỲ", "facility"),
    (r"nvidia|santa\s*clara", -121.9647, 37.3708, 15.3, "TRỤ SỞ NVIDIA · CALIFORNIA", "facility"),
    (r"thung\s*lũng\s*silicon|san\s*jose", -121.9300, 37.3600, 12.2, "SILICON VALLEY", "land"),
    (r"vịnh\s*marina|marina\s*bay", 103.8603, 1.2834, 12.6, "VỊNH MARINA · SINGAPORE", "port"),
    (r"koh\s*thom|sông\s*bassac", 105.0750, 11.1150, 14.8, "KÊNH FUNAN · KOH THOM", "facility"),
    (r"kean\s*svay", 105.0500, 11.5150, 14.8, "KEAN SVAY · KANDAL", "facility"),
    (r"\bkep\b|takeo|tuyến\s*kênh\s*151", 104.3167, 10.4833, 8.2, "KANDAL – TAKEO – KEP", "land"),
    (r"hà\s*giang|tuyên\s*quang", 105.1200, 22.3500, 7.8, "TUYÊN QUANG – HÀ GIANG", "land"),
    (r"an\s*giang|kiên\s*giang|tứ\s*giác\s*long\s*xuyên", 104.9500, 10.3500, 7.6, "AN GIANG – PHÚ QUỐC", "land"),
    (r"đồng\s*bằng\s*sông\s*cửu\s*long|sông\s*hậu|cửu\s*long", 105.7500, 10.0300, 7.2, "ĐỒNG BẰNG SÔNG CỬU LONG", "land"),
    (r"vịnh\s*đà\s*nẵng", 108.2022, 16.0700, 12.4, "VỊNH ĐÀ NẴNG", "land"),
    (r"thâm\s*quyến|phúc\s*điền|vịnh\s*thâm\s*quyến", 114.0579, 22.5329, 15.0, "THÂM QUYẾN · TRUNG QUỐC", "facility"),
    (r"đông\s*nam\s*á", 104.0, 14.5, 5.2, "ĐÔNG NAM Á", "sea"),
    (r"kremlin|quảng\s*trường\s*đỏ|moscow", 37.6173, 55.7520, 12.8, "ĐIỆN KREMLIN · MOSCOW", "land"),
    (r"the\s*hague|\bicc\b|tòa\s*hình\s*sự\s*quốc\s*tế", 4.3247, 52.1047, 15.2, "TÒA ICC · THE HAGUE", "facility"),
    (r"kyiv|đông\s*âu", 30.5234, 50.4501, 7.2, "KYIV · ĐÔNG ÂU", "land"),
    (r"cảng\s*benghazi|benghazi", 20.0667, 32.1167, 11.4, "CẢNG BENGHAZI · LIBYA", "facility"),
    (r"vịnh\s*benghazi|bờ\s*(?:biển\s*)?bắc\s*phi|libya", 20.0667, 32.1167, 8.6, "BENGHAZI · BẮC PHI", "land"),
    (r"địa\s*trung\s*hải", 21.0000, 34.5000, 7.2, "ĐỊA TRUNG HẢI", "sea"),
    (r"biển\s*đen", 30.8000, 44.6000, 6.2, "BIỂN ĐEN", "sea"),
    (r"hành\s*lang\s*suwalki|thị\s*trấn\s*suwalki|suwalki", 23.1200, 54.1500, 9.8, "HÀNH LANG SUWALKI · 65 KM", "land"),
    (r"kaliningrad", 20.4522, 54.7104, 8.8, "KALININGRAD · NGA", "facility"),
    (r"vilnius", 25.2797, 54.6872, 10.4, "VILNIUS · LITVA", "land"),
    (r"\briga\b", 24.1052, 56.9496, 10.4, "RIGA · LATVIA", "land"),
    (r"tallinn", 24.7536, 59.4370, 10.4, "TALLINN · ESTONIA", "land"),
    (r"belarus|grodno", 23.8258, 53.6884, 8.8, "BIÊN GIỚI BELARUS", "land"),
    (r"đèo\s*khyber|khyber", 71.1489, 34.0952, 13.4, "ĐÈO KHYBER", "facility"),
    (r"đường\s*durand|biên\s*giới\s*durand|durand|hindu\s*kush", 70.1000, 33.8000, 8.8, "ĐƯỜNG BIÊN GIỚI DURAND", "land"),
    (r"\bkabul\b", 69.2075, 34.5553, 10.4, "KABUL · AFGHANISTAN", "land"),
    (r"islamabad", 73.0479, 33.6844, 10.4, "ISLAMABAD · PAKISTAN", "land"),
    (r"kandahar", 65.7101, 31.6289, 9.6, "KANDAHAR · AFGHANISTAN", "land"),
    (r"khasab|musandam", 56.2496, 26.1856, 14.6, "CẢNG KHASAB · OMAN", "facility"),
    (r"qeshm|hormozgan", 55.9000, 26.8500, 8.2, "KHASAB – ĐẢO QESHM", "sea"),
    (r"diomede|hai\s*đảo\s*diomede", -168.9950, 65.7720, 12.6, "ĐẢO DIOMEDE · BERING", "port"),
    (r"yamal|sabetta|biển\s*kara", 72.0700, 71.2700, 7.6, "CẢNG YAMAL · BẮC CỰC", "port"),
    (r"geoje", 128.6214, 34.8806, 14.8, "XƯỞNG TÀU GEOJE · HÀN QUỐC", "facility"),
    (r"nome\b|alaska", -165.4064, 64.5011, 12.0, "NOME · ALASKA", "land"),
    (r"bắc\s*bán\s*cầu", 10.0000, 48.0000, 3.0, "BẮC BÁN CẦU", "land"),
    (r"cực\s*bắc|xuyên\s*bắc\s*cực", 95.0000, 67.0000, 4.8, "BẮC CỰC · ĐẠI DƯƠNG", "sea"),
    (r"tsmc\s*arizona|phoenix|arizona", -112.1553, 33.7603, 15.0, "TSMC ARIZONA · HOA KỲ", "facility"),
    (r"tân\s*trúc|hsinchu", 121.0103, 24.7736, 15.0, "TSMC TÂN TRÚC · ĐÀI LOAN", "facility"),
    (r"đài\s*nam|tainan", 120.2750, 23.1110, 14.8, "KHU CHIP ĐÀI NAM", "facility"),
    (r"chuỗi\s*đảo\s*thứ\s*nhất|miyako|bashi", 121.6000, 23.8000, 6.8, "CHUỖI ĐẢO THỨ NHẤT", "sea"),
    (r"eo\s*biển\s*đài\s*loan|đảo\s*đài\s*loan", 119.8000, 24.3000, 7.2, "EO BIỂN ĐÀI LOAN", "sea"),
    (r"hoàng\s*sa", 112.00, 16.50, 7.6, "HOÀNG SA (VN)", "arch"),
    (r"trường\s*sa", 114.20, 9.80, 7.4, "TRƯỜNG SA (VN)", "arch"),
    (r"\bmilan\b|mi-lan", 9.1900, 45.4642, 11.4, "MILAN · Ý", "land"),
    (r"\blugano\b", 8.9511, 46.0037, 11.4, "LUGANO · THỤY SĨ", "land"),
    (r"eo\s*(?:biển\s*)?gibraltar|\bgibraltar\b|gi-bran-ta", -5.3497, 36.1512, 12.6, "GIBRALTAR", "port"),
    (r"ma-?rốc|\bmorocco\b|tangier", -5.8000, 35.7600, 9.6, "MA-RỐC · BẮC PHI", "land"),
    (r"cape\s*town|kếp\s*tao", 18.4241, -33.9249, 10.8, "CAPE TOWN · NAM PHI", "port"),
    (r"tristan\s*da\s*cunha|edinburgh\s*of\s*the\s*seven\s*seas", -12.3114, -37.0675, 11.6, "TRISTAN DA CUNHA", "port"),
    (r"svalbard|xvan-?bát|longyearbyen", 15.6267, 78.2232, 9.2, "SVALBARD · BẮC CỰC", "land"),
    (r"\boslo\b|tromsø|na\s*uy", 10.7522, 59.9139, 9.4, "OSLO · NA UY", "land"),
    (r"bang\s*men|\bmaine\b", -68.9722, 44.6939, 8.6, "MAINE · ĐÔNG BẮC MỸ", "land"),
    (r"sông\s*(?:hudson|hắt-xơn)|\bhudson\b", -73.7562, 42.6526, 9.4, "SÔNG HUDSON · NEW YORK", "sea"),
    (r"\bshibuya\b", 139.7004, 35.6595, 13.2, "SHIBUYA · TOKYO", "facility"),
    (r"\byokohama\b", 139.6380, 35.4437, 11.4, "YOKOHAMA · NHẬT BẢN", "port"),
    (r"\bnagano\b|na-ga-nô", 138.1942, 36.6485, 10.6, "NAGANO · NHẬT BẢN", "land"),
    (r"\bhokkaido\b|hốc-cai-đô", 141.3545, 43.0618, 8.6, "HOKKAIDO · NHẬT BẢN", "land"),
    (r"\blondon\b|luân\s*đôn|big\s*ben", -0.1246, 51.5007, 11.6, "LONDON · ANH", "land"),
    (r"\bgreenwich\b", -0.0005, 51.4769, 13.0, "GREENWICH · 0°", "facility"),
    (r"\bparis\b", 2.3522, 48.8566, 11.6, "PARIS · PHÁP", "land"),
    (r"\bgeneva\b|\bcern\b|thụy\s*sĩ", 6.1432, 46.2044, 10.8, "GENEVA · THỤY SĨ", "land"),
    (r"\bmiami\b", -80.1918, 25.7617, 11.4, "MIAMI · FLORIDA", "port"),
    (r"la\s*paz|el\s*alto", -68.1193, -16.4897, 11.6, "LA PAZ · BOLIVIA", "land"),
    (r"\bandes\b", -68.5000, -16.5000, 6.2, "DÃY ANDES · NAM MỸ", "land"),
    (r"\banchorage\b", -149.9003, 61.2181, 10.4, "ANCHORAGE · ALASKA", "land"),
    (r"\bwhittier\b|uýt-ti-ơ|begich", -148.6838, 60.7731, 13.4, "WHITTIER · ALASKA", "facility"),
    (r"\brjukan\b|ri-u-can|vestfjord", 8.5944, 59.8789, 13.0, "RJUKAN · NA UY", "facility"),
    (r"\bmalmö\b|\bmalmo\b|man-mơ", 13.0038, 55.6050, 11.4, "MALMÖ · THỤY ĐIỂN", "port"),
    (r"\bpeberholm\b|ø?resund|ô-rê-xun", 12.7530, 55.5960, 13.0, "PEBERHOLM · ØRESUND", "facility"),
    (r"cô-pen-ha-gen", 12.5683, 55.6761, 11.4, "COPENHAGEN · ĐAN MẠCH", "port"),
    (r"\bmanaus\b|ma-na-út", -60.0217, -3.1190, 11.4, "MANAUS · AMAZON", "port"),
    (r"porto\s*velho", -63.9004, -8.7619, 10.6, "PORTO VELHO · BR-319", "land"),
    (r"santar[eé]m", -54.7083, -2.4430, 10.2, "SANTARÉM · AMAZON", "port"),
    (r"đại\s*tây\s*dương|bel[eé]m", -48.5024, -1.4558, 6.4, "CỬA SÔNG AMAZON · ĐẠI TÂY DƯƠNG", "sea"),
    (r"\b(?:yemen|djibouti)\b", 43.3500, 12.6500, 8.4, "BAB EL-MANDEB · BIỂN ĐỎ", "sea"),
    (r"biển\s*đông", 112.80, 13.60, 6.0, "BIỂN ĐÔNG", "sea"),
    (r"đông\s*nam\s*á|việt\s*nam", 106.80, 15.80, 5.8, "VIỆT NAM", "land"),
)

_SOVEREIGNTY_BOILERPLATE_RE = re.compile(
    r"(?:hiển\s*thị|giữ\s*rõ|bao\s*trọn|cùng\s*đầy\s*đủ)[^.!?]{0,120}(?:hoàng\s*sa|trường\s*sa)[^.!?]*",
    re.I,
)
_COMPARISON_CLAUSE_RE = re.compile(
    r"(?:tuyệt\s*đối\s*không|không\s*phải|không\s*chuyển|không\s*gắn|không\s*hiển\s*thị|so\s*với|dài\s*bằng|rộng\s*(?:bằng|ngang)|gần\s*gấp|bé\s*hơn|gấp\s+\d+\s+lần|lớn\s+hơn\s+cả|(?:ngay\s*sát|giáp\s*biên\s*giới|sát\s*cạnh)\s*việt\s*nam)[^.!?\n;—–]*",
    re.I,
)


def _match_signature_countries(
    text: str,
    map_layer: dict[str, Any],
    *,
    trusted_map_data: bool = False,
    fallback_vnm: bool = True,
) -> list[dict[str, Any]]:
    low = " ".join(str(text or "").lower().split())
    seen_iso: set[str] = set()
    out: list[dict[str, Any]] = []
    if trusted_map_data:
        for c in map_layer.get("countries") or []:
            if not isinstance(c, dict):
                continue
            iso3 = str(c.get("ne_iso_a3") or "").strip().upper()
            iso2 = str(c.get("flag_iso2") or "").strip().lower()
            qname = str(c.get("name") or c.get("display_name") or "").strip()
            if iso3 and iso3 not in seen_iso:
                seen_iso.add(iso3)
                out.append({
                    "id": iso3,
                    "label": str(c.get("display_name") or qname or iso3).upper(),
                    "ne_iso_a3": iso3,
                    "flag_iso2": iso2,
                    "flag_fill": True,
                    **({"include_sovereign_archipelagos": True} if iso3 == "VNM" or iso2 == "vn" else {}),
                })
    for pat, iso3, iso2, label, inc_sov in _SIG_COUNTRY_GAZETTEER:
        if iso3 not in seen_iso and re.search(pat, low):
            seen_iso.add(iso3)
            out.append({
                "id": iso3,
                "label": label,
                "ne_iso_a3": iso3,
                "flag_iso2": iso2,
                "flag_fill": True,
                **({"include_sovereign_archipelagos": True} if inc_sov else {}),
            })
    if not out and fallback_vnm:
        out.append({
            "id": "VNM", "label": "VIỆT NAM", "ne_iso_a3": "VNM",
            "flag_iso2": "vn", "flag_fill": True, "include_sovereign_archipelagos": True,
        })
    return out


def _match_signature_landmarks(text: str, pins_all: list[dict[str, Any]]) -> list[dict[str, Any]]:
    low = " ".join(str(text or "").lower().split())
    found: list[dict[str, Any]] = []
    seen_lbl: set[str] = set()
    for pat, lon, lat, z_close, label, kind in _SIG_LANDMARK_GAZETTEER:
        if re.search(pat, low) and label not in seen_lbl:
            seen_lbl.add(label)
            found.append({"lon": lon, "lat": lat, "close_zoom": z_close, "label": label, "kind": kind, "id": f"lm_{len(found)}"})
    for p in pins_all:
        lbl = str(p.get("label") or "").strip().upper()
        if lbl and lbl not in seen_lbl:
            seen_lbl.add(lbl)
            found.append({"lon": float(p["lon"]), "lat": float(p["lat"]), "close_zoom": 10.8, "label": lbl, "kind": "land", "id": f"pin_{len(found)}"})
    found.sort(key=lambda item: (0 if item.get("kind") == "facility" else (1 if item.get("kind") != "arch" else 2)))
    return found


def _infer_episode_transport_domain(low_all: str, ep_id_low: str) -> str:
    """Return strict default transport domain for an episode, or '' if non-transport."""
    if re.search(r"ep_series_bm|loài\s*người\s*biến\s*mất", f"{ep_id_low} {low_all}"):
        return ""
    if re.search(r"ep_series_mt|mặt\s*trời\s*tắt", f"{ep_id_low} {low_all}"):
        return ""
    if re.search(r"ep_series_dd|đại\s*dương\s*(?:tụt|rút)", f"{ep_id_low} {low_all}"):
        return ""
    if re.search(r"baarle|pheasant|bidasoa|8\s*tỷ|đào\s*hố|kola|nơi\s*hẹp\s*nhất|ep_viral_geo_", f"{ep_id_low} {low_all}"):
        return ""
    if re.search(r"tiêm\s*kích|chiến\s*đấu\s*cơ|không\s*kích", low_all):
        return "vebay_mil_fighter_jet"
    if re.search(r"tên\s*lửa\s*đẩy|bệ\s*phóng", low_all):
        return "vebay_space_launch_rocket"
    if re.search(r"tên\s*lửa\s*(?:hành\s*trình|đạn\s*đạo|tấn\s*công)", low_all):
        return "vebay_mil_cruise_missile"
    if re.search(r"đường\s*sắt|tàu\s*cao\s*tốc|khổ\s*1\.?435|ga\s*ngọc\s*hồi|xuyên\s*á", low_all):
        return "vebay_veh_highspeed_train"
    if re.search(r"tàu\s*chở\s*dầu|dầu\s*mỏ|khí\s*hóa\s*lỏng|hormuz", low_all):
        return "vebay_veh_oil_tanker"
    if re.search(r"tàu\s*sân\s*bay|hàng\s*không\s*mẫu\s*hạm", low_all):
        return "vebay_mil_aircraft_carrier"
    if re.search(r"siêu\s*cảng|cảng\s*nước\s*sâu|tàu\s*container|tuyến\s*biển|hàng\s*hải|chancay|cái\s*mép|lạch\s*huyện|imec|murmansk", low_all):
        return "vebay_veh_container_ship"
    if re.search(r"sân\s*bay|hãng\s*bay|chuyến\s*bay|đường\s*băng|long\s*thành|tân\s*sơn\s*nhất", low_all):
        return "vebay_veh_passenger_airliner"
    return ""


def _pick_shot_vehicle_and_prop(
    sh_low: str,
    low_all: str,
    ep_id_low: str,
    ep_vehicle: str,
    hero_kind: str,
) -> tuple[str, str]:
    """Strictly match 3D vehicle + diorama prop to the exact shot & episode context."""
    # Non-transport series: attach thematic diorama props and only allow specialized sub/satellite where explicitly scripted
    if re.search(r"ep_series_bm|loài\s*người\s*biến\s*mất", f"{ep_id_low} {low_all}"):
        if "hoover" in sh_low:
            return "", "vebay_infra_hydro_dam"
        if re.search(r"chernobyl|hạt\s*nhân|nhà\s*máy\s*điện", sh_low):
            return "", "vebay_infra_nuclear_geothermal"
        if re.search(r"kim\s*tự\s*tháp|giza", sh_low):
            return "", "vebay_landmark_pyramid"
        if re.search(r"rừng|cây\s*xanh|bao\s*phủ", sh_low):
            return "", "vebay_env_tree_cluster"
        if re.search(r"manhattan|thành\s*phố|tòa\s*nhà|mất\s*điện", sh_low):
            return "", "vebay_infra_apartment_tower"
        return "", ""

    if re.search(r"ep_series_mt|mặt\s*trời\s*tắt", f"{ep_id_low} {low_all}"):
        if re.search(r"3\.?000\s*m|đáy\s*biển|thủy\s*nhiệt|tầng\s*sâu", sh_low):
            return "vebay_veh_deepsea_sub", ""
        if re.search(r"iceland|địa\s*nhiệt", sh_low):
            return "", "vebay_infra_nuclear_geothermal"
        if re.search(r"băng|tuyết|-73|đóng\s*băng|đông\s*cứng", sh_low):
            return "", "vebay_env_iceberg"
        return "", ""

    if re.search(r"ep_series_dd|đại\s*dương\s*(?:tụt|rút)", f"{ep_id_low} {low_all}"):
        if re.search(r"mariana|challenger|11\.?000|tàu\s*lặn", sh_low):
            return "vebay_veh_deepsea_sub", ""
        if re.search(r"cá\s*voi", sh_low):
            return "vebay_bio_blue_whale", ""
        if re.search(r"núi\s*lửa|sống\s*núi", sh_low):
            return "", "vebay_env_volcano_mountain"
        return "", ""

    if re.search(r"baarle|ep_master_09", f"{ep_id_low} {low_all}"):
        return "", "vebay_infra_brick_townhouses"
    if re.search(r"pheasant|bidasoa|ep_new_01|ep_master_10", f"{ep_id_low} {low_all}"):
        return "", "vebay_infra_brick_townhouses"
    if re.search(r"llanfair|anglesey|ep_new_02", f"{ep_id_low} {low_all}"):
        if re.search(r"nhà\s*ga|tàu\s*hỏa|đường\s*sắt", sh_low):
            return "vebay_veh_highspeed_train", "vebay_infra_rail_station"
        return "", "vebay_infra_brick_townhouses"
    if re.search(r"8\s*tỷ|ep_master_11", f"{ep_id_low} {low_all}"):
        return "", "vebay_infra_apartment_tower"
    if re.search(r"đào\s*hố|kola|ep_master_12", f"{ep_id_low} {low_all}"):
        return "", "vebay_infra_drill_rig"
    if re.search(r"nơi\s*hẹp\s*nhất|ep_new_03", f"{ep_id_low} {low_all}"):
        if re.search(r"cửa\s*khẩu|cha\s*lo|xe\s*tải", sh_low):
            return "vebay_veh_heavy_truck", "vebay_infra_tunnel_portal"
        return "", ""

    # Per-shot explicit transport/military matching (overrides episode fallback!)
    if re.search(r"tiêm\s*kích|máy\s*bay\s*chiến\s*đấu|chiến\s*đấu\s*cơ", sh_low):
        return "vebay_mil_fighter_jet", ""
    if re.search(r"tên\s*lửa\s*(?:hành\s*trình|đạn\s*đạo|tấn\s*công)", sh_low):
        return "vebay_mil_cruise_missile", ""
    if re.search(r"tên\s*lửa\s*đẩy|bệ\s*phóng", sh_low):
        return "vebay_space_launch_rocket", ""
    if re.search(r"vệ\s*tinh\s*(?:nhân\s*tạo|liên\s*lạc|địa\s*tĩnh|gps)|phóng\s*vệ\s*tinh|quỹ\s*đạo\s*(?:trái\s*đất|thấp)|trạm\s*vũ\s*trụ", sh_low):
        return "vebay_space_satellite", ""
    if re.search(r"tàu\s*sân\s*bay|hàng\s*không\s*mẫu\s*hạm", sh_low):
        return "vebay_mil_aircraft_carrier", ""
    if re.search(r"tàu\s*chiến|khu\s*trục|hải\s*quân|phong\s*tỏa|hạm\s*đội|quân\s*sự", sh_low):
        return "vebay_mil_naval_destroyer", "vebay_fx_hud_ring" if "phong" in sh_low else ""
    if re.search(r"tàu\s*chở\s*dầu|dầu\s*mỏ|thùng\s*dầu|khí\s*hóa\s*lỏng|\blng\b|eo\s*biển\s*hormuz", sh_low):
        return "vebay_veh_oil_tanker", ""
    if re.search(r"sân\s*bay|hãng\s*bay|chuyến\s*bay|đường\s*băng|long\s*thành|tân\s*sơn\s*nhất", sh_low):
        return "vebay_veh_passenger_airliner", "vebay_infra_airport_tower"
    if re.search(r"tàu\s*container|siêu\s*cảng|cảng\s*nước\s*sâu|cảng\s*biển|cảng\s*hàng|cái\s*mép|lạch\s*huyện|chancay|cần\s*giờ|suez|mũi\s*hảo\s*vọng|hàng\s*hải|tuyến\s*biển|murmansk", sh_low):
        return "vebay_veh_container_ship", "vebay_infra_port_crane"
    if re.search(r"đường\s*sắt|tàu\s*cao\s*tốc|khổ\s*1\.?435|nhà\s*ga|\b23\s*ga\b|ngọc\s*hồi|thủ\s*thiêm|tuyến\s*tàu", sh_low):
        return "vebay_veh_highspeed_train", "vebay_infra_rail_station"
    if re.search(r"xe\s*tải|logistics|đường\s*bộ|cửa\s*khẩu", sh_low):
        return "vebay_veh_heavy_truck", ""

    if hero_kind == "arch":
        return "", ""
    if ep_vehicle == "vebay_veh_highspeed_train":
        return "vebay_veh_highspeed_train", "vebay_infra_rail_station"
    if ep_vehicle in {"vebay_veh_oil_tanker", "vebay_veh_container_ship"}:
        return ep_vehicle, ""
    return ep_vehicle, ""


def _build_signature_routes(
    low_all: str,
    ep_landmarks: list[dict[str, Any]],
    ep_vehicle: str,
    map_layer: dict[str, Any],
    *,
    trusted_map_data: bool = False,
) -> list[dict[str, Any]]:
    if trusted_map_data and map_layer.get("routes"):
        out_r = []
        for rt in map_layer.get("routes") or []:
            pts = rt.get("points") or []
            if isinstance(rt, dict) and len(pts) >= 2:
                out_r.append({
                    "points": pts,
                    "color": rt.get("color") or "gold",
                    "white_core": True,
                    "moving_arrows": True,
                    **({"vehicle": ep_vehicle} if ep_vehicle else {}),
                })
        if out_r:
            return out_r

    veh_kw = {"vehicle": ep_vehicle} if ep_vehicle else {}
    # Geographic corridors (rails, shipping, canals, mountain ranges, rivers, coastal belts)
    corridors: tuple[tuple[str, list[list[float]], str, str, bool, bool], ...] = (
        (r"bắc[\s–-]nam|ngọc\s*hồi.*thủ\s*thiêm|1\.?541\s*km", [[105.841, 21.028], [105.681, 18.679], [107.591, 16.463], [108.212, 16.054], [109.196, 12.238], [106.752, 10.785]], "vebay_veh_highspeed_train", "amber", True, False),
        (r"(?:đường\s*sắt|tuyến\s*ray).*(?:lào\s*cai.*hải\s*phòng|lạch\s*huyện)|lào\s*cai.*hải\s*phòng", [[103.970, 22.485], [105.200, 21.310], [105.841, 21.028], [106.310, 20.937], [106.895, 20.812]], "vebay_veh_highspeed_train", "amber", True, False),
        (r"xuyên\s*á|lộc\s*ninh", [[106.705, 10.776], [106.592, 11.841], [100.502, 13.756], [101.686, 3.139], [103.820, 1.352]], "vebay_veh_highspeed_train", "amber", True, False),
        (r"tam\s*giác.*long\s*thành|long\s*thành.*cái\s*mép", [[106.659, 10.818], [107.001, 10.783], [107.028, 10.512]], ep_vehicle, "amber", True, False),
        (r"hormuz", [[51.400, 26.250], [56.250, 26.560], [59.800, 24.400], [64.400, 21.500]], "vebay_veh_oil_tanker", "amber", True, False),
        (r"chancay", [[-77.273, -11.589], [-102.000, -5.500], [-142.000, 4.500]], "vebay_veh_container_ship", "cyan", True, False),
        (r"\bimec\b|hành\s*lang\s*kinh\s*tế\s*ấn\s*độ", [[72.878, 19.076], [58.800, 23.600], [55.271, 25.205], [46.700, 24.700], [34.990, 32.819], [23.642, 37.943]], "vebay_veh_container_ship", "cyan", True, False),
        (r"tuyến\s*(?:hàng\s*hải\s*)?(?:xuyên\s*)?bắc\s*cực|xuyên\s*bắc\s*cực|murmansk.*bering", [[33.080, 68.970], [72.070, 71.270], [135.000, 72.500], [-169.000, 65.800]], "vebay_veh_container_ship", "cyan", True, False),
        (r"apec.*phú\s*quốc", [[105.841, 21.028], [108.212, 16.054], [103.963, 10.222]], "vebay_veh_passenger_airliner", "amber", True, False),
        (r"great\s*dividing|bờ\s*đông\s*australia|brisbane.*melbourne|95%.*dân", [[153.025, -27.470], [151.215, -33.857], [149.128, -35.298], [144.963, -37.814]], "", "amber", True, False),
        (r"outback|australia", [[151.215, -33.857], [141.450, -31.950], [137.350, -28.600], [131.037, -25.344]], "", "red", False, True),
        (r"tonle\s*sap|chaktomuk|biển\s*hồ", [[104.920, 11.560], [104.700, 12.180], [104.450, 12.550], [103.980, 12.880], [103.840, 13.220]], "", "cyan", True, False),
        (r"funan\s*techo|kandal.*takeo.*kep", [[105.050, 11.515], [105.075, 11.115], [104.780, 10.950], [104.580, 10.620], [104.317, 10.483]], "", "amber", True, False),
        (r"magdeburg|mittelland|elbe[\s-]*havel", [[11.350, 52.230], [11.701, 52.231], [12.150, 52.320]], "", "cyan", True, False),
        (r"afsluitdijk|ijsselmeer|flevoland", [[5.040, 52.940], [5.180, 53.005], [5.337, 53.073]], "", "cyan", True, False),
        (r"itaipu|paraná|foz\s*do\s*iguaçu", [[-54.300, -24.100], [-54.450, -24.850], [-54.589, -25.408]], "", "cyan", True, False),
        (r"baarle", [[4.9180, 51.4350], [4.9317, 51.4436], [4.9460, 51.4510]], "", "amber", False, True),
        (r"gia\s*bình|sông\s*đuống|tứ\s*liên", [[105.840, 21.050], [106.020, 21.060], [106.220, 21.060]], "", "amber", True, False),
        (r"diomede|bering", [[-169.062, 65.785], [-168.995, 65.772], [-168.947, 65.758]], "", "red", False, True),
    )
    for pat, pts, veh, col_name, mov_arr, is_dash in corridors:
        if re.search(pat, low_all):
            out: dict[str, Any] = {
                "points": pts,
                "color": col_name,
                "white_core": True,
                "moving_arrows": mov_arr,
                "dashed": is_dash,
            }
            if veh:
                out["vehicle"] = veh
            return [out]

    if not ep_vehicle:
        return []
    allowed_kinds = {"land", "port"} if ep_vehicle in {"vebay_veh_highspeed_train", "vebay_veh_heavy_truck"} else (
        {"sea", "port"} if ep_vehicle in {"vebay_veh_container_ship", "vebay_veh_oil_tanker", "vebay_mil_naval_destroyer", "vebay_mil_aircraft_carrier", "vebay_veh_deepsea_sub"} else {"land", "port", "sea"}
    )
    pts_fallback = [[lm["lon"], lm["lat"]] for lm in ep_landmarks if lm.get("kind") in allowed_kinds][:4]
    if len(pts_fallback) >= 2:
        return [{"points": pts_fallback, "color": "gold", "white_core": True, **veh_kw}]
    return []


_BIG_STAT_PAT = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(%|m³|m²|°c|(?:triệu\s*km\s*(?:vuông|²|2)|tr\.?\s*km\s*(?:vuông|²|2)|km\s*(?:vuông|²|2)|km\s*(?:/\s*(?:h|giờ)|một\s*giờ)|km/h|km|mét\s*khối|triệu\s*(?:lượt\s*)?khách|triệu\s*dân|triệu\s*tấn|triệu\s*tỷ|triệu\s*euro|tỷ\s*usd|tỷ\s*đô|tỷ\s*đồng|tỷ\s*euro|nghìn\s*tỷ|ngàn\s*tỷ|tỷ|triệu|nghìn|ngàn|megawatt|milimet|hertz|độ\s*c|độ|đầu\s*đạn|mét|ha|tấn|mảnh|cửa|ga|tỉnh|tổ|mm|nm|gw|mw|hz|m|năm|giờ|tháng|ngày|lần)(?=$|[\s,;:.!?\)\]/\-–]))",
    re.I,
)


def _clean_stat_caption(pop_clean: str, raw_num: str, max_chars: int = 30) -> str:
    """Truncate Big Stat caption cleanly at clause or word boundaries (never mid-word or mid-unit)."""
    cleaned = strip_forbidden_source_text(pop_clean)
    if not cleaned:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    parts = [p.strip(" :;-|") for p in cleaned.split("|") if p.strip(" :;-|")]
    if raw_num:
        for p in parts:
            if raw_num in p:
                if len(p) <= max_chars:
                    return p
                cleaned = p
                break
        else:
            if parts and len(parts[0]) <= max_chars:
                return parts[0]
            cleaned = parts[0] if parts else cleaned
    elif parts:
        cleaned = parts[0]
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[: max_chars + 1].rsplit(" ", 1)[0].strip(" ,:;:-|/-")
    return cut or cleaned[:max_chars].strip()


def _derive_distinct_stat_sublabel(
    unit_disp: str,
    src_text: str,
    headline_text: str,
    pop_clean: str,
    raw_num: str,
) -> str:
    """Derive a concise, meaningful count-up sublabel that never repeats the shot headline verbatim."""
    low = strip_forbidden_source_text(src_text).lower()
    head_norm = re.sub(r"[^0-9a-zA-ZÀ-ỹ]+", " ", strip_forbidden_source_text(headline_text)).strip().upper()

    # Semantic meaning inferred directly from metric context + unit
    if unit_disp == "%":
        if any(k in low for k in ("trống", "không người", "hoang", "bỏ trống")):
            semantic = "TỶ LỆ DIỆN TÍCH TRỐNG"
        elif any(k in low for k in ("hạng mục", "hoàn thành", "khối lượng", "phần khung", "điện nước")):
            semantic = "TIẾN ĐỘ HOÀN THÀNH"
        elif any(k in low for k in ("dân số", "cư dân", "đô thị", "ven biển", "tập trung")):
            semantic = "TỶ LỆ DÂN SỐ TẬP TRUNG"
        elif any(k in low for k in ("tán thành", "đồng ý", "đại biểu")):
            semantic = "TỶ LỆ TÁN THÀNH"
        else:
            semantic = "TỶ TRỌNG ĐỐI CHIẾU"
    elif "KM²" in unit_disp:
        semantic = "DIỆN TÍCH LÃNH THỔ"
    elif unit_disp in {"HA"}:
        semantic = "QUY MÔ MẶT BẰNG"
    elif "KHÁCH" in unit_disp:
        semantic = "CÔNG SUẤT HÀNH KHÁCH"
    elif "USD" in unit_disp or "EUR" in unit_disp or "TỶ ĐỒNG" in unit_disp or unit_disp in {"TỶ", "TRIỆU TỶ", "NGHÌN TỶ"}:
        semantic = "TỔNG VỐN ĐẦU TƯ"
    elif "KM/H" in unit_disp:
        semantic = "VẬN TỐC THIẾT KẾ"
    elif unit_disp == "KM":
        semantic = "CHIỀU DÀI / KHOẢNG CÁCH"
    elif unit_disp == "°C":
        semantic = "NGƯỠNG NHIỆT GHI NHẬN"
    elif unit_disp == "GIỜ":
        semantic = (
            "MỐC THỜI GIAN TÁC CHIẾN"
            if any(k in low for k in ("chiến", "tấn công", "phản công", "hành quân", "mặt trận"))
            else "THỜI GIAN DI CHUYỂN"
        )
    elif unit_disp == "TỈNH":
        semantic = "ĐƠN VỊ HÀNH CHÍNH"
    elif unit_disp in {"MM", "MM/NĂM"}:
        semantic = (
            "LƯỢNG MƯA TRUNG BÌNH"
            if any(k in low for k in ("mưa", "lượng mưa", "nước", "khô"))
            else "KHỔ RAY TIÊU CHUẨN"
        )
    elif unit_disp == "GA":
        semantic = "QUY MÔ TRẠM DỪNG"
    else:
        semantic = f"CHỈ SỐ {unit_disp}".strip() if unit_disp else "CHỈ SỐ TRỌNG TÂM"

    cand = _clean_stat_caption(pop_clean, raw_num, max_chars=28) if pop_clean else semantic
    cand_norm = re.sub(r"[^0-9a-zA-ZÀ-ỹ]+", " ", cand).strip().upper()
    if not cand_norm or cand_norm == head_norm or (head_norm and (cand_norm in head_norm or head_norm in cand_norm)):
        return semantic[:28]
    c_words = set(cand_norm.split())
    h_words = set(head_norm.split())
    if c_words and h_words and (len(c_words & h_words) / float(max(1, len(c_words)))) >= 0.72:
        return semantic[:28]
    return cand


def _extract_big_stat_spec(
    popup: str,
    voice: str,
    *,
    anchor_pin: str = "",
    shot_dur_s: float = 5.0,
    overlay_hint: str = "",
    is_finale_question: bool = False,
    headline: str = "",
) -> dict[str, Any] | None:
    """Build a crisp editorial Big Stat Callout synced to voice mention (0.35s count-up, non-duplicate sublabel)."""
    if is_finale_question:
        return None
    pop_s = strip_forbidden_source_text(popup)
    voice_s = strip_forbidden_source_text(voice)
    overlay_s = strip_forbidden_source_text(overlay_hint)
    src = f"{pop_s} | {voice_s}"
    candidates: list[tuple[float, int, str, str, str, str]] = []
    seen_vals: set[tuple[float, str]] = set()
    for m in _BIG_STAT_PAT.finditer(src):
        raw_num, raw_unit = m.group(1), re.sub(r"\s+", " ", (m.group(2) or "").strip()).upper()
        if not raw_unit and len(raw_num) == 4 and raw_num.startswith(("17", "18", "19", "20")):
            continue
        if raw_unit in {"NĂM", "THÁNG"} and len(raw_num) == 4 and raw_num.startswith(("17", "18", "19", "20")):
            continue
        ctx_before = src[max(0, m.start() - 20):m.start()].lower()
        ctx_after = src[m.end():min(len(src), m.end() + 20)].lower()
        if re.search(r"(?:ngày|tháng|năm|khóa)\s*$", ctx_before):
            continue
        if raw_unit in {"THÁNG", "NĂM", "NGÀY"} and re.match(r"^\s*(?:\d{4}|năm\s*\d{4})", ctx_after):
            continue
        if raw_unit in {"THÁNG", "NĂM", "NGÀY"} and re.search(r"\d+(?:[.,]\d+)?\s*(?:%|ha\b|mw\b|megawatt|triệu\s*euro|tấn|km)", src, re.I):
            continue
        if re.match(r"^\s*/\s*\d", ctx_after) or re.search(r"\d\s*/\s*$", ctx_before):
            continue
        decs = 0
        norm = raw_num
        if "," in norm:
            parts = norm.split(",", 1)
            decs = min(2, len(parts[1]))
            norm = parts[0].replace(".", "") + "." + parts[1]
        elif "." in norm:
            whole, tail = norm.split(".", 1)
            if len(tail) == 3 and tail.isdigit():
                norm = whole + tail
            else:
                decs = min(2, len(tail))
        try:
            val = float(norm)
        except ValueError:
            continue
        if val <= 0:
            continue
        if ("TRIỆU KM" in raw_unit) or ("TR." in raw_unit and "KM" in raw_unit) or ("TR " in raw_unit and "KM" in raw_unit):
            unit_disp = "TR. KM²"
        elif "VUÔNG" in raw_unit or "KM²" in raw_unit or "KM2" in raw_unit:
            unit_disp = "KM²"
        elif "KHỐI" in raw_unit or raw_unit == "M³":
            unit_disp = "M³"
        elif "KM/H" in raw_unit or "KM/GIỜ" in raw_unit or "KM MỘT GIỜ" in raw_unit:
            unit_disp = "KM/H"
        elif "KHÁCH" in raw_unit:
            unit_disp = "TRIỆU KHÁCH"
        elif raw_unit == "TỶ ĐỒNG":
            unit_disp = "TỶ ĐỒNG"
        elif raw_unit == "TRIỆU EURO":
            unit_disp = "TR. EUR"
        elif raw_unit == "TỶ EURO":
            unit_disp = "TỶ EUR"
        elif raw_unit in {"TỶ ĐÔ", "TỶ USD"}:
            unit_disp = "TỶ USD"
        elif raw_unit in {"MEGAWATT", "MW"}:
            unit_disp = "MW"
        elif raw_unit in {"MILIMET", "MM"}:
            unit_disp = "MM"
        elif raw_unit in {"HERTZ", "HZ"}:
            unit_disp = "HZ"
        elif raw_unit in {"ĐỘ C", "ĐỘ", "°C"}:
            unit_disp = "°C"
        elif raw_unit == "MÉT":
            unit_disp = "M"
        else:
            unit_disp = raw_unit
        pop_clean = pop_s.strip().upper()
        cap_hint = _derive_distinct_stat_sublabel(unit_disp, src, headline or pop_s, pop_clean, raw_num)
        in_popup = 1 if m.start() < len(pop_s) else 0
        if (val, unit_disp) in seen_vals:
            continue
        seen_vals.add((val, unit_disp))
        candidates.append((val, in_popup, unit_disp, str(decs), cap_hint, raw_num))
    if not candidates:
        return None
    ov_cands = [c for c in candidates if overlay_s and c[5] in overlay_s]
    if ov_cands:
        chosen = max(ov_cands, key=lambda c: (c[1], 1 if c[2] == "%" else 0, c[0]))
    else:
        pop_cands = [c for c in candidates if c[1] == 1]
        pop_pct = [c for c in pop_cands if c[2] == "%"]
        voice_cands = [c for c in candidates if c[1] == 0]
        if pop_pct:
            chosen = max(pop_pct, key=lambda c: c[0])
        elif voice_cands:
            chosen = max(voice_cands, key=lambda c: (1 if c[2] else 0, c[0]))
        else:
            chosen = max(candidates, key=lambda c: (c[1], c[0]))
    val, _, unit_disp, decs_s, cap_txt, raw_token = chosen
    is_alert = bool(re.search(r"\b(?:giảm|kẹt|chặn|cấm|mất|sụp|nguy|cảnh\s*báo|bão|trống|hoang)\b", src, re.I))
    pos_v = voice_s.find(raw_token)
    if pos_v >= 0 and len(voice_s) > 0:
        speak_delay = round(max(0.0, min(0.52, (pos_v / float(len(voice_s))) * 0.76)), 3)
    else:
        speak_delay = 0.04
    eff_dur = max(1.5, float(shot_dur_s))
    return {
        "type": "editorial_big_stat",
        "number": val,
        "decimals": int(decs_s),
        "decimal_sep": ",",
        "thousands_sep": ".",
        "unit": unit_disp,
        "caption": strip_forbidden_source_text(cap_txt),
        "accent": "coral" if is_alert else "gold",
        "delay": speak_delay,
        "shot_dur_s": round(eff_dur, 3),
        "count_up_frac": round(min(0.32, 0.35 / eff_dur), 3),
        "x": 0.08,
        "y": 0.50,
        "width": 0.44,
        **({"anchor_pin": anchor_pin} if anchor_pin else {}),
    }


_FACILITY_HINT_RE = re.compile(
    r"(?:sân\s*bay|đường\s*băng|phi\s*đạo|thân\s*đập|đập\s*thủy\s*điện|đập\s*nước|bến\s*cảng|cầu\s*cảng|"
    r"cảng\s*biển|đảo\s*nhỏ|200\s*m\b|trạm\s*biến\s*áp|hầm\s*chui|cầu\s*vượt|nhà\s*máy\s*điện|"
    r"bãi\s*đỗ|ga\s*tàu|runway|\bpier\b|\bberth\b|\bdock\b|zoom\s*sát|sát\s*công\s*trình|cận\s*công\s*trình)",
    re.I,
)
_TERRAIN_ORBIT_HINT_RE = re.compile(
    r"(?:địa\s*hình|dãy\s*núi|đỉnh\s*núi|thung\s*lũng|hẻm\s*núi|đèo\s*hải\s*vân|địa\s*đạo|orbit|xoay\s*3d|chiều\s*sâu)",
    re.I,
)
_LANDMARK_ISO3_BY_LABEL: dict[str, str] = {
    "ĐẬP TAM HIỆP": "CHN",
    "THÂM QUYẾN · TRUNG QUỐC": "CHN",
    "ĐẬP HOOVER": "USA",
    "ĐỒI CAPITOL · WASHINGTON": "USA",
    "NHÀ TRẮNG · WASHINGTON": "USA",
    "BỘ TƯ PHÁP HOA KỲ": "USA",
    "BỘ THƯƠNG MẠI HOA KỲ": "USA",
    "TRỤ SỞ NVIDIA · CALIFORNIA": "USA",
    "SILICON VALLEY": "USA",
    "NOME · ALASKA": "USA",
    "TSMC ARIZONA · HOA KỲ": "USA",
    "ĐẢO DIOMEDE · BERING": "RUS",
    "ĐIỆN KREMLIN · MOSCOW": "RUS",
    "CẢNG YAMAL · BẮC CỰC": "RUS",
    "CHRISTIANSBORG · COPENHAGEN": "DNK",
    "ỦY BAN CHÂU ÂU · BRUSSELS": "BEL",
    "TÒA ICC · THE HAGUE": "NLD",
    "KYIV · ĐÔNG ÂU": "UKR",
    "KÊNH FUNAN · KOH THOM": "KHM",
    "KEAN SVAY · KANDAL": "KHM",
    "KANDAL – TAKEO – KEP": "KHM",
    "CẢNG KHASAB · OMAN": "OMN",
    "KHASAB – ĐẢO QESHM": "OMN",
    "XƯỞNG TÀU GEOJE · HÀN QUỐC": "KOR",
    "TSMC TÂN TRÚC · ĐÀI LOAN": "TWN",
    "KHU CHIP ĐÀI NAM": "TWN",
    "CHUỖI ĐẢO THỨ NHẤT": "TWN",
    "EO BIỂN ĐÀI LOAN": "TWN",
    "VỊNH MARINA · SINGAPORE": "SGP",
    "CẢNG TUAS": "SGP",
    "SINGAPORE · MALACCA": "SGP",
    "ĐẢO PHEASANT": "FRA",
    "THÁP EIFFEL": "FRA",
    "BAARLE": "NLD",
    "KIM TỰ THÁP GIZA": "EGY",
    "KÊNH ĐÀO SUEZ": "EGY",
    "KÊNH ĐÀO PANAMA": "PAN",
    "EO BIỂN HORMUZ": "IRN",
    "EO BIỂN BAB EL-MANDEB": "YEM",
    "BIỂN ĐỎ": "EGY",
    "NEW YORK": "USA",
    "CALIFORNIA": "USA",
    "TOKYO": "JPN",
    "BIỂN BALTIC": "DEU",
    "LLANFAIRPG · WALES": "GBR",
    "GIẾNG KHOAN KOLA": "RUS",
    "ICELAND · ĐỊA NHIỆT": "ISL",
    "CHAKTOMUK · PHNOM PENH": "KHM",
    "SÔNG TONLE SAP · CAMPUCHIA": "KHM",
    "BIỂN HỒ TONLE SAP": "KHM",
    "LÀNG NỔI · BIỂN HỒ": "KHM",
    "BAARLE-HERTOG · NASSAU": "BEL",
    "ANTWERP – BẮC BRABANT": "BEL",
    "BAARLE-HERTOG / NASSAU": "NLD",
    "CẢNG SYDNEY · AUSTRALIA": "AUS",
    "HỒ MUỐI EYRE · AUSTRALIA": "AUS",
    "THỦ ĐÔ CANBERRA · AUSTRALIA": "AUS",
    "OUTBACK · ULURU": "AUS",
    "DÃY GREAT DIVIDING": "AUS",
    "BỜ ĐÔNG AUSTRALIA": "AUS",
    "AUSTRALIA": "AUS",
    "CẦU NƯỚC MAGDEBURG · ĐỨC": "DEU",
    "MITTELLAND – ELBE-HAVEL": "DEU",
    "HÀNH LANG BERLIN – RHINE": "DEU",
    "MAGDEBURG · ĐỨC": "DEU",
    "LITTLE DIOMEDE · ALASKA": "USA",
    "BIG DIOMEDE · NGA": "RUS",
    "CỐNG ĐÊ AFSLUITDIJK": "NLD",
    "ĐÊ BIỂN AFSLUITDIJK · HÀ LAN": "NLD",
    "ALMERE – LELYSTAD · HÀ LAN": "NLD",
    "WIERINGERMEER · POLDER": "NLD",
    "TỈNH FLEVOLAND · HÀ LAN": "NLD",
    "HỒ IJSSELMEER · HÀ LAN": "NLD",
    "ĐẬP THỦY ĐIỆN ITAIPU": "BRA",
    "FOZ DO IGUAÇU – HERNANDARIAS": "PRY",
    "HỒ CHỨA ITAIPU · 170 KM": "PRY",
    "ĐÔNG NAM BRAZIL": "BRA",
    "PARAGUAY": "PRY",
    "NHÀ GA T1 · SÂN BAY KANSAI": "JPN",
    "CẦU SKY GATE · OSAKA": "JPN",
    "SÂN BAY KANSAI · VỊNH OSAKA": "JPN",
    "SÂN BAY GIA BÌNH · BẮC NINH": "VNM",
    "SÂN BAY LONG THÀNH": "VNM",
    "SÂN BAY NỘI BÀI": "VNM",
    "SÂN BAY TÂN SƠN NHẤT": "VNM",
    "SÂN BAY CHANGI · SINGAPORE": "SGP",
    "SÂN BAY SUVARNABHUMI · BANGKOK": "THA",
    "HÀNH LANG SUWALKI · 65 KM": "POL",
    "KALININGRAD · NGA": "RUS",
    "VILNIUS · LITVA": "LTU",
    "RIGA · LATVIA": "LVA",
    "TALLINN · ESTONIA": "EST",
    "BIÊN GIỚI BELARUS": "BLR",
    "ĐÈO KHYBER": "PAK",
    "ĐƯỜNG BIÊN GIỚI DURAND": "PAK",
    "KABUL · AFGHANISTAN": "AFG",
    "ISLAMABAD · PAKISTAN": "PAK",
    "KANDAHAR · AFGHANISTAN": "AFG",
}
_COUNTRY_FALLBACK_CENTERS: dict[str, tuple[float, float, float, str]] = {
    "CHN": (104.20, 35.86, 5.2, "TRUNG QUỐC"),
    "USA": (-98.58, 39.83, 4.8, "HOA KỲ"),
    "RUS": (96.00, 61.50, 4.6, "NGA"),
    "FRA": (2.21, 46.23, 6.2, "PHÁP"),
    "ESP": (-3.75, 40.42, 6.2, "TÂY BAN NHA"),
    "EGY": (30.80, 26.82, 6.4, "AI CẬP"),
    "IRN": (53.69, 32.43, 5.8, "IRAN"),
    "OMN": (56.25, 26.18, 8.6, "OMAN"),
    "KHM": (104.90, 11.40, 7.2, "CAMPUCHIA"),
    "DNK": (12.57, 55.68, 7.6, "ĐAN MẠCH"),
    "BEL": (4.38, 50.84, 8.2, "BỈ"),
    "NLD": (4.90, 52.37, 8.0, "HÀ LAN"),
    "CHE": (8.31, 47.05, 7.6, "THỤY SĨ"),
    "ISL": (-19.02, 64.96, 7.2, "ICELAND"),
    "NZL": (171.50, -41.80, 5.8, "NEW ZEALAND"),
    "UKR": (31.17, 48.38, 6.2, "UKRAINE"),
    "TWN": (120.96, 23.69, 7.4, "ĐÀI LOAN"),
    "SGP": (103.82, 1.35, 9.6, "SINGAPORE"),
    "PAN": (-80.00, 8.95, 7.6, "PANAMA"),
    "JPN": (138.25, 36.20, 6.0, "NHẬT BẢN"),
    "KOR": (127.77, 35.91, 6.8, "HÀN QUỐC"),
    "IND": (78.96, 20.59, 5.2, "ẤN ĐỘ"),
    "DEU": (10.45, 51.16, 6.4, "ĐỨC"),
    "GBR": (-2.50, 54.00, 6.0, "ANH"),
    "AUS": (133.77, -25.27, 4.8, "AUSTRALIA"),
    "BRA": (-51.90, -14.20, 4.6, "BRAZIL"),
    "PRY": (-58.44, -23.44, 6.4, "PARAGUAY"),
    "THA": (100.75, 13.69, 6.2, "THÁI LAN"),
    "LBY": (17.23, 27.04, 5.6, "LIBYA"),
    "POL": (19.15, 51.92, 6.2, "BA LAN"),
    "LTU": (23.88, 55.17, 7.0, "LITVA"),
    "LVA": (24.60, 56.88, 7.0, "LATVIA"),
    "EST": (25.01, 58.60, 7.0, "ESTONIA"),
    "BLR": (27.95, 53.71, 6.4, "BELARUS"),
    "PAK": (69.35, 30.38, 5.8, "PAKISTAN"),
    "AFG": (65.71, 33.94, 6.0, "AFGHANISTAN"),
}
_ISO3_TO_ISO2: dict[str, str] = {
    "VNM": "vn", "CHN": "cn", "USA": "us", "RUS": "ru", "FRA": "fr", "ESP": "es",
    "EGY": "eg", "IRN": "ir", "OMN": "om", "KHM": "kh", "DNK": "dk", "BEL": "be",
    "NLD": "nl", "CHE": "ch", "ISL": "is", "NZL": "nz", "UKR": "ua", "TWN": "tw", "SGP": "sg", "THA": "th", "PAN": "pa", "JPN": "jp",
    "KOR": "kr", "IND": "in", "DEU": "de", "GBR": "gb", "AUS": "au", "LBY": "ly",
    "POL": "pl", "LTU": "lt", "LVA": "lv", "EST": "ee", "BLR": "by",
    "BRA": "br", "PRY": "py", "PAK": "pk", "AFG": "af",
}


def _airport_perimeter_polygon(lon: float, lat: float, label: str = "") -> list[dict[str, Any]]:
    """Return a clean chamfered perimeter GeoJSON polygon for matched mega-airfields (zero country clutter)."""
    txt = f"{label}".lower()
    specs: tuple[tuple[tuple[float, float], float, float, str, str], ...] = (
        ((107.04528, 10.77250), 0.036, 0.028, "amber", "SITE_LONG_THANH"),
        ((106.21083, 21.07389), 0.023, 0.017, "cyan", "SITE_GIA_BINH"),
        ((105.80718, 21.22119), 0.020, 0.014, "amber", "SITE_NOI_BAI"),
        ((106.65186, 10.81879), 0.014, 0.011, "red", "SITE_TAN_SON_NHAT"),
        ((103.99153, 1.36442), 0.026, 0.020, "cyan", "SITE_CHANGI"),
        ((100.75011, 13.68999), 0.028, 0.024, "amber", "SITE_SUVARNABHUMI"),
    )
    for (alon, alat), rx, ry, col, sid in specs:
        if math.hypot(lon - alon, lat - alat) <= 0.08:
            ring = [
                [round(alon - rx * 0.85, 5), round(alat - ry, 5)],
                [round(alon + rx * 0.90, 5), round(alat - ry * 0.78, 5)],
                [round(alon + rx, 5), round(alat + ry * 0.72, 5)],
                [round(alon - rx * 0.70, 5), round(alat + ry, 5)],
                [round(alon - rx, 5), round(alat - ry * 0.35, 5)],
                [round(alon - rx * 0.85, 5), round(alat - ry, 5)],
            ]
            if "cảnh báo" in txt or "không kịp" in txt or "kẹt" in txt or "chật" in txt or "trần" in txt:
                col = "amber" if col == "cyan" else col
            return [{
                "id": sid,
                "geojson": {"type": "Polygon", "coordinates": [ring]},
                "flag_fill": False,
                "fill_alpha": 0.25,
                "color": col,
                "focus": True,
                "glow": True,
            }]
    return []


def _extract_v23_4_airport_widget(popup: str, voice: str, overlay_dyn: str) -> dict[str, Any] | None:
    """Build structured comparison bar chart cards for tactical comparison beats cleanly inside Safe-Zone."""
    comb = f"{overlay_dyn} | {popup}".lower()
    if "long thành" in comb and "suvarnabhumi" in comb and "changi" in comb and "gia bình" in comb:
        return {
            "type": "comparison_bar_card",
            "title": "QUY MÔ ĐẤT 4 SIÊU SÂN BAY (HA)",
            "rows": [
                {"label": "LONG THÀNH (VN)", "value": 5000, "display": "5.000 HA", "color": "amber"},
                {"label": "SUVARNABHUMI (TH)", "value": 3240, "display": "3.240 HA", "color": "cyan"},
                {"label": "CHANGI + T5 (SG)", "value": 2580, "display": "2.580 HA", "color": "cyan"},
                {"label": "GIA BÌNH (VN)", "value": 1960, "display": "1.960 HA", "color": "amber"},
            ],
            "y": 0.43,
            "delay": 0.14,
        }
    if "30 triệu" in comb and "50 triệu" in comb and "2030" in comb and "2050" in comb:
        return {
            "type": "comparison_bar_card",
            "title": "LỘ TRÌNH CÔNG SUẤT GIA BÌNH",
            "rows": [
                {"label": "MỐC 2030 (1,6 TR. TẤN)", "value": 30, "display": "30 TR. KHÁCH", "color": "cyan"},
                {"label": "MỐC 2050 (2,5 TR. TẤN)", "value": 50, "display": "50 TR. KHÁCH", "color": "amber"},
            ],
            "y": 0.49,
            "delay": 0.14,
        }
    if "80%" in comb and "quốc tế" in comb and "nội địa" in comb and "tân sơn nhất" in comb:
        return {
            "type": "comparison_bar_card",
            "title": "PHÂN CHIA MẠNG BAY PHÍA NAM",
            "rows": [
                {"label": "LONG THÀNH (QUỐC TẾ)", "value": 80, "display": "80%", "color": "amber"},
                {"label": "TÂN SƠN NHẤT (NỘI ĐỊA)", "value": 80, "display": "80%", "color": "cyan"},
            ],
            "y": 0.49,
            "delay": 0.14,
        }
    return None


def _shot_v23_4_routes_and_pins(
    sh_all_txt: str,
    vspec: dict[str, Any],
    default_routes: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive shot-specific animated vectors and extra radar pins for V23.4 airport/regional beats."""
    low = sh_all_txt.lower()
    extra_pins: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []

    def _rt(pts: list[list[float]], color: str = "amber", *, dashed: bool = False, moving_arrows: bool = True) -> dict[str, Any]:
        return {
            "points": pts,
            "color": color,
            "animated_arrow": moving_arrows,
            "moving_arrows": moving_arrows,
            "dashed": dashed,
            "white_core": True,
            "glow": True,
            "delay": 0.06,
            "draw_duration": 0.58,
            "start_progress": 0.06,
        }

    # TP.HCM – Long Thành 40 km expressway / airport shuttle corridor
    if ("40 km" in low or "cao tốc" in low or "nút giao an phú" in low) and ("long thành" in low or "tân sơn nhất" in low or "đồng nai" in low):
        corridor = [[106.65186, 10.81879], [106.75200, 10.79300], [106.86500, 10.79800], [106.96000, 10.78500], [107.04528, 10.77250]]
        routes.append(_rt(corridor, "red" if ("kẹt" in low or "nút thắt" in low or "lo" in low) else "amber"))
        if "tân sơn nhất" in low and "long thành" in low:
            extra_pins = [
                {"id": "p_tsn", "lon": 106.65186, "lat": 10.81879, "label": "TÂN SƠN NHẤT", "style": "white_pill", "pulse": True, "delay": 0.04},
                {"id": "p_lt", "lon": 107.04528, "lat": 10.77250, "label": "LONG THÀNH · 40 KM", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0},
            ]
        return routes, extra_pins

    # Cao tốc Hà Nội – Gia Bình 120 m, 10 làn xe
    if ("đại lộ" in low or "cao tốc" in low or "10 làn" in low or "120 m" in low or "40 km" in low) and ("gia bình" in low or "hà nội" in low):
        corridor = [[105.87500, 21.04500], [105.95500, 21.07800], [106.06500, 21.06200], [106.21083, 21.07389]]
        routes.append(_rt(corridor, "cyan"))
        if "nội bài" in low and "gia bình" in low:
            extra_pins = [
                {"id": "p_nb", "lon": 105.80718, "lat": 21.22119, "label": "NỘI BÀI", "style": "white_pill", "pulse": True, "delay": 0.04},
                {"id": "p_gb", "lon": 106.21083, "lat": 21.07389, "label": "GIA BÌNH", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0},
            ]
        return routes, extra_pins

    # Tam giác Hà Nội – Bắc Ninh – Hải Phòng quanh Gia Bình
    if "hải phòng" in low and "gia bình" in low:
        routes.append(_rt([[105.84100, 21.02800], [106.21083, 21.07389], [106.89500, 20.81200]], "cyan"))
        extra_pins = [
            {"id": "p_hn", "lon": 105.84100, "lat": 21.02800, "label": "HÀ NỘI", "style": "white_pill", "delay": 0.04},
            {"id": "p_hp", "lon": 106.89500, "lat": 20.81200, "label": "HẢI PHÒNG", "style": "white_pill", "delay": 0.06},
        ]
        return routes, extra_pins

    # Cung xuyên Việt / 2 cực Long Thành & Gia Bình
    if "gia bình" in low and "long thành" in low:
        if vspec.get("from_lon") is not None and vspec.get("from_lat") is not None:
            routes.append(_rt([[float(vspec["from_lon"]), float(vspec["from_lat"])], [107.60000, 16.05000], [float(vspec["lon"]), float(vspec["lat"])]], "amber"))
        else:
            routes.append(_rt([[106.21083, 21.07389], [107.60000, 16.05000], [107.04528, 10.77250]], "amber"))
        if float(vspec.get("zoom_end", 6.0)) < 6.5:
            extra_pins = [
                {"id": "p_gb", "lon": 106.21083, "lat": 21.07389, "label": "GIA BÌNH · BẮC NINH", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0},
                {"id": "p_lt", "lon": 107.04528, "lat": 10.77250, "label": "LONG THÀNH · ĐỒNG NAI", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.04},
            ]
        return routes, extra_pins

    # Cuộc đua 4 siêu sân bay Đông Nam Á (Changi – Bangkok – Long Thành – Gia Bình)
    if ("changi" in low or "bangkok" in low or "suvarnabhumi" in low) and float(vspec.get("zoom_end", 6.0)) < 6.5:
        routes.append(_rt([[103.99153, 1.36442], [107.04528, 10.77250], [106.21083, 21.07389]], "amber"))
        routes.append(_rt([[100.75011, 13.68999], [107.04528, 10.77250]], "cyan"))
        extra_pins = [
            {"id": "p_cg", "lon": 103.99153, "lat": 1.36442, "label": "CHANGI", "style": "white_pill", "pulse": True, "delay": 0.02},
            {"id": "p_bk", "lon": 100.75011, "lat": 13.68999, "label": "BANGKOK", "style": "white_pill", "pulse": True, "delay": 0.04},
            {"id": "p_lt", "lon": 107.04528, "lat": 10.77250, "label": "LONG THÀNH", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.06},
            {"id": "p_gb", "lon": 106.21083, "lat": 21.07389, "label": "GIA BÌNH", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.08},
        ]
        return routes, extra_pins

    if vspec.get("from_lon") is not None and vspec.get("from_lat") is not None and vspec.get("lon") is not None and vspec.get("lat") is not None:
        routes.append(_rt([[float(vspec["from_lon"]), float(vspec["from_lat"])], [float(vspec["lon"]), float(vspec["lat"])]], "amber"))
        return routes, extra_pins

    return default_routes, extra_pins


def _extract_v23_5_semantic_overlays_and_routes(
    sh_all_txt: str,
    ov_txt: str,
    primary_iso: str,
    lon: float,
    lat: float,
    sh_matched_c: list[dict[str, Any]],
    is_last_shot: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], set[str]]:
    """Build generalized semantic globe/map zones, laser boundaries & beacon pins from authored V23.5 choreography."""
    low = f"{ov_txt} {sh_all_txt}".lower()
    zones: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    pins: list[dict[str, Any]] = []
    extra_isos: set[str] = set()

    # 1. Northern hemisphere alert clusters + central sanctuary radar beacon
    if "bắc bán cầu" in low and ("cảnh báo đỏ" in low or "#ef4444" in low or "đỏ mờ" in low):
        for z_lon, z_lat, rx_d, ry_d, dly in (
            (-96.0, 41.0, 17.0, 8.5, 0.04),
            (14.0, 50.0, 13.0, 7.0, 0.14),
            (116.0, 36.0, 15.0, 8.0, 0.24),
        ):
            zones.append({
                "shape": "ellipse", "center": [z_lon, z_lat], "rx_deg": rx_d, "ry_deg": ry_d,
                "color": "red", "alpha": 0.16, "outline_alpha": 0.45, "delay": dly, "reveal": 0.24,
            })
        if "thụy sĩ" in low:
            zones.append({
                "shape": "ellipse", "center": [8.31, 47.05], "rx_deg": 2.6, "ry_deg": 1.7,
                "color": "cyan", "alpha": 0.16, "outline_alpha": 0.85, "vortex_rings": True, "delay": 0.24, "reveal": 0.22, "blur": False,
            })
            extra_isos.add("CHE")

    # 2. Encroaching fallout / red-orange mist around focus borders
    if "bụi phóng xạ" in low or "sương màu cam đỏ" in low:
        for d_ln, d_lt, dly in ((-2.2, 0.85, 0.34), (2.3, -0.65, 0.38), (0.2, 1.7, 0.42)):
            zones.append({
                "shape": "ellipse", "center": [lon + d_ln, lat + d_lt], "rx_deg": 1.65, "ry_deg": 0.95,
                "color": "red", "alpha": 0.22, "outline_alpha": 0.40, "delay": dly, "reveal": 0.26, "blur": True,
            })

    # 3. Geothermal / volcanic ridge energy veins (e.g. Iceland Mid-Atlantic rift)
    if ("sống núi lửa" in low or "mạch năng lượng" in low) and primary_iso == "ISL":
        routes.append({
            "points": [[-22.55, 63.88], [-20.50, 64.38], [-19.02, 64.96], [-17.40, 65.45], [-16.65, 65.75]],
            "color": "amber", "white_core": True, "glow": True, "animated_arrow": False, "moving_arrows": False, "delay": 0.12, "draw_duration": 0.55,
        })

    # 4. Equatorial atmospheric shield (cyan Equator laser + northern red hazard vs clean southern AUS/NZL flag sanctuary)
    if "đường xích đạo" in low and any(k in low for k in ("laser cyan", "tấm khiên", "hai bán cầu", "chạy ngang")):
        zones.extend([
            {"shape": "ellipse", "center": [118.0, 22.0], "rx_deg": 24.0, "ry_deg": 14.0, "color": "red", "alpha": 0.16, "outline_alpha": 0.44, "vortex_rings": True, "delay": 0.04, "reveal": 0.22},
            {"shape": "ellipse", "center": [150.0, 26.0], "rx_deg": 22.0, "ry_deg": 13.0, "color": "red", "alpha": 0.15, "outline_alpha": 0.40, "delay": 0.08, "reveal": 0.22},
        ])
        routes.append({
            "points": [[82.0, 0.0], [116.0, 0.0], [148.0, 0.0], [179.0, 0.0]],
            "color": "cyan", "white_core": True, "glow": True, "animated_arrow": False, "moving_arrows": False, "delay": 0.08, "draw_duration": 0.48,
        })
        extra_isos.update({"AUS", "NZL"})

    # 5. Dashed maritime import approach line
    if "đường tàu" in low and "nét đứt" in low:
        routes.append({
            "points": [[lon - 0.18, lat + 0.55], [lon - 0.08, lat + 0.24], [lon, lat]],
            "color": "cyan", "white_core": True, "glow": True, "animated_arrow": True, "moving_arrows": True, "dashed": True, "delay": 0.10, "draw_duration": 0.52,
        })

    # 6. Multi-country quiet beacons on international finale
    if is_last_shot and primary_iso == "INTL":
        for i_c, c_obj in enumerate(sh_matched_c[:3]):
            c_iso = str(c_obj.get("id") or "")
            if c_iso in _COUNTRY_FALLBACK_CENTERS:
                clon, clat, _, clbl = _COUNTRY_FALLBACK_CENTERS[c_iso]
                pins.append({
                    "id": f"fin_{c_iso.lower()}", "lon": clon, "lat": clat,
                    "label": clbl, "style": "editorial_tag", "hud_ring": True, "pulse": True,
                    **({"flag_iso2": _ISO3_TO_ISO2[c_iso]} if c_iso in _ISO3_TO_ISO2 else {}),
                    "delay": 0.06 * i_c,
                })
                extra_isos.add(c_iso)

    return zones, routes, pins, extra_isos


def _ensure_country_in_osm_queries(
    osm_queries: list[dict[str, Any]],
    iso3: str,
    *,
    is_world_episode: bool,
) -> None:
    """Ensure ANY ISO-3 country code has a Natural Earth border & flag query staged cleanly."""
    code = str(iso3 or "").strip().upper()
    if not code or code in {"INTL", "GLOBAL", "EARTH", "WORLD"}:
        return
    if is_world_episode and code == "VNM":
        return
    if any(str(q.get("id") or "").strip().upper() == code for q in osm_queries):
        return
    spec = resolve_country_iso_spec(code)
    if spec is not None:
        osm_queries.append(spec)


def _infer_landmark_iso3(lm: dict[str, Any]) -> str:
    lbl = str(lm.get("label") or "").upper()
    if lbl in _LANDMARK_ISO3_BY_LABEL:
        return _LANDMARK_ISO3_BY_LABEL[lbl]
    lon = float(lm.get("lon", 0.0))
    lat = float(lm.get("lat", 0.0))
    # Vietnam land & sovereign East Sea only when not matching neighbors
    if 105.0 <= lon <= 116.5 and 8.4 <= lat <= 23.4 and not (lon >= 112.5 and lat >= 21.6) and not (lon < 105.1 and 10.6 <= lat <= 14.0):
        return "VNM"
    return ""


def _shot_focus_polygons(
    osm_queries: list[dict[str, Any]],
    sh_country_ids: set[str],
    *,
    flag_fill: bool,
    show_archipelagos: bool = False,
) -> list[dict[str, Any]]:
    """Scope polygons STRICTLY to active shot countries and gate Vietnam archipelagos."""
    if not sh_country_ids:
        return []
    out: list[dict[str, Any]] = []
    for q in osm_queries:
        qid = str(q["id"])
        if qid not in sh_country_ids:
            continue
        b_col = "gold" if qid in {"VNM", "CHN", "DEU", "ESP", "BEL"} else ("red" if qid in {"CHE", "CAN", "POL", "JPN", "TUR", "DNK"} else "cyan")
        eff_flag = bool(flag_fill and (qid != "VNM" or show_archipelagos))
        item: dict[str, Any] = {
            "id": qid,
            "osm_id": qid,
            "flag_fill": eff_flag,
            **({"flag_alpha": 0.48} if eff_flag else {}),
            "color": b_col,
            "focus": True,
            "glow": True,
            "delay": 0.0,
        }
        if qid == "VNM":
            item["show_sovereign_archipelagos"] = bool(show_archipelagos)
            item["show_flag_fill_on_zoom"] = bool(show_archipelagos)
        out.append(item)
    return out


_DANGLING_TAIL_WORDS = frozenset({
    "và", "của", "tại", "với", "là", "để", "cho", "trong", "trên", "từ", "đến",
    "đã", "đang", "về", "như", "khi", "thì", "mà", "nhưng", "vì", "do", "bởi", "hay",
    "làm", "chia", "ra", "cũng",
})


_TECH_HINT_RE = re.compile(
    r"stress|whip_pan|border_replicate|double\s*zoom|telemetry|canary|ghosting|fade_out|smoothstep|"
    r"mapeffect|pro\s*max|\b3d\b|callout|khoanh\s*vùng|marker|ghim|biểu\s*đồ|radar|morph|"
    r"split_compare|tâm\s*ngắm|huy\s*hiệu|icon\s*vẽ",
    re.I,
)


_COMPLETE_TAIL_COMPOUNDS = frozenset({
    "số", "mét", "giờ", "tỉnh", "thành", "nghiệp", "gia", "phân", "tấn",
    "km", "m", "m²", "km²", "ha", "tỷ", "triệu", "khu", "đô", "bộ",
    "hải", "nội", "nam", "lâm", "ngầm", "không", "tài", "chiến", "quốc",
})
_LEAD_FILLER_WORDS = frozenset({"chỉ", "và", "còn", "ngay", "vừa"})


def _slice_complete_vn_words(raw_words: list[str]) -> list[str]:
    """Slice ~6 Vietnamese words without stranding trailing numbers or multi-word compound nouns."""
    if len(raw_words) <= 6:
        words = list(raw_words)
    else:
        idx_end = 6
        words = list(raw_words[:idx_end])
        if words[0].strip(",.;:").lower() in _LEAD_FILLER_WORDS:
            words = words[1:]
        while idx_end < min(len(raw_words), 8):
            w_last = words[-1].strip(",.;:").lower()
            w_next = raw_words[idx_end].strip(",.;:!?").lower()
            need_tail = (
                any(c.isdigit() for c in w_last)
                or w_next in _COMPLETE_TAIL_COMPOUNDS
                or (w_last == "cây" and w_next == "số")
            )
            if not need_tail:
                break
            words.append(raw_words[idx_end])
            idx_end += 1
    while len(words) > 2 and words[-1].strip(",.;:").lower() in _DANGLING_TAIL_WORDS:
        words.pop()
    return words


def _distill_doc_headline(
    voice: str,
    heading_hint: str = "",
    *,
    avoid_texts: tuple[str, ...] = (),
) -> str:
    """Distill a concise 3-6 word uppercase documentary title without timestamps, technical tags, or dangling stops."""
    avoid_low = {re.sub(r"\s+", " ", str(t or "")).strip().lower() for t in avoid_texts if str(t or "").strip()}
    hint = str(heading_hint or "").strip()
    if hint and not _TECH_HINT_RE.search(hint):
        hint = re.sub(r"^(?:SHOT[_ ]*\d+|PHÂN\s*ĐOẠN\s*\d+)\b\s*", "", hint, flags=re.I)
        hint = re.sub(r"\(?\b\d{1,2}:\d{2}(?:\s*[-–—]\s*\d{1,2}:\d{2})?\)?\s*[-–—:|)]*", " ", hint)
        hint = re.sub(r"\([^)]*\)", " ", hint)
        hint = strip_forbidden_source_text(hint).strip(" .,:;|—-)")
        hint = re.sub(r"^\d{1,2}\)\s*[-–—]*\s*", "", hint).strip()
        for cand in [p.strip(" .,:;|—-") for p in re.split(r"[:|—–]+", hint) if p.strip(" .,:;|—-")]:
            words = cand.split()
            if 2 <= len(words) <= 6 and not _TECH_HINT_RE.search(cand) and cand.lower() not in avoid_low:
                return cand.upper()
        if hint:
            words = _slice_complete_vn_words(hint.split())
            res = " ".join(words).upper().strip(" .,:;|—-")
            if res and res.lower() not in avoid_low:
                return res
    v_clean = strip_forbidden_source_text(voice)
    lead = re.split(r"[.!?;—–]+", v_clean)[0].strip()
    clauses_c = [c.strip() for c in lead.split(",") if len(c.strip().split()) >= 2]
    src_phrase = clauses_c[0] if clauses_c else lead
    words = _slice_complete_vn_words(src_phrase.split())
    return (" ".join(words) or "TIÊU ĐIỂM BẢN ĐỒ").upper().strip(" .,:;|—-")


def _default_signature_nc_plan(timeline: dict[str, Any], folder: Path) -> dict[str, Any]:
    """Smart V23.4 Auto-Director: 6 camera modes, 5 transitions, <5.8 globe, Spotlight Dimmer & pre-render geo audit."""
    shots = list(timeline.get("shots") or [])
    n = max(1, len(shots))
    fps_val = max(1, int(timeline.get("fps", 60)))
    ep_id_low = str(timeline.get("episode_id") or folder.name).lower()
    has_map_data = (folder / "map_data.json").is_file()
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {}) if has_map_data else {}
    full_corpus = " ".join(
        f"{timeline.get('title', '')} {timeline.get('topic', '')} "
        f"{_COMPARISON_CLAUSE_RE.sub(' ', str(sh.get('voice') or ''))} "
        f"{sh.get('popup', '')} "
        f"{_SOVEREIGNTY_BOILERPLATE_RE.sub(' ', str(sh.get('visual') or ''))}"
        for sh in shots
    )
    low_all = full_corpus.lower()

    if re.search(r"mặt\s*trời|đại\s*dương|biến\s*mất|đào\s*hố|tuyệt\s*chủng", low_all):
        chapters = ["HIỆN TƯỢNG", "CƠ CHẾ", "HỆ QUẢ", "KẾT CỤC"]
    elif re.search(r"baarle|pheasant|llanfair|hẹp\s*nhất|8\s*tỷ", low_all):
        chapters = ["TỌA ĐỘ LẠ", "LỊCH SỬ", "THỰC TẾ", "ĐIỂM ĐẶC BIỆT"]
    else:
        chapters = ["TOÀN CẢNH", "ĐỊA CHIẾN LƯỢC", "ĐIỂM NGHẼN", "TƯƠNG LAI"]

    hypothetical = bool(re.search(r"giả\s*định|nếu\s+một\s+ngày|biến\s*mất|tắt\s*ngúm|rút\s*cạn|đào\s*hố|nhét\s*8\s*tỷ", low_all))
    dark_earth = bool(re.search(r"mặt\s*trời\s*tắt|bóng\s*tối|mất\s*điện|ánh\s*đèn|ban\s*đêm|24\s*giờ", low_all))
    sci_mode = "power_grid_gic" if re.search(r"mất\s*điện|địa\s*nhiệt|tủ\s*đông|-73", low_all) else (
        "rotational_inertia" if re.search(r"đại\s*dương|địa\s*cầu|lõi|áp\s*suất", low_all) else "network_redundancy"
    )
    ep_vehicle = _infer_episode_transport_domain(low_all, ep_id_low)

    pins_all: list[dict[str, Any]] = []
    if has_map_data:
        for mk in map_layer.get("markers") or []:
            if isinstance(mk, dict) and "lon" in mk and "lat" in mk:
                pins_all.append({
                    "lon": float(mk["lon"]),
                    "lat": float(mk["lat"]),
                    "label": strip_forbidden_source_text(mk.get("label") or mk.get("name") or ""),
                    "style": "yellow_tag",
                    "shot_id": str(mk.get("reveal_shot") or ""),
                })

    title_lms = _match_signature_landmarks(f"{ep_id_low.replace('_', ' ')} {timeline.get('title', '')} {timeline.get('topic', '')}", [])
    body_lms = _match_signature_landmarks(full_corpus, pins_all)
    seen_ep_lbl = {lm["label"] for lm in title_lms}
    ep_landmarks = title_lms + [lm for lm in body_lms if lm["label"] not in seen_ep_lbl]
    for i_lm, lm_item in enumerate(ep_landmarks):
        lm_item["id"] = f"lm_{i_lm}"

    ep_countries_raw = _match_signature_countries(low_all, map_layer, trusted_map_data=has_map_data, fallback_vnm=False)
    is_world_episode = bool(
        re.search(r"world|the_gioi|quoc_te", ep_id_low)
        or (
            ep_countries_raw
            and all(str(q.get("id")) != "VNM" for q in ep_countries_raw)
            and not any(tok in low_all for tok in ("việt nam", "hoàng sa", "trường sa", "biển đông"))
        )
    )
    if is_world_episode:
        ep_countries_raw = [q for q in ep_countries_raw if str(q.get("id")) != "VNM"]
    for lm_item in ep_landmarks:
        inf_iso = _infer_landmark_iso3(lm_item)
        if is_world_episode and inf_iso == "VNM":
            continue
        if inf_iso and all(str(q.get("id")) != inf_iso for q in ep_countries_raw):
            ep_countries_raw.extend(
                _match_signature_countries(
                    _COUNTRY_FALLBACK_CENTERS.get(inf_iso, (0, 0, 5.0, "việt nam" if inf_iso == "VNM" else inf_iso))[3],
                    map_layer,
                    trusted_map_data=False,
                    fallback_vnm=(inf_iso == "VNM"),
                )
            )
    if is_world_episode:
        ep_countries_raw = [q for q in ep_countries_raw if str(q.get("id")) != "VNM"]
    if not ep_landmarks:
        prim_iso = str(ep_countries_raw[0]["id"]) if ep_countries_raw else ""
        if prim_iso in _COUNTRY_FALLBACK_CENTERS:
            clon, clat, cz, clbl = _COUNTRY_FALLBACK_CENTERS[prim_iso]
            ep_landmarks = [{"lon": clon, "lat": clat, "close_zoom": cz, "label": clbl, "kind": "land", "id": "lm_def0"}]
        else:
            ep_landmarks = [
                {"lon": 106.80, "lat": 15.80, "close_zoom": 5.8, "label": "VIỆT NAM", "kind": "land", "id": "lm_def0"},
            ]
    osm_queries = ep_countries_raw
    routes_all = _build_signature_routes(low_all, ep_landmarks, ep_vehicle, map_layer, trusted_map_data=has_map_data)
    country_label_by_iso = {str(q.get("id")): str(q.get("label") or q.get("id")) for q in osm_queries if q.get("id")}

    photos: list[dict[str, Any]] = []
    maps: list[dict[str, Any]] = []
    globes: list[dict[str, Any]] = []
    nc_shots: dict[str, Any] = {}
    geo_audit_shots: list[dict[str, Any]] = []

    archive_label_by_shot: dict[str, str] = {}
    src_manifest_p = folder / "assets" / "script_links" / "source.json"
    if src_manifest_p.is_file():
        try:
            src_rows = json.loads(src_manifest_p.read_text(encoding="utf-8")).get("files") or []
            for row_s in src_rows:
                if not isinstance(row_s, dict):
                    continue
                rel_d = row_s.get("relevance") or {}
                if rel_d.get("usage") == "archive" and str(rel_d.get("visible_archive_label") or "").strip():
                    sid_s = str(row_s.get("shot") or Path(str(row_s.get("path") or "")).stem).strip()
                    if sid_s:
                        archive_label_by_shot[sid_s] = str(rel_d["visible_archive_label"]).strip()
        except (OSError, ValueError, TypeError):
            pass

    def _register_photo(sh_obj: dict[str, Any], headline_txt: str) -> tuple[str, str]:
        sid_s = str(sh_obj["id"])
        pid_s = f"sig_{sid_s.lower()}"
        url_s = str(sh_obj.get("asset_url") or "").strip()
        local_rel = next(
            (str(ov.get("path") or "") for ov in (sh_obj.get("overlays") or [])
             if isinstance(ov, dict) and ov.get("type") in {"sourced_image", "reference_photo"} and ov.get("path")),
            "",
        )
        local_abs = (folder / local_rel).resolve() if local_rel else None
        vs_obj = dict(sh_obj.get("v23_4_spec") or {}) if isinstance(sh_obj.get("v23_4_spec"), dict) else {}
        ins_obj = dict(vs_obj.get("inset_card") or {}) if isinstance(vs_obj.get("inset_card"), dict) else {}
        topic_queries: list[str] = []
        comb_ins = f"{ins_obj.get('card_title', '')} {ins_obj.get('card_caption', '')} {sh_obj.get('visual', '')} {sh_obj.get('voice', '')}".lower()
        if "địa nhiệt" in comb_ins or "geothermal" in comb_ins:
            topic_queries.extend(["Nesjavellir geothermal power plant", "Hellisheidi geothermal power station", "Iceland geothermal power"])
        if any(t in comb_ins for t in ("cảng container", "chuỗi cung ứng", "cảng auckland", "container port", "linh kiện nhập khẩu", "nhiên liệu")):
            loc_tok = sanitize_card_title(str(vs_obj.get("location_label") or "Auckland")).split(",")[0].strip()
            topic_queries.extend([f"Ports of {loc_tok} container", f"{loc_tok} container ship", "container ship terminal"])
        queries_s = topic_queries + (_auto_photo_queries(sh_obj, map_layer) or [headline_txt])
        clean_cred = strip_forbidden_source_text(sh_obj.get("asset_credit") or "")
        pspec: dict[str, Any] = {
            "id": pid_s,
            "queries": queries_s,
            "credit": clean_cred,
            "license": str(sh_obj.get("asset_license") or ""),
            "optional": True,
        }
        if local_abs and local_abs.is_file():
            pspec["local_path"] = str(local_abs)
            if url_s:
                pspec["source_url"] = url_s
        elif url_s:
            pspec["url"] = url_s
        photos.append(pspec)
        return pid_s, clean_cred

    def _shot_pin_list(
        sh_lms: list[dict[str, Any]],
        *,
        flag_iso2: str = "",
        allow_vn_flag: bool = False,
        max_pins: int = 2,
    ) -> list[dict[str, Any]]:
        cleaned = [lm for lm in sh_lms if lm.get("kind") != "arch"] or sh_lms
        out_pins: list[dict[str, Any]] = []
        for idx_p, lm in enumerate(cleaned[:max(1, min(2, int(max_pins)))]):
            lbl_clean = strip_forbidden_source_text(lm["label"])
            pin_item: dict[str, Any] = {
                "id": lm["id"],
                "lon": float(lm["lon"]),
                "lat": float(lm["lat"]),
                "label": lbl_clean,
                "style": "editorial_tag" if idx_p == 0 else "white_pill",
                "hud_ring": idx_p == 0,
                "pulse": idx_p == 0,
                "delay": 0.0 if idx_p == 0 else 0.04,
            }
            if idx_p == 0 and flag_iso2 and (flag_iso2 != "vn" or allow_vn_flag) and not any(
                tok in lbl_clean.upper()
                for tok in ("ĐÔNG NAM Á", "BẮC BÁN CẦU", "BẮC CỰC", "CHÂU Á", "CHÂU ÂU", "CHUỖI ĐẢO")
            ):
                pin_item["flag_iso2"] = flag_iso2
                if flag_iso2 == "vn" and allow_vn_flag:
                    pin_item["allow_vn_sovereign_flag"] = True
            out_pins.append(pin_item)
        return out_pins

    prev_state: dict[str, Any] | None = None
    prev_mode = ""
    used_modes: set[str] = set()
    prev_transition = ""
    used_transitions: set[str] = set()
    last_hero: dict[str, Any] = ep_landmarks[0]
    last_country_ids: set[str] = set()

    for idx, sh in enumerate(shots):
        sid = str(sh["id"])
        chap_idx = -1
        voice = str(sh.get("voice") or "").strip()
        popup_raw = str(sh.get("popup") or "").strip()
        popup = strip_forbidden_source_text(popup_raw)
        visual_raw = str(sh.get("visual") or "").strip()
        visual_clean = _SOVEREIGNTY_BOILERPLATE_RE.sub(" ", visual_raw)
        vspec = dict(sh.get("v23_4_spec") or {}) if isinstance(sh.get("v23_4_spec"), dict) else {}
        raw_me_early = dict(sh.get("mapeffect_spec") or {}) if isinstance(sh.get("mapeffect_spec"), dict) else {}
        _avoid_h = (
            str(((vspec.get("inset_card") or {}).get("card_title") or "")),
            str(raw_me_early.get("callout_title") or ""),
            str(((raw_me_early.get("chart_spec") or {}).get("title") or "")),
        )
        headline_hint = "" if (vspec or raw_me_early) else str(sh.get("heading_hint") or "")
        headline = strip_forbidden_source_text(popup or _distill_doc_headline(voice, headline_hint, avoid_texts=_avoid_h))
        clauses = [strip_forbidden_source_text(c.strip()) for c in re.split(r"(?<!\d)(?<!TP)[.!?]+(?:\s+|$)", voice) if c.strip()]
        quote = clauses[0] if clauses else strip_forbidden_source_text(voice)
        sh_start_s = round(int(sh.get("start_frame", idx * 300)) / float(fps_val), 3)
        sh_end_s = round(int(sh.get("end_frame", (idx + 1) * 300)) / float(fps_val), 3)
        sh_frames = max(60, int(sh.get("end_frame", 300)) - int(sh.get("start_frame", 0)))
        sh_dur_s = max(1.5, sh_frames / float(fps_val))
        photo_end_u = max(0.45, min(0.76, 2.6 / sh_dur_s))

        voice_positive = _COMPARISON_CLAUSE_RE.sub(" ", voice)
        popup_positive = _COMPARISON_CLAUSE_RE.sub(" ", popup)
        visual_positive = _COMPARISON_CLAUSE_RE.sub(" ", visual_clean)
        sh_pos_txt = f"{popup_positive} {voice_positive}".strip()

        zoom_loc_txt = str(sh.get("zoom_location") or "").strip()
        zoom_mode = str(sh.get("zoom_mode") or "").strip().casefold()
        target_zoom_override = sh.get("target_zoom")
        cam_rule = str(sh.get("camera_rule") or "").strip().casefold()
        sh_all_txt = f"{popup} {voice} {visual_raw}"

        sh_lms = _match_signature_landmarks(zoom_loc_txt, []) if zoom_loc_txt else []
        if not sh_lms:
            sh_lms = _match_signature_landmarks(sh_pos_txt, [])
        if not sh_lms:
            sh_lms = _match_signature_landmarks(visual_positive, [])
        if not sh_lms:
            sh_countries_fallback = _match_signature_countries(f"{zoom_loc_txt} {sh_pos_txt} {visual_positive}", map_layer, trusted_map_data=False, fallback_vnm=False)
            fb_iso = str(sh_countries_fallback[0]["id"]) if sh_countries_fallback else ""
            if fb_iso in _COUNTRY_FALLBACK_CENTERS and not (is_world_episode and fb_iso == "VNM"):
                clon, clat, cz, clbl = _COUNTRY_FALLBACK_CENTERS[fb_iso]
                sh_lms = [{"lon": clon, "lat": clat, "close_zoom": cz, "label": clbl, "kind": "land", "id": f"fb_{fb_iso.lower()}"}]
            elif fb_iso == "VNM" and not is_world_episode:
                sh_lms = [{"lon": 106.80, "lat": 15.80, "close_zoom": 5.8, "label": "VIỆT NAM", "kind": "land", "id": "fb_vnm"}]
            else:
                sh_lms = [last_hero] + [lm for lm in ep_landmarks if lm != last_hero]
        hero = dict(sh_lms[0])
        if vspec.get("lat") is not None and vspec.get("lon") is not None:
            v_lon, v_lat = float(vspec["lon"]), float(vspec["lat"])
            v_z = float(vspec.get("zoom_end") or hero.get("close_zoom") or 11.2)
            v_lbl = strip_forbidden_source_text(sh_lms[0]["label"] if sh_lms else str(vspec.get("location_label") or "ĐỊA ĐIỂM"))
            if "bay từ " in v_lbl.lower():
                v_lbl = str(vspec.get("location_label") or v_lbl)
            if v_z >= 12.5 and v_lbl.upper() in {"VIỆT NAM", "HOA KỲ", "NGA", "TRUNG QUỐC"}:
                near_ep = min(ep_landmarks, key=lambda l: math.hypot(float(l.get("lon", 0)) - v_lon, float(l.get("lat", 0)) - v_lat), default=None)
                if near_ep and math.hypot(float(near_ep.get("lon", 0)) - v_lon, float(near_ep.get("lat", 0)) - v_lat) <= 0.25:
                    v_lbl = strip_forbidden_source_text(str(near_ep.get("label") or v_lbl))
            # Never label a geo pin with a foreign country name when explicit country_iso differs (e.g. UKRAINE over Benghazi, LBY)
            if vspec.get("country_iso"):
                exp_c3 = str(vspec["country_iso"]).strip().upper()
                fb_lbl_c3 = str(sh_lms[0].get("id") or "") if sh_lms else ""
                matched_lbl_c = _match_signature_countries(v_lbl, map_layer, trusted_map_data=False, fallback_vnm=False)
                if (
                    (fb_lbl_c3.startswith("fb_") and fb_lbl_c3[3:].upper() != exp_c3)
                    or (matched_lbl_c and str(matched_lbl_c[0].get("id") or "").upper() != exp_c3 and v_lbl.upper() == str(matched_lbl_c[0].get("label") or "").upper())
                ):
                    vis_lms = _match_signature_landmarks(visual_positive, []) if visual_positive else []
                    near_ep = min(ep_landmarks, key=lambda l: math.hypot(float(l.get("lon", 0)) - v_lon, float(l.get("lat", 0)) - v_lat), default=None)
                    if vis_lms:
                        v_lbl = strip_forbidden_source_text(str(vis_lms[0].get("label") or v_lbl))
                    elif near_ep and math.hypot(float(near_ep.get("lon", 0)) - v_lon, float(near_ep.get("lat", 0)) - v_lat) <= 0.35:
                        v_lbl = strip_forbidden_source_text(str(near_ep.get("label") or v_lbl))
                    elif exp_c3 in _COUNTRY_FALLBACK_CENTERS:
                        v_lbl = str(_COUNTRY_FALLBACK_CENTERS[exp_c3][3])
                    else:
                        v_lbl = str(vspec.get("location_label") or exp_c3)
            hero = {
                "id": f"v234_lm_{idx}",
                "lon": v_lon,
                "lat": v_lat,
                "label": v_lbl.upper()[:42],
                "kind": "facility" if v_z >= 12.5 else "land",
                "close_zoom": v_z,
            }
        last_hero = hero

        # Resolve per-shot active countries strictly from positive focus + zoom location + landmark country
        zoom_c_matched = _match_signature_countries(zoom_loc_txt, map_layer, trusted_map_data=False, fallback_vnm=False) if zoom_loc_txt else []
        sh_matched_c = zoom_c_matched or _match_signature_countries(f"{sh_pos_txt} {visual_positive}", map_layer, trusted_map_data=False, fallback_vnm=False)
        sh_country_ids = {str(c["id"]) for c in sh_matched_c}
        hero_iso = str(vspec.get("country_iso") or "").strip().upper() or _infer_landmark_iso3(hero)
        if hero_iso and hero_iso not in {"INTL", "GLOBAL", "EARTH", "WORLD"}:
            if hero_iso != "VNM" and "biển đông" not in sh_pos_txt.lower() and "toàn cảnh việt nam" not in sh_pos_txt.lower():
                sh_country_ids.discard("VNM")
            sh_country_ids.add(hero_iso)
            if vspec.get("country_iso"):
                sh_country_ids = {hero_iso}
            _ensure_country_in_osm_queries(osm_queries, hero_iso, is_world_episode=is_world_episode)
        elif hero_iso in {"INTL", "GLOBAL", "EARTH", "WORLD"}:
            sh_country_ids = {
                str(c["id"]) for c in sh_matched_c
                if str(c.get("id") or "") and not (is_world_episode and str(c.get("id")) == "VNM")
            }
        elif not sh_country_ids and last_country_ids:
            sh_country_ids = set(last_country_ids)
        if is_world_episode:
            sh_country_ids.discard("VNM")
        for _att_iso in (raw_me_early.get("attach_countries") or []):
            _ac = str(_att_iso or "").strip().upper()
            if _ac and _ac not in {"INTL", "GLOBAL", "EARTH", "WORLD"} and not (is_world_episode and _ac == "VNM"):
                sh_country_ids.add(_ac)
        for sc_id in sorted(sh_country_ids):
            _ensure_country_in_osm_queries(osm_queries, sc_id, is_world_episode=is_world_episode)
        urban_city_ids = {hero_iso} if (hero_iso and hero_iso not in {"VNM", "INTL", "GLOBAL", "EARTH", "WORLD"}) else ({str(c["id"]) for c in zoom_c_matched if str(c["id"]) != "VNM"})
        last_country_ids = set(sh_country_ids)

        country_label_by_iso.update({str(q.get("id")): str(q.get("label") or q.get("id")) for q in osm_queries if q.get("id")})

        has_subsite_anchor = hero.get("kind") == "facility" or float(hero.get("close_zoom") or 0.0) >= 13.5
        feature_type = str(vspec.get("feature_type") or "").strip().lower()
        is_facility_closeup = (
            zoom_mode == "facility_closeup"
            or (target_zoom_override is not None and float(target_zoom_override) >= 13.5)
            or (
                idx > 0
                and idx < n - 1
                and zoom_mode not in {"globe", "regional", "urban", "overview"}
                and (
                    hero.get("kind") == "facility"
                    or float(hero.get("close_zoom") or 0.0) >= 14.2
                    or (has_subsite_anchor and bool(_FACILITY_HINT_RE.search(sh_all_txt)))
                )
                and cam_rule not in {"wide_establish", "pull_back_context"}
            )
        )
        if "[zoom:" in sh_all_txt.lower() and any(k in sh_all_txt.lower() for k in ("sát công trình", "cận công trình", "sát địa điểm")):
            is_facility_closeup = True
        v_proj = str(vspec.get("projection") or "").strip().lower()
        v_zend = vspec.get("zoom_end")
        is_globe_zoom = (
            zoom_mode == "globe"
            or v_proj == "globe"
            or (v_zend is not None and float(v_zend) < 5.8)
        ) and not is_facility_closeup
        if is_globe_zoom:
            is_facility_closeup = False
            is_urban_zoom = False
            is_regional_zoom = False
        else:
            is_urban_zoom = (zoom_mode == "urban") and not is_facility_closeup
            is_regional_zoom = (zoom_mode == "regional") and not is_facility_closeup

        sh_local_routes = _build_signature_routes(sh_pos_txt.lower(), sh_lms, ep_vehicle, map_layer, trusted_map_data=False)
        valid_local_routes = [
            rt for rt in sh_local_routes
            if isinstance(rt, dict) and isinstance(rt.get("points"), list) and len(rt["points"]) >= 2
            and math.hypot(((rt["points"][-1][0] - rt["points"][0][0] + 540.0) % 360.0) - 180.0, rt["points"][-1][1] - rt["points"][0][1]) >= 0.02
        ]
        vspec_pts = [p for p in (vspec.get("route_points") or []) if isinstance(p, (list, tuple)) and len(p) >= 2]
        has_sh_corridor = bool(len(vspec_pts) >= 2 or valid_local_routes)

        if is_globe_zoom or feature_type in {"globe", "macro_globe"}:
            feature_type = "macro_globe"
        elif not feature_type:
            feature_type = classify_geo_feature_type(
                sh_all_txt,
                target_name=str(hero.get("label") or ""),
                zoom_loc_txt=zoom_loc_txt,
                hero_kind=str(hero.get("kind") or ""),
                zoom_mode=zoom_mode,
                is_globe_zoom=is_globe_zoom,
                is_regional_zoom=is_regional_zoom,
                is_urban_zoom=is_urban_zoom,
                is_facility_closeup=is_facility_closeup,
                has_corridor=has_sh_corridor,
            )
        if feature_type == "natural_broad" and vspec.get("zoom_end") is None:
            # Never lock broad natural landmarks (lakes/deserts/ranges) into over-zoomed closeup
            target_zoom_override = None
            is_facility_closeup = False
            is_urban_zoom = False

        primary_iso = hero_iso or (str(sh_matched_c[0]["id"]) if sh_matched_c else (next(iter(sh_country_ids)) if sh_country_ids else ("VNM" if not is_world_episode else "GLOBAL")))
        if is_world_episode and primary_iso == "VNM":
            primary_iso = next((c for c in sh_country_ids if c != "VNM"), "GLOBAL")

        zoom_tier = infer_shot_zoom_tier(
            zoom_mode,
            float(target_zoom_override) if target_zoom_override is not None else None,
            str(hero.get("kind") or ""),
            float(hero.get("close_zoom") or 6.0),
            is_facility_closeup,
            is_urban_zoom,
            is_regional_zoom,
            is_globe_zoom,
            idx,
            n,
            feature_type=feature_type,
        )

        pin_flag_iso2 = _ISO3_TO_ISO2.get(primary_iso, "") if (primary_iso not in {"INTL", "GLOBAL", "EARTH", "WORLD"} and ("cờ tròn" in sh_all_txt.lower() or len(sh_country_ids) == 1)) else ""
        has_biendong_or_vn_overview_cue = (not is_world_episode) and (
            bool(vspec.get("requires_vn_sovereignty", False))
            or any(tok in f"{zoom_loc_txt} {sh_pos_txt} {visual_positive}".lower() for tok in ("biển đông", "hoàng sa", "trường sa", "toàn cảnh việt nam", "toàn cảnh bản đồ việt nam", "chủ quyền"))
            or ("vnm" in {c.lower() for c in sh_country_ids} and zoom_tier in {"globe", "regional"} and not vspec)
        )
        allow_vn_ov_badge = bool(has_biendong_or_vn_overview_cue and not is_facility_closeup and not is_urban_zoom and primary_iso == "VNM")

        inset_spec = vspec.get("inset_card") if isinstance(vspec.get("inset_card"), dict) else None
        has_explicit_media = bool(str(sh.get("asset_url") or "").strip()) or any(
            isinstance(ov, dict) and ov.get("type") in {"sourced_image", "reference_photo"} and ov.get("path")
            for ov in (sh.get("overlays") or [])
        )
        has_chart_directive = isinstance(raw_me_early.get("chart_spec"), dict)
        has_callout_directive = isinstance(raw_me_early.get("callout_directive"), dict)
        has_template_popup = isinstance(raw_me_early.get("template_popup"), dict)
        has_timeline_stamp = bool(isinstance(raw_me_early.get("historical_stamp"), dict) and raw_me_early["historical_stamp"].get("mode") == "timeline_ribbon")
        is_magnifier_callout = str(raw_me_early.get("callout_preset") or "").strip().lower() in {"callout_kinh_lup", "magnifier_zoom_lens"}
        allow_photo = bool((has_explicit_media or (inset_spec and not has_template_popup)) and not has_chart_directive)
        pid_photo, cred_txt = _register_photo(sh, headline) if allow_photo else ("", "")
        allow_l6_photo_card = bool(allow_photo and pid_photo and not is_magnifier_callout)
        tp_preset_early = str((raw_me_early.get("template_popup") or {}).get("preset") or "").strip().lower() if has_template_popup else ""
        tp_coexist_early = bool(
            has_template_popup
            and (tp_preset_early == "pc_so" or bool((raw_me_early.get("template_popup") or {}).get("coexist_with_photo_card")))
            and allow_l6_photo_card
        )
        co_side_early = str((raw_me_early.get("callout_directive") or {}).get("anchor_side") or "").strip().lower() if has_callout_directive else ""
        has_right_callout = bool(has_callout_directive and not allow_l6_photo_card and co_side_early != "left")
        has_right_l6_card = bool(allow_l6_photo_card or has_chart_directive or is_magnifier_callout or (has_template_popup and not tp_coexist_early) or has_timeline_stamp or has_right_callout)

        vs_split = list(vspec.get("split_compare") or []) if isinstance(vspec.get("split_compare"), list) else []
        is_dual_split = len(vs_split) >= 2
        cmp_wdg = _extract_v23_4_airport_widget(popup, voice, str(vspec.get("overlay_dynamic") or ""))
        if cmp_wdg and cmp_wdg.get("type") == "comparison_bar_card" and has_biendong_or_vn_overview_cue:
            cmp_wdg["x"] = 0.08
            cmp_wdg["width"] = 0.50
            cmp_wdg["y"] = 0.455
        is_fin_q = (idx == n - 1) and str(popup or "").strip().endswith("?")
        authored_cu = vspec.get("count_up_card") if isinstance(vspec.get("count_up_card"), dict) else None
        authored_cu_wdg: dict[str, Any] | None = None
        if authored_cu and not is_dual_split and not allow_l6_photo_card and not has_chart_directive and not is_magnifier_callout:
            cu_num = float(authored_cu.get("number") or 0.0)
            if cu_num > 0.0:
                is_alert_cu = any(t in sh_all_txt.lower() for t in ("cảnh báo", "chạy", "nguy", "thiếu", "bụi", "nổ", "còn lại", "chưa kịp"))
                authored_cu_wdg = {
                    "type": "editorial_big_stat",
                    **({"prefix": str(authored_cu["prefix"]).upper()} if authored_cu.get("prefix") else {}),
                    "number": cu_num,
                    "decimals": int(authored_cu.get("decimals", 0)),
                    "unit": str(authored_cu.get("unit") or "").upper(),
                    "caption": str(authored_cu.get("caption") or "").upper(),
                    "anchor_pin": "",
                    "accent": "coral" if is_alert_cu else "gold",
                    "shot_dur_s": round(sh_dur_s, 3),
                    "y": 0.50,
                    "x": 0.08,
                    "width": 0.48,
                    "delay": 0.12,
                }
        dense_me_visual = bool(
            has_chart_directive
            or has_callout_directive
            or has_template_popup
            or is_magnifier_callout
            or allow_l6_photo_card
            or raw_me_early.get("auto_zoning_directive")
            or raw_me_early.get("radar_radius_km")
            or raw_me_early.get("radar_auto")
            or raw_me_early.get("real_routing_directive")
            or raw_me_early.get("real_routing_semantic")
            or raw_me_early.get("moving_objects_3d")
            or raw_me_early.get("enable_moving_flag")
            or raw_me_early.get("zoning_glow")
            or raw_me_early.get("pin_directives")
            or raw_me_early.get("historical_stamp")
            or raw_me_early.get("weather_directives")
        )
        big_stat_wdg = (
            None
            if (is_dual_split or has_chart_directive or has_callout_directive or has_template_popup or is_magnifier_callout or allow_l6_photo_card)
            else (
                authored_cu_wdg
                or cmp_wdg
                or (
                    None
                    if dense_me_visual
                    else _extract_big_stat_spec(
                        popup,
                        voice,
                        anchor_pin="",
                        shot_dur_s=sh_dur_s,
                        overlay_hint=str(vspec.get("overlay_dynamic") or ""),
                        is_finale_question=is_fin_q,
                        headline=headline,
                    )
                )
            )
        )
        pin_cap = 1 if (is_facility_closeup or is_urban_zoom or big_stat_wdg or has_right_l6_card) else 2
        sh_pins = _shot_pin_list([hero] if pin_cap == 1 else sh_lms, flag_iso2=pin_flag_iso2, allow_vn_flag=allow_vn_ov_badge, max_pins=pin_cap)
        if big_stat_wdg and big_stat_wdg.get("type") == "editorial_big_stat" and sh_pins:
            big_stat_wdg["anchor_pin"] = sh_pins[0]["id"]

        fallback_cmp: dict[str, Any] = big_stat_wdg or {
            "type": "comparison_bar_card",
            "rows": [
                {"label": (clauses[0][:30] if clauses else headline[:30]), "value": 92, "display": popup or headline[:14], "color": "amber"},
                {"label": (clauses[1][:30] if len(clauses) > 1 else "TRỌNG TÂM ĐỊA LÝ"), "value": 64, "display": "ĐỐI CHIẾU", "color": "cyan"},
            ],
            "y": 0.49,
        }

        target_lon = float(hero["lon"])
        target_lat = float(hero["lat"])
        base_z = float(target_zoom_override) if target_zoom_override is not None else float(vspec.get("zoom_end") or hero.get("close_zoom") or 6.2)
        if feature_type == "natural_broad" and vspec.get("zoom_end") is None and not (7.5 <= base_z <= 10.0):
            base_z = 8.6
        if not vspec and primary_iso == "VNM" and zoom_tier == "regional" and any(t in f"{zoom_loc_txt} {sh_pos_txt} {visual_raw}".lower() for t in ("biển đông", "toàn cảnh", "hoàng sa", "trường sa")):
            target_lon, target_lat = 109.20, 15.20
            base_z = 5.45

        dist_prev = 0.0
        country_changed = False
        prev_primary_iso = str(prev_state.get("primary_iso") or "") if prev_state else ""
        if prev_state is not None:
            dlon_p = ((target_lon - float(prev_state["center"][0]) + 540.0) % 360.0) - 180.0
            dist_prev = math.hypot(dlon_p, target_lat - float(prev_state["center"][1]))
            country_changed = bool(sh_country_ids and prev_state["countries"] and sh_country_ids != prev_state["countries"])
        is_same_site = bool(prev_state is not None and dist_prev < 0.08 and (not prev_primary_iso or prev_primary_iso == primary_iso))
        same_site_streak = (int(prev_state.get("same_site_streak", 0)) + 1) if (is_same_site and prev_state is not None) else 0

        v_cam_req = str(vspec.get("camera_mode") or "").strip().lower()
        if v_cam_req and v_cam_req in {"globe_spin_dive", "parabolic_fly_to", "aerial_orbit_3d", "corridor_tracking", "topdown_tactical_reveal", "orbital_pullout"} and v_cam_req != prev_mode:
            camera_mode = v_cam_req
        else:
            camera_mode = pick_v23_4_camera_mode(
                idx,
                n,
                prev_mode=prev_mode,
                used_modes=used_modes,
                zoom_tier=zoom_tier,
                dist_from_prev_deg=dist_prev,
                country_changed=country_changed,
                has_corridor=has_sh_corridor,
                text_all=sh_all_txt,
                cam_rule=cam_rule,
                feature_type=feature_type,
            )
        used_modes.add(camera_mode)
        prev_mode = camera_mode

        fly_prev_lon = float(vspec["from_lon"]) if vspec.get("from_lon") is not None else (float(prev_state["center"][0]) if prev_state else None)
        fly_prev_lat = float(vspec["from_lat"]) if vspec.get("from_lat") is not None else (float(prev_state["center"][1]) if prev_state else None)
        cam_params = build_cam_v23_4_params(
            camera_mode=camera_mode,
            zoom_tier=zoom_tier,
            lon=target_lon,
            lat=target_lat,
            base_zoom=base_z,
            prev_lon=fly_prev_lon,
            prev_lat=fly_prev_lat,
            prev_zoom=(float(prev_state["zoom"]) if prev_state else None),
            corridor_points=(vspec_pts or (valid_local_routes[0]["points"] if valid_local_routes else None)),
            shot_idx=idx,
            country_iso=primary_iso,
            prev_country_iso=prev_primary_iso,
            prev_bearing_end=(float(prev_state["bearing_end"]) if (prev_state and prev_state.get("bearing_end") is not None) else None),
            same_site_streak=same_site_streak,
            feature_type=feature_type,
            explicit_zoom_start=vspec.get("zoom_start"),
            explicit_zoom_mid=vspec.get("zoom_mid"),
            explicit_zoom_end=vspec.get("zoom_end"),
            explicit_pitch=vspec.get("pitch"),
            explicit_bearing_start=vspec.get("bearing_start"),
            explicit_bearing_end=vspec.get("bearing_end"),
        )
        raw_tr_req = str(vspec.get("transition_in") or "").strip().lower()
        v_tr_req = {
            "smooth_dive": "globe_arc",
            "zoom_dive": "speed_ramp_zoom",
            "dive": "globe_arc",
        }.get(raw_tr_req, raw_tr_req)
        trans_kind, trans_dur_s, trans_dir = pick_v23_4_transition(
            idx,
            prev_state=prev_state,
            prev_transition=prev_transition,
            used_transitions=used_transitions,
            cur_lon=target_lon,
            cur_lat=target_lat,
            cur_zoom=cam_params["zoom_end"],
            cur_tier=zoom_tier,
            country_changed=country_changed,
            camera_mode=camera_mode,
            text_all=sh_all_txt,
        )
        if idx > 0 and v_tr_req in {"globe_arc", "whip_pan_blur", "speed_ramp_zoom", "split_compare_wipe", "beacon_match_cut"} and v_tr_req != prev_transition:
            if not (is_same_site and v_tr_req in {"speed_ramp_zoom", "globe_arc"}):
                trans_kind = v_tr_req
                trans_dur_s = {"globe_arc": 0.40, "whip_pan_blur": 0.25, "speed_ramp_zoom": 0.34, "split_compare_wipe": 0.32, "beacon_match_cut": 0.30}[trans_kind]
        if idx > 0:
            prev_transition = trans_kind
            used_transitions.add(trans_kind)
        if prev_state and is_same_site and trans_kind == "none":
            # Carry the previous viewport through a continuous same-site edit.
            cam_params["center"] = list(prev_state["end_center"])
            cam_params["zoom_start"] = prev_state["zoom"]
            cam_params["bearing_start"] = prev_state["bearing_end"]
            cam_params["pitch_start"] = prev_state["pitch_end"]
        trans_dict = {
            "kind": trans_kind,
            "duration_s": trans_dur_s,
            "duration_frames": max(4, min(20, round(trans_dur_s * fps_val))),
            "direction": [round(trans_dir[0], 3), round(trans_dir[1], 3)],
        } if idx > 0 and trans_kind != "none" else None

        def _compute_shot_polys(eff_zoom: float, is_globe: bool) -> list[dict[str, Any]]:
            if is_world_episode and "VNM" in sh_country_ids:
                return []
            if (not is_globe) and (is_facility_closeup or eff_zoom >= 13.0):
                site_p = _airport_perimeter_polygon(target_lon, target_lat, sh_all_txt)
                return site_p
            show_arch = bool(
                (not is_world_episode)
                and (primary_iso == "VNM")
                and ("VNM" in sh_country_ids)
                and (is_globe or eff_zoom < 9.5)
                and (has_biendong_or_vn_overview_cue or eff_zoom < 6.4)
            )
            if eff_zoom >= 9.5 and not any(t in f"{zoom_loc_txt} {sh_pos_txt}".lower() for t in ("hoàng sa", "trường sa", "biển đông")):
                show_arch = False
            if (not is_globe) and zoom_tier == "urban":
                city_ids = {c for c in urban_city_ids if c != "VNM"}
                if city_ids:
                    return _shot_focus_polygons(osm_queries, city_ids, flag_fill=True, show_archipelagos=False)
                return _airport_perimeter_polygon(target_lon, target_lat, sh_all_txt)
            return _shot_focus_polygons(osm_queries, sh_country_ids, flag_fill=True, show_archipelagos=show_arch)

        is_reverse_flow = bool(re.search(r"mùa\s*khô|xả\s*ngược|cứu\s*hạn", sh_all_txt, re.I)) and ("tonle" in low_all or "biển hồ" in low_all)
        has_explicit_route_intent = bool(
            vspec_pts
            or vspec.get("from_lon")
            or raw_me_early.get("real_routing_directive")
            or raw_me_early.get("real_routing_semantic")
            or raw_me_early.get("zoning_glow")
            or not (
                raw_me_early.get("pin_directives")
                or raw_me_early.get("radar_auto")
                or raw_me_early.get("radar_radius_km")
                or raw_me_early.get("moving_objects_3d")
                or raw_me_early.get("weather_directives")
            )
        )
        # V23.5: 100% per-shot trim-path reset (only draw routes declared/meaningful for current shot, never Finale or stray landmark leaks)
        default_rt = [] if (is_facility_closeup or (idx == n - 1 and not vspec_pts) or not has_explicit_route_intent) else [
            {
                "points": rt["points"],
                "color": rt.get("color", "cyan"),
                "animated_arrow": True,
                "moving_arrows": bool(rt.get("moving_arrows", True)),
                "dashed": bool(rt.get("dashed", False)),
                "white_core": True,
                "glow": True,
                "delay": 0.06,
                "draw_duration": 0.62,
                "start_progress": 0.05,
                **({"reverse_flow": True} if is_reverse_flow else {}),
                **({"vehicle": rt["vehicle"]} if rt.get("vehicle") else {}),
            }
            for rt in valid_local_routes[:1]
        ]
        if vspec or "gia bình" in low_all or "long thành" in low_all:
            shot_routes, extra_pins = _shot_v23_4_routes_and_pins(sh_all_txt, vspec, default_rt)
            shot_routes = [
                rt for rt in shot_routes
                if isinstance(rt, dict) and isinstance(rt.get("points"), list) and len(rt["points"]) >= 2
                and math.hypot(((rt["points"][-1][0] - rt["points"][0][0] + 540.0) % 360.0) - 180.0, rt["points"][-1][1] - rt["points"][0][1]) >= 0.02
            ]
            if idx == n - 1 and not vspec_pts and not vspec.get("from_lon"):
                shot_routes = []
            globe_routes = list(shot_routes)
            if is_facility_closeup and camera_mode != "corridor_tracking" and "cao tốc" not in sh_all_txt.lower() and "đại lộ" not in sh_all_txt.lower():
                shot_routes = []
            if extra_pins and not is_facility_closeup:
                sh_pins = extra_pins[:4]
        else:
            shot_routes = default_rt
            globe_routes = list(shot_routes)

        sem_zones, sem_routes, sem_pins, sem_isos = _extract_v23_5_semantic_overlays_and_routes(
            sh_all_txt,
            str(vspec.get("overlay_dynamic") or ""),
            primary_iso,
            target_lon,
            target_lat,
            sh_matched_c,
            idx == n - 1,
        )
        if sem_isos:
            for s_iso in sorted(sem_isos):
                if is_world_episode and s_iso == "VNM":
                    continue
                sh_country_ids.add(s_iso)
                _ensure_country_in_osm_queries(osm_queries, s_iso, is_world_episode=is_world_episode)
        if sem_routes and idx < n - 1:
            shot_routes = list(shot_routes) + list(sem_routes)
            globe_routes = list(globe_routes) + list(sem_routes)
        if sem_pins:
            sh_pins = list(sem_pins[:3]) if idx == n - 1 else (list(sh_pins) + list(sem_pins))[:3]

        common_map_fx: dict[str, Any] = {
            "camera_duration": 1.0,
            "shot_dur_s": round(sh_dur_s, 3),
            "spotlight_retain": 0.66 if not is_facility_closeup else 0.78,
            "focus_dimming": 0.34 if not is_facility_closeup else 0.22,
            "vignette_strength": 0.16,
            "hillshade_strength": 0.0,
            "water_specular": True,
            "sat": 1.08,
            "contrast": 1.08,
            "brightness": 1.15,
            "instant_overlays": True,
        }

        traj_audit_fn = make_trajectory_fn(cam_params)
        z_min_traj = min(traj_audit_fn(k / 24.0)[2] for k in range(25))
        z_max_traj = max(cam_params["zoom_start"], cam_params["zoom_end"], *( [traj_audit_fn(0.5)[2]] ))
        needs_globe = z_min_traj < 5.8
        pure_globe = (z_max_traj < 5.8) or (z_min_traj < 5.6 and z_max_traj <= 6.18)

        polys_for_audit = _compute_shot_polys(cam_params["zoom_end"], is_globe=needs_globe)
        mid = f"sig_map_{sid.lower()}"
        gid = f"sig_globe_{sid.lower()}"

        if is_dual_split:
            sp_top, sp_bot = vs_split[0], vs_split[1]
            top_p = build_cam_v23_4_params(
                camera_mode="topdown_tactical_reveal",
                zoom_tier=zoom_tier,
                lon=float(sp_top["lon"]),
                lat=float(sp_top["lat"]),
                base_zoom=base_z,
                shot_idx=idx,
                country_iso=primary_iso,
                explicit_zoom_start=vspec.get("zoom_start"),
                explicit_zoom_end=vspec.get("zoom_end"),
                explicit_pitch=vspec.get("pitch"),
                explicit_bearing_start=vspec.get("bearing_start"),
                explicit_bearing_end=vspec.get("bearing_end"),
            )
            bot_p = build_cam_v23_4_params(
                camera_mode="topdown_tactical_reveal",
                zoom_tier=zoom_tier,
                lon=float(sp_bot["lon"]),
                lat=float(sp_bot["lat"]),
                base_zoom=base_z,
                shot_idx=idx,
                country_iso=primary_iso,
                explicit_zoom_start=vspec.get("zoom_start"),
                explicit_zoom_end=vspec.get("zoom_end"),
                explicit_pitch=vspec.get("pitch"),
                explicit_bearing_start=vspec.get("bearing_start"),
                explicit_bearing_end=vspec.get("bearing_end"),
            )
            mid_bot = f"{mid}_bot"
            maps.append({
                "id": mid,
                "center": top_p["center"],
                "end_center": top_p["end_center"],
                "zoom": top_p["zoom_start"],
                "end_zoom": top_p["zoom_end"],
                "bearing_deg": top_p["bearing_start"],
                "end_bearing_deg": top_p["bearing_end"],
                "tilt_deg": top_p["pitch_start"],
                "end_tilt_deg": top_p["pitch_end"],
                "cam_v23_4": top_p,
                "map_cx": 0.50,
                "map_cy": 0.39,
                "provider": "esri_world",
                "polygons": _airport_perimeter_polygon(float(sp_top["lon"]), float(sp_top["lat"]), str(sp_top["label"])),
                "routes": [],
                "diorama_props": [],
                "pins": [{"id": "split_top_p", "lon": float(sp_top["lon"]), "lat": float(sp_top["lat"]), "label": str(sp_top["label"]).upper(), "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0}],
                **{**common_map_fx, "spotlight_retain": 0.68, "focus_dimming": 0.32},
            })
            maps.append({
                "id": mid_bot,
                "center": bot_p["center"],
                "end_center": bot_p["end_center"],
                "zoom": bot_p["zoom_start"],
                "end_zoom": bot_p["zoom_end"],
                "bearing_deg": bot_p["bearing_start"],
                "end_bearing_deg": bot_p["bearing_end"],
                "tilt_deg": bot_p["pitch_start"],
                "end_tilt_deg": bot_p["pitch_end"],
                "cam_v23_4": bot_p,
                "map_cx": 0.50,
                "map_cy": 0.59,
                "provider": "esri_world",
                "polygons": _airport_perimeter_polygon(float(sp_bot["lon"]), float(sp_bot["lat"]), str(sp_bot["label"])),
                "routes": [],
                "diorama_props": [],
                "pins": [{"id": "split_bot_p", "lon": float(sp_bot["lon"]), "lat": float(sp_bot["lat"]), "label": str(sp_bot["label"]).upper(), "label_pos": "above", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.04}],
                **{**common_map_fx, "spotlight_retain": 0.68, "focus_dimming": 0.32},
            })
        sh_tactical = (
            sh.get("tactical_overlays")
            if isinstance(sh.get("tactical_overlays"), dict)
            else (vspec.get("tactical_overlays") if isinstance(vspec.get("tactical_overlays"), dict) else None)
        )
        raw_me_spec = dict(sh.get("mapeffect_spec") or {}) if isinstance(sh.get("mapeffect_spec"), dict) else {}
        me_layers: dict[str, Any] = copy.deepcopy(raw_me_spec)
        # Generalized V23.5.2 contextual hydration (100% data/tag-driven, zero episode hardcoding)
        low_ov = f"{sh_all_txt} {vspec.get('overlay_dynamic', '')}".lower()
        _strike_vw = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
        _strike_vh = _strike_vw * (1920.0 / 1080.0) * max(0.35, math.cos(math.radians(target_lat)))
        _mo_hints = {str(m.get("placement_hint") or "") for m in (me_layers.get("moving_objects_3d") or []) if isinstance(m, dict)}
        _has_coastal_strike = bool(_mo_hints & {"coastal_launcher", "offshore_target"}) or any(
            k in low_ov for k in ("bệ phóng", "từ bờ", "tàu mục tiêu", "mục tiêu giả định", "ngoài khơi biển đông")
        )
        _launcher_ll = (
            round(target_lon - _strike_vw * (0.21 if has_right_l6_card else 0.19), 5),
            round(target_lat - _strike_vh * 0.09, 5),
        )
        if _has_coastal_strike and not _point_on_land_ne(_launcher_ll[0], _launcher_ll[1]):
            best_ll: tuple[float, float] | None = None
            best_d2 = 1e9
            for s_lat in (-0.36, -0.30, -0.24, -0.18, -0.12, -0.06, 0.0, 0.08):
                for s_lon in (-0.28, -0.22, -0.16, -0.10, -0.04, -0.34, 0.02):
                    c_ln = round(target_lon + _strike_vw * s_lon, 5)
                    c_lt = round(target_lat + _strike_vh * s_lat, 5)
                    if _point_on_land_ne(c_ln, c_lt):
                        d2 = (c_ln - _launcher_ll[0]) ** 2 + (c_lt - _launcher_ll[1]) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
                            best_ll = (c_ln, c_lt)
            if best_ll is not None:
                _launcher_ll = best_ll
        _strike_target_ll = (
            round(target_lon + _strike_vw * (0.08 if has_right_l6_card else 0.18), 5),
            round(target_lat + _strike_vh * (0.12 if has_right_l6_card else 0.10), 5),
        )

        # 1. Converging globe routes + moving flags across multiple attach_countries
        if me_layers.get("enable_moving_flag") and len(me_layers.get("attach_countries") or []) >= 2:
            from .tokens import slerp_lonlat
            conv_arcs: list[list[list[float]]] = []
            for p_idx, p_iso_raw in enumerate(me_layers.get("attach_countries") or []):
                p_iso = str(p_iso_raw or "").strip().upper()
                if not p_iso or p_iso == primary_iso or p_iso not in _COUNTRY_FALLBACK_CENTERS:
                    continue
                plon, plat = _COUNTRY_FALLBACK_CENTERS[p_iso][:2]
                r1, r2 = math.radians(plat), math.radians(target_lat)
                dl_r = math.radians(((target_lon - plon + 540.0) % 360.0) - 180.0)
                cos_d = max(-1.0, min(1.0, math.sin(r1) * math.sin(r2) + math.cos(r1) * math.cos(r2) * math.cos(dl_r)))
                ang_deg = math.degrees(math.acos(cos_d))
                u0 = max(0.0, 1.0 - 56.0 / max(1.0, ang_deg))
                arc_pts: list[list[float]] = []
                for k_pt in range(15):
                    uk = u0 + (0.98 - u0) * (k_pt / 14.0)
                    cln, clt, _ = slerp_lonlat(plon, plat, target_lon, target_lat, uk)
                    clt = max(-82.0, min(82.0, clt + math.sin(math.pi * (k_pt / 14.0)) * (4.5 if p_idx % 2 == 0 else -3.5)))
                    arc_pts.append([round(cln, 4), round(clt, 4)])
                arc_col = "cyan" if len(conv_arcs) % 2 == 0 else "amber"
                flag_col = "cyan" if len(conv_arcs) % 2 == 0 else "red"
                conv_arcs.append(arc_pts)
                me_layers.setdefault("real_routes", []).append({
                    "points": arc_pts, "mode": "duong_bay", "color": arc_col,
                    "animated_arrow": True, "moving_arrows": True, "white_core": True, "glow": True,
                    "delay": 0.04 + 0.08 * len(conv_arcs),
                })
                me_layers.setdefault("country_flags", []).append({
                    "country_iso": p_iso, "mode": "moving_flag", "points": arc_pts,
                    "color": flag_col, "delay": 0.05 + 0.08 * len(conv_arcs), "duration": 0.72,
                })
            if conv_arcs:
                for mo_i, _mo in enumerate(me_layers.get("moving_objects_3d") or []):
                    if isinstance(_mo, dict) and not _mo.get("points") and "lon" not in _mo:
                        _mo["points"] = list(conv_arcs[mo_i % len(conv_arcs)])
                        _mo.setdefault("duration", 0.78)
                        _mo.setdefault("delay", 0.06 + 0.08 * mo_i)
                        _mo.setdefault("scale_ratio", 0.125)

        # 2. Pin-flag mode for national/provincial overview anchors
        if me_layers.get("enable_pin_flag"):
            pf_isos = [
                str(c).strip().upper()
                for c in (me_layers.get("attach_countries") or [])
                if str(c).strip().upper() not in {"", "INTL", "GLOBAL", "EARTH", "WORLD"}
            ]
            if not pf_isos and primary_iso not in {"INTL", "GLOBAL", "EARTH", "WORLD"}:
                pf_isos = [primary_iso]
            for pf_iso in pf_isos[:2]:
                pf_lon = 105.8542 if (pf_iso == "VNM" and z_max_traj < 7.5) else target_lon
                pf_lat = 21.0285 if (pf_iso == "VNM" and z_max_traj < 7.5) else target_lat
                me_layers.setdefault("country_flags", []).append({
                    "country_iso": pf_iso, "mode": "pin_flag", "lon": pf_lon, "lat": pf_lat, "delay": 0.06,
                })

        # 3. Auto-zoning (VN 34-province NQ 202/2025 or facility nested subzones)
        az_dir = me_layers.get("auto_zoning_directive")
        if isinstance(az_dir, dict) and not me_layers.get("auto_zones"):
            if str(az_dir.get("admin_level") or "") == "province_2025_34":
                from .mapeffect_engine.auto_zoning import build_vn_34_provinces_zones
                me_layers["auto_zones"] = build_vn_34_provinces_zones(highlight_query="Hà Nội")
        zg_dir = me_layers.get("zoning_glow")
        if isinstance(zg_dir, dict) and zg_dir.get("enabled") and not me_layers.get("auto_zones"):
            zg_raw = str(zg_dir.get("raw") or "").lower()
            if any(k in zg_raw for k in ("tuyến hàng hải", "luồng tàu", "song song", "hai vạch")):
                px_scale = 360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))
                half_w = max(0.025, min(2.4, 1080.0 * px_scale * 0.34))
                arch_h = half_w * 0.24
                sep_lat = half_w * 0.095
                u_steps = [k / 8.0 for k in range(9)]
                lane_north = [
                    [
                        round(target_lon + (-1.0 + 2.0 * u_k) * half_w, 5),
                        round(target_lat - arch_h * 0.55 + arch_h * math.sin(math.pi * u_k) + sep_lat * 0.5, 5),
                    ]
                    for u_k in u_steps
                ]
                lane_south = [
                    [
                        round(target_lon + (1.0 - 2.0 * u_k) * half_w, 5),
                        round(target_lat - arch_h * 0.55 + arch_h * math.sin(math.pi * u_k) - sep_lat * 0.5, 5),
                    ]
                    for u_k in u_steps
                ]
                lane_col = "amber" if any(c in zg_raw for c in ("vàng cam", "cam", "đỏ")) else "cyan"
                me_layers["real_routes"] = [
                    {
                        "mode": "hai_trinh", "points": lane_north, "color": lane_col, "vehicle": "",
                        "dashed": False, "animated_arrow": True, "moving_arrows": True, "white_core": True, "glow": True, "delay": 0.05,
                    },
                    {
                        "mode": "hai_trinh", "points": lane_south, "color": lane_col, "vehicle": "",
                        "dashed": False, "animated_arrow": True, "moving_arrows": True, "white_core": True, "glow": True, "delay": 0.11,
                    },
                ]
                shot_routes = []
                globe_routes = []
            elif any(k in zg_raw for k in ("đường cung", "cung nối", "nối từ", "kéo dài")):
                arc_hits: list[tuple[int, float, float]] = []
                for pat_lm, ln_lm, lt_lm, *_ in _SIG_LANDMARK_GAZETTEER:
                    m_arc = re.search(pat_lm, zg_raw, re.I)
                    if m_arc:
                        arc_hits.append((m_arc.start(), float(ln_lm), float(lt_lm)))
                arc_hits.sort(key=lambda x: x[0])
                if _has_coastal_strike and any(k in zg_raw for k in ("bệ phóng", "xe phóng", "từ bờ", "mục tiêu", "khai hỏa", "bắn ra")):
                    p_a = _launcher_ll
                    p_b = _strike_target_ll
                elif len(arc_hits) >= 2:
                    p_a = (arc_hits[0][1], arc_hits[0][2])
                    p_b = (arc_hits[-1][1], arc_hits[-1][2])
                elif len(arc_hits) == 1:
                    p_a = (arc_hits[0][1], arc_hits[0][2])
                    p_b = (target_lon, target_lat)
                else:
                    p_a = (target_lon + 6.0, target_lat + 8.0)
                    p_b = (target_lon, target_lat)
                d_ln, d_lt = p_b[0] - p_a[0], p_b[1] - p_a[1]
                arc_len = max(1e-3, math.hypot(d_ln, d_lt))
                perp_ln, perp_lt = -d_lt / arc_len, d_ln / arc_len
                bow = min(3.2, arc_len * 0.18)
                arc_pts = [
                    [
                        round(p_a[0] + d_ln * (k / 14.0) + perp_ln * bow * math.sin(math.pi * (k / 14.0)), 5),
                        round(p_a[1] + d_lt * (k / 14.0) + perp_lt * bow * math.sin(math.pi * (k / 14.0)), 5),
                    ]
                    for k in range(15)
                ]
                arc_col = "red" if "đỏ" in zg_raw else ("amber" if ("vàng" in zg_raw or "cam" in zg_raw or (_has_coastal_strike and "xanh" not in zg_raw)) else "cyan")
                me_layers["real_routes"] = [{
                    "mode": "hai_trinh",
                    "points": arc_pts,
                    "color": arc_col,
                    "vehicle": "",
                    "dashed": False,
                    "animated_arrow": True,
                    "moving_arrows": True,
                    "white_core": True,
                    "glow": True,
                    "delay": 0.06,
                }]
                shot_routes = []
                globe_routes = []
            elif any(k in zg_raw for k in ("hai bên", "kẹp", "gọng kìm", "dải hành lang")):
                view_w_z = max(0.06, 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))))
                sp = max(0.28, view_w_z * 0.28)
                mid_col = "#22C55E" if "xanh" in zg_raw else "cyan"
                def _rect_poly(cx0: float, cy0: float, rx0: float, ry0: float) -> dict[str, Any]:
                    return {
                        "type": "Polygon",
                        "coordinates": [[
                            [round(cx0 - rx0, 5), round(cy0 - ry0 * 0.72, 5)],
                            [round(cx0, 5), round(cy0 - ry0, 5)],
                            [round(cx0 + rx0, 5), round(cy0 - ry0 * 0.68, 5)],
                            [round(cx0 + rx0, 5), round(cy0 + ry0 * 0.72, 5)],
                            [round(cx0, 5), round(cy0 + ry0, 5)],
                            [round(cx0 - rx0, 5), round(cy0 + ry0 * 0.68, 5)],
                            [round(cx0 - rx0, 5), round(cy0 - ry0 * 0.72, 5)],
                        ]],
                    }
                me_layers["auto_zones"] = [
                    {
                        "name": "flank_west",
                        "geometry": _rect_poly(target_lon - sp * 0.92, target_lat + sp * 0.24, sp * 0.48, sp * 0.36),
                        "color": "red",
                        "fill_alpha": 0.22,
                        "delay": 0.04,
                        "trace_duration": 0.36,
                        "width_ratio": 0.0028,
                    },
                    {
                        "name": "corridor_mid",
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[
                                [round(target_lon - sp * 0.56, 5), round(target_lat + sp * 0.16, 5)],
                                [round(target_lon + sp * 0.48, 5), round(target_lat + sp * 0.48, 5)],
                                [round(target_lon + sp * 0.58, 5), round(target_lat - sp * 0.12, 5)],
                                [round(target_lon - sp * 0.48, 5), round(target_lat - sp * 0.44, 5)],
                                [round(target_lon - sp * 0.56, 5), round(target_lat + sp * 0.16, 5)],
                            ]],
                        },
                        "color": mid_col,
                        "fill_alpha": 0.20,
                        "delay": 0.08,
                        "trace_duration": 0.36,
                        "width_ratio": 0.0032,
                    },
                    {
                        "name": "flank_east",
                        "geometry": _rect_poly(target_lon + sp * 0.88, target_lat - sp * 0.24, sp * 0.48, sp * 0.36),
                        "color": "red",
                        "fill_alpha": 0.22,
                        "delay": 0.06,
                        "trace_duration": 0.36,
                        "width_ratio": 0.0028,
                    },
                ]
            elif any(k in zg_raw for k in ("dải tuyến", "trải ngang", "từ đông sang tây", "tuyến vàng", "toàn tuyến", "tuyến đông–tây", "tuyến đông-tây", "đông–tây", "đông - tây")):
                if 88.0 <= target_lon <= 122.5 and 35.0 <= target_lat <= 44.5:
                    cor_pts = [
                        [119.7918, 39.9675], [118.2000, 40.4000], [116.0169, 40.3597],
                        [111.8000, 39.2000], [106.5000, 39.8000], [98.2147, 39.8017], [91.0000, 40.5000],
                    ]
                else:
                    vw_c = max(0.20, 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))))
                    cor_pts = [
                        [round(target_lon + (0.36 - 0.12 * k) * vw_c, 5), round(target_lat + math.sin(k * 0.9) * vw_c * 0.05, 5)]
                        for k in range(7)
                    ]
                me_layers["real_routes"] = [{
                    "mode": "oto",
                    "points": cor_pts,
                    "color": "gold" if "vàng" in zg_raw else "amber",
                    "vehicle": "",
                    "dashed": False,
                    "animated_arrow": True,
                    "moving_arrows": True,
                    "white_core": True,
                    "glow": True,
                    "width_ratio": 0.0068,
                    "delay": 0.05,
                    "draw_duration": 0.72,
                }]
                shot_routes = []
                globe_routes = []
            elif any(k in zg_raw for k in ("đường ranh giới", "đường biên giới", "dọc dãy", "ranh giới đỏ")):
                view_w_b = max(0.06, 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))))
                sp_b = max(0.24, view_w_b * 0.34)
                b_pts = [
                    [
                        round(target_lon + (-0.82 + 1.64 * (k / 10.0)) * sp_b + 0.09 * sp_b * math.sin(math.pi * 2.4 * (k / 10.0)), 5),
                        round(target_lat + (-0.92 + 1.84 * (k / 10.0)) * sp_b * 0.88 + 0.07 * sp_b * math.cos(math.pi * 2.0 * (k / 10.0)), 5),
                    ]
                    for k in range(11)
                ]
                b_col = "#EF4444" if "đỏ" in zg_raw else "#F97316"
                me_layers["real_routes"] = [{
                    "mode": "oto",
                    "points": b_pts,
                    "color": b_col,
                    "vehicle": "",
                    "dashed": False,
                    "white_core": True,
                    "glow": True,
                    "width_ratio": 0.0060,
                    "delay": 0.05,
                    "draw_duration": 0.68,
                }]
                shot_routes = []
                globe_routes = []
            elif any(k in zg_raw for k in ("cáp quang", "bó cáp", "biển đỏ", "bab-el-mandeb", "địa trung hải")):
                cor_pts = [
                    [32.30, 31.26], [32.55, 29.97], [34.50, 27.60],
                    [38.80, 21.50], [42.60, 14.50], [43.35, 12.65],
                    [45.10, 12.75], [51.00, 13.80],
                ]
                me_layers["real_routes"] = [{
                    "mode": "tau",
                    "points": cor_pts,
                    "color": "cyan" if "xanh" in zg_raw else "#F59E0B",
                    "vehicle": "",
                    "dashed": False,
                    "animated_arrow": True,
                    "moving_arrows": True,
                    "white_core": True,
                    "glow": True,
                    "width_ratio": 0.0064,
                    "delay": 0.05,
                    "draw_duration": 0.72,
                }]
                shot_routes = []
                globe_routes = []
            else:
                n_sub = int(zg_dir.get("nested_subzones") or 0)
                if n_sub == 0 and any(k in zg_raw for k in ("bờ biển", "ôm trọn", "hòn đảo", "đảo")):
                    from .mapeffect_engine.auto_zoning import lookup_admin_zone
                    c_query = str(hero.get("label") or "").strip()
                    if "phú quốc" in zg_raw or "phú quốc" in sh_all_txt.lower():
                        c_query = "Phú Quốc"
                    c_found = lookup_admin_zone(c_query, country_iso=primary_iso, allow_network=True) if c_query else None
                    c_geom = (c_found or {}).get("geometry") if isinstance(c_found, dict) else None
                    if not isinstance(c_geom, dict):
                        vw_c = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
                        rx_c = max(0.055, min(0.14, vw_c * 0.13))
                        ry_c = rx_c * 1.48
                        ring_c = [
                            [round(target_lon + rx_c * (0.95 if math.cos(k * math.tau / 20.0) > 0 else 0.78) * math.cos(k * math.tau / 20.0) * (1.0 - 0.18 * math.sin(k * math.tau / 20.0)), 5),
                             round(target_lat + ry_c * math.sin(k * math.tau / 20.0), 5)]
                            for k in range(20)
                        ]
                        ring_c.append(list(ring_c[0]))
                        c_geom = {"type": "Polygon", "coordinates": [ring_c]}
                    me_layers["auto_zones"] = [{
                        "name": c_query or "coastal_perimeter",
                        "geometry": c_geom,
                        "color": "#FACC15" if "vàng" in zg_raw else "cyan",
                        "fill_alpha": 0.08,
                        "delay": 0.04,
                        "trace_duration": 0.56,
                        "width_ratio": 0.0020,
                        "thin_ssaa": True,
                    }]
                else:
                    from .mapeffect_engine.auto_zoning import build_facility_nested_subzones
                    r_deg = max(0.0032, min(0.012, 65.0 / (2.0 ** max(6.0, z_max_traj))))
                    me_layers["auto_zones"] = build_facility_nested_subzones(target_lon, target_lat, count=n_sub, radius_deg=r_deg)
        if (has_chart_directive or is_magnifier_callout) and not vspec_pts and not me_layers.get("real_routing_directive"):
            shot_routes = []
            globe_routes = []

        # 4. Real OSRM/spline road routing & A->B distance ruler
        rrd = me_layers.get("real_routing_directive")
        if isinstance(rrd, dict) and not me_layers.get("real_routes"):
            f_pt, t_pt = rrd.get("from"), rrd.get("to")
            if isinstance(f_pt, (list, tuple)) and len(f_pt) >= 2 and isinstance(t_pt, (list, tuple)) and len(t_pt) >= 2:
                from .mapeffect_engine.real_routing import solve_real_route
                wps_ll = [(float(wp[0]), float(wp[1])) for wp in (rrd.get("waypoints") or []) if isinstance(wp, (list, tuple)) and len(wp) >= 2]
                solved_rt = solve_real_route(
                    (float(f_pt[0]), float(f_pt[1])),
                    (float(t_pt[0]), float(t_pt[1])),
                    mode=str(rrd.get("mode") or "oto"),
                    waypoints=wps_ll or None,
                    color=str(rrd.get("color") or "cyan"),
                )
                if not me_layers.get("moving_objects_3d") and wps_ll:
                    solved_rt["vehicle"] = ""
                me_layers["real_routes"] = [solved_rt]
                shot_routes = []
                for _mo in (me_layers.get("moving_objects_3d") or []):
                    if isinstance(_mo, dict) and not _mo.get("points") and "lon" not in _mo:
                        _mo["points"] = list(solved_rt["points"])
                        _mo.setdefault("duration", 0.78)
                        _mo.setdefault("delay", 0.08)
                        _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.085))
        elif isinstance(me_layers.get("real_routing_semantic"), dict) and not me_layers.get("real_routes"):
            from .mapeffect_engine.real_routing import solve_real_route
            sem_rt = me_layers["real_routing_semantic"]
            sem_raw = str(sem_rt.get("raw") or "").lower()
            s_hits_raw = sorted(
                ((m_s.start(), float(ln_s), float(lt_s))
                 for pat_s, ln_s, lt_s, *_ in _SIG_LANDMARK_GAZETTEER
                 for m_s in ([re.search(pat_s, sem_raw, re.I)] if re.search(pat_s, sem_raw, re.I) else [])),
                key=lambda x: x[0],
            )
            s_hits: list[tuple[int, float, float]] = []
            for h_item in s_hits_raw:
                if not any(abs(h_item[1] - ex[1]) <= 0.05 and abs(h_item[2] - ex[2]) <= 0.05 for ex in s_hits):
                    s_hits.append(h_item)
            orig_pt = (s_hits[0][1], s_hits[0][2]) if s_hits else (target_lon, round(target_lat + (0.025 if z_max_traj >= 10.5 else 0.55), 5))
            view_w_rt = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
            span_rt = (
                max(0.016, min(3.2, view_w_rt * 0.36))
                if z_max_traj >= 7.5
                else max(3.6, min(6.2, view_w_rt * 0.48))
            )
            rt_col = str(sem_rt.get("color") or "amber")
            rt_mode = str(sem_rt.get("mode") or "oto")
            if any(k in sem_raw for k in ("mũi hảo vọng", "vòng châu phi", "vòng qua mũi hảo vọng")):
                cape_pts = [
                    (-9.0, 36.5), (-17.5, 14.7), (-8.0, -4.0),
                    (18.42, -34.36), (45.0, -12.0), (72.8, 19.0),
                ]
                rt_cape = solve_real_route(cape_pts[0], cape_pts[-1], mode="tau", waypoints=cape_pts[1:-1], color=rt_col)
                rt_cape["vehicle"] = ""
                rt_cape["animated_arrow"] = True
                me_layers["real_routes"] = [rt_cape]
            elif any(k in sem_raw for k in ("amazon", "dòng chính", "hai bờ sông", "dọc sông")) and not any(r_k in sem_raw for r_k in ("cao tốc", "đường bộ", "br-319", "br319")):
                if any(k in sem_raw for k in ("andes", "đại tây dương", "dòng chính", "lưu vực")) or z_max_traj < 7.5:
                    amz_pts = [
                        [-75.50, -4.50], [-71.00, -4.15], [-66.20, -3.10],
                        [-60.02, -3.14], [-56.80, -2.65], [-54.71, -2.42], [-50.10, -0.15],
                    ]
                    rt_amz = solve_real_route(amz_pts[0], amz_pts[-1], mode="duong_bien", waypoints=amz_pts[1:-1], color=rt_col)
                else:
                    amz_pts = [
                        [round(target_lon - span_rt * 0.45, 5), round(target_lat + span_rt * 0.35, 5)],
                        [round(target_lon + span_rt * 0.45, 5), round(target_lat - span_rt * 0.35, 5)],
                    ]
                    rt_amz = solve_real_route(amz_pts[0], amz_pts[-1], mode="duong_bien", color=rt_col)
                rt_amz["vehicle"] = ""
                rt_amz["animated_arrow"] = True
                rt_amz["route_source"] = "hydrography_spline"
                rt_amz["surface_verified"] = True
                me_layers["real_routes"] = [rt_amz]
            elif bool(sem_rt.get("decoy_dashline")) and any(k in sem_raw for k in ("bắc âu", "tín hiệu giả", "đánh lạc hướng")):
                rt_real = solve_real_route((-4.5, 37.8), (-5.80, 35.76), mode="tau", waypoints=[(-5.35, 36.15)], color=rt_col)
                rt_real["vehicle"] = ""
                rt_real["animated_arrow"] = True
                rt_decoy = solve_real_route((-4.5, 37.8), (4.0, 52.0), mode="oto", waypoints=[(-1.5, 43.5)], color="#94A3B8")
                rt_decoy["vehicle"] = ""
                rt_decoy["dashed"] = True
                rt_decoy["animated_arrow"] = False
                me_layers["real_routes"] = [rt_real, rt_decoy]
            elif any(k in sem_raw for k in ("tỏa xuống", "châu phi", "trục nam", "miền trung", "tây châu phi")):
                dst_west = (round(orig_pt[0] - span_rt * 0.62, 4), round(orig_pt[1] - span_rt * 1.18, 4))
                wp_west = [(round(orig_pt[0] - span_rt * 0.28, 4), round(orig_pt[1] - span_rt * 0.56, 4))]
                dst_east = (round(orig_pt[0] + span_rt * 0.38, 4), round(orig_pt[1] - span_rt * 1.24, 4))
                wp_east = [(round(orig_pt[0] + span_rt * 0.16, 4), round(orig_pt[1] - span_rt * 0.58, 4))]
                rt_w = solve_real_route(orig_pt, dst_west, mode=rt_mode, waypoints=wp_west, color=rt_col)
                rt_e = solve_real_route(orig_pt, dst_east, mode=rt_mode, waypoints=wp_east, color="gold" if rt_col == "amber" else rt_col)
                for _rt_s in (rt_w, rt_e):
                    _rt_s["vehicle"] = ""
                    _rt_s["animated_arrow"] = True
                me_layers["real_routes"] = [rt_w, rt_e]
            elif any(k in sem_raw for k in ("đường vòng", "tránh", "đứt gãy", "khe núi")):
                d_a = (round(target_lon + span_rt * 0.68, 4), round(target_lat + span_rt * 0.32, 4))
                d_wps = [
                    (round(target_lon + span_rt * 0.16, 4), round(target_lat - span_rt * 0.28, 4)),
                    (round(target_lon - span_rt * 0.24, 4), round(target_lat + span_rt * 0.14, 4)),
                ]
                d_b = (round(target_lon - span_rt * 0.72, 4), round(target_lat - span_rt * 0.18, 4))
                rt_m = solve_real_route(d_a, d_b, mode=rt_mode, waypoints=d_wps, color=rt_col)
                rt_m["vehicle"] = ""
                rt_m["animated_arrow"] = True
                me_layers["real_routes"] = [rt_m]
            elif len(s_hits) >= 2:
                wps_sem = [(h[1], h[2]) for h in s_hits[1:-1]] or None
                rt_m = solve_real_route(
                    (s_hits[0][1], s_hits[0][2]),
                    (s_hits[-1][1], s_hits[-1][2]),
                    mode=rt_mode,
                    waypoints=wps_sem,
                    color=rt_col,
                )
                rt_m["vehicle"] = ""
                rt_m["animated_arrow"] = True
                me_layers["real_routes"] = [rt_m]
            elif z_max_traj >= 10.0 and any(k in sem_raw for k in ("sân bay", "hội nghị", "ga", "đt.975", "phía nam")):
                if 103.85 <= target_lon <= 104.12 and 9.95 <= target_lat <= 10.35:
                    cor_a, cor_wp, cor_b = (103.9931, 10.1697), [(103.9885, 10.1435)], (103.9950, 10.1150)
                else:
                    cor_a = (round(target_lon + span_rt * 0.18, 5), round(target_lat + span_rt * 0.85, 5))
                    cor_wp = [(round(target_lon - span_rt * 0.06, 5), round(target_lat, 5))]
                    cor_b = (round(target_lon + span_rt * 0.12, 5), round(target_lat - span_rt * 0.85, 5))
                rt_m = solve_real_route(cor_a, cor_b, mode=rt_mode, waypoints=cor_wp, color=rt_col)
                rt_m["vehicle"] = ""
                rt_m["animated_arrow"] = True
                me_layers["real_routes"] = [rt_m]
            else:
                dst_main = (round(target_lon, 4), round(target_lat - span_rt * 0.95, 4))
                rt_m = solve_real_route(orig_pt, dst_main, mode=rt_mode, color=rt_col)
                rt_m["vehicle"] = ""
                rt_m["animated_arrow"] = True
                me_layers["real_routes"] = [rt_m]
            shot_routes = []
            globe_routes = []
            lead_rt_pts = list((me_layers["real_routes"][0]).get("points") or [])
            if len(lead_rt_pts) >= 2:
                for _mo in (me_layers.get("moving_objects_3d") or []):
                    if not isinstance(_mo, dict):
                        continue
                    aid_rt = str(_mo.get("asset_id") or "").lower()
                    if bool(_mo.get("stationary")) and any(k in aid_rt for k in ("metro", "nha-ga", "ga-")) and "lon" not in _mo:
                        mid_st = lead_rt_pts[max(0, len(lead_rt_pts) // 3)]
                        _mo["lon"] = round(float(mid_st[0]) - view_w_rt * 0.035, 5)
                        _mo["lat"] = round(float(mid_st[1]), 5)
                    elif not bool(_mo.get("stationary")) and not _mo.get("points") and "lon" not in _mo:
                        _mo["points"] = list(lead_rt_pts)
                        if me_layers["real_routes"][0].get("route_source") and not _mo.get("route_source"):
                            _mo["route_source"] = me_layers["real_routes"][0]["route_source"]
                        if me_layers["real_routes"][0].get("surface_verified") is True and "surface_verified" not in _mo:
                            _mo["surface_verified"] = True
                        _mo.setdefault("duration", 0.84)
                        _mo.setdefault("delay", 0.06)
                        _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
        if me_layers.get("poi_distance_pin"):
            rt_pts_u = ((me_layers.get("real_routes") or [{}])[0].get("points") or []) if me_layers.get("real_routes") else []
            if len(rt_pts_u) >= 2:
                p_from, p_to = rt_pts_u[0], rt_pts_u[-1]
            elif vspec.get("from_lon") is not None and vspec.get("from_lat") is not None:
                p_from, p_to = [float(vspec["from_lon"]), float(vspec["from_lat"])], [target_lon, target_lat]
            else:
                p_from, p_to = [target_lon - 0.015, target_lat - 0.008], [target_lon, target_lat]
            me_layers.setdefault("utilities", []).append({
                "kind": "distance_ruler", "from": p_from, "to": p_to,
                "label": str(me_layers["poi_distance_pin"]), "color": "gold", "delay": 0.10,
            })

        # 5. Radar coverage (authored km or radar_auto takes priority) & 3D directional tactical arrows
        if me_layers.get("radar_radius_km") or me_layers.get("radar_auto"):
            wide_maritime = z_max_traj < 9.5 and any(k in low_ov for k in ("vùng biển", "phủ trùm", "hỏa lực", "baltic", "hạm đội"))
            r_km = float(me_layers["radar_radius_km"]) if me_layers.get("radar_radius_km") else (
                1.4 if z_max_traj >= 13.5 else (15.0 if z_max_traj >= 10.0 else (145.0 if wide_maritime else 45.0))
            )
            rad_lon, rad_lat = target_lon, target_lat
            rad_anchor = str(me_layers.get("radar_anchor_hint") or "")
            orig_rad_var = str(me_layers.get("radar_variant") or "")
            rad_az: float | None = None
            if rad_anchor == "north":
                rad_lat = round(target_lat + max(0.0022, 16.0 / (2.0 ** max(6.0, z_max_traj)) * 0.45), 5)
            elif rad_anchor == "coastal_east":
                if 107.0 <= target_lon <= 112.5 and 12.0 <= target_lat <= 19.5:
                    rad_lon, rad_lat = 108.25, 16.08
                if orig_rad_var != "concentric_pulse":
                    rad_az = 335.0
            rad_var = str(
                ("sector_cone" if (rad_anchor == "coastal_east" and orig_rad_var != "concentric_pulse") else orig_rad_var)
                or ("concentric_pulse" if r_km <= 8.0 else "sweep_classic")
            )
            rad_col = str(me_layers.get("radar_color") or ("amber" if ("nhiễm" in low_ov or "cảnh báo" in low_ov) else "cyan"))
            rad_obj: dict[str, Any] = {
                "lon": rad_lon, "lat": rad_lat, "radius_km": r_km,
                "variant": rad_var, "color": rad_col, "delay": 0.05,
            }
            if rad_az is not None:
                rad_obj["azimuth_deg"] = rad_az
            me_layers["radar_coverages"] = [rad_obj]
        elif any(k in low_ov for k in ("vòng radar", "hầm trú ẩn", "hầm ngầm", "tầm phủ radar", "pháo đài")) and not me_layers.get("radar_coverages"):
            r_km = 110.0 if (is_urban_zoom or is_facility_closeup) else (220.0 if zoom_tier in {"regional", "natural_broad"} else 480.0)
            me_layers["radar_coverages"] = [{
                "lon": target_lon, "lat": target_lat, "radius_km": r_km,
                "variant": "concentric_pulse" if ("hầm" in low_ov or "trú ẩn" in low_ov) else "sweep_classic",
                "color": "cyan", "delay": 0.08,
            }]
        if me_layers.get("enable_3d_arrows") and not me_layers.get("arrows_3d"):
            d_deg = max(0.015, min(3.1, float(me_layers.get("radar_radius_km") or 180.0) / 111.0 * 0.72))
            me_layers["arrows_3d"] = [
                {"from": [target_lon, target_lat], "to": [round(target_lon + d_deg, 4), round(target_lat + d_deg * 0.52, 4)], "style": "3d_ribbon_arc", "color": "cyan", "delay": 0.10},
                {"from": [target_lon, target_lat], "to": [round(target_lon + d_deg * 0.85, 4), round(target_lat - d_deg * 0.48, 4)], "style": "3d_ribbon_arc", "color": "gold", "delay": 0.16},
            ]

        # 6. Moving / stationary 3D objects generic path binding (respecting ASSET_SIZE_LOCK & column_convoy)
        # Prioritize cloned MapEffect .glb models; generic building sprites without backed .glb remain blocked.
        if me_layers.get("moving_objects_3d"):
            from .mapeffect_engine.moving_objects_3d import (
                LOCAL_MAPEFFECT_MODELS_DIR,
                LOCAL_MAPEFFECT_OBJECTS_DIR,
                _lookup_3d_spec,
            )
            for obj in me_layers["moving_objects_3d"]:
                if not isinstance(obj, dict):
                    continue
                aid_obj = str(obj.get("asset_id") or obj.get("kind") or "").strip().lower()
                spec_3d = _lookup_3d_spec(aid_obj) or {}
                if spec_3d.get("physical_span_m") and not obj.get("physical_span_m"):
                    obj["physical_span_m"] = float(spec_3d["physical_span_m"])
                    if spec_3d.get("dimensions_source"):
                        obj.setdefault("dimensions_source", spec_3d["dimensions_source"])
                glb_stem = str(spec_3d.get("glb") or aid_obj).strip().lower()
                me_glb_p = (LOCAL_MAPEFFECT_MODELS_DIR / f"{glb_stem}.glb") if glb_stem else None
                me_obj_name = str(spec_3d.get("mapeffect_object") or "").strip()
                me_obj_p = (LOCAL_MAPEFFECT_OBJECTS_DIR / me_obj_name) if me_obj_name else None
                if me_glb_p is not None and me_glb_p.is_file():
                    obj.setdefault("model_path", str(me_glb_p))
                elif me_obj_p is not None and me_obj_p.is_file():
                    obj.setdefault("model_path", str(me_obj_p))
                if obj.get("stationary", False) and not obj.get("site_identity_verified"):
                    if obj.get("model_path") and Path(str(obj["model_path"])).is_file():
                        obj["illustrative_model"] = True
                        obj.setdefault("identity_label", "")
                        if not obj.get("physical_span_m"):
                            obj["physical_span_m"] = float(spec_3d.get("physical_span_m") or 120.0)
                        obj.setdefault("dimensions_source", str(spec_3d.get("dimensions_source") or "mapeffect_catalog"))
            me_layers["moving_objects_3d"] = [
                obj for obj in me_layers["moving_objects_3d"]
                if not obj.get("stationary", False)
                or (obj.get("site_identity_verified") is True and obj.get("model_path")
                    and obj.get("source_url"))
                or (obj.get("illustrative_model") is True and obj.get("model_path"))
            ]
        if me_layers.get("moving_objects_3d"):
            span_deg = max(0.0035, 32.0 / (2.0 ** max(2.0, z_max_traj)))
            view_w_deg = max(0.015, 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))))
            mo_list = me_layers["moving_objects_3d"]
            allow_pincer_routes = not bool(me_layers.get("real_routes"))
            last_static_lonlat: tuple[float, float] | None = None
            for mo_i, _mo in enumerate(mo_list):
                if not isinstance(_mo, dict):
                    continue
                aid_l = str(_mo.get("asset_id") or "").lower()
                if any(k in aid_l for k in ("may-bay", "may_bay", "tiem_kich", "uav", "jet")):
                    _mo.setdefault("rim_glow", True)
                if _mo.get("points") or ("lon" in _mo and "lat" in _mo):
                    if "lon" in _mo and "lat" in _mo:
                        last_static_lonlat = (float(_mo["lon"]), float(_mo["lat"]))
                    continue
                p_hint = str(_mo.get("placement_hint") or "").strip().lower()
                if bool(_mo.get("stationary")) or "radar" in aid_l:
                    if p_hint == "bridge_blockade":
                        b_ln, b_lt = last_static_lonlat if last_static_lonlat is not None else (target_lon, target_lat)
                        _mo["lon"] = round(b_ln + span_deg * 0.42, 5)
                        _mo["lat"] = round(b_lt + span_deg * 0.16, 5)
                    elif p_hint == "right_flank":
                        _mo["lon"] = round(target_lon + span_deg * 0.92, 5)
                        _mo["lat"] = round(target_lat - span_deg * 0.12, 5)
                        _mo.setdefault("heading_deg", 180.0)
                    elif p_hint == "north_bank":
                        _mo["lon"] = round(target_lon - view_w_deg * 0.16, 5)
                        _mo["lat"] = round(target_lat + view_w_deg * 0.15, 5)
                        _mo.setdefault("heading_deg", 145.0)
                    elif p_hint == "river_bridge":
                        _mo["lon"] = round(target_lon + span_deg * (0.48 if z_max_traj < 12.5 else -1.05), 5)
                        _mo["lat"] = round(target_lat + span_deg * (0.62 if z_max_traj < 12.5 else 0.12), 5)
                    elif p_hint == "left_terminal":
                        _mo["lon"] = round(target_lon - span_deg * 0.42, 5)
                        _mo["lat"] = round(target_lat + span_deg * 0.14, 5)
                    elif p_hint == "army_zone":
                        _mo["lon"] = round(target_lon - span_deg * 0.52, 5)
                        _mo["lat"] = round(target_lat + span_deg * 0.36, 5)
                    elif last_static_lonlat is not None:
                        _mo["lon"] = round(last_static_lonlat[0] - span_deg * 0.88, 5)
                        _mo["lat"] = round(last_static_lonlat[1] - span_deg * 0.18, 5)
                    elif has_right_l6_card and not me_layers.get("real_routes"):
                        _mo["lon"] = round(target_lon - view_w_deg * 0.14, 5)
                        _mo["lat"] = round(target_lat + view_w_deg * 0.04, 5)
                    else:
                        _mo["lon"] = target_lon
                        _mo["lat"] = target_lat
                    last_static_lonlat = (float(_mo["lon"]), float(_mo["lat"]))
                    if aid_l in {"hang-rao-bien-gioi", "dai-bac"}:
                        _mo["rim_glow"] = True
                        if aid_l == "hang-rao-bien-gioi":
                            _mo.setdefault("scale_ratio", max(0.12, float(_mo.get("asset_size_ratio") or 0.12)))
                        else:
                            _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or (0.14 if z_max_traj >= 12.5 else 0.095)))
                    else:
                        _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or (0.14 if z_max_traj >= 12.5 else 0.095)))
                elif aid_l == "ten_lua" and me_layers.get("radar_radius_km"):
                    r_deg = max(0.25, min(2.9, float(me_layers["radar_radius_km"]) / 111.0 * 0.72))
                    _mo["points"] = [
                        [round(target_lon + 0.08, 4), round(target_lat + 0.05, 4)],
                        [round(target_lon + r_deg * 0.62, 4), round(target_lat + r_deg * 0.38, 4)],
                        [round(target_lon + r_deg, 4), round(target_lat + r_deg * 0.52, 4)],
                    ]
                    _mo.setdefault("duration", 0.75)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.085))
                elif str(_mo.get("formation") or "") == "pincer_converge":
                    move_span = max(0.010, view_w_deg * 0.28)
                    if mo_i % 2 == 0:
                        x0, y0 = round(target_lon - move_span * 0.95, 5), round(target_lat + move_span * 0.14, 5)
                        x1, y1 = round(target_lon - move_span * 0.20, 5), round(target_lat + move_span * 0.03, 5)
                    else:
                        x0, y0 = round(target_lon + move_span * 0.95, 5), round(target_lat - move_span * 0.14, 5)
                        x1, y1 = round(target_lon + move_span * 0.20, 5), round(target_lat - move_span * 0.03, 5)
                    p_pts = [
                        [round(x0 + (x1 - x0) * (k / 15.0), 5), round(y0 + (y1 - y0) * (k / 15.0), 5)]
                        for k in range(16)
                    ]
                    _mo["points"] = p_pts
                    _mo["rim_glow"] = True
                    _mo.setdefault("duration", 0.84)
                    _mo.setdefault("delay", 0.05 + 0.04 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                    if allow_pincer_routes:
                        me_layers.setdefault("real_routes", []).append({
                            "points": list(p_pts),
                            "color": "#EF4444",
                            "vehicle": "",
                            "delay": float(_mo.get("delay", 0.05)),
                            "draw_duration": max(0.45, float(_mo.get("duration", 0.84)) * 0.85),
                            "start_progress": 0.06,
                            "width_ratio": 0.0058,
                            "dashed": False,
                        })
                elif str(_mo.get("formation") or "") == "column_convoy":
                    # Tandem nose-to-tail convoy along the same corridor road
                    move_span = max(0.0085, span_deg * 1.45)
                    if mo_i == 0:
                        _mo["points"] = [
                            [round(target_lon - move_span * 0.52, 5), round(target_lat - move_span * 0.85, 5)],
                            [round(target_lon + move_span * 0.42, 5), round(target_lat + move_span * 0.68, 5)],
                        ]
                    else:
                        _mo["points"] = [
                            [round(target_lon - move_span * 0.76, 5), round(target_lat - move_span * 1.24, 5)],
                            [round(target_lon + move_span * 0.08, 5), round(target_lat + move_span * 0.14, 5)],
                        ]
                    _mo.setdefault("duration", 0.82)
                    _mo.setdefault("delay", 0.05 + 0.06 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.09))
                elif str(_mo.get("formation") or "") == "queue_line" or p_hint == "west_gulf":
                    slot_deg = max(span_deg * 0.9, view_w_deg * 0.125)
                    shift_factor = 0.65 - 1.10 * mo_i
                    base_x = target_lon + slot_deg * shift_factor
                    base_y = target_lat + slot_deg * (shift_factor * 0.32)
                    _mo["points"] = [
                        [round(base_x, 5), round(base_y, 5)],
                        [round(base_x + slot_deg * 0.18, 5), round(base_y + slot_deg * 0.06, 5)],
                        [round(base_x + slot_deg * 0.36, 5), round(base_y + slot_deg * 0.11, 5)],
                    ]
                    _mo.setdefault("duration", 0.90)
                    _mo.setdefault("delay", 0.04 + 0.04 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "berthed_pair":
                    slot_deg = max(span_deg * 0.72, view_w_deg * 0.115)
                    bx = target_lon + (-slot_deg * 0.24 if mo_i % 2 == 0 else slot_deg * 0.36)
                    by = target_lat + (slot_deg * 0.14 if mo_i % 2 == 0 else -slot_deg * 0.18)
                    _mo["points"] = [
                        [round(bx - slot_deg * 0.08, 5), round(by - slot_deg * 0.04, 5)],
                        [round(bx + slot_deg * 0.08, 5), round(by + slot_deg * 0.04, 5)],
                    ]
                    _mo.setdefault("duration", 0.92)
                    _mo.setdefault("delay", 0.04 + 0.05 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.09))
                elif p_hint == "coastal_patrol":
                    span_c = max(span_deg * 1.45, view_w_deg * 0.22)
                    _mo["points"] = [
                        [round(target_lon - span_c * 0.85, 5), round(target_lat - span_c * 0.35, 5)],
                        [round(target_lon - span_c * 0.15, 5), round(target_lat + span_c * 0.18, 5)],
                        [round(target_lon + span_c * 0.72, 5), round(target_lat + span_c * 0.42, 5)],
                    ]
                    _mo.setdefault("duration", 0.86)
                    _mo.setdefault("delay", 0.04 + 0.04 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "south_corridor":
                    move_span = max(0.014, view_w_deg * 0.28)
                    x_shift = (move_span * 0.18) if mo_i % 2 == 0 else (-move_span * 0.18)
                    _mo["points"] = [
                        [round(target_lon + move_span * 0.18 + x_shift, 5), round(target_lat + move_span * 0.75, 5)],
                        [round(target_lon - move_span * 0.14 + x_shift, 5), round(target_lat - move_span * 0.75, 5)],
                    ]
                    _mo.setdefault("duration", 0.86)
                    _mo.setdefault("delay", 0.05 + 0.04 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "patrol_arc":
                    _mo["points"] = [
                        [round(target_lon - view_w_deg * 0.24, 5), round(target_lat - view_w_deg * 0.04, 5)],
                        [round(target_lon, 5), round(target_lat + view_w_deg * 0.01, 5)],
                        [round(target_lon + view_w_deg * 0.24, 5), round(target_lat + view_w_deg * 0.06, 5)],
                    ]
                    _mo.setdefault("duration", 0.84)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "east_exit":
                    _mo["points"] = [
                        [round(target_lon - view_w_deg * 0.12, 5), round(target_lat + view_w_deg * 0.02, 5)],
                        [round(target_lon + view_w_deg * 0.06, 5), round(target_lat - view_w_deg * 0.05, 5)],
                        [round(target_lon + view_w_deg * 0.25, 5), round(target_lat - view_w_deg * 0.14, 5)],
                    ]
                    _mo.setdefault("duration", 0.86)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "curved_diversion":
                    move_span = max(0.011, span_deg * 2.4)
                    _mo["points"] = [
                        [round(target_lon - move_span * 0.75, 5), round(target_lat + move_span * 0.10, 5)],
                        [round(target_lon + move_span * 0.12, 5), round(target_lat + move_span * 0.48, 5)],
                        [round(target_lon + move_span * 0.92, 5), round(target_lat + move_span * 0.88, 5)],
                    ]
                    _mo.setdefault("duration", 0.84)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "north_corridor":
                    move_span = max(0.012, span_deg * 2.2)
                    x_shift = (-move_span * 0.24) if mo_i % 2 == 0 else (move_span * 0.18)
                    _mo["points"] = [
                        [round(target_lon - move_span * 0.16 + x_shift, 5), round(target_lat - move_span * 0.92, 5)],
                        [round(target_lon + move_span * 0.16 + x_shift, 5), round(target_lat + move_span * 0.92, 5)],
                    ]
                    _mo.setdefault("duration", 0.84 + 0.02 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "coastal_launcher":
                    l_lon, l_lat = _launcher_ll
                    _mo["points"] = [
                        [round(l_lon - _strike_vw * 0.025, 5), round(l_lat - _strike_vh * 0.014, 5)],
                        [round(l_lon, 5), round(l_lat, 5)],
                    ]
                    _mo.setdefault("duration", 0.55)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.088))
                elif p_hint == "offshore_target":
                    t_lon, t_lat = _strike_target_ll
                    _mo["points"] = [
                        [round(t_lon - _strike_vw * 0.022, 5), round(t_lat - _strike_vh * 0.012, 5)],
                        [round(t_lon + _strike_vw * 0.022, 5), round(t_lat + _strike_vh * 0.012, 5)],
                    ]
                    _mo.setdefault("duration", 1.10)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.088))
                elif p_hint == "runway_approach":
                    move_span = max(0.010, view_w_deg * 0.28)
                    _mo["points"] = [
                        [round(target_lon - move_span * 0.88, 5), round(target_lat + move_span * 0.14, 5)],
                        [round(target_lon + move_span * 0.72, 5), round(target_lat - move_span * 0.10, 5)],
                    ]
                    _mo.setdefault("duration", 0.84)
                    _mo.setdefault("delay", 0.05)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.08))
                elif p_hint == "east_to_west":
                    move_span = max(0.012, span_deg * 2.5)
                    x_echelon = (move_span * 0.22) if mo_i % 2 == 1 else 0.0
                    y_echelon = (move_span * 0.24) if mo_i % 2 == 1 else 0.0
                    _mo["points"] = [
                        [round(target_lon + move_span * 0.92 + x_echelon, 5), round(target_lat - move_span * 0.16 + y_echelon, 5)],
                        [round(target_lon - move_span * 0.88 + x_echelon, 5), round(target_lat + move_span * 0.18 + y_echelon, 5)],
                    ]
                    _mo.setdefault("duration", 0.84 + 0.02 * mo_i)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or 0.082))
                elif mo_i % 2 == 0:
                    is_air = any(k in aid_l for k in ("may-bay", "may_bay", "tiem_kich", "uav", "jet"))
                    move_span = max(0.0115, span_deg * 2.6) if is_air else span_deg
                    _mo["points"] = [
                        [round(target_lon - move_span * 0.92, 5), round(target_lat - move_span * 0.54, 5)],
                        [round(target_lon + move_span * 0.92, 5), round(target_lat + move_span * 0.54, 5)],
                    ]
                    _mo.setdefault("duration", 0.84 if is_air else 0.80)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or (0.085 if is_air else 0.082)))
                else:
                    # Parallel wingman echelon formation along the same axis
                    is_air = any(k in aid_l for k in ("may-bay", "may_bay", "tiem_kich", "uav", "jet"))
                    move_span = max(0.0115, span_deg * 2.6) if is_air else span_deg
                    _mo["points"] = [
                        [round(target_lon - move_span * 0.92 - move_span * 0.28, 5), round(target_lat - move_span * 0.54 + move_span * 0.24, 5)],
                        [round(target_lon + move_span * 0.92 - move_span * 0.28, 5), round(target_lat + move_span * 0.54 + move_span * 0.24, 5)],
                    ]
                    _mo.setdefault("duration", 0.86 if is_air else 0.82)
                    _mo.setdefault("scale_ratio", float(_mo.get("asset_size_ratio") or (0.082 if is_air else 0.080)))
                if not p_hint and any(k in aid_l for k in ("tau-cho-hang", "tau_cao_toc", "du_thuyen", "tau_container")) and isinstance(_mo.get("points"), list) and len(_mo["points"]) >= 2:
                    if all(_point_on_land_ne(float(pt[0]), float(pt[1])) for pt in _mo["points"]):
                        base_r = max(0.012, view_w_deg * 0.20)
                        found_pair: list[list[float]] | None = None
                        for rad_m in (0.5, 1.0, 1.8, 2.8, 4.0):
                            r_s = base_r * rad_m
                            for a_idx in range(12):
                                ang = a_idx * (math.tau / 12.0)
                                c_ln = target_lon + r_s * math.cos(ang)
                                c_lt = target_lat + r_s * math.sin(ang) * 0.72
                                if not _point_on_land_ne(c_ln, c_lt):
                                    step_ln = max(0.008, base_r * 0.65)
                                    t_ang = ang + math.pi * 0.5
                                    pa = [round(c_ln - step_ln * math.cos(t_ang), 5), round(c_lt - step_ln * math.sin(t_ang) * 0.72, 5)]
                                    pb = [round(c_ln + step_ln * math.cos(t_ang), 5), round(c_lt + step_ln * math.sin(t_ang) * 0.72, 5)]
                                    if not _point_on_land_ne(pa[0], pa[1]) or not _point_on_land_ne(pb[0], pb[1]):
                                        found_pair = [pa if not _point_on_land_ne(pa[0], pa[1]) else [round(c_ln, 5), round(c_lt, 5)], pb if not _point_on_land_ne(pb[0], pb[1]) else [round(c_ln, 5), round(c_lt, 5)]]
                                        break
                            if found_pair is not None:
                                _mo["points"] = found_pair
                                break

        # 7. L5 Pin & Marker directives (enforces ASSET_SIZE_LOCK max 2 non-building pins + >=18%H spread)
        pin_dirs = list(me_layers.get("pin_directives") or [])
        if pin_dirs and not me_layers.get("pins_v2"):
            d_span = max(0.0020, 26.0 / (2.0 ** max(2.0, z_max_traj)))
            built_pins: list[dict[str, Any]] = []
            non_bld_count = 0
            for pdi, pd_item in enumerate(pin_dirs):
                if not isinstance(pd_item, dict):
                    continue
                pr_name = str(pd_item.get("preset") or "").strip().lower()
                if not pr_name:
                    continue
                if pr_name == "marker_toa_nha_3d":
                    cnt = max(1, min(3, int(pd_item.get("count") or 2)))
                    b_span = max(0.0014, 14.0 / (2.0 ** max(2.0, z_max_traj)))
                    offsets = [(-b_span * 1.15, b_span * 0.35), (b_span * 0.45, -b_span * 0.45), (-b_span * 0.25, -b_span * 0.85)]
                    for k_b in range(cnt):
                        ox, oy = offsets[k_b % len(offsets)]
                        built_pins.append({"lon": round(target_lon + ox, 5), "lat": round(target_lat + oy, 5), "preset": "marker_toa_nha_3d", "label": "", "delay": 0.04 + 0.04 * k_b})
                    continue
                if non_bld_count >= 2:
                    continue
                if pr_name == "ghim_vang_kim_loai" and ("2 điểm" in str(pd_item.get("raw") or "").lower() or "khu mỹ" in str(pd_item.get("raw") or "").lower()):
                    built_pins.append({"lon": round(target_lon - d_span * 1.05, 5), "lat": round(target_lat + d_span * 1.55, 5), "preset": "ghim_vang_kim_loai", "label": "KHU MỸ · 3.000 M²", "delay": 0.05})
                    built_pins.append({"lon": round(target_lon - d_span * 0.85, 5), "lat": round(target_lat - d_span * 1.55, 5), "preset": "ghim_vang_kim_loai", "label": "KHU NGA", "delay": 0.09})
                    non_bld_count += 2
                else:
                    lbl_p = strip_forbidden_source_text(str(pd_item.get("label") or ""))
                    if not lbl_p and pr_name in {"ghim_bang_ten", "ghim_hologram", "callout_vang"}:
                        lbl_p = strip_forbidden_source_text(hero["label"])
                    a_hint = str(pd_item.get("anchor_hint") or "").strip().lower()
                    if "lon" in pd_item and "lat" in pd_item:
                        pin_lon, pin_lat = float(pd_item["lon"]), float(pd_item["lat"])
                    elif a_hint == "hanoi_center":
                        pin_lon, pin_lat = 105.8542, 21.0285
                    elif a_hint == "left_of_card":
                        pin_lon = round(target_lon - d_span * (0.28 if has_right_l6_card else 1.15), 5)
                        pin_lat = round(target_lat + d_span * 0.15, 5)
                    elif a_hint == "split_upper":
                        req_sep_r = max(0.24, float(pd_item.get("sep_y_ratio") or 0.0) + 0.04)
                        deg_per_px_lat = (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))) * max(0.35, math.cos(math.radians(target_lat)))
                        view_w_pin = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
                        lat_half = min(1.8, max(d_span * 1.45, 1920.0 * 0.5 * min(0.32, req_sep_r) * deg_per_px_lat / 0.82))
                        _lm_hit = _match_signature_landmarks(lbl_p, []) if lbl_p else []
                        if _lm_hit and 0.15 <= abs(float(_lm_hit[0]["lon"]) - target_lon) <= 3.5:
                            dlon_p = max(-view_w_pin * 0.30, min(view_w_pin * 0.30, (float(_lm_hit[0]["lon"]) - target_lon) * 0.45))
                            pin_lon = round(target_lon + dlon_p, 5)
                        else:
                            pin_lon = round(target_lon - max(d_span * 0.72, lat_half * 0.32), 5)
                        pin_lat = round(target_lat + lat_half, 5)
                    elif a_hint == "split_lower":
                        req_sep_r = max(0.24, float(pd_item.get("sep_y_ratio") or 0.0) + 0.04)
                        deg_per_px_lat = (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))) * max(0.35, math.cos(math.radians(target_lat)))
                        view_w_pin = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
                        lat_half = min(1.8, max(d_span * 1.45, 1920.0 * 0.5 * min(0.32, req_sep_r) * deg_per_px_lat / 0.82))
                        _lm_hit = _match_signature_landmarks(lbl_p, []) if lbl_p else []
                        if _lm_hit and 0.15 <= abs(float(_lm_hit[0]["lon"]) - target_lon) <= 3.5:
                            dlon_p = max(-view_w_pin * 0.30, min(view_w_pin * 0.30, (float(_lm_hit[0]["lon"]) - target_lon) * 0.45))
                            pin_lon = round(target_lon + dlon_p, 5)
                        elif has_right_l6_card:
                            pin_lon = round(target_lon - max(d_span * 0.35, view_w_pin * 0.06), 5)
                        else:
                            pin_lon = round(target_lon + max(d_span * 0.55, lat_half * 0.24), 5)
                        if has_right_l6_card:
                            pin_lon = min(pin_lon, round(target_lon + view_w_pin * 0.03, 5))
                        pin_lat = round(target_lat - lat_half * 0.92, 5)
                    elif a_hint == "convoy_head":
                        pin_lon, pin_lat = round(target_lon + d_span * 0.42, 5), round(target_lat + d_span * 0.68, 5)
                    else:
                        if a_hint == "north":
                            x_off, y_off = -d_span * 1.05, d_span * 1.60
                        elif a_hint == "south":
                            x_off, y_off = -d_span * 0.85, -d_span * 1.60
                        elif non_bld_count > 0:
                            x_off, y_off = d_span * 0.85, -d_span * 1.35
                        else:
                            x_off = 0.0
                            if any(isinstance(m, dict) and m.get("stationary") for m in (me_layers.get("moving_objects_3d") or [])):
                                y_off = d_span * 1.30
                            else:
                                y_off = d_span * 0.15 if pr_name == "ghim_bang_ten" else 0.0
                        if _has_coastal_strike and pr_name == "tam_ngam" and a_hint in {"", "center"}:
                            pin_lon, pin_lat = _strike_target_ll
                        else:
                            pin_lon, pin_lat = round(target_lon + x_off, 5), round(target_lat + y_off, 5)
                    pin_obj: dict[str, Any] = {
                        "lon": pin_lon, "lat": pin_lat, "preset": pr_name, "label": lbl_p, "delay": 0.05 + 0.04 * pdi,
                    }
                    if pd_item.get("asset_size_ratio") is not None:
                        pin_obj["asset_size_ratio"] = float(pd_item["asset_size_ratio"])
                    if pd_item.get("sep_y_ratio") is not None:
                        pin_obj["sep_y_ratio"] = float(pd_item["sep_y_ratio"])
                    if pd_item.get("variant"):
                        pin_obj["variant"] = str(pd_item["variant"])
                    built_pins.append(pin_obj)
                    non_bld_count += 1
            if built_pins:
                me_layers["pins_v2"] = built_pins[:4]
                sh_pins = []
        elif me_layers.get("pin_preset") and not me_layers.get("pins_v2"):
            me_layers["pins_v2"] = [{
                "lon": target_lon, "lat": target_lat,
                "preset": str(me_layers["pin_preset"]),
                "label": strip_forbidden_source_text(hero["label"]),
                "delay": 0.05,
            }]
            sh_pins = []
        elif any(k in low_ov for k in ("hầm trú ẩn", "hầm ngầm", "nút giao")) and not me_layers.get("pins_v2") and not is_globe_zoom:
            me_layers["pins_v2"] = [{
                "lon": target_lon, "lat": target_lat,
                "preset": "ghim_hologram",
                "label": strip_forbidden_source_text(hero["label"]),
                "delay": 0.08,
            }]
        if str(me_layers.get("callout_preset") or "").strip().lower() == "callout_vang":
            d_span = max(0.0020, 26.0 / (2.0 ** max(2.0, z_max_traj)))
            me_layers.setdefault("pins_v2", []).append({
                "lon": round(target_lon - d_span * 1.15, 5),
                "lat": target_lat,
                "preset": "callout_vang",
                "label": strip_forbidden_source_text(str(me_layers.get("callout_title") or hero["label"])),
                "delay": 0.07,
            })
            sh_pins = []
        if is_magnifier_callout or has_chart_directive or me_layers.get("stroke_icon_labels"):
            sh_pins = []
        elif not pin_dirs and (me_layers.get("moving_objects_3d") or me_layers.get("historical_stamp")) and (is_facility_closeup or zoom_tier in {"urban", "urban_corridor"}):
            sh_pins = []

        # 8. Geo-locked weather (polygon, circle, or point; supports compound weather_directives list)
        if not me_layers.get("moving_objects_3d"):
            rt_pts = list(shot_routes[0].get("points") or []) if shot_routes else []
            if len(rt_pts) >= 2:
                p_a, p_b = rt_pts[-2], rt_pts[-1]
                veh_pts = [*rt_pts[:-1], [p_a[0] + (p_b[0] - p_a[0]) * 0.72, p_a[1] + (p_b[1] - p_a[1]) * 0.72]]
                if any(k in low_ov for k in ("đường tàu", "hải trình", "tàu container", "cảng biển")):
                    me_layers["moving_objects_3d"] = [{"asset_id": "tau_container", "points": veh_pts, "duration": 0.90, "delay": 0.08, "scale_ratio": 0.082}]
                elif any(k in low_ov for k in ("đường bay", "chuyến bay", "cất cánh", "tiêm kích", "không kích", "chiến đấu")):
                    is_mil_air_ctx = any(k in low_ov for k in ("tiêm kích", "quân sự", "phòng không", "tên lửa", "không kích", "chiến đấu", "tác chiến", "nato", "radar", "tuần tra", "không quân"))
                    me_layers["moving_objects_3d"] = [{"asset_id": "tiem_kich_f15" if is_mil_air_ctx else "may_bay", "points": veh_pts, "duration": 0.85, "delay": 0.08, "scale_ratio": 0.082}]
        w_directives = list(me_layers.get("weather_directives") or [])
        if not w_directives and me_layers.get("weather_preset"):
            w_directives = [{
                "preset": str(me_layers["weather_preset"]),
                "mode": str(me_layers.get("weather_mode") or "polygon"),
                **({"intensity": me_layers["weather_intensity"]} if "weather_intensity" in me_layers else {}),
            }]
        if w_directives and not me_layers.get("weather"):
            built_w: list[dict[str, Any]] = []
            for wi_idx, wd in enumerate(w_directives):
                w_mode = str(wd.get("mode") or "polygon").strip().lower()
                w_pres = str(wd.get("preset") or "may_troi")
                if w_mode == "point":
                    view_w_pt = max(0.015, 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj)))))
                    pt_span = max(0.0035, 22.0 / (2.0 ** max(2.0, z_max_traj)))
                    if str(wd.get("anchor_hint") or "") == "offshore":
                        pt_lon = round(target_lon + view_w_pt * 0.18, 5)
                        pt_lat = round(target_lat - view_w_pt * 0.17, 5)
                    elif str(wd.get("anchor_hint") or "") == "west_strike":
                        if _has_coastal_strike:
                            pt_lon, pt_lat = _strike_target_ll
                        else:
                            pt_lon = round(target_lon - max(pt_span * 0.72, view_w_pt * 0.18), 5)
                            pt_lat = round(target_lat + pt_span * 0.18, 5)
                    elif str(wd.get("anchor_hint") or "") == "ship_hull" and me_layers.get("moving_objects_3d"):
                        _mo0 = next(
                            (m for m in me_layers["moving_objects_3d"] if isinstance(m, dict) and m.get("placement_hint") == "offshore_target"),
                            None,
                        ) or next(
                            (m for m in me_layers["moving_objects_3d"] if isinstance(m, dict) and (m.get("points") or ("lon" in m and "lat" in m))),
                            None,
                        )
                        if isinstance(_mo0, dict) and _mo0.get("points"):
                            _pts0 = _mo0["points"]
                            _mid0 = _pts0[len(_pts0) // 2]
                            pt_lon, pt_lat = round(float(_mid0[0]), 5), round(float(_mid0[1]), 5)
                        elif isinstance(_mo0, dict) and "lon" in _mo0 and "lat" in _mo0:
                            pt_lon, pt_lat = round(float(_mo0["lon"]), 5), round(float(_mo0["lat"]), 5)
                        else:
                            pt_lon, pt_lat = target_lon, target_lat
                    elif _has_coastal_strike and w_pres.lower() in {"lua_khoi", "fire", "chay_no"}:
                        pt_lon, pt_lat = _strike_target_ll
                    else:
                        pt_off_m = 1.0 if wi_idx == 0 else -1.4
                        pt_lon = round(target_lon - pt_span * 0.35 * pt_off_m, 5)
                        pt_lat = round(target_lat + pt_span * 0.45 * pt_off_m, 5)
                    r_km_pt = max(0.8, float(wd["size_ratio"]) * 24.0) if wd.get("size_ratio") is not None else 18.0
                    built_w.append({
                        "kind": w_pres,
                        "region_type": "point",
                        "center": [pt_lon, pt_lat],
                        "radius_km": r_km_pt,
                        "intensity": float(wd.get("intensity") or 0.90),
                        **({"size_ratio": float(wd["size_ratio"])} if wd.get("size_ratio") is not None else {}),
                    })
                elif w_mode == "polygon":
                    if w_pres.lower() in {"may_troi", "suong_mu"} and z_max_traj >= 11.5:
                        sw_deg = max(0.012, 18.0 / (2.0 ** max(2.0, z_max_traj)))
                        n_bank = str(wd.get("anchor_hint") or "") == "north_bank"
                        wc_lon = target_lon + (sw_deg * 0.45 if n_bank else -sw_deg * 0.65)
                        wc_lat = target_lat + (sw_deg * 0.68 if n_bank else sw_deg * 0.55)
                        w_int = min(float(wd.get("intensity") or 0.36), 0.32 if n_bank else 0.28)
                    elif str(wd.get("anchor_hint") or "") == "west_coast":
                        vw_w = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
                        sw_deg = max(0.012, min(0.24, vw_w * 0.19))
                        wc_lon = target_lon - sw_deg * 0.85
                        wc_lat = target_lat - sw_deg * 0.12
                        w_int = float(wd.get("intensity") or 0.90)
                    elif w_pres.lower() == "song_bien":
                        vw_w = 1080.0 * (360.0 / (256.0 * (2.0 ** max(2.0, z_max_traj))))
                        sw_deg = max(0.010, min(0.22, vw_w * 0.16))
                        wc_lon = target_lon + sw_deg * 0.15
                        wc_lat = target_lat - sw_deg * 0.32
                        w_int = float(wd.get("intensity") or 0.90)
                    else:
                        sw_deg = max(0.004, 18.0 / (2.0 ** max(2.0, z_max_traj)))
                        wc_lon, wc_lat = target_lon, target_lat
                        w_int = float(wd.get("intensity") or 0.88)
                    w_poly = [
                        [round(wc_lon - sw_deg, 5), round(wc_lat - sw_deg * 0.55, 5)],
                        [round(wc_lon + sw_deg * 0.25, 5), round(wc_lat - sw_deg * 0.85, 5)],
                        [round(wc_lon + sw_deg, 5), round(wc_lat + sw_deg * 0.18, 5)],
                        [round(wc_lon - sw_deg * 0.10, 5), round(wc_lat + sw_deg * 0.78, 5)],
                        [round(wc_lon - sw_deg, 5), round(wc_lat + sw_deg * 0.28, 5)],
                    ]
                    built_w.append({
                        "kind": w_pres,
                        "region_type": "polygon",
                        "points": w_poly,
                        "intensity": w_int,
                        **({"surface": str(wd.get("surface") or "water")} if w_pres.lower() == "song_bien" else {}),
                    })
                else:
                    r_w = 180.0 if zoom_tier in {"regional", "natural_broad"} else 85.0
                    w_int = float(wd.get("intensity") or 0.92)
                    built_w.append({
                        "kind": w_pres,
                        "region_type": "circle",
                        "center": [target_lon, target_lat],
                        "radius_km": r_w,
                        "intensity": w_int,
                        **({"surface": str(wd.get("surface") or "water")} if w_pres.lower() == "song_bien" else {}),
                    })
            if built_w:
                me_layers["weather"] = built_w

        # 9. Animated 100-stroke icons (from metric labels or icon names)
        st_lbls = [str(s).strip() for s in (me_layers.get("stroke_icon_labels") or []) if str(s).strip()]
        if st_lbls and not me_layers.get("stroke_icons"):
            ic_span = max(0.0018, 24.0 / (2.0 ** max(2.0, z_max_traj)))
            me_layers["stroke_icons"] = []
            for ic_i, ic_lbl in enumerate(st_lbls[:2]):
                low_ic = ic_lbl.lower()
                ic_name = "sea_wave" if any(k in low_ic for k in ("bơi", "nổi", "hải", "biển", "nước")) else "tank_armor"
                me_layers["stroke_icons"].append({
                    "icon": ic_name,
                    "lon": round(target_lon - ic_span * (1.05 if ic_i == 0 else 0.90), 5),
                    "lat": round(target_lat + ic_span * (1.25 if ic_i == 0 else -1.55), 5),
                    "label": ic_lbl.upper(),
                    "color": "cyan" if ic_name == "sea_wave" else "gold",
                    "delay": 0.08 + 0.08 * ic_i,
                })
        elif me_layers.get("stroke_icon_names") and not me_layers.get("stroke_icons"):
            me_layers["stroke_icons"] = [
                {"icon": str(ic_n), "lon": target_lon, "lat": target_lat, "delay": 0.08}
                for ic_n in list(me_layers.get("stroke_icon_names") or [])[:2]
            ]

        # 10. L6 Column Chart / Magnifier Zoom Lens Callout
        if isinstance(me_layers.get("chart_spec"), dict) and not me_layers.get("chart"):
            cspec = dict(me_layers["chart_spec"])
            ch_w = float(cspec.get("width_ratio") or (0.38 if z_max_traj < 12.5 else 0.39))
            ch_w = max(0.34, min(0.42 if z_max_traj < 12.5 else 0.44, ch_w))
            ch_x = max(0.44, round(0.82 - ch_w, 3))
            me_layers["chart"] = {
                "type": str(cspec.get("chart_type") or "column"),
                "title": str(cspec.get("title") or ""),
                "rows": list(cspec.get("rows") or []),
                "x": ch_x,
                "y": 0.40,
                "width": ch_w,
                "width_ratio": ch_w,
                "height": 0.26,
                "delay": 0.08,
            }
        elif isinstance(me_layers.get("callout_directive"), dict) and not me_layers.get("callout"):
            cod = dict(me_layers["callout_directive"])
            co_lon, co_lat = target_lon, target_lat
            if allow_l6_photo_card and me_layers.get("moving_objects_3d"):
                _st_m = next((m for m in me_layers["moving_objects_3d"] if isinstance(m, dict) and "lon" in m and "lat" in m), None)
                if isinstance(_st_m, dict):
                    co_lon, co_lat = float(_st_m["lon"]), float(_st_m["lat"])
            elif me_layers.get("real_routes") and isinstance(me_layers["real_routes"][0], dict) and me_layers["real_routes"][0].get("points"):
                _pts_c = me_layers["real_routes"][0]["points"]
                _mid_c = _pts_c[len(_pts_c) // 2]
                co_lon, co_lat = float(_mid_c[0]), float(_mid_c[1])
            me_layers["callout"] = {
                "style": str(cod.get("style") or "elbow_leader_text"),
                "raw_style": str(cod.get("raw_style") or ""),
                "color": str(cod.get("color") or "amber"),
                "lon": co_lon,
                "lat": co_lat,
                "title": str(cod.get("title") or hero["label"]),
                "subtitle": str(cod.get("subtitle") or ""),
                "width_ratio": float(cod.get("width_ratio") or 0.34),
                "anchor_side": "left" if allow_l6_photo_card else (str(cod.get("anchor_side") or "") or "right"),
                "coexist_with_photo_card": bool(allow_l6_photo_card),
                "delay": 0.10,
            }
        if isinstance(me_layers.get("template_popup"), dict) and allow_l6_photo_card:
            tp_d = me_layers["template_popup"]
            if str(tp_d.get("preset") or "").strip().lower() == "pc_so":
                tp_d["anchor_side"] = "left"
                tp_d["coexist_with_photo_card"] = True
        if not isinstance(me_layers.get("chart"), dict) and is_magnifier_callout and not me_layers.get("callout"):
            me_layers["callout"] = {
                "style": "magnifier_zoom_lens",
                "lon": target_lon,
                "lat": target_lat,
                **({"photo_id": pid_photo} if pid_photo else {}),
                "remove_bg": me_layers.get("remove_bg") or {"method": "auto", "preserve_thin_structures": True},
                "optical_flow_track": bool(me_layers.get("optical_flow_track", True)),
                "label": ("XE TĂNG LỘI NƯỚC T-1" if "t-1" in sh_all_txt.lower() else strip_forbidden_source_text(hero["label"])),
                "lens_x": 0.63,
                "lens_y": 0.48,
                "radius_ratio": 0.14,
                "delay": 0.08,
            }

        if me_layers.get("utility_names") and not me_layers.get("utilities"):
            me_layers["utilities"] = [
                {"kind": str(un), **({"from": [shot_routes[0]["points"][0][0], shot_routes[0]["points"][0][1]], "to": [shot_routes[0]["points"][-1][0], shot_routes[0]["points"][-1][1]]} if (str(un).lower() == "distance_ruler" and shot_routes) else {})}
                for un in list(me_layers.get("utility_names") or [])[:2]
            ]
        if me_layers.get("remove_bg") and isinstance(me_layers.get("custom_media"), list):
            for _cm in me_layers["custom_media"]:
                if isinstance(_cm, dict):
                    _cm.setdefault("remove_bg", me_layers["remove_bg"])
        if me_layers.get("moving_objects_3d"):
            for _rt in shot_routes:
                if isinstance(_rt, dict):
                    _rt.pop("vehicle", None)
            for _rt in globe_routes:
                if isinstance(_rt, dict):
                    _rt.pop("vehicle", None)
            if not vspec_pts and not me_layers.get("real_routes"):
                shot_routes = []
                globe_routes = []
        me_layers["narration"] = voice
        me_layers["shot_dur_s"] = sh_dur_s
        me_layers["max_zoom"] = z_max_traj
        arch_lbl_sh = archive_label_by_shot.get(sid, "")
        if arch_lbl_sh and isinstance(me_layers.get("template_popup"), dict):
            me_layers["template_popup"]["archive_label"] = arch_lbl_sh
        _hydrate_mapeffect_surface_and_scale(me_layers)
        from engine.entity_3d.visual_context import audit_visual_context
        me_layers["context_errors"] = audit_visual_context(me_layers)
        # Enforce Part 1 budget & filter blocked human assets at plan time
        me_layers = VisualHarmonyCoordinator().enforce_shot_budget(me_layers)

        if not pure_globe and not is_dual_split:
            prov_name = "esri_world"
            maps.append({
                "id": mid,
                "center": cam_params["center"],
                "end_center": cam_params["end_center"],
                "zoom": cam_params["zoom_start"],
                "end_zoom": cam_params["zoom_end"],
                "bearing_deg": cam_params["bearing_start"],
                "end_bearing_deg": cam_params["bearing_end"],
                "tilt_deg": cam_params["pitch_start"],
                "end_tilt_deg": cam_params["pitch_end"],
                "cam_v23_4": cam_params,
                **({"projection": "globe"} if needs_globe else {}),
                **({"map_cx": 0.34, "map_cy": 0.46} if has_right_l6_card else ({"map_cx": 0.42, "map_cy": 0.43} if has_biendong_or_vn_overview_cue else {"map_cy": 0.49 if zoom_tier == "regional" else 0.50})),
                "provider": prov_name,
                "polygons": _compute_shot_polys(z_max_traj, is_globe=False),
                **({"zones": sem_zones} if sem_zones else {}),
                "routes": shot_routes,
                "diorama_props": [],
                "pins": sh_pins,
                "shot_dur_s": round(sh_dur_s, 3),
                **({"tactical_overlays": sh_tactical} if sh_tactical else {}),
                **({"mapeffect_layers": me_layers} if me_layers else {}),
                **common_map_fx,
            })

        if needs_globe:
            g_r0 = round(max(3800.0, 18500.0 * (2.0 ** (-(max(1.5, min(5.7, cam_params["zoom_start"])) - 1.8) * 0.62))), 1)
            g_r1 = round(max(3800.0 if pure_globe else 450.0, 18500.0 * (2.0 ** (-(max(1.5, min(5.7, cam_params["zoom_end"])) - 1.8) * 0.62))), 1)
            g_spec: dict[str, Any] = {
                "id": gid,
                "projection": "globe",
                "center": cam_params["center"],
                "end_center": cam_params["end_center"],
                "zoom": min(5.7, cam_params["zoom_start"]),
                "end_zoom": min(5.7, cam_params["zoom_end"]),
                "range_km": g_r0,
                "end_range_km": g_r1,
                "tilt_deg": cam_params["pitch_start"],
                "end_tilt_deg": cam_params["pitch_end"],
                "heading_deg": cam_params["bearing_start"],
                "end_heading_deg": cam_params["bearing_end"],
                "allow_close_globe": True,
                "cam_v23_4": cam_params,
                **({"detail_map_ids": [mid]} if not pure_globe else {}),
                "polygons": _compute_shot_polys(z_min_traj, is_globe=True),
                **({"zones": sem_zones} if sem_zones else {}),
                "routes": globe_routes,
                "pins": sh_pins,
                "shot_dur_s": round(sh_dur_s, 3),
                **({"tactical_overlays": sh_tactical} if sh_tactical else {}),
                **({"mapeffect_layers": me_layers} if me_layers else {}),
                **common_map_fx,
            }
            if dark_earth:
                g_spec["day_night_terminator"] = {"sun_lon": target_lon - 58.0, "sun_lat": 15.0, "night_dim": (0.56 if sem_zones else 0.24)}
            if has_right_l6_card:
                g_spec["globe_cx"] = 0.34
                g_spec["globe_cy"] = 0.46
            elif has_biendong_or_vn_overview_cue:
                g_spec["globe_cx"] = 0.42
                g_spec["globe_cy"] = 0.43
            globes.append(g_spec)

        _t_lines_me = [
            strip_forbidden_source_text(str(x or "").strip())
            for x in (raw_me_early.get("title_lines") or [])
            if strip_forbidden_source_text(str(x or "").strip())
        ][:2]
        hdr_cfg: dict[str, Any] = {
            **({"kicker": "MÔ PHỎNG KHOA HỌC", "kicker_color": "amber"} if (idx == 0 and hypothetical) else {}),
            **({"instant_cover": True, "is_hook": True, "shot_dur_s": round(sh_dur_s, 3), "headline_scale": 0.050} if idx == 0 else {}),
            "enforce_cut_guard": True,
            "is_first_shot": idx == 0,
            "is_last_shot": idx == n - 1,
            "shot_dur_s": round(sh_dur_s, 3),
            "trans_in_s": round(float(trans_dur_s), 3) if trans_dict else 0.0,
            "headline": headline,
            **({"title_lines": _t_lines_me} if len(_t_lines_me) >= 2 else {}),
            "headline_color": "white",
            "highlight_keyword": True,
        }
        shot_cfg: dict[str, Any] = {
            "chapter_index": chap_idx,
            "canvas": "dual_satellite_split" if is_dual_split else ("globe_3d" if pure_globe else "satellite_map"),
            **(
                {"map_id": mid, "secondary_map_id": f"{mid}_bot", "split_labels": [str(vs_split[0]["label"]).upper(), str(vs_split[1]["label"]).upper()]}
                if is_dual_split
                else ({"globe_id": gid} if pure_globe else {"map_id": mid, **({"hybrid_globe_id": gid} if needs_globe else {})})
            ),
            **({"transition_in": trans_dict} if trans_dict else {}),
            "header": hdr_cfg,
            "shot_dur_s": round(sh_dur_s, 3),
            **({"tactical_overlays": sh_tactical} if sh_tactical else {}),
            **({"mapeffect_layers": me_layers} if me_layers else {}),
        }
        widget_boxes_norm: list[list[float]] = []
        if is_dual_split:
            widget_boxes_norm.append([0.08, 0.32, 0.84, 0.67])
        elif allow_l6_photo_card:
            raw_ct = str((inset_spec or {}).get("card_title") or (headline if idx == 0 else hero["label"])).strip()
            if len(raw_ct) > 54:
                raw_ct = raw_ct[:54].rsplit(" ", 1)[0]
            card_title = sanitize_card_title(raw_ct)
            raw_ins_cap = str((inset_spec or {}).get("card_caption") or sh.get("asset_caption") or sh.get("card_caption") or "")
            has_explicit_card_title = bool(str((inset_spec or {}).get("card_title") or "").strip())
            card_cap = (
                ""
                if (has_explicit_card_title and not raw_ins_cap.strip())
                else summarize_card_caption(
                    raw_ins_cap or quote,
                    title=card_title,
                    card_caption=raw_ins_cap,
                    max_words=7,
                )
            )
            card_w_r = max(0.34, min(0.44, float(me_layers.get("photo_width_ratio") or 0.38)))
            card_x_r = min(0.46, round(0.84 - card_w_r, 3))
            resolved_card_style = canonical_photo_card_style(
                me_layers.get("photo_card_style") or me_layers.get("photo_template_style") or me_layers.get("photo_callout_style")
            )
            anchor_ll_p = (
                (float(sh_pins[0]["lon"]), float(sh_pins[0]["lat"]))
                if sh_pins and "lon" in sh_pins[0] and "lat" in sh_pins[0]
                else (target_lon, target_lat)
            )
            shot_cfg["widget"] = {
                "type": "side_photo_card",
                "photo_id": pid_photo,
                "card_style": resolved_card_style,
                "remove_bg": False,
                "anchor_pin": sh_pins[0]["id"] if sh_pins else "",
                "anchor_lon": anchor_ll_p[0],
                "anchor_lat": anchor_ll_p[1],
                "quote_lead": card_title,
                "quote": card_cap,
                "card_caption": raw_ins_cap,
                "credit": "",
                **({"source_label": str(me_layers["photo_source_label"])} if me_layers.get("photo_source_label") else {}),
                **({"date_label": str(me_layers["photo_date_label"])} if me_layers.get("photo_date_label") else {}),
                **({"tilt_deg": float(me_layers["photo_tilt_deg"])} if me_layers.get("photo_tilt_deg") is not None else {}),
                **({"delay": 0.08} if idx > 0 else {}),
                "show_window": [0.04 if idx == 0 else 0.08, max(0.72, float(photo_end_u))],
                "retract_to_map": True,
                "x": card_x_r,
                "y": 0.39,
                "width": card_w_r,
                "aspect": 0.62,
                **({"callout_style": str(me_layers["photo_callout_style"]).strip().lower()} if me_layers.get("photo_callout_style") else {}),
                **({"template_style": str(me_layers["photo_template_style"]).strip().lower()} if me_layers.get("photo_template_style") else {}),
                **({"entry_fx": str(me_layers["photo_entry_fx"]).strip().lower()} if me_layers.get("photo_entry_fx") else {}),
                **({"archive_label": arch_lbl_sh} if arch_lbl_sh else {}),
                "fallback_widget": fallback_cmp,
            }
            widget_boxes_norm.append([card_x_r, 0.39, round(card_x_r + card_w_r, 3), 0.59])
        elif hypothetical and not big_stat_wdg and not dense_me_visual and 0 < idx < n - 1:
            shot_cfg["widget"] = {
                "type": "science_mechanism_card",
                "mode": sci_mode,
                "title": headline[:30],
                "caveat": "SƠ ĐỒ MINH HỌA KHOA HỌC · KHÔNG THEO TỶ LỆ",
                "y": 0.43,
            }
            widget_boxes_norm.append([0.08, 0.43, 0.84, 0.65])
        elif big_stat_wdg:
            shot_cfg["widget"] = big_stat_wdg
            if big_stat_wdg.get("type") == "comparison_bar_card":
                wx = float(big_stat_wdg.get("x", 0.08))
                wy = float(big_stat_wdg.get("y", 0.48))
                ww = float(big_stat_wdg.get("width", 0.72))
                n_r = max(1, len(big_stat_wdg.get("rows") or []))
                wh = min(0.24, 0.036 + n_r * 0.050)
                widget_boxes_norm.append([round(wx, 3), round(wy, 3), round(min(0.84, wx + ww), 3), round(min(0.678, wy + wh), 3)])
            else:
                wx = float(big_stat_wdg.get("x", 0.08))
                wy = float(big_stat_wdg.get("y", 0.50))
                ww = float(big_stat_wdg.get("width", 0.44))
                widget_boxes_norm.append([round(wx, 3), round(wy, 3), round(wx + ww, 3), round(min(0.675, wy + 0.135), 3)])
        elif isinstance(me_layers.get("chart"), dict):
            ch_w = me_layers["chart"]
            cx_n = float(ch_w.get("x", 0.42))
            cy_n = float(ch_w.get("y", 0.42))
            cw_n = float(ch_w.get("width", 0.41))
            ch_n = float(ch_w.get("height", 0.24))
            widget_boxes_norm.append([round(cx_n, 3), round(cy_n, 3), round(min(0.84, cx_n + cw_n), 3), round(min(0.68, cy_n + ch_n), 3)])
        elif isinstance(me_layers.get("callout"), dict):
            widget_boxes_norm.append([0.48, 0.34, 0.78, 0.66])

        nc_shots[sid] = shot_cfg

        # Build pre-render Zero-Wrong-Zoom geofence & sovereignty audit record
        active_poly_ids = [str(p["id"]) for p in polys_for_audit if isinstance(p, dict) and p.get("id")]
        req_vn_sov = bool(
            (primary_iso == "VNM")
            and (not is_world_episode)
            and has_biendong_or_vn_overview_cue
            and (zoom_tier in {"globe", "regional"} or z_min_traj < 9.5)
        )
        has_hs_ts = any(bool(p.get("show_sovereign_archipelagos")) for p in polys_for_audit if isinstance(p, dict) and p.get("id") == "VNM")
        sov_lbls = ["Quần đảo Hoàng Sa (Việt Nam)", "Quần đảo Trường Sa (Việt Nam)"] if (req_vn_sov or has_hs_ts) else []
        exp_isos = [str(c["id"]) for c in (zoom_c_matched or sh_matched_c)]
        if is_world_episode or (primary_iso != "VNM" and "VNM" not in active_poly_ids):
            exp_isos = [c for c in exp_isos if c != "VNM"]
        expected_iso = exp_isos[0] if exp_isos else primary_iso
        allowed_isos = sorted({c for c in (primary_iso, *exp_isos, *sh_country_ids) if c and not (is_world_episode and c == "VNM")})
        m0_s, s0_s = int(sh_start_s // 60), int(round(sh_start_s % 60))
        m1_s, s1_s = int(sh_end_s // 60), int(round(sh_end_s % 60))
        audit_wdg = shot_cfg.get("widget") if isinstance(shot_cfg.get("widget"), dict) else {}
        geo_audit_shots.append({
            "shot_id": sid,
            "timestamp": f"{m0_s:02d}:{s0_s:02d}–{m1_s:02d}:{s1_s:02d}",
            "start_s": sh_start_s,
            "end_s": sh_end_s,
            "target_name": strip_forbidden_source_text(hero["label"]),
            "admin_region": extract_admin_region(zoom_loc_txt, hero["label"], country_label_by_iso.get(primary_iso, primary_iso)),
            "country_iso": primary_iso,
            "expected_country_iso": expected_iso,
            "allowed_country_isos": allowed_isos,
            "lat": round(target_lat, 5),
            "lon": round(target_lon, 5),
            "end_lat": round(float(cam_params["end_center"][1]), 5),
            "end_lon": round(float(cam_params["end_center"][0]), 5),
            "zoom_tier": zoom_tier,
            "feature_type": feature_type,
            "zoom_start": cam_params["zoom_start"],
            **({"zoom_mid": round(float(traj_audit_fn(0.5)[2]), 2)} if vspec.get("zoom_mid") is not None else {}),
            "zoom_min": round(float(z_min_traj), 2),
            **({"scripted_zoom": True} if vspec.get("zoom_start") is not None else {}),
            "zoom_end": cam_params["zoom_end"],
            "pitch": cam_params["pitch_end"],
            "bearing_start": round(float(cam_params["bearing_start"]), 2),
            "bearing": cam_params["bearing_end"],
            "camera_mode": camera_mode,
            "transition_in": trans_kind,
            "route_count": len(shot_routes),
            "active_polygons": active_poly_ids,
            "sovereignty_labels": sov_lbls,
            "requires_vn_sovereignty": req_vn_sov,
            "header_kicker": str(hdr_cfg.get("kicker") or ""),
            "headline": headline,
            "card_title": str(audit_wdg.get("quote_lead") or ""),
            "card_caption": str(audit_wdg.get("quote") or ""),
            "stat_unit": str(audit_wdg.get("unit") or ""),
            "stat_sublabel": str(audit_wdg.get("caption") or ""),
            "pin_flags": [str(p.get("flag_iso2") or "") for p in sh_pins if p.get("flag_iso2")],
            "pin_labels": [str(p.get("label") or "") for p in sh_pins if p.get("label")],
            "overlay_texts": [
                headline,
                str(audit_wdg.get("quote") or ""),
                str(audit_wdg.get("caption") or ""),
                *(str(p.get("label") or "") for p in sh_pins),
            ],
            "widget_boxes_norm": widget_boxes_norm,
        })

        prev_state = {
            "canvas": shot_cfg["canvas"],
            "center": [target_lon, target_lat],
            "end_center": list(cam_params["end_center"]),
            "pitch_end": cam_params["pitch_end"],
            "zoom": cam_params["zoom_end"],
            "zoom_tier": zoom_tier,
            "bearing_end": cam_params["bearing_end"],
            "primary_iso": primary_iso,
            "same_site_streak": same_site_streak,
            "countries": set(sh_country_ids),
            "is_closeup": is_facility_closeup,
        }

    return {
        "chapters": chapters,
        "photos": photos,
        "maps": maps,
        "globes": globes,
        "osm_queries": osm_queries,
        "shots": nc_shots,
        "geo_audit_shots": geo_audit_shots,
    }


def _default_nc_plan(
    timeline: dict[str, Any],
    folder: Path,
    *,
    preset_name: str = "editor_nhieuchuyen",
) -> dict[str, Any]:
    """Auto-compile ANY plain SCRIPT.MD (+ optional map_data.json) into 4-chapter @editornhieuchuyen / vebay_signature plan."""
    is_signature = str(preset_name or "").strip().lower() == "vebay_signature"
    if is_signature:
        return _default_signature_nc_plan(timeline, folder)

    shots = list(timeline.get("shots") or [])
    n = max(1, len(shots))
    chapters = ["BỐI CẢNH", "NGUYÊN NHÂN", "CƠ CHẾ", "KẾT LUẬN"]
    photos: list[dict[str, Any]] = []
    maps: list[dict[str, Any]] = []
    globes: list[dict[str, Any]] = []
    osm_queries: list[dict[str, Any]] = []
    nc_shots: dict[str, Any] = {}

    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    pins_all: list[dict[str, Any]] = []
    for mk in map_layer.get("markers") or []:
        if isinstance(mk, dict) and "lon" in mk and "lat" in mk:
            pins_all.append({
                "lon": float(mk["lon"]),
                "lat": float(mk["lat"]),
                "label": str(mk.get("label") or mk.get("name") or "").strip(),
                "style": "dark_card",
                "shot_id": str(mk.get("reveal_shot") or ""),
            })
    routes_all: list[dict[str, Any]] = []
    for rt in map_layer.get("routes") or []:
        pts = rt.get("points") or []
        if isinstance(rt, dict) and len(pts) >= 2:
            routes_all.append({"points": pts, "color": "gold", "vehicle": "airplane"})
    default_center = [pins_all[0]["lon"], pins_all[0]["lat"]] if pins_all else [106.70, 10.78]

    for c in map_layer.get("countries") or []:
        if isinstance(c, dict) and (c.get("name") or c.get("display_name")):
            q_name = str(c.get("name") or c.get("display_name")).strip()
            osm_queries.append({"id": f"osm_{len(osm_queries)}", "label": str(c.get("display_name") or q_name).upper(), "query": q_name})

    for idx, sh in enumerate(shots):
        sid = str(sh["id"])
        chap_idx = -1 if idx == 0 else min(3, ((idx - 1) * 4) // max(1, n - 1))
        voice = str(sh.get("voice") or "").strip()
        popup = str(sh.get("popup") or "").strip()
        headline = popup or (" ".join(voice.split()[:6]).upper())
        clauses = [c.strip() for c in re.split(r"[.!?]+", voice) if c.strip()]
        quote = clauses[-1] if clauses else voice
        url = str(sh.get("asset_url") or "").strip()
        nums = _NUM_RE.findall(f"{popup} {voice}")

        if idx == 0:
            small_cnt = next((int(float(nv[0].replace(",", "."))) for nv in nums if 4 <= float(nv[0].replace(",", ".") if nv[0].replace(",", ".").replace(".", "", 1).isdigit() else 0) <= 40), None)
            if small_cnt is not None:
                nc_shots[sid] = {
                    "chapter_index": -1,
                    "canvas": "dark_blueprint_grid",
                    "header": {"kicker": "BẢN TIN PHÂN TÍCH", "headline": headline, "headline_color": "gold", "italic": True},
                    "widget": {
                        "type": "icon_matrix_grid",
                        "style": "blueprint_hook",
                        "count": small_cnt,
                        "cols": 6,
                        "icon": "airplane",
                        "bottom_band": {"headline": quote[:56].upper(), "subtext": popup or "SỰ THẬT ĐẰNG SAU LÀ GÌ?"},
                    },
                }
            else:
                # Hook with crawled photo if available, else dark blueprint thesis
                pid = f"auto_{sid.lower()}"
                queries = _auto_photo_queries(sh, map_layer)
                if url or queries:
                    photos.append({
                        "id": pid,
                        "url": url,
                        "queries": queries or [headline],
                        "credit": str(sh.get("asset_credit") or ""),
                        "license": str(sh.get("asset_license") or ""),
                        "optional": not bool(url),
                    })
                nc_shots[sid] = {
                    "chapter_index": -1,
                    "canvas": "blurred_photo_backdrop" if (url or queries) else "dark_blueprint_grid",
                    "backdrop_photo_id": pid if (url or queries) else "",
                    "header": {"pill": "TIÊU ĐIỂM", "pill_color": "amber", "headline": headline, "headline_color": "gold", "italic": True},
                    "widget": {
                        "type": "framed_photo_card" if (url or queries) else "comparison_bar_card",
                        "photo_id": pid,
                        "quote_lead": headline,
                        "quote": quote,
                        "rows": [{"label": clauses[0][:34] if clauses else headline, "value": 85, "display": popup or "100%", "color": "amber"}],
                    },
                    "citation": str(sh.get("asset_credit") or ""),
                }
            continue

        if url:
            pid = f"auto_{sid.lower()}"
            photos.append({
                "id": pid, "url": url, "credit": str(sh.get("asset_credit") or ""),
                "license": str(sh.get("asset_license") or ""), "optional": False,
            })
            nc_shots[sid] = {
                "chapter_index": chap_idx,
                "canvas": "blurred_photo_backdrop",
                "backdrop_photo_id": pid,
                "header": {"pill": chapters[max(0, chap_idx)], "headline": headline, "headline_color": "gold"},
                "widget": {"type": "framed_photo_card", "photo_id": pid, "quote": quote},
                "citation": str(sh.get("asset_credit") or ""),
            }
            continue

        # Rich rotating visual rhythm for plain SCRIPT.MD shots:
        # idx == n - 1 -> payoff split-flap counter or option card
        # idx % 3 == 1 -> warm_cream_paper pattern interrupt (timeline or comparison bars)
        # idx % 3 == 2 -> satellite_map + radial_zoom_blur
        # idx % 3 == 0 -> crawled documentary photo card (optional, degrades to staggered_checklist)
        if idx == n - 1 and nums:
            raw_num = nums[0][0].replace(",", "")
            digits = "".join(ch for ch in raw_num if ch.isdigit())[:4] or "100"
            nc_shots[sid] = {
                "chapter_index": chap_idx,
                "canvas": "dark_blueprint_grid",
                "header": {"headline": headline, "headline_color": "gold"},
                "widget": {
                    "type": "split_flap_counters",
                    "groups": [{"label": popup or "CON SỐ CHỐT HẠ", "value": digits, "digit_color": "amber"}],
                    "note": quote,
                },
            }
        elif idx % 3 == 1 and not (is_signature and globes and not maps):
            nc_shots[sid] = {
                "chapter_index": chap_idx,
                "canvas": "warm_cream_paper",
                "header": {"headline": headline, "headline_color": "dark"},
                "widget": {
                    "type": "horizontal_node_timeline",
                    "nodes": [
                        {"title": (clauses[0][:18] if len(clauses) > 0 else "MỐC 1"), "subtitle": popup or "Khởi điểm", "color": "red"},
                        {"title": (clauses[1][:18] if len(clauses) > 1 else "DIỄN BIẾN"), "subtitle": "Tăng tốc", "color": "amber"},
                        {"title": "KẾT QUẢ", "subtitle": "Tác động thực tế", "color": "gold"},
                    ],
                },
            }
        elif idx % 3 == 2 or (is_signature and globes and not maps):
            mid = f"auto_map_{sid.lower()}"
            shot_pins = [p for p in pins_all if not p["shot_id"] or p["shot_id"] == sid][:3] or pins_all[:2]
            ctr = [shot_pins[0]["lon"], shot_pins[0]["lat"]] if shot_pins else default_center
            if is_signature and not globes:
                gid = f"auto_globe_{sid.lower()}"
                globes.append({
                    "id": gid,
                    "center": ctr,
                    "end_center": [ctr[0] + 6.0, max(-68.0, min(68.0, ctr[1] + 2.0))],
                    "range_km": 5200.0,
                    "end_range_km": 4400.0,
                    "pitch_deg": -52.0,
                    "heading_deg": -14.0,
                    "end_heading_deg": 10.0,
                    "routes": routes_all[:1],
                    "pins": shot_pins,
                })
                nc_shots[sid] = {
                    "chapter_index": chap_idx,
                    "canvas": "globe_3d",
                    "globe_id": gid,
                    "transition_in": {"kind": "radial_zoom_blur", "duration_frames": 8},
                    "header": {"pill": chapters[max(0, chap_idx)], "headline": headline, "headline_color": "white"},
                    "citation": "Ảnh nền: Esri World Imagery · Ranh giới: Natural Earth",
                }
            else:
                z_mode = str(sh.get("zoom_mode") or "").casefold()
                cam_r = str(sh.get("camera_rule") or "").casefold()
                is_cu = z_mode == "facility_closeup"
                use_orbit = "orbit" in cam_r and not is_cu
                brg = 12.0 if (is_signature and use_orbit) else 0.0
                z0 = float(sh.get("target_zoom") or 14.8) - 0.3 if is_cu else (5.8 if is_signature else 9.2)
                z1 = min(16.0, z0 + 0.45) if is_cu else (7.2 if is_signature else 10.0)
                maps.append({
                    "id": mid,
                    "center": ctr,
                    "end_center": list(ctr) if (is_cu or "locked" in cam_r) else [ctr[0] + 0.35, ctr[1] + 0.15],
                    "zoom": z0,
                    "end_zoom": z1,
                    "bearing_deg": brg,
                    "end_bearing_deg": (brg + 6.0) if use_orbit else brg,
                    "tilt_deg": 20.0 if (is_signature and not is_cu and "locked" not in cam_r and not routes_all) else (20.0 if use_orbit else 0.0),
                    "end_tilt_deg": 22.0 if (is_signature and not is_cu and "locked" not in cam_r and not routes_all) else (22.0 if use_orbit else 0.0),
                    "provider": "esri_world" if z1 >= 12.0 else "eox_s2",
                    "routes": routes_all[:1] if not is_cu else [],
                    "pins": shot_pins,
                })
                nc_shots[sid] = {
                    "chapter_index": chap_idx,
                    "canvas": "satellite_map",
                    "map_id": mid,
                    "transition_in": {"kind": "radial_zoom_blur", "duration_frames": 8 if is_signature else 14} if (is_cu or idx == 0) else None,
                    "header": {"pill": chapters[max(0, chap_idx)], "headline": headline, "headline_color": "white"},
                    "citation": "Ảnh nền: Esri World Imagery, EOX Sentinel-2 · Ranh giới: © OpenStreetMap / Natural Earth" if z1 >= 12.0 else "Ảnh nền: EOX Sentinel-2 Cloudless, Esri · Ranh giới: © OpenStreetMap / Natural Earth",
                }
        else:
            pid = f"auto_{sid.lower()}"
            queries = _auto_photo_queries(sh, map_layer) or [headline]
            photos.append({"id": pid, "queries": queries, "optional": True})
            nc_shots[sid] = {
                "chapter_index": chap_idx,
                "canvas": "blurred_photo_backdrop",
                "backdrop_photo_id": pid,
                "header": {"pill": chapters[max(0, chap_idx)], "headline": headline, "headline_color": "gold"},
                "widget": {
                    "type": "framed_photo_card",
                    "photo_id": pid,
                    "quote": quote,
                    "fallback_widget": {
                        "type": "staggered_checklist",
                        "items": [{"icon": "hourglass", "label": c[:28]} for c in (clauses[:3] or [headline])],
                        "footer": popup,
                    },
                },
            }

    return {"chapters": chapters, "photos": photos, "maps": maps, "globes": globes, "osm_queries": osm_queries, "shots": nc_shots}


def _select_preview_shots(
    timeline: dict[str, Any],
    max_seconds: float = 18.0,
    shot_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    fps = max(1, int(timeline["fps"]))
    shots = list(timeline["shots"])
    want_set = {str(sid).strip() for sid in (shot_ids or []) if str(sid).strip()}
    selected: list[dict[str, Any]] = []
    acc_frames = 0
    for sh in shots:
        if want_set and str(sh["id"]) not in want_set:
            continue
        dur_f = int(sh["end_frame"]) - int(sh["start_frame"])
        if not want_set and selected and (acc_frames + dur_f) / fps > max_seconds:
            break
        copy_sh = copy.deepcopy(sh)
        old_start_s = float(sh["start_frame"]) / float(fps)
        new_start_s = float(acc_frames) / float(fps)
        delta_s = new_start_s - old_start_s
        if isinstance(copy_sh.get("word_timings"), list) and abs(delta_s) > 1e-4:
            for wt in copy_sh["word_timings"]:
                if isinstance(wt, dict):
                    wt["start_s"] = round(max(0.0, float(wt.get("start_s", 0.0)) + delta_s), 3)
                    wt["end_s"] = round(max(float(wt["start_s"]), float(wt.get("end_s", 0.0)) + delta_s), 3)
        copy_sh["start_frame"] = acc_frames
        acc_frames += dur_f
        copy_sh["end_frame"] = acc_frames
        selected.append(copy_sh)
    if want_set and not selected:
        raise ValueError(f"No matching shots found for preview shot_ids={sorted(want_set)}")
    out = copy.deepcopy(timeline)
    out["shots"] = selected
    out["total_frames"] = acc_frames
    out["duration_s"] = round(float(acc_frames) / float(fps), 4)
    out["delivery_mode"] = "SCRIPT_PREVIEW"
    return out


def _tighten_nc_shot_frames(
    ep_dir: Path,
    timeline: dict[str, Any],
    *,
    tail_s: float = 0.16,
    max_extra_hold_s: float = 0.22,
    final_hold_s: float = 0.32,
    write_lock: bool = True,
) -> dict[str, Any]:
    """Tighten rough script shot slots to spoken WAV duration and sync timeline_lock.json."""
    fps = max(1, int(timeline.get("fps") or 60))
    lock_path = ep_dir / "audio" / "timeline_lock.json"
    existing_lock: dict[str, Any] = {}
    authored_by_shot: dict[str, int] = {}
    if lock_path.is_file():
        try:
            existing_lock = json.loads(lock_path.read_text(encoding="utf-8"))
            for row in existing_lock.get("shots") or []:
                if isinstance(row, dict) and row.get("shot_id"):
                    authored_by_shot[str(row["shot_id"])] = int(row.get("authored_frames") or 0)
        except (OSError, ValueError):
            existing_lock = {}

    orig_total = int(existing_lock.get("authored_total_frames") or timeline.get("total_frames") or 0)
    shots = list(timeline.get("shots") or [])
    cursor = 0
    records: list[dict[str, Any]] = []
    all_wavs_present = True
    max_total_frames = round(max(58.5, (orig_total / float(max(1, fps))) + 2.0) * fps)
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or "")
        slot_frames = max(2, int(sh["end_frame"]) - int(sh["start_frame"]))
        orig_authored = authored_by_shot.get(sid) or slot_frames
        wav_path = ep_dir / "audio" / f"{sid}.wav"
        is_last = idx == len(shots) - 1
        if wav_path.is_file():
            with wave.open(str(wav_path), "rb") as src:
                voice_s = src.getnframes() / float(max(1, src.getframerate()))
            if not sh.get("hold_seconds"):
                eff_tail = max(tail_s, final_hold_s) if is_last else tail_s
                min_frames = math.ceil((voice_s + eff_tail) * fps)
                cap_frames = math.ceil((voice_s + (max(max_extra_hold_s, final_hold_s) if is_last else max_extra_hold_s)) * fps)
                dur_frames = max(min_frames, min(slot_frames, cap_frames))
                if is_last and cursor + dur_frames > max_total_frames:
                    dur_frames = max(math.ceil((voice_s + tail_s) * fps), max_total_frames - cursor)
            else:
                dur_frames = slot_frames
            records.append({
                "shot_id": sid,
                "voice_seconds": round(voice_s, 3),
                "authored_frames": orig_authored,
                "locked_frames": max(2, dur_frames),
                "extended_frames": max(0, max(2, dur_frames) - orig_authored),
                "start_frame": cursor,
                "end_frame": cursor + max(2, dur_frames),
            })
        else:
            all_wavs_present = False
            dur_frames = slot_frames
        sh["start_frame"] = cursor
        cursor += max(2, dur_frames)
        sh["end_frame"] = cursor

    timeline["total_frames"] = cursor
    if (ep_dir / "audio").is_dir() and all_wavs_present and records:
        lock_doc = {
            "schema": "vebay.voice-timeline-lock.v1",
            "fps": fps,
            "tail_padding_seconds": float(tail_s),
            "authored_total_frames": orig_total,
            "locked_total_frames": cursor,
            "shots": records,
        }
        timeline["voice_timeline_lock"] = lock_doc
        if write_lock:
            lock_path.write_text(json.dumps(lock_doc, ensure_ascii=False, indent=2), encoding="utf-8")
            tts_manifest_path = ep_dir / "audio" / "tts_manifest.json"
            if tts_manifest_path.is_file():
                try:
                    tts_manifest = json.loads(tts_manifest_path.read_text(encoding="utf-8"))
                    tts_manifest["timeline_lock"] = {
                        "path": "audio/timeline_lock.json",
                        "locked_total_frames": cursor,
                    }
                    tts_manifest_path.write_text(json.dumps(tts_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                except (OSError, ValueError):
                    pass
    return timeline


def _collect_sfx_events(
    timeline: dict[str, Any],
    nc_shots: dict[str, Any],
    ep_cfg: dict[str, Any] | None = None,
    *,
    sfx_base_vol: float = 0.32,
) -> list[dict[str, Any]]:
    fps = max(1, int(timeline.get("fps") or 60))
    total_dur = float(timeline["total_frames"]) / fps
    shot_by_id = {str(sh["id"]): sh for sh in (timeline.get("shots") or [])}
    explicit = list(((ep_cfg or {}).get("audio") or {}).get("sfx_events") or [])
    if explicit:
        mapped: list[dict[str, Any]] = []
        for ev in explicit:
            if not isinstance(ev, dict) or not ev.get("cue"):
                continue
            sid = str(ev.get("shot_id") or "")
            sh = shot_by_id.get(sid)
            if sh is not None:
                t0 = float(sh["start_frame"]) / fps
                t1 = float(sh["end_frame"]) / fps
                dur = max(0.3, t1 - t0)
                if "shot_progress" in ev:
                    at_s = t0 + dur * float(ev["shot_progress"])
                elif "offset_seconds" in ev:
                    at_s = t0 + float(ev["offset_seconds"])
                else:
                    at_s = t0 + 0.10
            else:
                at_s = float(ev.get("at_seconds", 0.08))
            role = str(ev.get("role") or "foreground_accent")
            out_ev: dict[str, Any] = {
                "shot_id": sid or "SHOT_01",
                "cue": str(ev["cue"]).strip(),
                "role": role,
                "at_seconds": round(max(0.02, min(total_dur - 0.10, at_s)), 4),
                "gain_db": float(ev.get("gain_db", DEFAULT_SFX_ROLE_GAIN_DB.get(role, -3.5))),
            }
            if ev.get("duration"):
                out_ev["duration"] = float(ev["duration"])
            mapped.append(out_ev)
        if mapped:
            return mapped

    base_db = 20.0 * math.log10(max(0.05, float(sfx_base_vol)))

    def _rel_gain(target_abs_db: float) -> float:
        return round(max(-20.0, min(0.0, float(target_abs_db) - base_db)), 2)

    is_v23_4_sig = (
        str(timeline.get("editorial_mode") or "").lower() == "vebay_signature"
        or any(
            str((cfg.get("transition_in") or {}).get("kind") or "").lower()
            in {"globe_arc", "whip_pan_blur", "speed_ramp_zoom", "split_compare_wipe", "beacon_match_cut"}
            for cfg in nc_shots.values()
            if isinstance(cfg, dict)
        )
    )

    events: list[dict[str, Any]] = []
    last_t = -99.0
    last_boom_t = -99.0
    climax_booms = 0
    for idx, sh in enumerate(timeline.get("shots") or []):
        sid = str(sh["id"])
        t0 = float(sh["start_frame"]) / fps
        t1 = float(sh["end_frame"]) / fps
        dur = max(0.5, t1 - t0)
        cfg = dict(nc_shots.get(sid) or {})
        cues = [str(c).strip() for c in (sh.get("sfx") or []) if str(c).strip()]

        def _push(cue: str, role: str, at_s: float, min_gap: float = 0.85, gain_db_override: float | None = None) -> None:
            nonlocal last_t
            at_clamped = max(0.02, min(total_dur - 0.12, at_s))
            if at_clamped - last_t < min_gap:
                return
            events.append({
                "shot_id": sid,
                "cue": cue,
                "role": role,
                "at_seconds": round(at_clamped, 4),
                "gain_db": float(gain_db_override if gain_db_override is not None else DEFAULT_SFX_ROLE_GAIN_DB.get(role, -3.5)),
            })
            last_t = at_clamped

        trans = dict(cfg.get("transition_in") or {})
        tkind = str(trans.get("kind") or "").lower()
        tr_dur_s = float(trans.get("duration_s") or 0.30)
        widget = dict(cfg.get("widget") or {})
        wtype = str(widget.get("type") or "")
        voice_txt = str(sh.get("voice") or "")

        if is_v23_4_sig:
            cues_low = {c.lower() for c in cues}
            if idx == 0:
                # Hook opening punch: crisp sub_boom (-16 dB) at 0.02s
                _push("sub_boom", "foreground_accent", max(0.02, t0 + 0.02), min_gap=0.0, gain_db_override=_rel_gain(-16.0))
                last_boom_t = t0 + 0.02
                if any("whoosh" in c for c in cues_low):
                    _push("whoosh", "transition", max(0.20, t0 + min(1.3, dur * 0.35)), min_gap=0.15, gain_db_override=_rel_gain(-18.0))
            else:
                if tkind in {"globe_arc", "whip_pan_blur", "speed_ramp_zoom"} or any("whoosh" in c for c in cues_low):
                    # Sync whoosh (-18 dB) right to transition velocity peak
                    _push("whoosh", "transition", max(0.02, t0 + tr_dur_s * 0.25 - 0.08), min_gap=0.55, gain_db_override=_rel_gain(-18.0))
                elif tkind == "beacon_match_cut":
                    _push("ping", "foreground_accent", max(0.02, t0 + 0.06), min_gap=0.55, gain_db_override=_rel_gain(-20.0))
                elif tkind == "split_compare_wipe" or "wipe_whoosh" in cues_low:
                    _push("soft_swoosh", "transition", max(0.02, t0 + 0.04), min_gap=0.55, gain_db_override=_rel_gain(-18.0))

                is_climax_beat = (
                    "sub_boom" in cues_low
                    or (
                        climax_booms < 2
                        and idx < max(2, len(timeline.get("shots") or []) - 1)
                        and (t0 - last_boom_t) >= 6.0
                        and ("!" in voice_txt or any(k in voice_txt.lower() for k in ("khổng lồ", "trống trơn", "kỷ lục", "đáng kinh ngạc", "biến mất", "cực mạnh", "không kịp", "chạy thử", "kẹt cứng", "10 làn")))
                    )
                )
                if is_climax_beat and idx < max(2, len(timeline.get("shots") or []) - 1):
                    boom_at = t0 + (min(dur * 0.55, 2.2) if "sub_boom" in cues_low and tkind in {"speed_ramp_zoom", "globe_arc", "whip_pan_blur"} else 0.14)
                    _push("sub_boom", "foreground_accent", boom_at, min_gap=0.25, gain_db_override=_rel_gain(-16.0))
                    last_boom_t = boom_at
                    climax_booms += 1

            # Sync ui_tick / ping (-20 dB) with stat counter / territory highlight reveal
            if "ui_tick" in cues_low or "ping" in cues_low or (widget and dur >= 2.0):
                w_delay = max(0.04, min(0.55, float(widget.get("delay", 0.12) if widget else 0.35)))
                tick_at = t0 + max(0.30, dur * w_delay)
                tick_cue = "ui_tick" if ("ui_tick" in cues_low or wtype in {"editorial_big_stat", "comparison_bar_card", "split_flap_counters"}) else "ping"
                _push(tick_cue, "foreground_accent", tick_at, min_gap=0.45, gain_db_override=_rel_gain(-20.0))
            elif idx == 0:
                _push("ping", "foreground_accent", t0 + min(1.4, dur * 0.42), min_gap=0.50, gain_db_override=_rel_gain(-20.0))
            generic_done = {"whoosh", "whoosh_globe", "wipe_whoosh", "sub_boom", "ui_tick", "ping"}
            authored_extras = [c for c in cues if str(c).strip().lower() not in generic_done]
            for ex_i, ex_cue in enumerate(authored_extras[:2]):
                ex_at = max(0.04, t0 + (0.18 if ex_i == 0 else min(max(0.55, dur * 0.48), 2.1)))
                _push(str(ex_cue), "foreground_accent", ex_at, min_gap=0.22, gain_db_override=_rel_gain(-19.5))
            tact_ov = (cfg.get("tactical_overlays") if isinstance(cfg, dict) else None) or (
                sh.get("tactical_overlays") if isinstance(sh, dict) else None
            )
            if isinstance(tact_ov, dict) and tact_ov:
                for cc in detect_tactical_clash_cues(tact_ov, dur):
                    c_name = str(cc.get("cue") or "radar_ping")
                    c_at = t0 + float(cc.get("at_s") or 0.5)
                    c_gain = _rel_gain(-18.0 if c_name == "sub_hit" else -20.0)
                    _push(c_name, "foreground_accent", c_at, min_gap=0.22, gain_db_override=c_gain)
            continue

        if idx == 0:
            _push(cues[0] if cues else "marimba_accent", "foreground_accent", max(0.05, t0 + 0.10), min_gap=0.0)
        else:
            if tkind == "radial_zoom_blur":
                _push("soft_swoosh", "transition", max(0.02, t0 - 0.10), min_gap=0.75)
            elif cues:
                _push(cues[0], "transition" if "swoosh" in cues[0] else "foreground_accent", t0 + 0.08, min_gap=0.80)
            else:
                _push("soft_pop", "foreground_accent", t0 + 0.12, min_gap=0.85)

        if widget and dur >= 3.2:
            mid_cue = "tiny_chime" if wtype in {"split_flap_counters", "dual_liquid_cups"} else (cues[1] if len(cues) > 1 else "tick")
            _push(mid_cue, "foreground_accent", t0 + dur * 0.45, min_gap=1.10)
        tact_ov = scfg.get("tactical_overlays") if isinstance(scfg, dict) else None
        if isinstance(tact_ov, dict) and tact_ov:
            for cc in detect_tactical_clash_cues(tact_ov, dur):
                c_name = str(cc.get("cue") or "radar_ping")
                c_at = t0 + float(cc.get("at_s") or 0.5)
                _push(c_name, "foreground_accent", c_at, min_gap=0.22)

    return events


def build_editor_nhieuchuyen_episode(
    folder: Path,
    *,
    profile: str = "D",
    preview: bool = False,
    master_name: str | None = None,
    preset_name: str | None = None,
    allow_preset_fallback: bool = False,
    max_size_mb: float | None = None,
    shot_ids: Sequence[str] | None = None,
) -> Path:
    """Compile script + crawled assets + satellite/globe maps into a unified @editornhieuchuyen/vebay_signature MP4."""
    ep_dir = Path(folder).resolve()
    cfg_path = ep_dir / "episode_config.json"
    ep_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    cfg_preset = str(ep_cfg.get("preset") or "").strip()
    eff_preset_name = str(
        preset_name
        or (cfg_preset if cfg_preset in {"editor_nhieuchuyen", "vebay_signature"} else "editor_nhieuchuyen")
    ).strip()
    preset = copy.deepcopy(load_preset(eff_preset_name))
    timeline = parse_script(ep_dir)
    use_fenrir = ep_cfg.get("rules_version") == "6.4" and eff_preset_name == "vebay_signature"
    if use_fenrir:
        for sh in timeline["shots"]:
            geo = sh.get("v23_4_spec") or {}
            if any(geo.get(field) is None for field in ("lat", "lon", "country_iso")):
                raise ValueError(f"{sh['id']}: V6.4 requires an explicit WGS84 center and country_iso")

    nc_spec = copy.deepcopy(ep_cfg.get("nc_spec") or {})
    if not nc_spec or not nc_spec.get("shots"):
        nc_spec = _default_nc_plan(timeline, ep_dir, preset_name=eff_preset_name)

    if use_fenrir:
        from engine.fenrir_narration import synthesize
        synthesize(ep_dir, timeline["shots"])
    else:
        # Voice synthesis lock (Giọng chính chủ Phất Bậy; fail-fast unless --allow-preset-fallback or --restore-haidang)
        voice_prof = dict(preset.get("voice") or {})
        vc_path = ep_dir / "audio" / "voice_config.json"
        vc_now = _load_voice_cfg(ep_dir) if vc_path.is_file() else {}
        target_mode = str(voice_prof.get("mode") or vc_now.get("mode") or "v3turbo")
        owner_gate = require_owner_voice(mode=target_mode, allow_preset_fallback=allow_preset_fallback)
        enforced_voice = str(voice_prof.get("enforce_voice_id") or OWNER_VOICE_ID).strip()
        if owner_gate["owner_voice_active"] and is_owner_voice_id(enforced_voice):
            enforced_voice = OWNER_VOICE_ID
        elif not owner_gate["owner_voice_active"]:
            enforced_voice = str(owner_gate["voice_id"])
        if not vc_path.is_file() or vc_now.get("voice_id") != enforced_voice or vc_now.get("provider") != "vieneu":
            _save_voice_cfg(ep_dir, {
                "provider": "vieneu",
                "mode": target_mode,
                "voice_id": enforced_voice,
                **({"expressive_version": vc_now["expressive_version"]} if vc_now.get("expressive_version") else {}),
            })

        missing_wav = any(not (ep_dir / "audio" / f"{sh['id']}.wav").is_file() for sh in timeline["shots"])
        if missing_wav or not voice_outputs_current(ep_dir, timeline):
            print("VOICE_SYNTHESIS VieNeu-TTS: generating real shot WAV files", flush=True)
            synthesize_episode(ep_dir, allow_preset_fallback=allow_preset_fallback)

    is_sliced_preview = bool(preview or (shot_ids and len(list(shot_ids)) > 0))
    timeline = lock_timeline_to_spoken_wav(ep_dir, timeline)
    timeline = _tighten_nc_shot_frames(ep_dir, timeline, write_lock=not is_sliced_preview)
    from engine.voice_edit_timeline import build_voice_edit_report
    voice_edit_report = build_voice_edit_report(ep_dir, timeline)
    for voice_shot in timeline["shots"]:
        voice_shot["word_timings"] = voice_edit_report["shots"][str(voice_shot["id"])]["word_timings"]
    if is_sliced_preview:
        timeline = _select_preview_shots(timeline, shot_ids=shot_ids)
        prev_lock_path = ep_dir / "reports" / "preview_timeline_lock.json"
        prev_lock_path.parent.mkdir(parents=True, exist_ok=True)
        prev_lock_path.write_text(
            json.dumps({
                "schema": "vebay.preview-timeline-lock.v1",
                "fps": int(timeline["fps"]),
                "locked_total_frames": int(timeline["total_frames"]),
                "shots": [
                    {
                        "shot_id": str(s["id"]),
                        "start_frame": int(s["start_frame"]),
                        "end_frame": int(s["end_frame"]),
                    }
                    for s in timeline["shots"]
                ],
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    timeline["preset"] = eff_preset_name
    timeline["preset_config"] = copy.deepcopy(preset)
    timeline["editorial_mode"] = eff_preset_name

    out_tag = eff_preset_name
    prof = str(profile or "D").strip().upper()
    if prof == "A":
        timeline["execution_profile"] = "A_STORYBOARD"
        timeline["width"], timeline["height"] = (1080, 1920)
        out_default = f"{ep_dir.name}_storyboard_{out_tag}.mp4"
    elif prof == "B":
        ratio = float(DELIVERY_FPS) / max(1, int(timeline["fps"]))
        timeline["execution_profile"] = "B_ANIMATIC"
        timeline["width"], timeline["height"] = (540, 960)
        timeline["fps"] = int(DELIVERY_FPS)
        if abs(ratio - 1.0) > 1e-4:
            cursor = 0
            for s in timeline["shots"]:
                s["start_frame"] = cursor
                s["end_frame"] = max(cursor + 2, round(int(s["end_frame"]) * ratio))
                cursor = s["end_frame"]
            timeline["total_frames"] = timeline["shots"][-1]["end_frame"]
            timeline = lock_timeline_to_spoken_wav(ep_dir, timeline)
            timeline = _tighten_nc_shot_frames(ep_dir, timeline, write_lock=not is_sliced_preview)
        out_default = f"{ep_dir.name}_540p{DELIVERY_FPS}_{out_tag}.mp4"
    elif prof == "C" or (preview and prof != "D"):
        timeline["execution_profile"] = "C_MOTION"
        timeline["width"], timeline["height"] = (720, 1280)
        out_default = f"{ep_dir.name}_preview_{out_tag}.mp4" if preview else f"{ep_dir.name}_720p60_{out_tag}.mp4"
    else:
        timeline["execution_profile"] = "D_PRODUCTION"
        timeline["width"], timeline["height"] = (1080, 1920)
        out_default = f"{ep_dir.name}_preview_1080p60_{out_tag}.mp4" if is_sliced_preview else f"{ep_dir.name}_{out_tag}.mp4"

    w, h = int(timeline["width"]), int(timeline["height"])
    fps = int(timeline["fps"])
    timeline["duration_s"] = round(float(timeline["total_frames"]) / fps, 4)
    if use_fenrir and prof == "D" and not is_sliced_preview and not 90 <= timeline["duration_s"] <= 150:
        raise ValueError(f"V6.4 final requires 90–150 seconds of measured timeline, got {timeline['duration_s']}s")

    ml_boundary = ((timeline.get("scene") or {}).get("map_layer") or {}).get("boundary_dataset")
    if (ep_dir / "map_data.json").is_file() and ml_boundary:
        audit_geographic_integrity(ep_dir, timeline)

    geo_audit_list = list(nc_spec.get("geo_audit_shots") or [])
    if geo_audit_list:
        sh_by_id = {str(s["id"]): s for s in timeline["shots"]}
        filtered_geo: list[dict[str, Any]] = []
        for g_item in geo_audit_list:
            sid_g = str(g_item.get("shot_id") or "")
            sh_match = sh_by_id.get(sid_g)
            if is_sliced_preview and sh_match is None:
                continue
            item_copy = dict(g_item)
            if sh_match is not None:
                s_sec = round(int(sh_match["start_frame"]) / float(max(1, fps)), 3)
                e_sec = round(int(sh_match["end_frame"]) / float(max(1, fps)), 3)
                m0, sec0 = int(s_sec // 60), int(round(s_sec % 60))
                m1, sec1 = int(e_sec // 60), int(round(e_sec % 60))
                item_copy["start_s"] = s_sec
                item_copy["end_s"] = e_sec
                item_copy["timestamp"] = f"{m0:02d}:{sec0:02d}–{m1:02d}:{sec1:02d}"
            filtered_geo.append(item_copy)
        if filtered_geo:
            audit_shot_geo_accuracy(
                filtered_geo,
                episode_id=ep_dir.name,
                ep_dir=ep_dir,
                write_report=True,
            )

    photo_specs = list(nc_spec.get("photos") or [])
    photo_records = resolve_episode_photos(ep_dir, photo_specs)
    loaded_photos: dict[str, Image.Image] = {}
    for pid, rec in photo_records.items():
        with Image.open(rec["abs_path"]) as im:
            loaded_photos[pid] = im.convert("RGB")

    # Reject / replace harsh white-background diagrams pasted onto satellite terrain
    photo_warnings: list[dict[str, Any]] = []
    nc_shots = copy.deepcopy(dict(nc_spec.get("shots") or {}))
    for sid, scfg in nc_shots.items():
        wcfg = scfg.get("widget")
        if not isinstance(wcfg, dict):
            continue
        pid = str(wcfg.get("photo_id") or "")
        if wcfg.get("type") in {"framed_photo_card", "polaroid_portrait_card", "side_photo_card"} and pid and pid not in loaded_photos:
            fb = wcfg.get("fallback_widget")
            if isinstance(fb, dict):
                scfg["widget"] = fb
                if scfg.get("canvas") == "blurred_photo_backdrop":
                    scfg["canvas"] = "dark_blueprint_grid"
            else:
                scfg.pop("widget", None)
                if scfg.get("canvas") == "blurred_photo_backdrop":
                    scfg["canvas"] = "dark_blueprint_grid"
            continue
        if wcfg.get("type") == "side_photo_card" and pid and pid in loaded_photos:
            c_style_w = canonical_photo_card_style(wcfg.get("card_style") or wcfg.get("template_style") or wcfg.get("callout_style"))
            if c_style_w not in {"baotn", "baonb", "pc_bao", "ls_hoso"}:
                diag_chk = detect_white_background_diagram(loaded_photos[pid])
                if diag_chk.get("is_white_diagram"):
                    wcfg["white_bg_diagram_detected"] = True
                    mo_list = list(((scfg.get("mapeffect_layers") or {}).get("moving_objects_3d")) or [])
                    glb_cand = next((m for m in mo_list if isinstance(m, dict) and str(m.get("asset_id") or "").strip()), None)
                    if glb_cand is not None:
                        wcfg["glb_preview_asset_id"] = str(glb_cand.get("asset_id") or "")
                        if glb_cand.get("model_path"):
                            wcfg["glb_preview_model_path"] = str(glb_cand.get("model_path"))
                        photo_warnings.append({
                            "shot_id": sid,
                            "photo_id": pid,
                            "code": "white_background_diagram_replaced_by_3d_glb",
                            "white_all_ratio": diag_chk["white_all_ratio"],
                            "white_border_ratio": diag_chk["white_border_ratio"],
                        })
                    else:
                        photo_warnings.append({
                            "shot_id": sid,
                            "photo_id": pid,
                            "code": "white_background_diagram_rejected",
                            "white_all_ratio": diag_chk["white_all_ratio"],
                            "white_border_ratio": diag_chk["white_border_ratio"],
                        })

    map_specs = copy.deepcopy(list(nc_spec.get("maps") or []))
    globe_specs = copy.deepcopy(list(nc_spec.get("globes") or []))
    if eff_preset_name == "vebay_signature":
        for spec in map_specs:
            spec.update(provider="esri_world", hillshade_strength=0.0)
    # Collect per-shot framing overrides so the 2.5D frustum planner covers off-center map_cx/map_cy shots
    map_cx_overrides: dict[str, set[float]] = {}
    map_cy_overrides: dict[str, set[float]] = {}
    for sh in timeline["shots"]:
        scfg_s = dict(nc_shots.get(str(sh["id"])) or {})
        c_low = str(scfg_s.get("canvas") or "").lower()
        if c_low in {"satellite_map", "dual_satellite_split"}:
            ov_s = dict(scfg_s.get("map_overrides") or {})
            for m_key in ("map_id", "secondary_map_id"):
                m_id_s = str(scfg_s.get(m_key) or "")
                if m_id_s:
                    def_cy = 0.60 if m_key == "secondary_map_id" else (0.39 if c_low == "dual_satellite_split" else 0.50)
                    map_cx_overrides.setdefault(m_id_s, {0.50}).add(float(ov_s.get("map_cx", 0.50)))
                    map_cy_overrides.setdefault(m_id_s, {def_cy}).add(float(ov_s.get("map_cy", def_cy)))
                    if isinstance(scfg_s.get("widget"), dict) and c_low == "satellite_map":
                        map_cx_overrides[m_id_s].update((0.34, 0.66))
                        map_cy_overrides[m_id_s].add(0.40)
    for ms in map_specs:
        mid_s = str(ms.get("id") or "")
        if mid_s in map_cx_overrides:
            ms["cx_range"] = sorted(map_cx_overrides[mid_s])
        if mid_s in map_cy_overrides:
            ms["cy_range"] = sorted(map_cy_overrides[mid_s])

    # Provision native Esri detail patches for standalone and hybrid globes.
    globe_by_id_pre = {str(g.get("id")): g for g in globe_specs}
    existing_map_ids = {str(m.get("id")) for m in map_specs}
    for sh in timeline["shots"]:
        scfg_s = dict(nc_shots.get(str(sh["id"])) or {})
        canvas_s = str(scfg_s.get("canvas") or "").lower()
        g_id_s = str(scfg_s.get("globe_id") or scfg_s.get("hybrid_globe_id") or "")
        if canvas_s != "globe_3d" and not g_id_s:
            continue
        if not g_id_s:
            g_id_s = str(scfg_s.get("map_id") or "")
        g_base = globe_by_id_pre.get(g_id_s)
        if not g_base:
            continue
        g_eff = {**g_base, **dict(scfg_s.get("globe_overrides") or {}), **dict(scfg_s.get("map_overrides") or {})}
        if g_eff.get("detail_map_id") or any(str(d).startswith("globe_det_") for d in (g_eff.get("detail_map_ids") or [])):
            continue
        det_id = f"globe_det_{g_id_s}"
        if det_id not in existing_map_ids:
            r_min = min(float(g_eff.get("range_km", 4200.0)), float(g_eff.get("end_range_km", g_eff.get("range_km", 4200.0))))
            z_det = max(5, min(12, int(math.ceil(math.log2(265000.0 / max(150.0, r_min))))))
            map_specs.append({
                "id": det_id,
                "center": g_eff.get("center") or [106.7, 10.78],
                "end_center": g_eff.get("end_center") or g_eff.get("center") or [106.7, 10.78],
                "zoom": float(z_det) + 0.35,
                "end_zoom": float(z_det) + 0.35,
                "provider": "esri_world",
                "camera_duration": float(g_eff.get("camera_duration", 0.56)),
                "_single_lod_cap": 196,
            })
            existing_map_ids.add(det_id)
        prev_dets = [str(d) for d in (g_base.get("detail_map_ids") or []) if str(d) != det_id]
        g_base["detail_map_ids"] = [det_id, *prev_dets]

    osm_queries = list(nc_spec.get("osm_queries") or [])
    mosaic_meta, osm_polygons = prepare_episode_maps(
        ep_dir,
        hydrate_map_or_globe_trajectories(map_specs),
        osm_queries,
        render_size=(w, h),
    )
    from engine.render_resources import LazyMosaics, render_worker_budget
    loaded_mosaics = LazyMosaics(mosaic_meta)

    chapters = [str(c) for c in (nc_spec.get("chapters") or [])][:4]
    sfx_cfg_pre = dict(preset.get("sfx") or {})
    sfx_vol_pre = float(sfx_cfg_pre.get("volume", 0.32))
    sfx_events = _collect_sfx_events(timeline, nc_shots, ep_cfg=ep_cfg, sfx_base_vol=sfx_vol_pre)
    all_cues = sorted({e["cue"] for e in sfx_events})
    if all_cues:
        materialize_episode_sfx(ep_dir, all_cues, ROOT)
    timeline.setdefault("audio", {})["sfx_events"] = sfx_events

    visual_events: list[dict[str, Any]] = []
    for idx, sh in enumerate(timeline["shots"]):
        sid = str(sh["id"])
        scfg = dict(nc_shots.get(sid) or {})
        t_s0 = float(sh["start_frame"]) / fps
        t_s1 = float(sh["end_frame"]) / fps
        shot_dur = max(0.5, t_s1 - t_s0)

        # V23.1 / V23.6.2 Voice-Driven Body-Shot Phase A (Location) -> B (Development) -> C (Result)
        if shot_dur > 1.2:
            measured_words = sh.get("word_timings") or voice_edit_report["shots"].get(sid, {}).get("word_timings") or []
            if shot_dur > 2.8 and not measured_words:
                raise RuntimeError(f"{sid}: missing measured WAV word_timings")
            from engine.entity_3d.visual_context import build_voice_driven_beat_schedule

            me_map_b = scfg.get("mapeffect_layers")
            scheduled_me = build_voice_driven_beat_schedule(
                measured_words,
                t_s0,
                shot_dur,
                me_map_b if isinstance(me_map_b, dict) else {},
                scfg.get("widget") if isinstance(scfg.get("widget"), dict) else None,
                max_dead_gap_s=2.5,
            )
            accent_start = float(scheduled_me["accent_frac"])
            settle_start = float(scheduled_me["result_frac"])
            kw_beat_delay = accent_start
            w_mut = copy.deepcopy(dict(scfg.get("widget") or {}))
            if idx >= 1 and w_mut and "delay" not in w_mut:
                if isinstance(w_mut.get("show_window"), (list, tuple)) and len(w_mut["show_window"]) >= 2:
                    win0, win1 = float(w_mut["show_window"][0]), float(w_mut["show_window"][1])
                    w_delay = min(0.14, max(0.06, win0))
                    w_mut["delay"] = w_delay
                    w_mut["show_window"] = [w_delay, max(win1, min(0.78, max(0.68, w_delay + 0.56)))]
                else:
                    w_mut["delay"] = accent_start
                scfg["widget"] = w_mut
            if isinstance(me_map_b, dict):
                me_mut = copy.deepcopy(scheduled_me)
                for beat_k in ("callout", "chart", "template_popup"):
                    if isinstance(me_mut.get(beat_k), dict) and not me_mut[beat_k].get("_delay_locked"):
                        me_mut[beat_k]["delay"] = kw_beat_delay
                scfg["mapeffect_layers"] = me_mut
            sh["voice_beat_events"] = list(scheduled_me.get("visual_beat_events") or [])
            # A photo/card is the single supporting focal element. Coexisting
            # templates/callouts previously created three competing subjects.
            if scfg.get("widget") and isinstance(scfg.get("mapeffect_layers"), dict):
                for extra_card in ("callout", "chart", "template_popup", "historical_stamp", "media_card"):
                    scfg["mapeffect_layers"].pop(extra_card, None)
            for ov_key in ("map_overrides", "globe_overrides"):
                ov = scfg.get(ov_key)
                if isinstance(ov, dict) and isinstance(ov.get("inset_map"), dict) and "delay" not in ov["inset_map"]:
                    ov_copy = copy.deepcopy(ov)
                    ov_copy["inset_map"]["delay"] = accent_start
                    scfg[ov_key] = ov_copy
            nc_shots[sid] = scfg
            t_acc = t_s0 + shot_dur * accent_start
            t_set = t_s0 + shot_dur * settle_start
            wtype_bd = str((scfg.get("widget") or {}).get("type") or "map_inset")
            sh["body_director"] = {
                "body_director_version": "v23_6_2_voice_led",
                "beat_cadence_fps": 60,
                "max_dead_gap_s": float(scheduled_me.get("max_dead_gap_s", 0.0)),
                "phases": [
                    {
                        "role": "setup",
                        "start_s": round(t_s0, 3),
                        "end_s": round(t_acc, 3),
                        "semantic_anchor": str(sh.get("voice") or "")[:96],
                        "primary_focal": str(scfg.get("canvas") or "satellite_map"),
                        "secondary_focal": str((scfg.get("header") or {}).get("pill") or ""),
                        "camera_intent": "phase_a_ease_and_settle",
                        "entity_action": "reveal_geography_and_route",
                        "text_cue": str((scfg.get("header") or {}).get("headline") or ""),
                        "sfx_cue": str((sh.get("sfx") or [""])[0]),
                    },
                    {
                        "role": "accent",
                        "start_s": round(t_acc, 3),
                        "end_s": round(t_set, 3),
                        "semantic_anchor": str((scfg.get("header") or {}).get("headline") or wtype_bd),
                        "primary_focal": wtype_bd,
                        "secondary_focal": str(scfg.get("canvas") or "satellite_map"),
                        "camera_intent": "lock_focal_dim_background_pins",
                        "entity_action": "accent_reveal_and_secondary_beat",
                        "text_cue": str(((scfg.get("widget") or {}).get("title") or (scfg.get("widget") or {}).get("quote_lead") or "")),
                        "sfx_cue": str((sh.get("sfx") or ["", ""])[1] if len(sh.get("sfx") or []) > 1 else ""),
                    },
                    {
                        "role": "settle",
                        "start_s": round(t_set, 3),
                        "end_s": round(t_s1, 3),
                        "semantic_anchor": "reader_hold",
                        "primary_focal": wtype_bd,
                        "secondary_focal": str(scfg.get("disclaimer") or ""),
                        "camera_intent": "calm_static_hold",
                        "entity_action": "settle_for_reading",
                        "text_cue": "",
                        "sfx_cue": "",
                    },
                ],
            }

        sh["nc_shot"] = scfg
        canvas_key = str(scfg.get("canvas") or "dark_blueprint_grid").lower()
        wtype_mode = str((scfg.get("widget") or {}).get("type") or "").strip().lower()
        if wtype_mode in {"side_photo_card", "framed_photo_card", "polaroid_portrait_card", "stacked_photo_cards"}:
            vmode = "documentary_photo_card"
        elif wtype_mode == "science_mechanism_card":
            vmode = "science_mechanism"
        elif wtype_mode in {
            "split_flap_counters", "comparison_bar_card", "staggered_checklist",
            "horizontal_node_timeline", "dual_liquid_cups", "icon_matrix_grid", "numbered_option_card",
        }:
            vmode = "data_infographic"
        else:
            vmode = {
                "satellite_map": "satellite_map",
                "globe_3d": "globe_3d",
                "warm_cream_paper": "editorial_paper",
                "blurred_photo_backdrop": "documentary_photo",
                "dark_blueprint_grid": "infographic_stage",
            }.get(canvas_key, "infographic_stage")
        sh["visual_mode"] = vmode
        sh["scene_type"] = "map_studio_stage" if canvas_key in {"satellite_map", "dual_satellite_split", "globe_3d"} else vmode
        w_pid = str((scfg.get("widget") or {}).get("photo_id") or scfg.get("backdrop_photo_id") or "")
        if w_pid and w_pid in photo_records:
            prec = photo_records[w_pid]
            sh["asset_url"] = prec.get("source_url", "")
            sh["asset_license"] = prec.get("license", "CC BY-SA 4.0")
            sh["asset_credit"] = prec.get("credit", "")
        if scfg.get("transition_in"):
            jc_sec = 0.06 if eff_preset_name == "vebay_signature" else 0.12
            sh["transition_in"] = dict(scfg["transition_in"], audio_cut="j_cut", j_cut_sec=jc_sec)
        t_mid = ((int(sh["start_frame"]) + int(sh["end_frame"])) * 0.5) / fps
        visual_events.append({
            "shot_id": sid,
            "at_seconds": round(float(sh["start_frame"]) / fps, 3),
            "kind": f"nc:{scfg.get('canvas', 'blueprint')}",
            "widget": str((scfg.get("widget") or {}).get("type") or "none"),
        })
        if (scfg.get("widget") or {}).get("type"):
            visual_events.append({"shot_id": sid, "at_seconds": round(t_mid, 3), "kind": "nc:widget_beat"})
        for beat_ev in sh.get("voice_beat_events") or []:
            visual_events.append({
                "shot_id": sid,
                "at_seconds": float(beat_ev["at_seconds"]),
                "kind": str(beat_ev.get("kind") or "nc:voice_beat"),
                "role": str(beat_ev.get("role") or ""),
                "anchor_word": str(beat_ev.get("anchor_word") or ""),
                "fps": int(beat_ev.get("fps", 60)),
            })

    map_specs_by_id = {str(m.get("id")): m for m in map_specs}
    globe_specs_by_id = {str(g.get("id")): g for g in globe_specs}
    camera_telemetry: list[dict[str, Any]] = []
    for sh in timeline["shots"]:
        sid = str(sh["id"])
        scfg = dict(nc_shots.get(sid) or {})
        c_mode = str(scfg.get("canvas") or "dark_blueprint_grid").lower()
        if c_mode == "globe_3d":
            g_id = str(scfg.get("globe_id") or scfg.get("map_id") or "")
            g_cfg = {**dict(globe_specs_by_id.get(g_id) or {}), **dict(scfg.get("globe_overrides") or {}), **dict(scfg.get("map_overrides") or {})}
            det_floor = 450.0 if (g_cfg.get("detail_map_ids") or g_cfg.get("detail_map_id")) else 3800.0
            camera_telemetry.append({
                "shot_id": sid,
                "canvas": "globe_3d",
                "projection": g_cfg.get("projection", "perspective"),
                "center": g_cfg.get("center"),
                "end_center": g_cfg.get("end_center"),
                "range_km": max(float(g_cfg.get("min_sharp_range_km", det_floor)), float(g_cfg.get("range_km", 4200.0))),
                "end_range_km": max(float(g_cfg.get("min_sharp_range_km", det_floor)), float(g_cfg.get("end_range_km", g_cfg.get("range_km", 4200.0)))),
                "pitch_deg": g_cfg.get("pitch_deg"),
                "heading_deg": g_cfg.get("heading_deg", 0.0),
                "inset_map": bool(isinstance(g_cfg.get("inset_map"), dict)),
            })
        elif c_mode in {"satellite_map", "dual_satellite_split"}:
            m_id = str(scfg.get("map_id") or "")
            m_cfg = {**dict(map_specs_by_id.get(m_id) or {}), **dict(scfg.get("map_overrides") or {})}
            camera_telemetry.append({
                "shot_id": sid,
                "canvas": c_mode,
                "projection": "perspective_2_5d" if (float(m_cfg.get("tilt_deg", 0.0)) > 0.05 or abs(float(m_cfg.get("bearing_deg", 0.0))) > 0.05) else "top_down",
                "provider": str(m_cfg.get("provider") or ""),
                "camera_rule": str(sh.get("camera_rule") or ""),
                "zoom_mode": str(sh.get("zoom_mode") or ""),
                "transition_in": (scfg.get("transition_in") or {}).get("kind") if isinstance(scfg.get("transition_in"), dict) else "hard_cut",
                "center": m_cfg.get("center"),
                "end_center": m_cfg.get("end_center"),
                "zoom": m_cfg.get("zoom"),
                "end_zoom": m_cfg.get("end_zoom"),
                "bearing_deg": m_cfg.get("bearing_deg", 0.0),
                "end_bearing_deg": m_cfg.get("end_bearing_deg", m_cfg.get("bearing_deg", 0.0)),
                "tilt_deg": m_cfg.get("tilt_deg", 0.0),
                "end_tilt_deg": m_cfg.get("end_tilt_deg", m_cfg.get("tilt_deg", 0.0)),
                "inset_map": bool(isinstance(m_cfg.get("inset_map"), dict)),
            })
        else:
            camera_telemetry.append({"shot_id": sid, "canvas": c_mode, "projection": "editorial_canvas"})

    active_map_ids = {
        str((nc_shots.get(str(sh["id"])) or {}).get(m_key) or "")
        for sh in timeline["shots"]
        for m_key in ("map_id", "secondary_map_id")
        if str((nc_shots.get(str(sh["id"])) or {}).get("canvas") or "").lower() in {"satellite_map", "dual_satellite_split"}
    } - {""}
    for active_mid in sorted(active_map_ids):
        rec_m = mosaic_meta.get(active_mid) or {}
        ratio_m = float(rec_m.get("min_texel_to_pixel_ratio", 1.0))
        if ratio_m < 0.98:
            raise RuntimeError(
                f"Full-HD sharpness invariant failed for map '{active_mid}': "
                f"min_texel_to_pixel_ratio={ratio_m:.3f} < 0.98"
            )
    sharpness_audit = {
        "full_hd_sharpness_lock": True,
        "maps": {
            mid_k: {
                "zoom_tiers": mrec.get("zoom_tiers", [mrec.get("zoom")]),
                "min_texel_to_pixel_ratio": mrec.get("min_texel_to_pixel_ratio"),
                "subsampling": mrec.get("subsampling", "4:4:4"),
                "plan_size": mrec.get("plan_size"),
            }
            for mid_k, mrec in mosaic_meta.items()
            if "__lod" not in str(mid_k) and not str(mid_k).startswith("globe_det_")
        },
        "globes": {
            str(g.get("id")): {
                "trilinear_mipmaps": 4,
                "limb_aa": True,
                "detail_map_ids": list(g.get("detail_map_ids") or []),
            }
            for g in globe_specs
        },
    }

    voice_prov = {"voice_source": "gemini_tts", "owner_voice_active": False,
                  "voice_profile": "Fenrir", "phonetic_engine": "Gemini vi-VN", "ref_sha256": ""} if use_fenrir else owner_voice_audit_fields(
        voice_source="owner_cloned_voice" if owner_gate["owner_voice_active"] else "licensed_preset",
        owner_sha=str(owner_gate.get("ref_sha256") or ""),
    )
    tl_out = ep_dir / ("episode_timeline_preview.json" if preview else "episode_timeline.json")
    tl_out.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    (ep_dir / "reports").mkdir(parents=True, exist_ok=True)
    nc_rep = {
        "schema": "vebay.editor-nhieuchuyen.v1",
        "preset": eff_preset_name,
        "episode_id": ep_dir.name,
        "resolution": [w, h],
        "fps": fps,
        "total_frames": timeline["total_frames"],
        "voice_provenance": voice_prov,
        "owner_voice_active": bool(voice_prov["owner_voice_active"]),
        "voice_profile": voice_prov["voice_profile"],
        "phonetic_engine": voice_prov["phonetic_engine"],
        "ref_sha256": voice_prov["ref_sha256"],
        "chapters": chapters,
        "photos": {k: {fk: fv for fk, fv in v.items() if fk != "abs_path"} for k, v in photo_records.items()},
        "maps": {k: {mk: mv for mk, mv in v.items() if mk != "abs_path"} for k, v in mosaic_meta.items()},
        **({"globe_imagery": {
            "provider": "esri_world", "source_url": TILE_PROVIDERS["esri_world"]["source_url"],
            "source_zoom": 5, "texture_size": [8192, 4096], "mip_levels": 4,
        }} if globe_specs else {}),
        "osm_polygons": sorted(osm_polygons.keys()),
        "sharpness_audit": sharpness_audit,
        "camera_telemetry": camera_telemetry,
        "visual_events": visual_events,
        "photo_warnings": photo_warnings,
    }
    (ep_dir / "reports" / "nc_render_report.json").write_text(
        json.dumps(nc_rep, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_voice_audit_report(
        ep_dir,
        preset=eff_preset_name,
        extra={"resolution": [w, h], "fps": fps, "total_frames": timeline["total_frames"]},
    )

    def _apply_smart_hero_framing(cfg: dict[str, Any], cx_key: str, cy_key: str, occ_box: tuple[int, int, int, int] | None) -> None:
        if occ_box is None:
            return
        ox0, oy0, ox1, oy1 = occ_box
        ow = ox1 - ox0
        if ow < w * 0.58 and ox0 > w * 0.42:
            cfg.setdefault(cx_key, 0.34)
        elif ow < w * 0.58 and ox1 < w * 0.58:
            cfg.setdefault(cx_key, 0.66)
        if oy0 > h * 0.46:
            cfg.setdefault(cy_key, 0.40)

    def _render_raw_shot_frame(sh: dict[str, Any], frame_idx: int, *, include_l7_text: bool = True) -> Image.Image:
        sid = str(sh["id"])
        scfg = dict(nc_shots.get(sid) or {})
        s0, s1 = int(sh["start_frame"]), int(sh["end_frame"])
        t_shot = max(0.0, min(1.0, (frame_idx - s0) / max(1, (s1 - s0) - 1)))
        canvas_mode = str(scfg.get("canvas") or "dark_blueprint_grid").lower()
        pin_coords: dict[str, tuple[float, float]] = {}
        live_cam_state: dict[str, Any] | None = None

        chap_idx = int(scfg.get("chapter_index", -1))
        header = dict(scfg.get("header") or {})
        widget = dict(scfg.get("widget") or {})
        est_header_top = _safe_rect((w, h))[1] + (round(h * 0.068) if (chapters and chap_idx >= 0) else round(h * 0.006))
        est_content_top = est_header_top + (round(h * 0.145) if header else round(h * 0.015))
        occlude_box = compute_widget_bounds((w, h), widget, est_content_top) if widget else None
        if occlude_box is None:
            me_occ = scfg.get("mapeffect_layers") if isinstance(scfg.get("mapeffect_layers"), dict) else {}
            if isinstance(me_occ.get("chart"), dict):
                ch_d = me_occ["chart"]
                cx_n, cy_n = float(ch_d.get("x", 0.42)), float(ch_d.get("y", 0.42))
                cw_n, ch_n = float(ch_d.get("width", 0.41)), float(ch_d.get("height", 0.24))
                occlude_box = (round(w * cx_n), round(h * cy_n), round(w * (cx_n + cw_n)), round(h * (cy_n + ch_n)))
                occlude_alpha = _smoothstep((t_shot - float(ch_d.get("delay", 0.08))) / 0.18)
            elif isinstance(me_occ.get("callout"), dict):
                co_d = me_occ["callout"]
                lx_n = float(co_d.get("lens_x", 0.63))
                ly_n = float(co_d.get("lens_y", 0.48))
                lr_n = float(co_d.get("radius_ratio", 0.14))
                occlude_box = (round(w * (lx_n - lr_n)), round(h * (ly_n - lr_n * 0.6)), round(w * (lx_n + lr_n)), round(h * (ly_n + lr_n * 0.85)))
                occlude_alpha = _smoothstep((t_shot - float(co_d.get("delay", 0.08))) / 0.16)
            else:
                for ov_key in ("map_overrides", "globe_overrides"):
                    im_cfg = (scfg.get(ov_key) or {}).get("inset_map")
                    if isinstance(im_cfg, dict) and isinstance(im_cfg.get("box"), (list, tuple)) and len(im_cfg["box"]) >= 4:
                        bx, by, bw_n, bh_n = [float(v) for v in im_cfg["box"][:4]]
                        occlude_box = (round(w * bx), round(h * by), round(w * (bx + bw_n)), round(h * (by + bh_n)))
                        im_delay = float(im_cfg.get("delay", 0.06))
                        occlude_alpha = _smoothstep((t_shot - im_delay) / 0.14)
                        break
                else:
                    occlude_alpha = 0.0
        else:
            w_delay = float(widget.get("delay", 0.04))
            occlude_alpha = _smoothstep((t_shot - w_delay) / 0.14)
            win = widget.get("show_window")
            if isinstance(win, (list, tuple)) and len(win) >= 2 and bool(widget.get("retract_to_map", True)):
                w0, w1 = float(win[0]), float(win[1])
                if t_shot < w0:
                    occlude_alpha = 0.0
                else:
                    occlude_alpha = _smoothstep((t_shot - w0) / 0.14) * (1.0 - _smoothstep((t_shot - w1) / 0.13))

        def _hydrate_cfg_traj(cfg: dict[str, Any]) -> None:
            cp = cfg.get("cam_v23_4")
            if isinstance(cp, dict) and cp.get("camera_mode"):
                cfg["trajectory_fn"] = make_trajectory_fn(cp)

        safe_l_px, safe_t_px, safe_r_px, _ = _safe_rect((w, h))
        tact_avoid: list[tuple[int, int, int, int]] = [(safe_l_px, est_header_top, safe_r_px, est_content_top)]
        if occlude_box is not None:
            tact_avoid.append(occlude_box)
        tactical_ov = scfg.get("tactical_overlays")
        live_bar = tactical_ov.get("live_timeline_bar") if isinstance(tactical_ov, dict) else None
        shot_dur_val = float(scfg.get("shot_dur_s") or 5.0)
        if isinstance(live_bar, dict):
            bar_h_est = max(24, round(h * 0.028))
            tact_avoid.append((safe_l_px, safe_t_px, safe_r_px, safe_t_px + bar_h_est + 8))

        if canvas_mode == "satellite_map":
            m_id = str(scfg.get("map_id") or next(iter(loaded_mosaics), ""))
            hg_id = str(scfg.get("hybrid_globe_id") or "")
            if m_id and m_id in loaded_mosaics:
                m_cfg = dict(map_specs_by_id.get(m_id) or {})
                if isinstance(scfg.get("mapeffect_layers"), dict):
                    m_cfg["mapeffect_layers"] = dict(scfg["mapeffect_layers"])
                if scfg.get("map_overrides"):
                    m_cfg.update(scfg["map_overrides"])
                m_cfg.setdefault("pin_top_min_y", est_content_top + round(h * 0.014))
                m_cfg["shot_dur_s"] = shot_dur_val
                if isinstance(tactical_ov, dict) and tactical_ov:
                    m_cfg["tactical_overlays"] = tactical_ov
                    m_cfg["tactical_avoid_boxes"] = tact_avoid
                _apply_smart_hero_framing(m_cfg, "map_cx", "map_cy", occlude_box)
                _hydrate_cfg_traj(m_cfg)

                traj_fn = m_cfg.get("trajectory_fn")
                if callable(traj_fn) and hg_id and hg_id in globe_specs_by_id:
                    cur_zoom_v = float(traj_fn(t_shot)[2])
                    if cur_zoom_v < 5.95:
                        g_cfg = dict(globe_specs_by_id.get(hg_id) or {})
                        if isinstance(scfg.get("mapeffect_layers"), dict):
                            g_cfg["mapeffect_layers"] = dict(scfg["mapeffect_layers"])
                        if scfg.get("globe_overrides"):
                            g_cfg.update(scfg["globe_overrides"])
                        g_cfg.setdefault("pin_top_min_y", est_content_top + round(h * 0.014))
                        g_cfg["shot_dur_s"] = shot_dur_val
                        if cur_zoom_v >= 5.65:
                            # Terrain owns the annotations during the registered handoff.
                            g_cfg["pins"] = []
                            g_cfg["suppress_sovereign_labels"] = True
                            g_cfg["tactical_overlays"] = {}
                            g_cfg["mapeffect_layers"] = {}
                        elif isinstance(tactical_ov, dict) and tactical_ov:
                            g_cfg["tactical_overlays"] = tactical_ov
                            g_cfg["tactical_avoid_boxes"] = tact_avoid
                        _apply_smart_hero_framing(g_cfg, "globe_cx", "globe_cy", occlude_box)
                        g_cfg["match_terrain_camera"] = True
                        g_cfg["globe_cx"] = m_cfg.get("map_cx", 0.5)
                        g_cfg["globe_cy"] = m_cfg.get("map_cy", 0.5)
                        _hydrate_cfg_traj(g_cfg)
                        globe_im = render_globe_3d_frame(
                            (w, h), osm_polygons, g_cfg, t_shot,
                            loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                            occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                        )
                        if cur_zoom_v < 5.65:
                            canvas = globe_im
                            live_cam_state = g_cfg.get("_live_camera_state")
                        else:
                            sat_im = render_satellite_map_frame(
                                (w, h), loaded_mosaics[m_id], mosaic_meta[m_id], osm_polygons, m_cfg, t_shot,
                                loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                                occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                            )
                            handoff_progress = (cur_zoom_v - 5.65) / 0.30
                            canvas = globe_to_map_handoff(globe_im, sat_im, g_cfg["_live_camera_state"],
                                                          m_cfg["_live_camera_state"], handoff_progress)
                            live_cam_state = m_cfg.get("_live_camera_state") or g_cfg.get("_live_camera_state")
                    else:
                        canvas = render_satellite_map_frame(
                            (w, h), loaded_mosaics[m_id], mosaic_meta[m_id], osm_polygons, m_cfg, t_shot,
                            loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                            occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                        )
                        live_cam_state = m_cfg.get("_live_camera_state")
                else:
                    canvas = render_satellite_map_frame(
                        (w, h), loaded_mosaics[m_id], mosaic_meta[m_id], osm_polygons, m_cfg, t_shot,
                        loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                        occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                    )
                    live_cam_state = m_cfg.get("_live_camera_state")
                dark_canvas = True
            else:
                canvas = render_canvas_backdrop((w, h), "dark_blueprint_grid", t_shot=t_shot)
                dark_canvas = True
        elif canvas_mode == "dual_satellite_split":
            m_top_id = str(scfg.get("map_id") or "")
            m_bot_id = str(scfg.get("secondary_map_id") or "")
            if m_top_id in loaded_mosaics and m_bot_id in loaded_mosaics:
                split_y = round(h * 0.50)
                top_cfg = dict(map_specs_by_id.get(m_top_id) or {})
                bot_cfg = dict(map_specs_by_id.get(m_bot_id) or {})
                if isinstance(scfg.get("mapeffect_layers"), dict):
                    top_cfg["mapeffect_layers"] = dict(scfg["mapeffect_layers"])
                    bot_cfg["mapeffect_layers"] = dict(scfg["mapeffect_layers"])
                top_cfg.setdefault("pin_top_min_y", est_content_top + round(h * 0.010))
                bot_cfg.setdefault("pin_top_min_y", split_y + round(h * 0.012))
                _hydrate_cfg_traj(top_cfg)
                _hydrate_cfg_traj(bot_cfg)
                top_im = render_satellite_map_frame(
                    (w, h), loaded_mosaics[m_top_id], mosaic_meta[m_top_id], osm_polygons, top_cfg, t_shot,
                    loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                    occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                ).convert("RGBA")
                bot_im = render_satellite_map_frame(
                    (w, h), loaded_mosaics[m_bot_id], mosaic_meta[m_bot_id], osm_polygons, bot_cfg, t_shot,
                    loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                    occlude_box=occlude_box, occlude_alpha=occlude_alpha,
                ).convert("RGBA")
                canvas = Image.new("RGBA", (w, h), (8, 12, 20, 255))
                canvas.paste(top_im.crop((0, 0, w, split_y)), (0, 0))
                canvas.paste(bot_im.crop((0, split_y, w, h)), (0, split_y))
                div_draw = ImageDraw.Draw(canvas, "RGBA")
                div_w = max(4, round(h * 0.0028))
                div_draw.rectangle((0, split_y - div_w - 3, w, split_y + div_w + 3), fill=(6, 10, 18, 170))
                div_draw.rectangle((0, split_y - div_w // 2, w, split_y + max(2, div_w // 2)), fill=(250, 204, 21, 245))
                div_draw.line([(0, split_y + 1), (w, split_y + 1)], fill=(56, 189, 248, 220), width=max(2, div_w // 2))
                dark_canvas = True
            else:
                canvas = render_canvas_backdrop((w, h), "dark_blueprint_grid", t_shot=t_shot)
                dark_canvas = True
        elif canvas_mode == "globe_3d":
            g_id = str(scfg.get("globe_id") or scfg.get("map_id") or "")
            g_cfg = dict(globe_specs_by_id.get(g_id) or {})
            if isinstance(scfg.get("mapeffect_layers"), dict):
                g_cfg["mapeffect_layers"] = dict(scfg["mapeffect_layers"])
            if scfg.get("globe_overrides"):
                g_cfg.update(scfg["globe_overrides"])
            if scfg.get("map_overrides"):
                g_cfg.update(scfg["map_overrides"])
            g_cfg.setdefault("pin_top_min_y", est_content_top + round(h * 0.014))
            g_cfg["shot_dur_s"] = shot_dur_val
            if isinstance(tactical_ov, dict) and tactical_ov:
                g_cfg["tactical_overlays"] = tactical_ov
                g_cfg["tactical_avoid_boxes"] = tact_avoid
            _apply_smart_hero_framing(g_cfg, "globe_cx", "globe_cy", occlude_box)
            _hydrate_cfg_traj(g_cfg)
            canvas = render_globe_3d_frame(
                (w, h), osm_polygons, g_cfg, t_shot,
                loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_meta, out_pin_coords=pin_coords,
                occlude_box=occlude_box, occlude_alpha=occlude_alpha,
            )
            live_cam_state = g_cfg.get("_live_camera_state")
            dark_canvas = True
        else:
            b_pid = str(scfg.get("backdrop_photo_id") or "")
            bg_photo = loaded_photos.get(b_pid) if b_pid else None
            canvas = render_canvas_backdrop(
                (w, h),
                canvas_mode,
                photo_img=bg_photo.copy() if bg_photo is not None else None,
                t_shot=t_shot,
                brightness=float(scfg.get("backdrop_brightness", 0.28)),
                blur_radius=float(scfg.get("backdrop_blur", 20.0)),
            )
            dark_canvas = canvas_mode != "warm_cream_paper"

        if include_l7_text and chapters and chap_idx >= 0:
            header_top = draw_chapter_breadcrumb(canvas, chapters, active_index=chap_idx, t_shot=t_shot)
        else:
            header_top = _safe_rect((w, h))[1] + round(h * 0.006)
        if include_l7_text and isinstance(live_bar, dict):
            header_top = draw_live_timeline_bar(canvas, live_bar, t_shot, (w, h))

        content_top = header_top + (round(h * 0.145) if header else round(h * 0.015))
        if include_l7_text and header:
            me_sc = scfg.get("mapeffect_layers") if isinstance(scfg.get("mapeffect_layers"), dict) else {}
            if me_sc.get("intro_preset"):
                from .mapeffect_engine import render_intro_overlay
                render_intro_overlay(canvas, (w, h), me_sc["intro_preset"], t_shot, shot_dur_s=shot_dur_val)
            if me_sc.get("active_motion_fx"):
                from .mapeffect_engine import render_active_motion_fx
                render_active_motion_fx(canvas, (w, h), me_sc["active_motion_fx"], t_shot)
            if me_sc.get("map_texts"):
                from .mapeffect_engine import render_map_text_layer
                render_map_text_layer(canvas, list(me_sc["map_texts"]), t_shot, shot_dur_s=shot_dur_val)
            if me_sc.get("text_fx"):
                from .mapeffect_engine import render_kinetic_text_fx
                content_top = render_kinetic_text_fx(canvas, header, top_y=header_top, t_shot=t_shot, preset=str(me_sc["text_fx"]), dark_canvas=dark_canvas)
            else:
                content_top = draw_section_header(canvas, header, top_y=header_top, t_shot=t_shot, dark_canvas=dark_canvas)

        if widget:
            anchor_key = str(widget.get("anchor_pin") or "").strip()
            if anchor_key and anchor_key in pin_coords and not widget.get("anchor_xy"):
                widget["anchor_xy"] = pin_coords[anchor_key]
            elif (
                widget.get("anchor_lon") is not None
                and widget.get("anchor_lat") is not None
                and isinstance(live_cam_state, dict)
                and not widget.get("anchor_xy")
            ):
                widget["anchor_xy"] = project_lonlat_to_frame(
                    float(widget["anchor_lon"]),
                    float(widget["anchor_lat"]),
                    live_cam_state,
                )
            render_widget(
                canvas, widget, content_top=content_top, t_shot=t_shot,
                photos=loaded_photos, dark_canvas=dark_canvas,
            )
            me_sc_w = scfg.get("mapeffect_layers") if isinstance(scfg.get("mapeffect_layers"), dict) else {}
            co_w = me_sc_w.get("callout") if isinstance(me_sc_w.get("callout"), dict) else None
            if co_w and bool(co_w.get("coexist_with_photo_card")):
                from .mapeffect_engine import render_callout_layer
                co_lp = ((lambda ln, lt, _st=live_cam_state: project_lonlat_to_frame(ln, lt, _st)) if isinstance(live_cam_state, dict) else None)
                render_callout_layer(canvas, dict(co_w), project_fn=co_lp, content_top=content_top, t_shot=t_shot, photos=loaded_photos)
            tp_w = me_sc_w.get("template_popup") if isinstance(me_sc_w.get("template_popup"), dict) else None
            if include_l7_text and tp_w and bool(tp_w.get("coexist_with_photo_card")):
                from .mapeffect_engine import render_template_popup_layer
                render_template_popup_layer(
                    canvas,
                    {**dict(tp_w), "is_first_shot": bool((header or {}).get("is_first_shot", False)), "is_last_shot": bool((header or {}).get("is_last_shot", False)), "shot_dur_s": shot_dur_val},
                    content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_val,
                )
            hs_w = me_sc_w.get("historical_stamp") if isinstance(me_sc_w.get("historical_stamp"), dict) else None
            if include_l7_text and hs_w:
                from .mapeffect_engine import render_historical_stamp_template
                render_historical_stamp_template(
                    canvas,
                    {**dict(hs_w), "anchor_side": "left", "is_first_shot": bool((header or {}).get("is_first_shot", False)), "is_last_shot": bool((header or {}).get("is_last_shot", False)), "shot_dur_s": shot_dur_val},
                    content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_val,
                )
        else:
            me_sc_l6 = scfg.get("mapeffect_layers") if isinstance(scfg.get("mapeffect_layers"), dict) else {}
            live_project_fn = (
                (lambda ln, lt, _st=live_cam_state: project_lonlat_to_frame(ln, lt, _st))
                if isinstance(live_cam_state, dict)
                else None
            )
            cur_z_l6 = float((live_cam_state or {}).get("zoom") or 11.0)
            if isinstance(me_sc_l6.get("chart"), dict):
                from .mapeffect_engine import render_on_map_chart
                render_on_map_chart(canvas, me_sc_l6["chart"], content_top=content_top, t_shot=t_shot, dark_canvas=dark_canvas, cur_zoom=cur_z_l6)
            elif isinstance(me_sc_l6.get("callout"), dict):
                from .mapeffect_engine import render_callout_layer
                co_cfg = dict(me_sc_l6["callout"])
                if "__callout__" in pin_coords and not co_cfg.get("anchor_xy"):
                    co_cfg["anchor_xy"] = pin_coords["__callout__"]
                render_callout_layer(canvas, co_cfg, project_fn=live_project_fn, content_top=content_top, t_shot=t_shot, photos=loaded_photos)
            elif isinstance(me_sc_l6.get("media_card"), dict):
                from .mapeffect_engine import render_custom_media_layer
                render_custom_media_layer(canvas, (w, h), [me_sc_l6["media_card"]], live_project_fn, t_shot, shot_dur_s=shot_dur_val)
            if include_l7_text and isinstance(me_sc_l6.get("historical_stamp"), dict):
                from .mapeffect_engine import render_historical_stamp_template
                st_cfg = {
                    **dict(me_sc_l6["historical_stamp"]),
                    "is_first_shot": bool((header or {}).get("is_first_shot", False)),
                    "is_last_shot": bool((header or {}).get("is_last_shot", False)),
                    "shot_dur_s": shot_dur_val,
                }
                render_historical_stamp_template(canvas, st_cfg, content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_val)
            if include_l7_text and isinstance(me_sc_l6.get("template_popup"), dict):
                from .mapeffect_engine import render_template_popup_layer
                tp_cfg = {
                    **dict(me_sc_l6["template_popup"]),
                    "is_first_shot": bool((header or {}).get("is_first_shot", False)),
                    "is_last_shot": bool((header or {}).get("is_last_shot", False)),
                    "shot_dur_s": shot_dur_val,
                }
                render_template_popup_layer(canvas, tp_cfg, content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_val)

        if include_l7_text and eff_preset_name != "vebay_signature":
            disclaimer = str(scfg.get("disclaimer") or "").strip()
            if disclaimer:
                draw_disclaimer_badge(
                    canvas, disclaimer, t_shot=t_shot,
                    pos=str(scfg.get("disclaimer_pos") or "bottom_right"),
                )

            citation = str(scfg.get("citation") or "").strip()
            if citation:
                draw_micro_citation(canvas, citation, dark_canvas=dark_canvas, t_shot=t_shot)

        return canvas.convert("RGB")

    # Profile A storyboard sheet fast exit
    if prof == "A":
        total = int(timeline["total_frames"])
        key_indices: list[int] = []
        for sh in timeline["shots"]:
            s0, s1 = int(sh["start_frame"]), int(sh["end_frame"])
            key_indices.append(min(s1 - 1, s0 + max(1, round((s1 - s0) * 0.78))))
        if len(key_indices) > 8:
            step = len(key_indices) / 8.0
            key_indices = [key_indices[int(i * step)] for i in range(8)]
        key_indices = sorted(set(max(0, min(total - 1, idx)) for idx in key_indices))
        sb_dir = ep_dir / "reports" / "storyboard_frames"
        sb_dir.mkdir(parents=True, exist_ok=True)
        for stale in sb_dir.glob("frame_*.png"):
            stale.unlink()
        frame_to_sh = {}
        for sh in timeline["shots"]:
            for fi in range(int(sh["start_frame"]), int(sh["end_frame"])):
                frame_to_sh[fi] = sh
        cols = min(4, len(key_indices))
        rows = math.ceil(len(key_indices) / max(1, cols))
        tw, th = 270, 480
        sheet = Image.new("RGB", (cols * tw, rows * th), (8, 12, 18))
        sdraw = ImageDraw.Draw(sheet)
        for pos, idx in enumerate(key_indices):
            img = _render_raw_shot_frame(frame_to_sh[idx], idx)
            img.save(sb_dir / f"frame_{idx:04d}.png", format="PNG", compress_level=1)
            thumb = img.resize((tw, th), Image.Resampling.LANCZOS)
            sx, sy = (pos % cols) * tw, (pos // cols) * th
            sheet.paste(thumb, (sx, sy))
            sdraw.rectangle((sx + 4, sy + 4, sx + 150, sy + 22), fill=(4, 9, 15))
            sdraw.text((sx + 8, sy + 7), f"f{idx:04d} ({idx / fps:.1f}s)", fill=(255, 218, 82))
        sb_sheet = ep_dir / "reports" / "storyboard_contact_sheet.png"
        sheet.save(sb_sheet)
        (ep_dir / "reports" / "storyboard_report.json").write_text(json.dumps({
            "schema": "vebay.storyboard.v1",
            "frame_indices": key_indices,
            "contact_sheet": "reports/storyboard_contact_sheet.png",
            "status": "STORYBOARD_READY",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return sb_sheet

    legacy_frames_dir = ep_dir / "renders" / f"nc_frames_{prof.lower()}"
    if legacy_frames_dir.is_dir():
        shutil.rmtree(legacy_frames_dir, ignore_errors=True)

    shots_list = list(timeline["shots"])
    transition_meta: list[tuple[int, dict[str, Any]]] = []
    for sh_idx in range(1, len(shots_list)):
        tr = dict((nc_shots.get(str(shots_list[sh_idx]["id"])) or {}).get("transition_in") or {})
        tkind = str(tr.get("kind") or "").strip().lower()
        if tkind and tkind not in {"none", "hard_cut"}:
            sh_len = int(shots_list[sh_idx]["end_frame"]) - int(shots_list[sh_idx]["start_frame"])
            t_frames = max(4, min(20, sh_len // 3, int(tr.get("duration_frames") or round(float(tr.get("duration_s", 0.32)) * fps))))
            tdir = tr.get("direction") or [1.0, 0.0]
            transition_meta.append((
                sh_idx,
                {
                    "start": int(shots_list[sh_idx]["start_frame"]),
                    "len": t_frames,
                    "prev_shot": shots_list[sh_idx - 1],
                    "kind": tkind,
                    "direction": (float(tdir[0]), float(tdir[1])),
                },
            ))

    trans_lookup: dict[int, dict[str, Any]] = {}
    for _, tm in transition_meta:
        prev_last_idx = max(0, int(tm["prev_shot"]["end_frame"]) - 1)
        prev_img = _render_raw_shot_frame(tm["prev_shot"], prev_last_idx, include_l7_text=False)
        for off in range(tm["len"]):
            trans_lookup[tm["start"] + off] = {
                "prev": prev_img,
                "u": (off + 1) / float(tm["len"] + 1),
                "kind": tm["kind"],
                "direction": tm["direction"],
            }

    frame_to_shot: list[dict[str, Any]] = []
    for sh in shots_list:
        for _ in range(int(sh["end_frame"]) - int(sh["start_frame"])):
            frame_to_shot.append(sh)

    render_prof = dict(resolve_quality_profile(timeline)["rendering"])
    if use_fenrir and prof == "D" and not is_sliced_preview:
        render_prof.update(master_bitrate="15M", master_bufsize="30M",
                           nvenc_master_bitrate="15M", nvenc_master_bufsize="30M")
    audio_prof = dict(resolve_quality_profile(timeline)["audio"])
    sfx_cfg = dict(preset.get("sfx") or {})
    sfx_vol = float(sfx_cfg.get("volume", 0.36))

    bgm_rel = str((ep_cfg.get("audio") or {}).get("bgm") or "")
    bgm_path = (ep_dir / bgm_rel) if bgm_rel and (ep_dir / bgm_rel).is_file() else None
    if bgm_path is None and (bool(sfx_cfg.get("cinema_bgm_bed", False)) or bool((ep_cfg.get("audio") or {}).get("auto_original_bgm", False))):
        bgm_rec = generate_documentary_bed(ep_dir, float(timeline["duration_s"]))
        bgm_path = ep_dir / bgm_rec["path"]
    bgm_default_db = -21.0 if eff_preset_name == "vebay_signature" else float(audio_prof.get("bgm_gain_db_default", -22.0))
    bgm_gain_db = float((ep_cfg.get("audio") or {}).get("bgm_gain_db", bgm_default_db))
    bgm_vol = 10.0 ** (bgm_gain_db / 20.0)
    if eff_preset_name == "vebay_signature":
        dyn_cfg = timeline.setdefault("audio", {}).setdefault("sfx_mix", {}).setdefault("dynamic_ducking", {})
        dyn_cfg.setdefault("bgm_attack_ms", 40.0)
        dyn_cfg.setdefault("bgm_release_ms", 250.0)
        dyn_cfg.setdefault("bgm_reduction_db", -12.0)

    dynamic_duck_res = mix_and_export_ducked_stems(
        ep_dir,
        timeline,
        sfx_events,
        bgm_path=bgm_path,
        bgm_volume=bgm_vol,
        sfx_volume=sfx_vol,
        duck_enabled=True,
        shape_lra=(eff_preset_name == "vebay_signature"),
    )

    cfg_master = str(ep_cfg.get("master_output_name") or "").strip() if prof == "D" and not preview else ""
    out_name = master_name or cfg_master or out_default
    output = ep_dir / "renders" / out_name
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp.mp4")
    log = ep_dir / "logs" / "nc_render.log"
    log.parent.mkdir(parents=True, exist_ok=True)

    filters = [
        "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        "asplit=2[vmid][vamb];"
        "[vamb]highpass=f=340,lowpass=f=4800,adelay=11|19,"
        "pan=stereo|c0=0.14*c0+-0.14*c1|c1=-0.14*c0+0.14*c1[vside];"
        "[vmid][vside]amix=inputs=2:weights=1 1:normalize=0[voice]",
        "[2:a]highpass=f=42,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[sfx_duck]",
        "[3:a]highpass=f=85,lowpass=f=11500,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[amb_duck]",
        "[voice][sfx_duck][amb_duck]amix=inputs=3:normalize=0,alimiter=limit=0.92[mix]",
    ]
    base_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-framerate", str(fps), "-i", "pipe:0",
        "-i", str(dynamic_duck_res["vo_wav"]),
        "-i", str(dynamic_duck_res["sfx_wav"]),
        "-i", str(dynamic_duck_res["ambience_wav"]),
        "-filter_complex", ";".join(filters),
        "-map", "0:v", "-map", "[mix]",
    ]
    tail_cmd = [
        "-r", str(fps), "-c:a", render_prof["audio_codec"], "-ac", "2", "-ar", "48000",
        "-b:a", render_prof["audio_bitrate"], "-movflags", "+faststart",
        "-t", str(timeline["duration_s"]), str(temp),
    ]
    is_low_res = prof == "B" or (preview and prof != "D")
    target_v_kbps: int | None = None
    if max_size_mb is not None and float(max_size_mb) > 0.0:
        dur_sec = max(1.0, float(timeline["duration_s"]))
        a_br_str = str(render_prof.get("audio_bitrate") or "128k").lower().rstrip("k")
        a_bps = (int(a_br_str) * 1000) if a_br_str.isdigit() else 128_000
        budget_bps = int((float(max_size_mb) * 0.84 * 8.0 * 1024.0 * 1024.0) / dur_sec)
        target_v_kbps = max(240, (budget_bps - a_bps) // 1000)
        enc_opts = [
            "-c:v", render_prof["video_codec"], "-pix_fmt", "yuv420p",
            "-profile:v", render_prof.get("h264_profile", "high"),
            "-level:v", render_prof.get("h264_level", "4.2"),
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-g", str(fps * 2), "-keyint_min", str(fps),
            "-preset", "medium",
            "-b:v", f"{target_v_kbps}k",
            "-maxrate", f"{int(target_v_kbps * 1.25)}k",
            "-bufsize", f"{int(target_v_kbps * 2.0)}k",
        ]
    elif _probe_nvenc_ready():
        enc_opts = _nvenc_video_encode_options(render_prof, fps=fps, preview=is_low_res)
    else:
        enc_opts = [
            "-c:v", render_prof["video_codec"], "-pix_fmt", "yuv420p",
            "-profile:v", render_prof.get("h264_profile", "high"),
            "-level:v", render_prof.get("h264_level", "4.2"),
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-g", str(fps * 2), "-keyint_min", str(fps),
            *(["-preset", "fast", "-crf", str(render_prof["crf"])] if is_low_res else _master_video_encode_options(render_prof)),
        ]

    def _render_rgb_bytes(idx: int) -> bytes:
        in_tr = idx in trans_lookup
        img = _render_raw_shot_frame(frame_to_shot[idx], idx, include_l7_text=not in_tr)
        if in_tr:
            info = trans_lookup[idx]
            img = apply_shot_transition(
                info.get("kind", "radial_zoom_blur"),
                info["prev"],
                img,
                info["u"],
                direction=info.get("direction", (1.0, 0.0)),
            )
        if img.mode != "RGB":
            img = img.convert("RGB")
        return img.tobytes()

    if any(s.get("canvas") == "globe_3d" or s.get("hybrid_globe_id") for s in nc_shots.values()):
        _load_esri_globe_mipmaps()

    total_f = int(timeline["total_frames"])
    workers, max_in_flight = render_worker_budget(w, h)
    try:
        import cv2 as _cv2_thr
        _cv2_thr.setNumThreads(max(2, (os.cpu_count() or 8) // max(1, workers)))
    except Exception:
        pass
    print(f"NC_MEMORY_BUDGET workers={workers} in_flight={max_in_flight} native={w}x{h}", flush=True)
    pipe_log = ep_dir / "logs" / "ffmpeg_pipe.log"
    print(f"NC_RENDER_START {total_f}", flush=True)
    print(f"ENCODE_START {total_f}", flush=True)
    with pipe_log.open("w", encoding="utf-8", errors="replace") as pipe_err_fh:
        proc = subprocess.Popen(
            base_cmd + enc_opts + tail_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=pipe_err_fh,
            bufsize=w * h * 3 * 2,
        )
        assert proc.stdin is not None
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                pending: collections.deque[Any] = collections.deque()
                next_sub = 0
                while next_sub < min(total_f, max_in_flight):
                    pending.append(pool.submit(_render_rgb_bytes, next_sub))
                    next_sub += 1
                done_cnt = 0
                while pending:
                    fut = pending.popleft()
                    if next_sub < total_f:
                        pending.append(pool.submit(_render_rgb_bytes, next_sub))
                        next_sub += 1
                    frame_bytes = fut.result()
                    proc.stdin.write(frame_bytes)
                    done_cnt += 1
                    if done_cnt % 120 == 0 or done_cnt == total_f:
                        print(f"NC_FRAME {done_cnt}/{total_f}", flush=True)
        except BrokenPipeError:
            pass
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
    if rc != 0:
        err_tail = pipe_log.read_text(encoding="utf-8", errors="replace")[-1200:] if pipe_log.is_file() else ""
        raise RuntimeError(f"FFmpeg rawvideo pipe exited with code {rc}: {err_tail}")

    delivery_loudness = _normalize_delivery_audio(
        temp, bitrate=render_prof["audio_bitrate"], duration=float(timeline["duration_s"]), log=log,
    )
    if max_size_mb is not None and float(max_size_mb) > 0.0 and temp.stat().st_size >= int(float(max_size_mb) * 1024 * 1024):
        cap_kbps = max(200, int((target_v_kbps or 800) * 0.72))
        reenc = temp.with_suffix(".cap.mp4")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(temp),
            "-c:v", render_prof["video_codec"], "-pix_fmt", "yuv420p", "-preset", "medium",
            "-b:v", f"{cap_kbps}k", "-maxrate", f"{int(cap_kbps * 1.20)}k", "-bufsize", f"{int(cap_kbps * 1.8)}k",
            "-c:a", "copy", "-movflags", "+faststart", str(reenc),
        ], check=True)
        reenc.replace(temp)
    probe = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,bit_rate,profile,pix_fmt,color_space,color_transfer,color_primaries",
        "-of", "json", str(temp),
    ], capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    streams = {item["codec_type"]: item for item in info["streams"]}
    vid = streams.get("video", {})
    if (int(vid.get("width", 0)), int(vid.get("height", 0))) != (w, h) or "audio" not in streams:
        raise RuntimeError(f"ffprobe rejected encoded output: {info}")
    temp.replace(output)
    (ep_dir / "logs" / "ffprobe.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    _export_audio_stems(
        ep_dir, timeline, output, [], audio_prof, sfx_vol, {"bgm": None},
        delivery_loudness=delivery_loudness, dynamic_duck_res=dynamic_duck_res,
    )
    print(f"Rendered: {output}", flush=True)
    return output
