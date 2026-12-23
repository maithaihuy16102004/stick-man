"""Generalized Body-Shot Director for VEBAY V23.1.

Compiles data-driven Phase A (setup) -> Phase B (accent) -> Phase C (settle)
visual rhythm anchored to Vietnamese VO word/semantic boundaries without
hardcoding episode IDs or adding meaningless motion to game metrics.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

BODY_DIRECTOR_VERSION = "v23_1"

# Core body-shot duration threshold (seconds) above which shots get structured phases
BODY_SHOT_THRESHOLD_S = 3.8

# Priority ordering for focal element budgeting (max 2 active focal elements at once)
FOCAL_PRIORITY_ORDER: Tuple[str, ...] = ("entity", "route", "stat", "badge", "label")

_NUMBER_UNIT_RE = re.compile(
    r"(?<!\w)(?:~|≈|±|>|<|hơn|gần|tới|tận|chỉ\s+còn|chưa\s+đến|lên\s+tới)?\s*"
    r"\d+(?!\s*[dDkK]\b)(?:[.,]\d+)?\s*"
    r"(?:%|km/h|m/s|km²|km2|km|m|cm|mm|nm|lít|lit|tấn|triệu|tỷ|nghìn|ngàn|năm|thế\s+kỷ|giờ|phút|giây|độ|°C|°F|°|lần|tàu|chuyến|mét|hải\s+lý)?",
    re.IGNORECASE | re.UNICODE,
)

_CONTRAST_OR_CAUSAL_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("causal", r"\b(?:vì vậy|do đó|nên|khiến|dẫn đến|tạo ra|với tốc độ|lên tới|chỉ còn|chưa đến|gấp\s+(?:hai|ba|bốn|năm|\d+)|đáng kinh ngạc là|nhưng điều bất ngờ là|vì|nhờ)\b"),
    ("scale", r"\b(?:rộng|dài|sâu|cao|nặng|nhanh|chậm|hẹp|ngắn|xa|gần|nhất thế giới|sâu nhất|xa nhất|lớn nhất)\b"),
    ("route", r"\b(?:tuyến|hành lang|đường bay|đường biển|kênh đào|eo biển|rãnh|vết nứt|đứt gãy|múi giờ|kinh tuyến|quỹ đạo|cực|địa cực)\b"),
)

_SERIOUS_TOPIC_RE = re.compile(
    r"\b(?:thảm họa|tử thần|tai nạn|nguy hiểm|va chạm|tắc nghẽn|yết hầu|khủng hoảng|sụp đổ|địa chấn|động đất|bão|"
    r"áp suất nghiền nát|bóng tối vĩnh viễn|chìm|mất tích|chiến lược|xung đột|tên lửa|phóng|tách giãn|nóng chảy|chết chóc)\b",
    re.IGNORECASE | re.UNICODE,
)

# Multi-syllable capitalized proper noun runs (e.g. "Sông Hồng", "Biển Đông", "Đỉnh Everest")
_PROPER_NOUN_SPAN_RE = re.compile(
    r"\b(?:[A-ZĐÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸ][\wÀ-ỹ-]*"
    r"(?:\s+(?:của|và|tại|trên|dưới|đến|biển|đảo|vịnh|rãnh|eo|kênh|điểm)?\s*"
    r"[A-ZĐÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸ][\wÀ-ỹ-]*)*)\b"
)

# Protected number + unit tokens (prevents splitting inside "2,8 km" or "23,7 %")
_PROTECTED_NUM_UNIT_RE = re.compile(
    r"\b\d+(?!\s*[dDkK]\b)(?:[.,]\d+)?(?:\s*(?:%|km/h|m/s|km²|km2|km|m|cm|mm|tấn|triệu|tỷ|nghìn|ngàn|năm|giờ|phút|giây|độ|°[CF]?|lần|tàu|mét|hải lý))?\b",
    re.IGNORECASE | re.UNICODE,
)

_TOKEN_RE = re.compile(r"\S+", re.UNICODE)


def is_serious_topic(text: str, domain: str = "") -> bool:
    """Return True when narration or domain indicates serious documentary tone."""
    if str(domain or "").lower() in {"subsea", "tectonic", "space", "maritime"} and _SERIOUS_TOPIC_RE.search(text or ""):
        return True
    return bool(_SERIOUS_TOPIC_RE.search(text or ""))


def _syllable_weight(token: str) -> float:
    cleaned = re.sub(r"[^\wÀ-ỹ0-9%.,]", "", token)
    if not cleaned:
        return 0.15
    digits = len(re.findall(r"\d", cleaned))
    base = max(1.0, len(cleaned) * 0.22 + digits * 0.35)
    if token.endswith((",", ";", ":")):
        base += 0.45
    elif token.endswith((".", "!", "?", "…")):
        base += 0.70
    return base


def _find_protected_char_spans(text: str) -> List[Tuple[int, int]]:
    spans: List[Tuple[int, int]] = []
    for m in _PROTECTED_NUM_UNIT_RE.finditer(text):
        spans.append((m.start(), m.end()))
    for m in _PROPER_NOUN_SPAN_RE.finditer(text):
        # Skip sentence-initial single common capitalized word if it's not paired
        seg = m.group(0).strip()
        if " " in seg or m.start() > 0:
            spans.append((m.start(), m.end()))
    spans.sort()
    merged: List[Tuple[int, int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def _build_word_timeline(
    text: str,
    shot_start_s: float,
    shot_end_s: float,
    word_timings: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    dur = max(0.2, shot_end_s - shot_start_s)
    if word_timings:
        out: List[Dict[str, Any]] = []
        cursor_ch = 0
        for item in word_timings:
            w = str(item.get("word") or item.get("text") or "").strip()
            if not w:
                continue
            ws = float(item.get("start_s", item.get("start", shot_start_s)))
            we = float(item.get("end_s", item.get("end", ws + 0.12)))
            pos = text.find(w, cursor_ch) if text else -1
            if pos >= 0:
                char_start, char_end = pos, pos + len(w)
                cursor_ch = char_end
            else:
                char_start, char_end = cursor_ch, cursor_ch + len(w)
                cursor_ch = char_end + 1
            out.append({
                "word": w,
                "start_s": max(shot_start_s, min(shot_end_s, ws)),
                "end_s": max(shot_start_s, min(shot_end_s, max(ws + 0.04, we))),
                "char_start": char_start,
                "char_end": char_end,
            })
        if out:
            return out

    tokens = [(m.group(0), m.start(), m.end()) for m in _TOKEN_RE.finditer(text or "")]
    if not tokens:
        return []
    weights = [_syllable_weight(tok) for tok, _, _ in tokens]
    total_w = max(0.01, sum(weights))
    # Slight leading breath + trailing tail inside shot window
    lead_s = min(0.08, dur * 0.03)
    tail_s = min(0.18, dur * 0.05)
    speech_dur = max(0.15, dur - lead_s - tail_s)
    t_cur = shot_start_s + lead_s
    out = []
    for (tok, cs, ce), w in zip(tokens, weights):
        seg_d = speech_dur * (w / total_w)
        out.append({
            "word": tok,
            "start_s": round(t_cur, 4),
            "end_s": round(min(shot_end_s, t_cur + seg_d), 4),
            "char_start": cs,
            "char_end": ce,
        })
        t_cur += seg_d
    return out


def _snap_time_to_safe_boundary(
    target_s: float,
    words: Sequence[Dict[str, Any]],
    protected_spans: Sequence[Tuple[int, int]],
    min_s: float,
    max_s: float,
) -> float:
    target_s = max(min_s, min(max_s, target_s))
    if not words:
        return round(target_s, 4)

    safe_boundaries: List[float] = []
    for idx in range(len(words) - 1):
        w_cur = words[idx]
        w_next = words[idx + 1]
        gap_char_mid = (int(w_cur["char_end"]) + int(w_next["char_start"])) * 0.5
        in_protected = any(ps < gap_char_mid < pe for ps, pe in protected_spans)
        if in_protected:
            continue
        bnd_t = 0.5 * (float(w_cur["end_s"]) + float(w_next["start_s"]))
        if min_s <= bnd_t <= max_s:
            safe_boundaries.append(bnd_t)

    # Also allow just after the last word if within range (common settle start)
    last_end = float(words[-1]["end_s"])
    if min_s <= last_end <= max_s:
        safe_boundaries.append(last_end)

    if not safe_boundaries:
        return round(target_s, 4)
    best = min(safe_boundaries, key=lambda b: abs(b - target_s))
    return round(best, 4)


def analyze_vo_semantic_beats(
    narration_text: str,
    shot_start_s: float,
    shot_end_s: float,
    domain: str = "global",
    word_timings: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Analyze narration VO to locate a semantic fact-accent anchor & safe boundary times."""
    text = re.sub(r"\s+", " ", (narration_text or "").strip())
    dur = max(0.2, float(shot_end_s) - float(shot_start_s))
    words = _build_word_timeline(text, shot_start_s, shot_end_s, word_timings=word_timings)
    protected_spans = _find_protected_char_spans(text)
    serious = is_serious_topic(text, domain=domain)

    # Find candidate accent anchors (numbers/stats take top priority for visual payoff)
    accent_char_start: Optional[int] = None
    accent_char_end: Optional[int] = None
    accent_kind = "stat"
    accent_anchor_text = ""

    num_matches = [m for m in _NUMBER_UNIT_RE.finditer(text) if any(ch.isdigit() for ch in m.group(0))]
    if num_matches:
        # Prefer numeric cue in the middle/second half (around ~40%-85% of characters) so Setup precedes Accent
        preferred = [
            m for m in num_matches
            if 0.30 * max(1, len(text)) <= m.start() <= 0.88 * max(1, len(text))
        ]
        chosen = preferred[0] if preferred else num_matches[-1]
        accent_char_start, accent_char_end = chosen.start(), chosen.end()
        accent_anchor_text = chosen.group(0).strip()
        accent_kind = "stat"
    else:
        for kind, pat in _CONTRAST_OR_CAUSAL_PATTERNS:
            m = re.search(pat, text, flags=re.IGNORECASE | re.UNICODE)
            if m:
                accent_char_start, accent_char_end = m.start(), m.end()
                accent_anchor_text = m.group(0).strip()
                accent_kind = "causal" if kind in {"causal", "scale"} else "route"
                break

    # Determine if the VO keeps introducing a late new numeric fact inside tail (>85%)
    late_new_fact = False
    if num_matches and text:
        last_num = num_matches[-1]
        if last_num.start() >= len(text) * 0.85:
            late_new_fact = True

    default_accent_s = shot_start_s + dur * 0.55
    default_settle_s = shot_start_s + dur * 0.82

    if accent_char_start is not None and words:
        anchor_words = [
            w for w in words
            if int(w["char_end"]) >= int(accent_char_start) and int(w["char_start"]) <= int(accent_char_end or accent_char_start)
        ]
        if anchor_words:
            # Fire accent right as the keyword starts, bounded into sensible body band [0.42..0.76]
            raw_accent_s = float(anchor_words[0]["start_s"])
            min_a = shot_start_s + dur * 0.36
            max_a = shot_start_s + dur * 0.72
            clamped_a = max(min_a, min(max_a, raw_accent_s))
            accent_start_s = _snap_time_to_safe_boundary(clamped_a, words, protected_spans, min_a, max_a)
        else:
            accent_start_s = _snap_time_to_safe_boundary(
                default_accent_s, words, protected_spans, shot_start_s + dur * 0.42, shot_start_s + dur * 0.68
            )
    else:
        accent_start_s = _snap_time_to_safe_boundary(
            default_accent_s, words, protected_spans, shot_start_s + dur * 0.44, shot_start_s + dur * 0.66
        )
        if not accent_anchor_text and words:
            mid_idx = min(len(words) - 1, max(0, int(len(words) * 0.58)))
            accent_anchor_text = " ".join(w["word"] for w in words[mid_idx : min(len(words), mid_idx + 3)])

    # Settle/Read budget: >= 0.55s (up to 0.80s) when shot is long enough and VO allows;
    # if VO introduces a brand-new late fact, delay settle slightly until fact finishes while keeping readable hold >= 0.50s.
    target_settle_dur = 0.68 if dur >= 4.4 else 0.58
    if late_new_fact:
        target_settle_dur = min(0.55, dur * 0.13)
    raw_settle_s = min(shot_end_s - target_settle_dur, max(accent_start_s + 0.75, default_settle_s))
    min_settle_s = max(accent_start_s + 0.65, shot_start_s + dur * 0.72)
    max_settle_s = shot_end_s - 0.52
    if max_settle_s > min_settle_s:
        settle_start_s = _snap_time_to_safe_boundary(raw_settle_s, words, protected_spans, min_settle_s, max_settle_s)
    else:
        settle_start_s = round(min(shot_end_s - 0.50, max(accent_start_s + 0.55, default_settle_s)), 4)

    # First few words summarize setup anchor cleanly
    setup_anchor = " ".join(w["word"] for w in words[: min(4, len(words))]) if words else text[:32]
    settle_anchor = " ".join(w["word"] for w in words[max(0, len(words) - 3) :]) if words else "read_hold"

    return {
        "duration_s": round(dur, 4),
        "setup_anchor": setup_anchor,
        "accent_anchor": accent_anchor_text or setup_anchor,
        "settle_anchor": settle_anchor,
        "accent_kind": accent_kind,
        "accent_start_s": round(accent_start_s, 4),
        "settle_start_s": round(settle_start_s, 4),
        "late_new_fact": late_new_fact,
        "serious_topic": serious,
        "words": words,
    }


