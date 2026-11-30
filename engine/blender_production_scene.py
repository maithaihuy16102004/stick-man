"""Build and render the Blender environment pass for a production episode.

The episode package owns architecture, lighting, camera shots, format, and timing.
This module contains reusable geometry/rendering logic only.  Run with Blender:

  blender -b --python engine/blender_production_scene.py -- \
    --episode episodes/EP_ID [--sample-frames 1,166,334]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import textwrap
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.universal_scene_director import audit_shot_plan, compile_shot_plan


def rgb(value: str) -> tuple[float, float, float, float]:
    value = value.lstrip("#")
    if len(value) == 6:
        value += "ff"
    channels = [int(value[index:index + 2], 16) / 255 for index in range(0, 8, 2)]
    # Blender shader colors are scene-linear while episode manifests use sRGB hex.
    return tuple(channel if index == 3 else channel ** 2.2 for index, channel in enumerate(channels))


def material(name: str, color: str, roughness: float = .72, metallic: float = 0,
             noise_scale: float = 0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgb(color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "cutout" in name.lower() or "shadow" in name.lower():
        bsdf.inputs["Emission Color"].default_value = rgb(color)
        if "coat" in name.lower():
            bsdf.inputs["Emission Strength"].default_value = .30
        else:
            bsdf.inputs["Emission Strength"].default_value = .16 if "ink" not in name.lower() else .08
    if noise_scale:
        noise = mat.node_tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 5
        noise.inputs["Roughness"].default_value = .75
        bump = mat.node_tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .22
        bump.inputs["Distance"].default_value = .075
        mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        mat.node_tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def cube(name: str, location: tuple[float, float, float], dimensions: tuple[float, float, float],
         mat: bpy.types.Material, bevel: float = .04) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new("architectural bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    return obj


def cylinder(name: str, location: tuple[float, float, float], radius: float, depth: float,
             mat: bpy.types.Material, vertices: int = 48) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    bevel = obj.modifiers.new("edge bevel", "BEVEL")
    bevel.width = min(radius * .08, depth * .025)
    bevel.segments = 3
    return obj


def flat_polygon(name: str, points: list[tuple[float, float]], mat: bpy.types.Material,
                 layer_y: float = 0) -> bpy.types.Object:
    """Create a filled 2D cutout layer in Blender's X/Z plane."""
    vertices = [(x, layer_y, z) for x, z in points]
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vertices, [], [list(range(len(vertices)))])
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.rotation_mode = "QUATERNION"
    return obj


def flat_ellipse(name: str, width: float, height: float, mat: bpy.types.Material,
                 layer_y: float = 0, segments: int = 32) -> bpy.types.Object:
    points = [(0.0, 0.0)] + [
        (math.cos(index * math.tau / segments) * width * .5,
         math.sin(index * math.tau / segments) * height * .5)
        for index in range(segments)
    ]
    vertices = [(x, layer_y, z) for x, z in points]
    faces = [(0, index + 1, (index + 1) % segments + 1) for index in range(segments)]
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.rotation_mode = "QUATERNION"
    return obj


def flat_ribbon(name: str, width: float, mat: bpy.types.Material,
                layer_y: float = 0) -> bpy.types.Object:
    return flat_polygon(name, [(-width / 2, -.5), (width / 2, -.5),
                               (width / 2, .5), (-width / 2, .5)], mat, layer_y)


def place_flat_segment(obj: bpy.types.Object, start: Vector, end: Vector, frame: int) -> None:
    delta = end - start
    obj.location = (start + end) * .5
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    obj.scale = (1, 1, max(delta.length, .01))
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("rotation_quaternion", frame=frame)
    obj.keyframe_insert("scale", frame=frame)


def place_layer(obj: bpy.types.Object, location: Vector, frame: int,
                scale: tuple[float, float, float] | None = None,
                rotation_y: float | None = None) -> None:
    obj.location = location
    if scale is not None:
        obj.scale = scale
        obj.keyframe_insert("scale", frame=frame)
    if rotation_y is not None:
        obj.rotation_mode = "XYZ"
        obj.rotation_euler.y = rotation_y
        obj.keyframe_insert("rotation_euler", frame=frame)
    obj.keyframe_insert("location", frame=frame)


def _cue_at(cues: list[dict], time_sec: float) -> dict:
    left = cues[0]
    right = cues[-1]
    for cue in cues:
        if float(cue["time"]) <= time_sec:
            left = cue
        if float(cue["time"]) >= time_sec:
            right = cue
            break
    if left is right:
        return dict(left)
    span = max(.001, float(right["time"]) - float(left["time"]))
    t = max(0.0, min(1.0, (time_sec - float(left["time"])) / span))
    t = t * t * (3 - 2 * t)
    result = dict(left)
    result["pos"] = [float(a) + (float(b) - float(a)) * t for a, b in zip(left["pos"], right["pos"])]
    for key in ("torso_lean", "head_angle"):
        result[key] = float(left.get(key, 0)) + (float(right.get(key, 0)) - float(left.get(key, 0))) * t
    result["action"] = left.get("action", "HOLD")
    return result


