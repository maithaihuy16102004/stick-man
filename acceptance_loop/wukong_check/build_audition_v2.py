"""Wukong EP001 voice audition v2 — phrase prosody (2026-11-17).

Mai's order: speech must carry human emotion and emphasis, never one
flat NPC intonation; a Northern (miền Bắc) voice is what she wants.

Clips go through the SAME functions the pipeline provider calls
(phrase_plan + _synthesize_wav + _normalize_wav + _silence_wav +
_stitch_segments) with the provider's own cache keys, so what Mai
hears is exactly what a prosody-enabled draft would sound like, and a
later job reuses these bytes. Each of 4 V3 lines is rendered in all 4
known VM voices with prosody ON, plus one prosody-OFF control clip
(L001/MAI_03) so the improvement itself can be judged by ear.

The sheet records the derived emotion + phrase plan per clip, and the
two questions for Mai: (1) which voice sounds Northern? (2) does the
prosody version sound more human than the flat control?
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.tts_cli_provider import (
    _normalize_wav,
    _silence_wav,
    _stitch_segments,
    _synthesize_wav,
    cache_key,
    default_cache_dir,
    prosody_cache_key,
)
from ai_clip_studio.voice_prosody import phrase_plan, plan_is_plain

OUT = Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
           "audition_20261117_v2")
OUT.mkdir(parents=True, exist_ok=True)

VOICES = ["avocado_v2:ronan", "avocado_v2:MAI_03",
          "avocado_v2:paloma", "avocado_v2:MAI_01"]
LINE_IDS = ["L001", "L002", "L019", "L051"]
CONTROL = ("L001", "avocado_v2:MAI_03")


def _mp3(wav: Path, mp3: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(wav),
         "-codec:a", "libmp3lame", "-q:a", "3", str(mp3)],
        check=True, capture_output=True, timeout=60)


def _duration(wav: Path) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(wav)],
        check=True, capture_output=True, text=True).stdout.strip())


def _cache_store(cache_dir: Path, key: str, wav: Path) -> None:
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = cache_dir / f".{key}.tmp.wav"
        shutil.copyfile(wav, tmp)
        tmp.replace(cache_dir / f"{key}.wav")
    except OSError:
        pass


def synthesize_clip(voice: str, text: str, tag: str, *,
                    prosody: bool, cache_dir: Path):
    """(wav path, plan or None, cache_hit). Mirrors the provider branch."""
    wav = OUT / f"{tag}.wav"
    plan = phrase_plan(text) if prosody else None
    if plan and not plan_is_plain(plan):
        key = prosody_cache_key(voice=voice, text=text, plan=plan)
        cached = cache_dir / f"{key}.wav"
        if cached.exists() and cached.stat().st_size >= 1000:
            shutil.copyfile(cached, wav)
            return wav, plan, True
        segments: list[Path] = []
        for j, entry in enumerate(plan):
            pwav = OUT / f"{tag}_p{j}.wav"
            pmp3 = OUT / f"{tag}_p{j}.mp3"
            jkey = cache_key(voice=voice, text=entry["text"],
                             speed=entry["speed"])
            jcached = cache_dir / f"{jkey}.wav"
            if jcached.exists() and jcached.stat().st_size >= 1000:
                shutil.copyfile(jcached, pwav)
            else:
                _synthesize_wav(voice=voice, text=entry["text"],
                                speed=entry["speed"], mp3=pmp3, wav=pwav,
                                label=f"{tag} phrase {j}")
                _normalize_wav(pwav)
                _cache_store(cache_dir, jkey, pwav)
            if j > 0 and entry["gap_before_s"] > 0:
                segments.append(_silence_wav(entry["gap_before_s"],
                                             OUT / "_gaps"))
            segments.append(pwav)
        _stitch_segments(segments, wav)
        _cache_store(cache_dir, key, wav)
        return wav, plan, False
    key = cache_key(voice=voice, text=text)
    cached = cache_dir / f"{key}.wav"
    if cached.exists() and cached.stat().st_size >= 1000:
        shutil.copyfile(cached, wav)
        return wav, None, True
    tmp_mp3 = OUT / f".{tag}.mp3"
    _synthesize_wav(voice=voice, text=text, speed=100,
                    mp3=tmp_mp3, wav=wav, label=tag)
    _normalize_wav(wav)
    _cache_store(cache_dir, key, wav)
    return wav, None, False


def main() -> None:
    text = Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
                "WUKONG_EP001_V4.studio.md").read_text(encoding="utf-8")
    doc = parse_studio_script_v1(text)
    assert not doc.validation_errors, doc.validation_errors[:3]
    by_id = {ln.line_id: ln for ln in doc.spoken_lines}
    cache_dir = default_cache_dir()
    sheet = []
    jobs = [(lid, v, True) for lid in LINE_IDS for v in VOICES]
    jobs.append((CONTROL[0], CONTROL[1], False))
    for line_id, voice, prosody in jobs:
        line = by_id[line_id]
        tag = voice.split(":")[1]
        name = f"{line_id}_{tag}_{'prosody' if prosody else 'flat'}"
        wav, plan, hit = synthesize_clip(
            voice, line.text, name, prosody=prosody,
            cache_dir=cache_dir)
        mp3 = OUT / f"{name}.mp3"
        _mp3(wav, mp3)
        dur = _duration(wav)
        sheet.append({
            "line_id": line_id, "speaker": line.speaker,
            "voice": voice, "prosody": prosody,
            "emotion": plan[0]["emotion"] if plan else None,
            "plan": plan, "text": line.text,
            "duration_s": round(dur, 2), "file": mp3.name,
            "cache_hit": hit})
        print(f"{name} {dur:.2f}s cached={hit}")
    (OUT / "sheet.json").write_text(
        json.dumps(sheet, ensure_ascii=False, indent=2),
        encoding="utf-8")
    lines = ["# Wukong EP001 — voice audition v2: phrase prosody",
             "",
             "Engine: `tts` CLI (Meta Shortwave), `--language vi`, provider",
             "RMS normalisation. NOT VieNeu-TTS. `prosody` clips split each",
             "line into phrases at different speeds with real silence gaps;",
             "the `flat` clip is the old whole-line synthesis at speed 100.",
             "",
             "Questions for Mai: (1) which voice sounds Northern (miền Bắc)?",
             "(2) does the prosody version sound more human than flat?",
             "",
             "| File | Line | Voice | Emotion | Plan |",
             "|---|---|---|---|---|"]
    for row in sheet:
        plan_txt = ("flat, speed 100" if not row["plan"] else
                    "; ".join(
                        f"{p['speed']} +{p['gap_before_s']}s"
                        for p in row["plan"]))
        lines.append(f"| {row['file']} | {row['line_id']} | "
                     f"{row['voice']} | {row['emotion']} | {plan_txt} |")
    (OUT / "SHEET.md").write_text("\n".join(lines) + "\n",
                                  encoding="utf-8")
    print("sheet written:", len(sheet), "clips")


if __name__ == "__main__":
    main()
