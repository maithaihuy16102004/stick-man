"""Deterministic & authored NarrativeBeat compiler for VEBAY V23."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from .beat_schema import (
    MOTION_PROFILES,
    NARRATIVE_ROLES,
    SERIOUS_ALLOWED_EXPRESSIONS,
    SLAPSTICK_POSES,
    STAGE_MODES,
    VISUAL_VERBS,
    NarrativeBeat,
    validate_beat_sequence,
)


_SERIOUS_KEYWORDS = (
    "chien tranh", "xung dot", "tu vong", "thiet mang", "thien tai",
    "tham hoa", "nan nhan", "tan pha", "diet chung", "tranh chap chu quyen",
    "duong luoi bo", "hoang sa", "truong sa",
    "war", "casualt", "death", "genocide", "disaster", "tragedy",
)

_DEFAULT_VERB_MOTION: dict[str, str] = {
    "pull": "comic_recoil",
    "push": "heavy_block",
    "block": "heavy_block",
    "split": "dramatic_reveal",
    "lock": "confident_point",
    "chase": "tiny_surprise",
    "swallow": "comic_recoil",
    "bridge": "confident_point",
    "compare": "mechanism_explain",
    "reveal": "curious_peek",
    "shrink": "tiny_surprise",
    "stack": "heavy_block",
    "flow": "calm_evidence",
    "squeeze": "heavy_block",
}


def _fold(text: Any) -> str:
    norm = unicodedata.normalize("NFD", str(text or ""))
    clean = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    return clean.replace("đ", "d").replace("Đ", "D").casefold()


def detect_sensitivity(text: Any, map_layer: dict[str, Any] | None = None) -> str:
    """Detect sensitive subjects (war, tragedy, casualties, disasters, disputed zones)."""
    folded = _fold(text)
    if any(kw in folded for kw in _SERIOUS_KEYWORDS):
        return "serious"
    ml = map_layer or {}
    if ml.get("disputed_areas") or ml.get("conflict_zones"):
        return "serious"
    return "normal"


def apply_humor_guard(beat: NarrativeBeat, *, sensitivity: str) -> NarrativeBeat:
    """Enforce SENSITIVE_HUMOR_SUPPRESSION on serious topics without mutating fact."""
    beat.sensitivity = sensitivity
    if sensitivity != "serious":
        return beat
    clamped_expr: list[dict[str, Any]] = []
    for item in beat.expression_cues:
        row = dict(item)
        expr = str(row.get("expression") or "neutral")
        if expr not in SERIOUS_ALLOWED_EXPRESSIONS:
            row["expression"] = "worried" if expr in {"surprised", "annoyed"} else "neutral"
        clamped_expr.append(row)
    beat.expression_cues = clamped_expr

    safe_actions: list[dict[str, Any]] = []
    for item in beat.character_actions:
        row = dict(item)
        if str(row.get("actor") or "") == "CountryActor":
            continue
        if str(row.get("pose") or "") in SLAPSTICK_POSES:
            row["pose"] = "hold" if row.get("pose") != "celebrate" else "point"
        safe_actions.append(row)
    beat.character_actions = safe_actions

    safe_identities: list[dict[str, Any]] = []
    for item in beat.identity_cues:
        row = dict(item)
        if str(row.get("mode") or "") == "character_skin":
            row["mode"] = "outline"
        safe_identities.append(row)
    beat.identity_cues = safe_identities

    if beat.motion_profile in {"comic_recoil", "tiny_surprise"}:
        beat.motion_profile = "calm_evidence"
    return beat


def _compact_words(text: str, max_words: int = 8) -> str:
    words = [w for w in str(text or "").strip().split() if w]
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]).rstrip(",;:") + "..."


def _clause_splits(voice_text: str, target_count: int) -> list[str]:
    raw_parts = [
        p.strip() for p in re.split(r"(?<=[,;:\?\!])\s+|(?:\s+(?:nên|mà|rồi|vì|nhưng|khi)\s+)", voice_text.strip())
        if p and p.strip()
    ]
    if not raw_parts:
        return [voice_text.strip() or "Khám phá bản đồ"] * target_count
    while len(raw_parts) < target_count:
        idx = max(range(len(raw_parts)), key=lambda i: len(raw_parts[i].split()))
        words = raw_parts[idx].split()
        if len(words) < 4:
            break
        mid = len(words) // 2
        raw_parts[idx:idx + 1] = [" ".join(words[:mid]), " ".join(words[mid:])]
    while len(raw_parts) > target_count:
        smallest = min(range(len(raw_parts) - 1), key=lambda i: len(raw_parts[i]) + len(raw_parts[i + 1]))
        raw_parts[smallest:smallest + 2] = [f"{raw_parts[smallest]} {raw_parts[smallest + 1]}"]
    return raw_parts


def _load_envelope(folder: Path) -> list[float]:
    env_path = folder / "audio" / "speech_envelope.json"
    if not env_path.is_file():
        return []
    try:
        raw = json.loads(env_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            vals = raw.get("envelope") or raw.get("values") or []
            return [float(v) for v in vals]
        if isinstance(raw, list):
            return [float(v) for v in raw]
    except (OSError, ValueError, TypeError):
        return []
    return []


def _choose_auto_splits(shot: dict[str, Any], envelope: list[float], fps: int, n_beats: int) -> list[tuple[float, float]]:
    """Split a shot into n_beats normalized intervals biased to speech-envelope breath valleys."""
    if n_beats <= 1:
        return [(0.0, 1.0)]
    s0 = int(shot.get("start_frame", 0))
    s1 = max(s0 + n_beats * 4, int(shot.get("end_frame", s0 + fps * 4)))
    cuts = [0.0]
    for b in range(1, n_beats):
        ideal = b / float(n_beats)
        best = ideal
        if envelope and len(envelope) > s1:
            span_f = max(1, s1 - s0)
            lo_f = s0 + int(max(cuts[-1] + 0.14, ideal - 0.08) * span_f)
            hi_f = s0 + int(min(1.0 - (n_beats - b) * 0.14, ideal + 0.08) * span_f)
            if hi_f > lo_f:
                valley_idx = min(range(lo_f, hi_f + 1), key=lambda i: float(envelope[i]))
                best = round((valley_idx - s0) / float(span_f), 4)
        cuts.append(max(cuts[-1] + 0.14, min(0.90, best)))
    cuts.append(1.0)
    return [(round(cuts[i], 4), round(cuts[i + 1], 4)) for i in range(n_beats)]


def _infer_auto_verb(clause_text: str, role: str) -> tuple[str, float]:
    """Infer safe visual_verb + confidence without fabricating humor."""
    f = _fold(clause_text)
    if any(k in f for k in ("cat", "tach", "xuyen", "noi")):
        return ("split", 0.85)
    if any(k in f for k in ("hep", "siet", "chat", "kenh")):
        return ("squeeze", 0.88)
    if any(k in f for k in ("chay", "dong", "song", "bien", "tau")):
        return ("flow", 0.84)
    if any(k in f for k in ("cao", "sau", "hon", "gap", "so")):
        return ("compare", 0.82)
    if role in {"hook", "misdirection"}:
        return ("reveal", 0.78)
    return ("reveal", 0.65)


def _compile_auto_shot_beats(
    shot: dict[str, Any],
    shot_idx: int,
    total_shots: int,
    *,
    fps: int,
    envelope: list[float],
    map_layer: dict[str, Any],
    sensitivity: str,
    seed: int,
) -> list[NarrativeBeat]:
    """Fallback deterministic beat compiler for unseen episodes without narrative_beats.json."""
    shot_id = str(shot["id"])
    sf = int(shot.get("start_frame", 0))
    ef = max(sf + 2, int(shot.get("end_frame", sf + fps * 4)))
    shot_dur = (ef - sf) / max(1, fps)
    n_beats = 4 if (shot_idx == 0 or shot_dur >= 5.2) else 3
    spans = _choose_auto_splits(shot, envelope, fps, n_beats)
    voice = str(shot.get("voice") or shot.get("narration") or "")
    clauses = _clause_splits(voice, n_beats)
    countries = [str(c.get("iso_a3") or "").upper() for c in (map_layer.get("countries") or []) if c.get("iso_a3")]

    role_cycle = (
        ["hook", "scale_shock", "evidence", "reaction"]
        if shot_idx == 0
        else (["question", "mechanism", "reaction"] if shot_idx < total_shots - 1 else ["evidence", "scale_shock", "payoff"])
    )
    out: list[NarrativeBeat] = []
    for b_i, ((l0, l1), clause) in enumerate(zip(spans, clauses)):
        role = role_cycle[min(b_i, len(role_cycle) - 1)]
        verb, conf = _infer_auto_verb(clause, role)
        if conf < 0.70:
            stage_mode = "evidence_map"
            verb = "reveal"
        elif role in {"hook", "reaction", "payoff"} and sensitivity != "serious":
            stage_mode = "story_stage"
        elif role == "mechanism":
            stage_mode = "cutaway"
        else:
            stage_mode = "evidence_map"
        if stage_mode not in STAGE_MODES:
            stage_mode = "evidence_map"

        if role in {"hook", "reaction", "payoff"}:
            scale_tier = "character_closeup" if stage_mode == "story_stage" else "local_chokepoint"
        elif stage_mode in {"cutaway", "photo_evidence"}:
            scale_tier = "diagram_stage"
        else:
            scale_tier = "macro_globe" if (shot_idx == 0 and b_i == 2) else "regional_map"

        expr = "curious" if role in {"hook", "question"} else ("proud" if role == "payoff" else ("worried" if verb in {"squeeze", "block"} else "surprised"))
        pose = "inspect" if role in {"hook", "question"} else ("point" if role in {"payoff", "scale_shock"} else "compare")
        has_actor = stage_mode == "story_stage" or role in {"hook", "reaction", "payoff"}
        char_actions = (
            [{"actor": "VaryAstronautRig", "pose": pose, "anchor": [0.24, 0.56], "target_anchor": [0.56, 0.44]}]
            if has_actor else []
        )
        expr_cues = (
            [{"actor": "VaryAstronautRig", "expression": expr}]
            if has_actor else []
        )
        id_cues: list[dict[str, Any]] = []
        for iso in countries:
            mode = "short_reveal" if (role == "evidence" and b_i == 2) else ("accent_fill" if stage_mode == "evidence_map" else "outline")
            id_cues.append({"iso_a3": iso, "mode": mode})

        b_sf = sf + round(l0 * (ef - sf))
        b_ef = ef if b_i == len(spans) - 1 else sf + round(l1 * (ef - sf))
        b_start = round(b_sf / fps, 4)
        b_dur = round(max(0.35, (b_ef - b_sf) / fps), 4)
        beat = NarrativeBeat(
            id=f"{shot_id}_B{b_i + 1:02d}",
            shot_id=shot_id,
            start_s=b_start,
            duration_s=b_dur,
            narrative_role=role if role in NARRATIVE_ROLES else "evidence",
            focal_subject={"kind": "actor" if has_actor else "map_feature", "label": _compact_words(clause, 4), "anchor": [0.52, 0.45]},
            visual_verb=verb if verb in VISUAL_VERBS else "reveal",
            stage_mode=stage_mode,
            camera_intent="react" if role == "reaction" else ("compare" if verb == "compare" else ("follow" if verb == "flow" else "reveal")),
            character_actions=char_actions,
            expression_cues=expr_cues,
            props=[],
            map_evidence={"shot_id": shot_id, "scale_tier": scale_tier},
            text_cue={"text": _compact_words(clause, 7), "position": "top", "reveal_mode": "clause_sync"},
            sfx_cues=[],
            transition_intent={"kind": "match_cut" if b_i > 0 else "hook_open", "reason": role},
            factual_source={"script_shot": shot_id, "verbatim": clause},
            primary_focal={"kind": "actor" if has_actor else "map_feature", "anchor": [0.52, 0.45]},
            secondary_focal={"kind": "text_cue", "anchor": [0.50, 0.21]},
            identity_cues=id_cues,
            motion_profile=_DEFAULT_VERB_MOTION.get(verb, "curious_peek"),
            scale_tier=scale_tier,
            timing_confidence="envelope_estimated" if envelope else "clause_fallback",
            sensitivity=sensitivity,
            spoken_fact=clause,
            local_start=l0,
            local_end=l1,
            start_frame=b_sf,
            end_frame=b_ef,
        )
        out.append(apply_humor_guard(beat, sensitivity=sensitivity))
    return out


def compile_narrative_beats(
    timeline: dict[str, Any],
    folder: Path,
    preset: dict[str, Any] | None = None,
    *,
    seed: int = 23,
) -> dict[str, Any]:
    """Compile episode-local or fallback sub-shot NarrativeBeats locked to WAV shot timings."""
    fps = max(1, int(timeline.get("fps") or 60))
    shots = list(timeline.get("shots") or [])
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    envelope = _load_envelope(folder)
    authored_path = folder / "narrative_beats.json"
    authored_by_shot: dict[str, list[dict[str, Any]]] = {}
    authored_mode = False
    if authored_path.is_file():
        try:
            payload = json.loads(authored_path.read_text(encoding="utf-8"))
            for row in payload.get("beats") or []:
                sid = str(row.get("shot_id") or "")
                if sid:
                    authored_by_shot.setdefault(sid, []).append(dict(row))
            authored_mode = bool(authored_by_shot)
        except (OSError, ValueError):
            authored_by_shot = {}

    compiled: list[NarrativeBeat] = []
    for s_idx, shot in enumerate(shots):
        sid = str(shot["id"])
        sf = int(shot.get("start_frame", 0))
        ef = max(sf + 2, int(shot.get("end_frame", sf + fps * 4)))
        voice = str(shot.get("voice") or shot.get("narration") or "")
        visual = str(shot.get("visual") or "")
        sensitivity = detect_sensitivity(f"{voice} {visual}", map_layer)

        templates = authored_by_shot.get(sid)
        if templates:
            templates = sorted(templates, key=lambda r: float(r.get("local_start", 0.0)))
            n_t = len(templates)
            for idx_t, tpl in enumerate(templates):
                l0 = float(tpl.get("local_start", idx_t / n_t))
                l1 = float(tpl.get("local_end", (idx_t + 1) / n_t))
                l0 = max(0.0, min(1.0, l0))
                l1 = max(l0 + 0.05, min(1.0, l1))
                b_sf = sf if idx_t == 0 else compiled[-1].end_frame
                b_ef = ef if idx_t == n_t - 1 else min(ef - 1, max(b_sf + 2, sf + round(l1 * (ef - sf))))
                b_start = round(b_sf / fps, 4)
                b_dur = round((b_ef - b_sf) / fps, 4)
                beat_dict = dict(tpl)
                beat_dict.update({
                    "id": str(tpl.get("id") or f"{sid}_B{idx_t + 1:02d}"),
                    "shot_id": sid,
                    "start_s": b_start,
                    "duration_s": b_dur,
                    "local_start": round((b_sf - sf) / max(1, ef - sf), 4),
                    "local_end": round((b_ef - sf) / max(1, ef - sf), 4),
                    "start_frame": b_sf,
                    "end_frame": b_ef,
                    "timing_confidence": str(tpl.get("timing_confidence") or "authored_word_locked"),
                    "sensitivity": str(tpl.get("sensitivity") or sensitivity),
                })
                beat = NarrativeBeat.from_dict(beat_dict)
                compiled.append(apply_humor_guard(beat, sensitivity=sensitivity))
        else:
            compiled.extend(
                _compile_auto_shot_beats(
                    shot, s_idx, len(shots),
                    fps=fps, envelope=envelope, map_layer=map_layer,
                    sensitivity=sensitivity, seed=seed + s_idx,
                )
            )

    total_frames = int(timeline.get("total_frames") or (shots[-1]["end_frame"] if shots else 0))
    total_dur_s = total_frames / fps
    errors = validate_beat_sequence(compiled, total_dur_s, fps=fps)
    return {
        "schema": "vebay.v23.narrative-beats.v1",
        "authored_source": str(authored_path.relative_to(folder).as_posix()) if authored_mode else "auto_fallback",
        "fps": fps,
        "total_duration_s": round(total_dur_s, 4),
        "seed": int(seed),
        "beats": [b.to_dict() for b in compiled],
        "validation_errors": errors,
    }
