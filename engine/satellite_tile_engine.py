"""Multi-resolution Web-Mercator tile planner, readiness barrier and compositor."""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageStat
import numpy as np

from .imagery_providers import ImageryProvider


EARTH_CIRCUMFERENCE_M = 40075016.68557849
MAX_MERCATOR_LAT = 85.05112878


@dataclass(frozen=True, order=True)
class TileRef:
    z: int
    x: int
    y: int


def _clamp_lat(lat: float) -> float:
    return max(-MAX_MERCATOR_LAT, min(MAX_MERCATOR_LAT, float(lat)))


def lonlat_to_world_pixel(lon: float, lat: float, zoom: int, tile_size: int) -> tuple[float, float]:
    scale = tile_size * (2 ** zoom)
    x = (float(lon) + 180.0) / 360.0 * scale
    latitude = math.radians(_clamp_lat(lat))
    y = (1.0 - math.asinh(math.tan(latitude)) / math.pi) / 2.0 * scale
    return x, y


def webmercator_gsd(latitude: float, zoom: int, tile_size: int) -> float:
    return (EARTH_CIRCUMFERENCE_M * math.cos(math.radians(_clamp_lat(latitude))) /
            ((2 ** int(zoom)) * int(tile_size)))


def viewport_gsd(framing: dict[str, float], output_width: int) -> float:
    center_lat = (float(framing["lat_min"]) + float(framing["lat_max"])) / 2.0
    lon_span = (float(framing["lon_max"]) - float(framing["lon_min"])) % 360.0
    if lon_span == 0:
        lon_span = 360.0
    ground_width = EARTH_CIRCUMFERENCE_M * math.cos(math.radians(center_lat)) * lon_span / 360.0
    return ground_width / max(1, int(output_width))


def fit_framing_aspect(framing: dict[str, float], size: tuple[int, int]) -> dict[str, float]:
    """Match the renderer's no-stretch geographic aspect expansion."""
    result = {key: float(framing[key]) for key in
              ("lon_min", "lon_max", "lat_min", "lat_max")}
    target = float(size[0]) / float(size[1])
    lon_span = result["lon_max"] - result["lon_min"]
    lat_span = result["lat_max"] - result["lat_min"]

    def bounds(center: float, span: float, minimum: float, maximum: float) -> tuple[float, float]:
        span = min(maximum - minimum, span)
        low, high = center - span / 2, center + span / 2
        if low < minimum:
            high += minimum - low
            low = minimum
        if high > maximum:
            low -= high - maximum
            high = maximum
        return max(minimum, low), min(maximum, high)

    if lon_span / lat_span < target:
        center = (result["lon_min"] + result["lon_max"]) / 2
        result["lon_min"], result["lon_max"] = bounds(center, lat_span * target,
                                                      center - 180, center + 180)
    else:
        center = (result["lat_min"] + result["lat_max"]) / 2
        result["lat_min"], result["lat_max"] = bounds(center, lon_span / target, -90, 90)
    return result


def choose_zoom(provider: ImageryProvider, framing: dict[str, float], output_width: int,
                *, oversample: float = 1.15) -> dict[str, Any]:
    if provider.tile_size <= 0:
        raise ValueError(f"provider {provider.provider_id} has no programmatic tile pyramid")
    camera_gsd = viewport_gsd(framing, output_width)
    center_lat = (float(framing["lat_min"]) + float(framing["lat_max"])) / 2.0
    desired = camera_gsd / max(1.0, float(oversample))
    selected = provider.max_zoom
    for zoom in range(provider.min_zoom, provider.max_zoom + 1):
        if webmercator_gsd(center_lat, zoom, provider.tile_size) <= desired:
            selected = zoom
            break
    source_gsd = webmercator_gsd(center_lat, selected, provider.tile_size)
    overzoom = source_gsd > camera_gsd * 1.25 or (
        selected == provider.max_zoom and source_gsd > desired
    )
    return {
        "requested_zoom": selected,
        "actual_zoom": selected,
        "camera_gsd": round(camera_gsd, 4),
        "source_resolution": round(source_gsd, 4),
        "native_gsd": round(source_gsd, 4),
        "overzoom": bool(overzoom),
    }


def visible_tiles(framing: dict[str, float], zoom: int, tile_size: int,
                  *, pad_tiles: int = 0) -> list[TileRef]:
    x0, y0 = lonlat_to_world_pixel(framing["lon_min"], framing["lat_max"], zoom, tile_size)
    x1, y1 = lonlat_to_world_pixel(framing["lon_max"], framing["lat_min"], zoom, tile_size)
    count = 2 ** zoom
    if x1 < x0:
        x1 += count * tile_size
    left, right = math.floor(x0 / tile_size) - pad_tiles, math.floor((x1 - 1e-9) / tile_size) + pad_tiles
    top = max(0, math.floor(y0 / tile_size) - pad_tiles)
    bottom = min(count - 1, math.floor((y1 - 1e-9) / tile_size) + pad_tiles)
    return sorted({TileRef(zoom, x % count, y)
                   for x in range(left, right + 1) for y in range(top, bottom + 1)})


