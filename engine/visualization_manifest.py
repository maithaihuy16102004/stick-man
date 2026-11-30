"""Compile auditable narrative-to-geography instructions for the shared renderer."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


GEOMETRY_LAYERS = {
    "route": ("routes", "points", 30),
    "frontline": ("front_lines", "points", 35),
    "control_zone": ("control_zones", "polygon", 20),
    "territory_spread": ("territory_spreads", "polygon", 18),
}


def _coordinates(item: dict[str, Any], key: str) -> list[list[float]]:
    points = item.get(key) or []
    result = []
    for index, point in enumerate(points):
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            raise ValueError(f"geometry {item.get('id')} point {index} is not [lon, lat]")
        lon, lat = float(point[0]), float(point[1])
        if not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError(f"geometry {item.get('id')} point {index} escapes WGS84")
        result.append([lon, lat])
    if len(result) < 2:
        raise ValueError(f"geometry {item.get('id')} has insufficient coordinates")
    return result


def build_visualization_manifest(episode: Path, map_layer: dict[str, Any],
                                 execution_events: list[dict[str, Any]]) -> dict[str, Any]:
    """Create the mandatory manifest from Gemini intent + verified local data.

    Gemini chooses a capability and geometry identifier. This compiler owns the
    factual gate and copies coordinates only from ``map_data.json``-derived
    layers, never from model prose.
    """
    sources = {str(item.get("id")): item for item in
               (map_layer.get("effect_data_audit") or {}).get("sources", [])}
    indexes = {name: {str(item.get("id")): item for item in map_layer.get(name) or []}
               for name, _key, _order in GEOMETRY_LAYERS.values()}
    compiled = []
    for event in execution_events:
        kind = str(event.get("kind", ""))
        if event.get("status") != "COMPILED" or kind not in GEOMETRY_LAYERS:
            continue
        layer_name, coordinate_key, layer_order = GEOMETRY_LAYERS[kind]
        payload = dict(event.get("payload") or {})
        geometry_id = str(payload.get("geometry_id") or "")
        geometry = indexes[layer_name].get(geometry_id)
        if geometry is None:
            raise ValueError(f"compiled {kind} references missing geometry_id: {geometry_id}")
        fact_status = str(geometry.get("fact_status", "")).lower()
        source_id = str(geometry.get("source_id", ""))
        source = sources.get(source_id)
        if fact_status in {"historical", "verified"} and not source:
            raise ValueError(f"{fact_status} geometry {geometry_id} lacks verified provenance")
        disclosure = str(geometry.get("disclosure_label", ""))
        if fact_status in {"illustrative", "hypothetical"} and not disclosure:
            raise ValueError(f"schematic geometry {geometry_id} requires an on-screen disclosure")
        start = float(payload.get("at", 0.0))
        duration = float(payload.get("duration", 0.0))
        compiled.append({
            "id": event["id"],
            "narrative_beat": event.get("beat_id"),
            "shot_id": event.get("shot_id"),
            "visualization_type": payload.get("visualization_type") or kind,
            "geometry_id": geometry_id,
            "geographic_entities": [value for value in (
                geometry.get("start_label"), geometry.get("end_label"), geometry.get("label")) if value],
            "coordinates_wgs84": _coordinates(geometry, coordinate_key),
            "geometry_source": {
                "source_id": source_id or None,
                "source_url": (source or {}).get("source_url"),
                "citation": (source or {}).get("citation"),
                "license": (source or {}).get("license"),
                "sha256_verified": bool((source or {}).get("sha256_verified")),
            },
            "fact_status": fact_status,
            "disclosure_label": disclosure or None,
            "route_direction": payload.get("direction", geometry.get("direction", "forward")),
            "layer_order": layer_order,
            "start_time": start,
            "duration": duration,
            "keyframes": [
                {"time": start, "progress": 0.0},
                {"time": start + duration, "progress": 1.0},
            ],
            "easing": payload.get("easing", "smoothstep"),
            "glow_profile": payload.get("glow_profile", geometry.get("glow_profile", "subtle")),
            "camera_relationship": "geographic_lock_to_wgs84_projection",
            "sound_events": ["route_trace_complete"] if kind == "route" else [f"{kind}_reveal"],
            "source_references": [source_id] if source_id else [],
            "confidence": float(payload.get("confidence", 1.0)),
        })
    manifest = {
        "schema": "vebay.visualization-manifest.v2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "coordinate_system": "WGS84",
        "projection_contract": "project every frame after camera framing; screen-space paths forbidden",
        "source_geometry_policy": "verified episode data only; no Gemini-authored coordinates",
        "events": compiled,
    }
    target = episode / "ai" / "visualization_manifest.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
