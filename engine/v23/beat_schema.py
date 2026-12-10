"""Canonical NarrativeBeat schema, closed vocabularies, and structural validators."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


VISUAL_VERBS: frozenset[str] = frozenset({
    "pull", "push", "block", "split", "lock", "chase", "swallow",
    "bridge", "compare", "reveal", "shrink", "stack", "flow", "squeeze",
})

NARRATIVE_ROLES: frozenset[str] = frozenset({
    "hook", "misdirection", "conflict", "question", "scale_shock",
    "mechanism", "evidence", "reaction", "payoff",
})

STAGE_MODES: frozenset[str] = frozenset({
    "evidence_map", "story_stage", "cutaway", "photo_evidence",
})

CAMERA_INTENTS: frozenset[str] = frozenset({
    "reveal", "follow", "compare", "react",
})

MOTION_PROFILES: frozenset[str] = frozenset({
    "curious_peek", "comic_recoil", "confident_point", "heavy_block",
    "tiny_surprise", "mechanism_explain", "dramatic_reveal", "calm_evidence",
})

SCALE_TIERS: frozenset[str] = frozenset({
    "macro_globe", "regional_map", "local_chokepoint",
    "diagram_stage", "character_closeup",
})

EXPRESSIONS: frozenset[str] = frozenset({
    "neutral", "curious", "surprised", "worried",
    "proud", "annoyed", "skeptical", "relieved",
})

POSES: frozenset[str] = frozenset({
    "point", "inspect", "pull", "push", "hold",
    "dodge", "compare", "celebrate", "facepalm", "recoil",
})

IDENTITY_MODES: frozenset[str] = frozenset({
    "none", "outline", "accent_fill", "flag_badge",
    "character_skin", "short_reveal",
})

SERIOUS_ALLOWED_EXPRESSIONS: frozenset[str] = frozenset({
    "neutral", "worried", "skeptical",
})

SLAPSTICK_POSES: frozenset[str] = frozenset({
    "celebrate", "facepalm", "recoil",
})

REQUIRED_BEAT_FIELDS: tuple[str, ...] = (
    "id",
    "shot_id",
    "start_s",
    "duration_s",
    "narrative_role",
    "focal_subject",
    "visual_verb",
    "stage_mode",
    "camera_intent",
    "character_actions",
    "expression_cues",
    "props",
    "map_evidence",
    "text_cue",
    "sfx_cues",
    "transition_intent",
    "factual_source",
)


@dataclass
class NarrativeBeat:
    """Single sub-shot editorial performance unit inside a spoken shot."""

    id: str
    shot_id: str
    start_s: float
    duration_s: float
    narrative_role: str
    focal_subject: dict[str, Any]
    visual_verb: str
    stage_mode: str
    camera_intent: str
    character_actions: list[dict[str, Any]]
    expression_cues: list[dict[str, Any]]
    props: list[dict[str, Any]]
    map_evidence: dict[str, Any]
    text_cue: dict[str, Any]
    sfx_cues: list[dict[str, Any]]
    transition_intent: dict[str, Any]
    factual_source: dict[str, Any]
    primary_focal: dict[str, Any] = field(default_factory=dict)
    secondary_focal: dict[str, Any] | None = None
    identity_cues: list[dict[str, Any]] = field(default_factory=list)
    motion_profile: str = "curious_peek"
    scale_tier: str = "regional_map"
    timing_confidence: str = "authored_word_locked"
    sensitivity: str = "normal"
    spoken_fact: str = ""
    local_start: float = 0.0
    local_end: float = 1.0
    start_frame: int = 0
    end_frame: int = 0
    editorial_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "NarrativeBeat":
        return cls(
            id=str(raw["id"]),
            shot_id=str(raw["shot_id"]),
            start_s=float(raw["start_s"]),
            duration_s=float(raw["duration_s"]),
            narrative_role=str(raw["narrative_role"]),
            focal_subject=dict(raw.get("focal_subject") or {}),
            visual_verb=str(raw["visual_verb"]),
            stage_mode=str(raw["stage_mode"]),
            camera_intent=str(raw["camera_intent"]),
            character_actions=list(raw.get("character_actions") or []),
            expression_cues=list(raw.get("expression_cues") or []),
            props=list(raw.get("props") or []),
            map_evidence=dict(raw.get("map_evidence") or {}),
            text_cue=dict(raw.get("text_cue") or {}),
            sfx_cues=list(raw.get("sfx_cues") or []),
            transition_intent=dict(raw.get("transition_intent") or {}),
            factual_source=dict(raw.get("factual_source") or {}),
            primary_focal=dict(raw.get("primary_focal") or raw.get("focal_subject") or {}),
            secondary_focal=dict(raw["secondary_focal"]) if isinstance(raw.get("secondary_focal"), dict) else None,
            identity_cues=list(raw.get("identity_cues") or []),
            motion_profile=str(raw.get("motion_profile") or "curious_peek"),
            scale_tier=str(raw.get("scale_tier") or "regional_map"),
            timing_confidence=str(raw.get("timing_confidence") or "authored_word_locked"),
            sensitivity=str(raw.get("sensitivity") or "normal"),
            spoken_fact=str(raw.get("spoken_fact") or ""),
            local_start=float(raw.get("local_start", 0.0)),
            local_end=float(raw.get("local_end", 1.0)),
            start_frame=int(raw.get("start_frame", 0)),
            end_frame=int(raw.get("end_frame", 0)),
            editorial_reason=str(raw.get("editorial_reason") or ""),
        )


def validate_beat(beat: NarrativeBeat | dict[str, Any]) -> list[str]:
    """Validate a single NarrativeBeat against required schema & closed vocabularies."""
    raw = beat.to_dict() if isinstance(beat, NarrativeBeat) else dict(beat)
    errors: list[str] = []
    for key in REQUIRED_BEAT_FIELDS:
        if key not in raw or raw[key] is None:
            errors.append(f"{raw.get('id', '?')}: missing required field '{key}'")
    bid = str(raw.get("id") or "?")
    if float(raw.get("duration_s", 0.0)) <= 0.25:
        errors.append(f"{bid}: duration_s must exceed 0.25s (got {raw.get('duration_s')})")
    if raw.get("narrative_role") not in NARRATIVE_ROLES:
        errors.append(f"{bid}: invalid narrative_role={raw.get('narrative_role')!r}")
    if raw.get("visual_verb") not in VISUAL_VERBS:
        errors.append(f"{bid}: invalid visual_verb={raw.get('visual_verb')!r}")
    if raw.get("stage_mode") not in STAGE_MODES:
        errors.append(f"{bid}: invalid stage_mode={raw.get('stage_mode')!r}")
    if raw.get("camera_intent") not in CAMERA_INTENTS:
        errors.append(f"{bid}: invalid camera_intent={raw.get('camera_intent')!r}")
    if raw.get("motion_profile") and raw.get("motion_profile") not in MOTION_PROFILES:
        errors.append(f"{bid}: invalid motion_profile={raw.get('motion_profile')!r}")
    if raw.get("scale_tier") and raw.get("scale_tier") not in SCALE_TIERS:
        errors.append(f"{bid}: invalid scale_tier={raw.get('scale_tier')!r}")

    sensitivity = str(raw.get("sensitivity") or "normal").lower()
    for expr in raw.get("expression_cues") or []:
        ev = str((expr or {}).get("expression") or "")
        if ev and ev not in EXPRESSIONS:
            errors.append(f"{bid}: unknown expression {ev!r}")
        if sensitivity == "serious" and ev and ev not in SERIOUS_ALLOWED_EXPRESSIONS:
            errors.append(f"{bid}: serious sensitivity forbids expression {ev!r}")
    for act in raw.get("character_actions") or []:
        pose = str((act or {}).get("pose") or "")
        actor = str((act or {}).get("actor") or "")
        if pose and pose not in POSES:
            errors.append(f"{bid}: unknown pose {pose!r}")
        if sensitivity == "serious":
            if pose in SLAPSTICK_POSES:
                errors.append(f"{bid}: serious sensitivity forbids slapstick pose {pose!r}")
            if actor == "CountryActor":
                errors.append(f"{bid}: serious sensitivity forbids CountryActor cartoon gag")
    return errors


def validate_beat_sequence(
    beats: list[NarrativeBeat | dict[str, Any]],
    total_duration_s: float,
    *,
    fps: int = 30,
    tol_s: float | None = None,
) -> list[str]:
    """Verify full beat sequence contiguity (zero gap, zero overlap, exact coverage)."""
    errors: list[str] = []
    if not beats:
        return ["beat sequence is empty"]
    tol = tol_s if tol_s is not None else max(0.05, 1.5 / max(1, int(fps)))
    ordered = [b.to_dict() if isinstance(b, NarrativeBeat) else dict(b) for b in beats]
    ordered.sort(key=lambda item: float(item["start_s"]))
    if abs(float(ordered[0]["start_s"])) > tol:
        errors.append(f"first beat starts at {ordered[0]['start_s']:.3f}s instead of 0.0s")
    for idx, b in enumerate(ordered):
        errors.extend(validate_beat(b))
        if idx > 0:
            prev = ordered[idx - 1]
            prev_end = float(prev["start_s"]) + float(prev["duration_s"])
            cur_start = float(b["start_s"])
            gap = cur_start - prev_end
            if gap < -tol:
                errors.append(f"overlap {gap:.3f}s between {prev['id']} and {b['id']}")
            elif gap > tol:
                errors.append(f"gap {gap:.3f}s between {prev['id']} and {b['id']}")
    last_end = float(ordered[-1]["start_s"]) + float(ordered[-1]["duration_s"])
    if total_duration_s > 0 and abs(last_end - total_duration_s) > max(tol, 0.08):
        errors.append(f"last beat ends at {last_end:.3f}s vs total {total_duration_s:.3f}s")
    return errors
