"""GLB binary validator, brand/license gate, and headless Blender 5.3 re-import checker."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLENDER = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"

FORBIDDEN_BRAND_TOKENS = (
    "a350",
    "a380",
    "airbus",
    "boeing",
    "737",
    "747",
    "777",
    "787",
    "yang ming",
    "yangming",
    "ym_south",
    "zim",
    "maersk",
    "msc",
    "evergreen",
    "cosco",
    "hapag",
    "cma cgm",
    "cma_cgm",
    "one_line",
)


def parse_glb(glb_path: Path) -> dict[str, Any]:
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"corrupt GLB (too small: {len(raw)} bytes): {glb_path}")
    magic, version, length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or length != len(raw):
        raise ValueError(f"invalid GLB header (magic={magic!r}, version={version}, len={length}/{len(raw)})")

    offset = 12
    gltf_json: dict[str, Any] | None = None
    has_bin_chunk = False
    bin_bytes = 0
    while offset + 8 <= len(raw):
        chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        chunk_data = raw[offset : offset + chunk_len]
        if len(chunk_data) != chunk_len:
            raise ValueError(f"truncated GLB chunk at offset {offset}")
        offset += chunk_len
        if chunk_type == 0x4E4F534A:  # JSON
            gltf_json = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:  # BIN
            has_bin_chunk = True
            bin_bytes += chunk_len

    if gltf_json is None or not has_bin_chunk:
        raise ValueError(f"GLB missing JSON or BIN chunk: {glb_path}")

    missing_uris: list[str] = []
    for buf in gltf_json.get("buffers") or []:
        if buf.get("uri"):
            missing_uris.append(f"buffer:{buf['uri']}")
    for img in gltf_json.get("images") or []:
        if img.get("uri"):
            missing_uris.append(f"image:{img['uri']}")

    materials = gltf_json.get("materials") or []
    textures = gltf_json.get("textures") or []
    images = gltf_json.get("images") or []
    meshes = gltf_json.get("meshes") or []
    accessors = gltf_json.get("accessors") or []

    tri_count = 0
    for mesh in meshes:
        for prim in mesh.get("primitives") or []:
            idx_acc = prim.get("indices")
            if idx_acc is not None and 0 <= idx_acc < len(accessors):
                tri_count += int(accessors[idx_acc].get("count", 0)) // 3
            else:
                pos_acc = (prim.get("attributes") or {}).get("POSITION")
                if pos_acc is not None and 0 <= pos_acc < len(accessors):
                    tri_count += int(accessors[pos_acc].get("count", 0)) // 3

    # Compute local bounds in GLB Y-up coordinates and map to Blender Z-up
    min_pt = [float("inf"), float("inf"), float("inf")]
    max_pt = [float("-inf"), float("-inf"), float("-inf")]
    for mesh in meshes:
        for prim in mesh.get("primitives") or []:
            pos_idx = (prim.get("attributes") or {}).get("POSITION")
            if pos_idx is None or not (0 <= pos_idx < len(accessors)):
                continue
            acc = accessors[pos_idx]
            lo = acc.get("min")
            hi = acc.get("max")
            if isinstance(lo, list) and len(lo) == 3 and isinstance(hi, list) and len(hi) == 3:
                for i in range(3):
                    min_pt[i] = min(min_pt[i], float(lo[i]))
                    max_pt[i] = max(max_pt[i], float(hi[i]))

    text_blobs: list[str] = [glb_path.name]
    for section in ("nodes", "meshes", "materials", "images", "textures"):
        for item in gltf_json.get(section) or []:
            if isinstance(item, dict) and item.get("name"):
                text_blobs.append(str(item["name"]))
    copyright_txt = str((gltf_json.get("asset") or {}).get("copyright") or "")
    if copyright_txt:
        text_blobs.append(copyright_txt)
    joined = " ".join(text_blobs).lower()
    brand_hits = [tok for tok in FORBIDDEN_BRAND_TOKENS if tok in joined]

    has_pbr = any(isinstance(m.get("pbrMetallicRoughness"), dict) for m in materials)
    has_base_tex = any(
        isinstance((m.get("pbrMetallicRoughness") or {}).get("baseColorTexture"), dict)
        for m in materials
    )
    return {
        "path": str(glb_path),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "generator": (gltf_json.get("asset") or {}).get("generator"),
        "missing_uris": missing_uris,
        "materials_count": len(materials),
        "textures_count": len(textures),
        "images_count": len(images),
        "meshes_count": len(meshes),
        "triangles": tri_count,
        "has_pbr_metallic_roughness": has_pbr,
        "has_embedded_base_color_texture": bool(has_base_tex and images and not missing_uris),
        "gltf_yup_bounds_min": min_pt if all(v != float("inf") for v in min_pt) else None,
        "gltf_yup_bounds_max": max_pt if all(v != float("-inf") for v in max_pt) else None,
        "brand_hits": brand_hits,
    }


def blender_reimport_check(glb_path: Path, blender_exe: Path = DEFAULT_BLENDER) -> dict[str, Any]:
    if not blender_exe.is_file():
        raise FileNotFoundError(f"portable Blender not found: {blender_exe}")
    if not glb_path.is_file():
        raise FileNotFoundError(f"GLB missing for re-import check: {glb_path}")

    script = r"""
