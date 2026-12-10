"""MotionPerformanceDirector: 5-phase acting curve, squash/stretch, stagger, and 8 motion profiles."""
from __future__ import annotations

import math
from typing import Any


MOTION_PROFILE_SPECS: dict[str, dict[str, float]] = {
    "curious_peek": {
        "anticipation_end": 0.14,
        "action_end": 0.40,
        "overshoot_end": 0.58,
        "settle_end": 0.74,
        "anticipation_dip": -0.05,
        "overshoot_amp": 1.07,
        "squash_amt": 0.06,
        "tilt_deg": 6.0,
        "prop_delay": 0.06,
        "label_delay": 0.12,
    },
    "comic_recoil": {
        "anticipation_end": 0.12,
        "action_end": 0.34,
        "overshoot_end": 0.54,
        "settle_end": 0.72,
        "anticipation_dip": -0.07,
        "overshoot_amp": 1.10,
        "squash_amt": 0.08,
        "tilt_deg": -9.0,
        "prop_delay": 0.05,
        "label_delay": 0.14,
    },
    "confident_point": {
        "anticipation_end": 0.12,
        "action_end": 0.36,
        "overshoot_end": 0.54,
        "settle_end": 0.70,
        "anticipation_dip": -0.04,
        "overshoot_amp": 1.06,
        "squash_amt": 0.05,
        "tilt_deg": 4.5,
        "prop_delay": 0.06,
        "label_delay": 0.10,
    },
    "heavy_block": {
        "anticipation_end": 0.16,
        "action_end": 0.42,
        "overshoot_end": 0.56,
        "settle_end": 0.74,
        "anticipation_dip": -0.08,
        "overshoot_amp": 1.05,
        "squash_amt": 0.08,
        "tilt_deg": -5.0,
        "prop_delay": 0.07,
        "label_delay": 0.14,
    },
    "tiny_surprise": {
        "anticipation_end": 0.10,
        "action_end": 0.32,
        "overshoot_end": 0.52,
        "settle_end": 0.70,
        "anticipation_dip": -0.05,
        "overshoot_amp": 1.09,
        "squash_amt": 0.07,
        "tilt_deg": 7.0,
        "prop_delay": 0.05,
        "label_delay": 0.11,
    },
    "mechanism_explain": {
        "anticipation_end": 0.10,
        "action_end": 0.38,
        "overshoot_end": 0.54,
        "settle_end": 0.72,
        "anticipation_dip": -0.03,
        "overshoot_amp": 1.05,
        "squash_amt": 0.04,
        "tilt_deg": 2.0,
        "prop_delay": 0.08,
        "label_delay": 0.15,
    },
    "dramatic_reveal": {
        "anticipation_end": 0.15,
        "action_end": 0.38,
        "overshoot_end": 0.56,
        "settle_end": 0.75,
        "anticipation_dip": -0.06,
        "overshoot_amp": 1.08,
        "squash_amt": 0.06,
        "tilt_deg": 4.0,
        "prop_delay": 0.07,
        "label_delay": 0.14,
    },
    "calm_evidence": {
        "anticipation_end": 0.12,
        "action_end": 0.40,
        "overshoot_end": 0.56,
        "settle_end": 0.74,
        "anticipation_dip": -0.02,
        "overshoot_amp": 1.05,
        "squash_amt": 0.03,
        "tilt_deg": 1.5,
        "prop_delay": 0.06,
        "label_delay": 0.12,
    },
}


def _ease_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, float(u)))
    return 1.0 - (1.0 - u) ** 3


def _smooth(u: float) -> float:
    u = max(0.0, min(1.0, float(u)))
    return u * u * (3.0 - 2.0 * u)


