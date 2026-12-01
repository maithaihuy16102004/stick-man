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
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from ai_clip_studio.gemini_client import GeminiClient, GeminiError, GEMINI_API_URL, DEFAULT_MODEL
from engine.gemini_asset_generator import _api_key
from engine.gemini_tools import DirectorToolRegistry
from engine.editorial_policy import critic_policy_prompt, director_policy_prompt, policy_record
from engine.imagery_providers import provider_catalog


# Bump this whenever the global directing grammar changes. It belongs in the
# cache key so a new editorial policy never silently reuses an older plan.
DIRECTOR_PROMPT_VERSION = "8.5.0"

# VEBAY 8.5 capability registry (director side). Mirrors
# engine/director_animation_compiler.py CAPABILITY_REGISTRY — keep the two in
# sync. "available" means the local renderer can execute the kind today;
# "planned" means the schema accepts it so Gemini can request it, but the
# compiler records SKIPPED + a reason until the Wave-2 renderer lands it.
# Never claim a planned kind as executable in the prompt.
CAPABILITY_REGISTRY: dict[str, dict[str, str]] = {
    "flag_territory": {"status": "available", "renderer": "map_renderer country layer + flag_badge"},
    "border_trace": {"status": "available", "renderer": "map_renderer country layer"},
    "territory_fill": {"status": "available", "renderer": "map_renderer country layer"},
    "route": {"status": "available", "renderer": "map_renderer routes (arrow/pulse/glow/dashed)"},
    "frontline": {"status": "available", "renderer": "map_renderer front_lines"},
    "control_zone": {"status": "available", "renderer": "map_renderer control_zones"},
    "territory_spread": {"status": "available", "renderer": "map_renderer territory_spread (single colour)"},
    "marker": {"status": "available", "renderer": "map_renderer markers"},
    "photo_popup": {"status": "available", "renderer": "overlay_engine reference_photo"},
    "timeline": {"status": "available", "renderer": "overlay_engine kinetic_popup"},
    "data_callout": {"status": "available", "renderer": "overlay_engine data_callout (map-pinned anchor)"},
    "kinetic_text": {"status": "available", "renderer": "overlay_engine kinetic_popup"},
    "geographic_measurement": {"status": "available", "renderer": "nasa_war_map_layer measurements"},
    "area_comparison": {"status": "available", "renderer": "overlay_engine area_comparison"},
    "kinetic_headline": {"status": "available", "renderer": "overlay_engine kinetic_headline (stagger only)"},
    "ranking_bars": {"status": "available", "renderer": "overlay_engine ranking_bars"},
    "donut_chart": {"status": "available", "renderer": "overlay_engine donut_chart"},
    "chart": {"status": "available", "renderer": "overlay_engine donut_chart | ranking_bars via chart_kind"},
    "transition": {"status": "available", "renderer": "editorial transition_in (no pixels, edit metadata)"},
    "headline_pop": {"status": "available", "renderer": "overlay_engine kinetic_headline mode=pop"},
    "keyword_box": {"status": "available", "renderer": "overlay_engine kinetic_headline keyword_box"},
    "kinetic_captions": {"status": "available", "renderer": "overlay_engine kinetic_captions (needs words t0/t1)"},
    "speech_bubble": {"status": "available", "renderer": "overlay_engine speech_bubble"},
    "sticker": {"status": "available", "renderer": "overlay_engine sticker (READY image asset + license)"},
    "icon_row": {"status": "available", "renderer": "overlay_engine icon_row (built-in glyphs)"},
    "heatmap_ramp": {"status": "available", "renderer": "map_renderer country layer heatmap_ramp"},
    "route_icon_mover": {"status": "available", "renderer": "map_renderer route icon_mover"},
    "side_line": {"status": "available", "renderer": "overlay_engine side_line"},
    "city_label": {"status": "available", "renderer": "overlay_engine city_label"},
}


def gemini_key_available() -> bool:
    """True only when a Gemini key is resolvable in this environment.

    Never returns, logs or stores the key itself. Use this for a clear
    pre-flight status instead of attempting an API call and failing mid-job.
    """
    try:
        return bool(_api_key())
    except Exception:
        return False