def add_articulated_actor(actor: dict, scene: bpy.types.Scene, package: dict) -> dict:
    """Build a layered 2D cutout rig that lives in Blender world space."""
    actor_id = str(actor.get("character_id") or actor.get("actor_id") or "actor")
    dna = actor.get("dna") or {}
    costume = dna.get("costume") or {}
    coat = material(actor_id + " cutout coat", costume.get("frock_coat_color", "#282C31"), .96)
    shirt = material(actor_id + " cutout collar", costume.get("collar_color", "#ECE8DE"), .96)
    face = material(actor_id + " cutout face", "#E8D7BE", .96)
    ink = material(actor_id + " cutout ink", dna.get("hair_color", "#211A15"), .98)
    prop_mat = material(actor_id + " prop", actor.get("staging", {}).get("hand_held_prop", {}).get("color", "#4A3827"), .75)
    objects = {
        "left_upper_arm": flat_ribbon(actor_id + " CUTOUT left upper arm", .045, ink, .01),
        "left_forearm": flat_ribbon(actor_id + " CUTOUT left forearm", .04, ink, .01),
        "right_upper_arm": flat_ribbon(actor_id + " CUTOUT right upper arm", .045, ink, .01),
        "right_forearm": flat_ribbon(actor_id + " CUTOUT right forearm", .04, ink, .01),
        "left_thigh": flat_ribbon(actor_id + " CUTOUT left thigh", .055, ink, .015),
        "left_shin": flat_ribbon(actor_id + " CUTOUT left shin", .048, ink, .015),
        "right_thigh": flat_ribbon(actor_id + " CUTOUT right thigh", .055, ink, .015),
        "right_shin": flat_ribbon(actor_id + " CUTOUT right shin", .048, ink, .015),
        "torso": flat_polygon(actor_id + " CUTOUT frock coat",
                               [(-.24, -.38), (.24, -.38), (.20, .34), (-.20, .34)], coat, 0),
        "collar": flat_polygon(actor_id + " CUTOUT collar",
                                [(-.12, -.03), (.12, -.03), (.07, .11), (-.07, .11)], shirt, -.012),
        "head_outline": flat_ellipse(actor_id + " CUTOUT head outline", .60, .69, ink, 0),
        "head": flat_ellipse(actor_id + " CUTOUT oval head", .54, .63, face, -.014),
        "hair": flat_polygon(actor_id + " CUTOUT side parted hair",
                              [(-.27, .10), (-.22, .28), (-.04, .34), (.25, .23), (.18, .11), (.02, .16)], ink, -.025),
        "mustache": flat_polygon(actor_id + " CUTOUT period mustache",
                                  [(-.15, .025), (-.03, .055), (0, .025), (.03, .055), (.15, .025), (.11, -.035), (0, -.01), (-.11, -.035)], ink, -.034),
        "left_eye": flat_ellipse(actor_id + " CUTOUT left eye", .045, .055, ink, -.035, 16),
        "right_eye": flat_ellipse(actor_id + " CUTOUT right eye", .045, .055, ink, -.035, 16),
        "left_brow": flat_ribbon(actor_id + " CUTOUT left brow", .025, ink, -.036),
        "right_brow": flat_ribbon(actor_id + " CUTOUT right brow", .025, ink, -.036),
        "left_hand": flat_ellipse(actor_id + " CUTOUT left hand", .10, .10, face, -.018, 20),
        "right_hand": flat_ellipse(actor_id + " CUTOUT right hand", .10, .10, face, -.018, 20),
        "portfolio": flat_polygon(actor_id + " CUTOUT portfolio",
                                   [(-.23, -.31), (.23, -.31), (.23, .31), (-.23, .31)], prop_mat, -.02),
        "contact_shadow": flat_ellipse(actor_id + " contact shadow", .80, .18,
                                       material(actor_id + " shadow", "#0B0D10", 1), .04, 28),
    }
    objects["contact_shadow"].rotation_mode = "XYZ"
    objects["contact_shadow"].rotation_euler.x = math.radians(90)
    for obj in objects.values():
        obj["vebay_rig_id"] = actor_id
        obj["vebay_rig_space"] = "BLENDER_WORLD_3D"
        obj["vebay_visual_method"] = "LAYERED_VECTOR_CUTOUT"

    cues = actor.get("performance_cues") or []
    if not cues:
        raise ValueError(f"actor {actor_id}: performance_cues is required")
    interactive = package.get("interactive_objects") or []
    if isinstance(interactive, dict):
        interactive = [interactive]
    interaction_target = None
    interaction_start = None
    interaction_end = None
    if interactive:
        target_values = interactive[0].get("world_pos")
        if target_values:
            interaction_target = Vector((float(target_values[0]) - .9, -float(target_values[2]) - 1.2, .02))
            active_cues = [cue for cue in cues if "READ" in str(cue.get("eyeline", "")) or
                           "APPROACH" in str(cue.get("action", ""))]
            recovery_cues = [cue for cue in cues if "RESOLUTE" in str(cue.get("action", ""))]
            if active_cues:
                interaction_start = float(active_cues[0]["time"]) - 1.0
                interaction_end = float(recovery_cues[0]["time"]) if recovery_cues else scene.frame_end / scene.render.fps
    sample_step = max(1, round(scene.render.fps / 12))
    for frame in range(scene.frame_start, scene.frame_end + 1, sample_step):
        time_sec = (frame - 1) / scene.render.fps
        cue = _cue_at(cues, time_sec)
        x, _, source_depth = [float(v) for v in cue["pos"]]
        base = Vector((x, -source_depth, .02))
        if interaction_target is not None and interaction_start is not None and time_sec >= interaction_start:
            enter = min(1.0, max(0.0, (time_sec - interaction_start) / .8))
            leave = 1.0
            if interaction_end is not None and time_sec > interaction_end - .8:
                leave = min(1.0, max(0.0, (interaction_end - time_sec) / .8))
            blend = (enter * enter * (3 - 2 * enter)) * (leave * leave * (3 - 2 * leave))
            base = base.lerp(interaction_target, blend)
        phase = time_sec * math.tau * 1.55
        moving = cue.get("action") in {"WALK", "SLOW_DOWN", "APPROACH_AND_LEAN_IN"}
        gait = math.sin(phase) * (.30 if moving else .025)
        step_lift = max(0, math.sin(phase)) * (.10 if moving else 0)
        counter = math.sin(phase + math.pi / 2) * (.08 if moving else .018)
        lean = math.radians(float(cue.get("torso_lean", 0)))
        attention = 1.0 if "PILLAR" in str(cue.get("eyeline", "")) or "READING" in str(cue.get("eyeline", "")) else 0
        hip = base + Vector((counter * .16, 0, .93 + abs(math.sin(phase)) * (.025 if moving else .006)))
        shoulder = hip + Vector((math.sin(lean) * .58, 0, math.cos(lean) * .58))
        head_center = shoulder + Vector((math.sin(float(cue.get("head_angle", 0))) * .15, 0, .48))
        left_knee = base + Vector((-.16 + gait * .20, .02, .52))
        right_knee = base + Vector((.16 - gait * .20, -.02, .52))
        left_foot = base + Vector((-.20 + gait * .42, -.04, .04 + step_lift))
        right_foot = base + Vector((.20 - gait * .42, .04, .04 + max(0, -math.sin(phase)) * (.10 if moving else 0)))
        left_shoulder = shoulder + Vector((-.23, 0, -.03))
        right_shoulder = shoulder + Vector((.23, 0, -.03))
        clutch = "CLUTCH" in str(cue.get("action", "")) or "LEAN_IN" in str(cue.get("action", ""))
        anticipation = math.sin(min(1.0, max(0.0, (time_sec - float(cue["time"])) * 2.5)) * math.pi) * .08
        left_elbow = shoulder + Vector((-.38 + attention * .10, -.01, -.27 + gait * .16))
        left_hand = shoulder + Vector((-.20 if clutch else -.48, -.02, -.54 + anticipation))
        right_elbow = shoulder + Vector((.38 + attention * .12, .01, -.27 - gait * .16))
        right_hand = shoulder + Vector((.19 if clutch else .48 + attention * .14, -.02, -.50 + anticipation))
        place_flat_segment(objects["left_upper_arm"], left_shoulder, left_elbow, frame)
        place_flat_segment(objects["left_forearm"], left_elbow, left_hand, frame)
        place_flat_segment(objects["right_upper_arm"], right_shoulder, right_elbow, frame)
        place_flat_segment(objects["right_forearm"], right_elbow, right_hand, frame)
        place_flat_segment(objects["left_thigh"], hip + Vector((-.12, 0, 0)), left_knee, frame)
        place_flat_segment(objects["left_shin"], left_knee, left_foot, frame)
        place_flat_segment(objects["right_thigh"], hip + Vector((.12, 0, 0)), right_knee, frame)
        place_flat_segment(objects["right_shin"], right_knee, right_foot, frame)
        torso_center = (hip + shoulder) * .5
        torso_angle = (shoulder - hip).to_track_quat("Z", "Y")
        objects["torso"].location = torso_center
        objects["torso"].rotation_quaternion = torso_angle
        objects["torso"].keyframe_insert("location", frame=frame)
        objects["torso"].keyframe_insert("rotation_quaternion", frame=frame)
        place_layer(objects["collar"], shoulder + Vector((0, -.012, -.02)), frame)
        face_shift = float(cue.get("head_angle", 0)) * .26 + attention * .025
        for key in ("head_outline", "head", "hair"):
            place_layer(objects[key], head_center, frame)
        place_layer(objects["mustache"], head_center + Vector((face_shift, -.034, -.07)), frame)
        place_layer(objects["left_eye"], head_center + Vector((-.085 + face_shift, -.035, .055)), frame)
        place_layer(objects["right_eye"], head_center + Vector((.085 + face_shift, -.035, .055)), frame)
        brow_tilt = math.radians(-12 if attention else 5)
        left_brow_start = head_center + Vector((-.13 + face_shift, -.036, .14))
        left_brow_end = head_center + Vector((-.045 + face_shift, -.036, .12 + math.sin(brow_tilt) * .05))
        right_brow_start = head_center + Vector((.045 + face_shift, -.036, .12 + math.sin(brow_tilt) * .05))
        right_brow_end = head_center + Vector((.13 + face_shift, -.036, .14))
        place_flat_segment(objects["left_brow"], left_brow_start, left_brow_end, frame)
        place_flat_segment(objects["right_brow"], right_brow_start, right_brow_end, frame)
        place_layer(objects["left_hand"], left_hand + Vector((0, -.018, 0)), frame)
        place_layer(objects["right_hand"], right_hand + Vector((0, -.018, 0)), frame)
        place_layer(objects["portfolio"], left_hand + Vector((.08, -.02, -.18)), frame,
                    rotation_y=math.radians(-7 if clutch else 3))
        place_layer(objects["contact_shadow"], base + Vector((0, .04, .015)), frame,
                    scale=(1 + abs(gait) * .15, 1, 1))
    return {
        "actor_id": actor_id,
        "rig_type": "LAYERED_VECTOR_CUTOUT_2_5D",
        "render_objects": len(objects),
        "identity_source": "episode procedural character specification",
        "character_sheet_status": "MISSING",
        "likeness_cues": ["oval head", dna.get("hair_style"), dna.get("facial_hair"),
                          costume.get("model"), "artist portfolio"],
    }


