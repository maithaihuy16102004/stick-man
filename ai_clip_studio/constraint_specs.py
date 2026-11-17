"""Structured specs parsed from CONSTRAINT bullets (general).

CONSTRAINT bullets are free-form production notes attached to shots,
characters and locations. Most stay human-readable metadata. A few
carry machine-readable directives the pipeline must honor:

* crawl pop-up specs (QUERY / CAPTION / POPUP_DURATION / skip and
  commercial-only rules / no-popup and reference-only markers),
* OPTIONAL_MEME slots (max duration, fallback caption, crawl query),
* per-shot and per-character meme vetoes,
* inscription declarations (text, texture storage, same-as links),
* LOCATION FORBIDDEN image bans (hard vetoes in crawl gating).

This module interprets those forms WITHOUT inventing content: a
bullet that matches no known form is ignored here (it remains
verbatim metadata in ``fields['CONSTRAINT']``). Every function is
pure over bullet strings, so the same interpreter serves the
parser tests, the adapter, and any future producer. Stdlib only,
no package imports (importable from the crawl layer without
cycles), mirroring :mod:`meme_crawl_policy`.
"""

from __future__ import annotations

import re
import unicodedata

__all__ = [
    "bullet_list",
    "popup_spec",
    "meme_slot",
    "meme_vetoed",
    "character_meme_veto",
    "inscription_spec",
    "forbidden_image_bans",
    "title_matches_ban",
    "parse_duration_seconds",
]


# ---------------------------------------------------------------------------
# Text helpers (local fold: this module must not import package code)
# ---------------------------------------------------------------------------

_STOPWORDS = frozenset({
    # English function words.
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "and",
    "or", "with", "by", "from", "as", "is", "are", "was", "were",
    # Vietnamese function words (folded forms).
    "cua", "va", "o", "tai", "tren", "duoi", "trong", "voi", "cho",
    "la", "cac", "mot", "nhung", "de", "ve", "tu", "den", "khi",
})


def _fold(text: str) -> str:
    """Lowercase + diacritic-stripped form for matching."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    stripped = "".join(
        ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def _content_tokens(text: str) -> frozenset:
    """Folded content words (stopwords removed)."""
    words = re.findall(r"[a-z0-9]+", _fold(text))
    return frozenset(w for w in words if w not in _STOPWORDS)


def _strip_period(text: str) -> str:
    """Strip ONE trailing sentence period (values, not content)."""
    text = str(text or "").strip()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def bullet_list(value) -> list:
    """Normalize a fields['CONSTRAINT'] value to bullet strings.

    The parser stores bullet lists as lists and inline values as a
    single string; both forms feed the same interpreters.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    return [text] if text else []


def parse_duration_seconds(text: str):
    """Parse ``2s`` / ``1.2s`` / ``2 seconds`` / ``500ms`` -> seconds.

    Returns None when the text carries no parseable duration; the
    caller treats that as "no explicit duration", never an error.
    """
    if text is None:
        return None
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|sec|seconds?)\b",
        str(text), re.IGNORECASE)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    if match.group(2).lower().startswith("ms"):
        value /= 1000.0
    return value if value > 0 else None


# ---------------------------------------------------------------------------
# Crawl pop-up specs
# ---------------------------------------------------------------------------

_QUERY_RE = re.compile(
    r"^(?:optional\s+crawl\s+)?query\s*:\s*(.+)$", re.IGNORECASE)
_QUERY_ZH_RE = re.compile(r"^query_zh\s*:\s*(.+)$", re.IGNORECASE)
_CAPTION_RE = re.compile(r"^caption\s*:\s*(.+)$", re.IGNORECASE)
_PURPOSE_RE = re.compile(r"^purpose\s*:\s*(.+)$", re.IGNORECASE)
_POPUP_DURATION_RE = re.compile(
    r"^popup_duration\s*:\s*(.+)$", re.IGNORECASE)
