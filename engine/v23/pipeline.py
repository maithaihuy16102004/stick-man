"""VEBAY V23 Main Pipeline Adapter: compiles NarrativeBeats, stage modes, identity windows, overlays, SFX & Edit Plan."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .beat_compiler import compile_narrative_beats
from .country_identity_policy import compile_country_identity_windows
from .focal_budget import trim_hero_words
from .sound_director import diagnose_voice_rhythm, plan_v23_beat_sfx
from .stage_director import plan_stage_schedule


ROOT = Path(__file__).resolve().parents[2]


def _resolve_cutaway_overlay(
    beat: dict[str, Any],
    shot: dict[str, Any],
    folder: Path,
    map_layer: dict[str, Any],
    used_photos: set[str],
    anim: dict[str, Any],
) -> dict[str, Any] | None:
    """Resolve an active beat's cutaway diagram or photo_evidence overlay strictly within the beat window."""
    mode = str(beat.get("stage_mode") or "evidence_map")
    ev = dict(beat.get("map_evidence") or {})
    l0 = max(0.0, float(beat.get("local_start", 0.0)))
    l1 = min(1.0, float(beat.get("local_end", 1.0)))
    b_l0 = round(max(0.0, l0 + 0.02), 3)
    b_l1 = round(min(0.99, l1 - 0.015 if l1 < 0.99 else 1.0), 3)
    if b_l1 - b_l0 < 0.08:
        return None

    if mode == "cutaway":
        diag = dict(ev.get("diagram") or {})
        dtype = str(diag.get("type") or "").strip()
        if not dtype:
            return None
        ov = {
            "type": dtype,
            **{k: v for k, v in diag.items() if k != "type"},
            "delay": b_l0,
            "end": b_l1,
            "reveal": round(min(0.08, (b_l1 - b_l0) * 0.25), 3),
            "exit": 0.04,
            "transition_out": "fade",
            "art_direction": "curious_earth",
            "easing": str(anim.get("camera_easing") or "easeInOutCubic"),
            "origin": "v23_beat_cutaway",
        }
        if "top" not in ov and "y" not in ov:
            ov["top"] = 0.36
        return ov

    if mode == "photo_evidence":
        if bool(shot.get("suppress_auto_photo")):
            return None
        from engine.visual_asset_matcher import select_reference_photo

        photo_hit = select_reference_photo(
            folder, shot, map_layer=map_layer, used_urls=used_photos, allow_network=False,
        )
        if photo_hit is None:
            return None
        if photo_hit.get("source_url"):
            used_photos.add(str(photo_hit["source_url"]))
        rel_path = str(photo_hit.get("path") or "")
        if not rel_path or not (folder / rel_path).is_file():
            return None
        aspect = float(photo_hit.get("height", 720)) / max(1.0, float(photo_hit.get("width", 1280)))
        role_badge = str(photo_hit.get("role_badge") or "").strip()
        caption_txt = trim_hero_words(str(ev.get("photo_caption") or photo_hit.get("caption") or shot.get("popup") or ""), 6)
        return {
            "type": "documentary_photo_callout",
            "path": rel_path,
            "aspect": round(max(0.45, min(0.76, aspect)), 3),
            "credit": str(photo_hit.get("credit") or photo_hit.get("caption") or "Tư liệu thực địa"),
            "caption": caption_txt,
            "role_badge": role_badge,
            "asset_role": str(photo_hit.get("asset_role") or "authentic_reference"),
            "needs_illustrative_label": bool(photo_hit.get("needs_illustrative_label", False)),
            "geolocation_class": str(photo_hit.get("geolocation_class") or "CONTEXTUAL_ONLY"),
            "compose_style": "editorial_masked",
            "x": 0.16,
            "y": 0.40,
            "width": 0.68,
            "box_height": 0.34,
            "delay": b_l0,
            "end": b_l1,
            "reveal": round(min(0.08, (b_l1 - b_l0) * 0.25), 3),
            "exit": 0.04,
            "transition_out": "fade",
            "easing": str(anim.get("popup_easing") or "soft_pop"),
            "origin": "v23_beat_photo",
        }
    return None


