"""Author ten source-backed, short geography episodes for UI acceptance.

This command creates episode inputs only. Rendering and artistic QA must run
through the Studio production job and inspection of each actual MP4.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from engine.original_sfx_kit import resolve_scripted_cues


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "episodes/EP_058_NEW_PROJECT_261203_092151/assets/natural_earth/ne_10m_admin_0_countries.geojson"
SOURCE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_admin_0_countries.geojson"
SCENARIOS = [
    ("01_JAPAN_KOREA", "JPN", "KOR", "Nhật Bản", "Hàn Quốc", "flight", "whoosh_transition", "pop_ui"),
    ("02_INDONESIA_AUSTRALIA", "IDN", "AUS", "Indonesia", "Úc", "shipping", "riser_short", "pop_ui"),
    ("03_CHILE_ARGENTINA", "CHL", "ARG", "Chile", "Argentina", "transport", "pop_ui", "impact_low"),
    ("04_ICELAND_BRITAIN", "ISL", "GBR", "Iceland", "Anh", "flight", "whoosh_transition", "riser_short"),
    ("05_ITALY_GERMANY", "ITA", "DEU", "Ý", "Đức", "transport", "impact_low", "pop_ui"),
    ("06_EGYPT_SAUDI", "EGY", "SAU", "Ai Cập", "Ả Rập Xê Út", "shipping", "riser_short", "alert_graphic"),
    ("07_MADAGASCAR_MOZAMBIQUE", "MDG", "MOZ", "Madagascar", "Mozambique", "shipping", "whoosh_transition", "pop_ui"),
    ("08_CANADA_USA", "CAN", "USA", "Canada", "Mỹ", "flight", "riser_short", "impact_low"),
    ("09_MEXICO_USA", "MEX", "USA", "Mexico", "Mỹ", "transport", "pop_ui", "alert_graphic"),
    ("10_NORWAY_SWEDEN", "NOR", "SWE", "Na Uy", "Thụy Điển", "transport", "whoosh_transition", "pop_ui"),
]

# Each input asks a different geographic question.  These are script data,
# never renderer branches; a UI render is still required for acceptance.
STORIES = {
    "01_JAPAN_KOREA": (
        "Nhật Bản và Hàn Quốc gần nhau đến mức nào?",
        "Giữa họ là biển; đường nối sáng chỉ giúp so vị trí, không phải đường bay thật.",
        "HAI BỜ BIỂN", "ĐỊNH VỊ, KHÔNG PHẢI HÀNH TRÌNH", True),
    "02_INDONESIA_AUSTRALIA": (
        "Indonesia có thật sự chạm tới nước Úc không?",
        "Nhìn từ trên cao, các đảo và bờ bắc nước Úc cách nhau bởi biển.",
        "QUẦN ĐẢO VÀ LỤC ĐỊA", "KHOẢNG BIỂN Ở GIỮA", True),
    "03_CHILE_ARGENTINA": (
        "Một đường biên chia Chile và Argentina như thế nào?",
        "Hai lãnh thổ sát nhau; soi đường biên trên bản đồ, không vẽ tuyến giao thông.",
        "HAI BÊN DÃY ANDES", "CHUNG BIÊN GIỚI", False),
    "04_ICELAND_BRITAIN": (
        "Iceland và Anh nằm ở đâu giữa Bắc Đại Tây Dương?",
        "Đường nối này cho thấy vị trí tương đối, không mô tả một chuyến bay có thật.",
        "HAI ĐẢO BẮC ĐẠI TÂY DƯƠNG", "SƠ ĐỒ VỊ TRÍ", True),
    "05_ITALY_GERMANY": (
        "Ý và Đức có chung biên giới không?",
        "Không. Giữa hai nước còn có Áo và Thụy Sĩ; đừng hiểu đường nối là biên giới.",
        "CÂU HỎI BẪY", "KHÔNG CHUNG BIÊN GIỚI", False),
    "06_EGYPT_SAUDI": (
        "Ai Cập và Ả Rập Xê Út nhìn nhau qua vùng biển nào?",
        "Biển Đỏ nằm giữa hai bờ; tuyến sáng chỉ là sơ đồ định vị.",
        "HAI BỜ BIỂN ĐỎ", "BIỂN ĐỎ Ở GIỮA", True),
    "07_MADAGASCAR_MOZAMBIQUE": (
        "Vì sao Madagascar tách biệt khỏi đất liền châu Phi?",
        "Kênh Mozambique nằm giữa đảo và đất liền; hai vùng được tô cờ khác nhau.",
        "ĐẢO VÀ ĐẤT LIỀN", "KÊNH MOZAMBIQUE", True),
    "08_CANADA_USA": (
        "Canada và Mỹ chia nhau một đường biên khổng lồ ở đâu?",
        "Cả hai lãnh thổ hiện cùng lúc; đường biên sáng giữ nguyên khi camera dịch chuyển.",
        "HAI LÃNH THỔ RỘNG LỚN", "ĐƯỜNG BIÊN LIỀN MẠCH", False),
    "09_MEXICO_USA": (
        "Mexico và Mỹ gặp nhau ở đâu trên bản đồ?",
        "Đây là ranh giới đất liền, không phải tuyến người hay hàng hóa đang di chuyển.",
        "ĐỊNH VỊ BẮC MỸ", "BIÊN GIỚI ĐẤT LIỀN", False),
    "10_NORWAY_SWEDEN": (
        "Na Uy và Thụy Điển chia nhau bán đảo Scandinavia thế nào?",
        "Hai quốc gia hiện bằng hai sắc cờ; viền lãnh thổ vẫn bám theo địa hình.",
        "BÁN ĐẢO SCANDINAVIA", "HAI NƯỚC LÁNG GIỀNG", False),
}

INTERMEDIATE = {
    "05_ITALY_GERMANY": [("AUT", "Áo"), ("CHE", "Thụy Sĩ")],
}


def points(value):
    if isinstance(value, list) and len(value) == 2 and all(isinstance(v, (float, int)) for v in value):
        yield value
    elif isinstance(value, list):
        for child in value:
            yield from points(child)


def framing(coords, pad_lon=5, pad_lat=5):
    lons = [float(p[0]) for p in coords]
    lats = [float(p[1]) for p in coords]
    return {"lon_min": max(-180, min(lons) - pad_lon),
            "lon_max": min(180, max(lons) + pad_lon),
            "lat_min": max(-85, min(lats) - pad_lat),
            "lat_max": min(85, max(lats) + pad_lat)}


def main():
    features = {f["properties"]["ADM0_A3"]: f for f in json.loads(SOURCE.read_text(encoding="utf-8"))["features"]}
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    for name, origin, destination, origin_vi, destination_vi, route_type, cue1, cue2 in SCENARIOS:
        hook, answer, hook_title, answer_title, draw_connector = STORIES[name]
        episode_id = "EP_QA10_" + name
        folder = ROOT / "episodes" / episode_id
        folder.mkdir(parents=True, exist_ok=True)
        audio = folder / "audio"
        audio.mkdir(exist_ok=True)
        (audio / "voice_config.json").write_text(
            json.dumps({"provider": "vieneu", "mode": "v3turbo",
                        "voice_id": "Phất Bậy", "voice_profile": "owner_cloned_v3turbo",
                        "owner_voice_active": True, "speed": 1.0}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        resolve_scripted_cues(audio / "sfx", [cue1, cue2])
        target = folder / "assets/natural_earth/ne_10m_admin_0_countries.geojson"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file():
            shutil.copy2(SOURCE, target)
        first, second = features[origin]["properties"], features[destination]["properties"]
        a = [float(first["LABEL_X"]), float(first["LABEL_Y"])]
        b = [float(second["LABEL_X"]), float(second["LABEL_Y"])]
        middle = INTERMEDIATE.get(name, [])
        local_frame = framing(list(points(features[origin]["geometry"]["coordinates"])), 4, 4)
        route_frame = framing([a, b] + [[float(features[iso]["properties"]["LABEL_X"]),
                                         float(features[iso]["properties"]["LABEL_Y"])]
                                        for iso, _ in middle], 4, 5)
        second_visual = (
            f"Kéo camera ra đủ thấy hai nước, vẽ đường nối vị trí từ điểm nhãn Natural Earth của {origin_vi} đến {destination_vi}. Giữ nhãn SƠ ĐỒ MINH HỌA; điểm đến xung sáng. Không trình bày là tuyến giao thông thật."
            if draw_connector else
            f"Kéo camera ra đủ thấy hai lãnh thổ {origin_vi} và {destination_vi}; viền quốc gia thứ hai tự vẽ rồi giữ sáng. Không vẽ đường thẳng giả làm biên giới hoặc tuyến di chuyển."
        )
        second_motion = ("route_draw, event_pulse, hold" if draw_connector
                         else "border_trace, territory_fill, event_pulse, hold")
        script = f"""EPISODE_ID: {episode_id}
