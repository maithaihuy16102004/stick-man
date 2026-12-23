"""36 Non-Human Moving Objects & 3D Models (.glb/.obj + Sprites + Sun Shadow + Heading Alignment + Hard Human Block)."""
from __future__ import annotations

import collections
import io
import json
import math
import re
import struct
import threading
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

SUPPORTED_3D_EXTENSIONS: tuple[str, ...] = (".glb", ".fbx", ".obj")

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..map_tiles_and_osm import _load_blocky_sprite_sheet
from ..tokens import ROOT, clamp01, clip_to_safe_rect, resolve_color, safe_rect, smoothstep, get_font
from engine.entity_3d.visual_context import resolve_entity_scale, bank_for_turn, entity_context_errors, geo_at_screen_progress

LOCAL_MAPEFFECT_MODELS_DIR = ROOT / "assets" / "mapeffect" / "models"
LOCAL_MAPEFFECT_SPRITES_DIR = ROOT / "assets" / "mapeffect" / "sprites"
LOCAL_MAPEFFECT_OBJECTS_DIR = ROOT / "assets" / "mapeffect" / "objects"
REPO_3D_MODELS_DIR = ROOT / "assets" / "3d" / "models"
SUN_SHADOW_AZIMUTH_DEG = math.degrees(math.atan2(.68, -.42))

BLOCKED_HUMAN_ASSET_RE = re.compile(
    r"(?:^|[_\-/.\s])("
    r"con[_\s-]*nguoi|nguoi|stickman|stick[_\s-]*man|human|humans|"
    r"person|people|pedestrian|character|characters|vebay[_\s-]*char|"
    r"soldier|soldiers|infantry[_\s-]*man|worker|workers|presenter|presenters|"
    r"avatar|man|woman|boy|girl"
    r")(?:$|[_\-/.\s])",
    re.IGNORECASE,
)

_16DIR_NOSE_ZERO_DEG: dict[str, float] = {
    "may-bay-phan-luc_16dir.png": 180.0,
    "tau-cho-hang_16dir.png": 180.0,
    "xe-buyt_16dir.png": 180.0,
    "o-to-con_16dir.png": 90.0,
    "mo-hinh-tau-cao-toc_16dir.png": 90.0,
    "xe-container_16dir.png": 90.0,
    "may-xuc_16dir.png": 90.0,
    "vebay_mil_battle_tank_16dir.png": 270.0,
}

# Complete 36 Non-Human 3D Catalog backed by real cloned MapEffect GLB Blender sprites & 16-dir military sheets
MOVING_3D_CATALOG: dict[str, dict[str, Any]] = {
    # 19 Vehicles & Military Equipment
    "xe_con": {"group": "vehicle_military", "mapeffect_sprite": "o-to-con_16dir.png", "sprite": "vebay_veh_car_blocky", "sheet_type": "16dir", "alt": 0.0},
    "xe_khach": {"group": "vehicle_military", "mapeffect_sprite": "xe-buyt_16dir.png", "sprite": "vebay_veh_heavy_truck", "sheet_type": "16dir", "alt": 0.0},
    "xe_may": {"group": "vehicle_military", "sprite": "", "sheet_type": "proc_moto", "alt": 0.0},
    "xe_tang": {"group": "vehicle_military", "sprite": "vebay_mil_battle_tank", "sheet_type": "16dir", "alt": 0.0},
    "may_xuc": {"group": "vehicle_military", "mapeffect_sprite": "may-xuc_16dir.png", "sprite": "", "sheet_type": "16dir", "alt": 0.0},
    "tau_cao_toc": {"group": "vehicle_military", "sprite": "", "sheet_type": "proc_speedboat", "glb": "vebay_cruise_speedboat", "alt": 0.0},
    "tau_hoa": {"group": "vehicle_military", "mapeffect_sprite": "mo-hinh-tau-cao-toc_16dir.png", "sprite": "vebay_veh_highspeed_train", "sheet_type": "16dir", "alt": 0.0},
    "tau_container": {"group": "vehicle_military", "mapeffect_sprite": "tau-cho-hang_16dir.png", "sprite": "vebay_veh_container_ship", "sheet_type": "16dir", "alt": 0.0},
    "tau_topdown": {"group": "vehicle_military", "sprite": "vebay_veh_oil_tanker", "sheet_type": "16dir", "alt": 0.0},
    "du_thuyen": {"group": "vehicle_military", "mapeffect_sprite": "ben-du-thuyen_4view.png", "sprite": "", "sheet_type": "4view", "glb": "vebay_cruise_speedboat", "alt": 0.0},
    "may_bay": {"group": "vehicle_military", "mapeffect_sprite": "may-bay-phan-luc_16dir.png", "sprite": "vebay_veh_passenger_airliner", "sheet_type": "16dir", "alt": 0.65},
    "tiem_kich_f15": {"group": "vehicle_military", "sprite": "vebay_mil_fighter_jet", "sheet_type": "16dir", "alt": 0.7},
    "tiem_kich_su30": {"group": "vehicle_military", "sprite": "vebay_mil_fighter_jet", "sheet_type": "16dir", "tint": (56, 189, 248), "alt": 0.7},
    "van_tai_da_phuong_thuc": {"group": "vehicle_military", "mapeffect_sprite": "xe-container_16dir.png", "sprite": "vebay_veh_heavy_truck", "sheet_type": "16dir", "alt": 0.0},
    "ten_lua": {"group": "vehicle_military", "sprite": "vebay_mil_cruise_missile", "sheet_type": "16dir", "alt": 0.8},
    "tau_con_thoi": {"group": "vehicle_military", "sprite": "vebay_space_launch_rocket", "sheet_type": "16dir", "alt": 0.9},
    "uav": {"group": "vehicle_military", "sprite": "", "sheet_type": "proc_uav", "alt": 0.65},
    "tau_ngam": {"group": "vehicle_military", "sprite": "", "sheet_type": "proc_naval_sub", "alt": 0.0},
    "radar_quet": {"group": "vehicle_military", "sprite": "vebay_fx_hud_ring", "sheet_type": "4view", "alt": 0.0},
    # 17 Infrastructure, Oil/Gas, Geography, Economy, Hazard
    "nha_hien_dai": {"group": "infra_geo_hazard", "mapeffect_sprite": "nha-1-tret-1-lau-chi-nha_4view.png", "sprite": "vebay_infra_brick_townhouses", "sheet_type": "4view", "alt": 0.0},
    "cum_cao_oc": {"group": "infra_geo_hazard", "mapeffect_sprite": "thap-van-phong-sieu-cao_4view.png", "sprite": "vebay_infra_apartment_tower", "sheet_type": "4view", "alt": 0.0},
    "skyline_phac_thao": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_skyline", "alt": 0.0},
    "nha_may_loc_dau": {"group": "infra_geo_hazard", "sprite": "vebay_infra_factory", "sheet_type": "4view", "alt": 0.0},
    "gian_bom_dau": {"group": "infra_geo_hazard", "sprite": "vebay_infra_drill_rig", "sheet_type": "4view", "alt": 0.0},
    "thung_dau": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_oil_barrel", "alt": 0.0},
    "day_nui_tuyet": {"group": "infra_geo_hazard", "mapeffect_object": "snowmountain.png", "sprite": "vebay_env_iceberg", "sheet_type": "4view", "alt": 0.0, "physical_span_m": 1800.0, "dimensions_source": "mapeffect_catalog"},
    "nui_lua": {"group": "infra_geo_hazard", "sprite": "vebay_env_volcano_mountain", "sheet_type": "4view", "alt": 0.0, "physical_span_m": 2200.0, "dimensions_source": "mapeffect_catalog"},
    "la_ban": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_compass", "alt": 0.0, "physical_span_m": 40.0, "dimensions_source": "mapeffect_catalog"},
    "dong_ho_cat": {"group": "infra_geo_hazard", "mapeffect_object": "hourglass.png", "sprite": "", "sheet_type": "proc_compass", "alt": 0.0, "physical_span_m": 60.0, "dimensions_source": "mapeffect_catalog"},
    "bao_tien": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_money_bag", "alt": 0.0, "physical_span_m": 30.0, "dimensions_source": "mapeffect_catalog"},
    "bieu_do_cot": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_bar_3d", "alt": 0.0, "physical_span_m": 45.0, "dimensions_source": "mapeffect_catalog"},
    "mui_ten_tang_giam": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_trend_arrow", "alt": 0.0, "physical_span_m": 45.0, "dimensions_source": "mapeffect_catalog"},
    "may_giong_set": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_storm_cloud", "alt": 0.5, "physical_span_m": 420.0, "dimensions_source": "mapeffect_catalog"},
    "ngon_lua": {"group": "infra_geo_hazard", "mapeffect_object": "flame.png", "sprite": "vebay_fx_explosion_fireball", "sheet_type": "4view", "alt": 0.1, "physical_span_m": 30.0, "dimensions_source": "mapeffect_catalog"},
    "bien_canh_bao": {"group": "infra_geo_hazard", "mapeffect_object": "warning.png", "sprite": "", "sheet_type": "proc_warning_sign", "alt": 0.0, "physical_span_m": 35.0, "dimensions_source": "mapeffect_catalog"},
    "pho_do_nat": {"group": "infra_geo_hazard", "mapeffect_object": "ruins.png", "sprite": "", "sheet_type": "proc_ruins", "alt": 0.0, "physical_span_m": 85.0, "dimensions_source": "mapeffect_catalog"},
    "vet_nut": {"group": "infra_geo_hazard", "mapeffect_object": "crackwall.png", "sprite": "", "sheet_type": "proc_crack", "alt": 0.0, "physical_span_m": 90.0, "dimensions_source": "mapeffect_catalog"},
}

_MOVING_3D_SLUG_ALIASES: dict[str, dict[str, Any]] = {
    "o-to-con": {"group": "vehicle_military", "mapeffect_sprite": "o-to-con_16dir.png", "sprite": "vebay_veh_car_blocky", "sheet_type": "16dir", "alt": 0.0},
    "xe-buyt": {"group": "vehicle_military", "mapeffect_sprite": "xe-buyt_16dir.png", "sprite": "vebay_veh_heavy_truck", "sheet_type": "16dir", "alt": 0.0},
    "may-xuc": {"group": "vehicle_military", "mapeffect_sprite": "may-xuc_16dir.png", "sprite": "", "sheet_type": "16dir", "alt": 0.0},
    "mo-hinh-tau-cao-toc": {"group": "vehicle_military", "mapeffect_sprite": "mo-hinh-tau-cao-toc_16dir.png", "sprite": "vebay_veh_highspeed_train", "sheet_type": "16dir", "alt": 0.0},
    "tau-cho-hang": {"group": "vehicle_military", "mapeffect_sprite": "tau-cho-hang_16dir.png", "sprite": "vebay_veh_container_ship", "sheet_type": "16dir", "alt": 0.0},
    "may-bay-phan-luc": {"group": "vehicle_military", "mapeffect_sprite": "may-bay-phan-luc_16dir.png", "sprite": "vebay_veh_passenger_airliner", "sheet_type": "16dir", "alt": 0.7},
    "xe-container": {"group": "vehicle_military", "mapeffect_sprite": "xe-container_16dir.png", "sprite": "vebay_veh_heavy_truck", "sheet_type": "16dir", "alt": 0.0},
    "nha-ga-san-bay": {"group": "infra_geo_hazard", "mapeffect_sprite": "nha-ga-san-bay_4view.png", "sheet_type": "4view", "alt": 0.0},
    "benh-vien": {"group": "infra_geo_hazard", "mapeffect_sprite": "benh-vien_4view.png", "sprite": "vebay_infra_hospital", "sheet_type": "4view", "alt": 0.0},
    "hang-rao-bien-gioi": {"group": "vehicle_military", "mapeffect_sprite": "hang-rao-bien-gioi_4view.png", "sheet_type": "4view", "alt": 0.0},
    "cau-day-vang": {"group": "infra_geo_hazard", "mapeffect_sprite": "cau-day-vang_4view.png", "sheet_type": "4view", "alt": 0.0},
    "dai-bac": {"group": "vehicle_military", "mapeffect_sprite": "dai-bac_4view.png", "sheet_type": "4view", "alt": 0.0},
    "tank": {"group": "vehicle_military", "sprite": "vebay_mil_battle_tank", "sheet_type": "16dir", "alt": 0.0},
    "xe-tang": {"group": "vehicle_military", "sprite": "vebay_mil_battle_tank", "sheet_type": "16dir", "alt": 0.0},
    "crackwall": {"group": "infra_geo_hazard", "mapeffect_object": "crackwall.png", "sheet_type": "proc_crack", "alt": 0.0, "physical_span_m": 90.0, "dimensions_source": "mapeffect_catalog"},
    "crackwhite": {"group": "infra_geo_hazard", "mapeffect_object": "crackwhite.png", "sheet_type": "proc_crack", "alt": 0.0, "physical_span_m": 90.0, "dimensions_source": "mapeffect_catalog"},
    "ruins": {"group": "infra_geo_hazard", "mapeffect_object": "ruins.png", "sheet_type": "proc_ruins", "alt": 0.0, "physical_span_m": 85.0, "dimensions_source": "mapeffect_catalog"},
    "warning": {"group": "infra_geo_hazard", "mapeffect_object": "warning.png", "sheet_type": "proc_warning_sign", "alt": 0.0, "physical_span_m": 35.0, "dimensions_source": "mapeffect_catalog"},
    "flame": {"group": "infra_geo_hazard", "mapeffect_object": "flame.png", "sprite": "vebay_fx_explosion_fireball", "sheet_type": "4view", "alt": 0.1, "physical_span_m": 30.0, "dimensions_source": "mapeffect_catalog"},
    "snowmountain": {"group": "infra_geo_hazard", "mapeffect_object": "snowmountain.png", "sheet_type": "4view", "alt": 0.0, "physical_span_m": 1800.0, "dimensions_source": "mapeffect_catalog"},
    "hourglass": {"group": "infra_geo_hazard", "mapeffect_object": "hourglass.png", "sheet_type": "proc_compass", "alt": 0.0, "physical_span_m": 60.0, "dimensions_source": "mapeffect_catalog"},
}


