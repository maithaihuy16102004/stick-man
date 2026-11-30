"""Build, launch and verify the single VEBAY Studio localhost service."""
from __future__ import annotations

import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]


def probe(url: str) -> tuple[bool, str]:
    try:
        with build_opener(ProxyHandler({})).open(url, timeout=1) as response:
            return response.status == 200, ""
    except Exception as exc:
        return False, str(exc)


def frontend_ready() -> bool:
    return (ROOT / "frontend" / "dist" / "index.html").is_file()


def main() -> int:
    logs = ROOT / "output" / "launcher"; logs.mkdir(parents=True, exist_ok=True)
    if not frontend_ready():
        print("Frontend build missing; running npm install + build...", flush=True)
        for command in (["npm", "install"], ["npm", "run", "build"]):
            result = subprocess.run(command, cwd=ROOT / "frontend")
            if result.returncode:
                print(f"FAILED: {' '.join(command)}", flush=True)
                return result.returncode
    url = "http://127.0.0.1:8788/api/v1/system/health"
    ready, error = probe(url)
    process = None
    if not ready:
        log_path = logs / f"vebay-{time.time_ns()}.log"
        log = log_path.open("wb")
        process = subprocess.Popen([sys.executable, "-u", "-m", "backend.local_studio_api", "--port", "8788"], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        for attempt in range(40):
            ready, error = probe(url)
            if ready or process.poll() is not None: break
            print(f"VEBAY Studio: waiting {attempt + 1}/40", flush=True); time.sleep(.25)
        if not ready:
            print(f"HTTP check FAILED: {error}\nLog: {log_path}", flush=True)
            log.close(); print(log_path.read_text(encoding="utf-8", errors="replace"), flush=True)
            return 1
    print("VEBAY Studio ready: http://127.0.0.1:8788", flush=True)
    webbrowser.open("http://127.0.0.1:8788/")
    if process: process.wait()
    return 0


if __name__ == "__main__": raise SystemExit(main())
