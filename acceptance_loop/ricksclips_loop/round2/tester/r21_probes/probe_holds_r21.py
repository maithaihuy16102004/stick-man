"""R21 holds probe: squash re-measure on Loop 01 #3 (changed shot),
puddle re-measure on Loop 02 #0 (changed shot), JSON/voice/audit
byte-identity for both loops.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent / "holds_r21.json"


def head_disc(arr):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    mask[:, 900:] = False
    lab, n = ndimage.label(mask)
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(sizes.argmax())
    ys, xs = np.where(lab == k)
    return {"cx": float(xs.mean()), "cy": float(ys.mean()),
            "diam": float(((xs.max() - xs.min())
                           + (ys.max() - ys.min())) / 2),
            "area": int(sizes[k])}


def squash(job):
    out = []
    for f in range(41):
        p = BASE / job / "frames" / "shot_003" / f"f{f:04d}.png"
        arr = np.asarray(Image.open(p).convert("RGB")).astype(int)
        d = head_disc(arr)
        ink = (arr.sum(axis=2) < 150)
        x0, x1 = int(d["cx"]) - 60, int(d["cx"]) + 60
        ys = np.where(ink[:, x0:x1].any(axis=1))[0]
        out.append({"f": f, "cy": round(d["cy"], 1),
                    "diam": round(d["diam"], 1), "area": d["area"],
                    "foot_y": int(ys.max()) if len(ys) else None})
    return out


def puddle(job, f):
    # R20 method: puddle px in Loop 02 #0 (mask from probe_staging).
    # Reuse the R20 probe's puddle definition: re-derive from the
    # R20 JSON method -- dark reflective ellipse band. Here: count
    # pixels in the known puddle ROI matching the puddle tone.
    a = np.asarray(Image.open(
        BASE / job / "frames" / "shot_000" / f"f{f:04d}.png"
        ).convert("RGB")).astype(int)
    return a


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def main():
    res = {}
    # Squash: R20 vs R21 cy series + diameter + foot plant.
    s20 = squash("req_c15fc20a2a07")
    s21 = squash("req_92bfac980854")
    res["squash_R20"] = s20
    res["squash_R21"] = s21
    print("R20 cy:", [r["cy"] for r in s20[:37]])
    print("R21 cy:", [r["cy"] for r in s21[:37]])
    print("cy diff R21-R20:", [round(b["cy"] - a["cy"], 1)
                               for a, b in zip(s20, s21)])
    print("R21 diam min/max:", min(r["diam"] for r in s21),
          max(r["diam"] for r in s21),
          "foot_y:", sorted(set(r["foot_y"] for r in s21)))
    print("R20 diam min/max:", min(r["diam"] for r in s20),
          max(r["diam"] for r in s20))
    # Puddle: compare #0 frames directly R20 vs R21 at f0/f30/f60
    # outside the character region (puddle is environment; the
    # turn changes only character pixels). Report full-frame diff
    # + puddle-band diff (rows 850-1080, cols 0-900).
    for f in (0, 30, 60):
        a = np.asarray(Image.open(
            BASE / "req_9525d57a99ee" / "frames" / "shot_000"
            / f"f{f:04d}.png"))
        b = np.asarray(Image.open(
            BASE / "req_7fb12d9d28be" / "frames" / "shot_000"
            / f"f{f:04d}.png"))
        d = np.any(a != b, axis=2)
        res[f"puddle_frame_f{f}"] = {
            "full_diff": int(d.sum()),
            "band_diff": int(d[850:1080, 0:900].sum())}
        print(f"#0 f{f}: full diff {int(d.sum())}, "
              f"puddle-band diff {int(d[850:1080, 0:900].sum())}")
    # JSON / voice / audit identity.
    pairs = [("req_c15fc20a2a07", "req_92bfac980854"),
             ("req_9525d57a99ee", "req_7fb12d9d28be")]
    for old, new in pairs:
        ident = {}
        for name in ("subtitles.json", "timeline.json",
                     "voices_manifest.json", "character_design.json",
                     "contact_audit.json",
                     "staging_duplication_audit.json",
                     "camera_accounting.json", "action_events.json"):
            po, pn = BASE / old / name, BASE / new / name
            ident[name] = (sha(po) == sha(pn)) if po.exists() and pn.exists() else None
        # Voice files.
        vo = sorted((BASE / old / "voices").glob("*"))
        vn = sorted((BASE / new / "voices").glob("*"))
        vident = [v.name for v in vo] == [v.name for v in vn] and all(
            sha(a) == sha(b) for a, b in zip(vo, vn))
        vm = json.loads((BASE / new / "voices_manifest.json").read_text())
        ident["voices_byte_identical"] = vident
        ident["voices_manifest_cache"] = vm.get("cache")
        ident["voices_manifest_lines_cached"] = [
            (l.get("cached"), l.get("cache_key", "")[:12])
            for l in vm.get("lines", vm.get("voices", []))]
        res[f"identity_{new}"] = ident
        print(new, json.dumps(ident, indent=1, default=str))
    json.dump(res, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
