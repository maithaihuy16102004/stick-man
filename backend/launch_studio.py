"""Build, launch and verify the single VEBAY Studio localhost service."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import Any
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
_REAL_POPEN = subprocess.Popen


def _npm_command() -> str:
    return shutil.which("npm") or ("npm.cmd" if os.name == "nt" else "npm")


def probe(url: str) -> tuple[bool, str]:
    try:
        with build_opener(ProxyHandler({})).open(url, timeout=1) as response:
            if response.status != 200:
                return False, f"HTTP {response.status}"
            raw = response.read(4096)
            data = json.loads(raw.decode("utf-8"))
            if isinstance(data, dict) and data.get("ok") is True and data.get("service") == "vebay-studio":
                return True, ""
            return False, f"unexpected health payload: {data!r}"
    except Exception as exc:
        return False, str(exc)


def frontend_ready() -> bool:
    return (ROOT / "frontend" / "dist" / "index.html").is_file()


def _stop_process(process: Any, timeout: float = 5.0, *, birth_token: str | None = None) -> None:
    """Terminate a spawned backend subprocess (including its tree on Windows) and wait."""
    if process is None or process.poll() is not None:
        return
    if os.name == "nt" and isinstance(_REAL_POPEN, type) and isinstance(process, _REAL_POPEN):
        try:
            from backend.local_studio_api import _win32_terminate_tree
            if _win32_terminate_tree(int(process.pid), birth_token, require_birth=True):
                process.wait(timeout=timeout)
                return
        except Exception:
            pass
    try:
        process.terminate()
        process.wait(timeout=timeout)
    except Exception:
        try:
            process.kill()
            process.wait(timeout=timeout)
        except Exception:
            pass


def _format_url_host(host: str) -> str:
    stripped = (host or "").strip().strip("[]")
    if not stripped or stripped in {"0.0.0.0", "::"}:
        return "127.0.0.1"
    if ":" in stripped:
        return f"[{stripped}]"
    return stripped


def main() -> int:
    logs = ROOT / "output" / "launcher"; logs.mkdir(parents=True, exist_ok=True)
    if not frontend_ready():
        print("Frontend build missing; running npm ci + build...", flush=True)
        npm = _npm_command()
        for command in ([npm, "ci"], [npm, "run", "build"]):
            result = subprocess.run(command, cwd=ROOT / "frontend")
            if result.returncode:
                print(f"FAILED: {' '.join(command)}", flush=True)
                return result.returncode
    raw_host = os.environ.get("VEBAY_HOST") or os.environ.get("HOST") or "127.0.0.1"
    bind_host = raw_host.strip().strip("[]") or "127.0.0.1"
    port = str(os.environ.get("VEBAY_PORT") or os.environ.get("PORT") or "8788")
    probe_host = _format_url_host(raw_host)
    url = f"http://{probe_host}:{port}/api/v1/system/health"
    ready, error = probe(url)
    process = None
    birth_token: str | None = None
    try:
        if not ready:
            log_path = logs / f"vebay-{time.time_ns()}.log"
            with log_path.open("wb") as log:
                process = subprocess.Popen(
                    [sys.executable, "-u", "-m", "backend.local_studio_api", "--host", bind_host, "--port", port],
                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                )
                if os.name == "nt" and isinstance(_REAL_POPEN, type) and isinstance(process, _REAL_POPEN):
                    try:
                        from backend.local_studio_api import _process_birth_token, _win32_handle_birth_token
                        birth_token = (
                            _win32_handle_birth_token(getattr(process, "_handle", None))
                            or _process_birth_token(int(process.pid))
                        )
                    except Exception:
                        birth_token = None
                for attempt in range(40):
                    ready, error = probe(url)
                    if ready or process.poll() is not None:
                        break
                    print(f"VEBAY Studio: waiting {attempt + 1}/40", flush=True)
                    time.sleep(.25)
            if not ready:
                _stop_process(process, birth_token=birth_token)
                process = None
                print(f"HTTP check FAILED: {error}\nLog: {log_path}", flush=True)
                print(log_path.read_text(encoding="utf-8", errors="replace"), flush=True)
                return 1
        public_url = f"http://{probe_host}:{port}/"
        print(f"VEBAY Studio ready: {public_url.rstrip('/')}", flush=True)
        if not os.environ.get("CI") and os.environ.get("VEBAY_NO_BROWSER") != "1":
            try:
                webbrowser.open(public_url)
            except Exception:
                pass
        if process:
            return int(process.wait())
        return 0
    finally:
        _stop_process(process, birth_token=birth_token)


if __name__ == "__main__": raise SystemExit(main())
