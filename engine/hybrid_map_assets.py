"""Provision the satellite map layer and verified global fallback assets.

Geography and map animation stay in the Pillow/numpy compositor. Captions and
editorial graphics remain separate 2D overlays. No character renderer and no
Blender scene or Blender geography participates in this render path.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _link_or_copy(source: Path, target: Path) -> None:
    """Keep large immutable datasets episode-local without wasting disk."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        if target.stat().st_size == source.stat().st_size and _sha256(target) == _sha256(source):
            return
        raise ValueError(f"episode map asset checksum mismatch: {target}")
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def provision_episode_map_assets(folder: Path) -> dict[str, Any]:
    """Stage verified NASA and Natural Earth sources inside one episode."""
    library = ROOT / "library" / "maps"
    nasa_source = library / "nasa" / "source.json"
    boundary_source = library / "natural_earth" / "source.json"
    if not nasa_source.is_file():
        raise FileNotFoundError(f"NASA Blue Marble provenance missing: {nasa_source}")
    if not boundary_source.is_file():
        raise FileNotFoundError(f"Natural Earth provenance missing: {boundary_source}")
    nasa_manifest = json.loads(nasa_source.read_text(encoding="utf-8"))
    boundary_manifest = json.loads(boundary_source.read_text(encoding="utf-8"))

    nasa_target = folder / "assets" / "nasa"
    for record in nasa_manifest.get("files", []):
        source = nasa_source.parent / record["path"]
        if not source.is_file():
            raise FileNotFoundError(f"NASA Blue Marble asset missing: {source}")
        if _sha256(source).lower() != str(record.get("sha256", "")).lower():
            raise ValueError(f"NASA Blue Marble library checksum mismatch: {source}")
        _link_or_copy(source, nasa_target / record["path"])
    nasa_target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(nasa_source, nasa_target / "source.json")

    boundary_record = next((record for record in boundary_manifest.get("files", [])
                            if record.get("path") == "ne_10m_admin_0_countries.geojson"), {})
    boundary_path = boundary_source.parent / str(boundary_record.get("path", ""))
    if not boundary_path.is_file():
        raise FileNotFoundError(f"Natural Earth boundary dataset missing: {boundary_path}")
    if _sha256(boundary_path).lower() != str(boundary_record.get("sha256", "")).lower():
        raise ValueError(f"Natural Earth library checksum mismatch: {boundary_path}")
    boundary_target = folder / "assets" / "natural_earth"
    _link_or_copy(boundary_path, boundary_target / boundary_path.name)
    disputed_record = next((record for record in boundary_manifest.get("files", [])
                            if record.get("path") == "ne_10m_admin_0_disputed_areas.geojson"), {})
    disputed_path = boundary_source.parent / str(disputed_record.get("path", ""))
    if not disputed_record or not disputed_path.is_file():
        raise FileNotFoundError(f"Natural Earth disputed-area dataset missing: {disputed_path}")
    if _sha256(disputed_path).lower() != str(disputed_record.get("sha256", "")).lower():
        raise ValueError(f"Natural Earth disputed-area checksum mismatch: {disputed_path}")
    _link_or_copy(disputed_path, boundary_target / disputed_path.name)
    rivers_record = next((record for record in boundary_manifest.get("files", [])
                          if record.get("path") == "ne_10m_rivers_lake_centerlines.geojson"), None)
    rivers_relative = ""
    rivers_provenance: dict[str, Any] = {}
    if rivers_record:
        rivers_path = boundary_source.parent / str(rivers_record.get("path", ""))
        if not rivers_path.is_file():
            raise FileNotFoundError(f"Natural Earth river dataset missing: {rivers_path}")
        if _sha256(rivers_path).lower() != str(rivers_record.get("sha256", "")).lower():
            raise ValueError(f"Natural Earth river checksum mismatch: {rivers_path}")
        _link_or_copy(rivers_path, boundary_target / rivers_path.name)
        rivers_relative = f"assets/natural_earth/{rivers_path.name}"
        rivers_provenance = {
            "source_url": rivers_record["source_url"],
            "license": boundary_manifest.get("license"),
            "sha256": rivers_record["sha256"],
        }
    shutil.copy2(boundary_source, boundary_target / "source.json")

    staged = {
        "asset": "assets/nasa/world.200401.3x21600x10800.jpg",
        "globe_asset": "assets/nasa/world.200401.3x5400x2700.jpg",
        "archival_master": "assets/nasa/world.200401.3x21600x10800.jpg",
        "provenance": "assets/nasa/source.json",
        "boundary_dataset": f"assets/natural_earth/{boundary_path.name}",
        "disputed_areas_dataset": f"assets/natural_earth/{disputed_path.name}",
        "disputed_areas_provenance": {
            "source_url": disputed_record["source_url"],
            "license": boundary_manifest.get("license"),
            "sha256": disputed_record["sha256"],
        },
        "boundary_provenance": {
            "dataset": boundary_manifest.get("dataset"),
            "source_url": boundary_manifest.get("source_url"),
            "license": boundary_manifest.get("license"),
            "sha256": boundary_record.get("sha256"),
            "boundary_policy": boundary_manifest.get("boundary_policy"),
        },
    }
    if rivers_relative:
        staged["rivers_dataset"] = rivers_relative
        staged["rivers_provenance"] = rivers_provenance
    return staged


