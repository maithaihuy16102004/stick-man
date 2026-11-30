"""Build and validate the only Blender assets allowed in NASA map mode."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from PIL import Image


ALLOWED_KINDS = {"tank", "aircraft", "ship"}
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLENDER = ROOT / "tools/blender-portable/blender-5.3.0-windows-x64/blender.exe"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_equipment_library(output: Path, blender: Path = DEFAULT_BLENDER,
                            size: int = 768) -> Path:
    if not blender.is_file():
        raise FileNotFoundError(f"Blender executable missing for 3D equipment sprites: {blender}")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = []
    script = ROOT / "engine/blender_equipment_sprite.py"
    for kind in sorted(ALLOWED_KINDS):
        target = output / f"{kind}_3d.png"
        command = [str(blender), "-b", "--python-exit-code", "1", "--python", str(script),
                   "--", "--kind", kind, "--output", str(target), "--size", str(size)]
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if completed.returncode:
            raise RuntimeError(f"3D equipment sprite render failed for {kind}:\n{completed.stdout}\n{completed.stderr}")
        with Image.open(target) as image:
            if image.mode != "RGBA" or image.getchannel("A").getbbox() is None:
                raise ValueError(f"3D equipment sprite lacks transparent RGBA content: {target}")
        records.append({
            "id": f"generic_{kind}_3d_v1", "kind": kind, "path": target.name,
            "sha256": sha256(target), "render_mode": "blender_transparent_sprite",
            "provenance": "locally generated procedural model",
            "license": "project-authored procedural geometry",
            "historical_accuracy": "illustrative generic equipment; episode must label fact_status",
        })
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps({
        "schema": "vebay.equipment-sprite-library.v1",
        "allowed_3d_kinds": sorted(ALLOWED_KINDS),
        "terrain_or_scene_geometry": False,
        "assets": records,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def validate_sprite_asset(asset: dict, episode: Path) -> dict:
    kind = str(asset.get("kind", "")).lower()
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"3D equipment sprite kind must be tank, aircraft, or ship; got {kind or '<missing>'}")
    relative = str(asset.get("sprite_path", ""))
    target = (episode / relative).resolve()
    if not target.is_relative_to(episode.resolve()):
        raise ValueError(f"3D equipment sprite escapes episode folder: {relative}")
    if not target.is_file():
        raise FileNotFoundError(f"3D equipment sprite missing: {relative}")
    expected = str(asset.get("sprite_sha256", "")).lower()
    if not expected:
        raise ValueError(f"3D equipment sprite checksum missing: {relative}")
    actual = sha256(target)
    if actual != expected:
        raise ValueError(f"3D equipment sprite checksum mismatch: {relative}")
    result = dict(asset)
    result["sprite_path"] = str(target)
    result["sprite_sha256_verified"] = True
    return result
