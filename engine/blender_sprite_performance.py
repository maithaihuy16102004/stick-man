"""Render supplied character artwork as an acting 2.5D sprite in a Blender world.

Episode-specific pose order, blocking and camera live in a JSON performance
spec. The renderer preserves source pixels and never substitutes mannequin art.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def args() -> argparse.Namespace:
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--sample-frames", default="")
    return parser.parse_args(values)


def transparent_image_material(name: str, path: Path) -> tuple[bpy.types.Material, bpy.types.Image]:
    image = bpy.data.images.load(str(path.resolve()), check_existing=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    surface = nodes.new("ShaderNodeBsdfPrincipled")
    texture = nodes.new("ShaderNodeTexImage")
    mix = nodes.new("ShaderNodeMixShader")
    texture.image = image
    texture.interpolation = "Linear"
    links.new(texture.outputs["Color"], surface.inputs["Base Color"])
    surface.inputs["Roughness"].default_value = .82
    links.new(texture.outputs["Alpha"], mix.inputs[0])
    links.new(transparent.outputs[0], mix.inputs[1])
    links.new(surface.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    elif hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    mat.diffuse_color[3] = 0
    return mat, image


def image_plane(name: str, path: Path, height: float, camera: bpy.types.Object) -> bpy.types.Object:
    mat, image = transparent_image_material(name + " material", path)
    aspect = image.size[0] / max(1, image.size[1])
    width = height * aspect
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata([(-width/2, 0, -height/2), (width/2, 0, -height/2),
                      (width/2, 0, height/2), (-width/2, 0, height/2)], [], [(0, 1, 2, 3)])
    mesh.uv_layers.new(name="UVMap")
    for loop, uv in zip(mesh.uv_layers[0].data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = uv
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    # The authored plane lies in local X/Z, so its visible normal is local -Y.
    constraint = obj.constraints.new(type="DAMPED_TRACK")
    constraint.target = camera
    constraint.track_axis = "TRACK_NEGATIVE_Y"
    obj["source_artwork"] = str(path)
    obj["render_method"] = "SOURCE_PIXEL_2_5D_PLANE"
    return obj


def set_constant_interpolation(obj: bpy.types.Object, data_path: str) -> None:
    animation = obj.animation_data
    if not animation or not animation.action:
        return
    for layer in animation.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    if curve.data_path == data_path:
                        for point in curve.keyframe_points:
                            point.interpolation = "CONSTANT"


def build(spec: dict, spec_path: Path) -> tuple[bpy.types.Scene, list[int]]:
    source_blend = (spec_path.parent / spec["source_blend"]).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(source_blend))
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = int(spec["render"]["width"])
    scene.render.resolution_y = int(spec["render"]["height"])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.fps = int(spec["render"]["fps"])
    scene.frame_start = 1
    scene.frame_end = int(spec["render"]["frames"])
    scene["review_status"] = "INTERNAL_PREVIEW"
    scene["commercial_release_allowed"] = False
    scene["character_source"] = str((spec_path.parent / spec["character"]["source_sheet"]).resolve())

    camera = scene.camera
    if camera is None:
        raise ValueError("source Blender scene has no active camera")
    root = bpy.data.objects.new("VEBAY_CHARACTER_PERFORMANCE_ROOT", None)
    scene.collection.objects.link(root)
    root.rotation_mode = "XYZ"
    planes: dict[str, bpy.types.Object] = {}
    for pose in spec["character"]["poses"]:
        plane = image_plane("CHARACTER_" + pose["id"], spec_path.parent / pose["path"],
                            float(spec["character"].get("height", 1.45)), camera)
        plane.parent = root
        planes[pose["id"]] = plane

    performance = spec["performance"]
    for key in performance:
        frame = int(key["frame"])
        root.location = Vector(key["location"])
        root.scale = Vector(key.get("scale", [1, 1, 1]))
        root.rotation_euler = (math.radians(float(key.get("tilt_x", 0))),
                               math.radians(float(key.get("tilt_y", 0))),
                               math.radians(float(key.get("tilt_z", 0))))
        root.keyframe_insert("location", frame=frame)
        root.keyframe_insert("scale", frame=frame)
        root.keyframe_insert("rotation_euler", frame=frame)
        active = key["pose"]
        for pose_id, plane in planes.items():
            plane.hide_render = pose_id != active
            plane.hide_viewport = pose_id != active
            plane.keyframe_insert("hide_render", frame=frame)
            plane.keyframe_insert("hide_viewport", frame=frame)
    for plane in planes.values():
        set_constant_interpolation(plane, "hide_render")
        set_constant_interpolation(plane, "hide_viewport")

    for key in spec.get("camera", []):
        frame = int(key["frame"])
        camera.location = Vector(key["location"])
        target = Vector(key["target"])
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        if camera.data.type == "ORTHO":
            camera.data.ortho_scale = float(key.get("ortho_scale", camera.data.ortho_scale))
            camera.data.keyframe_insert("ortho_scale", frame=frame)
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)

    # Original, non-musical environmental motion: rotating shell glow and dust motes.
    for obj in scene.objects:
        if obj.name.startswith("star_"):
            origin = obj.location.copy()
            obj.keyframe_insert("location", frame=1)
            obj.location = origin + Vector((.05 * math.sin(len(obj.name)), 0, .08 * math.cos(len(obj.name))))
            obj.keyframe_insert("location", frame=scene.frame_end)

    output = (spec_path.parent / spec["render"]["output_frames"]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    blend_target = (spec_path.parent / spec["render"]["output_blend"]).resolve()
    blend_target.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_target))
    return scene, list(range(1, scene.frame_end + 1))


def main() -> None:
    options = args()
    spec_path = options.spec.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    scene, frames = build(spec, spec_path)
    if options.sample_frames:
        frames = [int(value) for value in options.sample_frames.split(",") if value.strip()]
    output = (spec_path.parent / spec["render"]["output_frames"]).resolve()
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = str(output / f"frame_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"PERFORMANCE FRAME {frame}/{scene.frame_end}", flush=True)


if __name__ == "__main__":
    main()
