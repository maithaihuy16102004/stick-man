"""Build any episode from its own Markdown, configuration, and assets."""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Any

from engine.production_pipeline import audit, lock_timeline_to_spoken_wav, render
from engine.editorial_overlays_v18 import sanitize_credit_text
from engine.production_acceptance import evaluate_episode
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import synthesize_episode, voice_outputs_current


ROOT = Path(__file__).resolve().parent


def select_editorial_preview(timeline: dict) -> dict:
    """Pick complete scripted shots that expose the most distinct edit layers."""
    fps = int(timeline["fps"])
    shots = list(timeline["shots"])
    if not shots:
        raise ValueError("preview requires at least one scripted shot")
    layer = timeline.get("scene", {}).get("map_layer", {})
    shot_positions = {shot["id"]: index for index, shot in enumerate(shots)}

    def features(shot: dict) -> set[str]:
        shot_id = shot["id"]
        result = {"voice"} if shot.get("voice") else set()
        result.update(f"overlay:{item.get('type')}" for item in shot.get("overlays", [])
                      if isinstance(item, dict) and item.get("type"))
        result.update(f"sfx:{name}" for name in shot.get("sfx", []))
        if any(isinstance(item, dict) and item.get("path")
               for item in shot.get("overlays", [])):
            result.add("sourced_image")
        for key, name in (("routes", "route"), ("military_assets", "element"),
                          ("markers", "marker"),
                          ("front_lines", "front_line"), ("control_zones", "control_zone")):
            if any((not isinstance(item.get("visible_shots"), list)
                    or shot_id in item["visible_shots"])
                   and shot_positions.get(item.get("reveal_shot"), -1) <= shot_positions[shot_id]
                   for item in layer.get(key, []) if isinstance(item, dict)):
                result.add(name)
        for country in layer.get("countries", []):
            if not isinstance(country, dict) or not country.get("flag_path"):
                continue
            reveal = country.get("reveal_shot")
            if not reveal or reveal == shot_id or (country.get("persist_after_reveal") and
                                                  shot_positions.get(reveal, len(shots)) < shot_positions[shot_id]):
                result.add("country_flag")
        return result

    durations = [(int(s["end_frame"]) - int(s["start_frame"])) / fps for s in shots]
    candidates = []
    # Keep source order and neighboring shots. A nonadjacent montage made
    # voice, camera and route continuity jump even when its coverage was high.
    index_groups = [tuple(range(start, end)) for start in range(len(shots))
                    for end in range(start + 1, len(shots) + 1)]
    for indices in index_groups:
        seconds = sum(durations[index] for index in indices)
        if seconds > 18.0 or seconds < min(8.0, sum(durations)):
            continue
        covered = set().union(*(features(shots[index]) for index in indices))
        continuity = sum(b == a + 1 for a, b in zip(indices, indices[1:]))
        score = (len(covered) * 10 + 35 * ("sourced_image" in covered)
                 + 25 * ("route" in covered) + 20 * ("element" in covered)
                 + 15 * ("country_flag" in covered) + 5 * continuity)
        candidates.append((score, -indices[0], indices, covered))
    if not candidates:
        raise ValueError("preview needs complete scripted shots totaling at most 18 seconds")
    _, _, indices, covered = max(candidates)
    selected = [copy.deepcopy(shots[index]) for index in indices]
    result = copy.deepcopy(timeline)
    cursor = 0
    for shot in selected:
        duration_frames = int(shot["end_frame"]) - int(shot["start_frame"])
        shot["start_frame"] = cursor
        cursor += duration_frames
        shot["end_frame"] = cursor
    result["shots"] = selected
    result["total_frames"] = cursor
    first_frame = int(shots[indices[0]]["start_frame"])
    last_frame = int(shots[indices[-1]]["end_frame"])
    voice_lock = result.get("voice_timeline_lock")
    if isinstance(voice_lock, dict):
        selected_ids = {shot["id"] for shot in selected}
        voice_lock["shots"] = [item for item in voice_lock.get("shots", [])
                               if item.get("shot_id") in selected_ids]
        for item in voice_lock["shots"]:
            item["start_frame"] = int(item["start_frame"]) - first_frame
            item["end_frame"] = int(item["end_frame"]) - first_frame
        voice_lock["locked_total_frames"] = cursor
        voice_lock["authored_total_frames"] = sum(
            int(item.get("authored_frames", item["end_frame"] - item["start_frame"]))
            for item in voice_lock["shots"])
    editorial = result.get("editorial")
    if isinstance(editorial, dict):
        kept_effects = []
        for effect in editorial.get("effects") or []:
            if not isinstance(effect, dict) or "start_frame" not in effect:
                continue
            start = int(effect["start_frame"])
            end = start + int(effect.get("duration_frames", 0))
            clipped_start = max(start, first_frame)
            clipped_end = min(end, last_frame)
            if clipped_end <= clipped_start:
                continue
            copy_effect = dict(effect)
            copy_effect["start_frame"] = clipped_start - first_frame
            copy_effect["duration_frames"] = clipped_end - clipped_start
            kept_effects.append(copy_effect)
        editorial["effects"] = kept_effects
    result["width"], result["height"] = ((720, 1280) if result["format"] == "9:16"
                                           else (1280, 720))
    result["delivery_mode"] = "SCRIPT_PREVIEW"
    result["preview_selection"] = {
        "strategy": "editorial_coverage_complete_shots",
        "shot_ids": [shot["id"] for shot in selected],
        "duration_seconds": cursor / fps,
        "features": sorted(covered),
        "uncovered_features": sorted(set().union(*(features(shot) for shot in shots)) - covered),
    }
    return result


from engine.editorial_copy import (
    compact_phrase as _compact_phrase,
    extract_key_phrases as _extract_key_phrases,
    extract_vietnamese_stat as _extract_vietnamese_stat,
    split_caption_clauses as _split_caption_clauses,
)


def _extract_shot_semantics(
    shot: dict[str, Any],
    index: int,
    shots: list[dict[str, Any]],
    map_layer: dict[str, Any],
) -> dict[str, Any]:
    """Derive viewer-safe Vietnamese labels solely from authored script and map_layer."""
    shot_id = str(shot["id"])
    existing = list(shot.get("overlays") or [])
    voice = str(shot.get("voice") or "")
    visual = str(shot.get("visual") or "")
    popup = str(shot.get("popup") or "").strip()

    countries = [
        dict(c) for c in (map_layer.get("countries") or [])
        if isinstance(c, dict) and str(c.get("name") or "").strip()
    ]
    local_countries = [c for c in countries if str(c.get("reveal_shot") or "") == shot_id] or countries
    routes = [dict(r) for r in (map_layer.get("routes") or []) if isinstance(r, dict)]
    local_route = next(
        (r for r in routes if str(r.get("reveal_shot") or "") == shot_id or shot_id in (r.get("visible_shots") or [])),
        routes[0] if routes else None,
    )
    country_names = [
        str(c.get("display_name") or c.get("name") or "").strip()
        for c in local_countries
        if str(c.get("display_name") or c.get("name") or "").strip()
    ]
    start_label = str((local_route or {}).get("start_label") or "").strip()
    end_label = str((local_route or {}).get("end_label") or "").strip()

    stat_phrase = _extract_vietnamese_stat(voice)

    hud_label = next(
        (str(o.get("label")) for o in existing if o.get("type") == "progress_hud" and o.get("label")),
        "",
    )
    if not hud_label:
        if start_label and end_label:
            hud_label = _compact_phrase(f"{start_label} – {end_label}", 4, 24).upper()
        elif len(country_names) >= 2:
            hud_label = _compact_phrase(f"{country_names[0]} – {country_names[1]}", 4, 24).upper()
        elif country_names:
            hud_label = _compact_phrase(f"BẢN ĐỒ · {country_names[0]}", 4, 24).upper()
        else:
            hud_label = _compact_phrase(popup or visual, 4, 24).upper() or f"BƯỚC {index + 1}"

    callout_candidate = next(
        (str(o.get("text")) for o in existing if o.get("type") == "data_callout" and o.get("text")),
        "",
    ) or (popup if re.search(r"\d", popup) else "") or stat_phrase
    is_popup_callout = bool(popup and callout_candidate == popup)
    callout_text = (
        _compact_phrase(
            callout_candidate,
            7 if is_popup_callout else 4,
            34 if is_popup_callout else 22,
        ).upper()
        if (callout_candidate and re.search(r"\d", callout_candidate))
        else ""
    )

    key_phrases = _extract_key_phrases(voice, max_phrases=4, max_words=4, max_chars=24)

    loc_existing = next((o for o in existing if o.get("type") == "location_data_label"), None)
    if loc_existing:
        loc_single = (
            str(loc_existing.get("label") or "ĐỊA LÝ").upper(),
            _compact_phrase(str(loc_existing.get("value") or ""), 4, 24).upper(),
        )
    elif start_label and end_label:
        loc_single = ("TUYẾN KẾT NỐI", _compact_phrase(f"{start_label} – {end_label}", 4, 22).upper())
    elif len(country_names) >= 2:
        loc_single = ("ĐỐI CHIẾU", _compact_phrase(f"{country_names[0]} – {country_names[1]}", 4, 22).upper())
    elif country_names:
        loc_single = ("TRỌNG TÂM", _compact_phrase(country_names[0], 3, 22).upper())
    else:
        loc_single = ("TRỌNG TÂM", _compact_phrase(popup or (key_phrases[0] if key_phrases else visual), 4, 22).upper() or hud_label)

    if start_label and end_label:
        loc_left = ("XUẤT PHÁT", _compact_phrase(start_label, 3, 18).upper())
        loc_right = ("ĐÍCH ĐẾN", _compact_phrase(end_label, 3, 18).upper())
    elif len(country_names) >= 2:
        loc_left = ("KHU VỰC 1", _compact_phrase(country_names[0], 3, 18).upper())
        loc_right = ("KHU VỰC 2", _compact_phrase(country_names[1], 3, 18).upper())
    else:
        p1 = key_phrases[0] if key_phrases else (popup or hud_label)
        p2 = stat_phrase or (key_phrases[1] if len(key_phrases) > 1 else loc_single[1])
        loc_left = ("ĐIỂM NHẤN", _compact_phrase(p1, 4, 20).upper() or hud_label)
        loc_right = ("DỮ LIỆU", _compact_phrase(p2, 4, 20).upper() or loc_single[1])

    kw_existing = next((str(o.get("text")) for o in existing if o.get("type") == "keyword_badge" and o.get("text")), "")
    if kw_existing:
        kw_primary = _compact_phrase(kw_existing, 4, 24).upper()
    else:
        kw_primary = _compact_phrase(popup or (country_names[0] if country_names else (key_phrases[0] if key_phrases else hud_label)), 4, 22).upper() or hud_label
    fallback_tail = key_phrases[-1] if (key_phrases and len(key_phrases[-1].split()) >= 2) else (stat_phrase or loc_single[1])
    kw_secondary = _compact_phrase(fallback_tail, 4, 24).upper() or kw_primary

    preserved_special = [
        copy.deepcopy(o) for o in existing
        if str(o.get("type") or "") in {
            "tectonic_divergence", "scientific_flow_field", "timezone_calendar_gag",
            "canal_lock_diagram", "equal_area_comparison", "documentary_photo_callout",
            "map_tape_label", "meme_asset", "comparison_bars", "reference_photo",
        }
    ]
    return {
        "hud_label": hud_label,
        "callout_text": callout_text,
        "caption_text": voice,
        "popup": popup,
        "key_phrases": [p.upper() for p in key_phrases if p],
        "key_phrases_cased": [p[:1].upper() + p[1:] for p in key_phrases if p],
        "loc_single": loc_single,
        "loc_left": loc_left,
        "loc_right": loc_right,
        "kw_primary": kw_primary,
        "kw_secondary": kw_secondary,
        "teaser_follow": _compact_phrase(popup or f"{loc_single[0]} · {loc_single[1]}", 5, 32).upper(),
        "preserved_special": preserved_special,
    }


def _fold_vi(text: Any) -> str:
    value = unicodedata.normalize("NFD", str(text or "").casefold())
    stripped = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


