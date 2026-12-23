"""18 Geo-Locked 3D Ground-Projected Pins, Reticles, Radar Coverages & Badges (VEBAY V23.5.2)."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw

from ..map_tiles_and_osm import _load_blocky_sprite_sheet, _paste_blocky_sprite
from ..tokens import ROOT, get_font, normalize_render_glyphs, resolve_color, safe_rect, smoothstep
from .moving_objects_3d import clamp_asset_size_ratio
from .svg_rasterizer import rasterize_mapeffect_svg

_MAPEFFECT_PINS_SVG_DIR = ROOT / "assets" / "mapeffect" / "icons" / "pins_svg"
_MAPEFFECT_TIEN_ICH_DIR = ROOT / "assets" / "mapeffect" / "icons" / "tien_ich"
_MAPEFFECT_NET_DIR = ROOT / "assets" / "mapeffect" / "icons" / "net_fx3d"
_MAPEFFECT_SPRITES_DIR = ROOT / "assets" / "mapeffect" / "sprites"


def _tight_alpha_crop(im: Image.Image, pad_frac: float = 0.06) -> Image.Image:
    """Symmetrically tight-crop non-zero alpha region while keeping object grounded cleanly."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba)
    ys, xs = np.nonzero(arr[..., 3] > 12)
    if len(xs) < 8 or len(ys) < 8:
        return rgba
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    side = max(x1 - x0, y1 - y0)
    pad = max(2, round(side * pad_frac))
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    half = side * 0.5 + pad
    box_l = max(0, round(cx - half))
    box_t = max(0, round(cy - half))
    box_r = min(rgba.width, round(cx + half))
    box_b = min(rgba.height, round(cy + half))
    cropped = rgba.crop((box_l, box_t, box_r, box_b))
    sq_side = max(cropped.width, cropped.height, 8)
    sq = Image.new("RGBA", (sq_side, sq_side), (0, 0, 0, 0))
    sq.paste(cropped, ((sq_side - cropped.width) // 2, (sq_side - cropped.height) // 2))
    return sq


def _pick_cloned_pin_svg(preset: str, label: str, variant: str = "") -> Path | None:
    """Resolve preset + semantic keyword to genuine cloned MapEffect SVG under assets/mapeffect/icons/."""
    txt = f"{label} {variant}".casefold()
    is_airport = any(k in txt for k in ("sân bay", "san bay", "airport", "gia lâm", "gia lam", "long thành", "nội bài", "tiêm kích", "hàng không"))
    is_bridge = any(k in txt for k in ("cầu", "cau", "bridge", "eo biển"))
    is_hosp = any(k in txt for k in ("bệnh viện", "y tế", "cứu hộ", "trạm"))
    is_school = any(k in txt for k in ("trường", "học", "đại học"))
    is_bank = any(k in txt for k in ("ngân hàng", "vốn", "tỷ", "kinh tế", "quốc tế"))
    is_market = any(k in txt for k in ("chợ", "siêu thị", "thương mại", "triển lãm", "cảng"))

    if preset in {"callout_vang", "ghim_giot_nuoc", "nen_den_vien_vang", "huy_hieu_luc_giac"}:
        dom = (
            "san_bay" if is_airport else
            "cau" if is_bridge else
            "benh_vien" if is_hosp else
            "truong_hoc" if is_school else
            "ngan_hang" if is_bank else
            "cho_sieu_thi" if is_market else
            "vi_tri"
        )
        for cand_dom in (dom, "vi_tri", "nha_du_an", "benh_vien"):
            p = _MAPEFFECT_PINS_SVG_DIR / f"{preset}_{cand_dom}.svg"
            if p.is_file():
                return p
        hits = sorted(_MAPEFFECT_PINS_SVG_DIR.glob(f"{preset}_*.svg"))
        return hits[0] if hits else None

    if preset == "tam_ngam":
        v_map = {"radar": "tg-radar.svg", "khau_do": "tg-aperture.svg", "co_khi": "tg-mech.svg", "laser_cross": "tg-slices.svg", "orbital_lock": "tg-orbit.svg"}
        p = _MAPEFFECT_TIEN_ICH_DIR / v_map.get(variant, "tg-orbit.svg")
        return p if p.is_file() else None

    if preset == "icon_net_ve":
        var_slug = str(variant or "").strip().lower()
        for ext in (".webp", ".png", ".svg"):
            if var_slug.endswith(ext):
                var_slug = var_slug[: -len(ext)]
                break
        if var_slug:
            pv = _MAPEFFECT_NET_DIR / f"{var_slug}.svg"
            if pv.is_file():
                return pv
        dom = (
            "net-ghim-ban-do.svg" if is_airport else
            "net-hop-dong.svg" if is_bank else
            "net-ban-giao.svg" if is_market else
            "net-chung-cu.svg"
        )
        p = _MAPEFFECT_NET_DIR / dom
        return p if p.is_file() else next(iter(sorted(_MAPEFFECT_NET_DIR.glob("net-*.svg"))), None)

    pref_map = {
        "ghim_bang_ten": "bt",
        "ghim_loe_vang": "loe",
        "ghim_neon": "neon",
        "ghim_vang_kim_loai": "kl",
        "ghim_hologram": "hol",
        "ghim_bach_kim": "bk",
    }
    if preset in pref_map:
        pf = pref_map[preset]
        dom = (
            "san-bay" if is_airport else
            "cau" if is_bridge else
            "benh-vien" if is_hosp else
            "truong-hoc" if is_school else
            "ngan-hang" if is_bank else
            "cho" if is_market else
            "vi-tri-du-an"
        )
        for cand_dom in (dom, "vi-tri-du-an", "benh-vien", "cau"):
            p = _MAPEFFECT_TIEN_ICH_DIR / f"{pf}-{cand_dom}.svg"
            if p.is_file():
                return p
        hits = sorted(_MAPEFFECT_TIEN_ICH_DIR.glob(f"{pf}-*.svg"))
        return hits[0] if hits else None

    if preset == "icon_dong":
        p = _MAPEFFECT_TIEN_ICH_DIR / ("san-bay.svg" if is_airport else "diem-danh-dau.svg")
        return p if p.is_file() else None

    return None


def _pick_building_4view_sheet(label: str, variant: str) -> Image.Image | None:
    """Resolve 3D building marker sprite sheet preferring real cloned MapEffect GLB Blender renders."""
    txt = f"{label} {variant}".casefold()
    if any(k in txt for k in ("sân bay", "san bay", "gia lâm", "long thành", "nhà ga", "airport", "terminal")):
        fname = "nha-ga-san-bay_4view.png"
    elif any(k in txt for k in ("triển lãm", "quốc hội", "uỷ ban", "trụ sở", "bộ ", "chính phủ", "ngoại giao")):
        fname = "tru-so-uy-ban_4view.png"
    elif any(k in txt for k in ("quân sự", "quốc phòng", "căn cứ", "tên lửa", "ra đa")):
        fname = "vebay_infra_military_base_4view.png"
    elif any(k in txt for k in ("cầu", "cau", "bridge")):
        fname = "cau-day-vang_4view.png"
    elif any(k in txt for k in ("metro", "đường sắt", "ga tàu", "depot")):
        fname = "ga-metro-tren-cao_4view.png"
    elif any(k in txt for k in ("công nghiệp", "nhà máy", "xưởng")):
        fname = "khu-cong-nghiep_4view.png"
    elif any(k in txt for k in ("chung cư", "căn hộ", "apartment")):
        fname = "thap-can-ho-hien-dai_4view.png"
    elif any(k in txt for k in ("tháp", "tòa nhà", "cao ốc")):
        fname = "thap-van-phong-sieu-cao_4view.png"
    else:
        fname = "toa-nha-van-phong_4view.png"

    cand = _MAPEFFECT_SPRITES_DIR / fname
    if cand.is_file():
        return Image.open(cand).convert("RGBA")
    return _load_blocky_sprite_sheet(fname) or _load_blocky_sprite_sheet("vebay_infra_apartment_tower_4view.png")

PIN_PRESET_CATALOG: dict[str, dict[str, str]] = {
    # 7 Animated Premium Pins
    "icon_dong": {"group": "animated_pin", "label": "Icon động"},
    "ghim_bang_ten": {"group": "animated_pin", "label": "Ghim bảng tên"},
    "ghim_loe_vang": {"group": "animated_pin", "label": "Ghim loé vàng"},
    "ghim_neon": {"group": "animated_pin", "label": "Ghim neon"},
    "ghim_vang_kim_loai": {"group": "animated_pin", "label": "Ghim vàng kim loại"},
    "ghim_hologram": {"group": "animated_pin", "label": "Ghim hologram"},
    "ghim_bach_kim": {"group": "animated_pin", "label": "Ghim bạch kim"},
    # 4 Tactical / Map Utilities
    "tam_ngam": {"group": "tactical_util", "label": "Tâm ngắm (5 kiểu)"},
    "radar_coverage": {"group": "tactical_util", "label": "Vùng phủ Radar (4 kiểu)"},
    "marker_toa_nha_3d": {"group": "tactical_util", "label": "Marker tòa nhà 3D"},
    "icon_net_ve": {"group": "tactical_util", "label": "Icon nét vẽ"},
    # 7 Badges & Cards
    "huy_hieu_co_ten": {"group": "badge", "label": "Huy hiệu có tên"},
    "giot_nuoc_sang": {"group": "badge", "label": "Giọt nước sáng (4 tông)"},
    "ghim_o_kinh": {"group": "badge", "label": "Ghim ô kính (4 tông)"},
    "callout_vang": {"group": "badge", "label": "Callout vàng"},
    "ghim_giot_nuoc": {"group": "badge", "label": "Ghim giọt nước"},
    "nen_den_vien_vang": {"group": "badge", "label": "Nền đen viền vàng"},
    "huy_hieu_luc_giac": {"group": "badge", "label": "Huy hiệu lục giác"},
}

TAM_NGAM_VARIANTS: tuple[str, ...] = ("radar", "khau_do", "co_khi", "laser_cross", "orbital_lock")
RADAR_COVERAGE_STYLES: tuple[str, ...] = ("sweep_classic", "concentric_pulse", "sector_cone", "dome_grid")
GLASS_AND_DROP_TONES: dict[str, tuple[int, int, int]] = {
    "cyan": (56, 189, 248),
    "gold": (250, 204, 21),
    "red": (239, 68, 68),
    "emerald": (34, 197, 94),
}


def _ground_ellipse_points(
    lon: float,
    lat: float,
    radius_km: float,
    project_fn: Callable[[float, float], tuple[float, float]],
    *,
    visible_fn: Callable[[float, float], bool] | None = None,
    steps: int = 36,
) -> list[tuple[float, float]]:
    r_km = max(1.5, float(radius_km))
    d_lat = r_km / 111.32
    d_lon = r_km / max(18.0, 111.32 * math.cos(math.radians(max(-80.0, min(80.0, lat)))))
    pts: list[tuple[float, float]] = []
    for i in range(steps):
        ang = i * (math.tau / steps)
        glon, glat = lon + d_lon * math.cos(ang), lat + d_lat * math.sin(ang)
        if visible_fn is not None and not visible_fn(glon, glat):
            continue
        pts.append(project_fn(glon, glat))
    return pts


def _fit_badge(
    draw: ImageDraw.ImageDraw,
    layer: Image.Image,
    sx: float,
    sy: float,
    label: str,
    *,
    w: int,
    h: int,
    bg: tuple[int, int, int, int],
    fg: tuple[int, int, int, int],
    bd: tuple[int, int, int, int],
    radius: int = 8,
    offset_y: float = -34.0,
    leader: bool = True,
    pointer_tail: bool = False,
    border_w: int = 2,
    glint_u: float | None = None,
    top_bound: float | None = None,
    occlude_box: tuple[int, int, int, int] | None = None,
    placed_boxes: list[tuple[int, int, int, int]] | None = None,
    cur_zoom: float = 11.0,
    min_sep_y_px: int | None = None,
    hide_if_collides: bool = False,
) -> tuple[int, int, int, int] | None:
    safe_l, safe_t, safe_r, safe_b = safe_rect((w, h))
    eff_top = max(float(safe_t + 4), float(top_bound)) if (top_bound is not None and top_bound > 0) else float(safe_t + 4)
    clean = normalize_render_glyphs(label).strip()
    if not clean:
        return (round(sx), round(sy), round(sx), round(sy))
    pad_x = max(7, round(w * 0.013))
    pad_y = max(4, round(h * 0.005))
    max_right = safe_r - 4
    if occlude_box is not None and sx < float(occlude_box[0]) and (int(occlude_box[0]) - safe_l) >= 110:
        max_right = min(safe_r - 4, int(occlude_box[0]) - 8)
    lbl_cap_px = round(w * (0.34 if float(cur_zoom) >= 12.5 else 0.32))
    max_bw = min(lbl_cap_px, max(84, max_right - (safe_l + 4)))
    f_sz = max(11, round(w * 0.0195))
    fnt = get_font(f_sz, "extrabold")
    tb = draw.textbbox((0, 0), clean, font=fnt)
    while ((tb[2] - tb[0]) + pad_x * 2) > max_bw and f_sz > 9:
        f_sz -= 1
        fnt = get_font(f_sz, "extrabold")
        tb = draw.textbbox((0, 0), clean, font=fnt)
    bw = min(max_bw, (tb[2] - tb[0]) + pad_x * 2)
    bh = (tb[3] - tb[1]) + pad_y * 2
    bx = max(safe_l + 4, min(max_right - bw, round(sx - bw * 0.5)))
    by = max(round(eff_top), min(safe_b - bh - 4, round(sy + offset_y - bh * 0.5)))
    if by + bh > sy - 4 and by < sy + 10:
        by = max(round(eff_top), round(sy - bh - 18))

    if placed_boxes:
        sep_req = max(14, int(min_sep_y_px)) if min_sep_y_px is not None else 14
        def _ov_sep(y_cand: int, req_gap_y: int) -> bool:
            cand = (bx, y_cand, bx + bw, y_cand + bh)
            for ob in placed_boxes:
                horiz_near = not (cand[2] + 14 <= ob[0] or ob[2] + 14 <= cand[0])
                vert_too_close = not (cand[3] + req_gap_y <= ob[1] or ob[3] + req_gap_y <= cand[1])
                if req_gap_y > 24 and vert_too_close:
                    return True
                if horiz_near and vert_too_close:
                    return True
            return False

        if _ov_sep(by, sep_req):
            placed_ok = False
            steps_y = (
                sep_req + bh // 2, -(sep_req + bh // 2),
                sep_req + bh, -(sep_req + bh),
                bh + 18, -(bh + 18),
                2 * (bh + 18), -2 * (bh + 18),
                3 * (bh + 18), -3 * (bh + 18),
            )
            for req_gap in (sep_req, 14):
                for step_y in steps_y:
                    yc = max(round(eff_top), min(safe_b - bh - 4, by + step_y))
                    if not _ov_sep(yc, req_gap):
                        by = yc
                        placed_ok = True
                        break
                if placed_ok:
                    break
            if not placed_ok and hide_if_collides:
                return None
        placed_boxes.append((bx, by, bx + bw, by + bh))

    if leader and by + bh < sy - 4:
        draw.line([(sx, sy), (bx + bw * 0.5, by + bh)], fill=(bd[0], bd[1], bd[2], min(225, fg[3])), width=2)
    elif leader and by > sy + 4:
        draw.line([(sx, sy), (bx + bw * 0.5, by)], fill=(bd[0], bd[1], bd[2], min(225, fg[3])), width=2)
    draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=radius, fill=bg, outline=bd, width=border_w)
    if pointer_tail and by + bh < sy:
        mx = bx + bw * 0.5
        draw.polygon([(mx - 7, by + bh - 1), (mx + 7, by + bh - 1), (sx, min(sy - 4, by + bh + 11))], fill=bg)
    if glint_u is not None:
        gx = bx + bw * glint_u
        draw.line([(gx - 6, by + 2), (gx + 6, by + bh - 2)], fill=(255, 255, 255, round(fg[3] * 0.55)), width=2)
    draw.text((bx + (bw - (tb[2] - tb[0])) * 0.5 - tb[0], by + (bh - (tb[3] - tb[1])) * 0.5 - tb[1]), clean, font=fnt, fill=fg)
    return (bx, by, bx + bw, by + bh)


def render_radar_coverage_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    radars_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    cur_zoom: float = 11.0,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Render L3 geo-locked radar_coverage zones (4 styles) projected to true ground perspective."""
    if not radars_cfg:
        return
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    def _fit_ring_min_px(pts_in: list[tuple[float, float]], c_x: float, c_y: float, sc_k: float) -> list[tuple[float, float]]:
        if sc_k <= 1.001:
            return pts_in
        return [(c_x + (px - c_x) * sc_k, c_y + (py - c_y) * sc_k) for px, py in pts_in]

    for idx, rc in enumerate(radars_cfg):
        if not isinstance(rc, dict) or "lon" not in rc or "lat" not in rc:
            continue
        lon, lat = float(rc["lon"]), float(rc["lat"])
        if visible_fn is not None and not visible_fn(lon, lat):
            continue
        alpha_u = smoothstep((t_shot - float(rc.get("delay", 0.05))) / 0.20)
        if alpha_u <= 0.02:
            continue
        style = str(rc.get("variant") or rc.get("style") or "sweep_classic").strip().lower()
        if style not in RADAR_COVERAGE_STYLES:
            style = "sweep_classic"
        r_km = float(rc.get("radius_km", 180.0))
        col = resolve_color(rc.get("color"), (56, 189, 248))
        cx, cy = project_fn(lon, lat)

        outer = _ground_ellipse_points(lon, lat, r_km, project_fn, visible_fn=visible_fn, steps=40)
        if len(outer) < 6:
            continue
        cur_rx = max((abs(px - cx) for px, _ in outer), default=1.0)
        min_px = w * float(rc.get("min_radius_ratio", 0.058))
        sc_rad = (min_px / max(1.0, cur_rx)) if cur_rx < min_px else 1.0
        outer = _fit_ring_min_px(outer, cx, cy, sc_rad)
        drw.polygon(outer, fill=(col[0], col[1], col[2], round(36 * alpha_u)), outline=(col[0], col[1], col[2], round(210 * alpha_u)), width=2)

        if style == "concentric_pulse":
            for mult in (0.35, 0.68):
                ring = _fit_ring_min_px(_ground_ellipse_points(lon, lat, r_km * mult, project_fn, visible_fn=visible_fn, steps=32), cx, cy, sc_rad)
                if len(ring) >= 6:
                    drw.polygon(ring, outline=(col[0], col[1], col[2], round(140 * alpha_u)), width=1)
            pulse_f = 0.2 + 0.8 * ((t_shot * 1.1 + idx * 0.25) % 1.0)
            p_ring = _fit_ring_min_px(_ground_ellipse_points(lon, lat, r_km * pulse_f, project_fn, visible_fn=visible_fn, steps=32), cx, cy, sc_rad)
            if len(p_ring) >= 6:
                drw.line(p_ring + [p_ring[0]], fill=(255, 255, 255, round(190 * (1.0 - pulse_f) * alpha_u)), width=2)
        elif style == "dome_grid":
            for mult in (0.45, 0.78):
                ring = _fit_ring_min_px(_ground_ellipse_points(lon, lat, r_km * mult, project_fn, visible_fn=visible_fn, steps=28), cx, cy, sc_rad)
                if len(ring) >= 6:
                    drw.line(ring + [ring[0]], fill=(col[0], col[1], col[2], round(120 * alpha_u)), width=1)
            for spoke_i in range(0, len(outer), max(1, len(outer) // 8)):
                drw.line([(cx, cy), outer[spoke_i]], fill=(col[0], col[1], col[2], round(95 * alpha_u)), width=1)
        else:
            # sweep_classic or sector_cone: rotating illuminated radar wedge on ground plane
            n_o = len(outer)
            if style == "sector_cone":
                start_i = round((float(rc.get("azimuth_deg", 35.0)) % 360.0) / 360.0 * n_o)
            else:
                start_i = round(((t_shot * 0.95 + idx * 0.2) % 1.0) * n_o)
            wedge_span = max(3, n_o // 6)
            wedge = [(cx, cy)] + [outer[(start_i + k) % n_o] for k in range(wedge_span + 1)]
            drw.polygon(wedge, fill=(col[0], col[1], col[2], round(82 * alpha_u)))
            drw.line([(cx, cy), wedge[-1]], fill=(255, 255, 255, round(225 * alpha_u)), width=2)

    canvas.alpha_composite(layer)


def render_pins_and_markers_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    pins_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    cur_zoom: float = 11.0,
    pitch_deg: float = 35.0,
    visible_fn: Callable[[float, float], bool] | None = None,
    pin_top_min_y: int = 0,
    occlude_box: tuple[int, int, int, int] | None = None,
    occupied_boxes: list[tuple[int, int, int, int]] | None = None,
    suppress_duplicate_primary_labels: bool = False,
) -> None:
    """Render all 18 geo-locked 3D ground-projected pin, reticle & badge presets in Layer L5."""
    if not pins_cfg:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    top_bound = max(float(safe_t + 6), float(pin_top_min_y) + 6.0 if pin_top_min_y > 0 else float(safe_t + 6))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")
    ground_flat = max(0.32, math.cos(math.radians(max(0.0, min(68.0, float(pitch_deg))))))
    placed_badges: list[tuple[int, int, int, int]] = [
        tuple(int(v) for v in b[:4])  # type: ignore[misc]
        for b in (occupied_boxes or [])
        if isinstance(b, (list, tuple)) and len(b) >= 4
    ]
    req_sep_max = max((float(p.get("sep_y_ratio") or 0.0) for p in pins_cfg if isinstance(p, dict)), default=0.0)
    min_sep_y = round(h * max(0.18, req_sep_max)) if len(pins_cfg) <= 3 else 14
    shown_primary_labels = 0
    allow_pair_labels = len(pins_cfg) >= 2 and any(
        isinstance(p, dict) and float(p.get("sep_y_ratio") or 0.0) > 0.0
        for p in pins_cfg
    )
    max_pin_labels = 0 if suppress_duplicate_primary_labels else (2 if allow_pair_labels else 1)

    def _badge(bx_s: float, by_s: float, b_lbl: str, **kw: Any) -> tuple[int, int, int, int] | None:
        kw.setdefault("w", w)
        kw.setdefault("h", h)
        kw.setdefault("top_bound", top_bound)
        kw.setdefault("occlude_box", occlude_box)
        kw.setdefault("placed_boxes", placed_badges)
        kw.setdefault("cur_zoom", cur_zoom)
        kw.setdefault("min_sep_y_px", min_sep_y)
        kw.setdefault("hide_if_collides", bool(occupied_boxes))
        return _fit_badge(drw, layer, bx_s, by_s, b_lbl, **kw)

    for idx, p in enumerate(pins_cfg):
        if not isinstance(p, dict) or "lon" not in p or "lat" not in p:
            continue
        lon, lat = float(p["lon"]), float(p["lat"])
        if visible_fn is not None and not visible_fn(lon, lat):
            continue
        sx, sy = project_fn(lon, lat)
        if not (-160.0 <= sx <= w + 160.0 and -160.0 <= sy <= h + 160.0):
            continue
        preset = str(p.get("preset") or p.get("style") or "ghim_bang_ten").strip().lower()
        alpha_u = smoothstep((t_shot - float(p.get("delay", 0.04))) / 0.16)
        if alpha_u <= 0.02:
            continue
        tone = str(p.get("tone") or "cyan").strip().lower()
        col = resolve_color(p.get("color"), GLASS_AND_DROP_TONES.get(tone, (56, 189, 248)))
        label = str(p.get("label") or "").strip()
        if label:
            if shown_primary_labels >= max_pin_labels:
                label = ""
            else:
                shown_primary_labels += 1
        a_byte = round(245 * alpha_u)
        req_icon_r = p.get("asset_size_ratio") if p.get("asset_size_ratio") is not None else p.get("size_ratio")
        icon_ratio = clamp_asset_size_ratio("pin_icon", float(req_icon_r) if req_icon_r is not None else None, cur_zoom)
        icon_px = max(28, round(w * icon_ratio))
        base_r = max(11.0, icon_px * 0.44)

        if preset == "radar_coverage":
            render_radar_coverage_layer(canvas, size, [p], project_fn, t_shot, cur_zoom=cur_zoom, visible_fn=visible_fn)
            continue

        cloned_pin_svg = _pick_cloned_pin_svg(preset, label, str(p.get("variant") or ""))
        if cloned_pin_svg is not None:
            svg_prog = smoothstep(t_shot / 0.42) if preset == "icon_net_ve" else 1.0
            pin_px = max(28, icon_px)
            if preset == "tam_ngam":
                pin_px = max(round(w * 0.095), icon_px)
            pin_im = rasterize_mapeffect_svg(cloned_pin_svg, pin_px, draw_progress=svg_prog)
            if preset == "tam_ngam":
                rot_deg = (t_shot * 36.0 + idx * 25.0) % 360.0
                pin_im = pin_im.rotate(-rot_deg, resample=Image.Resampling.BICUBIC, expand=False)
                # Ensure reticle stays razor-sharp against dark marine backdrops
                rr_t = max(22.0, pin_px * 0.44)
                for ang_a in range(3):
                    a0 = (rot_deg + ang_a * 120.0) % 360.0
                    drw.arc((sx - rr_t, sy - rr_t, sx + rr_t, sy + rr_t), a0, a0 + 68.0, fill=(56, 189, 248, round(235 * alpha_u)), width=3)
                for dx_l0, dy_l0, dx_l1, dy_l1 in (
                    (rr_t * 0.42, 0, rr_t * 1.18, 0),
                    (-rr_t * 0.42, 0, -rr_t * 1.18, 0),
                    (0, rr_t * 0.42, 0, rr_t * 1.18),
                    (0, -rr_t * 0.42, 0, -rr_t * 1.18),
                ):
                    drw.line([(sx + dx_l0, sy + dy_l0), (sx + dx_l1, sy + dy_l1)], fill=(250, 204, 21, round(240 * alpha_u)), width=3)
                drw.ellipse((sx - 4, sy - 4, sx + 4, sy + 4), fill=(239, 68, 68, round(245 * alpha_u)), outline=(255, 255, 255, round(240 * alpha_u)), width=1)
            if alpha_u < 0.995:
                r_c, g_c, b_c, a_c = pin_im.split()
                pin_im = Image.merge("RGBA", (r_c, g_c, b_c, a_c.point(lambda v: round(v * alpha_u))))
            # Anchor pointer tip at exact projected geo ground coordinate (sx, sy)
            anchor_y_ratio = 0.96 if preset in {"callout_vang", "ghim_giot_nuoc", "nen_den_vien_vang", "huy_hieu_luc_giac"} else (0.76 if preset in {"ghim_bang_ten", "ghim_loe_vang", "ghim_neon", "ghim_vang_kim_loai", "ghim_hologram", "ghim_bach_kim"} else 0.50)
            _paste_blocky_sprite(layer, pin_im, sx, sy + (0.5 - anchor_y_ratio) * pin_im.height, float(pin_im.width), alpha_mul=1.0, shadow=False)
            if label:
                if preset in {"ghim_loe_vang", "ghim_vang_kim_loai", "nen_den_vien_vang", "callout_vang"}:
                    bg_p, fg_p, bd_p = (14, 18, 28, round(232 * alpha_u)), (254, 240, 138, a_byte), (245, 158, 11, a_byte)
                elif preset == "ghim_bach_kim":
                    bg_p, fg_p, bd_p = (248, 250, 252, a_byte), (15, 23, 42, a_byte), (148, 163, 184, a_byte)
                else:
                    bg_p, fg_p, bd_p = (11, 18, 32, round(228 * alpha_u)), (248, 250, 252, a_byte), (col[0], col[1], col[2], a_byte)
                _badge(
                    sx, sy - pin_im.height * 0.42, label,
                    bg=bg_p, fg=fg_p, bd=bd_p,
                    offset_y=-24.0, leader=True,
                )
            continue

        if preset == "ghim_hologram":
            # 3D ground ellipse target + upward projection rays + translucent hologram plate + 4 corner brackets
            grx, gry = base_r * 1.15, base_r * 1.15 * ground_flat
            drw.ellipse((sx - grx, sy - gry, sx + grx, sy + gry), outline=(56, 189, 248, round(220 * alpha_u)), width=2)
            drw.ellipse((sx - 4, sy - 4 * ground_flat, sx + 4, sy + 4 * ground_flat), fill=(255, 255, 255, a_byte))
            plate_cap_w = round(w * (0.34 if float(cur_zoom) >= 12.5 else 0.32))
            fnt_sz_h = max(11, round(w * 0.019))
            txt_h = normalize_render_glyphs(label)
            if txt_h:
                fnt_h = get_font(fnt_sz_h, "extrabold")
                tb = drw.textbbox((0, 0), txt_h, font=fnt_h)
                while (tb[2] - tb[0]) + 22 > plate_cap_w and fnt_sz_h > 9:
                    fnt_sz_h -= 1
                    fnt_h = get_font(fnt_sz_h, "extrabold")
                    tb = drw.textbbox((0, 0), txt_h, font=fnt_h)
                plate_w = float(min(plate_cap_w, max(92, (tb[2] - tb[0]) + 22)))
            else:
                fnt_h = get_font(fnt_sz_h, "extrabold")
                tb = (0, 0, 0, 0)
                plate_w = max(92.0, w * 0.24)
            plate_h = max(34.0, h * 0.034)
            py0 = min(float(safe_b - plate_h - 6), max(top_bound, sy - base_r * 2.1 - plate_h))
            px0 = max(float(safe_l + 6), min(float(safe_r - plate_w - 6), sx - plate_w * 0.5))
            if occlude_box is not None:
                ox0, oy0, ox1, oy1 = occlude_box
                if px0 < ox1 + 8 and px0 + plate_w > ox0 - 8 and py0 < oy1 + 8 and py0 + plate_h > oy0 - 8:
                    if ox1 + 12 + plate_w <= safe_r - 6:
                        px0 = float(ox1 + 12)
                    elif oy0 - plate_h - 10 >= top_bound:
                        py0 = float(oy0 - plate_h - 10)
                    elif oy1 + 10 + plate_h <= safe_b - 6:
                        py0 = float(oy1 + 10)
            holo_collides = False
            if placed_badges:
                def _h_col(cx_h: float, cy_h: float) -> bool:
                    return any(
                        cx_h < ob[2] + 12 and cx_h + plate_w > ob[0] - 12 and cy_h < ob[3] + 12 and cy_h + plate_h > ob[1] - 12
                        for ob in placed_badges
                    )
                if _h_col(px0, py0):
                    found_h = False
                    for ob in placed_badges:
                        for cand_x, cand_y in (
                            (float(ob[0]) - plate_w - 14, py0),
                            (px0, float(ob[1]) - plate_h - 14),
                            (px0, float(ob[3]) + 14),
                        ):
                            cx_c = max(float(safe_l + 6), min(float(safe_r - plate_w - 6), cand_x))
                            cy_c = max(top_bound, min(float(safe_b - plate_h - 6), cand_y))
                            if not _h_col(cx_c, cy_c):
                                px0, py0 = cx_c, cy_c
                                found_h = True
                                break
                        if found_h:
                            break
                    if not found_h and bool(occupied_boxes):
                        holo_collides = True
            if holo_collides:
                continue
            # Fan beams rising from ground reticle to floating hologram card
            drw.polygon([(sx - grx * 0.55, sy), (sx + grx * 0.55, sy), (px0 + plate_w, py0 + plate_h), (px0, py0 + plate_h)], fill=(56, 189, 248, round(42 * alpha_u)))
            drw.rounded_rectangle((px0, py0, px0 + plate_w, py0 + plate_h), radius=6, fill=(10, 26, 48, round(192 * alpha_u)), outline=(56, 189, 248, round(230 * alpha_u)), width=2)
            # 4 auto-fitting L-brackets locking around card corners
            bk = max(7.0, plate_h * 0.26)
            for cx_b, cy_b, dx_b, dy_b in ((px0 - 4, py0 - 4, 1, 1), (px0 + plate_w + 4, py0 - 4, -1, 1), (px0 - 4, py0 + plate_h + 4, 1, -1), (px0 + plate_w + 4, py0 + plate_h + 4, -1, -1)):
                drw.line([(cx_b, cy_b + dy_b * bk), (cx_b, cy_b), (cx_b + dx_b * bk, cy_b)], fill=(250, 204, 21, a_byte), width=2)
            if txt_h:
                drw.text((px0 + (plate_w - (tb[2] - tb[0])) * 0.5 - tb[0], py0 + (plate_h - (tb[3] - tb[1])) * 0.5 - tb[1]), txt_h, font=fnt_h, fill=(240, 249, 255, a_byte))
            placed_badges.append((round(px0), round(py0), round(px0 + plate_w), round(py0 + plate_h)))

        elif preset == "ghim_neon":
            for ri, rm in enumerate((1.35, 0.85)):
                pulse = rm * (1.0 + 0.08 * math.sin(t_shot * 6.0 - ri))
                rx, ry = base_r * pulse, base_r * pulse * ground_flat
                drw.ellipse((sx - rx, sy - ry, sx + rx, sy + ry), outline=(col[0], col[1], col[2], round((140 + 75 * ri) * alpha_u)), width=3 if ri == 1 else 2)
            drw.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=(255, 255, 255, a_byte), outline=(col[0], col[1], col[2], a_byte), width=2)
            if label:
                _badge(sx, sy, label, bg=(8, 14, 28, round(215 * alpha_u)), fg=(255, 255, 255, a_byte), bd=(col[0], col[1], col[2], a_byte))

        elif preset in {"ghim_loe_vang", "ghim_vang_kim_loai", "ghim_bang_ten", "ghim_bach_kim", "icon_dong"}:
            # Ground anchor + starburst / sweeping arc / glint
            ang_base = t_shot * math.tau * 0.75 + idx
            if preset in {"ghim_loe_vang", "ghim_bang_ten"}:
                star_r = base_r * (0.85 if preset == "ghim_bang_ten" else 1.05)
                s_col = (250, 204, 21, a_byte)
                for k in range(4):
                    a_s = ang_base + k * (math.pi / 4.0)
                    drw.line([(sx - math.cos(a_s) * star_r, sy - math.sin(a_s) * star_r * ground_flat),
                              (sx + math.cos(a_s) * star_r, sy + math.sin(a_s) * star_r * ground_flat)], fill=s_col, width=2)
            if preset in {"ghim_vang_kim_loai", "icon_dong"}:
                arc_r = base_r * 1.15
                rot = math.degrees(ang_base)
                drw.arc((sx - arc_r, sy - arc_r * ground_flat, sx + arc_r, sy + arc_r * ground_flat), rot, rot + 110, fill=(250, 204, 21, a_byte), width=3)
            drw.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=(255, 255, 255, a_byte), outline=(col[0], col[1], col[2], a_byte), width=2)
            if label:
                if preset == "ghim_bach_kim":
                    bg, fg, bd = (248, 250, 252, a_byte), (15, 23, 42, a_byte), (148, 163, 184, a_byte)
                elif preset in {"ghim_loe_vang", "ghim_vang_kim_loai"}:
                    bg, fg, bd = (24, 20, 12, round(232 * alpha_u)), (254, 240, 138, a_byte), (250, 204, 21, a_byte)
                else:
                    bg, fg, bd = (12, 20, 36, round(226 * alpha_u)), (248, 250, 252, a_byte), (col[0], col[1], col[2], a_byte)
                _badge(sx, sy, label, bg=bg, fg=fg, bd=bd, glint_u=((t_shot * 1.4) % 1.0) if preset == "ghim_loe_vang" else None)

        elif preset == "tam_ngam":
            variant = str(p.get("variant") or "radar").strip().lower()
            if variant not in TAM_NGAM_VARIANTS:
                variant = "radar"
            rr = base_r * 1.25
            deg0 = (t_shot * 72.0 + idx * 30.0) % 360.0
            for k in range(3 if variant != "khau_do" else 6):
                span = 75.0 if variant != "khau_do" else 36.0
                a0 = deg0 + k * (360.0 / (3 if variant != "khau_do" else 6))
                drw.arc((sx - rr, sy - rr * ground_flat, sx + rr, sy + rr * ground_flat), a0, a0 + span, fill=(col[0], col[1], col[2], a_byte), width=2)
            for cx_l, cy_l, dx_l, dy_l in ((rr * 1.2, 0, rr * 0.45, 0), (-rr * 1.2, 0, -rr * 0.45, 0), (0, rr * 1.2 * ground_flat, 0, rr * 0.45 * ground_flat), (0, -rr * 1.2 * ground_flat, 0, -rr * 0.45 * ground_flat)):
                drw.line([(sx + dx_l, sy + dy_l), (sx + cx_l, sy + cy_l)], fill=(250, 204, 21, a_byte), width=2)
            drw.ellipse((sx - 3, sy - 3, sx + 3, sy + 3), fill=(239, 68, 68, a_byte))
            if label:
                _badge(sx, sy, label, bg=(10, 16, 28, round(220 * alpha_u)), fg=(250, 204, 21, a_byte), bd=(col[0], col[1], col[2], a_byte))

        elif preset == "marker_toa_nha_3d":
            grow_u = smoothstep(t_shot / 0.34)
            dsheet = _pick_building_4view_sheet(label, str(p.get("variant") or ""))
            if dsheet is not None:
                cell_sz = max(64, dsheet.width // 2)
                raw_cell = dsheet.crop((0, 0, cell_sz, cell_sz))
                cell = _tight_alpha_crop(raw_cell, pad_frac=0.05)
                target_b_px = max(56.0, base_r * 3.1 * max(0.32, grow_u))
                _paste_blocky_sprite(layer, cell, sx, sy - base_r * 0.65 * grow_u, target_b_px, alpha_mul=alpha_u, shadow=True)
            if label:
                _badge(sx, sy - base_r * 1.55, label, bg=(12, 19, 34, round(225 * alpha_u)), fg=(248, 250, 252, a_byte), bd=(250, 204, 21, a_byte))

        elif preset == "icon_net_ve":
            draw_u = smoothstep(t_shot / 0.42)
            diamond = [(sx, sy - base_r), (sx + base_r, sy), (sx, sy + base_r), (sx - base_r, sy), (sx, sy - base_r)]
            n_seg = max(1, min(len(diamond) - 1, round(draw_u * (len(diamond) - 1))))
            drw.line(diamond[: n_seg + 1], fill=(250, 204, 21, a_byte), width=3, joint="curve")
            if label:
                _badge(sx, sy, label, bg=(12, 20, 32, round(220 * alpha_u)), fg=(255, 255, 255, a_byte), bd=(250, 204, 21, a_byte))

        elif preset in {"giot_nuoc_sang", "ghim_giot_nuoc"}:
            top_y = sy - base_r * 1.45
            drop_r = base_r * 0.56
            drw.polygon([(sx, sy), (sx - drop_r * 0.85, top_y + drop_r * 0.45), (sx + drop_r * 0.85, top_y + drop_r * 0.45)], fill=(col[0], col[1], col[2], a_byte))
            drw.ellipse((sx - drop_r, top_y - drop_r, sx + drop_r, top_y + drop_r), fill=(col[0], col[1], col[2], a_byte), outline=(255, 255, 255, a_byte), width=2)
            drw.ellipse((sx - drop_r * 0.35, top_y - drop_r * 0.35, sx + drop_r * 0.35, top_y + drop_r * 0.35), fill=(255, 255, 255, a_byte))
            if label:
                _badge(sx, top_y - drop_r * 1.1, label, bg=(10, 18, 30, round(220 * alpha_u)), fg=(255, 255, 255, a_byte), bd=(col[0], col[1], col[2], a_byte), leader=False)

        elif preset == "huy_hieu_luc_giac":
            hr = base_r * 0.85
            hex_pts = [(sx + hr * math.cos(i * math.pi / 3.0 - math.pi / 6.0), sy + hr * math.sin(i * math.pi / 3.0 - math.pi / 6.0)) for i in range(6)]
            drw.polygon(hex_pts, fill=(15, 23, 38, round(235 * alpha_u)), outline=(col[0], col[1], col[2], a_byte), width=3)
            drw.ellipse((sx - 4, sy - 4, sx + 4, sy + 4), fill=(250, 204, 21, a_byte))
            if label:
                _badge(sx, sy, label, bg=(15, 23, 38, round(230 * alpha_u)), fg=(255, 255, 255, a_byte), bd=(col[0], col[1], col[2], a_byte))

        else:
            # huy_hieu_co_ten, ghim_o_kinh, callout_vang, nen_den_vien_vang
            drw.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=(255, 255, 255, a_byte), outline=(250, 204, 21, a_byte), width=2)
            if preset == "callout_vang":
                bg, fg, bd, tail, r_px = (250, 204, 21, a_byte), (17, 24, 39, a_byte), (255, 255, 255, a_byte), True, 9
            elif preset == "nen_den_vien_vang":
                bg, fg, bd, tail, r_px = (10, 12, 16, round(242 * alpha_u)), (250, 204, 21, a_byte), (250, 204, 21, a_byte), False, 6
            elif preset == "ghim_o_kinh":
                bg, fg, bd, tail, r_px = (col[0], col[1], col[2], round(135 * alpha_u)), (255, 255, 255, a_byte), (255, 255, 255, round(210 * alpha_u)), False, 10
            else:  # huy_hieu_co_ten
                bg, fg, bd, tail, r_px = (15, 23, 38, round(236 * alpha_u)), (248, 250, 252, a_byte), (col[0], col[1], col[2], a_byte), False, 8
            _badge(sx, sy, label or preset.upper(), bg=bg, fg=fg, bd=bd, radius=r_px, pointer_tail=tail)

    canvas.alpha_composite(layer)


MAP_UTILITY_TOOLS: tuple[str, ...] = ("distance_ruler", "compass_3d", "scale_telemetry_hud")


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl * 0.5) ** 2)
    return 2.0 * r * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def render_map_utilities_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    utilities_cfg: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]],
    t_shot: float,
    *,
    cur_zoom: float = 8.0,
    bearing_deg: float = 0.0,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """PRO MAX 'Tien ich': geo distance ruler A<->B, rotated 3D compass rose, and metric scale HUD."""
    if not utilities_cfg:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer, "RGBA")

    for uc in utilities_cfg:
        if not isinstance(uc, dict):
            continue
        kind = str(uc.get("kind") or uc.get("tool") or "distance_ruler").strip().lower()
        alpha_u = smoothstep((t_shot - float(uc.get("delay", 0.06))) / 0.22)
        if alpha_u <= 0.02:
            continue

        if kind == "distance_ruler" and uc.get("from") and uc.get("to"):
            p0, p1 = uc["from"], uc["to"]
            ln0, lt0 = float(p0[0]), float(p0[1])
            ln1, lt1 = float(p1[0]), float(p1[1])
            if visible_fn is not None and not (visible_fn(ln0, lt0) and visible_fn(ln1, lt1)):
                continue
            x0, y0 = project_fn(ln0, lt0)
            x1, y1 = project_fn(ln1, lt1)
            mx, my = x0 + (x1 - x0) * alpha_u, y0 + (y1 - y0) * alpha_u
            col = resolve_color(uc.get("color"), (250, 204, 21))
            drw.line([(x0, y0), (mx, my)], fill=(col[0], col[1], col[2], round(240 * alpha_u)), width=3)
            for ex, ey in ((x0, y0), (mx, my)):
                drw.ellipse((ex - 5, ey - 5, ex + 5, ey + 5), fill=(255, 255, 255, round(245 * alpha_u)), outline=(col[0], col[1], col[2], 255), width=2)
            km = float(uc["km"]) if uc.get("km") is not None else _haversine_km(ln0, lt0, ln1, lt1)
            lbl = normalize_render_glyphs(str(uc.get("label") or f"{round(km):,} KM".replace(",", ".")))
            _fit_badge(drw, layer, 0.5 * (x0 + mx), 0.5 * (y0 + my), lbl, w=w, h=h, bg=(10, 18, 32, round(228 * alpha_u)), fg=(250, 204, 21, round(250 * alpha_u)), bd=(col[0], col[1], col[2], round(235 * alpha_u)), offset_y=-24.0, leader=False)

        elif kind == "compass_3d":
            cx = max(safe_l + 28, min(safe_r - 28, round(float(uc.get("x", 0.78)) * w)))
            cy = max(safe_t + 28, min(safe_b - 28, round(float(uc.get("y", 0.62)) * h)))
            r = max(18.0, w * 0.042)
            drw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(10, 18, 32, round(190 * alpha_u)), outline=(56, 189, 248, round(220 * alpha_u)), width=2)
            ang = math.radians(-float(bearing_deg))
            nx_t, ny_t = cx + math.sin(ang) * r * 0.76, cy - math.cos(ang) * r * 0.76
            sx_t, sy_t = cx - math.sin(ang) * r * 0.56, cy + math.cos(ang) * r * 0.56
            lx_t, ly_t = cx - math.cos(ang) * r * 0.22, cy - math.sin(ang) * r * 0.22
            rx_t, ry_t = cx + math.cos(ang) * r * 0.22, cy + math.sin(ang) * r * 0.22
            drw.polygon([(nx_t, ny_t), (rx_t, ry_t), (cx, cy), (lx_t, ly_t)], fill=(239, 68, 68, round(240 * alpha_u)))
            drw.polygon([(sx_t, sy_t), (lx_t, ly_t), (cx, cy), (rx_t, ry_t)], fill=(226, 232, 240, round(220 * alpha_u)))

        elif kind == "scale_telemetry_hud":
            # Dynamic metric scale bar matching Mercator zoom level
            km_per_px = max(0.01, (40075.0 / (256.0 * (2.0 ** max(1.0, float(cur_zoom))))))
            bar_px = max(48, round(w * 0.14))
            bar_km = km_per_px * bar_px
            lbl = f"{bar_km:.1f} KM" if bar_km < 10.0 else f"{round(bar_km):,} KM".replace(",", ".")
            bx = safe_r - bar_px - 10
            by = safe_b - 18
            drw.line([(bx, by - 5), (bx, by), (bx + bar_px, by), (bx + bar_px, by - 5)], fill=(248, 250, 252, round(230 * alpha_u)), width=2)
            fnt = get_font(max(10, round(w * 0.017)), "bold")
            drw.text((bx, by - 20), normalize_render_glyphs(lbl), font=fnt, fill=(248, 250, 252, round(235 * alpha_u)))

    canvas.alpha_composite(layer)
