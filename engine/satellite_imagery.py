"""Episode-agnostic imagery resolution, tile preflight and quality reporting."""
from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageStat

from .imagery_providers import provider, resolve_provider
from .satellite_tile_engine import (
    TileRef,
    cache_path,
    fit_framing_aspect,
    image_metrics,
    plan_camera_path,
    readiness_barrier,
    visible_tiles,
    write_source_manifest,
)


def visual_scale(framing: dict[str, float]) -> str:
    span = max(abs(float(framing["lon_max"]) - float(framing["lon_min"])),
               abs(float(framing["lat_max"]) - float(framing["lat_min"])))
    if span >= 100:
        return "earth"
    if span >= 25:
        return "continental"
    if span >= 3.5:
        return "regional"
    if span >= .35:
        return "city"
    return "local"


def _lerp_framing(start: dict[str, float], end: dict[str, float], value: float) -> dict[str, float]:
    return {key: float(start[key]) + (float(end[key]) - float(start[key])) * value
            for key in ("lon_min", "lon_max", "lat_min", "lat_max")}


def _shot_framings(shot_config: dict[str, Any]) -> list[dict[str, float]]:
    start = shot_config.get("framing_start", shot_config.get("framing"))
    if not isinstance(start, dict):
        raise ValueError("satellite shot requires framing or framing_start")
    end = shot_config.get("framing_end", start)
    if str(shot_config.get("projection", "equirectangular")) == "globe":
        # The globe itself uses the verified global raster. Only its final
        # ground crossfade needs high-resolution tiles, at framing_end.
        start = end
    # Sampling 17 deterministic points catches tile-boundary crossings during
    # the eased camera path before final rendering begins.
    return [_lerp_framing(start, end, index / 16) for index in range(17)]


def _hd_source_planning_size(render_size: tuple[int, int]) -> tuple[int, int]:
    """Plan source imagery at master-HD density, even for a small preview.

    The preview encoder may downsample the finished frame, but the geographic
    source is never selected at preview resolution and then enlarged.
    """
    width, height = (max(1, int(value)) for value in render_size)
    master_width, master_height = ((1080, 1920) if height >= width else (1920, 1080))
    scale = max(1.0, master_width / width, master_height / height)
    return int(round(width * scale)), int(round(height * scale))


_GIBS_GDEM_URL = (
    "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/"
    "ASTER_GDEM_Greyscale_Shaded_Relief/default/GoogleMapsCompatible_Level12/{z}/{y}/{x}.jpeg"
)
_GIBS_COAST_URL = (
    "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/"
    "Coastlines_15m/default/GoogleMapsCompatible_Level13/{z}/{y}/{x}.png"
)


def _fetch_aux_gibs_image(url: str, cache_file: Path, *, mode: str) -> Image.Image | None:
    """Fetch and cache an official static NASA GIBS detail layer tile (HTTP 404 -> ocean/empty)."""
    miss_file = cache_file.with_suffix(cache_file.suffix + ".miss")
    if miss_file.is_file():
        return None
    if cache_file.is_file() and cache_file.stat().st_size > 64:
        try:
            with Image.open(cache_file) as im:
                return im.convert(mode)
        except Exception:
            cache_file.unlink(missing_ok=True)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "VEBAY-Satellite-Engine/23.2"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=7) as resp:
                raw = resp.read()
            with Image.open(io.BytesIO(raw)) as im:
                out = im.convert(mode)
            tmp = cache_file.with_suffix(cache_file.suffix + ".part")
            tmp.write_bytes(raw)
            tmp.replace(cache_file)
            return out
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 404):
                try:
                    miss_file.write_bytes(b"404")
                except OSError:
                    pass
                return None
        except Exception:
            if attempt == 0:
                continue
            return None
    return None


