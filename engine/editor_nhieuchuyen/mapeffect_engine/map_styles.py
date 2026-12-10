"""11 Native Map Color Styles / LUTs + Smooth Mid-Shot Morph (VEBAY V23.5.2 mapeffect_engine)."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

import cv2
import numpy as np
from PIL import Image

from ..tokens import clamp01, smoothstep

MAP_STYLE_CATALOG: dict[str, dict[str, Any]] = {
    "tuoi_sang": {
        "label": "Tươi sáng",
        "category": "satellite_grade",
        "sat": 1.12,
        "con": 1.08,
        "bri": 1.16,
        "tint_rgb": (1.01, 1.02, 0.99),
        "lift_rgb": (4.0, 5.0, 3.0),
    },
    "ruc_ro": {
        "label": "Rực rỡ",
        "category": "satellite_grade",
        "sat": 1.32,
        "con": 1.16,
        "bri": 1.12,
        "tint_rgb": (1.03, 1.02, 1.04),
        "lift_rgb": (0.0, 2.0, 4.0),
    },
    "trang_toi_gian": {
        "label": "Trắng tối giản",
        "category": "editorial_map",
        "sat": 0.22,
        "con": 0.92,
        "bri": 1.24,
        "tint_rgb": (0.98, 1.00, 1.03),
        "lift_rgb": (42.0, 46.0, 52.0),
    },
    "toi": {
        "label": "Tối",
        "category": "tactical_dark",
        "sat": 0.56,
        "con": 1.18,
        "bri": 0.68,
        "tint_rgb": (0.86, 0.94, 1.12),
        "lift_rgb": (4.0, 8.0, 18.0),
    },
    "xam_xanh": {
        "label": "Xám xanh",
        "category": "tactical_dark",
        "sat": 0.36,
        "con": 1.12,
        "bri": 0.94,
        "tint_rgb": (0.88, 1.02, 1.14),
        "lift_rgb": (8.0, 16.0, 24.0),
    },
    "ban_do_co": {
        "label": "Bản đồ cổ",
        "category": "vintage_cartography",
        "sat": 0.45,
        "con": 1.08,
        "bri": 1.04,
        "sepia": 0.72,
        "tint_rgb": (1.08, 1.00, 0.84),
        "lift_rgb": (18.0, 12.0, 2.0),
    },
    "bds_net_trang": {
        "label": "BĐS nét trắng",
        "category": "real_estate",
        "sat": 0.82,
        "con": 1.14,
        "bri": 0.92,
        "tint_rgb": (0.96, 1.02, 1.00),
        "edge_color": (255, 255, 255),
        "edge_strength": 0.68,
    },
    "bds_song_xanh": {
        "label": "BĐS sông xanh",
        "category": "real_estate",
        "sat": 1.06,
        "con": 1.10,
        "bri": 1.06,
        "tint_rgb": (0.96, 1.02, 1.06),
        "water_boost": (0.0, 28.0, 56.0),
        "edge_color": (56, 189, 248),
        "edge_strength": 0.38,
    },
    "bds_net_vang": {
        "label": "BĐS nét vàng",
        "category": "real_estate",
        "sat": 0.82,
        "con": 1.16,
        "bri": 0.96,
        "tint_rgb": (1.02, 0.99, 0.93),
        "edge_color": (250, 204, 21),
        "edge_strength": 0.44,
    },
    "bds_nen_den_chu_vang": {
        "label": "BĐS nền đen chữ vàng",
        "category": "real_estate",
        "sat": 0.30,
        "con": 1.24,
        "bri": 0.62,
        "tint_rgb": (1.05, 0.96, 0.80),
        "lift_rgb": (4.0, 4.0, 2.0),
        "edge_color": (251, 191, 36),
        "edge_strength": 0.40,
    },
    "ban_do_song": {
        "label": "Bản đồ sông",
        "category": "hydrography",
        "sat": 0.52,
        "con": 1.12,
        "bri": 0.94,
        "tint_rgb": (0.86, 0.98, 1.12),
        "water_boost": (-12.0, 38.0, 74.0),
        "edge_color": (125, 211, 252),
        "edge_strength": 0.42,
    },
}


def _fold_ascii(text: str) -> str:
    norm = unicodedata.normalize("NFD", str(text or ""))
    no_marks = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    no_marks = no_marks.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-z0-9]+", "_", no_marks.casefold()).strip("_")


_STYLE_ALIASES: dict[str, str] = {
    "tuoi_sang": "tuoi_sang",
    "bright": "tuoi_sang",
    "vibrant": "ruc_ro",
    "ruc_ro": "ruc_ro",
    "trang_toi_gian": "trang_toi_gian",
    "white_minimal": "trang_toi_gian",
    "minimal_light": "trang_toi_gian",
    "toi": "toi",
    "dark": "toi",
    "xam_xanh": "xam_xanh",
    "slate_blue": "xam_xanh",
    "ban_do_co": "ban_do_co",
    "vintage": "ban_do_co",
    "old_map": "ban_do_co",
    "bds_net_trang": "bds_net_trang",
    "bds_song_xanh": "bds_song_xanh",
    "bds_net_vang": "bds_net_vang",
    "bds_nen_den_chu_vang": "bds_nen_den_chu_vang",
    "ban_do_song": "ban_do_song",
    "river_map": "ban_do_song",
}


def resolve_map_style_id(style_name: str, *, default: str = "tuoi_sang") -> str:
    """Resolve exact or accent-insensitive Vietnamese/English map style ID."""
    folded = _fold_ascii(style_name)
    if folded in MAP_STYLE_CATALOG:
        return folded
    if folded in _STYLE_ALIASES:
        return _STYLE_ALIASES[folded]
    return default


def apply_map_style_np(rgb_u8: np.ndarray, style_id: str, *, intensity: float = 1.0) -> np.ndarray:
    """Apply one of the 11 VEBAY V23.5.2 map color styles / edge reliefs cleanly onto uint8 RGB array."""
    sid = resolve_map_style_id(style_id)
    spec = MAP_STYLE_CATALOG[sid]
    amt = clamp01(intensity)
    if amt <= 1e-4:
        return rgb_u8.copy()

    src = np.asarray(rgb_u8[..., :3], dtype=np.float32)
    luma = 0.299 * src[..., 0] + 0.587 * src[..., 1] + 0.114 * src[..., 2]
    sat = float(spec.get("sat", 1.0))
    con = float(spec.get("con", 1.0))
    bri = float(spec.get("bri", 1.0))

    # Saturation adjustment around luminance
    gray3 = luma[..., None]
    out = gray3 + (src - gray3) * sat

    # Optional vintage sepia mix
    sepia = float(spec.get("sepia", 0.0))
    if sepia > 1e-3:
        sr = np.clip(0.393 * src[..., 0] + 0.769 * src[..., 1] + 0.189 * src[..., 2], 0.0, 255.0)
        sg = np.clip(0.349 * src[..., 0] + 0.686 * src[..., 1] + 0.168 * src[..., 2], 0.0, 255.0)
        sb = np.clip(0.272 * src[..., 0] + 0.534 * src[..., 1] + 0.131 * src[..., 2], 0.0, 255.0)
        sep_arr = np.stack([sr, sg, sb], axis=-1)
        out = out * (1.0 - sepia) + sep_arr * sepia

    # Contrast & brightness
    mean_luma = float(np.mean(luma))
    out = bri * (con * out + (1.0 - con) * mean_luma)

    tint = spec.get("tint_rgb")
    if isinstance(tint, (tuple, list)) and len(tint) >= 3:
        out *= np.array([float(tint[0]), float(tint[1]), float(tint[2])], dtype=np.float32)[None, None, :]

    lift = spec.get("lift_rgb")
    if isinstance(lift, (tuple, list)) and len(lift) >= 3:
        out += np.array([float(lift[0]), float(lift[1]), float(lift[2])], dtype=np.float32)[None, None, :]

    # Water / river highlight extraction
    w_boost = spec.get("water_boost")
    if isinstance(w_boost, (tuple, list)) and len(w_boost) >= 3:
        b_dom = np.clip(((src[..., 2] - src[..., 0]) - 6.0) / 28.0, 0.0, 1.0)
        g_dom = np.clip(((src[..., 2] - src[..., 1] * 0.88) + 8.0) / 24.0, 0.0, 1.0)
        water_m = (b_dom * g_dom * np.clip((190.0 - luma) / 70.0, 0.0, 1.0))[..., None]
        out += water_m * np.array([float(w_boost[0]), float(w_boost[1]), float(w_boost[2])], dtype=np.float32)[None, None, :]

    # Edge contour glow (parcel / road / coastline highlights for bds_* and river presets)
    e_str = float(spec.get("edge_strength", 0.0))
    if e_str > 1e-3:
        edge_col = np.array(spec.get("edge_color") or (255, 255, 255), dtype=np.float32)[None, None, :]
        l_u8 = np.clip(luma, 0.0, 255.0).astype(np.float32)
        gx = cv2.Sobel(l_u8, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(l_u8, cv2.CV_32F, 0, 1, ksize=3)
        grad = np.hypot(gx, gy) * 0.25
        edge_mask = np.clip((grad - 24.0) / 86.0, 0.0, 1.0)[..., None] * e_str
        out = out * (1.0 - edge_mask) + edge_col * edge_mask

    if amt < 0.999:
        out = src * (1.0 - amt) + out * amt
    return np.clip(out + 0.5, 0.0, 255.0).astype(np.uint8)


def apply_map_style(image: Image.Image, style_id: str, *, intensity: float = 1.0) -> Image.Image:
    """Apply named LUT style preserving input RGB/RGBA image mode."""
    mode = image.mode
    if mode == "RGBA":
        arr = np.asarray(image, dtype=np.uint8)
        styled = apply_map_style_np(arr[..., :3], style_id, intensity=intensity)
        out = np.dstack([styled, arr[..., 3]])
        return Image.fromarray(out)
    rgb = image if mode == "RGB" else image.convert("RGB")
    styled = apply_map_style_np(np.asarray(rgb, dtype=np.uint8), style_id, intensity=intensity)
    out_im = Image.fromarray(styled)
    return out_im if mode == "RGB" else out_im.convert(mode)


def morph_map_styles(
    frame_a: Image.Image,
    frame_b: Image.Image | None,
    t_shot: float,
    *,
    morph_start: float = 0.25,
    morph_duration: float = 0.20,
    style_a: str | None = None,
    style_b: str | None = None,
) -> Image.Image:
    """Smoothly cross-dissolve mid-shot between two map styles / layers (Satellite <-> Street <-> Detail / 2D <-> 3D <-> Globe)."""
    base_a = apply_map_style(frame_a, style_a) if style_a else frame_a
    if frame_b is not None:
        base_b = apply_map_style(frame_b, style_b) if style_b else frame_b
    elif style_b:
        base_b = apply_map_style(frame_a, style_b)
    else:
        return base_a

    if base_b.size != base_a.size:
        base_b = base_b.resize(base_a.size, Image.Resampling.LANCZOS)
    if base_b.mode != base_a.mode:
        base_b = base_b.convert(base_a.mode)

    u = smoothstep((clamp01(t_shot) - float(morph_start)) / max(0.04, float(morph_duration)))
    if u <= 1e-4:
        return base_a
    if u >= 0.9999:
        return base_b
    return Image.blend(base_a, base_b, u)
