"""BLOCK_DRAFT gate (Cycle 19): refuse a draft while semantic actions
are unsupported, when the script's own QA block mandates it.

The QA block declares the mandate two ways, and either one activates
the gate (exact values, case-insensitive, surrounding whitespace
ignored):

* ``MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT``
* ``SEMANTIC_ACTION_COVERAGE: 100_PERCENT_MANDATORY``

Any other value -- or the absence of both keys -- leaves the gate
inactive: scripts that do not declare the mandate are never blocked
by it, and a typo'd mandate value never silently activates it.

Coverage means every ACTION directive outcome is either a compiled
event or a deliberately routed non-character entry. The routed
categories are exactly the compiler's non-character routings
(``_NON_CHARACTER_RULES`` + the object-state environment route):
MAP, CAMERA, ENVIRONMENT, AUDIO, DIALOGUE, COSTUME_STATE. Every
other category -- UNCLEAR, NO_ACTOR, and anything unrecognised --
is uncovered: the gate fails closed on unknown categories because
an unrecognised routing cannot prove the sentence was staged.

This module is stdlib-only and takes plain data (QA fields dict,
unsupported list), so preflight, the pipeline, and tests share one
verdict function and can never disagree about whether the gate
fires. Enforcement (raising, check construction) lives with the
callers: :func:`production_errors.enforce_block_draft_gate` for the
pipeline, the ``unsupported_action_gate`` preflight check for the
early warning. There is no bypass flag: a mandated script blocks
until its action gaps close (Cycle 20) or its author relaxes the
QA block. Never lower the gate to force a PASS.
"""

from __future__ import annotations

# Categories the compiler deliberately routes to a non-character
# stage. Everything else in the unsupported list is uncovered.
ROUTED_CATEGORIES = frozenset({
    "MAP", "CAMERA", "ENVIRONMENT", "AUDIO", "DIALOGUE",
    "COSTUME_STATE",
})

MANDATE_KEYS = (
    ("MANDATORY_UNSUPPORTED_ACTION", "BLOCK_DRAFT"),
    ("SEMANTIC_ACTION_COVERAGE", "100_PERCENT_MANDATORY"),
)


def qa_fields_of(package: dict) -> dict:
    """The script's QA fields from a package, or {} when absent.

    The adapter forwards the parsed QA block as
    ``package["v1_qa"]["fields"]``; the ``qa`` key is accepted for
    older/alternate package shapes. Anything else (missing block,
    non-dict fields) yields {} -- no mandate, gate inactive.
    """
    package = package or {}
    for key in ("v1_qa", "qa"):
        block = package.get(key)
        if isinstance(block, dict):
            fields = block.get("fields")
            if isinstance(fields, dict):
                return fields
    return {}


def gate_mandate(qa_fields: dict) -> str | None:
    """The mandate key that activates the gate, or None.

    Exact-value match after stripping and upper-casing: a value of
    ``block_draft`` activates, ``BLOCK`` / ``WARN`` / a typo does
    not. The first matching key in MANDATE_KEYS order wins (both
    keys declaring the mandate is the normal case; the trigger
    reported is MANDATORY_UNSUPPORTED_ACTION).
    """
    fields = qa_fields or {}
    for key, value in MANDATE_KEYS:
        raw = fields.get(key)
        if raw is None:
            continue
        if str(raw).strip().upper() == value:
            return key
    return None


def evaluate_block_draft_gate(qa_fields: dict, unsupported) -> dict:
    """The gate verdict for one compile's unsupported list.

    Returns a plain dict: ``active`` (mandate declared),
    ``trigger`` (mandate key or None), ``blocked`` (active and at
    least one uncovered entry), ``uncovered`` (the blocking
    entries, each {action_id, shot_id, category, directive_text}),
    ``n_unsupported``, ``n_uncovered``, ``n_routed``. ``blocked``
    is False whenever the gate is inactive, however many entries
    are uncovered -- the mandate, not the count, arms the gate.
    """
    trigger = gate_mandate(qa_fields)
    entries = list(unsupported or [])
    uncovered = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        category = str(entry.get("category") or "").strip().upper()
        if category in ROUTED_CATEGORIES:
            continue
        uncovered.append({
            "action_id": entry.get("action_id"),
            "shot_id": entry.get("shot_id")
            or entry.get("source_shot_id"),
            "category": entry.get("category"),
            "directive_text": entry.get("directive_text"),
        })
    return {
        "active": trigger is not None,
        "trigger": trigger,
        "blocked": trigger is not None and bool(uncovered),
        "uncovered": uncovered,
        "n_unsupported": len(entries),
        "n_uncovered": len(uncovered),
        "n_routed": len(entries) - len(uncovered),
    }


def format_block_message(verdict: dict, *, limit: int = 10) -> str:
    """Human-readable block message listing the uncovered entries."""
    uncovered = verdict.get("uncovered") or []
    lines = [
        f"BLOCK_DRAFT mandated by {verdict.get('trigger')}: "
        f"{len(uncovered)} unsupported action(s) with no mapping "
        f"or actor; the draft refuses until every ACTION sentence "
        f"compiles or routes to a declared stage.",
    ]
    for entry in uncovered[:limit]:
        lines.append(
            f"  {entry.get('action_id')}: "
            f"[{entry.get('category')}] "
            f"{entry.get('directive_text')!r}")
    if len(uncovered) > limit:
        lines.append(f"  ... and {len(uncovered) - limit} more")
    return "\n".join(lines)


__all__ = [
    "ROUTED_CATEGORIES",
    "MANDATE_KEYS",
    "qa_fields_of",
    "gate_mandate",
    "evaluate_block_draft_gate",
    "format_block_message",
]
