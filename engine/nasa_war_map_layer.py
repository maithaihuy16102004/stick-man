"""NASA raster war-map editor; Blender never draws map geography."""
from __future__ import annotations

import json
import hashlib
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ai_clip_studio.map_renderer import render_map
from .map_geometry import ease_segment, route_reveal, smoothstep
from .imagery_providers import provider as imagery_provider
from .satellite_tile_engine import choose_zoom, fit_framing_aspect, render_cached_viewport


def _safe_episode_path(folder: Path, relative: str) -> Path:
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"map asset escapes episode folder: {relative}")
    if not target.is_file():
        raise FileNotFoundError(f"map asset missing: {relative}")
    return target


@lru_cache(maxsize=8)
def _sha256(path: str, mtime_ns: int, size: int) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _lerp(left: float, right: float, t: float) -> float:
    return float(left) + (float(right) - float(left)) * smoothstep(t)


def _lerp_raw(left: float, right: float, t: float) -> float:
    """Plain linear interpolation; the caller applies the segment easing."""
    return float(left) + (float(right) - float(left)) * t


def _framing_waypoints(waypoints: list, start: dict | None, progress: float) -> dict:
    """Interpolate a multi-keyframe camera path inside one shot (P0-1).

    Waypoint: {"at": 0..1, "framing": {lon_min, lon_max, lat_min, lat_max},
    "easing": "smoothstep"|"linear"|"ease_out"|"ease_in", "dwell": 0..1}.
    ``dwell`` holds the framing from ``at`` to ``at+dwell``. A segment's
    easing comes from its destination waypoint. Waypoints are normalised so
    the path spans 0..1: a leading gap is filled from ``framing_start``
    (or the first waypoint's framing), a trailing gap from the last framing.
    """
    keys = ("lon_min", "lon_max", "lat_min", "lat_max")
    points: list[tuple[float, dict, str]] = []
    for waypoint in waypoints:
        framing = waypoint.get("framing") if isinstance(waypoint, dict) else None
        if not isinstance(framing, dict) or any(key not in framing for key in keys):
            raise ValueError(
                "framing waypoint requires framing with lon_min/lon_max/lat_min/lat_max")
        at = max(0.0, min(1.0, float(waypoint.get("at", 0))))
        easing = str(waypoint.get("easing", "smoothstep"))
        frame = {key: float(framing[key]) for key in keys}
        points.append((at, frame, easing))
        dwell = float(waypoint.get("dwell", 0) or 0)
        if dwell > 0:
            end_at = min(1.0, at + dwell)
            if end_at > at:
                points.append((end_at, dict(frame), easing))
    if not points:
        raise ValueError("framing_waypoints must not be empty")
    points.sort(key=lambda point: point[0])
    if points[0][0] > 0:
        base = start if isinstance(start, dict) and all(key in start for key in keys) else points[0][1]
        points.insert(0, (0.0, {key: float(base[key]) for key in keys}, points[0][2]))
    if points[-1][0] < 1:
        points.append((1.0, dict(points[-1][1]), points[-1][2]))
    progress = max(0.0, min(1.0, float(progress)))
    if progress <= points[0][0]:
        return dict(points[0][1])
    for (at0, frame0, _), (at1, frame1, easing) in zip(points, points[1:]):
        if at1 <= at0:
            continue
        if progress <= at1:
            local = ease_segment((progress - at0) / (at1 - at0), easing)
            return {key: _lerp_raw(frame0[key], frame1[key], local) for key in keys}
    return dict(points[-1][1])


def _framing(config: dict, progress: float) -> dict:
    # VEBAY geo_zoom_through (EP_060 transition prototype): an explicit
    # bridge framing overrides the per-shot lerp for this frame. The caller
    # (overlay_engine.compose) supplies the same framing to both sides of a
    # shot boundary, so the two renders stay geographically registered
    # while their layers crossfade. Absent the key, behaviour is unchanged.
    override = config.get("_bridge_framing")
    if isinstance(override, dict) and all(
            key in override for key in ("lon_min", "lon_max", "lat_min", "lat_max")):
        return {key: float(override[key]) for key in
                ("lon_min", "lon_max", "lat_min", "lat_max")}
    start = config.get("framing_start", config.get("framing"))
    waypoints = config.get("framing_waypoints")
    if isinstance(waypoints, list) and waypoints:
        return _framing_waypoints(waypoints, start, progress)
    if not isinstance(start, dict):
        raise ValueError("NASA map shot requires framing or framing_start")
    end = config.get("framing_end", start)
    return {key: _lerp(start[key], end[key], progress)
            for key in ("lon_min", "lon_max", "lat_min", "lat_max")}


