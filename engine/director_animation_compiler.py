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

from .original_sfx_kit import resolve_scripted_cues
from .original_bgm import generate_documentary_bed


ENGINE_VERSION = "11.1.0"
SFX_MAP = {
    "whoosh": "whoosh_transition", "border_reveal": "route_trace",
    "image_reveal": "pop_ui", "soft_pop": "pop_ui", "data_accent": "pop_ui",
    "riser": "riser_short", "impact_low": "impact_low",
    "route_trace": "route_trace", "route_pulse": "location_ping",
    "territory_reveal": "route_trace", "frontline_move": "route_trace",
    "location_ping": "location_ping",
}

_STRONG_SFX_TOKENS = ("impact", "explosion", "bomb", "blast", "boom", "hit")

_FOCAL_OVERLAY_TYPES = {
    "kinetic_popup", "data_callout", "kinetic_headline",
    "area_comparison", "split_screen_chart",
}

_MEANINGFUL_OVERLAY_EVENTS = {
    "reference_photo": "evidence_reveal",
    "documentary_photo_callout": "evidence_reveal",
    "meme_asset": "evidence_reveal",
    "flag_badge": "marker_reveal",
    "data_callout": "data_reveal",
    "area_comparison": "comparison_reveal",
    "equal_area_comparison": "comparison_reveal",
    "comparison_bars": "comparison_reveal",
    "split_screen_chart": "data_reveal",
    "progress_hud": "progress_change",
    "teaser_strip": "timeline_change",
    "location_data_label": "marker_reveal",
    "keyword_badge": "badge_reveal",
    "map_tape_label": "marker_reveal",
    "radial_stat_gauge": "data_reveal",
    "corridor_compare_banner": "comparison_reveal",
    "kinetic_headline": "timeline_change",
    "tectonic_divergence": "data_reveal",
    "scientific_flow_field": "data_reveal",
    "timezone_calendar_gag": "comparison_reveal",
    "canal_lock_diagram": "data_reveal",
    "editorial_stat_hero": "data_reveal",
    "ocean_depth_profile": "data_reveal",
    "orbital_altitude_diagram": "comparison_reveal",
    "strait_width_caliper": "data_reveal",
    "river_confluence_diagram": "route_reveal",
}