import json, sys, addon_utils, bpy, mathutils
glb = sys.argv[sys.argv.index('--') + 1]
out_json = sys.argv[sys.argv.index('--') + 2]
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable('io_scene_gltf2', default_set=False)
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = 1.0
bpy.ops.import_scene.gltf(filepath=glb)
mins = [1e18, 1e18, 1e18]
maxs = [-1e18, -1e18, -1e18]
meshes = 0
tris = 0
for obj in bpy.context.scene.objects:
    if obj.type != 'MESH':
        continue
    meshes += 1
    obj.data.calc_loop_triangles()
    tris += len(obj.data.loop_triangles)
    for corner in obj.bound_box:
        wc = obj.matrix_world @ mathutils.Vector(corner)
        for i in range(3):
            mins[i] = min(mins[i], wc[i])
            maxs[i] = max(maxs[i], wc[i])
imgs = [{'name': i.name, 'size': [i.size[0], i.size[1]], 'packed': i.packed_file is not None}
        for i in bpy.data.images if i.name != 'Render Result']
mats = [{'name': m.name, 'use_nodes': m.use_nodes} for m in bpy.data.materials]
payload = {
    'meshes': meshes,
    'triangles': tris,
    'bbox_min_m': [round(v, 4) for v in mins] if meshes else None,
    'bbox_max_m': [round(v, 4) for v in maxs] if meshes else None,
    'dimensions_m': [round(maxs[i] - mins[i], 4) for i in range(3)] if meshes else None,
    'images': imgs,
    'materials': mats,
    'unit_system': bpy.context.scene.unit_settings.system,
    'scale_length': bpy.context.scene.unit_settings.scale_length,
}
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump(payload, f, indent=2)
"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        script_path = tmp / "reimport_check.py"
        out_path = tmp / "reimport_result.json"
        script_path.write_text(script, encoding="utf-8")
        proc = subprocess.run(
            [
                str(blender_exe),
                "--factory-startup",
                "-b",
                "--python-exit-code",
                "1",
                "--python",
                str(script_path),
                "--",
                str(glb_path),
                str(out_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if proc.returncode != 0 or not out_path.is_file():
            raise RuntimeError(f"Blender re-import failed ({proc.returncode}): {proc.stderr[-1000:]}\n{proc.stdout[-1000:]}")
        return json.loads(out_path.read_text(encoding="utf-8"))


def validate_glb(
    glb_path: Path,
    *,
    expected_dims_m: tuple[float, float, float] | None = None,
    expected_z_min_m: float | None = None,
    dim_tolerance_m: float = 0.05,
    max_triangles: int = 35000,
    run_blender_reimport: bool = True,
) -> dict[str, Any]:
    binary_report = parse_glb(glb_path)
    errors: list[str] = []
    if binary_report["missing_uris"]:
        errors.append(f"non-self-contained external URIs: {binary_report['missing_uris']}")
    if not binary_report["has_pbr_metallic_roughness"]:
        errors.append("missing PBR metallicRoughness material")
    if not binary_report["has_embedded_base_color_texture"]:
        errors.append("missing embedded PBR baseColorTexture image")
    if binary_report["brand_hits"]:
        errors.append(f"forbidden corporate/brand tokens detected: {binary_report['brand_hits']}")
    if binary_report["triangles"] <= 0 or binary_report["triangles"] > max_triangles:
        errors.append(f"triangle count {binary_report['triangles']} out of bounds (1..{max_triangles})")

    reimport_report: dict[str, Any] | None = None
    if run_blender_reimport:
        reimport_report = blender_reimport_check(glb_path)
        dims = reimport_report.get("dimensions_m") or [0.0, 0.0, 0.0]
        bmin = reimport_report.get("bbox_min_m") or [0.0, 0.0, 0.0]
        if expected_dims_m is not None:
            for axis, exp, got in zip(("X", "Y", "Z"), expected_dims_m, dims):
                if abs(float(got) - float(exp)) > dim_tolerance_m:
                    errors.append(f"dimension {axis} mismatch: expected {exp}m ±{dim_tolerance_m}, got {got}m")
        if expected_z_min_m is not None and abs(float(bmin[2]) - float(expected_z_min_m)) > dim_tolerance_m:
            errors.append(f"waterline Z_min mismatch: expected {expected_z_min_m}m ±{dim_tolerance_m}, got {bmin[2]}m")
        imgs = reimport_report.get("images") or []
        if not imgs or any(i["size"][0] <= 0 or i["size"][1] <= 0 for i in imgs):
            errors.append("Blender re-import lost packed PBR texture dimensions")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "binary": binary_report,
        "reimport": reimport_report,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glb", type=Path)
    parser.add_argument("--expected-dims", nargs=3, type=float, metavar=("X", "Y", "Z"))
    parser.add_argument("--expected-z-min", type=float)
    parser.add_argument("--max-tris", type=int, default=35000)
    parser.add_argument("--no-blender", action="store_true")
    args = parser.parse_args()
    res = validate_glb(
        args.glb,
        expected_dims_m=tuple(args.expected_dims) if args.expected_dims else None,
        expected_z_min_m=args.expected_z_min,
        max_triangles=args.max_tris,
        run_blender_reimport=not args.no_blender,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