_NO_POPUP_RES = (
    re.compile(r"\bno\s+popup\b", re.IGNORECASE),
    re.compile(r"\bno\s+external\s+image\s+popup\b", re.IGNORECASE),
    re.compile(r"\bno\s+crawl\b", re.IGNORECASE),
    re.compile(r"\bno\s+external\s+footage\b", re.IGNORECASE),
)
_REFERENCE_ONLY_RE = re.compile(
    r"\bcrawl_reference_only\b", re.IGNORECASE)
_COMMERCIAL_ONLY_RES = (
    re.compile(r"commercially\s+usable", re.IGNORECASE),
    re.compile(r"commercial\s+use", re.IGNORECASE),
    re.compile(r"licensed\s+image", re.IGNORECASE),
)
_SKIP_RES = (
    re.compile(r"\bskip\b.*\b(unavailable|suitable)\b", re.IGNORECASE),
    re.compile(r"\bskip\s+popup\b", re.IGNORECASE),
)


def popup_spec(bullets) -> dict | None:
    """A shot's crawl pop-up spec, or None when no bullet speaks to it.

    Fields (all optional except as noted): ``query`` (explicit crawl
    query, replaces the derived query), ``query_zh`` (extra variant),
    ``caption`` (explicit card caption), ``duration_s`` (explicit
    per-card dwell, overrides the general dwell rule FOR THIS CARD
    ONLY), ``purpose``, ``commercial_only``, ``skip_if_unavailable``,
    ``no_popup``, ``reference_only``. A ``no_popup`` / ``reference_only``
    spec still returns a dict: the veto itself is the spec.

    When the same CONSTRAINT declares an OPTIONAL_MEME slot, the
    QUERY / PURPOSE / licensing / skip bullets belong to the SLOT's
    image search, not to a photo card: they are suppressed here
    (``meme_slot`` captures them). Card vetoes (no_popup /
    reference_only) and explicit caption/duration still apply.
    """
    bullets = bullet_list(bullets)
    has_slot = any(_SLOT_RE.search(b) for b in bullets)
    spec: dict = {}
    for bullet in bullets:
        text = bullet.strip()
        match = _QUERY_RE.match(text)
        if match:
            if not has_slot:
                spec["query"] = _strip_period(match.group(1))
            continue
        match = _QUERY_ZH_RE.match(text)
        if match:
            if not has_slot:
                spec["query_zh"] = _strip_period(match.group(1))
            continue
        match = _CAPTION_RE.match(text)
        if match:
            spec["caption"] = _strip_period(match.group(1))
            continue
        match = _PURPOSE_RE.match(text)
        if match:
            if not has_slot:
                spec["purpose"] = _strip_period(match.group(1))
            continue
        match = _POPUP_DURATION_RE.match(text)
        if match:
            seconds = parse_duration_seconds(match.group(1))
            if seconds is not None:
                spec["duration_s"] = seconds
            continue
        if _REFERENCE_ONLY_RE.search(text):
            spec["reference_only"] = True
            continue
        if any(rx.search(text) for rx in _NO_POPUP_RES):
            spec["no_popup"] = True
            continue
        if has_slot:
            continue
        if any(rx.search(text) for rx in _COMMERCIAL_ONLY_RES):
            spec["commercial_only"] = True
            continue
        if any(rx.search(text) for rx in _SKIP_RES):
            spec["skip_if_unavailable"] = True
            continue
    return spec or None


# ---------------------------------------------------------------------------
# Meme slots and vetoes
# ---------------------------------------------------------------------------

_SLOT_RE = re.compile(r"\bOPTIONAL_MEME_(\d+)\b", re.IGNORECASE)
_MAX_DURATION_RE = re.compile(
    r"maximum\s+(?:popup\s+)?duration\s*:?\s*(.+)$", re.IGNORECASE)
_FALLBACK_CAPTION_RE = re.compile(
    r"^preferred\s+(?:original\s+)?caption\s*:\s*(.+)$", re.IGNORECASE)
_FALLBACK_RE = re.compile(
    r"^preferred\s+fallback\s*:\s*(.+)$", re.IGNORECASE)
_CAPTION_IN_TEXT_RE = re.compile(
    r"\bwith\s+caption\s+(.+)$", re.IGNORECASE)