_MAP_EVENT_SOURCES = {
    "countries": ("country_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "routes": ("route_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "markers": ("marker_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "events": ("marker_reveal", "event_shot", "start", "end"),
    "measurements": ("data_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "front_lines": ("route_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "control_zones": ("country_reveal", "reveal_shot", "reveal_start", "reveal_end"),
    "territory_spreads": ("country_reveal", "reveal_shot", "reveal_start", "reveal_end"),
}


def compile_reference_edit_plan(timeline: dict[str, Any],
                                overlays: dict[str, list[dict[str, Any]]],
                                map_layer: dict[str, Any],
                                preset: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compile authored visual state into an auditable Shorts edit plan.

    Camera motion and subtitles deliberately do not count as meaningful visual
    progress.  The compiler may derive presentation from authored values, but
    it never creates totals, facts or geography that are absent from input.
    """
    from .editorial_policy import POLICY

    fps = max(1, int(timeline.get("fps") or 60))
    pacing_cfg = dict((preset or {}).get("pacing") or {})
    hook_min = float(pacing_cfg.get("hook_min_gap_seconds", POLICY.hook_visual_interval_min))
    hook_max = float(pacing_cfg.get("hook_max_gap_seconds", POLICY.hook_visual_interval_max))
    body_min = float(pacing_cfg.get("body_min_gap_seconds", POLICY.body_visual_interval_min))
    body_max = float(pacing_cfg.get("body_max_gap_seconds", POLICY.body_visual_interval_max))
    max_inactivity = float(pacing_cfg.get("max_inactivity_seconds", POLICY.max_principal_picture_inactivity))
    anim_cfg = dict((preset or {}).get("animation") or {})
    compiled_shots: list[dict[str, Any]] = []
    for shot in timeline.get("shots") or []:
        shot_id = str(shot["id"])
        start_sec = float(shot.get("start_frame", 0)) / fps
        end_sec = float(shot.get("end_frame", shot.get("start_frame", 0))) / fps
        duration = max(0.001, end_sec - start_sec)
        phase = "hook" if start_sec < 10.0 else "body"
        allowed = [hook_min, hook_max] if phase == "hook" else [body_min, body_max]
        events: list[dict[str, Any]] = []

        def add_event(kind: str, local_progress: float, source: str,
                      *, payload: dict[str, Any] | None = None) -> None:
            progress = max(0.0, min(1.0, float(local_progress)))
            event = {"type": kind, "at_seconds": round(start_sec + duration * progress, 3),
                     "local_progress": round(progress, 4), "source": source}
            if payload:
                event["payload"] = payload
            events.append(event)

        editorial_mode = str(((preset or {}).get("overlay_profile") or {}).get("editorial_mode") or timeline.get("editorial_mode") or "")
        shot_overlays = overlays.setdefault(shot_id, [])
        if editorial_mode == "v23_story_performance":
            shot_beats = list(shot.get("narrative_beats") or [
                b for b in (timeline.get("narrative_beats") or []) if str(b.get("shot_id") or "") == shot_id
            ])
            for b_idx, beat in enumerate(shot_beats):
                b_start = float(beat.get("start_s", start_sec))
                b_end = b_start + float(beat.get("duration_s", 0.5))
                lp = max(0.005 if b_idx == 0 else 0.0, min(0.98, (b_start - start_sec) / duration))
                add_event(
                    f"beat_{beat.get('narrative_role', 'evidence')}",
                    lp,
                    f"beat:{beat.get('id')}:{beat.get('visual_verb')}",
                )
        for index, overlay in enumerate(shot_overlays):
            otype = str(overlay.get("type") or "")
            kind = _MEANINGFUL_OVERLAY_EVENTS.get(otype)
            if not kind:
                continue
            d0 = float(overlay.get("delay", 0.0))
            d1 = float(overlay.get("end", 1.0))
            add_event(kind, d0, f"overlay:{index}")
            if (
                editorial_mode == "v19_cinematic"
                and otype == "editorial_stat_hero"
                and str(overlay.get("subtitle") or "").strip()
                and (d1 - d0) * duration >= 2.4
            ):
                add_event("badge_reveal", d0 + 0.42 * (d1 - d0), f"overlay:{index}:subtitle")
            elif (
                editorial_mode == "v19_cinematic"
                and (str(overlay.get("transition_out") or "").lower() in {"hold", "persistent"} or d1 >= 0.995)
                and (d1 - d0) * duration >= allowed[1] * 0.80
            ):
                step_sec = max(1.6, allowed[1] * 0.72)
                step_prog = step_sec / duration
                cur_p = d0 + step_prog
                beat_idx = 0
                while cur_p < d1 - 0.04:
                    add_event("badge_reveal", cur_p, f"overlay:{index}:payoff_lock:{beat_idx}")
                    cur_p += step_prog
                    beat_idx += 1
            if d1 < .995:
                add_event(kind, d1, f"overlay:{index}:exit")

        for collection, (kind, shot_key, start_key, end_key) in _MAP_EVENT_SOURCES.items():
            for index, item in enumerate(map_layer.get(collection) or []):
                owner = str(item.get(shot_key) or "")
                visible = [str(value) for value in item.get("visible_shots") or []]
                if owner != shot_id and shot_id not in visible:
                    continue
                if owner == shot_id or not owner:
                    semantic_payload = {key: item[key] for key in
                                        ("id", "type", "start_label", "end_label")
                                        if key in item}
                    default_start = 0.42 if (editorial_mode == "v19_cinematic" and collection in {"markers", "countries"}) else 0.08
                    add_event(kind, float(item.get(start_key, default_start)),
                              f"map:{collection}:{index}",
                              payload=semantic_payload)
                    if end_key in item and float(item[end_key]) < .995:
                        add_event(kind, float(item[end_key]),
                                  f"map:{collection}:{index}:complete",
                                  payload=semantic_payload)

        show_progress_hud = bool(((preset or {}).get("overlay_profile") or {}).get("show_progress_hud", True))
        progress = shot.get("progress")
        authored_progress: dict[str, Any] | None = None
        if show_progress_hud and isinstance(progress, dict) and {"current", "total"} <= set(progress):
            current = int(progress["current"])
            total = int(progress["total"])
            if total > 0 and 0 <= current <= total:
                authored_progress = {"current": current, "total": total}
                if str(progress.get("label") or "").strip():
                    authored_progress["label"] = str(progress["label"]).strip()
                if not any(item.get("type") == "progress_hud" for item in shot_overlays):
                    shot_overlays.append({"type": "progress_hud", **authored_progress,
                                          "delay": .02, "end": .98,
                                          "reveal": .10, "transition_out": "hold"})
                add_event("progress_change", .02, "shot:progress",
                          payload=authored_progress)
        elif not show_progress_hud:
            shot_overlays = [item for item in shot_overlays if item.get("type") != "progress_hud"]
            events = [ev for ev in events if ev.get("type") != "progress_change"]

        show_subtitles = bool(((preset or {}).get("overlay_profile") or {}).get("subtitles", False))
        if not show_subtitles:
            shot_overlays = [item for item in shot_overlays if item.get("type") != "semantic_caption"]
        caption = str(shot.get("voice") or shot.get("narration") or "").strip()
        if show_subtitles and caption and not any(item.get("type") == "semantic_caption" for item in shot_overlays):
            shot_overlays.append({"type": "semantic_caption", "text": caption,
                                  "delay": .02, "end": .98, "reveal": .06,
                                  "transition_out": "hold"})
        teaser = str(shot.get("teaser") or "").strip()
        if teaser and not any(item.get("type") == "teaser_strip" for item in shot_overlays):
            shot_overlays.append({"type": "teaser_strip", "text": teaser,
                                  "delay": .08, "end": .92, "reveal": .10})
            add_event("timeline_change", .08, "shot:teaser")
            add_event("timeline_change", .92, "shot:teaser:exit")

        render_width = max(1, int(timeline.get("width") or 1080))
        render_height = max(1, int(timeline.get("height") or 1920))
        card_height = .17 * render_width / render_height
        hud_height = (
            .084 * render_width / render_height
            if bool(((preset or {}).get("overlay_profile") or {}).get("compact_hud", False))
            else card_height
        )
        strip_height = .075 * render_width / render_height
        layout: list[dict[str, Any]] = []
        for overlay in shot_overlays:
            overlay_type = str(overlay.get("type") or "")
            o_start = round(start_sec + duration * max(0.0, min(1.0, float(overlay.get("delay", 0.02)))), 3)
            o_end = round(start_sec + duration * max(0.0, min(1.0, float(overlay.get("end", 1.0)))), 3)
            bounds = overlay.get("bounds")
            if isinstance(bounds, list) and len(bounds) == 4:
                norm_bounds = [float(value) for value in bounds]
            elif preset is None:
                if overlay_type == "progress_hud":
                    top_y = max(.15, min(.80 - hud_height, float(overlay.get("top", .155))))
                    norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + .095), 4)]
                elif overlay_type == "semantic_caption":
                    top_y = max(.15, min(.71, float(overlay.get("top", .68))))
                    norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + .095), 4)]
                elif overlay_type == "teaser_strip":
                    top_y = max(.15, min(.80 - strip_height, float(overlay.get("top", .268))))
                    norm_bounds = [.10, round(top_y, 4), .90, round(top_y + strip_height, 4)]
                elif overlay_type == "location_data_label":
                    cw = max(.28, min(.80, float(overlay.get("width", .42))))
                    x = max(.10, min(.90 - cw, float(overlay.get("x", .10))))
                    y = max(.15, min(.80 - card_height, float(overlay.get("y", .45))))
                    norm_bounds = [round(x, 4), round(y, 4),
                                   round(min(.90, x + cw), 4),
                                   round(min(.80, y + card_height), 4)]
                else:
                    norm_bounds = None
            elif overlay_type == "progress_hud":
                top_y = max(.15, min(.80 - hud_height, float(overlay.get("top", .155))))
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + hud_height), 4)]
            elif overlay_type == "semantic_caption":
                top_y = max(.15, min(.725, float(overlay.get("top", .68))))
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + .095), 4)]
            elif overlay_type == "teaser_strip":
                top_y = max(.15, min(.80 - strip_height, float(overlay.get("top", .268))))
                norm_bounds = [.10, round(top_y, 4), .90, round(top_y + strip_height, 4)]
            elif overlay_type == "data_callout":
                top_y = max(.18, min(.64, float(overlay.get("top", .36))))
                pad_y = .035 * render_width / render_height
                norm_bounds = [.28, round(max(.15, top_y - pad_y), 4),
                               .72, round(min(.80, top_y + .16 * render_width / render_height), 4)]
            elif overlay_type == "radial_stat_gauge":
                cx = max(.21, min(.79, float(overlay.get("x", .30))))
                cy = max(.25, min(.70, float(overlay.get("y", .39))))
                rx = .13
                ry = .13 * render_width / render_height
                norm_bounds = [round(max(.10, cx - rx), 4), round(max(.15, cy - ry), 4),
                               round(min(.90, cx + rx), 4), round(min(.80, cy + ry), 4)]
            elif overlay_type == "corridor_compare_banner":
                banner_h = min((.80 - .15) * .22, .125 * min(render_width, render_height) / render_height)
                top_y = max(.15, min(.80 - banner_h, float(overlay.get("top", .675))))
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + banner_h), 4)]
            elif overlay_type == "kinetic_headline":
                top_y = max(.155, min(.64, float(overlay.get("top", .275))))
                base_h = .135 * render_width / render_height
                head_h = max(base_h, .095) if overlay.get("eyebrow") else base_h
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + head_h), 4)]
            elif overlay_type == "keyword_badge":
                bx = max(.10, min(.60, float(overlay.get("x", .10))))
                by = max(.15, min(.72, float(overlay.get("y", .495))))
                bw = min(.90 - bx, float(overlay.get("width", .44)))
                norm_bounds = [round(bx, 4), round(by, 4), round(bx + bw, 4), round(min(.80, by + .065), 4)]
            elif overlay_type == "location_data_label":
                cw = max(.28, min(.80, float(overlay.get("width", .42))))
                x = max(.10, min(.90 - cw, float(overlay.get("x", .10))))
                y = max(.15, min(.80 - card_height, float(overlay.get("y", .45))))
                norm_bounds = [round(x, 4), round(y, 4),
                               round(min(.90, x + cw), 4),
                               round(min(.80, y + card_height), 4)]
            elif overlay_type == "map_tape_label":
                cx = max(.20, min(.80, float(overlay.get("x", .50))))
                cy = max(.18, min(.77, float(overlay.get("y", .40))))
                norm_bounds = [round(max(.10, cx - .20), 4), round(max(.15, cy - .03), 4),
                               round(min(.90, cx + .20), 4), round(min(.80, cy + .03), 4)]
            elif overlay_type == "tectonic_divergence":
                cx = max(.22, min(.78, float(overlay.get("x", .50))))
                cy = max(.22, min(.70, float(overlay.get("y", .47))))
                norm_bounds = [round(max(.10, cx - .26), 4), round(max(.15, cy - .10), 4),
                               round(min(.90, cx + .26), 4), round(min(.80, cy + .09), 4)]
            elif overlay_type == "scientific_flow_field":
                x0 = max(.10, float(overlay.get("x", .11)))
                y0 = max(.15, float(overlay.get("y", .33)))
                x1 = min(.90, float(overlay.get("x1", .89)))
                y1 = min(.80, float(overlay.get("y1", .61)))
                norm_bounds = [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]
            elif overlay_type == "timezone_calendar_gag":
                y0 = max(.15, min(.62, float(overlay.get("y", .43))))
                norm_bounds = [.10, round(y0, 4), .90, round(min(.80, y0 + .18), 4)]
            elif overlay_type == "canal_lock_diagram":
                y0 = max(.15, min(.64, float(overlay.get("top", .28))))
                norm_bounds = [.10, round(y0, 4), .90, round(min(.66, y0 + .36), 4)]
            elif overlay_type == "editorial_stat_hero":
                top_y = max(.15, min(.55, float(overlay.get("top", .155))))
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + .165), 4)]
            elif overlay_type in {"ocean_depth_profile", "orbital_altitude_diagram", "river_confluence_diagram", "strait_width_caliper"}:
                y0 = max(.15, min(.44, float(overlay.get("top", .35))))
                norm_bounds = [.11, round(y0, 4), .89, round(min(.80, y0 + .420), 4)]
            elif overlay_type == "equal_area_comparison":
                y0 = max(.15, min(.64, float(overlay.get("top", .24))))
                card_h = max(.28, min(.42, float(overlay.get("height", .35))))
                norm_bounds = [.10, round(y0, 4), .90, round(min(.68, y0 + card_h), 4)]
            elif overlay_type == "documentary_photo_callout":
                pw = max(.22, min(.78, float(overlay.get("width", .44))))
                box_h = max(.12, min(.36, float(overlay.get("box_height", .18))))
                px = max(.10, min(.90 - pw, float(overlay.get("x", .46))))
                py = max(.15, min(.80 - box_h, float(overlay.get("y", .44))))
                norm_bounds = [round(px, 4), round(py, 4), round(min(.90, px + pw), 4), round(min(.80, py + box_h), 4)]
            elif overlay_type == "meme_asset":
                mw = max(.18, min(.44, float(overlay.get("width", .34))))
                mh = max(.11, min(.22, float(overlay.get("max_height", .175))))
                mx = max(.10 + mw / 2, min(.90 - mw / 2, float(overlay.get("x", .70))))
                my = max(.15 + mh / 2, min(.80 - mh / 2, float(overlay.get("y", .485))))
                norm_bounds = [round(mx - mw / 2, 4), round(my - mh / 2, 4),
                               round(mx + mw / 2, 4), round(my + mh / 2, 4)]
            elif overlay_type == "comparison_bars":
                top_y = max(.15, min(.58, float(overlay.get("top", .615))))
                bar_h = min(.80 - top_y, float(overlay.get("height", .170)))
                norm_bounds = [.10, round(top_y, 4), .90, round(min(.80, top_y + bar_h), 4)]
            elif overlay_type == "flag_badge":
                fw = max(.16, min(.40, float(overlay.get("width", .22))))
                fh = .075
                fx = max(.10 + fw / 2, min(.90 - fw / 2, float(overlay.get("x", .50))))
                fy = max(.15 + fh / 2, min(.80 - fh / 2, float(overlay.get("y", .22))))
                norm_bounds = [round(fx - fw / 2, 4), round(fy - fh / 2, 4),
                               round(fx + fw / 2, 4), round(fy + fh / 2, 4)]
            else:
                norm_bounds = None
            if norm_bounds is not None:
                entry: dict[str, Any] = {"type": overlay_type, "bounds": norm_bounds}
                if preset is not None:
                    entry.update({
                        "start_seconds": o_start,
                        "end_seconds": o_end,
                        "easing": str(overlay.get("easing") or anim_cfg.get("popup_easing") or "easeOutBack"),
                    })
                layout.append(entry)

        if editorial_mode == "v23_story_performance":
            shot_beats = list(shot.get("narrative_beats") or [
                b for b in (timeline.get("narrative_beats") or []) if str(b.get("shot_id") or "") == shot_id
            ])
            for beat in shot_beats:
                t_cue = dict(beat.get("text_cue") or {})
                if not str(t_cue.get("text") or "").strip():
                    continue
                bs = float(beat.get("start_s", start_sec))
                bd = float(beat.get("duration_s", 0.5))
                layout.append({
                    "type": "v23_headline",
                    "beat_id": str(beat.get("id") or ""),
                    "bounds": [0.10, 0.155, 0.88, 0.235],
                    "start_seconds": round(bs + min(0.10, bd * 0.15), 3),
                    "end_seconds": round(bs + max(0.25, bd - 0.06), 3),
                    "easing": str(anim_cfg.get("popup_easing") or "soft_pop"),
                })

        events.sort(key=lambda item: (float(item["at_seconds"]), str(item["source"])))
        violations: list[str] = []
        if not events:
            violations.append("camera_only_progress")
            max_gap = duration
        else:
            checkpoints = [start_sec] + [float(item["at_seconds"]) for item in events] + [end_sec]
            max_gap = max(b - a for a, b in zip(checkpoints, checkpoints[1:]))
            if max_gap > allowed[1] + 1e-6:
                violations.append("visual_event_gap")
            if max_gap > max_inactivity + 1e-6:
                violations.append("principal_picture_inactivity")
        transition_in = shot.get("transition_in")
        compiled_shots.append({
            "id": shot_id, "phase": phase,
            "start_seconds": round(start_sec, 3), "end_seconds": round(end_sec, 3),
            "allowed_interval_seconds": allowed,
            "max_event_gap_seconds": round(max_gap, 3),
            "progress": authored_progress, "events": events,
            "layout": layout,
            "sfx": [str(c) for c in (shot.get("sfx") or []) if str(c).strip()],
            "transition_in": dict(transition_in) if isinstance(transition_in, dict) else None,
            "violations": violations, "status": "PASS" if not violations else "FAIL",
        })

    plan: dict[str, Any] = {
        "schema": "vebay.reference-edit-plan.v1",
        "profile": str((preset or {}).get("name") or "VEBAY_REFERENCE_MAP_V1"),
        "preserve_authored_sfx": bool(timeline.get("preserve_authored_sfx")),
        "shots": compiled_shots,
        "status": "PASS" if all(item["status"] == "PASS" for item in compiled_shots) else "FAIL",
    }
    if preset:
        from .sfx_engine import plan_event_sfx
        plan["animation"] = dict(preset.get("animation") or {})
        plan["typography"] = dict(preset.get("typography") or {})
        plan["map_visuals"] = dict(preset.get("map_visuals") or {})
        plan["transitions"] = dict(preset.get("transitions") or {})
        plan["sfx_events"] = plan_event_sfx(plan, preset)
    return plan


def _sequence_focal_overlays(overlays: dict[str, list[dict[str, Any]]]) -> None:
    """Give phone-size focal graphics distinct reading beats.

    Gemini may correctly request both an evidence callout and a conclusion but
    place them only a few frames apart. Rendering both is technically valid
    and artistically unusable. Resolve that collision once in the global
    compiler: the earlier card gets a readable beat, then yields before the
    next focal graphic enters. Map layers, markers and routes are unaffected.
    """
    for items in overlays.values():
        focal = sorted(
            (item for item in items if item.get("type") in _FOCAL_OVERLAY_TYPES),
            key=lambda item: float(item.get("delay", 0.0)),
        )
        for previous, current in zip(focal, focal[1:]):
            previous_delay = float(previous.get("delay", 0.0))
            previous_end = float(previous.get("end", 1.0))
            current_delay = float(current.get("delay", 0.0))
            if current_delay >= previous_end - .025:
                continue
            # Roughly one fifth of a shot is a readable beat on a phone while
            # preserving most of the shot for the conclusion. Never push the
            # second graphic into the unsafe tail.
            sequenced_delay = min(.78, max(current_delay, previous_delay + .22))
            previous["end"] = max(previous_delay + .12,
                                  min(previous_end, sequenced_delay - .025))
            previous["transition_out"] = "fade"
            previous["exit"] = min(.08, max(.035,
                                             float(previous["end"]) - previous_delay))
            current["delay"] = sequenced_delay
            current["reveal"] = min(float(current.get("reveal", .18)), .16)


def _sfx_role(cue: str) -> str:
    """Classify authored audio by editorial function, never by loudness alone."""
    value = cue.casefold()
    if any(token in value for token in ("atmos", "ambient", "ocean", "wind", "room_tone", "tail")):
        return "ambience"
    if any(token in value for token in ("aircraft", "airplane", "plane", "naval_engine",
                                         "ship_engine", "tank_rumble", "vehicle_bed")):
        return "movement_bed"
    if any(token in value for token in ("whoosh", "swoosh", "whip", "record_stop", "riser")):
        return "transition"
    return "foreground_accent"


def _choreograph_sfx(config: dict[str, Any], timeline: dict[str, Any],
                     shot_sfx: dict[str, list[str]]) -> dict[str, Any]:
    """Apply a deterministic foreground-SFX budget after all planners run.

    Script, legacy auto-media and Gemini used to accumulate independently,
    often producing several unrelated sounds at the same frame.  This pass is
    the single authority for cue count and timing.  It never invents a cue;
    suppressed cues remain auditable in the returned report.
    """
    audio_config = config.setdefault("audio", {})
    offsets = audio_config.setdefault("sfx_offsets", {})
    role_config = audio_config.setdefault("sfx_roles", {})
    report: dict[str, Any] = {"schema": "vebay.sfx-choreography.v1", "shots": []}
    for shot in timeline["shots"]:
        shot_id = shot["id"]
        duration = max(.1, (int(shot["end_frame"]) - int(shot["start_frame"])) / timeline["fps"])
        original = list(dict.fromkeys(shot_sfx.get(shot_id, [])))
        map_directed = str(shot.get("scene_type", "")).casefold() == "map_studio_stage"
        intentional = [cue for cue in original if not cue.startswith("AUTO_SHOT_")]
        scripted = shot.get("sfx_policy") == "scripted"
        legacy_suppressed = ([cue for cue in original if cue.startswith("AUTO_SHOT_")]
                             if map_directed and intentional else [])
        authored = intentional if legacy_suppressed else original
        geographic = [cue for cue in authored if any(
            token in cue.casefold() for token in ("route", "border", "location", "marker", "territory", "frontline")
        )]
        redundant_whoosh = ([cue for cue in authored if "whoosh" in cue.casefold()]
                            if geographic and not scripted else [])
        if redundant_whoosh:
            authored = [cue for cue in authored if cue not in redundant_whoosh]
        shot_offsets = offsets.setdefault(shot_id, {})
        ranked = sorted(
            enumerate(authored),
            key=lambda pair: (
                (0 if any(token in pair[1].casefold() for token in ("route", "border", "location", "marker"))
                 else 3 if "whoosh" in pair[1].casefold()
                 else 1 if any(token in pair[1].casefold() for token in _STRONG_SFX_TOKENS)
                 else 2),
                0 if pair[1] in shot_offsets else 1,
                pair[0],
            ),
        )
        selected: list[str] = []
        strong_used = False
        role_counts = {"ambience": 0, "movement_bed": 0, "transition": 0,
                       "foreground_accent": 0}
        for _, cue in ranked:
            if scripted:
                # The SCRIPT.MD track is an exact editorial request. An
                # automatic density policy must never silently delete it.
                selected.append(cue)
                continue
            role = _sfx_role(cue)
            strong = any(token in cue.casefold() for token in _STRONG_SFX_TOKENS)
            # Beds enrich the scene without spending the foreground-accent
            # budget.  They still remain deliberately bounded so a script
            # cannot turn the mix into an unstructured wall of sound.
            if role == "ambience" and role_counts[role] >= 1:
                continue
            if role == "movement_bed" and role_counts[role] >= 2:
                continue
            if role == "transition" and role_counts[role] >= 1:
                continue
            if role == "foreground_accent" and role_counts[role] >= 2:
                continue
            if strong and strong_used:
                continue
            selected.append(cue)
            role_counts[role] += 1
            strong_used = strong_used or strong
        selected.sort(key=lambda cue: authored.index(cue))
        scheduled: list[dict[str, Any]] = []
        previous_foreground = -10.0
        shot_roles = role_config.setdefault(shot_id, {})
        for index, cue in enumerate(selected):
            role = _sfx_role(cue)
            proposed = float(shot_offsets.get(cue, .18 if index == 0 else min(duration * .62, duration - .18)))
            at = max(.0, min(max(.0, duration - .08), proposed))
            if role in {"foreground_accent", "transition"}:
                if at - previous_foreground < .75:
                    at = min(max(.0, duration - .08), previous_foreground + .75)
                if at - previous_foreground < .55 and not scripted:
                    # A very short shot cannot carry two distinct accents.
                    continue
                previous_foreground = at
            shot_offsets[cue] = round(at, 3)
            shot_roles[cue] = role
            scheduled.append({"cue": cue, "offset_sec": round(at, 3), "role": role,
                              "strong": any(token in cue.casefold()
                                            for token in _STRONG_SFX_TOKENS)})
        kept = [item["cue"] for item in scheduled]
        shot_sfx[shot_id] = kept
        report["shots"].append({
            "shot": shot_id, "scheduled": scheduled,
            "suppressed": legacy_suppressed + redundant_whoosh
                          + [cue for cue in authored if cue not in kept],
            "policy": {"scripted_exact": scripted,
                       "max_foreground_accents": 2, "minimum_accent_spacing_sec": .75,
                       "max_strong_accents": 1, "max_ambience_beds": 1,
                       "max_movement_beds": 2, "visual_binding_required": True},
        })
    return report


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


def _canonical_country_catalog(episode: Path, timeline: dict[str, Any]) -> list[dict[str, str]]:
    """Load the episode's verified boundary names; Gemini never defines them."""
    relative = str(timeline.get("scene", {}).get("map_layer", {}).get("boundary_dataset") or "")
    if not relative:
        raise FileNotFoundError("GEOGRAPHIC_INTEGRITY_FAILED: boundary_dataset is missing")
    path = (episode / relative).resolve()
    if not path.is_relative_to(episode.resolve()) or not path.is_file():
        raise FileNotFoundError(f"GEOGRAPHIC_INTEGRITY_FAILED: boundary dataset missing: {relative}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    catalog: list[dict[str, str]] = []
    for feature in payload.get("features") or []:
        properties = feature.get("properties") or {}
        name = str(properties.get("ADMIN") or properties.get("NAME_LONG") or
                   properties.get("NAME") or "").strip()
        iso_a3 = str(properties.get("ADM0_A3") or properties.get("ISO_A3") or "").strip()
        iso_a2 = str(properties.get("ISO_A2") or "").strip()
        if iso_a3 in {"-99", "---"}:
            iso_a3 = ""
        if iso_a2 in {"-99", "--"}:
            iso_a2 = ""
        if name:
            catalog.append({"name": name, "iso_a3": iso_a3, "iso_a2": iso_a2})
    if not catalog:
        raise ValueError("GEOGRAPHIC_INTEGRITY_FAILED: boundary dataset has no country features")
    return catalog


def _resolve_country(target: str, catalog: list[dict[str, str]]) -> dict[str, str]:
    """Resolve an editorial label to one and only one sourced country."""
    normalized = " ".join(re.sub(
        r"\b(?:boundary|border|territory|country|national|identity|flag|badge|sovereign)\b",
        " ", target, flags=re.I).split()).casefold()
    exact = [item for item in catalog if item["name"].casefold() == normalized]
    if len(exact) == 1:
        return exact[0]
    contained = [item for item in catalog
                 if re.search(rf"\b{re.escape(item['name'].casefold())}\b", target.casefold())]
    if len(contained) == 1:
        return contained[0]
    raise ValueError(
        f"GEOGRAPHIC_INTEGRITY_FAILED: country label {target!r} does not resolve "
        "uniquely in the verified boundary dataset"
    )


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


_INTERNAL_DISPLAY_TEXT = re.compile(
    r"(?:\bERROR\s+LABEL\b|\bPLACEHOLDER\b|\bHEADER\s+TEXT\b|"
    r"\bARRIVAL\s+TIME\b|\bGRID\s+NODE\b|\bAURORA\s+EVIDENCE\b|"
    r"\bRECEIVER\b|\bVISUAL\b|\bCUTAWAY\b|[_]{2,})", re.I,
)


def _viewer_text(graphic: dict[str, Any]) -> str:
    """Return authored audience copy; never leak an internal target identifier."""
    value = str(graphic.get("label") or graphic.get("title") or "").strip()
    if not value:
        return ""
    if _INTERNAL_DISPLAY_TEXT.search(value):
        raise ValueError(f"internal/debug display text rejected before render: {value!r}")
    return value


def _compile_global_camera_timeline(map_layer: dict[str, Any],
                                    timeline: dict[str, Any]) -> dict[str, Any]:
    """Join per-beat camera requests into one position-continuous map camera.

    A globe shot that has completed its globe-to-map transition ends in the
    flat projection. Later beats inherit that state instead of re-entering a
    globe. Each flat beat starts at the exact previous framing end, producing
    C1-friendly smoothstep boundaries without a projection crossfade.
    """
    shot_configs = map_layer.setdefault("shots", {})
    states: list[dict[str, Any]] = []
    previous_end: dict[str, float] | None = None
    globe_used = False
    for index, shot in enumerate(timeline.get("shots", [])):
        shot_id = str(shot["id"])
        config = shot_configs.get(shot_id)
        if not isinstance(config, dict):
            continue
        actions = {str(item.get("action", "")) for item in config.get("director_camera_events", [])}
        projection = str(config.get("projection", "equirectangular")).lower()
        wants_globe = projection == "globe" and ("earth_reveal" in actions or index == 0)
        if projection == "globe" and (globe_used or not wants_globe):
            config["projection"] = "equirectangular"
            for key in ("globe_radius_start", "globe_radius_end", "center_lon_start",
                        "center_lon_end", "center_lat_start", "center_lat_end",
                        "globe_to_map_start", "globe_to_map_end"):
                config.pop(key, None)
            projection = "equirectangular"
        elif projection == "globe":
            globe_used = True
        start = dict(config.get("framing_start") or config.get("framing") or {})
        end = dict(config.get("framing_end") or start)
        continuity_mode = "initial"
        if previous_end and projection == "equirectangular":
            inherited = dict(previous_end)
            if end and all(key in inherited and key in end for key in
                           ("lon_min", "lon_max", "lat_min", "lat_max")):
                old_span = max(float(inherited["lon_max"]) - float(inherited["lon_min"]),
                               float(inherited["lat_max"]) - float(inherited["lat_min"]), .001)
                new_span = max(float(end["lon_max"]) - float(end["lon_min"]),
                               float(end["lat_max"]) - float(end["lat_min"]), .001)
                old_center = ((float(inherited["lon_min"]) + float(inherited["lon_max"])) / 2,
                              (float(inherited["lat_min"]) + float(inherited["lat_max"])) / 2)
                new_center = ((float(end["lon_min"]) + float(end["lon_max"])) / 2,
                              (float(end["lat_min"]) + float(end["lat_max"])) / 2)
                center_jump = max(abs(new_center[0] - old_center[0]),
                                  abs(new_center[1] - old_center[1]))
                scale_ratio = max(old_span / new_span, new_span / old_span)
                # A transcontinental jump or >3x scale change is a semantic
                # composition change, not a camera move.  Use a clean map cut
                # at the shot boundary so the renderer never sweeps thousands
                # of high-LOD tiles or performs an arbitrary mega-zoom.
                if scale_ratio > 3.0 or center_jump > max(60.0, new_span * 1.35):
                    start = dict(end)
                    continuity_mode = "geographic_match_cut"
                else:
                    start = inherited
                    continuity_mode = "continuous_position"
            else:
                start = inherited
                continuity_mode = "continuous_position"
            config["framing_start"] = start
        if end:
            config["framing_end"] = end
            previous_end = dict(end)
        states.append({
            "shot": shot_id, "projection": projection,
            "start": start, "end": end,
            "actions": sorted(actions),
            "continuity_mode": continuity_mode,
        })
    record = {
        "schema": "vebay.global-camera-timeline.v1",
        "interpolation": "smoothstep_position_zero_boundary_velocity",
        "projection_transition": "matched_radial_wipe",
        "states": states,
    }
    map_layer["global_camera_timeline"] = record
    map_layer["projection_transition_mode"] = "matched_radial_wipe"
    return record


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


def _compile_camera_events(shot_config: dict[str, Any], actions: list[dict[str, Any]],
                           shot_duration: float) -> None:
    """Translate Gemini semantics into the map renderer's real camera fields."""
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
    framing_start = dict(shot_config.get("framing_start") or {})
    framing_end = dict(shot_config.get("framing_end") or framing_start)
    if framing_start and framing_end:
        if "push_in" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, .82)
        elif "pull_back" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, 1.35)
        elif "pan" in names:
            width = float(framing_start["lon_max"]) - float(framing_start["lon_min"])
            shot_config["framing_end"] = _scaled_framing(framing_end, .94, width * .28)
        elif "fly_to" in names:
            shot_config["framing_end"] = _scaled_framing(framing_end, .76)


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
    # Preserve explicit script cues and layer Gemini's synchronized accents on
    # top.  Previous builds replaced authored cues whenever Gemini added one,
    # then left cues in audio-less shots unresolved until final render.
    shot_sfx: dict[str, list[str]] = {
        shot["id"]: ([] if shot.get("sfx_policy") == "explicit_none"
                     else list(dict.fromkeys(shot.get("sfx", []))))
        for shot in timeline["shots"]
    }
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
    country_catalog = _canonical_country_catalog(episode, timeline)
    # Old director runs could persist labels such as "Norway Flag Badge" as
    # pseudo-countries. Resolve every surviving entry against Natural Earth and
    # collapse them before any new visual event is compiled. Authored timeline
    # data comes first so a stale compiled alias cannot replace its reveal
    # timing or border style on a later frontend rerun.
    normalized_countries: dict[str, dict[str, Any]] = {}
    country_candidates = (list(authored_map_layer.get("countries") or [])
                          + list(map_layer.get("countries") or []))
    for existing in country_candidates:
        resolved = _resolve_country(str(existing.get("name") or ""), country_catalog)
        key = resolved["iso_a3"] or resolved["name"].casefold()
        merged = normalized_countries.setdefault(key, dict(existing))
        # The first authored canonical entry owns timing and style. Later
        # Gemini aliases may only supply fields that are genuinely missing;
        # they must not redraw the same country or postpone its reveal.
        for field, value in existing.items():
            if field not in merged or merged[field] in (None, "", []):
                merged[field] = value
        merged.update({"name": resolved["name"], "iso_a3": resolved["iso_a3"],
                       "iso_a2": resolved["iso_a2"],
                       "boundary_source": "episode Natural Earth dataset"})
    map_layer["countries"] = list(normalized_countries.values())
    fps = int(timeline["fps"])
    photo_assets = [item for identifier, item in assets.items()
                    if requests.get(identifier, {}).get("kind") in {"historical_photo", "documentary_photo"}]
    flag_assets = [item for identifier, item in assets.items()
                   if requests.get(identifier, {}).get("kind") == "flag"]
    photo_layout_index = 0
    first_globe_shot_id = next((str(shot.get("id")) for shot in timeline.get("shots", [])
                                if str(map_layer.get("shots", {}).get(
                                    str(shot.get("id")), {}).get("projection", "")) == "globe"), None)

    def country_style(target: str, shot_id: str, delay: float, end: float,
                      *, flag: dict[str, Any] | None = None) -> dict[str, Any]:
        resolved = _resolve_country(target, country_catalog)
        name, iso_a3, iso_a2 = resolved["name"], resolved["iso_a3"], resolved["iso_a2"]
        countries = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("countries", [])
        item = next((entry for entry in countries
                     if (iso_a3 and str(entry.get("iso_a3", "")) == iso_a3)
                     or str(entry.get("name", "")).casefold() == name.casefold()), None)
        if item is None:
            hue = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:6], 16)
            color = [70 + (hue >> 16) % 110, 90 + (hue >> 8) % 120, 90 + hue % 120]
            item = {"name": name, "iso_a3": iso_a3, "iso_a2": iso_a2,
                    "boundary_source": "episode Natural Earth dataset",
                    "color": color, "alpha": 74,
                    "border_color": [255, 236, 172], "border_alpha": 245,
                    "border_width": 4,
                    "focus_dim_alpha": 30,
                    "reveal_shot": shot_id, "reveal_start": delay, "reveal_end": end,
                    "persist_after_reveal": True, "border_hold_glow": .72}
            countries.append(item)
        else:
            item.update({"name": name, "iso_a3": iso_a3, "iso_a2": iso_a2,
                         "boundary_source": "episode Natural Earth dataset"})
            item["persist_after_reveal"] = True
            item["border_hold_glow"] = float(item.get("border_hold_glow", .72))
            # A country continuity layer is governed by reveal_shot.  A
            # per-shot allowlist would hide it or make it redraw on every cut.
            item.pop("visible_shots", None)
        item.setdefault("focus_dim_alpha", 30)
        if flag:
            item.update({"flag_path": flag["path"], "flag_sha256": flag.get("sha256"),
                         "flag_license": flag.get("license"), "flag_source_url": flag.get("page_url"),
                         "flag_alpha": 176, "flag_scale_mode": "contain"})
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
            event("camera", beat_id, shot_id, camera, "COMPILED")
        if camera_actions:
            shot_config = config.setdefault("scene", {}).setdefault("map_layer", {}).setdefault("shots", {}).setdefault(shot_id, {})
            # Rebase on Gemini's immutable camera analysis on every compile.
            # Without this, repeated Generate clicks compound push-in scaling.
            if shot_id in base_camera_shots:
                shot_config.clear()
                shot_config.update(json.loads(json.dumps(base_camera_shots[shot_id])))
            shot_config["director_camera_events"] = camera_actions
            _compile_camera_events(shot_config, camera_actions, span)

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
                display_text = _viewer_text(graphic)
                if not display_text:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "no localized audience-facing label/title; internal target hidden")
                    continue
                overlays[shot_id].append({"type": ("data_callout" if kind == "data_callout" else "kinetic_popup"),
                                          "text": display_text,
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
                headline = _viewer_text(graphic)
                if not headline:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED",
                          "headline has no localized audience-facing copy")
                    continue
                overlays[shot_id].append({"type": "kinetic_headline",
                                          "text": headline,
                                          "accent_words": [max(0, len(headline.split()) - 1)],
                                          **base})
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
                    if (shot_id == first_globe_shot_id
                            and str(shot_map_config.get("projection", "")) == "globe"):
                        base["delay"] = max(base["delay"],
                                            float(shot_map_config.get("globe_to_map_start", .68)) + .04)
                        base["end"] = max(base["end"], min(.99, base["delay"] + .22))
                    # Photo evidence must remain readable on a phone.  Model
                    # event duration is only a narrative hint; turn it into a
                    # deterministic three-phase lifecycle measured in seconds
                    # so a long entrance cannot consume the whole popup.
                    entrance_sec = .42
                    requested_hold_sec = max(2.0, min(3.25,
                        float(graphic.get("duration", 0.0)) - entrance_sec - .42))
                    exit_sec = .42
                    available_sec = max(.0, (.985 - base["delay"]) * span)
                    if available_sec < entrance_sec + requested_hold_sec + exit_sec:
                        # Preserve a readable hold whenever the containing shot
                        # allows it; shorten transitions before shortening hold.
                        entrance_sec = min(entrance_sec, max(.18, available_sec * .16))
                        exit_sec = min(exit_sec, max(.18, available_sec * .16))
                    hold_sec = max(.0, available_sec - entrance_sec - exit_sec)
                    if available_sec >= 2.36:
                        hold_sec = max(2.0, min(requested_hold_sec, hold_sec))
                    lifecycle_sec = min(available_sec, entrance_sec + hold_sec + exit_sec)
                    base["reveal"] = max(.025, entrance_sec / span)
                    base["exit"] = max(.025, exit_sec / span)
                    base["end"] = min(.985, base["delay"] + lifecycle_sec / span)
                    base["entrance_sec"] = round(entrance_sec, 3)
                    base["minimum_hold_sec"] = round(hold_sec, 3)
                    base["exit_sec"] = round(exit_sec, 3)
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
                        **base,
                    })
                    event(kind, beat_id, shot_id, {**graphic, "asset_path": asset["path"]}, "COMPILED")
                else:
                    event(kind, beat_id, shot_id, graphic, "SKIPPED", "no verified researched photo resolved")
            elif kind in {"border_trace", "territory_fill", "flag_territory"}:
                requested_id = str(graphic.get("asset_id") or "").strip()
                flag = assets.get(requested_id) if kind == "flag_territory" and requested_id else None
                if flag and requests.get(requested_id, {}).get("kind") != "flag":
                    flag = None
                if (flag is None and kind == "flag_territory" and not requested_id
                        and flag_assets):
                    flag = flag_assets[0]
                if (kind == "flag_territory" and requested_id and flag is None
                        and requests.get(requested_id, {}).get("required")):
                    raise FileNotFoundError(
                        f"missing verified flag asset '{requested_id}' for country "
                        f"'{graphic.get('country') or graphic.get('target')}'")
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
                        # Clip the sourced flag into the verified country
                        # polygon as a low-opacity geographic texture. This
                        # preserves terrain and border readability and avoids
                        # a floating billboard or unrelated screen-space card.
                        style["flag_render_mode"] = "territory_texture"
                        style["flag_territory_alpha"] = 0.62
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
                            "shipping_flow": "shipping", "flight_path": "flight",
                            "missile_arc": "missile", "supply_route": "supply",
                            "ground_movement": "movement",
                        }
                        if semantic in semantic_to_type:
                            geometry["type"] = semantic_to_type[semantic]
                        geometry.update({
                            "direction": graphic.get("direction", geometry.get("direction", "forward")),
                            "glow_profile": graphic.get("glow_profile", "subtle"),
                            "start_label": graphic.get("start_label") or geometry.get("start_label", ""),
                            "end_label": graphic.get("end_label") or geometry.get("end_label", ""),
                            "flow_pulses": (3 if semantic in {"pipeline_flow", "shipping_flow"}
                                            else max(1, int(geometry.get("flow_pulses", 1)))),
                            "pulse_cycles": float(geometry.get("pulse_cycles", 2.4)),
                            "head_marker": semantic != "pipeline_flow",
                            "path_style": ("arc" if semantic in {"flight_path", "missile_arc"}
                                           else "dashed" if semantic == "supply_route" else "solid"),
                            "marker_kind": ({"flight_path": "aircraft", "missile_arc": "event",
                                             "shipping_flow": "ship",
                                             "supply_route": "logistics", "ground_movement": "unit"}
                                            .get(semantic, "arrowhead")),
                        })
                        if semantic == "flight_path":
                            geometry.update({"color": [72, 214, 255, 255], "width": 9,
                                             "entity_scale": .82, "route_altitude": 76000})
                        elif semantic == "shipping_flow":
                            geometry.update({"color": [255, 196, 64, 255], "width": 8,
                                             "entity_scale": .78, "route_altitude": 24000,
                                             "wake": True})
                        # Explicit SCRIPT.MD cues keep authority, while the
                        # director's visual event supplies their exact timing.
                        semantic_cues = {
                            "flight_path": "aircraft_pass_designed",
                            "shipping_flow": "naval_engine_designed",
                        }
                        semantic_cue = semantic_cues.get(semantic)
                        if semantic_cue and semantic_cue in shot_sfx.get(shot_id, []):
                            config.setdefault("audio", {}).setdefault(
                                "sfx_offsets", {}).setdefault(shot_id, {})[semantic_cue] = max(
                                    0.0, float(graphic["at"]) - shot_start)
                    event(kind, beat_id, shot_id,
                          {**graphic, "geometry_id": geometry.get("id"),
                           "source_id": geometry.get("source_id"),
                           "fact_status": geometry.get("fact_status")}, "COMPILED")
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
                        localized = _viewer_text(graphic)
                        if localized:
                            marker["label"] = localized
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
                continue
            resolved = SFX_MAP.get(cue)
            explicit_cues = list(shot.get("sfx", [])) if shot.get("sfx_policy") == "scripted" else []
            if explicit_cues:
                if resolved in explicit_cues:
                    config.setdefault("audio", {}).setdefault("sfx_offsets", {}).setdefault(
                        shot_id, {})[resolved] = max(0.0, float(audio["at"]) - shot_start)
                    event("audio", beat_id, shot_id, {**audio, "resolved_sfx": resolved},
                          "COMPILED", "timing applied to explicit SCRIPT.MD cue")
                else:
                    event("audio", beat_id, shot_id, audio, "SKIPPED",
                          "explicit SCRIPT.MD SFX cues have authority")
                continue
            if resolved:
                if resolved not in shot_sfx[shot_id]:
                    shot_sfx[shot_id].append(resolved)
                config.setdefault("audio", {}).setdefault("sfx_offsets", {}).setdefault(
                    shot_id, {})[resolved] = max(0.0, float(audio["at"]) - shot_start)
                event("audio", beat_id, shot_id, {**audio, "resolved_sfx": resolved}, "COMPILED")
            else:
                event("audio", beat_id, shot_id, audio, "SKIPPED", "cue not available in approved local SFX kit")

        transition = "hard_cut"
        if shot["start_frame"]:
            editorial[shot_id] = {"transition_in": {
                "kind": transition, "duration_sec": 0,
                "direction": 1, "audio_cut": "j_cut" if beat["purpose"] == "reveal" else "l_cut",
            }}

    # Map-only beats still need a readable editorial anchor. Gemini sometimes
    # schedules only geometry (route + marker) and leaves a full shot without
    # any on-screen copy even when SCRIPT.MD supplies a POPUP. Preserve the
    # authored wording as a restrained headline when no text graphic exists.
    text_kinds = {"kinetic_popup", "kinetic_headline", "data_callout", "area_comparison"}
    for shot in timeline["shots"]:
        shot_id = str(shot["id"])
        popup = str(shot.get("popup") or "").strip()
        if popup and not any(item.get("type") in text_kinds for item in overlays[shot_id]):
            overlays[shot_id].append({
                "type": "kinetic_headline", "text": popup,
                "delay": .10, "reveal": .18, "end": .92,
                "top": .16, "easing": "smoothstep",
                "transition_out": "hold",
            })
        schematic_route = any(
            route.get("reveal_shot") == shot_id
            and (route.get("schematic") or route.get("fact_status") == "illustrative")
            for route in (map_layer.get("routes") or [])
        )
        if schematic_route:
            headline = next((item for item in overlays[shot_id]
                             if item.get("type") == "kinetic_headline"), None)
            if headline is not None:
                headline["disclosure"] = "SƠ ĐỒ MINH HỌA"
    _sequence_focal_overlays(overlays)
    _compile_global_camera_timeline(map_layer, timeline)
    # The first geographic layer must pick up immediately after the globe
    # handoff. Authored late timings are capped rather than replaced, keeping
    # their order while removing a multi-second empty satellite hold.
    if first_globe_shot_id:
        first_camera = map_layer.get("shots", {}).get(first_globe_shot_id, {})
        handoff_end = float(first_camera.get("globe_to_map_end", .36))
        border_start = min(.58, handoff_end + .04)
        border_end = min(.78, border_start + .22)
        for country in map_layer.get("countries") or []:
            if str(country.get("reveal_shot") or "") != first_globe_shot_id:
                continue
            country["reveal_start"] = min(float(country.get("reveal_start", border_start)),
                                          border_start)
            country["reveal_end"] = min(float(country.get("reveal_end", border_end)),
                                        max(country["reveal_start"] + .14, border_end))
        marker_cursor = border_start + .10
        for marker in map_layer.get("markers") or []:
            if first_globe_shot_id not in (marker.get("visible_shots") or []):
                continue
            marker["reveal_start"] = min(float(marker.get("reveal_start", marker_cursor)),
                                         marker_cursor)
            marker["reveal_duration"] = min(.14, float(marker.get("reveal_duration", .12)))
            marker_cursor = min(border_end + .10, marker_cursor + .08)
    # Hide legacy technical marker copy that was never explicitly localized by
    # the director. Proper names remain available as source_label/provenance.
    for marker in map_layer.get("markers") or []:
        label = str(marker.get("label") or "").strip()
        if label and _INTERNAL_DISPLAY_TEXT.search(label):
            marker.setdefault("source_label", label)
            marker["label"] = ""

    sfx_choreography = _choreograph_sfx(config, timeline, shot_sfx)
    resolve_scripted_cues(
        episode / "audio" / "sfx",
        {cue for cues in shot_sfx.values() for cue in cues},
    )
    total_frames = int(timeline.get("total_frames") or max(
        (int(shot["end_frame"]) for shot in timeline["shots"]), default=0
    ))
    duration = float(total_frames) / float(timeline["fps"])
    bgm = generate_documentary_bed(episode, duration)
    config["overlays"] = overlays
    config["reference_edit_plan"] = compile_reference_edit_plan(timeline, overlays, map_layer)
    config["shot_sfx"] = shot_sfx
    config["shot_editorial"] = editorial
    config["editorial_auto"] = False
    if timeline.get("width") and timeline.get("height"):
        config.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [
            int(timeline["width"]), int(timeline["height"]),
        ]
    config["allow_automatic_memes"] = bool(config.get("allow_automatic_memes", False))
    config.setdefault("audio", {})["bgm"] = bgm["path"]
    config["audio"].setdefault("bgm_gain_db", -23.0)
    (episode / "reports").mkdir(parents=True, exist_ok=True)
    (episode / "reports" / "sfx_choreography.json").write_text(
        json.dumps(sfx_choreography, ensure_ascii=False, indent=2), encoding="utf-8"
    )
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
    missing_geography = [item for item in events
                         if item["status"] == "SKIPPED"
                         and item["kind"] in {"route", "frontline", "control_zone", "territory_spread"}]
    if missing_geography:
        details = ", ".join(f"{item['shot_id']}:{item['kind']}" for item in missing_geography)
        raise FileNotFoundError(
            f"Required geographic animation missing sourced geometry ({details}). "
            "Supply episode-local map_data.json with verified WGS84 points and provenance "
            "before rendering; see reports/animation_execution.json."
        )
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
