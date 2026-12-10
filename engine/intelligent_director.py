"""Strict Gemini AI Director for the map-only VEBAY production pipeline.

Gemini plans and reviews. It never emits code or shell commands. The local
engine compiles only allow-listed capabilities. AI mode intentionally has no
deterministic fallback: if Gemini is unavailable the job is BLOCKED and may
not be presented as AI editing.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import subprocess
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from engine.openrouter_client import (GeminiClient, GeminiError, GEMINI_API_URL,
                                      DEFAULT_MODEL, request_json_with_key_ring)
from engine.gemini_asset_generator import _api_key
from engine.gemini_tools import DirectorToolRegistry
from engine.editorial_policy import critic_policy_prompt, director_policy_prompt, policy_record
from engine.imagery_providers import provider_catalog


# Bump this whenever the global directing grammar changes. It belongs in the
# cache key so a new editorial policy never silently reuses an older plan.
DIRECTOR_PROMPT_VERSION = "8.6.0"


class ResearchQuestion(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    question: str = Field(min_length=8, max_length=300)
    preferred_sources: list[Literal["wikimedia", "openverse", "nasa", "usgs", "natural_earth", "government"]]
    required_for_claim: bool = True


class AssetRequest(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    kind: Literal["flag", "documentary_photo", "historical_photo", "satellite", "boundary", "sound"]
    query: str = Field(min_length=3, max_length=180)
    spoken_trigger: str = Field(min_length=2, max_length=180)
    purpose: str = Field(min_length=5, max_length=240)
    required: bool = False
    shot_hint: str | None = Field(default=None, max_length=40)
    placement: Literal["side_card", "split_screen_top", "marker_expansion", "research_only"] = "side_card"
    animation: Literal["documentary_parallax", "geographic_parallax", "trim_path_connector", "none"] = "documentary_parallax"


class CameraEvent(BaseModel):
    at: float = Field(ge=0)
    action: Literal["earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut"]
    target: str = Field(min_length=1, max_length=120)
    duration: float = Field(gt=0, le=12)


class ComparisonItem(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    value: float = Field(gt=0)
    display: str = Field(min_length=1, max_length=40)


class GraphicEvent(BaseModel):
    at: float = Field(ge=0)
    kind: Literal["flag_territory", "border_trace", "territory_fill", "route",
                  "frontline", "control_zone", "territory_spread", "marker",
                  "photo_popup", "timeline", "data_callout", "kinetic_text",
                  "geographic_measurement", "area_comparison", "kinetic_headline"]
    target: str = Field(min_length=1, max_length=160)
    asset_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]{3,50}$")
    anchor_to: str | None = Field(default=None, max_length=80)
    role: Literal["orientation", "identity", "explanation", "evidence", "conclusion"] = "explanation"
    presentation: Literal["map_layer", "marker_expansion", "full_bleed_cutaway", "side_card", "split_screen_top"] = "map_layer"
    transition_out: Literal["fade_to_map", "match_cut_to_map", "hold", "none"] = "none"
    country: str | None = Field(default=None, max_length=100)
    label: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, max_length=100)
    ratio_label: str | None = Field(default=None, max_length=60)
    items: list[ComparisonItem] | None = Field(default=None, min_length=2, max_length=2)
    style: Literal["mask_reveal", "line_draw", "soft_fill", "slide", "fade", "count_up", "tracking_label"]
    easing: Literal["linear", "smoothstep", "ease_out", "back"] = "smoothstep"
    mask: Literal["none", "wipe", "iris", "split"] = "none"
    position: list[float] | None = Field(default=None, min_length=2, max_length=2)
    size: list[float] | None = Field(default=None, min_length=2, max_length=2)
    stagger: float = Field(default=0.0, ge=0, le=2.0)
    duration: float = Field(gt=0, le=12)
    # Geographic animation never carries freehand coordinates from Gemini.
    # It references a verified episode-local geometry record instead.
    geometry_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.:-]{2,100}$")
    visualization_type: Literal[
        "attack_route", "naval_landing", "retreat_route", "pipeline_flow",
        "shipping_flow", "flight_path", "missile_arc", "supply_route",
        "ground_movement", "frontline_progression", "territory_change",
        "chokepoint", "location_context", "evidence", "data_explanation",
    ] | None = None
    direction: Literal["forward", "reverse", "converge", "diverge"] = "forward"
    start_label: str | None = Field(default=None, max_length=60)
    end_label: str | None = Field(default=None, max_length=60)
    glow_profile: Literal["none", "subtle", "emphasis"] = "subtle"
    confidence: float = Field(default=1.0, ge=0, le=1)


class AudioEvent(BaseModel):
    at: float = Field(ge=0)
    cue: Literal["whoosh", "soft_pop", "border_reveal", "image_reveal", "data_accent",
                 "route_trace", "route_pulse", "territory_reveal", "frontline_move",
                 "location_ping", "riser", "impact_low", "silence"]
    volume_db: float = Field(ge=-30, le=-4)
    purpose: str = Field(min_length=3, max_length=160)


class StoryBeat(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    narration_anchor: str = Field(min_length=2, max_length=240)
    purpose: Literal["hook", "context", "explain", "compare", "reveal", "pattern_interrupt", "payoff", "conclusion"]
    composition: Literal["entity_hook", "globe", "satellite", "country_isolation",
                         "comparison", "split_comparison", "diagram_cutaway",
                         "historical_cutaway", "photo_cutaway", "data_graphic"]
    camera: list[CameraEvent] = []
    graphics: list[GraphicEvent] = []
    audio: list[AudioEvent] = []


class ImageryDecision(BaseModel):
    beat_id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    aoi: str = Field(min_length=2, max_length=120)
    desired_visual_scale: Literal["earth", "continental", "regional", "city", "local"]
    narrative_purpose: str = Field(min_length=5, max_length=180)
    recommended_provider_id: Literal[
        "nasa_gibs_blue_marble", "nasa_bmng_legacy",
    ]
    expected_ground_detail: str = Field(min_length=3, max_length=120)
    coverage_confidence: float = Field(ge=0, le=1)
    licensing_status: Literal["verified_by_local_registry", "requires_local_verification"]
    attribution_required: bool = True


class DirectorPlan(BaseModel):
    schema_version: Literal["vebay.ai-director.v1"]
    language: Literal["vi"] = "vi"
    visual_thesis: str = Field(min_length=20, max_length=500)
    research_questions: list[ResearchQuestion] = Field(min_length=1, max_length=20)
    asset_requests: list[AssetRequest] = Field(max_length=20)
    beats: list[StoryBeat] = Field(min_length=2, max_length=30)
    imagery_decisions: list[ImageryDecision] = Field(default_factory=list, max_length=30)
    typography: Literal["documentary_clean", "data_editorial", "historical_archive"]
    bgm_intensity: Literal["restrained", "building", "dramatic"]
    review_focus: list[Literal["geography", "flags", "text", "popups", "rhythm", "audio", "continuity"]] = Field(min_length=3)


class VisionIssue(BaseModel):
    category: Literal["repeated_composition", "static_map", "poor_crop", "flag_distortion",
                      "equipment_readability", "irrelevant_popup", "text_contrast", "bad_timing",
                      "repetitive_transition", "audio_mismatch", "wrong_geographic_focus",
                      "missing_required_asset", "weak_visual_explanation", "slideshow_composition",
                      "layer_coordination", "unmotivated_empty_hold", "weak_typography",
                      "sound_design_flat"]
    severity: Literal["high", "medium", "low"]
    timestamp_start: float = Field(ge=0)
    timestamp_end: float = Field(ge=0)
    evidence: str = Field(min_length=8, max_length=400)
    recommendation: str = Field(min_length=8, max_length=400)


class VisionReview(BaseModel):
    schema_version: Literal["vebay.vision-review.v1"]
    verdict: Literal["ARTISTIC_REVIEW_REQUIRED", "IMPROVED_NOT_RELEASE_READY", "RELEASE_CANDIDATE"]
    strongest_improvement: str = Field(min_length=8, max_length=400)
    highest_priority_fix: str = Field(min_length=8, max_length=400)
    issues: list[VisionIssue] = Field(min_length=1, max_length=20)


class MotionTestResult(BaseModel):
    name: Literal["geographic_measurement", "flag_reveal", "documentary_image_transition",
                  "data_comparison", "kinetic_typography"]
    score: int = Field(ge=0, le=100)
    verdict: Literal["PASS", "REVISE"]
    strongest_quality: str = Field(min_length=5, max_length=240)
    highest_priority_fix: str = Field(min_length=5, max_length=300)


class MotionTestReview(BaseModel):
    schema_version: Literal["vebay.motion-test-review.v1"]
    tests: list[MotionTestResult] = Field(min_length=5, max_length=5)
    integration_recommendation: str = Field(min_length=10, max_length=500)


def review_motion_design_tests(episode: Path, videos: list[Path], contact_sheet: Path,
                               *, model: str = DEFAULT_MODEL) -> dict:
    """Use Gemini Vision as an artistic gate for reusable renderer primitives."""
    key = _api_key()
    if not key:
        raise FileNotFoundError("GEMINI_API_KEY missing: motion-test review requires Gemini")
    expected = ["geographic_measurement", "flag_reveal", "documentary_image_transition",
                "data_comparison", "kinetic_typography"]
    by_name = {video.stem: video for video in videos}
    missing = [name for name in expected if name not in by_name or not by_name[name].is_file()]
    if missing or not contact_sheet.is_file():
        raise FileNotFoundError(f"motion-test media missing: {missing}")
    schema = MotionTestReview.model_json_schema()
    prompt = f"""You are a strict senior motion designer reviewing five reusable 3-second
