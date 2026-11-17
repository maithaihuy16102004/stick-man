"""R16 probe 9: audio — stem hashes R16 vs R15 (R12-D2 re-check),
mix levels, subtitles byte-identity, voice stems, SFX presence.
No listening: sync/levels/completeness only.
"""
import hashlib
import json
import math
import wave
from pathlib import Path

import numpy as np

R16 = Path("/home/hatch/workspace/agent/jobs/req_91d34c59d0c3")
R15 = Path("/home/hatch/workspace/agent/jobs/req_fda6b9c59f7e")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r16_probes")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()[:12]


def levels(p):
    w = wave.open(str(p))
    n, sr, sw, ch = w.getnframes(), w.getframerate(), w.getsampwidth(), w.getnchannels()
    raw = w.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16 if sw == 2 else np.int8)
    arr = arr.reshape(-1, ch).mean(axis=1) / (32768.0 if sw == 2 else 128.0)
    peak = 20 * math.log10(max(np.abs(arr).max(), 1e-9))
    rms = 20 * math.log10(max(np.sqrt((arr ** 2).mean()), 1e-9))
    tail = arr[int(58.6 * sr):]
    trms = 20 * math.log10(max(np.sqrt((tail ** 2).mean()), 1e-9))
    return {"peak_db": round(peak, 1), "rms_db": round(rms, 1),
            "tail_db": round(trms, 1), "dur": round(n / sr, 2)}


def main():
    res = {}
    # Audio dir listing both rounds.
    for label, job in (("R15", R15), ("R16", R16)):
        files = sorted((job / "audio").glob("*.wav"))
        res[f"{label}_audio"] = {f.name: md5(f) for f in files}
        print(label, "audio files:", list(res[f"{label}_audio"]), flush=True)
    # Compare hashes.
    names = set(res["R13_audio"]) | set(res["R14_audio"])
    for n in sorted(names):
        a, b = res["R13_audio"].get(n), res["R14_audio"].get(n)
        print(f"{n}: R15={a} R16={b} {'SAME' if a == b else 'DIFF'}")
    res["hash_compare"] = {n: res["R13_audio"].get(n) == res["R14_audio"].get(n)
                           for n in names}
    # Mix levels both rounds.
    for label, job in (("R15", R15), ("R16", R16)):
        res[f"{label}_mix"] = levels(job / "audio" / "mix.wav")
        print(label, "mix:", res[f"{label}_mix"], flush=True)
    # Mix sample-level max diff.
    def samples(p):
        w = wave.open(str(p))
        raw = w.readframes(w.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(float) / 32768.0
    a, b = samples(R15 / "audio" / "mix.wav"), samples(R16 / "audio" / "mix.wav")
    m = min(len(a), len(b))
    res["mix_max_sample_diff"] = round(float(np.abs(a[:m] - b[:m]).max()), 3)
    print("mix max sample diff:", res["mix_max_sample_diff"], flush=True)
    # Voices dir.
    for label, job in (("R15", R15), ("R16", R16)):
        vdir = job / "voices"
        res[f"{label}_voices"] = {f.name: md5(f) for f in sorted(vdir.glob("*")) if f.is_file()}
    names = set(res["R13_voices"]) | set(res["R14_voices"])
    for n in sorted(names):
        a, b = res["R13_voices"].get(n), res["R14_voices"].get(n)
        print(f"voice {n}: {'SAME' if a == b else 'DIFF'}")
    res["voice_compare"] = {n: res["R13_voices"].get(n) == res["R14_voices"].get(n) for n in names}
    # Subtitles byte identity.
    res["subtitles_md5"] = {"R15": md5(R15 / "subtitles.json"),
                            "R16": md5(R16 / "subtitles.json")}
    print("subtitles:", res["subtitles_md5"], flush=True)
    # mp4 verification.
    for label, job in (("R15", R15), ("R16", R16)):
        mv = json.load(open(job / "mp4_verification.json"))
        res[f"{label}_mp4ver"] = {"passed": mv.get("passed"), "failures": mv.get("failures")}
    # Music stem?
    res["music_stem"] = [f.name for f in (R16 / "audio").glob("*music*")] + \
                        [f.name for f in (R16 / "audio").glob("*bgm*")]
    json.dump(res, open(OUT / "s_audio.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
