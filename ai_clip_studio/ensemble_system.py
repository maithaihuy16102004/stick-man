"""Ensemble / crowd staging: one declared group renders as MANY varied bodies.

A script declares a crowd as ONE character ("Bầy khỉ", "Thiên binh",
"Cyclopes", a "Background extras" group) with collective language in its
general fields (BODY_TYPE / SPECIES / AGE / NAME / ROLE /
DISTINCTIVE_FEATURES / costume variation notes / COUNT). The old
renderer staged exactly one body for that declaration -- a monkey troop
read as one monkey. This module derives, from the declaration DATA
alone, whether a character is an ensemble, how many bodies it stages,
and how those bodies vary (age class, stature, build, suit tone, hair
tone, gaze/blink phase) and where they stand (a deterministic wedge
behind the lead, or a side-by-side pair).

No script text, character name, or shot id appears in any decision:
markers are generic collective/variety words (English + Vietnamese),
counts come from the COUNT field or the shot scale, and every varying
value is a deterministic function of (character id, shot index, member
index) so frames are stable within a shot and reproducible across runs.

The lead body keeps the declaration's own art exactly (template,
costume variant, expression). Satellites vary around it: they are never
clones (the script's own "no identical faces / no cloned models" rule,
generalised), and they idle with phase-offset life (their own gaze and
blink seeds) while the lead carries the group's compiled events.
"""

from __future__ import annotations

import colorsys
import math
import re
import unicodedata
import zlib

# ---------------------------------------------------------------------------
# Text helpers (self-contained: no package imports, no import cycles)
# ---------------------------------------------------------------------------

_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "with", "by",
    "va", "cua", "cac", "nhung", "la", "de", "cho", "voi", "tu", "tren",
})


