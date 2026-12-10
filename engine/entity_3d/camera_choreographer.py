"""CameraChoreographer: compiles Malacca 3-stage 3D camera choreography and editorial polish."""
from __future__ import annotations

from typing import Any

from . import CameraKeyframeIntent, Entity3DPlan
from .entity_director import (
    DEFAULT_SEED,
    VERIFIED_HEADING_OFFSET_DEG,
    build_malacca_stage_effects,
    compile_malacca_entities,
)


def compile_malacca_camera_beats(
    timeline: dict[str, Any],
    *,
    channel_lon: float = 103.75,
    channel_lat: float = 1.14,
    channel_bearing_deg: float = 105.0,
) -> list[CameraKeyframeIntent]:
    """Generate continuous 3-stage camera intents locked to SHOT_01..03 voice timing."""
    fps = max(1, int(timeline.get("fps") or 30))
    total_frames = max(1, int(timeline.get("total_frames") or 520))
    total_s = total_frames / fps

    shots = list(timeline.get("shots") or [])
    s1_end = float(shots[0]["end_frame"]) / fps if len(shots) >= 1 else 5.167
    s2_end = float(shots[1]["end_frame"]) / fps if len(shots) >= 2 else 11.167

    def beat(
        bid: str,
        intent: str,
        time_s: float,
        lon: float,
        lat: float,
        target_mode: str,
        range_m: float,
        heading_deg: float,
        pitch_deg: float,
        *,
        transition_type: str = "continuous",
        hide_macro_badges: bool = False,
        enforce_hero_target_frac: bool = False,
    ) -> CameraKeyframeIntent:
        t = max(0.0, min(total_s, float(time_s)))
        return CameraKeyframeIntent(
            beat_id=bid,
            intent=intent,
            t_norm=round(t / max(1e-6, total_s), 5),
            time_s=round(t, 4),
            lon=round(lon, 6),
            lat=round(lat, 6),
            target_mode=target_mode,
            range_m=round(range_m, 2),
            heading_deg=round(heading_deg, 2),
            pitch_deg=round(pitch_deg, 2),
            fov_deg=44.0,
            transition_type=transition_type,
            hide_macro_badges=hide_macro_badges,
            hero_screen_target_frac=(0.15, 0.27),
            enforce_hero_target_frac=enforce_hero_target_frac,
        )

    axis_hdg = (channel_bearing_deg - 18.0) % 360.0
    t_b4_open = min(s2_end - 3.60, s1_end + 0.06)
    t_b4b_orbit = max(t_b4_open + 0.80, s2_end - 4.70)
    t_b4c_ship = max(t_b4b_orbit + 0.12, s2_end - 4.45)
    t_b4d_turn = max(t_b4c_ship + 0.90, s2_end - 2.98)
    t_b4e_apex = max(t_b4d_turn + 0.45, s2_end - 1.66)
    t_b5_cut = max(t_b4e_apex + 0.04, s2_end - 1.60)

    return [
        # Stage 1 (0.00..s1_end): Symmetric gate hook -> regional funnel reveal -> immediate Phillip Channel caliper dive
        beat("B1_HOOK_THREAT", "entity_chase_follow", 0.0, 103.7095, 1.1376, "geo", 1360.0, 83.0, -23.5, hide_macro_badges=True),
        beat("B1_HOOK_SQUEEZE", "entity_chase_follow", 1.08, 103.7165, 1.1384, "geo", 880.0, 84.0, -18.5, hide_macro_badges=True),
        beat("B2_FUNNEL_REVEAL", "globe_establish", 1.12, 103.10, 1.55, "geo", 1120000.0, 0.0, -76.0, transition_type="altitude_pullback_reveal", hide_macro_badges=False),
        beat("B2_FUNNEL_SETTLE", "globe_establish", 2.32, 103.46, 1.30, "geo", 680000.0, 13.5, -70.0, hide_macro_badges=False),
        beat("B2_FUNNEL_HOLD", "globe_establish", 3.802, 103.48, 1.28, "geo", 665000.0, 14.0, -70.0, hide_macro_badges=False),
        beat("B2B_CHANNEL_APPROACH", "dive_transition", 3.814, 103.736, 1.141, "geo", 4250.0, axis_hdg, -46.0, transition_type="dive_reveal", hide_macro_badges=True),
        beat("B3_WIPE_IN", "bottleneck_axis_look", max(4.35, s1_end - 0.18), 103.738, 1.1414, "geo", 4000.0, axis_hdg, -45.0, transition_type="continuous", hide_macro_badges=True),
        # Stage 2 (s1_end..s2_end): Immediate 2.8km caliper -> 400m ship scale bracket -> low-oblique bend -> cutaway
        beat("B4_CALIPER_OPEN", "cutaway_macro_lock", t_b4_open, 103.739, 1.1415, "geo", 3750.0, (axis_hdg + 6.0) % 360.0, -44.0, transition_type="turntable_scale_morph", hide_macro_badges=True),
        beat("B4B_CALIPER_ORBIT", "cutaway_macro_lock", t_b4b_orbit, 103.743, 1.1420, "geo", 3250.0, (axis_hdg + 12.0) % 360.0, -40.0, hide_macro_badges=True),
        beat("B4B_SHIP_BRACKET", "bottleneck_axis_look", t_b4c_ship, channel_lon, channel_lat, "hero_entity", 1680.0, (axis_hdg + 16.0) % 360.0, -29.0, transition_type="dive_reveal", hide_macro_badges=True, enforce_hero_target_frac=True),
        beat("B4C_CHANNEL_TURN", "bottleneck_axis_look", t_b4d_turn, channel_lon, channel_lat, "hero_entity", 1460.0, (channel_bearing_deg + 22.0) % 360.0, -23.0, transition_type="dive_reveal", hide_macro_badges=True, enforce_hero_target_frac=True),
        beat("B4D_TURN_APEX", "bottleneck_axis_look", t_b4e_apex, channel_lon, channel_lat, "hero_entity", 1320.0, (channel_bearing_deg + 14.0) % 360.0, -22.0, hide_macro_badges=True, enforce_hero_target_frac=True),
        beat("B5_CUTAWAY_PROFILE", "cutaway_macro_lock", t_b5_cut, 103.7492, 1.1436, "geo", 2150.0, 80.5, -34.0, transition_type="turntable_scale_morph", hide_macro_badges=True),
        beat("B5_CUTAWAY_HOLD", "cutaway_macro_lock", s2_end - 0.03, 103.7576, 1.1450, "geo", 2150.0, 80.5, -34.0, hide_macro_badges=True),
        # Stage 3 (s2_end..total_s): Grounding -> convoy braking chain -> jam settle -> Eurasian port shutdown cascade
        beat("B6_INCIDENT_CHOKE", "parallel_tracking_pass", s2_end + 0.02, channel_lon, channel_lat, "hero_entity", 1540.0, 252.0, -36.0, transition_type="horizon_pitch_tilt", hide_macro_badges=True, enforce_hero_target_frac=True),
        beat("B7_CONVOY_BRAKE", "foreground_parallax_pass", s2_end + 1.34, channel_lon, channel_lat, "hero_entity", 1660.0, 264.0, -40.0, transition_type="terrain_occlusion_reveal", hide_macro_badges=True, enforce_hero_target_frac=False),
        beat("B7_JAM_SETTLE", "foreground_parallax_pass", s2_end + 2.070, channel_lon, channel_lat, "hero_entity", 1665.0, 264.2, -40.0, hide_macro_badges=True, enforce_hero_target_frac=False),
        beat("B8_CASCADE_STAGE", "altitude_pullback_payoff", s2_end + 2.082, 78.0, 19.0, "geo", 13400000.0, 0.0, -88.0, transition_type="altitude_pullback_reveal", hide_macro_badges=False),
        beat("B8B_FINAL_LOCK", "altitude_pullback_payoff", max(s2_end + 2.30, total_s - 0.85), 78.0, 19.0, "geo", 13750000.0, 0.0, -88.0, hide_macro_badges=False),
        beat("B8_GLOBAL_PAYOFF_END", "altitude_pullback_payoff", total_s, 78.0, 19.0, "geo", 13760000.0, 0.0, -88.0, hide_macro_badges=False),
    ]


