"""Render all 35 real cloned MapEffect .glb 3D models via headless Blender 5.3 into assets/mapeffect/sprites/."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "assets" / "mapeffect" / "models"
SPRITE_DIR = ROOT / "assets" / "mapeffect" / "sprites"
DEFAULT_BLENDER = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"

DIRECTIONAL_16_MODELS = frozenset({
    "o-to-con",
    "xe-buyt",
    "xe-container",
    "may-xuc",
    "mo-hinh-tau-cao-toc",
    "may-bay-phan-luc",
    "tau-cho-hang",
})


def _eval_mesh_bbox():
    import bpy
    import mathutils

    deps = bpy.context.evaluated_depsgraph_get()
    pts: list[mathutils.Vector] = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(deps)
        for corner in ev.bound_box:
            pts.append(ev.matrix_world @ mathutils.Vector(corner))
    if not pts:
        return (0.0, 0.0, 0.0), 5.0
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    cz = 0.5 * (min(zs) + max(zs))
    rad = math.sqrt((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2 + (max(zs) - min(zs)) ** 2) * 0.5
    return (cx, cy, cz), max(0.25, rad)


def _setup_workbench_rgba(res_px: int):
    import bpy

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.show_shadows = True
    sc.render.resolution_x = res_px
    sc.render.resolution_y = res_px
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"

    cam_data = bpy.data.cameras.new("sprite_cam")
    cam_data.lens = 50.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 10000.0
    cam = bpy.data.objects.new("sprite_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def _blender_render_cells(model_ids: list[str], tmp_dir: Path) -> None:
    import bpy
    import mathutils

    tmp_dir.mkdir(parents=True, exist_ok=True)
    for mid in model_ids:
        glb_path = MODELS_DIR / f"{mid}.glb"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb_path.resolve()))
        sc = bpy.context.scene
        sc.frame_set(1)
        is_vec = mid in DIRECTIONAL_16_MODELS
        res_cell = 256 if is_vec else 384
        cam = _setup_workbench_rgba(res_cell)
        center, rad = _eval_mesh_bbox()
        cx, cy, cz = center
        dist = rad * (2.95 if is_vec else 3.10) + 0.15

        if is_vec:
            angles = [(k * 22.5, 32.0) for k in range(16)]
        else:
            angles = [(35.0, 26.0), (125.0, 26.0), (215.0, 26.0), (305.0, 26.0)]

        for k, (az_deg, el_deg) in enumerate(angles):
            th = math.radians(az_deg)
            el_r = math.radians(el_deg)
            d_h = dist * math.cos(el_r)
            d_v = dist * math.sin(el_r)
            cam.location = (cx + d_h * math.sin(th), cy - d_h * math.cos(th), cz + d_v)
            direction = mathutils.Vector((cx, cy, cz)) - cam.location
            cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            cell_p = tmp_dir / f"{mid}_{k:02d}.png"
            sc.render.filepath = str(cell_p)
            bpy.ops.render.render(write_still=True)
        print(f"GLB_CELLS_OK {mid} count={len(angles)}", flush=True)


def _stitch_all(model_ids: list[str], tmp_dir: Path) -> None:
    from PIL import Image

    SPRITE_DIR.mkdir(parents=True, exist_ok=True)
    items_out: list[dict[str, object]] = []
    for mid in model_ids:
        is_vec = mid in DIRECTIONAL_16_MODELS
        res_cell = 256 if is_vec else 384
        cols, rows = (4, 4) if is_vec else (2, 2)
        out_name = f"{mid}_16dir.png" if is_vec else f"{mid}_4view.png"
        sheet = Image.new("RGBA", (cols * res_cell, rows * res_cell), (0, 0, 0, 0))
        for k in range(cols * rows):
            cell_p = tmp_dir / f"{mid}_{k:02d}.png"
            if not cell_p.is_file():
                continue
            with Image.open(cell_p) as cell_im:
                sheet.paste(cell_im.convert("RGBA"), ((k % cols) * res_cell, (k // cols) * res_cell))
            cell_p.unlink(missing_ok=True)
        out_path = SPRITE_DIR / out_name
        sheet.save(out_path, optimize=True)
        items_out.append({
            "model_id": mid,
            "kind": "vehicle_16dir" if is_vec else "building_4view",
            "path": out_path.relative_to(ROOT).as_posix(),
            "cols": cols,
            "rows": rows,
            "cell_px": res_cell,
            "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        })
        print(f"SPRITE_OK {mid} -> {out_path.name}", flush=True)

    (SPRITE_DIR / "manifest.json").write_text(
        json.dumps({"schema": "vebay.mapeffect-glb-sprites.v1", "count": len(items_out), "items": items_out}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    argv = sys.argv
    raw = argv[argv.index("--") + 1 :] if "--" in argv else argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--blender-worker", action="store_true")
    args = ap.parse_args(raw)

    all_ids = sorted(p.stem for p in MODELS_DIR.glob("*.glb"))
    tmp_dir = SPRITE_DIR / "_tmp_cells"
    if args.blender_worker:
        _blender_render_cells(all_ids, tmp_dir)
        return

    cmd = [
        str(DEFAULT_BLENDER), "-b", "--factory-startup", "--python-exit-code", "1",
        "--python", str(Path(__file__).resolve()),
        "--", "--blender-worker",
    ]
    try:
        subprocess.run(cmd, cwd=str(ROOT), check=True)
        _stitch_all(all_ids, tmp_dir)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