def plan_camera_path(provider: ImageryProvider, framings: Iterable[dict[str, float]],
                     output_width: int, output_height: int | None = None) -> dict[str, Any]:
    framings = list(framings)
    lods = [choose_zoom(provider, framing, output_width) for framing in framings]
    # One fixed child LOD per continuous shot prevents temporal popping. Cuts
    # may switch LOD, but adjacent frames inside a camera move never do.
    render_zoom = max(item["actual_zoom"] for item in lods)
    plans, union = [], set()
    for framing, lod in zip(framings, lods):
        # A Cesium perspective viewport sees substantially beyond a geographic
        # bounding box at high latitude.  The effect is strongest on a tall
        # 9:16 canvas: a small longitude guard exposes the finite imagery
        # rectangle as two dark diagonal wedges even when every planned tile
        # loaded successfully.  Scale the horizontal guard by both latitude
        # and portrait aspect so the layer boundary remains outside the camera
        # frustum.  This is source coverage, not a crop or an upscale.
        lon_span = float(framing["lon_max"]) - float(framing["lon_min"])
        lat_span = float(framing["lat_max"]) - float(framing["lat_min"])
        center_lat = (float(framing["lat_min"]) + float(framing["lat_max"])) / 2.0
        height = int(output_height or output_width)
        portrait_boost = max(0.0, height / max(1, int(output_width)) - 1.0) * .35
        latitude_boost = min(1.0, abs(center_lat) / MAX_MERCATOR_LAT) * .65
        longitude_guard = min(1.25, .25 + portrait_boost + latitude_boost)
        latitude_guard = min(.50, .20 + portrait_boost * .35)
        coverage = {
            "lon_min": float(framing["lon_min"]) - lon_span * longitude_guard,
            "lon_max": float(framing["lon_max"]) + lon_span * longitude_guard,
            "lat_min": max(-85.05112878, float(framing["lat_min"]) - lat_span * latitude_guard),
            "lat_max": min(85.05112878, float(framing["lat_max"]) + lat_span * latitude_guard),
        }
        tiles = visible_tiles(coverage, render_zoom, provider.tile_size, pad_tiles=1)
        union.update(tiles)
        plans.append({"framing": dict(framing), **lod, "render_zoom": render_zoom,
                      "coverage_framing": coverage,
                      "coverage_guard": {
                          "longitude_fraction": round(longitude_guard, 4),
                          "latitude_fraction": round(latitude_guard, 4),
                          "output_size": [int(output_width), height],
                      },
                      "tiles": [{"z": x.z, "x": x.x, "y": x.y} for x in tiles]})
    if len(union) > 4096:
        raise RuntimeError(
            f"satellite camera path requires {len(union)} tiles at stable z{render_zoom}; "
            "split the shot or reduce the camera range"
        )
    return {"provider_id": provider.provider_id, "tile_size": provider.tile_size,
            "render_zoom": render_zoom,
            "keyframes": plans,
            "tiles": [{"z": x.z, "x": x.x, "y": x.y} for x in sorted(union)],
            "overzoom": any(x["overzoom"] for x in plans)}


def cache_path(cache_root: Path, provider: ImageryProvider, tile: TileRef) -> Path:
    return cache_root / provider.provider_id / str(tile.z) / str(tile.x) / f"{tile.y}.{provider.tile_format}"


def _tile_url(provider: ImageryProvider, tile: TileRef) -> str:
    if not provider.tile_url:
        raise ValueError(f"provider {provider.provider_id} has no resolved tile URL")
    key = os.environ.get(provider.credential_env or "", "")
    if provider.credential_env and not key:
        raise RuntimeError(f"missing {provider.credential_env} for {provider.provider_id}")
    return provider.tile_url.format(z=tile.z, x=tile.x, y=tile.y, key=key)


def _fetch_one(provider: ImageryProvider, tile: TileRef, cache_root: Path) -> dict[str, Any]:
    target = cache_path(cache_root, provider, tile)
    if target.is_file() and target.stat().st_size > 256:
        try:
            with Image.open(target) as image:
                image.verify()
            return {"tile": tile, "status": "cached", "path": target}
        except Exception:
            target.unlink(missing_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        _tile_url(provider, tile), headers={"User-Agent": "VEBAY-Satellite-Engine/8.3"}
    )
    error: Exception | None = None
    # NASA GIBS occasionally returns a transient 5xx for one tile in a large
    # preflight batch.  Retry the exact child tile; never substitute a parent
    # tile or let the browser discover the hole after hundreds of frames.
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
            with Image.open(io.BytesIO(payload)) as image:
                image.verify()
            temp = target.with_suffix(target.suffix + ".part")
            temp.write_bytes(payload)
            temp.replace(target)
            return {"tile": tile, "status": "downloaded", "path": target,
                    "attempts": attempt + 1}
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            error = exc
            if attempt < 3:
                time.sleep(.35 * (2 ** attempt))
    return {"tile": tile, "status": "failed", "error": str(error), "path": target,
            "attempts": 4}


