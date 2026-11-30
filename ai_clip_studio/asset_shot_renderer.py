"""Local layered PNG/JPEG renderer for asset_shot_contract projects."""
import argparse
import json
import subprocess
from pathlib import Path
from PIL import Image
from .asset_shot_contract import compile_project


def render(project, asset_root, output, audio):
    plan = compile_project(project, Path(asset_root))
    audio = Path(audio).resolve(strict=True)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    images = {}
    for key, path in plan['assets'].items():
        with Image.open(path) as source:
            images[key] = source.convert('RGBA')
    w, h, fps = plan['width'], plan['height'], plan['fps']
    command = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt',
               'rgb24', '-s', f'{w}x{h}', '-r', str(fps), '-i', 'pipe:0',
               '-i', str(audio), '-map', '0:v', '-map', '1:a:0', '-af', 'apad',
               '-t', str(plan['total_frames']/fps), '-c:v', 'libx264',
               '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p',
               '-c:a', 'aac', '-movflags', '+faststart', str(output)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for shot in plan['shots']:
            prepared = []
            for layer in shot['layers']:
                image = images[layer['asset']]
                size = layer.get('size', image.size)
                prepared.append((layer, image.resize(tuple(map(int, size)), Image.Resampling.LANCZOS)))
            for frame in range(shot['frames']):
                t = frame / max(1, shot['frames']-1)
                t = t*t*(3-2*t)
                canvas = Image.new('RGBA', (w, h), shot.get('background', '#182438'))
                for layer, image in prepared:
                    start = layer.get('position', [0, 0])
                    end = layer.get('end_position', start)
                    xy = tuple(round(a+(b-a)*t) for a, b in zip(start, end))
                    canvas.alpha_composite(image, xy)
                process.stdin.write(canvas.convert('RGB').tobytes())
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError('FFmpeg render failed')
    except BaseException:
        process.kill()
        process.wait()
        raise
    return plan


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('project', type=Path)
    parser.add_argument('--asset-root', type=Path, required=True)
    parser.add_argument('--audio', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    render(json.loads(args.project.read_text(encoding='utf-8')), args.asset_root, args.out, args.audio)