def add_crowd_field(package: dict, scene: bpy.types.Scene) -> list[dict]:
    field = package.get("crowd_field") or {}
    citizens = field.get("citizens") or []
    states = field.get("timeline_states") or []
    if not field.get("enabled") or not citizens or not states:
        return []
    crowd_face = material("crowd cutout face", "#D9C6AA", .96)
    crowd_ink = material("crowd cutout ink", "#171A1D", .98)
    results = []
    anchor = Vector((3.2, -1.8, 0))
    for index, citizen in enumerate(citizens):
        cloth = material(citizen["id"] + " cutout cloth", citizen.get("color", "#303030"), .96)
        height_scale = max(.82, min(1.13, float(citizen.get("height_px", 178)) / 178))
        width_variant = .20 + (index % 4) * .025
        body = flat_polygon(citizen["id"] + " CUTOUT coat",
                            [(-width_variant, -.34), (width_variant, -.34),
                             (width_variant * .82, .31), (-width_variant * .82, .31)], cloth)
        head = flat_ellipse(citizen["id"] + " CUTOUT head", .39 + (index % 3) * .025,
                            .43 + (index % 2) * .035, crowd_face, -.012)
        left_arm = flat_ribbon(citizen["id"] + " CUTOUT left arm", .038 + (index % 2) * .008, crowd_ink, .01)
        right_arm = flat_ribbon(citizen["id"] + " CUTOUT right arm", .038 + ((index + 1) % 2) * .008, crowd_ink, .01)
        left_leg = flat_ribbon(citizen["id"] + " CUTOUT left leg", .045, crowd_ink, .015)
        right_leg = flat_ribbon(citizen["id"] + " CUTOUT right leg", .045, crowd_ink, .015)
        hat_type = str(citizen.get("hat", "NONE"))
        hat_points = {
            "TOPHAT": [(-.18, -.05), (.18, -.05), (.14, .24), (-.14, .24)],
            "CAP": [(-.20, -.04), (.18, -.04), (.10, .11), (-.14, .13)],
            "FLATCAP": [(-.20, -.04), (.20, -.04), (.14, .08), (-.12, .10)],
            "OFFICER": [(-.18, -.04), (.21, -.04), (.12, .13), (-.13, .13)],
            "PICKELHAUBE": [(-.17, -.05), (.17, -.05), (.11, .16), (0, .29), (-.11, .16)],
        }.get(hat_type, [(-.19, -.05), (.19, -.05), (.13, .12), (-.13, .12)])
        hat = flat_polygon(citizen["id"] + " CUTOUT " + hat_type.lower(), hat_points, crowd_ink, -.022)
        eye = flat_ellipse(citizen["id"] + " CUTOUT gaze", .035, .045, crowd_ink, -.025, 12)
        angle = (index / max(1, len(citizens))) * math.tau
        initial = Vector((float(citizen["base_x"]), -float(citizen["base_z"]), 0))
        sample_step = max(1, round(scene.render.fps / 6))
        for frame in range(scene.frame_start, scene.frame_end + 1, sample_step):
            time_sec = (frame - 1) / scene.render.fps
            state_index = max(index_state for index_state, state in enumerate(states)
                              if float(state["t_start"]) <= time_sec)
            state = states[state_index]
            radius = float(state.get("cluster_radius", 5.5))
            target = anchor + Vector((math.cos(angle) * radius * .52, abs(math.sin(angle)) * radius * .34 + .55, 0))
            blend = min(1.0, state_index / max(1, len(states) - 2))
            sparse_initial = initial if index < 4 else Vector((14 + index, 6, 0))
            base = sparse_initial.lerp(target, blend)
            idle_phase = index * 1.73 + time_sec * (1.2 + (index % 5) * .13)
            sway = math.sin(idle_phase) * (.035 + (index % 3) * .008)
            bob = abs(math.sin(idle_phase * .7)) * .018
            hip = base + Vector((0, 0, .77 * height_scale + bob))
            shoulder = base + Vector((sway, 0, 1.34 * height_scale + bob))
            body.location = (hip + shoulder) * .5
            body.rotation_quaternion = (shoulder - hip).to_track_quat("Z", "Y")
            body.scale = (1, 1, height_scale)
            body.keyframe_insert("location", frame=frame)
            body.keyframe_insert("rotation_quaternion", frame=frame)
            body.keyframe_insert("scale", frame=frame)
            cheering = state.get("state") == "PATRIOTIC_CHEER"
            gesture = .48 if cheering else (-.40 + math.sin(idle_phase) * .06)
            left_hand = shoulder + Vector((.38, 0, gesture))
            right_hand = shoulder + Vector((-.36, 0, gesture * (.7 + (index % 3) * .12)))
            place_flat_segment(left_arm, shoulder + Vector((.17, 0, -.02)), left_hand, frame)
            place_flat_segment(right_arm, shoulder + Vector((-.17, 0, -.02)), right_hand, frame)
            step = math.sin(idle_phase * 1.2) * (.10 if state.get("state") in {"PASSING", "SURGING"} else .025)
            place_flat_segment(left_leg, hip + Vector((-.10, 0, 0)), base + Vector((-.14 + step, 0, .03)), frame)
            place_flat_segment(right_leg, hip + Vector((.10, 0, 0)), base + Vector((.14 - step, 0, .03)), frame)
            head_location = base + Vector((sway, 0, 1.61 * height_scale + bob))
            place_layer(head, head_location, frame)
            gaze_shift = math.cos(angle) * .045 * float(state.get("attention_ratio", .2))
            place_layer(eye, head_location + Vector((gaze_shift, -.025, .02)), frame)
            place_layer(hat, left_hand + Vector((0, 0, .10)) if cheering else head_location + Vector((0, 0, .22)),
                        frame, scale=(0, 0, 0) if hat_type == "NONE" else (1, 1, 1))
        results.append({
            "actor_id": citizen["id"], "rig_type": "VARIED_LAYERED_CUTOUT_CROWD",
            "render_objects": 8, "variation_seed": index,
            "variation": {"height": height_scale, "silhouette_width": width_variant,
                          "hat": hat_type, "phase": round(index * 1.73, 3)},
        })
    return results


