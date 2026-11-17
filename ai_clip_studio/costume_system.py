"""General costume-variant system (STUDIO SCRIPT V1).

A script declares costume designs as structured data and the engine
consumes them; nothing here names a story or a character.

Data model (all from the script's own CHARACTER fields):
- ``COSTUME_<VARIANT_ID>`` bullet lists declare one variant each.
  Bullets starting with a slot prefix (``HEADWEAR:``, ``ARMOR:``,
  ``ROBE:``, ...) are machine-readable slots; other bullets are
  design notes; ``FORBIDDEN:`` bullets are hard constraints.
- ``COSTUME_ID`` names the character's costume identity.
- ``COSTUME_PALETTE`` carries ``Name #HEX`` colour definitions.
- ``COSTUME_CHANGE`` entries declare state changes: a scene-scoped
  entry takes effect at the scene's first shot, a shot-scoped entry
  takes effect at that shot; either way the state PERSISTS until the
  next change. A costume state never reverts on its own -- an
  undeclared mid-scene revert would be exactly the random costume
  change the QA rules forbid.

This module parses variants, resolves per-shot states, maps variant
slots to drawable art specs through a keyword vocabulary, and
validates continuity. Slots the vocabulary does not cover are
reported as gaps, never silently rendered as something else.
"""
from __future__ import annotations

import re
from typing import Any

# Slot prefixes recognised at the start of a COSTUME_* bullet.
SLOT_PREFIXES = (
    "HEADWEAR", "ARMOR", "ROBE", "INNER", "BELT", "SHOES",
    "ACCESSORY", "WEAPON", "MATERIAL", "VARIATION", "STATE",
    "FORBIDDEN",
)
_SLOT_RE = re.compile(
    r"^(%s)\s*:\s*(.+)$" % "|".join(SLOT_PREFIXES), re.IGNORECASE)

# COSTUME_* keys that are NOT variant declarations: the base costume
# field, the change entries, the scene-mode outfit lists (consumed by
# the existing civilian/military derivation), and the identity /
# palette fields, which get their own keys.
_NON_VARIANT_COSTUME_KEYS = frozenset({
    "COSTUME", "COSTUME_CHANGE", "COSTUME_CIVILIAN", "COSTUME_MILITARY",
    "COSTUME_ADULT", "COSTUME_CHILD", "COSTUME_KING",
    "COSTUME_ID", "COSTUME_PALETTE",
})

_HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")
_PROP_RE = re.compile(r"\b(PROP_\d+)\b")

# Colour words the art mapper recognises, in scan order. Multi-word
# colours come first so "dark blue" wins over "blue".
_COLOR_WORDS = (
    "dark blue", "pale blue", "light blue", "antique gold",
    "golden brown", "dark brown", "gold",
    "crimson", "red", "blue", "silver", "black", "white", "grey",
    "gray", "ochre", "saffron", "ivory", "cream", "brown", "mint",
    "lavender", "peach", "pink", "bronze", "jade", "yellow", "green",
)

# Default hex for each colour word, used when the script's own
# COSTUME_PALETTE does not define the colour. Palette definitions
# always win over this table.
COLOR_WORD_HEX = {
    "dark blue": "#1F3A5F", "pale blue": "#A8C8E8",
    "light blue": "#A8C8E8", "antique gold": "#D4A33D",
    "gold": "#D4A33D", "crimson": "#A92D30", "red": "#A92D30",
    "blue": "#2E5FA3", "silver": "#C0C0C8", "black": "#1A1A1A",
    "white": "#F3F0E8", "grey": "#8A8A8A", "gray": "#8A8A8A",
    "golden brown": "#A66A32", "dark brown": "#493023",
    "ochre": "#CC7722", "saffron": "#F4C430", "ivory": "#FFFFF0",
    "cream": "#E9C99C", "brown": "#493023", "mint": "#98D8B0",
    "lavender": "#B57EDC", "peach": "#FFDAB9", "pink": "#F4A6B8",
    "bronze": "#CD7F32", "jade": "#00A86B", "yellow": "#E8C832",
    "green": "#47BD75",
}


