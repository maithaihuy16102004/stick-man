"""Generalized domain-aware 3D director bridging scripts, presets, and Cesium Entity3D."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Any

from .camera_choreographer import (
    compile_malacca_entity3d_plan,
    polish_malacca_3d_timeline,
    schedule_preset_compliant_sfx,
)
from .entity_director import (
    EARTH_RADIUS_M,
    _build_arc_table,
    _dense_chaikin,
    sample_spline_at_distance,
    wake_geometry_for_speed,
)
from .license_policy import LicensePolicyEngine, load_approved_registry

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def _country_label_coords() -> dict[str, tuple[float, float]]:
    p = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
    if not p.is_file():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    out: dict[str, tuple[float, float]] = {}
    for feat in data.get("features") or []:
        pr = feat.get("properties") or {}
        iso = str(pr.get("ADM0_A3") or pr.get("ISO_A3") or "").upper()
        lx, ly = pr.get("LABEL_X"), pr.get("LABEL_Y")
        if iso and isinstance(lx, (int, float)) and isinstance(ly, (int, float)):
            out[iso] = (float(lx), float(ly))
    return out

DOMAIN_PROFILES: dict[str, dict[str, Any]] = {
    "subsea": {
        "hero_asset_id": "vebay_deepsea_submersible_generic",
        "low_asset_id": "vebay_deepsea_submersible_generic_lod_low",
        "base_length_m": 16.0,
        "alt_m": 0.0,
        "max_roll_deg": 2.2,
        "close_range_m": 2200.0,
        "caliper_range_m": 2700.0,
        "needs_coastal_stage": True,
        "hook_label": "LẶN SÂU ĐÁY VỰC THẲM?",
        "approach_label": "KHẢO SÁT RÃNH ĐẠI DƯƠNG",
        "conclusion_default": "ÁP SUẤT CỰC HẠN · SỰ SỐNG KỲ DỊ",
        "keywords": (
            "tàu lặn", "lặn sâu", "mariana", "challenger deep", "rãnh mariana",
            "submersible", "độ sâu đáy biển",
        ),
    },
    "rocket": {
        "hero_asset_id": "vebay_orbital_rocket_generic",
        "low_asset_id": "vebay_orbital_rocket_generic_lod_low",
        "base_length_m": 64.0,
        "alt_m": 155000.0,
        "max_roll_deg": 2.0,
        "close_range_m": 1500.0,
        "caliper_range_m": 420000.0,
        "needs_coastal_stage": False,
        "hook_label": "BỆ PHÓNG XÍCH ĐẠO LỢI GÌ?",
        "approach_label": "ĐÀ QUAY TRÁI ĐẤT TIẾP LỰC",
        "conclusion_default": "VĨ ĐỘ 0° · TĂNG TẢI TRỌNG TỐI ĐA",
        "keywords": (
            "tên lửa", "bệ phóng", "kourou", "phóng tàu", "tên lửa đẩy", "rocket",
        ),
    },
    "rail": {
        "hero_asset_id": "vebay_highspeed_train_generic",
        "low_asset_id": "vebay_highspeed_train_generic_lod_low",
        "base_length_m": 100.0,
        "alt_m": 2.0,
        "max_roll_deg": 1.2,
        "close_range_m": 2400.0,
        "caliper_range_m": 2900.0,
        "needs_coastal_stage": True,
        "hook_label": "TÀU XUYÊN HÀNH LANG TỐC ĐỘ CAO?",
        "approach_label": "ĐO TỐC ĐỘ & BÁN KÍNH ĐƯỜNG RAY",
        "conclusion_default": "RÚT NGẮN HÀNH TRÌNH · KẾT NỐI ĐÔ THỊ",
        "keywords": (
            "shinkansen", "bullet train", "tàu cao tốc", "cao tốc", "đường sắt",
            "tokaido", "high-speed", "highspeed", "railway", "train",
        ),
    },
    "space": {
        "hero_asset_id": "vebay_orbital_satellite_generic",
        "low_asset_id": "vebay_orbital_satellite_generic_lod_low",
        "base_length_m": 28.0,
        "alt_m": 260000.0,
        "max_roll_deg": 2.5,
        "close_range_m": 1200.0,
        "caliper_range_m": 780000.0,
        "needs_coastal_stage": False,
        "hook_label": "GÓC NHÌN VỆ TINH TIẾT LỘ ĐIỀU GÌ?",
        "approach_label": "QUÉT QUỸ ĐẠO & TỌA ĐỘ THỰC",
        "conclusion_default": "TOÀN CẢNH ĐỊA LÝ KHÔNG MÉO TỈ LỆ",
        "keywords": (
            "vệ tinh", "quỹ đạo", "orbit", "satellite", "point nemo", "iss",
            "trạm vũ trụ", "mercator", "laea", "chiếu bản đồ", "diện tích thật",
            "iceland", "kiến tạo", "tectonic", "tách mảng",
        ),
    },
    "aviation": {
        "hero_asset_id": "vebay_passenger_twinjet_widebody",
        "low_asset_id": "vebay_passenger_twinjet_widebody_lod_low",
        "base_length_m": 66.0,
        "alt_m": 22000.0,
        "max_roll_deg": 22.0,
        "close_range_m": 280000.0,
        "caliper_range_m": 340000.0,
        "needs_coastal_stage": False,
        "hook_label": "ĐƯỜNG BAY VÒNG HAY ĐƯỜNG THẲNG?",
        "approach_label": "VÒNG CUNG LỚN TRÊN ĐỊA CẦU 3D",
        "conclusion_default": "BAY VÒNG TRÊN PHẲNG = NGẮN NHẤT TRÊN CẦU",
        "keywords": (
            "máy bay", "chuyến bay", "bắc cực", "polar", "đường bay",
            "kinh tuyến đổi ngày", "dateline", "samoa", "aviation", "flight",
            "twinjet", "aircraft", "vòng cung lớn",
        ),
    },
    "maritime": {
        "hero_asset_id": "vebay_container_ship_generic_400m",
        "low_asset_id": "vebay_container_ship_generic_lod_low",
        "base_length_m": 400.0,
        "alt_m": 0.0,
        "max_roll_deg": 1.8,
        "close_range_m": 2600.0,
        "caliper_range_m": 3100.0,
        "needs_coastal_stage": True,
        "hook_label": "NÚT THẮT HÀNG HẢI CHIẾN LƯỢC",
        "approach_label": "SO SÁNH ĐỘ RỘNG LUỒNG & SIÊU TÀU",
        "conclusion_default": "MỘT ĐIỂM NGHẼN · CHẤN ĐỘNG TOÀN CẦU",
        "keywords": (
            "kênh đào", "panama", "suez", "malacca", "gibraltar", "eo biển",
            "container", "siêu tàu", "hải trình", "cảng", "nile", "biển đông",
            "hàng hải", "shipping", "maritime",
        ),
    },
    "car": {
        "hero_asset_id": "vebay_urban_car_generic",
        "low_asset_id": "vebay_urban_car_generic_lod_low",
        "base_length_m": 4.6,
        "alt_m": 12.0,
        "max_roll_deg": 2.5,
        "close_range_m": 1380.0,
        "caliper_range_m": 1850.0,
        "needs_coastal_stage": True,
        "hook_label": "NGUYÊN MẪU ĐỜI THẬT?",
        "approach_label": "ĐO CHIỀU DÀI CẦU VƯỢT BIỂN",
        "conclusion_default": "TỪ PHỐ BIỂN THẬT ĐẾN THẾ GIỚI MỞ",
        "keywords": ("ô tô", "xe hơi", "seven mile bridge", "cầu vượt biển", "car"),
    },
    "motorbike": {
        "hero_asset_id": "vebay_street_motorbike_generic",
        "low_asset_id": "vebay_street_motorbike_generic_lod_low",
        "base_length_m": 2.2,
        "alt_m": 10.0,
        "max_roll_deg": 14.0,
        "close_range_m": 1180.0,
        "caliper_range_m": 1600.0,
        "needs_coastal_stage": True,
        "hook_label": "LƯỚT DỌC ĐẠI LỘ BIỂN",
        "approach_label": "NHỊP CHUYỂN ĐỘNG TỐC ĐỘ",
        "conclusion_default": "ĐẠI LỘ CỌ · NGUYÊN MẪU VICE CITY",
        "keywords": ("xe máy", "mô tô", "motorbike", "ocean drive", "miami beach"),
    },
    "sports_car": {
        "hero_asset_id": "vebay_sports_car_vice",
        "low_asset_id": "vebay_sports_car_vice_lod_low",
        "base_length_m": 4.5,
        "alt_m": 10.0,
        "max_roll_deg": 4.5,
        "close_range_m": 1350.0,
        "caliper_range_m": 1800.0,
        "needs_coastal_stage": True,
        "hook_label": "ĐẠI LỘ NEON · NGUYÊN MẪU THỰC TẾ",
        "approach_label": "MÔ PHỎNG TỶ LỆ ĐÔ THỊ",
        "conclusion_default": "TỪ PHỐ BIỂN THẬT ĐẾN THẾ GIỚI MỞ",
        "keywords": ("siêu xe", "xe thể thao", "sports car", "ocean drive", "đèn neon", "xe mui trần"),
    },
    "suv_offroad": {
        "hero_asset_id": "vebay_pickup_suv_offroad",
        "low_asset_id": "vebay_pickup_suv_offroad_lod_low",
        "base_length_m": 5.1,
        "alt_m": 10.0,
        "max_roll_deg": 5.0,
        "close_range_m": 1400.0,
        "caliper_range_m": 1900.0,
        "needs_coastal_stage": True,
        "hook_label": "ĐỊA HÌNH RỪNG NÚI",
        "approach_label": "VƯỢT ĐÈO & ĐƯỜNG ĐẤT ĐỎ",
        "conclusion_default": "BẢN ĐỒ ĐỊA HÌNH CHÂN THỰC",
        "keywords": ("xe bán tải", "off-road", "4x4", "suv", "núi rừng", "địa hình", "đèo dốc"),
    },
    "heavy_truck": {
        "hero_asset_id": "vebay_heavy_truck_industrial",
        "low_asset_id": "vebay_heavy_truck_industrial_lod_low",
        "base_length_m": 8.8,
        "alt_m": 10.0,
        "max_roll_deg": 2.0,
        "close_range_m": 1550.0,
        "caliper_range_m": 2100.0,
        "needs_coastal_stage": True,
        "hook_label": "MẠCH VẬN TẢI CÔNG NGHIỆP",
        "approach_label": "TRỤC HẬU CẦN & NHÀ MÁY",
        "conclusion_default": "MẠNG LƯỚI VẬN TẢI ĐỜI THỰC",
        "keywords": ("xe tải", "xe ben", "công nghiệp", "logistics", "nhà máy", "hầm mỏ", "công trường"),
    },
    "speedboat": {
        "hero_asset_id": "vebay_cruise_speedboat",
        "low_asset_id": "vebay_cruise_speedboat_lod_low",
        "base_length_m": 11.5,
        "alt_m": 0.0,
        "max_roll_deg": 8.5,
        "close_range_m": 1350.0,
        "caliper_range_m": 1800.0,
        "needs_coastal_stage": True,
        "hook_label": "CHUỖI ĐẢO & LUỒNG BIỂN",
        "approach_label": "LƯỚT QUA CỤM ĐẢO DU LỊCH",
        "conclusion_default": "BIỂN ĐẢO CHÂN THỰC TỪ VỆ TINH",
        "keywords": ("ca nô", "du thuyền", "speedboat", "xuồng cao tốc", "lướt sóng", "vịnh biển"),
    },
    "naval_vessel": {
        "hero_asset_id": "vebay_naval_patrol_vessel",
        "low_asset_id": "vebay_naval_patrol_vessel_lod_low",
        "base_length_m": 125.0,
        "alt_m": 0.0,
        "max_roll_deg": 2.2,
        "close_range_m": 1850.0,
        "caliper_range_m": 2400.0,
        "needs_coastal_stage": True,
        "hook_label": "TUẦN TRA VÙNG BIỂN",
        "approach_label": "AN NINH HÀNG HẢI CHIẾN LƯỢC",
        "conclusion_default": "BẢO VỆ TUYẾN HẢI HÀNH QUỐC TẾ",
        "keywords": ("tàu tuần tra", "hải quân", "cảnh sát biển", "chiến hạm", "tuần duyên"),
    },
    "helicopter": {
        "hero_asset_id": "vebay_rescue_helicopter",
        "low_asset_id": "vebay_rescue_helicopter_lod_low",
        "base_length_m": 14.5,
        "alt_m": 220.0,
        "max_roll_deg": 14.0,
        "close_range_m": 1500.0,
        "caliper_range_m": 2200.0,
        "needs_coastal_stage": False,
        "hook_label": "QUAN SÁT TỪ TRÊN CAO",
        "approach_label": "BAY THÁM THÍNH ĐỊA HÌNH",
        "conclusion_default": "GÓC NHÌN TOÀN CẢNH TỪ KHÔNG TRUNG",
        "keywords": ("trực thăng", "helicopter", "cứu hộ trên không", "bay tuần tra"),
    },
    "wildlife_alligator": {
        "hero_asset_id": "vebay_wildlife_alligator",
        "low_asset_id": "vebay_wildlife_alligator_lod_low",
        "base_length_m": 4.2,
        "alt_m": 8.5,
        "max_roll_deg": 2.5,
        "close_range_m": 1300.0,
        "caliper_range_m": 1700.0,
        "needs_coastal_stage": True,
        "hook_label": "HỆ SINH THÁI ĐẦM LẦY HOANG DÃ",
        "approach_label": "SINH CẢNH NGẬP MẶN",
        "conclusion_default": "THIÊN NHIÊN HOANG DÃ ĐƯỢC TÁI HIỆN",
        "keywords": ("cá sấu", "alligator", "crocodile", "đầm lầy", "ngập mặn", "hoang dã"),
    },
    "char_explorer": {
        "hero_asset_id": "vebay_char_explorer_presenter",
        "low_asset_id": "vebay_char_explorer_presenter_lod_low",
        "base_length_m": 1.8,
        "alt_m": 8.5,
        "max_roll_deg": 2.0,
        "close_range_m": 1200.0,
        "caliper_range_m": 1550.0,
        "needs_coastal_stage": True,
        "hook_label": "HÀNH TRÌNH KHÁM PHÁ THỰC ĐỊA",
        "approach_label": "NHÀ THÁM HIỂM TẠI ĐIỂM ĐẾN",
        "conclusion_default": "CHUYẾN ĐI KHÁM PHÁ KHOA HỌC",
        "keywords": ("nhà thám hiểm", "du khách", "thám hiểm", "người dẫn đường", "khám phá thực địa"),
    },
    "char_worker": {
        "hero_asset_id": "vebay_char_worker_engineer",
        "low_asset_id": "vebay_char_worker_engineer_lod_low",
        "base_length_m": 1.8,
        "alt_m": 8.5,
        "max_roll_deg": 2.0,
        "close_range_m": 1200.0,
        "caliper_range_m": 1550.0,
        "needs_coastal_stage": True,
        "hook_label": "KỸ THUẬT & HẠ TẦNG THỰC TẾ",
        "approach_label": "ĐỘI NGŨ KỸ SƯ THI CÔNG",
        "conclusion_default": "CÔNG TRÌNH ĐƯỢC VẬN HÀNH CHÍNH XÁC",
        "keywords": ("kỹ sư", "công nhân", "thi công", "bảo trì", "thợ lặn", "nhà khoa học"),
    },
    "scenery_trees_tropical": {
        "hero_asset_id": "vebay_scenery_tropical_trees",
        "low_asset_id": "vebay_scenery_tropical_trees_lod_low",
        "base_length_m": 12.0,
        "alt_m": 8.2,
        "max_roll_deg": 0.0,
        "close_range_m": 104000.0,
        "caliper_range_m": 180000.0,
        "needs_coastal_stage": False,
        "hook_label": "",
        "approach_label": "",
        "conclusion_default": "",
        "keywords": (),
    },
    "scenery_trees_pine": {
        "hero_asset_id": "vebay_scenery_pine_forest",
        "low_asset_id": "vebay_scenery_pine_forest_lod_low",
        "base_length_m": 13.0,
        "alt_m": 8.2,
        "max_roll_deg": 0.0,
        "close_range_m": 104000.0,
        "caliper_range_m": 180000.0,
        "needs_coastal_stage": False,
        "hook_label": "",
        "approach_label": "",
        "conclusion_default": "",
        "keywords": (),
    },
    "scenery_town_houses": {
        "hero_asset_id": "vebay_scenery_town_houses",
        "low_asset_id": "vebay_scenery_town_houses_lod_low",
        "base_length_m": 16.0,
        "alt_m": 8.2,
        "max_roll_deg": 0.0,
        "close_range_m": 104000.0,
        "caliper_range_m": 180000.0,
        "needs_coastal_stage": False,
        "hook_label": "",
        "approach_label": "",
        "conclusion_default": "",
        "keywords": (),
    },
}

_GROUND_ROAD_DOMAINS: frozenset[str] = frozenset({
    "car", "motorbike", "sports_car", "suv_offroad", "heavy_truck",
})
_DIORAMA_CREATURE_DOMAINS: frozenset[str] = frozenset({
    "wildlife_alligator", "char_explorer", "char_worker",
})
_GROUND_DIORAMA_DOMAINS: frozenset[str] = _GROUND_ROAD_DOMAINS | _DIORAMA_CREATURE_DOMAINS
_WATER_DOMAINS: frozenset[str] = frozenset({"maritime", "speedboat", "naval_vessel"})
_AIR_DOMAINS: frozenset[str] = frozenset({"aviation", "helicopter"})
_SCENERY_ELIGIBLE_DOMAINS: frozenset[str] = _GROUND_DIORAMA_DOMAINS | {"rail", "speedboat"}


def _pick_scenery_keys_for_shot(shot_text: str, lat_deg: float) -> list[str]:
    """Select lightweight tree/house contextual prop keys from local geography and narration."""
    t_low = (shot_text or "").casefold()
    is_urban = any(
        k in t_low
        for k in (
            "phố", "đô thị", "nhà", "thành phố", "cảng", "miami", "vice city",
            "ambrosia", "công nghiệp", "nhà máy", "cầu", "cao tốc", "sài gòn",
            "hà nội", "đà nẵng", "tokyo", "kourou", "tampa", "ven biển", "du lịch",
        )
    )
    is_highland = abs(float(lat_deg)) >= 33.0 or any(
        k in t_low for k in ("núi", "rừng", "thông", "đèo", "kalaga", "bắc cực", "alaska", "tây tạng", "himalaya")
    )
    tree_key = "scenery_trees_pine" if is_highland else "scenery_trees_tropical"
    return [tree_key, "scenery_town_houses"] if is_urban else [tree_key]


def _spawn_contextual_scenery_props(
    schedule_items: list[dict[str, Any]],
    shot_lookup: dict[str, dict[str, Any]],
    shot_win_lookup: dict[str, tuple[float, float]],
    total_s: float,
    *,
    timeline: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Spawn stationary 3D tree/house scenery props alongside scheduled ground/river corridors."""
    props: list[dict[str, Any]] = []
    prop_asset_ids: list[str] = []
    for s_idx, item in enumerate(schedule_items):
        s_dom = str(item.get("domain") or "").lower()
        if s_dom not in _SCENERY_ELIGIBLE_DOMAINS:
            continue
        s_ids = [str(x) for x in (item.get("shot_ids") or []) if str(x) in shot_win_lookup]
        if not s_ids:
            continue
        c_pts = [
            (float(p[0]), float(p[1]))
            for p in (item.get("corridor_points") or [])
            if isinstance(p, (list, tuple)) and len(p) >= 2
        ]
        if len(c_pts) < 2:
            continue
        a_start = round(min(shot_win_lookup[x][0] for x in s_ids), 4)
        a_end = round(max(shot_win_lookup[x][1] for x in s_ids), 4)
        sm_sc = _dense_chaikin([[p[0], p[1]] for p in c_pts], passes=2)
        sc_pts, sc_cum, sc_len = _build_arc_table(sm_sc)
        sc_text = " ".join(
            f"{(shot_lookup.get(sid) or {}).get('voice', '')} "
            f"{(shot_lookup.get(sid) or {}).get('popup', '')} "
            f"{(shot_lookup.get(sid) or {}).get('visual', '')}"
            for sid in s_ids
        )
        from engine.entity_3d.blocky_kit import is_vietnam_or_sovereignty_shot, is_wide_or_globe_rotation_shot
        first_sid = s_ids[0]
        first_sh = shot_lookup.get(first_sid) or {}
        if is_wide_or_globe_rotation_shot(first_sh, 0 if first_sid == "SHOT_01" else 1) or is_vietnam_or_sovereignty_shot(
            first_sh, first_sid, timeline or {}, (float(sc_pts[0][0]), float(sc_pts[0][1]))
        ):
            continue
        sc_keys = _pick_scenery_keys_for_shot(sc_text, float(sc_pts[0][1]))
        fracs = (0.50,)
        for p_idx, frac in enumerate(fracs):
            sk = "scenery_town_houses" if ("scenery_town_houses" in sc_keys) else sc_keys[0]
            sc_prof = DOMAIN_PROFILES[sk]
            sp = sample_spline_at_distance(sc_pts, sc_cum, max(200.0, sc_len) * frac)
            hdg = float(sp["heading_deg"])
            lat_off_m = 26000.0 if (p_idx % 2 == 0) else -28000.0
            perp_brg = (hdg + (90.0 if lat_off_m > 0 else -90.0) + 360.0) % 360.0
            p_lon, p_lat = _offset_deg(float(sp["lon"]), float(sp["lat"]), perp_brg, abs(lat_off_m))
            p_lon_norm = round(((p_lon + 180.0) % 360.0) - 180.0, 6)
            p_lat_r = round(p_lat, 6)
            prop_hdg = round((hdg + (25.0 if p_idx % 2 == 0 else -35.0)) % 360.0, 3)
            sc_states = [
                {
                    "t_norm": round(tn, 5),
                    "time_s": round(tn * total_s, 4),
                    "lon": p_lon_norm,
                    "lat": p_lat_r,
                    "alt_m": float(sc_prof["alt_m"]),
                    "heading_deg": prop_hdg,
                    "pitch_deg": 0.0,
                    "roll_deg": 0.0,
                    "speed_mps": 0.0,
                    "wake": {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0},
                    "radar_deg": 0.0,
                }
                for tn in (0.0, 1.0)
            ]
            for aid in (sc_prof["hero_asset_id"], sc_prof["low_asset_id"]):
                if aid not in prop_asset_ids:
                    prop_asset_ids.append(aid)
            props.append({
                "entity_id": f"SCENERY_{s_idx + 1:02d}_{p_idx + 1:02d}",
                "asset_id": sc_prof["hero_asset_id"],
                "role": "background",
                "domain": "scenery_prop",
                "base_length_m": sc_prof["base_length_m"],
                "lod_tier": "lod_hero",
                "model_url": f"/episode/assets/3d/{sc_prof['hero_asset_id']}.glb",
                "low_lod_model_url": f"/episode/assets/3d/{sc_prof['low_asset_id']}.glb",
                "scale_mode": "editorial_exaggerated",
                "motion_profile": "stationary_scenery_prop",
                "route_id": f"SCHEDULED_{s_idx + 1:02d}",
                "shot_ids": s_ids,
                "active_start_s": a_start,
                "active_end_s": a_end,
                "start_s": 0.0,
                "end_s": round(total_s, 4),
                "waterline_alt_m": sc_prof["alt_m"],
                "waterline_offset_m": 0.0,
                "max_roll_deg": 0.0,
                "has_wake": False,
                "has_contact_shadow": True,
                "key_states": sc_states,
                "effects": {},
            })
    return props, prop_asset_ids

