"""Manifest + whitelist cleanup for ONE V23 QA run directory.

Only files registered in <run_root>/**/disposables.json are candidates, and each
candidate must:
  * resolve strictly inside the run root (case-normalized on Windows, no symlink
    or junction on the file or any ancestor directory);
  * be marked disposable=true and created_by_run == run_id in disposables.json;
  * not match any case-folded protected directory, suffix, or filename glob;
  * match the exact (st_dev, st_ino, st_size) recorded at plan() time right
    before unlink() in execute() (closing TOCTOU / forged-manifest attacks).
If ANY entry violates the rules the whole cleanup is refused.

Usage:
    python tools/qa_run_cleanup.py plan    --run-root reports/qa_runs/<run_id>
    python tools/qa_run_cleanup.py execute --manifest reports/qa_runs/<run_id>/cleanup_manifest.json \
        [--drive-readback readback.json]
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import datetime as _dt
import hashlib
import json
import os
import shutil
import stat
import sys
from fnmatch import fnmatchcase
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402

MAX_HASH_BYTES = 128 * 1024 * 1024

PROTECTED_SUFFIXES = {
    ".json", ".py", ".ps1", ".md", ".ts", ".tsx", ".js", ".mjs", ".jsx",
    ".toml", ".yaml", ".yml", ".srt", ".txt", ".mp4", ".mkv", ".mov", ".webm",
}
PROTECTED_NAME_GLOBS = (
    "script.*", "*contact_sheet*", "waveform.png",
    "spectrogram.png", "manifest.json", "*.sealed.json",
)
PROTECTED_DIR_PARTS = {
    "assets", "audio", "frames", "hook_frames", "contact_pages", "safezone_pages", "blind_ab",
    ".git", "engine", "backend", "frontend", "tools", "tests", "presets", "episodes",
}


def _norm_real(path: Path) -> str:
    return os.path.normcase(os.path.realpath(path))


def _pack_evidence_paths(run_root: Path) -> set[str]:
    protected: set[str] = set()
    for mf in sorted(run_root.glob("iter_*/artifact_pack/manifest.json")):
        if C.has_reparse_ancestor(mf, run_root):
            continue
        try:
            data = C.load_json(mf)
        except (OSError, json.JSONDecodeError):
            continue
        pack_dir = mf.parent
        protected.add(_norm_real(mf))
        for rel in (data.get("file_sha256") or {}):
            if isinstance(rel, str):
                protected.add(_norm_real(pack_dir / rel))
        for rel in (data.get("required_files") or []):
            if isinstance(rel, str):
                protected.add(_norm_real(pack_dir / rel))
        vid_path = (data.get("video") or {}).get("path")
        if isinstance(vid_path, str) and vid_path:
            protected.add(_norm_real(Path(vid_path)))
    return protected


def _check_entry(entry: dict, run_root: Path, run_id: str,
                 pack_evidence: set[str] | None = None) -> str | None:
    raw = entry.get("path")
    if not raw or not isinstance(raw, str):
        return "entry has no valid path"
    if C.has_reparse_ancestor(run_root, run_root.anchor):
        return f"run_root has symlink/junction ancestor: {run_root}"
    path = Path(raw)
    if not path.is_absolute():
        path = run_root / path
    if entry.get("disposable") is not True:
        return f"{raw}: not marked disposable=true"
    if entry.get("created_by_run") != run_id:
        return f"{raw}: created_by_run {entry.get('created_by_run')!r} != {run_id!r}"
    if C.has_reparse_ancestor(path, run_root):
        return f"{raw}: symlink/junction on path or ancestor is never deleted"
    if not C.is_within(path, run_root):
        return f"{raw}: outside the run directory {run_root}"
    real = Path(os.path.realpath(path))
    real_root = Path(os.path.realpath(run_root))
    norm_target = _norm_real(real)
    if norm_target == _norm_real(real_root):
        return f"{raw}: is the run root itself"
    if pack_evidence and norm_target in pack_evidence:
        return f"{raw}: protected pack evidence listed in manifest.json"
    try:
        rel_parts_raw = Path(norm_target).relative_to(Path(_norm_real(real_root))).parts[:-1]
    except ValueError:
        return f"{raw}: outside the run directory {run_root}"
    folded_parts = {part.casefold() for part in rel_parts_raw}
    hit_dirs = sorted(folded_parts & PROTECTED_DIR_PARTS)
    if hit_dirs:
        return f"{raw}: inside protected directory {hit_dirs}"
    name_cf = real.name.casefold()
    suffix_cf = real.suffix.casefold()
    if suffix_cf in PROTECTED_SUFFIXES:
        return f"{raw}: protected file type {real.suffix}"
    if any(fnmatchcase(name_cf, pat.casefold()) for pat in PROTECTED_NAME_GLOBS):
        return f"{raw}: protected evidence name"
    if path.exists():
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            return f"{raw}: symlink is never deleted"
        if stat.S_ISDIR(st.st_mode):
            return f"{raw}: directories are not deleted (list files explicitly)"
    return None


def collect(run_root: Path) -> tuple[str | None, list[dict], list[str]]:
    entries: list[dict] = []
    run_ids: set[str] = set()
    reg_errors: list[str] = []
    for reg in sorted(run_root.rglob("disposables.json")):
        if C.has_reparse_ancestor(reg, run_root):
            reg_errors.append(f"registry behind symlink/junction: {reg}")
            continue
        data = C.load_json(reg)
        rid = data.get("run_id")
        if rid:
            run_ids.add(rid)
        for e in data.get("entries", []):
            entries.append(dict(e, registry=str(reg)))
    if len(run_ids) > 1:
        reg_errors.append(f"conflicting run_ids in disposables.json: {sorted(run_ids)}")
    run_id = next(iter(run_ids)) if len(run_ids) == 1 else None
    return run_id, entries, reg_errors


def _canonical_plan_digest(run_id: str, run_root: Path, entries: list[dict]) -> str:
    payload = json.dumps({
        "run_id": run_id,
        "run_root": _norm_real(run_root),
        "entries": [
            {
                "path": _norm_real(Path(e["path"])),
                "kind": e.get("kind"),
                "file_stat": e.get("file_stat"),
            }
            for e in entries
        ],
    }, sort_keys=True)
    return C.sha256_text("vebay-v23-cleanup:" + payload)


def _win32_query_identity(p: Path) -> tuple[int, int, int] | None:
    if os.name != "nt":
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)]
    kernel32.GetFileInformationByHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    invalid = wintypes.HANDLE(-1).value
    h = kernel32.CreateFileW(str(p), 0x0080, 0x0001 | 0x0002 | 0x0004, None, 3, 0x00200000, None)
    if h == invalid or h is None:
        return None
    try:
        info = _BY_HANDLE_FILE_INFORMATION()
        if not kernel32.GetFileInformationByHandle(h, ctypes.byref(info)):
            return None
        fidx = (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow)
        wt = (int(info.ftLastWriteTime.dwHighDateTime) << 32) | int(info.ftLastWriteTime.dwLowDateTime)
        return int(info.dwVolumeSerialNumber), fidx, wt
    finally:
        kernel32.CloseHandle(h)


def plan(run_root: Path, run_id: str | None = None) -> dict:
    run_root = run_root.resolve()
    qa_runs_root = (C.ROOT / "reports" / "qa_runs").resolve()
    found_id, entries, reg_errors = collect(run_root)
    if not C.is_test_mode() and (not C.is_within(run_root, qa_runs_root) or run_root == qa_runs_root):
        reg_errors.append(f"production cleanup run_root must reside inside {qa_runs_root} (got {run_root})")
    run_id = run_id or found_id or run_root.name
    pack_ev = _pack_evidence_paths(run_root)
    accepted, refused = [], [{"path": None, "reason": err} for err in reg_errors]
    seen_paths: set[str] = set()
    for e in entries:
        why = _check_entry(e, run_root, run_id, pack_ev)
        if why:
            refused.append({"path": e.get("path"), "reason": why})
            continue
        p = (Path(e["path"]) if Path(e["path"]).is_absolute() else run_root / e["path"]).resolve()
        key = _norm_real(p)
        if key in seen_paths:
            continue
        seen_paths.add(key)
        fstat = None
        reclaim_bytes = 0
        if p.exists():
            st = os.lstat(p)
            sha = C.sha256_file(p) if st.st_size <= MAX_HASH_BYTES else None
            win_id = _win32_query_identity(p)
            fstat = {
                "dev": st.st_dev,
                "ino": st.st_ino,
                "size": st.st_size,
                "nlink": st.st_nlink,
                "mtime_ns": st.st_mtime_ns,
                "ctime_ns": st.st_ctime_ns,
                "mode": st.st_mode,
                "sha256": sha,
                "win_vol": win_id[0] if win_id else None,
                "win_idx": win_id[1] if win_id else None,
                "win_wt": win_id[2] if win_id else None,
            }
            reclaim_bytes = st.st_size if st.st_nlink <= 1 else 0
        accepted.append({
            "path": str(p),
            "kind": e.get("kind"),
            "size_bytes": fstat["size"] if fstat else 0,
            "reclaimable_bytes": reclaim_bytes,
            "exists": p.exists(),
            "file_stat": fstat,
        })
    status = "refused" if refused else "ready"
    digest = _canonical_plan_digest(run_id, run_root, accepted) if status == "ready" else None
    return {
        "run_id": run_id,
        "run_root": str(run_root),
        "dry_run": True,
        "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "status": status,
        "plan_digest": digest,
        "entries": accepted,
        "refused": refused,
        "total_bytes": sum(a["reclaimable_bytes"] for a in accepted),
    }


def _strip_win_prefix(raw_path: str) -> str:
    if raw_path.startswith("\\\\?\\UNC\\"):
        return "\\\\" + raw_path[8:]
    if raw_path.startswith("\\\\?\\"):
        return raw_path[4:]
    return raw_path


class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("dwFileAttributes", wintypes.DWORD),
        ("ftCreationTime", wintypes.FILETIME),
        ("ftLastAccessTime", wintypes.FILETIME),
        ("ftLastWriteTime", wintypes.FILETIME),
        ("dwVolumeSerialNumber", wintypes.DWORD),
        ("nFileSizeHigh", wintypes.DWORD),
        ("nFileSizeLow", wintypes.DWORD),
        ("nNumberOfLinks", wintypes.DWORD),
        ("nFileIndexHigh", wintypes.DWORD),
        ("nFileIndexLow", wintypes.DWORD),
    ]


class _FILE_DISPOSITION_INFO(ctypes.Structure):
    _fields_ = [("DeleteFile", wintypes.BOOLEAN)]


def _win32_kernel():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)]
    kernel32.GetFileInformationByHandle.restype = wintypes.BOOL
    kernel32.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    kernel32.GetFinalPathNameByHandleW.restype = wintypes.DWORD
    kernel32.ReadFile.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    kernel32.ReadFile.restype = wintypes.BOOL
    kernel32.SetFileInformationByHandle.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
    ]
    kernel32.SetFileInformationByHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    return kernel32


def _open_and_verify_win32(kernel32, p: Path, run_root: Path,
                           recorded: dict) -> tuple[int | None, str | None, str | None, int]:
    """Phase 1: open with FILE_FLAG_OPEN_REPARSE_POINT (no FILE_SHARE_DELETE) and verify identity/SHA on handle."""
    access = 0x00010000 | 0x0001 | 0x0080 | 0x00100000  # DELETE | FILE_READ_DATA | FILE_READ_ATTRIBUTES | SYNCHRONIZE
    share = 0x0001  # FILE_SHARE_READ only while pinned open -> blocks concurrent modification/rename/unlink
    flags = 0x00200000  # FILE_FLAG_OPEN_REPARSE_POINT
    invalid = wintypes.HANDLE(-1).value
    handle = kernel32.CreateFileW(str(p), access, share, None, 3, flags, None)
    if handle == invalid or handle is None:
        err = ctypes.get_last_error()
        if err in (2, 3):  # ERROR_FILE_NOT_FOUND / ERROR_PATH_NOT_FOUND
            return None, None, None, 0
        return None, None, f"{p}: WinError {err}", 0
    ok_keep = False
    try:
        info = _BY_HANDLE_FILE_INFORMATION()
        if not kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
            return None, f"TOCTOU abort: cannot query open handle for {p}", None, 0
        if info.dwFileAttributes & (0x10 | 0x400):  # DIRECTORY | REPARSE_POINT
            return None, f"TOCTOU abort: {p} became directory or reparse point", None, 0
        buf_len = kernel32.GetFinalPathNameByHandleW(handle, None, 0, 0)
        if buf_len == 0:
            return None, f"TOCTOU abort: cannot resolve final path by handle for {p}", None, 0
        buf = ctypes.create_unicode_buffer(buf_len + 2)
        if kernel32.GetFinalPathNameByHandleW(handle, buf, buf_len + 2, 0) == 0:
            return None, f"TOCTOU abort: final path resolution failed for {p}", None, 0
        final_p = Path(_strip_win_prefix(buf.value))
        if not C.is_within(final_p, run_root) or C.has_reparse_ancestor(final_p, run_root):
            return None, f"TOCTOU abort: handle resolved outside run_root ({final_p})", None, 0
        size = (int(info.nFileSizeHigh) << 32) | int(info.nFileSizeLow)
        if size != recorded.get("size"):
            return None, f"TOCTOU abort: file identity changed after plan() for {p} (size {size} != {recorded.get('size')})", None, 0
        win_vol = int(info.dwVolumeSerialNumber)
        win_idx = (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow)
        win_wt = (int(info.ftLastWriteTime.dwHighDateTime) << 32) | int(info.ftLastWriteTime.dwLowDateTime)
        if recorded.get("win_vol") is not None and (win_vol, win_idx) != (recorded.get("win_vol"), recorded.get("win_idx")):
            return None, f"TOCTOU abort: handle volume/file-index changed after plan() for {p}", None, 0
        expected_sha = recorded.get("sha256")
        if expected_sha is not None:
            digest = hashlib.sha256()
            chunk_buf = ctypes.create_string_buffer(1 << 20)
            read_n = wintypes.DWORD(0)
            while True:
                ok_read = kernel32.ReadFile(handle, chunk_buf, 1 << 20, ctypes.byref(read_n), None)
                if not ok_read:
                    return None, f"TOCTOU abort: failed reading handle for SHA verification on {p}", None, 0
                if read_n.value == 0:
                    break
                digest.update(chunk_buf.raw[:read_n.value])
            if digest.hexdigest() != expected_sha:
                return None, f"TOCTOU abort: file contents changed after plan() for {p} (SHA-256 mismatch)", None, 0
        elif recorded.get("win_wt") is not None and win_wt != recorded.get("win_wt"):
            return None, f"TOCTOU abort: large file write-time on handle changed after plan() for {p}", None, 0
        freed = size if int(info.nNumberOfLinks) <= 1 else 0
        ok_keep = True
        return handle, None, None, freed
    finally:
        if not ok_keep:
            kernel32.CloseHandle(handle)


def _verify_and_delete_posix(p: Path, run_root: Path, recorded: dict) -> tuple[str | None, str | None, int]:
    if not p.exists():
        return None, None, 0
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(p, os.O_RDONLY | nofollow)
    except OSError as exc:
        return None, f"{p}: {exc}", 0
    try:
        st = os.fstat(fd)
        if stat.S_ISLNK(st.st_mode) or stat.S_ISDIR(st.st_mode):
            return f"TOCTOU abort: {p} became symlink/directory", None, 0
        if (st.st_dev, st.st_ino, st.st_size) != (recorded.get("dev"), recorded.get("ino"), recorded.get("size")):
            return f"TOCTOU abort: file identity changed after plan() for {p}", None, 0
        expected_sha = recorded.get("sha256")
        if expected_sha is not None:
            digest = hashlib.sha256()
            while True:
                blk = os.read(fd, 1 << 20)
                if not blk:
                    break
                digest.update(blk)
            if digest.hexdigest() != expected_sha:
                return f"TOCTOU abort: file contents changed after plan() for {p} (SHA-256 mismatch)", None, 0
    finally:
        os.close(fd)
    st_pre = os.lstat(p)
    if (st_pre.st_dev, st_pre.st_ino) != (recorded.get("dev"), recorded.get("ino")):
        return f"TOCTOU abort: path swapped before unlink for {p}", None, 0
    try:
        p.unlink()
        return None, None, st_pre.st_size if st_pre.st_nlink <= 1 else 0
    except OSError as exc:
        return None, f"{p}: {exc}", 0


def _disk_free() -> dict:
    out = {}
    for drive in ("C:\\", "D:\\") if os.name == "nt" else ("/",):
        try:
            usage = shutil.disk_usage(drive)
            out[drive] = round(usage.free / 1024 ** 3, 2)
        except OSError:
            pass
    return out


def execute(manifest_path: Path, drive_readback: Path | None = None) -> dict:
    manifest_path = manifest_path.resolve()
    manifest = C.load_json(manifest_path)
    run_root = Path(manifest["run_root"]).resolve()
    run_id = manifest["run_id"]
    report: dict = {"manifest": str(manifest_path), "run_id": run_id, "deleted": [], "errors": [], "refused": []}
    if _norm_real(manifest_path.parent) != _norm_real(run_root):
        report["refused"].append("cleanup manifest must live in the run root it describes")
    if manifest.get("status") != "ready" or manifest.get("refused"):
        report["refused"].append("manifest was not a clean 'ready' plan")

    qa_runs_root = (C.ROOT / "reports" / "qa_runs").resolve()
    if not C.is_test_mode() and (not C.is_within(run_root, qa_runs_root) or run_root == qa_runs_root):
        report["refused"].append(f"production cleanup run_root must reside inside {qa_runs_root}")
    finals = sorted(run_root.glob("iter_*/final_qa_status.json"))
    packs = sorted(run_root.glob("iter_*/artifact_pack/manifest.json"))
    if not finals or not packs:
        report["refused"].append("preconditions: final_qa_status.json and pack manifest (artifact hash) required")
    else:
        for fp in finals:
            if C.validate_schema(C.load_json(fp), C.load_schema("final")):
                report["refused"].append(f"precondition failed: invalid final_qa_status.json at {fp}")
        for mp in packs:
            v_sha = str((C.load_json(mp).get("video") or {}).get("sha256") or "")
            if len(v_sha) != 64:
                report["refused"].append(f"precondition failed: pack manifest missing valid video.sha256 at {mp}")
    if drive_readback is not None:
        rb = C.load_json(drive_readback)
        shas = {C.load_json(p)["video"]["sha256"] for p in packs}
        if rb.get("sha256") not in shas or rb.get("verified") is not True:
            report["refused"].append("drive read-back does not confirm the reviewed artifact SHA-256")

    # Re-read disposables.json registries and bind every manifest entry to a valid registry entry
    pack_ev = _pack_evidence_paths(run_root)
    found_id, reg_entries, reg_errors = collect(run_root)
    report["refused"].extend(reg_errors)
    if found_id and found_id != run_id:
        report["refused"].append(f"manifest run_id {run_id!r} != registry run_id {found_id!r}")
    reg_map: dict[str, dict] = {}
    for re_item in reg_entries:
        why_reg = _check_entry(re_item, run_root, run_id, pack_ev)
        if why_reg:
            report["refused"].append(f"registry tainted: {why_reg}")
            continue
        rp = Path(re_item["path"]) if Path(re_item["path"]).is_absolute() else run_root / re_item["path"]
        reg_map[_norm_real(rp)] = re_item

    manifest_entries = manifest.get("entries", [])
    expected_digest = _canonical_plan_digest(run_id, run_root, manifest_entries)
    if manifest.get("plan_digest") != expected_digest:
        report["refused"].append("cleanup manifest plan_digest mismatch (forged or edited manifest)")

    for e in manifest_entries:
        raw_p = e.get("path")
        if not raw_p:
            report["refused"].append("manifest entry missing path")
            continue
        key = _norm_real(Path(raw_p))
        if key not in reg_map:
            report["refused"].append(f"{raw_p}: not registered in disposables.json for run {run_id!r}")
            continue
        why = _check_entry(reg_map[key], run_root, run_id, pack_ev)
        if why:
            report["refused"].append(why)

    if report["refused"]:
        report["status"] = "refused"
        return report

    before = _disk_free()
    freed = 0
    if os.name == "nt":
        kernel32 = _win32_kernel()
        pinned_handles: list[tuple[Path, int, int]] = []
        try:
            # Phase 1: open & verify ALL candidate handles before deleting ANY entry (all-or-nothing refusal)
            for e in manifest_entries:
                p = Path(e["path"])
                if C.has_reparse_ancestor(p, run_root) or not C.is_within(p, run_root):
                    report["refused"].append(f"TOCTOU abort: reparse point or escape detected on {p}")
                    report["status"] = "refused"
                    return report
                recorded = e.get("file_stat")
                if not recorded:
                    if p.exists():
                        report["refused"].append(f"TOCTOU abort: {p} appeared after plan() recorded exists=False")
                        report["status"] = "refused"
                        return report
                    continue
                handle, refusal, io_err, n_freed = _open_and_verify_win32(kernel32, p, run_root, recorded)
                if refusal:
                    report["refused"].append(refusal)
                    report["status"] = "refused"
                    return report
                if io_err:
                    report["refused"].append(f"handle open failed before commit: {io_err}")
                    report["status"] = "refused"
                    return report
                if handle is not None:
                    pinned_handles.append((p, handle, n_freed))
            # Phase 2: every entry verified -> commit handle-bound deletion
            disp = _FILE_DISPOSITION_INFO(DeleteFile=True)
            for p, handle, n_freed in pinned_handles:
                if not kernel32.SetFileInformationByHandle(handle, 4, ctypes.byref(disp), ctypes.sizeof(disp)):
                    err = ctypes.get_last_error()
                    report["errors"].append(f"{p}: SetFileInformationByHandle failed (WinError {err})")
                else:
                    freed += n_freed
                    report["deleted"].append(str(p))
        finally:
            for _p, handle, _nf in pinned_handles:
                kernel32.CloseHandle(handle)
    else:
        for e in manifest_entries:
            p = Path(e["path"])
            if C.has_reparse_ancestor(p, run_root) or not C.is_within(p, run_root):
                report["refused"].append(f"TOCTOU abort: reparse point or escape detected on {p}")
                report["status"] = "refused"
                return report
            recorded = e.get("file_stat")
            if not recorded:
                if p.exists():
                    report["refused"].append(f"TOCTOU abort: {p} appeared after plan() recorded exists=False")
                    report["status"] = "refused"
                    return report
                continue
            refusal, io_err, n_freed = _verify_and_delete_posix(p, run_root, recorded)
            if refusal:
                report["refused"].append(refusal)
                report["status"] = "refused"
                return report
            if io_err:
                report["errors"].append(io_err)
                continue
            if n_freed or not p.exists():
                freed += n_freed
                report["deleted"].append(str(p))
    report.update({
        "status": "done" if not report["errors"] else "partial",
        "freed_bytes": freed,
        "disk_free_gb_before": before,
        "disk_free_gb_after": _disk_free(),
        "note": "Freed space is housekeeping, not QA approval.",
    })
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("plan")
    pp.add_argument("--run-root", required=True)
    pe = sub.add_parser("execute")
    pe.add_argument("--manifest", required=True)
    pe.add_argument("--drive-readback")
    args = p.parse_args(argv)
    if args.cmd == "plan":
        result = plan(Path(args.run_root))
        C.write_json(Path(args.run_root) / "cleanup_manifest.json", result)
        print(json.dumps({k: result[k] for k in ("status", "total_bytes")} | {"refused": result["refused"]},
                         ensure_ascii=False))
        return 0 if result["status"] == "ready" else 1
    result = execute(Path(args.manifest), Path(args.drive_readback) if args.drive_readback else None)
    C.write_json(Path(args.manifest).with_name("cleanup_report.json"), result)
    print(json.dumps({k: result.get(k) for k in ("status", "freed_bytes", "disk_free_gb_after", "refused")},
                     ensure_ascii=False))
    return 0 if result["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