def readiness_barrier(provider: ImageryProvider, tiles: Iterable[TileRef], cache_root: Path,
                      *, final: bool, workers: int = 4) -> dict[str, Any]:
    unique = sorted(set(tiles))
    with ThreadPoolExecutor(max_workers=max(1, min(8, workers))) as pool:
        results = list(pool.map(lambda item: _fetch_one(provider, item, cache_root), unique))
    failed = [item for item in results if item["status"] == "failed"]
    report = {
        "provider_id": provider.provider_id,
        "required_tile_count": len(unique),
        "loaded_tile_count": len(unique) - len(failed),
        "missing_tile_count": len(failed),
        "failed_tile_count": len(failed),
        "cache_hits": sum(item["status"] == "cached" for item in results),
        "downloads": sum(item["status"] == "downloaded" for item in results),
        "final_ready": not failed,
        "failures": [{"z": x["tile"].z, "x": x["tile"].x, "y": x["tile"].y,
                      "error": x.get("error", "unknown")} for x in failed],
    }
    # Preview and final use the same no-hole contract.  Failing here is both
    # faster and more precise than rendering every frame and then discovering
    # a browser 404 in the capture gate.
    if failed:
        raise RuntimeError(
            f"satellite Tile Readiness Barrier failed: {len(failed)}/{len(unique)} tiles unavailable"
        )
    return report


def render_cached_viewport(provider: ImageryProvider, framing: dict[str, float], zoom: int,
                           size: tuple[int, int], cache_root: Path) -> Image.Image:
    refs = visible_tiles(framing, zoom, provider.tile_size)
    missing = [tile for tile in refs if not cache_path(cache_root, provider, tile).is_file()]
    if missing:
        raise FileNotFoundError(
            f"final satellite viewport missing {len(missing)} child tiles; parent fallback forbidden"
        )
    tile_size = provider.tile_size
    count = 2 ** zoom
    x0, y0 = lonlat_to_world_pixel(framing["lon_min"], framing["lat_max"], zoom, tile_size)
    x1, y1 = lonlat_to_world_pixel(framing["lon_max"], framing["lat_min"], zoom, tile_size)
    if x1 < x0:
        x1 += count * tile_size
    left, top = math.floor(x0 / tile_size), math.floor(y0 / tile_size)
    right, bottom = math.floor((x1 - 1e-9) / tile_size), math.floor((y1 - 1e-9) / tile_size)
    mosaic = Image.new("RGB", ((right - left + 1) * tile_size,
                               (bottom - top + 1) * tile_size))
    for ux in range(left, right + 1):
        for y in range(top, bottom + 1):
            cy = max(0, min(count - 1, y))
            ref = TileRef(zoom, ux % count, cy)
            with Image.open(cache_path(cache_root, provider, ref)) as tile_image:
                tile = tile_image.convert("RGB")
                if tile.size != (tile_size, tile_size):
                    raise ValueError(f"provider tile size mismatch for {ref}: {tile.size}")
                mosaic.paste(tile, ((ux - left) * tile_size, (y - top) * tile_size))
    crop = (round(x0 - left * tile_size), round(y0 - top * tile_size),
            round(x1 - left * tile_size), round(y1 - top * tile_size))
    view = mosaic.crop(crop)
    if view.width < size[0] or view.height < size[1]:
        raise RuntimeError(
            f"satellite overzoom blocked: source viewport {view.size} < output {size} at z{zoom}"
        )
    return view.resize(size, Image.Resampling.LANCZOS)


def image_metrics(image: Image.Image) -> dict[str, float]:
    gray = np.asarray(image.convert("L").resize(
        (min(640, image.width), min(640, image.height))), dtype=np.float32)
    # Variance of a Laplacian approximation; diagnostic only, never used to
    # sharpen or fabricate detail.
    lap = (4 * gray[1:-1, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:]
           - gray[:-2, 1:-1] - gray[2:, 1:-1])
    sharpness = float(np.mean(lap * lap)) if lap.size else 0.0
    vertical = np.mean(np.abs(np.diff(gray, axis=1)), axis=0)
    horizontal = np.mean(np.abs(np.diff(gray, axis=0)), axis=1)
    edge_values = np.concatenate((vertical, horizontal))
    median = float(np.median(edge_values)) if edge_values.size else 0.0
    p99 = float(np.percentile(edge_values, 99)) if edge_values.size else 0.0
    seamline_score = 1.0 / (1.0 + max(0.0, p99 / max(.01, median) - 3.0))
    stat = ImageStat.Stat(image.convert("RGB"))
    exposure = sum(stat.mean) / (3 * 255)
    return {"image_sharpness": round(sharpness, 3),
            "seamline_score": round(seamline_score, 4),
            "exposure_score": round(exposure, 4)}


def write_source_manifest(path: Path, provider: ImageryProvider, plan: dict[str, Any],
                          readiness: dict[str, Any]) -> None:
    payload = {
        "schema": "vebay.satellite-source-manifest.v1",
        "provider": provider.public_dict(),
        "metadata_url": provider.metadata_url,
        "attribution": provider.attribution,
        "license_status": provider.license_status,
        "caching_policy": provider.caching_policy,
        "tile_plan_sha256": hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest(),
        "tile_count": readiness["loaded_tile_count"],
        "created_unix": int(time.time()),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
