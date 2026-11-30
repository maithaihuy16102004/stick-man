"""Fast isolated visual checks for the shared layered character rig."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_hybrid_performance import animate_actor, bevel_cube, build_actor, build_suitcase, mat


def args():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("poses", "motion", "interaction"), required=True)
    return parser.parse_args(values)


def stage(parts: Path, output: Path, portrait: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 540 if portrait else 720
    scene.render.resolution_y = 960 if portrait else 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("neutral review world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.72, .75, .78, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .8
    scene.world = world
    back = mat("neutral matte", (.68, .71, .74), .95)
    bevel_cube("neutral review wall", (0, 1.2, 2.4), (9, .15, 6), back, 0)
    bevel_cube("neutral review floor", (0, 0, -.08), (9, 4, .16), back, 0)
    bpy.ops.object.light_add(type="AREA", location=(-3, -4, 7))
    key = bpy.context.object; key.data.energy = 900; key.data.size = 6
    key.rotation_euler = (Vector((0, 0, 1.5)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(location=(0, -10, 2.25))
    camera = bpy.context.object; camera.data.type = "ORTHO"; camera.data.ortho_scale = 4.1 if portrait else 3.7
    camera.rotation_euler = (Vector((0, 0, 1.55)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    actor = build_actor(parts, 2.55)
    output.mkdir(parents=True, exist_ok=True)
    return scene, actor


def render(scene, frame: int, target: Path):
    scene.frame_set(frame)
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def poses(parts: Path, output: Path):
    scene, actor = stage(parts, output, False)
    specs = [
        ("neutral", "neutral", 0.0, Vector((.5, -.2, 1.4)), False),
        ("walk_contact", "walk", 0.0, Vector((.5, -.2, 1.4)), False),
        ("walk_passing", "walk", .14, Vector((.5, -.2, 1.4)), False),
        ("run", "run", .12, Vector((.7, -.2, 1.35)), False),
        ("reach", "run", .18, Vector((.72, -.2, 1.45)), False),
        ("surprise", "alarm", .12, Vector((.55, -.2, 1.55)), False),
    ]
    for frame, (name, action, time, target, connected) in enumerate(specs, 1):
        animate_actor(actor, frame, time, 0, 0, action, target, connected)
        render(scene, frame, output / f"{frame:02d}_{name}.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "isolated_pose_check.blend"))


def motion(parts: Path, output: Path):
    scene, actor = stage(parts, output, True)
    scene.frame_start, scene.frame_end = 1, 60
    for frame in range(1, 61):
        t = (frame - 1) / 30
        action = "walk" if t < 1 else "run_cycle"
        x = 0.0
        animate_actor(actor, frame, t, x, 0, action, Vector((x + .6, -.2, 1.4)), False)
        render(scene, frame, output / f"frame_{frame:04d}.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "isolated_motion_check.blend"))


def interaction(parts: Path, output: Path):
    scene, actor = stage(parts, output, True)
    suitcase, wheels, handle_local = build_suitcase((.04, .46, .48))
    suitcase.location = (.72, 0, 0)
    scene.frame_start, scene.frame_end = 1, 60
    for frame in range(1, 61):
        t = (frame - 1) / 30
        approach = min(1.0, t / 1.05)
        actor_x = -1.0 + .75 * approach
        connected = t >= 1.05
        handle = suitcase.matrix_world @ handle_local; handle.y = -.2
        animate_actor(actor, frame, t, actor_x, 0, "run" if not connected else "stumble", handle, connected)
        suitcase.location.x = .72 + max(0, t - 1.05) * .35
        suitcase.keyframe_insert("location", frame=frame)
        for wheel in wheels:
            wheel.rotation_euler.y = -suitcase.location.x / .14
            wheel.keyframe_insert("rotation_euler", frame=frame)
        render(scene, frame, output / f"frame_{frame:04d}.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "isolated_interaction_check.blend"))


def main():
    options = args(); parts, output = options.parts.resolve(), options.output.resolve()
    {"poses": poses, "motion": motion, "interaction": interaction}[options.mode](parts, output)
    print(json.dumps({"status": "RENDERED_FOR_VISUAL_REVIEW", "mode": options.mode, "output": str(output)}))


if __name__ == "__main__":
    main()