def _as_bullets(value: Any) -> list[str]:
    """A field value as a bullet list: lists pass through, a string
    becomes one bullet, anything else becomes its str form."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    return [text] if text else []


def parse_costume_variant(variant_id: str, value: Any) -> dict:
    """Parse one COSTUME_<ID> field value into a variant record::

        {id, slots: {slot: [texts]}, notes: [...], forbidden: [...]}

    Slot bullets keep their text; FORBIDDEN bullets go to
    ``forbidden`` AND stay visible as a slot for audit. Bullets
    without a recognised prefix are design notes.
    """
    slots: dict[str, list[str]] = {}
    notes: list[str] = []
    forbidden: list[str] = []
    for bullet in _as_bullets(value):
        m = _SLOT_RE.match(bullet)
        if m:
            slot = m.group(1).lower()
            slots.setdefault(slot, []).append(m.group(2).strip())
            if slot == "forbidden":
                forbidden.append(m.group(2).strip())
        else:
            notes.append(bullet)
    return {"id": variant_id, "slots": slots,
            "notes": notes, "forbidden": forbidden}


def collect_costume_variants(fields: dict) -> dict[str, dict]:
    """All COSTUME_<ID> variant declarations in a fields dict, keyed
    by variant id. Matching is case-insensitive on the key; the id
    is the suffix as written (upper-cased for stable lookup)."""
    variants: dict[str, dict] = {}
    if not isinstance(fields, dict):
        return variants
    for key, value in fields.items():
        upper = str(key).strip().upper()
        if upper in _NON_VARIANT_COSTUME_KEYS:
            continue
        if not upper.startswith("COSTUME_"):
            continue
        variant_id = upper[len("COSTUME_"):]
        if variant_id:
            variants[variant_id] = parse_costume_variant(
                variant_id, value)
    return variants


def costume_id_from_fields(fields: dict) -> str | None:
    """The COSTUME_ID value, or None when the script declares none."""
    if not isinstance(fields, dict):
        return None
    for key, value in fields.items():
        if str(key).strip().upper() == "COSTUME_ID":
            text = str(value).strip()
            return text or None
    return None


def costume_palette_from_fields(fields: dict) -> dict:
    """Parse COSTUME_PALETTE ``Name #HEX`` definitions into
    ``{name_lower: "#HEX", "_raw": original text}``. Names are
    lower-cased for lookup; the raw text is kept for audit."""
    palette: dict[str, str] = {}
    raw = ""
    if isinstance(fields, dict):
        for key, value in fields.items():
            if str(key).strip().upper() == "COSTUME_PALETTE":
                raw = "; ".join(_as_bullets(value))
                break
    for part in raw.split(";"):
        m = _HEX_RE.search(part)
        if not m:
            continue
        name = part[:m.start()].strip().strip(",").lower()
        if name:
            palette[name] = "#" + m.group(1).upper()
    palette["_raw"] = raw
    return palette


def resolve_costume_states(costume_changes, scene_shots):
    """Resolve the costume state of every shot.

    ``costume_changes``: entries with ``outfit`` plus either
    ``scene_number`` or ``shot_id`` (parser shape).
    ``scene_shots``: ordered ``[(scene_number, shot_id), ...]``.

    A change takes effect at its position (scene start or named
    shot) and PERSISTS until the next change. Returns
    ``(states, gaps)``: ``states`` maps every shot id to its outfit
    id (or None when no change has taken effect yet), ``gaps``
    lists change entries whose position does not exist in the shot
    order (never a crash: the entry is skipped and reported).
    """
    scene_first: dict[int, int] = {}
    shot_pos: dict[str, int] = {}
    for pos, (scene_no, shot_id) in enumerate(scene_shots):
        shot_pos.setdefault(shot_id, pos)
        scene_first.setdefault(scene_no, pos)
    starts: dict[int, str] = {}
    gaps: list[dict] = []
    for change in costume_changes or []:
        outfit = str(change.get("outfit", "")).strip()
        if change.get("shot_id") is not None:
            pos = shot_pos.get(str(change["shot_id"]))
            if pos is None:
                gaps.append({"change": dict(change),
                             "reason": "shot_not_in_order"})
                continue
            starts[pos] = outfit
        elif change.get("scene_number") is not None:
            try:
                scene_no = int(change["scene_number"])
            except (TypeError, ValueError):
                gaps.append({"change": dict(change),
                             "reason": "bad_scene_number"})
                continue
            pos = scene_first.get(scene_no)
            if pos is None:
                gaps.append({"change": dict(change),
                             "reason": "scene_not_in_order"})
                continue
            starts[pos] = outfit
        else:
            gaps.append({"change": dict(change),
                         "reason": "no_scope"})
    states: dict[str, str | None] = {}
    current: str | None = None
    for pos, (_scene_no, shot_id) in enumerate(scene_shots):
        if pos in starts:
            current = starts[pos]
        states[shot_id] = current
    return states, gaps


def costume_transitions(states, scene_shots):
    """State transitions in shot order: ``[(shot_id, from, to)]``
    for every shot where the state differs from the previous shot's
    (the first shot's initial state is not a transition)."""
    transitions = []
    previous = None
    seen_first = False
    for _scene_no, shot_id in scene_shots:
        state = states.get(shot_id)
        if seen_first and state != previous:
            transitions.append((shot_id, previous, state))
        previous = state
        seen_first = True
    return transitions


def validate_costume_states(states, variants, scene_shots):
    """Continuity validation for one character's resolved states.

    Issues: shots with no state (no change ever took effect),
    states naming undeclared variants, and (by construction check)
    transitions that do not trace to a declared change -- the
    resolver derives states from changes, so any transition IS
    declared; this function reports the transition list for the QA
    record instead of re-deriving it.
    """
    issues: list[dict] = []
    for _scene_no, shot_id in scene_shots:
        state = states.get(shot_id)
        if state is None:
            issues.append({"shot_id": shot_id,
                           "issue": "no_costume_state"})
        elif state not in variants:
            issues.append({"shot_id": shot_id, "outfit": state,
                           "issue": "undeclared_variant"})
    return {"ok": not issues, "issues": issues,
            "transitions": costume_transitions(states, scene_shots)}


# ---------------------------------------------------------------------------
# Slot text -> drawable art spec (keyword vocabulary).
# ---------------------------------------------------------------------------

_HEADWEAR_RULES = (
    ("phoenix crown", "crown_phoenix"),
    ("mian crown", "crown_mian"),
    ("official hat", "hat_official"),
    ("court cap", "hat_official"),
    ("judicial cap", "hat_official"),
    ("topknot", "topknot"),
    ("hair buns", "hair_buns"),
    ("hair bun", "hair_buns"),
    ("ribbon", "hair_ribbons"),
    ("helmet", "helmet"),
    ("tall hat", "hat_tall"),
    ("straw", "straw"),
    ("bowler", "bowler"),
    ("none", "none"),
    ("no hat", "none"),
    ("no crown", "none"),
    ("no headwear", "none"),
    ("shaved head", "none"),
    ("crown", "crown_plain"),
    ("hat", "cap"),
)
_ARMOR_RULES = (
    ("chainmail", "armor_chainmail"),
    ("lamellar", "armor_lamellar"),
    ("plate", "armor_plate"),
    ("leather armor", "armor_leather"),
    ("armor", "armor_generic"),
)
_ROBE_RULES = (
    ("kasaya", "robe_kasaya"),
    ("monastic", "robe_kasaya"),
    ("flowing", "robe_flowing"),
    ("ceremonial", "robe_ceremonial"),
    ("judicial", "robe_judicial"),
    ("dragon robe", "robe_imperial"),
    ("imperial", "robe_imperial"),
    ("taoist", "robe_taoist"),
    ("court robe", "robe_court"),
    ("travel robe", "robe_simple"),
    ("disciple", "robe_simple"),
    ("robe", "robe_simple"),
)
_SHOE_RULES = (
    ("cloud-walking", "shoes_cloud"),
    ("curled toes", "shoes_cloud"),
    ("cloth shoes", "shoes_cloth"),
    ("bare feet", "shoes_none"),
    ("boots", "shoes_boots"),
    ("court shoes", "shoes_court"),
)


def _word_match(text: str, phrase: str) -> bool:
    """Word-boundary phrase match (the codebase's standing
    discipline: substring matching misfires -- "red" inside
    "weathered", "mộ" inside "một"). A trailing plural "s" is
    tolerated ("helmets" matches "helmet")."""
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"s?(?!\w)",
                     text) is not None