def _shot_index(shot_id: str, shot_ids: list[str]) -> int:
    if shot_id not in shot_ids:
        raise ValueError(f"missing map shot id: {shot_id}")
    return shot_ids.index(shot_id)


def _visible(item: dict, shot_id: str, shot_ids: list[str]) -> bool:
    visible_shots = item.get("visible_shots") or []
    if visible_shots:
        return shot_id in visible_shots
    reveal_shot = str(item.get("reveal_shot", "")).strip()
    return not reveal_shot or _shot_index(shot_id, shot_ids) >= _shot_index(reveal_shot, shot_ids)


def _event_progress(event: dict, shot_id: str, shot_ids: list[str], local_t: float) -> float:
    event_shot = str(event.get("event_shot", "")).strip()
    if not event_shot:
        return 1.0
    current, trigger = _shot_index(shot_id, shot_ids), _shot_index(event_shot, shot_ids)
    if current < trigger:
        return 0.0
    if current > trigger:
        return 1.0 if event.get("hold_after", True) else 0.0
    start = float(event.get("start", .35))
    end = float(event.get("end", .72))
    return smoothstep((local_t - start) / max(.001, end - start))


def _fact_checked(item: dict, kind: str) -> dict:
    result = dict(item)
    status = str(result.get("fact_status", "")).strip().lower()
    if status not in {"historical", "verified", "hypothetical", "illustrative"}:
        raise ValueError(
            f"{kind} {result.get('id', '<unnamed>')} requires fact_status: "
            "historical, verified, hypothetical, or illustrative")
    if status in {"historical", "verified"} and not (result.get("source_url") or result.get("citation")):
        raise ValueError(
            f"historical {kind} {result.get('id', '<unnamed>')} requires source_url or citation")
    return result


def _perspective_coefficients(destination, source) -> tuple[float, ...]:
    matrix = []
    values = []
    for (x, y), (u, v) in zip(destination, source):
        matrix.extend(([x, y, 1, 0, 0, 0, -u * x, -u * y],
                       [0, 0, 0, x, y, 1, -v * x, -v * y]))
        values.extend((u, v))
    solution = np.linalg.solve(np.asarray(matrix, dtype=float), np.asarray(values, dtype=float))
    return tuple(float(value) for value in solution)


def _panel_transform(image: Image.Image, perspective: float, rotation: float) -> Image.Image:
    source = image.convert("RGBA")
    width, height = source.size
    inset = max(0, min(width * .22, width * float(perspective)))
    destination = [(inset, 0), (width - inset, 0), (width, height), (0, height)]
    source_quad = [(0, 0), (width, 0), (width, height), (0, height)]
    coefficients = _perspective_coefficients(destination, source_quad)
    warped = source.transform((width, height), Image.Transform.PERSPECTIVE, coefficients,
                              Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0))
    return warped.rotate(float(rotation), Image.Resampling.BICUBIC, expand=True)


def _atmosphere(image: Image.Image, effects: dict, progress: float) -> Image.Image:
    """Apply data-directed cold/weather motion without changing geography."""
    result = image.convert("RGBA")
    cold = max(0.0, min(1.0, float(effects.get("cold_grade", 0))))
    if cold:
        phase = smoothstep(progress) if effects.get("animate_cold", True) else 1.0
        tint = Image.new("RGBA", result.size, (92, 142, 188, round(76 * cold * phase)))
        result = Image.alpha_composite(result, tint)
    snow = max(0, int(effects.get("snow_particles", 0)))
    if snow:
        layer = Image.new("RGBA", result.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer, "RGBA")
        width, height = result.size
        drift = float(effects.get("snow_drift", .13))
        for index in range(snow):
            seed_x = (index * 0.61803398875) % 1.0
            seed_y = (index * 0.41421356237) % 1.0
            x = ((seed_x + progress * drift * (1 + index % 4)) % 1.0) * width
            y = ((seed_y + progress * (.72 + (index % 7) * .08)) % 1.0) * height
            radius = max(1.0, width * (.0007 + (index % 5) * .00022))
            alpha = 75 + (index % 5) * 28
            draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                         fill=(238, 247, 255, alpha))
        result = Image.alpha_composite(result, layer.filter(ImageFilter.GaussianBlur(.35)))
    return result


