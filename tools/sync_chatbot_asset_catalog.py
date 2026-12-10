"""Synchronize cloned MapEffect presets, 3D registries, SFX IDs, and VEBAY V23.6.1 Chatbot JSON catalogs."""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.editor_nhieuchuyen.camera_v23_4 import V23_4_CAMERA_MODES, V23_4_TRANSITIONS  # noqa: E402
from engine.editor_nhieuchuyen.geo_accuracy_audit import V23_5_FEATURE_ZOOM_RANGES  # noqa: E402
from engine.editor_nhieuchuyen.map_tiles_and_osm import SINGLE_CANONICAL_MAP_LOCK  # noqa: E402
from engine.editor_nhieuchuyen.mapeffect_engine.country_flags import FLAG_MODES  # noqa: E402
from engine.editor_nhieuchuyen.mapeffect_engine.geo_locked_weather import (  # noqa: E402
    WEATHER_PRESETS,
    WEATHER_REGION_TYPES,
)
from engine.editor_nhieuchuyen.mapeffect_engine.motion_fx_and_typo import (  # noqa: E402
    ACTIVE_FX_ALIAS_MAP,
    ACTIVE_MOTION_FX_PRESETS,
    ARROW_3D_STYLES,
    CALLOUT_ALIAS_MAP,
    CALLOUT_STYLES,
    CHART_TYPES,
    INTRO_ALIAS_MAP,
    INTRO_TEMPLATES,
    KINETIC_TEXT_ALIAS_MAP,
    KINETIC_TEXT_PRESETS,
    MAP_TEXT_STYLES,
)
from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import (  # noqa: E402
    MOVING_3D_CATALOG,
    is_blocked_human_asset,
)
from engine.editor_nhieuchuyen.mapeffect_engine.pins_and_markers import (  # noqa: E402
    PIN_PRESET_CATALOG,
    RADAR_COVERAGE_STYLES,
    TAM_NGAM_VARIANTS,
)
from engine.editor_nhieuchuyen.mapeffect_engine.real_routing import TRANSPORT_MODES  # noqa: E402
from engine.editor_nhieuchuyen.mapeffect_engine.stroke_icons_100 import (  # noqa: E402
    STROKE_ICON_CATALOG_100,
)
from engine.editor_nhieuchuyen.mapeffect_engine.templates_pro import MAPEFFECT_TEMPLATES  # noqa: E402
from engine.editor_nhieuchuyen.mapeffect_engine.tts_and_audio_fx import (  # noqa: E402
    MAPEFFECT_SFX_CATALOG,
)
from engine.sfx_engine import SFX_GENERATORS  # noqa: E402

MAPEFFECT_DIR = ROOT / "assets" / "mapeffect"
PRESETS_DIR = MAPEFFECT_DIR / "presets"
MASTER_CATALOG_PATH = MAPEFFECT_DIR / "vebay_v23_6_chatbot_asset_catalog.json"
COMPACT_CATALOG_PATH = MAPEFFECT_DIR / "vebay_v23_6_chatbot_prompt_pack.json"

_CHATBOT_VOICE_PROFILE = "owner_cloned_v3turbo"
_CHATBOT_VOICE_LABEL = "Giọng chính chủ (Phất Bậy)"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _compact_text(raw: str) -> str:
    return " ".join(str(raw or "").split()).strip()


def _load_local_registry_3d() -> list[dict[str, Any]]:
    """Return approved, non-human local Blender/VEBAY 3D assets from assets/3d/registry.json."""
    reg_path = ROOT / "assets" / "3d" / "registry.json"
    if not reg_path.is_file():
        return []
    reg = _read_json(reg_path)
    out: list[dict[str, Any]] = []
    for item in reg.get("assets") or []:
        if not isinstance(item, dict):
            continue
        if item.get("quarantine_status") != "approved" or item.get("role") == "background":
            continue
        aid = str(item.get("asset_id") or "").strip()
        if not aid or is_blocked_human_asset(aid):
            continue
        dims = item.get("dimensions_meters") or {}
        out.append({
            "id": aid,
            "category": str(item.get("category") or "").strip(),
            "length_m": dims.get("length"),
            "width_m": dims.get("width"),
            "height_m": dims.get("height"),
            "license": str(item.get("license_id") or "CC0-1.0"),
        })
    return out


