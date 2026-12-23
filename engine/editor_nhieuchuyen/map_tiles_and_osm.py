"""Slippy-tile satellite mosaics (NASA/EOX/Esri), OSM GeoJSON polygons, and 2D route/vehicle overlays."""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import cv2
if hasattr(cv2, "setNumThreads"):
    cv2.setNumThreads(1)
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from engine.script_country_flags import (
    FLAG_ICONS_ROOT,
    LOCAL_FLAGS,
    _download as _download_flag_svg,
    _iso2 as _ne_iso2,
    _license_notice as _write_flag_license,
    _rasterize as _rasterize_flag_svg,
)

from .tokens import (
    clamp01,
    clip_to_safe_rect,
    get_font,
    normalize_render_glyphs,
    quintic_in_out,
    resolve_color,
    safe_rect,
    smoothstep,
)
from .tactical_war_overlays import render_tactical_war_layer

ROOT = Path(__file__).resolve().parents[2]
TILE_CACHE_DIR = ROOT / "cache" / "nc_tiles"
OSM_CACHE_DIR = ROOT / "cache" / "nc_osm"
FLAG_CLUSTER_CACHE_DIR = ROOT / "cache" / "nc_flags"
GLOBAL_FLAGS_DIR = ROOT / "assets" / "flags"
NATURAL_EARTH_COUNTRIES_PATH = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
NATURAL_EARTH_DISPUTED_PATH = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_disputed_areas.geojson"
USER_AGENT = "VEBAY-EditorNhieuChuyen-Map/1.0 (+https://github.com/maithaihuy16102004/stick-man)"
MAX_MERCATOR_LAT = 85.05112878
SINGLE_CANONICAL_MAP_LOCK: bool = True

TILE_PROVIDERS = {
    "nasa_gibs": {
        "url": "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg",
        "license": "NASA EOSDIS Open Data",
        "source_url": "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/1.0.0/WMTSCapabilities.xml",
        "attribution": "NASA Blue Marble",
        "max_zoom": 8,
    },
    "eox_s2": {
        "url": "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2021_3857/default/g/{z}/{y}/{x}.jpg",
        "license": "CC BY 4.0 (EOX Sentinel-2 Cloudless 2021)",
        "source_url": "https://tiles.maps.eox.at/wmts/1.0.0/WMTSCapabilities.xml",
        "attribution": "EOX Sentinel-2",
        "max_zoom": 13,
    },
    "esri_world": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}?blankTile=false",
        "license": "Esri World Imagery Standard Attribution",
        "source_url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer",
        "attribution": "Esri",
        "max_zoom": 17,
    },
}


def lonlat_to_px(lon: float, lat: float, zoom: float, tile_size: int = 256) -> tuple[float, float]:
    clamped_lat = max(-MAX_MERCATOR_LAT, min(MAX_MERCATOR_LAT, float(lat)))
    scale = tile_size * (2.0 ** float(zoom))
    x = (float(lon) + 180.0) / 360.0 * scale
    rad = math.radians(clamped_lat)
    y = (1.0 - math.asinh(math.tan(rad)) / math.pi) / 2.0 * scale
    return x, y


def px_to_lonlat(px: float, py: float, zoom: float, tile_size: int = 256) -> tuple[float, float]:
    scale = tile_size * (2.0 ** float(zoom))
    lon = (float(px) / scale) * 360.0 - 180.0
    n = math.pi - 2.0 * math.pi * (float(py) / scale)
    lat = math.degrees(math.atan(math.sinh(n)))
    return lon, lat


def polygon_screen_centroid(pts: Sequence[tuple[float, float]]) -> tuple[float, float]:
    """Compute exact screen-space polygon centroid (shoelace area-weighted, vertex mean fallback)."""
    n = len(pts)
    if n == 0:
        return (0.0, 0.0)
    if n < 3:
        return (
            sum(float(p[0]) for p in pts) / float(n),
            sum(float(p[1]) for p in pts) / float(n),
        )
    twice_area = 0.0
    cx_acc = 0.0
    cy_acc = 0.0
    for i in range(n):
        x0, y0 = float(pts[i][0]), float(pts[i][1])
        x1, y1 = float(pts[(i + 1) % n][0]), float(pts[(i + 1) % n][1])
        cross = x0 * y1 - x1 * y0
        twice_area += cross
        cx_acc += (x0 + x1) * cross
        cy_acc += (y0 + y1) * cross
    if abs(twice_area) < 1e-3:
        return (
            sum(float(p[0]) for p in pts) / float(n),
            sum(float(p[1]) for p in pts) / float(n),
        )
    inv = 1.0 / (3.0 * twice_area)
    return (cx_acc * inv, cy_acc * inv)


def build_frame_camera_state(
    mode: str,
    size: tuple[int, int],
    *,
    cur_lon: float = 0.0,
    cur_lat: float = 0.0,
    mz: float = 4.0,
    world_cx: float = 0.0,
    world_cy: float = 0.0,
    view_scale: float = 1.0,
    crop_w: float = 0.0,
    crop_h: float = 0.0,
    cur_bearing: float = 0.0,
    cur_tilt: float = 0.0,
    cx_s: float = 0.0,
    cy_s: float = 0.0,
    R: float = 100.0,
    E: Any = None,
    N: Any = None,
    F: Any = None,
    R_EARTH: float = 6371.0,
    tan_half: float = 0.383864,
    C_cam: Any = None,
    Cam_R: Any = None,
    Cam_U: Any = None,
    Cam_F: Any = None,
) -> dict[str, Any]:
    """Build single projection source-of-truth state for all L2-L7 overlays on a frame."""
    w, h = int(size[0]), int(size[1])
    theta = math.radians(float(cur_bearing))
    phi = math.radians(float(cur_tilt))
    return {
        "mode": str(mode),
        "w": w,
        "h": h,
        "cur_lon": float(cur_lon),
        "cur_lat": float(cur_lat),
        "mz": float(mz),
        "world_cx": float(world_cx),
        "world_cy": float(world_cy),
        "view_scale": max(1e-6, float(view_scale)),
        "crop_w": max(1e-5, float(crop_w)),
        "crop_h": max(1e-5, float(crop_h)),
        "rx": math.cos(theta),
        "ry": math.sin(theta),
        "fx": math.sin(theta),
        "fy": -math.cos(theta),
        "cos_p": math.cos(phi),
        "sin_p": math.sin(phi),
        "d_cam": float(h) * 1.35,
        "cx_s": float(cx_s),
        "cy_s": float(cy_s),
        "R": float(R),
        "E": tuple(float(v) for v in E) if E is not None else (1.0, 0.0, 0.0),
        "N": tuple(float(v) for v in N) if N is not None else (0.0, 1.0, 0.0),
        "F": tuple(float(v) for v in F) if F is not None else (0.0, 0.0, 1.0),
        "R_EARTH": float(R_EARTH),
        "tan_half": max(1e-5, float(tan_half)),
        "C_cam": tuple(float(v) for v in C_cam) if C_cam is not None else (0.0, 0.0, 0.0),
        "Cam_R": tuple(float(v) for v in Cam_R) if Cam_R is not None else (1.0, 0.0, 0.0),
        "Cam_U": tuple(float(v) for v in Cam_U) if Cam_U is not None else (0.0, 1.0, 0.0),
        "Cam_F": tuple(float(v) for v in Cam_F) if Cam_F is not None else (0.0, 0.0, 1.0),
    }


def _globe_project_vec_with_state(lon: float, lat: float, st: Mapping[str, Any]) -> tuple[float, float, float]:
    lam = math.radians(float(lon))
    phi = math.radians(float(lat))
    cp = math.cos(phi)
    px_u, py_u, pz_u = cp * math.cos(lam), cp * math.sin(lam), math.sin(phi)
    if st.get("mode") == "globe_orthographic":
        cx, cy, R = float(st["cx_s"]), float(st["cy_s"]), float(st["R"])
        E, N, F = st["E"], st["N"], st["F"]
        return (
            cx + (px_u * E[0] + py_u * E[1] + pz_u * E[2]) * R,
            cy - (px_u * N[0] + py_u * N[1] + pz_u * N[2]) * R,
            px_u * F[0] + py_u * F[1] + pz_u * F[2],
        )
    R_EARTH = float(st["R_EARTH"])
    cx, cy, h = float(st["cx_s"]), float(st["cy_s"]), float(st["h"])
    tan_half = float(st["tan_half"])
    C_cam, Cam_R, Cam_U, Cam_F = st["C_cam"], st["Cam_R"], st["Cam_U"], st["Cam_F"]
    X0, X1, X2 = R_EARTH * px_u, R_EARTH * py_u, R_EARTH * pz_u
    V0, V1, V2 = X0 - C_cam[0], X1 - C_cam[1], X2 - C_cam[2]
    z_c = V0 * Cam_F[0] + V1 * Cam_F[1] + V2 * Cam_F[2]
    vis_score = (X0 * C_cam[0] + X1 * C_cam[1] + X2 * C_cam[2]) - (R_EARTH * R_EARTH * 0.992)
    if z_c <= 10.0:
        return (cx, cy + h * 2.0, -1.0)
    vr = V0 * Cam_R[0] + V1 * Cam_R[1] + V2 * Cam_R[2]
    vu = V0 * Cam_U[0] + V1 * Cam_U[1] + V2 * Cam_U[2]
    sx = cx + (vr / z_c) / tan_half * (h * 0.5)
    sy = cy - (vu / z_c) / tan_half * (h * 0.5)
    return (sx, sy, 1.0 if vis_score >= 0.0 else -1.0)


def project_lonlat_to_frame(lon: float, lat: float, camera_state: Mapping[str, Any]) -> tuple[float, float]:
    """Single projection source-of-truth mapping (lon, lat) -> float (x, y) pixel in the active frame."""
    mode = str(camera_state.get("mode") or "flat_2d")
    if mode in {"globe_orthographic", "globe_perspective"}:
        sx, sy, _ = _globe_project_vec_with_state(lon, lat, camera_state)
        return (sx, sy)
    cur_lon = float(camera_state["cur_lon"])
    mz = float(camera_state["mz"])
    d_lon = ((float(lon) - cur_lon + 540.0) % 360.0) - 180.0
    px_w, py_w = lonlat_to_px(cur_lon + d_lon, lat, mz)
    world_cx = float(camera_state["world_cx"])
    world_cy = float(camera_state["world_cy"])
    if mode == "flat_2d":
        crop_w = float(camera_state["crop_w"])
        crop_h = float(camera_state["crop_h"])
        w = float(camera_state["w"])
        h = float(camera_state["h"])
        sx = (px_w - (world_cx - crop_w * 0.5)) / crop_w * w
        sy = (py_w - (world_cy - crop_h * 0.5)) / crop_h * h
        return (sx, sy)
    view_scale = float(camera_state["view_scale"])
    dx_m = (px_w - world_cx) / view_scale
    dy_m = (py_w - world_cy) / view_scale
    p_g = dx_m * float(camera_state["rx"]) + dy_m * float(camera_state["ry"])
    q_g = dx_m * float(camera_state["fx"]) + dy_m * float(camera_state["fy"])
    d_cam = float(camera_state["d_cam"])
    z_c = max(12.0, q_g * float(camera_state["sin_p"]) + d_cam)
    u_s = (d_cam * p_g) / z_c
    v_s = (d_cam * q_g * float(camera_state["cos_p"])) / z_c
    return (float(camera_state["cx_s"]) + u_s, float(camera_state["cy_s"]) - v_s)


def is_lonlat_visible_in_frame(lon: float, lat: float, camera_state: Mapping[str, Any]) -> bool:
    """Visibility check matching project_lonlat_to_frame for globe horizon culling."""
    mode = str(camera_state.get("mode") or "flat_2d")
    if mode == "globe_orthographic":
        return _globe_project_vec_with_state(lon, lat, camera_state)[2] > -0.02
    if mode == "globe_perspective":
        return _globe_project_vec_with_state(lon, lat, camera_state)[2] > 0.0
    return True


def compute_sovereignty_archipelago_layout(
    arch: Mapping[str, Any],
    project_fn: Callable[[float, float], tuple[float, float]],
    visible_fn: Callable[[float, float], bool] | None,
    size: tuple[int, int],
) -> dict[str, Any] | None:
    """Lock sovereignty archipelago oval & label strictly to the oval's projected screen centroid."""
    w, h = int(size[0]), int(size[1])
    ctr = arch.get("center") or [arch.get("lon", 0.0), arch.get("lat", 0.0)]
    clon, clat = float(ctr[0]), float(ctr[1])
    if visible_fn is not None and not visible_fn(clon, clat):
        return None
    rx_d = float(arch.get("rx_deg", 1.8))
    ry_d = float(arch.get("ry_deg", 1.2))
    oval_pts = [
        project_fn(clon + rx_d * math.cos(ang), clat + ry_d * math.sin(ang))
        for ang in [i * math.tau / 28 for i in range(29)]
        if visible_fn is None or visible_fn(clon + rx_d * math.cos(ang), clat + ry_d * math.sin(ang))
    ]
    if len(oval_pts) < 8:
        return None
    ov_cx, ov_cy = polygon_screen_centroid(oval_pts)
    if ov_cx < -48.0 or ov_cx > w + 48.0 or ov_cy < -48.0 or ov_cy > h + 48.0:
        return None
    ov_x0 = min(p[0] for p in oval_pts)
    ov_x1 = max(p[0] for p in oval_pts)
    ov_y0 = min(p[1] for p in oval_pts)
    ov_y1 = max(p[1] for p in oval_pts)
    ov_w = max(1.0, ov_x1 - ov_x0)
    ov_h = max(1.0, ov_y1 - ov_y0)
    aid = str(arch.get("id") or "")
    raw_lbl = normalize_render_glyphs(
        str(arch.get("label") or arch.get("short_label") or aid.upper())
    )
    if "(Việt Nam)" in raw_lbl:
        lbl_lines = [raw_lbl.replace("(Việt Nam)", "").strip(), "(Việt Nam)"]
    else:
        lbl_lines = [raw_lbl]
    lbl_lines = [ln for ln in lbl_lines if ln]
    return {
        "id": aid,
        "center_lonlat": (clon, clat),
        "oval_pts": oval_pts,
        "centroid": (ov_cx, ov_cy),
        "label_center": (ov_cx, ov_cy),
        "bbox": (ov_x0, ov_y0, ov_x1, ov_y1),
        "ov_w": ov_w,
        "ov_h": ov_h,
        "lbl_lines": lbl_lines,
    }


def _choose_provider_chain(zoom: int, preferred: str = "auto") -> list[str]:
    p = str(preferred or "auto").lower()
    if p == "auto":
        if zoom <= 4:
            chain = ["nasa_gibs", "eox_s2", "esri_world"]
        elif zoom <= 11:
            chain = ["eox_s2", "esri_world", "nasa_gibs"]
        else:
            chain = ["esri_world", "eox_s2"]
    elif p in TILE_PROVIDERS:
        if zoom >= 12 and p in {"eox_s2", "nasa_gibs"}:
            # EOX Sentinel-2 (10m) and NASA GIBS cannot natively resolve street-level z>=12; promote Esri World Imagery
            chain = ["esri_world", p, "eox_s2", "nasa_gibs"]
        elif zoom >= 6 and p == "nasa_gibs":
            chain = ["eox_s2", p, "esri_world"]
        else:
            chain = [p, "eox_s2", "esri_world", "nasa_gibs"]
    else:
        chain = ["eox_s2", "esri_world", "nasa_gibs"]
    return list(dict.fromkeys(chain))


def _is_esri_placeholder_rgb(im: Image.Image) -> bool:
    """Detect Esri neutral light-gray 'Map data not yet available' placeholder tiles."""
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    gray = arr.mean(axis=2)
    chroma = arr.max(axis=2) - arr.min(axis=2)
    p_gray = float(np.mean((gray > 195.0) & (gray < 236.0) & (chroma < 6.0)))
    return p_gray > 0.75 and float(gray.std()) > 2.2


