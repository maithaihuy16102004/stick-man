"""Checked local episode prototype pipeline; full release requires complete source assets."""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

from PIL import Image, ImageDraw, ImageFont


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as source:
        return source.getnframes() / source.getframerate()


def audit(folder: Path, spec: dict) -> dict:
    shots = []
    for index in range(1, 9):
        shot = spec["shots"][index - 1] if index <= len(spec["shots"]) else None
        wav = folder / "audio" / f"shot_{index:02d}.wav"
        sprite = folder / "sprites" / f"pose_01_0{min(index, 4)}.png"
        shots.append({
            "shot": f"SHOT_{index:02d}",
            "script": bool(shot and shot.get("voice") and shot.get("visual")),
            "voice": wav.is_file(),
            "voice_seconds": round(wav_seconds(wav), 3) if wav.is_file() else None,
            "character": sprite.is_file() if index <= 3 else False,
            "animation_plan": bool(shot and shot.get("motion")),
            "animation_rendered": bool(
                shot and (folder / "renders" / "EP_056_prototype_3shots.mp4").is_file()
                and (folder / "renders" / "prototype_v4_frames"
                     / f"frame_{shot['start_frame']:04d}.png").is_file()
                and (folder / "renders" / "planet_anim_frames"
                     / f"planet_{shot['start_frame']:04d}.png").is_file()
            ),
        })
    report = {
        "episode_id": spec["episode_id"],
        "fps": spec["fps"],
        "resolution": [spec["width"], spec["height"]],
        "script_shots": len(spec["shots"]),
        "shots": shots,
        "blender_scene": (folder / "planet_boolean_v4.blend").is_file(),
        "blender_preview": (folder / "renders" / "planet_cutaway_v4.png").is_file(),
        "motion_canvas_scene": (folder.parents[1] / "ai_clip_studio" / "motioncanvas25d" / "scene25d.tsx").is_file(),
        "motion_canvas_episode_export": False,
        "bgm": any((folder / "audio").glob("bgm.*")),
        "sfx": any((folder / "audio").glob("sfx*")),
        "subtitle_asset": any(folder.rglob("*.srt")),
    }
    logs = folder / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "EP_056_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def smooth(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def ease_out_back(value: float) -> float:
    value = max(0.0, min(1.0, value)) - 1
    return 1 + 2.70158 * value ** 3 + 1.70158 * value ** 2


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _speech_envelope(folder: Path, spec: dict) -> list[float]:
    values = [0.0] * spec["shots"][-1]["end_frame"]
    for index, shot in enumerate(spec["shots"], 1):
        with wave.open(str(folder / "audio" / f"shot_{index:02d}.wav"), "rb") as wav:
            raw = wav.readframes(wav.getnframes())
            if wav.getsampwidth() != 2:
                raise ValueError("speech envelope requires 16-bit PCM WAV")
            audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
            channels = wav.getnchannels()
            if channels > 1:
                audio = audio.reshape(-1, channels).mean(axis=1)
            rate = wav.getframerate()
        rms = []
        for frame in range(shot["end_frame"] - shot["start_frame"]):
            first = round(frame * rate / spec["fps"])
            last = min(len(audio), round((frame + 1) * rate / spec["fps"]))
            window = audio[first:last]
            rms.append(float(np.sqrt(np.mean(window * window))) if len(window) else 0.0)
        peak = max(np.percentile(rms, 92), .01)
        for frame, amplitude in enumerate(rms, shot["start_frame"]):
            values[frame] = min(1.0, amplitude / peak)
    return values


def _pose_image(pose: Image.Image, width: int, scale_y: float, angle: float,
                warmth: float) -> Image.Image:
    sprite = pose.resize((width, round(pose.height * width / pose.width * scale_y)), Image.Resampling.LANCZOS)
    if warmth > 0:
        tint = Image.new("RGB", sprite.size, (255, 166, 91))
        rgb = Image.blend(sprite.convert("RGB"), tint, min(.20, warmth * .20))
        rgb.putalpha(sprite.getchannel("A"))
        sprite = rgb
    return sprite.rotate(angle, Image.Resampling.BICUBIC, expand=True)