def schedule_preset_compliant_sfx(candidates: list[dict[str, Any]], preset: dict[str, Any]) -> list[dict[str, Any]]:
    """Enforce preset max_foreground_sfx_per_shot, min_sfx_gap_seconds, boundary_gap_seconds, and max_total_sfx."""
    sfx_cfg = dict(preset.get("sfx") or {})
    max_fg = max(0, int(sfx_cfg.get("max_foreground_sfx_per_shot", 1)))
    min_fg_gap = max(0.25, float(sfx_cfg.get("min_sfx_gap_seconds", 2.6)))
    boundary_gap = max(0.25, float(sfx_cfg.get("boundary_gap_seconds", 1.1)))
    max_total = max(1, int(sfx_cfg.get("max_total_sfx", 12)))

    ordered = sorted(
        (dict(item) for item in candidates),
        key=lambda e: (-int(e.get("_priority", 50 if e.get("role") == "foreground_accent" else 40)), float(e.get("at_seconds", 0.0))),
    )
    transitions: list[dict[str, Any]] = []
    foregrounds: list[dict[str, Any]] = []
    fg_per_shot: dict[str, int] = {}

    for item in ordered:
        if str(item.get("role") or "") != "transition":
            continue
        at_s = float(item.get("at_seconds", 0.0))
        if any(abs(at_s - float(prev["at_seconds"])) < boundary_gap for prev in transitions):
            continue
        clean = {k: v for k, v in item.items() if not str(k).startswith("_")}
        clean["at_seconds"] = round(at_s, 3)
        transitions.append(clean)

    for item in ordered:
        if str(item.get("role") or "") != "foreground_accent":
            continue
        sid = str(item.get("shot_id") or "")
        at_s = float(item.get("at_seconds", 0.0))
        if fg_per_shot.get(sid, 0) >= max_fg:
            continue
        if any(abs(at_s - float(prev["at_seconds"])) < min_fg_gap for prev in foregrounds):
            continue
        if any(abs(at_s - float(tr["at_seconds"])) < boundary_gap for tr in transitions):
            continue
        clean = {k: v for k, v in item.items() if not str(k).startswith("_")}
        clean["at_seconds"] = round(at_s, 3)
        foregrounds.append(clean)
        fg_per_shot[sid] = fg_per_shot.get(sid, 0) + 1

    combined = sorted([*transitions, *foregrounds], key=lambda e: float(e["at_seconds"]))
    return combined[:max_total]


