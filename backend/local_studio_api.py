"""VEBAY Studio local FastAPI service.

One localhost service owns projects, persistent render jobs, uploads, engine
subprocesses, realtime progress and the compiled React application. Browser
clients never receive shell access and files stay inside ``episodes/<ID>``.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import wave
import weakref
from contextlib import asynccontextmanager, contextmanager
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

def _parse_env_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None
    key, _, raw_val = stripped.partition("=")
    key = key.strip()
    if key.startswith("export "):
        key = key[7:].strip()
    if not key:
        return None
    val = raw_val.strip()
    if val.startswith(('"', "'")):
        quote = val[0]
        escaped = False
        chars: list[str] = []
        end_idx = -1
        for idx in range(1, len(val)):
            ch = val[idx]
            if quote == '"' and not escaped and ch == "\\":
                escaped = True
                continue
            if not escaped and ch == quote:
                end_idx = idx
                break
            chars.append(ch)
            escaped = False
        if end_idx != -1:
            trailing = val[end_idx + 1 :].strip()
            if not trailing or trailing.startswith("#"):
                return key, "".join(chars)
    val = re.split(r"\s+#", val, maxsplit=1)[0].strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
        val = val[1:-1]
    return key, val


def _load_env_file() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            parsed = _parse_env_line(line)
            if parsed is None:
                continue
            key, val = parsed
            if key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_env_file()

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine.vieneu_provider import (
    DEFAULT_MODE as VIENEU_DEFAULT_MODE,
    DEFAULT_VOICE as VIENEU_DEFAULT_VOICE,
    EXPRESSIVE_VERSION as VIENEU_EXPRESSIVE_VERSION,
    PHONETIC_ENGINE_VERSION as VIENEU_PHONETIC_VERSION,
    SUPPORTED_MODES as VIENEU_MODES,
    VieNeuError,
    _expressive_prosody_params,
    _shape_expressive_narration,
    list_voices as vieneu_voices,
    load_config as load_voice_config,
    normalize_vietnamese_narration,
    package_status as vieneu_status,
    resolve_pause_params,
    save_config as save_voice_config,
    split_expressive_clauses,
    synthesize as vieneu_synthesize,
    voice_outputs_current,
    wav_info as vieneu_wav_info,
)
from engine.sfx_engine import SFX_GENERATORS, ensure_sfx_library
from engine.media_warehouse import (
    WAREHOUSE,
    asset_path as warehouse_asset_path,
    generate_starter_pack,
    get_item as get_warehouse_item,
    import_asset as import_warehouse_asset,
    initialize as initialize_warehouse,
    list_items as list_warehouse_items,
    sources as warehouse_sources,
    stage_for_episode,
)
from engine.universal_script_parser import normalize_script_markdown, parse_script
from engine.openrouter_client import api_key_ring as openrouter_key_ring, set_runtime_api_keys as set_runtime_openrouter_keys
from engine.editorial_policy import list_presets, load_preset
from .script_preflight import (
    _parse_strict_for_preflight,
    build_chatgpt_prompt_pack,
    sanitize_authored_script,
    stage_script_sfx,
    validate_script_preflight,
)

ROOT = Path(__file__).resolve().parents[1]
EPISODES = Path(os.environ.get("VEBAY_EPISODES_DIR") or (ROOT / "episodes")).resolve()
STATE = Path(os.environ.get("VEBAY_STATE_DIR") or (ROOT / ".vebay")).resolve()
DB_PATH = Path(os.environ.get("VEBAY_STUDIO_DB_PATH") or (STATE / "studio.sqlite3")).resolve()
FRONTEND_DIST = ROOT / "frontend" / "dist"
PROJECT_ID = re.compile(r"(?:EP|VEBAY_BENCH)_[A-Z0-9_]{2,80}")
ALLOWED_UPLOADS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".json", ".md", ".zip", ".wav", ".mp3", ".glb", ".gltf", ".blend"}
MAX_UPLOAD = 250 * 1024 * 1024
MAX_WAREHOUSE_UPLOAD = 50 * 1024 * 1024
PROCESSES: dict[str, subprocess.Popen] = {}
PROCESS_BIRTHS: dict[int, str] = {}
PROCESS_JOBS: dict[int, Any] = {}
PROCESS_REFS: dict[int, Any] = {}
PROCESS_LOCK = threading.Lock()
PROJECT_LOCKS: dict[str, threading.RLock] = {}
PROJECT_LOCKS_GUARD = threading.Lock()
OPENROUTER_KEY_LOCK = threading.Lock()
VENDOR_CACHE_LOCK = threading.Lock()
_VENDOR_CATALOG_CACHE: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
_VENDOR_SHA256_CACHE: dict[Path, tuple[int, int, str]] = {}
_VENDOR_DISK_LOADED_STATE: Path | None = None
_VENDOR_DISK_DIRTY = False
_REAL_POPEN = subprocess.Popen


def _project_lock(project_id: str) -> threading.RLock:
    with PROJECT_LOCKS_GUARD:
        lock = PROJECT_LOCKS.get(project_id)
        if lock is None:
            lock = threading.RLock()
            PROJECT_LOCKS[project_id] = lock
        return lock


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    temp = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
    try:
        temp.write_bytes(data)
        temp.replace(target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _win32_handle_birth_token(handle: Any) -> str | None:
    """Return Windows creation timestamp string for an open process handle when still alive."""
    if os.name != "nt" or not handle:
        return None
    import ctypes

    class _WinFileTime(ctypes.Structure):
        _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    kernel32.GetProcessTimes.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_WinFileTime),
        ctypes.POINTER(_WinFileTime),
        ctypes.POINTER(_WinFileTime),
        ctypes.POINTER(_WinFileTime),
    ]
    exit_code = ctypes.c_ulong()
    if not kernel32.GetExitCodeProcess(int(handle), ctypes.byref(exit_code)) or exit_code.value != 259:
        return None
    created, exited, kernel_t, user_t = _WinFileTime(), _WinFileTime(), _WinFileTime(), _WinFileTime()
    if kernel32.GetProcessTimes(
        int(handle),
        ctypes.byref(created),
        ctypes.byref(exited),
        ctypes.byref(kernel_t),
        ctypes.byref(user_t),
    ):
        return str((created.dwHighDateTime << 32) | created.dwLowDateTime)
    return "nt-live"


def _win32_process_birth_token(pid: int) -> str | None:
    """Return Windows creation timestamp string when PID is alive, else None."""
    if os.name != "nt" or not pid or int(pid) <= 0:
        return None
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return None
    try:
        return _win32_handle_birth_token(handle)
    finally:
        kernel32.CloseHandle(handle)


def _process_birth_token(pid: int | None) -> str | None:
    """Return an OS process birth token when PID is running, else None."""
    if not pid or pid <= 0:
        return None
    if os.name == "nt":
        return _win32_process_birth_token(int(pid))
    try:
        os.kill(int(pid), 0)
    except OSError:
        return None
    stat_file = Path(f"/proc/{int(pid)}/stat")
    if stat_file.is_file():
        try:
            fields = stat_file.read_text(encoding="utf-8", errors="replace").rpartition(")")[2].split()
            if len(fields) > 19:
                return fields[19]
        except OSError:
            pass
    try:
        ps = subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(int(pid))],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        lstart = ps.stdout.strip() if ps.returncode == 0 else ""
        if lstart:
            return f"ps:{' '.join(lstart.split())}"
    except (OSError, subprocess.SubprocessError):
        pass
    return "posix-live"


def _is_process_alive(pid: int | None) -> bool:
    """Return True when the given OS process ID is still running."""
    return _process_birth_token(pid) is not None


BACKEND_INSTANCE_ID = f"{uuid.uuid4().hex}@{os.getpid()}:{_process_birth_token(os.getpid()) or '0'}"


def _win32_close_handle(handle: Any) -> None:
    if os.name != "nt" or not handle:
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    try:
        kernel32.CloseHandle(int(handle))
    except Exception:
        pass


def _win32_assign_kill_on_close_job(proc_handle: Any) -> Any:
    """Attach a real Windows process handle to a KILL_ON_JOB_CLOSE Job Object when supported."""
    if os.name != "nt" or not proc_handle:
        return None
    import ctypes

    class _BasicLimitInfo(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class _IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
        )]

    class _ExtendedLimitInfo(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BasicLimitInfo),
            ("IoInfo", _IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    kernel32.SetInformationJobObject.restype = ctypes.c_int
    kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.AssignProcessToJobObject.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    h_job = kernel32.CreateJobObjectW(None, None)
    if not h_job:
        return None
    info = _ExtendedLimitInfo()
    info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    try:
        if (
            not kernel32.SetInformationJobObject(h_job, 9, ctypes.byref(info), ctypes.sizeof(info))
            or not kernel32.AssignProcessToJobObject(h_job, int(proc_handle))
        ):
            kernel32.CloseHandle(h_job)
            return None
        return h_job
    except Exception:
        kernel32.CloseHandle(h_job)
        return None


def _cleanup_gc_entry(proc_id: int, dead_ref: Any) -> None:
    stale_job = None
    with PROCESS_LOCK:
        if PROCESS_REFS.get(proc_id) is dead_ref:
            PROCESS_REFS.pop(proc_id, None)
            PROCESS_BIRTHS.pop(proc_id, None)
            stale_job = PROCESS_JOBS.pop(proc_id, None)
    if stale_job is not None:
        _win32_close_handle(stale_job)


def _tracked_birth_for_proc_locked(proc: Any) -> tuple[str | None, Any]:
    """Return tracked birth token iff PROCESS_REFS confirms no id(proc) GC reuse; must hold PROCESS_LOCK."""
    proc_id = id(proc)
    ref = PROCESS_REFS.get(proc_id)
    if ref is not None and ref() is not proc:
        PROCESS_REFS.pop(proc_id, None)
        PROCESS_BIRTHS.pop(proc_id, None)
        return None, PROCESS_JOBS.pop(proc_id, None)
    return PROCESS_BIRTHS.get(proc_id), None


def _track_process(job_id: str, proc: subprocess.Popen) -> str | None:
    birth = None
    h_job = None
    if os.name == "nt":
        handle = getattr(proc, "_handle", None)
        birth = _win32_handle_birth_token(handle)
        h_job = _win32_assign_kill_on_close_job(handle)
    if not birth:
        birth = _process_birth_token(getattr(proc, "pid", None))
    proc_id = id(proc)
    try:
        proc_ref = weakref.ref(proc, lambda dead, pid_key=proc_id: _cleanup_gc_entry(pid_key, dead))
    except TypeError:
        proc_ref = None
    stale_jobs: list[Any] = []
    with PROCESS_LOCK:
        previous = PROCESSES.get(job_id)
        if previous is not None and previous is not proc:
            prev_id = id(previous)
            PROCESS_BIRTHS.pop(prev_id, None)
            PROCESS_REFS.pop(prev_id, None)
            prev_job = PROCESS_JOBS.pop(prev_id, None)
            if prev_job is not None:
                stale_jobs.append(prev_job)
        old_same_id_job = PROCESS_JOBS.pop(proc_id, None)
        if old_same_id_job is not None:
            stale_jobs.append(old_same_id_job)
        PROCESS_BIRTHS.pop(proc_id, None)
        PROCESS_REFS.pop(proc_id, None)
        PROCESSES[job_id] = proc
        if proc_ref is not None:
            PROCESS_REFS[proc_id] = proc_ref
        if birth and birth not in {"0", "nt-live", "posix-live"}:
            PROCESS_BIRTHS[proc_id] = birth
        if h_job is not None:
            PROCESS_JOBS[proc_id] = h_job
    for hj in stale_jobs:
        _win32_close_handle(hj)
    return birth


def _untrack_process(job_id: str, expected_proc: subprocess.Popen | None = None) -> None:
    jobs_to_close: list[Any] = []
    with PROCESS_LOCK:
        cur = PROCESSES.get(job_id)
        if expected_proc is not None and cur is not expected_proc:
            return
        removed = PROCESSES.pop(job_id, None)
        if removed is not None:
            rid = id(removed)
            PROCESS_BIRTHS.pop(rid, None)
            PROCESS_REFS.pop(rid, None)
            hj = PROCESS_JOBS.pop(rid, None)
            if hj is not None:
                jobs_to_close.append(hj)
        if expected_proc is not None:
            eid = id(expected_proc)
            PROCESS_BIRTHS.pop(eid, None)
            PROCESS_REFS.pop(eid, None)
            hj2 = PROCESS_JOBS.pop(eid, None)
            if hj2 is not None:
                jobs_to_close.append(hj2)
    for hj in jobs_to_close:
        _win32_close_handle(hj)


def shutdown_active_processes() -> list[str]:
    """Terminate active tracked job subprocess trees; keep any survivors tracked."""
    with PROCESS_LOCK:
        items = list(PROCESSES.items())
    failed: list[str] = []
    for job_id, proc in items:
        if _terminate_process_tree(proc):
            _untrack_process(job_id, proc)
        else:
            failed.append(job_id)
    return failed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize()
    try:
        yield
    finally:
        shutdown_active_processes()


app = FastAPI(title="VEBAY Studio API", version="8.3.0", docs_url="/api/docs",
              redoc_url=None, lifespan=lifespan)

_SAFE_HEALTH_PATHS = frozenset({"/api/health", "/api/v1/system/health"})


def _studio_token() -> str:
    return os.environ.get("VEBAY_STUDIO_TOKEN", "").strip()


def _session_cookie_value(token: str) -> str:
    return hmac.new(token.encode("utf-8"), b"vebay-studio-session-v1", hashlib.sha256).hexdigest()


def _extract_valid_auth(headers: Any, cookies: Any) -> tuple[bool, bool]:
    token = _studio_token()
    if not token:
        return True, False
    auth_header = str(headers.get("authorization") or "").strip()
    expected_bytes = token.encode("utf-8")
    if auth_header.lower().startswith("bearer "):
        candidate = auth_header[7:].strip().encode("utf-8")
        if hmac.compare_digest(candidate, expected_bytes):
            return True, True
    elif auth_header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(auth_header[6:].strip(), validate=True).decode("utf-8")
        except Exception:
            decoded = ""
        if ":" in decoded:
            _, _, secret = decoded.partition(":")
            if hmac.compare_digest(secret.encode("utf-8"), expected_bytes):
                return True, True
    session_cookie = str((cookies or {}).get("vebay_studio_session") or "")
    if session_cookie and hmac.compare_digest(session_cookie, _session_cookie_value(token)):
        return True, False
    return False, False


def _trusted_proxy_hosts() -> set[str]:
    raw = os.environ.get("VEBAY_TRUSTED_PROXIES", "127.0.0.1,::1,localhost")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _is_trusted_proxy_client(request: Request) -> bool:
    trusted = _trusted_proxy_hosts()
    if not trusted:
        return False
    if "*" in trusted:
        return True
    client_host = (getattr(request.client, "host", "") or "").strip().lower()
    return bool(client_host and client_host in trusted)


def _apply_security_headers(response: Any) -> Any:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.middleware("http")
async def studio_auth_middleware(request: Request, call_next):
    if request.url.path in _SAFE_HEALTH_PATHS or request.method == "OPTIONS":
        return _apply_security_headers(await call_next(request))
    token = _studio_token()
    if not token:
        return _apply_security_headers(await call_next(request))
    authorized, should_set_cookie = _extract_valid_auth(request.headers, request.cookies)
    if not authorized:
        return _apply_security_headers(JSONResponse(
            {"detail": "Authentication required"},
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="VEBAY Studio", charset="UTF-8"'},
        ))
    response = await call_next(request)
    if should_set_cookie:
        is_https = request.url.scheme == "https" or (
            _is_trusted_proxy_client(request)
            and request.headers.get("x-forwarded-proto", "").strip().lower() == "https"
        )
        response.set_cookie(
            "vebay_studio_session",
            _session_cookie_value(token),
            httponly=True,
            samesite="lax",
            secure=is_https,
            path="/",
        )
    return _apply_security_headers(response)


_cors_origins = [origin.strip() for origin in os.environ.get("VEBAY_CORS_ORIGINS", "").split(",") if origin.strip()]
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=30000")
    connection.execute("PRAGMA synchronous=NORMAL")
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def _is_trusted_birth(birth: str | None) -> bool:
    return bool(birth and birth not in {"0", "nt-live", "posix-live"})


def _is_child_pid_alive_for_row(row: sqlite3.Row) -> bool:
    keys = row.keys() if hasattr(row, "keys") else ()
    cpid = row["child_pid"] if "child_pid" in keys else row.get("child_pid") if isinstance(row, dict) else None
    cbirth = row["child_birth"] if "child_birth" in keys else row.get("child_birth") if isinstance(row, dict) else None
    if cpid:
        target = int(cpid)
        if _is_trusted_birth(cbirth):
            return _process_birth_token(target) == cbirth
        return _is_process_alive(target)
    return _is_process_alive(row["owner_pid"])


def _is_job_row_alive(row: sqlite3.Row) -> bool:
    """Return True if an active DB job row belongs to a verified live process."""
    owner_inst = row["owner_instance"]
    if owner_inst is None:
        return _is_process_alive(row["owner_pid"])
    if owner_inst == BACKEND_INSTANCE_ID:
        return _is_child_pid_alive_for_row(row)
    _, sep, meta = str(owner_inst).partition("@")
    srv_pid_str, colon, recorded_birth = meta.partition(":") if sep else ("", "", "")
    srv_pid = int(srv_pid_str) if srv_pid_str.isdigit() else None
    if srv_pid == os.getpid() or row["owner_pid"] == os.getpid() or row["child_pid"] == os.getpid():
        return False
    if colon and srv_pid and _is_trusted_birth(recorded_birth):
        return _process_birth_token(srv_pid) == recorded_birth and _is_child_pid_alive_for_row(row)
    return False


def _win32_collect_tree_pids(root_pid: int, root_birth: str | None) -> list[tuple[int, str]]:
    """Snapshot Win32 descendants of root_pid in bottom-up kill order with birth tokens."""
    if os.name != "nt":
        return []
    if _is_trusted_birth(root_birth):
        pre_birth = _win32_process_birth_token(root_pid)
        if pre_birth is not None and pre_birth != root_birth:
            return []
    import ctypes
    import ctypes.wintypes as wintypes

    class _ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    invalid_handle = ctypes.c_void_p(-1).value
    snap = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snap or snap == invalid_handle:
        return []
    children_by_parent: dict[int, list[int]] = {}
    try:
        entry = _ProcessEntry32W()
        entry.dwSize = ctypes.sizeof(_ProcessEntry32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            children_by_parent.setdefault(int(entry.th32ParentProcessID), []).append(int(entry.th32ProcessID))
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)

    if _is_trusted_birth(root_birth):
        post_birth = _win32_process_birth_token(root_pid)
        if post_birth is not None and post_birth != root_birth:
            return []

    descendants: list[int] = []
    seen = {int(root_pid), os.getpid()}
    queue = [int(root_pid)]
    while queue:
        current = queue.pop(0)
        for child_pid in children_by_parent.get(current, ()):
            if child_pid > 0 and child_pid not in seen:
                seen.add(child_pid)
                descendants.append(child_pid)
                queue.append(child_pid)

    root_birth_int = int(root_birth) if (root_birth and root_birth.isdigit()) else None
    result: list[tuple[int, str]] = []
    for child_pid in reversed(descendants):
        child_birth = _win32_process_birth_token(child_pid)
        if not child_birth:
            continue
        if root_birth_int is not None and child_birth.isdigit() and int(child_birth) < root_birth_int:
            continue
        result.append((child_pid, child_birth))
    return result


def _win32_open_verified_handle(
    pid: int,
    expected_birth: str | None = None,
    *,
    min_birth_int: int | None = None,
) -> tuple[Any, str | None]:
    """Open a Windows process handle only after verifying creation birth token on the handle itself."""
    if os.name != "nt" or not pid or int(pid) <= 0 or int(pid) == os.getpid():
        return None, None
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x0001 | 0x1000 | 0x00100000, False, int(pid))
    if not handle:
        return None, None
    actual_birth = _win32_handle_birth_token(handle)
    valid = bool(actual_birth and actual_birth not in {"0", "nt-live"})
    if valid and expected_birth and actual_birth != expected_birth:
        valid = False
    if valid and min_birth_int is not None and (not actual_birth or not actual_birth.isdigit() or int(actual_birth) < min_birth_int):
        valid = False
    if not valid:
        kernel32.CloseHandle(handle)
        return None, None
    return handle, actual_birth


def _win32_terminate_verified_handle(handle: Any, expected_birth: str) -> bool:
    """Terminate an already-opened, birth-verified Windows process handle and wait briefly for exit."""
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel32.TerminateProcess.restype = ctypes.c_int
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    if _win32_handle_birth_token(handle) != expected_birth:
        return True
    kernel32.TerminateProcess(int(handle), 1)
    kernel32.WaitForSingleObject(int(handle), 1500)
    return _win32_handle_birth_token(handle) is None


def _win32_terminate_tree(root_pid: int, expected_birth: str | None = None, *, require_birth: bool = False) -> bool:
    """Terminate root_pid and descendants on Windows via birth-verified OS handles, verifying all targets exited."""
    trusted_expected = expected_birth if _is_trusted_birth(expected_birth) else None
    if require_birth and not trusted_expected:
        return False
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    root_handle, root_birth = _win32_open_verified_handle(root_pid, trusted_expected)
    if not root_handle or not root_birth:
        return _win32_process_birth_token(root_pid) is None
    min_birth = int(root_birth) if root_birth.isdigit() else None
    seen_children: dict[int, str] = {}
    try:
        for sweep in range(3):
            descendants = _win32_collect_tree_pids(root_pid, root_birth)
            killed_any = False
            for child_pid, child_birth in descendants:
                seen_children[child_pid] = child_birth
                ch, actual_cb = _win32_open_verified_handle(child_pid, child_birth, min_birth_int=min_birth)
                if ch and actual_cb:
                    try:
                        _win32_terminate_verified_handle(ch, actual_cb)
                        killed_any = True
                    finally:
                        kernel32.CloseHandle(ch)
            if sweep == 0 or _win32_handle_birth_token(root_handle) == root_birth:
                _win32_terminate_verified_handle(root_handle, root_birth)
            if sweep > 0 and not killed_any and _win32_handle_birth_token(root_handle) != root_birth:
                break
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            root_alive = _win32_handle_birth_token(root_handle) == root_birth
            kid_alive = any(_win32_process_birth_token(pid) == birth for pid, birth in seen_children.items())
            if not root_alive and not kid_alive:
                break
            time.sleep(0.05)
        root_dead = _win32_handle_birth_token(root_handle) != root_birth
        kid_alive = any(_win32_process_birth_token(pid) == birth for pid, birth in seen_children.items())
        return bool(root_dead and not kid_alive)
    finally:
        kernel32.CloseHandle(root_handle)


def _terminate_pid_tree_if_matching(pid: int | None, expected_birth: str | None) -> bool:
    """Terminate an orphaned child process tree only when its birth token still matches and exit is verified."""
    if not pid or int(pid) <= 0 or int(pid) == os.getpid():
        return False
    if not expected_birth or expected_birth in {"0", "nt-live", "posix-live"}:
        return False
    target_pid = int(pid)
    if _process_birth_token(target_pid) != expected_birth:
        return False
    if os.name == "nt":
        return _win32_terminate_tree(target_pid, expected_birth, require_birth=True)
    sigterm = signal.SIGTERM
    sigkill = getattr(signal, "SIGKILL", sigterm)
    try:
        os.killpg(target_pid, sigterm)
    except OSError:
        try:
            os.kill(target_pid, sigterm)
        except OSError:
            return False
    deadline = time.monotonic() + 0.5
    while time.monotonic() < deadline:
        if _process_birth_token(target_pid) != expected_birth:
            return True
        time.sleep(0.05)
    if _process_birth_token(target_pid) == expected_birth:
        try:
            os.killpg(target_pid, sigkill)
        except OSError:
            try:
                os.kill(target_pid, sigkill)
            except OSError:
                pass
        kill_deadline = time.monotonic() + 1.0
        while time.monotonic() < kill_deadline and _process_birth_token(target_pid) == expected_birth:
            time.sleep(0.05)
    return _process_birth_token(target_pid) != expected_birth


def _cleanup_runtime_child(cpid: int | None, cbirth: str | None) -> bool:
    """Verify and terminate a recorded child PID; fail closed if live without a trusted birth token."""
    if not cpid or int(cpid) <= 0 or int(cpid) == os.getpid():
        return True
    target_pid = int(cpid)
    live_birth = _process_birth_token(target_pid)
    if live_birth is None:
        return True
    if not cbirth or cbirth in {"0", "nt-live", "posix-live"}:
        return False
    if live_birth != cbirth:
        return True
    return _terminate_pid_tree_if_matching(target_pid, cbirth)


def initialize() -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    EPISODES.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    initialize_warehouse()
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS projects(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
          aspect TEXT NOT NULL, quality TEXT NOT NULL, render_engine TEXT NOT NULL,
          voice_language TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, project_id TEXT NOT NULL, kind TEXT NOT NULL,
          status TEXT NOT NULL, stage TEXT NOT NULL, message TEXT NOT NULL,
          progress_current INTEGER, progress_total INTEGER, output_path TEXT,
          log_path TEXT NOT NULL, returncode INTEGER, cancel_requested INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL, owner_pid INTEGER,
          FOREIGN KEY(project_id) REFERENCES projects(id)
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS job_runtime(
          job_id TEXT PRIMARY KEY, owner_instance TEXT NOT NULL, child_pid INTEGER, child_birth TEXT
        );
        CREATE TABLE IF NOT EXISTS job_options(
          job_id TEXT PRIMARY KEY, preset TEXT, profile TEXT, enable_3d INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_projects_archived_updated ON projects(archived, updated_at DESC);
        CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_jobs_project_created ON jobs(project_id, created_at DESC);
        """)
        cols = {row["name"] for row in connection.execute("PRAGMA table_info(jobs)").fetchall()}
        if "owner_pid" not in cols:
            connection.execute("ALTER TABLE jobs ADD COLUMN owner_pid INTEGER")
        rt_cols = {row["name"] for row in connection.execute("PRAGMA table_info(job_runtime)").fetchall()}
        if "child_birth" not in rt_cols:
            connection.execute("ALTER TABLE job_runtime ADD COLUMN child_birth TEXT")
        opt_cols = {row["name"] for row in connection.execute("PRAGMA table_info(job_options)").fetchall()}
        if "enable_3d" not in opt_cols:
            connection.execute("ALTER TABLE job_options ADD COLUMN enable_3d INTEGER DEFAULT 0")
        active_rows = connection.execute(
            "SELECT j.id, j.status, j.stage, j.owner_pid, r.owner_instance, r.child_pid, r.child_birth "
            "FROM jobs j LEFT JOIN job_runtime r ON r.job_id = j.id "
            "WHERE j.status IN ('PENDING','RUNNING') OR r.job_id IS NOT NULL"
        ).fetchall()
        stale_rows = [row for row in active_rows if not _is_job_row_alive(row)]
        cleaned_ids: list[str] = []
        interrupted_ids: list[str] = []
        failed_kill_ids: list[str] = []
        for row in stale_rows:
            if not _cleanup_runtime_child(row["child_pid"], row["child_birth"]):
                failed_kill_ids.append(row["id"])
                continue
            cleaned_ids.append(row["id"])
            if row["status"] in {"PENDING", "RUNNING"} or row["stage"] == "ORPHAN_CLEANUP_FAILED":
                interrupted_ids.append(row["id"])
        if interrupted_ids:
            stamp_now = now()
            connection.executemany(
                "UPDATE jobs SET status='FAILED',stage='INTERRUPTED',message='Backend khởi động lại khi đang render; nhấn ''Chạy tiếp từ cache'' để nối tiếp từ các frame đã lưu',updated_at=? WHERE id=?",
                [(stamp_now, jid) for jid in interrupted_ids],
            )
        if cleaned_ids:
            connection.executemany(
                "DELETE FROM job_runtime WHERE job_id=?",
                [(jid,) for jid in cleaned_ids],
            )
        if failed_kill_ids:
            stamp_now = now()
            connection.executemany(
                "UPDATE jobs SET status='FAILED',stage='ORPHAN_CLEANUP_FAILED',message='Orphan subprocess still alive after backend restart; retaining runtime metadata',updated_at=? WHERE id=?",
                [(stamp_now, jid) for jid in failed_kill_ids],
            )
        for pattern in ("EP_*", "VEBAY_BENCH_*"):
            for folder in sorted(EPISODES.glob(pattern)):
                if not folder.is_dir() or _is_link_or_junction(folder) or not PROJECT_ID.fullmatch(folder.name):
                    continue
                stamp = now()
                connection.execute(
                    "INSERT OR IGNORE INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (folder.name, folder.name.replace("_", " "), "IMPORTED", "9:16", "Fast Preview", "Cinematic Earth + NASA", "Vietnamese", 0, stamp, stamp),
                )
        connection.execute("UPDATE projects SET render_engine='Cinematic Earth + NASA' WHERE render_engine!='Cinematic Earth + NASA'")