def _frame(folder: Path, spec: dict, planet: Image.Image, sprites: list[Image.Image],
           envelope: list[float], frame: int) -> Image.Image:
    width, height, fps = spec["width"], spec["height"], spec["fps"]
    shot = next(s for s in spec["shots"] if s["start_frame"] <= frame < s["end_frame"])
    index = spec["shots"].index(shot)
    progress = (frame - shot["start_frame"]) / (shot["end_frame"] - shot["start_frame"])
    ease = smooth(progress)
    move = shot.get("camera", {}).get("move", "hold")
    # The background is the matching Blender frame, with real 3D camera and
    # shader motion. This compositor must never fall back to a still image.
    base = planet.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")
    pose = sprites[min(index, len(sprites) - 1)]
    sprite_width = round(width * (.22 if index == 0 else .19))
    amplitude = envelope[frame]
    breath = 1.0 + .015 * math.sin(2 * math.pi * frame / fps * .9)
    speech_bounce = .018 * amplitude
    height_scale = breath + speech_bounce
    tilt = 1.8 * math.sin(frame / fps * 2.3) + 2.5 * amplitude
    if move == "dive":
        tilt += 2.0 * math.sin(frame * .8) * math.sin(math.pi * progress)
    if move == "dolly_out":
        tilt += 7 * math.sin(math.pi * progress)
    warmth = math.sin(math.pi * progress) if move == "dive" else 0
    sprite = _pose_image(pose, sprite_width, height_scale, tilt, warmth)
    if move == "dive":
        x = width * .51 + 18 * math.sin(frame / fps * 5)
        y = height * (.27 + .49 * (1 - math.cos(math.pi * progress)) / 2)
    elif move == "dolly_out":
        x = width * .51
        y = height * (.78 + .08 * smooth(progress / .55) if progress < .55
                      else .86 - .13 * smooth((progress - .55) / .45))
    else:
        x = width * (.28 + .02 * ease)
        y = height * (.37 + .025 * ease)
    y -= height * .005 * amplitude
    # Four-frame anticipation and alpha blend at a pose change. Ease-out-back
    # supplies the release after the slight squash.
    transition = frame - shot["start_frame"]
    if index > 0 and transition < 5:
        alpha = smooth(transition / 4)
        old = _pose_image(sprites[index - 1], sprite_width, .95 + .05 * alpha,
                          tilt - 2, warmth)
        old.putalpha(old.getchannel("A").point(lambda value: round(value * (1 - alpha))))
        base.alpha_composite(old, (round(x - old.width / 2), round(y - old.height / 2)))
        overshoot = 1 + .07 * math.sin(math.pi * alpha) * (1 - alpha)
        sprite = _pose_image(pose, sprite_width, (.94 + .06 * alpha) * overshoot * height_scale,
                             tilt, warmth)
        sprite.putalpha(sprite.getchannel("A").point(lambda value: round(value * alpha)))
    base.alpha_composite(sprite, (round(x - sprite.width / 2), round(y - sprite.height / 2)))
    popup = shot.get("popup")
    if popup and progress > .29:
        card = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(card, "RGBA")
        font = _font(36)
        lines = []
        current = ""
        for word in popup.split():
            candidate = f"{current} {word}".strip()
            if current and draw.textbbox((0, 0), candidate, font=font)[2] > width - 110:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        text_width = max(draw.textbbox((0, 0), line, font=font)[2] for line in lines)
        left = (width - text_width) // 2
        reveal = (progress - .29) / .14
        top = round(135 + 55 * (1 - ease_out_back(reveal)))
        draw.rounded_rectangle((left - 25, top, left + text_width + 25, top + 24 + 48 * len(lines)),
                               18, fill=(8, 20, 35, 225))
        for row, line in enumerate(lines):
            line_width = draw.textbbox((0, 0), line, font=font)[2]
            draw.text(((width - line_width) // 2, top + 12 + 48 * row), line,
                      font=font, fill=(255, 235, 184))
        opacity = smooth(reveal) * smooth((1 - progress) / .1)
        card.putalpha(card.getchannel("A").point(lambda value: round(value * opacity)))
        base.alpha_composite(card)
    return base.convert("RGB")


def _run(command: list[str], log: Path) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    with log.open("a", encoding="utf-8") as stream:
        stream.write("COMMAND " + " ".join(command) + "\n")
        stream.write(result.stdout + result.stderr + "\n")
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(command[:3])}; see {log}")


