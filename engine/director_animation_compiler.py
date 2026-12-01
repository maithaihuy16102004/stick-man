"""Compile a validated Gemini plan into the one production timeline.

This module is episode agnostic.  It connects existing map, overlay,
editorial and audio capabilities; unsupported or unresolved requests are
recorded as SKIPPED/FAILED and are never replaced with a generic zoom.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .original_sfx_kit import generate_kit
from .original_bgm import generate_documentary_bed


ENGINE_VERSION = "8.3.0"
# VEBAY 8.5: compiler-side capability registry. Verified 2026-11-30 against
# the 8.5 copy: overlay_engine.OVERLAYS / ASSET_OVERLAYS, map_renderer route
# primitives (arrowhead bool, flow_pulses 0-5, glow_profile, dashed supply
# type) and nasa_war_map_layer (pitch float, framing_waypoints with dwell).
# "available" = the compiler may emit it; "planned" = the branch below
# validates the shape and records SKIPPED + a reason instead of emitting
# something compose() would reject (or silently render wrong). Keep in sync
# with intelligent_director.CAPABILITY_REGISTRY. verify_registry() below
# checks the overlay half against the real renderer at test time.
CAPABILITY_REGISTRY: dict[str, dict[str, str]] = {
    "kinetic_text": {"status": "available", "renderer": "overlay_engine kinetic_popup"},
    "data_callout": {"status": "available", "renderer": "overlay_engine data_callout"},
    "timeline": {"status": "available", "renderer": "overlay_engine kinetic_popup"},
    "kinetic_headline": {"status": "available", "renderer": "overlay_engine kinetic_headline (stagger only)"},
    "area_comparison": {"status": "available", "renderer": "overlay_engine area_comparison"},
    "ranking_bars": {"status": "available", "renderer": "overlay_engine ranking_bars"},
    "donut_chart": {"status": "available", "renderer": "overlay_engine donut_chart"},
    "chart": {"status": "available", "renderer": "overlay_engine donut_chart | ranking_bars via chart_kind"},
    "photo_popup": {"status": "available", "renderer": "overlay_engine reference_photo"},
    "flag_territory": {"status": "available", "renderer": "map_renderer country layer + flag_badge"},
    "border_trace": {"status": "available", "renderer": "map_renderer country layer"},
    "territory_fill": {"status": "available", "renderer": "map_renderer country layer"},
    "geographic_measurement": {"status": "available", "renderer": "nasa_war_map_layer measurements"},
    "route": {"status": "available", "renderer": "map_renderer routes"},
    "frontline": {"status": "available", "renderer": "map_renderer front_lines"},
    "control_zone": {"status": "available", "renderer": "map_renderer control_zones"},
    "territory_spread": {"status": "available", "renderer": "map_renderer territory_spread"},
    "marker": {"status": "available", "renderer": "map_renderer markers"},
    "transition": {"status": "available", "renderer": "editorial transition_in"},
    # VEBAY 8.5 (re-verified 2026-11-30 23:5x after the sibling renderer
    # workers landed): kinetic_headline gained pop/mask modes + keyword_box,
    # and overlay_engine now registers kinetic_captions, speech_bubble,
    # icon_row, side_line, city_label + sticker (ASSET_OVERLAYS, license
    # required). The map renderer gained heatmap_ramp (country style) and
    # route icon_mover (aircraft/ship/vehicle/pin). All are available —
    # with the shape conditions enforced by the branches below.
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


def verify_registry() -> dict[str, Any]:
    """Check the overlay half of CAPABILITY_REGISTRY against the real renderer.

    Lazy import so compiling a plan never pays for (or breaks on) the
    renderer's PIL import graph. Returns {"ok": bool, "mismatches": [...]}.
    """
    from .overlay_engine import OVERLAYS, ASSET_OVERLAYS
    available = set(OVERLAYS) | set(ASSET_OVERLAYS)
    expected_available = {"kinetic_popup", "data_callout", "kinetic_headline",
                          "area_comparison", "ranking_bars", "donut_chart",
                          "reference_photo", "flag_badge", "kinetic_captions",
                          "speech_bubble", "icon_row", "side_line", "city_label",
                          "sticker"}
    mismatches = [f"registry expects overlay {name} but renderer lacks it"
                  for name in sorted(expected_available - available)]
    # Nothing is "planned" any more in 8.5: every kind the director may
    # request has a renderer target (some with shape conditions enforced
    # by the compiler branches). If a future kind is added as planned,
    # list it here so this check catches a renderer that already has it.
    planned: set[str] = set()
    mismatches += [f"registry marks {name} planned but an overlay of that name exists"
                   for name in sorted(planned & available)]
    return {"ok": not mismatches, "renderer_overlays": sorted(available),
            "mismatches": mismatches}


# Route styles come from the real table in engine/content_visual_rules.py
# (W-C, VEBAY 8.5 §2) — the compiler reads it, never re-invents it. The
# local tables below exist only as a fallback if that module is missing,
# and only for explicit per-graphic overrides (route_style) which the
# table itself does not define. The renderer (map_renderer.py) applies
# the resolved dict; explicit keys on the route always win there too.
try:
    from .content_visual_rules import (
        resolve_route_style as _content_resolve_route_style,
        list_content_types as _list_content_types,
        ICON_MOVER_KINDS,
    )
    _CONTENT_RULES_AVAILABLE = True
except ImportError:  # pragma: no cover - table is in the tree; guard only
    _content_resolve_route_style = None  # type: ignore[assignment]
    _list_content_types = None  # type: ignore[assignment]
    ICON_MOVER_KINDS = ("aircraft", "ship", "vehicle", "pin")
    _CONTENT_RULES_AVAILABLE = False

# visualization_type (director vocabulary) -> canonical content type.
VISUALIZATION_TO_CONTENT: dict[str, str] = {
    "attack_route": "war", "naval_landing": "transport", "retreat_route": "war",
    "pipeline_flow": "flow", "shipping_flow": "transport",
    "frontline_progression": "war", "territory_change": "discovery",
    "chokepoint": "war", "location_context": "discovery",
    "evidence": "discovery", "data_explanation": "area_comparison",
}
# Fallback table (used only when content_visual_rules.py cannot be
# imported). Keys mirror the real table's field names.
_FALLBACK_ROUTE_STYLES: dict[str, dict[str, Any]] = {
    "area_comparison": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
                        "glow_profile": "vary", "pattern": "solid", "icon_mover": None,
                        "reveal_seconds": 2.0},
    "war": {"arrowhead": True, "moving_arrows": 1, "flow_pulses": 2,
            "glow_profile": "cinematic", "pattern": "solid", "icon_mover": None,
            "reveal_seconds": 3.0},
    "transport": {"arrowhead": True, "moving_arrows": 2, "flow_pulses": 2,
                  "glow_profile": "cinematic", "pattern": "solid", "icon_mover": None,
                  "reveal_seconds": 3.0},
    "flow": {"arrowhead": True, "moving_arrows": 2, "flow_pulses": 3,
             "glow_profile": "cinematic", "pattern": "solid", "icon_mover": None,
             "reveal_seconds": 4.0},
    "measurement": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
                    "glow_profile": "vary", "pattern": "dotted", "icon_mover": None,
                    "reveal_seconds": 5.0},
    "discovery": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
                  "glow_profile": "vary", "pattern": "solid", "icon_mover": None,
                  "reveal_seconds": 3.0},
}
# Explicit per-graphic overrides (GraphicEvent.route_style). These are
# visual looks, not content types; the content table stays the default.
EXPLICIT_ROUTE_STYLES: dict[str, dict[str, Any]] = {
    "plain": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
              "glow_profile": "vary", "pattern": "solid"},
    "arrow": {"arrowhead": True, "moving_arrows": 2, "flow_pulses": 2,
              "glow_profile": "cinematic", "pattern": "solid"},
    "pulse": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 3,
              "glow_profile": "subtle", "pattern": "solid"},
    "glow": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
             "glow_profile": "emphasis", "pattern": "solid"},
    "dashed": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
               "glow_profile": "vary", "pattern": "dashed"},
    "dotted": {"arrowhead": False, "moving_arrows": 0, "flow_pulses": 0,
               "glow_profile": "vary", "pattern": "dotted"},
}


def resolve_route_style(graphic: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Resolve a route graphic to the renderer's style dict + source note.

    Priority: explicit `route_style` (visual override) > `content_type`
    (canonical table key) > `visualization_type` mapped through
    VISUALIZATION_TO_CONTENT > table fallback ("discovery" plain line).
    `icon_mover_kind` only applies to movement content types (the table
    enforces that); otherwise it is ignored with a note. Returns
    (style_dict, source) where style_dict carries the renderer keys
    arrowhead / moving_arrows / flow_pulses / glow_profile / pattern /
    icon_mover / reveal_seconds / content_type.
    """
    explicit = str(graphic.get("route_style") or "").strip()
    mover_kind = str(graphic.get("icon_mover_kind") or "").strip().lower()
    if mover_kind and mover_kind not in ICON_MOVER_KINDS:
        mover_kind = ""
    content_type = str(graphic.get("content_type") or "").strip().lower()
    if not content_type:
        content_type = VISUALIZATION_TO_CONTENT.get(
            str(graphic.get("visualization_type") or ""), "discovery")
    if explicit == "icon_mover":
        # Mover only: resolve the content table, then force the mover on.
        # The table applies it only for movement types; for a plain/data
        # story the caller records SKIPPED instead of a silent dot.
        style, source = _resolve_content_style(content_type, mover_kind)
        if style.get("icon_mover"):
            return style, source + "+explicit icon_mover"
        return style, source + "+icon_mover ignored (not a movement story)"
    if explicit:
        fields = EXPLICIT_ROUTE_STYLES.get(explicit)
        if fields is None:
            style, source = _resolve_content_style(content_type, mover_kind)
            return style, source + f" (unknown explicit route_style {explicit!r})"
        style = dict(fields)
        style.update({"content_type": content_type, "icon_mover": None,
                      "reveal_seconds": 3.0})
        return style, f"explicit:{explicit}"
    return _resolve_content_style(content_type, mover_kind)