_MEME_VETO_RES = (
    re.compile(r"\bno\s+(?:unrelated\s+)?meme\b", re.IGNORECASE),
    re.compile(r"\bno\s+meme\s+distortion\b", re.IGNORECASE),
    re.compile(r"\bno\s+(?:exaggerated\s+)?comedy\b", re.IGNORECASE),
    re.compile(r"\bno\s+comedy\s+insert\b", re.IGNORECASE),
)
# A medium-scoped note ("No meme audio required") is NOT a veto:
# it says the insert needs no audio track, not that no insert may
# appear. Checked before the veto patterns, per bullet.
_MEDIUM_NOTE_RE = re.compile(
    r"\bno\s+meme\s+(audio|sound|music)\b", re.IGNORECASE)


def _has_meme_veto(bullets) -> bool:
    """True when any bullet vetoes meme/comedy inserts.

    Deliberately narrow: "No unrelated office footage" is a footage
    rule, not a meme veto (a shot may carry a meme slot AND forbid
    unrelated footage), and "No meme audio required" scopes the
    MEDIUM (a visual-only insert), not the insert itself. Only
    explicit no-meme / no-comedy wording vetoes.
    """
    for bullet in bullet_list(bullets):
        if _MEDIUM_NOTE_RE.search(bullet):
            continue
        if any(rx.search(bullet) for rx in _MEME_VETO_RES):
            return True
    return False


def meme_vetoed(bullets) -> bool:
    """Shot-level meme veto from CONSTRAINT bullets."""
    return _has_meme_veto(bullets)


def character_meme_veto(bullets) -> bool:
    """Per-character meme veto from CONSTRAINT bullets.

    A vetoed character (e.g. a respectfully portrayed religious
    figure) must never be the butt of a meme insert: producers
    veto inserts in shots featuring the character.
    """
    return _has_meme_veto(bullets)


def meme_slot(bullets, shot_id: str | None = None) -> dict | None:
    """An OPTIONAL_MEME slot spec, or None when no slot is declared.

    A slot exists ONLY when an ``OPTIONAL_MEME_<n>`` bullet names
    it; the surrounding bullets then supply ``max_duration_s``,
    ``fallback_caption``, ``fallback_note``, ``crawl_query`` and
    ``purpose``. The slot's max duration is a script constraint
    the producer honors ALONGSIDE the policy window (0.5-2.5s):
    the effective cap is the smaller of the two.
    """
    found = None
    for bullet in bullet_list(bullets):
        match = _SLOT_RE.search(bullet)
        if match:
            found = match.group(0).upper()
            break
    if found is None:
        return None
    spec: dict = {"slot_id": found}
    if shot_id:
        spec["shot_id"] = shot_id
    for bullet in bullet_list(bullets):
        text = bullet.strip()
        match = _MAX_DURATION_RE.search(text)
        if match:
            seconds = parse_duration_seconds(match.group(1))
            if seconds is not None:
                spec["max_duration_s"] = seconds
            continue
        match = _FALLBACK_CAPTION_RE.match(text)
        if match:
            spec["fallback_caption"] = _strip_period(match.group(1))
            continue
        match = _FALLBACK_RE.match(text)
        if match:
            note = _strip_period(match.group(1))
            spec["fallback_note"] = note
            caption_match = _CAPTION_IN_TEXT_RE.search(note)
            if caption_match:
                spec["fallback_caption"] = _strip_period(
                    caption_match.group(1))
            continue
        match = _QUERY_RE.match(text)
        if match:
            spec["crawl_query"] = _strip_period(match.group(1))
            continue
        match = _PURPOSE_RE.match(text)
        if match:
            spec["purpose"] = _strip_period(match.group(1))
            continue
    return spec


# ---------------------------------------------------------------------------
# Inscriptions
# ---------------------------------------------------------------------------

_INSCRIPTION_RE = re.compile(
    r"^inscription\s*:\s*(.+)$", re.IGNORECASE)
_SUBTITLE_RE = re.compile(
    r"^(?:vietnamese\s+)?subtitle\s*:\s*(.+)$", re.IGNORECASE)
