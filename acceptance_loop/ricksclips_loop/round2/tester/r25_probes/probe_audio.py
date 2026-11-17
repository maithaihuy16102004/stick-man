"""R25 tester probe: audio structure. Extracts mixes to WAV, compares
R23 vs R25 per-second max abs diff, RMS/peak stats, sample counts.
Also reports voice-manifest cache status. Read-only (writes WAVs
under r25_probes/audio_tmp/, deleted afterwards)."""
import json
import os
import subprocess

import numpy as np

JOBS = "/home/hatch/workspace/agent/jobs"
OUT = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r25_probes"
TMP = os.path.join(OUT, "audio_tmp")
os.makedirs(TMP, exist_ok=True)


def extract(job):
    wav = os.path.join(TMP, job + ".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i",
                    os.path.join(JOBS, job, "draft.mp4"),
                    "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                    wav], check=True)
    import wave
    with wave.open(wav, "rb") as w:
        n = w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(float) / 32768.0
    return data


def stats(x):
    return {"samples": len(x), "seconds": round(len(x) / 48000, 2),
            "rms": round(float(np.sqrt((x ** 2).mean())), 4),
            "peak": round(float(np.abs(x).max()), 4)}


if __name__ == "__main__":
    out = {}
    for label, old, new in (("loop01", "req_81a9776af221", "req_9022781f3e99"),
                            ("loop02", "req_7a5ef702f385", "req_e6108a8a5c70")):
        a, b = extract(old), extract(new)
        n = min(len(a), len(b))
        per_sec = []
        for s in range(0, n // 48000):
            seg_a, seg_b = a[s * 48000:(s + 1) * 48000], b[s * 48000:(s + 1) * 48000]
            per_sec.append(round(float(np.abs(seg_a - seg_b).max()), 4))
        out[label] = {"old": stats(a), "new": stats(b),
                      "per_second_max_diff": per_sec,
                      "identical_seconds": sum(1 for d in per_sec if d == 0.0)}
        print(label, "old:", out[label]["old"])
        print(label, "new:", out[label]["new"])
        print(label, "identical seconds:", out[label]["identical_seconds"],
              "/", len(per_sec))
        print(label, "per-second max diff:", per_sec)
    for job in ("req_9022781f3e99", "req_e6108a8a5c70"):
        man = json.load(open(os.path.join(JOBS, job, "voices_manifest.json")))
        print(job, "voices manifest:", json.dumps(man)[:400])
    with open(os.path.join(OUT, "audio_r25.json"), "w") as f:
        json.dump(out, f, indent=1)
    for fn in os.listdir(TMP):
        os.remove(os.path.join(TMP, fn))
    os.rmdir(TMP)
