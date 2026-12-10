"""VEBAY V23 Geospatial Cinematic 3D Entity package & typed contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class EntityAsset:
    asset_id: str
    category: str
    role: str
    source_provider: str
    source_url: str
    license_id: str
    commercial_allowed: bool
    attribution_required_in_video: bool
    attribution_text: str
    documentary_fit: str
    has_brand_logo: bool
    model_rel_path: str
    source_blend_rel_path: str | None
    lod_variants: dict[str, str]
    mesh_stats: dict[str, Any]
    dimensions_meters: dict[str, float]
    forward_axis: str
    up_axis: str
    pivot_rule: str
    quality_scores: dict[str, float]
    checksum_sha256: str
    quarantine_status: str = "approved"
    license_notes: str = ""
    lod_checksums_sha256: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EntityCue:
    entity_id: str
    asset_id: str
    role: str  # "hero" | "background"
    lod_tier: str  # "lod_hero" | "lod_low"
    model_url: str
    low_lod_model_url: str
    scale_mode: str  # "physical" | "editorial_exaggerated"
    motion_profile: str
    route_id: str
    start_s: float
    end_s: float
    waterline_alt_m: float = 0.0
    waterline_offset_m: float = 0.0
    max_roll_deg: float = 1.8
    has_wake: bool = True
    has_contact_shadow: bool = True
    key_states: list[dict[str, Any]] = field(default_factory=list)
    effects: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CameraKeyframeIntent:
    beat_id: str
    intent: str
    t_norm: float
    time_s: float
    lon: float
    lat: float
    target_mode: str  # "geo" | "hero_entity" | "hero_wipe" | "caliper_mid"
    range_m: float
    heading_deg: float
    pitch_deg: float
    fov_deg: float = 44.0
    transition_type: str = "continuous"
    hide_macro_badges: bool = False
    hero_screen_target_frac: tuple[float, float] = (0.14, 0.32)
    enforce_hero_target_frac: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["hero_screen_target_frac"] = list(self.hero_screen_target_frac)
        return data


@dataclass
class Caliper3DSpec:
    caliper_id: str
    shot_id: str
    anchor_lon: float
    anchor_lat: float
    channel_bearing_deg: float
    channel_width_m: float
    ship_length_m: float
    width_label: str
    ship_label: str
    start_s: float
    end_s: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Entity3DPlan:
    schema: str
    episode_id: str
    seed: int
    heading_offset_deg: float
    entity_render_profile: str
    map_render_profile: str
    transition_profile: str
    in_video_attribution: bool
    entities: list[EntityCue] = field(default_factory=list)
    camera_beats: list[CameraKeyframeIntent] = field(default_factory=list)
    calipers: list[Caliper3DSpec] = field(default_factory=list)
    coastal_geometry: dict[str, Any] = field(default_factory=dict)
    stage_effects: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "episode_id": self.episode_id,
            "seed": self.seed,
            "heading_offset_deg": self.heading_offset_deg,
            "entity_render_profile": self.entity_render_profile,
            "map_render_profile": self.map_render_profile,
            "transition_profile": self.transition_profile,
            "in_video_attribution": self.in_video_attribution,
            "entities": [item.to_dict() for item in self.entities],
            "camera_beats": [item.to_dict() for item in self.camera_beats],
            "calipers": [item.to_dict() for item in self.calipers],
            "coastal_geometry": dict(self.coastal_geometry),
            "stage_effects": dict(self.stage_effects),
        }


__all__ = [
    "Caliper3DSpec",
    "CameraKeyframeIntent",
    "Entity3DPlan",
    "EntityAsset",
    "EntityCue",
]
