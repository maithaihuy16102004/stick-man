"""Declared prop-state interpretation (STUDIO SCRIPT V1 PROP blocks).

Scripts declare ``INITIAL_STATE`` / ``SUPPORTED_STATES`` /
``INITIAL_LOCATION`` per prop (V5 QA block: PROP_STATE_VALIDATION
REQUIRED). This module is the single interpreter: membership
validation (is the initial state one of the supported states?)
plus classification into the neutral directives the tracker and
renderer consume (rest class, initial scale, worn flag,
conditions).

Stdlib only, no package imports: the parser stays import-free
(the membership check lives in preflight, not the parser), and
the tracker, renderer, and preflight check all import this one
module so the vocabulary can never drift between consumers.

Matching is folded (case + diacritics) with word boundaries, so
"Giant pillar" matches supported "Giant" and "Palm open"
matches "Open", while "reopened" does NOT match "open" and
"withheld" does NOT match "held". A small rest-state synonym
class ("available" = "resting" = "at rest") covers scripts that
name the same rest state differently. Anything unrecognised
classifies to "unknown": the engine keeps today's behaviour
instead of guessing a stage position from prose it cannot read.
"""

from __future__ import annotations

import re
import unicodedata

# Staging constants for size words in an initial state. A "giant"
# prop draws at twice its footprint until an event resizes it; a
# "miniature" one at just over a third. Documented constants,
# verified by frame probe -- not measurements of anything real.
SCALE_GIANT = 2.0
SCALE_LARGE = 1.5
SCALE_SMALL = 0.5
SCALE_MINIATURE = 0.35

# Rest-state synonyms: different words for "at rest, ready".
# Canonical form is "resting".
_REST_SYNONYMS = frozenset({
    "available", "resting", "at rest", "unused", "idle", "ready",
    "standing by", "waiting",
})

# Classification tables, matched with word boundaries on the
# folded state text. Order matters: hidden beats worn beats held
# beats world-rest (a state naming absence is not a rest pose).
_HIDDEN_WORDS = (
    "absent", "unmanifested", "hidden", "invisible", "missing",
    "gone", "vanished", "not present", "not yet", "unseen",
    "destroyed", "consumed", "eaten",
)
_WORN_WORDS = (
    "worn", "wearing", "equipped", "donned", "on head",
    "on the head",
)
_HELD_WORDS = (
    "held", "carried", "in hand", "in hands", "gripped",
    "grasped", "clutched", "holding",
)
_WORLD_WORDS = (
    "resting", "available", "floating", "standing", "intact",
    "open", "closed", "attached", "prepared", "rolled", "empty",
    "full", "unmarked", "burning", "overturned", "cracking",
    "broken", "inscribed", "revealed", "rocking", "moving",
    "summoned",
)
_SCALE_WORDS = (
    ("giant", SCALE_GIANT),
    ("huge", SCALE_GIANT),
    ("enormous", SCALE_GIANT),
    ("colossal", SCALE_GIANT),
    ("towering", SCALE_GIANT),
    ("large", SCALE_LARGE),
    ("big", SCALE_LARGE),
    ("miniature", SCALE_MINIATURE),
    ("tiny", SCALE_MINIATURE),
    ("small", SCALE_SMALL),
    ("little", SCALE_SMALL),
)
_CONDITION_WORDS = (
    ("cracking", "cracking"),
    ("cracked", "cracking"),
    ("broken", "broken"),
    ("shattered", "broken"),
    ("burning", "burning"),
    ("flaming", "burning"),
    ("lit", "burning"),
    ("inscribed", "inscribed"),
    ("marked", "inscribed"),
    ("written", "inscribed"),
    ("open", "open"),
    ("opened", "open"),
    ("closed", "closed"),
    ("shut", "closed"),
    ("bitten", "damaged"),
    ("eaten", "consumed"),
)


