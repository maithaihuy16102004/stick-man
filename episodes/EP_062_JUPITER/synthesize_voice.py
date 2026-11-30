from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

from vieneu import Vieneu
from vieneu._v3_turbo_engine.onnx_runtime_lite import OnnxV3LiteEngine


ROOT = Path(__file__).resolve().parent
BACKBONE = Path(r"D:\stick-man\cache\vieneu_v3turbo_onnx_update")
CODEC = Path(r"D:\stick-man\cache\moss_audio_tokenizer_onnx")

LINES = [
    "Nếu bạn rơi vào Sao Mộc, bạn có thể rơi hàng nghìn ki-lô-mét mà vẫn không chạm đất!",
    "Thứ trông giống bề mặt thực ra chỉ là đỉnh của những lớp mây a-mô-ni-ắc, hợp chất lưu huỳnh và nước.",
    "Trọng lực mạnh kéo bạn xuống, nhưng khí quyển ngày càng đặc bắt đầu hãm lại, xoay bạn giữa những luồng gió cực mạnh.",
    "Ánh sáng Mặt Trời nhanh chóng biến mất. Phía dưới không phải hang động, mà là khí hy-đrô ngày càng dày, nóng và chịu áp suất lớn hơn.",
    "Áp suất tiếp tục tăng, ép khí hy-đrô đặc dần rồi chuyển sang trạng thái giống chất lỏng, nhưng không có một mặt biển rõ ràng để bạn rơi xuống.",
    "Ngoài đời, hành trình đã kết thúc từ lâu. Áp suất và nhiệt độ sẽ nghiền nát, nung chảy rồi làm bay hơi cả tàu thăm dò.",
    "Sâu hơn nữa, hy-đrô có thể bị ép thành hy-đrô kim loại. Ngay cả vùng lõi cũng có thể không phải một quả cầu rắn với đường biên rõ ràng.",
    "Vậy bạn không thể đáp xuống Sao Mộc. Bạn chỉ chìm qua khí, rồi chất lưu ngày càng đặc, cho tới khi áp suất khiến hành trình kết thúc.",
]


def write_wav(path: Path, samples: np.ndarray, rate: int = 48_000) -> None:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    peak = float(np.max(np.abs(samples))) if samples.size else 1.0
    if peak > 0.98:
        samples = samples * (0.98 / peak)
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm.tobytes())


def main() -> None:
    original_fetch = OnnxV3LiteEngine._fetch

    def local_fetch(repo: str, files: list[str], subfolder: str | None) -> Path:
        if "MOSS-Audio-Tokenizer" in repo:
            return CODEC
        return original_fetch(repo, files, subfolder)

    OnnxV3LiteEngine._fetch = staticmethod(local_fetch)
    engine = Vieneu(
        mode="v3turbo",
        device="cpu",
        backend="onnx",
        precision="fp32",
        onnx_dir=str(BACKBONE),
    )
    voices = {voice_id for _, voice_id in engine.list_preset_voices()}
    if "Hải Đăng" not in voices:
        raise RuntimeError("VieNeu v3 Turbo không có preset Hải Đăng")

    audio_dir = ROOT / "audio"
    audio_dir.mkdir(exist_ok=True)
    combined: list[np.ndarray] = []
    cursor = 0.0
    manifest = []
    rate = 48_000
    for index, text in enumerate(LINES, start=1):
        target = audio_dir / f"shot_{index:02d}.wav"
        print(f"TTS {index}/{len(LINES)}", flush=True)
        samples = np.asarray(engine.infer(text=text, voice="Hải Đăng", apply_watermark=True), dtype=np.float32)
        write_wav(target, samples, rate)
        duration = len(samples) / rate
        manifest.append({"shot": index, "text": text, "start": round(cursor, 3), "duration": round(duration, 3)})
        combined.append(samples)
        cursor += duration
        if index < len(LINES):
            pause = 0.28 if index in {1, 4, 6} else 0.18
            combined.append(np.zeros(int(rate * pause), dtype=np.float32))
            cursor += pause

    master = np.concatenate(combined)
    write_wav(audio_dir / "narration_haidang.wav", master, rate)
    result = {
        "provider": "VieNeu-TTS 3.8.3",
        "mode": "v3turbo",
        "voice": "Hải Đăng",
        "sample_rate": rate,
        "duration": round(len(master) / rate, 3),
        "lines": manifest,
    }
    (audio_dir / "voice_manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
