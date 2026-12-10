"""Synthetic MP4 fixtures for the V23 QA acceptance tests (real H.264/AAC files)."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

W, H, FPS = 360, 640, 24


def _speechy_audio(path: Path, seconds: float, sr: int = 48000, seed: int = 7) -> None:
    rng = np.random.default_rng(seed)
    n = int(round(seconds * sr))
    t = np.arange(n) / sr
    env = (0.55 + 0.45 * np.sin(2 * np.pi * 3.7 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.9 * t + 1.0))
    left = rng.standard_normal(n) * 0.2 * env + 0.08 * np.sin(2 * np.pi * 220 * t) * env
    right = rng.standard_normal(n) * 0.2 * env + 0.08 * np.sin(2 * np.pi * 330 * t) * env
    stereo = np.clip(np.stack([left, right], axis=1), -0.9, 0.9)
    pcm = (stereo * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def write_video(path: Path, frames, seconds: float, width: int = W, height: int = H) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wav = path.with_suffix(".wav")
    _speechy_audio(wav, seconds)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for frame in frames:
        proc.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")
    wav.unlink(missing_ok=True)
    return path


def write_video_no_audio(path: Path, frames) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for frame in frames:
        proc.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")
    return path


def black_only_frames(seconds: float = 0.8):
    for _ in range(max(1, int(round(seconds * FPS)))):
        yield np.zeros((H, W, 3), np.uint8)


def low_texture_pan_frames(seconds: float = 8.0):
    """Smooth sinusoidal ocean/desert shading with zero sharp corners, translated globally."""
    import cv2

    big_w, big_h = 900, 1100
    yy, xx = np.mgrid[0:big_h, 0:big_w].astype(np.float32)
    base = 128.0 + 55.0 * np.sin(xx / 55.0) + 45.0 * np.cos(yy / 65.0)
    rgb = np.stack([
        np.clip(base * 0.8, 0, 255),
        np.clip(base * 1.0, 0, 255),
        np.clip(255.0 - base * 0.5, 0, 255),
    ], axis=2).astype(np.uint8)
    rgb = cv2.GaussianBlur(rgb, (21, 21), 0)
    n = int(seconds * FPS)
    for i in range(n):
        p = i / max(1, n - 1)
        ox = int(round(40 + 260 * p))
        oy = int(round(40 + 180 * p))
        yield rgb[oy:oy + H, ox:ox + W]


def _disc(img: np.ndarray, cx: float, cy: float, r: float, color) -> None:
    h_img, w_img = img.shape[:2]
    yy, xx = np.ogrid[:h_img, :w_img]
    img[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = color


def good_frames(seconds: float = 8.0, black_at: tuple[float, float] | None = None,
                width: int = W, height: int = H):
    palette = [(30, 90, 160), (200, 120, 40), (40, 140, 90), (120, 50, 140), (180, 60, 60)]
    n = int(seconds * FPS)
    scale = width / float(W)
    for i in range(n):
        t = i / FPS
        if black_at and black_at[0] <= t < black_at[1]:
            yield np.zeros((height, width, 3), np.uint8)
            continue
        scene = int(t // 1.6)
        local = t - scene * 1.6
        img = np.empty((height, width, 3), np.uint8)
        img[:] = palette[scene % len(palette)]
        img[int(height * 0.62):, :] = np.array(palette[(scene + 2) % len(palette)]) // 2
        cx = (60 + (W - 120) * (local / 1.6)) * scale
        cy = height * 0.45 + 60 * scale * np.sin(local * 4)
        _disc(img, cx, cy, (30 + 25 * local) * scale, (250, 240, 220))
        _disc(img, width - cx, height * 0.3, 18 * scale, (20, 20, 20))
        yield img


def static_frames(seconds: float = 10.0):
    img = np.empty((H, W, 3), np.uint8)
    img[:] = (40, 110, 170)
    _disc(img, W / 2, H / 2, 90, (240, 220, 120))
    for _ in range(int(seconds * FPS)):
        yield img


def _map_texture(size: int = 1400, seed: int = 3) -> np.ndarray:
    import cv2

    rng = np.random.default_rng(seed)
    noise = rng.random((size // 8, size // 8)).astype(np.float32)
    noise = cv2.resize(noise, (size, size), interpolation=cv2.INTER_CUBIC)
    noise = cv2.GaussianBlur(noise, (0, 0), 9)
    land = noise > np.median(noise)
    img = np.zeros((size, size, 3), np.uint8)
    img[land] = (200, 180, 120)
    img[~land] = (40, 110, 190)
    for k in range(0, size, 70):
        img[k:k + 2, :] = (90, 90, 90)
        img[:, k:k + 2] = (90, 90, 90)
    return cv2.GaussianBlur(img, (3, 3), 0)


def map_zoom_frames(seconds: float = 10.0):
    import cv2

    tex = _map_texture()
    n = int(seconds * FPS)
    cx0, cy0 = 700.0, 700.0
    for i in range(n):
        p = i / max(1, n - 1)
        zoom = 1.0 + 0.6 * p + 0.03 * np.sin(p * 20)  # many small zoom pulses
        cx, cy = cx0 + 60 * p, cy0 - 40 * p
        half_w, half_h = 330 / zoom, 586 / zoom
        m = np.float32([[W / (2 * half_w), 0, -(cx - half_w) * W / (2 * half_w)],
                        [0, H / (2 * half_h), -(cy - half_h) * H / (2 * half_h)]])
        yield cv2.warpAffine(tex, m, (W, H), flags=cv2.INTER_LINEAR)


def clutter_frames(seconds: float = 8.0):
    rng = np.random.default_rng(11)
    n = int(seconds * FPS)
    rects = None
    for i in range(n):
        if i % 2 == 0 or rects is None:
            rects = [(int(rng.integers(0, W - 40)), int(rng.integers(0, H - 30)), int(rng.integers(14, 40)),
                      int(rng.integers(10, 30)), tuple(int(c) for c in rng.integers(30, 255, 3))) for _ in range(28)]
        img = np.empty((H, W, 3), np.uint8)
        img[:] = (25, 60, 110)
        for x, y, w, h, color in rects:
            img[y:y + h, x:x + w] = color
        yield img
