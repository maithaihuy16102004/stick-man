"""Use Gemini for analysis only; render all assets with local VEBAY libraries.

Gemini converts an episode script into structured character/scene direction.
It never generates images or video. Character pixels are drawn locally and
animation remains the responsibility of Blender/VEBAY's character engine.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from ai_clip_studio.gemini_client import GeminiClient
from engine.scene_type_registry import CANONICAL_SCENE_TYPES, resolve_scene_type
from engine.character_design import (
    EMOTION_LIBRARY,
    draw_expressive_face,
    draw_foot,
    draw_hand,
    draw_smooth_joint,
    draw_tapered_limb,
    draw_torso_silhouette,
)


def _api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
                value, _ = winreg.QueryValueEx(handle, "GEMINI_API_KEY")
            return str(value).strip()
        except (OSError, ImportError):
            pass
    return ""


def _json_object(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I | re.S)
    value = json.loads(cleaned)
    # Some Gemini models return the requested shot array as the JSON root even
    # when the prompt shows {"shots": [...]}.  This is a lossless schema alias,
    # not a fallback or invented plan.
    if isinstance(value, list) and all(isinstance(item, dict) and item.get("id") for item in value):
        return {"shots": value}
    if not isinstance(value, dict):
        raise ValueError("Gemini visual analysis must be a JSON object")
    return value


def _normalize_longitude_window(lon_min: float, lon_max: float) -> tuple[float, float]:
    """Fit a possibly dateline-crossing longitude window into renderer space.

    Gemini can describe the same window as 160..205 or 160..-155.  Preserve
    its angular width and slide the window to the nearest edge of the current
    non-wrapping equirectangular renderer.
    """
    lon_min, lon_max = float(lon_min), float(lon_max)
    if lon_max <= lon_min:
        lon_max += 360.0
    span = lon_max - lon_min
    if not (0.0 < span <= 360.0):
        raise ValueError("invalid longitude span")
    while lon_min >= 180.0:
        lon_min -= 360.0
        lon_max -= 360.0
    while lon_max <= -180.0:
        lon_min += 360.0
        lon_max += 360.0
    if lon_max > 180.0:
        lon_max = 180.0
        lon_min = 180.0 - span
    if lon_min < -180.0:
        lon_min = -180.0
        lon_max = -180.0 + span
    return lon_min, lon_max


def _plan(script_text: str, character_ids: list[str], requested_scene: str) -> dict[str, Any]:
    prompt = f"""You are the visual-development analyst for a reusable local 2D stickman character and 3D Blender environment engine.
Analyze this Vietnamese episode script. You only describe production parameters; you do not create images.
Return strict JSON only.

Characters: {character_ids}
Requested scene: {requested_scene}

For every character infer one reusable original flat 2D stickman identity from the story. Preserve explicit traits. Use slim
adult stickman proportions, small oval head, long articulated limbs, round hands without fingers, no nose,
no ears and no chibi proportions. The character will be drawn by the local stickman library and composited over
Blender; never request a Blender character mesh. Give numerical RGB colors (0..1), silhouette, hair, tailored clothing, facial design, proportions,
personality, acting_notes, and default_emotion. The exact same face, hair, palette, outfit and proportions must
persist through every scene. Do not copy an existing character. Default tone is visual comedy for a fast viral short:
clear setup, escalating body acting, readable reaction, concise punchline, motivated meme/SFX timing.

Describe the Blender environment with world palette, slope, buildings, props, lighting, camera intent,
depth layers and character world positions. Keep the requested scene type when it is supported.

