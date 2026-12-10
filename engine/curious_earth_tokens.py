"""Canonical design tokens and spring curves for VEBAY 22.0 Curious Earth."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TOKENS_PATH = ROOT / "presets" / "art_direction" / "curious_earth.json"

CURIOUS_EARTH_PALETTE: dict[str, str] = {
    "ocean_deep": "#1769AA",
    "ocean_shallow": "#35B8E5",
    "coastal_glow": "#8DE6EE",
    "land_warm": "#83C96A",
    "desert_sand": "#F0D59A",
    "sun_gold": "#FFCB45",
    "coral_pop": "#FF796B",
    "mint_spark": "#35C9A5",
    "sky_lavender": "#8876DF",
    "ink_navy": "#203B53",
    "cream_card": "#FFFDF5",
    "space_indigo": "#243269",
    "space_violet": "#374C8F",
    "sky_azure": "#0E2A47",
}


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Parse #RRGGBB hex string into an (R, G, B) tuple."""
    cleaned = str(hex_color or "").strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Parse #RRGGBB hex string into an (R, G, B, A) tuple."""
    r, g, b = hex_to_rgb(hex_color)
    return (r, g, b, max(0, min(255, int(alpha))))


def rgb(name: str) -> tuple[int, int, int]:
    """Return RGB tuple for a named Curious Earth palette token."""
    return hex_to_rgb(CURIOUS_EARTH_PALETTE[name])


def rgba(name: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Return RGBA tuple for a named Curious Earth palette token."""
    return hex_to_rgba(CURIOUS_EARTH_PALETTE[name], alpha)


@lru_cache(maxsize=4)
def load_curious_earth_profile() -> dict[str, Any]:
    """Load the standalone Curious Earth art direction definition."""
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def is_curious_earth(config: dict[str, Any] | None) -> bool:
    """Return True when a preset, profile, or overlay item targets Curious Earth."""
    if not isinstance(config, dict):
        return False
    if str(config.get("art_direction_profile") or config.get("art_direction") or "").strip().lower() == "curious_earth":
        return True
    overlay_prof = config.get("overlay_profile") if isinstance(config.get("overlay_profile"), dict) else {}
    if str(overlay_prof.get("art_direction_profile") or "").strip().lower() == "curious_earth":
        return True
    map_vis = config.get("map_visuals") if isinstance(config.get("map_visuals"), dict) else {}
    if str(map_vis.get("cinematic_grade") or "").strip().lower() == "curious_earth":
        return True
    if str(config.get("cinematic_grade") or "").strip().lower() == "curious_earth":
        return True
    return str(config.get("name") or "").strip().lower() == "curious_earth"


def resolve_country_identity(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge default Curious Earth country_identity settings with preset overrides."""
    base = dict(load_curious_earth_profile().get("country_identity") or {})
    if isinstance(config, dict):
        override = config.get("country_identity")
        if isinstance(override, dict):
            base.update(override)
    return base


def soft_pop_scale(progress: float, curve: tuple[float, float, float, float] = (0.15, 1.12, 0.96, 1.0)) -> float:
    """Evaluate a damped toybook pop spring over [0.0, 1.0] (0.15 -> 1.12 -> 0.96 -> 1.0)."""
    p = max(0.0, min(1.0, float(progress)))
    k0, k1, k2, k3 = (float(x) for x in curve)
    if p <= 0.45:
        u = p / 0.45
        eased = 1.0 - (1.0 - u) ** 3
        return k0 + (k1 - k0) * eased
    if p <= 0.78:
        u = (p - 0.45) / 0.33
        eased = 0.5 - 0.5 * __import__("math").cos(__import__("math").pi * u)
        return k1 + (k2 - k1) * eased
    u = (p - 0.78) / 0.22
    eased = 0.5 - 0.5 * __import__("math").cos(__import__("math").pi * u)
    return k2 + (k3 - k2) * eased