def _blender_path(folder: Path) -> Path:
    configured = os.environ.get("BLENDER_PATH")
    env_file = folder.parents[1] / ".env"
    if not configured and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("BLENDER_PATH="):
                configured = line.partition("=")[2].strip().strip('"')
                break
    configured = configured or shutil.which("blender")
    if not configured or not Path(configured).is_file():
        raise FileNotFoundError("BLENDER_PATH: Blender 5.3 executable required")
    return Path(configured)


def render_prototype(folder: Path, spec: dict) -> Path:
    if len(spec["shots"]) != 3:
        raise ValueError("prototype path is for the three sourced shots only")
    if (spec["width"], spec["height"]) != (1080, 1920):
        raise ValueError("prototype compositor currently requires 1080x1920")
    for index, shot in enumerate(spec["shots"], 1):
        wav = folder / "audio" / f"shot_{index:02d}.wav"
        if not wav.is_file():
            raise FileNotFoundError(wav)
        if wav_seconds(wav) > (shot["end_frame"] - shot["start_frame"]) / spec["fps"] + .1:
            raise ValueError(f"{shot['id']}: voice exceeds shot slot; retime the script, do not truncate WAV")
    scene_path = folder / "planet_boolean_v4.blend"
    if not scene_path.is_file():
        raise FileNotFoundError(scene_path)
    root = folder.parents[1]
    blender_frames = folder / "renders" / "planet_anim_frames"
    log = folder / "logs" / "EP_056_render.log"
    _run([str(_blender_path(folder)), "-b", "-t", "4", "--python",
          str(root / "engine" / "blender_animate.py"), "--", "--blend", str(scene_path),
          "--script", str(folder / "script.json"), "--out", str(blender_frames),
          "--preview-scale", "50"], log)
    sprites = [Image.open(folder / "sprites" / f"pose_01_0{i}.png").convert("RGBA") for i in range(1, 4)]
    envelope = _speech_envelope(folder, spec)
    (folder / "audio" / "speech_envelope.json").write_text(
        json.dumps({"fps": spec["fps"], "amplitude": envelope}), encoding="utf-8")
    frames = folder / "renders" / "prototype_v4_frames"
    frames.mkdir(parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(scene_path.read_bytes() + (folder / "script.json").read_bytes()
                                 + Path(__file__).read_bytes()
                                 + (blender_frames / "source.sha256").read_bytes()).hexdigest()
    marker = frames / "source.sha256"
    resume = marker.is_file() and marker.read_text() == fingerprint
    total = spec["shots"][-1]["end_frame"]
    for frame in range(total):
        target = frames / f"frame_{frame:04d}.png"
        if resume and target.is_file() and target.stat().st_size > 0:
            continue
        background = blender_frames / f"planet_{frame:04d}.png"
        if not background.is_file():
            raise FileNotFoundError(background)
        with Image.open(background) as planet:
            _frame(folder, spec, planet.convert("RGBA"), sprites, envelope, frame).save(target)
    marker.write_text(fingerprint)

    output = folder / "renders" / "EP_056_prototype_3shots.mp4"
    temp = output.with_suffix(".tmp.mp4")
    inputs = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(spec["fps"]),
              "-i", str(frames / "frame_%04d.png")]
    for index in range(1, 4):
        inputs += ["-i", str(folder / "audio" / f"shot_{index:02d}.wav")]
    delays = []
    for index, shot in enumerate(spec["shots"], 1):
        delay = round(shot["start_frame"] / spec["fps"] * 1000)
        delays.append(f"[{index}:a]adelay={delay}|{delay}[v{index}]")
    mix = ";".join(delays + ["[v1][v2][v3]amix=inputs=3:normalize=0,alimiter=limit=0.9[a]"])
    command = inputs + ["-filter_complex", mix, "-map", "0:v", "-map", "[a]", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", "-r", str(spec["fps"]),
                        "-c:a", "aac", "-b:a", "160k", "-t", str(total / spec["fps"]), str(temp)]
    _run(command, log)
    temp.replace(output)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
                            "-of", "json", str(output)], capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not video or not audio or (video["width"], video["height"]) != (1080, 1920):
        raise RuntimeError("ffprobe validation failed")
    (folder / "logs" / "EP_056_ffprobe.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return output
