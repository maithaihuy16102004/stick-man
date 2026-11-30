"""Adapter from the hybrid pipeline to the repo's PREMIUM_STICKMAN v4 library."""
from __future__ import annotations

import math
from typing import Any

from PIL import Image, ImageDraw

from ai_clip_studio.animation.character_art import draw_character_v4, make_character_from_data
from ai_clip_studio.animation.rig import plant_feet, walk_pose


ACTION_EXPRESSION = {
    "look": "thinking", "notice": "surprised", "surprise": "surprised",
    "react": "surprised", "impact": "surprised", "recoil": "worried",
    "lose_balance": "worried", "recover": "doubtful", "point": "neutral",
    "reach": "thinking", "press": "thinking", "run": "worried",
}


def fit_placement(anchor_x: float, anchor_y: float, desired_height: float,
                  frame_width: int, frame_height: int) -> tuple[float, float, int]:
    """Keep the full drawn silhouette inside the action-safe frame."""
    top_margin = frame_height * .045
    fitted_y = min(anchor_y, frame_height * .94)
    fitted_height = min(desired_height, frame_height * .36, max(frame_height * .20, fitted_y - top_margin))
    # Anticipation/recoil can move the head about 0.08H beyond the root.
    side_margin = max(frame_width * .075, fitted_height * .28)
    fitted_x = max(side_margin, min(frame_width - side_margin, anchor_x))
    return fitted_x, fitted_y, max(120, round(fitted_height))


def resolve_view(action: str, camera_view: str, explicit_view: str | None = None) -> str:
    """Preserve camera depth while keeping story-critical expressions readable."""
    if explicit_view in {"front", "three_quarter", "profile", "back"}:
        return explicit_view
    if action in {"walk", "run", "pivot"}:
        return "profile"
    if action in {"look", "notice", "surprise", "react", "impact", "recoil",
                  "lose_balance", "recover", "reach", "point", "press"}:
        return "front" if camera_view == "front" else "three_quarter"
    return "three_quarter" if camera_view == "back" else camera_view


def _hex(value: Any, fallback: str) -> str:
    if isinstance(value, str) and value.startswith("#") and len(value) == 7:
        return value
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        channels = [max(0, min(255, round(float(v) * 255 if float(v) <= 1 else float(v)))) for v in value[:3]]
        return "#" + "".join(f"{v:02X}" for v in channels)
    return fallback


def _identity(data: dict[str, Any], character_id: str, height: int) -> dict[str, Any]:
    colors = data.get("colors", {}) if isinstance(data.get("colors"), dict) else {}
    silhouette = str(data.get("silhouette", "")).lower()
    hair = str(data.get("hair_shape", data.get("hair_style", "short"))).lower()
    return {
        "template": str(data.get("template", "male")), "name": character_id, "height": height,
        "body_variant": "slim" if "slim" in silhouette else str(data.get("body_variant", "standard")),
        "suit": _hex(colors.get("shirt", data.get("suit")), "#2E5FA3"),
        "skin": _hex(colors.get("skin", data.get("skin")), "#F3F0E8"),
        "hair_color": _hex(colors.get("hair", data.get("hair_color")), "#172033"),
        "hair_style": {"spiky": "tuft", "spikes": "tuft"}.get(hair, hair if hair in {"short", "long", "tuft", "side_part", "tied"} else "short"),
        "hat": str(data.get("hat", "none")), "glasses": bool(data.get("glasses", False)),
        "moustache_style": str(data.get("moustache_style", "none")), "costume": str(data.get("costume", "none")),
    }


def _pose(action: str, phase: float) -> dict[str, float]:
    if action in {"walk", "run"}:
        cadence = 2.8 if action == "run" else 1.8
        pose = walk_pose(phase * math.tau * cadence, stride=.72 if action == "run" else .52,
                         amp=.72 if action == "run" else .48)
        if action == "run":
            pose.update(torso_lean=.24, head_look=-.08)
        return pose
    poses = {
        "look": {"head_look": .18, "arm_l": .10, "arm_r": -.10},
        "weight_shift": {"torso_lean": .10, "thigh_l": .10, "thigh_r": -.08},
        "anticipate_run": {"torso_lean": -.18, "arm_l": -.55, "arm_r": .45, "thigh_l": -.18, "thigh_r": .20, "squash": .08},
        "impact": {"torso_lean": -.35, "head_look": -.22, "arm_l": -.85, "arm_r": .85, "squash": .16},
        "recoil": {"torso_lean": -.25, "arm_l": -.65, "arm_r": .65},
        "lose_balance": {"torso_lean": -.42, "arm_l": -1.0, "arm_r": .9},
        "point": {"arm_r": 1.05, "elbow_r": .12},
        "reach": {"arm_r": .85, "elbow_r": .32, "torso_lean": .12},
        "press": {"arm_r": .90, "elbow_r": .20, "torso_lean": .10},
    }
    return poses.get(action, {"bob": 2.0 * math.sin(phase * math.tau)})


def render_stickman(canvas: Image.Image, *, character_id: str, identity: dict[str, Any],
                    anchor_x: float, anchor_y: float, height_px: int, action: str,
                    phase: float, view: str, facing: str, elevation_deg: float = 0,
                    look_target: tuple[float, float] | None = None,
                    explicit_view: str | None = None) -> dict[str, Any]:
    """Draw one articulated repo-library character, feet planted at a 3D anchor."""
    height_px = max(120, int(height_px))
    char = make_character_from_data(_identity(identity, character_id, height_px))
    ground_y = float(anchor_y)
    char.set_pose(root_x=float(anchor_x), root_y=ground_y - .399 * height_px,
                  facing=-1 if facing == "left" else 1, **_pose(action, phase))
    plant_feet(char, ground_y)
    gaze = None
    if look_target:
        gaze = ((look_target[0] - anchor_x) / max(1, height_px),
                (look_target[1] - (anchor_y - .78 * height_px)) / max(1, height_px))
    expression = ACTION_EXPRESSION.get(action, identity.get("default_emotion", "neutral"))
    if expression not in {"neutral", "happy", "sad", "surprised", "worried", "angry", "thinking", "doubtful"}:
        expression = "neutral"
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    resolved_view = resolve_view(action, view, explicit_view)
    draw_character_v4(ImageDraw.Draw(layer, "RGBA"), char, expression=expression,
                      view=resolved_view,
                      gaze=gaze, ground_kind="asphalt", elevation_deg=elevation_deg,
                      hand_grips={"l": "open", "r": "point" if action == "point" else "open"})
    bounds = layer.getchannel("A").getbbox()
    if not bounds:
        raise RuntimeError(f"stickman library produced no pixels for {character_id}")
    canvas.alpha_composite(layer)
    return {"bbox": list(bounds), "view": resolved_view, "height_px": height_px}