vertical documentary animation primitives. The contact sheet rows and attached videos are in this
exact order: {expected}. Judge motion clarity, layer coordination, easing, typography, mask quality,
visual explanation and resemblance to polished geographic documentary Shorts. Ignore lack of audio:
these are visual primitive tests. PASS only a primitive that is ready to integrate. Return JSON only.
SCHEMA: {json.dumps(schema, ensure_ascii=False)}"""
    parts = [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg",
              "data": base64.b64encode(contact_sheet.read_bytes()).decode("ascii")}}]
    for name in expected:
        parts.append({"text": f"TEST {name}"})
        parts.append({"inline_data": {"mime_type": "video/mp4",
                      "data": base64.b64encode(by_name[name].read_bytes()).decode("ascii")}})
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {
        "temperature": .12, "maxOutputTokens": 4096, "responseMimeType": "application/json",
    }}).encode("utf-8")
    try:
        payload, credential_slot = request_json_with_key_ring(
            f"{GEMINI_API_URL}/{model}:generateContent", data=body, timeout=180,
            method="POST", headers={"Content-Type": "application/json"}, explicit_key=key)
    except GeminiError as exc:
        raise RuntimeError(f"Gemini motion-test review failed: {exc}") from exc
    raw = payload["candidates"][0]["content"]["parts"][0]["text"]
    review = MotionTestReview.model_validate_json(raw)
    record = {"schema": "vebay.motion-test-review-record.v1", "provider": "gemini",
              "model": model, "credential_slot": credential_slot, "fallback_used": False,
              "usage": payload.get("usageMetadata", {}),
              "review": review.model_dump(mode="json")}
    target = episode / "ai/motion_test_review.json"
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def review_render_media(episode: Path, video: Path, contact_sheet: Path,
                        *, model: str = DEFAULT_MODEL,
                        model_candidates: list[str] | None = None,
                        review_fps: float = 1.0) -> dict:
    """Ask Gemini Vision to inspect the real MP4 and contact sheet.

    This is a review gate only. It cannot mark technical tests as artistic
    approval, and a failed API call never produces a synthetic PASS.
    """
    key = _api_key()
    if not key:
        raise FileNotFoundError("GEMINI_API_KEY missing: Vision review requires a real Gemini call")
    if not video.is_file() or not contact_sheet.is_file():
        raise FileNotFoundError(f"Vision review media missing: {video}, {contact_sheet}")
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", str(video)],
                           capture_output=True, text=True, check=True)
    duration = float(probe.stdout.strip())
    research_path = episode / "ai" / "research_report.json"
    research = json.loads(research_path.read_text(encoding="utf-8")) if research_path.is_file() else {}
    required_assets = [{"id": item.get("id"), "title": item.get("title"), "path": item.get("path")}
                       for item in research.get("assets", [])
                       if item.get("status") == "READY" and item.get("required")]
    schema = VisionReview.model_json_schema()
    prompt = f"""Review this vertical documentary MP4 and its contact sheet as a strict senior editor.
