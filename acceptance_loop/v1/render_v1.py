"""Render eiffel_16x9_v1.mp4 from 4 keyframes + captions + measured audio.

Rules (from the V51 draft-3 bug):
- Timeline is exactly 15.0 s. Audio is measured BEFORE muxing and must
  be <= 15.0 s; if it is longer, FAIL loudly instead of truncating.
- Captions are wrapped to max 2 lines x 42 chars, 64 px, lower third,
  inside the 80% safe-title area.
- Native 1920x1080, 24 fps, H.264 High, AAC 48 kHz, loudnorm -14 LUFS.
"""
import json, math, subprocess, sys, textwrap, wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
KF = BASE / "keyframes"
OUT = BASE / "out"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SHOTS = [
    ("media-generation-eiffel-v1-shot01-hook-0-ce085b0c-10f7-4800-8a23-c597ec3c2371.webp",
     "He sold the Eiffel Tower twice, and nobody stopped him.", 440.0),
    ("media-generation-eiffel-v1-shot02-money-0-fba35fda-506a-47f0-b0c7-6a62390d2a10.webp",
     "One dealer believed him, paid the bribe, and handed over the money.", 494.0),
    ("media-generation-eiffel-v1-shot03-twist-0-3359b5a3-25f4-4563-acae-8ceb5c2298cb.webp",
     "Nobody reported the crime, because the victim was too embarrassed.", 523.0),
    ("media-generation-eiffel-v1-shot04-payoff-0-c4842947-fe0d-4d5d-8baf-feecd58371c0.webp",
     "So Lustig came back to Paris and tried to sell the tower a second time.", 587.0),
]
DUR = 3.75
TOTAL = 15.0
SR = 48000


def wrap_caption(text: str) -> str:
    lines = textwrap.wrap(text, width=42)
    assert len(lines) <= 2, f"caption needs >2 lines: {text!r} -> {lines}"
    return "\n".join(lines)


def make_audio(path: Path) -> float:
    """Narration placeholder: one sine tone per shot + a click at each
    shot boundary. Returns the measured duration in seconds."""
    frames = bytearray()
    n_total = int(TOTAL * SR)
    for i, (_, _, freq) in enumerate(SHOTS):
        for n in range(int(DUR * SR)):
            t = n / SR
            # gentle fade in/out per line so boundaries are audible
            env = min(1.0, n / (0.05 * SR), (int(DUR * SR) - n) / (0.05 * SR))
            v = 0.25 * env * math.sin(2 * math.pi * freq * t)
            # click at the very start of each line
            if n < 400:
                v += 0.3 * math.sin(2 * math.pi * 1200 * t) * (1 - n / 400)
            s = max(-1.0, min(1.0, v))
            frames += int(s * 32767).to_bytes(2, byteorder="little", signed=True)
    assert len(frames) // 2 == n_total, f"audio frames {len(frames)//2} != {n_total}"
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(frames))
    with wave.open(str(path), "rb") as wf:
        measured = wf.getnframes() / wf.getframerate()
    assert abs(measured - TOTAL) < 0.01, f"audio {measured}s != {TOTAL}s"
    return measured


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    audio = OUT / "eiffel_16x9_v1_narration.wav"
    measured = make_audio(audio)
    print(f"audio measured: {measured:.2f}s (timeline {TOTAL:.2f}s) — OK, no truncation")

    # caption text files (drawtext textfile avoids shell-escaping issues)
    cap_files = []
    for i, (_, caption, _) in enumerate(SHOTS, 1):
        p = OUT / f"caption_{i}.txt"
        p.write_text(wrap_caption(caption), encoding="utf-8")
        cap_files.append(p)

    # Build one ffmpeg filter: zoompan each keyframe for 3.75s, caption it, concat.
    inputs, filters = [], []
    for i, (img, _, _) in enumerate(SHOTS):
        inputs += ["-loop", "1", "-t", str(DUR), "-i", str(KF / img)]
        # zoompan: 90 frames @24fps = 3.75s, slow zoom 1.00 -> 1.08
        filters.append(
            f"[{i}:v]scale=2048:1152,zoompan=z='min(zoom+0.0009,1.08)':d=90:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=24,"
            f"drawtext=fontfile={FONT}:textfile={cap_files[i]}:fontsize=64:fontcolor=white:"
            f"borderw=3:bordercolor=black:x=(w-text_w)/2:y=h-220:line_spacing=8,"
            f"format=yuv420p[v{i}]"
        )
    filters.append("[v0][v1][v2][v3]concat=n=4:v=1:a=0[vout]")
    out_mp4 = OUT / "eiffel_16x9_v1.mp4"
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-i", str(audio),
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "4:a",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-pix_fmt", "yuv420p", "-b:v", "12M", "-maxrate", "16M", "-bufsize", "24M",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=11",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ]
    print(" ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        return 1
    # verify
    probe = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(out_mp4)],
        capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    as_ = next(s for s in info["streams"] if s["codec_type"] == "audio")
    print(f"rendered: {vs['width']}x{vs['height']} {vs['r_frame_rate']} fps, "
          f"duration {float(info['format']['duration']):.2f}s, audio {as_['codec_name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
