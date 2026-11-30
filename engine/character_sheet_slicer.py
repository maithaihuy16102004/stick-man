"""Slice a supplied character sheet; preserve thin dark strokes on white."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter


def slice_sheet(sheet: Path, output: Path, rows: int = 3, columns: int = 4) -> dict:
    if rows < 1 or columns < 1:
        raise ValueError("rows and columns must be positive")
    image = Image.open(sheet).convert("RGBA")
    output.mkdir(parents=True, exist_ok=True)
    registry = {}
    for row in range(rows):
        for col in range(columns):
            box = (round(col*image.width/columns), round(row*image.height/rows),
                   round((col+1)*image.width/columns), round((row+1)*image.height/rows))
            tile = image.crop(box)
            pixels = np.asarray(tile, dtype=np.uint8).copy()
            rgb = pixels[:, :, :3].astype(np.float32)
            # Smooth only near-white backgrounds. Black outlines retain alpha.
            whiteness = np.min(rgb, axis=2)
            alpha = np.clip((255 - whiteness) / 22.0, 0, 1)
            alpha *= pixels[:, :, 3] / 255.0
            pixels[:, :, 3] = np.uint8(alpha * 255)
            sprite = Image.fromarray(pixels)
            bounds = sprite.getbbox()
            if bounds is None:
                continue
            sprite = sprite.crop(bounds)
            key = f"pose_{row+1:02d}_{col+1:02d}"
            path = output / f"{key}.png"
            sprite.save(path)
            # Coordinates are relative to the tight sprite image.
            registry[key] = {"file": str(path), "foot_anchor": [sprite.width//2, sprite.height-1],
                             "center_anchor": [sprite.width//2, sprite.height//2], "source_cell": [row, col]}
    if not registry:
        raise ValueError("character sheet contains no non-white pose")
    (output / "character_registry.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
    return registry
