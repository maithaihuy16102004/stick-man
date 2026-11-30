"""License-gated local 3D asset resolver for Blender production scenes."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ALLOWED_LICENSES = {"cc0", "public_domain", "licensed_commercial", "original", "user_owned"}
SUPPORTED_EXTENSIONS = {".blend", ".glb", ".gltf", ".fbx", ".obj"}


def resolve_scene_assets(requirements: list[dict[str, Any]], catalog_path: Path,
                         cache_root: Path) -> dict[str, Any]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = catalog.get("assets") or []
    resolved, missing = [], []
    for requirement in requirements:
        semantic = str(requirement.get("semantic", "")).lower()
        candidates = [entry for entry in entries if semantic in {
            str(entry.get("semantic", "")).lower(),
            *[str(tag).lower() for tag in entry.get("tags", [])],
        }]
        approved = [entry for entry in candidates if str(entry.get("license", "")).lower() in ALLOWED_LICENSES]
        if not approved:
            missing.append({"semantic": semantic, "reason": "no commercially approved catalog asset"})
            continue
        entry = sorted(approved, key=lambda item: (item.get("polygon_count", 10**12), item.get("id", "")))[0]
        source = Path(entry["path"]).resolve()
        if not source.is_file() or source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            missing.append({"semantic": semantic, "reason": f"invalid local asset path: {source}"})
            continue
        if entry.get("polygon_count", 0) > requirement.get("max_polygon_count", 500_000):
            missing.append({"semantic": semantic, "reason": "polygon budget exceeded"})
            continue
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        expected = entry.get("sha256")
        if expected and digest != expected:
            missing.append({"semantic": semantic, "reason": "asset checksum mismatch"})
            continue
        resolved.append({
            "semantic": semantic,
            "asset_id": entry["id"],
            "path": str(source),
            "sha256": digest,
            "source_url": entry.get("source_url"),
            "license": entry["license"],
            "author": entry.get("author"),
            "normalization": entry.get("normalization") or {"up_axis": "Z", "unit_meters": 1.0},
            "interaction_anchors": entry.get("interaction_anchors") or {},
            "cache_key": f"{entry['id']}-{digest[:12]}",
            "cache_root": str(cache_root.resolve()),
        })
    return {"status": "PASS" if not missing else "FAIL", "resolved": resolved, "missing": missing}