def _normalize_individual_presets() -> dict[str, Any]:
    """Update individual preset JSON files and return normalized intermediate dicts."""
    # 1. single_canonical_map_policy.json
    map_policy_path = PRESETS_DIR / "single_canonical_map_policy.json"
    map_policy = _read_json(map_policy_path) if map_policy_path.is_file() else {}
    map_policy.update({
        "policy": "SINGLE_CANONICAL_MAP_LOCK",
        "single_canonical_map_lock": bool(SINGLE_CANONICAL_MAP_LOCK),
        "active_map_id": "satellite_canonical",
        "auto_globe_below_zoom": 5.8,
        "note": "User explicitly mandated ONLY 1 canonical satellite map style; all LUT styles/morphs bypassed in episode renders.",
        "chatbot_instruction": (
            "CHỈ SỬ DỤNG ĐÚNG 1 LOẠI BẢN ĐỒ VỆ TINH DUY NHẤT xuyên suốt mọi shot; "
            "TUYỆT ĐỐI KHÔNG sinh tag đổi màu bản đồ (map_style / map_style_morph)."
        ),
    })
    _atomic_write_json(map_policy_path, map_policy)

    # 2. doc_chu.json
    doc_chu_path = PRESETS_DIR / "doc_chu.json"
    doc_chu = {
        "tool": "Đọc chữ",
        "gated_on_live_site": "LOGIN_REQUIRED",
        "login_required": False,
        "vebay_owner_voice_override": f"{_CHATBOT_VOICE_LABEL} locked locally",
        "owner_voice_active": True,
        "voice_profile": _CHATBOT_VOICE_PROFILE,
        "voice_label": _CHATBOT_VOICE_LABEL,
        "phonetic_engine": "v23_2_multipref_presence_pause",
        "prosody_modes": {
            "hook_climax": "1.04x (+1.2 dB)",
            "story": "1.00x",
            "finale": "0.96x",
        },
        "speech_rate_words_per_sec": "3.0-3.5",
    }
    _atomic_write_json(doc_chu_path, doc_chu)

    # 3. templates.json — strip human group "nk" into allowed_groups while preserving total_live=19
    templates_path = PRESETS_DIR / "templates.json"
    templates_data = _read_json(templates_path)
    blocked_groups = ["nk"]
    allowed_groups = [
        grp for grp in (templates_data.get("groups") or [])
        if isinstance(grp, dict) and str(grp.get("nhom") or "").strip().lower() not in blocked_groups
    ]
    sub_variants = {
        k: v for k, v in (templates_data.get("sub_variants") or {}).items()
        if str(k).strip().lower() not in blocked_groups
    }
    templates_data["total_live"] = len(templates_data.get("groups") or [])
    templates_data["allowed_non_human_count"] = len(allowed_groups)
    templates_data["blocked_human_groups"] = blocked_groups
    templates_data["allowed_groups"] = allowed_groups
    templates_data["sub_variants"] = sub_variants
    _atomic_write_json(templates_path, templates_data)

    # 4. bieu_do.json — note Split-Flap Counter default & clean 17 non-human / 18 total
    bieu_do_path = PRESETS_DIR / "bieu_do.json"
    bieu_do_data = _read_json(bieu_do_path)
    bieu_do_data["total_live"] = 18
    bieu_do_data["allowed_non_human_count"] = len(bieu_do_data.get("items") or [])
    bieu_do_data["blocked_human_items"] = ["vnguoi"]
    bieu_do_data["vebay_default_metric_card"] = "Split-Flap Counter (#0B1220 navy card, 1px #F59E0B gold border, #F59E0B amber digits)"
    _atomic_write_json(bieu_do_path, bieu_do_data)

    # 5. manifest.json — add vebay_v23_6_policy & chatbot_catalog_path
    manifest_path = MAPEFFECT_DIR / "manifest.json"
    manifest = _read_json(manifest_path)
    manifest["vebay_v23_6_policy"] = {
        "schema": "vebay.chatbot_asset_catalog.v23.6.1",
        "single_canonical_map_lock": bool(SINGLE_CANONICAL_MAP_LOCK),
        "single_map_id": "satellite_canonical",
        "zero_human_stickman": True,
        "owner_voice_active": True,
        "voice_profile": _CHATBOT_VOICE_PROFILE,
        "voice_label": _CHATBOT_VOICE_LABEL,
        "default_metric_card": "split_flap_counter",
        "safe_zone_9_16": {"x": "0.08-0.84", "y": "0.20-0.68"},
        "sovereignty_label_lock_max_px": 2.0,
    }
    manifest["chatbot_catalog_path"] = "assets/mapeffect/vebay_v23_6_chatbot_asset_catalog.json"
    manifest["chatbot_compact_catalog_path"] = "assets/mapeffect/vebay_v23_6_chatbot_prompt_pack.json"
    _atomic_write_json(manifest_path, manifest)

    return {
        "manifest": manifest,
        "map_policy": map_policy,
        "doc_chu": doc_chu,
        "templates": templates_data,
        "bieu_do": bieu_do_data,
    }


