"""Data-driven key-pose performance preview for the shared layered rig.

Unlike the legacy sine-cycle check, this renderer receives authored story
beats, plants feet between contacts, eases between readable poses and gives
facial/camera changes their own timing.  Episode and character IDs never enter
engine logic.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_hybrid_performance import (
    bent_midpoint, bevel_cube, build_actor, build_suitcase, flat_disc, mat, plane_part,
    set_disc, set_plate, set_segment, solve_joint,
)


def arguments():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts", type=Path, required=True)
    parser.add_argument("--performance", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sample-frames", default="")
    return parser.parse_args(values)


def _v(x, z, y=-.25):
    return Vector((float(x), float(y), float(z)))


def _key(obj, frame, *paths):
    for path in paths:
        obj.keyframe_insert(path, frame=frame)


def _facial_controls(actor, parts_path: Path):
    manifest = json.loads(parts_path.read_text(encoding="utf-8"))
    source = manifest["parts"].get("mouth_surprise")
    skin = mat("facial correction skin", (.92, .62, .39), .9)
    black = mat("facial control ink", (.012, .009, .008), .88)
    actor["mouth_patch"] = flat_disc("mouth neutral cover", skin, -.735)
    actor["brow_l"] = bevel_cube("left acting brow", (0, -.746, 0), (.11, .018, .022), black, .008)
    actor["brow_r"] = bevel_cube("right acting brow", (0, -.746, 0), (.11, .018, .022), black, .008)
    for item in (actor["mouth_patch"], actor["brow_l"], actor["brow_r"]):
        item.visible_shadow = False
    actor["mouth_surprise"] = plane_part(
        "source-art surprise mouth", Path(source["file"]), 1, -.75
    ) if source else None


def _face(actor, frame: int, head: Vector, head_h: float, state: str):
    active = state in {"notice", "alarm", "reaction"}
    patch = actor["mouth_patch"]
    patch.location = head + _v(0, -.255 * head_h, -.035)
    patch.location.y = -.735
    patch.scale = ((.105 if active else .001) * head_h, .02, (.052 if active else .001) * head_h)
    _key(patch, frame, "location", "scale")
    mouth = actor.get("mouth_surprise")
    if mouth:
        mouth.location = head + _v(0, -.27 * head_h, -.035)
        mouth.location.y = -.75
        size = .12 * head_h if state in {"alarm", "reaction"} else (.072 * head_h if state == "notice" else .001)
        mouth.scale = (size, size, size)
        _key(mouth, frame, "location", "scale")
    for side, key in ((-1, "brow_l"), (1, "brow_r")):
        brow = actor[key]
        brow.location = head + _v(side * .062 * head_h, .035 * head_h, -.046)
        brow.location.y = -.746
        brow.scale = (1 if active else .001, 1, 1 if active else .001)
        brow.rotation_euler.y = math.radians(side * (-14 if state == "alarm" else -6))
        _key(brow, frame, "location", "scale", "rotation_euler")


def pose_actor(actor, frame: int, pose: dict, prop_handle: Vector):
    """Place an articulated pose from semantic endpoints, not a body sprite."""
    h = float(actor["height"])
    root_x = float(pose["root_x"])
    ground = float(pose.get("ground", 0))
    root = _v(root_x, ground)
    hip_shift = float(pose.get("hip_shift", 0))
    hip = root + _v(hip_shift, h * float(pose.get("hip_height", .43)), 0)
    lean = math.radians(float(pose.get("lean", 0)))
    torso_h, head_h = h * .285, h * .245
    axis = _v(math.sin(lean), math.cos(lean), 0)
    shoulder = hip + axis * torso_h
    head = shoulder + axis * (head_h * .49)
    set_plate(actor["torso"], (hip + shoulder) * .5, torso_h, math.degrees(lean), frame,
              tuple(pose.get("torso_squash", (1, 1))))
    set_plate(actor["head"], head, head_h, math.degrees(lean) + float(pose.get("head_tilt", 0)), frame,
              tuple(pose.get("head_squash", (1, 1))))
    _face(actor, frame, head, head_h, pose.get("expression", "neutral"))

    # Each foot endpoint is authored in world space.  Repeating an endpoint
    # across adjacent poses creates an actual planted interval.
    left_foot = _v(*pose["left_foot"])
    right_foot = _v(*pose["right_foot"])
    hip_l, hip_r = hip + _v(-.11, 0, 0), hip + _v(.11, 0, 0)
    # Stable screen-space pole vectors keep the long legs on their own side
    # of the body.  The old two-bone solve flipped its bend direction around
    # passing poses and produced the distracting X silhouette.
    left_knee = (hip_l + left_foot) * .5 + _v(-h * .035, h * .025, 0)
    right_knee = (hip_r + right_foot) * .5 + _v(h * .035, h * .025, 0)
    set_segment(actor["lul"], hip_l, left_knee, frame, .40)
    set_segment(actor["lll"], left_knee, left_foot, frame, .34)
    set_segment(actor["rul"], hip_r, right_knee, frame, .40)
    set_segment(actor["rll"], right_knee, right_foot, frame, .34)
    set_plate(actor["lf"], left_foot + _v(.025, 0, 0), h * .042, float(pose.get("left_foot_tilt", 0)), frame)
    set_plate(actor["rf"], right_foot + _v(.025, 0, 0), h * .042, float(pose.get("right_foot_tilt", 0)), frame)

    left_shoulder = shoulder + _v(-.18, -.03, 0)
    right_shoulder = shoulder + _v(.18, -.03, 0)
    left_hand = _v(*pose["left_hand"])
    right_spec = pose["right_hand"]
    right_hand = prop_handle.copy() if right_spec == "PROP" else _v(*right_spec)
    left_elbow = bent_midpoint(left_shoulder, left_hand, -h * .035)
    right_elbow = bent_midpoint(right_shoulder, right_hand, h * .035)
    set_segment(actor["lua"], left_shoulder, left_elbow, frame, .34)
    set_segment(actor["lla"], left_elbow, left_hand, frame, .29)
    set_segment(actor["rua"], right_shoulder, right_elbow, frame, .34)
    set_segment(actor["rla"], right_elbow, right_hand, frame, .29)
    set_plate(actor["lh"], left_hand, h * .045, 0, frame)
    set_plate(actor["rh"], right_hand, h * .045, 0, frame)


def build_stage(scene):
    wall = mat("painted warm wall", (.58, .34, .19), .88)
    road = mat("painted street", (.18, .20, .23), .96)
    stone = mat("warm sidewalk", (.58, .52, .43), .9)
    teal = mat("shop teal", (.025, .31, .34), .76)
    green = mat("plant green", (.07, .26, .13), .9)
    bevel_cube("street", (0, 1.2, -.10), (11, 5.6, .2), road, .03)
    bevel_cube("sidewalk", (0, 2.4, .08), (11, 1.1, .34), stone, .05)
    for i, x in enumerate((-4.2, -1.4, 1.4, 4.2)):
        height = 4.2 + (i % 2) * .7
        bevel_cube(f"facade {i}", (x, 4.15, height / 2), (2.55, 2.4, height), wall, .1)
        for z in (1.55, 2.8):
            bevel_cube(f"window {i} {z}", (x, 2.92, z), (.82, .05, .74), teal, .04)
    for x in (-3.3, 3.5):
        bevel_cube(f"tree trunk {x}", (x, 2.65, .72), (.18, .18, 1.45), stone, .04)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.65, location=(x, 2.65, 1.65))
        bpy.context.object.data.materials.append(green)


def set_camera(camera, frame, spec):
    position = Vector(spec["position"])
    target = Vector(spec["target"])
    camera.location = position
    camera.rotation_euler = (target - position).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = float(spec["lens"])
    _key(camera, frame, "location", "rotation_euler")
    camera.data.keyframe_insert("lens", frame=frame)


def smooth_curves(scene):
    for obj in list(scene.objects) + [scene.camera.data]:
        animation = getattr(obj, "animation_data", None)
        if not animation or not animation.action:
            continue
        # Blender 5 layered Actions no longer expose legacy ``fcurves`` on
        # every action.  Keyframes are Bezier by default; older versions can
        # still receive explicit auto-clamped handles here.
        for curve in getattr(animation.action, "fcurves", ()): 
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = "AUTO_CLAMPED"
                point.handle_right_type = "AUTO_CLAMPED"


def _mix(a, b, amount):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * amount
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [_mix(x, y, amount) for x, y in zip(a, b)]
    return b if amount >= .55 else a


def _between(a: dict, b: dict, amount: float) -> dict:
    result = {}
    for key in set(a) | set(b):
        result[key] = _mix(a.get(key, b.get(key)), b.get(key, a.get(key)), amount)
    return result


def build(parts_path: Path, performance: dict, output: Path, samples: list[int]):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = performance.get("resolution", [432, 768])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(performance.get("fps", 30))
    scene.frame_start = 1
    scene.frame_end = int(performance.get("duration_seconds", 5) * scene.render.fps)
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("warm acting preview world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.045, .055, .075, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .5
    scene.world = world
    build_stage(scene)
    actor = build_actor(parts_path, float(performance.get("actor_height", 2.55)))
    _facial_controls(actor, parts_path)
    suitcase, wheels, handle_local = build_suitcase((.025, .46, .48))
    prop_x = float(performance.get("prop_x", 2.1))
    suitcase.location = (prop_x, 0, 0)
    handle = Vector((prop_x, -.25, handle_local.z))

    bpy.ops.object.light_add(type="AREA", location=(-3.5, -4, 8))
    key = bpy.context.object; key.data.energy = 1100; key.data.color = (1, .58, .32); key.data.size = 6
    key.rotation_euler = (Vector((0, 0, 1.4)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(4, 1, 5))
    fill = bpy.context.object; fill.data.energy = 650; fill.data.color = (.35, .58, 1); fill.data.size = 5
    fill.rotation_euler = (Vector((0, 0, 1.5)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add()
    camera = bpy.context.object; scene.camera = camera

    beats = performance["beats"]
    carried_prop = prop_x
    for beat in beats:
        carried_prop = float(beat.get("prop_x", carried_prop))
        beat["_prop_x"] = carried_prop
    index = 0
    for frame in range(scene.frame_start, scene.frame_end + 1):
        while index + 1 < len(beats) and frame > int(beats[index + 1]["frame"]):
            index += 1
        left = beats[index]
        right = beats[min(index + 1, len(beats) - 1)]
        span = max(1, int(right["frame"]) - int(left["frame"]))
        linear = max(0.0, min(1.0, (frame - int(left["frame"])) / span))
        # Smoothstep is evaluated before solving the articulated endpoints, so
        # limbs stay connected between keys instead of independently tweening
        # segment transforms and tearing apart.
        amount = linear * linear * (3.0 - 2.0 * linear)
        current_prop_x = _mix(left["_prop_x"], right["_prop_x"], amount)
        suitcase.location.x = current_prop_x
        _key(suitcase, frame, "location")
        for wheel in wheels:
            wheel.rotation_euler.y = -current_prop_x / .14
            _key(wheel, frame, "rotation_euler")
        left_pose = dict(left["pose"]); right_pose = dict(right["pose"])
        if left_pose.get("right_hand") == "PROP":
            left_pose["right_hand"] = [left["_prop_x"], handle_local.z]
        if right_pose.get("right_hand") == "PROP":
            right_pose["right_hand"] = [right["_prop_x"], handle_local.z]
        pose = _between(left_pose, right_pose, amount)
        handle = Vector((current_prop_x, -.25, handle_local.z))
        pose_actor(actor, frame, pose, handle)
        set_camera(camera, frame, _between(left["camera"], right["camera"], amount))
    smooth_curves(scene)

    output.mkdir(parents=True, exist_ok=True)
    frames = output / "frames"; frames.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "acting_preview.blend"))
    targets = samples or list(range(scene.frame_start, scene.frame_end + 1))
    for frame in targets:
        scene.frame_set(frame)
        scene.render.filepath = str(frames / f"frame_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"ACTING FRAME {frame}/{scene.frame_end}", flush=True)


def main():
    opts = arguments()
    performance = json.loads(opts.performance.read_text(encoding="utf-8"))
    samples = [int(v) for v in opts.sample_frames.split(",") if v.strip()]
    build(opts.parts.resolve(), performance, opts.output.resolve(), samples)


if __name__ == "__main__":
    main()
