"""Centralized, versioned quality profiles and validation for the VEBAY engine."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

PROFILE_VERSION = "8.3.0"

DEFAULT_QUALITY_PROFILES: dict[str, dict[str, Any]] = {
    "version": PROFILE_VERSION,
    "character": {
        "stroke_width_ratio": 0.042,
        "joint_cap_rounding": True,
        "contact_shadow_alpha": 135,
        "contact_shadow_blur_divisor": 16,
        "contact_shadow_width_ratio": 0.44,
        "default_ink": [19, 17, 19],
        "head_torso_gap_ratio": 0.035,
        "preserve_identity_colors": True,
    },
    "animation": {
        "disable_alpha_ghosting": True,
        "transition_window": 0.08,
        "anticipation_squash": 0.07,
        "follow_through_stretch": 0.05,
        "idle_breath_amp": 0.015,
        "idle_breath_hz": 0.85,
        "idle_head_nod_deg": 1.6,
        "blink_interval_sec": 3.4,
        "blink_duration_sec": 0.14,
        "walk_cycle_hz": 2.1,
        "walk_bob_ratio": 0.016,
        "walk_stride_ratio": 0.18,
        "walk_arm_swing_deg": 28.0,
        "walk_lean_deg": 5.5,
        "body_lean_max_deg": 11.0,
        "facial_lip_sync": True,
        "eye_tracking": True,
        "foot_locking": True,
    },
    "cinematography": {
        "default_lens": 34.0,
        "micro_breath_amp": 0.008,
        "safe_margin_top": 0.08,
        "safe_margin_bottom": 0.12,
        "allow_auto_reaction_framing": True,
    },
    "environment": {
        "floor_seams": True,
        "foreground_framing": True,
        "bevel_ratio": 0.025,
        "bevel_segments": 3,
    },
    "lighting": {
        "character_tint_max_gain": 0.32,
        "rim_light_boost": 1.15,
        "ambient_occlusion": True,
        "soft_shadows": True,
    },
    "material": {
        "default_roughness": 0.55,
        "metal_roughness": 0.28,
        "noise_bump_strength": 0.09,
        "emission_bloom_threshold": 0.85,
        "emission_bloom_radius": 14,
        "emission_bloom_intensity": 0.28,
    },
    "motion_graphics": {
        "min_contrast_ratio": 4.5,
        "popup_top_default": 0.10,
        "popup_bg_alpha": 225,
        "popup_border_color": [255, 255, 255, 0],
        "popup_text_color": [250, 247, 238],
        "popup_stroke_width": 1,
        "popup_stroke_color": [5, 8, 12, 210],
        "popup_shadow_offset": [0, 4],
        "kinetic_overshoot": 1.08,
    },
    "audio": {
        "sfx_volume": 0.22,
        "bgm_gain_db_default": -22.0,
        "duck_threshold": 0.018,
        "duck_ratio": 8.0,
        "duck_attack_ms": 20.0,
        "duck_release_ms": 280.0,
        "limiter_ceiling": 0.92,
    },
    "rendering": {
        "video_codec": "libx264",
        "crf": 17,
        "preset": "slow",
        "preview_preset": "fast",
        "master_bitrate": "16M",
        "master_maxrate": "20M",
        "master_bufsize": "32M",
        "h264_profile": "high",
        "h264_level": "4.2",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "color_space": "bt709",
        "audio_codec": "aac",
        "audio_bitrate": "192k",
        "eevee_samples": 32,
    },
}


def validate_quality_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Validate centralized quality profile and enforce non-negotiable floors."""
    if not isinstance(profile, dict):
        raise ValueError("quality profile must be a dictionary")
    required_sections = {
        "character", "animation", "cinematography", "environment",
        "lighting", "material", "motion_graphics", "audio", "rendering",
    }
    missing = required_sections - set(profile.keys())
    if missing:
        raise ValueError(f"quality profile missing sections: {sorted(missing)}")

    anim = profile["animation"]
    if not anim.get("disable_alpha_ghosting", True):
        raise ValueError("disable_alpha_ghosting cannot be disabled by episode overrides")
    if float(anim["transition_window"]) <= 0 or float(anim["transition_window"]) > 0.35:
        raise ValueError("animation.transition_window must be in (0, 0.35]")

    char = profile["character"]
    if not (0.015 <= float(char["stroke_width_ratio"]) <= 0.10):
        raise ValueError("character.stroke_width_ratio out of safe range [0.015, 0.10]")

    mg = profile["motion_graphics"]
    if float(mg["min_contrast_ratio"]) < 4.5:
        raise ValueError("motion_graphics.min_contrast_ratio cannot be lowered below 4.5")
    if int(mg["popup_bg_alpha"]) < 160:
        raise ValueError("motion_graphics.popup_bg_alpha cannot be lowered below 160")

    return profile


def resolve_quality_profile(timeline: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return merged global quality profile for any episode without episode-specific logic."""
    merged = deepcopy(DEFAULT_QUALITY_PROFILES)
    if timeline and isinstance(timeline.get("quality_profile"), dict):
        overrides = timeline["quality_profile"]
        for section, values in overrides.items():
            if section in merged and isinstance(merged[section], dict) and isinstance(values, dict):
                merged[section].update(values)
    return validate_quality_profile(merged)
