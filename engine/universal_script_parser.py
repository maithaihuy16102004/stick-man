"""Compile a structured episode Markdown script into a checked timeline."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .delivery_policy import DELIVERY_FPS, fps_override_reason
from .quality_profiles import resolve_quality_profile
from .scene_type_registry import resolve_scene_type


SHOT = re.compile(r"^(?:#{1,4}\s*|[-*+]\s+(?=[`*]*SHOT[_ ]*\d))[`*]*SHOT[_ ]*0*(\d+)[`*]*\s*(?:[—–:|(-]+\s*|`+\s*)?(.*)$", re.I)
FIELD = re.compile(
    r"^(?:[-*+]\s+)?(?:\*\*)?\s*("
    r"VOICE|VO(?:\s*\([^)]*\))?"
    r"|HÌNH[ _]ẢNH|HINH[ _]ANH"
    r"|ĐỊA[ _]ĐIỂM(?:\s*&\s*TỌA[ _]ĐỘ)?|DIA[ _]DIEM(?:\s*&\s*TOA[ _]DO)?"
    r"|CAMERA(?:\s*&\s*(?:MAP|ZOOM|TRANSITION|PROJECTION))?"
    r"|REF[ _]GIỌNG(?:\s*/\s*INSTRUCT)?|REF[ _]GIONG(?:\s*/\s*INSTRUCT)?"
    r"|MAPEFFECT\s*PRO\s*MAX[^:*\n]*|ASSET\s*THẬT[^:*\n]*|ASSET\s*THAT[^:*\n]*|ASSET\s*TỐI\s*ƯU[^:*\n]*|ASSET\s*TOI\s*UU[^:*\n]*|NHỊP\s*BEAT[^:*\n]*|NHIP\s*BEAT[^:*\n]*|LỚP\s*PHỦ[^:*\n]*|LOP\s*PHU[^:*\n]*|ẢNH\s*INSET[^:*\n]*|ANH\s*INSET[^:*\n]*"
    r"|CHỦ[ _]QUYỀN|CHU[ _]QUYEN"
    r"|OVERLAY[ _]ĐỘNG|OVERLAY[ _]DONG"
    r"|ĐẠO[ _]DIỄN[ _]HÌNH[ _]ẢNH[^:*\n]*|DAO[ _]DIEN[ _]HINH[ _]ANH[^:*\n]*"
    r"|TACTICAL(?:\s+JSON|\s+OVERLAYS)?"
    r"|THẺ[ _]COUNT[- _]?UP|THE[ _]COUNT[- _]?UP"
    r"|THẺ[ _]ẢNH[ _]INSET(?:\s*\([^)]*\))?|THE[ _]ANH[ _]INSET(?:\s*\([^)]*\))?"
    r"|TITLE(?:\s+HOOK|\s*\([^)]*\))?|DÒNG[ _]*[12]|DONG[ _]*[12]|LINE[ _]*[12]|POPUP|SFX|MOTION[ _]RULE|CAMERA[ _]RULE|ZOOM|SCENE[ _]TYPE|CHARACTERS|STICKMAN"
    r"|ASSET[ _]URL|IMAGE[ _]URL|PHOTO[ _]URL|ASSET[ _]LICENSE|IMAGE[ _]LICENSE|PHOTO[ _]LICENSE"
    r"|ASSET[ _]CREDIT|IMAGE[ _]CREDIT|PHOTO[ _]CREDIT|ASSET[ _]CAPTION|IMAGE[ _]CAPTION"
    r"|MAP[ _]STYLE|KIỂU[ _]BẢN[ _]ĐỒ|KIEU[ _]BAN[ _]DO|MAP[ _]MORPH|CHUYỂN[ _]MÀU[ _]BẢN[ _]ĐỒ"
    r"|ZONING|KHOANH[ _]VÙNG|KHOANH[ _]VUNG|PIN[ _]PRESET|GHIM|RADAR[ _]COVERAGE"
    r"|FLAG[ _]MODE|CỜ[ _]QUỐC[ _]GIA|MOVING[ _]3D|ĐỐI[ _]TƯỢNG[ _]3D|DOI[ _]TUONG[ _]3D|OBJECT[ _]3D"
    r"|REAL[ _]ROUTE|TUYẾN[ _]ĐƯỜNG|TUYEN[ _]DUONG|WEATHER|THỜI[ _]TIẾT|THOI[ _]TIET"
    r"|INTRO[ _]PRESET|INTRO|TEXT[ _]FX|HIỆU[ _]ỨNG[ _]CHỮ|HIEU[ _]UNG[ _]CHU|ÂM[ _]THANH(?:\s*\([^)]*\))?|AM[ _]THANH(?:\s*\([^)]*\))?|SOUND[ _]FX|MAPEFFECT(?:\s+JSON)?"
    r")\s*:?\s*(?:\*\*)?\s*:?\s*(.*)$",
    re.I,
)
CLOCK = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")
DEC_SECONDS_CLOCK = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*s\b", re.I)
FORMAT = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
_ZOOM_TAG_RE = re.compile(r"\[\s*ZOOM\s*:\s*([^\]]+)\]", re.I)
_ISO2_TO_ISO3_SCRIPT = {
    "VN": "VNM", "SG": "SGP", "TH": "THA", "KH": "KHM", "LA": "LAO",
    "MY": "MYS", "ID": "IDN", "PH": "PHL", "CN": "CHN", "TW": "TWN",
    "JP": "JPN", "KR": "KOR", "KP": "PRK", "AU": "AUS", "US": "USA",
    "RU": "RUS", "CH": "CHE", "NZ": "NZL", "IS": "ISL", "GB": "GBR",
    "UK": "GBR", "FR": "FRA", "DE": "DEU", "IT": "ITA", "ES": "ESP",
    "BE": "BEL", "DK": "DNK", "NL": "NLD", "NO": "NOR", "SE": "SWE",
    "FI": "FIN", "PL": "POL", "OM": "OMN", "EG": "EGY", "IN": "IND",
    "BR": "BRA", "CA": "CAN", "UA": "UKR", "IL": "ISR", "IR": "IRN",
    "TR": "TUR", "SA": "SAU", "AE": "ARE", "QA": "QAT", "CZ": "CZE",
    "LY": "LBY", "SY": "SYR", "IQ": "IRQ", "YE": "YEM", "GR": "GRC",
    "DZ": "DZA", "TN": "TUN", "MA": "MAR", "SD": "SDN", "ET": "ETH",
    "TD": "TCD", "NE": "NER", "ML": "MLI", "PA": "PAN", "ZA": "ZAF",
    "PE": "PER", "PT": "PRT", "AT": "AUT", "RO": "ROU", "BG": "BGR",
    "HU": "HUN", "LT": "LTU", "LV": "LVA", "EE": "EST", "BY": "BLR",
    "SK": "SVK", "PK": "PAK", "AF": "AFG", "BD": "BGD", "NP": "NPL",
    "LK": "LKA", "GI": "GIB", "SH": "SHN", "BO": "BOL", "EC": "ECU",
}


def _clean_script_url(raw_url: str) -> str:
    clean = str(raw_url or "").strip().rstrip(".,;)").replace(r"\_", "_").replace(r"\*", "*")
    m_gs = re.match(r"^https?://(?:www\.)?google\.com/search\?[^#]*\bq=(https?://.+)$", clean, re.I)
    if m_gs:
        import urllib.parse as _up
        clean = _up.unquote(m_gs.group(1)).split("&", 1)[0].replace(r"\_", "_")
    return clean


def _extract_zoom_directive(
    source: dict,
    visual: str,
    voice: str,
) -> tuple[str, float | None, str, str]:
    """Parse explicit [ZOOM: <TIER> | <LOCATION>] or ZOOM: directives without fabricating facts."""
    explicit_field = str(source.get("ZOOM", "") or "").strip()
    candidates = [explicit_field] if explicit_field else []
    for txt in (visual, voice, str(source.get("CAMERA RULE", "") or "")):
        candidates.extend(m.group(1).strip() for m in _ZOOM_TAG_RE.finditer(txt))
    joined = " ".join(c for c in candidates if c).strip()
    if not joined:
        return "", None, "", ""
    loc_parts = [c.split("|", 1)[1].strip() for c in candidates if "|" in c]
    zoom_location = " | ".join(lp for lp in loc_parts if lp)
    cleaned_parts = [re.split(r"→|->", c.split("|", 1)[0].strip())[-1].strip() for c in candidates if c]
    tier_raw = " ".join(p for p in cleaned_parts if p)
    low = tier_raw.casefold()
    explicit_z: float | None = None
    z_m = re.search(r"\bz\s*(\d{1,2}(?:\.\d+)?)\b", low)
    if z_m:
        explicit_z = max(2.0, min(17.0, float(z_m.group(1))))
    if any(tok in low for tok in ("địa cầu", "dia cau", "globe", "hành tinh", "bán cầu")):
        z_val = max(1.8, min(4.2, explicit_z)) if explicit_z is not None else 3.4
        return "globe", round(z_val, 2), "", zoom_location
    if any(
        tok in low
        for tok in (
            "sát công trình", "sat cong trinh", "cận công trình", "can cong trinh",
            "sát địa điểm", "sat dia diem", "siêu cận", "sieu can", "facility",
            "close_site", "runway", "đường băng", "thân đập", "bến cảng",
        )
    ):
        z_val = max(13.5, min(16.5, explicit_z)) if explicit_z is not None else 15.0
        return "facility_closeup", round(z_val, 2), "esri_world", zoom_location
    if any(tok in low for tok in ("cấp đô thị", "cap do thi", "đô thị", "do thi", "urban", "city")):
        z_val = max(9.5, min(12.5, explicit_z)) if explicit_z is not None else 11.4
        return "urban", round(z_val, 2), "esri_world", zoom_location
    if any(tok in low for tok in ("cấp khu vực", "cap khu vuc", "khu vực", "khu vuc", "regional", "toàn cảnh", "toan canh", "overview", "macro", "khái quát")):
        z_val = max(4.5, min(7.5, explicit_z)) if explicit_z is not None else 6.0
        return "regional", round(z_val, 2), "eox_s2", zoom_location
    if any(tok in low for tok in ("cận cảnh", "can canh", "close", "site", "chi tiết", "chi tiet")):
        z_val = max(13.5, min(16.5, explicit_z)) if explicit_z is not None else 14.4
        return "facility_closeup", round(z_val, 2), "esri_world", zoom_location
    if explicit_z is not None and explicit_z >= 13.5:
        return "facility_closeup", round(min(16.5, explicit_z), 2), "esri_world", zoom_location
    return "", explicit_z, ("esri_world" if (explicit_z or 0.0) >= 12.0 else ""), zoom_location


def _map_transition(index: int, source: dict, fps: int) -> dict | None:
    """Choose a restrained map-to-map edit; episode text stays data, not code."""
    if index == 0:
        return None
    motion = str(source.get("MOTION RULE", "")).casefold()
    camera = str(source.get("CAMERA RULE", "")).casefold()
    if "zoom_out" in motion or "wide_reveal" in camera:
        kind, seconds, audio_cut = "speed_ramp", .24, "j_cut"
    elif any(token in motion for token in ("flash", "event_pulse", "warning_pulse")):
        kind, seconds, audio_cut = "whip_pan", .18, "j_cut"
    else:
        kind, seconds, audio_cut = "match_cut", .20, "l_cut"
    return {
        "kind": kind,
        "duration_frames": max(2, round(seconds * fps)),
        "audio_cut": audio_cut,
        "j_cut_sec": .16 if audio_cut == "j_cut" else 0.0,
        "direction": "right" if index % 2 else "left",
        "strength": .12,
        "source": "automatic_map_editorial_v1",
    }


def _motion_events(rule: str, start_world: list[float], scene: dict,
                   direction: float = 1.0) -> tuple[list[dict], list[float], float]:
    """Compile semantic motion words into reusable acting beats and blocking."""
    tokens = [re.sub(r"[^a-z0-9_]+", "_", item.strip().lower()).strip("_")
              for item in rule.split(",") if item.strip()]
    if not tokens:
        tokens = ["idle"]
    aliases = {
        "idle_breathing": "idle", "notice": "look", "acceleration": "run",
        "missed_contact": "reach", "bounce": "surprise", "awkward_reaction": "react",
        "head_turn": "look", "weight_shift": "weight_shift", "anticipate_run": "anticipate_run",
        "sudden_stop": "sudden_stop", "impact": "impact", "recoil": "recoil",
        "lose_balance": "lose_balance", "pivot": "pivot",
    }
    position = [float(v) for v in start_world]
    events: list[dict] = []
    props = scene.get("props", []) if isinstance(scene.get("props"), list) else []
    target = next((str(p.get("id")) for p in props if p.get("id")), None)
    moving = {"walk": .75, "run": 1.45}
    for index, token in enumerate(tokens):
        action = aliases.get(token, token)
        at = index / max(1, len(tokens) - 1)
        event = {"at": round(at, 4), "action": action,
                 "facing": "right" if direction >= 0 else "left", "world": position.copy()}
        if target and action in {"look", "reach", "point", "surprise", "impact"}:
            event["target"] = target
            if action == "reach":
                event["interaction"] = "reach"
        events.append(event)
        if action == "pivot":
            direction *= -1
            event["facing"] = "right" if direction >= 0 else "left"
        distance = moving.get(action, 0.0)
        position[1] += direction * distance
    # Hold the ending world position so the next shot begins without a jump.
    if events:
        events[-1]["world"] = position.copy()
    return events, position, direction


def _camera_plan(rule: str, actions: dict[str, list[dict]], scene: dict) -> dict:
    """Legacy camera metadata compiler; map framing is owned by Gemini plan."""
    actor_events = next((events for events in actions.values() if events), [])
    start = list(actor_events[0].get("world", [0, 0, 0])) if actor_events else [0, 0, 0]
    end = list(actor_events[-1].get("world", start)) if actor_events else start
    key = re.sub(r"[^a-z0-9_]+", "_", rule.lower()).strip("_")
    if "side_tracking" in key:
        return {"projection": "PERSP", "position": [4.0, start[1] - .4, 2.5],
                "target": [start[0], start[1], 1.15], "end_position": [4.0, end[1] - .4, 2.5],
                "end_target": [end[0], end[1], 1.15], "lens": 48}
    if "three_quarter" in key or "dolly_tracking" in key:
        return {"projection": "PERSP", "position": [3.2, start[1] - 5.4, 3.0],
                "target": [start[0], start[1], 1.15], "end_position": [3.2, end[1] - 4.8, 2.7],
                "end_target": [end[0], end[1], 1.05], "lens": 38, "dolly": .06}
    if "low_angle" in key or "impact_close" in key:
        return {"projection": "PERSP", "position": [2.8, start[1] - 4.2, .72],
                "target": [start[0], start[1], .88], "end_position": [2.4, end[1] - 3.7, .9],
                "end_target": [end[0], end[1], .94], "lens": 44, "end_lens": 50}
    if "reaction" in key or "medium" in key:
        return {"projection": "PERSP", "position": [3.0, start[1] - 5.0, 2.15],
                "target": [start[0], start[1], 1.25], "end_position": [3.4, end[1] - 5.2, 2.25],
                "end_target": [end[0], end[1], 1.25], "lens": 50, "orbit_degrees": 4}
    base = scene.get("camera", {})
    return {**base, "orbit_degrees": float(base.get("orbit_degrees", 3))}


def normalize_script_markdown(text: str) -> str:
    """Repair common escaped-Markdown pasted by chat tools."""
    # Research documents often contain the actual SCRIPT.MD in a fenced
    # block. Parse that block alone so the following research/QC prose cannot
    # become a continuation of the final SHOT field.
    fenced = re.findall(r"^```(?:markdown|md)?\s*\n(.*?)^```\s*$", text,
                        flags=re.I | re.M | re.S)
    scripts = [block for block in fenced
               if re.search(r"^EPISODE_ID\s*:", block, re.M | re.I)
               and re.search(r"^#{0,3}\s*SHOT\s*0*1\b", block, re.M | re.I)]
    if len(scripts) == 1:
        text = scripts[0]
    elif len(scripts) > 1:
        raise ValueError("Multiple SCRIPT.MD blocks found; import one episode script")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    nonempty = [line for line in lines if line.strip()]
    escaped = sum(line.rstrip().endswith("\\") for line in nonempty)
    pasted_with_escapes = escaped >= max(3, len(nonempty) // 2)
    repaired = []
    for line in lines:
        if line.lstrip().startswith("\\##"):
            prefix = line[:len(line) - len(line.lstrip())]
            line = prefix + line.lstrip()[1:]
        if pasted_with_escapes and line.rstrip().endswith("\\"):
            line = line.rstrip()[:-1]
        repaired.append(line)
    return "\n".join(repaired).strip() + "\n"


def _seconds(value: str) -> float:
    match = CLOCK.fullmatch(value.strip())
    if match:
        first, second, third = match.groups()
        return float(int(first) * 60 + int(second) if third is None else int(first) * 3600 + int(second) * 60 + int(third))
    dec_m = DEC_SECONDS_CLOCK.fullmatch(value.strip())
    if dec_m:
        return float(dec_m.group(1))
    raise ValueError(f"invalid timecode: {value}")


def _strip_md_inline(text: str) -> str:
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", str(text or ""))
    cleaned = cleaned.replace("`", "")
    return " ".join(cleaned.split()).strip()


def _parse_v23_4_vo(key_raw: str, val_raw: str) -> tuple[str, dict[str, Any]]:
    voice_txt = _strip_md_inline(val_raw).strip('"').strip()
    vo_meta: dict[str, Any] = {}
    mood_probe = f"{key_raw} {voice_txt if re.search(r'Nhóm\s*[ABC]\b', key_raw + ' ' + val_raw, re.I) else ''}".casefold()
    if re.search(r"\bfinale\b", mood_probe):
        vo_meta["mood"] = "finale"
    elif re.search(r"nhóm\s*a\b|nhom\s*a\b", mood_probe):
        vo_meta["mood"] = "hook"
    elif re.search(r"nhóm\s*b\b|nhom\s*b\b", mood_probe):
        vo_meta["mood"] = "climax"
    elif re.search(r"nhóm\s*c\b|nhom\s*c\b", mood_probe):
        vo_meta["mood"] = "story"
    else:
        m_mood = re.search(r"\b(hook|climax|story|finale)\b", key_raw, re.I)
        if m_mood:
            vo_meta["mood"] = m_mood.group(1).lower()
    m_spd = re.search(r"(\d+(?:\.\d+)?)\s*x\b", key_raw, re.I)
    if m_spd:
        vo_meta["speed"] = float(m_spd.group(1))
    m_tmp = re.search(r"\btemp\s*(\d+(?:\.\d+)?)", key_raw, re.I)
    if m_tmp:
        vo_meta["temperature"] = float(m_tmp.group(1))
    m_db = re.search(r"([+-]?\d+(?:\.\d+)?)\s*dB\b", key_raw, re.I)
    if m_db:
        vo_meta["gain_offset_db"] = float(m_db.group(1))
    m_pause = re.search(
        r"ngắt\s*`?(\d+(?:\.\d+)?)\s*s`?\s*trước\s*[`\"']([^`\"']+)[`\"']",
        key_raw,
        re.I,
    )
    if m_pause:
        vo_meta["pause_before_sec"] = float(m_pause.group(1))
        vo_meta["pause_before_phrase"] = m_pause.group(2).strip().strip('"').strip()
    return voice_txt, vo_meta


_FEATURE_TYPE_ALIASES: dict[str, str] = {
    "urban_metro": "urban_area",
    "urban_corridor": "urban_area",
    "urban": "urban_area",
    "urban_area": "urban_area",
    "natural_large_feature": "natural_broad",
    "natural_large": "natural_broad",
    "natural": "natural_broad",
    "natural_broad": "natural_broad",
    "facility": "point_facility",
    "facility_closeup": "point_facility",
    "point_facility": "point_facility",
    "regional": "regional_corridor",
    "regional_corridor": "regional_corridor",
    "maritime": "regional_corridor",
    "globe": "macro_globe",
    "macro_globe": "macro_globe",
}


def _parse_v23_4_location(raw_loc: str) -> dict[str, Any]:
    loc = str(raw_loc or "").replace("`", "").strip()
    info: dict[str, Any] = {}
    z_m = _ZOOM_TAG_RE.search(loc)
    if z_m:
        info["zoom_tag"] = f"[ZOOM: {z_m.group(1).strip()}]"
        raw_tier = z_m.group(1).strip()
        if "→" in raw_tier or "->" in raw_tier:
            info["zoom_tier_target"] = re.split(r"→|->", raw_tier)[-1].strip()
        else:
            info["zoom_tier_target"] = raw_tier
    m_iso = re.search(r"country_iso\s*:\s*([A-Za-z]{2,4})", loc, re.I)
    if m_iso:
        raw_iso = m_iso.group(1).strip().upper()
        info["country_iso"] = _ISO2_TO_ISO3_SCRIPT.get(raw_iso, raw_iso)
    m_ft = re.search(r"feature_type\s*:\s*([A-Za-z0-9_]+)", loc, re.I)
    if m_ft:
        ft_raw = m_ft.group(1).strip().lower()
        info["feature_type"] = _FEATURE_TYPE_ALIASES.get(ft_raw, ft_raw)
    m_split = re.search(
        r"Màn\s*hình\s*chia\s*đôi\s*\*\*([^*]+)\*\*\s*\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)\s*và\s*\*\*([^*]+)\*\*\s*\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)",
        loc,
        re.I,
    )
    if m_split:
        info["split_compare"] = [
            {"label": m_split.group(1).strip(), "lat": float(m_split.group(2)), "lon": float(m_split.group(3))},
            {"label": m_split.group(4).strip(), "lat": float(m_split.group(5)), "lon": float(m_split.group(6))},
        ]
        info["lat"] = float(m_split.group(2))
        info["lon"] = float(m_split.group(3))
    m_from = re.search(
        r"Bay\s+từ\s+([^(|\n]+?)\s*\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)",
        loc,
        re.I,
    )
    if m_from:
        info["from_label"] = _strip_md_inline(m_from.group(1))
        info["from_lat"] = float(m_from.group(2))
        info["from_lon"] = float(m_from.group(3))
    m_lat = re.search(r"\blat\s*:\s*([-+]?\d+(?:\.\d+)?)", loc, re.I)
    m_lon = re.search(r"\blon\s*:\s*([-+]?\d+(?:\.\d+)?)", loc, re.I)
    if m_lat and m_lon:
        info["lat"] = float(m_lat.group(1))
        info["lon"] = float(m_lon.group(1))
    lead = _strip_md_inline(re.split(r"\|", _ZOOM_TAG_RE.sub("", loc))[0])
    lead = re.sub(r"\([^)]*(?:country_iso|lat\s*:|lon\s*:|feature_type\s*:|zoom|hoàng\s*sa|trường\s*sa)[^)]*\)", "", lead, flags=re.I).strip(" ,;-–")
    lead = re.sub(r"\(\s*[-+]?\d+(?:\.\d+)?\s*,\s*[-+]?\d+(?:\.\d+)?\s*\)", "", lead).strip(" ,;-–")
    if re.match(r"^(?:lat|lon|country_iso|feature_type|view|pitch|zoom|camera_m|map_style|transition_in)\s*:", lead, re.I):
        lead = ""
    if m_from and lead:
        lead = re.sub(r"^Bay\s+từ\s+.+?\s+(?:lên|sang|đến|tới)\s+", "", lead, flags=re.I).strip(" ,;-–")
    if lead:
        info["location_label"] = lead
    return info


def _parse_v23_4_camera(raw_cam: str) -> dict[str, Any]:
    txt = str(raw_cam or "").replace("`", "")
    cam: dict[str, Any] = {}
    m_proj = re.search(r"(?:view\s*:\s*)?\b(globe|perspective_3d|top_down|3d|2d)\b", txt, re.I)
    if m_proj:
        p_raw = m_proj.group(1).strip().lower()
        cam["projection"] = {"3d": "perspective_3d", "2d": "top_down"}.get(p_raw, p_raw)
    m_z = re.search(
        r"\bzoom\s*:\s*([-+]?\d+(?:\.\d+)?)(?:\s*(?:->|→)\s*([-+]?\d+(?:\.\d+)?))?(?:\s*(?:->|→)\s*([-+]?\d+(?:\.\d+)?))?",
        txt,
        re.I,
    )
    if m_z:
        z_vals = [float(m_z.group(i)) for i in (1, 2, 3) if m_z.group(i) is not None]
        if len(z_vals) == 3:
            cam["zoom_start"], cam["zoom_mid"], cam["zoom_end"] = z_vals
        elif len(z_vals) == 2:
            cam["zoom_start"], cam["zoom_end"] = z_vals
        elif len(z_vals) == 1:
            cam["zoom_start"] = cam["zoom_end"] = z_vals[0]
    m_cm = re.search(r"(?:camera_mode|camera_motion)\s*:\s*([a-z0-9_]+)", txt, re.I)
    if m_cm:
        cm_raw = m_cm.group(1).strip().lower()
        if cm_raw == "orbital_drift":
            z_ref = float(cam.get("zoom_end", cam.get("zoom_start", 6.5)))
            cam["camera_mode"] = "topdown_tactical_reveal" if z_ref < 9.0 else "aerial_orbit_3d"
        else:
            cm_aliases = {
                "smooth_fly_to": "parabolic_fly_to",
                "slow_push_in": "aerial_orbit_3d",
                "globe_arc_flight": "parabolic_fly_to",
            }
            cam["camera_mode"] = cm_aliases.get(cm_raw, cm_raw)
    else:
        for cm_cand in (
            "globe_spin_dive", "globe_arc_flight", "parabolic_fly_to",
            "aerial_orbit_3d", "corridor_tracking", "topdown_tactical_reveal",
            "orbital_pullout", "orbital_drift",
        ):
            if cm_cand in txt.lower():
                if cm_cand == "orbital_drift":
                    z_ref = float(cam.get("zoom_end", cam.get("zoom_start", 6.5)))
                    cam["camera_mode"] = "topdown_tactical_reveal" if z_ref < 9.0 else "aerial_orbit_3d"
                elif cm_cand == "globe_arc_flight":
                    cam["camera_mode"] = "parabolic_fly_to"
                else:
                    cam["camera_mode"] = cm_cand
                break
    m_tr = re.search(r"transition_in\s*:\s*([a-z0-9_]+)", txt, re.I)
    if m_tr:
        tr_raw = m_tr.group(1).strip().lower()
        tr_aliases = {"smooth_dive": "globe_arc"}
        cam["transition_in"] = tr_aliases.get(tr_raw, tr_raw)
    else:
        m_tr_pos = re.search(
            r"\b(speed_ramp_zoom|whip_pan_blur|beacon_match_cut|split_compare_wipe|smooth_dive|globe_arc|hard_cut)\b",
            txt,
            re.I,
        )
        if m_tr_pos:
            tr_raw = m_tr_pos.group(1).strip().lower()
            cam["transition_in"] = "globe_arc" if tr_raw == "smooth_dive" else tr_raw
        elif re.search(r",\s*none\s*$", txt, re.I):
            cam["transition_in"] = "none"
    m_p = re.search(
        r"\bpitch\s*:\s*([-+]?\d+(?:\.\d+)?)°?(?:\s*(?:->|→)\s*([-+]?\d+(?:\.\d+)?)°?)?",
        txt,
        re.I,
    )
    if m_p:
        p0 = float(m_p.group(1))
        p1 = float(m_p.group(2)) if m_p.group(2) is not None else p0
        cam["pitch_start"], cam["pitch_end"] = p0, p1
        cam["pitch"] = p1 if abs(p1) >= abs(p0) else p0
    m_b = re.search(
        r"\bbearing\s*:\s*([-+]?\d+(?:\.\d+)?)°?(?:\s*(?:->|→)\s*([-+]?\d+(?:\.\d+)?)°?)?",
        txt,
        re.I,
    )
    if m_b:
        b0 = float(m_b.group(1))
        b1 = float(m_b.group(2)) if m_b.group(2) is not None else b0
        cam["bearing_start"], cam["bearing_end"] = b0, b1
    return cam


def _parse_v23_5_count_up(raw_val: str) -> dict[str, Any] | None:
    clean = _strip_md_inline(raw_val)
    if not clean:
        return None
    parts = re.split(r"\s*[·|]\s*Phụ\s*đề\s*:\s*|\bPhụ\s*đề\s*:\s*", clean, maxsplit=1, flags=re.I)
    main_part = parts[0].strip(" ·|-")
    sub_part = parts[1].strip(" ·|-") if len(parts) > 1 else ""
    m_num = re.search(r"^(.*?)\b(\d+(?:[.,]\d+)?)\b(.*)$", main_part)
    if not m_num:
        return None
    prefix = re.sub(r"[^A-Za-zÀ-ỹ0-9+_-]+", " ", m_num.group(1)).strip().upper()
    raw_num = m_num.group(2).strip()
    unit = re.sub(r"^[·|:\s-]+", "", m_num.group(3)).strip().upper()
    decs = 0
    norm = raw_num
    if "," in norm:
        w_p, d_p = norm.split(",", 1)
        decs = min(2, len(d_p))
        norm = w_p.replace(".", "") + "." + d_p
    elif "." in norm:
        w_p, tail = norm.split(".", 1)
        if len(tail) == 3 and tail.isdigit():
            norm = w_p + tail
        else:
            decs = min(2, len(tail))
    try:
        val = float(norm)
    except ValueError:
        return None
    return {
        "prefix": prefix,
        "number": val,
        "decimals": decs,
        "unit": unit,
        "caption": sub_part.upper(),
    }


def _parse_v23_5_inset(raw_val: str) -> dict[str, str] | None:
    clean = _strip_md_inline(raw_val)
    if not clean:
        return None
    m_t = re.search(
        r"Tiêu\s*đề\s*:?\s*([^·|\n]+?)(?=\s*[·|]\s*(?:Caption|Phụ\s*đề)(?:[^:\n]{0,36})?\s*:|$)",
        clean,
        re.I,
    )
    m_c = re.search(r"(?:Caption|Phụ\s*đề)(?:[^:\n]{0,36})?\s*:\s*(.+)$", clean, re.I)
    title = (m_t.group(1) if m_t else clean.split("·", 1)[0]).strip(" ·|-`")
    caption = (m_c.group(1) if m_c else "").strip(" ·|-`").rstrip(".")
    if not title and not caption:
        return None
    return {"card_title": title.upper(), "card_caption": caption}


_RAW_TEXT_FX_MAP: dict[str, str] = {
    "vangkim": "word_pop_gold",
    "gold": "word_pop_gold",
    "kt_vach": "highlight_sweep",
    "kt_go": "typewriter_tactical",
    "maskreveal": "split_reveal",
    "bracket": "hud_decode",
    "counter": "hud_decode",
    "thekinh": "clean_fade_up",
    "haidong": "clean_fade_up",
    "vangkhung": "impact_slam",
    "stamp": "impact_slam",
    "ticker": "hud_decode",
    "extrude3d": "impact_slam",
    "bachkim": "minimal_press",
    "holochrome": "hud_decode",
    "gold_word_pop": "word_pop_gold",
    "editorial_clean": "clean_fade_up",
    "word_pop_gold": "word_pop_gold",
    "highlight_sweep": "highlight_sweep",
    "split_reveal": "split_reveal",
    "hud_decode": "hud_decode",
    "clean_fade_up": "clean_fade_up",
    "impact_slam": "impact_slam",
}
_RAW_MOTION_FX_MAP: dict[str, str] = {
    "sabervao": "light_sweep_sheen",
    "saberra": "light_sweep_sheen",
    "truot": "data_stream_ticks",
    "kinhphan": "digital_scanlines",
    "netdan": "satellite_grid_lock",
    "daibang": "pulse_shockwave",
    "moman": "focus_vignette_breathe",
    "nhieu": "digital_scanlines",
    "sachnoi": "light_sweep_sheen",
    "roi": "pulse_shockwave",
    "cuabong": "digital_scanlines",
    "aoanh": "radar_sweep_hud",
    "phong": "light_sweep_sheen",
    "domino": "data_stream_ticks",
    "phacmau": "satellite_grid_lock",
    "kinhlup": "radar_sweep_hud",
    "mucloang": "focus_vignette_breathe",
    "bat": "pulse_shockwave",
    "xoaynhe": "focus_vignette_breathe",
}

_RAW_DOI_TUONG_KIND_TO_3D: dict[str, str] = {
    "plane": "may_bay",
    "jetsu30": "tiem_kich_su30",
    "jetf15": "tiem_kich_f15",
    "tank": "xe_tang",
    "radar": "radar_quet",
    "car": "xe_con",
    "bus": "xe_khach",
    "scooter": "xe_may",
    "excavator": "may_xuc",
    "wheelloader": "may_xuc",
    "train": "tau_hoa",
    "steamtrain": "tau_hoa",
    "ship": "tau_container",
    "shiptop": "tau_topdown",
    "cruise": "du_thuyen",
    "speedboat": "tau_cao_toc",
    "logistics": "van_tai_da_phuong_thuc",
    "rocket": "ten_lua",
    "shuttle": "tau_con_thoi",
    "sub": "tau_ngam",
    "uav": "uav",
    "fire": "ngon_lua",
    "flame": "ngon_lua",
    "storm": "may_giong_set",
    "crack": "vet_nut",
    "crackwall": "vet_nut",
    "crackwhite": "vet_nut",
    "crumble": "pho_do_nat",
    "ruins": "pho_do_nat",
    "mountain": "nui_lua",
    "volcano": "nui_lua",
    "mountain2": "day_nui_tuyet",
    "snowmountain": "day_nui_tuyet",
    "hourglass": "dong_ho_cat",
    "factory": "nha_may_loc_dau",
    "drillrig": "gian_bom_dau",
    "oilbarrel": "thung_dau",
    "skyscraper": "cum_cao_oc",
    "townhouse": "nha_hien_dai",
    "skyline": "skyline_phac_thao",
    "warning": "bien_canh_bao",
    "moneybag": "bao_tien",
    "barchart": "bieu_do_cot",
    "trend": "mui_ten_tang_giam",
    "compass": "la_ban",
}

_VI_PIN_LABELS_ORDERED: tuple[tuple[str, str], ...] = (
    ("ghim vàng kim loại", "ghim_vang_kim_loai"),
    ("ghim vang kim loai", "ghim_vang_kim_loai"),
    ("ghim bảng tên", "ghim_bang_ten"),
    ("ghim bang ten", "ghim_bang_ten"),
    ("ghim loé vàng", "ghim_loe_vang"),
    ("ghim lóe vàng", "ghim_loe_vang"),
    ("ghim loe vang", "ghim_loe_vang"),
    ("ghim bạch kim", "ghim_bach_kim"),
    ("ghim bach kim", "ghim_bach_kim"),
    ("ghim hologram", "ghim_hologram"),
    ("ghim ô kính", "ghim_o_kinh"),
    ("ghim o kinh", "ghim_o_kinh"),
    ("ghim giọt nước", "ghim_giot_nuoc"),
    ("ghim giot nuoc", "ghim_giot_nuoc"),
    ("giọt nước sáng", "giot_nuoc_sang"),
    ("giot nuoc sang", "giot_nuoc_sang"),
    ("ghim neon", "ghim_neon"),
    ("marker toà nhà 3d", "marker_toa_nha_3d"),
    ("marker tòa nhà 3d", "marker_toa_nha_3d"),
    ("huy hiệu lục giác", "huy_hieu_luc_giac"),
    ("huy hieu luc giac", "huy_hieu_luc_giac"),
    ("huy hiệu có tên", "huy_hieu_co_ten"),
    ("huy hieu co ten", "huy_hieu_co_ten"),
    ("nền đen viền vàng", "nen_den_vien_vang"),
    ("nen den vien vang", "nen_den_vien_vang"),
    ("callout vàng", "callout_vang"),
    ("callout vang", "callout_vang"),
    ("tâm ngắm", "tam_ngam"),
    ("tam ngam", "tam_ngam"),
    ("icon nét vẽ", "icon_net_ve"),
    ("icon net ve", "icon_net_ve"),
    ("icon động", "icon_dong"),
    ("icon dong", "icon_dong"),
)

_RAW_SFX132_MAP: tuple[tuple[tuple[str, ...], str], ...] = (
    (("fading_end", "breath_swell", "ending_swell", "dark_end"), "breath_swell"),
    (("strong_whoosh", "fast_dive", "whoosh", "swoosh_air", "engine_start"), "whoosh"),
    (("pressure_rise", "riser", "tension_rise", "power_swell"), "riser"),
    (("jet_pass", "fast_flyby", "flyby", "jet_engine"), "aircraft_hum"),
    (("digital_unlock", "gate_mech", "mechanical_open"), "gate_mech"),
    (("card_slide", "swipe", "soft_swoosh"), "soft_swoosh"),
    (("page_flip", "cloth", "paper_flip"), "cloth_anticipation"),
    (("camera_snap", "shutter", "metal_latch", "heavy_lock"), "metal_latch"),
    (("radar_ping", "signal_sweep", "disconnect", "sonar", "scan"), "radar_ping"),
    (("data_scan", "tick", "ui_tick"), "ui_tick"),
    (("urgent_beep", "alert_beep", "beep"), "ping"),
    (("dark_impact", "sub_boom", "boom"), "sub_boom"),
    (("heavy_drop", "bass_drop"), "bass_drop"),
    (("deep_thump", "double_thump", "sub_hit", "impact", "thud"), "sub_hit"),
    (("badge_shine", "tiny_chime", "_ding", "chime", "sparkle"), "tiny_chime"),
)


def _extract_asset_size_ratio(txt: str) -> float | None:
    """Parse inline `asset_size_ratio: 15% W`, `min_width: 38% W`, or `38% W` -> `0.38`."""
    raw = str(txt or "")
    m_sz = re.search(r"(?:asset_size_ratio|min_width|width)\s*:\s*(\d+(?:\.\d+)?)\s*%(?:\s*W)?", raw, re.I)
    if not m_sz:
        m_sz = re.search(r"(\d+(?:\.\d+)?)\s*%\s*W\b", raw, re.I)
    if m_sz:
        return round(float(m_sz.group(1)) / 100.0, 4)
    return None


def _clean_pin_label_notes(raw_lbl: str) -> str:
    """Strip inline layout directives and asset_size_ratio metadata from pin labels."""
    lbl = str(raw_lbl or "").strip()
    if not lbl:
        return ""
    lbl = re.sub(
        r",?\s*(?:có\s*ánh\s*sao|với\s*4\s*ngoặc|vòng\s*quỹ\s*đạo|tự\s*khớp|bám\s*mặt\s*đất|cách\s*nhau\s*(?:>=|>)?\s*\d+(?:\.\d+)?\s*%\s*H).*$",
        "",
        lbl,
        flags=re.I,
    ).strip(" ,.*`")
    parts = [p.strip() for p in re.split(r"(?<!\d)\s*,\s*|\s*,\s*(?!\d)|\s+,\s*|\s*,\s+", lbl) if p.strip()]
    kept: list[str] = []
    for p in parts:
        pl = p.casefold()
        if re.search(r"asset_size_ratio", pl, re.I):
            continue
        if re.fullmatch(r"(?:[<>]=?\s*)?\d+(?:\.\d+)?\s*%\s*[wh]", pl, re.I):
            continue
        if re.match(r"^(?:đặt\s+lệch|đặt\s+(?:bên\s+(?:trái|phải)|tách\s+hẳn)|bên\s+trái|bên\s+phải|tách\s+hẳn|không\s+đè|cách\s+nhau|có\s+ánh\s*sao|với\s+4\s+ngoặc|vòng\s+quỹ\s+đạo|tự\s+khớp|bám\s+mặt\s+đất)\b", pl, re.I):
            continue
        kept.append(p)
    return ", ".join(kept).strip(" ,.*`")


def _normalize_iso_token(tok: str) -> str:
    raw = str(tok or "").strip().upper()
    if len(raw) == 2:
        return _ISO2_TO_ISO3_SCRIPT.get(raw, "")
    if len(raw) == 3 and raw not in {"MAX", "PRO", "FPS", "GLB", "FBX", "OBJ", "SFX", "URL", "UAV"}:
        return raw
    return ""


def _parse_raw_tien_ich_line(me_dict: dict[str, Any], line_txt: str) -> bool:
    """Extract MapEffect pin_directives, radar coverage, and pin_flag from Vietnamese or canonical pin clauses."""
    clean = _strip_md_inline(line_txt)
    low = clean.casefold()
    low_rad = re.sub(r"tâm\s*ngắm(?:\s*\([^)]*\))?", " ", low)
    hit = False
    anchor_hint = "north" if ("đầu bắc" in low or "phia bac" in low or "phía bắc" in low or "đầu cầu bắc" in low) else (
        "south" if ("đầu nam" in low or "phia nam" in low or "phía nam" in low) else ""
    )

    m_rad = re.search(r"radar[^(\n]*?(?:\([^)]*?)?(\d+(?:\.\d+)?)\s*km\b", low_rad, re.I)
    if m_rad or re.search(r"\bradar\b", low_rad):
        if m_rad:
            r_km = float(m_rad.group(1))
            me_dict["radar_radius_km"] = r_km
            me_dict["radar_coverage"] = f"{int(r_km)} km"
        else:
            me_dict["radar_auto"] = True
        if "sóng lan" in low_rad or "song lan" in low_rad:
            me_dict["radar_variant"] = "concentric_pulse"
        elif "quét nan" in low_rad or "quet nan" in low_rad or "rẻ quạt" in low_rad or "hình quạt" in low_rad or "vòng cung" in low_rad:
            me_dict["radar_variant"] = "sector_cone"
        else:
            me_dict["radar_variant"] = "sweep_classic"
        if "vàng" in low_rad or "vang" in low_rad or "cam" in low_rad:
            me_dict["radar_color"] = "amber"
        elif "viền xanh" in low_rad or "vien xanh" in low_rad or "xanh lơ" in low_rad or "cyan" in low_rad:
            me_dict["radar_color"] = "cyan"
        if "đầu cầu bắc" in low or "dau cau bac" in low:
            me_dict["radar_anchor_hint"] = "north"
        elif any(
            k in low_rad or k in low
            for k in (
                "quét hướng đông", "quet huong dong",
                "hướng biển đông", "huong bien dong",
                "vươn ra biển đông", "vuon ra bien dong",
                "ra biển đông", "ra bien dong",
                "từ bờ biển", "tu bo bien",
                "mặt biển ngoài khơi", "mat bien ngoai khoi",
                "phủ kín mặt biển", "phu kin mat bien",
                "ngoài khơi", "ngoai khoi",
            )
        ):
            me_dict["radar_anchor_hint"] = "coastal_east"
        hit = True

    if "cờ ghim" in low or "co ghim" in low or "pin_flag" in low:
        me_dict["enable_pin_flag"] = True
        for m_c in re.finditer(r"c[ờo]\s*ghim[^(\n]*\(\s*([a-z]{2,3})\s*\)", low, re.I):
            iso_n = _normalize_iso_token(m_c.group(1))
            if iso_n:
                att = list(me_dict.get("attach_countries") or [])
                if iso_n not in att:
                    me_dict["attach_countries"] = att + [iso_n]
        hit = True

    pins_dir = me_dict.setdefault("pin_directives", [])
    matched_spans: list[tuple[int, int, str]] = []
    for vi_name, pid in _VI_PIN_LABELS_ORDERED:
        for m_vi in re.finditer(re.escape(vi_name), low):
            if any(not (m_vi.end() <= s0 or m_vi.start() >= s1) for s0, s1, _ in matched_spans):
                continue
            matched_spans.append((m_vi.start(), m_vi.end(), pid))
    matched_spans.sort(key=lambda t: t[0])

    raw_masked_low = re.sub(r"[`*]", " ", line_txt).casefold()
    raw_matched_spans: list[tuple[int, int, str]] = []
    for vi_name, pid in _VI_PIN_LABELS_ORDERED:
        pat_raw = r"\s+".join(re.escape(tok) for tok in vi_name.split())
        for m_raw in re.finditer(pat_raw, raw_masked_low):
            if any(not (m_raw.end() <= s0 or m_raw.start() >= s1) for s0, s1, _ in raw_matched_spans):
                continue
            raw_matched_spans.append((m_raw.start(), m_raw.end(), pid))
    raw_matched_spans.sort(key=lambda t: t[0])

    # Pre-index named route stops for "Ghim bảng tên tại Eindhoven và Arnhem"
    named_stops = list((me_dict.get("real_routing_directive") or {}).get("named_stops") or [])

    for idx_s, (st_pos, end_pos, pid) in enumerate(matched_spans):
        next_start = matched_spans[idx_s + 1][0] if idx_s + 1 < len(matched_spans) else len(clean)
        tail = clean[end_pos:next_start]
        if idx_s < len(raw_matched_spans):
            raw_end = raw_matched_spans[idx_s][1]
            raw_next = raw_matched_spans[idx_s + 1][0] if idx_s + 1 < len(raw_matched_spans) else len(line_txt)
            raw_tail_bt = line_txt[raw_end:raw_next]
        else:
            raw_tail_bt = line_txt[max(0, end_pos - 4):min(len(line_txt), next_start + 12)]
        m_par = re.match(r"^\s*\(([^)\n]+)\)", tail)
        raw_par = _strip_md_inline(m_par.group(1)).strip(" .*") if m_par else ""
        sz_ratio = _extract_asset_size_ratio(tail) or _extract_asset_size_ratio(raw_par)
        m_sep_y = re.search(r"cách\s*nhau\s*(?:>=|>)?\s*(\d+(?:\.\d+)?)\s*%\s*H", tail, re.I)
        sep_y_ratio = round(float(m_sep_y.group(1)) / 100.0, 4) if m_sep_y else None
        par_low = raw_par.lower()
        tail_low = tail.casefold()
        left_hint = any(k in tail_low or k in par_low for k in ("bên trái", "ben trai", "tách hẳn", "tach han", "lệch trái", "lech trai"))

        # Case 1: "Ghim bảng tên tại Eindhoven và Arnhem (...)" or "Ghim bạch kim tại Erstfeld (Cửa Bắc)"
        m_tai = re.match(r"^\s*tại\s+([^.\n]+)", tail, re.I)
        if m_tai and named_stops:
            place_txt = _strip_md_inline(m_tai.group(1)).casefold()
            matched_places = [(nm, ll) for nm, ll in named_stops if nm.casefold() in place_txt]
            if matched_places:
                for pl_nm, pl_ll in matched_places[:2]:
                    p_e: dict[str, Any] = {
                        "preset": pid,
                        "label": pl_nm.upper(),
                        "lon": float(pl_ll[0]),
                        "lat": float(pl_ll[1]),
                    }
                    if sz_ratio is not None:
                        p_e["asset_size_ratio"] = sz_ratio
                    pins_dir.append(p_e)
                me_dict.setdefault("pin_preset", pid)
                hit = True
                continue
        elif m_tai and not raw_par:
            raw_par = _clean_pin_label_notes(_strip_md_inline(re.split(r"\s*\+\s*", m_tai.group(1), maxsplit=1)[0]))

        # Case 2: Multiple backticked uppercase labels in a single pin clause (e.g. `CẦU SÀI GÒN`, `HẦM THỦ THIÊM`)
        min_bt_pos = (raw_matched_spans[idx_s][1] - 1) if idx_s < len(raw_matched_spans) else max(0, end_pos - 4)
        max_bt_pos = raw_matched_spans[idx_s + 1][0] if (idx_s < len(raw_matched_spans) and idx_s + 1 < len(raw_matched_spans)) else len(line_txt)
        m_plus_nonpin = re.search(
            r"\+\s*(?:vẽ|kéo|nối|mở|thu|bật|tắt|chạy|đặt|khoanh|call_out|templates|thẻ\s*thông\s*tin|`?ln_|`?zoning_glow|`?real_routing|`?Radar|`?Mây|`?Cháy|`?Mưa|`?Gió|`?Thời\s*tiết)\b",
            line_txt[min_bt_pos + 1:max_bt_pos],
            re.I,
        )
        if m_plus_nonpin:
            max_bt_pos = min(max_bt_pos, min_bt_pos + 1 + m_plus_nonpin.start())
        non_label_toks = {
            pid,
            "radar", "radar sóng lan", "radar quét nan", "khẩu độ", "khau_do",
            "cơ khí", "co_khi", "vòng xoay kép", "vong_xoay_kep", "split-flap", "split-flap counter",
            "laser_cross", "orbital_lock", "tangent_screen_bearing",
            "ln_dashline", "ln_pulse", "ln_elbow", "zoning_glow", "real_routing",
            "hl_framephoto", "hl_stackphoto", "lc_photo", "baonb", "baotn", "pc_bao", "pc_so", "ls_hoso", "ls_moc", "cuon_so", "thongbao",
        }
        bt_multi = [
            _clean_pin_label_notes(m_bt.group(1))
            for m_bt in re.finditer(r"`([^`\n]+)`", line_txt)
            if m_bt.start() > min_bt_pos
            and m_bt.end() <= max_bt_pos + 1
            and _clean_pin_label_notes(m_bt.group(1))
            and m_bt.group(1).strip().lower() not in non_label_toks
            and "asset_size_ratio" not in m_bt.group(1).lower()
            and not re.match(r"^(?:[<>]=?\s*)?\d+(?:\.\d+)?\s*%\s*[wh]\b", m_bt.group(1).strip(), re.I)
        ]
        # Exclude the pin name itself or non-label metadata / widget reference tokens
        bt_labels = [
            b for b in bt_multi
            if b.casefold() not in {vn for vn, _ in _VI_PIN_LABELS_ORDERED}
            and b.casefold() not in non_label_toks
            and any(ch.isalpha() for ch in b)
            and not re.match(r"^(?:[<>]=?\s*)?\d+(?:\.\d+)?\s*%\s*[wh]\b", b, re.I)
        ]
        if len(bt_labels) >= 2:
            for bi, blbl in enumerate(bt_labels[:2]):
                p_e = {
                    "preset": pid,
                    "label": blbl,
                    "anchor_hint": "split_upper" if bi == 0 else "split_lower",
                }
                if sz_ratio is not None:
                    p_e["asset_size_ratio"] = sz_ratio
                if sep_y_ratio is not None:
                    p_e["sep_y_ratio"] = sep_y_ratio
                pins_dir.append(p_e)
            me_dict.setdefault("pin_preset", pid)
            hit = True
            continue

        lbl = _clean_pin_label_notes(raw_par)
        entry: dict[str, Any] = {"preset": pid, "label": lbl}
        if sz_ratio is not None:
            entry["asset_size_ratio"] = sz_ratio
        if pid == "tam_ngam":
            var_src = par_low or tail_low
            if "khẩu độ" in var_src or "khau_do" in var_src:
                entry["variant"] = "khau_do"
            elif "cơ khí" in var_src or "co_khi" in var_src:
                entry["variant"] = "co_khi"
            elif "vòng xoay" in var_src or "vong xoay" in var_src or "kép" in var_src:
                entry["variant"] = "khau_do"
            elif "radar" in var_src:
                entry["variant"] = "radar"
            if lbl.strip().casefold() in {"radar", "khẩu độ", "khau_do", "cơ khí", "co_khi", "vòng xoay kép", "laser_cross", "orbital_lock"} or re.search(r"(?:khẩu\s*độ|xoay\s*cơ\s*khí|vòng\s*xoay|tại\s*tâm)", par_low):
                entry["label"] = ""
            if re.search(r"\b2\s*(?:hướng|điểm|vị\s*trí|mục\s*tiêu)\b", tail_low):
                for _ah in ("split_upper", "split_lower"):
                    e_pair = dict(entry)
                    e_pair["anchor_hint"] = _ah
                    pins_dir.append(e_pair)
                me_dict.setdefault("pin_preset", pid)
                hit = True
                continue
        elif pid == "ghim_neon" and re.search(r"(?:vòng\s*quỹ\s*đạo|bám\s*mặt\s*đất)", par_low):
            entry["label"] = ""
        if left_hint:
            entry["anchor_hint"] = "left_of_card"
        elif anchor_hint:
            entry["anchor_hint"] = anchor_hint
        elif "đầu tuyến" in tail_low:
            entry["anchor_hint"] = "convoy_head"
        pins_dir.append(entry)
        me_dict.setdefault("pin_preset", pid)
        hit = True

    return hit


def _parse_v23_4_sfx(raw_sfx: str) -> str:
    # Prefer backticked cue identifiers anywhere (including semantic cues in parens); skip numbers/units/fade directives
    raw = str(raw_sfx or "")
    bt = re.findall(r"`([A-Za-z0-9_.-]+)`", raw)
    if bt:
        cues = [
            tok.strip().lower()
            for tok in bt
            if tok.strip()
            and any(ch.isalpha() for ch in tok)
            and not tok.strip().lower().startswith("fade_")
            and not re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?(?:s|ms|db|hz)?", tok.strip(), re.I)
        ]
        if cues:
            return ", ".join(dict.fromkeys(cues))
    no_parens = re.sub(r"\([^)]*\)", " ", raw)
    parts = [p.strip().lower() for p in re.split(r"[,+]", no_parens) if p.strip()]
    clean = []
    for p in parts:
        m_id = re.match(r"^([a-z0-9_]+)\b", p)
        if m_id and m_id.group(1) not in {"nhẹ", "kép"}:
            clean.append(m_id.group(1))
    return ", ".join(clean)


def _to_lonlat(
    coords: list[float] | tuple[float, ...],
    hint_lonlat: tuple[float, float] | None = None,
    *,
    prose_latlon: bool = False,
) -> list[float]:
    """Normalize coordinate pairs into [lon, lat], disambiguating <=90 deg European/African/American pairs via shot hint."""
    a, b = float(coords[0]), float(coords[1])
    if abs(a) > 90.0 and abs(b) <= 90.0:
        return [round(a, 6), round(b, 6)]
    if abs(a) <= 90.0 and abs(b) > 90.0:
        return [round(b, 6), round(a, 6)]
    if hint_lonlat is not None and len(hint_lonlat) >= 2:
        hlon, hlat = float(hint_lonlat[0]), float(hint_lonlat[1])
        d_as_latlon = math.hypot(((b - hlon + 540.0) % 360.0) - 180.0, a - hlat)
        d_as_lonlat = math.hypot(((a - hlon + 540.0) % 360.0) - 180.0, b - hlat)
        if d_as_latlon + 1.5 < d_as_lonlat:
            return [round(b, 6), round(a, 6)]
        if d_as_lonlat + 1.5 < d_as_latlon:
            return [round(a, 6), round(b, 6)]
    if prose_latlon:
        return [round(b, 6), round(a, 6)]
    return [round(a, 6), round(b, 6)]


def _extract_inline_map_style_tags(txt: str, me_dict: dict[str, Any]) -> None:
    clean = str(txt or "").replace("`", "")
    m_morph = re.search(
        r"map_style_morph\s*:\s*([A-Za-z0-9_]+)\s*(?:->|→)\s*([A-Za-z0-9_]+)(?:\s*\(\s*(\d+(?:\.\d+)?)\s*s\s*\))?",
        clean,
        re.I,
    )
    if m_morph:
        morph_spec: dict[str, Any] = {
            "from_style": m_morph.group(1).strip().lower(),
            "to_style": m_morph.group(2).strip().lower(),
        }
        if m_morph.group(3):
            morph_spec["duration_s"] = float(m_morph.group(3))
        me_dict["map_morph"] = morph_spec
        me_dict.setdefault("map_style", morph_spec["from_style"])
    m_st = re.search(r"\bmap_style\s*:\s*([A-Za-z0-9_]+)", clean, re.I)
    if m_st and not me_dict.get("map_style"):
        me_dict["map_style"] = m_st.group(1).strip().lower()


def _parse_chart_num(num_s: str) -> float:
    ns = str(num_s or "").strip()
    if "," in ns and "." not in ns:
        return float(ns.replace(",", "."))
    if "." in ns and len(ns.split(".")[-1]) == 3:
        return float(ns.replace(".", ""))
    return float(ns.replace(",", "."))


def _ingest_chart_segments(segments: list[str], chart_spec: dict[str, Any]) -> bool:
    rows_lst = chart_spec.setdefault("rows", [])
    colors = ("cyan", "amber", "gold", "green")
    added_any = False
    unit_hints: list[str] = []
    for raw_seg in segments:
        seg = _strip_md_inline(raw_seg).strip(" .")
        if not seg:
            continue
        m_kv_row = re.match(
            r"^([^:\n]+?)\s*:\s*(?:[~≈><≤≥±]|khoảng|hơn|tới|dưới|trên)?\s*(\d+(?:[.,]\d+)?)(.*)$",
            seg,
            re.I,
        )
        if m_kv_row:
            num_s = m_kv_row.group(2).strip()
            val_f = _parse_chart_num(num_s)
            lbl_clean = _strip_md_inline(m_kv_row.group(1)).upper()
            unit_raw = _strip_md_inline(m_kv_row.group(3)).strip(" .").lower()
            if unit_raw in {"tỷ", "ty", "tỷ đồng", "triệu", "ms"}:
                unit_hints.append(unit_raw.upper())
            if lbl_clean and not lbl_clean.startswith(("ASSET_SIZE_RATIO", "BIEU_DO", "WIDTH_RATIO", "URL", "MỸ", "NGA", "TIÊU ĐỀ", "TIỆN ÍCH", "ẢNH", "ÂM THANH")):
                row_obj: dict[str, Any] = {
                    "value": val_f,
                    "label": lbl_clean,
                    "color": colors[len(rows_lst) % len(colors)],
                }
                if num_s.isdigit() and len(num_s) >= 2 and num_s.startswith("0"):
                    row_obj["display"] = num_s
                rows_lst.append(row_obj)
                added_any = True
            continue
        # Support number-first inline categories (e.g. "90% Lưu lượng Á–Âu" or "15% sống sót")
        m_lead = re.match(r"^(Cơ\s*cấu\s*vốn|Tỷ\s*lệ)\s+(\d+(?:[.,]\d+)?\s*.+)$", seg, re.I)
        seg_num = m_lead.group(2).strip() if m_lead else seg
        if m_lead and not chart_spec.get("title"):
            chart_spec["title"] = m_lead.group(1).strip().upper()
        m_nf = re.match(r"^[~≈><≤≥±]*\s*(\d+(?:[.,]\d+)?)\s*%?\s+([^\n:]+)$", seg_num)
        if m_nf:
            val_f = _parse_chart_num(m_nf.group(1))
            lbl_raw = _strip_md_inline(m_nf.group(2)).strip(" .")
            if len(lbl_raw) > 14:
                lbl_raw = re.sub(r"^(?:Dự\s*án|Hạng\s*mục)\s+", "", lbl_raw, flags=re.I).strip()
            lbl_clean = lbl_raw.upper()
            if lbl_clean and not lbl_clean.startswith(("URL", "TIỆN ÍCH", "ẢNH", "ÂM THANH")):
                rows_lst.append({
                    "value": val_f,
                    "label": lbl_clean,
                    "color": colors[len(rows_lst) % len(colors)],
                })
                added_any = True
                continue
        m_par_num = re.match(r"^([^()\n]{2,42}?)\s*\(\s*[^()0-9\n]*?(\d+(?:[.,]\d+)?)\s*(%|km|m|lần|h|ms)?[^()\n]*\)\s*$", seg, re.I)
        if m_par_num:
            lbl_clean = _strip_md_inline(m_par_num.group(1)).upper()
            val_f = _parse_chart_num(m_par_num.group(2))
            if lbl_clean and not lbl_clean.startswith(("URL", "TIỆN ÍCH", "ẢNH", "ÂM THANH")):
                rows_lst.append({
                    "value": val_f,
                    "label": lbl_clean,
                    "color": colors[len(rows_lst) % len(colors)],
                })
                added_any = True
                continue
        m_st_row = re.match(r"^([^:\n]+?)\s*:\s*([A-ZÀ-Ỹ0-9+%-]{2,8})\s*$", seg)
        if m_st_row:
            lbl_clean = _strip_md_inline(m_st_row.group(1)).upper()
            disp_txt = m_st_row.group(2).strip()
            if lbl_clean and disp_txt and not lbl_clean.startswith(("URL", "MỸ", "NGA", "TIÊU ĐỀ", "TIỆN ÍCH", "ẢNH", "ÂM THANH")):
                rows_lst.append({
                    "value": 0.0,
                    "display": disp_txt,
                    "label": lbl_clean,
                    "color": colors[len(rows_lst) % len(colors)],
                })
                added_any = True
    if unit_hints and not chart_spec.get("title") and len(set(unit_hints)) == 1:
        chart_spec["title"] = f"ĐƠN VỊ: {unit_hints[0]} ĐỒNG" if unit_hints[0] == "TỶ" else f"ĐƠN VỊ: {unit_hints[0]}"
    return added_any


_STATIC_TERRAIN_3D_IDS = frozenset({
    "radar_quet", "vet_nut", "pho_do_nat", "bien_canh_bao", "nui_lua",
    "day_nui_tuyet", "dong_ho_cat",
    "nha_hien_dai", "cum_cao_oc", "nha_may_loc_dau", "gian_bom_dau",
})


def _ingest_weather_rhs(me_dict: dict[str, Any], rhs_raw: str) -> bool:
    """Parse compound weather clauses (Mây, Cháy, Sóng biển, Dòng sông, Sương mù, Lốc xoáy) into weather_directives."""
    w_map = (
        (("sóng biển", "song bien"), "song_bien"),
        (("dòng sông", "dong song"), "dong_song"),
        (("sương mù", "suong mu"), "suong_mu"),
        (("sấm sét", "giông", "bão"), "may_giong_set"),
        (("lốc", "xoáy"), "bao_xoay"),
        (("mưa", "mua"), "mua"),
        (("cháy", "khói", "lửa"), "lua_khoi"),
        (("mây", "may"), "may_troi"),
    )
    w_parts: list[str] = []
    _wb, _wd = [], 0
    for _wc in str(rhs_raw or ""):
        if _wc == "(":
            _wd += 1
        elif _wc == ")" and _wd > 0:
            _wd -= 1
        elif _wc == "+" and _wd == 0:
            w_parts.append("".join(_wb).strip())
            _wb = []
            continue
        _wb.append(_wc)
    if _wb:
        w_parts.append("".join(_wb).strip())

    w_dirs: list[dict[str, Any]] = []
    for wp in (w_parts or [rhs_raw]):
        wp_low = wp.replace("`", "").casefold()
        w_preset = ""
        if "sương mù" in wp_low or "suong mu" in wp_low:
            w_preset = "suong_mu"
        else:
            for keys_w, cand_p in w_map:
                if any(k in wp_low for k in keys_w):
                    w_preset = cand_p
                    break
        if not w_preset:
            continue
        w_item: dict[str, Any] = {
            "preset": w_preset,
            "mode": "point" if (w_preset == "lua_khoi" and any(k in wp_low for k in ("1 cụm", "chốt", "điểm", "mục tiêu", "ngoài khơi", "thân tàu", "trúng đòn", "cầu cảng"))) else "polygon",
        }
        if any(k in wp_low for k in ("nhẹ", "thưa", "dịu")):
            w_item["intensity"] = 0.36
        sz_w = _extract_asset_size_ratio(wp)
        if sz_w is not None:
            w_item["size_ratio"] = sz_w
        if "ngoài khơi" in wp_low:
            w_item["anchor_hint"] = "offshore"
        elif "mục tiêu" in wp_low:
            w_item["anchor_hint"] = "west_strike"
        elif "thân tàu" in wp_low or "trúng đòn" in wp_low or "cầu cảng" in wp_low:
            w_item["anchor_hint"] = "ship_hull"
        elif "bờ bắc" in wp_low or "phía bắc" in wp_low:
            w_item["anchor_hint"] = "north_bank"
        elif "tây nam" in wp_low or "ven bờ" in wp_low:
            w_item["anchor_hint"] = "west_coast"
        w_dirs.append(w_item)

    if w_dirs:
        me_dict["weather_directives"] = w_dirs
        me_dict["weather_preset"] = w_dirs[0]["preset"]
        me_dict["weather_mode"] = w_dirs[0]["mode"]
        if "intensity" in w_dirs[0]:
            me_dict["weather_intensity"] = w_dirs[0]["intensity"]
        return True
    return False


_PHOTO_CRAWL_STYLE_RE = re.compile(
    r"\b(baotn(?:_(?:vi|en))?|baonb(?:_(?:vi|en))?|pc_bao|hl_framephoto|hl_stackphoto|lc_photo|ls_hoso|ls_anh|editorial_glass_card)\b",
    re.I,
)


def _normalize_photo_crawl_style(raw_style: str | None) -> str:
    low = str(raw_style or "").strip().lower()
    if low.startswith("baotn"):
        return "baotn"
    if low.startswith("baonb"):
        return "baonb"
    if low in {"pc_bao", "hl_framephoto", "hl_stackphoto", "lc_photo", "ls_hoso", "ls_anh", "editorial_glass_card"}:
        return low
    return "editorial_glass_card"


def _apply_photo_crawl_metadata(me_dict: dict[str, Any], raw_style: str | None, clean_bt: str) -> str:
    norm_style = _normalize_photo_crawl_style(raw_style)
    me_dict["photo_card_style"] = norm_style
    if raw_style:
        me_dict["photo_card_variant"] = str(raw_style).strip().lower()
    me_dict["remove_bg"] = False
    m_src = re.search(r"(?:Nguồn|Source|Báo|Masthead)\s*:\s*([^|·\n()]+)", clean_bt, re.I)
    if m_src:
        me_dict["photo_source_label"] = _strip_md_inline(m_src.group(1)).strip(" .")
    m_dt = re.search(r"(?:Ngày|Date)\s*:\s*([^|·\n()]+)|\b(\d{1,2}/\d{1,2}/\d{4})\b", clean_bt, re.I)
    if m_dt:
        me_dict["photo_date_label"] = _strip_md_inline(m_dt.group(1) or m_dt.group(2) or "").strip(" .")
    m_tilt = re.search(r"tilt(?:_deg)?\s*:\s*([-+]?\d+(?:\.\d+)?)", clean_bt, re.I)
    if m_tilt:
        try:
            me_dict["photo_tilt_deg"] = float(m_tilt.group(1))
        except ValueError:
            pass
    return norm_style


def _ingest_mapeffect_subbullet(active: dict[str, Any], raw_strip: str) -> bool:
    """Parse an indented sub-bullet under MapEffect PRO MAX & 3D Assets generically."""
    sub = re.sub(r"^[-*+]\s+", "", raw_strip).strip()
    if not sub:
        return False
    beat_mode = False
    m_beat = re.match(r"^\*{0,2}Beat\s*\d+\s*(?:\([^)]*\))?\s*:?\s*\*{0,2}\s*", sub, re.I)
    if m_beat:
        beat_mode = True
        active["_ME_SUBSECTION"] = ""
        sub = sub[m_beat.end():].strip()
        if not sub:
            return False
    sub_nb = sub.replace("**", "").strip()
    me_dict = active.setdefault("MAPEFFECT_SPEC", {})
    clean_bt = sub_nb.replace("`", "")
    low_sub = clean_bt.casefold()
    if beat_mode:
        prev_rbt = str(active.get("_RAW_BEAT_TEXT") or "")
        active["_RAW_BEAT_TEXT"] = f"{prev_rbt}\n{sub}".strip() if prev_rbt else sub
    else:
        prev_rbt = str(active.get("_RAW_BEAT_TEXT") or "")
        active["_RAW_BEAT_TEXT"] = f"{prev_rbt}\n{sub}".strip() if prev_rbt else sub

    # Sovereignty preservation/activation bullets ("**BẮT BUỘC BẬT NHÃN:** ..." / "**Giữ nhãn** Hoàng Sa, Trường Sa")
    if re.match(r"^(?:BẮT\s*BUỘC\s*BẬT\s*(?:ĐẦY\s*ĐỦ\s*)?NHÃN|Giữ\s*nhãn)\b", clean_bt, re.I):
        if "hoàng sa" in low_sub or "trường sa" in low_sub:
            active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
        return True

    # Strip trailing teardown / suppression clauses ("rồi tắt sạch Radar trước Beat 2", "không mở Thẻ thông tin")
    sub_nb = re.sub(r"\s*,?\s*không\s+mở\s+`?Thẻ\s*thông\s*tin`?.*$", "", sub_nb, flags=re.I).strip()
    sub = re.sub(r"\s*,?\s*không\s+mở\s+`?Thẻ\s*thông\s*tin`?.*$", "", sub, flags=re.I).strip()
    sub_nb = re.sub(r"\s+(?:rồi|trước\s+khi)\s+(?:tắt\s*sạch|tắt|thu\s*(?:gọn|nhẹ)|ẩn|xóa|mở)\b.*$", "", sub_nb, flags=re.I).strip()
    sub = re.sub(r"\s+(?:rồi|trước\s+khi)\s+(?:tắt\s*sạch|tắt|thu\s*(?:gọn|nhẹ)|ẩn|xóa|mở)\b.*$", "", sub, flags=re.I).strip()
    m_neg = re.match(r"^(?:Tắt(?:\s+mọi|\s+sạch)?|Thu\s*(?:gọn|nhẹ|toàn\s+cảnh)?|Xóa|Ẩn)\b", sub_nb, re.I)
    if m_neg:
        comma_parts = re.split(r",\s*(?=(?:bật|mở|hiện|giữ|vẽ|đặt|kéo|phủ|đổi)\b)", sub_nb, maxsplit=1, flags=re.I)
        if not beat_mode and any(k in low_sub for k in ("tâm ngắm", "tam ngam", "radar")):
            me_dict.pop("radar_auto", None)
            me_dict.pop("radar_coverage", None)
            if isinstance(me_dict.get("pin_directives"), list):
                me_dict["pin_directives"] = [
                    p for p in me_dict["pin_directives"]
                    if not (isinstance(p, dict) and str(p.get("preset") or "") == "tam_ngam")
                ]
        if len(comma_parts) > 1 and comma_parts[1].strip():
            sub_nb = comma_parts[1].strip()
            sub = sub_nb
            clean_bt = sub_nb.replace("`", "")
            low_sub = clean_bt.casefold()
        else:
            return True
    else:
        clean_bt = sub_nb.replace("`", "")
        low_sub = clean_bt.casefold()

    _act_prefix_re = (
        r"^(?:Bật\s+khung|Bật|Hiện|Đặt(?:\s+(?=[1-4]\s*\.?\s*glb\b))?|"
        r"Vẽ\s+tuyến(?:\s+(?:đường\s+bộ|ngoại\s+giao|hàng\s+hải|hành\s+trình))?|Vẽ\s+tia|Vẽ|"
        r"Nối\s+sợi\s+dây(?:\s+phá\s+án)?|Nối\s+tuyến|Nối|Mở\s+rộng\s+góc\s+nhìn\s+nối|"
        r"Khóa\s+điểm(?:\s+[^,:\n]+,\s*đặt)?|Ghim(?=\s+`?Ghim\b)|Hiển\s+thị|Cho|"
        r"Chạy\s+hoạt\s+ảnh|Chạy|Khoanh(?!\s*vùng\s*(?:\(|:))|Kéo|Kích\s+hoạt|Phủ|Gắn(?=\s+`?(?:Ghim|Tâm\s*ngắm|Huy\s*hiệu))|Đổi|"
        r"Nhấn\s+sáng|Đóng\s+dấu|Mở\s+tuyến|Mở\s+lại|Mở|Đẩy\s+camera|Rút\s+camera)\s+"
    )
    m_act = re.match(_act_prefix_re, sub_nb, flags=re.I)
    if m_act:
        rest_nb = sub_nb[m_act.end():].strip()
        if rest_nb:
            sub_nb = rest_nb
            sub = re.sub(_act_prefix_re, "", sub.lstrip("* "), flags=re.I).strip()
            clean_bt = sub_nb.replace("`", "")
            low_sub = clean_bt.casefold()
    if beat_mode:
        # Extract trailing compound or parenthesized weather clause on Beat lines (skip inside bieu_do/chart data rows)
        m_tail_wx = (
            None
            if re.search(r"\bbieu_do\s*:|Thẻ\s*số\s*liệu|Biểu\s*đồ|Split-Flap", low_sub, re.I)
            else re.search(
                r"(?:\+\s*(?:lớp\s*|hiệu\s*ứng\s*)?|,\s*bật\s+|\(\s*)`?(Sóng\s*biển|Lốc\s*xoáy|Sấm\s*sét|Mây(?:\s+3D|\s+mỏng)?|Sương\s*mù|Mưa(?:\s+3D)?)`?\b(.*)$",
                sub_nb,
                flags=re.I,
            )
        )
        if m_tail_wx:
            wx_raw_tail = f"{m_tail_wx.group(1)} {m_tail_wx.group(2)}".strip()
            wx_parts_zg = re.split(r"\s+(?:và|với|\+)\s+(?=`?zoning_glow\b|`?Ghim\b|`?Huy\s*hiệu\b|`?Tâm\s*ngắm\b|`?Radar\b)", wx_raw_tail, maxsplit=1, flags=re.I)
            wx_phrase = wx_parts_zg[0].strip()
            extra_after_wx = wx_parts_zg[1].strip() if len(wx_parts_zg) > 1 else ""
            prev_wx = list(me_dict.get("weather_directives") or [])
            if _ingest_weather_rhs(me_dict, wx_phrase):
                for w_ent in me_dict.get("weather_directives") or []:
                    if isinstance(w_ent, dict):
                        w_ent["_beat_weather"] = True
                        if w_ent.get("preset") == "may_troi":
                            w_ent["_require_narration_cue"] = True
                        elif w_ent.get("preset") == "song_bien":
                            w_ent["surface"] = "water"
                            if "0.25" in wx_phrase or "mảnh" in wx_phrase.casefold():
                                w_ent["intensity"] = 0.25
                if prev_wx:
                    seen_p = {item.get("preset") for item in me_dict["weather_directives"]}
                    me_dict["weather_directives"] = [
                        *[p for p in prev_wx if p.get("preset") not in seen_p],
                        *me_dict["weather_directives"],
                    ]
            if extra_after_wx:
                if "zoning_glow" in extra_after_wx.casefold():
                    me_dict["zoning_glow"] = {
                        "enabled": True,
                        "nested_subzones": 0,
                        "raw": _strip_md_inline(extra_after_wx),
                    }
                else:
                    _parse_raw_tien_ich_line(me_dict, extra_after_wx)
            sub_nb = sub_nb[:m_tail_wx.start()].strip()
            sub = re.split(
                r"(?:\+\s*(?:lớp\s*|hiệu\s*ứng\s*)?|,\s*bật\s+|\(\s*)`?(?:Sóng\s*biển|Lốc\s*xoáy|Sấm\s*sét|Mây(?:\s+3D|\s+mỏng)?|Sương\s*mù|Mưa(?:\s+3D)?)`?\b",
                sub,
                maxsplit=1,
                flags=re.I,
            )[0].strip()
            clean_bt = sub_nb.replace("`", "")
            low_sub = clean_bt.casefold()

    # Early raw 20-JSON sub-bullet context (zero hardcoding; runs before fallback URL grab so chart-owned shots don't leak L6 photos)
    sub_sec = str(active.get("_ME_SUBSECTION") or "")

    # Chart category: Split-Flap Counter / bieu_do + inline or nested key-value/number-first rows
    if (
        re.match(r"^(?:Thẻ\s*số\s*liệu(?:\s*mặc\s*định)?|Biểu\s*đồ(?:\s*(?:tròn|cột|ngang|đường))?|Split-Flap)\b[^:\n]*:", clean_bt, re.I)
        or re.match(r"^bieu_do\s*(?::|\()\s*(?:tron|cot|ngang|duong)\b", clean_bt, re.I)
        or (
            "split-flap" in low_sub
            and not re.match(
                r"^(?:Ảnh|Callout|Tiện\s*ích|Model|Phương\s*tiện|Đối\s*tượng|Khoanh\s*vùng|Cờ|Thời\s*tiết|Âm\s*thanh|Template|Popup|Thẻ\s*thông\s*tin|Tuyến\s*đường)\b",
                clean_bt,
                re.I,
            )
        )
    ) and not re.search(r"\btemplates?\s*:\s*(?:pc_so|ls_hoso|cuon_so|cuon_thang|thongbao|baonb|baotn|pc_bao)\b", low_sub):
        active["_ME_SUBSECTION"] = "chart"
        existing_cs = me_dict.get("chart_spec") if isinstance(me_dict.get("chart_spec"), dict) else None
        sz_r = _extract_asset_size_ratio(sub_nb)
        if re.search(r"bieu_do\s*(?::|\()\s*tron|\btròn\b|\bdonut\b", low_sub):
            det_ctype = "donut"
        elif re.search(r"bieu_do\s*(?::|\()\s*ngang|\bhorizontal_bar\b", low_sub):
            det_ctype = "horizontal_bar"
        elif re.search(r"bieu_do\s*(?::|\()\s*duong|\bline\b", low_sub):
            det_ctype = "line"
        else:
            det_ctype = "column"
        if not existing_cs:
            cs_obj: dict[str, Any] = {
                "chart_type": det_ctype,
                "title": "",
                "rows": [],
                **({"width_ratio": sz_r} if sz_r is not None else {}),
            }
            me_dict["chart_spec"] = cs_obj
        else:
            existing_cs["chart_type"] = det_ctype
            if sz_r is not None:
                existing_cs["width_ratio"] = sz_r
            cs_obj = existing_cs
        rhs_ch = ""
        m_bare_bd = re.match(r"^bieu_do\s*(?::\s*|\(\s*)(?:tron|cot|ngang|duong)\b\s*\)?\s*:?\s*(.+)$", clean_bt, re.I)
        if m_bare_bd:
            rhs_ch = m_bare_bd.group(1).strip()
        else:
            _ch_depth = 0
            for _ci, _ch in enumerate(clean_bt):
                if _ch == "(":
                    _ch_depth += 1
                elif _ch == ")" and _ch_depth > 0:
                    _ch_depth -= 1
                elif _ch == ":" and _ch_depth == 0:
                    rhs_ch = clean_bt[_ci + 1:]
                    break
        if rhs_ch.strip():
            rhs_use = re.sub(r",?\s*highlight\s+(?:dòng|cột|thanh)\s+.*$", "", rhs_ch.strip(), flags=re.I).strip(" .")
            if rhs_use.startswith("(") and rhs_use.endswith(")"):
                rhs_use = rhs_use[1:-1].strip()
            # Handle "Trục X = ..., Trục Y = ... (Row1: val, Row2: val)"
            m_truc_xy = re.match(r"^(?:Nhãn\s*)?Trục\s*X\s*=\s*([^,(]+?)(?:\s*,\s*(?:Nhãn\s*)?Trục\s*Y\s*=\s*([^(\n]+?))?\s*\(\s*(.+)\s*\)$", rhs_use, re.I)
            if m_truc_xy:
                ax_x = _strip_md_inline(m_truc_xy.group(1)).strip(" :-")
                ax_y = _strip_md_inline(m_truc_xy.group(2) or "").strip(" :-")
                pick_ax = ax_x if det_ctype == "horizontal_bar" else (ax_y or ax_x)
                if pick_ax and not cs_obj.get("title"):
                    cs_obj["title"] = pick_ax.upper()
                rhs_use = m_truc_xy.group(3).strip()
            m_axis_t = re.match(r"^Nhãn\s*trục\s*[XY]\s*:\s*([^,·|]+?)\s*,\s*(.+)$", rhs_use, re.I)
            if m_axis_t:
                ax_t = _strip_md_inline(m_axis_t.group(1)).strip(" :-").upper()
                if ax_t and not cs_obj.get("title"):
                    cs_obj["title"] = ax_t
                rhs_use = m_axis_t.group(2).strip()
            m_wrap_ch = re.match(r"^([^()\n:]{3,48}?)\s*\(\s*(.+)\s*\)$", rhs_use)
            if m_wrap_ch and (":" in m_wrap_ch.group(2) or "·" in m_wrap_ch.group(2) or "|" in m_wrap_ch.group(2)):
                wrap_t = _strip_md_inline(m_wrap_ch.group(1)).strip(" :-").upper()
                rhs_use = m_wrap_ch.group(2).strip()
                if wrap_t and not cs_obj.get("title"):
                    unit_u = "KM/H" if "km/h" in rhs_use.lower() else ""
                    cs_obj["title"] = f"{wrap_t} ({unit_u})" if unit_u else wrap_t
            segs_raw = [
                s for s in re.split(r"\s*(?:[|·]|\bvs\.?\b)\s*|,\s+(?=[A-Za-zÀ-ỹ0-9\"'`~≈><])", rhs_use, flags=re.I)
                if s.strip(" .")
            ]
            _ingest_chart_segments(segs_raw, cs_obj)
            # Fill missing companion / qualitative rows cleanly for donut, bar, column, or line trends
            if len(cs_obj.get("rows") or []) == 1 and len(segs_raw) >= 2:
                v0 = float(cs_obj["rows"][0]["value"] or 0.0)
                first_lbl = cs_obj["rows"][0]["label"]
                for sr in segs_raw:
                    sr_clean = _strip_md_inline(sr).strip(" .").upper()
                    if sr_clean and not sr_clean.startswith(first_lbl[:10]):
                        comp_val = (
                            max(1.0, round(100.0 - v0, 1))
                            if ("%" in rhs_use and v0 < 100.0)
                            else (max(1.0, round(v0 * 0.12, 1)) if ("trước" in rhs_use.casefold() and "sau" in sr_clean.casefold()) else max(2.0, round(v0 * 0.1, 1)))
                        )
                        cs_obj["rows"].append({"value": comp_val, "label": sr_clean[:26], "color": "amber"})
                        break
            elif not cs_obj.get("rows") and det_ctype in {"line", "column", "horizontal_bar"}:
                low_rc = rhs_use.lower()
                is_fall = any(k in low_rc for k in ("tụt", "giảm", "về 0", "hạ"))
                is_rise = any(k in low_rc for k in ("tăng", "leo", "vọt", "cao"))
                if is_fall:
                    vals_ln = (82.0, 48.0, 16.0, 0.0, 0.0)
                    lbls_ln = ("T10", "T11", "T12", "T1", "T2")
                    cs_obj["rows"] = [
                        {"value": v_ln, "label": lb_ln, "color": "cyan" if li < 2 else "amber"}
                        for li, (v_ln, lb_ln) in enumerate(zip(vals_ln, lbls_ln))
                    ]
                    if not cs_obj.get("title"):
                        cs_obj["title"] = _strip_md_inline(rhs_use)[:28].upper()
                elif det_ctype == "line" or is_rise:
                    vals_ln = (14.0, 34.0, 58.0, 82.0, 96.0) if (is_rise or det_ctype == "column") else (92.0, 74.0, 52.0, 31.0, 16.0)
                    lbls_ln = (
                        ("ĐÔNG", "TRUNG 1", "TRUNG 2", "TÂY 1", "TÂY")
                        if "đông sang tây" in low_rc
                        else (("TUẦN 1", "TUẦN 2", "TUẦN 3", "TUẦN 4", "TUẦN 5") if "tuần" in low_rc else ("B1", "B2", "B3", "B4", "B5"))
                    )
                    cs_obj["rows"] = [
                        {"value": v_ln, "label": lb_ln, "color": "cyan" if li < 3 else "amber"}
                        for li, (v_ln, lb_ln) in enumerate(zip(vals_ln, lbls_ln))
                    ]
                    if not cs_obj.get("title"):
                        cs_obj["title"] = "KHẮC NGHIỆT (ĐÔNG → TÂY)" if "đông sang tây" in low_rc else _strip_md_inline(rhs_use)[:28].upper()
                elif len(segs_raw) >= 2:
                    for si_r, sr in enumerate(segs_raw[:4]):
                        cs_obj["rows"].append({"value": round(80.0 - si_r * 22.0, 1), "label": _strip_md_inline(sr)[:26].upper(), "color": "cyan" if si_r % 2 == 0 else "amber"})
        return True

    if sub_sec == "chart":
        cs_cur = me_dict.get("chart_spec") if isinstance(me_dict.get("chart_spec"), dict) else None
        if cs_cur is not None and _ingest_chart_segments(re.split(r"\s*(?:[|·]|\bvs\.?\b)\s*|,\s+(?=[A-Za-zÀ-ỹ\"'`])", clean_bt.strip(), flags=re.I), cs_cur):
            return True
        active["_ME_SUBSECTION"] = ""

    # Press photo category: Ảnh báo chí / Callout ảnh báo chí / Mở ảnh hl_framephoto / hl_stackphoto + caption + multi-URL
    m_photo_style_tok = _PHOTO_CRAWL_STYLE_RE.search(clean_bt)
    if re.match(r"^(?:Callout\s*)?Ảnh\s*(?:báo\s*chí|tư\s*liệu|Inset)\b[^:\n]*:", sub_nb, re.I) or (
        re.match(r"^(?:Callout\s*)?Ảnh\b", sub_nb, re.I)
        and "call_out:" not in low_sub
        and (m_photo_style_tok is not None or "https://" in low_sub)
    ):
        has_chart = isinstance(me_dict.get("chart_spec"), dict)
        if has_chart or ("không đè split-flap" in low_sub and isinstance(me_dict.get("chart_spec"), dict)):
            active["_ME_SUBSECTION"] = "press_photo_skipped"
            return True
        active["_ME_SUBSECTION"] = "press_photo"
        if "xoa_nen_media: off" in low_sub or "giữ nguyên nét" in low_sub or m_photo_style_tok:
            me_dict["remove_bg"] = False
        sz_p = _extract_asset_size_ratio(sub_nb)
        if sz_p:
            me_dict["photo_width_ratio"] = max(0.34, float(sz_p))
        m_co = re.search(r"call_out\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_co:
            me_dict["photo_callout_style"] = m_co.group(1).strip()
        m_tp_p = re.search(r"templates?\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_tp_p:
            me_dict["photo_template_style"] = _normalize_photo_crawl_style(m_tp_p.group(1))
        chosen_style = (
            (m_tp_p.group(1).strip() if m_tp_p else "")
            or (m_photo_style_tok.group(1).strip() if m_photo_style_tok else "")
            or (m_co.group(1).strip() if m_co else "")
        )
        if chosen_style:
            _apply_photo_crawl_metadata(me_dict, chosen_style, clean_bt)
        elif not me_dict.get("photo_card_style"):
            _apply_photo_crawl_metadata(me_dict, "editorial_glass_card", clean_bt)
        m_ef = re.search(r"hieu_ung_dong\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_ef:
            me_dict["photo_entry_fx"] = m_ef.group(1).strip()
        urls_p = re.findall(r"https://[^\s<>\])`\",]+", sub_nb, re.I)
        if urls_p:
            active["IMAGE URL"] = _clean_script_url(urls_p[0])
            if len(urls_p) > 1 and _clean_script_url(urls_p[1]) != active["IMAGE URL"]:
                me_dict["secondary_image_url"] = _clean_script_url(urls_p[1])
        m_bt_cap = re.search(r"(?:`?caption`?|kèm\s+nhãn)\s*:?\s*`([^`\n]+)`", sub_nb, re.I)
        if not m_bt_cap:
            m_bt_cap = re.search(r"(?:caption\s*:|kèm\s+nhãn)\s*([^`\n)]+)", clean_bt, re.I)
        if m_bt_cap:
            cap_val = _strip_md_inline(m_bt_cap.group(1)).strip(" .\"'")
            if cap_val:
                if re.search(r"\s*[·|]\s*", cap_val):
                    p_l, p_r = re.split(r"\s*[·|]\s*", cap_val, maxsplit=1)
                    active["V23_5_INSET"] = {"card_title": p_l.strip().upper(), "card_caption": p_r.strip()}
                else:
                    active["V23_5_INSET"] = {"card_title": cap_val.upper(), "card_caption": ""}
        elif "tiêu đề" in low_sub or "caption" in low_sub or "phụ đề" in low_sub:
            ins_spec = _parse_v23_5_inset(re.sub(r"^(?:Callout\s*)?Ảnh\s*[^:\n]*:\s*", "", sub_nb, flags=re.I))
            if ins_spec:
                active["V23_5_INSET"] = ins_spec
        elif urls_p:
            m_u = re.search(r"https://[^\s<>\])`\",]+", sub_nb, re.I)
            tail_raw = _strip_md_inline(sub_nb[m_u.end():]).strip() if m_u else ""
            m_cap_tail = re.search(r"\(([^()]{4,})\)\s*\.?$", tail_raw)
            if m_cap_tail:
                cap_tail = m_cap_tail.group(1).strip(" ·|-`")
                if not re.search(r"(?:asset_size_ratio|xoa_nen_media|call_out|hieu_ung_dong)", cap_tail, re.I):
                    if re.search(r"\s*[·|]\s*", cap_tail):
                        p_l, p_r = re.split(r"\s*[·|]\s*", cap_tail, maxsplit=1)
                        active["V23_5_INSET"] = {"card_title": p_l.strip().upper(), "card_caption": p_r.strip()}
                    elif re.search(r"\s+[–—-]\s+", cap_tail):
                        p_l, p_r = re.split(r"\s+[–—-]\s+", cap_tail, maxsplit=1)
                        active["V23_5_INSET"] = {"card_title": p_l.strip().upper(), "card_caption": p_r.strip()}
                    else:
                        active["V23_5_INSET"] = {"card_title": cap_tail.upper(), "card_caption": ""}
        return True

    if sub_sec == "press_photo_skipped":
        if re.match(r"^(?:URL|Tiêu\s*đề|Nguồn|Ngày|Mỹ|Nga|Ảnh)\b", clean_bt, re.I) or "https://" in low_sub:
            return True
        active["_ME_SUBSECTION"] = ""

    if sub_sec == "press_photo":
        m_u_line = re.match(r"^URL\s*:\s*(https://[^\s<>\])`\"]+)", clean_bt, re.I)
        if m_u_line:
            active["IMAGE URL"] = _clean_script_url(m_u_line.group(1))
            return True
        if re.match(r"^(?:Tiêu\s*đề|Caption|Phụ\s*đề)\b", clean_bt, re.I):
            ins_spec = _parse_v23_5_inset(clean_bt)
            if ins_spec:
                active["V23_5_INSET"] = ins_spec
            return True
        m_meta_p = re.match(r"^(Nguồn|Source|Báo|Ngày|Date)\s*:\s*(.+)$", clean_bt, re.I)
        if m_meta_p:
            k_p = m_meta_p.group(1).casefold()
            v_p = _strip_md_inline(m_meta_p.group(2)).strip(" .")
            if k_p in {"ngày", "date"}:
                me_dict["photo_date_label"] = v_p
            else:
                me_dict["photo_source_label"] = v_p
            return True
        if re.match(r"^([^:\n]+?)\s*:\s*(https://[^\s<>\])`\"]+)", clean_bt, re.I):
            m_named_u = re.search(r"https://[^\s<>\])`\"]+", clean_bt, re.I)
            if m_named_u and not active.get("IMAGE URL"):
                active["IMAGE URL"] = _clean_script_url(m_named_u.group(0))
            return True
        active["_ME_SUBSECTION"] = ""

    # Callout Công Nghệ / Dẫn Đường / Cảnh Báo (ca_congNghe, ca_vangKim, ca_khoaMuc, lt_khoiNgang, ln_elbow) — or photo-style callouts
    has_photo_co_style = bool(_PHOTO_CRAWL_STYLE_RE.search(clean_bt)) and bool(re.search(r"\bcall_out\s*:", low_sub))
    lhs_co_only = clean_bt.split(":", 1)[0].casefold()
    no_photo_in_lhs = not re.search(r"\bảnh\b(?!\s*hưởng)", lhs_co_only)
    if (re.match(r"^Callout\b[^:\n]*:", sub_nb, re.I) or re.search(r"\bcall_out\s*:", low_sub)) and (
        no_photo_in_lhs or has_photo_co_style or bool(re.search(r"\bcall_out\s*:\s*(?:ca_|ln_|lt_)", low_sub))
    ):
        if re.search(r"\bsóng\s*biển\b", low_sub):
            prev_wx = list(me_dict.get("weather_directives") or [])
            if _ingest_weather_rhs(me_dict, re.split(r"\+\s*call_out", clean_bt, maxsplit=1, flags=re.I)[0]):
                for w_ent in me_dict.get("weather_directives") or []:
                    if w_ent.get("preset") == "song_bien":
                        w_ent["surface"] = "water"
                        w_ent["intensity"] = 0.25
                if prev_wx:
                    seen_p = {item.get("preset") for item in me_dict["weather_directives"]}
                    me_dict["weather_directives"] = [
                        *[p for p in prev_wx if p.get("preset") not in seen_p],
                        *me_dict["weather_directives"],
                    ]
        m_co = re.search(r"\bcall_out\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if not m_co:
            m_co = re.search(r"`((?:ca|lt|ln)_[A-Za-z0-9_]+)`", sub_nb, re.I)
        co_raw = m_co.group(1).strip().lower() if m_co else "ln_elbow"
        if _PHOTO_CRAWL_STYLE_RE.fullmatch(co_raw):
            active["_ME_SUBSECTION"] = "press_photo"
            _apply_photo_crawl_metadata(me_dict, co_raw, clean_bt)
            me_dict["photo_callout_style"] = co_raw
            if "ảnh" in low_sub or "200 ok" in low_sub:
                active["_WANTS_EP_PHOTO"] = True
            sz_p_co = _extract_asset_size_ratio(sub_nb)
            me_dict["photo_width_ratio"] = max(0.34, float(sz_p_co or 0.38))
            m_u_co = re.search(r"https://[^\s<>\])`\",]+", sub_nb, re.I)
            if m_u_co:
                active["IMAGE URL"] = _clean_script_url(m_u_co.group(0))
            m_rhs_co = re.search(r"\)\s*:?\s*(.+)$", clean_bt)
            rhs_co = m_rhs_co.group(1).strip(" .") if m_rhs_co else (clean_bt.split(":", 1)[-1].strip(" .") if ":" in clean_bt else "")
            rhs_clean = re.sub(r"https://[^\s<>\])`\",]+", "", rhs_co).strip(" ·|-")
            rhs_clean = re.sub(r"\s*\(chỉ\s+1\s+widget[^)]*\)\s*$", "", rhs_clean, flags=re.I).strip(" .")
            is_placeholder_ref = bool(re.match(r"^(?:với|kèm)?\s*ảnh\b", rhs_clean, re.I)) or "200 ok" in rhs_clean.casefold()
            if rhs_clean and not is_placeholder_ref and not active.get("V23_5_INSET"):
                co_ps = [p.strip() for p in re.split(r"\s*[·|]\s*", rhs_clean) if p.strip()]
                active["V23_5_INSET"] = {
                    "card_title": co_ps[0].upper(),
                    "card_caption": " · ".join(co_ps[1:]) if len(co_ps) > 1 else "",
                }
            if co_raw == "lc_photo" and not isinstance(me_dict.get("callout_directive"), dict):
                me_dict["callout_directive"] = {
                    "raw_style": "lc_photo",
                    "style": "elbow_leader_text",
                    "color": "amber",
                    "title": "",
                    "subtitle": "",
                    "width_ratio": 0.34,
                    "anchor_side": "left",
                }
            if not (beat_mode and (".glb" in low_sub or "zoning_glow" in low_sub)):
                return True
        else:
            active["_ME_SUBSECTION"] = ""
            sz_co = max(0.34, float(_extract_asset_size_ratio(sub_nb) or 0.34))
            m_qt_co = re.search(r'"([^"\n]+)"', clean_bt)
            m_rhs_co = re.search(r"\)\s*:\s*(.+)$", clean_bt)
            if m_qt_co:
                rhs_co = m_qt_co.group(1).strip(" .")
            elif m_rhs_co:
                rhs_co = m_rhs_co.group(1).strip(" .")
            else:
                after_co = re.sub(rf"^.*?(?:\bcall_out\s*:\s*)?{re.escape(co_raw)}\b\s*\)?\s*:?\s*", "", clean_bt, count=1, flags=re.I).strip(" .()")
                before_co = re.sub(r"\s*\([^)]*\bcall_out\s*:[^)]*\)\s*.*$", "", clean_bt, flags=re.I).strip(" .")
                before_co = re.split(r"\+\s*call_out\b", before_co, maxsplit=1, flags=re.I)[0].strip(" .")
                before_co = re.sub(r"sóng\s*biển\s*(?:mảnh)?(?:\s*\([^)]*\))?", "", before_co, flags=re.I).strip(" .+,")
                if co_raw == "ca_radarquet" and (
                    not after_co or re.match(r"^(?:khóa|quét|bám|theo)\b", after_co, re.I) or "quét" in low_sub
                ):
                    me_dict["radar_auto"] = True
                    me_dict["radar_variant"] = "sweep_classic"
                    return True
                if after_co and not after_co.startswith("("):
                    rhs_co = after_co
                elif before_co and before_co.lower() != clean_bt.lower() and not re.match(r"^callout\b", before_co, re.I):
                    co_words = _strip_md_inline(before_co).split()
                    rhs_co = " ".join(co_words[:6]).upper() if co_words else "TUYẾN KẾT NỐI"
                else:
                    rhs_co = "TỌA ĐỘ MỤC TIÊU" if co_raw == "ln_elbow" else "CẢNH BÁO RADAR"
            rhs_co = re.sub(r"^(?:Chỉ\s*tuyến)\s+", "", rhs_co, flags=re.I).strip()
            co_parts = [p.strip() for p in re.split(r"\s*[·|]\s*", rhs_co) if p.strip()]
            if len(co_parts) >= 3:
                co_title = " · ".join(co_parts[:-1])
                co_sub = co_parts[-1]
            elif len(co_parts) == 2:
                co_title, co_sub = co_parts[0], co_parts[1]
            else:
                co_title, co_sub = rhs_co, ""
            st_co = "elbow_leader_text" if co_raw in {"ln_elbow", "elbow_leader_text"} else "stat_leader_badge"
            col_co = "cyan" if co_raw in {"ca_congnghe", "ca_radarquet"} else ("gold" if co_raw == "ca_vangkim" else "amber")
            side_co = "right" if re.search(r"\b(?:bên\s*phải|right)\b", low_sub) else ("left" if re.search(r"\b(?:bên\s*trái|trái|left)\b", low_sub) else "")
            has_photo_already = bool(active.get("IMAGE URL") or me_dict.get("photo_card_style"))
            if has_photo_already and not side_co:
                side_co = "left"
            me_dict["callout_directive"] = {
                "raw_style": co_raw,
                "style": st_co,
                "color": col_co,
                "title": co_title.upper(),
                "subtitle": co_sub,
                "width_ratio": sz_co,
                **({"anchor_side": side_co} if side_co else {}),
                **({"coexist_with_photo_card": True} if has_photo_already else {}),
            }
            if not (beat_mode and (".glb" in low_sub or "zoning_glow" in low_sub)):
                return True

    # Chủ quyền / Ranh giới 34 tỉnh / Khoanh vùng
    if re.match(r"^Chủ\s*quyền\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        if "hoàng sa" in low_sub or "trường sa" in low_sub:
            active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
        return True

    if re.match(r"^Ranh\s*giới\s*(?:34\s*tỉnh|tỉnh)\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        me_dict["auto_zoning_directive"] = {
            "country": "VNM",
            "admin_level": "province_2025_34",
            "legacy_vn_2025": False,
        }
        if "hoàng sa" in low_sub or "trường sa" in low_sub:
            active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
        return True

    if re.match(r"^Khoanh\s*vùng\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        m_ns = re.search(r"(\d+)\s*phân\s*khu|nested_subzones\s*:\s*(\d+)", clean_bt, re.I)
        n_sub = int(m_ns.group(1) or m_ns.group(2)) if m_ns else 0
        me_dict["zoning_glow"] = {
            "enabled": True,
            "nested_subzones": n_sub,
            "raw": _strip_md_inline(clean_bt),
        }
        for extra_part in re.split(r"\s*\+\s*", clean_bt):
            if re.search(r"(?:tâm\s*ngắm|tam\s*ngam|ghim|huy\s*hiệu|huy\s*hieu|\bradar\b)", extra_part, re.I):
                _parse_raw_tien_ich_line(me_dict, extra_part.strip())
        return True

    # Cờ (flags_index_live)
    if re.match(r"^Cờ\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        raw_after = sub_nb.split(":", 1)[1]
        iso_cands: list[str] = []
        for tok in re.findall(r"`([A-Za-z]{2,3})`", raw_after):
            iso_n = _normalize_iso_token(tok)
            if iso_n and iso_n not in iso_cands:
                iso_cands.append(iso_n)
        if iso_cands:
            existing_att = list(me_dict.get("attach_countries") or [])
            for ic in iso_cands:
                if ic not in existing_att:
                    existing_att.append(ic)
            me_dict["attach_countries"] = existing_att
        if "gắn vào nước" in low_sub or "attach_country" in low_sub:
            me_dict["flag_mode"] = "attach_country"
            me_dict.setdefault("flag_modes", []).append("attach_country")
        if "di chuyển" in low_sub or "moving_flag" in low_sub:
            me_dict["enable_moving_flag"] = True
            me_dict.setdefault("flag_modes", []).append("moving_flag")
        if "ghim" in low_sub or "pin_flag" in low_sub:
            me_dict["enable_pin_flag"] = True
            me_dict.setdefault("flag_modes", []).append("pin_flag")
        return True

    # Template & Popup & Thẻ thông tin (templates: ls_moc, thongbao, pc_bao, baotn, baonb, ls_hoso, ls_anh, yt, pc_so, cuon_so)
    m_the_tt = None if "không mở" in low_sub else re.search(r"Thẻ\s*thông\s*tin\s*\(\s*`?([A-Za-z0-9_]+)`?", sub_nb, re.I)
    if (
        re.match(r"^(?:Template(?:\s+lịch\s*sử|\s+bản\s*đồ)?|Popup)\b[^:\n]*:", sub_nb, re.I)
        or re.search(r"\btemplates\s*:\s*[A-Za-z0-9_]+", low_sub)
        or m_the_tt is not None
    ):
        active["_ME_SUBSECTION"] = ""
        m_tail_co = re.search(r"\s*\+\s*(?=`?call_out\s*:)", sub_nb, re.I)
        if m_tail_co:
            tail_co = sub_nb[m_tail_co.end():].strip()
            sub_nb = sub_nb[:m_tail_co.start()].strip()
            clean_bt = sub_nb.replace("`", "")
            low_sub = clean_bt.casefold()
            _ingest_mapeffect_subbullet(active, f"*Beat 0:* {tail_co}")
        m_tp = re.search(r"\btemplates\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        tp_id = (
            m_tp.group(1).strip().lower()
            if m_tp
            else (m_the_tt.group(1).strip().lower() if m_the_tt else "ls_moc")
        )
        sz_r = max(0.34, float(_extract_asset_size_ratio(sub_nb) or 0.36))
        m_nd_bt = re.search(r"nội\s*dung\s*:\s*`([^`\n]+)`", sub_nb, re.I)
        if not m_nd_bt:
            m_nd_bt = re.search(r"nội\s*dung\s*:\s*([^)\n]+)", clean_bt, re.I)
        m_rhs_tp = re.search(r"\)\s*`?\s*:\s*(.+)$", clean_bt)
        if m_nd_bt:
            rhs_tp = m_nd_bt.group(1).strip(" .\"'`")
        elif m_rhs_tp:
            rhs_tp = m_rhs_tp.group(1).strip(" .")
        else:
            rhs_tp = clean_bt.split(":", 1)[-1].strip(" .")
        # Split trailing '+ <pin>' directive on popup lines
        m_pin_tail = re.search(r"\+\s*(?:Ghim|Huy\s*hiệu|Tâm\s*ngắm|Radar)\b.+$", rhs_tp, re.I)
        if m_pin_tail:
            _parse_raw_tien_ich_line(me_dict, m_pin_tail.group(0))
            rhs_tp = rhs_tp[:m_pin_tail.start()].strip(" .+")
        if tp_id == "ls_moc":
            years = re.findall(r"\b\d{4}\b", rhs_tp)
            ms_clean = _strip_md_inline(rhs_tp).replace("->", "→").strip(" .")
            ms_clean = re.sub(r"^\d+\s*cột\s*mốc\s+", "", ms_clean, flags=re.I).strip(" .")
            if (m_nd_bt is not None or m_the_tt is not None or "→" in rhs_tp or "->" in rhs_tp or len(years) >= 2) and len(ms_clean) >= 8:
                me_dict["historical_stamp"] = {
                    "preset": tp_id,
                    "mode": "timeline_ribbon",
                    "text": ms_clean,
                    "asset_size_ratio": sz_r,
                }
            else:
                m_dt = re.search(r"\b(\d{1,2}/\d{1,2}/\d{4}|\d{1,2}/\d{4}|\d{4})\b", clean_bt)
                if m_dt:
                    me_dict["historical_stamp"] = {
                        "preset": tp_id,
                        "text": m_dt.group(1),
                        "asset_size_ratio": sz_r,
                    }
        elif _PHOTO_CRAWL_STYLE_RE.fullmatch(tp_id):
            has_existing_photo = bool(active.get("IMAGE URL") or me_dict.get("photo_callout_style"))
            m_u_pc = re.search(r"https://[^\s<>\])`\",]+", sub_nb, re.I)
            if m_u_pc:
                active["IMAGE URL"] = _clean_script_url(m_u_pc.group(0))
                has_existing_photo = True
            if has_existing_photo and m_the_tt is not None and active.get("V23_5_INSET"):
                # Photo already has its own caption -> place Thẻ thông tin cleanly on the left side
                me_dict["template_popup"] = {
                    "preset": _normalize_photo_crawl_style(tp_id),
                    "text": _strip_md_inline(rhs_tp).strip(" ."),
                    "asset_size_ratio": sz_r,
                    "anchor_side": "left",
                    "coexist_with_photo_card": True,
                }
            else:
                active["_ME_SUBSECTION"] = "press_photo"
                preserve_photo_style = str(me_dict.get("photo_card_style") or "") if me_dict.get("photo_callout_style") else ""
                norm_tp_style = _apply_photo_crawl_metadata(me_dict, preserve_photo_style or tp_id, clean_bt)
                if "ảnh" in low_sub or "200 ok" in low_sub:
                    active["_WANTS_EP_PHOTO"] = True
                m_rhs_tp_plain = re.sub(rf"^.*?\btemplates?\s*:\s*{re.escape(tp_id)}\b(?:\s*\([^)]*\))?\s*:?\s*", "", clean_bt, count=1, flags=re.I).strip(" .")
                if m_rhs_tp_plain and (len(m_rhs_tp_plain) < len(clean_bt)) and (":" not in clean_bt.split(tp_id, 1)[0]) and not m_nd_bt:
                    rhs_tp = m_rhs_tp_plain
                m_qt_tit = re.search(r'(?:với\s*tít|tiêu\s*đề)\s*:?\s*"([^"\n]+)"', rhs_tp, re.I)
                if m_qt_tit:
                    ct_pc = m_qt_tit.group(1).strip()
                    if not active.get("V23_5_INSET"):
                        active["V23_5_INSET"] = {"card_title": ct_pc.upper(), "card_caption": ""}
                else:
                    txt_pc = re.sub(r"\s*kèm\s*ảnh\s*(?:https://[^\s<>\])`\"]+.*$|[A-Za-zÀ-ỹ0-9_ ]+200\s*OK.*$)", "", rhs_tp, flags=re.I).strip(" .")
                    txt_pc = re.sub(r"\s*\bảnh\b\s+[^·\n]*(?:200\s*OK|\.jpg|\.png|\.webp).*$", "", txt_pc, flags=re.I).strip(" .")
                    txt_pc = re.sub(r"https://[^\s<>\])`\",]+", "", txt_pc).strip(" .")
                    txt_pc = re.sub(r"^Bản\s*tin\s*(?:đối\s*ngoại\s*)?", "", txt_pc, flags=re.I).strip(" ·|-")
                    pc_parts = [p.strip() for p in re.split(r"\s*(?:[·|]|:\s+)\s*", txt_pc, maxsplit=1) if p.strip()]
                    default_ct = {
                        "ls_hoso": "HỒ SƠ TƯ LIỆU",
                        "ls_anh": "TƯ LIỆU LỊCH SỬ",
                        "baotn": "TIN BÁO CHÍ",
                        "baonb": "TIÊU ĐIỂM BÁO CHÍ",
                    }.get(norm_tp_style, "TIN ĐỐI NGOẠI")
                    ct_pc = pc_parts[0] if pc_parts else default_ct
                    cap_pc = " · ".join(pc_parts[1:]) if len(pc_parts) > 1 else ""
                    if not active.get("V23_5_INSET"):
                        active["V23_5_INSET"] = {"card_title": ct_pc.upper(), "card_caption": cap_pc}
                me_dict["photo_width_ratio"] = sz_r
                if not preserve_photo_style:
                    me_dict["photo_template_style"] = norm_tp_style
                me_dict["remove_bg"] = False
                if not active.get("IMAGE URL") and _normalize_photo_crawl_style(tp_id) in {"ls_hoso", "baonb", "baotn", "pc_bao"}:
                    fallback_txt = _strip_md_inline(txt_pc if not m_qt_tit else m_qt_tit.group(1)).strip(" .")
                    if fallback_txt:
                        side_fb = "right" if re.search(r"\b(?:bên\s*phải|right)\b", low_sub) else ("left" if re.search(r"\b(?:bên\s*trái|left)\b", low_sub) else "right")
                        me_dict["template_popup"] = {
                            "preset": _normalize_photo_crawl_style(tp_id),
                            "text": fallback_txt,
                            "asset_size_ratio": sz_r,
                            "anchor_side": side_fb,
                            "_photo_fallback": True,
                        }
        elif tp_id in {"thongbao", "yt", "pc_so", "cmt", "cuon_so", "cuon_thang"}:
            has_photo_already = bool(active.get("IMAGE URL") or me_dict.get("photo_card_style"))
            if re.search(r"\b(?:bên\s*phải|right)\b", low_sub):
                side_tp = "right"
            elif re.search(r"\b(?:bên\s*trái|left)\b", low_sub) or has_photo_already:
                side_tp = "left"
            else:
                side_tp = ""
            m_rhs_tp2 = re.sub(rf"^.*?\btemplates?\s*:\s*{re.escape(tp_id)}\b(?:\s*\([^)]*\))?\s*:?\s*", "", clean_bt, count=1, flags=re.I).strip(" .")
            rhs_use_tp = rhs_tp if m_nd_bt else (m_rhs_tp2 if (m_rhs_tp2 and ":" not in clean_bt.split(tp_id, 1)[0]) else rhs_tp)
            m_cmt_qt = re.search(r'với\s*câu\s*hỏi\s*(?:thật\s*)?:?\s*"([^"\n]{6,})"', rhs_use_tp, re.I)
            tp_text_val = _strip_md_inline(m_cmt_qt.group(1) if m_cmt_qt else rhs_use_tp)
            me_dict["template_popup"] = {
                "preset": tp_id,
                "text": tp_text_val,
                "asset_size_ratio": sz_r,
                **({"anchor_side": side_tp} if side_tp else {}),
                **({"coexist_with_photo_card": True} if has_photo_already else {}),
            }
        return True

    # Shot coordinate hint for disambiguating prose (lat, lon) pairs when both |lat|, |lon| <= 90
    _shot_loc_hint_info = _parse_v23_4_location(str(active.get("V23_4_LOCATION") or ""))
    _shot_hint_ll: tuple[float, float] | None = (
        (float(_shot_loc_hint_info["lon"]), float(_shot_loc_hint_info["lat"]))
        if (_shot_loc_hint_info.get("lon") is not None and _shot_loc_hint_info.get("lat") is not None)
        else None
    )

    # Tuyến đường thực tế (real_routing / ln_dashline / ln_pulse / ln_elbow) with arrow-chained waypoints or from/to coords
    _is_line_route_cue = (
        any(k in low_sub for k in ("ln_dashline", "ln_pulse", "ln_elbow"))
        and not re.match(r"^Callout\b", sub_nb, re.I)
        and "call_out:" not in low_sub
        and any(k in low_sub for k in ("nối", "từ ", "->", "<->", "qua ", "dọc "))
    )
    if re.match(r"^Tuyến\s*đường\s*(?:thực\s*tế)?\b[^:\n]*:", sub_nb, re.I) or "real_routing" in low_sub or _is_line_route_cue:
        active["_ME_SUBSECTION"] = ""
        m_mode = re.search(r"\bmode\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        named_matches = list(re.finditer(r"([A-Za-zÀ-ỹ0-9][A-Za-zÀ-ỹ0-9\s.-]{1,36}?)\s*\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)", clean_bt))
        m_from = re.search(r"\bfrom\s*:\s*\[\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]", clean_bt, re.I)
        m_to = re.search(r"\bto\s*:\s*\[\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]", clean_bt, re.I)
        if named_matches and len(named_matches) >= 2:
            pts_ll = [
                _to_lonlat((float(m.group(2)), float(m.group(3))), hint_lonlat=_shot_hint_ll, prose_latlon=True)
                for m in named_matches
            ]
            named_stops = [
                (re.sub(r"^(?:Tuyến|Đường|Trục|Nối|Từ)\s+", "", m.group(1).strip(), flags=re.I), pt)
                for m, pt in zip(named_matches, pts_ll)
            ]
            is_sea_rt = any(k in low_sub for k in ("hải trình", "hàng hải", "biển", "đại dương", "xuồng", "eo biển"))
            is_air_rt = any(k in low_sub for k in ("ngoại giao", "bay", "<->")) and not is_sea_rt
            eff_dir_mode = m_mode.group(1).lower() if m_mode else ("duong_bien" if is_sea_rt else ("duong_bay" if is_air_rt else "oto"))
            me_dict["real_routing_directive"] = {
                "mode": eff_dir_mode,
                "from": pts_ll[0],
                "to": pts_ll[-1],
                "waypoints": pts_ll[1:-1],
                "named_stops": named_stops,
                "color": "amber" if ("vàng cam" in low_sub or "cam" in low_sub or "đỏ" in low_sub or "ln_dashline" in low_sub) else "cyan",
                "dashed": bool("ln_dashline" in low_sub and "ln_pulse" not in low_sub),
            }
            me_dict["real_route"] = " -> ".join(f"{p[0]},{p[1]}" for p in pts_ll)
            return True
        if m_from and m_to:
            pt_a = _to_lonlat((float(m_from.group(1)), float(m_from.group(2))), hint_lonlat=_shot_hint_ll)
            pt_b = _to_lonlat((float(m_to.group(1)), float(m_to.group(2))), hint_lonlat=_shot_hint_ll)
            me_dict["real_routing_directive"] = {
                "mode": (m_mode.group(1).lower() if m_mode else "oto"),
                "from": pt_a,
                "to": pt_b,
                "color": "amber" if ("vàng cam" in low_sub or "cam" in low_sub) else "cyan",
            }
            me_dict["real_route"] = f"{pt_a[0]},{pt_a[1]} -> {pt_b[0]},{pt_b[1]}"
            return True
        rhs_rt = clean_bt.split(":", 1)[1].strip() if (":" in clean_bt and not re.search(r"\(\s*tên\s*:", low_sub)) else clean_bt.strip()
        if rhs_rt:
            is_waterway_rt = bool(
                any(k in low_sub for k in ("dòng chính", "dòng sông", "dọc sông", "hai bờ sông", "sông amazon", "lưu vực", "nhánh sông", "đại dương", "hàng hải", "biển"))
                and not any(k in low_sub for k in ("cao tốc", "đường bộ", "quốc lộ", "br-"))
            )
            eff_rt_mode = m_mode.group(1).lower() if m_mode else ("duong_bien" if is_waterway_rt else "oto")
            me_dict["real_routing_semantic"] = {
                "raw": _strip_md_inline(rhs_rt),
                "mode": eff_rt_mode,
                "color": "amber" if any(k in low_sub for k in ("vàng cam", "vàng", "cam", "đỏ", "hậu cần", "vũ khí", "vận tải", "châu phi", "trục", "cao tốc", "đường bộ", "phá án")) else "cyan",
                "decoy_dashline": bool("ln_dashline" in low_sub and "ln_pulse" not in low_sub),
            }
            if not beat_mode:
                return True
        # Continue only if handled inline elsewhere

    # Model 3D .GLB / Phương tiện / bare moving GLB slug ("Chạy `mo-hinh-tau-cao-toc` dọc tuyến hầm...")
    if (
        re.match(r"^(?:Model\s*3D|Phương\s*tiện)\b[^:\n]*:", sub_nb, re.I)
        or "them_file_3d" in low_sub
        or re.match(r"^`?(?:mo-hinh-tau-cao-toc|tau-cho-hang|may-bay-phan-luc|o-to-con|xe-buyt|xe-container|may-xuc|xe-tang)`?\b", sub_nb, re.I)
    ):
        active["_ME_SUBSECTION"] = ""
        rhs = sub_nb.split(":", 1)[1] if (":" in sub_nb and not sub_nb.lstrip().startswith("`")) else sub_nb
        moving_glb_slugs = frozenset({
            "may-bay-phan-luc",
            "o-to-con",
            "xe-buyt",
            "xe-container",
            "may-xuc",
            "mo-hinh-tau-cao-toc",
            "tau-cho-hang",
            "xe-tang",
        })
        tok_matches = list(re.finditer(r"`([a-z0-9][a-z0-9_-]{2,})`", rhs, re.I))
        skip_toks = {"glb", "fbx", "obj", "them_file_3d", "doi_tuong", "tien_ich", "heading_lock", "tangent_screen_bearing", "asset_size_ratio"}
        seen_toks: list[tuple[int, int, str]] = [
            (m.start(), m.end(), m.group(1).strip().lower())
            for m in tok_matches
            if m.group(1).strip().lower() not in skip_toks
        ]
        m_util_split = re.search(r"\+\s*`?(?:tien_ich|tiện\s*ích|Radar|Ghim|Tâm\s*ngắm|Huy\s*hiệu)\b", rhs, re.I)
        m_wx_split = re.search(r"\+\s*(?:\*\*)?Thời\s*tiết(?:\*\*)?\s*:", rhs, re.I)
        obj_ends = [len(rhs)]
        if m_util_split:
            obj_ends.append(m_util_split.start())
        if m_wx_split:
            obj_ends.append(m_wx_split.start())
        obj_limit = min(obj_ends)
        _on_bridge_or_tunnel_m = bool(re.search(r"\b(?:cau-day-vang|trên\s*cầu|cầu\s*dây\s*văng|hầm|đường\s*băng)\b", low_sub))
        _is_open_sea_m = bool(re.search(r"\b(?:eo\s*biển|vượt\s*biển|mặt\s*biển|đại\s*dương|biển\s*đông|hàng\s*hải)\b", low_sub)) and not _on_bridge_or_tunnel_m
        for ti, (st_pos, _en_pos, tl) in enumerate(seen_toks):
            if st_pos >= obj_limit:
                continue
            next_pos = seen_toks[ti + 1][0] if (ti + 1 < len(seen_toks) and seen_toks[ti + 1][0] < obj_limit) else obj_limit
            local_seg_raw = rhs[st_pos:next_pos]
            local_seg = local_seg_raw.casefold()
            if tl in _RAW_DOI_TUONG_KIND_TO_3D:
                aid = _RAW_DOI_TUONG_KIND_TO_3D[tl]
                is_moving = aid not in _STATIC_TERRAIN_3D_IDS
            elif "-" in tl or tl in moving_glb_slugs:
                aid = "tau_cao_toc" if (tl == "mo-hinh-tau-cao-toc" and _is_open_sea_m) else tl
                is_moving = (
                    (tl in moving_glb_slugs)
                    or ("bay dọc" in local_seg)
                    or ("bay vòng" in local_seg)
                    or ("bay xuôi" in local_seg)
                    or ("chuyển hướng" in local_seg)
                    or ("di chuyển" in local_seg)
                    or ("dọc tuyến" in local_seg)
                    or ("heading_lock" in local_seg)
                    or ("bám trục" in local_seg)
                )
            else:
                continue
            sz_r = _extract_asset_size_ratio(local_seg_raw)
            entry_3d: dict[str, Any] = {
                "asset_id": aid,
                "stationary": not is_moving,
                "sun_directional_shadow": True,
                **({"illustrative_model": True} if not is_moving else {}),
                **({"route_source": "bridge_or_tunnel_deck", "surface_verified": True} if (_on_bridge_or_tunnel_m and aid in {"mo-hinh-tau-cao-toc", "o-to-con", "xe-buyt", "xe-container"}) else {}),
                **({"route_source": "hydrography_spline", "surface_verified": True} if (_is_open_sea_m and aid in {"tau-cho-hang", "tau_cao_toc"}) else {}),
                **({"asset_size_ratio": sz_r} if sz_r is not None else {}),
            }
            m_ll = re.search(r"\(\s*([-+]?\d+\.\d+)\s*,\s*([-+]?\d+\.\d+)\s*\)", local_seg_raw)
            if m_ll:
                pt_ll = _to_lonlat((float(m_ll.group(1)), float(m_ll.group(2))), hint_lonlat=_shot_hint_ll, prose_latlon=True)
                entry_3d["lon"], entry_3d["lat"] = float(pt_ll[0]), float(pt_ll[1])
            if is_moving and (
                "heading_lock" in low_sub
                or "tangent" in low_sub
                or "trục" in local_seg
                or "tuyến" in local_seg
                or "đường cong" in local_seg
                or "bay dọc" in local_seg
                or "bay vòng" in local_seg
                or "bay xuôi" in local_seg
                or "di chuyển" in local_seg
                or "neo tại" in local_seg
                or "chuyển hướng" in local_seg
                or "heading_lock" in local_seg
                or "tangent" in local_seg
            ):
                entry_3d["heading_lock"] = "tangent_screen_bearing"
            if is_moving and ("viền sáng" in low_sub or any(k in aid for k in ("may-bay", "may_bay", "tiem_kich", "jet", "uav"))):
                entry_3d["rim_glow"] = True
            if is_moving:
                if "xếp hàng" in local_seg or "dừng chờ" in local_seg or "dừng kẹt" in local_seg or "mắc kẹt" in local_seg:
                    entry_3d["formation"] = "queue_line"
                if any(w in local_seg for w in ("bệ phóng", "trận địa", "trên bờ", "từ bờ", "khai hỏa", "bắn ra")):
                    entry_3d["placement_hint"] = "coastal_launcher"
                elif any(w in local_seg for w in ("mục tiêu", "ngoài khơi", "giả định", "cách bờ", "biển đông")):
                    entry_3d["placement_hint"] = "offshore_target"
                elif "neo tại" in local_seg or "neo đậu" in local_seg or "bến cảng" in local_seg:
                    entry_3d["placement_hint"] = "berthed_pair"
                elif "đông sang tây" in local_seg or "sang tây" in local_seg:
                    entry_3d["placement_hint"] = "east_to_west"
                elif "bay vòng" in local_seg or "chuyển hướng" in local_seg:
                    entry_3d["placement_hint"] = "curved_diversion"
                elif "phía tây" in local_seg or "vịnh ba tư" in local_seg:
                    entry_3d["placement_hint"] = "west_gulf"
                elif "phía đông" in local_seg or "vịnh oman" in local_seg:
                    entry_3d["placement_hint"] = "east_exit"
                elif "tuần tra" in local_seg or "dọc đảo" in local_seg:
                    entry_3d["placement_hint"] = "patrol_arc"
                elif "dọc bờ" in local_seg or "bờ biển" in local_seg:
                    entry_3d["placement_hint"] = "coastal_patrol"
                elif "trục bắc" in local_seg or "dọc trục bắc" in local_seg:
                    entry_3d["placement_hint"] = "north_corridor"
                elif "xuôi trục nam" in local_seg or "trục nam" in local_seg or "hướng nam" in local_seg or "xuống phía nam" in local_seg:
                    entry_3d["placement_hint"] = "south_corridor"
                elif "hạ cánh" in local_seg or "cất cánh" in local_seg or "đường băng" in local_seg:
                    entry_3d["placement_hint"] = "runway_approach"
            if not is_moving:
                if "sườn phải" in local_seg:
                    entry_3d["placement_hint"] = "right_flank"
                elif "bờ bắc" in local_seg or "phía bắc" in local_seg:
                    entry_3d["placement_hint"] = "north_bank"
                elif "khóa ngang đầu cầu" in local_seg or "đầu cầu" in local_seg:
                    entry_3d["placement_hint"] = "bridge_blockade"
                elif "cầu" in local_seg or "sông" in local_seg:
                    entry_3d["placement_hint"] = "river_bridge"
                elif "bên trái" in local_seg or "lệch trái" in local_seg or "nhà triển lãm" in local_seg:
                    entry_3d["placement_hint"] = "left_terminal"
                elif "lục quân" in local_seg:
                    entry_3d["placement_hint"] = "army_zone"
            m_cnt = re.search(r"\b([1-4])\s*chiếc\b", local_seg, re.I)
            cnt_n = int(m_cnt.group(1)) if m_cnt else 1
            for _ in range(cnt_n):
                me_dict.setdefault("moving_objects_3d", []).append(dict(entry_3d))
        if len(me_dict.get("moving_objects_3d") or []) > 2:
            me_dict["allow_formation"] = True
        if m_wx_split:
            wx_end = m_util_split.start() if (m_util_split and m_util_split.start() > m_wx_split.start()) else len(rhs)
            _ingest_weather_rhs(me_dict, rhs[m_wx_split.end():wx_end])
        if m_util_split or "radar" in low_sub or "ghim" in low_sub or "tien_ich" in low_sub:
            util_tail = rhs[m_util_split.start():] if m_util_split else rhs
            _parse_raw_tien_ich_line(me_dict, util_tail)
        return True

    # Đối tượng / Đối tượng 3D (doi_tuong) — also handles `.GLB` slugs & inline Tiện ích / Thời tiết clauses
    if re.match(r"^Đối\s*tượng(?:\s*(?:3D|bay))?\b(?:\s*[:(]|\s+`[A-Za-z0-9_-]+`)", sub_nb, re.I) or "doi_tuong" in low_sub:
        active["_ME_SUBSECTION"] = ""
        rhs_dt = sub_nb.split(":", 1)[1] if ":" in sub_nb else sub_nb
        dt_part = re.split(r"kết\s*hợp\s*Tiện\s*ích|\bTiện\s*ích\s*\(|\+\s*Thời\s*tiết\s*:", rhs_dt, maxsplit=1, flags=re.I)[0]
        bt_tokens = [tok.strip().lower() for tok in re.findall(r"`([A-Za-z0-9_-]+)`", dt_part)]
        _moving_glb_dt = frozenset({"may-bay-phan-luc", "o-to-con", "xe-buyt", "xe-container", "may-xuc", "mo-hinh-tau-cao-toc", "tau-cho-hang", "xe-tang"})
        mapped_items: list[tuple[str, bool]] = []
        for tok in bt_tokens:
            if tok in _RAW_DOI_TUONG_KIND_TO_3D:
                m_aid = _RAW_DOI_TUONG_KIND_TO_3D[tok]
                mapped_items.append((m_aid, m_aid in _STATIC_TERRAIN_3D_IDS))
            elif "-" in tok or tok in _moving_glb_dt:
                is_mov = (tok in _moving_glb_dt) and not bool(re.search(r"\b(?:cố\s*định|đặt|neo)\b", dt_part, re.I) and not re.search(r"\b(?:chạy|bay|di\s*chuyển|dọc)\b", dt_part, re.I))
                mapped_items.append((tok, not is_mov))
        if mapped_items:
            sz_r = _extract_asset_size_ratio(dt_part)
            is_convoy = bool("nối đuôi" in dt_part.casefold())
            is_pincer = bool(re.search(r"hai\s*hướng|tây\s*và\s*đông|khép\s*vào|gọng\s*kìm", dt_part, re.I))
            count_2 = bool(re.search(r"\b2\s*chiếc\b", dt_part, re.I))
            for aid, is_stat_dt in mapped_items:
                entry: dict[str, Any] = {
                    "asset_id": aid,
                    "stationary": is_stat_dt,
                    "sun_directional_shadow": True,
                    **({"illustrative_model": True} if is_stat_dt else {}),
                    **({"asset_size_ratio": sz_r} if sz_r is not None else {}),
                    **({"formation": "pincer_converge"} if is_pincer else ({"formation": "column_convoy"} if is_convoy else {})),
                }
                if not is_stat_dt and ("heading_lock" in low_sub or "tangent" in low_sub or "bay" in low_sub or "dọc" in low_sub or "trục" in low_sub or is_convoy or is_pincer):
                    entry["heading_lock"] = "tangent_screen_bearing"
                if "viền sáng" in low_sub or any(k in aid for k in ("may_bay", "may-bay", "tiem_kich", "jet", "uav", "vet_nut", "crack")):
                    entry["rim_glow"] = True
                me_dict.setdefault("moving_objects_3d", []).append(entry)
                if count_2 and len(mapped_items) == 1:
                    me_dict["moving_objects_3d"].append(dict(entry))
        if len(me_dict.get("moving_objects_3d") or []) > 2:
            me_dict["allow_formation"] = True
        m_dt_wx = re.search(r"\+\s*Thời\s*tiết\s*:\s*(.+)$", rhs_dt, re.I)
        if m_dt_wx:
            _ingest_weather_rhs(me_dict, m_dt_wx.group(1))
        if "tien_ich" in low_sub or "tiện ích" in low_sub:
            tail_ti = re.split(r"(?:kết\s*hợp\s*Tiện\s*ích|\bTiện\s*ích)(?:\s*\([^)]*\))?\s*:", rhs_dt, maxsplit=1, flags=re.I)
            if len(tail_ti) > 1:
                _parse_raw_tien_ich_line(me_dict, tail_ti[1])
        return True

    # Hiệu ứng chữ / Hiệu ứng động / Hiệu ứng thời tiết 3D under Lớp phủ & Edit
    if re.match(r"^Hiệu\s*ứng\s*(?:động(?:\s*&\s*chữ)?|chữ|thời\s*tiết(?:\s*3D)?)\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        rhs_fx = sub_nb.split(":", 1)[1]
        for tok in re.findall(r"`([A-Za-z0-9_]+)`", rhs_fx):
            tl = tok.strip().lower()
            if tl in _RAW_TEXT_FX_MAP:
                me_dict["text_fx"] = _RAW_TEXT_FX_MAP[tl]
            elif tl in _RAW_MOTION_FX_MAP:
                mfx_id = _RAW_MOTION_FX_MAP[tl]
                if mfx_id not in me_dict.get("active_motion_fx", []):
                    me_dict.setdefault("active_motion_fx", []).append(mfx_id)
        if re.search(r"\b(?:thời\s*tiết|mây|mưa|sóng\s*biển|sương\s*mù|sấm\s*sét|lốc\s*xoáy|cháy)\b", low_sub):
            if _ingest_weather_rhs(me_dict, rhs_fx):
                for w_ent in me_dict.get("weather_directives") or []:
                    if isinstance(w_ent, dict):
                        w_ent["_beat_weather"] = True
                        if w_ent.get("preset") == "may_troi":
                            w_ent["_require_narration_cue"] = True
                        elif w_ent.get("preset") == "song_bien":
                            w_ent["surface"] = "water"
        return True

    # Icon nét vẽ (icon_net_ve / net-ghim-ban-do) — must run before `utilities` subsection captures it
    if re.match(r"^Icon\s*nét\s*vẽ\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        m_fx_slug = re.search(r"/assets/fx3d/([a-z0-9_-]+)(?:\.[a-z0-9]+)?", clean_bt, re.I)
        v_slug = m_fx_slug.group(1).strip().lower() if m_fx_slug else "net-ghim-ban-do"
        me_dict.setdefault("pin_directives", []).append({
            "preset": "icon_net_ve",
            "variant": v_slug,
            "label": "",
            "anchor_hint": "hanoi_center" if ("hà nội" in low_sub or "ha noi" in low_sub) else "",
        })
        return True

    # Tiện ích / Ghim (tien_ich) — supports single-line and multi-line sub-bullets
    if re.match(r"^(?:Tiện\s*ích|Ghim)\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = "utilities"
        rhs_u = sub_nb.split(":", 1)[1].strip()
        if rhs_u:
            _parse_raw_tien_ich_line(me_dict, rhs_u)
        return True

    if sub_sec == "utilities":
        if _parse_raw_tien_ich_line(me_dict, sub_nb):
            return True
        active["_ME_SUBSECTION"] = ""

    # Thời tiết (thoi_tiet) — supports single or "+" compound layers (e.g. Mây + Cháy, Dòng sông, Sương mù)
    if re.match(r"^Thời\s*tiết\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        _ingest_weather_rhs(me_dict, sub_nb.split(":", 1)[1])
        return True

    # Âm thanh (am_thanh / SFX) with /sfx/SFX132/.../*.wav, bare *.wav stems, or backticked SFX stems (`Deep_Thump`, `Page_Flip`)
    if re.match(r"^(?:Âm\s*thanh|SFX)\b[^:\n]*:", sub_nb, re.I):
        active["_ME_SUBSECTION"] = ""
        rhs_sfx = sub_nb.split(":", 1)[1]
        cues: list[str] = []
        wav_candidates = list(re.findall(r"/sfx/[^`\s,;]+", rhs_sfx, re.I))
        for m_bw in re.findall(r"\b([A-Za-z0-9_]+\.wav)\b", rhs_sfx, re.I):
            wav_candidates.append(m_bw)
        for tok in re.findall(r"`([A-Za-z0-9_.-]+)`", rhs_sfx):
            tok_clean = tok.strip(" .")
            if tok_clean.lower() not in {"am_thanh", "sfx"} and any(c.isalpha() for c in tok_clean):
                wav_candidates.append(tok_clean)
        for s_path in wav_candidates:
            stem = Path(s_path.strip(" .")).stem.lower()
            mapped = ""
            for needles, target_sfx in _RAW_SFX132_MAP:
                if any(nd in stem for nd in needles):
                    mapped = target_sfx
                    break
            if not mapped:
                if "whoosh" in stem or "whoosh" in rhs_sfx.lower() or "dive" in stem or "flyby" in stem:
                    mapped = "whoosh"
                elif "pass" in stem or "jet" in stem or "engine" in stem:
                    mapped = "aircraft_hum"
                elif "beep" in stem or "alert" in stem or "sonar" in stem or "radar" in stem:
                    mapped = "radar_ping"
                elif "sweep" in stem or "scan" in stem or "unlock" in stem:
                    mapped = "data_hum"
                elif "slide" in stem or "card" in stem:
                    mapped = "type_tick"
                elif "thump" in stem or "drop" in stem or "impact" in stem or "lock" in stem:
                    mapped = "sub_boom"
                elif "rise" in stem or "swell" in stem or "pressure" in stem:
                    mapped = "riser_whoosh"
            final_cue = mapped or stem
            if final_cue and final_cue not in cues:
                cues.append(final_cue)
        if cues:
            prev_sfx = [x.strip() for x in str(active.get("SFX") or "").split(",") if x.strip()]
            merged_cues = list(dict.fromkeys([*prev_sfx, *cues]))
            active["SFX"] = ", ".join(merged_cues)
            me_dict["sound_fx"] = merged_cues
        return True

    # 1. Embedded Inset photo bullet: **Ảnh Inset...:** <url> · Tiêu đề: <T> · Caption: <C>
    m_ins = re.match(r"^(?:\*\*)?(?:Ảnh|Anh)\s*Inset(?:\s*\([^)]*\))?(?:\*\*)?\s*:?\s*(.*)$", sub, re.I)
    if m_ins:
        rest = m_ins.group(1).strip()
        m_u = re.search(r"https://[^\s<>\])`\"]+", rest, re.I)
        if m_u:
            active["IMAGE URL"] = _clean_script_url(m_u.group(0))
            rest_meta = re.sub(r"https://[^\s<>\])`\"]+", "", rest, count=1).strip(" ·|-`")
        else:
            rest_meta = rest
        ins_spec = _parse_v23_5_inset(rest_meta)
        if ins_spec:
            active["V23_5_INSET"] = ins_spec
        return True

    # Any other sub-bullet carrying a verified photo URL (e.g. callout_kinh_lup + media_tools)
    m_any_url = re.search(r"https://[^\s<>\])`\"]+", sub, re.I)
    if m_any_url and not active.get("IMAGE URL"):
        active["IMAGE URL"] = _clean_script_url(m_any_url.group(0))

    if re.search(r"\bintro_preset\s*:", low_sub):
        m_ip = re.search(r"\bintro_preset\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_ip:
            me_dict["intro_preset"] = m_ip.group(1).strip().lower()
        return True

    if "country_flag_mode" in low_sub:
        m_fm = re.search(r"country_flag_mode\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_fm:
            fm = m_fm.group(1).strip().lower()
            me_dict["flag_mode"] = fm
            me_dict.setdefault("flag_modes", []).append(fm)
            if fm == "attach_country":
                iso_cands = [
                    tok for tok in re.findall(r"`([A-Z]{3})`", sub)
                    if tok not in {"MAX", "PRO", "FPS"}
                ]
                if iso_cands:
                    me_dict["attach_countries"] = list(dict.fromkeys(iso_cands))
            if fm == "pin_flag":
                me_dict["enable_pin_flag"] = True
        if "moving_flag" in low_sub:
            me_dict["enable_moving_flag"] = True
            me_dict.setdefault("flag_modes", []).append("moving_flag")
        return True

    if "moving_objects_3d" in low_sub:
        m_list = re.search(r"moving_objects_3d\s*:\s*\[([^\]]+)\]", clean_bt, re.I)
        if m_list:
            ids = [tok.strip().strip("'\"").lower() for tok in m_list.group(1).split(",") if tok.strip().strip("'\"")]
            me_dict.setdefault("moving_objects_3d", []).extend(
                {"asset_id": aid, "sun_directional_shadow": True} for aid in ids if aid
            )
        if "mui_ten" in low_sub:
            me_dict["enable_3d_arrows"] = True
        return True

    if "kinetic_text_preset" in low_sub:
        m_kt = re.search(r"kinetic_text_preset\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_kt:
            me_dict["text_fx"] = m_kt.group(1).strip().lower()
        if "→" in sub or "->" in sub:
            rhs = re.split(r"→|->", sub, maxsplit=1)[1].strip()
            # Keep bold headline segment before explanatory parenthetical notes
            m_b = re.match(r"^\*\*([^*]+)\*\*", rhs)
            hl_raw = m_b.group(1) if m_b else re.sub(r"\([^)]*\)\s*$", "", rhs)
            hl_clean = _strip_md_inline(hl_raw).strip(" \"'.")
            if hl_clean:
                active["POPUP"] = hl_clean
        return True

    if re.match(r"^`?sfx`?\s*:", low_sub):
        cues = [
            tok.strip().lower()
            for tok in re.findall(r'["`]([A-Za-z0-9_.-]+)["`]', sub)
            if tok.strip().lower() != "sfx" and any(ch.isalpha() for ch in tok)
        ]
        if cues:
            active["SFX"] = ", ".join(dict.fromkeys(cues))
            me_dict.setdefault("sound_fx", []).extend(dict.fromkeys(cues))
        return True

    if "auto_zoning" in low_sub:
        m_c = re.search(r"country\s*:\s*([A-Za-z]{2,3})", clean_bt, re.I)
        m_lvl = re.search(r"admin_level\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        m_leg = re.search(r"legacy_vn_2025\s*:\s*(true|false)", clean_bt, re.I)
        me_dict["auto_zoning_directive"] = {
            "country": (m_c.group(1).upper() if m_c else "VNM"),
            "admin_level": (m_lvl.group(1).lower() if m_lvl else "country"),
            "legacy_vn_2025": (m_leg.group(1).lower() == "true" if m_leg else False),
        }
        if "hoàng sa" in low_sub or "trường sa" in low_sub:
            active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
        return True

    if "real_routing" in low_sub and not (beat_mode or ".glb" in low_sub):
        m_mode = re.search(r"\bmode\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        m_from = re.search(r"\bfrom\s*:\s*\[\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]", clean_bt, re.I)
        m_to = re.search(r"\bto\s*:\s*\[\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]", clean_bt, re.I)
        if m_from and m_to:
            pt_a = _to_lonlat((float(m_from.group(1)), float(m_from.group(2))))
            pt_b = _to_lonlat((float(m_to.group(1)), float(m_to.group(2))))
            me_dict["real_routing_directive"] = {
                "mode": (m_mode.group(1).lower() if m_mode else "oto"),
                "from": pt_a,
                "to": pt_b,
            }
            me_dict["real_route"] = f"{pt_a[0]},{pt_a[1]} -> {pt_b[0]},{pt_b[1]}"
        return True

    if "poi_distance_pin" in low_sub:
        rhs = clean_bt.split(":", 1)[1].strip(" .`") if ":" in clean_bt else clean_bt
        me_dict["poi_distance_pin"] = _strip_md_inline(rhs)
        return True

    if "zoning_glow" in low_sub:
        m_ns = re.search(r"nested_subzones\s*:\s*(\d+)", clean_bt, re.I)
        me_dict["zoning_glow"] = {
            "enabled": True,
            "nested_subzones": int(m_ns.group(1)) if m_ns else 0,
            "raw": _strip_md_inline(clean_bt),
        }
        if not beat_mode:
            return True

    if "marker_toa_nha_3d" in low_sub or "ghim_bang_ten" in low_sub:
        pins_dir = me_dict.setdefault("pin_directives", [])
        if "marker_toa_nha_3d" in low_sub:
            m_cnt = re.search(r"marker_toa_nha_3d\s*:\s*(\d+)", clean_bt, re.I)
            cnt = max(1, min(3, int(m_cnt.group(1)) if m_cnt else 2))
            pins_dir.append({"preset": "marker_toa_nha_3d", "count": cnt})
            me_dict.setdefault("pin_preset", "marker_toa_nha_3d")
        if "ghim_bang_ten" in low_sub:
            m_gb = re.search(r"ghim_bang_ten`?\s*:\s*`([^`\n]+)`", sub, re.I)
            if not m_gb:
                m_gb = re.search(r"ghim_bang_ten`?\s*:\s*([^`\n]+)", sub, re.I)
            gb_lbl = _strip_md_inline(m_gb.group(1)).strip(" .*") if m_gb else ""
            pins_dir.append({"preset": "ghim_bang_ten", "label": gb_lbl})
            me_dict["pin_preset"] = "ghim_bang_ten"
        return True

    if "motion_fx" in low_sub:
        m_fx = re.search(r"motion_fx\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_fx:
            me_dict.setdefault("active_motion_fx", []).append(m_fx.group(1).strip().lower())
        return True

    if "pin_preset" in low_sub:
        pins_dir = me_dict.setdefault("pin_directives", [])
        parts_plus = []
        _buf, _depth = [], 0
        for _ch in sub:
            if _ch == "(":
                _depth += 1
            elif _ch == ")" and _depth > 0:
                _depth -= 1
            elif _ch == "+" and _depth == 0:
                parts_plus.append("".join(_buf).strip())
                _buf = []
                continue
            _buf.append(_ch)
        if _buf:
            parts_plus.append("".join(_buf).strip())
        if not parts_plus:
            parts_plus = [sub.strip()]
        try:
            from engine.editor_nhieuchuyen.mapeffect_engine.pins_and_markers import PIN_PRESET_CATALOG
            _valid_pin_ids = set(PIN_PRESET_CATALOG.keys())
        except Exception:
            _valid_pin_ids = set()
        pr_id = ""
        m_pp = re.search(r"pin_preset\s*`?\s*:\s*`?([A-Za-z0-9_]+)`?(.*)", parts_plus[0], re.I)
        if m_pp:
            pr_id = m_pp.group(1).strip().lower()
            rest_pp = m_pp.group(2)
            bt_lbls = re.findall(r"`([^`]+)`", rest_pp)
            lbl_cand = ""
            for bt_l in bt_lbls:
                if (
                    any(ch.isupper() or ch.isdigit() for ch in bt_l)
                    and not re.match(r"^(?:zoom|m²)", bt_l, re.I)
                    and not (re.search(r"\bm²\b", bt_l, re.I) and not any(ch.isupper() for ch in re.sub(r"\bm²\b", "", bt_l, flags=re.I)))
                ):
                    lbl_cand = bt_l.strip()
            pins_dir.append({"preset": pr_id, "label": lbl_cand, "raw": _strip_md_inline(rest_pp)})
            me_dict["pin_preset"] = pr_id
        for extra_p in parts_plus[1:]:
            m_ep = re.search(r"^\s*`?([a-z][a-z0-9_]+)`?(?:\s*\(([^)]+)\))?(.*)", extra_p, re.I)
            if not m_ep:
                continue
            ep_id = m_ep.group(1).lower()
            if ep_id == pr_id:
                continue
            if _valid_pin_ids and ep_id not in _valid_pin_ids and "_" not in ep_id:
                continue
            extra_lbl = _strip_md_inline(m_ep.group(2) or "")
            bt_ex = re.findall(r"`([^`]+)`", (m_ep.group(2) or "") + " " + (m_ep.group(3) or ""))
            for bt_l in bt_ex:
                if any(ch.isupper() or ch.isdigit() for ch in bt_l) and not re.match(r"^(?:zoom|m²)", bt_l, re.I):
                    extra_lbl = bt_l.strip()
            pins_dir.append({
                "preset": ep_id,
                "label": extra_lbl,
            })
        return True

    if "geo_locked_weather" in low_sub:
        m_wt = re.search(r"\btype\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        m_wm = re.search(r"\bmode\s*:\s*([A-Za-z0-9_]+)", clean_bt, re.I)
        if m_wt:
            me_dict["weather_preset"] = m_wt.group(1).strip().lower()
        if m_wm:
            wm = m_wm.group(1).strip().lower()
            me_dict["weather_mode"] = {"polygon_area": "polygon", "circle_radius": "circle", "point": "point"}.get(wm, "circle")
        return True

    if "callout_preset" in low_sub:
        m_co = re.search(r"callout_preset\s*`?\s*:\s*`?([A-Za-z0-9_]+)`?", sub, re.I)
        if m_co:
            me_dict["callout_preset"] = m_co.group(1).strip().lower()
        if "remove_bg" in low_sub:
            me_dict["remove_bg"] = {"method": "auto", "preserve_thin_structures": True}
        if "optical_flow_track" in low_sub:
            me_dict["optical_flow_track"] = True
        m_ct = re.search(r"Tiêu\s*đề\s*:\s*`?([^`\n)]+)`?", sub, re.I)
        if m_ct:
            me_dict["callout_title"] = _strip_md_inline(m_ct.group(1)).strip(" .")
        return True

    if "icon_net_ve" in low_sub or re.search(r"\bicon\s*(?:động|dong)\b", low_sub):
        split_tok = "icon_net_ve" if "icon_net_ve" in low_sub else re.search(r"icon\s*(?:động|dong)", sub, re.I).group(0)
        rhs = re.sub(r"^`?\s*(?:\([^)]*\))?\s*:?", "", sub.split(split_tok, 1)[1])
        tokens = [tok.strip() for tok in re.findall(r"`([^`]+)`", rhs) if tok.strip()]
        if "icon_net_ve" in low_sub:
            if tokens:
                me_dict["stroke_icon_labels"] = tokens
        else:
            if tokens:
                me_dict.setdefault("stroke_icon_names", []).extend(t for t in tokens if t not in me_dict.get("stroke_icon_names", []))
        if not beat_mode:
            return True

    if "radar_coverage" in low_sub:
        m_r = re.search(r"(\d+(?:\.\d+)?)\s*km\b", clean_bt, re.I)
        r_km = float(m_r.group(1)) if m_r else 180.0
        me_dict["radar_radius_km"] = r_km
        me_dict["radar_coverage"] = f"{int(r_km)} km"
        return True

    if "chart_on_map" in low_sub:
        m_ct = re.search(r"\b(bieu_do_cot|bieu_do_ngang|bieu_do_duong|bieu_do_tron|column|horizontal_bar|line|donut)\b", clean_bt, re.I)
        ct_raw = (m_ct.group(1).lower() if m_ct else "bieu_do_cot")
        ct_map = {"bieu_do_cot": "column", "bieu_do_ngang": "horizontal_bar", "bieu_do_duong": "line", "bieu_do_tron": "donut"}
        rows: list[dict[str, Any]] = []
        colors = ("cyan", "amber", "gold", "green")
        for tok in re.findall(r"`([^`]+)`", sub):
            if tok.strip().lower() in {"chart_on_map", ct_raw}:
                continue
            m_row = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s+(.+?)\s*$", tok)
            if m_row:
                rows.append({
                    "value": float(m_row.group(1).replace(".", "").replace(",", ".")),
                    "label": _strip_md_inline(m_row.group(2)).upper(),
                    "color": colors[len(rows) % len(colors)],
                })
        me_dict["chart_spec"] = {
            "chart_type": ct_map.get(ct_raw, ct_raw),
            "title": "",
            "rows": rows,
        }
        return True

    if beat_mode:
        handled_beat = False
        if re.search(r"\bcờ\b", low_sub):
            valid_iso3_set = set(_ISO2_TO_ISO3_SCRIPT.values())
            cand_isos: list[str] = []
            for m_iso in re.finditer(r"`([A-Za-z]{2,3})`|\bcờ\s+([A-Za-z]{2})\b", sub, re.I):
                tok_i = (m_iso.group(1) or m_iso.group(2) or "").strip()
                iso_n = _normalize_iso_token(tok_i)
                if iso_n and (len(tok_i) == 2 or iso_n in valid_iso3_set) and iso_n not in cand_isos:
                    cand_isos.append(iso_n)
            if cand_isos:
                att = list(me_dict.get("attach_countries") or [])
                for iso_n in cand_isos:
                    if iso_n not in att:
                        att.append(iso_n)
                me_dict["attach_countries"] = att
                me_dict["flag_mode"] = "attach_country"
                if "attach_country" not in me_dict.setdefault("flag_modes", []):
                    me_dict["flag_modes"].append("attach_country")
                handled_beat = True
        if "zoning_glow" in low_sub:
            me_dict["zoning_glow"] = {
                "enabled": True,
                "nested_subzones": 0,
                "raw": _strip_md_inline(clean_bt),
            }
            handled_beat = True
        _moving_slug_set = frozenset({"may-bay-phan-luc", "o-to-con", "xe-buyt", "xe-container", "may-xuc", "mo-hinh-tau-cao-toc", "tau-cho-hang"})
        _has_motion_verb = bool(re.search(r"\b(?:chạy|tiến|băng|vượt|rời|lăn|bay|dọc)\b", low_sub))
        _is_static_verb = (
            bool(re.search(r"\b(?:đứng|dừng|bên\s*bờ|cố\s*định|giả\s*định)\b", low_sub) or re.search(r"\bđang\s*neo\b", low_sub))
            and not _has_motion_verb
        )
        _on_bridge_or_tunnel = bool(re.search(r"\b(?:cau-day-vang|trên\s*cầu|cầu\s*dây\s*văng|hầm|đường\s*băng)\b", low_sub))
        for m_glb_b in re.finditer(r"\.glb\s+([a-z0-9][a-z0-9_-]{2,})|([a-z0-9][a-z0-9_-]{2,})\.glb\b", clean_bt, re.I):
            slug_b = (m_glb_b.group(1) or m_glb_b.group(2) or "").strip().lower()
            if not slug_b:
                continue
            pre_ctx = clean_bt[max(0, m_glb_b.start() - 10):m_glb_b.start()]
            m_pre_cnt = re.search(r"\b([2-4])\s*$", pre_ctx)
            cnt_glb_b = int(m_pre_cnt.group(1)) if m_pre_cnt else 1
            is_open_sea = bool(re.search(r"\b(?:eo\s*biển|vượt\s*biển|mặt\s*biển|đại\s*dương|hai\s*bờ\s*sông)\b", low_sub)) and not bool(re.search(r"\b(?:cầu|hầm|đường\s*sắt|railway)\b", low_sub))
            extra_route_kw: dict[str, Any] = {}
            if slug_b == "mo-hinh-tau-cao-toc":
                if is_open_sea:
                    slug_b = "tau_cao_toc"
                elif _on_bridge_or_tunnel:
                    extra_route_kw = {"route_source": "bridge_or_tunnel_deck", "surface_verified": True}
            elif slug_b == "tau-cho-hang" and is_open_sea:
                extra_route_kw = {"route_source": "hydrography_spline", "surface_verified": True}
            elif _on_bridge_or_tunnel and slug_b in {"o-to-con", "xe-buyt", "xe-container"}:
                extra_route_kw = {"route_source": "bridge_or_tunnel_deck", "surface_verified": True}
            sz_b = _extract_asset_size_ratio(sub_nb)
            existing_ids = {str(m.get("asset_id") or "").lower() for m in (me_dict.get("moving_objects_3d") or []) if isinstance(m, dict)}
            if slug_b not in existing_ids:
                is_moving_b = (slug_b in _moving_slug_set or slug_b == "tau_cao_toc") and not _is_static_verb
                for _k_cnt in range(cnt_glb_b):
                    me_dict.setdefault("moving_objects_3d", []).append({
                        "asset_id": slug_b,
                        "stationary": not is_moving_b,
                        **({"heading_lock": "tangent_screen_bearing"} if is_moving_b else {"illustrative_model": True, "sun_directional_shadow": True}),
                        **extra_route_kw,
                        **({"asset_size_ratio": sz_b} if sz_b is not None else {}),
                    })
            handled_beat = True
        for m_bt_d in re.finditer(r"`([a-z0-9_-]+)`", sub, re.I):
            tok_d = m_bt_d.group(1).strip().lower()
            if tok_d not in _RAW_DOI_TUONG_KIND_TO_3D:
                continue
            mapped_d = _RAW_DOI_TUONG_KIND_TO_3D[tok_d]
            keep_slug_d = tok_d if tok_d in {"crackwhite", "crackwall", "snowmountain", "hourglass", "warning", "flame", "ruins"} else mapped_d
            is_stat_d = mapped_d in _STATIC_TERRAIN_3D_IDS
            existing_ids = {str(m.get("asset_id") or "").lower() for m in (me_dict.get("moving_objects_3d") or []) if isinstance(m, dict)}
            if keep_slug_d not in existing_ids and mapped_d not in existing_ids:
                me_dict.setdefault("moving_objects_3d", []).append({
                    "asset_id": keep_slug_d,
                    "stationary": is_stat_d,
                    **({"illustrative_model": True, "sun_directional_shadow": True} if is_stat_d else {"heading_lock": "tangent_screen_bearing"}),
                })
            handled_beat = True
        if ("ln_dashline" in low_sub or "ln_pulse" in low_sub) and "real_routing_semantic" not in me_dict:
            is_ww_dash = bool(
                any(k in low_sub for k in ("dòng chính", "dòng sông", "dọc sông", "hai bờ sông", "sông amazon", "lưu vực", "nhánh sông", "đại dương"))
                and not any(k in low_sub for k in ("cao tốc", "đường bộ", "quốc lộ", "br-"))
            )
            me_dict["real_routing_semantic"] = {
                "raw": _strip_md_inline(clean_bt),
                "mode": "duong_bien" if is_ww_dash else "oto",
                "color": "amber" if any(k in low_sub for k in ("đỏ", "vàng", "cam")) else "cyan",
                "decoy_dashline": bool("ln_dashline" in low_sub),
            }
            handled_beat = True
        if re.search(r"\b(?:ghim\s*(?:bảng\s*tên|hologram|vàng\s*kim\s*loại|neon|loé\s*vàng|bạch\s*kim|giọt\s*nước)|tâm\s*ngắm|huy\s*hiệu\s*lục\s*giác|radar)\b", low_sub):
            if _parse_raw_tien_ich_line(me_dict, sub_nb):
                handled_beat = True
        if re.search(r"\b(?:lốc\s*xoáy|sóng\s*biển|sương\s*mù|mưa|bão\s*cát|bão\s*tuyết|sấm\s*sét|cháy|mây)\b", low_sub):
            prev_wx = list(me_dict.get("weather_directives") or [])
            if _ingest_weather_rhs(me_dict, clean_bt):
                for w_ent in me_dict.get("weather_directives") or []:
                    if isinstance(w_ent, dict):
                        w_ent["_beat_weather"] = True
                        if w_ent.get("preset") == "song_bien":
                            w_ent["surface"] = "water"
                        elif w_ent.get("preset") == "may_troi":
                            w_ent["_require_narration_cue"] = True
                if prev_wx:
                    seen_p = {item.get("preset") for item in me_dict["weather_directives"]}
                    me_dict["weather_directives"] = [
                        *[p for p in prev_wx if p.get("preset") not in seen_p],
                        *me_dict["weather_directives"],
                    ]
                handled_beat = True
        if handled_beat:
            return True

    return False


def _source_fields(text: str) -> tuple[dict, list[dict]]:
    global_fields: dict[str, str] = {}
    shots: list[dict] = []
    vo_overview_by_num: dict[int, dict[str, Any]] = {}
    vo_text_by_num: dict[int, str] = {}
    table_assets_by_num: dict[int, list[dict[str, str]]] = {}
    ep_level_photo = ""
    ep_level_photo_note = ""
    ep_named_photos: dict[str, tuple[str, str]] = {}
    thumb_spec: dict[str, Any] = {}
    in_thumb_spec = False
    in_ref_section = False
    in_mapeffect_block = False
    active: dict | None = None
    last_field: str | None = None
    rich_v23_4_seen = False
    for raw in text.splitlines():
        raw_strip = raw.strip()
        if not raw_strip or raw_strip.startswith("<!--"):
            continue
        if re.fullmatch(r"tiếp\s*tục[.!?\s]*", raw_strip, re.I):
            continue
        if re.match(r"^#{1,3}\s+(?:Tài\s*liệu\s*đối\s*chiếu|Từ\s*điển\s*phiên\s*âm|Nguồn\s*kiểm\s*chứng|CHECKLIST\b)", raw_strip, re.I):
            in_ref_section = True
            in_thumb_spec = False
            in_mapeffect_block = False
            active = None
            last_field = None
            continue
        if in_ref_section:
            if raw_strip.startswith("---") or SHOT.match(raw_strip):
                in_ref_section = False
            else:
                continue
        # Stop appending into active shot at horizontal dividers or non-SHOT section headings
        if raw_strip.startswith("---") or re.match(r"^#{1,2}\s+(?!`?\*?SHOT\b)", raw_strip, re.I):
            in_thumb_spec = bool(re.match(r"^#{1,3}\s+THUMBNAIL\s*V2\b", raw_strip, re.I))
            if in_thumb_spec:
                rich_v23_4_seen = True
            in_mapeffect_block = False
            active = None
            last_field = None
            m_h1 = re.match(r"^#\s+`?(EP_[A-Za-z0-9_.-]+)`?(?:\s*[—–:-]\s*(.+))?$", raw_strip, re.I)
            if m_h1:
                global_fields.setdefault("EPISODE_ID", m_h1.group(1).strip())
                if m_h1.group(2):
                    global_fields.setdefault("TITLE", _strip_md_inline(m_h1.group(2)))
                rich_v23_4_seen = True
            m_tap = re.match(r"^#{1,2}\s+TẬP\s*\d+(?:\s*\([^)]*\))?\s*:\s*(.+)$", raw_strip, re.I)
            if m_tap:
                global_fields["TITLE"] = _strip_md_inline(m_tap.group(1))
                rich_v23_4_seen = True
            continue
        shot_match = SHOT.match(raw_strip)
        if shot_match:
            in_thumb_spec = False
            in_mapeffect_block = False
            tc_raw = shot_match.group(2).strip()
            is_compact_inline = bool(re.search(r"\b(?:lat|lon|country_iso)\s*:|\*Beat\s*\d+\s*:", tc_raw, re.I))
            tc_clean = tc_raw
            heading_hint = ""
            if is_compact_inline:
                rich_v23_4_seen = True
                m_tc_pre = re.match(r"^[`*]*([0-9:]+(?:\s*[—–-]\s*[0-9:]+)?)[`*)\]:\s]*(.*)$", tc_raw)
                if m_tc_pre:
                    tc_clean = m_tc_pre.group(1).strip()
                    inline_rest = m_tc_pre.group(2).strip()
                else:
                    inline_rest = tc_raw
            else:
                if "—" in tc_raw or "–" in tc_raw or "-" in tc_raw:
                    rhs_h = re.split(r"\s*(?:—|–)\s*", tc_raw, maxsplit=1)
                    if len(rhs_h) > 1:
                        heading_hint = _strip_md_inline(rhs_h[1])
                inline_rest = ""
            active = {"number": int(shot_match.group(1)), "timecode": tc_clean, **({"HEADING_HINT": heading_hint} if heading_hint else {})}
            shots.append(active)
            last_field = None
            if is_compact_inline and inline_rest:
                me_c = active.setdefault("MAPEFFECT_SPEC", {})
                cam_seg = re.split(r"(?:\.\s*)?\bTitle\s*\(|\s*\*Beat\s*\d+\s*:|\s*\bSFX\s*:", inline_rest, maxsplit=1, flags=re.I)[0].strip(" .")
                if cam_seg:
                    active["V23_4_CAMERA"] = cam_seg
                    active["V23_4_LOCATION"] = cam_seg
                    _extract_inline_map_style_tags(cam_seg, me_c)
                    if "hoàng sa" in cam_seg.casefold() or "trường sa" in cam_seg.casefold():
                        active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
                m_ctit = re.search(r"\bTitle\s*\(\s*([^)]+)\s*\)\s*:\s*(.+?)(?=\s*\*Beat\s*\d+\s*:|\s*\bSFX\s*:|$)", inline_rest, re.I)
                if m_ctit:
                    fx_hdr = _strip_md_inline(m_ctit.group(1))
                    fx_toks = [t.strip().lower() for t in re.split(r"\s*/\s*", fx_hdr) if t.strip()]
                    if fx_toks:
                        me_c["text_fx"] = _RAW_TEXT_FX_MAP.get(fx_toks[0], fx_toks[0])
                    if len(fx_toks) > 1:
                        mfx_c = _RAW_MOTION_FX_MAP.get(fx_toks[1])
                        if mfx_c and mfx_c not in me_c.get("active_motion_fx", []):
                            me_c.setdefault("active_motion_fx", []).append(mfx_c)
                    tit_rhs = re.sub(r"\.\s*$", "", m_ctit.group(2).strip())
                    tit_parts = [_strip_md_inline(p).strip(" .*\"") for p in re.split(r"\s*/\s*", tit_rhs, maxsplit=1) if _strip_md_inline(p).strip(" .*\"")]
                    if len(tit_parts) >= 2:
                        me_c["title_lines"] = tit_parts[:2]
                        active["POPUP"] = " · ".join(tit_parts[:2])
                    elif tit_parts:
                        active["POPUP"] = tit_parts[0]
                for m_bk in re.finditer(r"\*Beat\s*(\d+)\s*(?:\([^)]*\))?\s*:\*\s*(.*?)(?=\s*\*Beat\s*\d+\s*|\s*\bSFX\s*:|$)", inline_rest, re.I):
                    b_body = m_bk.group(2).strip()
                    if b_body:
                        _ingest_mapeffect_subbullet(active, f"*Beat {m_bk.group(1)}:* {b_body}")
                m_csfx = re.search(r"\bSFX\s*:\s*(.+)$", inline_rest, re.I)
                if m_csfx:
                    _ingest_mapeffect_subbullet(active, f"SFX: {m_csfx.group(1).strip()}")
            continue
        if active is None:
            if raw_strip.startswith("|") and raw_strip.endswith("|"):
                cells = [c.strip() for c in raw_strip.strip("|").split("|")]
                if len(cells) >= 4:
                    m_tsh = re.fullmatch(r"`?SHOT[_ ]*0*(\d+)`?", cells[0], re.I)
                    if m_tsh:
                        table_assets_by_num.setdefault(int(m_tsh.group(1)), []).append({
                            "kind": _strip_md_inline(cells[1]),
                            "asset": _strip_md_inline(cells[2]),
                            "note": _strip_md_inline(cells[3]),
                        })
                        rich_v23_4_seen = True
                        continue
            m_id = re.match(r"^(?:[-*+]\s+)?(?:\*\*)?Mã\s*tập\s*:?\s*(?:\*\*)?\s*:?\s*(?:\*\*)?\s*`?([A-Za-z0-9_.-]+)`?(?:\*\*)?", raw_strip, re.I)
            if m_id:
                global_fields["EPISODE_ID"] = m_id.group(1).strip()
                rich_v23_4_seen = True
                continue
            m_topic = re.match(r"^(?:[-*+]\s+)?(?:\*\*)?(?:Chủ\s*đề|Tiêu\s*đề(?:\s*video)?)(?:\*\*)?\s*:\s*(.+)$", raw_strip, re.I)
            if m_topic:
                t_clean = _strip_md_inline(re.sub(r"\([^)]*sự\s*kiện[^)]*\)", "", m_topic.group(1), flags=re.I)).strip(" .*")
                if t_clean:
                    global_fields.setdefault("TITLE", t_clean)
                rich_v23_4_seen = True
                continue
            m_ep_img = re.match(r"^[-*+]\s+\*\*Ảnh[^:\n]*:\*\*\s*(.+)$", raw_strip, re.I)
            if m_ep_img:
                m_eu = re.search(r"https://[^\s<>\])`\"]+", m_ep_img.group(1), re.I)
                if m_eu:
                    ep_level_photo = _clean_script_url(m_eu.group(0))
                    ep_level_photo_note = _strip_md_inline(re.sub(r"https://[^\s<>\])`\"]+", "", m_ep_img.group(1))).strip(" ()·|-")
                    rich_v23_4_seen = True
                    continue
            m_named_img = re.match(r"^[-*+]\s+`?(IMG[_-]?\d+[A-Z]?|ANH[_-]?\d+[A-Z]?)`?\s*:\s*(.+)$", raw_strip, re.I)
            if m_named_img:
                m_eu = re.search(r"https://[^\s<>\])`\"]+", m_named_img.group(2), re.I)
                if m_eu:
                    ep_named_photos[m_named_img.group(1).strip().upper()] = (
                        _clean_script_url(m_eu.group(0)),
                        _strip_md_inline(re.sub(r"https://[^\s<>\])`\"]+", "", m_named_img.group(2))).strip(" ()·|-"),
                    )
                    rich_v23_4_seen = True
                    continue
            m_num_img = re.match(r"^\d+\.\s+([^:\n]+):\s*(.+)$", raw_strip)
            if m_num_img and "https://" in m_num_img.group(2).lower():
                m_eu = re.search(r"https://[^\s<>\])`\"]+", m_num_img.group(2), re.I)
                if m_eu:
                    if not ep_level_photo:
                        ep_level_photo = _clean_script_url(m_eu.group(0))
                        ep_level_photo_note = _strip_md_inline(m_num_img.group(1)).strip(" ()·|-")
                    rich_v23_4_seen = True
                    continue
            if raw_strip.startswith(("- ", "* ", "+ ")) and ("fps" in raw_strip.lower() or "render_spec" in raw_strip.lower()):
                m_hdr_fps = re.search(r"\bfps\s*:\s*(24|30|60)\b", _strip_md_inline(raw_strip), re.I)
                if m_hdr_fps:
                    global_fields["FPS"] = m_hdr_fps.group(1)
                    rich_v23_4_seen = True
                    continue
            m_vo_ov = re.match(r"^>\s*\*\*SHOT[_ ]*0*(\d+)\s*\(([^)]+)\)\s*:?\*\*\s*:?\s*(.*)$", raw_strip, re.I)
            if m_vo_ov:
                s_num_ov = int(m_vo_ov.group(1))
                v_txt_ov, ov_meta = _parse_v23_4_vo(m_vo_ov.group(2), m_vo_ov.group(3))
                if ov_meta:
                    vo_overview_by_num[s_num_ov] = ov_meta
                if v_txt_ov:
                    vo_text_by_num[s_num_ov] = v_txt_ov
                rich_v23_4_seen = True
                continue
            m_tv2_hdr = re.match(r"^[-*+]\s+\*\*Thumbnail\s*V2[^:\n]*:\*\*\s*(.*)$", raw_strip, re.I)
            if m_tv2_hdr:
                rhs_tv2 = m_tv2_hdr.group(1).strip()
                rich_v23_4_seen = True
                if rhs_tv2 and "/" in rhs_tv2:
                    tv2_lines = [_strip_md_inline(p).strip(" .*\"'") for p in re.split(r"\s*/\s*", rhs_tv2, maxsplit=1) if _strip_md_inline(p).strip(" .*\"'")]
                    if tv2_lines:
                        thumb_spec["lines"] = tv2_lines[:2]
                        thumb_spec["line_colors"] = ["#FACC15", "#FFFFFF"][:len(thumb_spec["lines"])]
                    in_thumb_spec = False
                else:
                    in_thumb_spec = True
                continue
            if in_thumb_spec:
                if raw_strip.startswith((">", "#")):
                    in_thumb_spec = False
                elif re.match(r"^[-*+]\s+", raw_strip):
                    sub_b = re.sub(r"^[-*+]\s+", "", raw_strip).strip()
                    if re.match(r"^(?:\*\*)?Nền\s*:", sub_b, re.I):
                        thumb_spec["backdrop_hint"] = _strip_md_inline(sub_b.split(":", 1)[1]).strip(" .*")
                        continue
                    m_dl = re.match(r"^(?:\*\*)?Dòng\s*\d+\s*:(?:\*\*)?\s*(.+)$", sub_b, re.I)
                    if m_dl:
                        val_l = m_dl.group(1).strip()
                        m_hex = re.search(r"#([0-9A-Fa-f]{6})", val_l)
                        txt_l = _strip_md_inline(re.sub(r"\(\s*`?#[0-9A-Fa-f]{6}`?(?:[^)]*)\)", "", val_l)).strip(" \"'")
                        if txt_l:
                            thumb_spec.setdefault("lines", []).append(txt_l)
                            thumb_spec.setdefault("line_colors", []).append(f"#{m_hex.group(1).upper()}" if m_hex else "#FFFFFF")
                        continue
                    continue
        if active is not None and in_mapeffect_block and (raw.startswith(("  ", "\t")) or not raw_strip.startswith(("* **", "- **"))):
            if _ingest_mapeffect_subbullet(active, raw_strip):
                continue
        line = raw_strip.lstrip("# ").strip()
        field_match = FIELD.match(raw_strip)
        if field_match and active is not None:
            key_orig = field_match.group(1).strip()
            val_orig = field_match.group(2).strip()
            key_norm = re.sub(r"\s+", " ", re.sub(r"_+", " ", key_orig.upper())).strip()
            active.pop("_ME_SUBSECTION", None)
            in_mapeffect_block = key_norm.startswith(("MAPEFFECT PRO MAX", "ASSET THẬT", "ASSET THAT", "ASSET TỐI ƯU", "ASSET TOI UU", "NHỊP BEAT", "NHIP BEAT", "LỚP PHỦ", "LOP PHU"))
            if in_mapeffect_block:
                rich_v23_4_seen = True
                if val_orig:
                    _ingest_mapeffect_subbullet(active, val_orig)
                last_field = "MAPEFFECT_SPEC"
                continue
            if key_norm.startswith(("REF GIỌNG", "REF GIONG")):
                rich_v23_4_seen = True
                _, ref_meta = _parse_v23_4_vo(key_orig, val_orig)
                ov_base = dict(vo_overview_by_num.get(active["number"]) or {})
                cur_vo = dict(active.get("V23_4_VO") or {}) if isinstance(active.get("V23_4_VO"), dict) else {}
                m_inst = re.search(r"`([^`]+)`", val_orig)
                if m_inst:
                    ref_meta["instruct"] = m_inst.group(1).strip()
                active["V23_4_VO"] = {**ov_base, **cur_vo, **ref_meta}
                last_field = "V23_4_VO"
                continue
            if key_norm.startswith(("ẢNH INSET", "ANH INSET")):
                _ingest_mapeffect_subbullet(active, raw_strip)
                last_field = "V23_5_INSET"
                continue
            if key_norm.startswith("VO") and key_norm != "VOICE":
                rich_v23_4_seen = True
                v_txt, vo_meta = _parse_v23_4_vo(key_orig, val_orig)
                ov_base = dict(vo_overview_by_num.get(active["number"]) or {})
                existing_vo = dict(active.get("V23_4_VO") or {}) if isinstance(active.get("V23_4_VO"), dict) else {}
                merged_vo = {**ov_base, **existing_vo, **vo_meta}
                active["VOICE"] = v_txt
                if merged_vo:
                    active["V23_4_VO"] = merged_vo
                last_field = "VOICE"
                continue
            if "ĐỊA ĐIỂM" in key_norm or "DIA DIEM" in key_norm:
                rich_v23_4_seen = True
                active["V23_4_LOCATION"] = val_orig
                last_field = "V23_4_LOCATION"
                continue
            if key_norm == "CAMERA" or ("CAMERA" in key_norm and ("MAP" in key_norm or "ZOOM" in key_norm or "TRANSITION" in key_norm or "PROJECTION" in key_norm)):
                rich_v23_4_seen = True
                active["V23_4_CAMERA"] = val_orig
                if "MAP" in key_norm or "ZOOM" in key_norm or re.search(r"\b(?:lat|lon|country_iso)\s*:", val_orig, re.I):
                    active["V23_4_LOCATION"] = val_orig
                    me_dict = active.setdefault("MAPEFFECT_SPEC", {})
                    _extract_inline_map_style_tags(val_orig, me_dict)
                    if "hoàng sa" in val_orig.lower() or "trường sa" in val_orig.lower():
                        active["V23_4_SOVEREIGNTY"] = "Quần đảo Hoàng Sa (Việt Nam), Quần đảo Trường Sa (Việt Nam)"
                last_field = "V23_4_CAMERA"
                continue
            if key_norm in {"CHỦ QUYỀN", "CHU QUYEN"}:
                rich_v23_4_seen = True
                active["V23_4_SOVEREIGNTY"] = _strip_md_inline(val_orig)
                last_field = "V23_4_SOVEREIGNTY"
                continue
            if key_norm in {"OVERLAY ĐỘNG", "OVERLAY DONG"} or key_norm.startswith(("ĐẠO DIỄN HÌNH ẢNH", "DAO DIEN HINH ANH")):
                rich_v23_4_seen = True
                active["V23_4_OVERLAY"] = _strip_md_inline(val_orig)
                last_field = "V23_4_OVERLAY"
                continue
            if key_norm in {"TACTICAL", "TACTICAL JSON", "TACTICAL OVERLAYS"}:
                raw_tac = val_orig.strip().strip("`")
                try:
                    parsed_tac = json.loads(raw_tac)
                    if isinstance(parsed_tac, dict):
                        active["TACTICAL_OVERLAYS"] = parsed_tac
                except (ValueError, TypeError):
                    pass
                last_field = "TACTICAL_OVERLAYS"
                continue
            if key_norm in {
                "MAP STYLE", "KIỂU BẢN ĐỒ", "KIEU BAN DO",
                "MAP MORPH", "CHUYỂN MÀU BẢN ĐỒ",
                "ZONING", "KHOANH VÙNG", "KHOANH VUNG",
                "PIN PRESET", "GHIM",
                "RADAR COVERAGE", "VÙNG PHỦ RADAR",
                "FLAG MODE", "CỜ QUỐC GIA",
                "MOVING 3D", "ĐỐI TƯỢNG 3D", "DOI TUONG 3D", "OBJECT 3D", "ĐỐI TƯỢNG", "DOI TUONG",
                "THÊM FILE 3D", "THEM FILE 3D", "CUSTOM 3D", "MODEL 3D",
                "REAL ROUTE", "TUYẾN ĐƯỜNG", "TUYEN DUONG",
                "WEATHER", "THỜI TIẾT", "THOI TIET",
                "INTRO PRESET", "INTRO",
                "TEXT FX", "HIỆU ỨNG CHỮ", "HIEU UNG CHU",
                "BIỂU ĐỒ", "BIEU DO", "CHART",
                "ĐỌC CHỮ", "DOC CHU", "TTS SYNC", "READ TEXT",
                "TEMPLATES", "TEMPLATE", "MẪU VIDEO",
                "ICON ĐỘNG", "ICON DONG", "STROKE ICON", "ICON VẼ NÉT",
                "KHOANH VÙNG TRÊN MEDIA", "KHOANH VUNG TREN MEDIA", "MEDIA ZONE",
                "BÁM THEO VẬT THỂ MEDIA", "BAM THEO VAT THE MEDIA", "MEDIA TRACKER",
                "THÊM FILE MEDIA", "THEM FILE MEDIA", "MEDIA FILE",
                "XOÁ NỀN MEDIA", "XÓA NỀN MEDIA", "XOA NEN MEDIA", "REMOVE BG",
                "HIỆU ỨNG ĐỘNG", "HIEU UNG DONG", "MOTION FX",
                "MŨI TÊN", "MUI TEN", "ARROW 3D",
                "CHỮ", "CHU", "MAP TEXT",
                "CALL OUT", "CALLOUT",
                "TIỆN ÍCH", "TIEN ICH", "UTILITY",
                "ÂM THANH", "AM THANH", "SOUND FX",
                "MAPEFFECT", "MAPEFFECT JSON",
            }:
                me_dict = active.setdefault("MAPEFFECT_SPEC", {})
                raw_me = _strip_md_inline(val_orig).strip()
                if raw_me.startswith("{"):
                    try:
                        parsed_me = json.loads(raw_me)
                        if isinstance(parsed_me, dict):
                            if key_norm.startswith("MAPEFFECT"):
                                me_dict.update(parsed_me)
                            else:
                                k_slot = key_norm.lower().replace(" ", "_")
                                me_dict[k_slot] = parsed_me
                    except (ValueError, TypeError):
                        pass
                else:
                    if key_norm in {"MAP STYLE", "KIỂU BẢN ĐỒ", "KIEU BAN DO"}:
                        me_dict["map_style"] = raw_me
                    elif key_norm in {"MAP MORPH", "CHUYỂN MÀU BẢN ĐỒ"}:
                        parts_m = [p.strip() for p in re.split(r"->|→|\|", raw_me) if p.strip()]
                        if len(parts_m) >= 2:
                            me_dict["map_morph"] = {"from_style": parts_m[0], "to_style": parts_m[1]}
                    elif key_norm in {"ZONING", "KHOANH VÙNG", "KHOANH VUNG"}:
                        me_dict.setdefault("auto_zones", []).append({"query": raw_me})
                    elif key_norm in {"PIN PRESET", "GHIM"}:
                        me_dict["pin_preset"] = raw_me
                    elif key_norm in {"RADAR COVERAGE", "VÙNG PHỦ RADAR"}:
                        me_dict["radar_coverage"] = raw_me
                    elif key_norm in {"FLAG MODE", "CỜ QUỐC GIA"}:
                        me_dict["flag_mode"] = raw_me
                    elif key_norm in {"MOVING 3D", "ĐỐI TƯỢNG 3D", "DOI TUONG 3D", "OBJECT 3D", "ĐỐI TƯỢNG", "DOI TUONG"}:
                        items_3d = [x.strip() for x in re.split(r"[,+]", raw_me) if x.strip()]
                        me_dict.setdefault("moving_objects_3d", []).extend({"asset_id": it} for it in items_3d)
                    elif key_norm in {"THÊM FILE 3D", "THEM FILE 3D", "CUSTOM 3D", "MODEL 3D"}:
                        me_dict.setdefault("moving_objects_3d", []).append({"asset_id": Path(raw_me).stem, "model_path": raw_me})
                    elif key_norm in {"REAL ROUTE", "TUYẾN ĐƯỜNG", "TUYEN DUONG"}:
                        me_dict["real_route"] = raw_me
                    elif key_norm in {"WEATHER", "THỜI TIẾT", "THOI TIET"}:
                        me_dict["weather_preset"] = raw_me
                    elif key_norm in {"INTRO PRESET", "INTRO"}:
                        me_dict["intro_preset"] = raw_me
                    elif key_norm in {"TEXT FX", "HIỆU ỨNG CHỮ", "HIEU UNG CHU"}:
                        me_dict["text_fx"] = raw_me
                    elif key_norm in {"BIỂU ĐỒ", "BIEU DO", "CHART"}:
                        me_dict["chart_preset"] = raw_me
                    elif key_norm in {"ĐỌC CHỮ", "DOC CHU", "TTS SYNC", "READ TEXT"}:
                        me_dict["speech_sync"] = raw_me
                    elif key_norm in {"TEMPLATES", "TEMPLATE", "MẪU VIDEO"}:
                        me_dict["template"] = raw_me
                        m_tp_kv = _PHOTO_CRAWL_STYLE_RE.search(raw_me)
                        if m_tp_kv:
                            _apply_photo_crawl_metadata(me_dict, m_tp_kv.group(1), raw_me)
                            me_dict["photo_template_style"] = _normalize_photo_crawl_style(m_tp_kv.group(1))
                    elif key_norm in {"ICON ĐỘNG", "ICON DONG", "STROKE ICON", "ICON VẼ NÉT"}:
                        me_dict.setdefault("stroke_icon_names", []).append(raw_me)
                    elif key_norm in {"KHOANH VÙNG TRÊN MEDIA", "KHOANH VUNG TREN MEDIA", "MEDIA ZONE"}:
                        me_dict["media_zone_hint"] = raw_me
                    elif key_norm in {"BÁM THEO VẬT THỂ MEDIA", "BAM THEO VAT THE MEDIA", "MEDIA TRACKER"}:
                        me_dict["media_tracker_hint"] = raw_me
                    elif key_norm in {"THÊM FILE MEDIA", "THEM FILE MEDIA", "MEDIA FILE"}:
                        me_dict.setdefault("custom_media", []).append({"path": raw_me})
                        m_mf_kv = _PHOTO_CRAWL_STYLE_RE.search(raw_me)
                        if m_mf_kv:
                            _apply_photo_crawl_metadata(me_dict, m_mf_kv.group(1), raw_me)
                    elif key_norm in {"XOÁ NỀN MEDIA", "XÓA NỀN MEDIA", "XOA NEN MEDIA", "REMOVE BG"}:
                        if str(raw_me).strip().lower() in {"off", "false", "0", "no", "tat", "tắt"}:
                            me_dict["remove_bg"] = False
                        else:
                            me_dict["remove_bg"] = {"method": raw_me or "auto"}
                    elif key_norm in {"HIỆU ỨNG ĐỘNG", "HIEU UNG DONG", "MOTION FX"}:
                        me_dict.setdefault("active_motion_fx", []).append(raw_me)
                    elif key_norm in {"MŨI TÊN", "MUI TEN", "ARROW 3D"}:
                        me_dict["arrow_style"] = raw_me
                    elif key_norm in {"CHỮ", "CHU", "MAP TEXT"}:
                        me_dict.setdefault("map_texts", []).append({"text": raw_me, "style": "editorial_clean"})
                    elif key_norm in {"CALL OUT", "CALLOUT"}:
                        me_dict["callout_hint"] = raw_me
                    elif key_norm in {"TIỆN ÍCH", "TIEN ICH", "UTILITY"}:
                        me_dict.setdefault("utility_names", []).append(raw_me)
                    elif key_norm in {"ÂM THANH", "AM THANH", "SOUND FX"}:
                        me_dict.setdefault("sound_fx", []).extend([x.strip() for x in re.split(r"[,+]", raw_me) if x.strip()])
                last_field = "MAPEFFECT_SPEC"
                continue
            if key_norm.startswith(("ÂM THANH", "AM THANH", "SOUND FX")):
                _ingest_mapeffect_subbullet(active, raw_strip)
                last_field = "SFX"
                continue
            if key_norm in {"DÒNG 1", "DONG 1", "LINE 1", "DÒNG 2", "DONG 2", "LINE 2"}:
                ln_txt = _strip_md_inline(val_orig).strip("*\"' ")
                if ln_txt:
                    me_title = active.setdefault("MAPEFFECT_SPEC", {})
                    t_lines = list(me_title.get("title_lines") or [])
                    t_lines.append(ln_txt)
                    me_title["title_lines"] = t_lines[:2]
                    active["POPUP"] = " · ".join(me_title["title_lines"])
                last_field = "POPUP"
                continue
            if key_norm in {"TITLE", "TITLE HOOK", "POPUP"} or key_norm.startswith("TITLE ("):
                pop_clean = _strip_md_inline(val_orig).strip('"')
                active["POPUP"] = pop_clean
                me_title = active.setdefault("MAPEFFECT_SPEC", {})
                if " · " in pop_clean and not me_title.get("title_lines"):
                    parts_tl = [p.strip() for p in pop_clean.split(" · ", 1) if p.strip()]
                    if len(parts_tl) == 2:
                        me_title["title_lines"] = parts_tl
                m_huc = re.search(r"hieu_ung_chu\s*:\s*([A-Za-z0-9_]+)", key_orig, re.I)
                if m_huc:
                    fx_raw = m_huc.group(1).strip().lower()
                    me_title["text_fx"] = _RAW_TEXT_FX_MAP.get(fx_raw, fx_raw)
                m_hud = re.search(r"hieu_ung_dong\s*:\s*([A-Za-z0-9_]+)", key_orig, re.I)
                if m_hud:
                    dfx_raw = m_hud.group(1).strip().lower()
                    dfx_id = _RAW_MOTION_FX_MAP.get(dfx_raw)
                    if dfx_id and dfx_id not in me_title.get("active_motion_fx", []):
                        me_title.setdefault("active_motion_fx", []).append(dfx_id)
                m_nen = re.search(r"\bnền\s+([^),]+)", key_orig, re.I)
                if m_nen:
                    nen_low = m_nen.group(1).strip().casefold()
                    for vi_name, pin_id in _VI_PIN_LABELS_ORDERED:
                        if vi_name in nen_low:
                            me_title.setdefault("pin_directives", []).append({"preset": pin_id, "label": ""})
                            me_title.setdefault("pin_preset", pin_id)
                            break
                last_field = "POPUP"
                continue
            if key_norm.startswith(("THẺ COUNT", "THE COUNT")):
                cu_spec = _parse_v23_5_count_up(val_orig)
                if cu_spec:
                    active["V23_5_COUNT_UP"] = cu_spec
                last_field = "V23_5_COUNT_UP"
                continue
            if key_norm.startswith(("THẺ ẢNH INSET", "THE ANH INSET")):
                ins_spec = _parse_v23_5_inset(val_orig)
                if ins_spec:
                    active["V23_5_INSET"] = ins_spec
                last_field = "V23_5_INSET"
                continue
            if key_norm == "SFX" and ("`" in val_orig or "+" in val_orig or "dB" in val_orig):
                active[key_norm] = _parse_v23_4_sfx(val_orig)
                last_field = key_norm
                continue
            active[key_norm] = val_orig.strip('"')
            last_field = key_norm
            continue
        if active is None and ":" in line and not line.startswith(("- ", "* ", "> ")):
            key, _, value = line.partition(":")
            global_fields[_strip_md_inline(key).upper()] = _strip_md_inline(value)
        elif active is not None and last_field and isinstance(active.get(last_field), str):
            extra_txt = _strip_md_inline(line.lstrip("-*> ")) if last_field == "V23_4_OVERLAY" else line.lstrip("> ")
            if extra_txt:
                active[last_field] = (active[last_field] + " " + extra_txt).strip()
    if rich_v23_4_seen:
        global_fields.setdefault("FORMAT", "9:16")
        global_fields.setdefault("FPS", "60")
        global_fields.setdefault("SCENE_TYPE", "map_studio_stage")
    if rich_v23_4_seen and not thumb_spec.get("lines") and global_fields.get("TITLE"):
        t_parts = [p.strip() for p in re.split(r"\s*[—–:-]\s*", str(global_fields["TITLE"]), maxsplit=1) if p.strip()]
        t_words_1 = t_parts[0].split()[:4]
        t_words_2 = (t_parts[1].split()[:4] if len(t_parts) > 1 else t_parts[0].split()[4:8])
        auto_lines = [w for w in (" ".join(t_words_1).upper(), " ".join(t_words_2).upper()) if w]
        if auto_lines:
            thumb_spec["lines"] = auto_lines[:2]
            thumb_spec["line_colors"] = ["#FACC15", "#FFFFFF"][:len(auto_lines[:2])]
    if thumb_spec.get("lines") or thumb_spec.get("backdrop_hint"):
        global_fields["_THUMBNAIL_V2_SPEC_JSON"] = json.dumps(thumb_spec, ensure_ascii=False)
    _wx_nar_cues = {
        "mua": r"\b(mưa|bão|lũ|giông|dông)\b",
        "nang_mua": r"\b(mưa|bão|giông|dông)\b",
        "may_giong_set": r"\b(giông|dông|sét|bão)\b",
        "may_troi": r"\b(mây|sương|thời tiết)\b",
        "tuyet": r"\b(tuyết|băng giá)\b",
        "suong_mu": r"\b(sương|tầm nhìn)\b",
        "bao_xoay": r"\b(bão|lốc xoáy)\b",
        "song_bien": r"\b(biển|đảo|bờ|cảng|vịnh|hải|sóng|đại dương|eo biển)\b",
    }
    import unicodedata as _ud_wx
    for sh_obj in shots:
        s_num = int(sh_obj["number"])
        if not str(sh_obj.get("VOICE") or "").strip() and s_num in vo_text_by_num:
            sh_obj["VOICE"] = vo_text_by_num[s_num]
        if s_num in vo_overview_by_num:
            ov_v = dict(vo_overview_by_num[s_num])
            cur_v = dict(sh_obj.get("V23_4_VO") or {}) if isinstance(sh_obj.get("V23_4_VO"), dict) else {}
            if cur_v or not sh_obj.get("V23_4_VO"):
                sh_obj["V23_4_VO"] = {**ov_v, **cur_v}

        me_cur = sh_obj.setdefault("MAPEFFECT_SPEC", {})
        wants_ep_p = bool(sh_obj.pop("_WANTS_EP_PHOTO", False))
        if isinstance(me_cur.get("weather_directives"), list) and me_cur["weather_directives"]:
            vo_cf = _ud_wx.normalize("NFC", str(sh_obj.get("VOICE") or "")).casefold()
            kept_wx = []
            for w_ent in me_cur["weather_directives"]:
                if not isinstance(w_ent, dict):
                    continue
                is_req_cue = bool(w_ent.pop("_require_narration_cue", False))
                is_beat_wx = bool(w_ent.pop("_beat_weather", False))
                w_p = str(w_ent.get("preset") or "")
                cue_pat = _wx_nar_cues.get(w_p)
                if (is_req_cue or is_beat_wx) and cue_pat and not re.search(cue_pat, vo_cf):
                    continue
                kept_wx.append(w_ent)
            if kept_wx:
                me_cur["weather_directives"] = kept_wx
                me_cur["weather_preset"] = kept_wx[0]["preset"]
                me_cur["weather_mode"] = kept_wx[0]["mode"]
            else:
                me_cur.pop("weather_directives", None)
                me_cur.pop("weather_preset", None)
                me_cur.pop("weather_mode", None)

        for row in table_assets_by_num.get(s_num, []):
            r_kind = str(row.get("kind") or "")
            r_asset = str(row.get("asset") or "")
            r_note = str(row.get("note") or "")
            m_ru = re.search(r"https://[^\s<>\])`\"]+", r_asset, re.I)
            if m_ru:
                if not sh_obj.get("IMAGE URL"):
                    sh_obj["IMAGE URL"] = _clean_script_url(m_ru.group(0))
                if not me_cur.get("photo_card_style"):
                    m_st_tbl = _PHOTO_CRAWL_STYLE_RE.search(r_kind)
                    _apply_photo_crawl_metadata(me_cur, m_st_tbl.group(1) if m_st_tbl else "editorial_glass_card", f"{r_kind} {r_note}")
                if r_note:
                    note_parts = [p.strip() for p in re.split(r"\s*(?:—|–)\s*", r_note, maxsplit=1) if p.strip()]
                    src_lbl = re.sub(r"\(\s*200\s*OK\s*\)", "", note_parts[0], flags=re.I).strip(" ·|-.")
                    if src_lbl and not me_cur.get("photo_source_label"):
                        me_cur["photo_source_label"] = src_lbl
                    if len(note_parts) > 1 and not sh_obj.get("V23_5_INSET"):
                        cap_ps = [p.strip() for p in re.split(r"\s*,\s*", note_parts[1], maxsplit=1) if p.strip()]
                        sh_obj["V23_5_INSET"] = {
                            "card_title": cap_ps[0].upper(),
                            "card_caption": cap_ps[1] if len(cap_ps) > 1 else (src_lbl or ""),
                        }
            elif re.search(r"\b(?:\.glb|3d|đối\s*tượng)\b", r_kind, re.I) and r_asset:
                raw_aid = re.split(r"[\s,]+", r_asset.strip())[0].lower()
                mapped_aid = _RAW_DOI_TUONG_KIND_TO_3D.get(raw_aid, raw_aid)
                existing_mo = {str(m.get("asset_id") or "").lower() for m in (me_cur.get("moving_objects_3d") or []) if isinstance(m, dict)}
                if mapped_aid and mapped_aid not in existing_mo and raw_aid not in existing_mo:
                    me_cur.setdefault("moving_objects_3d", []).append({
                        "asset_id": mapped_aid,
                        "stationary": True,
                        "illustrative_model": True,
                        "sun_directional_shadow": True,
                    })

        raw_bt_all = str(sh_obj.pop("_RAW_BEAT_TEXT", "") or "")
        if ep_named_photos and raw_bt_all and not sh_obj.get("IMAGE URL"):
            img_refs = [tok.upper() for tok in re.findall(r"\b(IMG[_-]?\d+[A-Z]?|ANH[_-]?\d+[A-Z]?)\b", raw_bt_all, re.I) if tok.upper() in ep_named_photos]
            if img_refs:
                u0, note0 = ep_named_photos[img_refs[0]]
                sh_obj["IMAGE URL"] = u0
                if note0 and not me_cur.get("photo_source_label"):
                    me_cur["photo_source_label"] = note0
                if len(img_refs) > 1 and ep_named_photos[img_refs[1]][0] != u0:
                    me_cur["secondary_image_url"] = ep_named_photos[img_refs[1]][0]

        if wants_ep_p and ep_level_photo and not sh_obj.get("IMAGE URL"):
            sh_obj["IMAGE URL"] = ep_level_photo
            if ep_level_photo_note:
                ep_parts = [p.strip() for p in re.split(r"\s*(?:—|–)\s*", ep_level_photo_note, maxsplit=1) if p.strip()]
                if ep_parts and not me_cur.get("photo_source_label"):
                    me_cur["photo_source_label"] = ep_parts[0]
                if len(ep_parts) > 1 and not sh_obj.get("V23_5_INSET"):
                    sh_obj["V23_5_INSET"] = {"card_title": ep_parts[1].upper(), "card_caption": ep_parts[0]}

        tp_cur = me_cur.get("template_popup")
        if isinstance(tp_cur, dict) and not tp_cur.get("coexist_with_photo_card") and (tp_cur.get("_photo_fallback") or (sh_obj.get("IMAGE URL") and me_cur.get("photo_callout_style") and str(tp_cur.get("preset") or "") in {"baonb", "baotn", "pc_bao", "ls_hoso", "ls_anh"})):
            if sh_obj.get("IMAGE URL"):
                me_cur.pop("template_popup", None)
            else:
                tp_cur.pop("_photo_fallback", None)
                me_cur.pop("photo_card_style", None)
                me_cur.pop("photo_template_style", None)
                me_cur.pop("photo_callout_style", None)
                me_cur.pop("photo_card_variant", None)

        if "V23_4_LOCATION" in sh_obj or "V23_4_CAMERA" in sh_obj:
            loc_info = _parse_v23_4_location(str(sh_obj.get("V23_4_LOCATION") or ""))
            cam_info = _parse_v23_4_camera(str(sh_obj.get("V23_4_CAMERA") or ""))
            ov_txt = str(sh_obj.get("V23_4_OVERLAY") or "").strip()
            sov_txt = str(sh_obj.get("V23_4_SOVEREIGNTY") or "").strip()
            loc_lbl = str(loc_info.get("location_label") or "")
            z_tag = str(loc_info.get("zoom_tag") or "")
            if cam_info.get("projection") == "globe" or (cam_info.get("zoom_end") is not None and float(cam_info["zoom_end"]) < 5.8 and not loc_info.get("zoom_tier_target")):
                loc_info["zoom_tier_target"] = "globe"
            if not sh_obj.get("HÌNH ẢNH") and not sh_obj.get("HINH ANH"):
                vis_parts = [p for p in (z_tag, loc_lbl, ov_txt, sov_txt, str(sh_obj.get("HEADING_HINT") or "")) if p]
                if not vis_parts and loc_info.get("lat") is not None and loc_info.get("lon") is not None:
                    _lat_f = float(loc_info["lat"])
                    _lon_f = float(loc_info["lon"])
                    _def_iso = loc_info.get("country_iso") or ("VNM" if (7.0 <= _lat_f <= 24.0 and 101.5 <= _lon_f <= 118.0) else "WORLD")
                    vis_parts = [f"Bản đồ vệ tinh 3D ({_def_iso}: {loc_info['lat']}, {loc_info['lon']})"]
                sh_obj["HÌNH ẢNH"] = " ".join(vis_parts).strip()
            if not sh_obj.get("CAMERA RULE") and cam_info.get("camera_mode"):
                sh_obj["CAMERA RULE"] = str(cam_info["camera_mode"])
            if not sh_obj.get("ZOOM") and loc_info.get("zoom_tier_target"):
                z_loc = loc_lbl or str(loc_info.get("country_iso") or "")
                sh_obj["ZOOM"] = f"{loc_info['zoom_tier_target']} | {z_loc}" if z_loc else str(loc_info["zoom_tier_target"])
            rr_dir = (sh_obj.get("MAPEFFECT_SPEC") or {}).get("real_routing_directive")
            rr_extra: dict[str, Any] = {}
            if isinstance(rr_dir, dict) and isinstance(rr_dir.get("from"), list) and isinstance(rr_dir.get("to"), list):
                rr_wps = [list(wp) for wp in (rr_dir.get("waypoints") or []) if isinstance(wp, (list, tuple)) and len(wp) >= 2]
                rr_extra = {
                    "from_lon": float(rr_dir["from"][0]),
                    "from_lat": float(rr_dir["from"][1]),
                    "route_points": [list(rr_dir["from"]), *rr_wps, list(rr_dir["to"])],
                }
            sh_obj["V23_4_SPEC"] = {
                **{k: v for k, v in loc_info.items() if k != "zoom_tag"},
                **cam_info,
                **rr_extra,
                **({"requires_vn_sovereignty": True} if ("hoàng sa" in sov_txt.lower() or "trường sa" in sov_txt.lower()) else {}),
                **({"overlay_dynamic": ov_txt} if ov_txt else {}),
                **({"count_up_card": sh_obj["V23_5_COUNT_UP"]} if isinstance(sh_obj.get("V23_5_COUNT_UP"), dict) else {}),
                **({"inset_card": sh_obj["V23_5_INSET"]} if isinstance(sh_obj.get("V23_5_INSET"), dict) else {}),
            }
    return global_fields, shots


def parse_script(folder: Path) -> dict:
    script = folder / "script.md"
    if not script.is_file():
        raise FileNotFoundError(script)
    raw_text = script.read_text(encoding="utf-8")
    script_text = normalize_script_markdown(raw_text)
    # The imported Markdown may include research, citations and QA notes
    # around a fenced SCRIPT.MD. Preserve that authored source verbatim;
    # normalization is a parse view, never a destructive source rewrite.
    globals_, source_shots = _source_fields(script_text)
    if not source_shots:
        raise ValueError("script.md needs at least one SHOT section")
    serious_terms = (
        "chiến tranh", "hạt nhân", "thường dân", "khủng hoảng", "pháo kích",
        "quân đội", "trận đánh", "phản công", "đầu hàng", "bao vây",
        "war", "nuclear", "civilian", "crisis", "artillery", "battle",
    )
    main_body_for_tone = re.split(r"(?im)^#{1,3}\s+(?:Tài\s*liệu\s*đối\s*chiếu|Nguồn\s*kiểm\s*chứng)\b", script_text, maxsplit=1)[0]
    serious_subject = ("war" in globals_.get("SCENE_TYPE", "").casefold()
                       or any(term in main_body_for_tone.casefold() for term in serious_terms))
    aspect = globals_.get("FORMAT", "9:16")
    if aspect not in FORMAT:
        raise ValueError(f"unsupported format: {aspect}")
    requested_fps = int(globals_.get("FPS", DELIVERY_FPS))
    if requested_fps not in (24, 30, 60):
        raise ValueError("fps must be 24, 30, or 60")
    contains_map = any(
        source.get("SCENE TYPE", globals_.get("SCENE_TYPE", "")) == "map_studio_stage"
        for source in source_shots
    )
    config_path = folder / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    render_pipeline = str(config.get("render_pipeline", "CINEMATIC_EARTH_MAP_ONLY")).upper()
    if render_pipeline in {"SATELLITE_MAP_ONLY", "NASA_MAP_ONLY"}:
        # Configuration migration only: these names no longer select an old
        # renderer.  Every render below still hard-locks to Cesium.
        render_pipeline = "CINEMATIC_EARTH_MAP_ONLY"
    if render_pipeline != "CINEMATIC_EARTH_MAP_ONLY":
        raise ValueError(
            "render_pipeline must be CINEMATIC_EARTH_MAP_ONLY; legacy map and Blender renderers are disabled"
        )
    config["render_pipeline"] = render_pipeline
    config["geographic_renderer"] = "CINEMATIC_EARTH_CESIUM_V1"
    contains_map = True
    # One cadence across preview and production prevents approval/final motion
    # from diverging. Keep requested_fps for audit, but encode at the global
    # VEBAY delivery policy selected by the user.
    fps = DELIVERY_FPS
    # Production is script-directed. A saved legacy flag must never activate
    # generative planning while parsing a new or existing episode.
    config["auto_generate_assets"] = False
    if config.pop("ai_production", None) is not None:
        # Old AI-compiled presentation data must not outrank the authored
        # script or sourced map_data.json on a subsequent local render.
        config.pop("overlays", None)
        config.pop("shot_sfx", None)
        config.pop("shot_editorial", None)
        layer = config.setdefault("scene", {}).setdefault("map_layer", {})
        layer["shots"] = {key: value for key, value in (layer.get("shots") or {}).items()
                          if value.get("authoring_source") in {"script", "map_data"}}
        for key in ("routes", "markers", "countries", "events", "front_lines",
                    "control_zones", "territory_spreads", "military_assets"):
            layer.pop(key, None)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    declared_characters: list[str] = []
    scene = dict(config.get("scene", {}))
    if scene:
        from .gemini_asset_generator import normalize_scene_config
        scene = normalize_scene_config(scene)
    config["character_render_mode"] = "DISABLED"
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    scene["character_identities"] = {}
    scene["character_render_mode"] = "DISABLED"
    scene["content_style"] = config.get("content_style", {
        "tone": "documentary", "distribution": "viral_short", "pacing": "dynamic",
        "reaction_emphasis": False, "meme_timing": False,
    })
    scene_type = "map_studio_stage"
    scene_type_aliases = config.get("scene_type_aliases", {})
    if not isinstance(scene_type_aliases, dict):
        raise ValueError("episode_config.json scene_type_aliases must be an object")
    global_resolution = resolve_scene_type(scene_type, scene_type_aliases)
    scene["source_type"] = global_resolution.source
    scene["type"] = global_resolution.canonical
    available: dict[str, Path] = {}
    pose_library: dict[str, dict[str, str]] = {}
    shots = []
    expected_start = 0
    for index, source in enumerate(source_shots, 1):
        if source["number"] != index:
            raise ValueError("SHOT numbers must be contiguous from 01")
        clocks = CLOCK.findall(source["timecode"])
        if len(clocks) >= 2:
            stamps = [match.group(0) for match in CLOCK.finditer(source["timecode"])]
        else:
            stamps = [match.group(0) for match in DEC_SECONDS_CLOCK.finditer(source["timecode"])]
        if len(stamps) < 2:
            raise ValueError(f"SHOT {index:02d} needs start and end timecodes")
        start = round(_seconds(stamps[0]) * fps)
        end = round(_seconds(stamps[1]) * fps)
        if abs(start - expected_start) <= 1:
            start = expected_start
        if start != expected_start or end <= start:
            raise ValueError(f"SHOT {index:02d}: timeline must be contiguous and positive")
        expected_start = end
        visual = source.get("HÌNH ẢNH", source.get("HINH ANH", ""))
        voice = source.get("VOICE", "")
        if not visual or not voice:
            raise ValueError(f"SHOT {index:02d}: VOICE and HÌNH ẢNH are required")
        source_characters = [name.strip() for name in source.get("CHARACTERS", "").split(",") if name.strip()]
        characters: list[str] = []
        identifier = f"SHOT_{index:02d}"
        popup = source.get("POPUP", "")
        actions: dict[str, list[dict]] = {}
        zoom_mode, target_zoom, preferred_provider, zoom_location = _extract_zoom_directive(source, visual, voice)
        raw_cam_rule = str(source.get("CAMERA RULE", "") or "").strip()
        raw_motion_cf = str(source.get("MOTION RULE", "") or "").casefold()
        if raw_cam_rule:
            resolved_camera_rule = raw_cam_rule
        elif zoom_mode == "facility_closeup":
            resolved_camera_rule = "overhead_locked" if ("hold" in raw_motion_cf or "locked" in raw_motion_cf) else "slow_push_in"
        elif "overhead_locked" in raw_motion_cf or ("locked" in raw_motion_cf and "push" not in raw_motion_cf):
            resolved_camera_rule = "overhead_locked"
        elif index == 1:
            resolved_camera_rule = "wide_establish"
        else:
            resolved_camera_rule = "smooth_fly_to"
        configured_camera = config.get("cameras", {}).get(identifier, {})
        camera = configured_camera or _camera_plan(resolved_camera_rule, actions, scene)
        raw_sfx = source.get("SFX", "").strip()
        explicit_silence = raw_sfx.casefold() in ("none", "không", "khong")
        requested_scene_type = source.get("SCENE TYPE", scene_type)
        plan_root = config.get("scene_type_plan", {})
        planned_scene = (plan_root.get("shots", {}).get(identifier, {})
                         if isinstance(plan_root, dict) else {})
        planned_family = planned_scene.get("scene_family") if isinstance(planned_scene, dict) else None
        scene_resolution = resolve_scene_type("map_studio_stage", scene_type_aliases)
        configured_overlays = list(config.get("overlays", {}).get(
            identifier, [{"type": "kinetic_popup", "text": popup}] if popup else []
        ))
        if popup and identifier not in config.get("overlays", {}):
            motion_tokens = {part.strip().casefold() for part in
                             source.get("MOTION RULE", "").split(",")}
            if "count_up" in motion_tokens and re.search(r"\d", popup):
                configured_overlays = [{"type": "data_callout", "text": popup,
                                        "delay": .13, "reveal": .32, "end": .91}]
            elif "kinetic_headline" in motion_tokens:
                configured_overlays = [{"type": "kinetic_headline", "text": popup,
                                        "delay": .10, "reveal": .25, "end": .88}]
            if "data_callout" in motion_tokens and not any(
                    item.get("type") == "data_callout" for item in configured_overlays):
                def _pick_positive_pct(src_text: str) -> str:
                    prohibit_re = re.compile(
                        r"(?:tuyệt đối không|không chuyển|không hiển thị|không gắn|không dùng|"
                        r"không phải|không nên|không được|tránh|cấm|do not|never|avoid)",
                        re.I,
                    )
                    if prohibit_re.search(str(src_text or "")) and src_text is visual and popup:
                        return ""
                    for clause in re.split(r"[.!?\n;—–]+", str(src_text or "")):
                        if prohibit_re.search(clause):
                            continue
                        pct_m = re.search(r"[−-]?\d+(?:[.,]\d+)?\s*%", clause)
                        if pct_m:
                            return pct_m.group(0).replace("−", "-").replace(" ", "")
                    return ""

                statistic = _pick_positive_pct(voice) or ("" if popup else _pick_positive_pct(visual))
                if statistic:
                    configured_overlays.append({"type": "data_callout",
                                                "text": statistic,
                                                "top": .29, "delay": .27,
                                                "reveal": .29, "end": .87})
        if serious_subject:
            configured_overlays = [
                item for item in configured_overlays
                if str(item.get("type", "")).casefold() != "meme_asset"
            ]
        raw_asset_urls = [
            str(source.get(k, "") or "").strip()
            for k in ("ASSET URL", "IMAGE URL", "PHOTO URL")
        ]
        suppress_auto_photo = any(
            v.casefold() in {"none", "null", "không", "khong", "n/a", "-"}
            for v in raw_asset_urls
            if v
        )
        explicit_asset_url = _clean_script_url(next(
            (
                v
                for v in raw_asset_urls
                if v.casefold() not in {"", "none", "null", "không", "khong", "n/a", "-"}
            ),
            "",
        ))
        if not explicit_asset_url and not suppress_auto_photo:
            m_vis_url = re.search(r"https://[^\s<>\])]+", visual, re.I)
            if m_vis_url:
                explicit_asset_url = _clean_script_url(m_vis_url.group(0))
        asset_credit = (
            source.get("ASSET CREDIT")
            or source.get("IMAGE CREDIT")
            or source.get("PHOTO CREDIT")
            or ""
        ).strip()
        asset_license = (
            source.get("ASSET LICENSE")
            or source.get("IMAGE LICENSE")
            or source.get("PHOTO LICENSE")
            or ""
        ).strip()
        if explicit_asset_url and not asset_license:
            cred_cf = asset_credit.casefold()
            lic_patterns = (
                (r"public\s*domain", "Public Domain"),
                (r"\bcc0\b", "CC0-1.0"),
                (r"cc[\s-]*by[\s-]*sa\s*4\.0", "CC BY-SA 4.0"),
                (r"cc[\s-]*by[\s-]*sa\s*3\.0", "CC BY-SA 3.0"),
                (r"cc[\s-]*by[\s-]*sa\s*2\.5", "CC BY-SA 2.5"),
                (r"cc[\s-]*by[\s-]*sa", "CC BY-SA 4.0"),
                (r"cc[\s-]*by\s*2\.5", "CC BY 2.5"),
                (r"cc[\s-]*by\s*2\.0", "CC BY 2.0"),
                (r"\bcc[\s-]*by\b", "CC BY 4.0"),
            )
            for l_pat, l_val in lic_patterns:
                if re.search(l_pat, cred_cf):
                    asset_license = l_val
                    break
            if not asset_license and (asset_credit or "wikimedia.org" in explicit_asset_url.casefold()):
                asset_license = "Wikimedia Commons / Open Media"
            elif not asset_license and (
                isinstance(source.get("V23_5_INSET"), dict)
                or isinstance(source.get("MAPEFFECT_SPEC"), dict)
                or rich_v23_4_seen
            ):
                asset_license = "Editorial Reference Photo (Authored Script URL)"
                if not asset_credit:
                    asset_credit = "Tư liệu báo chí"
        asset_caption = (
            source.get("ASSET CAPTION")
            or source.get("IMAGE CAPTION")
            or ""
        ).strip()
        shot = {
            "id": identifier,
            "start_frame": start,
            "end_frame": end,
            "voice": voice,
            "visual": visual,
            "popup": popup,
            "asset_url": explicit_asset_url,
            "suppress_auto_photo": suppress_auto_photo,
            "asset_license": asset_license,
            "asset_credit": asset_credit,
            "asset_caption": asset_caption,
            # SCRIPT.MD is authoritative.  Compiled AI accents from a prior
            # run may never replace explicit authored cues on the next run.
            "sfx": ([] if explicit_silence else
                    ([item.strip() for item in raw_sfx.split(",") if item.strip()]
                     if raw_sfx else
                     list(config.get("shot_sfx", {}).get(identifier, [])))),
            "sfx_policy": "explicit_none" if explicit_silence else ("scripted" if raw_sfx else "auto"),
            "motion_rule": source.get("MOTION RULE", "idle_breathing"),
            "camera_rule": resolved_camera_rule,
            "zoom_mode": zoom_mode,
            "target_zoom": target_zoom,
            "preferred_provider": preferred_provider,
            "zoom_location": zoom_location,
            "scene_type": scene_resolution.canonical,
            "source_scene_type": requested_scene_type,
            "scene_type_resolution": "forced_nasa_map_only",
            "characters": characters,
            "source_characters": source_characters,
            "character_policy": "disabled_map_only",
            "overlays": configured_overlays,
            "camera": camera,
            "actions": actions,
            "editorial": dict(config.get("shot_editorial", {}).get(identifier, {})),
            **({"heading_hint": source["HEADING_HINT"]} if source.get("HEADING_HINT") else {}),
            **({"v23_4_vo": source["V23_4_VO"]} if isinstance(source.get("V23_4_VO"), dict) else {}),
            **({"v23_4_spec": source["V23_4_SPEC"]} if isinstance(source.get("V23_4_SPEC"), dict) else {}),
            **(
                {
                    "tactical_overlays": dict(
                        source.get("TACTICAL_OVERLAYS")
                        or (config.get("tactical_overlays") or {}).get(identifier)
                        or {}
                    )
                }
                if (
                    isinstance(source.get("TACTICAL_OVERLAYS"), dict)
                    or isinstance((config.get("tactical_overlays") or {}).get(identifier), dict)
                )
                else {}
            ),
            **(
                {
                    "mapeffect_spec": dict(
                        source.get("MAPEFFECT_SPEC")
                        or (config.get("mapeffect_spec") or {}).get(identifier)
                        or {}
                    )
                }
                if (
                    isinstance(source.get("MAPEFFECT_SPEC"), dict)
                    or isinstance((config.get("mapeffect_spec") or {}).get(identifier), dict)
                )
                else {}
            ),
        }
        if shot["editorial"].get("transition_in"):
            shot["transition_in"] = dict(shot["editorial"]["transition_in"])
        elif bool(config.get("editorial_auto", True)):
            shot["transition_in"] = _map_transition(index - 1, source, fps)
        shots.append(shot)
    from .script_link_assets import resolve_script_images
    resolve_script_images(folder, shots)
    width, height = FORMAT[aspect]
    if contains_map:
        from .hybrid_map_assets import ensure_satellite_map_layer
        scene = ensure_satellite_map_layer(folder, scene, shots, aspect)
    thumb_spec_obj: dict[str, Any] | None = None
    if globals_.get("_THUMBNAIL_V2_SPEC_JSON"):
        try:
            parsed_ts = json.loads(str(globals_["_THUMBNAIL_V2_SPEC_JSON"]))
            if isinstance(parsed_ts, dict):
                thumb_spec_obj = parsed_ts
        except (ValueError, TypeError):
            thumb_spec_obj = None
    result = {
        "episode_id": globals_.get("EPISODE_ID", folder.name),
        **({"title": globals_["TITLE"]} if globals_.get("TITLE") else {}),
        "format": aspect, "width": width, "height": height, "fps": fps,
        "requested_fps": requested_fps,
        "fps_override_reason": fps_override_reason(requested_fps),
        "total_frames": expected_start, "scene": scene, "shots": shots,
        "scene_type_aliases": scene_type_aliases,
        "characters": {name: str(path.relative_to(folder)).replace("\\", "/") for name, path in available.items()},
        "pose_library": pose_library,
        "audio": config.get("audio", {}),
        "content_policy": {"serious_subject": serious_subject,
                           "automatic_memes": bool(config.get("allow_automatic_memes", False))},
        "editorial": {
            "preset": "vertical_map_retention_v1",
            "safe_text_zone": {"top": .08, "bottom": .18, "left": .07, "right": .07},
            "transition_policy": "match_cut_primary_whip_and_speed_ramp_on_motivated_beats",
            **({"thumbnail_v2_spec": thumb_spec_obj} if thumb_spec_obj else {}),
            **config.get("editorial", {}),
        },
        "render_scale": int(config.get("render_scale", 50)),
        "quality_profile": resolve_quality_profile({"quality_profile": config.get("quality_profile", {})}),
    }
    if result["episode_id"] != folder.name:
        raise ValueError("episode_id must match folder name")
    if config.get("entity3d_archetype"):
        result["entity3d_archetype"] = str(config["entity3d_archetype"])
    if config.get("media_auto", False):
        from .script_media_resolver import resolve_timeline_media
        resolve_timeline_media(folder, result)
    (folder / "episode_timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