_STORE_FOR_RE = re.compile(
    r"store\s+inscription\s+texture\s+for\s+(.+)$", re.IGNORECASE)
_SAME_AS_RE = re.compile(
    r"same\s+inscription\s+as\s+([A-Za-z]+\d+(?:_SH\d+)?)", re.IGNORECASE)
_IDENTICAL_RE = re.compile(
    r"\bidentical\s+inscription\b", re.IGNORECASE)


def inscription_spec(bullets) -> dict | None:
    """An inscription spec, or None when no bullet declares one.

    Fields: ``text`` (the inscription itself), ``subtitle`` (the
    Vietnamese gloss, metadata only), ``store_for`` (scene/shot ids
    the texture must survive to), ``same_as`` (a shot id whose
    inscription text this shot reuses IDENTICALLY),
    ``identical_required``. A spec with only ``same_as`` carries no
    text of its own: the adapter resolves the text from the source
    shot, and an unresolvable link is flagged, never invented.
    """
    spec: dict = {}
    for bullet in bullet_list(bullets):
        text = bullet.strip()
        match = _INSCRIPTION_RE.match(text)
        if match:
            spec["text"] = _strip_period(match.group(1))
            continue
        match = _SUBTITLE_RE.match(text)
        if match:
            spec["subtitle"] = _strip_period(match.group(1))
            continue
        match = _STORE_FOR_RE.search(text)
        if match:
            targets = re.split(r"\s*,\s*|\s+and\s+",
                               _strip_period(match.group(1)))
            spec["store_for"] = [t.strip() for t in targets if t.strip()]
            continue
        match = _SAME_AS_RE.search(text)
        if match:
            spec["same_as"] = match.group(1).upper()
            continue
        if _IDENTICAL_RE.search(text):
            spec["identical_required"] = True
            continue
    if "text" not in spec and "same_as" not in spec:
        return None
    return spec


# ---------------------------------------------------------------------------
# LOCATION FORBIDDEN image bans
# ---------------------------------------------------------------------------

_BAN_LEAD_RES = (
    re.compile(
        r"\bdo\s+not\s+use\s+(?:images?|pictures?|photos?)\s+of\s+(.+)$",
        re.IGNORECASE),
    re.compile(
        r"\bnever\s+use\s+(?:images?|pictures?|photos?)\s+of\s+(.+)$",
        re.IGNORECASE),
    re.compile(
        r"\bno\s+(?:images?|pictures?|photos?)\s+of\s+(.+)$",
        re.IGNORECASE),
    re.compile(
        r"\bkhong\s+dung\s+(?:hinh\s+anh|anh)\s+(?:cua\s+)?(.+)$",
        re.IGNORECASE),
)


def forbidden_image_bans(bullets) -> list:
    """Banned-subject word sets from FORBIDDEN bullets.

    Only image bans produce bans ("Do not use images of Marble
    Mountains in Da Nang."). The HEAD of the phrase -- before
    " in " or a comma -- names the banned subject; the qualifier
    identifies which one but is not required to match, so a title
    naming just "Marble Mountains" is still vetoed. Presentation
    rules ("Do not present a real location as...") produce no
    ban: they constrain narration, not image choice.
    """
    bans = []
    for bullet in bullet_list(bullets):
        phrase = None
        for lead in _BAN_LEAD_RES:
            match = lead.search(bullet)
            if match:
                phrase = _strip_period(match.group(1))
                break
        if phrase is None:
            continue
        head = re.split(r"\s+in\s+|,", phrase, maxsplit=1)[0].strip()
        words = _content_tokens(head)
        if words:
            bans.append(words)
    return bans


def title_matches_ban(title: str, bans) -> bool:
    """True when a candidate title names a banned subject.

    ALL of the ban head's content words must appear in the folded
    title: "Marble Mountains, Da Nang" vetoes, "Da Nang beach"
    does not (it names the qualifier, not the subject).
    """
    if not bans:
        return False
    title_words = _content_tokens(title)
    return any(set(ban) <= title_words for ban in bans)
