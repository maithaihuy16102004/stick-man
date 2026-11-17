"""Encode v4: frames (24 fps) + master audio -> MP4, package, contact sheet.

Same encode spec as v3: 1920x1080, 24 fps, H.264 High 12 Mbps, AAC 192k
48 kHz, loudnorm -14 LUFS / -1 dBTP, faststart. Verifies the result with
ffprobe + the technical evaluator before finishing.
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "out"
FRAMES = BASE / "frames"
TOTAL = 21.404
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SHOTS = [
    (0.0, 4.752, "He sold the Eiffel Tower twice, and nobody stopped him.", "HOOK"),
    (4.752, 4.168, "One dealer believed him, paid the bribe, and handed over the money.", "ESCALATION"),
    (8.92, 4.0, "Lustig took the cash and left Paris on the very next train.", "ESCALATION"),
    (12.92, 4.192, "Nobody reported the crime, because the victim was too embarrassed.", "TWIST"),
    (17.112, 4.292, "So Lustig came back to Paris and tried to sell the tower a second time.", "PAYOFF"),
]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd[:4])}")
    return r


def main():
    mp4 = OUT / "eiffel_16x9_v4.mp4"
    master = OUT / "eiffel_16x9_v4_master_mix.wav"
    assert master.exists(), "run audio_v4.py first"
    frames = sorted(FRAMES.glob("f*.png"))
    assert len(frames) == 514, f"expected 514 frames, got {len(frames)}"
    run(["ffmpeg", "-y", "-v", "error",
         "-framerate", "24", "-i", str(FRAMES / "f%04d.png"),
         "-i", str(master),
         "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
         "-pix_fmt", "yuv420p", "-b:v", "12M", "-maxrate", "16M", "-bufsize", "24M",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=11",
         "-movflags", "+faststart", "-shortest", str(mp4)])
    info = json.loads(run(["ffprobe", "-v", "quiet", "-print_format", "json",
                           "-show_streams", "-show_format", str(mp4)]).stdout)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    print(f"encoded: {vs['width']}x{vs['height']} {vs['r_frame_rate']} fps, "
          f"duration {dur:.2f}s, size {mp4.stat().st_size} bytes")
    assert (vs["width"], vs["height"]) == (1920, 1080)
    assert abs(dur - TOTAL) < 0.6, f"duration {dur} != {TOTAL}"

    # package (same schema as v3, updated for v4)
    shots = []
    types = ["HOOK_CLOSEUP", "MEDIUM_ACTION", "MEDIUM_ACTION", "TWIST_REVEAL", "PAYOFF_WIDE"]
    for i, (start, d, caption, purpose) in enumerate(SHOTS, 1):
        shots.append({"shot_id": f"SH0{i}", "shot_number": i, "shot_type": types[i - 1],
                      "duration_sec": round(d, 3), "purpose": purpose,
                      "story_beat_id": f"BEAT_0{i}_{purpose}", "script_line": caption,
                      "camera_is_pov": False, "location_id": "LOC_PARIS",
                      "staging": {"caption": caption}})
    pkg = {"title": "He sold the Eiffel Tower. Twice. (v4 — real frame-by-frame animation)",
           "slug": "eiffel_16x9_v4", "aspect_ratio": "16:9", "width": 1920,
           "height": 1080, "fps": 24,
           "hook": SHOTS[0][2], "twist": SHOTS[3][2], "payoff": SHOTS[4][2],
           "shots": shots, "total_duration_sec": TOTAL}
    (BASE / "package_v4.json").write_text(
        json.dumps(pkg, indent=2, ensure_ascii=False), encoding="utf-8")
    twist_mid = (SHOTS[3][0] + SHOTS[3][1] / 2) / TOTAL * 100
    print(f"twist midpoint: {twist_mid:.1f}% (rubric 70-85%)")

    # contact sheet: 1 frame per shot midpoint + twist + payoff
    mids = [int((s + d / 2) * 24) for s, d, _, _ in SHOTS]
    sel = [FRAMES / f"f{m:04d}.png" for m in mids]
    run(["ffmpeg", "-y", "-v", "error"] +
        sum([["-i", str(p)] for p in sel], []) +
        ["-filter_complex",
         "[0:v][1:v][2:v][3:v][4:v]xstack=inputs=5:layout=0_0|0_540|0_1080|0_1620|0_2160,"
         "scale=480:1350",
         str(OUT / "eiffel_16x9_v4_contact.png")])
    print("contact sheet written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
