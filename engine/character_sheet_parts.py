"""Extract reusable rig pieces from a transparent multi-pose character sheet.

The extractor uses alpha-connected components and relative layout, not episode or
character identifiers and not hand-entered pixel coordinates.  Outputs remain
review assets; classification confidence is recorded rather than silently marked
verified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def _components(image: Image.Image) -> list[dict]:
    alpha = np.asarray(image.convert("RGBA"))[:, :, 3]
    labels, count = ndimage.label(alpha > 10)
    result = []
    for index in range(1, count + 1):
        ys, xs = np.where(labels == index)
        if len(xs) < 80:
            continue
        box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        result.append({"area": int(len(xs)), "box": box, "width": box[2] - box[0],
                       "height": box[3] - box[1]})
    return result


def _save(image: Image.Image, box: tuple[int, int, int, int], path: Path, pad: int = 3) -> dict:
    left, top, right, bottom = box
    box = (max(0, left - pad), max(0, top - pad), min(image.width, right + pad), min(image.height, bottom + pad))
    crop = image.crop(box)
    crop.save(path)
    return {"file": str(path.resolve()), "source_box": list(box), "size": list(crop.size)}


def _largest_alpha_island(image: Image.Image, threshold: int = 48) -> Image.Image:
    """Remove disconnected anti-aliased debris without redrawing source art."""
    rgba = np.asarray(image.convert("RGBA")).copy()
    labels, count = ndimage.label(rgba[:, :, 3] > threshold)
    if count < 2:
        return image.convert("RGBA")
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    keep = int(sizes.argmax())
    rgba[(labels != keep) | (rgba[:, :, 3] <= threshold), 3] = 0
    cleaned = Image.fromarray(rgba)
    bounds = cleaned.getbbox()
    return cleaned.crop(bounds) if bounds else cleaned


def _save_aligned(image: Image.Image, box: tuple[int, int, int, int], path: Path) -> dict:
    info = _save(image, box, path)
    crop = _largest_alpha_island(Image.open(path).convert("RGBA"))
    ys, xs = np.where(np.asarray(crop)[:, :, 3] > 10)
    if len(xs) > 20:
        covariance = np.cov(np.stack((xs, ys)))
        direction = np.linalg.eigh(covariance)[1][:, -1]
        theta = np.degrees(np.arctan2(direction[1], direction[0]))
        crop = crop.rotate(theta - 90.0, resample=Image.Resampling.BICUBIC, expand=True)
        crop = _largest_alpha_island(crop)
        crop.save(path)
        info["size"] = list(crop.size)
        info["orientation_normalized"] = True
    return info


def extract(sheet: Path, output: Path) -> dict:
    sheet, output = sheet.resolve(), output.resolve()
    image = Image.open(sheet).convert("RGBA")
    output.mkdir(parents=True, exist_ok=True)
    comps = _components(image)
    width, height = image.size
    full_bodies = [c for c in comps if c["height"] > height * .28 and c["box"][1] < height * .15]
    lower = [c for c in comps if c["box"][1] > height * .72]
    heads = [c for c in lower if c["area"] > 9000 and c["width"] > 100 and c["height"] > 100]
    torsos = [c for c in lower if c["area"] > 7000 and c["height"] > 110 and c["width"] < 160]
    segments = [c for c in lower if 1200 < c["area"] < 3500 and c["height"] > 65
                and c["height"] > c["width"] * 1.45 and width * .20 < c["box"][0] < width * .55]
    # Detached hand dots live with the limb kit, before facial-expression and
    # hair libraries commonly placed on the right side of a character sheet.
    # Requiring the bottom strip avoids mistaking eyes or mouths for hands.
    hands = [c for c in lower if 450 < c["area"] < 1300 and .72 < c["width"] / c["height"] < 1.32
             and width * .28 < c["box"][0] < width * .58 and c["box"][1] > height * .90]
    feet = [c for c in lower if 500 < c["area"] < 1600 and c["width"] > c["height"] * 1.25]
    # Expression libraries are normally placed after the limb kit.  Keep one
    # large open-mouth drawing as a source-art facial control; this is an
    # overlay only, never a full-body sprite replacement.
    expression_mouths = [
        c for c in lower
        if c["box"][0] > width * .62 and c["box"][1] > height * .88
        and 900 < c["area"] < 3000 and .65 < c["width"] / c["height"] < 2.0
    ]
    if not heads or not torsos or len(segments) < 4:
        raise ValueError("missing dependency: separable head, torso, and at least four limb components")

    head = min(heads, key=lambda c: c["box"][0])
    torso = min(torsos, key=lambda c: abs(c["box"][0] / width - .17))
    segments.sort(key=lambda c: (c["box"][0], c["box"][1]))
    hands.sort(key=lambda c: abs(c["width"] / c["height"] - 1.0))
    feet.sort(key=lambda c: c["box"][0])
    chosen = {
        "head": head,
        "torso": torso,
        "upper_arm": segments[0],
        "lower_arm": segments[1],
        "upper_leg": segments[-2],
        "lower_leg": segments[-1],
    }
    if hands:
        chosen["hand"] = hands[0]
    if feet:
        chosen["foot"] = feet[0]
    if expression_mouths:
        chosen["mouth_surprise"] = max(expression_mouths, key=lambda c: c["area"])

    parts = {}
    if full_bodies:
        neutral = min(full_bodies, key=lambda c: c["box"][0])
        parts["reference_neutral"] = _save(image, neutral["box"], output / "reference_neutral.png")
        parts["reference_neutral"]["classification"] = "REFERENCE_ONLY"
        parts["reference_neutral"]["alpha_area"] = neutral["area"]
    for name, component in chosen.items():
        box = component["box"]
        if name == "torso":
            left, top, right, bottom = box
            # The separated torso asset often includes short placeholder
            # sleeves.  They must not be layered under articulated arms or
            # they read as black shoulder spikes in every pose.
            inset = round((right - left) * .25)
            box = (left + inset, top, right - inset, bottom)
        saver = _save_aligned if name in {"upper_arm", "lower_arm", "upper_leg", "lower_leg"} else _save
        parts[name] = saver(image, box, output / f"{name}.png")
        parts[name]["classification"] = "AUTO_NEEDS_REVIEW"
        parts[name]["alpha_area"] = component["area"]

    manifest = {
        "schema": "vebay.character-parts.v1",
        "status": "NEEDS_REVIEW",
        "source_sheet": str(sheet),
        "source_sha256": hashlib.sha256(sheet.read_bytes()).hexdigest(),
        "selection_method": "alpha_connected_components_relative_layout",
        "manual_coordinates": False,
        "parts": parts,
    }
    (output / "parts_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(extract(args.sheet, args.output), indent=2))


if __name__ == "__main__":
    main()
