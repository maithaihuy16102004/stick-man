"""Voice provider backed by the /opt/hatch/bin/tts CLI (shared engine).

Production wants VieNeu-TTS (stage 9), but the `vieneu` package is not
installed on this Linux VM — so the provider synthesises real Vietnamese
speech with the same CLI the v3/v4 narrations used, and the orchestrator
records it as an injected provider. On Mai's Windows machine the real
VieNeu provider replaces this without changing the pipeline: it maps the
script's VOICE_IDs directly to VieNeu voices.

P8 (visual recovery): every job records a voices manifest
(job_dir/voices_manifest.json) stating the actual engine, the voice used
for every line, the script VOICE_ID behind it, and the loudness
normalisation applied. No voice substitution is ever silent: when two
characters share one VM voice, the manifest says so, with the reason.

Voice assignment (VM stand-in only): speakers are grouped by the gender
of their voice_hint, and distinct script VOICE_IDs within a group get
distinct CLI voices from a small pool of KNOWN voices (the CLI exposes
no voice list, so no ID outside this pool is ever invented). When a
group has more distinct VOICE_IDs than pool voices, voices are reused
and the reuse is recorded as a warning in the manifest. The narrator
voice is reserved for an actual narrator speaker; first-person scripts
have none, so the voice stays in the pool.

Each line is synthesised at speed 100 (1.00x, never sped up) with
--language vi, decoded to 48 kHz mono WAV, RMS-normalised to the voice
target (peak-guarded, never clipped), and measured. Returns exactly one
WAV per input line, in order.

Prosody (``prosody=True``, Mai's 2026-11-17 order): a line whose
voice_prosody plan is not plain is synthesised phrase by phrase, each
phrase at its planned speed with real silence gaps between phrases,
then stitched. Phrase WAVs reuse the whole-line cache (same
``cache_key`` with the phrase text + speed); the stitched line has its
own ``prosody_cache_key``. Plain plans take the old whole-line path,
byte-identical. Each phrase is normalised on its own; the stitched
file is NOT re-normalised (re-measuring over the gaps would inflate
the gain). The plan is recorded in the manifest per line.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from .voice_prosody import phrase_plan, plan_is_plain

TTS_BIN = "/opt/hatch/bin/tts"
NARRATOR_VOICE = "avocado_v2:MAI_01"
MALE_VOICE = "avocado_v2:ronan"
FEMALE_VOICE = "avocado_v2:paloma"
DEFAULT_VOICE = "avocado_v2:MAI_03"

#: Known CLI voices only (the CLI exposes no voice list). Pools are
#: ordered by first-seen assignment; the narrator voice joins the
#: female pool only when no narrator speaker exists (first-person
#: scripts), so a narrator never shares a voice with a character.
MALE_POOL = (MALE_VOICE, DEFAULT_VOICE)
FEMALE_POOL = (FEMALE_VOICE, NARRATOR_VOICE)
UNKNOWN_POOL = (DEFAULT_VOICE, MALE_VOICE, FEMALE_VOICE, NARRATOR_VOICE)

ENGINE_LABEL = ("tts_cli (/opt/hatch/bin/tts, Meta Shortwave) — "
                "VM stand-in, NOT VieNeu-TTS")

#: Voice loudness target (ffmpeg volumedetect mean_volume) + guards.
VOICE_TARGET_DB = -20.0
VOICE_MAX_GAIN_DB = 12.0
VOICE_PEAK_CEILING_DB = -1.0

#: Cache version: bump when anything affecting the synthesised
#: bytes changes (engine, CLI flags, normalisation). Part of
#: every cache key, so old entries never shadow new behaviour.
CACHE_VERSION = 1


def default_cache_dir() -> Path:
    """Shared voice cache dir (XDG-style, outside the repo so a
    GitHub push never carries cached audio). Overridable with
    AI_CLIP_TTS_CACHE; the value "off" disables the cache."""
    override = os.environ.get("AI_CLIP_TTS_CACHE", "")
    if override:
        return Path(override)
    return Path.home() / ".cache" / "ai_clip_studio" / "tts"


def cache_key(*, voice: str, text: str, speed: int = 100,
              language: str = "vi",
              target_db: float = VOICE_TARGET_DB,
              max_gain_db: float = VOICE_MAX_GAIN_DB,
              peak_ceiling_db: float = VOICE_PEAK_CEILING_DB) -> str:
    """Content key for one synthesised line: every input that
    affects the cached bytes, so identical inputs always hit
    the same entry and any change misses honestly."""
    payload = json.dumps({
        "v": CACHE_VERSION, "engine": "tts_cli",
        "voice": voice, "text": text, "speed": speed,
        "language": language, "target_db": target_db,
        "max_gain_db": max_gain_db,
        "peak_ceiling_db": peak_ceiling_db,
    }, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def prosody_cache_key(*, voice: str, text: str, plan: list) -> str:
    """Content key for one prosody-stitched line: voice + full text +
    the whole phrase plan (speeds and gaps). A plan change misses
    honestly; phrase WAVs inside reuse ``cache_key``."""
    payload = json.dumps({
        "v": CACHE_VERSION, "engine": "tts_cli_prosody",
        "voice": voice, "text": text, "plan": plan,
    }, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _synthesize_wav(*, voice: str, text: str, speed: int, mp3: Path,
                    wav: Path, label: str) -> None:
    """One CLI synthesis + decode to 48 kHz mono WAV. Raises on any
    failure — never a silent placeholder."""
    r = subprocess.run(
        [TTS_BIN, "speak", "--language", "vi", "--speed", str(speed),
         "--voice", voice, "--output", str(mp3), "--text-stdin"],
        input=text.encode("utf-8"), capture_output=True, timeout=180)
    if r.returncode != 0 or not mp3.exists() or mp3.stat().st_size < 1000:
        raise RuntimeError(
            f"TTS failed for {label}: "
            f"{r.stderr.decode('utf-8', 'replace')[:300]}")
    r2 = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mp3),
         "-ac", "1", "-ar", "48000", str(wav)],
        capture_output=True, text=True, timeout=60)
    if r2.returncode != 0 or not wav.exists():
        raise RuntimeError(
            f"ffmpeg decode failed for {label}: {r2.stderr[:300]}")


def _silence_wav(duration_s: float, gaps_dir: Path) -> Path:
    """Deterministic silence WAV (48 kHz mono) for one gap duration.

    One file per distinct duration, shared by every line in the job.
    """
    gaps_dir.mkdir(parents=True, exist_ok=True)
    path = gaps_dir / f"gap_{int(round(duration_s * 1000)):04d}ms.wav"
    if path.exists() and path.stat().st_size >= 1000:
        return path
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         "anullsrc=r=48000:cl=mono", "-t", f"{duration_s:.3f}",
         "-ac", "1", "-ar", "48000", str(path)],
        capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not path.exists():
        raise RuntimeError(f"silence gap failed ({duration_s}s): "
                           f"{r.stderr[:300]}")
    return path


def _stitch_segments(segments: list[Path], out_wav: Path) -> None:
    """Concatenate phrase + gap WAVs (all 48 kHz mono, same codec)
    with the ffmpeg concat demuxer, stream-copied."""
    list_path = out_wav.with_suffix(".concat.txt")
    list_path.write_text(
        "".join(f"file '{p}'\n" for p in segments), encoding="utf-8")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", str(list_path), "-c", "copy", str(out_wav)],
        capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not out_wav.exists():
        raise RuntimeError(f"phrase stitch failed: {r.stderr[:300]}")


def _gender_of_hint(voice_hint: str = "") -> str:
    """'female' | 'male' | 'unknown' from a voice hint.

    Female is checked FIRST: a bare "nam" substring misfires on
    "giọng nữ miền Nam" (southern female voice). Male fires only on
    the explicit phrase "giọng nam", the word "nam" alone, or male
    markers — never on a bare "nam" substring ("Việt Nam", "năm").
    derive_voice_hint returns exactly "giọng nam" / "giọng nữ" / "",
    so the phrase checks cover every adapter-produced hint.
    """
    hint = (voice_hint or "").lower()
    if "nữ" in hint or "female" in hint or "giọng chị" in hint:
        return "female"
    if ("giọng nam" in hint or "nam tính" in hint
            or "đàn ông" in hint or "male" in hint
            or hint.strip() == "nam"):
        return "male"
    return "unknown"


def voice_for(speaker: str, voice_hint: str = "") -> str:
    """Single-voice resolution (backward compatible).

    Prefer resolve_voice_assignment for multi-speaker jobs: it keeps
    distinct script voices distinct instead of collapsing every male
    speaker onto one voice.
    """
    if speaker == "narrator":
        return NARRATOR_VOICE
    gender = _gender_of_hint(voice_hint)
    if gender == "female":
        return FEMALE_VOICE
    if gender == "male":
        return MALE_VOICE
    return DEFAULT_VOICE


def resolve_voice_assignment(speakers, *, voice_hints=None,
                             voice_ids=None):
    """Assign one CLI voice per speaker, keeping distinct script
    VOICE_IDs distinct within each gender group.

    ``speakers`` is the first-seen order of speaker names (line order).
    Returns (assignment, warnings): assignment maps speaker ->
    {"voice", "script_voice_id", "voice_hint", "gender"}; warnings
    lists every voice reuse (pool exhausted) in plain language.
    Deterministic: same inputs, same assignment.
    """
    hints = voice_hints or {}
    ids = voice_ids or {}
    has_narrator = "narrator" in speakers
    pools = {
        "male": list(MALE_POOL),
        "female": [v for v in FEMALE_POOL
                   if not (has_narrator and v == NARRATOR_VOICE)],
        "unknown": [v for v in UNKNOWN_POOL
                    if not (has_narrator and v == NARRATOR_VOICE)],
    }
    used: dict[tuple[str, str], str] = {}
    counters: dict[str, int] = {}
    warnings: list[str] = []
    assignment: dict[str, dict] = {}
    for speaker in speakers:
        if speaker == "narrator":
            assignment[speaker] = {
                "voice": NARRATOR_VOICE, "script_voice_id": "",
                "voice_hint": hints.get(speaker, ""), "gender": "narrator"}
            continue
        hint = hints.get(speaker, "")
        gender = _gender_of_hint(hint)
        script_id = str(ids.get(speaker) or "")
        # Placeholder ids are the ABSENCE of a voice id, not an id:
        # every character with VOICE: NONE must NOT collapse onto one
        # voice. Only a real id shares a voice across speakers.
        dedup_id = "" if script_id.strip().upper() in (
            "", "NONE", "AUTO") else script_id
        key = (gender, dedup_id or speaker)
        if key in used:
            voice = used[key]
        else:
            pool = pools[gender]
            slot = counters.get(gender, 0)
            counters[gender] = slot + 1
            voice = pool[slot % len(pool)]
            if slot >= len(pool):
                warnings.append(
                    f"voice reuse: {speaker} (VOICE_ID "
                    f"{script_id or '(none)'}) shares {voice} with "
                    f"another {gender} voice — the VM pool holds "
                    f"{len(pool)} {gender} voices; the VieNeu "
                    f"provider maps VOICE_IDs directly")
            used[key] = voice
        assignment[speaker] = {
            "voice": voice, "script_voice_id": script_id,
            "voice_hint": hint, "gender": gender}
    return assignment, warnings


def _wav_levels(path: Path) -> tuple[float | None, float | None]:
    """(mean_volume dB, max_volume dB) via ffmpeg volumedetect."""
    r = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(path), "-vn",
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60)
    mean_db = None
    max_db = None
    for line in (r.stderr or "").splitlines():
        m = re.search(r"mean_volume:\s*(-?[\d.]+|-\s*inf)", line)
        if m:
            try:
                mean_db = float(m.group(1))
            except ValueError:
                mean_db = -120.0
        m = re.search(r"max_volume:\s*(-?[\d.]+|-\s*inf)", line)
        if m:
            try:
                max_db = float(m.group(1))
            except ValueError:
                max_db = -120.0
    return mean_db, max_db


def _normalize_wav(path: Path, *, target_db: float = VOICE_TARGET_DB,
                   max_gain_db: float = VOICE_MAX_GAIN_DB,
                   peak_ceiling_db: float = VOICE_PEAK_CEILING_DB
                   ) -> dict:
    """RMS-normalise one WAV to ``target_db`` mean volume.

    Gain is capped at ``max_gain_db`` and reduced when the peak would
    exceed ``peak_ceiling_db`` (never clipped). Silence (mean -120)
    is left untouched and reported. Returns the measurement record;
    the file is rewritten in place only when |gain| >= 0.1 dB.
    """
    mean_db, max_db = _wav_levels(path)
    record = {"mean_db_before": mean_db, "max_db_before": max_db,
              "gain_db": 0.0, "capped": False, "target_db": target_db}
    if mean_db is None or mean_db <= -90.0:
        # volumedetect reports digital silence as -91.0 dB (its
        # 16-bit floor), not -inf; anything at/below -90 dB mean is
        # effectively silent and must never be amplified.
        record["note"] = "silence or unreadable levels; left untouched"
        return record
    gain = target_db - mean_db
    if gain > max_gain_db:
        gain = max_gain_db
        record["capped"] = True
    if max_db is not None:
        headroom = peak_ceiling_db - max_db
        if gain > headroom:
            gain = headroom
            record["capped"] = True
    if abs(gain) < 0.1:
        record["mean_db_after"] = mean_db
        record["max_db_after"] = max_db
        return record
    tmp = path.with_suffix(".norm.wav")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(path),
         "-af", f"volume={10.0 ** (gain / 20.0):.6f}",
         "-ac", "1", "-ar", "48000", str(tmp)],
        capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not tmp.exists():
        raise RuntimeError(f"voice normalisation failed: {r.stderr[:300]}")
    tmp.replace(path)
    mean_after, max_after = _wav_levels(path)
    record.update({"gain_db": round(gain, 2),
                   "mean_db_after": mean_after,
                   "max_db_after": max_after})
    return record


def tts_cli_provider(lines, job_dir: Path, *,
                     voice_hints: dict[str, str] | None = None,
                     voice_ids: dict[str, str] | None = None,
                     cache_dir: Path | None | bool = None,
                     prosody: bool = False
                     ) -> list[Path]:
    """Synthesise one real WAV per line. `lines` are TimelineLine objects
    (or dicts with text/speaker). Raises on any failure — never returns a
    silent placeholder. Writes job_dir/voices_manifest.json (P8).

    Round 20: identical (voice, text) lines reuse a cached
    normalised WAV (see cache_key), pinning voice durations so
    the audio-driven timeline is stable across renders. Pass
    ``cache_dir=False`` to disable; ``None`` uses
    default_cache_dir() (AI_CLIP_TTS_CACHE overrides it, and
    the value "off" disables the cache).

    ``prosody=True`` synthesises non-plain lines phrase by phrase
    (see the module docstring); plain plans keep the whole-line
    path exactly.
    """
    job_dir = Path(job_dir)
    out_dir = job_dir / "voices"
    out_dir.mkdir(parents=True, exist_ok=True)
    if cache_dir is None:
        cache_dir = default_cache_dir()
    if cache_dir is False or str(cache_dir) == "off":
        cache_path = None
    else:
        cache_path = Path(cache_dir)
    cache_hits = 0
    hints = voice_hints or {}
    ids = voice_ids or {}
    parsed = []
    speakers: list[str] = []
    for line in lines:
        if isinstance(line, dict):
            text = line["text"]
            speaker = line.get("speaker", "narrator")
        else:  # TimelineLine dataclass
            text = line.text
            speaker = line.speaker
        parsed.append((text, speaker))
        if speaker not in speakers:
            speakers.append(speaker)
    assignment, warnings = resolve_voice_assignment(
        speakers, voice_hints=hints, voice_ids=ids)
    wavs: list[Path] = []
    line_records = []
    for i, (text, speaker) in enumerate(parsed, 1):
        voice = assignment[speaker]["voice"]
        wav = out_dir / f"line{i:02d}_{speaker}.wav"
        plan = phrase_plan(text) if prosody else None
        if plan and not plan_is_plain(plan):
            pkey = (prosody_cache_key(voice=voice, text=text, plan=plan)
                    if cache_path else None)
            pcached = (cache_path / f"{pkey}.wav") if pkey else None
            if pcached is not None and pcached.exists() \
                    and pcached.stat().st_size >= 1000:
                shutil.copyfile(pcached, wav)
                cache_hits += 1
                wavs.append(wav)
                line_records.append({
                    "line": i, "speaker": speaker, "voice": voice,
                    "script_voice_id":
                        assignment[speaker]["script_voice_id"],
                    "voice_hint": assignment[speaker]["voice_hint"],
                    "wav": str(wav), "cached": True, "cache_key": pkey,
                    "prosody": plan,
                    "normalisation": {
                        "note": "cached stitched prosody WAV; "
                                "phrases normalised before stitching"}})
                continue
            # Phrase synthesis with a merge fallback: the TTS backend
            # deterministically rejects a few short fragments
            # ("quét sân." fails at every speed, while "Tôi quét
            # sân." and the merged "quét sân. Hóa ra ..." succeed
            # -- verified against the live CLI 2026-11-17). When a
            # phrase fails, merge it with its neighbour (forward
            # preferred: following context is what unblocks the
            # backend, and the pause before the failing phrase is
            # kept) and synthesise the merged text once. Merging
            # only ever concatenates adjacent approved phrases --
            # no word is added, removed, or reordered -- and each
            # merge strictly shortens the entry list, so the loop
            # terminates; a merged phrase that still fails raises
            # as before. Merges are recorded on the line record.
            entries = [dict(e) for e in plan]
            segments: list[Path] = []
            phrase_norms = []
            merges: list[str] = []
            j = 0
            while j < len(entries):
                entry = entries[j]
                pwav = out_dir / f"line{i:02d}_{speaker}_p{j}.wav"
                pmp3 = out_dir / f"line{i:02d}_{speaker}_p{j}.mp3"
                jkey = (cache_key(voice=voice, text=entry["text"],
                                  speed=entry["speed"])
                        if cache_path else None)
                jcached = (cache_path / f"{jkey}.wav") if jkey else None
                if jcached is not None and jcached.exists() \
                        and jcached.stat().st_size >= 1000:
                    shutil.copyfile(jcached, pwav)
                    phrase_norms.append({"cached": True,
                                         "cache_key": jkey})
                else:
                    try:
                        _synthesize_wav(
                            voice=voice, text=entry["text"],
                            speed=entry["speed"], mp3=pmp3, wav=pwav,
                            label=f"line {i} phrase {j} ({speaker})")
                    except RuntimeError:
                        if len(entries) == 1:
                            raise
                        if j + 1 < len(entries):
                            merged = dict(entry)
                            merged["text"] = (entry["text"] + " " +
                                              entries[j + 1]["text"])
                            merges.append(merged["text"])
                            entries[j] = merged
                            del entries[j + 1]
                        else:
                            # Last phrase: merge backward into the
                            # already-built previous segment (pop
                            # its wav, its gap, and its norm entry;
                            # the re-processed merged entry
                            # re-adds the gap itself).
                            prev = entries[j - 1]
                            merged = dict(prev)
                            merged["text"] = (prev["text"] + " " +
                                              entry["text"])
                            merges.append(merged["text"])
                            segments.pop()
                            if segments and segments[-1].parent.name \
                                    == "_gaps":
                                segments.pop()
                            phrase_norms.pop()
                            entries[j - 1] = merged
                            del entries[j]
                            j -= 1
                        continue
                    phrase_norms.append(_normalize_wav(pwav))
                    if jcached is not None:
                        try:
                            cache_path.mkdir(parents=True, exist_ok=True)
                            tmp = cache_path / f".{jkey}.tmp.wav"
                            shutil.copyfile(pwav, tmp)
                            tmp.replace(jcached)
                        except OSError:
                            pass
                if j > 0 and entry["gap_before_s"] > 0:
                    segments.append(_silence_wav(entry["gap_before_s"],
                                                 out_dir / "_gaps"))
                segments.append(pwav)
                j += 1
            _stitch_segments(segments, wav)
            if pcached is not None:
                try:
                    cache_path.mkdir(parents=True, exist_ok=True)
                    tmp = cache_path / f".{pkey}.tmp.wav"
                    shutil.copyfile(wav, tmp)
                    tmp.replace(pcached)
                except OSError:
                    pass
            wavs.append(wav)
            line_records.append({
                "line": i, "speaker": speaker, "voice": voice,
                "script_voice_id": assignment[speaker]["script_voice_id"],
                "voice_hint": assignment[speaker]["voice_hint"],
                "wav": str(wav), "cached": False, "cache_key": pkey,
                "prosody": plan,
                "prosody_merges": merges,
                "normalisation": {
                    "note": "phrases normalised individually; "
                            "stitched file not re-normalised",
                    "per_phrase": phrase_norms}})
            continue
        key = cache_key(voice=voice, text=text) if cache_path else None
        cached_wav = (cache_path / f"{key}.wav") if key else None
        if cached_wav is not None and cached_wav.exists() \
                and cached_wav.stat().st_size >= 1000:
            shutil.copyfile(cached_wav, wav)
            cache_hits += 1
            wavs.append(wav)
            line_records.append({
                "line": i, "speaker": speaker,
                "voice": voice,
                "script_voice_id": assignment[speaker]["script_voice_id"],
                "voice_hint": assignment[speaker]["voice_hint"],
                "wav": str(wav), "cached": True, "cache_key": key,
                "normalisation": {"note": "cached normalised WAV; "
                                          "not re-synthesised"}})
            continue
        mp3 = out_dir / f"line{i:02d}_{speaker}.mp3"
        _synthesize_wav(voice=voice, text=text, speed=100,
                        mp3=mp3, wav=wav,
                        label=f"line {i} ({speaker})")
        norm = _normalize_wav(wav)
        if cached_wav is not None:
            # Best-effort atomic store: a cache failure must
            # never fail the job.
            try:
                cache_path.mkdir(parents=True, exist_ok=True)
                tmp = cache_path / f".{key}.tmp.wav"
                shutil.copyfile(wav, tmp)
                tmp.replace(cached_wav)
            except OSError:
                pass
        wavs.append(wav)
        line_records.append({
            "line": i, "speaker": speaker,
            "voice": voice,
            "script_voice_id": assignment[speaker]["script_voice_id"],
            "voice_hint": assignment[speaker]["voice_hint"],
            "wav": str(wav), "cached": False, "cache_key": key,
            "normalisation": norm})
    manifest = {
        "engine": ENGINE_LABEL,
        "engine_note": ("The VM stand-in synthesises Vietnamese via the "
                        "shared TTS CLI. On Mai's Windows machine the "
                        "VieNeu provider replaces this module and maps "
                        "each script VOICE_ID to its VieNeu voice "
                        "directly; the script_voice_id column is the "
                        "key that mapping uses."),
        "assignment": assignment,
        "reuse_warnings": warnings,
        "distinct_voices_used": len({a["voice"]
                                     for a in assignment.values()}),
        "speakers": speakers,
        "lines": line_records,
        "normalisation_target_db": VOICE_TARGET_DB,
        "cache": {"dir": str(cache_path) if cache_path else None,
                  "hits": cache_hits,
                  "misses": len(line_records) - cache_hits},
    }
    (job_dir / "voices_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8")
    return wavs
