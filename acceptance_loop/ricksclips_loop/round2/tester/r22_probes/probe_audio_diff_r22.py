"""R22: characterize the Loop 02 footsteps.wav / mix.wav diffs R21->R22."""
import wave
import numpy as np
from pathlib import Path

BASE = Path("/home/hatch/workspace/agent/jobs")


def load(p):
    with wave.open(str(p)) as w:
        n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16 if sw == 2 else np.int32)
    if ch > 1:
        a = a.reshape(-1, ch)
    return a.astype(float), sr


for fn in ("footsteps.wav", "mix.wav"):
    a, sr1 = load(BASE / "req_7fb12d9d28be" / "audio" / fn)
    b, sr2 = load(BASE / "req_d9fba13153f5" / "audio" / fn)
    print(fn, "shapes:", a.shape, b.shape, "sr:", sr1, sr2)
    n = min(len(a), len(b))
    d = np.abs(a[:n] - b[:n])
    print("  max abs diff (overlap):", d.max(), "mean:", round(float(d.mean()), 4))
    nz = np.nonzero(d.max(axis=1) > 0)[0] if d.ndim > 1 else np.nonzero(d > 0)[0]
    if len(nz):
        print("  differing sample range:", nz.min(), "-", nz.max(),
              "-> seconds:", round(nz.min() / sr1, 2), "-", round(nz.max() / sr1, 2))
    else:
        print("  overlap identical")
    if len(a) != len(b):
        tail = a[n:] if len(a) > len(b) else b[n:]
        print("  tail only in", "R21" if len(a) > len(b) else "R22",
              "len", len(tail), "max abs:", np.abs(tail).max())
    # per-second max of the diff to localize
    per_sec = []
    for s in range(0, int(n / sr1) + 1):
        seg = d[s * sr1:(s + 1) * sr1]
        if len(seg):
            per_sec.append(int(seg.max()))
    print("  per-second max diff:", per_sec)
