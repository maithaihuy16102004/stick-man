"""Build push-files manifests for the full stick-man push.

Reads push_diff_stickman.json (MODIFIED + ADDED vs remote main),
applies the run-artifact exclusions Mai's "push het" order implies
(project files only -- probe outputs, raw API responses, merge work
copies and binary pickles stay local), and splits the rest into
batches: files over 400KB go solo (push-files builds the full tree
and times out on big batches -- see AGENTS.md), the rest pack
greedily to <= 550KB per batch. Writes NUL-delimited manifests
under repo-migration/manifests_push2/ plus a readable report.

Usage: python3 build_push_manifests.py [diff-json-path]
"""
import fnmatch
import json
import sys
from pathlib import Path

ROOT = Path("/home/hatch/workspace/repo-migration/staging")
OUT = Path("/home/hatch/workspace/repo-migration/manifests_push2")
SOLO_BYTES = 400_000
BATCH_BYTES = 550_000

# (pattern, reason) -- basename or path patterns, matched against the
# repo-relative path.
EXCLUDE_PATTERNS = [
    ("*.pkl", "binary pickle (non-UTF8, push-files rejects)"),
    ("*_response.json", "raw API response dump"),
    ("*/result.json", "probe-run output"),
    ("result.json", "probe-run output"),
    ("*_traj.json", "trajectory dump from a test run"),
    ("*diffmap.json", "frame-diff map from a test run"),
    ("*disc_scans*.json", "disc-scan dump from a test run"),
    ("*/DELETE_MANIFEST.json", "safe-delete record, not project content"),
    ("*/repo_tree.json", "generated repo listing"),
    ("*/camera_traj.json", "trajectory dump from a test run"),
    ("*/scene_traj.json", "trajectory dump from a test run"),
    ("*/job_manifest.json", "job-run manifest"),
    ("*/draft_watch_result.json", "watch-run output"),
    ("*/scene_package.json", "probe-run output"),
    ("r23_fh_*.txt", "frame-hash dump from a closeout run"),
    ("*/r23_fh_*.txt", "frame-hash dump from a closeout run"),
    ("*/World25D.js", "bundled three.js copy (vendored dependency)"),
    ("*/merge_fdee737/*", "merge work copies (base/mine/theirs/out)"),
]


def excluded(rel):
    for pat, reason in EXCLUDE_PATTERNS:
        if fnmatch.fnmatch(rel, pat):
            return reason
    return None


def main():
    diff_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        "/home/hatch/workspace/acceptance_loop/push_diff_stickman.json")
    diff = json.loads(diff_path.read_text(encoding="utf-8"))
    todo = [("M", r) for r in diff["modified"]] + \
           [("A", r) for r in diff["added"]]
    kept, dropped = [], []
    for kind, rel in todo:
        reason = excluded(rel)
        if reason:
            dropped.append((kind, rel, reason))
        else:
            kept.append((kind, rel, (ROOT / rel).stat().st_size))
    # UTF-8 re-check on the kept set (push-files rejects the batch
    # otherwise).
    bad = []
    for kind, rel, size in kept:
        try:
            (ROOT / rel).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            bad.append(rel)
    if bad:
        print("NON-UTF8 in kept set -- refusing to build manifests:")
        for rel in bad:
            print("  !", rel)
        sys.exit(1)
    solos = [(k, r, s) for k, r, s in kept if s > SOLO_BYTES]
    rest = sorted([(k, r, s) for k, r, s in kept if s <= SOLO_BYTES],
                  key=lambda t: -t[2])
    batches = [[(k, r, s)] for k, r, s in solos]
    cur, cur_size = [], 0
    for item in rest:
        if cur and cur_size + item[2] > BATCH_BYTES:
            batches.append(cur)
            cur, cur_size = [], 0
        cur.append(item)
        cur_size += item[2]
    if cur:
        batches.append(cur)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("batch_*.txt"):
        old.unlink()
    report = []
    total = 0
    for i, batch in enumerate(batches, 1):
        size = sum(s for _, _, s in batch)
        total += size
        manifest = OUT / f"batch_{i:02d}.txt"
        manifest.write_bytes(b"\0".join(
            r.encode("utf-8") for _, r, _ in batch) + b"\0")
        report.append(f"batch_{i:02d}.txt: {len(batch)} files, "
                      f"{size} bytes")
    (OUT / "REPORT.md").write_text(
        "# Full-push manifests\n\n"
        f"Kept: {len(kept)} files, {total} bytes in "
        f"{len(batches)} batches.\n"
        f"Dropped (run artifacts): {len(dropped)} files.\n\n"
        "## Batches\n\n" + "\n".join(report) + "\n\n"
        "## Dropped\n\n" + "\n".join(
            f"- {k} {r} ({reason})"
            for k, r, reason in dropped) + "\n",
        encoding="utf-8")
    print(f"kept {len(kept)} files {total} bytes "
          f"in {len(batches)} batches")
    print(f"dropped {len(dropped)} run-artifact files")
    for line in report:
        print(" ", line)


if __name__ == "__main__":
    main()