def _world_framing() -> dict[str, float]:
    return {"lon_min": -180.0, "lon_max": 180.0, "lat_min": -90.0, "lat_max": 90.0}


def _default_shot(shot: dict[str, Any], index: int) -> dict[str, Any]:
    motion = str(shot.get("motion_rule", "")).lower()
    projection = "globe" if index == 0 and "reveal" in motion else "equirectangular"
    framing = _world_framing()
    panel = {
        "fullscreen": True,
    }
    return {
        # The only 3D-looking element retained is a NASA-textured globe fly-in.
        # It grows past the 9:16 canvas before the following full-frame crop.
        "projection": projection,
        "center_lon": 0.0,
        "center_lat": 20.0,
        "globe_radius_start": .46,
        "globe_radius_end": 1.08,
        "globe_to_map_start": .82,
        "globe_to_map_end": .94,
        "globe_light_direction": [-.42, .23, .88],
        "framing_start": framing,
        "framing_end": framing,
        "panel": panel,
    }


def _route_framing(points: list) -> dict[str, float]:
    """Camera extent from authored WGS84 geometry, not inferred place names."""
    longitudes = [float(point[0]) for point in points]
    latitudes = [float(point[1]) for point in points]
    unwrapped = [longitudes[0]]
    for lon in longitudes[1:]:
        previous = unwrapped[-1]
        unwrapped.append(lon + 360 * round((previous - lon) / 360))
    west, east = min(unwrapped), max(unwrapped)
    span = min(330.0, max(24.0, east - west + 24.0))
    center = (west + east) / 2
    # Keep a continuous longitude interval through the antimeridian.  A
    # Korea-to-Bering route is 129..191, not 129..180 with its destination
    # silently cut off.  The tile planner wraps x indices modulo 2**zoom.
    west = center - span / 2
    east = center + span / 2
    return {"lon_min": west, "lon_max": east,
            "lat_min": max(-85.0, min(latitudes) - 10.0),
            "lat_max": min(85.0, max(latitudes) + 10.0)}


def _iter_coords(coords: Any):
    if isinstance(coords, (list, tuple)) and coords and isinstance(coords[0], (int, float)):
        yield float(coords[0]), float(coords[1])
    elif isinstance(coords, (list, tuple)):
        for sub in coords:
            yield from _iter_coords(sub)