def _resolve_content_style(content_type: str, mover_kind: str) -> tuple[dict[str, Any], str]:
    if _CONTENT_RULES_AVAILABLE and _content_resolve_route_style is not None:
        style = _content_resolve_route_style(
            content_type, {"mover_kind": mover_kind} if mover_kind else None)
        return dict(style), ("content_table:" + str(style.get("content_type"))
                             + (" (fallback)" if style.get("fallback") else ""))
    fallback = _FALLBACK_ROUTE_STYLES.get(content_type) or _FALLBACK_ROUTE_STYLES["discovery"]
    style = dict(fallback)
    style["content_type"] = content_type
    if mover_kind and content_type in {"war", "transport", "flow"}:
        style["icon_mover"] = mover_kind
    return style, "fallback_table:" + content_type + " (content_visual_rules.py missing)"


# Editorial safe zones — mirrors engine/editorial_policy.py EditorialPolicy
# defaults (top 15%, bottom 20%, sides 10%). The Wave-2 smart-layout engine
# owns the live check; the compiler only emits suggestions in these bounds.
SAFE_TOP, SAFE_BOTTOM, SAFE_SIDE = 0.15, 0.20, 0.10
# Default screen band [top, height] per overlay kind, from the renderer's
# own defaults (overlay_engine.py). Used only for layout suggestions.
LAYOUT_BANDS: dict[str, tuple[float, float, int]] = {
    "kinetic_headline": (0.08, 0.14, 5),
    "headline_pop": (0.08, 0.14, 5),
    "data_callout": (0.18, 0.16, 4),
    "kinetic_text": (0.18, 0.12, 4),
    "flag_badge": (0.12, 0.10, 4),
    "reference_photo": (0.22, 0.34, 3),
    "ranking_bars": (0.75, 0.20, 3),
    "donut_chart": (0.60, 0.35, 3),
    "area_comparison": (0.29, 0.52, 3),
    "speech_bubble": (0.05, 0.14, 4),
    "keyword_box": (0.08, 0.14, 5),
    "kinetic_captions": (0.80, 0.10, 3),
    "icon_row": (0.42, 0.16, 3),
    "sticker": (0.24, 0.16, 2),
    "side_line": (0.86, 0.08, 2),
    "city_label": (0.50, 0.06, 4),
    "heatmap_ramp": (0.30, 0.40, 3),
}


