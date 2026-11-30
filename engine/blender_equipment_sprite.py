"""Render reusable transparent 3D equipment sprites with Blender.

This file is executed by Blender, not imported by the production compositor.
It deliberately creates equipment only: no terrain, buildings, people or map
geometry.  Models face +X so the 2D map compositor can rotate them along a
geographic route.
"""
from __future__ import annotations

import argparse
import math
import sys

import bpy
from mathutils import Vector


def _material(name: str, color: tuple[float, float, float, float], metallic=.15, roughness=.48):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material


def _cube(name, location, scale, material, bevel=.08):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("edge_softening", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    obj.data.materials.append(material)
    return obj


def _cylinder(name, location, radius, depth, material, rotation=(0, 0, 0), vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                       location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    modifier = obj.modifiers.new("edge_softening", "BEVEL")
    modifier.width = min(radius, depth) * .08
    modifier.segments = 2
    return obj


def _tank(body, dark, accent):
    _cube("lower_hull", (0, 0, .38), (1.8, .9, .32), body, .14)
    _cube("upper_hull", (.05, 0, .77), (1.32, .72, .28), body, .12)
    for y in (-1.0, 1.0):
        _cube("track", (-.05, y, .3), (1.75, .23, .28), dark, .13)
        for x in (-1.25, -.62, 0, .62, 1.25):
            _cylinder("road_wheel", (x, y * 1.02, .28), .22, .12, accent,
                      rotation=(math.pi / 2, 0, 0), vertices=24)
    _cylinder("turret", (.25, 0, 1.12), .62, .38, body, vertices=40)
    _cylinder("cupola", (.18, 0, 1.42), .22, .16, dark, vertices=32)
    _cylinder("main_gun", (1.42, 0, 1.2), .085, 2.35, dark,
              rotation=(0, math.pi / 2, 0), vertices=20)
    _cube("mantlet", (.72, 0, 1.18), (.18, .32, .24), dark, .07)
    for y in (-.48, .48):
        _cube("deck_detail", (-.72, y, 1.04), (.32, .12, .08), accent, .03)


def _aircraft(body, dark, accent):
    _cylinder("fuselage", (0, 0, .75), .34, 4.8, body,
              rotation=(0, math.pi / 2, 0), vertices=48)
    _cylinder("nose", (2.5, 0, .75), .27, .55, dark,
              rotation=(0, math.pi / 2, 0), vertices=40)
    wing = [(.85, 0, .76), (-.48, 0, .76), (-.95, 2.18, .72), (-.38, 2.25, .72),
            (.85, 0, .76), (-.38, -2.25, .72), (-.95, -2.18, .72), (-.48, 0, .76)]
    mesh = bpy.data.meshes.new("wing_mesh")
    mesh.from_pydata(wing, [], [[0, 1, 2, 3], [4, 5, 6, 7]])
    obj = bpy.data.objects.new("main_wings", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(body)
    solidify = obj.modifiers.new("wing_thickness", "SOLIDIFY")
    solidify.thickness = .12
    _cube("tailplane", (-1.75, 0, .83), (.55, 1.05, .07), body, .08)
    _cube("vertical_tail", (-1.75, 0, 1.28), (.55, .08, .55), accent, .08)
    _cube("canopy", (.45, 0, 1.02), (.58, .25, .18), dark, .18)
    for y in (-1.28, 1.28):
        _cylinder("engine", (.15, y, .72), .25, .78, dark,
                  rotation=(0, math.pi / 2, 0), vertices=32)
        _cube("engine_pylon", (.12, y, .85), (.32, .12, .12), accent, .05)


def _ship(body, dark, accent):
    verts = [(2.8, 0, .25), (1.65, -1.0, .25), (-2.2, -.82, .25), (-2.75, -.48, .25),
             (-2.75, .48, .25), (-2.2, .82, .25), (1.65, 1.0, .25),
             (2.5, 0, .72), (1.4, -.78, .72), (-2.25, -.62, .72),
             (-2.25, .62, .72), (1.4, .78, .72)]
    faces = [(0, 1, 2, 3, 4, 5, 6), (7, 8, 9, 10, 11),
             (0, 1, 8, 7), (1, 2, 9, 8), (2, 3, 4, 5, 10, 9),
             (5, 6, 11, 10), (6, 0, 7, 11)]
    mesh = bpy.data.meshes.new("hull_mesh")
    mesh.from_pydata(verts, [], faces)
    hull = bpy.data.objects.new("hull", mesh)
    bpy.context.collection.objects.link(hull)
    hull.data.materials.append(body)
    bevel = hull.modifiers.new("hull_edges", "BEVEL")
    bevel.width = .12
    bevel.segments = 3
    _cube("deck", (-.15, 0, .79), (1.75, .63, .10), accent, .08)
    _cube("bridge", (-.35, 0, 1.15), (.65, .5, .35), body, .09)
    _cube("bridge_top", (-.25, 0, 1.48), (.36, .34, .12), dark, .05)
    _cylinder("mast", (-.35, 0, 1.95), .045, 1.0, dark, vertices=16)
    for x in (.85, 1.55, -1.45):
        _cylinder("turret", (x, 0, 1.03), .28, .18, body, vertices=28)
        _cylinder("gun", (x + .38, 0, 1.12), .045, .72, dark,
                  rotation=(0, math.pi / 2, 0), vertices=16)
    for y in (-.48, .48):
        _cube("rail_detail", (-.15, y, 1.0), (1.3, .035, .06), dark, .02)


def _look_at(obj, point=(0, 0, .55)):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("tank", "aircraft", "ship"), required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--size", type=int, default=768)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = _material("paint", (.055, .11, .06, 1), .28, .42)
    dark = _material("dark_metal", (.025, .045, .045, 1), .65, .28)
    accent = _material("edge_detail", (.18, .25, .14, 1), .22, .38)
    {"tank": _tank, "aircraft": _aircraft, "ship": _ship}[args.kind](body, dark, accent)

    bpy.ops.object.light_add(type="AREA", location=(4.5, -5.5, 8.5))
    bpy.context.object.data.energy = 1050
    bpy.context.object.data.shape = "DISK"
    bpy.context.object.data.size = 5.5
    _look_at(bpy.context.object)
    bpy.ops.object.light_add(type="AREA", location=(-4, 4, 5))
    bpy.context.object.data.energy = 650
    bpy.context.object.data.size = 4.0
    _look_at(bpy.context.object)
    bpy.ops.object.light_add(type="AREA", location=(-3, -4, 2.5))
    bpy.context.object.data.energy = 500
    bpy.context.object.data.color = (.35, .55, 1.0)
    bpy.context.object.data.size = 3.0
    _look_at(bpy.context.object)

    # A near-top-down orthographic camera keeps baked perspective subtle, so
    # rotating the sprite along a map route does not appear to tip the model.
    bpy.ops.object.camera_add(location=(0, -1.8, 14.0))
    camera = bpy.context.object
    _look_at(camera)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = {"tank": 5.8, "aircraft": 6.7, "ship": 7.0}[args.kind]
    bpy.context.scene.camera = camera
    scene = bpy.context.scene
    # Blender 5.3 exposes the Eevee engine as BLENDER_EEVEE again.
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = args.size
    scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.filepath = args.output
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_percentage = 100
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
