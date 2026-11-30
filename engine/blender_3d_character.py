"""Reusable stylized 3D stick-character renderer for Blender.

One actor instance is built per character ID and reused across every shot, so
face, hair, palette and proportions cannot drift from scene to scene.
"""
from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Vector
if __package__:
    from .character_surface import surface_depth
else:
    from character_surface import surface_depth


def _color(value: Any, fallback: tuple[float, float, float]) -> tuple[float, float, float]:
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        vals = [float(value[i]) for i in range(3)]
        if max(vals) > 1:
            vals = [v / 255 for v in vals]
        return tuple(max(0.0, min(1.0, v)) for v in vals)
    return fallback


def _number(mapping: Any, key: str, fallback: float, low: float, high: float) -> float:
    try:
        value = float(mapping.get(key, fallback)) if isinstance(mapping, dict) else fallback
    except (TypeError, ValueError):
        value = fallback
    return max(low, min(high, value))


def _material(name: str, color: tuple[float, float, float], roughness: float = .62,
              emission: float = 0.0) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Color"].default_value = (*color, 1)
    bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def _link(obj: bpy.types.Object, collection: bpy.types.Collection) -> bpy.types.Object:
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def _sphere(name: str, mat: bpy.types.Material, collection: bpy.types.Collection,
            segments: int = 32) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=max(12, segments // 2), radius=1)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return _link(obj, collection)


def _segment(name: str, mat: bpy.types.Material, collection: bpy.types.Collection) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return _link(obj, collection)


def _block(name: str, mat: bpy.types.Material, collection: bpy.types.Collection) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("rounded", "BEVEL")
    bevel.width = .16
    bevel.segments = 3
    return _link(obj, collection)


def _cone(name: str, mat: bpy.types.Material, collection: bpy.types.Collection) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=1, radius2=.12, depth=2)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return _link(obj, collection)


def _tailored_torso(name: str, mat: bpy.types.Material,
                    collection: bpy.types.Collection) -> bpy.types.Object:
    """Create a reusable rounded, tapered shirt mesh instead of a scaled ball."""
    segments = 32
    rings = [(-1.0, .66, .78), (-.82, .78, .88), (.42, 1.0, 1.0),
             (.82, .92, .92), (1.0, .72, .82)]
    vertices = []
    for z, rx, ry in rings:
        for index in range(segments):
            angle = math.tau * index / segments
            vertices.append((math.cos(angle) * rx, math.sin(angle) * ry, z))
    faces = []
    for ring in range(len(rings) - 1):
        for index in range(segments):
            nxt = (index + 1) % segments
            a = ring * segments + index
            b = ring * segments + nxt
            c = (ring + 1) * segments + nxt
            d = (ring + 1) * segments + index
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(segments))))
    top = (len(rings) - 1) * segments
    faces.append(tuple(top + index for index in range(segments)))
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bevel = obj.modifiers.new("soft garment edge", "BEVEL")
    bevel.width = .08
    bevel.segments = 3
    return _link(obj, collection)


def _set_segment(obj: bpy.types.Object, a: Vector, b: Vector, radius: float) -> None:
    delta = b - a
    length = max(.001, delta.length)
    obj.location = (a + b) * .5
    obj.scale = (radius, radius, length * .5)
    obj.rotation_euler = delta.to_track_quat("Z", "Y").to_euler()


def _identity(timeline: dict, character_id: str) -> dict:
    identities = timeline.get("scene", {}).get("character_identities", {})
    value = identities.get(character_id, {}) if isinstance(identities, dict) else {}
    return value if isinstance(value, dict) else {}


def _knee(hip: Vector, ankle: Vector, pole: Vector, length: float = .47) -> Vector:
    """Two-bone solution; bend in the movement plane, never sideways."""
    delta = ankle - hip
    distance = max(.0001, delta.length)
    axis = delta / distance
    bend = pole - axis * pole.dot(axis)
    if bend.length < .0001:
        bend = Vector((0, 1, 0))
    bend.normalize()
    height = math.sqrt(max(0.0, length * length - min(distance, length * 2) ** 2 / 4))
    return (hip + ankle) * .5 + bend * height


