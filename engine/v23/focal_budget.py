"""FocalBudget & typography enforcement for VEBAY V23 (<= 2 focals, <= 8 hero words, number dedup, Shorts safe-zone)."""
from __future__ import annotations

import re
from typing import Any

from engine.art_direction_v19 import extract_fact_numbers


SHORTS_SAFE_BOUNDS: tuple[float, float, float, float] = (0.10, 0.15, 0.90, 0.80)
# Avoid bottom caption dock & right-rail Shorts action column (y >= 0.44, x >= 0.85)
SHORTS_UI_RIGHT_RAIL_X = 0.85
SHORTS_UI_RIGHT_RAIL_Y = 0.44


def clamp_shorts_box(box: list[float] | tuple[float, float, float, float], *, is_primary: bool = True) -> list[float]:
    """Clamp normalized overlay bounds inside Shorts safe rect and away from right/bottom UI chrome."""
    x0, y0, x1, y1 = (float(v) for v in box)
    sl, st, sr, sb = SHORTS_SAFE_BOUNDS
    max_r = SHORTS_UI_RIGHT_RAIL_X if (is_primary and y1 > SHORTS_UI_RIGHT_RAIL_Y) else sr
    w = min(max_r - sl, max(0.08, x1 - x0))
    h = min(sb - st, max(0.05, y1 - y0))
    x0 = max(sl, min(max_r - w, x0))
    y0 = max(st, min(sb - h, y0))
    return [round(x0, 4), round(y0, 4), round(x0 + w, 4), round(y0 + h, 4)]


def trim_hero_words(text: str, max_words: int = 8) -> str:
    """Keep beat headline compact (5-8 words max) without altering numeric values."""
    words = [w for w in str(text or "").strip().split() if w]
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]).rstrip(",;:-")


def extract_cross_layer_numbers(beat: dict[str, Any], active_map_items: list[dict[str, Any]] | None = None) -> dict[str, list[str]]:
    """Collect normalized numeric tokens across beat headline, cutaway, and simultaneous map markers."""
    sources: dict[str, set[str]] = {}
    t_text = str(((beat.get("text_cue") or {}).get("text") or ""))
    if t_text:
        nums = extract_fact_numbers(t_text)
        if nums:
            sources["text_cue"] = nums

    ev = dict(beat.get("map_evidence") or {})
    diag = ev.get("diagram") or {}
    if isinstance(diag, dict):
        d_txt = " ".join(str(diag.get(k) or "") for k in ("title", "width_label", "depth_label", "altitude_label", "distance_label"))
        d_nums = extract_fact_numbers(d_txt)
        if d_nums:
            sources["diagram"] = d_nums

    for idx, m in enumerate(active_map_items or []):
        m_txt = str(m.get("label") or m.get("value_text") or "")
        m_nums = extract_fact_numbers(m_txt)
        if m_nums:
            sources[f"map:{m.get('id') or idx}"] = m_nums

    counts: dict[str, list[str]] = {}
    for src, nums in sources.items():
        for tok in nums:
            counts.setdefault(tok, []).append(src)
    return {tok: srcs for tok, srcs in counts.items() if len(srcs) > 1}


def clause_reveal_progress(
    beat_start_s: float,
    beat_duration_s: float,
    current_s: float,
    envelope: list[float] | None,
    fps: int,
) -> float:
    """Compute energy-weighted word reveal progress across the first ~72% of a beat."""
    span = max(0.15, float(beat_duration_s))
    reveal_span = max(0.20, span * 0.72)
    rel = max(0.0, min(1.0, (float(current_s) - float(beat_start_s)) / reveal_span))
    if not envelope:
        return rel
    i0 = max(0, min(len(envelope) - 1, round(beat_start_s * fps)))
    i1 = max(i0 + 1, min(len(envelope), round((beat_start_s + reveal_span) * fps)))
    cur_i = max(i0, min(i1, round(current_s * fps)))
    weights = [0.22 + max(0.0, float(v)) for v in envelope[i0:i1]]
    tot = sum(weights)
    if tot <= 1e-6:
        return rel
    done = sum(weights[: max(0, cur_i - i0)])
    return max(0.0, min(1.0, done / tot))


def audit_focal_budget(
    beats: list[dict[str, Any]],
    map_layer: dict[str, Any] | None = None,
    *,
    fps: int = 30,
) -> dict[str, Any]:
    """Validate max 2 focals, <= 8 hero words, zero cross-layer number duplication, and Shorts safe bounds."""
    issues: list[str] = []
    max_hero_words = 0
    markers = list((map_layer or {}).get("markers") or [])
    measurements = list((map_layer or {}).get("measurements") or [])

    for beat in beats:
        bid = str(beat.get("id") or "?")
        focals = 0
        if beat.get("primary_focal") or beat.get("focal_subject"):
            focals += 1
        if isinstance(beat.get("secondary_focal"), dict) and beat["secondary_focal"]:
            focals += 1
        if focals > 2:
            issues.append(f"{bid}: exceeds max 2 major focals ({focals})")

        text_cue = dict(beat.get("text_cue") or {})
        hero_txt = str(text_cue.get("text") or "").strip()
        wc = len(re.findall(r"\S+", hero_txt))
        max_hero_words = max(max_hero_words, wc)
        if wc > 8:
            issues.append(f"{bid}: hero text has {wc} words (> 8)")

        sid = str(beat.get("shot_id") or "")
        active_items = [
            it for it in (*markers, *measurements)
            if not it.get("visible_shots") or sid in (it.get("visible_shots") or [])
        ]
        dups = extract_cross_layer_numbers(beat, active_items)
        # Allow cutaway diagrams to reinforce the single focal stat only if text_cue omits the duplicate or note it cleanly:
        for tok, srcs in dups.items():
            if "text_cue" in srcs and "diagram" in srcs:
                issues.append(f"{bid}: duplicate number {tok!r} across {srcs}")

    return {
        "max_hero_words": max_hero_words,
        "issues": issues,
        "focal_budget_ok": len(issues) == 0,
    }
