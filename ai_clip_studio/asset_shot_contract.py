"""Validated, frame-exact input contract for user-supplied 2D shot assets.

This compiler does not infer alternate views from a single character image.
Camera movement is an explicit 2D crop; different views require named assets.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def compile_project(project: dict, asset_root: Path) -> dict:
    root = asset_root.resolve(strict=True)
    fps = project.get("fps", 30)
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("fps must be an integer in 1..60")
    assets = {}
    for key, relative in project.get("assets", {}).items():
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Asset outside project root: {key}")
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError(f"Unsupported image asset: {key}")
        assets[key] = str(path)
    shots, cursor, ids = [], 0, set()
    for index, source in enumerate(project.get("shots", [])):
        shot = dict(source)
        identifier = shot.get("id", f"shot_{index + 1:03d}")
        if identifier in ids:
            raise ValueError(f"Duplicate shot: {identifier}")
        ids.add(identifier)
        duration = float(shot["duration"])
        if not math.isfinite(duration) or not 0 < duration <= 60:
            raise ValueError(f"Invalid duration: {identifier}")
        frames = round(duration * fps)
        if frames < 1:
            raise ValueError(f"Shot shorter than one frame: {identifier}")
        layers = shot.get("layers", [])
        if not layers:
            raise ValueError(f"Missing layers: {identifier}")
        for layer in layers:
            if layer.get("asset") not in assets:
                raise ValueError(f"Unknown asset in {identifier}: {layer.get('asset')}")
        for cue in shot.get("sfx", []):
            frame = cue.get("frame")
            if type(frame) is not int or not 0 <= frame < frames:
                raise ValueError(f"SFX outside shot: {identifier}")
        shots.append({**shot, "id": identifier, "start_frame": cursor,
                      "end_frame": cursor + frames, "frames": frames})
        cursor += frames
    if not shots:
        raise ValueError("Project needs at least one shot")
    return {"schema_version": 1, "width": 1080, "height": 1920,
            "fps": fps, "total_frames": cursor, "assets": assets,
            "shots": shots, "reference_similarity": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--asset-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    compiled = compile_project(json.loads(args.project.read_text(encoding="utf-8")), args.asset_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(compiled, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
