"""Stage the isolated Malacca 17.33s 3D vertical slice episode folder from EP_V19_PREVIEW_B_MALACCA."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_SOURCE = ROOT / "episodes" / "EP_V19_PREVIEW_B_MALACCA"
DEFAULT_TARGET = ROOT / "episodes" / "EP_V23_SLICE_MALACCA_3D"

SLICE_CHANGED_FILES: list[str] = [
    "presets/art_direction/vebay_v23_3d.json",
    "assets/3d/registry.json",
    "engine/entity_3d/__init__.py",
    "engine/entity_3d/license_policy.py",
    "engine/entity_3d/entity_director.py",
    "engine/entity_3d/camera_choreographer.py",
    "engine/cinematic_earth_web/index.html",
    "engine/cinematic_earth_web/runtime.js",
    "engine/cinematic_earth_web/lighting_atmosphere.js",
    "engine/cinematic_earth_web/cinematic_camera_runtime.js",
    "engine/cinematic_earth_web/cinematic_camera.js",
    "engine/cinematic_earth_web/entity3d_runtime.js",
    "engine/cinematic_earth_renderer.py",
    "engine/editorial_overlays_v18.py",
    "engine/nasa_polar_completion.py",
    "engine/production_pipeline.py",
    "build_episode.py",
    "tools/benchmark_comparator.py",
    "tools/blender_build_malacca_ship.py",
    "tools/blender_build_vebay_3d_fleet.py",
    "tools/build_audit_3d_evidence.py",
    "tools/stage_malacca_3d_slice.py",
    "tools/validate_3d_assets.py",
    "engine/entity_3d/body_shot_director.py",
    "engine/entity_3d/cinematic_camera_director.py",
    "engine/entity_3d/generalized_3d_director.py",
    "engine/universal_script_parser.py",
    "library/maps/corridors/corridor_gazetteer.json",
    "library/maps/corridors/source.json",
    "engine/audio_ducking.py",
    "engine/sfx_engine.py",
    "engine/vieneu_provider.py",
    "backend/script_preflight.py",
    "tests/test_audio_ducking_v23_1.py",
    "presets/geoglobe.json",
    "presets/varykhampha.json",
    "presets/mapmath.json",
    "scripts/verify_cesium_glb_roundtrip.mjs",
    "scripts/verify_cesium_3d_occlusion_and_errors.mjs",
    "tests/test_blender_cesium_roundtrip.py",
    "tests/test_benchmark_comparator_cli.py",
    "tests/test_v23_3d_malacca_slice.py",
]

_RUNTIME_PREFIXES = (
    "engine/",
    "scripts/",
    "presets/",
    "assets/3d/",
    "assets/sfx/",
    "assets/fonts/",
    "library/",
    "tools/",
    "backend/",
    "frontend/",
    "build_episode.py",
    "requirements.txt",
)
_EXCLUDED_PREFIXES = (
    "episodes/",
    "reports/",
    "tests/",
    "frontend/dist/",
    "frontend/node_modules/",
    "frontend/tsconfig.tsbuildinfo",
    "backend/__pycache__/",
    "docs/",
    ".agents/",
    "cache/",
    "node_modules/",
)


def _is_runtime_dep_path(rel_norm: str) -> bool:
    if "/__pycache__/" in f"/{rel_norm}/" or rel_norm.endswith(".pyc"):
        return False
    if any(rel_norm.startswith(ex) for ex in _EXCLUDED_PREFIXES):
        return False
    return any(rel_norm == p or rel_norm.startswith(p) for p in _RUNTIME_PREFIXES)


def _iter_git_dirty_runtime(root: Path) -> list[tuple[str, str]]:
    proc = subprocess.run(
        ["git", "status", "--short", "--untracked-files=all"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    items: list[tuple[str, str]] = []
    for raw_line in proc.stdout.splitlines():
        if len(raw_line) < 4:
            continue
        code = raw_line[:2].strip() or "??"
        rel_part = raw_line[3:].strip().strip('"')
        if " -> " in rel_part:
            rel_part = rel_part.split(" -> ")[-1].strip().strip('"')
        rel_norm = rel_part.replace("\\", "/")
        if rel_norm and _is_runtime_dep_path(rel_norm):
            items.append((rel_norm, code))
    return items


def _has_reparse_or_symlink(cand: Path, root_res: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", lambda _p: False)
    cur = Path(os.path.abspath(cand))
    stop = Path(os.path.abspath(root_res))
    while True:
        if cur.is_symlink() or is_junc(cur):
            return True
        if cur.exists() and bool(getattr(cur.lstat(), "st_reparse_tag", 0)):
            return True
        if os.path.normcase(str(cur)) == os.path.normcase(str(stop)) or cur.parent == cur:
            break
        cur = cur.parent
    return False


def build_source_closure_manifest(
    changed_files: list[str] | None = None,
    *,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Capture SHA-256 hashes for validated changed_files plus dirty runtime dependencies."""
    root_res = Path(root).resolve()
    raw_list = SLICE_CHANGED_FILES if changed_files is None else changed_files
    changed_list, changed_set = _validate_changed_paths(raw_list, root_res, "changed_files")

    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root_res,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()

    changed_hashes: dict[str, dict[str, Any]] = {}
    for rel in changed_list:
        fp = (root_res / rel).resolve()
        changed_hashes[rel] = {
            "sha256": _sha256_file(fp),
            "size_bytes": fp.stat().st_size,
        }

    ext_deps: dict[str, dict[str, Any]] = {}
    for rel_norm, status_code in _iter_git_dirty_runtime(root_res):
        if rel_norm in changed_set:
            continue
        cand = root_res / rel_norm
        if _has_reparse_or_symlink(cand, root_res):
            continue
        fp = cand.resolve()
        if not fp.is_relative_to(root_res) or not fp.is_file():
            continue
        ext_deps[rel_norm] = {
            "git_status": status_code,
            "sha256": _sha256_file(fp),
            "size_bytes": fp.stat().st_size,
            "classification": "preexisting_frozen_runtime_dependency",
        }

    return {
        "git_head": head,
        "changed_files": changed_list,
        "changed_files_sha256": changed_hashes,
        "external_dirty_runtime_dependencies": ext_deps,
    }


