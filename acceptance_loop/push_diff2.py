"""Diff local agent tree against GitHub main, scoped to local dirs only.

The remote repo root holds the full V5.1 tree (ai-engine, sites,
motioncanvas, ...); only directories that exist locally are compared,
one listing call per local dir. Remote-only files are REPORTED, never
deleted by this script.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/acceptance_loop")
from push_diff import local_files, gh_contents, blob_sha  # noqa: E402

ROOT = Path("/home/hatch/workspace/agent")


def main():
    local = local_files()
    print(f"local candidates: {len(local)}")
    dirs = sorted({str(Path(r).parent) if "/" in r else ""
                   for r in local})
    print(f"local dirs: {len(dirs)}")
    remote_sha = {}
    remote_only = []
    for d in dirs:
        try:
            entries = gh_contents(d)
        except Exception as exc:
            print(f"!! listing {d!r} failed: {exc}")
            entries = []
        if isinstance(entries, dict):
            entries = [entries]
        names_here = set()
        for e in entries:
            if e["type"] != "file":
                continue
            remote_sha[e["path"]] = e.get("sha")
            names_here.add(e["path"])
        for rel in local:
            if (str(Path(rel).parent) if "/" in rel else "") != d:
                continue
        # remote-only within this dir
        for p in names_here:
            if p not in local:
                remote_only.append(p)
    modified, added = [], []
    for rel, p in local.items():
        sha = blob_sha(p.read_bytes())
        if rel not in remote_sha:
            added.append(rel)
        elif remote_sha[rel] != sha:
            modified.append(rel)
    print(f"\nMODIFIED ({len(modified)}):")
    for r in modified:
        print("  M", r)
    print(f"\nADDED ({len(added)}):")
    for r in added:
        print("  A", r)
    print(f"\nREMOTE-ONLY in local dirs ({len(remote_only)}):")
    for r in sorted(remote_only):
        print("  D", r)
    json.dump({"modified": modified, "added": added,
               "remote_only": sorted(remote_only)},
              open("/tmp/push_diff.json", "w"), indent=1)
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
