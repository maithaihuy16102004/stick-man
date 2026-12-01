"""Historical map renderer — reusable, provenance-first.

Visual Quality Recovery, P4. Renders geographical maps from REAL
polygon data only. Countries are drawn as polygons from a dataset
(GeoJSON) or caller-supplied SVG paths — NEVER as rectangular
information cards (the Ep1 draft defect: region names on rectangles
presented as a map).

Modes:

* ``"nasa_raster"`` — provenance-locked NASA Blue Marble (or another
  explicitly supplied equirectangular NASA raster). The image is cropped and
  graded in Pillow; war routes, control zones, fronts, events and labels are
  composited in 2D. Blender map geometry is never involved.

* ``"modern"`` — Natural Earth 1:110m Admin 0 Countries, public
  domain, shipped under ``ai_clip_studio/data/``. The report and
  the frame itself state "modern boundaries — not 1914". Modern
  boundaries must never be presented as historical.
* ``"historical"`` — requires a verified historical-border dataset
  file supplied by the caller (``dataset_path`` + ``provenance``)
  or registered under ``ai_clip_studio/data/``. NO historical
  dataset is embedded: the two known candidates both carry license
  / accuracy caveats (CShapes 2.0 is CC BY-NC-SA 4.0; Ourednik
  historical-basemaps is GPL-3.0 and self-described draft — see
  ``data/MAP_DATASETS.md``). Without a dataset file, historical
  mode raises ``MissingHistoricalMapData`` — loudly, naming the
  candidates and what to supply. Border geometry is never invented.
* ``"supplied"`` — caller-supplied GeoJSON (``geojson``) or SVG
  path strings (``svg_paths``). Provenance comes from the caller;
  when the caller supplies none, the report marks provenance
  "caller-supplied, unverified".

Public API (ATLAS wiring contract):

    img, report = render_map(map_spec)

``map_spec`` fields: ``mode``, ``year`` (historical), ``dataset_ref``
or ``dataset_path``, ``geojson``, ``svg_paths``, ``highlight``
([{region, color, label}]), ``labels`` ([{text, lon, lat} |
{text, region}]), ``route`` ({points: [[lon, lat], ...],
progress_t | timeline_sync: {t, duration}, color, schematic}),
``framing`` ({lon_min, lon_max, lat_min, lat_max} or "auto"),
``size``, ``style`` ({land, water, border, label_color}).

Route animation: ``progress_t`` in [0,1] (or derived from
``timeline_sync``) draws the travelled portion solid, the remainder
faint, and a marker at the current position. Routes are schematic
polylines between real coordinates unless the caller supplies a
surveyed path and says so; the report records ``schematic: True``
by default.

Projection: equirectangular with cos(mean latitude) correction —
honest for regional maps at this scale, documented, not a survey
projection.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from ai_clip_studio.topdown_military_assets import TOPDOWN_DESIGNS, render_topdown_asset
from engine.content_visual_rules import resolve_route_style
from engine.map_geometry import equipment_motion_state


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)

_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "data")

# Datasets the engine knows about. "embedded" files ship in
# ai_clip_studio/data/; "not_embedded" entries are research records
# only — the renderer names them in the missing-data error.
DATASETS = {
    "natural_earth_110m_europe": {
        "file": "natural_earth_110m_europe.json",
        "name": "Natural Earth 1:110m Admin 0 Countries",
        "source_url": "https://www.naturalearthdata.com/downloads/"
                      "110m-cultural-vectors/",
        "license": "Public domain",
        "date": "2026-11-12 (retrieved)",
        "coverage": "modern",
        "status": "embedded",
    },
    "cshapes_2.0": {
        "file": None,
        "name": "CShapes 2.0 (ETH Zürich ICR)",
        "source_url": "https://icr.ethz.ch/data/cshapes/",
        "license": "CC BY-NC-SA 4.0 (NonCommercial — needs a license "
                   "decision before any monetised use)",
        "date": "1886-2019",
        "coverage": "historical",
        "status": "not_embedded",
    },
    "historical_basemaps_1914": {
        "file": None,
        "name": "historical-basemaps, world_1914.geojson (A. Ourednik)",
        "source_url": "https://github.com/aourednik/historical-basemaps",
        "license": "GPL-3.0; author warns: draft, verify before use",
        "date": "1914 snapshot",
        "coverage": "historical",
        "status": "not_embedded",
    },
}

MODERN_BOUNDARY_NOTE = "modern boundaries — not 1914"

_FONT_PATHS = (
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
)


class MissingHistoricalMapData(Exception):
    """No verified historical-border dataset is available.

    Raised by historical-mode renders when no dataset file can be
    found. The message names the known candidates, their licenses,
    and exactly what file + provenance the caller must supply. This
    is deliberate: a fake historical map is worse than no map."""


class MapSpecError(Exception):
    """The map_spec is malformed (missing mode, bad framing, ...)."""


@lru_cache(maxsize=8)
def _load_json_cached(path: str, mtime_ns: int) -> dict:
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def _load_font(size: int, bold: bool = True):
    paths = _FONT_PATHS if bold else _FONT_PATHS[1:] + _FONT_PATHS[:1]
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def load_dataset(dataset_ref: str | None = None,
                 dataset_path: str | None = None) -> dict:
    """Load a GeoJSON dataset by registry ref or explicit path.

    Returns the parsed FeatureCollection dict (with its
    ``provenance`` member when present). Raises MapSpecError for
    unknown refs and FileNotFoundError for missing files."""
    if dataset_path:
        absolute = os.path.abspath(dataset_path)
        return _load_json_cached(absolute, os.stat(absolute).st_mtime_ns)
    if dataset_ref is None:
        raise MapSpecError("no dataset_ref or dataset_path given")
    entry = DATASETS.get(dataset_ref)
    if entry is None:
        raise MapSpecError(f"unknown dataset_ref: {dataset_ref!r}")
    if entry["file"] is None:
        raise MapSpecError(
            f"dataset {dataset_ref} is not embedded: {entry['name']} "
            f"({entry['license']}). Supply dataset_path + provenance.")
    path = os.path.join(_DATA_DIR, entry["file"])
    absolute = os.path.abspath(path)
    return _load_json_cached(absolute, os.stat(absolute).st_mtime_ns)


# VEBAY 8.5 fix round 2 (P2): per-country boundary polygon checksums for
# the QA manifest — lets an automated check verify the flag mask was built
# from the exact sourced polygon (recompute from the GeoJSON and compare
# with the report's boundary_polygon_sha256). Cached per (dataset, country)
# so the per-frame cost is a dict lookup.
_POLYGON_CHECKSUM_CACHE: dict = {}


def _boundary_polygon_checksum(dataset_path: str, adm0_a3: str,
                               geometry: dict) -> tuple[str, int, int]:
    """Return (sha256, ring_count, vertex_count) of a country's canonical
    boundary polygon coordinates. The checksum covers the raw source
    coordinates (not the screen projection), so it is stable across
    framings and renders."""
    key = (os.path.abspath(dataset_path or ""), str(adm0_a3 or "").upper())
    cached = _POLYGON_CHECKSUM_CACHE.get(key)
    if cached is None:
        canonical = json.dumps(geometry.get("coordinates", []),
                               sort_keys=True, separators=(",", ":")).encode("utf-8")
        rings = 0
        vertices = 0
        for exterior, holes in _iter_rings(geometry):
            rings += 1 + len(holes)
            vertices += len(exterior) + sum(len(hole) for hole in holes)
        cached = (hashlib.sha256(canonical).hexdigest(), rings, vertices)
        _POLYGON_CHECKSUM_CACHE[key] = cached
    return cached


def _iter_rings(geometry: dict):
    """Yield (exterior_ring, holes) for Polygon/MultiPolygon."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Polygon" and coords:
        yield coords[0], coords[1:]
    elif gtype == "MultiPolygon" and coords:
        for poly in coords:
            if poly:
                yield poly[0], poly[1:]


def _compute_perspective_matrices(w: int, h: int, pitch_deg: float) -> tuple[np.ndarray | None, list[float] | None, float]:
    """Compute 3x3 homography H and PIL 8-tuple coeffs for camera tilt.

    pitch_deg is tilt from nadir (0 = flat 2D, 15-45 = 3D perspective).
    Returns (H, pil_coeffs, top_y).
    """
    if pitch_deg <= 0.001:
        return None, None, 0.0
    pitch = np.radians(min(55.0, max(2.0, float(pitch_deg))))
    top_y = float(h) * np.sin(pitch) * 0.22
    src_pts = np.float32([
        [0.0, 0.0],
        [float(w), 0.0],
        [float(w), float(h)],
        [0.0, float(h)]
    ])
    dst_pts = np.float32([
        [-0.08 * float(w), top_y],
        [1.08 * float(w), top_y],
        [1.22 * float(w), float(h)],
        [-0.22 * float(w), float(h)]
    ])
    A = []
    for (sx, sy), (dx, dy) in zip(src_pts, dst_pts):
        A.append([-sx, -sy, -1, 0, 0, 0, dx * sx, dx * sy, dx])
        A.append([0, 0, 0, -sx, -sy, -1, dy * sx, dy * sy, dy])
    A = np.asarray(A, dtype=np.float64)
    _, _, Vh = np.linalg.svd(A)
    H = Vh[-1].reshape((3, 3))
    if abs(H[2, 2]) > 1e-9:
        H = H / H[2, 2]
    H_inv = np.linalg.inv(H)
    if abs(H_inv[2, 2]) > 1e-9:
        H_inv = H_inv / H_inv[2, 2]
    return H, [float(c) for c in H_inv.flatten()[:8]], float(top_y)


def _project_point_perspective(x: float, y: float, H: np.ndarray | None) -> tuple[float, float]:
    """Transform ground coordinate (x, y) into screen coordinate using H."""
    if H is None:
        return float(x), float(y)
    pt = np.array([float(x), float(y), 1.0], dtype=np.float64)
    dst = H @ pt
    if abs(dst[2]) < 1e-9:
        return float(x), float(y)
    return float(dst[0] / dst[2]), float(dst[1] / dst[2])