def fold_text(text: str) -> str:
    """Lowercase + diacritic-folded text (đ -> d, tones stripped)."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", str(text).lower())
    folded = "".join(ch for ch in decomposed
                     if unicodedata.category(ch) != "Mn")
    return folded.replace("đ", "d")


def _matches(folded: str, marker: str) -> bool:
    """Whole-word/phrase match on folded text (no substring hits)."""
    return re.search(r"(?<![a-z0-9])" + re.escape(fold_text(marker))
                     + r"(?![a-z0-9])", folded) is not None


def _has_collective_noun(fields: dict) -> bool:
    """A collective noun phrase in ONE structured field.

    "dan"/"bay" (đàn/bầy) count only as "dan <word>" / "bay <word>"
    inside a single NAME / BODY_TYPE / SPECIES field ("dan khi" = a
    troop of monkeys). A bare name ("Dan") or a joined field
    boundary ("Dan" + ROLE) never counts, and "doan" is excluded
    outright: it is also a Vietnamese surname.
    """
    pattern = re.compile(r"(?<![a-z0-9])(dan|bay) [a-z]+")
    for key in ("NAME", "BODY_TYPE", "SPECIES"):
        if pattern.search(fold_text(_field_text(fields, key))):
            return True
    return False


# ---------------------------------------------------------------------------
# Markers
# ---------------------------------------------------------------------------

# Collective nouns. In STRUCTURED fields (NAME / ROLE / BODY_TYPE /
# SPECIES / AGE) these are declarations, so the bare words count.
# "dan"/"bay" (đàn/bầy) are NOT in this list: they need the
# per-field phrase rule in _has_collective_noun (a bare "Dan" is a
# name, and "doan" is a surname -- both excluded outright).
_STRUCTURED_MARKERS = (
    "ensemble", "troop", "crowd", "chorus", "platoon", "gathering",
    "flock", "swarm", "multitude", "horde", "legion", "throng",
    "quan chung", "dam dong",
)
# Free-text fields (appearance / costume / distinctive features /
# capabilities / traits): only unambiguous collective language counts.
_FREE_TEXT_MARKERS = (
    "ensemble", "troop", "crowd", "quan chung", "dam dong",
    "mixed ages", "age variation", "varied heights", "varied by age",
    "varied by individual", "no identical", "no cloned",
    "different face", "different fur",
)
# Plural-body nouns: meaningful only where bodies are described
# (BODY_TYPE / DISTINCTIVE_FEATURES).
_BODY_PLURAL_MARKERS = ("bodies", "silhouettes", "figures")
# A pair is an ensemble of exactly two, staged side by side. Checked
# on structured + body + CONSTRAINT text only: "cap" (a hat) and
# "twin" (twin blades) in costume text must never declare a pair.
# CONSTRAINT text joins the pair scan ONLY (never the ensemble
# scans): "Render two distinct characters" declares a pair, while
# "No crowd scenes" in a CONSTRAINT must never declare a crowd.
_PAIR_MARKERS = (
    "pair", "cap doi", "song sinh", "dual", "two figures",
    "two contrasting", "two distinct", "twin",
)
# "Background extras" groups are crowds by role definition.
_EXTRA_ROLES = ("background extras", "background extra", "extras",
                "quan chung")

# Age-class words, in the order classes cycle (elder first: the elder
# is the visually distinct anchor of a mixed-age group). "gia"/"lao"
# are deliberately absent: folded, they also match "gia đình"
# (family) and "lao động" (labour). "young" never counts inside
# "young adult" (see ensemble_age_classes).
_AGE_CLASS_WORDS = (
    ("elder", ("elder", "elderly", "aged", "old", "cao tuoi")),
    ("child", ("child", "children", "kid", "young", "tre", "nho",
               "con nit", "thieu nhi")),
    ("adult", ("adult", "grown", "truong thanh", "nguoi lon")),
)

_STRUCTURED_KEYS = ("NAME", "ROLE", "BODY_TYPE", "SPECIES", "AGE")
_FREE_TEXT_KEYS = ("APPEARANCE", "DISTINCTIVE_FEATURES", "COSTUME",
                   "ANIMATION_CAPABILITIES", "ANIMATION", "TRAITS",
                   "DESCRIPTION")
_BODY_KEYS = ("BODY_TYPE", "DISTINCTIVE_FEATURES")

# Counts. "Adaptive" (the format's own COUNT value for extras groups)
# scales with the shot: a wide shot shows the crowd, a close-up keeps
# the lead plus edge shoulders, an insert shows the lead alone.
_ADAPTIVE_COUNTS = {
    "wide": 7, "establishing": 7, "long_shot": 7, "extreme_wide": 7,
    "medium": 5, "medium_close_up": 5, "reaction": 5,
    "over_the_shoulder": 5, "shot_reverse_shot": 5,
    "close_up": 3, "medium_shot": 5,
}
_SUPPRESSED_SHOT_TYPES = frozenset({
    "extreme_close_up", "object_insert", "graphic_insert",
})
_MIN_ENSEMBLE = 3
_MAX_BODIES = 9

# Satellite wedge: (dx, dz) relative to the lead, alternating flanks,
# every row behind the lead plane so the lead stays foremost.
_WEDGE_OFFSETS = (
    (-0.95, -0.35), (0.95, -0.35),
    (-1.75, -0.65), (1.75, -0.65),
    (-0.45, -0.75), (0.45, -0.75),
    (-2.50, -0.95), (2.50, -0.95),
)
_PAIR_OFFSET = (0.95, 0.0)
# Close framings tighten the wedge so satellites read as edge
# shoulders instead of a second row of subjects.
_CLOSE_DX_SCALE = 0.7

# Fallback suit tones when the declaration names no jacket colour:
# muted generic tones, cycled deterministically (never a story colour).
_FALLBACK_SUITS = (
    "#7a6a58", "#5d6b73", "#6b5d4f", "#746a7a", "#67755a", "#7d6b5e",
    "#5f6e64", "#75624f", "#68707e",
)

_BODY_VARIANTS = ("slim", "standard", "sturdy")


# ---------------------------------------------------------------------------
# Field access
# ---------------------------------------------------------------------------

def _field_text(fields: dict, key: str) -> str:
    value = fields.get(key)
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.extend(str(v) for v in item.values())
            else:
                parts.append(str(item))
        return " ".join(parts)
    if isinstance(value, dict):
        return " ".join(str(v) for v in value.values())
    return str(value)


def _declared_fields(char: dict, v1_entry: dict | None) -> dict:
    """The character's verbatim script fields, from either source.

    The package char dict carries the parsed single-value attrs;
    the v1_characters entry carries the verbatim FIELDS block
    (BODY_TYPE / SPECIES / AGE / DISTINCTIVE_FEATURES / COUNT).
    Either may be absent (legacy packages); the scan degrades to
    whichever source exists, never to invented data.
    """
    fields: dict = {}
    if isinstance(v1_entry, dict):
        raw = v1_entry.get("fields")
        if isinstance(raw, dict):
            fields.update(raw)
    for key, attr in (("NAME", "name"), ("ROLE", "role"),
                      ("SPECIES", "species"), ("AGE", "age")):
        if key not in fields and char.get(attr):
            fields[key] = char.get(attr)
    if "COSTUME" not in fields and char.get("costume_text"):
        fields["COSTUME"] = char.get("costume_text")
    if "APPEARANCE" not in fields and char.get("appearance"):
        fields["APPEARANCE"] = char.get("appearance")
    return fields


def _scan_texts(char: dict, v1_entry: dict | None) -> dict[str, str]:
    fields = _declared_fields(char, v1_entry)
    structured = " ".join(_field_text(fields, k) for k in _STRUCTURED_KEYS)
    free = " ".join(_field_text(fields, k) for k in _FREE_TEXT_KEYS)
    traits = char.get("traits")
    if isinstance(traits, (list, tuple)):
        free += " " + " ".join(str(t) for t in traits)
    elif isinstance(traits, str):
        free += " " + traits
    if char.get("description"):
        free += " " + str(char["description"])
    body = " ".join(_field_text(fields, k) for k in _BODY_KEYS)
    constraint = _field_text(fields, "CONSTRAINT")
    # Costume-variant slots (VARIATION / MATERIAL) are free text too:
    # "Elder, adult and child silhouettes" lives there for the troop.
    variants = char.get("costume_variants")
    if isinstance(variants, dict):
        for variant in variants.values():
            if not isinstance(variant, dict):
                continue
            for slot_values in (variant.get("slots") or {}).values():
                free += " " + _field_text({"v": slot_values}, "v")
    return {
        "structured": fold_text(structured),
        "free": fold_text(free),
        "body": fold_text(body),
        "constraint": fold_text(constraint),
        "all": fold_text(structured + " " + free),
    }


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

def is_extra_group(char: dict, v1_entry: dict | None = None) -> bool:
    """True when the declaration is a background-extras group."""
    if char.get("is_extra"):
        return True
    fields = _declared_fields(char, v1_entry)
    role = fold_text(_field_text(fields, "ROLE"))
    return any(marker in role for marker in _EXTRA_ROLES)


def ensemble_kind(char: dict, v1_entry: dict | None = None) -> str | None:
    """``"pair"`` / ``"ensemble"`` / None, from declaration data only."""
    texts = _scan_texts(char, v1_entry)
    structured, free, body = (
        texts["structured"], texts["free"], texts["body"])
    if is_extra_group(char, v1_entry):
        return "ensemble"
    pair_text = structured + " " + body + " " + texts["constraint"]
    if any(_matches(pair_text, m) for m in _PAIR_MARKERS):
        return "pair"
    if any(_matches(structured, m) for m in _STRUCTURED_MARKERS):
        return "ensemble"
    if _has_collective_noun(_declared_fields(char, v1_entry)):
        return "ensemble"
    if any(_matches(free, m) for m in _FREE_TEXT_MARKERS):
        return "ensemble"
    if any(_matches(body, m) for m in _BODY_PLURAL_MARKERS):
        return "ensemble"
    return None


def is_ensemble(char: dict, v1_entry: dict | None = None) -> bool:
    return ensemble_kind(char, v1_entry) is not None


# ---------------------------------------------------------------------------
# Count
# ---------------------------------------------------------------------------

def _declared_count(char: dict, v1_entry: dict | None) -> int | None:
    """An explicit numeric COUNT field, clamped, or None."""
    fields = _declared_fields(char, v1_entry)
    raw = _field_text(fields, "COUNT").strip()
    if not raw:
        return None
    match = re.search(r"\d+", raw)
    if not match:
        return None
    try:
        return max(1, min(_MAX_BODIES, int(match.group(0))))
    except ValueError:
        return None


def ensemble_count(char: dict, v1_entry: dict | None,
                   shot_type: str) -> int:
    """Total bodies (lead + satellites) for this shot."""
    kind = ensemble_kind(char, v1_entry)
    if kind is None:
        return 1
    if kind == "pair":
        return 2
    declared = _declared_count(char, v1_entry)
    if declared is not None:
        return declared
    if shot_type in _SUPPRESSED_SHOT_TYPES:
        return 1
    count = _ADAPTIVE_COUNTS.get(shot_type, 5)
    classes = ensemble_age_classes(char, v1_entry)
    if len(classes) > 1:
        # One body per named age class, at minimum: a group whose
        # script names elder + adult + child stages all three.
        count = max(count, len(classes))
    return max(_MIN_ENSEMBLE, min(_MAX_BODIES, count))


def ensemble_age_classes(char: dict,
                         v1_entry: dict | None) -> list[str]:
    """Age classes named in the declaration, in cycle order."""
    texts = _scan_texts(char, v1_entry)
    haystack = texts["all"]
    young_adult = _matches(haystack, "young adult")
    classes = []
    for key, words in _AGE_CLASS_WORDS:
        for word in words:
            if word == "young" and young_adult:
                continue
            if _matches(haystack, word):
                classes.append(key)
                break
    return classes or ["adult"]


# ---------------------------------------------------------------------------
# Colour variation
# ---------------------------------------------------------------------------

def shift_hex_color(hex_color: str, hue_delta: float,
                    light_delta: float) -> str | None:
    """Shift a #rrggbb colour in HSL; None when unparseable."""
    if not isinstance(hex_color, str):
        return None
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", hex_color.strip())
    if not match:
        return None
    value = int(match.group(1), 16)
    r, g, b = (value >> 16) & 255, (value >> 8) & 255, value & 255
    h, lightness, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    h = (h + hue_delta) % 1.0
    lightness = min(0.85, max(0.15, lightness + light_delta))
    r2, g2, b2 = colorsys.hls_to_rgb(h, lightness, s)
    return "#{:02x}{:02x}{:02x}".format(int(round(r2 * 255)),
                                        int(round(g2 * 255)),
                                        int(round(b2 * 255)))


