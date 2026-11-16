import json, sys
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop")
from push_diff import gh_contents

def walk(path, acc):
    entries = gh_contents(path)
    if isinstance(entries, dict):
        entries = [entries]
    for e in entries:
        if e["type"] == "dir":
            acc.append(("dir", e["path"]))
            walk(e["path"], acc)
        else:
            acc.append(("file", e["path"], e.get("size", 0)))

acc = []
walk("", acc)
with open("/home/hatch/workspace/acceptance_loop/repo_tree.json", "w") as f:
    json.dump(acc, f, indent=1)
files = [a for a in acc if a[0] == "file"]
dirs = [a for a in acc if a[0] == "dir"]
print(f"dirs={len(dirs)} files={len(files)} total_bytes={sum(a[2] for a in files)}")
