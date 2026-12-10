"""36 Non-Human Moving Objects & 3D Models (.glb/.obj + Sprites + Sun Shadow + Heading Alignment + Hard Human Block)."""
from __future__ import annotations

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
from ..tokens import ROOT, clamp01, clip_to_safe_rect, resolve_color, safe_rect, smoothstep

LOCAL_MAPEFFECT_MODELS_DIR = ROOT / "assets" / "mapeffect" / "models"
LOCAL_MAPEFFECT_SPRITES_DIR = ROOT / "assets" / "mapeffect" / "sprites"
REPO_3D_MODELS_DIR = ROOT / "assets" / "3d" / "models"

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
    "day_nui_tuyet": {"group": "infra_geo_hazard", "sprite": "vebay_env_iceberg", "sheet_type": "4view", "alt": 0.0},
    "nui_lua": {"group": "infra_geo_hazard", "sprite": "vebay_env_volcano_mountain", "sheet_type": "4view", "alt": 0.0},
    "la_ban": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_compass", "alt": 0.0},
    "bao_tien": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_money_bag", "alt": 0.0},
    "bieu_do_cot": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_bar_3d", "alt": 0.0},
    "mui_ten_tang_giam": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_trend_arrow", "alt": 0.0},
    "may_giong_set": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_storm_cloud", "alt": 0.5},
    "ngon_lua": {"group": "infra_geo_hazard", "sprite": "vebay_fx_explosion_fireball", "sheet_type": "4view", "alt": 0.1},
    "bien_canh_bao": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_warning_sign", "alt": 0.0},
    "pho_do_nat": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_ruins", "alt": 0.0},
    "vet_nut": {"group": "infra_geo_hazard", "sprite": "", "sheet_type": "proc_crack", "alt": 0.0},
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
}


def _lookup_3d_spec(asset_id: str) -> dict[str, Any] | None:
    k = str(asset_id or "").strip().lower()
    return MOVING_3D_CATALOG.get(k) or _MOVING_3D_SLUG_ALIASES.get(k)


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
        candidate = f"{item.get('asset_id', '')} {item.get('kind', '')} {item.get('model_path', '')} {item.get('label', '')}"
        if is_blocked_human_asset(candidate):
            continue
        out.append(item)
    return out


_MESH_CACHE_LOCK = threading.Lock()
_GLB_OBJ_SPRITE_CACHE: dict[tuple[str, int, int, int], Image.Image] = {}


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