FORMAT: 9:16
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: {hook}
HÌNH ẢNH: Địa cầu NASA hướng về {origin_vi}; vẽ viền quốc gia một lần, phủ cờ chìm trong đúng polygon lãnh thổ, giữ sáng đến hết clip. Không thêm địa lý suy đoán.
CHARACTERS:
POPUP: {hook_title}
SFX: {cue1}
MOTION RULE: earth_reveal, border_trace, territory_fill, hold
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:10
VOICE: {answer}
HÌNH ẢNH: {second_visual}
CHARACTERS:
POPUP: {answer_title}
SFX: {cue2}
MOTION RULE: {second_motion}
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage
"""
        (folder / "script.md").write_text(script, encoding="utf-8")
        data = {
            "schema": "vebay.map-data.v1", "status": "READY",
            "sources": [{"id": "natural_earth_country", "path": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
                         "source_url": SOURCE_URL, "license": "Public domain", "sha256": digest,
                         "citation": "Natural Earth 1:10m country polygons, label points, v5.1.2"}],
            "layers": {
                "countries": [{"id": f"{origin.lower()}_outline", "name": origin_vi,
                               "iso_a3": origin, "source_id": "natural_earth_country",
                               "fact_status": "verified", "reveal_shot": "SHOT_01",
                               "visible_shots": ["SHOT_01", "SHOT_02"],
                               "border_color": [255, 219, 116], "border_width": 3.2,
                               "color": [66, 168, 193], "alpha": 55},
                              {"id": f"{destination.lower()}_outline", "name": destination_vi,
                               "iso_a3": destination, "source_id": "natural_earth_country",
                               "fact_status": "verified", "reveal_shot": "SHOT_02",
                               "visible_shots": ["SHOT_02"],
                               "border_color": [255, 213, 123], "border_width": 3.2,
                               "color": [255, 164, 92], "alpha": 52}] +
                             [{"id": f"{iso.lower()}_outline", "name": label,
                               "iso_a3": iso, "source_id": "natural_earth_country",
                               "fact_status": "verified", "reveal_shot": "SHOT_02",
                               "visible_shots": ["SHOT_02"],
                               "border_color": [255, 238, 179], "border_width": 3.0,
                               "color": [172, 180, 196], "alpha": 50}
                              for iso, label in middle],
                "routes": ([{"id": f"{origin.lower()}_{destination.lower()}_schematic",
                            "label": f"{origin_vi} – {destination_vi}", "type": route_type,
                            "points": [a, b], "fact_status": "illustrative", "schematic": True,
                            "disclosure_label": "SƠ ĐỒ MINH HỌA", "source_id": "natural_earth_country",
                            "source_url": SOURCE_URL,
                            "citation": "Straight conceptual connector between Natural Earth label points; not an actual route",
                            "reveal_shot": "SHOT_02", "visible_shots": ["SHOT_02"],
                            "reveal_start": .12, "reveal_end": .85,
                            "start_label": origin_vi, "end_label": destination_vi,
                            "color": [76, 221, 236], "width": 3.3}] if draw_connector else []),
                "events": [{"id": f"{destination.lower()}_locator", "lon": b[0], "lat": b[1],
                            "fact_status": "verified", "source_id": "natural_earth_country",
                            "event_shot": "SHOT_02", "visible_shots": ["SHOT_02"],
                            "start": .58, "end": .94, "color": [255, 211, 104], "rings": 2,
                            "pulse_cycles": 1.3}],
            },
            "shot_overrides": {
                "SHOT_01": {"projection": "globe", "framing_start": local_frame,
                            "framing_end": local_frame, "center_lon_start": a[0]-6,
                            "center_lat_start": a[1]+3, "center_lon_end": a[0],
                            "center_lat_end": a[1], "camera_move_start": .02,
                            "camera_move_end": .34, "range_start": 7000000,
                            "range_end": max(1800000, (local_frame["lon_max"]-local_frame["lon_min"])*120000)},
                "SHOT_02": {"projection": "equirectangular", "framing_start": local_frame,
                            "framing_end": route_frame, "camera_motion": "hold_drift",
                            "camera_move_start": .02, "camera_move_end": .30},
            },
        }
        (folder / "map_data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(episode_id)


if __name__ == "__main__":
    main()