_COUNTRY_LABEL_ALIASES: dict[str, str] = {
    "afghanistan": "AFG", "ai cap": "EGY", "egypt": "EGY",
    "algeria": "DZA", "angieri": "DZA", "anh": "GBR", "uk": "GBR", "united kingdom": "GBR",
    "an do": "IND", "india": "IND", "argentina": "ARG", "australia": "AUS",
    "a rap xe ut": "SAU", "saudi arabia": "SAU", "austria": "AUT",
    "ba lan": "POL", "poland": "POL", "bangladesh": "BGD", "belgium": "BEL",
    "bhutan": "BTN", "bo dao nha": "PRT", "portugal": "PRT", "bolivia": "BOL",
    "brazil": "BRA", "braxin": "BRA", "campuchia": "KHM", "cam pu chia": "KHM", "cambodia": "KHM",
    "canada": "CAN", "chile": "CHL", "china": "CHN", "trung quoc": "CHN",
    "colombia": "COL", "cuba": "CUB", "dai loan": "TWN", "taiwan": "TWN",
    "dan mach": "DNK", "denmark": "DNK", "djibouti": "DJI", "duc": "DEU", "germany": "DEU",
    "ecuador": "ECU", "eritrea": "ERI", "ethiopia": "ETH", "fiji": "FJI",
    "france": "FRA", "phap": "FRA", "greece": "GRC", "hy lap": "GRC",
    "greenland": "GRL", "ha lan": "NLD", "netherlands": "NLD",
    "han quoc": "KOR", "south korea": "KOR", "hoa ky": "USA", "united states": "USA",
    "united states of america": "USA", "us": "USA", "usa": "USA",
    "iceland": "ISL", "indonesia": "IDN", "nam duong": "IDN",
    "iran": "IRN", "iraq": "IRQ", "i rac": "IRQ", "israel": "ISR", "italy": "ITA",
    "japan": "JPN", "nhat ban": "JPN", "nhat": "JPN", "jordan": "JOR",
    "kazakhstan": "KAZ", "kenya": "KEN", "kiribati": "KIR",
    "laos": "LAO", "lao": "LAO", "libya": "LBY", "malaysia": "MYS", "ma lai xi a": "MYS",
    "mauritania": "MRT", "mexico": "MEX", "me hi co": "MEX",
    "mong co": "MNG", "mongolia": "MNG", "morocco": "MAR", "maroc": "MAR",
    "myanmar": "MMR", "na uy": "NOR", "norway": "NOR", "namibia": "NAM",
    "nam phi": "ZAF", "south africa": "ZAF", "nepal": "NPL", "new zealand": "NZL",
    "nga": "RUS", "lien bang nga": "RUS", "russia": "RUS", "russian federation": "RUS",
    "north korea": "PRK", "trieu tien": "PRK", "oman": "OMN",
    "pakistan": "PAK", "panama": "PAN", "papua new guinea": "PNG", "peru": "PER",
    "phan lan": "FIN", "finland": "FIN", "philippines": "PHL", "phi lip pin": "PHL",
    "qatar": "QAT", "samoa": "WSM", "singapore": "SGP", "xin ga po": "SGP",
    "somalia": "SOM", "sri lanka": "LKA", "sudan": "SDN", "xu dang": "SDN",
    "sweden": "SWE", "thuy dien": "SWE", "switzerland": "CHE", "thuy si": "CHE",
    "syria": "SYR", "xy ri": "SYR", "tanzania": "TZA",
    "tay ban nha": "ESP", "spain": "ESP", "thai lan": "THA", "thailand": "THA",
    "tho nhi ky": "TUR", "turkey": "TUR", "turkiye": "TUR",
    "tonga": "TON", "turkmenistan": "TKM",
    "uae": "ARE", "united arab emirates": "ARE", "tieu vuong quoc a rap": "ARE",
    "ucraina": "UKR", "ukraina": "UKR", "ukraine": "UKR", "uzbekistan": "UZB",
    "venezuela": "VEN", "viet nam": "VNM", "vietnam": "VNM", "yemen": "YEM",
}

# Diacritic-exact aliases for short/ambiguous Vietnamese country names.
_COUNTRY_ACCENTED_SHORT: dict[str, str] = {
    "mỹ": "USA", "nước mỹ": "USA", "hoa kỳ": "USA",
    "úc": "AUS", "nước úc": "AUS",
    "nga": "RUS", "nước nga": "RUS",
    "nhật": "JPN", "nhật bản": "JPN",
    "anh": "GBR", "nước anh": "GBR", "vương quốc anh": "GBR",
    "đức": "DEU", "nước đức": "DEU",
    "pháp": "FRA", "nước pháp": "FRA",
    "ý": "ITA", "nước ý": "ITA",
    "bỉ": "BEL", "nước bỉ": "BEL",
    "áo": "AUT", "nước áo": "AUT",
}


def _match_country_flag_path(
    folder: Path,
    map_layer: dict[str, Any],
    label: Any,
) -> str | None:
    """Match an overlay location label to the exact country flag file in the episode."""
    raw_low = " ".join(str(label or "").casefold().split())
    if not raw_low or re.search(r"[/–—]|\s-\s", raw_low):
        return None
    clean = re.sub(r"[^a-z0-9]+", " ", _fold_vi(raw_low)).strip()
    if not clean:
        return None

    flag_files: dict[str, str] = {}
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]
    country_names: dict[str, list[str]] = {}
    for item in countries:
        iso3 = str(item.get("iso_a3") or "").strip().upper()
        rel = str(item.get("flag_path") or "").strip()
        if not rel and iso3:
            rel = f"assets/flags/{iso3}.png"
        if not rel or not (folder / rel).is_file():
            continue
        key_iso = iso3 or Path(rel).stem.upper()
        flag_files.setdefault(key_iso, rel)
        for field in (item.get("display_name"), item.get("name"), key_iso):
            folded = re.sub(r"[^a-z0-9]+", " ", _fold_vi(field)).strip()
            if folded:
                country_names.setdefault(folded, []).append(key_iso)

    flags_dir = folder / "assets" / "flags"
    if flags_dir.is_dir():
        for png in sorted(flags_dir.glob("*.png")):
            flag_files.setdefault(png.stem.upper(), f"assets/flags/{png.name}")
    if not flag_files:
        return None

    try:
        from engine.script_country_flags import COUNTRY_ALIASES_VI
    except ImportError:
        COUNTRY_ALIASES_VI = {}

    alias_map: dict[str, str] = dict(_COUNTRY_LABEL_ALIASES)
    accent_map: dict[str, str] = dict(_COUNTRY_ACCENTED_SHORT)
    for k, v in COUNTRY_ALIASES_VI.items():
        lk = " ".join(str(k or "").casefold().split())
        iso = str(v or "").strip().upper()
        if lk and iso:
            accent_map.setdefault(lk, iso)
            fk = re.sub(r"[^a-z0-9]+", " ", _fold_vi(lk)).strip()
            if fk and len(fk) >= 4:
                alias_map.setdefault(fk, iso)

    # 1) Exact accented or full-country match first (allows hyphenated single names like Timor-Leste)
    clean_raw_tokens = re.sub(r"[^\w]+", " ", raw_low).strip()
    if clean_raw_tokens in accent_map and accent_map[clean_raw_tokens] in flag_files:
        return flag_files[accent_map[clean_raw_tokens]]
    for iso3 in country_names.get(clean, ()):
        if iso3 in flag_files:
            return flag_files[iso3]
    if clean.upper() in flag_files:
        return flag_files[clean.upper()]
    if clean in alias_map and alias_map[clean] in flag_files and len(clean) >= 2 and clean not in {"y", "my", "bi", "ao", "uc", "nga", "anh", "duc", "nhat"}:
        return flag_files[alias_map[clean]]

    # Unspaced hyphen that is not a known single country (e.g. "AI CẬP-SUDAN") is treated as composite
    if "-" in raw_low:
        return None

    # 2) Boundary match against exact accented country tokens (prevents "ngã"/"ảnh"/"lý" collisions)
    for tok, iso3 in sorted(accent_map.items(), key=lambda kv: len(kv[0]), reverse=True):
        if iso3 in flag_files and re.search(rf"(?:^|\s){re.escape(tok)}(?:$|\s)", clean_raw_tokens):
            return flag_files[iso3]

    # 3) Boundary match against multi-char folded aliases & map_layer names
    candidates: list[tuple[str, str]] = []
    for name_key, isos in country_names.items():
        if len(name_key) >= 4:
            for iso3 in isos:
                candidates.append((name_key, iso3))
    for alias_key, iso3 in alias_map.items():
        if len(alias_key) >= 4 and iso3 in flag_files:
            candidates.append((alias_key, iso3))
    for cand_key, iso3 in sorted(candidates, key=lambda kv: len(kv[0]), reverse=True):
        if iso3 in flag_files and re.search(rf"(?:^|\s){re.escape(cand_key)}(?:$|\s)", clean):
            return flag_files[iso3]
    return None


def _resolve_shot_flag_paths(folder: Path, map_layer: dict[str, Any], shot_id: str) -> list[str]:
    """Return existing episode-relative country flag PNG paths relevant to shot_id."""
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]
    local = [c for c in countries if str(c.get("reveal_shot") or "") == shot_id] or countries
    paths: list[str] = []
    for item in local:
        rel = str(item.get("flag_path") or "").strip()
        if not rel and item.get("iso_a3"):
            rel = f"assets/flags/{str(item['iso_a3']).upper()}.png"
        if rel and (folder / rel).is_file() and rel not in paths:
            paths.append(rel)
    return paths


def _pick_eyebrow(index: int, total_shots: int, sem: dict[str, Any], shot: dict[str, Any]) -> str:
    """Derive a crisp uppercase Vietnamese eyebrow pill for kinetic headlines."""
    if index == 0:
        return "SỰ THẬT GÂY SỐC"
    if total_shots >= 3 and index == total_shots - 1:
        return "CÚ TWIST CUỐI"
    folded = _fold_vi(f"{shot.get('voice', '')} {shot.get('popup', '')}")
    if any(k in folded for k in ("vi sao", "tai sao", "co che", "ly do")):
        return "CƠ CHẾ ẨN"
    if any(k in folded for k in ("%", "km", "ty", "trieu", "gap ")):
        return "SỐ LIỆU THỰC"
    if len(sem.get("loc_left", ("", ""))[1]) and len(sem.get("loc_right", ("", ""))[1]):
        return "ĐỐI CHIẾU BẢN ĐỒ"
    return "ĐIỂM NÓNG ĐỊA LÝ"


def _select_v18_diagram(
    shot: dict[str, Any],
    sem: dict[str, Any],
    map_layer: dict[str, Any],
    folder: Path,
    used_diagrams: set[str],
) -> tuple[str, dict[str, Any]] | None:
    """Semantically match a multi-stage VEBAY 18/19 diagram without episode hardcoding."""
    raw = f"{shot.get('voice', '')} {shot.get('visual', '')} {shot.get('popup', '')} {shot.get('on_screen_text', '')}"
    folded = _fold_vi(raw)

    if "ocean_depth_profile" not in used_diagrams and any(
        k in folded for k in ("do sau", "day bien", "4.000 m", "4000 m", "4.000m", "chim xuong", "nghia dia")
    ):
        depth_lbl = "4.000 M" if any(k in folded for k in ("4.000", "4000")) else (sem["callout_text"] or "4.000 M")
        is_space_cemetery = any(k in folded for k in ("tau vu tru", "ve tinh", "nghia dia", "420"))
        used_diagrams.add("ocean_depth_profile")
        return (
            "ocean_depth_profile",
            {
                "title": "MẶT CẮT ĐỘ SÂU ĐÁY BIỂN",
                "depth_label": depth_lbl,
                "subtitle": "NGHĨA ĐỊA TÀU VŨ TRỤ" if is_space_cemetery else "TẦNG NƯỚC SÂU ĐẠI DƯƠNG",
                "top": 0.35,
                "reveal": 0.14,
                "easing": "easeInOutCubic",
            },
        )

    if "orbital_altitude_diagram" not in used_diagrams and any(
        k in folded for k in ("quy dao", "tram vu tru", "iss", "phi hanh gia", "bay qua dau", "400 km", "400km")
    ):
        alt_lbl = "ISS BAY QUA: ~400 KM" if ("400" in folded or "iss" in folded) else f"QUỸ ĐẠO: {sem['callout_text'] or '~400 KM'}"
        dist_lbl = "ĐẤT LIỀN: 2.688 KM" if any(k in folded for k in ("2.688", "2688", "nemo")) else "KHOẢNG CÁCH BỀ MẶT"
        used_diagrams.add("orbital_altitude_diagram")
        return (
            "orbital_altitude_diagram",
            {
                "title": "KHOẢNG CÁCH QUỸ ĐẠO · KHI BAY QUA",
                "altitude_label": alt_lbl,
                "distance_label": dist_lbl,
                "top": 0.35,
                "reveal": 0.14,
                "easing": "easeInOutCubic",
            },
        )

    if "strait_width_caliper" not in used_diagrams and (
        any(k in folded for k in ("nut co chai", "phillip channel", "chieu rong", "2,8 km", "2.8 km", "siet hep", "hep chi con", "be ngang"))
        or ("eo bien" in folded and any(w in folded for w in ("hep", "rong", "km", "kilomet")) and "%" not in sem["callout_text"])
        or (("kenh suez" in folded or "kenh dao suez" in folded or "xuy-e" in folded) and any(w in folded for w in ("hep", "tau container", "300 m", "luong")))
    ):
        has_28 = any(k in folded for k in ("2,8", "2.8"))
        is_suez_strait = ("suez" in folded or "xuy-e" in folded) and not has_28
        w_lbl = (
            "PHILLIP CHANNEL · HẸP 2,8 KM"
            if has_28
            else ("KÊNH ĐÀO SUEZ · LUỒNG HẸP" if is_suez_strait else (f"EO BIỂN · {sem['callout_text']}" if sem["callout_text"] else "EO BIỂN HẸP CHIẾN LƯỢC"))
        )
        used_diagrams.add("strait_width_caliper")
        return (
            "strait_width_caliper",
            {
                "width_label": w_lbl,
                "subtitle": "TÀU CONTAINER QUA KÊNH ĐÀO" if is_suez_strait else "TÀU CONTAINER QUA KÊNH HẸP",
                "top": 0.35,
                "reveal": 0.14,
                "easing": "easeInOutCubic",
            },
        )

    if "river_confluence_diagram" not in used_diagrams and (
        any(k in folded for k in ("hop luu", "nile trang", "nile xanh", "khartoum", "hai nhanh song"))
        or ("nile" in folded and any(k in folded for k in ("nhanh", "hop luu", "chay ve bac")))
    ):
        used_diagrams.add("river_confluence_diagram")
        return (
            "river_confluence_diagram",
            {
                "title": "HỢP LƯU NILE TRẮNG & NILE XANH",
                "top": 0.35,
                "reveal": 0.14,
                "easing": "easeInOutCubic",
            },
        )

    if "tectonic_divergence" not in used_diagrams and any(
        k in folded for k in ("kien tao", "dut gay", "vet nut", "tach roi", "tach gian")
    ):
        left_plate = sem["loc_left"][1][:18] or "MẢNG TÂY"
        right_plate = sem["loc_right"][1][:18] or "MẢNG ĐÔNG"
        if "bac my" in folded and "a au" in folded:
            left_plate, right_plate = "MẢNG BẮC MỸ", "MẢNG Á–ÂU"
        elif "phi" in folded and ("nut" in folded or "somali" in folded or "dong phi" in folded):
            left_plate, right_plate = "MẢNG CHÂU PHI", "MẢNG SOMALI"
        used_diagrams.add("tectonic_divergence")
        return (
            "tectonic_divergence",
            {
                "x": 0.50, "y": 0.46,
                "left_label": left_plate, "right_label": right_plate,
                "disclosure": "SƠ ĐỒ MINH HỌA: TÁCH GIÃN KIẾN TẠO",
                "reveal": 0.14, "easing": "easeInOutCubic",
            },
        )

    if "canal_lock_diagram" not in used_diagrams and (
        "suez" not in folded and "xuy-e" not in folded and "khong co au tau" not in folded
    ) and any(
        k in folded for k in ("au tau", "thang may nuoc", "kenh dao panama")
    ):
        used_diagrams.add("canal_lock_diagram")
        return ("canal_lock_diagram", {"top": 0.36, "reveal": 0.14, "easing": "easeInOutCubic"})

    if "timezone_calendar_gag" not in used_diagrams and any(
        k in folded for k in ("mui gio", "doi ngay", "cach nhau 21", "cach nhau 24")
    ):
        left_t = f"{sem['loc_left'][1][:14]} (TÂY)"
        right_t = f"{sem['loc_right'][1][:14]} (ĐÔNG)"
        gag = "CÁCH VÀI KM · LỆCH NHAU CẢ NGÀY!"
        if "21" in folded:
            gag = "CÁCH NHAU 3,8 KM · LỆCH 21 GIỜ!"
        used_diagrams.add("timezone_calendar_gag")
        return (
            "timezone_calendar_gag",
            {
                "y": 0.42, "left_title": left_t, "left_day": "NGÀY MAI",
                "right_title": right_t, "right_day": "HÔM NAY",
                "gag_text": gag, "reveal": 0.12, "easing": "easeOutBack",
            },
        )

    dataset_rel = str(map_layer.get("boundary_dataset") or "assets/natural_earth/ne_10m_admin_0_countries.geojson")
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict) and c.get("iso_a3")]
    if (
        "equal_area_comparison" not in used_diagrams
        and len(countries) >= 2
        and (folder / dataset_rel).is_file()
        and any(k in folded for k in ("dien tich", "mercator", "gap doi", "gap ba", "thu nho", "phong dai"))
    ):
        iso_a = str(countries[0]["iso_a3"]).upper()
        iso_b = str(countries[1]["iso_a3"]).upper()
        if iso_a != iso_b:
            used_diagrams.add("equal_area_comparison")
            return (
                "equal_area_comparison",
                {
                    "iso_a": iso_a,
                    "iso_b": iso_b,
                    "label_a": str(countries[0].get("display_name") or iso_a).upper(),
                    "label_b": str(countries[1].get("display_name") or iso_b).upper(),
                    "boundary_dataset": dataset_rel,
                    "top": 0.315, "height": 0.335, "reveal": 0.14, "easing": "easeInOutCubic",
                },
            )

    if (
        "scientific_flow_field" not in used_diagrams
        and any(k in folded for k in ("bac cuc", "nam cuc", "bang tan", "hai luu", "dong chay", "gio manh", "el nino"))
        and not any(g in folded for g in ("song nile", "hop luu", "do sau", "day bien", "iss", "tram vu tru"))
    ):
        is_ice = any(k in folded for k in ("bac cuc", "nam cuc", "bang tan", "bang tuyet"))
        mode = "sea_ice" if is_ice else "el_nino"
        legend = (
            [["VÙNG BĂNG GIÁ", [165, 232, 255]], ["LUỒNG GIÓ LẠNH", [220, 248, 255]]]
            if is_ice
            else [["DÒNG LƯU CHUYỂN", [255, 102, 54]], ["HƯỚNG DỊCH CHUYỂN", [255, 198, 92]]]
        )
        used_diagrams.add("scientific_flow_field")
        return (
            "scientific_flow_field",
            {
                "mode": mode, "x": 0.11, "y": 0.36, "x1": 0.89, "y1": 0.64,
                "legend": legend, "reveal": 0.14, "easing": "easeInOutCubic",
            },
        )

    return None


