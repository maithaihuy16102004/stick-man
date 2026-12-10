"""12 PRO MAX Documentary & Cartographic Templates for VEBAY V23.5.2 (Zero Episode Hardcoding)."""
from __future__ import annotations

import copy
from typing import Any

MAPEFFECT_TEMPLATES: dict[str, dict[str, Any]] = {
    "geopolitics_dossier": {
        "label": "Hồ sơ địa chính trị",
        "map_style": "xam_xanh",
        "intro_preset": "geo_dossier",
        "text_fx": "word_pop_gold",
        "pin_preset": "ghim_bach_kim",
        "arrow_style": "tactical_tapered",
    },
    "military_tactical_brief": {
        "label": "Bản tin radar tác chiến",
        "map_style": "toi",
        "intro_preset": "tactical_radar_brief",
        "text_fx": "typewriter_tactical",
        "pin_preset": "tam_ngam",
        "arrow_style": "3d_ribbon_arc",
    },
    "safe_haven_survival": {
        "label": "Sinh tồn & Pháo đài toàn cầu",
        "map_style": "tuoi_sang",
        "intro_preset": "satellite_lock_in",
        "text_fx": "hud_decode",
        "pin_preset": "ghim_hologram",
        "arrow_style": "dashed_flow",
    },
    "aviation_megaproject": {
        "label": "Siêu sân bay & Hàng không",
        "map_style": "ruc_ro",
        "intro_preset": "satellite_lock_in",
        "text_fx": "split_reveal",
        "pin_preset": "ghim_neon",
        "arrow_style": "3d_ribbon_arc",
    },
    "maritime_chokepoint": {
        "label": "Yết hầu hàng hải & Cảng biển",
        "map_style": "bds_song_xanh",
        "intro_preset": "expedition_compass",
        "text_fx": "highlight_sweep",
        "pin_preset": "ghim_vang_kim_loai",
        "arrow_style": "chevron_stream",
    },
    "bds_golden_zone": {
        "label": "BĐS Vùng Vàng Nổi Bật",
        "map_style": "bds_net_vang",
        "intro_preset": "geo_dossier",
        "text_fx": "impact_slam",
        "pin_preset": "ghim_loe_vang",
        "arrow_style": "tactical_tapered",
    },
    "bds_luxury_dark": {
        "label": "BĐS Nền Đen Chữ Vàng",
        "map_style": "bds_nen_den_chu_vang",
        "intro_preset": "classified_grid",
        "text_fx": "word_pop_gold",
        "pin_preset": "nen_den_vien_vang",
        "arrow_style": "tactical_tapered",
    },
    "economic_race_chart": {
        "label": "Kinh tế & Biểu đồ đối chiếu",
        "map_style": "trang_toi_gian",
        "intro_preset": "geo_dossier",
        "text_fx": "clean_fade_up",
        "pin_preset": "huy_hieu_co_ten",
        "arrow_style": "3d_ribbon_arc",
    },
    "storm_disaster_alert": {
        "label": "Cảnh báo thiên tai & Thời tiết",
        "map_style": "toi",
        "intro_preset": "breaking_geopolitics",
        "text_fx": "impact_slam",
        "pin_preset": "ghim_o_kinh",
        "arrow_style": "chevron_stream",
    },
    "historical_expedition": {
        "label": "Lịch sử & Hải trình cổ",
        "map_style": "ban_do_co",
        "intro_preset": "expedition_compass",
        "text_fx": "minimal_press",
        "pin_preset": "huy_hieu_luc_giac",
        "arrow_style": "dashed_flow",
    },
    "urban_metro_corridor": {
        "label": "Đô thị & Tuyến giao thông",
        "map_style": "bds_net_trang",
        "intro_preset": "satellite_lock_in",
        "text_fx": "clean_fade_up",
        "pin_preset": "marker_toa_nha_3d",
        "arrow_style": "3d_ribbon_arc",
    },
    "border_comparison": {
        "label": "Đối chiếu biên giới & Hành chính",
        "map_style": "tuoi_sang",
        "intro_preset": "classified_grid",
        "text_fx": "split_reveal",
        "pin_preset": "callout_vang",
        "arrow_style": "double_headed",
    },
}


def list_mapeffect_templates() -> list[str]:
    return sorted(MAPEFFECT_TEMPLATES.keys())


def apply_mapeffect_template(layer_cfg: dict[str, Any], template_id: str | None = None) -> dict[str, Any]:
    """Merge a PRO MAX composite template into shot layers without overwriting explicit shot settings."""
    out = copy.deepcopy(layer_cfg) if isinstance(layer_cfg, dict) else {}
    tid = str(template_id or out.get("template") or out.get("template_id") or "").strip().lower()
    if not tid or tid not in MAPEFFECT_TEMPLATES:
        return out
    tpl = MAPEFFECT_TEMPLATES[tid]
    for key in ("map_style", "intro_preset", "text_fx", "pin_preset", "arrow_style"):
        if not out.get(key) and tpl.get(key):
            out[key] = tpl[key]
    out["_applied_template"] = tid
    return out