def build_actors(timeline: dict) -> dict[str, dict[str, Any]]:
    collection = bpy.data.collections.new("VEBAY_3D_CHARACTERS")
    bpy.context.scene.collection.children.link(collection)
    actors: dict[str, dict[str, Any]] = {}
    for character_id in timeline.get("characters", {}):
        identity = _identity(timeline, character_id)
        colors = identity.get("colors", {}) if isinstance(identity.get("colors"), dict) else {}
        skin = _material(character_id + " skin", _color(colors.get("skin"), (1.0, .72, .52)), .72)
        hair = _material(character_id + " hair", _color(colors.get("hair"), (.025, .022, .03)), .48)
        shirt = _material(character_id + " shirt", _color(colors.get("shirt"), (.12, .46, .82)), .58)
        accent = _material(character_id + " accent", _color(colors.get("accent"), (.05, .75, .68)), .5)
        ink = _material(character_id + " ink", _color(colors.get("limbs"), (.025, .025, .035)), .42)
        shoe = _material(character_id + " shoes", _color(colors.get("shoes"), (.018, .018, .024)), .46)
        white = _material(character_id + " eye white", (1, .98, .92), .48)
        mouth_mat = _material(character_id + " mouth", (.16, .025, .035), .56)
        tongue_mat = _material(character_id + " tongue", (.95, .28, .36), .58)
        blush_mat = _material(character_id + " blush", (1.0, .33, .30), .7)
        parts: dict[str, Any] = {"identity": identity}
        for name, mat in (("head", skin), ("hair", hair), ("left_eye", white), ("right_eye", white),
                          ("left_pupil", ink), ("right_pupil", ink), ("mouth", mouth_mat),
                          ("tongue", tongue_mat), ("left_cheek", blush_mat), ("right_cheek", blush_mat),
                          ("left_hand", ink), ("right_hand", ink)):
            parts[name] = _sphere(f"{character_id}_{name}", mat, collection)
        # A softly rounded body keeps the result in the stick-character family
        # without looking like a primitive game-prototype cube.
        parts["torso"] = _tailored_torso(f"{character_id}_torso", shirt, collection)
        parts["collar"] = _segment(f"{character_id}_collar", accent, collection)
        parts["neck"] = _segment(f"{character_id}_neck", skin, collection)
        for index in range(7):
            parts[f"hair_tuft_{index}"] = _cone(
                f"{character_id}_hair_tuft_{index}", hair, collection)
        for name in ("left_brow", "right_brow", "left_upper_arm", "left_lower_arm",
                     "right_upper_arm", "right_lower_arm", "left_thigh", "left_calf",
                     "right_thigh", "right_calf"):
            parts[name] = _segment(f"{character_id}_{name}", ink, collection)
        for name in ("left_shoulder_joint", "right_shoulder_joint", "left_elbow_joint",
                     "right_elbow_joint", "left_knee_joint", "right_knee_joint", "pelvis"):
            parts[name] = _sphere(f"{character_id}_{name}", ink, collection, 24)
        parts["left_shoe"] = _sphere(f"{character_id}_left_shoe", shoe, collection, 24)
        parts["right_shoe"] = _sphere(f"{character_id}_right_shoe", shoe, collection, 24)
        actors[character_id] = parts
    return actors