The additional three contact sheets are real benchmark Shorts from Vary Kham Pha. Compare visual
information density, marker polish, safe typography, territory emphasis, multi-layer choreography,
camera motivation, evidence imagery and pacing. Do not imitate protected logos or copy exact frames.
Return exactly one JSON object matching the schema. Inspect actual timestamps, composition changes,
correct geographic focus, visible use of required assets, layer coordination, crop, typography rhythm,
transition motivation, empty holds and audio-event sync. A technically present layer is not enough:
judge whether marker, photo, map, text and sound form one clear visual explanation.
Do not return RELEASE_CANDIDATE merely because encoding is technically valid. Prioritize the largest
    retention problem and name timestamp evidence. Duration is {duration:.3f} seconds.
    The attached dense review sheet samples the encoded video at {review_fps:.2f} FPS so fast
    transitions must be judged from adjacent cells as well as the native video input.
REQUIRED ASSETS THAT MUST BE VISIBLY USED: {json.dumps(required_assets, ensure_ascii=False)}
SCHEMA: {json.dumps(schema, ensure_ascii=False)}"""
    prompt += "\n" + critic_policy_prompt()
    parts = [
        {"text": prompt},
        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(contact_sheet.read_bytes()).decode("ascii")}},
        {"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(video.read_bytes()).decode("ascii")}},
    ]
    benchmark_dir = episode.parents[1] / "output" / "reference_research" / "varykhampha"
    for sheet in sorted(benchmark_dir.glob("*_sheet.jpg"))[:3]:
        parts.extend([{"text": f"BENCHMARK CONTACT SHEET: {sheet.stem}"},
                      {"inline_data": {"mime_type": "image/jpeg",
                                       "data": base64.b64encode(sheet.read_bytes()).decode("ascii")}}])
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {
        "temperature": .15, "maxOutputTokens": 4096, "responseMimeType": "application/json",
    }}).encode("utf-8")
    failures = []
    payload = None
    review = None
    model_used = model
    for candidate_model in list(dict.fromkeys(model_candidates or [model])):
        try:
            payload, credential_slot = request_json_with_key_ring(
                f"{GEMINI_API_URL}/{candidate_model}:generateContent", data=body, timeout=90,
                method="POST", headers={"Content-Type": "application/json"}, explicit_key=key)
            raw = payload["candidates"][0]["content"]["parts"][0]["text"]
            review = VisionReview.model_validate_json(raw)
            model_used = candidate_model
            break
        except (GeminiError, KeyError, IndexError, ValidationError) as exc:
            failures.append(f"{candidate_model}: {exc}")
    if payload is None or review is None:
        raise RuntimeError("GEMINI_KEY_REQUIRED: every compatible Gemini Vision review model failed; "
                           "no renderer fallback used: " + " | ".join(failures))
    record = {"schema": "vebay.vision-review-record.v1", "provider": "gemini", "model": model_used,
              "fallback_used": False, "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
              "contact_sheet_sha256": hashlib.sha256(contact_sheet.read_bytes()).hexdigest(),
              "review_sampling_fps": review_fps,
              "credential_slot": credential_slot,
              "failed_models": failures, "usage": payload.get("usageMetadata", {}),
              "review": review.model_dump(mode="json")}
    target = episode / "ai/vision_review.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


ALLOWED_CAPABILITIES = {
    "earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut",
    "flag_territory", "border_trace", "territory_fill", "route", "frontline",
    "control_zone", "territory_spread", "marker",
    "photo_popup", "timeline", "data_callout", "kinetic_text",
    "geographic_measurement", "area_comparison", "kinetic_headline",
}


_DIRECTOR_ALIASES: dict[str, dict[str, str]] = {
    "camera_action": {
        "zoom_in": "push_in", "dolly_in": "push_in", "zoom_out": "pull_back",
        "dolly_out": "pull_back", "orbit": "pan", "reveal": "earth_reveal",
        "static": "hold", "cut": "match_cut",
    },
    "graphic_kind": {
        "flag": "flag_territory", "boundary": "border_trace", "border": "border_trace",
        "highlight": "territory_fill", "fill": "territory_fill", "path": "route",
        "arrow": "route", "pin": "marker", "location": "marker", "photo": "photo_popup",
        "front_line": "frontline", "frontline_progression": "frontline",
        "control_area": "control_zone", "territory_change": "territory_spread",
        "image": "photo_popup", "chart": "data_callout", "comparison": "data_callout",
        "number": "data_callout", "text": "kinetic_text", "title": "kinetic_text",
        "subtitle": "kinetic_text",
        "measurement": "geographic_measurement", "distance": "geographic_measurement",
        "area_comparison": "area_comparison", "size_comparison": "area_comparison",
        "headline": "kinetic_headline",
    },
    "graphic_style": {
        "pulse": "fade", "warning_pulse": "fade", "event_pulse": "fade",
        "crossfade": "fade", "dissolve": "fade", "pop": "slide", "pop_in": "slide",
        "reveal": "mask_reveal", "wipe": "mask_reveal", "draw": "line_draw",
        "trace": "line_draw", "stroke": "line_draw", "highlight": "soft_fill",
        "glow": "soft_fill", "counter": "count_up", "numeric_count": "count_up",
        "track": "tracking_label", "label": "tracking_label",
    },
    "audio_cue": {
        "swoosh": "whoosh", "whip": "whoosh", "pop": "soft_pop",
        "boom": "impact_low", "hit": "impact_low", "bass_drop": "impact_low",
        "reveal": "image_reveal", "none": "silence",
    },
}


def _alias_token(value: object, aliases: dict[str, str]) -> tuple[object, str | None]:
    if not isinstance(value, str):
        return value, None
    key = value.strip().casefold().replace("-", "_").replace(" ", "_")
    replacement = aliases.get(key)
    return (replacement, f"{value}->{replacement}") if replacement else (value, None)


def _normalize_director_payload(payload: dict) -> tuple[dict, list[str]]:
    """Normalize known Gemini vocabulary aliases without widening the allowlist.

    Unknown tokens are deliberately left untouched so Pydantic still rejects
    them. This prevents a harmless wording variant such as ``pulse`` from
    killing a job while preserving the strict local capability contract.
    """
    normalized = json.loads(json.dumps(payload))
    notes: list[str] = []
    for beat_index, beat in enumerate(normalized.get("beats") or []):
        for event_index, event in enumerate(beat.get("camera") or []):
            value, note = _alias_token(event.get("action"), _DIRECTOR_ALIASES["camera_action"])
            event["action"] = value
            if note:
                notes.append(f"beats[{beat_index}].camera[{event_index}].action:{note}")
        for event_index, event in enumerate(beat.get("graphics") or []):
            value, note = _alias_token(event.get("kind"), _DIRECTOR_ALIASES["graphic_kind"])
            event["kind"] = value
            if note:
                notes.append(f"beats[{beat_index}].graphics[{event_index}].kind:{note}")
            value, note = _alias_token(event.get("style"), _DIRECTOR_ALIASES["graphic_style"])
            event["style"] = value
            if note:
                notes.append(f"beats[{beat_index}].graphics[{event_index}].style:{note}")
        for event_index, event in enumerate(beat.get("audio") or []):
            value, note = _alias_token(event.get("cue"), _DIRECTOR_ALIASES["audio_cue"])
            event["cue"] = value
            if note:
                notes.append(f"beats[{beat_index}].audio[{event_index}].cue:{note}")
    return normalized, notes


def _geometry_catalog(episode: Path) -> dict:
    """Expose verified geometry identifiers to Gemini without asking it to draw."""
    path = episode / "map_data.json"
    if not path.is_file():
        return {"status": "MISSING", "sources": [], "layers": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "INVALID", "error": str(exc), "sources": [], "layers": {}}
    sources = [{key: source.get(key) for key in ("id", "source_url", "license", "citation")}
               for source in data.get("sources") or []]
    layers = {}
    for layer_name, items in (data.get("layers") or {}).items():
        if layer_name not in {"routes", "front_lines", "control_zones", "territory_spreads",
                              "markers", "events", "countries"}:
            continue
        layers[layer_name] = [{
            "id": item.get("id"), "label": item.get("label"),
            "fact_status": item.get("fact_status"), "source_id": item.get("source_id"),
            "type": item.get("type"), "visible_shots": item.get("visible_shots", []),
            "coordinate_count": len(item.get("points") or item.get("polygon") or []),
        } for item in items or []]
    return {"status": data.get("status", "READY"), "sources": sources, "layers": layers}


def _prompt(script: str, duration: float, variant: int = 0,
            geometry_catalog: dict | None = None,
            imagery_catalog: list[dict] | None = None) -> str:
    schema = DirectorPlan.model_json_schema()
    return f"""You are the master editor for VEBAY, a reusable Vietnamese geographic documentary engine.