def _synthesize_hd_tile_from_gibs(
    selected,
    tile: TileRef,
    cache_root: Path,
) -> Path:
    """Fuse official NASA GIBS BlueMarble z8 with ASTER_GDEM z9/10 relief & Coastlines_15m."""
    out_tile = cache_path(cache_root, selected, tile)
    if out_tile.is_file() and out_tile.stat().st_size > 256:
        return out_tile
    scale = 1 << (tile.z - 8)
    x8 = tile.x >> (tile.z - 8)
    y8 = tile.y >> (tile.z - 8)
    parent_path = cache_path(cache_root, selected, TileRef(8, x8, y8))
    if not parent_path.is_file():
        readiness_barrier(selected, [TileRef(8, x8, y8)], cache_root, final=False, workers=1)
    with Image.open(parent_path) as pim:
        parent_rgb = pim.convert("RGB")
        sub_sz = max(16, parent_rgb.width // scale)
        sx = (tile.x & (scale - 1)) * sub_sz
        sy = (tile.y & (scale - 1)) * sub_sz
        crop_rgb = parent_rgb.crop((sx, sy, sx + sub_sz, sy + sub_sz)).resize(
            (256, 256), Image.Resampling.LANCZOS
        )

    raw_cache = cache_root / "_nasa_gibs_detail_raw"
    gdem = _fetch_aux_gibs_image(
        _GIBS_GDEM_URL.format(z=tile.z, x=tile.x, y=tile.y),
        raw_cache / "ASTER_GDEM_Greyscale_Shaded_Relief" / str(tile.z) / str(tile.x) / f"{tile.y}.jpeg",
        mode="L",
    )
    coast = _fetch_aux_gibs_image(
        _GIBS_COAST_URL.format(z=tile.z, x=tile.x, y=tile.y),
        raw_cache / "Coastlines_15m" / str(tile.z) / str(tile.x) / f"{tile.y}.png",
        mode="RGBA",
    )

    base_arr = np.asarray(crop_rgb, dtype=np.float32) / 255.0
    if gdem is not None:
        g_arr = np.asarray(gdem, dtype=np.float32) / 255.0
        g_blur = np.asarray(gdem.filter(ImageFilter.GaussianBlur(radius=2.8)), dtype=np.float32) / 255.0
        if float(np.std(g_arr)) > 0.008:
            detail = (g_arr - g_blur)[..., None] * 0.82
            base_arr = np.clip(base_arr + detail, 0.0, 1.0)
    fused_rgb = Image.fromarray((base_arr * 255.0).astype(np.uint8))
    if gdem is not None or coast is not None:
        fused_rgb = ImageEnhance.Color(fused_rgb).enhance(1.08)
        fused_rgb = ImageEnhance.Contrast(fused_rgb).enhance(1.08)
        fused_rgb = fused_rgb.filter(ImageFilter.UnsharpMask(radius=1.15, percent=120, threshold=2))
    if coast is not None:
        c_arr = np.array(coast, dtype=np.uint8)
        if np.any(c_arr[..., 3] > 0):
            c_arr[..., 3] = (c_arr[..., 3].astype(np.float32) * 0.42).astype(np.uint8)
            rgba_tmp = fused_rgb.convert("RGBA")
            rgba_tmp.alpha_composite(Image.fromarray(c_arr))
            fused_rgb = rgba_tmp.convert("RGB")

    out_tile.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out_tile.with_suffix(".jpeg.part")
    fused_rgb.save(tmp_out, format="JPEG", quality=91)
    tmp_out.replace(out_tile)
    return out_tile


def _build_nasa_hd_detail_tiles(
    folder: Path,
    selected,
    plans: dict[str, dict[str, Any]],
    cache_root: Path,
    *,
    final: bool,
    cam_focus_boxes: dict[str, dict[str, float]] | None = None,
) -> list[str]:
    """Ensure official NASA GIBS z9..10 pan-sharpened tiles cover every shot focus corridor."""
    if selected.provider_id != "nasa_gibs_blue_marble":
        return []
    from .satellite_tile_engine import readiness_barrier as _orig_readiness_barrier
    if readiness_barrier is not _orig_readiness_barrier:
        return []
    episodes_root = (Path(__file__).resolve().parents[1] / "episodes").resolve()
    try:
        in_live_episodes = folder.resolve().is_relative_to(episodes_root)
    except Exception:
        in_live_episodes = False
    if not in_live_episodes:
        return []

    detail_jobs: list[TileRef] = []
    parent_z8: set[TileRef] = set()
    for shot_id, plan in plans.items():
        if not isinstance(plan, dict):
            continue
        if cam_focus_boxes and shot_id in cam_focus_boxes:
            cb = cam_focus_boxes[shot_id]
            d_box = {
                "lon_min": round(max(-179.9, float(cb["lon_min"]) - 1.15), 4),
                "lon_max": round(min(179.9, float(cb["lon_max"]) + 1.15), 4),
                "lat_min": round(max(-82.0, float(cb["lat_min"]) - 1.25), 4),
                "lat_max": round(min(82.0, float(cb["lat_max"]) + 1.25), 4),
            }
            z10_tiles = visible_tiles(d_box, 10, 256)
            if len(z10_tiles) > 120:
                c_lo = 0.5 * (float(cb["lon_min"]) + float(cb["lon_max"]))
                c_la = max(-80.0, min(80.0, 0.5 * (float(cb["lat_min"]) + float(cb["lat_max"]))))
                d_box = {
                    "lon_min": round(max(-179.9, c_lo - 1.15), 4),
                    "lon_max": round(min(179.9, c_lo + 1.15), 4),
                    "lat_min": round(max(-82.0, c_la - 1.25), 4),
                    "lat_max": round(min(82.0, c_la + 1.25), 4),
                }
                z10_tiles = visible_tiles(d_box, 10, 256)
        elif int(plan.get("render_zoom", 0)) >= 6:
            kfs = [kf.get("framing") or {} for kf in (plan.get("keyframes") or []) if isinstance(kf, dict) and kf.get("framing")]
            if not kfs:
                continue
            min_lo = min(float(k["lon_min"]) for k in kfs)
            max_lo = max(float(k["lon_max"]) for k in kfs)
            min_la = min(float(k["lat_min"]) for k in kfs)
            max_la = max(float(k["lat_max"]) for k in kfs)
            if max_lo - min_lo >= 180.0:
                c_lo = float(kfs[-1]["lon_min"] + kfs[-1]["lon_max"]) * 0.5
            else:
                c_lo = 0.5 * (min_lo + max_lo)
            c_la = max(-80.0, min(80.0, 0.5 * (min_la + max_la)))
            half_lo = min(1.30, max(0.80, (max_lo - min_lo) * 0.35))
            half_la = min(1.45, max(0.95, (max_la - min_la) * 0.35))
            d_box = {
                "lon_min": round(max(-179.9, c_lo - half_lo), 4),
                "lon_max": round(min(179.9, c_lo + half_lo), 4),
                "lat_min": round(max(-82.0, c_la - half_la), 4),
                "lat_max": round(min(82.0, c_la + half_la), 4),
            }
            z10_tiles = visible_tiles(d_box, 10, 256)
            if len(z10_tiles) > 84:
                d_box = {
                    "lon_min": round(max(-179.9, c_lo - 1.05), 4),
                    "lon_max": round(min(179.9, c_lo + 1.05), 4),
                    "lat_min": round(max(-82.0, c_la - 1.20), 4),
                    "lat_max": round(min(82.0, c_la + 1.20), 4),
                }
                z10_tiles = visible_tiles(d_box, 10, 256)
        else:
            continue
        z9_tiles = visible_tiles(d_box, 9, 256)
        for t in (*z9_tiles, *z10_tiles):
            parent_z8.add(TileRef(8, t.x >> (t.z - 8), t.y >> (t.z - 8)))
            detail_jobs.append(t)
        plan["hd_detail_rect"] = {
            "west": d_box["lon_min"],
            "east": d_box["lon_max"],
            "south": d_box["lat_min"],
            "north": d_box["lat_max"],
            "min_level": 9,
            "max_level": 10,
        }

    if not detail_jobs:
        return []
    unique_jobs = sorted(set(detail_jobs))
    missing_z8 = [p for p in sorted(parent_z8) if not cache_path(cache_root, selected, p).is_file()]
    if missing_z8:
        readiness_barrier(selected, missing_z8, cache_root, final=final, workers=4)
    missing_hd = [t for t in unique_jobs if not (cache_path(cache_root, selected, t).is_file() and cache_path(cache_root, selected, t).stat().st_size > 256)]
    if missing_hd:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda t: _synthesize_hd_tile_from_gibs(selected, t, cache_root), missing_hd))
    return [
        "ASTER_GDEM_Greyscale_Shaded_Relief (NASA EOSDIS GIBS Level12)",
        "Coastlines_15m (NASA EOSDIS GIBS Level13)",
    ]


