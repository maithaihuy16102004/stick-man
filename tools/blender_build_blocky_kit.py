"""Blender 5.3 headless builder for the VEBAY diorama / infrastructure / military / FX kit.

Original procedural CC0 geometry (no third-party meshes, no logos, no trademarked emblems).
Style: low-poly diorama infrastructure, vehicles, nature, and stylised military + FX props
meant to sit on the Cesium satellite globe.

Conventions (match assets/3d/registry.json): meters, forward +Y, up +Z, pivot at ground
centre (z = 0).  Textures come from tools/build_blocky_kit_textures.py (1024px, 4x4 cells).

Run:
  blender.exe -b --factory-startup --python tools/blender_build_blocky_kit.py -- \
      --assets-root assets/3d [--only tower ...]
Writes models/*.glb (+ *_lod_low.glb), source/*.blend, previews/*_v0..3.png and
assets/3d/blocky_kit_manifest.json.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh


# ======================================================================= UV / mesh helpers
def cell_uv(cell, inset: float = 0.03):
    cx, cy = cell[0], cell[1]
    w = cell[2] if len(cell) > 2 else 1
    h = cell[3] if len(cell) > 3 else 1
    u0, u1 = (cx + inset) / 4.0, (cx + w - inset) / 4.0
    v1, v0 = 1.0 - (cy + inset) / 4.0, 1.0 - (cy + h - inset) / 4.0
    return u0, v0, u1, v1


def _face_with_uv(bm, uvl, verts, cell, uvs_norm=None):
    f = bm.faces.new(verts)
    u0, v0, u1, v1 = cell_uv(cell)
    if uvs_norm is None:
        uvs_norm = [(0, 0), (1, 0), (1, 1), (0, 1)] if len(verts) == 4 else [(0.5, 0.5)] * len(verts)
    for loop, (a, b) in zip(f.loops, uvs_norm):
        loop[uvl].uv = (u0 + (u1 - u0) * a, v0 + (v1 - v0) * b)
    return f


def add_box(bm, uvl, x0, x1, y0, y1, z0, z1, cells):
    """Axis-aligned box; `cells` is one cell or a dict keyed '+X','-X','+Y','-Y','+Z','-Z','*'."""
    if not isinstance(cells, dict):
        cells = {"*": cells}
    c = lambda k: cells.get(k, cells.get("*"))
    V = lambda x, y, z: bm.verts.new((x, y, z))
    quads = {
        "+Y": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
        "-Y": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        "+X": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        "-X": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
        "+Z": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        "-Z": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],
    }
    for key, pts in quads.items():
        _face_with_uv(bm, uvl, [V(*p) for p in pts], c(key))


def add_cyl(bm, uvl, center, r0, r1, length, segs, side_cell, cap_cell=None, axis="Z",
            angle0=0.0, angle1=2 * math.pi, caps=True):
    """Cylinder / cone / frustum. center = base centre; extends +length along axis."""
    cx, cy, cz = center

    def P(r, ang, t):
        a, b = r * math.cos(ang), r * math.sin(ang)
        if axis == "Z":
            return (cx + a, cy + b, cz + t)
        if axis == "Y":
            return (cx + a, cy + t, cz + b)
        return (cx + t, cy + a, cz + b)  # X

    full = abs((angle1 - angle0) - 2 * math.pi) < 1e-6
    n = segs if full else segs + 1
    angs = [angle0 + (angle1 - angle0) * i / segs for i in range(n)]
    ring0 = [bm.verts.new(P(r0, a, 0.0)) for a in angs]
    ring1 = [bm.verts.new(P(r1, a, length)) for a in angs] if r1 > 1e-6 else None
    tip = bm.verts.new(P(0.0, 0.0, length)) if ring1 is None else None
    rng = range(segs)
    for i in rng:
        j = (i + 1) % n if full else i + 1
        ua, ub = i / segs, (i + 1) / segs
        if ring1 is not None:
            verts = [ring0[i], ring0[j], ring1[j], ring1[i]]
            if axis == "Y":
                verts = verts[::-1]
            _face_with_uv(bm, uvl, verts, side_cell, [(ua, 0), (ub, 0), (ub, 1), (ua, 1)] if axis != "Y" else [(ua, 1), (ub, 1), (ub, 0), (ua, 0)])
        else:
            verts = [ring0[i], ring0[j], tip]
            if axis == "Y":
                verts = verts[::-1]
            _face_with_uv(bm, uvl, verts, side_cell, [(ua, 0), (ub, 0), (0.5 * (ua + ub), 1)])
    if caps and full and cap_cell is not None:
        def cap(ring, flip):
            verts = list(reversed(ring)) if flip else list(ring)
            uvs = [(0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)) for a in angs]
            if flip:
                uvs = list(reversed(uvs))
            _face_with_uv(bm, uvl, verts, cap_cell, uvs)
        cap(ring0, axis != "Y")
        if ring1 is not None:
            cap(ring1, axis == "Y")


def add_prism_xy(bm, uvl, pts, z0, z1, side_cell, top_cell=None):
    """Extrude CCW polygon (x, y) between z0..z1 (wings, decks, hull outlines)."""
    top_cell = top_cell or side_cell
    bot = [bm.verts.new((x, y, z0)) for x, y in pts]
    top = [bm.verts.new((x, y, z1)) for x, y in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    sx, sy = max(1e-6, max(xs) - min(xs)), max(1e-6, max(ys) - min(ys))
    nuv = [((x - min(xs)) / sx, (y - min(ys)) / sy) for x, y in pts]
    _face_with_uv(bm, uvl, top, top_cell, nuv)
    _face_with_uv(bm, uvl, list(reversed(bot)), top_cell, list(reversed(nuv)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        _face_with_uv(bm, uvl, [bot[i], bot[j], top[j], top[i]], side_cell)


def add_prism_yz(bm, uvl, pts, x0, x1, side_cell, cap_cell=None):
    """Extrude CCW profile (y, z) along X between x0..x1 (gable roofs, tail fins)."""
    cap_cell = cap_cell or side_cell
    a = [bm.verts.new((x0, y, z)) for y, z in pts]
    b = [bm.verts.new((x1, y, z)) for y, z in pts]
    ys, zs = [p[0] for p in pts], [p[1] for p in pts]
    sy, sz = max(1e-6, max(ys) - min(ys)), max(1e-6, max(zs) - min(zs))
    nuv = [((y - min(ys)) / sy, (z - min(zs)) / sz) for y, z in pts]
    _face_with_uv(bm, uvl, b, cap_cell, nuv)
    _face_with_uv(bm, uvl, list(reversed(a)), cap_cell, list(reversed(nuv)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        _face_with_uv(bm, uvl, [a[j], a[i], b[i], b[j]], side_cell)


def add_ico(bm, uvl, center, radius, cell, subdiv=2, scale=(1, 1, 1)):
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=radius)
    u0, v0, u1, v1 = cell_uv(cell, inset=0.12)
    vmap = {}
    for v in tmp.verts:
        x, y, z = v.co.x * scale[0] + center[0], v.co.y * scale[1] + center[1], v.co.z * scale[2] + center[2]
        vmap[v] = bm.verts.new((x, y, z))
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        for loop, ov in zip(nf.loops, f.verts):
            nz = ov.co.z / max(1e-6, radius)
            ang = math.atan2(ov.co.y, ov.co.x)
            r = 0.5 * (1 - nz) * 0.5 + 0.25 * 0
            loop[uvl].uv = (u0 + (u1 - u0) * (0.5 + 0.45 * math.cos(ang) * (0.5 + 0.5 * abs(nz) ** 0)),
                            v0 + (v1 - v0) * (0.5 + 0.45 * nz))
    tmp.free()


def bm_to_object(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def new_bm():
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    return bm, uvl


# ======================================================================= materials
def make_material(name, png: Path, *, metallic=0.0, roughness=0.62, emissive=0.0):
    img = bpy.data.images.load(str(png.resolve()), check_existing=True)
    img.pack()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emissive > 0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ======================================================================= infrastructure
def b_tower(bm, uvl, hi):
    W, D, H = 36.0, 14.0, 46.0
    add_box(bm, uvl, -20, 20, -9, 9, 0, 4.2, (0, 1))                     # podium
    add_box(bm, uvl, -W / 2, W / 2, -D / 2, D / 2, 4.2, H,
            {"+Y": (0, 0), "-Y": (0, 0), "+X": (1, 0), "-X": (1, 0), "+Z": (2, 0), "-Z": (2, 0)})
    add_box(bm, uvl, -W / 2 - 0.4, W / 2 + 0.4, -D / 2 - 0.4, D / 2 + 0.4, H, H + 1.2, (2, 0))  # parapet
    add_box(bm, uvl, -4.5, 4.5, D / 2, D / 2 + 4.0, 4.2, 5.0, (3, 0))   # red canopy
    add_box(bm, uvl, -2.0, 2.0, 8.95, 9.05, 0.0, 3.4, (1, 1))           # lit door
    if hi:
        add_box(bm, uvl, -6, 2, -3, 3, H + 1.2, H + 4.0, (2, 1))       # rooftop plant
        add_box(bm, uvl, 8, 12, -2, 2, H + 1.2, H + 6.0, (2, 1))
        add_cyl(bm, uvl, (14, 3, H + 1.2), 0.2, 0.2, 7.0, 6, (2, 1), (2, 1))  # antenna


def b_townhouses(bm, uvl, hi):
    for i, (x, cell) in enumerate(((-8.4, (0, 0)), (0.0, (1, 0)), (8.4, (2, 0)))):
        add_box(bm, uvl, x - 4.1, x + 4.1, -5, 5, 0, 9.0,
                {"+Y": cell, "-Y": (3, 0), "+X": (3, 0), "-X": (3, 0), "*": (1, 1)})
        roof_cell = (0, 1) if i != 1 else (3, 1)
        add_prism_yz(bm, uvl, [(-5.6, 8.8), (5.6, 8.8), (0.0, 12.6)], x - 4.3, x + 4.3, roof_cell, (3, 0))
        if hi:
            add_box(bm, uvl, x + 1.4, x + 2.4, -2.5, -1.5, 10.0, 13.6, (3, 0))   # chimney
            add_box(bm, uvl, x - 4.3, x + 4.3, 5.0, 5.35, 3.4, 3.6, (1, 1))      # trim ledge


def b_tunnel(bm, uvl, hi):
    # portal wall with opening (opening x -5..5, z 0..7)
    add_box(bm, uvl, -13, -5, -1.5, 1.5, 0, 12, (0, 0))
    add_box(bm, uvl, 5, 13, -1.5, 1.5, 0, 12, (0, 0))
    add_box(bm, uvl, -5, 5, -1.5, 1.5, 7, 12, (0, 0))
    add_box(bm, uvl, -5, 5, -8, -1.4, 0, 7, (1, 0))                      # dark void
    # snowy mountain mass the tunnel bores into (hides the void block from behind)
    add_prism_yz(bm, uvl, [(-1.4, 0.0), (-1.4, 13.5), (-9.0, 19.0), (-30.0, 0.0)], -24, 24, (0, 2), (0, 0))
    add_box(bm, uvl, -5.2, 5.2, 1.5, 1.8, 8.0, 10.6, {"+Y": (2, 0), "*": (0, 1)})  # sign
    add_box(bm, uvl, -5, 5, 1.5, 46, -0.05, 0.05, {"+Z": (3, 0), "*": (3, 0)})     # road
    add_box(bm, uvl, -22, -5, 1.5, 46, -0.1, 0.0, (0, 2))                # snow verge
    add_box(bm, uvl, 5, 22, 1.5, 46, -0.1, 0.0, (0, 2))
    # traffic light
    add_cyl(bm, uvl, (7.5, 4.0, 0), 0.18, 0.18, 6.2, 8, (1, 2), (1, 2))
    add_box(bm, uvl, 6.9, 8.1, 3.6, 4.4, 6.2, 7.0, {"+Y": (2, 1), "*": (0, 1)})
    add_box(bm, uvl, 6.9, 8.1, 3.6, 4.4, 7.0, 7.8, {"+Y": (1, 1), "*": (0, 1)})
    if hi:
        add_cyl(bm, uvl, (-8.0, 4.0, 0), 0.18, 0.18, 7.6, 8, (1, 2), (1, 2))
        add_cyl(bm, uvl, (-8.0, 4.0, 7.6), 1.4, 1.4, 0.25, 20, (1, 2), (3, 1), axis="Y")  # clock


def b_bridge(bm, uvl, hi):
    add_box(bm, uvl, -60, 60, -6, 6, 13, 14.5, {"+Z": (1, 0), "*": (0, 0)})
    for x in (-40, 0, 40):
        add_box(bm, uvl, x - 2, x + 2, -4, 4, 0, 13, (0, 0))
    for y in (-6, 5.6):
        add_box(bm, uvl, -60, 60, y, y + 0.4, 14.5, 15.6, (2, 0))
    if hi:
        for x in range(-56, 60, 8):
            for y in (-5.9, 5.7):
                add_box(bm, uvl, x - 0.15, x + 0.15, y, y + 0.2, 14.5, 15.6, (2, 0))


def b_port_crane(bm, uvl, hi):
    for x in (-8, 8):
        for y in (-6, 6):
            add_box(bm, uvl, x - 0.8, x + 0.8, y - 0.8, y + 0.8, 0, 32, (0, 0))
    add_box(bm, uvl, -9, 9, -7, 7, 30, 33, (0, 0))
    add_box(bm, uvl, -1.4, 1.4, -18, 42, 33, 35.4, (0, 0))               # boom
    add_box(bm, uvl, -2.5, 2.5, 6, 11, 26, 30, (1, 0))                   # cab
    cols = [(0, 1), (1, 1), (2, 1), (3, 1)]
    k = 0
    for gx in range(-3, 4):
        for gy in range(2):
            for lvl in range(3 if hi else 2):
                c = cols[k % 4]
                k += 1
                x0 = 16 + gx * 0.0 + gy * 3.0
                add_box(bm, uvl, 14 + gy * 2.7, 16.4 + gy * 2.7, gx * 6.4 - 3.0, gx * 6.4 + 3.0,
                        lvl * 2.7, lvl * 2.7 + 2.6, c)


def b_airport(bm, uvl, hi):
    add_box(bm, uvl, -15, 15, -110, 110, -0.05, 0.05, (2, 0))           # runway along Y
    add_cyl(bm, uvl, (30, 0, 0), 3.4, 2.6, 30, 12, (0, 0), (0, 0))      # tower shaft
    add_cyl(bm, uvl, (30, 0, 30), 5.6, 6.4, 5.0, 12, (1, 0), (0, 0))    # glass cab
    add_cyl(bm, uvl, (30, 0, 35), 6.6, 4.0, 1.4, 12, (0, 0), (0, 0))
    add_box(bm, uvl, 40, 70, -30, 30, 0, 12, {"+Z": (0, 0), "-X": (1, 0), "*": (0, 0)})  # terminal
    if hi:
        add_cyl(bm, uvl, (30, 0, 36.4), 0.25, 0.25, 6.0, 6, (3, 0), (3, 0))


def b_factory(bm, uvl, hi):
    add_box(bm, uvl, -24, 24, -14, 14, 0, 12, {"+Y": (0, 0), "-Y": (0, 0), "*": (1, 0)})
    for k in range(6):
        y = -14 + k * 4.66
        add_prism_xy(bm, uvl, [(-24, y), (24, y), (24, y + 4.66), (-24, y + 4.66)], 12, 12.2, (3, 0))
        add_prism_yz(bm, uvl, [(y, 12.2), (y + 4.66, 12.2), (y + 4.66, 15.6)], -24, 24, (3, 0), (1, 0))
    for x in (-14, -6):
        add_cyl(bm, uvl, (x, -6, 12), 1.6, 1.2, 22 if hi else 18, 12, (2, 0), (2, 0))


def b_pagoda(bm, uvl, hi):
    add_box(bm, uvl, -9, 9, -9, 9, 0, 1.6, (3, 0))                       # stone plinth
    for k, (half, h0, h1) in enumerate(((6.4, 1.6, 6.2), (4.6, 8.2, 11.6), (3.2, 13.4, 16.2))):
        add_box(bm, uvl, -half, half, -half, half, h0, h1, (0, 1))
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_cyl(bm, uvl, (sx * (half - 0.4), sy * (half - 0.4), h0), 0.42, 0.42, h1 - h0, 8, (0, 0), (0, 0))
        r = half * 1.62
        add_cyl(bm, uvl, (0, 0, h1), r, half * 0.62, 2.0, 4, (1, 0), (1, 0), angle0=math.pi / 4,
                angle1=math.pi / 4 + 2 * math.pi)
        if hi:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    cx_, cy_ = sx * r * 0.7071, sy * r * 0.7071
                    add_box(bm, uvl, cx_ - 0.45, cx_ + 0.45, cy_ - 0.45, cy_ + 0.45, h1 - 0.1, h1 + 0.9, (2, 0))  # upturned eave tips
    add_cyl(bm, uvl, (0, 0, 18.2), 0.5, 0.05, 3.2, 8, (2, 0), (2, 0))     # gold finial


def b_lighthouse(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 0, 0), 9, 7, 3, 14, (3, 0), (3, 0))             # rock base
    add_cyl(bm, uvl, (0, 0, 3), 4.2, 2.8, 26, 16, (0, 0), (0, 0))        # striped tower
    add_cyl(bm, uvl, (0, 0, 29), 4.0, 4.0, 0.6, 16, (2, 0), (2, 0))      # gallery
    add_cyl(bm, uvl, (0, 0, 29.6), 2.4, 2.4, 3.2, 12, (1, 0), (1, 0))    # lamp room
    add_cyl(bm, uvl, (0, 0, 32.8), 2.8, 0.2, 2.4, 12, (2, 0), (2, 0))    # dome


def b_hospital(bm, uvl, hi):
    add_box(bm, uvl, -20, 20, -10, 10, 0, 18, {"+Y": (0, 0), "-Y": (0, 0), "*": (2, 0)})
    add_box(bm, uvl, -4, 4, 10, 10.6, 18.5, 26.5, {"+Y": (1, 0), "*": (2, 0)})  # blue H sign
    add_box(bm, uvl, -6, 6, 10, 15, 3.6, 4.2, (3, 0))                   # canopy
    if hi:
        add_box(bm, uvl, -20.4, 20.4, -10.4, 10.4, 18, 18.8, (2, 0))


def b_library(bm, uvl, hi):
    add_box(bm, uvl, -16, 16, -12, 12, 0, 1.8, (0, 0))
    add_box(bm, uvl, -14, 14, -10, 6, 1.8, 13, {"+Y": (3, 0), "*": (0, 0)})
    for k in range(6 if hi else 4):
        x = -12 + k * (24 / ((6 if hi else 4) - 1))
        add_cyl(bm, uvl, (x, 9.2, 1.8), 0.85, 0.75, 11.2, 10, (1, 0), (1, 0))
    add_box(bm, uvl, -14.5, 14.5, -10.5, 10.6, 13, 14.2, (1, 0))
    add_prism_yz(bm, uvl, [(-10.5, 14.2), (10.6, 14.2), (0.0, 18.6)], -14.5, 14.5, (2, 0), (1, 0))


def b_wind_turbine_static(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 0, 0), 2.4, 1.3, 80, 14, (0, 0), (0, 0))
    add_box(bm, uvl, -1.8, 1.8, -5.0, 3.0, 79, 83, (0, 0))               # nacelle
    if hi:
        add_box(bm, uvl, -1.9, 1.9, -5.1, -4.5, 80.5, 81.2, (1, 0))      # red stripe


def b_wind_rotor(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 3.0, 81), 1.4, 0.2, 2.6, 12, (0, 0), (0, 0), axis="Y")  # spinner
    for k in range(3):
        ang = k * 2 * math.pi / 3
        # blade as a thin box rotated around hub (build in local then rotate vertices)
        tmp, tuv = bm, uvl
        L = 40.0
        pts = []
        for (a, b) in ((-1.4, 2.0), (1.4, 2.0), (0.4, L), (-0.4, L)):
            x = a * math.cos(ang) - b * math.sin(ang)
            z = a * math.sin(ang) + b * math.cos(ang)
            pts.append((x, z))
        vs_f = [bm.verts.new((x, 3.3, 81 + z)) for x, z in pts]
        vs_b = [bm.verts.new((x, 3.0, 81 + z)) for x, z in pts]
        _face_with_uv(bm, uvl, vs_f[::-1], (0, 0))
        _face_with_uv(bm, uvl, vs_b, (0, 0))
        for i in range(4):
            j = (i + 1) % 4
            _face_with_uv(bm, uvl, [vs_b[i], vs_b[j], vs_f[j], vs_f[i]], (0, 0))


def b_military_base(bm, uvl, hi):
    add_box(bm, uvl, -40, 40, -30, 30, -0.05, 0.05, (3, 0))              # apron
    add_cyl(bm, uvl, (-30, -8, 0), 10, 10, 34, 12, (0, 0), (0, 0), axis="X", angle0=0.0, angle1=math.pi, caps=False)
    add_box(bm, uvl, -30, 4, -8.2, -7.9, 0, 0.1, (2, 0))
    add_box(bm, uvl, 16, 22, 4, 10, 0, 10, (0, 0))                       # radar tower
    add_ico(bm, uvl, (19, 7, 14), 5.0, (1, 0), subdiv=2)
    if hi:
        add_box(bm, uvl, -10, 10, 14, 26, 0, 6, (0, 0))


def b_flagpole(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 0, 0), 0.9, 0.9, 0.5, 10, (0, 0), (0, 0))
    add_cyl(bm, uvl, (0, 0, 0.5), 0.14, 0.1, 13.5, 8, (0, 0), (0, 0))
    add_box(bm, uvl, 0.1, 5.2, -0.04, 0.04, 10.4, 13.8, {"+Y": (1, 0), "-Y": (1, 0), "*": (1, 0)})
    add_ico(bm, uvl, (0, 0, 14.1), 0.25, (0, 0), subdiv=1)


# ======================================================================= military / FX
def b_fighter(bm, uvl, hi):
    F, S, G, N = (0, 0), (1, 0), (2, 0), (3, 0)
    add_cyl(bm, uvl, (0, -8.0, 0), 0.95, 0.95, 13.5, 14, F, F, axis="Y")
    add_cyl(bm, uvl, (0, 5.5, 0), 0.95, 0.0, 4.6, 14, F, F, axis="Y")     # nose cone
    add_ico(bm, uvl, (0, 3.6, 0.85), 0.9, G, subdiv=2, scale=(0.75, 2.0, 0.65))  # canopy
    wing = [(0.8, 2.2), (7.6, -3.6), (7.6, -5.2), (0.8, -4.6)]
    add_prism_xy(bm, uvl, wing, -0.18, 0.12, S, F)
    add_prism_xy(bm, uvl, [(-x, y) for x, y in reversed(wing)], -0.18, 0.12, S, F)
    stab = [(0.9, -6.6), (4.2, -8.6), (4.2, -9.4), (0.9, -8.8)]
    add_prism_xy(bm, uvl, stab, -0.1, 0.06, S, F)
    add_prism_xy(bm, uvl, [(-x, y) for x, y in reversed(stab)], -0.1, 0.06, S, F)
    for sx in (-1.25, 1.25):
        add_prism_yz(bm, uvl, [(-5.2, 0.6), (-8.4, 0.6), (-8.9, 4.0), (-7.3, 4.0)], sx - 0.08, sx + 0.08, S, S)
        add_box(bm, uvl, sx * 1.1 - 0.5, sx * 1.1 + 0.5, -2.5, 1.6, -0.9, 0.2, S)   # intakes
    for sx in (-0.5, 0.5):
        add_cyl(bm, uvl, (sx, -8.8, -0.1), 0.48, 0.55, 0.9, 10, N, N, axis="Y")
        if hi:
            add_cyl(bm, uvl, (sx, -8.85, -0.1), 0.4, 0.0, -2.2, 10, (0, 1), (0, 1), axis="Y", caps=False)  # burner glow


def b_missile(bm, uvl, hi):
    add_cyl(bm, uvl, (0, -2.6, 0), 0.27, 0.27, 4.8, 12, (0, 0), (0, 0), axis="Y")
    add_cyl(bm, uvl, (0, 2.2, 0), 0.27, 0.0, 0.9, 12, (1, 0), (1, 0), axis="Y")
    add_prism_xy(bm, uvl, [(0.2, 0.4), (1.4, -0.3), (1.4, -0.6), (0.2, -0.4)], -0.03, 0.03, (2, 0))
    add_prism_xy(bm, uvl, [(-0.2, -0.4), (-1.4, -0.6), (-1.4, -0.3), (-0.2, 0.4)], -0.03, 0.03, (2, 0))
    for k in range(4):
        ang = k * math.pi / 2
        c, s = math.cos(ang), math.sin(ang)
        prof = [(-2.0, 0.25), (-2.6, 0.25), (-2.7, 0.75), (-2.3, 0.75)]
        # fin plane rotated around Y: build as thin quad pair
        pts = [(y, r) for y, r in prof]
        vf = [bm.verts.new((r * c + 0.02 * -s, y, r * s + 0.02 * c)) for y, r in pts]
        vb = [bm.verts.new((r * c - 0.02 * -s, y, r * s - 0.02 * c)) for y, r in pts]
        _face_with_uv(bm, uvl, vf, (1, 0))
        _face_with_uv(bm, uvl, vb[::-1], (1, 0))
    if hi:
        add_cyl(bm, uvl, (0, -2.62, 0), 0.22, 0.0, -1.8, 10, (3, 0), (3, 0), axis="Y", caps=False)


def b_carrier(bm, uvl, hi):
    hull = [(-19, -165), (19, -165), (21, 60), (14, 130), (0, 165), (-14, 130), (-21, 60)]
    add_prism_xy(bm, uvl, hull, 0, 18, (0, 0), (0, 0))
    deck = [(-24, -168), (24, -168), (26, 70), (16, 135), (0, 168), (-16, 135), (-38, 40), (-36, -40), (-24, -60)]
    add_prism_xy(bm, uvl, deck, 18, 20, (0, 0), (1, 0))
    add_box(bm, uvl, 18, 26, -40, 10, 20, 38, {"+X": (2, 0), "-X": (2, 0), "*": (0, 0)})  # island
    add_cyl(bm, uvl, (22, -15, 38), 0.8, 0.5, 12, 8, (0, 0), (0, 0))
    add_box(bm, uvl, -19.2, 19.2, -165, 60, 0, 3.2, (3, 0))
    if hi:
        for k, (x, y) in enumerate(((-12, -120), (-4, -100), (8, -130), (-20, 10))):
            add_prism_xy(bm, uvl, [(x, y + 9), (x + 6, y - 4), (x + 1.5, y - 7), (x, y - 5), (x - 1.5, y - 7), (x - 6, y - 4)],
                         20, 21.2, (2, 0), (0, 0))


def b_map_pin(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 0, 0), 0.0001, 1.6, 4.2, 14, (0, 0), (0, 0), caps=True)
    add_ico(bm, uvl, (0, 0, 5.2), 2.2, (0, 0), subdiv=2)
    star = []
    for k in range(10):
        r = 1.3 if k % 2 == 0 else 0.55
        ang = math.pi / 2 + k * math.pi / 5
        star.append((r * math.cos(ang), r * math.sin(ang)))
    vf = [bm.verts.new((x, 2.15, 5.2 + y)) for x, y in star]
    _face_with_uv(bm, uvl, vf[::-1], (1, 0))


# ======================================================================= v2 expansion builders
def _add_ring_arc_xy(bm, uvl, r_in: float, r_out: float, a0: float, a1: float, z0: float, z1: float,
                     cell, segs: int = 8):
    angs = [a0 + (a1 - a0) * i / segs for i in range(segs + 1)]
    pts = [(r_out * math.cos(a), r_out * math.sin(a)) for a in angs] + [
        (r_in * math.cos(a), r_in * math.sin(a)) for a in reversed(angs)
    ]
    add_prism_xy(bm, uvl, pts, z0, z1, cell, cell)


def _add_rot_box_xy(bm, uvl, half_l: float, half_w: float, theta: float, z0: float, z1: float, cell):
    c, s = math.cos(theta), math.sin(theta)
    pts = [
        (x * c - y * s, x * s + y * c)
        for (x, y) in ((-half_l, -half_w), (half_l, -half_w), (half_l, half_w), (-half_l, half_w))
    ]
    add_prism_xy(bm, uvl, pts, z0, z1, cell, cell)


def b_volcano(bm, uvl, hi):
    segs = 10 if hi else 8
    add_cyl(bm, uvl, (0, 0, 0), 24.0, 17.5, 10.0, segs, (0, 0), (0, 0))
    add_cyl(bm, uvl, (0, 0, 9.8), 17.8, 10.6, 12.2, segs, (0, 0), (0, 0))
    add_cyl(bm, uvl, (0, 0, 21.8), 10.8, 6.2, 7.2, segs, (1, 0), (3, 0))
    add_cyl(bm, uvl, (0, 0, 28.6), 6.2, 5.8, 1.4, segs, (3, 0), (3, 0))
    add_cyl(bm, uvl, (0, 0, 27.6), 4.6, 4.8, 1.2, segs, (2, 0), (2, 0))   # glowing magma pool
    if hi:
        for bx, by, bw, bh in ((-18, -8, 6.5, 8.5), (17, 6, 6.0, 7.2), (-6, 18, 7.0, 6.5)):
            add_cyl(bm, uvl, (bx, by, 0), bw, bw * 0.45, bh, 6, (0, 0), (0, 0))


def b_tree_cluster(bm, uvl, hi):
    add_cyl(bm, uvl, (0, 0, 0), 12.0, 10.8, 1.2, 10, (1, 1), (1, 1))
    specs = [
        (0.0, 0.0, 1.15, 20.0, (0, 0)),
        (-6.2, -3.8, 0.92, 16.0, (1, 0)),
        (6.4, -2.8, 0.96, 17.0, (2, 0)),
        (-4.5, 5.6, 0.85, 14.5, (1, 0)),
        (4.8, 5.2, 0.80, 13.5, (0, 0)),
    ]
    for tx, ty, sc, h, leaf in (specs if hi else specs[:3]):
        add_cyl(bm, uvl, (tx, ty, 1.0), 1.1 * sc, 0.9 * sc, h * 0.34, 6, (0, 1), (0, 1))
        z_base = 1.0 + h * 0.25
        for lvl, r_k, frac, col in (
            (0, 4.4 * sc, 0.36, leaf),
            (1, 3.4 * sc, 0.34, leaf),
            (2, 2.3 * sc, 0.36, (3, 0)),
        ):
            add_cyl(bm, uvl, (tx, ty, z_base), r_k, 0.15 * sc, h * frac, 6 if hi else 4, col, col)
            z_base += h * frac * 0.68


def b_iceberg(bm, uvl, hi):
    base = [(-15, -10), (14, -12), (17, 2), (10, 13), (-8, 13), (-16, 4)]
    add_prism_xy(bm, uvl, base, 0.0, 3.8, (2, 0), (2, 0))
    shelf = [(-13, -8), (12, -9), (14, 1), (7, 10), (-9, 9), (-13, 1)]
    add_prism_xy(bm, uvl, shelf, 3.8, 8.8, (1, 0), (1, 0))
    add_cyl(bm, uvl, (-3.0, 1.0, 8.6), 8.2, 1.4, 13.4, 6 if hi else 5, (0, 0), (0, 0))
    add_cyl(bm, uvl, (6.5, -2.5, 8.6), 5.8, 0.8, 9.2, 5, (0, 0), (0, 0))
    if hi:
        add_box(bm, uvl, -12.5, -6.5, -7.5, -1.5, 3.8, 10.6, (1, 0))


def b_pyramid(bm, uvl, hi):
    add_box(bm, uvl, -21, 21, -21, 21, 0.0, 1.2, (0, 1))
    tiers = 6 if hi else 3
    h_step = 21.3 / tiers
    for k in range(tiers):
        hw = 19.2 - k * (15.0 / max(1, tiers - 1)) if tiers > 1 else 16.0
        z0, z1 = 1.2 + k * h_step, 1.2 + (k + 1) * h_step
        add_box(bm, uvl, -hw, hw, -hw, hw, z0, z1, {"+Y": (0, 0), "-Y": (1, 0), "+X": (0, 0), "-X": (1, 0), "*": (0, 0)})
    add_cyl(bm, uvl, (0, 0, 22.5), 4.6, 0.05, 4.2, 4, (2, 0), (2, 0), angle0=math.pi / 4, angle1=math.pi / 4 + 2 * math.pi)
    add_box(bm, uvl, -2.8, 2.8, 19.1, 19.6, 1.2, 6.2, (3, 0))


def b_hydro_dam(bm, uvl, hi):
    add_box(bm, uvl, -25, -14, -7, 7, 0.0, 24.0, (0, 0))
    add_box(bm, uvl, 14, 25, -7, 7, 0.0, 24.0, (0, 0))
    wall = [(-15, -5.5), (15, -5.5), (15, 2.0), (8, 5.0), (-8, 5.0), (-15, 2.0)]
    add_prism_xy(bm, uvl, wall, 0.0, 23.0, (0, 0), (0, 0))
    add_box(bm, uvl, -25, 25, -6.0, 2.5, 23.0, 24.2, {"+Z": (1, 0), "*": (0, 0)})
    for x in (-10.0, -5.0, 0.0, 5.0, 10.0):
        add_box(bm, uvl, x - 0.8, x + 0.8, 2.0, 8.2, 0.0, 18.0, (0, 0))
    for cx in (-7.5, -2.5, 2.5, 7.5):
        add_prism_yz(bm, uvl, [(3.5, 20.5), (8.2, 1.2), (10.2, 1.2), (4.8, 20.5)], cx - 1.6, cx + 1.6, (2, 0), (2, 0))
    add_box(bm, uvl, -13.0, 13.0, 6.5, 13.5, 0.0, 1.6, (3, 0))
    if hi:
        add_box(bm, uvl, 14.5, 23.5, 2.5, 10.5, 0.0, 10.0, {"+Z": (0, 1), "+Y": (0, 1), "*": (0, 0)})


def b_highspeed_train(bm, uvl, hi):
    # 3-coach streamlined bullet train pointing +Y
    for y0, y1 in ((-25.0, -9.2), (-8.4, 7.6), (8.4, 21.5)):
        add_box(bm, uvl, -2.0, 2.0, y0, y1, 0.8, 4.2, {"+X": (1, 0), "-X": (1, 0), "*": (0, 0)})
        add_box(bm, uvl, -1.6, 1.6, y0 + 0.4, y1 - 0.4, 0.0, 0.8, (3, 0))
    # Aero nose cone pointing +Y
    add_prism_yz(bm, uvl, [(21.5, 0.8), (27.2, 0.9), (26.2, 2.2), (21.5, 4.2)], -1.9, 1.9, (0, 0), (1, 0))
    add_box(bm, uvl, -1.4, 1.4, 26.8, 27.3, 1.0, 1.8, (2, 0))  # nose amber light
    if hi:
        for py in (-16.0, 0.0, 14.0):
            add_box(bm, uvl, -0.8, 0.8, py - 1.2, py + 1.2, 4.2, 4.9, (3, 0))  # HVAC / pantograph


def b_passenger_airliner(bm, uvl, hi):
    # Commercial twinjet pointing +Y
    add_cyl(bm, uvl, (0, -16.0, 0.0), 2.1, 2.1, 28.0, 14 if hi else 10, (0, 0), (0, 0), axis="Y")
    add_cyl(bm, uvl, (0, 12.0, 0.0), 2.1, 0.1, 7.2, 14 if hi else 10, (0, 0), (0, 0), axis="Y")
    add_ico(bm, uvl, (0, 13.5, 1.2), 1.4, (3, 0), subdiv=1, scale=(0.95, 1.8, 0.7))
    wing = [(1.8, 4.2), (16.5, -4.6), (16.5, -7.2), (1.8, -4.2)]
    add_prism_xy(bm, uvl, wing, -0.25, 0.25, (1, 0), (1, 0))
    add_prism_xy(bm, uvl, [(-x, y) for x, y in reversed(wing)], -0.25, 0.25, (1, 0), (1, 0))
    stab = [(1.4, -12.5), (6.4, -16.2), (6.4, -17.8), (1.4, -15.6)]
    add_prism_xy(bm, uvl, stab, -0.15, 0.15, (1, 0), (1, 0))
    add_prism_xy(bm, uvl, [(-x, y) for x, y in reversed(stab)], -0.15, 0.15, (1, 0), (1, 0))
    add_prism_yz(bm, uvl, [(-11.0, 1.5), (-16.8, 1.5), (-17.8, 8.2), (-14.6, 8.2)], -0.22, 0.22, (2, 0), (2, 0))
    for sx in (-6.8, 6.8):
        add_cyl(bm, uvl, (sx, -1.8, -1.3), 1.15, 1.15, 4.6, 10, (3, 0), (3, 0), axis="Y")


def b_oil_tanker(bm, uvl, hi):
    # VLCC crude / LNG tanker pointing +Y
    pts = [(-6.4, -28.0), (6.4, -28.0), (6.8, 16.0), (4.2, 24.5), (0.0, 29.0), (-4.2, 24.5), (-6.8, 16.0)]
    add_prism_xy(bm, uvl, pts, 0.0, 2.2, (0, 0), (0, 0))
    add_prism_xy(bm, uvl, pts, 2.2, 5.6, (1, 0), (2, 0))
    add_box(bm, uvl, -5.0, 5.0, -25.5, -19.0, 5.6, 15.8, (3, 0))  # aft white bridge
    add_box(bm, uvl, -6.2, 6.2, -24.2, -21.2, 13.4, 14.8, (3, 0))
    add_cyl(bm, uvl, (0, -23.0, 15.8), 1.2, 1.0, 3.2, 8, (0, 0), (1, 0))
    for my in (-14.0, -6.0, 2.0, 10.0):
        add_cyl(bm, uvl, (0, my, 5.8), 2.4, 2.4, 2.2, 10 if hi else 8, (3, 0), (3, 0))
    add_box(bm, uvl, -0.5, 0.5, -18.5, 16.5, 5.6, 6.6, (3, 0))    # central deck pipeway


def b_naval_destroyer(bm, uvl, hi):
    # Stealth naval destroyer pointing +Y
    hull = [(-4.2, -25.0), (4.2, -25.0), (4.8, 8.0), (2.8, 20.0), (0.0, 26.5), (-2.8, 20.0), (-4.8, 8.0)]
    add_prism_xy(bm, uvl, hull, 0.0, 1.4, (1, 0), (1, 0))
    add_prism_xy(bm, uvl, hull, 1.4, 4.4, (0, 0), (1, 0))
    add_box(bm, uvl, -3.2, 3.2, -8.5, 5.5, 4.4, 10.6, (0, 0))     # stealth bridge
    add_box(bm, uvl, -1.8, 1.8, -1.5, 4.0, 10.6, 13.8, (1, 0))    # mast base
    add_cyl(bm, uvl, (0, 1.0, 13.8), 0.7, 0.25, 4.5, 6, (2, 0), (2, 0))
    add_box(bm, uvl, -1.5, 1.5, 12.0, 15.2, 4.4, 6.2, (2, 0))     # forward bow turret
    add_cyl(bm, uvl, (0, 15.2, 5.4), 0.22, 0.22, 4.2, 6, (2, 0), (2, 0), axis="Y")
    add_box(bm, uvl, -3.6, 3.6, -24.2, -14.5, 4.4, 4.7, {"+Z": (3, 0), "*": (1, 0)})  # aft helipad
    if hi:
        add_box(bm, uvl, -2.2, 2.2, 7.2, 10.8, 4.4, 5.1, (1, 0))  # VLS cells


def b_heavy_truck(bm, uvl, hi):
    # 18-wheeler logistics truck pointing +Y
    add_box(bm, uvl, -2.0, 2.0, 3.2, 7.4, 1.1, 4.6, {"+Y": (2, 0), "*": (0, 0)})  # orange cab
    add_box(bm, uvl, -2.1, 2.1, -9.2, 2.8, 1.3, 5.2, (1, 0))      # white cargo container
    add_box(bm, uvl, -1.8, 1.8, -9.0, 6.8, 0.7, 1.3, (2, 0))      # chassis beam
    for wy in (-7.2, -5.0, 0.6, 5.2):
        for sx in (-1.95, 1.95):
            add_cyl(bm, uvl, (sx - 0.25, wy, 0.85), 0.85, 0.85, 0.5, 10 if hi else 8, (3, 0), (3, 0), axis="X")


def b_deepsea_sub(bm, uvl, hi):
    # Research deep-ocean submersible pointing +Y
    add_cyl(bm, uvl, (0, -4.5, 0.0), 2.1, 2.1, 8.0, 12 if hi else 8, (0, 0), (0, 0), axis="Y")
    add_ico(bm, uvl, (0, 3.6, 0.0), 2.05, (1, 0), subdiv=2)        # cyan viewport sphere
    add_box(bm, uvl, -0.9, 0.9, -1.5, 1.8, 1.8, 3.6, (0, 0))      # sail
    add_box(bm, uvl, -2.6, 2.6, -5.0, -3.5, -0.4, 0.4, (3, 0))    # stabilizer wings
    for sx in (-1.6, 1.6):
        add_cyl(bm, uvl, (sx, -4.8, 0.0), 0.55, 0.55, 1.4, 8, (3, 0), (3, 0), axis="Y")
        add_ico(bm, uvl, (sx * 0.7, 4.2, -1.1), 0.36, (2, 0), subdiv=1)


def b_launch_rocket(bm, uvl, hi):
    # Multi-stage space rocket (+Z tower alignment)
    add_cyl(bm, uvl, (0, 0, 2.0), 2.2, 2.2, 22.0, 12 if hi else 8, (0, 0), (3, 0))
    add_cyl(bm, uvl, (0, 0, 24.0), 2.2, 0.0, 6.2, 12 if hi else 8, (1, 0), (1, 0))
    for sx in (-3.2, 3.2):
        add_cyl(bm, uvl, (sx, 0, 2.0), 1.1, 1.1, 14.0, 8, (0, 0), (3, 0))
        add_cyl(bm, uvl, (sx, 0, 16.0), 1.1, 0.0, 3.0, 8, (1, 0), (1, 0))
    add_cyl(bm, uvl, (0, 0, 2.0), 1.8, 0.3, -2.2, 10, (2, 0), (2, 0))


def b_rail_station(bm, uvl, hi):
    # Modern arched railway station
    add_box(bm, uvl, -22.0, 22.0, -14.0, 14.0, 0.0, 1.0, (0, 0))
    for y in (-4.5, 4.5):
        add_box(bm, uvl, -22.0, 22.0, y - 1.2, y + 1.2, 1.0, 1.25, (3, 0))
    add_prism_yz(bm, uvl, [(-11.0, 1.0), (11.0, 1.0), (9.0, 9.5), (0.0, 12.8), (-9.0, 9.5)], -14.0, 14.0, (1, 0), (0, 0))
    add_box(bm, uvl, -8.0, 8.0, 10.5, 13.5, 1.0, 8.5, {"+Y": (2, 0), "*": (0, 0)})
    if hi:
        add_cyl(bm, uvl, (0.0, 13.6, 10.0), 1.8, 1.8, 0.4, 16, (2, 0), (2, 0), axis="Y")


def b_drill_rig(bm, uvl, hi):
    # Deep borehole drilling rig + tower
    add_box(bm, uvl, -14.0, 14.0, -12.0, 12.0, 0.0, 1.8, (0, 0))
    add_cyl(bm, uvl, (0, 0, 1.8), 5.6, 1.6, 32.0, 4, (1, 0), (1, 0), angle0=math.pi / 4, angle1=math.pi / 4 + 2 * math.pi)
    add_cyl(bm, uvl, (0, 0, 0.0), 0.75, 0.75, 28.0, 8, (2, 0), (2, 0))
    add_box(bm, uvl, -11.5, -5.0, -9.0, -2.0, 1.8, 7.2, (3, 0))
    if hi:
        add_box(bm, uvl, 6.0, 12.0, 3.0, 10.0, 1.8, 5.8, (2, 0))


def b_nuclear_geothermal(bm, uvl, hi):
    # Twin cooling towers + turbine hall
    add_box(bm, uvl, -20.0, 20.0, -14.0, 14.0, 0.0, 1.0, (3, 0))
    for tx in (-9.5, 9.5):
        add_cyl(bm, uvl, (tx, -2.0, 1.0), 7.2, 4.6, 14.0, 14 if hi else 10, (0, 0), (0, 0))
        add_cyl(bm, uvl, (tx, -2.0, 15.0), 4.6, 5.6, 7.0, 14 if hi else 10, (0, 0), (3, 0))
        if hi:
            add_ico(bm, uvl, (tx, -2.0, 24.5), 3.6, (2, 0), subdiv=1, scale=(1.1, 1.1, 1.4))
    add_box(bm, uvl, -14.0, 14.0, 5.5, 13.0, 1.0, 9.8, (1, 0))


def _rigged_prop_export(root: Path, asset_id: str, category: str, bones_spec, part_builders,
                        clips_spec, pose_clip: str, pose_frame: int, manifest: list,
                        *, roughness=0.55, metallic=0.0, emissive=0.0, low_skip_parts=()):
    tex = root / "textures" / "blocky_kit" / f"{asset_id}.png"
    for hi in (True, False):
        reset_scene()
        mat = make_material(f"{asset_id}_mat", tex, roughness=roughness, metallic=metallic, emissive=emissive)
        parts = []
        for pname, group, fn in part_builders(hi):
            if not hi and pname in low_skip_parts:
                continue
            parts.append(_part(f"{asset_id}_{pname}", mat, fn, group))
        bpy.ops.object.select_all(action="DESELECT")
        for p in parts:
            p.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        if len(parts) > 1:
            bpy.ops.object.join()
        mesh_obj = bpy.context.view_layer.objects.active
        name = asset_id if hi else f"{asset_id}_lod_low"
        mesh_obj.name = name

        arm_data = bpy.data.armatures.new(f"{name}_rig")
        rig = bpy.data.objects.new(f"{name}_rig", arm_data)
        bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm_data.edit_bones
        for bname, head, tail, parent in bones_spec:
            b = eb.new(bname)
            b.head, b.tail = head, tail
            b.align_roll((0.0, 1.0, 0.0))
            if parent:
                b.parent = eb[parent]
        bpy.ops.object.mode_set(mode="OBJECT")

        mesh_obj.parent = rig
        mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
        mod.object = rig

        rig.animation_data_create()
        pbs = rig.pose.bones
        for pb in pbs:
            pb.rotation_mode = "XYZ"
        for cname, keys, linear in clips_spec:
            act = bpy.data.actions.new(cname)
            act.use_fake_user = True
            rig.animation_data.action = act
            for f, pose in keys:
                for pb in pbs:
                    pb.rotation_euler = (0.0, 0.0, 0.0)
                    pb.location = (0.0, 0.0, 0.0)
                    pb.scale = (1.0, 1.0, 1.0)
                for bn, val in pose.get("rot", {}).items():
                    pbs[bn].rotation_euler = val
                for bn, val in pose.get("loc", {}).items():
                    pbs[bn].location = val
                for bn, val in pose.get("scale", {}).items():
                    pbs[bn].scale = val
                for pb in pbs:
                    pb.keyframe_insert("rotation_euler", frame=f)
                    pb.keyframe_insert("location", frame=f)
                    pb.keyframe_insert("scale", frame=f)
            if linear and hasattr(act, "fcurves"):
                for fc in act.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
            track = rig.animation_data.nla_tracks.new()
            track.name = cname
            track.strips.new(cname, 1, act)
            track.mute = True
        rig.animation_data.action = None

        out = root / "models" / f"{name}.glb"
        export_glb([rig], out, animations="ACTIONS")
        if hi:
            (root / "source").mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str((root / "source" / f"{asset_id}.blend").resolve()))
            rig.animation_data.action = bpy.data.actions.get(pose_clip)
            render_previews([rig], root / "previews" / asset_id, pose_frame=pose_frame)
            x0, x1, y0, y1, z0, z1 = bbox([rig])
            manifest.append(dict(
                asset_id=asset_id, category=category, triangles=tri_count([rig]),
                dims=dict(length=round(y1 - y0, 2), width=round(x1 - x0, 2), height=round(z1 - z0, 2)),
                animations=[c[0] for c in clips_spec], kind="rigged",
            ))


def build_v2_animated_props(root: Path, only: set[str], manifest: list):
    # 1. Container Ship (float_bob)
    if not only or "container_ship" in only:
        def cs_parts(hi):
            def hull(bm, uvl):
                pts = [(-5.8, -28.0), (5.8, -28.0), (6.0, 14.0), (3.6, 23.0), (0.0, 28.0), (-3.6, 23.0), (-6.0, 14.0)]
                add_prism_xy(bm, uvl, pts, 0.0, 2.4, (0, 0), (0, 0))
                add_prism_xy(bm, uvl, pts, 2.4, 5.8, (1, 0), (3, 0))
                add_box(bm, uvl, -5.2, 5.2, -25.0, -18.5, 5.8, 15.2, {"+Y": (2, 0), "-Y": (2, 0), "+X": (2, 0), "-X": (2, 0), "*": (3, 0)})
                add_box(bm, uvl, -6.2, 6.2, -24.0, -21.0, 13.0, 14.5, (2, 0))   # bridge wings
                add_cyl(bm, uvl, (0, -22.5, 15.2), 1.3, 1.1, 3.6, 8, (0, 0), (1, 0))
                cols = [(0, 1), (1, 1), (2, 1), (3, 1)]
                k = 0
                for by in (-15.0, -8.4, -1.8, 4.8, 11.4):
                    for rx in (-3.6, 0.0, 3.6):
                        for tier in range(3 if hi else 2):
                            c = cols[(k + tier) % 4]
                            k += 1
                            z0 = 5.8 + tier * 2.5
                            add_box(bm, uvl, rx - 1.5, rx + 1.5, by - 2.8, by + 2.8, z0, z0 + 2.4, c)
            return [("hull", "root", hull)]
        cs_clips = [("float_bob", [
            (1, {"loc": {"root": (0, 0.0, 0)}, "rot": {"root": (0.022, 0.0, 0.032)}}),
            (31, {"loc": {"root": (0, 0.52, 0)}, "rot": {"root": (-0.022, 0.0, -0.032)}}),
            (61, {"loc": {"root": (0, 0.0, 0)}, "rot": {"root": (0.022, 0.0, 0.032)}}),
        ], False)]
        _rigged_prop_export(
            root, "vebay_veh_container_ship", "vehicle_container_ship",
            [("root", (0, 0, 0), (0, 0, 4.0), None)], cs_parts, cs_clips, "float_bob", 15, manifest,
            roughness=0.55,
        )

    # 2. Blocky Car / Rescue Truck (idle_bounce, drive_roll)
    if not only or "car_blocky" in only:
        def cb_parts(hi):
            def chassis(bm, uvl):
                add_box(bm, uvl, -1.18, 1.18, -2.6, 2.6, 0.42, 1.38,
                        {"+Y": (3, 0), "-Y": (0, 0), "+X": (0, 0), "-X": (0, 0), "+Z": (1, 0), "*": (0, 0)})
                add_box(bm, uvl, -1.08, 1.08, -1.4, 1.25, 1.38, 2.24,
                        {"+Y": (2, 0), "-Y": (2, 0), "+X": (1, 0), "-X": (1, 0), "+Z": (1, 0), "*": (1, 0)})
                add_box(bm, uvl, -0.58, 0.58, 0.15, 0.65, 2.24, 2.52, (0, 1))
            def wheels_f(bm, uvl):
                for sx in (-1.18, 1.18):
                    add_cyl(bm, uvl, (sx - 0.16, 1.5, 0.48), 0.48, 0.48, 0.32, 10 if hi else 8, (1, 1), (2, 1), axis="X")
            def wheels_r(bm, uvl):
                for sx in (-1.18, 1.18):
                    add_cyl(bm, uvl, (sx - 0.16, -1.5, 0.48), 0.48, 0.48, 0.32, 10 if hi else 8, (1, 1), (2, 1), axis="X")
            return [("chassis", "chassis", chassis), ("wheels_f", "wheels_f", wheels_f), ("wheels_r", "wheels_r", wheels_r)]
        cb_clips = [
            ("idle_bounce", [
                (1, {"loc": {"chassis": (0, 0.0, 0)}}),
                (21, {"loc": {"chassis": (0, 0.12, 0)}, "rot": {"chassis": (-0.03, 0, 0)}}),
                (41, {"loc": {"chassis": (0, 0.0, 0)}}),
            ], False),
            ("drive_roll", [
                (1, {"rot": {"wheels_f": (0.0, 0, 0), "wheels_r": (0.0, 0, 0)}, "loc": {"chassis": (0, 0.0, 0)}}),
                (11, {"rot": {"wheels_f": (-2 * math.pi / 3, 0, 0), "wheels_r": (-2 * math.pi / 3, 0, 0)}, "loc": {"chassis": (0, 0.05, 0)}}),
                (21, {"rot": {"wheels_f": (-4 * math.pi / 3, 0, 0), "wheels_r": (-4 * math.pi / 3, 0, 0)}, "loc": {"chassis": (0, 0.0, 0)}}),
                (31, {"rot": {"wheels_f": (-2 * math.pi, 0, 0), "wheels_r": (-2 * math.pi, 0, 0)}, "loc": {"chassis": (0, 0.04, 0)}}),
            ], True),
        ]
        _rigged_prop_export(
            root, "vebay_veh_car_blocky", "vehicle_car_blocky",
            [("chassis", (0, 0, 0.48), (0, 0, 2.0), None),
             ("wheels_f", (0, 1.5, 0.48), (0, 1.5, 1.2), "chassis"),
             ("wheels_r", (0, -1.5, 0.48), (0, -1.5, 1.2), "chassis")],
            cb_parts, cb_clips, "idle_bounce", 1, manifest, roughness=0.45,
        )

    # 3. Orbital Satellite (orbit_spin)
    if not only or "satellite" in only:
        def sat_parts(hi):
            def body(bm, uvl):
                add_cyl(bm, uvl, (0, -2.0, 2.8), 1.8, 1.8, 4.0, 8, (0, 0), (0, 0), axis="Y")
                add_cyl(bm, uvl, (0, 2.0, 2.8), 0.3, 2.4, 1.6, 12 if hi else 8, (2, 0), (2, 0), axis="Y")
                add_cyl(bm, uvl, (0, -2.1, 2.8), 0.9, 1.3, -1.2, 10, (3, 0), (3, 0), axis="Y")
                add_ico(bm, uvl, (0, 2.5, 2.8), 0.55, (0, 1), subdiv=1)
                add_box(bm, uvl, -12.0, -1.8, -0.15, 0.15, 2.65, 2.95, (3, 0))
                add_box(bm, uvl, 1.8, 12.0, -0.15, 0.15, 2.65, 2.95, (3, 0))
                for sx in (-1, 1):
                    add_box(bm, uvl, sx * 7.2 - 4.6, sx * 7.2 + 4.6, -2.2, 2.2, 2.75, 2.98, {"+Z": (1, 0), "-Z": (1, 0), "*": (3, 0)})
            return [("body", "root", body)]
        sat_clips = [("orbit_spin", [
            (1, {"rot": {"root": (0.08, 0.0, 0)}}),
            (31, {"rot": {"root": (0.04, 2 * math.pi / 3, 0.04)}}),
            (61, {"rot": {"root": (-0.06, 4 * math.pi / 3, -0.04)}}),
            (91, {"rot": {"root": (0.08, 2 * math.pi, 0)}}),
        ], True)]
        _rigged_prop_export(
            root, "vebay_space_satellite", "space_satellite",
            [("root", (0, 0, 0), (0, 0, 2.8), None)], sat_parts, sat_clips, "orbit_spin", 1, manifest,
            roughness=0.35, metallic=0.35, emissive=0.45,
        )

    # 4. Friendly Blue Whale (swim_glide)
    if not only or "blue_whale" in only:
        def wh_parts(hi):
            def body(bm, uvl):
                add_box(bm, uvl, -3.4, 3.4, -2.2, 10.6, 1.6, 5.4,
                        {"+Y": (2, 0), "-Y": (0, 0), "+X": (0, 0), "-X": (0, 0), "+Z": (0, 0), "-Z": (1, 0)})
                add_box(bm, uvl, -3.2, 3.2, -2.0, 10.2, 0.0, 1.6, (1, 0))
                for sx in (-1, 1):
                    add_prism_xy(bm, uvl, [(sx * 3.3, 4.8), (sx * 6.8, 1.2), (sx * 5.8, -0.2), (sx * 3.3, 1.8)][::sx],
                                 0.8, 1.5, (3, 0), (3, 0))
                    add_ico(bm, uvl, (sx * 3.45, 7.2, 3.4), 0.52, (3, 0), subdiv=1)
                if hi:
                    add_cyl(bm, uvl, (0, 4.2, 5.4), 0.4, 1.1, 1.4, 6, (0, 1), (0, 1))
            def tail_mid(bm, uvl):
                add_prism_xy(bm, uvl, [(-2.6, -2.2), (2.6, -2.2), (1.3, -8.2), (-1.3, -8.2)], 1.6, 4.2, (0, 0), (0, 0))
            def tail_fluke(bm, uvl):
                add_prism_xy(bm, uvl, [(-1.3, -8.0), (1.3, -8.0), (4.6, -12.0), (0.0, -10.8), (-4.6, -12.0)], 2.2, 2.9, (3, 0), (3, 0))
            return [("body", "body", body), ("tail_mid", "tail_mid", tail_mid), ("tail_fluke", "tail_fluke", tail_fluke)]
        wh_clips = [("swim_glide", [
            (1, {"loc": {"body": (0, 0.0, 0)}, "rot": {"tail_mid": (0.20, 0, 0), "tail_fluke": (0.14, 0, 0)}}),
            (13, {"loc": {"body": (0, 0.35, 0)}, "rot": {"tail_mid": (-0.02, 0, 0), "tail_fluke": (0.28, 0, 0)}}),
            (25, {"loc": {"body": (0, 0.0, 0)}, "rot": {"tail_mid": (-0.20, 0, 0), "tail_fluke": (-0.18, 0, 0)}}),
            (37, {"loc": {"body": (0, -0.25, 0)}, "rot": {"tail_mid": (0.04, 0, 0), "tail_fluke": (-0.28, 0, 0)}}),
            (49, {"loc": {"body": (0, 0.0, 0)}, "rot": {"tail_mid": (0.20, 0, 0), "tail_fluke": (0.14, 0, 0)}}),
        ], False)]
        _rigged_prop_export(
            root, "vebay_bio_blue_whale", "bio_blue_whale",
            [("body", (0, 2.0, 2.5), (0, 2.0, 4.5), None),
             ("tail_mid", (0, -2.0, 2.6), (0, -2.0, 4.0), "body"),
             ("tail_fluke", (0, -8.0, 2.6), (0, -8.0, 4.0), "tail_mid")],
            wh_parts, wh_clips, "swim_glide", 13, manifest, roughness=0.42,
        )

    # 5. Flat HUD Radar Ring (hud_rotate)
    if not only or "hud_ring" in only:
        def hr_parts(hi):
            def ring(bm, uvl):
                segs = 8 if hi else 5
                for q in range(4):
                    base = q * math.pi / 2.0
                    _add_ring_arc_xy(bm, uvl, 11.4, 14.0, base + 0.14, base + math.pi / 2.0 - 0.14, 0.08, 0.55, (0, 0), segs=segs)
                    _add_ring_arc_xy(bm, uvl, 12.6, 15.6, base - 0.08, base + 0.08, 0.10, 0.72, (1, 0), segs=2)
                    if hi:
                        _add_ring_arc_xy(bm, uvl, 8.2, 9.0, base + 0.25, base + math.pi / 2.0 - 0.25, 0.08, 0.36, (2, 0), segs=5)
            return [("ring", "root", ring)]
        hr_clips = [("hud_rotate", [
            (1, {"rot": {"root": (0, 0.0, 0)}}),
            (31, {"rot": {"root": (0, 2 * math.pi / 3, 0)}}),
            (61, {"rot": {"root": (0, 4 * math.pi / 3, 0)}}),
            (91, {"rot": {"root": (0, 2 * math.pi, 0)}}),
        ], True)]
        _rigged_prop_export(
            root, "vebay_fx_hud_ring", "fx_hud_ring",
            [("root", (0, 0, 0), (0, 0, 2.0), None)], hr_parts, hr_clips, "hud_rotate", 1, manifest,
            roughness=0.28, emissive=1.8,
        )

    # 6. Strategic Diagonal Red X Marker (pulse_pop - NOT a medical Red Cross)
    if not only or "red_cross" in only:
        def rx_parts(hi):
            def cross(bm, uvl):
                for theta in (math.pi / 4.0, -math.pi / 4.0):
                    _add_rot_box_xy(bm, uvl, 8.2, 1.55, theta, 0.25, 1.65, (1, 0))
                    _add_rot_box_xy(bm, uvl, 7.6, 1.15, theta, 0.45, 2.90, (0, 0))
            return [("cross", "root", cross)]
        rx_clips = [("pulse_pop", [
            (1, {"loc": {"root": (0, 0.0, 0)}, "scale": {"root": (0.94, 0.94, 0.94)}}),
            (16, {"loc": {"root": (0, 0.8, 0)}, "scale": {"root": (1.12, 1.12, 1.12)}}),
            (31, {"loc": {"root": (0, 0.15, 0)}, "scale": {"root": (0.96, 0.96, 0.96)}}),
            (41, {"loc": {"root": (0, 0.0, 0)}, "scale": {"root": (0.94, 0.94, 0.94)}}),
        ], False)]
        _rigged_prop_export(
            root, "vebay_fx_red_cross", "fx_red_cross",
            [("root", (0, 0, 0), (0, 0, 2.0), None)], rx_parts, rx_clips, "pulse_pop", 16, manifest,
            roughness=0.32, emissive=1.5,
        )


# ======================================================================= export / preview
def export_glb(objs, dst: Path, *, animations: str | None = None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        for ch in o.children_recursive:
            ch.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    dst.parent.mkdir(parents=True, exist_ok=True)
    kw = dict(filepath=str(dst.resolve()), export_format="GLB", export_yup=True, export_apply=False,
              export_materials="EXPORT", use_selection=True,
              export_copyright="VEBAY Original Procedural 3D Asset (CC0-1.0)")
    if animations:
        kw.update(export_animations=True, export_animation_mode=animations, export_skins=True)
    else:
        kw.update(export_animations=False)
    bpy.ops.export_scene.gltf(**kw)


def tri_count(objs) -> int:
    n = 0
    for o in objs:
        for ob in [o, *o.children_recursive]:
            if ob.type == "MESH":
                n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
    return n


def bbox(objs):
    import mathutils
    pts = []
    for o in objs:
        for ob in [o, *o.children_recursive]:
            if ob.type == "MESH":
                pts += [ob.matrix_world @ mathutils.Vector(c) for c in ob.bound_box]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def render_previews(objs, out_stem: Path, pose_frame: int | None = None):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.show_shadows = True
    sc.render.resolution_x = sc.render.resolution_y = 512
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("w")
    if pose_frame is not None:
        sc.frame_set(pose_frame)
    x0, x1, y0, y1, z0, z1 = bbox(objs)
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    rad = max(x1 - x0, y1 - y0, z1 - z0) * 0.5
    cam_data = bpy.data.cameras.new("pcam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("pcam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    import mathutils
    dist = rad * 3.0 + 0.5
    for k, (az, el) in enumerate(((35, 18), (125, 14), (215, 22), (305, 40))):
        a, e = math.radians(az), math.radians(el)
        cam.location = (cx + dist * math.cos(e) * math.sin(a), cy + dist * math.cos(e) * math.cos(a), cz + dist * math.sin(e))
        d = mathutils.Vector((cx, cy, cz)) - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        if pose_frame is not None:
            sc.frame_set(pose_frame)
        sc.render.filepath = str(out_stem) + f"_v{k}.png"
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ======================================================================= main
INFRA = {
    "tower": ("vebay_infra_apartment_tower", b_tower, "infra_apartment_tower", 0.0),
    "townhouses": ("vebay_infra_brick_townhouses", b_townhouses, "infra_townhouses", 0.0),
    "tunnel": ("vebay_infra_tunnel_portal", b_tunnel, "infra_tunnel_portal", 0.6),
    "bridge": ("vebay_infra_bridge_span", b_bridge, "infra_bridge", 0.0),
    "port_crane": ("vebay_infra_port_crane", b_port_crane, "infra_port", 0.0),
    "airport": ("vebay_infra_airport_tower", b_airport, "infra_airport", 0.0),
    "factory": ("vebay_infra_factory", b_factory, "infra_factory", 0.0),
    "pagoda": ("vebay_infra_pagoda", b_pagoda, "infra_pagoda", 0.0),
    "lighthouse": ("vebay_infra_lighthouse", b_lighthouse, "infra_lighthouse", 0.8),
    "hospital": ("vebay_infra_hospital", b_hospital, "infra_hospital", 0.0),
    "library": ("vebay_infra_library", b_library, "infra_library", 0.0),
    "military_base": ("vebay_infra_military_base", b_military_base, "infra_military_base", 0.0),
    "flagpole": ("vebay_infra_flagpole_vn", b_flagpole, "infra_flagpole", 0.0),
    "fighter": ("vebay_mil_fighter_jet", b_fighter, "military_fighter_jet", 0.0),
    "missile": ("vebay_mil_cruise_missile", b_missile, "military_cruise_missile", 0.0),
    "carrier": ("vebay_mil_aircraft_carrier", b_carrier, "military_aircraft_carrier", 0.0),
    "volcano": ("vebay_env_volcano_mountain", b_volcano, "env_volcano_mountain", 0.55),
    "trees": ("vebay_env_tree_cluster", b_tree_cluster, "env_tree_cluster", 0.0),
    "iceberg": ("vebay_env_iceberg", b_iceberg, "env_iceberg", 0.15),
    "pyramid": ("vebay_landmark_pyramid", b_pyramid, "landmark_pyramid", 0.0),
    "hydro_dam": ("vebay_infra_hydro_dam", b_hydro_dam, "infra_hydro_dam", 0.1),
    "highspeed_train": ("vebay_veh_highspeed_train", b_highspeed_train, "vehicle_highspeed_train", 0.1),
    "passenger_airliner": ("vebay_veh_passenger_airliner", b_passenger_airliner, "vehicle_passenger_airliner", 0.0),
    "oil_tanker": ("vebay_veh_oil_tanker", b_oil_tanker, "vehicle_oil_tanker", 0.0),
    "naval_destroyer": ("vebay_mil_naval_destroyer", b_naval_destroyer, "military_naval_destroyer", 0.0),
    "heavy_truck": ("vebay_veh_heavy_truck", b_heavy_truck, "vehicle_heavy_truck", 0.05),
    "deepsea_sub": ("vebay_veh_deepsea_sub", b_deepsea_sub, "vehicle_deepsea_sub", 0.45),
    "launch_rocket": ("vebay_space_launch_rocket", b_launch_rocket, "space_launch_rocket", 0.55),
    "rail_station": ("vebay_infra_rail_station", b_rail_station, "infra_rail_station", 0.05),
    "drill_rig": ("vebay_infra_drill_rig", b_drill_rig, "infra_drill_rig", 0.05),
    "nuclear_geothermal": ("vebay_infra_nuclear_geothermal", b_nuclear_geothermal, "infra_power_plant", 0.05),
}


def build_static(root: Path, key: str, manifest: list):
    asset_id, fn, category, emissive = INFRA[key]
    tex = root / "textures" / "blocky_kit" / f"{asset_id}.png"
    for lod, hi in (("hero", True), ("low", False)):
        reset_scene()
        mat = make_material(f"{asset_id}_mat", tex, roughness=0.7 if "infra" in asset_id else 0.42,
                            metallic=0.25 if "mil_" in asset_id else 0.0, emissive=emissive)
        bm, uvl = new_bm()
        fn(bm, uvl, hi)
        obj = bm_to_object(asset_id if hi else f"{asset_id}_lod_low", bm, mat)
        out = root / "models" / (f"{asset_id}.glb" if hi else f"{asset_id}_lod_low.glb")
        export_glb([obj], out)
        if hi:
            (root / "source").mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str((root / "source" / f"{asset_id}.blend").resolve()))
            render_previews([obj], root / "previews" / asset_id)
            x0, x1, y0, y1, z0, z1 = bbox([obj])
            manifest.append(dict(asset_id=asset_id, category=category, triangles=tri_count([obj]),
                                 dims=dict(length=round(y1 - y0, 2), width=round(x1 - x0, 2), height=round(z1 - z0, 2)),
                                 animations=[], kind="static"))


def build_wind_turbine(root: Path, manifest: list):
    asset_id = "vebay_infra_wind_turbine"
    tex = root / "textures" / "blocky_kit" / f"{asset_id}.png"
    for hi in (True, False):
        reset_scene()
        mat = make_material(f"{asset_id}_mat", tex, roughness=0.5)
        bm, uvl = new_bm()
        b_wind_turbine_static(bm, uvl, hi)
        base = bm_to_object(asset_id if hi else f"{asset_id}_lod_low", bm, mat)
        bm, uvl = new_bm()
        b_wind_rotor(bm, uvl, hi)
        rotor = bm_to_object(f"{base.name}_rotor", bm, mat)
        # pivot rotor at hub
        import mathutils
        hub = mathutils.Vector((0.0, 3.0, 81.0))
        rotor.data.transform(mathutils.Matrix.Translation(-hub))
        rotor.location = hub
        rotor.parent = base
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = 1, 61
        rotor.rotation_mode = "XYZ"
        rotor.rotation_euler = (0, 0, 0)
        rotor.keyframe_insert("rotation_euler", frame=1)
        rotor.rotation_euler = (0, 2 * math.pi, 0)
        rotor.keyframe_insert("rotation_euler", frame=61)
        for fc in rotor.animation_data.action.fcurves if hasattr(rotor.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        out = root / "models" / (f"{asset_id}.glb" if hi else f"{asset_id}_lod_low.glb")
        export_glb([base], out, animations="SCENE")
        if hi:
            bpy.ops.wm.save_as_mainfile(filepath=str((root / "source" / f"{asset_id}.blend").resolve()))
            render_previews([base], root / "previews" / asset_id, pose_frame=10)
            x0, x1, y0, y1, z0, z1 = bbox([base])
            manifest.append(dict(asset_id=asset_id, category="infra_wind_turbine", triangles=tri_count([base]),
                                 dims=dict(length=round(y1 - y0, 2), width=round(x1 - x0, 2), height=round(z1 - z0, 2)),
                                 animations=["rotor_spin"], kind="animated"))


def build_explosion(root: Path, manifest: list):
    asset_id = "vebay_fx_explosion_fireball"
    tex = root / "textures" / "blocky_kit" / f"{asset_id}.png"
    import random
    for hi in (True, False):
        reset_scene()
        mat_fire = make_material(f"{asset_id}_fire", tex, roughness=0.9, emissive=2.2)
        mat_smoke = make_material(f"{asset_id}_smoke", tex, roughness=1.0, emissive=0.0)
        root_obj = bpy.data.objects.new(asset_id if hi else f"{asset_id}_lod_low", None)
        bpy.context.scene.collection.objects.link(root_obj)
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = 1, 46
        rnd = random.Random(7)
        n = 14 if hi else 7
        for i in range(n):
            kind = "core" if i < 3 else ("flame" if i < n - 4 else "smoke")
            cell = {"core": (0, 0), "flame": (1, 0) if i % 2 else (2, 0), "smoke": (3, 0)}[kind]
            r = {"core": 6.0, "flame": 7.5, "smoke": 9.0}[kind]
            bm, uvl = new_bm()
            add_ico(bm, uvl, (0, 0, 0), r, cell, subdiv=2)
            o = bm_to_object(f"{root_obj.name}_p{i}", bm, mat_smoke if kind == "smoke" else mat_fire)
            o.parent = root_obj
            ang = rnd.uniform(0, 2 * math.pi)
            spread = {"core": 2.0, "flame": 9.0, "smoke": 7.0}[kind]
            end = (spread * math.cos(ang), spread * math.sin(ang),
                   {"core": 8.0, "flame": rnd.uniform(8, 16), "smoke": rnd.uniform(22, 30)}[kind])
            start_f = 1 + (0 if kind != "smoke" else 6)
            o.location = (0, 0, 3.0)
            o.scale = (0.05, 0.05, 0.05)
            o.keyframe_insert("location", frame=start_f)
            o.keyframe_insert("scale", frame=start_f)
            o.location = end
            s = {"core": 1.0, "flame": rnd.uniform(0.8, 1.15), "smoke": rnd.uniform(1.1, 1.5)}[kind]
            o.scale = (s, s, s)
            o.keyframe_insert("location", frame=start_f + (12 if kind != "smoke" else 22))
            o.keyframe_insert("scale", frame=start_f + (12 if kind != "smoke" else 22))
            if kind != "smoke":
                o.scale = (0.05, 0.05, 0.05)
                o.keyframe_insert("scale", frame=44 if kind == "flame" else 32)
            else:
                o.location = (end[0], end[1], end[2] + 10)
                o.keyframe_insert("location", frame=46)
        out = root / "models" / (f"{asset_id}.glb" if hi else f"{asset_id}_lod_low.glb")
        export_glb([root_obj], out, animations="SCENE")
        if hi:
            bpy.ops.wm.save_as_mainfile(filepath=str((root / "source" / f"{asset_id}.blend").resolve()))
            render_previews([root_obj], root / "previews" / asset_id, pose_frame=14)
            manifest.append(dict(asset_id=asset_id, category="fx_explosion", triangles=tri_count([root_obj]),
                                 dims=dict(length=34.0, width=34.0, height=42.0), animations=["burst"], kind="animated"))


def build_map_pin(root: Path, manifest: list):
    asset_id = "vebay_fx_map_pin_star"
    tex = root / "textures" / "blocky_kit" / f"{asset_id}.png"
    for hi in (True, False):
        reset_scene()
        mat = make_material(f"{asset_id}_mat", tex, roughness=0.3, emissive=1.6)
        bm, uvl = new_bm()
        b_map_pin(bm, uvl, hi)
        o = bm_to_object(asset_id if hi else f"{asset_id}_lod_low", bm, mat)
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = 1, 61
        o.rotation_mode = "XYZ"
        for f, z, rz in ((1, 0.0, 0.0), (31, 1.2, math.pi), (61, 0.0, 2 * math.pi)):
            o.location = (0, 0, z)
            o.rotation_euler = (0, 0, rz)
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
        out = root / "models" / (f"{asset_id}.glb" if hi else f"{asset_id}_lod_low.glb")
        export_glb([o], out, animations="SCENE")
        if hi:
            bpy.ops.wm.save_as_mainfile(filepath=str((root / "source" / f"{asset_id}.blend").resolve()))
            render_previews([o], root / "previews" / asset_id, pose_frame=1)
            manifest.append(dict(asset_id=asset_id, category="fx_map_pin", triangles=tri_count([o]),
                                 dims=dict(length=4.4, width=4.4, height=8.6), animations=["bob_spin"], kind="animated"))


def main():
    argv = sys.argv
    raw = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets-root", default="assets/3d")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args(raw)
    root = Path(args.assets_root).resolve()
    only = set(args.only or [])
    manifest: list[dict] = []
    for key in INFRA:
        if not only or key in only:
            build_static(root, key, manifest)
    if not only or "wind_turbine" in only:
        build_wind_turbine(root, manifest)
    if not only or "explosion" in only:
        build_explosion(root, manifest)
    if not only or "map_pin" in only:
        build_map_pin(root, manifest)
    build_v2_animated_props(root, only, manifest)
    mpath = root / "blocky_kit_manifest.json"
    if not only:
        out_list = manifest
    else:
        prev = json.loads(mpath.read_text(encoding="utf-8")) if mpath.is_file() else []
        keep = {m["asset_id"]: m for m in prev if not str(m.get("asset_id", "")).startswith("vebay_char_blocky_")}
        for m in manifest:
            keep[m["asset_id"]] = m
        out_list = list(keep.values())
    mpath.write_text(json.dumps(out_list, indent=2), encoding="utf-8")
    print(f"BLOCKY_KIT_BUILT count={len(manifest)} manifest={mpath}")


if __name__ == "__main__":
    main()