def polish_malacca_3d_timeline(styled: dict[str, Any], preset: dict[str, Any]) -> None:
    """Enforce clean visual hierarchy, distinct 3-stage scene modes, aligned SFX beats, and zero overlap on 3D timeline."""
    preset_name = str(preset.get("name") or "vebay_v23_3d")
    j_cut_sec = float((preset.get("transitions") or {}).get("j_cut_sec", 0.14))
    map_layer = styled.setdefault("scene", {}).setdefault("map_layer", {})
    map_layer["military_assets"] = []
    map_layer["markers"] = []
    map_layer["zones"] = []
    map_layer["events"] = []
    map_layer["fronts"] = []

    kept_countries = []
    for c_item in map_layer.get("countries") or []:
        iso = str(c_item.get("iso_a3") or c_item.get("id") or "").upper()
        if "IDN" in iso:
            continue
        c_item["show_polygon_flag_texture"] = False
        c_item["show_territory_fill"] = False
        c_item["flag_render_mode"] = "subtle_outline"
        c_item["border_alpha"] = 165
        c_item["border_width"] = 2.0
        c_item["visible_shots"] = ["SHOT_01"]
        c_item["persist_after_reveal"] = False
        c_item["show_round_flag_badge"] = True
        if "MYS" in iso:
            c_item["flag_lon"] = 102.2
            c_item["flag_lat"] = 2.05
            c_item["label_lon"] = 102.2
            c_item["label_lat"] = 2.05
            c_item["badge_offset"] = [-24, 34]
            c_item["reveal_start"] = 0.30
            c_item["reveal_end"] = 0.38
        elif "SGP" in iso:
            c_item["flag_lon"] = 103.86
            c_item["flag_lat"] = 1.30
            c_item["label_lon"] = 103.86
            c_item["label_lat"] = 1.30
            c_item["badge_offset"] = [48, -28]
            c_item["reveal_start"] = 0.33
            c_item["reveal_end"] = 0.41
        kept_countries.append(c_item)
    map_layer["countries"] = kept_countries

    for rt in map_layer.get("routes") or []:
        if "malacca" in str(rt.get("id") or "").lower() or rt.get("type") == "shipping":
            rt["reveal_shot"] = "SHOT_01"
            rt["visible_shots"] = ["SHOT_01", "SHOT_02"]
            rt["reveal_start"] = 0.21
            rt["reveal_end"] = 0.31
            rt["pulse_count"] = 0
            rt["focus_halo"] = False

    stage_modes = [
        ("map_studio_stage", "disabled_map_only"),
        ("entity3d_cutaway_stage", "disabled_3d_stage"),
        ("entity3d_cascade_stage", "disabled_3d_stage"),
    ]
    shots_3d = list(styled.get("shots") or [])
    for idx, shot in enumerate(shots_3d):
        shot["popup"] = ""
        if idx < len(stage_modes):
            shot["scene_type"] = stage_modes[idx][0]
            shot["character_policy"] = stage_modes[idx][1]
        kept_overlays = []
        for ov in list(shot.get("overlays") or []):
            ov_type = str(ov.get("type") or "")
            if ov_type in {"strait_width_caliper", "documentary_photo_callout", "map_tape_label"}:
                continue
            ov_copy = dict(ov)
            if "top" in ov_copy:
                ov_copy["top"] = round(max(0.200, float(ov_copy.get("top", 0.200))), 4)
            if ov_type == "editorial_stat_hero":
                ov_copy.pop("pictogram_share", None)
                if idx == 0:
                    ov_copy["top"] = 0.190
                    ov_copy["delay"] = 0.24
                    ov_copy["end"] = 0.68
                else:
                    ov_copy["delay"] = 0.0
            if idx == 1 and ov_type == "kinetic_headline":
                ov_copy["top"] = 0.202
                ov_copy["delay"] = 0.0
                ov_copy["end"] = 0.13
            if idx == 2 and ov_type == "kinetic_headline":
                ov_copy["top"] = 0.202
                ov_copy["delay"] = 0.36
                ov_copy["end"] = 1.0
            kept_overlays.append(ov_copy)
        shot["overlays"] = kept_overlays
        if idx > 0:
            shot["transition_in"] = {
                "kind": "hard_cut",
                "audio_cut": str((preset.get("transitions") or {}).get("audio_cut", "j_cut")),
                "j_cut_sec": j_cut_sec,
                "source": f"preset:{preset_name}",
            }

    if len(shots_3d) >= 3:
        fps_tl = max(1, int(styled.get("fps") or 60))
        s1_id = str(shots_3d[0]["id"])
        s2_id = str(shots_3d[1]["id"])
        s3_id = str(shots_3d[2]["id"])
        s1_e = float(shots_3d[0]["end_frame"]) / fps_tl
        s2_e = float(shots_3d[1]["end_frame"]) / fps_tl
        total_tl_s = max(1, int(styled.get("total_frames") or 520)) / fps_tl
        candidates = [
            {"shot_id": s1_id, "cue": "marimba_accent", "at_seconds": 0.04, "event_type": "hook_open", "role": "foreground_accent", "gain_db": -4.5, "_priority": 100},
            {"shot_id": s1_id, "cue": "soft_swoosh", "at_seconds": 1.12, "event_type": "route_reveal", "role": "transition", "gain_db": -5.5, "_priority": 70},
            {"shot_id": s2_id, "cue": "soft_swoosh", "at_seconds": round(s1_e + 0.04, 3), "event_type": "transition", "role": "transition", "gain_db": -5.5, "_priority": 65},
            {"shot_id": s2_id, "cue": "tiny_chime", "at_seconds": round(s2_e - 1.60, 3), "event_type": "data_reveal", "role": "foreground_accent", "gain_db": -4.8, "_priority": 85},
            {"shot_id": s3_id, "cue": "soft_pop", "at_seconds": round(s2_e + 0.14, 3), "event_type": "evidence_reveal", "role": "transition", "gain_db": -5.2, "_priority": 75},
            {"shot_id": s3_id, "cue": "marimba_accent", "at_seconds": round(total_tl_s - 3.05, 3), "event_type": "comparison_reveal", "role": "foreground_accent", "gain_db": -4.5, "_priority": 90},
        ]
        sfx_events = schedule_preset_compliant_sfx(candidates, preset)
        styled.setdefault("audio", {})["sfx_events"] = sfx_events
        for sh in shots_3d:
            sid = str(sh["id"])
            sh["sfx"] = list(dict.fromkeys(str(e["cue"]) for e in sfx_events if e["shot_id"] == sid))