def _first_match(text: str, rules) -> str | None:
    for phrase, kind in rules:
        if _word_match(text, phrase):
            return kind
    return None


def _color_words(text: str) -> list[str]:
    """Colour words in TEXT order (first mention first): "Ivory
    robe with pale blue trim" yields ivory before pale blue, so
    the robe's main colour wins over its trim. Vocabulary order
    would mis-order them."""
    found: list[tuple[int, str]] = []
    for word in _COLOR_WORDS:
        match = re.search(r"(?<!\w)" + re.escape(word) + r"s?(?!\w)",
                          text)
        if match:
            found.append((match.start(), word))
    found.sort()
    return [word for _, word in found]


def map_variant_to_art(variant: dict, palette: dict | None = None,
                       base_art: dict | None = None) -> dict:
    """Map a parsed variant record to a drawable art spec::

        {headwear, garment, sash, belt, shoes, colors, weapon_prop,
         weathered, forbidden, gaps}

    Colours resolve per word: the script's COSTUME_PALETTE wins,
    COLOR_WORD_HEX second. ``slot_colors`` carries the first colour
    of each slot (headwear/armor/robe/inner/belt/shoes) for the art
    layer; ``color_hex`` maps every colour word found in the
    variant. ``gaps`` names every slot whose text matched no
    vocabulary entry: the art layer draws nothing for it and the
    gap is reported, never silently substituted. FORBIDDEN
    constraints win over slot text (a variant that forbids crowns
    draws no crown even if a slot mentions one). The FORBIDDEN
    slot itself is constraints, not description: it never feeds
    colour, weapon or kind inference.

    ``base_art`` (variant inheritance): when a variant's text
    references another variant of the same character ("Aged WK05
    armour"), the referenced variant's art spec is the base and
    this variant's own declarations overlay it -- its own specific
    kinds win, generic fallbacks (bare "armour" / "robe" / "hat")
    do not erase the base's specific kinds, its FORBIDDEN
    constraints re-apply after the merge, and ``weathered`` is the
    OR of both. One level only; deeper chains are the caller's
    job (see :func:`resolve_package_costumes`).
    """
    slots = variant.get("slots", {}) or {}
    forbidden_text = " ".join(slots.get("forbidden", [])).lower()
    notes_text = " ".join(variant.get("notes", [])).lower()

    def slot_text(name: str) -> str:
        return " ".join(slots.get(name, [])).lower()

    headwear_text = slot_text("headwear")
    headwear = _first_match(headwear_text, _HEADWEAR_RULES)
    armor = _first_match(slot_text("armor"), _ARMOR_RULES)
    robe = _first_match(slot_text("robe"), _ROBE_RULES)
    shoes = _first_match(slot_text("shoes"), _SHOE_RULES)
    accessory_text = slot_text("accessory")
    belt_text = slot_text("belt")

    sash = None
    if _word_match(accessory_text, "sash") \
            or _word_match(notes_text, "sash"):
        sash_colors = _color_words(accessory_text + " " + notes_text)
        sash = {"kind": "sash",
                "color": sash_colors[0] if sash_colors else None}
    belt = bool(belt_text)
    belt_color = (_color_words(belt_text) or [None])[0] if belt else None

    if armor:
        garment = armor
    elif robe:
        garment = robe
    elif sash:
        garment = "sash_only"
    else:
        garment = "none"

    # Inference text excludes the FORBIDDEN slot: "no bright gold"
    # must not make the variant gold, and "no PROP_004" must not
    # attach the prop.
    all_text = " ".join(
        t for name, texts in slots.items() if name != "forbidden"
        for t in texts).lower()
    colors = _color_words(all_text)
    resolved: dict[str, str | None] = {}
    if palette:
        for word in colors:
            resolved[word] = palette.get(word)
    for word in colors:
        if resolved.get(word) is None:
            resolved[word] = COLOR_WORD_HEX.get(word)
    # Per-slot colours: the first colour word of each slot's text,
    # resolved the same way (palette wins, word table second).
    # The FORBIDDEN slot carries constraints, not colours.
    slot_colors: dict[str, str | None] = {}
    for slot_name, texts in slots.items():
        if slot_name == "forbidden":
            continue
        words = _color_words(" ".join(texts).lower())
        if words:
            word = words[0]
            slot_colors[slot_name] = (
                (palette or {}).get(word) or COLOR_WORD_HEX.get(word))
    weapon_prop = None
    for text in slots.get("weapon", []):
        m = _PROP_RE.search(str(text))
        if m:
            weapon_prop = m.group(1)
            break
    weathered = _word_match(all_text, "weathered") \
        or _word_match(all_text, "aged")

    # FORBIDDEN wins over slot text: the exact failures the QA rules
    # name (floating crown, armour that should not be there, a sash
    # that should not be there) must be impossible by construction.
    # "No crown" cancels crown kinds only -- a topknot is not a
    # crown; "no headwear" cancels everything.
    if ("no crown" in forbidden_text
            and headwear in _CROWN_KINDS) \
            or "no headwear" in forbidden_text:
        headwear = "none"
    if "no armor" in forbidden_text and garment.startswith("armor"):
        garment = "none"
    if "no sash" in forbidden_text:
        sash = None
        if garment == "sash_only":
            garment = "none"

    gaps: list[dict] = []
    if headwear_text and headwear is None:
        gaps.append({"slot": "headwear", "text": headwear_text,
                     "reason": "no_art_vocabulary"})
    if slot_text("armor") and armor is None:
        gaps.append({"slot": "armor", "text": slot_text("armor"),
                     "reason": "no_art_vocabulary"})
    if slot_text("robe") and robe is None:
        gaps.append({"slot": "robe", "text": slot_text("robe"),
                     "reason": "no_art_vocabulary"})
    if slot_text("shoes") and shoes is None:
        gaps.append({"slot": "shoes", "text": slot_text("shoes"),
                     "reason": "no_art_vocabulary"})

    spec = {
        "variant_id": variant.get("id"),
        "headwear": headwear,
        "garment": garment,
        "sash": sash,
        "belt": belt,
        "belt_color": belt_color,
        "shoes": shoes,
        "colors": colors,
        "color_hex": resolved,
        "slot_colors": slot_colors,
        "weapon_prop": weapon_prop,
        "weathered": weathered,
        "forbidden": list(variant.get("forbidden", [])),
        "gaps": gaps,
    }
    if base_art:
        spec = _merge_base_art(spec, base_art, forbidden_text)
    return spec


