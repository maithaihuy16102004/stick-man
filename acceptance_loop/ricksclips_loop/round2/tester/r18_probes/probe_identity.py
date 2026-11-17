"""R18 probe: identity + audio/subtitle data checks (read-only).

Compares the R18 jobs against the R17 jobs: script hash, draft
size, subtitles bytes + phrase stats, voice stem md5s, mix/bed
md5s (R12-D2), mp4 verification, QA verdicts, unsupported
actions (from semantic_actions.json / action_events.json).
No listening; no quality inference from these numbers -- they
establish identity and determinism only.
"""
import hashlib
import json
import math
import struct
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
JOBS = {
    "L01_R18": "req_013ab41d5b88",
    "L01_R17": "req_9c93585753df",
    "L02_R18": "req_c9c37b84b269",
    "L02_R17": "req_7107b941a959",
}
BASE = Path("/home/hatch/workspace/agent/jobs")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wav_stats(p):
    with wave.open(str(p), "rb") as w:
        n, fr, ch, sw = w.getnframes(), w.getframerate(), \
            w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if sw == 2:
        a = np.frombuffer(raw, dtype=np.int16).astype(float) / 32768.0
    elif sw == 4:
        a = np.frombuffer(raw, dtype=np.int32).astype(float) / 2147483648.0
    else:
        return {"n_frames": n, "rate": fr, "note": f"sampwidth {sw}"}
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    peak = float(np.abs(a).max()) if len(a) else 0.0
    rms = float(np.sqrt((a ** 2).mean())) if len(a) else 0.0
    return {"n_frames": n, "rate": fr, "dur_s": round(n / fr, 3),
            "peak_db": round(20 * math.log10(peak), 1) if peak else None,
            "rms_db": round(20 * math.log10(rms), 1) if rms else None}


def job_report(tag, jid):
    d = BASE / jid
    rep = {"job": jid}
    rep["draft_bytes"] = (d / "draft.mp4").stat().st_size
    rep["script_md5"] = md5(d / "script.txt")
    man = json.load(open(d / "manifest.json"))
    rep["manifest_script_hash"] = man.get("script_hash") or \
        man.get("script", {}).get("hash")
    rep["manifest_keys"] = sorted(man.keys())
    qa = (d / "QA_REPORT.md").read_text(encoding="utf-8")
    rep["qa_first_lines"] = [ln for ln in qa.splitlines() if ln.strip()][:6]
    mv = json.load(open(d / "mp4_verification.json"))
    rep["mp4_verification"] = mv
    subs = json.load(open(d / "subtitles.json"))
    cues = subs if isinstance(subs, list) else subs.get("cues", [])
    phrases = []
    for c in cues:
        phrases.extend(c.get("phrases", [c]))
    texts = [p if isinstance(p, str) else p.get("text", "") for p in phrases]
    rep["subtitle_md5"] = md5(d / "subtitles.json")
    rep["subtitle_cues"] = len(cues)
    rep["subtitle_phrases"] = len(texts)
    rep["subtitle_max_chars"] = max((len(t) for t in texts), default=0)
    rep["subtitle_keys"] = sorted(subs.keys()) if isinstance(subs, dict) else []
    # Voices + audio stems.
    vdir = d / "voices"
    rep["voice_files"] = sorted(p.name for p in vdir.glob("*.wav")) \
        if vdir.exists() else []
    rep["voice_md5"] = {p.name: md5(p) for p in sorted(vdir.glob("*.wav"))} \
        if vdir.exists() else {}
    adir = d / "audio"
    stems = sorted(adir.glob("*.wav")) if adir.exists() else []
    rep["audio_stems"] = [p.name for p in stems]
    rep["audio_md5"] = {p.name: md5(p) for p in stems}
    rep["audio_stats"] = {}
    for p in stems:
        try:
            rep["audio_stats"][p.name] = wav_stats(p)
        except Exception as exc:  # noqa: BLE001
            rep["audio_stats"][p.name] = {"error": str(exc)}
    vm = d / "voices_manifest.json"
    if vm.exists():
        rep["voices_manifest"] = json.load(open(vm))
    # Unsupported actions: look in the persisted compile outputs.
    uns = None
    for name in ("semantic_actions.json", "semantic_conflicts.json",
                 "action_events.json"):
        p = d / name
        if not p.exists():
            continue
        try:
            obj = json.load(open(p))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict) and "unsupported" in obj:
            uns = obj["unsupported"]
            rep["unsupported_source"] = name
            break
    if uns is not None:
        rep["unsupported_n"] = len(uns)
        rep["unsupported_ids"] = sorted(
            str(u.get("action_id", u)) for u in uns)
    else:
        rep["unsupported_n"] = None
        rep["unsupported_source"] = None
    ev = json.load(open(d / "action_events.json"))
    evs = ev.get("events", ev if isinstance(ev, list) else [])
    rep["n_events"] = len(evs)
    types = {}
    for e in evs:
        types[e.get("action_type")] = types.get(e.get("action_type"), 0) + 1
    rep["event_types"] = types
    return rep


if __name__ == "__main__":
    out = {}
    for tag, jid in JOBS.items():
        out[tag] = job_report(tag, jid)
        r = out[tag]
        print(f"{tag} {jid}: draft={r['draft_bytes']} script_md5={r['script_md5'][:12]} "
              f"subs_md5={r['subtitle_md5'][:12]} cues={r['subtitle_cues']} "
              f"phrases={r['subtitle_phrases']} maxch={r['subtitle_max_chars']} "
              f"events={r['n_events']} unsupported={r['unsupported_n']} "
              f"({r['unsupported_source']})")
        print(f"   voices: {r['voice_files']}")
        print(f"   stems: {r['audio_stems']}")
        for name, st in r["audio_stats"].items():
            print(f"   {name}: {st}")
    # Cross-round comparisons.
    for pair in (("L01_R17", "L01_R18"), ("L02_R17", "L02_R18")):
        a, b = out[pair[0]], out[pair[1]]
        print(f"{pair[0]} vs {pair[1]}: script_same={a['script_md5'] == b['script_md5']} "
              f"subs_same={a['subtitle_md5'] == b['subtitle_md5']}")
        for name in a["voice_md5"]:
            print(f"   voice {name} same={a['voice_md5'].get(name) == b['voice_md5'].get(name)}")
        for name in a["audio_md5"]:
            print(f"   stem {name} same={a['audio_md5'].get(name) == b['audio_md5'].get(name)}")
    with open(OUT / "identity.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote identity.json")
