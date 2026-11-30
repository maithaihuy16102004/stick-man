"""Reusable Blender 2D-rig x 3D-world performance renderer.

The episode package supplies timing, actor assets, world parameters and shot
types.  The engine articulates separate source-art layers continuously and
anchors interaction hands to real Blender prop coordinates.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def arguments() -> argparse.Namespace:
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--sample-frames", default="")
    return parser.parse_args(values)


def mat(name: str, color, roughness=.72, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color[:3], 1)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return material


def image_mat(name: str, path: Path):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.surface_render_method = "DITHERED"
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    image = tree.nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(path), check_existing=True)
    image.interpolation = "Linear"
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    emission = tree.nodes.new("ShaderNodeEmission")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(image.outputs["Color"], emission.inputs["Color"])
    tree.links.new(image.outputs["Alpha"], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(emission.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], output.inputs["Surface"])
    return material, image.image


def bevel_cube(name, location, scale, material, bevel=.08):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (scale[0] / 2, scale[1] / 2, scale[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        mod = obj.modifiers.new("soft bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
    return obj


def plane_part(name: str, image_path: Path, height: float, layer_y: float):
    material, image = image_mat(name + " material", image_path)
    aspect = image.size[0] / max(1, image.size[1])
    verts = [(-aspect / 2, 0, -.5), (aspect / 2, 0, -.5), (aspect / 2, 0, .5), (-aspect / 2, 0, .5)]
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(verts, [], [(0, 1, 2), (0, 2, 3)])
    mesh.uv_layers.new(name="UVMap")
    uv = mesh.uv_layers.active.data
    uv_by_vertex = ((0, 0), (1, 0), (1, 1), (0, 1))
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            uv[loop_index].uv = uv_by_vertex[mesh.loops[loop_index].vertex_index]
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    obj.scale = (height, height, height)
    obj.location.y = layer_y
    obj.visible_shadow = False
    return obj


def flat_disc(name: str, material, layer_y: float):
    vertices = []
    for index in range(24):
        angle = index / 24 * math.tau
        vertices.append((math.cos(angle), layer_y, math.sin(angle)))
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vertices, [], [tuple(range(24))])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    obj.visible_shadow = False
    return obj


def set_disc(obj, center: Vector, radius: float, frame: int, oval=(1.0, 1.0)):
    obj.location = center
    obj.scale = (radius * oval[0], radius, radius * oval[1])
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("scale", frame=frame)


def set_segment(obj, start: Vector, end: Vector, frame: int, width_scale=1.0):
    vec = end - start
    length = max(.03, math.hypot(vec.x, vec.z))
    center = (start + end) * .5
    center.y = obj.location.y
    obj.location = center
    # Local +Z is the limb's long axis.  The former negative X sign mirrored
    # every segment around its midpoint, so elbows no longer met shoulders or
    # wrists and overlapping pieces looked like black triangles.
    obj.rotation_euler = (0, math.atan2(vec.x, vec.z), 0)
    obj.scale = (length * width_scale, length, length * 1.12)
    for path in ("location", "rotation_euler", "scale"):
        obj.keyframe_insert(path, frame=frame)


def set_plate(obj, center: Vector, height: float, tilt: float, frame: int, squash=(1.0, 1.0)):
    layer_y = obj.location.y
    obj.location = center
    obj.location.y = layer_y
    obj.rotation_euler = (0, math.radians(tilt), 0)
    obj.scale = (height * squash[0], height, height * squash[1])
    for path in ("location", "rotation_euler", "scale"):
        obj.keyframe_insert(path, frame=frame)


def solve_joint(root: Vector, target: Vector, first: float, second: float, bend: int) -> Vector:
    delta = target - root
    distance = max(.001, min(first + second - .001, math.hypot(delta.x, delta.z)))
    base = math.atan2(delta.z, delta.x)
    cos_angle = max(-1.0, min(1.0, (first * first + distance * distance - second * second) / (2 * first * distance)))
    angle = math.acos(cos_angle) * bend
    return root + Vector((math.cos(base + angle) * first, 0, math.sin(base + angle) * first))


def bent_midpoint(root: Vector, target: Vector, bend: float) -> Vector:
    delta = target - root
    perpendicular = Vector((-delta.z, 0, delta.x))
    if perpendicular.length > .0001:
        perpendicular.normalize()
    return (root + target) * .5 + perpendicular * bend


def street_height(x: float, slope: float) -> float:
    return 2.9 - x * slope


def build_street(slope: float):
    road_mat = mat("warm cobblestone", (.26, .24, .22), .94)
    sidewalk_mat = mat("limestone sidewalk", (.57, .49, .39), .88)
    facade_mats = [mat("ochre plaster", (.58, .29, .12)), mat("sunset plaster", (.64, .39, .23)),
                   mat("cream plaster", (.68, .58, .43)), mat("rose plaster", (.54, .25, .22))]
    dark = mat("window dark", (.035, .055, .07), .38)
    teal = mat("awning teal", (.035, .31, .32), .7)
    green = mat("foliage", (.08, .23, .12), .9)
    trunk = mat("tree trunk", (.18, .09, .04), .95)
    road = bevel_cube("sloped cobblestone street", (10, 0, street_height(10, slope) - .16), (26, 7.2, .32), road_mat, .02)
    road.rotation_euler.y = math.atan(slope)
    for side in (-1, 1):
        walk = bevel_cube(f"sidewalk {side}", (10, side * 4.1, street_height(10, slope) + .04), (26, 1.0, .32), sidewalk_mat, .05)
        walk.rotation_euler.y = math.atan(slope)
    for index, x in enumerate(range(-1, 24, 4)):
        for side in (-1, 1):
            base = street_height(x, slope)
            height = 4.8 + (index % 3) * .65
            building = bevel_cube(f"facade {side} {index}", (x, side * 6.1, base + height / 2),
                                  (3.55, 2.7, height), facade_mats[(index + (side > 0)) % len(facade_mats)], .12)
            for floor in range(1, 4):
                for offset in (-.72, .72):
                    window = bevel_cube(f"window {side} {index} {floor} {offset}",
                                        (x + offset, side * 4.73, base + .7 + floor * 1.05),
                                        (.72, .06, .72), dark, .04)
            if index % 2 == 0:
                awning = bevel_cube(f"awning {side} {index}", (x, side * 4.58, base + 1.7),
                                    (2.2, .9, .12), teal, .03)
                awning.rotation_euler.x = side * math.radians(12)
    for index, x in enumerate((1.5, 8.5, 15.5, 22.0)):
        side = -1 if index % 2 else 1
        base = street_height(x, slope)
        bevel_cube(f"tree trunk {index}", (x, side * 4.55, base + 1.05), (.24, .24, 2.1), trunk, .06)
        for dx, dy, dz, scale in ((0, 0, 2.35, .9), (.45, .12, 2.2, .65), (-.4, -.08, 2.15, .62)):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=scale, location=(x + dx, side * 4.55 + dy, base + dz))
            bpy.context.object.data.materials.append(green)
    curb = bevel_cube("stopping curb", (18.3, 0, street_height(18.3, slope) + .16), (.35, 7.2, .42), sidewalk_mat, .04)
    curb.rotation_euler.y = math.atan(slope)


def build_suitcase(color):
    teal = mat("suitcase teal", color, .58)
    dark = mat("suitcase trim", (.025, .035, .04), .5)
    root = bpy.data.objects.new("SUITCASE_ROOT", None)
    bpy.context.scene.collection.objects.link(root)
    body = bevel_cube("teal suitcase body", (0, 0, .65), (.9, .48, 1.15), teal, .14)
    body.parent = root
    trim = bevel_cube("suitcase center trim", (0, -.25, .66), (.08, .035, .95), dark, .02)
    trim.parent = root
    wheels = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.14, depth=.12, location=(side * .31, 0, .09), rotation=(math.pi / 2, 0, 0))
        wheel = bpy.context.object
        wheel.name = f"suitcase wheel {side}"
        wheel.data.materials.append(dark)
        wheel.parent = root
        wheels.append(wheel)
    for side in (-1, 1):
        rail = bevel_cube(f"handle rail {side}", (side * .17, 0, 1.35), (.055, .055, 1.05), dark, .018)
        rail.parent = root
    grip = bevel_cube("handle grip", (0, 0, 1.86), (.48, .08, .09), dark, .025)
    grip.parent = root
    # A flat character/prop contact reads more clearly without the long,
    # perspective-distorted suitcase shadow crossing the 2D rig.  Buildings,
    # trees and street geometry still cast the scene's soft depth shadows.
    for child in root.children:
        child.visible_shadow = False
    return root, wheels, Vector((0, 0, 1.86))


def motion(t: float, slope: float):
    if t < 2:
        actor_x = 1.2 + 2.2 * t
        suitcase_x = actor_x - .75
        action = "walk"
    elif t < 3.5:
        q = (t - 2) / 1.5
        actor_x = 5.6 + 2.0 * q
        suitcase_x = 4.85 + 3.9 * q * q
        action = "alarm"
    elif t < 5.5:
        q = (t - 3.5) / 2
        actor_x = 7.6 + 5.1 * q
        suitcase_x = 8.75 + 4.7 * q
        action = "run"
    elif t < 8:
        q = (t - 5.5) / 2.5
        actor_x = 12.7 + 5.1 * q
        suitcase_x = 13.45 + 4.55 * q
        action = "stumble"
    else:
        q = (t - 8) / 2
        suitcase_x = 18.0
        actor_x = 17.8 + .9 * math.sin(min(1, q) * math.pi) * (1 - .55 * q)
        action = "recover"
    actor_z = street_height(actor_x, slope)
    suitcase_z = street_height(suitcase_x, slope)
    return actor_x, actor_z, suitcase_x, suitcase_z, action


def build_actor(parts_manifest: Path, height: float):
    manifest = json.loads(parts_manifest.read_text(encoding="utf-8"))
    parts = manifest["parts"]
    objects = {
        "head": plane_part("character head source art", Path(parts["head"]["file"]), 1, -.70),
        "torso": plane_part("character torso source art", Path(parts["torso"]["file"]), 1, -.30),
        "lua": plane_part("left upper arm source art", Path(parts["upper_arm"]["file"]), 1, -.34),
        "lla": plane_part("left lower arm source art", Path(parts["lower_arm"]["file"]), 1, -.35),
        "rua": plane_part("right upper arm source art", Path(parts["upper_arm"]["file"]), 1, -.38),
        "rla": plane_part("right lower arm source art", Path(parts["lower_arm"]["file"]), 1, -.39),
        "lul": plane_part("left upper leg source art", Path(parts["upper_leg"]["file"]), 1, -.22),
        "lll": plane_part("left lower leg source art", Path(parts["lower_leg"]["file"]), 1, -.21),
        "rul": plane_part("right upper leg source art", Path(parts["upper_leg"]["file"]), 1, -.36),
        "rll": plane_part("right lower leg source art", Path(parts["lower_leg"]["file"]), 1, -.37),
    }
    objects["lh"] = plane_part("left hand source art", Path(parts["hand"]["file"]), 1, -.56)
    objects["rh"] = plane_part("right hand source art", Path(parts["hand"]["file"]), 1, -.57)
    objects["lf"] = plane_part("left foot source art", Path(parts["foot"]["file"]), 1, -.20)
    objects["rf"] = plane_part("right foot source art", Path(parts["foot"]["file"]), 1, -.40)
    objects["height"] = height
    return objects


def animate_actor(objects, frame: int, t: float, actor_x: float, ground_z: float, action: str,
                  handle_world: Vector, connected: bool):
    h = objects["height"]
    cycle_hz = 1.7 if action == "walk" else 2.65
    phase = 2 * math.pi * cycle_hz * t
    lean = {"walk": 5, "alarm": -10, "run": 18, "run_cycle": 12,
            "stumble": 25, "recover": -18}.get(action, 0)
    if action == "recover":
        q = min(1, max(0, (t - 8) / 2))
        lean = -28 * math.sin(math.pi * min(1, q * 1.2)) + 4 * q
    bob = (abs(math.sin(phase)) * .045 if action in ("walk", "run", "run_cycle", "stumble") else 0)
    root = Vector((actor_x, -.20, ground_z + bob))
    # Source-part proportions are preserved as a long-limbed flat stickman.
    # The previous rig inflated the torso and detached the head, which made a
    # valid sheet look chibi even before animation began.
    hip = root + Vector((0, 0, h * .43))
    torso_h = h * .285
    head_h = h * .245
    lean_axis = Vector((math.sin(math.radians(lean)), 0, math.cos(math.radians(lean))))
    shoulder = hip + lean_axis * torso_h
    head_center = shoulder + lean_axis * (head_h * .49)
    set_plate(objects["torso"], (hip + shoulder) * .5, torso_h, lean, frame,
              (.94, 1.04) if action == "alarm" else (1, 1))
    head_tilt = -4 if action == "walk" else (10 if action in ("alarm", "stumble") else -6)
    set_plate(objects["head"], head_center, head_h, lean + head_tilt, frame)

    hip_l, hip_r = hip + Vector((-.11, 0, 0)), hip + Vector((.11, 0, 0))
    stride = .20 if action == "walk" else (.34 if action in ("run", "run_cycle", "stumble") else .12)
    lift = .11 if action == "walk" else (.19 if action in ("run", "run_cycle", "stumble") else .05)
    lf = root + Vector((-.12 + stride * math.sin(phase), 0, max(0, math.cos(phase)) * lift))
    rf = root + Vector((.12 + stride * math.sin(phase + math.pi), 0, max(0, math.cos(phase + math.pi)) * lift))
    if action == "neutral":
        lf = root + Vector((-.14, 0, 0)); rf = root + Vector((.14, 0, 0))
    if action == "recover":
        lf = root + Vector((-.26, 0, 0)); rf = root + Vector((.32, 0, .02))
    lk = solve_joint(hip_l, lf, h * .24, h * .18, -1)
    rk = solve_joint(hip_r, rf, h * .24, h * .18, 1)
    set_segment(objects["lul"], hip_l, lk, frame, .40); set_segment(objects["lll"], lk, lf, frame, .34)
    set_segment(objects["rul"], hip_r, rk, frame, .40); set_segment(objects["rll"], rk, rf, frame, .34)
    set_plate(objects["lf"], lf + Vector((h * .018, 0, 0)), h * .042, 0, frame)
    set_plate(objects["rf"], rf + Vector((h * .018, 0, 0)), h * .042, 0, frame)

    l_shoulder, r_shoulder = shoulder + Vector((-.18, 0, -.03)), shoulder + Vector((.18, 0, -.03))
    if action in ("neutral", "walk", "run_cycle"):
        swing = (.11 if action == "walk" else .18) * math.sin(phase)
        l_target = hip + Vector((-.24 + swing, 0, .08 + swing * .55))
        r_target = hip + Vector((.24 + swing, 0, .08 - swing * .55))
    elif action == "alarm":
        l_target = head_center + Vector((-.35, 0, .22)); r_target = handle_world
    elif action == "recover":
        l_target = head_center + Vector((-.38, 0, .28)); r_target = head_center + Vector((.36, 0, .25))
    elif connected:
        r_target = handle_world
        l_target = hip + Vector((-.36 + .15 * math.sin(phase), 0, .08))
    else:
        reach = handle_world - r_shoulder
        max_reach = h * .52
        r_target = handle_world if reach.length <= max_reach else r_shoulder + reach.normalized() * max_reach
        l_target = hip + Vector((-.16 if action == "run" else -.38, 0, .10 if action == "run" else .02))
    le = bent_midpoint(l_shoulder, l_target, -h * .055)
    re = bent_midpoint(r_shoulder, r_target, h * .055)
    set_segment(objects["lua"], l_shoulder, le, frame, .34); set_segment(objects["lla"], le, l_target, frame, .29)
    set_segment(objects["rua"], r_shoulder, re, frame, .34); set_segment(objects["rla"], re, r_target, frame, .29)
    set_plate(objects["lh"], l_target, h * .045, 0, frame)
    set_plate(objects["rh"], r_target, h * .045, 0, frame)


def animate_camera(camera, frame, t, actor_x, actor_z, suit_x, suit_z):
    target_actor = Vector((actor_x, 0, actor_z + 1.35))
    if t < 2:
        position = Vector((actor_x - .8, -3.75, actor_z + 2.75)); target = target_actor
        lens = 30
    elif t < 3.5:
        q = (t - 2) / 1.5
        position = Vector((suit_x + .25, -2.8, suit_z + .46 + q * .45))
        target = Vector((suit_x, 0, suit_z + .25)).lerp(target_actor, max(0, (q - .48) / .52))
        lens = 38
    elif t < 5.5:
        position = Vector((actor_x - 3.2, -4.0, actor_z + 3.05)); target = target_actor + Vector((.8, 0, 0))
        lens = 31
    elif t < 8:
        position = Vector((actor_x + 3.6, -3.8, actor_z + 2.55)); target = target_actor
        lens = 32
    else:
        q = (t - 8) / 2
        position = Vector((actor_x + 1.4 - .7 * q, -3.9 + .5 * q, actor_z + 2.65))
        target = target_actor + Vector((0, 0, .18))
        lens = 52
    camera.location = position
    camera.rotation_euler = (target - position).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    camera.keyframe_insert("location", frame=frame)
    camera.keyframe_insert("rotation_euler", frame=frame)
    camera.data.keyframe_insert("lens", frame=frame)


def build(package: dict, package_path: Path, sample_frames: list[int]):
    episode = package_path.parent
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = package["resolution"]
    scene.render.resolution_percentage = int(package.get("render_percentage", 100))
    scene.render.fps = int(package["fps"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.frame_start, scene.frame_end = 1, int(package["duration_seconds"] * package["fps"])
    scene["review_status"] = package["release"]["status"]
    scene["commercial_release_allowed"] = False

    world = bpy.data.worlds.new("warm Lisbon evening")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.035, .055, .085, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .48
    scene.world = world
    slope = float(package["environment"]["slope"])
    build_street(slope)
    suitcase, wheels, handle_local = build_suitcase(package["prop"]["color"])
    parts_manifest = (episode / package["actor"]["parts_manifest"]).resolve()
    actor = build_actor(parts_manifest, float(package["actor"]["height"]))

    bpy.ops.object.light_add(type="AREA", location=(8, -4, 14))
    key = bpy.context.object; key.name = "warm sunset key"; key.data.energy = 1500; key.data.color = package["environment"]["warm_key"]; key.data.shape = "DISK"; key.data.size = 12
    key.rotation_euler = (Vector((10, 0, 1.5)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(12, 5, 6))
    fill = bpy.context.object; fill.name = "cool street fill"; fill.data.energy = 1150; fill.data.color = package["environment"]["cool_fill"]; fill.data.size = 9
    fill.rotation_euler = (Vector((12, 0, 1.5)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add()
    camera = bpy.context.object; camera.name = "purposeful shot camera"; scene.camera = camera

    for frame in range(1, scene.frame_end + 1):
        t = (frame - 1) / scene.render.fps
        actor_x, actor_z, suit_x, suit_z, action = motion(t, slope)
        suitcase.location = (suit_x, 0, suit_z)
        suitcase.rotation_euler.y = math.atan(slope)
        suitcase.keyframe_insert("location", frame=frame); suitcase.keyframe_insert("rotation_euler", frame=frame)
        for wheel in wheels:
            wheel.rotation_euler.y = -suit_x / .14
            wheel.keyframe_insert("rotation_euler", frame=frame)
        handle_world = suitcase.matrix_world @ handle_local
        # The 2D rig performs on a camera-facing depth plane while sharing the
        # prop's exact world X/Z contact point.
        handle_world.y = -.20
        connected = t < 2.6 or 5.15 < t < 8.25
        animate_actor(actor, frame, t, actor_x, actor_z, action, handle_world, connected)
        animate_camera(camera, frame, t, actor_x, actor_z, suit_x, suit_z)

    frames_dir = (episode / package["output"]["frames"]).resolve()
    frames_dir.mkdir(parents=True, exist_ok=True)
    blend_path = (episode / package["output"]["blend"]).resolve()
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    targets = sample_frames or list(range(1, scene.frame_end + 1))
    for frame in targets:
        scene.frame_set(frame)
        scene.render.filepath = str(frames_dir / f"frame_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"HYBRID FRAME {frame}/{scene.frame_end}", flush=True)


def main():
    opts = arguments()
    package_path = opts.package.resolve()
    package = json.loads(package_path.read_text(encoding="utf-8"))
    samples = [int(value) for value in opts.sample_frames.split(",") if value.strip()]
    build(package, package_path, samples)


if __name__ == "__main__":
    main()
