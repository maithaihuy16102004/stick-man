"""Script preflight validator, ChatGPT Markdown auto-fixer, SFX stager, and prompt pack builder.

Keeps per-episode Markdown clean before ``engine.universal_script_parser`` and
``engine.production_pipeline`` run, without touching shared Track B engine code.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from engine import media_warehouse
from engine.scene_type_registry import resolve_scene_type


DEFAULT_SFX_CATALOG: tuple[dict[str, str], ...] = (
    {"id": "soft_swoosh", "role": "transition"},
    {"id": "whoosh", "role": "transition"},
    {"id": "riser", "role": "transition"},
    {"id": "tiny_chime", "role": "foreground_accent"},
    {"id": "soft_pop", "role": "foreground_accent"},
    {"id": "comic_pop", "role": "foreground_accent"},
    {"id": "pop", "role": "foreground_accent"},
    {"id": "marimba_accent", "role": "foreground_accent"},
    {"id": "location_ping", "role": "foreground_accent"},
    {"id": "route_trace", "role": "foreground_accent"},
    {"id": "tick", "role": "foreground_accent"},
    {"id": "hit", "role": "foreground_accent"},
    {"id": "bass_drop", "role": "foreground_accent"},
    {"id": "gate_mech", "role": "foreground_accent"},
    {"id": "water_plop", "role": "foreground_accent"},
    {"id": "water_flow", "role": "ambience"},
    {"id": "ship_wake", "role": "ambience"},
    {"id": "aircraft_hum", "role": "ambience"},
    {"id": "wind_sweep", "role": "ambience"},
    {"id": "train_pass", "role": "movement_bed"},
    {"id": "cloth_anticipation", "role": "transition"},
    {"id": "wood_pop", "role": "foreground_accent"},
    {"id": "metal_latch", "role": "foreground_accent"},
    {"id": "scissors_snip", "role": "foreground_accent"},
    {"id": "comic_boing_soft", "role": "foreground_accent"},
    {"id": "breath_swell", "role": "transition"},
    {"id": "sub_boom", "role": "foreground_accent"},
    {"id": "ui_tick", "role": "foreground_accent"},
    {"id": "ping", "role": "foreground_accent"},
    {"id": "sub_hit", "role": "foreground_accent"},
    {"id": "radar_ping", "role": "foreground_accent"},
)

SFX_SYNONYMS: dict[str, str] = {
    "swoosh": "soft_swoosh",
    "swish": "soft_swoosh",
    "whoosh_transition": "soft_swoosh",
    "transition_whoosh": "soft_swoosh",
    "fast_whoosh": "whoosh",
    "speed_whoosh": "whoosh",
    "speed_ramp_whoosh": "whoosh",
    "globe_arc_whoosh": "whoosh",
    "orbital_whoosh": "whoosh",
    "whip_pan": "whoosh",
    "whip_whoosh": "whoosh",
    "wipe_whoosh": "soft_swoosh",
    "wipe_swoosh": "soft_swoosh",
    "heavy_lock": "gate_mech",
    "warm_hum": "breath_swell",
    "beacon_ping": "radar_ping",
    "digital_ping": "ping",
    "air_whoosh": "soft_swoosh",
    "slide": "soft_swoosh",
    "transition": "soft_swoosh",
    "whoosh_in": "whoosh",
    "whoosh_out": "soft_swoosh",
    "ding": "tiny_chime",
    "bell": "tiny_chime",
    "chime": "tiny_chime",
    "sparkle": "tiny_chime",
    "shine": "tiny_chime",
    "magic_chime": "tiny_chime",
    "ping": "location_ping",
    "map_ping": "location_ping",
    "radar": "radar_ping",
    "radar_ping": "radar_ping",
    "sub_hit": "sub_hit",
    "clash_hit": "sub_hit",
    "pin": "location_ping",
    "marker_ping": "location_ping",
    "beep": "location_ping",
    "click": "tick",
    "clock": "tick",
    "clock_tick": "tick",
    "tick_tock": "tick",
    "counter": "tick",
    "typing": "tick",
    "bubble": "soft_pop",
    "pop_up": "soft_pop",
    "popup": "soft_pop",
    "card_pop": "soft_pop",
    "text_pop": "soft_pop",
    "boing": "comic_pop",
    "bounce": "comic_pop",
    "cartoon_pop": "comic_pop",
    "boom": "hit",
    "impact": "hit",
    "slam": "hit",
    "thud": "hit",
    "drum_hit": "hit",
    "punch": "hit",
    "explosion": "bass_drop",
    "sub_drop": "bass_drop",
    "deep_bass": "bass_drop",
    "drop": "bass_drop",
    "tension": "riser",
    "tension_riser": "riser",
    "build_up": "riser",
    "suspense": "riser",
    "splash": "water_plop",
    "plop": "water_plop",
    "water_drop": "water_plop",
    "droplet": "water_plop",
    "ocean": "water_flow",
    "waves": "water_flow",
    "sea": "water_flow",
    "river": "water_flow",
    "stream": "water_flow",
    "water": "water_flow",
    "ship": "ship_wake",
    "boat": "ship_wake",
    "vessel": "ship_wake",
    "ferry": "ship_wake",
    "ship_horn": "ship_wake",
    "plane": "aircraft_hum",
    "jet": "aircraft_hum",
    "flight": "aircraft_hum",
    "airplane": "aircraft_hum",
    "drone": "aircraft_hum",
    "train": "train_pass",
    "rail": "train_pass",
    "railway": "train_pass",
    "wind": "wind_sweep",
    "breeze": "wind_sweep",
    "gust": "wind_sweep",
    "storm_wind": "wind_sweep",
    "route": "route_trace",
    "draw": "route_trace",
    "line_draw": "route_trace",
    "pen": "route_trace",
    "scribble": "route_trace",
    "lock": "gate_mech",
    "gate": "gate_mech",
    "gear": "gate_mech",
    "mechanical": "gate_mech",
    "marimba": "marimba_accent",
    "woodblock": "marimba_accent",
    "note": "marimba_accent",
    "rustle": "cloth_anticipation",
    "cloth": "cloth_anticipation",
    "wood": "wood_pop",
    "knock": "wood_pop",
    "latch": "metal_latch",
    "metal_click": "metal_latch",
    "snip": "scissors_snip",
    "scissors": "scissors_snip",
    "boing_soft": "comic_boing_soft",
    "spring_soft": "comic_boing_soft",
    "breath": "breath_swell",
    "inhale": "breath_swell",
    "whoosh_globe": "whoosh",
    "whoosh_fast": "whoosh",
    "jet_flyby": "aircraft_hum",
    "jet_afterburner": "aircraft_hum",
    "helicopter_rotor": "aircraft_hum",
    "digital_lock": "gate_mech",
    "engine_hum": "train_pass",
    "tank_tread": "train_pass",
    "pop_pin": "soft_pop",
    "pin_drop_pop": "soft_pop",
    "building_pop": "wood_pop",
    "draw_line_neon": "route_trace",
    "pen_stroke_draw": "route_trace",
    "camera_shutter": "metal_latch",
    "sonar_ping": "radar_ping",
    "radar_sweep": "radar_ping",
    "thunder_low": "bass_drop",
    "thunder_crack": "bass_drop",
    "sub_boom": "bass_drop",
    "missile_launch": "whoosh",
    "data_tick": "ui_tick",
    "count_up_tick": "ui_tick",
    "typewriter_tick": "tick",
    "chime_gold": "tiny_chime",
    "chime_reveal": "tiny_chime",
    "cinematic_riser": "riser",
    "clean_hit": "hit",
    "stamp_impact": "hit",
    "glitch_burst": "tick",
    "rain_ambience": "water_flow",
    "wind_howl": "wind_sweep",
    "ship_horn_low": "ship_wake",
    "strong_whoosh": "whoosh",
    "fast_dive": "whoosh",
    "jet_pass": "aircraft_hum",
    "fast_flyby": "aircraft_hum",
    "digital_unlock": "gate_mech",
    "card_slide": "soft_swoosh",
    "camera_snap": "metal_latch",
    "deep_thump": "sub_hit",
    "badge_shine": "tiny_chime",
    "fading_end": "breath_swell",
}

SILENT_SFX_TOKENS = frozenset({"", "none", "không", "khong", "silence", "silent", "null", "n/a", "-"})

PURE_SAFE_MOTION_RULES: tuple[str, ...] = (
    "reveal",
    "fly_to",
    "push_in",
    "zoom_out",
    "hold",
    "count_up",
    "data_callout",
    "kinetic_headline",
)

COUNTRY_LAYER_MOTION_RULES: tuple[str, ...] = (
    "border_trace",
    "boundary_reveal",
    "territory_fill",
    "highlight",
)

SAFE_SCRIPT_MOTION_RULES: tuple[str, ...] = PURE_SAFE_MOTION_RULES + COUNTRY_LAYER_MOTION_RULES

MAP_DATA_ONLY_MOTION_RULES: frozenset[str] = frozenset({
    "route_draw",
    "shipping_flow",
    "route_follow",
    "army_movement",
    "army_advance",
    "control_zone_reveal",
    "control_zone_shrink",
    "control_zone_fade",
    "reveal_control_zones",
    "retreat_route_draw",
    "dual_route_draw",
    "route_compare",
    "route_converge",
    "flank_breakthrough",
    "encirclement_close",
    "event_pulse",
    "destination_pulse",
    "highlight_flanks",
    "urban_combat_pulse",
    "link_up",
    "strength_decrease",
    "supply_warning",
    "route_fade",
})

LEGACY_MOTION_ALIAS_MAP: dict[str, str] = {
    "border_draw_once_if_needed": "border_trace",
    "layer_reveal": "reveal",
    "marker_move": "fly_to",
    "route_progress": "highlight",
    "route_trace": "fly_to",
    "shake": "highlight",
    "camera_shake": "highlight",
    "impact_shake": "highlight",
    "push": "push_in",
    "zoom_in": "push_in",
    "follow": "fly_to",
    "pan": "fly_to",
    "earth_reveal": "reveal",
    "surface_tracking": "fly_to",
    "marker_ping": "highlight",
    "photo_popup": "data_callout",
    "location_connector": "data_callout",
    "slide": "data_callout",
    "soft_fill": "territory_fill",
    "mask_reveal": "reveal",
    "fade": "hold",
}

SAFE_CAMERA_RULES: tuple[str, ...] = (
    "wide_establish",
    "smooth_fly_to",
    "slow_push_in",
    "pull_back_context",
    "overhead_locked",
    "gentle_pan",
    "gentle_orbit",
)

CAMERA_RULE_ALIASES: dict[str, str] = {
    "push_in_focus": "slow_push_in",
    "zoom_in": "slow_push_in",
    "push_in": "slow_push_in",
    "whip_zoom": "slow_push_in",
    "tracking_follow": "smooth_fly_to",
    "follow": "smooth_fly_to",
    "fly_in": "smooth_fly_to",
    "fly_to": "smooth_fly_to",
    "continuous_geographic_fly_to": "smooth_fly_to",
    "zoom_out": "pull_back_context",
    "pull_back": "pull_back_context",
    "establish": "wide_establish",
    "pan": "gentle_pan",
    "orbit": "gentle_orbit",
    "locked": "overhead_locked",
}

WAREHOUSE_INTENTS: tuple[tuple[str, str], ...] = (
    ("impact", "Va chạm, cú sốc, sự kiện mạnh (va chạm, đâm, impact, hit)"),
    ("movement", "Chuyển động nhanh, lao tới, tăng tốc (chạy, lao, vút, rush)"),
    ("surprise", "Bất ngờ, giật mình, quay xe (bất ngờ, ngạc nhiên, shocked)"),
    ("awkward", "Khựng lại, ngơ ngác, khó xử (bối rối, lúng túng, awkward)"),
    ("reveal", "Hé lộ, phát hiện sự thật (phát hiện, lộ ra, mở ra, reveal)"),
    ("bounce", "Bật nảy, chuyển nhịp nhẹ (nảy, bật, bounce)"),
    ("error", "Sai lầm, thất bại, sự cố (sai, thất bại, lỗi, error)"),
    ("comedy", "Châm biếm nhẹ, mỉa mai đúng ngữ cảnh (hài, bật cười)"),
    ("dramatic", "Cao trào, căng thẳng lịch sử/địa chính trị (cao trào, kịch tính)"),
    ("notification", "Tin nóng, cảnh báo số liệu (thông báo, tin nhắn)"),
    ("tension", "Hồi hộp, đối đầu, chờ đợi (căng thẳng, hồi hộp, tension)"),
    ("stop", "Dừng đột ngột, điểm gãy (dừng, phanh, khựng, stop)"),
)

FALLBACK_COUNTRY_ENTRIES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("VNM", "VN", "Việt Nam", ("việt nam", "vietnam", "viet nam")),
    ("AUS", "AU", "Úc", ("úc", "nước úc", "australia")),
    ("JPN", "JP", "Nhật Bản", ("nhật bản", "japan")),
    ("KOR", "KR", "Hàn Quốc", ("hàn quốc", "south korea", "korea")),
    ("PRK", "KP", "Triều Tiên", ("triều tiên", "north korea")),
    ("CHN", "CN", "Trung Quốc", ("trung quốc", "china")),
    ("USA", "US", "Hoa Kỳ", ("mỹ", "hoa kỳ", "united states", "united states of america", "usa")),
    ("RUS", "RU", "Nga", ("nga", "russia")),
    ("GBR", "GB", "Anh", ("anh", "united kingdom", "great britain")),
    ("FRA", "FR", "Pháp", ("pháp", "france")),
    ("DEU", "DE", "Đức", ("đức", "germany")),
    ("IND", "IN", "Ấn Độ", ("ấn độ", "india")),
    ("SAU", "SA", "Ả Rập Xê Út", ("ả rập xê út", "saudi arabia")),
    ("SGP", "SG", "Singapore", ("singapore", "xingapo")),
    ("MYS", "MY", "Malaysia", ("malaysia", "ma lai xi a")),
    ("IDN", "ID", "Indonesia", ("indonesia", "in đô nê xi a")),
    ("THA", "TH", "Thái Lan", ("thái lan", "thailand")),
    ("TWN", "TW", "Đài Loan", ("đài loan", "taiwan")),
    ("UKR", "UA", "Ukraina", ("ukraine", "ucraina")),
    ("ISR", "IL", "Israel", ("israel",)),
    ("IRN", "IR", "Iran", ("iran",)),
    ("EGY", "EG", "Ai Cập", ("ai cập", "egypt")),
    ("PAN", "PA", "Panama", ("panama",)),
    ("TUR", "TR", "Thổ Nhĩ Kỳ", ("thổ nhĩ kỳ", "turkey", "türkiye")),
    ("DNK", "DK", "Đan Mạch", ("đan mạch", "denmark", "copenhagen")),
    ("BEL", "BE", "Bỉ", ("nước bỉ", "vương quốc bỉ", "brussels", "belgium", "baarle-hertog", "antwerp")),
    ("KHM", "KH", "Campuchia", ("campuchia", "cambodia", "funan techo", "kandal", "phnom penh", "tonle sap", "biển hồ", "siem reap")),
    ("OMN", "OM", "Oman", ("oman", "musandam", "khasab")),
    ("NLD", "NL", "Hà Lan", ("hà lan", "netherlands", "the hague", "baarle-nassau", "ijsselmeer", "afsluitdijk", "flevoland", "almere")),
    ("BRA", "BR", "Brazil", ("brazil", "brasil", "foz do iguaçu", "sông paraná")),
    ("PRY", "PY", "Paraguay", ("paraguay", "hernandarias", "itaipu")),
)

EXTRA_COUNTRY_ALIASES_VI: dict[str, str] = {
    "mỹ": "USA",
    "hoa kỳ": "USA",
    "úc": "AUS",
    "anh": "GBR",
    "ả rập xê út": "SAU",
    "hàn quốc": "KOR",
    "nhật bản": "JPN",
    "trung quốc": "CHN",
    "việt nam": "VNM",
    "nga": "RUS",
    "pháp": "FRA",
    "đức": "DEU",
    "ấn độ": "IND",
    "thái lan": "THA",
    "đài loan": "TWN",
    "triều tiên": "PRK",
    "ai cập": "EGY",
    "thổ nhĩ kỳ": "TUR",
    "đan mạch": "DNK",
    "nước bỉ": "BEL",
    "campuchia": "KHM",
    "oman": "OMN",
    "hà lan": "NLD",
    "brazil": "BRA",
    "paraguay": "PRY",
}

_CANONICAL_SHOT_RE = re.compile(r"^(?:#{1,3}\s*)?SHOT\s*(\d{1,6})(?!\d)\s*(?:[—–:| -]\s*)?(.*)$", re.I)
_FLEX_SHOT_RE = re.compile(
    r"^(?:#{1,6}\s*)?(?:[-*•]\s*)?(?:[*_`]{1,3})?(?:SHOT|CẢNH|CANH)\s*(\d+)\b(.*)$",
    re.I,
)
_CLOCK_RE = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?(?:[.,](\d{1,3}))?")
_STRICT_CLOCK_RE = re.compile(r"(?<![\d.,:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![.,:\d])")
_FRACTIONAL_CLOCK_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?[.,]\d+")
_SEC_RANGE_RE = re.compile(r"(\d{1,4}(?:[.,]\d{1,3})?)\s*(?:s|giây|sec)\b", re.I)
_CANONICAL_FIELD_RE = re.compile(
    r"^\s*(VOICE|HÌNH[ _]ẢNH|HINH[ _]ANH|POPUP|SFX|MOTION[ _]RULE|CAMERA[ _]RULE|SCENE[ _]TYPE|CHARACTERS|STICKMAN|ASSET[ _]URL|IMAGE[ _]URL|PHOTO[ _]URL|ASSET[ _]LICENSE|IMAGE[ _]LICENSE|PHOTO[ _]LICENSE|ASSET[ _]CREDIT|IMAGE[ _]CREDIT|PHOTO[ _]CREDIT|ASSET[ _]CAPTION|IMAGE[ _]CAPTION)\s*:\s*(.*)$",
    re.I,
)

_FIELD_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ASSET LICENSE", ("ASSET LICENSE", "ASSET_LICENSE", "IMAGE LICENSE", "IMAGE_LICENSE", "PHOTO LICENSE", "PHOTO_LICENSE", "LICENSE", "GIẤY PHÉP")),
    ("ASSET CREDIT", ("ASSET CREDIT", "ASSET_CREDIT", "IMAGE CREDIT", "IMAGE_CREDIT", "PHOTO CREDIT", "PHOTO_CREDIT", "CREDIT", "NGUỒN ẢNH")),
    ("ASSET CAPTION", ("ASSET CAPTION", "ASSET_CAPTION", "IMAGE CAPTION", "IMAGE_CAPTION", "CAPTION", "CHÚ THÍCH")),
    ("ASSET URL", ("ASSET URL", "ASSET_URL", "IMAGE URL", "IMAGE_URL", "PHOTO URL", "PHOTO_URL")),
    ("CAMERA RULE", ("CAMERA RULE", "CAMERA_RULE", "CAMERA", "GÓC QUAY")),
    ("MOTION RULE", ("MOTION RULE", "MOTION_RULE", "MOTION", "CHUYỂN ĐỘNG", "HIỆU ỨNG BẢN ĐỒ")),
    ("SCENE TYPE", ("SCENE TYPE", "SCENE_TYPE", "LOẠI CẢNH")),
    ("CHARACTERS", ("CHARACTERS", "NHÂN VẬT")),
    ("STICKMAN", ("STICKMAN",)),
    ("HÌNH ẢNH", ("HÌNH ẢNH MINH HỌA", "HÌNH ẢNH", "HINH ANH", "VISUAL", "CẢNH QUAY", "MINH HỌA", "SCENE")),
    ("POPUP", ("POPUP", "ON-SCREEN TEXT", "ON SCREEN TEXT", "CHỮ HIỆN", "TEXT OVERLAY", "KINETIC TEXT", "SUBTITLE", "TEXT")),
    ("SFX", ("SFX", "ÂM THANH", "AM THANH", "SOUND EFFECT", "HIỆU ỨNG ÂM THANH", "SOUND")),
    ("VOICE", ("VOICE", "VOICEOVER", "VOICE OVER", "NARRATION", "NARRATOR", "LỜI BÌNH", "LỜI THOẠI", "THUYẾT MINH")),
)

_GLOBAL_KEY_ALIASES: dict[str, str] = {
    "EPISODE_ID": "EPISODE_ID",
    "EPISODE ID": "EPISODE_ID",
    "FORMAT": "FORMAT",
    "TỶ LỆ": "FORMAT",
    "ASPECT": "FORMAT",
    "FPS": "FPS",
    "KHUNG HÌNH": "FPS",
    "SCENE_TYPE": "SCENE_TYPE",
    "SCENE TYPE": "SCENE_TYPE",
}

_TRAILING_PROSE_STARTS = (
    "hy vọng",
    "chúc bạn",
    "bạn có muốn",
    "nếu bạn muốn",
    "nếu bạn cần",
    "hãy cho tôi biết",
    "cho tôi biết",
    "lưu ý:",
    "lưu ý chung:",
    "ghi chú:",
    "giải thích:",
    "note:",
    "hope this helps",
    "let me know",
    "would you like",
    "if you want",
    "feel free",
)

_COUNTRY_DIRECTED_RE = re.compile(
    r"(không\s+)(?:vẽ|tô|gắn|đặt|nổi\s+bật|hiện|hiển\s+thị|khoanh)\s+"
    r"(?:(?:huy\s+hiệu\s+)?(?:lá\s+)?(?:cờ(?:\s+tròn)?|quốc\s+kỳ|viền|lãnh\s+thổ|quốc\s+gia|nước)\b)?([^.;]{0,100})"
    r"|(?:(?:vẽ|tô|gắn|đặt|nổi\s+bật|hiện|hiển\s+thị|khoanh)\s+)?"
    r"(?:(?:huy\s+hiệu\s+)?(?:lá\s+)?(?:cờ(?:\s+tròn)?(?:\s+quốc\s+kỳ|\s+quốc\s+gia)?|quốc\s+kỳ)|"
    r"(?:vẽ|tô|gắn|đặt|hiện|hiển\s+thị|khoanh)\s+(?:viền|lãnh\s+thổ|quốc\s+gia|nước))\b([^.;]{0,100})",
    re.I,
)

_PLACEHOLDER_PATTERNS = (
    "[hook",
    "[map extent",
    "[2–5 từ",
    "[2-5 từ",
    "lời narrator đọc",
    "[điền ",
    "<tên ",
)

_SFX_CACHE_LOCKED: dict[str, tuple[int, int, list[dict[str, str]]]] = {}


def _is_link_or_junction(path_or_entry: Any) -> bool:
    """Return True if Path or DirEntry is a symlink or Windows NTFS junction (fail closed on OSError)."""
    try:
        if path_or_entry.is_symlink():
            return True
        is_junction = getattr(path_or_entry, "is_junction", None)
        return bool(callable(is_junction) and is_junction())
    except OSError:
        return True


def _words(value: str) -> str:
    text = unicodedata.normalize("NFC", value or "").casefold()
    return re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).strip()


def _format_clock(total_seconds: int) -> str:
    total = max(0, int(total_seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def load_sfx_catalog(root: Path) -> list[dict[str, str]]:
    manifests = (
        root / "assets" / "sfx" / "manifest.json",
        root / "library" / "audio" / "original_sfx" / "manifest.json",
    )
    existing_manifests: list[tuple[Path, int, int]] = []
    for mpath in manifests:
        if mpath.is_file() and not _is_link_or_junction(mpath) and not _is_link_or_junction(mpath.parent):
            try:
                st = mpath.stat()
                existing_manifests.append((mpath, st.st_mtime_ns, st.st_size))
            except OSError:
                continue
    if existing_manifests:
        cache_key = "|".join(f"{m}:{mt}:{sz}" for m, mt, sz in existing_manifests)
        if cache_key in _SFX_CACHE_LOCKED:
            return list(_SFX_CACHE_LOCKED[cache_key][2])
        merged: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        for mpath, _, _ in existing_manifests:
            try:
                payload = json.loads(mpath.read_text(encoding="utf-8"))
                for item in (payload.get("items") or []):
                    if not isinstance(item, dict):
                        continue
                    cid = str(item.get("id") or "").strip()
                    if cid and cid not in seen_ids:
                        seen_ids.add(cid)
                        merged.append({"id": cid, "role": str(item.get("role") or "foreground_accent")})
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
        if merged:
            _SFX_CACHE_LOCKED[cache_key] = (0, 0, merged)
            return list(merged)
    return [dict(item) for item in DEFAULT_SFX_CATALOG]


def valid_sfx_ids(root: Path) -> set[str]:
    return {item["id"] for item in load_sfx_catalog(root)}


@lru_cache(maxsize=2)
def _cached_country_lookup(geojson_path_str: str) -> tuple[dict[str, dict[str, Any]], int]:
    """Build a compact country-alias lookup once per Natural Earth GeoJSON path."""
    entries_by_iso3: dict[str, dict[str, Any]] = {}
    path = Path(geojson_path_str)
    features: list[dict[str, Any]] = []
    if path.is_file() and not _is_link_or_junction(path) and not _is_link_or_junction(path.parent):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("features"), list):
                features = data["features"]
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            features = []

    if features:
        for feature in features:
            props = feature.get("properties") or {}
            iso3 = str(props.get("ADM0_A3") or "").upper()
            iso2 = ""
            for key in ("ISO_A2", "ISO_A2_EH"):
                candidate = str(props.get(key) or "").strip().upper()
                if len(candidate) == 2 and candidate.isalpha():
                    iso2 = candidate
                    break
            if len(iso3) != 3 or not iso2:
                continue
            display = str(props.get("NAME_VI") or props.get("NAME") or props.get("ADMIN") or iso3).strip()
            aliases = {_words(str(props.get(k) or "")) for k in ("NAME_VI", "ADMIN", "NAME", "NAME_LONG")}
            for vi_name, vi_iso3 in EXTRA_COUNTRY_ALIASES_VI.items():
                if vi_iso3 == iso3:
                    aliases.add(_words(vi_name))
            clean_aliases = tuple(sorted({a for a in aliases if len(a) >= 2}))
            if clean_aliases:
                entries_by_iso3[iso3] = {"iso3": iso3, "iso2": iso2, "display": display, "aliases": clean_aliases}
    else:
        for iso3, iso2, display, aliases in FALLBACK_COUNTRY_ENTRIES:
            entries_by_iso3[iso3] = {
                "iso3": iso3,
                "iso2": iso2,
                "display": display,
                "aliases": tuple(_words(a) for a in aliases if len(_words(a)) >= 2),
            }

    alias_map: dict[str, dict[str, Any]] = {}
    max_words = 1
    for info in entries_by_iso3.values():
        for alias in info["aliases"]:
            max_words = max(max_words, len(alias.split()))
            existing = alias_map.get(alias)
            if existing is None or len(info["display"]) <= len(existing["display"]):
                alias_map[alias] = {"iso3": info["iso3"], "iso2": info["iso2"], "display": info["display"], "alias_len": len(alias)}
    return alias_map, min(max_words, 6)


def _match_countries_in_text(
    text: str,
    alias_map: dict[str, dict[str, Any]],
    max_words: int,
    *,
    full_text: str = "",
) -> list[dict[str, Any]]:
    from engine.script_country_flags import is_subnational_country_collocation

    tokens = _words(text).split()
    if not tokens:
        return []
    full_tokens = _words(full_text).split() if full_text else tokens
    found: dict[str, dict[str, Any]] = {}
    total = len(tokens)
    start = 0
    while start < total:
        upper = min(total, start + max_words)
        matched_end = 0
        for end in range(upper, start, -1):
            phrase = " ".join(tokens[start:end])
            hit = alias_map.get(phrase)
            if hit:
                iso3 = hit["iso3"]
                if is_subnational_country_collocation(tokens, start, end, iso3, full_tokens):
                    continue
                prev = found.get(iso3)
                if prev is None or hit["alias_len"] > prev["alias_len"]:
                    found[iso3] = dict(hit)
                matched_end = end
                break
        start = matched_end if matched_end else start + 1
    return list(found.values())


def _extract_fenced_script_block(text: str) -> tuple[str, bool]:
    """Extract a single fenced Markdown script block in linear time if ChatGPT wrapped it."""
    lines = text.split("\n")
    blocks: list[list[str]] = []
    inside = False
    current: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if not inside:
                inside = True
                current = []
            else:
                blocks.append(current)
                inside = False
                current = []
            continue
        if inside:
            current.append(line)
    if inside and current:
        blocks.append(current)

    script_blocks = [
        "\n".join(blk)
        for blk in blocks
        if any(_FLEX_SHOT_RE.match(item.strip()) for item in blk)
        and any(re.search(r"\b(?:VOICE|HÌNH ẢNH|HINH ANH|VISUAL|LỜI BÌNH)\b", item, re.I) for item in blk)
    ]
    if len(script_blocks) == 1:
        return script_blocks[0], True
    return text, False


def _strip_line_wrappers(raw: str) -> str:
    line = raw.strip()
    if not line:
        return ""
    while line.startswith(">"):
        line = line[1:].lstrip()
    if re.match(r"^(?:[-*•]+|\d+[.)])\s+", line):
        line = re.sub(r"^(?:[-*•]+|\d+[.)])\s+", "", line, count=1)
    if line.endswith("\\"):
        line = line[:-1].rstrip()
    return line.strip()


def _unwrap_markdown_emphasis(token: str) -> str:
    return token.strip().strip("*_` \t")


def _split_kv_markdown(stripped: str) -> tuple[str, str]:
    """Split a Markdown `key: value` line, unwrapping `**KEY:** val` or `**KEY**: val`."""
    left, _, right = stripped.partition(":")
    left_s = left.strip()
    lead = len(left_s) - len(left_s.lstrip("*_`"))
    trail = len(left_s) - len(left_s.rstrip("*_`"))
    left_clean = _unwrap_markdown_emphasis(left_s)
    value = right.strip()
    if lead > trail:
        value = value.lstrip("*_` \t")
    if value.startswith("**") and value.count("**") == 1:
        value = value[2:].strip()
    elif value.startswith("*") and not value.startswith("* ") and value.count("*") == 1:
        value = value[1:].strip()
    return left_clean, value.strip().strip('"')


def _parse_field_line(raw_line: str) -> tuple[str, str, bool] | None:
    """Return (canonical_key, value, was_noncanonical) or None."""
    stripped = _strip_line_wrappers(raw_line)
    if not stripped or ":" not in stripped:
        return None
    left_clean, value = _split_kv_markdown(stripped)
    left_norm = re.sub(r"\s+", " ", left_clean).strip().upper()

    canonical_hit = _CANONICAL_FIELD_RE.match(raw_line.strip())
    for canon, aliases in _FIELD_ALIASES:
        if left_norm in aliases:
            was_modified = canonical_hit is None or canonical_hit.group(1).upper() != canon
            return canon, value, was_modified
    return None


def _parse_global_line(raw_line: str) -> tuple[str, str, bool] | None:
    stripped = _strip_line_wrappers(raw_line)
    stripped = stripped.lstrip("# ").strip()
    if not stripped or ":" not in stripped:
        return None
    left_clean, value = _split_kv_markdown(stripped)
    left_norm = re.sub(r"\s+", " ", left_clean).strip().upper()
    canon = _GLOBAL_KEY_ALIASES.get(left_norm)
    if not canon:
        return None
    was_modified = raw_line.strip().split(":", 1)[0].strip().upper() != canon
    return canon, _unwrap_markdown_emphasis(value), was_modified


def _parse_timecode_span(tail: str) -> tuple[int | None, int | None, bool]:
    """Parse start/end integer seconds from a shot header tail; flag decimal/alt format repairs."""
    clock_matches = list(_CLOCK_RE.finditer(tail))
    if len(clock_matches) >= 2:
        vals: list[int] = []
        had_decimal = False
        for m in clock_matches[:2]:
            p1, p2, p3, frac = m.groups()
            secs = int(p1) * 60 + int(p2) if p3 is None else int(p1) * 3600 + int(p2) * 60 + int(p3)
            if frac:
                had_decimal = True
                if float(f"0.{frac}") >= 0.5:
                    secs += 1
            vals.append(secs)
        return vals[0], vals[1], had_decimal

    sec_matches = list(_SEC_RANGE_RE.finditer(tail))
    if len(sec_matches) >= 2:
        s0 = int(round(float(sec_matches[0].group(1).replace(",", "."))))
        s1 = int(round(float(sec_matches[1].group(1).replace(",", "."))))
        return s0, s1, True

    return None, None, False


def _is_trailing_prose(line: str) -> bool:
    stripped = _strip_line_wrappers(line).strip()
    if not stripped:
        return False
    if re.fullmatch(r"[-*_]{3,}", stripped):
        return True
    low = stripped.casefold()
    return any(low.startswith(prefix) for prefix in _TRAILING_PROSE_STARTS)


def _normalize_sfx_list(raw_sfx: str, valid_ids: set[str], shot_label: str) -> tuple[str, list[str]]:
    raw = raw_sfx.strip().strip("[]")
    if not raw:
        return "none", []
    notes: list[str] = []
    parts = [item.strip() for item in re.split(r"[,;+/|]+", raw) if item.strip()]
    normalized: list[str] = []
    seen: set[str] = set()
    for part in parts:
        clean = re.sub(r"\([^)]*\)", "", _unwrap_markdown_emphasis(part)).strip().strip('"').strip("'")
        clean = re.sub(r"\.(?:wav|mp3|ogg|flac)$", "", clean, flags=re.I)
        slug = re.sub(r"[^a-z0-9_]+", "_", _words(clean)).strip("_")
        if not slug or slug in SILENT_SFX_TOKENS:
            continue
        if slug in valid_ids:
            if slug not in seen:
                normalized.append(slug)
                seen.add(slug)
            if slug != clean:
                notes.append(f"{shot_label}: chuẩn hóa SFX '{clean}' -> '{slug}'")
            continue
        mapped = SFX_SYNONYMS.get(slug)
        if mapped and mapped in valid_ids:
            if mapped not in seen:
                normalized.append(mapped)
                seen.add(mapped)
            notes.append(f"{shot_label}: đổi SFX '{clean}' -> '{mapped}'")
            continue
        notes.append(f"{shot_label}: bỏ SFX không có trong thư viện '{clean}'")
    if not normalized:
        if raw.casefold() not in SILENT_SFX_TOKENS and not notes:
            notes.append(f"{shot_label}: đặt SFX về 'none'")
        return "none", notes
    return ", ".join(normalized), notes


def _normalize_motion_rule(raw_motion: str, *, has_sourced_map_data: bool, shot_label: str) -> tuple[str, list[str]]:
    stripped = raw_motion.strip()
    had_brackets = stripped.startswith("[") and stripped.endswith("]")
    inner = stripped.strip("[]").strip()
    if not inner:
        return "reveal, fly_to", []
    notes: list[str] = []
    parts = [re.sub(r"[^a-z0-9_]+", "_", p.strip().lower()).strip("_") for p in re.split(r"[,;]+", inner) if p.strip()]
    out: list[str] = []
    seen: set[str] = set()
    for tok in parts:
        mapped = LEGACY_MOTION_ALIAS_MAP.get(tok, tok)
        if mapped != tok:
            notes.append(f"{shot_label}: đổi MOTION RULE '{tok}' -> '{mapped}'")
        _ = has_sourced_map_data
        if mapped and mapped not in seen:
            out.append(mapped)
            seen.add(mapped)
    if had_brackets:
        notes.append(f"{shot_label}: gỡ ngoặc vuông '[...]' trong MOTION RULE")
    return ", ".join(out) or "reveal, fly_to", notes


def _normalize_camera_rule(raw_camera: str, *, shot_label: str) -> tuple[str, list[str]]:
    clean = str(raw_camera or "").strip()
    if not clean:
        return "smooth_fly_to", []
    slug = re.sub(r"[^a-z0-9_]+", "_", clean.lower()).strip("_")
    notes: list[str] = []
    mapped = CAMERA_RULE_ALIASES.get(slug, slug)
    if mapped in SAFE_CAMERA_RULES:
        if mapped != clean:
            notes.append(f"{shot_label}: chuẩn hóa CAMERA RULE '{clean}' -> '{mapped}'")
        return mapped, notes
    notes.append(f"{shot_label}: đổi CAMERA RULE không chuẩn '{clean}' -> 'smooth_fly_to'")
    return "smooth_fly_to", notes


def _has_real_sourced_map_data(folder: Path) -> bool:
    if _is_link_or_junction(folder):
        return False
    path = folder / "map_data.json"
    if not path.is_file() or _is_link_or_junction(path):
        return False
    try:
        if not path.resolve().is_relative_to(folder.resolve()):
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    if data.get("generated_by") == "map_effect_data.safe_preflight":
        return False
    return bool(data.get("sources"))


def _safe_shot_num(raw_digits: str) -> tuple[int, bool]:
    """Parse shot digits safely without exceeding Python int_max_str_digits."""
    if len(raw_digits) > 6:
        return 0, True
    try:
        return int(raw_digits), False
    except ValueError:
        return 0, True


def extract_research_production_spec(raw_markdown: str) -> dict[str, Any]:
    """Parse machine-readable production policies from wrapped research bundles.

    Reads general directives (MAP-ONLY mode, original_sfx preservation, BGM_PENDING,
    and CRAWL_MANIFEST / RIGHTS_PENDING rules) without hardcoding episode IDs.
    """
    raw = str(raw_markdown or "")
    m_fence = re.search(r"```(?:markdown|md|text)?\s*\r?\n(.*?)\r?\n```", raw, re.DOTALL | re.IGNORECASE)
    outside_text = raw
    has_fenced_script = False
    if m_fence:
        fenced_body = m_fence.group(1)
        if re.search(r"(?:EPISODE|SHOT_01|VOICEOVER|TIMING)", fenced_body, re.IGNORECASE):
            has_fenced_script = True
            outside_text = (raw[:m_fence.start()] + "\n" + raw[m_fence.end():]).strip()

    map_only_mode = bool(
        re.search(
            r"(?:100%\s*MAP[\s_-]*ONLY|\bMAP[\s_-]*ONLY\b|chỉ\s+dùng\s+bản\s+đồ|không\s+dùng\s+(?:nhân\s+vật|mô\s+hình)\s+3D)",
            raw,
            re.IGNORECASE,
        )
    )
    prefer_original_sfx = bool(re.search(r"\boriginal_sfx\b", raw, re.IGNORECASE))
    preserve_authored_sfx = bool(
        prefer_original_sfx
        or re.search(r"(?:SFX\s+TIMELINE|giữ\s+nguyên\s+SFX|tôn\s+trọng\s+đúng\s+SFX)", raw, re.IGNORECASE)
    )
    if re.search(r"\bRIGHTS_PENDING\b", raw, re.IGNORECASE):
        rights_status = "RIGHTS_PENDING"
    elif re.search(r"\bOPEN_LICENSE\b", raw, re.IGNORECASE):
        rights_status = "OPEN_LICENSE"
    else:
        rights_status = "STANDARD"

    explicit_no_wiki = bool(
        re.search(
            r"(?:allow_wikimedia_fallback\s*[:=]\s*false|no[\s_-]+wikimedia|không\s+(?:dùng|tải|fallback)\s+wikimedia)",
            raw,
            re.IGNORECASE,
        )
    )
    allow_wikimedia_fallback = not (explicit_no_wiki or (map_only_mode and rights_status == "RIGHTS_PENDING"))
    bgm_status = "BGM_PENDING" if re.search(r"\bBGM_PENDING\b", raw, re.IGNORECASE) else "AUTO"
    forbid_epidemic_routes = bool(
        re.search(
            r"(?:tuyệt\s+đối\s+không\s+nối|không\s+nối\s+thành\s+tuyến|không\s+vẽ\s+tuyến)",
            raw,
            re.IGNORECASE,
        )
    )

    crawl_section_match = re.search(
        r"(?:CRAWL[_\s-]*MANIFEST|SOURCE[_\s-]*MANIFEST|NGUỒN\s+BÀI\s+BÁO)(.*?)(?:\n##\s|\Z)",
        outside_text or raw,
        re.DOTALL | re.IGNORECASE,
    )
    url_source_text = crawl_section_match.group(1) if crawl_section_match else outside_text
    raw_urls = re.findall(r"https?://[^\s`\"'<>\)\]]+", url_source_text or "")
    article_urls: list[str] = []
    seen_urls: set[str] = set()
    for u in raw_urls:
        cleaned = u.rstrip(".,;:")
        if cleaned and cleaned not in seen_urls:
            seen_urls.add(cleaned)
            article_urls.append(cleaned)

    has_research_meta = bool(
        re.search(r"(?:CRAWL_MANIFEST|SFX\s+TIMELINE|BGM_PENDING|RIGHTS_PENDING|MAP[\s_-]*ONLY)", outside_text, re.IGNORECASE)
        or article_urls
    )
    has_research_wrapper = bool(has_fenced_script or has_research_meta)
    visual_mode = "MAP_ONLY" if map_only_mode else "HYBRID"

    crawl_policy = {
        "article_urls": article_urls,
        "rights_status": rights_status,
        "allow_wikimedia_fallback": allow_wikimedia_fallback,
    }
    sfx_policy = {
        "preserve_authored_sfx": preserve_authored_sfx,
        "prefer_original_sfx": prefer_original_sfx,
        "kit": "original_sfx" if prefer_original_sfx else "default",
    }
    bgm_policy = {
        "status": bgm_status,
    }
    return {
        "schema": "vebay.research-production-spec.v1",
        "has_research_wrapper": has_research_wrapper,
        "visual_mode": visual_mode,
        "map_only_mode": map_only_mode,
        "preserve_authored_sfx": preserve_authored_sfx,
        "prefer_original_sfx": prefer_original_sfx,
        "forbid_epidemic_routes": forbid_epidemic_routes,
        "bgm_status": bgm_status,
        "rights_status": rights_status,
        "allow_wikimedia_fallback": allow_wikimedia_fallback,
        "article_urls": article_urls,
        "crawl_policy": crawl_policy,
        "sfx_policy": sfx_policy,
        "bgm_policy": bgm_policy,
    }


_RICH_V23_MARKER_RE = re.compile(
    r"(?im)^[-*]\s+\*\*(?:VO\b[^:\n]*|Địa\s*điểm(?:\s*&\s*Tọa\s*độ)?|Camera(?:\s*&\s*(?:Map|Transition|Projection))?|MapEffect[^:\n]*|Asset\s*thật[^:\n]*|Ảnh\s*Inset[^:\n]*|Overlay\s*động|Đạo\s*diễn\s*hình\s*ảnh[^:\n]*|Tactical(?:\s*JSON)?|Chủ\s*quyền|Title(?:\s*Hook|\s*\([^)]*\))?|Thẻ\s*Count[- ]?Up|Thẻ\s*Ảnh\s*Inset)\s*:",
)
_EPISODE_SPLIT_HDR_RE = re.compile(r"(?im)^#{1,3}\s*TẬP\s*\d+\b.*$")
_EPISODE_ID_TAG_RE = re.compile(
    r"(?im)(?:^\s*EPISODE_ID\s*:\s*([A-Za-z0-9_.-]+)|\*\*\s*Mã\s*tập\s*:?\*\*\s*:?\s*`?([A-Za-z0-9_.-]+)`?|^#\s+`?(EP_[A-Za-z0-9_.-]+)`?(?:\s*[—–:-]|$))"
)


def _is_rich_v23_script(text: str) -> bool:
    """Detect structured V23.4 / V23.5 markdown scripts carrying 3D camera, geo & tactical specs."""
    return bool(_RICH_V23_MARKER_RE.search(text or ""))


def _extract_chunk_episode_id(chunk_text: str, title_hint: str, fallback_idx: int) -> str:
    m = _EPISODE_ID_TAG_RE.search(chunk_text or "")
    raw = (m.group(1) or m.group(2) or m.group(3) or "") if m else ""
    if raw:
        clean = re.sub(r"[^A-Za-z0-9_]+", "_", raw.strip()).strip("_").upper()
        if clean:
            return clean
    slug = re.sub(r"[^A-Za-z0-9]+", "_", unicodedata.normalize("NFKD", title_hint or "").encode("ascii", "ignore").decode("ascii")).strip("_").upper()
    if not slug:
        return f"EP_IMPORTED_{fallback_idx:02d}"
    return slug if slug.startswith("EP_") else f"EP_{slug[:42]}"


def split_multi_episode_markdown(markdown_text: str, filename_hint: str = "") -> list[dict[str, str]]:
    """Split a single- or multi-episode .md pack cleanly into individual episode markdown docs."""
    text = (markdown_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []
    unwrapped, did_unwrap = _extract_fenced_script_block(text)
    if did_unwrap:
        text = unwrapped

    lines = text.split("\n")
    ep_hdr_indices = [
        i for i, ln in enumerate(lines)
        if _EPISODE_SPLIT_HDR_RE.match(ln.strip())
    ]

    raw_chunks: list[tuple[str, str]] = []
    if len(ep_hdr_indices) >= 2:
        for idx, start_i in enumerate(ep_hdr_indices):
            end_i = ep_hdr_indices[idx + 1] if idx + 1 < len(ep_hdr_indices) else len(lines)
            chunk = "\n".join(lines[start_i:end_i]).strip()
            if _FLEX_SHOT_RE.search(chunk) or re.search(r"(?im)^#{1,3}\s*SHOT\s*\d+", chunk):
                title = lines[start_i].lstrip("# ").strip()
                raw_chunks.append((title, chunk))
    else:
        # Check separate sections demarcated by explicit EPISODE_ID: lines
        id_indices = [
            i for i, ln in enumerate(lines)
            if re.match(r"^\s*EPISODE_ID\s*:\s*[A-Za-z0-9_.-]+", ln, re.I)
        ]
        if len(id_indices) >= 2:
            for idx, start_i in enumerate(id_indices):
                prev_hdr = start_i
                while prev_hdr > 0 and lines[prev_hdr - 1].strip() in {"", "---"}:
                    prev_hdr -= 1
                if prev_hdr > 0 and lines[prev_hdr - 1].strip().startswith("#"):
                    start_use = prev_hdr - 1
                else:
                    start_use = start_i
                end_i = id_indices[idx + 1] if idx + 1 < len(id_indices) else len(lines)
                while end_i > start_use and lines[end_i - 1].strip().startswith("#") and idx + 1 < len(id_indices):
                    end_i -= 1
                chunk = "\n".join(lines[start_use:end_i]).strip()
                title = next((l.lstrip("# ").strip() for l in lines[start_use:end_i] if l.strip().startswith("# TẬP")), Path(filename_hint).stem or f"Episode {idx + 1}")
                raw_chunks.append((title, chunk))
        else:
            title_ln = next((l.lstrip("# ").strip() for l in lines if l.strip().startswith("#")), Path(filename_hint).stem or "Episode 1")
            raw_chunks.append((title_ln, text))

    out: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for idx, (title, chunk) in enumerate(raw_chunks, 1):
        eid = _extract_chunk_episode_id(chunk, title, idx)
        while eid in seen_ids:
            eid = f"{eid}_{idx}"
        seen_ids.add(eid)
        if not re.search(r"(?im)^\s*EPISODE_ID\s*:", chunk):
            chunk = f"EPISODE_ID: {eid}\n{chunk}"
        out.append({"episode_id": eid, "title": title[:96], "markdown": chunk.strip() + "\n"})
    return out


def sanitize_authored_script(
    markdown: str,
    project_id: str,
    *,
    root: Path,
    auto_fix: bool = True,
    has_sourced_map_data: bool = False,
) -> tuple[str, list[str]]:
    """Repair ChatGPT Markdown quirks into canonical VEBAY SCRIPT.MD while preserving V23.4/V23.5 rich blocks."""
    text = (markdown or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not auto_fix:
        episode_line = f"EPISODE_ID: {project_id}"
        if re.search(r"(?im)^\s*EPISODE_ID\s*:", text):
            text = re.sub(r"(?im)^\s*EPISODE_ID\s*:.*$", episode_line, text, count=1)
        else:
            text = episode_line + "\n" + text
        return (text.strip() + "\n") if text.strip() else episode_line + "\n", []

    fixes: list[str] = []
    text, unwrapped = _extract_fenced_script_block(text)
    if unwrapped:
        fixes.append("Tách khối SCRIPT.MD từ khung code-fence và loại bỏ lời thoại thừa xung quanh")

    if _is_rich_v23_script(text):
        # Preserve V23.4 / V23.5 rich bullets (- **VO (...):** / **Địa điểm:** / **Camera & Transition:** / **Tactical:**)
        rich_lines = [ln.rstrip() for ln in text.split("\n") if not _is_trailing_prose(ln)]
        rich_out = "\n".join(rich_lines).strip()
        episode_line = f"EPISODE_ID: {project_id}"
        if re.search(r"(?im)^\s*EPISODE_ID\s*:", rich_out):
            rich_out = re.sub(r"(?im)^\s*EPISODE_ID\s*:.*$", episode_line, rich_out, count=1)
        else:
            rich_out = episode_line + "\n" + rich_out
        if not re.search(r"(?im)^\s*FORMAT\s*:", rich_out):
            rich_out = re.sub(r"(?im)^EPISODE_ID:.*$", f"{episode_line}\nFORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage", rich_out, count=1)
        return rich_out + "\n", fixes

    lines = text.split("\n")
    nonempty = [ln for ln in lines if ln.strip()]
    escaped = sum(1 for ln in nonempty if ln.rstrip().endswith("\\"))
    if escaped >= max(3, len(nonempty) // 2):
        lines = [ln.rstrip()[:-1] if ln.rstrip().endswith("\\") else ln for ln in lines]
        fixes.append("Xóa ký tự '\\' thừa cuối dòng khi copy từ chat")

    valid_sfx = valid_sfx_ids(root)
    global_fields: dict[str, str] = {}
    parsed_shots: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    last_field: str | None = None

    header_repaired = False
    field_repaired = False
    trailing_stripped = False

    for raw in lines:
        stripped_raw = raw.strip()
        if not stripped_raw or stripped_raw.startswith("<!--"):
            continue
        if stripped_raw.startswith("```"):
            fixes.append("Xóa dấu ``` thừa")
            continue

        candidate_shot = _strip_line_wrappers(raw).lstrip("# ").strip()
        if candidate_shot.startswith(("**", "__")) and candidate_shot.endswith(("**", "__")):
            candidate_shot = _unwrap_markdown_emphasis(candidate_shot)
        flex_m = _FLEX_SHOT_RE.match(candidate_shot)
        if flex_m:
            canon_m = _CANONICAL_SHOT_RE.match(stripped_raw)
            orig_num, huge_digits = _safe_shot_num(flex_m.group(1))
            if not canon_m or huge_digits or stripped_raw.startswith(("# **", "**", "## Cảnh", "### Cảnh", "- ", "* ")):
                header_repaired = True
            start_s, end_s, had_time_fix = _parse_timecode_span(flex_m.group(2))
            if had_time_fix:
                header_repaired = True
            active = {
                "orig_number": orig_num,
                "start_s": start_s,
                "end_s": end_s,
                "fields": {},
                "field_order": [],
            }
            parsed_shots.append(active)
            last_field = None
            continue

        if active is not None:
            field_res = _parse_field_line(raw)
            if field_res is not None:
                key, val, was_mod = field_res
                if was_mod:
                    field_repaired = True
                if key not in active["fields"]:
                    active["field_order"].append(key)
                active["fields"][key] = val
                last_field = key
                continue
            if _is_trailing_prose(raw):
                trailing_stripped = True
                continue
            if last_field:
                cont = _strip_line_wrappers(raw)
                if cont:
                    active["fields"][last_field] = (active["fields"].get(last_field, "") + " " + cont).strip()
            continue

        g_res = _parse_global_line(raw)
        if g_res is not None:
            g_key, g_val, g_mod = g_res
            if g_mod:
                header_repaired = True
            global_fields[g_key] = g_val

    if header_repaired:
        fixes.append("Chuẩn hóa tiêu đề SHOT/Header (gỡ **bold**, dấu ngoặc, giây lẻ)")
    if field_repaired:
        fixes.append("Chuẩn hóa nhãn trường (- **VOICE:** / VISUAL: / ÂM THANH: -> chuẩn VEBAY)")
    if trailing_stripped:
        fixes.append("Cắt bỏ lời chào / ghi chú thừa của ChatGPT ở cuối kịch bản")

    raw_format = global_fields.get("FORMAT", "9:16")
    raw_fmt_short = raw_format[:24]
    if "16:9" in raw_format:
        norm_format = "16:9"
    elif "9:16" in raw_format:
        norm_format = "9:16"
    else:
        norm_format = "9:16"
        fixes.append(f"Chuẩn hóa FORMAT '{raw_fmt_short}' -> '9:16'")
    if raw_format != norm_format and "Chuẩn hóa FORMAT" not in " ".join(fixes):
        fixes.append(f"Gỡ chú thích thừa ở FORMAT ('{raw_fmt_short}' -> '{norm_format}')")

    raw_fps = global_fields.get("FPS", "60")
    raw_fps_short = raw_fps[:24]
    fps_digits = re.search(r"\d{1,4}", raw_fps)
    has_excess_digits = bool(re.search(r"\d{5,}", raw_fps))
    fps_num = 60 if has_excess_digits else (int(fps_digits.group(0)) if fps_digits else 60)
    if fps_num not in (24, 30, 60):
        fps_num = 60 if fps_num >= 45 else (30 if fps_num >= 27 else 24)
        fixes.append(f"Chuẩn hóa FPS '{raw_fps_short}' -> '{fps_num}'")
    elif raw_fps.strip() != str(fps_num):
        fixes.append(f"Gỡ chữ thừa ở FPS ('{raw_fps_short}' -> '{fps_num}')")

    raw_scene = global_fields.get("SCENE_TYPE", "map_studio_stage").strip("[]").strip()
    if raw_scene != "map_studio_stage":
        raw_scene = "map_studio_stage"

    if not parsed_shots:
        header_block = f"EPISODE_ID: {project_id}\nFORMAT: {norm_format}\nFPS: {fps_num}\nSCENE_TYPE: {raw_scene}\n"
        return header_block, fixes

    out_lines: list[str] = [
        f"EPISODE_ID: {project_id}",
        f"FORMAT: {norm_format}",
        f"FPS: {fps_num}",
        f"SCENE_TYPE: {raw_scene}",
        "",
    ]
    cursor_s = 0
    timecode_fixed = False
    numbering_fixed = False

    preferred_order = (
        "VOICE",
        "HÌNH ẢNH",
        "CHARACTERS",
        "POPUP",
        "SFX",
        "MOTION RULE",
        "CAMERA RULE",
        "SCENE TYPE",
        "ASSET URL",
        "ASSET LICENSE",
        "ASSET CREDIT",
        "ASSET CAPTION",
    )

    for idx, shot in enumerate(parsed_shots, 1):
        shot_label = f"SHOT {idx:02d}"
        if shot["orig_number"] != idx:
            numbering_fixed = True

        s0 = shot["start_s"]
        s1 = shot["end_s"]
        if s0 is None or s1 is None:
            dur = 5
            timecode_fixed = True
        else:
            dur = s1 - s0
            if dur <= 0:
                dur = 5
                timecode_fixed = True
            if idx == 1 and s0 != 0:
                timecode_fixed = True
            elif idx > 1 and s0 != cursor_s:
                timecode_fixed = True

        start_sec = cursor_s
        end_sec = start_sec + max(1, int(dur))
        cursor_s = end_sec

        out_lines.append(f"## {shot_label} — {_format_clock(start_sec)}–{_format_clock(end_sec)}")
        fields = dict(shot["fields"])
        if "HINH ANH" in fields and "HÌNH ẢNH" not in fields:
            fields["HÌNH ẢNH"] = fields.pop("HINH ANH")

        _explicit_none_asset = {"none", "không", "khong", "n/a", "-", "null"}
        if "ASSET URL" in fields:
            raw_asset_u = str(fields.get("ASSET URL") or "").strip()
            if raw_asset_u == "":
                fields.pop("ASSET URL", None)
            elif raw_asset_u.casefold() in _explicit_none_asset:
                fields["ASSET URL"] = "none"
                if str(fields.get("ASSET CREDIT") or "").strip().casefold() in (_explicit_none_asset | {""}):
                    fields.pop("ASSET CREDIT", None)
                if str(fields.get("ASSET LICENSE") or "").strip().casefold() in (_explicit_none_asset | {""}):
                    fields.pop("ASSET LICENSE", None)
            else:
                clean_u = raw_asset_u.replace(r"\_", "_").replace(r"\*", "*")
                m_gs = re.match(r"^https?://(?:www\.)?google\.com/search\?[^#]*\bq=(https?://.+)$", clean_u, re.I)
                if m_gs:
                    import urllib.parse as _up
                    clean_u = _up.unquote(m_gs.group(1)).split("&", 1)[0].replace(r"\_", "_")
                if "wikimedia.org" in clean_u.lower() or "wikipedia.org" in clean_u.lower():
                    clean_u = re.sub(r"\*([A-Za-z0-9_ ,.-]+)\*", r"_\1_", clean_u)
                if clean_u != raw_asset_u:
                    fields["ASSET URL"] = clean_u
                    fixes.append(f"{shot_label}: làm sạch ký tự markdown thoát trong ASSET URL")
                if not str(fields.get("ASSET LICENSE") or "").strip():
                    cred_l = str(fields.get("ASSET CREDIT") or "").casefold()
                    if "cc0" in cred_l:
                        inferred_lic = "CC0-1.0"
                    elif "cc by-sa" in cred_l or "cc-by-sa" in cred_l:
                        inferred_lic = "CC-BY-SA-4.0"
                    elif "cc by" in cred_l or "cc-by" in cred_l:
                        inferred_lic = "CC-BY-4.0"
                    elif "gfdl" in cred_l:
                        inferred_lic = "GFDL"
                    elif "public domain" in cred_l:
                        inferred_lic = "PUBLIC-DOMAIN"
                    elif "commons.wikimedia.org" in clean_u.lower() or "upload.wikimedia.org/wikipedia/commons" in clean_u.lower() or "wikimedia commons" in cred_l:
                        inferred_lic = "Wikimedia Commons CC-BY-SA"
                    else:
                        inferred_lic = ""
                    if inferred_lic:
                        fields["ASSET LICENSE"] = inferred_lic
                        fixes.append(f"{shot_label}: bổ sung ASSET LICENSE '{inferred_lic}' từ IMAGE_CREDIT / Wikimedia")

        sfx_norm, sfx_notes = _normalize_sfx_list(fields.get("SFX", "none"), valid_sfx, shot_label)
        fields["SFX"] = sfx_norm
        fixes.extend(sfx_notes)

        if "MOTION RULE" in fields:
            motion_norm, motion_notes = _normalize_motion_rule(
                fields["MOTION RULE"], has_sourced_map_data=has_sourced_map_data, shot_label=shot_label
            )
            fields["MOTION RULE"] = motion_norm
            fixes.extend(motion_notes)
        else:
            fields["MOTION RULE"] = "reveal, fly_to"

        if "CAMERA RULE" in fields:
            cam_norm, cam_notes = _normalize_camera_rule(fields["CAMERA RULE"], shot_label=shot_label)
            fields["CAMERA RULE"] = cam_norm
            fixes.extend(cam_notes)
        else:
            fields["CAMERA RULE"] = "smooth_fly_to"
        v_str = fields.get("VOICE", "").strip()
        vis_cf = fields.get("HÌNH ẢNH", "").casefold()
        has_closeup_tag = ("[zoom:" in vis_cf or "[zoom:" in v_str.casefold())
        if fields.get("CAMERA RULE") == "overhead_locked" and not has_closeup_tag and ("?" in v_str or "!" in v_str):
            fields["CAMERA RULE"] = "pull_back_context"
            fixes.append(f"{shot_label}: mở khóa CAMERA RULE 'overhead_locked' -> 'pull_back_context' để khớp ngữ điệu câu hỏi/cảm thán")
        fields["SCENE TYPE"] = "map_studio_stage"

        emitted: set[str] = set()
        for key in preferred_order:
            if key in fields and (fields[key] != "" or key in {"VOICE", "HÌNH ẢNH", "POPUP", "SFX"}):
                out_lines.append(f"{key}: {fields[key]}".rstrip())
                emitted.add(key)
        for key in shot["field_order"]:
            if key not in emitted and key in fields and fields[key] != "":
                out_lines.append(f"{key}: {fields[key]}".rstrip())
        out_lines.append("")

    if numbering_fixed:
        fixes.append("Đánh lại số thứ tự SHOT 01..NN liên tục")
    if timecode_fixed:
        fixes.append("Sửa timecode bị lệch/hở khoảng để các SHOT nối liền từ 00:00")

    return "\n".join(out_lines).rstrip() + "\n", list(dict.fromkeys(fixes))


def stage_script_sfx(folder: Path, root: Path, cues: Iterable[str]) -> list[str]:
    """Copy canonical library SFX cues referenced by script.md into ``folder/audio/sfx``."""
    allowed = valid_sfx_ids(root)
    sfx_root_raw = root / "assets" / "sfx"
    if _is_link_or_junction(root / "assets") or _is_link_or_junction(sfx_root_raw):
        return []
    sfx_root = sfx_root_raw.resolve()
    orig_lib_raw = root / "library"
    orig_audio_raw = orig_lib_raw / "audio"
    orig_sfx_raw = orig_audio_raw / "original_sfx"
    orig_sfx_root: Path | None = None
    if (
        orig_sfx_raw.exists()
        and not _is_link_or_junction(orig_lib_raw)
        and not _is_link_or_junction(orig_audio_raw)
        and not _is_link_or_junction(orig_sfx_raw)
    ):
        orig_sfx_root = orig_sfx_raw.resolve()

    if _is_link_or_junction(folder) or not folder.is_dir():
        return []
    folder_resolved = folder.resolve()
    audio_dir = folder / "audio"
    sfx_dir = audio_dir / "sfx"
    expected_sfx_dir = folder_resolved / "audio" / "sfx"

    if audio_dir.exists() and (_is_link_or_junction(audio_dir) or audio_dir.resolve() != folder_resolved / "audio"):
        return []
    if sfx_dir.exists() and (_is_link_or_junction(sfx_dir) or sfx_dir.resolve() != expected_sfx_dir):
        return []

    staged: list[str] = []
    for raw_cue in cues:
        cue = str(raw_cue or "").strip()
        if not cue or cue not in allowed or not re.fullmatch(r"[a-z0-9_]+", cue):
            continue
        src_base = sfx_root
        src = src_base / f"{cue}.wav"
        if (not src.exists() or _is_link_or_junction(src) or not src.is_file()) and orig_sfx_root is not None:
            src_base = orig_sfx_root
            src = src_base / f"{cue}.wav"
        if not src.exists() or _is_link_or_junction(src) or not src.is_file():
            continue
        if not src.resolve().is_relative_to(src_base):
            continue

        audio_dir.mkdir(parents=True, exist_ok=True)
        if _is_link_or_junction(audio_dir) or audio_dir.resolve() != folder_resolved / "audio":
            return staged
        sfx_dir.mkdir(parents=True, exist_ok=True)
        if _is_link_or_junction(sfx_dir) or sfx_dir.resolve() != expected_sfx_dir:
            return staged

        dst = sfx_dir / f"{cue}.wav"
        if dst.exists() and _is_link_or_junction(dst):
            continue
        dst_resolved = dst.resolve(strict=False)
        if dst_resolved != expected_sfx_dir / f"{cue}.wav" or not dst_resolved.is_relative_to(folder_resolved):
            continue
        tmp = sfx_dir / f".{cue}.{uuid.uuid4().hex}.tmp"
        try:
            src_stat = src.stat()
            if dst.is_file() and dst.stat().st_size == src_stat.st_size:
                staged.append(cue)
                continue
            shutil.copyfile(src, tmp)
            os.replace(tmp, dst)
            staged.append(cue)
        except OSError:
            tmp.unlink(missing_ok=True)
            continue
    return staged


def _parse_rich_v23_for_preflight(text: str, *, valid_sfx: frozenset[str] | set[str]) -> tuple[dict[str, str], list[dict[str, Any]], list[dict[str, str]]]:
    """Parse V23.4 / V23.5 rich markdown (`### SHOT N (0.0s - 5.5s)` + `- **VO:**`) cleanly for preflight."""
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    globals_dict: dict[str, str] = {"FORMAT": "9:16", "FPS": "60", "SCENE_TYPE": "map_studio_stage"}
    if re.search(r"\b16:9\b", text):
        globals_dict["FORMAT"] = "16:9"
    shots: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    last_key = ""
    cursor_s = 0

    shot_hdr_re = re.compile(r"^#{1,6}\s*[`*]*?(?:SHOT|CẢNH)[_ ]*0*(\d+)[`*]*\s*(?:[—–:|(-]+\s*|`*\s*\(([^)]+)\)|\(([^)]+)\))?(.*)$", re.I)
    span_s_re = re.compile(r"(\d+(?:[.,]\d+)?)\s*s?\s*[–—\-]\s*(\d+(?:[.,]\d+)?)\s*s?", re.I)
    in_ref = False

    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("<!--"):
            continue
        if re.match(r"^#{1,3}\s+(?:Tài\s*liệu\s*đối\s*chiếu|Từ\s*điển\s*phiên\s*âm|Nguồn\s*kiểm\s*chứng|Checklist\s*nghiệm\s*thu|Hướng\s*dẫn|Bảng\s*tổng\s*kết|Ghi\s*chú)", s, re.I):
            in_ref = True
            active = None
            continue
        if in_ref:
            if s.startswith("---"):
                in_ref = False
            else:
                continue
        if active is None:
            m_h1 = re.match(r"^#\s+`?(EP_[A-Za-z0-9_.-]+)`?(?:\s*[—–:-]\s*(.+))?$", s, re.I)
            if m_h1:
                globals_dict.setdefault("EPISODE_ID", m_h1.group(1).strip())
                continue
        m_ep = _EPISODE_ID_TAG_RE.search(s)
        if m_ep and active is None:
            globals_dict["EPISODE_ID"] = (m_ep.group(1) or m_ep.group(2) or m_ep.group(3) or "").strip()
            continue
        m_sh = shot_hdr_re.match(s)
        if m_sh:
            s_num = int(m_sh.group(1))
            span_txt = str(m_sh.group(2) or m_sh.group(3) or m_sh.group(4) or "").strip()
            dur = 6
            m_sec = span_s_re.search(span_txt)
            if m_sec:
                try:
                    t0 = float(m_sec.group(1).replace(",", "."))
                    t1 = float(m_sec.group(2).replace(",", "."))
                    if t1 > t0:
                        dur = max(1, int(round(t1 - t0)))
                except ValueError:
                    pass
            elif len([m.group(0) for m in _STRICT_CLOCK_RE.finditer(span_txt)]) == 2:
                clks = [m.group(0) for m in _STRICT_CLOCK_RE.finditer(span_txt)]
                try:
                    c0 = _clock_to_seconds(clks[0])
                    c1 = _clock_to_seconds(clks[1])
                    if c1 > c0:
                        dur = max(1, c1 - c0)
                except ValueError:
                    pass
            tc_str = f"{_format_clock(cursor_s)}–{_format_clock(cursor_s + dur)}"
            cursor_s += dur
            active = {"number": s_num, "timecode": tc_str, "fields": {}, "raw_header": s}
            shots.append(active)
            last_key = ""
            continue
        if active is not None and re.match(r"^[-*]?\s*\*?\*?`?[A-Za-zÀ-ỹ0-9_ &().,+\-/`]+:", s):
            inner = _strip_line_wrappers(s)
            left, _, right = inner.partition(":")
            k_clean = _unwrap_markdown_emphasis(left).strip("`*_ ")
            v_clean = right.strip().strip("*` ").strip('"')
            k_up = re.sub(r"\s+", " ", k_clean).upper()

            def _capture_press_url_and_strip(raw_fragment: str) -> str:
                m_u = re.search(r"https?://[^\s<>\])`]+", raw_fragment, re.I)
                if m_u:
                    clean_u = m_u.group(0).rstrip(".,;)`")
                    if clean_u and not active["fields"].get("ASSET URL"):
                        active["fields"]["ASSET URL"] = clean_u
                    if clean_u and not active["fields"].get("ASSET LICENSE"):
                        active["fields"]["ASSET LICENSE"] = "Editorial Press Card"
                return re.sub(r"`?https?://[^\s<>\])`]+`?", "", raw_fragment).strip(" ·-–|")

            if k_up.startswith("VO"):
                active["fields"]["VOICE"] = v_clean
                last_key = "VOICE"
            elif (
                k_up in {"ĐỊA ĐIỂM", "DIA DIEM", "ĐỊA ĐIỂM & TỌA ĐỘ", "DIA DIEM & TOA DO", "CAMERA", "CAMERA & MAP", "CAMERA & TRANSITION", "CAMERA & PROJECTION", "OVERLAY ĐỘNG", "OVERLAY DONG", "HÌNH ẢNH", "HINH ANH"}
                or k_up.startswith(("ĐẠO DIỄN HÌNH ẢNH", "DAO DIEN HINH ANH", "MAPEFFECT", "ASSET THẬT", "ASSET THAT", "ẢNH INSET", "ANH INSET", "THẺ ẢNH INSET", "ẢNH BÁO CHÍ", "ANH BAO CHI"))
            ):
                if "INSET" in k_up:
                    m_ttl = re.search(r"Tiêu\s*đề\s*:\s*`?([^·|\n`]+)`?", right, re.I)
                    if m_ttl and not active["fields"].get("POPUP"):
                        active["fields"]["POPUP"] = re.sub(r"[`*_]", "", m_ttl.group(1)).strip()
                cleaned_vis = _capture_press_url_and_strip(v_clean)
                if cleaned_vis:
                    prev_vis = active["fields"].get("HÌNH ẢNH", "")
                    active["fields"]["HÌNH ẢNH"] = f"{prev_vis} {cleaned_vis}".strip()
                last_key = "HÌNH ẢNH"
            elif "KINETIC_TEXT_PRESET" in k_up:
                m_arr = re.search(r"(?:→|->)\s*(.+)$", inner)
                if m_arr and not active["fields"].get("POPUP"):
                    raw_pop = re.sub(r"\s*\([^)]{10,}\)\.?\s*$", "", m_arr.group(1).strip()).strip()
                    pop_val = re.sub(r"[`*_\"']", "", raw_pop).strip().rstrip(".")
                    if pop_val:
                        active["fields"]["POPUP"] = pop_val
                cleaned_vis = _capture_press_url_and_strip(inner.strip("`*_ "))
                prev_vis = active["fields"].get("HÌNH ẢNH", "")
                active["fields"]["HÌNH ẢNH"] = f"{prev_vis} {cleaned_vis}".strip()
                last_key = "HÌNH ẢNH"
            elif "POPUP" in k_up or k_up in {"TITLE", "TITLE HOOK"} or k_up.startswith("TITLE ("):
                active["fields"]["POPUP"] = re.sub(r"[`*_]", "", v_clean).strip()
                last_key = "POPUP"
            elif "SFX" in k_up or k_up.startswith("ÂM THANH"):
                found_cues: list[str] = []
                low_v = v_clean.lower()
                for tok in re.findall(r"[a-z][a-z0-9_]{1,32}", low_v):
                    cand = tok if tok in valid_sfx else SFX_SYNONYMS.get(tok, "")
                    if cand and cand in valid_sfx and cand not in found_cues:
                        found_cues.append(cand)
                active["fields"]["SFX"] = ", ".join(found_cues) if found_cues else "none"
                last_key = "SFX"
            elif k_up in {"ASSET URL", "IMAGE URL"}:
                active["fields"]["ASSET URL"] = v_clean
                last_key = "ASSET URL"
            elif "LICENSE" in k_up:
                active["fields"]["ASSET LICENSE"] = v_clean
                last_key = "ASSET LICENSE"
            else:
                if last_key == "HÌNH ẢNH":
                    cleaned_vis = _capture_press_url_and_strip(inner.strip("`*_ "))
                    if cleaned_vis:
                        prev_vis = active["fields"].get("HÌNH ẢNH", "")
                        active["fields"]["HÌNH ẢNH"] = f"{prev_vis} {cleaned_vis}".strip()
                else:
                    last_key = k_up
            continue
        if active is None and ":" in s and not s.startswith(("- ", "* ", "> ")):
            k, _, v = s.partition(":")
            globals_dict[_unwrap_markdown_emphasis(k).upper()] = v.strip().strip("*` ")
    return globals_dict, shots, []


def _parse_strict_for_preflight(text: str) -> tuple[dict[str, str], list[dict[str, Any]], list[dict[str, str]]]:
    """Parse raw text mirroring ``universal_script_parser`` without writing to disk."""
    if _is_rich_v23_script(text):
        return _parse_rich_v23_for_preflight(text, valid_sfx=valid_sfx_ids(Path(__file__).resolve().parents[1]))
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    globals_dict: dict[str, str] = {}
    shots: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    last_field: str | None = None
    anomalies: list[dict[str, str]] = []

    for raw in lines:
        raw_s = raw.strip()
        if not raw_s or raw_s.startswith("<!--"):
            continue
        if raw_s.startswith("```"):
            anomalies.append({
                "code": "MARKDOWN_FENCE",
                "shot": f"SHOT_{len(shots):02d}" if shots else "GLOBAL",
                "detail": "Kịch bản vẫn còn khung code ```markdown ... ``` bao ngoài",
            })
            continue
        line = raw_s.lstrip("# ").strip()
        m_shot = _CANONICAL_SHOT_RE.match(line)
        if m_shot:
            active = {
                "number": int(m_shot.group(1)),
                "timecode": m_shot.group(2).strip(),
                "fields": {},
                "raw_header": raw_s,
            }
            shots.append(active)
            last_field = None
            continue
        m_field = _CANONICAL_FIELD_RE.match(line)
        if m_field and active is not None:
            key = re.sub(r"_+", " ", m_field.group(1).upper())
            active["fields"][key] = m_field.group(2).strip().strip('"')
            last_field = key
            continue
        if active is None and ":" in line:
            k, _, v = line.partition(":")
            globals_dict[k.strip().upper()] = v.strip()
        elif active is not None:
            if _parse_field_line(raw_s) is not None:
                anomalies.append({
                    "code": "MARKDOWN_FIELD_WRAPPER",
                    "shot": f"SHOT_{len(shots):02d}",
                    "detail": f"Dòng '{raw_s[:48]}' có dấu ** hoặc - ở tên trường nên engine sẽ bỏ qua",
                })
            elif _is_trailing_prose(raw_s):
                anomalies.append({
                    "code": "TRAILING_CHATGPT_PROSE",
                    "shot": f"SHOT_{len(shots):02d}",
                    "detail": f"Lời thoại/ghi chú ChatGPT ở cuối ('{raw_s[:45]}...') bị dính vào trường cuối của SHOT",
                })
            elif last_field:
                active["fields"][last_field] = (active["fields"][last_field] + " " + line.lstrip("> ")).strip()
    return globals_dict, shots, anomalies


def _clock_to_seconds(token: str) -> int:
    clean = token.strip()
    if not re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", clean):
        raise ValueError(clean)
    parts = clean.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    raise ValueError(clean)


_UNIT_WORDS_PF = frozenset({
    "km", "kilômét", "ki-lô-mét", "kilomet", "m", "mét", "met", "cm", "mm",
    "%", "phần", "trăm", "tấn", "tạ", "kg", "tỷ", "tỉ", "triệu", "nghìn", "ngàn",
    "giờ", "phút", "giây", "ngày", "tuần", "tháng", "năm", "thế", "kỷ",
    "độ", "lần", "hải", "lý", "teu", "usd", "đô", "tờ", "tàu", "chiếc", "lượt", "người",
})
_NUMBER_WORDS_PF = frozenset({
    "một", "hai", "ba", "bốn", "tư", "năm", "lăm", "sáu", "bảy", "bẩy",
    "tám", "chín", "mười", "mươi", "chục", "trăm", "nghìn", "ngàn",
    "triệu", "tỷ", "tỉ", "linh", "lẻ", "rưỡi", "phẩy", "chấm", "vài", "hơn", "gần", "tới",
})
_CONNECTOR_WORDS_PF = frozenset({
    "nhưng", "khiến", "trong", "nên", "nơi", "để", "vì", "còn", "rồi",
    "đồng", "và", "với", "trước", "sau", "tại", "khi", "mà", "chỉ", "lên", "tận", "gấp", "chưa",
})


def _pf_clean_tok(token: str) -> str:
    return str(token or "").strip(".,!?;:\"'()[]{}…-–—")


def _pf_is_num_or_quant(token: str) -> bool:
    c = _pf_clean_tok(token).casefold()
    if not c:
        return False
    return bool(re.fullmatch(r"\d+(?:[.,:/-]\d+)*%?", c)) or c in _NUMBER_WORDS_PF


def _pf_is_unit(token: str) -> bool:
    return _pf_clean_tok(token).casefold() in _UNIT_WORDS_PF


def _pf_is_proper(token: str) -> bool:
    c = _pf_clean_tok(token)
    return bool(c and c[0].isupper())


def _split_voice_sentences(voice_text: str) -> list[str]:
    clean = " ".join(str(voice_text or "").split()).strip()
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<!\d)(?<=[.!?…])\s+(?!\d)", clean) if p.strip()]
    return parts or [clean]


def _suggest_safe_sentence_split(sentence: str) -> dict[str, Any] | None:
    """Propose a non-destructive split hint that never breaks proper nouns or number+units."""
    words = [w for w in str(sentence or "").split() if w.strip()]
    n = len(words)
    if n < 8:
        return None
    lo = max(3, int(round(n * 0.30)))
    hi = min(n - 3, int(round(n * 0.72)))
    if lo > hi:
        lo, hi = 3, n - 3

    best: tuple[float, int] | None = None
    mid = n / 2.0
    for span in ((lo, hi), (3, n - 3)):
        for k in range(span[0], span[1] + 1):
            prev_w = words[k - 1]
            next_w = words[k]
            # Never split inside proper noun sequence or between number and unit / compound unit
            if _pf_is_proper(prev_w) and _pf_is_proper(next_w):
                continue
            if _pf_is_num_or_quant(prev_w) and (_pf_is_num_or_quant(next_w) or _pf_is_unit(next_w)):
                continue
            if _pf_clean_tok(prev_w).casefold() == "phần" and _pf_clean_tok(next_w).casefold() == "trăm":
                continue
            if _pf_clean_tok(prev_w).casefold() == "hải" and _pf_clean_tok(next_w).casefold() == "lý":
                continue
            if _pf_clean_tok(prev_w).casefold() == "thế" and _pf_clean_tok(next_w).casefold() == "kỷ":
                continue

            score = -abs(k - mid)
            if prev_w.rstrip().endswith((",", ";", ":", "—", "–")):
                score += 60.0
            if _pf_clean_tok(next_w).casefold() in _CONNECTOR_WORDS_PF:
                score += 32.0
            if best is None or score > best[0]:
                best = (score, k)
        if best is not None:
            break

    if best is None:
        return None
    split_idx = best[1]
    before = " ".join(words[:split_idx]).rstrip(",;: ")
    after = " ".join(words[split_idx:])
    return {
        "split_after_word_index": split_idx,
        "before_word_count": split_idx,
        "after_word_count": n - split_idx,
        "before_fragment": before,
        "after_fragment": after,
        "suggestion": f"Tách sau '{' '.join(words[max(0, split_idx - 2):split_idx])}' -> sang '{' '.join(words[split_idx:min(n, split_idx + 2)])}'.",
    }


def validate_script_preflight(
    folder: Path,
    markdown: str,
    *,
    root: Path,
    auto_fix: bool = False,
    _check_repaired: bool = True,
) -> dict[str, Any]:
    """Validate script.md against all VEBAY parser, SFX, URL, TTS, and Geo/Flag rules."""
    has_sourced_map_data = _has_real_sourced_map_data(folder)
    project_id = folder.name
    repaired_md, auto_fixes_preview = sanitize_authored_script(
        markdown, project_id, root=root, auto_fix=True, has_sourced_map_data=has_sourced_map_data
    )
    target_md = repaired_md if auto_fix else (markdown or "")

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    valid_sfx = valid_sfx_ids(root)
    local_sfx_dir = folder / "audio" / "sfx"
    local_sfx_safe = (
        not _is_link_or_junction(folder)
        and not _is_link_or_junction(folder / "audio")
        and not _is_link_or_junction(local_sfx_dir)
        and local_sfx_dir.resolve(strict=False).is_relative_to(folder.resolve())
    )
    geojson_path = str(root / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson")
    alias_map, max_words = _cached_country_lookup(geojson_path)

    globals_dict, parsed_shots, anomalies = _parse_strict_for_preflight(target_md)
    final_v64 = bool(re.search(r"(?im)^\s*VEBAY_RULES:\s*6\.4\s*$", markdown))
    for anomaly in anomalies:
        code = anomaly["code"]
        if code in {"MARKDOWN_FENCE", "MARKDOWN_FIELD_WRAPPER", "TRAILING_CHATGPT_PROSE"}:
            errors.append({
                "shot": anomaly["shot"],
                "code": code,
                "message": anomaly["detail"],
                "hint": "Nhấn 'Tự sửa định dạng & SFX' để tách chuẩn và làm sạch tự động.",
            })

    fmt = globals_dict.get("FORMAT", "9:16")
    if fmt not in {"9:16", "16:9"}:
        errors.append({
            "shot": None,
            "code": "INVALID_FORMAT",
            "message": f"FORMAT '{fmt[:32]}' không hợp lệ (parser chỉ nhận '9:16' hoặc '16:9').",
            "hint": "Đổi thành `FORMAT: 9:16` hoặc `FORMAT: 16:9` (không thêm `(1080x1920)`).",
        })

    raw_fps = globals_dict.get("FPS", "60")
    raw_fps_s = raw_fps.strip()
    fps_ok = False
    if re.fullmatch(r"\d{1,4}", raw_fps_s):
        fps_ok = int(raw_fps_s) in {24, 30, 60}
    if not fps_ok:
        errors.append({
            "shot": None,
            "code": "INVALID_FPS",
            "message": f"FPS '{raw_fps_s[:32]}' không hợp lệ (chỉ nhận số nguyên 24, 30 hoặc 60).",
            "hint": "Xóa chữ 'fps' phía sau hoặc rút số hợp lệ, chỉ ghi `FPS: 60`.",
        })

    if not parsed_shots:
        errors.append({
            "shot": None,
            "code": "NO_SHOTS",
            "message": "Chưa nhận diện được `## SHOT 01 — 00:00–00:06` nào hợp chuẩn.",
            "hint": "Dùng đúng mẫu `## SHOT 01 — 00:00–00:05` hoặc nhấn 'Lấy Prompt ChatGPT chuẩn' để tạo kịch bản mẫu.",
        })

    authored_countries = False
    map_data_path = folder / "map_data.json"
    if not _is_link_or_junction(folder) and map_data_path.is_file() and not _is_link_or_junction(map_data_path):
        try:
            if map_data_path.resolve().is_relative_to(folder.resolve()):
                md_json = json.loads(map_data_path.read_text(encoding="utf-8"))
                authored_countries = bool((md_json.get("layers") or {}).get("countries"))
        except Exception:
            authored_countries = False

    shot_summaries: list[dict[str, Any]] = []
    expected_start = 0
    total_duration = 0
    total_words = 0
    all_countries: dict[str, dict[str, Any]] = {}
    all_sfx_cues: list[str] = []
    saw_any_country_so_far = authored_countries

    for index, src in enumerate(parsed_shots, 1):
        shot_id = f"SHOT_{index:02d}"
        fields = src["fields"]
        shot_bad = False
        shot_warn = False

        if final_v64:
            public_text = f"{fields.get('POPUP', '')}\n{fields.get('VOICE', '')}"
            if re.search(r"\b(?:beat_sync(?:\.json)?\b|safe[- ]zone\s+ok\b|synced\s+by\b|sync\s+vo\b|ken\s+burns\s+\d+\s*%)", public_text, re.I):
                shot_bad = True
                errors.append({"shot": shot_id, "code": "VISIBLE_PRODUCTION_NOTE",
                               "message": "Nhãn biên tập lẫn vào POPUP hoặc VOICE.",
                               "hint": "Chuyển ghi chú kỹ thuật sang HÌNH ẢNH."})

        if src["number"] != index:
            shot_bad = True
            errors.append({
                "shot": shot_id,
                "code": "NON_CONTIGUOUS_SHOT_NUMBER",
                "message": f"Đánh số SHOT {src['number']:02d} bị nhảy cóc (đang chờ SHOT {index:02d}).",
                "hint": "Nhấn 'Tự sửa định dạng & SFX' để đánh lại số liên tục.",
            })

        has_fractional = bool(_FRACTIONAL_CLOCK_RE.search(src["timecode"]))
        clocks = [m.group(0) for m in _STRICT_CLOCK_RE.finditer(src["timecode"])]
        duration_sec = 0
        if has_fractional or len(clocks) != 2:
            shot_bad = True
            errors.append({
                "shot": shot_id,
                "code": "INVALID_TIMECODE",
                "message": (
                    f"{shot_id} có giây thập phân (`{src['timecode'][:32]}`); parser chỉ nhận giây nguyên `mm:ss`."
                    if has_fractional else
                    f"{shot_id} thiếu cặp timecode bắt đầu–kết thúc (`00:00–00:05`)."
                ),
                "hint": "Nhấn 'Tự sửa định dạng & SFX' hoặc đổi về đúng `## SHOT 01 — 00:00–00:05`.",
            })
        else:
            try:
                s0 = _clock_to_seconds(clocks[0])
                s1 = _clock_to_seconds(clocks[1])
            except ValueError:
                shot_bad = True
                errors.append({
                    "shot": shot_id,
                    "code": "INVALID_TIMECODE",
                    "message": f"{shot_id} có định dạng timecode không hợp lệ.",
                    "hint": "Dùng đúng mẫu `## SHOT 01 — 00:00–00:05`.",
                })
                s0, s1 = -1, -1
            if s0 >= 0 and (s0 != expected_start or s1 <= s0):
                shot_bad = True
                errors.append({
                    "shot": shot_id,
                    "code": "NON_CONTIGUOUS_TIMELINE",
                    "message": f"{shot_id} có timecode `{clocks[0]}–{clocks[1]}` không nối liền từ `{_format_clock(expected_start)}`.",
                    "hint": "Nhấn 'Tự sửa định dạng & SFX' để nối liền timecode không hở.",
                })
                duration_sec = max(1, s1 - s0)
                expected_start = s1 if s1 > expected_start else expected_start + duration_sec
            elif s0 >= 0:
                duration_sec = s1 - s0
                expected_start = s1
        total_duration += duration_sec

        voice = fields.get("VOICE", "").strip()
        visual = fields.get("HÌNH ẢNH", fields.get("HINH ANH", "")).strip()
        popup = fields.get("POPUP", "").strip()
        if not voice or not visual:
            shot_bad = True
            errors.append({
                "shot": shot_id,
                "code": "MISSING_VOICE_OR_VISUAL",
                "message": f"{shot_id} thiếu trường bắt buộc `VOICE:` hoặc `HÌNH ẢNH:`.",
                "hint": "Kiểm tra lại tên trường (không bọc `**VOICE:**`) và điền đủ lời đọc + mô tả hình.",
            })
        else:
            low_both = (voice + " " + visual + " " + popup).casefold()
            if any(pat in low_both for pat in _PLACEHOLDER_PATTERNS):
                shot_bad = True
                errors.append({
                    "shot": shot_id,
                    "code": "TEMPLATE_PLACEHOLDER",
                    "message": f"{shot_id} vẫn còn chữ mẫu `[HOOK...]` hoặc `[MAP EXTENT]` chưa thay nội dung thật.",
                    "hint": "Thay khung `[...]` bằng lời thoại và mô tả cảnh cụ thể.",
                })

        word_count = len([w for w in voice.split() if w.strip()])
        total_words += word_count
        words_per_sec = round(word_count / duration_sec, 2) if duration_sec > 0 else 0.0
        if duration_sec > 0 and voice:
            if words_per_sec > 4.2:
                shot_warn = True
                warnings.append({
                    "shot": shot_id,
                    "code": "SPEAKING_RATE_TOO_FAST",
                    "message": f"{shot_id}: lời đọc {word_count} từ / {duration_sec}s ({words_per_sec} từ/s), vượt ngưỡng nói tự nhiên (~3.5 từ/s).",
                    "hint": "Rút gọn VOICE hoặc tăng thời lượng shot thêm 1–2s để TTS Giọng chính chủ (Phất Bậy) không bị lẹm.",
                })
            elif words_per_sec < 1.1:
                shot_warn = True
                warnings.append({
                    "shot": shot_id,
                    "code": "SPEAKING_RATE_TOO_SLOW",
                    "message": f"{shot_id}: lời đọc hơi thưa ({word_count} từ / {duration_sec}s).",
                    "hint": "Cân nhắc rút ngắn thời lượng shot cho nhịp video gọn hơn.",
                })

        sentence_warnings: list[dict[str, Any]] = []
        if voice:
            for s_idx, sent in enumerate(_split_voice_sentences(voice), 1):
                sent_words = [w for w in sent.split() if w.strip()]
                scount = len(sent_words)
                if scount <= 18:
                    continue
                shot_warn = True
                is_over_24 = scount > 24
                split_hint = _suggest_safe_sentence_split(sent)
                hint_text = (
                    split_hint["suggestion"]
                    if isinstance(split_hint, dict) and split_hint.get("suggestion")
                    else "Tách thành 2 câu ngắn gọn (~10–15 từ/câu) tại dấu phẩy hoặc cụm nối, giữ nguyên tên riêng và số + đơn vị."
                )
                warn_obj = {
                    "shot": shot_id,
                    "sentence_index": s_idx,
                    "code": "VOICE_SENTENCE_OVER_24_WORDS" if is_over_24 else "VOICE_SENTENCE_OVER_18_WORDS",
                    "level": "warning",
                    "severity": "high" if is_over_24 else "warning",
                    "word_count": scount,
                    "sentence": sent,
                    "split_hint": split_hint,
                    "message": (
                        f"{shot_id} câu {s_idx}: dài {scount} từ (>24 từ — rủi ro hụt hơi / đều nhịp đọc Giọng chính chủ Phất Bậy)."
                        if is_over_24
                        else f"{shot_id} câu {s_idx}: dài {scount} từ (>18 từ — nên cân nhắc tách nhịp thở)."
                    ),
                    "hint": hint_text,
                }
                warnings.append(warn_obj)
                sentence_warnings.append(warn_obj)

        popup_words = len([w for w in popup.split() if w.strip()])
        if popup_words > 7:
            shot_warn = True
            warnings.append({
                "shot": shot_id,
                "code": "POPUP_TOO_LONG",
                "message": f"{shot_id}: `POPUP` có {popup_words} từ (>7 từ), dễ tràn khung dọc 9:16.",
                "hint": "Rút `POPUP` còn 2–6 từ cô đọng.",
            })

        inline_url = fields.get("ASSET URL", fields.get("IMAGE URL", fields.get("PHOTO URL", ""))).strip()
        if not inline_url:
            m_url = re.search(r"https?://[^\s<>\])]+", visual, re.I)
            if m_url:
                inline_url = m_url.group(0).rstrip(".,;")
        if inline_url and inline_url.casefold() not in {"none", "không", "khong", "n/a", "-", "null"}:
            if inline_url.lower().startswith("http://"):
                shot_bad = True
                errors.append({
                    "shot": shot_id,
                    "code": "INSECURE_HTTP_URL",
                    "message": f"{shot_id}: URL ảnh `{inline_url}` dùng `http://` không được phép; engine chỉ nhận `https://`.",
                    "hint": "Tải ảnh vào tab Map Assets của project hoặc dùng URL `https://` + `ASSET LICENSE:`.",
                })
            elif not fields.get("ASSET LICENSE", "").strip():
                shot_bad = True
                errors.append({
                    "shot": shot_id,
                    "code": "INLINE_URL_MISSING_LICENSE",
                    "message": f"{shot_id} chứa URL ảnh ngoài nhưng thiếu dòng `ASSET LICENSE:`.",
                    "hint": "Thêm `ASSET LICENSE: CC-BY-4.0` (hoặc xóa URL ngoài nếu ChatGPT tự bịa link).",
                })

        raw_sfx = fields.get("SFX", "").strip()
        shot_sfx: list[str] = []
        if raw_sfx and raw_sfx.casefold() not in SILENT_SFX_TOKENS:
            for item in [p.strip() for p in re.split(r"[,;]+", raw_sfx) if p.strip()]:
                if item.casefold() in SILENT_SFX_TOKENS:
                    continue
                shot_sfx.append(item)
                if item not in all_sfx_cues:
                    all_sfx_cues.append(item)
                local_file = local_sfx_dir / f"{item}.wav"
                has_local = (
                    local_sfx_safe
                    and re.fullmatch(r"[a-z0-9_]+", item)
                    and local_file.is_file()
                    and not _is_link_or_junction(local_file)
                    and local_file.resolve().is_relative_to(folder.resolve())
                )
                if item not in valid_sfx and not has_local:
                    shot_bad = True
                    suggestion = SFX_SYNONYMS.get(re.sub(r"[^a-z0-9_]+", "_", _words(item)).strip("_"))
                    errors.append({
                        "shot": shot_id,
                        "code": "UNKNOWN_SFX",
                        "message": f"{shot_id}: SFX `{item}` không tồn tại trong kho SFX thật ({len(valid_sfx)} ID).",
                        "hint": f"Nhấn 'Tự sửa định dạng & SFX' (gợi ý: `{suggestion}`)." if suggestion else "Thay bằng một SFX chuẩn hoặc `none`.",
                    })

        has_border_trace = "border_trace" in fields.get("MOTION RULE", "").casefold()
        positive_clauses: list[str] = []
        negated_clauses: list[str] = []
        for match in _COUNTRY_DIRECTED_RE.finditer(visual):
            if match.group(1):
                negated_clauses.append(match.group(2))
            elif match.group(3):
                positive_clauses.append(match.group(3))
        directed_str = " ".join(positive_clauses)
        negated_str = " ".join(negated_clauses)
        full_shot_ctx = f"{visual} {voice}"
        negated_isos = {c["iso3"] for c in _match_countries_in_text(negated_str, alias_map, max_words, full_text=full_shot_ctx)} if negated_str else set()

        directed_matches = [c for c in _match_countries_in_text(directed_str, alias_map, max_words, full_text=full_shot_ctx) if c["iso3"] not in negated_isos]
        visual_all_matches = [c for c in _match_countries_in_text(full_shot_ctx, alias_map, max_words, full_text=full_shot_ctx) if c["iso3"] not in negated_isos]
        for c in visual_all_matches:
            all_countries[c["iso3"]] = c
        if visual_all_matches:
            saw_any_country_so_far = True

        if not authored_countries:
            candidates: list[tuple[int, int, dict[str, Any]]] = []
            if directed_matches:
                candidates = [(2, item["alias_len"], item) for item in directed_matches]
            elif has_border_trace:
                voice_matches = [c for c in _match_countries_in_text(voice, alias_map, max_words, full_text=full_shot_ctx) if c["iso3"] not in negated_isos]
                candidates = [(1, item["alias_len"], item) for item in voice_matches]
            if len(candidates) >= 2:
                candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
                if candidates[0][:2] == candidates[1][:2]:
                    names = f"{candidates[0][2]['display']} & {candidates[1][2]['display']}"
                    shot_bad = True
                    errors.append({
                        "shot": shot_id,
                        "code": "AMBIGUOUS_MULTI_COUNTRY_SHOT",
                        "message": f"{shot_id}: nêu 2 quốc gia ngang hàng ({names}) khiến engine gắn cờ bị mơ hồ.",
                        "hint": "Tách mỗi quốc gia chính thành 1 SHOT riêng, dùng từ nối ('nối từ A đến B') để tự động vẽ cờ và tuyến nối.",
                    })
            if has_border_trace and not saw_any_country_so_far and not visual_all_matches:
                shot_warn = True
                warnings.append({
                    "shot": shot_id,
                    "code": "BORDER_TRACE_WITHOUT_COUNTRY",
                    "message": f"{shot_id} có `border_trace` nhưng chưa nêu tên quốc gia cụ thể trong `HÌNH ẢNH`/`VOICE`.",
                    "hint": "Nêu rõ tên quốc gia (ví dụ `hiển thị lãnh thổ Việt Nam`) hoặc bỏ `border_trace`.",
                })

        motion_tokens = [re.sub(r"[^a-z0-9_]+", "_", p.strip().lower()).strip("_") for p in fields.get("MOTION RULE", "").split(",") if p.strip()]
        if not has_sourced_map_data:
            map_only = [tok for tok in motion_tokens if tok in MAP_DATA_ONLY_MOTION_RULES]
            if map_only:
                shot_warn = True
                warnings.append({
                    "shot": shot_id,
                    "code": "MAP_DATA_REQUIRED_MOTION_RULE",
                    "message": f"{shot_id}: rule `{', '.join(map_only)}` cần `map_data.json` có tọa độ WGS84 riêng.",
                    "hint": "Dùng `fly_to, border_trace, highlight` cho kịch bản thuần SCRIPT.MD để tránh thiếu dữ liệu tuyến đường.",
                })

        scene_req = fields.get("SCENE TYPE", globals_dict.get("SCENE_TYPE", "map_studio_stage")).strip()
        if scene_req:
            try:
                resolve_scene_type(scene_req)
            except ValueError:
                shot_warn = True
                warnings.append({
                    "shot": shot_id,
                    "code": "UNSUPPORTED_SCENE_TYPE",
                    "message": f"{shot_id}: `SCENE TYPE: {scene_req[:32]}` không chuẩn; engine sẽ ép về `map_studio_stage`.",
                    "hint": "Dùng `SCENE TYPE: map_studio_stage`.",
                })

        shot_summaries.append({
            "id": shot_id,
            "title": f"SHOT {index:02d} ({clocks[0]}–{clocks[1]})" if len(clocks) == 2 and not has_fractional else shot_id,
            "duration_sec": duration_sec,
            "word_count": word_count,
            "words_per_sec": words_per_sec,
            "popup_words": popup_words,
            "sfx": shot_sfx,
            "countries": [{"iso3": c["iso3"], "iso2": c["iso2"], "name": c["display"]} for c in visual_all_matches],
            "sentence_warnings": sentence_warnings,
            "status": "bad" if shot_bad else ("warn" if shot_warn else "ok"),
        })

    preview_compatible = True
    if shot_summaries and shot_summaries[0]["duration_sec"] > 18:
        preview_compatible = False
        warnings.append({
            "shot": "SHOT_01",
            "code": "PREVIEW_OVER_18S",
            "message": f"SHOT 01 dài {shot_summaries[0]['duration_sec']}s (>18s) nên nút 'Preview biên tập ≤18s' sẽ không chạy được.",
            "hint": "Giữ mỗi shot trong khoảng 4–7 giây.",
        })
    elif len(shot_summaries) >= 2 and 6 < shot_summaries[0]["duration_sec"] <= 18:
        warnings.append({
            "shot": "SHOT_01",
            "code": "HOOK_PACE_SLOW",
            "message": f"SHOT 01 dài {shot_summaries[0]['duration_sec']}s; chuẩn VEBAY Master tối ưu khóa Hook nghịch lý ở 4–5s.",
            "hint": "Rút câu mở đầu còn ~13–17 từ để đóng SHOT 01 trong 4–5 giây đầu.",
        })

    for idx_w, shot_sum in enumerate(shot_summaries[1:], 2):
        if shot_sum["duration_sec"] > 8:
            warnings.append({
                "shot": f"SHOT_{idx_w:02d}",
                "code": "BODY_SHOT_TOO_LONG",
                "message": f"SHOT_{idx_w:02d} dài {shot_sum['duration_sec']}s (>8s), dễ chùng nhịp giữa video.",
                "hint": "Chia thành các nhịp 4–6s theo Nhịp Sóng 4 Pha VEBAY.",
            })

    explicit_cams = [s["fields"].get("CAMERA RULE", "").strip().casefold() for s in parsed_shots]
    for idx_c in range(2, len(explicit_cams)):
        c0, c1, c2 = explicit_cams[idx_c - 2], explicit_cams[idx_c - 1], explicit_cams[idx_c]
        if c0 and c0 == c1 == c2:
            warnings.append({
                "shot": f"SHOT_{idx_c + 1:02d}",
                "code": "REPEATED_CAMERA_RULE",
                "message": f"3 shot liên tiếp dùng cùng CAMERA RULE `{c2}`, dễ gây lặp chuyển động.",
                "hint": "Luân phiên `wide_establish`, `smooth_fly_to`, `slow_push_in`, `pull_back_context` theo Nhịp Sóng 4 Pha.",
            })
            break

    has_any_inflection = any(
        ("?" in (s["fields"].get("VOICE") or "")) or ("!" in (s["fields"].get("VOICE") or ""))
        for s in parsed_shots
    )
    if len(shot_summaries) >= 4 and not has_any_inflection:
        warnings.append({
            "shot": "SHOT_01",
            "code": "FLAT_VOICE_NO_INFLECTION",
            "message": "Toàn bộ lời thoại `VOICE:` chỉ dùng dấu `.`, thiếu câu hỏi `?` và câu cảm thán `!` nên giọng đọc sẽ bị phẳng.",
            "hint": "Mở SHOT 01 bằng câu hỏi nghịch lý (`?`), thêm câu nhấn quy mô/biến cố (`!`) để VieNeu-TTS lên xuống ngữ điệu tự nhiên.",
        })

    if len(shot_summaries) >= 3 and len(all_sfx_cues) == 0:
        warnings.append({
            "shot": "SHOT_01",
            "code": "ALL_SHOTS_SILENT_SFX",
            "message": "Toàn bộ các shot đang để `SFX: none`, thiếu âm thanh mở nhịp và nhấn điểm rơi thị giác.",
            "hint": "Gắn 1–2 SFX 48kHz thật mỗi shot (vd: `soft_swoosh, breath_swell`, `location_ping`, `riser, hit`, `tiny_chime`).",
        })

    for idx_m, src_m in enumerate(parsed_shots, 1):
        sid_m = f"SHOT_{idx_m:02d}"
        v_text = src_m["fields"].get("VOICE", "").strip()
        cam_val = src_m["fields"].get("CAMERA RULE", "").strip().casefold()
        has_emphasis = ("?" in v_text) or ("!" in v_text)
        if not has_emphasis:
            continue
        if cam_val == "overhead_locked":
            warnings.append({
                "shot": sid_m,
                "code": "EMPHASIS_STATIC_CAMERA_MISMATCH",
                "message": f"{sid_m}: lời đọc có ngữ điệu mạnh (`?`/`!`) nhưng `CAMERA RULE: overhead_locked` lại khóa cứng góc nhìn.",
                "hint": "Đổi sang `slow_push_in` (zoom-in nhấn câu hỏi/điểm nóng) hoặc `pull_back_context` (zoom-out lộ quy mô cảm thán).",
            })
        if len(shot_summaries) >= 3 and not shot_summaries[idx_m - 1]["sfx"]:
            warnings.append({
                "shot": sid_m,
                "code": "EMPHASIS_MISSING_SFX",
                "message": f"{sid_m}: câu `VOICE` có nhấn `?`/`!` nhưng chưa gắn `SFX` đồng bộ điểm nhấn.",
                "hint": "Thêm `breath_swell`, `soft_pop`, `riser, hit` hoặc `marimba_accent` khớp nhịp giọng.",
            })

    avg_wps = round(total_words / total_duration, 2) if total_duration > 0 else 0.0
    status = "INVALID" if errors else ("READY_WITH_WARNINGS" if warnings else "READY")

    repaired_valid = len(errors) == 0
    if not auto_fix and errors and _check_repaired and repaired_md.strip() != (markdown or "").strip():
        repaired_valid = bool(
            validate_script_preflight(
                folder,
                repaired_md,
                root=root,
                auto_fix=False,
                _check_repaired=False,
            )["valid"]
        )

    return {
        "status": status,
        "valid": len(errors) == 0,
        "can_autofix": bool(auto_fixes_preview) and repaired_md.strip() != (markdown or "").strip(),
        "repaired_valid": repaired_valid,
        "auto_fixes": auto_fixes_preview,
        "repaired_markdown": repaired_md,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "shot_count": len(shot_summaries),
            "total_duration_sec": total_duration,
            "preview_compatible": preview_compatible,
            "avg_words_per_sec": avg_wps,
            "detected_countries": [
                {"iso3": c["iso3"], "iso2": c["iso2"], "name": c["display"]}
                for c in all_countries.values()
            ],
            "sfx_cues": all_sfx_cues,
        },
        "shots": shot_summaries,
    }


def _clean_topic(topic: str, max_len: int = 360) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", topic or "")
    return re.sub(r"\s+", " ", cleaned).strip()[:max_len]


_ENGINE_INTERNAL_ASSET_DIRS = frozenset({
    "nasa",
    "natural_earth",
    "flags",
    "script_links",
    "satellite",
    "reference_photos",
    "3d",
    "crawled",
    "mapeffect",
})

_ENGINE_METADATA_FILENAMES = frozenset({
    "manifest.json",
    "source.json",
    "source_manifest.json",
    "provenance.json",
    "asset_provenance.json",
})


def _list_project_custom_assets(folder: Path | None) -> list[str]:
    """List user-uploaded custom assets inside `<folder>/assets` safely, skipping engine caches & manifests."""
    if folder is None or _is_link_or_junction(folder) or not folder.is_dir():
        return []
    folder_resolved = folder.resolve()
    assets_dir = folder / "assets"
    if _is_link_or_junction(assets_dir) or not assets_dir.is_dir():
        return []
    assets_resolved = assets_dir.resolve()
    if assets_resolved != folder_resolved / "assets":
        return []

    out: list[str] = []

    def _scan(directory: Path, depth: int) -> None:
        if len(out) >= 24 or depth > 6:
            return
        try:
            with os.scandir(directory) as entries:
                items = sorted(entries, key=lambda e: e.name)
        except OSError:
            return
        for entry in items:
            if len(out) >= 24:
                return
            name_low = entry.name.casefold()
            if depth == 0 and name_low in _ENGINE_INTERNAL_ASSET_DIRS:
                continue
            if entry.name.startswith("."):
                continue
            if _is_link_or_junction(entry):
                continue
            try:
                resolved = Path(entry.path).resolve()
                if not resolved.is_relative_to(assets_resolved):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    _scan(resolved, depth + 1)
                elif entry.is_file(follow_symlinks=False):
                    if name_low in _ENGINE_METADATA_FILENAMES or name_low.startswith("license"):
                        continue
                    out.append(resolved.relative_to(assets_resolved).as_posix())
            except OSError:
                continue

    _scan(assets_resolved, 0)
    return out


_BLOCKED_HUMAN_3D_RE = re.compile(
    r"(?:^|[_\-/.\s])("
    r"vebay[_\s-]*char|con[_\s-]*nguoi|nguoi|stickman|stick[_\s-]*man|human|humans|"
    r"person|people|pedestrian|character|characters|soldier|soldiers|worker|workers|"
    r"presenter|presenters|avatar"
    r")(?:$|[_\-/.\s])",
    re.IGNORECASE,
)


def _load_3d_catalog(root: Path) -> list[dict[str, str]]:
    reg_path = root / "assets" / "3d" / "registry.json"
    if not reg_path.is_file() or _is_link_or_junction(reg_path) or _is_link_or_junction(reg_path.parent):
        return []
    try:
        payload = json.loads(reg_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    out: list[dict[str, str]] = []
    for item in payload.get("assets") or []:
        if not isinstance(item, dict) or item.get("quarantine_status") != "approved":
            continue
        if item.get("role") == "background":
            continue
        aid = str(item.get("asset_id") or "").strip()
        if not aid or "vebay_char_" in aid.casefold() or _BLOCKED_HUMAN_3D_RE.search(aid):
            continue
        cat = str(item.get("category") or "entity_3d").strip()
        dims = item.get("dimensions_meters") or {}
        length_m = dims.get("length")
        label = f"{aid} ({int(length_m)}m)" if isinstance(length_m, (int, float)) else aid
        out.append({"id": aid, "category": cat, "label": label})
    return out


def _load_mapeffect_catalog_summary(root: Path) -> dict[str, Any]:
    """Read compact V23.6.1 MapEffect catalog counts + key engine tags for prompt pack UI."""
    cat_path = root / "assets" / "mapeffect" / "vebay_v23_6_chatbot_asset_catalog.json"
    if cat_path.is_file() and not _is_link_or_junction(cat_path) and not _is_link_or_junction(cat_path.parent):
        try:
            payload = json.loads(cat_path.read_text(encoding="utf-8"))
            overview = payload.get("catalog_counts_overview") or {}
            tags = payload.get("tags_and_engine_ids") or {}
            return {
                "schema": payload.get("schema", "vebay.chatbot_asset_catalog.v23.6.1"),
                "single_map_lock": True,
                "zero_human_stickman": True,
                "owner_voice_label": "Giọng chính chủ (Phất Bậy)",
                "default_metric_card": "Split-Flap Counter (#0B1220 / #F59E0B)",
                "counts": overview,
                "moving_objects_3d": (tags.get("moving_objects_3d") or {}).get("ids") or [],
                "pin_presets": list(((tags.get("tien_ich_pins_and_utilities") or {}).get("pin_presets_18") or {}).keys()),
                "intro_presets": list(((tags.get("templates_and_intro") or {}).get("intro_templates_6") or {}).keys()),
                "weather_presets": (tags.get("thoi_tiet") or {}).get("engine_weather_presets_8") or [],
            }
        except Exception:
            pass
    return {
        "schema": "vebay.chatbot_asset_catalog.v23.6.1",
        "single_map_lock": True,
        "zero_human_stickman": True,
        "owner_voice_label": "Giọng chính chủ (Phất Bậy)",
        "default_metric_card": "Split-Flap Counter (#0B1220 / #F59E0B)",
        "counts": {},
    }


def _live_asset_counts(root: Path) -> dict[str, int]:
    flags_count = 271
    flags_cat = root / "assets" / "vendor" / "flag-icons" / "catalog.json"
    if flags_cat.is_file() and not _is_link_or_junction(flags_cat):
        try:
            flags_count = len(json.loads(flags_cat.read_text(encoding="utf-8")).get("items") or [])
        except Exception:
            pass
    vehicles_count = 11
    vendor_cat = root / "assets" / "vendor" / "catalog.json"
    if vendor_cat.is_file() and not _is_link_or_junction(vendor_cat):
        try:
            vehicles_count = len(json.loads(vendor_cat.read_text(encoding="utf-8")).get("items") or [])
        except Exception:
            pass
    try:
        wh_total = len(media_warehouse.list_items())
    except Exception:
        wh_total = 2319
    sfx_count = len(load_sfx_catalog(root))
    models_3d_count = len(_load_3d_catalog(root))
    return {
        "sfx": sfx_count,
        "flags": flags_count,
        "vehicles": vehicles_count,
        "models_3d": models_3d_count,
        "warehouse_total": wh_total,
    }


VEBAY_SIGNATURE_PACING: dict[str, Any] = {
    "id": "vebay_master",
    "title": "VEBAY Signature Master — Nhịp Sóng 4 Pha Độc Quyền",
    "note": "Hợp nhất thế mạnh & loại bỏ nhược điểm của @VaryKhamPha, @MapMath và @GeoGlobeTales",
    "pillars": [
        "PHA 1 · Hook Nghịch Lý 4–5s (vượt @VaryKhamPha): mở nghịch lý địa lý ngay 00:00, POPUP 2–4 từ nảy soft_pop + marimba_accent; bỏ cắt vụn 1s, rung lắc và bass_drop lấn giọng.",
        "PHA 2 · Định Vị & Số Liệu Tinh Gọn (vượt @MapMath): gắn con số km / % / quy mô thật với count_up / data_callout 1 tiêu điểm rõ; bỏ HUD bảng biểu rối mắt & tick dày.",
        "PHA 3 · Chuỗi Tỷ Lệ 3D & J-cut 0.14s (vượt @GeoGlobeTales): luân phiên wide_establish -> smooth_fly_to -> slow_push_in -> pull_back_context, nền sáng Curious Earth + cờ tròn ISO xuyên suốt; bỏ giữ tĩnh >6s.",
        "PHA 4 · Kết Đọng Payoff 4–6s: giải đáp trực diện câu hỏi Hook + 0.6s nghỉ thị giác với tiny_chime / soft_pop.",
    ],
}


def _build_vebay_shot_blueprint(duration_sec: int) -> list[dict[str, Any]]:
    """Generate a contiguous 4-phase VEBAY Signature Master shot blueprint for target duration."""
    total = max(12, min(180, int(duration_sec)))
    hook_dur = 4 if total <= 24 else 5
    rem = total - hook_dur
    durations: list[int] = [hook_dur]
    if rem <= 7:
        durations.append(max(4, rem))
    else:
        n_rest = max(2, round(rem / 5.2))
        while rem // n_rest < 4 and n_rest > 1:
            n_rest -= 1
        base, extra = divmod(rem, n_rest)
        for i in range(n_rest):
            durations.append(base + (1 if i >= (n_rest - extra) else 0))

    total_shots = len(durations)
    cameras_body = ("smooth_fly_to", "slow_push_in", "pull_back_context", "gentle_pan")
    blueprint: list[dict[str, Any]] = []
    cursor = 0
    for idx, dur in enumerate(durations, 1):
        start_s = cursor
        end_s = start_s + dur
        cursor = end_s
        if idx == 1:
            phase = "PHA 1 · Hook Nghịch Lý"
            camera = "wide_establish"
            motion = "reveal, fly_to, border_trace, kinetic_headline"
            sfx = "soft_swoosh, breath_swell"
            voice_guide = "Hook (?) / nghịch lý (!) — mở toàn cảnh"
        elif idx == total_shots:
            phase = "PHA 4 · Kết Đọng Payoff"
            camera = "pull_back_context"
            motion = "zoom_out, highlight, hold"
            sfx = "tiny_chime"
            voice_guide = "Chốt payoff (?/.) — lùi khung + 0.6s nghỉ"
        elif idx == 2:
            phase = "PHA 2 · Định Vị & Số Liệu"
            camera = "smooth_fly_to"
            motion = "fly_to, border_trace, count_up, data_callout"
            sfx = "location_ping, soft_pop"
            voice_guide = "Nhấn số liệu (!) — bay vào điểm nóng"
        else:
            camera = cameras_body[(idx - 2) % len(cameras_body)]
            if camera == "slow_push_in":
                phase = "PHA 3 · Cơ Chế Địa Hình"
                motion = "push_in, reveal, highlight"
                sfx = "riser, soft_pop"
                voice_guide = "Cảnh báo / câu hỏi (?/!) — zoom vào"
            elif camera == "pull_back_context":
                phase = "PHA 2/3 · Đối Chiếu Quy Mô"
                motion = "zoom_out, fly_to, border_trace, data_callout"
                sfx = "whoosh, bass_drop"
                voice_guide = "So sánh quy mô (!) — zoom ra toàn cảnh"
            else:
                phase = "PHA 3 · Cơ Chế Địa Hình" if idx % 2 == 1 else "PHA 2/3 · Đối Chiếu Quy Mô"
                motion = "fly_to, border_trace, data_callout"
                sfx = "soft_pop, marimba_accent"
                voice_guide = "Dẫn chứng & số liệu (!) — chuyển góc nhìn"

        blueprint.append({
            "shot": f"SHOT {idx:02d}",
            "window": f"{_format_clock(start_s)}–{_format_clock(end_s)}",
            "duration_sec": dur,
            "phase": phase,
            "words_target": max(10, round(dur * 3.2)),
            "voice_guide": voice_guide,
            "camera_rule": camera,
            "motion_rule": motion,
            "sfx": sfx,
        })
    return blueprint


_SFX_ROLE_LABELS_VI: dict[str, str] = {
    "transition": "Chuyển cảnh & Mở nhịp",
    "foreground_accent": "Nhấn tiêu điểm & Số liệu",
    "ambience": "Không gian biển / gió / nền",
    "movement_bed": "Chuyển động phương tiện",
}

_SERIOUS_TOPIC_HINTS: tuple[str, ...] = (
    "chiến tranh",
    "xung đột",
    "thiệt mạng",
    "tử vong",
    "thảm họa",
    "thiên tai",
    "nạn nhân",
    "diệt chủng",
    "tranh chấp chủ quyền",
    "hoàng sa",
    "trường sa",
)

PROMPT_TOPIC_PRESETS: tuple[dict[str, str], ...] = (
    {
        "label": "Eo biển Malacca",
        "topic": "Vì sao gần 1/4 hàng hóa đường biển toàn cầu phải chui qua nút thắt 2,8 km ở eo biển Malacca?",
        "focus": "Nhấn mạnh 23,7% thương mại biển, khúc cua Phillip Channel rộng 2,8 km gần Singapore và rủi ro đứt gãy chuỗi cung ứng.",
    },
    {
        "label": "Kênh đào Suez",
        "topic": "Vì sao một con kênh nhân tạo 193 km ở Ai Cập lại tiết kiệm được 8.900 km vòng qua châu Phi?",
        "focus": "So sánh tuyến Suez với mũi Hảo Vọng, 12% thương mại toàn cầu và điểm nghẽn tàu container 400m.",
    },
    {
        "label": "Điểm Nemo",
        "topic": "Vì sao ở Điểm Nemo giữa Thái Bình Dương, con người gần trạm vũ trụ ISS hơn cả đất liền?",
        "focus": "Đối chiếu khoảng cách 2.688 km tới đảo gần nhất với độ cao quỹ đạo 400 km của trạm ISS.",
    },
    {
        "label": "Eo biển Hormuz",
        "topic": "Vì sao eo biển Hormuz rộng vài chục km giữa Iran và Oman lại nắm mạch dầu mỏ của cả thế giới?",
        "focus": "Nêu ~20% lượng dầu mỏ vận chuyển đường biển toàn cầu đi qua luồng tàu hẹp trong Vịnh Ba Tư.",
    },
    {
        "label": "Kênh đào Panama",
        "topic": "Kênh đào Panama nâng tàu khổng lồ vượt cao độ 26 mét qua lục địa châu Mỹ bằng cơ chế nào?",
        "focus": "Giải thích hệ thống âu thuyền bậc thang hồ Gatun cao 26 m trên mực nước biển nối Đại Tây Dương và Thái Bình Dương.",
    },
)


def _is_serious_topic(topic: str, focus_notes: str, tone_mode: str) -> bool:
    if tone_mode == "serious_documentary":
        return True
    combined = f"{topic} {focus_notes}".casefold()
    return any(kw in combined for kw in _SERIOUS_TOPIC_HINTS)


def build_chatgpt_prompt_pack(
    *,
    root: Path,
    project_id: str | None = None,
    aspect: str = "9:16",
    style: str = "vebay_master",
    duration_sec: int = 120,
    topic: str = "",
    focus_notes: str = "",
    tone_mode: str = "curious_earth",
    folder: Path | None = None,
) -> dict[str, Any]:
    """Generate a compact V23-hardened ChatGPT prompt pack locked to VEBAY's unified Master Pacing."""
    ep_id = project_id or "EP_NEW_VIDEO"
    safe_topic = _clean_topic(topic) or "Bí ẩn địa lý / tuyến hàng hải hoặc lịch sử thế giới (bạn thay chủ đề tại đây)"
    safe_focus = _clean_topic(focus_notes, max_len=420)
    serious = _is_serious_topic(safe_topic, safe_focus, tone_mode)
    effective_tone = "serious_documentary" if serious else "curious_earth"
    style_key = str(style or "").strip().lower()
    is_editor_nhieuchuyen = style_key == "editor_nhieuchuyen"
    is_vebay_signature = style_key == "vebay_signature"
    is_nc_unified = is_editor_nhieuchuyen or is_vebay_signature
    canonical_style = style_key if is_nc_unified else VEBAY_SIGNATURE_PACING["id"]
    style_title = (
        "VEBAY Signature (Esri World Imagery)"
        if is_vebay_signature
        else (
            "Editor Nhiều Chuyện (@editornhieuchuyen · Data Explainer & Ảnh Crawl Báo Chí)"
            if is_editor_nhieuchuyen
            else VEBAY_SIGNATURE_PACING["title"]
        )
    )
    blueprint = _build_vebay_shot_blueprint(duration_sec)
    shot_count = len(blueprint)
    first_shot = blueprint[0]

    sfx_items = load_sfx_catalog(root)
    if serious:
        sfx_items = [item for item in sfx_items if item["id"] not in {"comic_pop", "comic_boing_soft"}]
    sfx_by_role: dict[str, list[str]] = {}
    for item in sfx_items:
        sfx_by_role.setdefault(item["role"], []).append(item["id"])
    sfx_groups = [
        {"role": role, "label": _SFX_ROLE_LABELS_VI.get(role, role), "ids": ids}
        for role, ids in sfx_by_role.items()
    ]

    custom_assets = _list_project_custom_assets(folder)
    three_d_assets = _load_3d_catalog(root)
    mapeffect_summary = _load_mapeffect_catalog_summary(root)
    counts = _live_asset_counts(root)
    counts["sfx"] = len(sfx_items)
    if mapeffect_summary.get("counts"):
        counts["mapeffect_models_3d"] = int((mapeffect_summary["counts"].get("kho_mau_3d") or {}).get("downloaded_local_glb_and_sprites") or 35)
        counts["mapeffect_icons"] = int((mapeffect_summary["counts"].get("icon_dong") or {}).get("engine_stroke_icons_100") or 100)
        counts["mapeffect_callouts"] = int((mapeffect_summary["counts"].get("call_out") or {}).get("total_live") or 132)
        counts["mapeffect_sfx_132"] = int((mapeffect_summary["counts"].get("am_thanh") or {}).get("live_sfx_wav_132") or 132)

    sfx_lines = "\n".join(
        f"  - {_SFX_ROLE_LABELS_VI.get(role, role)} ({role}): {', '.join(ids)}"
        for role, ids in sfx_by_role.items()
    )
    blueprint_lines = "\n".join(
        f"  - {b['shot']} ({b['window']}, {b['duration_sec']}s) [{b['phase']}]: "
        f"~{b['words_target']} từ | GIỌNG: {b['voice_guide']} | CAMERA: {b['camera_rule']} | MOTION: {b['motion_rule']} | SFX: {b['sfx']}"
        for b in blueprint
    )
    intent_list = ", ".join(name for name, _ in WAREHOUSE_INTENTS)
    three_d_note = (
        "\n   - Mô hình 3D tỷ lệ mét thật có sẵn: "
        + ", ".join(item["label"] for item in three_d_assets)
        + " (nhắc tự nhiên 'tàu container chạy dọc luồng hẹp...' trong `HÌNH ẢNH:` khi chủ đề hàng hải)."
        if three_d_assets else ""
    )
    custom_section = (
        "\n- File riêng người dùng đã upload vào project: " + ", ".join(custom_assets)
        if custom_assets else ""
    )
    tone_rule = (
        "\n8. **Chế độ Chủ đề Nghiêm cẩn / Nhạy cảm (ĐANG BẬT)**: Giữ giọng điệu tài liệu chuẩn mực, khách quan; TUYỆT ĐỐI KHÔNG dùng từ ngữ giễu nhại hay SFX hài (`comic_pop`, `comic_boing_soft`)."
        if serious else
        "\n8. **Tông Curious Earth chuẩn V23**: Ngôn ngữ sắc gọn, giàu hình ảnh vật lý (siết hẹp, đối chiếu tỷ lệ, mở nút thắt), tò mò khoa học, không sáo rỗng."
    )
    focus_block = (
        f"\n\nDữ kiện / góc nhìn bắt buộc cần lồng ghép chính xác:\n- {safe_focus}"
        if safe_focus else ""
    )

    system_prompt = (
        f"""Bạn là Đạo diễn & Biên kịch video phân tích dữ liệu theo chuẩn kênh **{style_title}**.
Hãy xuất DUY NHẤT 1 khối ```markdown hợp chuẩn 100% cho bộ biên dịch tự động VEBAY Studio (`--preset {canonical_style}`). KHÔNG viết lời mở đầu/kết thúc, KHÔNG bọc `**bold**` hay dấu `- ` trước tên trường!

### 1. NGỮ PHÁP ĐỒ HỌA {'VEBAY SIGNATURE FUSION V23.6.1' if is_vebay_signature else '@editornhieuchuyen'} (TÍCH HỢP SẴN TRONG ENGINE)
- **Chỉ 1 loại bản đồ vệ tinh duy nhất (`SINGLE_CANONICAL_MAP_LOCK = true`)**: Toàn video dùng chung 1 bản đồ vệ tinh điện ảnh duy nhất (tự bật Địa cầu 3D có khí quyển khi `zoom < 5.8`, vệ tinh 3D nghiêng sắc nét khi `zoom >= 5.8`); **CẤM** dùng tag đổi màu bản đồ (`map_style` / `map_style_morph`).
- **0 nhân vật người / stickman**: Cấm tuyệt đối mọi model/icon/avatar con người; chỉ dùng 36 model phi nhân (`may_bay`, `xe_tang`, `tiem_kich_su30`, `tau_ngam`, `uav`, `ten_lua`, `xe_khach`...), 100 icon vẽ nét, 18 nhóm ghim/radar, Split-Flap Counter (`#0B1220` / `#F59E0B`) và ảnh báo chí thật giữ nguyên trong Editorial Glass Card (Ken Burns `1.00 -> 1.06`, cấm GrabCut, cấm chữ nguồn `NASA:`/`USGS:`/`Nguồn:`).
- **Chủ quyền & Safe-Zone 9:16**: Safe-Zone chữ/card `x: 8%–84%`, `y: 20%–68%`; tối đa `1` thẻ số/ảnh + `2` vật thể 3D/shot. Shot toàn cảnh Việt Nam / Biển Đông bắt buộc khoanh vùng & gắn nhãn `Quần đảo Hoàng Sa (Việt Nam)` và `Quần đảo Trường Sa (Việt Nam)` khóa tâm vòng khoanh (`<= 2.0 px`).
- **Zero karaoke subtitles**: Toàn bộ chữ trên hình là đồ họa biên tập sạch (không scramble ký tự rác), dùng Thanh 4 Bước (`BỐI CẢNH → NGUYÊN NHÂN → CƠ CHẾ → KẾT QUẢ`).
- **Đính kèm file JSON cho ChatBot**: Người dùng có thể tải `rules.md` + `vebay_v23_6_chatbot_asset_catalog.json` (hoặc copy nhanh từ Studio).
- **Nếu muốn gắn ảnh báo chí/Wikimedia cụ thể vào shot**: Thêm tùy chọn dòng `ASSET URL: https://...`, `ASSET LICENSE: ...`, `ASSET CREDIT: Ảnh: ...` ngay sau `POPUP:`; nếu không ghi, engine tự crawl ảnh hợp lệ theo thực thể trong `HÌNH ẢNH:`.

### 2. BẢN ĐỒ NHỊP DỰNG & TIMECODE BẮT BUỘC ({shot_count} SHOT · {blueprint[-1]['window'].split('–')[1]}):
{blueprint_lines}

### 3. MẪU CẤU TRÚC SHOT CHUẨN
```markdown
EPISODE_ID: {ep_id}
FORMAT: {aspect}
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — {first_shot['window']}
VOICE: Câu mở đầu đặt nghịch lý có số liệu cụ thể (~{first_shot['words_target']} từ, kết thúc bằng `?` hoặc `!`).
HÌNH ẢNH: Nêu rõ thực thể/địa danh thật (tiếng Anh/Việt chuẩn) hoặc mô tả lưới biểu tượng / thẻ ảnh / bản đồ EOX-OSM để auto-compiler dựng đúng canvas @editornhieuchuyen.
POPUP: 2–5 TỪ IN HOA
SFX: {first_shot['sfx']}
MOTION RULE: {first_shot['motion_rule']}
CAMERA RULE: {first_shot['camera_rule']}
SCENE TYPE: map_studio_stage
```

### 4. LUẬT CHẶT CHỐNG LỖI PARSER & ÂM THANH
- Giữ `VOICE:` nhịp `3.0–3.5 từ/giây`, có câu hỏi `?` và cảm thán `!` để Giọng chính chủ (Phất Bậy) nhấn tự nhiên.
- Chỉ dùng SFX thật trong danh sách: {', '.join(item['id'] for item in sfx_items)}.
- `POPUP:` ngắn `<= 28` ký tự, khớp 100% số liệu trong `VOICE:`. SHOT cuối chốt bằng con số payoff rõ ràng."""
        if is_nc_unified
        else f"""Bạn là Đạo diễn & Biên kịch video bản đồ 3D theo chuẩn độc quyền **{style_title}** ({VEBAY_SIGNATURE_PACING['note']}) — phiên bản **VEBAY V23 Quality-Hardened**.
Hãy xuất DUY NHẤT 1 khối ```markdown hợp chuẩn 100% cho bộ biên dịch tự động VEBAY Studio. KHÔNG viết lời mở đầu, KHÔNG viết lời kết, KHÔNG bọc `**bold**` hay dấu `- ` trước tên trường!

### 1. NHỊP SÓNG 4 PHA TỐI ƯU (VƯỢT @VaryKhamPha · @MapMath · @GeoGlobeTales)
- {VEBAY_SIGNATURE_PACING['pillars'][0]}
- {VEBAY_SIGNATURE_PACING['pillars'][1]}
- {VEBAY_SIGNATURE_PACING['pillars'][2]}
- {VEBAY_SIGNATURE_PACING['pillars'][3]}

### 2. BẢN ĐỒ NHỊP DỰNG & TIMECODE BẮT BUỘC CHO VIDEO NÀY ({shot_count} SHOT · {blueprint[-1]['window'].split('–')[1]}):
{blueprint_lines}

### 3. MẪU CẤU TRÚC TỪNG SHOT (KHÔNG SAI 1 DẤU CÁCH)
```markdown
EPISODE_ID: {ep_id}
FORMAT: {aspect}
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — {first_shot['window']}
VOICE: Câu hỏi hoặc nghịch lý trực diện dài đúng ~{first_shot['words_target']} từ cho Giọng chính chủ (Phất Bậy) (~3.2 từ/giây).
HÌNH ẢNH: Mô tả hành động thị giác cụ thể trên bản đồ 3D Cesium. Ghi rõ tên quốc gia chuẩn (vd: "hiển thị lãnh thổ Việt Nam, gắn huy hiệu cờ tròn Việt Nam").
POPUP: 2–4 TỪ CÔ ĐỌNG
SFX: {first_shot['sfx']}
MOTION RULE: {first_shot['motion_rule']}
CAMERA RULE: {first_shot['camera_rule']}
SCENE TYPE: map_studio_stage
```

### 4. LUẬT VÀNG V23 CHỐNG LỖI PARSER, SAFE-ZONE & EDITORIAL QA
1. **Khóa đúng timeline & nhịp Giọng chính chủ (Phất Bậy)**: SHOT 01 bắt đầu `00:00` (`4–5s`), mọi SHOT nối liền không hở, không giây lẻ `.5`. Lời đọc `VOICE:` giữ đúng `~3.0–3.5 từ/giây` (tối đa `3.8 từ/giây` để TTS không bị lẹm). Không lặp cùng 1 `CAMERA RULE` 3 shot liên tiếp.
2. **Định dạng nhãn sạch**: Tên trường ở đầu dòng (`VOICE:`, `HÌNH ẢNH:`, `POPUP:`, `SFX:`, `MOTION RULE:`, `CAMERA RULE:`, `SCENE TYPE:`). Cấm `**VOICE:**`, cấm `- VOICE:`.
3. **Chuẩn V23 Safe-Zone & Số liệu nhất quán**:
   - `POPUP:` chỉ dài **2–5 từ** (`<= 28 ký tự`) để luôn nằm gọn trong vùng an toàn Shorts {aspect}, không bị cắt chữ.
   - **Mỗi SHOT chỉ nhấn tối đa 1 con số chủ đạo**; con số trong `POPUP:` và `HÌNH ẢNH:` phải **khớp 100%** với `VOICE:` (tuyệt đối không để lời đọc `193 km` mà hình ghi `189 km`).
   - **Động từ thị giác & Payoff**: Mỗi `HÌNH ẢNH:` phải có hành động rõ (phóng cận nút thắt, đối chiếu quy mô, mở vùng sáng, tàu lướt qua eo hẹp) — cấm mô tả bản đồ đứng yên; SHOT cuối bắt buộc giải đáp trọn vẹn câu hỏi/hệ quả đã mở ở SHOT 01.
4. **Bắt buộc tên SFX thật (chỉ chọn 1–2 cue/shot trong {counts['sfx']} ID sau hoặc `none`)**:
{sfx_lines}
   -> TUYỆT ĐỐI KHÔNG tự chế tên SFX ngoài danh sách (cấm `whoosh_transition`, `boom_impact`).
5. **MOTION RULE & CAMERA RULE hợp chuẩn SCRIPT.MD**:
   - Luôn chạy mượt 100% không cần `map_data.json`: `{', '.join(PURE_SAFE_MOTION_RULES)}`
   - Tự bật bản đồ Natural Earth 10m + quốc kỳ MIT: `{', '.join(COUNTRY_LAYER_MOTION_RULES)}` (khi trong `HÌNH ẢNH:` hoặc `VOICE:` có tên quốc gia thật).
   - CẤM `route_draw`, `shipping_flow`, `army_movement`, `control_zone_reveal` trừ khi project đã có `map_data.json` riêng.
   - `CAMERA RULE` hợp chuẩn: `{', '.join(SAFE_CAMERA_RULES)}`.{three_d_note}
6. **Quy tắc Quốc kỳ & Tuyến nối tự động**:
   - Chỉ cần viết `"hiển thị lãnh thổ <Tên Nước>, gắn huy hiệu cờ tròn <Tên Nước>"` trong `HÌNH ẢNH:`, engine tự khớp {counts['flags']} quốc kỳ & Natural Earth 10m.
   - **MỖI SHOT CHỈ MỞ TỐI ĐA 1 QUỐC GIA MỚI** (cấm gộp `"hiển thị lãnh thổ Nhật Bản và Hàn Quốc"` trong cùng 1 SHOT).
   - Muốn vẽ tuyến nối A -> B: mở Nước A ở SHOT N, sang SHOT N+1 mở Nước B kèm từ nối (`nối / từ A đến B / eo biển / tuyến hàng hải / hành lang`).
7. **Kho ngữ nghĩa & Bản quyền ảnh**:
   - Không tự bịa link `https://...` trong `HÌNH ẢNH:`. Nếu chèn ảnh thật phải thêm `ASSET LICENSE: ...`.
   - Kho media semantic tự khớp: `{intent_list}`.{custom_section}{tone_rule}
9. **KHÓA CẶP NGỮ ĐIỆU CẢM XÚC (`?` / `!`) ↔ CAMERA ZOOM RA/VÀO & SFX (chi tiết đầy đủ trong `rules.md`)**:
   - Viết `VOICE:` có dấu `?` ở Hook / câu hỏi nghi vấn và dấu `!` ở tiết lộ / cảnh báo / quy mô lớn; tránh tuyệt đối 4+ SHOT liên tiếp toàn dấu `.` phẳng lì.
   - **Đặt câu hỏi / Mở toàn cảnh (`?`)**: ghép `CAMERA RULE: wide_establish` hoặc `pull_back_context` + `MOTION RULE: reveal, fly_to, border_trace, kinetic_headline` + `SFX: soft_swoosh, breath_swell` hoặc `whoosh, tiny_chime`.
   - **Nhấn cảnh báo / Tiết lộ sốc (`!` / `?!`)**: ghép `CAMERA RULE: slow_push_in` hoặc `smooth_fly_to` (zoom vào điểm nóng) + `MOTION RULE: push_in, highlight, data_callout` + `SFX: riser, hit` hoặc `riser, soft_pop`.
   - **Lật ngửa quy mô / Hậu quả (`!`)**: ghép `CAMERA RULE: pull_back_context` (zoom ra toàn cảnh) + `MOTION RULE: zoom_out, fly_to, border_trace` + `SFX: whoosh, bass_drop` hoặc `whoosh, marimba_accent`.
   - Người dùng có thể sao chép hoặc tải `rules.md` + `vebay_v23_6_chatbot_asset_catalog.json` trực tiếp trên Studio để gắn vào ChatGPT Project Instructions / Custom GPT.
10. **KHÓA CHUẨN VEBAY V23.6.1 (1 BẢN ĐỒ VỆ TINH DUY NHẤT · 0 NGƯỜI/STICKMAN · SPLIT-FLAP)**:
   - Chỉ dùng **đúng 1 loại bản đồ vệ tinh duy nhất** (`satellite_canonical`; cấm đổi màu bản đồ). **0 nhân vật người/stickman**. Thẻ số liệu mặc định dùng **Split-Flap Counter** (`#0B1220` / `#F59E0B`). Luôn khoanh vùng rõ **Quần đảo Hoàng Sa (Việt Nam)** & **Quần đảo Trường Sa (Việt Nam)** khi hiển thị toàn cảnh Việt Nam / Biển Đông."""
    )

    user_prompt = (
        f"Viết kịch bản hoàn chỉnh đúng {shot_count} SHOT khớp từng timecode trong Mục 2 "
        f"(format {aspect}, {'chuẩn đồ họa hợp nhất VEBAY Signature (3D NASA Globe + Vệ tinh + @editornhieuchuyen)' if is_vebay_signature else ('chuẩn đồ họa @editornhieuchuyen · ảnh crawl + bản đồ EOX/OSM' if is_editor_nhieuchuyen else 'nhịp dựng VEBAY Signature Master V23')}) cho chủ đề:\n"
        f"\"{safe_topic}\"{focus_block}\n\n"
        f"Nhắc lại: chỉ xuất DUY NHẤT 1 code block ```markdown bắt đầu bằng `EPISODE_ID: {ep_id}`, "
        f"dùng đúng `?` / `!` ở `VOICE:` khóa cặp `CAMERA RULE` + `SFX` thật theo từng pha, "
        f"giữ `POPUP` 2–5 từ khớp số liệu với `VOICE` và chốt Payoff rõ ở SHOT cuối."
    )
    final_v64 = style_key in {"vebay_signature", "vebay_master"}
    if final_v64:
        mapeffect_summary["owner_voice_label"] = "Fenrir vi-VN"
        if not 90 <= duration_sec <= 150:
            raise ValueError("VEBAY V6.4 final requires 90–150 seconds")
        contract = Path(__file__).resolve().parents[1] / "docs" / "PHAT_BAY_V6_4.md"
        system_prompt = contract.read_text(encoding="utf-8") + (
            "\n\nĐịnh dạng nhập Studio: trả về một khối Markdown với EPISODE_ID, FORMAT, FPS, "
            "SCENE_TYPE: map_studio_stage. Mỗi ## SHOT NN — mm:ss–mm:ss có VOICE:, HÌNH ẢNH: "
            "(ghi cả zoom và động cơ camera), POPUP:, SFX:, MOTION RULE:, CAMERA RULE:, "
            "SCENE TYPE: map_studio_stage. Viết tên trường sát lề trái, không gạch đầu dòng. "
            "Chỉ dùng ID SFX đã cho, ngăn cách bằng dấu phẩy. Timecode dự kiến sẽ khóa lại sau khi đo WAV. "
            "Sau EPISODE_ID ghi VEBAY_RULES: 6.4. Mỗi shot thêm hai dòng telemetry, thay giá trị mẫu "
            "bằng tọa độ WGS84 có nguồn, mã ISO3 và zoom thật: "
            "'- **Địa điểm:** Tên (`country_iso: ISO3`) | `lat: LAT`, `lon: LON`' và "
            "'- **Camera & Transition:** `zoom: START -> END`'. POPUP chỉ ghi chữ hiện trên hình. "
            "Ghi chỉ dẫn đồng bộ, safe-zone, Ken Burns và tên file ở phần HÌNH ẢNH. "
            "Giữ VOICE và POPUP chỉ chứa nội dung cho khán giả. Cuối khối ghi ## FACT CHECK + SOURCES."
        )
        user_prompt = (f"EPISODE_ID: {ep_id}\nFORMAT: {aspect}\nFPS: 60\n"
                       f"Final mục tiêu {duration_sec} giây. Tổng VOICE khoảng {round(duration_sec*3.2)} từ tiếng Việt "
                       f"(đếm các từ cách nhau bằng khoảng trắng). Chủ đề: {safe_topic}\n{safe_focus}\n"
                       f"MOTION RULE hợp lệ: {', '.join(PURE_SAFE_MOTION_RULES)}. "
                       f"CAMERA RULE hợp lệ: {', '.join(SAFE_CAMERA_RULES)}. "
                       f"SFX có sẵn: {', '.join(item['id'] for item in sfx_items)}.")
        style_title = "Phất Bậy V6.4 · Esri World Imagery · Fenrir vi-VN"
    combined_prompt = system_prompt + "\n\n---\n\n" + user_prompt
    estimated_tokens = max(1, round(len(combined_prompt) / 3.6))

    research_note = (
        f"KHÔNG nên ném thô toàn bộ {counts['warehouse_total']:,} file media_warehouse + "
        f"{counts['flags']} file cờ + {counts['vehicles']} model (~45.000 token) vào ChatGPT. "
        f"Prompt V23 này (~{estimated_tokens:,} token) khóa sẵn Nhịp Sóng 4 Pha, chuẩn Safe-Zone/Payoff QA V23, "
        f"{counts['sfx']} SFX thật & {counts['flags']} quốc kỳ tự động."
    )

    return {
        "project_id": ep_id,
        "aspect": aspect,
        "style": canonical_style,
        "tone_mode": effective_tone,
        "duration_sec": duration_sec,
        "topic": safe_topic,
        "focus_notes": safe_focus,
        "estimated_tokens": estimated_tokens,
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "combined_prompt": combined_prompt,
        "research_note": ("Phất Bậy V6.4 · Final 90–150 giây · Esri World_Imagery · Fenrir vi-VN"
                          if final_v64 else research_note),
        "topic_presets": [dict(item) for item in PROMPT_TOPIC_PRESETS],
        "pacing_synthesis": {
            "title": style_title,
            "pillars": VEBAY_SIGNATURE_PACING["pillars"],
        },
        "pacing_blueprint": blueprint,
        "cheat_sheet": {
            "sfx_ids": [item["id"] for item in sfx_items],
            "sfx_groups": sfx_groups,
            "safe_motion_rules": list(SAFE_SCRIPT_MOTION_RULES),
            "map_data_motion_rules": sorted(MAP_DATA_ONLY_MOTION_RULES),
            "camera_rules": list(SAFE_CAMERA_RULES),
            "warehouse_intents": [{"id": k, "desc": v} for k, v in WAREHOUSE_INTENTS],
            "three_d_assets": three_d_assets,
            "mapeffect_summary": mapeffect_summary,
            "project_assets": custom_assets,
            "counts": counts,
        },
    }
