"""Disk Guard & stale intermediate frame cleanup utility."""
from __future__ import annotations

import argparse
from fnmatch import fnmatch
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
EPISODES = ROOT / "episodes"

_TEMP_RENDER_DIR_PREFIXES = (
    "composed_frames",
    "edited_frames",
    "storyboard_base_frames",
    "frames",
    "temp_renders",
    "reference_audit_frames",
    "benchmark_frames",
    "qa_frames",
    "blender_master",
    "blender_preview",
    "nasa_war_map_review",
    "performance_preview",
    "inspection",
    "map_3d_review",
    "hybrid_library_review",
    "cinematic_integration_smoke",
    "terrain3d_gpu",
    "review_depth",
    "scene_type_fix_samples",
)

_SAFE_SYSTEM_TEMP_PREFIXES = (
    "playwright_chromiumdev_profile-",
    "vebay-motion-canvas-",
    "vebay_reference_qa_",
    "vebay_tmp_",
)

_PROTECTED_DRAFT_EPISODE_PREFIXES = (
    "EP_056",
    "VEBAY_BENCH_",
    "EP_VISUAL_2_0",
    "EP_TEST_GENERIC",
    "EP_QA10_",
    "EP_VIRAL_",
    "EP_VEBAY_B01_",
)
_PROTECTED_DRAFT_EPISODES = {
    "EP_058_NEW_PROJECTEP_E2E_VN_FULLSTACK_261204_202817",
}


def _is_temp_render_dir(name: str, *, keep_earth_cache: bool) -> bool:
    if name.startswith("cinematic_earth_frames"):
        return not keep_earth_cache
    if name.startswith(_TEMP_RENDER_DIR_PREFIXES):
        return True
    return name.endswith(("_frames", "_frames_v2")) or "_frames_" in name


def _is_superseded_draft_mp4(
    folder_name: str,
    file_name: str,
    *,
    keep_mp4_names: set[str] | None,
) -> bool:
    lower = file_name.lower()
    if not lower.endswith(".mp4"):
        return False
    if keep_mp4_names is not None and file_name in keep_mp4_names:
        return False
    if lower.endswith(".tmp.mp4") or lower.endswith("internal_preview.mp4") or lower == "blender_master.mp4":
        return True
    if folder_name in _PROTECTED_DRAFT_EPISODES or folder_name.startswith(_PROTECTED_DRAFT_EPISODE_PREFIXES):
        return False
    is_superseded_folder = (
        folder_name == "EP_VEBAY_B02_BAB_EL_MANDEB_261205_145614"
        or folder_name.startswith("EP_058_NEW_PROJECT_26")
    )
    if is_superseded_folder and fnmatch(lower, "prototype_*shots*.mp4"):
        return file_name not in {
            "animatic_540p30.mp4",
            "production_1080p60.mp4",
            "animatic_v23_540p30.mp4",
            "motion_v23_720p60.mp4",
            "production_v23_1080p60.mp4",
        } and "_final" not in lower
    return False


def _is_link_or_junction(path_or_entry: Any) -> bool:
    try:
        if path_or_entry.is_symlink():
            return True
        is_junction = getattr(path_or_entry, "is_junction", None)
        return bool(callable(is_junction) and is_junction())
    except OSError:
        return True


def disk_status() -> dict[str, dict[str, float]]:
    """Return total, used, and free space in GB for drives C:/ and D:/ (or root on POSIX)."""
    out: dict[str, dict[str, float]] = {}
    for drive in ("C:/", "D:/"):
        path = Path(drive)
        if not path.exists():
            continue
        usage = shutil.disk_usage(path)
        out[drive[0]] = {
            "total_gb": round(usage.total / 1e9, 2),
            "used_gb": round(usage.used / 1e9, 2),
            "free_gb": round(usage.free / 1e9, 2),
        }
    if not out:
        usage = shutil.disk_usage(ROOT)
        out["root"] = {
            "total_gb": round(usage.total / 1e9, 2),
            "used_gb": round(usage.used / 1e9, 2),
            "free_gb": round(usage.free / 1e9, 2),
        }
    return out