def _is_link_or_junction(path_or_entry: Any) -> bool:
    try:
        if path_or_entry.is_symlink():
            return True
        is_junction = getattr(path_or_entry, "is_junction", None)
        return bool(callable(is_junction) and is_junction())
    except OSError:
        return True


def _iter_regular_files(base: Path, max_depth: int = 8) -> list[os.DirEntry[str]]:
    """Walk base via os.scandir without traversing symlinks/junctions or uncapped recursion."""
    if not base.is_dir() or _is_link_or_junction(base):
        return []
    entries_out: list[os.DirEntry[str]] = []

    def _scan(directory: Path, depth: int) -> None:
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        if _is_link_or_junction(entry):
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if depth < max_depth:
                                _scan(Path(entry.path), depth + 1)
                            continue
                        if entry.is_file(follow_symlinks=False):
                            entries_out.append(entry)
                    except OSError:
                        continue
        except OSError:
            return

    _scan(base, 0)
    return entries_out


def project_folder(project_id: str) -> Path:
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(400, "Project ID không hợp lệ")
    target = (EPISODES / project_id).resolve()
    if not target.is_relative_to(EPISODES.resolve()):
        raise HTTPException(400, "Project path không an toàn")
    return target


def count_assets(folder: Path) -> int:
    return sum(len(_iter_regular_files(folder / name)) for name in ("characters", "assets"))


def _safe_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


def _iter_rendered_mp4s(folder: Path, *, suffix_filter: str | None = None) -> list[Path]:
    """Collect finalized MP4 outputs in renders/ while skipping frame directories and temp files."""
    renders_dir = folder / "renders"
    if not renders_dir.is_dir() or _is_link_or_junction(renders_dir):
        return []
    candidates: list[Path] = []
    wanted_suffix = suffix_filter.lower() if suffix_filter else None

    def _scan(directory: Path, depth: int) -> None:
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if _is_link_or_junction(entry):
                        continue
                    entry_path = Path(entry.path)
                    if entry.is_dir(follow_symlinks=False):
                        if depth == 0 and "frames" not in entry.name.lower():
                            _scan(entry_path, 1)
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    lower = entry.name.lower()
                    if not lower.endswith(".mp4") or lower.endswith(".tmp.mp4"):
                        continue
                    if wanted_suffix and not lower.endswith(wanted_suffix):
                        continue
                    candidates.append(entry_path)
        except OSError:
            return

    _scan(renders_dir, 0)
    return sorted(candidates, key=_safe_mtime, reverse=True)


def _read_text_tail(path: Path, max_chars: int) -> str:
    """Read trailing max_chars UTF-8 characters via bounded tail seek."""
    if max_chars <= 0 or not path.is_file():
        return ""
    read_bytes = max_chars * 4 + 4
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            offset = max(0, size - read_bytes)
            handle.seek(offset, os.SEEK_SET)
            raw = handle.read()
    except OSError:
        return ""
    if offset > 0:
        skip = 0
        while skip < len(raw) and (raw[skip] & 0xC0) == 0x80:
            skip += 1
        raw = raw[skip:]
    return raw.decode("utf-8", errors="replace")[-max_chars:]


def latest_output(project_id: str) -> str | None:
    folder = project_folder(project_id)
    folder_resolved = folder.resolve()
    for video in _iter_rendered_mp4s(folder):
        try:
            if _is_link_or_junction(video) or not video.resolve().is_relative_to(folder_resolved):
                continue
            stat = video.stat()
        except OSError:
            continue
        # A rerender replaces the same episode filename.  Give each completed
        # revision a distinct URL so Chrome cannot reuse a partial/old media
        # response from the previous job.
        return (f"/api/v1/projects/{project_id}/media/"
                f"{video.relative_to(folder).as_posix()}?v={stat.st_mtime_ns}-{stat.st_size}")
    return None


def _serialize_project_row(row: sqlite3.Row) -> dict[str, Any]:
    folder = project_folder(row["id"])
    result = dict(row)
    result["archived"] = bool(result["archived"])
    result["has_script"] = (folder / "script.md").is_file()
    result["assets"] = count_assets(folder)
    result["latest_output"] = latest_output(row["id"])
    return result


def fetch_project(project_id: str) -> dict[str, Any]:
    with db() as connection:
        row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy project")
    return _serialize_project_row(row)


