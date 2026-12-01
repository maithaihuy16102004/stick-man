"""Content-driven route visual rules (VEBAY 8.5, worker W-C).

Pure data + selector, no renderer imports. Every route in the map
renderer must resolve its visual style through :func:`resolve_route_style`
so the choice of arrows / pulses / glow / dash is driven by *what the
content is*, never by a hardcoded episode, country or place name.

Rules settled by Huy (VEBAY 8.5 §2, Vary edit study §4):

* Area comparison -> a plain line, exactly like Vary: no arrowhead,
  no moving pulse, thin "vary" halo, solid line. The line is evidence
  of a distance, not decoration.
* History / transport / migration / war / flow (rivers, wind, currents,
  movements) -> animated directional arrows + glowing route + moving
  light pulses, because the direction of movement *is* the information.
* Measurement / distance -> dotted line (Vary §4.2: dot = measuring),
  synced with the measurement number, no arrowhead, no pulse.
* Anything unknown / unclassified -> the Vary-simple fallback: a plain
  solid line with a thin halo. Never guess a flashy style.

The compiler / director (another worker) reads this table to decide
what to emit; the renderer only applies the resolved dict. Explicit
keys on the route itself always win over the table, so an episode can
still override a single route without changing the system rules.
"""
from __future__ import annotations

# Glow profiles understood by ai_clip_studio/map_renderer.py:
#   "vary"       - one thin halo, as measured in Vary clips (§4: 1 layer, 1-2px)
#   "subtle"     - renderer default soft halo
#   "cinematic"  - strong core + outer halo (controlled, not neon)
#   "none"       - no glow layer at all
# Patterns follow Vary §4.2: dash = long journey, dot = measurement,
# solid = everything else that is a continuous line.
ROUTE_STYLES: dict[str, dict] = {
    "area_comparison": {
        "arrowhead": False,
        "moving_arrows": 0,
        "flow_pulses": 0,
        "glow_profile": "vary",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 2.0,
        "note": "Area comparison: plain Vary-style line, no arrowhead/pulse.",
    },
    "history": {
        "arrowhead": True,
        "moving_arrows": 2,
        "flow_pulses": 2,
        "glow_profile": "cinematic",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 3.0,
        "note": "History: direction matters, arrows + pulses + glow.",
    },
    "transport": {
        "arrowhead": True,
        "moving_arrows": 2,
        "flow_pulses": 2,
        "glow_profile": "cinematic",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 3.0,
        "note": "Transport / shipping / flight: moving direction is the story.",
    },
    "migration": {
        "arrowhead": True,
        "moving_arrows": 3,
        "flow_pulses": 3,
        "glow_profile": "cinematic",
        "pattern": "dashed",
        "icon_mover": None,
        "reveal_seconds": 4.0,
        "note": "Migration: long journey, dashed line + moving arrows.",
    },
    "war": {
        "arrowhead": True,
        "moving_arrows": 1,
        "flow_pulses": 2,
        "glow_profile": "cinematic",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 3.0,
        "note": "War / conflict movement: arrows + pulses, restrained count.",
    },
    "flow": {
        "arrowhead": True,
        "moving_arrows": 2,
        "flow_pulses": 3,
        "glow_profile": "cinematic",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 4.0,
        "note": "Flow / current / wind / river: moving light along the flow.",
    },
    "measurement": {
        "arrowhead": False,
        "moving_arrows": 0,
        "flow_pulses": 0,
        "glow_profile": "vary",
        "pattern": "dotted",
        "icon_mover": None,
        "reveal_seconds": 5.0,
        "note": "Measurement: dotted line, number syncs with the reveal.",
    },
    "discovery": {
        "arrowhead": False,
        "moving_arrows": 0,
        "flow_pulses": 0,
        "glow_profile": "vary",
        "pattern": "solid",
        "icon_mover": None,
        "reveal_seconds": 3.0,
        "note": "Discovery / unclassified: Vary-simple fallback, plain line.",
    },
}