def fold_state(text) -> str:
    """Folded form for state matching: accents stripped, case
    folded, whitespace collapsed. Đ/đ map to d explicitly: NFKD
    has no ASCII decomposition for the stroke-D, so a naive
    fold would drop it ("Đang" -> "ang") -- the same trap the
    crawl relevance gate hit in CYCLE_03."""
    if text is None:
        return ""
    raw = str(text).replace("Đ", "D").replace("đ", "d")
    folded = unicodedata.normalize(
        "NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return " ".join(folded.casefold().split())


def _canonical(state: str) -> str:
    folded = fold_state(state)
    if folded in _REST_SYNONYMS:
        return "resting"
    return folded


def _contains_word(haystack: str, needle: str) -> bool:
    if not haystack or not needle:
        return False
    return re.search(r"\b" + re.escape(needle) + r"\b",
                     haystack) is not None


def parse_supported_states(value) -> list:
    """Supported-state list from a field value: a comma/semicolon
    separated string, or a list of such strings. Original forms
    preserved; matching folds them."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            parts.extend(parse_supported_states(item))
        return parts
    parts = []
    for chunk in re.split(r"[,;]", str(value)):
        chunk = chunk.strip()
        if chunk:
            parts.append(chunk)
    return parts


def initial_state_matches(initial, supported) -> bool:
    """True when the initial state is a member of the supported
    states: folded equality, word-boundary containment either
    way ("Giant pillar" ~ "Giant", "Palm open" ~ "Open"), or
    rest-state synonym equivalence ("Available" ~ "Resting").
    Empty initial or empty supported list matches nothing; the
    caller decides whether an undeclared side skips validation.
    """
    if initial is None:
        return False
    states = parse_supported_states(supported)
    if not str(initial).strip() or not states:
        return False
    candidate = _canonical(initial)
    for state in states:
        option = _canonical(state)
        if candidate == option:
            return True
        if _contains_word(candidate, option):
            return True
        if _contains_word(option, candidate):
            return True
    return False


def classify_initial_state(initial) -> dict:
    """Neutral directives for a declared initial state.

    Returns ``{"rest": "world"|"held"|"hidden"|None, "scale":
    float|None, "worn": bool, "conditions": [...]}``. ``rest``
    says where the prop starts: at rest in the world, held by
    (or worn on) a character, or not yet present. ``scale`` is
    an initial draw-scale factor from size words only. ``worn``
    marks wearables (a worn prop's rest class is "held": it is
    attached to the character, not world-resting; the wear
    anchor itself is separate work). ``conditions`` records
    visual conditions (cracking, burning, inscribed, ...) for
    future consumers; nothing consumes them yet. Unrecognised
    states return all-unknown: never a guessed stage position.
    """
    result = {"rest": None, "scale": None, "worn": False,
              "conditions": []}
    folded = fold_state(initial)
    if not folded:
        return result
    if any(_contains_word(folded, word) for word in _HIDDEN_WORDS):
        result["rest"] = "hidden"
    elif any(_contains_word(folded, word) for word in _WORN_WORDS):
        result["rest"] = "held"
        result["worn"] = True
    elif any(_contains_word(folded, word) for word in _HELD_WORDS):
        result["rest"] = "held"
    elif any(_contains_word(folded, word) for word in _WORLD_WORDS):
        result["rest"] = "world"
    for word, factor in _SCALE_WORDS:
        if _contains_word(folded, word):
            result["scale"] = factor
            break
    seen = set()
    for word, condition in _CONDITION_WORDS:
        if _contains_word(folded, word) and condition not in seen:
            seen.add(condition)
            result["conditions"].append(condition)
    return result


def declared_fields(prop) -> tuple:
    """(initial_state, supported_states) from a package/v1 prop
    dict's ``fields``. Missing or malformed fields yield
    ("", [])."""
    if not isinstance(prop, dict):
        return "", []
    fields = prop.get("fields")
    if not isinstance(fields, dict):
        return "", []
    initial = fields.get("INITIAL_STATE") or ""
    supported = parse_supported_states(fields.get("SUPPORTED_STATES"))
    return str(initial), supported
