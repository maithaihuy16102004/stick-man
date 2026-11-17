"""Phrase-level voice prosody: the general emotion layer for speech.

Mai's order (2026-11-17): narration must sound human — emotion and
emphasis, never the same flat intonation on every line ("không nói câu
nào cũng cùng 1 ngữ điệu như npc").

What the VM engine actually supports was measured, not assumed
(2026-11-17): the ``tts`` CLI exposes ONLY voice, language, format and
speed (1-200). SSML is NOT honoured — a 1500 ms ``<break/>`` produced a
SHORTER clip than the same text without it, so tags are stripped or
ignored. There is no pitch, accent or emotion parameter. The honest
maximum on this engine is therefore phrasing: split a line into
phrases, synthesise each phrase at its own speed, and insert real
silence gaps between them. A slow phrase after a long pause reads as
weight; a fast phrase after a short gap reads as excitement. That is
what this module plans. It performs no I/O and is fully deterministic,
so the same script always yields the same plan.

The same plan feeds the VieNeu path on Mai's Windows PC: the adapter
exports one ``emotion`` label per spoken line, and the frontend plan
route already carries ``emotion`` / ``rate`` / ``pitch`` fields per
line. This module never claims the label IS the performed emotion —
it is a deterministic heuristic from the line's own words and
punctuation, recorded in the voices manifest so a wrong label is
visible and correctable, never silent.

Rules (all fixed, all documented here):
- Phrases split on sentence/clause punctuation; the delimiter stays
  attached to the phrase it ends, because it drives the gap after it.
- Tiny fragments merge into the previous phrase, except interjections
  (``ủa``, ``à``, ``khoan`` ...) which are emphasis beats of their own.
- Speeds stay in 85-115: beyond that the voice stops sounding human.
- Gaps are real silence: comma 0.18s, sentence end 0.32s, ellipsis
  0.55s, and 0.45s before a punchline phrase ("thực tế", "ủa", ...).
- A one-phrase line at speed 100 is the PLAIN plan: the provider
  synthesises it through the old whole-line path, byte-identical.
"""
from __future__ import annotations

import re
import unicodedata

#: Emotion vocabulary. Fixed: the VieNeu path and the manifest both
#: read these labels, so a new label needs a consumer that knows it.
EMOTIONS = ("neutral", "confident", "playful", "curious", "surprised",
            "angry", "sad", "fearful", "solemn")

#: Base speed per emotion (100 = the engine default). Sad and solemn
#: slow down; playful, surprised and angry speed up. Small steps only:
#: the phrase-level punctuation rules add the rest.
EMOTION_SPEED = {"neutral": 100, "confident": 102, "playful": 105,
                 "curious": 102, "surprised": 106, "angry": 106,
                 "sad": 92, "fearful": 96, "solemn": 94}

#: Word markers per emotion, matched on diacritic-folded lowercase
#: text with word boundaries. Short or ambiguous words are deliberately
#: absent ("sợ" needs a phrase like "sợ hãi" — a bare "sợ" inside
#: "sợ rằng" would misfire; the lists favour precision over recall).
_EMOTION_MARKERS = {
    "angry": ("giận", "tức giận", "quát", "hét", "điên tiết", "phẫn nộ",
              "căm", "ghét", "khốn", "láo", "hỗn", "dám"),
    "sad": ("buồn", "khóc", "nức nở", "tiếc", "đau lòng", "khổ",
            "tủi thân", "cô đơn", "lẻ loi", "mất mát"),
    "fearful": ("sợ hãi", "hoảng", "run rẩy", "kinh hãi", "khiếp sợ",
                "toát mồ hôi", "tim đập"),
    "surprised": ("ngạc nhiên", "bất ngờ", "không tin nổi", "thật sao",
                  "không thể nào", "trời ơi", "ôi trời"),
    "playful": ("cà khịa", "đùa", "haha", "hehe", "trêu", "chọc",
                "thực tế", "nói thật nhé", "kèo này", "full đồ"),
    "confident": ("ta đây", "đại thánh", "vô địch", "nhất thiên hạ",
                  "chắc chắn", "nhất định", "không ai", "duy nhất"),
    "curious": ("tại sao", "vì sao", "thế nào", "gì vậy", "là gì",
                "ra sao", "liệu rằng", "không biết"),
    "solemn": ("trầm lặng", "lặng im", "im lặng", "trang nghiêm",
               "thiêng liêng", "năm trăm năm", "muôn đời"),
}