# Aliases the director may emit; all resolve to a canonical key above.
# No episode, country or place name may appear here.
ALIASES: dict[str, str] = {
    "area": "area_comparison",
    "comparison": "area_comparison",
    "compare": "area_comparison",
    "historical": "history",
    "historic": "history",
    "battle": "war",
    "conflict": "war",
    "military": "war",
    "traffic": "transport",
    "shipping": "transport",
    "flight": "transport",
    "travel": "transport",
    "migrant": "migration",
    "refugee": "migration",
    "diaspora": "migration",
    "current": "flow",
    "river": "flow",
    "wind": "flow",
    "stream": "flow",
    "distance": "measurement",
    "measure": "measurement",
    "measuring": "measurement",
    "default": "discovery",
    "unknown": "discovery",
    "": "discovery",
}

FALLBACK_CONTENT_TYPE = "discovery"

# Icon kinds the route icon mover may draw. All are simple pictograms
# drawn procedurally by the renderer (no downloaded asset, no licence
# question). Anything else is rejected by the renderer.
ICON_MOVER_KINDS = ("aircraft", "ship", "vehicle", "pin")

# Absolute reveal window from the Vary study (§4.3): a journey reveal
# takes 2-6 s in real time, independent of shot length.
REVEAL_SECONDS_MIN = 2.0
REVEAL_SECONDS_MAX = 6.0


def _clamp_reveal(seconds: float) -> float:
    return max(REVEAL_SECONDS_MIN, min(REVEAL_SECONDS_MAX, float(seconds)))


def resolve_route_style(content_type: str | None,
                        geometry: dict | None = None) -> dict:
    """Resolve a route's visual style from its content type.

    ``content_type`` is a free-form label (aliases accepted, case
    insensitive); unknown / empty values fall back to the Vary-simple
    "discovery" style. ``geometry`` is optional and generic only::

        {"distance_km": 2400, "mover_kind": "aircraft"}

    * ``distance_km`` stretches the absolute reveal time inside the
      2-6 s Vary window (longer journey -> slower reveal).
    * ``mover_kind`` picks the icon that travels along the route
      ("aircraft" / "ship" / "vehicle" / "pin"); it only applies to
      content types whose story is a movement, and is ignored otherwise.

    Returns a fresh dict every call; the table itself is never mutated.
    The result always carries ``content_type`` (canonical) and
    ``fallback`` (True only when the input type was unknown).
    """
    raw = str(content_type or "").strip().lower()
    canonical = ALIASES.get(raw, raw if raw in ROUTE_STYLES else FALLBACK_CONTENT_TYPE)
    fallback = canonical == FALLBACK_CONTENT_TYPE and raw not in ("", "discovery")
    style = dict(ROUTE_STYLES[canonical])
    style["content_type"] = canonical
    style["fallback"] = fallback
    geometry = dict(geometry or {})
    distance_km = geometry.get("distance_km")
    if distance_km is not None:
        try:
            km = float(distance_km)
        except (TypeError, ValueError):
            km = 0.0
        if km > 0:
            # ~1 s per 800 km of journey, inside the 2-6 s window.
            style["reveal_seconds"] = _clamp_reveal(
                max(float(style["reveal_seconds"]), 2.0 + km / 800.0))
    mover_kind = str(geometry.get("mover_kind") or "").strip().lower()
    if mover_kind:
        if mover_kind not in ICON_MOVER_KINDS:
            raise ValueError(
                f"unknown icon mover kind: {mover_kind!r} "
                f"(allowed: {', '.join(ICON_MOVER_KINDS)})")
        if canonical in {"history", "transport", "migration", "war", "flow"}:
            style["icon_mover"] = mover_kind
    return style


def list_content_types() -> list[str]:
    """Canonical content types the table knows, fallback last."""
    names = [name for name in ROUTE_STYLES if name != FALLBACK_CONTENT_TYPE]
    return sorted(names) + [FALLBACK_CONTENT_TYPE]
