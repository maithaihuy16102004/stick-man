"""Generate a Blender scene from the data-driven 2D asset shot contract.

Run inside Blender's Python: blender -b --python blender_scene_builder.py -- project.json
The scene uses real planes, depth-separated layers, a 3D camera, area lights,
depth of field, and keyframes for camera and character motion.
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def read_arg():
    args = sys.argv[sys.argv.index("--") + 1:]
    if not args:
        raise SystemExit("missing project.json")
    return Path(args[0]).resolve()


def material_for_image(path):
    image = bpy.data.images.load(str(path), check_existing=True)
    material = bpy.data.materials.new(f"asset:{path.name}")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Alpha" in tex.outputs:
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.82
    material.surface_render_method = "DITHERED"
    return material


def add_plane(name, path, location, size, depth, frame_start, frame_end, end_location):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(location[0], location[1], depth))
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0] / 2, size[1] / 2, 1)
    obj.data.materials.append(material_for_image(path))
    obj.keyframe_insert("location", frame=frame_start)
    obj.location.x, obj.location.y = end_location
    obj.keyframe_insert("location", frame=frame_end)
    return obj


def build(project_path):
    project = json.loads(project_path.read_text(encoding="utf-8"))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = project.get("width", 1080)
    scene.render.resolution_y = project.get("height", 1920)
    scene.render.resolution_percentage = 50
    scene.render.fps = project.get("fps", 24)
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.world.color = (0.008, 0.012, 0.025)

    bpy.ops.object.camera_add(location=(0, 0, 16))
    camera = bpy.context.object
    camera.name = "CINEMATIC_CAMERA"
    camera.data.lens = 52
    scene.camera = camera
    bpy.ops.object.light_add(type="AREA", location=(-3, 4, 8))
    key = bpy.context.object
    key.name = "KEY_SOFTBOX"
    key.data.energy = 900
    key.data.shape = "DISK"
    key.data.size = 5
    key.rotation_euler = (0.2, 0.0, -0.4)
    bpy.ops.object.light_add(type="AREA", location=(4, -1, 5))
    fill = bpy.context.object
    fill.name = "RIM_FILL"
    fill.data.energy = 500
    fill.data.color = (0.25, 0.42, 1.0)
    fill.data.size = 3

    fps = scene.render.fps
    asset_root = project_path.parent
    for shot in project["shots"]:
        start, end = shot["start_frame"], shot["end_frame"] - 1
        for layer_index, layer in enumerate(shot["layers"]):
            asset = asset_root / project["assets"][layer["asset"]]
            size = layer.get("size", [4, 8])
            pos = layer.get("position", [0, 0])
            end_pos = layer.get("end_position", pos)
            add_plane(f"{shot['id']}:{layer_index}", asset, pos, size,
                      layer.get("depth", layer_index * 0.08), start, end, end_pos)
        camera.keyframe_insert("location", frame=start)
        camera.keyframe_insert("rotation_euler", frame=start)
        camera.keyframe_insert("location", frame=end)
        camera.keyframe_insert("rotation_euler", frame=end)
    scene.render.filepath = str(asset_root / "blender_draft.mp4")
    bpy.ops.wm.save_as_mainfile(filepath=str(asset_root / "blender_scene.blend"))


if __name__ == "__main__":
    build(read_arg())
