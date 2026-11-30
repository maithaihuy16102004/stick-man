"""Compile loose Vietnamese/English war-map scripts into a local edit plan.

This compiler is episode-agnostic.  It never invents borders, unit positions,
attacks, casualties or weapon ranges.  Script text selects reusable animation
primitives; factual geometry stays in a job-local ``map_data.json`` sidecar.
The Korea script supplied during development is an acceptance fixture only.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .delivery_policy import DELIVERY_FPS, fps_override_reason

SHOT_RE = re.compile(r"^(?:#{1,3}\s*)?SHOT\s*0*(\d+)\s*[—–:-]?\s*(.*)$", re.I)
FIELD_RE = re.compile(
    r"^(VOICE|HÌNH ẢNH|HINH ANH|CHARACTERS|POPUP|SFX|MOTION RULE|CAMERA RULE|SCENE TYPE)\s*:\s*(.*)$",
    re.I,
)
TIME_RE = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")

SUPPORTED_PRIMITIVES = {
    "reveal", "zoom_in", "zoom_out", "pan", "hold", "highlight",
    "reveal_boundary", "event_pulse", "expand", "flash", "warning_pulse",
    "ripple", "dim_lights", "pulse", "aircraft_fly", "bomb_drop", "tank_advance",
    "troops_spread", "territory_capture", "front_advance", "route_draw",
}
FACT_SENSITIVE = {
    "aircraft_fly", "bomb_drop", "tank_advance", "troops_spread",
    "territory_capture", "front_advance", "route_draw", "highlight",
    "reveal_boundary", "event_pulse", "warning_pulse", "ripple", "dim_lights",
}
NON_MAP_ACTING = {
    "notice", "head_turn", "clutch_bag", "recoil", "look_around",
    "lower_head", "weight_shift", "slow_recover",
}


class MapCompileError(ValueError):
    """The script cannot safely become a map timeline."""


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFD", str(value or "").lower())
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn")


def _seconds(value: str) -> int:
    match = TIME_RE.fullmatch(value.strip())
    if not match:
        raise MapCompileError(f"invalid timecode: {value}")
    a, b, c = match.groups()
    return int(a) * 60 + int(b) if c is None else int(a) * 3600 + int(b) * 60 + int(c)


def parse_script_text(text: str) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Parse the strict Markdown interchange format without writing files."""
    globals_: dict[str, str] = {}
    shots: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    last_field: str | None = None
    normalized = str(text).replace("\r\n", "\n").replace("\r", "\n")
    for raw in normalized.splitlines():
        line = raw.strip()
        if line.startswith("\\"):
            line = line[1:]
        if line.endswith("\\"):
            line = line[:-1].rstrip()
        stripped = line.lstrip("# ").strip()
        if not stripped:
            continue
        match = SHOT_RE.match(stripped)
        if match:
            current = {"number": int(match.group(1)), "timecode": match.group(2).strip()}
            shots.append(current)
            last_field = None
            continue
        match = FIELD_RE.match(stripped)
        if match and current is not None:
            key = match.group(1).upper()
            current[key] = match.group(2).strip().strip('"')
            last_field = key
            continue
        if current is None and ":" in stripped:
            key, _, value = stripped.partition(":")
            globals_[key.strip().upper()] = value.strip()
        elif current is not None and last_field:
            current[last_field] = (current[last_field] + " " + stripped).strip()
    if not shots:
        raise MapCompileError("script needs at least one SHOT section")
    return globals_, shots


def _tokens(value: str) -> list[str]:
    return [re.sub(r"[^a-z0-9_]+", "_", item.strip().lower()).strip("_")
            for item in str(value or "").split(",") if item.strip()]


