from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


ROOT = Path(__file__).resolve().parent
W, H, FPS = 540, 960, 30


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def rgba_crop(sheet: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    crop = np.asarray(sheet.crop(box).convert("RGB"), dtype=np.uint8)
    dist = 255 - crop.min(axis=2)
    alpha = np.clip((dist.astype(np.float32) - 5) * 5.2, 0, 255).astype(np.uint8)
    rgba = np.dstack([crop, alpha])
    ys, xs = np.where(alpha > 10)
    if len(xs):
        rgba = rgba[max(0, ys.min()-5):min(rgba.shape[0], ys.max()+6), max(0, xs.min()-5):min(rgba.shape[1], xs.max()+6)]
    return Image.fromarray(rgba, "RGBA")


def sprites() -> tuple[list[Image.Image], list[Image.Image]]:
    sheet = Image.open(ROOT / "assets" / "characters_sheet.png").convert("RGB")
    sw, sh = sheet.size
    minh, an = [], []
    for col in range(4):
        x0, x1 = col * sw // 4, (col + 1) * sw // 4
        minh.append(rgba_crop(sheet, (x0, 0, x1, sh // 2)))
        an.append(rgba_crop(sheet, (x0, sh // 2, x1, sh)))
    return minh, an


MINH, AN = sprites()


def paste_sprite(frame: Image.Image, sprite: Image.Image, center: tuple[float, float], height: int,
                 angle: float = 0, opacity: float = 1.0) -> None:
    scale = height / sprite.height
    im = sprite.resize((max(1, int(sprite.width * scale)), height), Image.Resampling.LANCZOS)
    if angle:
        im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    if opacity < 1:
        alpha = im.getchannel("A").point(lambda v: int(v * opacity))
        im.putalpha(alpha)
    frame.alpha_composite(im, (int(center[0] - im.width / 2), int(center[1] - im.height / 2)))


def stars(frame: Image.Image, t: float, strength: float = 1.0) -> None:
    draw = ImageDraw.Draw(frame, "RGBA")
    rng = np.random.default_rng(62062)
    for x, y, r, a in zip(rng.integers(0, W, 90), rng.integers(0, H, 90), rng.integers(1, 3, 90), rng.integers(50, 190, 90)):
        pulse = 0.65 + 0.35 * math.sin(t * 1.1 + x * .03)
        draw.ellipse((x-r, y-r, x+r, y+r), fill=(220, 235, 255, int(a * pulse * strength)))


def jupiter(frame: Image.Image, cx: float, cy: float, radius: float, t: float, red_spot: bool = True) -> None:
    size = int(radius * 2)
    yy, xx = np.mgrid[-radius:radius:complex(size), -radius:radius:complex(size)]
    rr = np.sqrt(xx * xx + yy * yy)
    mask = rr <= radius
    z = np.sqrt(np.clip(radius * radius - rr * rr, 0, None)) / radius
    lat = yy / radius
    phase = (t * 18 + xx * (0.025 + 0.018 * np.sin(lat * 16)))
    bands = 0.5 + 0.5 * np.sin(lat * 31 + 0.45 * np.sin(lat * 73) + phase * .018)
    fine = 0.5 + 0.5 * np.sin(lat * 88 - phase * .025)
    base_a = np.array([185, 126, 72], float)
    base_b = np.array([239, 210, 165], float)
    rgb = base_a[None, None, :] * bands[..., None] + base_b[None, None, :] * (1 - bands[..., None])
    rgb += (fine[..., None] - .5) * np.array([32, 20, 8])
    light = np.clip(0.22 + 0.78 * (0.55 * z + 0.45 * np.clip((-xx / radius + .3), 0, 1)), 0, 1)
    rgb *= light[..., None]
    if red_spot:
        sx = xx - radius * .30
        sy = yy - radius * .17
        spot = np.exp(-((sx/(radius*.23))**2 + (sy/(radius*.105))**2) * 3.1)
        rgb = rgb * (1 - spot[..., None] * .58) + np.array([184, 70, 39])[None, None, :] * spot[..., None] * .72
    alpha = np.where(mask, np.clip(z * 2.2, 0, 1) * 255, 0).astype(np.uint8)
    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), alpha])
    globe = Image.fromarray(rgba, "RGBA").filter(ImageFilter.GaussianBlur(.45))
    frame.alpha_composite(globe, (int(cx - radius), int(cy - radius)))
    draw = ImageDraw.Draw(frame, "RGBA")
    draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), outline=(255, 220, 175, 70), width=max(1, int(radius*.012)))


def clouds(frame: Image.Image, t: float, depth: float, dark: float = 0.0) -> None:
    draw = ImageDraw.Draw(frame, "RGBA")
    palettes = [(245,219,174), (188,126,66), (101,74,67), (37,58,74)]
    rng = np.random.default_rng(880)
    for layer in range(22):
        z = (layer / 21 + t * (.035 + layer * .0018)) % 1
        y = int(-90 + z * 1140)
        scale = .35 + z * 1.9
        x = int((rng.integers(-100, W+100) + math.sin(t*.8 + layer)*80) % (W+240) - 120)
        col = palettes[min(3, int(depth * 3.6 + layer % 2 * .25))]
        col = tuple(int(c * (1-dark*.65)) for c in col)
        rx, ry = int(95*scale), int(35*scale)
        draw.ellipse((x-rx, y-ry, x+rx, y+ry), fill=(*col, int(65 + 80*z)))
        draw.ellipse((x-rx*.45, y-ry*1.2, x+rx*.7, y+ry*.65), fill=(*col, int(50 + 65*z)))


def molecule_field(frame: Image.Image, t: float, compression: float, metallic: bool = False) -> None:
    draw = ImageDraw.Draw(frame, "RGBA")
    rng = np.random.default_rng(351)
    count = int(25 + compression * 90)
    for i in range(count):
        base_x = int(rng.integers(25, W-25))
        base_y = int(rng.integers(50, H-50))
        x = base_x + math.sin(t*1.5 + i)*8*(1-compression)
        y = base_y + math.cos(t*1.2 + i*.7)*7*(1-compression)
        r = 3 + int(compression * 4)
        col = (115, 214, 229, 150) if not metallic else (125, 183, 190, 170)
        draw.ellipse((x-r, y-r, x+r, y+r), fill=col)
        if i % 3 == 0:
            draw.line((x, y, x+12, y+5), fill=(*col[:3], 65), width=1)


def probe(frame: Image.Image, cx: float, cy: float, t: float, crush: float) -> None:
    draw = ImageDraw.Draw(frame, "RGBA")
    w = 92 * (1 - crush*.24)
    h = 118 * (1 - crush*.08)
    wobble = math.sin(t*5)*crush*9
    body = [(cx-w/2+wobble,cy-h/2),(cx+w/2,cy-h*.38),(cx+w*.42-wobble,cy+h/2),(cx-w*.46,cy+h*.38)]
    draw.polygon(body, fill=(170,176,182,255), outline=(65,70,76,255), width=4)
    draw.ellipse((cx-24,cy-21,cx+24,cy+27), fill=(40,63,77,255), outline=(220,236,240,220), width=3)
    draw.line((cx-w/2,cy, cx-w*.95,cy+35), fill=(115,120,125,255), width=5)
    draw.line((cx+w/2,cy, cx+w*.95,cy+35), fill=(115,120,125,255), width=5)
    draw.line((cx,cy-h/2, cx,cy-h*.82), fill=(210,215,220,255), width=3)
    blink = 255 if int(t*4)%2 == 0 else 80
    draw.ellipse((cx+24,cy-h*.31,cx+33,cy-h*.31+9), fill=(255,45,35,blink))


def scene_frame(t: float, duration: float, shot: int) -> Image.Image:
    p = ease(t / max(duration, .001))
    if shot in {1, 8}:
        frame = Image.new("RGBA", (W, H), (3, 7, 18, 255)); stars(frame, t)
    elif shot <= 3:
        frame = Image.new("RGBA", (W, H), (49, 67, 79, 255))
    elif shot <= 5:
        v = int(24 - p*13)
        frame = Image.new("RGBA", (W, H), (v, int(v*1.12), int(v*1.45), 255))
    else:
        frame = Image.new("RGBA", (W, H), (8, 14, 23, 255))
    draw = ImageDraw.Draw(frame, "RGBA")

    if shot == 1:
        radius = 310 + p * 245
        jupiter(frame, W*.51, H*.71 + p*95, radius, t, True)
        y = 110 + p * 420
        paste_sprite(frame, MINH[0 if p < .3 else 1], (W*.52, y), int(92 + p*65), angle=-8+p*20)
        if p > .72:
            clouds(frame, t, .2, 0)
    elif shot == 2:
        depth = p
        clouds(frame, t, depth, 0)
        # Volumetric colour zones blend through fog; no hard onion-shell bands.
        fog = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fog, "RGBA")
        for k, col in enumerate([(242,225,184,42),(202,139,72,45),(74,105,128,48)]):
            y = 125 + k*275 + math.sin(t*.7+k)*14
            for j in range(7):
                x = -70 + j*105 + math.sin(t*(.35+j*.02)+j)*28
                fd.ellipse((x, y-85, x+190, y+115), fill=col)
        fog = fog.filter(ImageFilter.GaussianBlur(35))
        frame.alpha_composite(fog)
        paste_sprite(frame, MINH[1], (W*.36, 155+p*650), 125, angle=15+math.sin(t*1.7)*9)
        paste_sprite(frame, AN[1], (W*.79, 680), 205, opacity=.95)
    elif shot == 3:
        clouds(frame, t*1.7, .45, .08)
        angle = math.sin(t*1.35)*34
        paste_sprite(frame, MINH[1], (W*.50+math.sin(t*.8)*52, H*.46), 210, angle=angle)
        for i in range(8):
            y = 100+i*105+(t*155*(1+i*.05))%105
            draw.arc((-120,y-55,W+140,y+95), 190, 350, fill=(230,225,197,70), width=7)
        # force arrows without labels
        draw.line((W*.2,H*.32,W*.2,H*.65), fill=(255,188,55,220), width=8)
        draw.polygon([(W*.2,H*.69),(W*.17,H*.62),(W*.23,H*.62)], fill=(255,188,55,220))
        draw.line((W*.82,H*.66,W*.82,H*.36), fill=(85,216,238,220), width=8)
        draw.polygon([(W*.82,H*.32),(W*.79,H*.39),(W*.85,H*.39)], fill=(85,216,238,220))
    elif shot == 4:
        clouds(frame, t*.55, .75, .35+p*.35)
        molecule_field(frame, t, p*.55)
        halo = int(220*(1-p))
        draw.ellipse((W*.5-40, -30, W*.5+40, 50), fill=(255,230,170,halo))
        paste_sprite(frame, MINH[2], (W*.51,H*.48+p*95), 205, angle=math.sin(t)*6)
    elif shot == 5:
        molecule_field(frame, t, p)
        # compression rings continuously contract; never form a water line
        for i in range(5):
            r = 250 - ((t*58+i*70)%310)
            if r > 8:
                draw.ellipse((W/2-r,H/2-r,W/2+r,H/2+r), outline=(92,206,220,int(20+80*p)), width=4)
        paste_sprite(frame, MINH[2], (W*.62,H*.61+p*45), 170, angle=-10+math.sin(t*.6)*7)
        paste_sprite(frame, AN[2], (W*.22,H*.34), 190)
    elif shot == 6:
        molecule_field(frame, t, .92)
        crush = ease(max(0,(p-.18)/.68))
        probe(frame, W*.68,H*.48,t,crush)
        paste_sprite(frame, MINH[2], (W*.28,H*.55), 190, opacity=max(.22,1-p*.72))
        for r in [210,160,110]:
            rr = r*(1-.16*math.sin(t*1.7+r))
            draw.ellipse((W*.68-rr,H*.48-rr,W*.68+rr,H*.48+rr), outline=(255,88,60,40), width=4)
    elif shot == 7:
        molecule_field(frame, t, 1, metallic=True)
        for i in range(14):
            a = t*.38+i*.45
            r = 35+i*17
            x = W/2+math.cos(a)*r
            y = H/2+math.sin(a)*r*.72
            draw.arc((x-r*.45,y-r*.18,x+r*.45,y+r*.18), 0, 300, fill=(90,185,196,75), width=5)
        # Fuzzy core: drifting blurred volumes, deliberately without a hard shell.
        core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core, "RGBA")
        rng = np.random.default_rng(6281)
        for i in range(34):
            a = i * 2.399 + t * (.05 + (i % 3) * .012)
            r = 22 + (i % 9) * 17
            x = W/2 + math.cos(a) * r * .70
            y = H*.55 + math.sin(a) * r * .40
            rx = int(58 + rng.integers(0, 68))
            ry = int(32 + rng.integers(0, 45))
            col = (116 + i%3*12, 78 + i%4*8, 68 + i%2*12, 18)
            cd.ellipse((x-rx,y-ry,x+rx,y+ry), fill=col)
        core = core.filter(ImageFilter.GaussianBlur(28))
        frame.alpha_composite(core)
        paste_sprite(frame, AN[3], (W*.18,H*.76), 180, opacity=.9)
    elif shot == 8:
        radius = 425 - p*230
        jupiter(frame, W*.50, H*.48, radius, t, True)
        # trajectory remains suspended inside planet; it never reaches a surface
        draw.line((W*.49,H*.18,W*.50,H*.63), fill=(100,225,246,190), width=4)
        for i in range(8):
            y = H*.22+i*48
            draw.ellipse((W*.50-3,y-3,W*.50+3,y+3), fill=(225,245,255,180))
        paste_sprite(frame, MINH[3], (W*.20,H*.78), 190)
        paste_sprite(frame, AN[3], (W*.80,H*.78), 190)
    return frame