_GENERIC_GARMENTS = {"armor_generic", "robe_simple"}
_GENERIC_HEADWEAR = {"crown_plain", "cap"}
_CROWN_KINDS = {"crown_phoenix", "crown_mian", "crown_plain"}


def _merge_base_art(spec: dict, base: dict, forbidden_text: str) -> dict:
    """Overlay a variant's own art spec on a referenced variant's
    spec. The own spec's specific kinds win; its generic fallbacks
    and absences inherit the base; its FORBIDDEN constraints
    re-apply after the merge; colours merge per slot with the own
    spec winning; weathered is the OR of both."""
    merged = dict(spec)
    own_headwear = spec["headwear"]
    if own_headwear is None or (own_headwear in _GENERIC_HEADWEAR
                                and base.get("headwear") not in
                                (None, "none", *_GENERIC_HEADWEAR)):
        merged["headwear"] = base.get("headwear")
    own_garment = spec["garment"]
    if own_garment in ("none", *_GENERIC_GARMENTS) \
            and base.get("garment") not in (
                None, "none", *_GENERIC_GARMENTS):
        merged["garment"] = base.get("garment")
    if spec["sash"] is None:
        merged["sash"] = base.get("sash")
    if not spec["belt"]:
        merged["belt"] = base.get("belt", False)
        merged["belt_color"] = base.get("belt_color")
    if spec["shoes"] is None:
        merged["shoes"] = base.get("shoes")
    if spec["weapon_prop"] is None:
        merged["weapon_prop"] = base.get("weapon_prop")
    merged["weathered"] = bool(spec["weathered"]
                               or base.get("weathered"))
    merged_colors = list(spec["colors"])
    for word in base.get("colors") or []:
        if word not in merged_colors:
            merged_colors.append(word)
    merged["colors"] = merged_colors
    merged_hex = dict(base.get("color_hex") or {})
    merged_hex.update(spec["color_hex"])
    merged["color_hex"] = merged_hex
    merged_slots = dict(base.get("slot_colors") or {})
    merged_slots.update(spec["slot_colors"])
    merged["slot_colors"] = merged_slots
    merged["forbidden"] = list(spec["forbidden"]) + list(
        base.get("forbidden") or [])
    # The own variant's FORBIDDEN constraints re-apply after the
    # merge: inheriting a crown and forbidding crowns draws none.
    # "No crown" cancels crown kinds only, never a topknot.
    if ("no crown" in forbidden_text
            and merged["headwear"] in _CROWN_KINDS) \
            or "no headwear" in forbidden_text:
        merged["headwear"] = "none"
    if "no armor" in forbidden_text \
            and str(merged["garment"]).startswith("armor"):
        merged["garment"] = "none"
    if "no sash" in forbidden_text:
        merged["sash"] = None
        if merged["garment"] == "sash_only":
            merged["garment"] = "none"
    return merged


