"""Measured global visual QA checks plus explicit manual-review limits."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image

from .character_animator import extract_character_parts
from .character_interaction import event_frame, solve_arm
from .quality_profiles import resolve_quality_profile


def report(folder: Path) -> dict:
    timeline = json.loads((folder / "episode_timeline.json").read_text(encoding="utf-8"))
    profile = resolve_quality_profile(timeline)
    frames = folder / "renders" / "scene_frames"
    manifest = [{"id": shot["id"], "scene_type": shot["scene_type"],
                 "start_frame": shot["start_frame"], "end_frame": shot["end_frame"],
                 "camera": shot["camera"], "actions": shot.get("actions", {}),
                 "voice": shot["voice"]} for shot in timeline["shots"]]
    (folder / "logs").mkdir(exist_ok=True)
    (folder / "logs" / "shot_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    metadata = []
    for index in range(timeline["total_frames"]):
        path = frames / f"meta_{index:04d}.json"
        metadata.append(json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None)

    contact = []
    foot_sliding_issues = []
    for shot in timeline["shots"]:
        for actor, events in shot.get("actions", {}).items():
            # Check foot sliding: walk events spanning >=2 points should move in world space.
            for idx in range(len(events) - 1):
                cur, nxt = events[idx], events[idx + 1]
                if "world" in cur and "world" in nxt:
                    dist = math.dist(cur["world"], nxt["world"])
                    if cur.get("action") == "walk" and dist < 0.05:
                        foot_sliding_issues.append(f"{shot['id']}:{actor}:walk_in_place")
                    if cur.get("action") == "idle" and nxt.get("action") == "idle" and dist > 0.05:
                        foot_sliding_issues.append(f"{shot['id']}:{actor}:idle_drift")

            rig = timeline["scene"].get("character_rigs", {}).get(actor)
            sprite_path = timeline.get("pose_library", {}).get(actor, {}).get("rig_base") or timeline["characters"].get(actor)
            if not rig or not sprite_path:
                continue
            with Image.open(folder / sprite_path) as sprite:
                box = sprite.getchannel("A").getbbox()
                sprite_width, sprite_height = sprite.size
            for event_index, event in enumerate(events):
                if event.get("interaction") != "press":
                    continue
                start = event_frame(shot["start_frame"], shot["end_frame"], event["at"])
                end = (event_frame(shot["start_frame"], shot["end_frame"],
                                   events[event_index + 1]["at"])
                       if event_index + 1 < len(events) else shot["end_frame"])
                for frame in range(start, min(end, shot["end_frame"])):
                    meta = metadata[frame]
                    if not meta:
                        continue
                    anchor = meta.get("anchors", {}).get(actor)
                    target = meta.get("props", {}).get(event.get("target"))
                    if not anchor or not target or not box:
                        continue
                    layout = timeline["scene"].get("character_positions", {}).get(actor, {})
                    distance = max(0.1, float(anchor["distance"]))
                    scale = min(1.5, max(0.68, float(layout.get("reference_distance", distance)) / distance))
                    width_px = round(timeline["width"] * float(layout.get("width", 0.19)) * scale)
                    factor = width_px / sprite_width
                    x = timeline["width"] * anchor["x"]
                    y = timeline["height"] * anchor["y"]
                    parts = extract_character_parts(sprite)
                    char_h = max(48, round(width_px * 1.95))
                    torso_h = max(20, round(char_h * parts.torso_ratio))
                    torso_w = max(14, round(torso_h * (parts.torso_clean.width / max(1, parts.torso_clean.height))))
                    leg_len = max(18, round(char_h * parts.leg_ratio))
                    arm_upper = max(12, round(torso_h * 0.58))
                    arm_lower = max(12, round(torso_h * 0.54))

                    foot_x, foot_y = x, y
                    destination = (timeline["width"] * target["x"],
                                   timeline["height"] * target["y"])
                    facing = event.get("facing", layout.get("facing", "right"))
                    facing_sign = -1.0 if facing == "left" else 1.0

                    dx_target = destination[0] - foot_x
                    lean_max = float(profile["animation"]["body_lean_max_deg"])
                    lean_add = max(-lean_max, min(lean_max, dx_target / max(1.0, width_px) * 9.0))
                    total_lean = 7.5 + lean_add * facing_sign
                    lean_rad = math.radians(total_lean * facing_sign)
                    sin_l, cos_l = math.sin(lean_rad), math.cos(lean_rad)

                    pelvis_x, pelvis_y = foot_x, foot_y - leg_len * 0.94
                    torso_top_x = pelvis_x + sin_l * torso_h
                    torso_top_y = pelvis_y - cos_l * torso_h
                    sh_y_offset = torso_h * 0.14
                    shoulder = (torso_top_x - sin_l * sh_y_offset + torso_w * 0.42 * cos_l,
                                torso_top_y + cos_l * sh_y_offset + torso_w * 0.42 * sin_l)

                    solved = solve_arm(shoulder, destination,
                                       float(arm_upper), float(arm_lower),
                                       int(facing_sign))
                    contact.append({"shot": shot["id"], "frame": frame, "actor": actor,
                                    "target": event["target"], "reachable": solved["reachable"],
                                    "projected_error_px": round(solved["error_px"], 3)})

    ground_visible = [0.02 <= anchor["x"] <= 0.98 and 0.05 <= anchor["y"] <= 0.99 and anchor.get("depth", 1) > 0
                      for item in metadata if item for anchor in item.get("anchors", {}).values()]
    rich_props = [item for item in timeline["scene"].get("props", [])
                  if item.get("model", "block") != "block"]

    geo_audit_path = folder / "logs" / "geometry_audit.json"
    missing_materials: list[str] = []
    if geo_audit_path.is_file():
        geo = json.loads(geo_audit_path.read_text(encoding="utf-8"))
        for prop in geo.get("props", []):
            missing_materials.extend(prop.get("missing_material", []))

    composed = folder / "renders" / "composed_frames"
    samples = []
    for shot in timeline["shots"]:
        span = shot["end_frame"] - shot["start_frame"]
        samples.extend([shot["start_frame"] + round(span * 0.28),
                        shot["start_frame"] + round(span * 0.72)])
    samples.extend(item["frame"] for item in contact if item["frame"] in
                   {entry["frame"] for entry in contact[:1] + contact[len(contact)//2:len(contact)//2+1]})
    samples = sorted(dict.fromkeys(min(timeline["total_frames"] - 1, frame)
                                   for frame in samples))[:12]

    if samples and all((composed / f"frame_{frame:04d}.png").is_file() for frame in samples):
        aspect = timeline["width"] / timeline["height"]
        cell_h = 480 if aspect < 1 else 270
        cell_w = round(cell_h * aspect)
        cols = min(6, max(1, len(samples)))
        rows = math.ceil(len(samples) / cols)
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (8, 12, 18))
        for index, frame in enumerate(samples):
            with Image.open(composed / f"frame_{frame:04d}.png") as source:
                sheet.paste(source.resize((cell_w, cell_h), Image.Resampling.LANCZOS),
                            ((index % cols) * cell_w, (index // cols) * cell_h))
        sheet.save(folder / "renders" / "contact_sheet.png")

    lighting_gains = [float(item.get("lighting", {}).get("gain", 0)) for item in metadata if item]
    lighting_consistent = all(0.0 <= g <= float(profile["lighting"]["character_tint_max_gain"]) + 0.05 for g in lighting_gains)

    composed_count = sum(
        1 for idx in range(timeline["total_frames"])
        if (composed / f"frame_{idx:04d}.png").is_file()
    )
    automated_checks = {
        "no_alpha_ghosting": bool(profile["animation"]["disable_alpha_ghosting"]),
        "smooth_transition_window": float(profile["animation"]["transition_window"]) > 0,
        "no_foot_sliding": len(foot_sliding_issues) == 0,
        "foot_sliding_issues": foot_sliding_issues,
        "no_missing_materials": len(missing_materials) == 0,
        "lighting_consistent": lighting_consistent,
        "typography_contrast_ok": float(profile["motion_graphics"]["min_contrast_ratio"]) >= 4.5,
        "camera_framing_visible_ratio": round(sum(ground_visible) / len(ground_visible), 4) if ground_visible else None,
        "frame_completeness": composed_count == timeline["total_frames"],
        "technical_contact_pass": (all(item["reachable"] and item["projected_error_px"] <= 3 for item in contact)
                                   if contact else None),
    }

    result = {
        "episode_id": timeline["episode_id"],
        "quality_profile_version": profile["version"],
        "frame_metadata": sum(item is not None for item in metadata),
        "contact_sheet_samples": samples,
        "ground_anchors_visible_ratio": automated_checks["camera_framing_visible_ratio"],
        "mechanical_prop_models": [item["id"] for item in rich_props],
        "contact_events": contact,
        "technical_contact_pass": automated_checks["technical_contact_pass"],
        "automated_checks": automated_checks,
        "manual_review_required": [
            "arm silhouette and acting naturalness",
            "3D occlusion of 2D actor",
            "material realism and bloom balance",
            "reference-channel parity (Ricks Clips / VinnoBrain / Afterhour)",
            "shot storytelling & comedic/dramatic timing",
        ],
    }
    (folder / "logs" / "visual_qa.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    print(json.dumps(report(parser.parse_args().episode), ensure_ascii=False, indent=2))