Return exactly one JSON object matching the supplied schema. Do not return markdown, code, shell commands or URLs invented from memory.

LOCKED ARCHITECTURE:
- Sourced globe/satellite raster with episode-local provenance; sourced boundaries, flags and documentary evidence; 2D motion graphics.
- NASA Blue Marble is an allowed Earth-orientation source, not a mandatory image for every narrative beat.
- Keep the geographic map as the principal picture. Licensed documentary imagery normally appears
  as a polished evidence popup anchored to a location pin/connector, with a clean crop, shadow,
  continuous micro-motion and collision-safe caption. Full-bleed imagery is exceptional, not default.
- Optional small tank/aircraft/ship sprites only when the narration truly requires them.
- No stickman, characters, terrain mesh, 3D city, infantry, battlefield or physics.
- Voiceover is the master clock. Vary composition for meaning, not decorative zoom.
- The reference grammar is a full-screen satellite map that continuously gains information:
  traced border, territory fill, flag identity, staggered markers, routes and count-up facts.
- Benchmark observations from multiple Vary Kham Pha Shorts: each narration clause creates a new
  information state; the target territory glows while surroundings recede; a pin is a staged
  halo -> anchor -> connector -> collision-safe label; large text states the claim while small
  labels name geography; icons/photos act as evidence and camera motion follows the active object.
- Public GeoGlobeTales samples add another useful grammar: keep camera movement continuous
  within the same geographic map; use a semantic scale cut only when a sustained zoom would
  lose imagery detail or clarity. Keep one hero idea per beat; let a traced route grow
  behind a small moving entity; use magnifiers, silhouettes and scale comparisons only when they
  explain the narration; and return to the map after a short diagram/cutaway. Do not imitate their
  branded artwork or assets—reuse only these general editorial relationships.
- Frame-by-frame observations from the Dingo Fence, Chile and longest/shortest-flight samples:
  open with a recognisable story object or a clean geographic state; resolve a global-to-regional
  camera move in about 2-3 seconds; then hold the camera while the information itself develops.
  Use a semantic scale cut instead of a second long zoom. A route, its moving entity, endpoints and
  one time/distance fact form one coordinated sentence. Around the first major explanatory turn,
  a short diagram, comparison or historical cutaway may act as a pattern interrupt; return to the
  same geographic state for the payoff. Do not schedule a cutaway merely because time elapsed.
- For a globe beat, the Earth should occupy most of the portrait width, preserve visible satellite
  texture and atmosphere, and avoid empty black space. Camera easing must preserve velocity through
  orbit/fly-to handoff. Do not request regional detail beyond the imagery provider's verified scale.
- Conversational narration is supported visually with setup -> misdirection/question -> reveal ->
  payoff. A meme or humorous object is allowed only when the actual spoken clause contains the joke
  or surprise; it is a brief semantic illustration, never an automatic retention timer.
- When the authored opening supports it, lead with a question that challenges an assumption,
  a sourced surprising claim, or a concrete visual mystery. Show its visual subject within
  the first second. Do not rewrite a factual script into a generic "did you know" formula.
- End on the authored payoff and preserve a visually coherent loop when possible. Do not insert
  a like/subscribe CTA unless the script explicitly requests one. A music-only or no-narration
  script is valid when its authored audio and timing can be verified; do not synthesize filler speech.