def _dir_size(path: Path) -> int:
    if _is_link_or_junction(path):
        return 0
    total = 0
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if _is_link_or_junction(entry):
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def _contains_link_or_junction(path: Path) -> bool:
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    if _is_link_or_junction(entry):
                        return True
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            return True
    return False


def _remove_tree(path: Path, folder: Path, removed_items: list[str]) -> int:
    if _is_link_or_junction(path):
        return 0
    before = _dir_size(path)
    if _contains_link_or_junction(path):
        freed = 0
        try:
            with os.scandir(path) as entries:
                for entry in list(entries):
                    child = Path(entry.path)
                    if _is_link_or_junction(entry):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        freed += _remove_tree(child, folder, removed_items)
                    elif entry.is_file(follow_symlinks=False):
                        freed += _remove_file(child, folder, removed_items)
        except OSError:
            pass
        return freed
    shutil.rmtree(path, ignore_errors=True)
    if not path.exists():
        removed_items.append(str(path.relative_to(folder)))
        return before
    after = _dir_size(path)
    return max(0, before - after)


def _remove_file(path: Path, folder: Path, removed_items: list[str]) -> int:
    if _is_link_or_junction(path):
        return 0
    try:
        size = path.stat(follow_symlinks=False).st_size
    except OSError:
        size = 0
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return 0
    if not path.exists():
        removed_items.append(str(path.relative_to(folder)))
        return size
    return 0


def cleanup_episode_temp(
    folder: Path,
    *,
    keep_earth_cache: bool = False,
    keep_mp4_names: set[str] | None = None,
    purge_drafts: bool = False,
) -> dict[str, Any]:
    """Delete stale PNG frame dumps and temp files in an episode directory.

    Always preserves script.md, episode_config.json, audio/, assets/,
    contact_sheet.png, benchmark_report.json, and kept final MP4 outputs.
    """
    removed_bytes = 0
    removed_items: list[str] = []
    if _is_link_or_junction(folder) or not folder.is_dir():
        return {
            "episode": folder.name,
            "freed_bytes": 0,
            "freed_gb": 0.0,
            "removed_count": 0,
            "removed": removed_items,
        }

    renders = folder / "renders"
    if renders.is_dir() and not _is_link_or_junction(renders):
        for entry in list(renders.iterdir()):
            if _is_link_or_junction(entry):
                continue
            if entry.is_dir():
                if _is_temp_render_dir(entry.name, keep_earth_cache=keep_earth_cache):
                    removed_bytes += _remove_tree(entry, folder, removed_items)
            elif entry.is_file():
                if entry.name.endswith(".tmp.mp4"):
                    removed_bytes += _remove_file(entry, folder, removed_items)
                elif (
                    keep_mp4_names is not None
                    and entry.suffix.lower() == ".mp4"
                    and entry.name not in keep_mp4_names
                    and not entry.name.endswith("_vebay_master.mp4")
                ):
                    removed_bytes += _remove_file(entry, folder, removed_items)
                elif purge_drafts and _is_superseded_draft_mp4(
                    folder.name,
                    entry.name,
                    keep_mp4_names=keep_mp4_names,
                ):
                    removed_bytes += _remove_file(entry, folder, removed_items)

    reports = folder / "reports"
    if reports.is_dir() and not _is_link_or_junction(reports):
        for stale_name in ("reference_audit_frames", "storyboard_frames", "frames", "temp_renders"):
            target = reports / stale_name
            if target.is_dir() and not _is_link_or_junction(target):
                removed_bytes += _remove_tree(target, folder, removed_items)
        benchmarks = reports / "benchmarks"
        if benchmarks.is_dir() and not _is_link_or_junction(benchmarks):
            for bench_dir in benchmarks.iterdir():
                if _is_link_or_junction(bench_dir) or not bench_dir.is_dir():
                    continue
                for sub_name in ("frames", "frames_tmp"):
                    frames_dir = bench_dir / sub_name
                    if frames_dir.is_dir() and not _is_link_or_junction(frames_dir):
                        removed_bytes += _remove_tree(frames_dir, folder, removed_items)

    return {
        "episode": folder.name,
        "freed_bytes": removed_bytes,
        "freed_gb": round(removed_bytes / 1e9, 3),
        "removed_count": len(removed_items),
        "removed": removed_items,
    }