def arch_curve(name: str, center_x: float, facade_y: float, spring_z: float, radius: float,
               mat: bpy.types.Material) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .32
    curve.bevel_resolution = 4
    spline = curve.splines.new("POLY")
    count = 33
    spline.points.add(count - 1)
    for index in range(count):
        angle = math.pi * index / (count - 1)
        spline.points[index].co = (
            center_x + radius * math.cos(angle),
            facade_y,
            spring_z + radius * math.sin(angle),
            1,
        )
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def add_statue(name: str, x: float, y: float, bronze: bpy.types.Material,
               stone: bpy.types.Material) -> None:
    cube(name + " pedestal", (x, y, 2.0), (1.5, 1.4, 2.4), stone, .07)
    cylinder(name + " torso", (x, y, 4.15), .43, 2.15, bronze, 24)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.38, location=(x, y, 5.46))
    bpy.context.object.name = name + " head"
    bpy.context.object.data.materials.append(bronze)
    for side in (-1, 1):
        arm = cylinder(name + f" arm {side}", (x + side * .42, y, 4.2), .12, 1.55, bronze, 20)
        arm.rotation_euler.y = math.radians(12 * side)


def add_lion(name: str, x: float, y: float, bronze: bpy.types.Material,
             stone: bpy.types.Material) -> None:
    cube(name + " plinth", (x, y, .65), (2.35, 2.7, 1.3), stone, .08)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(x, y, 1.65))
    body = bpy.context.object
    body.name = name + " body"
    body.scale = (1.05, 1.45, .68)
    body.data.materials.append(bronze)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.58, location=(x, y - .85, 2.05))
    bpy.context.object.name = name + " head"
    bpy.context.object.data.materials.append(bronze)


