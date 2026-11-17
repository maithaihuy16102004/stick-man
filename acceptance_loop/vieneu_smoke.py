"""VieNeu v3 Turbo smoke test on this VM (CPU/ONNX). Verifies: load, voice list,
Northern-voice synthesis, emotion cue, wall time / RTF. Evidence, not claims."""
import json
import time
from pathlib import Path

import numpy as np

OUT = Path.home() / "workspace" / "acceptance_loop" / "vieneu_smoke_out"
OUT.mkdir(parents=True, exist_ok=True)

from vieneu import Vieneu  # noqa: E402

t0 = time.time()
tts = Vieneu()
print(f"LOAD_SECONDS={time.time() - t0:.1f}", flush=True)
print(f"SAMPLE_RATE={tts.sample_rate}", flush=True)

voices = tts.list_preset_voices()
print(f"N_VOICES={len(voices)}", flush=True)
for desc, vid in voices:
    print(f"VOICE {vid!r} :: {desc}", flush=True)
(OUT / "voices.json").write_text(
    json.dumps([{"id": v, "description": d} for d, v in voices], ensure_ascii=False, indent=1),
    encoding="utf-8",
)

ids = [v for _, v in voices]
pick = next((n for n in ("Thiện Minh", "Hải Đăng", "Minh Quân") if n in ids), ids[0] if ids else None)
print(f"PICK={pick!r}", flush=True)


def run(tag, text, voice):
    t1 = time.time()
    audio = tts.infer(text, voice=voice, show_progress=False)
    wall = time.time() - t1
    dur = len(audio) / tts.sample_rate
    path = OUT / f"{tag}.wav"
    tts.save(audio, path)
    print(
        f"{tag}: chars={len(text)} wall={wall:.1f}s audio={dur:.2f}s "
        f"rtf={wall / max(dur, 0.01):.2f} bytes={path.stat().st_size} "
        f"rms={float(np.sqrt(np.mean(np.square(audio)))):.4f} max={float(np.max(np.abs(audio))):.3f}",
        flush=True,
    )
    return path


run("l001_thienminh", "Ta thua đúng một ván cược. Cái giá? Năm trăm năm dưới cục đá này.", pick)
run("emotion_cuoi", "Nghe hay quá đi [cười]. Để mình nói tiếp [hắng giọng].", pick)
print("SMOKE_DONE", flush=True)