def _select_focal_pair(
    role: str,
    has_entity: bool,
    has_route: bool,
    accent_kind: str,
    badge_present: bool,
) -> Tuple[str, str]:
    """Enforce max 2 focal elements with clear priority per shot phase."""
    if role == "setup":
        if has_entity:
            return "entity", ("route" if has_route else "")
        return ("route" if has_route else "geography"), ""
    if role == "accent":
        if accent_kind == "stat":
            return "stat", ("entity" if has_entity else ("route" if has_route else ""))
        if accent_kind == "route":
            return "route", ("entity" if has_entity else ("stat" if not badge_present else ""))
        return "stat", ("entity" if has_entity else "")
    # settle: preserve one primary focal and fade secondary clutter
    return ("stat" if accent_kind == "stat" else ("entity" if has_entity else "geography")), ""


def compile_body_shot_plan(
    *,
    shot_id: str,
    shot_index: int,
    shot_start_s: float,
    shot_end_s: float,
    narration_text: str,
    domain: str = "global",
    has_entity: bool = True,
    has_route: bool = True,
    text_overlay: str = "",
    sfx_id: str = "",
    badge_present: bool = False,
    word_timings: Optional[Sequence[Dict[str, Any]]] = None,
    serious_topic: Optional[bool] = None,
) -> Dict[str, Any]:
    """Compile body-shot Phase A/B/C plan + metadata (`v23_1`) for a single shot.

    - Body shots (`shot_index >= 1`) with `duration > 3.8s` emit full 3-phase structure:
      Phase A (`setup`), Phase B (`accent`), Phase C (`settle` >= 0.55s read hold).
    - Hook shot (`shot_index == 0`) or short body shots (`<= 3.8s`) still emit structured
      `v23_1` metadata without forcing synthetic splits.
    """
    dur = max(0.2, float(shot_end_s) - float(shot_start_s))
    sem = analyze_vo_semantic_beats(
        narration_text=narration_text,
        shot_start_s=shot_start_s,
        shot_end_s=shot_end_s,
        domain=domain,
        word_timings=word_timings,
    )
    if serious_topic is None:
        serious_topic = bool(sem["serious_topic"])

    accent_kind = str(sem["accent_kind"])
    overlay_label = (text_overlay or sem["accent_anchor"] or "").strip()[:56]
    accent_sfx = sfx_id or ("soft_pop" if serious_topic else "marimba_accent")

    # Hook or compact shot (<= 3.8s): 2 structured phases (setup -> accent/settle)
    if shot_index == 0 or dur <= BODY_SHOT_THRESHOLD_S:
        split_s = round(shot_start_s + dur * (0.42 if shot_index == 0 else 0.62), 4)
        p1_primary, p1_secondary = _select_focal_pair("setup", has_entity, has_route, accent_kind, badge_present)
        p2_role = "accent" if shot_index == 0 else "settle"
        p2_primary, p2_secondary = _select_focal_pair(p2_role, has_entity, has_route, accent_kind, badge_present)
        phases = [
            {
                "role": "setup",
                "start_s": round(shot_start_s, 4),
                "end_s": split_s,
                "semantic_anchor": sem["setup_anchor"],
                "primary_focal": p1_primary,
                "secondary_focal": p1_secondary,
                "camera_intent": "hook_establish" if shot_index == 0 else "smooth_track_eased",
                "entity_action": "cruise_enter" if has_entity else "corridor_reveal",
                "text_cue": "hook_question" if shot_index == 0 else overlay_label,
                "sfx_cue": sfx_id or "whoosh",
            },
            {
                "role": p2_role,
                "start_s": split_s,
                "end_s": round(shot_end_s, 4),
                "semantic_anchor": sem["accent_anchor"] if p2_role == "accent" else sem["settle_anchor"],
                "primary_focal": p2_primary,
                "secondary_focal": p2_secondary,
                "camera_intent": "dive_focal" if shot_index == 0 else "settle_read",
                "entity_action": "hero_lock" if has_entity else "hold_composition",
                "text_cue": overlay_label if p2_role == "accent" else "hold_clean",
                "sfx_cue": accent_sfx if p2_role == "accent" else "",
            },
        ]
        return {
            "shot_id": shot_id,
            "is_structured_body_shot": False,
            "serious_topic": bool(serious_topic),
            "accent_start_s": None,
            "settle_start_s": None,
            "accent_kind": accent_kind,
            "accent_label": overlay_label,
            "metadata": {
                "body_director_version": BODY_DIRECTOR_VERSION,
                "phases": phases,
            },
        }

    # Structured Body Shot (`shot_index >= 1` and `duration > 3.8s`)
    accent_s = float(sem["accent_start_s"])
    settle_s = float(sem["settle_start_s"])

    # Guarantee strict phase ordering & minimum readable durations
    if accent_s <= shot_start_s + 0.85:
        accent_s = round(shot_start_s + max(0.85, dur * 0.42), 4)
    if settle_s <= accent_s + 0.65:
        settle_s = round(min(shot_end_s - 0.55, accent_s + 0.70), 4)
    if shot_end_s - settle_s < 0.55 and dur >= 4.0:
        settle_s = round(shot_end_s - 0.55, 4)
        if accent_s >= settle_s - 0.55:
            accent_s = round(max(shot_start_s + 0.80, settle_s - 0.68), 4)

    pa_p, pa_s = _select_focal_pair("setup", has_entity, has_route, accent_kind, badge_present)
    pb_p, pb_s = _select_focal_pair("accent", has_entity, has_route, accent_kind, badge_present)
    pc_p, pc_s = _select_focal_pair("settle", has_entity, has_route, accent_kind, badge_present)

    # Serious documentary subjects avoid exaggerated comic bounce on secondary action
    entity_accent_action = "steady_focal_lock" if serious_topic else "caliper_emphasis"
    text_accent_cue = overlay_label or sem["accent_anchor"]

    phases = [
        {
            "role": "setup",
            "start_s": round(shot_start_s, 4),
            "end_s": round(accent_s, 4),
            "semantic_anchor": sem["setup_anchor"],
            "primary_focal": pa_p,
            "secondary_focal": pa_s,
            "camera_intent": "eased_corridor_push",
            "entity_action": "purposeful_traverse" if has_entity else "route_draw",
            "text_cue": "context_only_muted",
            "sfx_cue": "soft_swoosh",
        },
        {
            "role": "accent",
            "start_s": round(accent_s, 4),
            "end_s": round(settle_s, 4),
            "semantic_anchor": sem["accent_anchor"],
            "primary_focal": pb_p,
            "secondary_focal": pb_s,
            "camera_intent": "decelerate_lock_focal",
            "entity_action": entity_accent_action,
            "text_cue": text_accent_cue,
            "sfx_cue": accent_sfx,
        },
        {
            "role": "settle",
            "start_s": round(settle_s, 4),
            "end_s": round(shot_end_s, 4),
            "semantic_anchor": sem["settle_anchor"],
            "primary_focal": pc_p,
            "secondary_focal": pc_s,
            "camera_intent": "settle_hold_read",
            "entity_action": "subtle_idle_drift",
            "text_cue": "steady_read_hold",
            "sfx_cue": "",
        },
    ]

    return {
        "shot_id": shot_id,
        "is_structured_body_shot": True,
        "serious_topic": bool(serious_topic),
        "accent_start_s": round(accent_s, 4),
        "settle_start_s": round(settle_s, 4),
        "accent_kind": accent_kind,
        "accent_label": text_accent_cue,
        "metadata": {
            "body_director_version": BODY_DIRECTOR_VERSION,
            "phases": phases,
        },
    }