def _transition(previous: dict | None, current: dict) -> dict:
    if previous is None:
        return {"kind": "hook_zoom", "duration_frames_60fps": 18, "sfx_role": "impact_or_whoosh"}
    prev_map = previous["route"] == "map"
    cur_map = current["route"] == "map"
    if prev_map and cur_map:
        return {"kind": "match_cut", "duration_frames_60fps": 10,
                "match_key": "map_focal_point", "audio_cut": "l_cut"}
    if prev_map != cur_map:
        return {"kind": "whip_pan", "duration_frames_60fps": 14,
                "direction": "right", "motion_blur": True, "audio_cut": "j_cut"}
    return {"kind": "hard_cut", "duration_frames_60fps": 0, "audio_cut": "l_cut"}


def _is_serious(text: str) -> bool:
    folded = _fold(text)
    return any(term in folded for term in (
        "chien tranh", "hat nhan", "thuong dan", "khung hoang", "bao dong",
        "war", "nuclear", "civilian", "crisis", "artillery", "bomb",
    ))


def _fact_status(visual: str) -> str | None:
    folded = _fold(visual)
    if any(term in folded for term in ("gia dinh", "kich ban", "hypothetical", "scenario")):
        return "hypothetical"
    if any(term in folded for term in ("lich su", "nam 19", "historical")):
        return "historical"
    return None


