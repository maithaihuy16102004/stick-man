"""Episode-agnostic imagery resolution, tile preflight and quality reporting."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .imagery_providers import provider, resolve_provider
from .satellite_tile_engine import (
    TileRef,
    fit_framing_aspect,
    plan_camera_path,
    readiness_barrier,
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
    # Sampling 17 deterministic points catches tile-boundary crossings during
    # the eased camera path before final rendering begins.
    return [_lerp_framing(start, end, index / 16) for index in range(17)]


def prepare_satellite_imagery(folder: Path, timeline: dict[str, Any], *, final: bool) -> dict[str, Any]:
    layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    shots = dict(layer.get("shots") or {})
    flat = [(shot_id, config) for shot_id, config in shots.items()
            if str(config.get("projection", "equirectangular")) != "globe"]
    imagery = dict(layer.get("imagery") or {})
    requested = str(imagery.get("provider", "auto"))
    if not flat:
        result = {"schema": "vebay.satellite-quality.v1", "status": "GLOBE_ONLY",
                  "shots": [], "provider": "nasa_bmng_legacy"}
        target = folder / "reports" / "satellite_quality_report.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    render_size = tuple(int(value) for value in layer.get("render_size", [timeline["width"], timeline["height"]]))
    all_framings = {
        shot_id: [fit_framing_aspect(item, render_size) for item in _shot_framings(config)]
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
    output_width = int(render_size[0])
    shot_reports, tile_union = [], set()
    plans = {}
    for shot_id, _config in flat:
        plan = plan_camera_path(selected, all_framings[shot_id], output_width)
        if plan["overzoom"]:
            raise RuntimeError(f"Satellite Quality Gate blocked overzoom in {shot_id}")
        plans[shot_id] = plan
        tile_union.update(TileRef(**item) for item in plan["tiles"])
        keyframes = plan["keyframes"]
        shot_reports.append({
            "shot_id": shot_id,
            "imagery_provider": selected.provider_id,
            "tileset": "satellite-v2",
            "visual_scale": scales[shot_id],
            "source_resolution": min(item["source_resolution"] for item in keyframes),
            "native_gsd": min(item["native_gsd"] for item in keyframes),
            "camera_gsd": min(item["camera_gsd"] for item in keyframes),
            "requested_zoom": max(item["requested_zoom"] for item in keyframes),
            "actual_zoom": max(item["actual_zoom"] for item in keyframes),
            "overzoom": False,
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
    readiness = readiness_barrier(selected, tile_union, cache_root, final=final)
    for item in shot_reports:
        item["loaded_tile_count"] = readiness["loaded_tile_count"]
        item["missing_tile_count"] = readiness["missing_tile_count"]
        item["failed_tile_count"] = readiness["failed_tile_count"]
    runtime = {
        "provider_id": selected.provider_id,
        "cache_root": str(cache_root),
        "plans": plans,
        "attribution": selected.attribution,
        "metadata_url": selected.metadata_url,
    }
    layer["imagery_runtime"] = runtime
    timeline["scene"]["map_layer"] = layer
    report = {
        "schema": "vebay.satellite-quality.v1", "status": "READY",
        "provider": selected.public_dict(), "readiness": readiness,
        "tile_transition_errors": 0, "shots": shot_reports,
    }
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "satellite_quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_source_manifest(folder / "assets" / "satellite" / "source_manifest.json",
                          selected, {"shots": plans}, readiness)
    return report
