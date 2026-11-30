"""Resolve free-form script scene names into reusable renderer families.

This module deliberately has no Blender dependency so invalid scene names are
reported while compiling an episode, before a long headless render starts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


CANONICAL_SCENE_TYPES = (
    "void_stage_explainer",
    "urban_street_parallax",
    "stylized_hilly_street",
    "planetary_cutaway",
    "science_laboratory",
    "indoor_room",
    "historical_set",
    "historical_burning_city",
    "battlefield",
    "space_station",
    "map_studio_stage",
    "seoul_subway_shelter",
)


@dataclass(frozen=True)
class SceneTypeResolution:
    source: str
    canonical: str
    method: str


def _key(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").casefold()).strip("_")


_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    # Specific rules precede broad ones. These are renderer families, not
    # episode names: dates, cities and character names remain episode data.
    ("historical_burning_city", ("burning_city", "city_fire", "city_burning", "conflagration", "ablaze")),
    ("map_studio_stage", ("map", "atlas", "geographic", "geopolitical", "territory", "campaign_route")),
    ("seoul_subway_shelter", ("subway", "metro_station", "underground_shelter", "train_station_shelter")),
    ("science_laboratory", ("laboratory", "science_lab", "research_lab", "experiment_room")),
    ("space_station", ("space_station", "orbital_station", "spaceship_interior", "spacecraft_interior")),
    ("planetary_cutaway", ("planetary_cutaway", "planet_cutaway", "earth_core", "planet_core")),
    ("battlefield", ("battlefield", "battle_field", "war_field", "trench", "retreat", "snow_battle")),
    ("indoor_room", ("command_room", "war_room", "meeting_room", "office", "interior", "palace_room", "hall")),
    ("stylized_hilly_street", ("hilly_street", "hill_street", "slope_street", "mountain_road")),
    ("urban_street_parallax", ("urban_street", "city_street", "street", "road", "town_square")),
    ("historical_set", ("historical", "period_set", "ancient", "medieval", "heritage")),
    ("void_stage_explainer", ("explainer", "void_stage", "studio_stage", "abstract_stage")),
)


def resolve_scene_type(raw: object, aliases: dict | None = None) -> SceneTypeResolution:
    """Return a canonical renderer family or fail with an actionable message."""
    source = str(raw or "").strip()
    key = _key(source)
    if key in CANONICAL_SCENE_TYPES:
        return SceneTypeResolution(source, key, "canonical")

    normalized_aliases = {_key(name): _key(target) for name, target in (aliases or {}).items()}
    if key in normalized_aliases:
        target = normalized_aliases[key]
        if target not in CANONICAL_SCENE_TYPES:
            raise ValueError(
                f"scene_type alias {source!r} targets unsupported family {target!r}; "
                f"expected one of: {', '.join(CANONICAL_SCENE_TYPES)}"
            )
        return SceneTypeResolution(source, target, "episode_alias")

    for canonical, terms in _RULES:
        if any(term in key for term in terms):
            return SceneTypeResolution(source, canonical, "semantic_family")

    raise ValueError(
        f"unsupported scene_type {source!r}; use one of: {', '.join(CANONICAL_SCENE_TYPES)}, "
        "or add episode_config.json scene_type_aliases mapping this name to a supported family"
    )

