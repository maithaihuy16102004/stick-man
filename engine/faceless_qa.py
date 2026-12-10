"""Measured pre-export QA for faceless discovery videos."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from ai_clip_studio.frame_qa import analyze_frames, compute_frame_stats, decode_frames, probe_specs
from engine.editorial_policy import POLICY


def _loudness(path: Path) -> dict[str, float]:
    null = "NUL" if __import__("os").name == "nt" else "/dev/null"
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                             "-filter_complex", "ebur128=peak=true", "-f", "null", null],
                            capture_output=True, text=True, check=True)
    summary = result.stderr[result.stderr.rfind("Summary:"):]
    integrated = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", summary)
    if not integrated or not peak:
        raise RuntimeError("unable to parse EBU R128 loudness summary")
    return {"integrated_lufs": float(integrated.group(1)),
            "true_peak_dbtp": float(peak.group(1))}


def audit_faceless_output(episode: Path, video: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    specs = probe_specs(str(video))
    fps = float(timeline["fps"])
    frames = decode_frames(str(video), width=180, height=320)
    report = analyze_frames(frames, fps)
    stats = compute_frame_stats(frames)
    # A dark space/ocean shot is not a missing frame. Require both very low
    # average luminance and an almost-black highlight percentile before calling
    # the frame empty. This still catches encoder gaps while allowing cinematic
    # globe reveals with visible Earth, labels or stars.
    empty_black_frames = [int(index) for index in range(stats.n_frames)
                          if float(stats.mean[index]) < .04
                          and float(stats.p98[index]) < .08]
    expected_frames = int(timeline["total_frames"])
    measured_frames = int(specs.get("nb_frames") or report.n_frames)
    long_freezes = [[start, end] for start, end in report.frozen_spans
                    if (end - start + 1) / fps > POLICY.max_principal_picture_inactivity]
    meters = _loudness(video)
    checks = {
        "sync_zero_frame_error": measured_frames == expected_frames,
        "no_black_frames": not empty_black_frames,
        "no_dead_visual_over_2_5s": not long_freezes,
        "constant_frame_rate": specs.get("r_frame_rate") == f"{int(fps)}/1",
        "portrait_or_landscape_delivery": (specs.get("width"), specs.get("height")) in
                                          {(540, 960), (720, 1280),
                                           (1080, 1920), (1920, 1080)},
        "loudness_short_form": POLICY.target_lufs_min <= meters["integrated_lufs"] <= POLICY.target_lufs_max,
        "true_peak_safe": meters["true_peak_dbtp"] <= POLICY.true_peak_max_dbtp,
    }
    record = {
        "schema": "vebay.faceless-qa.v1",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "evidence": {
            "specs": specs, "expected_frames": expected_frames,
            "measured_frames": measured_frames,
            "black_frames": empty_black_frames,
            "dark_but_visible_frames": report.black_frames,
            "long_freezes": long_freezes, "motion_mean_diff": report.motion_mean_diff,
            "held_fraction": report.held_fraction, "loudness": meters,
        },
    }
    target = Path(episode) / "reports" / "faceless_qa.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def audit_artistic_output(episode: Path, director: dict[str, Any],
                          timeline: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    """Audit editorial structure separately from technical media validity."""
    beats = director.get("plan", {}).get("beats", [])
    compositions = {str(beat.get("composition")) for beat in beats}
    camera_actions = [str(event.get("action")) for beat in beats
                      for event in beat.get("camera", [])]
    camera_rules = [str(shot.get("camera_rule", "")).casefold()
                    for shot in timeline.get("shots", [])]
    camera_locked = bool(camera_rules) and all(
        rule in {"overhead_locked", "top_down_locked", "locked", "static_locked"}
        for rule in camera_rules
    )
    graphic_kinds = {str(graphic.get("kind")) for beat in beats
                     for graphic in beat.get("graphics", [])}
    overlays = [overlay for shot in timeline.get("shots", [])
                for overlay in shot.get("overlays", [])]
    photos = [item for item in overlays if item.get("type") == "reference_photo"]
    integrated = {"side_card", "split_screen_top", "marker_expansion", "full_bleed_cutaway"}
    geo_kinds = {"route", "frontline", "control_zone", "territory_spread"}
    requested_geo = [graphic for beat in beats for graphic in beat.get("graphics", [])
                     if graphic.get("kind") in geo_kinds]
    manifest_path = Path(episode) / "ai" / "visualization_manifest.json"
    visualization = (json.loads(manifest_path.read_text(encoding="utf-8"))
                     if manifest_path.is_file() else {"events": []})
    visual_events = list(visualization.get("events") or [])
    sourced_events = [item for item in visual_events
                      if item.get("fact_status") in {"historical", "verified"}]
    disclosed_schematic = [item for item in visual_events
                           if item.get("fact_status") in {"illustrative", "hypothetical"}
                           and item.get("disclosure_label")]
    map_layer = timeline.get("scene", {}).get("map_layer", {})
    shot_configs = map_layer.get("shots", {})
    ordered_configs = [shot_configs.get(shot.get("id"), {}) for shot in timeline.get("shots", [])]
    globe_count = sum(str(item.get("projection", "")).lower() == "globe"
                      for item in ordered_configs)
    continuity_errors = []
    previous_end = None
    for shot, config in zip(timeline.get("shots", []), ordered_configs):
        start = config.get("framing_start") or config.get("framing")
        end = config.get("framing_end") or start
        if previous_end and str(config.get("projection", "equirectangular")) == "equirectangular":
            mismatch = max(abs(float(start[key]) - float(previous_end[key]))
                           for key in ("lon_min", "lon_max", "lat_min", "lat_max"))
            if mismatch > 1e-6:
                continuity_errors.append({"shot": shot.get("id"), "degrees": mismatch})
        if end:
            previous_end = end
    internal_pattern = re.compile(
        r"ERROR\s+LABEL|PLACEHOLDER|HEADER\s+TEXT|ARRIVAL\s+TIME|GRID\s+NODE|"
        r"AURORA\s+EVIDENCE|RECEIVER|VISUAL|CUTAWAY", re.I)
    display_values = [str(item.get(key) or "") for item in overlays
                      for key in ("text", "caption", "title", "label")]
    display_values += [str(item.get("label") or "") for item in map_layer.get("markers", [])]
    internal_text = [value for value in display_values if internal_pattern.search(value)]
    checks = {
        "three_visual_storytelling_methods": len(compositions) >= 3,
        # A script may deliberately lock an overhead camera while routes,
        # territories, counters and objects carry the motion.  Do not punish
        # that editorial choice as long as Gemini planned several meaningful
        # non-camera graphic methods.
        "camera_not_zoom_only": ((camera_locked and set(camera_actions) <= {"hold"}) or
                                 bool(set(camera_actions) - {"push_in", "pull_back", "hold"})),
        "camera_action_diversity": ((camera_locked and len(graphic_kinds) >= 3) or
                                    len(set(camera_actions)) >= 3),
        "global_camera_position_continuity": not continuity_errors,
        "single_globe_entry": globe_count <= 1,
        "projection_handoff_has_no_crossfade":
            map_layer.get("projection_transition_mode") == "matched_radial_wipe",
        "no_internal_or_debug_display_text": not internal_text,
        "photos_use_supported_evidence_layout": all(item.get("presentation") in integrated for item in photos),
        "photos_have_lifetime_motion": all(item.get("motion_model") in {
            "documentary_parallax", "geographic_parallax"} for item in photos),
        "geographic_requests_have_executable_manifest": (not requested_geo or
                                                           len(visual_events) >= len(requested_geo)),
        "geographic_geometry_is_sourced_or_disclosed": (not visual_events or
                                                          len(sourced_events) +
                                                          len(disclosed_schematic) == len(visual_events)),
        "vision_review_release_candidate": review.get("review", {}).get("verdict") == "RELEASE_CANDIDATE",
    }
    deterministic = all(value for key, value in checks.items()
                        if key != "vision_review_release_candidate")
    status = "REVIEW_CANDIDATE" if deterministic and checks["vision_review_release_candidate"] else "REVISE"
    record = {
        "schema": "vebay.artistic-qa.v1",
        "status": status,
        "human_approval_required": True,
        "checks": checks,
        "evidence": {
            "compositions": sorted(compositions),
            "camera_actions": camera_actions,
            "camera_rules": camera_rules,
            "camera_locked_by_script": camera_locked,
            "graphic_kinds": sorted(graphic_kinds),
            "photo_presentations": [item.get("presentation") for item in photos],
            "photo_motion_models": [item.get("motion_model") for item in photos],
            "visualization_manifest_events": len(visual_events),
            "requested_geographic_events": len(requested_geo),
            "sourced_geographic_events": len(sourced_events),
            "disclosed_schematic_events": len(disclosed_schematic),
            "gemini_verdict": review.get("review", {}).get("verdict"),
            "global_camera_continuity_errors": continuity_errors,
            "globe_entry_count": globe_count,
            "internal_display_text": internal_text,
            "highest_priority_fix": review.get("review", {}).get("highest_priority_fix"),
        },
    }
    target = Path(episode) / "reports" / "artistic_qa.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record