def _apply_atmospheric_horizon(canvas: Image.Image, size: tuple[int, int], top_y: float) -> Image.Image:
    """Atmospheric haze gradient and glowing limb above top_y horizon."""
    w, h = size
    if top_y <= 2.0:
        return canvas
    haze = Image.new("RGBA", size, (0, 0, 0, 0))
    haze_draw = ImageDraw.Draw(haze)
    space_h = int(min(h, top_y + h * 0.14))
    for y in range(space_h):
        frac = y / max(1, space_h)
        alpha = int(255 * (1.0 - frac ** 0.6))
        haze_draw.line([(0, y), (w, y)], fill=(4, 10, 22, alpha))

    limb = Image.new("RGBA", size, (0, 0, 0, 0))
    limb_draw = ImageDraw.Draw(limb)
    limb_draw.line([(0, int(top_y)), (w, int(top_y))], fill=(80, 185, 255, 190), width=max(3, h // 240))
    limb = limb.filter(ImageFilter.GaussianBlur(max(3, h // 120)))

    comp = Image.alpha_composite(canvas, haze)
    return Image.alpha_composite(comp, limb)


def _draw_glass_marker(canvas: Image.Image, x: float, y: float, marker: dict,
                       size: tuple[int, int], *, opacity: float = 1.0,
                       font: ImageFont.ImageFont | None = None,
                       subfont: ImageFont.ImageFont | None = None,
                       ground_tilt: bool = False,
                       avoid_boxes: list | None = None) -> tuple[float, float, float, float, str]:
    """Render a modern glassmorphic floating marker card.

    VEBAY 8.5/9.0 fix (missile round): NO radar/pulse rings — the old
    expanding ring read as sonar and the audit wants it gone; the pin +
    stem + card carry the marker. ``avoid_boxes`` (screen rects, e.g. flag
    emblems) flips the card below the pin instead of covering the box.
    Returns (cx0, cy0, cx1, cy1, title) — the card rect, or a degenerate
    rect at the pin when no card is drawn.
    """
    opacity = max(0.0, min(1.0, float(opacity)))
    if opacity <= 0.01:
        return x, y, x, y, ""

    reveal = max(0.0, min(1.0, float(marker.get("reveal_t", 1.0))))
    pin_t = _smooth((reveal - 0.10) / 0.50) if reveal < 1.0 else 1.0
    label_t = _smooth((reveal - 0.45) / 0.45) if reveal < 1.0 else 1.0
    current_opacity = opacity * pin_t
    if current_opacity <= 0.01:
        return x, y, x, y, ""

    color = tuple(marker.get("color", (56, 189, 248)))[:3]

    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Core anchor dot (no pulse ring — see docstring).
    dot_r = max(3, size[1] // 240)
    tilt_ratio = 0.45 if ground_tilt else 1.0
    pictogram = str(marker.get("pictogram", "")).strip().lower()
    sil_w = round(size[0] * 0.16)
    sil_h = round(sil_w * 64 / 170)
    sil_cy = y - 20
    if not pictogram:
        d.ellipse([x - dot_r, y - dot_r * tilt_ratio, x + dot_r, y + dot_r * tilt_ratio],
                  fill=color + (round(255 * current_opacity),),
                  outline=(255, 255, 255, round(240 * current_opacity)),
                  width=1)

    # 2. Vertical luminous stem
    stem_h = max(28.0, size[1] * 0.055) * pin_t
    top_y = y - stem_h
    stem_end_y = (sil_cy - sil_h / 2) if pictogram else y
    d.line([(x, stem_end_y), (x, top_y)], fill=color + (round(210 * current_opacity),),
           width=max(2, size[1] // 480))
    d.ellipse([x - 2, top_y - 2, x + 2, top_y + 2],
              fill=(255, 255, 255, round(255 * current_opacity)))
    if pictogram:
        # EP_061 v3 P1-1: the tank silhouette sits ON the map at the pin
        # (replacing the dot) — solid for the real tank, outline-only
        # for the inflatable one. Drawn after the stem so it caps it.
        _draw_pictogram(overlay, x, sil_cy, pictogram, color,
                        sil_w, sil_h, alpha=current_opacity)

    # 3. Glass Card
    title = str(marker.get("label", "")).strip().upper()
    subtitle = str(marker.get("subtitle", "")).strip()
    if not title:
        canvas.alpha_composite(overlay)
        return x, y, x, y, ""

    card_opacity = current_opacity * label_t
    if card_opacity <= 0.02:
        canvas.alpha_composite(overlay)
        return x, y, x, y, title

    if font is None:
        font = _load_font(max(18, size[0] // 26), bold=True)
    if subfont is None:
        subfont = _load_font(max(12, size[0] // 42), bold=False)

    tb = d.textbbox((0, 0), title, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]

    sw, sh = 0, 0
    if subtitle:
        sb = d.textbbox((0, 0), subtitle, font=subfont)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]

    pad_x = max(14, round(size[0] * 0.025))
    pad_y = max(8, round(size[1] * 0.010))
    dot_space = max(16, round(size[0] * 0.035))
    content_w = max(tw, sw) + dot_space
    card_w = content_w + pad_x * 2
    card_h = th + (sh + 4 if subtitle else 0) + pad_y * 2

    offset = marker.get("label_offset", [0.0, 0.0])
    cx0 = x - card_w / 2 + float(offset[0])
    cy0 = top_y - card_h - 6 + float(offset[1])

    cx0 = min(max(cx0, 12.0), max(12.0, size[0] - card_w - 12.0))
    cy0 = min(max(cy0, 12.0), max(12.0, size[1] - card_h - 12.0))
    cx1 = cx0 + card_w
    cy1 = cy0 + card_h
    # VEBAY 8.5/9.0 fix (GPT audit P0-4, minimal smart layout): if the
    # card covers an avoid box (flag emblem), flip it below the pin once.
    # Best effort — if it still overlaps after the flip, keep it (the pin
    # anchor matters more than a perfect miss).
    if avoid_boxes:
        def _hits(bx0, by0, bx1, by1):
            return any(bx0 < b[2] + 6 and bx1 > b[0] - 6
                       and by0 < b[3] + 6 and by1 > b[1] - 6
                       for b in avoid_boxes if len(b) == 4)
        if _hits(cx0, cy0, cx1, cy1) and cy1 <= y:
            cy0 = y + 10
            cy0 = min(cy0, max(12.0, size[1] - card_h - 12.0))
            cy1 = cy0 + card_h

    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([cx0 + 2, cy0 + 5, cx1 + 2, cy1 + 7], radius=12,
                         fill=(0, 0, 0, round(165 * card_opacity)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(4, size[1] // 160)))

    d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=12,
                         fill=(10, 18, 32, round(228 * card_opacity)),
                         outline=(255, 255, 255, round(65 * card_opacity)),
                         width=1)
    d.line([(cx0 + 12, cy0 + 1), (cx1 - 12, cy0 + 1)],
           fill=(255, 255, 255, round(120 * card_opacity)), width=1)

    dot_x = cx0 + pad_x + 5
    dot_y = cy0 + pad_y + th / 2
    ind_r = max(3, size[1] // 260)
    d.ellipse([dot_x - ind_r, dot_y - ind_r, dot_x + ind_r, dot_y + ind_r],
              fill=color + (round(255 * card_opacity),))

    text_x = dot_x + ind_r + 8
    text_y = cy0 + pad_y - tb[1]
    d.text((text_x, text_y), title, font=font,
           fill=(252, 254, 255, round(255 * card_opacity)),
           stroke_width=1, stroke_fill=(0, 0, 0, round(200 * card_opacity)))

    if subtitle:
        sub_y = text_y + th + 4
        d.text((text_x, sub_y), subtitle, font=subfont,
               fill=(160, 205, 235, round(220 * card_opacity)))

    canvas.alpha_composite(shadow)
    canvas.alpha_composite(overlay)
    return cx0, cy0, cx1, cy1, title


def _draw_map_label(draw, x, y, text, font, label_color, size, *, anchor=None, opacity=1.0):
    """Centred editorial label with a soft shadow, clamped in-frame.

    Returns ``(tx, ty, clamped)``: the top-left actually drawn and
    whether clamping moved it. A region centroid can fall outside
    the framing (Russia's centroid sits far east of a Europe
    framing); without the clamp the label is drawn off-frame and
    silently invisible (the missing 'Nga' defect). Clamped labels
    are reported, never silently dropped.
    """
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = x - tw / 2 - bbox[0], y - th / 2 - bbox[1]
    font_size = int(getattr(font, "size", 24))
    pad_x = max(8, round(font_size * .18))
    pad_y = max(5, round(font_size * .10))
    clamped_tx = min(max(tx, pad_x + 8.0), max(pad_x + 8.0, size[0] - tw - pad_x - 8.0))
    clamped_ty = min(max(ty, pad_y + 8.0), max(pad_y + 8.0, size[1] - th - pad_y - 8.0))
    clamped = (clamped_tx != tx) or (clamped_ty != ty)
    # A compact high-contrast pill survives bright snow, clouds and desert
    # without expanding into a lower-third banner.
    shadow = (clamped_tx - pad_x, clamped_ty - pad_y,
              clamped_tx + tw + pad_x, clamped_ty + th + pad_y)
    opacity = max(0.0, min(1.0, float(opacity)))
    if anchor is not None:
        ax, ay = anchor
        edge_x = min(max(ax, shadow[0]), shadow[2])
        edge_y = min(max(ay, shadow[1]), shadow[3])
        draw.line((ax, ay, edge_x, edge_y),
                  fill=tuple(label_color[:3]) + (round(190 * opacity),),
                  width=max(2, font_size // 13))
        dot = max(2, font_size // 10)
        draw.ellipse((ax - dot, ay - dot, ax + dot, ay + dot),
                     fill=tuple(label_color[:3]) + (round(245 * opacity),))
    draw.rounded_rectangle(shadow, radius=max(6, round(font_size * .14)),
                           fill=(2, 7, 13, round(205 * opacity)))
    draw.text((clamped_tx, clamped_ty), text, font=font,
              fill=tuple(label_color[:3]) + (round(255 * opacity),),
              stroke_width=max(2, font_size // 22),
              stroke_fill=(0, 0, 0, round(245 * opacity)))
    accent_y = clamped_ty + th + max(3, font_size * .08)
    draw.line((clamped_tx + tw * .24, accent_y, clamped_tx + tw * .76, accent_y),
              fill=tuple(label_color[:3]) + (round(175 * opacity),), width=max(1, font_size // 22))
    return clamped_tx, clamped_ty, clamped


def _polygon_centroid(ring):
    """Area-weighted centroid of a ring (lon/lat), fallback: mean."""
    area2 = 0.0
    cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area2) < 1e-9:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return (sum(xs) / len(xs), sum(ys) / len(ys))
    return (cx / (3 * area2), cy / (3 * area2))


def _project(lon: float, lat: float, framing: dict, size) -> tuple:
    """Equirectangular projection with cos(mean-lat) correction.

    Pixels-per-degree of latitude fill the frame height; longitude
    degrees are scaled by cos(mean latitude) (their true relative
    length) and the map is centred horizontally. Regional maps keep
    true proportions; this is not a survey projection."""
    lon0, lon1 = framing["lon_min"], framing["lon_max"]
    lat0, lat1 = framing["lat_min"], framing["lat_max"]
    w, h = size
    mean_lat = math.radians((lat0 + lat1) / 2)
    kx = math.cos(mean_lat) or 1.0
    ppd_lat = h / (lat1 - lat0)
    ppd_lon = ppd_lat * kx
    map_w = (lon1 - lon0) * ppd_lon
    x0 = (w - map_w) / 2.0
    x = x0 + (lon - lon0) * ppd_lon
    y = h - (lat - lat0) * ppd_lat
    return (x, y)


def _auto_framing(features, pad_deg: float = 1.5) -> dict:
    lons, lats = [], []
    for feat in features:
        for ring, _ in _iter_rings(feat.get("geometry") or {}):
            for lon, lat in ring:
                lons.append(lon)
                lats.append(lat)
    if not lons:
        raise MapSpecError("no polygon coordinates for auto framing")
    return {"lon_min": min(lons) - pad_deg, "lon_max": max(lons) + pad_deg,
            "lat_min": min(lats) - pad_deg, "lat_max": max(lats) + pad_deg}


def _feature_name(feat: dict) -> str:
    props = feat.get("properties") or {}
    return str(props.get("NAME", props.get("name", "")))


def _highlight_framing(features, highlight, base, zoom: float = 0.6):
    """A tighter framing centred on the highlighted regions.

    Returns ``(framing, matched)``. The window is ``zoom`` times
    the base framing's span, centred on the mean of the matched
    features' largest-ring centroids, clamped inside the base
    framing. Centroids (not polygon bboxes) are used deliberately:
    a transcontinental feature's rings span the globe, so a bbox
    fit goes wider than the full framing instead of tighter. With
    no matched feature the base framing is returned, ``matched``
    False. Name matching mirrors the draw loop (properties
    NAME/name, lowercased)."""
    centers = []
    for feat in features:
        if _feature_name(feat).lower() not in highlight:
            continue
        rings = [ring for ring, _ in _iter_rings(
            feat.get("geometry") or {}) if ring]
        if not rings:
            continue
        clon, clat = _polygon_centroid(max(rings, key=len))
        centers.append((
            min(max(clon, base["lon_min"]), base["lon_max"]),
            min(max(clat, base["lat_min"]), base["lat_max"])))
    if not centers:
        return dict(base), False
    cx = sum(c[0] for c in centers) / len(centers)
    cy = sum(c[1] for c in centers) / len(centers)
    w = (base["lon_max"] - base["lon_min"]) * zoom
    h = (base["lat_max"] - base["lat_min"]) * zoom
    lon_min = min(max(cx - w / 2, base["lon_min"]),
                  base["lon_max"] - w)
    lat_min = min(max(cy - h / 2, base["lat_min"]),
                  base["lat_max"] - h)
    return {"lon_min": lon_min, "lon_max": lon_min + w,
            "lat_min": lat_min, "lat_max": lat_min + h}, True


def parse_svg_paths(svg_paths) -> list[dict]:
    """Parse minimal SVG path data (M/L/Z, absolute coords) into
    polygon features. Coordinates are taken as (lon, lat) pairs.
    Only the M/L/Z command subset is supported; anything else
    raises MapSpecError naming the unsupported command. Each entry
    is {region, d} or {region, d, label}."""
    features = []
    for entry in svg_paths or []:
        d = str(entry.get("d", "")).strip()
        if not d:
            raise MapSpecError(f"empty SVG path for {entry.get('region')}")
        if re.search(r"[CcQqAaSsTtHhVv]", d):
            raise MapSpecError(
                "unsupported SVG command in path for "
                f"{entry.get('region')!r}: only M/L/Z are supported")
        tokens = re.findall(r"[MLZmlz]|-?\d+(?:\.\d+)?", d)
        ring, current = [], None
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok in ("M", "L", "m", "l"):
                current = tok.upper()
                i += 1
                continue
            if tok in ("Z", "z"):
                current = None
                i += 1
                continue
            lon = float(tok)
            lat = float(tokens[i + 1])
            ring.append((lon, lat))
            i += 2
        if len(ring) < 3:
            raise MapSpecError(
                f"SVG path for {entry.get('region')!r} has fewer than "
                "3 points — not a polygon")
        features.append({
            "type": "Feature",
            "properties": {"NAME": entry.get("region", ""),
                           "label": entry.get("label", "")},
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        })
    return features


def _resolve_progress(route: dict) -> float:
    """progress_t in [0,1]: explicit, or from timeline_sync."""
    if route is None:
        return 0.0
    if "progress_t" in route:
        return min(1.0, max(0.0, float(route["progress_t"])))
    sync = route.get("timeline_sync") or {}
    duration = float(sync.get("duration") or 0)
    if duration > 0:
        return min(1.0, max(0.0, float(sync.get("t") or 0) / duration))
    return 0.0


def _route_points_up_to(points, t: float):
    """Sub-polyline from the start up to fraction ``t`` of length."""
    if t <= 0:
        return [points[0]]
    if t >= 1:
        return list(points)
    total = sum(math.hypot(b[0] - a[0], b[1] - a[1])
                for a, b in zip(points, points[1:]))
    if total == 0:
        return list(points)
    target = total * t
    out = [points[0]]
    walked = 0.0
    for a, b in zip(points, points[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if walked + seg >= target:
            frac = (target - walked) / seg if seg else 0.0
            out.append((a[0] + (b[0] - a[0]) * frac,
                        a[1] + (b[1] - a[1]) * frac))
            return out
        walked += seg
        out.append(b)
    return out


def _smooth_inverse(value: float) -> float:
    """Invert _smooth (smoothstep) by bisection; used to recover the raw
    shot-local clock from an already-eased reveal progress."""
    value = max(0.0, min(1.0, float(value)))
    low, high = 0.0, 1.0
    for _ in range(40):
        mid = (low + high) / 2.0
        if _smooth(mid) < value:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def _absolute_reveal_progress(route: dict, base_progress: float) -> float:
    """Route reveal in absolute seconds (Vary §4.3: 2-6 s, independent of
    shot length), resolved from ``reveal_seconds`` on the route.

    Two ways to supply the clock; both are generic, no episode data:
    * ``timeline_sync`` = {"t": elapsed seconds in the reveal shot,
      "duration": shot seconds} -> progress = smooth(elapsed / reveal_seconds)
    * ``shot_seconds`` (total shot length) -> the shot-local clock is
      recovered by inverting the already-eased ``base_progress`` (exact
      when reveal_start=0 / reveal_end=1, approximate otherwise).
    Without either clock the fractional ``base_progress`` is kept, so
    older timelines render unchanged.
    """
    seconds = route.get("reveal_seconds")
    if seconds is None:
        return base_progress
    seconds = max(0.1, float(seconds))
    sync = route.get("timeline_sync") or {}
    if sync.get("duration"):
        elapsed = float(sync.get("t") or 0)
        return _smooth(elapsed / seconds)
    shot_seconds = route.get("shot_seconds")
    if shot_seconds:
        local_t = _smooth_inverse(base_progress)
        return _smooth(local_t * float(shot_seconds) / seconds)
    return base_progress


def _heatmap_color(progress: float) -> tuple[int, int, int]:
    """Choropleth ramp yellow -> orange -> red (Vary §5.2 heatmap).

    Measured Vary heat red is ≈ #821611; the ramp runs through orange so
    a mid-progress frame reads as warming, not as a hard colour swap.
    """
    t = max(0.0, min(1.0, float(progress)))
    stops = ((250, 202, 60), (240, 120, 40), (150, 32, 22))
    if t < 0.5:
        a, b, f = stops[0], stops[1], t / 0.5
    else:
        a, b, f = stops[1], stops[2], (t - 0.5) / 0.5
    return tuple(round(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _feather_wipe_mask(mask: Image.Image, reveal: float, feather_px: int) -> Image.Image:
    """Soften the right edge of a left-to-right reveal wipe.

    ``reveal`` in [0,1] is eased by the caller. Pixels left of the wipe
    edge stay fully visible, pixels right of it are hidden, and a band
    ``feather_px`` wide fades linearly between the two — no hard cut
    line across a flag or a territory fill.
    """
    reveal = max(0.0, min(1.0, float(reveal)))
    if reveal >= 1.0:
        return mask
    bbox = mask.getbbox()
    if not bbox:
        return mask
    left, _top, right, _bottom = bbox
    edge = left + (right - left) * reveal
    feather = max(1.0, float(feather_px))
    arr = np.asarray(mask, dtype=np.float32) / 255.0
    xs = np.arange(mask.width, dtype=np.float32)[None, :]
    ramp = np.clip((edge + feather / 2.0 - xs) / feather, 0.0, 1.0)
    return Image.fromarray(np.uint8(np.clip(arr * ramp, 0.0, 1.0) * 255))


def _draw_route_icon(layer: Image.Image, point: tuple[float, float],
                     angle_deg: float, kind: str, size_px: int,
                     color: tuple) -> None:
    """Draw a simple procedural pictogram travelling along a route.

    Kinds are flat pictograms drawn here in code (aircraft reuses the
    existing silhouette; ship / vehicle / pin are drawn below) — no
    downloaded asset, so no licence question, and no clip-art military
    vehicle is ever used. ``angle_deg`` is the route tangent in screen
    coordinates (x right, y down); the icon points along it.
    """
    kind = str(kind or "").lower()
    size_px = max(12, int(size_px))
    if kind == "aircraft":
        icon = _vehicle_icon("aircraft", max(10, size_px // 2), color)
    elif kind == "ship":
        canvas = Image.new("RGBA", (size_px * 3, size_px * 3), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas, "RGBA")
        c, s = size_px * 1.5, float(size_px)
        ink = color + (255,)
        draw.polygon([(c - s * 1.05, c + s * .18), (c + s * 1.05, c + s * .18),
                      (c + s * .72, c + s * .62), (c - s * .72, c + s * .62)], fill=ink)
        draw.rectangle((c - s * .12, c - s * .55, c + s * .12, c + s * .18), fill=ink)
        draw.polygon([(c + s * .12, c - s * .55), (c + s * .62, c - s * .05),
                      (c + s * .12, c - s * .05)], fill=ink)
        draw.ellipse((c - s * .18, c - s * .72, c + s * .18, c - s * .36), fill=ink)
        icon = canvas
    elif kind == "vehicle":
        canvas = Image.new("RGBA", (size_px * 3, size_px * 3), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas, "RGBA")
        c, s = size_px * 1.5, float(size_px)
        ink = color + (255,)
        draw.rounded_rectangle((c - s * .95, c - s * .30, c + s * .95, c + s * .30),
                               radius=s * .22, fill=ink)
        draw.polygon([(c - s * .45, c - s * .30), (c - s * .25, c - s * .72),
                      (c + s * .45, c - s * .72), (c + s * .62, c - s * .30)], fill=ink)
        for wx in (-s * .55, s * .55):
            draw.ellipse((c + wx - s * .22, c + s * .18, c + wx + s * .22, c + s * .62),
                         fill=(8, 12, 18, 255), outline=(255, 255, 255, 220), width=1)
        icon = canvas
    else:  # pin
        canvas = Image.new("RGBA", (size_px * 3, size_px * 3), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas, "RGBA")
        c, s = size_px * 1.5, float(size_px)
        draw.ellipse((c - s * .5, c - s * .95, c + s * .5, c + s * .05),
                     fill=color + (255,), outline=(255, 255, 255, 240), width=max(2, size_px // 8))
        draw.ellipse((c - s * .18, c - s * .63, c + s * .18, c - s * .27), fill=(255, 255, 255, 255))
        draw.polygon([(c - s * .28, c - s * .05), (c + s * .28, c - s * .05), (c, c + s * .55)],
                     fill=color + (255,))
        icon = canvas
    icon = icon.rotate(-float(angle_deg), Image.Resampling.BICUBIC, expand=True)
    layer.alpha_composite(icon, (round(point[0] - icon.width / 2),
                                 round(point[1] - icon.height / 2)))


def _catmull_rom_route(points, samples_per_segment: int = 18):
    """Return a smooth route while preserving every supplied waypoint.

    Catmull-Rom interpolation is local, deterministic and passes through the
    authored coordinates.  It is used only for visual motion; the report keeps
    the original points and therefore never turns a schematic path into a
    surveyed or historical route.
    """
    pts = [(float(point[0]), float(point[1])) for point in points]
    if len(pts) < 3:
        return pts
    padded = [pts[0], *pts, pts[-1]]
    result = []
    count = max(4, int(samples_per_segment))
    for index in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[index - 1:index + 3]
        for sample in range(count):
            t = sample / count
            t2, t3 = t * t, t * t * t
            x = .5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                      + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                      + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = .5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                      + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                      + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            result.append((x, y))
    result.append(pts[-1])
    return result


def _raster_project(lon: float, lat: float, framing: dict, size: tuple[int, int]) -> tuple[float, float]:
    lon0, lon1 = float(framing["lon_min"]), float(framing["lon_max"])
    lat0, lat1 = float(framing["lat_min"]), float(framing["lat_max"])
    return ((float(lon) - lon0) / (lon1 - lon0) * size[0],
            (lat1 - float(lat)) / (lat1 - lat0) * size[1])


def _validate_world_framing(framing: dict) -> dict:
    result = {key: float(framing[key]) for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
    # Camera choreography may scale or drift a valid crop slightly past the
    # dateline. Preserve the angular span and slide it back into the raster's
    # non-wrapping world window. This is the final renderer boundary: no
    # upstream Gemini/compiler value may crash an otherwise valid map render.
    lon_min, lon_max = result["lon_min"], result["lon_max"]
    if lon_max <= lon_min:
        lon_max += 360.0
    lon_span = lon_max - lon_min
    if 0.0 < lon_span <= 360.0:
        if lon_max > 180.0:
            lon_min -= lon_max - 180.0
            lon_max = 180.0
        if lon_min < -180.0:
            lon_max += -180.0 - lon_min
            lon_min = -180.0
        result["lon_min"], result["lon_max"] = lon_min, lon_max
    if not -180 <= result["lon_min"] < result["lon_max"] <= 180:
        raise MapSpecError("NASA raster framing longitude must satisfy -180 <= min < max <= 180")
    if not -90 <= result["lat_min"] < result["lat_max"] <= 90:
        raise MapSpecError("NASA raster framing latitude must satisfy -90 <= min < max <= 90")
    return result


def _fit_framing_aspect(framing: dict, size: tuple[int, int]) -> dict:
    """Expand a geographic crop to the output aspect without stretching it."""
    result = dict(framing)
    target = float(size[0]) / float(size[1])
    lon_span = result["lon_max"] - result["lon_min"]
    lat_span = result["lat_max"] - result["lat_min"]

    def bounds(center: float, span: float, minimum: float, maximum: float) -> tuple[float, float]:
        span = min(maximum - minimum, span)
        low = center - span / 2
        high = center + span / 2
        if low < minimum:
            high += minimum - low
            low = minimum
        if high > maximum:
            low -= high - maximum
            high = maximum
        return max(minimum, low), min(maximum, high)

    if lon_span / lat_span < target:
        center = (result["lon_min"] + result["lon_max"]) / 2
        result["lon_min"], result["lon_max"] = bounds(
            center, lat_span * target, -180.0, 180.0,
        )
    else:
        center = (result["lat_min"] + result["lat_max"]) / 2
        result["lat_min"], result["lat_max"] = bounds(
            center, lon_span / target, -90.0, 90.0,
        )
    return result


@lru_cache(maxsize=4)
def _load_raster_cached(path: str, mtime_ns: int) -> Image.Image:
    previous_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None
    try:
        with Image.open(path) as opened:
            return opened.convert("RGB")
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit


def _crop_equirectangular(path: str, framing: dict, size: tuple[int, int],
                          raster_bounds: dict | None = None) -> Image.Image:
    stat = os.stat(path)
    source = _load_raster_cached(os.path.abspath(path), stat.st_mtime_ns)
    width, height = source.size
    bounds = raster_bounds or {"lon_min": -180.0, "lon_max": 180.0,
                               "lat_min": -90.0, "lat_max": 90.0}
    bounds = _validate_world_framing(bounds)
    tolerance = 1e-6
    if (framing["lon_min"] < bounds["lon_min"] - tolerance or
            framing["lon_max"] > bounds["lon_max"] + tolerance or
            framing["lat_min"] < bounds["lat_min"] - tolerance or
            framing["lat_max"] > bounds["lat_max"] + tolerance):
        raise MapSpecError(f"map framing {framing} escapes regional raster bounds {bounds}")
    lon_span = bounds["lon_max"] - bounds["lon_min"]
    lat_span = bounds["lat_max"] - bounds["lat_min"]
    left = (framing["lon_min"] - bounds["lon_min"]) / lon_span * width
    right = (framing["lon_max"] - bounds["lon_min"]) / lon_span * width
    top = (bounds["lat_max"] - framing["lat_max"]) / lat_span * height
    bottom = (bounds["lat_max"] - framing["lat_min"]) / lat_span * height
    if right - left < 2 or bottom - top < 2:
        raise MapSpecError("NASA raster framing is too small to crop")
    crop = source.crop((round(left), round(top), round(right), round(bottom)))
    return crop.resize(size, Image.Resampling.LANCZOS)


def _draw_dashed(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]],
                 fill: tuple, width: int, dash: float = 20, gap: float = 12) -> None:
    for start, end in zip(points, points[1:]):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length <= 1e-6:
            continue
        cursor = 0.0
        while cursor < length:
            stop = min(length, cursor + dash)
            draw.line((start[0] + dx * cursor / length, start[1] + dy * cursor / length,
                       start[0] + dx * stop / length, start[1] + dy * stop / length),
                      fill=fill, width=width)
            cursor += dash + gap


def _draw_arrowhead(draw: ImageDraw.ImageDraw, before: tuple[float, float], tip: tuple[float, float],
                    color: tuple, size: float) -> None:
    dx, dy = tip[0] - before[0], tip[1] - before[1]
    length = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    base_x, base_y = tip[0] - ux * size, tip[1] - uy * size
    draw.polygon((tip,
                  (base_x + px * size * .48, base_y + py * size * .48),
                  (base_x - px * size * .48, base_y - py * size * .48)), fill=color)


def _point_on_polyline(points: list[tuple[float, float]], fraction: float) -> tuple[float, float]:
    """Return a stable point on a polyline by travelled length."""
    if not points:
        return 0.0, 0.0
    if len(points) == 1:
        return points[0]
    fraction = max(0.0, min(1.0, float(fraction)))
    lengths = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    target = sum(lengths) * fraction
    walked = 0.0
    for start, end, length in zip(points, points[1:], lengths):
        if walked + length >= target:
            phase = (target - walked) / max(1e-9, length)
            return (start[0] + (end[0] - start[0]) * phase,
                    start[1] + (end[1] - start[1]) * phase)
        walked += length
    return points[-1]


def _visible_route_head(points: list[tuple[float, float]], size: tuple[int, int],
                        radius: float) -> tuple[float, float] | None:
    """Where to draw the route head marker so it stays visible.

    The reveal head is points[-1] of the travelled polyline, but the
    camera framing and the route reveal run on different clocks, so the
    head can travel past the edge of the visible window while the red
    line is still on screen: PIL clips the line to the canvas, while
    a marker drawn fully off-canvas is simply invisible (GPT audit
    round 6, P1 — missile clip: head missing 3.50-4.30s while the red
    line stayed visible; the head's longitude was west of the framing's
    lon_min for f210-f258).

    When the true head is off-canvas, anchor the marker at the last
    point where the travelled line exits the frame, nudged back along
    the line by ``radius`` so the whole dot stays visible and its
    centre stays on the route. Returns None when no travelled point
    is on screen at all (there is nothing to attach the marker to).
    """
    width, height = float(size[0]), float(size[1])
    if not points:
        return None
    head = points[-1]
    if 0.0 <= head[0] < width and 0.0 <= head[1] < height:
        return (min(max(head[0], radius), width - radius),
                min(max(head[1], radius), height - radius))
    # Walk back from the head to the last on-screen vertex; the segment
    # after it is the one that exits the frame.
    inside = None
    for index in range(len(points) - 2, -1, -1):
        x, y = points[index]
        if 0.0 <= x < width and 0.0 <= y < height:
            inside = index
            break
    if inside is None:
        return None
    ax, ay = points[inside]
    bx, by = points[inside + 1]
    dx, dy = bx - ax, by - ay
    # Parametric exit: smallest t in (0, 1] where the segment leaves
    # the canvas rect.
    t_exit = 1.0
    if dx > 0:
        t_exit = min(t_exit, (width - ax) / dx)
    elif dx < 0:
        t_exit = min(t_exit, (0.0 - ax) / dx)
    if dy > 0:
        t_exit = min(t_exit, (height - ay) / dy)
    elif dy < 0:
        t_exit = min(t_exit, (0.0 - ay) / dy)
    t_exit = max(0.0, min(1.0, t_exit))
    ex, ey = ax + dx * t_exit, ay + dy * t_exit
    # Nudge back along the segment (toward the inside vertex) by radius
    # so the full dot is visible and its centre stays on the line.
    length = math.hypot(dx, dy)
    if length > 1e-9:
        ex -= dx / length * radius
        ey -= dy / length * radius
    return (min(max(ex, radius), width - radius),
            min(max(ey, radius), height - radius))


def _draw_route_endpoint(draw: ImageDraw.ImageDraw, point: tuple[float, float], label: str,
                         color: tuple, width: int, size: tuple[int, int], *, end: bool,
                         label_offset: tuple[float, float] = (0.0, 0.0),
                         occupied: list[tuple[float, float, float, float]] | None = None) -> None:
    radius = max(5, width * (1.35 if end else 1.0))
    draw.ellipse((point[0] - radius, point[1] - radius,
                  point[0] + radius, point[1] + radius),
                 fill=(3, 10, 17, 235), outline=color + (250,), width=max(2, width // 3))
    if not label:
        return
    face = _load_font(max(18, size[0] // 42))
    box = draw.textbbox((0, 0), label, font=face)
    text_width, text_height = box[2] - box[0], box[3] - box[1]
    preferred_x = point[0] + radius + 8 + float(label_offset[0])
    preferred_y = point[1] - text_height / 2 + float(label_offset[1])
    candidates = [
        (preferred_x, preferred_y),
        (point[0] - radius - text_width - 18, preferred_y),
        (preferred_x, point[1] + radius + 10),
        (point[0] - text_width / 2, point[1] - radius - text_height - 12),
        (point[0] - radius - text_width - 18, point[1] + radius + 10),
    ]
    occupied = occupied if occupied is not None else []
    chosen = None
    for candidate_x, candidate_y in candidates:
        x = max(8, min(size[0] - text_width - 16, candidate_x))
        y = max(8, min(size[1] - text_height - 16, candidate_y))
        candidate = (x - 9, y - 7, x + text_width + 10, y + text_height + 9)
        if not any(not (candidate[2] < box[0] or candidate[0] > box[2] or
                           candidate[3] < box[1] or candidate[1] > box[3])
                   for box in occupied):
            chosen = (x, y, candidate)
            break
    if chosen is None:
        x, y = max(8, candidates[0][0]), max(8, candidates[0][1])
        x = min(size[0] - text_width - 16, x)
        y = min(size[1] - text_height - 16, y)
        chosen = (x, y, (x - 9, y - 7, x + text_width + 10, y + text_height + 9))
    x, y, bounds = chosen
    occupied.append(bounds)
    draw.rounded_rectangle((x - 7, y - 5, x + text_width + 8, y + text_height + 7),
                           radius=7, fill=(3, 10, 17, 218))
    draw.text((x, y), label, font=face, fill=(248, 250, 246, 255),
              stroke_width=1, stroke_fill=(0, 0, 0, 235))


def _resample_values(values: list[float], count: int) -> list[float]:
    if count <= 0 or not values:
        return []
    if len(values) == 1:
        return [float(values[0])] * count
    result = []
    for index in range(count):
        position = index * (len(values) - 1) / max(1, count - 1)
        left = min(len(values) - 1, int(position))
        right = min(len(values) - 1, left + 1)
        phase = position - left
        result.append(float(values[left]) + (float(values[right]) - float(values[left])) * phase)
    return result


def _geometry_intersects_framing(geometry: dict, framing: dict) -> bool:
    for ring, _holes in _iter_rings(geometry or {}):
        if not ring:
            continue
        xs = [float(point[0]) for point in ring]
        ys = [float(point[1]) for point in ring]
        if (max(xs) >= framing["lon_min"] and min(xs) <= framing["lon_max"]
                and max(ys) >= framing["lat_min"] and min(ys) <= framing["lat_max"]):
            return True
    return False


# VEBAY 8.5/9.0 fix (GPT audit P1(f)): event reticle (expanding rings +
# crosshair rays) is suppressed for non-movement content — a soft dot
# only. Movement/conflict content (history, war, transport, migration,
# flow) keeps the reticle; a missing content_type keeps it too
# (backward compatible).
EVENT_RETICLE_OFF_TYPES = frozenset({"area_comparison", "discovery"})


# VEBAY 8.5/9.0 fix (GPT audit P0-2, missile round): default effective
# opacity for mode "fill" — the flag covers the whole polygon at this
# alpha so the satellite map stays visible through it (9.0 §7: "opacity
# phù hợp"). 110/255 ~ 43%. Explicit flag_fill_alpha in the episode wins.
FLAG_FILL_ALPHA_DEFAULT = 110


def _draw_country_layer(canvas: Image.Image, spec: dict, framing: dict,
                        size: tuple[int, int]) -> list[dict]:
    """Draw sourced country polygons above NASA imagery.

    The raster is physical imagery and contains no political borders.  This
    layer therefore requires an explicit GeoJSON path and provenance.  Only
    requested countries are drawn by default so a 10m dataset remains fast at
    60 fps.  ``draw_all_boundaries`` is available for static overview frames.
    """
    dataset_path = str(spec.get("boundary_dataset_path", "")).strip()
    requested = list(spec.get("countries") or [])
    draw_all = bool(spec.get("draw_all_boundaries", False))
    if not dataset_path and not requested and not draw_all:
        return []
    if not dataset_path or not os.path.isfile(dataset_path):
        raise FileNotFoundError(
            f"country boundary GeoJSON missing: {dataset_path or '<unset>'}")
    provenance = dict(spec.get("boundary_provenance") or {})
    missing = [key for key in ("dataset", "source_url", "license", "sha256")
               if not provenance.get(key)]
    if missing:
        raise MapSpecError(f"country boundary provenance missing: {missing}")
    data = load_dataset(dataset_path=dataset_path)
    styles = {}
    for item in requested:
        keys = {str(item.get(key, "")).strip().lower()
                for key in ("iso_a3", "adm0_a3", "name", "region")}
        styles.update({key: item for key in keys if key})
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    rendered = []
    for feature in data.get("features", []):
        geometry = feature.get("geometry") or {}
        if not _geometry_intersects_framing(geometry, framing):
            continue
        props = feature.get("properties") or {}
        candidates = {
            str(props.get(key, "")).strip().lower()
            for key in ("ADM0_A3", "ISO_A3", "SOV_A3", "NAME", "NAME_EN", "ADMIN")
        }
        style = next((styles[key] for key in candidates if key in styles), None)
        if style is None and not draw_all:
            continue
        style = style or {}
        fill = tuple(style.get("color", (80, 150, 210)))
        alpha = int(style.get("alpha", 38))
        border = tuple(style.get("border_color", spec.get("boundary_color", (230, 238, 246))))
        border_alpha = int(style.get("border_alpha", 205))
        border_width = max(1, int(style.get("border_width", max(1, size[1] // 520))))
        feature_mask = Image.new("L", size, 0)
        feature_mask_draw = ImageDraw.Draw(feature_mask)
        border_rings = []
        for exterior, holes in _iter_rings(geometry):
            polygon = [_raster_project(point[0], point[1], framing, size)
                       for point in exterior]
            if len(polygon) < 3:
                continue
            if style:
                feature_mask_draw.polygon(polygon, fill=255)
                for hole in holes:
                    hole_points = [_raster_project(point[0], point[1], framing, size)
                                   for point in hole]
                    if len(hole_points) >= 3:
                        feature_mask_draw.polygon(hole_points, fill=0)
            border_rings.append(polygon)

        flag_path = str(style.get("flag_path", "")).strip()
        reveal = max(0.0, min(1.0, float(style.get("flag_reveal_t", 1.0))))
        fill_reveal = max(0.0, min(1.0, float(style.get("fill_reveal_t", 1.0))))
        border_reveal = max(0.0, min(1.0, float(style.get("border_reveal_t", 1.0))))
        # VEBAY 8.5 W-C: feather width for reveal wipes (fill + flag).
        feather_px = max(6, size[0] // 72)
        # VEBAY 8.5 W-C (P1-9): heatmap ramp — the fill colour itself
        # travels yellow -> orange -> red with progress, for a dynamic
        # choropleth. heat_progress_t defaults to the fill reveal.
        if style.get("heatmap_ramp"):
            fill = _heatmap_color(float(style.get("heat_progress_t", fill_reveal)))
        flag_drawn = False
        flag_box = None
        flag_emblem_box = None
        flag_scale_mode = None
        # VEBAY 8.5 fix round 3 (P1): auto alpha-mask check fields, filled
        # in the flag branch below; None/0 when no flag is drawn.
        flag_alpha_pixels = 0
        flag_outside_polygon_pixels = 0
        flag_mask_iou = None
        if style and feature_mask.getbbox() and reveal > 0:
            focus_dim = int(style.get("focus_dim_alpha", 0))
            if focus_dim > 0:
                outside = ImageChops.invert(feature_mask)
                dim = Image.new("RGBA", size, (2, 8, 15, focus_dim))
                dim.putalpha(outside.point(
                    lambda value: round(value * focus_dim * reveal / 255)))
                layer.alpha_composite(dim)
            if flag_path:
                if not bool(style.get("flag_sha256_verified")):
                    raise MapSpecError(f"flag checksum was not verified for {flag_path}")
                if not os.path.isfile(flag_path):
                    raise FileNotFoundError(f"country flag asset missing: {flag_path}")
                left, top, right, bottom = feature_mask.getbbox()
                with Image.open(flag_path) as opened:
                    flag = opened.convert("RGBA")
                box_w, box_h = max(1, right - left), max(1, bottom - top)
                # A solid national tint owns the whole territory under the
                # flag. VEBAY 8.5 W-C: territory fill reveals with an eased,
                # feathered wipe (same rhythm as the border reveal below),
                # not a hard vertical cut.
                fill_mask = _feather_wipe_mask(feature_mask.copy(), _smooth(fill_reveal), feather_px)
                color_layer = Image.new("RGBA", size, fill + (alpha,))
                color_layer.putalpha(fill_mask.point(lambda value: round(value * alpha / 255)))
                layer.alpha_composite(color_layer)
                # VEBAY 8.5/9.0 fix (GPT audit P0-2, missile round): three
                # modes. "contain" (old default) fits a small rectangle
                # inside the polygon bbox (capped 48% w / 22% h) — the
                # polygon is bigger than the flag on every side, so the
                # polygon mask never bites and the flag reads as a floating
                # rectangle. "cover" fills the polygon but at full alpha it
                # hides the satellite map and blows the emblem up. "fill"
                # (new default, emitted by the compiler) keeps cover
                # geometry — edges ARE the polygon border — at a reduced
                # opacity (FLAG_FILL_ALPHA_DEFAULT), so the flag is a
                # territory watermark: clipped to the polygon, recognisable,
                # map still visible. All modes keep the 2:1 (or source)
                # aspect — never distorted. Explicit flag_fill_alpha wins.
                scale_mode = str(style.get("flag_scale_mode", "fill"))
                if scale_mode == "fill":
                    scale = max(box_w / flag.width, box_h / flag.height)
                    base_alpha = int(style.get("flag_fill_alpha", 0) or 0)
                    if base_alpha <= 0:
                        base_alpha = min(int(style.get("flag_alpha", 168)),
                                         FLAG_FILL_ALPHA_DEFAULT)
                elif scale_mode == "contain":
                    scale = min(box_w / flag.width, box_h / flag.height)
                    scale = min(scale,
                                size[0] * float(style.get("flag_max_width_ratio", .48)) / flag.width,
                                size[1] * float(style.get("flag_max_height_ratio", .22)) / flag.height)
                    base_alpha = int(style.get("flag_alpha", 168))
                else:  # "cover" — explicit opt-in, unchanged behaviour.
                    scale = max(box_w / flag.width, box_h / flag.height)
                    base_alpha = int(style.get("flag_alpha", 168))
                fitted = flag.resize((max(1, round(flag.width * scale)),
                                      max(1, round(flag.height * scale))),
                                     Image.Resampling.LANCZOS)
                flag_layer = Image.new("RGBA", size, (0, 0, 0, 0))
                if scale_mode == "contain":
                    paste_x = left + (box_w - fitted.width) // 2
                    paste_y = top + (box_h - fitted.height) // 2
                else:
                    fx = (fitted.width - box_w) // 2
                    fy = (fitted.height - box_h) // 2
                    fitted = fitted.crop((fx, fy, fx + box_w, fy + box_h))
                    paste_x, paste_y = left, top
                flag_layer.paste(fitted, (paste_x, paste_y))
                # Screen rect the flag occupies (for smart layout: marker
                # cards and number cards must not sit on it). For fill /
                # cover the flag spans the whole polygon bbox; the emblem
                # (star / disk) lives near the centre, so layout avoids
                # the central 50% x 50% of the bbox instead of the whole
                # territory — a card next to the capital pin can still sit
                # on the flag's edge tint, but never on the emblem.
                if scale_mode == "contain":
                    flag_box = [paste_x, paste_y,
                                paste_x + fitted.width, paste_y + fitted.height]
                    flag_emblem_box = list(flag_box)
                else:
                    flag_box = [left, top, right, bottom]
                    flag_emblem_box = [left + box_w * 0.25, top + box_h * 0.25,
                                       left + box_w * 0.75, top + box_h * 0.75]
                flag_scale_mode = scale_mode
                # VEBAY 8.5 W-C: flag mask reveal — the flag appears
                # gradually, clipped to the polygon, with a feathered wipe
                # edge and a fade-in (recognition effect), so the emblem is
                # never sliced by a hard line or shown at full blast mid-reveal.
                reveal_mask = _feather_wipe_mask(feature_mask.copy(), _smooth(reveal), feather_px)
                opacity = int(base_alpha * (0.55 + 0.45 * _smooth(reveal)))
                mask_array = np.asarray(reveal_mask, dtype=np.float32)
                flag_alpha = np.asarray(flag_layer.getchannel("A"), dtype=np.float32)
                combined = np.uint8(mask_array * flag_alpha / 255.0 * opacity / 255.0)
                # VEBAY 8.5 fix round 3 (P1, GPT audit R3): automatic
                # alpha-mask check — compare the flag's effective alpha
                # mask with the sourced polygon mask, so QA verifies per
                # frame (not by eye) that the flag is clipped to the exact
                # polygon. coverage = flag pixels / polygon pixels (equals
                # the reveal fraction mid-reveal, ~1.0 at full reveal);
                # IoU of the two masks; outside pixels must be 0 (any
                # feather/wipe leak past the border is caught here).
                _mask_np = np.asarray(feature_mask)
                _flag_hit = combined > 8
                _mask_hit = _mask_np > 0
                flag_alpha_pixels = int(np.count_nonzero(_flag_hit))
                flag_outside_polygon_pixels = int(np.count_nonzero(_flag_hit & ~_mask_hit))
                _union = int(np.count_nonzero(_flag_hit | _mask_hit))
                flag_mask_iou = round(flag_alpha_pixels / _union, 4) if _union else 0.0
                flag_layer.putalpha(Image.fromarray(combined))
                layer.alpha_composite(flag_layer)
                flag_drawn = True
            else:
                # VEBAY 8.5 W-C: same eased, feathered territory reveal as
                # the flag branch above — fill and border share one rhythm.
                fill_mask = _feather_wipe_mask(feature_mask.copy(), _smooth(fill_reveal), feather_px)
                color_layer = Image.new("RGBA", size, fill + (alpha,))
                color_layer.putalpha(fill_mask.point(lambda value: round(value * alpha / 255)))
                layer.alpha_composite(color_layer)

        # Draw borders last so the exact sourced geometry stays crisp over the
        # clipped flag texture and satellite imagery.
        draw = ImageDraw.Draw(layer, "RGBA")
        for polygon in border_rings:
            # VEBAY 8.5 W-C (P1-6): border reveal is eased (smoothstep) so
            # the trace accelerates out of the start instead of jumping,
            # and a filled country gets a light halo around its border —
            # Vary §3.3: bright core ~2px + halo 4-8px, warm cream by
            # default (or green via border_halo_color).
            traced = _route_points_up_to(polygon + [polygon[0]], _smooth(border_reveal))
            if len(traced) >= 2:
                if style and style.get("border_halo", True):
                    halo_color = tuple(style.get("border_halo_color", (250, 222, 160)))
                    halo_width = border_width + max(4, size[1] // 160)
                    halo_alpha = int(style.get("border_halo_alpha", 110))
                    draw.line(traced, fill=halo_color + (halo_alpha,),
                              width=halo_width, joint="curve")
                draw.line(traced, fill=border + (border_alpha,),
                          width=border_width, joint="curve")
        # VEBAY 8.5 fix round 2 (P2): boundary polygon identity + mask size
        # for the QA manifest — an automated check recomputes the polygon
        # sha256 from the sourced GeoJSON and compares it with the report,
        # and verifies the rasterized mask is non-empty and plausible.
        polygon_sha, ring_count, vertex_count = _boundary_polygon_checksum(
            dataset_path, props.get("ADM0_A3", ""), geometry)
        mask_pixels = int(np.count_nonzero(np.asarray(feature_mask))) if style else 0
        rendered.append({
            "name": props.get("NAME_EN", props.get("NAME", props.get("ADMIN", ""))),
            "adm0_a3": props.get("ADM0_A3", ""),
            "filled": bool(style),
            "flag_clipped": flag_drawn,
            "flag_reveal_t": reveal if flag_drawn else None,
            "flag_scale_mode": flag_scale_mode,
            "flag_box": flag_box,
            "flag_emblem_box": flag_emblem_box,
            "boundary_polygon_sha256": polygon_sha,
            "boundary_rings": ring_count,
            "boundary_vertices": vertex_count,
            "flag_mask_pixels": mask_pixels,
            "flag_alpha_pixels": flag_alpha_pixels,
            "flag_mask_coverage": round(flag_alpha_pixels / mask_pixels, 4) if mask_pixels else 0.0,
            "flag_mask_iou": flag_mask_iou,
            "flag_outside_polygon_pixels": flag_outside_polygon_pixels,
            "border_reveal_t": round(border_reveal, 4),
            "fill_reveal_t": round(fill_reveal, 4),
            "border_halo": bool(style and style.get("border_halo", True)),
            "heatmap_ramp": bool(style.get("heatmap_ramp", False)),
            "heatmap_color": list(fill) if style.get("heatmap_ramp") else None,
        })
    canvas.alpha_composite(layer)
    return rendered


def _draw_geographic_measurements(canvas: Image.Image, spec: dict, framing: dict,
                                  size: tuple[int, int]) -> list[dict]:
    """Animate sourced country extents as explanatory measurement graphics."""
    measurements = list(spec.get("measurements") or [])
    if not measurements:
        return []
    dataset_path = str(spec.get("boundary_dataset_path", "")).strip()
    if not dataset_path or not os.path.isfile(dataset_path):
        raise FileNotFoundError("geographic measurement requires sourced boundary GeoJSON")
    data = load_dataset(dataset_path=dataset_path)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    reports = []
    for index, item in enumerate(measurements):
        name = str(item.get("country", "")).strip().casefold()
        feature = next((feature for feature in data.get("features", []) if name in {
            str((feature.get("properties") or {}).get(key, "")).strip().casefold()
            for key in ("NAME", "NAME_EN", "ADMIN", "ADM0_A3", "ISO_A3")}), None)
        if feature is None:
            raise MapSpecError(f"measurement country not found in sourced boundary data: {name}")
        rings = [ring for ring, _holes in _iter_rings(feature.get("geometry") or {}) if len(ring) >= 3]
        def ring_area(ring):
            return abs(sum(float(ring[i][0]) * float(ring[(i + 1) % len(ring)][1]) -
                           float(ring[(i + 1) % len(ring)][0]) * float(ring[i][1])
                           for i in range(len(ring))) / 2.0)
        # Measurements explain the main contiguous territory by default.
        # Remote islands otherwise create a long industrial-looking ruler
        # unrelated to the visual subject in frame.
        main_ring = max(rings, key=ring_area) if rings else []
        world_points = [point for ring in (rings if item.get("include_all_territories") else [main_ring])
                        for point in ring]
        if len(world_points) < 2:
            raise MapSpecError(f"measurement country has no usable geometry: {name}")
        north = max(world_points, key=lambda point: float(point[1]))
        south = min(world_points, key=lambda point: float(point[1]))
        east = max(world_points, key=lambda point: float(point[0]))
        west = min(world_points, key=lambda point: float(point[0]))
        lon_span = float(east[0]) - float(west[0])
        lat_span = float(north[1]) - float(south[1])
        mean_lat = sum(float(point[1]) for point in world_points) / len(world_points)
        horizontal_span = abs(lon_span * math.cos(math.radians(mean_lat)))
        orientation = str(item.get("orientation", "auto"))
        if orientation == "auto":
            orientation = "horizontal" if horizontal_span > abs(lat_span) else "vertical"
        offset = float(item.get("offset_px", size[0] * .055))
        if orientation == "horizontal":
            start = _raster_project(float(west[0]), float(west[1]), framing, size)
            end = _raster_project(float(east[0]), float(east[1]), framing, size)
            y = min(size[1] - size[1] * .08, max(start[1], end[1]) + offset)
            start, end = (start[0], y), (end[0], y)
        else:
            start = _raster_project(float(north[0]), float(north[1]), framing, size)
            end = _raster_project(float(south[0]), float(south[1]), framing, size)
            x = min(size[0] - size[0] * .08, max(start[0], end[0]) + offset)
            start, end = (x, start[1]), (x, end[1])
        progress = max(0.0, min(1.0, float(item.get("progress_t", 1))))
        tip = (start[0] + (end[0] - start[0]) * progress,
               start[1] + (end[1] - start[1]) * progress)
        color = tuple(item.get("color", (255, 214, 76)))
        width = max(2, int(item.get("line_width", size[0] * .007)))
        glow = Image.new("RGBA", size, (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow, "RGBA")
        glow_draw.line((start, tip), fill=color + (105,), width=width * 4)
        layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(max(2, width * 2))))
        draw.line((start, tip), fill=color + (238,), width=width)
        tick = max(8, size[0] * .025)
        for px, py in (start, tip):
            if orientation == "horizontal":
                draw.line((px, py - tick, px, py + tick), fill=color + (245,), width=width)
            else:
                draw.line((px - tick, py, px + tick, py), fill=color + (245,), width=width)
            draw.ellipse((px - width * 1.4, py - width * 1.4,
                          px + width * 1.4, py + width * 1.4), fill=(255, 255, 255, 255))
        label = str(item.get("label", "")).strip()
        if label and progress > .35:
            face = _load_font(max(22, size[0] // 18))
            shown = label[:max(1, round(len(label) * min(1.0, (progress - .35) / .4)))]
            box = draw.textbbox((0, 0), shown, font=face)
            if orientation == "horizontal":
                tx = (start[0] + tip[0]) / 2 - (box[2] - box[0]) / 2
                ty = max(12, start[1] - (box[3] - box[1]) - tick - 14)
            else:
                tx = min(size[0] - (box[2] - box[0]) - 18, start[0] + tick + 10)
                ty = (start[1] + tip[1]) / 2 - (box[3] - box[1]) / 2
            draw.rounded_rectangle((tx - 9, ty - 6, tx + box[2] - box[0] + 9,
                                    ty + box[3] - box[1] + 7), radius=8, fill=(3, 9, 17, 225))
            draw.text((tx, ty), shown, font=face, fill=color + (255,),
                      stroke_width=1, stroke_fill=(0, 0, 0, 230))
            descriptor = str(item.get("descriptor", "")).strip().upper()
            if descriptor:
                small = _load_font(max(15, size[0] // 31), bold=True)
                draw.text((tx, ty - small.size - 8), descriptor, font=small,
                          fill=(240, 244, 247, 235), stroke_width=1,
                          stroke_fill=(0, 0, 0, 220))
        reports.append({"id": item.get("id", f"measurement_{index}"),
                        "country": name, "progress_t": round(progress, 4),
                        "derived_from_boundary": True, "orientation": orientation})
    canvas.alpha_composite(layer)
    return reports


def _territory_spread_layer(size: tuple[int, int], spread: dict, framing: dict) -> Image.Image:
    """Softly reveal an authored polygon from an authored origin.

    This is a visualisation primitive, not a military simulation.  A spread is
    rejected unless the script labels it historical-with-source or explicitly
    hypothetical; the compiler owns that fact gate.
    """
    polygon = [_raster_project(point[0], point[1], framing, size)
               for point in spread.get("polygon", [])]
    if len(polygon) < 3:
        raise MapSpecError(f"territory spread {spread.get('id', '')} needs at least three points")
    progress = max(0.0, min(1.0, float(spread.get("progress_t", 0))))
    polygon_mask = Image.new("L", size, 0)
    ImageDraw.Draw(polygon_mask).polygon(polygon, fill=255)
    origin = spread.get("origin")
    if origin:
        ox, oy = _raster_project(origin[0], origin[1], framing, size)
    else:
        ox = sum(point[0] for point in polygon) / len(polygon)
        oy = sum(point[1] for point in polygon) / len(polygon)
    yy, xx = np.mgrid[0:size[1], 0:size[0]]
    distance = np.sqrt((xx - ox) ** 2 + (yy - oy) ** 2)
    inside = np.asarray(polygon_mask, dtype=np.float32) / 255.0
    max_distance = max(1.0, float(distance[inside > 0].max()) if np.any(inside > 0) else 1.0)
    feather = max(3.0, float(spread.get("feather_px", size[1] * .018)))
    threshold = progress * (max_distance + feather) - feather
    reveal = np.clip((threshold - distance + feather) / feather, 0.0, 1.0) * inside
    alpha = np.uint8(reveal * int(spread.get("alpha", 92)))
    color = tuple(spread.get("color", (220, 62, 48)))
    rgba = np.empty((size[1], size[0], 4), dtype=np.uint8)
    rgba[..., :3] = color
    rgba[..., 3] = alpha
    return Image.fromarray(rgba)


def _vehicle_icon(kind: str, size_px: int, color: tuple) -> Image.Image:
    icon = Image.new("RGBA", (size_px * 3, size_px * 3), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon, "RGBA")
    c = size_px * 1.5
    s = float(size_px)
    ink = color + (255,)
    shadow = (2, 8, 14, 210)
    if kind == "aircraft":
        points = [(c + s * 1.05, c), (c + s * .08, c - s * .16),
                  (c - s * .38, c - s * .82), (c - s * .56, c - s * .78),
                  (c - s * .32, c - s * .1), (c - s * .95, c - s * .22),
                  (c - s * 1.06, c), (c - s * .95, c + s * .22),
                  (c - s * .32, c + s * .1), (c - s * .56, c + s * .78),
                  (c - s * .38, c + s * .82), (c + s * .08, c + s * .16)]
        draw.polygon([(x + 3, y + 4) for x, y in points], fill=shadow)
        draw.polygon(points, fill=ink)
    elif kind == "tank":
        draw.rounded_rectangle((c - s, c - s * .42, c + s, c + s * .42),
                               radius=s * .22, fill=shadow)
        draw.rounded_rectangle((c - s, c - s * .5, c + s * .78, c + s * .3),
                               radius=s * .18, fill=ink)
        draw.ellipse((c - s * .25, c - s * .48, c + s * .35, c + s * .12), fill=ink)
        draw.line((c + s * .1, c - s * .2, c + s * 1.15, c - s * .45),
                  fill=ink, width=max(2, size_px // 6))
    else:  # troop marker
        draw.ellipse((c - s * .22, c - s * .82, c + s * .22, c - s * .38), fill=ink)
        draw.line((c, c - s * .35, c, c + s * .58), fill=ink, width=max(2, size_px // 5))
        draw.line((c, c, c - s * .55, c + s * .38), fill=ink, width=max(2, size_px // 5))
        draw.line((c, c, c + s * .55, c + s * .38), fill=ink, width=max(2, size_px // 5))
        draw.line((c, c + s * .55, c - s * .42, c + s), fill=ink, width=max(2, size_px // 5))
        draw.line((c, c + s * .55, c + s * .42, c + s), fill=ink, width=max(2, size_px // 5))
    return icon


# EP_061 v3 (episode-local, this copy only): clean vector pictograms for
# map markers — truck / radio mast / loudspeaker / tank silhouette.
# GPT audit R1 P1: S02 vehicle icons read as generic circle pins, and S03
# has no tank visual at all (only two text cards). These are drawn
# procedurally (Pillow polygons on a 3x layer, downsampled — VEBAY 9.0
# anti-aliasing), never clip-art: if a shape does not read cleanly it
# must be dropped, not shipped ugly (Huy 30/11 rule).
#   tank        solid side-view tank (real tank, S03 card anchor)
#   tank_ghost  same geometry, outline-only (inflatable tank, S03)
#   truck       side-view military truck (S02 XE QUÂN SỰ)
#   radio       transmitter mast + signal arcs (ĐIỆN ĐÀI)
#   speaker     loudspeaker cone + sound arcs (LOA)
def _pictogram_image(kind: str, width_px: int, height_px: int,
                     color: tuple, ghost: bool = False) -> Image.Image:
    kind = str(kind).lower()
    ss = 3
    layer = Image.new("RGBA", (max(3, width_px * ss), max(3, height_px * ss)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    ink = tuple(color[:3]) + (255,)
    faint = tuple(color[:3]) + (38,)
    edge = (4, 9, 15, 120)
    w, h = float(width_px * ss), float(height_px * ss)

    def _dark(rgb):
        return tuple(max(0, int(c * 0.55)) for c in rgb[:3]) + (255,)

    if kind in {"tank", "tank_ghost"}:
        outline = max(2, round(0.045 * h))
        # tracks + road wheels
        if ghost:
            d.rounded_rectangle([0.05 * w, 0.62 * h, 0.95 * w, 0.94 * h], radius=0.08 * h,
                                fill=faint, outline=ink, width=outline)
            for fx in (0.16, 0.33, 0.50, 0.67, 0.84):
                r = 0.10 * h
                d.ellipse([fx * w - r, 0.78 * h - r, fx * w + r, 0.78 * h + r],
                          outline=ink, width=max(2, outline - 1))
        else:
            d.rounded_rectangle([0.05 * w, 0.62 * h, 0.95 * w, 0.94 * h], radius=0.08 * h,
                                fill=_dark(color), outline=edge, width=max(2, outline // 2))
            for fx in (0.16, 0.33, 0.50, 0.67, 0.84):
                r = 0.10 * h
                d.ellipse([fx * w - r, 0.78 * h - r, fx * w + r, 0.78 * h + r],
                          fill=ink, outline=edge, width=max(2, outline // 2))
        # hull (sloped glacis plate, facing right) + turret + gun barrel
        hull = [(0.08 * w, 0.68 * h), (0.08 * w, 0.38 * h), (0.18 * w, 0.28 * h),
                (0.82 * w, 0.28 * h), (0.92 * w, 0.46 * h), (0.92 * w, 0.68 * h)]
        if ghost:
            d.polygon(hull, fill=faint, outline=ink)
            d.line(hull + [hull[0]], fill=ink, width=outline, joint="curve")
            d.rounded_rectangle([0.36 * w, 0.03 * h, 0.70 * w, 0.34 * h], radius=0.06 * h,
                                fill=faint, outline=ink, width=outline)
            d.line([(0.64 * w, 0.16 * h), (0.98 * w, 0.10 * h)], fill=ink, width=outline)
        else:
            d.polygon(hull, fill=ink, outline=edge)
            d.rounded_rectangle([0.36 * w, 0.03 * h, 0.70 * w, 0.34 * h], radius=0.06 * h,
                                fill=ink, outline=edge, width=max(2, outline // 2))
            d.line([(0.64 * w, 0.16 * h), (0.98 * w, 0.10 * h)], fill=ink, width=max(3, round(0.09 * h)))
    elif kind == "truck":
        body_w = max(2, round(0.03 * h))
        d.rectangle([0.08 * w, 0.25 * h, 0.55 * w, 0.68 * h], fill=ink, outline=edge, width=body_w)
        cab = [(0.58 * w, 0.68 * h), (0.58 * w, 0.32 * h), (0.76 * w, 0.32 * h),
               (0.90 * w, 0.48 * h), (0.90 * w, 0.68 * h)]
        d.polygon(cab, fill=ink, outline=edge)
        for fx in (0.24, 0.72):
            r = 0.10 * h
            d.ellipse([fx * w - r, 0.72 * h - r, fx * w + r, 0.72 * h + r],
                      fill=(8, 12, 18, 255), outline=ink, width=max(2, body_w))
    elif kind == "radio":
        lw = max(3, round(0.055 * w))
        d.line([(0.50 * w, 0.14 * h), (0.50 * w, 0.78 * h)], fill=ink, width=lw)
        for y, x0, x1 in ((0.28, 0.36, 0.64), (0.42, 0.39, 0.61), (0.56, 0.42, 0.58)):
            d.line([(x0 * w, y * h), (x1 * w, y * h)], fill=ink, width=max(2, lw - 1))
        d.line([(0.50 * w, 0.78 * h), (0.32 * w, 0.92 * h)], fill=ink, width=lw)
        d.line([(0.50 * w, 0.78 * h), (0.68 * w, 0.92 * h)], fill=ink, width=lw)
        for r in (0.20, 0.32):
            d.arc([0.50 * w - r * w, 0.16 * h - r * w, 0.50 * w + r * w, 0.16 * h + r * w],
                  start=195, end=345, fill=ink, width=max(2, lw - 1))
    elif kind == "speaker":
        lw = max(3, round(0.05 * w))
        d.rectangle([0.10 * w, 0.38 * h, 0.24 * w, 0.62 * h], fill=ink, outline=edge,
                    width=max(2, lw - 1))
        cone = [(0.24 * w, 0.38 * h), (0.62 * w, 0.16 * h),
                (0.62 * w, 0.84 * h), (0.24 * w, 0.62 * h)]
        d.polygon(cone, fill=ink, outline=edge)
        for r in (0.16, 0.28):
            d.arc([0.62 * w - r * w, 0.50 * h - r * w, 0.62 * w + r * w, 0.50 * h + r * w],
                  start=-55, end=55, fill=ink, width=max(2, lw - 1))
    else:
        raise MapSpecError(f"unknown pictogram kind: {kind}")
    return layer.resize((max(1, width_px), max(1, height_px)), Image.Resampling.LANCZOS)


def _draw_pictogram(canvas: Image.Image, x: float, y: float, kind: str,
                    color: tuple, width_px: int, height_px: int, alpha: float = 1.0) -> None:
    """Paste a vector pictogram centred on (x, y) at the given alpha."""
    kind = str(kind).lower()
    ghost = kind.endswith("_ghost")
    icon = _pictogram_image(kind, width_px, height_px, tuple(color[:3]), ghost=ghost)
    if alpha < 1.0:
        icon.putalpha(icon.getchannel("A").point(lambda v: round(v * max(0.0, min(1.0, alpha)))))
    canvas.alpha_composite(icon, (round(x - width_px / 2), round(y - height_px / 2)))


def _weapon_lod(asset: dict, framing: dict, kind: str) -> str:
    requested = str(asset.get("lod", "auto")).lower()
    if requested in {"3d", "3d_sprite", "sprite"}:
        if kind not in {"tank", "aircraft", "ship"}:
            raise MapSpecError(f"3D map equipment is limited to tank, aircraft, or ship; got {kind}")
        if not asset.get("sprite_path"):
            raise MapSpecError(f"3D equipment sprite missing for {asset.get('id', kind)}")
        return "3d_sprite"
    if requested in {"far", "icon", "silhouette"}:
        return "far"
    if requested in {"topdown", "vector", "medium", "close"}:
        if kind not in TOPDOWN_DESIGNS and not asset.get("design"):
            raise MapSpecError(f"no top-down military design registered for kind: {kind}")
        return "topdown"
    if requested != "auto":
        raise MapSpecError(f"unsupported weapon LOD: {requested}")
    span = max(abs(float(framing["lon_max"]) - float(framing["lon_min"])),
               abs(float(framing["lat_max"]) - float(framing["lat_min"])))
    threshold = float(asset.get("far_lod_span_deg", 26.0))
    return "topdown" if (kind in TOPDOWN_DESIGNS or asset.get("design")) and span <= threshold else "far"


def _draw_military_assets(canvas: Image.Image, assets: list[dict], framing: dict,
                          size: tuple[int, int]) -> list[dict]:
    draw = ImageDraw.Draw(canvas, "RGBA")
    reports = []
    for index, asset in enumerate(assets):
        kind = str(asset.get("kind", "troops")).lower()
        raw_progress = max(0.0, min(1.0, float(asset.get("progress_t", 0))))
        try:
            motion = equipment_motion_state(asset, float(asset.get("motion_clock_t", raw_progress)))
        except ValueError as exc:
            raise MapSpecError(f"military asset {asset.get('id', index)}: {exc}") from exc
        progress = float(motion["progress"])
        path = _catmull_rom_route(asset.get("path", []), int(asset.get("smooth_samples", 20)))
        if len(path) < 2:
            raise MapSpecError(f"military asset {asset.get('id', index)} needs a two-point path")
        traveled = _route_points_up_to(path, progress)
        location = _raster_project(*traveled[-1], framing, size)
        previous = _raster_project(*traveled[-2], framing, size) if len(traveled) > 1 else location
        angle = math.degrees(math.atan2(location[1] - previous[1], location[0] - previous[0]))
        bank_angle = 0.0
        if kind == "aircraft" and len(path) >= 3:
            behind = _route_points_up_to(path, max(0.0, progress - .025))[-1]
            ahead = _route_points_up_to(path, min(1.0, progress + .025))[-1]
            p0 = _raster_project(*behind, framing, size)
            p1 = _raster_project(*ahead, framing, size)
            a0 = math.degrees(math.atan2(location[1] - p0[1], location[0] - p0[0]))
            a1 = math.degrees(math.atan2(p1[1] - location[1], p1[0] - location[0]))
            turn = (a1 - a0 + 180) % 360 - 180
            bank_angle = max(-32.0, min(32.0, turn * float(asset.get("bank_gain", 2.25))))
        color = tuple(asset.get("color", (250, 226, 135)))
        icon_size = max(10, int(asset.get("size", size[1] * .025)))
        lod = _weapon_lod(asset, framing, kind)
        design = None
        if lod == "3d_sprite":
            sprite_path = str(asset["sprite_path"])
            if not os.path.isfile(sprite_path):
                raise MapSpecError(f"3D equipment sprite missing: {sprite_path}")
            with Image.open(sprite_path) as source:
                icon = source.convert("RGBA")
            bounds = icon.getchannel("A").getbbox()
            if bounds is None:
                raise MapSpecError(f"3D equipment sprite has no visible alpha content: {sprite_path}")
            icon = icon.crop(bounds)
            width = max(52, int(asset.get("asset_width", size[0] * .15)))
            height = max(1, round(icon.height * width / icon.width))
            icon = icon.resize((width, height), Image.Resampling.LANCZOS)
            if kind == "aircraft" and abs(bank_angle) > .1:
                compressed = max(.82, math.cos(math.radians(abs(bank_angle))))
                bank_height = max(1, round(icon.height * compressed))
                icon = icon.resize((icon.width, bank_height), Image.Resampling.LANCZOS)
            icon = icon.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        elif lod == "topdown":
            try:
                icon, design = render_topdown_asset(
                    kind=kind,
                    width=max(52, int(asset.get("asset_width", size[0] * .12))),
                    color=tuple(asset.get("body_color", (77, 96, 65))),
                    accent=tuple(asset.get("accent_color", color)),
                    design=str(asset.get("design", "")),
                    animation_phase=float(asset.get("animation_phase", progress * 4)),
                )
            except ValueError as exc:
                raise MapSpecError(str(exc)) from exc
            icon = icon.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        else:
            icon = _vehicle_icon(kind, icon_size, color).rotate(
                angle, Image.Resampling.BICUBIC, expand=True
            )
        if kind == "ship" and progress > 0 and float(motion["speed"]) > .01:
            wake_world = traveled[max(0, len(traveled) - max(4, int(asset.get("wake_samples", 14)))):]
            wake = [_raster_project(*point, framing, size) for point in wake_world]
            if len(wake) >= 2:
                wake_width = max(2, round(icon_size * .18))
                draw.line(wake, fill=(185, 230, 245, 105), width=wake_width, joint="curve")
                for offset in (-wake_width * 1.2, wake_width * 1.2):
                    shifted = [(x, y + offset) for x, y in wake]
                    draw.line(shifted, fill=(150, 215, 238, 55), width=max(1, wake_width // 2), joint="curve")
        px = round(location[0] - icon.width / 2)
        py = round(location[1] - icon.height / 2)
        if lod == "3d_sprite":
            alpha_mask = icon.getchannel("A").filter(ImageFilter.GaussianBlur(max(2, icon.width * .025)))
            shadow = Image.new("RGBA", icon.size, (0, 0, 0, 118))
            shadow.putalpha(alpha_mask.point(lambda value: round(value * .46)))
            canvas.alpha_composite(shadow, (px + max(2, icon.width // 30),
                                            py + max(3, icon.width // 24)))
        canvas.alpha_composite(icon, (px, py))
        if kind == "aircraft" and asset.get("drop_target") and progress >= float(asset.get("release_at", .58)):
            target = _raster_project(*asset["drop_target"], framing, size)
            release = float(asset.get("release_at", .58))
            fall_t = max(0.0, min(1.0, (progress - release) / max(.001, 1 - release)))
            bx = location[0] + (target[0] - location[0]) * fall_t
            by = location[1] + (target[1] - location[1]) * (fall_t ** 1.35)
            radius = max(3, icon_size * .16)
            draw.ellipse((bx - radius, by - radius, bx + radius, by + radius),
                         fill=(30, 28, 24, 255), outline=(255, 210, 90, 220), width=2)
            if fall_t > .93:
                blast = icon_size * (1.4 + 2.6 * (fall_t - .93) / .07)
                draw.ellipse((target[0] - blast, target[1] - blast,
                              target[0] + blast, target[1] + blast),
                             outline=(255, 170, 48, 240), width=max(2, icon_size // 6))
        report = {"id": asset.get("id", f"asset_{index}"), "kind": kind,
                  "progress_t": round(progress, 4), "fact_status": asset.get("fact_status"),
                  "motion_clock_t": round(float(asset.get("motion_clock_t", raw_progress)), 4),
                  "speed": round(float(motion["speed"]), 4),
                  "stopped": bool(motion["stopped"]),
                  "bank_angle": round(bank_angle, 3),
                  "lod": lod,
                  "render_mode": ("blender_transparent_sprite" if lod == "3d_sprite" else
                                  "procedural_topdown" if design else "tactical_silhouette")}
        if lod == "3d_sprite":
            report["sprite_sha256_verified"] = bool(asset.get("sprite_sha256_verified"))
        if design:
            report["design"] = design
        reports.append(report)
    return reports


def _render_nasa_globe(raster_path: str, spec: dict, size: tuple[int, int]) -> Image.Image:
    """Cinematic orthographic NASA globe rendered in Pillow/numpy.

    This is the only depth-styled view in the map-only pipeline.  It keeps the
    source raster intact while adding physically motivated limb darkening,
    directional light and a soft atmosphere.  It is not a terrain mesh.
    """
    stat = os.stat(raster_path)
    texture = np.asarray(_load_raster_cached(os.path.abspath(raster_path), stat.st_mtime_ns), dtype=np.uint8)
    width, height = size
    output = np.zeros((height, width, 4), dtype=np.uint8)
    space = np.array(spec.get("space_color", (1, 4, 12)), dtype=np.float32)
    vertical = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    space_gradient = space[None, None, :] + vertical * np.array([1.5, 3.0, 7.0], dtype=np.float32)
    output[..., :3] = np.clip(space_gradient, 0, 255).astype(np.uint8)
    output[..., 3] = 255
    rng = np.random.default_rng(417)
    for index in range(max(100, width * height // 14500)):
        sx, sy = int(rng.integers(0, width)), int(rng.integers(0, height))
        value = int(rng.integers(105, 230))
        output[sy, sx, :3] = (round(value * .72), round(value * .82), value)
        if index % 17 == 0 and sx + 1 < width:
            output[sy, sx + 1, :3] = (round(value * .35), round(value * .45), round(value * .7))
    radius = int(min(width, height) * float(spec.get("globe_radius", .39)))
    cx = int(width * float(spec.get("globe_x", .5)))
    cy = int(height * float(spec.get("globe_y", .5)))
    yy, xx = np.mgrid[max(0, cy - radius):min(height, cy + radius + 1),
                      max(0, cx - radius):min(width, cx + radius + 1)]
    nx = (xx - cx) / radius
    ny = -(yy - cy) / radius
    rho = np.sqrt(nx * nx + ny * ny)
    mask = rho <= 1
    c = np.arcsin(np.clip(rho, 0, 1))
    sinc, cosc = np.sin(c), np.cos(c)
    lat0 = math.radians(float(spec.get("center_lat", 25)))
    lon0 = math.radians(float(spec.get("center_lon", 110)))
    safe_rho = np.where(rho == 0, 1, rho)
    lat = np.arcsin(np.clip(cosc * math.sin(lat0) + ny * sinc * math.cos(lat0) / safe_rho, -1, 1))
    lon = lon0 + np.arctan2(nx * sinc,
                            safe_rho * math.cos(lat0) * cosc - ny * math.sin(lat0) * sinc)
    tx = ((lon + math.pi) / (2 * math.pi) * texture.shape[1]).astype(np.int32) % texture.shape[1]
    ty = ((math.pi / 2 - lat) / math.pi * texture.shape[0]).astype(np.int32)
    ty = np.clip(ty, 0, texture.shape[0] - 1)
    sampled = texture[ty, tx].astype(np.float32)
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    light_direction = np.asarray(spec.get("light_direction", (-.42, .23, .88)), dtype=np.float32)
    light_direction /= max(1e-6, float(np.linalg.norm(light_direction)))
    light = np.clip(nx * light_direction[0] + ny * light_direction[1] + nz * light_direction[2], 0, 1)
    limb = np.clip(nz, 0, 1)
    illumination = .16 + .94 * np.power(light, .72)
    illumination *= .74 + .26 * np.power(limb, .42)
    sampled *= illumination[..., None]
    # A cool atmospheric scatter is strongest toward the limb and the lit side.
    scatter = np.power(np.clip(1 - limb, 0, 1), 1.8) * (.18 + .82 * light)
    sampled += scatter[..., None] * np.array([18, 55, 105], dtype=np.float32)
    region = output[max(0, cy - radius):min(height, cy + radius + 1),
                    max(0, cx - radius):min(width, cx + radius + 1)]
    region[mask, :3] = np.clip(sampled[mask], 0, 255).astype(np.uint8)
    atmosphere = Image.new("RGBA", size, (0, 0, 0, 0))
    adraw = ImageDraw.Draw(atmosphere, "RGBA")
    scale = max(1, round(min(width, height) / 1080))
    for extra, alpha, line_width in (
        (18 * scale, 24, 8 * scale),
        (10 * scale, 52, 5 * scale),
        (4 * scale, 130, 3 * scale),
        (1 * scale, 220, 2 * scale),
    ):
        adraw.ellipse((cx - radius - extra, cy - radius - extra,
                       cx + radius + extra, cy + radius + extra),
                      outline=(64, 157, 255, alpha), width=line_width)
    atmosphere = atmosphere.filter(ImageFilter.GaussianBlur(max(1, 1.5 * scale)))
    return Image.alpha_composite(Image.fromarray(output), atmosphere)


def _teal_ocean(image: Image.Image, strength: float) -> Image.Image:
    """Shift deep ocean toward green-teal without touching land (P0-5).

    Measured on the NASA raster: deep ocean is ~(0,3,19) — near-black navy,
    so a pure hue shift cannot reach teal. Recolor by a continuous ocean
    weight: w=1 for blue-dominant water (B>>R and B>G), w=0 for brown land,
    green vegetation and snow.

    Decided standard (parent, 01/12/2026, missile round): deep sea must
    measure B-G < 0. The old formula raised BOTH G and B, so even at
    strength 1.0 the sea stayed B-G = +5 (missile audit). This version
    raises G and LOWERS B, so the preset 0.6 flips the sign (deep ocean
    (0,3,20) -> ~(0,25,16), B-G ~ -9; the median-weight ocean pixel
    (0,0,16) at the adaptive strength -> B-G ~ -2.5 after the vignette).
    The preset stays 0.6 — only the formula changed. This supersedes the
    old blue-teal target (9,62,81) and the G/B = 0.77 rule, both of which
    have B > G.
    """
    strength = max(0.0, min(1.0, float(strength)))
    if strength <= 0:
        return image
    arr = np.asarray(image.convert("RGB")).astype(np.float64)
    red, green, blue = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    weight = (np.clip((blue - red - 4.0) / 14.0, 0.0, 1.0)
              * np.clip((blue - green - 2.0) / 10.0, 0.0, 1.0))
    sw = strength * weight
    arr[:, :, 0] = red * (1.0 - 0.50 * sw)
    arr[:, :, 1] = green + (blue - green) * 0.65 * sw + 26.0 * sw
    arr[:, :, 2] = blue * (1.0 - 0.32 * sw)
    return Image.fromarray(np.clip(np.rint(arr), 0, 255).astype(np.uint8), "RGB")


# Green-teal target for the decided B-G < 0 standard (01/12/2026): G/B
# ~1.36. Raised from 1.19 in fix round 2 (GPT audit R2): the old target
# left the sea at B-G median -1, so ice-edge / low-weight water and the
# vignette edge flipped positive (GPT measured +1.0 / +3.0 at 1.5s/2.5s).
# The tone lift below also amplifies B-G magnitude, so the teal needs
# this extra margin before it. Supersedes the old blue-teal (9,62,81).
TEAL_TARGET_RGB = (9, 68, 50)


def _ocean_median(image: Image.Image) -> tuple[float, float, float] | None:
    """Median RGB of confidently-ocean pixels (same blue-dominant weight
    as _teal_ocean). Returns None when the frame has almost no ocean."""
    arr = np.asarray(image.convert("RGB")).astype(np.float64)
    red, green, blue = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    weight = (np.clip((blue - red - 4.0) / 14.0, 0.0, 1.0)
              * np.clip((blue - green - 2.0) / 10.0, 0.0, 1.0))
    mask = weight > 0.6
    if int(mask.sum()) < 100:
        return None
    return tuple(float(np.median(arr[:, :, i][mask])) for i in range(3))


def _teal_after(median: tuple[float, float, float], strength: float,
                weight: float = 1.0) -> tuple[float, float, float]:
    """Simulate _teal_ocean on the median ocean pixel.

    ``weight`` is that pixel's real ocean weight (from the same formula
    as _teal_ocean) — the old version assumed weight 1, which overstated
    the effect on the near-black median pixel (0,0,16) (w ~ 0.86) and
    made the adaptive strength land the sea at B-G = 0 instead of < 0.
    """
    red, green, blue = median
    sw = max(0.0, min(1.0, float(strength))) * max(0.0, min(1.0, float(weight)))
    return (red * (1.0 - 0.50 * sw),
            green + (blue - green) * 0.65 * sw + 26.0 * sw,
            blue * (1.0 - 0.32 * sw))


def _adaptive_teal_strength(image: Image.Image, base_strength: float,
                            target: tuple[int, int, int] = TEAL_TARGET_RGB) -> float:
    """VEBAY 8.5 W-C: adapt the teal strength to the actual source image.

    A NASA raster starts near-black navy, a tile provider may already be
    teal. Measure the median ocean pixel, then pick the strength whose
    simulated result lands closest to the teal target's G/B ratio,
    staying near the preset when scores tie. Land is never touched —
    only the strength scalar changes; the per-pixel ocean weight in
    _teal_ocean still decides what gets recolored, so coastlines and
    land texture keep full detail. No upscaling, no extra sharpening.

    Floor (01/12/2026, missile round): never adapt below min(base, 0.5).
    The median pixel flips B-G < 0 at a low strength, but the sea's
    distribution tail (low-weight dark pixels) needs more — at 0.38 the
    Moskva framing's sea stayed B-G median +3 (only 28% < 0), at 0.5 it
    reaches -2 (72% < 0). The decided standard is B-G < 0 for the sea,
    not just for its median pixel.
    """
    base = max(0.0, min(1.0, float(base_strength)))
    if base <= 0:
        return 0.0
    median = _ocean_median(image)
    if median is None:
        return base
    # The median pixel's real ocean weight (same formula as _teal_ocean):
    # the simulation must use it, not assume weight 1.
    _mr, _mg, _mb = median
    median_weight = (max(0.0, min(1.0, (_mb - _mr - 4.0) / 14.0))
                     * max(0.0, min(1.0, (_mb - _mg - 2.0) / 10.0)))
    target_ratio = target[1] / max(1.0, float(target[2]))
    best_s, best_score = base, float("inf")
    for step in range(101):
        strength = step / 100.0
        _r, green, blue = _teal_after(median, strength, median_weight)
        ratio = green / max(1.0, blue)
        score = (abs(ratio - target_ratio) * 3.0
                 + abs(blue - target[2]) / 255.0 * 0.5
                 + abs(strength - base) * 0.15)
        if score < best_score:
            best_s, best_score = strength, score
    return round(max(best_s, min(base, 0.5)), 3)


def _tone_map(image: Image.Image, shadow_lift: float,
              highlight_top_out: float | None = 215.0,
              highlight_top_slope: float = 0.85,
              highlight_top_in: float = 243.0) -> Image.Image:
    """Gentle dynamic-range compression for the satellite raster (VEBAY
    8.5 fix round 2, GPT audit R2: frame luma swung 25..130; shoulder
    redesigned fix round 4, GPT audit R4).

    The January raster runs from near-black Arctic ocean (luma ~12) to
    clipped-white Greenland ice (~236). Applied to the RASTER only, after
    the teal grade and before overlays/flags/routes, so overlay colors
    are untouched. Both operations are multiplicative on RGB, so hue and
    saturation are preserved and the teal B-G sign set by _teal_ocean is
    kept (its magnitude grows with the lift — the teal target was raised
    to give it margin first; see TEAL_TARGET_RGB).
    - shadow lift: dark pixels are scaled up, factor
      1 + lift*(1-Y/128)^2 for Y<128 (cap 3x). Near-black ocean (~12)
      lands ~27 — visible, not a void — without washing out.
    - highlight shoulder: a MONOTONIC CONVEX power curve above the knee
      Y=170, out = 170 + A*(Y-170)^p, pinned through (170, 170) and
      (top_in, top_out) with slope `highlight_top_slope` at top_in.
      p = slope*span_in/span_out, A = span_out/span_in^p.
      Defaults (215, 0.85, 243) give p~1.38: slope ~0.3 just above the
      knee, ~0.6 at Y=200, ~0.82 at Y=236 — local differences in bright
      ice survive instead of being flattened.
    WHY NOT A LINEAR SHOULDER (fix round 4, measured on frame 210):
    the old linear shoulder (comp 0.4) was NOT the main killer — the
    grade chain before it was. Contrast 1.06 + brightness 1.09 pushed
    ALL bright ice to pure 255 BEFORE the tone map ran (step-by-step
    measurement on the frame-210 crop: ROI std 3.06 -> 1.70 after
    contrast -> 0.00 after brightness, 1 level; the tone map then
    mapped uniform 255 -> uniform 221, so v3's apparent "texture"
    std 1.81 was only the vignette gradient, not real detail — GPT
    round 4 measured the MP4 inner-ice crop at std 0.93, 4 levels).
    No monotonic curve can recover information destroyed by clipping,
    so the vary profile now keeps contrast/brightness at 1.0 (see the
    setdefaults below) and the tone map carries highlight handling.
    Do NOT re-enable contrast/brightness > 1.0 for vary without
    re-measuring the inner-ice ROI: the clip returns (the reordered
    variants with C/B after the tone map re-clipped the ice to 244-255).
    The convex shoulder alone is also not a free lunch: it is flat just
    above the knee, so mid snow (Y 180-210, e.g. the Moskva dwell)
    loses some contrast — measured f0 snow std 17.9 vs 20.0 for the
    linear shoulder (v3), an acceptable cost for restoring the Arctic
    inner-ice texture (ROI std 2.8, 20 levels, edge 0.76 vs 0.0/1).
    (Fix round 3: the pre-round-3 quadratic factor
    1-comp*((Y-170)/85)^2 peaked at Y~209 and then DECREASED —
    brighter ice mapped darker — folding the whole Arctic ice texture
    (Y 200-243) into a flat grey band ~140-150, GPT audit R3 P0 at
    2.9-4.3s. Never use a non-monotonic curve here. The convex power
    curve is strictly increasing for A>0, p>0.)
    """
    shadow_lift = max(0.0, float(shadow_lift))
    if shadow_lift <= 0 and highlight_top_out is None:
        return image
    arr = np.asarray(image.convert("RGB")).astype(np.float64)
    y = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    out_y = y.copy()
    if shadow_lift > 0:
        lift = np.where(y < 128,
                        1.0 + shadow_lift * (1.0 - y / 128.0) ** 2, 1.0)
        lift = np.minimum(lift, 3.0)
        out_y = np.where(y < 128, y * lift, out_y)
    if highlight_top_out is not None:
        knee = 170.0
        top_in = max(knee + 1.0, float(highlight_top_in))
        top_out = float(highlight_top_out)
        slope_top = max(0.05, float(highlight_top_slope))
        span_in = top_in - knee
        span_out = max(1.0, top_out - knee)
        power = min(3.0, max(0.5, slope_top * span_in / span_out))
        amp = span_out / (span_in ** power)
        above = np.maximum(y - knee, 0.0)
        out_y = np.where(y > knee, knee + amp * np.power(above, power), out_y)
    factor = np.divide(out_y, y, out=np.ones_like(y), where=y > 0)
    out = np.clip(np.rint(arr * factor[:, :, None]), 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGB")


def _render_nasa_raster(spec: dict, size: tuple[int, int]):
    raster_path = str(spec.get("raster_path", ""))
    raster_image = spec.get("raster_image")
    if raster_image is None and (not raster_path or not os.path.isfile(raster_path)):
        raise FileNotFoundError(f"satellite raster asset missing: {raster_path or '<unset>'}")
    if raster_image is not None and not isinstance(raster_image, Image.Image):
        raise MapSpecError("raster_image must be a PIL Image supplied by the tile readiness engine")
    provenance = dict(spec.get("provenance") or {})
    required = [key for key in ("source_url", "credit_line", "sha256") if not provenance.get(key)]
    if required:
        raise MapSpecError(f"NASA raster provenance missing: {required}")
    framing = _validate_world_framing(spec.get("framing") or {
        "lon_min": -180, "lon_max": 180, "lat_min": -90, "lat_max": 90,
    })
    projection = str(spec.get("projection", "equirectangular")).lower()
    if projection not in ("equirectangular", "globe"):
        raise MapSpecError(
            "NASA raster projection must be equirectangular or globe; "
            "terrain_3d was removed because this pipeline renders sourced satellite imagery only"
        )
    if projection == "globe":
        unsupported = [name for name in ("routes", "control_zones", "front_lines",
                                          "territory_spreads", "military_assets")
                       if spec.get(name)]
        if unsupported:
            raise MapSpecError(f"globe projection does not accept flat overlays: {unsupported}")
        if raster_image is not None:
            raise MapSpecError("globe projection requires an authorized global raster asset")
        image = _render_nasa_globe(raster_path, spec, size).convert("RGB")
    else:
        framing = _fit_framing_aspect(framing, size)
        if raster_image is not None:
            if raster_image.size != size:
                raise MapSpecError(
                    f"tile viewport size {raster_image.size} does not match render canvas {size}"
                )
            image = raster_image.convert("RGB")
        else:
            image = _crop_equirectangular(raster_path, framing, size, spec.get("raster_bounds"))
    grade = dict(spec.get("grade") or {})
    if grade:
        # VEBAY 8.4 edit study (P0-5): grade profile "vary" — brighter,
        # near-neutral grade matching the reference format. Explicit keys
        # in the episode grade win over these setdefaults.
        if str(grade.get("profile", "")).lower() == "vary":
            grade.setdefault("saturation", 1.02)
            # VEBAY 8.5 fix round 4 (GPT audit R4): contrast/brightness
            # MUST stay 1.0 for vary. Measured on the frame-210 crop:
            # contrast 1.06 + brightness 1.09 clipped ALL bright ice to
            # pure 255 BEFORE the tone map ran (inner-ice ROI std 3.06
            # -> 0.00, 1 level), so no tone curve could restore texture.
            # The tone map below now carries highlight handling; C/B
            # after it re-clip the tone-mapped highlights (measured:
            # reordered variants with C/B after the tone map pushed the
            # ice back to 244-255). Do not re-enable without re-measuring
            # the inner-ice ROI (frame 210, 250x220 window at x340/y450).
            grade.setdefault("contrast", 1.0)
            grade.setdefault("brightness", 1.0)
            grade.setdefault("ocean_teal", 0.6)
            # VEBAY 8.5 fix round 2 (GPT audit R2): gentle exposure
            # normalization for the January raster (see _tone_map).
            # Fix round 4 replaced the linear highlight shoulder
            # (tone_highlight_comp) with a convex power shoulder
            # (tone_highlight_top_out / tone_highlight_top_slope):
            # the linear shoulder was not the main killer — the C/B
            # pre-clip was — but the convex form preserves local slope
            # at the top of the ice range (0.85 at Y=243) instead of
            # compressing it to ~0.3, which is what the inner-ice ROI
            # needs. The brightest snow frames will still read ~110
            # mean luma; that is a content limit, not a grade bug.
            grade.setdefault("tone_shadow_lift", 1.5)
            grade.setdefault("tone_highlight_top_out", 215.0)
            grade.setdefault("tone_highlight_top_slope", 0.85)
        gamma = float(grade.get("shadow_gamma", 1.0))
        if abs(gamma - 1.0) > .001:
            lut = [max(0, min(255, round(255 * ((value / 255) ** gamma))))
                   for value in range(256)]
            image = image.point(lut * 3)
        image = ImageEnhance.Color(image).enhance(float(grade.get("saturation", .82)))
        image = ImageEnhance.Contrast(image).enhance(float(grade.get("contrast", 1.12)))
        image = ImageEnhance.Brightness(image).enhance(float(grade.get("brightness", .82)))
        # VEBAY 8.5 W-C: teal 0.6 stays the preset, but the effective
        # strength adapts to the source image (NASA raster vs other
        # tiles). "ocean_teal_mode": "fixed" reproduces the old behaviour.
        teal_strength = float(grade.get("ocean_teal", 0) or 0)
        teal_mode = str(grade.get("ocean_teal_mode", "adaptive")).lower()
        if teal_strength > 0 and teal_mode != "fixed":
            teal_strength = _adaptive_teal_strength(image, teal_strength)
        image = _teal_ocean(image, teal_strength)
        # VEBAY 8.5 fix round 2: exposure normalization AFTER teal (the
        # multiplicative lift scales B-G magnitude, so teal runs first
        # with its raised target). Non-"vary" grades default to 0 = no-op.
        # Fix round 4: the linear highlight shoulder (tone_highlight_comp)
        # was replaced by a convex power shoulder (tone_highlight_top_out
        # / tone_highlight_top_slope) — see _tone_map. The old comp key
        # is no longer read.
        tone_lift = float(grade.get("tone_shadow_lift", 0) or 0)
        tone_top_out = grade.get("tone_highlight_top_out")
        tone_top_slope = float(grade.get("tone_highlight_top_slope", 0.85) or 0.85)
        if tone_lift > 0 or tone_top_out is not None:
            image = _tone_map(image, tone_lift,
                              None if tone_top_out is None else float(tone_top_out),
                              tone_top_slope)
    else:
        teal_strength = 0.0
    canvas = image.convert("RGBA")

    # VEBAY 8.4: camera tilt (pitch 2-55 deg). Read once here; the warp is
    # applied after the full flat composite so every layer shares one camera
    # transform. Flat clip-art military vehicles are skipped when tilted
    # (they cannot be projected and shear visibly).
    camera = spec.get("camera") or {}
    pitch = float(camera.get("pitch", spec.get("pitch", 0)) or 0)

    countries_drawn = []
    if projection == "equirectangular":
        countries_drawn = _draw_country_layer(canvas, spec, framing, size)
    # VEBAY 8.5/9.0 fix (P0-4, minimal smart layout): screen rects of the
    # flags drawn this frame, for marker cards and number cards to avoid.
    # "emblem_box" (flag centre for fill/cover, fitted rect for contain)
    # is what cards must not cover; "box" is the full flag footprint.
    flag_boxes = [{"iso": str(entry.get("adm0_a3", "")),
                   "box": entry.get("flag_box"),
                   "emblem_box": entry.get("flag_emblem_box"),
                   "mode": entry.get("flag_scale_mode")}
                  for entry in countries_drawn if entry.get("flag_box")]
    measurement_reports = (_draw_geographic_measurements(canvas, spec, framing, size)
                           if projection == "equirectangular" else [])

    zones = spec.get("control_zones") or []
    zone_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    zone_draw = ImageDraw.Draw(zone_layer)
    for zone in zones:
        points = [_raster_project(point[0], point[1], framing, size) for point in zone.get("polygon", [])]
        if len(points) < 3:
            raise MapSpecError(f"control zone {zone.get('id', '')} needs at least three points")
        color = tuple(zone.get("color", (220, 56, 48)))
        progress = max(0.0, min(1.0, float(zone.get("progress_t", 1))))
        zone_draw.polygon(points, fill=color + (round(float(zone.get("alpha", 72)) * progress),),
                          outline=color + (round(220 * progress),), width=max(2, size[1] // 260))
    canvas.alpha_composite(zone_layer)

    spread_reports = []
    for spread in spec.get("territory_spreads") or []:
        canvas.alpha_composite(_territory_spread_layer(size, spread, framing))
        spread_reports.append({
            "id": spread.get("id", ""),
            "progress_t": round(float(spread.get("progress_t", 0)), 4),
            "fact_status": spread.get("fact_status"),
        })

    draw = ImageDraw.Draw(canvas, "RGBA")
    route_reports = []
    route_label_boxes: list[tuple[float, float, float, float]] = []
    routes = list(spec.get("routes") or [])
    if spec.get("route"):
        routes.insert(0, spec["route"])
    for index, route in enumerate(routes):
        points = [(float(point[0]), float(point[1])) for point in route.get("points", [])]
        if len(points) < 2:
            raise MapSpecError(f"war-map route {route.get('id', index)} needs at least two points")
        authored_points = list(points)
        if route.get("smooth", True):
            points = _catmull_rom_route(points, int(route.get("smooth_samples", 18)))
        progress = _resolve_progress(route)
        # VEBAY 8.5 W-C: absolute reveal — when the route carries
        # reveal_seconds (+ a shot clock), the reveal runs 2-6 s in real
        # time instead of stretching over the whole shot (Vary §4.3).
        progress = _absolute_reveal_progress(route, progress)
        # VEBAY 8.5 W-C: every route resolves its visual style from the
        # content table (engine/content_visual_rules.py). Explicit keys
        # on the route win over the table; with no content_type the
        # fallback is the plain Vary-style line (no arrowhead, no pulse).
        route_style = resolve_route_style(
            route.get("content_type"),
            {"distance_km": route.get("distance_km"),
             "mover_kind": route.get("icon_mover_kind")})
        traveled = _route_points_up_to(points, progress)
        projected_full = [_raster_project(lon, lat, framing, size) for lon, lat in points]
        projected = [_raster_project(lon, lat, framing, size) for lon, lat in traveled]
        color = tuple(route.get("color", (255, 83, 55)))
        width = max(3, int(route.get("width", size[1] * .008)))
        faint = color + (int(route.get("untraveled_alpha", 52)),)
        if progress > 0 or route.get("show_plan", False):
            draw.line(projected_full, fill=faint, width=max(2, width // 2), joint="curve")
        route_type = str(route.get("type", "advance"))
        route_layer = Image.new("RGBA", size, (0, 0, 0, 0))
        route_draw = ImageDraw.Draw(route_layer, "RGBA")
        glow_layer = Image.new("RGBA", size, (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow_layer, "RGBA")
        width_values = [float(value) for value in route.get("width_values") or []]
        sampled_widths = _resample_values(width_values, len(points))
        route_pattern = str(route.get("pattern", route_style.get("pattern", "solid"))).lower()
        # Resolved style defaults, defined before the travelled-length
        # branch so the route report stays valid when progress is 0
        # (projected then has a single point and the branch is skipped).
        glow_profile = str(route.get("glow_profile", route_style.get("glow_profile", "subtle")))
        arrow_enabled = bool(route.get("arrowhead", route_style.get("arrowhead", False)))
        moving_arrows = int(route.get("moving_arrows", route_style.get("moving_arrows", 0) or 0))
        mover_spec = route.get("icon_mover", route_style.get("icon_mover"))
        mover_kind = ""
        if isinstance(mover_spec, dict):
            mover_kind = str(mover_spec.get("kind", "")).strip().lower()
        elif mover_spec:
            mover_kind = str(mover_spec).strip().lower()
        if mover_kind and mover_kind not in ("aircraft", "ship", "vehicle", "pin"):
            raise MapSpecError(
                f"route icon mover kind must be aircraft/ship/vehicle/pin, got {mover_kind!r}")
        if "flow_pulses" in route:
            pulse_count = max(0, min(5, int(route["flow_pulses"])))
        elif mover_kind:
            pulse_count = 0
        else:
            pulse_count = max(0, min(5, int(route_style.get("flow_pulses", 0) or 0)))
        # Route-head marker position for the QA report (None when the
        # travelled line has fewer than 2 points and nothing is drawn).
        head_pos = None
        head_clamped = False
        if len(projected) >= 2:
            if route_type == "supply":
                _draw_dashed(route_draw, projected, color + (240,), width, width * 2.5, width * 1.5)
            elif route_type in {"pipeline", "shipping", "transport"}:
                # Infrastructure routes read as flow rather than attack. A
                # narrow double core preserves the satellite image and avoids
                # reusing military arrow styling for geography stories.
                route_draw.line(projected, fill=(2, 9, 16, 235), width=width + max(2, width // 2), joint="curve")
                route_draw.line(projected, fill=color + (248,), width=width, joint="curve")
            elif sampled_widths:
                low, high = min(sampled_widths), max(sampled_widths)
                min_width = max(3, int(size[1] * float(route.get("width_min_ratio", .0035))))
                max_width = max(min_width + 1, int(size[1] * float(route.get("width_max_ratio", .020))))
                for segment in range(1, len(projected)):
                    value = sampled_widths[min(segment, len(sampled_widths) - 1)]
                    normalized = (value - low) / max(1e-9, high - low)
                    segment_width = round(min_width + normalized * (max_width - min_width))
                    route_draw.line((projected[segment - 1], projected[segment]),
                                    fill=color + (245,), width=segment_width)
            elif route_pattern == "dashed":
                # Vary §4.2: dash = long journey (dash 6-10px / gap 4-8px
                # at 360p, scaled here by line width).
                _draw_dashed(route_draw, projected, color + (240,), width, width * 2.5, width * 1.5)
            elif route_pattern == "dotted":
                # Vary §4.2: dot = measurement / short connection
                # (dot ~2px / gap 3-4px at 360p, scaled by line width).
                _draw_dashed(route_draw, projected, color + (240,), width,
                             max(2, width * 0.4), max(3, width * 0.7))
            else:
                route_draw.line(projected, fill=color + (245,), width=width, joint="curve")
            head_width = width
            if sampled_widths:
                low, high = min(sampled_widths), max(sampled_widths)
                value = sampled_widths[min(len(projected) - 1, len(sampled_widths) - 1)]
                normalized = (value - low) / max(1e-9, high - low)
                head_width = round(size[1] * (.004 + normalized * .012))
            if glow_profile != "none":
                if glow_profile == "cinematic":
                    # VEBAY 8.4 (slice 2): sharp core + soft outer halo.
                    # Controlled cinematic glow, not neon overload.
                    glow_draw.line(projected, fill=color + (60,),
                                   width=max(width * 5, width + 16), joint="curve")
                    glow_alpha, glow_width = 150, max(width * 3, width + 10)
                elif glow_profile == "vary":
                    # VEBAY 8.5 W-C: one thin halo, as measured in Vary
                    # (§4: a single 1-2px halo layer, not a neon glow).
                    glow_alpha, glow_width = 70, width + max(4, width // 2)
                else:
                    glow_alpha = 76 if glow_profile == "subtle" else 120
                    glow_width = max(width * 3, width + 8)
                glow_draw.line(projected, fill=color + (glow_alpha,),
                               width=glow_width, joint="curve")
            # VEBAY 8.5 W-C: arrowheads follow the content table, not a
            # global default. Vary never draws them (endpoint = icon/dot),
            # but history / transport / migration / war / flow need the
            # direction to be readable — the table turns them on there and
            # only there. An explicit "arrowhead" key on the route wins.
            # When an icon mover rides the route, the icon itself marks
            # the head — drawing the terminal arrowhead under it as well
            # merges the two into one blob (seen on frame 73 of the W-C
            # test render). Moving arrows still show the direction.
            if arrow_enabled and not mover_kind:
                _draw_arrowhead(route_draw, projected[-2], projected[-1], color + (255,), head_width * 2.5)
            # VEBAY 8.5 W-C: animated directional arrows — arrowheads that
            # travel along the travelled line with the pulse phase, so the
            # direction of movement is visible mid-route, not only at the tip.
            pulse_phase = float(route.get("pulse_phase", progress)) % 1.0
            if moving_arrows > 0 and len(projected_full) >= 2:
                for arrow_index in range(moving_arrows):
                    arrow_fraction = (pulse_phase + arrow_index / max(1, moving_arrows)) % 1.0
                    if arrow_fraction <= 0.0 or arrow_fraction > progress:
                        continue
                    ax, ay = _point_on_polyline(projected_full, arrow_fraction)
                    bx, by = _point_on_polyline(projected_full, max(0.0, arrow_fraction - 0.01))
                    _draw_arrowhead(route_draw, (bx, by), (ax, ay), color + (255,), head_width * 2.0)
            head_pos = None
            if route.get("head_marker", route_type not in {"pipeline"}):
                radius = max(6, head_width * 1.15)
                raw_head = projected[-1]
                head_clamped = not (0.0 <= raw_head[0] < size[0]
                                    and 0.0 <= raw_head[1] < size[1])
                head_pos = _visible_route_head(projected, size, radius)
                if head_pos is not None:
                    route_draw.ellipse((head_pos[0] - radius, head_pos[1] - radius,
                                        head_pos[0] + radius, head_pos[1] + radius),
                                       fill=color + (235,), outline=(255, 255, 255, 245),
                                       width=max(2, round(radius * .22)))
            # VEBAY 8.5 W-C: flow pulses follow the content table. An
            # icon mover replaces the pulse dots (Vary: a meaningful icon
            # travels the route, not a glowing dot) unless the route
            # explicitly sets flow_pulses. pulse_count was resolved with
            # the style defaults above.
            for pulse_index in range(pulse_count):
                route_fraction = (pulse_phase + pulse_index / max(1, pulse_count)) % 1.0
                if route_fraction > progress:
                    continue
                px, py = _point_on_polyline(projected_full, route_fraction)
                radius = max(4, width * .72)
                glow_draw.ellipse((px - radius * 2.5, py - radius * 2.5,
                                   px + radius * 2.5, py + radius * 2.5),
                                  fill=color + (90,))
                route_draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                                   fill=(255, 252, 226, 255), outline=color + (255,),
                                   width=max(2, width // 3))
            # VEBAY 8.5 W-C (P1-8): route icon mover — a procedural
            # pictogram (aircraft / ship / vehicle / pin) rides at the
            # reveal head, rotated to the route tangent, instead of a
            # pulse dot. No downloaded asset, no clip-art military icon.
            if mover_kind and progress > 0:
                hx, hy = _point_on_polyline(projected_full, progress)
                tx, ty = _point_on_polyline(projected_full, max(0.0, progress - 0.02))
                head_angle = math.degrees(math.atan2(hy - ty, hx - tx))
                _draw_route_icon(route_layer, (hx, hy), head_angle, mover_kind,
                                 max(26, round(size[1] * 0.04)), color)
            if glow_layer.getbbox():
                canvas.alpha_composite(glow_layer.filter(
                    ImageFilter.GaussianBlur(max(2, width * (1.25 if glow_profile in ("subtle", "vary") else 1.8)))))
            _draw_route_endpoint(route_draw, projected_full[0], str(route.get("start_label", "")),
                                 color, width, size, end=False,
                                 label_offset=tuple(route.get("start_label_offset", (0, 0))),
                                 occupied=route_label_boxes)
            if progress >= .94:
                _draw_route_endpoint(route_draw, projected_full[-1], str(route.get("end_label", "")),
                                     color, width, size, end=True,
                                     label_offset=tuple(route.get("end_label_offset", (0, 0))),
                                     occupied=route_label_boxes)
            canvas.alpha_composite(route_layer)
            draw = ImageDraw.Draw(canvas, "RGBA")
            disclosure = str(route.get("disclosure_label", "")).strip()
            if disclosure:
                face = _load_font(max(16, size[0] // 50))
                box = draw.textbbox((0, 0), disclosure, font=face)
                tw, th = box[2] - box[0], box[3] - box[1]
                # Disclosure is editorial metadata, not route geometry. Keep
                # it in a stable safe-zone band so it never obscures the path,
                # endpoints or geographic labels as camera framing changes.
                tx = max(8, min(size[0] - tw - 18, (size[0] - tw) / 2))
                ty = max(8, min(size[1] - th - 18, size[1] * .78))
                draw.rounded_rectangle((tx - 7, ty - 4, tx + tw + 8, ty + th + 6),
                                       radius=6, fill=(3, 9, 16, 210))
                draw.text((tx, ty), disclosure, font=face,
                          fill=(238, 231, 205, 245))
        route_reports.append({"id": route.get("id", f"route_{index}"), "type": route_type,
                              "progress_t": round(progress, 4),
                              "schematic": bool(route.get("schematic", True)),
                              "fact_status": route.get("fact_status"),
                              "content_type": route_style.get("content_type"),
                              "content_fallback": bool(route_style.get("fallback")),
                              "glow_profile": glow_profile,
                              "flow_pulses": pulse_count,
                              "arrowhead": arrow_enabled,
                              "terminal_arrowhead_drawn": bool(arrow_enabled and not mover_kind),
                              "moving_arrows": moving_arrows,
                              "icon_mover": mover_kind or None,
                              "pattern": route_pattern,
                              "reveal_seconds": route.get("reveal_seconds"),
                              "endpoints_labelled": bool(route.get("start_label") or route.get("end_label")),
                              "smooth": bool(route.get("smooth", True)),
                              "authored_points": len(authored_points),
                              "render_points": len(points),
                              # VEBAY 8.5 fix round 5 (GPT audit P1): head
                              # marker position actually drawn (None when
                              # nothing is on screen to attach it to) and
                              # whether the true reveal head was off-canvas
                              # and had to be anchored at the frame edge.
                              "head_xy": ([round(head_pos[0], 1), round(head_pos[1], 1)]
                                          if head_pos is not None else None),
                              "head_clamped_to_frame": bool(head_clamped)})

    front_reports = []
    for index, front in enumerate(spec.get("front_lines") or []):
        world_points = [(float(point[0]), float(point[1])) for point in front.get("points", [])]
        if len(world_points) < 2:
            raise MapSpecError(f"front line {front.get('id', index)} needs at least two points")
        progress = max(0.0, min(1.0, float(front.get("progress_t", 1))))
        traveled = _route_points_up_to(world_points, progress)
        points = [_raster_project(point[0], point[1], framing, size) for point in traveled]
        color = tuple(front.get("color", (255, 218, 100))) + (235,)
        width = max(2, int(front.get("width", size[1] * .006)))
        if len(points) >= 2:
            _draw_dashed(draw, points, color, width, width * 2, width * 1.2)
        front_reports.append({"id": front.get("id", f"front_{index}"),
                              "progress_t": round(progress, 4)})

    event_reports = []
    for index, event in enumerate(spec.get("events") or []):
        progress = max(0.0, min(1.0, float(event.get("progress_t", 1))))
        if progress <= 0:
            continue
        x, y = _raster_project(float(event["lon"]), float(event["lat"]), framing, size)
        # VEBAY 8.5/9.0 fix (missile round, smart layout): cull events
        # whose centre left the framing — a reticle sliding in from the
        # frame edge is geography noise, not a marker.
        if not (0 <= x < size[0] and 0 <= y < size[1]):
            continue
        color = tuple(event.get("color", (255, 190, 65)))
        pulse = max(0.0, min(1.0, float(event.get("pulse_phase", progress))))
        base_radius = max(8, size[1] * float(event.get("radius", .035)))
        # VEBAY 8.5/9.0 fix (GPT audit P1(f)): no radar reticle for
        # non-movement content (area comparison / discovery) — a soft dot
        # only. Movement content keeps the rings + crosshair.
        if str(event.get("content_type", "")).strip().lower() in EVENT_RETICLE_OFF_TYPES:
            dot_r = max(3, size[1] // 240)
            draw.ellipse((x - dot_r, y - dot_r, x + dot_r, y + dot_r),
                         fill=color + (230,))
            event_reports.append(event.get("id", f"event_{index}"))
            continue
        for ring in range(max(1, int(event.get("rings", 3)))):
            phase = (pulse + ring / max(1, int(event.get("rings", 3)))) % 1.0
            radius = base_radius * (.45 + 1.35 * phase)
            draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                         outline=color + (round(230 * (1 - phase)),),
                         width=max(2, size[1] // 280))
        radius = base_radius * (.75 + pulse * .45)
        for ray in range(8):
            angle = ray * math.tau / 8
            draw.line((x + math.cos(angle) * radius * .28, y + math.sin(angle) * radius * .28,
                       x + math.cos(angle) * radius, y + math.sin(angle) * radius),
                      fill=color + (220,), width=max(2, size[1] // 300))
        event_reports.append(event.get("id", f"event_{index}"))

    # VEBAY 8.4: clip-art military vehicles are flat top-down drawings. They
    # are skipped on a tilted camera (pitch > 0) because they cannot be
    # projected and shear visibly; use routes/arrows/pulses instead.
    asset_reports = _draw_military_assets(
        canvas, list(spec.get("military_assets") or []), framing, size,
    ) if projection == "equirectangular" and pitch <= 0.001 else []

    labels_drawn = []
    card_markers = []
    marker_cards_report = []
    # Phone-safe labels should remain readable without becoming headline-sized
    # on a portrait map. Scale primarily with width, not the tall 9:16 axis.
    label_font = _load_font(max(28, size[0] // 20), bold=True)
    for marker in spec.get("markers") or []:
        reveal = max(0.0, min(1.0, float(marker.get("reveal_t", 1.0))))
        if reveal <= 0:
            continue
        x, y = _raster_project(float(marker["lon"]), float(marker["lat"]), framing, size)
        # VEBAY 8.5/9.0 fix (missile round, smart layout): HIDE the whole
        # marker when its anchor left the framing. The old code clamped the
        # card into the frame, so MOSKVA floated over the Baltic Sea /
        # Greenland — wrong geography — and onto the flag edge.
        if not (0 <= x < size[0] and 0 <= y < size[1]):
            continue
        # VEBAY 8.4 (slice 2): card markers get the glass card, drawn after
        # the tilt warp (projected through the same homography). Skip the
        # inline pin here; _draw_glass_marker draws its own pin + card.
        if marker.get("card"):
            card_markers.append((x, y, marker))
            continue
        pin_t = _smooth((reveal - .12) / .55)
        label_t = _smooth((reveal - .52) / .40)
        radius = max(2, round(max(5, size[1] // 94) * (.24 + .76 * pin_t)))
        color = tuple(marker.get("color", (255, 214, 88)))
        # EP_061 (episode-local, this copy only): marker opacity — ghost
        # markers render semi-transparent, fade_out ramps it to 0.
        op = max(0.0, min(1.0, float(marker.get("opacity", 1.0))))
        # VEBAY 8.5/9.0 fix (missile round): NO radar ring on the pin —
        # the expanding ring is gone from glass markers too; the pin +
        # stem + label carry the marker.
        stem = radius * 2.2 * pin_t
        pictogram = str(marker.get("pictogram", "")).strip().lower()
        label_only = bool(marker.get("label_only", False))
        if label_only:
            # EP_061 v3 P1-3: label pill only, no pin — e.g. LỰC LƯỢNG GIẢ
            # beside the ghost formation (the formation itself is the icon).
            pass
        elif pictogram:
            # EP_061 v3 P1-1/P1-2: vector pictogram replaces the generic
            # circle pin — the pin IS the pictogram, so no stem either.
            _draw_pictogram(canvas, x, y, pictogram, color,
                            max(56, size[1] // 26), max(56, size[1] // 26),
                            alpha=pin_t * op)
        else:
            draw.line((x, y - stem, x, y - radius * .25),
                      fill=color + (round(220 * pin_t * op),), width=max(2, radius // 3))
            if str(marker.get("style", "")).lower() == "ghost":
                # EP_061: outline-only pin — the "not really there" army.
                draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                             outline=color + (round(235 * pin_t * op),),
                             width=max(2, radius // 2))
            else:
                draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                             fill=color + (round(255 * pin_t * op),), outline=(255, 255, 255, round(245 * pin_t * op)),
                             width=max(1, radius // 3))
        if marker.get("wave_rings") and not label_only:
            # EP_061 S04: expanding sound-wave rings from a speaker/radio
            # pin — a concept illustration of sonic deception, NOT a radar
            # reticle (only markers that opt in draw rings; two thin rings,
            # fading as they expand). Driven by pulse_phase from the layer.
            phase = float(marker.get("pulse_phase", 0.0))
            for k in range(2):
                p = (phase + k * 0.5) % 1.0
                rr = radius * (2.5 + p * 9.0)
                aa = round(190 * (1.0 - p) * pin_t * op)
                if aa > 4:
                    draw.ellipse((x - rr, y - rr, x + rr, y + rr),
                                 outline=color + (aa,), width=max(2, radius // 3))
        label = str(marker.get("label", "")).strip()
        if label and label_t > 0 and float(marker.get("label_alpha", 1.0)) > .05:
            if pictogram or label_only:
                # EP_061 v3: the pictogram / formation is the anchor — no
                # leader line crossing the icon; the pill sits at the
                # explicit label_offset, clear of the pictogram.
                offset = marker.get("label_offset", [0, 0])
                _draw_map_label(draw, x + float(offset[0]), y + float(offset[1]), label.upper(),
                                label_font, tuple(marker.get("label_color", (245, 248, 250))), size,
                                anchor=None, opacity=label_t * op)
            else:
                default_x = radius * (3.0 if x < size[0] * .58 else -3.0)
                offset = marker.get("label_offset", [default_x, -radius * 3.0])
                _draw_map_label(draw, x + float(offset[0]), y + float(offset[1]), label.upper(),
                                label_font, tuple(marker.get("label_color", (245, 248, 250))), size,
                                anchor=(x, y - stem), opacity=label_t * op)
            labels_drawn.append(label)

    attribution = (str(spec.get("attribution") or provenance["credit_line"]).strip()
                   if spec.get("draw_attribution", True) else "")

    # VEBAY 8.4 edit study (§13): vignette is parameterised (default 0.35,
    # was an unconditional full-strength shade). 0 disables it entirely.
    vignette_strength = float(spec.get("vignette_strength", 0.35))
    if vignette_strength > 0:
        vignette = Image.new("L", size, 0)
        vignette_draw = ImageDraw.Draw(vignette)
        margin = max(20, size[1] // 12)
        vignette_draw.rounded_rectangle((margin, margin, size[0] - margin, size[1] - margin),
                                        radius=margin, fill=210)
        vignette = vignette.filter(ImageFilter.GaussianBlur(margin * 1.8))
        shade_alpha = round(100 * max(0.0, min(1.0, vignette_strength)))
        shade = Image.new("RGBA", size, (0, 4, 12, shade_alpha))
        shade.putalpha(vignette.point(lambda value: shade_alpha - round(value * shade_alpha / 255)))
        canvas.alpha_composite(shade)

    # VEBAY 8.4: camera tilt. Warp the fully composited flat frame with the
    # existing perspective homography so raster, borders, routes, spreads and
    # pins all share one camera transform and nothing slides off the map.
    tilt_H = None
    if pitch > 0.001:
        tilt_H, _coeffs, _top_y = _compute_perspective_matrices(size[0], size[1], pitch)
        if _coeffs is not None:
            canvas = canvas.transform(size, Image.PERSPECTIVE, _coeffs,
                                      Image.BICUBIC, fillcolor=(4, 10, 22, 255))
            canvas = _apply_atmospheric_horizon(canvas, size, _top_y)
        else:
            tilt_H = None

    # VEBAY 8.4 (slice 2): glass cards and the attribution are drawn AFTER
    # the warp so text stays crisp and un-sheared. Card markers are projected
    # through the same homography as the map.
    # VEBAY 8.5/9.0 fix (P0-4): flag emblem boxes for cards to avoid.
    # They are pre-warp coordinates; identical to screen coordinates at
    # pitch 0, approximate under tilt (full perspective-aware layout is
    # Wave-2).
    flag_avoid_boxes = [entry.get("emblem_box") or entry.get("box")
                        for entry in flag_boxes]
    for _mx, _my, _marker in card_markers:
        _px, _py = _project_point_perspective(_mx, _my, tilt_H)
        # VEBAY 8.5/9.0 fix (missile round): cull the card when the anchor
        # left the framing after the warp too — a card clamped to the edge
        # is the MOSKVA-over-the-Baltic bug.
        if not (0 <= _px < size[0] and 0 <= _py < size[1]):
            continue
        _cx0, _cy0, _cx1, _cy1, _title = _draw_glass_marker(
            canvas, _px, _py, _marker, size, ground_tilt=pitch > 0.001,
            opacity=float(_marker.get("opacity", 1.0)),
            avoid_boxes=flag_avoid_boxes)
        if _title:
            labels_drawn.append(_title)
            marker_cards_report.append({
                "label": _title,
                "box": [round(_cx0), round(_cy0), round(_cx1), round(_cy1)],
            })
    if attribution:
        _draw = ImageDraw.Draw(canvas, "RGBA")
        small = _load_font(max(18, size[1] // 120), bold=False)
        text = f"Source: {attribution}"
        _draw.text((12, size[1] - max(24, size[1] // 24)), text, font=small,
                   fill=(242, 246, 250, 220), stroke_width=2, stroke_fill=(5, 10, 16, 220))

    return canvas.convert("RGB"), {
        "mode": "satellite_raster",
        "render_source": "PIL raster compositor",
        "blender_map_geometry": False,
        "projection": projection,
        "pitch": pitch,
        "raster_path": os.path.abspath(raster_path) if raster_path else None,
        "dataset": provenance,
        "framing": framing,
        "size": list(size),
        "routes": route_reports,
        "control_zones": [{"id": zone.get("id", ""),
                           "progress_t": round(float(zone.get("progress_t", 1)), 4)} for zone in zones],
        "countries_drawn": countries_drawn,
        "flag_boxes": flag_boxes,
        "marker_cards": marker_cards_report,
        "territory_spreads": spread_reports,
        "military_assets": asset_reports,
        "front_lines": front_reports,
        "events": event_reports,
        "labels_drawn": labels_drawn,
        "measurements": measurement_reports,
        "attribution": attribution,
        "ocean_teal_effective": round(float(teal_strength), 3),
        "rectangular_cards": False,
    }


def render_map(map_spec: dict):
    """Render a map frame from real polygon data.

    Returns ``(PIL Image, MapReport dict)``. Raises
    ``MissingHistoricalMapData`` for historical mode without a
    verified dataset, and ``MapSpecError`` for malformed specs.
    The report always carries dataset provenance, the boundary
    note, regions/labels drawn, and route schematic status."""
    spec = dict(map_spec or {})
    mode = str(spec.get("mode", "")).lower()
    if mode not in ("modern", "historical", "supplied", "nasa_raster"):
        raise MapSpecError(
            f"mode must be 'modern', 'historical', 'supplied' or 'nasa_raster', "
            f"got {spec.get('mode')!r}")
    size = tuple(spec.get("size", (1920, 1080)))
    if len(size) != 2 or min(size) <= 0:
        raise MapSpecError("size must contain two positive integers")
    size = (int(size[0]), int(size[1]))
    if mode == "nasa_raster":
        return _render_nasa_raster(spec, size)
    style = dict(spec.get("style") or {})
    land = tuple(style.get("land", (214, 206, 184)))
    water = tuple(style.get("water", (168, 196, 220)))
    border = tuple(style.get("border", (60, 60, 58)))
    label_color = tuple(style.get("label_color", (30, 30, 30)))

    features, provenance, boundary_note = [], {}, ""
    if mode == "modern":
        entry = DATASETS["natural_earth_110m_europe"]
        data = load_dataset("natural_earth_110m_europe")
        features = data.get("features", [])
        provenance = dict(data.get("provenance") or {})
        provenance.setdefault("dataset", entry["name"])
        provenance.setdefault("source_url", entry["source_url"])
        provenance.setdefault("license", entry["license"])
        boundary_note = MODERN_BOUNDARY_NOTE
    elif mode == "historical":
        dataset_path = spec.get("dataset_path")
        dataset_ref = spec.get("dataset_ref")
        data = None
        if dataset_path and os.path.exists(dataset_path):
            data = load_dataset(dataset_path=dataset_path)
        elif dataset_ref:
            entry = DATASETS.get(dataset_ref)
            if entry is not None and entry["file"]:
                data = load_dataset(dataset_ref)
        if data is None:
            candidates = "; ".join(
                f"{e['name']} ({e['license']}, {e['source_url']})"
                for key, e in DATASETS.items()
                if e["coverage"] == "historical")
            raise MissingHistoricalMapData(
                "No verified historical-border dataset is available "
                f"for year {spec.get('year')!r}. Known candidates: "
                f"{candidates}. To render historical mode, supply "
                "dataset_path pointing at a verified GeoJSON snapshot "
                "plus a provenance dict {dataset, source_url, license, "
                "date} and a recorded license decision. Refusing to "
                "render modern boundaries as historical.")
        features = data.get("features", [])
        provenance = dict(spec.get("provenance") or
                          data.get("provenance") or {})
        if not provenance.get("license"):
            provenance["license"] = "caller-supplied, unverified"
        boundary_note = (
            f"historical boundaries, year {spec.get('year')}, "
            f"source: {provenance.get('dataset', 'caller-supplied')}")
    else:  # supplied
        if spec.get("geojson"):
            data = spec["geojson"]
            if isinstance(data, str):
                data = json.loads(data)
            features = data.get("features", [])
            provenance = dict(spec.get("provenance") or
                              data.get("provenance") or {})
        elif spec.get("svg_paths"):
            features = parse_svg_paths(spec["svg_paths"])
            provenance = dict(spec.get("provenance") or {})
        else:
            raise MapSpecError(
                "supplied mode needs 'geojson' or 'svg_paths'")
        if not provenance.get("license"):
            provenance["license"] = "caller-supplied, unverified"
        boundary_note = provenance.get(
            "boundary_note", "caller-supplied geometry")

    if not features:
        raise MapSpecError("no polygon features to draw")

    highlight = {}
    for entry in spec.get("highlight") or []:
        name = entry.get("region", "")
        highlight[name.lower()] = {
            "color": tuple(entry.get("color", (232, 180, 90))),
            "label": entry.get("label", name),
        }

    # Framing: explicit bounds win; "auto" fits all features;
    # "highlights" (RicksClips loop round 1, D3) centres a tighter
    # window on the highlighted regions so consecutive map shots
    # can alternate full/tight framings by cut. The tight window
    # derives from ``base_framing`` (the framing that would
    # otherwise apply) or the auto framing when none is given.
    # With no matching highlight the base framing applies and the
    # report says so.
    requested = spec.get("framing") or "auto"
    framing_mode = "explicit"
    if requested == "highlights":
        base = spec.get("base_framing")
        if base is None:
            base = _auto_framing(features)
            base_mode = "auto"
        else:
            base = dict(base)
            base_mode = "explicit"
        framing, _matched = _highlight_framing(features, highlight,
                                               base)
        if _matched:
            framing_mode = "highlights"
        else:
            framing, framing_mode = base, base_mode
    elif requested == "auto":
        framing = _auto_framing(features)
        framing_mode = "auto"
    else:
        framing = dict(requested)
        for key in ("lon_min", "lon_max", "lat_min", "lat_max"):
            if key not in framing:
                raise MapSpecError(f"framing missing {key}")

    img = Image.new("RGB", size, water)
    draw = ImageDraw.Draw(img)
    regions_drawn = []
    centroids = {}
    best_rings = {}
    highlight_matched = set()
    for feat in features:
        props = feat.get("properties") or {}
        name = str(props.get("NAME", props.get("name", "")))
        key = name.lower()
        fill = highlight.get(key, {}).get("color", land)
        drawn = False
        for ring, holes in _iter_rings(feat.get("geometry") or {}):
            pts = [_project(lon, lat, framing, size) for lon, lat in ring]
            if len(pts) >= 3:
                draw.polygon(pts, fill=fill, outline=border, width=2)
                drawn = True
            for hole in holes:
                hole_pts = [_project(lon, lat, framing, size)
                            for lon, lat in hole]
                if len(hole_pts) >= 3:
                    draw.polygon(hole_pts, fill=water, outline=border,
                                 width=1)
            # Label anchor: the LARGEST ring, not the first. A
            # multi-polygon region's first ring can be a far-flung
            # fragment (Russia's first ring pulls the centroid east
            # of the framing); the largest ring is the main landmass.
            if ring and name:
                prev = best_rings.get(name)
                if prev is None or len(ring) > len(prev):
                    best_rings[name] = ring
        if drawn and name:
            regions_drawn.append(name)
        if drawn and key in highlight:
            highlight_matched.add(key)
    for name, ring in best_rings.items():
        clon, clat = _polygon_centroid(ring)
        centroids[name] = _project(clon, clat, framing, size)

    # Route animation (drawn BEFORE labels so labels stay on top).
    route = spec.get("route") or {}
    route_report = None
    points = route.get("points") or []
    if len(points) >= 2:
        pts = [(float(p[0]), float(p[1])) for p in points]
        t = _resolve_progress(route)
        route_color = tuple(route.get("color", (200, 40, 40)))
        faint = tuple(int(c * 0.45 + 255 * 0.55) for c in route_color)
        full_px = [_project(lon, lat, framing, size) for lon, lat in pts]
        draw.line(full_px, fill=faint, width=4)
        travelled = _route_points_up_to(pts, t)
        travelled_px = [_project(lon, lat, framing, size)
                        for lon, lat in travelled]
        if len(travelled_px) >= 2:
            draw.line(travelled_px, fill=route_color, width=7)
        mx, my = travelled_px[-1]
        r = max(8, size[1] // 90)
        draw.ellipse([mx - r, my - r, mx + r, my + r],
                     fill=route_color, outline=(255, 255, 255), width=3)
        route_report = {"points": pts, "progress_t": round(t, 3),
                        "schematic": bool(route.get("schematic", True)),
                        "note": route.get("note",
                                          "schematic route between real "
                                          "coordinates, not a surveyed "
                                          "march path")}

    # Labels: explicit lon/lat first, then region centroids.
    labels_drawn = []
    label_positions = {}
    labels_clamped = []
    font = _load_font(max(20, size[1] // 30))
    for entry in spec.get("labels") or []:
        text = str(entry.get("text", "")).strip()
        if not text:
            continue
        if "lon" in entry and "lat" in entry:
            x, y = _project(float(entry["lon"]), float(entry["lat"]),
                            framing, size)
        elif entry.get("region") in centroids:
            x, y = centroids[entry["region"]]
        else:
            continue
        tx, ty, clamped = _draw_map_label(
            draw, x, y, text, font, label_color, size)
        labels_drawn.append(text)
        label_positions[text] = (round(tx, 1), round(ty, 1))
        if clamped:
            labels_clamped.append(text)
    # Highlight labels default to region centroids when the caller
    # did not already label that region explicitly.
    explicitly_labeled = {str(e.get("region", "")).lower()
                          for e in spec.get("labels") or []
                          if e.get("region")}
    for key, hl in highlight.items():
        if hl["label"] and hl["label"] not in labels_drawn \
                and key not in explicitly_labeled:
            for name, (x, y) in centroids.items():
                if name.lower() == key:
                    text = hl["label"]
                    tx, ty, clamped = _draw_map_label(
                        draw, x, y, text, font, label_color, size)
                    labels_drawn.append(text)
                    label_positions[text] = (round(tx, 1), round(ty, 1))
                    if clamped:
                        labels_clamped.append(text)
                    break

    # On-frame honesty label (bottom-left): the boundary note is
    # part of the image, not just the report.
    small = _load_font(max(16, size[1] // 48), bold=False)
    draw.text((16, size[1] - 40), boundary_note, font=small,
              fill=(255, 255, 255),
              stroke_width=2, stroke_fill=(40, 40, 40))
    if mode == "modern":
        draw.text((16, size[1] - 72),
                  "Modern state boundaries shown for layout only.",
                  font=small, fill=(255, 255, 255),
                  stroke_width=2, stroke_fill=(40, 40, 40))
    # Attribution line (registry condition): a dataset admitted with
    # an attribution obligation must credit its sources on the frame.
    attribution = str(spec.get("attribution") or "").strip()
    if attribution:
        draw.text((16, size[1] - 104), attribution, font=small,
                  fill=(255, 255, 255),
                  stroke_width=2, stroke_fill=(40, 40, 40))

    report = {
        "mode": mode,
        "year": spec.get("year"),
        "framing": dict(framing),
        "framing_mode": framing_mode,
        "dataset": provenance,
        "boundary_note": boundary_note,
        "attribution": attribution,
        "regions_drawn": regions_drawn,
        "regions_count": len(regions_drawn),
        "labels_drawn": labels_drawn,
        "label_positions": label_positions,
        "labels_clamped": labels_clamped,
        "highlight_matched": sorted(highlight_matched),
        "highlight_unmatched": sorted(
            k for k in highlight if k not in highlight_matched),
        "route": route_report,
        "framing": framing,
        "size": list(size),
        "rectangular_cards": False,
    }
    return img, report
