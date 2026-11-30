"""Shot-aware character asset discovery, validation, and compilation.

The compiler describes what supplied artwork can do. It never redraws a
missing view, invents a facial feature, or upgrades a capability to pass.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ASSET_LEVELS = ("STATIC_2D", "CUTOUT_2D", "MULTIVIEW_2D", "RIGGED_2D", "2.5D_CHARACTER")
SUPPORTED_FORMATS = {"png", "layered_png", "svg", "character_sheet", "multi_view", "rig_manifest"}
COMMERCIAL_LICENSES = {"original", "user_owned", "cc0", "public_domain", "licensed_commercial"}
ACTION_PARTS = {
    "walk": {"torso", "left_upper_leg", "left_lower_leg", "right_upper_leg", "right_lower_leg"},
    "turn": {"head", "neck", "torso"}, "look": {"head", "neck"}, "lean": {"torso"},
    "clutch": {"torso", "left_upper_arm", "left_lower_arm", "left_hand"},
    "hold": {"left_upper_arm", "left_lower_arm", "left_hand"},
    "reach": {"right_upper_arm", "right_lower_arm", "right_hand"},
    "interact": {"right_upper_arm", "right_lower_arm", "right_hand"},
}
PART_ANCHORS = {
    "head": {"head", "neck"}, "neck": {"neck"}, "torso": {"root", "hip"},
    "left_upper_arm": {"left_shoulder", "left_elbow"},
    "left_lower_arm": {"left_elbow", "left_wrist"}, "left_hand": {"left_wrist"},
    "right_upper_arm": {"right_shoulder", "right_elbow"},
    "right_lower_arm": {"right_elbow", "right_wrist"}, "right_hand": {"right_wrist"},
    "left_upper_leg": {"left_hip", "left_knee"}, "left_lower_leg": {"left_knee", "left_ankle"},
    "right_upper_leg": {"right_hip", "right_knee"}, "right_lower_leg": {"right_knee", "right_ankle"},
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve(root: Path, value: str) -> Path:
    target = (root / value).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"character asset escapes episode folder: {value}")
    return target


def _actor_rows(package: dict[str, Any]) -> list[dict[str, Any]]:
    actors = package.get("actors") or package.get("characters") or []
    if isinstance(actors, dict):
        return [{"id": key, **(value if isinstance(value, dict) else {})} for key, value in actors.items()]
    return list(actors)


def _shot_uses_actor(shot: dict[str, Any], actor_id: str, primary_id: str | None) -> bool:
    declared: set[str] = set()
    for key in ("characters", "actor_ids", "actors"):
        value = shot.get(key) or []
        declared.update(str(item) for item in (value if not isinstance(value, dict) else value.keys()))
    if actor_id in declared or actor_id in (shot.get("actions") or {}):
        return True
    text = " ".join(str(shot.get(key, "")) for key in
                    ("story_purpose", "description", "visual", "subject", "character_id")).lower()
    return (actor_id.lower() in text or
            (actor_id == primary_id and any(token in text for token in
             ("protagonist", "character", "individual", "reaction", "resolution", "decision"))))


def analyze_character_requirements(package: dict[str, Any], actor_id: str) -> dict[str, Any]:
    """Derive the minimum character capability from actual shots and cues."""
    actor = next((row for row in _actor_rows(package)
                  if str(row.get("id") or row.get("character_id")) == actor_id), {})
    primary = str(package.get("primary_pov_character_id") or "") or None
    shots = [shot for shot in package.get("shots", []) if _shot_uses_actor(shot, actor_id, primary)]
    views: set[str] = set()
    parts: set[str] = set()
    anchors: set[str] = set()
    expressions: set[str] = set()
    actions: set[str] = set()
    interactions: set[str] = set()
    shot_rows: list[dict[str, Any]] = []
    cues = actor.get("performance_cues") or []
    for shot in shots:
        text = " ".join(str(shot.get(key, "")) for key in
                        ("shot_type", "story_purpose", "description", "visual")).lower()
        shot_views = {str(item).lower() for item in shot.get("required_views", [])}
        explicit = shot.get("view") or shot.get("character_view")
        if explicit:
            shot_views.add(str(explicit).lower())
        if "over_the_shoulder" in text or "over-the-shoulder" in text:
            shot_views.add("three_quarter_back")
        elif "profile" in text:
            shot_views.add("profile")
        elif any(token in text for token in ("reaction", "close", "medium")):
            shot_views.add("three_quarter")
        else:
            shot_views.add("front")
        views.update(shot_views)
        time_range = shot.get("time_range") or [float("-inf"), float("inf")]
        local_actions: list[str] = []
        for cue in cues:
            if float(time_range[0]) <= float(cue.get("time", 0)) <= float(time_range[1]):
                local_actions.append(str(cue.get("action", "idle")).lower())
                if cue.get("eyeline"):
                    expressions.add("directed_eyeline")
        explicit_actions = (shot.get("actions") or {}).get(actor_id, [])
        local_actions.extend(str(item.get("action", "idle")).lower() for item in explicit_actions)
        for action in local_actions:
            actions.add(action)
            matched = False
            for token, required in ACTION_PARTS.items():
                if token in action:
                    parts.update(required)
                    matched = True
            if not matched and action != "idle":
                parts.add("torso")
            if any(token in action for token in ("clutch", "hold", "reach", "interact", "attach")):
                interactions.add("prop_attachment")
        if "reaction" in text or "emotional" in text:
            expressions.add("reaction")
        shot_rows.append({"shot_id": shot.get("shot_id") or shot.get("id"),
                          "views": sorted(shot_views), "actions": sorted(local_actions)})
    if not shots:
        views.add("front")
    for part in parts:
        anchors.update(PART_ANCHORS.get(part, set()))
    if interactions:
        anchors.add("prop_attachment")
    minimum = "STATIC_2D"
    if parts:
        minimum = "CUTOUT_2D"
    if any(view != "front" for view in views):
        minimum = "MULTIVIEW_2D"
    if parts and (expressions or interactions or len(actions) >= 2):
        minimum = "RIGGED_2D"
    if any(str(shot.get("character_space", "")).upper() == "2.5D" for shot in shots):
        minimum = "2.5D_CHARACTER"
    return {"character_id": actor_id, "minimum_level": minimum, "views": sorted(views),
            "parts": sorted(parts), "anchors": sorted(anchors), "expressions": sorted(expressions),
            "actions": sorted(actions), "interactions": sorted(interactions), "shots": shot_rows}


def discover_character_assets(episode: Path, actor_id: str) -> dict[str, Any]:
    """Inventory likely local sources before reporting an asset as missing."""
    episode = episode.resolve()
    repository = episode.parents[1] if episode.parent.name.lower() == "episodes" else episode.parent
    roots = [repository / "assets", repository / "episodes", episode]
    matches: list[dict[str, Any]] = []
    seen: set[Path] = set()
    needles = {actor_id.lower(), actor_id.lower().removeprefix("char_")}
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if (not path.is_file() or path.suffix.lower() not in
                    {".png", ".svg", ".json", ".psd", ".kra", ".blend"} or path in seen):
                continue
            seen.add(path)
            name_hit = any(needle and needle in path.name.lower() for needle in needles)
            content_hit = False
            if path.suffix.lower() == ".json" and path.stat().st_size <= 5_000_000:
                try:
                    content_hit = actor_id.lower() in path.read_text(encoding="utf-8").lower()
                except (OSError, UnicodeError):
                    pass
            if name_hit or content_hit:
                matches.append({"path": str(path.relative_to(repository)).replace("\\", "/"),
                                "kind": path.suffix.lower().lstrip("."),
                                "matched_by": "name" if name_hit else "json_reference"})
    return {"character_id": actor_id, "searched_roots": [str(root) for root in roots],
            "candidates": sorted(matches, key=lambda row: row["path"])}


def _anchor_valid(value: Any) -> bool:
    if not isinstance(value, dict) or value.get("verified") is not True:
        return False
    point = value.get("point") or value.get("position")
    return (isinstance(point, list) and len(point) in {2, 3}
            and all(isinstance(item, (int, float)) for item in point))


def _rank(level: str) -> int:
    return ASSET_LEVELS.index(level) if level in ASSET_LEVELS else -1


def compile_character_assets(episode: Path, manifest_path: Path,
                             requirements: dict[str, Any] | None = None,
                             release_mode: str = "PRODUCTION_RELEASE") -> dict[str, Any]:
    episode = episode.resolve()
    source = json.loads(manifest_path.read_text(encoding="utf-8"))
    requirements = requirements or {"minimum_level": "STATIC_2D", "views": ["front"],
                                    "parts": [], "anchors": [], "expressions": []}
    asset_format = str(source.get("format", "")).lower()
    level = str(source.get("asset_level", "")).upper()
    errors: list[str] = []
    if level not in ASSET_LEVELS:
        errors.append(f"unsupported asset_level: {level or '<missing>'}")
    elif _rank(level) < _rank(str(requirements.get("minimum_level", "STATIC_2D"))):
        errors.append(f"shot capability mismatch: requires {requirements['minimum_level']}, provides {level}")
    if asset_format not in SUPPORTED_FORMATS:
        errors.append(f"unsupported format: {asset_format or '<missing>'}")
    provenance = source.get("provenance") or {}
    rights = source.get("rights") or {}
    if not provenance.get("source"):
        errors.append("missing provenance.source")
    if not provenance.get("version"):
        errors.append("missing provenance.version")
    if not rights.get("copyright_owner"):
        errors.append("missing rights.copyright_owner")
    license_name = str(rights.get("license", provenance.get("license", ""))).lower()
    if not license_name:
        errors.append("missing rights.license")
    if release_mode == "PRODUCTION_RELEASE":
        if rights.get("commercial_use") is not True or license_name not in COMMERCIAL_LICENSES:
            errors.append(f"license not approved for commercial production: {license_name or '<missing>'}")
    elif rights.get("internal_preview") is not True and license_name not in COMMERCIAL_LICENSES:
        errors.append("license scope does not permit internal preview")
    views = source.get("views") or {}
    missing = sorted(set(requirements.get("views", [])) - set(views))
    if missing:
        errors.append("missing shot-required views: " + ", ".join(missing))
    layers = source.get("layers") or {}
    missing = sorted(set(requirements.get("parts", [])) - set(layers))
    if missing:
        errors.append("missing shot-required layers: " + ", ".join(missing))
    expressions = source.get("expressions") or {}
    missing = sorted(set(requirements.get("expressions", [])) - set(expressions))
    if missing:
        errors.append("missing shot-required expressions: " + ", ".join(missing))
    features = source.get("features") or {}
    for feature in requirements.get("features", []):
        if features.get(feature) is not True:
            errors.append(f"feature mismatch: shot requires {feature}, character DNA declares it absent")
    files: dict[str, dict[str, Any]] = {}
    for group_name, group in (("views", views), ("layers", layers), ("expressions", expressions)):
        for key, value in group.items():
            relative = value.get("path") if isinstance(value, dict) else value
            if not relative:
                errors.append(f"missing {group_name}.{key} path")
                continue
            path = _resolve(episode, str(relative))
            if not path.is_file():
                errors.append(f"missing {group_name}.{key}: {relative}")
                continue
            files[f"{group_name}.{key}"] = {"path": str(path.relative_to(episode)).replace("\\", "/"),
                                                   "sha256": _sha256(path), "size": path.stat().st_size}
    anchors = source.get("anchors") or {}
    for required in requirements.get("anchors", []):
        if required not in anchors:
            errors.append(f"missing shot-required anchor: {required}")
        elif not _anchor_valid(anchors[required]):
            errors.append(f"unverified or invalid anchor geometry: {required}")
    if features.get("brows") is False and "brows" in layers:
        errors.append("feature mismatch: character DNA declares brows absent but a brows layer was supplied")
    if errors:
        raise ValueError("character asset compilation failed: " + "; ".join(errors))
    compiled = {"schema": "vebay.character-asset.v2", "character_id": source.get("character_id"),
                "asset_level": level, "format": asset_format, "status": "VERIFIED",
                "verified_for": requirements, "provenance": provenance, "rights": rights,
                "files": files, "views": views, "layers": layers, "features": features,
                "anchors": anchors, "expressions": expressions, "constraints": source.get("constraints") or {}}
    output = episode / "generated" / "character_rigs"
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{compiled['character_id']}.rig.json").write_text(
        json.dumps(compiled, ensure_ascii=False, indent=2), encoding="utf-8")
    return compiled


def compile_episode_characters(episode: Path, package: dict[str, Any], mode: str) -> list[dict[str, Any]]:
    if mode == "SMOKE_TEST":
        return []
    actors = _actor_rows(package)
    if not actors:
        raise ValueError("character asset preflight failed: no actors declared in episode package")
    compiled: list[dict[str, Any]] = []
    missing: list[str] = []
    for actor in actors:
        actor_id = str(actor.get("id") or actor.get("character_id") or "<unnamed>")
        requirements = analyze_character_requirements(package, actor_id)
        relative = actor.get("character_asset_manifest")
        if not relative:
            discovery = discover_character_assets(episode, actor_id)
            candidates = ", ".join(row["path"] for row in discovery["candidates"]) or "none"
            missing.append(f"{actor_id}: missing character_asset_manifest; required level "
                           f"{requirements['minimum_level']}, views {requirements['views']}, "
                           f"layers {requirements['parts']}, anchors {requirements['anchors']}; "
                           f"discovery candidates: {candidates}")
            continue
        manifest = _resolve(episode, str(relative))
        if not manifest.is_file():
            missing.append(f"{actor_id}: missing character asset manifest file: {relative}")
            continue
        rig = compile_character_assets(episode, manifest, requirements, mode)
        if rig.get("character_id") != actor_id:
            missing.append(f"{actor_id}: manifest character_id mismatch: {rig.get('character_id') or '<missing>'}")
            continue
        compiled.append(rig)
    if missing:
        raise ValueError("character asset preflight failed: " + "; ".join(missing))
    return compiled
