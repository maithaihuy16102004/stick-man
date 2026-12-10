"""100 Vector Stroke-Draw Documentary Icons (PRO MAX Icon Dong — Strict Zero Human Icons)."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw

from ..tokens import ROOT, get_font, normalize_render_glyphs, resolve_color, safe_rect, smoothstep
from .svg_rasterizer import rasterize_mapeffect_svg

_ICON_DONG_SVG_DIR = ROOT / "assets" / "mapeffect" / "icons" / "icon_dong"
_TIEN_ICH_SVG_DIR = ROOT / "assets" / "mapeffect" / "icons" / "tien_ich"
_NET_FX3D_SVG_DIR = ROOT / "assets" / "mapeffect" / "icons" / "net_fx3d"

_VEBAY_TO_CLONED_SVG: dict[str, tuple[str, ...]] = {
    "radar_dish": ("icon_dong/quy_hoach.svg", "tien_ich/tg-radar.svg"),
    "crosshair_target": ("tien_ich/tg-orbit.svg", "tien_ich/tg-aperture.svg"),
    "runway_strip": ("tien_ich/bt-san-bay.svg", "tien_ich/kl-san-bay.svg"),
    "airliner": ("tien_ich/san-bay.svg", "tien_ich/kl-san-bay.svg"),
    "jet_fighter": ("tien_ich/san-bay.svg", "tien_ich/tg-radar.svg"),
    "skyline_city": ("net_fx3d/net-chung-cu.svg", "icon_dong/khu_do_thi.svg"),
    "skyscraper": ("net_fx3d/net-chung-cu.svg", "icon_dong/khu_do_thi.svg"),
    "apartment_block": ("icon_dong/can_ho_studio.svg", "net_fx3d/net-chung-cu.svg"),
    "villa_house": ("icon_dong/biet_thu_nghi_duong.svg", "net_fx3d/net-nha.svg"),
    "factory_plant": ("icon_dong/khu_cong_nghiep.svg",),
    "shield": ("icon_dong/bao_hiem.svg", "icon_dong/diem_cuu_ho.svg"),
    "shield_check": ("icon_dong/bao_hiem.svg", "net_fx3d/net-ban-giao.svg"),
    "bar_chart_up": ("icon_dong/bieu_do_tang.svg", "net_fx3d/net-tang-truong.svg"),
    "trend_line_up": ("icon_dong/bieu_do_tang.svg", "net_fx3d/net-tang-truong.svg"),
    "trend_line_down": ("icon_dong/bieu_do_giam.svg",),
    "money_bag": ("icon_dong/tui_tien.svg",),
    "coin_stack": ("icon_dong/dong_xu.svg",),
    "key_access": ("icon_dong/ban_giao_nha.svg", "net_fx3d/net-chia-khoa.svg"),
    "document_dossier": ("icon_dong/so_hong.svg", "net_fx3d/net-hop-dong.svg"),
    "map_pin_drop": ("net_fx3d/net-ghim-ban-do.svg", "tien_ich/vi-tri.svg"),
    "storm_lightning": ("icon_dong/giong_set.svg",),
    "rain_cloud": ("icon_dong/mua_lon.svg",),
    "wind_cyclone": ("icon_dong/bao.svg",),
    "solar_panel": ("icon_dong/dien_mat_troi.svg",),
    "suspension_bridge": ("tien_ich/bk-cau.svg", "tien_ich/kl-cau.svg"),
    "hospital_cross": ("tien_ich/neon-benh-vien.svg",),
    "compass_rose": ("tien_ich/la-ban.svg",),
    "globe_grid": ("icon_dong/quy_hoach.svg",),
}


def resolve_cloned_icon_svg(icon_id: str) -> Path | None:
    """Resolve an icon ID directly to a genuine cloned SVG under assets/mapeffect/icons/."""
    raw = str(icon_id or "").strip().casefold().replace("-", "_").replace(" ", "_")
    base_dir = ROOT / "assets" / "mapeffect" / "icons"
    for cand in (
        _ICON_DONG_SVG_DIR / f"{raw}.svg",
        _NET_FX3D_SVG_DIR / f"{raw.replace('_', '-')}.svg",
        _TIEN_ICH_SVG_DIR / f"{raw.replace('_', '-')}.svg",
    ):
        if cand.is_file():
            return cand
    aliased = STROKE_ICON_ALIASES.get(raw, raw)
    for rel in _VEBAY_TO_CLONED_SVG.get(aliased, ()) + _VEBAY_TO_CLONED_SVG.get(raw, ()):
        cand = base_dir / rel
        if cand.is_file():
            return cand
    return None


def _circle_pts(cx: float = 0.0, cy: float = 0.0, r: float = 0.72, n: int = 16, start: float = 0.0, end: float = math.tau) -> list[tuple[float, float]]:
    return [(round(cx + r * math.cos(start + (end - start) * i / n), 3), round(cy + r * math.sin(start + (end - start) * i / n), 3)) for i in range(n + 1)]


def _box_pts(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def _ngon_pts(n: int, r: float = 0.78, cx: float = 0.0, cy: float = 0.0, rot: float = -math.pi * 0.5) -> list[tuple[float, float]]:
    return [(round(cx + r * math.cos(rot + i * math.tau / n), 3), round(cy + r * math.sin(rot + i * math.tau / n), 3)) for i in range(n + 1)]


STROKE_ICON_CATALOG_100: dict[str, list[list[tuple[float, float]]]] = {
    # 1. Military & Defense (10)
    "shield": [[(0.0, -0.82), (0.72, -0.45), (0.62, 0.25), (0.0, 0.85), (-0.62, 0.25), (-0.72, -0.45), (0.0, -0.82)]],
    "bunker_fort": [[(-0.85, 0.52), (-0.62, -0.32), (0.0, -0.68), (0.62, -0.32), (0.85, 0.52), (-0.85, 0.52)], [(-0.42, 0.05), (0.42, 0.05)], [(-0.22, 0.52), (-0.22, 0.22), (0.22, 0.22), (0.22, 0.52)]],
    "radar_dish": [[(-0.68, -0.68), (-0.42, 0.12), (0.28, 0.35)], [(-0.25, -0.25), (0.22, -0.62)], [(0.0, 0.25), (0.0, 0.82)], [(-0.48, 0.82), (0.48, 0.82)], _circle_pts(0.28, -0.62, 0.35, 8, -0.6, 1.2)],
    "jet_fighter": [[(0.0, -0.88), (0.16, -0.25), (0.85, 0.22), (0.85, 0.40), (0.18, 0.26), (0.28, 0.72), (0.0, 0.56), (-0.28, 0.72), (-0.18, 0.26), (-0.85, 0.40), (-0.85, 0.22), (-0.16, -0.25), (0.0, -0.88)]],
    "tank_armor": [[(-0.82, 0.25), (0.82, 0.25), (0.68, 0.62), (-0.68, 0.62), (-0.82, 0.25)], [(-0.45, 0.25), (-0.35, -0.28), (0.32, -0.28), (0.45, 0.25)], [(0.32, -0.10), (0.90, -0.10)]],
    "missile_rocket": [[(0.0, -0.88), (0.22, -0.38), (0.22, 0.48), (-0.22, 0.48), (-0.22, -0.38), (0.0, -0.88)], [(-0.22, 0.25), (-0.52, 0.72), (-0.22, 0.48)], [(0.22, 0.25), (0.52, 0.72), (0.22, 0.48)]],
    "naval_destroyer": [[(-0.85, 0.28), (0.85, 0.28), (0.62, 0.70), (-0.70, 0.70), (-0.85, 0.28)], [(-0.40, 0.28), (-0.32, -0.32), (0.25, -0.32), (0.35, 0.28)], [(-0.08, -0.32), (-0.08, -0.72)]],
    "submarine": [[(-0.82, 0.12), (-0.55, -0.18), (0.58, -0.18), (0.85, 0.12), (0.58, 0.42), (-0.55, 0.42), (-0.82, 0.12)], [(-0.18, -0.18), (-0.18, -0.58), (0.18, -0.58), (0.18, -0.18)], [(0.0, -0.58), (0.0, -0.82), (0.16, -0.82)]],
    "air_defense_dome": [_circle_pts(0.0, 0.45, 0.82, 14, math.pi, math.tau), [(-0.82, 0.45), (0.82, 0.45)], [(0.0, 0.45), (0.48, -0.32)], _circle_pts(0.0, 0.45, 0.42, 10, math.pi, math.tau)],
    "crosshair_target": [_circle_pts(0.0, 0.0, 0.65, 16), [(0.0, -0.88), (0.0, -0.32)], [(0.0, 0.32), (0.0, 0.88)], [(-0.88, 0.0), (-0.32, 0.0)], [(0.32, 0.0), (0.88, 0.0)]],

    # 2. Aviation & Space (10)
    "airliner": [[(0.0, -0.85), (0.14, -0.15), (0.86, 0.18), (0.14, 0.22), (0.10, 0.62), (0.42, 0.82), (-0.42, 0.82), (-0.10, 0.62), (-0.14, 0.22), (-0.86, 0.18), (-0.14, -0.15), (0.0, -0.85)]],
    "helicopter": [[(-0.82, -0.55), (0.82, -0.55)], [(0.0, -0.55), (0.0, -0.18)], _box_pts(-0.42, -0.18, 0.35, 0.35), [(0.35, 0.05), (0.85, 0.05), (0.85, -0.22)], [(-0.55, 0.62), (0.52, 0.62)]],
    "uav_drone": [[(-0.85, -0.22), (0.0, -0.05), (0.85, -0.22), (0.22, 0.20), (0.0, 0.78), (-0.22, 0.20), (-0.85, -0.22)], _circle_pts(0.0, 0.12, 0.16, 8)],
    "control_tower": [[(-0.55, -0.78), (0.55, -0.78), (0.38, -0.35), (-0.38, -0.35), (-0.55, -0.78)], [(-0.20, -0.35), (-0.28, 0.80), (0.28, 0.80), (0.20, -0.35)]],
    "runway_strip": [[(-0.35, -0.85), (-0.72, 0.85)], [(0.35, -0.85), (0.72, 0.85)], [(0.0, -0.72), (0.0, -0.36)], [(0.0, -0.12), (0.0, 0.25)], [(0.0, 0.48), (0.0, 0.82)]],
    "hangar_arch": [[(-0.82, 0.62), (-0.82, 0.0), (-0.55, -0.55), (0.0, -0.72), (0.55, -0.55), (0.82, 0.0), (0.82, 0.62), (-0.82, 0.62)], [(-0.42, 0.62), (-0.42, 0.08), (0.42, 0.08), (0.42, 0.62)]],
    "satellite_orbit": [_box_pts(-0.22, -0.22, 0.22, 0.22), _box_pts(-0.82, -0.18, -0.32, 0.18), _box_pts(0.32, -0.18, 0.82, 0.18), [(0.0, 0.22), (0.0, 0.65)]],
    "space_rocket": [[(0.0, -0.88), (0.28, -0.28), (0.22, 0.55), (-0.22, 0.55), (-0.28, -0.28), (0.0, -0.88)], [(-0.18, 0.55), (0.0, 0.88), (0.18, 0.55)]],
    "radar_sweep_arc": [_circle_pts(0.0, 0.35, 0.82, 12, math.pi + 0.3, math.tau - 0.3), _circle_pts(0.0, 0.35, 0.48, 10, math.pi + 0.3, math.tau - 0.3), [(0.0, 0.35), (0.55, -0.35)]],
    "parabolic_flight": [[(-0.85, 0.45), (-0.42, -0.38), (0.0, -0.62), (0.42, -0.38), (0.85, 0.45)], [(0.62, 0.25), (0.85, 0.45), (0.56, 0.52)]],

    # 3. Maritime & Ports (10)
    "cargo_ship": [[(-0.88, 0.18), (0.88, 0.18), (0.62, 0.65), (-0.70, 0.65), (-0.88, 0.18)], _box_pts(-0.55, -0.22, 0.32, 0.18), _box_pts(0.35, -0.45, 0.65, 0.18)],
    "container_crane": [[(-0.78, 0.72), (-0.52, -0.68), (0.0, -0.68), (0.18, 0.72)], [(-0.78, -0.42), (0.86, -0.42)], [(0.62, -0.42), (0.62, 0.22)], _box_pts(0.45, 0.22, 0.78, 0.45)],
    "lighthouse": [[(-0.32, 0.82), (-0.18, -0.52), (0.18, -0.52), (0.32, 0.82), (-0.32, 0.82)], _box_pts(-0.22, -0.78, 0.22, -0.52), [(0.35, -0.68), (0.82, -0.82)], [(0.35, -0.62), (0.82, -0.48)]],
    "anchor_port": [[(0.0, -0.78), (0.0, 0.75)], [(-0.42, -0.38), (0.42, -0.38)], _circle_pts(0.0, 0.15, 0.68, 12, 0.2, math.pi - 0.2)],
    "canal_lock": [[(-0.82, -0.55), (-0.25, -0.55), (-0.25, 0.55), (-0.82, 0.55)], [(0.82, -0.55), (0.25, -0.55), (0.25, 0.55), (0.82, 0.55)], [(0.0, -0.78), (0.0, 0.78)]],
    "strait_channel": [[(-0.85, -0.62), (-0.25, -0.15), (-0.25, 0.25), (-0.82, 0.68)], [(0.85, -0.62), (0.25, -0.15), (0.25, 0.25), (0.82, 0.68)], [(0.0, -0.72), (0.0, 0.72)]],
    "buoy_beacon": [[(-0.55, 0.62), (0.55, 0.62)], [(-0.28, 0.62), (-0.12, -0.45), (0.12, -0.45), (0.28, 0.62)], _circle_pts(0.0, -0.62, 0.16, 8)],
    "oil_tanker": [[(-0.85, 0.20), (0.75, 0.20), (0.88, 0.52), (-0.75, 0.52), (-0.85, 0.20)], [(-0.48, -0.12), (0.22, -0.12), (0.22, 0.20), (-0.48, 0.20)], [(0.45, -0.42), (0.68, -0.42), (0.68, 0.20)]],
    "patrol_boat": [[(-0.82, 0.35), (0.85, 0.35), (0.58, 0.68), (-0.72, 0.68), (-0.82, 0.35)], [(-0.25, 0.35), (0.0, -0.25), (0.35, 0.35)]],
    "sea_wave": [[(-0.85, 0.0), (-0.42, -0.35), (0.0, 0.0), (0.42, -0.35), (0.85, 0.0)], [(-0.85, 0.45), (-0.42, 0.12), (0.0, 0.45), (0.42, 0.12), (0.85, 0.45)]],

    # 4. Transport & Infrastructure (10)
    "suspension_bridge": [[(-0.88, 0.35), (0.88, 0.35)], [(-0.42, -0.68), (-0.42, 0.72)], [(0.42, -0.68), (0.42, 0.72)], [(-0.88, 0.35), (-0.42, -0.68), (0.0, 0.15), (0.42, -0.68), (0.88, 0.35)]],
    "highway_interchange": [[(-0.85, 0.0), (0.85, 0.0)], [(0.0, -0.85), (0.0, 0.85)], _circle_pts(0.0, 0.0, 0.42, 14)],
    "highspeed_rail": [[(-0.82, 0.35), (0.55, 0.35), (0.85, 0.05), (0.38, -0.38), (-0.82, -0.38), (-0.82, 0.35)], [(-0.82, 0.62), (0.85, 0.62)]],
    "tunnel_portal": [[(-0.78, 0.62), (-0.78, -0.22), (0.0, -0.72), (0.78, -0.22), (0.78, 0.62), (0.38, 0.62), (0.38, 0.0), (-0.38, 0.0), (-0.38, 0.62), (-0.78, 0.62)]],
    "toll_gate": [_box_pts(-0.78, -0.45, 0.78, 0.55), [(-0.35, 0.55), (-0.35, -0.12)], [(0.35, 0.55), (0.35, -0.12)]],
    "metro_station": [_circle_pts(0.0, 0.0, 0.76, 16), [(-0.42, 0.38), (-0.42, -0.38), (0.0, 0.05), (0.42, -0.38), (0.42, 0.38)]],
    "truck_freight": [_box_pts(-0.82, -0.42, 0.25, 0.42), [(0.25, -0.15), (0.72, -0.15), (0.82, 0.42), (0.25, 0.42)], _circle_pts(-0.45, 0.55, 0.16, 8), _circle_pts(0.55, 0.55, 0.16, 8)],
    "electric_train": [_box_pts(-0.48, -0.68, 0.48, 0.48), [(-0.28, -0.32), (0.28, -0.32), (0.28, 0.08), (-0.28, 0.08), (-0.28, -0.32)], [(-0.32, 0.48), (-0.65, 0.85)], [(0.32, 0.48), (0.65, 0.85)]],
    "border_gate": [[(-0.75, 0.72), (-0.75, -0.48), (0.75, -0.48), (0.75, 0.72)], [(-0.75, 0.12), (0.75, -0.12)]],
    "logistics_hub": [_ngon_pts(6, 0.78), [(-0.68, -0.38), (0.0, 0.0), (0.68, -0.38)], [(0.0, 0.0), (0.0, 0.78)]],

    # 5. Energy & Resources (10)
    "oil_barrel": [_box_pts(-0.45, -0.78, 0.45, 0.78), [(-0.45, -0.25), (0.45, -0.25)], [(-0.45, 0.25), (0.45, 0.25)]],
    "offshore_rig": [[(-0.72, 0.25), (0.72, 0.25)], [(-0.48, 0.25), (-0.48, 0.82)], [(0.48, 0.25), (0.48, 0.82)], [(-0.22, 0.25), (0.0, -0.78), (0.22, 0.25)]],
    "refinery_stack": [[(-0.78, 0.75), (-0.78, -0.18), (-0.22, 0.18), (-0.22, -0.25), (0.35, 0.18), (0.35, -0.68), (0.75, -0.68), (0.75, 0.75), (-0.78, 0.75)]],
    "wind_turbine": [[(0.0, -0.15), (0.0, 0.85)], [(0.0, -0.15), (0.0, -0.82)], [(0.0, -0.15), (0.62, 0.35)], [(0.0, -0.15), (-0.62, 0.35)]],
    "solar_panel": [[(-0.82, 0.28), (-0.52, -0.58), (0.82, -0.58), (0.52, 0.28), (-0.82, 0.28)], [(-0.12, -0.58), (-0.42, 0.28)], [(0.25, -0.58), (-0.05, 0.28)], [(0.0, 0.28), (0.0, 0.78)]],
    "hydro_dam": [[(-0.85, -0.45), (-0.38, -0.45), (-0.22, 0.65), (0.85, 0.65)], [(0.15, -0.18), (0.68, 0.45)], [(0.35, -0.42), (0.82, 0.25)]],
    "nuclear_tower": [[(-0.55, 0.78), (-0.35, -0.52), (0.35, -0.52), (0.55, 0.78), (-0.55, 0.78)], [(-0.25, -0.78), (0.0, -0.65), (0.25, -0.78)]],
    "power_pylon": [[(-0.42, 0.82), (0.0, -0.82), (0.42, 0.82)], [(-0.65, -0.32), (0.65, -0.32)], [(-0.52, 0.18), (0.52, 0.18)]],
    "pipeline_valve": [[(-0.85, 0.25), (0.85, 0.25)], [(0.0, 0.25), (0.0, -0.48)], [(-0.48, -0.48), (0.48, -0.48)]],
    "geothermal_vent": [[(-0.78, 0.72), (-0.38, -0.05), (0.38, -0.05), (0.78, 0.72), (-0.78, 0.72)], [(-0.18, -0.25), (-0.28, -0.62), (-0.10, -0.82)], [(0.18, -0.25), (0.28, -0.62), (0.10, -0.82)]],

    # 6. Geography & Climate (10)
    "mountain_peak": [[(-0.85, 0.68), (-0.28, -0.62), (0.15, 0.18), (0.42, -0.28), (0.85, 0.68), (-0.85, 0.68)]],
    "volcano_cone": [[(-0.82, 0.72), (-0.32, -0.22), (0.32, -0.22), (0.82, 0.72), (-0.82, 0.72)], [(-0.22, -0.42), (0.0, -0.82), (0.22, -0.42)]],
    "river_delta": [[(-0.55, -0.82), (-0.15, -0.18), (0.0, 0.78)], [(-0.15, -0.18), (0.42, 0.25), (0.78, 0.78)], [(-0.15, -0.18), (-0.52, 0.42), (-0.78, 0.78)]],
    "island_atoll": [[(-0.85, 0.45), (-0.42, 0.15), (0.18, 0.05), (0.78, 0.35), (0.85, 0.62), (-0.85, 0.62)], [(0.0, 0.08), (0.0, -0.52)], [(-0.35, -0.32), (0.0, -0.52), (0.35, -0.32)]],
    "glacier_ice": [[(-0.78, 0.38), (-0.52, -0.65), (-0.08, -0.22), (0.35, -0.78), (0.78, 0.38), (0.35, 0.78), (-0.38, 0.78), (-0.78, 0.38)]],
    "desert_dune": [[(-0.85, 0.55), (-0.28, -0.32), (0.25, 0.28), (0.85, 0.55)], [(-0.10, -0.10), (0.38, -0.48), (0.82, 0.25)]],
    "storm_lightning": [[(0.22, -0.85), (-0.35, 0.05), (0.12, 0.05), (-0.25, 0.85)]],
    "rain_cloud": [[(-0.62, 0.18), (-0.75, -0.18), (-0.42, -0.45), (0.05, -0.52), (0.42, -0.35), (0.72, -0.05), (0.62, 0.18), (-0.62, 0.18)], [(-0.32, 0.35), (-0.45, 0.75)], [(0.05, 0.35), (-0.08, 0.75)], [(0.42, 0.35), (0.29, 0.75)]],
    "wind_cyclone": [_circle_pts(0.0, 0.0, 0.75, 14, 0.0, math.pi * 1.4), _circle_pts(0.0, 0.0, 0.42, 12, math.pi * 0.5, math.pi * 2.0)],
    "seismic_fault": [[(-0.85, 0.0), (-0.45, 0.0), (-0.25, -0.62), (0.0, 0.65), (0.25, -0.38), (0.45, 0.0), (0.85, 0.0)]],

    # 7. Economy & Trade (10)
    "bar_chart_up": [[-0.82, 0.78], _box_pts(-0.68, 0.18, -0.32, 0.75), _box_pts(-0.18, -0.18, 0.18, 0.75), _box_pts(0.32, -0.65, 0.68, 0.75)][1:] + [[(-0.82, 0.75), (0.82, 0.75)]],
    "trend_line_up": [[(-0.82, 0.62), (-0.25, 0.18), (0.15, 0.32), (0.78, -0.58)], [(0.48, -0.62), (0.78, -0.58), (0.72, -0.25)]],
    "trend_line_down": [[(-0.82, -0.58), (-0.25, -0.12), (0.15, -0.28), (0.78, 0.62)], [(0.48, 0.62), (0.78, 0.62), (0.72, 0.28)]],
    "bank_vault": [[(-0.82, -0.28), (0.0, -0.78), (0.82, -0.28), (-0.82, -0.28)], [(-0.55, -0.28), (-0.55, 0.58)], [(0.0, -0.28), (0.0, 0.58)], [(0.55, -0.28), (0.55, 0.58)], [(-0.82, 0.62), (0.82, 0.62)]],
    "coin_stack": [_circle_pts(0.0, -0.45, 0.48, 12), [(-0.48, -0.12), (0.48, -0.12)], [(-0.48, 0.22), (0.48, 0.22)], [(-0.48, 0.58), (0.48, 0.58)]],
    "money_bag": [[(-0.28, -0.72), (0.28, -0.72), (0.18, -0.35), (0.62, 0.18), (0.45, 0.75), (-0.45, 0.75), (-0.62, 0.18), (-0.18, -0.35), (-0.28, -0.72)]],
    "factory_plant": [[(-0.82, 0.72), (-0.82, -0.22), (-0.22, 0.18), (-0.22, -0.28), (0.38, 0.18), (0.38, -0.68), (0.78, -0.68), (0.78, 0.72), (-0.82, 0.72)]],
    "warehouse_box": [_box_pts(-0.68, -0.58, 0.68, 0.68), [(-0.68, -0.15), (0.68, -0.15)], [(-0.18, -0.58), (-0.18, -0.15), (0.18, -0.15), (0.18, -0.58)]],
    "supply_chain": [_circle_pts(-0.52, -0.28, 0.28, 10), _circle_pts(0.52, -0.28, 0.28, 10), _circle_pts(0.0, 0.48, 0.28, 10), [(-0.25, -0.28), (0.25, -0.28)]],
    "globe_trade": [_circle_pts(0.0, 0.0, 0.78, 16), [(-0.78, 0.0), (0.78, 0.0)], [(0.0, -0.78), (0.0, 0.78)], [(-0.55, -0.55), (0.55, 0.55)]],

    # 8. Urban & Real Estate (10)
    "skyline_city": [[(-0.82, 0.72), (-0.82, -0.08), (-0.42, -0.08), (-0.42, 0.72)], [(-0.32, 0.72), (-0.32, -0.75), (0.22, -0.75), (0.22, 0.72)], [(0.32, 0.72), (0.32, -0.28), (0.82, -0.28), (0.82, 0.72)]],
    "skyscraper": [[(-0.42, 0.80), (-0.32, -0.62), (0.0, -0.85), (0.32, -0.62), (0.42, 0.80), (-0.42, 0.80)], [(0.0, -0.62), (0.0, 0.80)]],
    "villa_house": [[(-0.78, -0.05), (0.0, -0.75), (0.78, -0.05)], _box_pts(-0.58, -0.05, 0.58, 0.72), _box_pts(-0.18, 0.25, 0.18, 0.72)],
    "apartment_block": [_box_pts(-0.55, -0.72, 0.55, 0.75), [(-0.32, -0.35), (0.32, -0.35)], [(-0.32, 0.05), (0.32, 0.05)], [(-0.32, 0.42), (0.32, 0.42)]],
    "land_parcel": [[(-0.75, -0.45), (0.35, -0.72), (0.78, 0.22), (-0.42, 0.72), (-0.75, -0.45)], [(-0.75, -0.45), (0.78, 0.22)]],
    "crane_tower": [[(-0.35, 0.82), (-0.35, -0.72)], [(-0.68, -0.52), (0.78, -0.52)], [(0.52, -0.52), (0.52, 0.05)], [(-0.55, 0.82), (0.0, 0.82)]],
    "park_tree": [_circle_pts(0.0, -0.28, 0.48, 12), [(0.0, 0.20), (0.0, 0.82)], [(-0.35, 0.82), (0.35, 0.82)]],
    "hospital_cross": [_box_pts(-0.68, -0.68, 0.68, 0.68), [(-0.38, 0.0), (0.38, 0.0)], [(0.0, -0.38), (0.0, 0.38)]],
    "stadium_bowl": [[(-0.85, -0.15), (-0.65, 0.55), (0.65, 0.55), (0.85, -0.15), (0.45, -0.45), (-0.45, -0.45), (-0.85, -0.15)], [(-0.52, 0.0), (0.52, 0.0)]],
    "university_dome": [_circle_pts(0.0, -0.15, 0.52, 10, math.pi, math.tau), _box_pts(-0.68, -0.15, 0.68, 0.68), [(0.0, -0.68), (0.0, -0.88)]],

    # 9. Cartography & Data (10)
    "compass_rose": [_circle_pts(0.0, 0.0, 0.78, 16), [(0.0, -0.68), (0.22, 0.0), (0.0, 0.68), (-0.22, 0.0), (0.0, -0.68)]],
    "map_pin_drop": [[(0.0, 0.82), (-0.52, -0.12), (-0.42, -0.62), (0.0, -0.82), (0.42, -0.62), (0.52, -0.12), (0.0, 0.82)], _circle_pts(0.0, -0.25, 0.22, 10)],
    "gps_signal": [_circle_pts(0.0, 0.25, 0.20, 10), _circle_pts(0.0, 0.25, 0.52, 12, -2.4, -0.7), _circle_pts(0.0, 0.25, 0.82, 14, -2.4, -0.7)],
    "globe_grid": [_circle_pts(0.0, 0.0, 0.78, 16), [(-0.78, 0.0), (0.78, 0.0)], [(0.0, -0.78), (0.0, 0.78)], [(-0.62, -0.42), (0.62, -0.42)], [(-0.62, 0.42), (0.62, 0.42)]],
    "magnifier_scan": [_circle_pts(-0.18, -0.18, 0.52, 14), [(0.18, 0.18), (0.78, 0.78)]],
    "clock_timeline": [_circle_pts(0.0, 0.0, 0.78, 16), [(0.0, -0.52), (0.0, 0.0), (0.42, 0.25)]],
    "lock_classified": [_box_pts(-0.58, -0.12, 0.58, 0.75), _circle_pts(0.0, -0.12, 0.38, 10, math.pi, math.tau)],
    "key_access": [_circle_pts(-0.42, 0.0, 0.35, 12), [(-0.07, 0.0), (0.82, 0.0)], [(0.52, 0.0), (0.52, 0.28)], [(0.75, 0.0), (0.75, 0.28)]],
    "document_dossier": [[(-0.58, -0.82), (0.28, -0.82), (0.58, -0.48), (0.58, 0.82), (-0.58, 0.82), (-0.58, -0.82)], [(-0.32, -0.12), (0.32, -0.12)], [(-0.32, 0.25), (0.32, 0.25)]],
    "megaphone_alert": [[(-0.75, -0.18), (-0.75, 0.22), (0.58, 0.65), (0.58, -0.62), (-0.75, -0.18)], [(-0.32, 0.38), (-0.32, 0.75)]],

    # 10. Hazards & Signals (10)
    "warning_triangle": [[(0.0, -0.80), (0.82, 0.70), (-0.82, 0.70), (0.0, -0.80)], [(0.0, -0.25), (0.0, 0.22)], [(0.0, 0.42), (0.0, 0.52)]],
    "radiation_hazard": [_circle_pts(0.0, 0.0, 0.78, 16), [(0.0, 0.0), (-0.42, -0.62)], [(0.0, 0.0), (0.42, -0.62)], [(0.0, 0.0), (0.0, 0.72)]],
    "bio_containment": [_ngon_pts(6, 0.76), _circle_pts(0.0, 0.0, 0.36, 12), [(-0.36, 0.0), (0.36, 0.0)], [(0.0, -0.36), (0.0, 0.36)]],
    "fire_blaze": [[(0.0, -0.85), (0.55, -0.15), (0.48, 0.55), (0.0, 0.82), (-0.48, 0.55), (-0.55, -0.15), (0.0, -0.85)], [(0.0, 0.0), (0.22, 0.45), (0.0, 0.65), (-0.22, 0.45), (0.0, 0.0)]],
    "explosion_burst": [[(0.0, -0.85), (0.22, -0.28), (0.82, -0.45), (0.38, 0.05), (0.78, 0.58), (0.15, 0.32), (0.0, 0.85), (-0.25, 0.32), (-0.78, 0.58), (-0.38, 0.05), (-0.82, -0.45), (-0.22, -0.28), (0.0, -0.85)]],
    "flood_level": [[(-0.82, 0.0), (-0.40, -0.25), (0.0, 0.0), (0.40, -0.25), (0.82, 0.0)], [(-0.82, 0.45), (0.82, 0.45)], [(0.0, -0.82), (0.0, -0.22)]],
    "drought_crack": [[(-0.78, -0.58), (-0.22, -0.12), (-0.42, 0.62)], [(-0.22, -0.12), (0.35, 0.18), (0.78, -0.42)], [(0.35, 0.18), (0.48, 0.78)]],
    "blocked_barrier": [_circle_pts(0.0, 0.0, 0.76, 16), [(-0.55, -0.55), (0.55, 0.55)]],
    "siren_beacon": [[(-0.45, 0.42), (-0.35, -0.48), (0.35, -0.48), (0.45, 0.42), (-0.45, 0.42)], [(-0.62, 0.42), (0.62, 0.42)], [(-0.72, -0.55), (-0.52, -0.35)], [(0.72, -0.55), (0.52, -0.35)]],
    "shield_check": [[(0.0, -0.82), (0.72, -0.45), (0.62, 0.25), (0.0, 0.85), (-0.62, 0.25), (-0.72, -0.45), (0.0, -0.82)], [(-0.35, 0.02), (-0.08, 0.32), (0.42, -0.28)]],
}

STROKE_ICON_ALIASES: dict[str, str] = {
    "bolt": "storm_lightning",
    "ship": "cargo_ship",
    "plane": "airliner",
    "oil": "oil_barrel",
    "warning": "warning_triangle",
    "factory": "factory_plant",
    "globe": "globe_grid",
    "radar": "radar_dish",
    "bunker": "bunker_fort",
    "ham_ngam": "bunker_fort",
    "may_bay": "airliner",
    "tau": "cargo_ship",
    "ten_lua": "missile_rocket",
    "thuy_dien": "hydro_dam",
    "san_bay": "runway_strip",
    "cau": "suspension_bridge",
    "dia_nhiet": "geothermal_vent",
}


def list_stroke_icons_100() -> list[str]:
    return sorted(STROKE_ICON_CATALOG_100.keys())


def resolve_stroke_icon(icon_id: str) -> tuple[str, list[list[tuple[float, float]]]]:
    key = str(icon_id or "shield").strip().casefold().replace("-", "_").replace(" ", "_")
    key = STROKE_ICON_ALIASES.get(key, key)
    if key not in STROKE_ICON_CATALOG_100:
        key = "shield"
    return key, STROKE_ICON_CATALOG_100[key]


def render_stroke_draw_icon_100(
    canvas: Image.Image,
    size: tuple[int, int],
    icon_cfg: dict[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Render any of 100 multi-subpath vector stroke-draw icons with outer glow + live drawing spark."""
    if not isinstance(icon_cfg, dict) or "lon" not in icon_cfg or "lat" not in icon_cfg:
        return
    lon, lat = float(icon_cfg["lon"]), float(icon_cfg["lat"])
    if visible_fn is not None and not visible_fn(lon, lat):
        return
    u = smoothstep((t_shot - float(icon_cfg.get("delay", 0.05))) / max(0.15, float(icon_cfg.get("duration", 0.45))))
    if u <= 0.02:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    sx, sy = project_fn(lon, lat)
    if not (-140.0 <= sx <= w + 140.0 and -140.0 <= sy <= h + 140.0):
        return
    r = max(14.0, w * float(icon_cfg.get("size_ratio", 0.042)))
    icon_name = str(icon_cfg.get("icon") or "shield")
    col = resolve_color(icon_cfg.get("color"), (250, 204, 21))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    cloned_svg = resolve_cloned_icon_svg(icon_name)
    if cloned_svg is not None:
        ic_px = max(32, round(r * 2.15))
        spr_im = rasterize_mapeffect_svg(
            cloned_svg,
            ic_px,
            tint_rgb=col if icon_cfg.get("color") else None,
            draw_progress=u,
        )
        px = round(sx - spr_im.width * 0.5)
        py = round(sy - spr_im.height * 0.5)
        if px < w and py < h and px + spr_im.width > 0 and py + spr_im.height > 0:
            tmp_ic = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            tmp_ic.paste(spr_im, (px, py))
            layer.alpha_composite(tmp_ic)
    else:
        _, strokes = resolve_stroke_icon(icon_name)
        total_segs = sum(max(1, len(sp) - 1) for sp in strokes)
        budget = u * total_segs
        pen_tip: tuple[float, float] | None = None
        rem = budget
        for sp in strokes:
            if rem <= 0.0:
                break
            pts = [(sx + px * r, sy + py * r) for px, py in sp]
            segs = max(1, len(pts) - 1)
            sub_prog = min(float(segs), rem)
            whole = int(sub_prog)
            drawn = pts[: min(len(pts), whole + 1)]
            if whole < segs:
                frac = sub_prog - whole
                a_p, b_p = pts[whole], pts[whole + 1]
                tip_pt = (a_p[0] + (b_p[0] - a_p[0]) * frac, a_p[1] + (b_p[1] - a_p[1]) * frac)
                drawn.append(tip_pt)
                pen_tip = tip_pt
            elif drawn:
                pen_tip = drawn[-1]
            if len(drawn) >= 2:
                drw.line(drawn, fill=(col[0], col[1], col[2], 90), width=max(6, round(w * 0.011)), joint="curve")
                drw.line(drawn, fill=(col[0], col[1], col[2], 245), width=max(2, round(w * 0.004)), joint="curve")
            rem -= segs

        if pen_tip is not None and 0.04 < u < 0.96:
            drw.ellipse((pen_tip[0] - 4, pen_tip[1] - 4, pen_tip[0] + 4, pen_tip[1] + 4), fill=(255, 255, 255, 240))

    label = normalize_render_glyphs(str(icon_cfg.get("label") or "").strip())
    if label and u > 0.25:
        fnt = get_font(max(11, round(w * 0.018)), "extrabold")
        tb = drw.textbbox((0, 0), label, font=fnt)
        bw = (tb[2] - tb[0]) + 14
        bh = (tb[3] - tb[1]) + 8
        bx = max(safe_l + 4, min(safe_r - bw - 4, round(sx - bw * 0.5)))
        by = max(safe_t + 4, min(safe_b - bh - 4, round(sy + r + 6)))
        a_l = round(235 * smoothstep((u - 0.25) / 0.25))
        drw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6, fill=(10, 18, 30, round(a_l * 0.88)), outline=(col[0], col[1], col[2], a_l), width=2)
        drw.text((bx + 7 - tb[0], by + 4 - tb[1]), label, font=fnt, fill=(248, 250, 252, a_l))

    canvas.alpha_composite(layer)