def _validate_changed_paths(raw_paths: Any, root_res: Path, label: str) -> tuple[list[str], set[str]]:
    if not isinstance(raw_paths, list) or not raw_paths:
        raise ValueError(f"{label} must be a non-empty list")
    out_list: list[str] = []
    seen: set[str] = set()
    for raw in raw_paths:
        if not isinstance(raw, str) or not raw.strip() or Path(raw).is_absolute():
            raise ValueError(f"Invalid path in {label}: {raw!r}")
        rel_norm = raw.strip().replace("\\", "/")
        if rel_norm.startswith("/") or (len(rel_norm) >= 2 and rel_norm[1] == ":"):
            raise ValueError(f"Invalid drive/root path in {label}: {raw!r}")
        cand = root_res / rel_norm
        if _has_reparse_or_symlink(cand, root_res):
            raise ValueError(f"Symlink/reparse path disallowed in {label}: {rel_norm}")
        fp = cand.resolve()
        if not fp.is_relative_to(root_res):
            raise ValueError(f"Path escapes repo root in {label}: {rel_norm}")
        if not fp.is_file():
            raise ValueError(f"Missing {label} target on disk: {rel_norm}")
        if rel_norm in seen:
            raise ValueError(f"Duplicate entry in {label}: {rel_norm}")
        seen.add(rel_norm)
        out_list.append(rel_norm)
    return out_list, seen


