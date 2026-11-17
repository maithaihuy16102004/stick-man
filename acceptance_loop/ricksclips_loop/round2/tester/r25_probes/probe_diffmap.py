"""R25 tester probe: whole-loop diffmaps R23 -> R25 (byte-compare of
flat_frames PNGs + per-shot frame files). Read-only."""
import hashlib
import json
import os
import sys

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def diffmap(old, new, label):
    od = os.path.join(JOBS, old, "flat_frames")
    nd = os.path.join(JOBS, new, "flat_frames")
    ofiles = sorted(os.listdir(od))
    nfiles = sorted(os.listdir(nd))
    result = {"label": label, "old": old, "new": new,
              "old_count": len(ofiles), "new_count": len(nfiles),
              "differing": [], "identical": 0}
    for name in ofiles:
        op, np_ = os.path.join(od, name), os.path.join(nd, name)
        if not os.path.exists(np_):
            result["differing"].append(name + " (missing in new)")
            continue
        if md5(op) == md5(np_):
            result["identical"] += 1
        else:
            result["differing"].append(name)
    # per-shot breakdown from shot dirs (frame counts + byte compare)
    shots = {}
    for sdir in sorted(os.listdir(os.path.join(JOBS, new, "frames"))):
        if not sdir.startswith("shot_"):
            continue
        nshot = os.path.join(JOBS, new, "frames", sdir)
        oshot = os.path.join(JOBS, old, "frames", sdir)
        nlist = sorted(os.listdir(nshot))
        if not os.path.isdir(oshot):
            shots[sdir] = {"new_only": True, "frames": len(nlist)}
            continue
        olist = sorted(os.listdir(oshot))
        ndiff = 0
        for name in nlist:
            op = os.path.join(oshot, name)
            if not os.path.exists(op) or md5(op) != md5(os.path.join(nshot, name)):
                ndiff += 1
        shots[sdir] = {"old_frames": len(olist), "new_frames": len(nlist),
                       "differing": ndiff}
    result["shots"] = shots
    return result


if __name__ == "__main__":
    out = {}
    out["loop01"] = diffmap("req_81a9776af221", "req_9022781f3e99", "L01 R24->R25")
    out["loop02"] = diffmap("req_7a5ef702f385", "req_e6108a8a5c70", "L02 R24->R25")
    with open(os.path.join(OUT, "diffmap_r25.json"), "w") as f:
        json.dump(out, f, indent=1)
    for k, v in out.items():
        print(k, "flat identical:", v["identical"], "/", v["old_count"],
              "differing:", len(v["differing"]))
        for s, info in v["shots"].items():
            print(" ", s, info)
