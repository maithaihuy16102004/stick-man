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
from .map_geometry import (
    anchor_at,
    ease_segment,
    ease_segment_derivative,
    hermite_ease,
    route_reveal,
    settle_ease,
    smoothstep,
    velocity_matched_slopes,
)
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
    """Interpolate a multi-keyframe camera path inside one shot (P0-1,
    extended in VEBAY 8.5 with continuous velocity + settle).

    Waypoint: {"at": 0..1, "framing": {lon_min, lon_max, lat_min, lat_max},
    "easing": "smoothstep"|"linear"|"ease_out"|"ease_in"|"ease_in_out"|
    "ease_out_cubic"|custom cubic-bezier, "dwell": 0..1, "settle": 0..0.9}.
    ``dwell`` holds the framing from ``at`` to ``at+dwell``. A segment's
    easing comes from its destination waypoint. Waypoints are normalised so
    the path spans 0..1: a leading gap is filled from ``framing_start``
    (or the first waypoint's framing), a trailing gap from the last framing.

    Velocity (VEBAY 8.5 §4.4): the camera never jumps speed at a segment
    boundary. Interior boundaries between two moving segments share one
    velocity (mean of the two natural endpoint rates, via
    velocity_matched_slopes, evaluated as a Hermite segment); a boundary
    touching a dwell shares velocity 0, so the camera glides to a stop.
    ``settle`` (default 0.25 of the arriving segment when the waypoint has
    a dwell, else 0) decelerates the tail of the arriving segment to zero
    velocity and then holds — the Vary "point stop" (§7: slow to <2px/s,
    then hold), not a hard freeze. When the matched slopes equal the
    easing's natural endpoint slopes, the easing is evaluated exactly as
    before, so legacy waypoint paths are unchanged.
    """
    keys = ("lon_min", "lon_max", "lat_min", "lat_max")
    parsed: list[list] = []
    for waypoint in waypoints:
        framing = waypoint.get("framing") if isinstance(waypoint, dict) else None
        if not isinstance(framing, dict) or any(key not in framing for key in keys):
            raise ValueError(
                "framing waypoint requires framing with lon_min/lon_max/lat_min/lat_max")
        at = max(0.0, min(1.0, float(waypoint.get("at", 0))))
        easing = waypoint.get("easing", "smoothstep")
        frame = {key: float(framing[key]) for key in keys}
        dwell = max(0.0, float(waypoint.get("dwell", 0) or 0))
        settle = waypoint.get("settle")
        settle_frac = None if settle is None else max(0.0, min(0.9, float(settle)))
        parsed.append([at, frame, easing, dwell, settle_frac])
    if not parsed:
        raise ValueError("framing_waypoints must not be empty")
    parsed.sort(key=lambda item: item[0])
    if parsed[0][0] > 0:
        base = start if isinstance(start, dict) and all(key in start for key in keys) else parsed[0][1]
        parsed.insert(0, [0.0, {key: float(base[key]) for key in keys}, parsed[0][2], 0.0, None])
    if parsed[-1][0] < 1:
        parsed.append([1.0, dict(parsed[-1][1]), parsed[-1][2], 0.0, None])
    # Expand dwells: each waypoint with dwell>0 contributes its arrival key
    # plus a hold key at at+dwell with the same framing. The segment ending
    # at an arrival key is the one that settles into the hold.
    expanded: list[tuple[float, dict, object, bool, float | None]] = []
    for at, frame, easing, dwell, settle_frac in parsed:
        expanded.append((at, frame, easing, dwell > 0, settle_frac))
        if dwell > 0:
            end_at = min(1.0, at + dwell)
            if end_at > at:
                expanded.append((end_at, dict(frame), easing, False, None))
    expanded.sort(key=lambda item: item[0])
    segments: list[dict] = []
    for (at0, frame0, _, _, _), (at1, frame1, easing1, into_dwell, settle1) in zip(expanded, expanded[1:]):
        if at1 <= at0:
            continue
        is_dwell = all(frame0[key] == frame1[key] for key in keys)
        if settle1 is not None:
            settle_frac = settle1
        elif into_dwell:
            settle_frac = 0.25
        else:
            settle_frac = 0.0
        segments.append({
            "at0": at0, "frame0": frame0, "at1": at1, "frame1": frame1,
            "easing": easing1, "is_dwell": is_dwell, "settle_frac": settle_frac,
        })
    if not segments:
        return dict(expanded[-1][1])
    progress = max(0.0, min(1.0, float(progress)))
    if progress <= segments[0]["at0"]:
        return dict(segments[0]["frame0"])
    for index, segment in enumerate(segments):
        if progress > segment["at1"]:
            continue
        if segment["is_dwell"]:
            return dict(segment["frame0"])
        duration = segment["at1"] - segment["at0"]
        local = (progress - segment["at0"]) / duration
        easing = segment["easing"]
        natural0 = ease_segment_derivative(0.0, easing)
        natural1 = ease_segment_derivative(1.0, easing)
        if index == 0:
            start_slope = natural0
        elif segments[index - 1]["is_dwell"]:
            start_slope = 0.0
        else:
            prev = segments[index - 1]
            start_slope = velocity_matched_slopes(
                prev["easing"], easing, prev["at1"] - prev["at0"], duration)[1]
        if segment["settle_frac"] > 0:
            eased = settle_ease(local, easing, segment["settle_frac"],
                                start_slope=start_slope)
        elif index == len(segments) - 1:
            end_slope = natural1
            if abs(start_slope - natural0) < 1e-9 and abs(end_slope - natural1) < 1e-9:
                eased = ease_segment(local, easing)
            else:
                eased = hermite_ease(local, start_slope, end_slope)
        else:
            nxt = segments[index + 1]
            if nxt["is_dwell"]:
                end_slope = 0.0
            else:
                end_slope = velocity_matched_slopes(
                    easing, nxt["easing"], duration, nxt["at1"] - nxt["at0"])[0]
            if abs(start_slope - natural0) < 1e-9 and abs(end_slope - natural1) < 1e-9:
                eased = ease_segment(local, easing)
            else:
                eased = hermite_ease(local, start_slope, end_slope)
        return {key: _lerp_raw(segment["frame0"][key], segment["frame1"][key], eased)
                for key in keys}
    return dict(segments[-1]["frame1"])


