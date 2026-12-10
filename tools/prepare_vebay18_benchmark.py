"""Prepare the 10 VEBAY 18.0 Benchmark Scenarios with verified assets, geography, and VieNeu-TTS audio."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.editorial_policy import load_preset
from engine.geographic_integrity import audit_geographic_integrity
from engine.sfx_engine import ensure_sfx_library, materialize_episode_sfx
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import synthesize_episode

TEMPLATE_EP = ROOT / "episodes" / "EP_QA10_01_JAPAN_KOREA"
PHOTO_CACHE = ROOT / "cache" / "vebay18_photos"
NE_SHA = "239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255"
NE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_admin_0_countries.geojson"
DISP_SHA = "9cafef8b7dfb6b164dc58f218f981f4ace9f716f6c03795d4c62d1ac9f3d50f5"
DISP_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_admin_0_disputed_areas.geojson"

SCENARIO_IDS = [
    "VEBAY_BENCH_01_TECTONIC",
    "VEBAY_BENCH_02_ARCTIC_FLIGHT",
    "VEBAY_BENCH_03_PANAMA",
    "VEBAY_BENCH_04_SHINKANSEN",
    "VEBAY_BENCH_05_ALASKA_RUSSIA",
    "VEBAY_BENCH_06_EL_NINO",
    "VEBAY_BENCH_07_DATELINE",
    "VEBAY_BENCH_08_CANAL_LOCK",
    "VEBAY_BENCH_09_COMPARISON",
    "VEBAY_BENCH_10_DOCUMENTARY",
]


def _caption(text: str, delay: float = 0.56, end: float = 0.96, top: float = 0.72) -> dict[str, Any]:
    return {
        "type": "semantic_caption",
        "text": text,
        "top": top,
        "delay": delay,
        "reveal": 0.10,
        "end": end,
        "transition_out": "hold",
        "style": {"mode": "editorial_documentary", "stroke_width_px": 3},
    }


def _hud(cur: int, total: int, label: str) -> dict[str, Any]:
    return {
        "type": "progress_hud",
        "current": cur,
        "total": total,
        "label": label,
        "delay": 0.02,
        "reveal": 0.08,
        "end": 0.98,
        "transition_out": "hold",
    }


def _country(iso: str, name: str, reveal_shot: str, visible_shots: list[str],
             border: list[int], fill: list[int], alpha: int = 56,
             reveal_start: float = 0.14, reveal_end: float = 0.65) -> dict[str, Any]:
    return {
        "id": f"{iso.lower()}_outline",
        "name": name,
        "iso_a3": iso,
        "source_id": "natural_earth_country",
        "fact_status": "verified",
        "reveal_shot": reveal_shot,
        "visible_shots": visible_shots,
        "reveal_start": reveal_start,
        "reveal_end": reveal_end,
        "persist_after_reveal": True,
        "border_color": border,
        "border_width": 3.2,
        "color": fill,
        "alpha": alpha,
    }


def _build_specs() -> dict[str, dict[str, Any]]:
    # Verified maritime routes (validated against Natural Earth 10m coastlines)
    panama_pts = [
        [-81.5, 11.2], [-79.95, 9.65], [-79.92, 9.36], [-79.88, 9.24],
        [-79.68, 9.10], [-79.58, 8.95], [-79.52, 8.75], [-79.40, 8.40],
        [-79.65, 7.60], [-80.40, 6.95], [-81.60, 6.80],
    ]
    nsr_pts = [
        [124.0, 31.2], [128.5, 34.0], [134.0, 39.5], [140.2, 45.7], [142.3, 45.75],
        [144.2, 45.65], [155.0, 48.0], [168.0, 58.0], [174.0, 61.5], [-174.0, 61.8],
        [-167.5, 62.8], [-168.2, 64.6], [-168.65, 65.82], [-169.8, 68.2], [-176.0, 72.2],
        [172.0, 73.5], [155.0, 76.5], [125.0, 79.5], [104.0, 82.5], [88.0, 83.0],
        [34.0, 83.0], [4.0, 81.0], [1.0, 72.0], [4.0, 65.5], [2.5, 56.0], [4.0, 52.0],
    ]
    suez_pts = [
        [124.0, 31.2], [123.5, 25.0], [121.2, 20.5], [114.5, 17.0], [111.0, 10.5],
        [106.0, 4.5], [104.55, 1.35], [103.85, 1.15], [103.35, 1.18], [101.2, 2.5],
        [99.2, 4.5], [96.8, 6.5], [80.5, 5.2], [65.0, 12.0], [46.0, 12.0],
        [43.32, 12.60], [42.6, 13.8], [39.5, 19.5], [35.2, 25.8], [33.85, 27.6],
        [32.90, 28.95], [32.65, 29.55], [32.56, 29.92], [32.35, 30.80], [32.32, 31.28],
        [32.32, 31.65], [31.5, 32.1], [28.0, 33.5], [18.0, 35.5], [11.5, 37.3],
        [4.0, 37.5], [-5.5, 35.95], [-9.6, 37.0], [-9.8, 44.0], [-4.8, 49.0],
        [1.6, 51.05], [4.0, 52.0],
    ]

    # Shared helper frames for smooth continuous handoff (NASA GIBS z<=8 without overzoom or >4096 tiles)
    f_iceland_wide = {"lon_min": -28.0, "lon_max": -9.0, "lat_min": 57.5, "lat_max": 70.5}
    f_iceland_rift = {"lon_min": -26.5, "lon_max": -10.5, "lat_min": 58.8, "lat_max": 69.8}

    f_arctic_wide = {"lon_min": 18.0, "lon_max": 128.0, "lat_min": 35.0, "lat_max": 82.0}
    f_arctic_euro = {"lon_min": -14.0, "lon_max": 24.0, "lat_min": 42.0, "lat_max": 70.0}

    f_panama_wide = {"lon_min": -88.0, "lon_max": -72.0, "lat_min": 1.0, "lat_max": 18.0}
    f_panama_canal = {"lon_min": -83.5, "lon_max": -76.5, "lat_min": 3.5, "lat_max": 14.5}

    f_japan_wide = {"lon_min": 129.0, "lon_max": 146.0, "lat_min": 27.0, "lat_max": 44.5}
    f_tokaido = {"lon_min": 132.5, "lon_max": 142.5, "lat_min": 29.0, "lat_max": 41.0}

    f_bering_wide = {"lon_min": 172.0, "lon_max": 212.0, "lat_min": 53.0, "lat_max": 73.0}
    f_diomede = {"lon_min": 178.0, "lon_max": 204.0, "lat_min": 57.5, "lat_max": 71.0}

    f_pac_west = {"lon_min": 115.0, "lon_max": 245.0, "lat_min": -25.0, "lat_max": 25.0}
    f_pac_east = {"lon_min": 150.0, "lon_max": 286.0, "lat_min": -24.0, "lat_max": 24.0}

    f_samoa = {"lon_min": 184.5, "lon_max": 192.5, "lat_min": -16.8, "lat_max": -11.2}

    f_grl_merc = {"lon_min": -68.0, "lon_max": -14.0, "lat_min": 58.0, "lat_max": 83.0}
    f_aus_merc = {"lon_min": 108.0, "lon_max": 158.0, "lat_min": -44.0, "lat_max": -10.0}

    f_arctic_globe = {"lon_min": 0.0, "lon_max": 145.0, "lat_min": 32.0, "lat_max": 84.0}
    f_nsr_kara = {"lon_min": 25.0, "lon_max": 120.0, "lat_min": 62.0, "lat_max": 84.0}
    f_suez_corr = {"lon_min": 18.0, "lon_max": 48.0, "lat_min": 12.0, "lat_max": 42.0}
    f_eurasia_all = {"lon_min": 15.0, "lon_max": 145.0, "lat_min": 34.0, "lat_max": 83.0}

    return {
        "VEBAY_BENCH_01_TECTONIC": {
            "preset": "geoglobe",
            "capability_tags": ["globe_fly_to", "polygon_flag", "tectonic_divergence", "map_tape_label", "documentary_photo_callout"],
            "photos": [("iceland_rift.jpg", "iceland_rift.jpg")],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:04", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "ICELAND · HAI MẢNG",
                    "voice": "Đây là Iceland, quốc gia nằm ngay trên ranh giới hai mảng kiến tạo khổng lồ.",
                    "visual": "Địa cầu NASA xoay về Iceland; vẽ viền Iceland và ghim nhãn băng RÃNH BẮC ĐẠI TÂY DƯƠNG.",
                },
                {
                    "id": "SHOT_02", "window": "00:04-00:08", "camera": "overhead_locked",
                    "motion": "kinetic_headline, route_draw, hold",
                    "sfx": ["route_trace"],
                    "popup": "2,5 CM / NĂM",
                    "voice": "Mảng Bắc Mỹ và mảng Á Âu đang tách dần nhau khoảng hai phẩy năm centimet mỗi năm.",
                    "visual": "Camera phóng gần vào Iceland; hai mũi tên mảng Bắc Mỹ và Á Âu tách dần hai bên vết nứt phát sáng.",
                },
                {
                    "id": "SHOT_03", "window": "00:08-00:12", "camera": "overhead_locked",
                    "motion": "photo_callout, hold",
                    "sfx": ["pop_ui"],
                    "popup": "KHE NỨT ÞINGVELLIR",
                    "voice": "Ở Khe nứt Thingvellir, bạn có thể nhìn tận mắt đường nứt giữa hai lục địa đang trôi xa.",
                    "visual": "Ảnh tư liệu khe nứt Iceland neo vào điểm đứt gãy với phụ đề documentary gọn nhẹ.",
                },
            ],
            "countries": [_country("ISL", "Iceland", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 198, 92], [72, 186, 224])],
            "routes": [
                {
                    "id": "mid_atlantic_ridge_isl", "label": "Sống núi giữa Đại Tây Dương", "type": "movement",
                    "points": [[-22.7, 63.8], [-21.1, 64.26], [-19.4, 64.9], [-16.9, 65.8], [-16.1, 66.4]],
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02", "SHOT_03"],
                    "reveal_start": 0.08, "reveal_end": 0.72, "color": [255, 122, 68], "width": 4.2, "glow_profile": "strong",
                }
            ],
            "events": [{"id": "thingvellir_ping", "lon": -21.12, "lat": 64.25, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.12, "end": 0.90, "color": [255, 212, 74], "rings": 2, "pulse_cycles": 1.4}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_iceland_wide, "framing_end": f_iceland_wide, "center_lon_start": -8.0, "center_lat_start": 48.0, "center_lon_end": -18.7, "center_lat_end": 64.8, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 7600000, "range_end": 2800000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_iceland_wide, "framing_end": f_iceland_rift, "camera_move_start": 0.04, "camera_move_end": 0.55},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_iceland_rift, "framing_end": f_iceland_rift, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "KIẾN TẠO ICELAND"), {"type": "map_tape_label", "text": "ICELAND · RANH GIỚI MẢNG", "x": 0.50, "y": 0.30, "pin_x": 0.50, "pin_y": 0.48, "delay": 0.18, "reveal": 0.12, "end": 0.92}, _caption("ICELAND NẰM GIỮA HAI MẢNG KIẾN TẠO", delay=0.52)],
                "SHOT_02": [_hud(2, 3, "TÁCH GIÃN LỤC ĐỊA"), {"type": "tectonic_divergence", "left_label": "MẢNG BẮC MỸ", "right_label": "MẢNG Á–ÂU", "disclosure": "SƠ ĐỒ MINH HỌA: TÁCH GIÃN ~2,5 CM/NĂM", "x": 0.50, "y": 0.40, "delay": 0.10, "reveal": 0.14, "end": 0.92}, {"type": "data_callout", "text": "2,5 CM/NĂM", "top": 0.54, "delay": 0.34, "reveal": 0.10, "end": 0.88}, _caption("HAI MẢNG TÁCH RỜI MỖI NĂM", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "KHE NỨT ÞINGVELLIR"), {"type": "documentary_photo_callout", "path": "assets/photos/iceland_rift.jpg", "x": 0.46, "y": 0.34, "width": 0.44, "aspect": 0.66, "pin_x": 0.42, "pin_y": 0.54, "credit": "Þingvellir Rift · Wikimedia CC BY 2.0", "license": "CC BY 2.0", "delay": 0.12, "reveal": 0.14, "end": 0.94}, {"type": "location_data_label", "label": "VỊ TRÍ ĐỊA CHẤT", "value": "RÃNH ÞINGVELLIR", "x": 0.10, "y": 0.55, "width": 0.34, "delay": 0.34, "reveal": 0.10, "end": 0.90}, _caption("VẾT NỨT GIỮA HAI LỤC ĐỊA TRÊN CẠN", delay=0.54)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_01", "cue": "location_ping", "at_seconds": 1.15, "role": "foreground_accent"},
                {"shot_id": "SHOT_02", "cue": "wind_sweep", "at_seconds": 0.15, "role": "ambience"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.35, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 0.28, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_02_ARCTIC_FLIGHT": {
            "preset": "geoglobe",
            "capability_tags": ["arctic_polar_camera", "curved_route", "aircraft_sprite", "camera_tracking"],
            "photos": [],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:04", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "BẮC CỰC · ĐƯỜNG BAY",
                    "voice": "Nhìn trên bản đồ phẳng, đường bay từ Tokyo sang London sát Bắc Cực trông thật vòng vèo.",
                    "visual": "Địa cầu hướng Bắc Cực; tô viền Nhật Bản và Anh; hiện thẻ chữ ĐƯỜNG TRÒN LỚN.",
                },
                {
                    "id": "SHOT_02", "window": "00:04-00:09", "camera": "overhead_locked",
                    "motion": "route_draw, camera_track, hold",
                    "sfx": ["aircraft_pass_designed", "route_trace"],
                    "popup": "CUNG TRÒN LỚN",
                    "voice": "Nhưng vì Trái Đất hình cầu, bay gần vùng cực thực chất là quãng đường ngắn nhất.",
                    "visual": "Tuyến bay cong vút qua vĩ độ cao 75 độ Bắc; máy bay rõ cánh bám dọc đường bay, camera lia theo trục Âu Á.",
                },
                {
                    "id": "SHOT_03", "window": "00:09-00:14", "camera": "overhead_locked",
                    "motion": "event_pulse, hold",
                    "sfx": ["pop_ui"],
                    "popup": "9.600 KM",
                    "voice": "Cung bay qua Bắc Cực rút ngắn hàng nghìn kilômét và tiết kiệm nhiều tấn nhiên liệu mỗi chuyến.",
                    "visual": "Máy bay chạm London; vòng xung đích sáng cùng số liệu 9.600 KM và nhãn TIẾT KIỆM NHIÊN LIỆU.",
                },
            ],
            "countries": [
                _country("JPN", "Nhật Bản", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 212, 92], [68, 178, 216]),
                _country("GBR", "Vương quốc Anh", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [118, 224, 240], [255, 162, 92]),
            ],
            "routes": [
                {
                    "id": "tokyo_london_polar", "label": "Tokyo – London (Cung Bắc Cực)", "type": "flight",
                    "marker_kind": "aircraft",
                    "points": [[139.77, 35.68], [134.0, 51.0], [115.0, 64.5], [82.0, 74.5], [40.0, 76.2], [12.0, 69.0], [3.0, 58.0], [-0.12, 51.50]],
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02", "SHOT_03"],
                    "reveal_start": 0.06, "reveal_end": 0.90, "start_label": "Tokyo", "end_label": "London",
                    "color": [82, 232, 250], "width": 4.0, "glow_profile": "strong",
                }
            ],
            "events": [{"id": "london_dest", "lon": -0.12, "lat": 51.50, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.12, "end": 0.92, "color": [255, 214, 74], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_arctic_wide, "framing_end": f_arctic_wide, "center_lon_start": 95.0, "center_lat_start": 48.0, "center_lon_end": 62.0, "center_lat_end": 71.0, "camera_move_start": 0.04, "camera_move_end": 0.72, "range_start": 8800000, "range_end": 6400000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_arctic_wide, "framing_end": f_arctic_euro, "camera_move_start": 0.04, "camera_move_end": 0.80},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_arctic_euro, "framing_end": f_arctic_euro, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "HÀNG KHÔNG BẮC CỰC"), {"type": "map_tape_label", "text": "TOKYO – LONDON · QUA BẮC CỰC", "x": 0.50, "y": 0.30, "delay": 0.16, "reveal": 0.12, "end": 0.92}, {"type": "keyword_badge", "text": "ĐƯỜNG BAY VÒNG CỰC", "x": 0.12, "y": 0.56, "delay": 0.34, "end": 0.54}, _caption("VÌ SAO MÁY BAY LẠI BAY GẦN BẮC CỰC?", delay=0.54)],
                "SHOT_02": [_hud(2, 3, "CUNG ĐƯỜNG TRÒN LỚN"), {"type": "map_tape_label", "text": "76° BẮC · ĐƯỜNG NGẮN NHẤT TRÊN CẦU", "x": 0.50, "y": 0.30, "delay": 0.14, "reveal": 0.12, "end": 0.88}, {"type": "location_data_label", "label": "RÚT NGẮN CUNG CỰC", "value": "TIẾT KIỆM ~1.800 KM", "x": 0.12, "y": 0.54, "delay": 0.36, "reveal": 0.10, "end": 0.88}, _caption("TRÁI ĐẤT HÌNH CẦU NÊN CUNG CỰC NGẮN HƠN", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "KẾT QUẢ CHUYẾN BAY"), {"type": "data_callout", "text": "9.600 KM", "top": 0.29, "delay": 0.18, "reveal": 0.10, "end": 0.88}, {"type": "location_data_label", "label": "HIỆU QUẢ", "value": "GIẢM GIỜ BAY & NHIÊN LIỆU", "x": 0.12, "y": 0.55, "delay": 0.38, "reveal": 0.10, "end": 0.90}, _caption("NHANH HƠN · ÍT NHIÊN LIỆU HƠN", delay=0.58)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "aircraft_hum", "at_seconds": 0.18, "role": "ambience"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.45, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 0.30, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "location_ping", "at_seconds": 1.15, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_03_PANAMA": {
            "preset": "mapmath",
            "capability_tags": ["ship_sprite_wake", "canal_corridor_route", "documentary_photo_callout"],
            "photos": [("panama_lock.jpg", "panama_lock.jpg")],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:05", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "EO ĐẤT PANAMA",
                    "voice": "Thay vì đi vòng quanh mũi Nam Mỹ mất cả tuần, tàu hàng chọn lối tắt ngang eo đất Panama.",
                    "visual": "Địa cầu lướt vào Trung Mỹ; tô sáng Panama cùng quốc kỳ và nhãn KÊNH ĐÀO PANAMA.",
                },
                {
                    "id": "SHOT_02", "window": "00:05-00:10", "camera": "overhead_locked",
                    "motion": "route_draw, camera_track, hold",
                    "sfx": ["naval_engine_designed", "route_trace"],
                    "popup": "82 KILÔMÉT",
                    "voice": "Siêu tàu dài gần ba trăm mét băng qua tuyến kênh tám mươi hai kilômét nối liền hai đại dương.",
                    "visual": "Zoom mượt vào kênh đào Panama; tàu hàng kèm vệt nước trắng bám sát tuyến kênh nối Caribe sang Thái Bình Dương.",
                },
                {
                    "id": "SHOT_03", "window": "00:10-00:15", "camera": "overhead_locked",
                    "motion": "photo_callout, hold",
                    "sfx": ["pop_ui"],
                    "popup": "8 ĐẾN 10 GIỜ",
                    "voice": "Chỉ trong tám đến mười giờ, tàu được nâng qua hồ Gatun rồi hạ xuống Thái Bình Dương.",
                    "visual": "Ảnh tàu container đi qua âu tàu Miraflores neo đúng điểm kênh kèm thông số 8 – 10 GIỜ.",
                },
            ],
            "countries": [_country("PAN", "Panama", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 212, 82], [68, 198, 224])],
            "routes": [
                {
                    "id": "panama_maritime_corridor", "label": "Tuyến kênh đào Panama", "type": "shipping",
                    "marker_kind": "ship",
                    "canal_corridors": ["panama_canal"],
                    "points": panama_pts,
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02", "SHOT_03"],
                    "reveal_start": 0.08, "reveal_end": 0.88, "start_label": "Biển Caribe", "end_label": "Thái Bình Dương",
                    "color": [56, 228, 238], "width": 4.2, "glow_profile": "strong",
                }
            ],
            "events": [{"id": "miraflores_ping", "lon": -79.59, "lat": 8.99, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.14, "end": 0.90, "color": [255, 214, 74], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_panama_wide, "framing_end": f_panama_wide, "center_lon_start": -75.0, "center_lat_start": 22.0, "center_lon_end": -79.8, "center_lat_end": 9.1, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 7400000, "range_end": 2500000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_panama_wide, "framing_end": f_panama_canal, "camera_move_start": 0.04, "camera_move_end": 0.62},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_panama_canal, "framing_end": f_panama_canal, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "KÊNH ĐÀO PANAMA"), {"type": "map_tape_label", "text": "LỐI TẮT NỐI HAI ĐẠI DƯƠNG", "x": 0.50, "y": 0.31, "pin_x": 0.50, "pin_y": 0.49, "delay": 0.16, "reveal": 0.12, "end": 0.92}, {"type": "keyword_badge", "text": "NỐI LIỀN HAI ĐẠI DƯƠNG", "x": 0.12, "y": 0.57, "delay": 0.36, "end": 0.54}, _caption("BỎ QUA VÒNG MŨI NAM MỸ DÀI HÀNG VẠN KM", delay=0.56)],
                "SHOT_02": [_hud(2, 3, "HẢI TRÌNH VƯỢT EO ĐẤT"), {"type": "data_callout", "text": "82 KILÔMÉT", "top": 0.285, "delay": 0.18, "reveal": 0.10, "end": 0.88}, {"type": "map_tape_label", "text": "ĐẠI TÂY DƯƠNG – THÁI BÌNH DƯƠNG", "x": 0.50, "y": 0.62, "delay": 0.38, "reveal": 0.12, "end": 0.90}, _caption("SIÊU TÀU CONTAINER VƯỢT KÊNH ĐÀO", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "TƯ LIỆU MIRAFLORES"), {"type": "documentary_photo_callout", "path": "assets/photos/panama_lock.jpg", "x": 0.46, "y": 0.34, "width": 0.44, "aspect": 0.66, "pin_x": 0.44, "pin_y": 0.54, "credit": "Miraflores Locks · Wikimedia CC BY-SA 4.0", "license": "CC BY-SA 4.0", "delay": 0.14, "reveal": 0.14, "end": 0.94}, {"type": "location_data_label", "label": "THỜI GIAN QUA KÊNH", "value": "8 – 10 GIỜ", "x": 0.10, "y": 0.55, "width": 0.34, "delay": 0.36, "reveal": 0.10, "end": 0.88}, _caption("HỒ GATÚN NÂNG TÀU QUA ĐỈNH EO ĐẤT", delay=0.58)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "ship_wake", "at_seconds": 0.16, "role": "ambience"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.42, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "water_flow", "at_seconds": 0.20, "role": "ambience"},
                {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 0.55, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_04_SHINKANSEN": {
            "preset": "varykhampha",
            "capability_tags": ["train_sprite", "rail_tracking", "speed_counter", "documentary_photo_callout"],
            "photos": [("shinkansen_train.jpg", "shinkansen_train.jpg")],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:05", "camera": "wide_reveal",
                    "motion": "earth_reveal, count_up, border_trace, hold",
                    "sfx": ["riser_short", "pop_ui"],
                    "popup": "320 KM/H",
                    "voice": "Trên mạng lưới Nhật Bản, tàu cao tốc Shinkansen đạt tốc độ khai thác tới ba trăm hai mươi kilômét một giờ.",
                    "visual": "Địa cầu hướng về Nhật Bản; bật số tốc độ lớn 320 KM/H kèm thẻ SIÊU TỐC ĐỘ ĐƯỜNG SẮT.",
                },
                {
                    "id": "SHOT_02", "window": "00:05-00:10", "camera": "overhead_locked",
                    "motion": "route_draw, camera_track, hold",
                    "sfx": ["route_trace", "location_ping"],
                    "popup": "TOKYO – OSAKA",
                    "voice": "Chặng Tokyo đến Osaka dài hơn năm trăm kilômét chỉ mất khoảng hai giờ hai mươi phút.",
                    "visual": "Zoom dọc đảo Honshu; tàu Shinkansen rõ thân chạy bám ray từ Tokyo qua Nagoya tới Osaka.",
                },
                {
                    "id": "SHOT_03", "window": "00:10-00:15", "camera": "overhead_locked",
                    "motion": "photo_callout, hold",
                    "sfx": ["impact_low"],
                    "popup": "N700S KHÍ ĐỘNG HỌC",
                    "voice": "Thiết kế mũi tàu khí động học giúp giảm sóng áp suất khi tàu lao vào hầm xuyên núi.",
                    "visual": "Ảnh tàu Shinkansen N700S thật neo ngay hành lang Tokaido với nhãn tốc độ và phụ đề.",
                },
            ],
            "countries": [_country("JPN", "Nhật Bản", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 224, 96], [236, 98, 92])],
            "routes": [
                {
                    "id": "tokaido_shinkansen", "label": "Tuyến Tokaido Shinkansen", "type": "transport",
                    "marker_kind": "train",
                    "points": [[139.77, 35.68], [139.15, 35.25], [138.39, 34.97], [137.73, 34.70], [136.88, 35.17], [135.76, 34.99], [135.50, 34.73]],
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02", "SHOT_03"],
                    "reveal_start": 0.08, "reveal_end": 0.88, "start_label": "Tokyo", "end_label": "Osaka",
                    "color": [255, 198, 66], "width": 4.2, "glow_profile": "strong",
                }
            ],
            "events": [{"id": "osaka_terminal", "lon": 135.50, "lat": 34.73, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.15, "end": 0.90, "color": [255, 214, 74], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_japan_wide, "framing_end": f_japan_wide, "center_lon_start": 130.0, "center_lat_start": 28.0, "center_lon_end": 138.0, "center_lat_end": 35.5, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 6800000, "range_end": 2400000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_japan_wide, "framing_end": f_tokaido, "camera_move_start": 0.04, "camera_move_end": 0.65},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_tokaido, "framing_end": f_tokaido, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "SHINKANSEN NHẬT BẢN"), {"type": "teaser_strip", "text": "TỐC ĐỘ ĐƯỜNG SẮT HÀNG ĐẦU", "top": 0.268, "delay": 0.08, "reveal": 0.10, "end": 0.88}, {"type": "data_callout", "text": "320 KM/H", "top": 0.40, "delay": 0.26, "reveal": 0.10, "end": 0.92}, _caption("TỐC ĐỘ KHAI THÁC TỚI 320 KM/H", delay=0.54)],
                "SHOT_02": [_hud(2, 3, "HÀNH LANG TOKAIDO"), {"type": "map_tape_label", "text": "TOKYO – OSAKA · 515 KM", "x": 0.50, "y": 0.30, "delay": 0.14, "reveal": 0.12, "end": 0.90}, {"type": "location_data_label", "label": "THỜI GIAN DI CHUYỂN", "value": "2 GIỜ 20 PHÚT", "x": 0.12, "y": 0.56, "delay": 0.36, "reveal": 0.10, "end": 0.88}, _caption("BÁM DỌC ĐẢO HONSHU SIÊU TỐC", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "KHÍ ĐỘNG HỌC N700S"), {"type": "documentary_photo_callout", "path": "assets/photos/shinkansen_train.jpg", "x": 0.46, "y": 0.34, "width": 0.44, "aspect": 0.66, "pin_x": 0.42, "pin_y": 0.54, "credit": "Shinkansen N700S · Wikimedia CC BY-SA 4.0", "license": "CC BY-SA 4.0", "delay": 0.14, "reveal": 0.14, "end": 0.94}, {"type": "location_data_label", "label": "CÔNG NGHỆ", "value": "MŨI KHÍ ĐỘNG HỌC N700S", "x": 0.10, "y": 0.55, "width": 0.34, "delay": 0.42, "reveal": 0.10, "end": 0.90}, _caption("GIẢM SÓNG ÁP SUẤT KHI VÀO HẦM", delay=0.56)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "riser", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_01", "cue": "tick", "at_seconds": 1.10, "role": "foreground_accent"},
                {"shot_id": "SHOT_02", "cue": "train_pass", "at_seconds": 0.18, "role": "movement_bed"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.50, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "hit", "at_seconds": 0.32, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_05_ALASKA_RUSSIA": {
            "preset": "mapmath",
            "capability_tags": ["antimeridian_180_framing", "flags_pair", "measurement_arc", "geographic_zoom"],
            "photos": [],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:04", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "MỸ – NGA · 180°",
                    "voice": "Trên bản đồ phẳng, Mỹ và Nga nằm ở hai mép ngược nhau như xa nửa vòng Trái Đất.",
                    "visual": "Địa cầu xoay thẳng vào Bắc Thái Bình Dương nơi kinh tuyến 180° chia Alaska và Viễn Đông Nga.",
                },
                {
                    "id": "SHOT_02", "window": "00:04-00:08", "camera": "overhead_locked",
                    "motion": "camera_track, hold",
                    "sfx": ["route_trace"],
                    "popup": "EO BIỂN BERING",
                    "voice": "Nhưng phóng gần vào eo biển Bering, hai lục địa thực ra đứng đối diện ngay cạnh nhau.",
                    "visual": "Zoom liên tục qua đường kinh tuyến đổi ngày ±180° với nhãn băng NGA và ALASKA (MỸ) rõ nét.",
                },
                {
                    "id": "SHOT_03", "window": "00:08-00:12", "camera": "overhead_locked",
                    "motion": "kinetic_headline, event_pulse, hold",
                    "sfx": ["pop_ui", "impact_low"],
                    "popup": "3,8 KILÔMÉT",
                    "voice": "Khoảng cách giữa đảo Big Diomede của Nga và Little Diomede của Mỹ chỉ khoảng ba phẩy tám kilômét.",
                    "visual": "Đoạn đo nối liền hai đảo qua đường ±180° bật sáng cùng số liệu 3,8 KM nổi khối.",
                },
            ],
            "countries": [
                _country("RUS", "Nga", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 132, 92], [220, 78, 72]),
                _country("USA", "Hoa Kỳ (Alaska)", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [92, 206, 255], [74, 142, 224]),
            ],
            "routes": [
                {
                    "id": "diomede_distance_arc", "label": "Big Diomede – Little Diomede", "type": "movement",
                    "points": [[-169.06, 65.78], [-168.92, 65.76]],
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_03", "visible_shots": ["SHOT_03"],
                    "reveal_start": 0.10, "reveal_end": 0.72, "color": [255, 214, 72], "width": 4.5,
                }
            ],
            "events": [{"id": "diomede_ping", "lon": -168.98, "lat": 65.77, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.14, "end": 0.90, "color": [255, 214, 74], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_bering_wide, "framing_end": f_bering_wide, "center_lon_start": -162.0, "center_lat_start": 48.0, "center_lon_end": -169.0, "center_lat_end": 65.5, "camera_move_start": 0.04, "camera_move_end": 0.68, "range_start": 7400000, "range_end": 3400000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_bering_wide, "framing_end": f_diomede, "camera_move_start": 0.04, "camera_move_end": 0.62},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_diomede, "framing_end": f_diomede, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "KINH TUYẾN 180°"), {"type": "map_tape_label", "text": "NGA – ALASKA QUA ĐƯỜNG ĐỔI NGÀY", "x": 0.50, "y": 0.30, "delay": 0.16, "reveal": 0.12, "end": 0.92}, _caption("HAI BỜ LỤC ĐỊA CHỈ CÁCH MỘT EO BIỂN", delay=0.52)],
                "SHOT_02": [_hud(2, 3, "EO BIỂN BERING"), {"type": "map_tape_label", "text": "CHUKOTKA (NGA)", "x": 0.30, "y": 0.36, "delay": 0.12, "reveal": 0.12, "end": 0.90}, {"type": "map_tape_label", "text": "ALASKA (MỸ)", "x": 0.70, "y": 0.36, "delay": 0.28, "reveal": 0.12, "end": 0.90}, _caption("CHỈ CÁCH NHAU NGAY ĐƯỜNG 180°", delay=0.56)],
                "SHOT_03": [_hud(3, 3, "ĐO HAI ĐẢO DIOMEDE"), {"type": "data_callout", "text": "3,8 KILÔMÉT", "top": 0.29, "delay": 0.16, "reveal": 0.10, "end": 0.90}, {"type": "location_data_label", "label": "BIG – LITTLE DIOMEDE", "value": "ĐỘ RỘNG EO BIỂN ~3,8 KM", "x": 0.12, "y": 0.55, "delay": 0.34, "reveal": 0.10, "end": 0.90}, _caption("KHOẢNG CÁCH THỰC CHỈ ~3,8 KM", delay=0.56)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.24, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 0.18, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "hit", "at_seconds": 0.85, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_06_EL_NINO": {
            "preset": "geoglobe",
            "capability_tags": ["ocean_wind_particles", "thermal_heatmap_shift", "scientific_flow_field"],
            "photos": [],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:04", "camera": "wide_reveal",
                    "motion": "earth_reveal, flow_field, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "THÁI BÌNH DƯƠNG",
                    "voice": "Bình thường, gió tín phong thổi mạnh từ đông sang tây trên Thái Bình Dương xích đạo.",
                    "visual": "Địa cầu hướng Thái Bình Dương xích đạo; hạt gió thổi sang tây đẩy nước ấm về phía châu Á.",
                },
                {
                    "id": "SHOT_02", "window": "00:04-00:09", "camera": "overhead_locked",
                    "motion": "flow_field, hold",
                    "sfx": ["route_trace"],
                    "popup": "BÌNH THƯỜNG",
                    "voice": "Khối nước ấm dồn về phía Tây, nhường chỗ cho dòng nước lạnh giàu dinh dưỡng trồi lên bờ Nam Mỹ.",
                    "visual": "Phân bố nhiệt rõ ràng: vùng đỏ cam ấm ở phía tây gần Úc và vùng xanh lạnh gần Peru.",
                },
                {
                    "id": "SHOT_03", "window": "00:09-00:14", "camera": "overhead_locked",
                    "motion": "flow_field, kinetic_headline, hold",
                    "sfx": ["riser_short", "impact_low"],
                    "popup": "EL NIÑO · TRÀN ĐÔNG",
                    "voice": "Khi El Nino xảy ra, gió tín phong suy yếu khiến khối nước ấm tràn ngược sang phía Đông.",
                    "visual": "Sơ đồ hạt đổi hướng sang đông; mảng nhiệt ấm lan rộng sang bờ Nam Mỹ.",
                },
                {
                    "id": "SHOT_04", "window": "00:14-00:18", "camera": "overhead_locked",
                    "motion": "event_pulse, hold",
                    "sfx": ["pop_ui"],
                    "popup": "ĐẢO LỘN KHÍ HẬU",
                    "voice": "Sự dịch chuyển nhiệt đại dương này làm đảo lộn lượng mưa, gây khô hạn và bão lũ toàn cầu.",
                    "visual": "Hạt dòng chảy ấm nhấn mạnh vùng tác động kèm thẻ tóm tắt TÁC ĐỘNG TOÀN CẦU.",
                },
            ],
            "countries": [_country("AUS", "Australia", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03", "SHOT_04"], [255, 212, 88], [74, 184, 214])],
            "routes": [
                {
                    "id": "el_nino_equatorial_shift", "label": "Dịch chuyển nước ấm Xích đạo", "type": "movement",
                    "points": [[142.0, -2.0], [175.0, -1.0], [-145.0, -1.0], [-105.0, -1.5], [-82.0, -3.5]],
                    "fact_status": "illustrative", "schematic": True, "disclosure_label": "SƠ ĐỒ DÒNG NHIỆT XÍCH ĐẠO",
                    "disclosure_top": "66%", "disclosure_right": "10%",
                    "source_id": "natural_earth_country", "reveal_shot": "SHOT_03", "visible_shots": ["SHOT_03", "SHOT_04"],
                    "reveal_start": 0.10, "reveal_end": 0.78, "color": [255, 114, 64], "width": 4.2,
                }
            ],
            "events": [{"id": "peru_warm_event", "lon": -84.0, "lat": -5.0, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_04", "visible_shots": ["SHOT_04"], "start": 0.15, "end": 0.90, "color": [255, 128, 62], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_pac_west, "framing_end": f_pac_west, "center_lon_start": 160.0, "center_lat_start": 12.0, "center_lon_end": 180.0, "center_lat_end": 0.0, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 10500000, "range_end": 7800000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_pac_west, "framing_end": f_pac_west, "camera_move_start": 0.04, "camera_move_end": 0.55},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_pac_west, "framing_end": f_pac_east, "camera_move_start": 0.05, "camera_move_end": 0.65},
                "SHOT_04": {"projection": "equirectangular", "framing_start": f_pac_east, "framing_end": f_pac_east, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 4, "HIỆN TƯỢNG EL NIÑO"), {"type": "scientific_flow_field", "mode": "el_nino", "shift_phase": 0.0, "x": 0.11, "y": 0.45, "x1": 0.89, "y1": 0.65, "delay": 0.12, "reveal": 0.12, "end": 0.92}, {"type": "data_callout", "text": "GIÓ TÍN PHONG", "top": 0.285, "delay": 0.32, "reveal": 0.10, "end": 0.52}, _caption("GIÓ TÍN PHONG THỔI TỪ ĐÔNG SANG TÂY", delay=0.54)],
                "SHOT_02": [_hud(2, 4, "TRẠNG THÁI BÌNH THƯỜNG"), {"type": "scientific_flow_field", "mode": "el_nino", "shift_phase": 0.12, "x": 0.11, "y": 0.45, "x1": 0.89, "y1": 0.65, "delay": 0.08, "reveal": 0.10, "end": 0.92}, {"type": "data_callout", "text": "NƯỚC ẤM Ở PHÍA TÂY", "top": 0.285, "delay": 0.44, "reveal": 0.10, "end": 0.90}, _caption("NƯỚC LẠNH TRỒI BỜ NAM MỸ", delay=0.56)],
                "SHOT_03": [_hud(3, 4, "EL NIÑO KÍCH HOẠT"), {"type": "scientific_flow_field", "mode": "el_nino", "shift_phase": 0.92, "x": 0.11, "y": 0.45, "x1": 0.89, "y1": 0.65, "delay": 0.08, "reveal": 0.10, "end": 0.92}, {"type": "data_callout", "text": "NƯỚC ẤM TRÀN ĐÔNG", "top": 0.285, "delay": 0.32, "reveal": 0.10, "end": 0.90}, _caption("KHỐI NƯỚC ẤM TRÀN SANG PHÍA ĐÔNG", delay=0.56)],
                "SHOT_04": [_hud(4, 4, "HỆ QUẢ TOÀN CẦU"), {"type": "scientific_flow_field", "mode": "el_nino", "shift_phase": 1.0, "x": 0.11, "y": 0.45, "x1": 0.89, "y1": 0.65, "delay": 0.06, "reveal": 0.10, "end": 0.90}, {"type": "location_data_label", "label": "TÁC ĐỘNG", "value": "BÃO LŨ & HẠN HÁN DỊ THƯỜNG", "x": 0.11, "y": 0.28, "delay": 0.32, "reveal": 0.10, "end": 0.90}, _caption("ĐẢO LỘN THỜI TIẾT KHẮP HÀNH TINH", delay=0.56)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "wind_sweep", "at_seconds": 0.20, "role": "ambience"},
                {"shot_id": "SHOT_03", "cue": "riser", "at_seconds": 0.12, "role": "transition"},
                {"shot_id": "SHOT_03", "cue": "water_flow", "at_seconds": 0.45, "role": "ambience"},
                {"shot_id": "SHOT_04", "cue": "hit", "at_seconds": 0.30, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_07_DATELINE": {
            "preset": "varykhampha",
            "capability_tags": ["antimeridian_180_framing", "timezone_calendar_gag", "comic_sfx", "timeline_hook"],
            "photos": [],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:05", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition", "pop_ui"],
                    "popup": "LỆCH HẲN 1 NGÀY!",
                    "voice": "Có hai hòn đảo nằm sát nhau giữa Thái Bình Dương nhưng lịch lại lệch hẳn một ngày.",
                    "visual": "Địa cầu hướng Nam Thái Bình Dương kinh tuyến 180° qua Samoa và Mỹ Samoa.",
                },
                {
                    "id": "SHOT_02", "window": "00:05-00:10", "camera": "overhead_locked",
                    "motion": "route_draw, card_flip, hold",
                    "sfx": ["location_ping"],
                    "popup": "UTC+13 VS UTC-11",
                    "voice": "Bên này là Samoa theo múi giờ cộng mười ba, còn bờ bên kia là Mỹ Samoa theo múi giờ trừ mười một.",
                    "visual": "Hai thẻ lịch đối chiếu nổi bật hai bên đường đổi ngày: THỨ BẢY vs THỨ SÁU.",
                },
                {
                    "id": "SHOT_03", "window": "00:10-00:15", "camera": "overhead_locked",
                    "motion": "comic_pop, hold",
                    "sfx": ["pop_ui"],
                    "popup": "DU HÀNH THỜI GIAN?",
                    "voice": "Đường đổi ngày quốc tế chạy ngay giữa biến chuyến bay ba mươi phút thành bước nhảy xuyên hai mươi bốn giờ.",
                    "visual": "Nhãn phản ứng hài CÙNG MỘT BIỂN · CÁCH NHAU 24 GIỜ bật gọn khớp SFX pop hài hước.",
                },
            ],
            "countries": [
                _country("WSM", "Samoa", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [68, 224, 224], [62, 182, 206]),
                _country("ASM", "Mỹ Samoa", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03"], [255, 206, 74], [238, 152, 72]),
            ],
            "routes": [
                {
                    "id": "samoa_dateline_hop", "label": "Đường đổi ngày Quốc tế", "type": "movement",
                    "points": [[-171.5, -11.5], [-171.5, -13.9], [-171.5, -16.2]],
                    "fact_status": "illustrative", "schematic": True, "disclosure_label": "ĐƯỜNG ĐỔI NGÀY (UTC+13 / UTC-11)",
                    "disclosure_top": "30%", "disclosure_right": "10%",
                    "source_id": "natural_earth_country", "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02", "SHOT_03"],
                    "reveal_start": 0.10, "reveal_end": 0.72, "color": [255, 214, 72], "width": 4.2,
                }
            ],
            "events": [],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_samoa, "framing_end": f_samoa, "center_lon_start": -160.0, "center_lat_start": -10.0, "center_lon_end": -171.6, "center_lat_end": -13.9, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 7600000, "range_end": 1800000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_samoa, "framing_end": f_samoa, "camera_move_start": 0.04, "camera_move_end": 0.55},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_samoa, "framing_end": f_samoa, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "ĐƯỜNG ĐỔI NGÀY 180°"), {"type": "map_tape_label", "text": "SAMOA · MỸ SAMOA", "x": 0.50, "y": 0.30, "delay": 0.14, "reveal": 0.12, "end": 0.90}, {"type": "keyword_badge", "text": "LỆCH HẲN 1 NGÀY!", "x": 0.14, "y": 0.55, "delay": 0.34, "end": 0.53}, _caption("SÁT NHAU NHƯNG LỆCH HẲN MỘT NGÀY!", delay=0.54)],
                "SHOT_02": [_hud(2, 3, "HAI MÚI GIỜ ĐỐI LẬP"), {"type": "timezone_calendar_gag", "left_title": "SAMOA (UTC+13)", "left_day": "THỨ BẢY", "right_title": "MỸ SAMOA (UTC-11)", "right_day": "THỨ SÁU", "gag_text": "CÁCH 70 KM · LỆCH 24 GIỜ!", "y": 0.40, "delay": 0.12, "reveal": 0.12, "end": 0.92}, {"type": "keyword_badge", "text": "MỘT BÊN HÔM NAY – MỘT BÊN HÔM QUA", "x": 0.11, "y": 0.62, "delay": 0.44, "end": 0.58}, _caption("MỘT BÊN THỨ BẢY – MỘT BÊN THỨ SÁU", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "BƯỚC NHẢY THỜI GIAN"), {"type": "timezone_calendar_gag", "left_title": "SAMOA (UTC+13)", "left_day": "THỨ BẢY", "right_title": "MỸ SAMOA (UTC-11)", "right_day": "THỨ SÁU", "gag_text": "BAY 30 PHÚT – LÙI CẢ NGÀY!", "y": 0.40, "delay": 0.08, "reveal": 0.10, "end": 0.92}, {"type": "keyword_badge", "text": "DU HÀNH XUYÊN 24 GIỜ!", "x": 0.14, "y": 0.62, "delay": 0.44, "end": 0.56}, _caption("CÙNG MỘT BIỂN · HAI NGÀY KHÁC NHAU", delay=0.56)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "pop", "at_seconds": 0.28, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "comic_pop", "at_seconds": 0.55, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_08_CANAL_LOCK": {
            "preset": "mapmath",
            "capability_tags": ["canal_lock_diagram", "multi_layer_mask", "water_gate_sfx"],
            "photos": [],
            "holdout": False,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:05", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "CAO +26 MÉT",
                    "voice": "Kênh đào Panama không phẳng ngang mực nước biển mà vượt qua hồ Gatun cao hơn hai mươi sáu mét.",
                    "visual": "Địa cầu lướt vào hồ Gatun Panama; bật thẻ thông số +26 MÉT.",
                },
                {
                    "id": "SHOT_02", "window": "00:05-00:10", "camera": "overhead_locked",
                    "motion": "diagram_fill, hold",
                    "sfx": ["naval_engine_designed"],
                    "popup": "CƠ CHẾ ÂU TÀU",
                    "voice": "Tàu tiến vào buồng âu, cổng sau đóng kín rồi nước tự nhiên dâng lên nâng cả con tàu khổng lồ.",
                    "visual": "Sơ đồ cắt ngang âu tàu nhiều lớp: cổng thép đóng, mực nước tăng dần nâng thân tàu đỏ nổi theo.",
                },
                {
                    "id": "SHOT_03", "window": "00:10-00:15", "camera": "overhead_locked",
                    "motion": "diagram_exit, hold",
                    "sfx": ["pop_ui"],
                    "popup": "KHÔNG CẦN BƠM",
                    "voice": "Khi mực nước cân bằng với tầng trên, cổng trước mở ra để tàu tiến thẳng qua lục địa nhờ trọng lực.",
                    "visual": "Cổng trên mở mượt, tàu hàng lướt ra hồ cao tầng hoàn chỉnh.",
                },
            ],
            "countries": [_country("PAN", "Panama", "SHOT_01", ["SHOT_01"], [255, 212, 82], [68, 198, 224])],
            "routes": [],
            "events": [{"id": "gatun_elevation", "lon": -79.89, "lat": 9.25, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_01", "visible_shots": ["SHOT_01"], "start": 0.20, "end": 0.90, "color": [84, 228, 240], "rings": 2, "pulse_cycles": 1.3}],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_panama_canal, "framing_end": f_panama_canal, "center_lon_start": -75.0, "center_lat_start": 16.0, "center_lon_end": -79.8, "center_lat_end": 9.2, "camera_move_start": 0.04, "camera_move_end": 0.65, "range_start": 6400000, "range_end": 1800000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_panama_canal, "framing_end": f_panama_canal, "camera_move_start": 0.05, "camera_move_end": 0.45},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_panama_canal, "framing_end": f_panama_canal, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "VƯỢT DỐC LỤC ĐỊA"), {"type": "map_tape_label", "text": "HỒ GATÚN · +26 MÉT", "x": 0.50, "y": 0.30, "delay": 0.16, "reveal": 0.12, "end": 0.92}, {"type": "data_callout", "text": "+26 MÉT", "top": 0.46, "delay": 0.34, "reveal": 0.10, "end": 0.90}, _caption("KÊNH ĐÀO CAO HƠN MỰC NƯỚC BIỂN 26M", delay=0.54)],
                "SHOT_02": [_hud(2, 3, "BUỒNG ÂU NÂNG TÀU"), {"type": "canal_lock_diagram", "top": 0.25, "phase_start": 0.0, "phase_end": 0.68, "delay": 0.06, "reveal": 0.10, "end": 0.95}, {"type": "keyword_badge", "text": "NƯỚC TRÀN NÂNG THÂN TÀU", "x": 0.11, "y": 0.62, "delay": 0.32, "end": 0.55}, _caption("CỔNG ĐÓNG – NƯỚC TRÀN NÂNG TÀU", delay=0.58)],
                "SHOT_03": [_hud(3, 3, "CÂN BẰNG & THÔNG THUYỀN"), {"type": "canal_lock_diagram", "top": 0.25, "phase_start": 0.68, "phase_end": 1.0, "delay": 0.05, "reveal": 0.08, "end": 0.95}, {"type": "location_data_label", "label": "NGUYÊN LÝ", "value": "TRỌNG LỰC HỒ GATÚN · 0 BƠM", "x": 0.11, "y": 0.615, "delay": 0.44, "reveal": 0.10, "end": 0.90}, _caption("TÀU VƯỢT LỤC ĐỊA NHỜ ÂU TÀU", delay=0.58, top=0.725)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "gate_mech", "at_seconds": 0.25, "role": "foreground_accent"},
                {"shot_id": "SHOT_02", "cue": "water_flow", "at_seconds": 0.85, "role": "ambience"},
                {"shot_id": "SHOT_03", "cue": "gate_mech", "at_seconds": 0.30, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "ship_wake", "at_seconds": 0.90, "role": "ambience"},
            ],
        },
        "VEBAY_BENCH_09_COMPARISON": {
            "preset": "mapmath",
            "capability_tags": ["equal_area_projection", "infographic_comparison", "natural_earth_polygons"],
            "photos": [],
            "holdout": True,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:05", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["whoosh_transition"],
                    "popup": "MERCATOR LỪA MẮT",
                    "voice": "Trên bản đồ Mercator quen thuộc, đảo Greenland trông to ngang ngửa cả lục địa Australia.",
                    "visual": "Địa cầu lướt qua Greenland ở cực Bắc và Australia ở bán cầu Nam với đường viền rõ ràng.",
                },
                {
                    "id": "SHOT_02", "window": "00:05-00:10", "camera": "overhead_locked",
                    "motion": "kinetic_headline, hold",
                    "sfx": ["pop_ui"],
                    "popup": "GẤP 3,5 LẦN!",
                    "voice": "Nhưng phép chiếu phẳng đã kéo giãn cực độ các vùng gần cực và thu nhỏ vùng gần xích đạo.",
                    "visual": "Số liệu tỷ lệ 3,5 LẦN bật nảy kèm hai đường viền Australia và Greenland.",
                },
                {
                    "id": "SHOT_03", "window": "00:10-00:15", "camera": "overhead_locked",
                    "motion": "equal_area_compare, hold",
                    "sfx": ["impact_low"],
                    "popup": "7,69 TRIỆU KM2",
                    "voice": "Khi đặt cùng một tỷ lệ diện tích thực, Australia rộng gần bảy phẩy bảy triệu kilômét vuông, gấp hơn ba lần rưỡi Greenland.",
                    "visual": "Hai hình khối Australia và Greenland chiếu đồng diện tích Lambert đứng cạnh nhau chuẩn tỷ lệ Natural Earth.",
                },
            ],
            "countries": [
                _country("AUS", "Australia", "SHOT_01", ["SHOT_01", "SHOT_02"], [68, 224, 218], [58, 178, 184]),
                _country("GRL", "Greenland", "SHOT_01", ["SHOT_01", "SHOT_02"], [255, 168, 86], [238, 138, 72]),
            ],
            "routes": [],
            "events": [],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_grl_merc, "framing_end": f_grl_merc, "center_lon_start": -58.0, "center_lat_start": 74.0, "center_lon_end": -41.0, "center_lat_end": 70.5, "camera_move_start": 0.04, "camera_move_end": 0.72, "range_start": 9600000, "range_end": 4600000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_grl_merc, "framing_end": f_aus_merc, "camera_move_start": 0.04, "camera_move_end": 0.86},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_aus_merc, "framing_end": f_aus_merc, "camera_move_start": 0.05, "camera_move_end": 0.45},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 3, "SO SÁNH DIỆN TÍCH"), {"type": "map_tape_label", "text": "ẢO GIÁC BẢN ĐỒ MERCATOR", "x": 0.50, "y": 0.28, "delay": 0.14, "reveal": 0.12, "end": 0.92}, {"type": "location_data_label", "label": "ĐẢO GREENLAND", "value": "PHÓNG ĐẠI CỰC MẠNH", "x": 0.12, "y": 0.54, "delay": 0.40, "reveal": 0.10, "end": 0.92}, _caption("GREENLAND CÓ THẬT SỰ TO BẰNG ÚC?", delay=0.66)],
                "SHOT_02": [_hud(2, 3, "BIẾN DẠNG VĨ ĐỘ CAO"), {"type": "data_callout", "text": "GẤP ~3,55 LẦN", "top": 0.28, "delay": 0.14, "reveal": 0.10, "end": 0.92}, {"type": "location_data_label", "label": "PHÉP CHIẾU MERCATOR", "value": "PHÓNG ĐẠI VÙNG CỰC", "x": 0.12, "y": 0.54, "delay": 0.40, "reveal": 0.10, "end": 0.92}, _caption("BẢN ĐỒ PHẲNG BÓP MÉO KÍCH THƯỚC", delay=0.66)],
                "SHOT_03": [_hud(3, 3, "CHIẾU ĐỒNG DIỆN TÍCH"), {"type": "equal_area_comparison", "iso_a": "AUS", "iso_b": "GRL", "label_a": "AUSTRALIA", "label_b": "GREENLAND", "title": "SO SÁNH ĐỒNG DIỆN TÍCH (LAEA)", "top": 0.258, "delay": 0.06, "reveal": 0.14, "end": 0.95}, {"type": "keyword_badge", "text": "ÚC RỘNG HƠN 3,6 LẦN", "x": 0.14, "y": 0.620, "delay": 0.36, "end": 0.64}, _caption("AUSTRALIA ~7,69M VS GREENLAND ~2,16M KM2", delay=0.64, top=0.725)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "whoosh", "at_seconds": 0.08, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "pop", "at_seconds": 0.26, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "tick", "at_seconds": 0.25, "role": "foreground_accent"},
                {"shot_id": "SHOT_03", "cue": "hit", "at_seconds": 0.90, "role": "foreground_accent"},
            ],
        },
        "VEBAY_BENCH_10_DOCUMENTARY": {
            "preset": "geoglobe",
            "capability_tags": [
                "globe_fly_to", "multi_country_flags", "dual_maritime_routes",
                "secondary_route_dimming", "ship_sprite_wake", "scientific_flow_field",
                "documentary_photo_callout", "suez_canal_corridor", "long_form_pacing"
            ],
            "photos": [("arctic_icebreaker.jpg", "arctic_icebreaker.jpg"), ("suez_ship.jpg", "suez_ship.jpg")],
            "holdout": True,
            "shots": [
                {
                    "id": "SHOT_01", "window": "00:00-00:06", "camera": "wide_reveal",
                    "motion": "earth_reveal, border_trace, hold",
                    "sfx": ["riser_short"],
                    "popup": "BẮC CỰC VS SUEZ",
                    "voice": "Băng Bắc Cực tan mở ra một lối tắt biển nối châu Á và châu Âu. Vậy tại sao tàu hàng vẫn đi qua kênh Suez?",
                    "visual": "Địa cầu hướng từ Á Âu lên vùng biển Bắc Cực; tô viền Nga, Na Uy và Ai Cập cùng tiêu đề câu hỏi mở.",
                },
                {
                    "id": "SHOT_02", "window": "00:06-00:12", "camera": "overhead_locked",
                    "motion": "route_draw, camera_track, hold",
                    "sfx": ["route_trace"],
                    "popup": "NGẮN HƠN 40%",
                    "voice": "Về lý thuyết, tuyến biển phương Bắc dọc bờ Nga giúp rút ngắn tới bốn mươi phần trăm quãng đường.",
                    "visual": "Đường hàng hải Bắc Cực vẽ sáng rực từ Đông Á qua eo Bering vòng Siberia sang châu Âu cùng tàu hàng.",
                },
                {
                    "id": "SHOT_03", "window": "00:12-00:18", "camera": "overhead_locked",
                    "motion": "flow_field, photo_callout, hold",
                    "sfx": ["pop_ui"],
                    "popup": "BĂNG PHỦ QUANH NĂM",
                    "voice": "Nhưng phần lớn hành trình nằm giữa vùng biển băng giá chỉ thông thoáng tự nhiên vài tháng mùa hè.",
                    "visual": "Lớp băng biển và hạt gió lạnh phủ dọc biển Kara kèm ảnh tàu phá băng hạt nhân Nga phá lớp băng dày.",
                },
                {
                    "id": "SHOT_04", "window": "00:18-00:24", "camera": "overhead_locked",
                    "motion": "location_label, hold",
                    "sfx": ["ship_creak_designed"],
                    "popup": "CHI PHÍ PHÁ BĂNG",
                    "voice": "Tàu thương mại thường phải thuê tàu phá băng dẫn đường, đẩy phí bảo hiểm và vận hành tăng vọt.",
                    "visual": "Camera giữ mượt vùng biển Barents Kara với nhãn RÀO CẢN: PHÁ BĂNG & BẢO HIỂM.",
                },
                {
                    "id": "SHOT_05", "window": "00:24-00:30", "camera": "overhead_locked",
                    "motion": "route_draw, secondary_dim, hold",
                    "sfx": ["naval_engine_designed", "route_trace"],
                    "popup": "KÊNH SUEZ · 365 NGÀY",
                    "voice": "Trong khi đó, tuyến Suez qua Địa Trung Hải và Biển Đỏ thông suốt quanh năm với cảng tiếp tế dày đặc.",
                    "visual": "Tuyến Bắc Cực làm mờ xuống hậu cảnh; tuyến Suez sáng rực xuyên qua Biển Đỏ và kênh đào Suez.",
                },
                {
                    "id": "SHOT_06", "window": "00:30-00:36", "camera": "overhead_locked",
                    "motion": "photo_callout, count_up, hold",
                    "sfx": ["pop_ui"],
                    "popup": "20.000+ CHUYẾN/NĂM",
                    "voice": "Hàng vạn tàu container ghé nhiều trạm trung chuyển lớn dọc đường, tối ưu hóa lợi nhuận từng chặng.",
                    "visual": "Ảnh siêu tàu container tiến vào kênh đào Suez neo ngay Port Said kèm số liệu 20.000+ LƯỢT TÀU/NĂM.",
                },
                {
                    "id": "SHOT_07", "window": "00:36-00:41", "camera": "wide_reveal",
                    "motion": "hold",
                    "sfx": ["impact_low"],
                    "popup": "ỔN ĐỊNH THẮNG NGẮN",
                    "voice": "Ngắn hơn không đồng nghĩa với rẻ hơn và ổn định hơn: đó là lý do Suez vẫn là mạch máu thương mại toàn cầu.",
                    "visual": "Góc nhìn toàn cảnh Á Âu so sánh cả hai tuyến đường biển: Suez sáng rõ giữ vai trò chủ lực.",
                },
            ],
            "countries": [
                _country("RUS", "Nga", "SHOT_01", ["SHOT_01", "SHOT_02", "SHOT_03", "SHOT_04", "SHOT_07"], [140, 210, 255], [72, 134, 198]),
                _country("NOR", "Na Uy", "SHOT_01", ["SHOT_01", "SHOT_04", "SHOT_07"], [92, 224, 240], [58, 162, 198]),
                _country("EGY", "Ai Cập", "SHOT_05", ["SHOT_05", "SHOT_06", "SHOT_07"], [255, 206, 74], [228, 152, 68]),
                _country("CHN", "Trung Quốc", "SHOT_02", ["SHOT_02", "SHOT_07"], [255, 138, 92], [204, 88, 72]),
            ],
            "routes": [
                {
                    "id": "northern_sea_route", "label": "Tuyến biển phương Bắc", "type": "shipping",
                    "marker_kind": "ship",
                    "points": nsr_pts,
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_02",
                    "visible_shots": ["SHOT_02", "SHOT_03", "SHOT_04", "SHOT_05", "SHOT_06", "SHOT_07"],
                    "dim_on_shots": ["SHOT_05", "SHOT_06"],
                    "dim_alpha": 0.24,
                    "reveal_start": 0.08, "reveal_end": 0.85,
                    "start_label": "Đông Á", "end_label": "Châu Âu",
                    "color": [86, 226, 255], "width": 4.0,
                },
                {
                    "id": "suez_shipping_corridor", "label": "Tuyến kênh đào Suez", "type": "shipping",
                    "marker_kind": "ship",
                    "canal_corridors": ["suez_canal"],
                    "points": suez_pts,
                    "fact_status": "verified", "source_id": "natural_earth_country",
                    "reveal_shot": "SHOT_05",
                    "visible_shots": ["SHOT_05", "SHOT_06", "SHOT_07"],
                    "dim_on_shots": [],
                    "reveal_start": 0.08, "reveal_end": 0.88,
                    "start_label": "Đông Á", "end_label": "Rotterdam",
                    "color": [255, 204, 68], "width": 4.4,
                },
            ],
            "events": [
                {"id": "kara_sea_ping", "lon": 72.0, "lat": 74.0, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_03", "visible_shots": ["SHOT_03"], "start": 0.14, "end": 0.90, "color": [140, 232, 255], "rings": 2, "pulse_cycles": 1.3},
                {"id": "suez_port_said", "lon": 32.32, "lat": 31.26, "fact_status": "verified", "source_id": "natural_earth_country", "event_shot": "SHOT_06", "visible_shots": ["SHOT_06"], "start": 0.14, "end": 0.90, "color": [255, 214, 74], "rings": 2, "pulse_cycles": 1.3},
            ],
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": f_arctic_globe, "framing_end": f_arctic_globe, "center_lon_start": 62.0, "center_lat_start": 38.0, "center_lon_end": 78.0, "center_lat_end": 68.0, "camera_move_start": 0.04, "camera_move_end": 0.72, "range_start": 9600000, "range_end": 5800000},
                "SHOT_02": {"projection": "equirectangular", "framing_start": f_arctic_globe, "framing_end": f_eurasia_all, "camera_move_start": 0.04, "camera_move_end": 0.65},
                "SHOT_03": {"projection": "equirectangular", "framing_start": f_eurasia_all, "framing_end": f_nsr_kara, "camera_move_start": 0.05, "camera_move_end": 0.55},
                "SHOT_04": {"projection": "equirectangular", "framing_start": f_nsr_kara, "framing_end": f_nsr_kara, "camera_move_start": 0.05, "camera_move_end": 0.45},
                "SHOT_05": {"projection": "equirectangular", "framing_start": f_nsr_kara, "framing_end": f_suez_corr, "camera_move_start": 0.04, "camera_move_end": 0.65},
                "SHOT_06": {"projection": "equirectangular", "framing_start": f_suez_corr, "framing_end": f_suez_corr, "camera_move_start": 0.05, "camera_move_end": 0.45},
                "SHOT_07": {"projection": "equirectangular", "framing_start": f_suez_corr, "framing_end": f_eurasia_all, "camera_move_start": 0.05, "camera_move_end": 0.65},
            },
            "overlays": {
                "SHOT_01": [_hud(1, 7, "TUYẾN BIỂN BẮC CỰC"), {"type": "teaser_strip", "text": "BẮC CỰC VS KÊNH SUEZ", "delay": 0.08, "reveal": 0.10, "end": 0.88}, {"type": "map_tape_label", "text": "TẠI SAO VẪN ĐI QUA SUEZ?", "x": 0.50, "y": 0.42, "delay": 0.34, "reveal": 0.12, "end": 0.90}, _caption("LỐI TẮT BẮC CỰC ĐÃ MỞ NHƯNG VẪN VẮNG TÀU?", delay=0.60)],
                "SHOT_02": [_hud(2, 7, "LỢI THẾ KHOẢNG CÁCH"), {"type": "location_data_label", "label": "TIẾT KIỆM HẢI TRÌNH", "value": "NGẮN HƠN ~40%", "x": 0.11, "y": 0.275, "delay": 0.14, "reveal": 0.10, "end": 0.90}, {"type": "map_tape_label", "text": "TUYẾN PHƯƠNG BẮC (NSR)", "x": 0.50, "y": 0.55, "delay": 0.38, "reveal": 0.12, "end": 0.90}, _caption("RÚT NGẮN GẦN MỘT NỬA HẢI TRÌNH", delay=0.62)],
                "SHOT_03": [_hud(3, 7, "RÀO CẢN BĂNG GIÁ"), {"type": "scientific_flow_field", "mode": "sea_ice", "x": 0.11, "y": 0.275, "x1": 0.89, "y1": 0.47, "delay": 0.08, "reveal": 0.10, "end": 0.88}, {"type": "documentary_photo_callout", "path": "assets/photos/arctic_icebreaker.jpg", "x": 0.48, "y": 0.51, "width": 0.40, "aspect": 0.65, "pin_x": 0.42, "pin_y": 0.36, "credit": "50 Years of Victory · Wikimedia CC BY 2.0", "license": "CC BY 2.0", "delay": 0.32, "reveal": 0.14, "end": 0.92}, _caption("BIỂN ĐÓNG BĂNG PHẦN LỚN THỜI GIAN", delay=0.60, top=0.73)],
                "SHOT_04": [_hud(4, 7, "CHI PHÍ VẬN HÀNH"), {"type": "location_data_label", "label": "PHỤ PHÍ BẮT BUỘC", "value": "TÀU PHÁ BĂNG & BẢO HIỂM", "x": 0.11, "y": 0.28, "delay": 0.14, "reveal": 0.12, "end": 0.90}, {"type": "keyword_badge", "text": "RỦI RO BĂNG GIÁ MÙA ĐÔNG", "x": 0.11, "y": 0.52, "delay": 0.38, "end": 0.90}, _caption("CHI PHÍ HỘ TỐNG ĐẨY GIÁ VẬN TẢI TĂNG VỌT", delay=0.62)],
                "SHOT_05": [_hud(5, 7, "LỢI THẾ KÊNH SUEZ"), {"type": "map_tape_label", "text": "KÊNH SUEZ · THÔNG SUỐT QUANH NĂM", "x": 0.50, "y": 0.29, "delay": 0.14, "reveal": 0.12, "end": 0.92}, {"type": "location_data_label", "label": "HẠ TẦNG", "value": "CẢNG TRUNG CHUYỂN DÀY ĐẶC", "x": 0.11, "y": 0.54, "delay": 0.38, "reveal": 0.12, "end": 0.90}, _caption("TÀU CHẠY 365 NGÀY · GHÉ NHIỀU CẢNG LỚN", delay=0.62)],
                "SHOT_06": [_hud(6, 7, "MẠCH MÁU THƯƠNG MẠI"), {"type": "data_callout", "text": "20.000+ LƯỢT/NĂM", "top": 0.28, "delay": 0.14, "reveal": 0.10, "end": 0.90}, {"type": "documentary_photo_callout", "path": "assets/photos/suez_ship.jpg", "x": 0.46, "y": 0.44, "width": 0.42, "aspect": 0.68, "pin_x": 0.44, "pin_y": 0.54, "credit": "Suez Container Ship · Wikimedia CC BY-SA 4.0", "license": "CC BY-SA 4.0", "delay": 0.36, "reveal": 0.14, "end": 0.94}, _caption("TỐI ƯU LỢI NHUẬN TRÊN TỪNG CHẶNG BIỂN", delay=0.62, top=0.735)],
                "SHOT_07": [_hud(7, 7, "TỔNG KẾT ĐỊA LÝ"), {"type": "map_tape_label", "text": "ỔN ĐỊNH HƠN > NGẮN HƠN", "x": 0.50, "y": 0.28, "delay": 0.14, "reveal": 0.12, "end": 0.92}, {"type": "location_data_label", "label": "KẾT LUẬN THƯƠNG MẠI", "value": "ỔN ĐỊNH QUANH NĂM", "x": 0.11, "y": 0.52, "delay": 0.38, "reveal": 0.12, "end": 0.92}, _caption("SUEZ VẪN LÀ TUYẾN HUYẾT MẠCH TOÀN CẦU", delay=0.60)],
            },
            "sfx_events": [
                {"shot_id": "SHOT_01", "cue": "riser", "at_seconds": 0.10, "role": "transition"},
                {"shot_id": "SHOT_02", "cue": "route_trace", "at_seconds": 0.25, "role": "foreground_accent"},
                {"shot_id": "SHOT_02", "cue": "ship_wake", "at_seconds": 0.65, "role": "ambience"},
                {"shot_id": "SHOT_03", "cue": "wind_sweep", "at_seconds": 0.18, "role": "ambience"},
                {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 0.95, "role": "foreground_accent"},
                {"shot_id": "SHOT_04", "cue": "hit", "at_seconds": 0.40, "role": "foreground_accent"},
                {"shot_id": "SHOT_05", "cue": "whoosh", "at_seconds": 0.12, "role": "transition"},
                {"shot_id": "SHOT_05", "cue": "ship_wake", "at_seconds": 0.55, "role": "ambience"},
                {"shot_id": "SHOT_06", "cue": "pop", "at_seconds": 0.35, "role": "foreground_accent"},
                {"shot_id": "SHOT_06", "cue": "tick", "at_seconds": 1.40, "role": "foreground_accent"},
                {"shot_id": "SHOT_07", "cue": "hit", "at_seconds": 0.25, "role": "foreground_accent"},
            ],
        },
    }


def _copy_base_assets(folder: Path) -> None:
    for sub in ("natural_earth", "nasa", "satellite"):
        src = TEMPLATE_EP / "assets" / sub
        dst = folder / "assets" / sub
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)


def _stage_photos(folder: Path, photo_pairs: list[tuple[str, str]], ep_id: str) -> None:
    if not photo_pairs:
        return
    cache_manifest_path = PHOTO_CACHE / "manifest.json"
    cache_manifest = json.loads(cache_manifest_path.read_text(encoding="utf-8")) if cache_manifest_path.is_file() else {}
    by_filename = {
        Path(str(v.get("file") or "")).name: v
        for v in cache_manifest.values()
        if isinstance(v, dict)
    }
    pdir = folder / "assets" / "photos"
    pdir.mkdir(parents=True, exist_ok=True)
    items = []
    for src_name, dst_name in photo_pairs:
        src = PHOTO_CACHE / src_name
        if not src.is_file():
            raise FileNotFoundError(f"missing verified documentary photo: {src}")
        dst = pdir / dst_name
        shutil.copy2(src, dst)
        meta = dict(by_filename.get(src_name) or {})
        items.append({
            "id": Path(dst_name).stem,
            "kind": "documentary_photo",
            "status": "READY",
            "path": f"assets/photos/{dst_name}",
            "provider": meta.get("provider", "wikimedia_commons"),
            "title": meta.get("title", dst_name),
            "page_url": meta.get("page_url", ""),
            "image_url": meta.get("image_url", ""),
            "license": meta.get("license", ""),
            "author": meta.get("author", ""),
            "width": meta.get("width", 0),
            "height": meta.get("height", 0),
            "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
        })
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "research_manifest.json").write_text(
        json.dumps({"episode_id": ep_id, "schema": "vebay.research.v1", "items": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def prepare_episode(ep_id: str, spec: dict[str, Any], *, skip_tts: bool = False) -> dict[str, Any]:
    folder = ROOT / "episodes" / ep_id
    folder.mkdir(parents=True, exist_ok=True)
    _copy_base_assets(folder)
    _stage_photos(folder, spec["photos"], ep_id)

    # Fix Diomede route coordinates cleanly
    if ep_id == "VEBAY_BENCH_05_ALASKA_RUSSIA":
        spec["routes"][0]["points"] = [[-169.06, 65.78], [-168.92, 65.76]]

    # 1. Write script.md
    lines = [f"EPISODE_ID: {ep_id}", "FORMAT: 9:16", "FPS: 60", "SCENE_TYPE: map_studio_stage", ""]
    for shot in spec["shots"]:
        lines.extend([
            f"## {shot['id'].replace('_', ' ')} — {shot['window'].replace('-', '–')}",
            f"VOICE: {shot['voice']}",
            f"HÌNH ẢNH: {shot['visual']}",
            "CHARACTERS:",
            f"POPUP: {shot['popup']}",
            f"SFX: {', '.join(shot['sfx'])}",
            f"MOTION RULE: {shot['motion']}",
            f"CAMERA RULE: {shot['camera']}",
            "SCENE TYPE: map_studio_stage",
            "",
        ])
    (folder / "script.md").write_text("\n".join(lines), encoding="utf-8")

    # 2. Write episode_config.json with verified style preset & timed domain SFX
    preset_cfg = load_preset(spec["preset"])
    ep_cfg = {
        "render_pipeline": "CINEMATIC_EARTH_MAP_ONLY",
        "geographic_renderer": "CINEMATIC_EARTH_CESIUM_V1",
        "auto_generate_assets": False,
        "character_render_mode": "DISABLED",
        "media_auto": False,
        "holdout": bool(spec.get("holdout", False)),
        "capability_tags": list(spec.get("capability_tags") or []),
        "content_style": {
            "tone": "documentary",
            "distribution": "viral_short",
            "pacing": "dynamic",
            "reaction_emphasis": False,
            "meme_timing": False,
        },
        "preset_config": preset_cfg,
        "overlays": spec["overlays"],
        "editorial": {
            "preset": spec["preset"],
            "safe_text_zone": {"top": 0.15, "bottom": 0.20, "left": 0.10, "right": 0.10},
        },
        "audio": {
            "bgm_gain_db": -22.5,
            "sfx_events": spec["sfx_events"],
        },
        "shot_editorial": {
            shot["id"]: {"transition": preset_cfg.get("transitions", {}).get("default", "cross_dissolve")}
            for shot in spec["shots"][1:]
        },
    }
    (folder / "episode_config.json").write_text(json.dumps(ep_cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. Write map_data.json
    map_data = {
        "schema": "vebay.map-data.v1",
        "status": "READY",
        "sources": [
            {
                "id": "natural_earth_country",
                "path": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
                "source_url": NE_URL,
                "license": "Public domain",
                "sha256": NE_SHA,
                "citation": "Natural Earth 1:10m country polygons, label points, v5.1.2",
            }
        ],
        "layers": {
            "boundary_dataset": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
            "disputed_areas_dataset": "assets/natural_earth/ne_10m_admin_0_disputed_areas.geojson",
            "disputed_areas_provenance": {"source_url": DISP_URL, "license": "Public domain", "sha256": DISP_SHA},
            "countries": spec["countries"],
            "routes": spec["routes"],
            "events": spec["events"],
        },
        "shot_overrides": spec["shot_overrides"],
    }
    (folder / "map_data.json").write_text(json.dumps(map_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Materialize all required SFX cues locally inside episode/audio/sfx/
    ensure_sfx_library()
    cues = {str(item["cue"]) for item in spec["sfx_events"]}
    materialize_episode_sfx(folder, cues, ROOT)

    # 5. Parse script + enrich flags + validate geographic integrity immediately
    timeline = parse_script(folder)
    geo_report = audit_geographic_integrity(folder, timeline)
    if geo_report.get("status") != "PASS":
        raise RuntimeError(f"{ep_id} failed geographic QA: {geo_report}")

    # 6. Synthesize real Vietnamese voice via VieNeu-TTS
    tts_manifest = folder / "audio" / "tts_manifest.json"
    all_wavs = all((folder / "audio" / f"{s['id']}.wav").is_file() for s in spec["shots"])
    if not (skip_tts and tts_manifest.is_file() and all_wavs):
        tts = synthesize_episode(folder)
    else:
        tts = json.loads(tts_manifest.read_text(encoding="utf-8"))
    total_sec = round(sum(float(s["duration_seconds"]) for s in tts.get("shots") or []), 2)
    return {
        "episode_id": ep_id,
        "shots": len(spec["shots"]),
        "total_voice_seconds": total_sec,
        "geo_status": geo_report["status"],
        "holdout": bool(spec.get("holdout", False)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare 10 VEBAY 18.0 benchmark scenarios")
    parser.add_argument("--episodes", nargs="*", help="Subset of scenario IDs (default: all 10)")
    parser.add_argument("--skip-existing-tts", action="store_true")
    args = parser.parse_args()

    specs = _build_specs()
    targets = args.episodes or SCENARIO_IDS
    summary = []
    for ep_id in targets:
        if ep_id not in specs:
            raise SystemExit(f"Unknown scenario: {ep_id}")
        res = prepare_episode(ep_id, copy.deepcopy(specs[ep_id]), skip_tts=args.skip_existing_tts)
        summary.append(res)
        print("PREPARED:", json.dumps(res, ensure_ascii=False), flush=True)
    print("SUMMARY_COUNT:", len(summary))


if __name__ == "__main__":
    main()