Schema:
{{
  "characters": {{"ID": {{
    "description":"...", "silhouette":"slim_adult", "hair_shape":"messy|short|round|spiky",
    "personality":"...", "acting_notes":["..."], "default_emotion":"neutral|confident|curious",
    "proportions": {{"head_scale":.95,"shoulder_width":.50,"torso_width":.48,
      "torso_length":.68,"arm_length":.82,"leg_length":.92,"limb_thickness":.045}},
    "face": {{"eye_spacing":.15,"eye_height":.04,"eye_shape":"oval",
      "brow_style":"soft","mouth_style":"simple_curve"}},
    "hair": {{"shape":"messy","fringe":"side_swept","spike_count":4,"volume":.95}},
    "outfit": {{"garment":"tapered_shirt","collar":"accent_ring","shoe_shape":"rounded"}},
    "signature_features":["two or three concise, repeatable visual traits"],
    "colors": {{"skin":[1,.78,.62], "hair":[.04,.04,.05], "shirt":[.85,.55,.08],
      "accent":[.05,.55,.55], "limbs":[.04,.04,.05], "shoes":[.03,.03,.04]}}
  }}}},
  "scene": {{"type":"stylized_hilly_street", "slope_degrees":8,
    "world_color":[.04,.05,.08], "palette":{{"ground":[.25,.25,.28]}},
    "buildings":[], "props":[], "lights":[], "depth_layers":["foreground","action","background"],
    "camera":{{"projection":"PERSP","position":[4,-9,3],"target":[0,0,1.3],"lens":35}},
    "character_world_positions":{{"ID":[-1,-1,0]}},
    "character_positions":{{"ID":{{"width":.22,"reference_distance":9}}}}
  }}
}}

SCRIPT:
{script_text}
"""
    client = GeminiClient(api_key=_api_key(), timeout=90)
    text, _, model = client.generate_json(prompt, max_tokens=5000)
    result = _json_object(text)
    result["planning_model"] = model
    return result


def ensure_scene_type_plan(folder: Path, script_text: str, source_shots: list[dict],
                           config: dict[str, Any]) -> dict[str, Any]:
    """Classify free-form scene names with Gemini and cache the validated plan."""
    fingerprint = hashlib.sha256(script_text.encode("utf-8")).hexdigest()
    cached = config.get("scene_type_plan")
    if (isinstance(cached, dict) and cached.get("schema_version") == 2
            and cached.get("script_sha256") == fingerprint):
        planned = cached.get("shots")
        if isinstance(planned, dict) and len(planned) == len(source_shots):
            return config

    aliases = config.get("scene_type_aliases", {})
    free_form: list[dict[str, Any]] = []
    for index, source in enumerate(source_shots, 1):
        raw = str(source.get("SCENE TYPE", "")).strip()
        try:
            resolved = resolve_scene_type(raw, aliases)
        except ValueError:
            resolved = None
        if resolved is None or resolved.method == "semantic_family":
            free_form.append({
                "id": f"SHOT_{index:02d}", "source_scene_type": raw,
                "visual": source.get("HÌNH ẢNH", source.get("HINH ANH", "")),
                "camera_rule": source.get("CAMERA RULE", ""),
                "motion_rule": source.get("MOTION RULE", ""),
            })

    if not free_form:
        shots = {}
        for index, source in enumerate(source_shots, 1):
            raw = source.get("SCENE TYPE", "")
            shots[f"SHOT_{index:02d}"] = {
                "source_scene_type": raw,
                "scene_family": resolve_scene_type(raw, aliases).canonical,
                "method": "canonical_or_episode_alias",
            }
        config["scene_type_plan"] = {"schema_version": 2, "script_sha256": fingerprint,
                                     "provider": "local_validation", "shots": shots}
        return config

    if not _api_key():
        shots = {}
        for index, source in enumerate(source_shots, 1):
            raw = source.get("SCENE TYPE", "")
            resolution = resolve_scene_type(raw, aliases)
            shots[f"SHOT_{index:02d}"] = {
                "source_scene_type": raw, "scene_family": resolution.canonical,
                "method": "local_semantic_fallback",
            }
        config["scene_type_plan"] = {
            "schema_version": 2, "script_sha256": fingerprint, "provider": "local_semantic_fallback",
            "warning": "GEMINI_API_KEY unavailable during Analyze", "shots": shots,
        }
        return config

    prompt = f"""You classify video shots for a reusable local Blender environment engine.
Read each full Vietnamese visual description, not just its free-form scene name.
Choose exactly one scene_family from this closed list:
{json.dumps(CANONICAL_SCENE_TYPES, ensure_ascii=False)}

Rules:
- map_studio_stage: geographic, NASA map, borders, routes, territory or top-down campaign graphics.
- historical_burning_city: a period city/street where fire or heavy smoke is a defining visual.
- indoor_room: command rooms, offices, halls and ordinary interiors.
- battlefield: outdoor battle, retreat, trench, snow march or military field environment.
- historical_set: other period architecture/set without a dominant fire.
- Characters remain flat 2D stickmen; classification covers only the 3D environment.
- For each free-form shot, also return an environment object made only from reusable scene data:
  palette, width/depth/height, buildings, props, barriers and fires. Coordinates are Blender meters.
  Each building/prop/barrier uses center:[x,y,z], size:[x,y,z], color:[r,g,b]. Fire uses [x,y,z].
  Keep the central action lane clear around x=-1..1, y=-2..3. Do not put characters in environment.