def configure_scene(package: dict, episode: Path, scale: int) -> bpy.types.Scene:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        if collection.name != "Collection":
            bpy.data.collections.remove(collection)

    scene = bpy.context.scene
    engine_items = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_items else "BLENDER_EEVEE"
    scene.render.resolution_x = int(package["scene_world"]["dimensions"]["width"])
    scene.render.resolution_y = int(package["scene_world"]["dimensions"]["height"])
    scene.render.resolution_percentage = scale
    scene.render.fps = int(package["fps"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 35
    scene.view_settings.look = "AgX - Medium High Contrast"

    total_frames = round(float(package["total_sequence_duration_seconds"]) * scene.render.fps)
    scene.frame_start = 1
    scene.frame_end = total_frames

    env = package["scene_world"]["threejs_environment"]
    architecture = env["architecture"]
    ground = package["scene_world"]["ground_plane"]
    stone = material("Kellheim limestone", architecture["stone_color"], .67, 0, 5)
    dark_stone = material("loggia shadow stone", architecture["shadow_stone_color"], .9, 0, 7)
    cobble = material("wet granite cobblestone", ground["primary_color"], .38, .08, 34)
    bronze = material("aged bronze", "#26372F", .3, .82, 7)
    paper = material("mobilization paper", env["street_furniture"]["litfass_pillar"]["placard_color"], .9)
    pillar_mat = material("Litfass pillar", env["street_furniture"]["litfass_pillar"]["color"], .8, .04, 8)

    cube("Odeonsplatz cobblestone", (0, 1.5, -.22), (46, 38, .44), cobble, .02)
    # Ground articulation follows the declared cobblestone material and wet
    # reflectivity; it adds scale/depth without inventing unrelated props.
    grout = material("cobblestone grout", ground.get("mortar_color", "#181716"), .92)
    for row in range(-7, 9):
        y = row * 1.65 + (0.45 if row % 2 else 0)
        cube(f"cobble course {row + 8}", (0, y, .015), (35, .025, .018), grout, 0)
    wetness = float(ground.get("reflectivity", 0))
    if wetness > .15:
        puddle = material("shallow rain reflection", "#394854", .12, .22)
        for index, (x, y, width, depth) in enumerate(((-5.5, -1.8, 3.8, .65),
                                                       (4.8, 4.2, 2.6, .48),
                                                       (10.5, -.4, 4.4, .55))):
            patch = flat_ellipse(f"contextual wet patch {index + 1}", width, depth, puddle, -.01, 40)
            patch.location = (x, y, .025)
            patch.rotation_euler.x = math.radians(90)
    for index, (width, depth, height, y) in enumerate(((28, 5.4, .42, 4.0), (26.5, 4.4, .42, 5.0), (25, 3.4, .42, 6.0))):
        cube(f"Feldherrnhalle step {index + 1}", (0, y, height * (index + .5)),
             (width, depth, height), stone, .035)

    facade_y = -float(architecture.get("z_facade", -4.5))
    cube("loggia deep rear", (0, facade_y + 5.3, 5.5), (24.8, .9, 11), dark_stone, .07)
    cube("loggia ceiling", (0, facade_y + 2.8, 10.35), (25, 6.1, .65), dark_stone, .05)
    cube("entablature lower", (0, facade_y, 10.25), (25.2, 1.35, 1.25), stone, .08)
    cube("entablature upper", (0, facade_y + .05, 11.15), (26.3, 1.65, .58), stone, .06)
    cube("attic wall", (0, facade_y + .25, 12.15), (24.4, 1.4, 1.45), stone, .06)

    for spec in architecture["columns"]:
        x = float(spec["x"])
        radius = float(spec["radius"])
        height = float(spec["height"])
        cylinder(spec["id"], (x, facade_y - .15, 1.5 + height / 2), radius, height, stone, 64)
        cube(spec["id"] + " base", (x, facade_y - .15, 1.72), (radius * 2.55, 1.35, .52), stone, .05)
        cube(spec["id"] + " capital", (x, facade_y - .15, 1.5 + height),
             (radius * 2.8, 1.45, .65), stone, .06)

    for spec in architecture["arches"]:
        radius = float(spec.get("apex_radius", spec.get("radius", spec["width"] / 2)))
        spring = float(spec.get("base_y", 1.5)) + float(spec["height"]) - radius
        arch_curve(spec["id"], float(spec["x"]), facade_y - .2, spring, radius, stone)
        cube(spec["id"] + " left pier", (float(spec["x"]) - radius, facade_y - .2, spring / 2),
             (.66, .8, spring), stone, .04)
        cube(spec["id"] + " right pier", (float(spec["x"]) + radius, facade_y - .2, spring / 2),
             (.66, .8, spring), stone, .04)

    for index, spec in enumerate(architecture.get("statues", [])):
        pos = spec.get("pos") or ([-5.8, 1.8, -7.7] if spec["side"] == "LEFT" else [5.8, 1.8, -7.7])
        add_statue(f"commander statue {index + 1}", float(pos[0]), -float(pos[2]), bronze, dark_stone)
    for index, spec in enumerate(architecture.get("lions", [])):
        pos = spec["pos"]
        add_lion(f"bronze lion {index + 1}", float(pos[0]), -float(pos[2]), bronze, dark_stone)

    lp = env["street_furniture"]["litfass_pillar"]
    lp_x, _, lp_z = lp["pos"]
    lp_y = -float(lp_z)
    cylinder(lp["id"], (float(lp_x), lp_y, float(lp["height"]) / 2),
             float(lp["radius"]), float(lp["height"]), pillar_mat, 64)
    cylinder(lp["id"] + " cap", (float(lp_x), lp_y, float(lp["height"]) + .14),
             float(lp["radius"]) * 1.13, .28, dark_stone, 64)
    placard = cube("royal mobilization placard", (float(lp_x), lp_y - float(lp["radius"]) - .025, 1.78),
                   (1.15, .035, 1.58), paper, .015)
    placard.rotation_euler.z = math.radians(-2)
    ink = material("placard ink", "#171512", .9)
    notice = package.get("interactive_objects") or {}
    if isinstance(notice, list):
        notice = notice[0] if notice else {}
    headline = str(notice.get("headline_text") or notice.get("canonical_name") or "NOTICE")
    source = notice.get("text_source") or {}
    if not source.get("url"):
        raise ValueError("interactive document text requires text_source.url")
    placard_lines = [str(notice.get("document_title") or "BEKANNTMACHUNG")]
    placard_lines.extend(textwrap.wrap(headline, width=27, break_long_words=False))
    if notice.get("document_date"):
        placard_lines.append(str(notice["document_date"]))
    if len(placard_lines) > 7:
        raise ValueError("interactive document exceeds seven readable placard lines")
    font_path = Path("C:/Windows/Fonts/timesbd.ttf")
    font = bpy.data.fonts.load(str(font_path)) if font_path.is_file() else None
    line_spacing = 1.20 / max(1, len(placard_lines) - 1)
    for index, line in enumerate(placard_lines):
        font_curve = bpy.data.curves.new(f"placard line {index + 1}", "FONT")
        font_curve.body = line
        font_curve.align_x = "CENTER"
        font_curve.align_y = "CENTER"
        font_curve.size = min(.135 if index else .115, 1.17 / max(1, len(line)))
        font_curve.extrude = .003
        if font is not None:
            font_curve.font = font
        text = bpy.data.objects.new(f"placard line {index + 1}", font_curve)
        bpy.context.collection.objects.link(text)
        text.location = (float(lp_x), lp_y - float(lp["radius"]) - .052, 2.31 - index * line_spacing)
        text.rotation_euler.x = math.radians(90)
        text.data.materials.append(ink)
        text["text_source_url"] = str(source["url"])

    actor_rigs = [add_articulated_actor(actor, scene, package) for actor in package.get("actors", [])]
    crowd_rigs = add_crowd_field(package, scene)
    scene["vebay_actor_rigs"] = json.dumps(actor_rigs, ensure_ascii=False)
    scene["vebay_crowd_rigs"] = json.dumps(crowd_rigs, ensure_ascii=False)

    world = bpy.data.worlds.new("August 1914 overcast sky")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = rgb(env["lighting"]["sky_ambient"]["color"])
    background.inputs["Strength"].default_value = .45
    scene.world = world
    scene.world.color = rgb(env["lighting"]["sky_ambient"]["color"])[:3]

    sun_spec = env["lighting"]["sun"]
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 14))
    sun = bpy.context.object
    sun.name = "August sun"
    sun.data.energy = float(sun_spec["intensity"]) * 2.0
    sun.data.color = rgb(sun_spec["color"])[:3]
    sun.rotation_euler = (math.radians(34), math.radians(-18), math.radians(-42))
    sun.data.angle = math.radians(7)
    bpy.ops.object.light_add(type="AREA", location=(-8, -5, 10))
    fill = bpy.context.object
    fill.name = "sky fill"
    fill.data.energy = 1100
    fill.data.shape = "DISK"
    fill.data.size = 10
    fill.data.color = rgb(env["lighting"]["sky_ambient"]["color"])[:3]
    fill.rotation_euler = (math.radians(24), 0, math.radians(-25))

    bpy.ops.object.light_add(type="AREA", location=(0, -7, 6.5))
    character_key = bpy.context.object
    character_key.name = "character separation key"
    character_key.data.energy = 850
    character_key.data.shape = "DISK"
    character_key.data.size = 5.5
    character_key.data.color = rgb("#F2D9B8")[:3]
    character_key.rotation_euler = (math.radians(28), 0, 0)

    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = "PRODUCTION_CAMERA"
    camera.data.sensor_width = 36
    camera.data.sensor_height = 36
    camera.data.sensor_fit = "VERTICAL"
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = 16
    camera.data.dof.aperture_fstop = 5.6
    scene.camera = camera

    def mapped(values: list[float]) -> Vector:
        return Vector((float(values[0]), -float(values[2]), float(values[1])))

    shot_plan = compile_shot_plan(package)
    shot_plan_audit = audit_shot_plan(shot_plan)
    scene["vebay_shot_plan"] = json.dumps([
        {"shot_id": item["shot_id"], "camera_solution": item["camera_solution"],
         "visual_grammar": item["visual_grammar"]} for item in shot_plan
    ])
    scene["vebay_shot_plan_audit"] = json.dumps(shot_plan_audit)
    for shot in shot_plan:
        start = round(float(shot["time_range"][0]) * scene.render.fps) + 1
        end = max(start, round(float(shot["time_range"][1]) * scene.render.fps))
        for frame, pos_key, target_key in ((start, "start_pos", "start_tgt"), (end, "end_pos", "end_tgt")):
            solved = shot.get("camera_solution") != "DECLARED_CAMERA"
            camera.location = Vector(shot["camera"][pos_key]) if solved else mapped(shot["camera"][pos_key])
            target = Vector(shot["camera"][target_key]) if solved else mapped(shot["camera"][target_key])
            camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
            camera.data.lens = 36 / (2 * math.tan(math.radians(float(shot["camera"]["fov"])) / 2))
            camera.keyframe_insert("location", frame=frame)
            camera.keyframe_insert("rotation_euler", frame=frame)
            camera.data.keyframe_insert("lens", frame=frame)
        scene.timeline_markers.new(shot["shot_id"], frame=start)

    for animated in (camera, camera.data):
        action = getattr(getattr(animated, "animation_data", None), "action", None)
        for curve in getattr(action, "fcurves", []):
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"

    scene.render.filepath = str(episode / "renders" / "blender_master_frames" / "frame_")
    return scene


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--sample-frames", default="")
    parser.add_argument("--preview-ranges", default="",
                        help="comma-separated inclusive source frame ranges, rendered to a contiguous preview sequence")
    parser.add_argument("--render-scale", type=int, default=100)
    parser.add_argument("--force", action="store_true", help="replace existing requested frame files")
    args = parser.parse_args(argv)
    episode = args.episode.resolve()
    package_path = episode / "motioncanvas_package.json"
    package = json.loads(package_path.read_text(encoding="utf-8"))
    if not 1 <= args.render_scale <= 100:
        raise ValueError("render scale must be between 1 and 100")
    scene = configure_scene(package, episode, args.render_scale)

    renders = episode / "renders"
    previews = renders / "blender_master_preview"
    frames = renders / "blender_master_frames"
    previews.mkdir(parents=True, exist_ok=True)
    frames.mkdir(parents=True, exist_ok=True)
    blend_path = renders / "blender_master_scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    preview_sequence = False
    source_ranges = []
    if args.preview_ranges:
        preview_sequence = True
        indices = []
        for token in args.preview_ranges.split(","):
            start_text, end_text = token.split("-", 1)
            start, end = int(start_text), int(end_text)
            if start > end:
                raise ValueError(f"preview range start exceeds end: {token}")
            source_ranges.append([start, end])
            indices.extend(range(start, end + 1))
        output = renders / "blender_master_visual_preview" / "frames"
        output.mkdir(parents=True, exist_ok=True)
    elif args.sample_frames:
        indices = [int(value) for value in args.sample_frames.split(",") if value.strip()]
        output = previews
    else:
        indices = list(range(scene.frame_start, scene.frame_end + 1))
        output = frames
    for sequence_index, frame in enumerate(indices, start=1):
        if frame < scene.frame_start or frame > scene.frame_end:
            raise ValueError(f"frame outside production range: {frame}")
        target_number = sequence_index if preview_sequence else frame
        target = output / f"frame_{target_number:04d}.png"
        if not args.force and target.is_file() and target.stat().st_size > 1000:
            continue
        scene.frame_set(frame)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)

    report = {
        "status": "PASS",
        "evidence": {
            "blender_version": bpy.app.version_string,
            "blend_file": str(blend_path.relative_to(episode)),
            "package_sha256": hashlib.sha256(package_path.read_bytes()).hexdigest(),
            "render_engine": scene.render.engine,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "fps": scene.render.fps,
            "frame_range": [scene.frame_start, scene.frame_end],
            "rendered_frames": indices if len(indices) <= 40 else {
                "count": len(indices), "source_ranges": source_ranges,
                "contiguous_preview_sequence": preview_sequence,
            },
            "camera_markers": [{"name": marker.name, "frame": marker.frame} for marker in scene.timeline_markers],
            "shot_plan": json.loads(scene.get("vebay_shot_plan", "[]")),
            "shot_plan_audit": json.loads(scene.get("vebay_shot_plan_audit", "{}")),
            "scene_objects": len(scene.objects),
            "actor_rigs": json.loads(scene.get("vebay_actor_rigs", "[]")),
            "crowd_rigs": json.loads(scene.get("vebay_crowd_rigs", "[]")),
            "master_scene_owns": [
                "environment", "character_rigs", "character_acting", "crowd_animation",
                "camera", "lighting", "materials", "depth", "occlusion", "shadows",
            ],
            "acceptance_stage": "TECHNICAL_PASS",
            "artistic_review": "REQUIRED",
        },
    }
    logs = episode / "logs"
    logs.mkdir(exist_ok=True)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    (logs / "blender_render_log.json").write_text(payload, encoding="utf-8")
    reports = episode / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "blender_render_log.json").write_text(payload, encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
