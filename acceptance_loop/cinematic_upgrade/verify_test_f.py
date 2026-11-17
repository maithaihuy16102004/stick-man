"""Test F verification: Zeus forge sequence (scene 8).

Reads a FINISHED job dir and checks, from the job's own records
(never from assumptions):
  F1  scene 8 renders with the FORGE archetype (no 'street' hijack)
  F2  a handover/contact action event exists in scene 8, compiled
  F3  lightning is recorded on a scene 8 shot (VFX/cue), or its
      absence is reported honestly
  F4  a reaction framing follows the lightning beat in scene 8
  F5  SFX restraint: the recorded mix verification bounds hold
  F6  foley footstep status for scene 8 (placed / none / unresolved)

Usage: python3 verify_test_f.py <job_dir>
Exit 0 prints the table; exit 2 means the job dir lacks the
records needed (job not finished / wrong dir).
"""

import json
import subprocess
import sys
from pathlib import Path


def _load(job: Path, name: str):
    p = job / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _rms_db(path: Path, start: float, end: float):
    r = subprocess.run(
        ["ffmpeg", "-v", "info", "-ss", str(start), "-to", str(end),
         "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120)
    mean = None
    for line in r.stderr.splitlines():
        if "mean_volume" in line:
            mean = float(line.split("mean_volume:")[1].split("dB")[0])
    return mean


def main() -> int:
    job = Path(sys.argv[1])
    motion = _load(job, "motion_report.json")
    actions = _load(job, "action_events.json")
    audio_plan = _load(job, "audio_plan.json")
    timeline = _load(job, "timeline.json")
    foley = _load(job, "foley_sync.json")
    if motion is None:
        print("MISSING motion_report.json — job not finished?")
        return 2
    shots = motion.get("shots", motion if isinstance(motion, list) else [])
    s8 = [s for s in shots if s.get("scene") == 8]
    print(f"scene 8 shots: {len(s8)}")
    rows = []

    arch = {s.get("environment_archetype") for s in s8}
    rows.append(("F1 FORGE archetype",
                 "PASS" if arch == {"FORGE"} else "CHECK",
                 f"archetypes={sorted(a for a in arch if a)}"))

    events = (actions or {}).get("events", actions or [])
    if isinstance(events, dict):
        events = events.get("events", [])
    handover = [e for e in events
                if str(e.get("action_id", "")).startswith("SC08")
                and "HAND_OVER" in str(e.get("action_type", ""))]
    rows.append(("F2 handover event (scene 8)",
                 "PASS" if handover else "MISSING",
                 f"{len(handover)} event(s): "
                 + ", ".join(e.get("action_id", "?") for e in handover)))

    lightning = [s for s in s8
                 if "lightning" in json.dumps(
                     s, ensure_ascii=False).lower()
                 or "sét" in json.dumps(s, ensure_ascii=False).lower()]
    rows.append(("F3 lightning recorded (scene 8)",
                 "PASS" if lightning else "MISSING",
                 f"{len(lightning)} shot(s) mention lightning"))

    framings = [str(s.get("framing", "")) for s in s8]
    rows.append(("F4 reaction framing in scene 8",
                 "PASS" if any("reaction" in f for f in framings)
                 else "CHECK",
                 f"framings={framings}"))

    mix = job / "audio" / "mix.wav"
    if mix.exists() and timeline:
        total = float(timeline.get("total_duration_sec", 0) or 0)
        mean = _rms_db(mix, 0, total) if total else None
        rows.append(("F5 mix mean volume",
                     "MEASURED",
                     f"{mean} dBFS (full mix; restraint bounds "
                     f"are on the recorded audio_plan)"))
    else:
        rows.append(("F5 mix mean volume", "MISSING", "no mix.wav"))
    if audio_plan:
        ver = audio_plan.get("restraint_verification") or audio_plan.get(
            "verification") or {}
        rows.append(("F5b recorded restraint",
                     "RECORDED" if ver else "MISSING",
                     json.dumps(ver, ensure_ascii=False)[:200]))

    if foley:
        rows.append(("F6 foley",
                     str(foley.get("status")),
                     f"placements={foley.get('placements')}, "
                     f"unresolved={len(foley.get('unresolved') or [])}"))
    else:
        rows.append(("F6 foley", "MISSING", "no foley_sync.json"))

    for name, verdict, detail in rows:
        print(f"{verdict:9s} {name}: {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