- Return strict JSON only:
  {{"shots":[{{"id":"SHOT_01","scene_family":"...","reason":"short",
  "environment":{{"palette":{{}},"buildings":[],"props":[],"barriers":[],"fires":[]}}}}]}}.

SHOTS:
{json.dumps(free_form, ensure_ascii=False, indent=2)}
"""
    client = GeminiClient(api_key=_api_key(), timeout=90)
    text, _, model = client.generate_json(prompt, max_tokens=2500)
    response = _json_object(text)
    rows = response.get("shots")
    if not isinstance(rows, list):
        raise ValueError("Gemini scene classification must contain a shots array")
    gemini_rows = {str(row.get("id")): row for row in rows if isinstance(row, dict)}
    shots: dict[str, Any] = {}
    for index, source in enumerate(source_shots, 1):
        shot_id = f"SHOT_{index:02d}"
        raw = str(source.get("SCENE TYPE", "")).strip()
        if shot_id in gemini_rows:
            family = str(gemini_rows[shot_id].get("scene_family", ""))
            validated = resolve_scene_type(family).canonical
            shots[shot_id] = {
                "source_scene_type": raw, "scene_family": validated,
                "method": "gemini_analysis", "reason": str(gemini_rows[shot_id].get("reason", "")),
            }
            environment = gemini_rows[shot_id].get("environment")
            if isinstance(environment, dict):
                template = normalize_scene_config(environment)
                if validated == "historical_burning_city" and "fires" in environment:
                    template["fires"] = environment["fires"]
                if "barriers" in environment:
                    template["barriers"] = environment["barriers"]
                scene = config.setdefault("scene", {})
                templates = scene.setdefault("templates", {})
                templates.setdefault(validated, template)
        else:
            resolution = resolve_scene_type(raw, aliases)
            shots[shot_id] = {
                "source_scene_type": raw, "scene_family": resolution.canonical,
                "method": "canonical_or_episode_alias",
            }
    config["scene_type_plan"] = {
        "schema_version": 2, "script_sha256": fingerprint, "provider": "Google Gemini API",
        "planning_model": model, "shots": shots,
    }
    generated_dir = folder / "generated" / "gemini"
    generated_dir.mkdir(parents=True, exist_ok=True)
    (generated_dir / "scene_type_analysis.json").write_text(
        json.dumps(config["scene_type_plan"], ensure_ascii=False, indent=2), encoding="utf-8")
    return config


def ensure_map_direction_plan(folder: Path, script_text: str, source_shots: list[dict],
                              config: dict[str, Any]) -> dict[str, Any]:
    """Use Gemini to turn narrative shots into cached NASA-map camera direction.

    Gemini chooses editorial framing only. It cannot invent borders, military
    routes, territorial control or historical facts; those still require
    episode-local sourced geometry.
    """
    prompt_version = 3
    fingerprint = hashlib.sha256(
        (script_text + f"\nMAP_DIRECTION_PROMPT_VERSION={prompt_version}").encode("utf-8")
    ).hexdigest()
    cached = config.get("map_direction_plan")
    if (isinstance(cached, dict) and cached.get("schema_version") == prompt_version
            and cached.get("script_sha256") == fingerprint):
        return config
    if not _api_key():
        config["map_direction_plan"] = {
            "schema_version": prompt_version, "script_sha256": fingerprint,
            "provider": "local_world_framing_fallback",
            "warning": "GEMINI_API_KEY unavailable during Analyze",
        }
        return config

    rows = []
    for index, source in enumerate(source_shots, 1):
        rows.append({
            "id": f"SHOT_{index:02d}",
            "voice": source.get("VOICE", ""),
            "visual": source.get("HÌNH ẢNH", source.get("HINH ANH", "")),
            "popup": source.get("POPUP", ""),
            "motion_rule": source.get("MOTION RULE", ""),
            "camera_rule": source.get("CAMERA RULE", ""),
        })
    prompt = f"""You are the map director for a vertical Vietnamese geography/history Short.