_CONTEXTUAL_SHOT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("wildlife_alligator", ("cá sấu", "alligator", "crocodile", "đầm lầy", "ngập mặn")),
    ("sports_car", ("siêu xe", "xe thể thao", "sports car", "ocean drive", "đèn neon", "xe mui trần", "cầu cao tốc trên biển", "trục cao tốc ven biển")),
    ("motorbike", ("xe máy", "mô tô", "motorbike", "phân khối lớn")),
    ("heavy_truck", ("xe tải", "xe ben", "công nghiệp nặng", "khu công nghiệp", "nhà máy", "logistics", "công trường", "khai thác")),
    ("suv_offroad", ("xe bán tải", "off-road", "4x4", "suv", "núi rừng", "đèo dốc", "vườn quốc gia")),
    ("helicopter", ("trực thăng", "helicopter", "bay tuần tra", "cứu hộ trên không")),
    ("speedboat", ("ca nô", "du thuyền", "speedboat", "xuồng cao tốc", "lướt sóng")),
    ("naval_vessel", ("tàu tuần tra", "hải quân", "cảnh sát biển", "chiến hạm", "tàu chiến", "tàu sân bay", "hàng không mẫu hạm")),
    ("car", ("cầu vượt biển", "ô tô", "xe hơi", "lái xe", "cao tốc trên biển")),
    ("subsea", ("tàu lặn", "submersible", "cáp quang dưới biển", "đáy biển", "vực sâu")),
    ("rocket", ("tên lửa đẩy", "tên lửa", "bệ phóng", "phóng vệ tinh")),
    ("space", ("trạm vũ trụ", "vệ tinh nhân tạo", "quỹ đạo trái đất", "tàu vũ trụ")),
    ("rail", ("shinkansen", "tàu cao tốc", "tàu tốc độ cao", "đường sắt", "tàu hỏa", "đoàn tàu", "đường ray", "nối ray", "khổ ray", "khổ 1.435", "đường đôi khổ")),
    ("aviation", ("máy bay", "phi cơ", "chuyến bay", "máy bay phản lực", "tiêm kích", "chiến đấu cơ", "không kích")),
    ("maritime", ("siêu tàu", "tàu container", "cảng lớn", "cảng biển", "tàu chở hàng", "kênh đào")),
)


def synthesize_contextual_entity_3d_schedule(
    timeline: dict[str, Any],
    folder: Path | None = None,
) -> list[dict[str, Any]]:
    """Auto-build contextual multi-model entity_3d_schedule from script shots and resolved places."""
    scene = timeline.setdefault("scene", {})
    existing = [
        x for x in (scene.get("entity_3d_schedule") or [])
        if isinstance(x, dict) and str(x.get("domain") or "").lower() in DOMAIN_PROFILES and (x.get("shot_ids") or [])
    ]
    if existing or _is_chokepoint_cutaway_archetype(timeline, folder):
        if existing:
            from engine.entity_3d.blocky_kit import apply_schedule_variants
            apply_schedule_variants(existing, timeline)
        return existing

    shots = list(timeline.get("shots") or [])
    if len(shots) < 4:
        return []

    map_layer = dict(scene.get("map_layer") or {})
    resolved_places = map_layer.get("resolved_shot_places") if isinstance(map_layer.get("resolved_shot_places"), dict) else {}
    ml_shots = map_layer.get("shots") if isinstance(map_layer.get("shots"), dict) else {}

    from collections import Counter
    from engine.entity_3d.blocky_kit import (
        _clean_landmark_text,
        apply_schedule_variants,
        is_vietnam_or_sovereignty_shot,
    )

    _WATER_KINDS = {"port", "sea", "strait", "bay", "island", "archipelago", "ocean", "canal", "coast"}
    _OPEN_OCEAN_KINDS = {"ocean", "equator", "sea"}
    _YIELD_INFRA_KEYWORDS = (
        "hầm núi",
        "đường hầm",
        "hầm xuyên",
        "cửa hầm",
        "cầu đường sắt",
        "cầu dây văng",
        "cầu treo",
        "cần cẩu",
        "đập thủy điện",
    )
    _WIDE_CAM_RULES = {"wide_establish", "pull_back_context", "overhead_locked"}

    # Establish fallback anchor if a shot has no direct resolved place
    fallback_anchor: tuple[float, float] | None = None
    for sid_k in [str(s.get("id") or "") for s in shots]:
        pl_list = resolved_places.get(sid_k) or []
        if pl_list and isinstance(pl_list[0], dict) and "lon" in pl_list[0] and "lat" in pl_list[0]:
            fallback_anchor = (float(pl_list[0]["lon"]), float(pl_list[0]["lat"]))
            break
    if fallback_anchor is None:
        for cam in ml_shots.values():
            if isinstance(cam, dict) and isinstance(cam.get("center_lon"), (int, float)) and isinstance(cam.get("center_lat"), (int, float)):
                clon, clat = float(cam["center_lon"]), float(cam["center_lat"])
                if not (abs(clon) < 1e-4 and abs(clat) < 1e-4):
                    fallback_anchor = (clon, clat)
                    break

    def _shot_anchor(sid: str, dom: str = "") -> tuple[float, float] | None:
        pls = [
            p for p in (resolved_places.get(sid) or [])
            if isinstance(p, dict) and isinstance(p.get("lon"), (int, float)) and isinstance(p.get("lat"), (int, float))
        ]
        if pls:
            if dom in {"maritime", "naval_vessel", "speedboat", "subsea"}:
                for p in pls:
                    p_kind = str(p.get("kind") or "").casefold()
                    p_txt = f"{p.get('id', '')} {p.get('label', '')} {p.get('name', '')}".casefold()
                    if p_kind in _WATER_KINDS or any(
                        tok in p_txt for tok in ("port", "cang", "cảng", "bien", "biển", "vinh", "vịnh", "strait", "canal", "bay")
                    ):
                        return (float(p["lon"]), float(p["lat"]))
                return (float(pls[0]["lon"]), float(pls[0]["lat"]))
            if dom in (_GROUND_ROAD_DOMAINS | _DIORAMA_CREATURE_DOMAINS | {"rail"}):
                land_pls = [p for p in pls if str(p.get("kind") or "").casefold() not in _OPEN_OCEAN_KINDS]
                if not land_pls:
                    return None
                return (float(land_pls[0]["lon"]), float(land_pls[0]["lat"]))
            return (float(pls[0]["lon"]), float(pls[0]["lat"]))
        sc = ml_shots.get(sid)
        if isinstance(sc, dict) and isinstance(sc.get("center_lon"), (int, float)) and isinstance(sc.get("center_lat"), (int, float)):
            clon, clat = float(sc["center_lon"]), float(sc["center_lat"])
            if not (abs(clon) < 1e-4 and abs(clat) < 1e-4):
                return (clon, clat)
        return fallback_anchor

    candidates: list[tuple[int, str, str, list[tuple[str, int]]]] = []
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        if idx == 0 or (len(shots) >= 4 and idx == len(shots) - 1):
            continue
        ed_sh = sh.get("editorial") if isinstance(sh.get("editorial"), dict) else {}
        cam_rule = str(sh.get("camera_rule") or sh.get("authored_camera_rule") or ed_sh.get("camera_rule") or "").strip().casefold()
        mot_rule = str(sh.get("motion_rule") or sh.get("authored_motion_rule") or ed_sh.get("motion_rule") or "").strip().casefold()
        if cam_rule in _WIDE_CAM_RULES or mot_rule == "zoom_out":
            continue
        if any(str((ov or {}).get("type") or "").lower() in _ALLOWED_V18_DIAGRAMS for ov in (sh.get("overlays") or []) if isinstance(ov, dict)):
            continue
        hay = " ".join(
            str(sh.get(k) or "") for k in ("visual", "voice", "popup", "action")
        ).casefold()
        if any(tok in hay for tok in ("hoàng sa", "trường sa", "chủ quyền", "đường lưỡi bò", "vùng thông báo bay", "fir ", "tuyến kết nối", "ghim hai điểm")):
            continue
        scored: list[tuple[str, int]] = []
        for dom, kws in _CONTEXTUAL_SHOT_RULES:
            sc = sum(max(3, len(kw)) for kw in kws if kw in hay)
            if sc > 0:
                scored.append((dom, sc))
        if not scored:
            continue
        scored.sort(key=lambda item: item[1], reverse=True)
        pl_list = resolved_places.get(sid) or []
        top_dom = scored[0][0]
        if len(pl_list) >= 2 and top_dom in _GROUND_DIORAMA_DOMAINS:
            span_m = _haversine_m(
                float(pl_list[0]["lon"]), float(pl_list[0]["lat"]),
                float(pl_list[1]["lon"]), float(pl_list[1]["lat"]),
            )
            if span_m >= 850_000.0:
                continue
        candidates.append((idx, sid, top_dom, scored))

    if not candidates:
        return []
    matched_doms = {c[2] for c in candidates}
    has_rich_diorama = any(d in (_GROUND_DIORAMA_DOMAINS | {"speedboat", "naval_vessel", "helicopter"}) for d in matched_doms)
    if not (has_rich_diorama or len(matched_doms) >= 2 or (0 < len(candidates) < max(1, len(shots) - 2))):
        return []

    dom_counts = Counter(c[2] for c in candidates)
    remaining_for_dom = dict(dom_counts)
    domain_history: dict[str, list[tuple[int, float, float]]] = {}

    def _can_schedule(dom: str, idx_s: int, sid_s: str) -> tuple[float, float] | None:
        anc = _shot_anchor(sid_s, dom)
        if anc is None:
            return None
        hist = domain_history.get(dom) or []
        if len(hist) >= 2:
            return None
        for p_idx, p_lon, p_lat in hist:
            if (idx_s - p_idx) <= 1 or _haversine_m(anc[0], anc[1], p_lon, p_lat) < 250_000.0:
                return None
        return anc

    schedule_out: list[dict[str, Any]] = []
    for idx, sid, top_dom, scored in candidates:
        if remaining_for_dom.get(top_dom, 0) >= 2:
            sh_c = shots[idx]
            if not is_vietnam_or_sovereignty_shot(sh_c, sid, timeline, _shot_anchor(sid, top_dom)):
                c_text = _clean_landmark_text(sh_c)
                if any(kw in c_text for kw in _YIELD_INFRA_KEYWORDS):
                    remaining_for_dom[top_dom] -= 1
                    continue

        chosen_dom = ""
        anchor: tuple[float, float] | None = None
        cand_doms = [top_dom] + [
            d for d, sc_v in scored[1:]
            if sc_v >= max(3, scored[0][1] // 2)
        ]
        for cand_dom in cand_doms:
            cand_anc = _can_schedule(cand_dom, idx, sid)
            if cand_anc is not None:
                chosen_dom = cand_dom
                anchor = cand_anc
                break
        if not chosen_dom or anchor is None:
            continue

        lon0, lat0 = anchor
        domain_history.setdefault(chosen_dom, []).append((idx, lon0, lat0))
        brg = (28.0 + idx * 53.0) % 360.0
        if chosen_dom in _DIORAMA_CREATURE_DOMAINS:
            half_span_m = 6500.0
            speed_mps = 3.5 if chosen_dom in ("char_explorer", "char_worker") else 6.5
        elif chosen_dom in _GROUND_ROAD_DOMAINS or chosen_dom == "speedboat":
            half_span_m = 14000.0
            speed_mps = 32.0 if chosen_dom in ("sports_car", "motorbike") else 24.0
        elif chosen_dom in ("naval_vessel", "maritime", "helicopter"):
            half_span_m = 18000.0
            speed_mps = 48.0 if chosen_dom == "helicopter" else 16.0
        elif chosen_dom == "rail":
            half_span_m = 22000.0
            speed_mps = 86.0
        else:
            half_span_m = 48000.0
            speed_mps = 220.0 if chosen_dom == "aviation" else 420.0

        p_start = _offset_deg(lon0, lat0, (brg + 180.0) % 360.0, half_span_m)
        p_mid = _offset_deg(lon0, lat0, (brg + 90.0) % 360.0, half_span_m * 0.18)
        p_end = _offset_deg(lon0, lat0, brg, half_span_m)
        schedule_out.append({
            "entity_id": f"{chosen_dom.upper()}_{sid}",
            "domain": chosen_dom,
            "shot_ids": [sid],
            "alt_m": DOMAIN_PROFILES[chosen_dom]["alt_m"],
            "speed_mps": speed_mps,
            "corridor_points": [
                [round(p_start[0], 6), round(p_start[1], 6)],
                [round(p_mid[0], 6), round(p_mid[1], 6)],
                [round(p_end[0], 6), round(p_end[1], 6)],
            ],
            "synthesized_from_script": True,
        })

    if schedule_out:
        from engine.entity_3d.blocky_kit import apply_schedule_variants
        apply_schedule_variants(schedule_out, timeline)
        scene["entity_3d_schedule"] = schedule_out
    return schedule_out


def _offset_deg(lon: float, lat: float, brg_deg: float, dist_m: float) -> tuple[float, float]:
    rad = math.radians(brg_deg)
    dlat = math.degrees((dist_m * math.cos(rad)) / EARTH_RADIUS_M)
    dlon = math.degrees((dist_m * math.sin(rad)) / (EARTH_RADIUS_M * max(0.2, math.cos(math.radians(lat)))))
    return (lon + dlon, lat + dlat)


def _haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = rlat2 - rlat1
    dlon = math.radians(((lon2 - lon1 + 540.0) % 360.0) - 180.0)
    a = math.sin(dlat * 0.5) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon * 0.5) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


_PRIMARY_DOMAIN_NOUNS: dict[str, tuple[str, ...]] = {
    "subsea": ("tàu lặn", "submersible", "challenger deep", "rãnh mariana"),
    "rocket": ("tên lửa đẩy", "tên lửa", "bệ phóng", "kourou", "rocket"),
    "rail": ("shinkansen", "tàu cao tốc", "đường sắt", "tokaido"),
    "aviation": ("máy bay", "chuyến bay", "phản lực", "đường bay", "samoa", "dateline"),
    "space": ("vệ tinh", "trạm vũ trụ", "iss", "point nemo", "mercator", "kiến tạo", "iceland"),
    "car": ("ô tô", "xe hơi", "seven mile bridge", "cầu vượt biển"),
    "motorbike": ("xe máy", "mô tô", "motorbike", "ocean drive"),
    "maritime": ("siêu tàu", "tàu container", "kênh đào", "panama", "suez", "malacca"),
}


