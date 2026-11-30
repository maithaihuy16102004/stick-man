"""Single frontend production entry point for VEBAY AI map videos."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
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
from .vieneu_provider import synthesize_episode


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
    """Create a representative preview from complete, rebased shots.

    A prefix-only preview hid later researched evidence and repeatedly showed
    the same map grammar. Select required evidence plus the richest map beat,
    then add the hook only when the result remains within the preview budget.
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

    def map_score(shot: dict[str, Any]) -> tuple[int, int]:
        tokens = {token.strip().casefold() for token in
                  str(shot.get("motion_rule", "")).split(",") if token.strip()}
        semantic = sum(any(term in token for term in map_terms) for token in tokens)
        layers = len(shot.get("overlays", []))
        markers = timeline.get("scene", {}).get("map_layer", {}).get("markers", [])
        marker_count = sum(shot["id"] in (item.get("visible_shots") or []) for item in markers)
        return semantic * 10 + layers + marker_count * 5, -int(shot["start_frame"])

    selected_by_id = {shot["id"]: shot for shot in shots if uses_required(shot)}
    map_candidates = [shot for shot in shots if not uses_required(shot)]
    if map_candidates:
        richest = max(map_candidates, key=map_score)
        selected_by_id[richest["id"]] = richest
    if not selected_by_id:
        selected_by_id[shots[0]["id"]] = shots[0]
    selected = sorted(selected_by_id.values(), key=lambda item: int(item["start_frame"]))
    current_seconds = sum(duration(shot) for shot in selected)
    if shots[0]["id"] not in selected_by_id and current_seconds + duration(shots[0]) <= 18:
        selected = sorted([shots[0], *selected], key=lambda item: int(item["start_frame"]))
    if sum(duration(shot) for shot in selected) < 5:
        raise ValueError("preview requires at least five seconds of complete shots")
    result = copy.deepcopy(timeline)
    result["width"], result["height"], result["fps"] = 540, 960, PREVIEW_FPS
    result["shots"] = copy.deepcopy(selected)
    cursor = 0
    for shot in result["shots"]:
        frames = max(1, round((shot["end_frame"] - shot["start_frame"]) /
                              source_fps * PREVIEW_FPS))
        shot["start_frame"], shot["end_frame"] = cursor, cursor + frames
        cursor += frames
    result["total_frames"] = cursor
    result["preview_selection"] = {
        "strategy": "required_evidence_plus_richest_map_beat",
        "shot_ids": [shot["id"] for shot in result["shots"]],
    }
    # Flat regional crops keep the 21600px master so preview review does not
    # report proxy-upscale blur. Globe sampling uses the verified 5400px proxy.
    result["scene"]["map_layer"]["globe_asset"] = "assets/nasa/world.200401.3x5400x2700.jpg"
    result["scene"]["map_layer"]["render_size"] = [540, 960]
    result["delivery_mode"] = f"AI_PREVIEW_540X960_{PREVIEW_FPS}FPS"
    return result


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


def _validate_required_asset_schedule(episode: Path, timeline: dict[str, Any]) -> None:
    """Fail before rendering when researched required media is not on the timeline."""
    report_path = episode / "ai" / "research_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    serialized = json.dumps(timeline, ensure_ascii=False)
    missing = [item["id"] for item in report.get("assets", [])
               if item.get("status") == "READY" and item.get("required") and
               str(item.get("path") or "") not in serialized]
    if missing:
        raise RuntimeError("required researched assets were not scheduled for rendering: " + ", ".join(missing))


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
    trace.stage("GEMINI_ANALYSIS", quality_mode=mode, routing=capability_audit["routing"],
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
    trace.stage("ASSET_VERIFICATION", ready_assets=ready, missing_required=missing,
                playwright_status=research["playwright_discovery"].get("status"))
    if missing:
        raise RuntimeError(f"required researched assets missing: {', '.join(missing)}")

    trace.stage("CREATIVE_DIRECTION", beats=len(director["plan"]["beats"]))
    trace.stage("EDITING_PLAN", typography=director["plan"]["typography"])
    trace.stage("ANIMATION_COMPILER")
    compiled = compile_director_plan(episode, authored)
    compiled_count = compiled["counts"]["COMPILED"]
    if not compiled_count:
        raise RuntimeError("Gemini plan produced zero executable animation events")

    timeline = parse_script(episode)
    trace.stage("VOICEOVER")
    missing_voice = any(not (episode / "audio" / f"{shot['id']}.wav").is_file()
                        for shot in timeline["shots"])
    if missing_voice:
        synthesize_episode(episode)
    timeline = lock_timeline_to_spoken_wav(episode, timeline)
    _validate_required_asset_schedule(episode, timeline)
    if preview:
        required_paths = {str(item.get("path")) for item in research.get("assets", [])
                          if item.get("status") == "READY" and item.get("required") and item.get("path")}
        timeline = _preview_timeline(timeline, required_paths)
        (episode / "production_manifest.json").write_text(
            json.dumps({"mode": "SMOKE_TEST"}, indent=2), encoding="utf-8")
    trace.stage("SOUND_DESIGN", sfx_events=sum(len(shot["sfx"]) for shot in timeline["shots"]),
                bgm=timeline.get("audio", {}).get("bgm"), bgm_license="ORIGINAL")
    map_source = timeline.get("scene", {}).get("map_layer", {}).get("provenance", "")
    trace.stage("MAP_RENDERING", renderer="SOURCED_SATELLITE_RASTER",
                base_provenance=map_source)
    trace.stage("MOTION_GRAPHICS", compiled_events=compiled_count)
    trace.stage("PREVIEW_RENDER" if preview else "FINAL_EXPORT",
                resolution=[timeline["width"], timeline["height"]], fps=timeline["fps"])
    (episode / "episode_timeline.json").write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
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
        _validate_required_asset_schedule(episode, repaired_timeline)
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
        trace.stage("FINAL_EXPORT", gemini_artistic_advisory=review["review"]["verdict"],
                    artistic_review_status=artistic_qa["status"],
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
