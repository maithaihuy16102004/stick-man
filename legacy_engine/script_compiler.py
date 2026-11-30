"""Compile explicit episode JSON into a checked, format-aware shot specification."""
from __future__ import annotations
import json
from pathlib import Path

FORMATS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
PHASES = ("notice", "prepare", "contact_change", "reaction")


def compile_script(path: Path) -> dict:
    if path.suffix.lower() != ".json":
        raise ValueError("Use script.json with explicit shots; free-form Markdown cannot be timed safely yet")
    source = json.loads(path.read_text(encoding="utf-8"))
    aspect = source.get("format", "9:16")
    if aspect not in FORMATS:
        raise ValueError("format must be 9:16 or 16:9")
    fps = source.get("fps", 30)
    if fps not in (30, 60):
        raise ValueError("fps must be 30 or 60")
    shots = source.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("script needs a non-empty shots list")
    ids = set()
    for shot in shots:
        identifier = shot.get("id")
        if not identifier or identifier in ids:
            raise ValueError(f"missing or duplicate shot id: {identifier}")
        ids.add(identifier)
        if not shot.get("voice") or not shot.get("visual"):
            raise ValueError(f"{identifier}: voice and visual are required")
        motion = shot.get("motion", {})
        if any(not motion.get(phase) for phase in PHASES):
            raise ValueError(f"{identifier}: motion requires {', '.join(PHASES)}")
        if shot.get("camera", {}).get("easing") == "linear":
            raise ValueError(f"{identifier}: linear camera easing is prohibited")
        if shot.get("guardrails", {}).get("vacuum") and shot.get("sfx"):
            raise ValueError(f"{identifier}: vacuum scene cannot have audible SFX")
    width, height = FORMATS[aspect]
    return {"episode_id": source.get("episode_id", path.parent.name), "format": aspect,
            "width": width, "height": height, "fps": fps, "shots": shots,
            "character_sheet": source.get("character_sheet", "character_sheet.png")}