def verify_source_closure_manifest(
    closure: dict[str, Any],
    changed_files: list[str],
    *,
    root: Path = ROOT,
) -> None:
    """Fail closed if git HEAD, changed_files set/hashes/sizes, or dirty deps mismatch."""
    root_res = Path(root).resolve()
    if not isinstance(closure, dict):
        raise ValueError("source_closure must be a JSON object")
    expected_head = str(closure.get("git_head") or "").strip()
    if not expected_head:
        raise ValueError("source_closure missing git_head")
    current_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root_res,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()
    if current_head != expected_head:
        raise ValueError(f"source_closure git_head mismatch: {current_head} != {expected_head}")

    changed_list, seen_changed = _validate_changed_paths(changed_files, root_res, "changed_files")
    if "changed_files" in closure:
        _, recorded_changed_set = _validate_changed_paths(
            closure.get("changed_files"), root_res, "source_closure.changed_files"
        )
        if recorded_changed_set != seen_changed:
            raise ValueError("source_closure.changed_files set mismatch against expected changed_files")

    changed_hashes = closure.get("changed_files_sha256")
    if not isinstance(changed_hashes, dict):
        raise ValueError("source_closure missing changed_files_sha256 mapping")
    recorded_changed_keys = {str(k).replace("\\", "/") for k in changed_hashes.keys()}
    if recorded_changed_keys != seen_changed:
        missing_keys = sorted(seen_changed - recorded_changed_keys)
        extra_keys = sorted(recorded_changed_keys - seen_changed)
        raise ValueError(f"changed_files_sha256 set mismatch (missing={missing_keys[:3]}, extra={extra_keys[:3]})")
    for rel_norm in changed_list:
        fp = (root_res / rel_norm).resolve()
        meta = changed_hashes.get(rel_norm)
        if not isinstance(meta, dict):
            raise ValueError(f"Invalid metadata in changed_files_sha256: {rel_norm}")
        expected_sha = str(meta.get("sha256") or "")
        actual_sha = _sha256_file(fp)
        if actual_sha != expected_sha:
            raise ValueError(
                f"Changed file hash mismatch for {rel_norm}: {actual_sha} != {expected_sha}"
            )
        expected_size = meta.get("size_bytes")
        actual_size = fp.stat().st_size
        if not isinstance(expected_size, int) or int(expected_size) != actual_size:
            raise ValueError(f"Changed file size_bytes mismatch for {rel_norm}: {actual_size} != {expected_size!r}")

    ext_deps = closure.get("external_dirty_runtime_dependencies")
    if not isinstance(ext_deps, dict):
        raise ValueError("source_closure missing external_dirty_runtime_dependencies mapping")
    actual_dirty: dict[str, Path] = {}
    for rel_norm, _status in _iter_git_dirty_runtime(root_res):
        if rel_norm in seen_changed:
            continue
        fp = (root_res / rel_norm).resolve()
        if not fp.is_relative_to(root_res):
            raise ValueError(f"Dirty dependency escapes root: {rel_norm}")
        if fp.is_file():
            actual_dirty[rel_norm] = fp

    recorded_dirty_keys = {str(k).replace("\\", "/") for k in ext_deps.keys()}
    if recorded_dirty_keys != set(actual_dirty.keys()):
        missing_dirty = sorted(set(actual_dirty.keys()) - recorded_dirty_keys)
        stale_dirty = sorted(recorded_dirty_keys - set(actual_dirty.keys()))
        raise ValueError(
            f"external_dirty_runtime_dependencies set mismatch (missing={missing_dirty[:3]}, stale={stale_dirty[:3]})"
        )
    for rel_norm, fp in actual_dirty.items():
        meta = ext_deps.get(rel_norm)
        if not isinstance(meta, dict):
            raise ValueError(f"Invalid metadata for dirty runtime dependency: {rel_norm}")
        expected_sha = str(meta.get("sha256") or "")
        actual_sha = _sha256_file(fp)
        if actual_sha != expected_sha:
            raise ValueError(
                f"Dirty runtime dependency hash mismatch for {rel_norm}: {actual_sha} != {expected_sha}"
            )
        expected_size = meta.get("size_bytes")
        actual_size = fp.stat().st_size
        if not isinstance(expected_size, int) or int(expected_size) != actual_size:
            raise ValueError(f"Dirty dependency size_bytes mismatch for {rel_norm}: {actual_size} != {expected_size!r}")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _assert_safe_stage_target(source_dir: Path, target_dir: Path) -> tuple[Path, Path]:
    episodes_root = (ROOT / "episodes").resolve()
    src_res = Path(source_dir).resolve()
    tgt_raw = Path(target_dir)
    tgt_res = tgt_raw.resolve()
    if not tgt_res.is_relative_to(episodes_root):
        raise ValueError(f"Refusing to stage outside episodes root: {tgt_res}")
    if tgt_res in {ROOT.resolve(), episodes_root, src_res} or tgt_res.parent != episodes_root:
        raise ValueError(f"Refusing unsafe stage target directory: {tgt_res}")
    cur = tgt_raw
    while True:
        if cur.exists() and (cur.is_symlink() or bool(getattr(cur.lstat(), "st_reparse_tag", 0))):
            raise ValueError(f"Refusing symlink/reparse path in stage target: {cur}")
        if cur.resolve() == episodes_root or cur == cur.parent:
            break
        cur = cur.parent
    return src_res, tgt_res