def _fetch_tile_bytes(provider: str, z: int, x: int, y: int) -> bytes:
    spec = TILE_PROVIDERS[provider]
    n_tiles = 2 ** z
    wx = x % n_tiles
    if y < 0 or y >= n_tiles:
        raise ValueError(f"tile y out of range: z={z}, y={y}")
    cache_path = TILE_CACHE_DIR / provider / str(z) / str(wx) / f"{y}.jpg"
    if cache_path.is_file() and cache_path.stat().st_size > 256:
        raw_cached = cache_path.read_bytes()
        try:
            with Image.open(io.BytesIO(raw_cached)) as im_c:
                im_c.load()
                if im_c.size != (256, 256):
                    raise ValueError("invalid_tile_dimensions")
                if provider == "esri_world" and z >= 13 and _is_esri_placeholder_rgb(im_c):
                    raise ValueError("esri_placeholder_tile")
            return raw_cached
        except (OSError, ValueError):
            pass  # Replace only after the fresh response has been validated.
    url = spec["url"].format(z=z, x=wx, y=y)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=18) as resp:
        raw = resp.read()
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        if im.size != (256, 256):
            raise ValueError(f"invalid_tile_dimensions: z={z}, x={wx}, y={y}")
        if provider == "esri_world" and z >= 13 and _is_esri_placeholder_rgb(im):
            raise ValueError(f"esri_placeholder_tile: z={z}, x={wx}, y={y}")
        is_native_raster = raw[:3] == b"\xff\xd8\xff" or raw[:8] == b"\x89PNG\r\n\x1a\n"
        if is_native_raster and len(raw) > 256 and im.mode in {"RGB", "RGBA", "L"}:
            out_bytes = raw
        else:
            rgb = im.convert("RGBA").convert("RGB") if im.mode == "P" else im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=96, subsampling=0)
            out_bytes = buf.getvalue()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp_path.write_bytes(out_bytes)
        tmp_path.replace(cache_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return out_bytes


def fetch_tile(z: int, x: int, y: int, *, preferred_provider: str = "auto") -> tuple[Image.Image, str]:
    n_tiles = 2 ** z
    if y < 0 or y >= n_tiles:
        return Image.new("RGB", (256, 256), (10, 18, 28)), "none"
    wx = x % n_tiles
    if preferred_provider == "esri_world":
        # A requested native mosaic must never cache a rescaled parent as target zoom.
        raw = _fetch_tile_bytes("esri_world", z, wx, y)
        with Image.open(io.BytesIO(raw)) as im:
            return im.convert("RGB"), "esri_world"
    for prov in _choose_provider_chain(z, preferred_provider):
        if z > TILE_PROVIDERS[prov]["max_zoom"]:
            continue
        try:
            raw = _fetch_tile_bytes(prov, z, wx, y)
            with Image.open(io.BytesIO(raw)) as im:
                return (im.convert("RGBA").convert("RGB") if im.mode == "P" else im.convert("RGB")), prov
        except Exception:
            continue
    # Synthesize downsampled fallback from lower zoom tile only if all providers failed at target zoom
    for pz in range(z - 1, -1, -1):
        scale = 2 ** (z - pz)
        px_idx = (wx // scale) % (2 ** pz)
        py_idx = y // scale
        for prov in _choose_provider_chain(pz, preferred_provider):
            if pz > TILE_PROVIDERS[prov]["max_zoom"]:
                continue
            try:
                raw = _fetch_tile_bytes(prov, pz, px_idx, py_idx)
                with Image.open(io.BytesIO(raw)) as im:
                    rgb = im.convert("RGBA").convert("RGB") if im.mode == "P" else im.convert("RGB")
                    cell = 256.0 / scale
                    ox = (wx % scale) * cell
                    oy = (y % scale) * cell
                    crop = rgb.resize((256, 256), resample=Image.Resampling.LANCZOS, box=(ox, oy, ox + cell, oy + cell))
                    return crop, prov
            except Exception:
                continue
    raise RuntimeError(f"All satellite tile providers unavailable for z={z}, x={x}, y={y}")


def _full_hd_planning_size(render_size: tuple[int, int]) -> tuple[int, int]:
    """Always plan imagery resolution at Full-HD master density (1080x1920 or 1920x1080)."""
    rw, rh = (max(1, int(v)) for v in render_size)
    return (max(1080, rw), max(1920, rh)) if rh >= rw else (max(1920, rw), max(1080, rh))


def _camera_params_at_u(spec: dict[str, Any], u: float) -> tuple[float, float, float, float, float]:
    traj_fn = spec.get("trajectory_fn")
    if callable(traj_fn):
        tlon, tlat, tzoom, tbrg, ttilt = traj_fn(clamp01(float(u)))
        return (
            float(tlon),
            max(-85.0, min(85.0, float(tlat))),
            float(tzoom),
            float(tbrg),
            max(0.0, min(55.0, float(ttilt))),
        )
    cam_span = max(0.16, float(spec.get("camera_duration", 0.94)))
    cam_t = quintic_in_out(clamp01(float(u) / cam_span))
    c0_raw = spec.get("center") or [106.7, 10.78]
    c0 = [float(c0_raw[0]), float(c0_raw[1])]
    c1_raw = spec.get("end_center") or c0
    c1 = [float(c1_raw[0]), float(c1_raw[1])]
    z0 = float(spec.get("zoom", 11.2))
    z1 = float(spec.get("end_zoom", z0))
    b0 = float(spec.get("bearing_deg", 0.0))
    b1 = float(spec.get("end_bearing_deg", b0))
    t0 = max(0.0, min(55.0, float(spec.get("tilt_deg", 0.0))))
    t1 = max(0.0, min(55.0, float(spec.get("end_tilt_deg", t0))))
    if c0 == c1 and abs(z1 - z0) < 1e-3 and abs(b1 - b0) < 0.25 and abs(t1 - t0) < 0.25 and bool(spec.get("auto_phase_a_push", True)):
        z1 = z0 + 0.14
    d_lon_c = ((c1[0] - c0[0] + 540.0) % 360.0) - 180.0
    cur_lon = c0[0] + d_lon_c * cam_t
    cur_lat = c0[1] + (c1[1] - c0[1]) * cam_t
    cur_zoom = z0 + (z1 - z0) * cam_t
    d_brg = ((b1 - b0 + 540.0) % 360.0) - 180.0
    cur_bearing = b0 + d_brg * cam_t
    cur_tilt = t0 + (t1 - t0) * cam_t
    return cur_lon, cur_lat, cur_zoom, cur_bearing, cur_tilt


def _frustum_tile_bounds(
    spec: dict[str, Any],
    target_z: int,
    plan_size: tuple[int, int],
    t_range: tuple[float, float] = (0.0, 1.0),
) -> tuple[int, int, int, int]:
    """Project padded 2.5D frustum over t_range into integer Web Mercator tile bounds at target_z."""
    pw, ph = plan_size
    t_a, t_b = float(t_range[0]), float(t_range[1])
    cx_vals = [float(v) for v in (spec.get("cx_range") or [float(spec.get("map_cx", 0.50))])]
    cy_vals = [float(v) for v in (spec.get("cy_range") or [float(spec.get("map_cy", 0.50))])]
    d_cam = float(ph) * 1.35
    world_sz = 256.0 * (2 ** target_z)
    xs_px: list[float] = []
    ys_px: list[float] = []
    steps = 12 if abs(t_b - t_a) < 0.99 else 16
    for i in range(steps + 1):
        u = t_a + (t_b - t_a) * (i / float(steps))
        cur_lon, cur_lat, cur_zoom, cur_bearing, cur_tilt = _camera_params_at_u(spec, u)
        world_cx, world_cy = lonlat_to_px(cur_lon, cur_lat, target_z)
        view_scale = 2.0 ** (target_z - cur_zoom)
        theta = math.radians(cur_bearing)
        rx, ry = math.cos(theta), math.sin(theta)
        fx, fy = math.sin(theta), -math.cos(theta)
        phi = math.radians(min(55.0, max(0.0, cur_tilt)))
        cos_p, sin_p = math.cos(phi), math.sin(phi)
        for cxf in cx_vals:
            cx_s = cxf * pw
            for cyf in cy_vals:
                cy_s = cyf * ph
                for fx_s in (-0.16, 0.50, 1.16):
                    for fy_s in (-0.10, 0.50, 1.12):
                        sx, sy = fx_s * pw, fy_s * ph
                        u_s, v_s = sx - cx_s, cy_s - sy
                        den = max(0.14 * d_cam, d_cam * cos_p - v_s * sin_p)
                        q_g = (d_cam * v_s) / den
                        z_c = q_g * sin_p + d_cam
                        p_g = (u_s * z_c) / d_cam
                        dx_m = p_g * rx + q_g * fx
                        dy_m = p_g * ry + q_g * fy
                        xs_px.append(world_cx + dx_m * view_scale)
                        ys_px.append(world_cy + dy_m * view_scale)
    x_min_px = min(xs_px)
    x_max_px = max(xs_px)
    y_min_px = max(0.0, min(ys_px))
    y_max_px = min(world_sz - 1.0, max(ys_px))
    tx0 = int(math.floor(x_min_px / 256.0)) - 1
    ty0 = max(0, int(math.floor(y_min_px / 256.0)) - 1)
    tx1 = int(math.floor(x_max_px / 256.0)) + 1
    ty1 = min((2 ** target_z) - 1, int(math.floor(y_max_px / 256.0)) + 1)
    return tx0, ty0, max(tx0, tx1), max(ty0, ty1)


def _compute_lod_plan(spec: dict[str, Any], plan_size: tuple[int, int]) -> list[tuple[str, int, tuple[float, float], int, int, int, int]]:
    """Return ordered LOD tiers [(lod_id, zoom, (ta, tb), tx0, ty0, tx1, ty1)] guaranteeing Full-HD texel density."""
    mid = str(spec.get("id") or "default").strip()
    pref = str(spec.get("provider") or "auto").lower()
    single_cap = int(spec.get("_single_lod_cap") or 240)
    all_samples = [(i / 16.0, _camera_params_at_u(spec, i / 16.0)) for i in range(17)]
    terrain_samples = [s for s in all_samples if s[1][2] >= 5.3] or all_samples
    z_samples = [s[1][2] for s in terrain_samples]
    t_plan = (max(0.0, terrain_samples[0][0] - 0.04), min(1.0, terrain_samples[-1][0] + 0.04))
    z_hi_req = max(z_samples)
    max_prov_z = 17 if (pref in {"auto", "eox_s2", "esri_world"} and z_hi_req >= 11.6) else int(TILE_PROVIDERS.get(pref, {"max_zoom": 17})["max_zoom"])

    def _z_for(z_val: float) -> int:
        # V23.5.2: Pre-fetch/oversample tiles at zoom_target + 1 (capped by provider max_zoom)
        return min(max_prov_z, max(2, int(math.ceil(float(z_val) + 1.0 - 1e-6))))

    z_hi = _z_for(z_hi_req)
    b_all = _frustum_tile_bounds(spec, z_hi, plan_size, t_plan)
    cnt_all = (b_all[2] - b_all[0] + 1) * (b_all[3] - b_all[1] + 1)
    if cnt_all <= single_cap:
        return [(mid, z_hi, t_plan, *b_all)]

    z_base = z_hi
    b_base = b_all
    while z_base > 2 and (b_base[2] - b_base[0] + 1) * (b_base[3] - b_base[1] + 1) > single_cap:
        z_base -= 1
        b_base = _frustum_tile_bounds(spec, z_base, plan_size, t_plan)

    tiers: list[tuple[str, int, tuple[float, float], int, int, int, int]] = [(mid, z_base, t_plan, *b_base)]
    if spec.get("_single_lod_cap"):
        return tiers

    z_span = abs(float(z_hi_req) - min(z_samples))
    z_ref = max(2, int(math.ceil(z_hi_req)))
    world_w_ref = 256.0 * (2 ** z_ref)
    ref_pxs = [lonlat_to_px(s[1][0], s[1][1], z_ref) for s in terrain_samples]
    travel_tiles = 0.0
    for (x0_r, y0_r), (x1_r, y1_r) in zip(ref_pxs[:-1], ref_pxs[1:]):
        dx_r = abs(x1_r - x0_r)
        dx_r = min(dx_r, world_w_ref - dx_r)
        travel_tiles += math.hypot(dx_r, y1_r - y0_r) / 256.0
    n_seg_zoom = max(2, min(14 if z_span >= 4.0 else 7, math.ceil(z_span / 0.85) + 1))
    n_seg_lat = min(20, math.ceil(travel_tiles / 5.5) + 1) if travel_tiles > 5.5 else 2
    n_seg = max(n_seg_zoom, n_seg_lat)
    seg_w = 1.0 / n_seg
    child_idx = 1

    def _covered_centers_box(
        sub_a: float,
        sub_b: float,
        z_t: int,
    ) -> tuple[int, int, int, int]:
        n_w = 2 ** z_t
        sub_samps = [(sub_a + (sub_b - sub_a) * (k / 8.0), _camera_params_at_u(spec, sub_a + (sub_b - sub_a) * (k / 8.0))) for k in range(9)]
        t_samps = [s for s in sub_samps if s[1][2] >= 5.5] or sub_samps
        seg_z_min = min(float(s[1][2]) for s in t_samps)
        tilt_max = max(float(s[1][4]) for s in t_samps)
        tilt_mul = 1.0 + 0.42 * math.sin(math.radians(min(55.0, max(0.0, tilt_max))))
        pad_scale = 2.0 ** max(0.0, min(1.2, float(z_t) - seg_z_min))
        if z_t >= 14 and travel_tiles <= 24.0:
            pad_x = max(7, min(14, round(5.2 * pad_scale * tilt_mul)))
            pad_y = max(9, min(16, round(6.8 * pad_scale * tilt_mul)))
        else:
            pad_x = max(6, min(13, round(4.8 * pad_scale * tilt_mul)))
            pad_y = max(8, min(15, round(6.2 * pad_scale * tilt_mul)))
        ctxs: list[int] = []
        ctys: list[int] = []
        for _, (sln, slat, _, _, _) in t_samps:
            px_s, py_s = lonlat_to_px(sln, slat, z_t)
            ctxs.append(int(math.floor(px_s / 256.0)))
            ctys.append(int(math.floor(py_s / 256.0)))
        return (
            min(ctxs) - pad_x,
            max(0, min(ctys) - pad_y),
            max(ctxs) + pad_x,
            min(n_w - 1, max(ctys) + pad_y),
        )

    def _emit_sub_tiers(sub_a: float, sub_b: float, z_t: int, depth: int = 0) -> None:
        nonlocal child_idx
        box = _covered_centers_box(sub_a, sub_b, z_t)
        cnt = (box[2] - box[0] + 1) * (box[3] - box[1] + 1)
        if cnt > 380 and depth < 2:
            sub_mid = 0.5 * (sub_a + sub_b)
            ta_l, tb_l = sub_a, min(1.0, sub_mid + 0.02)
            ta_r, tb_r = max(0.0, sub_mid - 0.02), sub_b
            box_l = _covered_centers_box(ta_l, tb_l, z_t)
            box_r = _covered_centers_box(ta_r, tb_r, z_t)
            cnt_l = (box_l[2] - box_l[0] + 1) * (box_l[3] - box_l[1] + 1)
            cnt_r = (box_r[2] - box_r[0] + 1) * (box_r[3] - box_r[1] + 1)
            if max(cnt_l, cnt_r) < cnt * 0.82:
                _emit_sub_tiers(ta_l, tb_l, z_t, depth + 1)
                _emit_sub_tiers(ta_r, tb_r, z_t, depth + 1)
                return
        tiers.append((f"{mid}__lod{child_idx}", z_t, (round(sub_a, 3), round(sub_b, 3)), *box))
        child_idx += 1

    # Guarantee intermediate bridge LOD tiers whenever zoom climbs >= 2 levels across any trajectory
    z_hi = _z_for(z_hi_req)
    z_gap = z_hi - z_base
    if z_gap >= 2 and z_base + 1 <= max_prov_z:
        if z_gap == 2:
            mid_zs = [z_base + 1]
        elif z_gap == 3:
            mid_zs = [z_base + 1, z_base + 2]
        else:
            step_z = max(2, z_gap // 3)
            mid_zs = sorted({z_base + step_z, z_base + max(step_z + 1, (2 * z_gap) // 3)})
        for z_mid in mid_zs:
            if z_mid <= z_base or z_mid >= z_hi or z_mid > max_prov_z:
                continue
            bridge_tb = (0.0, 0.65)
            b_mid = _frustum_tile_bounds(spec, z_mid, plan_size, bridge_tb)
            if (b_mid[2] - b_mid[0] + 1) * (b_mid[3] - b_mid[1] + 1) > 220:
                b_mid = _covered_centers_box(bridge_tb[0], bridge_tb[1], z_mid)
            if (b_mid[2] - b_mid[0] + 1) * (b_mid[3] - b_mid[1] + 1) <= 360:
                tiers.append((f"{mid}__lod{child_idx}", z_mid, bridge_tb, *b_mid))
                child_idx += 1

    for si in range(n_seg):
        ta = max(0.0, si * seg_w - 0.03)
        tb = min(1.0, (si + 1) * seg_w + 0.03)
        seg_samples = [(ta + (tb - ta) * (k / 8.0), _camera_params_at_u(spec, ta + (tb - ta) * (k / 8.0))) for k in range(9)]
        terrain_seg = [s for s in seg_samples if s[1][2] >= 5.5]
        if not terrain_seg:
            continue
        _, peak_cam = max(terrain_seg, key=lambda item: item[1][2])
        seg_z_max = float(peak_cam[2])
        z_sub = _z_for(seg_z_max)
        if z_sub <= z_base:
            continue
        tb_bounds = _frustum_tile_bounds(spec, z_sub, plan_size, (ta, tb))
        t_cnt = (tb_bounds[2] - tb_bounds[0] + 1) * (tb_bounds[3] - tb_bounds[1] + 1)
        if t_cnt > 225:
            _emit_sub_tiers(ta, tb, z_sub, depth=0)
        else:
            tiers.append((f"{mid}__lod{child_idx}", z_sub, (round(ta, 3), round(tb, 3)), *tb_bounds))
            child_idx += 1

    # Deduplicate and coalesce redundant same-zoom child LODs (e.g. tilted-pan emitting 8-12 identical 55MP mosaics)
    base_sig = (int(tiers[0][1]), int(tiers[0][3]), int(tiers[0][4]), int(tiers[0][5]), int(tiers[0][6]))
    merged_children: list[tuple[int, tuple[float, float], int, int, int, int]] = []
    for _, z_t, (ta_c, tb_c), ax0, ay0, ax1, ay1 in tiers[1:]:
        if (int(z_t), int(ax0), int(ay0), int(ax1), int(ay1)) == base_sig:
            continue
        merged = False
        for idx_m, (mz_m, (m_ta, m_tb), mx0, my0, mx1, my1) in enumerate(merged_children):
            if int(z_t) != mz_m:
                continue
            if (ax0, ay0, ax1, ay1) == (mx0, my0, mx1, my1) and ta_c <= m_tb + 0.16 and m_ta <= tb_c + 0.16:
                merged_children[idx_m] = (mz_m, (round(min(m_ta, ta_c), 3), round(max(m_tb, tb_c), 3)), mx0, my0, mx1, my1)
                merged = True
                break
            ux0, uy0, ux1, uy1 = min(ax0, mx0), min(ay0, my0), max(ax1, mx1), max(ay1, my1)
            cnt_a = (ax1 - ax0 + 1) * (ay1 - ay0 + 1)
            cnt_m = (mx1 - mx0 + 1) * (my1 - my0 + 1)
            cnt_u = (ux1 - ux0 + 1) * (uy1 - uy0 + 1)
            if ta_c <= m_tb + 0.16 and m_ta <= tb_c + 0.16 and cnt_u <= max(cnt_a, cnt_m) * 1.15 and cnt_u <= 1080:
                merged_children[idx_m] = (mz_m, (round(min(m_ta, ta_c), 3), round(max(m_tb, tb_c), 3)), ux0, uy0, ux1, uy1)
                merged = True
                break
        if not merged:
            merged_children.append((int(z_t), (round(float(ta_c), 3), round(float(tb_c), 3)), int(ax0), int(ay0), int(ax1), int(ay1)))

    out_tiers: list[tuple[str, int, tuple[float, float], int, int, int, int]] = [tiers[0]]
    for k_idx, (mz_m, m_iv, mx0, my0, mx1, my1) in enumerate(merged_children, 1):
        out_tiers.append((f"{mid}__lod{k_idx}", mz_m, m_iv, mx0, my0, mx1, my1))
    return out_tiers


def prepare_episode_maps(
    folder: Path,
    map_specs: list[dict[str, Any]],
    osm_specs: list[dict[str, Any]] | None = None,
    *,
    render_size: tuple[int, int] = (1080, 1920),
    cleanup_stale: bool = True,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Build stitched Full-HD multi-LOD satellite mosaics & resolved OSM polygons with provenance."""
    ep_dir = Path(folder)
    tiles_dir = ep_dir / "assets" / "satellite_tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    osm_dir = ep_dir / "assets" / "osm_geo"
    osm_dir.mkdir(parents=True, exist_ok=True)

    plan_size = _full_hd_planning_size(render_size)
    mosaic_meta: dict[str, dict[str, Any]] = {}
    manifest_files: list[dict[str, Any]] = []
    providers_used: set[str] = set()
    grid_mem_cache: dict[tuple[int, int, int, int, int, str], tuple[bytes, int, int, list[str]]] = {}

    def _build_or_reuse_mosaic(
        lod_id: str,
        target_z: int,
        tx0: int,
        ty0: int,
        tx1: int,
        ty1: int,
        pref: str,
        t_interval: tuple[float, float],
    ) -> dict[str, Any]:
        meta_file = tiles_dir / f"map_{lod_id}.meta.json"
        jpg_file = tiles_dir / f"map_{lod_id}.jpg"
        grid_sig = {"z": target_z, "tx0": tx0, "ty0": ty0, "tx1": tx1, "ty1": ty1, "pref": pref, "q": 96, "sub": 0, "v": "fhd_v3"}
        grid_key = (target_z, tx0, ty0, tx1, ty1, pref)
        if pref == "esri_world":
            grid_sig["native_esri"] = True
        rec: dict[str, Any] | None = None
        if jpg_file.is_file() and meta_file.is_file():
            try:
                old_m = json.loads(meta_file.read_text(encoding="utf-8"))
                old_gs = old_m.get("grid_sig") or {}
                sig_match = (
                    old_gs == grid_sig
                    or (
                        pref != "esri_world" and old_gs.get("z") == target_z and old_gs.get("tx0") == tx0 and old_gs.get("ty0") == ty0
                        and old_gs.get("tx1") == tx1 and old_gs.get("ty1") == ty1 and old_gs.get("pref") == pref
                        and old_gs.get("sub") == 0
                    )
                )
                if (
                    sig_match
                    and hashlib.sha256(jpg_file.read_bytes()).hexdigest().lower() == str(old_m.get("sha256", "")).lower()
                ):
                    providers_used.update(old_m.get("providers") or [])
                    new_tr = [float(t_interval[0]), float(t_interval[1])]
                    updated_m = {
                        **old_m,
                        "id": lod_id,
                        "path": jpg_file.name,
                        "meta_path": meta_file.name,
                        "t_range": new_tr,
                    }
                    if old_m.get("t_range") != new_tr or old_m.get("id") != lod_id:
                        meta_bytes_u = json.dumps(updated_m, indent=2, ensure_ascii=False).encode("utf-8")
                        meta_file.write_bytes(meta_bytes_u)
                        updated_m["meta_sha256"] = hashlib.sha256(meta_bytes_u).hexdigest()
                    rec = {**updated_m, "abs_path": str(jpg_file)}
            except (OSError, ValueError):
                rec = None

        if rec is None:
            cached_grid = grid_mem_cache.get(grid_key)
            if cached_grid is not None:
                jpg_bytes, mw_c, mh_c, provs_list = cached_grid
            else:
                cols = tx1 - tx0 + 1
                rows = ty1 - ty0 + 1
                mosaic = Image.new("RGB", (cols * 256, rows * 256), (10, 18, 28))
                tile_provs: set[str] = set()
                n_world = 2 ** target_z
                unique_keys = sorted({(tx % n_world, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)})

                def _dl_one(coord: tuple[int, int]) -> tuple[tuple[int, int], Image.Image, str]:
                    t_im, p_used = fetch_tile(target_z, coord[0], coord[1], preferred_provider=pref)
                    return coord, t_im, p_used

                fetched_map: dict[tuple[int, int], tuple[Image.Image, str]] = {}
                with ThreadPoolExecutor(max_workers=12) as pool:
                    for coord, tile_img, prov in pool.map(_dl_one, unique_keys):
                        fetched_map[coord] = (tile_img, prov)
                        tile_provs.add(prov)
                for tx in range(tx0, tx1 + 1):
                    wx = tx % n_world
                    for ty in range(ty0, ty1 + 1):
                        mosaic.paste(fetched_map[(wx, ty)][0], ((tx - tx0) * 256, (ty - ty0) * 256))
                buf = io.BytesIO()
                mosaic.save(buf, format="JPEG", quality=96, subsampling=0)
                jpg_bytes = buf.getvalue()
                mw_c, mh_c = mosaic.width, mosaic.height
                provs_list = sorted(tile_provs)
                grid_mem_cache[grid_key] = (jpg_bytes, mw_c, mh_c, provs_list)
            jpg_file.write_bytes(jpg_bytes)
            sha = hashlib.sha256(jpg_bytes).hexdigest()
            providers_used.update(provs_list)
            meta = {
                "id": lod_id,
                "path": jpg_file.name,
                "meta_path": meta_file.name,
                "zoom": target_z,
                "tx0": tx0,
                "ty0": ty0,
                "tx1": tx1,
                "ty1": ty1,
                "t_range": [float(t_interval[0]), float(t_interval[1])],
                "width": mw_c,
                "height": mh_c,
                "providers": provs_list,
                "grid_sig": grid_sig,
                "subsampling": "4:4:4",
                "sha256": sha,
            }
            meta_bytes = json.dumps(meta, indent=2, ensure_ascii=False).encode("utf-8")
            meta_file.write_bytes(meta_bytes)
            meta["meta_sha256"] = hashlib.sha256(meta_bytes).hexdigest()
            rec = {**meta, "abs_path": str(jpg_file)}

        p_main = (rec.get("providers") or ["eox_s2"])[0]
        p_info = TILE_PROVIDERS.get(p_main, TILE_PROVIDERS["eox_s2"])
        manifest_files.append({
            "path": jpg_file.name,
            "sha256": rec["sha256"],
            "source_url": p_info["source_url"],
            "license": p_info["license"],
        })
        meta_sha = hashlib.sha256(meta_file.read_bytes()).hexdigest()
        manifest_files.append({
            "path": meta_file.name,
            "sha256": meta_sha,
            "source_url": p_info["source_url"],
            "license": p_info["license"],
        })
        return rec

    for spec in map_specs:
        mid = str(spec.get("id") or "default").strip()
        pref = str(spec.get("provider") or "auto")
        tiers = _compute_lod_plan(spec, plan_size)
        child_ids: list[str] = []
        built_tiers: list[dict[str, Any]] = []
        for lod_id, target_z, t_iv, tx0, ty0, tx1, ty1 in tiers:
            rec = _build_or_reuse_mosaic(lod_id, target_z, tx0, ty0, tx1, ty1, pref, t_iv)
            mosaic_meta[lod_id] = rec
            built_tiers.append(rec)
            if lod_id != mid:
                child_ids.append(lod_id)

        # Verify Full-HD texel-to-pixel ratio across active 2.5D terrain samples
        min_ratio = 99.0
        for s_i in range(17):
            u = s_i / 16.0
            cur_lon, cur_lat, cur_zoom, _, _ = _camera_params_at_u(spec, u)
            if callable(spec.get("trajectory_fn")) and cur_zoom < 5.65:
                continue
            best_z = int(built_tiers[0]["zoom"])
            for tr in built_tiers:
                t_a, t_b = tr.get("t_range", [0.0, 1.0])
                mz_t = int(tr["zoom"])
                px_w, py_w = lonlat_to_px(cur_lon, cur_lat, mz_t)
                in_x = (int(tr["tx0"]) * 256.0) <= px_w <= ((int(tr["tx1"]) + 1) * 256.0)
                in_y = (int(tr["ty0"]) * 256.0) <= py_w <= ((int(tr["ty1"]) + 1) * 256.0)
                if (t_a - 0.02) <= u <= (t_b + 0.02) and in_x and in_y and mz_t > best_z:
                    best_z = mz_t
            min_ratio = min(min_ratio, 2.0 ** (best_z - cur_zoom))

        mosaic_meta[mid]["lod_ids"] = child_ids
        mosaic_meta[mid]["zoom_tiers"] = sorted({int(tr["zoom"]) for tr in built_tiers})
        mosaic_meta[mid]["min_texel_to_pixel_ratio"] = round(min_ratio, 3)
        mosaic_meta[mid]["plan_size"] = list(plan_size)

    active_tile_names = {item["path"] for item in manifest_files}
    if cleanup_stale:
        for stale in tiles_dir.glob("map_*"):
            if stale.is_file() and stale.name not in active_tile_names:
                stale.unlink(missing_ok=True)
    else:
        src_json = tiles_dir / "source.json"
        if src_json.is_file():
            try:
                old_data = json.loads(src_json.read_text(encoding="utf-8"))
                old_files = list(old_data.get("files") or [])
                merged_map = {str(it.get("path") or ""): it for it in old_files if isinstance(it, dict) and it.get("path")}
                for it in manifest_files:
                    merged_map[str(it.get("path") or "")] = it
                manifest_files = list(merged_map.values())
            except Exception:
                pass
    if manifest_files:
        esri = TILE_PROVIDERS["esri_world"]
        esri_only = all(item.get("source_url") == esri["source_url"] for item in manifest_files)
        (tiles_dir / "source.json").write_text(
            json.dumps({
                "schema": "vebay.asset-source.v1",
                "owner": "Esri World Imagery" if esri_only else "Satellite imagery tiles (see per-file sources)",
                "license": esri["license"] if esri_only else "See per-file licenses",
                "url": next((f["source_url"] for f in manifest_files if f.get("source_url")), ""),
                "files": manifest_files,
            }, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    # Resolve OpenStreetMap / Natural Earth GeoJSON boundaries + episode inline polygons
    osm_polygons: dict[str, Any] = {}
    osm_queries = list(osm_specs or [])
    poly_file = osm_dir / "polygons.json"
    if poly_file.is_file():
        try:
            osm_polygons = json.loads(poly_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            osm_polygons = {}

    last_osm_hit = 0.0
    for qspec in osm_queries:
        pid = str(qspec.get("id") or qspec.get("query") or "").strip()
        if not pid:
            continue
        q_sig = {
            "ne_iso_a3": str(qspec.get("ne_iso_a3") or "").upper(),
            "min_lat": qspec.get("min_lat"),
            "max_lat": qspec.get("max_lat"),
            "lon_range": qspec.get("lon_range"),
            "flag_iso2": str(qspec.get("flag_iso2") or "").lower(),
        }
        existing_entry = osm_polygons.get(pid)
        if isinstance(existing_entry, dict) and existing_entry.get("_q_sig") == q_sig:
            continue
        if qspec.get("geojson"):
            osm_polygons[pid] = {
                "id": pid,
                "label": str(qspec.get("label") or pid),
                "geometry": qspec["geojson"],
                "source": str(qspec.get("source") or "Project Cartography"),
                "_q_sig": q_sig,
            }
            continue
        if qspec.get("ne_iso_a3"):
            entry = _extract_natural_earth_entry(pid, qspec)
            if entry is not None:
                entry["_q_sig"] = q_sig
                osm_polygons[pid] = entry
                continue
        if pid in osm_polygons:
            continue
        query = str(qspec.get("query") or "").strip()
        if not query:
            continue
        cache_key = hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]
        cache_p = OSM_CACHE_DIR / f"{cache_key}.json"
        if cache_p.is_file():
            osm_polygons[pid] = json.loads(cache_p.read_text(encoding="utf-8"))
            continue
        wait_s = 1.15 - (time.time() - last_osm_hit)
        if wait_s > 0:
            time.sleep(wait_s)
        params = urllib.parse.urlencode({
            "format": "jsonv2",
            "polygon_geojson": "1",
            "limit": "1",
            "q": query,
        })
        req = urllib.request.Request(
            f"https://nominatim.openstreetmap.org/search?{params}",
            headers={"User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                rows = json.loads(resp.read().decode("utf-8", errors="replace"))
            last_osm_hit = time.time()
            if rows and isinstance(rows[0].get("geojson"), dict):
                entry = {
                    "id": pid,
                    "label": str(qspec.get("label") or rows[0].get("name") or pid),
                    "geometry": rows[0]["geojson"],
                    "osm_type": rows[0].get("osm_type"),
                    "osm_id": rows[0].get("osm_id"),
                    "source": "OpenStreetMap Nominatim (ODbL)",
                    "_q_sig": q_sig,
                }
                OSM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                cache_p.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
                osm_polygons[pid] = entry
        except Exception:
            pass

    # Stage country flag SVGs + 1024px PNGs + vebay.flags.v1 manifest with strict Vietnam guardrail
    flags_dir = ep_dir / "assets" / "flags"
    flag_items: list[dict[str, Any]] = []
    staged_flags: dict[str, dict[str, Any]] = {}
    active_flag_names: set[str] = set()
    for qspec in osm_queries:
        pid = str(qspec.get("id") or qspec.get("query") or "").strip()
        iso_a3 = str(qspec.get("ne_iso_a3") or pid).strip().upper()
        entry = osm_polygons.get(pid)
        req_iso2 = str(qspec.get("flag_iso2") or "").strip().lower()
        want_flag = bool(req_iso2 or qspec.get("flag_fill"))
        iso2 = req_iso2 or (str((entry or {}).get("flag_iso2") or "").strip().lower() if want_flag else "")
        allow_vnm_sov = bool(
            qspec.get("include_sovereign_archipelagos")
            and isinstance(entry, dict)
            and entry.get("sovereign_archipelagos")
        )
        if (iso_a3 == "VNM" or iso2 == "vn") and not allow_vnm_sov:
            raise ValueError("Vietnam territory border/flag fill is disallowed by policy")
        if not want_flag or len(iso2) != 2:
            continue
        if iso_a3 not in staged_flags:
            flags_dir.mkdir(parents=True, exist_ok=True)
            GLOBAL_FLAGS_DIR.mkdir(parents=True, exist_ok=True)
            _write_flag_license(ep_dir)
            svg_target = flags_dir / f"{iso_a3}.svg"
            png_target = flags_dir / f"{iso_a3}.png"
            g_svg = GLOBAL_FLAGS_DIR / f"{iso_a3}.svg"
            g_png = GLOBAL_FLAGS_DIR / f"{iso_a3}.png"
            svg_url = f"{FLAG_ICONS_ROOT}/flags/4x3/{iso2}.svg"
            if g_svg.is_file() and g_svg.stat().st_size >= 30 and g_png.is_file() and g_png.stat().st_size > 256:
                shutil.copy2(g_svg, svg_target)
                shutil.copy2(g_png, png_target)
            else:
                _download_flag_svg(svg_url, g_svg)
                g_png_out = _rasterize_flag_svg(g_svg)
                if g_png_out.resolve() != g_png.resolve() and g_png_out.is_file():
                    shutil.copy2(g_png_out, g_png)
                shutil.copy2(g_svg, svg_target)
                shutil.copy2(g_png, png_target)
            active_flag_names.add(svg_target.name)
            active_flag_names.add(png_target.name)
            rec = {
                "country": iso_a3,
                "path": svg_target.relative_to(ep_dir).as_posix(),
                "url": svg_url,
                "sha256": hashlib.sha256(svg_target.read_bytes()).hexdigest(),
                "license": "MIT (flag-icons)",
                "raster_path": png_target.relative_to(ep_dir).as_posix(),
                "raster_sha256": hashlib.sha256(png_target.read_bytes()).hexdigest(),
                "boundary_source": "library/maps/natural_earth/ne_10m_admin_0_countries.geojson",
                "abs_png": str(png_target),
                "iso2": iso2,
            }
            staged_flags[iso_a3] = rec
            flag_items.append({k: v for k, v in rec.items() if k not in {"abs_png", "iso2"}})
        if isinstance(entry, dict):
            entry["flag_iso2"] = iso2
            entry["flag_png"] = staged_flags[iso_a3]["abs_png"]

    if flags_dir.is_dir():
        if active_flag_names:
            for existing_f in flags_dir.iterdir():
                if existing_f.is_file() and existing_f.name not in active_flag_names and existing_f.name != "manifest.json" and not existing_f.name.upper().startswith("LICENSE"):
                    existing_f.unlink(missing_ok=True)
            (flags_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "schema": "vebay.flags.v1",
                        "license_source": f"{FLAG_ICONS_ROOT}/LICENSE",
                        "items": flag_items,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        else:
            shutil.rmtree(flags_dir, ignore_errors=True)

    if osm_polygons:
        poly_bytes = json.dumps(osm_polygons, ensure_ascii=False, indent=2).encode("utf-8")
        poly_file.write_bytes(poly_bytes)
        poly_sha = hashlib.sha256(poly_bytes).hexdigest()
        (osm_dir / "source.json").write_text(
            json.dumps({
                "schema": "vebay.asset-source.v1",
                "owner": "Natural Earth Public Domain & OpenStreetMap contributors",
                "license": "Public Domain / ODbL-1.0",
                "url": "https://www.naturalearthdata.com/",
                "files": [{
                    "path": "polygons.json",
                    "sha256": poly_sha,
                    "source_url": "https://www.naturalearthdata.com/",
                    "license": "Public Domain / ODbL-1.0",
                }],
            }, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return mosaic_meta, osm_polygons


_NE_ISO3_TO_ISO2_FALLBACK: dict[str, str] = {
    "FRA": "fr",
    "NOR": "no",
    "TWN": "tw",
    "XKX": "xk",
    "SGP": "sg",
    "VNM": "vn",
    "USA": "us",
    "RUS": "ru",
    "CHE": "ch",
    "ISL": "is",
    "NZL": "nz",
    "AUS": "au",
    "POL": "pl",
    "OMN": "om",
    "EGY": "eg",
    "CAN": "ca",
    "DNK": "dk",
    "BEL": "be",
    "NLD": "nl",
    "DEU": "de",
    "GBR": "gb",
    "ESP": "es",
    "JPN": "jp",
    "CHN": "cn",
    "UKR": "ua",
    "LBY": "ly",
    "POL": "pl",
    "LTU": "lt",
    "LVA": "lv",
    "EST": "ee",
    "BLR": "by",
    "FIN": "fi",
    "SWE": "se",
    "PAK": "pk",
    "AFG": "af",
}


@lru_cache(maxsize=2)
def _load_natural_earth_index() -> dict[str, dict[str, Any]]:
    if not NATURAL_EARTH_COUNTRIES_PATH.is_file():
        return {}
    raw = json.loads(NATURAL_EARTH_COUNTRIES_PATH.read_text(encoding="utf-8"))
    index: dict[str, dict[str, Any]] = {}
    for feat in raw.get("features") or []:
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        iso2 = _ne_iso2(props)
        for key in ("ADM0_A3", "ISO_A3", "ADM0_A3_US"):
            code = str(props.get(key) or "").strip().upper()
            if code and code != "-99" and code not in index:
                index[code] = {"name": str(props.get("NAME") or code), "geometry": geom, "iso2": iso2}
    return index


def resolve_country_iso_spec(iso3: str, *, label: str = "") -> dict[str, Any] | None:
    """Build a generalized Natural Earth OSM/flag query spec for ANY valid ISO-3 country code."""
    code = str(iso3 or "").strip().upper()
    if not code or len(code) != 3 or code in {"INT", "GLB", "WRD", "EAR"}:
        return None
    rec = _load_natural_earth_index().get(code)
    if rec is None:
        return None
    iso2 = str(rec.get("iso2") or "").strip().lower()
    if len(iso2) != 2 or not iso2.isalpha():
        iso2 = _NE_ISO3_TO_ISO2_FALLBACK.get(code, "")
    if len(iso2) != 2:
        return None
    spec: dict[str, Any] = {
        "id": code,
        "label": (label or str(rec.get("name") or code)).upper(),
        "ne_iso_a3": code,
        "flag_iso2": iso2,
        "flag_fill": True,
    }
    if code == "VNM" or iso2 == "vn":
        spec["include_sovereign_archipelagos"] = True
    return spec


@lru_cache(maxsize=1)
def _load_vnm_sovereign_archipelagos() -> tuple[list[list[list[list[float]]]], list[dict[str, Any]]]:
    """Load Hoàng Sa (B47) & Trường Sa (B46) polygons from Natural Earth disputed areas; fail closed if missing."""
    from engine.geographic_integrity import _is_vnm_sovereign_archipelago

    if not NATURAL_EARTH_DISPUTED_PATH.is_file():
        raise ValueError(f"Disputed-areas dataset missing for Vietnam sovereignty: {NATURAL_EARTH_DISPUTED_PATH}")
    raw = json.loads(NATURAL_EARTH_DISPUTED_PATH.read_text(encoding="utf-8"))
    found_codes: set[str] = set()
    extra_polys: list[list[list[list[float]]]] = []
    for feat in raw.get("features") or []:
        if not _is_vnm_sovereign_archipelago(feat):
            continue
        props = feat.get("properties") or {}
        brk = str(props.get("BRK_A3") or "").strip().upper()
        nm = str(props.get("NAME") or "").strip().lower()
        if brk == "B47" or "paracel" in nm:
            found_codes.add("B47")
        elif brk == "B46" or "spratly" in nm:
            found_codes.add("B46")
        for ring in _iter_polygon_rings(feat.get("geometry") or {}):
            if len(ring) >= 3:
                extra_polys.append([ring])
    if not ({"B46", "B47"} <= found_codes) or not extra_polys:
        raise ValueError("Vietnam map sovereignty requires both Hoàng Sa (B47) and Trường Sa (B46) polygons")
    meta = [
        {"id": "hoang_sa", "center": [112.0, 16.5], "rx_deg": 1.95, "ry_deg": 1.35, "label": "Quần đảo Hoàng Sa (Việt Nam)", "short_label": "Quần đảo Hoàng Sa (Việt Nam)", "label_pos": "inside"},
        {"id": "truong_sa", "center": [114.2, 10.0], "rx_deg": 2.85, "ry_deg": 2.25, "label": "Quần đảo Trường Sa (Việt Nam)", "short_label": "Quần đảo Trường Sa (Việt Nam)", "label_pos": "inside"},
    ]
    return extra_polys, meta


def _extract_natural_earth_entry(pid: str, qspec: dict[str, Any]) -> dict[str, Any] | None:
    iso = str(qspec.get("ne_iso_a3") or "").strip().upper()
    if not iso:
        return None
    include_sov = bool(qspec.get("include_sovereign_archipelagos", False))
    if iso == "VNM" and not include_sov:
        raise ValueError("Vietnam territory border extraction is disallowed by policy")
    rec = _load_natural_earth_index().get(iso)
    if rec is None:
        return None
    geom = rec["geometry"]
    min_lat = qspec.get("min_lat")
    if iso == "CHN" and min_lat is None:
        min_lat = 18.05
    max_lat = qspec.get("max_lat")
    lon_range = qspec.get("lon_range")
    raw_rings = _iter_polygon_rings(geom)
    kept_polys: list[list[list[list[float]]]] = []
    for ring in raw_rings:
        if min_lat is None and max_lat is None and not lon_range:
            kept_polys.append([ring])
            continue
        ok = True
        for pt in ring:
            ln, lt = float(pt[0]), float(pt[1])
            if min_lat is not None and lt < float(min_lat):
                ok = False
                break
            if max_lat is not None and lt > float(max_lat):
                ok = False
                break
            if lon_range and (ln < float(lon_range[0]) or ln > float(lon_range[1])):
                ok = False
                break
        if ok and len(ring) >= 3:
            kept_polys.append([ring])
    sov_meta: list[dict[str, Any]] = []
    if iso == "VNM" and include_sov:
        extra_polys, sov_meta = _load_vnm_sovereign_archipelagos()
        kept_polys.extend(extra_polys)
    out_geom = (
        {"type": "MultiPolygon", "coordinates": kept_polys}
        if kept_polys
        else geom
    )
    out = {
        "id": pid,
        "label": str(qspec.get("label") or rec["name"] or pid),
        "geometry": out_geom,
        "source": "Natural Earth 1:10m (Public Domain)",
    }
    if sov_meta:
        out["sovereign_archipelagos"] = sov_meta
    flag_iso2 = str(qspec.get("flag_iso2") or rec.get("iso2") or "").strip().lower()
    if flag_iso2 and (flag_iso2 != "vn" or bool(sov_meta)):
        out["flag_iso2"] = flag_iso2
    return out


def _circular_lon_dist(a: float, b: float) -> float:
    return abs((((a - b) + 540.0) % 360.0) - 180.0)


_POLY_CACHE_LOCK = threading.RLock()
_GEOM_JSON_CACHE: dict[int, tuple[Any, str]] = {}


_FLAG_MEM_CACHE: dict[str, tuple[dict[str, Any], ...]] = {}


def _get_flag_clusters(flag_png_path: str, geom_obj: Any) -> tuple[dict[str, Any], ...]:
    """Thread-safe lookup with atomic disk persistence across 60fps frames & batch episodes."""
    obj_id = id(geom_obj)
    with _POLY_CACHE_LOCK:
        cached = _GEOM_JSON_CACHE.get(obj_id)
        if cached is not None and cached[0] is geom_obj:
            geom_json = cached[1]
        else:
            geom_json = json.dumps(geom_obj, separators=(",", ":"))
            if len(_GEOM_JSON_CACHE) >= 256:
                _GEOM_JSON_CACHE.clear()
            _GEOM_JSON_CACHE[obj_id] = (geom_obj, geom_json)

    p_flag = Path(flag_png_path)
    if not p_flag.is_file():
        return ()
    st_f = p_flag.stat()
    ckey = hashlib.sha256(f"f4_v23_6_hi|{st_f.st_mtime_ns}|{st_f.st_size}|{geom_json}".encode("utf-8")).hexdigest()[:24]
    with _POLY_CACHE_LOCK:
        mem_hit = _FLAG_MEM_CACHE.get(ckey)
        if mem_hit is not None:
            return mem_hit

    disk_path = FLAG_CLUSTER_CACHE_DIR / f"{ckey}.npz"
    if disk_path.is_file():
        try:
            with np.load(disk_path, allow_pickle=False) as zf:
                metas = json.loads(bytes(zf["meta"].tolist()).decode("utf-8"))
                clusters_disk = tuple(
                    {**m, "rgba": zf[f"rgba_{idx}"].copy()}
                    for idx, m in enumerate(metas)
                )
            with _POLY_CACHE_LOCK:
                if len(_FLAG_MEM_CACHE) >= 64:
                    _FLAG_MEM_CACHE.clear()
                _FLAG_MEM_CACHE[ckey] = clusters_disk
            return clusters_disk
        except Exception:
            pass

    res = _bake_geo_flag_clusters(flag_png_path, geom_json)
    if res:
        try:
            FLAG_CLUSTER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            metas = [{k: v for k, v in cl.items() if k != "rgba"} for cl in res]
            arrays = {f"rgba_{idx}": cl["rgba"] for idx, cl in enumerate(res)}
            meta_bytes = np.frombuffer(json.dumps(metas, separators=(",", ":")).encode("utf-8"), dtype=np.uint8)
            tmp_p = disk_path.with_name(f"{ckey}.{threading.get_ident()}.tmp.npz")
            with tmp_p.open("wb") as fh:
                np.savez(fh, meta=meta_bytes, **arrays)
            os.replace(tmp_p, disk_path)
        except OSError:
            pass
    with _POLY_CACHE_LOCK:
        if len(_FLAG_MEM_CACHE) >= 64:
            _FLAG_MEM_CACHE.clear()
        _FLAG_MEM_CACHE[ckey] = res
    return res


@lru_cache(maxsize=64)
def _bake_geo_flag_clusters(flag_png_path: str, geom_json: str) -> tuple[dict[str, Any], ...]:
    """Rasterize antimeridian-safe territory flag textures in (lon, lat) space for 3D globe draping."""
    p_flag = Path(flag_png_path)
    if not p_flag.is_file():
        return ()
    geom = json.loads(geom_json)
    raw_polys = (
        [geom["coordinates"]] if geom.get("type") == "Polygon"
        else list(geom.get("coordinates") or []) if geom.get("type") == "MultiPolygon"
        else []
    )
    if not raw_polys:
        return ()

    poly_infos: list[dict[str, Any]] = []
    for poly in raw_polys:
        if not poly or len(poly[0]) < 3:
            continue
        unwrapped_rings: list[list[tuple[float, float]]] = []
        min_lon = 1e9
        max_lon = -1e9
        min_lat = 90.0
        max_lat = -90.0
        cnt = 0
        for r_idx, ring in enumerate(poly):
            if len(ring) < 3:
                continue
            uring: list[tuple[float, float]] = []
            prev_lon: float | None = None
            for pt in ring:
                raw_ln, lt = float(pt[0]), max(-89.5, min(89.5, float(pt[1])))
                ln = raw_ln if prev_lon is None else prev_lon + (((raw_ln - prev_lon + 540.0) % 360.0) - 180.0)
                prev_lon = ln
                uring.append((ln, lt))
                if r_idx == 0:
                    min_lon = min(min_lon, ln)
                    max_lon = max(max_lon, ln)
                    min_lat = min(min_lat, lt)
                    max_lat = max(max_lat, lt)
                    cnt += 1
            unwrapped_rings.append(uring)
        if cnt >= 3 and max_lat > min_lat:
            poly_infos.append({
                "rings": unwrapped_rings,
                "center_lon": 0.5 * (min_lon + max_lon),
                "center_lat": 0.5 * (min_lat + max_lat),
                "count": cnt,
            })
    if not poly_infos:
        return ()

    main = max(poly_infos, key=lambda item: item["count"])
    local = [info for info in poly_infos if _circular_lon_dist(info["center_lon"], main["center_lon"]) <= 34.0]
    far = [info for info in poly_infos if 34.0 < _circular_lon_dist(info["center_lon"], main["center_lon"]) <= 140.0 and info["count"] >= 6]
    batches_raw = ([local] if local else [poly_infos]) + ([far] if far else [])

    with Image.open(p_flag) as src_im:
        src_rgba = src_im.convert("RGBA")
        probe = src_rgba.resize((64, 48), Image.Resampling.BILINEAR)
        px = probe.load()
        field = px[1, 1][:3]
        edge_pts = ((32, 1), (62, 1), (62, 24), (62, 46), (32, 46), (1, 46), (1, 24))
        centered_emblem = (
            all(sum(abs(px[ex, ey][c] - field[c]) for c in range(3)) < 45 for ex, ey in edge_pts)
            and sum(abs(px[32, 24][c] - field[c]) for c in range(3)) > 65
        )
        src_ratio = src_rgba.height / max(1, src_rgba.width)

        out_clusters: list[dict[str, Any]] = []
        for cluster in batches_raw:
            if not cluster:
                continue
            ref_info = max(cluster, key=lambda item: item["count"])
            ref_lon = ref_info["center_lon"]
            shifted_cluster: list[list[list[tuple[float, float]]]] = []
            c_min_lon = 1e9
            c_max_lon = -1e9
            c_min_lat = 90.0
            c_max_lat = -90.0
            for info in cluster:
                shift = round((ref_lon - info["center_lon"]) / 360.0) * 360.0
                s_rings = [[(ln + shift, lt) for ln, lt in ring] for ring in info["rings"]]
                shifted_cluster.append(s_rings)
                for ln, lt in s_rings[0]:
                    c_min_lon = min(c_min_lon, ln)
                    c_max_lon = max(c_max_lon, ln)
                    c_min_lat = min(c_min_lat, lt)
                    c_max_lat = max(c_max_lat, lt)
            if (c_max_lon - c_min_lon) >= 182.0:
                continue
            mid_lon = 0.5 * (c_min_lon + c_max_lon)
            half_span_lon = max(0.05, 0.5 * (c_max_lon - c_min_lon))
            span_lon = half_span_lon * 2.0
            span_lat = max(0.05, c_max_lat - c_min_lat)
            cos_lat = max(0.22, math.cos(math.radians(0.5 * (c_min_lat + c_max_lat))))
            phys_w = span_lon * cos_lat
            phys_h = span_lat
            if len(batches_raw) == 1:
                max_dim = 4096 if max(span_lon, span_lat) >= 16.0 else 2560
            else:
                max_dim = 3072 if max(span_lon, span_lat) >= 24.0 else 2048
            fw = max(256, min(max_dim, round(max_dim * phys_w / max(phys_w, phys_h))))
            fh = max(256, min(max_dim, round(max_dim * phys_h / max(phys_w, phys_h))))

            # Rasterize country boundary mask at 2x supersampling then downsample with LANCZOS for sub-pixel edges
            fw_ss, fh_ss = fw * 2, fh * 2

            def _to_px(ln: float, lt: float) -> tuple[float, float]:
                return (ln - c_min_lon) / span_lon * (fw - 1), (c_max_lat - lt) / span_lat * (fh - 1)

            def _to_px_ss(ln: float, lt: float) -> tuple[float, float]:
                return (ln - c_min_lon) / span_lon * (fw_ss - 1), (c_max_lat - lt) / span_lat * (fh_ss - 1)

            mask_ss = Image.new("L", (fw_ss, fh_ss), 0)
            md = ImageDraw.Draw(mask_ss)
            for s_rings in shifted_cluster:
                outer_px = [_to_px_ss(ln, lt) for ln, lt in s_rings[0]]
                if len(outer_px) >= 3:
                    md.polygon(outer_px, fill=255)
                for hole in s_rings[1:]:
                    hole_px = [_to_px_ss(ln, lt) for ln, lt in hole]
                    if len(hole_px) >= 3:
                        md.polygon(hole_px, fill=0)
            mask_img = mask_ss.resize((fw, fh), Image.Resampling.LANCZOS)

            flag_layer = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            main_pts_px = [_to_px(ln + round((ref_lon - ref_info["center_lon"]) / 360.0) * 360.0, lt) for ln, lt in ref_info["rings"][0]]
            m_xs = [p[0] for p in main_pts_px] or [0.0, float(fw)]
            m_ys = [p[1] for p in main_pts_px] or [0.0, float(fh)]
            m_x0, m_x1 = min(m_xs), max(m_xs)
            m_y0, m_y1 = min(m_ys), max(m_ys)
            main_pw = max(16.0, m_x1 - m_x0)
            main_ph = max(16.0, m_y1 - m_y0)
            main_cx = 0.5 * (m_x0 + m_x1)
            main_cy = 0.5 * (m_y0 + m_y1)
            if centered_emblem:
                flag_layer.paste(Image.new("RGB", (fw, fh), field))
                p_min_y, p_max_y = m_y0, m_y1
                best_w, best_cx, best_cy = 0.0, main_cx, main_cy
                for frac in (0.28, 0.36, 0.44, 0.50, 0.56, 0.64, 0.72):
                    sy = p_min_y + (p_max_y - p_min_y) * frac
                    xs = []
                    for (x0, y0), (x1, y1) in zip(main_pts_px[:-1], main_pts_px[1:]):
                        if (y0 <= sy < y1) or (y1 <= sy < y0):
                            xs.append(x0 + ((sy - y0) / (y1 - y0)) * (x1 - x0))
                    xs.sort()
                    for k in range(0, len(xs) - 1, 2):
                        sw_x = xs[k + 1] - xs[k]
                        if sw_x > best_w:
                            best_w = sw_x
                            best_cx = 0.5 * (xs[k] + xs[k + 1])
                            best_cy = sy
                ew = max(64, min(round(max(best_w, main_pw * 0.42) * 0.96), round(min(main_pw, main_ph) * 0.72)))
                eh = max(48, round(ew * src_ratio))
                emblem_im = src_rgba.resize((ew, eh), Image.Resampling.LANCZOS)
                flag_layer.paste(emblem_im, (round(best_cx - ew * 0.5), round(best_cy - eh * 0.5)), emblem_im)
            else:
                flag_layer.paste(src_rgba.resize((fw, fh), Image.Resampling.LANCZOS), (0, 0))
                nat_ratio = src_rgba.width / max(1.0, float(src_rgba.height))
                bbox_ratio = main_pw / max(1.0, main_ph)
                target_ratio = max(nat_ratio / 1.28, min(nat_ratio * 1.28, bbox_ratio))
                if main_pw / main_ph >= target_ratio:
                    fit_w = max(32, round(main_pw))
                    fit_h = max(24, round(fit_w / max(0.2, target_ratio)))
                else:
                    fit_h = max(24, round(main_ph))
                    fit_w = max(32, round(fit_h * target_ratio))
                fitted_im = src_rgba.resize((fit_w, fit_h), Image.Resampling.LANCZOS)
                flag_layer.paste(fitted_im, (round(main_cx - fit_w * 0.5), round(main_cy - fit_h * 0.5)), fitted_im)

            # Smooth isotropic rim vignette via Gaussian interior falloff (no square MinFilter steps)
            m_arr = np.asarray(mask_img, dtype=np.float32) * (1.0 / 255.0)
            sig_rim = max(2.0, min(fw, fh) * 0.022)
            soft_in = cv2.GaussianBlur(m_arr, (0, 0), sigmaX=sig_rim, borderType=cv2.BORDER_CONSTANT)
            rim_t = np.clip((soft_in - 0.50) / 0.48, 0.0, 1.0)
            mul = 1.0 - 0.10 * rim_t
            rgba_arr = np.asarray(flag_layer, dtype=np.uint8).copy()
            rgba_arr[..., 3] = np.clip(np.round((rgba_arr[..., 3].astype(np.float32) / 255.0) * m_arr * mul * 255.0), 0, 255).astype(np.uint8)
            out_clusters.append({
                "mid_lon": float(mid_lon),
                "min_lon": float(c_min_lon),
                "max_lon": float(c_max_lon),
                "half_span_lon": float(half_span_lon),
                "min_lat": float(c_min_lat),
                "max_lat": float(c_max_lat),
                "rgba": rgba_arr,
            })
    return tuple(out_clusters)


@lru_cache(maxsize=64)
def _load_flag_thumb_arr(flag_png_path: str, size_px: int, dark_ring: bool) -> np.ndarray | None:
    p = Path(flag_png_path)
    if not p.is_file() or size_px < 8:
        return None
    with Image.open(p) as im:
        sq = im.convert("RGBA").resize((size_px, size_px), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size_px, size_px), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size_px - 1, size_px - 1), fill=255)
    out = Image.new("RGBA", (size_px, size_px), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    ring_col = (15, 23, 38, 225) if dark_ring else (255, 255, 255, 220)
    ImageDraw.Draw(out, "RGBA").ellipse((0, 0, size_px - 1, size_px - 1), outline=ring_col, width=max(1, size_px // 12))
    return np.asarray(out, dtype=np.uint8)


def _load_flag_thumb(flag_png_path: str, size_px: int, *, dark_ring: bool = False) -> Image.Image | None:
    """Return a circular-masked square flag medallion with contrasting border ring for country pins."""
    arr = _load_flag_thumb_arr(flag_png_path, size_px, dark_ring)
    return Image.fromarray(arr) if arr is not None else None


def _chaikin_smooth(pts: list[tuple[float, float]], iterations: int = 2) -> list[tuple[float, float]]:
    if len(pts) < 3 or iterations <= 0:
        return pts
    cur = list(pts)
    for _ in range(iterations):
        nxt = [cur[0]]
        for a, b in zip(cur[:-1], cur[1:]):
            nxt.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            nxt.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        nxt.append(cur[-1])
        cur = nxt
    return cur


def _sample_polyline_slice(
    screen_pts: list[tuple[float, float]],
    u0: float,
    u1: float,
) -> tuple[list[tuple[float, float]], tuple[float, float], float]:
    """Extract sub-polyline from fraction u0..u1 (in 0..1) and return (pts, end_xy, end_angle)."""
    if len(screen_pts) < 2 or u1 <= u0 + 1e-4:
        return ([], screen_pts[0] if screen_pts else (0.0, 0.0), 0.0)
    segs: list[tuple[tuple[float, float], tuple[float, float], float]] = []
    total_len = 0.0
    for p0, p1 in zip(screen_pts[:-1], screen_pts[1:]):
        d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        segs.append((p0, p1, d))
        total_len += d
    if total_len <= 1e-5:
        return ([], screen_pts[0], 0.0)
    s0 = max(0.0, min(total_len, total_len * u0))
    s1 = max(s0, min(total_len, total_len * u1))
    out: list[tuple[float, float]] = []
    pos = 0.0
    end_xy = screen_pts[0]
    end_angle = 0.0
    for p0, p1, d in segs:
        if d <= 1e-6:
            continue
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        seg_start = pos
        seg_end = pos + d
        pos = seg_end
        if seg_end < s0 or seg_start > s1:
            continue
        la = max(0.0, (s0 - seg_start) / d)
        lb = min(1.0, (s1 - seg_start) / d)
        pa = (p0[0] + (p1[0] - p0[0]) * la, p0[1] + (p1[1] - p0[1]) * la)
        pb = (p0[0] + (p1[0] - p0[0]) * lb, p0[1] + (p1[1] - p0[1]) * lb)
        if not out:
            out.append(pa)
        out.append(pb)
        end_xy = pb
        end_angle = ang
    return out, end_xy, end_angle


def _draw_dashed_path(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int, int],
    width: int,
    *,
    dash_len: float = 16.0,
    gap_len: float = 10.0,
) -> None:
    pos = 0.0
    for p0, p1 in zip(pts[:-1], pts[1:]):
        sd = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if sd <= 1e-4:
            continue
        ux, uy = (p1[0] - p0[0]) / sd, (p1[1] - p0[1]) / sd
        local = 0.0
        period = max(1e-2, float(dash_len) + float(gap_len))
        while local < sd - 1e-4:
            cycle = (pos + local) % period
            if cycle >= dash_len - 1e-4:
                adv = max(0.05, period - cycle)
                step_end = min(sd, local + adv)
            else:
                adv = max(0.05, dash_len - cycle)
                step_end = min(sd, local + adv)
                if step_end > local + 1e-4:
                    draw.line(
                        [(p0[0] + ux * local, p0[1] + uy * local), (p0[0] + ux * step_end, p0[1] + uy * step_end)],
                        fill=color,
                        width=width,
                    )
            local = step_end if step_end > local + 1e-5 else sd
        pos += sd


_SPRITE_DIR = ROOT / "assets" / "3d" / "sprites"
_SPRITE_SHEET_CACHE: dict[str, Image.Image | None] = {}
_SPRITE_LOCK = threading.Lock()

_VEHICLE_SPRITE_MAP: dict[str, str] = {
    "train": "vebay_veh_highspeed_train",
    "highspeed_train": "vebay_veh_highspeed_train",
    "vebay_veh_highspeed_train": "vebay_veh_highspeed_train",
    "airplane": "vebay_veh_passenger_airliner",
    "passenger_airliner": "vebay_veh_passenger_airliner",
    "vebay_veh_passenger_airliner": "vebay_veh_passenger_airliner",
    "ship": "vebay_veh_container_ship",
    "cargo_ship": "vebay_veh_container_ship",
    "container_ship": "vebay_veh_container_ship",
    "vebay_veh_container_ship": "vebay_veh_container_ship",
    "oil_tanker": "vebay_veh_oil_tanker",
    "vebay_veh_oil_tanker": "vebay_veh_oil_tanker",
    "warship": "vebay_mil_naval_destroyer",
    "naval_destroyer": "vebay_mil_naval_destroyer",
    "vebay_mil_naval_destroyer": "vebay_mil_naval_destroyer",
    "aircraft_carrier": "vebay_mil_aircraft_carrier",
    "vebay_mil_aircraft_carrier": "vebay_mil_aircraft_carrier",
    "fighter_jet": "vebay_mil_fighter_jet",
    "vebay_mil_fighter_jet": "vebay_mil_fighter_jet",
    "cruise_missile": "vebay_mil_cruise_missile",
    "vebay_mil_cruise_missile": "vebay_mil_cruise_missile",
    "heavy_truck": "vebay_veh_heavy_truck",
    "truck": "vebay_veh_heavy_truck",
    "vebay_veh_heavy_truck": "vebay_veh_heavy_truck",
    "car": "vebay_veh_car_blocky",
    "vebay_veh_car_blocky": "vebay_veh_car_blocky",
    "submersible": "vebay_veh_deepsea_sub",
    "deepsea_sub": "vebay_veh_deepsea_sub",
    "vebay_veh_deepsea_sub": "vebay_veh_deepsea_sub",
    "satellite": "vebay_space_satellite",
    "vebay_space_satellite": "vebay_space_satellite",
    "rocket": "vebay_space_launch_rocket",
    "launch_rocket": "vebay_space_launch_rocket",
    "vebay_space_launch_rocket": "vebay_space_launch_rocket",
    "whale": "vebay_bio_blue_whale",
    "vebay_bio_blue_whale": "vebay_bio_blue_whale",
    # V23.5.2 mapeffect catalog aliases
    "xe_con": "vebay_veh_car_blocky",
    "xe_khach": "vebay_veh_heavy_truck",
    "van_tai_da_phuong_thuc": "vebay_veh_heavy_truck",
    "tau_hoa": "vebay_veh_highspeed_train",
    "tau_container": "vebay_veh_container_ship",
    "tau_topdown": "vebay_veh_oil_tanker",
    "may_bay": "vebay_veh_passenger_airliner",
    "tiem_kich_f15": "vebay_mil_fighter_jet",
    "tiem_kich_su30": "vebay_mil_fighter_jet",
    "ten_lua": "vebay_mil_cruise_missile",
    "tau_con_thoi": "vebay_space_launch_rocket",
    "uav": "vebay_space_satellite",
    "tau_ngam": "vebay_veh_deepsea_sub",
}


def _load_blocky_sprite_sheet(filename: str) -> Image.Image | None:
    with _SPRITE_LOCK:
        if filename in _SPRITE_SHEET_CACHE:
            return _SPRITE_SHEET_CACHE[filename]
    p = _SPRITE_DIR / filename
    im: Image.Image | None = None
    if p.is_file():
        with Image.open(p) as raw:
            im = raw.convert("RGBA")
    with _SPRITE_LOCK:
        _SPRITE_SHEET_CACHE[filename] = im
    return im


def _alpha_composite_clipped(dst: Image.Image, src: Image.Image, dest_xy: tuple[int, int]) -> None:
    dx, dy = int(dest_xy[0]), int(dest_xy[1])
    dw, dh = dst.size
    sw, sh = src.size
    if dx >= dw or dy >= dh or dx + sw <= 0 or dy + sh <= 0:
        return
    sx0 = max(0, -dx)
    sy0 = max(0, -dy)
    tx0 = max(0, dx)
    ty0 = max(0, dy)
    sx1 = min(sw, dw - dx)
    sy1 = min(sh, dh - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    dst.alpha_composite(src, (tx0, ty0), (sx0, sy0, sx1, sy1))


def _paste_blocky_sprite(
    target_layer: Image.Image,
    sprite_cell: Image.Image,
    cx: float,
    cy: float,
    target_px: float,
    *,
    rot_deg_cw: float = 0.0,
    alpha_mul: float = 1.0,
    shadow: bool = True,
) -> None:
    spr = sprite_cell
    if abs(rot_deg_cw) > 0.4:
        spr = spr.rotate(-rot_deg_cw, resample=Image.Resampling.BICUBIC, expand=True)
    dim = max(24, round(target_px))
    if spr.width != dim or spr.height != dim:
        spr = spr.resize((dim, dim), Image.Resampling.LANCZOS)
    if alpha_mul < 0.995:
        r, g, b, a = spr.split()
        spr = Image.merge("RGBA", (r, g, b, a.point(lambda v: round(v * max(0.0, alpha_mul)))))

    fx0 = float(cx) - spr.width * 0.5
    fy0 = float(cy) - spr.height * 0.5
    ix0 = int(math.floor(fx0))
    iy0 = int(math.floor(fy0))
    dx = fx0 - float(ix0)
    dy = fy0 - float(iy0)
    spr_arr = np.asarray(spr, dtype=np.float32)
    pw = spr.width + 2
    ph = spr.height + 2
    m_sub = np.float32([[1.0, 0.0, dx], [0.0, 1.0, dy]])
    sub_arr = cv2.warpAffine(
        spr_arr,
        m_sub,
        (pw, ph),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0.0, 0.0, 0.0, 0.0),
    )
    sub_im = Image.fromarray(np.clip(sub_arr + 0.5, 0.0, 255.0).astype(np.uint8))
    if shadow:
        sh_a = sub_im.getchannel("A").point(lambda v: round(v * 0.42))
        sh_im = Image.merge("RGBA", (
            Image.new("L", sub_im.size, 6),
            Image.new("L", sub_im.size, 12),
            Image.new("L", sub_im.size, 22),
            sh_a,
        ))
        _alpha_composite_clipped(target_layer, sh_im, (ix0 + 4, iy0 + 6))
    _alpha_composite_clipped(target_layer, sub_im, (ix0, iy0))


def _draw_topdown_vehicle(
    draw: ImageDraw.ImageDraw,
    kind: str,
    x: float,
    y: float,
    heading_rad: float,
    scale_px: float,
    alpha_byte: int,
    *,
    tint: tuple[int, int, int] | None = None,
    target_layer: Image.Image | None = None,
) -> None:
    """Draw 3D Blender 16-heading RGBA sprite + domain-authentic wake/contrail (or vector fallback)."""
    ca, sa = math.cos(heading_rad), math.sin(heading_rad)
    pa, pb = -sa, ca
    v = str(kind or "bus").lower()

    def rot(px: float, py: float) -> tuple[float, float]:
        return (x + px * ca - py * sa, y + px * sa + py * ca)

    # Domain-accurate motion trails behind the entity
    if v in {"ship", "warship", "cargo_ship", "container_ship", "oil_tanker", "naval_destroyer", "aircraft_carrier",
             "vebay_veh_container_ship", "vebay_veh_oil_tanker", "vebay_mil_naval_destroyer", "vebay_mil_aircraft_carrier",
             "whale", "vebay_bio_blue_whale"}:
        wake_len = scale_px * 1.55
        for side in (-1.0, 1.0):
            w_pts = [
                rot(-scale_px * 0.35, side * scale_px * 0.10),
                rot(-scale_px * 0.35 - wake_len, side * scale_px * 0.56),
            ]
            draw.line(w_pts, fill=(224, 242, 254, round(alpha_byte * 0.62)), width=max(2, round(scale_px * 0.10)))
    elif v in {"airplane", "passenger_airliner", "fighter_jet", "cruise_missile", "rocket", "launch_rocket",
               "vebay_veh_passenger_airliner", "vebay_mil_fighter_jet", "vebay_mil_cruise_missile", "vebay_space_launch_rocket"}:
        tr_len = scale_px * 1.65
        col_t = (254, 215, 170) if "missile" in v or "rocket" in v else (241, 245, 249)
        for side in (-1.0, 1.0):
            draw.line(
                [rot(-scale_px * 0.25, side * scale_px * 0.22), rot(-scale_px * 0.25 - tr_len, side * scale_px * 0.26)],
                fill=(col_t[0], col_t[1], col_t[2], round(alpha_byte * 0.48)),
                width=max(2, round(scale_px * 0.07)),
            )
    elif v in {"train", "highspeed_train", "vebay_veh_highspeed_train"}:
        draw.line(
            [rot(-scale_px * 0.35, 0.0), rot(-scale_px * 1.9, 0.0)],
            fill=(250, 204, 21, round(alpha_byte * 0.45)),
            width=max(2, round(scale_px * 0.11)),
        )
    elif v in {"submersible", "deepsea_sub", "vebay_veh_deepsea_sub"}:
        beam_len = scale_px * 1.9
        beam_half = scale_px * 0.68
        nose_x, nose_y = x + ca * (scale_px * 0.38), y + sa * (scale_px * 0.38)
        far_x, far_y = nose_x + ca * beam_len, nose_y + sa * beam_len
        draw.polygon(
            [
                (nose_x - pa * scale_px * 0.10, nose_y - pb * scale_px * 0.10),
                (nose_x + pa * scale_px * 0.10, nose_y + pb * scale_px * 0.10),
                (far_x + pa * beam_half, far_y + pb * beam_half),
                (far_x - pa * beam_half, far_y - pb * beam_half),
            ],
            fill=(125, 211, 252, round(alpha_byte * 0.22)),
        )

    sprite_id = _VEHICLE_SPRITE_MAP.get(v)
    if sprite_id and target_layer is not None:
        sheet = _load_blocky_sprite_sheet(f"{sprite_id}_16dir.png")
        if sheet is not None:
            compass_deg = (math.degrees(heading_rad) + 90.0) % 360.0
            cell_idx = int(round(compass_deg / 22.5)) % 16
            rem_deg = ((compass_deg - cell_idx * 22.5 + 180.0) % 360.0) - 180.0
            cx_i, cy_i = (cell_idx % 4) * 256, (cell_idx // 4) * 256
            cell_im = sheet.crop((cx_i, cy_i, cx_i + 256, cy_i + 256))
            spr_px = max(36.0, scale_px * 2.15)
            _paste_blocky_sprite(
                target_layer, cell_im, x, y, spr_px,
                rot_deg_cw=rem_deg * 0.45, alpha_mul=alpha_byte / 255.0, shadow=True,
            )
            return

    if v in {"ship", "warship", "cargo_ship", "container_ship", "oil_tanker", "naval_destroyer"}:
        hull_col = tint or ((112, 217, 255) if "warship" in v or "destroyer" in v else (248, 250, 252))
        hull = [
            rot(scale_px * 0.72, 0.0),
            rot(scale_px * 0.34, scale_px * 0.24),
            rot(-scale_px * 0.64, scale_px * 0.22),
            rot(-scale_px * 0.64, -scale_px * 0.22),
            rot(scale_px * 0.34, -scale_px * 0.24),
        ]
        draw.polygon(hull, fill=(hull_col[0], hull_col[1], hull_col[2], alpha_byte), outline=(15, 23, 38, alpha_byte))
        if v == "warship":
            bridge = [rot(scale_px * 0.12, -scale_px * 0.12), rot(scale_px * 0.28, -scale_px * 0.12),
                      rot(scale_px * 0.28, scale_px * 0.12), rot(scale_px * 0.12, scale_px * 0.12)]
            draw.polygon(bridge, fill=(30, 41, 59, alpha_byte))
            for tx in (scale_px * 0.38, -scale_px * 0.34):
                tcx, tcy = rot(tx, 0.0)
                tr = max(2.5, scale_px * 0.09)
                draw.ellipse((tcx - tr, tcy - tr, tcx + tr, tcy + tr), fill=(248, 250, 252, alpha_byte))
        else:
            bay_cols = ((245, 158, 11), (56, 189, 248), (239, 68, 68))
            for idx, bx in enumerate((scale_px * 0.18, -scale_px * 0.05, -scale_px * 0.28)):
                bpoly = [rot(bx + scale_px * 0.08, -scale_px * 0.14), rot(bx + scale_px * 0.08, scale_px * 0.14),
                         rot(bx - scale_px * 0.08, scale_px * 0.14), rot(bx - scale_px * 0.08, -scale_px * 0.14)]
                bc = bay_cols[idx % len(bay_cols)]
                draw.polygon(bpoly, fill=(bc[0], bc[1], bc[2], alpha_byte))
        return

    if v == "satellite":
        for side in (-1.0, 1.0):
            wing = [
                rot(-scale_px * 0.16, side * scale_px * 0.16),
                rot(scale_px * 0.16, side * scale_px * 0.16),
                rot(scale_px * 0.16, side * scale_px * 0.72),
                rot(-scale_px * 0.16, side * scale_px * 0.72),
            ]
            draw.polygon(wing, fill=(245, 158, 11, alpha_byte), outline=(254, 240, 138, alpha_byte))
        bus = [
            rot(-scale_px * 0.18, -scale_px * 0.16), rot(scale_px * 0.18, -scale_px * 0.16),
            rot(scale_px * 0.18, scale_px * 0.16), rot(-scale_px * 0.18, scale_px * 0.16),
        ]
        draw.polygon(bus, fill=(248, 250, 252, alpha_byte), outline=(56, 189, 248, alpha_byte))
        return

    # Road vector fallback (bus / unmapped car) with warm conical headlight beam
    beam_len = scale_px * 3.1
    beam_half = scale_px * 1.15
    nose_x, nose_y = x + ca * (scale_px * 0.42), y + sa * (scale_px * 0.42)
    far_x, far_y = nose_x + ca * beam_len, nose_y + sa * beam_len
    beam_poly = [
        (nose_x - pa * scale_px * 0.14, nose_y - pb * scale_px * 0.14),
        (nose_x + pa * scale_px * 0.14, nose_y + pb * scale_px * 0.14),
        (far_x + pa * beam_half, far_y + pb * beam_half),
        (far_x - pa * beam_half, far_y - pb * beam_half),
    ]
    draw.polygon(beam_poly, fill=(254, 240, 138, round(alpha_byte * 0.24)))

    if v == "airplane":
        fuselage = [rot(scale_px * 0.65, 0), rot(scale_px * 0.2, scale_px * 0.10),
                    rot(-scale_px * 0.55, scale_px * 0.08), rot(-scale_px * 0.65, 0),
                    rot(-scale_px * 0.55, -scale_px * 0.08), rot(scale_px * 0.2, -scale_px * 0.10)]
        wings = [rot(scale_px * 0.18, 0), rot(-scale_px * 0.24, scale_px * 0.68),
                 rot(-scale_px * 0.36, scale_px * 0.64), rot(-scale_px * 0.12, 0),
                 rot(-scale_px * 0.36, -scale_px * 0.64), rot(-scale_px * 0.24, -scale_px * 0.68)]
        tail = [rot(-scale_px * 0.44, 0), rot(-scale_px * 0.62, scale_px * 0.24),
                rot(-scale_px * 0.66, scale_px * 0.20), rot(-scale_px * 0.56, 0),
                rot(-scale_px * 0.66, -scale_px * 0.20), rot(-scale_px * 0.62, -scale_px * 0.24)]
        for poly in (wings, tail, fuselage):
            draw.polygon(poly, fill=(248, 250, 252, alpha_byte), outline=(15, 23, 38, alpha_byte))
    else:
        hw, hh = scale_px * 0.58, scale_px * 0.26
        body = [rot(-hw, -hh), rot(hw, -hh), rot(hw, hh), rot(-hw, hh)]
        draw.polygon(body, fill=(248, 250, 252, alpha_byte), outline=(17, 24, 39, alpha_byte))
        windshield = [rot(hw * 0.35, -hh * 0.72), rot(hw * 0.80, -hh * 0.66),
                      rot(hw * 0.80, hh * 0.66), rot(hw * 0.35, hh * 0.72)]
        draw.polygon(windshield, fill=(30, 41, 59, alpha_byte))
        roof_stripe = [rot(-hw * 0.75, -hh * 0.45), rot(hw * 0.22, -hh * 0.45),
                       rot(hw * 0.22, hh * 0.45), rot(-hw * 0.75, hh * 0.45)]
        accent_c = (245, 158, 11, alpha_byte) if v == "train" else (203, 213, 225, alpha_byte)
        draw.polygon(roof_stripe, fill=accent_c)


def _iter_polygon_rings(geometry: dict[str, Any]) -> list[list[list[float]]]:
    gtype = str(geometry.get("type") or "")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return [coords[0]] if coords else []
    if gtype == "MultiPolygon":
        return [poly[0] for poly in coords if poly]
    return []


def _render_vector_map_overlays(
    canvas: Image.Image,
    size: tuple[int, int],
    project_fn: Any,
    osm_polygons: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    *,
    visible_fn: Any = None,
    out_pin_coords: dict[str, tuple[float, float]] | None = None,
    inset_bounds: tuple[int, int, int, int] | None = None,
    occlude_box: tuple[int, int, int, int] | None = None,
    occlude_alpha: float = 0.0,
    is_globe: bool = False,
) -> None:
    """Shared vector overlay renderer (zones, draw-once polygons, splines/routes/gaps/pulses, vehicles, fleet & pins)."""
    w, h = size
    safe_l, safe_t, safe_r, safe_b = inset_bounds or safe_rect(size)
    is_inset = inset_bounds is not None

    # 1. Translucent regional zones (e.g. freshwater plume, cool NW Europe zone, shifting rain belt, sea ice)
    zones = list(scene_cfg.get("zones") or [])
    if zones:
        z_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        zd = ImageDraw.Draw(z_layer, "RGBA")
        for zspec in zones:
            zdelay = float(zspec.get("delay", 0.06))
            zu = smoothstep((t_shot - zdelay) / max(0.08, float(zspec.get("reveal", 0.24))))
            if zu <= 0.02:
                continue
            zcol = resolve_color(zspec.get("color"), (56, 189, 248))
            fa = round(float(zspec.get("alpha", 0.26)) * 255 * zu)
            ea = round(float(zspec.get("outline_alpha", 0.55)) * 255 * zu)
            slide = zspec.get("slide_lat")
            dlat = 0.0
            if isinstance(slide, (list, tuple)) and len(slide) >= 2:
                su = smoothstep((t_shot - float(zspec.get("slide_delay", zdelay + 0.10))) / 0.45)
                dlat = float(slide[0]) + (float(slide[1]) - float(slide[0])) * su
            ztype = str(zspec.get("shape") or "polygon").lower()
            if ztype == "ellipse" and zspec.get("center"):
                clon, clat = float(zspec["center"][0]), float(zspec["center"][1])
                rx_d = float(zspec.get("rx_deg", 6.0))
                ry_d = float(zspec.get("ry_deg", 3.5))
                if bool(zspec.get("old_outline_dashed", False)):
                    old_pts = [
                        project_fn(clon + rx_d * math.cos(a), clat + ry_d * math.sin(a))
                        for a in [i * math.tau / 36 for i in range(37)]
                    ]
                    _draw_dashed_path(zd, old_pts, (226, 232, 240, round(170 * zu)), max(2, round(w * 0.003)))
                split_cfg = zspec.get("split_lon")
                core_offsets: tuple[float, ...] = (0.0,)
                core_scale = 1.0
                if isinstance(split_cfg, (list, tuple)) and len(split_cfg) >= 2:
                    sp_u = smoothstep((t_shot - float(zspec.get("split_delay", zdelay + 0.12))) / max(0.08, float(zspec.get("split_duration", 0.55))))
                    dlon = float(split_cfg[0]) + (float(split_cfg[1]) - float(split_cfg[0])) * sp_u
                    if abs(dlon) > 0.25:
                        core_offsets = (-dlon, dlon)
                        core_scale = 1.0 - 0.22 * sp_u
                crx = rx_d * core_scale
                cry = ry_d * (0.5 + 0.5 * core_scale)
                use_vortex = bool(zspec.get("vortex_rings", False))
                for off_lon in core_offsets:
                    cc_lon, cc_lat = clon + off_lon, clat + dlat
                    if visible_fn is not None and not any(visible_fn(cc_lon + crx * math.cos(a), cc_lat + cry * math.sin(a)) for a in (0.0, 1.5, 3.1, 4.7)):
                        continue
                    cur_pts = [
                        project_fn(cc_lon + crx * math.cos(a), cc_lat + cry * math.sin(a))
                        for a in [i * math.tau / 40 for i in range(41)]
                    ]
                    zd.polygon(cur_pts, fill=(zcol[0], zcol[1], zcol[2], fa), outline=(zcol[0], zcol[1], zcol[2], ea), width=max(2, round(w * 0.0028)))
                    if use_vortex:
                        for ri, (rscale, mix_w, arc_count) in enumerate(((1.18, 0.18, 4), (0.82, 0.48, 3), (0.48, 0.78, 2))):
                            pulse = rscale * (1.0 + 0.045 * math.sin(t_shot * 5.0 - ri * 1.1))
                            ring_pts = [
                                project_fn(cc_lon + crx * pulse * math.cos(a), cc_lat + cry * pulse * math.sin(a))
                                for a in [i * math.tau / 36 for i in range(37)]
                            ]
                            rcol = (
                                round(zcol[0] + (254 - zcol[0]) * mix_w),
                                round(zcol[1] + (240 - zcol[1]) * mix_w),
                                round(zcol[2] + (138 - zcol[2]) * mix_w),
                            )
                            zd.line(ring_pts, fill=(rcol[0], rcol[1], rcol[2], round((110 + 35 * ri) * zu)), width=max(2, round(w * 0.0024)))
                            rot = t_shot * (1.9 if ri % 2 == 0 else -2.4)
                            arc_span = math.tau / (arc_count * 2.2)
                            for ai in range(arc_count):
                                a0 = rot + ai * (math.tau / arc_count)
                                arc_pts = [
                                    project_fn(
                                        cc_lon + crx * pulse * math.cos(a0 + arc_span * (k / 8.0)),
                                        cc_lat + cry * pulse * math.sin(a0 + arc_span * (k / 8.0)),
                                    )
                                    for k in range(9)
                                ]
                                zd.line(arc_pts, fill=(rcol[0], rcol[1], rcol[2], round((195 + 25 * ri) * zu)), width=max(3, round(w * 0.0038)))
            elif zspec.get("points"):
                raw_pts = zspec["points"]
                if bool(zspec.get("old_outline_dashed", False)):
                    op = [project_fn(float(p[0]), float(p[1])) for p in raw_pts] + [project_fn(float(raw_pts[0][0]), float(raw_pts[0][1]))]
                    _draw_dashed_path(zd, op, (226, 232, 240, round(170 * zu)), max(2, round(w * 0.003)))
                cur_pts = [project_fn(float(p[0]), float(p[1]) + dlat) for p in raw_pts]
                if len(cur_pts) >= 3:
                    zd.polygon(cur_pts, fill=(zcol[0], zcol[1], zcol[2], fa), outline=(zcol[0], zcol[1], zcol[2], ea), width=max(2, round(w * 0.0028)))
            elif zspec.get("osm_id"):
                geom = (osm_polygons.get(str(zspec["osm_id"])) or {}).get("geometry")
                if geom:
                    for ring in _iter_polygon_rings(geom):
                        rpts = [project_fn(float(pt[0]), float(pt[1]) + dlat) for pt in ring[::max(1, len(ring) // 180)]]
                        if len(rpts) >= 3:
                            zd.polygon(rpts, fill=(zcol[0], zcol[1], zcol[2], fa), outline=(zcol[0], zcol[1], zcol[2], ea), width=2)
        if not is_inset and any(bool(z.get("blur", True)) for z in zones):
            z_layer = z_layer.filter(ImageFilter.GaussianBlur(radius=max(1.5, w * 0.005)))
        if inset_bounds is not None:
            clip_to_safe_rect(z_layer, inset_bounds)
        canvas.alpha_composite(z_layer)

    vec_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vec_layer, "RGBA")

    # 2. Geographic / Historical Polygons (supports draw-once trace_range + clean horizon runs + zoom-gated flag glow edges)
    instant_ov = bool(scene_cfg.get("instant_overlays", False))
    instant_flag = bool(scene_cfg.get("instant_flag_fill", False))
    shot_dur_s = max(1.0, float(scene_cfg.get("shot_dur_s", 5.5)))
    flag_fade_frac = max(0.04, 0.35 / shot_dur_s)
    z_cur_ov = float(scene_cfg.get("_cur_zoom", scene_cfg.get("zoom", 5.0)))
    zoom_border_gate = compute_zoom_gated_flag_alpha(z_cur_ov, 1.0)
    for pspec in scene_cfg.get("polygons") or []:
        p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
        p_entry = osm_polygons.get(p_id) or {}
        geom = pspec.get("geojson") or p_entry.get("geometry")
        if not geom:
            continue
        has_flag_fill = bool(p_entry.get("flag_png") and bool(pspec.get("flag_fill", True)))
        if has_flag_fill:
            if zoom_border_gate <= 1e-4 and not bool(pspec.get("keep_border_on_closeup", False)):
                continue
            delay = 0.0 if instant_flag else float(pspec.get("delay", 0.0))
            alpha_u = (1.0 if instant_flag else smoothstep((t_shot - delay) / flag_fade_frac)) * zoom_border_gate
        else:
            delay = 0.0 if instant_ov else float(pspec.get("delay", 0.04))
            alpha_u = 1.0 if instant_ov else smoothstep((t_shot - delay) / 0.16)
        if alpha_u <= 0.02:
            continue
        any_explicit_focus = any(isinstance(ps, dict) and bool(ps.get("focus", False)) for ps in (scene_cfg.get("polygons") or []))
        is_focus_poly = bool(pspec.get("focus", False)) if any_explicit_focus else True
        col = resolve_color(pspec.get("color"), (255, 212, 0) if is_focus_poly else (148, 163, 184))
        trace_rng = pspec.get("trace_range")
        if isinstance(trace_rng, (list, tuple)) and len(trace_rng) >= 2:
            tr0, tr1 = float(trace_rng[0]), float(trace_rng[1])
            trace_u = tr0 + (tr1 - tr0) * smoothstep((t_shot - delay) / max(0.10, float(pspec.get("trace_duration", 0.45))))
        else:
            trace_u = 1.0
        raw_fa = pspec.get("fill_alpha")
        def_fa = 0.28 if is_focus_poly else 0.0
        eff_fa = def_fa if raw_fa is None else float(raw_fa)
        fill_a = 0 if (has_flag_fill or not is_focus_poly or eff_fa <= 1e-4) else round(max(0.25, min(0.35, eff_fa)) * 255 * alpha_u * trace_u)
        edge_a = round((246 if is_focus_poly else 118) * alpha_u)
        if has_flag_fill and is_focus_poly:
            lw = max(2, min(3, round(w * 0.0028)))
        else:
            lw = max(2 if is_focus_poly else 1, round(w * float(pspec.get("width_ratio", (0.0032 if is_focus_poly else 0.0018)))))
        glow_outer_w = lw + (11 if is_focus_poly else 3)
        glow_inner_w = lw + (5 if is_focus_poly else 2)
        glow_outer_a = round(edge_a * (0.26 if is_focus_poly else 0.10))
        glow_inner_a = round(edge_a * (0.50 if is_focus_poly else 0.18))
        for ring in _iter_polygon_rings(geom):
            step = max(1, len(ring) // 240)
            sampled = ring[::step]
            if len(sampled) < 3:
                continue
            if visible_fn is None:
                pts = [project_fn(float(pt[0]), float(pt[1])) for pt in sampled]
                max_jump = max(abs(b[0] - a[0]) for a, b in zip(pts[:-1], pts[1:]))
                if max_jump > w * 0.55:
                    continue
                if not is_globe and len(pts) >= 4:
                    seg_lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:])]
                    if seg_lens and sorted(seg_lens)[len(seg_lens) // 2] > 22.0:
                        pts = _chaikin_smooth(pts + [pts[0]], iterations=1)[:-1]
                if trace_u >= 0.99:
                    if fill_a > 0:
                        vd.polygon(pts, fill=(col[0], col[1], col[2], fill_a))
                    vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], glow_outer_a), width=glow_outer_w, joint="curve")
                    vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], glow_inner_a), width=glow_inner_w, joint="curve")
                    vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], edge_a), width=lw, joint="curve")
                else:
                    sub, _, _ = _sample_polyline_slice(pts + [pts[0]], 0.0, trace_u)
                    if len(sub) >= 2:
                        vd.line(sub, fill=(col[0], col[1], col[2], glow_outer_a), width=glow_outer_w, joint="curve")
                        vd.line(sub, fill=(col[0], col[1], col[2], glow_inner_a), width=glow_inner_w, joint="curve")
                        vd.line(sub, fill=(col[0], col[1], col[2], edge_a), width=lw + 1, joint="curve")
                continue

            # Split across 3D horizon visibility seams so chords never shoot behind the globe
            vis_runs: list[list[tuple[float, float]]] = []
            cur_run: list[tuple[float, float]] = []
            all_vis = True
            for pt in sampled:
                ln, lt = float(pt[0]), float(pt[1])
                if visible_fn(ln, lt):
                    sx, sy = project_fn(ln, lt)
                    if cur_run and math.hypot(sx - cur_run[-1][0], sy - cur_run[-1][1]) > w * 0.38:
                        if len(cur_run) >= 2:
                            vis_runs.append(cur_run)
                        cur_run = []
                    cur_run.append((sx, sy))
                else:
                    all_vis = False
                    if len(cur_run) >= 2:
                        vis_runs.append(cur_run)
                    cur_run = []
            if len(cur_run) >= 2:
                vis_runs.append(cur_run)
            if not vis_runs:
                continue
            if all_vis and len(vis_runs) == 1 and len(vis_runs[0]) >= 3 and trace_u >= 0.99:
                pts = vis_runs[0]
                if fill_a > 0:
                    vd.polygon(pts, fill=(col[0], col[1], col[2], fill_a))
                vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], glow_outer_a), width=glow_outer_w, joint="curve")
                vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], glow_inner_a), width=glow_inner_w, joint="curve")
                vd.line(pts + [pts[0]], fill=(col[0], col[1], col[2], edge_a), width=lw, joint="curve")
            else:
                for run in vis_runs:
                    if trace_u >= 0.99:
                        vd.line(run, fill=(col[0], col[1], col[2], glow_outer_a), width=glow_outer_w, joint="curve")
                        vd.line(run, fill=(col[0], col[1], col[2], glow_inner_a), width=glow_inner_w, joint="curve")
                        vd.line(run, fill=(col[0], col[1], col[2], edge_a), width=lw, joint="curve")
                    else:
                        sub, _, _ = _sample_polyline_slice(run, 0.0, trace_u)
                        if len(sub) >= 2:
                            vd.line(sub, fill=(col[0], col[1], col[2], glow_inner_a), width=glow_inner_w, joint="curve")
                            vd.line(sub, fill=(col[0], col[1], col[2], edge_a), width=lw + 1, joint="curve")

    # 2b. Vietnam Sovereign Archipelago Zones (Hoàng Sa & Trường Sa) whenever VNM polygon includes them
    sovereign_pins_extra: list[dict[str, Any]] = []
    if not is_inset and not bool(scene_cfg.get("suppress_sovereign_labels", False)):
        seen_arch: set[str] = set()
        for pspec in scene_cfg.get("polygons") or []:
            if not isinstance(pspec, dict):
                continue
            if not bool(pspec.get("show_sovereign_archipelagos", True)):
                continue
            p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
            p_entry = osm_polygons.get(p_id) or {}
            archs = p_entry.get("sovereign_archipelagos")
            if not isinstance(archs, list) or not archs:
                continue
            p_delay = 0.0 if instant_ov else float(pspec.get("delay", 0.04))
            zu = 1.0 if instant_ov else smoothstep((t_shot - p_delay) / 0.18)
            if zu <= 0.04:
                continue
            for arch in archs:
                aid = str(arch.get("id") or "")
                if not aid or aid in seen_arch:
                    continue
                seen_arch.add(aid)
                layout = compute_sovereignty_archipelago_layout(arch, project_fn, visible_fn, size)
                if layout is None:
                    continue
                oval_pts = layout["oval_pts"]
                ov_cx, ov_cy = layout["centroid"]
                ov_x0, ov_y0, ov_x1, ov_y1 = layout["bbox"]
                ov_w, ov_h = layout["ov_w"], layout["ov_h"]
                lbl_lines = layout["lbl_lines"]

                # Render archipelago polygon + 1.5px 2x SSAA dashed golden border on padded local ROI
                pad_s = 12
                rx0 = max(0, int(math.floor(ov_x0)) - pad_s)
                ry0 = max(0, int(math.floor(ov_y0)) - pad_s)
                rx1 = min(w, int(math.ceil(ov_x1)) + pad_s)
                ry1 = min(h, int(math.ceil(ov_y1)) + pad_s)
                if rx1 > rx0 + 4 and ry1 > ry0 + 4:
                    rw_s, rh_s = rx1 - rx0, ry1 - ry0
                    roi_ss = Image.new("RGBA", (rw_s * 2, rh_s * 2), (0, 0, 0, 0))
                    rd_ss = ImageDraw.Draw(roi_ss, "RGBA")
                    pts_ss = [((p[0] - rx0) * 2.0, (p[1] - ry0) * 2.0) for p in oval_pts]
                    rd_ss.polygon(pts_ss, fill=(245, 158, 11, round(20 * zu)))
                    _draw_dashed_path(
                        rd_ss,
                        pts_ss,
                        (245, 158, 11, round(228 * zu)),
                        3,  # 3px in 2x SSAA -> crisp 1.5px anti-aliased golden stroke
                        dash_len=22.0,
                        gap_len=13.0,
                    )
                    roi_aa = roi_ss.resize((rw_s, rh_s), Image.Resampling.LANCZOS)
                    vec_layer.alpha_composite(roi_aa, (rx0, ry0))
                else:
                    vd.polygon(oval_pts, fill=(245, 158, 11, round(20 * zu)))
                    _draw_dashed_path(
                        vd, oval_pts, (245, 158, 11, round(228 * zu)),
                        max(1, round(w * 0.0018)), dash_len=11.0, gap_len=6.5,
                    )

                # Anchor label strictly to projected oval centroid (zero safe_rect clamping drift)
                if lbl_lines:
                    start_sz = min(round(w * 0.0155), max(10, round(ov_h * 0.22)))
                    min_sz = max(9, round(w * 0.011))
                    arch_font = get_font(min_sz, "bold")
                    for cand_sz in range(max(min_sz, start_sz), min_sz - 1, -1):
                        cand_font = get_font(cand_sz, "bold")
                        max_lw = max(
                            (vd.textbbox((0, 0), ln, font=cand_font)[2] - vd.textbbox((0, 0), ln, font=cand_font)[0])
                            for ln in lbl_lines
                        )
                        arch_font = cand_font
                        if max_lw <= ov_w * 0.90:
                            break
                    bboxes = [vd.textbbox((0, 0), ln, font=arch_font) for ln in lbl_lines]
                    l_heights = [bb[3] - bb[1] for bb in bboxes]
                    l_widths = [bb[2] - bb[0] for bb in bboxes]
                    gap_y = max(2, round(arch_font.size * 0.22))
                    blk_h = sum(l_heights) + gap_y * max(0, len(lbl_lines) - 1)
                    cx_draw, cy_draw = layout["label_center"]
                    cur_y = cy_draw - blk_h * 0.5
                    sw = max(2, round(w * 0.0020))
                    fill_col = (255, 241, 196, round(242 * zu))
                    stroke_col = (6, 12, 22, round(220 * zu))
                    for ln, bb, lw_i, lh_i in zip(lbl_lines, bboxes, l_widths, l_heights):
                        tx = cx_draw - lw_i * 0.5 - bb[0]
                        ty = cur_y - bb[1]
                        vd.text(
                            (tx, ty),
                            ln,
                            font=arch_font,
                            fill=fill_col,
                            stroke_width=sw,
                            stroke_fill=stroke_col,
                        )
                        cur_y += lh_i + gap_y

    # 3. Routes + Continuity Slices + Gaps + Patch Reveals + Flow Pulses + Top-Down Vehicles
    for rspec in scene_cfg.get("routes") or []:
        pts_raw = rspec.get("points") or []
        if len(pts_raw) < 2:
            continue
        delay = 0.0 if instant_ov else float(rspec.get("delay", 0.08))
        draw_dur = max(0.08, float(rspec.get("draw_duration", 0.42)))
        prog_rng = rspec.get("progress_range")
        start_p = float(rspec.get("start_progress", 0.0))
        ease_u = smoothstep((t_shot - delay) / draw_dur)
        if isinstance(prog_rng, (list, tuple)) and len(prog_rng) >= 2:
            pr0, pr1 = float(prog_rng[0]), float(prog_rng[1])
            prog = pr0 + (pr1 - pr0) * ease_u
        else:
            prog = start_p + (1.0 - start_p) * ease_u
        if prog <= 0.01:
            continue

        geo_pts = [(float(p[0]), float(p[1])) for p in pts_raw]
        if bool(rspec.get("reverse_flow", False)):
            geo_pts = list(reversed(geo_pts))
        if bool(rspec.get("smooth", True)):
            geo_pts = _chaikin_smooth(geo_pts, iterations=2)
        if visible_fn is not None:
            screen_pts = [project_fn(lon, lat) for lon, lat in geo_pts if visible_fn(lon, lat)]
        else:
            screen_pts = [project_fn(lon, lat) for lon, lat in geo_pts]
        if len(screen_pts) < 2:
            continue

        rcol = resolve_color(rspec.get("color"), (56, 189, 248))
        lw = max(3 if not is_inset else 2, round(w * float(rspec.get("width_ratio", 0.0056 if not is_inset else 0.0038))))
        gap_rng = rspec.get("gap_range")
        patch_rng = rspec.get("patch_range")
        segments_to_draw: list[tuple[list[tuple[float, float]], tuple[int, int, int], bool]] = []

        if isinstance(gap_rng, (list, tuple)) and len(gap_rng) >= 2:
            g0, g1 = float(gap_rng[0]), float(gap_rng[1])
            gap_open = smoothstep((t_shot - float(rspec.get("gap_delay", 0.16))) / 0.18) if not rspec.get("gap_open", False) else 1.0
            eff_g0 = 0.5 * (g0 + g1) - 0.5 * (g1 - g0) * gap_open
            eff_g1 = 0.5 * (g0 + g1) + 0.5 * (g1 - g0) * gap_open
            left_pts, l_end, _ = _sample_polyline_slice(screen_pts, 0.0, min(prog, eff_g0))
            right_pts, r_end, _ = _sample_polyline_slice(screen_pts, eff_g1, prog)
            if len(left_pts) >= 2:
                segments_to_draw.append((left_pts, rcol, bool(rspec.get("dashed", False))))
            if len(right_pts) >= 2:
                segments_to_draw.append((right_pts, rcol, bool(rspec.get("dashed", False))))
            head_xy, head_angle = (r_end if right_pts else l_end), 0.0
            if patch_rng is None and gap_open > 0.2:
                # Glowing red break markers at both cable ends
                for bx, by in ([l_end] if left_pts else []) + ([right_pts[0]] if right_pts else []):
                    br = max(5, round(lw * 1.45))
                    vd.ellipse((bx - br - 3, by - br - 3, bx + br + 3, by + br + 3), fill=(239, 68, 68, 120))
                    vd.ellipse((bx - br, by - br, bx + br, by + br), fill=(255, 89, 100, 245), outline=(255, 255, 255, 230), width=2)
            if isinstance(patch_rng, (list, tuple)) and len(patch_rng) >= 2:
                pg0, pg1 = float(patch_rng[0]), float(patch_rng[1])
                pu = smoothstep((t_shot - float(rspec.get("patch_delay", 0.12))) / 0.28)
                pcol = resolve_color(rspec.get("patch_color"), (125, 249, 255))
                patch_pts, _, _ = _sample_polyline_slice(screen_pts, pg0, pg0 + (pg1 - pg0) * pu)
                if len(patch_pts) >= 2:
                    segments_to_draw.append((patch_pts, pcol, False))
        else:
            drawn_pts, head_xy, head_angle = _sample_polyline_slice(screen_pts, 0.0, prog)
            if len(drawn_pts) >= 2:
                segments_to_draw.append((drawn_pts, rcol, bool(rspec.get("dashed", False))))

        white_core = bool(rspec.get("white_core", True))
        core_w = max(2, round(lw * 0.48))
        moving_arrows = bool(rspec.get("moving_arrows", rspec.get("animated_arrow", False)))

        for seg_idx, (seg_pts, scol, is_dashed) in enumerate(segments_to_draw):
            use_dash = bool(is_dashed)
            vd.line(seg_pts, fill=(scol[0], scol[1], scol[2], 84), width=lw + 10, joint="curve")
            if use_dash:
                d_len = max(12.0, w * 0.017)
                g_len = max(7.0, w * 0.010)
                phase_px = (t_shot * (d_len + g_len) * 3.2) % (d_len + g_len)
                cum = 0.0
                for pa, pb in zip(seg_pts[:-1], seg_pts[1:]):
                    dseg = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                    if dseg <= 0.5:
                        continue
                    cur = 0.0
                    while cur < dseg:
                        mod_p = (cum + cur - phase_px) % (d_len + g_len)
                        step_p = min(dseg - cur, (d_len - mod_p) if mod_p < d_len else (d_len + g_len - mod_p))
                        u0 = cur / dseg
                        u1 = (cur + step_p) / dseg
                        if mod_p < d_len:
                            p_a = (pa[0] + (pb[0] - pa[0]) * u0, pa[1] + (pb[1] - pa[1]) * u0)
                            p_b = (pa[0] + (pb[0] - pa[0]) * u1, pa[1] + (pb[1] - pa[1]) * u1)
                            vd.line([p_a, p_b], fill=(scol[0], scol[1], scol[2], 244), width=lw + 2, joint="curve")
                            if white_core:
                                vd.line([p_a, p_b], fill=(255, 255, 255, 245), width=core_w, joint="curve")
                        cur += max(0.5, step_p)
                    cum += dseg
            else:
                vd.line(seg_pts, fill=(8, 12, 20, 175), width=lw + 6, joint="curve")
                vd.line(seg_pts, fill=(scol[0], scol[1], scol[2], 245), width=lw + 2, joint="curve")
                if white_core:
                    vd.line(seg_pts, fill=(255, 255, 255, 245), width=core_w, joint="curve")

            if moving_arrows and occlude_alpha < 0.72:
                arr_cnt = int(rspec.get("arrow_count", 3))
                arr_phase = (t_shot * float(rspec.get("arrow_speed", 0.55))) % 1.0
                c_len = max(10.0, w * (0.011 if is_inset else 0.015))
                c_w = c_len * 0.58
                for ak in range(arr_cnt):
                    au = (arr_phase + ak / max(1, arr_cnt)) % 1.0
                    sub_a, axy, aang = _sample_polyline_slice(seg_pts, 0.0, max(0.03, au))
                    if len(sub_a) < 2:
                        continue
                    ca, sa = math.cos(ang := aang), math.sin(ang)
                    tip_a = (axy[0] + ca * c_len * 0.55, axy[1] + sa * c_len * 0.55)
                    back_a = (axy[0] - ca * c_len * 0.40, axy[1] - sa * c_len * 0.40)
                    wl = (back_a[0] - sa * c_w, back_a[1] + ca * c_w)
                    wr = (back_a[0] + sa * c_w, back_a[1] - ca * c_w)
                    vd.polygon([tip_a, wl, axy, wr], fill=(255, 255, 255, 242), outline=(scol[0], scol[1], scol[2], 235))

            # Luminous flow pulses (halting before unpatched break gap; settle in Phase C & dim behind widget)
            stop_at_gap = bool(rspec.get("pulse_stop_at_gap", isinstance(gap_rng, (list, tuple)) and patch_rng is None))
            if bool(rspec.get("pulses", False)) and (not stop_at_gap or seg_idx == 0) and occlude_alpha < 0.72:
                n_pulses = int(rspec.get("pulse_count", 1 if is_globe else 2))
                eff_t_pulse = min(t_shot, 0.78)
                phase_off = eff_t_pulse * float(rspec.get("pulse_speed", 1.15))
                p_fade = max(0.0, 1.0 - occlude_alpha * 1.15)
                for pk in range(n_pulses):
                    pu_pos = (phase_off + pk / max(1, n_pulses)) % 1.0
                    sub_p, pxy, _ = _sample_polyline_slice(seg_pts, 0.0, max(0.02, pu_pos))
                    if sub_p and p_fade > 0.08:
                        pr_p = max(4, round(lw * 1.15))
                        vd.ellipse((pxy[0] - pr_p - 3, pxy[1] - pr_p - 3, pxy[0] + pr_p + 3, pxy[1] + pr_p + 3), fill=(255, 255, 255, round(130 * p_fade)))
                        vd.ellipse((pxy[0] - pr_p, pxy[1] - pr_p, pxy[0] + pr_p, pxy[1] + pr_p), fill=(255, 255, 255, round(250 * p_fade)))

        vehicle = rspec.get("vehicle")
        if vehicle and segments_to_draw:
            vtint = resolve_color(rspec.get("vehicle_color"), (112, 217, 255)) if rspec.get("vehicle_color") else None
            _draw_topdown_vehicle(
                vd, str(vehicle), head_xy[0], head_xy[1], head_angle,
                scale_px=max(22.0, w * float(rspec.get("vehicle_scale", 0.056))), alpha_byte=248, tint=vtint,
                target_layer=vec_layer,
            )
        elif segments_to_draw and bool(rspec.get("animated_arrow", True)):
            # Smooth illuminated directional arrowhead at route lead
            ah_len = max(13.0, w * (0.014 if is_inset else 0.020))
            ah_w = ah_len * 0.62
            ca, sa = math.cos(head_angle), math.sin(head_angle)
            tip = (head_xy[0] + ca * ah_len * 0.65, head_xy[1] + sa * ah_len * 0.65)
            back_c = (head_xy[0] - ca * ah_len * 0.45, head_xy[1] - sa * ah_len * 0.45)
            wing_l = (back_c[0] - sa * ah_w, back_c[1] + ca * ah_w)
            wing_r = (back_c[0] + sa * ah_w, back_c[1] - ca * ah_w)
            notch = (head_xy[0] - ca * ah_len * 0.16, head_xy[1] - sa * ah_len * 0.16)
            vd.polygon([tip, wing_l, notch, wing_r], fill=(255, 224, 96, 250), outline=(255, 255, 255, 240))

    # 4b. 3D Diorama Landmark Props rendered via Blender 5.3 isometric RGBA sprites
    for dp in (scene_cfg.get("diorama_props") or []):
        if not isinstance(dp, dict) or not dp.get("asset_id") or is_inset:
            continue
        dp_delay = float(dp.get("delay", 0.12))
        dp_u = smoothstep((t_shot - dp_delay) / 0.42)
        if dp_u <= 0.03:
            continue
        lon_d, lat_d = float(dp["lon"]), float(dp["lat"])
        if visible_fn is not None and not visible_fn(lon_d, lat_d):
            continue
        px_d, py_d = project_fn(lon_d, lat_d)
        off_xy = dp.get("offset_xy") or [0.0, 0.0]
        px_d += float(off_xy[0]) * w
        py_d += float(off_xy[1]) * h
        if not (safe_l + 28 <= px_d <= safe_r - 28 and safe_t + 36 <= py_d <= safe_b - 36):
            continue
        if occlude_box is not None and occlude_alpha > 0.25:
            ox0, oy0, ox1, oy1 = occlude_box
            if (ox0 - 24) <= px_d <= (ox1 + 24) and (oy0 - 24) <= py_d <= (oy1 + 24):
                continue
        aid_dp = str(dp["asset_id"]).strip()
        dsheet = _load_blocky_sprite_sheet(f"{aid_dp}_4view.png")
        if dsheet is None:
            continue
        v_idx = int(dp.get("view", 0)) % 4
        vx0, vy0 = (v_idx % 2) * 512, (v_idx // 2) * 512
        dcell = dsheet.crop((vx0, vy0, vx0 + 512, vy0 + 512))
        ut = min(1.0, max(0.0, (t_shot - dp_delay) / 0.42))
        pop_mul = 1.0 + 2.15 * ((ut - 1.0) ** 3) + 1.15 * ((ut - 1.0) ** 2)
        pop_mul = max(0.05, min(1.06, pop_mul))
        sink_py = (1.0 - min(1.0, pop_mul)) * 22.0
        dp_px = max(72.0, w * float(dp.get("scale", 0.145)) * pop_mul)
        _paste_blocky_sprite(
            vec_layer, dcell, px_d, py_d + sink_py, dp_px,
            alpha_mul=min(1.0, dp_u * 1.15), shadow=True,
        )

    # 4. Fleet cluster markers (for historical maritime engagements without fake exact GPS)
    for fm in scene_cfg.get("fleet_markers") or []:
        fdelay = float(fm.get("delay", 0.04))
        falpha = smoothstep((t_shot - fdelay) / 0.14)
        if falpha <= 0.02:
            continue
        lon, lat = float(fm["lon"]), float(fm["lat"])
        if visible_fn is not None and not visible_fn(lon, lat):
            continue
        fx, fy = project_fn(lon, lat)
        base_col = resolve_color(fm.get("color"), (112, 217, 255))
        if bool(fm.get("state_fade_to_gray", False)):
            fu = smoothstep((t_shot - float(fm.get("fade_delay", 0.18))) / 0.55)
            gray = (98, 105, 117)
            base_col = tuple(round(base_col[c] + (gray[c] - base_col[c]) * fu) for c in range(3))  # type: ignore[assignment]
        heading = math.radians(float(fm.get("heading_deg", 0.0)))
        if bool(fm.get("event_pulse", False)):
            ring_u = (t_shot * 1.4) % 1.0
            rr = max(14, round(w * (0.020 + 0.045 * ring_u)))
            ra = round(185 * (1.0 - ring_u) * falpha)
            vd.ellipse((fx - rr, fy - rr, fx + rr, fy + rr), outline=(255, 130, 116, ra), width=max(2, round(w * 0.004)))
        count = max(1, min(5, int(fm.get("count", 3))))
        spacing = max(12.0, w * 0.024)
        for idx in range(count):
            off = (idx - (count - 1) * 0.5) * spacing
            ox = fx + math.sin(heading) * off
            oy = fy - math.cos(heading) * off
            _draw_topdown_vehicle(vd, "warship", ox, oy, heading, scale_px=max(18.0, w * 0.032), alpha_byte=round(240 * falpha), tint=base_col)

    if inset_bounds is not None:
        clip_to_safe_rect(vec_layer, inset_bounds)
    canvas.alpha_composite(vec_layer)

    if occlude_box is not None and occlude_alpha > 0.02 and not is_inset:
        ox0, oy0, ox1, oy1 = occlude_box
        scrim_l = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(scrim_l, "RGBA").rounded_rectangle(
            (max(safe_l, ox0 - 16), max(safe_t, oy0 - 12), min(safe_r, ox1 + 16), min(safe_b, oy1 + 12)),
            radius=20,
            fill=(6, 11, 20, round(128 * occlude_alpha)),
        )
        canvas.alpha_composite(scrim_l.filter(ImageFilter.GaussianBlur(10)))

    # 4b. Tactical War Animation Pack (V23.5): stateless per-shot layer cleanly isolated from prior shots
    tactical_cfg = scene_cfg.get("tactical_overlays")
    if isinstance(tactical_cfg, dict) and tactical_cfg and not is_inset:
        render_tactical_war_layer(
            canvas,
            size,
            project_fn,
            visible_fn,
            tactical_cfg,
            t_shot,
            shot_dur_s=float(scene_cfg.get("shot_dur_s") or 5.0),
            avoid_boxes=list(scene_cfg.get("tactical_avoid_boxes") or []),
            inset_bounds=inset_bounds,
        )

    # 4c. Native MapEffect Engine Layers (V23.5.2 L2..L5 via VisualHarmonyCoordinator, stateless per-shot)
    me_layers = scene_cfg.get("mapeffect_layers")
    glb_boxes: list[tuple[int, int, int, int]] = []
    if isinstance(me_layers, dict) and me_layers and not is_inset:
        from .mapeffect_engine import VisualHarmonyCoordinator
        coord = VisualHarmonyCoordinator()
        coord.begin_shot(str(scene_cfg.get("id") or "shot"))
        coord.render_overlays_l2_to_l5(
            canvas,
            size,
            project_fn,
            me_layers,
            t_shot,
            cur_zoom=z_cur_ov,
            pitch_deg=float(scene_cfg.get("tilt_deg", 35.0)),
            bearing_deg=float(scene_cfg.get("bearing_deg", scene_cfg.get("heading_deg", 0.0))),
            visible_fn=visible_fn,
            pin_top_min_y=int(scene_cfg.get("pin_top_min_y") or 0),
            occlude_box=(occlude_box if (occlude_box is not None and occlude_alpha > 0.1) else None),
            out_object_boxes=glb_boxes,
        )
        scene_cfg["_last_glb_boxes"] = glb_boxes
        if out_pin_coords is not None and isinstance(me_layers.get("callout"), dict):
            co = me_layers["callout"]
            if "lon" in co and "lat" in co:
                clon, clat = float(co["lon"]), float(co["lat"])
                if visible_fn is None or visible_fn(clon, clat):
                    out_pin_coords["__callout__"] = project_fn(clon, clat)

    # 5. Crisp map pins + circular flag badges (clamped inside safe-zone, collision-avoided, deduplicated & occluded behind widgets)
    pin_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pin_layer, "RGBA")
    fnt_lbl = get_font(max(11 if is_inset else 13, round(w * (0.017 if is_inset else 0.022))), "extrabold")
    placed_pin_boxes: list[tuple[int, int, int, int]] = [
        (0, round(h * 0.12), w, max(round(h * 0.22), int(scene_cfg.get("pin_top_min_y") or 0))),
        *glb_boxes,
    ]
    seen_pin_labels: set[str] = set()
    seen_pin_ids: set[str] = set()
    me_v2_labels: set[str] = set()
    me_v2_pts: list[tuple[float, float]] = []
    has_me_primary_callout = False
    if isinstance(me_layers, dict) and not is_inset:
        has_me_primary_callout = isinstance(me_layers.get("callout"), dict)
        for mp in (me_layers.get("pins_v2") or []):
            if not isinstance(mp, dict):
                continue
            mlbl = re.sub(r"\s+", " ", normalize_render_glyphs(str(mp.get("label") or "")).strip()).upper()
            if mlbl:
                me_v2_labels.add(mlbl)
            if "lon" in mp and "lat" in mp:
                mlon, mlat = float(mp["lon"]), float(mp["lat"])
                if visible_fn is None or visible_fn(mlon, mlat):
                    me_v2_pts.append(project_fn(mlon, mlat))
    flag_png_by_iso2 = {
        str(v.get("flag_iso2") or "").lower(): str(v.get("flag_png") or "")
        for v in osm_polygons.values()
        if isinstance(v, dict)
        and v.get("flag_iso2")
        and v.get("flag_png")
        and (str(v.get("flag_iso2") or "").lower() != "vn" or bool(v.get("sovereign_archipelagos")))
    }

    def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int], pad: int = 6) -> bool:
        return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])

    all_pins = list(scene_cfg.get("pins") or []) + sovereign_pins_extra
    for idx, pin in enumerate(all_pins):
        delay = 0.0 if (instant_ov and not pin.get("delay")) else float(pin.get("delay", 0.08))
        alpha_u = 1.0 if (instant_ov and delay <= 0.01) else smoothstep((t_shot - delay) / 0.14)
        if alpha_u <= 0.02:
            continue
        lon, lat = float(pin["lon"]), float(pin["lat"])
        if visible_fn is not None and not visible_fn(lon, lat):
            continue
        sx, sy = project_fn(lon, lat)
        if sx < -48.0 or sx > w + 48.0 or sy < -48.0 or sy > h + 48.0:
            continue
        pid = str(pin.get("id") or pin.get("label") or f"pin_{idx}").strip()
        style = str(pin.get("style") or "dark_card")
        is_sov_compact = bool(pin.get("_compact_sovereign", False))
        raw_lbl = normalize_render_glyphs(str(pin.get("label") or "").strip())
        label = raw_lbl if is_sov_compact else raw_lbl.upper()
        dedup_lbl = re.sub(r"\s+", " ", label).strip().upper()
        if pid and not pid.startswith("pin_") and pid in seen_pin_ids:
            continue
        if dedup_lbl and dedup_lbl in seen_pin_labels:
            continue
        if pid and not pid.startswith("pin_"):
            seen_pin_ids.add(pid)
        if dedup_lbl:
            seen_pin_labels.add(dedup_lbl)
        if out_pin_coords is not None and pid:
            out_pin_coords[pid] = (sx, sy)
        if not is_sov_compact and (
            (dedup_lbl and dedup_lbl in me_v2_labels)
            or any(math.hypot(sx - mx, sy - my) <= 14.0 for mx, my in me_v2_pts)
        ):
            continue
        pin_font = get_font(max(10, round(w * 0.017)), "extrabold") if (is_sov_compact and not is_inset) else fnt_lbl
        pr = max(4 if is_inset else 6, round(w * (0.0055 if is_inset else 0.0085)))

        pin_iso2 = str(pin.get("flag_iso2") or "").strip().lower()
        pin_osm_id = str(pin.get("osm_id") or pin.get("polygon_id") or "").strip()
        has_vnm_sov_poly = bool(
            pin_osm_id and isinstance(osm_polygons.get(pin_osm_id), dict)
            and osm_polygons[pin_osm_id].get("sovereign_archipelagos")
        ) or ("vn" in flag_png_by_iso2 and bool(pin.get("allow_vn_sovereign_flag")))
        pin_flag_png = ""
        if pin_iso2 != "vn" or has_vnm_sov_poly:
            if pin.get("flag_png"):
                pin_flag_png = str(pin["flag_png"])
            elif pin_osm_id and isinstance(osm_polygons.get(pin_osm_id), dict):
                e_iso2 = str(osm_polygons[pin_osm_id].get("flag_iso2") or "").lower()
                if e_iso2 != "vn" or bool(osm_polygons[pin_osm_id].get("sovereign_archipelagos")):
                    pin_flag_png = str(osm_polygons[pin_osm_id].get("flag_png") or "")
            elif pin_iso2 and pin_iso2 in flag_png_by_iso2:
                pin_flag_png = flag_png_by_iso2[pin_iso2]

        bx = by = bw = bh = 0
        tb = (0, 0, 0, 0)
        flag_thumb: Image.Image | None = None
        flag_d = 0
        flag_gap = 0
        pad_x = round(w * (0.010 if is_inset else 0.016))
        pad_y = round(h * (0.004 if is_inset else 0.0055))
        lbl_alpha = alpha_u
        dot_alpha = alpha_u
        if label:
            tb = pd.textbbox((0, 0), label, font=pin_font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            if pin_flag_png and not is_inset:
                flag_d = max(18, round(th * 1.25))
                flag_thumb = _load_flag_thumb(pin_flag_png, flag_d, dark_ring=(style in {"white_pill", "yellow_tag", "amber_badge"}))
                if flag_thumb is not None:
                    flag_gap = max(6, round(w * 0.010))
                else:
                    flag_d = 0
            bw = tw + pad_x * 2 + (flag_d + flag_gap if flag_thumb is not None else 0)
            bh = max(th + pad_y * 2, (flag_d + 8) if flag_thumb is not None else 0)
            offset_dir = str(pin.get("label_pos") or "above").lower()
            dx_off = float(pin.get("dx", 0.0)) * w
            dy_off = float(pin.get("dy", 0.0)) * h

            top_bound = max(safe_t + 4, int(scene_cfg.get("pin_top_min_y") or (safe_t + 4))) if not is_inset else (safe_t + 4)

            def _cand_rect(dir_name: str, extra_step: int = 0) -> tuple[int, int, int, int]:
                cx_r = round(sx - bw * 0.5 + dx_off)
                if dir_name == "below":
                    cy_r = round(sy + pr + 8 + dy_off + extra_step * (bh + 8))
                elif dir_name == "left":
                    cx_r = round(sx - bw - pr - 10 + dx_off)
                    cy_r = round(sy - bh * 0.5 + dy_off)
                elif dir_name == "right":
                    cx_r = round(sx + pr + 10 + dx_off)
                    cy_r = round(sy - bh * 0.5 + dy_off)
                else:
                    cy_r = round(sy - pr - bh - 8 + dy_off - extra_step * (bh + 8))
                cx_r = max(safe_l + 4, min(safe_r - bw - 4, cx_r))
                cy_r = max(top_bound, min(safe_b - bh - 4, cy_r))
                return (cx_r, cy_r, cx_r + bw, cy_r + bh)

            pref_dir = "below" if (offset_dir == "above" and sy < top_bound + bh + 18) else offset_dir
            cand_order = [pref_dir] + [d for d in ("above", "below", "left", "right") if d != pref_dir]
            avoid_boxes = list(placed_pin_boxes)
            if occlude_box is not None and not is_inset and occlude_alpha > 0.20:
                avoid_boxes.append(tuple(int(v) for v in occlude_box))
            chosen = _cand_rect(pref_dir, 0)
            best_ov = 10 ** 12
            found_free = False
            for step_k in (0, 1, 2, 3):
                for cname in cand_order:
                    crect = _cand_rect(cname, step_k)
                    if not any(_rects_overlap(crect, prev_r, pad=14) for prev_r in avoid_boxes):
                        chosen = crect
                        found_free = True
                        break
                    ov_area = sum(
                        max(0, min(crect[2], prev_r[2] + 14) - max(crect[0], prev_r[0] - 14))
                        * max(0, min(crect[3], prev_r[3] + 14) - max(crect[1], prev_r[1] - 14))
                        for prev_r in avoid_boxes
                    )
                    if ov_area < best_ov:
                        best_ov = ov_area
                        chosen = crect
                if found_free:
                    break
            bx, by = chosen[0], chosen[1]

            if (has_me_primary_callout or me_v2_labels) and not is_sov_compact and not is_inset:
                lbl_alpha = 0.0
            elif occlude_box is not None and not is_inset and _rects_overlap((bx, by, bx + bw, by + bh), occlude_box, pad=12):
                if is_sov_compact:
                    lbl_alpha = max(alpha_u * 0.92, lbl_alpha)
                    dot_alpha = max(alpha_u * 0.92, dot_alpha)
                else:
                    lbl_alpha = alpha_u * max(0.0, 1.0 - 1.35 * occlude_alpha)
                    dot_alpha = alpha_u * max(0.18, 1.0 - 0.85 * occlude_alpha)
            elif not found_free and not is_sov_compact and not is_inset and avoid_boxes:
                # Hide colliding secondary pin text rather than overlapping Title / Card / GLB
                lbl_alpha = 0.0
        elif occlude_box is not None and not is_inset and not is_sov_compact:
            ox0, oy0, ox1, oy1 = occlude_box
            if (ox0 - 10) <= sx <= (ox1 + 10) and (oy0 - 10) <= sy <= (oy1 + 10):
                dot_alpha = alpha_u * max(0.18, 1.0 - 0.85 * occlude_alpha)

        a_dot = round(245 * dot_alpha)
        if dot_alpha > 0.04:
            if bool(pin.get("hud_ring", False)) and not is_inset:
                hud_sheet = _load_blocky_sprite_sheet("vebay_fx_hud_ring_4view.png")
                hr = max(24, round(w * 0.036))
                if hud_sheet is not None:
                    hcell = hud_sheet.crop((0, 0, 512, 512)).resize((hr * 2, hr * 2), Image.Resampling.BILINEAR)
                    hrot = hcell.rotate(-(t_shot * 54.0 + idx * 30.0), resample=Image.Resampling.BILINEAR)
                    if dot_alpha < 0.99:
                        ha = hrot.getchannel("A").point(lambda p: round(p * dot_alpha * 0.78))
                        hrot.putalpha(ha)
                    else:
                        ha = hrot.getchannel("A").point(lambda p: round(p * 0.78))
                        hrot.putalpha(ha)
                    pin_layer.alpha_composite(hrot, (round(sx - hrot.width * 0.5), round(sy - hrot.height * 0.5)))
                else:
                    rot_deg = t_shot * 54.0
                    ring_r = hr * 0.78
                    for a0 in (0.0, 120.0, 240.0):
                        pd.arc((sx - ring_r, sy - ring_r, sx + ring_r, sy + ring_r), rot_deg + a0, rot_deg + a0 + 75.0, fill=(255, 212, 0, round(185 * dot_alpha)), width=2)
            if bool(pin.get("pulse", False)):
                pu = (min(t_shot, 0.78) * 1.45 + idx * 0.2) % 1.0
                ppr = pr + round(w * 0.026 * pu)
                pd.ellipse((sx - ppr, sy - ppr, sx + ppr, sy + ppr), outline=(255, 200, 88, round(195 * (1.0 - pu) * dot_alpha)), width=2)
            pd.ellipse((sx - pr - 3, sy - pr - 3, sx + pr + 3, sy + pr + 3), fill=(8, 12, 20, round(185 * dot_alpha)))
            pd.ellipse((sx - pr, sy - pr, sx + pr, sy + pr), fill=(255, 255, 255, a_dot), outline=(255, 212, 0, a_dot), width=2)

        if label and lbl_alpha > 0.04:
            a_lbl = round(245 * lbl_alpha)
            if style == "editorial_tag":
                bg, fg, bd = (10, 16, 28, round(226 * lbl_alpha)), (248, 250, 252, a_lbl), (255, 212, 0, round(205 * lbl_alpha))
            elif style == "yellow_tag":
                bg, fg, bd = (255, 212, 0, a_lbl), (17, 24, 39, a_lbl), (255, 255, 255, round(190 * lbl_alpha))
            elif style == "white_pill":
                bg, fg, bd = (248, 250, 252, a_lbl), (17, 24, 39, a_lbl), (15, 23, 38, round(120 * lbl_alpha))
            elif style == "amber_badge":
                bg, fg, bd = (245, 158, 11, a_lbl), (17, 24, 39, a_lbl), (255, 255, 255, round(210 * lbl_alpha))
            elif style == "coral_badge":
                bg, fg, bd = (255, 77, 79, a_lbl), (255, 255, 255, a_lbl), (255, 255, 255, round(210 * lbl_alpha))
            else:
                bg, fg, bd = (15, 23, 38, round(235 * lbl_alpha)), (248, 250, 252, a_lbl), (255, 255, 255, round(140 * lbl_alpha))

            mid_bx = bx + bw * 0.5
            mid_by = by + (bh if by + bh < sy else 0)
            if abs(mid_by - sy) > pr + 6:
                pd.line([(sx, sy), (mid_bx, mid_by)], fill=(255, 255, 255, round(205 * lbl_alpha)), width=2)
                if style == "editorial_tag":
                    ang_p = math.atan2(sy - mid_by, sx - mid_bx)
                    tip_p = (sx - math.cos(ang_p) * (pr + 2), sy - math.sin(ang_p) * (pr + 2))
                    b1 = (tip_p[0] - math.cos(ang_p - 0.55) * 9, tip_p[1] - math.sin(ang_p - 0.55) * 9)
                    b2 = (tip_p[0] - math.cos(ang_p + 0.55) * 9, tip_p[1] - math.sin(ang_p + 0.55) * 9)
                    pd.polygon([tip_p, b1, b2], fill=(255, 212, 0, round(235 * lbl_alpha)))
            pd.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6 if style == "editorial_tag" else 8, fill=bg, outline=bd, width=1 if style == "editorial_tag" else 2)
            if flag_thumb is not None:
                fx_pos = bx + max(5, round(pad_x * 0.7))
                fy_pos = round(by + (bh - flag_d) * 0.5)
                if lbl_alpha < 0.99:
                    f_copy = flag_thumb.copy()
                    a_ch = f_copy.getchannel("A").point(lambda v: round(v * lbl_alpha))
                    f_copy.putalpha(a_ch)
                    pin_layer.paste(f_copy, (fx_pos, fy_pos), f_copy)
                else:
                    pin_layer.paste(flag_thumb, (fx_pos, fy_pos), flag_thumb)
                text_x = fx_pos + flag_d + flag_gap - tb[0]
            else:
                text_x = bx + (bw - tw) * 0.5 - tb[0]
            pd.text((text_x, by + (bh - th) * 0.5 - tb[1]), label, font=pin_font, fill=fg)
            placed_pin_boxes.append((bx, by, bx + bw, by + bh))

    if inset_bounds is not None:
        clip_to_safe_rect(pin_layer, inset_bounds)
    canvas.alpha_composite(pin_layer)


_ESRI_GLOBE_LOCK = threading.Lock()
_ESRI_GLOBE_MIPS: tuple[np.ndarray, ...] | None = None


def _esri_equirectangular(zoom: int) -> np.ndarray:
    """Reproject native XYZ tile rows to the globe's longitude/latitude grid."""
    tiles = 1 << zoom
    width = tiles * 256
    height = width // 2
    globe = np.zeros((height, width, 3), dtype=np.uint8)
    latitude = np.linspace(90.0, -90.0, height)
    covered = np.abs(latitude) <= MAX_MERCATOR_LAT
    radians = np.radians(np.clip(latitude, -MAX_MERCATOR_LAT, MAX_MERCATOR_LAT))
    source_y = np.clip((1.0 - np.arcsinh(np.tan(radians)) / math.pi) * width / 2 - 0.5, 0, width - 1)
    # Longitude zero in the renderer is a tile boundary, half a texel before its centre.
    source_x = np.arange(width, dtype=np.float32) - 0.5
    previous = None
    for ty in range(tiles):
        row = np.empty((256, width, 3), dtype=np.uint8)
        for tx in range(tiles):
            try:
                tile, _ = fetch_tile(zoom, tx, ty, preferred_provider="esri_world")
            except (ValueError, OSError, RuntimeError) as exc:
                raise RuntimeError(f"World_Imagery globe missing tile z={zoom}, x={tx}, y={ty}") from exc
            row[:, tx*256:(tx+1)*256] = np.asarray(tile)
        # Include adjacent scanlines for bilinear filtering across tile boundaries.
        first_y = ty * 256 - int(previous is not None)
        strip = row if previous is None else np.concatenate((previous, row))
        indices = np.flatnonzero(covered & (source_y >= first_y) & (source_y <= first_y + len(strip) - 1))
        if indices.size:
            mx, my = np.meshgrid(source_x, (source_y[indices] - first_y).astype(np.float32))
            globe[indices] = cv2.remap(strip, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        previous = row[-1:].copy()
    # Polar caps beyond the Web Mercator extent have no satellite data.
    return globe


def _load_esri_globe_mipmaps() -> tuple[np.ndarray, ...]:
    global _ESRI_GLOBE_MIPS
    with _ESRI_GLOBE_LOCK:
        if _ESRI_GLOBE_MIPS is None:
            levels = [_esri_equirectangular(5)]
            for _ in range(3):
                levels.append(cv2.resize(levels[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
            _ESRI_GLOBE_MIPS = tuple(levels)
        return _ESRI_GLOBE_MIPS


_CAS_CROSS_U8 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=np.uint8)
_CAS_NEIGH4_F32 = np.array([[0.0, 0.25, 0.0], [0.25, 0.0, 0.25], [0.0, 0.25, 0.0]], dtype=np.float32)
_CAS_TLS = threading.local()


def _apply_cas_sharpen(rgb_u8: np.ndarray, strength: float = 0.42) -> np.ndarray:
    """AMD FidelityFX-style Contrast-Adaptive Sharpening tuned for coastlines, terrain, and roads."""
    if strength <= 0.01:
        return rgb_u8
    src = np.ascontiguousarray(rgb_u8, dtype=np.uint8)
    mn_u8 = cv2.erode(src, _CAS_CROSS_U8, borderType=cv2.BORDER_REPLICATE)
    mx_u8 = cv2.dilate(src, _CAS_CROSS_U8, borderType=cv2.BORDER_REPLICATE)
    diff_u8 = cv2.subtract(mx_u8, mn_u8)
    b_d, g_d, r_d = cv2.split(diff_u8)
    rng_u8 = cv2.max(b_d, cv2.max(g_d, r_d))
    lo_u8 = cv2.subtract(mn_u8, 4)
    hi_u8 = cv2.add(mx_u8, 4)

    shape = src.shape
    cache = getattr(_CAS_TLS, "bufs", None)
    if cache is None or cache[0] != shape:
        img_f = np.empty(shape, dtype=np.float32)
        blur_f = np.empty(shape, dtype=np.float32)
        _CAS_TLS.bufs = (shape, img_f, blur_f)
    else:
        _, img_f, blur_f = cache

    lut_key = round(float(strength), 4)
    lut_cache = getattr(_CAS_TLS, "lut_map", None)
    if lut_cache is None:
        lut_cache = {}
        _CAS_TLS.lut_map = lut_cache
    w_lut = lut_cache.get(lut_key)
    if w_lut is None:
        w_lut = (float(strength) * (1.0 - np.clip((np.arange(256, dtype=np.float32) - 40.8) * (1.0 / 122.4), 0.0, 1.0))).astype(np.float32)
        lut_cache[lut_key] = w_lut

    np.copyto(img_f, src)
    cv2.filter2D(img_f, cv2.CV_32F, _CAS_NEIGH4_F32, dst=blur_f, borderType=cv2.BORDER_REPLICATE)
    np.subtract(img_f, blur_f, out=blur_f)
    w_eff = w_lut[rng_u8]
    # Attenuate CAS on smooth blue open-water pixels so offshore JPEG/sub-tile edges never blockify
    src_b = src[..., 2].astype(np.int16)
    src_r = src[..., 0].astype(np.int16)
    flat_sea = (src_b > (src_r + 8)) & (rng_u8 < 26)
    if np.any(flat_sea):
        w_eff = np.where(flat_sea, w_eff * 0.22, w_eff)
    np.multiply(blur_f, w_eff[..., None], out=blur_f)
    np.add(img_f, blur_f, out=blur_f)
    np.clip(blur_f, 0.0, 255.0, out=blur_f)
    out_u8 = blur_f.astype(np.uint8)
    return cv2.min(cv2.max(out_u8, lo_u8), hi_u8)


def _cv2_remap_1d(
    src_arr: np.ndarray,
    fx_1d: np.ndarray,
    fy_1d: np.ndarray,
    *,
    border_mode: int = cv2.BORDER_REPLICATE,
    border_val: tuple[int, ...] = (0, 0, 0, 0),
) -> np.ndarray:
    """SIMD C++ bilinear gather over 1D pixel streams reshaped into 2D strips for cv2.remap."""
    n = int(fx_1d.shape[0])
    if n == 0:
        c = src_arr.shape[2] if src_arr.ndim == 3 else 1
        return np.empty((0, c) if src_arr.ndim == 3 else (0,), dtype=np.float32)
    stride = 2048 if n >= 2048 else n
    rows = (n + stride - 1) // stride
    pad_n = rows * stride
    if pad_n > n:
        gx = np.zeros(pad_n, dtype=np.float32)
        gy = np.zeros(pad_n, dtype=np.float32)
        gx[:n] = fx_1d
        gy[:n] = fy_1d
        gx_2d = gx.reshape(rows, stride)
        gy_2d = gy.reshape(rows, stride)
    else:
        gx_2d = np.ascontiguousarray(fx_1d, dtype=np.float32).reshape(rows, stride)
        gy_2d = np.ascontiguousarray(fy_1d, dtype=np.float32).reshape(rows, stride)
    if border_mode == cv2.BORDER_CONSTANT:
        remapped = cv2.remap(
            src_arr,
            gx_2d,
            gy_2d,
            interpolation=cv2.INTER_LINEAR,
            borderMode=border_mode,
            borderValue=border_val,
        )
    else:
        remapped = cv2.remap(
            src_arr,
            gx_2d,
            gy_2d,
            interpolation=cv2.INTER_LINEAR,
            borderMode=border_mode,
        )
    if src_arr.ndim == 3:
        return remapped.reshape(pad_n, src_arr.shape[2])[:n].astype(np.float32)
    return remapped.reshape(pad_n)[:n].astype(np.float32)


def _sample_equirect_bilinear(arr: np.ndarray, u_f: np.ndarray, v_f: np.ndarray) -> np.ndarray:
    """Vectorized C++ bilinear sampling with seamless horizontal wrap for RGB or grayscale equirectangular arrays."""
    th, tw = arr.shape[:2]
    orig_shape = u_f.shape
    uf_m = (u_f % float(tw)).astype(np.float32).ravel()
    vf_c = np.clip(v_f, 0.0, float(th - 1)).astype(np.float32).ravel()
    out = _cv2_remap_1d(arr, uf_m, vf_c, border_mode=cv2.BORDER_REPLICATE)
    wrap_idx = np.flatnonzero(uf_m > float(tw - 1))
    if wrap_idx.size > 0:
        uw = uf_m[wrap_idx]
        vw = vf_c[wrap_idx]
        wx = (uw - float(tw - 1)).astype(np.float32)
        y0 = np.clip(np.floor(vw).astype(np.int32), 0, th - 1)
        y1 = np.minimum(th - 1, y0 + 1)
        wy = (vw - y0).astype(np.float32)
        if arr.ndim == 3:
            wx = wx[..., None]
            wy = wy[..., None]
        c00 = arr[y0, tw - 1].astype(np.float32)
        c10 = arr[y0, 0].astype(np.float32)
        c01 = arr[y1, tw - 1].astype(np.float32)
        c11 = arr[y1, 0].astype(np.float32)
        out[wrap_idx] = (1.0 - wy) * ((1.0 - wx) * c00 + wx * c10) + wy * ((1.0 - wx) * c01 + wx * c11)
    if arr.ndim == 3:
        return out.reshape(*orig_shape, arr.shape[2])
    return out.reshape(orig_shape)


def _sample_globe_trilinear(
    mips: tuple[np.ndarray, ...],
    lon_rad: np.ndarray,
    lat_rad: np.ndarray,
    texels_per_px: np.ndarray,
) -> np.ndarray:
    """Trilinear sampling across the four Esri globe texture levels."""
    max_lvl = len(mips) - 1
    lod = np.clip(np.log2(np.maximum(1.0, texels_per_px)) - 0.15, 0.0, float(max_lvl))
    k_low = np.floor(lod).astype(np.int32)
    frac = (lod - k_low).astype(np.float32)
    u_norm = (lon_rad / math.pi) * 0.5 + 0.5
    v_norm = 0.5 - lat_rad / math.pi
    out = np.zeros((*lon_rad.shape, 3), dtype=np.float32)
    for k in range(len(mips)):
        m = k_low == k
        if not np.any(m):
            continue
        arr_k = mips[k]
        th_k, tw_k = arr_k.shape[:2]
        val_k = _sample_equirect_bilinear(arr_k, u_norm[m] * tw_k, v_norm[m] * (th_k - 1))
        if k < max_lvl:
            w_sub = frac[m]
            blend_m = w_sub > 0.02
            if np.any(blend_m):
                arr_n = mips[k + 1]
                th_n, tw_n = arr_n.shape[:2]
                val_n = _sample_equirect_bilinear(arr_n, u_norm[m][blend_m] * tw_n, v_norm[m][blend_m] * (th_n - 1))
                w_col = w_sub[blend_m][..., None]
                val_k[blend_m] = val_k[blend_m] * (1.0 - w_col) + val_n * w_col
        out[m] = val_k
    return out


def _sample_rgba_bilinear(rgba_cl: np.ndarray, fx: np.ndarray, fy: np.ndarray) -> np.ndarray:
    """C++ SIMD bilinear RGBA flag sampling avoiding nearest-neighbor pixelation at close zoom."""
    fh_c, fw_c = rgba_cl.shape[:2]
    fx_c = np.clip(fx, 0.0, float(fw_c - 1)).astype(np.float32).ravel()
    fy_c = np.clip(fy, 0.0, float(fh_c - 1)).astype(np.float32).ravel()
    pixels = _cv2_remap_1d(np.ascontiguousarray(rgba_cl, dtype=np.float32), fx_c, fy_c, border_mode=cv2.BORDER_REPLICATE)
    return pixels.reshape((*fx.shape, rgba_cl.shape[2]))


@lru_cache(maxsize=6)
def _space_bg_template(w: int, h: int) -> np.ndarray:
    bg = np.zeros((h * w, 3), dtype=np.float32)
    bg[:, 0] = 5.0
    bg[:, 1] = 11.0
    bg[:, 2] = 22.0
    rng = np.random.default_rng(1969)
    n_stars = 110
    sx_pts = rng.integers(8, max(9, w - 8), size=n_stars)
    sy_pts = rng.integers(8, max(9, h - 8), size=n_stars)
    sb_pts = rng.uniform(95.0, 215.0, size=n_stars)
    bg[sy_pts * w + sx_pts, :] = sb_pts[:, None]
    return bg


@lru_cache(maxsize=8)
def _camera_ray_bundle(w: int, h: int, cx_i: int, cy_i: int, fov10: int) -> np.ndarray:
    tan_half = math.tan(math.radians(fov10 / 10.0) * 0.5)
    inv_half_h = tan_half / max(1.0, h * 0.5)
    px = np.arange(w, dtype=np.float32)[None, :]
    py = np.arange(h, dtype=np.float32)[:, None]
    rx = np.broadcast_to((px - float(cx_i)) * inv_half_h, (h, w))
    ry = np.broadcast_to(-(py - float(cy_i)) * inv_half_h, (h, w))
    rz = np.ones((h, w), dtype=np.float32)
    rays = np.stack([rx, ry, rz], axis=-1).reshape(-1, 3)
    norms = np.linalg.norm(rays, axis=1, keepdims=True)
    return (rays / np.maximum(norms, 1e-6)).astype(np.float32)


@lru_cache(maxsize=6)
def _globe_scrim_arr(w: int, h: int) -> np.ndarray:
    scrim = np.zeros((h, w, 4), dtype=np.uint8)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    top_a = np.clip((0.10 - yy) / 0.10, 0.0, 1.0) ** 1.4 * 24.0
    bot_a = np.clip((yy - 0.88) / 0.12, 0.0, 1.0) ** 1.4 * 30.0
    scrim[..., 0], scrim[..., 1], scrim[..., 2] = 5, 10, 20
    scrim[..., 3] = np.clip(np.maximum(top_a, bot_a), 0.0, 255.0).astype(np.uint8)
    return scrim


def _globe_readability_scrim(w: int, h: int) -> Image.Image:
    return Image.fromarray(_globe_scrim_arr(w, h))


_MOSAIC_NP_CACHE: dict[tuple[str, int, int], tuple[np.ndarray, Image.Image | None]] = {}
_MOSAIC_MIP_CACHE: dict[tuple[str, int, int, int], Image.Image] = {}
_SAT_BASE_CACHE: dict[tuple[Any, ...], tuple[Image.Image, tuple[float, ...], int, int, int, float, float, float]] = {}
_GLOBE_BASE_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def _get_mosaic_mip_level(mosaic_img: Image.Image, mmeta: dict[str, Any], view_scale: float) -> tuple[Image.Image, int]:
    """Return LANCZOS pre-filtered mipmap level keeping sampling scale in [0.92, 1.85)."""
    k = int(math.floor(math.log2(max(1.0, float(view_scale)) / 1.05))) if float(view_scale) >= 1.85 else 0
    k = max(0, min(3, k))
    while k > 0 and min(mosaic_img.width >> k, mosaic_img.height >> k) < 128:
        k -= 1
    if k == 0:
        return mosaic_img, 1
    mip_factor = 1 << k
    key = (str(mmeta.get("sha256") or id(mosaic_img)), int(mosaic_img.width), int(mosaic_img.height), k)
    with _POLY_CACHE_LOCK:
        hit = _MOSAIC_MIP_CACHE.get(key)
        if hit is not None:
            _MOSAIC_MIP_CACHE.pop(key)
            _MOSAIC_MIP_CACHE[key] = hit
            return hit, mip_factor
    mip_im = mosaic_img.resize((max(64, mosaic_img.width >> k), max(64, mosaic_img.height >> k)), Image.Resampling.LANCZOS)
    with _POLY_CACHE_LOCK:
        cost = mip_im.width * mip_im.height * 4
        while _MOSAIC_MIP_CACHE and (len(_MOSAIC_MIP_CACHE) >= 36 or
                sum(im.width*im.height*4 for im in _MOSAIC_MIP_CACHE.values()) + cost > 256*1024**2):
            _MOSAIC_MIP_CACHE.pop(next(iter(_MOSAIC_MIP_CACHE)))
        if cost <= 256*1024**2:
            _MOSAIC_MIP_CACHE[key] = mip_im
    return mip_im, mip_factor


@lru_cache(maxsize=4)
def _feather_mask_np(mw: int, mh: int) -> np.ndarray:
    """Create contiguous smoothstep edge-feathered 8-bit array for seamless multi-LOD overlay compositing."""
    mx = max(16.0, min(160.0, mw * 0.14))
    my = max(16.0, min(160.0, mh * 0.14))
    xx = np.arange(mw, dtype=np.float32)
    yy = np.arange(mh, dtype=np.float32)
    tx = np.clip(np.minimum(xx, float(mw - 1) - xx) / mx, 0.0, 1.0)
    ty = np.clip(np.minimum(yy, float(mh - 1) - yy) / my, 0.0, 1.0)
    wx = tx * tx * (3.0 - 2.0 * tx)
    wy = ty * ty * (3.0 - 2.0 * ty)
    return np.ascontiguousarray(np.clip(wy[:, None] * wx[None, :] * 255.0, 0.0, 255.0).astype(np.uint8))


def _feather_mask(mw: int, mh: int) -> Image.Image:
    """Create edge-feathered 8-bit mask for seamless multi-LOD overlay compositing."""
    return Image.fromarray(_feather_mask_np(mw, mh))


def _mosaic_to_np(mosaic_img: Image.Image, mmeta: dict[str, Any]) -> np.ndarray:
    raw_sha = str(mmeta.get("sha256") or "").strip()
    stable_sha = len(raw_sha) >= 16 and not raw_sha.startswith("_")
    key = (raw_sha if stable_sha else f"id:{id(mosaic_img)}", int(mosaic_img.width), int(mosaic_img.height))
    with _POLY_CACHE_LOCK:
        cached = _MOSAIC_NP_CACHE.get(key)
        if cached is not None:
            arr_c, ref_im = cached
            if ref_im is None or ref_im is mosaic_img:
                _MOSAIC_NP_CACHE.pop(key)
                _MOSAIC_NP_CACHE[key] = cached
                return arr_c
    rgb_im = mosaic_img if mosaic_img.mode == "RGB" else mosaic_img.convert("RGB")
    arr = np.ascontiguousarray(rgb_im, dtype=np.uint8)
    with _POLY_CACHE_LOCK:
        while _MOSAIC_NP_CACHE and (len(_MOSAIC_NP_CACHE) >= 24 or
                sum(value[0].nbytes for value in _MOSAIC_NP_CACHE.values()) + arr.nbytes > 640*1024**2):
            _MOSAIC_NP_CACHE.pop(next(iter(_MOSAIC_NP_CACHE)))
        if arr.nbytes <= 640*1024**2:
            _MOSAIC_NP_CACHE[key] = (arr, None if stable_sha else mosaic_img)
    return arr


def _render_inset_map(
    canvas: Image.Image,
    size: tuple[int, int],
    inset_cfg: dict[str, Any],
    osm_polygons: dict[str, Any],
    t_shot: float,
    *,
    loaded_mosaics: dict[str, Image.Image] | None = None,
    mosaic_metas: dict[str, dict[str, Any]] | None = None,
) -> None:
    """Render crisp picture-in-picture map inset strictly inside safe-zone."""
    delay = float(inset_cfg.get("delay", 0.06))
    rev = smoothstep((t_shot - delay) / 0.14)
    if rev <= 0.02:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    box = inset_cfg.get("box") or [0.12, 0.55, 0.40, 0.21]
    ix0 = max(safe_l + 4, round(w * float(box[0])))
    iy0 = max(safe_t + 4, round(h * float(box[1])))
    iw = max(140, round(w * float(box[2])))
    ih = max(120, round(h * float(box[3])))
    ix1 = min(safe_r - 4, ix0 + iw)
    iy1 = min(safe_b - 4, iy0 + ih)
    iw, ih = ix1 - ix0, iy1 - iy0
    if iw < 100 or ih < 80:
        return

    c0 = inset_cfg.get("center") or [109.2, 11.9]
    z0 = float(inset_cfg.get("zoom", 8.2))
    mid = str(inset_cfg.get("map_id") or "").strip()
    if mid and loaded_mosaics and mosaic_metas and mid in loaded_mosaics and mid in mosaic_metas:
        mmeta = mosaic_metas[mid]
        mz = int(mmeta["zoom"])
        tx0, ty0 = int(mmeta["tx0"]), int(mmeta["ty0"])
        wcx, wcy = lonlat_to_px(float(c0[0]), float(c0[1]), mz)
        sc = 2.0 ** (mz - z0)
        cw, ch = iw * sc, ih * sc
        lm = (wcx - cw * 0.5) - tx0 * 256.0
        tm = (wcy - ch * 0.5) - ty0 * 256.0
        patch = loaded_mosaics[mid].crop((lm, tm, lm + cw, tm + ch)).resize((iw, ih), Image.Resampling.BICUBIC)
        def _proj(lon: float, lat: float) -> tuple[float, float]:
            px_m, py_m = lonlat_to_px(lon, lat, mz)
            return ix0 + ((px_m - tx0 * 256.0) - lm) / max(1e-5, cw) * iw, iy0 + ((py_m - ty0 * 256.0) - tm) / max(1e-5, ch) * ih
    else:
        earth_arr = _load_esri_globe_mipmaps()[0]
        th_e, tw_e, _ = earth_arr.shape
        span_lon = float(inset_cfg.get("span_lon", 22.0))
        span_lat = span_lon * (ih / float(max(1, iw))) * math.cos(math.radians(float(c0[1])))
        lon0, lon1 = float(c0[0]) - span_lon * 0.5, float(c0[0]) + span_lon * 0.5
        lat0, lat1 = float(c0[1]) - span_lat * 0.5, float(c0[1]) + span_lat * 0.5
        u0 = round(((lon0 + 180.0) / 360.0) * tw_e) % tw_e
        u1 = round(((lon1 + 180.0) / 360.0) * tw_e)
        v0 = max(0, min(th_e - 2, round((90.0 - lat1) / 180.0 * th_e)))
        v1 = max(v0 + 2, min(th_e - 1, round((90.0 - lat0) / 180.0 * th_e)))
        if u1 <= u0:
            crop_arr = np.concatenate([earth_arr[v0:v1, u0:], earth_arr[v0:v1, :max(1, u1 % tw_e)]], axis=1)
        else:
            crop_arr = earth_arr[v0:v1, u0:u1]
        patch = Image.fromarray(crop_arr.astype(np.uint8)).resize((iw, ih), Image.Resampling.BICUBIC)
        def _proj(lon: float, lat: float) -> tuple[float, float]:
            sx = ix0 + ((lon - lon0) / max(1e-5, lon1 - lon0)) * iw
            sy = iy0 + ((lat1 - lat) / max(1e-5, lat1 - lat0)) * ih
            return sx, sy

    inset_img = ImageEnhance.Brightness(ImageEnhance.Contrast(patch).enhance(1.12)).enhance(0.84).convert("RGBA")
    mask = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, iw - 1, ih - 1), radius=14, fill=round(255 * rev))
    inset_img.putalpha(mask)

    pad_sh = 24
    sh_w, sh_h = iw + pad_sh * 2, ih + pad_sh * 2
    sh = Image.new("RGBA", (sh_w, sh_h), (0, 0, 0, 0))
    ImageDraw.Draw(sh, "RGBA").rounded_rectangle(
        (pad_sh + 3, pad_sh + 6, pad_sh + iw + 3, pad_sh + ih + 8),
        radius=15,
        fill=(0, 0, 0, round(155 * rev)),
    )
    sh_blur = sh.filter(ImageFilter.GaussianBlur(7))
    lx0, ly0 = ix0 - pad_sh, iy0 - pad_sh
    dx, dy = max(0, lx0), max(0, ly0)
    sx0, sy0 = dx - lx0, dy - ly0
    sx1, sy1 = min(sh_w, w - lx0), min(sh_h, h - ly0)
    if sx1 > sx0 and sy1 > sy0:
        canvas.alpha_composite(sh_blur, (dx, dy), (sx0, sy0, sx1, sy1))
    canvas.alpha_composite(inset_img, (ix0, iy0))

    _render_vector_map_overlays(
        canvas, size, _proj, osm_polygons, inset_cfg, t_shot,
        inset_bounds=(ix0 + 4, iy0 + 4, ix1 - 4, iy1 - 4),
    )

    frame_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame_layer, "RGBA")
    fd.rounded_rectangle((ix0, iy0, ix1, iy1), radius=14, outline=(248, 250, 252, round(225 * rev)), width=max(2, round(w * 0.0028)))
    title = str(inset_cfg.get("title") or "").strip().upper()
    if title:
        fnt_t = get_font(max(11, round(w * 0.017)), "extrabold")
        tb = fd.textbbox((0, 0), title, font=fnt_t)
        pw = min(iw - 14, (tb[2] - tb[0]) + 18)
        ph = (tb[3] - tb[1]) + 10
        fd.rounded_rectangle((ix0 + 8, iy0 + 8, ix0 + 8 + pw, iy0 + 8 + ph), radius=7, fill=(10, 16, 28, round(235 * rev)), outline=(245, 166, 35, round(180 * rev)), width=1)
        fd.text((ix0 + 17 - tb[0], iy0 + 13 - tb[1]), title, font=fnt_t, fill=(248, 250, 252, round(255 * rev)))
    clip_to_safe_rect(frame_layer, safe_rect(size))
    canvas.alpha_composite(frame_layer)


@lru_cache(maxsize=6)
def _map_scrim_arr(w: int, h: int) -> np.ndarray:
    scrim = np.zeros((h, w, 4), dtype=np.uint8)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    top_a = np.clip((0.10 - yy) / 0.10, 0.0, 1.0) ** 1.4 * 24.0
    bot_a = np.clip((yy - 0.88) / 0.12, 0.0, 1.0) ** 1.4 * 30.0
    scrim[..., 0], scrim[..., 1], scrim[..., 2] = 8, 12, 20
    scrim[..., 3] = np.clip(np.maximum(top_a, bot_a), 0.0, 255.0).astype(np.uint8)
    return scrim


def _map_readability_scrim(w: int, h: int) -> Image.Image:
    return Image.fromarray(_map_scrim_arr(w, h))


def _blend_cinematic_flag_rgb(base_f32: np.ndarray, flag_f32: np.ndarray, fa: np.ndarray) -> np.ndarray:
    """Cinematic Soft-Light + terrain-relief overlay keeping snow, mountains, and rivers crisp underneath."""
    B = np.clip(base_f32 * (1.0 / 255.0), 0.0, 1.0)
    F = np.clip(flag_f32 * (1.0 / 255.0), 0.0, 1.0)
    sl = (1.0 - 2.0 * F) * (B * B) + 2.0 * F * B
    luma = (0.299 * B[:, 0] + 0.587 * B[:, 1] + 0.114 * B[:, 2])[:, None]
    tint = F * (0.66 + 0.50 * luma)
    blended = np.clip((0.44 * sl + 0.56 * tint) * 255.0, 0.0, 255.0)
    return base_f32 * (1.0 - fa) + blended * fa


def compute_zoom_gated_flag_alpha(cur_zoom: float, base_alpha: float = 0.48) -> float:
    """Fade the territorial overlay through the regional-to-detail zoom band."""
    z = float(cur_zoom)
    if z <= 8.0:
        return float(base_alpha)
    if z >= 9.4:
        return 0.0
    u = smoothstep((z - 8.0) / 1.4)
    return float(base_alpha) * (1.0 - u)


def _compute_flag_fade_weight(
    pspec: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    cur_zoom: float | None = None,
) -> float:
    """Combine territorial zoom opacity with the shot's timed fade-in."""
    z_eff = float(cur_zoom) if cur_zoom is not None else float(scene_cfg.get("_cur_zoom", scene_cfg.get("zoom", 5.0)))
    raw_alpha = compute_zoom_gated_flag_alpha(z_eff, float(pspec.get("flag_alpha", 0.48)))
    if raw_alpha <= 1e-5:
        return 0.0
    if bool(scene_cfg.get("instant_flag_fill", False)):
        return raw_alpha
    shot_dur_s = max(1.0, float(scene_cfg.get("shot_dur_s", 5.5)))
    fade_u = max(0.04, 0.35 / shot_dur_s)
    p_delay = float(pspec.get("delay", 0.0))
    return smoothstep((t_shot - p_delay) / fade_u) * raw_alpha


def _composite_2d_territory_flags(
    canvas: Image.Image | None,
    osm_polygons: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    project_fn: Any,
    inv_homography: tuple[float, float, float, float, float, float, float, float],
    tx0: int,
    ty0: int,
    mz: int,
    *,
    rgb_arr: np.ndarray | None = None,
) -> None:
    """Drape antimeridian-safe territory national flags onto 2D / 2.5D perspective terrain using inverse homography."""
    polys = [
        pspec
        for pspec in (scene_cfg.get("polygons") or [])
        if isinstance(pspec, dict) and bool(pspec.get("flag_fill", True))
    ]
    if not polys:
        return

    if rgb_arr is not None:
        h, w = rgb_arr.shape[:2]
    else:
        assert canvas is not None
        w, h = canvas.size
    a, b, c, d, e, f, g, h_c = inv_homography
    world_scale = 256.0 * (2.0 ** mz)
    canvas_rgb_src: np.ndarray | None = rgb_arr

    for pspec in polys:
        p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
        p_entry = osm_polygons.get(p_id) or {}
        flag_png = str(p_entry.get("flag_png") or "")
        e_iso2 = str(p_entry.get("flag_iso2") or "").lower()
        if not flag_png or (e_iso2 == "vn" and not bool(p_entry.get("sovereign_archipelagos"))):
            continue
        if e_iso2 == "vn" and not bool(pspec.get("show_flag_fill_on_zoom", True)):
            continue
        f_weight = _compute_flag_fade_weight(pspec, scene_cfg, t_shot)
        if f_weight <= 0.02:
            continue
        geom_obj = pspec.get("geojson") or p_entry.get("geometry")
        if not geom_obj:
            continue
        clusters = _get_flag_clusters(flag_png, geom_obj)
        if not clusters:
            continue

        if any((cl["max_lon"] - cl["min_lon"] > 30.0 or cl["max_lat"] - cl["min_lat"] > 22.0) for cl in clusters):
            bx0, by0, bx1, by1 = 0, 0, w, h
        else:
            # Compute rough projected screen bounds across cluster corners
            xs_s: list[float] = []
            ys_s: list[float] = []
            for cl in clusters:
                for ln in (cl["min_lon"], cl["mid_lon"], cl["max_lon"]):
                    for lt in (cl["min_lat"], 0.5 * (cl["min_lat"] + cl["max_lat"]), cl["max_lat"]):
                        sx, sy = project_fn(float(ln), float(lt))
                        xs_s.append(sx)
                        ys_s.append(sy)
            if not xs_s:
                continue
            bx0 = max(0, int(math.floor(min(xs_s))) - 6)
            by0 = max(0, int(math.floor(min(ys_s))) - 6)
            bx1 = min(w, int(math.ceil(max(xs_s))) + 6)
            by1 = min(h, int(math.ceil(max(ys_s))) + 6)
            if bx1 <= bx0 + 4 or by1 <= by0 + 4:
                continue

        if canvas_rgb_src is None:
            assert canvas is not None
            canvas_rgb_src = np.asarray(canvas.convert("RGB"), dtype=np.uint8).copy()

        roi_w, roi_h = bx1 - bx0, by1 - by0
        use_half_grid = (
            roi_w * roi_h > 120_000
            and roi_w >= 16
            and roi_h >= 16
            and all(abs(float(cl["min_lon"])) < 170.0 and abs(float(cl["max_lon"])) < 170.0 for cl in clusters)
        )
        if use_half_grid:
            gx_h = np.linspace(float(bx0), float(bx1 - 1), max(8, (roi_w + 1) // 2), dtype=np.float32)[None, :]
            gy_h = np.linspace(float(by0), float(by1 - 1), max(8, (roi_h + 1) // 2), dtype=np.float32)[:, None]
            denom_h = g * gx_h + h_c * gy_h + 1.0
            safe_den_h = np.where(np.abs(denom_h) < 1e-4, 1e-4, denom_h)
            px_h = float(tx0) * 256.0 + (a * gx_h + b * gy_h + c) / safe_den_h
            py_h = float(ty0) * 256.0 + (d * gx_h + e * gy_h + f) / safe_den_h
            lon_h = (((px_h / world_scale) * 360.0) % 360.0 - 180.0).astype(np.float32)
            n_val_h = np.clip(math.pi - 2.0 * math.pi * (py_h / world_scale), -6.0, 6.0)
            lat_h = np.degrees(np.arctan(np.sinh(n_val_h))).astype(np.float32)
            lon_deg = cv2.resize(lon_h, (roi_w, roi_h), interpolation=cv2.INTER_LINEAR)
            lat_deg = cv2.resize(lat_h, (roi_w, roi_h), interpolation=cv2.INTER_LINEAR)
        else:
            xx = np.arange(bx0, bx1, dtype=np.float32)[None, :]
            yy = np.arange(by0, by1, dtype=np.float32)[:, None]
            denom = g * xx + h_c * yy + 1.0
            safe_den = np.where(np.abs(denom) < 1e-4, 1e-4, denom)
            px_w = float(tx0) * 256.0 + (a * xx + b * yy + c) / safe_den
            py_w = float(ty0) * 256.0 + (d * xx + e * yy + f) / safe_den
            lon_deg = ((px_w / world_scale) * 360.0) % 360.0 - 180.0
            n_val = np.clip(math.pi - 2.0 * math.pi * (py_w / world_scale), -6.0, 6.0)
            lat_deg = np.degrees(np.arctan(np.sinh(n_val))).astype(np.float32)

        roi_u8 = canvas_rgb_src[by0:by1, bx0:bx1]
        z_cur_f = float(scene_cfg.get("_cur_zoom", scene_cfg.get("zoom", 6.0)))
        for cl in clusters:
            mid_lon = float(cl["mid_lon"])
            half_span = float(cl["half_span_lon"])
            min_lat = float(cl["min_lat"])
            max_lat = float(cl["max_lat"])
            f_eff = f_weight
            if w >= 400 and z_cur_f >= 7.8 and (max_lat - min_lat) < 8.0:
                f_eff *= max(0.0, min(1.0, (8.15 - z_cur_f) / 0.35))
            if f_eff <= 0.005:
                continue
            if cl["min_lon"] >= -179.5 and cl["max_lon"] <= 179.5 and abs(mid_lon) + half_span <= 179.5:
                valid = (lon_deg >= cl["min_lon"]) & (lon_deg <= cl["max_lon"]) & (lat_deg >= min_lat) & (lat_deg <= max_lat)
                dlon_full: np.ndarray | None = None
            else:
                dlon_full = ((lon_deg - mid_lon + 540.0) % 360.0) - 180.0
                valid = (np.abs(dlon_full) <= half_span) & (lat_deg >= min_lat) & (lat_deg <= max_lat)
            vy_idx, vx_idx = np.nonzero(valid)
            if vy_idx.size == 0:
                continue
            sy0, sy1 = int(vy_idx.min()), int(vy_idx.max()) + 1
            sx0, sx1 = int(vx_idx.min()), int(vx_idx.max()) + 1
            valid_sub = valid[sy0:sy1, sx0:sx1]
            lat_sub = lat_deg[sy0:sy1, sx0:sx1]
            dlon_sub = (lon_deg[sy0:sy1, sx0:sx1] - mid_lon) if dlon_full is None else dlon_full[sy0:sy1, sx0:sx1]

            rgba_cl = np.ascontiguousarray(cl["rgba"], dtype=np.uint8)
            fh_c, fw_c = rgba_cl.shape[:2]
            inv_lon = float(fw_c - 1) / max(1e-4, 2.0 * half_span)
            inv_lat = float(fh_c - 1) / max(1e-4, max_lat - min_lat)
            fx_sub = np.where(valid_sub, (dlon_sub + half_span) * inv_lon, -10.0).astype(np.float32)
            fy_sub = np.where(valid_sub, (max_lat - lat_sub) * inv_lat, -10.0).astype(np.float32)
            warped = cv2.remap(
                rgba_cl,
                fx_sub,
                fy_sub,
                interpolation=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(0, 0, 0, 0),
            )
            nz = warped[..., 3] > 2
            if not np.any(nz):
                continue
            roi_sub = roi_u8[sy0:sy1, sx0:sx1]
            base_px = roi_sub[nz].astype(np.float32)
            w_px = warped[nz].astype(np.float32)
            fa = (w_px[:, 3] * (f_eff / 255.0))[:, None]
            roi_sub[nz] = np.clip(_blend_cinematic_flag_rgb(base_px, w_px[:, :3], fa) + 0.5, 0.0, 255.0).astype(np.uint8)

    if rgb_arr is None and canvas_rgb_src is not None:
        assert canvas is not None
        canvas.paste(Image.fromarray(canvas_rgb_src), (0, 0))


def _warp_single_lod_np(
    size: tuple[int, int],
    lod_img: Image.Image,
    lod_meta: dict[str, Any],
    cur_lon: float,
    cur_lat: float,
    cur_zoom: float,
    cur_bearing: float,
    cur_tilt: float,
    cx_s: float,
    cy_s: float,
    *,
    with_feather_alpha: bool = False,
) -> tuple[np.ndarray, np.ndarray | None, tuple[float, ...]]:
    """Warp one LOD mosaic onto (w, h) as contiguous uint8 arrays via C++ OpenCV SIMD + 1.35x 2.5D homography."""
    w, h = size
    mz = int(lod_meta["zoom"])
    tx0, ty0 = int(lod_meta["tx0"]), int(lod_meta["ty0"])
    world_cx, world_cy = lonlat_to_px(cur_lon, cur_lat, mz)
    raw_view_scale = 2.0 ** (mz - cur_zoom)
    src_im, mip_factor = _get_mosaic_mip_level(lod_img, lod_meta, raw_view_scale)
    eff_scale = raw_view_scale / float(mip_factor)
    mx_base = world_cx - tx0 * 256.0
    my_base = world_cy - ty0 * 256.0
    eff_mx = mx_base / float(mip_factor)
    eff_my = my_base / float(mip_factor)
    src_meta = {**lod_meta, "sha256": f"{lod_meta['sha256']}_m{mip_factor}"} if lod_meta.get("sha256") else {}
    src_np = _mosaic_to_np(src_im, src_meta)

    use_persp = (abs(cur_bearing) > 0.05) or (cur_tilt > 0.05) or (abs(cx_s - w * 0.5) > 0.5) or (abs(cy_s - h * 0.5) > 0.5)
    if not use_persp:
        crop_w = w * raw_view_scale
        crop_h = h * raw_view_scale
        left_b = mx_base - crop_w * 0.5
        top_b = my_base - crop_h * 0.5
        inv_H_base = (raw_view_scale, 0.0, left_b, 0.0, raw_view_scale, top_b, 0.0, 0.0)
        eff_cw = w * eff_scale
        eff_ch = h * eff_scale
        eff_l = eff_mx - eff_cw * 0.5
        eff_t = eff_my - eff_ch * 0.5
        m_aff = np.array([[eff_scale, 0.0, eff_l], [0.0, eff_scale, eff_t]], dtype=np.float64)
        rgb_out = cv2.warpAffine(
            src_np,
            m_aff,
            (w, h),
            flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
        alpha_out: np.ndarray | None = None
        if with_feather_alpha:
            fmask_np = _feather_mask_np(src_im.width, src_im.height)
            alpha_out = cv2.warpAffine(
                fmask_np,
                m_aff,
                (w, h),
                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0,
            )
        return rgb_out, alpha_out, inv_H_base

    theta = math.radians(cur_bearing)
    rx, ry = math.cos(theta), math.sin(theta)
    fx, fy = math.sin(theta), -math.cos(theta)
    phi = math.radians(cur_tilt)
    cos_p, sin_p = math.cos(phi), math.sin(phi)

    def _build_inv_H(sc: float, mx_v: float, my_v: float, dc: float, cxs: float, cys: float) -> tuple[float, ...]:
        den0 = max(10.0, dc * cos_p - cys * sin_p)
        return (
            (sc * rx * dc * cos_p) / den0,
            (sin_p * mx_v - sc * fx * dc) / den0,
            mx_v - (sc * (rx * dc * cos_p * cxs - fx * dc * cys)) / den0,
            (sc * ry * dc * cos_p) / den0,
            (sin_p * my_v - sc * fy * dc) / den0,
            my_v - (sc * (ry * dc * cos_p * cxs - fy * dc * cys)) / den0,
            0.0,
            sin_p / den0,
        )

    inv_H_base = _build_inv_H(raw_view_scale, mx_base, my_base, float(h) * 1.35, cx_s, cy_s)
    # Render tilted 2.5D transform at 1.35x internal supersampled grid and downsample via LANCZOS4
    ss = 1.35
    sw, sh = round(w * ss), round(h * ss)
    inv_H_ss = _build_inv_H(eff_scale / ss, eff_mx, eff_my, float(sh) * 1.35, cx_s * ss, cy_s * ss)
    a_s, b_s, c_s, d_s, e_s, f_s, g_s, h_s = inv_H_ss
    m_persp_ss = np.array([[a_s, b_s, c_s], [d_s, e_s, f_s], [g_s, h_s, 1.0]], dtype=np.float64)
    crop_ss = cv2.warpPerspective(
        src_np,
        m_persp_ss,
        (sw, sh),
        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    rgb_out = cv2.resize(crop_ss, (w, h), interpolation=cv2.INTER_LANCZOS4)
    alpha_out = None
    if with_feather_alpha:
        inv_H_eff = _build_inv_H(eff_scale, eff_mx, eff_my, float(h) * 1.35, cx_s, cy_s)
        a_e, b_e, c_e, d_e, e_e, f_e, g_e, h_e = inv_H_eff
        m_persp_eff = np.array([[a_e, b_e, c_e], [d_e, e_e, f_e], [g_e, h_e, 1.0]], dtype=np.float64)
        fmask_np = _feather_mask_np(src_im.width, src_im.height)
        alpha_out = cv2.warpPerspective(
            fmask_np,
            m_persp_eff,
            (w, h),
            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
    return rgb_out, alpha_out, inv_H_base


def _warp_single_lod(
    size: tuple[int, int],
    lod_img: Image.Image,
    lod_meta: dict[str, Any],
    cur_lon: float,
    cur_lat: float,
    cur_zoom: float,
    cur_bearing: float,
    cur_tilt: float,
    cx_s: float,
    cy_s: float,
    *,
    with_feather_alpha: bool = False,
) -> tuple[Image.Image, Image.Image | None, tuple[float, ...]]:
    """Warp one LOD mosaic onto (w, h) using mipmapping and 1.35x supersampled 2.5D homography."""
    rgb_np, alpha_np, inv_H_base = _warp_single_lod_np(
        size,
        lod_img,
        lod_meta,
        cur_lon,
        cur_lat,
        cur_zoom,
        cur_bearing,
        cur_tilt,
        cx_s,
        cy_s,
        with_feather_alpha=with_feather_alpha,
    )
    return Image.fromarray(rgb_np), (Image.fromarray(alpha_np) if alpha_np is not None else None), inv_H_base


@lru_cache(maxsize=8)
def _half_grid_and_vignette(hw: int, hh: int, strength: float = 0.12) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    yy_h, xx_h = np.mgrid[0:hh, 0:hw].astype(np.float32)
    nx = (xx_h - hw * 0.5) / max(1.0, hw * 0.55)
    ny = (yy_h - hh * 0.5) / max(1.0, hh * 0.55)
    r = np.sqrt(nx * nx + ny * ny)
    v_half = np.clip(1.0 - float(max(0.0, min(0.35, strength))) * np.clip(r ** 1.75, 0.0, 1.35), 0.62, 1.02).astype(np.float32)
    sun_x = hw * 0.34
    sun_y = hh * 0.42
    dist_sun = ((xx_h - sun_x) / max(1.0, hw * 0.55)) ** 2 + ((yy_h - sun_y) / max(1.0, hh * 0.42)) ** 2
    sun_exp = np.exp(-dist_sun * 1.65).astype(np.float32)
    return xx_h, yy_h, sun_exp, v_half


def _apply_cinematic_map_grading_and_focus(
    base_u8: np.ndarray,
    osm_polygons: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    project_fn: Any,
    *,
    cur_lon: float,
    cur_lat: float,
    cur_zoom: float,
    view_scale: float,
) -> np.ndarray:
    """Apply subtle terrain hillshade, water normal/ripple + solar specular, 12% vignette, and ~25% focus dimming."""
    h, w = base_u8.shape[:2]
    hw, hh = max(32, w // 2), max(32, h // 2)
    half_rgb = cv2.resize(base_u8, (hw, hh), interpolation=cv2.INTER_AREA).astype(np.float32)
    rf, gf, bf = half_rgb[..., 0], half_rgb[..., 1], half_rgb[..., 2]
    lum = (0.299 * rf + 0.587 * gf + 0.114 * bf) * (1.0 / 255.0)

    # Smooth continuous ocean water confidence mask (dark-to-mid sea blues with low urban noise)
    blur_lum = cv2.GaussianBlur(lum, (5, 5), 0)
    tex_smooth = np.clip(1.0 - np.abs(lum - blur_lum) * 18.0, 0.0, 1.0)
    water_mask = (
        np.clip(((bf - rf) - 6.0) / 26.0, 0.0, 1.0)
        * np.clip(((bf - gf * 0.90) + 6.0) / 20.0, 0.0, 1.0)
        * np.clip((0.72 - lum) / 0.25, 0.0, 1.0)
        * tex_smooth
    )

    vign_str = min(0.22, max(0.0, float(scene_cfg.get("vignette_strength", 0.14))))
    xx_h, yy_h, sun_exp, v_half = _half_grid_and_vignette(hw, hh, round(vign_str, 3))
    hill_str = float(scene_cfg.get("hillshade_strength", 0.085))
    water_spec_on = bool(scene_cfg.get("water_specular", True)) and cur_zoom >= 4.2
    mul_half = np.ones((hh, hw), dtype=np.float32)
    add_half = np.zeros((hh, hw, 3), dtype=np.float32)

    if hill_str > 1e-4:
        gx = cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3)
        mul_half += np.clip((-gx - gy) * 1.15, -hill_str, hill_str) * (1.0 - water_mask * 0.85)

    if water_spec_on and float(np.max(water_mask)) > 0.04:
        # Geographic-locked multi-frequency directional ocean ripples + soft solar specular sheen
        px_world = xx_h + float(cur_lon * (2.0 ** cur_zoom) * 1.4)
        py_world = yy_h - float(cur_lat * (2.0 ** cur_zoom) * 1.4)
        phase = float(t_shot) * 2.4
        u1 = px_world * 0.075 + py_world * 0.028 + phase
        v1 = px_world * 0.022 - py_world * 0.082 - phase * 0.65
        u2 = px_world * 0.165 - py_world * 0.095 + phase * 1.15
        ripple = 0.62 * np.sin(u1) * np.cos(v1) + 0.38 * np.sin(u2)
        slope = np.maximum(0.0, np.cos(u1) * 0.55 + np.cos(u2) * 0.45)

        glint = sun_exp * (0.28 + 0.72 * slope)
        mul_half += ripple * 0.040 * water_mask
        spec_s = glint * water_mask * 19.0
        add_half[..., 0] = spec_s * 0.72
        add_half[..., 1] = spec_s * 0.90
        add_half[..., 2] = spec_s

    # Focus dimming (retain 0.62-0.68 brightness outside focal polygon/route/pin corridor; +7% focus boost)
    if "spotlight_retain" in scene_cfg:
        dim_ratio = 1.0 - max(0.50, min(1.0, float(scene_cfg["spotlight_retain"])))
    else:
        dim_ratio = float(scene_cfg.get("focus_dimming", 0.34))
    polys = list(scene_cfg.get("polygons") or [])
    if dim_ratio > 0.01 and (polys or (scene_cfg.get("routes") or []) or (scene_cfg.get("pins") or [])):
        foc_u8 = np.zeros((hh, hw), dtype=np.uint8)
        any_foc = any(isinstance(ps, dict) and bool(ps.get("focus", False)) for ps in polys)
        for pspec in polys:
            if not isinstance(pspec, dict):
                continue
            if any_foc and not bool(pspec.get("focus", False)):
                continue
            p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
            p_entry = osm_polygons.get(p_id) or {}
            geom = pspec.get("geojson") or p_entry.get("geometry")
            if geom:
                for ring in _iter_polygon_rings(geom):
                    step = max(1, len(ring) // 90)
                    pts = [project_fn(float(pt[0]), float(pt[1])) for pt in ring[::step]]
                    if len(pts) >= 3 and max(abs(b[0] - a[0]) for a, b in zip(pts[:-1], pts[1:])) <= w * 0.58:
                        arr_p = np.round(np.array(pts, dtype=np.float32) * 0.5).astype(np.int32)
                        cv2.fillPoly(foc_u8, [arr_p], 255)
            if bool(pspec.get("show_sovereign_archipelagos", True)):
                for arch in (p_entry.get("sovereign_archipelagos") or []):
                    ctr = arch.get("center") or [arch.get("lon", 0.0), arch.get("lat", 0.0)]
                    clon, clat = float(ctr[0]), float(ctr[1])
                    rx_d, ry_d = float(arch.get("rx_deg", 1.8)), float(arch.get("ry_deg", 1.2))
                    oval = [project_fn(clon + rx_d * math.cos(a), clat + ry_d * math.sin(a)) for a in (i * math.tau / 16 for i in range(16))]
                    if oval and max(abs(b[0] - a[0]) for a, b in zip(oval[:-1], oval[1:])) <= w * 0.4:
                        cv2.fillPoly(foc_u8, [np.round(np.array(oval, dtype=np.float32) * 0.5).astype(np.int32)], 255)
                    ax, ay = project_fn(clon, clat)
                    ar = max(14, round(min(hw, hh) * 0.085))
                    if -ar <= ax * 0.5 <= hw + ar and -ar <= ay * 0.5 <= hh + ar:
                        cv2.circle(foc_u8, (round(ax * 0.5), round(ay * 0.5)), ar, 255, -1)

        for rspec in (scene_cfg.get("routes") or [])[:2]:
            pts_r = [project_fn(float(pt[0]), float(pt[1])) for pt in (rspec.get("points") or [])]
            if len(pts_r) >= 2:
                arr_r = np.round(np.array(pts_r, dtype=np.float32) * 0.5).astype(np.int32)
                cv2.polylines(foc_u8, [arr_r], False, 255, max(18, round(min(hw, hh) * 0.095)))
        for p_item in (scene_cfg.get("pins") or [])[:2]:
            if isinstance(p_item, dict) and "lon" in p_item and "lat" in p_item:
                px_h, py_h = project_fn(float(p_item["lon"]), float(p_item["lat"]))
                if 0 <= px_h <= w and 0 <= py_h <= h:
                    cv2.circle(foc_u8, (round(px_h * 0.5), round(py_h * 0.5)), max(26, round(min(hw, hh) * 0.16)), 255, -1)

        k_sig = max(8.0, float(min(hw, hh)) * 0.036)
        foc_m = cv2.GaussianBlur(foc_u8.astype(np.float32) * (1.0 / 255.0), (0, 0), sigmaX=k_sig)
        cov_mean = float(np.mean(foc_m))
        if 0.02 < cov_mean < 0.94:
            eff_dim = max(0.14, min(0.45, dim_ratio))
            mul_half *= (1.0 - eff_dim) + (eff_dim + 0.07) * foc_m

    gain_half = mul_half * v_half
    gain_full = cv2.resize(gain_half, (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
    out_f = np.empty((h, w, 3), dtype=np.float32)
    np.copyto(out_f, base_u8)
    out_f *= gain_full
    # Softly smooth deep open-water interiors to erase Esri offshore square sub-tile boundaries while keeping coasts/islands sharp
    if float(np.max(water_mask)) > 0.08:
        w_int_h = cv2.erode((water_mask > 0.45).astype(np.float32), np.ones((7, 7), np.uint8))
        w_int_h = np.clip(cv2.GaussianBlur(w_int_h, (0, 0), sigmaX=max(3.5, hw * 0.014)) * water_mask * 1.15, 0.0, 0.85)
        if float(np.max(w_int_h)) > 0.04:
            smooth_sea_h = cv2.GaussianBlur(half_rgb, (0, 0), sigmaX=max(7.0, hw * 0.028))
            base_sea_f = cv2.resize(smooth_sea_h, (w, h), interpolation=cv2.INTER_LINEAR) * gain_full
            w_int_f = cv2.resize(w_int_h, (w, h), interpolation=cv2.INTER_LINEAR)[..., None] * 0.58
            out_f = out_f * (1.0 - w_int_f) + base_sea_f * w_int_f
    if bool(scene_cfg.get("deep_navy_ocean", water_spec_on)) and float(np.max(water_mask)) > 0.04:
        w_full = cv2.resize(water_mask, (w, h), interpolation=cv2.INTER_LINEAR)[..., None] * 0.22
        navy_rgb = np.array([10.0, 26.0, 50.0], dtype=np.float32)
        out_f = out_f * (1.0 - w_full) + navy_rgb * w_full
    if water_spec_on and float(np.max(add_half)) > 0.1:
        add_full = cv2.resize(add_half * v_half[..., None], (w, h), interpolation=cv2.INTER_LINEAR)
        out_f += add_full
    np.clip(out_f, 0.0, 255.0, out=out_f)
    return out_f.astype(np.uint8)


def render_satellite_map_frame(
    size: tuple[int, int],
    mosaic_img: Image.Image,
    mosaic_meta: dict[str, Any],
    osm_polygons: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    *,
    loaded_mosaics: dict[str, Image.Image] | None = None,
    mosaic_metas: dict[str, dict[str, Any]] | None = None,
    out_pin_coords: dict[str, tuple[float, float]] | None = None,
    occlude_box: tuple[int, int, int, int] | None = None,
    occlude_alpha: float = 0.0,
) -> Image.Image:
    """Render crisp 2D/2.5D tilted & rotated Sentinel-2/Esri map with multi-LOD tiles, CAS, flags & pins."""
    w, h = size
    traj_fn = scene_cfg.get("trajectory_fn")
    if callable(traj_fn):
        tlon, tlat, tzoom, tbrg, ttilt = traj_fn(clamp01(float(t_shot)))
        cur_lon = float(tlon)
        cur_lat = max(-85.0, min(85.0, float(tlat)))
        cur_zoom = float(tzoom)
        cur_bearing = float(tbrg)
        cur_tilt = max(0.0, min(55.0, float(ttilt)))
    else:
        cam_span = max(0.16, float(scene_cfg.get("camera_duration", 0.94)))
        cam_t = quintic_in_out(clamp01(t_shot / cam_span))
        c0 = list(scene_cfg.get("center") or [106.7, 10.78])
        c1 = list(scene_cfg.get("end_center") or c0)
        z0 = float(scene_cfg.get("zoom", 11.2))
        z1 = float(scene_cfg.get("end_zoom", z0))
        b0 = float(scene_cfg.get("bearing_deg", 0.0))
        b1 = float(scene_cfg.get("end_bearing_deg", b0))
        t0 = max(0.0, min(55.0, float(scene_cfg.get("tilt_deg", 0.0))))
        t1 = max(0.0, min(55.0, float(scene_cfg.get("end_tilt_deg", t0))))

        if (
            c0 == c1
            and abs(z1 - z0) < 1e-3
            and abs(b1 - b0) < 0.25
            and abs(t1 - t0) < 0.25
            and bool(scene_cfg.get("auto_phase_a_push", True))
        ):
            z1 = z0 + 0.14
            pins_pts = [
                (float(p["lon"]), float(p["lat"]))
                for p in (scene_cfg.get("pins") or [])
                if isinstance(p, dict) and "lon" in p and "lat" in p
            ]
            if pins_pts:
                mean_lon = sum(pt[0] for pt in pins_pts) / len(pins_pts)
                mean_lat = sum(pt[1] for pt in pins_pts) / len(pins_pts)
                c1 = [
                    c0[0] + max(-3.0, min(3.0, (mean_lon - c0[0]) * 0.08)),
                    c0[1] + max(-2.0, min(2.0, (mean_lat - c0[1]) * 0.08)),
                ]

        d_lon_c = ((float(c1[0]) - float(c0[0]) + 540.0) % 360.0) - 180.0
        cur_lon = float(c0[0]) + d_lon_c * cam_t
        cur_lat = float(c0[1]) + (float(c1[1]) - float(c0[1])) * cam_t
        cur_zoom = z0 + (z1 - z0) * cam_t
        d_brg = ((b1 - b0 + 540.0) % 360.0) - 180.0
        cur_bearing = b0 + d_brg * cam_t
        cur_tilt = t0 + (t1 - t0) * cam_t

    scene_cfg_eff = {**scene_cfg, "_cur_zoom": cur_zoom}
    cx_s = float(scene_cfg.get("map_cx", 0.50)) * w
    cy_s = float(scene_cfg.get("map_cy", 0.50)) * h
    use_persp = (abs(cur_bearing) > 0.05) or (cur_tilt > 0.05) or (abs(cx_s - w * 0.5) > 0.5) or (abs(cy_s - h * 0.5) > 0.5)

    # Assemble base + higher-resolution child LOD tiers sorted by ascending zoom
    # Select metadata before decoding. A long shot can own many high-resolution
    # mosaics, but only the LODs overlapping this frame belong in memory.
    lod_records: list[tuple[str | None, dict[str, Any]]] = [(None, mosaic_meta)]
    if loaded_mosaics and mosaic_metas:
        for cid in mosaic_meta.get("lod_ids") or []:
            if cid in loaded_mosaics and cid in mosaic_metas:
                lod_records.append((cid, mosaic_metas[cid]))
    lod_records.sort(key=lambda pair: int(pair[1]["zoom"]))

    base_id, base_meta = lod_records[0]
    base_im = mosaic_img if base_id is None else loaded_mosaics[base_id]
    raw_cands: list[tuple[str | None, dict[str, Any], float]] = []
    seen_lod_boxes: dict[tuple[int, int, int, int, int], int] = {}
    for ov_id, ov_meta in lod_records[1:]:
        oz = int(ov_meta["zoom"])
        t_iv = ov_meta.get("t_range")
        t_w = 1.0
        if isinstance(t_iv, (list, tuple)) and len(t_iv) >= 2:
            t_a, t_b = float(t_iv[0]), float(t_iv[1])
            if t_shot < t_a - 0.14 or t_shot > t_b + 0.14:
                continue
            if t_shot < t_a - 0.04:
                t_w = clamp01((t_shot - (t_a - 0.14)) / 0.10)
            elif t_shot > t_b + 0.04:
                t_w = clamp01(((t_b + 0.14) - t_shot) / 0.10)
        if oz > cur_zoom + 2.25 and any(int(pm["zoom"]) >= cur_zoom + 0.35 and tw_p >= 0.85 for _, pm, tw_p in raw_cands):
            continue
        sm_tw = smoothstep(t_w)
        if sm_tw <= 0.01:
            continue
        box_k = (oz, int(ov_meta["tx0"]), int(ov_meta["ty0"]), int(ov_meta["tx1"]), int(ov_meta["ty1"]))
        if box_k in seen_lod_boxes:
            prev_i = seen_lod_boxes[box_k]
            if sm_tw > raw_cands[prev_i][2]:
                raw_cands[prev_i] = (ov_id, ov_meta, sm_tw)
        else:
            seen_lod_boxes[box_k] = len(raw_cands)
            raw_cands.append((ov_id, ov_meta, sm_tw))
    if len(raw_cands) > 2:
        lower_c = [x for x in raw_cands if int(x[1]["zoom"]) <= cur_zoom + 1.05]
        upper_c = [x for x in raw_cands if int(x[1]["zoom"]) > cur_zoom + 1.05]
        chosen_cands = ([max(lower_c, key=lambda x: (int(x[1]["zoom"]), x[2]))] if lower_c else []) + (
            sorted(upper_c, key=lambda x: (int(x[1]["zoom"]), -x[2]))[: (1 if lower_c else 2)]
        )
    else:
        chosen_cands = raw_cands
    active_lods: list[tuple[Image.Image, dict[str, Any], float]] = [
        (mosaic_img if ov_id is None else loaded_mosaics[ov_id], ov_meta, tw)
        for ov_id, ov_meta, tw in chosen_cands
    ]

    cas_strength = float(scene_cfg.get("cas_strength", 0.44))
    sat_v = float(scene_cfg.get("sat", 1.08))
    con_v = float(scene_cfg.get("contrast", 1.08))
    bri_v = float(scene_cfg.get("brightness", 1.15))
    flag_sig_2d: list[tuple[str, float]] = []
    for pspec in scene_cfg.get("polygons") or []:
        if isinstance(pspec, dict) and bool(pspec.get("flag_fill", True)):
            p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
            p_entry = osm_polygons.get(p_id) or {}
            e_iso2 = str(p_entry.get("flag_iso2") or "").lower()
            if p_entry.get("flag_png") and (e_iso2 != "vn" or bool(p_entry.get("sovereign_archipelagos"))):
                if e_iso2 == "vn" and not bool(pspec.get("show_flag_fill_on_zoom", True)):
                    continue
                fw_s = _compute_flag_fade_weight(pspec, scene_cfg_eff, t_shot, cur_zoom=cur_zoom)
                if fw_s > 0.02:
                    flag_sig_2d.append((p_id or str(p_entry.get("flag_png")), round(fw_s, 3)))

    w_spec_sig = round(t_shot * 8.0) if bool(scene_cfg.get("water_specular", True)) else 0
    eff_ret = float(scene_cfg.get("spotlight_retain", 1.0 - float(scene_cfg.get("focus_dimming", 0.34))))
    sat_base_key = (
        w, h, str(base_meta.get("sha256") or ""),
        round(cur_lon, 5), round(cur_lat, 5), round(cur_zoom, 4),
        round(cur_bearing, 3), round(cur_tilt, 3), round(cx_s, 1), round(cy_s, 1),
        tuple((str(m.get("sha256") or ""), int(m["zoom"]), round(tw, 2)) for _, m, tw in active_lods),
        round(cas_strength, 3), round(sat_v, 3), round(con_v, 3), round(bri_v, 3),
        tuple(flag_sig_2d),
        round(eff_ret, 2),
        min(0.22, round(float(scene_cfg.get("vignette_strength", 0.14)), 2)),
        bool(scene_cfg.get("no_global_scrim", False)),
        w_spec_sig,
    )
    sat_hit = None
    with _POLY_CACHE_LOCK:
        cached_sat = _SAT_BASE_CACHE.get(sat_base_key)
        if cached_sat is not None:
            c_im, inv_H, mz, tx0, ty0, world_cx, world_cy, view_scale = cached_sat
            sat_hit = c_im.copy()

    if sat_hit is not None:
        canvas = sat_hit
    else:
        crop_np, _, inv_H = _warp_single_lod_np(
            (w, h), base_im, base_meta, cur_lon, cur_lat, cur_zoom, cur_bearing, cur_tilt, cx_s, cy_s, with_feather_alpha=False,
        )
        mz = int(base_meta["zoom"])
        tx0, ty0 = int(base_meta["tx0"]), int(base_meta["ty0"])
        world_cx, world_cy = lonlat_to_px(cur_lon, cur_lat, mz)
        view_scale = 2.0 ** (mz - cur_zoom)

        if active_lods:
            crop_np = crop_np.copy()
            for ov_im, ov_meta, ov_tw in active_lods:
                if ov_tw <= 0.01:
                    continue
                ov_rgb_np, ov_alpha_np, _ = _warp_single_lod_np(
                    (w, h), ov_im, ov_meta, cur_lon, cur_lat, cur_zoom, cur_bearing, cur_tilt, cx_s, cy_s, with_feather_alpha=True,
                )
                if ov_alpha_np is not None:
                    rx0, ry0, rbw, rbh = cv2.boundingRect(ov_alpha_np)
                    if rbw > 0 and rbh > 0:
                        a_sub = ov_alpha_np[ry0:ry0 + rbh, rx0:rx0 + rbw]
                        a_roi = a_sub[..., None].astype(np.float32) * (ov_tw / 255.0)
                        dst_roi = crop_np[ry0:ry0 + rbh, rx0:rx0 + rbw]
                        src_roi = ov_rgb_np[ry0:ry0 + rbh, rx0:rx0 + rbw]
                        ring = (a_sub >= 12) & (a_sub <= 240)
                        if int(np.count_nonzero(ring)) >= 40:
                            delta_c = np.clip(
                                dst_roi[ring].astype(np.float32).mean(axis=0) - src_roi[ring].astype(np.float32).mean(axis=0),
                                -28.0,
                                28.0,
                            )
                            src_f = np.clip(src_roi.astype(np.float32) + delta_c[None, None, :], 0.0, 255.0)
                        else:
                            src_f = src_roi.astype(np.float32)
                        crop_np[ry0:ry0 + rbh, rx0:rx0 + rbw] = np.clip(
                            dst_roi.astype(np.float32) * (1.0 - a_roi) + src_f * a_roi + 0.5,
                            0.0,
                            255.0,
                        ).astype(np.uint8)

    if not use_persp:
        crop_w = w * view_scale
        crop_h = h * view_scale
        camera_state = build_frame_camera_state(
            "flat_2d",
            size,
            cur_lon=cur_lon,
            cur_lat=cur_lat,
            mz=mz,
            world_cx=world_cx,
            world_cy=world_cy,
            view_scale=view_scale,
            crop_w=crop_w,
            crop_h=crop_h,
        )
    else:
        camera_state = build_frame_camera_state(
            "perspective_3d",
            size,
            cur_lon=cur_lon,
            cur_lat=cur_lat,
            mz=mz,
            world_cx=world_cx,
            world_cy=world_cy,
            view_scale=view_scale,
            cur_bearing=cur_bearing,
            cur_tilt=cur_tilt,
            cx_s=cx_s,
            cy_s=cy_s,
        )
    scene_cfg["_live_camera_state"] = camera_state
    scene_cfg_eff["_live_camera_state"] = camera_state

    def project(lon: float, lat: float) -> tuple[float, float]:
        return project_lonlat_to_frame(lon, lat, camera_state)

    if sat_hit is None:
        # Contrast-Adaptive Sharpening + fast SIMD LUT grading + sliced horizon & readability scrim
        cas_rgb = _apply_cas_sharpen(crop_np, strength=cas_strength)
        if abs(sat_v - 1.0) > 1e-3:
            cas_rgb = np.ascontiguousarray(ImageEnhance.Color(Image.fromarray(cas_rgb)).enhance(sat_v), dtype=np.uint8)
        if abs(con_v - 1.0) > 1e-3 or abs(bri_v - 1.0) > 1e-3:
            m_b = cv2.mean(cas_rgb)
            mean_lum = 0.299 * m_b[0] + 0.587 * m_b[1] + 0.114 * m_b[2]
            lut_vals = bri_v * (con_v * np.arange(256, dtype=np.float32) + (1.0 - con_v) * mean_lum)
            lut_u8 = np.clip(lut_vals + 0.5, 0.0, 255.0).astype(np.uint8)
            base_u8 = cv2.LUT(cas_rgb, lut_u8)
        else:
            base_u8 = cas_rgb.copy()

        if cur_tilt >= 8.0:
            top_h = max(1, min(h, int(math.ceil(h * 0.22))))
            yy_h = (np.arange(top_h, dtype=np.float32) / max(1, h - 1))[:, None]
            h_a = (((0.22 - yy_h) / 0.22).clip(0.0, 1.0) ** 1.5) * (min(110.0, cur_tilt * 3.8) / 255.0)
            a_col = h_a[..., None]
            top_slice = base_u8[:top_h].astype(np.float32)
            horiz_rgb = np.array([16.0, 46.0, 86.0], dtype=np.float32)
            base_u8[:top_h] = np.clip(top_slice * (1.0 - a_col) + horiz_rgb * a_col + 0.5, 0.0, 255.0).astype(np.uint8)

        _composite_2d_territory_flags(
            None, osm_polygons, scene_cfg_eff, t_shot, project, inv_H, tx0, ty0, mz, rgb_arr=base_u8,
        )
        base_u8 = _apply_cinematic_map_grading_and_focus(
            base_u8,
            osm_polygons,
            scene_cfg_eff,
            t_shot,
            project,
            cur_lon=cur_lon,
            cur_lat=cur_lat,
            cur_zoom=cur_zoom,
            view_scale=view_scale,
        )
        if not bool(scene_cfg.get("no_global_scrim", False)):
            scrim = _map_scrim_arr(w, h)
            top_s = max(1, min(h, int(math.ceil(h * 0.36))))
            bot_s = max(top_s, min(h, int(math.floor(h * 0.64))))
            for y_a, y_b in ((0, top_s), (bot_s, h)):
                if y_b > y_a:
                    sa = (scrim[y_a:y_b, :, 3:4].astype(np.float32)) * (1.0 / 255.0)
                    sc_rgb = scrim[y_a:y_b, :, :3].astype(np.float32)
                    base_u8[y_a:y_b] = np.clip(
                        base_u8[y_a:y_b].astype(np.float32) * (1.0 - sa) + sc_rgb * sa + 0.5, 0.0, 255.0
                    ).astype(np.uint8)

        canvas = Image.fromarray(base_u8).convert("RGBA")
        with _POLY_CACHE_LOCK:
            if len(_SAT_BASE_CACHE) >= 16:
                _SAT_BASE_CACHE.clear()
            _SAT_BASE_CACHE[sat_base_key] = (canvas.copy(), inv_H, mz, tx0, ty0, world_cx, world_cy, view_scale)

    me_layers_l1 = scene_cfg_eff.get("mapeffect_layers")
    if (
        (not SINGLE_CANONICAL_MAP_LOCK or bool(scene_cfg_eff.get("allow_map_style_lut", False)))
        and isinstance(me_layers_l1, dict)
        and (me_layers_l1.get("map_style") or me_layers_l1.get("map_morph"))
    ):
        from .mapeffect_engine import VisualHarmonyCoordinator
        canvas = VisualHarmonyCoordinator().apply_l1_style_and_morph(canvas, me_layers_l1, t_shot)

    _render_vector_map_overlays(
        canvas, size, project, osm_polygons, scene_cfg_eff, t_shot,
        out_pin_coords=out_pin_coords,
        occlude_box=occlude_box,
        occlude_alpha=occlude_alpha,
    )
    if isinstance(scene_cfg.get("inset_map"), dict):
        _render_inset_map(
            canvas, size, scene_cfg["inset_map"], osm_polygons, t_shot,
            loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_metas,
        )
    return canvas


def globe_to_map_handoff(globe: Image.Image, terrain: Image.Image, globe_camera: Mapping[str, Any],
                         map_camera: Mapping[str, Any], progress: float) -> Image.Image:
    """Match four ground points and reveal native terrain outward from the camera target."""
    u = smoothstep(clamp01(progress))
    if u <= 0:
        return globe
    if u >= 1:
        return terrain
    w, h = terrain.size
    mx, my = map_camera["world_cx"], map_camera["world_cy"]
    span = min(w, h) * 0.30 * map_camera["view_scale"]
    anchors = [px_to_lonlat(mx + dx * span, my + dy * span, int(map_camera["mz"]))
               for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    old = np.float32([project_lonlat_to_frame(*ll, globe_camera) for ll in anchors])
    new = np.float32([project_lonlat_to_frame(*ll, map_camera) for ll in anchors])
    target = old + u * (new - old)
    globe_h = cv2.getPerspectiveTransform(old, target)
    map_h = cv2.getPerspectiveTransform(new, target)
    out = cv2.warpPerspective(np.asarray(globe), globe_h, (w, h), borderMode=cv2.BORDER_REPLICATE)
    detail = cv2.warpPerspective(np.asarray(terrain), map_h, (w, h))
    valid = cv2.warpPerspective(np.full((h, w), 255, np.uint8), map_h, (w, h))
    yy, xx = np.ogrid[:h, :w]
    cx, cy = target.mean(axis=0)
    radius = u * math.hypot(max(cx, w-cx), max(cy, h-cy))
    # Only a narrow edge of the registered detail patch is feathered.
    weight = (valid / np.float32(255)) * np.clip((radius - np.hypot(xx-cx, yy-cy)) / 8, 0, 1)
    return Image.fromarray(np.uint8(out + weight[..., None] * (detail.astype(np.float32) - out)))


def _drape_mosaic_on_sphere(
    sampled_rgb: np.ndarray,
    lon_deg: np.ndarray,
    lat_deg: np.ndarray,
    mosaic_img: Image.Image,
    mmeta: dict[str, Any],
    *,
    px_km_med: float | None = None,
    chunk_pixels: int = 65536,
) -> None:
    """Blend a mipmapped Web Mercator mosaic cleanly onto visible 3D sphere pixels with smooth edge feathering."""
    mz_orig = int(mmeta["zoom"])
    m_mid_lat = float(0.5 * (px_to_lonlat(0.0, float(int(mmeta["ty0"]) * 256.0), mz_orig)[1]
                             + px_to_lonlat(0.0, float(int(mmeta["ty0"]) * 256.0 + mosaic_img.height), mz_orig)[1]))
    mip_img = mosaic_img
    mip_factor = 1
    if px_km_med is not None and px_km_med > 0.0:
        tex_km = (40075.0 * max(0.2, math.cos(math.radians(m_mid_lat)))) / (256.0 * (2 ** mz_orig))
        drape_view_scale = max(1.0, float(px_km_med) / max(1e-4, tex_km))
        mip_img, mip_factor = _get_mosaic_mip_level(mosaic_img, mmeta, drape_view_scale)
    mw, mh = int(mip_img.width), int(mip_img.height)
    if mw < 16 or mh < 16:
        return
    tile_px = 256.0 / float(mip_factor)
    world_scale = tile_px * (2 ** mz_orig)
    tx0, ty0 = int(mmeta["tx0"]), int(mmeta["ty0"])
    m_mid_px = float(tx0) * tile_px + mw * 0.5
    m_mid_lon = (m_mid_px / world_scale) * 360.0 - 180.0
    m_half_dlon = min(179.0, (mw * 0.5 / world_scale) * 360.0 + 0.5)
    _, m_lat_max = px_to_lonlat(0.0, float(ty0 * 256.0), mz_orig)
    _, m_lat_min = px_to_lonlat(0.0, float(ty0 * 256.0 + mosaic_img.height), mz_orig)

    dlon = ((lon_deg - m_mid_lon + 540.0) % 360.0) - 180.0
    cand = np.flatnonzero((np.abs(dlon) <= m_half_dlon) & (lat_deg >= m_lat_min) & (lat_deg <= m_lat_max))
    if cand.size == 0:
        return

    mip_meta = {**mmeta, "sha256": f"{mmeta.get('sha256', '')}_m{mip_factor}"}
    m_arr = _mosaic_to_np(mip_img, mip_meta)
    margin = max(16.0, 0.12 * float(min(mw, mh)))
    # Same bilinear sample/feather equations, bounded temporary buffers. Full-HD
    # previously allocated four RGB float arrays for every visible pixel per worker.
    chunk_pixels = max(1, int(chunk_pixels))
    for offset in range(0, len(cand), chunk_pixels):
        indices = cand[offset:offset+chunk_pixels]
        fx = mw * 0.5 + (dlon[indices] / 360.0) * world_scale
        lat_c = np.radians(np.clip(lat_deg[indices], -MAX_MERCATOR_LAT, MAX_MERCATOR_LAT))
        fy = (1.0 - np.arcsinh(np.tan(lat_c)) / math.pi) * 0.5 * world_scale - float(ty0 * tile_px)
        inside = (fx >= 0.0) & (fx <= float(mw - 1)) & (fy >= 0.0) & (fy <= float(mh - 1))
        if not np.any(inside):
            continue
        sub = indices[inside]
        fx_s = fx[inside].astype(np.float32)
        fy_s = fy[inside].astype(np.float32)
        tex_rgb = _cv2_remap_1d(m_arr, fx_s, fy_s, border_mode=cv2.BORDER_REPLICATE)
        tex_rgb = np.clip((tex_rgb - 128.0) * 1.07 + 128.0, 0.0, 255.0) * 0.98
        edge_d = np.minimum(np.minimum(fx_s, float(mw - 1) - fx_s), np.minimum(fy_s, float(mh - 1) - fy_s))
        w_f = np.clip(edge_d / margin, 0.0, 1.0).astype(np.float32)
        w_f = (w_f * w_f * (3.0 - 2.0 * w_f))[:, None]
        sampled_rgb[sub] = sampled_rgb[sub] * (1.0 - w_f) + tex_rgb * w_f


def render_globe_3d_frame(
    size: tuple[int, int],
    osm_polygons: dict[str, Any],
    scene_cfg: dict[str, Any],
    t_shot: float,
    *,
    loaded_mosaics: dict[str, Image.Image] | None = None,
    mosaic_metas: dict[str, dict[str, Any]] | None = None,
    out_pin_coords: dict[str, tuple[float, float]] | None = None,
    occlude_box: tuple[int, int, int, int] | None = None,
    occlude_alpha: float = 0.0,
) -> Image.Image:
    """Render an Esri World Imagery globe with regional detail and limb antialiasing."""
    w, h = size
    cx = float(scene_cfg.get("globe_cx", 0.50)) * w
    cy = float(scene_cfg.get("globe_cy", 0.50)) * h
    mips = _load_esri_globe_mipmaps()
    equator_km_per_texel = 2.0 * math.pi * 6371.0 / mips[0].shape[1]

    proj_mode = str(scene_cfg.get("projection") or "perspective").lower()
    if proj_mode == "orthographic":
        cam_span = max(0.16, float(scene_cfg.get("camera_duration", 0.36)))
        cam_t = quintic_in_out(clamp01(t_shot / cam_span))
        c0 = scene_cfg.get("center") or [-95.0, 22.0]
        c1 = scene_cfg.get("end_center") or c0
        cam_lon = float(c0[0]) + (float(c1[0]) - float(c0[0])) * cam_t
        cam_lat = float(c0[1]) + (float(c1[1]) - float(c0[1])) * cam_t

        sc0 = float(scene_cfg.get("globe_scale", 0.415))
        sc1 = float(scene_cfg.get("end_globe_scale", sc0))
        if c0 == c1 and abs(sc1 - sc0) < 1e-4 and bool(scene_cfg.get("auto_phase_a_push", True)):
            sc1 = min(0.58, sc0 + 0.024)
        cur_scale = sc0 + (sc1 - sc0) * cam_t
        R = max(60.0, w * cur_scale)

        bg_arr = _space_bg_template(w, h).reshape(h, w, 3).copy()
        yy_bg, xx_bg = np.mgrid[0:h, 0:w].astype(np.float32)
        halo_r = np.hypot((xx_bg - cx) / max(1.0, R), (yy_bg - cy) / max(1.0, R))
        outer_glow = np.exp(-np.clip((halo_r - 1.0) * 6.5, 0.0, 20.0)) * np.where(halo_r > 0.96, 1.0, 0.0)
        bg_arr[..., 0] += outer_glow * 18.0
        bg_arr[..., 1] += outer_glow * 88.0
        bg_arr[..., 2] += outer_glow * 155.0

        x0 = max(0, int(math.floor(cx - R - 2)))
        x1 = min(w, int(math.ceil(cx + R + 2)))
        y0 = max(0, int(math.floor(cy - R - 2)))
        y1 = min(h, int(math.ceil(cy + R + 2)))

        lam0 = math.radians(cam_lon)
        phi0 = math.radians(max(-88.0, min(88.0, cam_lat)))
        F = np.array([math.cos(phi0) * math.cos(lam0), math.cos(phi0) * math.sin(lam0), math.sin(phi0)], dtype=np.float32)
        E = np.array([-math.sin(lam0), math.cos(lam0), 0.0], dtype=np.float32)
        N = np.array([-math.sin(phi0) * math.cos(lam0), -math.sin(phi0) * math.sin(lam0), math.cos(phi0)], dtype=np.float32)

        if x1 > x0 and y1 > y0:
            px_grid = np.arange(x0, x1, dtype=np.float32)[None, :]
            py_grid = np.arange(y0, y1, dtype=np.float32)[:, None]
            nx = (px_grid - cx) / R
            ny = -(py_grid - cy) / R
            r2 = nx * nx + ny * ny
            mask = r2 <= 1.0
            nz = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
            Px = nx * E[0] + ny * N[0] + nz * F[0]
            Py = nx * E[1] + ny * N[1] + nz * F[1]
            Pz = nx * E[2] + ny * N[2] + nz * F[2]
            lat = np.arcsin(np.clip(Pz, -1.0, 1.0))
            lon = np.arctan2(Py, Px)
            tpx_ortho = (6371.0 / max(1.0, R)) / (equator_km_per_texel * np.maximum(0.32, np.sqrt(np.maximum(0.05, nz))))
            sampled = _sample_globe_trilinear(mips, lon, lat, tpx_ortho)
            if loaded_mosaics and mosaic_metas:
                ids = scene_cfg.get("detail_map_ids") or [scene_cfg.get("detail_map_id")]
                for did in ids:
                    if did in mosaic_metas and did in loaded_mosaics:
                        _drape_mosaic_on_sphere(sampled.reshape(-1, 3), np.degrees(lon).ravel(),
                                                np.degrees(lat).ravel(), loaded_mosaics[did],
                                                mosaic_metas[did], px_km_med=6371.0/R)
            term = scene_cfg.get("day_night_terminator")
            if isinstance(term, dict):
                s_lon = math.radians(float(term.get("sun_lon", cam_lon - 28.0)))
                s_lat = math.radians(float(term.get("sun_lat", 16.0)))
                S = np.array([math.cos(s_lat) * math.cos(s_lon), math.cos(s_lat) * math.sin(s_lon), math.sin(s_lat)], dtype=np.float32)
                day_t = np.clip(((Px * S[0] + Py * S[1] + Pz * S[2]) + 0.14) / 0.28, 0.0, 1.0)
                day_t = day_t * day_t * (3.0 - 2.0 * day_t)
                n_dim = float(term.get("night_dim", 0.34))
                light = (n_dim + (1.14 - n_dim) * day_t)[..., None]
            else:
                sun_vec = F * 0.82 - E * 0.36 + N * 0.42
                sun_vec = sun_vec / np.linalg.norm(sun_vec)
                light = (0.76 + 0.36 * np.clip(Px * sun_vec[0] + Py * sun_vec[1] + Pz * sun_vec[2], 0.0, 1.0))[..., None]
            fresnel = ((1.0 - nz) ** 2.6)[..., None]
            atmo = np.array([[[53.0, 184.0, 229.0]]], dtype=np.float32) * (fresnel * 0.55)
            lit_globe = sampled * light + atmo
            if scene_cfg.get("min_visible_lat") is not None:
                min_lat_rad = math.radians(float(scene_cfg["min_visible_lat"]))
                vis_band = np.clip((lat - (min_lat_rad - 0.08)) / 0.12, 0.0, 1.0)
                vis_band = (vis_band * vis_band * (3.0 - 2.0 * vis_band))[..., None]
                space_fade = np.array([[[8.0, 18.0, 36.0]]], dtype=np.float32) + atmo * 0.45
                lit_globe = space_fade + (lit_globe - space_fade) * vis_band
            bg_arr[y0:y1, x0:x1] = np.where(mask[..., None], lit_globe, bg_arr[y0:y1, x0:x1])

        camera_state = build_frame_camera_state(
            "globe_orthographic",
            size,
            cx_s=cx,
            cy_s=cy,
            R=R,
            E=E,
            N=N,
            F=F,
        )
        scene_cfg["_live_camera_state"] = camera_state

        def project_3d(lon_v: float, lat_v: float) -> tuple[float, float]:
            return project_lonlat_to_frame(lon_v, lat_v, camera_state)

        def visible_3d(lon_v: float, lat_v: float) -> bool:
            return is_lonlat_visible_in_frame(lon_v, lat_v, camera_state)

        def _sphere_proj_vec(lon_v: float, lat_v: float) -> tuple[float, float, float]:
            return _globe_project_vec_with_state(lon_v, lat_v, camera_state)

        e_sx, e_sy, R_app = cx, cy, R
    else:
        # True 3D Pinhole Perspective Camera on R_EARTH = 6371 km sphere
        R_EARTH = 6371.0
        fov_deg = max(24.0, min(68.0, float(scene_cfg.get("fov_deg", 42.0))))
        tan_half = math.tan(math.radians(fov_deg) * 0.5)
        orb_factor = (float(h) / max(1.0, float(w))) * 0.5 / tan_half

        def _range_from_scale(sc_val: float) -> float:
            d_lim = math.hypot(R_EARTH, (orb_factor * R_EARTH) / max(0.20, float(sc_val)))
            return max(120.0, d_lim - R_EARTH)

        def _range_from_zoom(z_val: float) -> float:
            zc = max(1.5, min(6.2, float(z_val)))
            return 18500.0 * (2.0 ** (-(zc - 1.8) * 0.62))

        detail_ids = list(scene_cfg.get("detail_map_ids") or ([scene_cfg["detail_map_id"]] if scene_cfg.get("detail_map_id") else []))
        has_loaded_detail = bool(loaded_mosaics and any(did in loaded_mosaics for did in detail_ids))
        if not detail_ids and loaded_mosaics:
            auto_dids = [str(k) for k in loaded_mosaics.keys() if not str(k).endswith("__lod1")]
            has_loaded_detail = bool(auto_dids)
        default_sharp_min = 450.0 if (has_loaded_detail and loaded_mosaics) else 3800.0
        min_sharp_range = float(scene_cfg.get("min_sharp_range_km", default_sharp_min))
        eff_min_r = 90.0 if bool(scene_cfg.get("allow_close_globe", False)) else min_sharp_range

        traj_fn = scene_cfg.get("trajectory_fn")
        c0 = scene_cfg.get("center") or [-95.0, 22.0]
        c1 = scene_cfg.get("end_center") or c0
        if callable(traj_fn):
            tlon, tlat, tzoom, tbrg, ttilt = traj_fn(clamp01(float(t_shot)))
            cam_lon = float(tlon)
            cam_lat = max(-87.5, min(87.5, float(tlat)))
            cur_globe_zoom = float(tzoom)
            cur_range = max(eff_min_r, _range_from_zoom(cur_globe_zoom))
            cur_pitch = -max(32.0, min(86.0, 84.0 - max(0.0, min(55.0, float(ttilt))) * 0.85))
            cur_hdg = float(tbrg)
            if scene_cfg.get("match_terrain_camera"):
                # At the handoff, one Mercator pixel and one camera pixel cover
                # the same ground distance at the target latitude.
                km_at_z0 = 2 * math.pi * R_EARTH * math.cos(math.radians(cam_lat)) / 256
                focal_px = h / (2 * tan_half)
                join_z = 5.65
                join_range = focal_px * km_at_z0 / (2 ** join_z)
                u = clamp01((cur_globe_zoom - 2.5) / (join_z - 2.5))
                if cur_globe_zoom < join_z:
                    cur_range = math.exp((1-u)*math.log(_range_from_scale(0.42)) + u*math.log(join_range))
                else:
                    cur_range = focal_px * km_at_z0 / (2 ** cur_globe_zoom)
                cur_pitch += u * ((float(ttilt) - 90.0) - cur_pitch)
        else:
            cam_span = max(0.18, float(scene_cfg.get("camera_duration", 0.94)))
            cam_t = quintic_in_out(clamp01(t_shot / cam_span))
            d_lon_c = ((float(c1[0]) - float(c0[0]) + 540.0) % 360.0) - 180.0
            cam_lon = float(c0[0]) + d_lon_c * cam_t
            cam_lat = max(-87.5, min(87.5, float(c0[1]) + (float(c1[1]) - float(c0[1])) * cam_t))

            sc0 = float(scene_cfg.get("globe_scale", 0.44))
            sc1 = float(scene_cfg.get("end_globe_scale", sc0))
            if ("range_km" not in scene_cfg) and ("globe_scale" not in scene_cfg) and ("zoom" in scene_cfg):
                z0_g = float(scene_cfg.get("zoom", 3.2))
                z1_g = float(scene_cfg.get("end_zoom", z0_g))
                raw_r0 = _range_from_zoom(z0_g)
                raw_r1 = _range_from_zoom(z1_g)
                cur_globe_zoom = z0_g + (z1_g - z0_g) * cam_t
            else:
                raw_r0 = float(scene_cfg.get("range_km", _range_from_scale(sc0)))
                raw_r1 = float(scene_cfg.get("end_range_km", _range_from_scale(sc1) if "end_globe_scale" in scene_cfg else raw_r0))
                cur_globe_zoom = 3.5
            r0 = max(eff_min_r, raw_r0)
            r1 = max(eff_min_r, raw_r1)
            if "pitch_deg" in scene_cfg or "end_pitch_deg" in scene_cfg:
                default_pitch = -84.0 if (r0 >= 12000.0 and "pitch_deg" not in scene_cfg) else -44.0
                p0 = float(scene_cfg.get("pitch_deg", default_pitch))
                p1 = float(scene_cfg.get("end_pitch_deg", p0))
            elif "tilt_deg" in scene_cfg or "end_tilt_deg" in scene_cfg:
                p0 = -max(32.0, min(86.0, 84.0 - max(0.0, min(55.0, float(scene_cfg.get("tilt_deg", 45.0)))) * 0.85))
                p1 = -max(32.0, min(86.0, 84.0 - max(0.0, min(55.0, float(scene_cfg.get("end_tilt_deg", scene_cfg.get("tilt_deg", 45.0))))) * 0.85))
            else:
                default_pitch = -84.0 if r0 >= 12000.0 else -44.0
                p0 = default_pitch
                p1 = p0
            h0 = float(scene_cfg.get("heading_deg", scene_cfg.get("bearing_deg", 0.0)))
            h1 = float(scene_cfg.get("end_heading_deg", scene_cfg.get("end_bearing_deg", h0)))

            if c0 == c1 and abs(r1 - r0) < 1.0 and abs(p1 - p0) < 0.5 and abs(h1 - h0) < 0.5 and bool(scene_cfg.get("auto_phase_a_push", True)):
                r1 = max(eff_min_r, r0 * 0.88)
                h1 = h0 + 6.0

            cur_range = math.exp(math.log(r0) + (math.log(r1) - math.log(r0)) * cam_t)
            cur_pitch = max(-88.0, min(-20.0, p0 + (p1 - p0) * cam_t))
            d_hdg = ((h1 - h0 + 540.0) % 360.0) - 180.0
            cur_hdg = h0 + d_hdg * cam_t

        lam0 = math.radians(cam_lon)
        phi0 = math.radians(cam_lat)
        U = np.array([math.cos(phi0) * math.cos(lam0), math.cos(phi0) * math.sin(lam0), math.sin(phi0)], dtype=np.float32)
        E0 = np.array([-math.sin(lam0), math.cos(lam0), 0.0], dtype=np.float32)
        N0 = np.array([-math.sin(phi0) * math.cos(lam0), -math.sin(phi0) * math.sin(lam0), math.cos(phi0)], dtype=np.float32)

        hdg_r = math.radians(cur_hdg)
        alpha_r = math.radians(abs(cur_pitch))
        H_fwd = math.sin(hdg_r) * E0 + math.cos(hdg_r) * N0
        Cam_R = (math.cos(hdg_r) * E0 - math.sin(hdg_r) * N0).astype(np.float32)
        Cam_F = (math.cos(alpha_r) * H_fwd - math.sin(alpha_r) * U).astype(np.float32)
        Cam_U = (math.sin(alpha_r) * H_fwd + math.cos(alpha_r) * U).astype(np.float32)
        C_cam = (R_EARTH * U + cur_range * (-math.cos(alpha_r) * H_fwd + math.sin(alpha_r) * U)).astype(np.float32)

        if not detail_ids and cur_range <= 4200.0 and loaded_mosaics:
            detail_ids = [str(k) for k in loaded_mosaics.keys() if "__lod" not in str(k)]
        if mosaic_metas:
            # Paint coarse coverage first so a regional patch cannot obscure finer imagery.
            detail_ids = sorted(detail_ids, key=lambda did: (mosaic_metas.get(did) or {}).get("zoom", -1))
        detail_sig = tuple(
            (did, str((mosaic_metas or {}).get(did, {}).get("sha256", "")))
            for did in detail_ids
            if loaded_mosaics and mosaic_metas and did in loaded_mosaics and did in mosaic_metas
        )

        sat_g = float(scene_cfg.get("sat", 1.08))
        con_g = float(scene_cfg.get("contrast", 1.08))
        bri_g = float(scene_cfg.get("brightness", 1.15))
        poly_specs = scene_cfg.get("polygons") or []
        flag_entries: list[tuple[dict[str, Any], dict[str, Any], str, float]] = []
        flag_sig_items: list[tuple[str, float]] = []
        for pspec in poly_specs:
            if not isinstance(pspec, dict) or not bool(pspec.get("flag_fill", True)):
                continue
            p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
            p_entry = osm_polygons.get(p_id) or {}
            flag_png = str(p_entry.get("flag_png") or "")
            e_iso2 = str(p_entry.get("flag_iso2") or "").lower()
            if not flag_png or (e_iso2 == "vn" and not bool(p_entry.get("sovereign_archipelagos"))):
                continue
            if e_iso2 == "vn" and not bool(pspec.get("show_flag_fill_on_zoom", True)):
                continue
            f_weight = _compute_flag_fade_weight(pspec, scene_cfg, t_shot, cur_zoom=cur_globe_zoom)
            if f_weight <= 0.02:
                continue
            geom_obj = pspec.get("geojson") or p_entry.get("geometry")
            if not geom_obj:
                continue
            flag_entries.append((pspec, p_entry, flag_png, f_weight))
            flag_sig_items.append((p_id or flag_png, round(f_weight, 3)))

        term = scene_cfg.get("day_night_terminator")
        term_sig = (
            (round(float(term.get("sun_lon", cam_lon - 28.0)), 2), round(float(term.get("sun_lat", 16.0)), 2), round(float(term.get("night_dim", 0.34)), 3))
            if isinstance(term, dict)
            else None
        )
        base_key = (
            w, h, round(cx, 1), round(cy, 1), round(fov_deg, 2),
            round(cam_lon, 4), round(cam_lat, 4), round(cur_range, 2),
            round(cur_pitch, 3), round(cur_hdg, 3),
            term_sig, scene_cfg.get("min_visible_lat"), detail_sig, tuple(flag_sig_items),
            round(sat_g, 3), round(con_g, 3), round(bri_g, 3),
        )
        cached_base_img: Image.Image | None = None
        with _POLY_CACHE_LOCK:
            hit_im = _GLOBE_BASE_CACHE.get(base_key)
            if hit_im is not None:
                cached_base_img = hit_im.copy()

        if cached_base_img is None:
            rays_cam = _camera_ray_bundle(w, h, round(cx), round(cy), round(fov_deg * 10.0))
            basis = np.stack([Cam_R, Cam_U, Cam_F], axis=0)
            D = rays_cam @ basis
            b = D[:, 0] * C_cam[0] + D[:, 1] * C_cam[1] + D[:, 2] * C_cam[2]
            c_cam_sq = float(np.dot(C_cam, C_cam))
            c_val = c_cam_sq - (R_EARTH * R_EARTH)
            disc = b * b - c_val
            hit_mask = (disc >= 0.0) & (b < 0.0)

            bg_flat = _space_bg_template(w, h).copy()
            sky_idx = np.flatnonzero((~hit_mask) & (b < 0.0))
            if sky_idx.size > 0:
                r_closest = np.sqrt(np.maximum(0.0, c_cam_sq - (b[sky_idx] * b[sky_idx])))
                atmo_scale_km = max(38.0, min(165.0, cur_range * 0.042))
                h_norm = np.clip((r_closest - R_EARTH) / atmo_scale_km, 0.0, 12.0)
                glow = (0.72 * np.exp(-h_norm * 3.8) + 0.28 * np.exp(-h_norm * 1.45))[:, None]
                bg_flat[sky_idx, 0] += glow[:, 0] * 38.0
                bg_flat[sky_idx, 1] += glow[:, 0] * 156.0
                bg_flat[sky_idx, 2] += glow[:, 0] * 246.0

            hit_idx = np.flatnonzero(hit_mask)
            if hit_idx.size > 0:
                D_hit = D[hit_idx]
                t_hit = -b[hit_idx] - np.sqrt(np.maximum(0.0, disc[hit_idx]))
                P = (C_cam[None, :] + t_hit[:, None] * D_hit) * np.float32(1.0 / R_EARTH)
                lat_r = np.arcsin(np.clip(P[:, 2], -1.0, 1.0))
                lon_r = np.arctan2(P[:, 1], P[:, 0])
                lon_deg = np.degrees(lon_r).astype(np.float32)
                lat_deg = np.degrees(lat_r).astype(np.float32)

                ndotv = np.clip(-(P[:, 0] * D_hit[:, 0] + P[:, 1] * D_hit[:, 1] + P[:, 2] * D_hit[:, 2]), 0.0, 1.0)
                px_km = t_hit * ((2.0 * tan_half) / float(max(1, h)))
                tpx = px_km / (equator_km_per_texel * np.maximum(0.28, np.sqrt(np.maximum(0.06, ndotv))))
                sampled = _sample_globe_trilinear(mips, lon_r, lat_r, tpx)

                if loaded_mosaics and mosaic_metas:
                    px_km_med = float(np.median(px_km))
                    for did in detail_ids:
                        if did in loaded_mosaics and did in mosaic_metas:
                            _drape_mosaic_on_sphere(sampled, lon_deg, lat_deg, loaded_mosaics[did], mosaic_metas[did], px_km_med=px_km_med)

                # Drape country flags directly inside Natural Earth polygons on the 3D globe background
                for pspec, p_entry, flag_png, f_weight in flag_entries:
                    geom_obj = pspec.get("geojson") or p_entry.get("geometry")
                    clusters = _get_flag_clusters(flag_png, geom_obj)
                    for cl in clusters:
                        mid_lon = float(cl["mid_lon"])
                        half_span = float(cl["half_span_lon"])
                        min_lat = float(cl["min_lat"])
                        max_lat = float(cl["max_lat"])
                        if cl["min_lon"] >= -180.0 and cl["max_lon"] <= 180.0 and abs(mid_lon) + half_span <= 179.9:
                            in_c = np.flatnonzero(
                                (lon_deg >= cl["min_lon"])
                                & (lon_deg <= cl["max_lon"])
                                & (lat_deg >= min_lat)
                                & (lat_deg <= max_lat)
                            )
                            dlon_vals = lon_deg[in_c] - mid_lon
                        else:
                            dlon_c = ((lon_deg - mid_lon + 540.0) % 360.0) - 180.0
                            in_c = np.flatnonzero(
                                (np.abs(dlon_c) <= half_span)
                                & (lat_deg >= min_lat)
                                & (lat_deg <= max_lat)
                            )
                            dlon_vals = dlon_c[in_c]
                        if in_c.size == 0:
                            continue
                        rgba_cl = cl["rgba"]
                        fh_c, fw_c = rgba_cl.shape[:2]
                        fx_c = (dlon_vals + half_span) / max(1e-4, 2.0 * half_span) * (fw_c - 1)
                        fy_c = (max_lat - lat_deg[in_c]) / max(1e-4, max_lat - min_lat) * (fh_c - 1)
                        px_f = _sample_rgba_bilinear(rgba_cl, fx_c, fy_c)
                        nz_f = px_f[:, 3] > 2.0
                        if not np.any(nz_f):
                            continue
                        t_sub = in_c[nz_f]
                        base_px = sampled[t_sub]
                        fa = ((px_f[nz_f, 3] / 255.0) * f_weight)[:, None]
                        sampled[t_sub] = _blend_cinematic_flag_rgb(base_px, px_f[nz_f, :3], fa)

                # Sunlight shading + Fresnel atmospheric limb rim + optional Day/Night Terminator
                if isinstance(term, dict):
                    s_lon = math.radians(float(term.get("sun_lon", cam_lon - 28.0)))
                    s_lat = math.radians(float(term.get("sun_lat", 16.0)))
                    S = np.array([math.cos(s_lat) * math.cos(s_lon), math.cos(s_lat) * math.sin(s_lon), math.sin(s_lat)], dtype=np.float32)
                    dot_s = P[:, 0] * S[0] + P[:, 1] * S[1] + P[:, 2] * S[2]
                    day_t = np.clip((dot_s + 0.14) / 0.28, 0.0, 1.0)
                    day_t = day_t * day_t * (3.0 - 2.0 * day_t)
                    n_dim = float(term.get("night_dim", 0.34))
                    light = (n_dim + (1.14 - n_dim) * day_t)[:, None]
                else:
                    sun_vec = (U * 0.72 - Cam_R * 0.42 + Cam_U * 0.34).astype(np.float32)
                    sun_vec = sun_vec / np.maximum(np.linalg.norm(sun_vec), 1e-6)
                    ndotl = np.clip(P[:, 0] * sun_vec[0] + P[:, 1] * sun_vec[1] + P[:, 2] * sun_vec[2], 0.0, 1.0)
                    light = (0.94 + 0.34 * ndotl)[:, None]

                # Thin sapphire Fresnel atmospheric limb rim + subtle ocean sun specular glint
                fresnel = ((1.0 - ndotv) ** 3.4)[:, None]
                atmo = np.array([[68.0, 194.0, 248.0]], dtype=np.float32) * (fresnel * 0.72)
                sun_dir = sun_vec if not isinstance(term, dict) else S
                half_v = (sun_dir - np.mean(D_hit, axis=0)).astype(np.float32)
                half_v = half_v / np.maximum(np.linalg.norm(half_v), 1e-6)
                ndoth = np.clip(P[:, 0] * half_v[0] + P[:, 1] * half_v[1] + P[:, 2] * half_v[2], 0.0, 1.0)
                sea_mask = np.clip((sampled[:, 2] - sampled[:, 0] * 1.12 - 6.0) / 24.0, 0.0, 1.0) * np.clip((175.0 - sampled[:, 1]) / 65.0, 0.0, 1.0)
                _nd2 = ndoth * ndoth
                _nd4 = _nd2 * _nd2
                _nd8 = _nd4 * _nd4
                _nd24 = _nd8 * _nd8 * _nd8
                ocean_spec = (_nd24 * sea_mask)[:, None] * np.array([[22.0, 34.0, 42.0]], dtype=np.float32)
                lit_globe = sampled * light + atmo + ocean_spec
                if abs(con_g - 1.0) > 1e-3 or abs(bri_g - 1.0) > 1e-3:
                    earth_luma = float(np.mean(0.299 * lit_globe[:, 0] + 0.587 * lit_globe[:, 1] + 0.114 * lit_globe[:, 2]))
                    lit_globe = bri_g * (con_g * lit_globe + (1.0 - con_g) * earth_luma)
                if abs(sat_g - 1.0) > 1e-3:
                    gray_g = (0.299 * lit_globe[:, 0] + 0.587 * lit_globe[:, 1] + 0.114 * lit_globe[:, 2])[:, None]
                    lit_globe = gray_g + (lit_globe - gray_g) * sat_g
                lit_globe = np.clip(lit_globe, 0.0, 255.0)
                if scene_cfg.get("min_visible_lat") is not None:
                    min_lat_rad = math.radians(float(scene_cfg["min_visible_lat"]))
                    vis_band = np.clip((lat_r - (min_lat_rad - 0.08)) / 0.12, 0.0, 1.0)
                    vis_band = (vis_band * vis_band * (3.0 - 2.0 * vis_band))[:, None]
                    space_fade = np.array([[8.0, 18.0, 36.0]], dtype=np.float32) + atmo * 0.45
                    lit_globe = space_fade + (lit_globe - space_fade) * vis_band
                # Sub-pixel analytic horizon anti-aliasing along Earth's outer limb
                r_closest_hit = np.sqrt(np.maximum(0.0, c_cam_sq - (b[hit_idx] * b[hit_idx])))
                t_limb = math.sqrt(max(1.0, c_cam_sq - R_EARTH * R_EARTH))
                px_limb_km = max(0.5, t_limb * ((2.0 * tan_half) / float(max(1, h))))
                cov = np.clip((R_EARTH - r_closest_hit) / px_limb_km + 0.5, 0.0, 1.0)[:, None]
                sky_limb = bg_flat[hit_idx] + np.array([[26.0, 124.0, 214.0]], dtype=np.float32)
                bg_flat[hit_idx] = lit_globe * cov + sky_limb * (1.0 - cov)

            bg_arr = _apply_cas_sharpen(np.clip(bg_flat.reshape(h, w, 3), 0, 255).astype(np.uint8), strength=float(scene_cfg.get("cas_strength", 0.36)))
            cached_base_img = Image.fromarray(bg_arr).convert("RGBA")
            with _POLY_CACHE_LOCK:
                if len(_GLOBE_BASE_CACHE) >= 16:
                    _GLOBE_BASE_CACHE.clear()
                _GLOBE_BASE_CACHE[base_key] = cached_base_img.copy()

        camera_state = build_frame_camera_state(
            "globe_perspective",
            size,
            cx_s=cx,
            cy_s=cy,
            R_EARTH=R_EARTH,
            tan_half=tan_half,
            C_cam=C_cam,
            Cam_R=Cam_R,
            Cam_U=Cam_U,
            Cam_F=Cam_F,
        )
        scene_cfg["_live_camera_state"] = camera_state

        def _sphere_proj_vec(lon_v: float, lat_v: float) -> tuple[float, float, float]:
            return _globe_project_vec_with_state(lon_v, lat_v, camera_state)

        def project_3d(lon_v: float, lat_v: float) -> tuple[float, float]:
            return project_lonlat_to_frame(lon_v, lat_v, camera_state)

        def visible_3d(lon_v: float, lat_v: float) -> bool:
            return is_lonlat_visible_in_frame(lon_v, lat_v, camera_state)

        d_e = float(np.linalg.norm(C_cam))
        V_e = -C_cam
        z_e = max(10.0, float(np.dot(V_e, Cam_F)))
        e_sx = cx + (float(np.dot(V_e, Cam_R)) / z_e) / tan_half * (h * 0.5)
        e_sy = cy - (float(np.dot(V_e, Cam_U)) / z_e) / tan_half * (h * 0.5)
        R_app = (R_EARTH / max(100.0, math.sqrt(max(1.0, d_e * d_e - R_EARTH * R_EARTH)))) / tan_half * (h * 0.5)

    canvas = cached_base_img if proj_mode != "orthographic" else Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8)).convert("RGBA")
    if "spotlight_retain" in scene_cfg:
        g_dim = 1.0 - max(0.50, min(1.0, float(scene_cfg["spotlight_retain"])))
    else:
        g_dim = float(scene_cfg.get("focus_dimming", 0.34))
    if g_dim > 0.01 and ((scene_cfg.get("polygons") or []) or (scene_cfg.get("routes") or []) or (scene_cfg.get("pins") or [])):
        hw_g, hh_g = max(32, w // 2), max(32, h // 2)
        foc_g = np.zeros((hh_g, hw_g), dtype=np.uint8)
        polys_g = list(scene_cfg.get("polygons") or [])
        any_foc_g = any(isinstance(ps, dict) and bool(ps.get("focus", False)) for ps in polys_g)
        for pspec in polys_g:
            if not isinstance(pspec, dict) or (any_foc_g and not bool(pspec.get("focus", False))):
                continue
            p_id = str(pspec.get("osm_id") or pspec.get("id") or "")
            p_entry = osm_polygons.get(p_id) or {}
            geom = pspec.get("geojson") or p_entry.get("geometry")
            if geom:
                for ring in _iter_polygon_rings(geom):
                    pts_v = [project_3d(float(pt[0]), float(pt[1])) for pt in ring[::max(1, len(ring) // 160)] if visible_3d(float(pt[0]), float(pt[1]))]
                    if len(pts_v) >= 3 and max(abs(b[0] - a[0]) for a, b in zip(pts_v[:-1], pts_v[1:])) <= w * 0.45:
                        cv2.fillPoly(foc_g, [np.round(np.array(pts_v, dtype=np.float32) * 0.5).astype(np.int32)], 255)
            if bool(pspec.get("show_sovereign_archipelagos", True)):
                for arch in (p_entry.get("sovereign_archipelagos") or []):
                    ctr = arch.get("center") or [arch.get("lon", 0.0), arch.get("lat", 0.0)]
                    clon, clat = float(ctr[0]), float(ctr[1])
                    if visible_3d(clon, clat):
                        ax, ay = project_3d(clon, clat)
                        cv2.circle(foc_g, (round(ax * 0.5), round(ay * 0.5)), max(12, round(min(hw_g, hh_g) * 0.075)), 255, -1)
        for rspec in (scene_cfg.get("routes") or [])[:2]:
            pts_rv = [project_3d(float(pt[0]), float(pt[1])) for pt in (rspec.get("points") or []) if visible_3d(float(pt[0]), float(pt[1]))]
            if len(pts_rv) >= 2:
                cv2.polylines(foc_g, [np.round(np.array(pts_rv, dtype=np.float32) * 0.5).astype(np.int32)], False, 255, max(16, round(min(hw_g, hh_g) * 0.09)))
        for p_item in (scene_cfg.get("pins") or [])[:2]:
            if isinstance(p_item, dict) and "lon" in p_item and "lat" in p_item and visible_3d(float(p_item["lon"]), float(p_item["lat"])):
                px_h, py_h = project_3d(float(p_item["lon"]), float(p_item["lat"]))
                cv2.circle(foc_g, (round(px_h * 0.5), round(py_h * 0.5)), max(22, round(min(hw_g, hh_g) * 0.14)), 255, -1)
        fm = cv2.GaussianBlur(foc_g.astype(np.float32) * (1.0 / 255.0), (0, 0), sigmaX=max(8.0, float(min(hw_g, hh_g)) * 0.036))
        if 0.02 < float(np.mean(fm)) < 0.92:
            yy_g, xx_g = np.mgrid[0:hh_g, 0:hw_g].astype(np.float32)
            globe_disk = np.clip((R_app * 0.49 - np.hypot(xx_g - e_sx * 0.5, yy_g - e_sy * 0.5)) / max(4.0, R_app * 0.03), 0.0, 1.0)
            eff_gdim = max(0.14, min(0.45, g_dim))
            gain_half = 1.0 - globe_disk * (1.0 - fm) * eff_gdim + globe_disk * fm * 0.07
            gain_full = cv2.resize(gain_half, (w, h), interpolation=cv2.INTER_LINEAR)
            c_arr = np.asarray(canvas, dtype=np.float32)
            c_arr[..., :3] = np.clip(c_arr[..., :3] * gain_full[..., None], 0.0, 255.0)
            canvas = Image.fromarray(c_arr.astype(np.uint8))
    vign_g = min(0.22, max(0.0, float(scene_cfg.get("vignette_strength", 0.14))))
    if vign_g > 1e-3:
        hw_v, hh_v = max(32, w // 2), max(32, h // 2)
        _, _, _, v_half = _half_grid_and_vignette(hw_v, hh_v, round(vign_g, 3))
        v_full = cv2.resize(v_half, (w, h), interpolation=cv2.INTER_LINEAR)[..., None]
        ca_v = np.asarray(canvas, dtype=np.float32)
        ca_v[..., :3] = np.clip(ca_v[..., :3] * v_full, 0.0, 255.0)
        canvas = Image.fromarray(ca_v.astype(np.uint8))
    if not bool(scene_cfg.get("no_global_scrim", False)):
        canvas.alpha_composite(_globe_readability_scrim(w, h))

    # Optional Space-Weather overlays (Sun glare, CME stream, Ionosphere, Magnetosphere, Auroral oval)
    sw = scene_cfg.get("space_weather")
    t_sw = min(t_shot, 0.44 if (occlude_box is not None and occlude_alpha > 0.25) else 0.78)
    if isinstance(sw, dict):
        sw_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        swd = ImageDraw.Draw(sw_layer, "RGBA")
        safe_l, safe_t, safe_r, safe_b = safe_rect(size)
        limb_top = e_sy - R_app
        sun_x = safe_l + w * 0.10
        sun_y = max(safe_t + h * 0.08, min(safe_t + h * 0.26, limb_top + h * 0.03))
        if sw.get("sun_glow") or sw.get("cme_range"):
            for rr, aa, col in ((w * 0.13, 38, (251, 146, 60)), (w * 0.085, 85, (251, 191, 36)), (w * 0.042, 235, (254, 240, 138))):
                swd.ellipse((sun_x - rr, sun_y - rr, sun_x + rr, sun_y + rr), fill=(col[0], col[1], col[2], aa))
        cme_rng = sw.get("cme_range")
        if isinstance(cme_rng, (list, tuple)) and len(cme_rng) >= 2:
            tgt_x = max(cx - min(R_app * 0.65, w * 0.34), safe_l + w * 0.18)
            tgt_y = max(safe_t + h * 0.28, min(cy, limb_top + min(R_app * 0.45, h * 0.18)))
            c_pts = _chaikin_smooth([
                (sun_x + 12, sun_y + 12),
                (sun_x + (tgt_x - sun_x) * 0.48 + w * 0.04, sun_y + (tgt_y - sun_y) * 0.34),
                (tgt_x, tgt_y),
            ], iterations=2)
            cu = smoothstep(t_sw / 0.55) if float(cme_rng[1]) > float(cme_rng[0]) else 1.0
            c_prog = float(cme_rng[0]) + (float(cme_rng[1]) - float(cme_rng[0])) * cu
            c_sub, c_head, _ = _sample_polyline_slice(c_pts, 0.0, c_prog)
            if len(c_sub) >= 2:
                swd.line(c_sub, fill=(249, 115, 22, 110), width=max(10, round(w * 0.020)), joint="curve")
                swd.line(c_sub, fill=(251, 191, 36, 225), width=max(4, round(w * 0.008)), joint="curve")
                for pk in range(2):
                    pu = ((t_sw * 1.15 + pk * 0.5) % 1.0) * c_prog
                    _, pxy, _ = _sample_polyline_slice(c_pts, 0.0, max(0.02, pu))
                    pr_p = max(4, round(w * 0.006))
                    swd.ellipse((pxy[0] - pr_p, pxy[1] - pr_p, pxy[0] + pr_p, pxy[1] + pr_p), fill=(255, 250, 220, 245))
                if float(cme_rng[1]) > float(cme_rng[0]):
                    swd.ellipse((c_head[0] - 10, c_head[1] - 10, c_head[0] + 10, c_head[1] + 10), fill=(255, 220, 120, 230))
        if sw.get("ionosphere"):
            ir = min(R_app * 1.042, h * 3.5)
            i_cy = (e_sy - R_app * 1.042) + ir if R_app > h * 1.5 else e_sy
            swd.ellipse((e_sx - ir, i_cy - ir, e_sx + ir, i_cy + ir), outline=(56, 189, 248, 175), width=max(3, round(w * 0.006)))
            if sw.get("hf_waves"):
                hf_ll = sw.get("hf_center")
                if isinstance(hf_ll, (list, tuple)) and len(hf_ll) >= 2 and visible_3d(float(hf_ll[0]), float(hf_ll[1])):
                    hx_b, hy_b = project_3d(float(hf_ll[0]), float(hf_ll[1]))
                else:
                    hx_b, hy_b = cx - w * 0.14, cy - h * 0.04
                for k in range(3):
                    pulse_u = (t_sw * 1.35 + k * 0.30) % 1.0
                    rx0 = hx_b + (k - 1) * w * 0.045
                    ry0 = hy_b - (k - 1) * h * 0.030
                    wr = w * (0.04 + 0.04 * pulse_u)
                    aa = round(210 * (1.0 - pulse_u))
                    swd.arc((rx0 - wr, ry0 - wr, rx0 + wr, ry0 + wr), start=190, end=330, fill=(239, 68, 68, aa), width=max(3, round(w * 0.004)))
        if sw.get("magnetosphere"):
            comp = 0.04 * math.sin(t_sw * math.tau * 1.0)
            m_base = min(R_app, h * 0.9)
            m_cx = cx if R_app > h * 1.2 else e_sx
            m_cy = cy - h * 0.06 if R_app > h * 1.2 else e_sy
            for k in range(3):
                mr_x = m_base * (1.14 - k * 0.07 - comp)
                mr_y = m_base * (1.06 + k * 0.08)
                swd.arc((m_cx - mr_x, m_cy - mr_y, m_cx + mr_x * 1.25, m_cy + mr_y), start=95, end=265, fill=(59, 130, 246, 195 - k * 35), width=max(3, round(w * 0.0045)))
                swd.arc((m_cx - mr_x * 0.85, m_cy - mr_y, m_cx + mr_x * 1.45, m_cy + mr_y), start=280, end=80, fill=(56, 189, 248, 150 - k * 30), width=max(2, round(w * 0.0035)))
        if sw.get("auroral_oval"):
            ring_u = 0.72 + 0.28 * math.sin(t_sw * math.tau * 1.2)
            au_chunks: list[list[tuple[float, float]]] = []
            cur_chunk: list[tuple[float, float]] = []
            for a_idx in range(73):
                alon = -180.0 + a_idx * 5.0
                alat = float(sw.get("auroral_lat", 66.5)) + 1.8 * math.sin(math.radians(alon * 2.0 + t_sw * 140.0))
                sx, sy, nzp = _sphere_proj_vec(alon, alat)
                if nzp > 0.05:
                    if cur_chunk and math.hypot(sx - cur_chunk[-1][0], sy - cur_chunk[-1][1]) > w * 0.42:
                        au_chunks.append(cur_chunk)
                        cur_chunk = []
                    cur_chunk.append((sx, sy))
                elif cur_chunk:
                    au_chunks.append(cur_chunk)
                    cur_chunk = []
            if cur_chunk:
                au_chunks.append(cur_chunk)
            for chunk in au_chunks:
                if len(chunk) >= 3:
                    swd.line(chunk, fill=(52, 211, 153, round(215 * ring_u)), width=max(5, round(w * 0.009)), joint="curve")
                    swd.line(chunk, fill=(167, 139, 250, round(155 * ring_u)), width=max(2, round(w * 0.004)), joint="curve")
        canvas.alpha_composite(sw_layer)

    me_layers_l1 = scene_cfg.get("mapeffect_layers")
    if (
        (not SINGLE_CANONICAL_MAP_LOCK or bool(scene_cfg.get("allow_map_style_lut", False)))
        and isinstance(me_layers_l1, dict)
        and (me_layers_l1.get("map_style") or me_layers_l1.get("map_morph"))
    ):
        from .mapeffect_engine import VisualHarmonyCoordinator
        canvas = VisualHarmonyCoordinator().apply_l1_style_and_morph(canvas, me_layers_l1, t_shot)

    _render_vector_map_overlays(
        canvas, size, project_3d, osm_polygons, scene_cfg, t_shot,
        visible_fn=visible_3d,
        out_pin_coords=out_pin_coords,
        occlude_box=occlude_box,
        occlude_alpha=occlude_alpha,
        is_globe=True,
    )
    if isinstance(scene_cfg.get("inset_map"), dict):
        _render_inset_map(
            canvas, size, scene_cfg["inset_map"], osm_polygons, t_shot,
            loaded_mosaics=loaded_mosaics, mosaic_metas=mosaic_metas,
        )
    return canvas