def apply_preset_to_timeline(timeline: dict, preset: dict, folder: Path) -> dict:
    """Apply a reference style preset without modifying map_layer, voice lock, or hardcoding episode content."""
    if bool(preset.get("enable_v23")):
        from engine.v23.pipeline import apply_v23_to_timeline
        return apply_v23_to_timeline(timeline, preset, folder)

    if bool(preset.get("enable_3d_entities")):
        from engine.entity_3d.generalized_3d_director import prepare_3d_styled_timeline
        for _sh in timeline.get("shots") or []:
            _pop = str(_sh.get("popup") or _sh.get("headline") or "").strip()
            if _pop and not _sh.get("_v23_1_callout"):
                _sh["_v23_1_callout"] = _pop
        return prepare_3d_styled_timeline(timeline, preset, folder, apply_preset_to_timeline)

    from engine.art_direction_v19 import DASHBOARD_WIDGET_TYPES, deduplicate_shot_overlays, extract_fact_numbers
    from engine.director_animation_compiler import compile_reference_edit_plan
    from engine.sfx_engine import materialize_episode_sfx

    name = str(preset["name"])
    styled = copy.deepcopy(timeline)
    styled["preset_config"] = copy.deepcopy(preset)
    styled["output_suffix"] = f"_{name}"
    fps = max(1, int(styled.get("fps") or 60))
    pacing_cfg = dict(preset.get("pacing") or {})
    anim = dict(preset.get("animation") or {})
    trans = dict(preset.get("transitions") or {})
    sfx_cfg = dict(preset.get("sfx") or {})
    overlay_prof = dict(preset.get("overlay_profile") or {})
    map_layer = dict(styled.get("scene", {}).get("map_layer") or {})
    is_curious_earth = str(
        preset.get("art_direction_profile")
        or overlay_prof.get("art_direction_profile")
        or ""
    ).strip().lower() == "curious_earth"
    styled["art_direction_profile"] = "curious_earth" if is_curious_earth else ""
    if preset.get("country_identity"):
        styled["country_identity"] = copy.deepcopy(preset["country_identity"])
    if preset.get("map_visuals"):
        styled["map_visuals"] = copy.deepcopy(preset["map_visuals"])

    show_subtitles = bool(overlay_prof.get("subtitles", False))
    show_progress_hud = bool(overlay_prof.get("show_progress_hud", True))
    rich_master = name in {"vebay_master", "vebay_v23_3d"} and bool(overlay_prof.get("rich_media_enrichment", False))
    v19_cinematic = rich_master and str(overlay_prof.get("editorial_mode") or "") == "v19_cinematic"
    allow_dashboard_widgets = bool(overlay_prof.get("allow_dashboard_widgets", True))
    transition_cycle = [str(item) for item in (trans.get("transition_cycle") or []) if str(item).strip()]
    aspect = max(0.3, int(styled.get("width", 1080)) / max(1, int(styled.get("height", 1920))))

    def _lane_bounds(lane_kind: str, cfg: dict[str, Any]) -> tuple[float, float, float, float]:
        if lane_kind == "teaser_strip":
            ty = max(0.15, float(cfg.get("top", 0.268)))
            return (0.10, ty, 0.90, min(0.80, ty + 0.075 * aspect))
        if lane_kind == "data_callout":
            ty = max(0.18, min(0.64, float(cfg.get("top", 0.36))))
            return (0.28, max(0.15, ty - 0.035 * aspect), 0.72, min(0.80, ty + 0.16 * aspect))
        if lane_kind == "radial_stat_gauge":
            cx = max(0.21, min(0.79, float(cfg.get("x", 0.30))))
            cy = max(0.25, min(0.70, float(cfg.get("y", 0.39))))
            return (max(0.10, cx - 0.13), max(0.15, cy - 0.13 * aspect),
                    min(0.90, cx + 0.13), min(0.80, cy + 0.13 * aspect))
        if lane_kind == "corridor_compare_banner":
            bh = min((0.80 - 0.15) * 0.22, 0.125 * min(1.0, aspect))
            ty = max(0.15, min(0.80 - bh, float(cfg.get("top", 0.675))))
            return (0.10, ty, 0.90, min(0.80, ty + bh))
        if lane_kind == "kinetic_headline":
            ty = max(0.155, min(0.64, float(cfg.get("top", 0.275))))
            base_h = 0.135 * aspect
            head_h = max(base_h, 0.095) if cfg.get("eyebrow") else base_h
            return (0.10, ty, 0.90, min(0.80, ty + head_h))
        if lane_kind == "keyword_badge":
            bx = max(0.10, min(0.60, float(cfg.get("x", 0.10))))
            by = max(0.15, min(0.72, float(cfg.get("y", 0.495))))
            bw = min(0.90 - bx, float(cfg.get("width", 0.44)))
            return (bx, by, bx + bw, min(0.80, by + 0.065))
        if lane_kind == "location_data_label":
            cw = max(0.28, min(0.80, float(cfg.get("width", 0.42))))
            lx = max(0.10, min(0.90 - cw, float(cfg.get("x", 0.10))))
            ly = max(0.15, min(0.80 - 0.17 * aspect, float(cfg.get("y", 0.45))))
            return (lx, ly, min(0.90, lx + cw), min(0.80, ly + 0.17 * aspect))
        if lane_kind == "map_tape_label":
            cx = max(0.20, min(0.80, float(cfg.get("x", 0.50))))
            cy = max(0.18, min(0.77, float(cfg.get("y", 0.40))))
            return (max(0.10, cx - 0.20), max(0.15, cy - 0.03),
                    min(0.90, cx + 0.20), min(0.80, cy + 0.03))
        if lane_kind == "editorial_stat_hero":
            ty = max(0.15, min(0.62, float(cfg.get("top", 0.155))))
            return (0.12, ty, 0.88, min(0.80, ty + 0.165))
        if lane_kind in {"ocean_depth_profile", "orbital_altitude_diagram", "river_confluence_diagram", "strait_width_caliper"}:
            ty = max(0.15, min(0.45, float(cfg.get("top", 0.35))))
            return (0.10, ty, 0.90, min(0.80, ty + 0.42))
        if lane_kind == "documentary_photo_callout":
            pw = max(0.22, min(0.78, float(cfg.get("width", 0.44))))
            bh = max(0.12, min(0.36, float(cfg.get("box_height", 0.18))))
            px = max(0.10, min(0.90 - pw, float(cfg.get("x", 0.46))))
            py = max(0.15, min(0.80 - bh, float(cfg.get("y", 0.44))))
            return (px, py, min(0.90, px + pw), min(0.80, py + bh))
        if lane_kind == "meme_asset":
            mw = max(0.18, min(0.44, float(cfg.get("width", 0.34))))
            mh = max(0.11, min(0.22, float(cfg.get("max_height", 0.175))))
            mx = max(0.10 + mw / 2, min(0.90 - mw / 2, float(cfg.get("x", 0.70))))
            my = max(0.15 + mh / 2, min(0.80 - mh / 2, float(cfg.get("y", 0.485))))
            return (mx - mw / 2, my - mh / 2, mx + mw / 2, my + mh / 2)
        if lane_kind == "comparison_bars":
            ty = max(0.15, min(0.58, float(cfg.get("top", 0.615))))
            bh = min(0.80 - ty, float(cfg.get("height", 0.170)))
            return (0.10, ty, 0.90, min(0.80, ty + bh))
        if lane_kind == "tectonic_divergence":
            cx = max(0.22, min(0.78, float(cfg.get("x", 0.50))))
            cy = max(0.22, min(0.70, float(cfg.get("y", 0.47))))
            return (max(0.10, cx - 0.26), max(0.15, cy - 0.10), min(0.90, cx + 0.26), min(0.80, cy + 0.09))
        if lane_kind == "scientific_flow_field":
            return (max(0.10, float(cfg.get("x", 0.11))), max(0.15, float(cfg.get("y", 0.33))),
                    min(0.90, float(cfg.get("x1", 0.89))), min(0.80, float(cfg.get("y1", 0.61))))
        if lane_kind == "timezone_calendar_gag":
            y0 = max(0.15, min(0.62, float(cfg.get("y", 0.43))))
            return (0.10, y0, 0.90, min(0.80, y0 + 0.18))
        if lane_kind == "canal_lock_diagram":
            y0 = max(0.15, min(0.64, float(cfg.get("top", 0.28))))
            return (0.10, y0, 0.90, min(0.66, y0 + 0.36))
        if lane_kind == "equal_area_comparison":
            y0 = max(0.15, min(0.64, float(cfg.get("top", 0.24))))
            ch = max(0.28, min(0.42, float(cfg.get("height", 0.35))))
            return (0.10, y0, 0.90, min(0.68, y0 + ch))
        return (0.10, 0.26, 0.90, 0.78)

    def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
        return min(a[2], b[2]) - max(a[0], b[0]) > -0.015 and min(a[3], b[3]) - max(a[1], b[1]) > -0.015

    select_meme_visual = None
    select_reference_photo = None
    if rich_master:
        try:
            from engine.visual_asset_matcher import (
                select_meme_visual as _select_meme_visual,
                select_reference_photo as _select_reference_photo,
            )
            select_meme_visual = _select_meme_visual
            select_reference_photo = _select_reference_photo
        except ImportError:
            pass

    episodes_root = (ROOT / "episodes").resolve()
    try:
        in_episodes_dir = folder.resolve().is_relative_to(episodes_root)
    except Exception:
        in_episodes_dir = False
    allow_network_crawl = (
        bool(overlay_prof.get("enable_crawled_photos", False))
        and os.environ.get("VEBAY_ALLOW_ONLINE_CRAWL", "1") != "0"
        and (in_episodes_dir or os.environ.get("VEBAY_FORCE_CRAWL") == "1")
        and not folder.name.startswith("tmp")
    )
    max_memes = int(overlay_prof.get("max_memes_per_episode", 3))
    max_photos = int(overlay_prof.get("max_photos_per_episode", 5))
    max_diagrams = int(overlay_prof.get("max_diagrams_per_episode", 3))
    allow_unresearched_memes = bool(overlay_prof.get("enable_warehouse_memes", True)) and max_memes > 0
    used_meme_ids: set[str] = set()
    used_photo_urls: set[str] = set()
    used_diagrams: set[str] = set()
    last_meme_shot = -99
    enrichment_report: dict[str, Any] = {
        "schema": "vebay.media-enrichment.v1",
        "preset": name,
        "photos": [],
        "memes": [],
        "diagrams": [],
        "flags_attached": [],
    }
    preset_injection_audit: dict[str, Any] = {
        "schema": "vebay.preset-injection-audit.v1",
        "preset": name,
        "editorial_mode": str(overlay_prof.get("editorial_mode") or "legacy"),
        "shots": [],
    }

    shots = list(styled.get("shots") or [])
    for index, shot in enumerate(shots):
        sem = _extract_shot_semantics(shot, index, shots, map_layer)
        start_sec = float(shot.get("start_frame", 0)) / fps
        end_sec = float(shot.get("end_frame", shot.get("start_frame", 0))) / fps
        duration = max(0.5, end_sec - start_sec)
        phase_max_gap = float(
            pacing_cfg.get("hook_max_gap_seconds", 2.0)
            if start_sec < 10.0
            else pacing_cfg.get("body_max_gap_seconds", 2.2)
        )
        max_inactivity = float(pacing_cfg.get("max_inactivity_seconds", phase_max_gap))
        step_budget = min(phase_max_gap, max_inactivity) * (0.88 if name == "vebay_master" else 0.78)

        if index > 0:
            cycle_kind = (
                transition_cycle[(index - 1) % len(transition_cycle)]
                if transition_cycle
                else str(trans.get("default", "cross_dissolve"))
            )
            shot["transition_in"] = {
                "kind": cycle_kind,
                "duration_frames": int(trans["duration_frames"]) if "duration_frames" in trans else round(float(trans.get("duration_sec", 0.20)) * fps),
                "audio_cut": str(trans.get("audio_cut", "j_cut")),
                "j_cut_sec": float(trans.get("j_cut_sec", 0.16)),
                "direction": "right" if index % 2 else "left",
                "strength": float(trans.get("strength", 0.14)),
                "source": f"preset:{name}",
            }

        end_ceiling = round(min(0.95, 1.0 - max(0.04, 0.22 / duration)), 3)
        preserved = [
            dict(item)
            for item in sem["preserved_special"]
            if (show_subtitles or item.get("type") != "semantic_caption")
            and (show_progress_hud or item.get("type") != "progress_hud")
        ]
        if show_progress_hud:
            hud_overlay = {
                "type": "progress_hud",
                "current": index + 1,
                "total": len(shots),
                "label": sem["hud_label"],
                "top": 0.155,
                "delay": 0.02,
                "reveal": 0.08,
                "end": 0.98,
                "transition_out": "hold",
                "easing": anim.get("counter_easing", "easeInOutCubic"),
            }
            new_overlays: list[dict] = [hud_overlay] + preserved
        else:
            new_overlays = list(preserved)

        strip_base = str(overlay_prof.get("narrative_arc", "CLAIM – CƠ CHẾ – KẾT QUẢ"))
        strip_text = _compact_phrase(strip_base if index == 0 else sem["teaser_follow"], 6, 36).upper()

        # Non-overlapping lane templates with guaranteed active beats every <= step_budget seconds.
        needed_steps = max(3, math.ceil(duration / max(0.5, step_budget)))
        anchor_span = max(0.25, end_ceiling - 0.22)
        anchors = [
            round(0.07 + anchor_span * (i / max(1, needed_steps - 1)), 3)
            for i in range(needed_steps)
        ]

        def add_sequential_lane(lane_kind: str, cfg: dict[str, Any], t_delay: float, t_end: float) -> None:
            new_box = _lane_bounds(lane_kind, cfg)
            ordered_priors = sorted(
                (p for p in new_overlays if p.get("type") != "progress_hud"),
                key=lambda p: (float(p.get("delay", 0.0)), float(p.get("end", 0.5))),
            )
            for prior in ordered_priors:
                prior_kind = str(prior.get("type") or "")
                same_lane = prior_kind == lane_kind
                both_top_focus = (not v19_cinematic) and ({prior_kind, lane_kind} <= {"teaser_strip", "data_callout", "map_tape_label", "kinetic_headline"})
                if same_lane or both_top_focus or _boxes_overlap(_lane_bounds(prior_kind, prior), new_box):
                    prev_end = float(prior.get("end", 0.5))
                    if t_delay <= prev_end + 0.025:
                        prior["end"] = round(max(float(prior.get("delay", 0.02)) + 0.10, t_delay - 0.025), 3)
                        if t_delay <= prior["end"] + 0.02:
                            t_delay = round(min(end_ceiling - 0.06, prior["end"] + 0.025), 3)
            allow_hold_end = str(cfg.get("transition_out") or "").lower() in {"hold", "persistent", "match_cut_to_map"}
            ceiling = 1.0 if allow_hold_end else end_ceiling
            t_end = round(max(t_delay + 0.10, min(ceiling, t_end)), 3)
            entry = {"type": lane_kind, **cfg, "delay": round(t_delay, 3), "end": t_end}
            if t_end - t_delay < 0.24 and not allow_hold_end:
                entry["exit"] = min(float(entry.get("exit", 0.04)), 0.04)
            new_overlays.append(entry)

        slot_window = round(max(0.26, min(0.38, 1.75 / max(1.0, needed_steps - 1))), 3)
        required_types = {str(t) for t in (overlay_prof.get("required_types") or [])}

        callout_top_val = 0.195 if rich_master else (0.32 if name == "vebay_master" else 0.36)
        callout_entry = (
            ("data_callout", {"text": sem["callout_text"], "top": callout_top_val, "reveal": 0.08, "easing": anim.get("popup_easing", "easeOutBack")})
            if sem["callout_text"]
            else (
                ("data_callout", {"text": sem["kw_primary"], "top": callout_top_val, "reveal": 0.08, "easing": anim.get("popup_easing", "easeOutBack")})
                if "data_callout" in required_types
                else ("keyword_badge", {"text": sem["kw_primary"], "x": 0.10, "y": 0.465, "width": 0.46, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")})
            )
        )
        map_tape_entry = (
            "map_tape_label",
            {
                "text": sem["hud_label"] if index % 2 else sem["kw_primary"],
                "x": 0.50,
                "y": 0.205 if rich_master else 0.365,
                "pin_x": 0.44 if index % 2 else 0.56,
                "pin_y": 0.34 if rich_master else 0.48,
                "reveal": 0.10,
                "easing": anim.get("popup_easing", "easeOutBack"),
            },
        )
        teaser_top_val = 0.170 if rich_master else 0.252
        teaser_entry = ("teaser_strip", {"text": strip_text, "top": teaser_top_val, "reveal": 0.08 if name != "mapmath" else 0.10, "easing": anim.get("counter_easing" if name == "mapmath" else "popup_easing", "easeOutBack")})
        teaser_follow_entry = ("teaser_strip", {"text": sem["teaser_follow"], "top": teaser_top_val, "reveal": 0.08 if name != "mapmath" else 0.10, "easing": anim.get("counter_easing" if name == "mapmath" else "popup_easing", "easeOutBack")})

        loc_left_cfg: dict[str, Any] = {
            "label": sem["loc_left"][0], "value": sem["loc_left"][1],
            "x": 0.10, "y": 0.540 if rich_master else 0.545,
            "width": 0.38 if (name == "mapmath" or rich_master) else 0.40,
            "reveal": 0.09, "easing": anim.get("counter_easing" if name == "mapmath" else "popup_easing", "easeOutBack"),
        }
        loc_right_cfg: dict[str, Any] = {
            "label": sem["loc_right"][0], "value": sem["loc_right"][1],
            "x": 0.51 if rich_master else (0.52 if name == "mapmath" else 0.50), "y": 0.540 if rich_master else 0.545,
            "width": 0.39 if rich_master else (0.38 if name == "mapmath" else 0.40),
            "reveal": 0.09, "easing": anim.get("counter_easing" if name == "mapmath" else "popup_easing", "easeOutBack"),
        }
        loc_single_cfg: dict[str, Any] = {
            "label": sem["loc_single"][0], "value": sem["loc_single"][1],
            "x": 0.51 if (name == "varykhampha" or rich_master) else 0.10, "y": 0.540 if rich_master else 0.545,
            "width": 0.39 if rich_master else (0.40 if name == "varykhampha" else 0.42),
            "reveal": 0.10, "easing": anim.get("popup_easing", "easeOutBack"),
        }
        if rich_master:
            left_loc_flag = _match_country_flag_path(folder, map_layer, sem["loc_left"][1])
            right_loc_flag = _match_country_flag_path(folder, map_layer, sem["loc_right"][1])
            single_loc_flag = _match_country_flag_path(folder, map_layer, sem["loc_single"][1])
            if left_loc_flag:
                loc_left_cfg["flag_path"] = left_loc_flag
            if right_loc_flag:
                loc_right_cfg["flag_path"] = right_loc_flag
            if single_loc_flag:
                loc_single_cfg["flag_path"] = single_loc_flag
        loc_left_entry = ("location_data_label", loc_left_cfg)
        loc_right_entry = ("location_data_label", loc_right_cfg)
        loc_single_entry = ("location_data_label", loc_single_cfg)

        badge_primary_entry = ("keyword_badge", {"text": sem["kw_primary"], "x": 0.10, "y": 0.470 if rich_master else 0.465, "width": 0.38 if rich_master else 0.46, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")})
        badge_secondary_entry = ("keyword_badge", {"text": sem["kw_secondary"], "x": 0.51 if (name == "vebay_master") else 0.10, "y": 0.470 if rich_master else 0.465, "width": 0.39 if rich_master else (0.40 if name == "vebay_master" else 0.44), "reveal": 0.08, "easing": anim.get("icon_easing", "spring")})

        use_gauge = bool(sem["callout_text"]) and (
            "%" in sem["callout_text"] or (name == "vebay_master" and index % 2 == 1)
        )
        stat_hero = (
            ("radial_stat_gauge", {"text": sem["callout_text"], "x": 0.26 if rich_master else (0.28 if index % 2 == 0 else 0.72), "y": 0.385 if rich_master else 0.420, "reveal": 0.09, "easing": anim.get("popup_easing", "easeOutBack")})
            if use_gauge
            else callout_entry
        )
        stat_gauge_left = ("radial_stat_gauge", {"text": sem["callout_text"], "x": 0.26, "y": 0.385, "reveal": 0.09, "easing": anim.get("popup_easing", "easeOutBack")})
        stat_gauge_right = ("radial_stat_gauge", {"text": sem["callout_text"], "x": 0.74, "y": 0.385, "reveal": 0.09, "easing": anim.get("popup_easing", "easeOutBack")})

        key_list = [p for p in (sem.get("key_phrases") or []) if p]
        cased_key_list = [p for p in (sem.get("key_phrases_cased") or key_list) if p]
        used_texts = {t for t in (sem["hud_label"].upper(), sem["callout_text"].upper()) if t}
        copy_pool = [
            sem.get("popup") or "", *(cased_key_list if is_curious_earth else key_list), sem["kw_secondary"], sem["kw_primary"],
            sem["loc_single"][1], sem["loc_right"][1], sem["loc_left"][1], sem["teaser_follow"],
            _compact_phrase(sem.get("caption_text") or strip_text, 4, 28),
        ]

        def _pick_fresh(candidates: list[str], fallback: str, *, min_words: int = 1) -> str:
            for raw_cand in candidates:
                raw_s = str(raw_cand or "").strip()
                cand_u = raw_s.upper()
                if not raw_s or len(raw_s.split()) < min_words or cand_u in used_texts:
                    continue
                used_texts.add(cand_u)
                if is_curious_earth and any(ch.islower() for ch in raw_s):
                    return raw_s
                return cand_u
            fb_s = str(fallback or "").strip()
            if is_curious_earth and any(ch.islower() for ch in fb_s):
                return fb_s
            return fb_s.upper()

        hero_text = _pick_fresh(
            copy_pool,
            _compact_phrase(sem.get("caption_text") or strip_text, 4, 28),
            min_words=2,
        )
        hero_words = hero_text.split()
        hero_accent = [i for i, w in enumerate(hero_words) if any(ch.isdigit() for ch in w)] or list(range(max(0, len(hero_words) - 2), len(hero_words)))
        hero_cfg: dict[str, Any] = {
            "text": hero_text, "accent_words": hero_accent,
            "top": 0.165 if rich_master else 0.252,
            "center": True, "borderless": True,
            "font_ratio": 0.048 if rich_master else 0.050,
            "reveal": 0.09, "easing": anim.get("popup_easing", "easeOutBack"),
        }
        if is_curious_earth:
            hero_cfg["preserve_case"] = True
            hero_cfg["art_direction"] = "curious_earth"
        if rich_master:
            hero_cfg["eyebrow"] = _pick_eyebrow(index, len(shots), sem, shot)
        hero_headline = ("kinetic_headline", hero_cfg)

        finale_src = str(sem.get("popup") or hero_text).strip()
        finale_raw = finale_src if (is_curious_earth and any(ch.islower() for ch in finale_src)) else finale_src.upper()
        finale_words = finale_raw.split()
        finale_accent = [i for i, w in enumerate(finale_words) if any(ch.isdigit() for ch in w)] or list(range(max(0, len(finale_words) - 2), len(finale_words)))
        finale_cfg: dict[str, Any] = {
            "text": finale_raw, "accent_words": finale_accent,
            "top": 0.165 if rich_master else 0.252,
            "center": True, "borderless": True, "finale": True,
            "font_ratio": 0.048 if rich_master else 0.052,
            "reveal": 0.09, "easing": anim.get("popup_easing", "easeOutBack"),
        }
        if is_curious_earth:
            finale_cfg["preserve_case"] = True
            finale_cfg["art_direction"] = "curious_earth"
        if rich_master:
            finale_cfg["eyebrow"] = "CÚ TWIST CUỐI"
        finale_headline = ("kinetic_headline", finale_cfg)

        distinct_badge_text = _pick_fresh(
            [sem["kw_secondary"], *key_list, sem["kw_primary"], sem["teaser_follow"]],
            sem["kw_secondary"] if sem["kw_primary"] == sem["callout_text"] else sem["kw_primary"],
        )
        badge_distinct_entry = ("keyword_badge", {"text": distinct_badge_text, "x": 0.10, "y": 0.470 if rich_master else 0.465, "width": 0.38 if rich_master else 0.46, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")})
        l_name = sem["loc_left"][1] or sem["loc_left"][0]
        r_name = sem["loc_right"][1] if (sem["loc_right"][1] and sem["loc_right"][1] != l_name) else sem["kw_secondary"]
        banner_metric = _pick_fresh(
            [sem["kw_primary"], *key_list, sem["kw_secondary"], distinct_badge_text],
            distinct_badge_text if sem["kw_primary"] == sem["callout_text"] else sem["kw_primary"],
        )
        corridor_cfg: dict[str, Any] = {
            "left_label": l_name, "right_label": r_name,
            "metric": banner_metric, "top": 0.675, "reveal": 0.08,
            "easing": anim.get("popup_easing", "easeOutBack"),
        }
        if rich_master:
            left_corridor_flag = _match_country_flag_path(folder, map_layer, l_name)
            right_corridor_flag = _match_country_flag_path(folder, map_layer, r_name)
            if left_corridor_flag:
                corridor_cfg["left_flag_path"] = left_corridor_flag
            if right_corridor_flag:
                corridor_cfg["right_flag_path"] = right_corridor_flag
        corridor_banner = ("corridor_compare_banner", corridor_cfg)

        tape_pin_text = _pick_fresh(
            [*key_list, sem["kw_secondary"], sem["loc_single"][1], sem["kw_primary"]],
            sem["kw_secondary"],
        )
        tape_pin_left = (
            "map_tape_label",
            {"text": tape_pin_text, "x": 0.34, "y": 0.50, "pin_x": 0.46, "pin_y": 0.42, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")},
        )
        tape_pin_right = (
            "map_tape_label",
            {"text": tape_pin_text, "x": 0.66, "y": 0.50, "pin_x": 0.54, "pin_y": 0.42, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")},
        )
        tape_top = (
            "map_tape_label",
            {"text": strip_text, "x": 0.50, "y": 0.205 if rich_master else 0.285, "reveal": 0.08, "easing": anim.get("popup_easing", "easeOutBack")},
        )

        _V19_DIAGRAM_TYPES = {
            "ocean_depth_profile", "orbital_altitude_diagram", "strait_width_caliper",
            "river_confluence_diagram", "tectonic_divergence", "canal_lock_diagram",
            "timezone_calendar_gag", "equal_area_comparison", "scientific_flow_field",
        }
        if v19_cinematic:
            if not allow_dashboard_widgets:
                new_overlays = [
                    ov for ov in new_overlays
                    if str(ov.get("type") or "") not in DASHBOARD_WIDGET_TYPES
                ]
            for ov in new_overlays:
                ov.setdefault("origin", "script_explicit")

            authored_diagram = next((p for p in preserved if str(p.get("type") or "") in _V19_DIAGRAM_TYPES), None)
            authored_hero = next(
                (p for p in preserved if str(p.get("type") or "") in {"editorial_stat_hero", "kinetic_headline"}),
                None,
            )
            authored_photo = next(
                (p for p in preserved if str(p.get("type") or "") in {"documentary_photo_callout", "reference_photo"}),
                None,
            )

            supporting_proof: tuple[str, dict[str, Any]] | None = None
            if authored_diagram is None and authored_photo is None:
                if (
                    bool(overlay_prof.get("enable_v18_diagrams", True))
                    and len(enrichment_report["diagrams"]) < max_diagrams
                ):
                    diagram_entry = _select_v18_diagram(shot, sem, map_layer, folder, used_diagrams)
                    if diagram_entry is not None:
                        d_cfg = {**diagram_entry[1], "origin": "v19_scientific_diagram"}
                        supporting_proof = (diagram_entry[0], d_cfg)
                        enrichment_report["diagrams"].append({"shot_id": shot["id"], "type": diagram_entry[0]})

                if (
                    supporting_proof is None
                    and authored_photo is None
                    and not bool(shot.get("suppress_auto_photo"))
                    and select_reference_photo is not None
                    and bool(overlay_prof.get("enable_crawled_photos", True))
                    and len(enrichment_report["photos"]) < max_photos
                    and (index > 0 or len(shots) <= 2)
                ):
                    photo_rec = select_reference_photo(
                        folder, shot, map_layer=map_layer, used_urls=used_photo_urls,
                        allow_network=allow_network_crawl,
                    )
                    if photo_rec is not None:
                        photo_cfg: dict[str, Any] = {
                            "path": photo_rec["path"],
                            "credit": sanitize_credit_text(photo_rec.get("credit") or ""),
                            "caption": photo_rec.get("caption") or "",
                            "license": photo_rec["license"],
                            "source_url": photo_rec.get("source_url") or "",
                            "compose_style": "card",
                            "in_video_attribution": True,
                            "asset_role": photo_rec.get("asset_role", "illustrative_image"),
                            "geolocation_class": photo_rec.get("geolocation_class", "GENERAL_ILLUSTRATION"),
                            "needs_illustrative_label": bool(photo_rec.get("needs_illustrative_label", False)),
                            "role_badge": "ẢNH MINH HỌA" if photo_rec.get("needs_illustrative_label") else "",
                            "x": 0.16, "y": 0.44, "width": 0.68,
                            "box_height": 0.30, "aspect": 0.54,
                            "reveal": 0.12, "easing": anim.get("popup_easing", "easeOutBack"),
                            "origin": "v19_editorial_photo",
                        }
                        # Attach a map pin ONLY when the asset metadata provides verified
                        # capture/EXIF coordinates — never fabricate a pin from nearby routes/markers.
                        if (
                            photo_rec.get("geolocation_class") == "EXACT_GEOLOCATED_EVIDENCE"
                            and photo_rec.get("capture_lon") is not None
                            and photo_rec.get("capture_lat") is not None
                        ):
                            cap_lon = float(photo_rec["capture_lon"])
                            cap_lat = float(photo_rec["capture_lat"])
                            photo_cfg["capture_lon"] = cap_lon
                            photo_cfg["capture_lat"] = cap_lat
                            cam_shot = (map_layer.get("shots") or {}).get(shot["id"]) or {}
                            cam_box = cam_shot.get("framing_end") or cam_shot.get("framing")
                            if isinstance(cam_box, dict) and {"lon_min", "lon_max", "lat_min", "lat_max"} <= set(cam_box):
                                lon_span = max(1e-4, float(cam_box["lon_max"]) - float(cam_box["lon_min"]))
                                lat_span = max(1e-4, float(cam_box["lat_max"]) - float(cam_box["lat_min"]))
                                px_n = (cap_lon - float(cam_box["lon_min"])) / lon_span
                                py_n = (float(cam_box["lat_max"]) - cap_lat) / lat_span
                                if 0.14 <= px_n <= 0.86 and 0.26 <= py_n <= 0.76:
                                    photo_cfg["pin_x"] = round(px_n, 3)
                                    photo_cfg["pin_y"] = round(py_n, 3)
                        supporting_proof = ("documentary_photo_callout", photo_cfg)
                        enrichment_report["photos"].append({"shot_id": shot["id"], **photo_rec})

                if (
                    supporting_proof is None
                    and allow_unresearched_memes
                    and select_meme_visual is not None
                    and (index - last_meme_shot >= 3)
                ):
                    meme_rec = select_meme_visual(
                        folder, shot, used_ids=used_meme_ids, shot_index=index,
                    )
                    if meme_rec is not None:
                        last_meme_shot = index
                        meme_cap = _compact_phrase(meme_rec.get("title") or sem["kw_primary"], 3, 20)
                        supporting_proof = (
                            "meme_asset",
                            {
                                "path": meme_rec["path"],
                                "caption": meme_cap,
                                "x": 0.70, "y": 0.475, "width": 0.34, "max_height": 0.175,
                                "reveal": 0.10, "easing": anim.get("popup_easing", "easeOutBack"),
                                "origin": "preset_injection",
                            },
                        )
                        enrichment_report["memes"].append({"shot_id": shot["id"], **meme_rec})

            if supporting_proof and supporting_proof[0] == "documentary_photo_callout" and isinstance(supporting_proof[1], dict):
                cap_facts = extract_fact_numbers(str(supporting_proof[1].get("caption") or ""))
                hero_facts_cand = extract_fact_numbers(f"{sem.get('callout_text') or ''} {sem.get('popup') or ''}")
                if cap_facts and (cap_facts & hero_facts_cand):
                    supporting_proof[1]["caption"] = str(sem["loc_single"][1] or "").strip()
            proof_src = authored_diagram or (
                supporting_proof[1]
                if (supporting_proof and supporting_proof[0] != "documentary_photo_callout")
                else None
            )
            proof_facts = (
                extract_fact_numbers(" ".join(str(v) for v in proof_src.values() if isinstance(v, (str, int, float))))
                if isinstance(proof_src, dict)
                else set()
            )

            is_last = len(shots) >= 3 and index == len(shots) - 1
            finale_prefers_headline = is_last and not extract_fact_numbers(sem.get("popup") or "")
            primary_hero: tuple[str, dict[str, Any]] | None = None
            raw_voice_str = str(shot.get("voice") or "").strip()
            fact_free_topic = re.sub(
                r"\b(?:vì sao|tại sao)\b",
                " ",
                raw_voice_str,
                flags=re.I,
            )
            fact_free_topic = re.sub(
                r"[−-]?\d+(?:[.,]\d+)?\s*(?:%|°[CF]?|km2|km²|km/h|km|m|triệu|tỷ|nghìn|ngàn|vạn|tấn|lần|giờ|năm)?",
                " ",
                fact_free_topic,
                flags=re.I,
            )
            fact_free_topic = _compact_phrase(fact_free_topic, 4, 24).upper()
            proper_places = re.findall(
                r"\b[A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠẢẤẦẨẪẬẮẰẲẴẶẸẺẼỀỀỂỄỆỈỊỌỎỐỒỔỖỘỚỜỞỠỢỤỦỨỪỬỮỰỲỴÝỶỸ]"
                r"[A-Za-zÀ-ỹ-]{2,}(?:\s+[A-ZÀ-ỹ][A-Za-zÀ-ỹ-]{1,}){0,2}",
                raw_voice_str[1:] if len(raw_voice_str) > 1 else raw_voice_str,
            )
            if authored_hero is None:
                callout_facts = extract_fact_numbers(sem["callout_text"])
                _proof_type = str(
                    authored_diagram.get("type")
                    if isinstance(authored_diagram, dict)
                    else (supporting_proof[0] if supporting_proof else "")
                )
                _has_large_diagram = _proof_type in {
                    "ocean_depth_profile",
                    "orbital_altitude_diagram",
                    "strait_width_caliper",
                    "river_confluence_diagram",
                }
                if (
                    sem["callout_text"]
                    and not finale_prefers_headline
                    and not (callout_facts & proof_facts)
                    and not (is_curious_earth and _has_large_diagram)
                ):
                    sub_cand = next(
                        (
                            c
                            for c in (
                                hero_text,
                                sem["kw_secondary"],
                                sem["loc_single"][1],
                                fact_free_topic,
                                *(proper_places or ()),
                                sem["teaser_follow"],
                            )
                            if str(c or "").strip() and not (extract_fact_numbers(str(c)) & callout_facts)
                        ),
                        fact_free_topic or sem["loc_single"][1],
                    )
                    raw_sub_cand = _compact_phrase(sub_cand or sem["teaser_follow"], 4, 28)
                    sub_clean = (
                        raw_sub_cand
                        if (is_curious_earth and any(ch.islower() for ch in raw_sub_cand))
                        else raw_sub_cand.upper()
                    )
                    stat_hero_cfg: dict[str, Any] = {
                        "value_text": sem["callout_text"],
                        "subtitle": sub_clean,
                        "top": 0.155,
                        "reveal": 0.10,
                        "easing": anim.get("popup_easing", "easeOutBack"),
                        "origin": "v19_editorial_stat",
                    }
                    if is_curious_earth:
                        stat_hero_cfg["art_direction"] = "curious_earth"
                        stat_hero_cfg["preserve_case"] = True
                        pct_m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", str(sem["callout_text"]))
                        if pct_m:
                            try:
                                pct_val = float(pct_m.group(1).replace(",", "."))
                                if 0.0 < pct_val <= 100.0:
                                    stat_hero_cfg["pictogram_share"] = round(pct_val / 100.0, 4)
                            except ValueError:
                                pass
                    primary_hero = ("editorial_stat_hero", stat_hero_cfg)
                else:
                    raw_pop = str(sem.get("popup") or hero_text).strip()
                    clean_title = (
                        (raw_pop if (is_curious_earth and any(ch.islower() for ch in raw_pop)) else raw_pop.upper())
                        if finale_prefers_headline
                        else hero_text
                    )
                    if proof_facts and (extract_fact_numbers(clean_title) & proof_facts):
                        picked_nondup = ""
                        for cand in (
                            *(cased_key_list if is_curious_earth else ()),
                            sem["teaser_follow"], sem["kw_secondary"], *key_list,
                            sem["loc_single"][1], sem["loc_right"][1], sem["loc_left"][1], sem["hud_label"],
                        ):
                            cand_c = _compact_phrase(cand, 4, 28)
                            cand_u = cand_c if (is_curious_earth and any(ch.islower() for ch in cand_c)) else cand_c.upper()
                            if cand_u and not (extract_fact_numbers(cand_u) & proof_facts):
                                picked_nondup = cand_u
                                break
                        clean_title = picked_nondup or _pick_eyebrow(index, len(shots), sem, shot)
                    clean_words = clean_title.split()
                    clean_accent = [
                        i for i, w in enumerate(clean_words) if any(ch.isdigit() for ch in w)
                    ] or list(range(max(0, len(clean_words) - 2), len(clean_words)))
                    kh_cfg: dict[str, Any] = {
                        "text": clean_title,
                        "accent_words": clean_accent,
                        "top": 0.155,
                        "center": True,
                        "borderless": True,
                        "finale": len(shots) >= 3 and index == len(shots) - 1,
                        "font_ratio": 0.044,
                        "reveal": 0.10,
                        "easing": anim.get("popup_easing", "easeOutBack"),
                        "origin": "v19_editorial_headline",
                    }
                    if is_curious_earth:
                        kh_cfg["preserve_case"] = True
                        kh_cfg["art_direction"] = "curious_earth"
                    primary_hero = ("kinetic_headline", kh_cfg)

            is_last = len(shots) >= 3 and index == len(shots) - 1
            hero_facts = extract_fact_numbers(" ".join(str(v) for v in (primary_hero[1] if primary_hero else {}).values()))
            already_shown_labels = {
                _fold_vi(str((primary_hero[1] if primary_hero else {}).get(k) or ""))
                for k in ("text", "subtitle", "value_text")
            }
            _alias_vi = {
                "EGY": "ai cap", "SGP": "singapore", "MYS": "malaysia",
                "SDN": "sudan", "ETH": "ethiopia", "RUS": "nga",
            }
            for c_item in map_layer.get("countries") or []:
                if not isinstance(c_item, dict):
                    continue
                vis = c_item.get("visible_shots")
                if not isinstance(vis, list) or shot["id"] in vis or c_item.get("persist_after_reveal", True):
                    for ck in (c_item.get("display_name"), c_item.get("name"), _alias_vi.get(str(c_item.get("iso_a3") or "").upper())):
                        if ck:
                            already_shown_labels.add(_fold_vi(str(ck)))
            for m_item in map_layer.get("markers") or []:
                if isinstance(m_item, dict) and m_item.get("label"):
                    already_shown_labels.add(_fold_vi(str(m_item["label"])))
            already_shown_labels.discard("")

            shot_has_map_reveal = any(
                str(item.get("event_shot" if col == "events" else "reveal_shot") or "") == shot["id"]
                for col in (
                    "countries", "routes", "markers", "events",
                    "measurements", "front_lines", "control_zones", "territory_spreads",
                )
                for item in (map_layer.get(col) or [])
                if isinstance(item, dict)
            )
            pin_label = ""
            if supporting_proof is None and authored_diagram is None and authored_photo is None and not shot_has_map_reveal:
                for cand in (
                    sem["loc_single"][1], sem["loc_right"][1], sem["loc_left"][1],
                    *(proper_places or ()), fact_free_topic,
                    sem["kw_secondary"], sem["teaser_follow"], sem["hud_label"],
                ):
                    txt = str(cand or "").strip().upper()
                    folded_txt = _fold_vi(txt)
                    if (
                        txt
                        and not (extract_fact_numbers(txt) & hero_facts)
                        and folded_txt not in already_shown_labels
                        and not any(
                            len(folded_txt) >= 5 and (folded_txt in shown or shown in folded_txt)
                            for shown in already_shown_labels
                        )
                    ):
                        pin_label = txt
                        break

            has_secondary = supporting_proof is not None or bool(pin_label)
            sec_max_end = 1.0 if (is_last and (supporting_proof is not None or bool(pin_label))) else 0.94
            if duration < 4.5:
                hero_d0 = 0.04
                hero_d1 = 1.0 if is_last else min(end_ceiling, 0.88)
                sec_d0 = 0.18
                sec_d1 = 1.0 if is_last else min(end_ceiling, sec_max_end)
            else:
                hero_d0 = 0.05
                sec_d1 = 1.0 if is_last else min(end_ceiling, sec_max_end)
                if has_secondary:
                    gap_factor = 0.62 if duration < 6.4 else 0.82
                    sec_max_bound = (0.24 if is_last else 0.28) if duration < 6.4 else (0.36 if is_last else 0.34)
                    sec_min_bound = 0.16 if is_last else (0.22 if duration < 6.4 else 0.28)
                    sec_d0 = round(
                        max(sec_min_bound, min(sec_max_bound, hero_d0 + (phase_max_gap * gap_factor) / duration)),
                        3,
                    )
                    hero_d1 = 1.0 if is_last else round(min(end_ceiling, max(hero_d0 + 2.25 / duration, 0.5 * (sec_d0 + sec_d1))), 3)
                else:
                    hero_d1 = 1.0 if is_last else min(end_ceiling, 0.90)
                    sec_d0 = 0.28

            if primary_hero is not None:
                hero_cfg_final = dict(primary_hero[1])
                if is_last:
                    hero_cfg_final["transition_out"] = "hold"
                else:
                    hero_cfg_final.setdefault("exit", 0.10)
                add_sequential_lane(primary_hero[0], hero_cfg_final, hero_d0, hero_d1)
            if supporting_proof is not None:
                sup_cfg = dict(supporting_proof[1])
                if is_last:
                    sup_cfg["transition_out"] = "hold"
                else:
                    sup_cfg.setdefault("exit", 0.10)
                add_sequential_lane(supporting_proof[0], sup_cfg, sec_d0, sec_d1)
            elif pin_label:
                pin_cfg: dict[str, Any] = {
                    "text": pin_label,
                    "x": 0.50, "y": 0.44,
                    "pin_x": 0.50, "pin_y": 0.52,
                    "reveal": 0.10,
                    "easing": anim.get("icon_easing", "spring"),
                    "origin": "preset_injection",
                }
                if is_last:
                    pin_cfg["transition_out"] = "hold"
                else:
                    pin_cfg["exit"] = 0.10
                add_sequential_lane(
                    "map_tape_label",
                    pin_cfg,
                    sec_d0,
                    sec_d1,
                )

            new_overlays = deduplicate_shot_overlays(new_overlays)

        elif rich_master:
            has_digits = bool(sem["callout_text"])
            # Short shots (<4.5s): parallel disjoint zones so every primary card stays readable (>= 2.2s).
            if duration < 4.5:
                short_end = max(end_ceiling, round(min(0.95, 1.0 - 0.10 / duration), 3))
                if short_end * duration >= 2.35:
                    badge_d0 = 0.09
                    loc_d0 = round(max(0.14, min(0.18, short_end - 2.25 / duration)), 3)
                else:
                    badge_d0, loc_d0 = 0.06, 0.10
                # Staggered transition pill in Zone D keeps max_event_gap within preset on 3s shots
                # while keeping all three primary zones (Headline, Badge, Location) on screen >= 2.2s.
                slots = [
                    (hero_headline, 0.04, short_end),
                    (badge_distinct_entry, badge_d0, short_end),
                    (loc_right_entry, loc_d0, short_end),
                ]
                if (short_end - loc_d0) * duration > phase_max_gap * 0.95 and short_end >= 0.56:
                    tape_d0 = round(max(0.32, 0.5 * (loc_d0 + short_end)), 3)
                    tape_bot = (
                        "corridor_compare_banner",
                        {**corridor_cfg, "top": 0.675},
                    )
                    slots.append((tape_bot, tape_d0, short_end))
                for item, d0, d1 in slots:
                    add_sequential_lane(item[0], dict(item[1]), d0, d1)
            else:
                diagram_entry = None
                if (
                    bool(overlay_prof.get("enable_v18_diagrams", True))
                    and index > 0
                    and len(enrichment_report["diagrams"]) < max_diagrams
                    and not any(
                        p.get("type") in {
                            "ocean_depth_profile", "orbital_altitude_diagram", "strait_width_caliper",
                            "river_confluence_diagram", "tectonic_divergence", "canal_lock_diagram",
                            "timezone_calendar_gag", "equal_area_comparison", "scientific_flow_field",
                        }
                        for p in preserved
                    )
                ):
                    diagram_entry = _select_v18_diagram(shot, sem, map_layer, folder, used_diagrams)
                    if diagram_entry is not None:
                        enrichment_report["diagrams"].append({"shot_id": shot["id"], "type": diagram_entry[0]})

                zone_c_rich = None
                if diagram_entry is None:
                    if (
                        select_reference_photo is not None
                        and not bool(shot.get("suppress_auto_photo"))
                        and bool(overlay_prof.get("enable_crawled_photos", True))
                        and len(enrichment_report["photos"]) < max_photos
                        and index > 0
                        and (index % 2 == 1 or len(shots) <= 4)
                        and not any(str(p.get("type") or "") in {"documentary_photo_callout", "reference_photo"} for p in preserved)
                    ):
                        photo_rec = select_reference_photo(
                            folder, shot, map_layer=map_layer, used_urls=used_photo_urls,
                            allow_network=allow_network_crawl,
                        )
                        if photo_rec is not None:
                            rich_photo_cfg: dict[str, Any] = {
                                "path": photo_rec["path"],
                                "credit": sanitize_credit_text(photo_rec.get("credit") or ""),
                                "caption": photo_rec.get("caption") or "",
                                "license": photo_rec["license"],
                                "source_url": photo_rec.get("source_url") or "",
                                "geolocation_class": photo_rec.get("geolocation_class", "GENERAL_ILLUSTRATION"),
                                "x": 0.505, "y": 0.385, "width": 0.395,
                                "box_height": 0.18, "aspect": 0.58,
                                "reveal": 0.12, "easing": anim.get("popup_easing", "easeOutBack"),
                            }
                            if (
                                photo_rec.get("geolocation_class") == "EXACT_GEOLOCATED_EVIDENCE"
                                and photo_rec.get("capture_lon") is not None
                                and photo_rec.get("capture_lat") is not None
                            ):
                                cam_shot = (map_layer.get("shots") or {}).get(shot["id"]) or {}
                                cam_box = cam_shot.get("framing_end") or cam_shot.get("framing")
                                if isinstance(cam_box, dict) and {"lon_min", "lon_max", "lat_min", "lat_max"} <= set(cam_box):
                                    lon_span = max(1e-4, float(cam_box["lon_max"]) - float(cam_box["lon_min"]))
                                    lat_span = max(1e-4, float(cam_box["lat_max"]) - float(cam_box["lat_min"]))
                                    px_n = (float(photo_rec["capture_lon"]) - float(cam_box["lon_min"])) / lon_span
                                    py_n = (float(cam_box["lat_max"]) - float(photo_rec["capture_lat"])) / lat_span
                                    if 0.14 <= px_n <= 0.86 and 0.26 <= py_n <= 0.76:
                                        rich_photo_cfg["pin_x"] = round(px_n, 3)
                                        rich_photo_cfg["pin_y"] = round(py_n, 3)
                            zone_c_rich = ("documentary_photo_callout", rich_photo_cfg)
                            enrichment_report["photos"].append({"shot_id": shot["id"], **photo_rec})

                    if (
                        zone_c_rich is None
                        and select_meme_visual is not None
                        and bool(overlay_prof.get("enable_warehouse_memes", True))
                        and len(enrichment_report["memes"]) < max_memes
                        and (index - last_meme_shot >= 3)
                        and (index in {0, 2, 5, 8} or index == len(shots) - 1)
                    ):
                        meme_rec = select_meme_visual(
                            folder, shot, used_ids=used_meme_ids, shot_index=index,
                        )
                        if meme_rec is not None:
                            last_meme_shot = index
                            meme_cap = _compact_phrase(meme_rec.get("title") or sem["kw_primary"], 3, 20)
                            zone_c_rich = (
                                "meme_asset",
                                {
                                    "path": meme_rec["path"],
                                    "caption": meme_cap,
                                    "x": 0.70, "y": 0.475, "width": 0.34, "max_height": 0.175,
                                    "reveal": 0.10, "easing": anim.get("popup_easing", "easeOutBack"),
                                },
                            )
                            enrichment_report["memes"].append({"shot_id": shot["id"], **meme_rec})

                is_last = len(shots) >= 3 and index == len(shots) - 1
                if diagram_entry is not None:
                    a1_item = finale_headline if is_last else hero_headline
                    a2_item = callout_entry if has_digits else teaser_follow_entry
                    if duration >= 8.0:
                        a3_item = teaser_follow_entry if has_digits else tape_top
                        d1_badge = ("keyword_badge", {"text": distinct_badge_text, "x": 0.10, "y": 0.695, "width": 0.38, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")})
                        scheduled_rich = [
                            (a1_item, 0.04, 0.33),
                            (diagram_entry, 0.17, 0.82),
                            (d1_badge, 0.19, 0.50),
                            (a2_item, 0.36, 0.65),
                            (corridor_banner, 0.53, min(end_ceiling, 0.96)),
                            (a3_item, 0.68, min(end_ceiling, 0.96)),
                        ]
                    else:
                        scheduled_rich = [
                            (a1_item, 0.05, 0.43),
                            (diagram_entry, 0.21, 0.79),
                            (a2_item, 0.47, min(end_ceiling, 0.95)),
                            (corridor_banner, 0.57, min(end_ceiling, 0.95)),
                        ]
                else:
                    if index == 0:
                        a1_item = hero_headline
                        b_item = stat_gauge_left if has_digits else badge_distinct_entry
                        c_item = zone_c_rich or loc_right_entry
                        a2_item = callout_entry if has_digits else tape_top
                        d_item: tuple[str, dict[str, Any]] | None = corridor_banner
                    elif is_last:
                        a1_item = finale_headline
                        b_item = badge_distinct_entry
                        c_item = zone_c_rich or loc_right_entry
                        a2_item = callout_entry if has_digits else teaser_follow_entry
                        d_item = corridor_banner
                    else:
                        v_idx = (index - 1) % 5
                        if v_idx == 0:
                            a1_item = teaser_entry
                            b_item = stat_gauge_left if has_digits else loc_left_entry
                            c_item = zone_c_rich or loc_right_entry
                            a2_item = tape_top
                            d_item = corridor_banner
                        elif v_idx == 1:
                            a1_item = hero_headline
                            b_item = badge_distinct_entry
                            c_item = zone_c_rich or loc_right_entry
                            a2_item = callout_entry if has_digits else teaser_follow_entry
                            d_item = corridor_banner
                        elif v_idx == 2:
                            a1_item = tape_top
                            b_item = stat_gauge_left if has_digits else loc_left_entry
                            c_item = zone_c_rich or badge_secondary_entry
                            a2_item = hero_headline
                            d_item = corridor_banner
                        elif v_idx == 3:
                            a1_item = hero_headline
                            b_item = loc_left_entry
                            c_item = zone_c_rich or (stat_gauge_right if has_digits else badge_secondary_entry)
                            a2_item = callout_entry if has_digits else tape_top
                            d_item = corridor_banner
                        else:
                            a1_item = teaser_entry
                            b_item = stat_gauge_left if has_digits else badge_distinct_entry
                            c_item = zone_c_rich or loc_right_entry
                            a2_item = callout_entry if has_digits else tape_top
                            d_item = corridor_banner if duration >= 7.2 else None

                    scheduled_rich = [
                        (a1_item, 0.05, 0.45),
                        (b_item, 0.18, 0.72),
                        (c_item, 0.31, 0.87),
                        (a2_item, 0.49, min(end_ceiling, 0.95)),
                    ]
                    if d_item is not None:
                        scheduled_rich.append((d_item, 0.57, min(end_ceiling, 0.95)))

                for item, d0, d1 in scheduled_rich:
                    add_sequential_lane(item[0], dict(item[1]), d0, d1)

                # Dynamic gap guard for unusually long shots without cutting readable card dwell below 2.2s.
                min_dwell_frac = min(0.45, 2.25 / duration)
                for _ in range(3):
                    pts = sorted({0.0, 1.0} | {
                        float(ov.get("delay", 0.0)) for ov in new_overlays
                    } | {
                        float(ov.get("end", 1.0)) for ov in new_overlays if float(ov.get("end", 1.0)) < 0.995
                    })
                    worst = max(((b - a, a, b) for a, b in zip(pts, pts[1:])), default=(0.0, 0.0, 0.0))
                    if worst[0] * duration <= phase_max_gap * 0.94:
                        break
                    mid = round(min(end_ceiling - 0.14, max(0.06, 0.5 * (worst[1] + worst[2]))), 3)
                    mid_end = round(min(end_ceiling, mid + max(0.24, min_dwell_frac)), 3)
                    d_start = max(0.06, mid if (mid_end - mid) >= min_dwell_frac else round(mid_end - min_dwell_frac, 3))
                    fill_candidates = [
                        ("keyword_badge", {"text": distinct_badge_text, "x": 0.10, "y": 0.695, "width": 0.38, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")}),
                        ("keyword_badge", {"text": sem["kw_secondary"], "x": 0.52, "y": 0.695, "width": 0.38, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")}),
                        ("keyword_badge", {"text": sem["kw_primary"], "x": 0.10, "y": 0.470, "width": 0.38, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")}),
                        ("keyword_badge", {"text": sem["teaser_follow"][:20], "x": 0.52, "y": 0.470, "width": 0.38, "reveal": 0.08, "easing": anim.get("icon_easing", "spring")}),
                    ]
                    placed = False
                    for f_kind, f_cfg in fill_candidates:
                        fb = _lane_bounds(f_kind, f_cfg)
                        collides = any(
                            min(mid_end, float(p.get("end", 1.0))) - max(d_start, float(p.get("delay", 0.0))) > -0.02
                            and _boxes_overlap(fb, _lane_bounds(str(p.get("type") or ""), p))
                            for p in new_overlays
                        )
                        if not collides:
                            new_overlays.append({"type": f_kind, **f_cfg, "delay": round(d_start, 3), "end": mid_end})
                            placed = True
                            break
                    if not placed:
                        break
        else:
            variant = index % 3
            if name == "vebay_master":
                if index == 0:
                    lane_cycle = [hero_headline, stat_hero, loc_left_entry, badge_distinct_entry, tape_pin_right, corridor_banner, loc_right_entry]
                elif len(shots) >= 3 and index == len(shots) - 1:
                    lane_cycle = [finale_headline, badge_distinct_entry, loc_single_entry, corridor_banner, stat_hero, tape_pin_right, teaser_follow_entry]
                else:
                    body_cycles = [
                        [tape_top, stat_hero, badge_distinct_entry, corridor_banner, loc_right_entry, hero_headline, teaser_follow_entry],
                        [teaser_entry, loc_left_entry, stat_hero, loc_right_entry, tape_pin_left, badge_secondary_entry, hero_headline],
                        [hero_headline, corridor_banner, stat_hero, tape_pin_right, loc_right_entry, badge_distinct_entry, teaser_follow_entry],
                        [stat_hero, badge_primary_entry, tape_top, loc_left_entry, corridor_banner, loc_right_entry, teaser_follow_entry],
                    ]
                    lane_cycle = body_cycles[(index - 1) % len(body_cycles)]
            elif name == "varykhampha":
                cycles = [
                    [hero_headline, badge_distinct_entry, loc_single_entry, stat_hero, tape_pin_right, corridor_banner],
                    [tape_top, stat_hero, badge_distinct_entry, loc_single_entry, corridor_banner, hero_headline],
                    [stat_hero, badge_secondary_entry, tape_pin_right, loc_single_entry, badge_distinct_entry, corridor_banner],
                ]
                lane_cycle = cycles[variant]
            elif name == "mapmath":
                cycles = [
                    [teaser_entry, stat_hero, loc_left_entry, corridor_banner, loc_right_entry, badge_distinct_entry],
                    [tape_top, loc_right_entry, stat_hero, loc_left_entry, corridor_banner, teaser_follow_entry],
                    [stat_hero, loc_left_entry, corridor_banner, loc_right_entry, tape_pin_right, teaser_follow_entry],
                ]
                lane_cycle = cycles[variant]
            else:
                cycles = [
                    [hero_headline, stat_hero, loc_single_entry, teaser_entry, corridor_banner, tape_pin_right],
                    [tape_top, loc_right_entry, stat_hero, corridor_banner, badge_distinct_entry, teaser_follow_entry],
                    [teaser_entry, stat_hero, loc_single_entry, tape_pin_right, corridor_banner, hero_headline],
                ]
                lane_cycle = cycles[variant]
            scheduled = [lane_cycle[idx % len(lane_cycle)] for idx in range(len(anchors))]
            required_lane_entries = {
                "teaser_strip": teaser_entry,
                "data_callout": callout_entry,
                "keyword_badge": badge_primary_entry,
                "location_data_label": loc_single_entry if name == "varykhampha" else loc_left_entry,
            }
            for req_kind, req_item in required_lane_entries.items():
                if req_kind not in required_types or any(k == req_kind for k, _ in scheduled):
                    continue
                for pos in range(len(scheduled) - 1, -1, -1):
                    if scheduled[pos][0] not in required_types:
                        scheduled[pos] = req_item
                        break

            for t_anchor, (kind, cfg) in zip(anchors, scheduled):
                add_sequential_lane(kind, dict(cfg), t_anchor, min(end_ceiling, t_anchor + slot_window))

        if show_subtitles:
            caption_clauses = _split_caption_clauses(sem["caption_text"])
            if len(caption_clauses) == 1:
                new_overlays.append({
                    "type": "semantic_caption",
                    "text": caption_clauses[0],
                    "top": 0.68,
                    "delay": 0.42 if index == 0 else 0.46,
                    "reveal": 0.10,
                    "end": 0.96,
                    "transition_out": "hold",
                    "easing": anim.get("camera_easing", "easeInOutCubic"),
                })
            elif caption_clauses:
                cap_start, cap_end = 0.14, 0.96
                cap_step = (cap_end - cap_start) / len(caption_clauses)
                for c_idx, clause in enumerate(caption_clauses):
                    c0 = round(cap_start + c_idx * cap_step, 3)
                    c1 = round(cap_start + (c_idx + 1) * cap_step - (0.018 if c_idx < len(caption_clauses) - 1 else 0.0), 3)
                    new_overlays.append({
                        "type": "semantic_caption",
                        "text": clause,
                        "top": 0.68,
                        "delay": c0,
                        "reveal": 0.04,
                        "exit": 0.03,
                        "end": c1,
                        "transition_out": "hold",
                        "easing": anim.get("camera_easing", "easeInOutCubic"),
                    })

        for ov in new_overlays:
            ov.setdefault("origin", "preset_injection" if rich_master else "compiler_default")
        shot["overlays"] = new_overlays
        preset_injection_audit["shots"].append({
            "shot_id": shot["id"],
            "overlay_count": len(new_overlays),
            "overlays": [
                {
                    "type": str(ov.get("type") or ""),
                    "origin": str(ov.get("origin") or ""),
                    "text": str(ov.get("value_text") or ov.get("text") or ov.get("title") or ov.get("width_label") or "")[:64],
                }
                for ov in new_overlays
            ],
        })
        if rich_master:
            attached_flags: list[str] = []
            for ov in new_overlays:
                for fk in ("flag_path", "left_flag_path", "right_flag_path", "path"):
                    if fk == "path" and ov.get("type") != "flag_badge":
                        continue
                    fp = str(ov.get(fk) or "").strip()
                    if fp and fp not in attached_flags:
                        attached_flags.append(fp)
            if attached_flags:
                enrichment_report["flags_attached"].append({"shot_id": shot["id"], "flags": attached_flags})
        if show_progress_hud:
            shot["progress"] = {"current": index + 1, "total": len(shots), "label": sem["hud_label"]}
        else:
            shot.pop("progress", None)

    from engine.sfx_engine import _ORIGINAL_SFX_KIT_IDS
    ep_cfg_path = folder / "episode_config.json"
    ep_prod_spec: dict[str, Any] = {}
    if ep_cfg_path.is_file():
        try:
            ep_prod_spec = dict((json.loads(ep_cfg_path.read_text(encoding="utf-8"))).get("production_spec") or {})
        except Exception:
            ep_prod_spec = {}
    if ep_prod_spec.get("preserve_authored_sfx") or any(
        str(c or "").strip() in _ORIGINAL_SFX_KIT_IDS
        for sh in (shots + list(timeline.get("shots") or []))
        for c in (sh.get("sfx") or [])
    ):
        styled["preserve_authored_sfx"] = True
        for st_sh, src_sh in zip(styled.get("shots") or [], timeline.get("shots") or []):
            if src_sh.get("sfx"):
                st_sh["sfx"] = list(src_sh["sfx"])

    overlays_map = {str(s["id"]): copy.deepcopy(list(s.get("overlays") or [])) for s in shots}
    plan = compile_reference_edit_plan(styled, overlays_map, map_layer, preset=preset)
    sfx_events = list(plan.get("sfx_events") or [])
    if sfx_events:
        cues = {str(item["cue"]) for item in sfx_events}
        materialize_episode_sfx(folder, cues, ROOT)
        for shot in shots:
            shot_cues = [str(item["cue"]) for item in sfx_events if item.get("shot_id") == shot["id"]]
            shot["sfx"] = list(dict.fromkeys(shot_cues))
    else:
        fallback_cues = {str(c) for shot in shots for c in shot.get("sfx", []) if str(c).strip()}
        if fallback_cues:
            materialize_episode_sfx(folder, fallback_cues, ROOT)
    audio_cfg = styled.setdefault("audio", {})
    audio_cfg["sfx_events"] = sfx_events
    audio_cfg["sfx_mix"] = {
        "volume": float(sfx_cfg.get("volume", 0.42)),
        "duck_under_voice": bool(sfx_cfg.get("duck_under_voice", True)),
        "duck_threshold": float(sfx_cfg.get("duck_threshold", 0.02)),
        "duck_ratio": float(sfx_cfg.get("duck_ratio", 3.5)),
        "cinema_bgm_bed": bool(sfx_cfg.get("cinema_bgm_bed", True)),
    }

    bench_dir = folder / "reports" / "benchmarks" / name
    bench_dir.mkdir(parents=True, exist_ok=True)
    (bench_dir / "shot_edit_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if rich_master:
        (bench_dir / "media_enrichment_report.json").write_text(
            json.dumps(enrichment_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (bench_dir / "preset_injection_audit.json").write_text(
        json.dumps(preset_injection_audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return styled


def _sync_production_manifest(
    folder: Path,
    timeline: dict[str, Any],
    *,
    preview: bool = False,
    profile: str | None = None,
) -> dict[str, Any]:
    """Promote stale SMOKE_TEST manifests to PRODUCTION_RELEASE for full verified renders."""
    manifest_path = folder / "production_manifest.json"
    existing: dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, ValueError, TypeError):
            existing = {}

    full_profile = (profile or "D").upper() not in {"A", "B"}
    map_audit = dict(
        timeline.get("scene", {}).get("map_layer", {}).get("effect_data_audit") or {}
    )
    needs_geometry = map_audit.get("status") == "NEEDS_SOURCED_GEOMETRY"

    if preview or not full_profile:
        target_mode = "SMOKE_TEST"
    elif needs_geometry:
        if existing.get("mode") == "REGRESSION":
            return existing
        target_mode = "SMOKE_TEST"
    elif existing.get("mode") in (None, "", "SMOKE_TEST"):
        target_mode = "PRODUCTION_RELEASE"
    else:
        return existing

    payload = {
        **existing,
        "mode": target_mode,
        "director": existing.get("director") or "SCRIPT_ONLY",
    }
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", required=True)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--preview", action="store_true",
                        help="Render complete scripted beats with diverse edit layers at 720x1280")
    parser.add_argument("--preset", help="Apply a reference style preset from presets/<name>.json")
    parser.add_argument("--enable-3d", action="store_true",
                        help="Enable domain-matched 3D Blender entities alongside satellite globe")
    parser.add_argument("--profile", choices=("A", "B", "C", "D"),
                        help="Execution profile: A=Storyboard, B=Animatic(540p30), C=Motion(720p60), D=Production(1080p60)")
    parser.add_argument("--accept", choices=("SMOKE_TEST", "REGRESSION", "PRODUCTION_RELEASE"))
    parser.add_argument("--allow-preset-fallback", action="store_true",
                        help="Cho phép rơi về preset 'Hải Đăng' khi thiếu owner_v3turbo.npz (mặc định fail-fast)")
    args = parser.parse_args()
    if not re.fullmatch(r"(?:EP|VEBAY_BENCH)_[A-Za-z0-9_]+", args.episode):
        parser.error("episode ID must use EP_ or VEBAY_BENCH_ followed by letters, digits or underscores")
    folder = ROOT / "episodes" / args.episode
    if not folder.is_dir():
        parser.error(f"missing episode folder: {folder}")
    if args.accept:
        print(json.dumps(evaluate_episode(folder, args.accept), ensure_ascii=False, indent=2))
        return
    timeline = parse_script(folder)
    report = audit(folder, timeline)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.audit:
        return
    preset_cfg = None
    eff_preset_arg = args.preset
    if not eff_preset_arg and (folder / "episode_config.json").is_file():
        try:
            cfg_preset_val = str(json.loads((folder / "episode_config.json").read_text(encoding="utf-8")).get("preset") or "").strip()
            if cfg_preset_val in {"editor_nhieuchuyen", "vebay_signature"}:
                eff_preset_arg = cfg_preset_val
        except (OSError, ValueError):
            eff_preset_arg = None
    if eff_preset_arg:
        from engine.editorial_policy import load_preset
        preset_cfg = copy.deepcopy(load_preset(eff_preset_arg))
        if str(preset_cfg.get("renderer_mode") or "").strip().lower() in {"editor_nhieuchuyen", "vebay_signature"}:
            from engine.editor_nhieuchuyen.renderer import build_editor_nhieuchuyen_episode
            prof = args.profile or ("C" if args.preview else "D")
            result = build_editor_nhieuchuyen_episode(
                folder,
                profile=prof,
                preview=bool(args.preview),
                preset_name=str(preset_cfg.get("name") or eff_preset_arg),
                allow_preset_fallback=bool(args.allow_preset_fallback),
            )
            if prof == "A":
                print(f"STORYBOARD_READY {result}", flush=True)
            print(f"Rendered: {result}")
            return
    if args.enable_3d:
        from engine.editorial_policy import load_preset
        preset_cfg = copy.deepcopy(preset_cfg or load_preset("vebay_v23_3d"))
        preset_cfg["enable_3d_entities"] = True
    from engine.vieneu_provider import (
        OWNER_VOICE_ID,
        is_owner_voice_id,
        load_config as _load_vc,
        require_owner_voice as _req_owner_voice,
        save_config as _save_vc,
        write_voice_audit_report as _write_voice_audit_report,
    )
    vc_now = _load_vc(folder)
    target_mode = str(((preset_cfg or {}).get("voice") or {}).get("mode") or vc_now.get("mode") or "v3turbo")
    owner_gate = _req_owner_voice(mode=target_mode, allow_preset_fallback=bool(args.allow_preset_fallback))
    voice_config = folder / "audio" / "voice_config.json"
    enforced_voice = str(((preset_cfg or {}).get("voice") or {}).get("enforce_voice_id") or OWNER_VOICE_ID).strip()
    if owner_gate["owner_voice_active"] and is_owner_voice_id(enforced_voice):
        enforced_voice = OWNER_VOICE_ID
    elif not owner_gate["owner_voice_active"]:
        enforced_voice = str(owner_gate["voice_id"])
    if enforced_voice:
        if not voice_config.is_file() or vc_now.get("voice_id") != enforced_voice or vc_now.get("provider") != "vieneu":
            _save_vc(folder, {
                "provider": "vieneu",
                "mode": target_mode,
                "voice_id": enforced_voice,
            })
    missing_voice = any(not (folder / "audio" / f"{shot['id']}.wav").is_file() for shot in timeline["shots"])
    manifest_voice_mismatch = False
    if enforced_voice:
        tts_manifest_p = folder / "audio" / "tts_manifest.json"
        if not tts_manifest_p.is_file():
            manifest_voice_mismatch = True
        else:
            try:
                tm_data = json.loads(tts_manifest_p.read_text(encoding="utf-8"))
                shot_rows = {str(r.get("shot_id") or ""): r for r in (tm_data.get("shots") or [])}
                manifest_voice_mismatch = any(
                    str((shot_rows.get(shot["id"]) or {}).get("provider") or "") != "vieneu"
                    or str((shot_rows.get(shot["id"]) or {}).get("voice_id") or "") != enforced_voice
                    for shot in timeline["shots"]
                )
            except (OSError, ValueError):
                manifest_voice_mismatch = True
    stale_voice = (not voice_outputs_current(folder, timeline)) or manifest_voice_mismatch
    if (
        stale_voice
        and os.environ.get("VEBAY_QA_PROTOCOL", "v23").strip().lower() == "v22"
        and bool((preset_cfg or {}).get("enable_3d_entities"))
        and not missing_voice
        and not manifest_voice_mismatch
        and (folder / "audio" / "timeline_lock.json").is_file()
        and (folder / "audio" / "tts_manifest.json").is_file()
    ):
        try:
            _tm_ok = json.loads((folder / "audio" / "tts_manifest.json").read_text(encoding="utf-8"))
            _rows_ok = {str(r.get("shot_id") or ""): r for r in (_tm_ok.get("shots") or [])}
            if (
                _tm_ok.get("expressive_version") == "v21_haidang_expressive_2"
                and all(
                    (_rows_ok.get(s["id"]) or {}).get("text") == s.get("voice")
                    for s in timeline["shots"]
                )
            ):
                stale_voice = False
        except (OSError, ValueError):
            pass
    if stale_voice and voice_config.is_file():
        print("VOICE_SYNTHESIS VieNeu-TTS: generating real shot WAV files", flush=True)
        synthesize_episode(folder, allow_preset_fallback=bool(args.allow_preset_fallback))
    elif missing_voice:
        missing = [shot["id"] for shot in timeline["shots"] if not (folder / "audio" / f"{shot['id']}.wav").is_file()]
        raise FileNotFoundError(
            f"missing spoken WAV for {missing}; add audio/voice_config.json for VieNeu-TTS or upload real WAV files"
        )
    else:
        _write_voice_audit_report(folder, preset=eff_preset_arg)
    timeline = lock_timeline_to_spoken_wav(folder, timeline)
    lock = timeline["voice_timeline_lock"]
    extended = [item for item in lock["shots"] if item["extended_frames"]]
    print(
        f"VOICE_TIMELINE_LOCK {lock['locked_total_frames']}/{timeline['fps']} frames; "
        f"extended_shots={len(extended)}",
        flush=True,
    )
    if args.preview:
        timeline = select_editorial_preview(timeline)
        (folder / "reports").mkdir(parents=True, exist_ok=True)
        (folder / "reports" / "script_preview_selection.json").write_text(
            json.dumps(timeline["preview_selection"], ensure_ascii=False, indent=2),
            encoding="utf-8")
        print("SCRIPT_PREVIEW_SELECTION " + json.dumps(
            timeline["preview_selection"], ensure_ascii=False), flush=True)
    _sync_production_manifest(folder, timeline, preview=bool(args.preview), profile=args.profile)
    print(f"SCRIPT_DIRECTED_RENDER {len(timeline['shots'])} shots; AI director disabled", flush=True)
    if preset_cfg is not None:
        timeline = apply_preset_to_timeline(timeline, preset_cfg, folder)
        (folder / "episode_timeline.json").write_text(
            json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        from engine.original_sfx_kit import resolve_scripted_cues
        from engine.sfx_engine import materialize_episode_sfx, plan_event_sfx
        from engine.director_animation_compiler import compile_reference_edit_plan
        lib_sfx = sorted((ROOT / "assets" / "sfx").glob("*.wav"))
        lib_names = {p.stem for p in lib_sfx}
        shot_cues = [cue for shot in timeline["shots"] for cue in shot.get("sfx", [])]
        kit_cues = [c for c in shot_cues if c not in lib_names]
        resolve_scripted_cues(folder / "audio" / "sfx", kit_cues)
        materialize_episode_sfx(folder, [c for c in shot_cues if c in lib_names], ROOT)
        cfg_path = folder / "episode_config.json"
        if cfg_path.is_file():
            ep_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if ep_cfg.get("preset_config") and "preset_config" not in timeline:
                timeline["preset_config"] = ep_cfg["preset_config"]
            if ep_cfg.get("audio") and "audio" not in timeline:
                timeline["audio"] = copy.deepcopy(ep_cfg["audio"])
        # Always compile auditable reference_edit_plan.json for QA
        ov_map = {str(s["id"]): copy.deepcopy(list(s.get("overlays") or [])) for s in timeline["shots"]}
        ml_layer = dict(timeline.get("scene", {}).get("map_layer") or {})
        ref_plan = compile_reference_edit_plan(timeline, ov_map, ml_layer, preset=timeline.get("preset_config"))
        (folder / "reports").mkdir(parents=True, exist_ok=True)
        (folder / "reports" / "reference_edit_plan.json").write_text(
            json.dumps(ref_plan, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        sfx_events = list((timeline.get("audio") or {}).get("sfx_events") or ref_plan.get("sfx_events") or [])
        if sfx_events:
            materialize_episode_sfx(folder, {str(e["cue"]) for e in sfx_events}, ROOT)
            timeline.setdefault("audio", {})["sfx_events"] = sfx_events
    is_v23_run = bool((timeline.get("preset_config") or {}).get("enable_v23"))
    if args.profile == "A":
        timeline["execution_profile"] = "A_STORYBOARD"
        timeline["output_suffix"] = "_storyboard_v23" if is_v23_run else "_storyboard"
    elif args.profile == "B":
        ratio = 30.0 / max(1, int(timeline["fps"]))
        timeline["execution_profile"] = "B_ANIMATIC"
        timeline["width"], timeline["height"] = ((540, 960) if timeline["format"] == "9:16" else (960, 540))
        timeline.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [timeline["width"], timeline["height"]]
        timeline["fps"] = 30
        cursor = 0
        for s in timeline["shots"]:
            s["start_frame"] = cursor
            s["end_frame"] = max(cursor + 2, round(int(s["end_frame"]) * ratio))
            if isinstance(s.get("transition_in"), dict) and "duration_frames" in s["transition_in"]:
                s["transition_in"]["duration_frames"] = max(8, round(int(s["transition_in"]["duration_frames"]) * ratio))
            cursor = s["end_frame"]
        timeline["total_frames"] = timeline["shots"][-1]["end_frame"]
        timeline = lock_timeline_to_spoken_wav(folder, timeline)
        timeline["output_suffix"] = "_animatic_v23_540p30" if is_v23_run else "_animatic_540p30"
        if is_v23_run:
            from engine.v23.pipeline import sync_v23_after_profile_rescale
            sync_v23_after_profile_rescale(folder, timeline)
    elif args.profile == "C":
        timeline["execution_profile"] = "C_MOTION"
        timeline["width"], timeline["height"] = ((720, 1280) if timeline["format"] == "9:16" else (1280, 720))
        timeline.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [timeline["width"], timeline["height"]]
        timeline["output_suffix"] = "_motion_v23_720p60" if is_v23_run else "_motion_720p60"
        if is_v23_run:
            from engine.v23.pipeline import sync_v23_after_profile_rescale
            sync_v23_after_profile_rescale(folder, timeline)
    elif args.profile == "D":
        timeline["execution_profile"] = "D_PRODUCTION"
        if is_v23_run:
            timeline["output_suffix"] = "_production_v23_1080p60"
            from engine.v23.pipeline import sync_v23_after_profile_rescale
            sync_v23_after_profile_rescale(folder, timeline)

    if bool((timeline.get("preset_config") or {}).get("enable_3d_entities")) or bool(timeline.get("map_only_3d_globe")):
        from engine.entity_3d.generalized_3d_director import (
            compile_generalized_entity3d_plan,
            polish_generalized_3d_timeline,
            sync_map_layer_shots_to_camera_plan,
        )
        from engine.sfx_engine import materialize_episode_sfx

        for s in timeline["shots"][1:]:
            if isinstance(s.get("transition_in"), dict) and s["transition_in"].get("kind") == "hard_cut":
                s["transition_in"].pop("duration_frames", None)
        polish_generalized_3d_timeline(timeline, timeline["preset_config"], folder=folder)
        _sfx_3d = list((timeline.get("audio") or {}).get("sfx_events") or [])
        if _sfx_3d:
            materialize_episode_sfx(folder, {str(e["cue"]) for e in _sfx_3d}, ROOT)
        timeline["entity3d_plan"] = compile_generalized_entity3d_plan(
            timeline,
            timeline["preset_config"],
            folder=folder,
            episode_id=str(timeline.get("episode_id") or folder.name),
        )
        sync_map_layer_shots_to_camera_plan(timeline)
        (folder / "episode_timeline.json").write_text(
            json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    result = render(folder, timeline)
    if args.profile == "A":
        print(f"STORYBOARD_READY {result}", flush=True)
        print(f"Rendered: {result}")
        return
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height,avg_frame_rate,nb_frames",
                            "-of", "json", str(result)], capture_output=True, text=True, check=True)
    stream = json.loads(probe.stdout)["streams"][0]
    if (int(stream["width"]), int(stream["height"])) != (timeline["width"], timeline["height"]):
        raise RuntimeError(f"encoded resolution mismatch: {stream}")
    if stream.get("nb_frames") and int(stream["nb_frames"]) != timeline["total_frames"]:
        raise RuntimeError(f"encoded frame count mismatch: {stream['nb_frames']} != {timeline['total_frames']}")
    print(f"MEDIA_QA frames={stream.get('nb_frames')} fps={stream['avg_frame_rate']} "
          f"resolution={stream['width']}x{stream['height']}", flush=True)
    print(f"Rendered: {result}")


if __name__ == "__main__":
    main()
