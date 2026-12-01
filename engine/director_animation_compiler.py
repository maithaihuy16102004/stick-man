"""Compile a validated Gemini plan into the one production timeline.

This module is episode agnostic.  It connects existing map, overlay,
editorial and audio capabilities; unsupported or unresolved requests are
recorded as SKIPPED/FAILED and are never replaced with a generic zoom.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .original_sfx_kit import generate_kit
from .original_bgm import generate_documentary_bed


ENGINE_VERSION = "8.3.0"
SFX_MAP = {
    "whoosh": "whoosh_transition", "border_reveal": "whoosh_transition",
    "image_reveal": "pop_ui", "soft_pop": "pop_ui", "data_accent": "pop_ui",
    "riser": "riser_short", "impact_low": "impact_low",
    "route_trace": "route_trace", "route_pulse": "location_ping",
    "territory_reveal": "route_trace", "frontline_move": "route_trace",
    "location_ping": "location_ping",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _shot_for(second: float, shots: list[dict[str, Any]], fps: int) -> dict[str, Any] | None:
    for shot in shots:
        if shot["start_frame"] / fps <= second < shot["end_frame"] / fps:
            return shot
    return shots[-1] if shots and second <= shots[-1]["end_frame"] / fps + .15 else None


def _ready_assets(research: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item.get("id")): item for item in research.get("assets", [])
            if item.get("status") == "READY" and item.get("path")}


def _photo_caption(asset: dict[str, Any], request: dict[str, Any], target: str) -> str:
    """Return concise editorial copy, never a crawler filename or page title."""
    # The director's `target` is an internal layer name and may legitimately be
    # "... visual" or "... cutaway". Viewer copy must come from the spoken
    # entity instead of leaking those production labels into final frames.
    clean = str(request.get("spoken_trigger") or "").strip()
    if not clean:
        clean = re.sub(r"\b(?:visual|photo|image|cutaway|landscape)\b", " ",
                       re.sub(r"[_-]+", " ", target), flags=re.I).strip()
    return clean.upper()[:64]


def _scaled_framing(framing: dict[str, Any], scale: float,
                    shift_x: float = 0.0, shift_y: float = 0.0) -> dict[str, float]:
    lon_mid = (float(framing["lon_min"]) + float(framing["lon_max"])) / 2 + shift_x
    lat_mid = (float(framing["lat_min"]) + float(framing["lat_max"])) / 2 + shift_y
    lon_half = (float(framing["lon_max"]) - float(framing["lon_min"])) * scale / 2
    lat_half = (float(framing["lat_max"]) - float(framing["lat_min"])) * scale / 2
    lon_min, lon_max = lon_mid - lon_half, lon_mid + lon_half
    lat_min, lat_max = lat_mid - lat_half, lat_mid + lat_half
    if lon_max > 180.0:
        lon_min -= lon_max - 180.0
        lon_max = 180.0
    if lon_min < -180.0:
        lon_max += -180.0 - lon_min
        lon_min = -180.0
    if lat_max > 90.0:
        lat_min -= lat_max - 90.0
        lat_max = 90.0
    if lat_min < -90.0:
        lat_max += -90.0 - lat_min
        lat_min = -90.0
    return {"lon_min": lon_min, "lon_max": lon_max,
            "lat_min": lat_min, "lat_max": lat_max}


def _compile_camera_events(shot_config: dict[str, Any], actions: list[dict[str, Any]],
                           shot_duration: float, shot_start: float = 0.0) -> None:
    """Translate Gemini semantics into the map renderer's real camera fields."""
    names = {str(item.get("action", "")) for item in actions}
    # A local/regional fly-to stays on the satellite surface.  Re-entering a
    # globe between two nearby beats breaks geographic continuity and creates
    # the repetitive zoom-reset rhythm the benchmark explicitly avoids.
    globe_requested = "earth_reveal" in names or (
        "fly_to" in names and str(shot_config.get("projection", "")).lower() == "globe"
    )
    if globe_requested:
        shot_config["projection"] = "globe"
        shot_config["globe_radius_start"] = min(float(shot_config.get("globe_radius", .41)), .34)
        shot_config["globe_radius_end"] = max(float(shot_config.get("globe_radius", .41)), 1.05)
        target_lon = float(shot_config.get("center_lon", 0.0))
        target_lat = float(shot_config.get("center_lat", 20.0))
        # Start close enough to establish the destination region before the
        # fly-in; a quarter-turn start frequently showed the wrong continent.
        relative_start = target_lon - 45.0
        if relative_start < -180:
            relative_start += 360
        shot_config["center_lon_start"] = relative_start
        shot_config["center_lon_end"] = target_lon
        shot_config["center_lat_start"] = max(-45.0, min(45.0, target_lat - 18.0))
        shot_config["center_lat_end"] = target_lat
        # Reference pacing: the globe establishes geography, then gets out of
        # the way. Express the cap in seconds so long shots do not produce a
        # multi-second globe slideshow.
        transition_start_sec = 1.15 if "fly_to" in names else 1.35
        transition_end_sec = min(1.75, transition_start_sec + .42)
        shot_config["globe_to_map_start"] = min(.86, transition_start_sec / max(.1, shot_duration))
        shot_config["globe_to_map_end"] = min(.96, transition_end_sec / max(.1, shot_duration))
    framing_start = dict(shot_config.get("framing_start") or {})
    framing_end = dict(shot_config.get("framing_end") or framing_start)
    if framing_start and framing_end:
        # VEBAY 8.4 edit study (P0-1): two or more framing moves in one
        # beat become a multi-keyframe camera path. Each move contributes
        # two waypoints — (at, framing before) and (at+duration, framing
        # after) — so the shot flies through several framings instead of
        # one linear lerp. Action times are absolute plan seconds and are
        # converted to shot ratios here. A single move keeps the legacy
        # behaviour (scale framing_end only). Globe shots skip waypoints:
        # the globe branch above owns that camera.
        framing_moves = [item for item in actions
                         if str(item.get("action", "")) in
                         {"push_in", "pull_back", "pan", "fly_to", "hold"}]
        if globe_requested:
            framing_moves = []
        if len(framing_moves) >= 2:
            waypoints: list[dict[str, Any]] = []
            current = dict(framing_start)
            for move in framing_moves:
                action = str(move.get("action", ""))
                easing = str(move.get("easing", "smoothstep"))
                at = max(0.0, min(1.0, (float(move.get("at", 0)) - shot_start)
                                   / max(.001, shot_duration)))
                duration = max(0.0, min(1.0, float(move.get("duration", 0))
                                        / max(.001, shot_duration)))
                end_at = max(at, min(1.0, at + duration))
                if action == "hold":
                    waypoints.append({"at": at, "framing": dict(current), "easing": easing})
                    waypoints.append({"at": end_at, "framing": dict(current), "easing": easing})
                    continue
                if action == "push_in":
                    nxt = _scaled_framing(current, .82)
                elif action == "pull_back":
                    nxt = _scaled_framing(current, 1.35)
                elif action == "pan":
                    width = float(current["lon_max"]) - float(current["lon_min"])
                    nxt = _scaled_framing(current, .94, width * .28)
                else:  # fly_to
                    nxt = _scaled_framing(current, .76)
                waypoints.append({"at": at, "framing": dict(current), "easing": easing})
                waypoints.append({"at": end_at, "framing": nxt, "easing": easing})
                current = nxt
            shot_config["framing_waypoints"] = waypoints
            shot_config["framing_end"] = dict(current)
            return
        if "push_in" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, .82)
        elif "pull_back" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, 1.35)
        elif "pan" in names:
            width = float(framing_start["lon_max"]) - float(framing_start["lon_min"])
            shot_config["framing_end"] = _scaled_framing(framing_end, .94, width * .28)
        elif "fly_to" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, .76)


