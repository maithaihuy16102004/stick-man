"""Blender 5.3 headless generator for generic VEBAY 3D fleet (twinjet, satellite, train, rocket, submersible)."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path


def _srgb_to_lin(c: tuple[float, float, float]) -> tuple[float, float, float]:
    out = []
    for v in c:
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2])


def _create_pbr_atlas(
    name: str,
    swatches: dict[tuple[int, int], tuple[float, float, float]],
    atlas_path: Path,
    *,
    solar_cells: set[tuple[int, int]] | None = None,
    panel_seams: set[tuple[int, int]] | None = None,
    window_cells: set[tuple[int, int]] | None = None,
):
    import bpy
    import numpy as np

    w_px, h_px = 512, 512
    arr = np.zeros((h_px, w_px, 4), dtype=np.float32)
    solar_cells = solar_cells or set()
    panel_seams = panel_seams or set()
    window_cells = window_cells or set()

    for (cx, cy), rgb in swatches.items():
        x0, x1 = cx * 128, (cx + 1) * 128
        y0, y1 = cy * 128, (cy + 1) * 128
        lin = _srgb_to_lin(rgb)
        arr[y0:y1, x0:x1, 0] = lin[0]
        arr[y0:y1, x0:x1, 1] = lin[1]
        arr[y0:y1, x0:x1, 2] = lin[2]
        arr[y0:y1, x0:x1, 3] = 1.0

        if (cx, cy) in solar_cells:
            grid_lin = _srgb_to_lin((0.76, 0.85, 0.96))
            for rx in range(x0 + 16, x1, 24):
                arr[y0:y1, rx : rx + 2, :3] = grid_lin
            for ry in range(y0 + 16, y1, 24):
                arr[ry : ry + 2, x0:x1, :3] = grid_lin
        elif (cx, cy) in panel_seams:
            for ry in range(y0 + 20, y1, 32):
                arr[ry : ry + 2, x0:x1, :3] *= 0.84
        elif (cx, cy) in window_cells:
            for rx in range(x0 + 10, x1, 18):
                arr[y0 + 12 : y1 - 12, rx : rx + 4, :3] *= 0.62

    img = bpy.data.images.new(name, width=w_px, height=h_px, alpha=True)
    img.pixels.foreach_set(arr.ravel())
    abs_png = atlas_path.resolve()
    abs_png.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(abs_png)
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def _make_material(name: str, img, *, metallic: float = 0.22, roughness: float = 0.42):
    import bpy

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _uv_rect(cell: tuple[int, int]) -> list[tuple[float, float]]:
    cx, cy = cell
    u0, u1 = (cx + 0.14) / 4.0, (cx + 0.86) / 4.0
    v0, v1 = (cy + 0.14) / 4.0, (cy + 0.86) / 4.0
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _add_box(bm, uv_layer, x0, x1, y0, y1, z0, z1, cell: tuple[int, int], smooth: bool = False) -> None:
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
    uvs = _uv_rect(cell)
    for fd in faces:
        f = bm.faces.new([vs[i] for i in fd])
        f.smooth = smooth
        for idx, loop in enumerate(f.loops):
            loop[uv_layer].uv = uvs[idx % 4]


def _add_prism_quad_loft(
    bm,
    uv_layer,
    sections: list[list[tuple[float, float, float]]],
    seg_cells: list[tuple[int, int]],
    *,
    cap_start_cell: tuple[int, int] | None = None,
    cap_end_cell: tuple[int, int] | None = None,
    smooth: bool = True,
) -> None:
    rings = [[bm.verts.new(pt) for pt in sec] for sec in sections]
    n_pts = len(sections[0])
    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
        for s_idx in range(n_pts):
            s_next = (s_idx + 1) % n_pts
            f = bm.faces.new([r0[s_idx], r0[s_next], r1[s_next], r1[s_idx]])
            f.smooth = smooth
            uvs = _uv_rect(seg_cells[s_idx % len(seg_cells)])
            for l_idx, loop in enumerate(f.loops):
                loop[uv_layer].uv = uvs[l_idx % 4]
    if cap_start_cell is not None:
        f_start = bm.faces.new(list(reversed(rings[0])))
        uvs = _uv_rect(cap_start_cell)
        for l_idx, loop in enumerate(f_start.loops):
            loop[uv_layer].uv = uvs[l_idx % 4]
    if cap_end_cell is not None:
        f_end = bm.faces.new(rings[-1])
        uvs = _uv_rect(cap_end_cell)
        for l_idx, loop in enumerate(f_end.loops):
            loop[uv_layer].uv = uvs[l_idx % 4]


def _add_cylinder_along_y(
    bm,
    uv_layer,
    cx: float,
    cz: float,
    y_stations: list[tuple[float, float]],
    n_sides: int,
    cell: tuple[int, int],
    *,
    cap_front: tuple[int, int] | None = None,
    cap_back: tuple[int, int] | None = None,
    seg_cells: list[tuple[int, int]] | None = None,
) -> None:
    sections: list[list[tuple[float, float, float]]] = []
    for y_pos, radius in y_stations:
        ring = []
        for k in range(n_sides):
            ang = (2.0 * math.pi * k) / n_sides
            ring.append((cx + radius * math.cos(ang), y_pos, cz + radius * math.sin(ang)))
        sections.append(ring)
    _add_prism_quad_loft(
        bm,
        uv_layer,
        sections,
        seg_cells if seg_cells is not None else [cell] * n_sides,
        cap_start_cell=cap_back,
        cap_end_cell=cap_front,
        smooth=True,
    )


def _new_mesh_obj(name: str, mat):
    import bpy
    import bmesh

    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    return obj, mesh, bm, uv_layer


def _finalize_mesh(mesh, bm) -> None:
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()


# ---------------------------------------------------------------------------
# 1) Generic Passenger Widebody Twinjet (62.0 x 66.0 x 18.0 m, Z in [-3.6, 14.4])
# ---------------------------------------------------------------------------

TWINJET_SWATCHES = {
    (0, 0): (0.95, 0.96, 0.98),
    (1, 0): (0.11, 0.56, 0.64),
    (2, 0): (0.91, 0.36, 0.24),
    (3, 0): (0.09, 0.17, 0.25),
    (0, 1): (0.84, 0.87, 0.91),
    (1, 1): (0.18, 0.28, 0.39),
    (2, 1): (0.62, 0.67, 0.72),
    (3, 1): (0.11, 0.13, 0.16),
    (0, 2): (0.98, 0.78, 0.22),
}


def _build_twinjet_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    fuse_specs = [
        (-33.0, 0.28, 0.28, 0.6),
        (-28.0, 1.10, 1.15, 0.45),
        (-21.0, 2.35, 2.45, 0.15),
        (-13.0, 2.95, 3.05, 0.0),
        (0.0, 3.00, 3.10, 0.0),
        (16.0, 3.00, 3.10, 0.0),
        (23.5, 2.65, 2.85, -0.15),
        (28.5, 1.65, 1.85, -0.45),
        (33.0, 0.25, 0.25, -0.75),
    ]
    if not high_detail:
        fuse_specs = [fuse_specs[0], fuse_specs[2], fuse_specs[4], fuse_specs[6], fuse_specs[8]]

    n_ring = 8
    rings = []
    for y_pos, rx, rz, z_off in fuse_specs:
        pts = []
        for k in range(n_ring):
            ang = (2.0 * math.pi * k) / n_ring
            pts.append((rx * math.cos(ang), y_pos, z_off + rz * math.sin(ang)))
        rings.append([bm.verts.new(p) for p in pts])

    for r_i in range(len(rings) - 1):
        y_mid = 0.5 * (fuse_specs[r_i][0] + fuse_specs[r_i + 1][0])
        is_cockpit = 23.0 <= y_mid <= 29.0
        is_cabin = -21.0 <= y_mid <= 22.0
        for s_i in range(n_ring):
            s_nx = (s_i + 1) % n_ring
            f = bm.faces.new([rings[r_i][s_i], rings[r_i][s_nx], rings[r_i + 1][s_nx], rings[r_i + 1][s_i]])
            f.smooth = True
            if is_cockpit and s_i in (1, 2):
                cell = (3, 0)
            elif is_cabin and s_i in (0, 3):
                cell = (3, 0)
            elif is_cabin and s_i in (4, 7):
                cell = (2, 0)
            else:
                cell = (0, 0)
            uvs = _uv_rect(cell)
            for l_i, loop in enumerate(f.loops):
                loop[uv_layer].uv = uvs[l_i % 4]

    for cap_verts in (list(reversed(rings[0])), rings[-1]):
        f_cap = bm.faces.new(cap_verts)
        uvs = _uv_rect((0, 0))
        for l_i, loop in enumerate(f_cap.loops):
            loop[uv_layer].uv = uvs[l_i % 4]

    def add_wing_side(sign_x: float) -> None:
        stations = [
            (2.2, 9.8, -5.2, -1.0, 0.72),
            (11.0, 4.2, -7.8, -0.2, 0.52),
            (22.0, -5.8, -13.2, 0.9, 0.34),
            (30.4, -14.8, -18.8, 1.9, 0.22),
            (31.0, -16.4, -19.2, 4.3, 0.14),
        ]
        if not high_detail:
            stations = [stations[0], stations[2], stations[4]]
        secs = []
        for ax, yle, yte, zm, ht in stations:
            x = sign_x * ax
            sec = [
                (x, yle, zm - ht),
                (x, yte, zm - ht * 0.5),
                (x, yte, zm + ht * 0.5),
                (x, yle, zm + ht),
            ]
            if sign_x < 0:
                sec = [sec[1], sec[0], sec[3], sec[2]]
            secs.append(sec)
        _add_prism_quad_loft(bm, uv_layer, secs, [(0, 1)] * 4, cap_start_cell=(0, 1), cap_end_cell=(1, 0), smooth=False)
        tip_x0, tip_x1 = (30.2, 31.0) if sign_x > 0 else (-31.0, -30.2)
        _add_box(bm, uv_layer, tip_x0, tip_x1, -18.8, -15.4, 2.2, 4.3, (1, 0))

    add_wing_side(+1.0)
    add_wing_side(-1.0)

    for sign_x in (-1.0, +1.0):
        nx = sign_x * 9.8
        _add_box(bm, uv_layer, nx - 0.32, nx + 0.32, 0.5, 5.2, -2.0, -0.1, (0, 1))
        y_st = [(1.2, 1.25), (3.6, 1.68), (6.8, 1.70), (8.6, 1.48)]
        if not high_detail:
            y_st = [(1.4, 1.30), (5.0, 1.70), (8.4, 1.45)]
        _add_cylinder_along_y(
            bm, uv_layer, nx, -1.90, y_st, 8 if high_detail else 6, (1, 1),
            cap_front=(3, 1), cap_back=(3, 1),
        )
        _add_cylinder_along_y(
            bm, uv_layer, nx, -1.90, [(8.2, 1.52), (8.9, 1.42)], 8 if high_detail else 6, (2, 1),
            cap_front=(3, 1), cap_back=None,
        )

    for sign_x in (-1.0, +1.0):
        secs = []
        for ax, yle, yte, zm, ht in [(0.7, -23.5, -30.8, 0.7, 0.28), (11.5, -28.6, -32.2, 1.4, 0.14)]:
            x = sign_x * ax
            sec = [(x, yle, zm - ht), (x, yte, zm - ht * 0.5), (x, yte, zm + ht * 0.5), (x, yle, zm + ht)]
            if sign_x < 0:
                sec = [sec[1], sec[0], sec[3], sec[2]]
            secs.append(sec)
        _add_prism_quad_loft(bm, uv_layer, secs, [(0, 1)] * 4, cap_start_cell=(0, 1), cap_end_cell=(1, 0), smooth=False)

    tail_secs = [
        [(-0.34, -20.0, 2.5), (0.34, -20.0, 2.5), (0.34, -31.8, 2.5), (-0.34, -31.8, 2.5)],
        [(-0.22, -25.2, 10.5), (0.22, -25.2, 10.5), (0.22, -32.4, 10.5), (-0.22, -32.4, 10.5)],
        [(-0.14, -28.2, 14.4), (0.14, -28.2, 14.4), (0.14, -32.8, 14.4), (-0.14, -32.8, 14.4)],
    ]
    _add_prism_quad_loft(bm, uv_layer, tail_secs, [(1, 0)] * 4, cap_start_cell=(1, 0), cap_end_cell=(2, 0), smooth=False)

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# 2) Generic Orbital Satellite (28.0 x 10.0 x 6.0 m, Z in [-3.0, 3.0])
# ---------------------------------------------------------------------------

SATELLITE_SWATCHES = {
    (0, 0): (0.89, 0.67, 0.21),
    (1, 0): (0.09, 0.24, 0.56),
    (2, 0): (0.95, 0.96, 0.98),
    (3, 0): (0.14, 0.16, 0.20),
    (0, 1): (0.14, 0.72, 0.80),
    (1, 1): (0.76, 0.80, 0.85),
}


def _build_satellite_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.0, [(-2.6, 1.48), (0.0, 1.52), (2.6, 1.48)],
        8 if high_detail else 6, (0, 0), cap_front=(0, 0), cap_back=(0, 0),
    )
    _add_box(bm, uv_layer, -0.95, 0.95, -4.6, -2.5, -0.75, 0.75, (3, 0))
    _add_box(bm, uv_layer, -0.42, 0.42, -5.0, -4.5, -0.42, 0.42, (1, 1))

    _add_box(bm, uv_layer, -0.22, 0.22, 2.2, 4.1, 0.5, 2.2, (3, 0))
    dish_secs = [
        [(-0.5, 3.7, 1.3), (0.5, 3.7, 1.3), (0.5, 4.5, 1.3), (-0.5, 4.5, 1.3)],
        [(-1.25, 3.4, 2.15), (1.25, 3.4, 2.15), (1.25, 5.0, 2.15), (-1.25, 5.0, 2.15)],
        [(-1.45, 3.3, 2.75), (1.45, 3.3, 2.75), (1.45, 5.0, 2.75), (-1.45, 5.0, 2.75)],
    ]
    _add_prism_quad_loft(bm, uv_layer, dish_secs, [(2, 0)] * 4, cap_start_cell=(3, 0), cap_end_cell=(2, 0), smooth=True)
    _add_box(bm, uv_layer, -0.14, 0.14, 4.05, 4.35, 2.4, 3.0, (1, 1))

    _add_box(bm, uv_layer, -0.82, 0.82, -0.4, 1.6, -2.85, -1.1, (3, 0))
    _add_box(bm, uv_layer, -0.68, 0.68, -0.25, 1.45, -3.0, -2.80, (0, 1))

    panel_spans = [(2.2, 5.9), (6.1, 9.9), (10.1, 14.0)] if high_detail else [(2.1, 14.0)]
    for sign_x in (-1.0, +1.0):
        x_in, x_out = (1.3, 2.3) if sign_x > 0 else (-2.3, -1.3)
        _add_box(bm, uv_layer, x_in, x_out, -0.35, 0.35, -0.12, 0.12, (1, 1))
        for a, b in panel_spans:
            px0, px1 = (a, b) if sign_x > 0 else (-b, -a)
            _add_box(bm, uv_layer, px0, px1, -1.85, 1.85, -0.07, 0.07, (1, 0))
            _add_box(bm, uv_layer, px0, px1, -1.92, -1.84, -0.09, 0.09, (1, 1))
            _add_box(bm, uv_layer, px0, px1, 1.84, 1.92, -0.09, 0.09, (1, 1))

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# 3) Generic High-Speed Bullet Trainset (4.0 x 100.0 x 5.2 m, Z in [0.0, 5.2])
# ---------------------------------------------------------------------------

TRAIN_SWATCHES = {
    (0, 0): (0.96, 0.97, 0.98),
    (1, 0): (0.10, 0.42, 0.82),
    (2, 0): (0.94, 0.36, 0.20),
    (3, 0): (0.08, 0.13, 0.20),
    (0, 1): (0.15, 0.17, 0.21),
    (1, 1): (0.72, 0.76, 0.80),
}


def _build_train_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    for y0, y1 in ((-17.0, 17.0), (18.2, 39.5), (-39.5, -18.2)):
        _add_box(bm, uv_layer, -1.78, 1.78, y0 + 0.5, y1 - 0.5, 0.0, 0.75, (0, 1))
        _add_box(bm, uv_layer, -1.98, 1.98, y0, y1, 0.72, 1.48, (0, 0))
        _add_box(bm, uv_layer, -2.00, 2.00, y0, y1, 1.48, 2.02, (1, 0))
        _add_box(bm, uv_layer, -2.00, 2.00, y0, y1, 2.02, 2.86, (3, 0))
        _add_box(bm, uv_layer, -1.96, 1.96, y0, y1, 2.86, 3.65, (0, 0))
        _add_box(bm, uv_layer, -1.55, 1.55, y0 + 0.3, y1 - 0.3, 3.65, 4.18, (0, 0))

    for y_gap0, y_gap1 in ((16.9, 18.3), (-18.3, -16.9)):
        _add_box(bm, uv_layer, -1.68, 1.68, y_gap0, y_gap1, 0.45, 3.85, (0, 1))
        _add_box(bm, uv_layer, -1.74, 1.74, y_gap0, y_gap1, 1.55, 1.95, (2, 0))

    def add_nose(sign_y: float) -> None:
        stations = [
            (39.4, 1.96, 0.55, 4.18),
            (42.5, 1.76, 0.42, 3.72),
            (45.8, 1.32, 0.30, 2.55),
            (48.4, 0.78, 0.25, 1.45),
            (50.0, 0.30, 0.24, 0.85),
        ]
        if not high_detail:
            stations = [stations[0], stations[2], stations[4]]
        secs = []
        for ay, hx, zb, zt in stations:
            y = sign_y * ay
            sec = [
                (hx, y, zb),
                (hx * 0.96, y, 0.55 * zb + 0.45 * zt),
                (hx * 0.65, y, zt),
                (-hx * 0.65, y, zt),
                (-hx * 0.96, y, 0.55 * zb + 0.45 * zt),
                (-hx, y, zb),
            ]
            if sign_y < 0:
                sec = list(reversed(sec))
            secs.append(sec)
        cells = [(0, 0), (3, 0), (3, 0), (3, 0), (0, 0), (2, 0)]
        _add_prism_quad_loft(bm, uv_layer, secs, cells, cap_start_cell=(0, 0), cap_end_cell=(2, 0), smooth=True)
        y_a, y_b = (39.5, 48.2) if sign_y > 0 else (-48.2, -39.5)
        _add_box(bm, uv_layer, -1.15, 1.15, y_a, y_b, 0.0, 0.45, (0, 1))
        y_ca, y_cb = (47.5, 49.9) if sign_y > 0 else (-49.9, -47.5)
        _add_box(bm, uv_layer, -0.58, 0.58, y_ca, y_cb, 0.35, 0.92, (2, 0))

    add_nose(+1.0)
    add_nose(-1.0)

    for py in (-12.5, 12.5):
        _add_box(bm, uv_layer, -0.95, 0.95, py - 2.4, py + 2.4, 4.18, 4.55, (1, 0))
        _add_box(bm, uv_layer, -0.45, 0.45, py - 1.2, py + 1.2, 4.55, 4.95, (1, 1))
        _add_box(bm, uv_layer, -1.10, 1.10, py - 0.35, py + 0.35, 4.95, 5.20, (1, 1))

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# 4) Generic Orbital Launch Rocket (10.0 x 64.0 x 10.0 m, Z in [-5.0, +5.0])
# ---------------------------------------------------------------------------

ROCKET_SWATCHES = {
    (0, 0): (0.96, 0.97, 0.99),  # pearl white core tank
    (1, 0): (0.92, 0.35, 0.22),  # coral interstage ring & fin tips
    (2, 0): (0.13, 0.16, 0.21),  # slate carbon fairing stripe & truss
    (3, 0): (0.09, 0.10, 0.13),  # dark nozzle bells & thrust skirt
    (0, 1): (0.86, 0.89, 0.93),  # alloy strap-on booster body
    (1, 1): (0.91, 0.70, 0.22),  # gold telemetry collar
}


def _build_rocket_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    n_core = 12 if high_detail else 8
    # Main propellant tank Y in [-28.5, +1.0]
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.0,
        [(-28.5, 2.50), (-12.0, 2.60), (+1.0, 2.60)],
        n_core, (0, 0), cap_front=(3, 0), cap_back=(3, 0),
    )
    # Coral interstage ring Y in [+1.0, +5.5]
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.0,
        [(+1.0, 2.66), (+5.5, 2.66)],
        n_core, (1, 0), cap_front=(2, 0), cap_back=(2, 0),
    )
    # Upper payload fairing Y in [+5.5, +32.0] (exact +Y = +32.00m)
    fairing_st = [
        (+5.5, 2.75), (+14.0, 2.75), (+20.5, 2.25), (+26.5, 1.35), (+30.5, 0.55), (+32.0, 0.14),
    ]
    if not high_detail:
        fairing_st = [(+5.5, 2.75), (+15.0, 2.70), (+25.0, 1.60), (+32.0, 0.14)]
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.0, fairing_st, n_core, (0, 0), cap_front=(1, 1), cap_back=(2, 0),
    )
    # Slate fairing stripe collar for readable silhouette
    _add_box(bm, uv_layer, -0.45, 0.45, 6.2, 16.5, 2.62, 2.86, (2, 0))
    _add_box(bm, uv_layer, -0.45, 0.45, 6.2, 16.5, -2.86, -2.62, (2, 0))

    # Twin lateral liquid strap-on boosters: cx = +/-3.85, r = 1.15 -> |X|_max = 5.00m exact!
    for sign_x in (-1.0, +1.0):
        bx = sign_x * 3.85
        _add_cylinder_along_y(
            bm, uv_layer, bx, 0.0,
            [(-29.0, 1.12), (-14.0, 1.15), (+3.8, 1.15), (+6.8, 0.72), (+9.5, 0.14)],
            8, (0, 1), cap_front=(1, 0), cap_back=(3, 0),
        )
        # Coral telemetry ring & structural strut linking booster to core
        _add_cylinder_along_y(
            bm, uv_layer, bx, 0.0, [(-5.0, 1.15), (-3.2, 1.15)], 8, (1, 0),
        )
        strut_x0, strut_x1 = (2.2, 3.1) if sign_x > 0 else (-3.1, -2.2)
        _add_box(bm, uv_layer, strut_x0, strut_x1, -24.0, -21.5, -0.45, 0.45, (2, 0))
        _add_box(bm, uv_layer, strut_x0, strut_x1, +1.0, +3.0, -0.45, 0.45, (2, 0))
        # Booster exhaust bell
        _add_cylinder_along_y(
            bm, uv_layer, bx, 0.0, [(-31.4, 0.88), (-29.0, 0.56)], 8, (3, 0), cap_front=None, cap_back=(3, 0),
        )

    # Core main engine nozzle bell reaching Y_min = -32.00m exact!
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.0, [(-32.0, 1.05), (-29.8, 0.72), (-28.3, 0.90)], 8, (3, 0), cap_front=None, cap_back=(3, 0),
    )
    for sign_z in (-1.0, +1.0):
        _add_cylinder_along_y(
            bm, uv_layer, 0.0, sign_z * 1.38, [(-31.5, 0.65), (-28.4, 0.46)], 6, (3, 0), cap_front=None, cap_back=(3, 0),
        )

    # Dorsal & ventral aerodynamic tail fins touching Z = +/-5.00m exact!
    for sign_z in (-1.0, +1.0):
        secs = [
            [(-0.22, -28.6, sign_z * 2.2), (0.22, -28.6, sign_z * 2.2), (0.22, -18.0, sign_z * 2.2), (-0.22, -18.0, sign_z * 2.2)],
            [(-0.15, -28.9, sign_z * 3.8), (0.15, -28.9, sign_z * 3.8), (0.15, -21.5, sign_z * 3.8), (-0.15, -21.5, sign_z * 3.8)],
            [(-0.10, -29.0, sign_z * 5.0), (0.10, -29.0, sign_z * 5.0), (0.10, -24.5, sign_z * 5.0), (-0.10, -24.5, sign_z * 5.0)],
        ]
        if sign_z < 0:
            secs = [list(reversed(s)) for s in secs]
        _add_prism_quad_loft(bm, uv_layer, secs, [(1, 0), (2, 0), (1, 0), (2, 0)], cap_start_cell=(2, 0), cap_end_cell=(1, 0), smooth=False)

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# 5) Generic Deep-Sea Submersible (6.4 x 16.0 x 5.6 m, Z in [-2.0, +3.6])
# ---------------------------------------------------------------------------

SUBMERSIBLE_SWATCHES = {
    (0, 0): (0.98, 0.78, 0.14),  # high-vis yellow buoyant hull
    (1, 0): (0.11, 0.58, 0.65),  # VEBAY teal dorsal conning sail
    (2, 0): (0.07, 0.15, 0.24),  # dark acrylic viewport sphere
    (3, 0): (0.15, 0.18, 0.22),  # dark titanium skids & ducts
    (0, 1): (0.94, 0.36, 0.22),  # coral transponder beacon
    (1, 1): (0.78, 0.83, 0.88),  # brushed alloy trim & props
}


def _build_submersible_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    # Buoyant teardrop pressure hull centered at Z = +0.25m, Y in [-6.4, +6.2]
    hull_st = [
        (-6.4, 0.92), (-4.2, 1.62), (-1.2, 2.08), (+1.8, 2.12), (+4.5, 1.92), (+6.1, 1.44),
    ]
    if not high_detail:
        hull_st = [(-6.4, 0.92), (-1.5, 2.08), (+2.2, 2.10), (+6.1, 1.44)]
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.25, hull_st, 12 if high_detail else 8, (0, 0), cap_front=(3, 0), cap_back=(3, 0),
    )

    # Panoramic dark acrylic bow viewport reaching +Y = +8.00m exact!
    dome_st = [(+5.7, 1.46), (+6.8, 1.24), (+7.55, 0.82), (+8.0, 0.22)]
    if not high_detail:
        dome_st = [(+5.8, 1.44), (+7.2, 1.00), (+8.0, 0.22)]
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.22, dome_st, 10 if high_detail else 8, (2, 0), cap_front=(2, 0), cap_back=None,
    )

    # Aft shrouded propulsion ring & rudder fins reaching -Y = -8.00m exact!
    _add_cylinder_along_y(
        bm, uv_layer, 0.0, 0.25, [(-8.0, 1.06), (-6.35, 0.98)], 8, (3, 0), cap_front=None, cap_back=(1, 1),
    )
    _add_box(bm, uv_layer, -0.14, 0.14, -7.85, -5.60, -1.25, +1.85, (1, 0))
    _add_box(bm, uv_layer, -1.95, 1.95, -7.65, -5.65, 0.12, 0.38, (1, 0))

    # Twin lateral ducted thrusters: |X| reaches 3.20m exact!
    for sign_x in (-1.0, +1.0):
        px0, px1 = (1.80, 2.55) if sign_x > 0 else (-2.55, -1.80)
        _add_box(bm, uv_layer, px0, px1, -1.3, +1.1, -0.15, +0.45, (3, 0))
        _add_cylinder_along_y(
            bm, uv_layer, sign_x * 2.65, 0.15, [(-1.8, 0.55), (+1.4, 0.55)], 8, (3, 0),
            cap_front=(1, 1), cap_back=(1, 1),
        )

    # Twin titanium landing skids touching Z_min = -2.00m exact!
    for sign_x in (-1.0, +1.0):
        sx = sign_x * 1.25
        _add_box(bm, uv_layer, sx - 0.18, sx + 0.18, -4.4, +4.6, -2.00, -1.55, (3, 0))
        _add_box(bm, uv_layer, sx - 0.12, sx + 0.12, -2.8, -2.1, -1.55, -0.45, (1, 1))
        _add_box(bm, uv_layer, sx - 0.12, sx + 0.12, +2.0, +2.7, -1.55, -0.45, (1, 1))

    # Dorsal VEBAY teal conning sail + coral transponder beacon touching Z_max = +3.60m exact!
    sail_secs = [
        [(-0.56, -2.6, 1.85), (0.56, -2.6, 1.85), (0.56, +2.6, 1.85), (-0.56, +2.6, 1.85)],
        [(-0.42, -2.1, 3.22), (0.42, -2.1, 3.22), (0.42, +2.1, 3.22), (-0.42, +2.1, 3.22)],
    ]
    _add_prism_quad_loft(bm, uv_layer, sail_secs, [(1, 0)] * 4, cap_start_cell=(1, 0), cap_end_cell=(1, 1), smooth=False)
    _add_box(bm, uv_layer, -0.22, 0.22, 0.35, 1.05, 3.22, 3.42, (1, 1))
    _add_box(bm, uv_layer, -0.18, 0.18, 0.42, 0.98, 3.42, 3.60, (0, 1))

    _finalize_mesh(mesh, bm)
    return obj


def _add_wheel_along_x(
    bm,
    uv_layer,
    x0: float,
    x1: float,
    cy: float,
    cz: float,
    radius: float,
    n_sides: int,
    tire_cell: tuple[int, int],
    rim_cell: tuple[int, int],
) -> None:
    """Create a wheel cylinder oriented with axle along X so it rolls forward along +Y."""
    ring_l = []
    ring_r = []
    for k in range(n_sides):
        ang = (2.0 * math.pi * k) / n_sides
        y = cy + radius * math.cos(ang)
        z = cz + radius * math.sin(ang)
        ring_l.append((x0, y, z))
        ring_r.append((x1, y, z))
    _add_prism_quad_loft(
        bm,
        uv_layer,
        [ring_l, ring_r],
        [tire_cell] * n_sides,
        cap_start_cell=rim_cell,
        cap_end_cell=rim_cell,
        smooth=True,
    )


# ---------------------------------------------------------------------------
# 6) Generic Sleek Urban Coupe/Sedan Car (1.90 x 4.60 x 1.40 m, Z in [0.0, 1.40])
# ---------------------------------------------------------------------------

CAR_SWATCHES = {
    (0, 0): (0.11, 0.58, 0.68),  # VEBAY oceanic teal main metallic paint
    (1, 0): (0.95, 0.96, 0.98),  # crisp pearl roof & aero splitter trim
    (2, 0): (0.92, 0.22, 0.18),  # glowing crimson taillight bar
    (3, 0): (0.07, 0.11, 0.17),  # dark smoked cabin glass
    (0, 1): (0.10, 0.11, 0.13),  # matte black tire rubber & underbody
    (1, 1): (0.78, 0.82, 0.88),  # brushed alloy wheels & trim
    (0, 2): (0.98, 0.82, 0.30),  # warm amber/LED headlights
}


def _build_car_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    # Four rubber tires touching Z_min = 0.00m exact! (R = 0.34m at cz = 0.34m)
    wheel_sides = 16 if high_detail else 8
    for wy in (-1.38, +1.36):
        _add_wheel_along_x(bm, uv_layer, -0.92, -0.66, wy, 0.34, 0.34, wheel_sides, (0, 1), (1, 1))
        _add_wheel_along_x(bm, uv_layer, +0.66, +0.92, wy, 0.34, 0.34, wheel_sides, (0, 1), (1, 1))

    # Aerodynamic lower chassis loft from rear (-2.30) to nose (+2.30)
    body_stations = [
        (-2.30, 0.84, 0.24, 0.94, (2, 0)),
        (-1.85, 0.91, 0.18, 0.98, (0, 0)),
        (-0.85, 0.92, 0.16, 0.95, (0, 0)),
        (+0.80, 0.92, 0.16, 0.92, (0, 0)),
        (+1.75, 0.88, 0.16, 0.78, (0, 0)),
        (+2.30, 0.76, 0.20, 0.56, (1, 0)),
    ]
    if not high_detail:
        body_stations = [body_stations[0], body_stations[2], body_stations[4], body_stations[5]]
    secs = []
    for y_pos, hw, z_bot, z_top, _cell in body_stations:
        secs.append([(-hw, y_pos, z_bot), (+hw, y_pos, z_bot), (+hw * 0.96, y_pos, z_top), (-hw * 0.96, y_pos, z_top)])
    _add_prism_quad_loft(bm, uv_layer, secs, [(0, 0), (0, 0), (0, 0), (0, 1)], cap_start_cell=(0, 1), cap_end_cell=(0, 0), smooth=False)

    # Fastback cabin glasshouse reaching Z_max = +1.40m exact!
    cabin_secs = [
        [(-0.72, -1.55, 0.95), (+0.72, -1.55, 0.95), (+0.62, -1.35, 1.18), (-0.62, -1.35, 1.18)],
        [(-0.74, -0.75, 0.94), (+0.74, -0.75, 0.94), (+0.58, -0.60, 1.40), (-0.58, -0.60, 1.40)],
        [(-0.74, +0.25, 0.92), (+0.74, +0.25, 0.92), (+0.58, +0.22, 1.38), (-0.58, +0.22, 1.38)],
        [(-0.76, +0.92, 0.90), (+0.76, +0.92, 0.90), (+0.64, +0.86, 0.96), (-0.64, +0.86, 0.96)],
    ]
    _add_prism_quad_loft(bm, uv_layer, cabin_secs, [(3, 0), (3, 0), (1, 0), (3, 0)], cap_start_cell=(3, 0), cap_end_cell=(3, 0), smooth=False)

    # Twin side mirrors reaching |X| = 0.95m exact! (total width = 1.90m)
    _add_box(bm, uv_layer, -0.95, -0.74, +0.42, +0.58, 0.90, 1.02, (1, 0))
    _add_box(bm, uv_layer, +0.74, +0.95, +0.42, +0.58, 0.90, 1.02, (1, 0))

    # Front LED headlamps (+Y) & full-width crimson taillight bar (-Y) + subtle ducktail spoiler
    _add_box(bm, uv_layer, -0.74, -0.44, +2.24, +2.30, 0.44, 0.54, (0, 2))
    _add_box(bm, uv_layer, +0.44, +0.74, +2.24, +2.30, 0.44, 0.54, (0, 2))
    _add_box(bm, uv_layer, -0.78, +0.78, -2.30, -2.23, 0.68, 0.78, (2, 0))
    if high_detail:
        _add_box(bm, uv_layer, -0.74, +0.74, -2.22, -1.98, 0.97, 1.04, (1, 0))

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# 7) Generic Street Motorbike + Rider (0.84 x 2.20 x 1.36 m, Z in [0.0, 1.36])
# ---------------------------------------------------------------------------

MOTORBIKE_SWATCHES = {
    (0, 0): (0.94, 0.36, 0.18),  # VEBAY vibrant coral-orange sport fairing
    (1, 0): (0.10, 0.24, 0.42),  # deep navy/teal rider jacket
    (2, 0): (0.96, 0.97, 0.98),  # pearl white helmet shell & stripe
    (3, 0): (0.07, 0.11, 0.17),  # dark smoked windscreen & helmet visor
    (0, 1): (0.10, 0.11, 0.13),  # matte black tire rubber & frame
    (1, 1): (0.78, 0.82, 0.88),  # alloy wheels, forks & twin exhausts
    (0, 2): (0.98, 0.84, 0.34),  # bright headlamp
}


def _build_motorbike_object(name: str, mat, *, high_detail: bool):
    obj, mesh, bm, uv_layer = _new_mesh_obj(name, mat)

    # Front & rear tires touching Z_min = 0.00m exact, reaching Y = -1.10..+1.10m exact!
    wheel_sides = 16 if high_detail else 8
    _add_wheel_along_x(bm, uv_layer, -0.11, +0.11, -0.78, 0.32, 0.32, wheel_sides, (0, 1), (1, 1))
    _add_wheel_along_x(bm, uv_layer, -0.09, +0.09, +0.78, 0.32, 0.32, wheel_sides, (0, 1), (1, 1))

    # Engine block, chassis spine, front fairing, tail cowl, headlamp & twin exhausts
    _add_box(bm, uv_layer, -0.17, +0.17, -0.45, +0.42, 0.24, 0.64, (0, 1))
    _add_box(bm, uv_layer, -0.18, +0.18, -0.25, +0.35, 0.62, 0.84, (0, 0))
    _add_box(bm, uv_layer, -0.16, +0.16, +0.32, +0.86, 0.56, 0.92, (0, 0))
    _add_box(bm, uv_layer, -0.12, +0.12, +0.62, +0.84, 0.92, 1.08, (3, 0))
    _add_box(bm, uv_layer, -0.08, +0.08, +0.85, +0.92, 0.66, 0.78, (0, 2))
    _add_box(bm, uv_layer, -0.14, +0.14, -0.92, -0.22, 0.66, 0.82, (0, 0))
    _add_box(bm, uv_layer, -0.20, -0.12, -0.96, -0.25, 0.26, 0.38, (1, 1))
    _add_box(bm, uv_layer, +0.12, +0.20, -0.96, -0.25, 0.26, 0.38, (1, 1))

    # Handlebars spanning |X| = 0.42m exact! (total width = 0.84m)
    _add_box(bm, uv_layer, -0.42, +0.42, +0.40, +0.49, 0.86, 0.94, (1, 1))

    # Stylized streamlined rider torso, arms & helmet touching Z_max = +1.36m exact!
    _add_box(bm, uv_layer, -0.22, +0.22, -0.42, +0.02, 0.76, 1.12, (1, 0))
    _add_box(bm, uv_layer, -0.22, -0.12, -0.10, +0.44, 0.86, 1.00, (1, 0))
    _add_box(bm, uv_layer, +0.12, +0.22, -0.10, +0.44, 0.86, 1.00, (1, 0))
    _add_box(bm, uv_layer, -0.13, +0.13, -0.08, +0.18, 1.12, 1.36, (2, 0))
    _add_box(bm, uv_layer, -0.12, +0.12, +0.14, +0.20, 1.17, 1.29, (3, 0))

    _finalize_mesh(mesh, bm)
    return obj


# ---------------------------------------------------------------------------
# Turntable & Export Driver
# ---------------------------------------------------------------------------

def _render_turntable(out_png: Path, distance_m: float, center_z: float) -> None:
    import bpy
    import mathutils
    import numpy as np

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("FleetTurntableWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.055, 0.145, 0.24, 1.0)
        bg.inputs[1].default_value = 1.15

    sun_data = bpy.data.lights.new("FleetSunKey", type="SUN")
    sun_data.energy = 3.2
    sun_obj = bpy.data.objects.new("FleetSunKey", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(48), math.radians(16), math.radians(-34))

    cam_data = bpy.data.cameras.new("FleetTurntableCam")
    cam_data.lens = 45.0
    cam_data.clip_start = 0.5
    cam_data.clip_end = 5000.0
    cam_obj = bpy.data.objects.new("FleetTurntableCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    d = float(distance_m)
    views = [
        ("qtr_front", (d * 0.72, d * 0.78, center_z + d * 0.36), (0.0, 0.0, center_z)),
        ("side_profile", (d * 1.15, 0.0, center_z + d * 0.12), (0.0, 0.0, center_z)),
        ("qtr_aft", (-d * 0.72, -d * 0.78, center_z + d * 0.34), (0.0, 0.0, center_z)),
        ("top_down", (0.0, 0.0, center_z + d * 1.25), (0.0, 0.0, center_z)),
    ]
    tmp_dir = out_png.parent / f"_tt_{out_png.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for label, loc, tgt in views:
        cam_obj.location = mathutils.Vector(loc)
        cam_obj.rotation_euler = (mathutils.Vector(tgt) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        vp = (tmp_dir / f"{label}.png").resolve()
        scene.render.filepath = str(vp)
        bpy.ops.render.render(write_still=True)
        rendered.append(vp)

    tiles = []
    for vp in rendered:
        im = bpy.data.images.load(str(vp))
        w, h = im.size[0], im.size[1]
        px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        bpy.data.images.remove(im)
        tiles.append(px)
    grid = np.concatenate(
        [np.concatenate([tiles[2], tiles[3]], axis=1), np.concatenate([tiles[0], tiles[1]], axis=1)],
        axis=0,
    )
    sheet = bpy.data.images.new(f"tt_{out_png.stem}", width=grid.shape[1], height=grid.shape[0], alpha=True)
    sheet.pixels.foreach_set(grid.ravel())
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.filepath_raw = str(out_png.resolve())
    sheet.file_format = "PNG"
    sheet.save()

    for vp in rendered:
        vp.unlink(missing_ok=True)
    if tmp_dir.exists():
        tmp_dir.rmdir()


def _export_pair(
    *,
    asset_id: str,
    low_id: str,
    build_fn,
    atlas_name: str,
    swatches: dict[tuple[int, int], tuple[float, float, float]],
    models_dir: Path,
    source_dir: Path,
    previews_dir: Path,
    turntable_dist_m: float,
    center_z: float,
    solar_cells: set[tuple[int, int]] | None = None,
    panel_seams: set[tuple[int, int]] | None = None,
    window_cells: set[tuple[int, int]] | None = None,
    metallic: float = 0.24,
    roughness: float = 0.40,
) -> None:
    import addon_utils
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("io_scene_gltf2", default_set=False)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    atlas_path = source_dir / f"{atlas_name}.png"
    img = _create_pbr_atlas(
        atlas_name,
        swatches,
        atlas_path,
        solar_cells=solar_cells,
        panel_seams=panel_seams,
        window_cells=window_cells,
    )
    mat = _make_material(f"{asset_id}_pbr_mat", img, metallic=metallic, roughness=roughness)

    hero_obj = build_fn(asset_id, mat, high_detail=True)
    low_obj = build_fn(low_id, mat, high_detail=False)

    blend_out = source_dir / f"{asset_id}.blend"
    blend_out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out.resolve()))

    def export_one(obj, dst: Path) -> None:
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
    export_one(hero_obj, models_dir / f"{asset_id}.glb")

    hero_obj.hide_viewport = True
    hero_obj.hide_render = True
    low_obj.hide_viewport = False
    low_obj.hide_render = False
    export_one(low_obj, models_dir / f"{low_id}.glb")

    hero_obj.hide_viewport = False
    hero_obj.hide_render = False
    low_obj.hide_viewport = True
    low_obj.hide_render = True
    _render_turntable(previews_dir / f"{asset_id}_turntable.png", turntable_dist_m, center_z)


def build_fleet(assets_root: Path, only: set[str] | None = None) -> None:
    assets_root = Path(assets_root).resolve()
    models_dir = assets_root / "models"
    source_dir = assets_root / "source"
    previews_dir = assets_root / "previews"

    specs = [
        ("twinjet", dict(
            asset_id="vebay_passenger_twinjet_widebody",
            low_id="vebay_passenger_twinjet_widebody_lod_low",
            build_fn=_build_twinjet_object,
            atlas_name="vebay_twinjet_pbr_atlas",
            swatches=TWINJET_SWATCHES,
            turntable_dist_m=78.0,
            center_z=1.5,
            panel_seams={(0, 0), (0, 1)},
            window_cells={(3, 0)},
            metallic=0.26,
            roughness=0.36,
        )),
        ("satellite", dict(
            asset_id="vebay_orbital_satellite_generic",
            low_id="vebay_orbital_satellite_generic_lod_low",
            build_fn=_build_satellite_object,
            atlas_name="vebay_satellite_pbr_atlas",
            swatches=SATELLITE_SWATCHES,
            turntable_dist_m=30.0,
            center_z=0.0,
            solar_cells={(1, 0)},
            metallic=0.58,
            roughness=0.28,
        )),
        ("train", dict(
            asset_id="vebay_highspeed_train_generic",
            low_id="vebay_highspeed_train_generic_lod_low",
            build_fn=_build_train_object,
            atlas_name="vebay_train_pbr_atlas",
            swatches=TRAIN_SWATCHES,
            turntable_dist_m=92.0,
            center_z=2.4,
            panel_seams={(0, 0), (1, 0)},
            window_cells={(3, 0)},
            metallic=0.24,
            roughness=0.34,
        )),
        ("rocket", dict(
            asset_id="vebay_orbital_rocket_generic",
            low_id="vebay_orbital_rocket_generic_lod_low",
            build_fn=_build_rocket_object,
            atlas_name="vebay_rocket_pbr_atlas",
            swatches=ROCKET_SWATCHES,
            turntable_dist_m=74.0,
            center_z=0.0,
            panel_seams={(0, 0), (0, 1)},
            metallic=0.34,
            roughness=0.32,
        )),
        ("submersible", dict(
            asset_id="vebay_deepsea_submersible_generic",
            low_id="vebay_deepsea_submersible_generic_lod_low",
            build_fn=_build_submersible_object,
            atlas_name="vebay_submersible_pbr_atlas",
            swatches=SUBMERSIBLE_SWATCHES,
            turntable_dist_m=22.0,
            center_z=0.6,
            panel_seams={(0, 0), (1, 0)},
            metallic=0.28,
            roughness=0.30,
        )),
        ("car", dict(
            asset_id="vebay_urban_car_generic",
            low_id="vebay_urban_car_generic_lod_low",
            build_fn=_build_car_object,
            atlas_name="vebay_car_pbr_atlas",
            swatches=CAR_SWATCHES,
            turntable_dist_m=8.2,
            center_z=0.70,
            panel_seams={(0, 0), (1, 0)},
            metallic=0.42,
            roughness=0.28,
        )),
        ("motorbike", dict(
            asset_id="vebay_street_motorbike_generic",
            low_id="vebay_street_motorbike_generic_lod_low",
            build_fn=_build_motorbike_object,
            atlas_name="vebay_motorbike_pbr_atlas",
            swatches=MOTORBIKE_SWATCHES,
            turntable_dist_m=4.6,
            center_z=0.68,
            panel_seams={(0, 0), (2, 0)},
            metallic=0.38,
            roughness=0.30,
        )),
    ]
    for tag, cfg in specs:
        if only and tag not in only:
            continue
        _export_pair(models_dir=models_dir, source_dir=source_dir, previews_dir=previews_dir, **cfg)


def main() -> None:
    argv = sys.argv
    raw = argv[argv.index("--") + 1 :] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets-root", default="assets/3d")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args(raw)
    only = {s.lower() for s in args.only} if args.only else None
    build_fleet(Path(args.assets_root), only=only)
    print(f"FLEET_BUILT={Path(args.assets_root).resolve()}")


if __name__ == "__main__":
    main()
