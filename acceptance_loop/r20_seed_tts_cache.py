"""One-off: seed the TTS cache from the R19 job voices so R20
renders reuse byte-identical audio (no timeline re-flow).

Each line is verified before seeding: the wav must exist, be
>= 1000 bytes, and its ffprobe duration must match the
timeline's recorded duration within 0.05 s. Unverified lines
are skipped, never seeded.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.tts_cli_provider import cache_key, default_cache_dir

JOBS = ["req_020fca22ae34", "req_db6a67ff9ca3"]
AGENT = Path("/home/hatch/workspace/agent")
cache = default_cache_dir()
cache.mkdir(parents=True, exist_ok=True)
print("cache dir:", cache)

seeded, skipped = 0, 0
for job in JOBS:
    jd = AGENT / "jobs" / job
    timeline = json.loads((jd / "timeline.json").read_text(encoding="utf-8"))
    manifest = json.loads((jd / "voices_manifest.json").read_text(encoding="utf-8"))
    voices = {rec["line"]: rec["voice"] for rec in manifest["lines"]}
    for line in timeline["lines"]:
        idx = line["line_index"]
        wav = Path(line["wav"])
        voice = voices[idx]
        key = cache_key(voice=voice, text=line["text"])
        dest = cache / f"{key}.wav"
        ok = wav.exists() and wav.stat().st_size >= 1000
        dur = None
        if ok:
            r = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(wav)],
                capture_output=True, text=True, timeout=30)
            try:
                dur = float(r.stdout.strip())
            except ValueError:
                dur = None
            ok = dur is not None and abs(dur - float(line["duration"])) <= 0.05
        if not ok:
            print(f"SKIP {job} line {idx}: exists={wav.exists()} dur={dur} timeline={line['duration']}")
            skipped += 1
            continue
        if dest.exists() and dest.stat().st_size == wav.stat().st_size:
            print(f"already cached {job} line {idx} ({voice})")
            continue
        shutil.copyfile(wav, dest)
        print(f"seeded {job} line {idx} ({voice}) dur={dur}")
        seeded += 1
print(f"seeded={seeded} skipped={skipped} total_entries={len(list(cache.glob('*.wav')))}")