The final renderer is NASA Blue Marble raster plus sourced vector overlays. There is NO Blender and no 3D scene.
Read the complete shot meaning and return camera framing for every shot.

For each shot return:
- projection: globe only for an explicit Earth/world reveal, otherwise equirectangular.
- center_lon and center_lat.
- framing_start and framing_end with lon_min/lon_max/lat_min/lat_max in real WGS84 degrees.
- focal_points: zero to eight explicitly named places visible in this shot. Each point has label,
  lon and lat. Include multiple named locations when the narration compares or enumerates them
  (for example several beaches, cities or regions), so the local renderer can stagger labels.
- camera_motion: hook_zoom, push_in, pull_out, pan, track, or hold_drift.

Editorial rules learned from successful vertical map explainers:
- Compose for 9:16, keep the named place and route inside the central safe area.
- First visible movement begins immediately. Use a wider start and tighter end for zoom_in; reverse for zoom_out.
- Change geographic scale or focal point meaningfully every shot; avoid eight identical world views.
- Use exact geographic coordinates only for well-known named locations. If uncertain, choose a safe regional framing and omit focal coordinates.
- Do not create historical borders, military paths, attacks, damage radii, territorial control, statistics or unsupported facts.
- Longitude must stay within -180..180, latitude within -90..90, and min must be lower than max.
- Blue Marble is a global/regional source, not street imagery: never frame tighter than about 10 degrees longitude and 18 degrees latitude. Use a marker to identify a city.

Return strict JSON only:
{{"shots":[{{"id":"SHOT_01","projection":"equirectangular","center_lon":0,
"center_lat":20,"framing_start":{{"lon_min":-20,"lon_max":40,"lat_min":20,"lat_max":70}},
"framing_end":{{"lon_min":20,"lon_max":50,"lat_min":40,"lat_max":65}},
"focal_points":[{{"label":"Paris","lon":2.35,"lat":48.86}}],"camera_motion":"push_in"}}]}}

