"""Wukong EP001 voice audition (2026-11-16).

Synthesizes the script's most emotional lines through the SAME engine
and flags the pipeline uses (`tts speak --language vi --speed 100`)
plus the provider's own RMS normalisation, so what Mai hears is
exactly what the draft's voice track would sound like. Cache-aware:
uses the provider's cache_key/cache dir, so a real job later reuses
these exact bytes for the same (voice, text).

Ngộ Không is auditioned in BOTH male pool voices (ronan = assigned,
MAI_03 = alternate) so Mai can cast by ear. Other speakers use their
post-fix assigned voices.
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
    TTS_BIN,
    _normalize_wav,
    cache_key,
    default_cache_dir,
)

OUT = Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
           "audition_20261116")
OUT.mkdir(parents=True, exist_ok=True)

# (line_id, voice, note) -- texts come from the parsed doc, verbatim.
CLIPS = [
    ("L001", "avocado_v2:ronan", "Ngộ Không, assigned voice; hook: proud -> embarrassed"),
    ("L034", "avocado_v2:ronan", "Ngộ Không, assigned voice; furious"),
    ("L063", "avocado_v2:ronan", "Ngộ Không, assigned voice; rueful regret"),
    ("L066", "avocado_v2:ronan", "Ngộ Không, assigned voice; desperate shout"),
    ("L001", "avocado_v2:MAI_03", "Ngộ Không, ALTERNATE male voice; hook"),
    ("L034", "avocado_v2:MAI_03", "Ngộ Không, ALTERNATE male voice; furious"),
    ("L063", "avocado_v2:MAI_03", "Ngộ Không, ALTERNATE male voice; regret"),
    ("L066", "avocado_v2:MAI_03", "Ngộ Không, ALTERNATE male voice; shout"),
    ("L016", "avocado_v2:MAI_03", "Bồ Đề, assigned voice; calm mentor"),
    ("L030", "avocado_v2:ronan", "Tiên quan, assigned voice; formal"),
    ("L040", "avocado_v2:paloma", "Tiên nữ, assigned voice; polite"),
    ("L054", "avocado_v2:MAI_03", "Như Lai, assigned voice; serene"),
]


def main() -> None:
    text = Path("/home/hatch/workspace/agent/examples/"
                "wukong_ep001.studio.md").read_text(encoding="utf-8")
    doc = parse_studio_script_v1(text)
    assert not doc.validation_errors, doc.validation_errors[:3]
    by_id = {ln.line_id: ln for ln in doc.spoken_lines}
    cache_dir = default_cache_dir()
    sheet = []
    for line_id, voice, note in CLIPS:
        line = by_id[line_id]
        spoken = line.text
        key = cache_key(voice=voice, text=spoken)
        cached = cache_dir / f"{key}.wav"
        tag = voice.split(":")[1]
        wav = OUT / f"{line_id}_{tag}.wav"
        mp3 = OUT / f"{line_id}_{tag}.mp3"
        cached_hit = cached.exists() and cached.stat().st_size >= 1000
        if cached_hit:
            shutil.copyfile(cached, wav)
        else:
            tmp_mp3 = OUT / f".{line_id}_{tag}.mp3"
            r = subprocess.run(
                [TTS_BIN, "speak", "--language", "vi", "--speed", "100",
                 "--voice", voice, "--output", str(tmp_mp3),
                 "--text-stdin"],
                input=spoken.encode("utf-8"),
                capture_output=True, timeout=180)
            if r.returncode != 0 or not tmp_mp3.exists():
                raise RuntimeError(
                    f"TTS failed {line_id} {voice}: "
                    f"{r.stderr.decode('utf-8', 'replace')[:200]}")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(tmp_mp3),
                 "-ac", "1", "-ar", "48000", str(wav)],
                check=True, capture_output=True, timeout=60)
            tmp_mp3.unlink()
            _normalize_wav(wav)
            try:
                cache_dir.mkdir(parents=True, exist_ok=True)
                tmp = cache_dir / f".{key}.tmp.wav"
                shutil.copyfile(wav, tmp)
                tmp.replace(cached)
            except OSError:
                pass
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(wav),
             "-codec:a", "libmp3lame", "-q:a", "3", str(mp3)],
            check=True, capture_output=True, timeout=60)
        dur = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration", "-of", "csv=p=0", str(wav)],
            check=True, capture_output=True, text=True).stdout.strip()
        sheet.append({"line_id": line_id, "speaker": line.speaker,
                      "voice": voice, "note": note, "text": spoken,
                      "duration_s": round(float(dur), 2),
                      "file": mp3.name, "cache_hit": cached_hit})
        print(f"{line_id} {tag} {dur}s cached={cached_hit}")
    (OUT / "sheet.json").write_text(
        json.dumps(sheet, ensure_ascii=False, indent=2),
        encoding="utf-8")
    lines = ["# Wukong EP001 — voice audition (VM stand-in engine)",
             "",
             "Engine: `tts` CLI (Meta Shortwave), `--language vi --speed 100`,",
             "provider RMS normalisation. NOT VieNeu-TTS. Each clip is",
             "exactly what the draft would sound like for that line/voice.",
             "",
             "| File | Line | Speaker | Voice | Note |",
             "|---|---|---|---|---|"]
    for row in sheet:
        lines.append(f"| {row['file']} | {row['line_id']} | "
                     f"{row['speaker']} | {row['voice']} | {row['note']} |")
    (OUT / "SHEET.md").write_text("\n".join(lines) + "\n",
                                  encoding="utf-8")
    print("sheet written:", len(sheet), "clips")


if __name__ == "__main__":
    main()