@lru_cache(maxsize=1)
def _load_registry_dimensions() -> dict[str, tuple[float, str]]:
    """Load verified physical longest-ground-span (m) and source_url from assets/3d/registry.json."""
    reg_path = ROOT / "assets" / "3d" / "registry.json"
    if not reg_path.is_file():
        return {}
    try:
        data = json.loads(reg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, tuple[float, str]] = {}
    for entry in (data.get("assets") or []):
        if not isinstance(entry, dict):
            continue
        aid = str(entry.get("asset_id") or "").strip().lower()
        dims = entry.get("dimensions_meters") or {}
        src = str(entry.get("source_url") or "").strip()
        if not aid or not src or not isinstance(dims, dict):
            continue
        length_m = float(dims.get("length") or 0.0)
        width_m = float(dims.get("width") or 0.0)
        span_m = max(length_m, width_m)
        if span_m > 0.0:
            out[aid] = (span_m, src)
    return out


@lru_cache(maxsize=64)
def _mapeffect_glb_ground_span_m(stem: str) -> tuple[float, str] | None:
    """Measure true glTF horizontal ground footprint (meters) for metric MapEffect .glb assets."""
    clean = str(stem or "").strip().lower()
    if not clean:
        return None
    gpath = LOCAL_MAPEFFECT_MODELS_DIR / f"{clean}.glb"
    if not gpath.is_file():
        return None
    res = _parse_glb_mesh(gpath)
    if res is None or len(res[0]) == 0:
        return None
    verts = res[0]
    ext = verts.max(axis=0) - verts.min(axis=0)
    span_m = float(max(ext[0], ext[2]))
    if not math.isfinite(span_m) or span_m < 2.2:
        # Unit-normalized MapEffect meshes (e.g. ~1.90) fall back to registry dimensions.
        return None
    return (round(span_m, 2), f"local://assets/mapeffect/models/{clean}.glb")


def _lookup_3d_spec(asset_id: str) -> dict[str, Any] | None:
    k = str(asset_id or "").strip().lower()
    if is_blocked_human_asset(k):
        return None
    raw_spec = MOVING_3D_CATALOG.get(k) or _MOVING_3D_SLUG_ALIASES.get(k)
    if raw_spec is None:
        if k and (LOCAL_MAPEFFECT_MODELS_DIR / f"{k}.glb").is_file():
            spec = {"group": "infra_geo_hazard", "glb": k, "sheet_type": "4view", "alt": 0.0}
            if (LOCAL_MAPEFFECT_SPRITES_DIR / f"{k}_4view.png").is_file():
                spec["mapeffect_sprite"] = f"{k}_4view.png"
        else:
            return None
    else:
        spec = dict(raw_spec)
    # Prioritize cloned MapEffect .glb models first; fall back to vebay_*.glb only when MapEffect lacks that class.
    if k in {"may_bay", "may-bay-phan-luc"}:
        me_jet = (LOCAL_MAPEFFECT_MODELS_DIR / "may-bay-phan-luc.glb").is_file()
        spec.update(
            glb="may-bay-phan-luc" if me_jet else "vebay_passenger_twinjet_widebody",
            aircraft_class="civilian",
        )
    elif k in {"tiem_kich_f15", "tiem_kich_su30"}:
        spec.update(
            glb="vebay_mil_fighter_jet",
            aircraft_class="military",
            identity_label="MÁY BAY QUÂN SỰ · MINH HỌA",
        )
    elif k in {"du_thuyen", "ben-du-thuyen"} and (LOCAL_MAPEFFECT_MODELS_DIR / "ben-du-thuyen.glb").is_file():
        spec["glb"] = "ben-du-thuyen"
    elif k in {"xe_tang", "tank", "xe-tang"}:
        spec.setdefault("glb", "vebay_mil_battle_tank")
    elif k == "ten_lua":
        spec.setdefault("glb", "vebay_mil_cruise_missile")
    elif k and (LOCAL_MAPEFFECT_MODELS_DIR / f"{k}.glb").is_file():
        spec["glb"] = k
    elif spec.get("mapeffect_sprite"):
        spr_stem = str(spec["mapeffect_sprite"]).replace("_16dir.png", "").replace("_4view.png", "")
        if (LOCAL_MAPEFFECT_MODELS_DIR / f"{spr_stem}.glb").is_file():
            spec["glb"] = spr_stem
        else:
            spec.setdefault("glb", spr_stem)
    glb_stem = str(spec.get("glb") or k).strip().lower()
    me_span = _mapeffect_glb_ground_span_m(glb_stem)
    if me_span is not None:
        spec.setdefault("physical_span_m", me_span[0])
        spec.setdefault("dimensions_source", me_span[1])
    reg_dims = _load_registry_dimensions()
    for cand_id in (spec.get("glb"), spec.get("sprite"), k):
        hit = reg_dims.get(str(cand_id or "").strip().lower())
        if hit is not None:
            spec.setdefault("physical_span_m", hit[0])
            spec.setdefault("dimensions_source", hit[1])
            break
    return spec


def is_blocked_human_asset(asset_id_or_path: str) -> bool:
    """Return True for any human / stickman / presenter / worker / soldier asset (hard-blocked in V23.5.2)."""
    txt = str(asset_id_or_path or "").strip()
    if not txt:
        return False
    low = txt.replace("\\", "/").casefold()
    root_pf = ROOT.as_posix().rstrip("/").casefold() + "/"
    if low.startswith(root_pf):
        low = low[len(root_pf):]
    if "vebay_char_" in low:
        return True
    return bool(BLOCKED_HUMAN_ASSET_RE.search(low))


def assert_non_human_asset(asset_id_or_path: str) -> str:
    """Validate an asset ID/path is non-human; raise ValueError immediately if blocked."""
    clean = str(asset_id_or_path or "").strip()
    if is_blocked_human_asset(clean):
        raise ValueError(f"Blocked human/stickman 3D asset disallowed by VEBAY V23.5.2 policy: {clean}")
    return clean