def render_war_map_layer(timeline: dict, folder: Path, shot: dict, progress: float) -> tuple[Image.Image, dict]:
    config = dict(timeline.get("scene", {}).get("map_layer") or {})
    if str(config.get("renderer", "")).upper() not in {"NASA_RASTER_WAR_MAP", "SATELLITE_TILE_MAP"}:
        raise ValueError("scene.map_layer.renderer must be SATELLITE_TILE_MAP")
    shot_ids = [item["id"] for item in timeline["shots"]]
    shot_config = dict((config.get("shots") or {}).get(shot["id"]) or {})
    if not shot_config:
        raise ValueError(f"NASA map layer missing shot config: {shot['id']}")
    selected_asset = (config.get("globe_asset")
                      if str(shot_config.get("projection", "equirectangular")) == "globe"
                      else config.get("asset"))
    asset = _safe_episode_path(folder, str(selected_asset or config.get("asset", "")))
    provenance_path = _safe_episode_path(folder, str(config.get("provenance", "")))
    manifest = json.loads(provenance_path.read_text(encoding="utf-8"))
    relative_asset = asset.relative_to(provenance_path.parent).as_posix()
    asset_record = next((item for item in manifest.get("files", []) if item.get("path") == relative_asset), None)
    if not asset_record:
        raise ValueError(f"NASA map asset not recorded in provenance: {relative_asset}")
    stat = asset.stat()
    actual_hash = _sha256(str(asset), stat.st_mtime_ns, stat.st_size)
    if actual_hash.lower() != str(asset_record.get("sha256", "")).lower():
        raise ValueError(f"NASA map asset checksum mismatch: {relative_asset}")
    source = {
        "source_url": asset_record["source_url"],
        "credit_line": manifest["credit_line"],
        "sha256": asset_record["sha256"],
        "source_page": manifest["source_page"],
        "usage_guidelines": manifest["usage_guidelines"],
    }
    routes = []
    for route in config.get("routes") or []:
        if not _visible(route, shot["id"], shot_ids):
            continue
        item = _fact_checked(route, "route")
        item.update(dict((item.get("shot_styles") or {}).get(shot["id"]) or {}))
        item["progress_t"] = route_reveal(item, shot["id"], shot_ids, progress)
        item["pulse_phase"] = (progress * float(item.get("pulse_cycles", 2.2))) % 1.0
        routes.append(item)
    events = []
    for event in config.get("events") or []:
        if not _visible(event, shot["id"], shot_ids):
            continue
        item = dict(event)
        item["progress_t"] = _event_progress(item, shot["id"], shot_ids, progress)
        item["pulse_phase"] = (progress * float(item.get("pulse_cycles", 2.0))) % 1.0
        if item["progress_t"] > 0:
            events.append(item)
    markers = []
    for marker in config.get("markers") or []:
        if not _visible(marker, shot["id"], shot_ids):
            continue
        item = dict(marker)
        reveal_shot = str(item.get("reveal_shot", "")).strip()
        if reveal_shot and reveal_shot in shot_ids:
            current, trigger = shot_ids.index(shot["id"]), shot_ids.index(reveal_shot)
            if current < trigger:
                reveal = 0.0
            elif current > trigger:
                reveal = 1.0
            else:
                start = float(item.get("reveal_start", .0))
                end = float(item.get("reveal_end", .24))
                reveal = smoothstep((progress - start) / max(.001, end - start))
        else:
            reveal = 1.0
        item["reveal_t"] = reveal
        item["label_alpha"] = (0.0 if progress >= float(item.get("label_hide_after", 2.0)) else 1.0)
        item["pulse_phase"] = (progress * float(item.get("pulse_cycles", 2.4))) % 1.0
        if reveal > 0:
            markers.append(item)
    measurements = []
    for measurement in config.get("measurements") or []:
        if not _visible(measurement, shot["id"], shot_ids):
            continue
        item = dict(measurement)
        start = float(item.get("reveal_start", .12))
        end = float(item.get("reveal_end", .72))
        item["progress_t"] = smoothstep((progress - start) / max(.001, end - start))
        if item["progress_t"] > 0:
            measurements.append(item)
    zones = []
    for zone in config.get("control_zones") or []:
        if _visible(zone, shot["id"], shot_ids):
            item = _fact_checked(zone, "control_zone")
            item["progress_t"] = route_reveal(item, shot["id"], shot_ids, progress)
            zones.append(item)
    fronts = []
    for front in config.get("front_lines") or []:
        if _visible(front, shot["id"], shot_ids):
            item = _fact_checked(front, "front_line")
            item["progress_t"] = route_reveal(item, shot["id"], shot_ids, progress)
            fronts.append(item)
    spreads = []
    for spread in config.get("territory_spreads") or []:
        if _visible(spread, shot["id"], shot_ids):
            item = _fact_checked(spread, "territory_spread")
            item["progress_t"] = route_reveal(item, shot["id"], shot_ids, progress)
            spreads.append(item)
    military_assets = []
    for military in config.get("military_assets") or []:
        if _visible(military, shot["id"], shot_ids):
            item = _fact_checked(military, "military_asset")
            if str(item.get("lod", "")).lower() in {"3d", "3d_sprite", "sprite"}:
                from .equipment_sprite_assets import validate_sprite_asset
                item = validate_sprite_asset(item, folder)
            item["progress_t"] = route_reveal(item, shot["id"], shot_ids, progress)
            reveal_shot = str(item.get("reveal_shot", "")).strip()
            if reveal_shot and reveal_shot in shot_ids:
                current, trigger = shot_ids.index(shot["id"]), shot_ids.index(reveal_shot)
                if current < trigger:
                    item["motion_clock_t"] = 0.0
                elif current > trigger:
                    item["motion_clock_t"] = 1.0
                else:
                    start = float(item.get("reveal_start", 0.0))
                    end = float(item.get("reveal_end", 1.0))
                    item["motion_clock_t"] = max(0.0, min(1.0, (progress - start) / max(1e-6, end - start)))
            else:
                item["motion_clock_t"] = progress
            military_assets.append(item)
    countries = []
    for country in config.get("countries") or []:
        if not _visible(country, shot["id"], shot_ids):
            continue
        item = dict(country)
        start = float(item.get("reveal_start", .08))
        end = float(item.get("reveal_end", .55))
        reveal = smoothstep((progress - start) / max(.001, end - start))
        item["border_reveal_t"] = reveal if item.get("border_reveal", True) else 1.0
        item["fill_reveal_t"] = reveal if item.get("fill_reveal", True) else 1.0
        item["flag_reveal_t"] = reveal
        if item.get("flag_path"):
            flag = _safe_episode_path(folder, str(item["flag_path"]))
            expected = str(item.get("flag_sha256") or "").lower()
            stat = flag.stat()
            actual = _sha256(str(flag), stat.st_mtime_ns, stat.st_size).lower()
            if not expected or actual != expected:
                raise ValueError(f"flag checksum mismatch: {item['flag_path']}")
            item["flag_path"] = str(flag)
            item["flag_sha256_verified"] = True
        countries.append(item)
    boundary_path = None
    if config.get("boundary_dataset"):
        boundary_path = _safe_episode_path(folder, str(config["boundary_dataset"]))
    boundary_provenance = dict(config.get("boundary_provenance") or {})
    projection = str(shot_config.get("projection", config.get("projection", "equirectangular")))
    if projection not in {"equirectangular", "globe"}:
        raise ValueError(
            f"satellite-map-only mode supports globe fly-in or equirectangular full-frame, got {projection!r}"
        )
    map_size = tuple(config.get("render_size", [1600, 800]))
    flat_projection = projection == "equirectangular"
    transition_end = float(shot_config.get("globe_to_map_end", 1.0))
    fly_progress = min(1.0, progress / max(.001, transition_end)) if projection == "globe" else progress
    globe_radius = _lerp(
        shot_config.get("globe_radius_start", shot_config.get("globe_radius", .46)),
        shot_config.get("globe_radius_end", shot_config.get("globe_radius", .46)),
        fly_progress,
    )
    globe_center_lon = _lerp(
        shot_config.get("center_lon_start", shot_config.get("center_lon", 0)),
        shot_config.get("center_lon_end", shot_config.get("center_lon", 0)),
        fly_progress,
    )
    globe_center_lat = _lerp(
        shot_config.get("center_lat_start", shot_config.get("center_lat", 20)),
        shot_config.get("center_lat_end", shot_config.get("center_lat", 20)),
        fly_progress,
    )
    current_framing = _framing(shot_config, progress)
    fitted_framing = fit_framing_aspect(current_framing, (int(map_size[0]), int(map_size[1])))
    # VEBAY 8.4 edit study (§13): vignette is parameterised, default 0.35
    # (was an unconditional full-strength shade). 0 disables it.
    _vignette = shot_config.get("vignette_strength", config.get("vignette_strength", 0.35))
    vignette_strength = 0.35 if _vignette is None else float(_vignette)
    map_spec = {
        "mode": "nasa_raster",
        "raster_path": str(asset),
        "provenance": source,
        "size": map_size,
        "framing": fitted_framing,
        "grade": config.get("grade", {}),
        "routes": routes if flat_projection else [],
        "markers": markers if flat_projection else [],
        "measurements": measurements if flat_projection else [],
        "control_zones": zones if flat_projection else [],
        "front_lines": fronts if flat_projection else [],
        "events": events if flat_projection else [],
        "projection": projection,
        # VEBAY 8.4: camera pitch (2-55 deg) passes through from the shot
        # config — where the Camera Compiler will put it — so the tilt the
        # map renderer already supports is reachable from the pipeline.
        # Without this the pipeline always rendered flat (pitch 0).
        "pitch": float(shot_config.get("pitch", config.get("pitch", 0)) or 0),
        "vignette_strength": vignette_strength,
        "center_lon": globe_center_lon,
        "center_lat": globe_center_lat,
        "globe_radius": globe_radius,
        "light_direction": shot_config.get("globe_light_direction", [-.42, .23, .88]),
        "boundary_dataset_path": str(boundary_path) if boundary_path else "",
        "boundary_provenance": boundary_provenance,
        "countries": countries if flat_projection else [],
        "draw_attribution": bool(config.get("draw_attribution", False)),
        "draw_all_boundaries": bool(shot_config.get("draw_all_boundaries", False)) if flat_projection else False,
        "territory_spreads": spreads if flat_projection else [],
        "military_assets": military_assets if flat_projection else [],
        "attribution": manifest["credit_line"],
    }
    imagery_runtime = dict(config.get("imagery_runtime") or {})
    if flat_projection and imagery_runtime.get("provider_id"):
        selected = imagery_provider(str(imagery_runtime["provider_id"]))
        lod = choose_zoom(selected, fitted_framing, int(map_size[0]))
        shot_plan = dict((imagery_runtime.get("plans") or {}).get(shot["id"]) or {})
        render_zoom = int(shot_plan.get("render_zoom", lod["actual_zoom"]))
        if lod["overzoom"]:
            raise RuntimeError(
                f"satellite overzoom blocked in {shot['id']}: camera {lod['camera_gsd']}m/px, "
                f"source {lod['source_resolution']}m/px"
            )
        tile_view = render_cached_viewport(
            selected, fitted_framing, render_zoom,
            (int(map_size[0]), int(map_size[1])), Path(imagery_runtime["cache_root"]),
        )
        map_spec.update({
            "raster_image": tile_view,
            "raster_path": "",
            "provenance": {
                "source_url": imagery_runtime.get("metadata_url"),
                "credit_line": imagery_runtime.get("attribution"),
                "sha256": "tile-readiness-barrier-verified",
            },
            "attribution": imagery_runtime.get("attribution"),
        })
    image, report = render_map(map_spec)
    if projection == "globe":
        report["globe_radius"] = round(globe_radius, 5)
        transition_start = float(shot_config.get("globe_to_map_start", .82))
        transition_t = smoothstep((progress - transition_start) /
                                  max(.001, transition_end - transition_start))
        if transition_t > 0:
            flat_spec = dict(map_spec)
            flat_spec.update({
                "projection": "equirectangular",
                "framing": dict(shot_config.get("framing_end") or map_spec["framing"]),
                "draw_attribution": False,
                # The globe intentionally suppresses factual overlays. Restore
                # the already-validated layers when crossfading into the flat
                # satellite projection; copying map_spec alone would preserve
                # the globe-time empty lists.
                "routes": routes,
                "markers": markers,
                "measurements": measurements,
                "control_zones": zones,
                "front_lines": fronts,
                "events": events,
                "countries": countries,
                "territory_spreads": spreads,
                "military_assets": military_assets,
            })
            flat_image, flat_report = render_map(flat_spec)
            image = Image.blend(image.convert("RGB"), flat_image.convert("RGB"), transition_t)
            report["globe_to_map"] = {
                "progress_t": round(transition_t, 4),
                "target_projection": flat_report["projection"],
                "target_framing": flat_report["framing"],
            }
    effects = dict((config.get("shot_effects") or {}).get(shot["id"]) or {})
    if effects:
        image = _atmosphere(image, effects, progress)
        report["shot_effects"] = effects
    report["asset_role"] = ("dynamic_tile_viewport" if imagery_runtime.get("provider_id")
                            else asset_record.get("role"))
    report["asset_sha256_verified"] = not bool(imagery_runtime.get("provider_id"))
    report["imagery_provider"] = imagery_runtime.get("provider_id", "nasa_bmng_legacy")
    report["provenance_manifest"] = str(provenance_path)
    report["shot_id"] = shot["id"]
    report["local_progress"] = round(progress, 4)
    panel = dict(shot_config.get("panel") or {})
    if str(config.get("layout", "")).lower() in {"fullscreen", "fullscreen_9_16", "fullscreen_16_9"}:
        panel["fullscreen"] = True
    report["panel"] = panel
    return image, report