def layout_constraints_for(overlays: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Emit layout suggestions (position + priority + avoid) for one shot.

    Pure suggestion data for the Wave-2 smart-layout engine: normalised
    positions clamped to the editorial safe zones, a priority per kind, and
    a `conflict` note when two time-overlapping overlays share a band —
    the lower-priority one gets a shifted suggested top. Nothing here moves
    pixels; the renderer still draws the compiled overlay as authored.
    """
    constraints: list[dict[str, Any]] = []
    placed: list[dict[str, Any]] = []
    for overlay in overlays:
        kind = str(overlay.get("type") or overlay.get("kind") or "")
        top, height, priority = LAYOUT_BANDS.get(kind, (0.18, 0.16, 3))
        position = overlay.get("position") or [0.5, top + height / 2]
        x = max(SAFE_SIDE, min(1 - SAFE_SIDE, float(position[0])))
        y = max(SAFE_TOP, min(1 - SAFE_BOTTOM, float(position[1])))
        delay = float(overlay.get("delay", 0.0))
        end = float(overlay.get("end", 1.0))
        suggestion = {"kind": kind, "target": overlay.get("title") or overlay.get("text") or "",
                      "suggested_position": [round(x, 3), round(y, 3)],
                      "suggested_top": round(top, 3),
                      "priority": int(overlay.get("layout_priority", priority)),
                      "avoid": list(overlay.get("avoid") or []),
                      "safe_zone": {"top": SAFE_TOP, "bottom": SAFE_BOTTOM, "side": SAFE_SIDE}}
        for other in placed:
            time_overlap = delay < other["end"] and end > other["delay"]
            band_overlap = abs(top - other["top"]) < (height + other["height"]) / 2
            if time_overlap and band_overlap:
                if suggestion["priority"] <= other["priority"]:
                    suggestion["suggested_top"] = round(min(1 - SAFE_BOTTOM - height,
                                                            top + height + 0.04), 3)
                    suggestion["conflict"] = (f"band overlaps {other['kind']} "
                                              f"({other['delay']:.2f}-{other['end']:.2f}); "
                                              "suggested top shifted down")
                else:
                    other["conflict"] = (f"band overlaps {kind} "
                                         f"({delay:.2f}-{end:.2f}); lower-priority item moved")
        placed.append({"kind": kind, "top": top, "height": height, "delay": delay,
                       "end": end, "priority": suggestion["priority"],
                       "conflict": None})
        constraints.append(suggestion)
    return constraints


SFX_MAP = {
    "whoosh": "whoosh_transition", "border_reveal": "whoosh_transition",
    "image_reveal": "pop_ui", "soft_pop": "pop_ui", "data_accent": "pop_ui",
    "riser": "riser_short", "impact_low": "impact_low",
    "route_trace": "route_trace", "route_pulse": "location_ping",
    "territory_reveal": "route_trace", "frontline_move": "route_trace",
    "location_ping": "location_ping",
    # VEBAY 8.5: cues added to AudioEvent, each mapped to a real file the
    # local kit generates (original_sfx_kit.GENERATORS). No cue maps to a
    # sound that does not exist.
    "vehicle_pass": "aircraft_pass_designed",
    "tank_rumble": "tank_rumble_designed",
    "explosion": "explosion_designed",
    "alert": "alert_graphic",
    "record_stop": "record_stop",
}
# Plan-level BGM gain per DirectorPlan.bgm_intensity. "restrained" keeps the
# historical -23 dB; sound.style "vary_silent" (voice + pauses only) drops
# the bed to -30 dB instead of removing the file the pipeline expects.
BGM_GAIN_DB = {"restrained": -23.0, "building": -20.0, "dramatic": -17.0}
SOUND_STYLE_BGM_GAIN_DB = {"vary_silent": -30.0, "restrained_sfx": None,
                           "full_sound_design": -20.0}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _shot_for(second: float, shots: list[dict[str, Any]], fps: int) -> dict[str, Any] | None:
    for shot in shots:
        if shot["start_frame"] / fps <= second < shot["end_frame"] / fps:
            return shot
    return shots[-1] if shots and second <= shots[-1]["end_frame"] / fps + .15 else None


def _ready_assets(research: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item.get("id")): item for item in research.get("assets", [])
            if item.get("status") == "READY" and item.get("path")}


def _photo_caption(asset: dict[str, Any], request: dict[str, Any], target: str) -> str:
    """Return concise editorial copy, never a crawler filename or page title."""
    # The director's `target` is an internal layer name and may legitimately be
    # "... visual" or "... cutaway". Viewer copy must come from the spoken
    # entity instead of leaking those production labels into final frames.
    clean = str(request.get("spoken_trigger") or "").strip()
    if not clean:
        clean = re.sub(r"\b(?:visual|photo|image|cutaway|landscape)\b", " ",
                       re.sub(r"[_-]+", " ", target), flags=re.I).strip()
    return clean.upper()[:64]


def _scaled_framing(framing: dict[str, Any], scale: float,
                    shift_x: float = 0.0, shift_y: float = 0.0) -> dict[str, float]:
    lon_mid = (float(framing["lon_min"]) + float(framing["lon_max"])) / 2 + shift_x
    lat_mid = (float(framing["lat_min"]) + float(framing["lat_max"])) / 2 + shift_y
    lon_half = (float(framing["lon_max"]) - float(framing["lon_min"])) * scale / 2
    lat_half = (float(framing["lat_max"]) - float(framing["lat_min"])) * scale / 2
    lon_min, lon_max = lon_mid - lon_half, lon_mid + lon_half
    lat_min, lat_max = lat_mid - lat_half, lat_mid + lat_half
    if lon_max > 180.0:
        lon_min -= lon_max - 180.0
        lon_max = 180.0
    if lon_min < -180.0:
        lon_max += -180.0 - lon_min
        lon_min = -180.0
    if lat_max > 90.0:
        lat_min -= lat_max - 90.0
        lat_max = 90.0
    if lat_min < -90.0:
        lat_max += -90.0 - lat_min
        lat_min = -90.0
    return {"lon_min": lon_min, "lon_max": lon_max,
            "lat_min": lat_min, "lat_max": lat_max}


def _resolve_track_anchor(anchor_to: str | None, markers: list[dict[str, Any]],
                           shot_id: str) -> dict[str, Any] | None:
    """Resolve a track anchor to a verified episode marker (label words).

    Gemini never supplies coordinates: the anchor names a marker and the
    framing is recentred on that marker's sourced lon/lat. Returns None
    when no marker matches, so the caller can SKIPPED the track event.
    """
    if not anchor_to:
        return None
    words = set(re.findall(r"\w+", unicodedata.normalize(
        "NFKD", str(anchor_to).casefold())))
    for marker in markers:
        label_words = set(re.findall(r"\w+", unicodedata.normalize(
            "NFKD", str(marker.get("label", "")).casefold())))
        if words & label_words:
            return marker
    return None


def _compile_camera_events(shot_config: dict[str, Any], actions: list[dict[str, Any]],
                           shot_duration: float, shot_start: float = 0.0,
                           markers: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Translate Gemini semantics into the map renderer's real camera fields.

    Returns one {action, status, reason} record per camera event so the
    caller can emit COMPILED/SKIPPED honestly instead of assuming success.
    VEBAY 8.5: "tilt" writes shot pitch (the nasa layer reads a single
    pitch float per shot, 2-55 deg; pitch_waypoints are also recorded for
    the Wave-2 layer that will interpolate them) — flat (0) stays the
    default. "settle" writes a dwell waypoint pair. "track" recentres the
    framing on a verified marker named by anchor_to.
    """
    markers = list(markers or [])
    # Results are recorded by original action index and returned in input
    # order, so the caller can zip them 1:1 with the plan's camera events.
    results_by_index: dict[int, dict[str, Any]] = {}
    names = {str(item.get("action", "")) for item in actions}
    # A local/regional fly-to stays on the satellite surface.  Re-entering a
    # globe between two nearby beats breaks geographic continuity and creates
    # the repetitive zoom-reset rhythm the benchmark explicitly avoids.
    globe_requested = "earth_reveal" in names or (
        "fly_to" in names and str(shot_config.get("projection", "")).lower() == "globe"
    )
    if globe_requested:
        shot_config["projection"] = "globe"
        shot_config["globe_radius_start"] = min(float(shot_config.get("globe_radius", .41)), .34)
        shot_config["globe_radius_end"] = max(float(shot_config.get("globe_radius", .41)), 1.05)
        target_lon = float(shot_config.get("center_lon", 0.0))
        target_lat = float(shot_config.get("center_lat", 20.0))
        # Start close enough to establish the destination region before the
        # fly-in; a quarter-turn start frequently showed the wrong continent.
        relative_start = target_lon - 45.0
        if relative_start < -180:
            relative_start += 360
        shot_config["center_lon_start"] = relative_start
        shot_config["center_lon_end"] = target_lon
        shot_config["center_lat_start"] = max(-45.0, min(45.0, target_lat - 18.0))
        shot_config["center_lat_end"] = target_lat
        # Reference pacing: the globe establishes geography, then gets out of
        # the way. Express the cap in seconds so long shots do not produce a
        # multi-second globe slideshow.
        transition_start_sec = 1.15 if "fly_to" in names else 1.35
        transition_end_sec = min(1.75, transition_start_sec + .42)
        shot_config["globe_to_map_start"] = min(.86, transition_start_sec / max(.1, shot_duration))
        shot_config["globe_to_map_end"] = min(.96, transition_end_sec / max(.1, shot_duration))

    # ---- tilt (pitch): independent of the framing path ----
    pitch_waypoints: list[dict[str, Any]] = list(shot_config.get("pitch_waypoints") or [])
    for index, move in enumerate(actions):
        if str(move.get("action", "")) != "tilt":
            continue
        raw_pitch = move.get("pitch")
        if raw_pitch is None:
            results_by_index[index] = {"action": "tilt", "status": "SKIPPED",
                                       "reason": "tilt requires pitch 0..55 (0 = flat)"}
            continue
        if globe_requested:
            results_by_index[index] = {"action": "tilt", "status": "SKIPPED",
                                       "reason": "tilt is flat-projection only; globe shot"}
            continue
        pitch = float(raw_pitch)
        note = ""
        if pitch == 0:
            pass  # explicit flat — allowed, clears any earlier tilt
        elif pitch < 2.0 or pitch > 55.0:
            clamped = max(2.0, min(55.0, pitch))
            note = f"pitch {pitch} clamped to renderer range 2..55 -> {clamped}"
            pitch = clamped
        at = max(0.0, min(1.0, (float(move.get("at", 0)) - shot_start)
                           / max(.001, shot_duration)))
        pitch_waypoints.append({"at": round(at, 4), "pitch": pitch,
                                "easing": str(move.get("easing", "smoothstep"))})
        shot_config["pitch"] = pitch
        results_by_index[index] = {"action": "tilt", "status": "COMPILED",
                                   "reason": note or f"pitch {pitch} (flat default is 0)"}
    if pitch_waypoints:
        shot_config["pitch_waypoints"] = sorted(pitch_waypoints, key=lambda item: item["at"])

    framing_start = dict(shot_config.get("framing_start") or {})
    framing_end = dict(shot_config.get("framing_end") or framing_start)
    if framing_start and framing_end:
        # VEBAY 8.4 edit study (P0-1): two or more framing moves in one
        # beat become a multi-keyframe camera path. Each move contributes
        # two waypoints — (at, framing before) and (at+duration, framing
        # after) — so the shot flies through several framings instead of
        # one linear lerp. Action times are absolute plan seconds and are
        # converted to shot ratios here. A single move keeps the legacy
        # behaviour (scale framing_end only). Globe shots skip waypoints:
        # the globe branch above owns that camera.
        # VEBAY 8.5: "settle" is a dwell (hold with an explicit dwell) and
        # "track" is a move recentring on a verified marker.
        framing_moves: list[tuple[int, dict[str, Any]]] = []
        for index, item in enumerate(actions):
            action = str(item.get("action", ""))
            if action in {"push_in", "pull_back", "pan", "fly_to", "hold", "settle"}:
                framing_moves.append((index, item))
            elif action == "track":
                anchor = _resolve_track_anchor(str(item.get("anchor_to") or item.get("target") or ""),
                                               markers, "")
                if anchor is None:
                    results_by_index[index] = {"action": "track", "status": "SKIPPED",
                                               "reason": "track anchor_to matches no verified marker; "
                                                         "freehand coordinates are forbidden"}
                else:
                    move = dict(item)
                    move["_anchor"] = anchor
                    framing_moves.append((index, move))
        if globe_requested:
            framing_moves = []
        if len(framing_moves) >= 2:
            waypoints: list[dict[str, Any]] = []
            current = dict(framing_start)
            for move_index, move in framing_moves:
                action = str(move.get("action", ""))
                easing = str(move.get("easing", "smoothstep"))
                at = max(0.0, min(1.0, (float(move.get("at", 0)) - shot_start)
                                   / max(.001, shot_duration)))
                duration = max(0.0, min(1.0, float(move.get("duration", 0))
                                        / max(.001, shot_duration)))
                end_at = max(at, min(1.0, at + duration))
                if action in {"hold", "settle"}:
                    dwell = float(move.get("dwell", 0) or 0)
                    hold_end = max(end_at, min(1.0, at + dwell / max(.001, shot_duration))) \
                        if dwell > 0 else end_at
                    waypoints.append({"at": at, "framing": dict(current), "easing": easing})
                    waypoints.append({"at": hold_end, "framing": dict(current),
                                      "easing": easing, **({"dwell": dwell} if dwell > 0 else {})})
                    results_by_index[move_index] = {
                        "action": action, "status": "COMPILED",
                        "reason": (f"dwell {dwell}s" if dwell > 0 else
                                   f"hold {duration * shot_duration:.2f}s")}
                    continue
                if action == "push_in":
                    nxt = _scaled_framing(current, .82)
                elif action == "pull_back":
                    nxt = _scaled_framing(current, 1.35)
                elif action == "pan":
                    width = float(current["lon_max"]) - float(current["lon_min"])
                    nxt = _scaled_framing(current, .94, width * .28)
                elif action == "track":
                    anchor = move["_anchor"]
                    lon_span = float(current["lon_max"]) - float(current["lon_min"])
                    lat_span = float(current["lat_max"]) - float(current["lat_min"])
                    lon_c, lat_c = float(anchor["lon"]), float(anchor["lat"])
                    nxt = {"lon_min": max(-180.0, lon_c - lon_span / 2),
                           "lon_max": min(180.0, lon_c + lon_span / 2),
                           "lat_min": max(-90.0, lat_c - lat_span / 2),
                           "lat_max": min(90.0, lat_c + lat_span / 2)}
                else:  # fly_to
                    nxt = _scaled_framing(current, .76)
                waypoints.append({"at": at, "framing": dict(current), "easing": easing})
                waypoints.append({"at": end_at, "framing": nxt, "easing": easing})
                current = nxt
                results_by_index[move_index] = {"action": action, "status": "COMPILED", "reason": ""}
            shot_config["framing_waypoints"] = waypoints
            shot_config["framing_end"] = dict(current)
            # Non-framing actions (earth_reveal/match_cut) still need a record each.
            for index, move in enumerate(actions):
                action = str(move.get("action", ""))
                if action in {"earth_reveal", "match_cut"} and index not in results_by_index:
                    results_by_index[index] = {"action": action, "status": "COMPILED", "reason": ""}
            return [results_by_index.get(index, {"action": str(actions[index].get("action", "")),
                                                 "status": "COMPILED", "reason": ""})
                    for index in range(len(actions))]
        if len(framing_moves) == 1:
            move_index, move = framing_moves[0]
            action = str(move.get("action", ""))
            at = max(0.0, min(1.0, (float(move.get("at", 0)) - shot_start)
                               / max(.001, shot_duration)))
            duration = max(0.0, min(1.0, float(move.get("duration", 0))
                                    / max(.001, shot_duration)))
            if action in {"hold", "settle"}:
                dwell = float(move.get("dwell", 0) or 0)
                hold_end = max(at + duration, min(1.0, at + dwell / max(.001, shot_duration))) \
                    if dwell > 0 else min(1.0, at + duration)
                shot_config["framing_waypoints"] = [
                    {"at": at, "framing": dict(framing_start),
                     "easing": str(move.get("easing", "smoothstep"))},
                    {"at": hold_end, "framing": dict(framing_start),
                     "easing": str(move.get("easing", "smoothstep")),
                     **({"dwell": dwell} if dwell > 0 else {})}]
                results_by_index[move_index] = {"action": action, "status": "COMPILED",
                                                "reason": f"dwell {dwell}s" if dwell > 0 else "hold"}
            elif action == "track":
                anchor = move["_anchor"]
                lon_span = float(framing_end["lon_max"]) - float(framing_end["lon_min"])
                lat_span = float(framing_end["lat_max"]) - float(framing_end["lat_min"])
                lon_c, lat_c = float(anchor["lon"]), float(anchor["lat"])
                shot_config["framing_end"] = {
                    "lon_min": max(-180.0, lon_c - lon_span / 2),
                    "lon_max": min(180.0, lon_c + lon_span / 2),
                    "lat_min": max(-90.0, lat_c - lat_span / 2),
                    "lat_max": min(90.0, lat_c + lat_span / 2)}
                results_by_index[move_index] = {"action": action, "status": "COMPILED",
                                                "reason": f"centred on marker {anchor.get('label')}"}
            elif action == "push_in":
                shot_config["framing_end"] = _scaled_framing(framing_end, .82)
                results_by_index[move_index] = {"action": action, "status": "COMPILED", "reason": ""}
            elif action == "pull_back":
                shot_config["framing_end"] = _scaled_framing(framing_end, 1.35)
                results_by_index[move_index] = {"action": action, "status": "COMPILED", "reason": ""}
            elif action == "pan":
                width = float(framing_start["lon_max"]) - float(framing_start["lon_min"])
                shot_config["framing_end"] = _scaled_framing(framing_end, .94, width * .28)
                results_by_index[move_index] = {"action": action, "status": "COMPILED", "reason": ""}
            elif action == "fly_to":
                shot_config["framing_end"] = _scaled_framing(framing_end, .76)
                results_by_index[move_index] = {"action": action, "status": "COMPILED", "reason": ""}
        else:
            if "push_in" in names:
                shot_config["framing_end"] = _scaled_framing(framing_end, .82)
            elif "pull_back" in names:
                shot_config["framing_end"] = _scaled_framing(framing_end, 1.35)
            elif "pan" in names:
                width = float(framing_start["lon_max"]) - float(framing_start["lon_min"])
                shot_config["framing_end"] = _scaled_framing(framing_end, .94, width * .28)
            elif "fly_to" in names:
                shot_config["framing_end"] = _scaled_framing(framing_end, .76)
    for index, move in enumerate(actions):
        action = str(move.get("action", ""))
        if action in {"earth_reveal", "match_cut"} and index not in results_by_index:
            results_by_index[index] = {"action": action, "status": "COMPILED", "reason": ""}
    return [results_by_index.get(index, {"action": str(actions[index].get("action", "")),
                                         "status": "COMPILED", "reason": ""})
            for index in range(len(actions))]


def _stagger_photo_after_marker(base: dict[str, Any], marker_at: float | None,
                                shot_start: float, shot_duration: float) -> dict[str, Any]:
    """Reserve a readable pin beat before its evidence photo expands.

    The pin needs time for halo -> anchor -> connector -> label.  Preserve the
    authored photo hold where possible, then fit it inside the shot.
    """
    if marker_at is None:
        return base
    current_delay = float(base["delay"])
    hold = max(.18, float(base["end"]) - current_delay)
    # Shorts need a readable pin, not a long empty map hold. Complete
    # halo -> anchor -> connector in roughly 0.75-0.85 s, then let the
    # evidence image become principal picture.
    desired_delay = (float(marker_at) - shot_start + min(.85, shot_duration * .20)) / max(.001, shot_duration)
    if desired_delay <= current_delay:
        return base
    result = dict(base)
    result["delay"] = min(.76, desired_delay)
    result["end"] = min(.98, max(result["delay"] + .22, result["delay"] + hold))
    return result


def compile_director_plan(episode: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    director_path = episode / "ai" / "director_plan.json"
    research_path = episode / "ai" / "research_report.json"
    if not director_path.is_file():
        raise FileNotFoundError("ai/director_plan.json missing before animation compilation")
    if not research_path.is_file():
        raise FileNotFoundError("ai/research_report.json missing before animation compilation")
    director = json.loads(director_path.read_text(encoding="utf-8"))
    research = json.loads(research_path.read_text(encoding="utf-8"))
    if director.get("provider") != "gemini" or director.get("fallback_used") is not False:
        raise ValueError("animation compiler requires a real non-fallback Gemini plan")

    config_path = episode / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    direction_path = episode / "generated" / "gemini" / "map_direction_analysis.json"
    direction = json.loads(direction_path.read_text(encoding="utf-8")) if direction_path.is_file() else {}
    base_camera_shots = dict(direction.get("shots") or {})
    overlays: dict[str, list[dict[str, Any]]] = {shot["id"]: [] for shot in timeline["shots"]}
    shot_sfx: dict[str, list[str]] = {shot["id"]: [] for shot in timeline["shots"]}
    # VEBAY 8.5 sound plan: per-shot resolved cues (kit file + offset +
    # volume) for the audio engine to execute. No cue is invented here.
    sound_plan: dict[str, list[dict[str, Any]]] = {}
    editorial: dict[str, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []
    assets = _ready_assets(research)
    requests = {item["id"]: item for item in director["plan"].get("asset_requests", [])}
    map_layer = config.setdefault("scene", {}).setdefault("map_layer", {})
    map_layer["renderer"] = "SATELLITE_TILE_MAP"
    imagery_decisions = list(director["plan"].get("imagery_decisions") or [])
    imagery_config = map_layer.setdefault("imagery", {})
    imagery_config.setdefault("provider", "auto")
    imagery_config["gemini_decisions"] = imagery_decisions
    imagery_config["policy"] = "local_registry_verifies_provider_metadata_and_blocks_overzoom"
    if imagery_config.get("provider") == "auto" and imagery_decisions:
        from .imagery_providers import resolve_provider
        for decision in imagery_decisions:
            candidate = str(decision.get("recommended_provider_id", ""))
            scale = str(decision.get("desired_visual_scale", "regional"))
            try:
                resolution = resolve_provider(visual_scale=scale, requested_provider=candidate)
            except ValueError:
                continue
            if resolution["status"] == "READY":
                imagery_config["provider"] = candidate
                imagery_config["selected_from_beat"] = decision.get("beat_id")
                break
    map_layer["grade"] = {"saturation": 1.02, "contrast": 1.06,
                          "brightness": 1.09, "shadow_gamma": .82}
    authored_map_layer = timeline.get("scene", {}).get("map_layer", {})
    for key in ("markers", "routes", "measurements", "countries", "front_lines",
                "control_zones", "territory_spreads", "events", "military_assets",
                "effect_data_audit"):
        if key not in map_layer and key in authored_map_layer:
            map_layer[key] = json.loads(json.dumps(authored_map_layer[key]))
    fps = int(timeline["fps"])
    photo_assets = [item for identifier, item in assets.items()
                    if requests.get(identifier, {}).get("kind") in {"historical_photo", "documentary_photo"}]
    flag_assets = [item for identifier, item in assets.items()
                   if requests.get(identifier, {}).get("kind") == "flag"]
    photo_layout_index = 0

    def country_style(target: str, shot_id: str, delay: float, end: float,
                      *, flag: dict[str, Any] | None = None) -> dict[str, Any]:
        name = re.sub(r"\b(?:boundary|border|territory|country|national flag)\b", " ",
                      target, flags=re.I)
        name = " ".join(name.split()).strip() or target
        countries = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("countries", [])
        item = next((entry for entry in countries
                     if str(entry.get("name", "")).casefold() == name.casefold()), None)
        if item is None:
            hue = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:6], 16)
            color = [70 + (hue >> 16) % 110, 90 + (hue >> 8) % 120, 90 + hue % 120]
            item = {"name": name, "color": color, "alpha": 74,
                    "border_color": [255, 236, 172], "border_alpha": 245,
                    "border_width": 4, "visible_shots": [shot_id],
                    "focus_dim_alpha": 30,
                    "reveal_shot": shot_id, "reveal_start": delay, "reveal_end": end}
            countries.append(item)
        elif shot_id not in item.setdefault("visible_shots", []):
            item["visible_shots"].append(shot_id)
        item.setdefault("focus_dim_alpha", 30)
        if flag:
            item.update({"flag_path": flag["path"], "flag_sha256": flag.get("sha256"),
                         "flag_license": flag.get("license"), "flag_source_url": flag.get("page_url"),
                         "flag_alpha": 176, "flag_scale_mode": "fill"})
        return item

    def event(kind: str, beat_id: str, shot_id: str | None, payload: dict[str, Any],
              status: str, reason: str = "") -> None:
        events.append({
            "id": f"{beat_id}_{kind}_{len(events)+1:03d}", "kind": kind,
            "beat_id": beat_id, "shot_id": shot_id, "payload": payload,
            "status": status, "reason": reason,
        })

    def sourced_geometry(layer_name: str, graphic: dict[str, Any], shot_id: str) -> dict | None:
        """Resolve a Gemini request to existing verified map geometry only."""
        candidates = list(map_layer.get(layer_name) or [])
        geometry_id = str(graphic.get("geometry_id") or "").strip()
        if geometry_id:
            return next((item for item in candidates if str(item.get("id")) == geometry_id), None)
        target_words = set(re.findall(r"[a-z0-9]+", unicodedata.normalize(
            "NFKD", str(graphic.get("target", "")).casefold())))
        visible = [item for item in candidates if
                   not item.get("visible_shots") or shot_id in item.get("visible_shots", [])]
        scored = []
        for item in visible:
            haystack = " ".join(str(item.get(key, "")) for key in
                                ("id", "label", "type", "start_label", "end_label"))
            words = set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", haystack.casefold())))
            scored.append((len(target_words & words), item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        if scored and scored[0][0] > 0:
            return scored[0][1]
        return visible[0] if len(visible) == 1 else None

    for beat in director["plan"]["beats"]:
        beat_id = beat["id"]
        shot = _shot_for(float(beat["start"]), timeline["shots"], fps)
        if not shot:
            event("beat", beat_id, None, beat, "FAILED", "beat does not map to a compiled shot")
            continue
        shot_id = shot["id"]
        span = max(.001, (shot["end_frame"] - shot["start_frame"]) / fps)
        shot_start = shot["start_frame"] / fps
        camera_actions = []
        for camera in beat.get("camera", []):
            camera_actions.append(camera)
        # Beat-level transition (StoryBeat.transition); a "transition"
        # graphic inside the beat overrides it (see the graphics loop).
        beat_transition = str(beat.get("transition") or "match_cut")
        if camera_actions:
            shot_config = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("shots", {}).setdefault(shot_id, {})
            # Rebase on Gemini's immutable camera analysis on every compile.
            # Without this, repeated Generate clicks compound push-in scaling.
            if shot_id in base_camera_shots:
                shot_config.clear()
                shot_config.update(json.loads(json.dumps(base_camera_shots[shot_id])))
            shot_config["director_camera_events"] = camera_actions
            camera_results = _compile_camera_events(
                shot_config, camera_actions, span, shot_start,
                markers=list(map_layer.get("markers") or []))
            seen_camera = set()
            for camera, result in zip(camera_actions, camera_results):
                # _compile_camera_events returns one record per action, in
                # order, except SKIPPED tracks (which still return a record)
                # — zip is aligned because every action yields one record.
                seen_camera.add(str(camera.get("action", "")))
                event("camera", beat_id, shot_id, camera,
                      result["status"], result.get("reason", ""))
            for camera in camera_actions:
                if str(camera.get("action", "")) not in seen_camera:
                    event("camera", beat_id, shot_id, camera, "COMPILED")

        beat_graphics = list(beat.get("graphics", []))
        beat_has_photo = any(item.get("kind") == "photo_popup" for item in beat_graphics)
        marker_times = [float(item["at"]) for item in beat_graphics if item.get("kind") == "marker"]
        marker_at = min(marker_times) if marker_times else None
        for graphic in beat_graphics:
            kind = graphic["kind"]
            delay = max(0.0, min(.88, (float(graphic["at"]) - shot_start) / span))
            end = max(delay + .08, min(.98, (float(graphic["at"]) +
                                             float(graphic["duration"]) - shot_start) / span))
            base = {"delay": delay, "end": end,
                    "reveal": max(.06, min(.32, float(graphic["duration"]) / span * .24)),
                    "easing": graphic.get("easing", "smoothstep"),
                    "mask": graphic.get("mask", "none"),
                    "stagger": float(graphic.get("stagger", 0.0))}
            if kind in {"kinetic_text", "data_callout", "timeline"}:
                overlays[shot_id].append({"type": ("data_callout" if kind == "data_callout" else "kinetic_popup"),
                                          "text": graphic["target"],
                                          "style": graphic["style"],
                                          "contrast_boost": kind == "data_callout", **base})
                normalized_target = "".join(char for char in unicodedata.normalize(
                    "NFKD", str(graphic["target"]).casefold()) if not unicodedata.combining(char))
                target_words = set(re.findall(r"\w+", normalized_target))
                configured_markers = (config.setdefault("scene", {}).setdefault("map_layer", {})
                                      .get("markers") or [])
                for marker in configured_markers:
                    visible = marker.get("visible_shots") or marker.get("visible_in_shots") or []
                    label = str(marker.get("label") or "").strip()
                    normalized_label = "".join(char for char in unicodedata.normalize(
                        "NFKD", label.casefold()) if not unicodedata.combining(char))
                    label_words = set(re.findall(r"\w+", normalized_label))
                    if label and (not visible or shot_id in visible) and label_words & target_words:
                        marker.setdefault("source_label", label)
                        marker["label"] = ""
                event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "kinetic_headline":
                # Renderer modes: "stagger" (default) | "pop" (whole block
                # <=0.15s) | "mask". keyword_box draws the solid Vary box
                # behind the exact phrase when keywords are given.
                headline = str(graphic.get("title") or graphic.get("label") or
                               graphic["target"]).strip()
                mode = str(graphic.get("headline_mode", "") or "stagger").lower()
                if mode not in {"pop", "stagger", "mask"}:
                    mode = "stagger"
                overlay = {"type": "kinetic_headline",
                           "text": headline, "mode": mode,
                           "accent_words": [max(0, len(headline.split()) - 1)],
                           **base}
                keywords = [str(item).strip() for item in (graphic.get("keywords") or [])
                            if str(item).strip()]
                if keywords:
                    overlay["keyword_box"] = keywords
                    overlay["keyword_box_color"] = str(graphic.get("keyword_color") or "red")
                overlays[shot_id].append(overlay)
                event(kind, beat_id, shot_id, {**graphic, "mode": mode}, "COMPILED")
            elif kind == "headline_pop":
                # VEBAY 8.5 P1-7, renderer landed by the sibling worker:
                # kinetic_headline mode="pop" (whole block <=0.15s) with
                # optional keyword_box (solid colour behind the phrase).
                text = str(graphic.get("title") or graphic.get("label") or
                           graphic["target"]).strip()
                if not text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "headline_pop requires headline text (title/label/target)")
                else:
                    overlay = {"type": "kinetic_headline", "text": text,
                               "mode": "pop",
                               "accent_words": [max(0, len(text.split()) - 1)],
                               **base}
                    keywords = [str(item).strip() for item in (graphic.get("keywords") or [])
                                if str(item).strip()]
                    if keywords:
                        overlay["keyword_box"] = keywords
                        overlay["keyword_box_color"] = str(
                            graphic.get("keyword_color") or "red")
                    overlays[shot_id].append(overlay)
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "kinetic_headline",
                           "mode": "pop"}, "COMPILED")
            elif kind == "keyword_box":
                # Same renderer primitive as headline_pop, but the keyword
                # highlight on its own headline text (stagger unless the
                # graphic asks for pop).
                text = str(graphic.get("title") or graphic.get("label") or
                           graphic["target"]).strip()
                keywords = [str(item).strip() for item in (graphic.get("keywords") or [])
                            if str(item).strip()]
                if not text or not keywords:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "keyword_box requires headline text and a non-empty keywords list")
                else:
                    overlays[shot_id].append({
                        "type": "kinetic_headline", "text": text,
                        "mode": "pop" if str(graphic.get("headline_mode", "")) == "pop"
                                else "stagger",
                        "keyword_box": keywords,
                        "keyword_box_color": str(graphic.get("keyword_color") or "red"),
                        **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "kinetic_headline"}, "COMPILED")
            elif kind == "kinetic_captions":
                # Renderer plays back word timings already in the timeline
                # (viral_captions.align_words output: [{text, t0, t1}],
                # shot-relative seconds). Without words it draws nothing,
                # so a wordless request is SKIPPED, never an empty overlay.
                raw_words = graphic.get("words") or []
                words = []
                for word in raw_words:
                    text = str(word.get("text", "")).strip() if isinstance(word, dict) else ""
                    if not text or not isinstance(word, dict):
                        continue
                    try:
                        t0 = float(word.get("t0", word.get("start")))
                        t1 = float(word.get("t1", word.get("end")))
                    except (TypeError, ValueError):
                        continue
                    if t1 > t0 >= 0:
                        words.append({"text": text, "t0": t0, "t1": t1})
                if not words:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "kinetic_captions requires words [{text, t0, t1}] "
                          "(viral_captions.align_words output); none supplied")
                else:
                    position = graphic.get("position") or []
                    overlays[shot_id].append({
                        "type": "kinetic_captions", "words": words,
                        "top": float(position[1]) if len(position) >= 2 else .80,
                        **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "kinetic_captions",
                           "word_count": len(words)}, "COMPILED")
            elif kind == "speech_bubble":
                text = str(graphic.get("title") or graphic.get("label") or
                           graphic["target"]).strip()
                if not text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "speech_bubble requires text (title/label/target)")
                else:
                    variant = str(graphic.get("variant") or "navy").lower()
                    if variant not in {"navy", "brown"}:
                        variant = "navy"
                    position = graphic.get("position") or []
                    overlays[shot_id].append({
                        "type": "speech_bubble", "text": text, "variant": variant,
                        "top": float(position[1]) if len(position) >= 2 else .06,
                        **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "speech_bubble",
                           "variant": variant}, "COMPILED")
            elif kind == "sticker":
                # Renderer sticker: episode-relative transparent PNG +
                # REQUIRED license string (raises at render without one).
                requested_id = str(graphic.get("asset_id") or "").strip()
                asset = assets.get(requested_id) if requested_id else None
                if asset and requests.get(requested_id, {}).get("kind") not in {
                        "historical_photo", "documentary_photo"}:
                    asset = None
                license_text = str((asset or {}).get("license") or "").strip()
                if asset is None:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "sticker needs a READY image asset_id "
                          "(documentary_photo / historical_photo)")
                elif not license_text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "sticker asset has no license provenance; the renderer "
                          "refuses unattributed stickers")
                else:
                    position = graphic.get("position") or [.5, .24]
                    size = graphic.get("size") or [.16, .16]
                    overlays[shot_id].append({
                        "type": "sticker", "path": asset["path"],
                        "asset_id": asset.get("id"), "license": license_text,
                        "credit": asset.get("creator") or "",
                        "x": float(position[0]), "y": float(position[1]),
                        "width_ratio": float(size[0]), **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "sticker", "asset_path": asset["path"]},
                          "COMPILED")
            elif kind == "icon_row":
                # Built-in vector glyphs only: person | bag | box |
                # soldier | dot | star. The director's `icon` name maps
                # here; an unknown name is SKIPPED, never guessed.
                shape_aliases = {"money_bag": "bag", "moneybag": "bag", "money": "bag",
                                 "person": "person", "people": "person",
                                 "soldier": "soldier", "box": "box", "crate": "box",
                                 "dot": "dot", "star": "star", "bag": "bag"}
                shape = shape_aliases.get(str(graphic.get("icon") or "").strip().lower(), "")
                count = graphic.get("count")
                if not shape:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "icon_row icon must be one of person|bag|box|soldier|dot|star "
                          "(aliases: money_bag, people, crate)")
                elif not count or int(count) < 1:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "icon_row requires count >= 1")
                else:
                    position = graphic.get("position") or []
                    overlays[shot_id].append({
                        "type": "icon_row", "shape": shape, "count": int(count),
                        "label": str(graphic.get("label") or graphic.get("title") or ""),
                        "top": float(position[1]) if len(position) >= 2 else .42,
                        **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "icon_row", "shape": shape}, "COMPILED")
            elif kind == "heatmap_ramp":
                # Renderer: country-layer style heatmap_ramp=True, fill
                # colour travels yellow -> orange -> red with the fill
                # reveal (fixed ramp in map_renderer._heatmap_color). A
                # custom `ramp` list is noted, not applied — the renderer
                # has one ramp.
                style = country_style(str(graphic["target"]), shot_id, delay, end)
                style["heatmap_ramp"] = True
                style["fill_reveal"] = True
                style["border_reveal"] = True
                note = ""
                if graphic.get("ramp"):
                    note = ("custom ramp ignored: renderer ramp is fixed "
                            "yellow->orange->red")
                event(kind, beat_id, shot_id,
                      {**graphic, "country": style["name"],
                       **({"note": note} if note else {})}, "COMPILED")
            elif kind == "side_line":
                text = str(graphic.get("title") or graphic.get("label") or
                           graphic["target"]).strip()
                if not text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "side_line requires text (title/label/target)")
                else:
                    position = graphic.get("position") or []
                    overlays[shot_id].append({
                        "type": "side_line", "text": text,
                        "top": float(position[1]) if len(position) >= 2 else .86,
                        **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "city_label":
                text = str(graphic.get("title") or graphic.get("label") or
                           graphic["target"]).strip()
                if not text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "city_label requires a city/place name")
                else:
                    # Map-pinned when anchor_to names a verified marker
                    # (projected through the shot framing like photo_popup);
                    # otherwise the authored normalised position.
                    anchor_x, anchor_y = .5, .5
                    anchor = _resolve_track_anchor(
                        str(graphic.get("anchor_to") or ""), list(map_layer.get("markers") or []), shot_id)
                    shot_map_config = (config.get("scene", {}).get("map_layer", {})
                                       .get("shots", {}).get(shot_id, {}))
                    framing = (shot_map_config.get("framing_end")
                               or shot_map_config.get("framing_start") or {})
                    if anchor and all(key in framing for key in
                                      ("lon_min", "lon_max", "lat_min", "lat_max")):
                        lon_span = max(.001, float(framing["lon_max"]) - float(framing["lon_min"]))
                        lat_span = max(.001, float(framing["lat_max"]) - float(framing["lat_min"]))
                        anchor_x = (float(anchor["lon"]) - float(framing["lon_min"])) / lon_span
                        anchor_y = (float(framing["lat_max"]) - float(anchor["lat"])) / lat_span
                    elif graphic.get("position"):
                        anchor_x, anchor_y = (float(graphic["position"][0]),
                                              float(graphic["position"][1]))
                    overlays[shot_id].append({
                        "type": "city_label", "text": text,
                        "x": max(.05, min(.95, anchor_x)),
                        "y": max(.05, min(.95, anchor_y)),
                        "pin": True, **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "chart":
                # Chart selection: Gemini picks donut (share) or ranking_bars
                # (ranked comparison); both renderers exist (TEST D / P0-4).
                chart_kind = str(graphic.get("chart_kind") or "").strip()
                items = list(graphic.get("items") or [])
                if chart_kind not in {"donut", "ranking_bars"}:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "chart requires chart_kind donut|ranking_bars")
                elif len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "chart requires exactly two positive authored values")
                else:
                    overlay_type = "donut_chart" if chart_kind == "donut" else "ranking_bars"
                    overlays[shot_id].append({"type": overlay_type,
                                              "title": graphic.get("title") or graphic["target"],
                                              "items": items, **base})
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": overlay_type}, "COMPILED")
            elif kind == "transition":
                requested = str(graphic.get("transition") or graphic.get("target") or "").strip()
                allowed = {"match_cut", "fade_to_map", "zoom_through", "wipe", "iris", "hold", "none"}
                if requested not in allowed:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          f"transition must be one of {sorted(allowed)}")
                else:
                    beat_transition = requested
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "area_comparison":
                items = list(graphic.get("items") or [])
                if len(items) != 2:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "area comparison requires exactly two positive authored values")
                else:
                    overlays[shot_id].append({"type": "area_comparison",
                                              "title": graphic.get("title") or graphic["target"],
                                              "ratio_label": graphic.get("ratio_label") or "",
                                              "items": items, **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind in {"ranking_bars", "donut_chart"}:
                # VEBAY 8.4 edit study (P0-4): the renderer has ranking_bars
                # (TEST D) and donut_chart; the compiler could not emit
                # either. Same two-item ComparisonItem shape as
                # area_comparison; invalid items are SKIPPED, never invented.
                items = list(graphic.get("items") or [])
                if len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          f"{kind} requires exactly two positive authored values")
                else:
                    overlays[shot_id].append({"type": kind,
                                              "title": graphic.get("title") or graphic["target"],
                                              "items": items, **base})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind == "photo_popup":
                base = _stagger_photo_after_marker(base, marker_at, shot_start, span)
                requested_id = str(graphic.get("asset_id") or "").strip()
                asset = assets.get(requested_id) if requested_id else None
                if asset and requests.get(requested_id, {}).get("kind") not in {"historical_photo", "documentary_photo"}:
                    asset = None
                if asset is None and photo_assets:
                    target_words = set(re.findall(r"\w+", str(graphic.get("target", "")).casefold()))
                    asset = max(photo_assets, key=lambda item: len(target_words & set(re.findall(
                        r"\w+", " ".join(str(item.get(key, "")) for key in ("id", "title", "query")).casefold()))))
                if asset in photo_assets:
                    photo_assets.remove(asset)
                if asset:
                    shot_map_config = (config.get("scene", {}).get("map_layer", {})
                                       .get("shots", {}).get(shot_id, {}))
                    if str(shot_map_config.get("projection", "")) == "globe":
                        base["delay"] = max(base["delay"],
                                            float(shot_map_config.get("globe_to_map_start", .68)) + .04)
                        base["end"] = max(base["end"], min(.99, base["delay"] + .22))
                    base["end"] = min(.99, max(base["end"],
                                               base["delay"] + min(.46, 2.65 / span)))
                    request = requests.get(str(asset.get("id")), {})
                    source_width = float(asset.get("width") or 0)
                    source_height = float(asset.get("height") or 0)
                    canvas_ratio = float(timeline.get("width", 1080)) / float(timeline.get("height", 1920))
                    card_height = (.86 * canvas_ratio * source_height / source_width
                                   if source_width > 0 and source_height > 0 else .32)
                    caption = (str(graphic.get("title") or graphic.get("label") or "").strip()
                               or _photo_caption(asset, request, str(graphic["target"])))
                    normalized_photo_target = set(re.findall(r"\w+", unicodedata.normalize(
                        "NFKD", str(graphic["target"]).casefold())))
                    photo_anchor_marker = None
                    for marker in map_layer.get("markers") or []:
                        marker_words = set(re.findall(r"\w+", unicodedata.normalize(
                            "NFKD", str(marker.get("label", "")).casefold())))
                        if shot_id in (marker.get("visible_shots") or []) and marker_words & normalized_photo_target:
                            marker["label_hide_after"] = base["delay"]
                            photo_anchor_marker = marker
                    selection = dict(asset.get("selection") or {})
                    requested_presentation = str(graphic.get("presentation") or "map_layer")
                    if requested_presentation == "map_layer":
                        requested_presentation = str(selection.get("presentation") or "marker_expansion")
                    if requested_presentation in {"map_layer", "marker_expansion", "full_bleed_cutaway"}:
                        requested_presentation = "side_card"
                    anchor_x = float(graphic["position"][0]) if graphic.get("position") else .5
                    anchor_y = float(graphic["position"][1]) if graphic.get("position") else .5
                    has_geo_anchor = False
                    if photo_anchor_marker:
                        framing = shot_map_config.get("framing_end") or shot_map_config.get("framing_start") or {}
                        if all(key in framing for key in ("lon_min", "lon_max", "lat_min", "lat_max")):
                            lon_span = max(.001, float(framing["lon_max"]) - float(framing["lon_min"]))
                            lat_span = max(.001, float(framing["lat_max"]) - float(framing["lat_min"]))
                            anchor_x = (float(photo_anchor_marker["lon"]) - float(framing["lon_min"])) / lon_span
                            anchor_y = (float(framing["lat_max"]) - float(photo_anchor_marker["lat"])) / lat_span
                            anchor_x = max(.12, min(.88, anchor_x))
                            anchor_y = max(.12, min(.88, anchor_y))
                            has_geo_anchor = True
                    layout = photo_layout_index % 2
                    photo_layout_index += 1
                    overlays[shot_id].append({
                        "type": "reference_photo", "path": asset["path"],
                        "asset_id": asset.get("id"),
                        "caption": caption,
                        "credit": asset.get("creator") or asset.get("license") or "",
                        "draw_credit": False, "width": (.82 if layout == 0 else .64),
                        "height": (.34 if layout == 0 else max(.22, min(.30, card_height))),
                        "fit_mode": "cover",
                        "presentation": ("split_screen_top" if layout == 0 else "side_card"),
                        "transition_out": graphic.get("transition_out", "fade_to_map"),
                        "anchor_to": graphic.get("anchor_to"),
                        "crop_anchor": selection.get("crop_anchor", [.5, .5]),
                        "motion_model": ("geographic_parallax" if photo_anchor_marker
                                         else "documentary_parallax"),
                        "reveal_style": graphic.get("style", "fade"),
                        "x": (.5 if layout == 0 else .66),
                        "y": (.22 if layout == 0 else .43),
                        # Preserve the geographic origin even when evidence is
                        # presented as a phone-safe card.  The renderer uses it
                        # for a trim-path connector and location pulse, making
                        # the photo read as evidence for the map—not a random
                        # slideshow insert.
                        **({"source_x": anchor_x, "source_y": anchor_y,
                            "geographic_connector": True} if has_geo_anchor else {}),
                        **({"width": float(graphic["size"][0]),
                            "height": float(graphic["size"][1])} if graphic.get("size") else {}),
                        **{**base, "reveal": max(.24, base["reveal"])},
                    })
                    event(kind, beat_id, shot_id, {**graphic, "asset_path": asset["path"]}, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED", "no verified researched photo resolved")
            elif kind in {"border_trace", "territory_fill", "flag_territory"}:
                requested_id = str(graphic.get("asset_id") or "").strip()
                flag = assets.get(requested_id) if kind == "flag_territory" and requested_id else None
                if flag and requests.get(requested_id, {}).get("kind") != "flag":
                    flag = None
                if flag is None and kind == "flag_territory" and flag_assets:
                    flag = flag_assets[0]
                if flag in flag_assets:
                    flag_assets.remove(flag)
                visible_markers = [marker for marker in map_layer.get("markers") or []
                                   if shot_id in (marker.get("visible_shots") or [])]
                if kind == "territory_fill" and len(visible_markers) >= 2:
                    span = max(.08, end - delay)
                    for marker_index, marker in enumerate(visible_markers):
                        marker["reveal_shot"] = shot_id
                        marker["reveal_start"] = min(.82, delay + span * marker_index /
                                                     max(2, len(visible_markers) + 1))
                        marker["reveal_end"] = min(.96, marker["reveal_start"] + .16)
                        marker["director_reveal_assigned"] = True
                    event(kind, beat_id, shot_id,
                          {**graphic, "compiled_as": "staggered_named_location_sequence",
                           "marker_count": len(visible_markers)}, "COMPILED")
                    continue
                style = country_style(str(graphic["target"]), shot_id, delay, end, flag=flag)
                style["border_reveal"] = kind in {"border_trace", "flag_territory"}
                style["fill_reveal"] = kind in {"territory_fill", "flag_territory"}
                if kind == "flag_territory" and not flag:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "no verified flag asset; sourced boundary highlight still compiled")
                else:
                    if kind == "flag_territory" and flag:
                        badge_label = str(graphic.get("label") or graphic.get("country") or
                                          style["name"]).strip().upper()
                        overlays[shot_id].append({
                            "type": "flag_badge", "path": flag["path"],
                            "asset_id": flag.get("id"), "label": badge_label,
                            "x": .5, "y": .12, "width": .23,
                            "delay": max(.02, delay - .05), "end": min(.98, end + .20),
                            "reveal": .18, "easing": "back",
                        })
                    event(kind, beat_id, shot_id, {**graphic, "country": style["name"]}, "COMPILED")
            elif kind == "geographic_measurement":
                country = str(graphic.get("country") or "").strip()
                label = str(graphic.get("label") or graphic.get("target") or "").strip()
                if not country:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "measurement requires a sourced country name; coordinate invention forbidden")
                else:
                    measurements = config.setdefault("scene", {}).setdefault(
                        "map_layer", {}).setdefault("measurements", [])
                    measurements.append({"id": f"measure_{len(measurements)+1:03d}",
                                         "country": country, "label": label,
                                         "descriptor": str(graphic.get("title") or "").strip(),
                                         "visible_shots": [shot_id], "reveal_shot": shot_id,
                                         "reveal_start": delay, "reveal_end": end,
                                         "color": [255, 214, 76], "line_width": 3})
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
            elif kind in {"route", "frontline", "control_zone", "territory_spread"}:
                layer_name = {"route": "routes", "frontline": "front_lines",
                              "control_zone": "control_zones",
                              "territory_spread": "territory_spreads"}[kind]
                geometry = sourced_geometry(layer_name, graphic, shot_id)
                if geometry:
                    geometry.setdefault("visible_shots", [])
                    if shot_id not in geometry["visible_shots"]:
                        geometry["visible_shots"].append(shot_id)
                    geometry.update({
                        "reveal_shot": shot_id,
                        "reveal_start": delay,
                        "reveal_end": min(.98, max(delay + .12, end)),
                        "easing": graphic.get("easing", "smoothstep"),
                    })
                    if kind == "route":
                        semantic = str(graphic.get("visualization_type") or "")
                        semantic_to_type = {
                            "attack_route": "attack", "naval_landing": "naval_landing",
                            "retreat_route": "retreat", "pipeline_flow": "pipeline",
                            "shipping_flow": "shipping",
                        }
                        if semantic in semantic_to_type:
                            geometry["type"] = semantic_to_type[semantic]
                        # VEBAY 8.5: route style is chosen by content via
                        # engine/content_visual_rules.py (resolve_route_style
                        # above). Explicit route_style wins; otherwise the
                        # content_type / visualization_type decides. Default
                        # is the plain Vary line (discovery).
                        style, style_source = resolve_route_style(graphic)
                        route_note = ""
                        mover = style.get("icon_mover")
                        if str(graphic.get("route_style") or "") == "icon_mover" and not mover:
                            # Mover requested but the content table refuses
                            # it for this story (not a movement type) — the
                            # route still compiles, the mover is SKIPPED,
                            # never silently replaced by the head dot.
                            event("route_icon_mover", beat_id, shot_id, graphic, "SKIPPED",
                                  "route icon_mover applies only to movement content "
                                  "(history/transport/migration/war/flow); this story is "
                                  f"{style.get('content_type')}")
                            route_note = "icon_mover requested, SKIPPED (not a movement story)"
                        geometry.update({
                            "direction": graphic.get("direction", geometry.get("direction", "forward")),
                            "glow_profile": graphic.get("glow_profile") or style["glow_profile"],
                            "start_label": graphic.get("start_label") or geometry.get("start_label", ""),
                            "end_label": graphic.get("end_label") or geometry.get("end_label", ""),
                            "arrowhead": bool(style["arrowhead"]),
                            "moving_arrows": int(style.get("moving_arrows", 0)),
                            "pattern": str(style.get("pattern", "solid")),
                            "content_type": str(style.get("content_type", "discovery")),
                            "reveal_seconds": float(style.get("reveal_seconds", 3.0)),
                            "pulse_cycles": float(geometry.get("pulse_cycles", 2.4)),
                            "head_marker": semantic != "pipeline_flow",
                            "route_style_source": style_source,
                        })
                        if mover:
                            # Renderer draws the mover pictogram travelling
                            # the route and zeroes pulses itself; writing
                            # flow_pulses here would override that — and a
                            # stale value from a previous compile must not
                            # survive either, so pop it.
                            geometry["icon_mover"] = {"kind": str(mover)}
                            geometry["icon_mover_kind"] = str(mover)
                            geometry.pop("flow_pulses", None)
                        else:
                            geometry["flow_pulses"] = int(style.get("flow_pulses", 0))
                            geometry.pop("icon_mover", None)
                        route_style = str(style.get("content_type", "discovery"))
                    event_payload = {**graphic, "geometry_id": geometry.get("id"),
                                     "source_id": geometry.get("source_id"),
                                     "fact_status": geometry.get("fact_status")}
                    if kind == "route":
                        event_payload.update({"route_style": route_style,
                                              "route_style_source": style_source})
                        if route_note:
                            event_payload["route_style_note"] = route_note
                    event(kind, beat_id, shot_id, event_payload, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          f"no matching sourced {layer_name} geometry; zoom fallback forbidden")
            elif kind == "marker":
                if map_layer.get("markers"):
                    target_words = set(re.findall(r"\w+", unicodedata.normalize(
                        "NFKD", str(graphic["target"]).casefold())))
                    candidates = [marker for marker in map_layer["markers"]
                                  if not marker.get("director_reveal_assigned")]
                    marker = next((item for item in candidates if target_words & set(re.findall(
                        r"\w+", unicodedata.normalize("NFKD", str(item.get("label", "")).casefold())))),
                                  candidates[0] if candidates else None)
                    if marker:
                        marker.update({"reveal_shot": shot_id, "reveal_start": delay,
                                       "reveal_end": min(.98, max(delay + .10, end)),
                                       "director_reveal_assigned": True})
                        if beat_has_photo:
                            lon, lat = float(marker["lon"]), float(marker["lat"])
                            shot_config = config.setdefault("scene", {}).setdefault(
                                "map_layer", {}).setdefault("shots", {}).setdefault(shot_id, {})
                            shot_config["framing_end"] = {
                                "lon_min": max(-180.0, lon - 1.8),
                                "lon_max": min(180.0, lon + 1.8),
                                "lat_min": max(-90.0, lat - 3.2),
                                "lat_max": min(90.0, lat + 3.2),
                            }
                    event(kind, beat_id, shot_id, graphic, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED", "no resolved geographic marker")
            else:
                event(kind, beat_id, shot_id, graphic, "FAILED", "unsupported compiler capability")

        for audio in beat.get("audio", []):
            cue = audio["cue"]
            if shot.get("sfx_policy") == "explicit_none":
                event("audio", beat_id, shot_id, audio, "SKIPPED",
                      "script explicitly requested SFX: none")
                continue
            if cue == "silence":
                event("audio", beat_id, shot_id, audio, "COMPILED", "intentional silence")
                sound_plan.setdefault(shot_id, []).append(
                    {"cue": "silence", "at": float(audio["at"]),
                     "volume_db": float(audio.get("volume_db", -30)),
                     "purpose": audio.get("purpose", "")})
                continue
            resolved = SFX_MAP.get(cue)
            if resolved:
                if resolved not in shot_sfx[shot_id]:
                    shot_sfx[shot_id].append(resolved)
                config.setdefault("audio", {}).setdefault("sfx_offsets", {}).setdefault(
                    shot_id, {})[resolved] = max(0.0, float(audio["at"]) - shot_start)
                sound_plan.setdefault(shot_id, []).append(
                    {"cue": cue, "resolved_sfx": resolved,
                     "at": max(0.0, float(audio["at"]) - shot_start),
                     "volume_db": float(audio.get("volume_db", -12)),
                     "purpose": audio.get("purpose", "")})
                event("audio", beat_id, shot_id, {**audio, "resolved_sfx": resolved}, "COMPILED")
            else:
                event("audio", beat_id, shot_id, audio, "SKIPPED", "cue not available in approved local SFX kit")

        transition = beat_transition
        transition_durations = {"match_cut": .38, "fade_to_map": .5, "zoom_through": .5,
                                "wipe": .45, "iris": .45, "hold": 0.0, "none": 0.0}
        if shot["start_frame"]:
            editorial[shot_id] = {"transition_in": {
                "kind": transition, "duration_sec": transition_durations.get(transition, .38),
                "direction": 1, "audio_cut": "j_cut" if beat["purpose"] == "reveal" else "l_cut",
            }}

    generate_kit(episode / "audio" / "sfx")
    total_frames = int(timeline.get("total_frames") or max(
        (int(shot["end_frame"]) for shot in timeline["shots"]), default=0
    ))
    duration = float(total_frames) / float(timeline["fps"])
    bgm = generate_documentary_bed(episode, duration)
    config["overlays"] = overlays
    config["shot_sfx"] = shot_sfx
    config["shot_editorial"] = editorial
    config["editorial_auto"] = False
    # VEBAY 8.5 layout constraints: per-shot suggestions (position +
    # priority + avoid + conflicts) for the Wave-2 smart-layout engine.
    # Positions are clamped to the editorial safe zones; nothing here
    # moves pixels — the renderer still draws the compiled overlay.
    layout_constraints: dict[str, list[dict[str, Any]]] = {}
    for shot_id, shot_overlays in overlays.items():
        enriched = []
        for overlay in shot_overlays:
            hint_source = dict(overlay)
            hint_source.setdefault("kind", overlay.get("type"))
            enriched.append(hint_source)
        layout_constraints[shot_id] = layout_constraints_for(enriched)
        for overlay, hint in zip(shot_overlays, layout_constraints[shot_id]):
            overlay["layout_hint"] = hint
    config["layout_constraints"] = layout_constraints
    # VEBAY 8.5 sound plan: plan-level style/intensity + per-shot cues.
    plan = director["plan"]
    sound_style = str((plan.get("sound") or {}).get("style") or "restrained_sfx")
    bgm_intensity = str(plan.get("bgm_intensity") or "restrained")
    bgm_gain = SOUND_STYLE_BGM_GAIN_DB.get(sound_style)
    if bgm_gain is None:
        bgm_gain = BGM_GAIN_DB.get(bgm_intensity, -23.0)
    config["audio"] = config.get("audio") or {}
    config["audio"]["sound_plan"] = {
        "style": sound_style, "bgm_intensity": bgm_intensity,
        "bgm_gain_db": bgm_gain, "shots": sound_plan,
        "note": ("vary_silent: voice + pauses only, bed at -30 dB"
                 if sound_style == "vary_silent" else
                 "cues below are the only SFX the audio engine may play"),
    }
    if timeline.get("width") and timeline.get("height"):
        config.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [
            int(timeline["width"]), int(timeline["height"]),
        ]
    config["allow_automatic_memes"] = bool(config.get("allow_automatic_memes", False))
    config.setdefault("audio", {})["bgm"] = bgm["path"]
    # Top-level gain follows the sound plan computed above (restrained -23
    # preserves the historical default); sound_plan carries the detail.
    config["audio"]["bgm_gain_db"] = config["audio"]["sound_plan"]["bgm_gain_db"]
    config["ai_production"] = {
        "engine_version": ENGINE_VERSION,
        "director_plan_sha256": _sha(director_path),
        "research_report_sha256": _sha(research_path),
        "compiled_at": datetime.now(timezone.utc).isoformat(),
    }
    from .visualization_manifest import build_visualization_manifest
    visualization = build_visualization_manifest(episode, map_layer, events)
    config["ai_production"]["visualization_manifest"] = "ai/visualization_manifest.json"
    config["ai_production"]["visualization_events"] = len(visualization["events"])
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "schema": "vebay.animation-execution.v1", "engine_version": ENGINE_VERSION,
        "director_model": director["model"], "fallback_used": director["fallback_used"],
        "events": events,
        "counts": {status: sum(item["status"] == status for item in events)
                   for status in ("PLANNED", "RESOLVED", "COMPILED", "RENDERED", "SKIPPED", "FAILED")},
    }
    reports = episode / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    target = reports / "animation_execution.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ANIMATION_COMPILED {report['counts']['COMPILED']}/{len(events)}", flush=True)
    return report


def finalize_execution(episode: Path, output: Path) -> dict[str, Any]:
    path = episode / "reports" / "animation_execution.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    for item in report["events"]:
        if item["status"] == "COMPILED":
            item["status"] = "RENDERED"
    report["output"] = output.relative_to(episode).as_posix()
    report["output_sha256"] = _sha(output)
    report["counts"] = {status: sum(item["status"] == status for item in report["events"])
                        for status in ("PLANNED", "RESOLVED", "COMPILED", "RENDERED", "SKIPPED", "FAILED")}
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