_V18_DIAGRAM_TYPES = {
    "scientific_flow_field",
    "tectonic_divergence",
    "orbital_altitude_diagram",
    "ocean_depth_profile",
    "canal_lock_diagram",
    "timezone_calendar_gag",
    "river_confluence_diagram",
    "equal_area_comparison",
    "area_comparison",
    "strait_width_caliper",
}


def _shot_bounds_from_timeline(timeline: Dict[str, Any], total_s: float) -> List[Tuple[str, float, float]]:
    shots = list(timeline.get("shots") or [])
    if not shots:
        return []
    fps = max(1, int(timeline.get("fps") or 30))
    bounds: List[Tuple[str, float, float]] = []
    cur_t = 0.0
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        s0 = float(sh.get("start_s") or 0.0)
        s1 = float(sh.get("end_s") or 0.0)
        if s1 <= s0:
            sf = sh.get("start_frame")
            ef = sh.get("end_frame")
            if sf is not None and ef is not None and int(ef) > int(sf):
                s0 = int(sf) / fps
                s1 = int(ef) / fps
            else:
                dur = float(sh.get("duration_s") or sh.get("duration") or 0.0)
                if dur <= 0.0:
                    dur = max(2.0, total_s / max(1, len(shots)))
                s0 = cur_t
                s1 = cur_t + dur
        cur_t = s1
        bounds.append((sid, round(s0, 4), round(s1, 4)))
    return bounds