def compile_script_text(text: str, *, map_data: dict | None = None,
                        strict_geometry: bool = False) -> dict:
    """Compile script text to a reusable local-map job plan.

    ``map_data`` is optional during editorial planning.  A renderable plan,
    however, requires job-local geometry for every fact-sensitive primitive.
    Set ``strict_geometry`` to fail immediately instead of returning the exact
    missing dependency list.
    """
    globals_, source_shots = parse_script_text(text)
    episode_id = globals_.get("EPISODE_ID", "LOCAL_MAP_JOB")
    ratio = globals_.get("FORMAT", "9:16")
    if ratio not in {"9:16", "16:9"}:
        raise MapCompileError("FORMAT must be 9:16 or 16:9")
    requested_fps = int(globals_.get("FPS", 30))
    if requested_fps not in {24, 30, 60}:
        raise MapCompileError("FPS must be 24, 30, or 60")
    map_data = dict(map_data or {})
    event_data = dict(map_data.get("events") or {})
    compiled = []
    missing: list[dict[str, str]] = []
    expected_start = 0
    previous = None
    serious_job = False
    for index, source in enumerate(source_shots, 1):
        if source["number"] != index:
            raise MapCompileError("SHOT numbers must be contiguous from 01")
        stamps = [match.group(0) for match in TIME_RE.finditer(source.get("timecode", ""))]
        if len(stamps) != 2:
            raise MapCompileError(f"SHOT {index:02d} needs start and end timecodes")
        start, end = _seconds(stamps[0]), _seconds(stamps[1])
        if start != expected_start or end <= start:
            raise MapCompileError(f"SHOT {index:02d} timeline must be contiguous and positive")
        expected_start = end
        visual = source.get("HÌNH ẢNH", source.get("HINH ANH", ""))
        voice = source.get("VOICE", "")
        if not visual or not voice:
            raise MapCompileError(f"SHOT {index:02d} needs VOICE and HÌNH ẢNH")
        scene_type = source.get("SCENE TYPE", globals_.get("SCENE_TYPE", "map_studio_stage"))
        route = "map"
        motion_tokens = _tokens(source.get("MOTION RULE", "hold"))
        primitives = [token for token in motion_tokens if token in SUPPORTED_PRIMITIVES]
        acting = [token for token in motion_tokens if token in NON_MAP_ACTING]
        unknown = [token for token in motion_tokens
                   if token not in SUPPORTED_PRIMITIVES and token not in NON_MAP_ACTING]
        if route == "map" and unknown:
            raise MapCompileError(f"SHOT {index:02d} unsupported map motion: {unknown}")
        fact_status = _fact_status(visual)
        identifier = f"SHOT_{index:02d}"
        for primitive in primitives:
            if primitive not in FACT_SENSITIVE:
                continue
            record = event_data.get(identifier, {}).get(primitive)
            if not record:
                missing.append({
                    "shot": identifier,
                    "primitive": primitive,
                    "dependency": f"map_data.events.{identifier}.{primitive} with sourced coordinates",
                })
            elif not (record.get("fact_status") or fact_status):
                missing.append({
                    "shot": identifier,
                    "primitive": primitive,
                    "dependency": "fact_status historical+hypothesis source or hypothetical",
                })
        explicit_sfx = source.get("SFX", "").strip()
        sound_policy = ("explicit_silence" if explicit_sfx.lower() in {"none", "không", "khong"}
                        else ("scripted" if explicit_sfx else "auto"))
        serious = _is_serious(voice + " " + visual)
        serious_job = serious_job or serious
        shot = {
            "id": identifier,
            "start_sec": start,
            "end_sec": end,
            "duration_sec": end - start,
            "voice": voice,
            "visual": visual,
            "popup": source.get("POPUP", ""),
            "characters": [],
            "source_characters": [item.strip() for item in source.get("CHARACTERS", "").split(",") if item.strip()],
            "scene_type": "map_studio_stage",
            "source_scene_type": scene_type,
            "route": route,
            "camera_rule": source.get("CAMERA RULE", ""),
            "primitives": primitives,
            "acting": acting,
            "fact_status": fact_status,
            "transition_in": None,
            "sound": {"policy": sound_policy, "scripted": explicit_sfx,
                      "auto_transition_sfx_allowed": sound_policy != "explicit_silence"},
            "caption": {"method": "faster_whisper_word_alignment",
                        "status": "pending_spoken_wav", "single_line": True,
                        "word_highlight": True},
            "meme": {"allowed": not serious, "max_duration_sec": 1.5,
                     "minimum_gap_sec": 15, "source_policy": "original_or_cleared_only"},
        }
        shot["transition_in"] = _transition(previous, shot)
        compiled.append(shot)
        previous = shot
    if strict_geometry and missing:
        raise MapCompileError("missing factual map dependencies: " + json.dumps(missing, ensure_ascii=False))
    # A single encoded video cannot switch frame rate between shots.  The map
    # quality contract is a constant 60fps delivery across every local route.
    output_fps = DELIVERY_FPS
    return {
        "schema": "vebay.local-war-map-plan.v1",
        "job_id": episode_id,
        "format": ratio,
        "requested_fps": requested_fps,
        "output_fps": output_fps,
        "map_animation_fps": DELIVERY_FPS,
        "fps_override_reason": fps_override_reason(requested_fps),
        "duration_sec": expected_start,
        "renderer_ownership": {
            "map": "NASA raster + Pillow/numpy compositor",
            "country_boundaries": "Natural Earth vector or job-supplied sourced GeoJSON",
            "characters": "DISABLED",
            "scenes": "NASA map-only compositor (Blender disabled)",
            "finishing": "Motion Canvas/FFmpeg",
        },
        "quality": {
            "raster_policy": "highest available master, episode-local render proxy",
            "boundary_scale": "Natural Earth 10m for regional closeups",
            "oversample": 2,
            "downsample": "Lanczos",
            "route_spline": "Catmull-Rom",
            "motion_sampling_fps": 60,
        },
        "serious_subject": serious_job,
        "meme_policy": "blocked_for_serious_subject" if serious_job else "contextual_max_1_per_15_20s",
        "shots": compiled,
        "missing_dependencies": missing,
        "renderable": not missing,
    }


def compile_script_file(script_path: Path, *, map_data_path: Path | None = None,
                        strict_geometry: bool = False) -> dict:
    map_data = None
    if map_data_path:
        if not map_data_path.is_file():
            raise FileNotFoundError(f"map data sidecar missing: {map_data_path}")
        map_data = json.loads(map_data_path.read_text(encoding="utf-8"))
    return compile_script_text(script_path.read_text(encoding="utf-8"),
                               map_data=map_data, strict_geometry=strict_geometry)
