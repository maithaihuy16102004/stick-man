"""Headless Blender 5.3 multi-heading & isometric transparent RGBA sprite sheet builder for all VEBAY 3D Blocky Kit GLBs."""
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
A3D = ROOT / "assets" / "3d"
SPRITE_DIR = A3D / "sprites"
DEFAULT_BLENDER = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"

VEHICLE_16DIR_ASSETS: dict[str, dict[str, object]] = {
    "vebay_veh_highspeed_train": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_veh_passenger_airliner": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_veh_container_ship": {"pose_frame": 15, "el_deg": 32.0},
    "vebay_veh_oil_tanker": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_mil_naval_destroyer": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_mil_aircraft_carrier": {"pose_frame": 1, "el_deg": 34.0},
    "vebay_mil_battle_tank": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_mil_fighter_jet": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_mil_cruise_missile": {"pose_frame": 1, "el_deg": 30.0},
    "vebay_veh_heavy_truck": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_veh_car_blocky": {"pose_frame": 1, "el_deg": 32.0},
    "vebay_veh_deepsea_sub": {"pose_frame": 1, "el_deg": 28.0},
    "vebay_space_satellite": {"pose_frame": 15, "el_deg": 32.0},
    "vebay_space_launch_rocket": {"pose_frame": 1, "el_deg": 24.0},
    "vebay_bio_blue_whale": {"pose_frame": 13, "el_deg": 34.0},
}

POSE_OVERRIDES: dict[str, int] = {
    "vebay_fx_explosion_fireball": 14,
    "vebay_infra_wind_turbine": 10,
    "vebay_fx_red_cross": 16,
    "vebay_fx_map_pin_star": 1,
}


def _eval_mesh_bbox() -> tuple[tuple[float, float, float], float]:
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
    return (cx, cy, cz), max(0.5, rad)


def _setup_workbench_rgba(res_px: int) -> object:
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
    cam_data.clip_start = 0.1
    cam_data.clip_end = 5000.0
    cam = bpy.data.objects.new("sprite_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def _blender_render_cells(asset_ids: list[str], tmp_dir: Path) -> None:
    import bpy
    import mathutils

    tmp_dir.mkdir(parents=True, exist_ok=True)
    for asset_id in asset_ids:
        glb_path = A3D / "models" / f"{asset_id}.glb"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb_path.resolve()))
        sc = bpy.context.scene
        is_vec = asset_id in VEHICLE_16DIR_ASSETS
        vcfg = VEHICLE_16DIR_ASSETS.get(asset_id, {})
        pose_frame = int(vcfg.get("pose_frame") or POSE_OVERRIDES.get(asset_id, 1))
        sc.frame_set(pose_frame)

        res_cell = 256 if is_vec else 512
        cam = _setup_workbench_rgba(res_cell)
        center, rad = _eval_mesh_bbox()
        cx, cy, cz = center
        dist = rad * (3.55 if is_vec else 3.70) + 0.5

        if is_vec:
            el = float(vcfg.get("el_deg", 32.0))
            angles = [(k * 22.5, el) for k in range(16)]
        else:
            angles = [(35.0, 24.0), (125.0, 24.0), (215.0, 24.0), (305.0, 24.0)]

        for k, (az_deg, el_deg) in enumerate(angles):
            th = math.radians(az_deg)
            el_r = math.radians(el_deg)
            d_h = dist * math.cos(el_r)
            d_v = dist * math.sin(el_r)
            cam.location = (cx + d_h * math.sin(th), cy - d_h * math.cos(th), cz + d_v)
            direction = mathutils.Vector((cx, cy, cz)) - cam.location
            cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            sc.frame_set(pose_frame)
            cell_p = tmp_dir / f"{asset_id}_{k:02d}.png"
            sc.render.filepath = str(cell_p)
            bpy.ops.render.render(write_still=True)
        print(f"CELLS_OK {asset_id} count={len(angles)}", flush=True)


