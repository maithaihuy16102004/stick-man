"""Build round 3: real TTS narration, timeline fitted to the audio.

Measured line durations (ffprobe, s):
  line1 3.552, line2 3.768, line3 3.600, line4 3.792, line5 3.792
Shot starts are set so each line starts 0.3 s into its shot and ends
before the shot ends. Twist (SH04) midpoint lands at 70.1%.
Total timeline = 21.404 s. Audio is built to exactly that length and
measured before muxing; if it does not match, FAIL.
SFX (disclosed, synthesised): paper rustle at the money handoff
(5.0 s), train chug pulses under SH03, quiet 110 Hz bed throughout.
"""
import json, math, random, subprocess, sys, textwrap, wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
NARR = BASE / "narration"
KF = Path("/home/hatch/workspace/acceptance_loop/v2/keyframes")
OUT = BASE / "out"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SR = 48000

# (image, caption, line wav, shot_start, shot_dur)
SHOTS = [
    ("shot01.webp", "He sold the Eiffel Tower twice, and nobody stopped him.", "line1.wav", 0.0, 4.752),
    ("shot02.webp", "One dealer believed him, paid the bribe, and handed over the money.", "line2.wav", 4.752, 4.168),
    ("shot03.webp", "Lustig took the cash and left Paris on the very next train.", "line3.wav", 8.92, 4.0),
    ("shot04.webp", "Nobody reported the crime, because the victim was too embarrassed.", "line4.wav", 12.92, 4.192),
    ("shot05.webp", "So Lustig came back to Paris and tried to sell the tower a second time.", "line5.wav", 17.112, 4.292),
]
TOTAL = 21.404
LINE_START_OFFSET = 0.3


def decode_lines():
    for i in range(1, 6):
        src = NARR / f"line{i}.mp3"
        dst = NARR / f"line{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
                        "-ar", str(SR), "-ac", "1", str(dst)], check=True)
        with wave.open(str(dst), "rb") as wf:
            d = wf.getnframes() / wf.getframerate()
        print(f"line{i}: {d:.3f}s")


def read_wav(path):
    with wave.open(str(path), "rb") as wf:
        assert wf.getframerate() == SR and wf.getnchannels() == 1
        raw = wf.readframes(wf.getnframes())
    import struct
    return list(struct.unpack(f"<{len(raw)//2}h", raw))


def write_wav(path, samples):
    import struct
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def make_master_audio(path: Path) -> float:
    n_total = int(TOTAL * SR)
    mix = [0.0] * n_total
    random.seed(7)
    # quiet bed
    for n in range(n_total):
        mix[n] += 0.03 * math.sin(2 * math.pi * 110 * n / SR)
    # train chug under SH03 (8.92-12.92): low pulses every 0.4 s
    t = 8.92
    while t < 12.92:
        for n in range(int(0.12 * SR)):
            idx = int(t * SR) + n
            if idx < n_total:
                mix[idx] += 0.12 * math.sin(2 * math.pi * 70 * n / SR) * (1 - n / (0.12 * SR))
        t += 0.4
    # paper rustle at money handoff (5.0 s, 0.3 s)
    for n in range(int(0.3 * SR)):
        idx = int(5.0 * SR) + n
        if idx < n_total:
            mix[idx] += 0.06 * (random.random() * 2 - 1) * (1 - n / (0.3 * SR))
    # narration lines
    for i, (_, _, wav, start, _) in enumerate(SHOTS, 1):
        data = read_wav(NARR / wav)
        s0 = int((start + LINE_START_OFFSET) * SR)
        for j, v in enumerate(data):
            idx = s0 + j
            if idx >= n_total:
                raise ValueError(f"line{i} overflows the {TOTAL}s timeline — "
                                 "extend the timeline, do not truncate (V51 bug)")
            mix[idx] += v / 32768.0 * 0.9
    samples = [max(-32767, min(32767, int(v * 32767))) for v in mix]
    write_wav(path, samples)
    with wave.open(str(path), "rb") as wf:
        measured = wf.getnframes() / wf.getframerate()
    assert abs(measured - TOTAL) < 0.01, f"master audio {measured}s != {TOTAL}s"
    return measured