def _shot_has_bespoke_stage(
    s0: float,
    s1: float,
    plan: Dict[str, Any],
) -> bool:
    """Return True when existing Stage 2/3 bespoke choreography covers the shot's body window."""
    mid_lo = s0 + (s1 - s0) * 0.22
    mid_hi = s1 - 0.12
    fx = plan.get("stage_effects") or {}
    for cal in (plan.get("calipers") or []):
        if float(cal.get("end_s", 0.0)) >= mid_lo and float(cal.get("start_s", 9e9)) <= mid_hi:
            return True
    for key in ("cutaway_card", "incident_alert", "blockade_cross"):
        item = fx.get(key)
        if isinstance(item, dict):
            if float(item.get("end_s", 0.0)) >= mid_lo and float(item.get("start_s", 9e9)) <= mid_hi:
                return True
    return False


def _sample_hero_pos_at_norm(plan: Dict[str, Any], t_norm: float) -> Tuple[float, float, float]:
    entities = list(plan.get("entities") or [])
    hero = next((e for e in entities if e.get("role") == "hero"), entities[0] if entities else None)
    if not hero:
        return 0.0, 0.0, 0.0
    ks = list(hero.get("key_states") or [])
    if not ks:
        return 0.0, 0.0, 0.0
    t = max(0.0, min(1.0, float(t_norm)))
    if len(ks) == 1 or t >= float(ks[-1].get("t_norm", 1.0)):
        last = ks[-1]
        return float(last.get("lon", 0.0)), float(last.get("lat", 0.0)), float(last.get("alt_m", 0.0))
    idx = 0
    while idx < len(ks) - 2 and float(ks[idx + 1].get("t_norm", 0.0)) <= t:
        idx += 1
    k0, k1 = ks[idx], ks[idx + 1]
    span = max(1e-6, float(k1.get("t_norm", 1.0)) - float(k0.get("t_norm", 0.0)))
    u = max(0.0, min(1.0, (t - float(k0.get("t_norm", 0.0))) / span))
    dlon = ((float(k1.get("lon", 0.0)) - float(k0.get("lon", 0.0)) + 540.0) % 360.0) - 180.0
    lon = float(k0.get("lon", 0.0)) + dlon * u
    lat = float(k0.get("lat", 0.0)) + (float(k1.get("lat", 0.0)) - float(k0.get("lat", 0.0))) * u
    alt = float(k0.get("alt_m", 0.0)) + (float(k1.get("alt_m", 0.0)) - float(k0.get("alt_m", 0.0))) * u
    return round(lon, 6), round(lat, 6), round(alt, 2)