def composite_war_map(canvas: Image.Image, timeline: dict, folder: Path,
                      shot: dict, progress: float) -> dict:
    image, report = render_war_map_layer(timeline, folder, shot, progress)
    panel = dict(report.get("panel") or {})
    if panel.get("fullscreen"):
        # render_map has already expanded the geographic framing to the exact
        # delivery aspect. Resize once to the delivery canvas: no contain,
        # letterbox, margin, or map card is allowed on this path.
        fullscreen = image.resize(canvas.size, Image.Resampling.LANCZOS)
        # The map is rendered at 2x delivery resolution, then reduced once.
        # A restrained final-pass sharpen restores coast/border readability on
        # phones without creating a crunchy halo around labels.
        fullscreen = fullscreen.filter(ImageFilter.UnsharpMask(radius=1.1, percent=118, threshold=3)).convert("RGBA")
        canvas.alpha_composite(fullscreen, (0, 0))
        report["panel_bbox"] = [0, 0, canvas.width, canvas.height]
        report["panel_in_frame"] = True
        report["fullscreen_map"] = True
        report["fit_mode"] = "cover"
        report["delivery_fill_ratio"] = 1.0
        return report
    start_width = float(panel.get("width_start", panel.get("width", .94)))
    end_width = float(panel.get("width_end", start_width))
    target_width = max(64, round(canvas.width * _lerp(start_width, end_width, progress)))
    target_height = max(32, round(image.height * target_width / image.width))
    panel_image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
    border = max(3, round(canvas.width * .006))
    framed = Image.new("RGBA", (target_width + border * 2, target_height + border * 2), (5, 10, 18, 255))
    framed.alpha_composite(panel_image.convert("RGBA"), (border, border))
    transformed = _panel_transform(
        framed,
        _lerp(panel.get("perspective_start", panel.get("perspective", .06)),
              panel.get("perspective_end", panel.get("perspective", .06)), progress),
        _lerp(panel.get("rotation_start", panel.get("rotation", 0)),
              panel.get("rotation_end", panel.get("rotation", 0)), progress),
    )
    x = round(canvas.width * _lerp(panel.get("x_start", panel.get("x", .5)),
                                   panel.get("x_end", panel.get("x", .5)), progress) - transformed.width / 2)
    y = round(canvas.height * _lerp(panel.get("y_start", panel.get("y", .5)),
                                    panel.get("y_end", panel.get("y", .5)), progress) - transformed.height / 2)
    shadow = Image.new("RGBA", transformed.size, (0, 0, 0, 0))
    shadow.putalpha(transformed.getchannel("A").filter(ImageFilter.GaussianBlur(max(8, canvas.width * .018))))
    dark = Image.new("RGBA", transformed.size, (0, 0, 0, 170))
    dark.putalpha(shadow.getchannel("A"))
    canvas.alpha_composite(dark, (x + round(canvas.width * .018), y + round(canvas.width * .024)))
    canvas.alpha_composite(transformed, (x, y))
    report["panel_bbox"] = [x, y, x + transformed.width, y + transformed.height]
    report["panel_in_frame"] = (x < canvas.width and y < canvas.height and
                                x + transformed.width > 0 and y + transformed.height > 0)
    return report