def _ensure_pending_human_signoff(folder: Path) -> None:
    """Create honest PENDING signoff file if missing; never mark APPROVED automatically."""
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    signoff = reports / "human_review_signoff.json"
    if not signoff.is_file():
        signoff.write_text(
            json.dumps({
                "schema": "vebay.human-review.v1",
                "video_signature": None,
                "visual_status": "PENDING",
                "audio_status": "AUDIO_LISTENING_PENDING",
                "reviewer": "",
                "notes": "Auto-initialized PENDING by V23 pipeline; awaits real human visual & audio review.",
                "reviewed_at": None,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def apply_v23_to_timeline(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    folder: Path,
    *,
    seed: int = 23,
) -> dict[str, Any]:
    """Compile complete V23 story-performance timeline without breaking V19-V22 presets or on-disk map_data.json."""
    from engine.director_animation_compiler import compile_reference_edit_plan
    from engine.sfx_engine import materialize_episode_sfx

    name = str(preset.get("name") or "vebay_v23")
    styled = copy.deepcopy(timeline)
    styled["preset_config"] = copy.deepcopy(preset)
    styled["output_suffix"] = f"_{name}"
    styled["editorial_mode"] = "v23_story_performance"
    styled["art_direction_profile"] = str(preset.get("art_direction_profile") or "animated_editorial_earth_v23")
    if preset.get("country_identity"):
        styled["country_identity"] = copy.deepcopy(preset["country_identity"])
    if preset.get("map_visuals"):
        styled["map_visuals"] = copy.deepcopy(preset["map_visuals"])
    if preset.get("typography"):
        styled["typography"] = copy.deepcopy(preset["typography"])

    fps = max(1, int(styled.get("fps") or 60))
    shots = list(styled.get("shots") or [])
    map_layer = dict((styled.get("scene") or {}).get("map_layer") or {})
    anim = dict(preset.get("animation") or {})
    trans = dict(preset.get("transitions") or {})
    sfx_cfg = dict(preset.get("sfx") or {})

    compiled_pack = compile_narrative_beats(styled, folder, preset, seed=seed)
    if compiled_pack["validation_errors"]:
        raise ValueError(f"V23 NarrativeBeat validation errors: {compiled_pack['validation_errors']}")
    beats = list(compiled_pack["beats"])

    # Attach shot-level transitions cleanly from transitions config
    trans_cycle = list(trans.get("transition_cycle") or [trans.get("default") or "impact_zoom"])
    for idx, shot in enumerate(shots):
        shot.pop("progress", None)
        # Mark character policy updated for V23 procedural rendering while keeping legacy shot['characters'] empty
        shot["character_policy"] = "v23_procedural_actors"
        if idx > 0:
            kind = str(trans_cycle[(idx - 1) % len(trans_cycle)])
            shot["transition_in"] = {
                "kind": kind,
                "duration_frames": int(trans.get("duration_frames", 12)),
                "duration_sec": float(trans.get("duration_sec", 0.20)),
                "audio_cut": str(trans.get("audio_cut", "j_cut")),
                "j_cut_sec": float(trans.get("j_cut_sec", 0.14)),
                "direction": str(trans.get("direction", "right")),
                "strength": float(trans.get("strength", 0.06)),
            }

    # Plan stage anchors + contextual country identity windows in-memory (NEVER overwrite disk map_data.json!)
    stage_report = plan_stage_schedule(beats)
    countries = [dict(c) for c in (map_layer.get("countries") or []) if isinstance(c, dict)]
    id_report = compile_country_identity_windows(beats, shots, countries, fps=fps, preset=preset)
    windows_by_iso = id_report["windows_by_iso"]
    for c in countries:
        iso = str(c.get("iso_a3") or "").upper()
        c["flag_render_mode"] = "contextual_windows"
        c["persist_after_reveal"] = False
        c["flag_territory_alpha"] = 0.24
        c["identity_windows"] = windows_by_iso.get(iso, [])
    map_layer["countries"] = countries
    styled.setdefault("scene", {})["map_layer"] = map_layer

    # Attach cutaway & photo_evidence overlays ONLY for matching beat windows + group beats under shots
    beats_by_shot: dict[str, list[dict[str, Any]]] = {}
    used_photos: set[str] = set()
    for b in beats:
        beats_by_shot.setdefault(str(b["shot_id"]), []).append(b)
    for shot in shots:
        sid = str(shot["id"])
        shot_beats = beats_by_shot.get(sid, [])
        shot["narrative_beats"] = shot_beats
        new_ovs: list[dict[str, Any]] = []
        for b in shot_beats:
            ov = _resolve_cutaway_overlay(b, shot, folder, map_layer, used_photos, anim)
            if ov is not None:
                new_ovs.append(ov)
        shot["overlays"] = new_ovs

    styled["narrative_beats"] = beats
    styled["v23_stage_schedule"] = stage_report
    styled["v23_country_identity_audit"] = {"violations": id_report["violations"]}

    # Event-driven SFX strictly bound to real beats (no orphan/fake events)
    sfx_plan = plan_v23_beat_sfx(beats, preset)
    sfx_events = sfx_plan["sfx_events"]
    if sfx_events:
        materialize_episode_sfx(folder, {str(e["cue"]) for e in sfx_events}, ROOT)
        for shot in shots:
            shot_cues = [str(e["cue"]) for e in sfx_events if e["shot_id"] == shot["id"]]
            shot["sfx"] = list(dict.fromkeys(shot_cues))
    audio_cfg = styled.setdefault("audio", {})
    audio_cfg["sfx_events"] = sfx_events
    audio_cfg["intentional_silence_windows"] = sfx_plan["intentional_silence_windows"]
    audio_cfg["sfx_mix"] = {
        "volume": float(sfx_cfg.get("volume", 0.20)),
        "duck_under_voice": bool(sfx_cfg.get("duck_under_voice", True)),
        "duck_threshold": float(sfx_cfg.get("duck_threshold", 0.016)),
        "duck_ratio": float(sfx_cfg.get("duck_ratio", 3.8)),
        "cinema_bgm_bed": bool(sfx_cfg.get("cinema_bgm_bed", True)),
    }
    styled["v23_voice_diagnostics"] = diagnose_voice_rhythm(folder, beats, styled)

    # Compile auditable shot_edit_plan (with no synthetic payoff_lock filler events!)
    overlays_map = {str(s["id"]): copy.deepcopy(list(s.get("overlays") or [])) for s in shots}
    plan = compile_reference_edit_plan(styled, overlays_map, map_layer, preset=preset)
    plan["sfx_events"] = list(sfx_events)

    bench_dir = folder / "reports" / "benchmarks" / name
    bench_dir.mkdir(parents=True, exist_ok=True)
    (bench_dir / "shot_edit_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (bench_dir / "v23_beats_report.json").write_text(
        json.dumps({
            "schema": "vebay.v23.beats-report.v1",
            "authored_source": compiled_pack["authored_source"],
            "beat_count": len(beats),
            "stage_schedule": stage_report,
            "country_identity_violations": id_report["violations"],
            "voice_diagnostics": styled["v23_voice_diagnostics"],
            "intentional_silence_windows": sfx_plan["intentional_silence_windows"],
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _ensure_pending_human_signoff(folder)
    return styled


def rescale_v23_beats_for_profile(timeline: dict[str, Any], old_fps: int, new_fps: int) -> None:
    """Rescale V23 beat frame & second boundaries accurately when build_episode switches profile FPS (e.g., 60 -> 30)."""
    ratio = float(new_fps) / max(1, int(old_fps))
    shots_by_id = {str(s["id"]): s for s in (timeline.get("shots") or [])}
    beats = list(timeline.get("narrative_beats") or [])
    for idx, b in enumerate(beats):
        sid = str(b.get("shot_id") or "")
        sh = shots_by_id.get(sid)
        if not sh:
            continue
        sh_sf = int(sh["start_frame"])
        sh_ef = int(sh["end_frame"])
        sh_span = max(2, sh_ef - sh_sf)
        l0 = float(b.get("local_start", 0.0))
        l1 = float(b.get("local_end", 1.0))
        b["start_frame"] = sh_sf + round(l0 * sh_span)
        b["end_frame"] = sh_ef if (idx == len(beats) - 1 or beats[idx + 1].get("shot_id") != sid) else (sh_sf + round(l1 * sh_span))
        # Ensure contiguity with previous beat inside the same shot
        if idx > 0 and beats[idx - 1].get("shot_id") == sid:
            b["start_frame"] = beats[idx - 1]["end_frame"]
        b["end_frame"] = max(b["start_frame"] + 2, min(sh_ef, b["end_frame"]))
        b["start_s"] = round(b["start_frame"] / new_fps, 4)
        b["duration_s"] = round((b["end_frame"] - b["start_frame"]) / new_fps, 4)
    for sh in timeline.get("shots") or []:
        sid = str(sh["id"])
        sh["narrative_beats"] = [b for b in beats if str(b.get("shot_id")) == sid]
    # Recompute exact SFX timing cleanly from rescaled beats while keeping cue selections
    for b in beats:
        for sc in b.get("sfx_cues") or []:
            if b.get("narrative_role") == "hook":
                sc["at_seconds"] = round(b["start_s"] + 0.03, 3)
            else:
                sc["at_seconds"] = round(b["start_s"] + min(0.15, b["duration_s"] * 0.12), 3)


def sync_v23_after_profile_rescale(folder: Path, timeline: dict[str, Any]) -> None:
    """Re-synchronize V23 shot_edit_plan.json & audio.sfx_events after profile B/C/D FPS scaling."""
    from engine.director_animation_compiler import compile_reference_edit_plan
    from engine.sfx_engine import materialize_episode_sfx

    preset = dict(timeline.get("preset_config") or {})
    if not preset.get("enable_v23"):
        return
    name = str(preset.get("name") or "vebay_v23")
    fps = max(1, int(timeline.get("fps") or 30))
    rescale_v23_beats_for_profile(timeline, old_fps=fps, new_fps=fps)
    beats = list(timeline.get("narrative_beats") or [])
    sfx_plan = plan_v23_beat_sfx(beats, preset)
    sfx_events = sfx_plan["sfx_events"]
    if sfx_events:
        materialize_episode_sfx(folder, {str(e["cue"]) for e in sfx_events}, ROOT)
        for sh in timeline.get("shots") or []:
            sh["sfx"] = list(dict.fromkeys(str(e["cue"]) for e in sfx_events if e["shot_id"] == sh["id"]))
    timeline.setdefault("audio", {})["sfx_events"] = sfx_events
    timeline["audio"]["intentional_silence_windows"] = sfx_plan["intentional_silence_windows"]

    shots = list(timeline.get("shots") or [])
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    overlays_map = {str(s["id"]): copy.deepcopy(list(s.get("overlays") or [])) for s in shots}
    plan = compile_reference_edit_plan(timeline, overlays_map, map_layer, preset=preset)
    plan["sfx_events"] = list(sfx_events)

    bench_dir = folder / "reports" / "benchmarks" / name
    bench_dir.mkdir(parents=True, exist_ok=True)
    (bench_dir / "shot_edit_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "episode_timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
