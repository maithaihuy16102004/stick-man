"""Build a review-only Blender armature from auto-preparation proposals.

This is an authoring aid. It never changes NEEDS_REVIEW anchors to VERIFIED and
never marks the resulting .blend production eligible.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def _arguments() -> argparse.Namespace:
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args(values)


def build(manifest_path: Path, output: Path) -> None:
    import bpy
    manifest_path, output = manifest_path.resolve(), output.resolve()
    package = json.loads(manifest_path.read_text(encoding="utf-8"))
    if package.get("status") != "NEEDS_REVIEW" or package.get("production_eligible") is not False:
        raise ValueError("auto-preparation rig input must remain NEEDS_REVIEW and production_eligible=false")
    pose = package["poses"][0]
    anchors = pose["anchors"]
    if any(item.get("verified") is not False for item in anchors.values()):
        raise ValueError("proposal anchors must not be silently verified")
    source = Path(pose["source"])
    left, top, right, bottom = pose["source_box"]
    width, height = right - left, bottom - top

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene["vebay_status"] = "NEEDS_REVIEW"
    scene["production_eligible"] = False
    scene["source_manifest"] = str(manifest_path)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 50
    scene.frame_start, scene.frame_end, scene.render.fps = 1, 48, 24

    armature = bpy.data.armatures.new(f"{package['character_id']}_DRAFT_ARMATURE")
    rig = bpy.data.objects.new(f"{package['character_id']}_DRAFT_RIG", armature)
    scene.collection.objects.link(rig)
    rig.show_in_front = True
    rig["status"] = "NEEDS_REVIEW"
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    def point(name: str) -> tuple[float, float, float]:
        x, y = anchors[name]["point"]
        return ((x - width / 2) / height * 4, 0.0, (height - y) / height * 4)

    chains = [
        ("spine", "root", "neck", None), ("head", "neck", "head", "spine"),
        ("left_upper_arm", "left_shoulder", "left_elbow", "spine"),
        ("left_lower_arm", "left_elbow", "left_wrist", "left_upper_arm"),
        ("right_upper_arm", "right_shoulder", "right_elbow", "spine"),
        ("right_lower_arm", "right_elbow", "right_wrist", "right_upper_arm"),
        ("left_upper_leg", "hip", "left_knee", "spine"),
        ("left_lower_leg", "left_knee", "left_ankle", "left_upper_leg"),
        ("right_upper_leg", "hip", "right_knee", "spine"),
        ("right_lower_leg", "right_knee", "right_ankle", "right_upper_leg"),
    ]
    created = {}
    for bone_name, head_name, tail_name, parent_name in chains:
        bone = armature.edit_bones.new(bone_name)
        bone.head, bone.tail = point(head_name), point(tail_name)
        if math.dist(bone.head, bone.tail) < .02:
            bone.tail.z += .05
        if parent_name:
            bone.parent = created[parent_name]
        created[bone_name] = bone
    bpy.ops.object.mode_set(mode="POSE")
    for bone in rig.pose.bones:
        bone.rotation_mode = "XYZ"
        bone["anchor_status"] = "NEEDS_REVIEW"
    # A short diagnostic motion makes bad pivots visible during review.
    for frame, spine_z, head_z in ((1, 0.0, 0.0), (16, .08, -.12), (32, -.05, .16), (48, 0.0, 0.0)):
        rig.pose.bones["spine"].rotation_euler.y = spine_z
        rig.pose.bones["spine"].keyframe_insert("rotation_euler", frame=frame)
        rig.pose.bones["head"].rotation_euler.y = head_z
        rig.pose.bones["head"].keyframe_insert("rotation_euler", frame=frame)
    bpy.ops.object.mode_set(mode="OBJECT")

    image = bpy.data.images.load(str(source), check_existing=True)
    empty = bpy.data.objects.new(f"{package['character_id']}_SOURCE_REFERENCE", None)
    empty.empty_display_type = "IMAGE"
    empty.data = image
    empty.empty_display_size = 4.0
    empty.color[3] = .45
    empty.location = (0, .05, 2)
    empty["reference_only"] = True
    scene.collection.objects.link(empty)

    camera_data = bpy.data.cameras.new("ReviewCamera")
    camera = bpy.data.objects.new("ReviewCamera", camera_data)
    scene.collection.objects.link(camera)
    camera.location, camera.rotation_euler = (0, -10, 2), (math.radians(90), 0, 0)
    camera_data.type, camera_data.ortho_scale = "ORTHO", 5.0
    scene.camera = camera
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    report = {"status": "NEEDS_REVIEW", "production_eligible": False, "blend": str(output),
              "bones": [item[0] for item in chains], "diagnostic_frames": [1, 16, 32, 48]}
    output.with_suffix(".rig_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    options = _arguments()
    build(options.manifest, options.output)