def filter_non_human_assets(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Strip any human/stickman entries from an object list without touching allowed 3D assets."""
    out: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        if any(
            is_blocked_human_asset(str(item.get(k) or ""))
            for k in ("asset_id", "kind", "model_path", "label")
        ):
            continue
        out.append(item)
    return out


_MESH_CACHE_LOCK = threading.Lock()
_GLB_OBJ_SPRITE_CACHE: collections.OrderedDict[tuple[Any, ...], Image.Image] = collections.OrderedDict()

# Pre-yaw alignment (degrees around +Y up) so each directional GLB model points along +X at heading=0 deg.
_GLB_NOSE_PRE_YAW_DEG: dict[str, float] = {
    "may-bay-phan-luc": 180.0,
    "tau-cho-hang": 180.0,
    "xe-buyt": 180.0,
    "mo-hinh-tau-cao-toc": -90.0,
    "xe-container": -90.0,
    "o-to-con": -90.0,
    "dai-bac": -90.0,
    "may-xuc": 90.0,
    "vebay_cruise_speedboat": 90.0,
    "vebay_mil_battle_tank": 90.0,
    "vebay_mil_fighter_jet": -90.0,
    "vebay_veh_passenger_airliner": -90.0,
    "vebay_veh_container_ship": -90.0,
    "vebay_veh_highspeed_train": 90.0,
    "vebay_veh_heavy_truck": 90.0,
    "vebay_heavy_truck_industrial": 90.0,
    "vebay_passenger_twinjet_widebody": 90.0,
    "vebay_mil_cruise_missile": 90.0,
    "vebay_container_ship_generic_400m": 90.0,
    "vebay_highspeed_train_generic": 90.0,
    "vebay_deepsea_submersible_generic": 90.0,
    "vebay_urban_car_generic": 90.0,
    "vebay_sports_car_vice": 90.0,
    "vebay_rescue_helicopter": 90.0,
    "vebay_mil_aircraft_carrier": 90.0,
    "vebay_veh_car_blocky": 90.0,
    "vebay_veh_oil_tanker": 90.0,
    "vebay_mil_naval_destroyer": 90.0,
    "vebay_veh_deepsea_sub": 90.0,
}


def _gltf_node_local_matrix(nd: dict[str, Any]) -> np.ndarray:
    if "matrix" in nd and len(nd["matrix"]) == 16:
        return np.array(nd["matrix"], dtype=np.float32).reshape(4, 4).T
    mat = np.eye(4, dtype=np.float32)
    qx, qy, qz, qw = [float(x) for x in (nd.get("rotation") or (0.0, 0.0, 0.0, 1.0))[:4]]
    n_q = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if n_q > 1e-8:
        qx, qy, qz, qw = qx / n_q, qy / n_q, qz / n_q, qw / n_q
    rot = np.array([
        [1.0 - 2.0 * (qy * qy + qz * qz), 2.0 * (qx * qy - qz * qw), 2.0 * (qx * qz + qy * qw)],
        [2.0 * (qx * qy + qz * qw), 1.0 - 2.0 * (qx * qx + qz * qz), 2.0 * (qy * qz - qx * qw)],
        [2.0 * (qx * qz - qy * qw), 2.0 * (qy * qz + qx * qw), 1.0 - 2.0 * (qx * qx + qy * qy)],
    ], dtype=np.float32)
    sc = np.array(nd.get("scale") or (1.0, 1.0, 1.0), dtype=np.float32)[:3]
    tr = np.array(nd.get("translation") or (0.0, 0.0, 0.0), dtype=np.float32)[:3]
    mat[:3, :3] = rot * sc[None, :]
    mat[:3, 3] = tr
    return mat


def _read_gltf_accessor(
    gltf: dict[str, Any],
    bin_blob: bytes,
    acc_idx: int,
    *,
    as_int: bool = False,
) -> np.ndarray | None:
    accessors = gltf.get("accessors") or []
    bviews = gltf.get("bufferViews") or []
    if acc_idx < 0 or acc_idx >= len(accessors):
        return None
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or int(bv_idx) >= len(bviews):
        return None
    bv = bviews[int(bv_idx)]
    cnt = int(acc.get("count") or 0)
    if cnt <= 0:
        return None
    ctype = int(acc.get("componentType") or 5126)
    dt_map = {
        5120: np.int8,
        5121: np.uint8,
        5122: np.int16,
        5123: np.uint16,
        5125: np.uint32,
        5126: np.float32,
    }
    dtype = dt_map.get(ctype)
    if dtype is None:
        return None
    n_comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}.get(
        str(acc.get("type") or "SCALAR"), 1
    )
    elem_sz = int(np.dtype(dtype).itemsize)
    stride = int(bv.get("byteStride") or (elem_sz * n_comp))
    start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    need_end = start + (cnt - 1) * stride + elem_sz * n_comp
    if start < 0 or need_end > len(bin_blob):
        return None
    shape: tuple[int, ...] = (cnt,) if n_comp == 1 else (cnt, n_comp)
    strides: tuple[int, ...] = (stride,) if n_comp == 1 else (stride, elem_sz)
    raw_arr = np.ndarray(shape, dtype=dtype, buffer=bin_blob, offset=start, strides=strides)
    if as_int:
        return np.array(raw_arr, dtype=np.int32, copy=True)
    arr = np.array(raw_arr, dtype=np.float32, copy=True)
    if acc.get("normalized"):
        if ctype == 5120:
            arr = np.maximum(arr / 127.0, -1.0)
        elif ctype == 5121:
            arr = arr / 255.0
        elif ctype == 5122:
            arr = np.maximum(arr / 32767.0, -1.0)
        elif ctype == 5123:
            arr = arr / 65535.0
    return arr


def _decode_gltf_images(gltf: dict[str, Any], bin_blob: bytes) -> dict[int, np.ndarray]:
    bviews = gltf.get("bufferViews") or []
    images = gltf.get("images") or []
    out: dict[int, np.ndarray] = {}
    for idx, im_desc in enumerate(images):
        bv_idx = im_desc.get("bufferView")
        if bv_idx is None or int(bv_idx) >= len(bviews):
            continue
        bv = bviews[int(bv_idx)]
        off = int(bv.get("byteOffset", 0))
        blen = int(bv.get("byteLength", 0))
        if off < 0 or blen <= 0 or off + blen > len(bin_blob):
            continue
        try:
            with Image.open(io.BytesIO(bin_blob[off: off + blen])) as im_pil:
                out[idx] = (np.asarray(im_pil.convert("RGBA"), dtype=np.float32) / 255.0).copy()
        except Exception:
            continue
    return out


def _sample_gltf_texture_faces(
    tex_arr: np.ndarray,
    uv_tri: np.ndarray,
) -> np.ndarray:
    """Sample embedded GLTF texture (H, W, 4) across 4 interior barycentric points per face."""
    th, tw = tex_arr.shape[:2]
    u = uv_tri[..., 0]
    v = uv_tri[..., 1]
    u_w = np.where((u >= 0.0) & (u <= 1.0), u, np.mod(u, 1.0))
    v_w = np.where((v >= 0.0) & (v <= 1.0), v, np.mod(v, 1.0))
    # Average centroid + 3 near-vertex samples to avoid jagged texture aliasing on large faces.
    u_s = np.stack([
        u_w.mean(axis=1),
        u_w[:, 0] * 0.68 + u_w[:, 1] * 0.16 + u_w[:, 2] * 0.16,
        u_w[:, 1] * 0.68 + u_w[:, 2] * 0.16 + u_w[:, 0] * 0.16,
        u_w[:, 2] * 0.68 + u_w[:, 0] * 0.16 + u_w[:, 1] * 0.16,
    ], axis=1)
    v_s = np.stack([
        v_w.mean(axis=1),
        v_w[:, 0] * 0.68 + v_w[:, 1] * 0.16 + v_w[:, 2] * 0.16,
        v_w[:, 1] * 0.68 + v_w[:, 2] * 0.16 + v_w[:, 0] * 0.16,
        v_w[:, 2] * 0.68 + v_w[:, 0] * 0.16 + v_w[:, 1] * 0.16,
    ], axis=1)
    xi = np.clip(np.round(u_s * (tw - 1)).astype(np.int32), 0, tw - 1)
    yi = np.clip(np.round(v_s * (th - 1)).astype(np.int32), 0, th - 1)
    return tex_arr[yi, xi].mean(axis=1)


def _parse_obj_mesh(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
    verts: list[list[float]] = []
    faces: list[list[int]] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        if parts[0] == "v" and len(parts) >= 4:
            verts.append([float(parts[1]), float(parts[2]), float(parts[3])])
        elif parts[0] == "f" and len(parts) >= 4:
            idxs = [int(tok.split("/")[0]) - 1 for tok in parts[1:]]
            for k in range(1, len(idxs) - 1):
                faces.append([idxs[0], idxs[k], idxs[k + 1]])
    if not verts or not faces:
        return None
    return np.asarray(verts, dtype=np.float32), np.asarray(faces, dtype=np.int32)


def _parse_glb_mesh(path: Path) -> tuple[np.ndarray, np.ndarray, dict[str, Any]] | None:
    raw = path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        return None
    c0_len, c0_type = struct.unpack("<2I", raw[12:20])
    if c0_type != 0x4E4F534A:
        return None
    gltf = json.loads(raw[20: 20 + c0_len].decode("utf-8"))
    off = 20 + c0_len
    bin_blob = b""
    if off + 8 <= len(raw):
        c1_len, c1_type = struct.unpack("<2I", raw[off: off + 8])
        if c1_type == 0x004E4942:
            bin_blob = raw[off + 8: off + 8 + c1_len]
    if not bin_blob:
        return None
    meshes = gltf.get("meshes") or []
    accessors = gltf.get("accessors") or []
    bviews = gltf.get("bufferViews") or []
    nodes = gltf.get("nodes") or []
    if not meshes or not accessors or not bviews:
        return None

    decoded_imgs = _decode_gltf_images(gltf, bin_blob)
    textures = gltf.get("textures") or []
    materials = gltf.get("materials") or []

    def _tex_array(tex_ref: Any) -> np.ndarray | None:
        if not isinstance(tex_ref, dict) or tex_ref.get("index") is None:
            return None
        ti = int(tex_ref["index"])
        if ti < 0 or ti >= len(textures):
            return None
        tex_d = textures[ti]
        img_i = tex_d.get("source")
        if img_i is None:
            img_i = ((tex_d.get("extensions") or {}).get("EXT_texture_webp") or {}).get("source")
        if img_i is None:
            return None
        return decoded_imgs.get(int(img_i))

    # Build scene graph traversal list -> [(mesh_idx, world_mat)]
    draw_calls: list[tuple[int, np.ndarray]] = []
    if nodes:
        scenes = gltf.get("scenes") or []
        sc_idx = int(gltf.get("scene") or 0)
        if 0 <= sc_idx < len(scenes) and scenes[sc_idx].get("nodes"):
            root_nodes = [int(i) for i in scenes[sc_idx]["nodes"]]
        else:
            children_all = {int(c) for nd in nodes for c in (nd.get("children") or [])}
            root_nodes = [i for i in range(len(nodes)) if i not in children_all]

        def _walk(node_i: int, parent_m: np.ndarray) -> None:
            if node_i < 0 or node_i >= len(nodes):
                return
            nd = nodes[node_i]
            world_m = parent_m @ _gltf_node_local_matrix(nd)
            if nd.get("mesh") is not None:
                draw_calls.append((int(nd["mesh"]), world_m))
            for ch in (nd.get("children") or []):
                _walk(int(ch), world_m)

        for rn in root_nodes:
            _walk(rn, np.eye(4, dtype=np.float32))
    else:
        for mi in range(len(meshes)):
            draw_calls.append((mi, np.eye(4, dtype=np.float32)))

    all_verts: list[np.ndarray] = []
    all_faces: list[np.ndarray] = []
    all_rgb: list[np.ndarray] = []
    all_rough: list[np.ndarray] = []
    all_metal: list[np.ndarray] = []
    all_emissive: list[np.ndarray] = []
    v_offset = 0

    for mesh_idx, world_m in draw_calls:
        if mesh_idx < 0 or mesh_idx >= len(meshes):
            continue
        rot_sc = world_m[:3, :3]
        trans = world_m[:3, 3]
        for prim in (meshes[mesh_idx].get("primitives") or []):
            mode = int(prim.get("mode", 4))
            if mode != 4:
                continue
            attrs = prim.get("attributes") or {}
            pos_acc = attrs.get("POSITION")
            if pos_acc is None:
                continue
            verts = _read_gltf_accessor(gltf, bin_blob, int(pos_acc), as_int=False)
            if verts is None or verts.ndim != 2 or verts.shape[1] < 3:
                continue
            verts_world = (verts[:, :3] @ rot_sc.T) + trans[None, :]

            idx_acc = prim.get("indices")
            if idx_acc is not None:
                raw_i = _read_gltf_accessor(gltf, bin_blob, int(idx_acc), as_int=True)
                if raw_i is None:
                    continue
                raw_i = raw_i.reshape(-1)
                faces = raw_i[: (len(raw_i) // 3) * 3].reshape(-1, 3)
            else:
                n_v = (len(verts_world) // 3) * 3
                faces = np.arange(n_v, dtype=np.int32).reshape(-1, 3)

            valid = (
                (faces[:, 0] >= 0) & (faces[:, 0] < len(verts_world))
                & (faces[:, 1] >= 0) & (faces[:, 1] < len(verts_world))
                & (faces[:, 2] >= 0) & (faces[:, 2] < len(verts_world))
            )
            faces = faces[valid]
            if len(faces) == 0:
                continue
            n_f = len(faces)

            # Extract PBR material attributes (baseColorFactor/Texture, metallic, roughness, emissive)
            mat = (materials[int(prim["material"])] if prim.get("material") is not None and int(prim["material"]) < len(materials) else {})
            pbr = mat.get("pbrMetallicRoughness") or {}
            bcf = np.array(pbr.get("baseColorFactor") or (1.0, 1.0, 1.0, 1.0), dtype=np.float32)[:3]
            if len(bcf) < 3:
                bcf = np.array((1.0, 1.0, 1.0), dtype=np.float32)
            # Linear color space baseColorFactor -> sRGB display brightness
            bcf_srgb = np.where(bcf <= 0.0031308, bcf * 12.92, 1.055 * (np.maximum(bcf, 1e-6) ** (1.0 / 2.4)) - 0.055)
            f_rgb = np.broadcast_to(np.clip(bcf_srgb, 0.0, 1.0)[None, :], (n_f, 3)).copy()

            tex_coord_idx = int((pbr.get("baseColorTexture") or {}).get("texCoord") or 0)
            uv_key = f"TEXCOORD_{tex_coord_idx}" if f"TEXCOORD_{tex_coord_idx}" in attrs else ("TEXCOORD_0" if "TEXCOORD_0" in attrs else None)
            base_tex = _tex_array(pbr.get("baseColorTexture"))
            uv_tri: np.ndarray | None = None
            if uv_key is not None:
                uvs = _read_gltf_accessor(gltf, bin_blob, int(attrs[uv_key]), as_int=False)
                if uvs is not None and uvs.ndim == 2 and uvs.shape[1] >= 2 and len(uvs) == len(verts_world):
                    uv_tri = uvs[faces, :2]
                    if base_tex is not None:
                        tex_rgba = _sample_gltf_texture_faces(base_tex, uv_tri)
                        f_rgb *= tex_rgba[:, :3]

            # Optional vertex color tinting (COLOR_0)
            if "COLOR_0" in attrs:
                vcol = _read_gltf_accessor(gltf, bin_blob, int(attrs["COLOR_0"]), as_int=False)
                if vcol is not None and len(vcol) == len(verts_world) and vcol.shape[1] >= 3:
                    f_rgb *= np.clip(vcol[faces, :3].mean(axis=1), 0.0, 1.0)

            rough_val = float(pbr.get("roughnessFactor", 0.55))
            metal_val = float(pbr.get("metallicFactor", 0.12))
            f_rough = np.full(n_f, max(0.05, min(1.0, rough_val)), dtype=np.float32)
            f_metal = np.full(n_f, max(0.0, min(1.0, metal_val)), dtype=np.float32)
            mr_tex = _tex_array(pbr.get("metallicRoughnessTexture"))
            if mr_tex is not None and uv_tri is not None:
                mr_rgba = _sample_gltf_texture_faces(mr_tex, uv_tri)
                f_rough = np.clip(f_rough * mr_rgba[:, 1], 0.05, 1.0)
                f_metal = np.clip(f_metal * mr_rgba[:, 2], 0.0, 1.0)

            em_fac = np.array(mat.get("emissiveFactor") or (0.0, 0.0, 0.0), dtype=np.float32)[:3]
            em_str = float(((mat.get("extensions") or {}).get("KHR_materials_emissive_strength") or {}).get("emissiveStrength", 1.0))
            f_emiss = np.broadcast_to(np.clip(em_fac * em_str * 0.45, 0.0, 0.5)[None, :], (n_f, 3)).copy()

            all_verts.append(verts_world.astype(np.float32))
            all_faces.append(faces + v_offset)
            all_rgb.append(f_rgb)
            all_rough.append(f_rough)
            all_metal.append(f_metal)
            all_emissive.append(f_emiss)
            v_offset += len(verts_world)

    if not all_verts or not all_faces:
        return None

    merged_v = np.vstack(all_verts)
    stem_norm = path.stem.lower()
    stem_base = stem_norm[:-8] if stem_norm.endswith("_lod_low") else stem_norm
    pre_yaw = _GLB_NOSE_PRE_YAW_DEG.get(stem_norm, _GLB_NOSE_PRE_YAW_DEG.get(stem_base, 0.0))
    if abs(pre_yaw) > 0.1:
        ry_rad = math.radians(pre_yaw)
        cy_p, sy_p = math.cos(ry_rad), math.sin(ry_rad)
        gx = merged_v[:, 0] * cy_p - merged_v[:, 2] * sy_p
        gz = merged_v[:, 0] * sy_p + merged_v[:, 2] * cy_p
        merged_v = np.stack([gx, merged_v[:, 1], gz], axis=-1).astype(np.float32)

    pbr_meta = {
        "face_rgb": np.vstack(all_rgb),
        "face_roughness": np.concatenate(all_rough),
        "face_metallic": np.concatenate(all_metal),
        "face_emissive": np.vstack(all_emissive),
        "has_materials": bool(materials or decoded_imgs),
        "is_directional": (stem_norm in _GLB_NOSE_PRE_YAW_DEG) or (stem_base in _GLB_NOSE_PRE_YAW_DEG),
    }
    return merged_v, np.vstack(all_faces), pbr_meta


def _fan_triangulate_fbx_indices(poly_idx: list[int]) -> list[list[int]]:
    faces: list[list[int]] = []
    cur: list[int] = []
    for raw_i in poly_idx:
        if raw_i < 0:
            cur.append(~raw_i)
            for k in range(1, len(cur) - 1):
                faces.append([cur[0], cur[k], cur[k + 1]])
            cur = []
        else:
            cur.append(raw_i)
    return faces


def _parse_fbx_binary_mesh(raw: bytes) -> tuple[np.ndarray, np.ndarray] | None:
    if len(raw) < 27 or not raw.startswith(b"Kaydara FBX Binary  \x00\x1a\x00"):
        return None
    version = struct.unpack("<I", raw[23:27])[0]
    is_64 = version >= 7500
    hdr_fmt = "<3QB" if is_64 else "<3IB"
    hdr_sz = struct.calcsize(hdr_fmt)

    verts_out: np.ndarray | None = None
    poly_idx_out: list[int] | None = None
    n_bytes = len(raw)

    def _read_prop(pos: int) -> tuple[Any, int]:
        if pos >= n_bytes:
            return None, pos
        tc = chr(raw[pos])
        pos += 1
        if tc in {"Y"}:
            return struct.unpack("<h", raw[pos:pos + 2])[0], pos + 2
        if tc in {"C", "B"}:
            return raw[pos], pos + 1
        if tc in {"I", "F"}:
            fmt = "<i" if tc == "I" else "<f"
            return struct.unpack(fmt, raw[pos:pos + 4])[0], pos + 4
        if tc in {"L", "D"}:
            fmt = "<q" if tc == "L" else "<d"
            return struct.unpack(fmt, raw[pos:pos + 8])[0], pos + 8
        if tc in {"S", "R"}:
            slen = struct.unpack("<I", raw[pos:pos + 4])[0]
            return raw[pos + 4:pos + 4 + slen], pos + 4 + slen
        if tc in {"f", "d", "i", "l", "b", "c"}:
            arr_len, enc, comp_len = struct.unpack("<3I", raw[pos:pos + 12])
            pos += 12
            blob = raw[pos:pos + comp_len]
            pos += comp_len
            if enc == 1:
                blob = zlib.decompress(blob)
            dt = {"d": np.float64, "f": np.float32, "i": np.int32, "l": np.int64, "b": np.uint8, "c": np.uint8}[tc]
            return np.frombuffer(blob, dtype=dt, count=arr_len), pos
        return None, n_bytes

    def _walk(pos: int, limit: int) -> None:
        nonlocal verts_out, poly_idx_out
        while pos + hdr_sz <= limit:
            end_off, num_props, prop_len, name_len = struct.unpack(hdr_fmt, raw[pos:pos + hdr_sz])
            pos += hdr_sz
            if end_off == 0 and num_props == 0 and prop_len == 0 and name_len == 0:
                break
            name = raw[pos:pos + name_len].decode("ascii", errors="ignore")
            pos += name_len
            p_end = pos + prop_len
            if name in {"Vertices", "PolygonVertexIndex"} and num_props >= 1 and p_end <= n_bytes:
                val, _ = _read_prop(pos)
                if isinstance(val, np.ndarray):
                    if name == "Vertices" and verts_out is None and len(val) >= 9:
                        n_v = (len(val) // 3) * 3
                        verts_out = val[:n_v].reshape(-1, 3).astype(np.float32)
                    elif name == "PolygonVertexIndex" and poly_idx_out is None and len(val) >= 3:
                        poly_idx_out = [int(v) for v in val.tolist()]
            pos = p_end
            if pos < end_off <= n_bytes and (verts_out is None or poly_idx_out is None):
                _walk(pos, end_off)
            pos = end_off if end_off >= pos else limit

    _walk(27, n_bytes)
    if verts_out is None or not poly_idx_out:
        return None
    faces = _fan_triangulate_fbx_indices(poly_idx_out)
    if not faces:
        return None
    return verts_out, np.asarray(faces, dtype=np.int32)


def _parse_fbx_mesh(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """Parse both Binary FBX (Kaydara) and ASCII FBX meshes (Vertices + PolygonVertexIndex)."""
    raw = path.read_bytes()
    if raw.startswith(b"Kaydara FBX Binary"):
        return _parse_fbx_binary_mesh(raw)
    txt = raw.decode("utf-8", errors="ignore")
    m_v = re.search(r"Vertices\s*:\s*\*?\d*\s*\{[^}]*?a:\s*([^}]+)\}", txt, re.S)
    m_i = re.search(r"PolygonVertexIndex\s*:\s*\*?\d*\s*\{[^}]*?a:\s*([^}]+)\}", txt, re.S)
    if not m_v or not m_i:
        return None
    coords = [float(x) for x in re.findall(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", m_v.group(1))]
    idxs = [int(x) for x in re.findall(r"[-+]?\d+", m_i.group(1))]
    n_v = (len(coords) // 3) * 3
    if n_v < 9 or len(idxs) < 3:
        return None
    verts = np.asarray(coords[:n_v], dtype=np.float32).reshape(-1, 3)
    faces = _fan_triangulate_fbx_indices(idxs)
    if not faces:
        return None
    return verts, np.asarray(faces, dtype=np.int32)


@lru_cache(maxsize=32)
def _load_mesh_normalized(model_path_str: str) -> tuple[np.ndarray, np.ndarray, dict[str, Any]] | None:
    p = Path(model_path_str)
    if not p.is_file() or is_blocked_human_asset(model_path_str):
        return None
    ext = p.suffix.lower()
    pbr_meta: dict[str, Any] = {}
    if ext == ".glb":
        res = _parse_glb_mesh(p)
        if res is None:
            return None
        verts, faces, pbr_meta = res
    elif ext == ".fbx":
        res_2 = _parse_fbx_mesh(p)
        if res_2 is None:
            return None
        verts, faces = res_2
    elif ext == ".obj":
        res_2 = _parse_obj_mesh(p)
        if res_2 is None:
            return None
        verts, faces = res_2
    else:
        return None
    center = 0.5 * (verts.min(axis=0) + verts.max(axis=0))
    centered = verts - center
    scale = max(1e-4, float(np.max(np.abs(centered))))
    return (centered / scale).astype(np.float32), faces, pbr_meta


def rasterize_3d_mesh_sprite(
    model_path: str | Path,
    size_px: int = 128,
    *,
    heading_deg: float = 35.0,
    tilt_deg: float = 32.0,
    base_rgb: tuple[int, int, int] = (203, 213, 225),
    bank_deg: float = 0.0,
) -> Image.Image | None:
    """Headless CPU PBR 2x-SSAA Z-buffer rasterizer for .glb / .fbx / .obj 3D meshes."""
    p_str = str(Path(model_path).resolve())
    if is_blocked_human_asset(p_str):
        raise ValueError(f"Blocked human 3D model: {p_str}")
    q_hdg = round(float(heading_deg) % 360.0, 3)
    q_tilt = round(float(tilt_deg), 2)
    output_size = max(16, int(size_px))
    bank_deg = max(-12.0, min(12.0, float(bank_deg)))
    ckey = (p_str, output_size, q_hdg, q_tilt, tuple(base_rgb), round(bank_deg, 3))
    with _MESH_CACHE_LOCK:
        hit = _GLB_OBJ_SPRITE_CACHE.get(ckey)
        if hit is not None:
            _GLB_OBJ_SPRITE_CACHE.move_to_end(ckey)
            return hit.copy()

    mesh = _load_mesh_normalized(p_str)
    if mesh is None:
        return None
    if len(mesh) >= 3:
        verts, faces, pbr_meta = mesh[0], mesh[1], dict(mesh[2] or {})
    else:
        # Backward compatibility for unit tests mocking _load_mesh_normalized -> (verts, faces)
        verts, faces = mesh[0], mesh[1]
        pbr_meta = {}
    if len(verts) == 0 or len(faces) == 0:
        return None

    ss = max(32, output_size * 2)
    pit = math.radians(max(1.0, min(90.0, q_tilt)))
    rad_hdg = math.radians(q_hdg)
    sp, cp = math.sin(pit), math.cos(pit)
    is_dir = bool(pbr_meta.get("is_directional", False))
    if is_dir:
        # Compensate isometric tilt foreshortening so screen nose tracks heading_deg accurately.
        yaw = math.atan2(math.sin(rad_hdg) / max(0.42, sp), math.cos(rad_hdg))
    else:
        yaw = rad_hdg
    cy, sy = math.cos(yaw), math.sin(yaw)

    # Directional model nose is local +X. Roll around that axis before yaw.
    roll = math.radians(bank_deg)
    vy = verts[:, 1] * math.cos(roll) - verts[:, 2] * math.sin(roll)
    vz = verts[:, 1] * math.sin(roll) + verts[:, 2] * math.cos(roll)
    gx = verts[:, 0] * cy - vz * sy
    gz = verts[:, 0] * sy + vz * cy
    gy = vy

    # Screen mapping: +X -> Right, +Z(South) -> Down, +Y(Up) -> Up; z_cam larger = closer to viewer
    scale_px = ss * 0.40
    cx_p = ss * 0.5
    sx = cx_p + gx * scale_px
    sy_p = cx_p + (gz * sp - gy * cp) * scale_px
    cam_y = -(gz * sp - gy * cp)
    cam_z = gz * cp + gy * sp
    r_v = np.stack([gx, cam_y, cam_z], axis=-1)

    n_f = len(faces)
    has_mat = bool(pbr_meta.get("has_materials", False))
    base_col = np.array(base_rgb, dtype=np.float32) / 255.0
    if has_mat and "face_rgb" in pbr_meta and len(pbr_meta["face_rgb"]) == n_f:
        f_rgb = pbr_meta["face_rgb"].astype(np.float32)
        if tuple(base_rgb) != (203, 213, 225):
            f_rgb = np.clip(f_rgb * (0.45 + 0.75 * base_col[None, :]), 0.0, 1.0)
    else:
        f_rgb = np.broadcast_to(base_col[None, :], (n_f, 3)).copy()
    f_rough = pbr_meta["face_roughness"] if "face_roughness" in pbr_meta and len(pbr_meta["face_roughness"]) == n_f else np.full(n_f, 0.48, dtype=np.float32)
    f_metal = pbr_meta["face_metallic"] if "face_metallic" in pbr_meta and len(pbr_meta["face_metallic"]) == n_f else np.full(n_f, 0.14, dtype=np.float32)
    f_emiss = pbr_meta["face_emissive"] if "face_emissive" in pbr_meta and len(pbr_meta["face_emissive"]) == n_f else np.zeros((n_f, 3), dtype=np.float32)

    # PBR directional sun + hemisphere ambient + Blinn-Phong specular + subtle rim
    v0 = r_v[faces[:, 0]]
    v1 = r_v[faces[:, 1]]
    v2 = r_v[faces[:, 2]]
    nvec = np.cross(v1 - v0, v2 - v0)
    nlen = np.linalg.norm(nvec, axis=1)
    valid_f = nlen > 1e-8
    n_unit = np.zeros_like(nvec)
    n_unit[valid_f] = nvec[valid_f] / nlen[valid_f, None]
    # Flip back-facing winding toward viewer for double-sided CAD/glTF parts
    flip = n_unit[:, 2] < 0.0
    n_unit[flip] = -n_unit[flip]

    # Shared sun above-right; ground shadows point away from its screen vector.
    light_dir = np.array([.42, .68, .60], dtype=np.float32)
    light_dir /= float(np.linalg.norm(light_dir))
    half_vec = np.array([0.23, 0.37, 0.90], dtype=np.float32)
    half_vec /= float(np.linalg.norm(half_vec))

    ndotl = np.clip(n_unit @ light_dir, 0.0, 1.0)
    sky_amb = 0.32 + 0.14 * (0.5 + 0.5 * n_unit[:, 1])
    diffuse = sky_amb + 0.68 * ndotl
    shininess = 10.0 + 54.0 * ((1.0 - f_rough) ** 2)
    ndoth = np.clip(n_unit @ half_vec, 0.0, 1.0)
    spec = (ndoth ** shininess) * (0.14 + 0.42 * f_metal) * (1.0 - 0.62 * f_rough)
    fresnel = 0.07 * ((1.0 - np.abs(n_unit[:, 2])) ** 2)

    spec_tint = f_rgb * f_metal[:, None] + (1.0 - f_metal[:, None])
    shaded_rgb = f_rgb * diffuse[:, None] + spec_tint * (spec[:, None] + fresnel[:, None]) + f_emiss
    face_rgba = np.zeros((n_f, 4), dtype=np.uint8)
    face_rgba[:, :3] = np.clip(np.round(shaded_rgb * 255.0), 0, 255).astype(np.uint8)
    face_rgba[:, 3] = 255

    # Rasterize hybrid Z-buffer at 2x SSAA: exact scanline for large faces + packed int64 max-Z splat for micro faces
    sx0, sx1, sx2 = sx[faces[:, 0]], sx[faces[:, 1]], sx[faces[:, 2]]
    sy0, sy1, sy2 = sy_p[faces[:, 0]], sy_p[faces[:, 1]], sy_p[faces[:, 2]]
    sz0, sz1, sz2 = cam_z[faces[:, 0]], cam_z[faces[:, 1]], cam_z[faces[:, 2]]
    tri_z = (sz0 + sz1 + sz2) / 3.0

    bx_min = np.minimum(np.minimum(sx0, sx1), sx2)
    bx_max = np.maximum(np.maximum(sx0, sx1), sx2)
    by_min = np.minimum(np.minimum(sy0, sy1), sy2)
    by_max = np.maximum(np.maximum(sy0, sy1), sy2)
    on_screen = valid_f & (bx_max >= 0) & (bx_min <= ss - 1) & (by_max >= 0) & (by_min <= ss - 1)
    tri_span = np.maximum(bx_max - bx_min, by_max - by_min)

    z_min = float(cam_z.min()) - 1e-4
    z_max = float(cam_z.max()) + 1e-4
    z_span = max(1e-5, z_max - z_min)

    z_buf = np.full((ss, ss), -1e9, dtype=np.float32)
    f_buf = np.full((ss, ss), -1, dtype=np.int32)

    # 1. Rasterize very large faces (>6.5px) cleanly into ROI Z-buffer
    large_idxs = np.flatnonzero(on_screen & (tri_span > 6.5))
    if len(large_idxs) > 0:
        large_order = large_idxs[np.argsort(tri_z[large_idxs])]
        roi_mask_buf = np.zeros((ss, ss), dtype=np.uint8)
        for fi_np in large_order:
            fi = int(fi_np)
            x0_r = max(0, int(math.floor(bx_min[fi])))
            x1_r = min(ss, int(math.ceil(bx_max[fi])) + 1)
            y0_r = max(0, int(math.floor(by_min[fi])))
            y1_r = min(ss, int(math.ceil(by_max[fi])) + 1)
            if x1_r <= x0_r or y1_r <= y0_r:
                continue
            pts_i = np.array([
                [round(float(sx0[fi])) - x0_r, round(float(sy0[fi])) - y0_r],
                [round(float(sx1[fi])) - x0_r, round(float(sy1[fi])) - y0_r],
                [round(float(sx2[fi])) - x0_r, round(float(sy2[fi])) - y0_r],
            ], dtype=np.int32)
            rw, rh = x1_r - x0_r, y1_r - y0_r
            roi_m = roi_mask_buf[:rh, :rw]
            roi_m.fill(0)
            cv2.fillConvexPoly(roi_m, pts_i, 255)
            # Evaluate planar Z over filled ROI so intersecting faces occlude correctly
            area2 = (sx1[fi] - sx0[fi]) * (sy2[fi] - sy0[fi]) - (sx2[fi] - sx0[fi]) * (sy1[fi] - sy0[fi])
            m_bool = roi_m > 0
            if not np.any(m_bool):
                continue
            if abs(float(area2)) > 1e-4:
                inv_a = 1.0 / float(area2)
                xs_r = (np.arange(x0_r, x1_r, dtype=np.float32)[None, :] - sx0[fi])
                ys_r = (np.arange(y0_r, y1_r, dtype=np.float32)[:, None] - sy0[fi])
                w1 = (xs_r * (sy2[fi] - sy0[fi]) - ys_r * (sx2[fi] - sx0[fi])) * inv_a
                w2 = (ys_r * (sx1[fi] - sx0[fi]) - xs_r * (sy1[fi] - sy0[fi])) * inv_a
                w0 = 1.0 - w1 - w2
                z_roi = w0 * sz0[fi] + w1 * sz1[fi] + w2 * sz2[fi]
                upd = m_bool & (z_roi >= z_buf[y0_r:y1_r, x0_r:x1_r])
                z_buf[y0_r:y1_r, x0_r:x1_r][upd] = z_roi[upd]
                f_buf[y0_r:y1_r, x0_r:x1_r][upd] = fi
            else:
                z_val = float(tri_z[fi])
                upd = m_bool & (z_val >= z_buf[y0_r:y1_r, x0_r:x1_r])
                z_buf[y0_r:y1_r, x0_r:x1_r][upd] = z_val
                f_buf[y0_r:y1_r, x0_r:x1_r][upd] = fi

    # 2. Vectorized packed int64 Z-buffer for micro & medium triangles competing on the same Z-buffer
    micro_idxs = np.flatnonzero(on_screen & (tri_span <= 2.4))
    med_idxs = np.flatnonzero(on_screen & (tri_span > 2.4) & (tri_span <= 6.5))
    pack = np.full(ss * ss, -1, dtype=np.int64)
    large_flat = f_buf.ravel()
    large_hit = large_flat >= 0
    if np.any(large_hit):
        lz_norm = np.clip((z_buf.ravel()[large_hit] - z_min) / z_span, 0.0, 1.0)
        pack[large_hit] = (np.round(lz_norm * 2147483647.0).astype(np.int64) << 28) | (large_flat[large_hit].astype(np.int64) & 0xFFFFFFF)

    def _splat_barycentric(idxs: np.ndarray, weights: tuple[tuple[float, float, float], ...]) -> None:
        if len(idxs) == 0:
            return
        px_list: list[np.ndarray] = []
        py_list: list[np.ndarray] = []
        pz_list: list[np.ndarray] = []
        fi_list: list[np.ndarray] = []
        ms0, ms1, ms2 = sx0[idxs], sx1[idxs], sx2[idxs]
        my0, my1, my2 = sy0[idxs], sy1[idxs], sy2[idxs]
        mz0, mz1, mz2 = sz0[idxs], sz1[idxs], sz2[idxs]
        idx64 = idxs.astype(np.int64)
        for w0_b, w1_b, w2_b in weights:
            px_list.append(np.round(w0_b * ms0 + w1_b * ms1 + w2_b * ms2).astype(np.int32))
            py_list.append(np.round(w0_b * my0 + w1_b * my1 + w2_b * my2).astype(np.int32))
            pz_list.append(w0_b * mz0 + w1_b * mz1 + w2_b * mz2)
            fi_list.append(idx64)
        ax_i = np.concatenate(px_list)
        ay_i = np.concatenate(py_list)
        az_f = np.concatenate(pz_list)
        afi_i = np.concatenate(fi_list)
        in_b = (ax_i >= 0) & (ax_i < ss) & (ay_i >= 0) & (ay_i < ss)
        ax_i, ay_i, az_f, afi_i = ax_i[in_b], ay_i[in_b], az_f[in_b], afi_i[in_b]
        if len(ax_i) > 0:
            lin = ay_i.astype(np.int64) * ss + ax_i.astype(np.int64)
            z_q = np.round(np.clip((az_f - z_min) / z_span, 0.0, 1.0) * 2147483647.0).astype(np.int64)
            keys = (z_q << 28) | (afi_i & 0xFFFFFFF)
            np.maximum.at(pack, lin, keys)

    _splat_barycentric(micro_idxs, (
        (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
        (0.75, 0.125, 0.125),
        (0.125, 0.75, 0.125),
        (0.125, 0.125, 0.75),
        (0.5, 0.5, 0.0),
        (0.0, 0.5, 0.5),
        (0.5, 0.0, 0.5),
    ))
    _splat_barycentric(med_idxs, tuple(
        (round(i / 4.0, 3), round(j / 4.0, 3), round((4 - i - j) / 4.0, 3))
        for i in range(5) for j in range(5 - i)
    ))

    out_arr = np.zeros((ss * ss, 4), dtype=np.uint8)
    win_valid = pack >= 0
    if np.any(win_valid):
        win_fi = (pack[win_valid] & 0xFFFFFFF).astype(np.int32)
        out_arr[win_valid] = face_rgba[win_fi]
    img = Image.fromarray(out_arr.reshape(ss, ss, 4)).resize((output_size, output_size), Image.Resampling.LANCZOS)
    with _MESH_CACHE_LOCK:
        _GLB_OBJ_SPRITE_CACHE[ckey] = img.copy()
        _GLB_OBJ_SPRITE_CACHE.move_to_end(ckey)
        while len(_GLB_OBJ_SPRITE_CACHE) > 256:
            _GLB_OBJ_SPRITE_CACHE.popitem(last=False)
    return img


def _render_procedural_3d_sprite(
    kind: str,
    size_px: int = 128,
    *,
    accent: tuple[int, int, int] = (245, 158, 11),
    heading_deg: float = 0.0,
    tilt_deg: float = 45.0,
) -> Image.Image:
    ss = max(128, size_px * 2)
    im = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    drw = ImageDraw.Draw(im, "RGBA")
    c = ss * 0.5
    s = ss * 0.34
    is_directional = False

    if kind == "xe_tang":
        is_directional = True
        # Dark armored caterpillar tracks (top & bottom) + metallic cleat ticks
        for ty0, ty1 in ((-0.58, -0.34), (0.34, 0.58)):
            drw.rounded_rectangle((c - s * 0.96, c + s * ty0, c + s * 0.88, c + s * ty1), radius=max(4, round(s * 0.09)), fill=(28, 36, 32, 255), outline=(14, 18, 16, 255), width=2)
            for ti in range(-4, 5):
                tx_c = c + s * (ti * 0.20)
                drw.line([(tx_c, c + s * ty0), (tx_c, c + s * ty1)], fill=(64, 76, 68, 210), width=2)
        # Main sloped 3D olive-drab armored hull + glacis plate + engine grille
        hull_pts = [(c - s * 0.86, c - s * 0.42), (c + s * 0.56, c - s * 0.42), (c + s * 0.90, c - s * 0.26), (c + s * 0.90, c + s * 0.26), (c + s * 0.56, c + s * 0.42), (c - s * 0.86, c + s * 0.42)]
        drw.polygon(hull_pts, fill=(72, 92, 72, 255), outline=(226, 232, 240, 180), width=2)
        drw.polygon([(c + s * 0.52, c - s * 0.36), (c + s * 0.86, c - s * 0.22), (c + s * 0.86, c + s * 0.22), (c + s * 0.52, c + s * 0.36)], fill=(96, 120, 92, 255))
        for ri in range(3):
            ry = c - s * (0.20 - ri * 0.20)
            drw.line([(c - s * 0.74, ry), (c - s * 0.46, ry)], fill=(34, 45, 36, 235), width=3)
        # Long high-contrast tank barrel pointing East (+x)
        bw = max(5, round(s * 0.12))
        drw.line([(c + s * 0.22, c + 1), (c + s * 1.24, c + 1)], fill=(30, 41, 59, 255), width=bw + 4)
        drw.line([(c + s * 0.22, c), (c + s * 1.24, c)], fill=(196, 208, 222, 255), width=bw)
        drw.rectangle((c + s * 1.15, c - bw * 0.75, c + s * 1.28, c + bw * 0.75), fill=(148, 163, 184, 255), outline=(30, 41, 59, 255), width=1)
        # Beveled hexagonal turret + commander cupola
        turret = [(c - s * 0.42, c - s * 0.28), (c + s * 0.14, c - s * 0.32), (c + s * 0.38, c - s * 0.14), (c + s * 0.38, c + s * 0.14), (c + s * 0.14, c + s * 0.32), (c - s * 0.42, c + s * 0.28)]
        drw.polygon(turret, fill=(98, 122, 96, 255), outline=(248, 250, 252, 220), width=2)
        drw.ellipse((c - s * 0.26, c - s * 0.16, c + s * 0.04, c + s * 0.16), fill=(63, 82, 63, 255), outline=(250, 204, 21, 200), width=2)
    elif kind == "uav":
        is_directional = True
        # Tactical stealth UAV drone (high-aspect swept wings, V-tail, sculpted nose EO dome, pointing +x)
        wings = [(c + s * 0.18, c), (c - s * 0.18, c - s * 1.12), (c - s * 0.42, c - s * 1.12), (c - s * 0.22, c), (c - s * 0.42, c + s * 1.12), (c - s * 0.18, c + s * 1.12)]
        drw.polygon(wings, fill=(100, 116, 139, 255), outline=(226, 232, 240, 225), width=2)
        vtail = [(c - s * 0.58, c), (c - s * 0.88, c - s * 0.46), (c - s * 1.02, c - s * 0.42), (c - s * 0.84, c), (c - s * 1.02, c + s * 0.42), (c - s * 0.88, c + s * 0.46)]
        drw.polygon(vtail, fill=(71, 85, 105, 255), outline=(56, 189, 248, 220), width=2)
        fuse = [(c + s * 0.96, c), (c + s * 0.45, c - s * 0.20), (c - s * 0.92, c - s * 0.13), (c - s * 1.02, c), (c - s * 0.92, c + s * 0.13), (c + s * 0.45, c + s * 0.20)]
        drw.polygon(fuse, fill=(203, 213, 225, 255), outline=(30, 41, 59, 255), width=2)
        drw.ellipse((c + s * 0.34, c - s * 0.11, c + s * 0.72, c + s * 0.11), fill=(56, 189, 248, 230), outline=(255, 255, 255, 220), width=1)
        # Cyan navigation strobe tips
        for wy in (-1.08, 1.08):
            drw.ellipse((c - s * 0.34, c + s * wy - 4, c - s * 0.22, c + s * wy + 4), fill=(56, 189, 248, 250))
    elif kind == "tau_ngam":
        is_directional = True
        # Tactical dark-hull naval attack submarine pointing East (+x) with V-bow Kelvin wake
        wake_u = [(c + s * 0.92, c), (c - s * 1.15, c - s * 0.54), (c - s * 1.15, c - s * 0.34), (c + s * 0.72, c)]
        wake_d = [(c + s * 0.92, c), (c - s * 1.15, c + s * 0.54), (c - s * 1.15, c + s * 0.34), (c + s * 0.72, c)]
        drw.polygon(wake_u, fill=(186, 230, 253, 95))
        drw.polygon(wake_d, fill=(186, 230, 253, 95))
        # Outer white wake foam ribs & stern screw turbulence
        drw.line([(c + s * 0.95, c), (c - s * 1.12, c - s * 0.44)], fill=(224, 242, 254, 180), width=3)
        drw.line([(c + s * 0.95, c), (c - s * 1.12, c + s * 0.44)], fill=(224, 242, 254, 180), width=3)
        drw.rectangle((c - s * 1.24, c - s * 0.09, c - s * 0.88, c + s * 0.09), fill=(56, 189, 248, 125))
        # Stern cruciform stabilizers
        drw.polygon([(c - s * 0.72, c - s * 0.30), (c - s * 0.96, c - s * 0.24), (c - s * 0.96, c + s * 0.24), (c - s * 0.72, c + s * 0.30)], fill=(30, 41, 59, 255), outline=(148, 163, 184, 210), width=2)
        # Main teardrop dark charcoal-navy pressure hull
        hull = [
            (c + s * 1.02, c),
            (c + s * 0.78, c - s * 0.20),
            (c + s * 0.18, c - s * 0.25),
            (c - s * 0.70, c - s * 0.17),
            (c - s * 0.96, c - s * 0.05),
            (c - s * 0.96, c + s * 0.05),
            (c - s * 0.70, c + s * 0.17),
            (c + s * 0.18, c + s * 0.25),
            (c + s * 0.78, c + s * 0.20),
        ]
        drw.polygon(hull, fill=(24, 34, 48, 255), outline=(148, 163, 184, 230), width=2)
        # Subtle specular deck ridge
        drw.line([(c - s * 0.62, c), (c + s * 0.82, c)], fill=(71, 85, 105, 225), width=max(4, round(s * 0.12)))
        # Sail (conning tower) + bow fairwater dive planes
        drw.rounded_rectangle((c + s * 0.28, c - s * 0.26, c + s * 0.42, c + s * 0.26), radius=3, fill=(51, 65, 85, 255), outline=(226, 232, 240, 210), width=1)
        drw.rounded_rectangle((c + s * 0.08, c - s * 0.10, c + s * 0.56, c + s * 0.10), radius=6, fill=(51, 65, 85, 255), outline=(226, 232, 240, 235), width=2)
        drw.ellipse((c + s * 0.24, c - s * 0.04, c + s * 0.38, c + s * 0.04), fill=(56, 189, 248, 235))
    elif kind == "xe_may":
        is_directional = True
        drw.rounded_rectangle((c - s * 0.85, c - s * 0.24, c + s * 0.85, c + s * 0.24), radius=8, fill=(239, 68, 68, 255), outline=(255, 255, 255, 220), width=3)
        drw.line([(c + s * 0.45, c - s * 0.42), (c + s * 0.45, c + s * 0.42)], fill=(203, 213, 225, 255), width=4)
    elif kind == "may_xuc":
        is_directional = True
        drw.rectangle((c - s * 0.7, c - s * 0.45, c + s * 0.3, c + s * 0.45), fill=(245, 158, 11, 255), outline=(30, 41, 59, 255), width=3)
        drw.line([(c + s * 0.2, c), (c + s * 0.85, c - s * 0.42), (c + s * 1.05, c + s * 0.25)], fill=(250, 204, 21, 255), width=max(5, round(s * 0.14)))
    elif kind in {"tau_cao_toc", "du_thuyen"}:
        is_directional = True
        hull = [(c + s * 1.05, c), (c + s * 0.35, c + s * 0.42), (c - s * 0.95, c + s * 0.34), (c - s * 0.95, c - s * 0.34), (c + s * 0.35, c - s * 0.42)]
        drw.polygon(hull, fill=(248, 250, 252, 255), outline=(56, 189, 248, 240), width=3)
        drw.rectangle((c - s * 0.35, c - s * 0.18, c + s * 0.25, c + s * 0.18), fill=(56, 189, 248, 235))
    elif kind == "thung_dau":
        drw.rounded_rectangle((c - s * 0.55, c - s * 0.85, c + s * 0.55, c + s * 0.85), radius=10, fill=(217, 119, 6, 255), outline=(254, 240, 138, 255), width=3)
        drw.line([(c - s * 0.55, c - s * 0.25), (c + s * 0.55, c - s * 0.25)], fill=(17, 24, 39, 230), width=4)
        drw.line([(c - s * 0.55, c + s * 0.25), (c + s * 0.55, c + s * 0.25)], fill=(17, 24, 39, 230), width=4)
    elif kind == "bieu_do_cot":
        for bi, hmul in enumerate((0.45, 0.75, 1.05)):
            bx0 = c - s * 0.75 + bi * s * 0.55
            drw.rectangle((bx0, c + s * 0.65 - s * hmul, bx0 + s * 0.40, c + s * 0.65), fill=(56 if bi < 2 else 250, 189 if bi < 2 else 204, 248 if bi < 2 else 21, 255), outline=(255, 255, 255, 200), width=2)
    elif kind == "mui_ten_tang_giam":
        drw.polygon([(c, c - s), (c + s * 0.7, c - s * 0.15), (c + s * 0.25, c - s * 0.15), (c + s * 0.25, c + s * 0.9), (c - s * 0.25, c + s * 0.9), (c - s * 0.25, c - s * 0.15), (c - s * 0.7, c - s * 0.15)], fill=(34, 197, 94, 255), outline=(255, 255, 255, 220), width=2)
    elif kind == "bao_tien":
        drw.ellipse((c - s * 0.65, c - s * 0.40, c + s * 0.65, c + s * 0.88), fill=(250, 204, 21, 255), outline=(180, 83, 9, 255), width=3)
        drw.rectangle((c - s * 0.25, c - s * 0.72, c + s * 0.25, c - s * 0.35), fill=(245, 158, 11, 255))
    elif kind == "la_ban":
        drw.ellipse((c - s * 0.85, c - s * 0.85, c + s * 0.85, c + s * 0.85), fill=(15, 23, 38, 245), outline=(250, 204, 21, 255), width=4)
        drw.polygon([(c, c - s * 0.7), (c + s * 0.2, c), (c, c + s * 0.7), (c - s * 0.2, c)], fill=(239, 68, 68, 255))
    elif kind == "bien_canh_bao":
        drw.polygon([(c, c - s * 0.9), (c + s * 0.88, c + s * 0.72), (c - s * 0.88, c + s * 0.72)], fill=(250, 204, 21, 255), outline=(17, 24, 39, 255), width=4)
        drw.line([(c, c - s * 0.32), (c, c + s * 0.22)], fill=(17, 24, 39, 255), width=6)
        drw.ellipse((c - 5, c + s * 0.36, c + 5, c + s * 0.50), fill=(17, 24, 39, 255))
    elif kind == "pho_do_nat":
        for bx, bw_r, bh_r in ((-0.75, 0.45, 0.75), (-0.15, 0.45, 0.45), (0.35, 0.45, 0.60)):
            drw.polygon([(c + s * bx, c + s * 0.65), (c + s * bx, c - s * bh_r), (c + s * (bx + bw_r), c - s * bh_r * 0.5), (c + s * (bx + bw_r), c + s * 0.65)], fill=(100, 116, 139, 255), outline=(30, 41, 59, 255), width=2)
    elif kind == "vet_nut":
        drw.line([(c - s * 0.9, c - s * 0.4), (c - s * 0.2, c + s * 0.1), (c + s * 0.15, c - s * 0.25), (c + s * 0.9, c + s * 0.5)], fill=(239, 68, 68, 255), width=7)
        drw.line([(c - s * 0.9, c - s * 0.4), (c - s * 0.2, c + s * 0.1), (c + s * 0.15, c - s * 0.25), (c + s * 0.9, c + s * 0.5)], fill=(254, 240, 138, 240), width=3)
    elif kind == "skyline_phac_thao":
        for bi, (bx, bw_r, bh_r) in enumerate(((-0.85, 0.32, 0.65), (-0.42, 0.34, 1.05), (0.02, 0.36, 0.85), (0.45, 0.34, 0.58))):
            drw.rectangle((c + s * bx, c + s * 0.75 - s * bh_r * 1.15, c + s * (bx + bw_r), c + s * 0.75), fill=(30, 41, 59, 235), outline=(56, 189, 248, 245), width=3)
    else:  # may_giong_set sprite fallback
        drw.ellipse((c - s * 0.85, c - s * 0.45, c + s * 0.85, c + s * 0.35), fill=(100, 116, 139, 245), outline=(226, 232, 240, 220), width=2)
        drw.line([(c, c + s * 0.1), (c - s * 0.15, c + s * 0.5), (c + s * 0.1, c + s * 0.5), (c - s * 0.08, c + s * 0.95)], fill=(250, 204, 21, 255), width=6)

    if is_directional and abs(float(heading_deg)) > 0.5:
        im = im.rotate(-float(heading_deg), resample=Image.Resampling.BICUBIC, expand=False)
    return im.resize((size_px, size_px), Image.Resampling.LANCZOS)


def load_custom_3d_file(
    model_path: str | Path,
    *,
    size_px: int = 128,
    heading_deg: float = 35.0,
    tilt_deg: float = 32.0,
    base_rgb: tuple[int, int, int] = (203, 213, 225),
    bank_deg: float = 0.0,
) -> Image.Image | None:
    """PRO MAX 'Them file 3D (GLB · FBX · OBJ)': load & rasterize a user-supplied 3D model after non-human check."""
    p = Path(model_path)
    assert_non_human_asset(str(p))
    if p.suffix.lower() not in SUPPORTED_3D_EXTENSIONS or not p.is_file():
        return None
    return rasterize_3d_mesh_sprite(p, size_px=size_px, heading_deg=heading_deg, tilt_deg=tilt_deg, base_rgb=base_rgb, bank_deg=bank_deg)


def _tight_crop_alpha_square(im: Image.Image, pad_frac: float = 0.08) -> Image.Image:
    """Symmetrically tight-crop transparent padding around object center so 16-dir/4-view sprites look crisp & full-sized."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba)
    ys, xs = np.nonzero(arr[..., 3] > 12)
    if len(xs) < 6 or len(ys) < 6:
        return rgba
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    side = max(x1 - x0, y1 - y0)
    pad = max(2, round(side * pad_frac))
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    half = side * 0.5 + pad
    cropped = rgba.crop((max(0, round(cx - half)), max(0, round(cy - half)), min(rgba.width, round(cx + half)), min(rgba.height, round(cy + half))))
    sq_side = max(cropped.width, cropped.height, 8)
    out = Image.new("RGBA", (sq_side, sq_side), (0, 0, 0, 0))
    out.paste(cropped, ((sq_side - cropped.width) // 2, (sq_side - cropped.height) // 2))
    return out


def _fit_native_sprite(source: Image.Image, size_px: int) -> Image.Image:
    """Contain at native density; transparent padding never magnifies raster pixels."""
    side = max(1, int(size_px))
    ratio = min(1.0, side / source.width, side / source.height)
    fitted = source.convert("RGBA").resize(
        (max(1, round(source.width * ratio)), max(1, round(source.height * ratio))),
        Image.Resampling.LANCZOS,
    )
    result = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    result.alpha_composite(fitted, ((side - fitted.width) // 2, (side - fitted.height) // 2))
    return result


def _sample_16dir_cell(
    sheet: Image.Image,
    heading_deg: float,
    size_px: int,
    *,
    nose_zero_deg: float = 270.0,
) -> Image.Image:
    """Select closest cell in a 4x4 16-direction sheet and apply exact residual tangent rotation."""
    rel_deg = (float(heading_deg) - float(nose_zero_deg)) % 360.0
    cell_idx = int(round(rel_deg / 22.5)) % 16
    cell_nose = (float(nose_zero_deg) + cell_idx * 22.5) % 360.0
    rem_deg = ((float(heading_deg) - cell_nose + 180.0) % 360.0) - 180.0
    cw = max(64, sheet.width // 4)
    cx_i, cy_i = (cell_idx % 4) * cw, (cell_idx // 4) * cw
    cell = sheet.crop((cx_i, cy_i, cx_i + cw, cy_i + cw))
    if abs(rem_deg) > 0.4:
        cell = cell.rotate(-rem_deg, resample=Image.Resampling.BICUBIC, expand=True)
    cell = _tight_crop_alpha_square(cell, pad_frac=0.08)
    return _fit_native_sprite(cell, size_px)


def _sample_mapeffect_sprite_sheet(
    me_spr_name: str,
    heading_deg: float,
    size_px: int,
) -> Image.Image | None:
    """Crop and anti-alias a single directional or 4-view angle from a cloned MapEffect sprite sheet."""
    me_spr_p = LOCAL_MAPEFFECT_SPRITES_DIR / me_spr_name
    if not me_spr_p.is_file():
        return None
    with Image.open(me_spr_p) as raw_sh:
        sheet = raw_sh.convert("RGBA")
    if "_16dir" in me_spr_name:
        nose_zero = _16DIR_NOSE_ZERO_DEG.get(me_spr_name, 180.0)
        return _sample_16dir_cell(sheet, heading_deg, size_px, nose_zero_deg=nose_zero)
    if "_4view" in me_spr_name:
        v_idx = int(round((heading_deg % 360.0) / 90.0)) % 4
        cw = max(64, sheet.width // 2)
        vx0, vy0 = (v_idx % 2) * cw, (v_idx // 2) * cw
        cell = _tight_crop_alpha_square(sheet.crop((vx0, vy0, vx0 + cw, vy0 + cw)), pad_frac=0.06)
        return _fit_native_sprite(cell, size_px)
    return _fit_native_sprite(sheet, size_px)


def _lift_dark_3d_sprite_contrast(im: Image.Image) -> Image.Image:
    """Lift ultra-dark opaque sprite RGB so armor & silhouettes pop cleanly over dark satellite terrain."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32).copy()
    mask = arr[..., 3] > 20.0
    if not np.any(mask):
        return rgba
    rgb = arr[mask, :3]
    mean_luma = float(np.mean(0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]))
    if mean_luma >= 52.0:
        return rgba
    arr[mask, :3] = np.clip(((rgb / 255.0) ** 0.58) * 215.0 + 26.0, 0.0, 255.0)
    arr[~mask, :3] = 0.0
    return Image.fromarray(arr.astype(np.uint8))


def _load_mapeffect_object_png(filename: str, size_px: int, *, crack_rim: bool = False) -> Image.Image | None:
    obj_p = LOCAL_MAPEFFECT_OBJECTS_DIR / filename
    if not obj_p.is_file():
        return None
    with Image.open(obj_p) as raw_im:
        sq = _tight_crop_alpha_square(raw_im.convert("RGBA"), pad_frac=0.06)
    out = _fit_native_sprite(sq, size_px)
    if crack_rim:
        # Preserve authentic fissure texture while adding subtle sunlit sandstone relief on edges
        alpha_m = out.split()[3]
        edge_halo = alpha_m.filter(ImageFilter.MaxFilter(5))
        rim_im = Image.new("RGBA", out.size, (251, 191, 36, 0))
        rim_im.putalpha(edge_halo.point(lambda v: round(v * 0.48)))
        rim_im.alpha_composite(out)
        return rim_im
    return out


def resolve_3d_object_sprite(
    asset_id: str,
    *,
    heading_deg: float = 0.0,
    tilt_deg: float = 35.0,
    size_px: int = 96,
    model_path: str | None = None,
    bank_deg: float = 0.0,
) -> Image.Image:
    """Resolve a non-human 3D sprite from imported local meshes (.glb/.fbx/.obj), sprites, or procedural 3D."""
    assert_non_human_asset(asset_id)
    if model_path:
        mesh_im = load_custom_3d_file(model_path, size_px=size_px, heading_deg=heading_deg, tilt_deg=tilt_deg, bank_deg=bank_deg)
        if mesh_im is not None:
            return _lift_dark_3d_sprite_contrast(mesh_im)

    slug_key = asset_id.strip().lower()
    spec = _lookup_3d_spec(slug_key)
    # Prefer actual geometry at the current continuous bearing over directional atlases.
    model_slug = str((spec or {}).get("glb") or slug_key)
    for base_dir in (LOCAL_MAPEFFECT_MODELS_DIR, REPO_3D_MODELS_DIR):
        candidate = base_dir / f"{model_slug}.glb"
        if candidate.is_file():
            mesh_image = rasterize_3d_mesh_sprite(candidate, size_px=size_px,
                                                heading_deg=heading_deg, tilt_deg=tilt_deg, bank_deg=bank_deg)
            if mesh_image is not None:
                return _lift_dark_3d_sprite_contrast(mesh_image)
    if spec is None:
        # Check cloned MapEffect PNG objects & Blender sprites (_16dir / _4view) by exact slug FIRST
        direct_obj = _load_mapeffect_object_png(f"{slug_key}.png", max(48, size_px), crack_rim="crackwall" in slug_key)
        if direct_obj is not None:
            return direct_obj
        for suf in ("_16dir.png", "_4view.png"):
            direct_spr = _sample_mapeffect_sprite_sheet(f"{slug_key}{suf}", heading_deg, max(64, size_px))
            if direct_spr is not None:
                return _lift_dark_3d_sprite_contrast(direct_spr)
        for base_dir in (LOCAL_MAPEFFECT_MODELS_DIR, REPO_3D_MODELS_DIR):
            for ext in SUPPORTED_3D_EXTENSIONS:
                cand_m = base_dir / f"{slug_key}{ext}"
                if cand_m.is_file():
                    mesh_im = rasterize_3d_mesh_sprite(cand_m, size_px=max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)
                    if mesh_im is not None:
                        return _lift_dark_3d_sprite_contrast(mesh_im)
        return _render_procedural_3d_sprite(asset_id, max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)

    # 1. Check real cloned MapEffect Blender-rendered sprite sheets & /assets/objects/ PNGs FIRST
    me_obj_name = str(spec.get("mapeffect_object") or "")
    if me_obj_name:
        obj_im = _load_mapeffect_object_png(me_obj_name, max(48, size_px), crack_rim="crackwall" in me_obj_name)
        if obj_im is not None:
            return obj_im
    me_spr_name = str(spec.get("mapeffect_sprite") or "")
    st_type = str(spec.get("sheet_type") or "")
    if me_spr_name:
        sampled = _sample_mapeffect_sprite_sheet(me_spr_name, heading_deg, size_px)
        if sampled is not None:
            return _lift_dark_3d_sprite_contrast(sampled)

    # 2. High-craft Blender 5.3 16-heading or 4-view sprite sheet in assets/3d/sprites/
    spr_id = str(spec.get("sprite") or "")
    if spr_id and st_type == "16dir":
        sheet = _load_blocky_sprite_sheet(f"{spr_id}_16dir.png")
        if sheet is not None:
            nose_zero = _16DIR_NOSE_ZERO_DEG.get(f"{spr_id}_16dir.png", 270.0)
            cell = _sample_16dir_cell(sheet, heading_deg, size_px, nose_zero_deg=nose_zero)
            if spec.get("tint"):
                tr, tg, tb = spec["tint"]
                arr = np.asarray(cell, dtype=np.float32).copy()
                a_mask = arr[..., 3] > 8.0
                arr[a_mask, 0] = np.clip(arr[a_mask, 0] * 0.86 + tr * 0.22 + 22.0, 0, 255)
                arr[a_mask, 1] = np.clip(arr[a_mask, 1] * 0.86 + tg * 0.22 + 22.0, 0, 255)
                arr[a_mask, 2] = np.clip(arr[a_mask, 2] * 0.86 + tb * 0.22 + 22.0, 0, 255)
                arr[~a_mask, :3] = 0.0
                cell = Image.fromarray(arr.astype(np.uint8))
            return _lift_dark_3d_sprite_contrast(cell)
    elif spr_id and st_type == "4view":
        sheet = _load_blocky_sprite_sheet(f"{spr_id}_4view.png")
        if sheet is not None:
            v_idx = int(round((heading_deg % 360.0) / 90.0)) % 4
            cw = max(64, sheet.width // 2)
            vx0, vy0 = (v_idx % 2) * cw, (v_idx // 2) * cw
            cell = _tight_crop_alpha_square(sheet.crop((vx0, vy0, vx0 + cw, vy0 + cw)), pad_frac=0.06)
            return _lift_dark_3d_sprite_contrast(_fit_native_sprite(cell, size_px))

    # 3. Direct repo / local mapeffect .glb fallback when mapped
    for base_m in (LOCAL_MAPEFFECT_MODELS_DIR, REPO_3D_MODELS_DIR):
        if spec.get("glb"):
            gpath = base_m / f"{spec['glb']}.glb"
            if gpath.is_file():
                mesh_im = rasterize_3d_mesh_sprite(gpath, size_px=max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)
                if mesh_im is not None:
                    return _lift_dark_3d_sprite_contrast(mesh_im)

    # 4. Crisp native procedural 2x SSAA 3D sprite
    return _render_procedural_3d_sprite(asset_id, max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)


def _subpixel_composite(dst_layer: Image.Image, spr: Image.Image, cx: float, cy: float) -> None:
    """Sub-pixel bilinear translation compositing eliminating 1px integer jitter."""
    fx0 = float(cx) - spr.width * 0.5
    fy0 = float(cy) - spr.height * 0.5
    ix0 = math.floor(fx0)
    iy0 = math.floor(fy0)
    dx = fx0 - ix0
    dy = fy0 - iy0
    sw, sh = spr.width + 2, spr.height + 2
    src_np = np.zeros((sh, sw, 4), dtype=np.uint8)
    src_np[1 : 1 + spr.height, 1 : 1 + spr.width] = np.asarray(spr.convert("RGBA"))
    mat = np.float32([[1.0, 0.0, dx - 1.0], [0.0, 1.0, dy - 1.0]])
    shifted = cv2.warpAffine(src_np, mat, (sw, sh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    shifted_im = Image.fromarray(shifted)
    tmp = Image.new("RGBA", dst_layer.size, (0, 0, 0, 0))
    tmp.paste(shifted_im, (ix0, iy0))
    dst_layer.alpha_composite(tmp)


def composite_sprite_with_sun_shadow(
    target_layer: Image.Image,
    sprite: Image.Image,
    cx: float,
    cy: float,
    *,
    alpha_mul: float = 1.0,
    altitude: float = 0.0,
    sun_azimuth_deg: float = SUN_SHADOW_AZIMUTH_DEG,
    rim_glow: bool = False,
    shadow_offset_px: tuple[float, float] | None = None,
) -> None:
    """Render sun_directional_shadow onto ground under object then sub-pixel composite centered sprite."""
    spr = sprite.convert("RGBA")
    if alpha_mul < 0.995:
        r, g, b, a = spr.split()
        spr = Image.merge("RGBA", (r, g, b, a.point(lambda v: round(v * clamp01(alpha_mul)))))
    dim = max(spr.width, spr.height)
    scale_res = max(0.75, float(target_layer.width) / 540.0)
    if float(altitude) >= 0.4:
        dist = max(18.0, min(24.0, dim * 0.30)) * scale_res
        rim_glow = True
    else:
        dist = max(6.0, dim * (0.09 + 0.14 * clamp01(altitude)))
    s_rad = math.radians(sun_azimuth_deg)
    dx_s = math.cos(s_rad) * dist
    dy_s = math.sin(s_rad) * dist * 0.86
    if shadow_offset_px is not None:
        dx_s, dy_s = shadow_offset_px

    sh_alpha = spr.split()[3].point(lambda v: round(v * (0.44 if altitude < 0.2 else 0.34)))
    sh_im = Image.merge("RGBA", (
        Image.new("L", spr.size, 4),
        Image.new("L", spr.size, 8),
        Image.new("L", spr.size, 18),
        sh_alpha,
    )).filter(ImageFilter.GaussianBlur(radius=max(1.8, dim * (0.060 if altitude >= 0.4 else 0.042))))

    _subpixel_composite(target_layer, sh_im, cx + dx_s, cy + dy_s)
    if rim_glow:
        raw_a = spr.split()[3]
        dilate_k = 7 if scale_res >= 1.5 else 5
        dilated = raw_a.filter(ImageFilter.MaxFilter(dilate_k))
        rim_a = ImageChops.subtract(dilated, raw_a).filter(ImageFilter.GaussianBlur(radius=1.2))
        if float(altitude) < 0.4:
            rc_r, rc_g, rc_b = 254, 243, 199
        else:
            rc_r, rc_g, rc_b = 240, 249, 255
        rim_im = Image.merge("RGBA", (
            Image.new("L", spr.size, rc_r),
            Image.new("L", spr.size, rc_g),
            Image.new("L", spr.size, rc_b),
            rim_a.point(lambda v: min(255, round(min(255, v * 1.65) * 0.76))),
        ))
        _subpixel_composite(target_layer, rim_im, cx, cy)
    _subpixel_composite(target_layer, spr, cx, cy)


def evaluate_polyline_screen_pose(
    spts: list[tuple[float, float]],
    u: float,
    *,
    du: float = 0.022,
) -> tuple[float, float, float]:
    """Evaluate position (sx, sy) and 3-window smoothed screen-space tangent bearing along a polyline."""
    if len(spts) < 2:
        p0 = spts[0] if spts else (0.0, 0.0)
        return float(p0[0]), float(p0[1]), 0.0

    # Smooth cumulative arc-length parameterization so curved arcs steer continuously without sudden angle jumps
    seg_lens: list[float] = []
    cum: list[float] = [0.0]
    for p_a, p_b in zip(spts[:-1], spts[1:]):
        ln = max(1e-4, math.hypot(float(p_b[0]) - float(p_a[0]), float(p_b[1]) - float(p_a[1])))
        seg_lens.append(ln)
        cum.append(cum[-1] + ln)
    tot = max(1e-4, cum[-1])

    def _pt_at(t_val: float) -> tuple[float, float]:
        t_c = clamp01(t_val)
        d_tgt = t_c * tot
        for i in range(len(seg_lens)):
            if d_tgt <= cum[i + 1] or i == len(seg_lens) - 1:
                lf = (d_tgt - cum[i]) / max(1e-4, seg_lens[i])
                return (
                    float(spts[i][0]) + (float(spts[i + 1][0]) - float(spts[i][0])) * lf,
                    float(spts[i][1]) + (float(spts[i + 1][1]) - float(spts[i][1])) * lf,
                )
        return float(spts[-1][0]), float(spts[-1][1])

    u_c = clamp01(u)
    sx, sy = _pt_at(u_c)
    u_a = max(0.0, u_c - du)
    u_b = min(1.0, u_c + du)
    if u_b - u_a < 1e-4:
        u_a, u_b = 0.0, 1.0
    p_back = _pt_at(u_a)
    p_fwd = _pt_at(u_b)
    p_mid_prev = _pt_at(max(0.0, u_c - du * 0.5))
    p_mid_next = _pt_at(min(1.0, u_c + du * 0.5))
    dx = 0.5 * ((p_fwd[0] - p_back[0]) + 2.0 * (p_mid_next[0] - p_mid_prev[0]))
    dy = 0.5 * ((p_fwd[1] - p_back[1]) + 2.0 * (p_mid_next[1] - p_mid_prev[1]))
    if math.hypot(dx, dy) <= 1e-5:
        dx = float(spts[-1][0]) - float(spts[0][0])
        dy = float(spts[-1][1]) - float(spts[0][1])
    return sx, sy, math.degrees(math.atan2(dy, dx))


def _zoom_scale_factor(cur_zoom: float) -> float:
    return max(0.68, min(1.38, 0.72 + (float(cur_zoom) - 3.0) * 0.055))


ASSET_SIZE_LOCK_BOUNDS: dict[str, dict[str, tuple[float, float, float]]] = {
    # category -> {"mid": (min, default, max) for zoom < 12.5, "close": (min, default, max) for zoom >= 12.5}
    "moving_vehicle": {
        "mid": (0.06, 0.078, 0.09),
        "close": (0.08, 0.092, 0.11),
    },
    "building_3d": {
        "mid": (0.07, 0.090, 0.11),
        "close": (0.11, 0.145, 0.18),
    },
    "pin_icon": {
        "mid": (0.06, 0.070, 0.08),
        "close": (0.07, 0.080, 0.09),
    },
    "card": {
        "mid": (0.34, 0.380, 0.42),
        "close": (0.36, 0.390, 0.44),
    },
    "stamp": {
        "mid": (0.34, 0.355, 0.42),
        "close": (0.34, 0.365, 0.44),
    },
}


def clamp_asset_size_ratio(
    category: str,
    requested_ratio: float | None,
    cur_zoom: float = 11.0,
) -> float:
    """Clamp asset width ratio (% of frame width W) to VEBAY V23.6.2 ASSET_SIZE_LOCK bounds."""
    cat_tbl = ASSET_SIZE_LOCK_BOUNDS.get(str(category or "moving_vehicle").strip().lower(), ASSET_SIZE_LOCK_BOUNDS["moving_vehicle"])
    # Match resolve_entity_scale [11.5, 12.5] continuity window: smooth across boundary, exact at close zoom >= 12.5.
    blend = smoothstep(float(cur_zoom) - 11.5)
    lo, dflt, hi = tuple(a + (b - a) * blend for a, b in zip(cat_tbl["mid"], cat_tbl["close"]))
    if requested_ratio is None or float(requested_ratio) <= 0.0:
        return dflt
    return max(lo, min(hi, float(requested_ratio)))


SECONDARY_DISCLOSURE_PILL_LABELS: frozenset[str] = frozenset({
    "KÝ HIỆU ĐỊNH VỊ",
    "MÔ HÌNH 3D MINH HỌA",
    "MÔ HÌNH MINH HỌA",
    "PHÓNG ĐẠI HIỂN THỊ",
})


def render_moving_objects_3d_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    objects_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    cur_zoom: float = 8.0,
    tilt_deg: float = 35.0,
    visible_fn: Callable[[float, float], bool] | None = None,
    route_poses: list[dict[str, Any]] | None = None,
    shot_dur_s: float = 5.0,
    suppress_secondary_disclosure_pills: bool = False,
    out_object_boxes: list[tuple[int, int, int, int]] | None = None,
) -> None:
    """Render L4 non-human moving/stationary 3D objects with sun_directional_shadow & route-tangent heading."""
    safe_objs = filter_non_human_assets(list(objects_cfg or []))
    if not safe_objs and not route_poses:
        return
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def _draw_one(
        asset_id: str,
        sx: float,
        sy: float,
        hdg_deg: float,
        alpha_u: float,
        *,
        scale_ratio: float | None = None,
        is_stationary: bool = False,
        model_path: str | None = None,
        rim_glow: bool = False,
        entity: dict | None = None,
        lonlat: tuple[float, float] | None = None,
        bank_deg: float = 0.0,
    ) -> None:
        entity = entity or {}
        if entity_context_errors(entity):
            return
        if entity.get("schematic") and cur_zoom >= 12.5:
            return
        spec = _lookup_3d_spec(asset_id) or {}
        alt = float(spec.get("alt", 0.0))
        lon, lat = lonlat or (0.0, 0.0)
        sizing = resolve_entity_scale(zoom=cur_zoom, latitude=lat, longitude=lon,
                                      frame_width=w, physical_span_m=entity.get("physical_span_m"),
                                      project_fn=project_fn if lonlat is not None else None)
        # Mesh normalization uses 80% of its square texture for the longest axis.
        target_px = max(16, round(sizing.size_px / .8))
        if target_px > max(w, h) * 2:
            raise ValueError("entity footprint exceeds frame: verify dimensions and camera")
        spr = resolve_3d_object_sprite(asset_id, heading_deg=hdg_deg, tilt_deg=sizing.elevation_deg,
                                       size_px=target_px, model_path=model_path,
                                       bank_deg=bank_deg if spec.get("aircraft_class") else 0.0)
        # Legacy sprite/procedural fallbacks must obey the resolved size too.
        if max(spr.size) > target_px:
            spr.thumbnail((target_px, target_px), Image.Resampling.LANCZOS)
        altitude_m = max(0.0, float(entity.get("altitude_m") or 0.0))
        if altitude_m and sizing.mode == "physical":
            distance = altitude_m / sizing.meters_per_pixel / math.tan(math.radians(45))
            shadow_offset = (math.cos(math.radians(SUN_SHADOW_AZIMUTH_DEG)) * distance,
                             math.sin(math.radians(SUN_SHADOW_AZIMUTH_DEG)) * distance)
        elif alt >= .4:
            shadow_offset = (-sizing.size_px * .28, sizing.size_px * .45)
        else:
            shadow_offset = (-max(1.0, w / 1080), max(1.5, w / 720))
        ground_rim = asset_id.strip().lower() in {
            "xe_tang", "tank", "xe-tang", "dai-bac", "hang-rao-bien-gioi",
            "xe-container", "van_tai_da_phuong_thuc",
            "vet_nut", "crackwall", "crackwhite", "pho_do_nat", "ruins", "bien_canh_bao",
        }
        composite_sprite_with_sun_shadow(
            layer, spr, sx, sy, alpha_mul=alpha_u, altitude=alt,
            rim_glow=(bool(rim_glow) or ground_rim),
            shadow_offset_px=shadow_offset,
        )
        if out_object_boxes is not None and alpha_u > .02:
            out_object_boxes.append((
                round(sx - spr.width * 0.5),
                round(sy - spr.height * 0.5),
                round(sx + spr.width * 0.5),
                round(sy + spr.height * 0.5),
            ))
        label = ("MÔ PHỎNG GIẢ ĐỊNH" if entity.get("scenario") == "hypothetical"
                 else str(entity.get("identity_label") or spec.get("identity_label") or sizing.label))
        if suppress_secondary_disclosure_pills and label.strip().upper() in SECONDARY_DISCLOSURE_PILL_LABELS:
            label = ""
        if label and alpha_u > .02:
            # Supersampled captions explicitly distinguish symbols from true scale.
            font = get_font(max(20, round(w * .019) * 2))
            box = font.getbbox(label)
            tw, th = box[2] - box[0] + 24, box[3] - box[1] + 16
            badge = Image.new("RGBA", (tw, th))
            draw = ImageDraw.Draw(badge)
            draw.rounded_rectangle((0, 0, tw - 1, th - 1), radius=8, fill=(8, 16, 28, round(215 * alpha_u)))
            draw.text((12 - box[0], 8 - box[1]), label, font=font, fill=(232, 240, 248, round(255 * alpha_u)))
            badge = badge.resize((max(1, tw // 2), max(1, th // 2)), Image.Resampling.LANCZOS)
            bx = max(badge.width / 2 + 8, min(w - badge.width / 2 - 8, sx))
            by = max(h * .24, min(h * .80, sy + spr.height / 2 + badge.height / 2 + 6))
            _subpixel_composite(layer, badge, bx, by)

    for obj in safe_objs:
        aid = assert_non_human_asset(str(obj.get("asset_id") or obj.get("kind") or "may_bay"))
        delay = float(obj.get("delay", 0.06))
        alpha_u = smoothstep((t_shot - delay) / 0.18)
        if alpha_u <= 0.02:
            continue
        pts = obj.get("points") or obj.get("route")
        bank_deg = 0.0
        if isinstance(pts, list) and len(pts) >= 2:
            dur = max(0.12, float(obj.get("duration", 0.65)))
            u = smoothstep((t_shot - delay) / dur)
            geo = [(float(p[0]), float(p[1])) for p in pts]
            if visible_fn is not None and not all(visible_fn(ln, lt) for ln, lt in geo):
                # Do not fabricate a shortcut by joining points across a hidden
                # section of the globe. A visibility-aware route is required.
                continue
            if len(geo) < 2:
                continue
            spts = [project_fn(ln, lt) for ln, lt in geo]
            sx, sy, tangent_deg = evaluate_polyline_screen_pose(spts, u)
            lon, lat = geo_at_screen_progress(geo, spts, u)
            dt = .10 / max(.1, shot_dur_s)
            ub = smoothstep((t_shot - dt - delay) / dur)
            ua = smoothstep((t_shot + dt - delay) / dur)
            hb = evaluate_polyline_screen_pose(spts, ub)[2]
            ha = evaluate_polyline_screen_pose(spts, ua)[2]
            bank_deg = bank_for_turn(hb, ha, .20)
            if (_lookup_3d_spec(aid) or {}).get("aircraft_class") and not entity_context_errors(obj):
                trail = [evaluate_polyline_screen_pose(spts, max(0.0, u - .10 + .10*k/12))[:2] for k in range(13)]
                glow = Image.new("RGBA", size)
                gd = ImageDraw.Draw(glow)
                gd.line(trail, fill=(130, 205, 240, round(65 * alpha_u)), width=max(2, round(w*.004)), joint="curve")
                layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(max(1, w*.002))))
                ImageDraw.Draw(layer).line(trail, fill=(190, 230, 248, round(100*alpha_u)), width=max(1, round(w*.0013)), joint="curve")
            hdg_deg = float(obj["heading_deg"]) if obj.get("heading_deg") is not None else tangent_deg
        elif "lon" in obj and "lat" in obj:
            lon, lat = float(obj["lon"]), float(obj["lat"])
            if visible_fn is not None and not visible_fn(lon, lat):
                continue
            sx, sy = project_fn(lon, lat)
            hdg_deg = float(obj.get("heading_deg", 0.0))
        else:
            continue
        raw_ratio = obj.get("asset_size_ratio")
        if raw_ratio is None:
            raw_ratio = obj.get("scale_ratio")
        _draw_one(
            aid, sx, sy, hdg_deg, alpha_u,
            scale_ratio=(float(raw_ratio) if raw_ratio is not None else None),
            is_stationary=bool(obj.get("stationary", False)),
            model_path=str(obj.get("model_path") or "") or None,
            rim_glow=bool(obj.get("rim_glow", False)),
            entity=obj, lonlat=(lon, lat), bank_deg=bank_deg,
        )

    # Also auto-attach vehicle heads driven by L3 routes when not explicitly listed in L4
    for rpose in (route_poses or []):
        rv = str(rpose.get("vehicle") or "").strip()
        if not rv or is_blocked_human_asset(rv):
            continue
        hxy = rpose.get("head_xy")
        if hxy:
            _draw_one(rv, float(hxy[0]), float(hxy[1]), float(rpose.get("heading_deg", 0.0)), 1.0,
                      entity={**rpose, "asset_id": rv}, lonlat=rpose.get("head_lonlat"), bank_deg=float(rpose.get("bank_deg") or 0))

    canvas.alpha_composite(layer)
