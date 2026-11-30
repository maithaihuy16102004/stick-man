"""Animate an existing Blender cutaway from the checked episode timeline.

Usage: blender -b --python engine/blender_animate.py -- --blend X.blend
       --script script.json --out frames --preview-scale 50
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def animate(scene: bpy.types.Scene, spec: dict) -> None:
    camera = scene.camera
    if camera is None:
        raise RuntimeError("Blender scene has no active camera")
    total = spec["shots"][-1]["end_frame"]
    scene.frame_start = 1
    scene.frame_end = total
    scene.render.fps = spec["fps"]
    # Each shot contributes a camera destination. The start of the next shot
    # inherits the previous camera pose, so the move never snaps at a cut.
    anchors = [(1, Vector((6.0, -11.0, 5.0)), 9.4)]
    for shot in spec["shots"]:
        end = shot["end_frame"]
        move = shot.get("camera", {}).get("move", "hold")
        if move == "push_in":
            location, scale = Vector((5.6, -10.5, 5.12)), 8.8
        elif move == "dive":
            location, scale = Vector((4.8, -9.5, 5.55)), 7.8
        elif move == "dolly_out":
            location, scale = Vector((6.2, -11.2, 5.1)), 9.3
        else:
            last = anchors[-1][1]
            location = last + Vector((.18, .08, .04))
            scale = anchors[-1][2] * .99
        anchors.append((end, location, scale))
    for frame, location, scale in anchors:
        camera.location = location
        camera.rotation_euler = (-location).to_track_quat("-Z", "Y").to_euler()
        camera.data.ortho_scale = scale
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
        camera.data.keyframe_insert("ortho_scale", frame=frame)
    # Restrict curves to Bezier easing; no hard linear camera segments.
    for source in (camera, camera.data):
        if source.animation_data and source.animation_data.action:
            action = source.animation_data.action
            curves = []
            for layer in action.layers:
                for strip in layer.strips:
                    for channelbag in strip.channelbags:
                        curves.extend(channelbag.fcurves)
            for curve in curves:
                for point in curve.keyframe_points:
                    point.interpolation = "BEZIER"
                    point.handle_left_type = "AUTO_CLAMPED"
                    point.handle_right_type = "AUTO_CLAMPED"

    # Flow of the liquid outer core is in shader coordinates, not a rigid
    # rotation of the whole geological layer.
    outer = bpy.data.materials.get("outer_core")
    if outer and outer.use_nodes:
        nodes = outer.node_tree.nodes
        links = outer.node_tree.links
        wave = next((node for node in nodes if node.bl_idname == "ShaderNodeTexWave"), None)
        if wave:
            coords = nodes.new("ShaderNodeTexCoord")
            mapping = nodes.new("ShaderNodeMapping")
            links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
            links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
            mapping.inputs["Location"].default_value = (0, 0, 0)
            mapping.inputs["Location"].keyframe_insert("default_value", frame=1)
            mapping.inputs["Location"].default_value = (.12, .035, .06)
            mapping.inputs["Location"].keyframe_insert("default_value", frame=total)

    for obj in bpy.data.objects:
        if not obj.name.startswith("star_"):
            continue
        origin = obj.location.copy()
        obj.keyframe_insert("location", frame=1)
        seed = sum(ord(char) for char in obj.name)
        obj.location = origin + Vector((.05 * math.sin(seed), .06 * math.cos(seed), .09 * math.sin(seed * .7)))
        obj.keyframe_insert("location", frame=total)

    # The 15-frame cyan assumption transition is opt-in by script metadata;
    # EP_056's current SHOT_03 is a payoff, not the future assumption shot.
    assumptions = [s for s in spec["shots"] if s.get("assumption_mode")]
    if assumptions:
        for name in ("crust", "mantle", "outer_core", "inner_core"):
            mat = bpy.data.materials.get(name)
            if not mat or not mat.use_nodes:
                continue
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            bsdf = nodes.get("Principled BSDF")
            old_link = bsdf.inputs["Base Color"].links[0] if bsdf.inputs["Base Color"].is_linked else None
            original = bsdf.inputs["Base Color"].default_value[:]
            mixer = nodes.new("ShaderNodeMixRGB")
            mixer.inputs[1].default_value = original
            mixer.inputs[2].default_value = (.02, .35, .48, 1)
            if old_link:
                links.new(old_link.from_socket, mixer.inputs[1])
            links.new(mixer.outputs["Color"], bsdf.inputs["Base Color"])
            for shot in assumptions:
                frame = shot["start_frame"] + 1
                mixer.inputs[0].default_value = 0
                mixer.inputs[0].keyframe_insert("default_value", frame=frame)
                mixer.inputs[0].default_value = 1
                mixer.inputs[0].keyframe_insert("default_value", frame=frame + 15)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--blend", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preview-scale", type=int, default=50)
    parser.add_argument("--max-frames", type=int, default=0, help="smoke test only")
    args = parser.parse_args(argv)
    args.blend = args.blend.resolve()
    args.script = args.script.resolve()
    args.out = args.out.resolve()
    spec = json.loads(args.script.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    scene = bpy.context.scene
    animate(scene, spec)
    scene.render.resolution_x, scene.render.resolution_y = (1080, 1920) if spec.get("format") == "9:16" else (1920, 1080)
    scene.render.resolution_percentage = args.preview_scale
    scene.render.image_settings.file_format = "PNG"
    args.out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.parent / "planet_animated_3shots.blend"))
    fingerprint = hashlib.sha256(args.blend.read_bytes() + args.script.read_bytes() + Path(__file__).read_bytes()
                                 + str(args.preview_scale).encode()).hexdigest()
    marker = args.out / "source.sha256"
    resume = marker.is_file() and marker.read_text() == fingerprint
    frame_count = spec["shots"][-1]["end_frame"]
    for index in range(min(frame_count, args.max_frames) if args.max_frames else frame_count):
        target = args.out / f"planet_{index:04d}.png"
        if resume and target.is_file() and target.stat().st_size > 0:
            continue
        scene.frame_set(index + 1)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        if index % 30 == 0:
            print(f"3D FRAME {index + 1}/{scene.frame_end}", flush=True)
    if not args.max_frames or args.max_frames >= frame_count:
        marker.write_text(fingerprint)


if __name__ == "__main__":
    main()