def _resolve_browser_executable() -> Path | None:
    """Locate Chrome, Chromium, or Edge across Windows, Linux, and macOS."""
    for env_key in ("CHROME_EXECUTABLE", "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH", "PUPPETEER_EXECUTABLE_PATH"):
        raw = os.environ.get(env_key, "").strip()
        if raw and Path(raw).is_file():
            return Path(raw)
    for cmd in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"):
        found = shutil.which(cmd)
        if found:
            return Path(found)
    win_candidates = [
        Path(base) / rel
        for env_key, rel in (
            ("PROGRAMFILES", "Google/Chrome/Application/chrome.exe"),
            ("ProgramW6432", "Google/Chrome/Application/chrome.exe"),
            ("PROGRAMFILES", "Microsoft/Edge/Application/msedge.exe"),
            ("PROGRAMFILES(X86)", "Google/Chrome/Application/chrome.exe"),
            ("PROGRAMFILES(X86)", "Microsoft/Edge/Application/msedge.exe"),
            ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
            ("LOCALAPPDATA", "Microsoft/Edge/Application/msedge.exe"),
        )
        if (base := os.environ.get(env_key, "").strip())
    ]
    browser_candidates = [
        *win_candidates,
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/google-chrome-stable"),
        Path("/usr/bin/chromium"),
        Path("/usr/bin/chromium-browser"),
        Path("/snap/bin/chromium"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
    ]
    return next((path for path in browser_candidates if path.is_file()), None)


def dependency_status() -> dict[str, Any]:
    motion_canvas = (ROOT / "node_modules" / "@motion-canvas").is_dir()
    playwright_core = (ROOT / "node_modules" / "playwright-core").is_dir()
    browser = _resolve_browser_executable()
    tts = vieneu_status()
    return {
        "backend": {"ready": True, "detail": f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"},
        "map_renderer": {
            "ready": bool(
                (ROOT / "node_modules" / "cesium" / "Build" / "Cesium" / "Cesium.js").is_file()
                and playwright_core and browser
            ),
            "detail": (
                "Cinematic Earth · CesiumJS + NASA GIBS/Blue Marble + Motion Graphics"
                if (ROOT / "node_modules" / "cesium" / "Build" / "Cesium" / "Cesium.js").is_file()
                and playwright_core and browser
                else "Thiếu CesiumJS, playwright-core hoặc Chrome/Edge local"
            ),
        },
        "satellite_provider": {
            "ready": True,
            "detail": "NASA-only · GIBS WMTS + verified episode-local Blue Marble",
        },
        "ffmpeg": {"ready": bool(shutil.which("ffmpeg")), "detail": shutil.which("ffmpeg") or "Không tìm thấy"},
        "ffprobe": {"ready": bool(shutil.which("ffprobe")), "detail": shutil.which("ffprobe") or "Không tìm thấy"},
        "motion_canvas": {"ready": motion_canvas, "detail": "node_modules/@motion-canvas" if motion_canvas else "Chưa cài dependency"},
        "playwright_research": {"ready": bool(playwright_core and browser),
                                "detail": f"playwright-core · {browser.name}" if playwright_core and browser else "Cần playwright-core và Chrome/Edge local"},
        "tts": {"ready": bool(tts["ready"]), "detail": tts["detail"]},
    }


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    aspect: Literal["9:16", "16:9"] = "9:16"
    quality: str = "Fast Preview"
    render_engine: str = "Cinematic Earth + NASA"
    voice_language: str = "Vietnamese"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    aspect: Literal["9:16", "16:9"] | None = None
    quality: str | None = None
    render_engine: str | None = None
    voice_language: str | None = None
    archived: bool | None = None


class ScriptUpdate(BaseModel):
    markdown: str = Field(min_length=1, max_length=2_000_000)
    expected_revision: str | None = None
    apply_autofix: bool = False


class ScriptValidateRequest(BaseModel):
    markdown: str = Field(default="", max_length=2_000_000)
    apply_autofix: bool = False


class JobCreate(BaseModel):
    project_id: str
    kind: Literal["ANALYZE", "AI_DIRECT", "AI_PRODUCTION", "AI_PRODUCTION_PREVIEW",
                  "PREVIEW_540P", "VOICE_GENERATE", "ART_CHECK", "RIG_CHECK",
                  "MOTION_CHECK", "SHOT_PREVIEW", "DRAFT", "PRODUCTION",
                  "BENCHMARK_PRESET", "VEBAY18_RUN"] = "ANALYZE"
    preset: Literal["vebay_master", "vebay_v23_3d", "vebay_signature", "editor_nhieuchuyen", "geoglobe", "varykhampha", "mapmath"] | None = None
    profile: Literal["A", "B", "C", "D"] | None = None
    enable_3d: bool = False


class VoiceConfigUpdate(BaseModel):
    provider: Literal["vieneu"] = "vieneu"
    mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE
    voice_id: str = Field(default=VIENEU_DEFAULT_VOICE, min_length=1, max_length=100)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class VoicePreview(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE
    voice_id: str = Field(default=VIENEU_DEFAULT_VOICE, min_length=1, max_length=100)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class GeminiKeyUpdate(BaseModel):
    api_key: str | None = Field(default=None, min_length=20, max_length=500)
    api_keys: list[str] = Field(default_factory=list, max_length=10)


class WarehouseStage(BaseModel):
    asset_id: str = Field(min_length=3, max_length=100)
    target_name: str = Field(default="", max_length=150)


@app.get("/api/health")
@app.get("/api/v1/system/health")
def health():
    return {"ok": True, "service": "vebay-studio", "version": app.version}


@app.get("/api/v1/system/status")
def system_status():
    usage = shutil.disk_usage(ROOT)
    with db() as connection:
        projects = connection.execute("SELECT count(*) FROM projects WHERE archived=0").fetchone()[0]
        running = connection.execute("SELECT count(*) FROM jobs WHERE status IN ('PENDING','RUNNING')").fetchone()[0]
        failed = connection.execute("SELECT count(*) FROM jobs WHERE status='FAILED'").fetchone()[0]
        completed = connection.execute("SELECT count(*) FROM jobs WHERE status='SUCCESS'").fetchone()[0]
    return {"dependencies": dependency_status(), "metrics": {"projects": projects, "running_jobs": running, "failed_jobs": failed, "completed_jobs": completed, "storage_used": usage.total - usage.free, "storage_total": usage.total}}


@app.get("/api/v1/system/openrouter-key")
@app.get("/api/v1/system/gemini-key")
def openrouter_key_status():
    keys = openrouter_key_ring()
    return {"configured": bool(keys), "key_count": len(keys),
            "storage": "process_session_only"}


_OPENROUTER_AUTH_KEYS = frozenset({
    "label", "limit", "limit_remaining", "usage", "is_free_tier", "rate_limit", "is_provisioning_key",
})


def _is_valid_openrouter_probe(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if "data" in data:
        info = data["data"]
        return isinstance(info, dict) and bool(info) and bool(set(info.keys()) & _OPENROUTER_AUTH_KEYS)
    if "models" in data:
        models = data["models"]
        if not isinstance(models, list) or not models:
            return False
        return all(
            isinstance(item, dict)
            and any(isinstance(item.get(field), str) and bool(item[field].strip()) for field in ("name", "id"))
            for item in models
        )
    return False


@app.put("/api/v1/system/openrouter-key")
@app.put("/api/v1/system/gemini-key")
def update_openrouter_key(payload: GeminiKeyUpdate):
    candidates = ([payload.api_key] if payload.api_key else []) + list(payload.api_keys)
    keys = list(dict.fromkeys(str(item).strip() for item in candidates if str(item).strip()))
    if not keys:
        raise HTTPException(422, "Provide at least one OpenRouter API key")
    if any(len(key) < 20 or len(key) > 500 for key in keys):
        raise HTTPException(422, "Every OpenRouter API key must contain 20-500 characters")
    with OPENROUTER_KEY_LOCK:
        failures: list[str] = []
        for index, key in enumerate(keys, start=1):
            request = urllib.request.Request(
                "https://openrouter.ai/api/v1/auth/key",
                headers={"Authorization": f"Bearer {key}"},
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    raw_body = response.read()
                data = json.loads(raw_body.decode("utf-8"))
                if not _is_valid_openrouter_probe(data):
                    failures.append(f"key_{index}=invalid_provider_response")
                    continue
            except (UnicodeDecodeError, json.JSONDecodeError):
                failures.append(f"key_{index}=invalid_provider_json")
                continue
            except urllib.error.HTTPError as exc:
                try:
                    failures.append(f"key_{index}=HTTP_{exc.code}")
                finally:
                    exc.close()
                continue
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError):
                failures.append(f"key_{index}=network_error")
                continue
        if failures:
            raise HTTPException(400, "OpenRouter key validation failed: " + ", ".join(failures))
        set_runtime_openrouter_keys(keys)
    return {"configured": True, "validated": True, "key_count": len(keys),
            "storage": "process_session_only"}


@app.get("/api/v1/audio/providers")
def audio_providers():
    status = vieneu_status()
    return {"items": [{**status, "modes": list(VIENEU_MODES)}]}


@app.get("/api/v1/audio/voices")
def audio_voices(mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE):
    try:
        return {"provider": "vieneu", "mode": mode, "items": vieneu_voices(mode)}
    except VieNeuError as exc:
        raise HTTPException(424, str(exc)) from exc


@app.get("/api/v1/audio/sfx-library")
def audio_sfx_library():
    manifest = ensure_sfx_library(ROOT)
    items = []
    for entry in manifest.get("items") or []:
        if not isinstance(entry, dict):
            continue
        cue_id = str(entry.get("id") or "").strip()
        if not cue_id or cue_id not in SFX_GENERATORS:
            continue
        items.append({
            "id": cue_id,
            "role": str(entry.get("role") or SFX_GENERATORS[cue_id][1]),
            "sample_rate": int(entry.get("sample_rate") or 48000),
            "duration_seconds": float(entry.get("duration_seconds") or 0.0),
            "url": f"/api/v1/audio/sfx-library/{cue_id}/audio",
        })
    return {"version": int(manifest.get("version") or 0), "items": items}


@app.get("/api/v1/audio/sfx-library/{cue_id}/audio")
def audio_sfx_library_file(cue_id: str):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", cue_id) or cue_id not in SFX_GENERATORS:
        raise HTTPException(404, "Không tìm thấy SFX cue")
    ensure_sfx_library(ROOT)
    sfx_dir = ROOT / "assets" / "sfx"
    if _is_link_or_junction(ROOT / "assets") or _is_link_or_junction(sfx_dir):
        raise HTTPException(403, "Thư mục SFX không hợp lệ")
    wav_path = sfx_dir / f"{cue_id}.wav"
    if _is_link_or_junction(wav_path):
        raise HTTPException(403, "File SFX không hợp lệ")
    try:
        resolved_dir = sfx_dir.resolve()
        resolved_wav = wav_path.resolve()
    except OSError as exc:
        raise HTTPException(404, "Không đọc được SFX cue") from exc
    if not resolved_wav.is_relative_to(resolved_dir) or not resolved_wav.is_file():
        raise HTTPException(404, "Thiếu file WAV của SFX cue")
    return FileResponse(resolved_wav, media_type="audio/wav", filename=f"{cue_id}.wav")


@app.get("/api/v1/presets")
def studio_presets():
    order = {"vebay_master": 0, "geoglobe": 1, "varykhampha": 2, "mapmath": 3}
    raw_items = sorted((load_preset(name) for name in list_presets()), key=lambda item: (order.get(str(item.get("name")), 99), str(item.get("name"))))
    items = [
        {
            **item,
            "is_primary": str(item.get("name")) == "vebay_master",
            "legacy_reference": str(item.get("name")) != "vebay_master",
        }
        for item in raw_items
    ]
    art_direction_presets: list[dict[str, Any]] = []
    for ad_name in ("vebay_signature", "vebay_v23_3d", "editor_nhieuchuyen"):
        if (ROOT / "presets" / "art_direction" / f"{ad_name}.json").is_file():
            ad_cfg = load_preset(ad_name)
            art_direction_presets.append({**ad_cfg, "is_primary": True, "legacy_reference": False})
    rubric_path = ROOT / "benchmark_rubric.json"
    rubric = json.loads(rubric_path.read_text(encoding="utf-8")) if rubric_path.is_file() else {}
    return {
        "items": items,
        "art_direction_presets": art_direction_presets,
        "active_master": "vebay_master",
        "rubric": rubric,
    }


def _media_url(project_id: str, folder: Path, path: Path) -> str | None:
    if "\x00" in str(path) or _is_link_or_junction(path.parent) or _is_link_or_junction(path):
        return None
    try:
        folder_resolved = folder.resolve()
        resolved = path.resolve()
        if not resolved.is_relative_to(folder_resolved) or not resolved.is_file():
            return None
        st = resolved.stat()
    except (OSError, ValueError):
        return None
    return f"/api/v1/projects/{project_id}/media/{resolved.relative_to(folder_resolved).as_posix()}?v={st.st_mtime_ns}-{st.st_size}"


class HumanReviewUpdate(BaseModel):
    visual_status: Literal["PENDING", "APPROVED", "NEEDS_FIX"] = "PENDING"
    audio_status: Literal["AUDIO_LISTENING_PENDING", "APPROVED", "NEEDS_FIX"] = "AUDIO_LISTENING_PENDING"
    reviewer: str = Field(default="", max_length=120)
    notes: str = Field(default="", max_length=2000)


_HUMAN_VISUAL_STATES = {"PENDING", "APPROVED", "NEEDS_FIX"}
_HUMAN_AUDIO_STATES = {"AUDIO_LISTENING_PENDING", "APPROVED", "NEEDS_FIX"}


def _current_video_signature(folder: Path) -> str | None:
    """Signature of the newest finalized MP4; any re-render changes it and invalidates old sign-off."""
    for video in _iter_rendered_mp4s(folder):
        try:
            st = video.stat()
            rel = video.relative_to(folder).as_posix()
        except (OSError, ValueError):
            continue
        return f"{rel}:{st.st_mtime_ns}:{st.st_size}"
    return None


def _human_signoff_path(folder: Path) -> Path:
    return folder / "reports" / "human_review_signoff.json"


def _load_human_review(folder: Path) -> dict[str, Any]:
    current_sig = _current_video_signature(folder)
    result: dict[str, Any] = {
        "visual_status": "PENDING",
        "audio_status": "AUDIO_LISTENING_PENDING",
        "reviewer": "",
        "notes": "",
        "reviewed_at": None,
        "video_signature": current_sig,
        "has_video": current_sig is not None,
        "stale": False,
    }
    path = _human_signoff_path(folder)
    if _is_link_or_junction(folder / "reports") or _is_link_or_junction(path) or not path.is_file():
        return result
    try:
        if not path.resolve().is_relative_to(folder.resolve()):
            return result
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return result
    if not isinstance(data, dict):
        return result
    reviewer = data.get("reviewer")
    notes = data.get("notes")
    result["reviewer"] = reviewer if isinstance(reviewer, str) else ""
    result["notes"] = notes if isinstance(notes, str) else ""
    reviewed_at = data.get("reviewed_at")
    result["reviewed_at"] = reviewed_at if isinstance(reviewed_at, str) else None
    saved_sig = data.get("video_signature")
    saved_sig = saved_sig if isinstance(saved_sig, str) and saved_sig else None
    visual = data.get("visual_status") if data.get("visual_status") in _HUMAN_VISUAL_STATES else "PENDING"
    audio = data.get("audio_status") if data.get("audio_status") in _HUMAN_AUDIO_STATES else "AUDIO_LISTENING_PENDING"
    if saved_sig != current_sig:
        # The rendered MP4 changed since the review: old verdicts no longer apply.
        result["stale"] = bool(saved_sig is not None or visual != "PENDING" or audio != "AUDIO_LISTENING_PENDING")
        return result
    if current_sig is None and "APPROVED" in (visual, audio):
        return result
    result["visual_status"] = visual
    result["audio_status"] = audio
    return result


def _tier_status(block: Any) -> str | None:
    if isinstance(block, dict):
        for key in ("status", "artistic_status"):
            value = block.get(key)
            if isinstance(value, str) and value:
                return value.upper()
    return None


def _summarize_three_tier_qa(report: dict[str, Any], human_review: dict[str, Any], *, has_video: bool = True) -> dict[str, Any]:
    """Three independent tiers; never averaged, so one failing tier cannot be hidden by the others."""
    technical = _tier_status(report.get("technical_compliance"))
    editorial_block = report.get("editorial_semantic_quality")
    if not isinstance(editorial_block, dict):
        editorial_block = report.get("artistic_semantic_review")
    editorial = _tier_status(editorial_block)
    story_block = report.get("story_performance_quality")
    story_present = isinstance(story_block, dict)
    story = _tier_status(story_block) if story_present else None
    visual = human_review.get("visual_status", "PENDING")
    audio = human_review.get("audio_status", "AUDIO_LISTENING_PENDING")
    stale = bool(human_review.get("stale"))
    ready = (
        has_video
        and technical == "PASS"
        and editorial == "PASS"
        and (story == "PASS" if story_present else True)
        and visual == "APPROVED"
        and audio == "APPROVED"
        and not stale
    )
    return {
        "technical_status": technical,
        "editorial_status": editorial,
        "story_performance_present": story_present,
        "story_performance_status": story,
        "human_visual_status": visual,
        "human_audio_status": audio,
        "human_review_stale": stale,
        "publication_ready": ready,
        "tiers_averaged": False,
    }


@app.get("/api/v1/projects/{project_id}/human-review")
def get_human_review(project_id: str):
    fetch_project(project_id)
    return _load_human_review(project_folder(project_id))


@app.put("/api/v1/projects/{project_id}/human-review")
def put_human_review(project_id: str, payload: HumanReviewUpdate):
    fetch_project(project_id)
    folder = project_folder(project_id)
    with _project_lock(project_id):
        signature = _current_video_signature(folder)
        if signature is None and "APPROVED" in (payload.visual_status, payload.audio_status):
            raise HTTPException(409, "Chưa có video MP4 thực tế để duyệt human sign-off")
        reports = folder / "reports"
        signoff = _human_signoff_path(folder)
        if _is_link_or_junction(reports) or _is_link_or_junction(signoff):
            raise HTTPException(400, "Thư mục reports không an toàn")
        reports.mkdir(parents=True, exist_ok=True)
        record = {
            "schema": "vebay.human-review.v1",
            "video_signature": signature,
            "visual_status": payload.visual_status,
            "audio_status": payload.audio_status,
            "reviewer": payload.reviewer.strip(),
            "notes": payload.notes.strip(),
            "reviewed_at": now(),
        }
        _atomic_write_bytes(signoff, json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8"))
    return _load_human_review(folder)


@app.get("/api/v1/projects/{project_id}/benchmarks")
def project_benchmarks(project_id: str):
    fetch_project(project_id)
    folder = project_folder(project_id).resolve()
    bench_root = folder / "reports" / "benchmarks"
    human_review = _load_human_review(folder)
    items: list[dict[str, Any]] = []
    if bench_root.is_dir() and not _is_link_or_junction(folder / "reports") and not _is_link_or_junction(bench_root):
        order = {"vebay_master": 0, "baseline": 1, "geoglobe": 2, "varykhampha": 3, "mapmath": 4}
        dirs = sorted(
            (
                d
                for d in bench_root.iterdir()
                if d.is_dir() and not _is_link_or_junction(d) and d.resolve().is_relative_to(folder)
            ),
            key=lambda d: (order.get(d.name, 99), d.name),
        )
        for sub in dirs:
            report_path = sub / "benchmark_report.json"
            if _is_link_or_junction(report_path) or not report_path.is_file() or not report_path.resolve().is_relative_to(folder):
                continue
            try:
                report = json.loads(report_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(report, dict):
                continue
            video_rel = str(report.get("video") or "").replace("\\", "/")
            raw_path = Path(video_rel) if video_rel and "\x00" not in video_rel else Path()
            try:
                video_path = raw_path if (raw_path != Path() and raw_path.is_absolute()) else ((ROOT / raw_path) if raw_path != Path() else Path())
            except (OSError, ValueError):
                video_path = Path()
            if _is_link_or_junction(video_path) or not video_path.is_file() or not video_path.resolve().is_relative_to(folder):
                candidate = folder / "renders" / f"prototype_2shots_{sub.name}.mp4"
                if not _is_link_or_junction(folder / "renders") and not _is_link_or_junction(candidate) and candidate.is_file() and candidate.resolve().is_relative_to(folder):
                    video_path = candidate
                else:
                    video_path = Path()
            video_url = _media_url(project_id, folder, video_path) if video_path != Path() and video_path.is_file() else None
            items.append({
                "key": sub.name,
                "preset": str(report.get("preset") or sub.name),
                "report": report,
                "video_url": video_url,
                "contact_sheet_url": _media_url(project_id, folder, sub / "contact_sheet.png"),
                "plan_url": _media_url(project_id, folder, sub / "shot_edit_plan.json"),
                "report_url": _media_url(project_id, folder, report_path),
                "hook_strip_url": (
                    _media_url(project_id, folder, sub / "hook_contact_strip.png")
                    or _media_url(project_id, folder, folder / "reports" / "hook_contact_strip.png")
                ),
                "three_tier_qa": _summarize_three_tier_qa(report, human_review, has_video=bool(video_url)),
            })
    return {"project_id": project_id, "items": items}


def _sync_vebay18_projects() -> None:
    if not EPISODES.is_dir() or _is_link_or_junction(EPISODES):
        return
    episodes_resolved = EPISODES.resolve()
    with db() as connection:
        for folder in sorted(EPISODES.glob("VEBAY_BENCH_*")):
            if not folder.is_dir() or _is_link_or_junction(folder) or not PROJECT_ID.fullmatch(folder.name) or not folder.resolve().is_relative_to(episodes_resolved):
                continue
            stamp = now()
            connection.execute(
                "INSERT OR IGNORE INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                (folder.name, folder.name.replace("_", " "), "IMPORTED", "9:16", "Fast Preview", "Cinematic Earth + NASA", "Vietnamese", 0, stamp, stamp),
            )


def _safe_read_json(path: Path, artifact_errors: list[str], *, root: Path | None = None) -> dict[str, Any]:
    if _is_link_or_junction(path) or not path.is_file():
        return {}
    if root is not None:
        try:
            if not path.resolve().is_relative_to(root):
                return {}
        except OSError:
            return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        artifact_errors.append(f"{path.name}: {exc}")
        return {}


@app.get("/api/v1/benchmark18/summary")
def benchmark18_summary():
    _sync_vebay18_projects()
    items: list[dict[str, Any]] = []
    if not EPISODES.is_dir() or _is_link_or_junction(EPISODES):
        return {"items": items}
    episodes_resolved = EPISODES.resolve()
    for folder in sorted(EPISODES.glob("VEBAY_BENCH_*")):
        if not folder.is_dir() or _is_link_or_junction(folder) or not PROJECT_ID.fullmatch(folder.name) or not folder.resolve().is_relative_to(episodes_resolved):
            continue
        folder_resolved = folder.resolve()
        ep_id = folder.name
        artifact_errors: list[str] = []
        cfg = _safe_read_json(folder / "episode_config.json", artifact_errors, root=folder_resolved)
        tts = _safe_read_json(folder / "audio" / "tts_manifest.json", artifact_errors, root=folder_resolved)
        qa = _safe_read_json(folder / "reports" / "vebay18_qa_report.json", artifact_errors, root=folder_resolved)
        profile_reports: dict[str, Any] = {}
        for prof in ("A", "B", "C", "D"):
            pr_path = folder / "reports" / f"vebay18_qa_report_{prof}.json"
            if not _is_link_or_junction(pr_path) and pr_path.is_file():
                parsed = _safe_read_json(pr_path, artifact_errors, root=folder_resolved)
                if parsed:
                    profile_reports[prof] = parsed
            elif str(qa.get("profile") or "").upper() == prof:
                profile_reports[prof] = qa
        stems = _safe_read_json(folder / "reports" / "audio_stems_report.json", artifact_errors, root=folder_resolved)
        cam = _safe_read_json(folder / "reports" / "camera_continuity.json", artifact_errors, root=folder_resolved)

        sb_sheet = folder / "reports" / "storyboard_contact_sheet.png"
        qa_sheet_b = folder / "reports" / "qa_contact_sheet_B.png"
        qa_sheet_c = folder / "reports" / "qa_contact_sheet_C.png"
        qa_sheet_d = folder / "reports" / "qa_contact_sheet_D.png"
        renders_dir = folder / "renders"
        renders_safe = renders_dir.is_dir() and not _is_link_or_junction(renders_dir) and renders_dir.resolve().is_relative_to(folder_resolved)
        anim_mp4s = sorted(
            [
                p
                for p in (renders_dir.glob("*animatic*.mp4") if renders_safe else ())
                if not _is_link_or_junction(p) and p.is_file() and not p.name.lower().endswith(".tmp.mp4") and p.resolve().is_relative_to(folder_resolved)
            ],
            key=_safe_mtime,
            reverse=True,
        )
        prod_mp4s = sorted(
            [
                p
                for p in (renders_dir.glob("*production*.mp4") if renders_safe else ())
                if not _is_link_or_junction(p) and p.is_file() and not p.name.lower().endswith(".tmp.mp4") and p.resolve().is_relative_to(folder_resolved)
            ],
            key=_safe_mtime,
            reverse=True,
        )
        any_mp4 = latest_output(ep_id)
        shots = list(tts.get("shots") or [])
        voice_seconds = round(sum(float(s.get("duration_seconds") or 0.0) for s in shots), 2)

        items.append({
            "episode_id": ep_id,
            "title": ep_id.replace("VEBAY_BENCH_", "").replace("_", " "),
            "preset": str((cfg.get("editorial") or {}).get("preset") or ""),
            "holdout": bool(cfg.get("holdout", False)),
            "capability_tags": list(cfg.get("capability_tags") or []),
            "shot_count": len(shots),
            "voice_seconds": voice_seconds,
            "latest_qa": qa or None,
            "profile_reports": profile_reports,
            "camera_continuity": cam or None,
            "audio_stems": stems or None,
            "storyboard_url": _media_url(ep_id, folder_resolved, sb_sheet),
            "contact_sheet_b_url": _media_url(ep_id, folder_resolved, qa_sheet_b),
            "contact_sheet_c_url": _media_url(ep_id, folder_resolved, qa_sheet_c),
            "contact_sheet_d_url": _media_url(ep_id, folder_resolved, qa_sheet_d),
            "animatic_video_url": _media_url(ep_id, folder_resolved, anim_mp4s[0]) if anim_mp4s else None,
            "production_video_url": _media_url(ep_id, folder_resolved, prod_mp4s[0]) if prod_mp4s else None,
            "latest_video_url": any_mp4,
            "audio_listening_status": "AUDIO_LISTENING_PENDING",
            "artifact_errors": artifact_errors,
        })
    return {
        "items": items,
        "count": len(items),
        "audio_listening_status": "AUDIO_LISTENING_PENDING",
        "holdout_ids": ["VEBAY_BENCH_09_COMPARISON", "VEBAY_BENCH_10_DOCUMENTARY"],
    }


@app.get("/api/v1/warehouse/sources")
def get_warehouse_sources():
    return {"items": warehouse_sources()}


@app.get("/api/v1/warehouse/items")
def get_warehouse_items(search: str = "", media_type: Literal["meme", "sfx"] | None = None,
                        rights_status: str | None = None):
    return {"items": list_warehouse_items(search, media_type, rights_status)}


@app.post("/api/v1/warehouse/starter-pack", status_code=201)
def create_warehouse_starter_pack():
    items = generate_starter_pack()
    return {"items": items, "created_or_existing": len(items)}


async def _stream_bounded_upload(
    request: Request,
    destination: Path,
    max_bytes: int,
    limit_label: str,
) -> int:
    """Stream upload body directly to disk while enforcing size limits in O(1) RAM."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            declared = int(content_length)
        except ValueError as exc:
            raise HTTPException(400, "Content-Length không hợp lệ") from exc
        if declared < 0:
            raise HTTPException(400, "Content-Length không hợp lệ")
        if declared == 0 or declared > max_bytes:
            raise HTTPException(413, f"File rỗng hoặc vượt quá {limit_label}")
    total = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open("wb") as handle:
            async for chunk in request.stream():
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(413, f"File rỗng hoặc vượt quá {limit_label}")
                handle.write(chunk)
        if total == 0:
            raise HTTPException(413, f"File rỗng hoặc vượt quá {limit_label}")
        return total
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def _sanitize_upload_filename(filename: str) -> str:
    """Validate and extract a safe single-segment upload filename."""
    if not filename or "\x00" in filename or any(ord(ch) < 32 for ch in filename) or filename.endswith(("/", "\\")):
        raise HTTPException(400, "Tên file không an toàn")
    safe_name = Path(filename.replace("\\", "/")).name
    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(400, "Tên file không an toàn")
    return safe_name


@app.post("/api/v1/warehouse/assets", status_code=201)
async def upload_warehouse_asset(
    request: Request, filename: str = Query(...), title: str = Query(...),
    media_type: Literal["meme", "sfx"] = "sfx", category: str = "uncategorized",
    tags: str = "", rights_status: Literal["ORIGINAL", "USER_OWNED", "CLEARED", "CC0", "NEEDS_CLEARANCE"] = "NEEDS_CLEARANCE",
    source_url: str = "", license_name: str = "", creator: str = "",
):
    safe_name = _sanitize_upload_filename(filename)
    upload_dir = WAREHOUSE / ".uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    temporary = upload_dir / f"{uuid.uuid4().hex}_{safe_name}"
    await _stream_bounded_upload(request, temporary, MAX_WAREHOUSE_UPLOAD, "50 MB")
    try:
        item = await asyncio.to_thread(
            import_warehouse_asset,
            temporary, title=title, media_type=media_type, category=category,
            tags=tags.split(","), rights_status=rights_status, source_url=source_url,
            license_name=license_name, creator=creator,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        temporary.unlink(missing_ok=True)
    return item


@app.get("/api/v1/warehouse/media/{asset_id}")
def get_warehouse_media(asset_id: str):
    try:
        item = get_warehouse_item(asset_id)
        return FileResponse(warehouse_asset_path(item))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/v1/projects/{project_id}/warehouse", status_code=201)
def add_warehouse_asset_to_project(project_id: str, payload: WarehouseStage):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    try:
        target = stage_for_episode(payload.asset_id, folder, payload.target_name)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"asset_id": payload.asset_id, "relative_path": target.relative_to(folder).as_posix()}


@app.get("/api/v1/projects")
def list_projects(search: str = "", archived: bool = False):
    escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    with db() as connection:
        rows = connection.execute(
            "SELECT * FROM projects WHERE archived=? AND (name LIKE ? ESCAPE '\\' OR id LIKE ? ESCAPE '\\') ORDER BY updated_at DESC",
            (int(archived), pattern, pattern),
        ).fetchall()
    return {"items": [_serialize_project_row(row) for row in rows]}


@app.post("/api/v1/projects", status_code=201)
def create_project(payload: ProjectCreate):
    slug = re.sub(r"[^A-Z0-9]+", "_", payload.name.upper()).strip("_")[:40] or "PROJECT"
    if slug.startswith("EP_"):
        slug = slug[3:].strip("_") or "PROJECT"
    project_id = ""
    folder: Path | None = None
    for _ in range(16):
        candidate_id = f"EP_{slug}_{datetime.now().strftime('%y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8].upper()}"
        candidate_folder = project_folder(candidate_id)
        try:
            candidate_folder.mkdir(parents=True, exist_ok=False)
            project_id = candidate_id
            folder = candidate_folder
            break
        except FileExistsError:
            continue
    if folder is None:
        raise HTTPException(503, "Không thể cấp phát thư mục project duy nhất")
    try:
        for name in ("characters", "assets", "audio", "renders", "logs", "reports"):
            (folder / name).mkdir()
        template = (
            f"EPISODE_ID: {project_id}\nFORMAT: {payload.aspect}\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n"
            "## SHOT 01 — 00:00–00:06\n"
            "VOICE: Mở đầu hành trình trên bản đồ 3D, quan sát toàn cảnh lãnh thổ Việt Nam.\n"
            "HÌNH ẢNH: Toàn cảnh địa cầu 3D xoay mượt, hiển thị lãnh thổ Việt Nam, gắn huy hiệu cờ tròn Việt Nam.\n"
            "CHARACTERS:\n"
            "POPUP: HÀNH TRÌNH BẢN ĐỒ\n"
            "SFX: soft_swoosh\n"
            "MOTION RULE: reveal, fly_to, border_trace, highlight\n"
            "CAMERA RULE: wide_establish\n"
            "SCENE TYPE: map_studio_stage\n\n"
            "## SHOT 02 — 00:06–00:12\n"
            "VOICE: Tuyến hàng hải kết nối Việt Nam đến Nhật Bản qua vùng biển Đông Á.\n"
            "HÌNH ẢNH: Camera bay mượt dọc tuyến nối từ Việt Nam đến Nhật Bản, hiển thị lãnh thổ Nhật Bản, gắn huy hiệu cờ tròn Nhật Bản.\n"
            "CHARACTERS:\n"
            "POPUP: KẾT NỐI ĐÔNG Á\n"
            "SFX: tiny_chime\n"
            "MOTION RULE: fly_to, border_trace, data_callout, hold\n"
            "CAMERA RULE: smooth_fly_to\n"
            "SCENE TYPE: map_studio_stage\n"
        )
        (folder / "script.md").write_bytes(template.encode("utf-8"))
        stage_script_sfx(folder, ROOT, ("soft_swoosh", "tiny_chime"))
        (folder / "production_manifest.json").write_text(json.dumps({"mode": "SMOKE_TEST"}, indent=2), encoding="utf-8")
        (folder / "episode_config.json").write_text(json.dumps({
            "auto_generate_assets": True,
            "character_render_mode": "DISABLED",
            "render_pipeline": "CINEMATIC_EARTH_MAP_ONLY",
            "geographic_renderer": "CINEMATIC_EARTH_CESIUM_V1",
            "content_style": {
                "tone": "documentary", "distribution": "viral_short", "pacing": "dynamic",
                "reaction_emphasis": False, "meme_timing": False,
            },
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        save_voice_config(folder, {"provider": "vieneu", "mode": VIENEU_DEFAULT_MODE, "voice_id": VIENEU_DEFAULT_VOICE, "speed": 1.0})
        stamp = now()
        with db() as connection:
            connection.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)", (project_id, payload.name, "DRAFT", payload.aspect, payload.quality, payload.render_engine, payload.voice_language, 0, stamp, stamp))
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return fetch_project(project_id)


class ScriptImportMdRequest(BaseModel):
    filename: str = Field(default="", max_length=260)
    markdown: str = Field(min_length=1, max_length=2_000_000)
    overwrite: bool = True


@app.post("/api/v1/scripts/import-md")
def import_markdown_scripts(payload: ScriptImportMdRequest):
    """Import single- or multi-episode .md pack directly into Studio projects."""
    from .script_preflight import split_multi_episode_markdown

    chunks = split_multi_episode_markdown(payload.markdown, filename_hint=payload.filename)
    if not chunks:
        raise HTTPException(422, "Không tìm thấy tập hợp lệ hoặc shot trong file .md")

    imported: list[dict[str, Any]] = []
    for chunk in chunks:
        raw_eid = str(chunk["episode_id"]).upper()
        raw_eid = re.sub(r"[^A-Z0-9_]+", "_", raw_eid).strip("_")
        if not raw_eid.startswith("EP_"):
            raw_eid = f"EP_{raw_eid}"
        project_id = raw_eid[:78].rstrip("_")
        if not PROJECT_ID.fullmatch(project_id):
            project_id = f"EP_{uuid.uuid4().hex[:8].upper()}"

        folder = project_folder(project_id)
        if folder.exists() and not payload.overwrite:
            project_id = f"{project_id[:64]}_{uuid.uuid4().hex[:6].upper()}"
            folder = project_folder(project_id)

        with _project_lock(project_id):
            for name in ("characters", "assets", "audio", "renders", "logs", "reports"):
                (folder / name).mkdir(parents=True, exist_ok=True)
            sanitized_md, auto_fixes = sanitize_authored_script(
                chunk["markdown"], project_id, root=ROOT, auto_fix=True
            )
            ep_line = f"EPISODE_ID: {project_id}"
            if re.search(r"(?im)^\s*EPISODE_ID\s*:", sanitized_md):
                sanitized_md = re.sub(r"(?im)^\s*EPISODE_ID\s*:.*$", ep_line, sanitized_md, count=1)
            else:
                sanitized_md = ep_line + "\n" + sanitized_md
            _atomic_write_bytes(folder / "script.md", sanitized_md.encode("utf-8"))

            cfg_path = folder / "episode_config.json"
            existing_cfg = _read_json_safe(cfg_path) or {}
            if not isinstance(existing_cfg, dict):
                existing_cfg = {}
            existing_cfg.update({
                "preset": "vebay_signature",
                "auto_generate_assets": False,
                "media_auto": False,
                "character_render_mode": "DISABLED",
                "render_pipeline": "CINEMATIC_EARTH_MAP_ONLY",
                "geographic_renderer": "CINEMATIC_EARTH_CESIUM_V1",
                "owner_voice_active": True,
                "content_style": {
                    "tone": "documentary",
                    "distribution": "viral_short",
                    "pacing": "dynamic",
                    "reaction_emphasis": False,
                    "meme_timing": False,
                },
            })
            if re.search(r"(?im)^\s*VEBAY_RULES:\s*6\.4\s*$", chunk["markdown"]):
                existing_cfg.update(rules_version="6.4", owner_voice_active=False)
            _atomic_write_bytes(cfg_path, json.dumps(existing_cfg, ensure_ascii=False, indent=2).encode("utf-8"))
            if existing_cfg.get("rules_version") != "6.4":
                save_voice_config(folder, {"provider": "vieneu", "mode": VIENEU_DEFAULT_MODE, "voice_id": VIENEU_DEFAULT_VOICE, "speed": 1.0})

            pf = validate_script_preflight(folder, sanitized_md, root=ROOT, auto_fix=False)
            cues = (pf.get("summary") or {}).get("sfx_cues") or []
            try:
                ensure_sfx_library(ROOT)
                if cues:
                    stage_script_sfx(folder, ROOT, cues)
            except Exception:
                pass

            aspect_val = "16:9" if re.search(r"(?im)^\s*FORMAT\s*:\s*16:9", sanitized_md) else "9:16"
            stamp = now()
            disp_name = str(chunk.get("title") or project_id)[:96]
            with db() as connection:
                cur_row = connection.execute("SELECT id FROM projects WHERE id=?", (project_id,)).fetchone()
                if cur_row is None:
                    connection.execute(
                        "INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (project_id, disp_name, "DRAFT", aspect_val, "Max Quality", "cesium", "vi", 0, stamp, stamp),
                    )
                else:
                    connection.execute(
                        "UPDATE projects SET name=?,aspect=?,archived=0,updated_at=? WHERE id=?",
                        (disp_name, aspect_val, stamp, project_id),
                    )

            imported.append({
                "project_id": project_id,
                "name": disp_name,
                "preflight_status": str(pf.get("status") or "READY"),
                "shot_count": int((pf.get("summary") or {}).get("shot_count") or 0),
                "auto_fixes": auto_fixes,
            })

    return {"count": len(imported), "imported": imported}


@app.get("/api/v1/projects/{project_id}/release-gate")
def get_project_release_gate(project_id: str):
    """Return latest Thumbnail V2 + 4x4 contact sheet + QA Release Gate JSON for Workspace UI."""
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")

    rep_path = folder / "reports" / "audit_release_report.json"
    renders_dir = folder / "renders"
    if not rep_path.is_file() and renders_dir.is_dir():
        alt_rep = next(iter(sorted(renders_dir.glob("*_audit_release_report.json"), key=lambda p: p.stat().st_mtime, reverse=True)), None)
        if alt_rep is not None and alt_rep.is_file():
            rep_path = alt_rep
    rep_data = _read_json_safe(rep_path) if rep_path.is_file() else None

    thumb_p = next(iter(sorted(renders_dir.glob("*_thumbnail_v2.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)), None) if renders_dir.is_dir() else None
    if thumb_p is None and renders_dir.is_dir():
        thumb_p = next(iter(sorted(renders_dir.glob("*_thumbnail_v2.png"), key=lambda p: p.stat().st_mtime, reverse=True)), None)
    sheet_p = next(iter(sorted(renders_dir.glob("*_contact_sheet_4x4.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)), None) if renders_dir.is_dir() else None
    if sheet_p is None and (folder / "reports").is_dir():
        sheet_p = next(iter(sorted((folder / "reports").glob("*contact_4x4*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)), None)

    thumb_url = f"/api/v1/projects/{project_id}/media/{thumb_p.relative_to(folder).as_posix()}?t={int(thumb_p.stat().st_mtime)}" if thumb_p and thumb_p.is_file() else None
    sheet_url = f"/api/v1/projects/{project_id}/media/{sheet_p.relative_to(folder).as_posix()}?t={int(sheet_p.stat().st_mtime)}" if sheet_p and sheet_p.is_file() else None
    status = str((rep_data or {}).get("status") or "PENDING").upper()
    if status not in {"PASS", "BLOCK", "PENDING"}:
        status = "PENDING"
    return {
        "available": bool(rep_data or thumb_url or sheet_url),
        "project_id": project_id,
        "status": status,
        "thumbnail_url": thumb_url,
        "contact_sheet_url": sheet_url,
        "report": rep_data,
    }


@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: str):
    return fetch_project(project_id)


@app.patch("/api/v1/projects/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    fetch_project(project_id)
    values = payload.model_dump(exclude_none=True)
    if values:
        fields = ",".join(f"{key}=?" for key in values)
        prepared = [int(value) if isinstance(value, bool) else value for value in values.values()]
        with db() as connection:
            connection.execute(f"UPDATE projects SET {fields},updated_at=? WHERE id=?", (*prepared, now(), project_id))
    return fetch_project(project_id)


@app.get("/api/v1/projects/{project_id}/script")
def get_script(project_id: str):
    folder = project_folder(project_id)
    path = folder / "script.md"
    data = path.read_bytes() if path.is_file() else b""
    text = data.decode("utf-8")
    return {"markdown": text,
            "revision": hashlib.sha256(data).hexdigest(),
            "updated_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat() if path.is_file() else None,
            "preflight": validate_script_preflight(folder, text, root=ROOT, auto_fix=False)}


def _read_json_artifact(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(500, f"{label} hỏng hoặc không đọc được: {exc}") from exc


@app.get("/api/v1/projects/{project_id}/ai-plan")
def get_ai_plan(project_id: str):
    folder = project_folder(project_id)
    director = folder / "ai/director_plan.json"
    research = folder / "ai/research_report.json"
    if not director.is_file():
        raise HTTPException(404, "Project chưa có Gemini director plan thật")
    payload = {"director": _read_json_artifact(director, "director_plan.json"), "research": None}
    if research.is_file():
        payload["research"] = _read_json_artifact(research, "research_report.json")
    return payload


@app.get("/api/v1/projects/{project_id}/timeline")
def get_project_timeline(project_id: str):
    folder = project_folder(project_id)
    path = folder / "episode_timeline.json"
    if not path.is_file():
        raise HTTPException(404, "Chưa có episode_timeline.json; chạy Analyze Project trước")
    data = _read_json_artifact(path, "episode_timeline.json")
    if not isinstance(data, dict):
        raise HTTPException(500, "episode_timeline.json không đúng cấu trúc JSON object")
    def _list_of(value: Any, *, dicts_only: bool = False) -> list[Any]:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, dict)] if dicts_only else list(value)

    def _positive_number(value: Any, default: float) -> Any:
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else default

    raw_shots = data.get("shots")
    shots_out = []
    for shot in (raw_shots if isinstance(raw_shots, list) else []):
        if not isinstance(shot, dict):
            continue
        camera = shot.get("camera")
        shots_out.append({
            "id": shot.get("id"), "start_frame": shot.get("start_frame", 0),
            "end_frame": shot.get("end_frame", 0), "voice": shot.get("voice", ""),
            "visual": shot.get("visual", ""), "scene_type": shot.get("scene_type", ""),
            "camera": camera if isinstance(camera, dict) else {},
            "characters": _list_of(shot.get("characters")),
            "overlays": _list_of(shot.get("overlays"), dicts_only=True),
            "narrative_beats": _list_of(shot.get("narrative_beats"), dicts_only=True),
        })
    return {
        "episode_id": data.get("episode_id", project_id),
        "fps": _positive_number(data.get("fps"), 60),
        "total_frames": data.get("total_frames", 0),
        "width": data.get("width"),
        "height": data.get("height"),
        "editorial_mode": data.get("editorial_mode"),
        "art_direction_profile": data.get("art_direction_profile"),
        "narrative_beats": _list_of(data.get("narrative_beats"), dicts_only=True),
        "shots": shots_out,
    }


@app.put("/api/v1/projects/{project_id}/script")
def save_script(project_id: str, payload: ScriptUpdate):
    folder = project_folder(project_id)
    with _project_lock(project_id):
        if not folder.is_dir():
            raise HTTPException(404, "Không tìm thấy project")
        script_path = folder / "script.md"
        had_script = script_path.is_file()
        current_bytes = script_path.read_bytes() if had_script else b""
        current_revision = hashlib.sha256(current_bytes).hexdigest()
        if payload.expected_revision is not None and payload.expected_revision != current_revision:
            raise HTTPException(409, "SCRIPT_CHANGED_ON_DISK: nạp lại script.md trước khi lưu hoặc render")
        raw_payload_md = payload.markdown or ""
        from .script_preflight import extract_research_production_spec
        prod_spec = extract_research_production_spec(raw_payload_md)
        applied_auto_fixes: list[str] = []
        if payload.apply_autofix:
            markdown, applied_auto_fixes = sanitize_authored_script(
                raw_payload_md, project_id, root=ROOT, auto_fix=True
            )
        else:
            markdown = normalize_script_markdown(raw_payload_md)
        episode_line = f"EPISODE_ID: {project_id}"
        if re.search(r"(?im)^\s*EPISODE_ID\s*:", markdown):
            markdown = re.sub(r"(?im)^\s*EPISODE_ID\s*:.*$", episode_line, markdown, count=1)
        else:
            markdown = episode_line + "\n" + markdown
        raw_bytes = markdown.encode("utf-8")
        config_path = folder / "episode_config.json"
        had_config = config_path.is_file()
        orig_config_bytes = config_path.read_bytes() if had_config else b""
        try:
            config = json.loads(orig_config_bytes.decode("utf-8")) if had_config else {}
            if not isinstance(config, dict):
                raise HTTPException(500, "episode_config.json không hợp lệ")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(500, f"episode_config.json hỏng: {exc}") from exc
        config["auto_generate_assets"] = False
        config["media_auto"] = False
        if re.search(r"(?im)^\s*VEBAY_RULES:\s*6\.4\s*$", raw_payload_md):
            config.update(rules_version="6.4", preset="vebay_signature", owner_voice_active=False)
        config["character_render_mode"] = "DISABLED"
        config["render_pipeline"] = "CINEMATIC_EARTH_MAP_ONLY"
        config["geographic_renderer"] = "CINEMATIC_EARTH_CESIUM_V1"
        if prod_spec.get("has_research_wrapper"):
            try:
                _atomic_write_bytes(folder / "research_spec.md", raw_payload_md.encode("utf-8"))
            except OSError:
                pass
            config["production_spec"] = prod_spec
            crawl_pol = prod_spec.get("crawl_policy")
            if isinstance(crawl_pol, dict) and crawl_pol.get("article_urls"):
                try:
                    from engine.article_crawl_audit import run_article_crawl_qc
                    run_article_crawl_qc(folder, crawl_pol)
                except Exception:
                    pass
        elif prod_spec.get("preserve_authored_sfx"):
            config["production_spec"] = prod_spec
        legacy_style = {
            "tone": "comedy", "distribution": "viral_short", "pacing": "fast",
            "reaction_emphasis": True, "meme_timing": True,
        }
        documentary_style = {
            "tone": "documentary", "distribution": "viral_short", "pacing": "dynamic",
            "reaction_emphasis": False, "meme_timing": False,
        }
        # Projects created by older builds carried a comedy/meme preset into war,
        # history and geography scripts.  Migrate only that exact legacy default;
        # never overwrite a deliberate user-authored style.
        if not config.get("content_style") or config.get("content_style") == legacy_style:
            config["content_style"] = documentary_style
        config_bytes = json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8")
        expected_script_sha = hashlib.sha256(raw_bytes).hexdigest()
        expected_config_sha = hashlib.sha256(config_bytes).hexdigest()
        orig_sha256 = hashlib.sha256(current_bytes).hexdigest() if had_script else ""
        script_backup = script_path.with_name(f"{script_path.name}.{uuid.uuid4().hex}.bak") if had_script else None
        backup_ready = False
        mutated_script = False
        preserve_backup = False
        try:
            if script_backup is not None:
                _atomic_write_bytes(script_backup, current_bytes)
                backup_ready = (
                    script_backup.is_file()
                    and script_backup.stat().st_size == len(current_bytes)
                    and hashlib.sha256(script_backup.read_bytes()).hexdigest() == orig_sha256
                )
                if not backup_ready:
                    raise OSError("script.md backup checksum verification failed")
            _atomic_write_bytes(script_path, raw_bytes)
            mutated_script = True
            if not script_path.is_file() or hashlib.sha256(script_path.read_bytes()).hexdigest() != expected_script_sha:
                raise OSError("post-write checksum mismatch on script.md")
            _atomic_write_bytes(config_path, config_bytes)
            if not config_path.is_file() or hashlib.sha256(config_path.read_bytes()).hexdigest() != expected_config_sha:
                raise OSError("post-write checksum mismatch on episode_config.json")
        except BaseException as write_exc:
            if mutated_script:
                restored = False
                rollback_errors: list[str] = []
                try:
                    if (
                        backup_ready
                        and script_backup is not None
                        and script_backup.is_file()
                        and script_backup.stat().st_size == len(current_bytes)
                        and hashlib.sha256(script_backup.read_bytes()).hexdigest() == orig_sha256
                    ):
                        script_backup.replace(script_path)
                        restored = (
                            script_path.is_file()
                            and hashlib.sha256(script_path.read_bytes()).hexdigest() == orig_sha256
                        )
                except BaseException as rb_exc:
                    rollback_errors.append(f"backup restore failed ({rb_exc})")
                if not restored:
                    try:
                        if had_script:
                            _atomic_write_bytes(script_path, current_bytes)
                            restored = (
                                script_path.is_file()
                                and hashlib.sha256(script_path.read_bytes()).hexdigest() == orig_sha256
                            )
                        else:
                            script_path.unlink(missing_ok=True)
                            restored = not script_path.exists()
                    except BaseException as fb_exc:
                        rollback_errors.append(f"fallback restore failed ({fb_exc})")
                if not restored:
                    preserve_backup = backup_ready and script_backup is not None and script_backup.is_file()
                    raise RuntimeError(
                        f"{write_exc}; recovery failed: {'; '.join(rollback_errors) or 'checksum mismatch'}"
                    ) from write_exc
            raise
        finally:
            if script_backup is not None and not preserve_backup:
                script_backup.unlink(missing_ok=True)
        preflight = validate_script_preflight(folder, markdown, root=ROOT, auto_fix=False)
        staged_sfx = stage_script_sfx(folder, ROOT, preflight["summary"]["sfx_cues"])
        auto_media: dict[str, Any]
        try:
            parse_script(folder)
            plan_path = folder / "reports" / "auto_media_plan.json"
            plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {"shots": []}
            auto_media = {
                "status": plan.get("status", "READY"),
                "labels": sum(len(shot.get("labels", [])) for shot in plan.get("shots", [])),
                "assets": sum(len(shot.get("assets", [])) for shot in plan.get("shots", [])),
            }
        except Exception as exc:
            auto_media = {"status": "PENDING_SCRIPT_VALIDATION", "detail": str(exc), "labels": 0, "assets": 0}
        with db() as connection:
            connection.execute("UPDATE projects SET status='SCRIPT_READY',updated_at=? WHERE id=?", (now(), project_id))
        return {"saved": True, "bytes": len(raw_bytes), "markdown": markdown, "auto_media": auto_media,
                "preflight": {**preflight, "staged_sfx": staged_sfx},
                "applied_auto_fixes": applied_auto_fixes,
                "staged_sfx": staged_sfx,
                "revision": hashlib.sha256(raw_bytes).hexdigest(),
                "episode_id_normalized": project_id}


@app.post("/api/v1/projects/{project_id}/script/validate")
def validate_script_endpoint(project_id: str, payload: ScriptValidateRequest):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    return validate_script_preflight(folder, payload.markdown, root=ROOT, auto_fix=payload.apply_autofix)


@app.get("/api/v1/prompt-template")
def get_prompt_template(
    project_id: str | None = Query(default=None, max_length=120),
    aspect: Literal["9:16", "16:9"] | None = Query(default=None),
    style: str = Query(default="vebay_master", max_length=80),
    tone_mode: Literal["curious_earth", "serious_documentary"] = Query(default="curious_earth"),
    duration_sec: int = Query(default=120, ge=12, le=180),
    topic: str = Query(default="", max_length=500),
    focus_notes: str = Query(default="", max_length=600),
):
    folder: Path | None = None
    resolved_aspect = aspect or "9:16"
    if style.strip().lower() in {"vebay_signature", "vebay_master"} and not 90 <= duration_sec <= 150:
        raise HTTPException(422, "VEBAY V6.4 final requires 90–150 seconds")
    if project_id:
        folder = project_folder(project_id)
        if not folder.is_dir():
            raise HTTPException(404, "Không tìm thấy project")
        proj = fetch_project(project_id)
        if aspect is None and proj.get("aspect") in {"9:16", "16:9"}:
            resolved_aspect = str(proj["aspect"])
    return build_chatgpt_prompt_pack(
        root=ROOT,
        project_id=project_id,
        aspect=resolved_aspect,
        style=style,
        tone_mode=tone_mode,
        duration_sec=duration_sec,
        topic=topic,
        focus_notes=focus_notes,
        folder=folder,
    )


def _resolved_prompt_rules_path() -> Path:
    rules_path = ROOT / "docs" / "PHAT_BAY_V6_4.md"
    if _is_link_or_junction(rules_path) or not rules_path.is_file():
        raise HTTPException(404, "Chưa tìm thấy file rules.md")
    try:
        resolved = rules_path.resolve()
        if not resolved.is_relative_to(ROOT.resolve()):
            raise HTTPException(403, "Đường dẫn rules.md không hợp lệ")
    except OSError as exc:
        raise HTTPException(404, "Chưa tìm thấy file rules.md") from exc
    return resolved


@app.get("/api/v1/prompt-rules")
def get_prompt_rules():
    resolved = _resolved_prompt_rules_path()
    return {
        "filename": "rules.md",
        "markdown": resolved.read_text(encoding="utf-8"),
    }


@app.get("/api/v1/prompt-rules/download")
def download_prompt_rules():
    resolved = _resolved_prompt_rules_path()
    return FileResponse(resolved, media_type="text/markdown; charset=utf-8", filename="rules.md")


def _resolved_chatbot_catalog_path(compact: bool = False) -> Path:
    cat_path = (
        ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_prompt_pack.json"
        if compact
        else ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_asset_catalog.json"
    )
    if _is_link_or_junction(cat_path) or _is_link_or_junction(cat_path.parent) or not cat_path.is_file():
        raise HTTPException(404, "Chưa tìm thấy file JSON catalog V23.6 cho ChatBot")
    try:
        resolved = cat_path.resolve()
        if not resolved.is_relative_to(ROOT.resolve()):
            raise HTTPException(403, "Đường dẫn JSON catalog không hợp lệ")
    except OSError as exc:
        raise HTTPException(404, "Chưa tìm thấy file JSON catalog V23.6 cho ChatBot") from exc
    return resolved


@app.get("/api/v1/chatbot-asset-catalog")
def get_chatbot_asset_catalog(compact: bool = Query(default=False)):
    resolved = _resolved_chatbot_catalog_path(compact=compact)
    return _read_json_artifact(resolved, resolved.name)


@app.get("/api/v1/chatbot-asset-catalog/download")
def download_chatbot_asset_catalog(compact: bool = Query(default=False)):
    resolved = _resolved_chatbot_catalog_path(compact=compact)
    return FileResponse(resolved, media_type="application/json; charset=utf-8", filename=resolved.name)


@app.get("/api/v1/projects/{project_id}/media-plan")
def get_project_media_plan(project_id: str):
    folder = project_folder(project_id)
    path = folder / "reports" / "auto_media_plan.json"
    if not path.is_file():
        return {"status": "NOT_ANALYZED", "episode_id": project_id, "shots": [], "missing_labels": []}
    return _read_json_artifact(path, "auto_media_plan.json")


@app.get("/api/v1/projects/{project_id}/audio/config")
def get_audio_config(project_id: str):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    return load_voice_config(folder)


@app.put("/api/v1/projects/{project_id}/audio/config")
def put_audio_config(project_id: str, payload: VoiceConfigUpdate):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    try:
        available = {item["id"] for item in vieneu_voices(payload.mode)}
        if payload.voice_id not in available:
            raise VieNeuError(f"Voice '{payload.voice_id}' không tồn tại trong VieNeu-TTS {payload.mode}")
        config = save_voice_config(folder, payload.model_dump())
    except VieNeuError as exc:
        raise HTTPException(422, str(exc)) from exc
    with db() as connection:
        connection.execute("UPDATE projects SET voice_language='VieNeu-TTS',updated_at=? WHERE id=?", (now(), project_id))
    return config


@app.post("/api/v1/projects/{project_id}/audio/preview", status_code=201)
async def create_audio_preview(project_id: str, payload: VoicePreview):
    folder = project_folder(project_id)
    if not folder.is_dir() or _is_link_or_junction(folder):
        raise HTTPException(404, "Không tìm thấy project")
    folder_resolved = folder.resolve()
    audio_dir = folder / "audio"
    previews_dir = audio_dir / "previews"
    if _is_link_or_junction(audio_dir) or _is_link_or_junction(previews_dir):
        raise HTTPException(403, "Đường dẫn audio preview không hợp lệ")
    try:
        if audio_dir.exists() and not audio_dir.resolve().is_relative_to(folder_resolved):
            raise HTTPException(403, "Đường dẫn audio không hợp lệ")
        if previews_dir.exists() and not previews_dir.resolve().is_relative_to(folder_resolved):
            raise HTTPException(403, "Đường dẫn audio preview không hợp lệ")
    except OSError as exc:
        raise HTTPException(403, "Đường dẫn audio preview không hợp lệ") from exc
    previews_dir.mkdir(parents=True, exist_ok=True)
    if _is_link_or_junction(previews_dir):
        raise HTTPException(403, "Đường dẫn audio preview không hợp lệ")
    previews_resolved = previews_dir.resolve()
    if not previews_resolved.is_relative_to(folder_resolved):
        raise HTTPException(403, "Đường dẫn audio preview không hợp lệ")
    preview = previews_resolved / f"vieneu_preview_{uuid.uuid4().hex[:12]}.wav"
    try:
        result = await asyncio.to_thread(
            vieneu_synthesize, payload.text, preview,
            mode=payload.mode, voice=payload.voice_id, speed=payload.speed,
        )
    except VieNeuError as exc:
        preview.unlink(missing_ok=True)
        raise HTTPException(424, str(exc)) from exc
    stale = [p for p in sorted(previews_resolved.glob("vieneu_preview_*.wav"), key=_safe_mtime, reverse=True) if p != preview][7:]
    for old_file in stale:
        try:
            if _is_link_or_junction(old_file) or not old_file.resolve().is_relative_to(previews_resolved):
                continue
            old_file.unlink(missing_ok=True)
        except OSError:
            pass
    result["url"] = f"/api/v1/projects/{project_id}/media/audio/previews/{preview.name}"
    result["path"] = preview.relative_to(folder_resolved).as_posix()
    result.setdefault("shaped_text", normalize_vietnamese_narration(payload.text))
    result.setdefault("expressive_profile", _expressive_prosody_params(payload.text, base_speed=payload.speed)["profile"])
    result.setdefault("cache_hit", False)
    return result


def _safe_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if num != num or abs(num) == float("inf"):
        return None
    return num


@app.get("/api/v1/projects/{project_id}/audio/overview")
def get_project_audio_overview(project_id: str):
    folder = project_folder(project_id)
    if not folder.is_dir() or _is_link_or_junction(folder):
        raise HTTPException(404, "Không tìm thấy project")
    folder_resolved = folder.resolve()
    voice_cfg = load_voice_config(folder)

    def _safe_json(rel: str) -> dict[str, Any] | None:
        p = folder / rel
        if _is_link_or_junction(p.parent) or _is_link_or_junction(p) or not p.is_file():
            return None
        try:
            rp = p.resolve()
            if not rp.is_relative_to(folder_resolved):
                return None
            data = json.loads(rp.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, UnicodeDecodeError, ValueError, TypeError):
            return None

    manifest = _safe_json("audio/tts_manifest.json") or {}
    raw_manifest_shots = manifest.get("shots")
    manifest_shots = {
        str(row.get("shot_id")): row
        for row in (raw_manifest_shots if isinstance(raw_manifest_shots, list) else [])
        if isinstance(row, dict)
    }

    script_path = folder / "script.md"
    raw_shots: list[dict[str, Any]] = []
    voice_current = False
    if script_path.is_file() and not _is_link_or_junction(script_path):
        try:
            parsed_timeline = parse_script(folder)
            voice_current = voice_outputs_current(folder, parsed_timeline)
            fps = max(1, int(parsed_timeline.get("fps") or 60))
            for idx, s in enumerate(parsed_timeline.get("shots") or []):
                raw_shots.append({
                    "shot_id": str(s["id"]),
                    "duration_slot_sec": round((int(s["end_frame"]) - int(s["start_frame"])) / fps, 2),
                    "voice_text": str(s.get("voice") or "").strip(),
                    "index": idx,
                })
        except Exception:
            try:
                text = script_path.read_text(encoding="utf-8")
                preflight = validate_script_preflight(folder, text, root=ROOT, auto_fix=False)
                _, strict_shots, _ = _parse_strict_for_preflight(text)
                pf_by_id = {str(item.get("id")): item for item in (preflight.get("shots") or [])}
                for idx, ps in enumerate(strict_shots):
                    sid = f"SHOT_{idx + 1:02d}"
                    fields = ps.get("fields") or {}
                    raw_shots.append({
                        "shot_id": sid,
                        "duration_slot_sec": _safe_finite_float((pf_by_id.get(sid) or {}).get("duration_sec")) or 0.0,
                        "voice_text": str(fields.get("VOICE") or "").strip(),
                        "index": idx,
                    })
            except Exception:
                raw_shots = []

    base_speed = _safe_finite_float(voice_cfg.get("speed")) or 1.0
    total_shots = max(1, len(raw_shots))
    shot_rows: list[dict[str, Any]] = []
    for item in raw_shots:
        sid = item["shot_id"]
        vtext = item["voice_text"]
        slot_sec = float(item["duration_slot_sec"])
        idx = int(item["index"])
        shaped = _shape_expressive_narration(vtext, shot_index=idx, total_shots=total_shots) if vtext else ""
        prosody = _expressive_prosody_params(
            vtext, shot_index=idx, total_shots=total_shots, base_speed=base_speed
        )
        wav_path = folder / "audio" / f"{sid}.wav"
        wav_ready = False
        wav_dur: float | None = None
        if not _is_link_or_junction(wav_path) and wav_path.is_file() and wav_path.stat().st_size > 44:
            try:
                info = vieneu_wav_info(wav_path)
                wav_dur = _safe_finite_float(info.get("duration_seconds"))
                wav_ready = wav_dur is not None
            except VieNeuError:
                wav_ready = False
        m_row = manifest_shots.get(sid) or {}
        if wav_dur is None:
            wav_dur = _safe_finite_float(m_row.get("duration_seconds"))
        ext_sec = round(max(0.0, wav_dur - slot_sec), 2) if (wav_dur is not None and slot_sec > 0) else 0.0
        audio_url = _media_url(project_id, folder, wav_path) if wav_ready else None
        shot_rows.append({
            "shot_id": sid,
            "duration_slot_sec": slot_sec,
            "voice_text": vtext,
            "shaped_text": shaped or str(m_row.get("shaped_text") or ""),
            "expressive_profile": str(m_row.get("expressive_profile") or prosody["profile"]),
            "wav_ready": wav_ready,
            "wav_duration_sec": wav_dur,
            "extended_sec": ext_sec,
            "audio_url": audio_url,
        })

    stems_rep = _safe_json("reports/audio_stems_report.json") or {}
    stems_map = stems_rep.get("stems") if isinstance(stems_rep.get("stems"), dict) else {}

    def _stem_url(key: str, default_rel: str) -> str | None:
        raw_rel = (stems_map or {}).get(key)
        rel = raw_rel if isinstance(raw_rel, str) and raw_rel.strip() and "\x00" not in raw_rel else default_rel
        return _media_url(project_id, folder, folder / rel)

    vo_url = _stem_url("vo", "audio/stems/VO.wav")
    sfx_url = _stem_url("sfx", "audio/stems/SFX.wav")
    amb_url = _stem_url("ambience", "audio/stems/AMBIENCE.wav")
    master_url = _stem_url("master", "audio/stems/MASTER.wav")

    bgm_prov = _safe_json("reports/bgm_provenance.json") or {}
    raw_bgm_path = bgm_prov.get("path")
    bgm_rel = raw_bgm_path if isinstance(raw_bgm_path, str) and raw_bgm_path.strip() and "\x00" not in raw_bgm_path else "audio/bgm_documentary_original.wav"
    bgm_url = _media_url(project_id, folder, folder / bgm_rel)

    return {
        "project_id": project_id,
        "voice_config": voice_cfg,
        "voice_current": voice_current,
        "phonetic_engine_version": VIENEU_PHONETIC_VERSION,
        "shots": shot_rows,
        "stems": {
            "ready": bool(vo_url or sfx_url or amb_url or master_url),
            "vo_url": vo_url,
            "sfx_url": sfx_url,
            "ambience_url": amb_url,
            "master_url": master_url,
            "vo_rms_dbfs": _safe_finite_float(stems_rep.get("vo_rms_dbfs")),
            "sfx_rms_dbfs": _safe_finite_float(stems_rep.get("sfx_rms_dbfs")),
            "sfx_to_vo_rms_db": _safe_finite_float(stems_rep.get("sfx_to_vo_rms_db")),
            "max_vo_pause_seconds": _safe_finite_float(stems_rep.get("max_vo_pause_seconds")),
            "integrated_lufs": _safe_finite_float(stems_rep.get("integrated_lufs")),
            "true_peak_dbtp": _safe_finite_float(stems_rep.get("true_peak_dbtp")),
            "lra_lu": _safe_finite_float(stems_rep.get("lra_lu")),
            "listening_status": str(stems_rep.get("listening_status") or "AUDIO_LISTENING_PENDING"),
        },
        "bgm": {
            "ready": bool(bgm_url),
            "audio_url": bgm_url,
            "duration_seconds": _safe_finite_float(bgm_prov.get("duration_seconds")),
        },
    }


@app.post("/api/v1/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: str, request: Request, filename: str = Query(...), category: Literal["character", "asset", "audio"] = "asset"):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    safe_name = _sanitize_upload_filename(filename)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_UPLOADS:
        raise HTTPException(415, f"Định dạng {suffix or '(trống)'} không được hỗ trợ")
    directory = {"character": "characters", "asset": "assets", "audio": "audio"}[category]
    dest_dir = folder / directory
    if _is_link_or_junction(dest_dir):
        raise HTTPException(400, "Tên file không an toàn")
    try:
        target = (dest_dir / safe_name).resolve()
    except (OSError, ValueError) as exc:
        raise HTTPException(400, "Tên file không an toàn") from exc
    if not target.is_relative_to(folder.resolve()):
        raise HTTPException(400, "Tên file không an toàn")
    temp = target.with_name(f".{target.name}.{uuid.uuid4().hex}.upload")
    size = await _stream_bounded_upload(request, temp, MAX_UPLOAD, "250 MB")
    try:
        temp.replace(target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    with db() as connection:
        connection.execute("UPDATE projects SET status='ASSETS_READY',updated_at=? WHERE id=?", (now(), project_id))
    return {"name": safe_name, "category": category, "size": size, "relative_path": target.relative_to(folder).as_posix(), "verification": "NEEDS_REVIEW"}


@app.get("/api/v1/projects/{project_id}/assets")
def list_assets(project_id: str):
    folder = project_folder(project_id)
    items = []
    for directory, category in (("characters", "character"), ("assets", "asset"), ("audio", "audio")):
        base = folder / directory
        for entry in _iter_regular_files(base):
            try:
                size = entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
            path = Path(entry.path)
            items.append({
                "name": entry.name,
                "category": category,
                "size": size,
                "relative_path": path.relative_to(folder).as_posix(),
            })
    return {"items": items}


def _safe_stat_signature(path: Path) -> tuple[int, int]:
    try:
        st = path.stat(follow_symlinks=False)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return -1, -1


def _vendor_disk_cache_file() -> Path:
    return STATE / "vendor_sha256_cache.json"


def _ensure_vendor_disk_cache_loaded() -> None:
    """Load the persisted SHA-256 signatures once per STATE dir so a cold restart skips re-hashing."""
    global _VENDOR_DISK_LOADED_STATE
    state = STATE
    with VENDOR_CACHE_LOCK:
        if _VENDOR_DISK_LOADED_STATE == state:
            return
        cache_file = state / "vendor_sha256_cache.json"
        raw: Any = None
        try:
            if not _is_link_or_junction(cache_file) and cache_file.is_file():
                with cache_file.open("r", encoding="utf-8") as handle:
                    raw = json.load(handle)
        except (OSError, ValueError):
            raw = None
        if isinstance(raw, dict):
            for key, value in raw.items():
                if (
                    isinstance(key, str) and isinstance(value, list) and len(value) == 3
                    and all(isinstance(value[i], int) and not isinstance(value[i], bool) for i in (0, 1))
                    and isinstance(value[2], str) and re.fullmatch(r"[0-9a-f]{64}", value[2])
                ):
                    _VENDOR_SHA256_CACHE.setdefault(Path(key), (value[0], value[1], value[2]))
        _VENDOR_DISK_LOADED_STATE = state


def _flush_vendor_disk_cache() -> None:
    global _VENDOR_DISK_DIRTY
    with VENDOR_CACHE_LOCK:
        if not _VENDOR_DISK_DIRTY:
            return
        snapshot = {str(path): [sig[0], sig[1], sig[2]] for path, sig in _VENDOR_SHA256_CACHE.items()}
        _VENDOR_DISK_DIRTY = False
    cache_file = _vendor_disk_cache_file()
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        if _is_link_or_junction(cache_file) or _is_link_or_junction(cache_file.parent):
            return
        _atomic_write_bytes(cache_file, json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
    except OSError:
        with VENDOR_CACHE_LOCK:
            _VENDOR_DISK_DIRTY = True


def _cached_file_sha256_and_size(path: Path, st: os.stat_result, resolved: Path | None = None) -> tuple[int, str]:
    global _VENDOR_DISK_DIRTY
    resolved = resolved if resolved is not None else path.resolve()
    sig_mtime, sig_size = st.st_mtime_ns, st.st_size
    with VENDOR_CACHE_LOCK:
        cached = _VENDOR_SHA256_CACHE.get(resolved)
        if cached is not None and cached[0] == sig_mtime and cached[1] == sig_size:
            return sig_size, cached[2]
    data = path.read_bytes()
    actual_size = len(data)
    digest = hashlib.sha256(data).hexdigest()
    try:
        post = path.stat(follow_symlinks=False)
        post_valid = post.st_mtime_ns == sig_mtime and post.st_size == sig_size == actual_size
    except OSError:
        post_valid = False
    if post_valid:
        with VENDOR_CACHE_LOCK:
            if len(_VENDOR_SHA256_CACHE) >= 1024:
                _VENDOR_SHA256_CACHE.clear()
            _VENDOR_SHA256_CACHE[resolved] = (sig_mtime, sig_size, digest)
            _VENDOR_DISK_DIRTY = True
    return actual_size, digest


def _cached_file_sha256(path: Path, st: os.stat_result) -> str:
    return _cached_file_sha256_and_size(path, st)[1]


@app.get("/api/v1/vendor-assets")
def list_vendor_assets():
    base = ROOT / "assets" / "vendor"
    if not base.is_dir() or _is_link_or_junction(base):
        return {"items": [], "count": 0}
    base_resolved = base.resolve()
    catalog = _vendor_catalog(base)
    _ensure_vendor_disk_cache_loaded()
    checked: dict[Path, tuple[os.stat_result, Path] | None] = {}

    def _validated(file: Path) -> tuple[os.stat_result, Path] | None:
        if file in checked:
            return checked[file]
        result: tuple[os.stat_result, Path] | None = None
        try:
            if not _is_link_or_junction(file) and file.is_file():
                file_resolved = file.resolve()
                if file_resolved.is_relative_to(base_resolved):
                    result = (file.stat(follow_symlinks=False), file_resolved)
        except OSError:
            result = None
        checked[file] = result
        return result

    items = []
    for spec in catalog["items"]:
        if not isinstance(spec, dict):
            continue
        spec_id = spec.get("id")
        if not isinstance(spec_id, str) or not spec_id:
            continue
        rel_paths = [spec.get(key) for key in ("path", "preview_path", "license_path")]
        if any(not isinstance(rel, str) or not rel or "\x00" in rel for rel in rel_paths):
            continue
        raw_files = [base / rel for rel in rel_paths]
        validated = [_validated(file) for file in raw_files]
        if any(entry is None for entry in validated):
            continue
        source = raw_files[0]
        st, source_resolved = validated[0]  # type: ignore[misc]
        try:
            actual_size, digest = _cached_file_sha256_and_size(source, st, source_resolved)
        except OSError:
            continue
        items.append({
            **spec,
            "size": actual_size,
            "sha256": digest,
            "preview_url": f"/api/v1/vendor-assets/{spec_id}/preview",
        })
    _flush_vendor_disk_cache()
    return {"items": items, "count": len(items)}


def _vendor_catalog(base: Path) -> dict[str, Any]:
    if not base.is_dir() or _is_link_or_junction(base):
        return {"items": []}
    base_resolved = base.resolve()
    catalog_path = base / "catalog.json"
    if _is_link_or_junction(catalog_path) or not catalog_path.is_file():
        return {"items": []}
    try:
        if not catalog_path.resolve().is_relative_to(base_resolved):
            return {"items": []}
    except OSError:
        return {"items": []}
    flags = base / "flag-icons" / "catalog.json"
    cat_sig = _safe_stat_signature(catalog_path)
    flags_sig = _safe_stat_signature(flags) if flags.is_file() and not _is_link_or_junction(flags) else (-1, -1)
    cache_key = (base_resolved, cat_sig, flags_sig)
    with VENDOR_CACHE_LOCK:
        cached = _VENDOR_CATALOG_CACHE.get(cache_key)
        if cached is not None:
            return {"items": [{**item, "tags": list(item["tags"])} if isinstance(item.get("tags"), list) else dict(item) for item in cached]}
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {"items": []}
    if not isinstance(catalog, dict) or not isinstance(catalog.get("items"), list):
        return {"items": []}
    built: list[dict[str, Any]] = [dict(item) for item in catalog["items"] if isinstance(item, dict)]
    if flags.is_file() and not _is_link_or_junction(flags) and not _is_link_or_junction(flags.parent):
        try:
            flags_valid = flags.resolve().is_relative_to(base_resolved)
            flags_obj = json.loads(flags.read_text(encoding="utf-8")) if flags_valid else {}
        except (OSError, json.JSONDecodeError, ValueError):
            flags_obj = {}
        flag_items = flags_obj.get("items", []) if isinstance(flags_obj, dict) else []
        if isinstance(flag_items, list):
            for item in flag_items:
                if not isinstance(item, dict):
                    continue
                iso2 = str(item.get("iso_a2", "")).lower()
                rel_flag_path = item.get("path")
                src_url = item.get("source_url")
                if not re.fullmatch(r"[a-z]{2}", iso2) or not isinstance(rel_flag_path, str) or not isinstance(src_url, str):
                    continue
                path = "flag-icons/" + rel_flag_path
                built.append({
                    "id": f"flag_{iso2}",
                    "name": f"Cờ {item.get('name_vi') or item.get('name') or iso2.upper()}",
                    "kind": "flag", "style": "vector_country_flag",
                    "tags": ["flag", iso2.upper(), str(item.get("iso_a3") or ""), "MIT"],
                    "path": path, "preview_path": path,
                    "source_url": src_url, "license": "MIT",
                    "license_path": "flag-icons/LICENSE", "render_ready": True,
                    "documentary_fit": "high",
                })
    with VENDOR_CACHE_LOCK:
        if len(_VENDOR_CATALOG_CACHE) >= 4:
            _VENDOR_CATALOG_CACHE.clear()
        _VENDOR_CATALOG_CACHE[cache_key] = built
    return {"items": [{**item, "tags": list(item["tags"])} if isinstance(item.get("tags"), list) else dict(item) for item in built]}


@app.get("/api/v1/vendor-assets/{asset_id}/preview")
def preview_vendor_asset(asset_id: str):
    if not re.fullmatch(r"[a-z0-9_]{3,80}", asset_id):
        raise HTTPException(404, "unknown vendor asset")
    base = ROOT / "assets" / "vendor"
    catalog = _vendor_catalog(base)
    spec = next((item for item in catalog["items"] if item.get("id") == asset_id), None)
    if not spec:
        raise HTTPException(404, "unknown vendor asset")
    preview_rel = spec.get("preview_path")
    if not isinstance(preview_rel, str) or not preview_rel or "\x00" in preview_rel:
        raise HTTPException(404, "vendor preview missing")
    preview_raw = base / preview_rel
    try:
        preview = preview_raw.resolve()
        if _is_link_or_junction(preview_raw) or not preview.is_relative_to(base.resolve()) or not preview.is_file():
            raise HTTPException(404, "vendor preview missing")
    except OSError as exc:
        raise HTTPException(404, "vendor preview missing") from exc
    return FileResponse(preview)


def _is_job_cancelled(job_id: str) -> bool:
    with db() as connection:
        row = connection.execute("SELECT cancel_requested, status FROM jobs WHERE id=?", (job_id,)).fetchone()
    return bool(row and (row["cancel_requested"] or row["status"] == "CANCELLED"))


def _terminate_process_tree(process: subprocess.Popen | None, *, expected_birth: str | None = None) -> bool:
    """Terminate a job subprocess and any spawned Chromium/Node/FFmpeg children."""
    if process is None or process.poll() is not None:
        return True
    stale_job = None
    with PROCESS_LOCK:
        birth_from_map, stale_job = _tracked_birth_for_proc_locked(process)
        tracked_birth = expected_birth or birth_from_map
    if stale_job is not None:
        _win32_close_handle(stale_job)
    if not tracked_birth and os.name == "nt":
        tracked_birth = _win32_handle_birth_token(getattr(process, "_handle", None))
    if os.name == "nt":
        if tracked_birth:
            live_birth = _win32_process_birth_token(process.pid)
            if live_birth is None:
                try:
                    process.wait(timeout=0.5)
                except (subprocess.TimeoutExpired, OSError):
                    pass
                return process.poll() is not None
            if live_birth != tracked_birth:
                return False
        require_birth = bool(tracked_birth or (isinstance(_REAL_POPEN, type) and isinstance(process, _REAL_POPEN)))
        tree_dead = _win32_terminate_tree(process.pid, tracked_birth, require_birth=require_birth)
        if not tree_dead and require_birth and not tracked_birth:
            return process.poll() is not None
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass
            try:
                process.wait(timeout=1.5)
            except (subprocess.TimeoutExpired, OSError):
                pass
        return bool(tree_dead and process.poll() is not None)
    if tracked_birth and tracked_birth not in {"0", "nt-live", "posix-live"}:
        live_birth = _process_birth_token(process.pid)
        if live_birth is None:
            try:
                process.wait(timeout=0.5)
            except (subprocess.TimeoutExpired, OSError):
                pass
            return process.poll() is not None
        if live_birth != tracked_birth:
            return False
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except OSError:
        try:
            process.terminate()
        except OSError:
            return process.poll() is not None
    try:
        process.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
        try:
            os.killpg(process.pid, sigkill)
        except OSError:
            try:
                process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=1.5)
        except (subprocess.TimeoutExpired, OSError):
            pass
    return process.poll() is not None


def _run_job_subprocess(
    job_id: str,
    command: list[str],
    env: dict[str, str],
    popen_extra: dict[str, Any],
    log: Any,
    on_line: Callable[[str], None] | None = None,
) -> int:
    """Run one job subprocess, track its PID, and enforce tree kill on cancel."""
    if _is_job_cancelled(job_id):
        return -1
    proc = subprocess.Popen(
        command,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        **popen_extra,
    )
    try:
        _track_process(job_id, proc)
        _set_job_child_pid(job_id, proc.pid)
        if _is_job_cancelled(job_id):
            _terminate_process_tree(proc)
        assert proc.stdout
        for line in proc.stdout:
            log.write(line)
            log.flush()
            if on_line:
                on_line(line)
        return proc.wait()
    except BaseException:
        if proc.poll() is None:
            _terminate_process_tree(proc)
        raise
    finally:
        if proc.stdout:
            try:
                proc.stdout.close()
            except OSError:
                pass


def update_job(job_id: str, **values: Any) -> None:
    values["updated_at"] = now()
    allow_cancelled = values.get("status") == "CANCELLED" or "cancel_requested" in values
    where = "id=?" if allow_cancelled else "id=? AND cancel_requested=0"
    with db() as connection:
        fields = ",".join(f"{key}=?" for key in values)
        connection.execute(f"UPDATE jobs SET {fields} WHERE {where}", (*values.values(), job_id))


def engine_progress(line: str) -> dict[str, Any] | None:
    """Translate stable engine progress records into UI job fields."""
    match = re.search(r"AI_STAGE\s+([A-Z_]+)\s+([A-Z_]+)", line)
    if match:
        stage, _status = match.groups()
        labels = {
            "SCRIPT_INPUT": "Đang kiểm tra kịch bản",
            "GEMINI_ANALYSIS": "Gemini đang phân tích và đạo diễn",
            "RESEARCH": "Đang nghiên cứu và xác minh thông tin",
            "ASSET_CRAWL": "Đang tìm tài nguyên có nguồn",
            "ASSET_VERIFICATION": "Đang xác minh license và chất lượng asset",
            "VOICEOVER": "VieNeu-TTS đang tạo và khóa voiceover",
            "CREATIVE_DIRECTION": "Đang khóa creative direction",
            "EDITING_PLAN": "Đang lập kế hoạch edit",
            "ANIMATION_COMPILER": "Đang biên dịch animation events",
            "MAP_RENDERING": "Đang dựng raster vệ tinh có provenance",
            "MOTION_GRAPHICS": "Đang dựng motion graphics và typography",
            "SOUND_DESIGN": "Đang thiết kế và đồng bộ âm thanh",
            "PREVIEW_RENDER": "Đang render preview AI",
            "AI_REVIEW": "Gemini Vision đang review MP4 thật",
            "FINAL_EXPORT": "Đang xuất video cuối",
        }
        return {"stage": stage, "message": labels.get(stage, stage.replace("_", " ").title())}
    match = re.search(r"NC_RENDER_START\s+(\d+)", line)
    if match:
        total = int(match.group(1))
        return {
            "stage": "MOTION_GRAPHICS", "progress_current": 0, "progress_total": total,
            "message": f"Editor Nhiều Chuyện đang dựng canvas & ảnh crawl: 0/{total}",
        }
    match = re.search(r"NC_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "MOTION_GRAPHICS", "progress_current": current, "progress_total": total,
            "message": f"Editor Nhiều Chuyện đang dựng canvas & ảnh crawl: {current}/{total}",
        }
    match = re.search(r"MAP_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "MAP_RENDER", "progress_current": current, "progress_total": total,
            "message": f"Đang render satellite map: {current}/{total} khung hình",
        }
    match = re.search(r"EARTH_CACHE_HIT\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "CINEMATIC_EARTH", "progress_current": current, "progress_total": total,
            "message": f"EARTH_CACHE_HIT · tái sử dụng {current}/{total} frame địa cầu đã cache",
        }
    match = re.search(r"EARTH_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "CINEMATIC_EARTH", "progress_current": current,
            "progress_total": total,
            "message": f"Cesium + NASA đang dựng địa cầu và camera: {current}/{total}",
        }
    match = re.search(r"EDIT_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "EDITORIAL", "progress_current": current, "progress_total": total,
            "message": f"Đang dựng chuyển cảnh: {current}/{total} khung hình",
        }
    match = re.search(r"ENCODE_START\s+(\d+)", line)
    if match:
        total = int(match.group(1))
        return {
            "stage": "VIDEO_ENCODE", "progress_current": 0, "progress_total": total,
            "message": "Đang mã hóa H.264 + AAC",
        }
    match = re.fullmatch(r"frame=(\d+)\s*", line)
    if match:
        current = int(match.group(1))
        return {
            "stage": "VIDEO_ENCODE", "progress_current": current,
            "message": f"Đang mã hóa video: frame {current}",
        }
    match = re.search(r"TTS_SHOT(?:_START)?\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        done = not line.startswith("TTS_SHOT_START")
        return {
            "stage": "VOICE_SYNTHESIS", "progress_current": current - (0 if done else 1),
            "progress_total": total,
            "message": f"VieNeu-TTS: {'đã tạo' if done else 'đang tạo'} shot {current}/{total}",
        }
    # Compatibility for jobs started by an older Blender renderer. New map
    # jobs never emit this record, but the queue can still display old logs.
    match = re.search(r"FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "LEGACY_RENDER", "progress_current": current, "progress_total": total,
            "message": f"Legacy render: {current}/{total} khung hình",
        }
    return None


def _latest_preset_output(project_id: str, preset: str) -> Path | None:
    videos = _iter_rendered_mp4s(project_folder(project_id), suffix_filter=f"_{preset}.mp4")
    return videos[0] if videos else None


def _set_job_child_pid(job_id: str, child_pid: int | None) -> None:
    resolved_birth = None
    stale_job = None
    if child_pid:
        with PROCESS_LOCK:
            tracked = PROCESSES.get(job_id)
            if tracked is not None and getattr(tracked, "pid", None) == child_pid:
                resolved_birth, stale_job = _tracked_birth_for_proc_locked(tracked)
        if stale_job is not None:
            _win32_close_handle(stale_job)
        if not resolved_birth:
            resolved_birth = _process_birth_token(child_pid)
    stamp = now()
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "UPDATE jobs SET owner_pid=?,updated_at=? WHERE id=? AND cancel_requested=0",
            (child_pid or os.getpid(), stamp, job_id),
        )
        connection.execute(
            "INSERT OR REPLACE INTO job_runtime(job_id, owner_instance, child_pid, child_birth) VALUES(?,?,?,?)",
            (job_id, BACKEND_INSTANCE_ID, child_pid, resolved_birth),
        )


def run_job(job_id: str, project_id: str, kind: str, preset: str | None = None, profile: str | None = None) -> None:
    rendered_path: str | None = None
    saw_key_required = False
    try:
        folder = project_folder(project_id)
        fetch_project(project_id)
        log_path = folder / "logs" / f"studio_job_{job_id}.log"
        audit_only = kind == "ANALYZE"
        ai_direct = kind == "AI_DIRECT"
        vebay18_run = kind == "VEBAY18_RUN"
        preview_540p = kind == "PREVIEW_540P"
        run_profile = (profile or "B").upper() if vebay18_run else None
        enable_3d_opt = False
        try:
            with db() as connection:
                opt_row = connection.execute(
                    "SELECT enable_3d FROM job_options WHERE job_id=?",
                    (job_id,),
                ).fetchone()
                if opt_row is not None:
                    enable_3d_opt = bool(opt_row["enable_3d"])
        except sqlite3.Error:
            enable_3d_opt = False
        # Every video job uses the same Cesium/NASA production renderer. The
        # script and sourced map_data own the edit; no generative director runs.
        ai_production = kind in {
            "AI_PRODUCTION", "AI_PRODUCTION_PREVIEW", "PREVIEW_540P", "SHOT_PREVIEW",
            "DRAFT", "PRODUCTION", "BENCHMARK_PRESET",
        }
        ai_preview = kind in {"AI_PRODUCTION_PREVIEW", "PREVIEW_540P", "SHOT_PREVIEW", "DRAFT"}
        voice_only = kind == "VOICE_GENERATE"
        cfg_preset = ""
        if ai_production and not preset:
            ep_cfg = _read_json_safe(folder / "episode_config.json") or {}
            cfg_preset = str(ep_cfg.get("preset") or "").strip()
        effective_preset = (preset or cfg_preset or "vebay_signature") if ai_production else preset
        effective_3d = bool((enable_3d_opt or effective_preset == "vebay_v23_3d") and effective_preset not in {"editor_nhieuchuyen", "vebay_signature"})
        run_benchmark = bool(effective_preset) and ai_production and not ai_preview and effective_preset not in {"vebay_v23_3d", "editor_nhieuchuyen", "vebay_signature"}
        if ai_direct:
            update_job(job_id, status="FAILED", stage="BLOCKED",
                       message="AI Director đã tắt; dùng script.md và map_data.json", returncode=1)
            return
        elif vebay18_run and run_profile:
            command = [sys.executable, "-u", str(ROOT / "build_episode.py"),
                       "--episode", project_id, "--profile", run_profile]
        elif preview_540p:
            command = [sys.executable, "-u", str(ROOT / "build_episode.py"),
                       "--episode", project_id, "--profile", "B"]
            if effective_preset:
                command.extend(["--preset", effective_preset])
            if effective_3d:
                command.append("--enable-3d")
        elif ai_production:
            command = [sys.executable, "-u", str(ROOT / "build_episode.py"),
                       "--episode", project_id]
            if ai_preview:
                command.append("--preview")
            if effective_preset:
                command.extend(["--preset", effective_preset])
            if effective_3d and effective_preset not in {"vebay_v23_3d", "editor_nhieuchuyen", "vebay_signature"}:
                command.append("--enable-3d")
        elif voice_only:
            command = [sys.executable, "-u", "-m", "engine.vieneu_provider", str(folder), "--force"]
        else:
            command = [sys.executable, "-u", str(ROOT / "build_episode.py"), "--episode", project_id]
            if audit_only: command.append("--audit")
        if not voice_only and (folder / "script.md").is_file() and not _is_link_or_junction(folder / "script.md"):
            try:
                raw_md = (folder / "script.md").read_text(encoding="utf-8")
                pf = validate_script_preflight(folder, raw_md, root=ROOT, auto_fix=False)
                cues = (pf.get("summary") or {}).get("sfx_cues") or []
                ensure_sfx_library(ROOT)
                if cues:
                    stage_script_sfx(folder, ROOT, cues)
            except Exception:
                pass
        env = os.environ.copy()
        cpu_count = os.cpu_count() or 4
        env.setdefault("VEBAY_EARTH_WORKERS", str(min(4, max(2, cpu_count // 3))))
        env.setdefault("OMP_NUM_THREADS", str(max(2, min(8, cpu_count // 2))))
        portable = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"
        if portable.is_file() and not env.get("BLENDER_PATH"): env["BLENDER_PATH"] = str(portable)
        if _is_job_cancelled(job_id):
            return
        update_job(
            job_id, status="RUNNING",
            stage="AI_DIRECTOR" if ai_direct else ("SCRIPT_INPUT" if ai_production else ("VOICE_SYNTHESIS" if voice_only else "SCRIPT_VALIDATION")),
            message=(f"Đang dựng theo chuẩn nhịp VEBAY ({effective_preset})" if effective_preset else "Dựng theo script.md và dữ liệu bản đồ đã kiểm chứng") if ai_production else ("VieNeu-TTS đang tạo WAV thật cho từng shot" if voice_only else "Đang biên dịch và kiểm tra script"),
        )
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        popen_extra: dict[str, Any] = {"creationflags": creationflags}
        if os.name != "nt":
            popen_extra["start_new_session"] = True

        def _handle_engine_line(line: str) -> None:
            nonlocal rendered_path, saw_key_required
            if "OPENROUTER_KEY_REQUIRED" in line or "GEMINI_KEY_REQUIRED" in line:
                saw_key_required = True
            progress = engine_progress(line)
            if progress:
                update_job(job_id, **progress)
            elif line.startswith("GEMINI_DIRECTOR_COMPLETE"):
                update_job(job_id, stage="GEMINI_COMPLETE", message="Gemini plan đã qua schema; bắt đầu research")
            elif line.startswith("RESEARCH_COMPLETE"):
                update_job(job_id, stage="RESEARCH_COMPLETE", message="Research report và assets đã được khóa")
            elif line.startswith("VOICE_SYNTHESIS"):
                update_job(job_id, stage="VOICE_SYNTHESIS", message="VieNeu-TTS đang tạo giọng thật")
            elif line.startswith("Rendered:"):
                rendered_path = line.partition("Rendered:")[2].strip()
                update_job(job_id, stage="ENCODE_COMPLETE", message="Đã mã hóa video và âm thanh")

        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8") as log:
            update_job(job_id, stage="SCRIPT_INPUT" if ai_production else ("VOICE_SYNTHESIS" if voice_only else "ENGINE_RUNNING"), message=f"Đang render chuẩn nhịp VEBAY ({effective_preset})" if effective_preset else ("Đang dựng theo kịch bản" if ai_production else ("VieNeu-TTS đang xử lý" if voice_only else "Universal Engine đang xử lý; xem log realtime")))
            returncode = _run_job_subprocess(job_id, command, env, popen_extra, log, on_line=_handle_engine_line)

            if returncode == 0 and vebay18_run and run_profile and not _is_job_cancelled(job_id):
                qa_cmd = [
                    sys.executable, "-u", str(ROOT / "tools" / "vebay18_benchmark.py"),
                    "--episode", project_id, "--profile", run_profile,
                ]
                update_job(job_id, stage="BENCHMARK_QA", message=f"Đang đánh giá VEBAY 18.0 Profile {run_profile}")
                returncode = _run_job_subprocess(job_id, qa_cmd, env, popen_extra, log, on_line=_handle_engine_line)

            if returncode == 0 and run_benchmark and effective_preset and not _is_job_cancelled(job_id):
                mp4 = Path(rendered_path) if rendered_path and Path(rendered_path).is_file() else _latest_preset_output(project_id, effective_preset)
                if not mp4 or not mp4.is_file():
                    raise FileNotFoundError(f"missing rendered MP4 for preset {effective_preset}")
                bench_dir = folder / "reports" / "benchmarks" / effective_preset
                bench_cmd = [
                    sys.executable, "-u", str(ROOT / "tools" / "benchmark_comparator.py"),
                    str(mp4),
                    "--plan", str(bench_dir / "shot_edit_plan.json"),
                    "--preset", str(ROOT / "presets" / f"{effective_preset}.json"),
                    "--rubric", str(ROOT / "benchmark_rubric.json"),
                    "--frames-dir", str(folder / "renders" / f"benchmark_frames_{effective_preset}"),
                    "--contact-sheet", str(bench_dir / "contact_sheet.png"),
                    "--output", str(bench_dir / "benchmark_report.json"),
                ]
                update_job(job_id, stage="BENCHMARK_QA", message=f"Đang chấm điểm benchmark 100 điểm cho chuẩn VEBAY ({effective_preset})")
                returncode = _run_job_subprocess(job_id, bench_cmd, env, popen_extra, log, on_line=_handle_engine_line)

        if vebay18_run and run_profile == "A":
            output = _media_url(project_id, folder.resolve(), folder / "reports" / "storyboard_contact_sheet.png")
        elif rendered_path and Path(rendered_path).is_file():
            output = _media_url(project_id, folder.resolve(), Path(rendered_path))
        elif effective_preset:
            preset_video = _latest_preset_output(project_id, effective_preset)
            output = _media_url(project_id, folder.resolve(), preset_video) if preset_video else latest_output(project_id)
        else:
            output = latest_output(project_id)
        if _is_job_cancelled(job_id):
            update_job(job_id, status="CANCELLED", stage="CANCELLED", message="Đã dừng job theo yêu cầu", output_path=output, returncode=returncode)
            return
        if returncode == 0:
            if ai_production or vebay18_run:
                try:
                    from tools.disk_guard import cleanup_episode_temp

                    renders_dir = folder / "renders"
                    kept_mp4s = (
                        {p.name for p in renders_dir.glob("*.mp4") if not p.name.endswith(".tmp.mp4")}
                        if renders_dir.is_dir()
                        else set()
                    )
                    if rendered_path and Path(rendered_path).is_file():
                        kept_mp4s.add(Path(rendered_path).name)
                    cleanup_episode_temp(
                        folder,
                        keep_earth_cache=False,
                        keep_mp4_names=kept_mp4s,
                        purge_drafts=False,
                    )
                except Exception:
                    pass
            if vebay18_run and run_profile:
                qa_file = folder / "reports" / f"vebay18_qa_report_{run_profile}.json"
                if not qa_file.is_file():
                    qa_file = folder / "reports" / "vebay18_qa_report.json"
                if qa_file.is_file():
                    rep = json.loads(qa_file.read_text(encoding="utf-8"))
                    score_txt = f"{rep['total_score']}/100 " if rep.get("total_score") is not None else ""
                    message = f"Profile {run_profile}: {score_txt}{rep.get('status', 'OK')}"
                else:
                    message = f"VEBAY 18.0 Profile {run_profile} hoàn tất"
            elif run_benchmark and effective_preset:
                report_file = folder / "reports" / "benchmarks" / effective_preset / "benchmark_report.json"
                if report_file.is_file():
                    rep = json.loads(report_file.read_text(encoding="utf-8"))
                    message = f"Preset {effective_preset}: {rep.get('total_score', 0):.1f}/100 {rep.get('status', 'PASS')}"
                else:
                    message = f"Preset {effective_preset} hoàn tất"
            else:
                message = "Video theo kịch bản đã render và kiểm tra media" if ai_production else ("Đã tạo WAV VieNeu-TTS thật" if voice_only else ("Kiểm tra engine hoàn tất" if audit_only else "Render hoàn tất"))
            if (
                ai_production
                and effective_preset in {"vebay_signature", "editor_nhieuchuyen"}
                and rendered_path
                and Path(rendered_path).is_file()
                and Path(rendered_path).stat().st_size > 16_384
            ):
                try:
                    from tools.generate_thumbnail_v2 import generate_thumbnail_v2
                    from tools.qa_release_gate import run_post_render_qa_gate

                    vid_p = Path(rendered_path)
                    thumb_m = generate_thumbnail_v2(folder, also_png=(not ai_preview))
                    gate_mode = "preview" if (preview_540p or ai_preview) else "production"
                    rep = run_post_render_qa_gate(folder, vid_p, thumb_m, mode=gate_mode, strict_lra=False)
                    message = f"{message} · V23.5 QA {rep['status']}"
                except Exception:
                    pass
            update_job(job_id, status="SUCCESS", stage="COMPLETE", message=message, output_path=output, returncode=0)
            with db() as connection:
                status = "AI_DIRECTED" if ai_direct else ("RENDERED" if ai_production else ("VOICE_READY" if voice_only else ("ANALYZED" if audit_only else "RENDERED")))
                connection.execute("UPDATE projects SET status=?,updated_at=? WHERE id=?", (status, now(), project_id))
        else:
            tail = _read_text_tail(log_path, 1200)
            if saw_key_required or "OPENROUTER_KEY_REQUIRED" in tail or "GEMINI_KEY_REQUIRED" in tail:
                message = (
                    "OPENROUTER_KEY_REQUIRED: các model miễn phí OpenRouter đã thất bại, "
                    "hết quota hoặc tạm không khả dụng. Nhập OpenRouter API key mới trong "
                    "toolbox rồi chạy lại; không dùng renderer fallback."
                )
            elif run_benchmark and preset and (folder / "reports" / "benchmarks" / preset / "benchmark_report.json").is_file():
                rep = json.loads((folder / "reports" / "benchmarks" / preset / "benchmark_report.json").read_text(encoding="utf-8"))
                message = f"Preset {preset}: {rep.get('total_score', 0):.1f}/100 {rep.get('status', 'FAIL')}"
            else:
                message = tail or f"Engine thoát với mã {returncode}"
            update_job(job_id, status="FAILED", stage="BLOCKED", message=message,
                       output_path=output, returncode=returncode)
    except Exception as exc:
        update_job(job_id, status="FAILED", stage="ERROR", message=str(exc), returncode=-1)
    finally:
        keep_tracking = False
        with PROCESS_LOCK:
            proc = PROCESSES.get(job_id)
        if proc is not None and proc.poll() is None:
            if not _terminate_process_tree(proc):
                keep_tracking = proc.poll() is None
        if not keep_tracking:
            _untrack_process(job_id, proc)
            with db() as connection:
                connection.execute(
                    "DELETE FROM job_runtime WHERE job_id=? "
                    "AND NOT EXISTS (SELECT 1 FROM jobs WHERE id=job_runtime.job_id AND stage='ORPHAN_CLEANUP_FAILED')",
                    (job_id,),
                )


_AI_PRODUCTION_KINDS = {
    "AI_PRODUCTION", "AI_PRODUCTION_PREVIEW", "PREVIEW_540P", "SHOT_PREVIEW",
    "DRAFT", "PRODUCTION", "BENCHMARK_PRESET",
}


def _enrich_job_dict(row: sqlite3.Row | dict[str, Any], *, log_chars: int = 1200) -> dict[str, Any]:
    item = dict(row)
    item["log_tail"] = _read_text_tail(Path(item["log_path"]), log_chars)
    item["output_url"] = item.pop("output_path")
    item.setdefault("preset", None)
    item.setdefault("profile", None)
    item["enable_3d"] = bool(item.get("enable_3d", 0))
    item["can_resume"] = bool(
        item["status"] in {"FAILED", "INTERRUPTED", "CANCELLED"}
        and item.get("stage") != "ORPHAN_CLEANUP_FAILED"
        and item.get("kind") != "AI_DIRECT"
    )
    return item


def _infer_preset_for_resume(project_id: str, kind: str, log_path_str: str | None) -> str | None:
    if kind not in _AI_PRODUCTION_KINDS:
        return None
    if log_path_str:
        tail = _read_text_tail(Path(log_path_str), 4000)
        match = re.search(r"(?:--preset|Preset|nhịp VEBAY \()(vebay_v23_3d|vebay_signature|editor_nhieuchuyen|vebay_master|geoglobe|varykhampha|mapmath)", tail)
        if match:
            return match.group(1)
    try:
        timeline_path = project_folder(project_id) / "episode_timeline.json"
        if timeline_path.is_file() and not _is_link_or_junction(timeline_path):
            raw = json.loads(timeline_path.read_text(encoding="utf-8"))
            preset_val = raw.get("preset") if isinstance(raw, dict) else None
            if preset_val in {"vebay_v23_3d", "vebay_signature", "editor_nhieuchuyen", "vebay_master", "geoglobe", "varykhampha", "mapmath"}:
                return preset_val
    except (OSError, ValueError, TypeError):
        pass
    return "vebay_master"


def _enqueue_job(
    project_id: str,
    kind: str,
    preset: str | None,
    profile: str | None,
    *,
    enable_3d: bool = False,
    initial_message: str = "Đã đưa vào hàng đợi",
) -> dict[str, Any]:
    fetch_project(project_id)
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        busy = connection.execute("SELECT id FROM jobs WHERE project_id=? AND status IN ('PENDING','RUNNING')", (project_id,)).fetchone()
        if busy:
            raise HTTPException(409, f"Project đang có job {busy['id']}")
        orphan_rows = connection.execute(
            "SELECT r.job_id, r.child_pid, r.child_birth FROM job_runtime r "
            "JOIN jobs j ON j.id = r.job_id WHERE j.project_id=?",
            (project_id,),
        ).fetchall()
        for row in orphan_rows:
            cpid = row["child_pid"]
            cbirth = row["child_birth"]
            if cpid and int(cpid) > 0 and _is_process_alive(int(cpid)):
                if not cbirth or cbirth in {"0", "nt-live", "posix-live"} or _process_birth_token(int(cpid)) == cbirth:
                    raise HTTPException(409, f"Project còn tiến trình cũ của job {row['job_id']} đang chạy (PID {cpid})")
            connection.execute("DELETE FROM job_runtime WHERE job_id=?", (row["job_id"],))
        job_id = uuid.uuid4().hex[:12]
        log_path = project_folder(project_id) / "logs" / f"studio_job_{job_id}.log"
        stamp = now()
        try:
            connection.execute(
                "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (job_id, project_id, kind, "PENDING", "QUEUED", initial_message, None, None, None, str(log_path), None, 0, stamp, stamp, os.getpid()),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Project đang có job khác đang chạy") from exc
        connection.execute(
            "INSERT OR REPLACE INTO job_options(job_id, preset, profile, enable_3d) VALUES(?,?,?,?)",
            (job_id, preset, profile, 1 if enable_3d else 0),
        )
        connection.execute(
            "INSERT OR REPLACE INTO job_runtime(job_id, owner_instance, child_pid, child_birth) VALUES(?,?,?,?)",
            (job_id, BACKEND_INSTANCE_ID, None, None),
        )
    threading.Thread(target=run_job, args=(job_id, project_id, kind, preset, profile), daemon=True).start()
    return get_job(job_id)


@app.post("/api/v1/jobs", status_code=202)
def create_job(payload: JobCreate):
    return _enqueue_job(
        payload.project_id,
        payload.kind,
        payload.preset,
        payload.profile,
        enable_3d=bool(payload.enable_3d),
    )


@app.post("/api/v1/jobs/{job_id}/resume", status_code=202)
def resume_job(job_id: str):
    with db() as connection:
        row = connection.execute(
            "SELECT j.*, o.preset, o.profile, COALESCE(o.enable_3d, 0) AS enable_3d FROM jobs j LEFT JOIN job_options o ON o.job_id = j.id WHERE j.id=?",
            (job_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy job")
    if row["status"] in {"PENDING", "RUNNING"}:
        raise HTTPException(409, "Job đang chạy")
    if row["stage"] == "ORPHAN_CLEANUP_FAILED":
        raise HTTPException(409, "Tiến trình cũ chưa dừng hẳn; vui lòng kiểm tra trước khi chạy tiếp")
    if row["kind"] == "AI_DIRECT":
        raise HTTPException(400, "Loại job AI_DIRECT đã tắt; không hỗ trợ chạy tiếp")
    if row["status"] not in {"FAILED", "INTERRUPTED", "CANCELLED"}:
        raise HTTPException(409, f"Chỉ chạy tiếp được job FAILED/INTERRUPTED/CANCELLED (trạng thái hiện tại: {row['status']})")
    project_id = str(row["project_id"])
    kind = str(row["kind"])
    preset = row["preset"] or _infer_preset_for_resume(project_id, kind, row["log_path"])
    profile = row["profile"]
    cached_count = 0
    try:
        folder = project_folder(project_id)
        renders_dir = folder / "renders"
        cache_dir = renders_dir / "cinematic_earth_frames"
        if (
            not _is_link_or_junction(folder)
            and not _is_link_or_junction(renders_dir)
            and cache_dir.is_dir()
            and not _is_link_or_junction(cache_dir)
            and cache_dir.resolve().is_relative_to(folder.resolve())
        ):
            cached_count = sum(
                1 for item in cache_dir.glob("frame_*.png")
                if not _is_link_or_junction(item) and item.is_file()
            )
    except OSError:
        cached_count = 0
    msg = (
        f"Chạy tiếp từ job {job_id} ({cached_count} frame 3D trong cache)"
        if cached_count > 0
        else f"Chạy tiếp từ job {job_id}"
    )
    return _enqueue_job(
        project_id,
        kind,
        preset,
        profile,
        enable_3d=bool(row["enable_3d"]),
        initial_message=msg,
    )


@app.get("/api/v1/jobs")
def list_jobs(project_id: str | None = None, limit: int = Query(50, ge=1, le=200)):
    query, params = "SELECT j.*, o.preset, o.profile, COALESCE(o.enable_3d, 0) AS enable_3d FROM jobs j LEFT JOIN job_options o ON o.job_id = j.id", []
    if project_id:
        query += " WHERE j.project_id=?"
        params.append(project_id)
    query += " ORDER BY j.created_at DESC LIMIT ?"
    params.append(limit)
    with db() as connection:
        rows = connection.execute(query, params).fetchall()
    return {"items": [_enrich_job_dict(row, log_chars=1200) for row in rows]}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str):
    with db() as connection:
        row = connection.execute(
            "SELECT j.*, o.preset, o.profile, COALESCE(o.enable_3d, 0) AS enable_3d FROM jobs j LEFT JOIN job_options o ON o.job_id = j.id WHERE j.id=?",
            (job_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy job")
    return _enrich_job_dict(row, log_chars=5000)


@app.post("/api/v1/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            "UPDATE jobs SET cancel_requested=1,message='Đang dừng tiến trình job',updated_at=? "
            "WHERE id=? AND status IN ('PENDING','RUNNING')",
            (now(), job_id),
        )
        if cursor.rowcount == 0:
            row = connection.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(404, "Không tìm thấy job")
            raise HTTPException(409, "Job không còn chạy")
    with PROCESS_LOCK:
        process = PROCESSES.get(job_id)
    if process is not None:
        killed = _terminate_process_tree(process)
    else:
        with db() as connection:
            rt = connection.execute("SELECT child_pid, child_birth FROM job_runtime WHERE job_id=?", (job_id,)).fetchone()
        killed = _cleanup_runtime_child(rt["child_pid"], rt["child_birth"]) if rt else True
    if not killed:
        with db() as connection:
            connection.execute(
                "UPDATE jobs SET cancel_requested=1,status='FAILED',stage='ORPHAN_CLEANUP_FAILED',"
                "message='Không thể dừng tiến trình con; đang giữ metadata theo dõi',updated_at=? WHERE id=?",
                (now(), job_id),
            )
        raise HTTPException(500, "Không thể dừng tiến trình con; đang giữ metadata theo dõi")
    _untrack_process(job_id, process)
    with db() as connection:
        connection.execute(
            "UPDATE jobs SET cancel_requested=1,status='CANCELLED',stage='CANCELLED',"
            "message='Đã yêu cầu dừng job',updated_at=? "
            "WHERE id=? AND stage!='ORPHAN_CLEANUP_FAILED'",
            (now(), job_id),
        )
        connection.execute("DELETE FROM job_runtime WHERE job_id=?", (job_id,))
    return get_job(job_id)


@app.websocket("/ws/jobs/{job_id}")
async def job_socket(websocket: WebSocket, job_id: str):
    authorized, _ = _extract_valid_auth(websocket.headers, websocket.cookies)
    if not authorized:
        await websocket.close(code=1008)
        return
    await websocket.accept(); previous = None
    try:
        while True:
            try: current = await asyncio.to_thread(get_job, job_id)
            except HTTPException: await websocket.send_json({"error": "job not found"}); return
            encoded = json.dumps(current, ensure_ascii=False, default=str)
            if encoded != previous: await websocket.send_json(current); previous = encoded
            if current["status"] in {"SUCCESS", "FAILED", "CANCELLED", "BLOCKED", "INTERRUPTED"}: return
            await asyncio.sleep(.5)
    except (WebSocketDisconnect, RuntimeError):
        return


@app.get("/api/v1/projects/{project_id}/media/{relative_path:path}")
def project_media(project_id: str, relative_path: str):
    if not relative_path or "\x00" in relative_path:
        raise HTTPException(400, "Đường dẫn media không hợp lệ")
    folder = project_folder(project_id)
    raw_target = folder / relative_path
    try:
        folder_resolved = folder.resolve()
        target = raw_target.resolve()
    except (OSError, ValueError) as exc:
        raise HTTPException(400, "Đường dẫn media không hợp lệ") from exc
    if not target.is_relative_to(folder_resolved) or not target.is_file():
        raise HTTPException(404, "Không tìm thấy media")
    cur = raw_target
    for _ in range(64):
        if _is_link_or_junction(cur):
            raise HTTPException(404, "Không tìm thấy media")
        if cur == folder or cur.parent == cur:
            break
        cur = cur.parent
    if target.suffix.lower() not in {".mp4", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".json", ".blend", ".zip"}:
        raise HTTPException(415, "Không cho phép truy cập loại file này")
    return FileResponse(target, headers={"Cache-Control": "no-store"} if target.suffix.lower() == ".mp4" else None)


@app.post("/api/v1/projects/{project_id}/open-folder")
def open_project_folder(project_id: str):
    fetch_project(project_id)
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy thư mục project")
    if os.name != "nt": raise HTTPException(501, "Chỉ hỗ trợ Windows")
    os.startfile(folder)  # type: ignore[attr-defined]
    return {"opened": True}


QA_RUNS_ROOT = ROOT / "reports" / "qa_runs"
SHOT_ID_RE = re.compile(r"SHOT_\d{2,3}")
ITER_NAME_RE = re.compile(r"iter_\d{2}")
SHOT_PREVIEW_LOCK = threading.Lock()
SHOT_PREVIEW_ACTIVE: dict[tuple[str, str], tuple[str, str, subprocess.Popen | None]] = {}
SHOT_PREVIEW_CANCELLED: set[str] = set()
_PREVIEW_ALLOWED_PACK_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".wav", ".mp4"}


class ShotVoPreviewRequest(BaseModel):
    text: str | None = Field(default=None, max_length=2000)
    expected_revision: str | None = Field(default=None, max_length=128)
    force: bool = False


class QaV23HumanReviewRequest(BaseModel):
    run_id: str = Field(min_length=3, max_length=80)
    iter_name: str = Field(min_length=7, max_length=12)
    expected_video_sha256: str = Field(min_length=64, max_length=64)
    sha_prefix: str = Field(default="", max_length=64)
    status: Literal["pending", "approved", "rejected"] = "pending"
    reviewer: str = Field(default="", max_length=120)
    playback_device: Literal["headphones", "speakers", "phone_speaker", "none"] = "none"
    checklist: dict[str, Literal["pass", "fail", "not_checked"]] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list, max_length=32)
    passphrase: str = Field(default="", max_length=256)
    confirm_passphrase: str = Field(default="", max_length=256)


def _load_qa_v23_tools() -> tuple[Any, Any, Any, Any]:
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from tools import (  # type: ignore[import-not-found]
        aggregate_qa_verdicts as qa_agg,
        qa_v23_common as qa_common,
        record_human_review as qa_human,
        validate_qa_verdict as qa_val,
    )
    return qa_common, qa_val, qa_agg, qa_human


def _validate_shot_id(shot_id: str) -> str:
    if not SHOT_ID_RE.fullmatch(shot_id):
        raise HTTPException(400, f"shot_id không hợp lệ: {shot_id!r}")
    return shot_id


def _script_revision_sha(folder: Path) -> tuple[str, str]:
    script_path = folder / "script.md"
    if _is_link_or_junction(script_path) or not script_path.is_file():
        return "", hashlib.sha256(b"").hexdigest()
    raw = script_path.read_bytes()
    return raw.decode("utf-8", errors="replace"), hashlib.sha256(raw).hexdigest()


def _compute_waveform_peaks(wav_path: Path, bars: int = 72) -> list[float]:
    if _is_link_or_junction(wav_path) or not wav_path.is_file():
        return []
    try:
        with wave.open(str(wav_path), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            nframes = wf.getnframes()
            if ch <= 0 or sw not in (1, 2, 4) or nframes <= 0:
                return []
            raw = wf.readframes(nframes)
    except (wave.Error, EOFError, OSError):
        return []
    import numpy as np

    if sw == 2:
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        arr = np.frombuffer(raw, dtype=np.uint8).astype(np.float32) / 128.0 - 1.0
    if ch > 1:
        usable = (len(arr) // ch) * ch
        if usable == 0:
            return []
        arr = np.mean(arr[:usable].reshape(-1, ch), axis=1)
    if len(arr) == 0:
        return []
    buckets = max(8, min(128, int(bars)))
    edges = np.linspace(0, len(arr), buckets + 1, dtype=int)
    raw_peaks: list[float] = []
    for i in range(buckets):
        seg = arr[edges[i] : edges[i + 1]]
        if len(seg) == 0:
            raw_peaks.append(0.0)
        else:
            rms = float(np.sqrt(np.mean(seg ** 2)))
            pk = float(np.max(np.abs(seg)))
            raw_peaks.append(0.65 * rms + 0.35 * pk)
    top = max(raw_peaks) if raw_peaks else 0.0
    if top <= 1e-6:
        return [0.05] * buckets
    return [round(max(0.04, min(1.0, v / top)), 3) for v in raw_peaks]


def _read_json_safe(path: Path) -> dict[str, Any] | None:
    if _is_link_or_junction(path) or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _shot_preview_key(shot_id: str, text: str, cfg: dict[str, Any]) -> str:
    payload = {
        "shot_id": shot_id,
        "text": text.strip(),
        "mode": cfg.get("mode"),
        "voice_id": cfg.get("voice_id"),
        "speed": cfg.get("speed"),
        "expressive_version": VIENEU_EXPRESSIVE_VERSION,
        "phonetic_engine_version": VIENEU_PHONETIC_VERSION,
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _shot_preview_popen_extra() -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if os.name == "nt":
        extra["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        extra["start_new_session"] = True
    return extra


def _load_parsed_script_shots(folder: Path, script_text: str) -> tuple[float, list[dict[str, Any]]]:
    if script_text.strip():
        try:
            parsed = parse_script(folder)
            fps = float(parsed.get("fps") or 30.0)
            return fps, [dict(s) for s in (parsed.get("shots") or []) if isinstance(s, dict)]
        except Exception:
            fps_m = re.search(r"(?im)^\s*FPS:\s*(\d+)", script_text)
            fps = float(fps_m.group(1)) if fps_m else 30.0
            blocks = list(
                re.finditer(
                    r"(?im)^#{0,3}\s*SHOT[_\s]*0*(\d+)([^\n]*)\n([\s\S]*?)(?=^#{0,3}\s*SHOT[_\s]*0*\d+|\Z)",
                    script_text.replace("\r\n", "\n"),
                )
            )
            if blocks:
                out: list[dict[str, Any]] = []
                cur_t = 0.0
                for idx, m in enumerate(blocks):
                    sid = f"SHOT_{int(m.group(1)):02d}"
                    hdr, body = m.group(2) or "", m.group(3) or ""
                    tm = re.search(r"(\d+):(\d+(?:\.\d+)?)\s*[–\-]\s*(\d+):(\d+(?:\.\d+)?)", hdr)
                    if tm:
                        t0 = int(tm.group(1)) * 60 + float(tm.group(2))
                        t1 = int(tm.group(3)) * 60 + float(tm.group(4))
                    else:
                        t0, t1 = cur_t, cur_t + 4.0
                    cur_t = max(cur_t, t1)
                    vm = re.search(r"(?im)^\s*VOICE:\s*(.*)$", body)
                    sm = re.search(r"(?im)^\s*SFX:\s*(.*)$", body)
                    sfx_raw = [x.strip() for x in (sm.group(1).split(",") if sm else []) if x.strip() and x.strip().lower() != "none"]
                    out.append({
                        "id": sid,
                        "start_frame": round(t0 * fps),
                        "end_frame": round(max(t1, t0 + 0.5) * fps),
                        "voice": (vm.group(1) if vm else "").strip(),
                        "sfx": sfx_raw,
                    })
                return fps, out
    tl = _read_json_safe(folder / "episode_timeline.json") or {}
    fps = float(tl.get("fps") or 30.0)
    return fps, [dict(s) for s in (tl.get("shots") or []) if isinstance(s, dict)]


def _shot_markers_from_sources(
    shot_id: str,
    shot_tl: dict[str, Any] | None,
    fps: float,
    duck_rep: dict[str, Any] | None,
    tts_row: dict[str, Any] | None,
    clause_shock_pauses: list[float],
    sfx_declared: list[str],
) -> dict[str, Any]:
    sf = float((shot_tl or {}).get("start_frame") or 0.0)
    ef = float((shot_tl or {}).get("end_frame") or sf)
    shot_start_s = sf / max(fps, 1.0)
    shot_end_s = ef / max(fps, 1.0)

    phases_out: list[dict[str, Any]] = []
    bd = (shot_tl or {}).get("body_director") or {}
    for ph in bd.get("phases") or []:
        if not isinstance(ph, dict):
            continue
        p0 = max(0.0, round(float(ph.get("start_s", shot_start_s)) - shot_start_s, 3))
        p1 = max(p0, round(float(ph.get("end_s", shot_end_s)) - shot_start_s, 3))
        phases_out.append({
            "role": str(ph.get("role") or "setup"),
            "start_s": p0,
            "end_s": p1,
            "semantic_anchor": str(ph.get("semantic_anchor") or ""),
            "primary_focal": str(ph.get("primary_focal") or ""),
        })

    sfx_markers: list[dict[str, Any]] = []
    duck_intervals: list[dict[str, Any]] = []
    if isinstance(duck_rep, dict):
        for ev in duck_rep.get("cue_alignment") or []:
            if isinstance(ev, dict) and str(ev.get("shot_id") or "") == shot_id:
                rel_t = max(0.0, round(float(ev.get("at_seconds") or 0.0) - shot_start_s, 3))
                sfx_markers.append({
                    "cue": str(ev.get("cue") or ""),
                    "role": str(ev.get("role") or ""),
                    "at_s": rel_t,
                    "semantic_phase": str(ev.get("semantic_phase") or ""),
                    "mean_gr_db": ev.get("mean_gr_db"),
                })
        for iv in duck_rep.get("sfx_overlap_intervals") or []:
            if isinstance(iv, (list, tuple)) and len(iv) == 2:
                s0, s1 = float(iv[0]), float(iv[1])
                lo = max(s0, shot_start_s)
                hi = min(s1, shot_end_s)
                if hi > lo + 0.01:
                    duck_intervals.append({
                        "start_s": round(lo - shot_start_s, 3),
                        "end_s": round(hi - shot_start_s, 3),
                    })
    if not sfx_markers and sfx_declared:
        for idx, cue in enumerate(sfx_declared):
            sfx_markers.append({
                "cue": cue,
                "role": "declared",
                "at_s": round(min(0.6, 0.12 + idx * 0.3), 3),
                "semantic_phase": "",
                "mean_gr_db": None,
            })

    shock_pauses = list((tts_row or {}).get("shock_pauses_sec") or clause_shock_pauses)
    return {
        "phases": phases_out,
        "sfx_cues": sfx_markers,
        "ducking_intervals": duck_intervals,
        "shock_pauses_sec": [round(float(x), 3) for x in shock_pauses],
    }


@app.get("/api/v1/projects/{project_id}/shots/preview-meta")
def get_shots_preview_meta(project_id: str):
    fetch_project(project_id)
    folder = project_folder(project_id)
    script_text, revision = _script_revision_sha(folder)
    preflight = validate_script_preflight(folder, script_text, root=ROOT, auto_fix=False) if script_text.strip() else {"warnings": [], "errors": [], "shots": []}
    fps, parsed_shots = _load_parsed_script_shots(folder, script_text)
    voice_cfg = load_voice_config(folder)
    tl = _read_json_safe(folder / "episode_timeline.json") or {}
    tl_by_id = {str(s.get("id")): s for s in (tl.get("shots") or []) if isinstance(s, dict) and s.get("id")}
    tts_man = _read_json_safe(folder / "audio" / "tts_manifest.json") or {}
    tts_cfg = dict(tts_man.get("config") or {})
    tts_by_id = {str(s.get("shot_id")): s for s in (tts_man.get("shots") or []) if isinstance(s, dict) and s.get("shot_id")}
    duck_rep = _read_json_safe(folder / "reports" / "audio_ducking_report.json")
    prev_man = _read_json_safe(folder / "audio" / "shot_previews" / "manifest.json") or {}
    prev_by_id = dict(prev_man.get("items") or {}) if isinstance(prev_man.get("items"), dict) else {}
    diags_all = list(preflight.get("warnings") or []) + list(preflight.get("errors") or [])

    resolved_pause = resolve_pause_params(None)
    total_shots = max(1, len(parsed_shots))
    shots_out: list[dict[str, Any]] = []
    for idx, sh in enumerate(parsed_shots):
        shot_id = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        voice_text = str(sh.get("voice") or "").strip()
        words = len(re.findall(r"[^\s,.;:!?()\"'\-]+", voice_text)) if voice_text else 0
        shaped = _shape_expressive_narration(voice_text, shot_index=idx, total_shots=total_shots) if voice_text else ""
        clauses = (
            split_expressive_clauses(shaped, shot_index=idx, total_shots=total_shots, pause_params=resolved_pause)
            if shaped
            else []
        )
        clause_shocks = [round(float(c["pause_after_sec"]), 3) for c in clauses if c.get("role") == "pre_shock_setup"]

        slot_sec = round(max(0.0, float(sh.get("end_frame", 0) - sh.get("start_frame", 0)) / max(fps, 1.0)), 3)
        expect_key = _shot_preview_key(shot_id, voice_text, voice_cfg)
        prev_row = prev_by_id.get(shot_id) if isinstance(prev_by_id.get(shot_id), dict) else None
        tts_row = tts_by_id.get(shot_id)

        audio_url: str | None = None
        wav_path: Path | None = None
        audio_source = "missing"
        duration_seconds: float | None = None
        cache_hit = False

        if prev_row and prev_row.get("preview_key") == expect_key:
            cand = folder / "audio" / "shot_previews" / f"{shot_id}_{expect_key}.wav"
            if not _is_link_or_junction(cand) and cand.is_file():
                try:
                    info = vieneu_wav_info(cand)
                    wav_path = cand
                    audio_url = _media_url(project_id, folder, cand)
                    duration_seconds = float(info["duration_seconds"])
                    audio_source = "preview"
                    cache_hit = bool(prev_row.get("cache_hit", True))
                except VieNeuError:
                    wav_path = None

        if wav_path is None and tts_row:
            tts_cfg_match = (
                tts_man.get("expressive_version") == VIENEU_EXPRESSIVE_VERSION
                and tts_cfg.get("mode") == voice_cfg.get("mode")
                and tts_cfg.get("voice_id") == voice_cfg.get("voice_id")
                and float(tts_cfg.get("speed") or 1.0) == float(voice_cfg.get("speed") or 1.0)
                and str(tts_row.get("text") or "").strip() == voice_text
            )
            cand_tts = folder / "audio" / f"{shot_id}.wav"
            if tts_cfg_match and not _is_link_or_junction(cand_tts) and cand_tts.is_file():
                try:
                    info = vieneu_wav_info(cand_tts)
                    wav_path = cand_tts
                    audio_url = _media_url(project_id, folder, cand_tts)
                    duration_seconds = float(info["duration_seconds"])
                    audio_source = "locked_tts"
                    cache_hit = True
                except VieNeuError:
                    wav_path = None

        waveform_peaks = _compute_waveform_peaks(wav_path, 72) if wav_path is not None else []
        shot_diags = [d for d in diags_all if isinstance(d, dict) and str(d.get("shot") or "") == shot_id]
        sfx_list = [str(x) for x in (sh.get("sfx") or []) if isinstance(x, str)]
        markers = _shot_markers_from_sources(
            shot_id,
            tl_by_id.get(shot_id),
            fps,
            duck_rep,
            tts_row,
            clause_shocks,
            sfx_list,
        )
        shots_out.append({
            "shot_id": shot_id,
            "index": idx,
            "voice_text": voice_text,
            "shaped_text": shaped,
            "word_count": words,
            "slot_duration_sec": slot_sec,
            "audio_url": audio_url,
            "audio_source": audio_source,
            "missing_audio": audio_url is None,
            "duration_seconds": duration_seconds,
            "cache_hit": cache_hit,
            "expressive_profile": str((prev_row or tts_row or {}).get("expressive_profile") or ""),
            "waveform_peaks": waveform_peaks,
            "warnings": shot_diags,
            "markers": markers,
        })

    return {
        "project_id": project_id,
        "script_revision": revision,
        "expressive_version": VIENEU_EXPRESSIVE_VERSION,
        "phonetic_engine_version": VIENEU_PHONETIC_VERSION,
        "voice_config": voice_cfg,
        "shots": shots_out,
    }


@app.post("/api/v1/projects/{project_id}/shots/{shot_id}/vo-preview")
def create_shot_vo_preview(project_id: str, shot_id: str, payload: ShotVoPreviewRequest):
    fetch_project(project_id)
    _validate_shot_id(shot_id)
    folder = project_folder(project_id)
    script_text, revision = _script_revision_sha(folder)
    if payload.expected_revision and payload.expected_revision != revision:
        raise HTTPException(409, "Script revision đã thay đổi; hãy lưu/tải lại trước khi tạo preview VO")

    fps, parsed_shots = _load_parsed_script_shots(folder, script_text)
    total_shots = max(1, len(parsed_shots))
    shot_idx = 0
    matched_shot: dict[str, Any] | None = None
    for i, s in enumerate(parsed_shots):
        if str(s.get("id") or "") == shot_id:
            shot_idx = i
            matched_shot = s
            break
    if matched_shot is None and payload.text is None:
        raise HTTPException(404, f"Không tìm thấy {shot_id} trong kịch bản")

    voice_text = (payload.text if payload.text is not None else str((matched_shot or {}).get("voice") or "")).strip()
    if not voice_text:
        raise HTTPException(422, f"{shot_id} chưa có lời thoại VOICE để đọc thử")

    cfg = load_voice_config(folder)
    audio_dir = folder / "audio"
    previews_dir = audio_dir / "shot_previews"
    if _is_link_or_junction(audio_dir) or _is_link_or_junction(previews_dir):
        raise HTTPException(403, "Thư mục audio/shot_previews không hợp lệ")
    previews_dir.mkdir(parents=True, exist_ok=True)
    if not previews_dir.resolve().is_relative_to(folder.resolve()):
        raise HTTPException(403, "Thư mục preview thoát khỏi episode")

    preview_key = _shot_preview_key(shot_id, voice_text, cfg)
    out_wav = previews_dir / f"{shot_id}_{preview_key}.wav"
    if _is_link_or_junction(out_wav):
        raise HTTPException(403, "File preview WAV không hợp lệ")

    tl = _read_json_safe(folder / "episode_timeline.json") or {}
    tl_shot = next((s for s in (tl.get("shots") or []) if isinstance(s, dict) and s.get("id") == shot_id), None)
    duck_rep = _read_json_safe(folder / "reports" / "audio_ducking_report.json")
    sfx_list = [str(x) for x in ((matched_shot or {}).get("sfx") or []) if isinstance(x, str)]

    if not payload.force and out_wav.is_file():
        try:
            info = vieneu_wav_info(out_wav)
            if info["duration_seconds"] > 0.02:
                shaped = _shape_expressive_narration(voice_text, shot_index=shot_idx, total_shots=total_shots)
                prosody = _expressive_prosody_params(voice_text, shot_index=shot_idx, total_shots=total_shots, base_speed=float(cfg["speed"]))
                clauses = split_expressive_clauses(shaped, shot_index=shot_idx, total_shots=total_shots, pause_params=resolve_pause_params(None))
                shocks = [round(float(c["pause_after_sec"]), 3) for c in clauses if c.get("role") == "pre_shock_setup"]
                return {
                    "status": "READY",
                    "shot_id": shot_id,
                    "script_revision": revision,
                    "audio_url": _media_url(project_id, folder, out_wav),
                    "duration_seconds": info["duration_seconds"],
                    "sample_rate": info["sample_rate"],
                    "cache_hit": True,
                    "expressive_version": VIENEU_EXPRESSIVE_VERSION,
                    "expressive_profile": prosody["profile"],
                    "shock_pauses_sec": shocks,
                    "waveform_peaks": _compute_waveform_peaks(out_wav, 72),
                    "markers": _shot_markers_from_sources(shot_id, tl_shot, fps, duck_rep, {"shock_pauses_sec": shocks}, shocks, sfx_list),
                }
        except VieNeuError:
            pass

    req_token = uuid.uuid4().hex
    proc_key = f"shot_preview:{project_id}:{shot_id}:{req_token}"
    active_key = (project_id, shot_id)
    with SHOT_PREVIEW_LOCK:
        prev = SHOT_PREVIEW_ACTIVE.pop(active_key, None)
        if prev is not None:
            SHOT_PREVIEW_CANCELLED.add(prev[0])
        SHOT_PREVIEW_CANCELLED.discard(req_token)
        SHOT_PREVIEW_ACTIVE[active_key] = (req_token, proc_key, None)
    if prev is not None and prev[2] is not None:
        _terminate_process_tree(prev[2])
        _untrack_process(prev[1], prev[2])

    tmp_txt = previews_dir / f".{shot_id}.{req_token}.txt"
    tmp_wav = previews_dir / f".{shot_id}.{req_token}.wav"
    proc: subprocess.Popen | None = None
    try:
        with SHOT_PREVIEW_LOCK:
            if req_token in SHOT_PREVIEW_CANCELLED or (SHOT_PREVIEW_ACTIVE.get(active_key) or (None,))[0] != req_token:
                raise HTTPException(409, "VO_PREVIEW_CANCELLED")
        _atomic_write_bytes(tmp_txt, voice_text.encode("utf-8"))
        cmd = [
            sys.executable,
            "-m",
            "engine.vieneu_provider",
            "--single-shot-output",
            str(tmp_wav),
            "--text-file",
            str(tmp_txt),
            "--mode",
            str(cfg["mode"]),
            "--voice",
            str(cfg["voice_id"]),
            "--speed",
            str(cfg["speed"]),
            "--shot-index",
            str(shot_idx),
            "--total-shots",
            str(total_shots),
        ]
        if payload.force:
            cmd.append("--no-cache")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            **_shot_preview_popen_extra(),
        )
        with SHOT_PREVIEW_LOCK:
            cur_slot = SHOT_PREVIEW_ACTIVE.get(active_key)
            if req_token in SHOT_PREVIEW_CANCELLED or cur_slot is None or cur_slot[0] != req_token:
                cancelled_before_track = True
            else:
                SHOT_PREVIEW_ACTIVE[active_key] = (req_token, proc_key, proc)
                cancelled_before_track = False
        if cancelled_before_track:
            _terminate_process_tree(proc)
            raise HTTPException(409, "VO_PREVIEW_CANCELLED")
        _track_process(proc_key, proc)
        try:
            stdout_txt, stderr_txt = proc.communicate(timeout=120)
        except subprocess.TimeoutExpired as exc:
            _terminate_process_tree(proc)
            raise HTTPException(504, "VieNeu-TTS preview vượt quá thời gian chờ") from exc

        proc_rc = proc.returncode
        with SHOT_PREVIEW_LOCK:
            was_cancelled = req_token in SHOT_PREVIEW_CANCELLED
            SHOT_PREVIEW_CANCELLED.discard(req_token)
            if (SHOT_PREVIEW_ACTIVE.get(active_key) or (None,))[0] == req_token:
                SHOT_PREVIEW_ACTIVE.pop(active_key, None)
        _untrack_process(proc_key, proc)
        proc = None

        if was_cancelled:
            raise HTTPException(409, "VO_PREVIEW_CANCELLED")
        if proc_rc != 0 or not tmp_wav.is_file():
            raise HTTPException(424, (stderr_txt or stdout_txt or "VieNeu-TTS không xuất được file WAV").strip()[-400:])

        try:
            res_meta = json.loads(stdout_txt) if stdout_txt.strip().startswith("{") else {}
        except ValueError:
            res_meta = {}
        os.replace(tmp_wav, out_wav)
        wav_meta = vieneu_wav_info(out_wav)
        shocks = [round(float(x), 3) for x in (res_meta.get("shock_pauses_sec") or [])]

        with _project_lock(project_id):
            man_path = previews_dir / "manifest.json"
            man = _read_json_safe(man_path) or {"items": {}}
            items = man.get("items") if isinstance(man.get("items"), dict) else {}
            items[shot_id] = {
                "shot_id": shot_id,
                "preview_key": preview_key,
                "file": out_wav.name,
                "text": voice_text,
                "duration_seconds": wav_meta["duration_seconds"],
                "expressive_profile": str(res_meta.get("expressive_profile") or ""),
                "expressive_version": VIENEU_EXPRESSIVE_VERSION,
                "cache_hit": bool(res_meta.get("cache_hit", False)),
                "shock_pauses_sec": shocks,
                "updated_at": now(),
            }
            man["items"] = items
            _atomic_write_bytes(man_path, json.dumps(man, ensure_ascii=False, indent=2).encode("utf-8"))

        return {
            "status": "READY",
            "shot_id": shot_id,
            "script_revision": revision,
            "audio_url": _media_url(project_id, folder, out_wav),
            "duration_seconds": wav_meta["duration_seconds"],
            "sample_rate": wav_meta["sample_rate"],
            "cache_hit": bool(res_meta.get("cache_hit", False)),
            "expressive_version": VIENEU_EXPRESSIVE_VERSION,
            "expressive_profile": str(res_meta.get("expressive_profile") or ""),
            "shock_pauses_sec": shocks,
            "waveform_peaks": _compute_waveform_peaks(out_wav, 72),
            "markers": _shot_markers_from_sources(shot_id, tl_shot, fps, duck_rep, {"shock_pauses_sec": shocks}, shocks, sfx_list),
        }
    finally:
        if proc is not None:
            if proc.poll() is None:
                _terminate_process_tree(proc)
            _untrack_process(proc_key, proc)
        with SHOT_PREVIEW_LOCK:
            if (SHOT_PREVIEW_ACTIVE.get(active_key) or (None,))[0] == req_token:
                SHOT_PREVIEW_ACTIVE.pop(active_key, None)
            SHOT_PREVIEW_CANCELLED.discard(req_token)
        tmp_txt.unlink(missing_ok=True)
        tmp_wav.unlink(missing_ok=True)


@app.post("/api/v1/projects/{project_id}/shots/{shot_id}/vo-preview/cancel")
def cancel_shot_vo_preview(project_id: str, shot_id: str):
    fetch_project(project_id)
    _validate_shot_id(shot_id)
    active_key = (project_id, shot_id)
    with SHOT_PREVIEW_LOCK:
        cur = SHOT_PREVIEW_ACTIVE.pop(active_key, None)
        if cur is not None:
            SHOT_PREVIEW_CANCELLED.add(cur[0])
    if cur is None:
        return {"ok": True, "cancelled": False}
    if cur[2] is not None:
        _terminate_process_tree(cur[2])
        _untrack_process(cur[1], cur[2])
    return {"ok": True, "cancelled": True}


def _find_latest_qa_v23_iteration(project_id: str, ep_folder: Path) -> tuple[str, str, Path, dict[str, Any]] | None:
    runs_root = Path(QA_RUNS_ROOT)
    if _is_link_or_junction(runs_root) or not runs_root.is_dir():
        return None
    ep_res = ep_folder.resolve()
    candidates: list[tuple[float, int, str, str, Path, dict[str, Any]]] = []
    for run_dir in sorted(runs_root.iterdir()):
        if _is_link_or_junction(run_dir) or not run_dir.is_dir():
            continue
        for iter_dir in sorted(run_dir.iterdir()):
            if _is_link_or_junction(iter_dir) or not iter_dir.is_dir() or not ITER_NAME_RE.fullmatch(iter_dir.name):
                continue
            man_path = iter_dir / "artifact_pack" / "manifest.json"
            man = _read_json_safe(man_path)
            if not isinstance(man, dict):
                continue
            raw_ep = ((man.get("inputs") or {}).get("episode_dir"))
            raw_vid = ((man.get("video") or {}).get("path"))
            belongs = False
            for raw_p in (raw_ep, raw_vid):
                if isinstance(raw_p, str) and raw_p.strip():
                    try:
                        resolved_p = Path(raw_p).resolve()
                        if resolved_p == ep_res or resolved_p.is_relative_to(ep_res):
                            belongs = True
                            break
                    except OSError:
                        continue
            if not belongs:
                continue
            try:
                mtime = man_path.stat().st_mtime
            except OSError:
                mtime = 0.0
            it_num = int(man.get("iteration") or iter_dir.name.split("_")[-1])
            candidates.append((mtime, it_num, run_dir.name, iter_dir.name, iter_dir, man))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    _, _, run_id, iter_name, iter_dir, man = candidates[0]
    return run_id, iter_name, iter_dir, man


def _resolve_pack_asset_path(run_id: str, iter_name: str, asset_path: str, qa_c: Any) -> Path:
    try:
        safe_run = qa_c.validate_run_id(run_id)
    except ValueError as exc:
        raise HTTPException(400, f"run_id không hợp lệ: {exc}") from exc
    if not ITER_NAME_RE.fullmatch(iter_name):
        raise HTTPException(400, "iter_name không hợp lệ")
    if not asset_path or "\x00" in asset_path or "\\" in asset_path or asset_path.startswith("/"):
        raise HTTPException(403, "Đường dẫn QA pack không hợp lệ")
    parts = [p for p in asset_path.split("/") if p]
    if not parts or any(p in {".", ".."} or p.startswith(".") or p.startswith("_tmp") for p in parts):
        raise HTTPException(403, "Đường dẫn QA pack bị từ chối")
    lowered_name = parts[-1].lower()
    if lowered_name.endswith(".sealed.json") or lowered_name == "blind_ab_identity.sealed.json" or lowered_name == "baseline_comparison.json":
        raise HTTPException(403, "Không được phép đọc dữ liệu blind/niêm phong")
    runs_root = Path(QA_RUNS_ROOT).resolve()
    pack_dir = (runs_root / safe_run / iter_name / "artifact_pack").resolve()
    target_raw = pack_dir.joinpath(*parts)
    if qa_c.has_reparse_ancestor(target_raw, runs_root):
        raise HTTPException(403, "Symlink/junction không được phép")
    try:
        target = target_raw.resolve()
    except OSError as exc:
        raise HTTPException(400, "Không đọc được file QA pack") from exc
    if not target.is_relative_to(pack_dir):
        raise HTTPException(403, "Đường dẫn vượt khỏi artifact_pack")
    if target.suffix.lower() not in _PREVIEW_ALLOWED_PACK_EXTS:
        raise HTTPException(403, "Loại file không được phép truy cập qua preview API")
    if not target.is_file():
        raise HTTPException(404, "Không tìm thấy file trong artifact_pack")
    return target


@app.get("/api/v1/qa-v23/runs/{run_id}/{iter_name}/pack/{asset_path:path}")
def get_qa_v23_pack_asset(run_id: str, iter_name: str, asset_path: str):
    qa_c, _, _, _ = _load_qa_v23_tools()
    target = _resolve_pack_asset_path(run_id, iter_name, asset_path, qa_c)
    return FileResponse(target)


@app.get("/api/v1/projects/{project_id}/qa-v23")
def get_project_qa_v23(project_id: str):
    fetch_project(project_id)
    folder = project_folder(project_id)
    qa_c, _, _, _ = _load_qa_v23_tools()
    pub_exists = qa_c.human_pubkey_path(allow_test_override=qa_c.is_test_mode()).is_file()
    found = _find_latest_qa_v23_iteration(project_id, folder)
    if found is None:
        return {
            "available": False,
            "project_id": project_id,
            "pubkey_registered": pub_exists,
            "checklist_keys": list(qa_c.HUMAN_CHECKLIST),
        }
    run_id, iter_name, iter_dir, man = found
    final = _read_json_safe(iter_dir / "final_qa_status.json") or {}
    tech = _read_json_safe(iter_dir / "technical_verdict.json") or {}
    art = _read_json_safe(iter_dir / "artifact_verdict.json") or {}
    ed = _read_json_safe(iter_dir / "editorial_verdict.json") or {}
    blind = _read_json_safe(iter_dir / "blind_ab_verdict.json")
    hr = _read_json_safe(iter_dir / "human_review.json") or {
        "status": final.get("human_review") or "pending",
        "reviewer": "",
        "playback_device": "none",
        "checklist": {k: "not_checked" for k in qa_c.HUMAN_CHECKLIST},
        "notes": [],
        "reviewed_at": None,
    }
    pack_sha = str((man.get("video") or {}).get("sha256") or "")
    vid_raw = str((man.get("video") or {}).get("path") or "")
    live_sha: str | None = None
    if vid_raw:
        vp = Path(vid_raw)
        if not _is_link_or_junction(vp) and vp.is_file():
            try:
                res_vp = vp.resolve()
                if res_vp.is_relative_to(ROOT.resolve()) or res_vp.is_relative_to(folder.resolve()):
                    live_sha = qa_c.sha256_file(res_vp)
            except OSError:
                live_sha = None
    stale_video = bool(pack_sha and live_sha and live_sha.lower() != pack_sha.lower())
    canaries = dict(man.get("canaries") or {})
    canary_hashes = dict(man.get("canary_hashes") or {})
    req_canaries = dict(man.get("required_canaries") or {})

    def _qa_code_label(rel: str) -> str:
        if canaries.get(rel):
            return str(canaries[rel])
        if canary_hashes.get(rel):
            return f"in-image (sha:{str(canary_hashes[rel])[:8]})"
        return ""

    def _pack_url(rel: str | None) -> str | None:
        if not rel or not isinstance(rel, str):
            return None
        fp = iter_dir / "artifact_pack" / rel
        return f"/api/v1/qa-v23/runs/{run_id}/{iter_name}/pack/{rel}" if fp.is_file() else None

    safezone_pages = []
    safe_candidates = list(req_canaries.get("artifact_visual") or req_canaries.get("safezone") or [])
    if not safe_candidates and (iter_dir / "artifact_pack" / "safezone_pages").is_dir():
        safe_candidates = [
            f"safezone_pages/{p.name}"
            for p in sorted((iter_dir / "artifact_pack" / "safezone_pages").glob("*.jpg"))
        ]
    for sp in safe_candidates:
        if isinstance(sp, str) and sp.startswith("safezone_pages/"):
            url = _pack_url(sp)
            if url:
                safezone_pages.append({"page": sp, "url": url, "qa_code": _qa_code_label(sp)})

    dev_cand = bool(final.get("development_candidate"))
    pub_ok = bool(final.get("publication_approved"))
    overall_status = (
        "PUBLICATION_APPROVED"
        if pub_ok
        else ("DEVELOPMENT_CANDIDATE" if dev_cand else "QA_REJECTED")
    )

    blind_summary = None
    if isinstance(blind, dict) and blind.get("status") == "completed":
        blind_summary = {
            "status": blind.get("status"),
            "preferred": blind.get("preferred"),
            "scores_A_total": (blind.get("scores_A") or {}).get("weighted_total"),
            "scores_B_total": (blind.get("scores_B") or {}).get("weighted_total"),
        }

    return {
        "available": True,
        "project_id": project_id,
        "run_id": run_id,
        "iter_name": iter_name,
        "iteration": int(man.get("iteration") or iter_dir.name.split("_")[-1]),
        "overall_status": overall_status,
        "development_candidate": dev_cand,
        "publication_approved": pub_ok,
        "video_sha256": pack_sha,
        "live_video_sha256": live_sha,
        "stale_video": stale_video,
        "pubkey_registered": qa_c.human_pubkey_path(allow_test_override=bool(man.get("test_mode")) and qa_c.is_test_mode()).is_file(),
        "gates": {
            "technical": str(final.get("technical") or tech.get("status") or "missing"),
            "artifact": str(final.get("artifact") or art.get("status") or "missing"),
            "editorial": str(final.get("editorial") or ed.get("status") or "missing"),
            "human_review": str(final.get("human_review") or hr.get("status") or "pending"),
        },
        "editorial_scores": ed.get("scores"),
        "blind_ab_summary": blind_summary,
        "blocking_findings": list(final.get("blocking_findings") or []),
        "errors": list(final.get("errors") or []),
        "sheets": {
            "hook_contact_sheet_url": _pack_url("hook_contact_sheet.jpg"),
            "hook_qa_code": _qa_code_label("hook_contact_sheet.jpg"),
            "contact_sheet_url": _pack_url("contact_sheet.jpg"),
            "contact_qa_code": _qa_code_label("contact_sheet.jpg"),
            "waveform_url": _pack_url("waveform.png"),
            "spectrogram_url": _pack_url("spectrogram.png"),
            "safezone_pages": safezone_pages,
        },
        "checklist_keys": list(qa_c.HUMAN_CHECKLIST),
        "human_review_record": hr,
        "cli_command": f'python tools/record_human_review.py --run-dir "reports/qa_runs/{run_id}/{iter_name}"',
    }


@app.post("/api/v1/projects/{project_id}/qa-v23/build-pack")
def post_project_qa_v23_build_pack(project_id: str):
    fetch_project(project_id)
    folder = project_folder(project_id).resolve()
    mp4s = _iter_rendered_mp4s(folder)
    if not mp4s:
        raise HTTPException(409, "Chưa có video MP4 đã render cho project này; hãy render video trước.")
    video_path = max(mp4s, key=lambda p: p.stat().st_mtime)
    qa_c, _, _, _ = _load_qa_v23_tools()
    run_id = qa_c.validate_run_id(
        f"V23_STUDIO_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6].upper()}"
    )
    runs_root = Path(QA_RUNS_ROOT).resolve()
    iter_dir = (runs_root / run_id / "iter_01").resolve()
    if qa_c.has_reparse_ancestor(iter_dir, runs_root) or not iter_dir.is_relative_to(runs_root):
        raise HTTPException(400, "Đường dẫn QA pack không hợp lệ")
    pack_dir = iter_dir / "artifact_pack"
    iter_dir.mkdir(parents=True, exist_ok=True)
    pack_proc = subprocess.run(
        [
            sys.executable, "-u", str(ROOT / "tools" / "build_editorial_qa_pack.py"),
            "--video", str(video_path),
            "--output", str(pack_dir),
            "--run-id", run_id,
            "--iteration", "1",
            "--episode-dir", str(folder),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if pack_proc.returncode != 0:
        raise HTTPException(500, f"Lỗi tạo V23 Artifact Pack: {(pack_proc.stderr or pack_proc.stdout)[-800:]}")
    hr_proc = subprocess.run(
        [
            sys.executable, "-u", str(ROOT / "tools" / "record_human_review.py"),
            "--run-dir", str(iter_dir),
            "--pending",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if hr_proc.returncode != 0:
        raise HTTPException(500, f"Lỗi khởi tạo human_review.json: {(hr_proc.stderr or hr_proc.stdout)[-800:]}")
    return get_project_qa_v23(project_id)


@app.post("/api/v1/projects/{project_id}/qa-v23/human-review")
def post_project_qa_v23_human_review(project_id: str, payload: QaV23HumanReviewRequest):
    fetch_project(project_id)
    folder = project_folder(project_id).resolve()
    qa_c, qa_val, qa_agg, qa_hr = _load_qa_v23_tools()
    try:
        safe_run = qa_c.validate_run_id(payload.run_id)
    except ValueError as exc:
        raise HTTPException(400, f"run_id không hợp lệ: {exc}") from exc
    if not ITER_NAME_RE.fullmatch(payload.iter_name):
        raise HTTPException(400, "iter_name không hợp lệ")

    runs_root = Path(QA_RUNS_ROOT).resolve()
    iter_dir = (runs_root / safe_run / payload.iter_name).resolve()
    if qa_c.has_reparse_ancestor(iter_dir, runs_root) or not iter_dir.is_relative_to(runs_root) or not iter_dir.is_dir():
        raise HTTPException(404, "Không tìm thấy iteration QA")
    pack_dir = iter_dir / "artifact_pack"
    man = _read_json_safe(pack_dir / "manifest.json")
    if not isinstance(man, dict):
        raise HTTPException(404, "Thiếu artifact_pack/manifest.json")

    raw_ep = ((man.get("inputs") or {}).get("episode_dir"))
    if not isinstance(raw_ep, str) or Path(raw_ep).resolve() != folder:
        raise HTTPException(403, "Iteration QA này không thuộc project đang chọn")

    pack_sha = str((man.get("video") or {}).get("sha256") or "").lower()
    if not pack_sha or payload.expected_video_sha256.strip().lower() != pack_sha:
        raise HTTPException(409, "Video SHA-256 đã thay đổi (stale); hãy tải lại QA Center")

    vid_path = Path(str((man.get("video") or {}).get("path") or ""))
    try:
        vid_res = vid_path.resolve()
    except OSError as exc:
        raise HTTPException(409, "Video MP4 không hợp lệ") from exc
    allow_test_override = bool(man.get("test_mode")) and qa_c.is_test_mode()
    vid_contained = vid_res.is_relative_to(folder) or (allow_test_override and vid_res.is_relative_to(runs_root.parent))
    if not vid_contained or _is_link_or_junction(vid_path) or not vid_res.is_file() or qa_c.sha256_file(vid_res).lower() != pack_sha:
        raise HTTPException(409, "Video MP4 trên đĩa không khớp pack SHA-256")

    out_path = iter_dir / "human_review.json"
    it_num = int(man.get("iteration") or payload.iter_name.split("_")[-1])
    if payload.status == "pending":
        existing = _read_json_safe(out_path)
        if existing and existing.get("status") != "pending":
            raise HTTPException(409, "human_review.json đã có quyết định thật; không ghi đè thành pending")
        record = qa_hr.pending_record(safe_run, it_num)
    else:
        reviewer_name = payload.reviewer.strip()
        if not reviewer_name:
            raise HTTPException(422, "Phải nhập tên người duyệt thật")
        tokens = {t for t in "".join(ch.lower() if ch.isalnum() else " " for ch in reviewer_name).split()}
        if tokens & qa_c.AGENT_REVIEWER_NAMES:
            raise HTTPException(422, f"Tên người duyệt {reviewer_name!r} không hợp lệ (cấm tên AI/automation)")
        if payload.sha_prefix.strip().lower() != pack_sha[:12]:
            raise HTTPException(422, "Phải nhập đúng 12 ký tự đầu SHA-256 của video để xác nhận đã kiểm tra")
        if payload.playback_device not in ("headphones", "speakers", "phone_speaker"):
            raise HTTPException(422, "Phải chọn thiết bị nghe/xem thực tế (headphones/speakers/phone_speaker)")
        checklist_clean: dict[str, str] = {}
        for key in qa_c.HUMAN_CHECKLIST:
            val = payload.checklist.get(key)
            if val not in ("pass", "fail"):
                raise HTTPException(422, f"Thiếu kết quả kiểm tra cho mục {key}")
            checklist_clean[key] = val
        if payload.status == "approved" and any(v != "pass" for v in checklist_clean.values()):
            raise HTTPException(422, "Chỉ được DUYỆT XUẤT BẢN khi cả 7 mục checklist đều là pass")
        notes_clean = [n.strip() for n in payload.notes if isinstance(n, str) and len(n.strip()) >= 3]
        if not notes_clean:
            raise HTTPException(422, "Cần ghi tối thiểu 1 nhận xét thực tế của người duyệt")
        if len(payload.passphrase) < 8:
            raise HTTPException(422, "Passphrase ký Schnorr phải dài tối thiểu 8 ký tự")

        allow_test_override = bool(man.get("test_mode")) and qa_c.is_test_mode()
        pub_file = qa_c.human_pubkey_path(allow_test_override=allow_test_override)
        record = {
            "schema_version": qa_c.SCHEMA_VERSION,
            "gate": "human_review",
            "run_id": safe_run,
            "iteration": it_num,
            "status": payload.status,
            "reviewer": reviewer_name,
            "reviewer_kind": "human",
            "video_sha256": pack_sha,
            "visual_reviewed": True,
            "audio_listened": True,
            "playback_device": payload.playback_device,
            "checklist": checklist_clean,
            "notes": notes_clean,
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
            "signature_schnorr": None,
        }
        attestation = qa_c.human_attestation_payload(record)
        if pub_file.is_file():
            pub_doc = _read_json_safe(pub_file) or {}
            salt_hex = str(pub_doc.get("salt_hex") or "")
            expected_y = str(pub_doc.get("public_y_hex") or "").lower()
            priv_x, pub_y = qa_c.derive_schnorr_keypair(payload.passphrase, salt_hex)
            if not expected_y or pub_y.lower() != expected_y:
                raise HTTPException(403, "Passphrase ký Schnorr không khớp khóa công khai đã đăng ký")
            record["signature_schnorr"] = qa_c.schnorr_sign(priv_x, pub_y, attestation)
        else:
            if payload.passphrase != payload.confirm_passphrase:
                raise HTTPException(422, "Passphrase xác nhận không khớp")
            import secrets

            salt_hex = secrets.token_hex(16)
            priv_x, pub_y = qa_c.derive_schnorr_keypair(payload.passphrase, salt_hex)
            pub_file.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write_bytes(
                pub_file,
                (json.dumps({"algorithm": "schnorr-modp2048-sha256", "salt_hex": salt_hex, "public_y_hex": pub_y}, indent=2) + "\n").encode("utf-8"),
            )
            record["signature_schnorr"] = qa_c.schnorr_sign(priv_x, pub_y, attestation)

    _atomic_write_bytes(out_path, (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    val_res = qa_val.validate_file(out_path, pack_dir)
    if not val_res.valid:
        raise HTTPException(422, "Human review record không hợp lệ: " + "; ".join(val_res.errors))
    final = qa_agg.aggregate(iter_dir)
    _atomic_write_bytes(iter_dir / "final_qa_status.json", (json.dumps(final, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return get_project_qa_v23(project_id)


if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="studio-ui")
else:
    @app.get("/")
    def frontend_missing():
        return JSONResponse({"error": "Frontend chưa build", "command": "cd frontend && npm install && npm run build"}, status_code=503)


def _validate_bind_security(host: str) -> None:
    """Require an explicit studio token before exposing the control API beyond loopback."""
    normalized = host.strip().lower()
    if normalized not in {"127.0.0.1", "localhost", "::1"} and len(_studio_token()) < 16:
        raise RuntimeError(
            "Refusing to bind VEBAY Studio to non-loopback host without "
            "VEBAY_STUDIO_TOKEN (minimum 16 characters)."
        )


def main() -> None:
    default_host = os.environ.get("VEBAY_HOST") or os.environ.get("HOST") or "127.0.0.1"
    default_port = int(os.environ.get("VEBAY_PORT") or os.environ.get("PORT") or 8788)
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=default_host)
    parser.add_argument("--port", type=int, default=default_port)
    args = parser.parse_args()
    _validate_bind_security(args.host)
    import uvicorn
    forwarded_ips = os.environ.get("VEBAY_TRUSTED_PROXIES", "127.0.0.1,::1").strip()
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="info",
        proxy_headers=bool(forwarded_ips),
        forwarded_allow_ips=forwarded_ips or "127.0.0.1",
    )


if __name__ == "__main__": main()