def build_chatbot_catalogs() -> tuple[dict[str, Any], dict[str, Any]]:
    """Build both full Master JSON and compact (<25 KB) JSON catalogs from repo truth."""
    normalized = _normalize_individual_presets()

    icon_dong = _read_json(PRESETS_DIR / "icon_dong_100.json")
    models_3d = _read_json(PRESETS_DIR / "them_file_3d.json")
    doi_tuong = _read_json(PRESETS_DIR / "doi_tuong.json")
    tien_ich = _read_json(PRESETS_DIR / "tien_ich.json")
    call_out = _read_json(PRESETS_DIR / "call_out.json")
    hieu_ung_chu = _read_json(PRESETS_DIR / "hieu_ung_chu.json")
    hieu_ung_dong = _read_json(PRESETS_DIR / "hieu_ung_dong.json")
    thoi_tiet = _read_json(PRESETS_DIR / "thoi_tiet.json")
    am_thanh = _read_json(PRESETS_DIR / "am_thanh.json")
    flags_live = _read_json(PRESETS_DIR / "flags_index_live.json")
    local_3d_assets = _load_local_registry_3d()

    from backend.script_preflight import SFX_SYNONYMS  # local import avoids circular startup

    # Filter any accidental human item from preset arrays
    icon_items = [
        it for it in (icon_dong.get("items") or [])
        if not is_blocked_human_asset(f"{it.get('id', '')} {it.get('label', '')}")
    ]
    model_items = [
        m for m in (models_3d.get("models") or [])
        if not is_blocked_human_asset(f"{m.get('id', '')} {m.get('text', '')}")
    ]
    object_items = [
        o for o in (doi_tuong.get("items") or [])
        if not is_blocked_human_asset(f"{o.get('kind', '')} {o.get('label', '')}")
    ]
    local_glb_models = [
        {"id": m["id"], "category": m["category"], "label": _compact_text(m.get("text", "")), "glb": m["glb"]}
        for m in model_items
        if m.get("downloaded_local")
    ]
    moving_3d_keys = sorted(MOVING_3D_CATALOG.keys())
    engine_icon_keys = sorted(STROKE_ICON_CATALOG_100.keys())
    studio_sfx_by_role: dict[str, list[str]] = {}
    for sfx_id, (_, role) in SFX_GENERATORS.items():
        studio_sfx_by_role.setdefault(role, []).append(sfx_id)

    hard_rules = {
        "fps_lock": {
            "enabled": True,
            "fps": 60,
            "rule": "Khóa cứng 60fps toàn hệ thống cho mọi clip preview & production (1080x1920 @ 60fps).",
        },
        "single_map_lock": {
            "enabled": bool(SINGLE_CANONICAL_MAP_LOCK),
            "active_map_id": "satellite_canonical",
            "rule": (
                "CHỈ SỬ DỤNG ĐÚNG 1 LOẠI BẢN ĐỒ VỆ TINH ĐIỆN ẢNH DUY NHẤT xuyên suốt toàn bộ video "
                "(tự động chuyển sang quả địa cầu 3D globe có khí quyển khi zoom < 5.8 và phối cảnh 3D vệ tinh sắc nét khi zoom >= 5.8). "
                "TUYỆT ĐỐI CẤM đổi màu/style bản đồ (KHÔNG viết map_style khác hoặc map_style_morph)."
            ),
        },
        "zero_human_stickman": {
            "enabled": True,
            "rule": (
                "CẤM TUYỆT ĐỐI mọi model 3D, icon, template, hình minh họa con người, stickman, "
                "lính bộ binh hình người, presenter, avatar. Chỉ dùng khí tài, công trình, phương tiện, vector & biểu đồ."
            ),
        },
        "owner_voice_lock": {
            "owner_voice_active": True,
            "voice_profile": _CHATBOT_VOICE_PROFILE,
            "voice_label": _CHATBOT_VOICE_LABEL,
            "login_required": False,
            "target_words_per_sec": "3.0-3.5",
            "rule": (
                "Khóa cố định toàn cục Giọng chính chủ (Phất Bậy) local (VieNeu-TTS v3turbo); "
                "không cần đăng nhập mục Đọc chữ (PRO MAX); CẤM nhắc hay dùng giọng preset cũ ngoài hệ thống."
            ),
        },
        "sovereignty_lock": {
            "max_label_drift_px": 2.0,
            "rule": (
                "Mọi shot bản đồ toàn cảnh Việt Nam / Biển Đông bắt buộc khoanh vùng và hiển thị đầy đủ "
                "'Quần đảo Hoàng Sa (Việt Nam)' và 'Quần đảo Trường Sa (Việt Nam)' khóa đúng tâm vòng khoanh (<= 2.0 px). "
                "Tập quốc tế tách biệt hoàn toàn (PASS_ISOLATED), tuyệt đối không chèn nhãn Việt Nam."
            ),
        },
        "visual_budget_and_safe_zone": {
            "z_order_layers": ["L1_SatelliteGlobe", "L2_FlagZoom<=8.5+ZoningGlow", "L3_Route+Radar+Arrows+Weather", "L4_3DObjects+Shadow", "L5_Pins+Badges+Buildings", "L6_SingleCardOrSplitFlap", "L7_TitlesCleanCut"],
            "safe_zone_9_16": {"x": "8%-84%", "y": "20%-68%"},
            "max_callout_or_chart_per_shot": 1,
            "max_moving_3d_per_shot": 2,
            "max_pins_per_shot": 2,
            "min_pin_separation_pct_h": 18,
            "default_metric_card": "Split-Flap Counter (#0B1220 navy, 1px #F59E0B gold border, #F59E0B amber digits)",
            "clean_press_photos": "Ảnh báo chí thật giữ nguyên vẹn trong Editorial Glass Card (Ken Burns 1.00->1.06, CẤM GrabCut, CẤM chữ nguồn NASA:/USGS:/Nguồn:).",
            "no_cipher_scramble": "KHÔNG tạo ký tự mã hóa rác (hud_decode tự hiện trọn từng từ tiếng Việt).",
        },
        "asset_size_lock": {
            "unit": "percent_of_frame_width_W (540px preview / 1080px master)",
            "moving_vehicles": {
                "ids": ["may-bay-phan-luc", "jetsu30", "tank", "xe_tang", "tau-cho-hang", "o-to-con"],
                "zoom_lt_12_5": "6%-9% W",
                "zoom_ge_12_5": "8%-11% W",
                "floor_pct_w": 5,
                "airborne_shadow_px": "18-24px",
                "heading_lock": "tangent_screen_bearing",
            },
            "buildings_3d_glb": {
                "ids": ["nha-ga-san-bay", "cau-day-vang", "benh-vien", "hang-rao-bien-gioi", "dai-bac"],
                "zoom_lt_12_5": "7%-10% W",
                "zoom_ge_12_5": "12%-18% W",
                "rule": "Neo tọa độ thực; đặt lệch trái nếu bên phải có thẻ ảnh hoặc Split-Flap.",
            },
            "pins_and_reticles": {
                "ids": ["Ghim hologram", "Ghim neon", "Tâm ngắm", "Ghim bảng tên", "Ghim loé vàng", "Ghim vàng kim loại", "Huy hiệu lục giác"],
                "zoom_lt_12_5": {"icon": "6%-8% W", "max_label": "<=32% W"},
                "zoom_ge_12_5": {"icon": "7%-9% W", "max_label": "<=34% W"},
                "max_per_shot": 2,
                "min_separation_pct_h": 18,
            },
            "cards_and_split_flap": {
                "ids": ["Split-Flap Counter", "ca_congNghe", "ca_vangKim"],
                "zoom_lt_12_5": "34%-42% W",
                "zoom_ge_12_5": "36%-44% W",
                "max_per_shot": 1,
                "x_zone": "44%-82% W",
            },
        },
    }

    catalog_overview = {
        "icon_dong": {"total_live": 100, "cloned_non_human_svgs": len(icon_items), "engine_stroke_icons_100": len(engine_icon_keys)},
        "kho_mau_3d": {"total_live": 62, "non_human_catalog": len(model_items), "downloaded_local_glb_and_sprites": len(local_glb_models), "vebay_blender_3d_approved_non_human": len(local_3d_assets)},
        "doi_tuong": {"total_live": 82, "non_human_catalog": len(object_items), "moving_3d_engine_keys": len(moving_3d_keys), "flags_countries": len(flags_live)},
        "tien_ich": {"total_groups": len(tien_ich.get("top_categories") or []), "pin_presets": len(PIN_PRESET_CATALOG), "tam_ngam_variants": len(TAM_NGAM_VARIANTS), "radar_styles": len(RADAR_COVERAGE_STYLES), "transport_modes": len(TRANSPORT_MODES)},
        "call_out": {"total_live": len(call_out.get("items") or []), "engine_callout_styles": len(CALLOUT_STYLES)},
        "hieu_ung_chu": {"total_live": len(hieu_ung_chu.get("items") or []), "engine_kinetic_presets": len(KINETIC_TEXT_PRESETS), "map_text_styles": len(MAP_TEXT_STYLES)},
        "bieu_do": {"total_live": 18, "allowed_non_human_items": len(normalized["bieu_do"]["items"]), "engine_chart_types": len(CHART_TYPES), "default_card": "split_flap_counter"},
        "templates": {"total_live": 19, "allowed_non_human_groups": len(normalized["templates"]["allowed_groups"]), "blocked_human_groups": ["nk"], "engine_templates": len(MAPEFFECT_TEMPLATES), "intro_templates": len(INTRO_TEMPLATES)},
        "thoi_tiet": {"live_effects": len(thoi_tiet.get("effects") or []), "live_presets": len(thoi_tiet.get("presets") or []), "engine_weather_presets": len(WEATHER_PRESETS)},
        "am_thanh": {"live_sfx_wav_132": len(am_thanh.get("items") or []), "studio_48khz_sfx_ids": len(SFX_GENERATORS), "mapeffect_sfx_cues": len(MAPEFFECT_SFX_CATALOG)},
        "doc_chu": {"gated_on_live_site": "LOGIN_REQUIRED", "vebay_local_voice": _CHATBOT_VOICE_LABEL, "login_required": False},
    }

    camera_and_zoom = {
        "feature_type_zoom_ranges": {k: list(v) for k, v in V23_5_FEATURE_ZOOM_RANGES.items()},
        "camera_modes_6": list(V23_4_CAMERA_MODES),
        "transitions_5": list(V23_4_TRANSITIONS),
        "no_consecutive_same_camera_mode": True,
        "flag_attach_zoom_cutoff": {"full_until": 8.5, "fade_out_end": 9.0, "zoom_gt_9_alpha": 0.0},
    }

    script_templates = {
        "standard_7_field_example": (
            "EPISODE_ID: EP_NEW_VIDEO\n"
            "FORMAT: 9:16\n"
            "FPS: 60\n"
            "SCENE_TYPE: map_studio_stage\n\n"
            "## SHOT 01 — 00:00–00:05\n"
            "VOICE: Câu hỏi hoặc nghịch lý đặt vấn đề ngay 00:00 (~15 từ, kết thúc bằng ? hoặc !).\n"
            "HÌNH ẢNH: [ZOOM: ĐỊA CẦU] Địa cầu 3D xoay nhanh vào vùng trọng tâm, hiển thị lãnh thổ Việt Nam, khoanh vùng đầy đủ Quần đảo Hoàng Sa (Việt Nam) và Quần đảo Trường Sa (Việt Nam).\n"
            "POPUP: 2–5 TỪ CÔ ĐỌNG\n"
            "SFX: whoosh, breath_swell\n"
            "MOTION RULE: reveal, fly_to, border_trace, kinetic_headline\n"
            "CAMERA RULE: wide_establish\n"
            "SCENE TYPE: map_studio_stage\n"
        ),
        "rich_mapeffect_v23_6_shot_example": (
            "### `SHOT_01` (`00:00–00:06`) — Intro Địa Cầu 3D\n"
            "* **Camera & Map:** `lat: 21.0408, lon: 105.8861, country_iso: VNM`, `view: globe`, `zoom: 2.50 -> 4.60`, `camera_motion: globe_spin_dive`, `transition_in: none`.\n"
            "* **VO:** \"Từ ngày 10 đến 13 tháng 12, điều gì khiến một đường băng ở Hà Nội bỗng trở thành tâm điểm thế giới?\"\n"
            "* **MapEffect PRO MAX & 3D Assets:**\n"
            "  * `intro_preset: tactical_globe_lock`\n"
            "  * `country_flag_mode: attach_country`\n"
            "  * `moving_objects_3d`: `[\"may_bay\", \"van_tai_da_phuong_thuc\"]`\n"
            "  * `kinetic_text_preset: punch_scale` → **`ĐƯỜNG BĂNG ĐẶC BIỆT NHẤT 2026`**\n"
            "  * `sfx`: `[\"whoosh_globe\", \"jet_flyby\"]`\n"
        ),
    }

    master_catalog = {
        "schema": "vebay.chatbot_asset_catalog.v23.6.1",
        "catalog_version": "23.6.2",
        "purpose": "Master Asset & Rules JSON cho ChatGPT / Custom GPT / Claude Project tự động viết kịch bản VEBAY V23.6.2 chuẩn không lỗi.",
        "template_doc": "docs/VEBAY_V23_6_2_SCRIPT_TEMPLATE.md",
        "hard_rules": hard_rules,
        "catalog_counts_overview": catalog_overview,
        "camera_and_zoom_v23_6": camera_and_zoom,
        "tags_and_engine_ids": {
            "moving_objects_3d": {
                "count": len(moving_3d_keys),
                "ids": moving_3d_keys,
                "catalog": {k: {"group": v["group"], "sheet_type": v["sheet_type"], "alt": v["alt"]} for k, v in MOVING_3D_CATALOG.items()},
                "local_cloned_glb_35": local_glb_models,
                "vebay_blender_3d_non_human": local_3d_assets,
                "cloned_3d_warehouse_non_human_56": [
                    {"id": m["id"], "category": m["category"], "text": _compact_text(m.get("text", "")), "downloaded_local": bool(m.get("downloaded_local"))}
                    for m in model_items
                ],
                "cloned_objects_non_human_65": [
                    {"kind": o["kind"], "label": o["label"], "category": o["category"]}
                    for o in object_items
                ],
            },
            "icon_dong_and_stroke_100": {
                "engine_ids": engine_icon_keys,
                "cloned_non_human_icons_85": icon_items,
            },
            "tien_ich_pins_and_utilities": {
                "pin_presets_18": PIN_PRESET_CATALOG,
                "tam_ngam_variants_5": list(TAM_NGAM_VARIANTS),
                "radar_coverage_styles_4": list(RADAR_COVERAGE_STYLES),
                "transport_modes_5": list(TRANSPORT_MODES.keys()),
                "country_flag_modes_3": list(FLAG_MODES),
                "auto_zoning": {"countries": 196, "vn_post_2025_34_provinces": True, "vn_legacy_63_optional": True},
                "live_categories_18": [
                    {"index": c["index"], "text": _compact_text(c["text"])}
                    for c in (tien_ich.get("top_categories") or [])
                ],
            },
            "call_out_132": {
                "engine_callout_styles": list(CALLOUT_STYLES),
                "aliases": CALLOUT_ALIAS_MAP,
                "cloned_items_132": call_out.get("items") or [],
            },
            "hieu_ung_chu_113": {
                "engine_kinetic_text_presets": KINETIC_TEXT_PRESETS,
                "aliases": KINETIC_TEXT_ALIAS_MAP,
                "map_text_styles_6": list(MAP_TEXT_STYLES),
                "cloned_items_113": hieu_ung_chu.get("items") or [],
            },
            "bieu_do_18": {
                "engine_chart_types": list(CHART_TYPES),
                "default_card": "split_flap_counter",
                "cloned_non_human_items": normalized["bieu_do"]["items"],
            },
            "templates_and_intro": {
                "intro_templates_6": INTRO_TEMPLATES,
                "intro_aliases": INTRO_ALIAS_MAP,
                "active_motion_fx_10": list(ACTIVE_MOTION_FX_PRESETS),
                "active_fx_aliases": ACTIVE_FX_ALIAS_MAP,
                "arrow_3d_styles_6": list(ARROW_3D_STYLES),
                "mapeffect_templates_12": MAPEFFECT_TEMPLATES,
                "cloned_non_human_groups_18": [
                    {"index": g["index"], "nhom": g["nhom"], "text": _compact_text(g["text"])}
                    for g in normalized["templates"]["allowed_groups"]
                ],
                "cloned_sub_variants": normalized["templates"]["sub_variants"],
            },
            "hieu_ung_dong_ids": hieu_ung_dong.get("all_ids") or [],
            "thoi_tiet": {
                "engine_weather_presets_8": list(WEATHER_PRESETS),
                "region_types_3": list(WEATHER_REGION_TYPES),
                "cloned_effects_7": thoi_tiet.get("effects") or [],
                "cloned_presets_4": thoi_tiet.get("presets") or [],
            },
            "tactical_war_pack": {
                "tactical_arrows": {"factions": ["red", "blue", "gold", "emerald"], "supports_pincer_and_dashed": True},
                "frontline_fill": ["advance", "retreat", "encirclement"],
                "unit_blocks_and_clash_pulse": {"nato_non_human_blocks": True, "clash_shockwave_with_sfx": ["sub_hit", "radar_ping"]},
                "live_timeline_bar": {"y_band": "0.20-0.23", "fields": ["start_label", "end_label"]},
            },
            "am_thanh_sfx": {
                "studio_48khz_by_role": studio_sfx_by_role,
                "studio_48khz_all_ids": list(SFX_GENERATORS.keys()),
                "mapeffect_sfx_16": sorted(MAPEFFECT_SFX_CATALOG.keys()),
                "accepted_sfx_synonyms": SFX_SYNONYMS,
                "cloned_wav_132": am_thanh.get("items") or [],
            },
            "flags_countries_195": flags_live,
        },
        "script_templates_for_chatbot": script_templates,
    }

    # Compact (<25 KB) copy-paste JSON for chat prompts
    compact_catalog = {
        "schema": "vebay.chatbot_prompt_pack.v23.6.1",
        "catalog_version": "23.6.2",
        "template_doc": "docs/VEBAY_V23_6_2_SCRIPT_TEMPLATE.md",
        "owner_voice": f"{_CHATBOT_VOICE_LABEL} ({_CHATBOT_VOICE_PROFILE}) - local, no login",
        "fps_lock": 60,
        "single_map_lock": "ONLY 1 canonical satellite map (satellite_canonical); globe<5.8, 3d>=5.8; NO map_style/map_style_morph swaps",
        "zero_human_stickman": True,
        "safe_zone_9_16": {"x": "8%-84%", "y": "20%-68%"},
        "default_metric_card": "split_flap_counter (#0B1220 navy, #F59E0B gold)",
        "asset_size_lock": hard_rules["asset_size_lock"],
        "sovereignty": "Quần đảo Hoàng Sa (Việt Nam) & Quần đảo Trường Sa (Việt Nam) centered inside dashed ovals on VN overview; world episodes PASS_ISOLATED",
        "counts_summary": catalog_overview,
        "camera_and_zoom": camera_and_zoom,
        "valid_ids": {
            "moving_objects_3d_36": moving_3d_keys,
            "local_glb_35": [m["id"] for m in local_glb_models],
            "vebay_3d_approved_non_human": [a["id"] for a in local_3d_assets],
            "pin_presets_18": list(PIN_PRESET_CATALOG.keys()),
            "tam_ngam_5": list(TAM_NGAM_VARIANTS),
            "radar_coverage_4": list(RADAR_COVERAGE_STYLES),
            "icon_net_ve_engine_ids": engine_icon_keys,
            "callout_presets": list(CALLOUT_STYLES) + list(CALLOUT_ALIAS_MAP.keys()),
            "kinetic_text_presets": list(KINETIC_TEXT_PRESETS.keys()) + list(KINETIC_TEXT_ALIAS_MAP.keys()),
            "chart_types": list(CHART_TYPES),
            "intro_presets": list(INTRO_TEMPLATES.keys()) + list(INTRO_ALIAS_MAP.keys()),
            "active_motion_fx": list(ACTIVE_MOTION_FX_PRESETS) + list(ACTIVE_FX_ALIAS_MAP.keys()),
            "arrow_3d_styles": list(ARROW_3D_STYLES),
            "weather_presets": list(WEATHER_PRESETS),
            "weather_modes": list(WEATHER_REGION_TYPES),
            "transport_modes": list(TRANSPORT_MODES.keys()),
            "flag_modes": list(FLAG_MODES),
            "sfx_48khz": list(SFX_GENERATORS.keys()),
            "sfx_mapeffect_aliases": sorted(MAPEFFECT_SFX_CATALOG.keys()),
        },
        "script_templates": script_templates,
    }

    _atomic_write_json(MASTER_CATALOG_PATH, master_catalog)
    _atomic_write_json(COMPACT_CATALOG_PATH, compact_catalog)
    return master_catalog, compact_catalog


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync VEBAY V23.6.1 MapEffect presets & chatbot JSON catalogs.")
    parser.parse_args()
    master, compact = build_chatbot_catalogs()
    master_kb = MASTER_CATALOG_PATH.stat().st_size / 1024.0
    compact_kb = COMPACT_CATALOG_PATH.stat().st_size / 1024.0
    print(
        json.dumps(
            {
                "status": "OK",
                "master_catalog": MASTER_CATALOG_PATH.relative_to(ROOT).as_posix(),
                "master_kb": round(master_kb, 1),
                "compact_catalog": COMPACT_CATALOG_PATH.relative_to(ROOT).as_posix(),
                "compact_kb": round(compact_kb, 1),
                "overview": master["catalog_counts_overview"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if compact_kb < 25.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
