"""Render eiffel_16x9_v2.mp4 — fixes the v1 zoompan bug.

v1 bug: zoompan d=90 made each input frame produce 90 output frames,
so only SH01 ever appeared in the 15 s output. Correct use is d=1
with zoom varying by output frame number 'on'.
Timeline is exactly 15.0 s; audio is measured before muxing and must
be <= 15.0 s, else FAIL loudly instead of truncating.
"""
import json, math, subprocess, sys, textwrap, wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
KF = BASE / "keyframes"
OUT = BASE / "out"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SHOTS = [
    ("shot01.webp", "He sold the Eiffel Tower twice, and nobody stopped him.", 440.0),
    ("shot02.webp", "One dealer believed him, paid the bribe, and handed over the money.", 494.0),
    ("shot03.webp", "Lustig took the cash and left Paris on the very next train.", 523.0),
    ("shot04.webp", "Nobody reported the crime, because the victim was too embarrassed.", 587.0),
    ("shot05.webp", "So Lustig came back to Paris and tried to sell the tower a second time.", 659.0),
]
DUR = 3.0
TOTAL = 15.0
SR = 48000
FRAMES_PER_SHOT = 72


def wrap_caption(text: str) -> str:
    lines = textwrap.wrap(text, width=42)
    assert len(lines) <= 2, f"caption needs >2 lines: {text!r}"
    return "\n".join(lines)


def make_audio(path: Path) -> float:
    frames = bytearray()
    n_total = int(TOTAL * SR)
    for i, (_, _, freq) in enumerate(SHOTS):
        for n in range(int(DUR * SR)):
            t = n / SR
            env = min(1.0, n / (0.05 * SR), (int(DUR * SR) - n) / (0.05 * SR))
            v = 0.22 * env * math.sin(2 * math.pi * freq * t)
            v += 0.05 * math.sin(2 * math.pi * 110 * t)  # quiet music bed
            if n < 400:
                v += 0.3 * math.sin(2 * math.pi * 1200 * t) * (1 - n / 400)
            frames += int(max(-1.0, min(1.0, v)) * 32767).to_bytes(2, byteorder="little", signed=True)
    assert len(frames) // 2 == n_total
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(bytes(frames))
    with wave.open(str(path), "rb") as wf:
        measured = wf.getnframes() / wf.getframerate()
    assert abs(measured - TOTAL) < 0.01
    return measured


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    measured = make_audio(OUT / "eiffel_16x9_v2_narration.wav")
    print(f"audio measured: {measured:.2f}s (timeline {TOTAL:.2f}s) — OK, no truncation")
    cap_files = []
    for i, (_, caption, _) in enumerate(SHOTS, 1):
        p = OUT / f"caption_{i}.txt"
        p.write_text(wrap_caption(caption), encoding="utf-8")
        cap_files.append(p)
    inputs, filters = [], []
    for i, (img, _, _) in enumerate(SHOTS):
        inputs += ["-loop", "1", "-t", str(DUR), "-i", str(KF / img)]
        # zoom in on odd shots, zoom out on even shots; d=1 is the fix
        if i % 2 == 0:
            zoom = f"1+0.08*on/{FRAMES_PER_SHOT}"
        else:
            zoom = f"1.08-0.08*on/{FRAMES_PER_SHOT}"
        filters.append(
            f"[{i}:v]scale=2048:1152,zoompan=z='{zoom}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=24,"
            f"drawtext=fontfile={FONT}:textfile={cap_files[i]}:fontsize=64:fontcolor=white:"
            f"borderw=3:bordercolor=black:x=(w-text_w)/2:y=h-220:line_spacing=8,"
            f"format=yuv420p[v{i}]"
        )
    filters.append("[v0][v1][v2][v3][v4]concat=n=5:v=1:a=0[vout]")
    out_mp4 = OUT / "eiffel_16x9_v2.mp4"
    cmd = ["ffmpeg", "-y", *inputs, "-i", str(OUT / "eiffel_16x9_v2_narration.wav"),
           "-filter_complex", ";".join(filters),
           "-map", "[vout]", "-map", "5:a",
           "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
           "-pix_fmt", "yuv420p", "-b:v", "12M", "-maxrate", "16M", "-bufsize", "24M",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=11",
           "-movflags", "+faststart", "-shortest", str(out_mp4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr); return 1
    probe = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(out_mp4)],
                           capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    print(f"rendered: {vs['width']}x{vs['height']} {vs['r_frame_rate']} fps, duration {float(info['format']['duration']):.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