def main() -> None:
    manifest = json.loads((ROOT / "audio" / "voice_manifest.json").read_text(encoding="utf-8"))
    starts = [float(row["start"]) for row in manifest["lines"]]
    ends = [starts[i+1] if i+1 < len(starts) else float(manifest["duration"]) + 1.15 for i in range(8)]
    total = ends[-1]
    output = ROOT / "renders" / "visual_clean.mp4"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total_frames = int(math.ceil(total * FPS))
    try:
        for fi in range(total_frames):
            absolute = fi / FPS
            shot = max(i for i, start in enumerate(starts) if start <= absolute)
            local = absolute - starts[shot]
            duration = ends[shot] - starts[shot]
            frame = scene_frame(local, duration, shot + 1).convert("RGB")
            # restrained film finish
            frame = ImageEnhance.Color(frame).enhance(.90)
            frame = ImageEnhance.Contrast(frame).enhance(1.07)
            proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
            if fi % 150 == 0:
                print(f"FRAME {fi}/{total_frames}", flush=True)
    finally:
        if proc.stdin:
            proc.stdin.close()
        code = proc.wait()
    if code:
        raise SystemExit(code)
    (ROOT / "reports" / "render_manifest.json").write_text(json.dumps({
        "resolution_working": [W,H], "fps": FPS, "duration": total,
        "shots": [{"shot": i+1,"start":starts[i],"end":ends[i]} for i in range(8)],
        "burned_in_text": False, "host": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