def compile_malacca_entity3d_plan(
    timeline: dict[str, Any],
    preset: dict[str, Any],
    *,
    episode_id: str,
) -> Entity3DPlan:
    from .body_shot_director import compile_body_shot_plan

    entities, calipers, coastal_stage = compile_malacca_entities(timeline)
    cal = calipers[0]
    beats = compile_malacca_camera_beats(
        timeline,
        channel_lon=cal.anchor_lon,
        channel_lat=cal.anchor_lat,
        channel_bearing_deg=cal.channel_bearing_deg,
    )
    stage_effects = build_malacca_stage_effects(
        timeline,
        channel_lon=cal.anchor_lon,
        channel_lat=cal.anchor_lat,
    )
    fps_tl = max(1, int(timeline.get("fps") or 30))
    shots = list(timeline.get("shots") or [])
    cur_t = 0.0
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        sf = sh.get("start_frame")
        ef = sh.get("end_frame")
        if sf is not None and ef is not None and int(ef) > int(sf):
            s0, s1 = int(sf) / fps_tl, int(ef) / fps_tl
        else:
            s0 = float(sh.get("start_s") or cur_t)
            s1 = float(sh.get("end_s") or (s0 + float(sh.get("duration_s") or 5.0)))
        cur_t = s1
        narration = str(sh.get("spoken_text") or sh.get("narration") or sh.get("voice") or sh.get("text") or "").strip()
        compiled_bd = compile_body_shot_plan(
            shot_id=sid,
            shot_index=idx,
            shot_start_s=s0,
            shot_end_s=s1,
            narration_text=narration,
            domain="maritime",
            has_entity=True,
            has_route=True,
            text_overlay=str(sh.get("popup") or ""),
            sfx_id=(sh.get("sfx") or [""])[0] if isinstance(sh.get("sfx"), list) and sh.get("sfx") else "",
        )
        sh["body_director"] = compiled_bd["metadata"]
    return Entity3DPlan(
        schema="vebay.entity3d-plan.v1",
        episode_id=episode_id,
        seed=DEFAULT_SEED,
        heading_offset_deg=VERIFIED_HEADING_OFFSET_DEG,
        entity_render_profile=str(preset.get("entity_render_profile") or "cinematic_3d_v23"),
        map_render_profile=str(preset.get("map_render_profile") or "geospatial_cinematic_v23"),
        transition_profile=str(preset.get("transition_profile") or "spatial_transition_v23"),
        in_video_attribution=bool(preset.get("in_video_attribution", False)),
        entities=entities,
        camera_beats=beats,
        calipers=calipers,
        coastal_geometry=coastal_stage,
        stage_effects=stage_effects,
    )
