"""Blender 5.3 headless generator for generic VEBAY Malacca 400m container ship (.blend, hero GLB, low-LOD GLB, turntable)."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path


def _create_pbr_atlas(atlas_path: Path):
    import bpy
    import numpy as np

    W, H = 512, 512
    arr = np.zeros((H, W, 4), dtype=np.float32)

    def srgb_to_lin(c: tuple[float, float, float]) -> tuple[float, float, float]:
        out = []
        for v in c:
            out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        return (out[0], out[1], out[2])

    # Cell colors in sRGB 0..1 (4x4 grid, 128x128 each)
    swatches = {
        (0, 0): (0.54, 0.16, 0.13),   # submerged oxide red
        (1, 0): (0.14, 0.21, 0.29),   # steel slate topsides (contrasts against azure water)
        (2, 0): (0.94, 0.95, 0.97),   # crisp boot-top waterline band
        (3, 0): (0.19, 0.28, 0.36),   # deck steel plates
        (0, 1): (0.16, 0.52, 0.62),   # teal container
        (1, 1): (0.88, 0.63, 0.20),   # ochre container
        (2, 1): (0.81, 0.35, 0.24),   # terracotta container
        (3, 1): (0.22, 0.56, 0.45),   # sage container
        (0, 2): (0.31, 0.45, 0.56),   # steel blue container
        (1, 2): (0.91, 0.89, 0.82),   # cream container
        (2, 2): (0.95, 0.96, 0.98),   # superstructure white
        (3, 2): (0.09, 0.24, 0.36),   # bridge tinted glass
        (0, 3): (0.12, 0.14, 0.18),   # funnel charcoal
        (1, 3): (0.95, 0.24, 0.20),   # port nav light
        (2, 3): (0.15, 0.80, 0.39),   # starboard nav light
        (3, 3): (0.84, 0.89, 0.94),   # radar silver
    }

    for (cx, cy), rgb in swatches.items():
        x0, x1 = cx * 128, (cx + 1) * 128
        y0, y1 = cy * 128, (cy + 1) * 128
        lin = srgb_to_lin(rgb)
        arr[y0:y1, x0:x1, 0] = lin[0]
        arr[y0:y1, x0:x1, 1] = lin[1]
        arr[y0:y1, x0:x1, 2] = lin[2]
        arr[y0:y1, x0:x1, 3] = 1.0

        # Add clean architectural seam / container corrugation ribs (no text or logos)
        if cy in (1, 2) and not (cx >= 2 and cy == 2):
            # Container corrugation vertical grooves + frame border
            for rx in range(x0 + 8, x1 - 4, 8):
                arr[y0 + 10 : y1 - 10, rx : rx + 2, :3] *= 0.76
            arr[y0 : y0 + 6, x0:x1, :3] *= 0.65
            arr[y1 - 6 : y1, x0:x1, :3] *= 0.65
            arr[y0:y1, x0 : x0 + 5, :3] *= 0.65
            arr[y0:y1, x1 - 5 : x1, :3] *= 0.65
        elif (cx, cy) == (1, 0):
            # Hull plate horizontal seams
            for ry in range(y0 + 16, y1, 24):
                arr[ry : ry + 2, x0:x1, :3] *= 0.82
        elif (cx, cy) == (3, 2):
            # Bridge glass vertical mullions
            for rx in range(x0 + 12, x1, 20):
                arr[y0:y1, rx : rx + 3, :3] *= 0.55

    img = bpy.data.images.new("vebay_ship_pbr_atlas", width=W, height=H, alpha=True)
    img.pixels.foreach_set(arr.ravel())
    abs_png = atlas_path.resolve()
    abs_png.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(abs_png)
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def _make_material(img):
    import bpy

    mat = bpy.data.materials.new(name="vebay_generic_vessel_pbr")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.18
    bsdf.inputs["Roughness"].default_value = 0.46
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _cell_uv(cx: int, cy: int) -> tuple[float, float]:
    # Sample interior center of 128x128 cell (avoids bleed at cell edges)
    return ((cx + 0.5) / 4.0, (cy + 0.5) / 4.0)


def _add_box(bm, uv_layer, x0, x1, y0, y1, z0, z1, cell: tuple[int, int], smooth: bool = False):
    vs = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]
    cx, cy = cell
    u0, u1 = (cx + 0.12) / 4.0, (cx + 0.88) / 4.0
    v0, v1 = (cy + 0.12) / 4.0, (cy + 0.88) / 4.0
    uv_rect = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for fd in faces:
        f = bm.faces.new([vs[i] for i in fd])
        f.smooth = smooth
        for idx, loop in enumerate(f.loops):
            loop[uv_layer].uv = uv_rect[idx % 4]


def _hull_half_beam(y: float) -> float:
    # Exact 400m ship: y in [-200, +200], max half-beam = 29.5m (59.0m beam)
    if y >= 75.0:
        t = max(0.0, min(1.0, (y - 75.0) / 125.0))
        return max(0.85, 29.5 * (1.0 - t ** 1.78))
    if y <= -115.0:
        t = max(0.0, min(1.0, (-115.0 - y) / 85.0))
        return max(15.5, 29.5 * (1.0 - 0.47 * (t ** 1.55)))
    return 29.5


def _hull_sheer_z(y: float) -> float:
    base = 16.0
    if y > 140.0:
        t = (y - 140.0) / 60.0
        return base + 2.8 * (t ** 1.4)
    return base


def _build_ship_object(name: str, mat, *, high_detail: bool):
    import bpy
    import bmesh

    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1) Sculpted hull loft (Z = -6.0 keel, 0.0 exact waterline, +1.4 boot-top, +16.0..18.8 deck sheer)
    if high_detail:
        stations_y = [
            -200.0, -185.0, -165.0, -140.0, -115.0, -60.0, 0.0,
            75.0, 110.0, 140.0, 165.0, 185.0, 195.0, 200.0,
        ]
    else:
        stations_y = [-200.0, -145.0, -115.0, 0.0, 75.0, 140.0, 180.0, 200.0]

    rings = []
    for y in stations_y:
        hb = _hull_half_beam(y)
        deck_z = _hull_sheer_z(y)
        # Waterline flare vs keel tuck: keel slightly narrower at bow/stern
        keel_hb = max(0.4, hb * (0.62 if y > 130 or y < -140 else 0.86))
        wl_hb = max(0.65, hb * (0.94 if y > 140 else 0.99))
        if y >= 199.5:
            # Fine raked stem + subtle bulbous bow
            keel_hb = 0.55
            wl_hb = 0.75
            hb = 0.85
        pts = [
            (-keel_hb, y, -6.0),
            (-wl_hb, y, 0.0),
            (-hb * 0.995, y, 2.2),
            (-hb, y, deck_z),
            (hb, y, deck_z),
            (hb * 0.995, y, 2.2),
            (wl_hb, y, 0.0),
            (keel_hb, y, -6.0),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    # Cell mapping per ring quad segment
    seg_cells = [
        (0, 0),   # bottom-port red anti-fouling (-6 -> 0)
        (2, 0),   # boot-top waterline port (0 -> 1.4)
        (1, 0),   # slate topsides port (1.4 -> deck)
        (3, 0),   # weather deck top
        (1, 0),   # slate topsides starboard
        (2, 0),   # boot-top waterline starboard
        (0, 0),   # bottom-starboard red anti-fouling
    ]
    n_pts = 8
    for s_idx in range(len(rings) - 1):
        r0 = rings[s_idx]
        r1 = rings[s_idx + 1]
        for p_idx in range(n_pts - 1):
            cell = seg_cells[p_idx]
            u, v = _cell_uv(*cell)
            f = bm.faces.new([r0[p_idx], r0[p_idx + 1], r1[p_idx + 1], r1[p_idx]])
            f.smooth = p_idx != 3
            for lp in f.loops:
                lp[uv_layer].uv = (u, v)
        # Keel bottom strip (closed between idx 7 and 0)
        f_keel = bm.faces.new([r0[7], r0[0], r1[0], r1[7]])
        f_keel.smooth = False
        u_k, v_k = _cell_uv(0, 0)
        for lp in f_keel.loops:
            lp[uv_layer].uv = (u_k, v_k)

    # Stern transom cap & bow stem cap
    stern_f = bm.faces.new(list(reversed(rings[0])))
    stern_f.smooth = False
    u_s, v_s = _cell_uv(1, 0)
    for lp in stern_f.loops:
        lp[uv_layer].uv = (u_s, v_s)
    bow_f = bm.faces.new(rings[-1])
    bow_f.smooth = False
    u_b, v_b = _cell_uv(1, 0)
    for lp in bow_f.loops:
        lp[uv_layer].uv = (u_b, v_b)

    # Foredeck breakwater coaming near bow (clean structural detail)
    _add_box(bm, uv_layer, -11.5, 11.5, 168.0, 173.5, 17.5, 21.8, (2, 2))

    # 2) Twin-Island Superstructure (100% generic documentary geometry, zero logos)
    # Forward navigation tower + wrap-around bridge wings at Y = +74..+90m
    _add_box(bm, uv_layer, -21.0, 21.0, 74.0, 90.0, 16.0, 39.5, (2, 2))
    # Bridge navigation wings flush to 59.0m max beam for iconic silhouette
    _add_box(bm, uv_layer, -29.5, 29.5, 77.5, 86.5, 39.5, 44.2, (2, 2))
    # Panoramic bridge tinted glass ribbon (recessed cleanly)
    _add_box(bm, uv_layer, -28.8, 28.8, 77.0, 87.2, 40.3, 43.2, (3, 2))
    # Roof bridge mast + nav lights
    _add_box(bm, uv_layer, -2.0, 2.0, 79.5, 83.5, 44.2, 48.0, (2, 2))
    _add_box(bm, uv_layer, -29.5, -27.2, 80.5, 83.5, 44.2, 45.6, (1, 3))  # port red sidelight
    _add_box(bm, uv_layer, 27.2, 29.5, 80.5, 83.5, 44.2, 45.6, (2, 3))   # stbd green sidelight
    if high_detail:
        # Rotating radar scanner bar built inside ship mesh or separate child empty
        _add_box(bm, uv_layer, -7.2, 7.2, 80.8, 82.2, 48.0, 50.2, (3, 3))
        _add_box(bm, uv_layer, -0.7, 0.7, 81.0, 82.0, 48.0, 54.0, (3, 3))
    else:
        _add_box(bm, uv_layer, -0.9, 0.9, 80.5, 82.5, 44.2, 52.0, (3, 3))

    # Aft engine room casing + twin raked exhaust funnels at Y = -140..-122m
    _add_box(bm, uv_layer, -18.0, 18.0, -140.0, -122.0, 16.0, 33.5, (2, 2))
    _add_box(bm, uv_layer, -11.5, -4.5, -137.0, -125.0, 33.5, 42.5, (1, 1))
    _add_box(bm, uv_layer, -11.8, -4.2, -137.3, -124.7, 42.5, 45.0, (0, 3))
    _add_box(bm, uv_layer, 4.5, 11.5, -137.0, -125.0, 33.5, 42.5, (1, 1))
    _add_box(bm, uv_layer, 4.2, 11.8, -137.3, -124.7, 42.5, 45.0, (0, 3))

    # 3) Generic Multi-Bay Container Cargo Stacks
    palette_cells = [(0, 1), (1, 1), (2, 1), (3, 1), (0, 2), (1, 2)]
    if high_detail:
        # Fore bays (+96..+156m), Mid bays (-116..+68m), Aft bays (-190..-146m)
        bay_specs = [
            # (y0, y1, max_half_x, tiers_cols)
            (138.0, 154.0, 16.0, [29.0, 32.0, 32.0, 29.0]),
            (118.0, 134.0, 20.5, [32.0, 38.0, 41.0, 38.0, 32.0]),
            (97.0, 114.0, 24.5, [36.0, 42.5, 45.5, 42.5, 36.0]),
            # Midships deep bays
            (52.0, 69.0, 26.5, [42.0, 47.0, 47.5, 47.0, 44.0, 39.0]),
            (32.0, 49.0, 26.5, [39.0, 45.0, 48.0, 45.0, 42.0, 36.0]),
            (12.0, 29.0, 26.5, [42.0, 47.5, 45.0, 47.5, 42.0, 39.0]),
            (-8.0, 9.0, 26.5, [36.0, 44.0, 48.0, 48.0, 41.0, 36.0]),
            (-28.0, -11.0, 26.5, [42.0, 45.0, 45.0, 42.0, 45.0, 39.0]),
            (-48.0, -31.0, 26.5, [39.0, 48.0, 44.0, 47.0, 41.0, 36.0]),
            (-68.0, -51.0, 26.5, [42.0, 45.0, 47.5, 45.0, 44.0, 39.0]),
            (-88.0, -71.0, 26.5, [36.0, 42.0, 45.0, 45.0, 39.0, 36.0]),
            (-114.0, -92.0, 26.5, [39.0, 44.0, 42.0, 44.0, 41.0, 36.0]),
            # Aft overhang bays
            (-164.0, -145.0, 20.5, [32.0, 39.0, 42.0, 39.0, 32.0]),
            (-188.0, -168.0, 17.5, [29.0, 35.0, 35.0, 29.0]),
        ]
        for b_idx, (y0, y1, max_hx, col_tops) in enumerate(bay_specs):
            # Coaming base pedestal
            _add_box(bm, uv_layer, -max_hx, max_hx, y0, y1, 16.0, 18.2, (3, 0))
            n_cols = len(col_tops)
            col_w = (2.0 * max_hx - 1.2 * (n_cols - 1)) / n_cols
            for c_idx, top_z in enumerate(col_tops):
                cx0 = -max_hx + c_idx * (col_w + 1.2)
                cx1 = cx0 + col_w
                # Split vertically into 2 visual color blocks per column for container variety
                mid_z = 18.2 + (top_z - 18.2) * (0.48 if (b_idx + c_idx) % 2 == 0 else 0.56)
                cell_lo = palette_cells[(b_idx * 5 + c_idx * 3) % len(palette_cells)]
                cell_hi = palette_cells[(b_idx * 7 + c_idx * 2 + 1) % len(palette_cells)]
                _add_box(bm, uv_layer, cx0, cx1, y0 + 0.3, y1 - 0.3, 18.2, mid_z - 0.15, cell_lo)
                _add_box(bm, uv_layer, cx0, cx1, y0 + 0.3, y1 - 0.3, mid_z, top_z, cell_hi)
    else:
        # Low-LOD consolidated bay blocks (~400-800 tris total)
        low_bays = [
            (96.0, 148.0, 15.5, 39.5, (2, 1)),
            (18.0, 68.0, 25.5, 47.0, (0, 1)),
            (-52.0, 14.0, 25.5, 46.5, (1, 1)),
            (-115.0, -56.0, 25.5, 44.5, (0, 2)),
            (-186.0, -144.0, 17.0, 38.0, (3, 1)),
        ]
        for y0, y1, hx, top_z, cell in low_bays:
            _add_box(bm, uv_layer, -hx, hx, y0, y1, 16.0, top_z, cell)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    return obj


def _render_turntable(hero_obj, out_png: Path) -> None:
    import bpy
    import mathutils

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("TurntableWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.055, 0.15, 0.25, 1.0)
        bg.inputs[1].default_value = 1.1

    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 3.2
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))

    cam_data = bpy.data.cameras.new("TurntableCam")
    cam_data.lens = 45.0
    cam_data.clip_start = 1.0
    cam_data.clip_end = 5000.0
    cam_obj = bpy.data.objects.new("TurntableCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    views = [
        ("bow_starboard_qtr", (295.0, 385.0, 175.0), (0.0, 10.0, 16.0)),
        ("broadside_profile", (540.0, 0.0, 62.0), (0.0, 0.0, 16.0)),
        ("stern_port_qtr", (-290.0, -385.0, 165.0), (0.0, -10.0, 16.0)),
        ("top_down_verify", (0.0, 0.0, 610.0), (0.0, 0.0, 0.0)),
    ]
    tmp_dir = out_png.parent / "_turntable_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rendered_paths = []
    for name, loc, target in views:
        cam_obj.location = mathutils.Vector(loc)
        direction = mathutils.Vector(target) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        vp = tmp_dir / f"{name}.png"
        scene.render.filepath = str(vp)
        bpy.ops.render.render(write_still=True)
        rendered_paths.append(vp)

    # Combine 4 views cleanly into 2x2 sheet using Blender compositor or image pixels (numpy)
    import numpy as np

    tiles = []
    for vp in rendered_paths:
        im = bpy.data.images.load(str(vp))
        w, h = im.size[0], im.size[1]
        px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        bpy.data.images.remove(im)
        tiles.append(px)
    top = np.concatenate([tiles[0], tiles[1]], axis=1)
    bot = np.concatenate([tiles[2], tiles[3]], axis=1)
    grid = np.concatenate([bot, top], axis=0)  # Blender image buffer y=0 is bottom

    sheet = bpy.data.images.new("turntable_sheet", width=grid.shape[1], height=grid.shape[0], alpha=True)
    sheet.pixels.foreach_set(grid.ravel())
    sheet.filepath_raw = str(out_png.resolve())
    sheet.file_format = "PNG"
    sheet.save()

    for vp in rendered_paths:
        vp.unlink(missing_ok=True)
    if tmp_dir.exists():
        tmp_dir.rmdir()


def build_all(
    *,
    hero_glb: Path,
    low_glb: Path,
    blend_out: Path,
    atlas_out: Path,
    turntable_out: Path,
) -> None:
    import addon_utils
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("io_scene_gltf2", default_set=False)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    img = _create_pbr_atlas(atlas_out)
    mat = _make_material(img)

    hero_obj = _build_ship_object("vebay_container_ship_generic_400m", mat, high_detail=True)
    low_obj = _build_ship_object("vebay_container_ship_generic_lod_low", mat, high_detail=False)

    # Save master .blend with both meshes cleanly separated
    blend_out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out.resolve()))

    def export_one(obj, dst: Path):
        bpy.ops.object.select_all(action="DESELECT")
        obj.hide_render = False
        obj.hide_viewport = False
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        dst.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(dst.resolve()),
            export_format="GLB",
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_copyright="VEBAY Original Procedural 3D Asset (CC0-1.0)",
            use_selection=True,
        )

    low_obj.hide_viewport = True
    low_obj.hide_render = True
    export_one(hero_obj, hero_glb)

    hero_obj.hide_viewport = True
    hero_obj.hide_render = True
    low_obj.hide_viewport = False
    low_obj.hide_render = False
    export_one(low_obj, low_glb)

    hero_obj.hide_viewport = False
    hero_obj.hide_render = False
    low_obj.hide_viewport = True
    low_obj.hide_render = True
    _render_turntable(hero_obj, turntable_out.resolve())


def _build_probe_scene(output_glb: Path, png_path: Path) -> None:
    """Create asymmetric 4x10x3m metric calibration vessel and export self-contained GLB."""
    import addon_utils
    import bpy
    import bmesh

    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("io_scene_gltf2", default_set=False)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    img = bpy.data.images.new("probe_atlas", width=64, height=64, alpha=True)
    pixels = [0.0] * (64 * 64 * 4)
    for y in range(64):
        for x in range(64):
            idx = (y * 64 + x) * 4
            if y >= 32 and x < 32:
                r, g, b, a = 0.88, 0.14, 0.14, 1.0
            elif y >= 32 and x >= 32:
                r, g, b, a = 0.09, 0.64, 0.29, 1.0
            elif y < 32 and x >= 32:
                r, g, b, a = 0.11, 0.31, 0.85, 1.0
            else:
                r, g, b, a = 0.13, 0.22, 0.31, 1.0
            pixels[idx : idx + 4] = [r, g, b, a]
    img.pixels = pixels
    png_path.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(png_path)
    img.file_format = "PNG"
    img.save()
    img.pack()

    mat = bpy.data.materials.new(name="probe_pbr_mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.55
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    tex_node.interpolation = "Closest"
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    mesh = bpy.data.meshes.new("probe_vessel_mesh")
    obj = bpy.data.objects.new("probe_vessel", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, uv_center: tuple[float, float]) -> None:
        verts = [
            bm.verts.new((x0, y0, z0)),
            bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)),
            bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)),
            bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)),
            bm.verts.new((x0, y1, z1)),
        ]
        face_defs = [
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]
        u, v = uv_center
        for fd in face_defs:
            face = bm.faces.new([verts[i] for i in fd])
            for loop in face.loops:
                loop[uv_layer].uv = (u, v)

    add_box(-1.5, 1.5, -5.0, 3.8, 0.0, 1.4, (0.25, 0.25))
    add_box(-1.0, 1.0, 3.8, 5.0, 0.0, 1.8, (0.25, 0.75))
    add_box(-0.6, 0.6, -2.8, -1.2, 1.4, 3.0, (0.75, 0.75))
    add_box(1.5, 2.0, -1.5, 1.5, 0.2, 1.2, (0.75, 0.25))
    add_box(-2.0, -1.5, -1.5, 1.5, 0.0, 0.6, (0.25, 0.25))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    output_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output_glb),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        use_selection=True,
    )


def main() -> None:
    argv = sys.argv
    raw = argv[argv.index("--") + 1 :] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--output")
    parser.add_argument("--atlas-png")
    parser.add_argument("--hero-glb")
    parser.add_argument("--low-glb")
    parser.add_argument("--blend-out")
    parser.add_argument("--atlas-out")
    parser.add_argument("--turntable-out")
    args = parser.parse_args(raw)
    if args.probe:
        if not args.output or not args.atlas_png:
            parser.error("--probe requires --output and --atlas-png")
        _build_probe_scene(Path(args.output), Path(args.atlas_png))
        print(f"PROBE_EXPORTED={args.output}")
        return
    missing = [f for f in ("hero_glb", "low_glb", "blend_out", "atlas_out", "turntable_out") if not getattr(args, f)]
    if missing:
        parser.error(f"missing required build arguments: {missing}")
    build_all(
        hero_glb=Path(args.hero_glb),
        low_glb=Path(args.low_glb),
        blend_out=Path(args.blend_out),
        atlas_out=Path(args.atlas_out),
        turntable_out=Path(args.turntable_out),
    )


if __name__ == "__main__":
    main()