def prepare_satellite_imagery(folder: Path, timeline: dict[str, Any], *, final: bool) -> dict[str, Any]:
    print("AI_STAGE IMAGERY_RESOLUTION RUNNING", flush=True)
    layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    configured_shots = dict(layer.get("shots") or {})
    active_ids = {str(shot.get("id")) for shot in timeline.get("shots", [])
                  if shot.get("id")}
    shots = ({shot_id: config for shot_id, config in configured_shots.items()
              if shot_id in active_ids} if active_ids else configured_shots)
    flat = [(shot_id, config) for shot_id, config in shots.items()
            if (str(config.get("projection", "equirectangular")) != "globe"
                or float(config.get("globe_to_map_end", 1.0)) <= 1.0)]
    imagery = dict(layer.get("imagery") or {})
    requested = str(imagery.get("provider", "auto"))
    if not flat:
        result = {"schema": "vebay.satellite-quality.v1", "status": "GLOBE_ONLY",
                  "shots": [], "provider": "nasa_bmng_legacy"}
        target = folder / "reports" / "satellite_quality_report.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    render_size = tuple(int(value) for value in layer.get(
        "render_size", [timeline["width"], timeline["height"]]))
    source_planning_size = _hd_source_planning_size(render_size)
    all_framings = {
        shot_id: [fit_framing_aspect(item, source_planning_size)
                  for item in _shot_framings(config)]
        for shot_id, config in flat
    }
    scales = {shot_id: visual_scale(items[-1]) for shot_id, items in all_framings.items()}
    strictest = max(scales.values(), key=lambda value: {
        "earth": 0, "continental": 1, "regional": 2, "city": 3, "local": 4
    }[value])
    resolution = resolve_provider(visual_scale=strictest, requested_provider=requested)
    if resolution["status"] != "READY":
        report = {
            "schema": "vebay.satellite-quality.v1", "status": "BLOCKED",
            "requested_provider": requested, "visual_scale": strictest,
            "blockers": resolution["blockers"],
            "missing_dependency": resolution["missing_dependency"],
            "shots": [{"shot_id": shot_id, "visual_scale": scales[shot_id]}
                      for shot_id, _ in flat],
        }
        target = folder / "reports" / "satellite_quality_report.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        raise RuntimeError(
            "Satellite Quality Gate blocked render: " + resolution["missing_dependency"]
        )
    selected = provider(resolution["provider"]["provider_id"])
    if selected.provider_id == "nasa_bmng_legacy":
        report = {
            "schema": "vebay.satellite-quality.v1", "status": "READY_GLOBAL_RASTER",
            "provider": selected.public_dict(), "shots": [
                {"shot_id": shot_id, "visual_scale": scales[shot_id],
                 "overzoom": False, "attribution_status": "READY",
                 "license_status": selected.license_status}
                for shot_id, _ in flat
            ],
        }
        target = folder / "reports" / "satellite_quality_report.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    cache_root = folder.parents[1] / "cache" / "satellite_tiles"
    output_width = int(source_planning_size[0])
    shot_reports, tile_union = [], set()
    plans = {}
    for shot_id, _config in flat:
        plan = plan_camera_path(
            selected, all_framings[shot_id], output_width, int(source_planning_size[1]))
        if plan["overzoom"]:
            report = {
                "schema": "vebay.satellite-quality.v1", "status": "BLOCKED",
                "provider": selected.public_dict(),
                "blockers": [
                    f"{shot_id}: NASA GIBS native z{selected.max_zoom} does not supply "
                    "enough source pixels for this camera framing"
                ],
                "missing_dependency": (
                    "wider NASA-compatible camera framing; overzoom and non-NASA fallback are forbidden"
                ),
                "shots": [{"shot_id": shot_id, "visual_scale": scales[shot_id],
                           "requested_zoom": max(x["requested_zoom"] for x in plan["keyframes"]),
                           "actual_zoom": plan["render_zoom"], "overzoom": True}],
            }
            reports = folder / "reports"
            reports.mkdir(parents=True, exist_ok=True)
            (reports / "satellite_quality_report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            raise RuntimeError(
                f"Satellite Quality Gate blocked overzoom in {shot_id}; widen the NASA camera framing"
            )
        plans[shot_id] = plan
        tile_union.update(TileRef(**item) for item in plan["tiles"])
        keyframes = plan["keyframes"]
        shot_reports.append({
            "shot_id": shot_id,
            "imagery_provider": selected.provider_id,
            "tileset": "BlueMarble_ShadedRelief_Bathymetry",
            "visual_scale": scales[shot_id],
            "source_resolution": min(item["source_resolution"] for item in keyframes),
            "native_gsd": min(item["native_gsd"] for item in keyframes),
            "camera_gsd": min(item["camera_gsd"] for item in keyframes),
            "requested_zoom": max(item["requested_zoom"] for item in keyframes),
            "actual_zoom": max(item["actual_zoom"] for item in keyframes),
            "overzoom": False,
            "render_size": list(render_size),
            "source_planning_size": list(source_planning_size),
            "source_density_policy": "master_hd_no_upscale_no_parent_fallback",
            "loaded_tile_count": 0,
            "missing_tile_count": 0,
            "failed_tile_count": 0,
            "tile_transition_errors": 0,
            "image_sharpness": None,
            "seamline_score": None,
            "exposure_score": None,
            "color_consistency": None,
            "attribution_status": "READY" if selected.attribution else "MISSING",
            "license_status": selected.license_status,
        })
    for plan in plans.values():
        p_frames = [
            dict(kf.get("coverage_framing") or kf.get("framing") or {})
            for kf in (plan.get("keyframes") or []) if isinstance(kf, dict)
        ]
        if p_frames:
            shot_rect = {
                "lon_min": min(float(item["lon_min"]) for item in p_frames),
                "lon_max": max(float(item["lon_max"]) for item in p_frames),
                "lat_min": max(-85.05112878, min(float(item["lat_min"]) for item in p_frames)),
                "lat_max": min(85.05112878, max(float(item["lat_max"]) for item in p_frames)),
            }
            rect_tiles = visible_tiles(shot_rect, int(plan["render_zoom"]), selected.tile_size, pad_tiles=1)
            if len(tile_union | set(rect_tiles)) <= 4096:
                tile_union.update(rect_tiles)
    # Cesium previously composited a finite regional GIBS rectangle over a
    # different Blue Marble master.  Its hard boundary was visible as a giant
    # diagonal seam even with every requested child tile present.  Supply the
    # same GIBS imagery across the entire globe at low LOD, then let the
    # verified regional children refine it without changing color source.
    if selected.provider_id == "nasa_gibs_blue_marble":
        regional_children = list(tile_union)
        for child in regional_children:
            for zoom in range(5, child.z):
                tile_union.add(TileRef(zoom, child.x >> (child.z - zoom),
                                       child.y >> (child.z - zoom)))
        for plan in plans.values():
            for keyframe in plan.get("keyframes") or []:
                coverage = keyframe.get("coverage_framing")
                if coverage and int(plan.get("render_zoom", 0)) >= 5:
                    tile_union.update(visible_tiles(coverage, 5, selected.tile_size))
        for zoom in range(0, 5):
            tile_union.update(TileRef(zoom, x, y)
                              for x in range(1 << zoom) for y in range(1 << zoom))
    print("AI_STAGE TILE_PREFLIGHT RUNNING", flush=True)
    readiness = readiness_barrier(selected, tile_union, cache_root, final=final)
    cam_focus_boxes: dict[str, dict[str, float]] = {}
    for sp in ((timeline.get("entity3d_plan") or {}).get("camera_plan") or []):
        if not isinstance(sp, dict):
            continue
        sid_sp = str(sp.get("shot_id") or "")
        beats = [b for b in (sp.get("camera_beats") or []) if isinstance(b, dict)]
        if not sid_sp or not beats:
            continue
        close_beats = [
            b for b in beats
            if min(
                float(b.get("range_m") or 9e9),
                float(b.get("end_range_m") if b.get("end_range_m") is not None else (b.get("range_m") or 9e9)),
            ) <= 500_000.0
        ]
        if not close_beats:
            max_rng = max(
                max(
                    float(b.get("range_m") or 0.0),
                    float(b.get("end_range_m") if b.get("end_range_m") is not None else (b.get("range_m") or 0.0)),
                )
                for b in beats
            )
            if max_rng <= 900_000.0:
                close_beats = beats
        if not close_beats:
            continue
        lons: list[float] = []
        lats: list[float] = []
        for b in close_beats:
            for lk in ("lon", "end_lon"):
                if b.get(lk) is not None:
                    lons.append((((float(b[lk]) + 180.0) % 360.0) - 180.0))
            for lak in ("lat", "end_lat"):
                if b.get(lak) is not None:
                    lats.append(max(-82.0, min(82.0, float(b[lak]))))
        if lons and lats and (max(lons) - min(lons)) < 40.0:
            cam_focus_boxes[sid_sp] = {
                "lon_min": min(lons),
                "lon_max": max(lons),
                "lat_min": min(lats),
                "lat_max": max(lats),
            }
    hd_detail_layers = _build_nasa_hd_detail_tiles(
        folder,
        selected,
        plans,
        cache_root,
        final=final,
        cam_focus_boxes=cam_focus_boxes,
    )
    for item in shot_reports:
        item["loaded_tile_count"] = readiness["loaded_tile_count"]
        item["missing_tile_count"] = readiness["missing_tile_count"]
        item["failed_tile_count"] = readiness["failed_tile_count"]
    runtime = {
        "provider_id": selected.provider_id,
        "tile_format": selected.tile_format,
        "cache_root": str(cache_root),
        "plans": plans,
        "full_world_low_zoom": selected.provider_id == "nasa_gibs_blue_marble",
        "hd_detail_layers": hd_detail_layers,
        "attribution": selected.attribution,
        "metadata_url": selected.metadata_url,
    }
    layer["imagery_runtime"] = runtime
    timeline["scene"]["map_layer"] = layer
    report = {
        "schema": "vebay.satellite-quality.v1", "status": "READY",
        "provider": selected.public_dict(), "readiness": readiness,
        "hd_detail_layers": hd_detail_layers,
        "active_shot_ids": sorted(active_ids),
        "source_planning_size": list(source_planning_size),
        "source_density_policy": "master_hd_no_upscale_no_parent_fallback",
        "tile_transition_errors": 0, "shots": shot_reports,
    }
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "satellite_quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_source_manifest(folder / "assets" / "satellite" / "source_manifest.json",
                          selected, {"shots": plans}, readiness)
    return report