SHOTS:
{json.dumps(rows, ensure_ascii=False, indent=2)}
"""
    client = GeminiClient(api_key=_api_key(), timeout=90)
    text, _, model = client.generate_json(prompt, max_tokens=5000)
    response = _json_object(text)
    planned = response.get("shots")
    if not isinstance(planned, list):
        raise ValueError("Gemini map direction must contain a shots array")

    def bounds(value: Any, shot_id: str, field: str) -> dict[str, float]:
        if not isinstance(value, dict):
            raise ValueError(f"Gemini map direction {shot_id}.{field} must be an object")
        result = {key: float(value[key]) for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
        lon_min, lon_max = result["lon_min"], result["lon_max"]
        # Gemini may express a dateline-crossing view as 160..205 or
        # 160..-155.  The current equirectangular renderer uses one
        # continuous [-180, 180] crop, so preserve the requested span and
        # slide that window against the nearest world edge.  This keeps
        # New Zealand/Fiji/Alaska renderable without pretending the camera
        # can wrap a raster that does not yet support wrapped sampling.
        try:
            lon_min, lon_max = _normalize_longitude_window(lon_min, lon_max)
        except ValueError:
            raise ValueError(f"Gemini map direction {shot_id}.{field} has invalid longitude bounds")
        result["lon_min"], result["lon_max"] = lon_min, lon_max
        if not (-90 <= result["lat_min"] < result["lat_max"] <= 90):
            raise ValueError(f"Gemini map direction {shot_id}.{field} has invalid latitude bounds")
        # Preserve actual source detail. Blue Marble is a global/regional
        # raster, so city identification comes from a marker rather than a
        # blurry pseudo street-level enlargement.
        for low, high, minimum, floor, ceiling in (
            ("lon_min", "lon_max", 10.0, -180.0, 180.0),
            ("lat_min", "lat_max", 18.0, -90.0, 90.0),
        ):
            span = result[high] - result[low]
            if span >= minimum:
                continue
            center = (result[low] + result[high]) * .5
            new_low = max(floor, min(center - minimum * .5, ceiling - minimum))
            result[low], result[high] = new_low, new_low + minimum
        return result

    by_id = {str(row.get("id")): row for row in planned if isinstance(row, dict)}
    shot_configs: dict[str, Any] = {}
    markers = []
    for index in range(1, len(source_shots) + 1):
        shot_id = f"SHOT_{index:02d}"
        row = by_id.get(shot_id)
        if not row:
            raise ValueError(f"Gemini map direction missing {shot_id}")
        projection = str(row.get("projection", "equirectangular")).lower()
        if projection not in {"equirectangular", "globe"}:
            raise ValueError(f"Gemini map direction {shot_id} has invalid projection: {projection}")
        framing_start = bounds(row.get("framing_start"), shot_id, "framing_start")
        framing_end = bounds(row.get("framing_end"), shot_id, "framing_end")
        if framing_start == framing_end:
            span = framing_end["lon_max"] - framing_end["lon_min"]
            drift = min(1.2, span * .045)
            if framing_end["lon_max"] + drift <= 180:
                framing_end["lon_min"] += drift
                framing_end["lon_max"] += drift
            else:
                framing_end["lon_min"] -= drift
                framing_end["lon_max"] -= drift
        shot_configs[shot_id] = {
            "projection": projection,
            "center_lon": ((float(row.get("center_lon", 0)) + 180.0) % 360.0) - 180.0,
            "center_lat": float(row.get("center_lat", 20)),
            "globe_radius": .41,
            "framing_start": framing_start,
            "framing_end": framing_end,
            "camera_motion": str(row.get("camera_motion", "hold_drift")),
            "panel": {"fullscreen": True},
        }
        points = list(row.get("focal_points") or [])[:8]
        if not points and row.get("focal_label"):
            points = [{"label": row.get("focal_label"), "lon": row.get("focal_lon"),
                       "lat": row.get("focal_lat")}]
        seen_labels: set[str] = set()
        for point_index, point in enumerate(points):
            if not isinstance(point, dict):
                continue
            label = str(point.get("label") or "").strip()
            lon, lat = point.get("lon"), point.get("lat")
            if not label or lon is None or lat is None or label.casefold() in seen_labels:
                continue
            lon, lat = ((float(lon) + 180.0) % 360.0) - 180.0, float(lat)
            if -180 <= lon <= 180 and -90 <= lat <= 90:
                seen_labels.add(label.casefold())
                markers.append({
                    "id": f"gemini_focal_{shot_id.lower()}_{point_index + 1:02d}",
                    "label": label, "lon": lon, "lat": lat, "visible_shots": [shot_id],
                    "color": [255, 206, 66], "label_color": [255, 255, 255],
                })
    scene = config.setdefault("scene", {})
    layer = scene.setdefault("map_layer", {})
    layer["shots"] = shot_configs
    existing_markers = [item for item in layer.get("markers", [])
                        if not str(item.get("id", "")).startswith("gemini_focal_")]
    layer["markers"] = existing_markers + markers
    layer.setdefault("layout", "fullscreen_9_16")
    layer.setdefault("grade", {"saturation": .94, "contrast": 1.18, "brightness": .88})
    config["map_direction_plan"] = {
        "schema_version": prompt_version, "script_sha256": fingerprint,
        "provider": "Google Gemini API", "planning_model": model,
        "shots": shot_configs, "markers": markers,
        "fact_policy": "camera framing only; sourced geometry required for historical/military claims",
    }
    generated_dir = folder / "generated" / "gemini"
    generated_dir.mkdir(parents=True, exist_ok=True)
    (generated_dir / "map_direction_analysis.json").write_text(
        json.dumps(config["map_direction_plan"], ensure_ascii=False, indent=2), encoding="utf-8")
    return config


def _rgb(value: Any, fallback: tuple[int, int, int]) -> tuple[int, int, int, int]:
    if isinstance(value, list) and len(value) >= 3:
        try:
            vals = [float(value[i]) for i in range(3)]
            if max(vals) <= 1.0:
                vals = [v * 255 for v in vals]
            return tuple(max(0, min(255, round(v))) for v in vals) + (255,)
        except (TypeError, ValueError):
            pass
    return (*fallback, 255)


def normalize_scene_config(scene: dict[str, Any]) -> dict[str, Any]:
    """Normalize flexible Gemini analysis into the strict local Blender contract."""
    normalized = dict(scene)
    buildings = []
    for index, raw in enumerate(scene.get("buildings", [])):
        item = dict(raw)
        size = list(item.get("size", [3.2, 2.4, 5.0]))
        center = list(item.get("center", item.get("position", [(-1) ** index * 6.5, index * 3, 0])))
        while len(center) < 3:
            center.append(0.0)
        if abs(float(center[0])) < 6.4:
            center[0] = (-1.0 if float(center[0]) < 0 else 1.0) * (6.4 + float(size[0]) * .5)
        if "center" not in item:
            center[2] += float(size[2]) * .5
        item.update({"id": item.get("id", f"building_{index}"), "center": center,
                     "size": size, "color": item.get("color", [.44, .31, .23])})
        buildings.append(item)
    normalized["buildings"] = buildings
    props = []
    for index, raw in enumerate(scene.get("props", [])):
        item = dict(raw)
        model = str(item.get("model", item.get("type", "block")))
        center = list(item.get("center", item.get("position", [0, 0, .5])))
        size = list(item.get("size", item.get("scale", [.5, .5, .5])))
        item.update({"id": item.get("id", f"prop_{index}"), "model": model,
                     "center": center, "size": size,
                     "color": item.get("color", normalized.get("palette", {}).get("ball", [.7, .2, .2]))})
        props.append(item)
    normalized["props"] = props
    return normalized


def _fallback_shirt(character_id: str) -> tuple[int, int, int]:
    digest = hashlib.sha256(character_id.encode("utf-8")).digest()
    choices = ((220, 151, 31), (48, 150, 160), (202, 76, 86), (73, 118, 185), (114, 158, 74))
    return choices[digest[0] % len(choices)]


def _draw_local_character(target: Path, character_id: str, design: dict[str, Any]) -> None:
    """Draw an articulated base sprite using only local Pillow/VEBAY primitives."""
    canvas = Image.new("RGBA", (1024, 1536), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    colors = design.get("colors") if isinstance(design.get("colors"), dict) else {}
    skin = _rgb(colors.get("skin"), (255, 205, 166))
    hair = _rgb(colors.get("hair"), (18, 17, 20))
    shirt = _rgb(colors.get("shirt"), _fallback_shirt(character_id))
    accent = _rgb(colors.get("accent"), (30, 150, 154))
    limb = _rgb(colors.get("limbs"), (25, 25, 28))
    shoes = _rgb(colors.get("shoes"), (18, 18, 21))
    ink = (16, 16, 18, 255)

    # Adult stickman proportions: head is deliberately small, limbs long.
    hip = (512, 828)
    left_knee, right_knee = (454, 1090), (570, 1090)
    left_ankle, right_ankle = (438, 1380), (588, 1380)
    left_shoulder, right_shoulder = (411, 480), (613, 480)
    left_elbow, right_elbow = (371, 682), (653, 682)
    left_wrist, right_wrist = (350, 871), (674, 871)

    # Back limbs first for clean depth-aware overlap.
    draw_tapered_limb(draw, hip, right_knee, 42, 29, limb, curvature=-7)
    draw_tapered_limb(draw, right_knee, right_ankle, 31, 22, limb, curvature=5)
    draw_smooth_joint(draw, right_knee, 19, limb)
    draw_foot(draw, right_ankle, 1.0, 58, shoes)
    draw_tapered_limb(draw, right_shoulder, right_elbow, 34, 24, limb, curvature=7)
    draw_tapered_limb(draw, right_elbow, right_wrist, 25, 18, limb, curvature=-5)
    draw_smooth_joint(draw, right_elbow, 14, limb)
    draw_hand(draw, right_wrist, 0.0, 38, limb, hand_shape="paddle")

    draw_torso_silhouette(draw, (512, 445), hip, 220, 142, shirt, ink, 8)
    draw.arc((458, 418, 566, 500), start=5, end=175, fill=accent, width=18)

    draw_tapered_limb(draw, hip, left_knee, 42, 29, limb, curvature=7)
    draw_tapered_limb(draw, left_knee, left_ankle, 31, 22, limb, curvature=-5)
    draw_smooth_joint(draw, left_knee, 19, limb)
    draw_foot(draw, left_ankle, -1.0, 58, shoes)
    draw_tapered_limb(draw, left_shoulder, left_elbow, 34, 24, limb, curvature=-7)
    draw_tapered_limb(draw, left_elbow, left_wrist, 25, 18, limb, curvature=5)
    draw_smooth_joint(draw, left_elbow, 14, limb)
    draw_hand(draw, left_wrist, 0.0, 38, limb, hand_shape="paddle")

    # Separate local layer keeps face coordinates independent of body placement.
    head = Image.new("RGBA", (268, 280), (0, 0, 0, 0))
    hd = ImageDraw.Draw(head, "RGBA")
    hd.ellipse((7, 8, 261, 274), fill=skin, outline=ink, width=8)
    hair_shape = str(design.get("hair_shape", "messy")).lower()
    crown = [(8, 127), (16, 59), (51, 23), (77, 5), (104, 22), (132, 0),
             (153, 20), (187, 4), (205, 31), (244, 26), (230, 58), (263, 74),
             (244, 132), (218, 92), (190, 83), (159, 68), (128, 83), (95, 70),
             (61, 94), (36, 82)]
    if hair_shape == "round":
        crown = [(9, 132), (12, 66), (48, 22), (103, 3), (166, 7), (222, 35),
                 (260, 82), (245, 132), (210, 92), (134, 72), (62, 91)]
    hd.polygon(crown, fill=hair)
    emotion = EMOTION_LIBRARY.get(str(design.get("default_emotion", "neutral")),
                                  EMOTION_LIBRARY["neutral"])
    draw_expressive_face(hd, 268, 280, skin[:3], ink[:3], emotion, .53, .17, .72)
    canvas.alpha_composite(head, (378, 86))

    target.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(target)


def ensure_episode_assets(folder: Path, script_text: str, character_ids: list[str],
                          requested_scene: str) -> dict[str, Any]:
    """Analyze missing production data with Gemini, then build it entirely locally."""
    missing = [name for name in character_ids if not (folder / "characters" / f"{name}.png").is_file()
               and not (folder / "characters" / name).is_dir()]
    config_path = folder / "episode_config.json"
    existing = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    needs_scene = not existing.get("scene")
    if not missing and not needs_scene:
        return {"generated_characters": [], "scene_generated": False}
    if not _api_key():
        dependency = f"character PNG: {missing}" if missing else "scene analysis"
        raise FileNotFoundError(f"GEMINI_API_KEY: required for missing {dependency}")

    plan = _plan(script_text, missing or character_ids, requested_scene)
    generated_dir = folder / "generated" / "gemini"
    generated_dir.mkdir(parents=True, exist_ok=True)
    (generated_dir / "visual_analysis.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    character_plans = plan.get("characters") if isinstance(plan.get("characters"), dict) else {}
    created: list[str] = []
    for character_id in missing:
        design = character_plans.get(character_id)
        if not isinstance(design, dict):
            design = {"description": f"slim adult 2D stickman named {character_id}"}
        target = folder / "characters" / f"{character_id}.png"
        _draw_local_character(target, character_id, design)
        identity_payload = json.dumps(design, ensure_ascii=False, sort_keys=True).encode("utf-8")
        provenance = {
            "schema": "vebay.generated-asset.v2",
            "character_id": character_id,
            "identity_fingerprint": hashlib.sha256(identity_payload).hexdigest(),
            "design_analysis": {"provider": "Google Gemini API", "model": plan.get("planning_model")},
            "render_method": "VEBAY local Pillow character-design library",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "rights": {"status": "UNVERIFIED", "commercial_use": None},
            "technical_status": "INTERNAL_PREVIEW",
            "source_description": design,
        }
        (folder / "characters" / f"{character_id}.provenance.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8")
        created.append(character_id)

    scene = normalize_scene_config(plan.get("scene")) if isinstance(plan.get("scene"), dict) else {}
    if scene:
        supported = set(CANONICAL_SCENE_TYPES)
        planned_type = str(scene.get("type", "urban_street_parallax"))
        if requested_scene == "stylized_hilly_street":
            planned_type = requested_scene
        elif planned_type not in supported:
            planned_type = "urban_street_parallax"
        scene["type"] = planned_type
        existing["scene"] = scene
        existing["auto_generated_by"] = "gemini_analysis_plus_local_renderer"
        existing["asset_generation"] = {
            "analysis_provider": "Google Gemini API",
            "planning_model": plan.get("planning_model"),
            "image_generation": "LOCAL_ONLY",
            "video_generation": "LOCAL_ONLY",
            "rights_status": "UNVERIFIED",
            "scope": "INTERNAL_PREVIEW",
        }
        config_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"generated_characters": created, "scene_generated": bool(scene),
            "planning_model": plan.get("planning_model"), "render_method": "LOCAL_ONLY"}