# ---------------------------------------------------------------------------
# Member specs
# ---------------------------------------------------------------------------

def _seed(char_id: str, shot_index, member_index: int) -> int:
    return zlib.crc32(
        f"ensemble:{char_id}:{shot_index}:{member_index}".encode("utf-8")) \
        & 0x7FFFFFFF


def _unit(seed_value: int, salt: str) -> float:
    """Deterministic [0, 1) from (seed, salt)."""
    mixed = zlib.crc32(f"{seed_value}:{salt}".encode("utf-8"))
    return (mixed % 10000) / 10000.0


def _member_template(age_class: str, gender: str, seed_value: int) -> str:
    if age_class == "elder":
        return "elderly"
    if age_class == "child":
        return "child"
    folded_gender = fold_text(str(gender or ""))
    if "female" in folded_gender or folded_gender in ("nu", "f"):
        return "female"
    if "male" in folded_gender or folded_gender in ("nam", "m"):
        return "male"
    # Mixed / unspecified gender: alternate deterministically.
    return "female" if _unit(seed_value, "gender") < 0.5 else "male"


def ensemble_member_specs(char: dict, v1_entry: dict | None,
                          shot_type: str, shot_index,
                          lead_x: float, lead_z: float) -> list[dict]:
    """One spec per satellite body (the lead is NOT included).

    Each spec carries the satellite's world offset, its varied art
    overrides (template / stature / build / suit / hair tone), and
    its own gaze/blink seed. Pure and deterministic: the same
    inputs always yield the same bodies.
    """
    count = ensemble_count(char, v1_entry, shot_type)
    if count <= 1:
        return []
    kind = ensemble_kind(char, v1_entry)
    char_id = str(char.get("id") or char.get("identity_id")
                  or char.get("name") or "ensemble")
    classes = ensemble_age_classes(char, v1_entry)
    gender = str(char.get("gender") or "")
    base_suit = char.get("jacket_color")
    base_hair = char.get("hair_color")
    base_stature = 1.0
    try:
        base_stature = float(char.get("stature") or 1.0)
    except (TypeError, ValueError):
        base_stature = 1.0
    tight = shot_type in ("close_up", "medium_close_up")
    specs = []
    for member in range(count - 1):
        seed_value = _seed(char_id, shot_index, member)
        if kind == "pair":
            dx, dz = _PAIR_OFFSET
        else:
            dx, dz = _WEDGE_OFFSETS[member % len(_WEDGE_OFFSETS)]
            dx += (_unit(seed_value, "jx") - 0.5) * 0.24
            dz += (_unit(seed_value, "jz") - 0.5) * 0.16
            if tight:
                dx *= _CLOSE_DX_SCALE
        age_class = classes[member % len(classes)]
        template = _member_template(age_class, gender, seed_value)
        if age_class == "elder":
            stature = 0.92 + 0.08 * _unit(seed_value, "stature")
        elif age_class == "child":
            stature = 0.95 + 0.10 * _unit(seed_value, "stature")
        else:
            stature = 0.88 + 0.24 * _unit(seed_value, "stature")
        stature = round(base_stature * stature, 3)
        body = _BODY_VARIANTS[int(_unit(seed_value, "body") * 3) % 3]
        hue_delta = (_unit(seed_value, "hue") - 0.5) * 0.06
        light_delta = (_unit(seed_value, "light") - 0.5) * 0.16
        suit = shift_hex_color(base_suit, hue_delta, light_delta) \
            if base_suit else None
        if suit is None:
            suit = _FALLBACK_SUITS[
                int(_unit(seed_value, "suit") * len(_FALLBACK_SUITS))
                % len(_FALLBACK_SUITS)]
        hair = shift_hex_color(base_hair, hue_delta, light_delta) \
            if base_hair else None
        specs.append({
            "index": member,
            "x": lead_x + dx,
            "z": lead_z + dz,
            "template": template,
            "stature": stature,
            "body_variant": body,
            "suit": suit,
            "hair_color": hair,
            "age_class": age_class,
            "gaze_seed": seed_value,
        })
    return specs


