"""Blender scene registry driven entirely by episode_timeline.json parameters."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from character_interaction import event_frame
from map_geometry import point_on_polyline, route_reveal, validate_map_config
from quality_profiles import resolve_quality_profile
from scene_type_registry import resolve_scene_type


ACTORS_3D: dict = {}


def material(name: str, color: list[float], emission: float = 0,
             roughness: float = .72, metallic: float = 0, noise_scale: float = 0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Emission Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Emission Strength"].default_value = emission
    if noise_scale > 0:
        noise = mat.node_tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 4
        bump = mat.node_tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .09
        bump.inputs["Distance"].default_value = .025
        mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        mat.node_tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        # Subtle roughness variation for PBR realism.
        ramp = mat.node_tree.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.25
        ramp.inputs["From Max"].default_value = 0.75
        ramp.inputs["To Min"].default_value = max(0.08, roughness - 0.12)
        ramp.inputs["To Max"].default_value = min(0.98, roughness + 0.12)
        mat.node_tree.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
        mat.node_tree.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def cube(name: str, center: list[float], size: list[float], color: list[float],
         roughness: float = .7, metallic: float = 0, emission: float = 0) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material(name + "_mat", color, emission, roughness, metallic, 11))
    bevel = obj.modifiers.new("soft edges", "BEVEL")
    bevel.width = min(size) * .025
    bevel.segments = 3
    obj.modifiers.new("weighted normals", "WEIGHTED_NORMAL")
    return obj


def _register(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)


def _cylinder(name: str, center: list[float], radius: float, depth: float,
              color: list[float], collection: bpy.types.Collection,
              metallic: float = .2, emission: float = 0) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material(name + "_mat", color, emission, .38, metallic, 8))
    bpy.ops.object.shade_smooth()
    bevel = obj.modifiers.new("machined edge", "BEVEL")
    bevel.width = min(radius * .08, depth * .14)
    bevel.segments = 3
    obj.modifiers.new("weighted normals", "WEIGHTED_NORMAL")
    _register(obj, collection)
    return obj


def _prop(spec: dict, collection: bpy.types.Collection, index: int) -> bpy.types.Object:
    """Role-based mechanical assemblies; dimensions and colors stay episode data."""
    name = spec.get("id", f"prop_{index}")
    center = list(spec["center"])
    size = list(spec["size"])
    color = spec.get("color", [.2, .3, .4])
    model = spec.get("model", "block")
    metal = spec.get("metal_color", [.18, .24, .28])
    accent = spec.get("accent_color", [.12, .65, .72])
    if model in {"sphere", "ball"}:
        radius = max(.08, float(max(size[:3])))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=radius, location=center)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(material(name + "_mat", color, 0, .32, 0, 5))
        bpy.ops.object.shade_smooth()
        obj["ambient_roll"] = float(spec.get("roll_speed", .055))
        obj["ambient_rest_z"] = float(center[2])
        obj["contact_height"] = radius
        _register(obj, collection)
        return obj
    if model in {"lamp_post", "street_lamp"}:
        height = float(size[2]) if len(size) > 2 and float(size[2]) > 1 else 3.4
        x, y, z = center
        pole = _cylinder(name, [x, y, z + height * .5], .075, height, metal, collection, .72)
        _cylinder(name + " collar", [x, y, z + height * .9], .22, .12, metal, collection, .72)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.23,
                                             location=[x, y, z + height + .12])
        bulb = bpy.context.object
        bulb.name = name + " glow"
        bulb.data.materials.append(material(bulb.name + "_mat", accent, 2.4, .18))
        bpy.ops.object.shade_smooth()
        _register(bulb, collection)
        return pole
    if model == "push_button":
        radius = min(size[0], size[1]) * .43
        _cylinder(name + " bezel", [center[0], center[1], center[2] - size[2] * .48],
                  radius * 1.25, size[2] * .45, metal, collection, .8)
        obj = _cylinder(name, center, radius, size[2] * .68, color, collection,
                        .2, float(spec.get("emission", 0)))
        obj["contact_height"] = size[2] * .34
        obj["press_travel"] = float(spec.get("press_travel", .045))
        obj["rest_z"] = center[2]
        for side in (-1, 1):
            _cylinder(f"{name} fastener {side}",
                      [center[0] + side * radius * 1.07, center[1], center[2] - size[2] * .14],
                      radius * .09, size[2] * .12, metal, collection, .9)
        return obj
    obj = cube(name, center, size, color, float(spec.get("roughness", .5)),
               float(spec.get("metallic", .15)), float(spec.get("emission", 0)))
    _register(obj, collection)
    if model == "control_console":
        x, y, z = center
        sx, sy, sz = size
        _register(cube(name + " top plate", [x, y, z + sz * .52],
                       [sx * 1.07, sy * 1.08, sz * .09], metal, .28, .72), collection)
        _register(cube(name + " front inset", [x, y - sy * .505, z + sz * .13],
                       [sx * .76, sy * .025, sz * .48], metal, .33, .45), collection)
        for slot in range(6):
            _register(cube(f"{name} vent {slot}",
                           [x - sx * .27 + slot * sx * .11, y - sy * .524, z + sz * .02],
                           [sx * .055, sy * .012, sz * .21], [.018, .025, .03], .72), collection)
        for side in (-1, 1):
            for level in (-1, 1):
                _cylinder(f"{name} bolt {side} {level}",
                          [x + side * sx * .38, y - sy * .53, z + sz * (.12 + level * .17)],
                          sx * .024, sy * .018, [.43, .48, .5], collection, .9)
        for lamp in range(3):
            _cylinder(f"{name} status {lamp}",
                      [x + sx * (-.18 + lamp * .18), y - sy * .55, z + sz * .3],
                      sx * .035, sy * .025, accent, collection, .12, .65)
    elif model == "display":
        x, y, z = center
        sx, sy, sz = size
        _register(cube(name + " frame", [x, y + sy * .3, z],
                       [sx * 1.12, sy * .65, sz * 1.16], metal, .3, .75), collection)
        _register(cube(name + " glass", [x, y - sy * .2, z],
                       [sx * .94, sy * .25, sz * .91], color, .11, .08,
                       float(spec.get("emission", .25))), collection)
    elif model == "reactor":
        x, y, z = center
        sx, sy, sz = size
        for level in (-1, 1):
            _cylinder(f"{name} collar {level}", [x, y, z + level * sz * .42],
                      sx * .63, sz * .12, metal, collection, .75)
        for side in (-1, 1):
            _register(cube(f"{name} rail {side}", [x + side * sx * .48, y, z],
                           [sx * .10, sy * .12, sz * .9], metal, .35, .8), collection)
    return obj


def void_stage_explainer(config: dict, collection: bpy.types.Collection) -> None:
    palette = config.get("palette", {})
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=float(config.get("stage_radius", 2.8)), depth=.16)
    stage = bpy.context.object
    stage.name = "stage platform"
    bpy.ops.object.shade_smooth()
    stage.data.materials.append(material("stage surface", palette.get("stage", [.08, .13, .18])))
    _register(stage, collection)
    for index, prop in enumerate(config.get("props", [])):
        _prop(prop, collection, index)


def urban_street_parallax(config: dict, collection: bpy.types.Collection) -> None:
    palette = config.get("palette", {})
    ground = cube("street ground", [0, 0, -.2], [14, 24, .3], palette.get("ground", [.12, .14, .17]))
    _register(ground, collection)
    for index, item in enumerate(config.get("buildings", [])):
        obj = cube(item.get("id", f"building_{index}"), item["center"], item["size"],
                   item.get("color", [.20, .26, .32]))
        _register(obj, collection)
    for index, item in enumerate(config.get("props", [])):
        _prop(item, collection, index)


def stylized_hilly_street(config: dict, collection: bpy.types.Collection) -> None:
    """Reusable sloped street with layered architecture and foreground depth."""
    palette = config.get("palette", {})
    slope = math.radians(float(config.get("slope_degrees", 8)))
    ground = cube("sloped street", [0, 0, -.18], [12, 26, .32],
                  palette.get("ground", [.26, .23, .20]), .92)
    ground.rotation_euler[0] = slope
    _register(ground, collection)
    def street_z(y: float) -> float:
        return math.sin(slope) * y

    # Road construction detail gives tracking shots scale and speed cues.
    for index, y in enumerate(range(-11, 13, 2)):
        dash = cube(f"center line {index}", [0, y, street_z(y) + .012], [.10, 1.1, .018],
                    palette.get("road_marking", [.86, .72, .36]), .62)
        dash.rotation_euler[0] = slope
        _register(dash, collection)
    for index, y in enumerate(range(-10, 13, 2)):
        seam = cube(f"street seam {index}", [0, y, street_z(y) + .004], [8.3, .025, .012],
                    palette.get("street_seam", [.13, .14, .16]), .96)
        seam.rotation_euler[0] = slope
        _register(seam, collection)
    for side in (-1, 1):
        sidewalk = cube(f"sidewalk {side}", [side * 5.2, 0, .04], [2.0, 26, .34],
                        palette.get("sidewalk", [.48, .43, .36]), .88)
        sidewalk.rotation_euler[0] = slope
        _register(sidewalk, collection)
        curb = cube(f"curb {side}", [side * 4.25, 0, .18], [.22, 26, .34],
                    palette.get("curb", [.66, .58, .46]), .82)
        curb.rotation_euler[0] = slope
        _register(curb, collection)
    buildings = list(config.get("buildings") or [
        {"id": f"facade_{i}", "center": [(-1 if i % 2 == 0 else 1) * 7.0, -8 + i * 3.2, 2.5],
         "size": [3.2, 2.2, 5 + (i % 3)], "color": [.46 + .04 * (i % 2), .27 + .05 * (i % 3), .18]}
        for i in range(7)
    ])
    # Sparse AI layouts are enriched locally with secondary facades; supplied
    # hero buildings remain untouched.
    for i in range(len(buildings), 7):
        height = 4.8 + (i % 3) * 1.15
        buildings.append({"id": f"auto_secondary_facade_{i}",
                          "center": [(-1 if i % 2 == 0 else 1) * 8.0, -10 + i * 3.3, height * .5],
                          "size": [3.0, 2.5, height],
                          "color": [.39 + .05 * (i % 3), .28 + .035 * (i % 2), .20 + .025 * (i % 3)]})
    for index, item in enumerate(buildings):
        obj = cube(item.get("id", f"building_{index}"), item["center"], item["size"],
                   item.get("color", [.44, .31, .23]), .86)
        _register(obj, collection)
        center, size = item["center"], item["size"]
        facade_x = center[0] - math.copysign(size[0] * .505, center[0])
        inward = -1 if center[0] > 0 else 1
        floors = max(2, int(size[2] // 1.35))
        bays = max(2, int(size[1] // 1.25))
        for floor in range(1, floors):
            for bay in range(bays):
                wy = center[1] - size[1] * .38 + bay * (size[1] * .76 / max(1, bays - 1))
                wz = center[2] - size[2] * .5 + .8 + floor * 1.05
                window = cube(f"{obj.name} window {floor} {bay}", [facade_x, wy, wz],
                              [.06, min(.62, size[1] / (bays + 1)), .58],
                              palette.get("window", [.10, .30, .38]), .22, .08, .16)
                _register(window, collection)
                # Window sill and upper lintel create readable facade shadows.
                for dz in (-.34, .34):
                    trim = cube(f"{obj.name} trim {floor} {bay} {dz}",
                                [facade_x + inward * .035, wy, wz + dz],
                                [.10, min(.74, size[1] / bays), .055],
                                palette.get("facade_trim", [.78, .68, .54]), .76)
                    _register(trim, collection)
        base_z = center[2] - size[2] * .5
        door = cube(f"{obj.name} door", [facade_x + inward * .02, center[1], base_z + .92],
                    [.09, min(.9, size[1] * .35), 1.75], palette.get("door", [.20, .12, .08]), .48)
        _register(door, collection)
        awning = cube(f"{obj.name} awning", [facade_x + inward * .38, center[1], base_z + 2.0],
                      [.72, min(1.7, size[1] * .7), .12],
                      palette.get("awning", [.68, .16 + .07 * (index % 2), .12]), .66)
        awning.rotation_euler[1] = inward * math.radians(8)
        _register(awning, collection)
        # Reusable street-storytelling details: shop sign, balcony depth and
        # window boxes. They break up flat procedural facades in tracking shots.
        sign = cube(f"{obj.name} shop sign", [facade_x + inward * .10, center[1], base_z + 2.48],
                    [.12, min(1.35, size[1] * .58), .28],
                    palette.get("sign", [.10, .48, .46]), .42, .06, .18)
        _register(sign, collection)
        for balcony_floor in range(2, floors, 2):
            bz = base_z + .78 + balcony_floor * 1.05
            slab = cube(f"{obj.name} balcony {balcony_floor}",
                        [facade_x + inward * .32, center[1], bz - .30],
                        [.62, min(1.55, size[1] * .55), .10],
                        palette.get("balcony", [.31, .28, .25]), .82)
            _register(slab, collection)
            rail_x = facade_x + inward * .60
            rail_width = min(1.42, size[1] * .50)
            for dy in (-rail_width * .46, 0, rail_width * .46):
                post = cube(f"{obj.name} rail post {balcony_floor} {dy}",
                            [rail_x, center[1] + dy, bz], [.045, .045, .55],
                            palette.get("metal", [.11, .13, .14]), .38, .12)
                _register(post, collection)
            bar = cube(f"{obj.name} rail bar {balcony_floor}",
                       [rail_x, center[1], bz + .25], [.055, rail_width, .05],
                       palette.get("metal", [.11, .13, .14]), .38, .12)
            _register(bar, collection)
        roof = cube(f"{obj.name} roof trim", [center[0], center[1], center[2] + size[2] * .51],
                    [size[0] * 1.06, size[1] * 1.06, .16],
                    palette.get("roof", [.22, .12, .09]), .84)
        _register(roof, collection)
    for index, prop in enumerate(config.get("props", [])):
        _prop(prop, collection, index)
    for index, y in enumerate((-8, -2, 4, 9)):
        for side in (-1, 1):
            base = street_z(y)
            trunk = _cylinder(f"tree trunk {side} {index}", [side * 5.5, y, base + 1.0], .13, 2.0,
                              [.22, .12, .06], collection, 0)
            trunk.rotation_euler[0] = 0
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.9, location=[side * 5.5, y, base + 2.15])
            crown = bpy.context.object
            crown.name = f"tree crown {side} {index}"
            crown.data.materials.append(material(crown.name + "_mat", palette.get("foliage", [.14, .34, .16]), 0, .9))
            crown.scale = (1.0, .82, 1.18)
            _register(crown, collection)
    # Street furniture and foreground occluders add parallax at several depths.
    for index, y in enumerate((-6, 1, 7)):
        side = -1 if index % 2 == 0 else 1
        x, base = side * 4.9, street_z(y)
        _cylinder(f"lamp pole {index}", [x, y, base + 1.65], .06, 3.3,
                  palette.get("metal", [.12, .14, .15]), collection, .72)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=.18,
                                             location=[x, y, base + 3.4])
        lamp = bpy.context.object
        lamp.name = f"lamp glow {index}"
        lamp.data.materials.append(material(lamp.name + "_mat", [1.0, .72, .35], 1.6, .24))
        _register(lamp, collection)
        planter = cube(f"planter {index}", [side * 5.05, y + .7, base + .26], [.65, .8, .5],
                       palette.get("terracotta", [.48, .20, .11]), .88)
        _register(planter, collection)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=.46,
                                             location=[side * 5.05, y + .7, base + .78])
        shrub = bpy.context.object
        shrub.name = f"planter foliage {index}"
        shrub.data.materials.append(material(shrub.name + "_mat", palette.get("foliage", [.14, .34, .16]), 0, .94))
        _register(shrub, collection)
    for index, y in enumerate((-9, -3, 3, 9)):
        base = street_z(y)
        drain = cube(f"curb drain {index}", [4.12, y, base + .13], [.12, .55, .12],
                     palette.get("metal", [.12, .14, .15]), .38, .55)
        drain.rotation_euler[0] = slope
        _register(drain, collection)


def science_laboratory(config: dict, collection: bpy.types.Collection) -> None:
    """A room with physical depth and episode-specified interactive props."""
    palette = config.get("palette", {})
    width = float(config.get("room_width", 8))
    depth = float(config.get("room_depth", 9))
    height = float(config.get("wall_height", 4.5))
    structures = [
        ("floor", [0, 0, -.16], [width, depth, .3], palette.get("floor", [.08, .12, .15])),
        ("rear wall", [0, depth / 2, height / 2], [width, .2, height], palette.get("wall", [.12, .18, .22])),
        ("left wall", [-width / 2, 0, height / 2], [.18, depth, height], palette.get("wall", [.12, .18, .22])),
        ("ceiling beam", [0, depth / 2 - .5, height - .2], [width, .38, .4], palette.get("trim", [.09, .29, .34])),
    ]
    for name, center, size, color in structures:
        _register(cube(name, center, size, color, .84, .05), collection)
    for side in (-1, 1):
        x = side * (width / 2 - .55)
        _register(cube(f"structural column {side}", [x, depth / 2 - .3, height / 2],
                       [.35, .4, height], palette.get("trim", [.09, .29, .34]), .42, .3), collection)
        _register(cube(f"vertical light {side}", [x - side * .18, depth / 2 - .55, height / 2],
                       [.06, .08, height * .72], palette.get("accent", [.15, .7, .78]), .25, .1, 1.5), collection)
    for index in range(4):
        x = (index - 1.5) * width / 4
        _register(cube(f"rear panel {index}", [x, depth / 2 - .16, height * .62],
                       [width / 4 - .12, .1, height * .45], palette.get("panel", [.05, .11, .15]), .34, .2), collection)
    for index in range(1, 6):
        y = -depth / 2 + index * depth / 6
        _register(cube(f"floor seam {index}", [0, y, .002],
                       [width * .91, .018, .006], palette.get("trim", [.09, .29, .34]), .48, .55), collection)
    for side in (-1, 1):
        x = side * (width / 2 - .3)
        _register(cube(f"wall cable tray {side}", [x, 1.5, height * .43],
                       [.13, depth * .55, .15], palette.get("trim", [.09, .29, .34]), .42, .7), collection)
        for index in range(5):
            _cylinder(f"cable anchor {side} {index}",
                      [x - side * .12, -1.2 + index * .85, height * .43],
                      .045, .045, palette.get("accent", [.15, .7, .78]), collection, .25, .3)
    for index in range(3):
        _register(cube(f"ceiling fixture {index}",
                       [(index - 1) * width * .27, 1.4, height - .27],
                       [width * .16, .42, .055], palette.get("accent", [.15, .7, .78]), .3, .12, .55), collection)
    for index, prop in enumerate(config.get("props", [])):
        _prop(prop, collection, index)
    if config.get("foreground_rail", True):
        _register(cube("foreground rail", [0, -depth / 2 + .7, .25],
                       [width * .85, .22, .42], palette.get("trim", [.09, .29, .34]), .52, .2), collection)


def indoor_room(config: dict, collection: bpy.types.Collection) -> None:
    width = float(config.get("width", 8))
    depth = float(config.get("depth", 8))
    height = float(config.get("height", 4))
    palette = config.get("palette", {})
    for name, center, size, key in (
        ("floor", [0, 0, -.12], [width, depth, .24], "floor"),
        ("back wall", [0, depth / 2, height / 2], [width, .18, height], "wall"),
        ("side wall", [-width / 2, 0, height / 2], [.18, depth, height], "wall"),
    ):
        _register(cube(name, center, size, palette.get(key, [.24, .23, .20]), .85), collection)
    for index, item in enumerate(config.get("props", [])):
        _prop(item, collection, index)


def seoul_subway_shelter(config: dict, collection: bpy.types.Collection) -> None:
    """Reusable cinematic subway platform; Blender owns environment only.

    Characters are projected and composited later by STICKMAN_LIBRARY. This
    builder supplies depth, contact surfaces, props and practical light, but
    never creates a Blender character mesh.
    """
    subway = dict(config.get("subway") or {})
    palette = {
        "floor": [.115, .125, .13], "wall": [.19, .205, .21],
        "panel": [.105, .12, .13], "trim": [.33, .36, .37],
        "metal": [.10, .12, .13], "seat": [.10, .24, .34],
        "cool_light": [.68, .84, 1.0], "warning": [1.0, .055, .025],
        "tactile": [.78, .58, .12], "track": [.035, .045, .05],
        **dict(config.get("palette") or {}), **dict(subway.get("palette") or {}),
    }
    width = float(subway.get("width", 12.0))
    depth = float(subway.get("depth", 17.0))
    height = float(subway.get("height", 4.8))
    platform_right = float(subway.get("platform_right", 3.65))
    platform_left = -width / 2
    platform_width = platform_right - platform_left

    platform = cube("subway polished platform",
                    [(platform_left + platform_right) * .5, 0, -.10],
                    [platform_width, depth, .22], palette["floor"], .22, .08)
    _register(platform, collection)
    track_center = (platform_right + width / 2) * .5
    _register(cube("subway track bed", [track_center, 0, -.42],
                   [width / 2 - platform_right, depth, .35], palette["track"], .96), collection)
    for index, x in enumerate((track_center - .38, track_center + .38)):
        _register(cube(f"subway rail {index}", [x, 0, -.18], [.09, depth, .11],
                       [.30, .32, .33], .24, .86), collection)
    for index in range(14):
        y = -depth * .47 + index * depth / 13
        _register(cube(f"subway sleeper {index}", [track_center, y, -.32],
                       [1.72, .16, .10], [.13, .105, .08], .9), collection)

    _register(cube("subway back wall", [0, depth / 2, height / 2],
                   [width, .24, height], palette["wall"], .76), collection)
    _register(cube("subway left wall", [-width / 2, 0, height / 2],
                   [.22, depth, height], palette["wall"], .78), collection)
    _register(cube("subway ceiling", [0, 0, height],
                   [width, depth, .18], palette["panel"], .62, .08), collection)

    for index in range(7):
        x = -width * .42 + index * width * .14
        _register(cube(f"subway wall panel {index}", [x, depth / 2 - .15, 2.28],
                       [width * .125, .08, 2.45], palette["panel"], .48, .08), collection)
        _register(cube(f"subway panel trim {index}", [x + width * .069, depth / 2 - .20, 2.28],
                       [.035, .06, 2.42], palette["trim"], .36, .52), collection)
    _register(cube("subway route strip blue", [-1.35, depth / 2 - .27, 3.45],
                   [width * .52, .055, .17], [.05, .46, .75], .24, .18, .24), collection)
    _register(cube("subway route strip red", [3.05, depth / 2 - .27, 3.45],
                   [width * .18, .055, .17], [.82, .08, .045], .24, .18, .28), collection)
    _register(cube("subway exit lightbox", [-3.7, depth / 2 - .30, 3.86],
                   [1.45, .08, .46], [.12, .58, .34], .18, .12, .75), collection)

    for row, y in enumerate((-2.6, 2.3, 7.0)):
        for side, x in enumerate((-4.75, 4.35)):
            _register(cube(f"subway column {row} {side}", [x, y, height * .48],
                           [.48, .58, height * .96], palette["trim"], .56, .18), collection)
            _register(cube(f"subway column band {row} {side}", [x, y - .31, 1.18],
                           [.50, .035, .24], [.07, .42, .65], .32, .18, .22), collection)

    bench_y = float(subway.get("bench_y", 4.10))
    for slat in range(4):
        _register(cube(f"subway bench seat slat {slat}", [(slat - 1.5) * .72, bench_y, .55],
                       [.64, 1.02, .13], palette["seat"], .38, .34), collection)
        _register(cube(f"subway bench back slat {slat}", [(slat - 1.5) * .72, bench_y + .43, 1.12],
                       [.64, .13, .82], palette["seat"], .38, .34), collection)
    for x in (-1.0, 1.0):
        _register(cube(f"subway bench leg {x}", [x, bench_y, .27],
                       [.12, .58, .55], palette["metal"], .34, .68), collection)

    _register(cube("subway safety line", [platform_right - .40, 0, .025],
                   [.10, depth * .96, .035], palette["warning"], .35, .08, .2), collection)
    for index in range(24):
        y = -depth * .46 + index * depth * .92 / 23
        for row in range(2):
            _cylinder(f"subway tactile {index} {row}",
                      [platform_right - .72 - row * .19, y, .045], .043, .035,
                      palette["tactile"], collection, .05)

    for index, y in enumerate((-4.8, -.8, 3.2, 7.0)):
        _register(cube(f"subway ceiling light panel {index}", [0, y, height - .12],
                       [4.7, .42, .06], palette["cool_light"], .18, .05, 1.25), collection)
        bpy.ops.object.light_add(type="AREA", location=[0, y, height - .32])
        light = bpy.context.object
        light.name = f"subway ceiling practical {index}"
        light.data.energy = float(subway.get("ceiling_light_energy", 420))
        light.data.color = palette["cool_light"]
        light.data.shape = "RECTANGLE"
        light.data.size = 4.2
        light.data.size_y = .45
        _register(light, collection)

    props = list(config.get("props") or [])
    emergency_created = False
    for index, spec in enumerate(props):
        label = str(spec.get("name", "") or spec.get("id", "")).lower()
        if "emergency" not in label and "warning" not in label:
            _prop(spec, collection, index)
            continue
        center = list(spec.get("center", spec.get("position", [-1, 2.8, 2.8])))
        object_id = str(spec.get("id", f"emergency_{index}"))
        beacon = _cylinder(object_id, center, .22, .28, palette["warning"], collection, .16, 2.4)
        beacon["subway_warning_emission"] = 2.4
        beacon["contact_height"] = .16
        emergency_created = True
    if not emergency_created:
        beacon = _cylinder("subway emergency beacon", [-1.0, 3.0, 3.05], .22, .28,
                           palette["warning"], collection, .16, 2.4)
        beacon["subway_warning_emission"] = 2.4
    for index, x in enumerate((-3.0, 2.5)):
        bpy.ops.object.light_add(type="POINT", location=[x, 3.0, 3.25])
        warning_light = bpy.context.object
        warning_light.name = f"subway warning practical {index}"
        warning_light.data.energy = 520
        warning_light.data.color = palette["warning"]
        warning_light.data.shadow_soft_size = 1.25
        warning_light["subway_warning_energy"] = 520.0
        _register(warning_light, collection)


def historical_set(config: dict, collection: bpy.types.Collection) -> None:
    palette = config.get("palette", {})
    _register(cube("stone street", [0, 0, -.18], [13, 22, .36],
                   palette.get("stone", [.32, .28, .22]), .9), collection)
    for index, building in enumerate(config.get("buildings", [])):
        _register(cube(building.get("id", f"facade_{index}"), building["center"], building["size"],
                       building.get("color", [.46, .37, .26]), .88), collection)
    for index, pillar in enumerate(config.get("columns", [])):
        _register(cube(pillar.get("id", f"column_{index}"), pillar["center"], pillar["size"],
                       pillar.get("color", [.52, .45, .34]), .82), collection)


def historical_burning_city(config: dict, collection: bpy.types.Collection) -> None:
    """Reusable period-city street with configurable fire and smoke layers."""
    settings = dict(config.get("burning_city") or {})
    palette = {
        "street": [.16, .13, .105], "mortar": [.25, .20, .16],
        "timber": [.17, .075, .035], "roof": [.105, .045, .028],
        "window": [1.0, .21, .025], "fire_outer": [1.0, .12, .008],
        "fire_inner": [1.0, .63, .055], "smoke": [.055, .045, .042],
        **dict(config.get("palette") or {}), **dict(settings.get("palette") or {}),
    }
    width = float(settings.get("width", 13.0))
    depth = float(settings.get("depth", 22.0))
    _register(cube("period cobblestone street", [0, 1.5, -.18], [width, depth, .36],
                   palette["street"], .96), collection)
    for lane in range(9):
        x = -width * .42 + lane * width * .105
        _register(cube(f"cobble seam {lane}", [x, 1.5, .014], [.025, depth * .96, .018],
                       palette["mortar"], .92), collection)
    buildings = list(settings.get("buildings") or config.get("buildings") or [])
    if not buildings:
        buildings = [
            {"center": [-4.65, 3.2, 1.65], "size": [3.3, 4.3, 3.3]},
            {"center": [4.65, 4.4, 1.9], "size": [3.2, 4.1, 3.8]},
            {"center": [-4.7, 8.0, 2.0], "size": [3.1, 4.0, 4.0]},
            {"center": [4.7, 9.0, 1.55], "size": [3.0, 3.7, 3.1]},
        ]
    for index, spec in enumerate(buildings):
        center, size = list(spec["center"]), list(spec["size"])
        facade = cube(spec.get("id", f"period facade {index}"), center, size,
                      spec.get("color", palette["mortar"]), .91)
        _register(facade, collection)
        for beam in (-.32, .32):
            _register(cube(f"facade timber {index} {beam}",
                           [center[0] + beam * size[0], center[1] - size[1] * .505, center[2]],
                           [.11, .08, size[2] * .94], palette["timber"], .88), collection)
        roof = cube(f"period roof {index}",
                    [center[0], center[1], center[2] + size[2] * .55],
                    [size[0] * 1.12, size[1] * 1.08, .34], palette["roof"], .94)
        roof.rotation_euler[1] = math.radians(-7 if index % 2 else 7)
        _register(roof, collection)
        for row in range(2):
            for column in range(2):
                wx = center[0] + (column * 2 - 1) * size[0] * .22
                wz = center[2] + (row * 2 - 1) * size[2] * .22
                _register(cube(f"burning window {index} {row} {column}",
                               [wx, center[1] - size[1] * .51, wz],
                               [size[0] * .18, .035, size[2] * .19], palette["window"],
                               .24, .05, 2.3 if (index + row + column) % 3 == 0 else .18), collection)

    fire_points = list(settings.get("fires") or config.get("fires")
                       or [[-2.25, -.6, .05], [2.2, 1.5, .05], [-3.4, 6.8, .05]])
    for index, point in enumerate(fire_points):
        x, y, z = [float(value) for value in point]
        for layer, (radius, height, color, emission) in enumerate((
            (.42, 1.55, palette["fire_outer"], 3.4),
            (.24, 1.12, palette["fire_inner"], 5.2),
        )):
            bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=radius, radius2=.035,
                                            depth=height, location=[x, y, z + height * .5])
            flame = bpy.context.object
            flame.name = f"city flame {index} {layer}"
            flame.data.materials.append(material(flame.name + "_mat", color, emission, .22))
            flame["fire_base_scale"] = 1.0
            flame["fire_phase"] = index * 1.7 + layer * .8
            _register(flame, collection)
        bpy.ops.object.light_add(type="POINT", location=[x, y, z + 1.4])
        fire_light = bpy.context.object
        fire_light.name = f"city fire light {index}"
        fire_light.data.energy = float(settings.get("fire_energy", 760))
        fire_light.data.color = [1.0, .17, .025]
        fire_light.data.shadow_soft_size = 2.0
        fire_light["fire_light_energy"] = fire_light.data.energy
        fire_light["fire_phase"] = index * 1.7
        _register(fire_light, collection)
        for puff in range(4):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.58 + puff * .14,
                                                  location=[x + .10 * (-1) ** puff, y + .08 * puff,
                                                            1.65 + puff * .72])
            smoke = bpy.context.object
            smoke.name = f"city smoke {index} {puff}"
            smoke.scale = (1.0 + puff * .12, .72, 1.25)
            smoke.data.materials.append(material(smoke.name + "_mat", palette["smoke"], 0, .98))
            smoke["smoke_base_x"] = smoke.location.x
            smoke["smoke_base_z"] = smoke.location.z
            smoke["smoke_phase"] = index * 1.3 + puff * .7
            _register(smoke, collection)


def battlefield(config: dict, collection: bpy.types.Collection) -> None:
    palette = config.get("palette", {})
    _register(cube("terrain", [0, 0, -.22], [18, 26, .4],
                   palette.get("earth", [.24, .22, .17]), .96), collection)
    for index, barrier in enumerate(config.get("barriers", [])):
        _register(cube(barrier.get("id", f"barrier_{index}"), barrier["center"], barrier["size"],
                       barrier.get("color", [.32, .30, .23]), .9), collection)
    for index, prop in enumerate(config.get("props", [])):
        _register(cube(prop.get("id", f"prop_{index}"), prop["center"], prop["size"],
                       prop.get("color", [.29, .29, .25])), collection)


def space_station(config: dict, collection: bpy.types.Collection) -> None:
    palette = config.get("palette", {})
    width = float(config.get("width", 8))
    depth = float(config.get("depth", 11))
    _register(cube("station floor", [0, 0, -.15], [width, depth, .3],
                   palette.get("floor", [.06, .09, .14]), .4, .35), collection)
    for index in range(int(config.get("ribs", 4))):
        y = -depth / 2 + (index + 1) * depth / (int(config.get("ribs", 4)) + 1)
        for side in (-1, 1):
            _register(cube(f"rib_{index}_{side}", [side * (width / 2 - .25), y, 2],
                           [.35, .28, 4], palette.get("rib", [.13, .22, .3]), .45, .55), collection)
    _register(cube("bulkhead", [0, depth / 2, 2], [width, .2, 4],
                   palette.get("bulkhead", [.04, .12, .19]), .45, .4), collection)
    for index, prop in enumerate(config.get("props", [])):
        _prop(prop, collection, index)


def map_studio_stage(config: dict, collection: bpy.types.Collection) -> None:
    """Generic 3D studio behind a composited map; contains no geography."""
    palette = config.get("palette", {})
    width = float(config.get("width", 9))
    depth = float(config.get("depth", 12))
    height = float(config.get("height", 5.5))
    _register(cube("map studio floor", [0, 0, -.18], [width, depth, .36],
                   palette.get("floor", [.018, .032, .055]), .42, .28), collection)
    _register(cube("map studio back wall", [0, depth / 2, height / 2], [width, .25, height],
                   palette.get("wall", [.012, .022, .04]), .48, .18), collection)
    for side in (-1, 1):
        _register(cube(f"map studio light rail {side}", [side * width * .43, 1.1, height * .55],
                       [.08, depth * .62, .08], palette.get("accent", [.08, .5, .72]), .25, .4, .65), collection)
        _register(cube(f"map studio foreground plinth {side}",
                       [side * width * .47, -depth * .34, .5],
                       [.34, depth * .2, 1.0], palette.get("trim", [.03, .09, .14]), .38, .36), collection)
    for index in range(4):
        y = -depth * .32 + index * depth * .2
        _register(cube(f"map studio floor seam {index}", [0, y, .015],
                       [width * .92, .018, .012], palette.get("grid", [.05, .2, .3]), .28, .1, .2), collection)


def planetary_cutaway(config: dict, collection: bpy.types.Collection) -> None:
    layers = config.get("layers", [])
    if not layers:
        raise ValueError("planetary_cutaway requires scene.layers")
    radii = [float(layer["radius"]) for layer in layers]
    if radii != sorted(radii, reverse=True):
        raise ValueError("scene.layers radii must descend")
    outer = radii[0]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(outer, -outer, 0))
    wedge = bpy.context.object
    wedge.dimensions = (outer * 2, outer * 2, outer * 2.5)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    tunnel_radius = float(config.get("tunnel_radius", 0))
    tunnel = None
    if tunnel_radius > 0:
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=tunnel_radius, depth=outer * 2.5)
        tunnel = bpy.context.object
    for index, layer in enumerate(layers):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=float(layer["radius"]))
        obj = bpy.context.object
        obj.name = layer.get("id", f"layer_{index}")
        obj.data.materials.append(material(obj.name + "_mat", layer["color"],
                                           float(layer.get("emission", 0))))
        bpy.ops.object.shade_smooth()
        for cutter in (wedge, tunnel):
            if cutter is None:
                continue
            modifier = obj.modifiers.new("cut", "BOOLEAN")
            modifier.operation = "DIFFERENCE"
            modifier.solver = "EXACT"
            modifier.object = cutter
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        # Boolean faces can acquire an empty material slot; keep the layer's
        # own shader on all surfaces instead of Blender's default white.
        obj.data.materials.clear()
        obj.data.materials.append(bpy.data.materials[obj.name + "_mat"])
        for face in obj.data.polygons:
            face.material_index = 0
        _register(obj, collection)
    bpy.data.objects.remove(wedge, do_unlink=True)
    if tunnel is not None:
        bpy.data.objects.remove(tunnel, do_unlink=True)


def _prism_region(spec: dict, collection: bpy.types.Collection) -> bpy.types.Object:
    """Build an extruded map region without depending on GIS-specific code."""
    outline = [[float(point[0]), float(point[1])] for point in spec["polygon"]]
    elevation = float(spec.get("elevation", .38))
    base_z = float(spec.get("base_z", 0))
    count = len(outline)
    vertices = [(x, y, base_z) for x, y in outline] + [(x, y, base_z + elevation) for x, y in outline]
    faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    faces.extend((index, (index + 1) % count, (index + 1) % count + count, index + count)
                 for index in range(count))
    mesh = bpy.data.meshes.new(spec["id"] + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("region:" + spec["id"], mesh)
    collection.objects.link(obj)
    obj.data.materials.append(material(
        spec["id"] + "_mat", spec.get("color", [.22, .52, .32]),
        float(spec.get("emission", 0)), float(spec.get("roughness", .58)),
        float(spec.get("metallic", .04)), float(spec.get("noise_scale", 5)),
    ))
    bevel = obj.modifiers.new("coast bevel", "BEVEL")
    bevel.width = float(spec.get("bevel", min(.11, elevation * .18)))
    bevel.segments = 3
    obj.modifiers.new("weighted normals", "WEIGHTED_NORMAL")
    obj["map_base_z"] = 0.0
    obj["map_highlight_shot"] = str(spec.get("highlight_shot", ""))
    obj["map_highlight_lift"] = float(spec.get("highlight_lift", .16))
    obj["map_base_emission"] = float(spec.get("emission", 0))
    obj["map_highlight_emission"] = float(spec.get("highlight_emission", .36))
    coast_color = spec.get("outline_color", [min(1.0, channel * 1.32 + .08)
                                              for channel in spec.get("color", [.22, .52, .32])])
    coast = [[x, y, base_z + elevation + .018] for x, y in outline]
    _poly_curve("coast:" + spec["id"], coast, coast_color,
                float(spec.get("outline_width", .022)), collection, cyclic=True, emission=.16)
    return obj


def _poly_curve(name: str, points: list[list[float]], color: list[float], width: float,
                collection: bpy.types.Collection, cyclic: bool = False,
                emission: float = .2) -> bpy.types.Object:
    curve = bpy.data.curves.new(name + "_curve", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 2
    curve.bevel_depth = width
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for item, point in zip(spline.points, points):
        item.co = (*point, 1)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    obj.data.materials.append(material(name + "_mat", color, emission, .28, .05))
    return obj


def _map_label(spec: dict, collection: bpy.types.Collection, default_z: float) -> bpy.types.Object:
    data = bpy.data.curves.new(spec["id"] + "_font", "FONT")
    data.body = str(spec.get("text", spec["id"]))
    data.align_x = "CENTER"
    data.align_y = "CENTER"
    data.size = float(spec.get("size", .46))
    data.extrude = float(spec.get("extrude", .018))
    data.bevel_depth = float(spec.get("bevel", .008))
    position = list(spec.get("position", [0, 0, default_z]))
    if len(position) < 3:
        position.append(default_z)
    obj = bpy.data.objects.new("label:" + spec["id"], data)
    obj.location = position
    collection.objects.link(obj)
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    obj.data.materials.append(material(spec["id"] + "_label_mat",
                                       spec.get("color", [.94, .96, 1]),
                                       float(spec.get("emission", .28)), .34))
    obj["map_billboard"] = bool(spec.get("billboard", True))
    obj["map_visible_shots"] = json.dumps(spec.get("visible_shots", []))
    return obj


def geographic_map_3d(config: dict, collection: bpy.types.Collection) -> None:
    """Data-driven raised map, animated routes, markers and labels."""
    map_config = config.get("map", config)
    validate_map_config(map_config)
    size = map_config.get("size", [18, 24])
    width, depth = float(size[0]), float(size[1])
    base_depth = float(map_config.get("base_depth", .38))
    _register(cube("map:ocean_base", [0, 0, -base_depth * .5], [width, depth, base_depth],
                   map_config.get("base_color", [.035, .105, .18]), .32, .12,
                   float(map_config.get("base_emission", .025))), collection)
    border = float(map_config.get("border", .28))
    _register(cube("map:frame", [0, 0, -base_depth * .62],
                   [width + border * 2, depth + border * 2, base_depth * .36],
                   map_config.get("frame_color", [.025, .035, .055]), .32, .48), collection)

    grid = map_config.get("grid", {})
    if grid.get("enabled", True):
        spacing = max(.5, float(grid.get("spacing", 2)))
        z = float(grid.get("z", .025))
        color = grid.get("color", [.08, .32, .48])
        line_width = float(grid.get("width", .012))
        x = -width / 2
        while x <= width / 2 + .001:
            _poly_curve(f"map:grid_x_{x:.2f}", [[x, -depth / 2, z], [x, depth / 2, z]],
                        color, line_width, collection, emission=.08)
            x += spacing
        y = -depth / 2
        while y <= depth / 2 + .001:
            _poly_curve(f"map:grid_y_{y:.2f}", [[-width / 2, y, z], [width / 2, y, z]],
                        color, line_width, collection, emission=.08)
            y += spacing

    max_region_z = .4
    for region in map_config["regions"]:
        _prism_region(region, collection)
        max_region_z = max(max_region_z, float(region.get("base_z", 0)) + float(region.get("elevation", .38)))

    route_height = float(map_config.get("route_height", max_region_z + .15))
    for route in map_config.get("routes", []):
        points = [[float(point[0]), float(point[1]),
                   float(point[2]) if len(point) > 2 else route_height]
                  for point in route["points"]]
        route_runtime = {**route, "points": points}
        obj = _poly_curve("route:" + route["id"], points,
                          route.get("color", [1, .44, .08]), float(route.get("width", .07)),
                          collection, emission=float(route.get("emission", 1.4)))
        obj["map_route"] = json.dumps(route_runtime)
        obj.data.bevel_factor_end = 0.0 if route.get("reveal_shot") else 1.0
        if route.get("head", True):
            bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=float(route.get("head_radius", .14)),
                                            radius2=0, depth=float(route.get("head_length", .42)))
            head = bpy.context.object
            head.name = "route_head:" + route["id"]
            head.data.materials.append(material(head.name + "_mat", route.get("color", [1, .44, .08]), 1.8, .24))
            head["map_route_head"] = route["id"]
            _register(head, collection)

    for marker in map_config.get("markers", []):
        position = list(marker.get("position", [0, 0, route_height]))
        if len(position) < 3:
            position.append(route_height)
        color = marker.get("color", [1, .25, .12])
        radius = float(marker.get("radius", .17))
        _cylinder("marker_pole:" + marker["id"],
                  [position[0], position[1], position[2] + .22], radius * .24, .44,
                  color, collection, .1, 1.0)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius,
                                             location=[position[0], position[1], position[2] + .5])
        beacon = bpy.context.object
        beacon.name = "marker_beacon:" + marker["id"]
        beacon.data.materials.append(material(beacon.name + "_mat", color, 1.8, .22))
        beacon["map_pulse"] = float(marker.get("pulse", .12))
        _register(beacon, collection)
        ring_points = [[radius * 2.4 * math.cos(index * math.tau / 48),
                        radius * 2.4 * math.sin(index * math.tau / 48), 0]
                       for index in range(48)]
        ring = _poly_curve("marker_ring:" + marker["id"], ring_points, color, radius * .08,
                           collection, cyclic=True, emission=.9)
        ring.location = [position[0], position[1], position[2] + .035]
        ring["map_pulse"] = float(marker.get("pulse", .12))
        if marker.get("label"):
            label_offset = list(marker.get("label_offset", [0, -radius * 3.2, .08]))
            while len(label_offset) < 3:
                label_offset.append(0)
            _map_label({"id": marker["id"], "text": marker["label"],
                        "position": [position[0] + float(label_offset[0]),
                                     position[1] + float(label_offset[1]),
                                     position[2] + float(label_offset[2])],
                        "size": marker.get("label_size", .42),
                        "color": marker.get("label_color", [.95, .98, 1]),
                        "visible_shots": marker.get("label_visible_shots", [])},
                       collection, position[2] + .08)
    for label in map_config.get("labels", []):
        _map_label(label, collection, route_height + .04)


REGISTRY = {
    "void_stage_explainer": void_stage_explainer,
    "urban_street_parallax": urban_street_parallax,
    "stylized_hilly_street": stylized_hilly_street,
    "planetary_cutaway": planetary_cutaway,
    "science_laboratory": science_laboratory,
    "indoor_room": indoor_room,
    "historical_set": historical_set,
    "historical_burning_city": historical_burning_city,
    "battlefield": battlefield,
    "space_station": space_station,
    "map_studio_stage": map_studio_stage,
    "seoul_subway_shelter": seoul_subway_shelter,
}


def build(timeline: dict) -> tuple[bpy.types.Scene, dict[str, bpy.types.Collection]]:
    profile = resolve_quality_profile(timeline)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = int(profile["rendering"]["eevee_samples"])
    if hasattr(scene.eevee, "use_bloom"):
        scene.eevee.use_bloom = True
        scene.eevee.bloom_threshold = float(profile["material"]["emission_bloom_threshold"])
        scene.eevee.bloom_intensity = float(profile["material"]["emission_bloom_intensity"])
    scene.render.resolution_x = timeline["width"]
    scene.render.resolution_y = timeline["height"]
    scene.render.fps = timeline["fps"]
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = float(timeline.get("scene", {}).get("exposure", 0.0))
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    # Compositor Fog Glow for emissive screens, reactors & status lamps.
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.glare_type = "FOG_GLOW"
        glare.quality = "HIGH"
        glare.threshold = float(profile["material"]["emission_bloom_threshold"])
        glare.size = 7
        comp = tree.nodes.new("CompositorNodeComposite")
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except Exception:
        scene.use_nodes = False
    scene_config = timeline["scene"]
    world = bpy.data.worlds.new("episode world")
    world.use_nodes = True
    color = scene_config.get("world_color", [.01, .02, .04])
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (*color, 1)
    scene.world = world
    aliases = timeline.get("scene_type_aliases", {})
    for shot in timeline["shots"]:
        resolution = resolve_scene_type(shot.get("scene_type"), aliases)
        shot.setdefault("source_scene_type", resolution.source)
        shot.setdefault("scene_type_resolution", resolution.method)
        shot["scene_type"] = resolution.canonical
    collections = {}
    for kind in dict.fromkeys(shot["scene_type"] for shot in timeline["shots"]):
        if kind not in REGISTRY:
            raise ValueError(f"unsupported scene_type: {kind}")
        collection = bpy.data.collections.new(kind)
        scene.collection.children.link(collection)
        templates = scene_config.get("templates", {})
        template_config = templates.get(kind)
        if not isinstance(template_config, dict):
            if kind == scene_config.get("type"):
                template_config = scene_config
            else:
                # Shared camera/lighting remains available, but geometry from a
                # map or another family must never leak into this collection.
                blocked = {"type", "source_type", "map", "props", "buildings", "columns",
                           "barriers", "layers", "subway", "burning_city", "templates"}
                template_config = {key: value for key, value in scene_config.items() if key not in blocked}
        REGISTRY[kind](template_config, collection)
        collections[kind] = collection
    target = Vector(scene_config.get("camera", {}).get("target", [0, 0, 0]))
    lights = scene_config.get("lights") or [scene_config.get("light", {})]
    for index, light_config in enumerate(lights):
        light_type = str(light_config.get("type", "AREA")).upper()
        if light_type not in {"AREA", "SUN", "POINT", "SPOT"}:
            light_type = "AREA"
        bpy.ops.object.light_add(type=light_type, location=light_config.get("position", [2, -5, 7]))
        light = bpy.context.object
        light.name = light_config.get("id", f"area_light_{index}")
        if "energy" in light_config:
            light.data.energy = float(light_config["energy"])
        else:
            intensity = float(light_config.get("intensity", 1.0))
            light.data.energy = intensity if light_type == "SUN" else intensity * (520 if light_type == "POINT" else 760)
        light.data.color = light_config.get("color", [1, 1, 1])
        if light_type == "AREA":
            light.data.shape = "DISK"
            light.data.size = float(light_config.get("size", 6))
        if light_type == "SUN" and light_config.get("direction"):
            direction = Vector(light_config["direction"])
            light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        elif light_type != "POINT":
            aim = Vector(light_config.get("target", target))
            light.rotation_euler = (aim - light.location).to_track_quat("-Z", "Y").to_euler()
    if len(lights) == 1:
        # Automatic cool rim light for 3D silhouette separation.
        bpy.ops.object.light_add(type="AREA", location=[2.5, 3.8, 4.2])
        rim = bpy.context.object
        rim.name = "auto_rim_light"
        rim.data.energy = 320 * float(profile["lighting"]["rim_light_boost"])
        rim.data.color = [0.55, 0.85, 1.0]
        rim.data.shape = "DISK"
        rim.data.size = 4.0
        rim.rotation_euler = (target - rim.location).to_track_quat("-Z", "Y").to_euler()
    content_style = scene_config.get("content_style", {})
    if isinstance(content_style, dict) and str(content_style.get("tone", "")).lower() == "comedy":
        # Bright, warm key light keeps comedy readable on mobile while the cool
        # fill preserves 3D separation and avoids a flat viewport look.
        bpy.ops.object.light_add(type="AREA", location=[-3.8, -4.5, 6.8])
        comedy_key = bpy.context.object
        comedy_key.name = "auto_comedy_key"
        comedy_key.data.energy = 280
        comedy_key.data.color = [1.0, .72, .44]
        comedy_key.data.shape = "DISK"
        comedy_key.data.size = 5.5
        comedy_key.rotation_euler = (target + Vector((0, 0, 1.1)) - comedy_key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(location=scene_config.get("camera", {}).get("position", [0, -8, 3]))
    camera = bpy.context.object
    camera.name = "episode camera"
    camera.data.type = scene_config.get("camera", {}).get("projection", "ORTHO")
    camera.data.ortho_scale = float(scene_config.get("camera", {}).get("ortho_scale", 7))
    camera.data.lens = float(scene_config.get("camera", {}).get("lens", 35))
    scene.camera = camera
    ACTORS_3D.clear()
    render_mode = str(scene_config.get("character_render_mode", "STICKMAN_LIBRARY")).upper()
    if render_mode == "BLENDER_3D":
        raise ValueError("character_render_mode BLENDER_3D is disabled: use STICKMAN_LIBRARY; Blender renders scenes only")
    return scene, collections


def update_frame(scene: bpy.types.Scene, collections: dict, timeline: dict, frame: int) -> None:
    shot = next(shot for shot in timeline["shots"] if shot["start_frame"] <= frame < shot["end_frame"])
    t = (frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"])
    for kind, collection in collections.items():
        collection.hide_render = kind != shot["scene_type"]
    # Blender can otherwise apply collection visibility one evaluation late at
    # a cut, producing a blank first frame for the newly active scene.
    bpy.context.view_layer.update()
    config = {**timeline["scene"].get("camera", {}), **shot.get("camera", {})}
    origin = Vector(config.get("position", [0, -8, 3]))
    target = Vector(config.get("target", [0, 0, 0]))
    eased = t * t * (3 - 2 * t)
    if "end_position" in config:
        end_position = Vector(config["end_position"])
        origin = origin.lerp(end_position, eased)
    if "end_target" in config:
        target = target.lerp(Vector(config["end_target"]), eased)
    # Follow the actor's evaluated blocking, not just shot endpoints. This keeps
    # non-linear anticipation/impact beats inside frame without moving the 2D art
    # away from its projected 3D ground anchor.
    characters = shot.get("characters", [])
    if characters:
        actor_state = shot_actions(timeline, frame, characters[0])
        actor_world = actor_state.get("world")
        if actor_world is not None:
            actor_world = Vector(actor_world)
            tracking = max(0.0, min(1.0, float(config.get("actor_tracking", .88))))
            delta = Vector((actor_world.x - target.x, actor_world.y - target.y, 0)) * tracking
            origin += delta
            target += delta
    orbit = math.radians(float(config.get("orbit_degrees", 0))) * math.sin(t * math.pi)
    dolly = float(config.get("dolly", 0)) * eased
    distance = origin - target
    rotated = Vector((distance.x * math.cos(orbit) - distance.y * math.sin(orbit),
                      distance.x * math.sin(orbit) + distance.y * math.cos(orbit),
                      distance.z + .03 * math.sin(frame * .09)))
    camera = scene.camera
    camera.location = target + rotated * (1 - dolly)
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = str(config.get("projection", camera.data.type)).upper()
    start_scale = float(config.get("ortho_scale", 7))
    end_scale = float(config.get("end_ortho_scale", start_scale * (1 - float(config.get("zoom", 0)))))
    camera.data.ortho_scale = max(.05, start_scale + (end_scale - start_scale) * eased)
    camera.data.lens = float(config.get("lens", 35)) + (float(config.get("end_lens", config.get("lens", 35)))
                                                         - float(config.get("lens", 35))) * eased
    if config.get("roll_degrees"):
        camera.rotation_euler.rotate_axis("Z", math.radians(float(config["roll_degrees"])) * eased)

    # Map animation is driven by shot IDs, so routes can draw once and remain
    # visible across later shots without renderer code knowing any episode.
    shot_ids = [item["id"] for item in timeline["shots"]]
    route_progress: dict[str, float] = {}
    for collection in collections.values():
        for obj in collection.objects:
            if obj.type == "CURVE" and "map_route" in obj:
                route = json.loads(str(obj["map_route"]))
                progress = route_reveal(route, shot["id"], shot_ids, t)
                route_progress[str(route["id"])] = progress
                obj.data.bevel_factor_end = progress
                obj.hide_render = progress <= .001
            if obj.type == "MESH" and "map_highlight_shot" in obj:
                active = str(obj["map_highlight_shot"]) == shot["id"]
                phase = eased if active else 0.0
                obj.location.z = float(obj["map_base_z"]) + float(obj["map_highlight_lift"]) * phase
                if obj.data.materials:
                    node = obj.data.materials[0].node_tree.nodes.get("Principled BSDF")
                    if node:
                        node.inputs["Emission Strength"].default_value = (
                            float(obj["map_base_emission"])
                            + float(obj["map_highlight_emission"]) * phase
                        )
    for collection in collections.values():
        for obj in collection.objects:
            warning_wave = .45 + .55 * (.5 + .5 * math.sin(frame * .24))
            if obj.type == "MESH" and "fire_base_scale" in obj:
                phase = float(obj["fire_phase"])
                flicker = .88 + .18 * math.sin(frame * .31 + phase) + .06 * math.sin(frame * .73 + phase)
                obj.scale = (1.0 / max(.8, flicker), 1.0 / max(.8, flicker), max(.72, flicker))
                obj.rotation_euler.z = .08 * math.sin(frame * .17 + phase)
            if obj.type == "LIGHT" and "fire_light_energy" in obj:
                phase = float(obj["fire_phase"])
                obj.data.energy = float(obj["fire_light_energy"]) * (
                    .78 + .22 * (.5 + .5 * math.sin(frame * .29 + phase))
                )
            if obj.type == "MESH" and "smoke_base_z" in obj:
                phase = float(obj["smoke_phase"])
                obj.location.z = float(obj["smoke_base_z"]) + .16 * math.sin(frame * .035 + phase)
                obj.location.x = float(obj["smoke_base_x"]) + .14 * math.sin(frame * .021 + phase)
            if obj.type == "LIGHT" and "subway_warning_energy" in obj:
                obj.data.energy = float(obj["subway_warning_energy"]) * warning_wave
            if obj.type == "MESH" and "subway_warning_emission" in obj and obj.data.materials:
                node = obj.data.materials[0].node_tree.nodes.get("Principled BSDF")
                if node:
                    node.inputs["Emission Strength"].default_value = (
                        float(obj["subway_warning_emission"]) * warning_wave
                    )
            if obj.type == "MESH" and "map_route_head" in obj:
                route_id = str(obj["map_route_head"])
                route_obj = bpy.data.objects.get("route:" + route_id)
                progress = route_progress.get(route_id, 0.0)
                if route_obj is None:
                    raise ValueError(f"map route head references missing route: {route_id}")
                route = json.loads(str(route_obj["map_route"]))
                point, tangent = point_on_polyline(route["points"], max(.001, progress))
                obj.location = point
                obj.rotation_euler = Vector(tangent).to_track_quat("Z", "Y").to_euler()
                obj.hide_render = progress <= .015
            if "map_pulse" in obj:
                pulse = 1 + float(obj["map_pulse"]) * (.5 + .5 * math.sin(frame * .14))
                obj.scale = (pulse, pulse, pulse)
            if obj.type == "FONT" and bool(obj.get("map_billboard", False)):
                visible_shots = json.loads(str(obj.get("map_visible_shots", "[]")))
                obj.hide_render = bool(visible_shots) and shot["id"] not in visible_shots
                direction = camera.location - obj.location
                if direction.length > .001:
                    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    # Small motion remains even in an explanatory hold.
    for collection in collections.values():
        for obj in collection.objects:
            if obj.type == "MESH" and obj.name.startswith("prop_"):
                obj.rotation_euler.z = .015 * math.sin(frame * .04)
            if obj.type == "MESH" and "ambient_roll" in obj:
                obj.rotation_euler.x = float(obj["ambient_roll"]) * frame
                obj.location.z = float(obj["ambient_rest_z"]) + .018 * math.sin(frame * .13)
    for effect in timeline["scene"].get("effect_timeline", []):
        obj = bpy.data.objects.get(effect.get("object", ""))
        if obj is None or obj.type not in ("MESH", "LIGHT"):
            raise ValueError(f"effect references missing mesh or light: {effect.get('object')}")
        start = int(effect.get("start_frame", 0))
        end = max(start + 1, int(effect.get("end_frame", start + 1)))
        phase = max(0, min(1, (frame - start) / (end - start)))
        phase = phase * phase * (3 - 2 * phase)
        if "emission" in effect and obj.type == "MESH":
            material_node = obj.data.materials[0].node_tree.nodes.get("Principled BSDF")
            low, high = effect["emission"]
            material_node.inputs["Emission Strength"].default_value = low + (high - low) * phase
        if "energy" in effect and obj.type == "LIGHT":
            low, high = effect["energy"]
            obj.data.energy = low + (high - low) * phase
        if "lift" in effect and obj.type == "MESH":
            obj.location.z = float(effect.get("base_z", obj.location.z)) + float(effect["lift"]) * phase
    for obj in bpy.data.objects:
        if obj.type == "MESH" and "press_travel" in obj:
            obj.location.z = float(obj["rest_z"])
    for events in shot.get("actions", {}).values():
        for event in events:
            if event.get("interaction") != "press" or not event.get("target"):
                continue
            obj = bpy.data.objects.get(event["target"])
            if obj is None or "press_travel" not in obj:
                raise ValueError(f"press requires a push_button target: {event['target']}")
            onset = event_frame(shot["start_frame"], shot["end_frame"], event.get("at", 0))
            phase = max(0, min(1, (frame - onset) / 6))
            obj.location.z = min(obj.location.z,
                                 float(obj["rest_z"]) - float(obj["press_travel"]) * phase)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-frames", type=int, default=0, help="render only the first N frames for a smoke check")
    parser.add_argument("--sample-frames", default="", help="comma-separated diagnostic frame indices")
    args = parser.parse_args(argv)
    args.timeline, args.out = args.timeline.resolve(), args.out.resolve()
    timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    scene, collections = build(timeline)
    geometry = []
    for spec in timeline["scene"].get("props", []):
        name = spec.get("id", "")
        assembly = [obj for collection in collections.values() for obj in collection.objects
                    if obj.name == name or obj.name.startswith(name + " ")]
        missing_material = [obj.name for obj in assembly if obj.type == "MESH" and
                            (not obj.data.materials or not obj.data.materials[0].use_nodes)]
        model = spec.get("model", "block")
        primitive_hero = bool(spec.get("hero")) and (model == "block" or len(assembly) < 2)
        geometry.append({"id": name, "model": model, "hero": bool(spec.get("hero")),
                         "mesh_parts": len(assembly), "missing_material": missing_material,
                         "primitive_hero": primitive_hero})
    (args.out.parent.parent / "logs").mkdir(exist_ok=True)
    (args.out.parent.parent / "logs" / "geometry_audit.json").write_text(
        json.dumps({"props": geometry}, indent=2), encoding="utf-8")
    if any(item["primitive_hero"] or item["missing_material"] for item in geometry):
        raise ValueError("hero prop primitive or material missing; see geometry_audit.json")
    scale = timeline.get("render_scale", 50)
    if not 1 <= scale <= 100:
        raise ValueError("render_scale must be 1..100")
    scene.render.resolution_percentage = scale
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.parent / "episode_scene.blend"))
    signature = hashlib.sha256(
        args.timeline.read_bytes()
        + Path(__file__).read_bytes()
    ).hexdigest()
    marker = args.out / "source.sha256"
    resume = marker.is_file() and marker.read_text() == signature
    count = min(timeline["total_frames"], args.max_frames) if args.max_frames else timeline["total_frames"]
    frame_indices = [int(value) for value in args.sample_frames.split(",") if value.strip()] if args.sample_frames else list(range(count))
    render_total = len(frame_indices)
    for render_index, frame in enumerate(frame_indices, start=1):
        if frame < 0 or frame >= timeline["total_frames"]:
            raise ValueError(f"sample frame outside timeline: {frame}")
        target = args.out / f"scene_{frame:04d}.png"
        if resume and target.is_file() and target.stat().st_size > 0:
            print(f"FRAME {render_index}/{render_total} (cached)", flush=True)
            continue
        scene.frame_set(frame + 1)
        update_frame(scene, collections, timeline, frame)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        print(f"FRAME {render_index}/{render_total}", flush=True)
        anchors = {}
        for actor in timeline.get("characters", {}):
            events = shot_actions(timeline, frame, actor)
            world_position = events.get("world")
            if world_position is None:
                world_position = timeline["scene"].get("character_world_positions", {}).get(actor)
            if world_position is None:
                continue
            actor_world = Vector(world_position)
            projected = world_to_camera_view(scene, scene.camera, actor_world)
            facing = str(events.get("facing", "right"))
            forward = Vector((0, 1 if facing == "right" else -1, 0))
            to_camera = scene.camera.location - actor_world
            horizontal = Vector((to_camera.x, to_camera.y, 0))
            horizontal_distance = horizontal.length
            if horizontal_distance > .001:
                horizontal.normalize()
            dot = forward.dot(horizontal)
            view = "front" if dot > .72 else "back" if dot < -.72 else "three_quarter" if abs(dot) > .22 else "profile"
            projected_heading = world_to_camera_view(scene, scene.camera, actor_world + forward)
            screen_facing = "right" if projected_heading.x >= projected.x else "left"
            elevation = math.degrees(math.atan2(max(0, to_camera.z), max(.001, horizontal_distance)))
            anchors[actor] = {"x": projected.x, "y": 1 - projected.y, "depth": projected.z,
                              "distance": to_camera.length, "view": view,
                              "screen_facing": screen_facing, "elevation_deg": elevation}
        props = {}
        active_collection = collections[shot_at(timeline, frame)["scene_type"]]
        for obj in active_collection.objects:
            if obj.type != "MESH":
                continue
            contact_world = obj.location.copy()
            contact_world.z += float(obj.get("contact_height", 0))
            projected = world_to_camera_view(scene, scene.camera, contact_world)
            props[obj.name] = {"x": projected.x, "y": 1 - projected.y, "depth": projected.z,
                               "contact_world": list(contact_world)}
        map_audit = {"camera_location": list(scene.camera.location), "regions": {}, "routes": {}}
        for obj in active_collection.objects:
            if obj.type == "MESH" and obj.name.startswith("region:"):
                projected_corners = [world_to_camera_view(scene, scene.camera,
                                     obj.matrix_world @ Vector(corner)) for corner in obj.bound_box]
                xs = [point.x for point in projected_corners]
                ys = [1 - point.y for point in projected_corners]
                bbox = [min(xs), min(ys), max(xs), max(ys)]
                map_audit["regions"][obj.name.removeprefix("region:")] = {
                    "bbox_normalized": bbox,
                    "intersects_frame": bbox[2] >= 0 and bbox[0] <= 1 and bbox[3] >= 0 and bbox[1] <= 1,
                    "highlight_lift": round(float(obj.location.z), 4),
                }
            if obj.type == "CURVE" and "map_route" in obj:
                route = json.loads(str(obj["map_route"]))
                map_audit["routes"][str(route["id"])] = round(float(obj.data.bevel_factor_end), 4)
        lighting = {}
        light_id = timeline["scene"].get("character_light_id")
        light = bpy.data.objects.get(light_id) if light_id else None
        if light and light.type == "LIGHT":
            lighting = {"color": list(light.data.color),
                        "gain": min(.32, light.data.energy /
                                    max(1, float(timeline["scene"].get("character_light_reference_energy", 1800))))}
        (args.out / f"meta_{frame:04d}.json").write_text(
            json.dumps({"anchors": anchors, "props": props, "lighting": lighting,
                        "map_audit": map_audit}), encoding="utf-8")
    if not args.sample_frames and count == timeline["total_frames"]:
        marker.write_text(signature)


def shot_actions(timeline: dict, frame: int, actor: str) -> dict:
    shot = shot_at(timeline, frame)
    events = shot.get("actions", {}).get(actor, [])
    if not events:
        return {}
    local = (frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"])
    left = events[0]
    right = events[-1]
    for event in events:
        if float(event.get("at", 0)) <= local:
            left = event
        if float(event.get("at", 0)) >= local:
            right = event
            break
    if left is right or "world" not in left or "world" not in right:
        return left
    span = max(.0001, float(right["at"]) - float(left["at"]))
    t = (local - float(left["at"])) / span
    t = max(0, min(1, t))
    t = t * t * (3 - 2 * t)
    world = [a + (b - a) * t for a, b in zip(left["world"], right["world"])]
    return {**left, "world": world}


def shot_at(timeline: dict, frame: int) -> dict:
    return next(item for item in timeline["shots"] if item["start_frame"] <= frame < item["end_frame"])


if __name__ == "__main__":
    main()