def _event(shot: dict, actor: str, frame: int) -> dict:
    events = shot.get("actions", {}).get(actor, [])
    if not events:
        return {"action": "idle", "world": [0, 0, 0], "facing": "right", "at": 0}
    local = (frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"])
    left, right = events[0], events[-1]
    for item in events:
        if float(item.get("at", 0)) <= local:
            left = item
        if float(item.get("at", 0)) >= local:
            right = item
            break
    result = dict(left)
    if "world" in left and "world" in right and left is not right:
        span = max(.0001, float(right.get("at", 1)) - float(left.get("at", 0)))
        t = max(0, min(1, (local - float(left.get("at", 0))) / span))
        t = t * t * (3 - 2 * t)
        result["world"] = [a + (b - a) * t for a, b in zip(left["world"], right["world"])]
    result["phase"] = max(0.0, local - float(left.get("at", 0)))
    return result


def update_actors(actors: dict[str, dict[str, Any]], timeline: dict, shot: dict,
                  frame: int, camera: bpy.types.Object) -> None:
    fps = max(1, int(timeline.get("fps", 30)))
    slope = math.radians(float(timeline.get("scene", {}).get("slope_degrees", 0)))
    for character_id, actor in actors.items():
        visible = character_id in shot.get("characters", [])
        for obj in actor.values():
            if isinstance(obj, bpy.types.Object):
                obj.hide_render = not visible
                obj.hide_viewport = not visible
        if not visible:
            continue
        event = _event(shot, character_id, frame)
        identity = actor.get("identity", {}) if isinstance(actor.get("identity"), dict) else {}
        proportions = identity.get("proportions", {}) if isinstance(identity.get("proportions"), dict) else {}
        face_spec = identity.get("face", {}) if isinstance(identity.get("face"), dict) else {}
        hair_spec = identity.get("hair", {}) if isinstance(identity.get("hair"), dict) else {}
        head_scale = _number(proportions, "head_scale", .95, .82, 1.08)
        shoulder_half = _number(proportions, "shoulder_width", .50, .42, .60) * .5
        torso_half = _number(proportions, "torso_width", .48, .38, .56) * .5
        torso_half_length = _number(proportions, "torso_length", .68, .58, .78) * .5
        limb_factor = _number(proportions, "limb_thickness", .045, .034, .060) / .045
        eye_half = _number(face_spec, "eye_spacing", .15, .12, .19) * .5
        spike_count = round(_number(hair_spec, "spike_count", 4, 2, 7))
        action = str(event.get("action", "idle"))
        world = list(event.get("world", timeline.get("scene", {}).get("character_world_positions", {}).get(character_id, [0, 0, 0])))
        while len(world) < 3:
            world.append(0)
        ground = float(world[2]) + math.sin(slope) * float(world[1])
        facing = -1.0 if event.get("facing") == "left" else 1.0
        phase = frame / fps
        cadence = 3.0 if action == "run" else 2.0
        cycle = math.sin(phase * math.tau * cadence)
        stride = .0
        lift_l = lift_r = 0.0
        lean = 0.0
        arm = 0.0
        if action in {"walk", "run"}:
            stride = (.28 if action == "walk" else .45) * cycle
            lift_l = max(0.0, math.sin(phase * math.tau * (3.0 if action == "run" else 2.0))) * (.13 if action == "walk" else .22)
            lift_r = max(0.0, -math.sin(phase * math.tau * (3.0 if action == "run" else 2.0))) * (.13 if action == "walk" else .22)
            lean = .08 if action == "walk" else .18
            arm = (.30 if action == "walk" else .48) * cycle
        elif action in {"reach", "point"}:
            lean, stride, arm = .14, .16, .36
        elif action in {"anticipate_run", "weight_shift"}:
            lean, stride, arm = .18, -.12, .22
        elif action in {"sudden_stop", "lose_balance"}:
            lean, stride, arm = .24, .22, .72
        elif action in {"impact", "recoil", "react", "surprise"}:
            lean, stride, arm = -.16, .16, .86
        elif action == "recover":
            lean, arm = -.08, .35
        elif action == "pivot":
            lean, stride, arm = .06, -.12, .42

        base = Vector((float(world[0]), float(world[1]), ground))
        forward = Vector((0, facing, 0))
        locomotion = action in {"walk", "run"}
        body_bob = abs(cycle) * (-.035 if action == "walk" else -.065) if locomotion else 0.0
        counter = math.cos(phase * math.tau * cadence) * (.025 if locomotion else 0.0)
        hip = base + Vector((counter, lean * facing, .90 + body_bob))
        shoulder = base + Vector((-counter * .65, lean * 1.35 * facing, 1.43 + body_bob * .45))
        # The head follows the torso with slight overlap instead of being welded
        # to it.  This tiny delay is important in starts, stops and impacts.
        head_lag = -.055 * math.sin(phase * math.tau * cadence - .6) if locomotion else 0.0
        head = base + Vector((-counter, lean * 1.55 * facing + head_lag, 1.80 + body_bob * .18))
        left_foot = base + Vector((-.13, stride * facing, .05 + lift_l))
        right_foot = base + Vector((.13, -stride * facing, .05 + lift_r))
        left_knee = _knee(hip + Vector((-.10, 0, 0)), left_foot, forward)
        right_knee = _knee(hip + Vector((.10, 0, 0)), right_foot, forward)
        left_shoulder = shoulder + Vector((-shoulder_half, 0, 0))
        right_shoulder = shoulder + Vector((shoulder_half, 0, 0))
        left_hand = shoulder + Vector((-.34, -arm * facing, -.42))
        right_hand = shoulder + Vector((.34, arm * facing, -.42))
        if action in {"react", "surprise", "impact", "recoil", "lose_balance"}:
            left_hand = shoulder + Vector((-.52, -.10 * facing, .42))
            right_hand = shoulder + Vector((.52, .10 * facing, .42))
        if action in {"reach", "point"} and event.get("target"):
            target = bpy.data.objects.get(str(event["target"]))
            if target:
                desired = target.location.copy() + Vector((0, 0, float(target.get("contact_height", 0))))
                reach = desired - right_shoulder
                if reach.length > .78:
                    reach.normalize()
                    desired = right_shoulder + reach * .78
                right_hand = desired
        left_elbow = (left_shoulder + left_hand) * .5 + Vector((-.12, 0, -.02))
        right_elbow = (right_shoulder + right_hand) * .5 + Vector((.12, 0, -.02))

        actor["torso"].location = (hip + shoulder) * .5
        actor["torso"].scale = (torso_half, torso_half * .66, torso_half_length)
        actor["torso"].rotation_euler.x = -lean * facing
        actor["head"].location, actor["head"].scale = head, (.235 * head_scale, .22 * head_scale, .275 * head_scale)
        actor["hair"].location, actor["hair"].scale = head + Vector((0, 0, .145 * head_scale)), (.245 * head_scale, .225 * head_scale, .145 * head_scale)
        _set_segment(actor["neck"], shoulder + Vector((0, 0, -.01)), head + Vector((0, 0, -.22)), .055)
        for index in range(7):
            angle = -1.0 + index * (2.0 / max(1, spike_count - 1))
            tuft = actor[f"hair_tuft_{index}"]
            tuft.hide_render = index >= spike_count
            tuft.hide_viewport = index >= spike_count
            tuft.location = head + Vector((math.sin(angle) * .17, -.015, .225 + math.cos(angle) * .025))
            tuft.scale = (.045 + .008 * (index % 2), .038, .070 + .012 * (index % 3))
            tuft.rotation_euler = (angle * .16, angle * .42, -angle * .08)
        _set_segment(actor["collar"], shoulder + Vector((-.12, 0, .01)), shoulder + Vector((.12, 0, .01)), .035)
        for name, a, b, radius in (
            ("left_upper_arm", left_shoulder, left_elbow, .045 * limb_factor), ("left_lower_arm", left_elbow, left_hand, .035 * limb_factor),
            ("right_upper_arm", right_shoulder, right_elbow, .045 * limb_factor), ("right_lower_arm", right_elbow, right_hand, .035 * limb_factor),
            ("left_thigh", hip + Vector((-.10, 0, 0)), left_knee, .052 * limb_factor), ("left_calf", left_knee, left_foot, .040 * limb_factor),
            ("right_thigh", hip + Vector((.10, 0, 0)), right_knee, .052 * limb_factor), ("right_calf", right_knee, right_foot, .040 * limb_factor),
        ):
            _set_segment(actor[name], a, b, radius)
        for key, point, radius in (
            ("left_shoulder_joint", left_shoulder, .057),
            ("right_shoulder_joint", right_shoulder, .057),
            ("left_elbow_joint", left_elbow, .050),
            ("right_elbow_joint", right_elbow, .050),
            ("left_knee_joint", left_knee, .057),
            ("right_knee_joint", right_knee, .057),
            ("pelvis", hip + Vector((0, 0, .025)), .085),
        ):
            actor[key].location = point
            actor[key].scale = (radius, radius, radius)
        actor["left_hand"].location, actor["left_hand"].scale = left_hand, (.075, .075, .075)
        actor["right_hand"].location, actor["right_hand"].scale = right_hand, (.075, .075, .075)
        for key, foot in (("left_shoe", left_foot), ("right_shoe", right_foot)):
            actor[key].location = foot + Vector((0, .07 * facing, 0))
            actor[key].scale = (.105, .19, .060)

        # The face turns with the action but remains the same identity object.
        to_camera = camera.location - head
        to_camera.z = 0
        if to_camera.length < .001:
            to_camera = Vector((0, -1, 0))
        to_camera.normalize()
        # Preserve acting direction while keeping the established face readable
        # from every camera setup. The same objects are reused for all shots.
        # Facial geometry follows the actor, including profile and rear views.
        # Camera-facing blending made faces slide around the skull during cuts.
        face_forward = forward.normalized()
        actor["head"].rotation_euler = face_forward.to_track_quat("Y", "Z").to_euler()
        radii = (.235 * head_scale, .22 * head_scale, .275 * head_scale)
        right = face_forward.cross(Vector((0, 0, 1))).normalized()
        eye_wide = action in {"react", "surprise", "impact", "recoil", "lose_balance"}
        for side, eye_key, pupil_key in ((-1, "left_eye", "left_pupil"), (1, "right_eye", "right_pupil")):
            eye_depth = surface_depth(side * eye_half, .035, radii)
            eye_pos = head + face_forward * eye_depth + right * side * eye_half + Vector((0, 0, .035))
            actor[eye_key].location = eye_pos
            actor[eye_key].rotation_euler = face_forward.to_track_quat("Y", "Z").to_euler()
            actor[eye_key].scale = (.050, .022, .070 if eye_wide else .057)
            actor[pupil_key].location = eye_pos + face_forward * .045
            actor[pupil_key].rotation_euler = actor[eye_key].rotation_euler
            actor[pupil_key].scale = (.022, .012, .028)
            brow_center = eye_pos + face_forward * .025 + Vector((0, 0, .085))
            brow = actor["left_brow" if side < 0 else "right_brow"]
            _set_segment(brow, brow_center - right * .045, brow_center + right * .045, .012)
            cheek = actor["left_cheek" if side < 0 else "right_cheek"]
            cheek.location = head + face_forward * .209 + right * side * .105 + Vector((0, 0, -.065))
            cheek.rotation_euler = actor[eye_key].rotation_euler
            cheek.scale = (.038, .008, .018)
            cheek.hide_render = not eye_wide
            cheek.hide_viewport = not eye_wide
        mouth = actor["mouth"]
        mouth.location = head + face_forward * surface_depth(0, -.125, radii) + Vector((0, 0, -.125))
        mouth.rotation_euler = face_forward.to_track_quat("Y", "Z").to_euler()
        if eye_wide:
            mouth.scale = (.050, .010, .055)
        elif action in {"recover", "look"}:
            mouth.scale = (.060, .009, .014)
        else:
            mouth.scale = (.068, .008, .011)
        tongue = actor["tongue"]
        tongue.location = mouth.location + face_forward * .012 + Vector((0, 0, -.020))
        tongue.rotation_euler = mouth.rotation_euler
        tongue.scale = (.031, .006, .014)
        tongue.hide_render = not eye_wide
        tongue.hide_viewport = not eye_wide