def _stitch_all(asset_ids: list[str], tmp_dir: Path, only: set[str]) -> None:
    from PIL import Image

    SPRITE_DIR.mkdir(parents=True, exist_ok=True)
    sprite_man_p = SPRITE_DIR / "manifest.json"
    existing: dict[str, dict[str, object]] = {}
    if only and sprite_man_p.is_file():
        try:
            old_m = json.loads(sprite_man_p.read_text(encoding="utf-8"))
            existing = {str(it["asset_id"]): it for it in (old_m.get("items") or []) if isinstance(it, dict)}
        except Exception:
            existing = {}

    items_out: list[dict[str, object]] = []
    for aid in asset_ids:
        if only and aid not in only:
            if aid in existing:
                items_out.append(existing[aid])
            continue
        is_vec = aid in VEHICLE_16DIR_ASSETS
        res_cell = 256 if is_vec else 512
        cols, rows = (4, 4) if is_vec else (2, 2)
        total_cells = cols * rows
        out_name = f"{aid}_16dir.png" if is_vec else f"{aid}_4view.png"
        sheet = Image.new("RGBA", (cols * res_cell, rows * res_cell), (0, 0, 0, 0))
        for k in range(total_cells):
            cell_p = tmp_dir / f"{aid}_{k:02d}.png"
            if not cell_p.is_file():
                raise FileNotFoundError(f"Missing rendered sprite cell: {cell_p}")
            with Image.open(cell_p) as cell_im:
                sheet.paste(cell_im.convert("RGBA"), ((k % cols) * res_cell, (k // cols) * res_cell))
            cell_p.unlink(missing_ok=True)
        out_path = SPRITE_DIR / out_name
        sheet.save(out_path, optimize=True)
        items_out.append({
            "asset_id": aid,
            "kind": "vehicle_16dir" if is_vec else "diorama_4view",
            "path": out_path.relative_to(ROOT).as_posix(),
            "cols": cols,
            "rows": rows,
            "cell_px": res_cell,
            "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        })
        print(f"SPRITE_OK {aid} -> {out_path.relative_to(ROOT).as_posix()}", flush=True)

    sprite_man_p.write_text(
        json.dumps(
            {
                "schema": "vebay.blocky-sprites.v1",
                "license": "CC0-1.0",
                "count": len(items_out),
                "items": items_out,
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(f"BLOCKY_SPRITES_DONE count={len(items_out)} manifest={sprite_man_p}", flush=True)


def main() -> None:
    argv = sys.argv
    raw = argv[argv.index("--") + 1 :] if "--" in argv else argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--blender-worker", action="store_true")
    args = ap.parse_args(raw)
    only = set(args.only or [])

    man_path = A3D / "blocky_kit_manifest.json"
    if not man_path.is_file():
        raise SystemExit(f"Missing {man_path}; run tools/blender_build_blocky_kit.py first")
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    all_ids = [
        str(m["asset_id"])
        for m in manifest
        if not str(m.get("asset_id") or "").startswith("vebay_char_blocky_")
    ]
    for extra_id in sorted(only):
        if extra_id not in all_ids and not extra_id.startswith("vebay_char_blocky_"):
            all_ids.append(extra_id)
    target_ids = [aid for aid in all_ids if not only or aid in only]
    tmp_dir = SPRITE_DIR / "_tmp_cells"

    if args.blender_worker:
        _blender_render_cells(target_ids, tmp_dir)
        return

    cmd = [
        str(DEFAULT_BLENDER), "-b", "--factory-startup", "--python-exit-code", "1",
        "--python", str(Path(__file__).resolve()),
        "--", "--blender-worker",
        *(["--only", *sorted(only)] if only else []),
    ]
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), check=True)
        if proc.returncode != 0:
            raise SystemExit(proc.returncode)
        _stitch_all(all_ids, tmp_dir, only)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