def costume_kwargs_for_art(art: dict) -> dict:
    """An art spec (from :func:`map_variant_to_art`) -> Stickman
    kwargs for the character-art layer. Only keys the art spec
    actually determines are returned: a variant with no headwear
    slot leaves the character's own hat alone, and a variant with
    no garment leaves the costume alone. Colours come from the
    spec's resolved hexes (palette wins, word table second).
    ``costume_color`` is the armour / robe colour; ``costume_trim``
    is the first distinct colour after it (an accent, e.g. the
    phoenix wings' red against gold armour).
    """
    art = art or {}
    slot_colors = art.get("slot_colors") or {}
    color_hex = art.get("color_hex") or {}
    kwargs: dict = {}
    headwear = art.get("headwear")
    if headwear:
        kwargs["hat"] = headwear
        hat_color = slot_colors.get("headwear")
        if hat_color:
            kwargs["hat_color"] = hat_color
    garment = art.get("garment")
    if garment:
        kwargs["costume"] = garment
    primary = (slot_colors.get("armor") or slot_colors.get("robe")
               or slot_colors.get("material"))
    if primary:
        kwargs["costume_color"] = primary
    if garment in (None, "none") and slot_colors.get("material"):
        # A garment-less variant (fur, bare skin): the material
        # colour is the body colour, not a garment colour.
        kwargs["suit"] = slot_colors["material"]
    trim = None
    for word in art.get("colors") or []:
        hex_value = color_hex.get(word)
        if hex_value and hex_value != primary:
            trim = hex_value
            break
    if trim:
        kwargs["costume_trim"] = trim
    inner = slot_colors.get("inner")
    if inner:
        kwargs["costume_inner"] = inner
    sash = art.get("sash") or {}
    if sash.get("present") and sash.get("color"):
        sash_hex = (color_hex.get(sash["color"])
                    or COLOR_WORD_HEX.get(sash["color"]))
        if sash_hex:
            kwargs["sash_color"] = sash_hex
    belt = slot_colors.get("belt")
    if belt:
        kwargs["belt_color"] = belt
    shoes = art.get("shoes")
    if shoes:
        kwargs["shoes"] = shoes
        shoe_color = slot_colors.get("shoes") or trim
        if shoe_color:
            kwargs["shoes_color"] = shoe_color
    if art.get("weathered"):
        kwargs["weathered"] = True
    return kwargs