- The reference channel's median is around 60 seconds, but that is observational evidence,
  not an output target. Never stretch or trim a VEBAY script to hit 60 seconds; measured voice,
  authored shot times and the requested delivery duration govern the timeline.
- Choreograph 2-4 related layers in a 0.4-1.2 second cluster, then leave a short reading hold.
  Do not serialize border, flag, number and text as unrelated one-at-a-time effects.
- A globe is only a short geographic orientation device. If used, finish the fly-in in roughly
  2.4-3.5 seconds depending on geographic distance, with C2-continuous easing; never make globe
  rotation the whole hook or compress a global-to-regional move into a violent mid-shot surge.
- Every beat needs at least one non-camera information change. Camera-only beats and repeated
  zoom-in/zoom-out are forbidden.
- Across the whole plan, do not alternate push_in and pull_back as a default rhythm. Use pan,
  match_cut, object-driven reveal or composition change when the narration changes subject.
- Photos are brief evidence inserts, not the visual backbone. Do not schedule consecutive
  photo-only beats and use no more than one photo cutaway per 6 seconds.
- Use at least three distinct visual storytelling methods when the duration permits: geographic
  animation, evidence cutaway and location-linked composition/data. A new zoom level is not a new method.
- Prefer a sequence such as satellite -> border trace -> territory/flag reveal -> marker or
  numeric fact -> short evidence insert -> map conclusion. Stagger events instead of revealing
  every layer at the same instant.
- Build relationships, not a bag of effects. Give every graphic a semantic `role`. A photo must
  name its exact `asset_id`, `anchor_to` a marker or territory, normally use `side_card` or
  `split_screen_top`, then `match_cut_to_map` or `fade_to_map`. It must read as sourced evidence
  connected to the map, not a detached slideshow or an automatic full-screen takeover.
- For every required flag/photo asset request, schedule at least one graphic that references its
  `asset_id`. The local compiler rejects a plan that researches required media but never shows it.
- When narration states a country's length or geographic span, use geographic_measurement.
  Set `country` to the sourced country name and `label` to viewer-facing copy such as `4.300 KM`.
  Set `title` to the measured concept, such as `CHIỀU DÀI BẮC–NAM`; a naked number is forbidden.
  The local engine derives endpoints from sourced boundary geometry; do not invent coordinates.
- When narration compares two positive quantities, use area_comparison with exactly two `items`.
  Circle area—not radius—must represent the authored values. Put viewer-facing copy in display.
- Use kinetic_headline for a short hook or conclusion, not for technical/editor instructions.
- Research requests are questions and asset queries only; all claims/assets are verified later.
- For routes, front lines and territory changes, select only a `geometry_id` present in the
  VERIFIED GEOMETRY CATALOG below. Never emit coordinates or invent a path. If the catalog lacks
  suitable geometry, do not schedule that factual animation; request research and let preflight
  report the exact missing dependency.
- Use `visualization_type` semantically: attack/naval/retreat only for military stories;
  pipeline_flow or shipping_flow for infrastructure; frontline_progression and territory_change
  only when the sourced layer exists. Set direction, endpoint labels, glow profile and confidence.
- Historical geometry must remain historical and source-linked. Illustrative geometry must stay
  explicitly labelled as a schematic; it may never be presented as a surveyed or historical path.
- Create one imagery_decision for every satellite beat. Choose only provider IDs from the local
  imagery catalog. State the desired scale and narrative purpose, but never invent tile URLs,
  zoom limits, native GSD, acquisition dates, coverage, licensing rights or attribution text.
- NASA BMNG is permitted only for earth/continental orientation. Never select it for regional,
  city, beach or facility detail. If detailed authorized imagery is unavailable, preserve the
  desired scale and let the local Satellite Quality Gate block overzoom or change composition.
- For historical narration, request at least one relevant historical_photo or documentary_photo
  and schedule a photo_popup beat when a licensed result would materially explain the story.
- Do not crawl a generic image merely because a shot exists. Request a photo only when it adds
  evidence or recognition that the NASA map, sourced geometry, typography and markers cannot.
  Anchor every photo request to the exact spoken phrase, intended shot, phone-safe placement and
  reveal animation. A requested photo must be scheduled as photo_popup in the same narrative beat.
- Country borders are continuity layers. Trace a country's sourced border only on its first
  introduction, then keep the completed border softly illuminated through every later map shot.
  Never schedule the same border_trace/flag_territory target twice unless the narration explicitly
  describes a historically sourced boundary change.
- Whenever a country or territory becomes the spoken visual focus, set `country` to its canonical
  sourced name and schedule one coordinated identity cluster on its first introduction: a required
  verified flag AssetRequest referenced by `flag_territory`, plus the sourced border/fill reveal.
  The flag is a small geographically anchored identity badge, never a detached sticker. Keep the
  completed boundary illuminated after reveal. Do not invent national identity for global/science
  beats that do not focus on a country.
- A documentary photo popup needs a readable lifecycle: approximately 0.4 seconds entrance,
  at least 2.0 seconds unobstructed hold when the shot permits, and approximately 0.4 seconds exit.
  Do not stack new labels over the photo during its reading hold.
- Treat route families as distinct editorial grammar: flight_path uses a curved route and oriented
  aircraft marker; missile_arc uses an explicitly historical or illustrative arc and event point;
  attack_route/ground_movement use advancing arrowheads; supply_route uses a dashed path and moving
  logistics marker; pipeline_flow/shipping_flow use repeated flow pulses. Each route is revealed
  once, progresses monotonically, and remains only when it supports later narration.
- Moving route entities are supporting marks, not hero stickers: aircraft, ship, logistics and
  unit markers stay small, follow the authored path monotonically, retain screen direction and
  never cover endpoint labels. Couple one light movement bed to the entity and reserve the single
  strong accent for launch, arrival or the narrated reveal—not all three.
- At any instant choose one primary focal layer and at most two supporting layers. When a photo,
  comparison or magnifier becomes primary, dim or simplify the map instead of animating every
  available capability simultaneously. Preserve the final focal layer through the payoff.
