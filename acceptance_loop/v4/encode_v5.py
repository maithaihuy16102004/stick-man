"""Encode Eiffel v5: frames (24 fps) + v4 master audio -> MP4 + package +
shot-based contact sheet. Same encode spec as v4: 1920x1080, 24 fps,
H.264 High 12 Mbps, AAC 192k 48 kHz, loudnorm -14 LUFS / -1 dBTP,
faststart. The master audio is unchanged from v4 (same narration,
same SFX); only the frames are re-rendered.
"""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
V5 = BASE / "v5"
OUT = V5 / "out"
FRAMES = V5 / "frames"
TOTAL = 21.404

SHOTS = [
    (0.0, 4.752, "He sold the Eiffel Tower twice, and nobody stopped him.", "HOOK"),
    (4.752, 4.168, "One dealer believed him, paid the bribe, and handed over the money.", "ESCALATION"),
    (8.92, 4.0, "Lustig took the cash and left Paris on the very next train.", "ESCALATION"),
    (12.92, 4.192, "Nobody reported the crime, because the victim was too embarrassed.", "TWIST"),
    (17.112, 4.292, "So Lustig came back to Paris and tried to sell the tower a second time.", "PAYOFF"),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd[:4])}")
    return r


def main():
    mp4 = OUT / "eiffel_16x9_v5.mp4"
    master = BASE / "out" / "eiffel_16x9_v4_master_mix.wav"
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
    # package (same schema as v4, updated for v5)
    shot_report = json.loads((OUT / "shot_report.json").read_text())
    package = {
        "title": "Victor Lustig sold the Eiffel Tower twice",
        "version": "v5", "renderer": "frame-by-frame code (V51 12-joint rig)",
        "camera": "CameraPlanner v2 (data-driven shots, no single wide angle)",
        "character_art": "draw_character_v2 (structured jacket, face, moods)",
        "duration_sec": TOTAL, "fps": 24, "width": 1920, "height": 1080,
        "shots": shot_report["shots"],
        "diversity": shot_report["diversity"],
        "audio": "v4 master mix reused (same narration + SFX)",
    }
    (OUT / "eiffel_16x9_v5_package.json").write_text(
        json.dumps(package, indent=2, ensure_ascii=False), encoding="utf-8")
    # contact sheet: one frame per planned shot (frame_mid). NOTE: the
    # tile filter takes a SINGLE stream, so concat the stills first.
    mids = [s["frame_mid"] for s in shot_report["shots"]]
    sel = [FRAMES / f"f{m:04d}.png" for m in mids]
    n = len(sel)
    cols = 4
    rows = (n + cols - 1) // cols
    inputs = []
    for p in sel:
        inputs += ["-i", str(p)]
    labels = "".join(f"[{i}:v]" for i in range(n))
    run(["ffmpeg", "-y", "-v", "error"] + inputs +
        ["-filter_complex",
         f"{labels}concat=n={n}:v=1,"
         f"tile={cols}x{rows}:margin=4:padding=4,scale=1920:-1",
         str(OUT / "eiffel_v5_contact.png")])
    print(f"package + contact sheet ({n} shot frames) written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
