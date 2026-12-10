"""V23 Canvas Layer Composer: story_stage grade, anti-collision actors, props, and progressive headlines."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from engine.curious_earth_tokens import hex_to_rgb, rgb
from engine.editorial_overlays_v18 import sanitize_credit_text

from .character_performance import draw_country_actor, draw_metaphor_prop, draw_vary_astronaut_rig
from .focal_budget import SHORTS_SAFE_BOUNDS, SHORTS_UI_RIGHT_RAIL_X, trim_hero_words
from .motion_director import evaluate_motion_phase
from .stage_director import apply_story_stage_grade


def _active_beat(timeline: dict[str, Any], shot: dict[str, Any], frame: int, fps: int) -> dict[str, Any] | None:
    sid = str(shot.get("id") or "")
    beats = list(shot.get("narrative_beats") or timeline.get("narrative_beats") or [])
    for b in beats:
        if str(b.get("shot_id") or sid) != sid:
            continue
        b_sf = int(b.get("start_frame", -1))
        b_ef = int(b.get("end_frame", -1))
        if b_sf >= 0 and b_ef > b_sf:
            if b_sf <= frame < b_ef:
                return b
        else:
            t_s = frame / max(1, fps)
            s0 = float(b.get("start_s", 0.0))
            s1 = s0 + float(b.get("duration_s", 0.0))
            if s0 <= t_s < s1:
                return b
    # Fall back to last beat of shot cleanly on final frame boundary
    shot_beats = [b for b in beats if str(b.get("shot_id") or "") == sid]
    return shot_beats[-1] if shot_beats else None


def _beat_progress(beat: dict[str, Any], frame: int, fps: int) -> float:
    b_sf = int(beat.get("start_frame", -1))
    b_ef = int(beat.get("end_frame", -1))
    if b_sf >= 0 and b_ef > b_sf:
        return max(0.0, min(1.0, (frame - b_sf) / max(1, b_ef - b_sf - 1)))
    t_s = frame / max(1, fps)
    return max(0.0, min(1.0, (t_s - float(beat.get("start_s", 0.0))) / max(0.05, float(beat.get("duration_s", 1.0)))))


def _active_cutaway_boxes(shot: dict[str, Any], progress: float, w: int, h: int) -> list[tuple[int, int, int, int]]:
    """Estimate screen-space bounding boxes of currently active diagrams/photos in shot['overlays']."""
    boxes: list[tuple[int, int, int, int]] = []
    diagram_types = {
        "ocean_depth_profile", "orbital_altitude_diagram", "strait_width_caliper",
        "river_confluence_diagram", "equal_area_comparison", "canal_lock_diagram",
    }
    for ov in shot.get("overlays") or []:
        if not isinstance(ov, dict):
            continue
        otype = str(ov.get("type") or "")
        if otype not in diagram_types and otype != "documentary_photo_callout":
            continue
        d0 = float(ov.get("delay", 0.0))
        d1 = float(ov.get("end", 1.0))
        if not (d0 - 0.02 <= progress <= d1 + 0.02):
            continue
        if otype == "documentary_photo_callout":
            x0 = round(float(ov.get("x", 0.20)) * w)
            y0 = round(float(ov.get("y", 0.42)) * h)
            x1 = round((float(ov.get("x", 0.20)) + float(ov.get("width", 0.60))) * w)
            y1 = round((float(ov.get("y", 0.42)) + float(ov.get("box_height", 0.28)) + 0.04) * h)
        else:
            x0 = round(w * 0.11)
            x1 = round(w * 0.89)
            y0 = round(float(ov.get("top", ov.get("y", 0.37))) * h)
            y1 = min(round(h * 0.80), y0 + round(h * 0.41))
        boxes.append((x0, y0, x1, y1))
    return boxes


def _boxes_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int], pad: int = 8) -> bool:
    return (min(a[2], b[2]) - max(a[0], b[0]) > -pad) and (min(a[3], b[3]) - max(a[1], b[1]) > -pad)


def _render_v23_headline_pill(
    canvas: Image.Image,
    beat: dict[str, Any],
    phase_info: dict[str, Any],
    *,
    w: int,
    h: int,
    envelope: list[float] | None,
    fps: int,
    alpha: float,
    occupied_boxes: list[tuple[int, int, int, int]],
) -> tuple[int, int, int, int] | None:
    """Render concise, high-contrast Baloo 2 beat headline pill inside Shorts safe bounds."""
    from engine.overlay_engine import font as ov_font

    text_cue = dict(beat.get("text_cue") or {})
    raw_text = sanitize_credit_text(trim_hero_words(str(text_cue.get("text") or ""), 8))
    if not raw_text or alpha <= 0.04:
        return None

    label_t = float(phase_info.get("label_t", 1.0))
    reveal_a = min(1.0, max(0.0, label_t * 2.4))
    eff_a = alpha * reveal_a
    if eff_a <= 0.04:
        return None

    sl = round(w * SHORTS_SAFE_BOUNDS[0]) + 4
    st = round(h * SHORTS_SAFE_BOUNDS[1]) + 4
    sr = round(w * min(SHORTS_SAFE_BOUNDS[2], 0.88)) - 4
    sb = round(h * SHORTS_SAFE_BOUNDS[3]) - 4

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    max_box_w = max(120, sr - sl - 16)
    base_pt = max(16, round(w * 0.042))
    chosen_font = ov_font(base_pt, bold=True, display=True, family_name="Baloo2")
    lines: list[str] = [raw_text]
    for pt_try in range(base_pt, max(12, round(w * 0.022)) - 1, -2):
        f_try = ov_font(pt_try, bold=True, display=True, family_name="Baloo2")
        bb_full = draw.textbbox((0, 0), raw_text, font=f_try)
        if bb_full[2] - bb_full[0] <= max_box_w - 28:
            chosen_font = f_try
            lines = [raw_text]
            break
        words = raw_text.split()
        if len(words) >= 3:
            best_split = None
            for split_i in range(1, len(words)):
                l1 = " ".join(words[:split_i])
                l2 = " ".join(words[split_i:])
                w1 = draw.textbbox((0, 0), l1, font=f_try)[2]
                w2 = draw.textbbox((0, 0), l2, font=f_try)[2]
                m_w = max(w1, w2)
                if m_w <= max_box_w - 28:
                    if best_split is None or abs(w1 - w2) < best_split[0]:
                        best_split = (abs(w1 - w2), [l1, l2])
            if best_split is not None:
                chosen_font = f_try
                lines = best_split[1]
                break

    pad_x = max(12, round(w * 0.022))
    pad_y = max(7, round(h * 0.008))
    line_gaps = max(3, round(h * 0.004))
    line_bbs = [draw.textbbox((0, 0), ln, font=chosen_font) for ln in lines]
    text_w = max(bb[2] - bb[0] for bb in line_bbs)
    line_h = max(bb[3] - bb[1] for bb in line_bbs)
    pill_w = min(max_box_w, text_w + pad_x * 2)
    pill_h = len(lines) * line_h + max(0, len(lines) - 1) * line_gaps + pad_y * 2

    # Position at top safe zone by default unless colliding, then try above bottom safe edge
    pos_pref = str(text_cue.get("position") or "top").lower()
    cand_y = st + max(4, round(h * 0.010)) if pos_pref != "bottom" else sb - pill_h - max(4, round(h * 0.010))
    px0 = max(sl, min(sr - pill_w, (sl + sr - pill_w) // 2))
    box = (px0, cand_y, px0 + pill_w, cand_y + pill_h)
    if any(_boxes_overlap(box, ob, pad=6) for ob in occupied_boxes):
        alt_y = st + max(4, round(h * 0.008))
        alt_box = (px0, alt_y, px0 + pill_w, alt_y + pill_h)
        if not any(_boxes_overlap(alt_box, ob, pad=4) for ob in occupied_boxes):
            box = alt_box

    # High-contrast dark ink card (#13293D) with cream rim & gold/coral accent -> WCAG > 10:1
    border_hex = str(text_cue.get("accent_color") or "#FFCB45")
    try:
        border_rgb = hex_to_rgb(border_hex)
    except ValueError:
        border_rgb = rgb("sun_gold")
    card_bg = (19, 41, 61, round(242 * eff_a))
    white_col = (255, 253, 245, round(255 * eff_a))
    accent_col = (255, 203, 69, round(255 * eff_a))
    rad = min(pill_h // 2, max(12, round(w * 0.028)))

    # Soft shadow
    draw.rounded_rectangle((box[0] + 2, box[1] + 4, box[2] + 2, box[3] + 4), radius=rad, fill=(8, 18, 30, round(115 * eff_a)))
    draw.rounded_rectangle(box, radius=rad, fill=card_bg, outline=border_rgb + (round(235 * eff_a),), width=max(2, round(w * 0.004)))

    # Progressive clause-synced word emphasis (digits/question mark highlighted gold)
    cur_y = box[1] + pad_y
    for ln, lbb in zip(lines, line_bbs):
        lw_line = lbb[2] - lbb[0]
        cur_x = box[0] + (pill_w - lw_line) // 2 - lbb[0]
        words = ln.split(" ")
        for w_tok in words:
            has_accent = any(ch.isdigit() or ch in {"?", "!"} for ch in w_tok)
            col = accent_col if has_accent else white_col
            draw.text((cur_x, cur_y - lbb[1]), w_tok, font=chosen_font, fill=col)
            w_adv = draw.textbbox((0, 0), w_tok + " ", font=chosen_font)[2]
            cur_x += w_adv
        cur_y += line_h + line_gaps

    canvas.alpha_composite(layer)
    return box


def render_v23_pre_overlays(
    canvas: Image.Image,
    timeline: dict[str, Any],
    shot: dict[str, Any],
    *,
    frame: int,
    fps: int,
    shot_progress: float,
) -> Image.Image:
    """Apply V23 story_stage cel-map grade (smoothly blended) + background metaphor props."""
    beat = _active_beat(timeline, shot, frame, fps)
    if not beat:
        return canvas
    mode = str(beat.get("stage_mode") or "evidence_map")
    b_prog = _beat_progress(beat, frame, fps)
    if mode == "story_stage":
        # Smooth ramp across 0.14 beat boundaries so globe/map transitions stay silky.
        edge_ramp = min(1.0, b_prog / 0.14) * min(1.0, (1.0 - b_prog) / 0.14)
        preset_cfg = timeline.get("preset_config") or {}
        strength = float((preset_cfg.get("map_visuals") or {}).get("story_stage_matte_strength", 0.30)) * (0.65 + 0.35 * edge_ramp)
        focal = ((beat.get("primary_focal") or beat.get("focal_subject") or {}).get("anchor") or [0.5, 0.46])
        canvas = apply_story_stage_grade(
            canvas,
            mix_strength=strength,
            focal_xy=(float(focal[0]), float(focal[1])),
            vignette_strength=0.14,
        )
    return canvas


def render_v23_post_overlays(
    canvas: Image.Image,
    timeline: dict[str, Any],
    shot: dict[str, Any],
    *,
    frame: int,
    fps: int,
    shot_progress: float,
    envelope: list[float] | None,
) -> Image.Image:
    """Draw EntityActors/props, CountryActor, VaryAstronautRig mascot, and focal-budget headline pill."""
    beat = _active_beat(timeline, shot, frame, fps)
    if not beat:
        return canvas
    w, h = canvas.size
    b_prog = _beat_progress(beat, frame, fps)
    # Gentle enter/exit alpha envelope for clean rhythm
    fade = min(1.0, (b_prog + 0.04) / 0.10) * min(1.0, ((1.0 - b_prog) + 0.05) / 0.08)
    profile = str(beat.get("motion_profile") or "curious_peek")
    phase_info = evaluate_motion_phase(b_prog, profile, seed=23 + frame // max(1, fps))

    cutaway_boxes = _active_cutaway_boxes(shot, shot_progress, w, h)
    occupied: list[tuple[int, int, int, int]] = list(cutaway_boxes)

    focal_anchor = (beat.get("primary_focal") or beat.get("focal_subject") or {}).get("anchor") or [0.54, 0.48]
    focal_xy = (float(focal_anchor[0]) * w, float(focal_anchor[1]) * h)

    # 1. Props / EntityActors (drawn behind main mascot)
    for prop in beat.get("props") or []:
        if not isinstance(prop, dict):
            continue
        # When a cutaway diagram or photo occupies center, skip overlapping center props cleanly
        p_anc = prop.get("anchor") or [0.54, 0.48]
        px, py = round(float(p_anc[0]) * w), round(float(p_anc[1]) * h)
        if any(bx0 <= px <= bx1 and by0 <= py <= by1 for bx0, by0, bx1, by1 in cutaway_boxes):
            continue
        pbox = draw_metaphor_prop(canvas, prop, w, h, phase_info=phase_info, alpha=fade)
        if pbox:
            occupied.append(pbox)

    # 2. Expressive expressions map by actor name
    expr_by_actor: dict[str, str] = {}
    for item in beat.get("expression_cues") or []:
        if isinstance(item, dict) and item.get("actor"):
            expr_by_actor[str(item["actor"])] = str(item.get("expression") or "neutral")

    # 3. Actors (VaryAstronautRig & CountryActor) — keep visible size >= 8.5% width, outside active diagrams & right UI rail
    for act in beat.get("character_actions") or []:
        if not isinstance(act, dict):
            continue
        actor_name = str(act.get("actor") or "")
        anc = list(act.get("anchor") or [0.22, 0.64])
        tx = float(act["target_anchor"][0]) * w if act.get("target_anchor") else focal_xy[0]
        ty = float(act["target_anchor"][1]) * h if act.get("target_anchor") else focal_xy[1]

        ax = max(w * 0.14, min(w * min(0.80, SHORTS_UI_RIGHT_RAIL_X - 0.04), float(anc[0]) * w))
        ay = max(h * 0.28, min(h * 0.72, float(anc[1]) * h))
        if cutaway_boxes:
            # Dock character neatly to bottom-left corner when center diagram is active
            ax = w * 0.18
            ay = h * 0.71

        if actor_name == "VaryAstronautRig":
            scale_ratio = float(act.get("size_ratio") or (0.125 if beat.get("scale_tier") == "character_closeup" else 0.095))
            size_px = max(w * 0.088, w * scale_ratio)
            mbox = draw_vary_astronaut_rig(
                canvas, ax, ay, size_px,
                expression=expr_by_actor.get("VaryAstronautRig", "curious"),
                pose=str(act.get("pose") or "point"),
                focal_xy=(tx, ty),
                phase_info=phase_info,
                prop_in_hand=act.get("prop_in_hand"),
                alpha=fade,
            )
            occupied.append(mbox)
        elif actor_name == "CountryActor" and str(beat.get("sensitivity") or "normal") != "serious":
            c_size = max(w * 0.075, w * float(act.get("size_ratio") or 0.09))
            cbox = draw_country_actor(
                canvas, ax, ay, c_size,
                expression=expr_by_actor.get("CountryActor", "worried"),
                focal_xy=(tx, ty),
                phase_info=phase_info,
                alpha=fade,
            )
            occupied.append(cbox)

    # 4. Beat Headline Pill rendered on top inside Shorts safe rect
    _render_v23_headline_pill(
        canvas, beat, phase_info,
        w=w, h=h, envelope=envelope, fps=fps, alpha=fade, occupied_boxes=occupied,
    )
    return canvas
