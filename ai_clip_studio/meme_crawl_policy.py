"""Meme + crawl standing policy (Mai, 2026-11-17 14:42).

The machine-readable form of ``docs/MEME_AND_CRAWL_POLICY.md``: modes,
density, allowed/forbidden beat contexts, crawl requirements, window
limits, placement rules, and the fallback chain. Producers (meme
beat-selection, crawl gating) and validators (meme overlays,
reference crawl) MUST enforce this module; nothing in it is advisory
except where the doc explicitly marks a limit as human-review-only.

FINAL RULE: story first, comedy second, technology third.

Self-contained (stdlib only, no package imports): the crawl and
overlay modules import this without cycles.

RESOLVED 2026-11-17 14:52 (Mai): POPUP_DURATION 0.5-2.5s applies
to MEME inserts ONLY. NARROWED 2026-11-17 15:46 (Mai, standing
criteria): meme REACTION inserts are 0.5-1.5s -- only when truly
adding comedic value, never quota-fill. Crawl photo cards keep
their own dwell rule (complexity-aware 2-4s, never past the shot
end) in ``reference_popups`` (``CRAWL_DWELL_MIN_S`` /
``CRAWL_DWELL_MAX_S``), which SUPERSEDES the earlier rest-of-line
5.0s-floor/8.0s-cap rule on the same date.
The two window rules are encoded separately with distinct names in
distinct modules and must never be confused: this module's
``MEME_WINDOW_MIN_S`` / ``MEME_WINDOW_MAX_S`` govern meme overlays
only, and nothing in this module touches the crawl-card dwell.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# The policy, verbatim values (Mai 2026-11-17 14:42)
# ---------------------------------------------------------------------------

MEME_MODE = "CONTEXT_AWARE"
MEME_DENSITY = "LOW"
CRAWL_MODE = "SELECTIVE"
STORY_PRIORITY = "HIGHEST"

#: Beat kinds where a meme MAY improve the scene (producer input).
MEME_ALLOWED_BEATS = (
    "situational_irony",
    "unexpected_failure",
    "awkward_reaction",
    "overconfidence",
    "gen_z_punchline",
    "visual_comparison",
)

#: Contexts where a meme MUST NOT be inserted (veto, producer +
#: validator). "Random trending memes", "repeated templates" and
#: "unrelated reaction images" are enforced structurally (relevance
#: gate + no-repeat tracking), not as contexts, so they are not here.
MEME_FORBIDDEN_CONTEXTS = (
    "emotional_climax",
    "major_plot_twist",
    "serious_character_development",
    "important_combat",
)

#: Subjects a crawl MAY fetch (the deterministic decision pass only
#: creates decisions for registry locations named in spoken lines;
#: this list is the subject-side statement of that selectivity).
CRAWL_ALLOWED_SUBJECTS = (
    "real_world_location",
    "historical_reference",
    "cultural_reference",
    "visual_comparison",
    "meme_contextual",
    "costume_reference",
    "environment_reference",
)

#: Meme overlay window: the 0.5-1.5s policy duration (narrowed
#: 2026-11-17 15:46, standing criteria). MEME inserts ONLY
#: (resolved 2026-11-17 14:52; crawl cards keep their own dwell
#: rule in reference_popups).
MEME_WINDOW_MIN_S = 0.5
MEME_WINDOW_MAX_S = 1.5

#: Density cap default: a MAXIMUM, never a quota target. The
#: beat-selection pass must be selective; a job that earns zero
#: memes carries zero. Typical jobs carry far fewer than the cap.
MEME_MAX_PER_MINUTE_DEFAULT = 2

#: Crawl quality floors: a pop-up card renders at ~640px wide.
CRAWL_MIN_WIDTH_PX = 800
CRAWL_MIN_HEIGHT_PX = 400

#: Fallback chain, in order, when no insert is suitable. The
#: camera punch-in is a CUT to a tighter framing -- NEVER an
#: in-shot zoom (the fixed-camera-by-cut rule stands).
FALLBACK_CHAIN = (
    "original_reaction",
    "facial_expression",
    "camera_punch_in_cut",
    "comedic_pause",
    "sfx",
    "no_insert",
)

POLICY = {
    "meme_mode": MEME_MODE,
    "meme_density": MEME_DENSITY,
    "crawl_mode": CRAWL_MODE,
    "story_priority": STORY_PRIORITY,
    "meme_allowed_beats": list(MEME_ALLOWED_BEATS),
    "meme_forbidden_contexts": list(MEME_FORBIDDEN_CONTEXTS),
    "crawl_allowed_subjects": list(CRAWL_ALLOWED_SUBJECTS),
    "meme_window_min_s": MEME_WINDOW_MIN_S,
    "meme_window_max_s": MEME_WINDOW_MAX_S,
    "meme_max_per_minute_default": MEME_MAX_PER_MINUTE_DEFAULT,
    "crawl_min_width_px": CRAWL_MIN_WIDTH_PX,
    "crawl_min_height_px": CRAWL_MIN_HEIGHT_PX,
    "fallback_chain": list(FALLBACK_CHAIN),
    "final_rule": "Story first. Comedy second. Technology third.",
}


def automatic_memes_allowed(meme_mode) -> bool:
    """May the pipeline INVENT meme placements for this job?

    The MEME_MODE gate for the beat-selection producers (visual +
    audio). ``NONE`` means no automatic insertion: only
    script-marked OPTIONAL_MEME slots may appear, and they still
    pass the full policy validation. This is NOT the MEME_POLICY
    gate: ``meme_policy == NONE`` prohibits everything, while
    ``meme_mode == NONE`` prohibits only invention. An absent
    mode (packages built before MEME_MODE existed) defaults to
    the standing CONTEXT_AWARE mode; an unrecognised value fails
    closed (no automatic insertion on garbage).
    """
    if meme_mode is None:
        return True
    mode = str(meme_mode).strip().upper()
    if not mode:
        return True
    if mode == "NONE":
        return False
    if mode == "CONTEXT_AWARE":
        return True
    return False


def fallback_chain() -> tuple:
    """The ordered fallback chain (see FALLBACK_CHAIN)."""
    return FALLBACK_CHAIN


def next_fallback(tried) -> str | None:
    """The fallback after ``tried`` (None when the chain is spent)."""
    chain = list(FALLBACK_CHAIN)
    if tried is None:
        return chain[0]
    try:
        index = chain.index(tried)
    except ValueError:
        return chain[0]
    if index + 1 >= len(chain):
        return None
    return chain[index + 1]


# ---------------------------------------------------------------------------
# Text helpers (self-contained, mirroring ensemble_system's discipline)
# ---------------------------------------------------------------------------

_STOPWORDS = frozenset("""
the a an and or of to in on with by for from at as is are was were
va cua cac nhung la de cho voi tu tren duoi mot cai khi nhu ve
""".split())


def _fold(text: str) -> str:
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", str(text).lower())
    return "".join(ch for ch in decomposed
                   if unicodedata.category(ch) != "Mn").replace("đ", "d")


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", _fold(text))
            if w not in _STOPWORDS}


def _tokens_exact(text: str) -> set[str]:
    """Word tokens preserving diacritics (exact orthography).

    "khỉ" (monkey) and "khi" (when) stay distinct here -- the
    folded regime merges them, which is why "khi" is a folded
    stopword. The exact regime drops ONLY exact-form function
    words (``_EXACT_STOPWORDS``): dropping a token because its
    FOLDED form is a stopword would kill exactly the words
    this regime exists to preserve ("khỉ" folds to "khi").
    """
    words = re.findall(r"[^\W_]+", str(text or "").lower(),
                       flags=re.UNICODE)
    return {w for w in words if w not in _EXACT_STOPWORDS}


#: Exact-form function words (Vietnamese + English) for the exact
#: regime. Deliberately NOT derived by folding: "khỉ" must survive
#: while "khi" (when) must not.
_EXACT_STOPWORDS = _STOPWORDS | frozenset("""
của và ở tại trên dưới một cái các những khi như về theo trong
đến này đó mà thì lại rồi đã sẽ cũng không là được bị cho với
từ còn mới đang rất quá nhiều ít cùng giữa sau trước nếu thế
vậy nào gì đâu sao ai lên xuống ra vào qua lại bởi vì nhưng
""".split())


def _has_phrase(folded_text: str, phrase: str) -> bool:
    """Whole-word/phrase match on folded text (no substring hits)."""
    return re.search(r"(?<![a-z0-9])" + re.escape(_fold(phrase))
                     + r"(?![a-z0-9])", folded_text) is not None


# ---------------------------------------------------------------------------
# Commercial-use license allowlist (crawl requirement)
# ---------------------------------------------------------------------------

def license_allows_commercial(license_text, provider=None) -> bool:
    """True when the recorded license permits commercial use.

    Allowlist (checked AFTER the rejections below):
    CC0, public-domain marks (PDM / "public domain" / Commons
    "No restrictions" = the Flickr "no known copyright
    restrictions" mark), CC BY and CC BY-SA in any version
    (Commons long names and Openverse short codes "by"/"by-sa").

    Rejected: anything NonCommercial (NC) or NoDerivatives (ND)
    -- a pop-up card crops/rescales, which ND forbids --, GFDL
    (its copyleave terms cannot be satisfied by a card),
    "copyrighted"/"all rights reserved", "unknown", and empty
    values. An unrecognised license string is REJECTED: rights
    must be affirmatively commercial, never assumed.
    """
    if license_text is None:
        return False
    text = str(license_text).strip().lower()
    if not text or text in ("unknown", "none", "n/a"):
        return False
    tokens = re.findall(r"[a-z0-9.]+", text)
    token_set = set(tokens)
    # Rejections first: NC / ND anywhere in the license name.
    if "nc" in token_set or "nd" in token_set:
        return False
    if "gfdl" in token_set:
        return False
    if "copyrighted" in token_set or "reserved" in token_set:
        return False
    if "fair" in token_set and "use" in token_set:
        return False
    # Allowances.
    if "cc0" in token_set or "cc0" in text.replace(" ", ""):
        return True
    if "pdm" in token_set:
        return True
    if "public" in token_set and "domain" in token_set:
        return True
    if "no" in token_set and "restrictions" in token_set:
        return True
    if "cc" in token_set and "by" in token_set:
        return True
    # Openverse short codes: bare "by" / "by-sa" (+ version).
    if token_set <= {"by", "sa"} and "by" in token_set:
        return True
    if token_set <= {"by", "sa", "4.0", "3.0", "2.5", "2.0", "1.0"} \
            and "by" in token_set:
        return True
    return False


def meets_quality_floor(width, height,
                        min_width: int = CRAWL_MIN_WIDTH_PX,
                        min_height: int = CRAWL_MIN_HEIGHT_PX) -> bool:
    """True when the image meets the crawl quality floor."""
    try:
        return (int(width) >= min_width and int(height) >= min_height)
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Forbidden contexts (meme veto)
# ---------------------------------------------------------------------------

# Markers are EXPLICIT scene-label language, checked on mood/cues
# (scene-level metadata) unless marked text-safe. Narration text is
# NOT scanned with the broad sets: a punchline can joke about a
# battle without the scene BEING an important combat sequence.
_MOOD_CUE_MARKERS = {
    "emotional_climax": (
        "cao trao", "climax", "emotional climax", "emotional peak",
        "dinh diem cam xuc", "tearful", "dam nuoc mat", "chia ly",
        "farewell", "sacrifice", "hy sinh", "bi trang", "tragic",
    ),
    "major_plot_twist": (
        "plot twist", "twist", "buoc ngoat", "cu twist",
        "big reveal", "reveal", "twin reveal", "lo dien",
    ),
    "serious_character_development": (
        "character development", "phat trien nhan vat",
        "backstory", "qua khu", "origin story", "nguon goc",
        "serious", "solemn", "trang nghiem", "character growth",
    ),
    "important_combat": (
        "combat sequence", "battle scene", "tran chien",
        "dai chien", "quyet chien", "giao chien", "combat",
        "boss fight", "final battle", "tran quyet chien",
        "fight scene", "man chien dau",
    ),
}
# Phrases explicit enough to veto even from the spoken line.
_TEXT_MARKERS = {
    "emotional_climax": ("cao trao", "emotional climax"),
    "major_plot_twist": ("plot twist", "cu twist", "buoc ngoat"),
    "serious_character_development": (),
    "important_combat": (),
}


def forbidden_contexts_for(*, mood="", cues=(), text="",
                           is_reveal_shot=False) -> list[str]:
    """Forbidden meme contexts present, from scene-level signals.

    ``mood``/``cues`` carry the scene's declared mood + cue words;
    ``text`` is the spoken line (only explicit twist/climax
    phrases veto from text); ``is_reveal_shot`` is the planner's
    structural reveal flag (a reveal IS a plot twist). Returns
    the context names found, in policy order. Empty = no veto.
    """
    folded_mood_cues = _fold(" ".join([str(mood or "")] + [
        str(c) for c in (cues or [])]))
    folded_text = _fold(text)
    found = []
    for context in MEME_FORBIDDEN_CONTEXTS:
        veto = any(_has_phrase(folded_mood_cues, m)
                   for m in _MOOD_CUE_MARKERS[context])
        veto = veto or any(_has_phrase(folded_text, m)
                           for m in _TEXT_MARKERS[context])
        if context == "major_plot_twist" and is_reveal_shot:
            veto = True
        if veto:
            found.append(context)
    return found


def is_forbidden_context(*, mood="", cues=(), text="",
                         is_reveal_shot=False) -> bool:
    """True when any forbidden meme context applies."""
    return bool(forbidden_contexts_for(
        mood=mood, cues=cues, text=text,
        is_reveal_shot=is_reveal_shot))


# ---------------------------------------------------------------------------
# Beat kinds + relevance (producer inputs, validator backstop)
# ---------------------------------------------------------------------------

def normalize_beat_kind(kind) -> str:
    """Canonical beat-kind key: lowercase, spaces/hyphens -> _."""
    return re.sub(r"[\s\-]+", "_", str(kind or "").strip().lower())


def allowed_beat_kind(kind) -> bool:
    """True when ``kind`` is one of the six allowed beat kinds."""
    return normalize_beat_kind(kind) in MEME_ALLOWED_BEATS


def meme_text_relevant(label, tags, scene_text, category=None) -> bool:
    """Weak relevance gate: meme label/tags vs the scene's text.

    Passes when EITHER regime finds a shared content token of
    3+ letters (stopwords dropped):

    * EXACT regime (label vs scene): diacritics preserved, so
      "khỉ" (monkey) matches "KHỈ" but never "khi" (when).
      Labels preserve orthography (catalog titles), so exact
      matching is safe here.
    * FOLDED regime (tags + category vs scene): tags arrive
      already folded (memekoo catalog), so folding collisions
      apply and "khi" stays a stopword on this side.

    This is a floor, not a judgment: reaction memes relate
    situationally, so the producer's beat classification is the
    primary relevance evidence and this gate only catches the
    wholly-unrelated image. Returns False when neither side
    carries usable tokens (nothing to compare = not proven
    relevant).
    """
    label_exact = {t for t in _tokens_exact(label) if len(t) >= 3}
    scene_exact = {t for t in _tokens_exact(scene_text) if len(t) >= 3}
    if label_exact and scene_exact and (label_exact & scene_exact):
        return True
    tag_text = " ".join([str(t) for t in (tags or [])]
                        + [str(category or "")])
    tag_tokens = {t for t in _tokens(tag_text) if len(t) >= 3}
    scene_tokens = {t for t in _tokens(scene_text) if len(t) >= 3}
    if not tag_tokens or not scene_tokens:
        return False
    return bool(tag_tokens & scene_tokens)


def meme_window_in_range(window) -> bool:
    """True when a meme overlay window honors 0.5-1.5s."""
    try:
        start, end = float(window[0]), float(window[1])
    except (TypeError, ValueError, IndexError):
        return False
    duration = end - start
    return MEME_WINDOW_MIN_S <= duration <= MEME_WINDOW_MAX_S
