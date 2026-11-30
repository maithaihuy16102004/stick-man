"""Episode-agnostic visual grammar and semantic camera solver."""
from __future__ import annotations

import re
from typing import Any


def _world(values: list[float]) -> list[float]:
    return [float(values[0]), -float(values[2]), float(values[1])]


def _actor_at(actor: dict[str, Any], time_sec: float) -> list[float]:
    cues = actor.get("performance_cues") or []
    if not cues:
        return _world(actor.get("staging", {}).get("initial_world_pos", [0, 0, 0]))
    left, right = cues[0], cues[-1]
    for cue in cues:
        if float(cue["time"]) <= time_sec:
            left = cue
        if float(cue["time"]) >= time_sec:
            right = cue
            break
    span = max(.001, float(right["time"]) - float(left["time"]))
    amount = max(0.0, min(1.0, (time_sec - float(left["time"])) / span))
    return _world([float(a) + (float(b) - float(a)) * amount for a, b in zip(left["pos"], right["pos"])])


def _interactive_target(package: dict[str, Any]) -> list[float] | None:
    item = package.get("interactive_objects") or {}
    if isinstance(item, list):
        item = item[0] if item else {}
    values = item.get("world_pos") if isinstance(item, dict) else None
    return _world(values) if values else None


def _offset(point: list[float], dx: float, dy: float, dz: float) -> list[float]:
    return [point[0] + dx, point[1] + dy, point[2] + dz]