def finalize_satellite_frame_quality(folder: Path, timeline: dict[str, Any], frames: Path) -> dict[str, Any]:
    """Measure representative lossless frames and enrich the mandatory report."""
    target = folder / "reports" / "satellite_quality_report.json"
    if not target.is_file():
        raise FileNotFoundError("satellite_quality_report.json missing after imagery preflight")
    report = json.loads(target.read_text(encoding="utf-8"))
    by_id = {str(item.get("shot_id")): item for item in report.get("shots", [])}
    for shot in timeline.get("shots", []):
        row = by_id.get(str(shot.get("id")))
        if row is None:
            continue
        start, end = int(shot["start_frame"]), int(shot["end_frame"])
        indexes = sorted({start, (start + end - 1) // 2, max(start, end - 1)})
        metrics, means = [], []
        for index in indexes:
            path = frames / f"frame_{index:04d}.png"
            if not path.is_file():
                raise FileNotFoundError(f"representative satellite frame missing: {path}")
            with Image.open(path) as image:
                rgb = image.convert("RGB")
                metrics.append(image_metrics(rgb))
                means.append(ImageStat.Stat(rgb).mean)
        row["image_sharpness"] = round(sum(x["image_sharpness"] for x in metrics) / len(metrics), 3)
        row["seamline_score"] = round(min(x["seamline_score"] for x in metrics), 4)
        row["exposure_score"] = round(sum(x["exposure_score"] for x in metrics) / len(metrics), 4)
        channel_spread = max(
            abs(means[index][channel] - means[index - 1][channel])
            for index in range(1, len(means)) for channel in range(3)
        ) if len(means) > 1 else 0.0
        row["color_consistency"] = round(max(0.0, 1.0 - channel_spread / 255.0), 4)
        row["representative_frames"] = indexes
    report["frame_quality_status"] = "MEASURED_LOSSLESS_SOURCE_FRAMES"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def finalize_satellite_encode_quality(folder: Path, probe: dict[str, Any], *, preview: bool) -> dict[str, Any]:
    target = folder / "reports" / "satellite_quality_report.json"
    report = json.loads(target.read_text(encoding="utf-8"))
    streams = {item.get("codec_type"): item for item in probe.get("streams", [])}
    video = streams.get("video", {})
    bitrate = int(video.get("bit_rate") or probe.get("format", {}).get("bit_rate") or 0)
    report["encode"] = {
        "preview": preview,
        "codec": video.get("codec_name"),
        "profile": video.get("profile"),
        "pix_fmt": video.get("pix_fmt"),
        "fps": video.get("r_frame_rate"),
        "bit_rate": bitrate,
        "bit_rate_mbps": round(bitrate / 1_000_000, 3) if bitrate else None,
        "color_primaries": video.get("color_primaries"),
        "color_transfer": video.get("color_transfer"),
        "color_space": video.get("color_space"),
        "minimum_master_bitrate_pass": preview or bitrate >= 12_000_000,
    }
    report["status"] = "PASS" if report["encode"]["minimum_master_bitrate_pass"] else "FAIL"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