#: Tie-break order when several emotions score equally: the strongest
#: (most disruptive to a flat read) wins. Documented, deterministic.
_EMOTION_PRIORITY = ("angry", "fearful", "sad", "surprised", "playful",
                     "confident", "curious", "solemn")

#: Interjections: kept as their own phrase even when one word long.
#: Compared against folded text, so the folded forms are precomputed.
_INTERJECTIONS = ("ủa", "à", "ồ", "ơ", "này", "hả", "gì", "khoan",
                  "thật sao", "trời ơi", "nè", "ê", "hừ", "ừ")

#: Phrase-initial markers that open a punchline: the gap BEFORE such a
#: phrase stretches to PUNCHLINE_GAP_S so the beat lands.
_PUNCHLINE_OPENERS = ("thực tế", "ủa", "khoan", "nói thật", "vấn đề là",
                      "thế mà", "ai ngờ", "oái oăm", "chỉ tiếc")

#: Gap (seconds) after a phrase, keyed by the delimiter that ends it.
GAP_AFTER = {",": 0.18, ";": 0.25, ":": 0.25, ".": 0.32, "!": 0.32,
             "?": 0.32, "…": 0.55, "...": 0.55, "—": 0.30, "–": 0.30}
PUNCHLINE_GAP_S = 0.45
_DEFAULT_GAP_S = 0.15

#: Speed clamps (CLI accepts 1-200; human-sounding phrasing lives here).
MIN_SPEED = 85
MAX_SPEED = 115

#: Split points: sentence ends, clause marks, dashes. A hyphen splits
#: only when spaced (" - ") so hyphenated words survive.
_SPLIT_RE = re.compile(r"(\.\.\.|…|[.!?;,:\u2014\u2013]|\s+-\s+)")

_MAX_PHRASES = 8


def _fold(text: str) -> str:
    """Lowercase + diacritic-folded, for marker matching."""
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(ch) != "Mn")


#: Folded forms of the beat/openers tuples (matching is on folded text).
_INTERJECTIONS_FOLDED = tuple(_fold(w) for w in _INTERJECTIONS)
_PUNCHLINE_OPENERS_FOLDED = tuple(_fold(w) for w in _PUNCHLINE_OPENERS)


def derive_line_emotion(text: str, *, default: str = "neutral") -> str:
    """One emotion label for a spoken line, from its own words.

    Scores each emotion by word-boundary marker hits on folded text,
    then adds punctuation evidence: ``!`` favours playful/confident
    energy, ``?`` curiosity, ``…`` solemnity. Ties break by
    ``_EMOTION_PRIORITY``. ``default`` is returned only when nothing
    scores; an unknown default falls back to "neutral" (never a
    crash, never an invented label).
    """
    folded = _fold(text or "")
    scores = {name: 0 for name in _EMOTION_PRIORITY}
    for name in _EMOTION_PRIORITY:
        for marker in _EMOTION_MARKERS[name]:
            if re.search(r"(?<!\w)" + re.escape(_fold(marker))
                         + r"(?!\w)", folded):
                scores[name] += 1
    stripped = (text or "").strip()
    if stripped.endswith("!"):
        scores["playful"] += 1
        scores["confident"] += 1
    if "?" in stripped:
        scores["curious"] += 1
    if "…" in stripped or "..." in stripped:
        scores["solemn"] += 1
    best = max(_EMOTION_PRIORITY, key=lambda name: scores[name])
    if scores[best] <= 0:
        return default if default in EMOTIONS else "neutral"
    return best


