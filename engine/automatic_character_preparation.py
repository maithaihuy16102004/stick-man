"""Prepare supplied character sheets without inventing replacement artwork.

Computer-vision results are proposals. They remain NEEDS_REVIEW until a human
confirms pose labels, layer masks, pivots, identity, provenance, and rights.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


def _runs(values: np.ndarray, minimum: int) -> list[tuple[int, int]]:
    active = values.astype(bool)
    starts = np.flatnonzero(active & ~np.r_[False, active[:-1]])
    ends = np.flatnonzero(active & ~np.r_[active[1:], False]) + 1
    return [(int(a), int(b)) for a, b in zip(starts, ends) if b - a >= minimum]


def _content_mask(image: Image.Image) -> np.ndarray:
    pixels = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    alpha = pixels[:, :, 3] > 12
    rgb = pixels[:, :, :3]
    # Opaque white sheets and transparent sheets are both accepted.
    not_white = np.min(rgb, axis=2) < 245
    return alpha & not_white


def discover_pose_regions(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """Find separated figures from alpha/ink projections, independent of a grid."""
    mask = _content_mask(image)
    column_runs = _runs(mask.any(axis=0), max(4, image.width // 250))
    regions: list[tuple[int, int, int, int]] = []
    for left, right in column_runs:
        local = mask[:, left:right]
        rows = np.flatnonzero(local.any(axis=1))
        if len(rows) < max(8, image.height // 40):
            continue
        pad = max(2, image.width // 500)
        regions.append((max(0, left - pad), max(0, int(rows[0]) - pad),
                        min(image.width, right + pad), min(image.height, int(rows[-1]) + 1 + pad)))
    return regions


def _anchor(point: tuple[float, float], confidence: float, reason: str) -> dict[str, Any]:
    return {"point": [round(point[0], 2), round(point[1], 2)], "space": "source_pixels",
            "confidence": round(confidence, 3), "method": reason, "verified": False,
            "status": "NEEDS_REVIEW"}


def propose_anchors(sprite: Image.Image) -> dict[str, dict[str, Any]]:
    """Propose conservative pivots from silhouette geometry; never verifies them."""
    mask = _content_mask(sprite)
    ys, xs = np.nonzero(mask)
    if not len(xs):
        raise ValueError("pose contains no visible character pixels")
    left, right, top, bottom = float(xs.min()), float(xs.max()), float(ys.min()), float(ys.max())
    width, height = max(1.0, right - left), max(1.0, bottom - top)
    cx = float(np.median(xs))
    def extremity(origin: tuple[float, float], side: str, lower: bool = False) -> tuple[float, float]:
        if lower:
            candidate = (ys > top + .58 * height) & ((xs < cx) if side == "left" else (xs >= cx))
        else:
            candidate = ((xs < cx - .08 * width) if side == "left" else (xs > cx + .08 * width))
        local_x, local_y = xs[candidate], ys[candidate]
        if not len(local_x):
            return origin
        distance = (local_x - origin[0]) ** 2 + (local_y - origin[1]) ** 2
        index = int(np.argmax(distance))
        return float(local_x[index]), float(local_y[index])

    left_shoulder = (cx - .16 * width, top + .34 * height)
    right_shoulder = (cx + .16 * width, top + .34 * height)
    left_wrist = extremity(left_shoulder, "left")
    right_wrist = extremity(right_shoulder, "right")
    hip = (cx, top + .62 * height)
    left_ankle = extremity(hip, "left", lower=True)
    right_ankle = extremity(hip, "right", lower=True)
    midpoint = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    # Head/torso ratios remain low-confidence proposals; limb extremities use actual ink.
    return {
        "root": _anchor((cx, bottom), .72, "silhouette_bottom_center"),
        "head": _anchor((cx, top + .16 * height), .48, "silhouette_anatomy_prior"),
        "neck": _anchor((cx, top + .31 * height), .42, "silhouette_anatomy_prior"),
        "hip": _anchor(hip, .42, "silhouette_anatomy_prior"),
        "left_shoulder": _anchor(left_shoulder, .32, "bilateral_anatomy_prior"),
        "right_shoulder": _anchor(right_shoulder, .32, "bilateral_anatomy_prior"),
        "left_elbow": _anchor(midpoint(left_shoulder, left_wrist), .34, "shoulder_extremity_midpoint"),
        "right_elbow": _anchor(midpoint(right_shoulder, right_wrist), .34, "shoulder_extremity_midpoint"),
        "left_wrist": _anchor(left_wrist, .46, "silhouette_upper_extremity"),
        "right_wrist": _anchor(right_wrist, .46, "silhouette_upper_extremity"),
        "left_knee": _anchor(midpoint(hip, left_ankle), .34, "hip_extremity_midpoint"),
        "right_knee": _anchor(midpoint(hip, right_ankle), .34, "hip_extremity_midpoint"),
        "left_ankle": _anchor(left_ankle, .48, "silhouette_lower_extremity"),
        "right_ankle": _anchor(right_ankle, .48, "silhouette_lower_extremity"),
    }


def _save_layer(sprite: Image.Image, mask: np.ndarray, target: Path) -> None:
    pixels = np.asarray(sprite.convert("RGBA"), dtype=np.uint8).copy()
    pixels[:, :, 3] = np.where(mask, pixels[:, :, 3], 0)
    Image.fromarray(pixels).save(target)


def propose_layers(sprite: Image.Image, folder: Path) -> dict[str, str]:
    """Create reviewable geometric masks while preserving every source pixel."""
    folder.mkdir(parents=True, exist_ok=True)
    visible = _content_mask(sprite)
    height, width = visible.shape
    yy, xx = np.mgrid[:height, :width]
    zones = {
        "head": yy < .33 * height,
        "torso": (yy >= .27 * height) & (yy < .68 * height) & (xx >= .22 * width) & (xx < .78 * width),
        "left_arm": (yy >= .25 * height) & (yy < .68 * height) & (xx < .38 * width),
        "right_arm": (yy >= .25 * height) & (yy < .68 * height) & (xx >= .62 * width),
        "left_leg": (yy >= .60 * height) & (xx < .52 * width),
        "right_leg": (yy >= .60 * height) & (xx >= .48 * width),
    }
    result = {}
    for name, zone in zones.items():
        target = folder / f"{name}.png"
        _save_layer(sprite, visible & zone, target)
        result[name] = str(target)
    return result


def save_anchor_review(sprite: Image.Image, anchors: dict[str, dict[str, Any]], target: Path) -> None:
    """Draw a review overlay; it is never a final-frame asset."""
    review = sprite.copy()
    draw = ImageDraw.Draw(review)
    links = (("root", "hip"), ("hip", "neck"), ("neck", "head"),
             ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
             ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"),
             ("hip", "left_knee"), ("left_knee", "left_ankle"),
             ("hip", "right_knee"), ("right_knee", "right_ankle"))
    for start, end in links:
        draw.line((anchors[start]["point"], anchors[end]["point"]), fill=(0, 230, 255, 220), width=2)
    for name, item in anchors.items():
        x, y = item["point"]
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 70, 70, 255))
        draw.text((x + 5, y - 6), name, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    review.save(target)


def prepare_character_sheet(sheet: Path, output: Path, character_id: str,
                            provenance: dict[str, Any] | None = None,
                            rights: dict[str, Any] | None = None) -> dict[str, Any]:
    sheet, output = sheet.resolve(), output.resolve()
    if not sheet.is_file():
        raise FileNotFoundError(f"character sheet is missing: {sheet}")
    image = Image.open(sheet).convert("RGBA")
    regions = discover_pose_regions(image)
    if not regions:
        raise ValueError("no separated poses detected in character sheet")
    output.mkdir(parents=True, exist_ok=True)
    poses: list[dict[str, Any]] = []
    for index, box in enumerate(regions, 1):
        pose_id = f"pose_{index:02d}"
        folder = output / pose_id
        folder.mkdir(parents=True, exist_ok=True)
        sprite = image.crop(box)
        source_path = folder / "source.png"
        sprite.save(source_path)
        layers = propose_layers(sprite, folder / "layers")
        anchors = propose_anchors(sprite)
        review_path = folder / "anchor_review.png"
        save_anchor_review(sprite, anchors, review_path)
        poses.append({"pose_id": pose_id, "source_box": list(box), "source": str(source_path),
                      "pose_label": "UNKNOWN", "view": "UNKNOWN", "anchors": anchors,
                      "anchor_review": str(review_path),
                      "layers": layers, "status": "NEEDS_REVIEW",
                      "review_reasons": ["pose/view label not machine-verified",
                                         "geometric layer masks may cross occluded limbs",
                                         "anatomy-prior pivots require visual confirmation"]})
    digest = hashlib.sha256(sheet.read_bytes()).hexdigest()
    missing = []
    provenance = provenance or {}
    rights = rights or {}
    for field in ("source", "version"):
        if not provenance.get(field):
            missing.append(f"provenance.{field}")
    for field in ("copyright_owner", "license", "commercial_use"):
        if field not in rights or rights.get(field) in (None, ""):
            missing.append(f"rights.{field}")
    package = {"schema": "vebay.auto-character-prep.v1", "character_id": character_id,
               "status": "NEEDS_REVIEW", "source_sheet": str(sheet), "source_sha256": digest,
               "source_size": list(image.size), "provenance": provenance, "rights": rights,
               "poses": poses, "missing_dependencies": missing,
               "production_eligible": False,
               "review_checklist": ["confirm identity against source sheet", "label each pose and view",
                                    "repair layer masks around occlusions", "place pivots on actual joints",
                                    "confirm copyright and commercial-use evidence"]}
    (output / "preparation_manifest.json").write_text(
        json.dumps(package, ensure_ascii=False, indent=2), encoding="utf-8")
    return package


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--character-id", required=True)
    args = parser.parse_args()
    result = prepare_character_sheet(args.sheet, args.output, args.character_id)
    print(json.dumps({"status": result["status"], "poses": len(result["poses"]),
                      "missing_dependencies": result["missing_dependencies"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
