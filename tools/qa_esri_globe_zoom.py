"""Render a real-imagery globe-to-street camera probe using the production compositors."""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.editor_nhieuchuyen import map_tiles_and_osm as maps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lon", type=float, default=12.3398)
    parser.add_argument("--lat", type=float, default=45.4342)
    parser.add_argument("--stills-only", action="store_true")
    parser.add_argument("--full-hd", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=args.stills_only)
    center = (args.lon, args.lat)
    fps, frames = 60, 300
    size = (1080,1920) if args.full_hd else (360,640)

    @lru_cache(maxsize=2)
    def mosaic(level, size):
        # An odd native tier starts 1.5 zoom levels below its nominal scale.
        px, py = maps.lonlat_to_px(*center, level)
        w, h = size
        half_scale = math.sqrt(2) if level % 2 and 7 <= level <= 15 else 1.
        x0, x1 = math.floor((px-w*half_scale-4)/256), math.floor((px+w*half_scale+4)/256)
        y0, y1 = math.floor((py-h*half_scale-4)/256), math.floor((py+h*half_scale+4)/256)
        image = Image.new("RGB", ((x1-x0+1)*256, (y1-y0+1)*256))
        coords = [(x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)]
        def load(xy):
            return maps.fetch_tile(level, *xy, preferred_provider="esri_world")[0]
        with ThreadPoolExecutor(2) as workers:
            for (x,y), tile in zip(coords, workers.map(load, coords)):
                image.paste(tile, ((x-x0)*256,(y-y0)*256))
        return image, dict(zoom=level, tx0=x0, ty0=y0, tx1=x1, ty1=y1,
                           sha256=hashlib.sha256(image.tobytes()).hexdigest(), providers=["esri_world"])

    def frame(z, size):
        cfg = dict(center=center, trajectory_fn=lambda t: (*center,z,0.,0.),
                   hillshade_strength=0., water_specular=False, auto_phase_a_push=False)
        globe_cfg = dict(cfg, match_terrain_camera=True, detail_map_ids=["regional"])
        if z < 5.95:
            region, metadata = mosaic(7, size)
            globe = maps.render_globe_3d_frame(size, {}, globe_cfg, 0.,
                loaded_mosaics={"regional": region}, mosaic_metas={"regional": metadata})
            if z < 5.65:
                return globe
        # Use true odd zoom tiers through the transfer band and preserve native density.
        level = max(math.ceil(z), min(15, 2*math.floor((z-5.5)/2)+7))
        image, meta = mosaic(level, size)
        terrain = maps.render_satellite_map_frame(size, image, meta, {}, cfg, 0.)
        if z >= 5.95:
            return terrain
        old_camera, new_camera = globe_cfg["_live_camera_state"], cfg["_live_camera_state"]
        for dlon, dlat in ((0.,0.), (.04,0.), (0.,.04)):
            point = (center[0]+dlon, center[1]+dlat)
            before = maps.project_lonlat_to_frame(*point,old_camera)
            after = maps.project_lonlat_to_frame(*point,new_camera)
            if math.dist(before, after) > 1.0:
                raise AssertionError(f"Projection drift at {z=:.3f}: {before} -> {after}")
        return maps.globe_to_map_handoff(globe, terrain, globe_cfg["_live_camera_state"],
                                         cfg["_live_camera_state"], (z-5.65)/0.30)

    video = args.output / "esri_zoom.mp4"
    command = ["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{size[0]}x{size[1]}",
               "-r",str(fps),"-i","pipe:0","-an","-c:v","libx264","-threads","2","-crf","17",
               "-pix_fmt","yuv420p","-movflags","+faststart",str(video)]
    if not args.stills_only:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:
            for i in range(frames):
                t = i/(frames-1)
                zoom = 2.5 + 13 * t*t*(3-2*t)
                enc.stdin.write(frame(zoom,size).convert("RGB").tobytes())
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("ffmpeg failed")
    snapshots = []
    for zoom in (2.5,5.65,5.8,5.95,8.7,13.5,15.5):
        name = f"z{zoom:.2f}.jpg"
        frame(zoom,(1080,1920)).convert("RGB").save(args.output / name, quality=96, subsampling=0)
        snapshots.append(name)
    print(json.dumps(dict(video=str(video), center=center, frames=frames, fps=fps, qc=snapshots,
                          source=maps.TILE_PROVIDERS["esri_world"]["source_url"])))


if __name__ == "__main__":
    main()