def split_phrases(text: str) -> list[str]:
    """Split a spoken line into phrases, delimiters attached.

    "Ta là vua. Thực tế: quét sân." -> ["Ta là vua.", "Thực tế:",
    "quét sân."] ("Thực tế:" stays its own beat: it opens a
    punchline, so the gap before it stretches in phrase_plan).
    Empty input yields []. A line with no split point yields [text].
    """
    text = (text or "").strip()
    if not text:
        return []
    parts = _SPLIT_RE.split(text)
    phrases: list[str] = []
    buf = ""
    for part in parts:
        if part is None or part == "":
            continue
        buf += part
        if _SPLIT_RE.fullmatch(part):
            phrases.append(buf.strip())
            buf = ""
    if buf.strip():
        phrases.append(buf.strip())
    phrases = [p for p in phrases if p]
    # Merge tiny fragments into the previous phrase, except
    # interjections and punchline openers, which are beats of
    # their own. Never merge the first phrase anywhere.
    merged: list[str] = []
    for phrase in phrases:
        folded = _fold(phrase).strip(" .!?,;:…—–")
        words = folded.split()
        is_beat = (folded in _INTERJECTIONS_FOLDED
                   or any(folded.startswith(op)
                          for op in _PUNCHLINE_OPENERS_FOLDED))
        if merged and len(words) < 2 and not is_beat:
            merged[-1] = merged[-1] + " " + phrase
        else:
            merged.append(phrase)
    # Cap: merge the shortest neighbour pair until at most 8 phrases.
    while len(merged) > _MAX_PHRASES:
        idx = min(range(len(merged) - 1),
                  key=lambda i: len(merged[i]) + len(merged[i + 1]))
        merged[idx:idx + 2] = [merged[idx] + " " + merged[idx + 1]]
    return merged


def _ends_with(phrase: str) -> str:
    """The delimiter a phrase ends with ("" when none)."""
    stripped = phrase.rstrip()
    if stripped.endswith("..."):
        return "..."
    if stripped and stripped[-1] in GAP_AFTER:
        return stripped[-1]
    return ""


def phrase_plan(text: str, *, emotion: str | None = None,
                kind: str = "narration") -> list[dict]:
    """Per-phrase synthesis plan: [{text, speed, gap_before_s, ends_with}].

    ``emotion`` defaults to derive_line_emotion(text). ``kind`` is
    recorded for the VieNeu path; on the VM it does not change speeds
    (dialogue and narration phrase the same way — the words carry
    the emotion, not the block kind). Speeds clamp to 85-115.
    """
    phrases = split_phrases(text)
    if not phrases:
        return []
    label = emotion if emotion in EMOTIONS else derive_line_emotion(text)
    base = EMOTION_SPEED[label]
    plan = []
    for i, phrase in enumerate(phrases):
        ending = _ends_with(phrase)
        speed = base
        if ending == "!":
            speed += 4
        elif ending == "?":
            speed += 2
        elif ending in ("…", "..."):
            speed -= 6
        if i == len(phrases) - 1 and len(phrases) > 1:
            speed -= 4  # final phrase settles
        folded = _fold(phrase).strip(" .!?,;:…—–")
        if folded in _INTERJECTIONS_FOLDED:
            speed += 2
        speed = max(MIN_SPEED, min(MAX_SPEED, speed))
        if i == 0:
            gap = 0.0
        else:
            prev_ending = _ends_with(phrases[i - 1])
            gap = GAP_AFTER.get(prev_ending, _DEFAULT_GAP_S)
            if any(folded.startswith(op) for op in _PUNCHLINE_OPENERS_FOLDED):
                gap = max(gap, PUNCHLINE_GAP_S)
        plan.append({"text": phrase, "speed": int(speed),
                     "gap_before_s": round(gap, 2),
                     "ends_with": ending, "emotion": label})
    return plan


def plan_is_plain(plan: list[dict]) -> bool:
    """True when the plan changes nothing: one phrase at speed 100.

    The provider synthesises plain plans through the old whole-line
    path, so lines without prosody features keep byte-identical audio.
    """
    return len(plan) == 1 and plan[0]["speed"] == 100
