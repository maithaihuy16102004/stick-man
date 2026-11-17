"""Probe: inscription texture paste on a machine-staged anchor prop.

Scans job-3's compiled events for (shot, prop) pairs, renders
candidate shots with and without an inscription spec, and diffs
the frames: a staged anchor shows a compact dark-ink diff region
(the pasted texture). Then renders TWIN shots -- same staging,
same resolved inscription text, different spec provenance -- and
asserts full-frame pixel identity (the "identical inscription"
requirement, end to end through the renderer).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

HOME = Path.home()
JOB = HOME / "workspace/agent/jobs/req_3ce33e500bb4"
OUT = HOME / "workspace/acceptance_loop/inscription_probe"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HOME / "workspace/agent"))

from ai_clip_studio.product_renderer import _render_shot  # noqa: E402

TEXT = "齊天大聖到此一遊"


def _load():
    package = json.loads((JOB / "scene_package.json").read_text())
    package["compiled_actions"] = json.loads(
        (JOB / "action_events.json").read_text())
    package["scene_graph"] = json.loads((JOB / "scene_graph.json").read_text())
    package["reference_popups"] = []
    package["meme_overlays"] = []
    job = json.loads((JOB / "job.json").read_text())
    return package, job


def _candidates(package, job):
    """(shot_index, prop_id) pairs from events overlapping shots.

    The subject carries the PROP id (what the adapter writes);
    the renderer resolves it to the machine's slug key.
    """
    events = package["compiled_actions"]
    if isinstance(events, dict):
        events = events.get("events", [])
    slug_to_prop = {}
    name_to_prop = {str(p.get("name")): str(p.get("id"))
                    for p in (package.get("v1_props") or [])
                    if p.get("id") and p.get("name")}
    for p in package.get("props") or []:
        prop_id = name_to_prop.get(str(p.get("name")))
        if prop_id:
            slug_to_prop[str(p.get("id"))] = prop_id
    # The renderer matches events by shot_id == directive_shot_id
    # (_shot_action_events), never by time overlap alone. Only
    # staging verbs (PICK_UP/HOLD/...) put the prop in a drawn
    # machine state; a WALK merely mentioning the prop leaves it
    # pocketed, so staging verbs sort first.
    _STAGING = {"PICK_UP", "HOLD", "PLACE", "GRASP", "SHRINK_PROP",
                "EAT", "DRINK", "PRESENT", "GIVE", "THROW", "CARRY"}
    by_directive = {}
    for idx, shot in enumerate(job["shots"]):
        did = shot.get("directive_shot_id")
        if did:
            by_directive.setdefault(did, []).append(idx)
    found = []
    for ev in events:
        pid = ev.get("prop_id")
        if not pid:
            continue
        for idx in by_directive.get(ev.get("shot_id"), []):
            found.append((0 if ev.get("action_type") in _STAGING else 1,
                          idx, slug_to_prop.get(str(pid), str(pid))))
    found.sort()
    seen, unique = set(), []
    for _, idx, pid in found:
        if (idx, pid) not in seen:
            seen.add((idx, pid))
            unique.append((idx, pid))
    return unique


def _render(package, job, idx, out_dir, inscription, subject):
    shot = dict(job["shots"][idx])
    shot["index"] = idx
    shot["n_frames"] = 12
    shot["directive_subject"] = subject
    if inscription is None:
        shot.pop("inscription", None)
    else:
        shot["inscription"] = inscription
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(out_dir)})
    frame = out_dir / ("shot_%03d" % idx) / "f0006.png"
    return frame, report.get("prop_draws")


def _diff_stats(with_path, without_path):
    a = Image.open(with_path).convert("RGB")
    b = Image.open(without_path).convert("RGB")
    diff = ImageChops.difference(a, b).convert("L")
    bbox = diff.getbbox()
    hist = diff.histogram()
    changed = sum(hist[30:])
    return changed, bbox


def main() -> int:
    package, job = _load()
    pairs = _candidates(package, job)
    print(f"{len(pairs)} (shot, prop) candidates")
    staged = None
    for idx, pid in pairs[:10]:
        subject = f"CHAR_001, {pid}"
        spec = {"text": TEXT}
        with_p, draws = _render(package, job, idx,
                                OUT / f"cand_{idx}_{pid}", spec, subject)
        without_p, _ = _render(package, job, idx,
                               OUT / f"cand_{idx}_{pid}_plain", None,
                               subject)
        changed, bbox = _diff_stats(with_p, without_p)
        print(f"shot {idx} {pid}: draws={draws} changed={changed} "
              f"bbox={bbox}")
        if changed > 200 and bbox is not None:
            staged = (idx, pid, subject)
            break
    if staged is None:
        print("NO STAGED ANCHOR FOUND among tried candidates")
        return 1
    idx, pid, subject = staged
    spec_a = {"text": TEXT, "store_for": ["SC19"],
              "identical_required": True}
    spec_b = {"text": TEXT, "same_as": "SC18_SH03",
              "resolved_from": "SC18_SH03"}
    twin_a, _ = _render(package, job, idx, OUT / "twin_a", spec_a,
                        subject)
    twin_b, _ = _render(package, job, idx, OUT / "twin_b", spec_b,
                        subject)
    a = Image.open(twin_a).tobytes()
    b = Image.open(twin_b).tobytes()
    print(f"twin frames identical: {a == b} "
          f"(shot {idx}, anchor {pid})")
    return 0 if a == b else 1


if __name__ == "__main__":
    raise SystemExit(main())
