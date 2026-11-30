"""Create spoken test voice and original synthetic score/effects for this test."""
from pathlib import Path
import wave

import numpy as np
from vieneu import Vieneu

root = Path(__file__).resolve().parent / "audio"
(root / "sfx").mkdir(parents=True, exist_ok=True)

lines = [
    "Phòng thí nghiệm này im lặng quá.",
    "Thử bấm nút này xem.",
    "Ồ, cả hệ thống sáng lên!",
    "Một nút nhỏ, cả căn phòng đổi khác.",
]
tts = Vieneu(mode="v3nano")
for index, line in enumerate(lines, 1):
    output = root / f"SHOT_{index:02d}.wav"
    if not output.is_file():
        sound = tts.infer(text=line, voice="Hữu Quân")
        tts.save(sound, str(output))
    with wave.open(str(output), "rb") as source:
        print(output.name, round(source.getnframes() / source.getframerate(), 3), flush=True)

rate = 24000
def save(path: Path, values: np.ndarray) -> None:
    values = np.int16(np.clip(values, -1, 1) * 32767)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(values.tobytes())

t = np.arange(rate * 8) / rate
bed = (.08 * np.sin(2 * np.pi * 55 * t) + .035 * np.sin(2 * np.pi * 110 * t)
       + .018 * np.sin(2 * np.pi * 220 * t))
bed *= .65 + .35 * np.sin(2 * np.pi * .55 * t) ** 2
save(root / "bgm.wav", bed)
rng = np.random.default_rng(93)
noise = rng.normal(0, 1, rate // 4)
save(root / "sfx" / "step.wav", .18 * noise * np.exp(-np.arange(len(noise)) / 550))
noise = rng.normal(0, 1, rate // 8)
save(root / "sfx" / "click.wav", .32 * noise * np.exp(-np.arange(len(noise)) / 170))
t = np.arange(rate) / rate
chirp = np.sin(2 * np.pi * (90 * t + 450 * t * t)) * np.sin(np.pi * t) ** 2
save(root / "sfx" / "activate.wav", .22 * chirp)
t = np.arange(rate) / rate
chime = (np.sin(2 * np.pi * 523 * t) + .5 * np.sin(2 * np.pi * 784 * t)) * np.exp(-4 * t)
save(root / "sfx" / "chime.wav", .14 * chime)
