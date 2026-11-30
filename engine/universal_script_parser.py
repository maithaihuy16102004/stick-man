"""Compile a structured episode Markdown script into a checked timeline."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .delivery_policy import DELIVERY_FPS, fps_override_reason
from .quality_profiles import resolve_quality_profile
from .scene_type_registry import resolve_scene_type


SHOT = re.compile(r"^(?:#{1,3}\s*)?SHOT\s*0*(\d+)\s*(?:[—–:-]\s*)?(.*)$", re.I)
FIELD = re.compile(r"^\s*(VOICE|HÌNH ẢNH|HINH ANH|POPUP|SFX|MOTION RULE|CAMERA RULE|SCENE TYPE|CHARACTERS)\s*:\s*(.*)$", re.I)
CLOCK = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")
FORMAT = {"9:16": (1080, 1920), "16:9": (1920, 1080)}


def _map_transition(index: int, source: dict, fps: int) -> dict | None:
    """Choose a restrained map-to-map edit; episode text stays data, not code."""
    if index == 0:
        return None
    motion = str(source.get("MOTION RULE", "")).casefold()
    camera = str(source.get("CAMERA RULE", "")).casefold()
    if "zoom_out" in motion or "wide_reveal" in camera:
        kind, seconds, audio_cut = "speed_ramp", .24, "j_cut"
    elif any(token in motion for token in ("flash", "event_pulse", "warning_pulse")):
        kind, seconds, audio_cut = "whip_pan", .18, "j_cut"
    else:
        kind, seconds, audio_cut = "match_cut", .20, "l_cut"
    return {
        "kind": kind,
        "duration_frames": max(2, round(seconds * fps)),
        "audio_cut": audio_cut,
        "j_cut_sec": .16 if audio_cut == "j_cut" else 0.0,
        "direction": "right" if index % 2 else "left",
        "strength": .12,
        "source": "automatic_map_editorial_v1",
    }


def _motion_events(rule: str, start_world: list[float], scene: dict,
                   direction: float = 1.0) -> tuple[list[dict], list[float], float]:
    """Compile semantic motion words into reusable acting beats and blocking."""
    tokens = [re.sub(r"[^a-z0-9_]+", "_", item.strip().lower()).strip("_")
              for item in rule.split(",") if item.strip()]
    if not tokens:
        tokens = ["idle"]
    aliases = {
        "idle_breathing": "idle", "notice": "look", "acceleration": "run",
        "missed_contact": "reach", "bounce": "surprise", "awkward_reaction": "react",
        "head_turn": "look", "weight_shift": "weight_shift", "anticipate_run": "anticipate_run",
        "sudden_stop": "sudden_stop", "impact": "impact", "recoil": "recoil",
        "lose_balance": "lose_balance", "pivot": "pivot",
    }
    position = [float(v) for v in start_world]
    events: list[dict] = []
    props = scene.get("props", []) if isinstance(scene.get("props"), list) else []
    target = next((str(p.get("id")) for p in props if p.get("id")), None)
    moving = {"walk": .75, "run": 1.45}
    for index, token in enumerate(tokens):
        action = aliases.get(token, token)
        at = index / max(1, len(tokens) - 1)
        event = {"at": round(at, 4), "action": action,
                 "facing": "right" if direction >= 0 else "left", "world": position.copy()}
        if target and action in {"look", "reach", "point", "surprise", "impact"}:
            event["target"] = target
            if action == "reach":
                event["interaction"] = "reach"
        events.append(event)
        if action == "pivot":
            direction *= -1
            event["facing"] = "right" if direction >= 0 else "left"
        distance = moving.get(action, 0.0)
        position[1] += direction * distance
    # Hold the ending world position so the next shot begins without a jump.
    if events:
        events[-1]["world"] = position.copy()
    return events, position, direction


def _camera_plan(rule: str, actions: dict[str, list[dict]], scene: dict) -> dict:
    """Legacy camera metadata compiler; map framing is owned by Gemini plan."""
    actor_events = next((events for events in actions.values() if events), [])
    start = list(actor_events[0].get("world", [0, 0, 0])) if actor_events else [0, 0, 0]
    end = list(actor_events[-1].get("world", start)) if actor_events else start
    key = re.sub(r"[^a-z0-9_]+", "_", rule.lower()).strip("_")
    if "side_tracking" in key:
        return {"projection": "PERSP", "position": [4.0, start[1] - .4, 2.5],
                "target": [start[0], start[1], 1.15], "end_position": [4.0, end[1] - .4, 2.5],
                "end_target": [end[0], end[1], 1.15], "lens": 48}
    if "three_quarter" in key or "dolly_tracking" in key:
        return {"projection": "PERSP", "position": [3.2, start[1] - 5.4, 3.0],
                "target": [start[0], start[1], 1.15], "end_position": [3.2, end[1] - 4.8, 2.7],
                "end_target": [end[0], end[1], 1.05], "lens": 38, "dolly": .06}
    if "low_angle" in key or "impact_close" in key:
        return {"projection": "PERSP", "position": [2.8, start[1] - 4.2, .72],
                "target": [start[0], start[1], .88], "end_position": [2.4, end[1] - 3.7, .9],
                "end_target": [end[0], end[1], .94], "lens": 44, "end_lens": 50}
    if "reaction" in key or "medium" in key:
        return {"projection": "PERSP", "position": [3.0, start[1] - 5.0, 2.15],
                "target": [start[0], start[1], 1.25], "end_position": [3.4, end[1] - 5.2, 2.25],
                "end_target": [end[0], end[1], 1.25], "lens": 50, "orbit_degrees": 4}
    base = scene.get("camera", {})
    return {**base, "orbit_degrees": float(base.get("orbit_degrees", 3))}


def normalize_script_markdown(text: str) -> str:
    """Repair common escaped-Markdown pasted by chat tools."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    nonempty = [line for line in lines if line.strip()]
    escaped = sum(line.rstrip().endswith("\\") for line in nonempty)
    pasted_with_escapes = escaped >= max(3, len(nonempty) // 2)
    repaired = []
    for line in lines:
        if line.lstrip().startswith("\\##"):
            prefix = line[:len(line) - len(line.lstrip())]
            line = prefix + line.lstrip()[1:]
        if pasted_with_escapes and line.rstrip().endswith("\\"):
            line = line.rstrip()[:-1]
        repaired.append(line)
    return "\n".join(repaired).strip() + "\n"


def _seconds(value: str) -> int:
    match = CLOCK.fullmatch(value.strip())
    if not match:
        raise ValueError(f"invalid timecode: {value}")
    first, second, third = match.groups()
    return int(first) * 60 + int(second) if third is None else int(first) * 3600 + int(second) * 60 + int(third)


def _source_fields(text: str) -> tuple[dict, list[dict]]:
    global_fields: dict[str, str] = {}
    shots: list[dict] = []
    active: dict | None = None
    last_field: str | None = None
    for raw in text.splitlines():
        line = raw.strip().lstrip("# ").strip()
        if not line or line.startswith("<!--"):
            continue
        shot_match = SHOT.match(line)
        if shot_match:
            active = {"number": int(shot_match.group(1)), "timecode": shot_match.group(2).strip()}
            shots.append(active)
            last_field = None
            continue
        field_match = FIELD.match(line)
        if field_match and active is not None:
            key = field_match.group(1).upper()
            active[key] = field_match.group(2).strip().strip('"')
            last_field = key
            continue
        if active is None and ":" in line:
            key, _, value = line.partition(":")
            global_fields[key.strip().upper()] = value.strip()
        elif active is not None and last_field:
            active[last_field] = (active[last_field] + " " + line.lstrip("> ")).strip()
    return global_fields, shots


def parse_script(folder: Path) -> dict:
    script = folder / "script.md"
    if not script.is_file():
        raise FileNotFoundError(script)
    raw_text = script.read_text(encoding="utf-8")
    script_text = normalize_script_markdown(raw_text)
    if script_text != raw_text:
        script.write_text(script_text, encoding="utf-8")
    globals_, source_shots = _source_fields(script_text)
    if not source_shots:
        raise ValueError("script.md needs at least one SHOT section")
    serious_terms = (
        "chiến tranh", "hạt nhân", "thường dân", "khủng hoảng", "pháo kích",
        "quân đội", "trận đánh", "phản công", "đầu hàng", "bao vây",
        "war", "nuclear", "civilian", "crisis", "artillery", "battle",
    )
    serious_subject = ("war" in globals_.get("SCENE_TYPE", "").casefold()
                       or any(term in script_text.casefold() for term in serious_terms))
    aspect = globals_.get("FORMAT", "9:16")
    if aspect not in FORMAT:
        raise ValueError(f"unsupported format: {aspect}")
    requested_fps = int(globals_.get("FPS", 30))
    if requested_fps not in (24, 30, 60):
        raise ValueError("fps must be 24, 30, or 60")
    contains_map = any(
        source.get("SCENE TYPE", globals_.get("SCENE_TYPE", "")) == "map_studio_stage"
        for source in source_shots
    )
    config_path = folder / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    render_pipeline = str(config.get("render_pipeline", "SATELLITE_MAP_ONLY")).upper()
    if render_pipeline in {"HYBRID_NASA_MAP_BLENDER", "BLENDER", "HYBRID"}:
        render_pipeline = "SATELLITE_MAP_ONLY"
    if render_pipeline == "NASA_MAP_ONLY":
        render_pipeline = "SATELLITE_MAP_ONLY"
    if render_pipeline != "SATELLITE_MAP_ONLY":
        raise ValueError("render_pipeline must be SATELLITE_MAP_ONLY; Blender rendering is disabled")
    config["render_pipeline"] = render_pipeline
    contains_map = True
    # One cadence across preview and production prevents approval/final motion
    # from diverging. Keep requested_fps for audit, but encode at the global
    # VEBAY delivery policy selected by the user.
    fps = DELIVERY_FPS
    if config.get("auto_generate_assets", False):
        from .gemini_asset_generator import ensure_map_direction_plan
        config = ensure_map_direction_plan(folder, script_text, source_shots, config)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    if config.get("auto_generate_assets", False) and render_pipeline != "SATELLITE_MAP_ONLY":
        from .gemini_asset_generator import ensure_scene_type_plan
        config = ensure_scene_type_plan(folder, script_text, source_shots, config)
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    declared_characters: list[str] = []
    scene = dict(config.get("scene", {}))
    if scene:
        from .gemini_asset_generator import normalize_scene_config
        scene = normalize_scene_config(scene)
    config["character_render_mode"] = "DISABLED"
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    scene["character_identities"] = {}
    scene["character_render_mode"] = "DISABLED"
    scene["content_style"] = config.get("content_style", {
        "tone": "comedy", "distribution": "viral_short", "pacing": "fast",
        "reaction_emphasis": True, "meme_timing": True,
    })
    scene_type = "map_studio_stage"
    scene_type_aliases = config.get("scene_type_aliases", {})
    if not isinstance(scene_type_aliases, dict):
        raise ValueError("episode_config.json scene_type_aliases must be an object")
    global_resolution = resolve_scene_type(scene_type, scene_type_aliases)
    scene["source_type"] = global_resolution.source
    scene["type"] = global_resolution.canonical
    available: dict[str, Path] = {}
    pose_library: dict[str, dict[str, str]] = {}
    shots = []
    expected_start = 0
    for index, source in enumerate(source_shots, 1):
        if source["number"] != index:
            raise ValueError("SHOT numbers must be contiguous from 01")
        clocks = CLOCK.findall(source["timecode"])
        if len(clocks) != 2:
            raise ValueError(f"SHOT {index:02d} needs start and end timecodes")
        strings = CLOCK.finditer(source["timecode"])
        stamps = [match.group(0) for match in strings]
        start = _seconds(stamps[0]) * fps
        end = _seconds(stamps[1]) * fps
        if start != expected_start or end <= start:
            raise ValueError(f"SHOT {index:02d}: timeline must be contiguous and positive")
        expected_start = end
        visual = source.get("HÌNH ẢNH", source.get("HINH ANH", ""))
        voice = source.get("VOICE", "")
        if not visual or not voice:
            raise ValueError(f"SHOT {index:02d}: VOICE and HÌNH ẢNH are required")
        source_characters = [name.strip() for name in source.get("CHARACTERS", "").split(",") if name.strip()]
        characters: list[str] = []
        identifier = f"SHOT_{index:02d}"
        popup = source.get("POPUP", "")
        actions: dict[str, list[dict]] = {}
        configured_camera = config.get("cameras", {}).get(identifier, {})
        camera = configured_camera or _camera_plan(source.get("CAMERA RULE", "gentle_orbit"), actions, scene)
        raw_sfx = source.get("SFX", "").strip()
        explicit_silence = raw_sfx.casefold() in ("none", "không", "khong")
        requested_scene_type = source.get("SCENE TYPE", scene_type)
        plan_root = config.get("scene_type_plan", {})
        planned_scene = (plan_root.get("shots", {}).get(identifier, {})
                         if isinstance(plan_root, dict) else {})
        planned_family = planned_scene.get("scene_family") if isinstance(planned_scene, dict) else None
        scene_resolution = resolve_scene_type("map_studio_stage", scene_type_aliases)
        configured_overlays = config.get("overlays", {}).get(
            identifier, [{"type": "kinetic_popup", "text": popup}] if popup else []
        )
        if serious_subject:
            configured_overlays = [
                item for item in configured_overlays
                if str(item.get("type", "")).casefold() != "meme_asset"
            ]
        shot = {
            "id": identifier,
            "start_frame": start,
            "end_frame": end,
            "voice": voice,
            "visual": visual,
            "popup": popup,
            "sfx": (list(config.get("shot_sfx", {}).get(identifier, []))
                    if not explicit_silence else []) or
                   ([] if not raw_sfx or explicit_silence else
                    [item.strip() for item in raw_sfx.split(",")]),
            "sfx_policy": "explicit_none" if explicit_silence else ("scripted" if raw_sfx else "auto"),
            "motion_rule": source.get("MOTION RULE", "idle_breathing"),
            "camera_rule": source.get("CAMERA RULE", "gentle_orbit"),
            "scene_type": scene_resolution.canonical,
            "source_scene_type": requested_scene_type,
            "scene_type_resolution": "forced_nasa_map_only",
            "characters": characters,
            "source_characters": source_characters,
            "character_policy": "disabled_map_only",
            "overlays": configured_overlays,
            "camera": camera,
            "actions": actions,
            "editorial": dict(config.get("shot_editorial", {}).get(identifier, {})),
        }
        if shot["editorial"].get("transition_in"):
            shot["transition_in"] = dict(shot["editorial"]["transition_in"])
        elif bool(config.get("editorial_auto", True)):
            shot["transition_in"] = _map_transition(index - 1, source, fps)
        shots.append(shot)
    width, height = FORMAT[aspect]
    if contains_map:
        from .hybrid_map_assets import ensure_satellite_map_layer
        scene = ensure_satellite_map_layer(folder, scene, shots, aspect)
    result = {
        "episode_id": globals_.get("EPISODE_ID", folder.name),
        "format": aspect, "width": width, "height": height, "fps": fps,
        "requested_fps": requested_fps,
        "fps_override_reason": fps_override_reason(requested_fps),
        "total_frames": expected_start, "scene": scene, "shots": shots,
        "scene_type_aliases": scene_type_aliases,
        "characters": {name: str(path.relative_to(folder)).replace("\\", "/") for name, path in available.items()},
        "pose_library": pose_library,
        "audio": config.get("audio", {}),
        "content_policy": {"serious_subject": serious_subject,
                           "automatic_memes": bool(config.get("allow_automatic_memes", False))},
        "editorial": {
            "preset": "vertical_map_retention_v1",
            "safe_text_zone": {"top": .08, "bottom": .18, "left": .07, "right": .07},
            "transition_policy": "match_cut_primary_whip_and_speed_ramp_on_motivated_beats",
            **config.get("editorial", {}),
        },
        "render_scale": int(config.get("render_scale", 50)),
        "quality_profile": resolve_quality_profile({"quality_profile": config.get("quality_profile", {})}),
    }
    if result["episode_id"] != folder.name:
        raise ValueError("episode_id must match folder name")
    if config.get("media_auto", True):
        from .script_media_resolver import resolve_timeline_media
        resolve_timeline_media(folder, result)
    (folder / "episode_timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