def _stagger_photo_after_marker(base: dict[str, Any], marker_at: float | None,
                                shot_start: float, shot_duration: float) -> dict[str, Any]:
    """Reserve a readable pin beat before its evidence photo expands.

    The pin needs time for halo -> anchor -> connector -> label.  Preserve the
    authored photo hold where possible, then fit it inside the shot.
    """
    if marker_at is None:
        return base
    current_delay = float(base["delay"])
    hold = max(.18, float(base["end"]) - current_delay)
    # Shorts need a readable pin, not a long empty map hold. Complete
    # halo -> anchor -> connector in roughly 0.75-0.85 s, then let the
    # evidence image become principal picture.
    desired_delay = (float(marker_at) - shot_start + min(.85, shot_duration * .20)) / max(.001, shot_duration)
    if desired_delay <= current_delay:
        return base
    result = dict(base)
    result["delay"] = min(.76, desired_delay)
    result["end"] = min(.98, max(result["delay"] + .22, result["delay"] + hold))
    return result


def compile_director_plan(episode: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    director_path = episode / "ai" / "director_plan.json"
    research_path = episode / "ai" / "research_report.json"
    if not director_path.is_file():
        raise FileNotFoundError("ai/director_plan.json missing before animation compilation")
    if not research_path.is_file():
        raise FileNotFoundError("ai/research_report.json missing before animation compilation")
    director = json.loads(director_path.read_text(encoding="utf-8"))
    research = json.loads(research_path.read_text(encoding="utf-8"))
    if director.get("provider") != "gemini" or director.get("fallback_used") is not False:
        raise ValueError("animation compiler requires a real non-fallback Gemini plan")

    config_path = episode / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    direction_path = episode / "generated" / "gemini" / "map_direction_analysis.json"
    direction = json.loads(direction_path.read_text(encoding="utf-8")) if direction_path.is_file() else {}
    base_camera_shots = dict(direction.get("shots") or {})
    overlays: dict[str, list[dict[str, Any]]] = {shot["id"]: [] for shot in timeline["shots"]}
    shot_sfx: dict[str, list[str]] = {shot["id"]: [] for shot in timeline["shots"]}
    editorial: dict[str, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    assets = _ready_assets(research)
    requests = {item["id"]: item for item in director["plan"].get("asset_requests", [])}
    map_layer = config.setdefault("scene", {}).setdefault("map_layer", {})
    map_layer["renderer"] = "SATELLITE_TILE_MAP"
    imagery_decisions = list(director["plan"].get("imagery_decisions") or [])
    imagery_config = map_layer.setdefault("imagery", {})
    imagery_config.setdefault("provider", "auto")
    imagery_config["gemini_decisions"] = imagery_decisions
    imagery_config["policy"] = "local_registry_verifies_provider_metadata_and_blocks_overzoom"
    if imagery_config.get("provider") == "auto" and imagery_decisions:
        from .imagery_providers import resolve_provider
        for decision in imagery_decisions:
            candidate = str(decision.get("recommended_provider_id", ""))
            scale = str(decision.get("desired_visual_scale", "regional"))
            try:
                resolution = resolve_provider(visual_scale=scale, requested_provider=candidate)
            except ValueError:
                continue
            if resolution["status"] == "READY":
                imagery_config["provider"] = candidate
                imagery_config["selected_from_beat"] = decision.get("beat_id")
                break
    map_layer["grade"] = {"saturation": 1.02, "contrast": 1.06,
                          "brightness": 1.09, "shadow_gamma": .82}
    authored_map_layer = timeline.get("scene", {}).get("map_layer", {})
    for key in ("markers", "routes", "measurements", "countries", "front_lines",
                "control_zones", "territory_spreads", "events", "military_assets",
                "effect_data_audit"):
        if key not in map_layer and key in authored_map_layer:
            map_layer[key] = json.loads(json.dumps(authored_map_layer[key]))
    fps = int(timeline["fps"])
    photo_assets = [item for identifier, item in assets.items()
                    if requests.get(identifier, {}).get("kind") in {"historical_photo", "documentary_photo"}]
    flag_assets = [item for identifier, item in assets.items()
                   if requests.get(identifier, {}).get("kind") == "flag"]
    photo_layout_index = 0

    def country_style(target: str, shot_id: str, delay: float, end: float,
                      *, flag: dict[str, Any] | None = None) -> dict[str, Any]:
        name = re.sub(r"\b(?:boundary|border|territory|country|national flag)\b", " ",
                      target, flags=re.I)
        name = " ".join(name.split()).strip() or target
        countries = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("countries", [])
        item = next((entry for entry in countries
                     if str(entry.get("name", "")).casefold() == name.casefold()), None)
        if item is None:
            hue = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:6], 16)
            color = [70 + (hue >> 16) % 110, 90 + (hue >> 8) % 120, 90 + hue % 120]
            item = {"name": name, "color": color, "alpha": 74,
                    "border_color": [255, 236, 172], "border_alpha": 245,
                    "border_width": 4, "visible_shots": [shot_id],
                    "focus_dim_alpha": 30,
                    "reveal_shot": shot_id, "reveal_start": delay, "reveal_end": end}
            countries.append(item)
        elif shot_id not in item.setdefault("visible_shots", []):
            item["visible_shots"].append(shot_id)
        item.setdefault("focus_dim_alpha", 30)
        if flag:
            item.update({"flag_path": flag["path"], "flag_sha256": flag.get("sha256"),
                         "flag_license": flag.get("license"), "flag_source_url": flag.get("page_url"),
                         "flag_alpha": 176, "flag_scale_mode": "contain"})
        return item

    def event(kind: str, beat_id: str, shot_id: str | None, payload: dict[str, Any],
              status: str, reason: str = "") -> None:
        events.append({
            "id": f"{beat_id}_{kind}_{len(events)+1:03d}", "kind": kind,
            "beat_id": beat_id, "shot_id": shot_id, "payload": payload,
            "status": status, "reason": reason,
        })

    def sourced_geometry(layer_name: str, graphic: dict[str, Any], shot_id: str) -> dict | None:
        """Resolve a Gemini request to existing verified map geometry only."""
        candidates = list(map_layer.get(layer_name) or [])
        geometry_id = str(graphic.get("geometry_id") or "").strip()
        if geometry_id:
            return next((item for item in candidates if str(item.get("id")) == geometry_id), None)
        target_words = set(re.findall(r"[a-z0-9]+", unicodedata.normalize(
            "NFKD", str(graphic.get("target", "")).casefold())))
        visible = [item for item in candidates if
                   not item.get("visible_shots") or shot_id in item.get("visible_shots", [])]
        scored = []
        for item in visible:
            haystack = " ".join(str(item.get(key, "")) for key in
                                ("id", "label", "type", "start_label", "end_label"))
            words = set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", haystack.casefold())))
            scored.append((len(target_words & words), item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        if scored and scored[0][0] > 0:
            return scored[0][1]
        return visible[0] if len(visible) == 1 else None

    for beat in director["plan"]["beats"]:
        beat_id = beat["id"]
        shot = _shot_for(float(beat["start"]), timeline["shots"], fps)
        if not shot:
            event("beat", beat_id, None, beat, "FAILED", "beat does not map to a compiled shot")
            continue
        shot_id = shot["id"]
        span = max(.001, (shot["end_frame"] - shot["start_frame"]) / fps)
        shot_start = shot["start_frame"] / fps
        camera_actions = []
        for camera in beat.get("camera", []):
            camera_actions.append(camera)
            event("camera", beat_id, shot_id, camera, "COMPILED")
        if camera_actions:
            shot_config = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("shots", {}).setdefault(shot_id, {})
            # Rebase on Gemini's immutable camera analysis on every compile.
            # Without this, repeated Generate clicks compound push-in scaling.
            if shot_id in base_camera_shots:
                shot_config.clear()
                shot_config.update(json.loads(json.dumps(base_camera_shots[shot_id])))
            shot_config["director_camera_events"] = camera_actions
            _compile_camera_events(shot_config, camera_actions, span, shot_start)

        beat_graphics = list(beat.get("graphics", []))
        beat_has_photo = any(item.get("kind") == "photo_popup" for item in beat_graphics)
        marker_times = [float(item["at"]) for item in beat_graphics if item.get("kind") == "marker"]
        marker_at = min(marker_times) if marker_times else None
        for graphic in beat_graphics:
            kind = graphic["kind"]
            delay = max(0.0, min(.88, (float(graphic["at"]) - shot_start) / span))
            end = max(delay + .08, min(.98, (float(graphic["at"]) +
                                             float(graphic["duration"]) - shot_start) / span))
            base = {"delay": delay, "end": end,
                    "reveal": max(.06, min(.32, float(graphic["duration"]) / span * .24)),
                    "easing": graphic.get("easing", "smoothstep"),
                    "mask": graphic.get("mask", "none"),
                    "stagger": float(graphic.get("stagger", 0.0))}
            if kind in {"kinetic_text", "data_callout", "timeline"}:
                overlays[shot_id].append({"type": ("data_callout" if kind == "data_callout" else "kinetic_popup"),
                                          "text": graphic["target"],
                                          "style": graphic["style"],
                                          "contrast_boost": kind == "data_callout", **base})
                normalized_target = "".join(char for char in unicodedata.normalize(
                    "NFKD", str(graphic["target"]).casefold()) if not unicodedata.combining(char))
                target_words = set(re.findall(r"\w+", normalized_target))
                configured_markers = (config.setdefault("scene", {}).setdefault("map_layer", {})
                                      .get("markers") or [])
                for marker in configured_markers:
                    visible = marker.get("visible_shots") or marker.get("visible_in_shots") or []
                    label = str(marker.get("label") or "").strip()
                    normalized_label = "".join(char for char in unicodedata.normalize(
                        "NFKD", label.casefold()) if not unicodedata.combining(char))
                    label_words = set(re.findall(r"\w+", normalized_label))
                    if label and (not visible or shot_id in visible) and label_words & target_words:
                        marker.setdefault("source_label", label)
                        marker["label"] = ""
                event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "kinetic_headline":
                headline = str(graphic.get("title") or graphic.get("label") or
                               graphic["target"]).strip()
                overlays[shot_id].append({"type": "kinetic_headline",
                                          "text": headline,
                                          "accent_words": [max(0, len(headline.split()) - 1)],
                                          **base})
                event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "area_comparison":
                items = list(graphic.get("items") or [])
                if len(items) != 2:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "area comparison requires exactly two positive authored values")
                else:
                    overlays[shot_id].append({"type": "area_comparison",
                                              "title": graphic.get("title") or graphic["target"],
                                              "ratio_label": graphic.get("ratio_label") or "",
                                              "items": items, **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind in {"ranking_bars", "donut_chart"}:
                # VEBAY 8.4 edit study (P0-4): the renderer has ranking_bars
                # (TEST D) and donut_chart; the compiler could not emit
                # either. Same two-item ComparisonItem shape as
                # area_comparison; invalid items are SKIPPED, never invented.
                items = list(graphic.get("items") or [])
                if len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          f"{kind} requires exactly two positive authored values")
                else:
                    overlays[shot_id].append({"type": kind,
                                              "title": graphic.get("title") or graphic["target"],
                                              "items": items, **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "photo_popup":
                base = _stagger_photo_after_marker(base, marker_at, shot_start, span)
                requested_id = str(graphic.get("asset_id") or "").strip()
                asset = assets.get(requested_id) if requested_id else None
                if asset and requests.get(requested_id, {}).get("kind") not in {"historical_photo", "documentary_photo"}:
                    asset = None
                if asset is None and photo_assets:
                    target_words = set(re.findall(r"\w+", str(graphic.get("target", "")).casefold()))
                    asset = max(photo_assets, key=lambda item: len(target_words & set(re.findall(
                        r"\w+", " ".join(str(item.get(key, "")) for key in ("id", "title", "query")).casefold()))))
                if asset in photo_assets:
                    photo_assets.remove(asset)
                if asset:
                    shot_map_config = (config.get("scene", {}).get("map_layer", {})
                                       .get("shots", {}).get(shot_id, {}))
                    if str(shot_map_config.get("projection", "")) == "globe":
                        base["delay"] = max(base["delay"],
                                            float(shot_map_config.get("globe_to_map_start", .68)) + .04)
                        base["end"] = max(base["end"], min(.99, base["delay"] + .22))
                    base["end"] = min(.99, max(base["end"],
                                               base["delay"] + min(.46, 2.65 / span)))
                    request = requests.get(str(asset.get("id")), {})
                    source_width = float(asset.get("width") or 0)
                    source_height = float(asset.get("height") or 0)
                    canvas_ratio = float(timeline.get("width", 1080)) / float(timeline.get("height", 1920))
                    card_height = (.86 * canvas_ratio * source_height / source_width
                                   if source_width > 0 and source_height > 0 else .32)
                    caption = (str(graphic.get("title") or graphic.get("label") or "").strip()
                               or _photo_caption(asset, request, str(graphic["target"])))
                    normalized_photo_target = set(re.findall(r"\w+", unicodedata.normalize(
                        "NFKD", str(graphic["target"]).casefold())))
                    photo_anchor_marker = None
                    for marker in map_layer.get("markers") or []:
                        marker_words = set(re.findall(r"\w+", unicodedata.normalize(
                            "NFKD", str(marker.get("label", "")).casefold())))
                        if shot_id in (marker.get("visible_shots") or []) and marker_words & normalized_photo_target:
                            marker["label_hide_after"] = base["delay"]
                            photo_anchor_marker = marker
                    selection = dict(asset.get("selection") or {})
                    requested_presentation = str(graphic.get("presentation") or "map_layer")
                    if requested_presentation == "map_layer":
                        requested_presentation = str(selection.get("presentation") or "marker_expansion")
                    if requested_presentation in {"map_layer", "marker_expansion", "full_bleed_cutaway"}:
                        requested_presentation = "side_card"
                    anchor_x = float(graphic["position"][0]) if graphic.get("position") else .5
                    anchor_y = float(graphic["position"][1]) if graphic.get("position") else .5
                    has_geo_anchor = False
                    if photo_anchor_marker:
                        framing = shot_map_config.get("framing_end") or shot_map_config.get("framing_start") or {}
                        if all(key in framing for key in ("lon_min", "lon_max", "lat_min", "lat_max")):
                            lon_span = max(.001, float(framing["lon_max"]) - float(framing["lon_min"]))
                            lat_span = max(.001, float(framing["lat_max"]) - float(framing["lat_min"]))
                            anchor_x = (float(photo_anchor_marker["lon"]) - float(framing["lon_min"])) / lon_span
                            anchor_y = (float(framing["lat_max"]) - float(photo_anchor_marker["lat"])) / lat_span
                            anchor_x = max(.12, min(.88, anchor_x))
                            anchor_y = max(.12, min(.88, anchor_y))
                            has_geo_anchor = True
                    layout = photo_layout_index % 2
                    photo_layout_index += 1
                    overlays[shot_id].append({
                        "type": "reference_photo", "path": asset["path"],
                        "asset_id": asset.get("id"),
                        "caption": caption,
                        "credit": asset.get("creator") or asset.get("license") or "",
                        "draw_credit": False, "width": (.82 if layout == 0 else .64),
                        "height": (.34 if layout == 0 else max(.22, min(.30, card_height))),
                        "fit_mode": "cover",
                        "presentation": ("split_screen_top" if layout == 0 else "side_card"),
                        "transition_out": graphic.get("transition_out", "fade_to_map"),
                        "anchor_to": graphic.get("anchor_to"),
                        "crop_anchor": selection.get("crop_anchor", [.5, .5]),
                        "motion_model": ("geographic_parallax" if photo_anchor_marker
                                         else "documentary_parallax"),
                        "reveal_style": graphic.get("style", "fade"),
                        "x": (.5 if layout == 0 else .66),
                        "y": (.22 if layout == 0 else .43),
                        # Preserve the geographic origin even when evidence is
                        # presented as a phone-safe card.  The renderer uses it
                        # for a trim-path connector and location pulse, making
                        # the photo read as evidence for the map—not a random
                        # slideshow insert.
                        **({"source_x": anchor_x, "source_y": anchor_y,
                            "geographic_connector": True} if has_geo_anchor else {}),
                        **({"width": float(graphic["size"][0]),
                            "height": float(graphic["size"][1])} if graphic.get("size") else {}),
                        **{**base, "reveal": max(.24, base["reveal"])},
                    })
                    event(kind, beat_id, shot_id, {**graphic, "asset_path": asset["path"]}, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED", "no verified researched photo resolved")
            elif kind in {"border_trace", "territory_fill", "flag_territory"}:
                requested_id = str(graphic.get("asset_id") or "").strip()
                flag = assets.get(requested_id) if kind == "flag_territory" and requested_id else None
                if flag and requests.get(requested_id, {}).get("kind") != "flag":
                    flag = None
                if flag is None and kind == "flag_territory" and flag_assets:
                    flag = flag_assets[0]
                if flag in flag_assets:
                    flag_assets.remove(flag)
                visible_markers = [marker for marker in map_layer.get("markers") or []
                                   if shot_id in (marker.get("visible_shots") or [])]
                if kind == "territory_fill" and len(visible_markers) >= 2:
                    span = max(.08, end - delay)
                    for marker_index, marker in enumerate(visible_markers):
                        marker["reveal_shot"] = shot_id
                        marker["reveal_start"] = min(.82, delay + span * marker_index /
                                                     max(2, len(visible_markers) + 1))
                        marker["reveal_end"] = min(.96, marker["reveal_start"] + .16)
                        marker["director_reveal_assigned"] = True
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "staggered_named_location_sequence",
                           "marker_count": len(visible_markers)}, "COMPILED")
                    continue
                style = country_style(str(graphic["target"]), shot_id, delay, end, flag=flag)
                style["border_reveal"] = kind in {"border_trace", "flag_territory"}
                style["fill_reveal"] = kind in {"territory_fill", "flag_territory"}
                if kind == "flag_territory" and not flag:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "no verified flag asset; sourced boundary highlight still compiled")
                else:
                    if kind == "flag_territory" and flag:
                        badge_label = str(graphic.get("label") or graphic.get("country") or
                                          style["name"]).strip().upper()
                        overlays[shot_id].append({
                            "type": "flag_badge", "path": flag["path"],
                            "asset_id": flag.get("id"), "label": badge_label,
                            "x": .5, "y": .12, "width": .23,
                            "delay": max(.02, delay - .05), "end": min(.98, end + .20),
                            "reveal": .18, "easing": "back",
                        })
                    event(kind, beat_id, shot_id, {**graphic, "country": style["name"]}, "COMPILED")
            elif kind == "geographic_measurement":
                country = str(graphic.get("country") or "").strip()
                label = str(graphic.get("label") or graphic.get("target") or "").strip()
                if not country:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "measurement requires a sourced country name; coordinate invention forbidden")
                else:
                    measurements = config.setdefault("scene", {}).setdefault(
                        "map_layer", {}).setdefault("measurements", [])
                    measurements.append({"id": f"measure_{len(measurements)+1:03d}",
                                         "country": country, "label": label,
                                         "descriptor": str(graphic.get("title") or "").strip(),
                                         "visible_shots": [shot_id], "reveal_shot": shot_id,
                                         "reveal_start": delay, "reveal_end": end,
                                         "color": [255, 214, 76], "line_width": 3})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind in {"route", "frontline", "control_zone", "territory_spread"}:
                layer_name = {"route": "routes", "frontline": "front_lines",
                              "control_zone": "control_zones",
                              "territory_spread": "territory_spreads"}[kind]
                geometry = sourced_geometry(layer_name, graphic, shot_id)
                if geometry:
                    geometry.setdefault("visible_shots", [])
                    if shot_id not in geometry["visible_shots"]:
                        geometry["visible_shots"].append(shot_id)
                    geometry.update({
                        "reveal_shot": shot_id,
                        "reveal_start": delay,
                        "reveal_end": min(.98, max(delay + .12, end)),
                        "easing": graphic.get("easing", "smoothstep"),
                    })
                    if kind == "route":
                        semantic = str(graphic.get("visualization_type") or "")
                        semantic_to_type = {
                            "attack_route": "attack", "naval_landing": "naval_landing",
                            "retreat_route": "retreat", "pipeline_flow": "pipeline",
                            "shipping_flow": "shipping",
                        }
                        if semantic in semantic_to_type:
                            geometry["type"] = semantic_to_type[semantic]
                        geometry.update({
                            "direction": graphic.get("direction", geometry.get("direction", "forward")),
                            "glow_profile": graphic.get("glow_profile", "subtle"),
                            "start_label": graphic.get("start_label") or geometry.get("start_label", ""),
                            "end_label": graphic.get("end_label") or geometry.get("end_label", ""),
                            # VEBAY 8.4 edit study (§13): route pulse is
                            # OFF by default — the reference format never
                            # pulses along a line. Pipeline/shipping flow
                            # keeps 3: motion is the meaning of a flow.
                            "flow_pulses": (3 if semantic in {"pipeline_flow", "shipping_flow"}
                                            else int(geometry.get("flow_pulses", 0))),
                            "pulse_cycles": float(geometry.get("pulse_cycles", 2.4)),
                            "head_marker": semantic != "pipeline_flow",
                        })
                    event(kind, beat_id, shot_id,
                          {**graphic, "geometry_id": geometry.get("id"),
                           "source_id": geometry.get("source_id"),
                           "fact_status": geometry.get("fact_status")}, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          f"no matching sourced {layer_name} geometry; zoom fallback forbidden")
            elif kind == "marker":
                if map_layer.get("markers"):
                    target_words = set(re.findall(r"\w+", unicodedata.normalize(
                        "NFKD", str(graphic["target"]).casefold())))
                    candidates = [marker for marker in map_layer["markers"]
                                  if not marker.get("director_reveal_assigned")]
                    marker = next((item for item in candidates if target_words & set(re.findall(
                        r"\w+", unicodedata.normalize("NFKD", str(item.get("label", "")).casefold())))),
                                  candidates[0] if candidates else None)
                    if marker:
                        marker.update({"reveal_shot": shot_id, "reveal_start": delay,
                                       "reveal_end": min(.98, max(delay + .10, end)),
                                       "director_reveal_assigned": True})
                        if beat_has_photo:
                            lon, lat = float(marker["lon"]), float(marker["lat"])
                            shot_config = config.setdefault("scene", {}).setdefault(
                                "map_layer", {}).setdefault("shots", {}).setdefault(shot_id, {})
                            shot_config["framing_end"] = {
                                "lon_min": max(-180.0, lon - 1.8),
                                "lon_max": min(180.0, lon + 1.8),
                                "lat_min": max(-90.0, lat - 3.2),
                                "lat_max": min(90.0, lat + 3.2),
                            }
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED", "no resolved geographic marker")
            else:
                event(kind, beat_id, shot_id, graphic, "FAILED", "unsupported compiler capability")

        for audio in beat.get("audio", []):
            cue = audio["cue"]
            if shot.get("sfx_policy") == "explicit_none":
                event("audio", beat_id, shot_id, audio, "SKIPPED",
                      "script explicitly requested SFX: none")
                continue
            if cue == "silence":
                event("audio", beat_id, shot_id, audio, "COMPILED", "intentional silence")
                continue
            resolved = SFX_MAP.get(cue)
            if resolved:
                if resolved not in shot_sfx[shot_id]:
                    shot_sfx[shot_id].append(resolved)
                config.setdefault("audio", {}).setdefault("sfx_offsets", {}).setdefault(
                    shot_id, {})[resolved] = max(0.0, float(audio["at"]) - shot_start)
                event("audio", beat_id, shot_id, {**audio, "resolved_sfx": resolved}, "COMPILED")
            else:
                event("audio", beat_id, shot_id, audio, "SKIPPED", "cue not available in approved local SFX kit")

        transition = "match_cut"
        if shot["start_frame"]:
            editorial[shot_id] = {"transition_in": {
                "kind": transition, "duration_sec": .38,
                "direction": 1, "audio_cut": "j_cut" if beat["purpose"] == "reveal" else "l_cut",
            }}

    generate_kit(episode / "audio" / "sfx")
    total_frames = int(timeline.get("total_frames") or max(
        (int(shot["end_frame"]) for shot in timeline["shots"]), default=0
    ))
    duration = float(total_frames) / float(timeline["fps"])
    bgm = generate_documentary_bed(episode, duration)
    config["overlays"] = overlays
    config["shot_sfx"] = shot_sfx
    config["shot_editorial"] = editorial
    config["editorial_auto"] = False
    if timeline.get("width") and timeline.get("height"):
        config.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [
            int(timeline["width"]), int(timeline["height"]),
        ]
    config["allow_automatic_memes"] = bool(config.get("allow_automatic_memes", False))
    config.setdefault("audio", {})["bgm"] = bgm["path"]
    config["audio"].setdefault("bgm_gain_db", -23.0)
    config["ai_production"] = {
        "engine_version": ENGINE_VERSION,
        "director_plan_sha256": _sha(director_path),
        "research_report_sha256": _sha(research_path),
        "compiled_at": datetime.now(timezone.utc).isoformat(),
    }
    from .visualization_manifest import build_visualization_manifest
    visualization = build_visualization_manifest(episode, map_layer, events)
    config["ai_production"]["visualization_manifest"] = "ai/visualization_manifest.json"
    config["ai_production"]["visualization_events"] = len(visualization["events"])
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "schema": "vebay.animation-execution.v1", "engine_version": ENGINE_VERSION,
        "director_model": director["model"], "fallback_used": director["fallback_used"],
        "events": events,
        "counts": {status: sum(item["status"] == status for item in events)
                   for status in ("PLANNED", "RESOLVED", "COMPILED", "RENDERED", "SKIPPED", "FAILED")},
    }
    reports = episode / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    target = reports / "animation_execution.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ANIMATION_COMPILED {report['counts']['COMPILED']}/{len(events)}", flush=True)
    return report


def finalize_execution(episode: Path, output: Path) -> dict[str, Any]:
    path = episode / "reports" / "animation_execution.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    for item in report["events"]:
        if item["status"] == "COMPILED":
            item["status"] = "RENDERED"
    report["output"] = output.relative_to(episode).as_posix()
    report["output_sha256"] = _sha(output)
    report["counts"] = {status: sum(item["status"] == status for item in report["events"])
                        for status in ("PLANNED", "RESOLVED", "COMPILED", "RENDERED", "SKIPPED", "FAILED")}
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
