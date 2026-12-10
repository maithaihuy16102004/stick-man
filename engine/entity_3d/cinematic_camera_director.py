"""Generalized data-driven Cinematic Camera Director (VEBAY V23.2).

Compiles narrative-driven, multi-rig, 3-phase camera plans and runtime beats
strictly from domain physics, route geometry, shot durations, overlays, country
anchors, and VO semantics -- without hardcoding episode IDs or coordinates.
"""
from __future__ import annotations

import copy
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

CAMERA_DIRECTOR_VERSION = "v23.2"

BODY_PHASE_THRESHOLD_S = 3.8
MAX_UNJUSTIFIED_COMPOSITION_S = 2.8
DEFAULT_SETTLE_SECONDS = 0.65
COMPLEX_TRANSITION_COOLDOWN_S = 6.0

# 15 core camera rigs + locked_oblique settle hold
CAMERA_RIGS: Dict[str, Dict[str, Any]] = {
    "globe_establish": {
        "default_scale": "wide",
        "pitch_range": (-52.0, -38.0),
        "default_heading_mode": "oblique_azimuth_offset",
        "default_motion": "slow_push_orbit",
        "supports_hero_lock": False,
        "reason_category": "locate",
    },
    "orbital_follow": {
        "default_scale": "close",
        "pitch_range": (-34.0, -18.0),
        "default_heading_mode": "entity_forward_three_quarter",
        "default_motion": "orbital_escort",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "nadir_evidence": {
        "default_scale": "medium",
        "pitch_range": (-80.0, -68.0),
        "default_heading_mode": "north_up_evidence",
        "default_motion": "evidence_lock_drift",
        "supports_hero_lock": False,
        "reason_category": "prove",
    },
    "low_oblique_reveal": {
        "default_scale": "medium",
        "pitch_range": (-44.0, -24.0),
        "default_heading_mode": "route_tangent_offset",
        "default_motion": "oblique_glide",
        "supports_hero_lock": False,
        "reason_category": "locate",
    },
    "terrain_skimming": {
        "default_scale": "medium_close",
        "pitch_range": (-25.0, -15.0),
        "default_heading_mode": "route_tangent_offset",
        "default_motion": "low_altitude_skim",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "leading_three_quarter": {
        "default_scale": "close",
        "pitch_range": (-26.0, -16.0),
        "default_heading_mode": "entity_leading_three_quarter",
        "default_motion": "oncoming_lead_track",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "side_tracking": {
        "default_scale": "medium_close",
        "pitch_range": (-28.0, -17.0),
        "default_heading_mode": "entity_beam_side",
        "default_motion": "parallel_track",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "rear_chase": {
        "default_scale": "medium_close",
        "pitch_range": (-28.0, -17.0),
        "default_heading_mode": "entity_rear_chase",
        "default_motion": "wake_contrail_chase",
        "supports_hero_lock": True,
        "reason_category": "prove",
    },
    "foreground_parallax_pass": {
        "default_scale": "medium_close",
        "pitch_range": (-28.0, -16.0),
        "default_heading_mode": "route_tangent_offset",
        "default_motion": "multi_layer_parallax_pass",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "orbit_reveal": {
        "default_scale": "medium",
        "pitch_range": (-42.0, -24.0),
        "default_heading_mode": "bounded_orbit_arc",
        "default_motion": "curved_orbit",
        "supports_hero_lock": True,
        "reason_category": "prove",
    },
    "entity_pass_wipe": {
        "default_scale": "close",
        "pitch_range": (-24.0, -14.0),
        "default_heading_mode": "entity_lateral_wipe",
        "default_motion": "foreground_wipe_pass",
        "supports_hero_lock": True,
        "reason_category": "scale_speed",
    },
    "route_flythrough": {
        "default_scale": "medium",
        "pitch_range": (-40.0, -24.0),
        "default_heading_mode": "route_tangent_aligned",
        "default_motion": "corridor_flythrough",
        "supports_hero_lock": False,
        "reason_category": "locate",
    },
    "macro_to_micro": {
        "default_scale": "medium",
        "pitch_range": (-48.0, -26.0),
        "default_heading_mode": "corridor_approach_arc",
        "default_motion": "two_stage_descent",
        "supports_hero_lock": False,
        "reason_category": "locate",
    },
    "micro_to_macro_payoff": {
        "default_scale": "wide",
        "pitch_range": (-50.0, -28.0),
        "default_heading_mode": "payoff_panoramic_pullback",
        "default_motion": "decelerating_pullback",
        "supports_hero_lock": False,
        "reason_category": "conclude",
    },
    "turntable_scale_reveal": {
        "default_scale": "medium_close",
        "pitch_range": (-38.0, -24.0),
        "default_heading_mode": "bounded_orbit_arc",
        "default_motion": "caliper_turntable_arc",
        "supports_hero_lock": True,
        "reason_category": "prove",
    },
    "locked_oblique": {
        "default_scale": "medium_close",
        "pitch_range": (-46.0, -22.0),
        "default_heading_mode": "settle_hold_angle",
        "default_motion": "decelerated_settle",
        "supports_hero_lock": True,
        "reason_category": "conclude",
    },
}

MOTIVATED_TRANSITIONS: Tuple[str, ...] = (
    "entity_pass_wipe",
    "cloud_occlusion_wipe",
    "terrain_ridge_wipe",
    "contrail_route_match_cut",
    "map_to_model_match_cut",
    "heading_match_cut",
    "altitude_morph",
    "dive_through_cloud",
    "foreground_object_wipe",
    "light_shadow_sweep",
    "infographic_to_terrain_morph",
)

COMPLEX_TRANSITIONS = frozenset({
    "entity_pass_wipe",
    "cloud_occlusion_wipe",
    "terrain_ridge_wipe",
    "dive_through_cloud",
    "foreground_object_wipe",
    "light_shadow_sweep",
})

NARRATIVE_REASON_CATEGORIES = frozenset({"locate", "prove", "scale_speed", "conclude"})

_SHOT_SCALES = ("wide", "medium", "medium_close", "close")


def _wrap_deg(deg: float) -> float:
    return round(float(deg) % 360.0, 2)


def _signed_angle_diff(a_deg: float, b_deg: float) -> float:
    return ((float(b_deg) - float(a_deg) + 540.0) % 360.0) - 180.0


def _clamp_pitch(pitch_deg: float) -> float:
    return round(max(-84.0, min(-14.0, float(pitch_deg))), 2)


def _sample_entity_at_time(
    hero_entity: Optional[Dict[str, Any]],
    time_s: float,
    total_s: float,
    fallback_lon: float,
    fallback_lat: float,
    fallback_hdg: float,
) -> Dict[str, float]:
    ks = list((hero_entity or {}).get("key_states") or [])
    if not ks:
        return {
            "lon": float(fallback_lon),
            "lat": float(fallback_lat),
            "alt_m": 0.0,
            "heading_deg": float(fallback_hdg),
            "roll_deg": 0.0,
        }
    t_norm = max(0.0, min(1.0, float(time_s) / max(0.1, float(total_s))))
    if len(ks) == 1 or t_norm >= float(ks[-1].get("t_norm", 1.0)):
        st = ks[-1]
        return {
            "lon": float(st.get("lon", fallback_lon)),
            "lat": float(st.get("lat", fallback_lat)),
            "alt_m": float(st.get("alt_m", 0.0)),
            "heading_deg": float(st.get("heading_deg", fallback_hdg)),
            "roll_deg": float(st.get("roll_deg", 0.0)),
        }
    idx = 0
    while idx < len(ks) - 2 and float(ks[idx + 1].get("t_norm", 0.0)) <= t_norm:
        idx += 1
    k0, k1 = ks[idx], ks[idx + 1]
    span = max(1e-6, float(k1.get("t_norm", 1.0)) - float(k0.get("t_norm", 0.0)))
    u = max(0.0, min(1.0, (t_norm - float(k0.get("t_norm", 0.0))) / span))
    dlon = ((float(k1.get("lon", 0.0)) - float(k0.get("lon", 0.0)) + 540.0) % 360.0) - 180.0
    dh = _signed_angle_diff(float(k0.get("heading_deg", fallback_hdg)), float(k1.get("heading_deg", fallback_hdg)))
    return {
        "lon": ((float(k0.get("lon", 0.0)) + dlon * u + 180.0) % 360.0) - 180.0,
        "lat": float(k0.get("lat", 0.0)) + (float(k1.get("lat", 0.0)) - float(k0.get("lat", 0.0))) * u,
        "alt_m": float(k0.get("alt_m", 0.0)) + (float(k1.get("alt_m", 0.0)) - float(k0.get("alt_m", 0.0))) * u,
        "heading_deg": _wrap_deg(float(k0.get("heading_deg", fallback_hdg)) + dh * u),
        "roll_deg": float(k0.get("roll_deg", 0.0)) + (float(k1.get("roll_deg", 0.0)) - float(k0.get("roll_deg", 0.0))) * u,
    }


def count_camera_state_changes(beat_a: Dict[str, Any], beat_b: Dict[str, Any]) -> int:
    """Count distinct non-zoom camera-state attribute changes between two beats.

    Changing range/zoom alone returns 0 so pure zoom/pan never counts as a
    new camera state.
    """
    changes = 0
    if str(beat_a.get("shot_scale") or "") != str(beat_b.get("shot_scale") or ""):
        changes += 1
    if abs(float(beat_a.get("pitch_deg") or -45.0) - float(beat_b.get("pitch_deg") or -45.0)) >= 5.5:
        changes += 1
    hdg_a = float(beat_a.get("heading_deg") or 0.0)
    hdg_b = float(beat_b.get("heading_deg") or 0.0)
    if abs(_signed_angle_diff(hdg_a, hdg_b)) >= 14.0:
        changes += 1
    vec_a = (str(beat_a.get("heading_mode") or ""), round(float(beat_a.get("azimuth_offset_deg") or 0.0), 1))
    vec_b = (str(beat_b.get("heading_mode") or ""), round(float(beat_b.get("azimuth_offset_deg") or 0.0), 1))
    if vec_a != vec_b and abs(vec_a[1] - vec_b[1]) >= 12.0 or vec_a[0] != vec_b[0]:
        changes += 1
    if bool(beat_a.get("foreground_parallax", False)) != bool(beat_b.get("foreground_parallax", False)):
        changes += 1
    if str(beat_a.get("subject") or "") != str(beat_b.get("subject") or ""):
        changes += 1
    if str(beat_a.get("target_mode") or "") != str(beat_b.get("target_mode") or ""):
        changes += 1
    alt_a = float(beat_a.get("relative_altitude_m") or beat_a.get("range_m") or 1000.0)
    alt_b = float(beat_b.get("relative_altitude_m") or beat_b.get("range_m") or 1000.0)
    if alt_a > 0 and alt_b > 0 and max(alt_a, alt_b) / min(alt_a, alt_b) >= 2.2 and (
        str(beat_a.get("shot_scale") or "") != str(beat_b.get("shot_scale") or "")
        or str(beat_a.get("rig") or "") != str(beat_b.get("rig") or "")
    ):
        changes += 1
    return changes


def _hero_close_range(domain: str, base_length_m: float, shot_scale: str) -> float:
    base_map = {"close": 165_000.0, "medium_close": 205_000.0, "medium": 265_000.0, "wide": 400_000.0}
    air_map = {"close": 148_000.0, "medium_close": 210_000.0, "medium": 300_000.0, "wide": 560_000.0}
    if domain in ("aviation", "rocket", "space"):
        val = float(air_map.get(shot_scale, 210_000.0))
        if domain == "rocket":
            val *= 1.06
        elif domain == "space":
            val *= 1.12
        return round(val, 1)
    val = float(base_map.get(shot_scale, 142_000.0))
    if domain in ("heavy_truck", "naval_vessel", "maritime"):
        val *= 1.06
    elif domain in ("rail", "subsea"):
        val *= 1.10
    return round(val, 1)


def _pick_active_hero_entity(
    entities: Sequence[Dict[str, Any]],
    fallback_hero: Optional[Dict[str, Any]],
    shot_id: Optional[str],
    time_s: float,
) -> Optional[Dict[str, Any]]:
    """Select the shot-scheduled or time-window hero entity when multiple 3D vehicles exist."""
    sid = str(shot_id or "")
    for ent in entities:
        if ent.get("role") != "hero":
            continue
        sids = ent.get("shot_ids") or []
        if sids and sid:
            if sid in sids:
                return ent
            continue
        if "active_start_s" in ent and "active_end_s" in ent:
            if float(ent["active_start_s"]) - 1e-4 <= float(time_s) < float(ent["active_end_s"]) - 1e-4:
                return ent
            continue
    if isinstance(fallback_hero, dict) and (
        bool(fallback_hero.get("shot_ids"))
        or ("active_start_s" in fallback_hero and "active_end_s" in fallback_hero)
    ):
        return None
    return fallback_hero


def _regional_range(domain: str, total_len_m: float, factor: float = 1.0) -> float:
    if domain in ("maritime", "speedboat", "naval_vessel"):
        base = max(420_000.0, min(2_800_000.0, total_len_m * 0.85))
    elif domain in ("rail", "subsea"):
        base = max(460_000.0, min(2_400_000.0, total_len_m * 0.90))
    elif domain in ("aviation", "helicopter"):
        base = max(2_200_000.0, min(5_600_000.0, total_len_m * 0.72))
    else:
        base = max(1_400_000.0, min(4_800_000.0, max(1_600_000.0, total_len_m * 0.68)))
    return round(base * factor, 1)


def _resolve_editorial_archetype(
    domain: str,
    shots: Sequence[Dict[str, Any]],
    corridor_info: Dict[str, Any],
) -> str:
    diag_types: set[str] = set()
    for sh in shots:
        for ov in sh.get("overlays") or []:
            t = str((ov or {}).get("type") or "").lower()
            if t:
                diag_types.add(t)

    anchor_lat = float(corridor_info.get("anchor_lat") or 0.0)
    countries = list(corridor_info.get("countries") or [])
    first_c_lat = abs(float((countries[0] or {}).get("label_lat") or (countries[0] or {}).get("flag_lat") or anchor_lat)) if countries else abs(anchor_lat)

    if "equal_area_comparison" in diag_types or "area_comparison" in diag_types or (first_c_lat >= 58.0 and domain == "space" and "tectonic_divergence" not in diag_types):
        return "polar_cartography"
    if domain == "aviation":
        return "flight_corridor"
    if domain == "space":
        return "orbital_tectonic"
    if domain == "rocket":
        return "orbital_launch"
    if domain in ("rail", "subsea"):
        return f"{domain}_corridor"
    return "coastal_channel"


def _coastal_relief_lat(lat: float) -> float:
    """Shift extreme polar latitudes toward coastal fjord bands instead of white interior icecaps."""
    val = float(lat)
    if abs(val) >= 66.0:
        return round(math.copysign(min(abs(val), 63.0), val), 4)
    return round(val, 4)


def _country_target(
    country: Optional[Dict[str, Any]],
    fallback_lon: float,
    fallback_lat: float,
) -> Tuple[float, float]:
    if not isinstance(country, dict):
        return (float(fallback_lon), float(fallback_lat))
    for kx, ky in (("label_lon", "label_lat"), ("flag_lon", "flag_lat")):
        x, y = country.get(kx), country.get(ky)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            return (round(float(x), 4), round(float(y), 4))
    ctr = country.get("center") or country.get("centroid")
    if isinstance(ctr, (list, tuple)) and len(ctr) >= 2:
        return (round(float(ctr[0]), 4), round(float(ctr[1]), 4))
    return (float(fallback_lon), float(fallback_lat))


def _diag_kind_on_shot(shot: Dict[str, Any]) -> str:
    for ov in shot.get("overlays") or []:
        t = str((ov or {}).get("type") or "").lower()
        if t in {
            "tectonic_divergence",
            "equal_area_comparison",
            "area_comparison",
            "scientific_flow_field",
            "orbital_altitude_diagram",
            "ocean_depth_profile",
            "canal_lock_diagram",
            "river_confluence_diagram",
            "timezone_calendar_gag",
        }:
            return t
    return ""


def _beat_entry(
    *,
    shot_id: str,
    beat_id: str,
    start_s: float,
    end_s: float,
    shot_start_s: float,
    shot_dur_s: float,
    total_s: float,
    phase_role: str,
    rig: str,
    shot_scale: str,
    subject: str,
    target_mode: str,
    lon: float,
    lat: float,
    range_m: float,
    heading_deg: float,
    pitch_deg: float,
    heading_mode: str,
    motion: str,
    transition_in: str,
    narrative_reason_code: str,
    narrative_reason: str,
    azimuth_offset_deg: float = 0.0,
    orbit_delta_deg: float = 0.0,
    internal_beat: str = "",
    settle_seconds: float = 0.0,
    foreground_parallax: bool = False,
    depth_layer_count: int = 2,
    enforce_hero_target_frac: bool = False,
    hero_screen_target_frac: Tuple[float, float] = (0.16, 0.30),
    hide_macro_badges: bool = False,
    fov_deg: float = 44.0,
    is_evidence_hold: bool = False,
) -> Dict[str, Any]:
    rig_meta = CAMERA_RIGS.get(rig, CAMERA_RIGS["low_oblique_reveal"])
    s0_r = round(max(0.0, (start_s - shot_start_s) / max(0.05, shot_dur_s)), 4)
    s1_r = round(min(1.0, max(s0_r + 0.02, (end_s - shot_start_s) / max(0.05, shot_dur_s))), 4)
    return {
        "shot_id": shot_id,
        "beat_id": beat_id,
        "phase_role": phase_role,
        "start_s": round(start_s, 4),
        "end_s": round(end_s, 4),
        "t_norm_start": round(start_s / max(0.1, total_s), 5),
        "t_norm_end": round(end_s / max(0.1, total_s), 5),
        "start_ratio": s0_r,
        "end_ratio": s1_r,
        "rig": rig,
        "shot_scale": shot_scale,
        "subject": subject,
        "target_mode": target_mode,
        "lon": round(float(lon), 5),
        "lat": round(float(lat), 5),
        "range_m": round(float(range_m), 1),
        "relative_altitude_m": round(float(range_m) * math.sin(math.radians(max(12.0, abs(float(pitch_deg))))), 1),
        "heading_deg": _wrap_deg(heading_deg),
        "pitch_deg": _clamp_pitch(pitch_deg),
        "heading_mode": heading_mode,
        "azimuth_offset_deg": round(float(azimuth_offset_deg), 2),
        "orbit_delta_deg": round(float(orbit_delta_deg), 2),
        "motion": motion,
        "transition_in": transition_in,
        "internal_beat": internal_beat,
        "settle_seconds": round(float(settle_seconds), 3),
        "foreground_parallax": bool(foreground_parallax),
        "depth_layer_count": max(1, int(depth_layer_count)),
        "enforce_hero_target_frac": bool(enforce_hero_target_frac),
        "hero_screen_target_frac": [round(float(hero_screen_target_frac[0]), 3), round(float(hero_screen_target_frac[1]), 3)],
        "hide_macro_badges": bool(hide_macro_badges),
        "fov_deg": round(float(fov_deg), 2),
        "narrative_reason_code": narrative_reason_code if narrative_reason_code in NARRATIVE_REASON_CATEGORIES else rig_meta["reason_category"],
        "narrative_reason": narrative_reason,
        "is_justified_evidence_hold": bool(is_evidence_hold),
    }


def _to_runtime_keyframes(
    plan_segments: Sequence[Dict[str, Any]],
    *,
    hero_entity: Optional[Dict[str, Any]],
    total_s: float,
    fallback_lon: float,
    fallback_lat: float,
    fallback_hdg: float,
    entities: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Expand structured per-shot camera_beats segments into runtime Cesium keyframes."""
    keyframes: List[Dict[str, Any]] = []
    n_seg = len(plan_segments)
    prev_end: Optional[Dict[str, Any]] = None
    all_ents = list(entities or ([hero_entity] if hero_entity else []))
    for idx, seg in enumerate(plan_segments):
        t0 = float(seg["start_s"])
        t1 = float(seg["end_s"])
        dur = max(0.08, t1 - t0)
        rig = str(seg["rig"])
        pitch0 = float(seg["pitch_deg"])
        hdg0 = float(seg["heading_deg"])
        rng0 = float(seg["range_m"])
        az0 = float(seg.get("azimuth_offset_deg") or 0.0)
        az1 = float(seg.get("end_azimuth_offset_deg") if seg.get("end_azimuth_offset_deg") is not None else az0)
        orbit_delta = float(seg.get("orbit_delta_deg") or 0.0)
        motion = str(seg.get("motion") or "")

        seg_hero = _pick_active_hero_entity(all_ents, hero_entity, seg.get("shot_id"), (t0 + t1) * 0.5)
        hero_s = _sample_entity_at_time(seg_hero, t0, total_s, fallback_lon, fallback_lat, fallback_hdg)
        hero_e = _sample_entity_at_time(seg_hero, t1, total_s, fallback_lon, fallback_lat, fallback_hdg)
        lon0 = hero_s["lon"] if seg["target_mode"] in ("hero_entity", "hero_wipe") else float(seg["lon"])
        lat0 = hero_s["lat"] if seg["target_mode"] in ("hero_entity", "hero_wipe") else float(seg["lat"])
        lon1 = hero_e["lon"] if seg["target_mode"] in ("hero_entity", "hero_wipe") else float(seg.get("end_lon", seg["lon"]))
        lat1 = hero_e["lat"] if seg["target_mode"] in ("hero_entity", "hero_wipe") else float(seg.get("end_lat", seg["lat"]))

        tr_in = str(seg.get("transition_in") or "continuous")
        is_hard_switch = idx > 0 and tr_in not in ("continuous", "")

        # Enforce true C0 continuity across continuous intra-shot & gentle seams without sudden backward snaps
        if idx > 0 and not is_hard_switch and prev_end is not None:
            same_shot = str(seg.get("shot_id") or "") == str(prev_end.get("shot_id") or "")
            same_tgt = str(seg["target_mode"]) == str(prev_end["target_mode"])
            hdg_gap = abs(_signed_angle_diff(float(prev_end["hdg1"]), hdg0))
            pit_gap = abs(pitch0 - float(prev_end["pitch1"]))
            rng_gap = abs(math.log(max(1.0, rng0) / max(1.0, float(prev_end["rng1"]))))
            if (same_shot and same_tgt and hdg_gap <= 32.0 and pit_gap <= 18.0) or (same_tgt and hdg_gap <= 10.0 and rng_gap <= 0.20):
                if seg["target_mode"] == "geo":
                    lon0 = float(prev_end["lon1"])
                    lat0 = float(prev_end["lat1"])
                rng0 = float(prev_end["rng1"])
                hdg0 = float(prev_end["hdg1"])
                pitch0 = float(prev_end["pitch1"])
                az0 = float(prev_end.get("az1", az0))
            else:
                tr_in = "heading_match_cut"
                is_hard_switch = True

        has_explicit_end = any(seg.get(k) is not None for k in ("end_range_m", "end_heading_deg", "end_pitch_deg", "end_azimuth_offset_deg"))
        # Compute progressive end pose within each beat, capped to avoid perspective affine shear spikes
        if has_explicit_end:
            pitch1 = _clamp_pitch(float(seg.get("end_pitch_deg") if seg.get("end_pitch_deg") is not None else pitch0))
            hdg1 = _wrap_deg(float(seg.get("end_heading_deg") if seg.get("end_heading_deg") is not None else hdg0))
            rng1 = round(float(seg.get("end_range_m") if seg.get("end_range_m") is not None else rng0), 1)
        elif rig == "locked_oblique":
            pitch1 = _clamp_pitch(pitch0 - 0.6)
            hdg1 = _wrap_deg(hdg0 + 1.8)
            rng1 = round(rng0 * 0.98, 1)
        elif rig == "micro_to_macro_payoff":
            pitch1 = _clamp_pitch(min(pitch0 - 2.6, -38.0))
            hdg1 = _wrap_deg(hdg0 + (orbit_delta or -7.5))
            rng1 = round(rng0 * 1.12, 1)
        elif rig == "macro_to_micro":
            pitch1 = _clamp_pitch(min(-30.0, pitch0 + 2.5))
            hdg1 = _wrap_deg(hdg0 + 5.5)
            min_relay = 240000.0 if seg["target_mode"] == "geo" else 102000.0
            rng1 = round(max(min_relay, rng0 * 0.90), 1)
        elif rig in ("orbit_reveal", "turntable_scale_reveal"):
            pitch1 = _clamp_pitch(pitch0 + 1.2)
            hdg1 = _wrap_deg(hdg0 + (orbit_delta or 8.0))
            rng1 = round(rng0 * 0.96, 1)
        elif rig == "entity_pass_wipe":
            pitch1 = _clamp_pitch(pitch0 + 2.0)
            hdg1 = _wrap_deg(hdg0 + 12.0)
            rng1 = round(rng0 * 0.92, 1)
        elif rig == "nadir_evidence":
            pitch1 = _clamp_pitch(pitch0 + 1.4)
            hdg1 = _wrap_deg(hdg0 + 4.0)
            rng1 = round(rng0 * 0.95, 1)
        elif rig in ("globe_establish", "low_oblique_reveal", "route_flythrough"):
            pitch1 = _clamp_pitch(pitch0 + (2.0 if rig == "globe_establish" else 1.8))
            hdg1 = _wrap_deg(hdg0 + (6.0 if rig == "globe_establish" else 7.0))
            rng1 = round(rng0 * 0.92, 1)
        else:
            # hero tracking / skimming / parallax
            pitch1 = _clamp_pitch(pitch0 + 1.5)
            hdg1 = _wrap_deg(hdg0 + 6.5)
            rng1 = round(rng0 * 0.94, 1)

        # Apply duration-aware intra-beat delta caps so oblique terrain and curved macro limbs stay locked under 2D affine eval
        if has_explicit_end:
            if seg["target_mode"] in ("hero_entity", "hero_wipe"):
                max_yaw = min(56.0, 25.0 * dur)
                max_dp = min(18.0, 8.0 * dur)
            else:
                max_yaw = min(24.0, 10.5 * dur)
                max_dp = min(14.0, 5.5 * dur)
            min_ratio = max(0.74, 1.0 - 0.12 * dur)
            max_ratio = min(1.36, 1.0 + 0.15 * dur)
        elif seg["target_mode"] in ("hero_entity", "hero_wipe"):
            max_yaw = min(15.0, 7.0 * dur)
            max_dp = min(3.2, 1.4 * dur)
            min_ratio = max(0.88, 1.0 - 0.050 * dur)
            max_ratio = min(1.14, 1.0 + 0.055 * dur)
        elif rng0 >= 1_800_000.0:
            max_yaw = min(3.2, 1.4 * dur)
            max_dp = min(1.6, 0.7 * dur)
            min_ratio = max(0.94, 1.0 - 0.025 * dur)
            max_ratio = min(1.05, 1.0 + 0.025 * dur)
        else:
            max_yaw = min(8.0, 3.3 * dur)
            max_dp = min(3.2, 1.4 * dur)
            min_ratio = max(0.88, 1.0 - 0.050 * dur)
            max_ratio = min(1.14, 1.0 + 0.055 * dur)
        dh_beat = _signed_angle_diff(hdg0, hdg1)
        if abs(dh_beat) > max_yaw:
            hdg1 = _wrap_deg(hdg0 + math.copysign(max_yaw, dh_beat))
        dp_beat = pitch1 - pitch0
        if abs(dp_beat) > max_dp:
            pitch1 = _clamp_pitch(pitch0 + math.copysign(max_dp, dp_beat))
        rng1 = round(max(rng0 * min_ratio, min(rng0 * max_ratio, rng1)), 1)

        d_az_beat = _signed_angle_diff(az0, az1)
        if seg["target_mode"] in ("hero_entity", "hero_wipe") and abs(d_az_beat) > max_yaw:
            az1 = round(_wrap_signed_deg(az0 + math.copysign(max_yaw, d_az_beat)) if " _wrap_signed_deg" in globals() else ((az0 + math.copysign(max_yaw, d_az_beat) + 180.0) % 360.0 - 180.0), 2)
        if az0 == 0.0 and az1 != 0.0:
            az1 = az0

        base_common = {
            "shot_id": seg["shot_id"],
            "phase_role": seg["phase_role"],
            "rig": rig,
            "shot_scale": seg["shot_scale"],
            "subject": seg["subject"],
            "target_mode": seg["target_mode"],
            "heading_mode": seg["heading_mode"],
            "azimuth_offset_deg": az0,
            "orbit_delta_deg": orbit_delta,
            "motion": motion,
            "foreground_parallax": bool(seg.get("foreground_parallax")),
            "depth_layer_count": int(seg.get("depth_layer_count") or 2),
            "enforce_hero_target_frac": bool(seg.get("enforce_hero_target_frac")),
            "hero_screen_target_frac": list(seg.get("hero_screen_target_frac") or [0.16, 0.30]),
            "hide_macro_badges": bool(seg.get("hide_macro_badges")),
            "fov_deg": float(seg.get("fov_deg") or 44.0),
            "narrative_reason": seg.get("narrative_reason") or "",
        }

        # Start keyframe of segment (snap cuts across 2ms seam so rendered frames never sample halfway across a cut)
        start_time = round(t0 + (0.002 if is_hard_switch else 0.0), 4)
        keyframes.append({
            **base_common,
            "beat_id": f"{seg['beat_id']}_START",
            "t_norm": round(start_time / max(0.1, total_s), 5),
            "time_s": start_time,
            "lon": round(lon0, 5),
            "lat": round(lat0, 5),
            "range_m": rng0,
            "heading_deg": hdg0,
            "pitch_deg": pitch0,
            "transition_type": tr_in if tr_in != "continuous" else "continuous",
            "transition_window_s": 0.48 if tr_in in COMPLEX_TRANSITIONS else 0.25,
            "is_camera_cut": bool(is_hard_switch),
            "phase_u": 0.0,
        })

        # Add mid relay only when zoom ratio exceeds 1.18x (avoid unnecessary mid-kink on smooth drifts)
        if rig in ("macro_to_micro", "micro_to_macro_payoff") and dur >= 1.1 and (max(rng0, rng1) / max(1.0, min(rng0, rng1)) > 1.18):
            t_mid = round(t0 + dur * 0.45, 4)
            az_mid = ((az0 + _signed_angle_diff(az0, az1) * 0.45 + 180.0) % 360.0) - 180.0 if (az0 != 0.0 or az1 != 0.0) else 0.0
            keyframes.append({
                **base_common,
                "beat_id": f"{seg['beat_id']}_RELAY",
                "t_norm": round(t_mid / max(0.1, total_s), 5),
                "time_s": t_mid,
                "lon": round((lon0 + lon1) * 0.5, 5),
                "lat": round((lat0 + lat1) * 0.5, 5),
                "range_m": round(math.exp((math.log(max(1.0, rng0)) + math.log(max(1.0, rng1))) * 0.5), 1),
                "heading_deg": _wrap_deg(hdg0 + _signed_angle_diff(hdg0, hdg1) * 0.52),
                "pitch_deg": _clamp_pitch((pitch0 + pitch1) * 0.5 + 1.5),
                "azimuth_offset_deg": round(az_mid, 2),
                "transition_type": "continuous",
                "transition_window_s": 0.0,
                "is_camera_cut": False,
                "phase_u": 0.45,
            })

        # End keyframe of segment
        is_very_last = idx == n_seg - 1
        next_has_cut = (not is_very_last) and (str(plan_segments[idx + 1].get("transition_in") or "continuous") not in ("continuous", ""))
        end_offset = 0.0 if is_very_last else (0.002 if next_has_cut else 0.004)
        end_time = round(total_s if is_very_last else max(start_time + 0.03, t1 - end_offset), 4)
        keyframes.append({
            **base_common,
            "beat_id": f"{seg['beat_id']}_END",
            "t_norm": round(end_time / max(0.1, total_s), 5),
            "time_s": end_time,
            "lon": round(lon1, 5),
            "lat": round(lat1, 5),
            "range_m": rng1,
            "heading_deg": hdg1,
            "pitch_deg": pitch1,
            "azimuth_offset_deg": az1,
            "transition_type": "continuous",
            "transition_window_s": 0.0,
            "is_camera_cut": False,
            "phase_u": 1.0,
        })
        prev_end = {
            "shot_id": str(seg.get("shot_id") or ""),
            "lon1": lon1,
            "lat1": lat1,
            "rng1": rng1,
            "hdg1": hdg1,
            "pitch1": pitch1,
            "az1": az1,
            "target_mode": str(seg["target_mode"]),
        }

    # Ensure strictly monotonic non-decreasing time_s & final total_s endpoint
    cleaned: List[Dict[str, Any]] = []
    for kf in sorted(keyframes, key=lambda item: float(item["time_s"])):
        if cleaned and float(kf["time_s"]) <= float(cleaned[-1]["time_s"]) + 1e-4:
            if len(cleaned) >= 2 and float(kf["time_s"]) >= float(cleaned[-2]["time_s"]) + 0.015:
                kf["time_s"] = round(float(cleaned[-1]["time_s"]) + 0.012, 4)
                kf["t_norm"] = round(float(kf["time_s"]) / max(0.1, total_s), 5)
            else:
                continue
        cleaned.append(kf)
    if cleaned and float(cleaned[-1]["time_s"]) < total_s - 0.02:
        tail = dict(cleaned[-1])
        tail["beat_id"] = "B_END_SETTLE"
        tail["time_s"] = round(total_s, 4)
        tail["t_norm"] = 1.0
        cleaned.append(tail)
    return cleaned


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r_km = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(((lon2 - lon1 + 540.0) % 360.0) - 180.0)
    a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl * 0.5) ** 2)
    return 2.0 * r_km * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def _shot_sample_signatures(sh: Dict[str, Any], fracs: Sequence[float] = (0.20, 0.50, 0.80)) -> List[Dict[str, Any]]:
    beats = list(sh.get("camera_beats") or [])
    if not beats:
        return []
    s0 = float(beats[0]["start_s"])
    s1 = float(beats[-1]["end_s"])
    dur = max(0.05, s1 - s0)
    b0 = beats[0]
    samples: List[Dict[str, Any]] = []
    for f in fracs:
        t_q = s0 + dur * max(0.0, min(1.0, float(f)))
        b = next((bt for bt in beats if float(bt["start_s"]) - 1e-4 <= t_q <= float(bt["end_s"]) + 1e-4), beats[-1])
        bs0 = float(b["start_s"])
        bs1 = float(b["end_s"])
        u = max(0.0, min(1.0, (t_q - bs0) / max(1e-4, bs1 - bs0)))
        tgt = str(b.get("target_mode") or "geo")
        lon0 = float(b.get("lon") if b.get("lon") is not None else (b0.get("lon") or 0.0))
        lat0 = float(b.get("lat") if b.get("lat") is not None else (b0.get("lat") or 0.0))
        lon1 = float(b.get("end_lon", lon0) if b.get("end_lon") is not None else lon0)
        lat1 = float(b.get("end_lat", lat0) if b.get("end_lat") is not None else lat0)
        dlon = ((lon1 - lon0 + 540.0) % 360.0) - 180.0
        q_lon = ((lon0 + dlon * u + 180.0) % 360.0) - 180.0
        q_lat = lat0 + (lat1 - lat0) * u
        rng0 = max(1.0, float(b.get("range_m") or 1000.0))
        rng1 = max(1.0, float(b.get("end_range_m") if b.get("end_range_m") is not None else rng0))
        q_rng = math.exp(math.log(rng0) * (1.0 - u) + math.log(rng1) * u)
        if str(b.get("heading_mode") or "") == "north_up_evidence":
            q_hdg = 0.0
        else:
            hdg0 = float(b.get("heading_deg") or 0.0)
            hdg1 = float(b.get("end_heading_deg") if b.get("end_heading_deg") is not None else hdg0)
            q_hdg = _wrap_deg(hdg0 + u * _signed_angle_diff(hdg0, hdg1))
        pit0 = float(b.get("pitch_deg") or -45.0)
        pit1 = float(b.get("end_pitch_deg") if b.get("end_pitch_deg") is not None else pit0)
        q_pit = pit0 + (pit1 - pit0) * u
        az0 = b.get("azimuth_offset_deg")
        az1 = b.get("end_azimuth_offset_deg")
        if az0 is not None and az0 != 0.0:
            az_val = float(az0) + u * _signed_angle_diff(float(az0), float(az1) if az1 is not None else float(az0))
            az_val = ((az_val + 180.0) % 360.0) - 180.0
        else:
            az_val = None
        dom_tok = str(b.get("beat_id") or "")
        samples.append({
            "shot_id": str(sh.get("shot_id") or b.get("shot_id") or ""),
            "frac": round(float(f), 2),
            "target_mode": tgt,
            "dom_tok": dom_tok,
            "lon": q_lon,
            "lat": q_lat,
            "range_m": q_rng,
            "heading_deg": q_hdg,
            "pitch_deg": q_pit,
            "azimuth_offset_deg": az_val,
        })
    return samples


def _shot_mid_signature(sh: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    samples = _shot_sample_signatures(sh, (0.50,))
    return samples[0] if samples else None


def _detect_compiled_shot_replays(camera_plan: Sequence[Dict[str, Any]]) -> List[str]:
    all_samples = [_shot_sample_signatures(sh, (0.20, 0.50, 0.80)) for sh in camera_plan]
    shots_pts = [pts for pts in all_samples if pts]
    violations: List[str] = []
    for i in range(len(shots_pts)):
        pts_a = shots_pts[i]
        for j in range(i + 1, len(shots_pts)):
            pts_b = shots_pts[j]
            flagged_pair = False
            for pa in pts_a:
                if flagged_pair:
                    break
                ma = pa["target_mode"] in ("hero_entity", "hero_wipe")
                for pb in pts_b:
                    mb = pb["target_mode"] in ("hero_entity", "hero_wipe")
                    if not ma and not mb:
                        dist_km = _haversine_km(pa["lon"], pa["lat"], pb["lon"], pb["lat"])
                        dist_thresh = max(360.0, 0.15 * min(pa["range_m"], pb["range_m"]) / 1000.0)
                        rng_log_diff = abs(math.log2(max(1.0, pa["range_m"]) / max(1.0, pb["range_m"])))
                        hdg_diff = abs(_signed_angle_diff(pa["heading_deg"], pb["heading_deg"]))
                        pit_diff = abs(pa["pitch_deg"] - pb["pitch_deg"])
                        if dist_km < dist_thresh and rng_log_diff < 0.42 and hdg_diff < 28.0 and pit_diff < 11.5:
                            violations.append(
                                f"shot_replay_violation(geo): {pa['shot_id']}@{int(pa['frac']*100)}%~"
                                f"{pb['shot_id']}@{int(pb['frac']*100)}% "
                                f"dist={dist_km:.0f}km<{dist_thresh:.0f}km, d_rng={rng_log_diff:.2f}, d_hdg={hdg_diff:.1f}deg, d_pit={pit_diff:.1f}deg"
                            )
                            flagged_pair = True
                            break
                    elif ma and mb:
                        has_az_a = pa["azimuth_offset_deg"] is not None and pa["azimuth_offset_deg"] != 0.0
                        has_az_b = pb["azimuth_offset_deg"] is not None and pb["azimuth_offset_deg"] != 0.0
                        if has_az_a and has_az_b:
                            az_diff = abs(_signed_angle_diff(pa["azimuth_offset_deg"], pb["azimuth_offset_deg"]))
                        else:
                            az_diff = abs(_signed_angle_diff(pa["heading_deg"], pb["heading_deg"]))
                        pit_diff = abs(pa["pitch_deg"] - pb["pitch_deg"])
                        rng_log_diff = abs(math.log2(max(1.0, pa["range_m"]) / max(1.0, pb["range_m"])))
                        is_mid_pair = (abs(pa["frac"] - 0.50) < 0.05 and abs(pb["frac"] - 0.50) < 0.05)
                        dom_a = pa["dom_tok"].rsplit("_", 2)[1] if len(pa["dom_tok"].split("_")) >= 3 else ""
                        dom_b = pb["dom_tok"].rsplit("_", 2)[1] if len(pb["dom_tok"].split("_")) >= 3 else ""
                        if (az_diff < 30.0 and pit_diff < 9.5 and rng_log_diff < 0.32) or (
                            j == i + 1 and is_mid_pair and dom_a and dom_a == dom_b and az_diff < 45.0 and pit_diff < 14.0
                        ):
                            violations.append(
                                f"shot_replay_violation(hero): {pa['shot_id']}@{int(pa['frac']*100)}%~"
                                f"{pb['shot_id']}@{int(pb['frac']*100)}% "
                                f"d_az={az_diff:.1f}deg, d_pit={pit_diff:.1f}deg, d_rng={rng_log_diff:.2f}"
                            )
                            flagged_pair = True
                            break
    return violations


def validate_compiled_camera_plan(
    camera_plan: Sequence[Dict[str, Any]],
    total_s: float,
    *,
    require_hero_beat: bool = True,
) -> Dict[str, Any]:
    """Verify mandatory narrative & structural invariants of compiled camera_plan fail-closed."""
    rigs: set[str] = set()
    scales: set[str] = set()
    all_beats: List[Dict[str, Any]] = []
    nadir_s = 0.0
    max_streak_s = 0.0
    has_fg_parallax = False
    has_hero_beat = False
    has_settle = False
    has_oblique = False
    has_nadir_oblique_switch = False
    errors: List[str] = []

    for sh in camera_plan:
        beats = list(sh.get("camera_beats") or [])
        if not beats:
            errors.append(f"{sh.get('shot_id')}: missing camera_beats")
            continue
        sh_dur = sum(max(0.0, float(b["end_s"]) - float(b["start_s"])) for b in beats)
        if sh_dur > BODY_PHASE_THRESHOLD_S:
            roles = [str(b.get("phase_role") or "") for b in beats]
            if not (roles and "setup" in roles[0] and "accent" in roles and roles[-1] == "settle"):
                errors.append(f"{sh.get('shot_id')}: >3.8s body shot missing setup->accent->settle phases ({roles})")
            # Check >= 2 camera state changes between Phase A and Phase B
            b_setup = next((b for b in beats if b.get("phase_role") == "setup"), beats[0])
            b_accent = next((b for b in beats if b.get("phase_role") == "accent"), beats[min(1, len(beats) - 1)])
            if count_camera_state_changes(b_setup, b_accent) < 2:
                errors.append(f"{sh.get('shot_id')}: Phase B changes <2 camera-state properties vs Phase A")
            b_settle = beats[-1]
            s_len = float(b_settle["end_s"]) - float(b_settle["start_s"])
            if s_len < 0.48:
                errors.append(f"{sh.get('shot_id')}: settle duration {s_len:.2f}s < 0.48s")

        for b in beats:
            all_beats.append(b)
            rig = str(b.get("rig") or "")
            scale = str(b.get("shot_scale") or "")
            dur = max(0.0, float(b["end_s"]) - float(b["start_s"]))
            rigs.add(rig)
            scales.add(scale)
            if float(b.get("pitch_deg") or -45.0) <= -65.0 or rig == "nadir_evidence":
                nadir_s += dur
            else:
                has_oblique = True
            if rig == "locked_oblique" or b.get("phase_role") == "settle":
                has_settle = True
            if bool(b.get("foreground_parallax")) or rig == "foreground_parallax_pass":
                has_fg_parallax = True
            if str(b.get("target_mode") or "") in ("hero_entity", "hero_wipe") and scale in ("close", "medium_close", "medium"):
                has_hero_beat = True
            if not b.get("is_justified_evidence_hold") and dur > MAX_UNJUSTIFIED_COMPOSITION_S:
                errors.append(
                    f"{sh.get('shot_id')}/{b.get('beat_id')}: unjustified hold duration {dur:.2f}s > {MAX_UNJUSTIFIED_COMPOSITION_S:.2f}s"
                )
                max_streak_s = max(max_streak_s, dur)
            elif dur > max_streak_s:
                max_streak_s = max(max_streak_s, dur)

    for prev_b, cur_b in zip(all_beats, all_beats[1:]):
        prev_nadir = float(prev_b.get("pitch_deg") or -45.0) <= -65.0 or prev_b.get("rig") == "nadir_evidence"
        cur_nadir = float(cur_b.get("pitch_deg") or -45.0) <= -65.0 or cur_b.get("rig") == "nadir_evidence"
        if prev_nadir != cur_nadir:
            has_nadir_oblique_switch = True

    top_down_ratio = round(nadir_s / max(0.1, float(total_s)), 4)
    if len(rigs) < 3:
        errors.append(f"camera_rig_diversity={len(rigs)} < 3")
    if len(scales & {"wide", "medium", "medium_close", "close"}) < 3 or ("wide" not in scales) or ("medium" not in scales) or not (scales & {"close", "medium_close"}):
        errors.append(f"shot_scale_diversity insufficient: {sorted(scales)}")
    if not has_fg_parallax:
        errors.append("missing foreground_parallax beat")
    if require_hero_beat and not has_hero_beat:
        errors.append("missing 3D hero beat")
    if not has_settle:
        errors.append("missing settle beat")
    if not (has_oblique and (has_nadir_oblique_switch or top_down_ratio > 0.04)):
        errors.append("missing intentional oblique <-> nadir contrast")
    if top_down_ratio > 0.55:
        errors.append(f"top_down_duration_ratio={top_down_ratio} > 0.55")
    replay_errs = _detect_compiled_shot_replays(camera_plan)
    errors.extend(replay_errs)

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "camera_rig_diversity": len(rigs),
        "rigs_used": sorted(rigs),
        "shot_scale_diversity": len(scales),
        "scales_used": sorted(scales),
        "top_down_duration_ratio": top_down_ratio,
        "max_beat_duration_s": round(max_streak_s, 3),
        "foreground_parallax_presence": has_fg_parallax,
        "hero_entity_presence": has_hero_beat,
        "settle_presence": has_settle,
        "shot_replay_violations": len(replay_errs),
    }


def _compute_shot_bounds(timeline: Dict[str, Any], total_s: float) -> List[Tuple[str, float, float]]:
    shots = list(timeline.get("shots") or [])
    fps = max(1, int(timeline.get("fps") or 30))
    bounds: List[Tuple[str, float, float]] = []
    cur = 0.0
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        sf, ef = sh.get("start_frame"), sh.get("end_frame")
        if sf is not None and ef is not None and int(ef) > int(sf):
            s0, s1 = int(sf) / float(fps), int(ef) / float(fps)
        else:
            s0 = float(sh.get("start_s") or cur)
            s1 = float(sh.get("end_s") or (s0 + float(sh.get("duration_s") or (total_s / max(1, len(shots))))))
        cur = s1
        bounds.append((sid, round(s0, 4), round(s1, 4)))
    return bounds


_COMPLEX_CYCLE: Tuple[str, ...] = (
    "foreground_object_wipe",
    "entity_pass_wipe",
    "dive_through_cloud",
    "cloud_occlusion_wipe",
    "terrain_ridge_wipe",
    "light_shadow_sweep",
)


def _sanitize_complex_transitions(shot_plans: Sequence[Dict[str, Any]]) -> None:
    """Ensure no two consecutive complex transitions repeat or fall closer than cooldown."""
    prev_tr = ""
    prev_t = -99.0
    for sp in shot_plans:
        for b in sp.get("camera_beats") or []:
            tr = str(b.get("transition_in") or "continuous")
            if tr not in COMPLEX_TRANSITIONS:
                continue
            t0 = float(b.get("start_s") or 0.0)
            if (t0 - prev_t) < 4.8:
                b["transition_in"] = "heading_match_cut"
                if "transition_type" in b:
                    b["transition_type"] = "heading_match_cut"
                continue
            if tr == prev_tr:
                nxt = next((c for c in _COMPLEX_CYCLE if c != prev_tr), "heading_match_cut")
                b["transition_in"] = nxt
                if "transition_type" in b:
                    b["transition_type"] = nxt
                tr = nxt
            prev_tr = tr
            prev_t = t0


def _compile_map_only_body_beats(
    *,
    sid: str,
    idx: int,
    s0: float,
    s1: float,
    dur: float,
    total_s: float,
    accent_s: float,
    settle_s: float,
    cam_focus: Optional[Dict[str, Any]],
    c0_lon: float,
    c0_lat: float,
    corridor_brg: float,
    domain: str,
    total_len_m: float,
    has_nadir_so_far: bool,
    geo_shot_ordinal: int,
    pick_transition_fn: Any,
) -> Tuple[List[Dict[str, Any]], str]:
    """Compile 3-phase pure geographic camera beats for MAP-ONLY episodes."""
    f_dict = dict(cam_focus or {})
    default_hdgs = (-64.0, 78.0, -118.0, 128.0, 56.0, -138.0)
    end_lon = float(f_dict.get("end_lon", f_dict.get("lon", c0_lon)))
    end_lat = float(f_dict.get("end_lat", f_dict.get("lat", c0_lat)))
    start_lon = float(f_dict.get("start_lon", f_dict.get("lon", end_lon)))
    start_lat = float(f_dict.get("start_lat", f_dict.get("lat", end_lat)))
    end_rng = float(
        f_dict.get("end_range_m")
        or f_dict.get("range_m")
        or max(260_000.0, _regional_range(domain, total_len_m, 0.45 + 0.12 * (geo_shot_ordinal % 3)))
    )
    start_rng = float(
        f_dict.get("start_range_m")
        or round(end_rng * (1.28 if geo_shot_ordinal % 2 == 0 else 0.78), 1)
    )
    end_hdg = _wrap_deg(
        float(f_dict.get("end_heading_deg", f_dict.get("heading_deg", corridor_brg + default_hdgs[geo_shot_ordinal % len(default_hdgs)])))
    )
    start_hdg = _wrap_deg(float(f_dict.get("start_heading_deg", end_hdg - 18.0)))
    if abs(_signed_angle_diff(start_hdg, end_hdg)) < 12.0:
        start_hdg = _wrap_deg(end_hdg - 18.0)
    end_pitch = _clamp_pitch(float(f_dict.get("end_pitch_deg", f_dict.get("pitch_deg", -44.0 if end_rng < 2_200_000.0 else -56.0))))
    start_pitch = _clamp_pitch(float(f_dict.get("start_pitch_deg", min(-32.0, end_pitch + 14.0) if end_pitch < -44.0 else max(-64.0, end_pitch - 12.0))))
    if abs(end_pitch - start_pitch) < 9.0:
        start_pitch = _clamp_pitch(end_pitch + 11.0 if end_pitch < -46.0 else end_pitch - 11.0)

    dlon = ((end_lon - start_lon + 540.0) % 360.0) - 180.0
    dhdg = _signed_angle_diff(start_hdg, end_hdg)

    def _pose(frac: float) -> Tuple[float, float, float, float, float]:
        f = max(0.0, min(1.0, float(frac)))
        lo = ((start_lon + dlon * f + 180.0) % 360.0) - 180.0
        la = start_lat + (end_lat - start_lat) * f
        rg = round(math.exp(math.log(max(1.0, start_rng)) * (1.0 - f) + math.log(max(1.0, end_rng)) * f), 1)
        hd = _wrap_deg(start_hdg + dhdg * f)
        pt = _clamp_pitch(start_pitch + (end_pitch - start_pitch) * f)
        return lo, la, rg, hd, pt

    t_a_end = min(accent_s, round(s0 + min(2.10, dur * 0.44), 4))
    t_b_end = min(settle_s, round(s1 - 0.58, 4))
    if t_b_end <= t_a_end + 0.65:
        t_a_end = round(s0 + min(2.05, dur * 0.42), 4)
        t_b_end = round(s1 - 0.58, 4)

    use_nadir_a = bool(f_dict.get("allow_nadir") or ((not has_nadir_so_far) and geo_shot_ordinal == 1 and start_pitch <= -56.0))
    if use_nadir_a and (t_a_end - s0) > 1.35:
        t_a_end = round(s0 + 1.35, 4)
    rig_a = "nadir_evidence" if use_nadir_a else ("globe_establish" if start_rng >= 2_400_000.0 else "terrain_skimming")
    tr_a = pick_transition_fn("cloud_occlusion_wipe" if geo_shot_ordinal % 2 == 0 else "dive_through_cloud", "heading_match_cut", s0)

    out_beats: List[Dict[str, Any]] = []
    lo0, la0, rg0, hd0, pt0 = _pose(0.0)
    lo1, la1, rg1, hd1, pt1 = _pose(0.40)
    b_a = _beat_entry(
        shot_id=sid, beat_id=f"B{idx + 1}_PHASE_A_{rig_a.upper()}", start_s=s0, end_s=t_a_end,
        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
        phase_role="setup", rig=rig_a, shot_scale="wide" if rg0 >= 1_800_000.0 else "medium",
        subject="corridor_and_country", target_mode="geo",
        lon=lo0, lat=la0, range_m=rg0,
        heading_deg=hd0, pitch_deg=-70.0 if use_nadir_a else pt0,
        heading_mode="north_up_evidence" if use_nadir_a else "route_tangent_offset",
        motion="low_altitude_skim" if rig_a == "terrain_skimming" else "two_stage_descent",
        transition_in=tr_a,
        narrative_reason_code="locate", narrative_reason="establish geographic region and scale",
        foreground_parallax=not use_nadir_a, depth_layer_count=2 if use_nadir_a else 3,
        enforce_hero_target_frac=False, hide_macro_badges=False,
    )
    b_a["end_lon"] = round(lo1, 5)
    b_a["end_lat"] = round(la1, 5)
    b_a["end_range_m"] = rg1
    b_a["end_heading_deg"] = hd1
    b_a["end_pitch_deg"] = pt1
    out_beats.append(b_a)

    n_b = max(1, math.ceil((t_b_end - t_a_end) / 2.20))
    b_step = (t_b_end - t_a_end) / n_b
    for bi in range(n_b):
        bs0 = round(t_a_end + bi * b_step, 4)
        bs1 = t_b_end if bi == n_b - 1 else round(t_a_end + (bi + 1) * b_step, 4)
        f0 = 0.40 + 0.54 * (bi / n_b)
        f1 = 0.40 + 0.54 * ((bi + 1) / n_b)
        blo0, bla0, brg0, bhd0, bpt0 = _pose(f0)
        blo1, bla1, brg1, bhd1, bpt1 = _pose(f1)
        prev_rig = out_beats[-1]["rig"]
        rig_b = "orbit_reveal" if prev_rig != "orbit_reveal" else "low_oblique_reveal"
        b_mid = _beat_entry(
            shot_id=sid,
            beat_id=f"B{idx + 1}_PHASE_B_{bi + 1}" if n_b > 1 else f"B{idx + 1}_PHASE_B_{rig_b.upper()}",
            start_s=bs0, end_s=bs1, shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
            phase_role="accent", rig=rig_b, shot_scale="medium",
            subject="corridor_and_country", target_mode="geo",
            lon=blo0, lat=bla0, range_m=brg0, heading_deg=bhd0, pitch_deg=bpt0,
            heading_mode="bounded_orbit_arc" if rig_b == "orbit_reveal" else "corridor_approach_arc",
            orbit_delta_deg=6.0 if rig_b == "orbit_reveal" else 0.0,
            motion="decelerating_track",
            transition_in="altitude_morph" if use_nadir_a and bi == 0 else "continuous",
            internal_beat="fact_accent_proof",
            narrative_reason_code="prove", narrative_reason="sweep across regional evidence cleanly",
            foreground_parallax=True, depth_layer_count=3,
            enforce_hero_target_frac=False, hide_macro_badges=False,
        )
        b_mid["end_lon"] = round(blo1, 5)
        b_mid["end_lat"] = round(bla1, 5)
        b_mid["end_range_m"] = brg1
        b_mid["end_heading_deg"] = bhd1
        b_mid["end_pitch_deg"] = bpt1
        out_beats.append(b_mid)

    slo0, sla0, srg0, shd0, spt0 = _pose(0.94)
    slo1, sla1, srg1, shd1, spt1 = _pose(1.0)
    b_set = _beat_entry(
        shot_id=sid, beat_id=f"B{idx + 1}_PHASE_C_SETTLE", start_s=t_b_end, end_s=s1,
        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
        phase_role="settle", rig="locked_oblique", shot_scale="medium",
        subject="corridor_and_country", target_mode="geo",
        lon=slo0, lat=sla0, range_m=srg0, heading_deg=shd0, pitch_deg=spt0,
        heading_mode="settle_hold_angle", motion="decelerated_settle",
        transition_in="continuous", settle_seconds=round(s1 - t_b_end, 3),
        narrative_reason_code="conclude", narrative_reason="settle oblique map frame cleanly",
        foreground_parallax=False, depth_layer_count=2,
        enforce_hero_target_frac=False, hide_macro_badges=False,
    )
    b_set["end_lon"] = round(slo1, 5)
    b_set["end_lat"] = round(sla1, 5)
    b_set["end_range_m"] = srg1
    b_set["end_heading_deg"] = shd1
    b_set["end_pitch_deg"] = spt1
    out_beats.append(b_set)
    return out_beats, "prove_evidence"


def compile_cinematic_camera_plan(
    timeline: Dict[str, Any],
    plan: Dict[str, Any],
    corridor_info: Dict[str, Any],
) -> Dict[str, Any]:
    """Compile generalized per-shot 3-phase cinematic camera_plan and Cesium camera_beats."""
    fps = max(1, int(timeline.get("fps") or 30))
    total_s = max(1.0, float(timeline.get("total_frames") or round(fps * 16.0)) / float(fps))
    shots = list(timeline.get("shots") or [])
    bounds = _compute_shot_bounds(timeline, total_s)
    if not bounds:
        return plan

    domain = str(plan.get("domain") or timeline.get("entity3d_domain") or "maritime")
    entities = list(plan.get("entities") or [])
    map_only_mode = bool(plan.get("map_only_mode") or timeline.get("map_only_3d_globe") or not entities)
    hero_entity = next((e for e in entities if e.get("role") == "hero"), entities[0] if entities else None)
    base_len_m = float((hero_entity or {}).get("base_length_m") or 66.0)
    anchor_lon = float(corridor_info.get("anchor_lon") or 0.0)
    anchor_lat = float(corridor_info.get("anchor_lat") or 0.0)
    corridor_brg = float(corridor_info.get("corridor_brg") or 65.0)
    total_len_m = max(4000.0, float(corridor_info.get("total_len_m") or 40000.0))
    countries = list(corridor_info.get("countries") or [])
    raw_waypoints = [
        (float(p[0]), float(p[1]))
        for p in (corridor_info.get("route_points") or [])
        if isinstance(p, (list, tuple)) and len(p) >= 2
    ]
    body_meta = dict(plan.get("shots_body_director") or {})
    calipers = list(plan.get("calipers") or [])

    archetype = _resolve_editorial_archetype(domain, shots, corridor_info)
    c0_lon, c0_lat = _country_target(countries[0] if countries else None, anchor_lon, anchor_lat)
    c1_lon, c1_lat = _country_target(countries[-1] if countries else None, anchor_lon, anchor_lat)
    last_complex_t = -99.0
    last_complex_name = ""

    def _corridor_end_near(start_lo: float, start_la: float, brg: float, km_dist: float) -> Tuple[float, float]:
        if raw_waypoints and len(raw_waypoints) >= 2 and archetype in ("polar_cartography", "orbital_tectonic"):
            dlat = (km_dist * 1000.0 * math.cos(math.radians(brg))) / 111320.0
            dlon = (km_dist * 1000.0 * math.sin(math.radians(brg))) / (111320.0 * max(0.25, math.cos(math.radians(start_la))))
            return (((start_lo + dlon + 180.0) % 360.0) - 180.0, max(-82.0, min(82.0, start_la + dlat)))
        dlat = (km_dist * 1000.0 * math.cos(math.radians(brg))) / 111320.0
        dlon = (km_dist * 1000.0 * math.sin(math.radians(brg))) / (111320.0 * max(0.25, math.cos(math.radians(start_la))))
        return (((start_lo + dlon + 180.0) % 360.0) - 180.0, max(-82.0, min(82.0, start_la + dlat)))

    def _pick_complex_transition(preferred: str, fallback: str, t_at: float) -> str:
        nonlocal last_complex_t, last_complex_name
        if preferred in COMPLEX_TRANSITIONS and (t_at - last_complex_t) >= COMPLEX_TRANSITION_COOLDOWN_S:
            chosen = preferred
            if chosen == last_complex_name:
                chosen = next((c for c in _COMPLEX_CYCLE if c != last_complex_name), fallback)
            if chosen in COMPLEX_TRANSITIONS:
                last_complex_t = t_at
                last_complex_name = chosen
            return chosen
        return fallback

    shot_plans: List[Dict[str, Any]] = []
    all_plan_beats: List[Dict[str, Any]] = []
    hero_shot_ordinal = 0
    geo_shot_ordinal = 0
    has_nadir_so_far = False

    n_shots = len(bounds)
    for idx, (sid, s0, s1) in enumerate(bounds):
        sh = shots[idx] if idx < len(shots) else {}
        dur = max(0.4, s1 - s0)
        diag_kind = _diag_kind_on_shot(sh)
        bm = body_meta.get(sid) or {}
        phases = list((bm.get("phases") or [])) if isinstance(bm, dict) else []
        accent_s = float(phases[1]["start_s"]) if len(phases) >= 3 else round(s0 + dur * 0.54, 4)
        settle_s = float(phases[2]["start_s"]) if len(phases) >= 3 else round(s1 - min(0.75, max(0.55, dur * 0.16)), 4)

        # Ensure Phase A never exceeds ~2.6s uninterrupted passive stretch before Phase B
        if dur > BODY_PHASE_THRESHOLD_S:
            if accent_s - s0 > 2.45:
                accent_s = round(s0 + min(2.35, dur * 0.48), 4)
            if settle_s <= accent_s + 0.72:
                settle_s = round(min(s1 - 0.55, accent_s + 0.78), 4)
            if s1 - settle_s < 0.55:
                settle_s = round(max(accent_s + 0.65, s1 - 0.58), 4)

        shot_caliper = any(str(cal.get("shot_id") or "") == sid for cal in calipers)
        shot_hero = _pick_active_hero_entity(entities, hero_entity, sid, (s0 + s1) * 0.5)
        shot_dom = str((shot_hero or {}).get("domain") or domain)
        shot_base_len_m = float((shot_hero or {}).get("base_length_m") or base_len_m)
        is_multi_scheduled = bool((shot_hero or {}).get("shot_ids"))
        shot_mid = _sample_entity_at_time(shot_hero, (s0 + s1) * 0.5, total_s, anchor_lon, anchor_lat, corridor_brg)
        s_lon = shot_mid["lon"] if is_multi_scheduled else anchor_lon
        s_lat = shot_mid["lat"] if is_multi_scheduled else anchor_lat
        s_brg = shot_mid["heading_deg"] if is_multi_scheduled else corridor_brg
        ed_focus = (sh.get("editorial") or {}).get("camera_focus") if isinstance(sh.get("editorial"), dict) else None
        cam_focus = (
            sh.get("camera_focus")
            if isinstance(sh.get("camera_focus"), dict)
            else (ed_focus if isinstance(ed_focus, dict) else None)
        )
        shot_has_photo = any(
            str((ov or {}).get("type") or "").lower() in {"documentary_photo_callout", "reference_photo"}
            for ov in (sh.get("overlays") or [])
            if isinstance(ov, dict)
        )
        prefer_scheduled_hero = bool(
            is_multi_scheduled
            and shot_hero is not None
            and not (isinstance(sh.get("overlays"), list) and any(str((ov or {}).get("type") or "").lower() in {"tectonic_divergence", "equal_area_comparison", "area_comparison", "ocean_depth_profile", "orbital_altitude_diagram", "scientific_flow_field", "canal_lock_diagram", "river_confluence_diagram", "timezone_calendar_gag"} for ov in (sh.get("overlays") or []) if isinstance(ov, dict)))
            and (
                cam_focus is None
                or (bool(cam_focus.get("synthesized_from_script")) and not bool(cam_focus.get("force_geo")))
            )
        )
        beats: List[Dict[str, Any]] = []

        if idx == 0:
            # --- HOOK SHOT (locate + dramatic 3D hero reveal; never >2.35s per beat; setup->accent->settle if >3.8s) ---
            hook_need_settle = dur > BODY_PHASE_THRESHOLD_S
            hook_end = round(s1 - 0.62, 4) if hook_need_settle else s1
            split_t = (
                round(s0 + min(max(1.15, (hook_end - s0) * 0.44), 2.15), 4)
                if (hook_end - s0) >= 2.2
                else round(s0 + (hook_end - s0) * 0.48, 4)
            )
            if (not hook_need_settle) and (hook_end - split_t) > 2.35:
                hook_need_settle = True
                hook_end = round(s1 - 0.58, 4)
                split_t = round(s0 + min(max(1.15, (hook_end - s0) * 0.44), 2.15), 4)

            has_explicit_schedule = any(isinstance(e, dict) and bool(e.get("shot_ids")) for e in entities)
            shot01_has_scheduled_hero = (not map_only_mode) and bool(entities) and (
                (not has_explicit_schedule)
                or any(
                    "SHOT_01" in (e.get("shot_ids") or [])
                    for e in entities
                    if isinstance(e, dict) and e.get("shot_ids")
                )
            )

            if (cam_focus is not None or map_only_mode) and not shot01_has_scheduled_hero:
                cam_f0 = cam_focus or {}
                reg_lon = float(cam_f0["lon"]) if cam_f0.get("lon") is not None else c0_lon
                reg_lat = float(cam_f0["lat"]) if cam_f0.get("lat") is not None else c0_lat
                end_lon_h = float(cam_f0.get("end_lon", reg_lon))
                end_lat_h = float(cam_f0.get("end_lat", reg_lat))
                reg_rng = float(cam_f0["range_m"]) if cam_f0.get("range_m") else _regional_range(domain, total_len_m, 0.85)
                end_rng_h = float(cam_f0.get("end_range_m") or round(reg_rng * 0.88, 1))
                reg_hdg = float(cam_f0["heading_deg"]) if cam_f0.get("heading_deg") is not None else _wrap_deg(corridor_brg - 58.0)
                end_hdg_h = float(cam_f0.get("end_heading_deg") if cam_f0.get("end_heading_deg") is not None else _wrap_deg(reg_hdg + 14.0))
                if abs(_signed_angle_diff(reg_hdg, end_hdg_h)) < 12.0:
                    end_hdg_h = _wrap_deg(reg_hdg + 14.0)
                reg_pitch = _clamp_pitch(float(cam_f0["pitch_deg"])) if cam_f0.get("pitch_deg") is not None else (-64.0 if reg_rng >= 2_500_000.0 else -52.0)
                end_pitch_h = _clamp_pitch(float(cam_f0["end_pitch_deg"])) if cam_f0.get("end_pitch_deg") is not None else min(-42.0, reg_pitch + 14.0)
                if abs(end_pitch_h - reg_pitch) < 10.0:
                    end_pitch_h = _clamp_pitch(reg_pitch + 11.0 if reg_pitch < -46.0 else reg_pitch - 11.0)
                dlon_h = ((end_lon_h - reg_lon + 540.0) % 360.0) - 180.0
                dhdg_h = _signed_angle_diff(reg_hdg, end_hdg_h)

                def _hook_pose(frac: float) -> Tuple[float, float, float, float, float]:
                    f = max(0.0, min(1.0, float(frac)))
                    lo = ((reg_lon + dlon_h * f + 180.0) % 360.0) - 180.0
                    la = reg_lat + (end_lat_h - reg_lat) * f
                    rg = round(math.exp(math.log(max(1.0, reg_rng)) * (1.0 - f) + math.log(max(1.0, end_rng_h)) * f), 1)
                    hd = _wrap_deg(reg_hdg + dhdg_h * f)
                    pt = _clamp_pitch(reg_pitch + (end_pitch_h - reg_pitch) * f)
                    return lo, la, rg, hd, pt

                split_hook = round(s0 + min(1.25, max(0.85, (hook_end - s0) * 0.34)), 4)
                lo0, la0, rg0, hd0, pt0 = _hook_pose(0.0)
                lo1, la1, rg1, hd1, pt1 = _hook_pose(0.32)
                open_rig = "globe_establish" if reg_rng >= 2_400_000.0 else "low_oblique_reveal"
                b_open = _beat_entry(
                    shot_id=sid, beat_id="B1_MACRO_HOOK_OPEN", start_s=s0, end_s=split_hook,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="setup" if hook_need_settle else "hook_locate",
                    rig=open_rig,
                    shot_scale="wide", subject="corridor_and_country", target_mode="geo",
                    lon=lo0, lat=la0, range_m=rg0,
                    heading_deg=hd0, pitch_deg=pt0,
                    heading_mode="oblique_azimuth_offset", motion="slow_push_orbit",
                    transition_in="continuous",
                    narrative_reason_code="locate", narrative_reason="open immediately on crisp continental geography without blurry close-ground overzoom",
                    foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                )
                b_open["end_lon"] = round(lo1, 5)
                b_open["end_lat"] = round(la1, 5)
                b_open["end_range_m"] = rg1
                b_open["end_heading_deg"] = hd1
                b_open["end_pitch_deg"] = pt1
                beats.append(b_open)
                n_mid = max(1, math.ceil((hook_end - split_hook) / 2.20))
                mid_step = (hook_end - split_hook) / n_mid
                for mi in range(n_mid):
                    ms0 = round(split_hook + mi * mid_step, 4)
                    ms1 = hook_end if mi == n_mid - 1 else round(split_hook + (mi + 1) * mid_step, 4)
                    f0 = 0.32 + 0.60 * (mi / n_mid)
                    f1 = 0.32 + 0.60 * ((mi + 1) / n_mid)
                    mlo0, mla0, mrg0, mhd0, mpt0 = _hook_pose(f0)
                    mlo1, mla1, mrg1, mhd1, mpt1 = _hook_pose(f1)
                    if mi == 0:
                        req_mid_rig = str((cam_focus or {}).get("style") or "low_oblique_reveal")
                        if req_mid_rig == open_rig:
                            req_mid_rig = "orbit_reveal" if open_rig != "orbit_reveal" else "low_oblique_reveal"
                        b_mid = _beat_entry(
                            shot_id=sid, beat_id="B1_REGIONAL_OBLIQUE", start_s=ms0, end_s=ms1,
                            shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                            phase_role="accent" if hook_need_settle else "hook_locate",
                            rig=req_mid_rig, shot_scale="medium",
                            subject="corridor_and_country", target_mode="geo",
                            lon=mlo0, lat=mla0, range_m=mrg0,
                            heading_deg=mhd0, pitch_deg=mpt0,
                            heading_mode="corridor_approach_arc", motion="two_stage_descent",
                            transition_in="continuous",
                            narrative_reason_code="locate", narrative_reason="reveal framed nations and corridors crisply",
                            foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                        )
                    else:
                        alt_rig_h = "orbit_reveal" if beats[-1]["rig"] != "orbit_reveal" else "low_oblique_reveal"
                        b_mid = _beat_entry(
                            shot_id=sid, beat_id=f"B1_REGIONAL_ORBIT_{mi}", start_s=ms0, end_s=ms1,
                            shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                            phase_role="accent" if hook_need_settle else "hook_locate",
                            rig=alt_rig_h, shot_scale="medium",
                            subject="corridor_and_country", target_mode="geo",
                            lon=mlo0, lat=mla0, range_m=mrg0,
                            heading_deg=mhd0, pitch_deg=mpt0,
                            heading_mode="bounded_orbit_arc", orbit_delta_deg=6.0, motion="decelerating_track",
                            transition_in="continuous",
                            narrative_reason_code="locate", narrative_reason="arc cleanly across framed geography without static composition",
                            foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                        )
                    b_mid["end_lon"] = round(mlo1, 5)
                    b_mid["end_lat"] = round(mla1, 5)
                    b_mid["end_range_m"] = mrg1
                    b_mid["end_heading_deg"] = mhd1
                    b_mid["end_pitch_deg"] = mpt1
                    beats.append(b_mid)
                if hook_need_settle:
                    slo0, sla0, srg0, shd0, spt0 = _hook_pose(0.92)
                    slo1, sla1, srg1, shd1, spt1 = _hook_pose(1.0)
                    b_set = _beat_entry(
                        shot_id=sid, beat_id="B1_HOOK_SETTLE", start_s=hook_end, end_s=s1,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="settle", rig="locked_oblique", shot_scale="medium",
                        subject="corridor_and_country", target_mode="geo",
                        lon=slo0, lat=sla0, range_m=srg0,
                        heading_deg=shd0, pitch_deg=spt0,
                        heading_mode="settle_hold_angle", motion="decelerated_settle",
                        transition_in="continuous", settle_seconds=round(s1 - hook_end, 3),
                        narrative_reason_code="conclude", narrative_reason="settle oblique hook view cleanly",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    )
                    b_set["end_lon"] = round(slo1, 5)
                    b_set["end_lat"] = round(sla1, 5)
                    b_set["end_range_m"] = srg1
                    b_set["end_heading_deg"] = shd1
                    b_set["end_pitch_deg"] = spt1
                    beats.append(b_set)
            elif archetype == "polar_cartography":
                # Polar cartography: 3D orbital hero establish -> coastal globe reveal (never shearing 75N snow cap)
                t_hero_end = round(s0 + min(1.30, (hook_end - s0) * 0.38), 4)
                coast_lat = _coastal_relief_lat(c0_lat)
                beats.append(_beat_entry(
                    shot_id=sid, beat_id="B1_ESTABLISH", start_s=s0, end_s=t_hero_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="setup" if hook_need_settle else "hook_establish",
                    rig="orbital_follow", shot_scale="close",
                    subject="hero_entity", target_mode="hero_entity",
                    lon=anchor_lon, lat=anchor_lat,
                    range_m=_hero_close_range(domain, base_len_m, "close"),
                    heading_deg=corridor_brg + 132.0, pitch_deg=-22.0,
                    heading_mode="entity_leading_three_quarter", azimuth_offset_deg=132.0,
                    motion="oncoming_lead_track", transition_in="continuous",
                    narrative_reason_code="scale_speed", narrative_reason="establish 3D orbital hero before polar reveal",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=True, hero_screen_target_frac=(0.18, 0.30),
                    hide_macro_badges=True,
                ))
                reg_polar_rng = min(2_600_000.0, _regional_range(domain, total_len_m, 0.72))
                if (hook_end - t_hero_end) > 2.30:
                    t_tilt_mid = round((t_hero_end + hook_end) * 0.5, 4)
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_TILT_REVEAL", start_s=t_hero_end, end_s=t_tilt_mid,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_reveal",
                        rig="globe_establish", shot_scale="wide",
                        subject="primary_region", target_mode="geo",
                        lon=c0_lon, lat=coast_lat, range_m=reg_polar_rng,
                        heading_deg=corridor_brg - 18.0, pitch_deg=-42.0,
                        heading_mode="oblique_azimuth_offset", motion="slow_push_orbit",
                        transition_in="altitude_morph",
                        narrative_reason_code="locate", narrative_reason="locate coastal region on curved globe",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_TILT_ORBIT", start_s=t_tilt_mid, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_reveal",
                        rig="low_oblique_reveal", shot_scale="medium",
                        subject="primary_country", target_mode="geo",
                        lon=c0_lon, lat=coast_lat, range_m=min(2_100_000.0, round(reg_polar_rng * 0.82, 1)),
                        heading_deg=corridor_brg - 8.0, pitch_deg=-34.0,
                        heading_mode="route_tangent_offset", motion="oblique_tilt_push",
                        transition_in="heading_match_cut",
                        narrative_reason_code="locate", narrative_reason="frame coastal fjord silhouette with flag",
                        foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                    ))
                else:
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_TILT_REVEAL", start_s=t_hero_end, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_reveal",
                        rig="globe_establish", shot_scale="wide",
                        subject="primary_region", target_mode="geo",
                        lon=c0_lon, lat=coast_lat, range_m=reg_polar_rng,
                        heading_deg=corridor_brg - 18.0, pitch_deg=-42.0,
                        heading_mode="oblique_azimuth_offset", motion="slow_push_orbit",
                        transition_in="altitude_morph",
                        narrative_reason_code="locate", narrative_reason="locate coastal region on curved globe",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
                if hook_need_settle:
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_HOOK_SETTLE", start_s=hook_end, end_s=s1,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="settle", rig="locked_oblique", shot_scale="medium",
                        subject="primary_country", target_mode="geo",
                        lon=c0_lon, lat=coast_lat, range_m=min(2_100_000.0, round(reg_polar_rng * 0.82, 1)),
                        heading_deg=corridor_brg - 12.0, pitch_deg=-35.0,
                        heading_mode="settle_hold_angle", motion="decelerated_settle",
                        transition_in="continuous" if (hook_end - t_hero_end) > 2.30 else "heading_match_cut",
                        settle_seconds=round(s1 - hook_end, 3),
                        narrative_reason_code="conclude", narrative_reason="brief hook oblique settle before body transition",
                        foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                    ))
            elif archetype == "orbital_tectonic":
                # Tectonic conflict first at 00:00 (sliced landmass + fault + badge) -> match cut to 3D orbital hero
                coast_lat = _coastal_relief_lat(c0_lat)
                beats.append(_beat_entry(
                    shot_id=sid, beat_id="B1_TECTONIC_HOOK_OPEN", start_s=s0, end_s=split_t,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="setup" if hook_need_settle else "hook_locate",
                    rig="low_oblique_reveal", shot_scale="medium",
                    subject="corridor_and_country", target_mode="geo",
                    lon=c0_lon, lat=coast_lat,
                    range_m=min(980_000.0, _regional_range(domain, total_len_m, 0.52)),
                    heading_deg=corridor_brg - 24.0, pitch_deg=-34.0,
                    heading_mode="corridor_approach_arc", motion="two_stage_descent",
                    transition_in="continuous",
                    narrative_reason_code="locate", narrative_reason="reveal sliced tectonic landmark and fault immediately at 0s",
                    foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                ))
                if (hook_end - split_t) > 2.30:
                    t_orb_mid = round((split_t + hook_end) * 0.5, 4)
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_ORBITAL_SATELLITE", start_s=split_t, end_s=t_orb_mid,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_hero",
                        rig="orbital_follow", shot_scale="close",
                        subject="hero_entity", target_mode="hero_entity",
                        lon=anchor_lon, lat=anchor_lat,
                        range_m=_hero_close_range(domain, base_len_m, "close"),
                        heading_deg=corridor_brg + 132.0, pitch_deg=-22.0,
                        heading_mode="entity_leading_three_quarter", azimuth_offset_deg=132.0,
                        motion="oncoming_lead_track", transition_in="map_to_model_match_cut",
                        narrative_reason_code="scale_speed", narrative_reason="match-cut to 3D orbital sensor tracking rift",
                        foreground_parallax=True, depth_layer_count=3,
                        enforce_hero_target_frac=True, hero_screen_target_frac=(0.18, 0.31),
                        hide_macro_badges=True,
                    ))
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_ORBITAL_TRACK", start_s=t_orb_mid, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_hero",
                        rig="side_tracking", shot_scale="medium_close",
                        subject="hero_entity", target_mode="hero_entity",
                        lon=anchor_lon, lat=anchor_lat,
                        range_m=round(_hero_close_range(domain, base_len_m, "medium_close") * 1.15, 1),
                        heading_deg=corridor_brg + 92.0, pitch_deg=-26.0,
                        heading_mode="entity_beam_side", azimuth_offset_deg=92.0,
                        motion="parallel_side_track", transition_in="heading_match_cut",
                        narrative_reason_code="scale_speed", narrative_reason="lateral orbital track across rift horizon",
                        foreground_parallax=True, depth_layer_count=3,
                        enforce_hero_target_frac=True, hero_screen_target_frac=(0.15, 0.27),
                        hide_macro_badges=True,
                    ))
                else:
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_ORBITAL_SATELLITE", start_s=split_t, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_hero",
                        rig="orbital_follow", shot_scale="close",
                        subject="hero_entity", target_mode="hero_entity",
                        lon=anchor_lon, lat=anchor_lat,
                        range_m=_hero_close_range(domain, base_len_m, "close"),
                        heading_deg=corridor_brg + 132.0, pitch_deg=-22.0,
                        heading_mode="entity_leading_three_quarter", azimuth_offset_deg=132.0,
                        motion="oncoming_lead_track", transition_in="map_to_model_match_cut",
                        narrative_reason_code="scale_speed", narrative_reason="match-cut to 3D orbital sensor tracking rift",
                        foreground_parallax=True, depth_layer_count=3,
                        enforce_hero_target_frac=True, hero_screen_target_frac=(0.18, 0.31),
                        hide_macro_badges=True,
                    ))
                if hook_need_settle:
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_HOOK_SETTLE", start_s=hook_end, end_s=s1,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="settle", rig="locked_oblique", shot_scale="medium",
                        subject="corridor_and_country", target_mode="geo",
                        lon=c0_lon, lat=coast_lat,
                        range_m=min(1_050_000.0, _regional_range(domain, total_len_m, 0.56)),
                        heading_deg=corridor_brg - 16.0, pitch_deg=-35.0,
                        heading_mode="settle_hold_angle", motion="decelerated_settle",
                        transition_in="heading_match_cut",
                        settle_seconds=round(s1 - hook_end, 3),
                        narrative_reason_code="conclude", narrative_reason="settle oblique rift horizon cleanly",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
            else:
                # Hero leading / orbital 3/4 -> motivated pass wipe / contrail cut -> oblique regional establish
                hero_rig = "orbital_follow" if domain in ("space", "rocket") else "leading_three_quarter"
                hero_pitch = -22.0 if domain in ("space", "aviation") else -20.0
                hero_az = 142.0 if hero_rig == "leading_three_quarter" else 132.0
                tr_mid = _pick_complex_transition(
                    "entity_pass_wipe" if domain == "space" else "cloud_occlusion_wipe",
                    "contrail_route_match_cut" if domain == "aviation" else "map_to_model_match_cut",
                    split_t,
                )
                wipe_dur = 0.42 if tr_mid == "entity_pass_wipe" and dur >= 2.8 and (split_t - s0) >= 1.25 else 0.0
                t_a_end = round(split_t - wipe_dur, 4)
                beats.append(_beat_entry(
                    shot_id=sid, beat_id="B1_HERO_HOOK", start_s=s0, end_s=t_a_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="setup" if hook_need_settle else "hook_hero",
                    rig=hero_rig, shot_scale="close",
                    subject="hero_entity", target_mode="hero_entity",
                    lon=anchor_lon, lat=anchor_lat,
                    range_m=_hero_close_range(domain, base_len_m, "close"),
                    heading_deg=corridor_brg + hero_az, pitch_deg=hero_pitch,
                    heading_mode="entity_leading_three_quarter", azimuth_offset_deg=hero_az,
                    motion="oncoming_lead_track", transition_in="continuous",
                    narrative_reason_code="scale_speed", narrative_reason="establish 3D hero momentum and scale",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=True, hero_screen_target_frac=(0.18, 0.31),
                    hide_macro_badges=True,
                ))
                if wipe_dur > 0.0:
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_PASS_WIPE", start_s=t_a_end, end_s=split_t,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="setup_wipe" if hook_need_settle else "hook_wipe",
                        rig="entity_pass_wipe", shot_scale="close",
                        subject="hero_entity", target_mode="hero_wipe",
                        lon=anchor_lon, lat=anchor_lat,
                        range_m=_hero_close_range(domain, base_len_m, "close") * 0.85,
                        heading_deg=corridor_brg + 88.0, pitch_deg=-18.0,
                        heading_mode="entity_lateral_wipe", azimuth_offset_deg=88.0,
                        motion="foreground_wipe_pass", transition_in="entity_pass_wipe",
                        narrative_reason_code="scale_speed", narrative_reason="foreground entity wipe into geography",
                        foreground_parallax=True, depth_layer_count=3,
                        enforce_hero_target_frac=True, hero_screen_target_frac=(0.24, 0.34),
                        hide_macro_badges=True,
                    ))
                reg_rig = "macro_to_micro" if domain != "aviation" else "low_oblique_reveal"
                reg_lon = float(cam_focus["lon"]) if (cam_focus and cam_focus.get("lon") is not None) else c0_lon
                reg_lat = float(cam_focus["lat"]) if (cam_focus and cam_focus.get("lat") is not None) else c0_lat
                reg_rng = float(cam_focus["range_m"]) if (cam_focus and cam_focus.get("range_m")) else _regional_range(domain, total_len_m, 0.72)
                reg_hdg = float(cam_focus["heading_deg"]) if (cam_focus and cam_focus.get("heading_deg") is not None) else (corridor_brg - 28.0)
                if (hook_end - split_t) > 2.35:
                    t_reg_mid = round((split_t + hook_end) * 0.5, 4)
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_REGIONAL_OBLIQUE", start_s=split_t, end_s=t_reg_mid,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_locate",
                        rig=reg_rig, shot_scale="wide", subject="corridor_and_country", target_mode="geo",
                        lon=reg_lon, lat=reg_lat, range_m=reg_rng,
                        heading_deg=reg_hdg, pitch_deg=-39.0,
                        heading_mode="corridor_approach_arc", motion="two_stage_descent",
                        transition_in=tr_mid,
                        narrative_reason_code="locate", narrative_reason="locate regional corridor with curved horizon",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
                    b_ro = _beat_entry(
                        shot_id=sid, beat_id="B1_REGIONAL_ORBIT", start_s=t_reg_mid, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_locate",
                        rig="orbit_reveal", shot_scale="medium", subject="corridor_and_country", target_mode="geo",
                        lon=reg_lon, lat=reg_lat, range_m=round(reg_rng * 0.94, 1),
                        heading_deg=_wrap_deg(reg_hdg + 6.0), pitch_deg=-37.0,
                        heading_mode="corridor_approach_arc", orbit_delta_deg=0.0, motion="decelerating_track",
                        transition_in="continuous",
                        narrative_reason_code="locate", narrative_reason="pivot to lower oblique corridor frame",
                        foreground_parallax=True, depth_layer_count=3, hide_macro_badges=False,
                    )
                    b_ro["end_range_m"] = round(reg_rng * 0.88, 1) if cam_focus else _regional_range(domain, total_len_m, 0.62)
                    b_ro["end_heading_deg"] = _wrap_deg((reg_hdg + 14.0) if cam_focus else (corridor_brg - 14.0))
                    b_ro["end_pitch_deg"] = -34.0
                    beats.append(b_ro)
                else:
                    maritime_pinch = domain == "maritime" and bool((plan.get("stage_effects") or {}).get("pinch_target"))
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_REGIONAL_OBLIQUE", start_s=split_t, end_s=hook_end,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="accent" if hook_need_settle else "hook_locate",
                        rig="locked_oblique" if maritime_pinch else reg_rig,
                        shot_scale="wide", subject="corridor_and_country", target_mode="geo",
                        lon=reg_lon, lat=reg_lat, range_m=reg_rng,
                        heading_deg=0.0 if maritime_pinch else reg_hdg,
                        pitch_deg=-58.0 if maritime_pinch else -42.0,
                        heading_mode="north_up_evidence" if maritime_pinch else "corridor_approach_arc",
                        motion="decelerated_settle" if maritime_pinch else "two_stage_descent",
                        transition_in=tr_mid,
                        narrative_reason_code="locate", narrative_reason="locate regional corridor with curved horizon",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
                if hook_need_settle:
                    maritime_pinch_s = domain == "maritime" and bool((plan.get("stage_effects") or {}).get("pinch_target"))
                    beats.append(_beat_entry(
                        shot_id=sid, beat_id="B1_HOOK_SETTLE", start_s=hook_end, end_s=s1,
                        shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                        phase_role="settle", rig="locked_oblique", shot_scale="medium",
                        subject="corridor_and_country", target_mode="geo",
                        lon=reg_lon, lat=reg_lat, range_m=round(reg_rng * 0.88, 1) if cam_focus else _regional_range(domain, total_len_m, 0.62),
                        heading_deg=0.0 if maritime_pinch_s else _wrap_deg((reg_hdg + 16.0) if cam_focus else (corridor_brg - 10.0)),
                        pitch_deg=-58.0 if maritime_pinch_s else -33.0,
                        heading_mode="settle_hold_angle", motion="decelerated_settle",
                        transition_in="continuous",
                        settle_seconds=round(s1 - hook_end, 3),
                        narrative_reason_code="conclude", narrative_reason="settle oblique hook view cleanly",
                        foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    ))
            role_label = "hook_locate_and_intrigue"

        elif idx == n_shots - 1 and n_shots >= 3:
            # --- PAYOFF SHOT (3-phase when >3.8s: setup micro_to_macro -> accent panoramic prove (<=2.35s/beat) -> settle locked_oblique) ---
            phase_a_end = min(accent_s, round(s0 + min(2.25, dur * 0.44), 4))
            phase_b_end = min(settle_s, round(s1 - 0.62, 4))
            if phase_b_end <= phase_a_end + 0.55:
                phase_a_end = round(s0 + min(2.10, dur * 0.42), 4)
                phase_b_end = round(s1 - 0.62, 4)
            tr_payoff = _pick_complex_transition(
                "foreground_object_wipe" if domain in ("space", "maritime") else "heading_match_cut",
                "map_to_model_match_cut",
                s0,
            )
            if domain == "aviation" and archetype == "flight_corridor":
                tr_payoff = "entity_pass_wipe" if (s0 - last_complex_t) >= COMPLEX_TRANSITION_COOLDOWN_S and last_complex_name != "entity_pass_wipe" else "contrail_route_match_cut"
                if tr_payoff == "entity_pass_wipe":
                    last_complex_t = s0
                    last_complex_name = "entity_pass_wipe"
            payoff_compact_geo = domain == "maritime" and dur <= 3.85
            payoff_start_target = "geo" if (map_only_mode or cam_focus or archetype in ("polar_cartography", "orbital_tectonic") or payoff_compact_geo) else "hero_entity"
            p_end_lon = float(cam_focus.get("end_lon", cam_focus.get("lon", c1_lon))) if cam_focus else c1_lon
            p_end_lat = float(cam_focus.get("end_lat", cam_focus.get("lat", c1_lat))) if cam_focus else c1_lat
            p_start_lon = float(cam_focus.get("start_lon", cam_focus.get("lon", p_end_lon if cam_focus else anchor_lon))) if cam_focus else anchor_lon
            p_start_lat = float(cam_focus.get("start_lat", cam_focus.get("lat", p_end_lat if cam_focus else anchor_lat))) if cam_focus else anchor_lat
            p_end_rng = (
                float(cam_focus["end_range_m"])
                if (cam_focus and cam_focus.get("end_range_m"))
                else (
                    float(cam_focus["range_m"])
                    if (cam_focus and cam_focus.get("range_m"))
                    else _regional_range(domain, total_len_m, 1.04)
                )
            )
            p_start_rng = (
                float(cam_focus["start_range_m"])
                if (cam_focus and cam_focus.get("start_range_m"))
                else (
                    round(p_end_rng * 0.72, 1)
                    if cam_focus
                    else (
                        _regional_range(domain, total_len_m, 0.56 if payoff_compact_geo else (0.44 if archetype == "orbital_tectonic" else 0.36))
                        if payoff_start_target == "geo"
                        else _hero_close_range(domain, base_len_m, "medium_close")
                    )
                )
            )
            p_end_hdg = float(cam_focus.get("end_heading_deg", cam_focus.get("heading_deg", corridor_brg - 104.0))) if cam_focus else _wrap_deg(corridor_brg - 104.0)
            p_start_hdg = float(cam_focus.get("start_heading_deg", _wrap_deg(p_end_hdg + 14.0))) if cam_focus else _wrap_deg(corridor_brg - 134.0)
            if abs(_signed_angle_diff(p_start_hdg, p_end_hdg)) < 12.0:
                p_start_hdg = _wrap_deg(p_end_hdg + 14.0)
            p_end_pitch = (
                _clamp_pitch(float(cam_focus["end_pitch_deg"]))
                if (cam_focus and cam_focus.get("end_pitch_deg") is not None)
                else (
                    _clamp_pitch(float(cam_focus["pitch_deg"]))
                    if (cam_focus and cam_focus.get("pitch_deg") is not None)
                    else ((-64.0 if p_end_rng >= 3_400_000.0 else -50.0) if cam_focus else -48.0)
                )
            )
            p_start_pitch = (
                _clamp_pitch(float(cam_focus["start_pitch_deg"]))
                if (cam_focus and cam_focus.get("start_pitch_deg") is not None)
                else (_clamp_pitch(max(-42.0, p_end_pitch + 16.0)) if cam_focus else (-52.0 if payoff_compact_geo else -26.0))
            )
            if abs(p_end_pitch - p_start_pitch) < 9.0:
                p_start_pitch = _clamp_pitch(p_end_pitch + 10.0 if p_end_pitch < -44.0 else p_end_pitch - 10.0)
            p_dlon = ((p_end_lon - p_start_lon + 540.0) % 360.0) - 180.0
            p_dhdg = _signed_angle_diff(p_start_hdg, p_end_hdg)

            def _payoff_pose(frac: float) -> Tuple[float, float, float, float, float]:
                f = max(0.0, min(1.0, float(frac)))
                lo = ((p_start_lon + p_dlon * f + 180.0) % 360.0) - 180.0
                la = p_start_lat + (p_end_lat - p_start_lat) * f
                rg = round(math.exp(math.log(max(1.0, p_start_rng)) * (1.0 - f) + math.log(max(1.0, p_end_rng)) * f), 1)
                hd = _wrap_deg(p_start_hdg + p_dhdg * f)
                pt = _clamp_pitch(p_start_pitch + (p_end_pitch - p_start_pitch) * f)
                return lo, la, rg, hd, pt

            plo0, pla0, prg0, phd0, ppt0 = _payoff_pose(0.0)
            plo1, pla1, prg1, phd1, ppt1 = _payoff_pose(0.38)
            po_rig_a = "low_oblique_reveal" if (payoff_compact_geo or cam_focus or map_only_mode) else "micro_to_macro_payoff"
            po_is_hero = payoff_start_target in ("hero_entity", "hero_wipe")
            po_az0, po_az1 = -138.0, -124.0
            po_rng0 = round(_hero_close_range(domain, base_len_m, "medium") * 1.18, 1) if po_is_hero else prg0
            po_rng1 = round(_hero_close_range(domain, base_len_m, "medium") * 1.45, 1) if po_is_hero else prg1
            b_po_a = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_PAYOFF_PULL", start_s=s0, end_s=phase_a_end,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="setup", rig=po_rig_a, shot_scale="medium",
                subject="hero_and_local_context", target_mode=payoff_start_target,
                lon=plo0, lat=pla0, range_m=po_rng0,
                heading_deg=_wrap_deg(corridor_brg + po_az0) if po_is_hero else phd0,
                pitch_deg=-34.0 if po_is_hero else ppt0,
                heading_mode="payoff_panoramic_pullback",
                azimuth_offset_deg=po_az0 if po_is_hero else 0.0,
                motion="decelerating_pullback", transition_in="heading_match_cut" if (payoff_compact_geo and not cam_focus) else ("continuous" if payoff_compact_geo else tr_payoff),
                narrative_reason_code="conclude", narrative_reason="pull back from local proof toward corridor",
                orbit_delta_deg=0.0 if (po_is_hero or payoff_compact_geo or cam_focus) else -7.5,
                foreground_parallax=not payoff_compact_geo,
                depth_layer_count=2 if payoff_compact_geo else 3,
                hide_macro_badges=False,
            )
            if po_is_hero:
                b_po_a["end_range_m"] = po_rng1
                b_po_a["end_heading_deg"] = _wrap_deg(corridor_brg + po_az1)
                b_po_a["end_pitch_deg"] = -44.0
                b_po_a["end_azimuth_offset_deg"] = po_az1
            elif cam_focus or payoff_start_target == "geo":
                b_po_a["end_lon"] = round(plo1, 5)
                b_po_a["end_lat"] = round(pla1, 5)
                b_po_a["end_range_m"] = prg1
                b_po_a["end_heading_deg"] = phd1
                b_po_a["end_pitch_deg"] = ppt1
            beats.append(b_po_a)
            pan_rig = "globe_establish" if total_len_m > 1_200_000.0 else "low_oblique_reveal"
            req_payoff_nadir = bool(
                (cam_focus and cam_focus.get("allow_nadir"))
                or ((not has_nadir_so_far) and not (cam_focus and cam_focus.get("pitch_deg") is not None))
            )
            if (phase_b_end - phase_a_end) > 2.25:
                n_pan = max(2, math.ceil((phase_b_end - phase_a_end) / 2.10))
                pan_step = (phase_b_end - phase_a_end) / n_pan
                for pi in range(n_pan):
                    ps0 = round(phase_a_end + pi * pan_step, 4)
                    ps1 = phase_b_end if pi == n_pan - 1 else round(phase_a_end + (pi + 1) * pan_step, 4)
                    f0 = 0.38 + 0.56 * (pi / n_pan)
                    f1 = 0.38 + 0.56 * ((pi + 1) / n_pan)
                    blo0, bla0, brg0, bhd0, bpt0 = _payoff_pose(f0)
                    blo1, bla1, brg1, bhd1, bpt1 = _payoff_pose(f1)
                    if req_payoff_nadir and pi == 0 and (ps1 - ps0) <= 2.15:
                        p_rig = "nadir_evidence"
                    elif pi % 2 == 0:
                        p_rig = "orbit_reveal" if cam_focus else "low_oblique_reveal"
                    else:
                        p_rig = "globe_establish" if (total_len_m > 1_200_000.0 and not cam_focus) else "low_oblique_reveal"
                    p_scale = "wide" if (pi % 2 == 0 or n_pan == 2) else "medium"
                    is_nad_pan = (p_rig == "nadir_evidence")
                    p_pitch = -75.0 if is_nad_pan else bpt0
                    b_pan = _beat_entry(
                        shot_id=sid,
                        beat_id=f"B{idx + 1}_PAYOFF_PANORAMA_{pi + 1}",
                        start_s=ps0,
                        end_s=ps1,
                        shot_start_s=s0,
                        shot_dur_s=dur,
                        total_s=total_s,
                        phase_role="accent",
                        rig=p_rig,
                        shot_scale=p_scale,
                        subject="full_corridor_and_destination",
                        target_mode="geo",
                        lon=blo0,
                        lat=bla0,
                        range_m=brg0,
                        heading_deg=0.0 if is_nad_pan else bhd0,
                        pitch_deg=p_pitch,
                        heading_mode="north_up_evidence" if is_nad_pan else "oblique_azimuth_offset",
                        orbit_delta_deg=0.0 if (cam_focus or is_nad_pan) else (5.0 if p_rig == "orbit_reveal" else 0.0),
                        motion="evidence_lock_drift" if is_nad_pan else "decelerating_track",
                        transition_in="altitude_morph" if is_nad_pan else ("heading_match_cut" if (pi > 0 and beats and beats[-1]["rig"] == "nadir_evidence") else "continuous"),
                        internal_beat="conclusion_corridor_reveal",
                        narrative_reason_code="prove" if is_nad_pan else "conclude",
                        narrative_reason="top-down corridor verification before oblique finale" if is_nad_pan else "panoramic conclusion progression across destination horizon",
                        foreground_parallax=(not is_nad_pan and pi % 2 == 0),
                        depth_layer_count=2 if is_nad_pan else (3 if pi % 2 == 0 else 2),
                        hide_macro_badges=False,
                        is_evidence_hold=is_nad_pan,
                    )
                    b_pan["end_lon"] = round(blo1, 5)
                    b_pan["end_lat"] = round(bla1, 5)
                    b_pan["end_range_m"] = brg1
                    b_pan["end_heading_deg"] = 0.0 if is_nad_pan else bhd1
                    b_pan["end_pitch_deg"] = p_pitch if is_nad_pan else bpt1
                    beats.append(b_pan)
            else:
                blo0, bla0, brg0, bhd0, bpt0 = _payoff_pose(0.45)
                blo1, bla1, brg1, bhd1, bpt1 = _payoff_pose(0.95)
                is_nad_pan = bool(req_payoff_nadir and (phase_b_end - phase_a_end) <= 2.25)
                b_pan = _beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PAYOFF_PANORAMA", start_s=phase_a_end, end_s=phase_b_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig="nadir_evidence" if is_nad_pan else pan_rig,
                    shot_scale="wide", subject="full_corridor_and_destination", target_mode="geo",
                    lon=blo0, lat=bla0, range_m=brg0,
                    heading_deg=0.0 if is_nad_pan else bhd0, pitch_deg=-75.0 if is_nad_pan else bpt0,
                    heading_mode="north_up_evidence" if is_nad_pan else "oblique_azimuth_offset",
                    motion="evidence_lock_drift" if is_nad_pan else "decelerating_track",
                    transition_in="altitude_morph" if is_nad_pan else ("continuous" if cam_focus else "heading_match_cut"),
                    internal_beat="conclusion_corridor_reveal",
                    narrative_reason_code="prove" if is_nad_pan else "conclude",
                    narrative_reason="top-down corridor verification before oblique finale" if is_nad_pan else "reveal full geographic consequence and destination",
                    foreground_parallax=False, depth_layer_count=2, hide_macro_badges=False,
                    is_evidence_hold=is_nad_pan,
                )
                b_pan["end_lon"] = round(blo1, 5)
                b_pan["end_lat"] = round(bla1, 5)
                b_pan["end_range_m"] = brg1
                b_pan["end_heading_deg"] = 0.0 if is_nad_pan else bhd1
                b_pan["end_pitch_deg"] = -75.0 if is_nad_pan else bpt1
                beats.append(b_pan)
            slo0, sla0, srg0, shd0, spt0 = _payoff_pose(0.94)
            slo1, sla1, srg1, shd1, spt1 = _payoff_pose(1.0)
            prev_po_nad = bool(beats and beats[-1]["rig"] == "nadir_evidence")
            settle_pt0 = max(-54.0, min(-40.0, spt0)) if prev_po_nad else spt0
            settle_pt1 = max(-52.0, min(-38.0, spt1)) if prev_po_nad else spt1
            b_po_s = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_PAYOFF_SETTLE", start_s=phase_b_end, end_s=s1,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="settle", rig="locked_oblique", shot_scale="wide",
                subject="full_corridor_and_destination", target_mode="geo",
                lon=slo0, lat=sla0, range_m=srg0,
                heading_deg=shd0, pitch_deg=settle_pt0,
                heading_mode="settle_hold_angle", motion="decelerated_settle",
                transition_in="heading_match_cut" if prev_po_nad else "continuous",
                settle_seconds=round(s1 - phase_b_end, 3),
                narrative_reason_code="conclude", narrative_reason="hold clean panoramic payoff for comprehension",
                depth_layer_count=2, hide_macro_badges=False,
            )
            b_po_s["end_lon"] = round(slo1, 5)
            b_po_s["end_lat"] = round(sla1, 5)
            b_po_s["end_range_m"] = srg1
            b_po_s["end_heading_deg"] = shd1
            b_po_s["end_pitch_deg"] = settle_pt1
            beats.append(b_po_s)
            role_label = "payoff_synthesis"

        elif (not prefer_scheduled_hero) and cam_focus is not None and not diag_kind:
            # --- EXPLICIT EDITORIAL / SOVEREIGNTY GEO FOCUS SHOT (continuous sweep/orbit progression, ZERO intra-shot backward snap) ---
            cf_lon0 = float(cam_focus.get("lon", s_lon))
            cf_lat0 = float(cam_focus.get("lat", s_lat))
            cf_lon1 = float(cam_focus.get("end_lon", cf_lon0))
            cf_lat1 = float(cam_focus.get("end_lat", cf_lat0))
            cf_rng0 = float(cam_focus.get("range_m", 2_350_000.0))
            cf_rng1 = float(cam_focus.get("end_range_m") or round(cf_rng0 * 0.88, 1))
            cf_hdg0 = float(cam_focus.get("heading_deg", 0.0))
            cf_hdg1 = float(cam_focus.get("end_heading_deg") if cam_focus.get("end_heading_deg") is not None else _wrap_deg(cf_hdg0 + (16.0 if geo_shot_ordinal % 2 == 0 else -16.0)))
            if abs(_signed_angle_diff(cf_hdg0, cf_hdg1)) < 14.0:
                cf_hdg1 = _wrap_deg(cf_hdg0 + (16.0 if geo_shot_ordinal % 2 == 0 else -16.0))
            default_pitch_a = (-34.0, -48.0, -28.0)[geo_shot_ordinal % 3]
            cf_pitch0 = _clamp_pitch(float(cam_focus["pitch_deg"])) if cam_focus.get("pitch_deg") is not None else default_pitch_a
            if cam_focus.get("end_pitch_deg") is not None:
                cf_pitch1 = _clamp_pitch(float(cam_focus["end_pitch_deg"]))
            else:
                cf_pitch1 = _clamp_pitch(cf_pitch0 - 14.0 if cf_pitch0 > -46.0 else cf_pitch0 + 16.0)
            if abs(cf_pitch1 - cf_pitch0) < 10.0:
                cf_pitch1 = _clamp_pitch(cf_pitch0 - 11.0 if cf_pitch0 > -46.0 else cf_pitch0 + 11.0)
            cf_hide = bool(cam_focus.get("hide_macro_badges", False)) or shot_has_photo
            cf_nadir = bool(cam_focus.get("allow_nadir", False))
            cf_style = str(cam_focus.get("style") or "")
            valid_styles = {"terrain_skimming", "route_flythrough", "low_oblique_reveal", "orbit_reveal", "macro_to_micro", "nadir_evidence"}
            if cf_style not in valid_styles:
                cf_style = ("low_oblique_reveal", "route_flythrough", "orbit_reveal")[geo_shot_ordinal % 3]
            geo_shot_ordinal += 1

            cf_dlon = ((cf_lon1 - cf_lon0 + 540.0) % 360.0) - 180.0
            cf_dhdg = _signed_angle_diff(cf_hdg0, cf_hdg1)

            def _cf_pose(frac: float) -> Tuple[float, float, float, float, float]:
                f = max(0.0, min(1.0, float(frac)))
                lo = ((cf_lon0 + cf_dlon * f + 180.0) % 360.0) - 180.0
                la = cf_lat0 + (cf_lat1 - cf_lat0) * f
                rg = round(math.exp(math.log(max(1.0, cf_rng0)) * (1.0 - f) + math.log(max(1.0, cf_rng1)) * f), 1)
                hd = _wrap_deg(cf_hdg0 + cf_dhdg * f)
                pt = _clamp_pitch(cf_pitch0 + (cf_pitch1 - cf_pitch0) * f)
                return lo, la, rg, hd, pt

            t_a_end = round(s0 + min(2.05, dur * 0.34), 4)
            t_b_end = round(max(t_a_end + 0.72, s1 - 0.68), 4)
            alo0, ala0, arg0, ahd0, apt0 = _cf_pose(0.0)
            alo1, ala1, arg1, ahd1, apt1 = _cf_pose(0.36)
            b_fa = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_FOCUS_A", start_s=s0, end_s=t_a_end,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="setup", rig=cf_style if cf_style != "nadir_evidence" else "low_oblique_reveal", shot_scale="medium",
                subject="sovereignty_and_region", target_mode="geo",
                lon=alo0, lat=ala0, range_m=arg0,
                heading_deg=ahd0, pitch_deg=apt0,
                heading_mode="oblique_azimuth_offset", motion="oblique_glide",
                transition_in="heading_match_cut",
                narrative_reason_code="locate", narrative_reason="establish geographic scale and sovereign archipelago context",
                foreground_parallax=True, depth_layer_count=3, hide_macro_badges=cf_hide,
            )
            b_fa["end_lon"] = round(alo1, 5)
            b_fa["end_lat"] = round(ala1, 5)
            b_fa["end_range_m"] = arg1
            b_fa["end_heading_deg"] = ahd1
            b_fa["end_pitch_deg"] = apt1
            beats.append(b_fa)

            n_sub = max(1, math.ceil((t_b_end - t_a_end) / 2.10))
            b_step = (t_b_end - t_a_end) / n_sub
            b_spans = [
                (
                    round(t_a_end + bi * b_step, 4),
                    t_b_end if bi == n_sub - 1 else round(t_a_end + (bi + 1) * b_step, 4),
                    f"B{idx + 1}_FOCUS_B{bi + 1}",
                )
                for bi in range(n_sub)
            ]
            for bi, (bs0, bs1, bid) in enumerate(b_spans):
                f0 = 0.36 + 0.56 * (bi / n_sub)
                f1 = 0.36 + 0.56 * ((bi + 1) / n_sub)
                blo0, bla0, brg0, bhd0, bpt0 = _cf_pose(f0)
                blo1, bla1, brg1, bhd1, bpt1 = _cf_pose(f1)
                use_nad = (cf_nadir or cf_style == "nadir_evidence" or (not has_nadir_so_far and idx >= max(1, len(shots) - 2))) and bi == 0 and (bs1 - bs0) <= 2.05
                alt_pair = ("low_oblique_reveal", "orbit_reveal") if cf_style == "orbit_reveal" else ("orbit_reveal", "low_oblique_reveal")
                rig_b_cf = "nadir_evidence" if use_nad else alt_pair[bi % 2]
                b_fb = _beat_entry(
                    shot_id=sid, beat_id=bid, start_s=bs0, end_s=bs1,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b_cf,
                    shot_scale="wide" if bi % 2 == 0 else "medium_close", subject="sovereignty_and_region", target_mode="geo",
                    lon=blo0, lat=bla0, range_m=brg0,
                    heading_deg=0.0 if use_nad else bhd0,
                    pitch_deg=-67.0 if use_nad else bpt0,
                    heading_mode="north_up_evidence" if use_nad else "oblique_azimuth_offset",
                    orbit_delta_deg=0.0,
                    motion="decelerating_track", transition_in="altitude_morph" if use_nad else ("heading_match_cut" if (bi > 0 and beats and beats[-1]["rig"] == "nadir_evidence") else "continuous"),
                    narrative_reason_code="prove", narrative_reason="present clear regional evidence frame",
                    foreground_parallax=(bi % 2 == 1), depth_layer_count=2 if use_nad else 3, hide_macro_badges=cf_hide,
                )
                b_fb["end_lon"] = round(blo1, 5)
                b_fb["end_lat"] = round(bla1, 5)
                b_fb["end_range_m"] = brg1
                b_fb["end_heading_deg"] = 0.0 if use_nad else bhd1
                b_fb["end_pitch_deg"] = -66.0 if use_nad else bpt1
                beats.append(b_fb)

            slo0, sla0, srg0, shd0, spt0 = _cf_pose(0.92)
            slo1, sla1, srg1, shd1, spt1 = _cf_pose(1.0)
            b_fs = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_FOCUS_SETTLE", start_s=t_b_end, end_s=s1,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="settle", rig="locked_oblique", shot_scale="wide",
                subject="sovereignty_and_region", target_mode="geo",
                lon=slo0, lat=sla0, range_m=srg0,
                heading_deg=shd0, pitch_deg=spt0,
                heading_mode="settle_hold_angle", motion="decelerated_settle",
                transition_in="heading_match_cut" if beats[-1]["rig"] == "nadir_evidence" else "continuous",
                settle_seconds=round(s1 - t_b_end, 3),
                narrative_reason_code="conclude", narrative_reason="hold dignified geographic overview for narration",
                foreground_parallax=False, depth_layer_count=2, hide_macro_badges=cf_hide,
            )
            b_fs["end_lon"] = round(slo1, 5)
            b_fs["end_lat"] = round(sla1, 5)
            b_fs["end_range_m"] = srg1
            b_fs["end_heading_deg"] = shd1
            b_fs["end_pitch_deg"] = spt1
            beats.append(b_fs)
            role_label = "prove_sovereignty"

        elif is_multi_scheduled and shot_hero is not None and not diag_kind:
            # --- MULTI-VEHICLE SCHEDULED HERO SHOT (8 orthogonal continuous orbital trajectories across Tier-1 close & Tier-2 high aerial, ZERO snap-backs) ---
            t_a_end = round(s0 + min(2.15, dur * 0.42), 4)
            t_b_end = round(max(t_a_end + 0.72, s1 - 0.65), 4)
            is_macro_3d = shot_dom in ("aviation", "space", "rocket")
            hp = (sh.get("editorial") or {}).get("hero_profile") if isinstance(sh.get("editorial"), dict) else None
            prof_idx = hero_shot_ordinal % 8
            hero_shot_ordinal += 1
            if is_macro_3d:
                macro_close = 960_000.0 if shot_dom in ("space", "rocket") else 980_000.0
                macro_mc = 1_160_000.0
                macro_med = 1_560_000.0
            else:
                macro_close = _hero_close_range(shot_dom, shot_base_len_m, "close")
                macro_mc = _hero_close_range(shot_dom, shot_base_len_m, "medium_close")
                macro_med = _hero_close_range(shot_dom, shot_base_len_m, "medium")

            if prof_idx == 0:
                rig_a, scale_a, hm_a, frac_a = ("leading_three_quarter", "close", "entity_leading_three_quarter", (0.17, 0.29) if is_macro_3d else (0.16, 0.28))
                rig_b, scale_b, hm_b, frac_b = ("side_tracking", "medium_close", "entity_beam_side", (0.14, 0.23) if is_macro_3d else (0.14, 0.25))
                az_pts = (156.0, 134.0, 112.0, 102.0)
                pit_pts = (-21.0, -27.0, -32.0, -34.0) if is_macro_3d else (-18.0, -24.0, -29.0, -32.0)
                rng_pts = (macro_close, macro_mc, round(macro_mc * 1.08, 1), round(macro_mc * 1.12, 1))
                pref_tr = "dive_through_cloud" if is_macro_3d else ("foreground_object_wipe" if shot_dom in ("car", "motorbike", "sports_car", "suv_offroad", "heavy_truck", "wildlife_alligator", "char_explorer", "char_worker") else "entity_pass_wipe")
            elif prof_idx == 1:
                rig_a, scale_a, hm_a, frac_a = ("rear_chase", "medium_close", "entity_rear_chase", (0.15, 0.24) if is_macro_3d else (0.15, 0.26))
                rig_b, scale_b, hm_b, frac_b = ("orbit_reveal", "medium", "entity_beam_side", (0.11, 0.19) if is_macro_3d else (0.13, 0.23))
                az_pts = (-14.0, -34.0, -54.0, -64.0)
                pit_pts = (-22.0, -29.0, -35.0, -37.0) if is_macro_3d else (-20.0, -27.0, -34.0, -36.0)
                rng_pts = (macro_mc, round(macro_med * 0.92, 1), macro_med, round(macro_med * 1.04, 1))
                pref_tr = "terrain_ridge_wipe" if is_macro_3d else "entity_pass_wipe"
            elif prof_idx == 2:
                rig_a, scale_a, hm_a, frac_a = ("foreground_parallax_pass", "close", "entity_beam_side", (0.17, 0.29) if is_macro_3d else (0.16, 0.28))
                rig_b = "orbital_follow" if shot_dom in ("space", "rocket") else "low_oblique_reveal"
                scale_b, hm_b, frac_b = ("medium", "entity_leading_three_quarter", (0.11, 0.19) if is_macro_3d else (0.13, 0.23))
                az_pts = (-98.0, -124.0, -148.0, -158.0)
                pit_pts = (-20.0, -26.0, -33.0, -35.0) if is_macro_3d else (-17.0, -23.0, -30.0, -33.0)
                rng_pts = (macro_close, round(macro_mc * 1.06, 1), round(macro_mc * 1.26, 1), round(macro_med * 0.96, 1))
                pref_tr = "cloud_occlusion_wipe" if is_macro_3d else "entity_pass_wipe"
            elif prof_idx == 3:
                rig_a, scale_a, hm_a, frac_a = ("orbital_follow" if is_macro_3d else "low_oblique_reveal", "medium", "entity_rear_chase", (0.11, 0.19) if is_macro_3d else (0.13, 0.24))
                rig_b, scale_b, hm_b, frac_b = ("rear_chase", "close", "entity_rear_chase", (0.17, 0.28) if is_macro_3d else (0.16, 0.28))
                az_pts = (70.0, 48.0, 28.0, 18.0)
                pit_pts = (-38.0, -31.0, -24.0, -22.0) if is_macro_3d else (-37.0, -29.0, -21.0, -19.0)
                rng_pts = (macro_med, macro_mc, round(macro_close * 1.04, 1), macro_close)
                pref_tr = "light_shadow_sweep"
            elif prof_idx == 4:
                rig_a, scale_a, hm_a, frac_a = ("nadir_evidence", "wide", "entity_beam_side", (0.10, 0.18))
                rig_b, scale_b, hm_b, frac_b = ("orbit_reveal", "medium", "entity_leading_three_quarter", (0.12, 0.22))
                az_pts = (-166.0, -138.0, -112.0, -104.0)
                pit_pts = (-68.0, -66.0, -52.0, -47.0)
                rng_pts = (round(macro_med * 1.90, 1), round(macro_med * 1.75, 1), round(macro_med * 1.58, 1), round(macro_med * 1.55, 1))
                pref_tr = "terrain_ridge_wipe" if is_macro_3d else "entity_pass_wipe"
            elif prof_idx == 5:
                rig_a, scale_a, hm_a, frac_a = ("orbit_reveal", "medium", "entity_rear_chase", (0.12, 0.22))
                rig_b, scale_b, hm_b, frac_b = ("nadir_evidence", "wide", "entity_beam_side", (0.10, 0.18))
                az_pts = (-16.0, -38.0, -58.0, -68.0)
                pit_pts = (-47.0, -54.0, -67.0, -65.0)
                rng_pts = (round(macro_med * 1.55, 1), round(macro_med * 1.72, 1), round(macro_med * 1.90, 1), round(macro_med * 1.94, 1))
                pref_tr = "light_shadow_sweep"
            elif prof_idx == 6:
                rig_a, scale_a, hm_a, frac_a = ("low_oblique_reveal", "medium", "entity_rear_chase", (0.12, 0.22))
                rig_b, scale_b, hm_b, frac_b = ("side_tracking", "wide", "entity_beam_side", (0.11, 0.19))
                az_pts = (72.0, 50.0, 30.0, 22.0)
                pit_pts = (-47.0, -53.0, -60.0, -62.0)
                rng_pts = (round(macro_med * 1.56, 1), round(macro_med * 1.74, 1), round(macro_med * 1.90, 1), round(macro_med * 1.95, 1))
                pref_tr = "entity_pass_wipe"
            else:
                rig_a, scale_a, hm_a, frac_a = ("foreground_parallax_pass", "wide", "entity_beam_side", (0.11, 0.20))
                rig_b, scale_b, hm_b, frac_b = ("low_oblique_reveal", "medium", "entity_leading_three_quarter", (0.13, 0.23))
                az_pts = (158.0, 136.0, 114.0, 106.0)
                pit_pts = (-62.0, -55.0, -49.0, -47.0)
                rng_pts = (round(macro_med * 1.95, 1), round(macro_med * 1.76, 1), round(macro_med * 1.58, 1), round(macro_med * 1.55, 1))
                pref_tr = "cloud_occlusion_wipe" if is_macro_3d else "foreground_object_wipe"

            if not has_nadir_so_far and idx >= max(1, len(shots) - 2) and pit_pts[0] > -65.0 and pit_pts[1] > -65.0:
                rig_a = "nadir_evidence"
                scale_a = "wide"
                pit_pts = (-68.0, -66.0, min(-48.0, pit_pts[2]), min(-44.0, pit_pts[3]))
                rng_pts = (round(macro_med * 1.85, 1), round(macro_med * 1.65, 1), rng_pts[2], rng_pts[3])

            az0_v, az1_v, az2_v, az3_v = az_pts
            p0_v, p1_v, p2_v, p3_v = pit_pts
            r0_v, r1_v, r2_v, r3_v = rng_pts
            if isinstance(hp, dict):
                rig_a = str(hp.get("rig_a") or rig_a)
                rig_b = str(hp.get("rig_b") or rig_b)
                scale_a = str(hp.get("scale_a") or scale_a)
                scale_b = str(hp.get("scale_b") or scale_b)
                if hp.get("az_a") is not None: az0_v = float(hp["az_a"])
                if hp.get("az_b") is not None: az1_v = float(hp["az_b"])
                if hp.get("az_c") is not None: az2_v = float(hp["az_c"]); az3_v = float(hp["az_c"])
                if hp.get("pitch_a") is not None: p0_v = float(hp["pitch_a"])
                if hp.get("pitch_b") is not None: p1_v = float(hp["pitch_b"])
                if hp.get("pitch_c") is not None: p2_v = float(hp["pitch_c"]); p3_v = float(hp["pitch_c"])

            b_hero_a = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_{shot_dom.upper()}_A", start_s=s0, end_s=t_a_end,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="setup", rig=rig_a, shot_scale=scale_a,
                subject="hero_entity", target_mode="hero_entity",
                lon=s_lon, lat=s_lat, range_m=r0_v,
                heading_deg=_wrap_deg(s_brg + az0_v), pitch_deg=p0_v,
                heading_mode=hm_a, azimuth_offset_deg=az0_v, orbit_delta_deg=0.0, motion="oncoming_lead_track",
                transition_in=_pick_complex_transition(pref_tr, "map_to_model_match_cut", s0),
                narrative_reason_code="scale_speed", narrative_reason=f"showcase active {shot_dom} 3D model and motion",
                foreground_parallax=True, depth_layer_count=3,
                enforce_hero_target_frac=True, hero_screen_target_frac=frac_a,
                hide_macro_badges=True,
            )
            b_hero_a["end_range_m"] = r1_v
            b_hero_a["end_heading_deg"] = _wrap_deg(s_brg + az1_v)
            b_hero_a["end_pitch_deg"] = p1_v
            b_hero_a["end_azimuth_offset_deg"] = az1_v
            beats.append(b_hero_a)

            n_sub_v = max(1, math.ceil((t_b_end - t_a_end) / 2.10))
            v_step = (t_b_end - t_a_end) / n_sub_v
            b_spans = [
                (
                    round(t_a_end + bi * v_step, 4),
                    t_b_end if bi == n_sub_v - 1 else round(t_a_end + (bi + 1) * v_step, 4),
                    f"B{idx + 1}_{shot_dom.upper()}_B{bi + 1}",
                )
                for bi in range(n_sub_v)
            ]
            d_az_12 = _signed_angle_diff(az1_v, az2_v)
            for bi, (bs0, bs1, bid) in enumerate(b_spans):
                f0 = bi / n_sub_v
                f1 = (bi + 1) / n_sub_v
                az_s = round(((az1_v + d_az_12 * f0 + 180.0) % 360.0) - 180.0, 2)
                az_e = round(((az1_v + d_az_12 * f1 + 180.0) % 360.0) - 180.0, 2)
                p_s = round(p1_v + (p2_v - p1_v) * f0, 2)
                p_e = round(p1_v + (p2_v - p1_v) * f1, 2)
                r_s = round(math.exp(math.log(max(1.0, r1_v)) * (1.0 - f0) + math.log(max(1.0, r2_v)) * f0), 1)
                r_e = round(math.exp(math.log(max(1.0, r1_v)) * (1.0 - f1) + math.log(max(1.0, r2_v)) * f1), 1)
                r_b = rig_b if bi == 0 else ("orbit_reveal" if rig_b != "orbit_reveal" else "low_oblique_reveal")
                sc_b = scale_b if bi == 0 else ("medium" if scale_b == "medium_close" else "medium_close")
                b_hb = _beat_entry(
                    shot_id=sid, beat_id=bid, start_s=bs0, end_s=bs1,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=r_b, shot_scale=sc_b,
                    subject="hero_and_route", target_mode="hero_entity",
                    lon=s_lon, lat=s_lat, range_m=r_s,
                    heading_deg=_wrap_deg(s_brg + az_s),
                    pitch_deg=p_s,
                    heading_mode=hm_b, azimuth_offset_deg=az_s,
                    orbit_delta_deg=0.0,
                    motion="parallel_track" if r_b == "side_tracking" else "wake_contrail_chase",
                    transition_in="continuous",
                    narrative_reason_code="prove", narrative_reason=f"vary angle and perspective smoothly along {shot_dom} path",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=True, hero_screen_target_frac=frac_b,
                    hide_macro_badges=True,
                )
                b_hb["end_range_m"] = r_e
                b_hb["end_heading_deg"] = _wrap_deg(s_brg + az_e)
                b_hb["end_pitch_deg"] = p_e
                b_hb["end_azimuth_offset_deg"] = az_e
                beats.append(b_hb)

            b_hs = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_{shot_dom.upper()}_SETTLE", start_s=t_b_end, end_s=s1,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="settle", rig="locked_oblique", shot_scale=scale_b,
                subject="hero_and_route", target_mode="hero_entity",
                lon=s_lon, lat=s_lat, range_m=r2_v,
                heading_deg=_wrap_deg(s_brg + az2_v), pitch_deg=p2_v,
                heading_mode="settle_hold_angle", azimuth_offset_deg=az2_v, orbit_delta_deg=0.0,
                motion="decelerated_settle", transition_in="continuous",
                settle_seconds=round(s1 - t_b_end, 3),
                narrative_reason_code="conclude", narrative_reason=f"smoothly settle {shot_dom} before cut",
                foreground_parallax=False, depth_layer_count=2, enforce_hero_target_frac=False,
                hide_macro_badges=True,
            )
            b_hs["end_range_m"] = r3_v
            b_hs["end_heading_deg"] = _wrap_deg(s_brg + az3_v)
            b_hs["end_pitch_deg"] = p3_v
            b_hs["end_azimuth_offset_deg"] = az3_v
            beats.append(b_hs)
            role_label = "vehicle_scale_showcase"

        elif diag_kind:
            # --- BODY SHOT WITH DIAGRAM / SCIENTIFIC EVIDENCE ---
            if diag_kind == "tectonic_divergence":
                rig_a, pitch_a, scale_a = "route_flythrough", -30.0, "medium"
                rig_b, pitch_b, scale_b = "orbit_reveal", -42.0, "wide"
                tr_a = _pick_complex_transition("terrain_ridge_wipe", "heading_match_cut", s0)
            elif diag_kind in ("equal_area_comparison", "area_comparison", "ocean_depth_profile"):
                rig_a, pitch_a, scale_a = "nadir_evidence", -72.0, "medium"
                rig_b, pitch_b, scale_b = "orbit_reveal", -31.0, "wide"
                tr_a = "altitude_morph"
            elif diag_kind == "scientific_flow_field":
                rig_a, pitch_a, scale_a = "nadir_evidence", -70.0, "medium"
                rig_b, pitch_b, scale_b = "low_oblique_reveal", -25.0, "medium_close"
                tr_a = "heading_match_cut"
            else:
                rig_a, pitch_a, scale_a = "side_tracking", -24.0, "medium_close"
                rig_b, pitch_b, scale_b = "orbit_reveal", -38.0, "medium"
                tr_a = _pick_complex_transition("light_shadow_sweep", "heading_match_cut", s0)

            mid_cut_s = round(s0 + dur * (0.34 if rig_a == "nadir_evidence" else 0.46), 4)
            if mid_cut_s > s0 + 2.15:
                mid_cut_s = round(s0 + 2.15, 4)
            card_end_s = round(min(settle_s, s0 + dur * 0.80), 4)
            if card_end_s <= mid_cut_s + 0.65:
                card_end_s = round(min(s1 - 0.56, mid_cut_s + 0.72), 4)

            diag_lon = float(cam_focus["lon"]) if (cam_focus and cam_focus.get("lon") is not None) else (c1_lon if archetype == "polar_cartography" else anchor_lon)
            diag_lat = float(cam_focus["lat"]) if (cam_focus and cam_focus.get("lat") is not None) else (c1_lat if archetype == "polar_cartography" else anchor_lat)
            diag_rng = float(cam_focus["range_m"]) if (cam_focus and cam_focus.get("range_m")) else (_hero_close_range(domain, base_len_m, "medium_close") if domain == "aviation" else _regional_range(domain, total_len_m, 0.42))
            diag_hide_badges = (bool(cam_focus.get("hide_macro_badges", False)) if cam_focus else True) or shot_has_photo
            use_hero_a = rig_a in ("side_tracking", "low_oblique_reveal") and domain != "space" and shot_hero is not None
            beats.append(_beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_PHASE_A_EVIDENCE", start_s=s0, end_s=mid_cut_s,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="setup", rig=rig_a, shot_scale=scale_a,
                subject="corridor_geometry" if not use_hero_a else "hero_entity",
                target_mode="hero_entity" if use_hero_a else "geo",
                lon=diag_lon, lat=diag_lat,
                range_m=_hero_close_range(domain, base_len_m, scale_a) if use_hero_a else (float(cam_focus["range_m"]) if (cam_focus and cam_focus.get("range_m")) else _regional_range(domain, total_len_m, 0.34)),
                heading_deg=(float(cam_focus.get("heading_deg", 0.0)) if cam_focus else 0.0) if rig_a == "nadir_evidence" else (corridor_brg - 22.0),
                pitch_deg=pitch_a,
                heading_mode="north_up_evidence" if rig_a == "nadir_evidence" else "route_tangent_aligned",
                motion="corridor_flythrough" if rig_a != "nadir_evidence" else "evidence_lock_drift",
                transition_in=tr_a,
                narrative_reason_code="prove" if rig_a == "nadir_evidence" else "locate",
                narrative_reason="establish spatial geometry before comparison",
                foreground_parallax=(rig_a != "nadir_evidence"), depth_layer_count=2,
                enforce_hero_target_frac=use_hero_a,
                hide_macro_badges=diag_hide_badges if (rig_a == "nadir_evidence" and cam_focus) else (rig_a != "nadir_evidence"),
            ))
            diag_target = "hero_entity" if (domain == "aviation" and shot_hero is not None) else "geo"
            tr_diag_in = "altitude_morph" if rig_a == "nadir_evidence" else "heading_match_cut"
            if (card_end_s - mid_cut_s) > 2.35:
                t_diag_mid = round((mid_cut_s + card_end_s) * 0.5, 4)
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B_DIAGRAM", start_s=mid_cut_s, end_s=t_diag_mid,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b, shot_scale=scale_b,
                    subject="hero_and_infographic" if domain == "aviation" else "terrain_and_infographic",
                    target_mode=diag_target, lon=diag_lon, lat=diag_lat, range_m=diag_rng,
                    heading_deg=(float(cam_focus.get("heading_deg", 0.0)) + 16.0) if cam_focus else _wrap_deg(corridor_brg + 112.0), pitch_deg=pitch_b,
                    heading_mode="bounded_orbit_arc", azimuth_offset_deg=112.0,
                    orbit_delta_deg=7.5, motion="decelerating_track",
                    transition_in=tr_diag_in, internal_beat=diag_kind,
                    narrative_reason_code="prove", narrative_reason="present visual mechanism while scene retains live motion",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=(domain == "aviation"),
                    hero_screen_target_frac=(0.15, 0.27),
                    hide_macro_badges=diag_hide_badges, is_evidence_hold=True,
                ))
                rig_b2 = "low_oblique_reveal" if rig_b != "low_oblique_reveal" else "orbit_reveal"
                scale_b2 = "medium" if scale_b == "wide" else "wide"
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B2_DIAGRAM", start_s=t_diag_mid, end_s=card_end_s,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b2, shot_scale=scale_b2,
                    subject="hero_and_infographic" if domain == "aviation" else "terrain_and_infographic",
                    target_mode=diag_target, lon=diag_lon, lat=diag_lat, range_m=round(diag_rng * 0.90, 1),
                    heading_deg=(float(cam_focus.get("heading_deg", 0.0)) + 26.0) if cam_focus else _wrap_deg(corridor_brg + 132.0), pitch_deg=_clamp_pitch(pitch_b - 7.0),
                    heading_mode="route_tangent_offset", azimuth_offset_deg=132.0,
                    motion="decelerating_track", transition_in="heading_match_cut", internal_beat=diag_kind,
                    narrative_reason_code="prove", narrative_reason="shift perspective while completing evidence read",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=(domain == "aviation"),
                    hero_screen_target_frac=(0.15, 0.27),
                    hide_macro_badges=diag_hide_badges, is_evidence_hold=True,
                ))
            else:
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B_DIAGRAM", start_s=mid_cut_s, end_s=card_end_s,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b, shot_scale=scale_b,
                    subject="hero_and_infographic" if domain == "aviation" else "terrain_and_infographic",
                    target_mode=diag_target, lon=diag_lon, lat=diag_lat, range_m=diag_rng,
                    heading_deg=(float(cam_focus.get("heading_deg", 0.0)) + 16.0) if cam_focus else _wrap_deg(corridor_brg + 112.0), pitch_deg=pitch_b,
                    heading_mode="bounded_orbit_arc", azimuth_offset_deg=112.0,
                    orbit_delta_deg=7.5, motion="decelerating_track",
                    transition_in=tr_diag_in, internal_beat=diag_kind,
                    narrative_reason_code="prove", narrative_reason="present visual mechanism while scene retains live motion",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=(domain == "aviation"),
                    hero_screen_target_frac=(0.15, 0.27),
                    hide_macro_badges=diag_hide_badges, is_evidence_hold=True,
                ))
            # Phase C settle or entity wipe out when transitioning to final payoff
            wipe_out = (domain == "aviation" and shot_hero is not None) and (s1 - card_end_s >= 0.95) and ((s1 - last_complex_t) >= COMPLEX_TRANSITION_COOLDOWN_S)
            if wipe_out:
                t_settle_end = round(s1 - 0.44, 4)
                last_complex_t = t_settle_end
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_C_SETTLE", start_s=card_end_s, end_s=t_settle_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="settle", rig="locked_oblique", shot_scale="medium_close",
                    subject="hero_entity", target_mode="hero_entity",
                    lon=anchor_lon, lat=anchor_lat,
                    range_m=_hero_close_range(domain, base_len_m, "medium_close"),
                    heading_deg=corridor_brg + 84.0, pitch_deg=-22.0,
                    heading_mode="settle_hold_angle", azimuth_offset_deg=84.0,
                    motion="decelerated_settle", transition_in="infographic_to_terrain_morph",
                    settle_seconds=round(t_settle_end - card_end_s, 3),
                    narrative_reason_code="conclude", narrative_reason="exit card cleanly onto banking terrain view",
                    foreground_parallax=True, depth_layer_count=3, enforce_hero_target_frac=True,
                    hide_macro_badges=True,
                ))
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PASS_WIPE_OUT", start_s=t_settle_end, end_s=s1,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="settle", rig="entity_pass_wipe", shot_scale="close",
                    subject="hero_entity", target_mode="hero_wipe",
                    lon=anchor_lon, lat=anchor_lat,
                    range_m=_hero_close_range(domain, base_len_m, "close") * 0.85,
                    heading_deg=corridor_brg + 92.0, pitch_deg=-17.0,
                    heading_mode="entity_lateral_wipe", azimuth_offset_deg=92.0,
                    motion="foreground_wipe_pass", transition_in="entity_pass_wipe",
                    settle_seconds=round(s1 - card_end_s, 3),
                    narrative_reason_code="scale_speed", narrative_reason="hero pass wipe bridging diagram to payoff",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=True, hero_screen_target_frac=(0.24, 0.34),
                    hide_macro_badges=True,
                ))
            else:
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_C_SETTLE", start_s=card_end_s, end_s=s1,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="settle", rig="locked_oblique", shot_scale="medium",
                    subject="terrain_feature", target_mode="geo",
                    lon=diag_lon, lat=diag_lat,
                    range_m=diag_rng if cam_focus else _regional_range(domain, total_len_m, 0.38),
                    heading_deg=(float(cam_focus.get("heading_deg", 0.0)) + 20.0) if cam_focus else (corridor_brg + 82.0), pitch_deg=-34.0,
                    heading_mode="settle_hold_angle",
                    motion="decelerated_settle", transition_in="heading_match_cut",
                    settle_seconds=round(s1 - card_end_s, 3),
                    narrative_reason_code="conclude", narrative_reason="morph card back to real terrain and settle",
                    foreground_parallax=False, depth_layer_count=2, hide_macro_badges=diag_hide_badges,
                ))
            role_label = "prove_mechanism"

        elif map_only_mode or shot_hero is None:
            beats, role_label = _compile_map_only_body_beats(
                sid=sid,
                idx=idx,
                s0=s0,
                s1=s1,
                dur=dur,
                total_s=total_s,
                accent_s=accent_s,
                settle_s=settle_s,
                cam_focus=cam_focus,
                c0_lon=c0_lon,
                c0_lat=c0_lat,
                corridor_brg=corridor_brg,
                domain=domain,
                total_len_m=total_len_m,
                has_nadir_so_far=has_nadir_so_far,
                geo_shot_ordinal=geo_shot_ordinal,
                pick_transition_fn=_pick_complex_transition,
            )
            geo_shot_ordinal += 1

        else:
            # --- BODY SHOT HERO & CORRIDOR CHOREOGRAPHY (>3.8s -> strict Phase A / B / C, <=2.35s per beat) ---
            target_a = "hero_entity"
            lon_a, lat_a = anchor_lon, anchor_lat
            end_lon_a, end_lat_a = anchor_lon, anchor_lat
            enf_a = True
            if archetype == "orbital_tectonic":
                rig_a, scale_a, az_a, pitch_a, mode_a = "terrain_skimming", "medium_close", -28.0, -20.0, "route_tangent_offset"
                target_a = "geo"
                enf_a = False
                lon_a, lat_a = anchor_lon, anchor_lat
                end_lon_a, end_lat_a = _corridor_end_near(lon_a, lat_a, corridor_brg, 60.0)
                rig_b, scale_b, az_b, pitch_b, mode_b = "nadir_evidence", "wide", 0.0, -72.0, "north_up_evidence"
                tr_a = _pick_complex_transition("dive_through_cloud", "altitude_morph", s0)
                target_b = "geo"
            elif archetype == "polar_cartography":
                rig_a, scale_a, az_a, pitch_a, mode_a = "terrain_skimming", "medium_close", -32.0, -24.0, "route_tangent_offset"
                target_a = "geo"
                enf_a = False
                lon_a, lat_a = c0_lon, _coastal_relief_lat(c0_lat)
                end_lon_a, end_lat_a = _corridor_end_near(lon_a, lat_a, 115.0, 110.0)
                rig_b, scale_b, az_b, pitch_b, mode_b = "side_tracking", "medium_close", -58.0, -35.0, "entity_beam_side"
                tr_a = _pick_complex_transition("cloud_occlusion_wipe", "altitude_morph", s0)
                target_b = "hero_entity"
            elif domain == "aviation":
                rig_a, scale_a, az_a, pitch_a, mode_a = "side_tracking", "medium_close", -82.0, -19.0, "entity_beam_side"
                rig_b, scale_b, az_b, pitch_b, mode_b = "rear_chase", "medium", -16.0, -24.0, "entity_rear_chase"
                tr_a = _pick_complex_transition("dive_through_cloud", "contrail_route_match_cut", s0)
                target_b = "hero_entity"
            elif shot_caliper or idx >= 2:
                rig_a, scale_a, az_a, pitch_a, mode_a = "nadir_evidence", "wide", 0.0, -70.0, "north_up_evidence"
                target_a = "geo"
                enf_a = False
                rig_b, scale_b, az_b, pitch_b, mode_b = (
                    ("side_tracking", "medium_close", 58.0, -38.0, "entity_beam_side")
                    if shot_caliper
                    else ("side_tracking", "medium_close", 74.0, -22.0, "entity_beam_side")
                )
                tr_a = "altitude_morph"
                target_b = "hero_entity"
            else:
                rig_a, scale_a, az_a, pitch_a, mode_a = "foreground_parallax_pass", "close", 74.0, -20.0, "entity_beam_side"
                rig_b, scale_b, az_b, pitch_b, mode_b = "rear_chase", "medium", -14.0, -30.0, "entity_rear_chase"
                tr_a = _pick_complex_transition("foreground_object_wipe", "heading_match_cut", s0)
                target_b = "hero_entity"

            t_a_end = min(accent_s, round(s0 + dur * (0.32 if rig_a == "nadir_evidence" else 0.48), 4))
            if t_a_end > s0 + 2.15:
                t_a_end = round(s0 + 2.15, 4)
            t_b_end = min(settle_s, round(s1 - 0.56, 4))
            if t_b_end <= t_a_end + 0.65:
                t_a_end = round(s0 + min(2.10, dur * (0.30 if rig_a == "nadir_evidence" else 0.48)), 4)
                t_b_end = round(s1 - 0.60, 4)
            # Limit nadir_evidence duration to <= 1.35s so top_down ratio never bloats
            if rig_b == "nadir_evidence" and (t_b_end - t_a_end) > 1.35:
                t_b_end = round(t_a_end + 1.35, 4)
            if rig_a == "nadir_evidence" and (t_a_end - s0) > 1.35:
                t_a_end = round(s0 + 1.35, 4)

            rng_a = (
                max(220_000.0, _regional_range(domain, total_len_m, 0.14))
                if (target_a == "geo" and archetype == "polar_cartography")
                else (
                    max(205_000.0, _regional_range(domain, total_len_m, 0.16))
                    if target_a == "geo"
                    else _hero_close_range(domain, base_len_m, scale_a)
                )
            )
            rng_b = (
                _hero_close_range(domain, base_len_m, "medium_close")
                if shot_caliper
                else (
                    max(260_000.0, _regional_range(domain, total_len_m, 0.36))
                    if target_b == "geo"
                    else _hero_close_range(domain, base_len_m, scale_b)
                )
            )
            hdg_a = _wrap_deg(corridor_brg + az_a)
            hdg_b = 0.0 if rig_b == "nadir_evidence" else _wrap_deg(corridor_brg + az_b)
            tr_b = "contrail_route_match_cut" if domain == "aviation" else ("altitude_morph" if rig_b == "nadir_evidence" else "heading_match_cut")

            b_a = _beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_PHASE_A_{rig_a.upper()}", start_s=s0, end_s=t_a_end,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="setup", rig=rig_a, shot_scale=scale_a,
                subject="corridor_terrain" if target_a == "geo" else "hero_entity", target_mode=target_a,
                lon=lon_a, lat=lat_a, range_m=rng_a,
                heading_deg=hdg_a, pitch_deg=pitch_a,
                heading_mode=mode_a, azimuth_offset_deg=az_a,
                motion="low_altitude_skim" if target_a == "geo" else "parallel_track", transition_in=tr_a,
                narrative_reason_code="scale_speed", narrative_reason="establish speed, parallax, and entity scale",
                foreground_parallax=True, depth_layer_count=3,
                enforce_hero_target_frac=enf_a, hero_screen_target_frac=(0.17, 0.31),
                hide_macro_badges=True,
            )
            b_a["end_lon"] = round(end_lon_a, 5)
            b_a["end_lat"] = round(end_lat_a, 5)
            beats.append(b_a)
            if (t_b_end - t_a_end) > 2.35:
                t_b_mid = round((t_a_end + t_b_end) * 0.5, 4)
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B_{rig_b.upper()}", start_s=t_a_end, end_s=t_b_mid,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b, shot_scale=scale_b,
                    subject="corridor_proof" if target_b == "geo" else "hero_contrail_route",
                    target_mode=target_b,
                    lon=c1_lon if (archetype == "polar_cartography" and target_b == "geo") else anchor_lon,
                    lat=c1_lat if (archetype == "polar_cartography" and target_b == "geo") else anchor_lat,
                    range_m=rng_b,
                    heading_deg=hdg_b, pitch_deg=pitch_b,
                    heading_mode=mode_b, azimuth_offset_deg=az_b,
                    orbit_delta_deg=9.0 if rig_b == "turntable_scale_reveal" else 0.0,
                    motion="decelerating_track", transition_in=tr_b,
                    internal_beat="scale_measurement" if shot_caliper else "fact_accent_proof",
                    narrative_reason_code="prove", narrative_reason="switch perspective and prove geographic fact",
                    foreground_parallax=(rig_b != "nadir_evidence"),
                    depth_layer_count=2 if rig_b == "nadir_evidence" else 3,
                    enforce_hero_target_frac=(target_b == "hero_entity"),
                    hero_screen_target_frac=(0.14, 0.26),
                    hide_macro_badges=(target_b != "geo" or domain != "space"),
                ))
                rig_b2 = "low_oblique_reveal" if rig_b in ("side_tracking", "orbital_follow") else "side_tracking"
                scale_b2 = "medium" if scale_b == "medium_close" else "medium_close"
                tgt_b2 = "hero_entity" if domain != "space" else target_b
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B2_{rig_b2.upper()}", start_s=t_b_mid, end_s=t_b_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b2, shot_scale=scale_b2,
                    subject="hero_and_route" if tgt_b2 == "hero_entity" else "corridor_horizon",
                    target_mode=tgt_b2,
                    lon=anchor_lon, lat=anchor_lat,
                    range_m=_hero_close_range(domain, base_len_m, scale_b2) if tgt_b2 == "hero_entity" else max(205_000.0, _regional_range(domain, total_len_m, 0.36)),
                    heading_deg=_wrap_deg(corridor_brg + 48.0), pitch_deg=-26.0,
                    heading_mode="route_tangent_offset", azimuth_offset_deg=48.0,
                    motion="decelerating_track", transition_in="heading_match_cut",
                    internal_beat="fact_accent_proof",
                    narrative_reason_code="prove", narrative_reason="advance shot angle before settle",
                    foreground_parallax=True, depth_layer_count=3,
                    enforce_hero_target_frac=(tgt_b2 == "hero_entity"),
                    hero_screen_target_frac=(0.14, 0.26),
                    hide_macro_badges=True,
                ))
            else:
                beats.append(_beat_entry(
                    shot_id=sid, beat_id=f"B{idx + 1}_PHASE_B_{rig_b.upper()}", start_s=t_a_end, end_s=t_b_end,
                    shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                    phase_role="accent", rig=rig_b, shot_scale=scale_b,
                    subject="corridor_proof" if target_b == "geo" else "hero_contrail_route",
                    target_mode=target_b,
                    lon=c1_lon if (archetype == "polar_cartography" and target_b == "geo") else anchor_lon,
                    lat=c1_lat if (archetype == "polar_cartography" and target_b == "geo") else anchor_lat,
                    range_m=rng_b,
                    heading_deg=hdg_b, pitch_deg=pitch_b,
                    heading_mode=mode_b, azimuth_offset_deg=az_b,
                    orbit_delta_deg=9.0 if rig_b == "turntable_scale_reveal" else 0.0,
                    motion="decelerating_track", transition_in=tr_b,
                    internal_beat="scale_measurement" if shot_caliper else "fact_accent_proof",
                    narrative_reason_code="prove", narrative_reason="switch perspective and prove geographic fact",
                    foreground_parallax=(rig_b != "nadir_evidence"),
                    depth_layer_count=2 if rig_b == "nadir_evidence" else 3,
                    enforce_hero_target_frac=(target_b == "hero_entity"),
                    hero_screen_target_frac=(0.14, 0.26),
                    hide_macro_badges=(target_b != "geo" or domain != "space"),
                ))
            # Phase C Settle Lock (0.55..0.80s oblique eye-rest)
            pitch_c = _clamp_pitch(-26.0 if domain == "aviation" else -31.0)
            hdg_c = _wrap_deg(corridor_brg + 28.0)
            settle_tgt = "hero_entity" if domain == "aviation" else "geo"
            last_beat_ref = beats[-1]
            need_cut_to_settle = (
                last_beat_ref["rig"] == "nadir_evidence"
                or last_beat_ref["target_mode"] != settle_tgt
                or abs(_signed_angle_diff(float(last_beat_ref["heading_deg"]), hdg_c)) > 10.0
            )
            beats.append(_beat_entry(
                shot_id=sid, beat_id=f"B{idx + 1}_PHASE_C_SETTLE", start_s=t_b_end, end_s=s1,
                shot_start_s=s0, shot_dur_s=dur, total_s=total_s,
                phase_role="settle", rig="locked_oblique", shot_scale="medium_close" if target_b == "hero_entity" else "medium",
                subject="hero_and_route" if target_b == "hero_entity" else "corridor_horizon",
                target_mode=settle_tgt,
                lon=anchor_lon, lat=anchor_lat,
                range_m=_hero_close_range(domain, base_len_m, "medium") if domain == "aviation" else max(205_000.0, _regional_range(domain, total_len_m, 0.34)),
                heading_deg=hdg_c, pitch_deg=pitch_c,
                heading_mode="settle_hold_angle", azimuth_offset_deg=28.0,
                motion="decelerated_settle",
                transition_in="heading_match_cut" if need_cut_to_settle else "continuous",
                settle_seconds=round(s1 - t_b_end, 3),
                narrative_reason_code="conclude", narrative_reason="allow viewer eye rest before next cut",
                foreground_parallax=False, depth_layer_count=2,
                enforce_hero_target_frac=(domain == "aviation"),
                hero_screen_target_frac=(0.14, 0.26),
                hide_macro_badges=True,
            ))
            role_label = "prove_scale"

        if any(float(b.get("pitch_deg") or -45.0) <= -65.0 or b.get("rig") == "nadir_evidence" for b in beats):
            has_nadir_so_far = True
        shot_plans.append({
            "shot_id": sid,
            "narrative_role": role_label,
            "archetype": archetype,
            "duration_s": round(dur, 4),
            "camera_beats": beats,
        })
        all_plan_beats.extend(beats)

    _sanitize_complex_transitions(shot_plans)
    if map_only_mode:
        for sp in shot_plans:
            for b in sp.get("camera_beats") or []:
                if b.get("range_m") is not None:
                    b["range_m"] = max(380_000.0, float(b["range_m"]))
                if b.get("end_range_m") is not None:
                    b["end_range_m"] = max(380_000.0, float(b["end_range_m"]))
    all_plan_beats = [b for sp in shot_plans for b in (sp.get("camera_beats") or [])]
    validation = validate_compiled_camera_plan(shot_plans, total_s, require_hero_beat=not map_only_mode)
    if len(shot_plans) >= 3 and not validation.get("valid"):
        raise ValueError(f"Compiled camera plan failed validation: {validation.get('errors')}")
    runtime_keyframes = _to_runtime_keyframes(
        all_plan_beats,
        hero_entity=hero_entity,
        total_s=total_s,
        fallback_lon=anchor_lon,
        fallback_lat=anchor_lat,
        fallback_hdg=corridor_brg,
        entities=entities,
    )

    out = copy.deepcopy(plan)
    out["map_only_mode"] = map_only_mode
    out["camera_director_version"] = CAMERA_DIRECTOR_VERSION
    out["archetype"] = archetype
    out["anchor_lon"] = round(anchor_lon, 5)
    out["anchor_lat"] = round(anchor_lat, 5)
    out["corridor_bearing_deg"] = round(corridor_brg, 2)
    out["camera_plan"] = shot_plans
    out["camera_plan_summary"] = validation
    out["camera_beats"] = runtime_keyframes
    return out


__all__ = [
    "BODY_PHASE_THRESHOLD_S",
    "CAMERA_DIRECTOR_VERSION",
    "CAMERA_RIGS",
    "COMPLEX_TRANSITION_COOLDOWN_S",
    "COMPLEX_TRANSITIONS",
    "MOTIVATED_TRANSITIONS",
    "NARRATIVE_REASON_CATEGORIES",
    "compile_cinematic_camera_plan",
    "count_camera_state_changes",
    "validate_compiled_camera_plan",
]
