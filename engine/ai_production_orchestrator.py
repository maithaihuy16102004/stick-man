"""Single frontend production entry point for VEBAY AI map videos."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def _load_env_file() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_env_file()

from .delivery_policy import PREVIEW_FPS
from .director_animation_compiler import (ENGINE_VERSION, compile_director_plan,
                                           finalize_execution)
from .intelligent_director import generate_director_plan, review_render_media
from .gemini_runtime import GeminiRuntime, QUALITY_BUDGETS, normalize_quality_mode
from .faceless_qa import audit_artistic_output, audit_faceless_output
from .production_pipeline import lock_timeline_to_spoken_wav, render
from .research_agent import execute_asset_research
from .universal_script_parser import parse_script
from .vieneu_provider import synthesize_episode, voice_outputs_current


STAGES = (
    "SCRIPT_INPUT", "GEMINI_ANALYSIS", "RESEARCH", "ASSET_CRAWL",
    "ASSET_VERIFICATION", "VOICEOVER", "CREATIVE_DIRECTION", "EDITING_PLAN",
    "ANIMATION_COMPILER", "MAP_RENDERING", "MOTION_GRAPHICS", "SOUND_DESIGN",
    "PREVIEW_RENDER", "AI_REVIEW", "FINAL_EXPORT",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _script_duration(script: str) -> float:
    stamps = [(int(minutes) * 60 + int(seconds))
              for minutes, seconds in re.findall(r"\b(\d{2}):(\d{2})\b", script)]
    if not stamps:
        raise ValueError("script has no MM:SS shot timecodes")
    return float(max(stamps))


class Trace:
    def __init__(self, episode: Path, preview: bool):
        self.episode = episode
        self.path = episode / "ai" / "production_trace.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data: dict[str, Any] = {
            "schema": "vebay.production-trace.v1", "engine_version": ENGINE_VERSION,
            "renderer_entry_point": "engine.ai_production_orchestrator",
            "mode": "PREVIEW" if preview else "PRODUCTION",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "stages": [], "status": "RUNNING",
        }
        self._write()

    def stage(self, name: str, status: str = "RUNNING", **evidence: Any) -> None:
        if name not in STAGES:
            raise ValueError(f"unknown AI production stage: {name}")
        for item in self.data["stages"]:
            if item["status"] == "RUNNING":
                item["status"] = "COMPLETE"
                item["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.data["stages"].append({
            "name": name, "status": status,
            "started_at": datetime.now(timezone.utc).isoformat(), **evidence,
        })
        self._write()
        print(f"AI_STAGE {name} {status}", flush=True)

    def finish(self, output: Path, **evidence: Any) -> None:
        for item in self.data["stages"]:
            if item["status"] == "RUNNING":
                item["status"] = "COMPLETE"
                item["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.data.update({"status": "SUCCESS", "completed_at": datetime.now(timezone.utc).isoformat(),
                          "output": output.relative_to(self.episode).as_posix(),
                          "output_sha256": _sha(output), **evidence})
        self._write()

    def fail(self, error: Exception) -> None:
        for item in self.data["stages"]:
            if item["status"] == "RUNNING":
                item["status"] = "FAILED"
                item["completed_at"] = datetime.now(timezone.utc).isoformat()
                item["error"] = str(error)
        self.data.update({"status": "FAILED", "failed_at": datetime.now(timezone.utc).isoformat(),
                          "error_type": type(error).__name__, "error": str(error)})
        self._write()

    def _write(self) -> None:
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")


def _preview_timeline(timeline: dict[str, Any],
                      required_asset_paths: set[str] | None = None) -> dict[str, Any]:
    """Create one focused 5–6 second motion-design proof.

    Long multi-shot previews hid primitive failures behind quantity. Select the
    beat with the strongest combination of required evidence and map motion,
    then trim it to the acceptance window before any full-length render.
    """
    source_fps = int(timeline["fps"])
    shots = list(timeline["shots"])
    required_asset_paths = {str(path) for path in (required_asset_paths or set())}

    def duration(shot: dict[str, Any]) -> float:
        return (int(shot["end_frame"]) - int(shot["start_frame"])) / source_fps

    def uses_required(shot: dict[str, Any]) -> bool:
        return any(str(item.get("path") or "") in required_asset_paths
                   for item in shot.get("overlays", []))

    map_terms = {"route", "frontline", "beachhead", "sector", "control", "timeline",
                 "marker", "territory", "supply", "highlight"}

    def route_proof_count(shot: dict[str, Any]) -> int:
        routes = timeline.get("scene", {}).get("map_layer", {}).get("routes", [])
        return sum(
            shot["id"] in (item.get("visible_shots") or [])
            and bool(item.get("marker_kind") or item.get("head_marker"))
            for item in routes
        )

    def map_score(shot: dict[str, Any]) -> tuple[int, int]:
        tokens = {token.strip().casefold() for token in
                  str(shot.get("motion_rule", "")).split(",") if token.strip()}
        semantic = sum(any(term in token for term in map_terms) for token in tokens)
        layers = len(shot.get("overlays", []))
        markers = timeline.get("scene", {}).get("map_layer", {}).get("markers", [])
        marker_count = sum(shot["id"] in (item.get("visible_shots") or []) for item in markers)
        return (semantic * 10 + layers + marker_count * 5
                + route_proof_count(shot) * 25), -int(shot["start_frame"])

    eligible = [shot for shot in shots if duration(shot) >= 5.0]
    if not eligible:
        raise ValueError("preview requires at least five seconds of complete shots")
    # If the production contains a moving route entity, preview that grammar
    # before approving the full render. A flag/photo-only preview previously
    # passed while aircraft and ships were invisible in the final video.
    richest = max(eligible, key=lambda shot: (
        route_proof_count(shot) > 0,
        100 if uses_required(shot) else 0,
        *map_score(shot),
    ))
    selected = [richest]
    result = copy.deepcopy(timeline)
    result["width"], result["height"], result["fps"] = 720, 1280, PREVIEW_FPS
    result["shots"] = copy.deepcopy(selected)
    cursor = 0
    for shot in result["shots"]:
        frames = round(min(6.0, duration(shot)) * PREVIEW_FPS)
        shot["start_frame"], shot["end_frame"] = cursor, cursor + frames
        cursor += frames
    result["total_frames"] = cursor
    result["preview_selection"] = {
        "strategy": "single_5_to_6_second_motion_design_proof",
        "shot_ids": [shot["id"] for shot in result["shots"]],
    }
    # Flat regional crops keep the 21600px master so preview review does not
    # report proxy-upscale blur. Globe sampling uses the verified 5400px proxy.
    result["scene"]["map_layer"]["globe_asset"] = "assets/nasa/world.200401.3x5400x2700.jpg"
    result["scene"]["map_layer"]["render_size"] = [720, 1280]
    result["delivery_mode"] = f"AI_PREVIEW_720X1280_{PREVIEW_FPS}FPS"
    return result


def _motion_gate_signature(episode: Path) -> str:
    root = episode.parents[1]
    digest = hashlib.sha256()
    for path in (episode / "ai/director_plan.json",
                 root / "engine/director_animation_compiler.py",
                 root / "engine/nasa_war_map_layer.py",
                 root / "engine/overlay_engine.py",
                 root / "engine/faceless_qa.py"):
        if not path.is_file():
            raise FileNotFoundError(f"motion-test gate dependency missing: {path}")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _validate_script_animation_contract(compiled: dict, timeline: dict) -> None:
    """Fail when an explicit SCRIPT.MD motion has no executable visual event."""
    requirements = {
        "boundary_reveal": ("border_trace", None),
        "flag_reveal": ("flag_territory", None),
        "route_draw": ("route", None),
        "aircraft_follow_path": ("route", "flight_path"),
        "ship_follow_path": ("route", "shipping_flow"),
        # Evidence may be a verified photo popup or a code-native evidence
        # card/pictogram when the authored script explicitly permits either.
        # Both remain visible editorial events; neither may degrade to camera.
        "evidence_popup": (("photo_popup", "data_callout"), None),
    }
    failures: list[str] = []
    events = list(compiled.get("events") or [])
    for shot in timeline.get("shots") or []:
        motions = {item.strip().casefold() for item in
                   str(shot.get("motion_rule", "")).split(",") if item.strip()}
        for motion in sorted(motions & requirements.keys()):
            kind, visualization = requirements[motion]
            kinds = set(kind if isinstance(kind, tuple) else (kind,))
            matches = [event for event in events
                       if event.get("shot_id") == shot["id"]
                       and event.get("kind") in kinds
                       and event.get("status") in {"COMPILED", "RENDERED"}]
            if visualization:
                matches = [event for event in matches
                           if event.get("payload", {}).get("visualization_type") == visualization]
            if motion == "evidence_popup":
                matches = [event for event in matches
                           if event.get("kind") == "photo_popup"
                           or event.get("payload", {}).get("role") == "evidence"]
            if not matches:
                failures.append(f"{shot['id']}:{motion}")
    if failures:
        raise RuntimeError(
            "script animation contract failed; required visuals were not compiled: "
            + ", ".join(failures))


def _validate_sfx_visual_bindings(compiled: dict, timeline: dict) -> None:
    """Reject concrete movement/geography sounds without their visible cause.

    Ambience, music and emotional punctuation may support a beat.  Aircraft,
    ship, route and location sounds are different: viewers must see the exact
    animation that produces them.  This prevents the historically common
    failure where an engine/route cue survived while its geometry was skipped.
    """
    requirements = {
        "aircraft_pass_designed": ("route", "flight_path"),
        "naval_engine_designed": ("route", "shipping_flow"),
        "tank_rumble_designed": ("route", "ground_movement"),
        "route_trace": (("route", "border_trace", "frontline"), None),
        "location_ping": ("marker", None),
    }
    rendered = [event for event in (compiled.get("events") or [])
                if event.get("status") in {"COMPILED", "RENDERED"}]
    failures: list[str] = []
    for shot in timeline.get("shots") or []:
        for cue in shot.get("sfx") or []:
            requirement = requirements.get(str(cue))
            if not requirement:
                continue
            kind, visualization = requirement
            kinds = set(kind if isinstance(kind, tuple) else (kind,))
            matches = [event for event in rendered
                       if event.get("shot_id") == shot["id"]
                       and event.get("kind") in kinds]
            if visualization:
                matches = [event for event in matches
                           if event.get("payload", {}).get("visualization_type") == visualization]
            if not matches:
                failures.append(f"{shot['id']}:{cue}")
    if failures:
        raise RuntimeError(
            "SFX_VISUAL_BINDING_FAILED: concrete sounds have no rendered visual cause: "
            + ", ".join(failures))


def _write_motion_test_gate(episode: Path, output: Path, faceless: dict[str, Any],
                            artistic: dict[str, Any]) -> dict[str, Any]:
    duration = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(output)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())
    deterministic = all(artistic.get("checks", {}).get(name) for name in (
        "global_camera_position_continuity", "single_globe_entry",
        "projection_handoff_has_no_crossfade", "no_internal_or_debug_display_text",
        "geographic_geometry_is_sourced_or_disclosed",
    ))
    passed = (5.0 <= duration <= 6.1 and faceless.get("status") == "PASS" and deterministic)
    record = {
        "schema": "vebay.motion-test-gate.v1",
        "status": "PASS" if passed else "FAIL",
        "engine_signature": _motion_gate_signature(episode),
        "preview": output.relative_to(episode).as_posix(),
        "duration_seconds": duration,
        "checks": {"duration_5_to_6_seconds": 5.0 <= duration <= 6.1,
                   "technical_qa": faceless.get("status") == "PASS",
                   "deterministic_artistic_qa": deterministic},
        "human_artistic_approval_required_for_release": True,
    }
    target = episode / "reports/motion_test_gate.json"
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def _require_motion_test_gate(episode: Path) -> dict[str, Any]:
    path = episode / "reports/motion_test_gate.json"
    if not path.is_file():
        raise RuntimeError("MOTION_TEST_REQUIRED: run a 5–6 second AI preview before full render")
    gate = json.loads(path.read_text(encoding="utf-8"))
    if gate.get("status") != "PASS" or gate.get("engine_signature") != _motion_gate_signature(episode):
        raise RuntimeError("MOTION_TEST_REQUIRED: preview gate failed or engine changed; rerun AI preview")
    return gate


def _contact_sheet(video: Path, target: Path, *, sample_fps: float = 1.0) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", str(video)],
                           capture_output=True, text=True, check=True)
    duration = max(.1, float(probe.stdout.strip()))
    requested = max(1, min(48, math.ceil(duration * max(.25, sample_fps))))
    columns = 6 if requested > 16 else 4
    rows = math.ceil(requested / columns)
    width = 180 if columns == 6 else 270
    height = 320 if columns == 6 else 480
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
               "-vf", f"fps={sample_fps},scale={width}:{height},tile={columns}x{rows}:padding=4:margin=4",
               "-frames:v", "1", str(target)]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        raise RuntimeError(f"contact sheet failed: {completed.stderr[-600:]}")


def _asset_usage(episode: Path, timeline: dict[str, Any], output: Path) -> dict[str, Any]:
    rows = []
    for shot in timeline["shots"]:
        for overlay in shot.get("overlays", []):
            relative = overlay.get("path")
            if not relative:
                continue
            path = (episode / relative).resolve()
            rows.append({
                "shot_id": shot["id"], "overlay_type": overlay.get("type"),
                "asset_id": overlay.get("asset_id"),
                "path": relative, "exists": path.is_file(),
                "sha256": _sha(path) if path.is_file() else None,
                "status": "RENDERED" if path.is_file() else "FAILED",
            })
    report = {"schema": "vebay.asset-usage.v1", "output": output.relative_to(episode).as_posix(),
              "assets": rows, "used_count": sum(row["status"] == "RENDERED" for row in rows)}
    target = episode / "reports" / "asset_usage.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _substitute_unavailable_auxiliary_assets(
        episode: Path, director: dict[str, Any], research: dict[str, Any]) -> list[str]:
    """Keep a new script renderable when an optional web image is unavailable.

    A licensed archive image or flag is useful evidence, but a crawler miss is
    not a valid reason to discard an otherwise sourced map production.  Replace
    only the missing auxiliary graphic with an explicit map-native treatment.
    Geographic datasets, satellite imagery and other factual dependencies are
    never substituted here.
    """
    requests = {item["id"]: item for item in director["plan"].get("asset_requests", [])}
    missing = [item for item in research.get("assets", [])
               if item.get("status") == "MISSING" and item.get("required")]
    changes: list[dict[str, Any]] = []
    blockers: list[str] = []
    for result in missing:
        asset_id = str(result.get("id") or "")
        request = requests.get(asset_id, {})
        kind = str(request.get("kind") or result.get("kind") or "")
        if kind not in {"historical_photo", "documentary_photo", "flag"}:
            blockers.append(asset_id)
            continue
        replacement = "territory_fill" if kind == "flag" else "data_callout"
        replaced = 0
        for beat in director["plan"].get("beats", []):
            for graphic in beat.get("graphics", []):
                if str(graphic.get("asset_id") or "") != asset_id:
                    continue
                before = dict(graphic)
                graphic["kind"] = replacement
                graphic["asset_id"] = None
                graphic["presentation"] = "map_layer"
                graphic["transition_out"] = "none"
                graphic["style"] = "soft_fill" if replacement == "territory_fill" else "fade"
                graphic["role"] = "identity" if replacement == "territory_fill" else "evidence"
                changes.append({"asset_id": asset_id, "beat_id": beat.get("id"),
                                "reason": result.get("reason", "licensed asset unavailable"),
                                "before_kind": before.get("kind"), "after_kind": replacement})
                replaced += 1
        if not replaced:
            blockers.append(asset_id)
            continue
        request["required"] = False
        result["required"] = False
        result["substitution"] = replacement
    report = {
        "schema": "vebay.asset-substitution.v1",
        "policy": "auxiliary-only; no geographic or Gemini fallback",
        "changes": changes,
        "blocking_assets": blockers,
    }
    target = episode / "reports" / "asset_substitutions.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if changes:
        director_path = episode / "ai" / "director_plan.json"
        research_path = episode / "ai" / "research_report.json"
        director_path.write_text(json.dumps(director, ensure_ascii=False, indent=2), encoding="utf-8")
        research_path.write_text(json.dumps(research, ensure_ascii=False, indent=2), encoding="utf-8")
    return blockers


def _validate_required_asset_schedule(episode: Path,
                                      timeline: dict[str, Any]) -> dict[str, Any]:
    """Repair compiler scheduling gaps, then fail only if no renderer target exists."""
    report_path = episode / "ai" / "research_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    serialized = json.dumps(timeline, ensure_ascii=False)
    missing = [item for item in report.get("assets", [])
               if item.get("status") == "READY" and item.get("required") and
               str(item.get("path") or "") not in serialized]
    if not missing:
        return timeline

    director = json.loads((episode / "ai" / "director_plan.json").read_text(encoding="utf-8"))
    requests = {item["id"]: item for item in director["plan"].get("asset_requests", [])}
    config_path = episode / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    overlays = config.setdefault("overlays", {})
    repairs: list[dict[str, Any]] = []
    unresolved: list[str] = []

    for asset in missing:
        asset_id = str(asset["id"])
        request = requests.get(asset_id, {})
        reference = next(
            ((beat, graphic) for beat in director["plan"].get("beats", [])
             for graphic in beat.get("graphics", [])
             if str(graphic.get("asset_id") or "") == asset_id), None)
        if not reference:
            unresolved.append(asset_id)
            continue
        beat, graphic = reference
        at = float(beat.get("start", graphic.get("at", 0)))
        shot = next((item for item in timeline["shots"]
                     if item["start_frame"] / timeline["fps"] <= at <
                     item["end_frame"] / timeline["fps"]), None)
        kind = str(request.get("kind") or asset.get("kind") or "")
        if not shot or kind not in {"historical_photo", "documentary_photo", "flag"}:
            unresolved.append(asset_id)
            continue
        span = max(.001, (shot["end_frame"] - shot["start_frame"]) / timeline["fps"])
        delay = max(.04, min(.78, (float(graphic.get("at", at)) -
                                   shot["start_frame"] / timeline["fps"]) / span))
        row: dict[str, Any]
        if kind == "flag":
            row = {"type": "flag_badge", "path": asset["path"], "asset_id": asset_id,
                   "label": str(graphic.get("label") or graphic.get("target") or "").upper(),
                   "x": .5, "y": .12, "width": .23, "delay": delay,
                   "end": min(.98, delay + .46), "reveal": .18, "easing": "back"}
        else:
            row = {"type": "reference_photo", "path": asset["path"],
                   "asset_id": asset_id,
                   "caption": str(graphic.get("title") or graphic.get("target") or ""),
                   "credit": asset.get("creator") or asset.get("license") or "",
                   "draw_credit": False, "presentation": "side_card",
                   "fit_mode": "cover", "reveal_style": "slide",
                   "motion_model": "documentary_parallax", "x": .66, "y": .43,
                   "width": .64, "height": .29, "delay": delay,
                   "end": min(.98, delay + .52), "reveal": .24,
                   "easing": "smoothstep", "mask": "none", "stagger": 0.0}
        shot_overlays = overlays.setdefault(shot["id"], [])
        if not any(str(item.get("asset_id") or "") == asset_id for item in shot_overlays):
            shot_overlays.append(row)
        repairs.append({"asset_id": asset_id, "shot_id": shot["id"], "kind": kind})

    if repairs:
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        timeline = parse_script(episode)
        serialized = json.dumps(timeline, ensure_ascii=False)
    unresolved.extend(str(item["id"]) for item in missing
                      if str(item.get("path") or "") not in serialized)
    unresolved = sorted(set(unresolved))
    repair_report = episode / "reports" / "asset_schedule_repairs.json"
    repair_report.parent.mkdir(parents=True, exist_ok=True)
    repair_report.write_text(json.dumps({"schema": "vebay.asset-schedule-repair.v1",
                                         "repairs": repairs, "unresolved": unresolved},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
    if unresolved:
        raise RuntimeError("required researched assets have no compatible renderer target: " +
                           ", ".join(unresolved))
    return timeline


def _apply_structured_repairs(episode: Path, review: dict[str, Any]) -> dict[str, Any]:
    """Apply one bounded renderer-aware repair pass from Vision evidence.

    Gemini never edits source code or invents a new layout primitive here. It
    selects an issue category; local code maps that category to allow-listed,
    auditable parameter changes.
    """
    config_path = episode / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    issues = list(review["review"].get("issues", []))
    categories = {str(item.get("category")) for item in issues
                  if item.get("severity") in {"high", "medium"}}
    high_categories = {str(item.get("category")) for item in issues
                       if item.get("severity") == "high"}
    changes: list[dict[str, Any]] = []
    if categories & {"repeated_composition", "repetitive_transition"}:
        timeline_path = episode / "episode_timeline.json"
        timeline = json.loads(timeline_path.read_text(encoding="utf-8")) if timeline_path.is_file() else {}
        fps = float(timeline.get("fps", 30))
        map_shots = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("shots", {})
        for issue in issues:
            if issue.get("category") not in {"repeated_composition", "repetitive_transition"}:
                continue
            # Review spans frequently cross a shot boundary. The repeated
            # composition begins in the later shot, so repair the final frame
            # of the cited span instead of accidentally changing the prior shot.
            timestamp = max(float(issue.get("timestamp_start", 0)),
                            float(issue.get("timestamp_end", 0)) - .01)
            shot = next((item for item in timeline.get("shots", [])
                         if item["start_frame"] / fps <= timestamp < item["end_frame"] / fps), None)
            shot_config = map_shots.get(shot["id"]) if shot else None
            if not shot_config:
                continue
            start = dict(shot_config.get("framing_start") or {})
            end = dict(shot_config.get("framing_end") or start)
            if not start or not end:
                continue
            before = dict(end)
            width = float(start["lon_max"]) - float(start["lon_min"])
            height = float(start["lat_max"]) - float(start["lat_min"])
            center_lon = (float(end["lon_min"]) + float(end["lon_max"])) / 2 + width * .22
            center_lat = (float(end["lat_min"]) + float(end["lat_max"])) / 2 - height * .08
            shot_config["framing_end"] = {
                "lon_min": center_lon - width * .43, "lon_max": center_lon + width * .43,
                "lat_min": center_lat - height * .43, "lat_max": center_lat + height * .43,
            }
            changes.append({"shot_id": shot["id"],
                            "reason": [issue.get("category")],
                            "before": before, "after": shot_config["framing_end"]})
    if "unmotivated_empty_hold" in categories:
        ordered_shots = list((config.get("overlays") or {}).items())
        for shot_id, overlays in ordered_shots[-1:]:
            for index, overlay in enumerate(overlays):
                if overlay.get("type") not in {"reference_photo", "kinetic_headline", "data_callout"}:
                    continue
                before = {"end": overlay.get("end"),
                          "transition_out": overlay.get("transition_out")}
                overlay["end"] = 1.0
                overlay["transition_out"] = "hold"
                after = {"end": overlay.get("end"),
                         "transition_out": overlay.get("transition_out")}
                if before != after:
                    changes.append({"shot_id": shot_id, "overlay_index": index,
                                    "reason": ["unmotivated_empty_hold"],
                                    "before": before, "after": after})
    if "static_map" in categories:
        timeline_path = episode / "episode_timeline.json"
        timeline = json.loads(timeline_path.read_text(encoding="utf-8")) if timeline_path.is_file() else {}
        fps = float(timeline.get("fps", 30))
        map_shots = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("shots", {})
        for issue in issues:
            if issue.get("category") != "static_map" or issue.get("severity") not in {"high", "medium"}:
                continue
            timestamp = (float(issue.get("timestamp_start", 0)) +
                         float(issue.get("timestamp_end", 0))) / 2
            shot = next((item for item in timeline.get("shots", [])
                         if item["start_frame"] / fps <= timestamp < item["end_frame"] / fps), None)
            if not shot or shot["id"] not in map_shots:
                continue
            shot_config = map_shots[shot["id"]]
            start = dict(shot_config.get("framing_start") or {})
            end = dict(shot_config.get("framing_end") or start)
            if not start or not end:
                continue
            before = dict(end)
            lon_mid = (end["lon_min"] + end["lon_max"]) / 2
            lat_mid = (end["lat_min"] + end["lat_max"]) / 2
            lon_half = (end["lon_max"] - end["lon_min"]) * .43
            lat_half = (end["lat_max"] - end["lat_min"]) * .43
            drift = (start["lon_max"] - start["lon_min"]) * .06
            shot_config["framing_end"] = {"lon_min": lon_mid - lon_half + drift,
                                          "lon_max": lon_mid + lon_half + drift,
                                          "lat_min": lat_mid - lat_half,
                                          "lat_max": lat_mid + lat_half}
            changes.append({"shot_id": shot["id"], "reason": ["static_map"],
                            "before": before, "after": shot_config["framing_end"]})
    if "text_contrast" in categories:
        for shot_id, overlays in (config.get("overlays") or {}).items():
            for index, overlay in enumerate(overlays):
                if overlay.get("type") not in {"data_callout", "kinetic_popup"}:
                    continue
                before = {"contrast_boost": overlay.get("contrast_boost"),
                          "top": overlay.get("top")}
                overlay["contrast_boost"] = True
                overlay["top"] = max(.12, min(.22, float(overlay.get("top", .18))))
                after = {"contrast_boost": overlay.get("contrast_boost"), "top": overlay.get("top")}
                if before != after:
                    changes.append({"shot_id": shot_id, "overlay_index": index,
                                    "reason": ["text_contrast"], "before": before, "after": after})
    if "bad_timing" in categories:
        measurements = (config.setdefault("scene", {}).setdefault("map_layer", {})
                        .get("measurements") or [])
        for index, measurement in enumerate(measurements):
            before = {"reveal_start": measurement.get("reveal_start"),
                      "reveal_end": measurement.get("reveal_end")}
            measurement["reveal_start"] = min(.30, float(measurement.get("reveal_start", .30)))
            measurement["reveal_end"] = min(.72, max(.58, float(measurement.get("reveal_end", .72))))
            after = {"reveal_start": measurement.get("reveal_start"),
                     "reveal_end": measurement.get("reveal_end")}
            if before != after:
                changes.append({"measurement_index": index, "reason": ["bad_timing"],
                                "before": before, "after": after})
        for shot_id, overlays in (config.get("overlays") or {}).items():
            for index, overlay in enumerate(overlays):
                if overlay.get("type") != "reference_photo":
                    continue
                before = {key: overlay.get(key) for key in
                          ("presentation", "x", "y", "width", "height", "reveal")}
                overlay.update({"presentation": "side_card", "fit_mode": "cover",
                                "mask": "none", "reveal_style": "slide",
                                "motion_model": "documentary_parallax",
                                "x": .66, "y": .43, "width": .64, "height": .29,
                                "reveal": max(.30, float(overlay.get("reveal", .24)))})
                after = {key: overlay.get(key) for key in before}
                if before != after:
                    changes.append({"shot_id": shot_id, "overlay_index": index,
                                    "reason": ["bad_timing"], "before": before, "after": after})
    if categories & {"poor_crop", "irrelevant_popup"}:
        for shot_id, overlays in (config.get("overlays") or {}).items():
            for index, overlay in enumerate(overlays):
                if overlay.get("type") != "reference_photo":
                    continue
                before = {key: overlay.get(key) for key in
                          ("presentation", "x", "y", "width", "height")}
                if "irrelevant_popup" in high_categories:
                    overlay.update({"presentation": "side_card", "fit_mode": "cover",
                                    "mask": "none", "reveal_style": "slide",
                                    "motion_model": "documentary_parallax",
                                    "x": .66, "y": .43, "width": .64, "height": .29,
                                    "repair_shadow_boost": True})
                if "irrelevant_popup" in categories:
                    if overlay.get("presentation") == "split_screen_top":
                        overlay.update({"presentation": "side_card", "fit_mode": "cover",
                                        "mask": "none", "reveal_style": "slide",
                                        "motion_model": "documentary_parallax",
                                        "x": .66, "y": .43, "width": .64, "height": .29})
                    else:
                        overlay.update({"presentation": "split_screen_top", "fit_mode": "cover",
                                        "x": .5, "y": .20, "width": 1.0, "height": .36})
                elif overlay.get("presentation") == "editorial_strip":
                    overlay.update({"x": .5, "y": .61,
                                    "width": min(.86, float(overlay.get("width", .86))),
                                    "height": min(.28, float(overlay.get("height", .28)))})
                else:
                    overlay["x"] = max(.28, min(.72, float(overlay.get("x", .5))))
                    overlay["y"] = max(.30, min(.58, float(overlay.get("y", .43))))
                    overlay["width"] = min(.64, float(overlay.get("width", .64)))
                overlay["repair_shadow_boost"] = True
                after = {key: overlay.get(key) for key in before}
                if before != after:
                    changes.append({"shot_id": shot_id, "overlay_index": index,
                                    "reason": sorted(categories & {"poor_crop", "irrelevant_popup"}),
                                    "before": before, "after": after})
    if categories & {"weak_typography", "layer_coordination", "weak_visual_explanation",
                     "slideshow_composition", "repeated_composition"}:
        for shot_id, overlays in (config.get("overlays") or {}).items():
            for index, overlay in enumerate(overlays):
                before = {key: overlay.get(key) for key in
                          ("presentation", "font_ratio", "top", "reveal", "mask",
                           "motion_model")}
                if overlay.get("type") == "kinetic_headline":
                    overlay.update({"font_ratio": .068, "top": .135,
                                    "reveal": max(.22, float(overlay.get("reveal", .18)))})
                elif overlay.get("type") == "reference_photo" and categories & {
                        "layer_coordination", "weak_visual_explanation", "slideshow_composition"}:
                    overlay.update({"presentation": "side_card", "fit_mode": "cover",
                                    "mask": "none", "reveal_style": "slide",
                                    "motion_model": "documentary_parallax",
                                    "x": .66, "y": .43, "width": .64, "height": .29,
                                    "reveal": max(.28, float(overlay.get("reveal", .24)))})
                elif overlay.get("type") in {"kinetic_popup", "data_callout"}:
                    overlay["top"] = max(.12, min(.20, float(overlay.get("top", .17))))
                after = {key: overlay.get(key) for key in before}
                if before != after:
                    changes.append({"shot_id": shot_id, "overlay_index": index,
                                    "reason": sorted(categories & {
                                        "weak_typography", "layer_coordination",
                                        "weak_visual_explanation", "slideshow_composition",
                                        "repeated_composition"}),
                                    "before": before, "after": after})
    record = {"schema": "vebay.structured-repair.v1", "source": "gemini_vision",
              "allowed_categories": sorted(categories), "changes": changes,
              "applied": bool(changes), "created_at": datetime.now(timezone.utc).isoformat(),
              "review_before": review["review"]}
    target = episode / "ai" / "repair_plan.json"
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    if changes:
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def run(episode: Path, *, preview: bool, quality_mode: str = "BALANCED") -> Path:
    if not preview:
        try:
            _require_motion_test_gate(episode)
        except RuntimeError as exc:
            if not str(exc).startswith("MOTION_TEST_REQUIRED:"):
                raise
            print("AI_STAGE MOTION_TEST RUNNING", flush=True)
            run(episode, preview=True, quality_mode=quality_mode)
            _require_motion_test_gate(episode)
    trace = Trace(episode, preview)
    try:
        return _run(episode, preview=preview, trace=trace, quality_mode=quality_mode)
    except Exception as exc:
        trace.fail(exc)
        raise


def _run(episode: Path, *, preview: bool, trace: Trace, quality_mode: str) -> Path:
    trace.stage("SCRIPT_INPUT", script_sha256=_sha(episode / "script.md"))
    script = (episode / "script.md").read_text(encoding="utf-8")
    duration = _script_duration(script)

    mode = normalize_quality_mode(quality_mode)
    runtime = GeminiRuntime(episode.parents[1])
    capability_audit = runtime.audit(episode, mode)
    budget = QUALITY_BUDGETS[mode]
    director_model = capability_audit["routing"]["reasoning"]
    director_models = capability_audit["routing_candidates"]["reasoning"]
    tool_model = capability_audit["routing"]["fast"]
    tool_models = capability_audit["routing_candidates"]["fast"]
    review_model = capability_audit["routing"]["multimodal"]
    review_models = capability_audit["routing_candidates"]["multimodal"]
    trace.stage("OPENROUTER_ANALYSIS", quality_mode=mode, routing=capability_audit["routing"],
                request_budget=budget.max_gemini_requests)
    director_cache_hit = (episode / "ai" / "director_plan.json").is_file()
    director = generate_director_plan(episode, script, duration, force=False,
                                      model=director_model,
                                      model_candidates=director_models,
                                      tool_model=tool_model,
                                      tool_model_candidates=tool_models,
                                      candidate_count=budget.director_candidates)
    trace.data["gemini"] = {"model": director["model"], "fallback_used": director["fallback_used"],
                            "usage": director["usage"], "cache_hit": director_cache_hit}
    authored = parse_script(episode)

    trace.stage("RESEARCH", questions=len(director["plan"]["research_questions"]))
    trace.stage("ASSET_CRAWL", requests=len(director["plan"]["asset_requests"]))
    research = execute_asset_research(episode)
    ready = sum(item.get("status") == "READY" for item in research["assets"])
    missing = [item["id"] for item in research["assets"]
               if item.get("status") == "MISSING" and item.get("required")]
    blocking_missing = _substitute_unavailable_auxiliary_assets(
        episode, director, research
    ) if missing else []
    trace.stage("ASSET_VERIFICATION", ready_assets=ready, missing_required=missing,
                substituted_required=sorted(set(missing) - set(blocking_missing)),
                blocking_required=blocking_missing,
                playwright_status=research["playwright_discovery"].get("status"))
    if blocking_missing:
        raise RuntimeError(
            "required factual assets missing (no safe visual substitution): "
            + ", ".join(blocking_missing)
        )

    trace.stage("CREATIVE_DIRECTION", beats=len(director["plan"]["beats"]))
    trace.stage("EDITING_PLAN", typography=director["plan"]["typography"])
    trace.stage("ANIMATION_COMPILER")
    compiled = compile_director_plan(episode, authored)
    compiled_count = compiled["counts"]["COMPILED"]
    if not compiled_count:
        raise RuntimeError("Gemini plan produced zero executable animation events")

    timeline = parse_script(episode)
    _validate_script_animation_contract(compiled, timeline)
    _validate_sfx_visual_bindings(compiled, timeline)
    trace.stage("VOICEOVER")
    if not voice_outputs_current(episode, timeline):
        synthesize_episode(episode)
    timeline = lock_timeline_to_spoken_wav(episode, timeline)
    timeline = _validate_required_asset_schedule(episode, timeline)
    if preview:
        required_paths = {str(item.get("path")) for item in research.get("assets", [])
                          if item.get("status") == "READY" and item.get("required") and item.get("path")}
        timeline = _preview_timeline(timeline, required_paths)
        (episode / "production_manifest.json").write_text(
            json.dumps({"mode": "SMOKE_TEST"}, indent=2), encoding="utf-8")
    trace.stage("SOUND_DESIGN", sfx_events=sum(len(shot["sfx"]) for shot in timeline["shots"]),
                bgm=timeline.get("audio", {}).get("bgm"), bgm_license="ORIGINAL")
    map_source = timeline.get("scene", {}).get("map_layer", {}).get("provenance", "")
    trace.stage("MAP_RENDERING", renderer="CINEMATIC_EARTH_CESIUM_V1",
                base_provenance=map_source)
    trace.stage("MOTION_GRAPHICS", compiled_events=compiled_count)
    trace.stage("PREVIEW_RENDER" if preview else "FINAL_EXPORT",
                resolution=[timeline["width"], timeline["height"]], fps=timeline["fps"])
    (episode / "episode_timeline.json").write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    if not preview:
        _require_motion_test_gate(episode)
    output = render(episode, timeline)
    execution = finalize_execution(episode, output)
    usage = _asset_usage(episode, timeline, output)

    trace.stage("AI_REVIEW")
    contact = episode / "reports" / "ai_review_contact_sheet.jpg"
    _contact_sheet(output, contact, sample_fps=budget.review_fps)
    review = review_render_media(episode, output, contact, model=review_model,
                                 model_candidates=review_models,
                                 review_fps=budget.review_fps)
    repair_history: list[dict[str, Any]] = []
    for repair_pass in range(1, budget.repair_passes + 1) if preview else ():
        repair = _apply_structured_repairs(episode, review)
        repair["pass"] = repair_pass
        repair_history.append(repair)
        if not repair["applied"]:
            break
        trace.stage("EDITING_PLAN", repair_pass=repair_pass,
                    repair_changes=len(repair["changes"]))
        repaired_timeline = parse_script(episode)
        repaired_timeline = lock_timeline_to_spoken_wav(episode, repaired_timeline)
        repaired_required_paths = {
            str(item.get("path")) for item in research.get("assets", [])
            if item.get("status") == "READY" and item.get("required") and item.get("path")
        }
        repaired_timeline = _preview_timeline(repaired_timeline, repaired_required_paths)
        repaired_timeline = _validate_required_asset_schedule(episode, repaired_timeline)
        (episode / "episode_timeline.json").write_text(
            json.dumps(repaired_timeline, ensure_ascii=False, indent=2), encoding="utf-8")
        trace.stage("PREVIEW_RENDER", repair_pass=repair_pass,
                    resolution=[repaired_timeline["width"], repaired_timeline["height"]],
                    fps=repaired_timeline["fps"])
        output = render(episode, repaired_timeline)
        execution = finalize_execution(episode, output)
        usage = _asset_usage(episode, repaired_timeline, output)
        trace.stage("AI_REVIEW", repair_pass=repair_pass)
        _contact_sheet(output, contact, sample_fps=budget.review_fps)
        review = review_render_media(episode, output, contact, model=review_model,
                                     model_candidates=review_models,
                                     review_fps=budget.review_fps)
    history_path = episode / "ai" / "repair_history.json"
    history_path.write_text(json.dumps({"schema": "vebay.repair-history.v1",
                                        "passes": repair_history},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
    repair_applied = any(item.get("applied") for item in repair_history)
    final_timeline = json.loads((episode / "episode_timeline.json").read_text(encoding="utf-8"))
    faceless_qa = audit_faceless_output(episode, output, final_timeline)
    if faceless_qa["status"] != "PASS":
        failed = [name for name, passed in faceless_qa["checks"].items() if not passed]
        raise RuntimeError("faceless output QA failed: " + ", ".join(failed))
    artistic_qa = audit_artistic_output(episode, director, final_timeline, review)
    if preview:
        motion_gate = _write_motion_test_gate(episode, output, faceless_qa, artistic_qa)
        trace.stage("FINAL_EXPORT", gemini_artistic_advisory=review["review"]["verdict"],
                    artistic_review_status=artistic_qa["status"],
                    motion_test_gate=motion_gate["status"],
                    human_artistic_approval_required=True,
                    repair_pass_applied=repair_applied,
                    repair_passes=sum(item.get("applied", False) for item in repair_history))
    manifest = {
        "schema": "vebay.ai-production-manifest.v1",
        "engine_version": ENGINE_VERSION,
        "quality_mode": mode,
        "gemini_routing": capability_audit["routing"],
        "gemini_budget": capability_audit["budget"],
        "renderer_entry_point": "engine.ai_production_orchestrator",
        "geographic_renderer": "CINEMATIC_EARTH_CESIUM_V1",
        "legacy_fallback_used": False,
        "gemini_model": director["model"], "gemini_call_status": "COMPLETE",
        "fallback_used": director["fallback_used"],
        "editing_plan_sha256": _sha(episode / "ai" / "director_plan.json"),
        "asset_manifest_sha256": _sha(episode / "ai" / "research_report.json"),
        "animation_report_sha256": _sha(episode / "reports" / "animation_execution.json"),
        "asset_usage_sha256": _sha(episode / "reports" / "asset_usage.json"),
        "timeline_sha256": _sha(episode / "episode_timeline.json"),
        "animation_events_planned": len(execution["events"]),
        "animation_events_rendered": execution["counts"]["RENDERED"],
        "assets_used": usage["used_count"],
        "technical_pass": True,
        "faceless_qa_sha256": _sha(episode / "reports" / "faceless_qa.json"),
        "artistic_qa_sha256": _sha(episode / "reports" / "artistic_qa.json"),
        "gemini_artistic_advisory": review["review"]["verdict"],
        "artistic_review_status": artistic_qa["status"],
        "human_artistic_approval_required": True,
        "repair_pass_applied": repair_applied,
        "repair_passes": sum(item.get("applied", False) for item in repair_history),
        "output": output.relative_to(episode).as_posix(), "output_sha256": _sha(output),
    }
    manifest_path = episode / "reports" / "ai_production_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    trace.finish(output, animation_events_rendered=execution["counts"]["RENDERED"],
                 assets_used=usage["used_count"], technical_pass=True,
                 gemini_artistic_advisory=review["review"]["verdict"],
                 artistic_review_status=artistic_qa["status"],
                 production_manifest_sha256=_sha(manifest_path))
    print(f"AI_PRODUCTION_COMPLETE {output}", flush=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--quality-mode", default="BALANCED",
                        choices=["FAST", "BALANCED", "MAX_QUALITY"])
    args = parser.parse_args()
    run(args.episode.resolve(), preview=args.preview, quality_mode=args.quality_mode)


if __name__ == "__main__":
    main()