def _shot_end_framing(config: dict, shot_id: str) -> dict | None:
    """The framing a shot ends on: framing_end, else its last framing
    waypoint, else its framing_start. None when the shot has no framing."""
    shots = config.get("shots") or {}
    shot = shots.get(shot_id) or {}
    if isinstance(shot.get("framing_end"), dict):
        return dict(shot["framing_end"])
    waypoints = shot.get("framing_waypoints")
    if isinstance(waypoints, list) and waypoints:
        last = waypoints[-1]
        if isinstance(last, dict) and isinstance(last.get("framing"), dict):
            return dict(last["framing"])
    if isinstance(shot.get("framing_start"), dict):
        return dict(shot["framing_start"])
    return None


def _match_previous_framing(config: dict, shot_id: str, shot_ids: list[str],
                            from_shot: str | None = None) -> tuple[str | None, dict | None]:
    """Resolve a match-framing source shot (VEBAY 8.5 §4.4, item 6).

    Returns (source shot id, framing) for the shot before ``shot_id`` —
    or for the explicitly named ``from_shot`` — so the next shot starts
    exactly where the previous one ended. (None, None) when no framing
    can be resolved; the caller then falls back to the shot's own framing
    and the layer still renders correctly when the compiler has not
    emitted any match data.
    """
    target = from_shot
    if target is None:
        if shot_id not in shot_ids:
            return None, None
        index = shot_ids.index(shot_id)
        if index == 0:
            return None, None
        target = shot_ids[index - 1]
    framing = _shot_end_framing(config, target)
    if framing is None:
        return None, None
    # The source shot's framing also shifts with its anchor (geographic
    # tracking): include the anchor displacement at progress 1, so the
    # matched start equals the framing actually on screen at its end.
    source = (config.get("shots") or {}).get(target) or {}
    anchors = source.get("anchor_waypoints", config.get("anchor_waypoints"))
    if isinstance(anchors, list) and anchors:
        now = anchor_at(anchors, 1.0)
        origin = anchor_at(anchors, 0.0)
        dlon = now["lon"] - origin["lon"]
        dlat = now["lat"] - origin["lat"]
        if dlon or dlat:
            framing = {key: framing[key] + (dlon if "lon" in key else dlat)
                       for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
    return target, framing


def _pitch_waypoints(waypoints: list, progress: float) -> float:
    """Interpolate camera pitch (degrees) along scalar waypoints.

    Waypoint: {"at": 0..1, "pitch": 0..55, "easing": ..., "dwell": 0..1}.
    Normalised to span 0..1 like framing waypoints. Pitch is clamped to
    0..55; the map renderer treats <=0 as flat and snaps (0, 2) to 2.
    """
    points: list[tuple[float, float, object]] = []
    for waypoint in waypoints:
        if not isinstance(waypoint, dict) or "pitch" not in waypoint:
            raise ValueError("pitch waypoint requires pitch")
        at = max(0.0, min(1.0, float(waypoint.get("at", 0))))
        pitch = max(0.0, min(55.0, float(waypoint["pitch"])))
        easing = waypoint.get("easing", "smoothstep")
        points.append((at, pitch, easing))
        dwell = max(0.0, float(waypoint.get("dwell", 0) or 0))
        if dwell > 0:
            end_at = min(1.0, at + dwell)
            if end_at > at:
                points.append((end_at, pitch, easing))
    if not points:
        raise ValueError("pitch_waypoints must not be empty")
    points.sort(key=lambda point: point[0])
    if points[0][0] > 0:
        points.insert(0, (0.0, points[0][1], points[0][2]))
    if points[-1][0] < 1:
        points.append((1.0, points[-1][1], points[-1][2]))
    progress = max(0.0, min(1.0, float(progress)))
    if progress <= points[0][0]:
        return points[0][1]
    for (at0, pitch0, _), (at1, pitch1, easing) in zip(points, points[1:]):
        if at1 <= at0:
            continue
        if progress <= at1:
            local = ease_segment((progress - at0) / (at1 - at0), easing)
            return pitch0 + (pitch1 - pitch0) * local
    return points[-1][1]


def _pitch_value(shot_config: dict, config: dict, progress: float) -> float:
    """Camera pitch for this frame (VEBAY 8.5 §4.4, item 5).

    Priority: pitch_waypoints > pitch_start->pitch_end (with pitch_easing)
    > static pitch > 0 (flat, the Vary default). Tilt only happens when an
    episode asks for it explicitly; every transition is eased, never a jump.
    """
    waypoints = shot_config.get("pitch_waypoints", config.get("pitch_waypoints"))
    if isinstance(waypoints, list) and waypoints:
        return _pitch_waypoints(waypoints, progress)
    if ("pitch_start" in shot_config or "pitch_end" in shot_config
            or "pitch_start" in config or "pitch_end" in config):
        start = float(shot_config.get("pitch_start", config.get("pitch_start", 0)) or 0)
        end = float(shot_config.get("pitch_end", config.get("pitch_end", start)) or 0)
        easing = str(shot_config.get("pitch_easing", config.get("pitch_easing", "smoothstep")))
        value = start + (end - start) * ease_segment(progress, easing)
        return max(0.0, min(55.0, value))
    return max(0.0, min(55.0, float(shot_config.get("pitch", config.get("pitch", 0)) or 0)))


def _framing(config: dict, progress: float) -> dict:
    start = config.get("framing_start", config.get("framing"))
    waypoints = config.get("framing_waypoints")
    if isinstance(waypoints, list) and waypoints:
        framing = _framing_waypoints(waypoints, start, progress)
    elif not isinstance(start, dict):
        raise ValueError("NASA map shot requires framing or framing_start")
    else:
        end = config.get("framing_end", start)
        framing = {key: _lerp(start[key], end[key], progress)
                   for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
    # Geographic tracking (VEBAY 8.5 §4.4, item 4): anchor_waypoints is a
    # list of {"lon", "lat", "at"} (or [lon, lat, at] triples). The framing
    # centre follows the anchor: the whole framing shifts by the anchor's
    # displacement from its position at progress 0, so the camera tracks a
    # moving object/route instead of framing a fixed window.
    anchors = config.get("anchor_waypoints")
    if isinstance(anchors, list) and anchors:
        # A waypoint dwell is a camera stop, and the anchor must stop with
        # it — but a hard clamp would snap the anchor forward on dwell exit
        # and cut its velocity to zero on entry. So the anchor offset eases
        # to its hold value over the same settle window the framing uses
        # before the dwell, holds through it, and eases back to live
        # tracking over a symmetric window after it. Position and velocity
        # stay continuous at both ends; outside any dwell the anchor is
        # followed exactly (so match framing at progress 1 still agrees).
        live = anchor_at(anchors, progress)
        held_at: float | None = None
        hold = 1.0
        if isinstance(waypoints, list):
            prev_at = 0.0
            for waypoint in waypoints:
                if not isinstance(waypoint, dict):
                    continue
                at = max(0.0, min(1.0, float(waypoint.get("at", 0))))
                dwell = max(0.0, float(waypoint.get("dwell", 0) or 0))
                if dwell > 0:
                    settle = waypoint.get("settle")
                    settle_frac = 0.25 if settle is None else max(0.0, min(0.9, float(settle)))
                    window = settle_frac * max(1e-9, at - prev_at)
                    dwell_end = min(1.0, at + dwell)
                    if at <= progress <= dwell_end:
                        held_at, hold = at, 0.0
                        break
                    if window > 0 and at - window <= progress < at:
                        candidate = 1.0 - smoothstep((progress - (at - window)) / window)
                        if candidate < hold:
                            held_at, hold = at, candidate
                    elif window > 0 and dwell_end < progress <= dwell_end + window:
                        candidate = smoothstep((progress - dwell_end) / window)
                        if candidate < hold:
                            held_at, hold = at, candidate
                prev_at = at
        if held_at is not None and hold < 1.0:
            held = anchor_at(anchors, held_at)
            now = {"lon": held["lon"] + hold * (live["lon"] - held["lon"]),
                   "lat": held["lat"] + hold * (live["lat"] - held["lat"])}
        else:
            now = live
        origin = anchor_at(anchors, 0.0)
        dlon = now["lon"] - origin["lon"]
        dlat = now["lat"] - origin["lat"]
        if dlon or dlat:
            framing = {key: framing[key] + (dlon if "lon" in key else dlat)
                       for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
    return framing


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
        # EP_061 (episode-local, this copy only): marker fade-out + base
        # opacity. Layers must crossfade, not pop, at shot boundaries
        # (EP_060 audit: hard cuts at every shot change). "opacity" < 1
        # renders a semi-transparent (ghost) marker; "fade_out_shot" with
        # fade_out_start/end ramps opacity 1 -> 0 inside that shot.
        opacity = float(item.get("opacity", 1.0))
        fade_shot = str(item.get("fade_out_shot", "")).strip()
        if fade_shot and fade_shot in shot_ids:
            current, trigger = shot_ids.index(shot["id"]), shot_ids.index(fade_shot)
            if current > trigger:
                opacity = 0.0
            elif current == trigger:
                start = float(item.get("fade_out_start", 0.0))
                end = float(item.get("fade_out_end", 1.0))
                opacity *= 1.0 - smoothstep((progress - start) / max(.001, end - start))
        item["opacity"] = max(0.0, min(1.0, opacity))
        if reveal > 0 and item["opacity"] > 0.01:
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
            # EP_061 v3 P2-5: zone fade-out — the ghost formation polygon
            # must not pop off at the S06/S07 boundary (GPT R1: it
            # vanished abruptly at frame 1860). Same ramp as markers.
            fade_shot = str(item.get("fade_out_shot", "")).strip()
            if fade_shot and fade_shot in shot_ids:
                current, trigger = shot_ids.index(shot["id"]), shot_ids.index(fade_shot)
                if current > trigger:
                    item["progress_t"] = 0.0
                elif current == trigger:
                    start = float(item.get("fade_out_start", 0.0))
                    end = float(item.get("fade_out_end", 1.0))
                    item["progress_t"] *= 1.0 - smoothstep((progress - start) / max(.001, end - start))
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
        # EP_061 fix (episode-local, this copy only): country fills/borders
        # used to re-reveal from 0 in EVERY shot (reveal was computed from
        # per-shot progress with no reveal_shot handling) — the whole map
        # blinked at every shot boundary (preview diff 8.0-9.4 vs median
        # 0.28, i.e. the EP_060 "hard cut at every shot change" signature).
        # With reveal_shot set, the reveal runs once in that shot and the
        # layer stays at 1.0 in later shots, like markers.
        reveal_shot = str(item.get("reveal_shot", "")).strip()
        start = float(item.get("reveal_start", .08))
        end = float(item.get("reveal_end", .55))
        if reveal_shot and reveal_shot in shot_ids:
            current, trigger = shot_ids.index(shot["id"]), shot_ids.index(reveal_shot)
            if current < trigger:
                reveal = 0.0
            elif current > trigger:
                reveal = 1.0
            else:
                reveal = smoothstep((progress - start) / max(.001, end - start))
        else:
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
    # Match framing (VEBAY 8.5 §4.4, item 6): when this shot asks for it
    # (match_previous_framing, or framing_start_shot naming a shot) and
    # has no explicit framing_start, start exactly where that shot ended.
    # Without any match request the shot's own framing is used unchanged.
    effective_shot_config = dict(shot_config)
    if "anchor_waypoints" not in effective_shot_config and "anchor_waypoints" in config:
        effective_shot_config["anchor_waypoints"] = config["anchor_waypoints"]
    match_info: dict | None = None
    if not isinstance(effective_shot_config.get("framing_start"), dict) and \
            not isinstance(effective_shot_config.get("framing"), dict):
        from_shot = effective_shot_config.get("framing_start_shot")
        if isinstance(from_shot, str) and from_shot:
            source_id, matched = _match_previous_framing(
                config, shot["id"], shot_ids, from_shot=from_shot)
        elif effective_shot_config.get("match_previous_framing"):
            source_id, matched = _match_previous_framing(config, shot["id"], shot_ids)
        else:
            source_id, matched = None, None
        if matched is not None:
            effective_shot_config["framing_start"] = matched
            match_info = {"from_shot": source_id, "framing": matched}
    current_framing = _framing(effective_shot_config, progress)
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
        # VEBAY 8.5: camera pitch (0-55 deg) is interpolated per frame —
        # pitch_waypoints or pitch_start->pitch_end with easing, default 0
        # (flat, Vary style); tilt only when the episode asks explicitly.
        "pitch": _pitch_value(shot_config, config, progress),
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
    anchors = shot_config.get("anchor_waypoints", config.get("anchor_waypoints"))
    if isinstance(anchors, list) and anchors:
        report["camera_anchor"] = anchor_at(anchors, progress)
    if match_info is not None:
        report["match_framing"] = match_info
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
