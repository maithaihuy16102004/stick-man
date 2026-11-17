"""A2 proof helpers (Semantic Production Engine Upgrade, 2026-11-12).

The proof material catalog is STAGING ONLY: palette choices for the
proof renders, never production materials (B2 owns the material
catalog; the product renderer owns the palette). Every proof output
labels the palette as staging. All GEOMETRY comes from the engine
(prop_system.geometry_for_prop / draw_prop_geometry); all MOTION
comes from the engine primitives + PropStateMachine driven by
compiled events. Staging positions/facing are proof choices,
labelled as such in each script.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))

from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character_from_data,
)
from ai_clip_studio.prop_system import resolve_materials  # noqa: E402

INK = (23, 32, 51)

# STAGING-ONLY palette. Slot -> material dict in the engine's
# material shape {fill, outline, width, emissive, glow_color,
# glow_radius_px}. B2's catalog fills these slots in production.
PROOF_MATERIALS = {
    "core": {"fill": (255, 238, 170), "outline": INK, "width": 3},
    "emissive": {"fill": (170, 205, 255), "outline": (120, 180, 255),
                 "width": 2, "emissive": True,
                 "glow_color": (170, 205, 255), "glow_radius_px": 240},
    "metal": {"fill": (192, 198, 208), "outline": INK, "width": 3},
    "shaft": {"fill": (120, 86, 52), "outline": INK, "width": 3},
    "trim": {"fill": (90, 80, 64), "outline": INK, "width": 2},
    "wood": {"fill": (120, 86, 52), "outline": INK, "width": 3},
    "leather": {"fill": (122, 72, 38), "outline": INK, "width": 3},
    "paper": {"fill": (248, 246, 240), "outline": (120, 116, 108),
              "width": 2},
    "body": {"fill": (30, 30, 34), "outline": INK, "width": 2},
    "tip": {"fill": (192, 198, 208), "outline": INK, "width": 2},
    "fabric": {"fill": (90, 110, 140), "outline": INK, "width": 3},
}


def proof_materials_for(spec):
    """Resolve a spec's slots against the STAGING catalog."""
    resolved, missing = resolve_materials(spec, PROOF_MATERIALS)
    assert not missing, f"staging catalog lacks slots: {missing}"
    return resolved


def make_hitler(height=560):
    return make_character_from_data({
        "template": "male", "name": "hitler", "height": height,
        "body_variant": "standard", "eye_count": 2,
        "hair_style": "short", "moustache": True,
        "moustache_style": "toothbrush",
        "hat": "none", "suit": "#3A3F45",
    })


def make_minh(height=560):
    return make_character_from_data({
        "template": "male", "name": "minh", "height": height,
        "body_variant": "standard", "eye_count": 2,
        "hair_style": "short", "moustache_style": "none",
        "hat": "none", "suit": "#4A6B3A",
    })


def make_zeus(height=560):
    return make_character_from_data({
        "template": "male", "name": "zeus", "height": height,
        "body_variant": "standard", "eye_count": 2,
        "hair_style": "short", "moustache_style": "none",
        "hat": "none", "suit": "#2E4A6B",
    })


def make_cyclops(height=756):
    return make_character_from_data({
        "template": "male", "name": "cyclops", "height": height,
        "body_variant": "massive", "eye_count": 1,
        "hair_style": "short", "moustache_style": "full",
        "hat": "none", "suit": "#5A4632",
    })