def satellite_key(lead_name: str, member_index: int) -> str:
    """The renderer's per-shot key for a satellite body."""
    return f"{lead_name} [ens {member_index + 1}]"


# ---------------------------------------------------------------------------
# Extras-group staging
# ---------------------------------------------------------------------------

def extras_group_key(entry: dict) -> str:
    """The renderer's key for an extras group: its name, else its id."""
    name = str(entry.get("name") or "").strip()
    if name:
        return name
    return str(entry.get("identity_id") or entry.get("id") or "extras")


def extras_group_char(entry: dict) -> dict:
    """A package-style char dict for an extras-group lead body.

    Extras entries carry the raw declaration (role / costume /
    animation bullets / fields), not render traits. The synthetic
    dict exposes exactly the fields the generic character mapping
    reads (name / description / costume_text / traits / gender /
    species / fields passthrough); template, build and colours
    follow the same generic inference as every other character.
    """
    fields = entry.get("fields") if isinstance(
        entry.get("fields"), dict) else {}
    costume = _field_text(fields, "COSTUME") or str(
        entry.get("costume") or "")
    animation = _field_text(fields, "ANIMATION")
    description = " ".join(
        p for p in (str(entry.get("role") or ""),
                    str(entry.get("appearance") or ""),
                    costume, animation) if p).strip()
    char = {
        "name": extras_group_key(entry),
        "id": str(entry.get("identity_id") or entry.get("id") or ""),
        "identity_id": str(entry.get("identity_id")
                           or entry.get("id") or ""),
        "description": description,
        "role": str(entry.get("role") or ""),
        "appearance": str(entry.get("appearance") or ""),
        "costume_text": costume,
        "traits": list(entry.get("traits") or []),
        "gender": _field_text(fields, "GENDER"),
        "species": _field_text(fields, "SPECIES"),
        "is_extra": True,
    }
    return char