def evaluate_motion_phase(
    t_norm: float,
    profile_name: str = "curious_peek",
    *,
    seed: int = 23,
) -> dict[str, Any]:
    """Evaluate 5-phase motion: anticipation -> fast_action -> overshoot -> settle -> reaction_hold.

    Returns normalized displacement progress `pos_t`, volume-preserving `(scale_x, scale_y)`,
    acting tilt `rotation_deg`, phase label, blink flag, and staggered `prop_t` / `label_t`.
    """
    spec = MOTION_PROFILE_SPECS.get(str(profile_name or "curious_peek"), MOTION_PROFILE_SPECS["curious_peek"])
    t = max(0.0, min(1.0, float(t_norm)))
    t_ant = spec["anticipation_end"]
    t_act = spec["action_end"]
    t_ovr = spec["overshoot_end"]
    t_set = spec["settle_end"]
    dip = spec["anticipation_dip"]
    ovr = spec["overshoot_amp"]
    sq = spec["squash_amt"]

    if t < t_ant:
        u = _smooth(t / max(1e-4, t_ant))
        pos_t = dip * math.sin(u * math.pi * 0.5)
        sx = 1.0 + sq * 0.75 * u
        sy = 1.0 / sx
        rot = -spec["tilt_deg"] * 0.4 * u
        phase = "anticipation"
    elif t < t_act:
        u = _ease_out_cubic((t - t_ant) / max(1e-4, t_act - t_ant))
        pos_t = dip + (ovr - dip) * u
        stretch = math.sin(u * math.pi)
        sy = 1.0 + sq * stretch
        sx = 1.0 / sy
        rot = spec["tilt_deg"] * u
        phase = "fast_action"
    elif t < t_ovr:
        u = _smooth((t - t_act) / max(1e-4, t_ovr - t_act))
        pos_t = ovr - (ovr - 0.985) * u
        sx = 1.0 + sq * 0.45 * math.sin(u * math.pi)
        sy = 1.0 / sx
        rot = spec["tilt_deg"] * (1.0 - 0.65 * u)
        phase = "overshoot"
    elif t < t_set:
        u = _smooth((t - t_ovr) / max(1e-4, t_set - t_ovr))
        pos_t = 0.985 + 0.015 * u
        sx = 1.0 - 0.01 * math.sin(u * math.pi)
        sy = 1.0 / sx
        rot = spec["tilt_deg"] * 0.35 * (1.0 - u)
        phase = "settle"
    else:
        u = (t - t_set) / max(1e-4, 1.0 - t_set)
        pos_t = 1.0
        # Gentle readable breathing on the reaction hold.
        breath = 0.015 * math.sin(u * math.tau)
        sy = 1.0 + breath
        sx = 1.0 / sy
        rot = spec["tilt_deg"] * 0.12 * math.sin(u * math.pi)
        phase = "reaction_hold"

    prop_t = max(0.0, min(1.0, (t - spec["prop_delay"]) / max(0.25, t_set - spec["prop_delay"])))
    label_t = max(0.0, min(1.0, (t - spec["label_delay"]) / max(0.20, t_set - spec["label_delay"])))
    # Deterministic blink around 80–86% of beat.
    blink_center = 0.78 + ((abs(seed) % 5) * 0.025)
    is_blinking = abs(t - blink_center) <= 0.032

    return {
        "phase": phase,
        "pos_t": round(pos_t, 5),
        "scale_xy": (round(sx, 5), round(sy, 5)),
        "rotation_deg": round(rot, 3),
        "prop_t": round(_ease_out_cubic(prop_t), 5),
        "label_t": round(_ease_out_cubic(label_t), 5),
        "is_blinking": is_blinking,
        "parallax_bg_offset": round(-0.012 * pos_t, 5),
        "parallax_mid_offset": round(0.008 * pos_t, 5),
        "parallax_fg_offset": round(0.020 * pos_t, 5),
    }


def audit_motion_diversity(beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Check MOTION_PROFILE_DIVERSITY (>= 3 profiles per 15s, no >2 identical consecutive) & camera_intent."""
    profiles = [str(b.get("motion_profile") or "") for b in beats]
    distinct = set(p for p in profiles if p)
    max_run = 0
    cur_run = 0
    prev = None
    for p in profiles:
        cur_run = cur_run + 1 if (p and p == prev) else 1
        prev = p
        max_run = max(max_run, cur_run)

    total_s = sum(float(b.get("duration_s", 0.0)) for b in beats)
    min_needed = 3 if total_s >= 8.0 else max(1, min(len(beats), 2))
    missing_intent = [str(b.get("id")) for b in beats if not b.get("camera_intent")]
    return {
        "distinct_profiles": sorted(distinct),
        "distinct_count": len(distinct),
        "max_consecutive_same_profile": max_run,
        "missing_camera_intent": missing_intent,
        "motion_diversity_ok": len(distinct) >= min_needed and max_run <= 2 and not missing_intent,
    }