_SCENE_ID_RE = re.compile(r"^SC(\d+)_", re.IGNORECASE)


def _directive_scene(directive: dict) -> int | None:
    scene = directive.get("scene", directive.get("scene_number"))
    if isinstance(scene, int):
        return scene
    if isinstance(scene, str) and scene.isdigit():
        return int(scene)
    match = _SCENE_ID_RE.match(str(directive.get("shot_id") or ""))
    if match:
        return int(match.group(1))
    return None


def resolve_package_costumes(package: dict) -> dict:
    """Resolve every package character's costume states over the
    shot-directive order and map each state to an art spec.

    Returns ``{"by_name": {name: {shot_id: art_spec}}, "states":
    {name: {shot_id: variant_id}}, "transitions": {name: [...]},
    "gaps": [...]}``. Characters without ``costume_variants``
    contribute nothing; packages without shot directives resolve
    nothing. Gaps cover unresolvable change positions, missing
    states, undeclared variants and unmapped art slots -- the
    caller records them, never silently drops them. Pure and
    deterministic: the planner and the job report call the same
    function on the same package.
    """
    directives = [d for d in (package.get("shot_directives") or [])
                  if isinstance(d, dict) and d.get("shot_id")]
    order = [(_directive_scene(d), str(d["shot_id"]))
             for d in directives]
    by_name: dict[str, dict] = {}
    states_out: dict[str, dict] = {}
    transitions_out: dict[str, list] = {}
    gaps: list[dict] = []
    for char in package.get("characters", []) or []:
        if not isinstance(char, dict):
            continue
        variants = char.get("costume_variants") or {}
        if not variants:
            continue
        name = str(char.get("name", char.get("id", "")))
        changes = char.get("costume_changes") or []
        palette = char.get("costume_palette") or {}
        if not changes and len(variants) == 1:
            # One declared costume, no changes: the character wears
            # it for the whole video. Reporting a "missing state"
            # for every shot would be noise, not signal.
            only_id = next(iter(variants))
            states = {shot_id: only_id for _, shot_id in order}
            report = {"ok": True, "issues": [], "transitions": []}
            resolve_gaps: list[dict] = []
        else:
            states, resolve_gaps = resolve_costume_states(
                changes, order)
            report = validate_costume_states(states, variants, order)
        for gap in resolve_gaps:
            gaps.append({"character": name, **gap})
        for issue in report["issues"]:
            gaps.append({"character": name, **issue})
        transitions_out[name] = [
            {"shot_id": sid, "from": frm, "to": to}
            for sid, frm, to in report["transitions"]]
        states_out[name] = dict(states)
        # Variant inheritance: map every variant once without a
        # base, then re-map the variants whose text references
        # another variant of the same character ("Aged WK05
        # armour") with the referenced spec as base. One level.
        plain_art = {vid: map_variant_to_art(var, palette)
                     for vid, var in variants.items()}
        art_by_variant: dict[str, dict] = {}
        for vid, var in variants.items():
            ref = _referenced_variant(var, variants, vid)
            if ref is not None:
                art_by_variant[vid] = map_variant_to_art(
                    var, palette, base_art=plain_art[ref])
            else:
                art_by_variant[vid] = plain_art[vid]
        art_by_shot: dict[str, dict] = {}
        seen_art_gaps: set = set()
        for shot_id, variant_id in states.items():
            if variant_id is None:
                continue
            art = art_by_variant.get(variant_id)
            if art is None:
                continue
            art_by_shot[shot_id] = art
            for gap in art["gaps"]:
                # One record per (variant, slot): the same unmapped
                # slot on 54 shots is one vocabulary hole, not 54.
                key = (variant_id, gap.get("slot"), gap.get("text"))
                if key in seen_art_gaps:
                    continue
                seen_art_gaps.add(key)
                gaps.append({"character": name, "shot_id": shot_id,
                             "variant": variant_id, "issue": "art_gap",
                             **gap})
        by_name[name] = art_by_shot
    return {"by_name": by_name, "states": states_out,
            "transitions": transitions_out, "gaps": gaps}


def _referenced_variant(variant: dict, variants: dict,
                        own_id: str) -> str | None:
    """The other variant id this variant's slot text references
    ("Aged WK05 armour"), or None. Word-boundary match, self
    excluded, first id in declaration order wins."""
    text = " ".join(
        t for texts in (variant.get("slots") or {}).values()
        for t in texts).lower()
    for vid in variants:
        if vid == own_id:
            continue
        if _word_match(text, str(vid).lower()):
            return vid
    return None