- Hypothetical conflict must be labelled illustrative and never become operational guidance.
- Prefer clean typography without hard rectangular outlines.
- Total target duration is {duration:.2f} seconds. Every beat must satisfy 0 <= start < end <= duration and beats may not overlap.
- All event timestamps are absolute seconds inside the total duration.
- Use only enum values in the schema. In particular, graphic style `pulse` is not a primitive;
  use `fade` for a pulsing emphasis, `soft_fill` for a highlight, or `count_up` for numeric emphasis.
- Design motion, not just effect names: set easing, mask, optional normalized position/size,
  and stagger for every graphic when they materially improve the composition. Coordinates are
  normalized 0..1 screen space and must respect portrait-safe margins.
- Sound follows the active layer: border_reveal with border tracing, data_accent with a statistic,
  image_reveal with evidence imagery. Use at most one strong accent per information cluster; vary
  cues and do not use whoosh/pop as automatic punctuation for every beat.
- Do not add a sound cue at a fixed interval. A quiet music bed may carry a passage without
  foreground SFX; reserve a strong accent for an authored reveal or climax.
- Do not change the authored duration, shot order, SFX:none directives, or geographic claims
  to imitate a reference channel's average video length or English narration speed.
- Build sound in explicit buses: one restrained ambience bed when the location needs air; up to two
  quiet movement beds only for visible moving entities; and no more than two foreground accents per
  shot, spaced at least 0.75 seconds apart. Never stack a transition whoosh, map trace and data hit
  on the same instant. Aircraft/ship/tank sounds are illegal without the matching visible entity and
  compiled path. Use J/L overlaps or a short silence drop only when the narrative transition calls
  for them. Prefer silence over decorative noise.

{director_policy_prompt()}

JSON SCHEMA:
{json.dumps(schema, ensure_ascii=False)}

VERIFIED GEOMETRY CATALOG:
{json.dumps(geometry_catalog or {"status": "MISSING", "layers": {}}, ensure_ascii=False)}

LOCAL IMAGERY PROVIDER CATALOG (credentials omitted):
{json.dumps(imagery_catalog or [], ensure_ascii=False)}

SCRIPT:
{script}