def wrap_caption(text: str) -> str:
    lines = textwrap.wrap(text, width=42)
    assert len(lines) <= 2
    return "\n".join(lines)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    decode_lines()
    measured = make_master_audio(OUT / "eiffel_16x9_v3_master.wav")
    print(f"master audio measured: {measured:.2f}s (timeline {TOTAL:.2f}s) — OK")
    # package
    shots = []
    purposes = ["HOOK", "ESCALATION", "ESCALATION", "TWIST", "PAYOFF"]
    types = ["HOOK_CLOSEUP", "MEDIUM_ACTION", "MEDIUM_ACTION", "TWIST_REVEAL", "PAYOFF_WIDE"]
    for i, (_, caption, _, start, dur) in enumerate(SHOTS, 1):
        shots.append({"shot_id": f"SH0{i}", "shot_number": i, "shot_type": types[i-1],
                      "duration_sec": round(dur, 3), "purpose": purposes[i-1],
                      "story_beat_id": f"BEAT_0{i}_{purposes[i-1]}", "script_line": caption,
                      "camera_is_pov": False, "location_id": "LOC_PARIS",
                      "staging": {"caption": caption}})
    pkg = {"title": "He sold the Eiffel Tower. Twice. (15s draft v3 — real narration)",
           "slug": "eiffel_16x9_v3", "aspect_ratio": "16:9", "width": 1920, "height": 1080,
           "fps": 24, "hook": SHOTS[0][1], "twist": SHOTS[3][1], "payoff": SHOTS[4][1],
           "shots": shots, "total_duration_sec": TOTAL}
    (BASE / "package_v3.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False), encoding="utf-8")
    twist_mid = (SHOTS[3][3] + SHOTS[3][4] / 2) / TOTAL * 100
    print(f"twist midpoint: {twist_mid:.1f}% (rubric 70-85%)")
    # render
    cap_files = []
    for i, (_, caption, _, _, _) in enumerate(SHOTS, 1):
        p = OUT / f"caption_{i}.txt"
        p.write_text(wrap_caption(caption), encoding="utf-8"); cap_files.append(p)
    inputs, filters = [], []
    for i, (img, _, _, _, dur) in enumerate(SHOTS):
        inputs += ["-loop", "1", "-t", str(dur), "-i", str(KF / img)]
        frames = int(round(dur * 24))
        zoom = f"1+0.08*on/{frames}" if i % 2 == 0 else f"1.08-0.08*on/{frames}"
        # pan left->right on even shots, right->left on odd shots
        pan = f"(iw-iw/zoom)*on/{frames}" if i % 2 == 0 else f"(iw-iw/zoom)*(1-on/{frames})"
        filters.append(
            f"[{i}:v]scale=2048:1152,zoompan=z='{zoom}':d=1:x='{pan}':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=24,"
            f"drawtext=fontfile={FONT}:textfile={cap_files[i]}:fontsize=64:fontcolor=white:"
            f"borderw=3:bordercolor=black:x=(w-text_w)/2:y=h-220:line_spacing=8,"
            f"format=yuv420p[v{i}]")
    filters.append("[v0][v1][v2][v3][v4]concat=n=5:v=1:a=0[vout]")
    out_mp4 = OUT / "eiffel_16x9_v3.mp4"
    cmd = ["ffmpeg", "-y", *inputs, "-i", str(OUT / "eiffel_16x9_v3_master.wav"),
           "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "5:a",
           "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p",
           "-b:v", "12M", "-maxrate", "16M", "-bufsize", "24M",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=11",
           "-movflags", "+faststart", "-shortest", str(out_mp4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr); return 1
    probe = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json",
                            "-show_streams", "-show_format", str(out_mp4)],
                           capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    print(f"rendered: {vs['width']}x{vs['height']} {vs['r_frame_rate']} fps, "
          f"duration {float(info['format']['duration']):.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
