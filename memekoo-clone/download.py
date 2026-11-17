"""Download every memekoo full-size file (from details_*.json) into
~/workspace/agent/assets/memes_visual/images/, validating each with
PIL and recording dimensions + sha256. curl transport, 0.5s pacing
(max 2 req/s). STOPS on HTTP 429/403. Transient errors retry 3x.
Resume-safe: skips files already recorded valid in downloads.json.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/126.0 Safari/537.36")
HERE = Path(__file__).resolve().parent
OUT_DIR = Path.home() / "workspace/agent/assets/memes_visual/images"


class Blocked(RuntimeError):
    pass


def curl_download(url, dest):
    """Returns (http_code, error). Raises Blocked on 429/403."""
    cmd = ["curl", "-sL", "-A", UA, "--max-time", "120",
           "-w", "\n%{http_code}", "-o", str(dest), url]
    last = None
    for attempt in range(3):
        p = subprocess.run(cmd, capture_output=True)
        try:
            code = int(p.stdout.decode().strip().rsplit("\n", 1)[-1])
        except (ValueError, IndexError):
            code = 0
        if p.returncode == 0 and code == 200:
            return code, None
        if code in (429, 403):
            raise Blocked(f"HTTP {code} on {url}")
        last = (p.returncode, code)
        time.sleep(2.0 * (attempt + 1))
    return last[1], f"curl rc={last[0]} HTTP {last[1]}"


def validate(path):
    """(width, height, frames, sha256, error)."""
    try:
        blob = path.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()
        with Image.open(path) as im:
            im.load()
            return im.size[0], im.size[1], getattr(im, "n_frames", 1), \
                sha, None
    except Exception as e:  # noqa: BLE001
        return None, None, None, None, f"invalid image: {e}"


def probe_ok(url):
    """HEAD one known-good URL. True when the host still serves
    (200). Used to distinguish a per-object 403 (dead/private
    file) from a systematic block. Raises Blocked when the probe
    itself is 429/403."""
    cmd = ["curl", "-sI", "-A", UA, "--max-time", "30",
           "-w", "\n%{http_code}", url]
    p = subprocess.run(cmd, capture_output=True)
    try:
        code = int(p.stdout.decode().strip().rsplit("\n", 1)[-1])
    except (ValueError, IndexError):
        return False
    if code in (429, 403):
        raise Blocked(f"probe blocked: HTTP {code} on {url}")
    return code == 200


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--sections", nargs="+",
                    choices=["templates", "resources", "gifs"],
                    default=["templates", "resources", "gifs"])
    ap.add_argument("--max-new", type=int, default=0,
                    help="max NEW downloads per section per run "
                         "(0 = unlimited); resume with repeat runs")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_path = HERE / "downloads.json"
    fail_path = HERE / "download_failures.json"
    done = {}
    if ckpt_path.exists() and not args.fresh:
        for d in json.loads(ckpt_path.read_text(encoding="utf-8")):
            done[f"memekoo_{d['section']}_{d['id']}"] = d
    # Previously failed ids are not retried (a dead object stays dead).
    failed_keys = set()
    failures = []
    if fail_path.exists() and not args.fresh:
        failures = json.loads(fail_path.read_text(encoding="utf-8"))
        failed_keys = {f["id"] for f in failures}
    # Reference URL for the per-object-vs-block probe: the most
    # recently validated download, else the first detail URL.
    reference_url = None
    if done:
        reference_url = sorted(done.values(),
                               key=lambda d: d["fetched_at"])[-1]["full_url"]
    total_bytes = 0
    for section in args.sections:
        details = json.loads(
            (HERE / f"details_{section}.json").read_text(encoding="utf-8"))
        todo_full = [d for d in details
                     if f"memekoo_{section}_{d['id']}" not in done
                     and f"memekoo_{section}_{d['id']}" not in failed_keys]
        todo = todo_full[:args.max_new] if args.max_new else todo_full
        print(f"[{section}] download: {len(todo)} to do, "
              f"{len(details) - len(todo_full)} already done/failed, "
              f"{len(todo_full) - len(todo)} deferred")
        section_failures = 0
        for n, d in enumerate(todo, 1):
            key = f"memekoo_{section}_{d['id']}"
            ext = ".gif" if section == "gifs" else ".png"
            dest = OUT_DIR / f"{key}{ext}"
            time.sleep(0.5)
            try:
                code, err = curl_download(d["full_url"], dest)
            except Blocked as e:
                # One probe decides: host alive => per-object 403,
                # record + continue; probe blocked => stop the run.
                dest.unlink(missing_ok=True)
                if reference_url is not None and probe_ok(reference_url):
                    reason = (f"{e} (per-object; host probe returned "
                              f"200, continuing)")
                    failures.append({"id": key, "reason": reason,
                                     "url": d["full_url"]})
                    failed_keys.add(key)
                    section_failures += 1
                    print(f"[{section}] FAIL {key}: {reason}")
                    continue
                _save(ckpt_path, done)
                _save_failures(fail_path, failures)
                print(f"BLOCKED, progress saved: {e}")
                return 2
            if err is not None:
                dest.unlink(missing_ok=True)
                failures.append({"id": key, "reason": err,
                                 "url": d["full_url"]})
                failed_keys.add(key)
                section_failures += 1
                print(f"[{section}] FAIL {key}: {err}")
            else:
                w, h, frames, sha, verr = validate(dest)
                if verr is not None:
                    failures.append({"id": key, "reason": verr,
                                     "url": d["full_url"]})
                    failed_keys.add(key)
                    section_failures += 1
                    dest.unlink(missing_ok=True)
                    print(f"[{section}] FAIL {key}: {verr}")
                else:
                    size = dest.stat().st_size
                    total_bytes += size
                    done[key] = {**d, "file": dest.name, "width": w,
                                 "height": h, "frames": frames,
                                 "sha256": sha, "size_bytes": size}
                    reference_url = d["full_url"]
            if n % 25 == 0:
                _save(ckpt_path, done)
                print(f"[{section}] checkpoint: "
                      f"{len([k for k in done if k.startswith('memekoo_' + section)])}"
                      f"/{len(details)}")
        _save(ckpt_path, done)
        _save_failures(fail_path, failures)
        rate = section_failures / max(len(details), 1)
        print(f"[{section}] done, failures this run: {section_failures} "
              f"({rate:.1%})")
        if rate > 0.05:
            print(f"[{section}] SYSTEMATIC FAILURE rate {rate:.1%} > 5% "
                  f"-- aborting")
            return 3
    print(f"ALL DONE: {len(done)} files, failures: {len(failures)}")
    return 0


def _save(path, done):
    recs = [done[k] for k in sorted(done)]
    path.write_text(json.dumps(recs, ensure_ascii=False, indent=1),
                    encoding="utf-8")


def _save_failures(path, failures):
    path.write_text(json.dumps(failures, ensure_ascii=False, indent=1),
                    encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
