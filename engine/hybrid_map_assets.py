"""Provision the satellite map layer and verified global fallback assets.

Geography and map animation stay in the Pillow/numpy compositor. Captions and
editorial graphics remain separate 2D overlays. No character renderer and no
Blender scene or Blender geography participates in this render path.
"""
from __future__ import annotations

import hashlib
import json
import os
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

    boundary_record = (boundary_manifest.get("files") or [{}])[0]
    boundary_path = boundary_source.parent / str(boundary_record.get("path", ""))
    if not boundary_path.is_file():
        raise FileNotFoundError(f"Natural Earth boundary dataset missing: {boundary_path}")
    if _sha256(boundary_path).lower() != str(boundary_record.get("sha256", "")).lower():
        raise ValueError(f"Natural Earth library checksum mismatch: {boundary_path}")
    boundary_target = folder / "assets" / "natural_earth"
    _link_or_copy(boundary_path, boundary_target / boundary_path.name)
    shutil.copy2(boundary_source, boundary_target / "source.json")

    return {
        "asset": "assets/nasa/world.200401.3x21600x10800.jpg",
        "globe_asset": "assets/nasa/world.200401.3x5400x2700.jpg",
        "archival_master": "assets/nasa/world.200401.3x21600x10800.jpg",
        "provenance": "assets/nasa/source.json",
        "boundary_dataset": f"assets/natural_earth/{boundary_path.name}",
        "boundary_provenance": {
            "dataset": boundary_manifest.get("dataset"),
            "source_url": boundary_manifest.get("source_url"),
            "license": boundary_manifest.get("license"),
            "sha256": boundary_record.get("sha256"),
            "boundary_policy": boundary_manifest.get("boundary_policy"),
        },
    }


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
    layer = apply_episode_map_data(folder, layer, map_shots, missing_policy="safe_omit")
    scene = dict(scene)
    scene["map_layer"] = layer
    scene["render_pipeline"] = "SATELLITE_MAP_ONLY"
    scene["renderer_ownership"] = {
        "geography": "licensed dynamic satellite tiles; NASA BMNG only for globe/continental fallback",
        "boundaries": "Natural Earth or episode-supplied sourced vector data",
        "characters": "DISABLED",
        "blender": "DISABLED_FOR_MAP_GEOMETRY; OPTIONAL_TANK_AIRCRAFT_SHIP_SPRITES_ONLY",
    }
    return scene


# Compatibility import for old callers. It now resolves to the map-only path.
ensure_nasa_map_layer = ensure_satellite_map_layer
ensure_hybrid_map_layer = ensure_satellite_map_layer