def _format_accent_pill_label(shot: Dict[str, Any], compiled: Dict[str, Any]) -> str:
    """Choose a concise high-contrast Fact Accent pill label matching shot narration/callout."""
    saved = str(shot.get("_v23_1_callout") or "").strip()
    if saved and len(saved) >= 2:
        return saved[:38].upper()
    ovs = list(shot.get("overlays") or [])
    for ov in ovs:
        if str(ov.get("type") or "") in {"kinetic_headline", "kinetic_popup", "editorial_stat_hero", "data_callout"}:
            txt = str(
                ov.get("text")
                or ov.get("headline")
                or ov.get("title")
                or ov.get("label")
                or ""
            ).strip()
            if txt and len(txt) >= 2:
                return txt[:38].upper()
    popup = str(shot.get("popup") or shot.get("headline") or shot.get("title") or "").strip()
    if popup and len(popup) >= 2:
        return popup[:38].upper()
    anchor = str(compiled.get("accent_label") or "").strip()
    if anchor and len(anchor) >= 7:
        return anchor[:38].upper()
    # Expand tiny 1-word anchors using surrounding narration words
    nar = re.sub(
        r"\s+",
        " ",
        str(shot.get("spoken_text") or shot.get("narration") or shot.get("voice") or shot.get("text") or "").strip(),
    )
    words = [w for w in nar.split(" ") if w]
    if words:
        if anchor:
            low_words = [w.lower().strip(",.!?;:") for w in words]
            low_a = anchor.lower().split(" ")[0]
            hit_i = next((i for i, w in enumerate(low_words) if low_a and low_a in w), len(words) // 2)
        else:
            hit_i = len(words) // 2
        lo = max(0, hit_i - 2)
        hi = min(len(words), lo + 4)
        phrase = " ".join(words[lo:hi]).strip(",.!?;: ")
        if phrase:
            return phrase[:38].upper()
    return "ĐIỂM NHẤN DỮ KIỆN"


def _stabilize_hook_camera_and_aviation_scale(
    domain: str,
    camera_beats: List[Dict[str, Any]],
    total_s: float,
    hook_end_s: float,
) -> List[Dict[str, Any]]:
    """Keep aviation close-ups in cinematic chase range & settle hook pullback before route reveal."""
    beats = [dict(b) for b in camera_beats]
    if domain == "aviation":
        for b in beats:
            tm = str(b.get("target_mode") or "")
            rng = float(b.get("range_m") or 0.0)
            if tm == "hero_entity" and rng > 32000.0:
                if "HOOK_CLOSE_DRIFT" in str(b.get("beat_id") or ""):
                    b["range_m"] = 3600.0
                elif "HOOK_CLOSE" in str(b.get("beat_id") or ""):
                    b["range_m"] = 4500.0
                elif "HERO_HOLD" in str(b.get("beat_id") or ""):
                    b["range_m"] = 3800.0
                else:
                    b["range_m"] = 4400.0

    # Settle B1B_REGION_PULLBACK cleanly so globe zooms quickly and holds steady while hook route draws
    pb_idx = next((i for i, b in enumerate(beats) if str(b.get("beat_id") or "") == "B1B_REGION_PULLBACK"), -1)
    hold_idx = next((i for i, b in enumerate(beats) if str(b.get("beat_id") or "") == "B1_HOOK_HOLD"), -1)
    if pb_idx >= 0 and hold_idx > pb_idx and hook_end_s > 2.0:
        t_pb = float(beats[pb_idx].get("time_s") or 1.4)
        # Complete camera pullback cleanly while keeping steady hold before cut and avoiding >2.7s passive tail
        if hold_idx - pb_idx == 1 and float(beats[hold_idx].get("time_s", hook_end_s)) - t_pb > 1.25:
            pull_span = max(0.85, (hook_end_s - t_pb) * 0.52) if hook_end_s > 4.0 else 0.85
            t_settle = round(min(hook_end_s - 0.55, t_pb + pull_span), 4)
            if t_settle > t_pb + 0.25:
                hb = dict(beats[hold_idx])
                hb["beat_id"] = "B1_HOOK_SETTLE"
                hb["time_s"] = t_settle
                beats.insert(hold_idx, hb)
    return beats


def apply_body_director_to_3d_plan(
    timeline: Dict[str, Any],
    plan: Dict[str, Any],
    preset: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Attach v23_1 body_director metadata and compile Phase A/B/C visuals & camera beats cleanly.

    Preserves Stage 2/3 bespoke choreography (`calipers`, `cutaway_card`, `incident_alert`,
    `blockade_cross`) where already authored, while structuring general body shots > 3.8s
    and suppressing simultaneous competing clutter.
    """
    camera_beats = list(plan.get("camera_beats") or [])
    total_s = max(
        0.5,
        float(camera_beats[-1].get("time_s") if camera_beats else 0.0)
        or float(timeline.get("total_frames") or 520) / max(1, int(timeline.get("fps") or 30)),
    )
    shot_bounds = _shot_bounds_from_timeline(timeline, total_s)
    if not shot_bounds:
        return plan

    domain = str(plan.get("domain") or timeline.get("entity3d_domain") or "global")
    shots = list(timeline.get("shots") or [])
    fx = plan.setdefault("stage_effects", {})
    shockwaves = list(fx.get("shockwave_arteries") or [])
    hook_end_s = shot_bounds[0][2] if shot_bounds else min(4.0, total_s * 0.25)

    camera_beats = _stabilize_hook_camera_and_aviation_scale(domain, camera_beats, total_s, hook_end_s)
    focal_accents: List[Dict[str, Any]] = list(fx.get("focal_accents") or [])
    existing_accent_shots = {str(fa.get("shot_id") or "") for fa in focal_accents}

    conclusion_banner = fx.get("conclusion_banner") if isinstance(fx.get("conclusion_banner"), dict) else None
    new_beats: List[Dict[str, Any]] = []
    beats_used_prefix = False
    for b in camera_beats:
        ts = float(b.get("time_s") or 0.0)
        bid = str(b.get("beat_id") or "")
        if ts < hook_end_s - 0.002 or bid.startswith("B1"):
            new_beats.append(b)
            beats_used_prefix = True
    if not beats_used_prefix and camera_beats:
        new_beats.append(camera_beats[0])

    from engine.entity_3d.cinematic_camera_director import _pick_active_hero_entity

    shots_metadata: Dict[str, Any] = {}
    entities_list = list(plan.get("entities") or [])
    hero_entity = next((e for e in entities_list if e.get("role") == "hero"), None)
    corridor_pts = []
    for sw in shockwaves:
        if sw.get("id") == "corridor_main" and isinstance(sw.get("points"), list):
            corridor_pts = list(sw["points"])
            break

    for idx, (sid, s0, s1) in enumerate(shot_bounds):
        sh = shots[idx] if idx < len(shots) else {}
        shot_hero = _pick_active_hero_entity(entities_list, hero_entity, sid, (s0 + s1) * 0.5)
        dur = max(0.2, s1 - s0)
        narration = str(
            sh.get("spoken_text")
            or sh.get("narration")
            or sh.get("voice")
            or sh.get("text")
            or ""
        ).strip()
        overlays = list(sh.get("overlays") or [])
        has_diagram = any(str(ov.get("type") or "") in _V18_DIAGRAM_TYPES for ov in overlays)
        is_last_shot = idx == (len(shot_bounds) - 1) and len(shot_bounds) >= 3
        has_bespoke = _shot_has_bespoke_stage(s0, s1, plan)

        compiled = compile_body_shot_plan(
            shot_id=sid,
            shot_index=idx,
            shot_start_s=s0,
            shot_end_s=s1,
            narration_text=narration,
            word_timings=sh.get("word_timings"),
            domain=domain,
            has_entity=bool(shot_hero),
            has_route=bool(corridor_pts or shockwaves),
            text_overlay=_format_accent_pill_label(sh, {"accent_label": ""}),
            sfx_id=(sh.get("sfx") or [""])[0] if isinstance(sh.get("sfx"), list) and sh.get("sfx") else "",
        )
        sh["body_director"] = compiled["metadata"]
        shots_metadata[sid] = compiled["metadata"]

        if idx == 0:
            # For long general Hook shots (>4.2s without pinch/approach stage), delay the existing
            # hook_route_trace beacon trigger cleanly into mid-pullback instead of spawning a second ring.
            if dur > 4.2 and not fx.get("pinch_target") and not fx.get("approach_tag"):
                for sw in shockwaves:
                    if str(sw.get("id") or "") == "hook_route_trace":
                        sw["trigger_s"] = round(min(s1 - 1.35, max(float(sw.get("trigger_s") or 2.0), s0 + dur * 0.56)), 3)
            continue

        # Collect existing beats inside this shot without stealing adjacent shot hold beats
        beat_prefix = f"B{idx + 1}"
        lo_t = s0 - 0.006
        hi_t = s1 + (0.02 if is_last_shot else -0.008)
        shot_beats = [
            dict(b) for b in camera_beats
            if (
                str(b.get("beat_id") or "").startswith(beat_prefix)
                or (lo_t <= float(b.get("time_s") or 0.0) <= hi_t)
            )
            and str(b.get("beat_id") or "") not in {
                "B1_HOOK_CLOSE", "B1_HOOK_CLOSE_DRIFT", "B1B_REGION_PULLBACK",
                "B1_HOOK_SETTLE", "B1_HOOK_HOLD", "B_END_HOLD",
            }
        ]

        if has_bespoke or dur <= BODY_SHOT_THRESHOLD_S or sid in existing_accent_shots:
            new_beats.extend(shot_beats)
            continue

        # Ensure Phase A/B/C timing fits guardrail passive limit (<2.8s) cleanly even on 5..6.7s shots
        accent_s = float(compiled["accent_start_s"])
        settle_s = float(compiled["settle_start_s"])
        if has_diagram:
            for ov in overlays:
                if str(ov.get("type") or "") in _V18_DIAGRAM_TYPES:
                    # Reveal diagram in Setup -> Accent and exit strictly before Phase C settle
                    diag_delay = 0.24 if dur >= 4.4 else 0.16
                    settle_rel = (settle_s - s0) / max(0.2, dur)
                    diag_end = min(0.79, max(diag_delay + 0.36, settle_rel - 0.02))
                    ov["delay"] = round(diag_delay, 3)
                    ov["end"] = round(diag_end, 3)
        elif accent_s - s0 > 2.45:
            # Anchor accent smoothly near <=2.4s from shot start on long entity shots without diagrams
            accent_s = round(s0 + min(2.40, dur * 0.48), 4)
            settle_s = round(max(accent_s + 0.72, min(s1 - 0.60, s0 + dur * 0.80)), 4)
            for ph in compiled["metadata"]["phases"]:
                if ph["role"] == "setup":
                    ph["end_s"] = accent_s
                elif ph["role"] == "accent":
                    ph["start_s"] = accent_s
                    ph["end_s"] = settle_s
                elif ph["role"] == "settle":
                    ph["start_s"] = settle_s

        # Suppress duplicate competing kinetic headline/popup ONLY when a 3D hero model claims center stage
        filtered_ovs = []
        suppressed_headline = ""
        if shot_hero:
            for ov in overlays:
                if str(ov.get("type") or "") in {"kinetic_headline", "kinetic_popup"}:
                    suppressed_headline = str(
                        ov.get("text") or ov.get("headline") or ov.get("title") or ov.get("label") or ""
                    ).strip()
                    continue
                filtered_ovs.append(ov)
            if suppressed_headline and "overlays" in sh:
                sh["overlays"] = filtered_ovs

        # Resolve geo anchor & hero follow flag for Phase B focal_accent
        fa_end_s = round(s1 - 0.10, 4)
        if is_last_shot and conclusion_banner is not None:
            conc_start = float(conclusion_banner.get("start_s") or (s1 - 1.25))
            # Place Phase B accent clearly before Phase C conclusion_banner settles
            accent_s = round(max(s0 + 1.45, min(accent_s, conc_start - 1.10)), 4)
            settle_s = round(max(accent_s + 0.65, conc_start - 0.05), 4)
            fa_end_s = round(max(accent_s + 0.55, conc_start - 0.08), 4)
            # Update shot's final phase timings to mirror conclusion takeover smoothly
            for ph in compiled["metadata"]["phases"]:
                if ph["role"] == "setup":
                    ph["end_s"] = accent_s
                elif ph["role"] == "accent":
                    ph["start_s"] = accent_s
                    ph["end_s"] = settle_s
                elif ph["role"] == "settle":
                    ph["start_s"] = settle_s

        if fa_end_s - accent_s >= 0.45:
            mid_norm = (accent_s + (settle_s - accent_s) * 0.35) / max(0.1, total_s)
            lon_h, lat_h, alt_h = _sample_hero_pos_at_norm(plan, mid_norm)
            if not shot_hero:
                ed_f = (sh.get("editorial") or {}).get("camera_focus") if isinstance(sh.get("editorial"), dict) else {}
                cam_f = sh.get("camera_focus") if isinstance(sh.get("camera_focus"), dict) else (ed_f if isinstance(ed_f, dict) else {})
                if cam_f.get("lon") is not None and cam_f.get("lat") is not None:
                    lon_h, lat_h, alt_h = float(cam_f["lon"]), float(cam_f["lat"]), 12000.0
                elif shot_beats:
                    b0_ref = shot_beats[min(len(shot_beats) - 1, len(shot_beats) // 2)]
                    lon_h = float(b0_ref.get("lon") or 0.0)
                    lat_h = float(b0_ref.get("lat") or 0.0)
                    alt_h = 12000.0
            if is_last_shot and corridor_pts:
                pt_m = corridor_pts[len(corridor_pts) // 2]
                lon_h, lat_h, alt_h = float(pt_m[0]), float(pt_m[1]), 14000.0
            if not shot_hero and bool(sh.get("overlays")):
                pill_lbl = ""
            else:
                pill_lbl = suppressed_headline.upper()[:38] if suppressed_headline else _format_accent_pill_label(sh, compiled)
            # Keep serious tones free of playful comic accent labels
            focal_accents.append({
                "id": f"fa_{sid}",
                "shot_id": sid,
                "role": "accent",
                "start_s": round(accent_s, 4),
                "settle_s": round(settle_s, 4),
                "end_s": fa_end_s,
                "lon": lon_h,
                "lat": lat_h,
                "alt_m": alt_h,
                "follow_hero": bool(shot_hero and not is_last_shot and not has_diagram),
                "ring_enabled": bool(not has_diagram),
                "accent_kind": str(compiled["accent_kind"]),
                "label": pill_lbl,
                "serious_topic": bool(compiled["serious_topic"]),
                "ring_min_m": 120,
                "ring_max_m": 850000,
            })

        # Compile continuity-preserving Phase A -> Phase B -> Phase C camera beats
        if shot_beats:
            base_b = dict(shot_beats[0])
            end_b = dict(shot_beats[-1])
            rng_start = float(base_b.get("range_m") or end_b.get("range_m") or 4000.0)
            rng_accent = round(max(900.0, rng_start * (0.90 if is_last_shot else 0.86)), 1)
            pitch_accent = round(min(-14.0, float(base_b.get("pitch_deg") or -45.0) - (2.0 if not is_last_shot else 1.5)), 2)

            b_setup = dict(base_b)
            b_setup["beat_id"] = f"B{idx + 1}_SETUP"
            b_setup["time_s"] = round(max(s0 - 0.004, min(s0 + 0.02, float(base_b.get("time_s") or s0))), 4)

            b_accent = dict(end_b)
            b_accent["beat_id"] = f"B{idx + 1}_ACCENT"
            b_accent["time_s"] = round(accent_s, 4)
            b_accent["range_m"] = rng_accent
            b_accent["pitch_deg"] = pitch_accent

            b_settle = dict(b_accent)
            b_settle["beat_id"] = f"B{idx + 1}_SETTLE"
            b_settle["time_s"] = round(settle_s, 4)

            b_hold = dict(b_settle)
            b_hold["beat_id"] = f"B{idx + 1}_HOLD"
            b_hold["time_s"] = round(
                (s1 - 0.002)
                if is_last_shot
                else min(s1 - 0.012, max(settle_s + 0.55, float(end_b.get("time_s") or (s1 - 0.012)))),
                4,
            )
            # Only emit Phase C steady lock (SETTLE == HOLD) so camera does not drift endlessly
            new_beats.extend([b_setup, b_accent, b_settle, b_hold])

    if focal_accents:
        fx["focal_accents"] = focal_accents

    # Preserve sorted contiguous beats ending at B_END_HOLD if present
    end_holds = [b for b in camera_beats if str(b.get("beat_id") or "") == "B_END_HOLD"]
    if end_holds:
        new_beats.append(dict(end_holds[-1]))
    new_beats.sort(key=lambda b: float(b.get("time_s") or 0.0))
    # Ensure strict non-decreasing time_s & drop duplicates at exact same timestamp with inferior priority
    dedup_beats: List[Dict[str, Any]] = []
    for b in new_beats:
        if dedup_beats and abs(float(b["time_s"]) - float(dedup_beats[-1]["time_s"])) < 1e-4:
            if str(b.get("beat_id") or "") == "B_END_HOLD":
                dedup_beats[-1] = b
            continue
        dedup_beats.append(b)
    plan["camera_beats"] = dedup_beats
    plan["body_director_version"] = BODY_DIRECTOR_VERSION
    plan["shots_body_director"] = shots_metadata
    return plan


__all__ = [
    "BODY_DIRECTOR_VERSION",
    "BODY_SHOT_THRESHOLD_S",
    "FOCAL_PRIORITY_ORDER",
    "analyze_vo_semantic_beats",
    "apply_body_director_to_3d_plan",
    "compile_body_shot_plan",
    "is_serious_topic",
]
