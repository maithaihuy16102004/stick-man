"""Global editorial policy for faceless discovery/map Shorts.

The policy converts creative guidance into machine-checkable planning and QA
constraints.  It deliberately excludes talking-head-only rules and rejects
copyright myths such as "crop + color grade makes unlicensed footage legal".
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class FacelessDiscoveryPolicy:
    policy_version: str = "8.0"
    hook_visual_interval_min: float = 1.2
    hook_visual_interval_max: float = 2.0
    body_visual_interval_min: float = 1.8
    body_visual_interval_max: float = 3.0
    max_principal_picture_inactivity: float = 2.5
    minimum_shot_seconds: float = 0.8
    top_safe_zone: float = 0.15
    bottom_safe_zone: float = 0.20
    side_safe_zone: float = 0.10
    max_fonts: int = 2
    max_palette_colors: int = 3
    min_asset_height: int = 720
    asset_reuse_cooldown_seconds: float = 30.0
    target_lufs_min: float = -14.0
    target_lufs_max: float = -13.0
    true_peak_max_dbtp: float = -1.0
    max_consecutive_complex_transitions: int = 1
    third_party_clip_max_continuous_seconds: float = 3.0


POLICY = FacelessDiscoveryPolicy()


def policy_record() -> dict[str, Any]:
    return {
        "schema": "vebay.editorial-policy.v1",
        "profile": "FACELESS_DISCOVERY_MAP_SHORTS",
        "numeric": asdict(POLICY),
        "asset_priority": ["exact_entity", "literal_physical_action", "conceptual_metaphor"],
        "asset_gate": ["licensed_or_approved", "no_watermark", "min_720p", "relevant_to_narration",
                       "checksum_and_provenance_required"],
        "fallback_chain": ["exact_search", "semantic_broadening", "honest_motion_graphic_or_generated_illustration"],
        "motion": ["meaningful_change_not_camera_only", "ease_in_out", "cut_on_action_or_clause_boundary",
                   "eye_trace_continuity", "screen_direction_continuity", "no_black_frame_gap"],
        "map_location_sequence": ["halo", "pin_anchor", "connector", "safe_label", "evidence_expansion"],
        "typography": ["single_focal_hierarchy", "one_or_two_highlight_words", "safe_zone_clamp",
                       "no_overflow", "ocr_collision_avoidance_when_source_text_exists"],
        "audio": ["voice_first", "action_synchronized_sfx", "short_crossfades", "bgm_ducking",
                  "no_effect_spam", "licensed_audio_only"],
        "retention": ["hook_payoff_within_3s", "pattern_interrupt_by_meaning", "visual_loop_only_when_story_supports_it"],
        "negative_constraints": ["no_literal_metaphor_trap", "no_unrelated_asset_filler", "no_repeated_zoom_cycle",
                                 "no_forced_ken_burns_as_only_motion", "no_micro_cut_under_0_8s",
                                 "no_license_claim_from_visual_transformation", "no_fake_historical_evidence"],
        "disabled_for_map_only": ["face_eye_line", "lip_sync", "180_degree_dialogue_axis", "talking_head_punch_in"],
    }


def director_policy_prompt() -> str:
    p = POLICY
    return f"""GLOBAL FACELESS DISCOVERY EDITORIAL POLICY:
- In the first 10 seconds introduce a new meaningful visual state every {p.hook_visual_interval_min:.1f}-{p.hook_visual_interval_max:.1f}s; later every {p.body_visual_interval_min:.1f}-{p.body_visual_interval_max:.1f}s. Camera-only drift does not count.
- Choose assets in order: exact real entity -> literal physical action -> honest conceptual metaphor. Never illustrate an idiom literally and never fill with an unrelated asset.
- A location reveal is one coordinated sequence: halo -> pin -> connector -> safe label -> evidence image expansion. Do not reset to a globe between nearby locations.
- Use clause/semantic boundaries for cuts. Keep visual direction and focal position continuous across cuts.
- Prefer hard/match cuts. Never place two complex transitions consecutively; never create a visual fragment shorter than {p.minimum_shot_seconds:.1f}s.
- Keep all text outside top {p.top_safe_zone:.0%}, bottom {p.bottom_safe_zone:.0%}, and side {p.side_safe_zone:.0%} UI zones; maximum two fonts and three palette colors.
- Use a researched asset only if it is relevant, licensed/approved, watermark-free, at least 720p, and has provenance. Transformation is not copyright permission.
- No repeated zoom-in/zoom-out cycle, no detached slideshow card, no effect spam, and no unsupported capability silently replaced by zoom/fade."""


def critic_policy_prompt() -> str:
    p = POLICY
    return f"""EDITORIAL QA POLICY:
Fail or request repair for principal-picture inactivity over {p.max_principal_picture_inactivity:.1f}s, text outside safe zones or clipped at edges, repeated zoom cycles, literal-metaphor mismatch, watermark/low-resolution evidence, unrelated filler, two complex transitions in a row, weak pin choreography, abrupt dark-to-white luminance spikes, flat audio with no action sync, or any black-frame gap. Do not treat camera drift, subtitles, grain or a tiny pulsing icon as meaningful visual progress."""
