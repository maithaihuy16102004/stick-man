"""VieNeu VM audition: 4 cast voices x 4 Wukong lines + 2 emotion-cue clips.
Loads the model once, synthesizes WAVs, converts to MP3 for phone listening.
Mai judges by ear; ATLAS cannot hear."""
import subprocess
import time
from pathlib import Path

OUT = Path.home() / "workspace" / "acceptance_loop" / "vieneu_audition_vm"
OUT.mkdir(parents=True, exist_ok=True)

LINES = {
    "L001": "Ta thua đúng một ván cược. Cái giá? Năm trăm năm dưới cục đá này.",
    "L002": "Đánh cả Thiên Đình thì không sao. Cuối cùng lại thua một bàn tay. Nghe cay không?",
    "L019": "Nặng một vạn ba nghìn năm trăm cân mà cất vừa bên tai! Mấy vị Long Vương còn tặng ta cả giáp vàng, mũ phượng và hài đi mây. Full đồ rồi!",
    "L051": "Kèo này lỗ hơi sâu.",
}
CAST = {
    "ThienMinh": "Thiện Minh",   # Ngộ Không — Nam Bắc, kể chuyện
    "HaiDang": "Hải Đăng",       # Tiên quan — Nam Bắc, tự nhiên
    "TrucLy": "Trúc Ly",         # Tiên nữ — Nữ Bắc, tự nhiên
    "MinhDuc": "Minh Đức",       # Như Lai — Nam Bắc, tin tức
}
CUES = {
    "cue_cuoi": "Nghe hay quá đi [cười]. Để mình nói tiếp [hắng giọng].",
    "cue_thodai": "Năm trăm năm rồi [thở dài]. Ai ngờ lại thua một bàn tay.",
}

from vieneu import Vieneu  # noqa: E402

t0 = time.time()
tts = Vieneu()
print(f"LOAD_SECONDS={time.time() - t0:.1f}", flush=True)

jobs = []
for tag, voice in CAST.items():
    for lid, text in LINES.items():
        jobs.append((f"{tag}_{lid}", text, voice))
for tag, text in CUES.items():
    jobs.append((f"ThienMinh_{tag}", text, "Thiện Minh"))

total_wall = 0.0
total_audio = 0.0
for name, text, voice in jobs:
    t1 = time.time()
    audio = tts.infer(text, voice=voice, show_progress=False)
    wall = time.time() - t1
    dur = len(audio) / tts.sample_rate
    total_wall += wall
    total_audio += dur
    wav = OUT / f"{name}.wav"
    tts.save(audio, wav)
    mp3 = OUT / f"{name}.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-codec:a", "libmp3lame",
         "-q:a", "3", str(mp3)],
        check=True,
    )
    print(f"{name}: voice={voice} wall={wall:.1f}s audio={dur:.2f}s bytes={mp3.stat().st_size}", flush=True)

print(f"TOTAL wall={total_wall:.0f}s audio={total_audio:.1f}s rtf={total_wall / total_audio:.2f}", flush=True)
print("AUDITION_DONE", flush=True)
