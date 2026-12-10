"""Local-only asset importer for local mapeffect directories (never scrapes live URLs).

Usage:
    python tools/import_mapeffect_local_assets.py --source-dir <local_path> [--dest-dir assets/mapeffect] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST_DIR = ROOT / "assets" / "mapeffect"

MESH_EXTS = frozenset({".glb", ".gltf", ".fbx", ".obj", ".mtl"})
ICON_EXTS = frozenset({".svg", ".png", ".webp"})
PRESET_EXTS = frozenset({".json"})

BLOCKED_HUMAN_ASSET_RE = re.compile(
    r"(?:^|[_\-/.\s])("
    r"con[_\s-]*nguoi|nguoi|stickman|stick[_\s-]*man|human|humans|"
    r"person|people|pedestrian|character|characters|vebay[_\s-]*char|"
    r"soldier|soldiers|infantry[_\s-]*man|worker|workers|presenter|presenters|"
    r"avatar|man|woman|boy|girl"
    r")(?:$|[_\-/.\s])",
    re.IGNORECASE,
)


def is_blocked_human_asset(name_or_path: str) -> bool:
    """Return True if an asset ID or file path represents a banned human/stickman/character asset."""
    txt = str(name_or_path or "").strip()
    if not txt:
        return False
    low = txt.replace("\\", "/").casefold()
    root_pf = ROOT.as_posix().rstrip("/").casefold() + "/"
    if low.startswith(root_pf):
        low = low[len(root_pf):]
    if "vebay_char_" in low:
        return True
    return bool(BLOCKED_HUMAN_ASSET_RE.search(low))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _validate_local_source_dir(source_dir: str | Path) -> Path:
    raw = str(source_dir or "").strip()
    if re.match(r"^(?:https?|wss?|ftp)://", raw, re.I):
        raise ValueError("Live URLs forbidden; local directory required")
    src = Path(raw).expanduser().resolve()
    if not src.exists() or not src.is_dir():
        raise FileNotFoundError(f"Local source directory does not exist: {src}")
    return src


def import_mapeffect_local_assets(
    source_dir: str | Path,
    *,
    dest_dir: str | Path = DEFAULT_DEST_DIR,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Scan local source_dir recursively and import 3D meshes, SVG/PNG icons, and JSON presets."""
    src = _validate_local_source_dir(source_dir)
    dst = Path(dest_dir).expanduser().resolve()

    sub_dirs = {
        "models": dst / "models",
        "icons": dst / "icons",
        "presets": dst / "presets",
    }
    if not dry_run:
        dst.mkdir(parents=True, exist_ok=True)
        for sd in sub_dirs.values():
            sd.mkdir(parents=True, exist_ok=True)

    imported_models: list[dict[str, Any]] = []
    imported_icons: list[dict[str, Any]] = []
    imported_presets: list[dict[str, Any]] = []
    skipped_blocked_human: list[str] = []
    skipped_invalid_json: list[str] = []

    for fpath in sorted(src.rglob("*")):
        if not fpath.is_file():
            continue
        rel = fpath.relative_to(src).as_posix()
        ext = fpath.suffix.lower()
        if ext not in MESH_EXTS and ext not in ICON_EXTS and ext not in PRESET_EXTS:
            continue

        if is_blocked_human_asset(rel):
            skipped_blocked_human.append(rel)
            continue

        safe_stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", fpath.stem).strip("._-") or "asset"
        digest = _sha256_file(fpath)

        if ext in MESH_EXTS:
            target = sub_dirs["models"] / f"{safe_stem}{ext}"
            if not dry_run:
                shutil.copy2(fpath, target)
            imported_models.append({
                "id": safe_stem,
                "source_rel": rel,
                "dest_rel": f"models/{target.name}",
                "ext": ext,
                "bytes": fpath.stat().st_size,
                "sha256": digest,
            })
        elif ext in ICON_EXTS:
            target = sub_dirs["icons"] / f"{safe_stem}{ext}"
            if not dry_run:
                shutil.copy2(fpath, target)
            imported_icons.append({
                "id": safe_stem,
                "source_rel": rel,
                "dest_rel": f"icons/{target.name}",
                "ext": ext,
                "bytes": fpath.stat().st_size,
                "sha256": digest,
            })
        elif ext in PRESET_EXTS:
            try:
                parsed = json.loads(fpath.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                skipped_invalid_json.append(rel)
                continue
            serialized = json.dumps(parsed, ensure_ascii=False)
            if is_blocked_human_asset(serialized):
                # Strip blocked entries inside list presets or skip pure human preset
                if isinstance(parsed, dict) and is_blocked_human_asset(str(parsed.get("id") or parsed.get("name") or "")):
                    skipped_blocked_human.append(rel)
                    continue
            target = sub_dirs["presets"] / f"{safe_stem}.json"
            if not dry_run:
                shutil.copy2(fpath, target)
            imported_presets.append({
                "id": safe_stem,
                "source_rel": rel,
                "dest_rel": f"presets/{target.name}",
                "ext": ext,
                "bytes": fpath.stat().st_size,
                "sha256": digest,
            })

    manifest = {
        "schema": "vebay.mapeffect_import.v1",
        "source_dir": str(src),
        "dest_dir": str(dst),
        "dry_run": bool(dry_run),
        "counts": {
            "models": len(imported_models),
            "icons": len(imported_icons),
            "presets": len(imported_presets),
            "skipped_blocked_human": len(skipped_blocked_human),
            "skipped_invalid_json": len(skipped_invalid_json),
        },
        "imported_models": imported_models,
        "imported_icons": imported_icons,
        "imported_presets": imported_presets,
        "skipped_blocked_human": skipped_blocked_human,
        "skipped_invalid_json": skipped_invalid_json,
    }
    if not dry_run:
        (dst / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Import local .glb/.fbx/.obj, SVG/PNG icons & JSON presets into assets/mapeffect/")
    ap.add_argument("--source-dir", required=True, help="Local source directory containing mapeffect assets (no URLs)")
    ap.add_argument("--dest-dir", default=str(DEFAULT_DEST_DIR), help="Destination assets directory (default: assets/mapeffect)")
    ap.add_argument("--dry-run", action="store_true", help="Scan and validate without copying files")
    args = ap.parse_args(argv)
    out = import_mapeffect_local_assets(args.source_dir, dest_dir=args.dest_dir, dry_run=args.dry_run)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