def vision_review_status(episode: Path, video: Path, contact_sheet: Path) -> dict:
    """Non-crashing pre-flight status for the Gemini Vision review loop.

    Returns {"available": bool, "reason": str, "missing": [...]}. A missing
    key or missing media is reported here — never as a synthetic review.
    Callers must not treat available=False as a PASS.
    """
    missing = []
    if not gemini_key_available():
        missing.append("GEMINI_API_KEY (no key resolvable via _api_key())")
    if not video.is_file():
        missing.append(f"video missing: {video}")
    if not contact_sheet.is_file():
        missing.append(f"contact sheet missing: {contact_sheet}")
    if not (episode / "ai" / "research_report.json").is_file():
        missing.append("ai/research_report.json missing (required-asset list)")
    return {"available": not missing,
            "reason": ("ready for a real Gemini Vision call" if not missing
                       else "Vision review unavailable: " + "; ".join(missing)),
            "missing": missing}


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


class CameraEvent(BaseModel):
    at: float = Field(ge=0)
    action: Literal["earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut",
                    "tilt", "settle", "track"]
    target: str = Field(min_length=1, max_length=120)
    duration: float = Field(gt=0, le=12)
    # VEBAY 8.5: tilt is a pitch change (degrees from nadir, renderer
    # clamps 2-55; 0 = flat). settle holds the framing for dwell seconds
    # (Vary "slow-down" 1-4s, never a freeze). track recentres the framing
    # on a verified marker named by anchor_to — never freehand coordinates.
    pitch: float | None = Field(default=None, ge=0, le=55)
    dwell: float = Field(default=0.0, ge=0, le=4.0)
    anchor_to: str | None = Field(default=None, max_length=80)
    easing: Literal["linear", "smoothstep", "ease_out", "ease_in"] = "smoothstep"


class ComparisonItem(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    value: float = Field(gt=0)
    display: str = Field(min_length=1, max_length=40)


class GraphicEvent(BaseModel):
    at: float = Field(ge=0)
    kind: Literal["flag_territory", "border_trace", "territory_fill", "route",
                  "frontline", "control_zone", "territory_spread", "marker",
                  "photo_popup", "timeline", "data_callout", "kinetic_text",
                  "geographic_measurement", "area_comparison", "kinetic_headline",
                  "ranking_bars", "donut_chart",
                  "headline_pop", "keyword_box", "kinetic_captions",
                  "speech_bubble", "sticker", "icon_row", "heatmap_ramp",
                  "chart", "transition", "side_line", "city_label"]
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
        "shipping_flow", "frontline_progression", "territory_change",
        "chokepoint", "location_context", "evidence", "data_explanation",
    ] | None = None
    direction: Literal["forward", "reverse", "converge", "diverge"] = "forward"
    start_label: str | None = Field(default=None, max_length=60)
    end_label: str | None = Field(default=None, max_length=60)
    # None = let the content table decide the glow; an explicit value wins.
    glow_profile: Literal["none", "subtle", "emphasis", "vary", "cinematic"] | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    # ---- VEBAY 8.5 decisions (every one maps to a real compiler field) ----
    # Route style: `content_type` is the canonical key of
    # engine/content_visual_rules.py (area_comparison | history |
    # transport | migration | war | flow | measurement | discovery).
    # When omitted, the compiler maps `visualization_type` to it.
    # `route_style` is an explicit visual override (plain/arrow/pulse/
    # glow/dashed/dotted/icon_mover); `icon_mover_kind` picks the pictogram
    # travelling the route (aircraft/ship/vehicle/pin) and only applies to
    # movement content types.
    content_type: Literal["area_comparison", "history", "transport", "migration",
                          "war", "flow", "measurement", "discovery"] | None = None
    route_style: Literal["plain", "arrow", "pulse", "glow", "icon_mover",
                         "dashed", "dotted"] | None = None
    icon_mover_kind: Literal["aircraft", "ship", "vehicle", "pin"] | None = None
    # Chart selection: "chart" kind requires chart_kind. donut = two-part
    # share; ranking_bars = ranked comparison of the same two items.
    chart_kind: Literal["donut", "ranking_bars"] | None = None
    # Headline: "pop" = whole-block pop-in <=0.15s (headline_pop kind);
    # "stagger" = kinetic_headline word stagger; "mask" = left-to-right
    # masked reveal. kinetic_headline accepts all three modes now.
    headline_mode: Literal["pop", "stagger", "mask"] | None = None
    # keyword_box: exact phrases to highlight + solid-box colour (Vary:
    # red #EA342E, teal, cyan). kinetic_headline accent_words only
    # recolour text — they are not a box.
    keywords: list[str] | None = Field(default=None, max_length=5)
    keyword_color: Literal["red", "teal", "cyan", "yellow"] | None = None
    # sticker / icon_row: icon is a library name, never a file path.
    # icon_row repeats it `count` times (Vary: 10 money bags = 10x).
    icon: str | None = Field(default=None, max_length=60)
    count: int | None = Field(default=None, ge=1, le=20)
    # heatmap_ramp: time-varying colour ramp, e.g. ["#FFD23F", "#F07B2D",
    # "#821611"] (yellow -> orange -> red). territory_spread today is one
    # static colour, so this kind is SKIPPED until the ramp renderer lands.
    ramp: list[str] | None = Field(default=None, max_length=4)
    # Explicit edit transition for this graphic ("transition" kind).
    # Beat-level StoryBeat.transition is the normal place; this field lets
    # one graphic override it.
    transition: Literal["match_cut", "fade_to_map", "zoom_through", "wipe",
                        "iris", "hold", "none"] | None = None
    # kinetic_captions: word timings, shot-relative seconds, produced
    # offline by viral_captions.align_words over the spoken WAV — the
    # renderer only plays them back. Without words the compiler SKIPs.
    words: list[dict] | None = Field(default=None, max_length=120)
    # speech_bubble variant: "navy" = counter-voice / rhetorical question,
    # "brown" = distinctive local saying.
    variant: Literal["navy", "brown"] | None = None
    # Layout hint for the Wave-2 smart-layout engine (suggestion only):
    # 5 = headline/flag identity, 1 = decorative. `avoid` names the
    # layers this graphic must not cover (e.g. ["flag_territory"]).
    # Positions are normalised 0..1 and must respect the editorial safe
    # zones (top 15%, bottom 20%, sides 10%).
    layout_priority: int = Field(default=3, ge=1, le=5)
    avoid: list[str] | None = Field(default=None, max_length=4)