def _classify_3d_domain_and_score(timeline: dict[str, Any], folder: Path | None = None) -> tuple[str, int]:
    chunks: list[str] = [str(timeline.get("episode_id") or ""), str(timeline.get("title") or "")]
    for shot in timeline.get("shots") or []:
        chunks.append(str(shot.get("voice") or ""))
        chunks.append(str(shot.get("visual") or ""))
        chunks.append(str(shot.get("action") or ""))
        chunks.append(str(shot.get("scene") or ""))
        chunks.append(str(shot.get("scene_type") or ""))
    if folder is not None and (folder / "script.md").is_file():
        try:
            chunks.append((folder / "script.md").read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    haystack = (
        " ".join(chunks)
        .lower()
        .replace("quỹ đạo bay", "đường bay")
        .replace("ảnh vệ tinh", "ảnh địa hình")
        .replace("bản đồ vệ tinh", "bản đồ địa hình")
    )
    best_dom = "maritime"
    best_score = 0
    for dom in ("subsea", "rocket", "rail", "aviation", "space", "car", "motorbike", "maritime"):
        score = 0
        for kw in _PRIMARY_DOMAIN_NOUNS.get(dom, ()):
            if kw in haystack:
                score += 5
        for kw in DOMAIN_PROFILES[dom]["keywords"]:
            if kw in haystack:
                score += 2
        if score > best_score:
            best_score = score
            best_dom = dom
    return best_dom, best_score


def classify_3d_domain(timeline: dict[str, Any], folder: Path | None = None) -> str:
    """Infer physical 3D vehicle domain via weighted scoring of script & metadata."""
    best_dom, _ = _classify_3d_domain_and_score(timeline, folder)
    return best_dom


def is_map_only_episode(timeline: dict[str, Any], folder: Path | None = None) -> bool:
    """Return True when episode explicitly specifies MAP-ONLY or has zero 3D entities/domains."""
    if timeline.get("map_only_3d_globe"):
        return True
    if folder is not None:
        cfg_p = Path(folder) / "episode_config.json"
        if cfg_p.is_file():
            try:
                cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
                if (cfg.get("production_spec") or {}).get("visual_mode") == "MAP_ONLY":
                    return True
            except (OSError, ValueError):
                pass
    sched = [
        x for x in ((timeline.get("scene") or {}).get("entity_3d_schedule") or [])
        if isinstance(x, dict) and str(x.get("domain") or "").lower() in DOMAIN_PROFILES
    ]
    if sched or timeline.get("entity3d_domain"):
        return False
    _, best_score = _classify_3d_domain_and_score(timeline, folder)
    return best_score == 0


def _resolve_contained_rel(folder: Path, rel_path: str, *, require_exists: bool = True) -> Path:
    """Resolve a relative path strictly inside folder, rejecting traversal, symlinks, and reparse points."""
    raw = str(rel_path or "").strip()
    rel = Path(raw)
    if not raw or "\x00" in raw or rel.is_absolute() or rel.drive or ".." in rel.parts:
        raise ValueError(f"Unsafe relative path outside episode dir: {rel_path!r}")
    folder_res = folder.resolve()
    cur = folder
    for part in rel.parts:
        cur = cur / part
        if cur.exists() or cur.is_symlink():
            attrs = getattr(os.lstat(cur), "st_file_attributes", 0)
            if cur.is_symlink() or (attrs & 0x400):
                raise ValueError(f"Symlink/reparse component forbidden inside episode dir: {cur}")
    resolved = cur.resolve() if cur.exists() else (folder_res / rel)
    if not resolved.is_relative_to(folder_res) or resolved == folder_res:
        raise ValueError(f"Path escapes episode dir: {rel_path!r}")
    if require_exists and not resolved.is_file():
        raise ValueError(f"Missing required verified asset file: {rel_path!r}")
    return resolved


def validate_timeline_geospatial_policy(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    folder: Path | None = None,
) -> LicensePolicyEngine:
    """Enforce fail-closed geospatial + imagery policy before staging or rendering."""
    in_vid_attr = bool(preset.get("in_video_attribution", False))
    policy = LicensePolicyEngine(in_video_attribution=in_vid_attr, root=ROOT)
    map_src_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    img_cfg = dict(map_src_layer.get("imagery") or {})
    raw_img_prov = str(img_cfg.get("provider") or "").strip().lower()
    raw_img_lic = str(img_cfg.get("license_id") or "").strip()
    prov_rel = str(map_src_layer.get("provenance") or "").strip()
    globe_rel = str(map_src_layer.get("globe_asset") or map_src_layer.get("asset") or "").strip()
    if folder is not None and (raw_img_prov in {"", "auto"} or not raw_img_lic or prov_rel or globe_rel):
        if not prov_rel or not globe_rel:
            raise ValueError("Missing imagery provenance manifest or globe_asset path")
        prov_path = _resolve_contained_rel(folder, prov_rel, require_exists=True)
        globe_path = _resolve_contained_rel(folder, globe_rel, require_exists=True)
        prov_data = json.loads(prov_path.read_text(encoding="utf-8"))
        if "nasa" not in str(prov_data.get("owner") or "").lower():
            raise ValueError(f"Imagery provenance owner not verified NASA source: {prov_data.get('owner')!r}")
        matched_file = next(
            (f for f in (prov_data.get("files") or []) if Path(str((f or {}).get("path") or "")).name == globe_path.name),
            None,
        )
        expected_sha = str((matched_file or {}).get("sha256") or "").strip().lower()
        actual_sha = hashlib.sha256(globe_path.read_bytes()).hexdigest().lower()
        if len(expected_sha) != 64 or actual_sha != expected_sha:
            raise ValueError(f"Imagery asset SHA-256 mismatch for {globe_path.name}")
    if raw_img_prov in {"", "auto"} or not raw_img_lic:
        if folder is None:
            raise ValueError("Missing explicit imagery provider/license_id without episode folder provenance")
        img_prov_id = "nasa_gibs_blue_marble"
        img_lic = "nasa_open_data_no_endorsement"
    else:
        img_prov_id = "nasa_gibs_blue_marble" if raw_img_prov in {"nasa_gibs", "gibs"} else raw_img_prov
        img_lic = raw_img_lic
    policy.validate_geospatial_source({
        "provider_id": img_prov_id,
        "license_id": img_lic,
        "requires_visible_credit": bool(img_cfg.get("requires_visible_credit", False)),
    })
    policy.validate_geospatial_source({
        "provider_id": "natural_earth_v512",
        "license_id": str((map_src_layer.get("boundary_provenance") or {}).get("license") or "Public domain"),
        "requires_visible_credit": False,
    })
    return policy


def stage_episode_3d_assets(
    folder: Path,
    *,
    asset_ids: list[str],
    policy: LicensePolicyEngine,
) -> list[dict[str, Any]]:
    """Copy verified CC0-1.0 GLBs into episode assets/3d and emit schema-valid provenance."""
    registry = load_approved_registry(ROOT / "assets" / "3d" / "registry.json")
    dst_3d = _resolve_contained_rel(folder, "assets/3d", require_exists=False)
    dst_3d.mkdir(parents=True, exist_ok=True)
    dst_3d_res = _resolve_contained_rel(folder, "assets/3d", require_exists=False).resolve()
    if not dst_3d_res.is_relative_to(folder.resolve()):
        raise ValueError(f"Staging dir escapes episode root: {dst_3d_res}")
    keep_names = {f"{aid}.glb" for aid in asset_ids}
    for old_glb in dst_3d_res.glob("*.glb"):
        attrs = getattr(os.lstat(old_glb), "st_file_attributes", 0)
        if old_glb.is_symlink() or (attrs & 0x400) or not old_glb.resolve().is_relative_to(dst_3d_res):
            raise ValueError(f"Unsafe staging cleanup target: {old_glb}")
        if old_glb.name not in keep_names:
            old_glb.unlink(missing_ok=True)

    staged_records: list[dict[str, Any]] = []
    validated_objs = []
    for aid in asset_ids:
        entry = registry[aid]
        validated = policy.validate_entity_asset(entry, intended_role=entry.role, verify_checksum=True)
        validated_objs.append(validated)
        src_glb = policy._resolve_contained_3d_asset_path(validated.model_rel_path, validated.asset_id)
        dst_glb = dst_3d_res / src_glb.name
        if dst_glb.exists() or dst_glb.is_symlink():
            attrs = getattr(os.lstat(dst_glb), "st_file_attributes", 0)
            if dst_glb.is_symlink() or (attrs & 0x400) or not dst_glb.resolve().is_relative_to(dst_3d_res):
                raise ValueError(f"Unsafe staging destination target: {dst_glb}")
        shutil.copy2(src_glb, dst_glb)
        staged_records.append({
            "asset_id": validated.asset_id,
            "role": validated.role,
            "path": dst_glb.relative_to(folder.resolve()).as_posix(),
            "file": dst_glb.name,
            "sha256": validated.checksum_sha256,
            "license": validated.license_id,
            "license_id": validated.license_id,
            "license_source": "https://creativecommons.org/publicdomain/zero/1.0/",
            "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "credit": str(validated.attribution_text or "VEBAY Procedural Blender 5.3 Generator (CC0-1.0)"),
            "commercial_allowed": validated.commercial_allowed,
            "attribution_required_in_video": validated.attribution_required_in_video,
            "has_brand_logo": validated.has_brand_logo,
            "source_url": validated.source_url,
        })

    (dst_3d / "provenance.json").write_text(
        json.dumps(
            {
                "schema": "vebay.episode-3d-provenance.v1",
                "episode_id": folder.name,
                "url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "license": "CC0-1.0",
                "credit": "VEBAY Procedural Blender 5.3 Generator (CC0-1.0)",
                "assets": staged_records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    policy.write_provenance_reports(
        out_dir=folder / "reports",
        assets=validated_objs,
        map_sources=[
            {
                "provider_id": "nasa_gibs_blue_marble",
                "display_name": "NASA GIBS / Blue Marble Next Generation",
                "license_id": "nasa_open_data_no_endorsement",
                "attribution_text": "NASA Earth Observatory Blue Marble",
                "requires_visible_credit": False,
            },
            {
                "provider_id": "natural_earth_v512",
                "display_name": "Natural Earth 1:10m Vector",
                "license_id": "Public domain",
                "attribution_text": "Natural Earth Public Domain",
                "requires_visible_credit": False,
            },
        ],
        episode_id=folder.name,
    )
    return staged_records


@lru_cache(maxsize=1)
def _load_corridor_gazetteer() -> tuple[tuple[tuple[str, ...], list[tuple[float, float]]], ...]:
    """Load data-driven WGS84 corridor gazetteer with SHA-256 provenance verification."""
    corridors_dir = ROOT / "library" / "maps" / "corridors"
    gaz_path = corridors_dir / "corridor_gazetteer.json"
    src_path = corridors_dir / "source.json"
    if not gaz_path.is_file() or not src_path.is_file():
        raise FileNotFoundError(
            f"GEOGRAPHIC_CORRIDOR_GAZETTEER_MISSING: required {gaz_path} and {src_path}"
        )
    src_meta = json.loads(src_path.read_text(encoding="utf-8"))
    rec = next(
        (f for f in (src_meta.get("files") or []) if isinstance(f, dict) and f.get("path") == gaz_path.name),
        None,
    )
    if not rec or not rec.get("sha256"):
        raise ValueError(f"GEOGRAPHIC_CORRIDOR_PROVENANCE_INVALID: missing sha256 entry in {src_path}")
    actual_sha = hashlib.sha256(gaz_path.read_bytes()).hexdigest()
    if actual_sha != str(rec["sha256"]).lower():
        raise ValueError(
            f"GEOGRAPHIC_CORRIDOR_CHECKSUM_MISMATCH: {actual_sha} != {rec['sha256']}"
        )
    data = json.loads(gaz_path.read_text(encoding="utf-8"))
    entries: list[tuple[tuple[str, ...], list[tuple[float, float]]]] = []
    for row in data.get("corridors") or []:
        if not isinstance(row, dict):
            continue
        keys = tuple(str(k).strip().lower() for k in (row.get("keywords") or []) if str(k).strip())
        pts = [
            (float(p[0]), float(p[1]))
            for p in (row.get("points") or [])
            if isinstance(p, (list, tuple)) and len(p) >= 2
        ]
        if keys and len(pts) >= 2:
            entries.append((keys, pts))
    return tuple(entries)


def _is_chokepoint_cutaway_archetype(timeline: dict[str, Any], folder: Path | None = None) -> bool:
    """Detect structured 3-stage chokepoint cutaway archetype strictly from timeline/config metadata."""
    arch = str(
        timeline.get("entity3d_archetype")
        or (timeline.get("scene") or {}).get("entity3d_archetype")
        or ""
    ).strip().lower()
    if arch == "chokepoint_3stage_cutaway":
        return True
    if folder is not None:
        cfg_p = Path(folder) / "episode_config.json"
        if cfg_p.is_file():
            try:
                cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
                if str(cfg.get("entity3d_archetype") or "").strip().lower() == "chokepoint_3stage_cutaway":
                    return True
            except (OSError, ValueError):
                pass
    return False


def _infer_corridor_from_text(timeline: dict[str, Any], folder: Path | None = None) -> list[tuple[float, float]]:
    chunks: list[str] = [str(timeline.get("episode_id") or ""), str(timeline.get("title") or "")]
    for shot in timeline.get("shots") or []:
        chunks.append(str(shot.get("voice") or ""))
        chunks.append(str(shot.get("visual") or ""))
        chunks.append(str(shot.get("action") or ""))
    if folder is not None and (folder / "script.md").is_file():
        try:
            chunks.append((folder / "script.md").read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    hay = " ".join(chunks).lower()
    best_coords: list[tuple[float, float]] = []
    best_score = 0
    for keys, coords in _load_corridor_gazetteer():
        score = sum(len(k) for k in keys if k in hay)
        if score > best_score:
            best_score = score
            best_coords = list(coords)
    return best_coords


def _extract_corridor_waypoints(timeline: dict[str, Any], folder: Path | None = None) -> list[tuple[float, float]]:
    """Build ordered geographic corridor waypoints from authored routes, verified gazetteer, connectors, or cameras."""
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    routes = list(map_layer.get("routes") or [])
    authored_routes = [
        r for r in routes
        if not (str(r.get("type") or "") == "connector" and str(r.get("id") or "").startswith("connector_"))
    ]
    pts: list[tuple[float, float]] = []
    for route in authored_routes:
        raw_pts = route.get("points") or []
        for row in raw_pts:
            if isinstance(row, (list, tuple)) and len(row) >= 2:
                pts.append((float(row[0]), float(row[1])))
        if len(pts) >= 2:
            break

    if len(pts) < 2:
        pts = _infer_corridor_from_text(timeline, folder)
    if len(pts) < 2:
        for route in routes:
            raw_pts = route.get("points") or []
            for row in raw_pts:
                if isinstance(row, (list, tuple)) and len(row) >= 2:
                    pts.append((float(row[0]), float(row[1])))
            if len(pts) >= 2:
                break
    if len(pts) < 2:
        cams = list(map_layer.get("cameras") or [])
        for cam in cams:
            if "lon" in cam and "lat" in cam:
                pts.append((float(cam["lon"]), float(cam["lat"])))
    if len(pts) < 2:
        countries = list(map_layer.get("countries") or [])
        for c in countries:
            center = c.get("center") or c.get("centroid")
            if isinstance(center, (list, tuple)) and len(center) >= 2:
                pts.append((float(center[0]), float(center[1])))
    if len(pts) < 2:
        ml_shots = (map_layer.get("shots") or {}) if isinstance(map_layer.get("shots"), dict) else {}
        for cam in ml_shots.values():
            if not isinstance(cam, dict):
                continue
            clon = cam.get("center_lon")
            clat = cam.get("center_lat")
            if isinstance(clon, (int, float)) and isinstance(clat, (int, float)) and not (abs(clon) < 0.01 and abs(clat) in (0.0, 20.0)):
                pts.append((float(clon), float(clat)))
    if not pts:
        raise ValueError(
            "GEOGRAPHIC_CORRIDOR_MISSING: episode timeline/map_layer lacks routes, cameras, countries, "
            "or a verified corridor_gazetteer.json match; refusing hardcoded coordinate fallback"
        )
    if len(pts) == 1:
        lon0, lat0 = pts[0]
        p_a = _offset_deg(lon0, lat0, 260.0, 4200.0)
        p_b = _offset_deg(lon0, lat0, 80.0, 4200.0)
        pts = [p_a, (lon0, lat0), p_b]

    # Compress ultra-long planetary paths slightly around primary focal center for coastal/rail hero close-ups,
    # keeping at least >= 6000m path span so entity motion is crisp and readable in every domain.
    unwrapped: list[tuple[float, float]] = [(float(pts[0][0]), float(pts[0][1]))]
    for lo, la in pts[1:]:
        prev_lo = unwrapped[-1][0]
        dlon = ((float(lo) - prev_lo + 540.0) % 360.0) - 180.0
        unwrapped.append((prev_lo + dlon, float(la)))
    dense: list[tuple[float, float]] = []
    segs = max(1, len(unwrapped) - 1)
    samples_per_seg = max(8, 64 // segs)
    for i in range(segs):
        a, b = unwrapped[i], unwrapped[i + 1]
        for k in range(samples_per_seg):
            u = k / float(samples_per_seg)
            lon = a[0] + (b[0] - a[0]) * u
            lat = a[1] + (b[1] - a[1]) * u
            dense.append((lon, lat))
    dense.append(unwrapped[-1])
    return dense


def _build_spline_road_ribbon(
    spline_pts: list[tuple[float, float]],
    bearing_deg: float,
    domain: str,
) -> list[dict[str, Any]]:
    """Build curved 3D road/highway/mountain-pass ribbon primitives with shoulders & center dashes."""
    if len(spline_pts) < 2:
        return []
    sampled = [spline_pts[0]]
    step_idx = max(1, len(spline_pts) // 22)
    for k in range(step_idx, len(spline_pts) - 1, step_idx):
        sampled.append(spline_pts[k])
    sampled.append(spline_pts[-1])

    left_deck: list[list[float]] = []
    right_deck: list[list[float]] = []
    left_shoulder: list[list[float]] = []
    right_shoulder: list[list[float]] = []
    half_deck = 420.0
    half_sh = 540.0
    for i, (lo, la) in enumerate(sampled):
        prv = sampled[max(0, i - 1)]
        nxt = sampled[min(len(sampled) - 1, i + 1)]
        dx = ((nxt[0] - prv[0] + 540.0) % 360.0 - 180.0) * max(0.2, math.cos(math.radians(la)))
        dy = nxt[1] - prv[1]
        seg_brg = math.degrees(math.atan2(dx, dy)) if (abs(dx) + abs(dy)) > 1e-8 else bearing_deg
        pl = (seg_brg - 90.0 + 360.0) % 360.0
        pr = (seg_brg + 90.0) % 360.0
        dl = _offset_deg(lo, la, pl, half_deck)
        dr = _offset_deg(lo, la, pr, half_deck)
        sl = _offset_deg(lo, la, pl, half_sh)
        sr = _offset_deg(lo, la, pr, half_sh)
        left_deck.append([round(dl[0], 6), round(dl[1], 6)])
        right_deck.append([round(dr[0], 6), round(dr[1], 6)])
        left_shoulder.append([round(sl[0], 6), round(sl[1], 6)])
        right_shoulder.append([round(sr[0], 6), round(sr[1], 6)])

    deck_ring = left_deck + list(reversed(right_deck))
    shoulder_ring = left_shoulder + list(reversed(right_shoulder))
    left_stripe: list[list[float]] = []
    right_stripe: list[list[float]] = []
    for i, (lo, la) in enumerate(sampled):
        if i + 1 < len(sampled):
            nx, ny = sampled[i + 1]
            dx_s = ((nx - lo + 540.0) % 360.0 - 180.0) * max(0.2, math.cos(math.radians(la)))
            dy_s = ny - la
        elif i > 0:
            px, py = sampled[i - 1]
            dx_s = ((lo - px + 540.0) % 360.0 - 180.0) * max(0.2, math.cos(math.radians(la)))
            dy_s = la - py
        else:
            dx_s, dy_s = 0.0, 0.0
        br_s = math.degrees(math.atan2(dx_s, dy_s)) if (abs(dx_s) + abs(dy_s)) > 1e-8 else bearing_deg
        pl_s = (br_s - 90.0 + 360.0) % 360.0
        pr_s = (br_s + 90.0) % 360.0
        sl_pt = _offset_deg(lo, la, pl_s, 55.0)
        sr_pt = _offset_deg(lo, la, pr_s, 55.0)
        left_stripe.append([round(sl_pt[0], 6), round(sl_pt[1], 6)])
        right_stripe.append([round(sr_pt[0], 6), round(sr_pt[1], 6)])
    lane_dashes: list[list[list[float]]] = (
        [left_stripe + list(reversed(right_stripe))] if len(left_stripe) >= 2 else []
    )

    return [{
        "id": f"{domain.upper()}_CORRIDOR_RIBBON",
        "shoulder_ring": shoulder_ring,
        "shoulder_height_m": 4.0,
        "shoulder_css": "#E2D1A7" if domain in ("car", "sports_car") else "#C9B89A",
        "deck_ring": deck_ring,
        "deck_base_m": 4.0,
        "deck_top_m": 8.0,
        "deck_css": "#202C3D" if domain in ("car", "sports_car", "heavy_truck") else ("#594232" if domain == "suv_offroad" else "#263244"),
        "lane_dashes": lane_dashes,
        "lane_css": "#EAE2CC",
    }]


_SCHEMATIC_STAGE_META: dict[str, Any] = {
    "geometry_mode": "schematic_extrusion_over_wgs84",
    "reference_dataset": "Natural Earth 1:10m Public Domain + GEBCO WGS84 Anchor",
    "schematic_disclosure_required": True,
    "schematic_disclosure_text": "ĐỊA HÌNH 3D MINH HỌA TỈ LỆ · WGS84",
}


def _with_schematic_stage_meta(stage: dict[str, Any]) -> dict[str, Any]:
    out = dict(stage)
    out.update(_SCHEMATIC_STAGE_META)
    return out


def _build_corridor_stage_geometry(
    anchor_lon: float,
    anchor_lat: float,
    bearing_deg: float,
    domain: str,
    spline_pts: list[tuple[float, float]] | None = None,
    id_prefix: str = "",
) -> dict[str, Any]:
    """Generate bearing-aligned procedural water/embankment/road/track geometry masking close-range tile stretch."""
    perp_l = (bearing_deg - 90.0 + 360.0) % 360.0
    perp_r = (bearing_deg + 90.0) % 360.0
    n_pt = _offset_deg(anchor_lon, anchor_lat, perp_l, 1300.0)
    s_pt = _offset_deg(anchor_lon, anchor_lat, perp_r, 1300.0)
    px = f"{id_prefix}_" if id_prefix else ""

    def oriented_quad(cx: float, cy: float, half_along_m: float, half_across_m: float) -> list[list[float]]:
        fwd = _offset_deg(cx, cy, bearing_deg, half_along_m)
        aft = _offset_deg(cx, cy, (bearing_deg + 180.0) % 360.0, half_along_m)
        p_fl = _offset_deg(fwd[0], fwd[1], perp_l, half_across_m)
        p_fr = _offset_deg(fwd[0], fwd[1], perp_r, half_across_m)
        p_ar = _offset_deg(aft[0], aft[1], perp_r, half_across_m)
        p_al = _offset_deg(aft[0], aft[1], perp_l, half_across_m)
        return [[round(x, 6), round(y, 6)] for x, y in (p_fl, p_fr, p_ar, p_al)]

    if domain in _GROUND_ROAD_DOMAINS:
        pts_use = list(spline_pts or [])
        if len(pts_use) < 2:
            pts_use = [
                _offset_deg(anchor_lon, anchor_lat, (bearing_deg + 180.0) % 360.0, 5500.0),
                (anchor_lon, anchor_lat),
                _offset_deg(anchor_lon, anchor_lat, bearing_deg, 5500.0),
            ]
        ribbons = _build_spline_road_ribbon(pts_use, bearing_deg, domain)
        bank_l = _offset_deg(anchor_lon, anchor_lat, perp_l, 3400.0)
        bank_r = _offset_deg(anchor_lon, anchor_lat, perp_r, 3400.0)
        bluff_col_l = "#5A7D4C" if domain == "suv_offroad" else ("#2C734B" if domain == "motorbike" else "#387E5C")
        extrusions = [
            {
                "id": f"{px}{domain.upper()}_BLUFF_L",
                "ring": oriented_quad(bank_l[0], bank_l[1], 7500.0, 820.0),
                "height_m": 62.0 if domain in ("motorbike", "suv_offroad") else 22.0,
                "color_css": bluff_col_l,
                "sand_ring": oriented_quad(bank_l[0], bank_l[1], 7800.0, 960.0),
                "sand_height_m": 1.6,
                "sand_css": "#D9C79E",
            },
            {
                "id": f"{px}{domain.upper()}_BLUFF_R",
                "ring": oriented_quad(bank_r[0], bank_r[1], 7500.0, 820.0),
                "height_m": 26.0,
                "color_css": "#266848",
                "sand_ring": oriented_quad(bank_r[0], bank_r[1], 7800.0, 960.0),
                "sand_height_m": 1.4,
                "sand_css": "#E2D29B",
            },
        ]
        return _with_schematic_stage_meta({
            "north_shore_point": [round(n_pt[0], 6), round(n_pt[1], 6)],
            "south_shore_point": [round(s_pt[0], 6), round(s_pt[1], 6)],
            "trench_ring": [],
            "shoal_rings": [],
            "land_extrusions": extrusions,
            "corridor_ribbons": ribbons,
        })

    if domain in _DIORAMA_CREATURE_DOMAINS:
        bank_l = _offset_deg(anchor_lon, anchor_lat, perp_l, 2200.0)
        bank_r = _offset_deg(anchor_lon, anchor_lat, perp_r, 2200.0)
        is_wet = domain == "wildlife_alligator"
        deck_css = "#2D6A4F" if is_wet else "#3E7A5B"
        trim_css = "#52B788" if is_wet else "#C9B89A"
        extrusions = [
            {
                "id": f"{px}{domain.upper()}_STAGE_DECK",
                "ring": oriented_quad(anchor_lon, anchor_lat, 2800.0, 1200.0),
                "height_m": 7.6,
                "color_css": deck_css,
                "sand_ring": oriented_quad(anchor_lon, anchor_lat, 3000.0, 1380.0),
                "sand_height_m": 2.0,
                "sand_css": trim_css,
            },
            {
                "id": f"{px}{domain.upper()}_BANK_L",
                "ring": oriented_quad(bank_l[0], bank_l[1], 4500.0, 760.0),
                "height_m": 18.0,
                "color_css": "#24553F" if is_wet else "#326B4E",
                "sand_ring": oriented_quad(bank_l[0], bank_l[1], 4700.0, 900.0),
                "sand_height_m": 1.4,
                "sand_css": "#C9B89A",
            },
            {
                "id": f"{px}{domain.upper()}_BANK_R",
                "ring": oriented_quad(bank_r[0], bank_r[1], 4500.0, 760.0),
                "height_m": 20.0,
                "color_css": "#1F4B37" if is_wet else "#2A5B43",
                "sand_ring": oriented_quad(bank_r[0], bank_r[1], 4700.0, 900.0),
                "sand_height_m": 1.4,
                "sand_css": "#D9C79E",
            },
        ]
        return _with_schematic_stage_meta({
            "north_shore_point": [round(n_pt[0], 6), round(n_pt[1], 6)],
            "south_shore_point": [round(s_pt[0], 6), round(s_pt[1], 6)],
            "trench_ring": oriented_quad(anchor_lon, anchor_lat, 3800.0, 1800.0) if is_wet else [],
            "trench_css": "#0E3D4B",
            "trench_alpha": 0.52,
            "shoal_rings": [
                {"id": f"{px}MARSH_L", "ring": oriented_quad(bank_l[0], bank_l[1], 4200.0, 1050.0), "color_css": "#1B5E63"},
            ] if is_wet else [],
            "land_extrusions": extrusions,
            "corridor_ribbons": [],
        })

    if domain == "rail":
        bank_l = _offset_deg(anchor_lon, anchor_lat, perp_l, 1900.0)
        bank_r = _offset_deg(anchor_lon, anchor_lat, perp_r, 1900.0)
        extrusions = [
            {
                "id": "RAIL_BALLAST_BED",
                "ring": oriented_quad(anchor_lon, anchor_lat, 9500.0, 95.0),
                "height_m": 1.4,
                "color_css": "#56606B",
                "sand_ring": oriented_quad(anchor_lon, anchor_lat, 9500.0, 145.0),
                "sand_height_m": 0.5,
                "sand_css": "#7B8490",
            },
            {
                "id": "CORRIDOR_TERRACE_L",
                "ring": oriented_quad(bank_l[0], bank_l[1], 9500.0, 1300.0),
                "height_m": 14.0,
                "color_css": "#3A6B4C",
                "sand_ring": oriented_quad(bank_l[0], bank_l[1], 9500.0, 1420.0),
                "sand_height_m": 0.8,
                "sand_css": "#5B8762",
            },
            {
                "id": "CORRIDOR_TERRACE_R",
                "ring": oriented_quad(bank_r[0], bank_r[1], 9500.0, 1300.0),
                "height_m": 14.0,
                "color_css": "#3A6B4C",
                "sand_ring": oriented_quad(bank_r[0], bank_r[1], 9500.0, 1420.0),
                "sand_height_m": 0.8,
                "sand_css": "#5B8762",
            },
        ]
        return _with_schematic_stage_meta({
            "north_shore_point": [round(n_pt[0], 6), round(n_pt[1], 6)],
            "south_shore_point": [round(s_pt[0], 6), round(s_pt[1], 6)],
            "trench_ring": [],
            "shoal_rings": [],
            "land_extrusions": extrusions,
        })

    if domain == "subsea":
        bank_l = _offset_deg(anchor_lon, anchor_lat, perp_l, 2600.0)
        bank_r = _offset_deg(anchor_lon, anchor_lat, perp_r, 2600.0)
        return _with_schematic_stage_meta({
            "north_shore_point": [round(n_pt[0], 6), round(n_pt[1], 6)],
            "south_shore_point": [round(s_pt[0], 6), round(s_pt[1], 6)],
            "trench_ring": oriented_quad(anchor_lon, anchor_lat, 8500.0, 750.0),
            "shoal_rings": [
                {"id": "SHOAL_L", "ring": oriented_quad(bank_l[0], bank_l[1], 8500.0, 1350.0), "color_css": "#0D2B45"},
                {"id": "SHOAL_R", "ring": oriented_quad(bank_r[0], bank_r[1], 8500.0, 1350.0), "color_css": "#0D2B45"},
            ],
            "land_extrusions": [
                {
                    "id": "BANK_NORTH",
                    "ring": oriented_quad(bank_l[0], bank_l[1], 8500.0, 1050.0),
                    "height_m": 28.0,
                    "color_css": "#12355B",
                    "sand_ring": oriented_quad(bank_l[0], bank_l[1], 8700.0, 1220.0),
                    "sand_height_m": 1.2,
                    "sand_css": "#246A73",
                },
                {
                    "id": "BANK_SOUTH",
                    "ring": oriented_quad(bank_r[0], bank_r[1], 8500.0, 1050.0),
                    "height_m": 32.0,
                    "color_css": "#1B4965",
                    "sand_ring": oriented_quad(bank_r[0], bank_r[1], 8700.0, 1220.0),
                    "sand_height_m": 1.2,
                    "sand_css": "#246A73",
                },
            ],
        })

    # Maritime channel banks framing hero cleanly in close shots
    bank_l = _offset_deg(anchor_lon, anchor_lat, perp_l, 2600.0)
    bank_r = _offset_deg(anchor_lon, anchor_lat, perp_r, 2600.0)
    return _with_schematic_stage_meta({
        "north_shore_point": [round(n_pt[0], 6), round(n_pt[1], 6)],
        "south_shore_point": [round(s_pt[0], 6), round(s_pt[1], 6)],
        "trench_ring": oriented_quad(anchor_lon, anchor_lat, 8500.0, 1250.0),
        "trench_css": "#0B3B66",
        "trench_alpha": 0.72,
        "shoal_rings": [
            {"id": f"{px}SHOAL_L", "ring": oriented_quad(bank_l[0], bank_l[1], 8500.0, 1350.0), "color_css": "#1B6B93"},
            {"id": f"{px}SHOAL_R", "ring": oriented_quad(bank_r[0], bank_r[1], 8500.0, 1350.0), "color_css": "#1B6B93"},
        ],
        "land_extrusions": [
            {
                "id": "BANK_NORTH",
                "ring": oriented_quad(bank_l[0], bank_l[1], 8500.0, 1050.0),
                "height_m": 28.0,
                "color_css": "#2F8564",
                "sand_ring": oriented_quad(bank_l[0], bank_l[1], 8700.0, 1220.0),
                "sand_height_m": 1.2,
                "sand_css": "#E2D29B",
            },
            {
                "id": "BANK_SOUTH",
                "ring": oriented_quad(bank_r[0], bank_r[1], 8500.0, 1050.0),
                "height_m": 32.0,
                "color_css": "#277256",
                "sand_ring": oriented_quad(bank_r[0], bank_r[1], 8700.0, 1220.0),
                "sand_height_m": 1.2,
                "sand_css": "#E2D29B",
            },
        ],
    })


def _short_headline(text: str, max_words: int = 6) -> str:
    words = [w for w in str(text or "").strip().split() if w]
    return " ".join(words[:max_words]).upper() if words else "ĐỊA LÝ 3D TRỰC QUAN"


_ALLOWED_V18_DIAGRAMS = {
    "ocean_depth_profile",
    "orbital_altitude_diagram",
    "river_confluence_diagram",
    "tectonic_divergence",
    "canal_lock_diagram",
    "timezone_calendar_gag",
    "equal_area_comparison",
    "scientific_flow_field",
}


def polish_generalized_3d_timeline(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    folder: Path | None = None,
) -> None:
    """Keep 3D visuals dominant while preserving country flag badges, V18 diagrams, and SFX gap limits."""
    if _is_chokepoint_cutaway_archetype(timeline, folder):
        polish_malacca_3d_timeline(timeline, preset)
        return

    map_layer = (timeline.get("scene") or {}).get("map_layer") or {}
    if isinstance(map_layer, dict):
        kept_markers: list[dict[str, Any]] = []
        per_shot_counts: dict[str, int] = {}
        seen_marker_keys: set[tuple[str, str]] = set()
        non_sov_total = 0
        for m in (map_layer.get("markers") or []):
            if not isinstance(m, dict):
                continue
            if m.get("sovereignty_required"):
                kept_markers.append(m)
                continue
            rev = str(m.get("reveal_shot") or "")
            lbl = str(m.get("label") or "").strip().casefold()
            mk = (rev, lbl)
            if not lbl or mk in seen_marker_keys:
                continue
            if per_shot_counts.get(rev, 0) >= 2 or non_sov_total >= 10:
                continue
            seen_marker_keys.add(mk)
            per_shot_counts[rev] = per_shot_counts.get(rev, 0) + 1
            non_sov_total += 1
            kept_markers.append(m)
        map_layer["markers"] = kept_markers
        map_layer["callout_cards"] = []
        mv = dict(timeline.get("map_visuals") or {})
        mv.update({
            "cinematic_grade": "curious_earth",
            "relief_contrast": 1.04,
            "cesium_brightness": 1.05,
            "cesium_contrast": 1.05,
            "cesium_saturation": 1.08,
            "cesium_gamma": 1.00,
            "sky_background": "#01050E",
        })
        timeline["map_visuals"] = mv
        for c_item in map_layer.get("countries") or []:
            if not isinstance(c_item, dict):
                continue
            c_item.pop("identity_windows", None)
            c_item["show_round_flag_badge"] = True
            c_item["show_polygon_flag_texture"] = True
            c_item["flag_render_mode"] = "territory_texture"
            c_item["flag_territory_alpha"] = 0.20
            c_item["border_color"] = list(c_item.get("border_color") or [255, 226, 138])
            c_item["border_alpha"] = 242
            c_item["border_width"] = 3.8
            c_item["extrude"] = False
            c_item["persist_after_reveal"] = True
            rev_sh = str(c_item.get("reveal_shot") or "")
            c_item["reveal_start"] = 0.02 if rev_sh == "SHOT_01" else 0.05
            c_item["reveal_end"] = 0.24 if rev_sh == "SHOT_01" else 0.28
        for r_item in map_layer.get("routes") or []:
            if not isinstance(r_item, dict):
                continue
            if str(r_item.get("reveal_shot") or "") == "SHOT_01":
                r_item["reveal_start"] = 0.02
                r_item["reveal_end"] = 0.34

    map_only_mode = is_map_only_episode(timeline, folder)
    prod_spec = dict(timeline.get("production_spec") or {}) if isinstance(timeline.get("production_spec"), dict) else {}
    if not prod_spec and folder is not None:
        cfg_file = Path(folder) / "episode_config.json"
        if cfg_file.is_file():
            try:
                cfg_data = json.loads(cfg_file.read_text(encoding="utf-8"))
                if isinstance(cfg_data.get("production_spec"), dict):
                    prod_spec = dict(cfg_data["production_spec"])
                    timeline["production_spec"] = copy.deepcopy(prod_spec)
            except Exception:
                pass
    crawl_policy = dict(prod_spec.get("crawl_policy") or {}) if isinstance(prod_spec.get("crawl_policy"), dict) else {}
    sfx_policy = dict(prod_spec.get("sfx_policy") or {}) if isinstance(prod_spec.get("sfx_policy"), dict) else {}
    bgm_policy = dict(prod_spec.get("bgm_policy") or {}) if isinstance(prod_spec.get("bgm_policy"), dict) else {}
    allow_wiki_fallback = bool(crawl_policy.get("allow_wikimedia_fallback", prod_spec.get("allow_wikimedia_fallback", True)))
    if bool(prod_spec.get("map_only_mode")) or str(prod_spec.get("visual_mode") or "").upper() == "MAP_ONLY":
        map_only_mode = True

    stage_modes = (
        [("map_studio_stage", "disabled_map_only")]
        if map_only_mode
        else [
            ("map_studio_stage", "disabled_map_only"),
            ("entity3d_cutaway_stage", "disabled_3d_stage"),
            ("entity3d_cascade_stage", "disabled_3d_stage"),
            ("entity3d_corridor_stage", "disabled_3d_stage"),
        ]
    )
    strip_types = {
        "image", "photo",
        "strait_width_caliper", "map_tape_label",
    }
    from engine.editorial_copy import split_caption_clauses
    from engine.entity_3d.body_shot_director import _syllable_weight, analyze_vo_semantic_beats

    try:
        from engine.visual_asset_matcher import select_reference_photo as _select_ref_photo
    except Exception:
        _select_ref_photo = None

    preset_name = str(preset.get("name") or "")
    if preset_name == "vebay_v23_3d":
        timeline.setdefault("preset_config", {}).setdefault("overlay_profile", {})["subtitles"] = True

    in_live_episodes = False
    if folder is not None:
        try:
            in_live_episodes = Path(folder).resolve().is_relative_to((ROOT / "episodes").resolve())
        except Exception:
            in_live_episodes = False

    def _auto_headline_accent(txt: str) -> list[int]:
        ws = [w for w in str(txt or "").split() if w]
        return list(range(max(1, len(ws) // 2), len(ws))) if len(ws) >= 2 else ([0] if ws else [])

    def _build_voice_subtitles(voice_str: str) -> list[dict[str, Any]]:
        raw_v = " ".join((voice_str or "").split())
        if not raw_v or preset_name != "vebay_v23_3d":
            return []
        clauses = split_caption_clauses(raw_v)
        if not clauses:
            return []
        weights = [max(1.2, sum(_syllable_weight(tok) for tok in c.split())) for c in clauses]
        tot_w = max(1e-3, sum(weights))
        cur = 0.02
        subs: list[dict[str, Any]] = []
        for ci, (cl, wt) in enumerate(zip(clauses, weights)):
            frac = max(0.14, 0.94 * (wt / tot_w))
            c_start = round(cur, 3)
            c_end = 0.96 if ci == len(clauses) - 1 else round(min(0.95, cur + frac), 3)
            if c_end - c_start < 0.08:
                continue
            cur = c_end
            toks = cl.split()
            acc_idx = [
                ti for ti, tk in enumerate(toks)
                if any(ch.isdigit() for ch in tk) or (ti > 0 and tk[:1].isalpha() and tk[:1].isupper())
            ]
            if not acc_idx:
                acc_idx = [0, 1] if len(toks) >= 4 else ([0] if toks else [])
            subs.append({
                "type": "semantic_caption",
                "text": cl,
                "top": 0.728,
                "delay": c_start,
                "end": c_end,
                "reveal": 0.06,
                "exit": 0.05,
                "accent_word_indices": acc_idx,
                "style": {
                    "mode": "editorial_documentary",
                    "highlight_keywords": True,
                    "karaoke_highlight": False,
                    "stroke_width_px": 4,
                },
            })
        return subs

    ep_used_photo_urls: set[str] = set()
    ep_auto_photos = 0
    last_photo_idx = -99
    try:
        from engine.entity_3d.blocky_kit import landmark_shot_ids as _bk_landmark_shots
        bk_landmark_shots = _bk_landmark_shots(timeline) if bool(preset.get("enable_3d", True)) else set()
    except Exception:
        bk_landmark_shots = set()

    shots = list(timeline.get("shots") or [])
    fps = max(1, int(timeline.get("fps") or 30))
    fps_val = max(1.0, float(timeline.get("fps") or 60.0))

    # Detect or synthesize at most ONE V18 scientific diagram on Shot 3 unless another shot owns a preserve_3d diagram
    # or Shot 03 hosts a scheduled 3D vehicle hero.
    s3_popup_raw = str(shots[2].get("popup") or "") if len(shots) >= 3 else ""
    authored_preserve_diag: dict[str, Any] | None = None
    for s_item in shots:
        for ov in list(s_item.get("overlays") or []):
            if isinstance(ov, dict) and ov.get("preserve_3d") is True and str(ov.get("type") or "").lower() in _ALLOWED_V18_DIAGRAMS:
                authored_preserve_diag = dict(ov)
                break
        if authored_preserve_diag is not None:
            break
    shot3_has_scheduled_entity = any(
        "SHOT_03" in [str(x) for x in (item.get("shot_ids") or [])]
        for item in ((timeline.get("scene") or {}).get("entity_3d_schedule") or [])
        if isinstance(item, dict)
    )

    existing_diag: dict[str, Any] | None = None
    scan_order = ([shots[2]] + [shots[i] for i in range(len(shots)) if i != 2]) if len(shots) >= 3 else shots
    for s_item in scan_order:
        for ov in list(s_item.get("overlays") or []):
            if str((ov or {}).get("type") or "").lower() in _ALLOWED_V18_DIAGRAMS:
                existing_diag = dict(ov)
                break
        if existing_diag is not None:
            break

    chosen_diag: dict[str, Any] | None = None
    if len(shots) >= 3 and authored_preserve_diag is None and not shot3_has_scheduled_entity:
        if existing_diag is not None:
            chosen_diag = {
                **existing_diag,
                "delay": 0.24,
                "reveal": 0.14,
                "end": 0.78,
            }
        elif folder is not None:
            try:
                from build_episode import _extract_shot_semantics, _select_v18_diagram

                sem3 = _extract_shot_semantics(shots[2], 2, shots, map_layer)
                picked = _select_v18_diagram(shots[2], sem3, map_layer, folder, set())
                if picked is not None:
                    d_type, d_cfg = picked
                    chosen_diag = {
                        "type": d_type,
                        **dict(d_cfg),
                        "delay": 0.24,
                        "reveal": 0.14,
                        "end": 0.78,
                    }
            except Exception:
                chosen_diag = None
        if chosen_diag is not None and chosen_diag.get("type") == "ocean_depth_profile" and s3_popup_raw:
            chosen_diag["depth_label"] = s3_popup_raw.upper()
        if chosen_diag is not None:
            dt = str(chosen_diag.get("type") or "").lower()
            if dt == "scientific_flow_field":
                chosen_diag["y"] = 0.195
                chosen_diag["y1"] = 0.415
                chosen_diag["compact_3d"] = True
            elif dt in {"equal_area_comparison", "area_comparison"}:
                chosen_diag["top"] = 0.195
                chosen_diag["height"] = 0.275
            elif dt == "tectonic_divergence":
                chosen_diag["y"] = 0.30
            elif dt in {"orbital_altitude_diagram", "ocean_depth_profile", "canal_lock_diagram"}:
                chosen_diag["top"] = 0.195

    if chosen_diag is not None:
        timeline["shot3_v18_diagram"] = str(chosen_diag["type"])
    elif authored_preserve_diag is not None:
        timeline["shot3_v18_diagram"] = str(authored_preserve_diag["type"])
    else:
        timeline.pop("shot3_v18_diagram", None)

    scheduled_shot_ids: set[str] = set()
    for _sch_item in ((timeline.get("scene") or {}).get("entity_3d_schedule") or []):
        if isinstance(_sch_item, dict):
            _sdom = str(_sch_item.get("domain") or "").lower()
            if _sdom in DOMAIN_PROFILES:
                for _sid_item in (_sch_item.get("shot_ids") or []):
                    scheduled_shot_ids.add(str(_sid_item))
    ml_shot_editorial = (map_layer.get("shot_editorial") or {}) if isinstance(map_layer, dict) else {}

    for idx, sh in enumerate(shots):
        # Preserve preset visual variety modes without legacy full-frame popups covering 3D globe
        sh["authored_popup"] = str(sh.get("popup") or "").strip()
        sh["popup"] = ""
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        shot_is_geo_only = map_only_mode or (bool(scheduled_shot_ids) and sid not in scheduled_shot_ids)
        if sid not in scheduled_shot_ids and isinstance(ml_shot_editorial, dict):
            ml_ed = ml_shot_editorial.get(sid)
            if isinstance(ml_ed, dict) and isinstance(ml_ed.get("camera_focus"), dict):
                sh_ed = sh.setdefault("editorial", {})
                if isinstance(sh_ed, dict) and not isinstance(sh_ed.get("camera_focus"), dict):
                    sh_ed["camera_focus"] = copy.deepcopy(ml_ed["camera_focus"])
        mode_pair = stage_modes[idx % len(stage_modes)]
        sh["scene_type"] = mode_pair[0]
        sh["character_policy"] = mode_pair[1]
        if idx == 0 and not shot_is_geo_only:
            # Show 1 clean centered 2-line white+gold hook title + lower-third subtitles while keeping 3D stage clear
            hook_ovs: list[dict[str, Any]] = []
            auth_pop = sh["authored_popup"]
            if auth_pop and preset_name == "vebay_v23_3d":
                hook_ovs.append({
                    "type": "kinetic_headline",
                    "text": auth_pop,
                    "top": 0.168,
                    "font_ratio": 0.040,
                    "delay": 0.04,
                    "end": 0.86,
                    "center": True,
                    "borderless": True,
                    "accent_words": _auto_headline_accent(auth_pop),
                })
            hook_ovs.extend(_build_voice_subtitles(str(sh.get("voice") or "")))
            sh["overlays"] = hook_ovs
        else:
            voice_low = str(sh.get("voice") or "").casefold()
            is_serious_shot = bool(sh.get("serious_subject")) or any(
                tok in voice_low for tok in ("hoàng sa", "trường sa", "chủ quyền", "biển đông", "paracel", "spratly", "lãnh thổ", "chiến tranh")
            )
            allow_dashboard_widgets = bool((preset.get("overlay_profile") or {}).get("allow_dashboard_widgets", True))
            shot_dur_s = max(2.5, (float(sh.get("end_frame", 0)) - float(sh.get("start_frame", 0))) / fps_val)
            vo_sem = analyze_vo_semantic_beats(str(sh.get("voice") or ""), 0.0, shot_dur_s)
            acc_frac = float(vo_sem.get("accent_start_s", shot_dur_s * 0.48)) / shot_dur_s
            sem_delay = round(0.08 + max(0.0, min(1.0, (acc_frac - 0.36) / 0.36)) * 0.16, 3)
            kept: list[dict[str, Any]] = []
            photo_count = 0
            card_count = 0
            has_script_link_photo = any(
                isinstance(ov, dict)
                and str(ov.get("type") or "").lower() in {"documentary_photo_callout", "reference_photo"}
                and "script_links/" in str(ov.get("path") or "")
                for ov in (sh.get("overlays") or [])
            )
            max_photos_shot = 1 if (idx > 0 or (shot_is_geo_only and has_script_link_photo)) else 0
            card_types = {"editorial_stat_hero", "data_callout"}
            if allow_dashboard_widgets:
                card_types.add("corridor_compare_banner")
            for ov in sorted(
                list(sh.get("overlays") or []),
                key=lambda x: 0 if "script_links/" in str((x or {}).get("path") or "") else 1,
            ):
                ov_type = str((ov or {}).get("type") or "").lower()
                if ov_type in strip_types:
                    continue
                if not shot_is_geo_only and ov_type == "editorial_stat_hero":
                    continue
                if ov_type == "corridor_compare_banner" and not allow_dashboard_widgets:
                    continue
                if shot_is_geo_only and ov_type in card_types:
                    if card_count >= (1 if idx == 0 else 2):
                        continue
                    c_copy = dict(ov)
                    c_copy["left_accent_bar"] = True
                    if card_count == 1:
                        # Stagger cleanly below top banner / Polaroid and above 0.728 lower-third subtitles
                        if "y" in c_copy:
                            c_copy["y"] = round(max(0.53, min(0.63, float(c_copy.get("y", 0.58)))), 3)
                        if "top" in c_copy:
                            c_copy["top"] = round(max(0.53, min(0.62, float(c_copy.get("top", 0.58)))), 3)
                        c_copy.setdefault("delay", round(max(0.22, sem_delay + 0.08), 3))
                    else:
                        if "top" in c_copy:
                            c_copy["top"] = round(max(0.175, float(c_copy.get("top", 0.175))), 3)
                        c_copy.setdefault("delay", 0.04)
                    c_copy.setdefault("end", 0.90)
                    kept.append(c_copy)
                    card_count += 1
                    continue
                if shot_is_geo_only and ov_type in {"documentary_photo_callout", "reference_photo"} and (idx > 0 or "script_links/" in str((ov or {}).get("path") or "")) and not is_serious_shot and allow_wiki_fallback and (not bool(sh.get("suppress_auto_photo")) or "script_links/" in str((ov or {}).get("path") or "")):
                    if photo_count >= max_photos_shot or not str((ov or {}).get("path") or "").strip():
                        continue
                    in_diorama = str(sh.get("id") or "") in bk_landmark_shots
                    if in_diorama and "script_links/" not in str((ov or {}).get("path") or ""):
                        continue  # blocky diorama owns the frame; drop auto-crawled photos
                    p_copy = dict(ov)
                    p_copy["type"] = "documentary_photo_callout"
                    p_copy["x"] = 0.25
                    p_copy["y"] = 0.355
                    p_copy["width"] = 0.50
                    p_copy["box_height"] = 0.24
                    if in_diorama:
                        # authored photo stays, but as a compact corner Polaroid clear of the diorama
                        p_copy["x"], p_copy["y"], p_copy["width"], p_copy["box_height"] = 0.56, 0.255, 0.36, 0.165
                    p_copy["aspect"] = 0.58
                    p_copy["compose_style"] = "archival_polaroid"
                    if str(p_copy.get("caption") or "").strip().lower().startswith("file:"):
                        p_copy["caption"] = ""
                    p_copy["in_video_attribution"] = True
                    p_copy["delay"] = 0.10 if idx == 0 else sem_delay
                    p_copy["end"] = 0.88
                    kept.append(p_copy)
                    photo_count += 1
                    last_photo_idx = idx
                    for uk in ("source_url", "image_url"):
                        if p_copy.get(uk):
                            ep_used_photo_urls.add(str(p_copy[uk]))
                    continue
                if idx > 0 and ov_type in _ALLOWED_V18_DIAGRAMS:
                    if ov.get("preserve_3d") is True:
                        diag_copy = dict(ov)
                        diag_copy.setdefault("delay", sem_delay)
                        diag_copy.setdefault("reveal", 0.14)
                        diag_copy.setdefault("end", 0.88)
                        if ov_type in {"equal_area_comparison", "area_comparison"}:
                            diag_copy["top"] = max(0.195, float(diag_copy.get("top", 0.195)))
                            diag_copy["height"] = min(0.275, float(diag_copy.get("height", 0.275)))
                        kept.append(diag_copy)
                    continue
                if idx > 0 and ov_type == "meme_asset" and not is_serious_shot and not map_only_mode:
                    m_copy = dict(ov)
                    m_copy["width"] = min(0.30, float(m_copy.get("width", 0.28)))
                    m_copy["max_height"] = min(0.165, float(m_copy.get("max_height", 0.155)))
                    m_copy["x"] = max(0.24, min(0.76, float(m_copy.get("x", 0.73))))
                    m_copy["y"] = max(0.23, min(0.46, float(m_copy.get("y", 0.31))))
                    d_meme = round(max(0.08, min(0.24, float(m_copy.get("delay", 0.14)))), 3)
                    m_copy["delay"] = d_meme
                    m_copy["end"] = round(max(d_meme + 0.56, min(0.88, float(m_copy.get("end", 0.84)))), 3)
                    kept.append(m_copy)
                    continue
                if ov_type == "kinetic_headline":
                    if (shot_is_geo_only and card_count >= 1) or any(str(k.get("type") or "").lower() == "kinetic_headline" for k in kept):
                        continue
                    ov_copy = dict(ov)
                    ov_copy["center"] = True
                    ov_copy["borderless"] = True
                    ov_copy["top"] = round(max(0.168 if shot_is_geo_only else 0.180, float(ov_copy.get("top", 0.168 if shot_is_geo_only else 0.180))), 4)
                    ov_copy["font_ratio"] = min(0.043, max(0.038, float(ov_copy.get("font_ratio", 0.040))))
                    if not ov_copy.get("accent_words"):
                        ov_copy["accent_words"] = _auto_headline_accent(str(ov_copy.get("text") or ""))
                    ov_copy["delay"] = 0.04
                    ov_copy["end"] = 0.90 if shot_is_geo_only else 0.78
                    kept.append(ov_copy)
                    card_count += 1
            if idx == 2 and chosen_diag is not None and not any(
                str(k.get("type") or "").lower() in _ALLOWED_V18_DIAGRAMS for k in kept
            ):
                chosen_diag["end"] = 0.86
                kept.append(chosen_diag)
            if (
                in_live_episodes
                and shot_is_geo_only
                and idx > 0
                and photo_count == 0
                and not bool(sh.get("suppress_auto_photo"))
                and not is_serious_shot
                and allow_wiki_fallback
                and _select_ref_photo is not None
                and not any(str(k.get("type") or "").lower() in _ALLOWED_V18_DIAGRAMS for k in kept)
                and ep_auto_photos < 2
                and str(sh.get("id") or "") not in bk_landmark_shots
                and (idx - last_photo_idx) >= 2
                and folder is not None
            ):
                try:
                    photo_rec = _select_ref_photo(
                        folder, sh, map_layer=map_layer, used_urls=ep_used_photo_urls, allow_network=True,
                    )
                except Exception:
                    photo_rec = None
                if isinstance(photo_rec, dict) and str(photo_rec.get("path") or "").strip():
                    kept.append({
                        "type": "documentary_photo_callout",
                        "path": photo_rec["path"],
                        "credit": str(photo_rec.get("credit") or "Wikimedia Commons"),
                        "caption": "" if str(photo_rec.get("caption") or "").strip().lower().startswith("file:") else str(photo_rec.get("caption") or ""),
                        "license": str(photo_rec.get("license") or "Wikimedia Commons"),
                        "source_url": str(photo_rec.get("source_url") or ""),
                        "x": 0.25,
                        "y": 0.355,
                        "width": 0.50,
                        "box_height": 0.24,
                        "aspect": 0.58,
                        "compose_style": "archival_polaroid",
                        "in_video_attribution": True,
                        "needs_illustrative_label": bool(photo_rec.get("needs_illustrative_label", False)),
                        "role_badge": "ẢNH MINH HỌA" if photo_rec.get("needs_illustrative_label") else "",
                        "delay": sem_delay,
                        "reveal": 0.12,
                        "end": 0.88,
                    })
                    photo_count += 1
                    ep_auto_photos += 1
                    last_photo_idx = idx
            kept.extend(_build_voice_subtitles(str(sh.get("voice") or "")))
            sh["overlays"] = kept
        if idx > 0:
            tr = dict(sh.get("transition_in") or {})
            tr["kind"] = "hard_cut"
            tr.pop("duration_frames", None)
            sh["transition_in"] = tr

    audio = timeline.setdefault("audio", {})
    audio["bgm_gain_db"] = -11.5
    if str(bgm_policy.get("status") or prod_spec.get("bgm_status") or "").upper() == "BGM_PENDING":
        audio["bgm_status"] = "BGM_PENDING"
    shot_windows: dict[str, tuple[int, float, float]] = {}
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx+1:02d}")
        s0 = float(sh.get("start_frame", 0)) / fps
        s1 = max(s0 + 0.5, float(sh.get("end_frame", round((s0 + 1.0) * fps))) / fps)
        shot_windows[sid] = (idx, s0, s1)
    total_dur_s = shot_windows[str(shots[-1].get("id") or f"SHOT_{len(shots):02d}")][2] if shots else 0.0
    diag_offset_ratio = float((chosen_diag or {}).get("delay", 0.24))

    from engine.sfx_engine import _ORIGINAL_SFX_KIT_IDS

    existing_sfx = list(audio.get("sfx_events") or [])
    has_authored_orig_sfx = bool(
        sfx_policy.get("preserve_authored_sfx")
        or prod_spec.get("preserve_authored_sfx")
        or any(str(c or "").strip() in _ORIGINAL_SFX_KIT_IDS for sh in shots for c in (sh.get("sfx") or []))
        or any(
            isinstance(ev, dict)
            and (ev.get("preserve_authored") or str(ev.get("cue") or "").strip() in _ORIGINAL_SFX_KIT_IDS)
            for ev in existing_sfx
        )
    )
    if has_authored_orig_sfx:
        # Respect authored original_sfx cues without replacing with generic soft_pop/marimba_accent
        preserved_sfx: list[dict[str, Any]] = []
        for ev in existing_sfx:
            if not isinstance(ev, dict):
                continue
            ev_c = dict(ev)
            ev_c["preserve_authored"] = True
            ev_c["gain_db"] = round(min(float(ev_c.get("gain_db", -8.0)), -7.5), 2)
            preserved_sfx.append(ev_c)
        audio["sfx_events"] = preserved_sfx
    else:
        if not existing_sfx:
            # Generate beat-synced SFX markers aligned strictly to visual cuts, camera phase B, and V18 diagram reveals
            cues = ("soft_pop", "soft_swoosh", "soft_pop", "marimba_accent", "tiny_chime", "soft_swoosh")
            for idx, sh in enumerate(shots):
                sid = str(sh.get("id") or f"SHOT_{idx+1:02d}")
                _, s0, s1 = shot_windows[sid]
                dur_s = s1 - s0
                if idx == 0:
                    anchor = round(min(max(1.15, (max(1.0, dur_s - 0.62)) * 0.44), 2.15), 3) if dur_s >= 2.2 else round(s0 + dur_s * 0.48, 3)
                elif idx == 2 and chosen_diag is not None:
                    anchor = round(s0 + diag_offset_ratio * dur_s, 3)
                else:
                    anchor = round(s0 + 0.48 * dur_s, 3)
                existing_sfx.append({
                    "shot_id": sid,
                    "cue": cues[idx % len(cues)],
                    "at_seconds": anchor,
                    "event_type": "evidence_reveal" if (idx == 2 and chosen_diag is not None) else ("narrative_accent" if idx else "hook_beat"),
                    "role": "foreground_accent" if idx % 2 == 0 else "transition",
                    "gain_db": -8.0 if idx % 2 == 0 else -9.0,
                    "_priority": 100 - idx * 5,
                })

        for ev in existing_sfx:
            if not isinstance(ev, dict):
                continue
            sid = str(ev.get("shot_id") or "")
            win = shot_windows.get(sid)
            if win is not None:
                idx, s0, s1 = win
                dur_s = s1 - s0
                ev_type = str(ev.get("event_type") or "")
                role = str(ev.get("role") or "")
                if ev_type == "pre_climax_riser":
                    ev["cue"] = "tiny_chime"
                    ev["at_seconds"] = round(max(s0 + 0.35, total_dur_s - 1.35), 3)
                elif role == "transition" and idx > 0:
                    if str(ev.get("cue") or "") == "whoosh":
                        ev["cue"] = "soft_swoosh"
                    ev["at_seconds"] = round(s0, 3)
                elif role == "foreground_accent":
                    if idx == 0 and float(ev.get("at_seconds", 0.0)) < 0.12:
                        hook_end_est = max(1.0, dur_s - 0.62) if dur_s > 3.8 else dur_s
                        hook_split = round(s0 + min(max(1.15, hook_end_est * 0.44), 2.15), 3) if hook_end_est >= 2.2 else round(s0 + hook_end_est * 0.48, 3)
                        ev["at_seconds"] = hook_split
                        ev["cue"] = "soft_pop"
                    elif idx == 2 and chosen_diag is not None:
                        ev["at_seconds"] = round(s0 + diag_offset_ratio * dur_s, 3)
                        if str(ev.get("cue") or "") in ("pop", "soft_pop"):
                            ev["cue"] = "marimba_accent"
                    elif ev_type in ("badge_reveal", "narrative_accent", "evidence_reveal"):
                        ev["at_seconds"] = round(s0 + 0.48 * dur_s, 3)
            ev["gain_db"] = round(min(float(ev.get("gain_db", -8.5)), -8.0), 2)
        audio["sfx_events"] = schedule_preset_compliant_sfx(existing_sfx, preset)


def prepare_3d_styled_timeline(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    folder: Path,
    apply_base_preset_fn,
) -> dict[str, Any]:
    """Validate rights, stage domain GLBs, apply active style rhythm, and prep 3D timeline."""
    ep_id = str(timeline.get("episode_id") or folder.name)
    policy = validate_timeline_geospatial_policy(timeline, preset, folder=folder)

    if _is_chokepoint_cutaway_archetype(timeline, folder):
        from engine.editorial_policy import load_preset
        from engine.sfx_engine import materialize_episode_sfx

        registry = load_approved_registry(ROOT / "assets" / "3d" / "registry.json")
        policy.validate_entity_asset(registry["vebay_container_ship_generic_400m"], intended_role="hero")
        policy.validate_entity_asset(registry["vebay_container_ship_generic_lod_low"], intended_role="background")

        base_preset = copy.deepcopy(load_preset("vebay_master"))
        base_ov = base_preset.setdefault("overlay_profile", {})
        base_ov["enable_crawled_photos"] = False
        base_ov["max_photos_per_episode"] = 0
        styled = apply_base_preset_fn(timeline, base_preset, folder)
        preset_name = str(preset["name"])
        styled["preset_config"] = copy.deepcopy(preset)
        styled["output_suffix"] = f"_{preset_name}"
        styled["enable_3d_entities"] = True
        styled["enable_cinematic_map"] = bool(preset.get("enable_cinematic_map", True))
        if preset.get("country_identity"):
            styled["country_identity"] = copy.deepcopy(preset["country_identity"])
        if preset.get("map_visuals"):
            styled["map_visuals"] = copy.deepcopy(preset["map_visuals"])
        polish_malacca_3d_timeline(styled, preset)

        shots_3d = list(styled.get("shots") or [])
        audio_3d = styled.setdefault("audio", {})
        sfx_events_3d = list(audio_3d.get("sfx_events") or [])
        if len(shots_3d) >= 3:
            fps_3d = max(1, int(styled.get("fps") or 60))
            s3 = shots_3d[2]
            sfx_events_3d = [
                e for e in sfx_events_3d
                if not (e.get("shot_id") == s3.get("id") and e.get("event_type") == "badge_reveal")
            ]
            if not any(e.get("shot_id") == s3.get("id") and e.get("event_type") == "evidence_reveal" for e in sfx_events_3d):
                at_s = (float(s3["start_frame"]) + 0.24 * float(s3["end_frame"] - s3["start_frame"])) / fps_3d
                sfx_events_3d.append({
                    "shot_id": str(s3["id"]),
                    "cue": "soft_pop",
                    "at_seconds": round(at_s, 3),
                    "event_type": "evidence_reveal",
                    "role": "foreground_accent",
                    "gain_db": -5.5,
                })
                s3_cues = list(s3.get("sfx") or [])
                if "soft_pop" not in s3_cues:
                    s3_cues.append("soft_pop")
                    s3["sfx"] = s3_cues
            audio_3d["sfx_events"] = sfx_events_3d
            materialize_episode_sfx(folder, {str(e["cue"]) for e in sfx_events_3d}, ROOT)
        styled["entity3d_plan"] = compile_malacca_entity3d_plan(
            styled,
            preset,
            episode_id=str(styled.get("episode_id") or folder.name),
        ).to_dict()
        return styled

    map_only = is_map_only_episode(timeline, folder)
    prod_spec = dict(timeline.get("production_spec") or {}) if isinstance(timeline.get("production_spec"), dict) else {}
    if not prod_spec and folder is not None:
        cfg_path = Path(folder) / "episode_config.json"
        if cfg_path.is_file():
            try:
                cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
                if isinstance(cfg_data.get("production_spec"), dict):
                    prod_spec = dict(cfg_data["production_spec"])
                    timeline["production_spec"] = copy.deepcopy(prod_spec)
            except Exception:
                pass
    crawl_policy = dict(prod_spec.get("crawl_policy") or {}) if isinstance(prod_spec.get("crawl_policy"), dict) else {}
    allow_wiki_fallback = bool(crawl_policy.get("allow_wikimedia_fallback", prod_spec.get("allow_wikimedia_fallback", True)))
    if bool(prod_spec.get("map_only_mode")) or str(prod_spec.get("visual_mode") or "").upper() == "MAP_ONLY":
        map_only = True

    if not map_only:
        synthesize_contextual_entity_3d_schedule(timeline, folder)
    domain = classify_3d_domain(timeline, folder)
    prof = DOMAIN_PROFILES[domain]
    if not map_only:
        schedule_items = [
            x for x in ((timeline.get("scene") or {}).get("entity_3d_schedule") or [])
            if isinstance(x, dict)
        ]
        shot_map_local = {
            str(s.get("id") or f"SHOT_{i + 1:02d}"): s
            for i, s in enumerate(timeline.get("shots") or [])
            if isinstance(s, dict)
        }
        scenery_keys: list[str] = []
        for s_item in schedule_items:
            s_dom = str(s_item.get("domain") or "").lower()
            if s_dom not in _SCENERY_ELIGIBLE_DOMAINS:
                continue
            sc_text = " ".join(
                f"{(shot_map_local.get(str(sid)) or {}).get('voice', '')} "
                f"{(shot_map_local.get(str(sid)) or {}).get('popup', '')} "
                f"{(shot_map_local.get(str(sid)) or {}).get('visual', '')}"
                for sid in (s_item.get("shot_ids") or [])
            )
            c_pts = [
                p for p in (s_item.get("corridor_points") or [])
                if isinstance(p, (list, tuple)) and len(p) >= 2
            ]
            lat0 = float(c_pts[0][1]) if c_pts else 15.0
            for sk in _pick_scenery_keys_for_shot(sc_text, lat0):
                if sk not in scenery_keys:
                    scenery_keys.append(sk)
        stage_ids: list[str] = []
        for dom in [domain, *(str(s.get("domain") or "").lower() for s in schedule_items), *scenery_keys]:
            p_cfg = DOMAIN_PROFILES.get(dom)
            if not p_cfg:
                continue
            for key in ("hero_asset_id", "low_asset_id"):
                aid = p_cfg[key]
                if aid not in stage_ids:
                    stage_ids.append(aid)
        from engine.entity_3d.blocky_kit import blocky_stage_asset_ids
        for aid in blocky_stage_asset_ids(timeline, schedule_items):
            if aid not in stage_ids:
                stage_ids.append(aid)
        stage_episode_3d_assets(
            folder,
            asset_ids=stage_ids,
            policy=policy,
        )

    from engine.editorial_policy import load_preset

    base_source = (
        copy.deepcopy(load_preset("vebay_master"))
        if str(preset.get("name")) == "vebay_v23_3d"
        else copy.deepcopy(preset)
    )
    base_source["enable_3d_entities"] = False
    base_ov = base_source.setdefault("overlay_profile", {})
    preset_ov = dict(preset.get("overlay_profile") or {})
    if "enable_crawled_photos" in preset_ov:
        base_ov["enable_crawled_photos"] = bool(preset_ov.get("enable_crawled_photos"))
    if "max_photos_per_episode" in preset_ov:
        base_ov["max_photos_per_episode"] = int(preset_ov.get("max_photos_per_episode") or 0)
    if "rich_media_enrichment" in preset_ov:
        base_ov["rich_media_enrichment"] = bool(preset_ov.get("rich_media_enrichment"))
    if not allow_wiki_fallback:
        base_ov["enable_crawled_photos"] = False
        base_ov["max_photos_per_episode"] = 0

    authored_extras_by_shot = {
        str(sh.get("id") or f"SHOT_{idx+1:02d}"): [
            copy.deepcopy(ov)
            for ov in (sh.get("overlays") or [])
            if isinstance(ov, dict)
            and (
                str(ov.get("type") or "").lower() in {"meme_asset", "documentary_photo_callout", "reference_photo", "editorial_stat_hero", "data_callout", "corridor_compare_banner"}
                or ov.get("preserve_3d") is True
            )
        ]
        for idx, sh in enumerate(timeline.get("shots") or [])
    }

    styled = apply_base_preset_fn(timeline, base_source, folder)
    preset_cfg = copy.deepcopy(preset)
    preset_cfg["enable_3d_entities"] = not map_only
    styled["preset_config"] = preset_cfg
    styled["output_suffix"] = f"_{preset['name']}"
    styled["enable_3d_entities"] = not map_only
    styled["enable_cinematic_map"] = True
    styled["entity3d_domain"] = domain
    styled["map_only_3d_globe"] = bool(map_only)
    if prod_spec and not isinstance(styled.get("production_spec"), dict):
        styled["production_spec"] = copy.deepcopy(prod_spec)

    for sh in styled.get("shots") or []:
        sid = str(sh.get("id") or "")
        extras = authored_extras_by_shot.get(sid) or []
        if extras:
            cur_ovs = list(sh.get("overlays") or [])
            for ex in extras:
                ex_t = str(ex.get("type") or "").lower()
                stat_family = {"editorial_stat_hero", "data_callout"}
                has_match = any(
                    (str(c.get("type") or "").lower() in stat_family if ex_t in stat_family else str(c.get("type") or "").lower() == ex_t)
                    for c in cur_ovs
                )
                if not has_match:
                    cur_ovs.append(ex)
            sh["overlays"] = cur_ovs

    # Sync regional map framing around circular corridor midpoint so NASA GIBS tiles prefetch cleanly
    inferred_pts = _extract_corridor_waypoints(styled, folder)
    if inferred_pts:
        sm_pts = _dense_chaikin([[p[0], p[1]] for p in inferred_pts], passes=2)
        ar_pts, ar_cum, ar_len = _build_arc_table(sm_pts)
        mid_pt = sample_spline_at_distance(ar_pts, ar_cum, max(1000.0, ar_len) * 0.5)
        cx = ((float(mid_pt["lon"]) + 180.0) % 360.0) - 180.0
        cy = float(mid_pt["lat"])
        ml = styled.setdefault("scene", {}).setdefault("map_layer", {})
        label_map = _country_label_coords()
        countries_ml = [c for c in (ml.get("countries") or []) if isinstance(c, dict)]

        def _make_box(bx_lon: float, bx_lat: float) -> dict[str, float]:
            l_half = 7.5 if abs(bx_lat) >= 46.0 else 5.0
            a_half = 11.5 if abs(bx_lat) >= 46.0 else 8.0
            lon_c = max(-179.5 + l_half, min(179.5 - l_half, bx_lon))
            lat_c = max(-84.0 + a_half, min(84.0 - a_half, bx_lat))
            return {
                "lon_min": round(lon_c - l_half, 3),
                "lon_max": round(lon_c + l_half, 3),
                "lat_min": round(lat_c - a_half, 3),
                "lat_max": round(lat_c + a_half, 3),
            }

        corridor_box = _make_box(cx, cy)
        ml_shots = ml.setdefault("shots", {})
        sched_by_shot: dict[str, dict[str, Any]] = {}
        for item in ((styled.get("scene") or {}).get("entity_3d_schedule") or []):
            if isinstance(item, dict):
                for sid_s in (item.get("shot_ids") or []):
                    sched_by_shot[str(sid_s)] = item
        if isinstance(ml_shots, dict):
            for sid, scam in list(ml_shots.items()):
                if not isinstance(scam, dict):
                    continue
                if scam.get("preserve_framing") is True and isinstance(scam.get("framing_start") or scam.get("framing"), dict):
                    fr_keep = dict(scam.get("framing_start") or scam.get("framing"))
                    scam["framing_start"] = fr_keep
                    scam["framing_end"] = dict(scam.get("framing_end") or fr_keep)
                    continue
                tx, ty = cx, cy
                matched_c = next((c for c in countries_ml if str(c.get("reveal_shot") or "") == sid), None)
                matched_sch = sched_by_shot.get(sid)
                if matched_sch is not None and (matched_sch.get("corridor_points") or []):
                    s_cpts = matched_sch["corridor_points"]
                    mid_c = s_cpts[len(s_cpts) // 2]
                    tx, ty = ((float(mid_c[0]) + 180.0) % 360.0) - 180.0, float(mid_c[1])
                    shot_box = {
                        "lon_min": round(tx - 3.6, 3),
                        "lon_max": round(tx + 3.6, 3),
                        "lat_min": round(ty - 5.4, 3),
                        "lat_max": round(ty + 5.4, 3),
                    }
                    scam["projection"] = "equirectangular"
                    scam["framing_start"] = dict(shot_box)
                    scam["framing_end"] = dict(shot_box)
                    scam["center_lon"] = round(tx, 4)
                    scam["center_lat"] = round(ty, 4)
                    continue
                if matched_c is not None:
                    iso = str(matched_c.get("iso_a3") or "").upper()
                    if iso == "VNM":
                        tx, ty = 109.2, 15.0
                    else:
                        mx = matched_c.get("label_lon") or matched_c.get("flag_lon")
                        my = matched_c.get("label_lat") or matched_c.get("flag_lat")
                        if not (isinstance(mx, (int, float)) and isinstance(my, (int, float))) and iso in label_map:
                            mx, my = label_map[iso]
                        if isinstance(mx, (int, float)) and isinstance(my, (int, float)):
                            tx = ((float(mx) + 180.0) % 360.0) - 180.0
                            ty = float(my)
                if matched_c is not None and str(matched_c.get("iso_a3") or "").upper() == "VNM":
                    shot_box = {"lon_min": 102.8, "lon_max": 115.6, "lat_min": 8.0, "lat_max": 23.6}
                else:
                    shot_box = _make_box(tx, ty)
                scam["projection"] = "equirectangular"
                scam["framing_start"] = dict(shot_box)
                scam["framing_end"] = dict(corridor_box if matched_c is None else shot_box)
                scam["center_lon"] = round(tx, 4)
                scam["center_lat"] = round(ty, 4)

    polish_generalized_3d_timeline(styled, preset_cfg, folder=folder)
    styled["entity3d_plan"] = compile_generalized_entity3d_plan(
        styled,
        preset_cfg,
        folder=folder,
        episode_id=ep_id,
    )
    sync_map_layer_shots_to_camera_plan(styled)
    return styled


def sync_map_layer_shots_to_camera_plan(timeline: dict[str, Any]) -> None:
    """Align scene.map_layer.shots framings with compiled camera_plan so GIBS Level-8 tiles cover every shot."""
    e3d = timeline.get("entity3d_plan")
    if not isinstance(e3d, dict):
        return
    cam_shots = list(e3d.get("camera_plan") or [])
    if not cam_shots:
        return
    ml = (timeline.setdefault("scene", {})).setdefault("map_layer", {})
    if not isinstance(ml, dict):
        return
    ml_shots = ml.setdefault("shots", {})
    if not isinstance(ml_shots, dict):
        return
    countries_ml = [c for c in (ml.get("countries") or []) if isinstance(c, dict)]
    vnm_reveal_shots = {
        str(c.get("reveal_shot") or "")
        for c in countries_ml
        if str(c.get("iso_a3") or "").upper() == "VNM" and str(c.get("reveal_shot") or "")
    }

    def _norm_lon(val: Any) -> float:
        return ((float(val) + 180.0) % 360.0) - 180.0

    def _box(bx_lon: float, bx_lat: float) -> dict[str, float]:
        l_half = 7.5 if abs(bx_lat) >= 46.0 else 5.0
        a_half = 11.5 if abs(bx_lat) >= 46.0 else 8.0
        lon_c = max(-179.5 + l_half, min(179.5 - l_half, bx_lon))
        lat_c = max(-84.0 + a_half, min(84.0 - a_half, bx_lat))
        return {
            "lon_min": round(lon_c - l_half, 3),
            "lon_max": round(lon_c + l_half, 3),
            "lat_min": round(lat_c - a_half, 3),
            "lat_max": round(lat_c + a_half, 3),
        }

    for sp in cam_shots:
        if not isinstance(sp, dict):
            continue
        sid = str(sp.get("shot_id") or "")
        beats = [b for b in (sp.get("camera_beats") or []) if isinstance(b, dict)]
        if not sid or not beats:
            continue
        scam = ml_shots.setdefault(sid, {})
        if not isinstance(scam, dict) or scam.get("preserve_framing") is True:
            continue

        b_first = beats[0]
        b_last = beats[-1]
        if b_first.get("lon") is None or b_first.get("lat") is None:
            continue
        lon0 = _norm_lon(b_first["lon"])
        lat0 = max(-84.0, min(84.0, float(b_first["lat"])))
        raw_lon1 = b_last.get("end_lon") if b_last.get("end_lon") is not None else b_last.get("lon", lon0)
        raw_lat1 = b_last.get("end_lat") if b_last.get("end_lat") is not None else b_last.get("lat", lat0)
        lon1 = _norm_lon(raw_lon1)
        lat1 = max(-84.0, min(84.0, float(raw_lat1)))

        all_lons: list[float] = [lon0, lon1]
        all_lats: list[float] = [lat0, lat1]
        min_lon, min_lat = lon0, lat0
        min_rng = float("inf")
        for b in beats:
            for lo_k, la_k, rg_k in (("lon", "lat", "range_m"), ("end_lon", "end_lat", "end_range_m")):
                if b.get(lo_k) is not None and b.get(la_k) is not None:
                    b_lo = _norm_lon(b[lo_k])
                    b_la = max(-84.0, min(84.0, float(b[la_k])))
                    all_lons.append(b_lo)
                    all_lats.append(b_la)
                    rg_val = float(b.get(rg_k) or b.get("range_m") or 2_500_000.0)
                    if rg_val < min_rng:
                        min_rng = rg_val
                        min_lon = b_lo
                        min_lat = b_la
        lo_min, lo_max = min(all_lons), max(all_lons)
        la_min, la_max = min(all_lats), max(all_lats)

        scam["projection"] = "equirectangular"
        if sid in vnm_reveal_shots and 98.0 <= min_lon <= 120.0 and 4.0 <= min_lat <= 26.0:
            vnm_box = {"lon_min": 102.8, "lon_max": 115.6, "lat_min": 8.0, "lat_max": 23.6}
            scam["framing_start"] = dict(vnm_box)
            scam["framing_end"] = dict(vnm_box)
            scam["center_lon"] = 109.2
            scam["center_lat"] = 15.0
        elif abs(lo_max - lo_min) <= 75.0 and abs(la_max - la_min) <= 60.0:
            s_lo = lo_min if lon0 <= lon1 else lo_max
            e_lo = lo_max if lon0 <= lon1 else lo_min
            s_la = la_min if lat0 <= lat1 else la_max
            e_la = la_max if lat0 <= lat1 else la_min
            scam["framing_start"] = _box(s_lo, s_la)
            scam["framing_end"] = _box(e_lo, e_la)
            scam["center_lon"] = round((s_lo + e_lo) * 0.5, 4)
            scam["center_lat"] = round((s_la + e_la) * 0.5, 4)
        else:
            focus_box = _box(min_lon, min_lat)
            scam["framing_start"] = dict(focus_box)
            scam["framing_end"] = dict(focus_box)
            scam["center_lon"] = round(min_lon, 4)
            scam["center_lat"] = round(min_lat, 4)
            # Keep global-transit beats outside primary box >= 6,200 km so Level-4 base tiles stay <= 3.74x
            transit_times: list[tuple[float, float]] = []
            for b in beats:
                b_s0 = float(b.get("start_s") or 0.0)
                b_s1 = float(b.get("end_s") or b_s0)
                far_start = False
                if b.get("lon") is not None and b.get("lat") is not None:
                    d_lo0 = abs(((_norm_lon(b["lon"]) - min_lon + 540.0) % 360.0) - 180.0)
                    d_la0 = abs(float(b["lat"]) - min_lat)
                    if d_lo0 > 10.0 or d_la0 > 10.0:
                        far_start = True
                        b["range_m"] = max(6_200_000.0, float(b.get("range_m") or 6_200_000.0))
                far_end = False
                if b.get("end_lon") is not None and b.get("end_lat") is not None:
                    d_lo1 = abs(((_norm_lon(b["end_lon"]) - min_lon + 540.0) % 360.0) - 180.0)
                    d_la1 = abs(float(b["end_lat"]) - min_lat)
                    if d_lo1 > 10.0 or d_la1 > 10.0:
                        far_end = True
                        b["end_range_m"] = max(6_200_000.0, float(b.get("end_range_m") or b.get("range_m") or 6_200_000.0))
                if far_start or far_end:
                    transit_times.append((b_s0 - 0.02, b_s1 + 0.02))
            if transit_times:
                for kf in (e3d.get("camera_beats") or []):
                    if isinstance(kf, dict) and kf.get("time_s") is not None:
                        kt = float(kf["time_s"])
                        if any(t0 <= kt <= t1 for t0, t1 in transit_times):
                            kf["range_m"] = max(6_200_000.0, float(kf.get("range_m") or 6_200_000.0))


def _finalize_generalized_entity3d_plan(
    *,
    timeline: dict[str, Any],
    preset: dict[str, Any],
    ep_id: str,
    domain: str,
    assets_used: list[str],
    compiled_entities: list[dict[str, Any]],
    calipers: list[dict[str, Any]],
    camera_beats: list[dict[str, Any]],
    coastal_geometry: dict[str, Any],
    stage_effects: dict[str, Any],
    anchor_lon: float,
    anchor_lat: float,
    corridor_brg: float,
    total_len_m: float,
    route_points: list[list[float]],
    countries_list: list[dict[str, Any]],
    hook_split_s: float,
    label_coords: dict[str, tuple[float, float]],
    map_only_mode: bool = False,
) -> dict[str, Any]:
    """Assemble plan payload, run body/camera directors, and finalize stage trigger windows."""
    plan = {
        "schema": "vebay.entity3d-plan.v1",
        "episode_id": ep_id,
        "preset_name": str(preset.get("name") or "vebay_v23_3d"),
        "domain": domain,
        "map_only_mode": bool(map_only_mode),
        "in_video_attribution": bool(preset.get("in_video_attribution", False)),
        "assets": assets_used,
        "entities": compiled_entities,
        "calipers": calipers,
        "camera_beats": camera_beats,
        "coastal_geometry": coastal_geometry,
        "stage_effects": stage_effects,
    }
    from engine.entity_3d.body_shot_director import apply_body_director_to_3d_plan
    from engine.entity_3d.cinematic_camera_director import compile_cinematic_camera_plan

    body_applied = apply_body_director_to_3d_plan(timeline, plan, preset=preset)
    enriched_countries: list[dict[str, Any]] = []
    for c_item in countries_list:
        c_copy = dict(c_item)
        iso = str(c_copy.get("iso_a3") or "").upper()
        if iso in label_coords and not (isinstance(c_copy.get("label_lon"), (int, float)) and isinstance(c_copy.get("label_lat"), (int, float))):
            c_copy["label_lon"], c_copy["label_lat"] = label_coords[iso]
        enriched_countries.append(c_copy)

    corridor_info = {
        "anchor_lon": anchor_lon,
        "anchor_lat": anchor_lat,
        "corridor_brg": corridor_brg,
        "total_len_m": total_len_m,
        "route_points": route_points,
        "countries": enriched_countries,
    }
    compiled = compile_cinematic_camera_plan(timeline, body_applied, corridor_info)
    try:
        from engine.entity_3d.blocky_kit import orient_props_to_camera
        orient_props_to_camera(compiled if isinstance(compiled, dict) and compiled.get("entities") else plan)
    except Exception:
        pass
    cam_plan = compiled.get("camera_plan")
    cam_shots = cam_plan.get("shots") if isinstance(cam_plan, dict) else cam_plan
    first_cam_shot = cam_shots[0] if isinstance(cam_shots, list) and cam_shots and isinstance(cam_shots[0], dict) else {}
    hook_beats = first_cam_shot.get("camera_beats") or []
    if hook_beats and str(hook_beats[0].get("target_mode") or "") == "geo":
        b0_end = float(hook_beats[0].get("end_s") or hook_split_s)
        se = compiled.get("stage_effects") or {}
        for art in se.get("shockwave_arteries") or []:
            if isinstance(art, dict) and art.get("id") == "hook_route_trace":
                art["start_s"] = 0.04
                art["trigger_s"] = round(min(0.38, max(0.20, b0_end * 0.28)), 3)
                art["pill_end_s"] = round(max(0.75, b0_end - 0.12), 3)
                art["end_s"] = round(max(0.90, b0_end), 3)
        pt = se.get("pinch_target")
        if isinstance(pt, dict):
            pt["start_s"] = 0.08
            pt["end_s"] = round(max(0.90, b0_end - 0.08), 3)
    return compiled


def compile_generalized_entity3d_plan(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    *,
    folder: Path | None = None,
    episode_id: str | None = None,
) -> dict[str, Any]:
    """Compile generalized Entity3D movement, calipers, camera choreography, and stage HUD."""
    ep_id = str(episode_id or timeline.get("episode_id") or (folder.name if folder else ""))
    if _is_chokepoint_cutaway_archetype(timeline, folder):
        return compile_malacca_entity3d_plan(timeline, preset, episode_id=ep_id).to_dict()

    fps = max(1, int(timeline.get("fps") or 30))
    total_frames = max(1, int(timeline.get("total_frames") or 300))
    total_s = total_frames / float(fps)
    shots = list(timeline.get("shots") or [])

    map_only_plan = is_map_only_episode(timeline, folder)
    prod_spec = dict(timeline.get("production_spec") or {}) if isinstance(timeline.get("production_spec"), dict) else {}
    if not prod_spec and folder is not None:
        cfg_file = Path(folder) / "episode_config.json"
        if cfg_file.is_file():
            try:
                cfg_data = json.loads(cfg_file.read_text(encoding="utf-8"))
                if isinstance(cfg_data.get("production_spec"), dict):
                    prod_spec = dict(cfg_data["production_spec"])
            except Exception:
                pass
    if bool(prod_spec.get("map_only_mode")) or str(prod_spec.get("visual_mode") or "").upper() == "MAP_ONLY":
        map_only_plan = True

    if not map_only_plan:
        synthesize_contextual_entity_3d_schedule(timeline, folder)
    ml_map = (timeline.get("scene") or {}).get("map_layer") or {}
    ml_ed_map = (ml_map.get("shot_editorial") or {}) if isinstance(ml_map, dict) else {}
    sched_sids: set[str] = {
        str(_sid)
        for _sch in ((timeline.get("scene") or {}).get("entity_3d_schedule") or [])
        if isinstance(_sch, dict) and str(_sch.get("domain") or "").lower() in DOMAIN_PROFILES
        for _sid in (_sch.get("shot_ids") or [])
    }
    for _idx, _sh in enumerate(shots):
        _sid = str(_sh.get("id") or f"SHOT_{_idx + 1:02d}")
        if _sid not in sched_sids and isinstance(ml_ed_map, dict):
            _ml_ed = ml_ed_map.get(_sid)
            if isinstance(_ml_ed, dict) and isinstance(_ml_ed.get("camera_focus"), dict):
                _sh_ed = _sh.setdefault("editorial", {})
                if isinstance(_sh_ed, dict) and not isinstance(_sh_ed.get("camera_focus"), dict):
                    _sh_ed["camera_focus"] = copy.deepcopy(_ml_ed["camera_focus"])

    try:
        from engine.entity_3d.blocky_kit import inject_diorama_camera_focus
        inject_diorama_camera_focus(timeline, skip_shot_ids=sched_sids)
    except Exception:
        pass

    domain = str(timeline.get("entity3d_domain") or classify_3d_domain(timeline, folder))
    prof = DOMAIN_PROFILES[domain]

    raw_pts = _extract_corridor_waypoints(timeline, folder)
    # Build local hero travel spline cleanly via existing Chaikin curve + arc-length table
    smooth_pts = _dense_chaikin([[p[0], p[1]] for p in raw_pts], passes=2)
    pts, cum_m, raw_len_m = _build_arc_table(smooth_pts)
    total_len_m = max(1000.0, raw_len_m)
    mid_sample = sample_spline_at_distance(pts, cum_m, total_len_m * 0.5)
    anchor_lon = ((float(mid_sample["lon"]) + 180.0) % 360.0) - 180.0
    anchor_lat = float(mid_sample["lat"])
    corridor_brg = float(mid_sample["heading_deg"])

    if map_only_plan:
        shot_bounds_m: list[tuple[float, float]] = (
            [(float(s["start_frame"]) / fps, float(s["end_frame"]) / fps) for s in shots]
            if shots
            else [(0.0, total_s * 0.25), (total_s * 0.25, total_s * 0.65), (total_s * 0.65, total_s)]
        )
        countries_m = [c for c in (ml_map.get("countries") or []) if isinstance(c, dict)]
        label_coords_m = _country_label_coords()
        route_pts_m = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in raw_pts[:8]]
        s0_f, s1_f = shot_bounds_m[0]
        hk_dur = max(0.3, s1_f - s0_f)
        hk_split = (
            round(min(max(s0_f + 1.05, s0_f + hk_dur * 0.34), s1_f - 0.85), 4)
            if hk_dur >= 2.2
            else round(s0_f + hk_dur * 0.45, 4)
        )
        map_beats: list[dict[str, Any]] = []
        for idx_m, (ms0, ms1) in enumerate(shot_bounds_m):
            sh_m = shots[idx_m] if idx_m < len(shots) else {}
            ed_m = (sh_m.get("editorial") or {}) if isinstance(sh_m.get("editorial"), dict) else {}
            cf_m = sh_m.get("camera_focus") if isinstance(sh_m.get("camera_focus"), dict) else (
                ed_m.get("camera_focus") if isinstance(ed_m.get("camera_focus"), dict) else {}
            )
            m_lon = float(cf_m.get("lon", anchor_lon))
            m_lat = float(cf_m.get("lat", anchor_lat))
            m_rng = float(cf_m.get("range_m", 2_400_000.0))
            m_hdg = float(cf_m.get("heading_deg", (corridor_brg - 58.0 + idx_m * 42.0) % 360.0))
            m_pt = float(cf_m.get("pitch_deg", -46.0))
            map_beats.append({
                "beat_id": f"B{idx_m + 1}_MAP_OPEN",
                "intent": "regional_reveal",
                "t_norm": round(ms0 / total_s, 5),
                "time_s": round(ms0, 4),
                "lon": m_lon,
                "lat": m_lat,
                "target_mode": "geo",
                "range_m": round(m_rng, 1),
                "heading_deg": round(m_hdg % 360.0, 2),
                "pitch_deg": m_pt,
                "fov_deg": 44.0,
                "transition_type": "continuous" if idx_m == 0 else "match_cut",
                "hide_macro_badges": False,
            })
            t_hold_m = max(ms0 + 0.12, ms1 - 0.008) if idx_m < len(shot_bounds_m) - 1 else round(total_s, 4)
            map_beats.append({
                "beat_id": "B_END_HOLD" if idx_m == len(shot_bounds_m) - 1 else f"B{idx_m + 1}_MAP_HOLD",
                "intent": "hero_hold",
                "t_norm": round(t_hold_m / total_s, 5),
                "time_s": round(t_hold_m, 4),
                "lon": float(cf_m.get("end_lon", m_lon)),
                "lat": float(cf_m.get("end_lat", m_lat)),
                "target_mode": "geo",
                "range_m": round(float(cf_m.get("end_range_m", m_rng * 0.90)), 1),
                "heading_deg": round(float(cf_m.get("end_heading_deg", (m_hdg + 16.0) % 360.0)) % 360.0, 2),
                "pitch_deg": float(cf_m.get("end_pitch_deg", m_pt)),
                "fov_deg": 44.0,
                "transition_type": "continuous",
                "hide_macro_badges": False,
            })

        last_voice_m = str(shots[-1].get("voice") or "") if shots else ""
        forbid_routes = bool(prod_spec.get("forbid_epidemic_routes") or ml_map.get("forbid_epidemic_routes"))
        allow_arteries = (not forbid_routes) and bool(ml_map.get("routes"))
        arteries_m: list[dict[str, Any]] = []
        if allow_arteries and len(route_pts_m) >= 2:
            hk_trig = round(min(max(hk_split + 0.35, s1_f - 0.35), hk_split + 0.72), 3)
            arteries_m.append({
                "id": "hook_route_trace",
                "points": route_pts_m,
                "start_s": round(hk_split, 3),
                "trigger_s": hk_trig,
                "pill_end_s": round(max(hk_split + 1.0, s1_f - 0.14), 3),
                "end_s": round(max(hk_split + 1.1, s1_f - 0.08), 3),
                "pill_text": "",
            })
        stage_fx_m: dict[str, Any] = {
            "shockwave_arteries": arteries_m,
            "conclusion_banner": {
                "start_s": round(max(0.5, total_s - 1.35), 3),
                "end_s": round(total_s + 0.05, 3),
                "text": _short_headline(last_voice_m, 7) if last_voice_m else prof["conclusion_default"],
            },
        }
        return _finalize_generalized_entity3d_plan(
            timeline=timeline,
            preset=preset,
            ep_id=ep_id,
            domain=domain,
            assets_used=[],
            compiled_entities=[],
            calipers=[],
            camera_beats=map_beats,
            coastal_geometry={},
            stage_effects=stage_fx_m,
            anchor_lon=anchor_lon,
            anchor_lat=anchor_lat,
            corridor_brg=corridor_brg,
            total_len_m=total_len_m,
            route_points=route_pts_m,
            countries_list=countries_m,
            hook_split_s=hk_split,
            label_coords=label_coords_m,
            map_only_mode=True,
        )

    # Slice ultra-long corridors to crisp local showcase segments so Earth motion stays smooth (zero clutter)
    half_slice = (
        5200.0 if domain in ("maritime", "rail", "subsea") and total_len_m > 18000.0
        else (14000.0 if domain == "aviation" and total_len_m > 42000.0
              else (24000.0 if domain == "rocket" and total_len_m > 60000.0
                    else (32000.0 if domain == "space" and total_len_m > 90000.0 else None)))
    )
    if half_slice is not None:
        seg_start = max(0.0, total_len_m * 0.5 - half_slice)
        seg_end = min(total_len_m, total_len_m * 0.5 + half_slice)
    else:
        seg_start = 0.0
        seg_end = total_len_m

    hero_url = f"/episode/assets/3d/{prof['hero_asset_id']}.glb"
    low_url = f"/episode/assets/3d/{prof['low_asset_id']}.glb"

    def build_key_states(offset_m: float, alt_delta: float, speed_mul: float, is_hero: bool) -> list[dict[str, Any]]:
        samples = 65
        states: list[dict[str, Any]] = []
        raw_turns: list[float] = []
        raw_spls: list[dict[str, Any]] = []
        for i in range(samples):
            t_norm = i / (samples - 1)
            prog = t_norm * speed_mul
            dist = max(0.0, min(total_len_m, seg_start + offset_m + (seg_end - seg_start) * prog))
            spl = sample_spline_at_distance(pts, cum_m, dist)
            raw_spls.append(spl)
            raw_turns.append(float(spl.get("turn_delta_deg") or 0.0))

        # Inject gentle realistic sweep curve for aviation when showcase sub-segment is nearly straight
        max_abs_turn = max((abs(t) for t in raw_turns), default=0.0)
        for i in range(samples):
            t_norm = i / (samples - 1)
            spl = raw_spls[i]
            turn_delta = raw_turns[i]
            spl_lon = ((float(spl["lon"]) + 180.0) % 360.0) - 180.0
            spl_lat = float(spl["lat"])
            spl_hdg = float(spl["heading_deg"])
            if domain == "aviation" and max_abs_turn < 4.5:
                sweep = math.sin(t_norm * math.pi * 1.5)
                curve_lat_m = 4200.0 * math.sin(t_norm * math.pi)
                perp_brg = (spl_hdg + 90.0) % 360.0
                spl_lon, spl_lat = _offset_deg(spl_lon, spl_lat, perp_brg, curve_lat_m)
                spl_lon = ((spl_lon + 180.0) % 360.0) - 180.0
                spl_hdg = (spl_hdg + 16.0 * sweep) % 360.0
                turn_delta = 14.0 * math.cos(t_norm * math.pi * 1.5)

            roll_gain = 1.35 if domain == "aviation" else 0.16
            roll = max(-prof["max_roll_deg"], min(prof["max_roll_deg"], turn_delta * roll_gain))
            if domain == "rocket":
                pitch = 14.0 - 8.0 * t_norm
                speed_mps = 1450.0
                wake = {"length_m": 240.0, "width_m": 22.0, "opacity": 0.90}
            elif domain == "subsea":
                pitch = -4.5 if t_norm < 0.35 else 0.0
                speed_mps = 6.5
                wake = {"length_m": 180.0, "width_m": 22.0, "opacity": 0.82}
            elif domain == "aviation":
                pitch = 1.5 if t_norm < 0.25 else (0.5 * math.sin(t_norm * math.pi))
                speed_mps = 245.0
                wake = {"length_m": 320.0, "width_m": 28.0, "opacity": 0.86}
            elif domain == "space":
                pitch = 1.5
                speed_mps = 7600.0
                wake = {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0}
            elif domain == "rail":
                pitch = 0.0
                speed_mps = 88.0
                wake = wake_geometry_for_speed(20.0)
            else:
                pitch = 0.0
                speed_mps = 19.0
                wake = wake_geometry_for_speed(19.0)
            states.append({
                "t_norm": round(t_norm, 5),
                "time_s": round(t_norm * total_s, 4),
                "lon": round(spl_lon, 6),
                "lat": round(spl_lat, 6),
                "alt_m": round(float(prof["alt_m"]) + alt_delta, 2),
                "heading_deg": round(spl_hdg % 360.0, 3),
                "pitch_deg": round(pitch, 3),
                "roll_deg": round(roll, 3),
                "speed_mps": speed_mps,
                "wake": wake,
                "radar_deg": round((t_norm * 360.0 * 3.0) % 360.0, 2) if is_hero else 0.0,
            })
        return states

    hero_entity = {
        "entity_id": f"{domain.upper()}_HERO_01",
        "asset_id": prof["hero_asset_id"],
        "role": "hero",
        "domain": domain,
        "base_length_m": prof["base_length_m"],
        "lod_tier": "lod_hero",
        "model_url": hero_url,
        "low_lod_model_url": low_url,
        "scale_mode": "editorial_exaggerated",
        "motion_profile": f"{domain}_corridor_glide",
        "route_id": "PRIMARY_CORRIDOR",
        "start_s": 0.0,
        "end_s": round(total_s, 4),
        "waterline_alt_m": prof["alt_m"],
        "waterline_offset_m": 0.0,
        "max_roll_deg": prof["max_roll_deg"],
        "has_wake": domain in (_WATER_DOMAINS | _AIR_DOMAINS | {"rocket", "rail", "subsea"}),
        "has_contact_shadow": domain not in ("space", "rocket"),
        "key_states": build_key_states(0.0, 0.0, 1.0, True),
        "effects": {},
    }

    bg_offset = -1800.0 if domain in (_WATER_DOMAINS | {"rail", "subsea"}) else -0.14 * total_len_m
    bg_entity = {
        "entity_id": f"{domain.upper()}_BG_01",
        "asset_id": prof["low_asset_id"],
        "role": "background",
        "domain": domain,
        "base_length_m": prof["base_length_m"],
        "lod_tier": "lod_low",
        "model_url": low_url,
        "low_lod_model_url": low_url,
        "scale_mode": "editorial_exaggerated" if domain in (_GROUND_DIORAMA_DOMAINS | _AIR_DOMAINS | {"space", "rocket", "speedboat", "naval_vessel"}) else "physical",
        "motion_profile": f"{domain}_companion",
        "route_id": "PRIMARY_CORRIDOR",
        "start_s": 0.0,
        "end_s": round(total_s, 4),
        "waterline_alt_m": prof["alt_m"],
        "waterline_offset_m": 0.0,
        "max_roll_deg": prof["max_roll_deg"] * 0.8,
        "has_wake": domain in (_WATER_DOMAINS | _AIR_DOMAINS | {"rocket", "rail", "subsea"}),
        "has_contact_shadow": domain not in ("space", "rocket"),
        "key_states": build_key_states(bg_offset, 1200.0 if domain in _AIR_DOMAINS else 0.0, 0.96, False),
        "effects": {},
    }

    compiled_entities: list[dict[str, Any]] = [hero_entity, bg_entity]
    assets_used: list[str] = [prof["hero_asset_id"], prof["low_asset_id"]]
    schedule_cfg = [
        x for x in ((timeline.get("scene") or {}).get("entity_3d_schedule") or [])
        if isinstance(x, dict) and str(x.get("domain") or "").lower() in DOMAIN_PROFILES
    ]
    if schedule_cfg and shots:
        shot_win_map = {
            str(s.get("id") or f"SHOT_{i+1:02d}"): (
                float(s["start_frame"]) / fps,
                float(s["end_frame"]) / fps,
            )
            for i, s in enumerate(shots)
        }
        scheduled_list: list[dict[str, Any]] = []
        assets_used = []
        for s_idx, item in enumerate(schedule_cfg):
            s_dom = str(item["domain"]).lower()
            s_prof = DOMAIN_PROFILES[s_dom]
            s_ids = [str(x) for x in (item.get("shot_ids") or []) if str(x) in shot_win_map]
            if not s_ids:
                continue
            a_start = round(min(shot_win_map[x][0] for x in s_ids), 4)
            a_end = round(max(shot_win_map[x][1] for x in s_ids), 4)
            c_pts = [
                (float(p[0]), float(p[1]))
                for p in (item.get("corridor_points") or [])
                if isinstance(p, (list, tuple)) and len(p) >= 2
            ]
            if len(c_pts) < 2:
                c_pts = [(anchor_lon, anchor_lat), _offset_deg(anchor_lon, anchor_lat, corridor_brg, 6000.0)]
            sm_c = _dense_chaikin([[p[0], p[1]] for p in c_pts], passes=2)
            s_pts, s_cum, s_len = _build_arc_table(sm_c)
            s_len = max(120.0 if s_dom in _DIORAMA_CREATURE_DOMAINS else 200.0, s_len)
            s_alt = float(item.get("alt_m", s_prof["alt_m"]))
            if s_dom in _GROUND_DIORAMA_DOMAINS and (item.get("alt_m") is None or s_alt <= 8.2):
                s_alt = 8.2
            default_spd = (
                3.5 if s_dom in ("char_explorer", "char_worker")
                else (6.5 if s_dom == "wildlife_alligator"
                      else (30.0 if s_dom in _GROUND_ROAD_DOMAINS
                            else (48.0 if s_dom == "helicopter"
                                  else (220.0 if s_dom == "aviation"
                                        else (86.0 if s_dom == "rail"
                                              else (24.0 if s_dom == "speedboat" else 18.0))))))
            )
            s_speed = float(item.get("speed_mps", default_spd))
            k_states: list[dict[str, Any]] = []
            n_samp = 65
            for ki in range(n_samp):
                gt_norm = ki / (n_samp - 1)
                g_time = gt_norm * total_s
                u_win = max(0.0, min(1.0, (g_time - a_start) / max(0.25, a_end - a_start)))
                spl = sample_spline_at_distance(s_pts, s_cum, s_len * u_win)
                roll_v = max(-s_prof["max_roll_deg"], min(s_prof["max_roll_deg"], float(spl.get("turn_delta_deg") or 0.0) * (1.2 if s_dom in _AIR_DOMAINS else 0.2)))
                if s_dom == "aviation":
                    wake_v = {"length_m": 280.0, "width_m": 24.0, "opacity": 0.85}
                elif s_dom == "helicopter":
                    wake_v = {"length_m": 42.0, "width_m": 16.0, "opacity": 0.45}
                elif s_dom in _WATER_DOMAINS:
                    wake_v = wake_geometry_for_speed(s_speed)
                else:
                    wake_v = {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0}
                k_states.append({
                    "t_norm": round(gt_norm, 5),
                    "time_s": round(g_time, 4),
                    "lon": round(((float(spl["lon"]) + 180.0) % 360.0) - 180.0, 6),
                    "lat": round(float(spl["lat"]), 6),
                    "alt_m": round(s_alt + (1500.0 * math.sin(u_win * math.pi * 0.5) if (s_dom == "aviation" and s_alt > 500) else 0.0), 2),
                    "heading_deg": round(float(spl["heading_deg"]) % 360.0, 3),
                    "pitch_deg": 2.5 if s_dom == "aviation" else (-3.0 if s_dom == "helicopter" else 0.0),
                    "roll_deg": round(roll_v, 3),
                    "speed_mps": s_speed,
                    "wake": wake_v,
                    "radar_deg": round((gt_norm * 720.0) % 360.0, 2),
                })
            v_hero = str(item.get("hero_asset_id") or s_prof["hero_asset_id"])
            v_low = f"{v_hero}_lod_low" if item.get("hero_asset_id") else s_prof["low_asset_id"]
            for aid in (v_hero, v_low):
                if aid not in assets_used:
                    assets_used.append(aid)
            sched_ent = {
                "entity_id": str(item.get("entity_id") or f"{s_dom.upper()}_HERO_{s_idx+1:02d}"),
                "asset_id": v_hero,
                "role": "hero",
                "domain": s_dom,
                "base_length_m": float(item.get("base_length_m") or s_prof["base_length_m"]),
                "lod_tier": "lod_hero",
                "model_url": f"/episode/assets/3d/{v_hero}.glb",
                "low_lod_model_url": f"/episode/assets/3d/{v_low}.glb",
                "scale_mode": "editorial_exaggerated",
                "motion_profile": f"{s_dom}_scheduled_corridor",
                "route_id": f"SCHEDULED_{s_idx+1:02d}",
                "shot_ids": s_ids,
                "active_start_s": a_start,
                "active_end_s": a_end,
                "start_s": 0.0,
                "end_s": round(total_s, 4),
                "waterline_alt_m": s_alt,
                "waterline_offset_m": 0.0,
                "max_roll_deg": s_prof["max_roll_deg"],
                "has_wake": s_dom in (_WATER_DOMAINS | _AIR_DOMAINS | {"rocket", "rail", "subsea"}),
                "has_contact_shadow": s_dom not in ("space", "rocket"),
                "key_states": k_states,
                "effects": {},
            }
            if item.get("anim_clip"):
                sched_ent["anim_clip"] = str(item["anim_clip"])
            scheduled_list.append(sched_ent)
        if scheduled_list:
            shot_lookup = {str(s.get("id") or f"SHOT_{i + 1:02d}"): s for i, s in enumerate(shots)}
            scenery_props, scenery_asset_ids = _spawn_contextual_scenery_props(
                schedule_cfg,
                shot_lookup,
                shot_win_map,
                total_s,
                timeline=timeline,
            )
            for aid in scenery_asset_ids:
                if aid not in assets_used:
                    assets_used.append(aid)
            scheduled_list.extend(scenery_props)
            compiled_entities = scheduled_list
            hero_entity = next((e for e in scheduled_list if e.get("role") == "hero"), scheduled_list[0])

    # Blocky kit: landmark dioramas + blocky host avatar + explosions keyed off the script text
    if shots:
        from engine.entity_3d.blocky_kit import spawn_blocky_scene_props
        bk_win_map = {
            str(s.get("id") or f"SHOT_{i+1:02d}"): (float(s["start_frame"]) / fps, float(s["end_frame"]) / fps)
            for i, s in enumerate(shots)
        }
        occupied = {str(sid) for it in schedule_cfg for sid in (it.get("shot_ids") or [])}
        bk_ents, bk_ids = spawn_blocky_scene_props(timeline, bk_win_map, total_s, occupied_shots=occupied)
        if bk_ents:
            compiled_entities = list(compiled_entities) + bk_ents
            for aid in bk_ids:
                if aid not in assets_used:
                    assets_used.append(aid)

    # Steady-cut camera beats matching shot boundaries -> 0 guardrail_flags + crisp 3D parallax
    shot_bounds: list[tuple[float, float]] = []
    if shots:
        for s in shots:
            shot_bounds.append((float(s["start_frame"]) / fps, float(s["end_frame"]) / fps))
    else:
        shot_bounds = [(0.0, total_s * 0.25), (total_s * 0.25, total_s * 0.65), (total_s * 0.65, total_s)]

    map_layer = (timeline.get("scene") or {}).get("map_layer") or {}
    countries_list = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]

    label_coords = _country_label_coords()

    def _country_focus_for_shot(shot_id: str, fallback_lon: float, fallback_lat: float, base_range: float, weight: float = 0.86) -> tuple[float, float, float, bool]:
        matched = [c for c in countries_list if str(c.get("reveal_shot") or "") == shot_id]
        if not matched and shots and shot_id == str(shots[-1].get("id") or "") and countries_list:
            matched = [countries_list[-1]]
        for c in matched:
            iso = str(c.get("iso_a3") or "").upper()
            clon = c.get("label_lon") or c.get("flag_lon")
            clat = c.get("label_lat") or c.get("flag_lat")
            if not (isinstance(clon, (int, float)) and isinstance(clat, (int, float))) and iso in label_coords:
                clon, clat = label_coords[iso]
            if isinstance(clon, (int, float)) and isinstance(clat, (int, float)):
                dlon = ((float(clon) - fallback_lon + 540.0) % 360.0) - 180.0
                tlon = ((fallback_lon + dlon * weight + 540.0) % 360.0) - 180.0
                tlat = fallback_lat + (float(clat) - fallback_lat) * weight
                dist_m = _haversine_m(fallback_lon, fallback_lat, float(clon), float(clat))
                rng_adj = max(base_range, min(6_400_000.0, dist_m * 2.35)) if dist_m > 900_000.0 else base_range
                return (round(tlon, 4), round(tlat, 4), rng_adj, True)
        return (fallback_lon, fallback_lat, base_range, False)

    macro_range = (
        7_600_000.0
        if total_len_m > 4_800_000.0
        else (max(2_600_000.0, min(5_400_000.0, total_len_m * 1.4)) if domain in ("aviation", "space", "rocket") else 2_600_000.0)
    )
    close_range = float(prof["close_range_m"])
    caliper_range = float(prof["caliper_range_m"])

    camera_beats: list[dict[str, Any]] = []
    n_shots = len(shot_bounds)
    s0_first, s1_first = shot_bounds[0] if shot_bounds else (0.0, total_s * 0.25)
    hook_dur = max(0.3, s1_first - s0_first)
    hook_split_s = (
        round(min(max(s0_first + 1.05, s0_first + hook_dur * 0.34), s1_first - 0.85), 4)
        if hook_dur >= 2.2
        else round(s0_first + hook_dur * 0.45, 4)
    )
    for idx, (s0, s1) in enumerate(shot_bounds):
        dur = max(0.3, s1 - s0)
        shot_id_cur = str(shots[idx].get("id") or f"SHOT_{idx+1:02d}") if idx < len(shots) else f"SHOT_{idx+1:02d}"
        if idx == 0:
            # 2-beat Hook (0..~1.05s hero close-up -> match_cut to regional corridor + North-up country flag zoom-in)
            t_close_hold = round(max(s0 + 0.14, hook_split_s - 0.02), 4)
            hk_lon, hk_lat, hk_rng, _ = _country_focus_for_shot(shot_id_cur, anchor_lon, anchor_lat, macro_range * 0.52, weight=0.86)
            hook_pitch = -26.0 if prof["needs_coastal_stage"] else -34.0
            hook_pitch_drift = -25.0 if prof["needs_coastal_stage"] else -33.0
            enf_hook = bool(prof["needs_coastal_stage"])
            hook_hdg = round((corridor_brg - 18.0) % 360.0, 2)
            camera_beats.append({
                "beat_id": "B1_HOOK_CLOSE",
                "intent": "hero_establish",
                "t_norm": round(s0 / total_s, 5),
                "time_s": round(s0, 4),
                "lon": anchor_lon,
                "lat": anchor_lat,
                "target_mode": "hero_entity",
                "range_m": round(close_range * 1.15, 1),
                "heading_deg": hook_hdg,
                "pitch_deg": hook_pitch,
                "fov_deg": 42.0,
                "transition_type": "continuous",
                "hide_macro_badges": True,
                "hero_screen_target_frac": [0.18, 0.30],
                "enforce_hero_target_frac": enf_hook,
            })
            camera_beats.append({
                "beat_id": "B1_HOOK_CLOSE_DRIFT",
                "intent": "hero_push_in",
                "t_norm": round(t_close_hold / total_s, 5),
                "time_s": t_close_hold,
                "lon": anchor_lon,
                "lat": anchor_lat,
                "target_mode": "hero_entity",
                "range_m": round(close_range * 0.92, 1),
                "heading_deg": hook_hdg,
                "pitch_deg": hook_pitch_drift,
                "fov_deg": 42.0,
                "transition_type": "continuous",
                "hide_macro_badges": True,
                "hero_screen_target_frac": [0.18, 0.30],
                "enforce_hero_target_frac": enf_hook,
            })
            camera_beats.append({
                "beat_id": "B1B_REGION_PULLBACK",
                "intent": "regional_reveal",
                "t_norm": round(hook_split_s / total_s, 5),
                "time_s": hook_split_s,
                "lon": hk_lon,
                "lat": hk_lat,
                "target_mode": "geo",
                "range_m": round(hk_rng, 1),
                "heading_deg": 0.0,
                "pitch_deg": -76.0,
                "fov_deg": 44.0,
                "transition_type": "match_cut",
                "hide_macro_badges": False,
                "hero_screen_target_frac": [0.18, 0.30],
                "enforce_hero_target_frac": False,
            })
            # Lock end of Hook macro beat near end of SHOT_01 so SHOT_02 jump lands cleanly on frame 0
            t_hold = max(hook_split_s + 0.25, s1 - 0.008) if n_shots >= 2 else s1
            camera_beats.append({
                "beat_id": "B1_HOOK_HOLD",
                "intent": "hero_hold",
                "t_norm": round(t_hold / total_s, 5),
                "time_s": round(t_hold, 4),
                "lon": hk_lon,
                "lat": hk_lat,
                "target_mode": "geo",
                "range_m": round(hk_rng * 0.88, 1),
                "heading_deg": 0.0,
                "pitch_deg": -76.0,
                "fov_deg": 44.0,
                "transition_type": "continuous",
                "hide_macro_badges": False,
                "hero_screen_target_frac": [0.18, 0.30],
                "enforce_hero_target_frac": False,
            })
        elif idx == n_shots - 1 and n_shots >= 3:
            t_arr = round(s0, 4)
            po_lon, po_lat, po_rng, _ = _country_focus_for_shot(shot_id_cur, anchor_lon, anchor_lat, macro_range * 0.90, weight=0.86)
            camera_beats.append({
                "beat_id": f"B{idx+1}_PAYOFF_MACRO",
                "intent": "strategic_payoff",
                "t_norm": round(t_arr / total_s, 5),
                "time_s": t_arr,
                "lon": po_lon,
                "lat": po_lat,
                "target_mode": "geo",
                "range_m": round(po_rng, 1),
                "heading_deg": 0.0,
                "pitch_deg": -76.0,
                "fov_deg": 44.0,
                "transition_type": "match_cut",
                "hide_macro_badges": False,
                "hero_screen_target_frac": [0.16, 0.28],
                "enforce_hero_target_frac": False,
            })
        else:
            is_caliper_beat = (idx == min(2, max(1, n_shots - 2)))
            mode = "geo" if is_caliper_beat else "hero_entity"
            rng_m = caliper_range if is_caliper_beat else close_range
            hdg = (corridor_brg + (38.0 if idx % 2 == 1 else -44.0)) % 360.0
            pitch = -36.0 if domain in ("maritime", "rail", "subsea") else -52.0
            hero_mid_sample = hero_entity["key_states"][int(min(len(hero_entity["key_states"]) - 1, max(0, round(((s0 + s1) * 0.5 / total_s) * (len(hero_entity["key_states"]) - 1)))))]
            target_lon = float(hero_mid_sample["lon"]) if mode == "geo" else anchor_lon
            target_lat = float(hero_mid_sample["lat"]) if mode == "geo" else anchor_lat
            hide_badges_cur = True if is_caliper_beat else (domain in ("maritime", "rail", "subsea"))
            if not is_caliper_beat:
                s2_lon, s2_lat, s2_rng, has_s2_country = _country_focus_for_shot(shot_id_cur, target_lon, target_lat, max(rng_m, 3_600_000.0), weight=0.90)
                if has_s2_country:
                    mode = "geo"
                    target_lon, target_lat, rng_m = s2_lon, s2_lat, s2_rng
                    hdg = 0.0
                    pitch = -76.0
                    hide_badges_cur = False
            t_arr = round(s0, 4)
            camera_beats.append({
                "beat_id": f"B{idx+1}_HERO_TRACK",
                "intent": "hero_reveal",
                "t_norm": round(t_arr / total_s, 5),
                "time_s": t_arr,
                "lon": target_lon,
                "lat": target_lat,
                "target_mode": mode,
                "range_m": rng_m,
                "heading_deg": round(hdg, 2),
                "pitch_deg": pitch,
                "fov_deg": 44.0,
                "transition_type": "match_cut",
                "hide_macro_badges": hide_badges_cur,
                "hero_screen_target_frac": [0.22, 0.34],
                "enforce_hero_target_frac": bool(prof["needs_coastal_stage"]) and (not is_caliper_beat) and mode == "hero_entity",
            })
            t_hold = max(t_arr + 0.10, s1 - 0.008)
            camera_beats.append({
                "beat_id": f"B{idx+1}_HERO_HOLD",
                "intent": "hero_hold",
                "t_norm": round(t_hold / total_s, 5),
                "time_s": round(t_hold, 4),
                "lon": target_lon,
                "lat": target_lat,
                "target_mode": mode,
                "range_m": round(rng_m if mode == "geo" else rng_m * 0.96, 1),
                "heading_deg": round(hdg, 2),
                "pitch_deg": pitch,
                "fov_deg": 44.0,
                "transition_type": "continuous",
                "hide_macro_badges": hide_badges_cur,
                "hero_screen_target_frac": [0.22, 0.34],
                "enforce_hero_target_frac": False,
            })

    if not camera_beats or camera_beats[-1]["time_s"] < total_s - 0.05:
        last = dict(camera_beats[-1])
        last["beat_id"] = "B_END_HOLD"
        last["t_norm"] = 1.0
        last["time_s"] = round(total_s, 4)
        last["transition_type"] = "continuous"
        camera_beats.append(last)

    s1_end = shot_bounds[0][1] if shot_bounds else total_s * 0.25
    cal_idx = min(len(shot_bounds) - 1, 2 if len(shot_bounds) >= 3 else max(0, len(shot_bounds) - 1))
    cal_s0, cal_s1 = shot_bounds[cal_idx]
    span_km = max(1.0, round(total_len_m / 1000.0))
    hero_cal_mid = hero_entity["key_states"][int(min(len(hero_entity["key_states"]) - 1, max(0, round(((cal_s0 + cal_s1) * 0.5 / total_s) * (len(hero_entity["key_states"]) - 1)))))]
    cal_lon = float(hero_cal_mid["lon"])
    cal_lat = float(hero_cal_mid["lat"])
    # Keep caliper end-ticks neatly inside the 540x960 frame for the active camera range
    span_half_m = min(caliper_range * 0.24, max(450.0, total_len_m * 0.20))
    cal_a = _offset_deg(cal_lon, cal_lat, (corridor_brg - 90.0) % 360.0, span_half_m)
    cal_b = _offset_deg(cal_lon, cal_lat, (corridor_brg + 90.0) % 360.0, span_half_m)

    has_v18_shot3 = bool(timeline.get("shot3_v18_diagram")) or bool(schedule_cfg)
    if has_v18_shot3 or domain == "rocket":
        calipers = []
    else:
        calipers = [
            {
                "caliper_id": "CORRIDOR_SCALE_CALIPER",
                "shot_id": f"SHOT_{cal_idx+1:02d}",
                "anchor_lon": cal_lon,
                "anchor_lat": cal_lat,
                "point_a": [round(cal_a[0], 5), round(cal_a[1], 5)],
                "point_b": [round(cal_b[0], 5), round(cal_b[1], 5)],
                "alt_m": round(max(18.0, prof["alt_m"] * 0.9), 1),
                "channel_bearing_deg": round(corridor_brg, 2),
                "channel_width_m": round(span_half_m * 2.0, 1),
                "ship_length_m": prof["base_length_m"],
                "width_label": f"TUYẾN ~{span_km:,} KM".replace(",", "."),
                "ship_label": f"THỰC THỂ 3D · {int(prof['base_length_m'])} M",
                "start_s": round(cal_s0 + 0.15, 3),
                "end_s": round(max(cal_s0 + 1.0, cal_s1 - 0.12), 3),
            }
        ]

    payoff_start = shot_bounds[-1][0] if len(shot_bounds) >= 2 else max(0.0, total_s - 2.4)
    route_points = [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in raw_pts[:8]]
    if _haversine_m(route_points[0][0], route_points[0][1], route_points[-1][0], route_points[-1][1]) < 450_000.0:
        ext_a = _offset_deg(anchor_lon, anchor_lat, (corridor_brg + 180.0) % 360.0, 420_000.0)
        ext_b = _offset_deg(anchor_lon, anchor_lat, corridor_brg, 420_000.0)
        route_points = [[round(ext_a[0], 4), round(ext_a[1], 4)], [round(anchor_lon, 4), round(anchor_lat, 4)], [round(ext_b[0], 4), round(ext_b[1], 4)]]

    hook_voice = str(shots[0].get("voice") or "") if shots else ""
    last_voice = str(shots[-1].get("voice") or "") if shots else ""
    hook_popup = str((shots[0].get("authored_popup") or shots[0].get("popup") or "") if shots else "").strip()
    last_popup = str((shots[-1].get("authored_popup") or shots[-1].get("popup") or "") if shots else "").strip()
    shot1_has_hero = (not bool(schedule_cfg)) or any(
        "SHOT_01" in [str(x) for x in (it.get("shot_ids") or [])]
        for it in schedule_cfg
        if isinstance(it, dict)
    )
    last_has_overlay = bool(shots and (shots[-1].get("overlays") or []))
    hook_gate_end = round(max(0.85, min(s1_end - 0.16, hook_split_s - 0.08)), 3)
    pinch_start = round(min(s1_end - 0.50, hook_split_s + 0.02), 3)
    pinch_end = round(max(pinch_start + 0.65, s1_end - 0.12), 3)
    hook_trig = round(min(max(hook_split_s + 0.35, s1_end - 0.35), hook_split_s + 0.72), 3)
    stage_effects: dict[str, Any] = {
        "shockwave_arteries": [
            {
                "id": "hook_route_trace",
                "points": route_points,
                "start_s": round(hook_split_s, 3),
                "trigger_s": hook_trig,
                "pill_end_s": round(max(hook_split_s + 1.0, s1_end - 0.14), 3),
                "end_s": round(max(hook_split_s + 1.1, s1_end - 0.08), 3),
                "pill_text": "",
            },
            *(
                []
                if (schedule_cfg or any(bool(c.get("sovereignty_required")) for c in countries_list))
                else [
                    {
                        "id": "corridor_main",
                        "points": route_points,
                        "start_s": round(max(0.5, payoff_start - 0.15), 3),
                        "trigger_s": round(payoff_start + 0.18, 3),
                        "end_s": round(total_s + 0.05, 3),
                        "pill_text": "TUYẾN KẾT NỐI CHÍNH",
                    }
                ]
            ),
        ],
    }
    if shot1_has_hero:
        stage_effects["hook_gate"] = {
            "lon": anchor_lon,
            "lat": anchor_lat,
            "bearing_deg": round(corridor_brg, 2),
            "start_s": 0.0,
            "end_s": hook_gate_end,
            "label": hook_popup.upper()[:42] if hook_popup else (_short_headline(hook_voice, 6) if hook_voice else prof["hook_label"]),
        }
    if not last_has_overlay:
        stage_effects["conclusion_banner"] = {
            "start_s": round(max(0.5, total_s - 1.35), 3),
            "end_s": round(total_s + 0.05, 3),
            "text": last_popup.upper()[:46] if last_popup else (_short_headline(last_voice, 7) if last_voice else prof["conclusion_default"]),
        }
    if not countries_list:
        stage_effects["pinch_target"] = {
            "lon": anchor_lon,
            "lat": anchor_lat,
            "start_s": pinch_start,
            "end_s": pinch_end,
            "label": _short_headline(prof["hook_label"], 5),
        }
    if not has_v18_shot3 and domain == "rocket":
        stage_effects["cutaway_card"] = {
            "start_s": round(cal_s0 + 0.15, 3),
            "end_s": round(max(cal_s0 + 1.0, cal_s1 - 0.12), 3),
            "title": "ĐÀ PHÓNG XÍCH ĐẠO · +1.670 KM/H",
            "ship_note": "TÊN LỬA ĐẨY 3D · 64 M",
            "left_label": "VĨ ĐỘ 0°",
            "right_label": "LỰC QUAY MAX",
            "mid_label": "TĂNG TẢI QUỸ ĐẠO",
        }

    if schedule_cfg:
        merged_stage: dict[str, Any] = {
            "trench_ring": [],
            "trench_rings": [],
            "shoal_rings": [],
            "land_extrusions": [],
            "corridor_ribbons": [],
        }
        seen_c_keys: set[tuple[str, float, float]] = set()
        for s_idx, item in enumerate(schedule_cfg):
            s_dom = str(item.get("domain") or "").lower()
            if s_dom not in (_GROUND_DIORAMA_DOMAINS | _WATER_DOMAINS | {"rail", "subsea"}):
                continue
            c_pts = [
                (float(p[0]), float(p[1]))
                for p in (item.get("corridor_points") or [])
                if isinstance(p, (list, tuple)) and len(p) >= 2
            ]
            if len(c_pts) < 2:
                continue
            sm_c = _dense_chaikin([[p[0], p[1]] for p in c_pts], passes=2)
            s_pts_loc, s_cum_loc, s_len_loc = _build_arc_table(sm_c)
            mid_c = sample_spline_at_distance(s_pts_loc, s_cum_loc, max(200.0, s_len_loc) * 0.5)
            m_lon = ((float(mid_c["lon"]) + 180.0) % 360.0) - 180.0
            m_lat = float(mid_c["lat"])
            c_key = (s_dom, round(m_lon, 3), round(m_lat, 3))
            if c_key in seen_c_keys:
                continue
            seen_c_keys.add(c_key)
            sub_stage = _build_corridor_stage_geometry(
                m_lon,
                m_lat,
                float(mid_c["heading_deg"]),
                s_dom,
                spline_pts=s_pts_loc,
                id_prefix=f"SCH{s_idx+1}",
            )
            if not merged_stage.get("north_shore_point") and sub_stage.get("north_shore_point"):
                merged_stage["north_shore_point"] = sub_stage["north_shore_point"]
                merged_stage["south_shore_point"] = sub_stage["south_shore_point"]
            merged_stage["corridor_ribbons"].extend(sub_stage.get("corridor_ribbons") or [])
        coastal_geometry = _with_schematic_stage_meta(merged_stage) if merged_stage["corridor_ribbons"] else {}
    else:
        coastal_geometry = (
            _build_corridor_stage_geometry(anchor_lon, anchor_lat, corridor_brg, domain, spline_pts=pts)
            if prof["needs_coastal_stage"]
            else {}
        )

    return _finalize_generalized_entity3d_plan(
        timeline=timeline,
        preset=preset,
        ep_id=ep_id,
        domain=domain,
        assets_used=assets_used,
        compiled_entities=compiled_entities,
        calipers=calipers,
        camera_beats=camera_beats,
        coastal_geometry=coastal_geometry,
        stage_effects=stage_effects,
        anchor_lon=anchor_lon,
        anchor_lat=anchor_lat,
        corridor_brg=corridor_brg,
        total_len_m=total_len_m,
        route_points=route_points,
        countries_list=countries_list,
        hook_split_s=hook_split_s,
        label_coords=label_coords,
        map_only_mode=False,
    )