CREATIVE VARIANT: {variant}. Make this plan compositionally distinct from other plausible plans
while obeying the same factual, timing and renderer constraints.
"""


def _plan_score(plan: DirectorPlan, duration: float) -> tuple[float, dict[str, float]]:
    """Deterministic anti-slideshow score used only to select valid Gemini plans."""
    graphics = [graphic for beat in plan.beats for graphic in beat.graphics]
    kinds = {graphic.kind for graphic in graphics}
    non_photo = sum(graphic.kind != "photo_popup" for graphic in graphics)
    photos = sum(graphic.kind == "photo_popup" for graphic in graphics)
    camera_only = sum(not beat.graphics for beat in plan.beats)
    globe_seconds = sum(beat.end - beat.start for beat in plan.beats if beat.composition == "globe")
    repeated = sum(
        1 for previous, current in zip(plan.beats, plan.beats[1:])
        if previous.composition == current.composition
    )
    useful_kinds = len(kinds & {"flag_territory", "border_trace", "territory_fill",
                                "route", "frontline", "control_zone", "territory_spread",
                                "marker", "data_callout", "timeline"})
    late_measurements = sum(
        1 for beat in plan.beats for graphic in beat.graphics
        if graphic.kind == "geographic_measurement" and
        graphic.at > beat.start + (beat.end - beat.start) * .48
    )
    density = non_photo / max(1.0, duration / 3.0)
    integrated_photos = sum(
        graphic.kind == "photo_popup" and bool(graphic.asset_id) and
        graphic.presentation in {"side_card", "split_screen_top", "marker_expansion"} and
        graphic.transition_out in {"match_cut_to_map", "fade_to_map"}
        for graphic in graphics
    )
    required_assets = {item.id for item in plan.asset_requests if item.required}
    referenced_assets = {graphic.asset_id for graphic in graphics if graphic.asset_id}
    orphan_required = len(required_assets - referenced_assets)
    coordinated_beats = sum(len(beat.graphics) >= 2 for beat in plan.beats)
    camera_actions = [event.action for beat in plan.beats for event in beat.camera]
    zoom_actions = sum(action in {"push_in", "pull_back"} for action in camera_actions)
    zoom_reversals = sum({left, right} == {"push_in", "pull_back"}
                         for left, right in zip(camera_actions, camera_actions[1:]))
    clustered_beats = sum(any(abs(left.at - right.at) <= 1.2
                              for index, left in enumerate(beat.graphics)
                              for right in beat.graphics[index + 1:])
                          for beat in plan.beats if len(beat.graphics) >= 2)
    composition_diversity = len({beat.composition for beat in plan.beats})
    score = (useful_kinds * 8.0 + min(12.0, density * 5.0) + len(kinds) * 2.0
             + integrated_photos * 9.0 + coordinated_beats * 2.5
             + clustered_beats * 4.0 + min(3, composition_diversity) * 5.0
             - camera_only * 12.0 - max(0, photos - max(1, int(duration / 6))) * 7.0
             - max(0.0, globe_seconds - 1.8) * 6.0 - repeated * 3.0
             - late_measurements * 10.0 - orphan_required * 18.0
             - max(0, zoom_actions - max(1, len(plan.beats) // 2)) * 5.0
             - zoom_reversals * 8.0)
    return score, {"useful_graphic_kinds": float(useful_kinds), "graphic_density": density,
                   "camera_only_beats": float(camera_only), "photo_events": float(photos),
                   "globe_seconds": globe_seconds, "repeated_compositions": float(repeated),
                   "late_measurements": float(late_measurements),
                   "integrated_photos": float(integrated_photos),
                   "coordinated_beats": float(coordinated_beats),
                   "clustered_beats": float(clustered_beats),
                   "composition_diversity": float(composition_diversity),
                   "zoom_actions": float(zoom_actions), "zoom_reversals": float(zoom_reversals),
                   "orphan_required_assets": float(orphan_required)}


def _validate_timeline(plan: DirectorPlan, duration: float) -> None:
    previous = 0.0
    for beat in plan.beats:
        if beat.start < previous - 1e-6 or beat.start >= beat.end or beat.end > duration + 1e-6:
            raise ValueError(f"invalid/non-contiguous beat timing: {beat.id} {beat.start}-{beat.end}")
        previous = beat.end
        for event in [*beat.camera, *beat.graphics]:
            if event.at < beat.start or event.at + event.duration > beat.end + .15:
                raise ValueError(f"event escapes beat {beat.id}: {event}")
        for event in beat.audio:
            if not beat.start <= event.at <= beat.end:
                raise ValueError(f"audio event escapes beat {beat.id}: {event}")
    # Merely mentioning an asset ID is not enough.  Older plans could attach a
    # required archive photo to a territory fill; schema validation passed,
    # but the compiler quite correctly had nowhere to render the photo.  That
    # surfaced much later as a confusing "not scheduled" production crash.
    # Enforce a semantic renderer target while Gemini still has other model
    # candidates available to repair the plan.
    compatible_graphics = {
        "flag": {"flag_territory"},
        "documentary_photo": {"photo_popup"},
        "historical_photo": {"photo_popup"},
        "boundary": {"border_trace", "territory_fill", "flag_territory"},
    }
    references = {
        graphic.asset_id: graphic.kind
        for beat in plan.beats for graphic in beat.graphics if graphic.asset_id
    }
    missing: list[str] = []
    incompatible: list[str] = []
    for request in plan.asset_requests:
        if not request.required or request.kind not in compatible_graphics:
            continue
        graphic_kind = references.get(request.id)
        if graphic_kind is None:
            missing.append(request.id)
        elif graphic_kind not in compatible_graphics[request.kind]:
            incompatible.append(f"{request.id}:{request.kind}->{graphic_kind}")
    if missing:
        raise ValueError("required visual assets are not scheduled in graphics: " + ", ".join(sorted(missing)))
    if incompatible:
        raise ValueError(
            "required visual assets use incompatible graphic kinds: "
            + ", ".join(sorted(incompatible))
        )

    # Country identity is one coordinated, sourced visual statement.  Requiring
    # the explicit `country` field avoids guessing named entities from prose,
    # while ensuring that once Gemini declares a country focus it cannot omit
    # either its geographic outline or its verified flag.
    def country_key(value: str | None) -> str:
        return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize(
            "NFKD", value or "").encode("ascii", "ignore").decode("ascii").casefold())

    flag_requests = {request.id for request in plan.asset_requests
                     if request.kind == "flag" and request.required}
    focused_countries = {
        country_key(graphic.country): graphic.country
        for beat in plan.beats for graphic in beat.graphics if graphic.country
    }
    identity_errors: list[str] = []
    unnamed_country_graphics = [
        f"{beat.id}:{graphic.kind}:{graphic.target}"
        for beat in plan.beats for graphic in beat.graphics
        if graphic.kind in {"flag_territory", "border_trace", "territory_fill",
                            "geographic_measurement"} and not graphic.country
    ]
    if unnamed_country_graphics:
        identity_errors.extend(
            f"{item}:missing canonical country field" for item in unnamed_country_graphics)
    for key, display_name in focused_countries.items():
        country_graphics = [graphic for beat in plan.beats for graphic in beat.graphics
                            if country_key(graphic.country) == key]
        identity = [graphic for graphic in country_graphics
                    if graphic.kind == "flag_territory"]
        boundary = [graphic for graphic in country_graphics
                    if graphic.kind in {"border_trace", "territory_fill", "flag_territory"}]
        sourced_flag = [graphic for graphic in identity if graphic.asset_id in flag_requests]
        if not boundary:
            identity_errors.append(f"{display_name}:missing sourced territory reveal")
        if not identity:
            identity_errors.append(f"{display_name}:missing flag_territory")
        elif not sourced_flag:
            identity_errors.append(f"{display_name}:flag_territory lacks required verified flag asset")
    if identity_errors:
        raise ValueError("country focus requires coordinated territory + flag identity: "
                         + ", ".join(sorted(identity_errors)))
    unnamed_measurements = [graphic.target for beat in plan.beats for graphic in beat.graphics
                            if graphic.kind == "geographic_measurement" and not graphic.title]
    if unnamed_measurements:
        raise ValueError("geographic measurements require an explanatory title: " +
                         ", ".join(unnamed_measurements))


def generate_director_plan(episode: Path, script: str, duration: float,
                           *, force: bool = False, model: str = DEFAULT_MODEL,
                           model_candidates: list[str] | None = None,
                           tool_model: str | None = None,
                           tool_model_candidates: list[str] | None = None,
                           candidate_count: int = 3) -> dict:
    candidate_count = max(1, min(4, int(candidate_count)))
    tool_model = tool_model or model
    model_candidates = list(dict.fromkeys(model_candidates or [model]))
    if model not in model_candidates:
        model_candidates.insert(0, model)
    tool_model_candidates = list(dict.fromkeys(tool_model_candidates or [tool_model]))
    geometry_catalog = _geometry_catalog(episode)
    imagery_catalog = provider_catalog()
    geometry_fingerprint = json.dumps(geometry_catalog, ensure_ascii=False, sort_keys=True)
    imagery_fingerprint = json.dumps(imagery_catalog, ensure_ascii=False, sort_keys=True)
    fingerprint = hashlib.sha256((
        script +
        f"\n{duration:.3f}\n{model_candidates}\n{tool_model_candidates}"
        f"\n{candidate_count}\nDIRECTOR_PROMPT_VERSION={DIRECTOR_PROMPT_VERSION}"
        f"\nGEOMETRY={geometry_fingerprint}"
        f"\nIMAGERY={imagery_fingerprint}"
    ).encode("utf-8")).hexdigest()
    directory = episode / "ai"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "director_plan.json"
    if target.is_file() and not force:
        cached = json.loads(target.read_text(encoding="utf-8"))
        if cached.get("script_sha256") == fingerprint and cached.get("provider") == "openrouter":
            return cached
        # Editing a schematic route's point density changes coordinate_count
        # but not the director's semantic targets. Verify the *previous* hash
        # against the current script, models and policy before reusing a plan;
        # never accept a changed script or source catalog as a cache hit.
        old_geometry = cached.get("geometry_catalog")
        if cached.get("provider") == "openrouter" and isinstance(old_geometry, dict):
            def without_density(value: Any) -> Any:
                if isinstance(value, dict):
                    return {key: without_density(item) for key, item in value.items()
                            if key != "coordinate_count"}
                if isinstance(value, list):
                    return [without_density(item) for item in value]
                return value

            previous_hash = hashlib.sha256((
                script +
                f"\n{duration:.3f}\n{model_candidates}\n{tool_model_candidates}"
                f"\n{candidate_count}\nDIRECTOR_PROMPT_VERSION={DIRECTOR_PROMPT_VERSION}"
                f"\nGEOMETRY={json.dumps(old_geometry, ensure_ascii=False, sort_keys=True)}"
                f"\nIMAGERY={imagery_fingerprint}"
            ).encode("utf-8")).hexdigest()
            if (cached.get("script_sha256") == previous_hash
                    and without_density(old_geometry) == without_density(geometry_catalog)):
                cached["script_sha256"] = fingerprint
                cached["geometry_catalog"] = geometry_catalog
                target.write_text(json.dumps(cached, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
                return cached
    key = _api_key()
    if not key:
        raise FileNotFoundError("OPENROUTER_KEY_REQUIRED: AI Editing Mode needs a free OpenRouter model")
    client = GeminiClient(api_key=key, timeout=90)
    tool_registry = DirectorToolRegistry(episode.parents[1], episode, ALLOWED_CAPABILITIES)
    tool_failures: list[str] = []
    for candidate_tool_model in tool_model_candidates:
        try:
            tool_output, tool_usage, tool_model_used, tool_trace = client.generate_json_with_tools(
                "Inspect the real VEBAY engine with inspect_production_context focus=engine. "
                "Then return JSON summarizing the renderer and usable capabilities.",
                declarations=tool_registry.declarations, executor=tool_registry.execute,
                model=candidate_tool_model, max_tokens=1024, max_tool_calls=2, timeout=45)
            break
        except GeminiError as exc:
            tool_failures.append(f"{candidate_tool_model}: {exc}")
    else:
        raise RuntimeError("OPENROUTER_KEY_REQUIRED: every compatible free tool model failed: "
                           + " | ".join(tool_failures))
    tool_context = json.dumps(tool_registry.calls, ensure_ascii=False)
    candidates: list[dict] = []
    failures: list[str] = []
    for variant in range(candidate_count):
        for candidate_model in model_candidates:
            try:
                raw, usage, model_used = client.generate_json(
                    _prompt(script, duration, variant, geometry_catalog, imagery_catalog) +
                    "\nVERIFIED LOCAL TOOL RESULTS:\n" + tool_context,
                    model=candidate_model, max_tokens=8192, timeout=60, attempts=1)
                clean_raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I | re.S)
                payload, notes = _normalize_director_payload(json.loads(clean_raw))
                candidate = DirectorPlan.model_validate(payload)
                _validate_timeline(candidate, duration)
                score, metrics = _plan_score(candidate, duration)
                candidates.append({"plan": candidate, "score": score, "metrics": metrics,
                                   "usage": usage, "model": model_used, "normalization_notes": notes,
                                   "variant": variant})
                break
            except (GeminiError, json.JSONDecodeError, ValidationError, ValueError) as exc:
                failures.append(f"variant {variant} model {candidate_model}: {exc}")
    if not candidates:
        raise RuntimeError("OPENROUTER_KEY_REQUIRED: every compatible free director model failed; "
                           "no renderer fallback used: " + " | ".join(failures))
    selected = max(candidates, key=lambda item: item["score"])
    plan = selected["plan"]
    model = selected["model"]
    usage = selected["usage"]
    normalization_notes = selected["normalization_notes"]
    record = {
        "schema": "vebay.ai-director-record.v1", "provider": "openrouter",
        "model": model, "script_sha256": fingerprint,
        "director_prompt_version": DIRECTOR_PROMPT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "usage": usage, "fallback_used": False,
        "normalization_notes": normalization_notes,
        "function_calling": {
            "used": bool(tool_registry.calls),
            "model": tool_model_used,
            "usage": tool_usage,
            "output": re.sub(r"^```(?:json)?\s*|\s*```$", "", tool_output.strip(), flags=re.I | re.S),
            "trace": tool_trace,
            "all_calls": tool_registry.calls,
            "failed_models": tool_failures,
        },
        "selection": {
            "strategy": f"best_of_valid_{candidate_count}_integrated_editing",
            "selected_variant": selected["variant"],
            "candidates": [{"variant": item["variant"], "score": round(item["score"], 3),
                            "metrics": item["metrics"], "usage": item["usage"]}
                           for item in candidates],
            "failures": failures,
        },
        "capability_allowlist": sorted(ALLOWED_CAPABILITIES),
        "geometry_catalog": geometry_catalog,
        "imagery_provider_catalog": imagery_catalog,
        "editorial_policy": policy_record(),
        "plan": plan.model_dump(mode="json"),
    }
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    return record


def _duration_from_script(script: str) -> float:
    words = len(script.split())
    return max(12.0, min(180.0, words / 2.8))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--review-video", type=Path)
    parser.add_argument("--contact-sheet", type=Path)
    args = parser.parse_args()
    episode = args.episode.resolve()
    if args.review_video or args.contact_sheet:
        if not args.review_video or not args.contact_sheet:
            raise ValueError("--review-video and --contact-sheet must be supplied together")
        record = review_render_media(episode, args.review_video.resolve(), args.contact_sheet.resolve())
        print("GEMINI_VISION_REVIEW_COMPLETE", flush=True)
        print(json.dumps({"provider": record["provider"], "model": record["model"],
                          "verdict": record["review"]["verdict"],
                          "issues": len(record["review"]["issues"])}, ensure_ascii=False))
        return
    source = episode / "script.md"
    if not source.is_file():
        raise FileNotFoundError(f"script missing: {source}")
    script = source.read_text(encoding="utf-8")
    duration = args.duration or _duration_from_script(script)
    record = generate_director_plan(episode, script, duration, force=args.force)
    print("GEMINI_DIRECTOR_COMPLETE", flush=True)
    print(json.dumps({"provider": record["provider"], "model": record["model"],
                      "usage": record["usage"], "beats": len(record["plan"]["beats"]),
                      "assets": len(record["plan"]["asset_requests"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