class AudioEvent(BaseModel):
    at: float = Field(ge=0)
    cue: Literal["whoosh", "soft_pop", "border_reveal", "image_reveal", "data_accent",
                 "route_trace", "route_pulse", "territory_reveal", "frontline_move",
                 "location_ping", "riser", "impact_low", "silence",
                 "vehicle_pass", "tank_rumble", "explosion", "alert", "record_stop"]
    volume_db: float = Field(ge=-30, le=-4)
    purpose: str = Field(min_length=3, max_length=160)


class SoundPlan(BaseModel):
    """Plan-level sound decision. The compiler turns this into a sound plan
    (config["audio"]["sound_plan"]) for the audio engine to execute — no
    cue is ever invented at render time. "vary_silent" follows the
    reference evidence (voice + pauses only, bed at -30 dB); "restrained_sfx"
    is the 8.5 default; "full_sound_design" is for dramatic beats only."""
    style: Literal["vary_silent", "restrained_sfx", "full_sound_design"] = "restrained_sfx"
    bgm_intensity: Literal["restrained", "building", "dramatic"] = "restrained"


class StoryBeat(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    narration_anchor: str = Field(min_length=2, max_length=240)
    purpose: Literal["hook", "context", "explain", "compare", "reveal", "conclusion"]
    composition: Literal["globe", "satellite", "country_isolation", "comparison", "photo_cutaway", "data_graphic"]
    camera: list[CameraEvent] = []
    graphics: list[GraphicEvent] = []
    audio: list[AudioEvent] = []
    # VEBAY 8.5: beat-level edit transition into this beat. The compiler
    # writes it to shot_editorial[shot].transition_in; a "transition"
    # graphic inside the beat overrides it. Default match_cut.
    transition: Literal["match_cut", "fade_to_map", "zoom_through", "wipe",
                        "iris", "hold", "none"] = "match_cut"


class ImageryDecision(BaseModel):
    beat_id: str = Field(pattern=r"^[a-z0-9_]{3,50}$")
    aoi: str = Field(min_length=2, max_length=120)
    desired_visual_scale: Literal["earth", "continental", "regional", "city", "local"]
    narrative_purpose: str = Field(min_length=5, max_length=180)
    recommended_provider_id: Literal[
        "maptiler_satellite_v2", "esri_arcgis_imagery",
        "google_earth_studio", "nasa_bmng_legacy",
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
    typography: Literal["documentary_clean", "data_editorial", "historical_archive",
                        "headline_pop", "kinetic_typography"]
    bgm_intensity: Literal["restrained", "building", "dramatic"]
    sound: SoundPlan = Field(default_factory=SoundPlan)
    review_focus: list[Literal["geography", "flags", "text", "popups", "rhythm", "audio", "continuity"]] = Field(min_length=3)


class VisionIssue(BaseModel):
    category: Literal["repeated_composition", "static_map", "poor_crop", "flag_distortion",
                      "equipment_readability", "irrelevant_popup", "text_contrast", "bad_timing",
                      "repetitive_transition", "audio_mismatch", "wrong_geographic_focus",
                      "missing_required_asset", "weak_visual_explanation", "slideshow_composition",
                      "layer_coordination", "unmotivated_empty_hold", "weak_typography",
                      "sound_design_flat",
                      "layout_overlap", "headline_pop_weak", "route_style_mismatch",
                      "chart_type_mismatch", "unmotivated_tilt"]
    severity: Literal["high", "medium", "low"]
    timestamp_start: float = Field(ge=0)
    timestamp_end: float = Field(ge=0)
    evidence: str = Field(min_length=8, max_length=400)
    recommendation: str = Field(min_length=8, max_length=400)


class VisionRepair(BaseModel):
    """One structured layout fix Gemini proposes after seeing real frames.

    This is data, not code: the local repair pass maps `action` to
    allow-listed parameter changes only (move/shrink an overlay, swap a
    chart type, change a route style, retime an event, flatten a tilt).
    `target_kind` names the overlay/graphic kind; `parameters` carries only
    values the compiler/renderer already understands."""
    action: Literal["move_overlay", "shrink_overlay", "change_chart",
                    "change_route_style", "change_headline_mode",
                    "retime_event", "change_camera_pitch", "silence_sfx"]
    target_shot: str | None = Field(default=None, max_length=40)
    target_kind: str | None = Field(default=None, max_length=60)
    timestamp_start: float = Field(default=0.0, ge=0)
    parameters: dict = Field(default_factory=dict)
    reason: str = Field(default="", max_length=240)


class VisionReview(BaseModel):
    schema_version: Literal["vebay.vision-review.v1"]
    verdict: Literal["ARTISTIC_REVIEW_REQUIRED", "IMPROVED_NOT_RELEASE_READY", "RELEASE_CANDIDATE"]
    strongest_improvement: str = Field(min_length=8, max_length=400)
    highest_priority_fix: str = Field(min_length=8, max_length=400)
    issues: list[VisionIssue] = Field(min_length=1, max_length=20)
    repairs: list[VisionRepair] = Field(default_factory=list, max_length=10)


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
    request = urllib.request.Request(f"{GEMINI_API_URL}/{model}:generateContent", data=body,
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key},
                                     method="POST")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
        detail = exc.read().decode("utf-8", "replace")[:500] if isinstance(exc, urllib.error.HTTPError) else str(exc)
        raise RuntimeError(f"Gemini motion-test review failed: {detail}") from exc
    raw = payload["candidates"][0]["content"]["parts"][0]["text"]
    review = MotionTestReview.model_validate_json(raw)
    record = {"schema": "vebay.motion-test-review-record.v1", "provider": "gemini",
              "model": model, "fallback_used": False, "usage": payload.get("usageMetadata", {}),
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
    Call vision_review_status() first when the caller must not raise: this
    function itself still raises FileNotFoundError with the exact missing
    dependency (key or media) so a missing review is never mistaken for one.
    """
    status = vision_review_status(episode, video, contact_sheet)
    if not status["available"]:
        raise FileNotFoundError(f"GEMINI_API_KEY missing: Vision review requires a real Gemini call; "
                                f"{status['reason']}")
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
LAYOUT REPAIRS (structured, not prose): for every issue about overlapping layers, a weak headline,
a wrong chart type, a wrong route style or an unmotivated tilt, add one entry to `repairs` with a
concrete action from the schema — move_overlay/shrink_overlay (parameters: x, y, width, height,
top as normalised 0..1 numbers), change_chart (parameters: chart_kind "donut"|"ranking_bars"),
change_route_style (parameters: route_style "plain"|"arrow"|"pulse"|"glow"|"dashed"|"dotted"),
change_headline_mode (parameters: headline_mode "pop"|"stagger"), retime_event (parameters:
delay, end as 0..1 shot ratios), change_camera_pitch (parameters: pitch 0..55, 0 = flat) or
silence_sfx (parameters: cue). Repairs only name overlays/kinds visible in the frames; never
invent a new overlay type, coordinate, asset or effect name. At most 10 repairs, highest
priority first.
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
        request = urllib.request.Request(f"{GEMINI_API_URL}/{candidate_model}:generateContent", data=body,
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key},
                                         method="POST")
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
            raw = payload["candidates"][0]["content"]["parts"][0]["text"]
            review = VisionReview.model_validate_json(raw)
            model_used = candidate_model
            break
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError,
                KeyError, IndexError, ValidationError) as exc:
            detail = exc.read().decode("utf-8", "replace")[:500] if isinstance(exc, urllib.error.HTTPError) else str(exc)
            failures.append(f"{candidate_model}: {detail}")
    if payload is None or review is None:
        raise RuntimeError("GEMINI_KEY_REQUIRED: every compatible Gemini Vision review model failed; "
                           "no renderer fallback used: " + " | ".join(failures))
    record = {"schema": "vebay.vision-review-record.v1", "provider": "gemini", "model": model_used,
              "fallback_used": False, "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
              "contact_sheet_sha256": hashlib.sha256(contact_sheet.read_bytes()).hexdigest(),
              "review_sampling_fps": review_fps,
              "failed_models": failures, "usage": payload.get("usageMetadata", {}),
              "review": review.model_dump(mode="json")}
    target = episode / "ai/vision_review.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def describe_vision_repairs(review: dict[str, Any]) -> list[dict[str, Any]]:
    """Translate Gemini `repairs` from a VisionReview record into auditable
    local change descriptions — pure data, no file writes, no rendering.

    The orchestrator's _apply_structured_repairs owns the actual file edits
    and currently maps only its own issue categories; it does not yet consume
    these repairs (Wave-2 wiring, one call site). This helper is the contract
    for that wiring: every returned change names a real overlay kind, a real
    action and parameters the compiler/renderer already understand, and
    anything outside that contract is dropped with a reason instead of
    being applied. A review with no repairs returns [].
    """
    allowed_actions = {
        "move_overlay": {"x", "y", "width", "height", "top"},
        "shrink_overlay": {"width", "height", "top", "scale"},
        "change_chart": {"chart_kind"},
        "change_route_style": {"route_style"},
        "change_headline_mode": {"headline_mode"},
        "retime_event": {"delay", "end"},
        "change_camera_pitch": {"pitch"},
        "silence_sfx": {"cue"},
    }
    known_kinds = set(CAPABILITY_REGISTRY)
    changes: list[dict[str, Any]] = []
    for repair in (review.get("review") or {}).get("repairs", []) or []:
        action = str(repair.get("action", ""))
        allowed = allowed_actions.get(action)
        if allowed is None:
            changes.append({"action": action, "status": "DROPPED",
                            "reason": f"unknown repair action {action!r}"})
            continue
        target_kind = str(repair.get("target_kind") or "")
        if target_kind and target_kind not in known_kinds and target_kind != "camera":
            changes.append({"action": action, "status": "DROPPED",
                            "reason": f"unknown target kind {target_kind!r}"})
            continue
        parameters = {key: value for key, value in
                      (repair.get("parameters") or {}).items() if key in allowed}
        if action == "change_chart" and parameters.get("chart_kind") not in {"donut", "ranking_bars"}:
            changes.append({"action": action, "status": "DROPPED",
                            "reason": "change_chart requires chart_kind donut|ranking_bars"})
            continue
        if action == "change_route_style" and parameters.get("route_style") not in {
                "plain", "arrow", "pulse", "glow", "dashed", "dotted"}:
            changes.append({"action": action, "status": "DROPPED",
                            "reason": "change_route_style requires a renderer route style"})
            continue
        if action == "change_camera_pitch":
            try:
                pitch = float(parameters.get("pitch", 0))
            except (TypeError, ValueError):
                changes.append({"action": action, "status": "DROPPED",
                                "reason": "change_camera_pitch requires numeric pitch"})
                continue
            parameters["pitch"] = max(0.0, min(55.0, pitch))
        changes.append({"action": action, "status": "READY",
                        "target_shot": repair.get("target_shot"),
                        "target_kind": target_kind or None,
                        "timestamp_start": repair.get("timestamp_start", 0.0),
                        "parameters": parameters,
                        "reason": repair.get("reason", "")})
    return changes


ALLOWED_CAPABILITIES = {
    "earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut",
    "tilt", "settle", "track",
    "flag_territory", "border_trace", "territory_fill", "route", "frontline",
    "control_zone", "territory_spread", "marker",
    "photo_popup", "timeline", "data_callout", "kinetic_text",
    "geographic_measurement", "area_comparison", "kinetic_headline",
    "ranking_bars", "donut_chart", "chart",
    "headline_pop", "keyword_box", "kinetic_captions",
    "speech_bubble", "sticker", "icon_row", "heatmap_ramp",
    "transition", "side_line", "city_label",
}


_DIRECTOR_ALIASES: dict[str, dict[str, str]] = {
    "camera_action": {
        "zoom_in": "push_in", "dolly_in": "push_in", "zoom_out": "pull_back",
        "dolly_out": "pull_back", "orbit": "pan", "reveal": "earth_reveal",
        "static": "hold", "cut": "match_cut",
        "tilt": "tilt", "tilt_up": "tilt", "tilt_down": "tilt",
        "settle": "settle", "dwell": "settle", "slow_down": "settle",
        "track": "track", "follow": "track",
    },
    "graphic_kind": {
        "flag": "flag_territory", "boundary": "border_trace", "border": "border_trace",
        "highlight": "territory_fill", "fill": "territory_fill", "path": "route",
        "arrow": "route", "pin": "marker", "location": "marker", "photo": "photo_popup",
        "front_line": "frontline", "frontline_progression": "frontline",
        "control_area": "control_zone", "territory_change": "territory_spread",
        "image": "photo_popup", "chart": "chart", "comparison": "data_callout",
        "number": "data_callout", "text": "kinetic_text", "title": "kinetic_text",
        "subtitle": "kinetic_text",
        "measurement": "geographic_measurement", "distance": "geographic_measurement",
        "area_comparison": "area_comparison", "size_comparison": "area_comparison",
        "ranking_bars": "ranking_bars", "ranking": "ranking_bars",
        "bar_chart": "ranking_bars",
        "donut_chart": "donut_chart", "donut": "donut_chart",
        "chart_select": "chart", "chart_selection": "chart",
        "headline": "kinetic_headline",
        "headline_pop": "headline_pop", "pop_headline": "headline_pop",
        "keyword_box": "keyword_box", "keyword": "keyword_box",
        "keyword_highlight": "keyword_box",
        "kinetic_captions": "kinetic_captions", "captions": "kinetic_captions",
        "speech_bubble": "speech_bubble", "bubble": "speech_bubble",
        "speech": "speech_bubble",
        "sticker": "sticker", "emoji": "sticker",
        "icon_row": "icon_row", "icon_count": "icon_row",
        "heatmap": "heatmap_ramp", "heatmap_ramp": "heatmap_ramp",
        "transition": "transition",
        "side_line": "side_line", "side-line": "side_line", "aside": "side_line",
        "city_label": "city_label", "city": "city_label",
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
        "vehicle": "vehicle_pass", "aircraft": "vehicle_pass",
        "tank": "tank_rumble", "explosion": "explosion",
        "alert": "alert", "stop": "record_stop",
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
- Choreograph 2-4 related layers in a 0.4-1.2 second cluster, then leave a short reading hold.
  Do not serialize border, flag, number and text as unrelated one-at-a-time effects.
- A globe is only a short geographic orientation device. If used, finish the fly-in within
  about 1.6 seconds; never make globe rotation the whole hook.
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
- For a ranked comparison use ranking_bars; for a two-part share use donut_chart.
  Both take exactly two `items` (label, value, display), same as area_comparison.
  Or use kind "chart" with `chart_kind` "donut" (share of a whole) or
  "ranking_bars" (ranked comparison) when the choice itself is the decision.
- Use kinetic_headline for a short hook or conclusion, not for technical/editor instructions.
  Headline pop: kind "headline_pop" with `headline_mode` "pop" (whole block appears
  in <=0.15s, no word stagger) and optional `keywords` + `keyword_color`
  ("red"|"teal"|"cyan"|"yellow") for a solid colour box behind the exact keyword
  phrase (kind "keyword_box"). `kinetic_headline` accepts `headline_mode`
  "pop"|"stagger"|"mask" and the same keyword_box fields.
- ROUTE STYLE IS CHOSEN BY CONTENT, never by episode or habit. Set `content_type`
  on a route graphic to the canonical key of engine/content_visual_rules.py —
  "area_comparison" (plain Vary line, no arrow/pulse), "history" / "transport" /
  "migration" / "war" / "flow" (arrows + glow + moving pulses, direction is the
  information), "measurement" (dotted line, synced with the number), "discovery"
  (plain fallback). When content_type is omitted the compiler maps
  `visualization_type` to it. `route_style` is only an explicit visual override
  (plain/arrow/pulse/glow/dashed/dotted/icon_mover); `icon_mover_kind`
  (aircraft/ship/vehicle/pin) puts a pictogram travelling the route and only
  applies to movement content types — for a data story it is ignored and
  recorded SKIPPED, never silently replaced by a dot. Leave `glow_profile`
  unset unless overriding: the content table picks vary/cinematic per story.
- CAMERA: flat (pitch 0) is the default. Use action "tilt" with `pitch` 2-55
  only for a hero/opening/closing frame (field `pitch` on the camera event;
  the compiler writes shot `pitch` + `pitch_waypoints`). Use "settle" with
  `dwell` 1-4s to slow down on a readable beat (never a freeze). Use "track"
  with `anchor_to` naming a verified marker label to follow a place; never
  invent coordinates — the compiler recentres on the sourced marker.
- LAYOUT (suggestion for the smart-layout engine, not pixels): every graphic
  carries `layout_priority` 1-5 (5 = headline/flag identity) and optional
  `avoid` (layers it must not cover, e.g. ["flag_territory"]). Keep text inside
  the safe zones (top 15%, bottom 20%, sides 10%); anchor map-pinned graphics
  with `anchor_to` (a marker label) so they drift with the camera instead of
  sitting fixed on screen. Number cards must not cover a flag or a marker.
- SOUND: plan-level `sound.style` is "vary_silent" (voice + pauses only),
  "restrained_sfx" (default) or "full_sound_design". Per-beat audio events use
  only cues the local kit can render (whoosh, riser, impact_low, pop, route_trace,
  location_ping, vehicle_pass, tank_rumble, explosion, alert, record_stop,
  silence). The compiler emits a sound plan (config audio.sound_plan) with the
  resolved kit file, timestamp and volume for the audio engine to execute.
  At most one strong accent per information cluster.
- TRANSITIONS: set `transition` on the beat ("match_cut" default, "fade_to_map",
  "zoom_through", "wipe", "iris", "hold", "none") or a "transition" graphic to
  override it for one beat. Never use two complex transitions in a row.
- CAPABILITY REGISTRY (what the local renderer can actually execute today):
  available = flag_territory, border_trace, territory_fill, route, frontline,
  control_zone, territory_spread, marker, photo_popup, timeline, data_callout,
  kinetic_text, geographic_measurement, area_comparison, kinetic_headline,
  ranking_bars, donut_chart, chart, transition, camera tilt/settle/track,
  headline_pop, keyword_box, kinetic_captions (only with `words` timings),
  speech_bubble, sticker (only with a READY image asset_id + license),
  icon_row, heatmap_ramp, route icon_mover, side_line, city_label.
  Nothing in the schema is planned-only any more: every kind has a renderer
  target, with the shape conditions above enforced by the compiler — a
  wordless kinetic_captions or a licenseless sticker is SKIPPED, never faked.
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
                                "marker", "data_callout", "timeline",
                                "ranking_bars", "donut_chart", "chart",
                                "kinetic_headline", "headline_pop"})
    route_styled = sum(1 for graphic in graphics if graphic.route_style)
    chart_chosen = sum(1 for graphic in graphics if graphic.kind == "chart" and graphic.chart_kind)
    camera_rich = sum(1 for beat in plan.beats for event in beat.camera
                      if event.action in {"tilt", "settle", "track"})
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
+             + min(6.0, route_styled * 2.0) + chart_chosen * 3.0
+             + min(6.0, camera_rich * 2.0)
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
+                  "route_styled": float(route_styled), "chart_chosen": float(chart_chosen),
+                  "camera_rich": float(camera_rich),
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
    required_visuals = {item.id for item in plan.asset_requests
                        if item.required and item.kind in {"flag", "documentary_photo", "historical_photo"}}
    referenced = {graphic.asset_id for beat in plan.beats for graphic in beat.graphics
                  if graphic.asset_id}
    missing = sorted(required_visuals - referenced)
    if missing:
        raise ValueError("required visual assets are not scheduled in graphics: " + ", ".join(missing))
    unnamed_measurements = [graphic.target for beat in plan.beats for graphic in beat.graphics
                            if graphic.kind == "geographic_measurement" and not graphic.title]
    if unnamed_measurements:
        raise ValueError("geographic measurements require an explanatory title: " +
                         ", ".join(unnamed_measurements))
    # VEBAY 8.5 shape checks for the new decisions. The compiler is the final
    # gate (it SKIPs bad shapes at compile time); these fail the plan early
    # so a malformed decision never reaches the renderer.
    bad_charts = [graphic.target for beat in plan.beats for graphic in beat.graphics
                  if graphic.kind == "chart" and
                  (graphic.chart_kind not in {"donut", "ranking_bars"} or not graphic.items
                   or len(graphic.items) != 2 or any(item.value <= 0 for item in graphic.items))]
    if bad_charts:
        raise ValueError("chart graphics require chart_kind donut|ranking_bars and exactly two "
                         "positive items: " + ", ".join(bad_charts))
    bad_headlines = [graphic.target for beat in plan.beats for graphic in beat.graphics
                     if graphic.kind == "headline_pop" and
                     not (graphic.title or graphic.target).strip()]
    if bad_headlines:
        raise ValueError("headline_pop requires a title or target headline text")
    bad_icon_rows = [graphic.target for beat in plan.beats for graphic in beat.graphics
                     if graphic.kind == "icon_row" and (not graphic.icon or not graphic.count)]
    if bad_icon_rows:
        raise ValueError("icon_row requires an icon name and a count 1..20: " +
                         ", ".join(bad_icon_rows))
    bad_tilts = [event.target for beat in plan.beats for event in beat.camera
                 if event.action == "tilt" and event.pitch is None]
    if bad_tilts:
        raise ValueError("tilt camera events require pitch 0..55: " + ", ".join(bad_tilts))
    bad_tracks = [event.target for beat in plan.beats for event in beat.camera
                  if event.action == "track" and not (event.anchor_to or "").strip()]
    if bad_tracks:
        raise ValueError("track camera events require anchor_to naming a verified marker: " +
                         ", ".join(bad_tracks))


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
        if cached.get("script_sha256") == fingerprint and cached.get("provider") == "gemini":
            return cached
    key = _api_key()
    if not key:
        raise FileNotFoundError("GEMINI_API_KEY missing: AI Editing Mode requires a real Gemini call")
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
        raise RuntimeError("GEMINI_KEY_REQUIRED: every compatible Gemini function-calling model failed: "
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
        raise RuntimeError("GEMINI_KEY_REQUIRED: every compatible Gemini director model failed; "
                           "no renderer fallback used: " + " | ".join(failures))
    selected = max(candidates, key=lambda item: item["score"])
    plan = selected["plan"]
    model = selected["model"]
    usage = selected["usage"]
    normalization_notes = selected["normalization_notes"]
    record = {
        "schema": "vebay.ai-director-record.v1", "provider": "gemini",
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
        "capability_registry": {name: info["status"] for name, info in CAPABILITY_REGISTRY.items()},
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
