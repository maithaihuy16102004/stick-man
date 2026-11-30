from pathlib import Path
from vieneu import Vieneu

out = Path(__file__).resolve().parents[2] / 'episodes' / 'EP_056' / 'audio'
out.mkdir(parents=True, exist_ok=True)
tts = Vieneu(mode='v3nano')
lines = [
    'Nếu bạn nhảy xuyên qua Trái Đất thì sao?',
    'Bạn sẽ tăng tốc, rồi nhanh nhất đúng tại tâm Trái Đất.',
    'Không ai bắt lại? Bạn sẽ rơi qua lại mãi như con lắc.',
]
for i, line in enumerate(lines, 1):
    result = tts.infer(text=line, voice='Hữu Quân')
    tts.save(result, str(out / f'shot_{i:02d}.wav'))
    print(i, len(result), flush=True)