def _parse_glb_mesh(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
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
    if not meshes or not accessors or not bviews:
        return None

    def _read_acc(acc_i: int) -> np.ndarray:
        acc = accessors[acc_i]
        bv = bviews[int(acc["bufferView"])]
        start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
        cnt = int(acc["count"])
        ctype = int(acc["componentType"])
        dt_map = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
        n_comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}.get(str(acc.get("type")), 1)
        dtype = dt_map.get(ctype, np.float32)
        item_sz = np.dtype(dtype).itemsize * n_comp
        arr = np.frombuffer(bin_blob, dtype=dtype, count=cnt * n_comp, offset=start)
        return arr.reshape((cnt, n_comp)) if n_comp > 1 else arr

    prim = (meshes[0].get("primitives") or [{}])[0]
    pos_acc = (prim.get("attributes") or {}).get("POSITION")
    if pos_acc is None:
        return None
    verts = _read_acc(int(pos_acc)).astype(np.float32)
    idx_acc = prim.get("indices")
    if idx_acc is not None:
        raw_i = _read_acc(int(idx_acc)).astype(np.int32).reshape(-1)
        faces = raw_i[: (len(raw_i) // 3) * 3].reshape(-1, 3)
    else:
        n_v = (len(verts) // 3) * 3
        faces = np.arange(n_v, dtype=np.int32).reshape(-1, 3)
    return verts, faces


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
def _load_mesh_normalized(model_path_str: str) -> tuple[np.ndarray, np.ndarray] | None:
    p = Path(model_path_str)
    if not p.is_file() or is_blocked_human_asset(model_path_str):
        return None
    ext = p.suffix.lower()
    if ext == ".glb":
        res = _parse_glb_mesh(p)
    elif ext == ".fbx":
        res = _parse_fbx_mesh(p)
    elif ext == ".obj":
        res = _parse_obj_mesh(p)
    else:
        res = None
    if res is None:
        return None
    verts, faces = res
    center = 0.5 * (verts.min(axis=0) + verts.max(axis=0))
    centered = verts - center
    scale = max(1e-4, float(np.max(np.abs(centered))))
    return (centered / scale).astype(np.float32), faces


def rasterize_3d_mesh_sprite(
    model_path: str | Path,
    size_px: int = 128,
    *,
    heading_deg: float = 35.0,
    tilt_deg: float = 32.0,
    base_rgb: tuple[int, int, int] = (203, 213, 225),
) -> Image.Image | None:
    """Headless CPU painter-algorithm rasterizer for local .glb / .obj 3D meshes."""
    p_str = str(Path(model_path).resolve())
    if is_blocked_human_asset(p_str):
        raise ValueError(f"Blocked human 3D model: {p_str}")
    q_hdg = round(float(heading_deg) / 10.0) * 10
    q_tilt = round(float(tilt_deg) / 10.0) * 10
    ckey = (p_str, int(size_px), q_hdg, q_tilt)
    with _MESH_CACHE_LOCK:
        hit = _GLB_OBJ_SPRITE_CACHE.get(ckey)
        if hit is not None:
            return hit.copy()

    mesh = _load_mesh_normalized(p_str)
    if mesh is None:
        return None
    verts, faces = mesh
    if len(faces) > 1600:
        faces = faces[:: max(1, len(faces) // 1600)]

    yaw = math.radians(q_hdg)
    pit = math.radians(q_tilt)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pit), math.sin(pit)
    rx = verts[:, 0] * cy - verts[:, 2] * sy
    rz0 = verts[:, 0] * sy + verts[:, 2] * cy
    ry = verts[:, 1] * cp - rz0 * sp
    rz = verts[:, 1] * sp + rz0 * cp

    scale_px = size_px * 0.38
    cx_p = size_px * 0.5
    sx = cx_p + rx * scale_px
    sy_p = cx_p - ry * scale_px

    tri_z = rz[faces].mean(axis=1)
    order = np.argsort(tri_z)

    light_dir = np.array([0.45, 0.72, 0.52], dtype=np.float32)
    light_dir /= float(np.linalg.norm(light_dir))
    r_v = np.stack([rx, ry, rz], axis=-1)

    img = Image.new("RGBA", (size_px, size_px), (0, 0, 0, 0))
    drw = ImageDraw.Draw(img, "RGBA")
    for fi in order:
        f = faces[fi]
        v0, v1, v2 = r_v[f[0]], r_v[f[1]], r_v[f[2]]
        nvec = np.cross(v1 - v0, v2 - v0)
        nlen = float(np.linalg.norm(nvec))
        if nlen <= 1e-6:
            continue
        ndotl = max(0.22, min(1.0, float(abs(np.dot(nvec / nlen, light_dir)))))
        shade = 0.42 + 0.58 * ndotl
        c_tri = (
            max(0, min(255, round(base_rgb[0] * shade))),
            max(0, min(255, round(base_rgb[1] * shade))),
            max(0, min(255, round(base_rgb[2] * shade))),
            255,
        )
        poly = [(float(sx[f[0]]), float(sy_p[f[0]])), (float(sx[f[1]]), float(sy_p[f[1]])), (float(sx[f[2]]), float(sy_p[f[2]]))]
        drw.polygon(poly, fill=c_tri)

    with _MESH_CACHE_LOCK:
        if len(_GLB_OBJ_SPRITE_CACHE) >= 96:
            _GLB_OBJ_SPRITE_CACHE.clear()
        _GLB_OBJ_SPRITE_CACHE[ckey] = img.copy()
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
) -> Image.Image | None:
    """PRO MAX 'Them file 3D (GLB · FBX · OBJ)': load & rasterize a user-supplied 3D model after non-human check."""
    p = Path(model_path)
    assert_non_human_asset(str(p))
    if p.suffix.lower() not in SUPPORTED_3D_EXTENSIONS or not p.is_file():
        return None
    return rasterize_3d_mesh_sprite(p, size_px=size_px, heading_deg=heading_deg, tilt_deg=tilt_deg, base_rgb=base_rgb)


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
    return cell.resize((size_px, size_px), Image.Resampling.LANCZOS)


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
        return cell.resize((size_px, size_px), Image.Resampling.LANCZOS)
    return sheet.resize((size_px, size_px), Image.Resampling.LANCZOS)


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


def resolve_3d_object_sprite(
    asset_id: str,
    *,
    heading_deg: float = 0.0,
    tilt_deg: float = 35.0,
    size_px: int = 96,
    model_path: str | None = None,
) -> Image.Image:
    """Resolve a non-human 3D sprite from imported local meshes (.glb/.fbx/.obj), sprites, or procedural 3D."""
    assert_non_human_asset(asset_id)
    if model_path:
        mesh_im = load_custom_3d_file(model_path, size_px=max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)
        if mesh_im is not None:
            return mesh_im

    slug_key = asset_id.strip().lower()
    spec = _lookup_3d_spec(slug_key)
    if spec is None:
        # Check cloned MapEffect Blender sprites (_16dir / _4view) & local .glb/.obj models by exact slug FIRST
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
                        return mesh_im
        return _render_procedural_3d_sprite(asset_id, max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)

    # 1. Check real cloned MapEffect Blender-rendered sprite sheets FIRST (assets/mapeffect/sprites/)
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
            return _lift_dark_3d_sprite_contrast(cell.resize((size_px, size_px), Image.Resampling.LANCZOS))

    # 3. Direct repo / local mapeffect .glb fallback when mapped
    for base_m in (LOCAL_MAPEFFECT_MODELS_DIR, REPO_3D_MODELS_DIR):
        if spec.get("glb"):
            gpath = base_m / f"{spec['glb']}.glb"
            if gpath.is_file():
                mesh_im = rasterize_3d_mesh_sprite(gpath, size_px=max(64, size_px), heading_deg=heading_deg, tilt_deg=tilt_deg)
                if mesh_im is not None:
                    return mesh_im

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
    shifted_im = Image.fromarray(shifted, "RGBA")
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
    sun_azimuth_deg: float = 48.0,
    rim_glow: bool = False,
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
        "mid": (0.22, 0.280, 0.32),
        "close": (0.22, 0.280, 0.32),
    },
}


def clamp_asset_size_ratio(
    category: str,
    requested_ratio: float | None,
    cur_zoom: float = 11.0,
) -> float:
    """Clamp asset width ratio (% of frame width W) to VEBAY V23.6.2 ASSET_SIZE_LOCK bounds."""
    cat_tbl = ASSET_SIZE_LOCK_BOUNDS.get(str(category or "moving_vehicle").strip().lower(), ASSET_SIZE_LOCK_BOUNDS["moving_vehicle"])
    tier = cat_tbl["close"] if float(cur_zoom) >= 12.5 else cat_tbl["mid"]
    lo, dflt, hi = tier
    if requested_ratio is None or float(requested_ratio) <= 0.0:
        return dflt
    return max(lo, min(hi, float(requested_ratio)))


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
    ) -> None:
        spec = _lookup_3d_spec(asset_id) or {}
        alt = float(spec.get("alt", 0.0))
        cat_lock = "building_3d" if is_stationary else "moving_vehicle"
        eff_ratio = clamp_asset_size_ratio(cat_lock, scale_ratio, cur_zoom)
        target_px = max(24, min(round(w * 0.20), round(w * eff_ratio)))
        spr = resolve_3d_object_sprite(asset_id, heading_deg=hdg_deg, tilt_deg=tilt_deg, size_px=target_px, model_path=model_path)
        ground_rim = asset_id.strip().lower() in {
            "xe_tang", "tank", "xe-tang", "dai-bac", "hang-rao-bien-gioi",
            "xe-container", "van_tai_da_phuong_thuc",
        }
        composite_sprite_with_sun_shadow(
            layer, spr, sx, sy, alpha_mul=alpha_u, altitude=alt,
            rim_glow=(bool(rim_glow) or ground_rim),
        )

    for obj in safe_objs:
        aid = assert_non_human_asset(str(obj.get("asset_id") or obj.get("kind") or "may_bay"))
        delay = float(obj.get("delay", 0.06))
        alpha_u = smoothstep((t_shot - delay) / 0.18)
        if alpha_u <= 0.02:
            continue
        pts = obj.get("points") or obj.get("route")
        if isinstance(pts, list) and len(pts) >= 2:
            dur = max(0.12, float(obj.get("duration", 0.65)))
            u = smoothstep((t_shot - delay) / dur)
            geo = [(float(p[0]), float(p[1])) for p in pts]
            if visible_fn is not None:
                geo = [g for g in geo if visible_fn(g[0], g[1])]
            if len(geo) < 2:
                continue
            spts = [project_fn(ln, lt) for ln, lt in geo]
            sx, sy, tangent_deg = evaluate_polyline_screen_pose(spts, u)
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
        )

    # Also auto-attach vehicle heads driven by L3 routes when not explicitly listed in L4
    for rpose in (route_poses or []):
        rv = str(rpose.get("vehicle") or "").strip()
        if not rv or is_blocked_human_asset(rv):
            continue
        hxy = rpose.get("head_xy")
        if hxy:
            _draw_one(rv, float(hxy[0]), float(hxy[1]), float(rpose.get("heading_deg", 0.0)), 1.0, scale_ratio=None, is_stationary=False)

    canvas.alpha_composite(layer)