def _visual_mentioned_countries(countries: list[dict[str, Any]],
                                shot: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not shot:
        return []
    visual = str(shot.get("visual") or "")
    if not visual.strip():
        return []
    positive_visual = re.sub(r"không\s+[^.;]+", " ", visual, flags=re.IGNORECASE).casefold()
    matched: list[dict[str, Any]] = []
    for item in countries:
        for key in ("display_name", "name", "iso_a3"):
            raw = str(item.get(key) or "").strip().casefold()
            if len(raw) >= 2 and re.search(rf"\b{re.escape(raw)}\b", positive_visual):
                matched.append(item)
                break
    return matched


def _country_framing(folder: Path | None, layer: dict[str, Any], shot_id: str,
                     shot: dict[str, Any] | None = None) -> dict[str, float] | None:
    """Compute checked geographic framing bounds from Natural Earth geometry of visible countries."""
    if folder is None:
        return None
    boundary_rel = str(layer.get("boundary_dataset") or "")
    boundary_path = (folder / boundary_rel) if boundary_rel else None
    if not boundary_path or not boundary_path.is_file():
        return None
    countries = [c for c in (layer.get("countries") or []) if isinstance(c, dict)]
    if not countries:
        return None
    targets = (
        [c for c in countries if str(c.get("reveal_shot") or "") == shot_id]
        or _visual_mentioned_countries(countries, shot)
        or countries
    )
    target_isos = {str(c.get("iso_a3") or "").upper() for c in targets if c.get("iso_a3")}
    target_names = {str(c.get("name") or "").casefold() for c in targets if c.get("name")}
    features = json.loads(boundary_path.read_text(encoding="utf-8")).get("features") or []
    lons: list[float] = []
    lats: list[float] = []
    for feature in features:
        props = feature.get("properties") or {}
        iso3 = str(props.get("ADM0_A3") or "").upper()
        names = {str(props.get(k) or "").casefold() for k in ("ADMIN", "NAME", "NAME_VI", "NAME_LONG")}
        if iso3 not in target_isos and not (names & target_names):
            continue
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates") or []
        polys = [coords] if geometry.get("type") == "Polygon" else (coords if geometry.get("type") == "MultiPolygon" else [])
        # Use largest polygon ring group if country has distant overseas territories (>80 deg span)
        poly_boxes = []
        for poly in polys:
            pts = list(_iter_coords(poly))
            if pts:
                plons = [p[0] for p in pts]
                plats = [p[1] for p in pts]
                poly_boxes.append((max(plons) - min(plons) + max(plats) - min(plats), plons, plats))
        if not poly_boxes:
            continue
        all_plons = [x for _, pl, _ in poly_boxes for x in pl]
        if max(all_plons) - min(all_plons) > 90.0:
            _, best_lons, best_lats = max(poly_boxes, key=lambda item: len(item[1]))
            lons.extend(best_lons)
            lats.extend(best_lats)
        else:
            for _, pl, pa in poly_boxes:
                lons.extend(pl)
                lats.extend(pa)
    if not lons or not lats:
        return None
    span180 = max(lons) - min(lons)
    lons360 = [x if x >= 0.0 else x + 360.0 for x in lons]
    span360 = max(lons360) - min(lons360)
    cy = (min(lats) + max(lats)) / 2.0
    span_lat = min(155.0, max(20.0, (max(lats) - min(lats)) + 12.0))
    if span360 < span180:
        cx = (min(lons360) + max(lons360)) / 2.0
        span_lon = min(330.0, max(22.0, span360 + 14.0))
        lon_min = round(cx - span_lon / 2.0, 4)
        lon_max = round(cx + span_lon / 2.0, 4)
    else:
        cx = (min(lons) + max(lons)) / 2.0
        span_lon = min(330.0, max(22.0, span180 + 14.0))
        lon_min = round(max(-180.0, cx - span_lon / 2.0), 4)
        lon_max = round(min(180.0, cx + span_lon / 2.0), 4)
    return {
        "lon_min": lon_min,
        "lon_max": lon_max,
        "lat_min": round(max(-84.0, cy - span_lat / 2.0), 4),
        "lat_max": round(min(84.0, cy + span_lat / 2.0), 4),
    }


def _scripted_cameras(layer: dict[str, Any], shots: list[dict[str, Any]],
                      folder: Path | None = None) -> None:
    routes = list(layer.get("routes") or [])
    markers = list(layer.get("markers") or [])
    result = dict(layer.get("shots") or {})
    previous = None
    first_route = next((item for item in routes if len(item.get("points") or []) >= 2), None)
    for index, shot in enumerate(shots):
        shot_id = shot["id"]
        authored = result.get(shot_id) or {}
        if authored.get("authoring_source") in {"script", "map_data"}:
            previous = authored
            continue
        route = next((item for item in routes if item.get("reveal_shot") == shot_id
                      and len(item.get("points") or []) >= 2), None)
        marker = next((item for item in markers if item.get("reveal_shot") == shot_id
                       and "lon" in item and "lat" in item), None)
        country_framing = _country_framing(folder, layer, shot_id, shot=shot)
        if route:
            framing = _route_framing(route["points"])
            locked = "overhead_locked" in str(shot.get("camera_rule", "")).lower()
            start_framing = (previous.get("framing_end", framing) if previous and locked
                             else framing)
            camera = {"projection": "equirectangular", "framing_start": start_framing,
                      "framing_end": framing,
                      "camera_motion": "hold_drift" if locked else "route_follow",
                      "camera_move_start": .04, "camera_move_end": .20,
                      "center_lon": (framing["lon_min"] + framing["lon_max"]) / 2,
                      "center_lat": (framing["lat_min"] + framing["lat_max"]) / 2}
        elif marker and any(token in str(shot.get("camera_rule", "")).lower()
                            for token in ("zoom", "close", "focus", "push")):
            lon, lat = float(marker["lon"]), float(marker["lat"])
            framing = {"lon_min": max(-180.0, lon - 15), "lon_max": min(180.0, lon + 15),
                       "lat_min": max(-85.0, lat - 14), "lat_max": min(85.0, lat + 14)}
            camera = {"projection": "equirectangular",
                      "framing_start": dict(previous.get("framing_end", framing)) if previous else framing,
                      "framing_end": framing, "camera_motion": "hold_drift"}
        elif index == 0 and "reveal" in str(shot.get("motion_rule", "")).lower():
            camera = _default_shot(shot, index)
            if first_route:
                framing = _route_framing(first_route["points"])
                # A globe reveal must already face the story's geography.
                # The old world framing made Cesium start at -32° longitude,
                # so an Arctic/Asian route opened on Africa and the Americas.
                departure_lon, departure_lat = (float(value) for value in first_route["points"][0][:2])
                camera["center_lon_start"] = departure_lon
                camera["center_lat_start"] = max(-75.0, min(75.0, departure_lat + 18.0))
                camera["center_lon_end"] = (framing["lon_min"] + framing["lon_max"]) / 2
                camera["center_lat_end"] = (framing["lat_min"] + framing["lat_max"]) / 2
                camera["camera_move_start"] = .04
                camera["camera_move_end"] = .54
                camera["framing_end"] = framing
                camera["center_lon"] = (framing["lon_min"] + framing["lon_max"]) / 2
                camera["center_lat"] = (framing["lat_min"] + framing["lat_max"]) / 2
                camera["range_end"] = max(5500000, (framing["lon_max"] - framing["lon_min"]) * 116000)
            elif country_framing:
                cx = (country_framing["lon_min"] + country_framing["lon_max"]) / 2
                cy = (country_framing["lat_min"] + country_framing["lat_max"]) / 2
                span = max(country_framing["lon_max"] - country_framing["lon_min"],
                           country_framing["lat_max"] - country_framing["lat_min"])
                camera["center_lon_start"] = cx - 28.0
                camera["center_lat_start"] = max(-65.0, min(65.0, cy + 14.0))
                camera["center_lon_end"] = cx
                camera["center_lat_end"] = cy
                camera["camera_move_start"] = .04
                camera["camera_move_end"] = .58
                camera["framing_start"] = dict(country_framing)
                camera["framing_end"] = dict(country_framing)
                camera["center_lon"] = cx
                camera["center_lat"] = cy
                camera["range_start"] = 19000000
                camera["range_end"] = max(3400000, int(span * 116000))
        elif previous:
            prev_end = dict(previous.get("framing_end") or previous.get("framing_start") or _world_framing())
            end_box = dict(country_framing or prev_end)
            camera = {
                "projection": "equirectangular",
                "camera_motion": "hold_drift",
                "camera_move_start": .04,
                "camera_move_end": .52,
                "framing_start": prev_end,
                "framing_end": end_box,
                "center_lon": (end_box["lon_min"] + end_box["lon_max"]) / 2,
                "center_lat": (end_box["lat_min"] + end_box["lat_max"]) / 2,
                "panel": dict(previous.get("panel") or {"fullscreen": True}),
            }
        else:
            camera = _default_shot(shot, index)
        camera["authoring_source"] = "script_geometry"
        result[shot_id] = camera
        previous = camera
    layer["shots"] = result


def ensure_satellite_map_layer(folder: Path, scene: dict[str, Any],
                          shots: list[dict[str, Any]], aspect: str = "9:16") -> dict[str, Any]:
    """Guarantee that every map shot passes provider resolution and LOD gates.

    Generic defaults deliberately show only sourced physical geography. A
    project may add country styling, labels, events and regional framing as
    episode data; the engine never guesses those facts from narration.
    """
    map_shots = [shot for shot in shots if shot.get("scene_type") == "map_studio_stage"]
    if not map_shots:
        return scene
    staged = provision_episode_map_assets(folder)
    layer = dict(scene.get("map_layer") or {})
    renderer = str(layer.get("renderer", "SATELLITE_TILE_MAP")).upper()
    if renderer not in {"SATELLITE_TILE_MAP", "NASA_RASTER_WAR_MAP"}:
        raise ValueError("map_studio_stage requires scene.map_layer.renderer SATELLITE_TILE_MAP")
    layer["renderer"] = "SATELLITE_TILE_MAP"
    layer.setdefault("imagery", {
        "provider": "auto",
        "policy": "highest_authorized_detail_without_overzoom",
        "final_requires_all_child_tiles": True,
    })
    for key, value in staged.items():
        layer.setdefault(key, value)
    layer.setdefault("render_size", [1080, 1920] if aspect == "9:16" else [1920, 1080])
    layer.setdefault("layout", "fullscreen_9_16" if aspect == "9:16" else "fullscreen_16_9")
    layer["fit_mode"] = "cover"
    layer.setdefault("draw_attribution", False)
    layer.setdefault("grade", {"saturation": .94, "contrast": 1.04,
                               "brightness": .96, "shadow_gamma": .88})
    configured_shots = dict(layer.get("shots") or {})
    for index, shot in enumerate(map_shots):
        configured_shots.setdefault(shot["id"], _default_shot(shot, index))
    layer["shots"] = configured_shots
    from .map_effect_data import apply_episode_map_data
    # Missing historical geometry must not crash a local preview.  The
    # sidecar loader writes a visible audit and omits only unsupported factual
    # overlays; it never invents routes or troop positions.
    try:
        layer = apply_episode_map_data(folder, layer, map_shots, missing_policy="strict")
    except FileNotFoundError as exc:
        if "map_data.json missing sourced layers" not in str(exc):
            raise
        # No sourced map_data.json was provided for geometry motion rules;
        # safely omit those layers rather than fabricating borders/routes.
    from .script_country_flags import apply_script_country_flags
    layer = apply_script_country_flags(folder, layer, map_shots)
    from .script_geo_synthesizer import enrich_map_layer_from_script
    layer = enrich_map_layer_from_script(folder, layer, map_shots)
    _scripted_cameras(layer, map_shots, folder=folder)
    scene = dict(scene)
    scene["map_layer"] = layer
    scene["render_pipeline"] = "CINEMATIC_EARTH_MAP_ONLY"
    scene["geographic_renderer"] = "CINEMATIC_EARTH_CESIUM_V1"
    scene["renderer_ownership"] = {
        "geography": "CesiumJS WGS84 globe with NASA GIBS tiles and verified Blue Marble global imagery",
        "boundaries": "Natural Earth or episode-supplied sourced vector data",
        "characters": "DISABLED",
        "blender": "DISABLED_FOR_MAP_GEOMETRY; OPTIONAL_TANK_AIRCRAFT_SHIP_SPRITES_ONLY",
    }
    return scene


# Compatibility import for existing parser callers; it resolves to the single
# Cinematic Earth map asset compiler, never to a legacy renderer.
ensure_nasa_map_layer = ensure_satellite_map_layer
ensure_hybrid_map_layer = ensure_satellite_map_layer
