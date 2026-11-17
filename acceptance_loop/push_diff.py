"""Diff local ~/workspace/agent tree against GitHub main (blob SHAs).

Exclusions (same as the 2026-11-15 push): jobs/, __pycache__,
node_modules, .git, binaries, sync records, root README/.gitignore,
ai_clip_studio/affiliate/.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

OWNER = "maithaihuy16102004"
REPO = "video"
BRANCH = "main"
ROOT = Path("/home/hatch/workspace/agent")
GH = "/opt/hatch/bin/github"

EXCLUDE_DIRS = {"jobs", "__pycache__", "node_modules", ".git",
                "affiliate"}
EXCLUDE_ROOT = {"README.md", ".gitignore"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".mp3", ".wav",
                   ".mp4", ".pyc", ".zip", ".gz", ".ico", ".pdf",
                   ".ttf", ".woff", ".woff2"}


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
        if "__pycache__" in parts or ".git" in parts:
            continue
        if len(parts) >= 2 and parts[0] == "ai_clip_studio" \
                and parts[1] == "affiliate":
            continue
        if len(parts) == 1 and rel.name in EXCLUDE_ROOT:
            continue
        if p.suffix.lower() in BINARY_SUFFIXES:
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
    modified, added, deleted, binary_changed = [], [], [], []
    for rel, p in local.items():
        data = p.read_bytes()
        sha = blob_sha(data)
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
              open("/tmp/push_diff.json", "w"), indent=1)
    # UTF-8 check for everything to push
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
