"""Create original acceptance-test sprite and spoken Vietnamese WAV."""
from pathlib import Path
import wave

import numpy as np

from PIL import Image, ImageDraw
from vieneu import Vieneu

root = Path(__file__).resolve().parent
(root / "characters").mkdir(exist_ok=True)
(root / "audio").mkdir(exist_ok=True)
image = Image.new("RGBA", (360, 620), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
ink = (20, 19, 25, 255)
draw.ellipse((112, 46, 250, 184), fill=(255, 224, 179, 255), outline=ink, width=9)
draw.ellipse((150, 106, 158, 114), fill=ink)
draw.ellipse((203, 106, 211, 114), fill=ink)
draw.arc((160, 119, 204, 151), 5, 170, fill=ink, width=5)
draw.rounded_rectangle((134, 185, 228, 390), 42, fill=(60, 185, 199, 255), outline=ink, width=8)
draw.line((145, 215, 70, 325), fill=ink, width=11)
draw.line((219, 215, 294, 258), fill=ink, width=11)
draw.ellipse((56, 311, 80, 335), fill=ink)
draw.ellipse((282, 246, 306, 270), fill=ink)
draw.line((162, 388, 125, 566), fill=ink, width=12)
draw.line((204, 388, 239, 566), fill=ink, width=12)
draw.ellipse((105, 551, 146, 580), fill=ink)
draw.ellipse((220, 551, 261, 580), fill=ink)
image.save(root / "characters" / "USER_A.png")

voice = Vieneu(mode="v3nano")
audio = voice.infer(text="Tiền nhiều hơn, giá có thể tăng.", voice="Hữu Quân")
voice.save(audio, str(root / "audio" / "SHOT_01.wav"))

def write_wav(path: Path, values: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(24000)
        output.writeframes(np.int16(np.clip(values, -1, 1) * 32767).tobytes())

sample = np.arange(3 * 24000) / 24000
bed = .10 * np.sin(2 * np.pi * 110 * sample) * (0.8 + .2 * np.sin(2 * np.pi * .8 * sample))
write_wav(root / "audio" / "bgm.wav", bed)
rng = np.random.default_rng(42)
click = rng.normal(0, 1, 2400) * .28 * np.exp(-np.arange(2400) / 240)
write_wav(root / "audio" / "sfx" / "click.wav", click)
print(root / "audio" / "SHOT_01.wav")
