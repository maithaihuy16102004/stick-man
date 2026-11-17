"""Diff the stick-man push source (~/workspace/repo-migration/staging)
against GitHub main, by blob SHA.

Exclusions mirror the rsync that fills staging: jobs/, __pycache__,
node_modules, .git, binaries, *.log, sync records. Remote-only files
are REPORTED, never deleted by this script. Writes
push_diff_stickman.json next to this file.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

OWNER = "maithaihuy16102004"
REPO = "stick-man"
BRANCH = "main"
ROOT = Path("/home/hatch/workspace/repo-migration/staging")
GH = "/opt/hatch/bin/github"

EXCLUDE_DIRS = {"jobs", "__pycache__", "node_modules", ".git"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".mp3", ".wav",
                   ".mp4", ".webm", ".mov", ".ogg", ".pyc", ".zip",
                   ".gz", ".ico", ".pdf", ".ttf", ".woff", ".woff2",
                   ".otf"}


def gh_contents(path):
    args = {"owner": OWNER, "repo": REPO, "path": path,
            "branch": BRANCH}
    out = subprocess.run(
        [GH, "call-read-tool", "--name", "get_file_contents",
         "--arguments-json", json.dumps(args)],
        capture_output=True, text=True, timeout=120)
    d = json.loads(out.stdout)
    if not d.get("ok"):
        raise RuntimeError(f"get_file_contents({path!r}) failed: "
                           f"{out.stdout[:300]}")
    return json.loads(d["result"]["content"][0]["text"])


def walk_remote(path, acc):
    entries = gh_contents(path)
    if isinstance(entries, dict):
        entries = [entries]
    for e in entries:
        if e["type"] == "dir":
            walk_remote(e["path"], acc)
        elif e["type"] == "file":
            acc[e["path"]] = e["sha"]
        else:
            print("skip remote entry:", e.get("type"), e.get("path"),
                  file=sys.stderr)


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def local_files():
    out = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        rel = p.relative_to(ROOT)
        parts = rel.parts
        if parts[0] in EXCLUDE_DIRS:
            continue
        if "__pycache__" in parts or ".git" in parts \
                or "node_modules" in parts or "jobs" in parts:
            continue
        if p.suffix.lower() in BINARY_SUFFIXES:
            continue
        if p.suffix.lower() == ".log" or rel.name == ".DS_Store":
            continue
        if rel.name.endswith(".muse-github-snapshot-sync.json"):
            continue
        out[str(rel)] = p
    return out


def main():
    remote = {}
    walk_remote("", remote)
    print(f"remote files: {len(remote)}")
    local = local_files()
    print(f"local candidates: {len(local)}")
    modified, added, deleted = [], [], []
    for rel, p in local.items():
        sha = blob_sha(p.read_bytes())
        if rel not in remote:
            added.append(rel)
        elif remote[rel] != sha:
            modified.append(rel)
    for rel in sorted(remote):
        if rel not in local:
            deleted.append(rel)
    print(f"\nMODIFIED ({len(modified)}):")
    for r in modified:
        print("  M", r)
    print(f"\nADDED ({len(added)}):")
    for r in added:
        print("  A", r)
    print(f"\nREMOTE-ONLY ({len(deleted)}):")
    for r in deleted:
        print("  D", r)
    json.dump({"modified": modified, "added": added,
               "deleted": deleted},
              open(Path(__file__).parent / "push_diff_stickman.json",
                   "w"), indent=1)
    bad = []
    for rel in modified + added:
        try:
            (ROOT / rel).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            bad.append(rel)
    print(f"\nNON-UTF8 among to-push ({len(bad)}):")
    for r in bad:
        print("  !", r)


if __name__ == "__main__":
    main()
