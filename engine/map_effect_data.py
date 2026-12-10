"""Load sourced episode-local map layers and enforce meaningful motion coverage."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


LAYER_NAMES = (
    "routes", "markers", "events", "countries", "control_zones",
    "front_lines", "territory_spreads", "military_assets", "measurements",
)

FACTUAL_GEOMETRY_LAYERS = {
    "routes": ("points", 2),
    "front_lines": ("points", 2),
    "control_zones": ("polygon", 3),
    "territory_spreads": ("polygon", 3),
    "measurements": ("points", 2),
}

ROUTE_TYPES = {
    "advance", "attack", "naval_landing", "retreat", "supply",
    "pipeline", "shipping", "transport", "movement", "flight", "missile",
    "river", "geodesic_measurement", "orbital_ground_track",
}


def _validate_wgs84_points(identifier: str, points: Any, minimum: int) -> list[list[float]]:
    if not isinstance(points, list) or len(points) < minimum:
        raise ValueError(f"{identifier} requires at least {minimum} WGS84 coordinate pairs")
    normalized: list[list[float]] = []
    for index, point in enumerate(points):
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            raise ValueError(f"{identifier} coordinate {index} must be [longitude, latitude]")
        lon, lat = float(point[0]), float(point[1])
        if not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError(f"{identifier} coordinate {index} is outside WGS84 bounds")
        normalized.append([lon, lat])
    return normalized


def _validate_layer_item(layer_name: str, item: dict[str, Any],
                         sources: dict[str, dict[str, Any]]) -> dict[str, Any]:
    identifier = str(item.get("id", "<unnamed>"))
    fact_status = str(item.get("fact_status", "")).lower()
    if layer_name in FACTUAL_GEOMETRY_LAYERS:
        if fact_status not in {"historical", "verified", "illustrative", "hypothetical"}:
            raise ValueError(
                f"{layer_name} {identifier} requires fact_status: historical, verified, "
                "illustrative, or hypothetical")
        key, minimum = FACTUAL_GEOMETRY_LAYERS[layer_name]
        item[key] = _validate_wgs84_points(identifier, item.get(key), minimum)
        if fact_status in {"historical", "verified"}:
            source_id = str(item.get("source_id", "")).strip()
            if source_id not in sources:
                raise ValueError(f"{fact_status} {identifier} requires a verified source_id")
        else:
            # An unsourced schematic may be useful for explanation, but its
            # status must survive through rendering and be visible to QA.
            item.setdefault("schematic", True)
            item.setdefault("disclosure_label", "SƠ ĐỒ MINH HỌA")
    if layer_name == "routes":
        route_type = str(item.get("type", "movement")).lower()
        if route_type not in ROUTE_TYPES:
            raise ValueError(f"route {identifier} has unsupported semantic type: {route_type}")
        item["type"] = route_type
        # A route's authored semantics determine its visible traveller.  A
        # missing presentation field must not turn a ship or aircraft into a
        # generic dot after the AI planner is removed.
        item.setdefault("marker_kind", {
            "shipping": "ship", "naval_landing": "ship",
            "flight": "aircraft", "supply": "logistics",
            "attack": "unit", "advance": "unit",
            "river": "arrowhead",
            "geodesic_measurement": "arrowhead",
            "orbital_ground_track": "satellite",
        }.get(route_type, "arrowhead"))
        if route_type == "river":
            # Sourced Natural Earth hydrography centerlines preserve real river meanders;
            # never apply corner-cutting Chaikin smoothing that cuts across land.
            item["path_type"] = "RIVER_PATH"
            item["smooth"] = False
            item.setdefault("flow_pulses", 3)
        item.setdefault("direction", "forward")
        if item["direction"] not in {"forward", "reverse", "converge", "diverge"}:
            raise ValueError(f"route {identifier} has unsupported direction")
        item.setdefault("glow_profile", "subtle")
        item.setdefault("flow_pulses", 2 if route_type in {"pipeline", "shipping", "supply"} else 1)
    return item

MOTION_LAYER = {
    "border_trace": ("countries", "front_lines"),
    "territory_fill": ("countries", "control_zones"),
    "shipping_flow": ("routes",),
    "event_pulse": ("events",),
    "highlight": ("markers", "countries", "events"),
    "boundary_reveal": ("countries", "front_lines"),
    "route_draw": ("routes",),
    "route_follow": ("routes", "military_assets"),
    "army_movement": ("military_assets",),
    "strength_decrease": ("routes",),
    "supply_warning": ("events", "markers"),
    "route_fade": ("routes",),
    "retreat_route_draw": ("routes",),
    "route_compare": ("routes",),
    # Campaign-map vocabulary accepted by the script authoring UI.  Keeping
    # these aliases here prevents a factual animation request from silently
    # degrading into camera motion only.
    "army_advance": ("military_assets", "routes"),
    "dual_route_draw": ("routes",),
    "destination_pulse": ("events", "markers"),
    "highlight_flanks": ("control_zones", "markers"),
    "reveal_control_zones": ("control_zones",),
    "urban_combat_pulse": ("events", "control_zones"),
    "flank_breakthrough": ("routes", "front_lines"),
    "route_converge": ("routes",),
    "link_up": ("events", "routes"),
    "encirclement_close": ("control_zones", "front_lines", "routes"),
    "control_zone_reveal": ("control_zones",),
    "control_zone_shrink": ("control_zones",),
    "control_zone_fade": ("control_zones",),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tokens(value: str) -> set[str]:
    return {re.sub(r"[^a-z0-9_]+", "_", item.strip().lower()).strip("_")
            for item in str(value or "").split(",") if item.strip()}


def _visible_for_shot(item: dict[str, Any], shot_id: str, shot_ids: list[str]) -> bool:
    visible = item.get("visible_shots") or []
    if visible:
        return shot_id in visible
    reveal = str(item.get("reveal_shot", item.get("event_shot", ""))).strip()
    return not reveal or (reveal in shot_ids and shot_ids.index(shot_id) >= shot_ids.index(reveal))


def _write_safe_scaffold(folder: Path, layer: dict[str, Any],
                         shots: list[dict[str, Any]], requested: set[str]) -> dict[str, Any]:
    """Create an auditable episode-local sidecar without inventing geography.

    Camera framing and named-place markers may already have been generated by
    the map director.  Historical routes, fronts and troop positions may not
    be inferred from those camera hints, so uncovered requests become explicit
    omissions and exact missing dependencies.  The map can still render its
    verified satellite/base layers instead of crashing before voice/render.
    """
    shot_ids = [shot["id"] for shot in shots]
    missing: list[dict[str, Any]] = []
    omissions: list[dict[str, Any]] = []
    for motion in sorted(requested):
        choices = MOTION_LAYER[motion]
        affected = []
        for shot in shots:
            if motion not in _tokens(shot.get("motion_rule", "")):
                continue
            covered = any(
                any(_visible_for_shot(item, shot["id"], shot_ids)
                    for item in layer.get(layer_name) or [])
                for layer_name in choices
            )
            if not covered:
                affected.append(shot["id"])
        if not affected:
            continue
        dependency = {
            "motion": motion,
            "shots": affected,
            "accepted_layers": list(choices),
            "required": "episode-local sourced WGS84 geometry with provenance",
        }
        missing.append(dependency)
        omissions.append({
            "motion": motion,
            "shots": affected,
            "reason": (
                "Safe omission: sourced episode-local geometry was not supplied; "
                "the engine will not fabricate historical geography or military movement."
            ),
        })
    payload = {
        "schema": "vebay.map-data.v1",
        "generated_by": "map_effect_data.safe_preflight",
        "status": "NEEDS_SOURCED_GEOMETRY" if missing else "READY",
        "sources": [],
        "layers": {},
        "omissions": omissions,
        "missing_dependencies": missing,
    }
    path = folder / "map_data.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    report = folder / "reports" / "map_data_preflight.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def apply_episode_map_data(folder: Path, layer: dict[str, Any],
                           shots: list[dict[str, Any]], *,
                           missing_policy: str = "strict") -> dict[str, Any]:
    """Merge map_data.json after verifying provenance and shot coverage.

    Factual animation keywords may never silently degrade into camera zooms.
    They need a sourced local layer or an explicit omission explaining why.
    """
    path = folder / "map_data.json"
    requested = {token for shot in shots for token in _tokens(shot.get("motion_rule", ""))
                 if token in MOTION_LAYER}
    if not path.is_file():
        if requested:
            if missing_policy == "safe_omit":
                data = _write_safe_scaffold(folder, layer, shots, requested)
            elif missing_policy == "strict":
                raise FileNotFoundError(
                    "map_data.json missing sourced layers for motion rules: "
                    + ", ".join(sorted(requested))
                )
            else:
                raise ValueError(f"unsupported map-data missing policy: {missing_policy}")
        else:
            return layer
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "vebay.map-data.v1":
        raise ValueError("map_data.json schema must be vebay.map-data.v1")
    # A camera-only map is a false success when the script asks for factual
    # routes, borders or movement.  A safe-omission scaffold may be useful to
    # draft geometry, but it is not a releasable animation plan.
    omitted = [item for item in data.get("missing_dependencies") or []
               if item.get("motion") in requested]
    if omitted and missing_policy != "safe_omit":
        detail = "; ".join(f"{item['motion']} ({', '.join(item.get('shots') or [])})"
                           for item in omitted)
        raise FileNotFoundError(
            "script requests map animation without sourced WGS84 layers: " + detail)
    sources: dict[str, dict[str, Any]] = {}
    for source in data.get("sources") or []:
        source_id = str(source.get("id", "")).strip()
        relative = str(source.get("path", "")).strip()
        if not source_id or not relative or not source.get("source_url") or not source.get("license"):
            raise ValueError("each map_data source requires id, path, source_url and license")
        local = (folder / relative).resolve()
        if not local.is_relative_to(folder.resolve()) or not local.is_file():
            raise FileNotFoundError(f"map_data source missing: {relative}")
        actual = _sha256(local)
        if actual.lower() != str(source.get("sha256", "")).lower():
            raise ValueError(f"map_data source checksum mismatch: {relative}")
        sources[source_id] = {**source, "sha256_verified": True}

    shot_ids = [shot["id"] for shot in shots]
    configured = dict(data.get("layers") or {})
    merged = dict(layer)
    shot_overrides = dict(data.get("shot_overrides") or {})
    unknown_override_shots = sorted(set(shot_overrides) - set(shot_ids))
    if unknown_override_shots:
        raise ValueError(
            f"map_data shot_overrides reference missing shots: {unknown_override_shots}"
        )
    if shot_overrides:
        merged_shots = {key: dict(value) for key, value in (merged.get("shots") or {}).items()}
        for shot_id, override in shot_overrides.items():
            if not isinstance(override, dict):
                raise ValueError(f"map_data shot_overrides.{shot_id} must be an object")
            merged_shots[shot_id] = {**merged_shots.get(shot_id, {}), **override,
                                     "authoring_source": "map_data"}
        merged["shots"] = merged_shots
    for layer_name in LAYER_NAMES:
        existing = list(merged.get(layer_name) or [])
        additions = []
        existing_ids = {str(item.get("id", "")) for item in existing}
        for raw in configured.get(layer_name) or []:
            item = dict(raw)
            identifier = str(item.get("id", "")).strip()
            if not identifier:
                raise ValueError(f"map_data {layer_name} item requires id")
            if identifier in existing_ids:
                # Geometry, factual status and provenance in map_data remain
                # authoritative, but presentation fields compiled into the
                # existing record (trim-path timing, moving head marker,
                # colors and SFX-bound entity style) must survive. Replacing
                # the whole record here previously turned every animated
                # route back into a fully drawn static polyline.
                compiled = next(candidate for candidate in existing
                                if str(candidate.get("id", "")) == identifier)
                item = {**compiled, **item}
                existing = [candidate for candidate in existing
                            if str(candidate.get("id", "")) != identifier]
                existing_ids.discard(identifier)
            for shot_id in item.get("visible_shots") or []:
                if shot_id not in shot_ids:
                    raise ValueError(f"{identifier} references missing visible shot: {shot_id}")
            for key in ("reveal_shot", "event_shot"):
                if item.get(key) and item[key] not in shot_ids:
                    raise ValueError(f"{identifier} references missing {key}: {item[key]}")
            if str(item.get("fact_status", "")).lower() in {"historical", "verified"}:
                source_id = str(item.get("source_id", ""))
                source = sources.get(source_id)
                if not source:
                    raise ValueError(f"sourced {identifier} requires a verified source_id")
                item.setdefault("source_url", source["source_url"])
                item.setdefault("citation", source.get("citation", source_id))
            item = _validate_layer_item(layer_name, item, sources)
            additions.append(item)
            existing_ids.add(identifier)
        if additions and layer_name == "markers":
            # The AI shot planner can use a familiar city's canonical
            # coordinate while an episode dataset uses the historical
            # cartographer's rounded coordinate.  Treat same-label markers
            # within 0.15 degrees as one location so labels do not double up.
            def superseded(candidate: dict[str, Any]) -> bool:
                label = str(candidate.get("label", "")).casefold()
                lon = float(candidate.get("lon", 999))
                lat = float(candidate.get("lat", 999))
                return any(
                    label and label == str(authored.get("label", "")).casefold()
                    and abs(lon - float(authored.get("lon", -999))) <= .15
                    and abs(lat - float(authored.get("lat", -999))) <= .15
                    for authored in additions
                )
            existing = [item for item in existing if not superseded(item)]
        if additions:
            merged[layer_name] = existing + additions
    shot_effects = dict(data.get("shot_effects") or {})
    unknown_effect_shots = sorted(set(shot_effects) - set(shot_ids))
    if unknown_effect_shots:
        raise ValueError(f"map_data shot_effects reference missing shots: {unknown_effect_shots}")
    if shot_effects:
        merged["shot_effects"] = shot_effects

    omissions = {str(item.get("motion")): str(item.get("reason", "")).strip()
                 for item in data.get("omissions") or [] if item.get("motion")}
    missing = []
    for shot in shots:
        for motion in _tokens(shot.get("motion_rule", "")):
            choices = MOTION_LAYER.get(motion)
            if not choices:
                continue
            covered = any(any(_visible_for_shot(item, shot["id"], shot_ids)
                              for item in merged.get(layer_name) or [])
                          for layer_name in choices)
            if not covered and not omissions.get(motion):
                missing.append(f"{shot['id']}:{motion} -> {'/'.join(choices)}")
    if missing:
        raise ValueError("map_data lacks rendered effects: " + "; ".join(missing))
    merged["effect_data_audit"] = {
        "schema": data["schema"], "sources": list(sources.values()),
        "omissions": data.get("omissions") or [],
        "status": data.get("status", "READY"),
        "missing_dependencies": data.get("missing_dependencies") or [],
        "shot_overrides": sorted(shot_overrides),
    }
    return merged