def stage_malacca_3d_slice(
    *,
    source_dir: Path = DEFAULT_SOURCE,
    target_dir: Path = DEFAULT_TARGET,
    clean_first: bool = True,
) -> Path:
    source_dir, target_dir = _assert_safe_stage_target(source_dir, target_dir)
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Baseline source episode missing: {source_dir}")

    if clean_first and target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. Core episode definitions (keep baseline untouched)
    for rel_file in (
        "script.md",
        "map_data.json",
        "narrative_beats.json",
        "episode_config.json",
        "production_manifest.json",
    ):
        src = source_dir / rel_file
        if src.is_file():
            shutil.copy2(src, target_dir / rel_file)

    script_md = target_dir / "script.md"
    if script_md.is_file():
        raw_script = script_md.read_text(encoding="utf-8")
        raw_script = raw_script.replace(f"EPISODE_ID: {source_dir.name}", f"EPISODE_ID: {target_dir.name}")
        script_md.write_text(raw_script, encoding="utf-8")

    manifest_path = target_dir / "production_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["episode_id"] = target_dir.name
        manifest["vertical_slice"] = "v23_malacca_3d"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    ep_cfg_path = target_dir / "episode_config.json"
    if ep_cfg_path.is_file():
        ep_cfg = json.loads(ep_cfg_path.read_text(encoding="utf-8"))
        ep_cfg["entity3d_archetype"] = "chokepoint_3stage_cutaway"
        ep_cfg_path.write_text(json.dumps(ep_cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Spoken audio + rematerialized true-stereo v7 SFX & v2 original BGM (A001 dual-mono elimination)
    audio_src = source_dir / "audio"
    audio_dst = target_dir / "audio"
    if audio_src.is_dir():
        shutil.copytree(audio_src, audio_dst, dirs_exist_ok=True)
        tts_manifest = audio_dst / "tts_manifest.json"
        if tts_manifest.is_file():
            raw_tts = tts_manifest.read_text(encoding="utf-8")
            raw_tts = raw_tts.replace(source_dir.name, target_dir.name)
            tts_manifest.write_text(raw_tts, encoding="utf-8")

        import wave
        from engine.editorial_policy import load_preset
        from engine.original_bgm import generate_documentary_bed
        from engine.sfx_engine import ensure_sfx_library, materialize_episode_sfx

        ensure_sfx_library(ROOT)
        sfx_dst = audio_dst / "sfx"
        cues = {p.stem for p in sfx_dst.glob("*.wav")} if sfx_dst.is_dir() else set()
        preset_cfg = load_preset("vebay_v23_3d")
        event_map = dict(((preset_cfg.get("sfx") or {}).get("event_map") or {}))
        for cue_name in event_map.values():
            if isinstance(cue_name, str) and cue_name.strip():
                cues.add(cue_name.strip())
        for cue_name in ("bass_drop", "hit", "riser", "soft_swoosh", "soft_pop", "tiny_chime", "marimba_accent", "metal_latch", "route_trace", "whoosh"):
            cues.add(cue_name)
        if cues:
            if sfx_dst.is_dir():
                for stale_wav in sfx_dst.glob("*.wav"):
                    stale_wav.unlink(missing_ok=True)
            materialize_episode_sfx(target_dir, cues, root=ROOT)

        shot_dur_s = 0.0
        for wav_p in sorted(audio_dst.glob("SHOT_*.wav")):
            with wave.open(str(wav_p), "rb") as wf:
                shot_dur_s += wf.getnframes() / float(max(1, wf.getframerate()))
        bgm_wav = audio_dst / "bgm_documentary_original.wav"
        bgm_rep = target_dir / "reports" / "bgm_provenance.json"
        bgm_wav.unlink(missing_ok=True)
        bgm_rep.unlink(missing_ok=True)
        generate_documentary_bed(target_dir, max(12.0, shot_dur_s + 2.0))

    # 3. Clean geospatial + flag assets ONLY (explicitly exclude assets/reference_photos)
    assets_src = source_dir / "assets"
    assets_dst = target_dir / "assets"
    assets_dst.mkdir(parents=True, exist_ok=True)
    for subdir in ("flags", "nasa", "natural_earth", "satellite"):
        src_sub = assets_src / subdir
        if src_sub.is_dir():
            shutil.copytree(src_sub, assets_dst / subdir, dirs_exist_ok=True)

    map_data_path = target_dir / "map_data.json"
    if map_data_path.is_file():
        md = json.loads(map_data_path.read_text(encoding="utf-8"))
        if not md.get("sources"):
            ne_geo = assets_dst / "natural_earth" / "ne_10m_admin_0_countries.geojson"
            bm_jpg = assets_dst / "nasa" / "world.200401.3x5400x2700.jpg"
            src_rows: list[dict[str, str]] = []
            if ne_geo.is_file():
                src_rows.append({
                    "id": "natural_earth_v512_countries",
                    "dataset": "Natural Earth Vector 1:10m Admin 0 Countries",
                    "path": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
                    "source_url": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_admin_0_countries.geojson",
                    "license": "Public domain",
                    "sha256": _sha256_file(ne_geo),
                })
            if bm_jpg.is_file():
                src_rows.append({
                    "id": "nasa_bmng_2004_proxy",
                    "dataset": "NASA Earth Observatory Blue Marble Next Generation",
                    "path": "assets/nasa/world.200401.3x5400x2700.jpg",
                    "source_url": "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-base/january/world.200401.3x5400x2700.jpg",
                    "license": "NASA open data (no endorsement)",
                    "sha256": _sha256_file(bm_jpg),
                })
            if src_rows:
                md["sources"] = src_rows
                map_data_path.write_text(json.dumps(md, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Generic 3D GLB vessels + verified provenance (fail-closed root containment + license gate)
    from engine.entity_3d.license_policy import LicensePolicyEngine

    policy = LicensePolicyEngine(in_video_attribution=False, root=ROOT)
    registry_path = ROOT / "assets" / "3d" / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    dst_3d = assets_dst / "3d"
    dst_3d.mkdir(parents=True, exist_ok=True)

    malacca_allowed = {"vebay_container_ship_generic_400m", "vebay_container_ship_generic_lod_low"}
    staged_assets = []
    for entry in registry.get("assets") or []:
        if entry.get("asset_id") not in malacca_allowed:
            continue
        validated = policy.validate_entity_asset(
            entry,
            intended_role=str(entry.get("role") or "background"),
            verify_checksum=True,
        )
        src_glb = policy._resolve_contained_3d_asset_path(validated.model_rel_path, validated.asset_id)
        dst_glb = dst_3d / src_glb.name
        shutil.copy2(src_glb, dst_glb)
        actual_sha = _sha256_file(dst_glb)
        expected_sha = str(entry.get("checksum_sha256") or "").lower()
        if actual_sha != expected_sha:
            raise ValueError(f"Checksum mismatch for {dst_glb.name}: {actual_sha} != {expected_sha}")
        staged_assets.append({
            "asset_id": entry["asset_id"],
            "role": entry["role"],
            "path": dst_glb.relative_to(target_dir).as_posix(),
            "file": dst_glb.name,
            "sha256": actual_sha,
            "license": entry["license_id"],
            "license_id": entry["license_id"],
            "license_source": "https://creativecommons.org/publicdomain/zero/1.0/",
            "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "credit": str(entry.get("attribution_text") or "VEBAY Procedural Blender 5.3 Generator (CC0-1.0)"),
            "commercial_allowed": entry["commercial_allowed"],
            "attribution_required_in_video": entry["attribution_required_in_video"],
            "has_brand_logo": entry["has_brand_logo"],
            "source_url": entry["source_url"],
        })

    (dst_3d / "provenance.json").write_text(
        json.dumps(
            {
                "schema": "vebay.episode-3d-provenance.v1",
                "episode_id": target_dir.name,
                "baseline_reference": source_dir.name,
                "url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "license": "CC0-1.0",
                "credit": "VEBAY Procedural Blender 5.3 Generator (CC0-1.0)",
                "assets": staged_assets,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return target_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
    parser.add_argument("--no-clean", action="store_true")
    args = parser.parse_args()
    out = stage_malacca_3d_slice(
        source_dir=args.source,
        target_dir=args.target,
        clean_first=not args.no_clean,
    )
    print(f"STAGED_MALACCA_3D_SLICE {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