def _tokens(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", str(value or "").upper()).strip("_")


def _style(package: dict[str, Any]) -> str:
    data = package.get("visual_direction") or package.get("content_style") or {}
    value = data if isinstance(data, str) else " ".join(str(data.get(k, "")) for k in ("grammar", "story_engine", "tone", "pacing"))
    key = _tokens(value)
    if any(word in key for word in ("EMOTION", "HUMAN", "GENTLE", "REVEAL", "LOCAL")):
        return "EMOTIONAL_REVEAL"
    if any(word in key for word in ("EVIDENCE", "EXPLAIN", "CLAIM", "TOPICAL", "DOCUMENTARY")):
        return "EVIDENCE_CHAIN"
    return "CAUSE_AND_EFFECT"


def _purpose(shot: dict[str, Any], index: int, total: int) -> str:
    key = _tokens(" ".join(str(shot.get(k, "")) for k in ("shot_type", "story_purpose", "beat")))
    if index == 0 or "HOOK" in key or "ESTABLISH" in key:
        return "HOOK_ORIENT"
    if any(word in key for word in ("INFORMATION", "INSERT", "EVIDENCE", "INSPECTION", "EXPLAIN")):
        return "REVEAL_EVIDENCE"
    if any(word in key for word in ("REACTION", "EMOTION", "TURNING")):
        return "REACTION_CHANGE"
    if index == total - 1 or any(word in key for word in ("HEROIC", "RESOLUTION", "PAYOFF")):
        return "PAYOFF"
    if any(word in key for word in ("CROWD", "CONSEQUENCE", "ESCALAT")):
        return "ESCALATE_CONSEQUENCE"
    return "ADVANCE_ACTION"


def _grammar(style: str, purpose: str, index: int) -> dict[str, Any]:
    base = {
        "profile": style,
        "narrative_function": purpose,
        "composition": {"subject_third": "left" if index % 2 == 0 else "right",
                        "eyeline_side": "camera_left" if index % 2 == 0 else "camera_right"},
        "depth_layers": ["foreground_occluder", "subject_action", "environment_consequence"],
        "cut_motivation": "new_story_information",
        "continuous_motion": ["character_posture_or_hands", "environmental_secondary_motion"],
    }
    if style == "EMOTIONAL_REVEAL":
        base.update(camera_energy="restrained", lighting_intent="warm_practical_with_cool_private_contrast")
    elif style == "EVIDENCE_CHAIN":
        base.update(camera_energy="demonstrative", lighting_intent="saturated_evidence_separation")
    else:
        base.update(camera_energy="kinetic", lighting_intent="genre_contrast_with_scale_depth")
    return base


def compile_shot_plan(package: dict[str, Any]) -> list[dict[str, Any]]:
    """Resolve story-purpose cameras and attach an auditable visual grammar."""
    actors = package.get("actors") or []
    hero = actors[0] if actors else None
    object_target = _interactive_target(package)
    shots = package.get("shots") or []
    style = _style(package)
    plan = []
    for index, shot in enumerate(shots):
        item, camera = dict(shot), dict(shot["camera"])
        kind = _tokens(shot.get("shot_type"))
        start_time, end_time = [float(value) for value in shot["time_range"]]
        start_actor = _actor_at(hero, start_time) if hero else None
        end_actor = _actor_at(hero, end_time) if hero else None
        purpose = _purpose(shot, index, len(shots))
        source = "DECLARED_CAMERA"
        if ("INFORMATION_INSERT" in kind or purpose == "REVEAL_EVIDENCE") and object_target:
            drift = -.18 if index % 2 else .18
            camera.update(start_pos=_offset(object_target, drift, -4.2, .45), end_pos=_offset(object_target, -drift, -3.35, .25), start_tgt=object_target, end_tgt=object_target, fov=34.0)
            source = "SEMANTIC_INFORMATION_INSERT"
        elif "CROWD" in kind and object_target:
            camera.update(start_pos=_offset(object_target, -3.5, -7.0, 1.8), end_pos=_offset(object_target, -2.2, -5.8, 1.4), start_tgt=_offset(object_target, 0, .8, -.25), end_tgt=_offset(object_target, 0, .5, -.25), fov=44.0)
            source = "SEMANTIC_CROWD_COVERAGE"
        elif ("REACTION" in kind or purpose == "REACTION_CHANGE") and start_actor and end_actor:
            lateral = -.35 if index % 2 else .35
            distance = -3.25 if style == "EMOTIONAL_REVEAL" else -3.65
            camera.update(start_pos=_offset(start_actor, lateral, distance, 1.55), end_pos=_offset(end_actor, -lateral, distance + .45, 1.48), start_tgt=_offset(start_actor, 0, 0, 1.35), end_tgt=_offset(end_actor, 0, 0, 1.35), fov=40.0)
            source = "SEMANTIC_REACTION_CLOSEUP"
        elif "OVER_THE_SHOULDER" in kind and start_actor and object_target:
            camera_pos = _offset(object_target, -2.4 if index % 2 == 0 else 2.4, -4.2, .35)
            camera.update(start_pos=camera_pos, end_pos=_offset(camera_pos, .25, .35, -.05), start_tgt=object_target, end_tgt=object_target, fov=52.0)
            source = "SEMANTIC_OVER_SHOULDER"
        elif ("HEROIC" in kind or purpose == "PAYOFF") and start_actor and end_actor:
            camera.update(start_pos=_offset(start_actor, 0, -4.6, 1.15), end_pos=_offset(end_actor, .25, -3.9, 1.05), start_tgt=_offset(start_actor, 0, 0, 1.35), end_tgt=_offset(end_actor, 0, 0, 1.42), fov=42.0)
            source = "SEMANTIC_HERO_RESOLUTION"
        item.update(camera=camera, camera_solution=source, visual_grammar=_grammar(style, purpose, index))
        plan.append(item)
    return plan


def audit_shot_plan(plan: list[dict[str, Any]]) -> dict[str, Any]:
    """Detect repetitive coverage before an expensive production render."""
    issues: list[str] = []
    purposes = [p.get("visual_grammar", {}).get("narrative_function") for p in plan]
    solutions = [p.get("camera_solution") for p in plan]
    for index in range(1, len(plan)):
        previous, current = plan[index - 1], plan[index]
        if solutions[index] == solutions[index - 1] and previous.get("camera", {}).get("fov") == current.get("camera", {}).get("fov"):
            issues.append(f"shots {index:02d}-{index + 1:02d} repeat camera solution and scale")
    if len(plan) >= 4 and len(set(purposes)) < 3:
        issues.append("shot sequence has fewer than three narrative functions")
    if len(plan) >= 4 and len(set(solutions)) < 3:
        issues.append("shot sequence has fewer than three executed camera solutions")
    return {"status": "PASS" if not issues else "FAIL", "shot_count": len(plan), "narrative_functions": purposes, "camera_solutions": solutions, "issues": issues}
