"""VieNeu emotion variants: Thiện Minh (confirmed for Ngộ Không), 3 lines x 3
variants: temp 0.4 plain / temp 0.8 plain / temp 0.8 + trailing emotion cue.
Cues are synthesis-time additions for this audition ONLY; script text untouched.
Mai picks by ear; the winning recipe calibrates the provider's emotion mapping."""
import subprocess
import time
from pathlib import Path

OUT = Path.home() / "workspace" / "acceptance_loop" / "vieneu_emotion_variants"
OUT.mkdir(parents=True, exist_ok=True)

LINES = {
    "L001": "Ta thua đúng một ván cược. Cái giá? Năm trăm năm dưới cục đá này.",
    "L002": "Đánh cả Thiên Đình thì không sao. Cuối cùng lại thua một bàn tay. Nghe cay không?",
    "L019": "Nặng một vạn ba nghìn năm trăm cân mà cất vừa bên tai! Mấy vị Long Vương còn tặng ta cả giáp vàng, mũ phượng và hài đi mây. Full đồ rồi!",
}
CUE_SUFFIX = {"L001": " [thở dài]", "L002": " [cười]", "L019": " [cười]"}

from vieneu import Vieneu  # noqa: E402

t0 = time.time()
tts = Vieneu()
print(f"LOAD_SECONDS={time.time() - t0:.1f}", flush=True)

for lid, text in LINES.items():
    for tag, temp, cue in (("t04", 0.4, ""), ("t08", 0.8, ""), ("t08cue", 0.8, CUE_SUFFIX[lid])):
        t1 = time.time()
        audio = tts.infer(text + cue, voice="Thiện Minh", temperature=temp, show_progress=False)
        wall = time.time() - t1
        dur = len(audio) / tts.sample_rate
        wav = OUT / f"ThienMinh_{lid}_{tag}.wav"
        tts.save(audio, wav)
        mp3 = OUT / f"ThienMinh_{lid}_{tag}.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-codec:a", "libmp3lame",
             "-q:a", "3", str(mp3)],
            check=True,
        )
        print(f"{mp3.name}: temp={temp} cue={cue!r} wall={wall:.1f}s audio={dur:.2f}s bytes={mp3.stat().st_size}", flush=True)

print("VARIANTS_DONE", flush=True)