def cleanup_all_episodes(
    episodes_root: Path = EPISODES,
    *,
    active_episode: str | None = None,
    keep_active_earth_cache: bool = False,
    keep_active_mp4_names: set[str] | None = None,
    purge_drafts: bool = False,
) -> dict[str, Any]:
    """Reclaim disk space by removing intermediate PNG dumps across episodes."""
    before = disk_status()
    results = []
    total_bytes = 0
    if episodes_root.is_dir() and not _is_link_or_junction(episodes_root):
        for ep in sorted(episodes_root.iterdir()):
            if _is_link_or_junction(ep) or not ep.is_dir():
                continue
            is_active = bool(active_episode and ep.name == active_episode)
            mp4_names = keep_active_mp4_names if is_active else None
            # For active episode cleanup, keep only the 3 reference benchmark MP4s if requested.
            if is_active and mp4_names is None:
                mp4_names = {
                    "prototype_2shots_vebay_master.mp4",
                    "prototype_2shots_geoglobe.mp4",
                    "prototype_2shots_varykhampha.mp4",
                    "prototype_2shots_mapmath.mp4",
                }
            res = cleanup_episode_temp(
                ep,
                keep_earth_cache=(keep_active_earth_cache and is_active),
                keep_mp4_names=mp4_names,
                purge_drafts=purge_drafts,
            )
            total_bytes += int(res["freed_bytes"])
            if res["removed_count"] > 0 or res["freed_bytes"] > 0:
                results.append(res)
    after = disk_status()
    return {
        "before": before,
        "after": after,
        "freed_gb": round(total_bytes / 1e9, 3),
        "cleaned_episodes": len(results),
        "details": results,
    }


def cleanup_system_temp(temp_root: Path | None = None) -> dict[str, Any]:
    """Remove only VEBAY/Playwright scratch directories & files inside system temp."""
    root = temp_root if temp_root is not None else Path(tempfile.gettempdir())
    removed_bytes = 0
    removed_items: list[str] = []
    if _is_link_or_junction(root) or not root.is_dir():
        return {"temp_root": str(root), "freed_bytes": 0, "freed_gb": 0.0, "removed_count": 0, "removed": removed_items}
    try:
        entries = list(root.iterdir())
    except OSError:
        entries = []
    for entry in entries:
        if _is_link_or_junction(entry):
            continue
        if not any(entry.name.startswith(prefix) for prefix in _SAFE_SYSTEM_TEMP_PREFIXES):
            continue
        if entry.is_dir():
            removed_bytes += _remove_tree(entry, root, removed_items)
        elif entry.is_file():
            removed_bytes += _remove_file(entry, root, removed_items)
    return {
        "temp_root": str(root),
        "freed_bytes": removed_bytes,
        "freed_gb": round(removed_bytes / 1e9, 3),
        "removed_count": len(removed_items),
        "removed": removed_items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect drives and purge stale render frame PNGs and drafts.")
    parser.add_argument("--check", action="store_true", help="Print drive space status only.")
    parser.add_argument("--cleanup", action="store_true", help="Purge stale intermediate frames across episodes.")
    parser.add_argument("--purge-drafts", action="store_true", help="Also delete unshipped draft/internal preview MP4s.")
    parser.add_argument("--clean-system-temp", action="store_true", help="Also purge VEBAY/Playwright scratch dirs in %TEMP%.")
    parser.add_argument("--active", type=str, default=None, help="Active episode ID.")
    parser.add_argument("--keep-earth-cache", action="store_true", help="Preserve active episode Earth cache.")
    args = parser.parse_args()

    if args.check or not (args.cleanup or args.clean_system_temp):
        print(json.dumps({"disk": disk_status()}, indent=2))
        if not (args.cleanup or args.clean_system_temp):
            return 0
    out: dict[str, Any] = {}
    if args.cleanup:
        out["episodes_cleanup"] = cleanup_all_episodes(
            EPISODES,
            active_episode=args.active,
            keep_active_earth_cache=args.keep_earth_cache,
            purge_drafts=args.purge_drafts,
        )
    if args.clean_system_temp:
        out["system_temp_cleanup"] = cleanup_system_temp()
    out["disk_after"] = disk_status()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
