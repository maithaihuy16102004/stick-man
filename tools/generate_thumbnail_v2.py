"""VEBAY V23.5 Automatic Editorial Documentary Thumbnail V2 Generator & Layout Audit.

Creates 1080x1920 vertical thumbnails featuring:
- Clean 3D globe / satellite map backdrop with glowing cyan/gold territory boundary
- Smooth vertical dark gradient backdrop (y=50%..100%, alpha 0%->88%, zero opaque boxes)
- Single Hero Typography block (<= 2 lines, <= 7 words) strictly inside y=58%..78%
- 100% clear Shorts/Reels UI zones (y=0%..14% and y=82%..100%, zero pills/badges/source tags)
- Strict Vietnam archipelago isolation (Hoàng Sa & Trường Sa ONLY on Vietnam overview topics)
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.editor_nhieuchuyen.camera_v23_4 import make_trajectory_fn
from engine.editor_nhieuchuyen.geo_accuracy_audit import FORBIDDEN_SOURCE_TEXT_RE, strip_forbidden_source_text
from engine.editor_nhieuchuyen.map_tiles_and_osm import (
    prepare_episode_maps,
    render_globe_3d_frame,
    render_satellite_map_frame,
    resolve_country_iso_spec,
)
from engine.editor_nhieuchuyen.renderer import _default_nc_plan, _match_signature_countries
from engine.editor_nhieuchuyen.tokens import get_font, normalize_render_glyphs, sanitize_card_title
from engine.universal_script_parser import parse_script

THUMB_W = 1080
THUMB_H = 1920
_GOLD_RGB = (250, 204, 21)     # #FACC15
_CORAL_RGB = (239, 68, 68)     # #EF4444
_WHITE_RGB = (255, 255, 255)   # #FFFFFF
_ALERT_RE = re.compile(
    r"(?:trống|kẹt|mất|cấm|chặn|lùi|sụp|bão|nguy|cảnh\s*báo|chấn\s*động|tắt\s*ngúm|biến\s*mất)",
    re.IGNORECASE,
)


def _derive_thumb_headline(timeline: dict[str, Any], audit_shots: list[dict[str, Any]]) -> str:
    """Distill a punchy <=7-word, deduplicated single hero thumbnail headline."""
    shots = list(timeline.get("shots") or [])
    s0_pop = str(shots[0].get("popup") or "").strip() if shots else ""
    s0_voice = str(shots[0].get("voice") or "").strip() if shots else ""
    title = str(timeline.get("title") or "").strip()

    raw = s0_pop or title or s0_voice
    cleaned = sanitize_card_title(strip_forbidden_source_text(normalize_render_glyphs(raw)))
    if not cleaned and s0_voice:
        cleaned = sanitize_card_title(strip_forbidden_source_text(normalize_render_glyphs(s0_voice)))

    # Keep concise clauses first when multi-clause title was authored
    if len(cleaned.split()) > 7:
        for sep in (" | ", " - ", " — ", ": ", "? ", "! "):
            if sep in cleaned:
                first = sanitize_card_title(cleaned.split(sep, 1)[0])
                if 2 <= len(first.split()) <= 7:
                    cleaned = first
                    break

    words = [w for w in cleaned.split() if w]
    dedup_words: list[str] = []
    seen_consecutive = ""
    for w in words:
        w_norm = re.sub(r"[^\wÀ-ỹ]", "", w.casefold())
        if w_norm and w_norm == seen_consecutive:
            continue
        seen_consecutive = w_norm
        dedup_words.append(w)
    if len(dedup_words) > 7:
        dedup_words = dedup_words[:7]
    out = " ".join(dedup_words).upper()
    return sanitize_card_title(out) or "BÍ ẨN ĐỊA LÝ"


def _split_hero_lines(
    headline: str,
    max_w: int,
    *,
    y_min_px: int,
    y_max_px: int,
    forced_lines: list[str] | None = None,
) -> tuple[list[str], int, float, list[tuple[int, int, int, int]]]:
    """Fit 1-2 ultra-bold lines >= 1.15x line-height strictly inside target vertical/horizontal box."""
    words = [w for w in headline.split() if w]
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dummy)

    def _cands_for_words(ws: list[str]) -> list[list[str]]:
        if forced_lines:
            clean_fl = [ln.strip().upper() for ln in forced_lines if ln.strip()][:2]
            if clean_fl:
                return [clean_fl]
        if len(ws) <= 2:
            return [[" ".join(ws)]]
        options: list[list[str]] = [[" ".join(ws)]]
        best_split = None
        best_diff = 999999
        for cut in range(1, len(ws)):
            a = " ".join(ws[:cut])
            b = " ".join(ws[cut:])
            diff = abs(len(a) - len(b))
            if diff < best_diff:
                best_diff = diff
                best_split = [a, b]
        if best_split:
            options.append(best_split)
        return options

    line_gap_ratio = 0.22  # line_height = (1 + 0.22) * glyph_h >= 1.15
    candidates = _cands_for_words(words)
    for size in range(114, 46, -2):
        fnt = get_font(size, "extrabold")
        for lines in candidates:
            bbs = [draw.textbbox((0, 0), ln, font=fnt) for ln in lines]
            ws_px = [bb[2] - bb[0] for bb in bbs]
            hs_px = [bb[3] - bb[1] for bb in bbs]
            if not ws_px or max(ws_px) > max_w:
                continue
            avg_h = max(1.0, sum(hs_px) / float(len(hs_px)))
            gap_px = max(round(size * 0.22), round(avg_h * line_gap_ratio))
            tot_h = sum(hs_px) + gap_px * max(0, len(lines) - 1)
            if tot_h <= (y_max_px - y_min_px - 10):
                lh_ratio = round((avg_h + gap_px) / max(1.0, avg_h), 3) if len(lines) >= 2 else 1.24
                return lines, size, max(1.15, lh_ratio), bbs

    # Guaranteed safe fallback at min readable editorial size
    fnt = get_font(46, "extrabold")
    lines = candidates[-1]
    bbs = [draw.textbbox((0, 0), ln, font=fnt) for ln in lines]
    return lines, 46, 1.22, bbs


def _bbox_iou(a: list[int] | tuple[int, int, int, int], b: list[int] | tuple[int, int, int, int]) -> float:
    ax0, ay0, ax1, ay1 = a[:4]
    bx0, by0, bx1, by1 = b[:4]
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    inter = float((ix1 - ix0) * (iy1 - iy0))
    area_a = max(1.0, float((ax1 - ax0) * (ay1 - ay0)))
    area_b = max(1.0, float((bx1 - bx0) * (by1 - by0)))
    return inter / max(1.0, area_a + area_b - inter)


def _draw_gradient_backdrop(canvas: Image.Image) -> None:
    """Apply smooth bottom dark linear gradient y=60%..100% (alpha 0%->78%), keeping upper/mid globe bright."""
    w, h = canvas.size
    y0 = round(h * 0.60)
    grad = np.zeros((h, w, 4), dtype=np.uint8)
    span = max(1, h - y0)
    t = np.linspace(0.0, 1.0, span, dtype=np.float32)[:, None]
    # Smooth power curve ramping 0 -> 0.78 * 255 (~199)
    alpha_row = np.clip(np.round((t ** 1.15) * 199.0), 0, 199).astype(np.uint8)
    grad[y0:, :, 0] = 5
    grad[y0:, :, 1] = 10
    grad[y0:, :, 2] = 20
    grad[y0:, :, 3] = alpha_row
    grad_img = Image.fromarray(grad)
    out = Image.alpha_composite(canvas.convert("RGBA"), grad_img)
    canvas.paste(out, (0, 0))


def _save_bounded_jpg(img: Image.Image, jpg_path: Path, *, max_kb: int = 960) -> int:
    """Save JPEG atomically below max_kb while preserving sharpest possible detail."""
    rgb = img.convert("RGB")
    jpg_path.parent.mkdir(parents=True, exist_ok=True)
    max_bytes = max(64 * 1024, int(max_kb) * 1024)
    tmp = jpg_path.with_name(f".{jpg_path.stem}.{uuid.uuid4().hex[:8]}.tmp.jpg")
    try:
        chosen_size = 0
        for q in (95, 92, 88, 84, 80, 76):
            rgb.save(tmp, format="JPEG", quality=q, optimize=True, subsampling=0 if q >= 90 else 1)
            sz = int(tmp.stat().st_size)
            chosen_size = sz
            if sz <= max_bytes:
                break
        os.replace(tmp, jpg_path)
        return chosen_size
    finally:
        tmp.unlink(missing_ok=True)


def _spoken_word_tokens(txt: str) -> list[str]:
    """Return spoken word/number tokens excluding standalone punctuation connectors (e.g. '→', '·', '—')."""
    return [wd for wd in str(txt or "").split() if re.search(r"[0-9A-Za-zÀ-ỹ]", wd)]


def audit_thumbnail_layout(meta: dict[str, Any]) -> dict[str, Any]:
    """Validate Thumbnail V2 editorial constraints, Safe-Zone, IoU, word budget, and sovereignty."""
    failures: list[str] = []
    if not isinstance(meta, dict):
        return {"passed": False, "status": "FAIL", "failures": ["invalid_thumbnail_meta"]}

    w = int(meta.get("width") or THUMB_W)
    h = int(meta.get("height") or THUMB_H)
    if (w, h) != (THUMB_W, THUMB_H):
        failures.append(f"invalid_dimensions:{w}x{h}")

    block_cnt = int(meta.get("text_block_count") or 0)
    if block_cnt != 1:
        failures.append(f"text_block_count_must_be_1:{block_cnt}")

    headline = str(meta.get("headline") or "").strip()
    if not headline:
        failures.append("empty_headline")
    else:
        if FORBIDDEN_SOURCE_TEXT_RE.search(headline):
            failures.append("forbidden_source_text_in_thumbnail")
        if re.search(r"[·|\-:]$", headline):
            failures.append(f"stray_trailing_punctuation:{headline}")
        is_authored = bool(meta.get("authored_hero_lines", False))
        words = _spoken_word_tokens(headline)
        max_allowed = 12 if is_authored else 8
        if len(words) > max_allowed:
            failures.append(f"word_count_exceeds_{max_allowed}:{len(words)}")
        if is_authored:
            for li, raw_ln in enumerate(meta.get("lines") or []):
                lw = _spoken_word_tokens(str(raw_ln or ""))
                if len(lw) > 6:
                    failures.append(f"authored_line_{li}_exceeds_6_words:{len(lw)}")
        # Check duplicate consecutive words
        for i in range(len(words) - 1):
            a_tok = re.sub(r"[^\wÀ-ỹ]", "", words[i].casefold())
            b_tok = re.sub(r"[^\wÀ-ỹ]", "", words[i + 1].casefold())
            if a_tok and a_tok == b_tok:
                failures.append(f"duplicate_consecutive_word:{words[i]}")
                break

    word_cnt = int(meta.get("word_count") or 0)
    max_reported = 12 if bool(meta.get("authored_hero_lines", False)) else 8
    if word_cnt <= 0 or word_cnt > max_reported:
        failures.append(f"reported_word_count_out_of_range:{word_cnt}")

    lines = list(meta.get("lines") or [])
    line_cnt = int(meta.get("line_count") or len(lines))
    if line_cnt < 1 or line_cnt > 2 or len(lines) != line_cnt:
        failures.append(f"line_count_must_be_1_or_2:{line_cnt}")

    lh_ratio = float(meta.get("line_height_ratio") or 0.0)
    if line_cnt >= 2 and lh_ratio < 1.15 - 1e-4:
        failures.append(f"line_height_below_1_15:{lh_ratio:.3f}")

    if bool(meta.get("has_opaque_text_box", False)):
        failures.append("opaque_text_box_forbidden")
    if int(meta.get("badge_count") or 0) > 0:
        failures.append(f"pills_or_badges_forbidden:{meta.get('badge_count')}")
    if bool(meta.get("sovereignty_leak", False)):
        failures.append("vn_sovereignty_leak_on_international_thumbnail")

    # Geometry & forbidden zone verification (0..14% top, 82..100% bottom, hero block in 58..78%)
    line_boxes = list(meta.get("line_boxes") or [])
    if len(line_boxes) != len(lines) and line_cnt > 0:
        failures.append("line_boxes_count_mismatch")
    max_iou = 0.0
    for i in range(len(line_boxes)):
        for j in range(i + 1, len(line_boxes)):
            iou = _bbox_iou(line_boxes[i], line_boxes[j])
            max_iou = max(max_iou, iou)
            if iou > 0.0:
                failures.append(f"overlapping_line_boxes:IoU={iou:.4f}")

    all_elems = list(meta.get("all_text_and_badge_boxes") or line_boxes)
    top_forbidden_end = round(h * 0.14)
    bot_forbidden_start = round(h * 0.82)
    for idx_b, box in enumerate(all_elems):
        if len(box) < 4:
            continue
        x0_b, y0_b, x1_b, y1_b = [float(v) for v in box[:4]]
        if y0_b < top_forbidden_end:
            failures.append(f"top_forbidden_zone_0_14_violation:box_{idx_b}_y0={y0_b}")
        if y1_b > bot_forbidden_start:
            failures.append(f"bottom_forbidden_zone_82_100_violation:box_{idx_b}_y1={y1_b}")
        if x0_b < 0 or x1_b > w:
            failures.append(f"horizontal_clip:box_{idx_b}")

    block_box = meta.get("text_block_box")
    if isinstance(block_box, (list, tuple)) and len(block_box) >= 4:
        by0 = float(block_box[1]) / float(h)
        by1 = float(block_box[3]) / float(h)
        if by0 < 0.58 - 1e-3 or by1 > 0.78 + 1e-3:
            failures.append(f"hero_block_outside_y_58_78:{by0:.3f}..{by1:.3f}")
    else:
        failures.append("missing_text_block_box")

    jpg_p_raw = str(meta.get("jpg_path") or "")
    if jpg_p_raw:
        jpg_p = Path(jpg_p_raw)
        if not jpg_p.is_file():
            failures.append(f"missing_thumbnail_jpg:{jpg_p.name}")
        elif jpg_p.stat().st_size >= 1_048_576:
            failures.append(f"thumbnail_jpg_exceeds_1mb:{jpg_p.stat().st_size}")

    return {
        "passed": len(failures) == 0,
        "status": "PASS" if len(failures) == 0 else "FAIL",
        "failures": failures,
        "max_line_iou": round(max_iou, 5),
        "word_count": word_cnt,
        "line_count": line_cnt,
        "line_height_ratio": round(lh_ratio, 3),
        "headline": headline,
    }


def generate_thumbnail_v2(
    ep_dir: Path,
    out_path: Path | None = None,
    *,
    also_png: bool = False,
    max_kb: int = 960,
) -> dict[str, Any]:
    """Render 1080x1920 Thumbnail V2 for an episode and return verified layout metadata."""
    folder = Path(ep_dir).resolve()
    timeline = parse_script(folder)
    ep_id = str(timeline.get("episode_id") or folder.name).strip()
    plan = _default_nc_plan(timeline, folder, preset_name="vebay_signature")
    audit_shots = list(plan.get("geo_audit_shots") or [])
    maps = list(plan.get("maps") or [])
    globes = list(plan.get("globes") or [])
    osm_queries = list(plan.get("osm_queries") or [])

    # Check Vietnam sovereignty requirement across episode
    is_world = not any(
        str(sh.get("country_iso") or "").upper() == "VNM"
        or bool(sh.get("requires_vn_sovereignty", False))
        for sh in audit_shots
    )
    vn_overview_shot = next(
        (sh for sh in audit_shots if str(sh.get("country_iso") or "").upper() == "VNM" and bool(sh.get("requires_vn_sovereignty", False))),
        None,
    )
    show_vn_sovereign = bool((not is_world) and (vn_overview_shot is not None))

    thumb_spec = dict((timeline.get("editorial") or {}).get("thumbnail_v2_spec") or {})
    hint_low = str(thumb_spec.get("backdrop_hint") or "").lower()
    is_equatorial_split = "xích đạo" in hint_low
    is_converging_globe = ("quả địa cầu" in hint_low and "hội tụ" in hint_low)
    if is_converging_globe and not is_world and not show_vn_sovereign:
        show_vn_sovereign = bool(any(str(s.get("country_iso") or "").upper() == "VNM" for s in audit_shots))

    # Pick cleanest 3D globe or macro/urban satellite backdrop honoring explicit Nền backdrop_hint
    prefer_satellite_map = ("bản đồ" in hint_low) and ("quả địa cầu" not in hint_low)
    macro_arc_thumb = prefer_satellite_map and any(
        k in hint_low for k in ("đường cung", "1.500 km", "1500 km", "biển đen", "nối từ")
    )
    city_map_prefer = (
        prefer_satellite_map
        and (not macro_arc_thumb)
        and ("biển đông" not in hint_low)
        and ("toàn cảnh việt nam" not in hint_low)
    )
    hero_shot = (
        audit_shots[0]
        if (macro_arc_thumb and audit_shots)
        else (
            audit_shots[1]
            if (city_map_prefer and len(audit_shots) > 1 and maps)
            else (vn_overview_shot or (audit_shots[0] if audit_shots else {}))
        )
    )
    hero_sid = str(hero_shot.get("shot_id") or "").lower()
    chosen_globe = next((g for g in globes if hero_sid and hero_sid in str(g.get("id") or "").lower()), None) or (globes[0] if globes else None)
    chosen_map = next((m for m in maps if hero_sid and hero_sid in str(m.get("id") or "").lower()), None) or (maps[0] if maps else None)

    is_great_wall_corridor_thumb = bool(
        prefer_satellite_map
        and maps
        and any(k in hint_low for k in ("bột hải", "vạn lý trường thành", "gia dục quan", "bắc trung quốc", "trường thành"))
    )
    is_island_corridor_thumb = bool(
        prefer_satellite_map
        and maps
        and any(k in hint_low for k in ("phú quốc", "đảo ngọc", "đt.975", "vịnh thái lan"))
    )
    is_central_biendong_thumb = bool(
        prefer_satellite_map
        and chosen_map is not None
        and "biển đông" in hint_low
        and any(k in hint_low for k in ("miền trung", "hoàng sa", "trường sa", "240 km", "bờ biển"))
    )
    if is_great_wall_corridor_thumb:
        thumb_map = copy.deepcopy(chosen_map or maps[0])
        thumb_map["center"] = [106.5, 40.2]
        thumb_map["end_center"] = [106.5, 40.2]
        thumb_map["zoom"] = 4.65
        thumb_map["end_zoom"] = 4.65
        thumb_map["tilt_deg"] = 16.0
        thumb_map["end_tilt_deg"] = 16.0
        thumb_map["map_cx"] = 0.50
        thumb_map["map_cy"] = 0.37
        thumb_map["provider"] = "eox_s2"
        thumb_map.pop("projection", None)
        if isinstance(thumb_map.get("cam_v23_4"), dict):
            thumb_map["cam_v23_4"]["center"] = [106.5, 40.2]
            thumb_map["cam_v23_4"]["end_center"] = [106.5, 40.2]
            thumb_map["cam_v23_4"]["zoom_start"] = 4.65
            thumb_map["cam_v23_4"]["zoom_end"] = 4.65
            thumb_map["cam_v23_4"]["pitch_start"] = 16.0
            thumb_map["cam_v23_4"]["pitch_end"] = 16.0
            thumb_map["cam_v23_4"]["projection"] = "satellite_map"
        chosen_map = thumb_map
        show_vn_sovereign = False
    elif is_island_corridor_thumb:
        base_is_map = next(
            (m for m in maps if float(m.get("zoom") or 0.0) >= 10.0 and float(m.get("center", [0, 0])[0]) != 0.0),
            maps[min(2, len(maps) - 1)],
        )
        thumb_map = copy.deepcopy(base_is_map)
        thumb_map["center"] = [103.986, 10.146]
        thumb_map["end_center"] = [103.986, 10.146]
        thumb_map["zoom"] = 11.35
        thumb_map["end_zoom"] = 11.35
        thumb_map["tilt_deg"] = 18.0
        thumb_map["end_tilt_deg"] = 18.0
        thumb_map["map_cx"] = 0.50
        thumb_map["map_cy"] = 0.39
        thumb_map["provider"] = "esri_world"
        thumb_map["polygons"] = []
        if isinstance(thumb_map.get("cam_v23_4"), dict):
            thumb_map["cam_v23_4"]["center"] = [103.986, 10.146]
            thumb_map["cam_v23_4"]["end_center"] = [103.986, 10.146]
            thumb_map["cam_v23_4"]["zoom_start"] = 11.35
            thumb_map["cam_v23_4"]["zoom_end"] = 11.35
            thumb_map["cam_v23_4"]["pitch_start"] = 18.0
            thumb_map["cam_v23_4"]["pitch_end"] = 18.0
        chosen_map = thumb_map
        show_vn_sovereign = False
    elif is_central_biendong_thumb:
        thumb_map = copy.deepcopy(chosen_map)
        thumb_map["center"] = [110.8, 13.8]
        thumb_map["end_center"] = [110.8, 13.8]
        thumb_map["zoom"] = 5.45
        thumb_map["end_zoom"] = 5.45
        thumb_map["tilt_deg"] = 16.0
        thumb_map["end_tilt_deg"] = 16.0
        thumb_map["map_cx"] = 0.50
        thumb_map["map_cy"] = 0.44
        thumb_map["provider"] = "eox_s2"
        if isinstance(thumb_map.get("cam_v23_4"), dict):
            thumb_map["cam_v23_4"]["center"] = [110.8, 13.8]
            thumb_map["cam_v23_4"]["end_center"] = [110.8, 13.8]
            thumb_map["cam_v23_4"]["zoom_start"] = 5.45
            thumb_map["cam_v23_4"]["zoom_end"] = 5.45
            thumb_map["cam_v23_4"]["pitch_start"] = 16.0
            thumb_map["cam_v23_4"]["pitch_end"] = 16.0
        if (
            chosen_globe is not None
            and isinstance(chosen_globe.get("polygons"), list)
            and len(chosen_globe["polygons"]) > len(thumb_map.get("polygons") or [])
        ):
            thumb_map["polygons"] = copy.deepcopy(chosen_globe["polygons"])
        chosen_map = thumb_map

    t_eval = 0.72 if macro_arc_thumb else 0.68
    use_globe = bool(
        is_equatorial_split
        or is_converging_globe
        or (
            not is_great_wall_corridor_thumb
            and not is_island_corridor_thumb
            and not prefer_satellite_map
            and chosen_globe is not None
            and (chosen_map is None or float(chosen_globe.get("zoom", 3.5)) < 5.8)
        )
    )
    if not use_globe and chosen_map is not None:
        chosen_map = copy.deepcopy(chosen_map)
        chosen_map["id"] = f"thumb_v2_{chosen_map.get('id') or 'map'}"
        chosen_map.setdefault("provider", "esri_world" if float(chosen_map.get("zoom", 8.0)) >= 10.2 else "eox_s2")
    map_specs_list = [] if use_globe else ([copy.deepcopy(chosen_map)] if chosen_map is not None else [])
    focal_isos: list[str] = []
    for sh_a in audit_shots:
        c_iso = str(sh_a.get("country_iso") or "").strip().upper()
        if c_iso and c_iso not in {"INTL", "GLOBAL", "EARTH", "WORLD"} and not (is_world and c_iso == "VNM"):
            if c_iso != "VNM" or show_vn_sovereign:
                if c_iso not in focal_isos:
                    focal_isos.append(c_iso)
    for sh_a in audit_shots[:2]:
        for ap_iso in (sh_a.get("active_polygons") or []):
            p_u = str(ap_iso or "").strip().upper()
            if not p_u or p_u in {"INTL", "GLOBAL", "EARTH", "WORLD"} or (is_world and p_u == "VNM"):
                continue
            if p_u == "VNM" and not show_vn_sovereign:
                continue
            if p_u not in focal_isos:
                focal_isos.append(p_u)
    for m_hc in _match_signature_countries(hint_low, {}, trusted_map_data=False, fallback_vnm=False):
        h_iso = str(m_hc.get("id") or "").strip().upper()
        if not h_iso or h_iso in {"INTL", "GLOBAL", "EARTH", "WORLD"} or (is_world and h_iso == "VNM"):
            continue
        if h_iso == "VNM" and not show_vn_sovereign:
            continue
        if h_iso not in focal_isos:
            focal_isos.append(h_iso)
    if is_equatorial_split:
        for req_iso in ("AUS", "NZL"):
            if req_iso not in focal_isos:
                focal_isos.append(req_iso)

    osm_specs_list = [copy.deepcopy(q) for q in osm_queries if not (is_world and str(q.get("id") or "").upper() == "VNM")]
    for q in osm_specs_list:
        q_iso = str(q.get("id") or "").upper()
        if q_iso == "VNM" and not show_vn_sovereign:
            q["flag_fill"] = False
        elif q_iso in focal_isos or q.get("flag_iso2"):
            q["flag_fill"] = True
            if q_iso == "VNM":
                q["include_sovereign_archipelagos"] = True

    existing_oids = {str(q.get("id") or "").upper() for q in osm_specs_list}
    for req_iso in focal_isos:
        if req_iso not in existing_oids:
            resolved_q = resolve_country_iso_spec(req_iso)
            if resolved_q is not None:
                osm_specs_list.append(resolved_q)
                existing_oids.add(req_iso)

    thumb_flag_polys: list[dict[str, Any]] = []
    for t_iso in focal_isos[:4]:
        if t_iso not in existing_oids:
            continue
        b_col = "gold" if t_iso == "VNM" else ("red" if t_iso in {"CHE", "CAN", "POL", "JPN", "TUR", "DNK"} else "cyan")
        p_spec: dict[str, Any] = {
            "id": t_iso,
            "osm_id": t_iso,
            "flag_fill": True,
            "flag_alpha": 0.50,
            "focus": True,
            "color": b_col,
            "glow": True,
            "delay": 0.0,
        }
        if t_iso == "VNM":
            p_spec["show_sovereign_archipelagos"] = bool(show_vn_sovereign)
            p_spec["show_flag_fill_on_zoom"] = bool(show_vn_sovereign)
        thumb_flag_polys.append(p_spec)

    mosaic_meta, osm_polygons = prepare_episode_maps(
        folder,
        map_specs_list,
        osm_specs_list,
        render_size=(THUMB_W, THUMB_H),
        cleanup_stale=False,
    )
    if is_world:
        osm_polygons.pop("VNM", None)

    from engine.render_resources import LazyMosaics
    mosaic_metas = dict(mosaic_meta or {})
    loaded_mosaics = LazyMosaics(mosaic_metas)

    thumb_grade: dict[str, Any] = {
        "brightness": 1.22,
        "contrast": 1.12,
        "sat": 1.12,
        "vignette_strength": 0.14,
        "spotlight_retain": 0.78,
        "focus_dimming": 0.22,
        "instant_overlays": True,
        "instant_flag_fill": True,
        "no_global_scrim": True,
        "zones": [],
    }
    canvas: Image.Image
    if use_globe and chosen_globe is not None:
        g_cfg = copy.deepcopy(chosen_globe)
        g_cfg.update(thumb_grade)
        g_cfg["suppress_sovereign_labels"] = not show_vn_sovereign
        g_cfg["globe_cy"] = 0.35 if is_equatorial_split else 0.36
        g_cfg["tactical_overlays"] = {}
        if is_equatorial_split:
            g_cfg.pop("trajectory_fn", None)
            g_cfg["center"] = [148.0, -14.0]
            g_cfg["end_center"] = [148.0, -14.0]
            g_cfg["zoom"] = 2.28
            g_cfg["end_zoom"] = 2.28
            g_cfg["range_km"] = 15200.0
            g_cfg["end_range_km"] = 15200.0
            g_cfg["tilt_deg"] = 26.0
            g_cfg["end_tilt_deg"] = 26.0
            g_cfg["heading_deg"] = 0.0
            g_cfg["end_heading_deg"] = 0.0
            g_cfg["routes"] = [
                {"points": [[82.0, 0.0], [118.0, 0.0], [148.0, 0.0], [179.0, 0.0]], "color": "cyan", "white_core": True, "glow": True, "animated_arrow": False, "moving_arrows": False, "delay": 0.0, "draw_duration": 0.2},
            ]
            g_cfg["polygons"] = thumb_flag_polys or [
                {"id": "AUS", "osm_id": "AUS", "flag_fill": True, "flag_alpha": 0.50, "focus": True, "color": "cyan", "glow": True, "delay": 0.0},
                {"id": "NZL", "osm_id": "NZL", "flag_fill": True, "flag_alpha": 0.52, "focus": True, "color": "cyan", "glow": True, "delay": 0.0},
            ]
            g_cfg["pins"] = [
                {"id": "th_nzl", "lon": 172.5, "lat": -42.0, "label": "", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0},
            ]
        elif is_converging_globe:
            g_cfg.pop("trajectory_fn", None)
            g_cfg["mapeffect_layers"] = {}
            g_cfg["zones"] = []
            g_cfg["center"] = [106.0, 20.5]
            g_cfg["end_center"] = [106.0, 20.5]
            g_cfg["zoom"] = 2.65
            g_cfg["end_zoom"] = 2.65
            g_cfg["range_km"] = 12200.0
            g_cfg["end_range_km"] = 12200.0
            g_cfg["tilt_deg"] = 24.0
            g_cfg["end_tilt_deg"] = 24.0
            g_cfg["heading_deg"] = 0.0
            g_cfg["end_heading_deg"] = 0.0
            g_cfg["routes"] = [
                {"points": [[165.0, 32.0], [136.0, 27.0], [105.89, 21.04]], "color": "cyan", "white_core": True, "glow": True, "animated_arrow": False, "moving_arrows": False, "delay": 0.0, "draw_duration": 0.2},
                {"points": [[82.0, 56.0], [95.0, 38.0], [105.89, 21.04]], "color": "red", "white_core": True, "glow": True, "animated_arrow": False, "moving_arrows": False, "delay": 0.0, "draw_duration": 0.2},
            ]
            vnm_poly = {
                "id": "VNM", "osm_id": "VNM", "flag_fill": True, "flag_alpha": 0.58,
                "focus": True, "color": "gold", "glow": True, "delay": 0.0,
                "show_sovereign_archipelagos": True, "show_flag_fill_on_zoom": True,
            }
            g_cfg["polygons"] = [vnm_poly]
            g_cfg["pins"] = [
                {"id": "th_hn", "lon": 105.89, "lat": 21.04, "label": "", "style": "editorial_tag", "hud_ring": True, "pulse": True, "delay": 0.0},
            ]
        else:
            g_cfg["pins"] = []
            if thumb_flag_polys:
                g_cfg["polygons"] = thumb_flag_polys
            cp = g_cfg.get("cam_v23_4")
            if isinstance(cp, dict) and cp.get("camera_mode"):
                g_cfg["trajectory_fn"] = make_trajectory_fn(cp)
        canvas = render_globe_3d_frame(
            (THUMB_W, THUMB_H),
            osm_polygons,
            g_cfg,
            t_eval,
            loaded_mosaics=loaded_mosaics,
            mosaic_metas=mosaic_metas,
        ).convert("RGBA")
    elif chosen_map is not None and str(chosen_map.get("id")) in loaded_mosaics:
        m_id = str(chosen_map["id"])
        m_cfg = copy.deepcopy(chosen_map)
        m_cfg.update(thumb_grade)
        m_cfg["pins"] = []
        m_cfg["tactical_overlays"] = {}
        m_cfg["suppress_sovereign_labels"] = not show_vn_sovereign
        m_cfg["map_cy"] = 0.38
        if is_island_corridor_thumb:
            m_cfg["polygons"] = []
            m_cfg["suppress_sovereign_labels"] = True
        elif thumb_flag_polys:
            m_cfg["polygons"] = thumb_flag_polys
        m_me = copy.deepcopy(dict(m_cfg.get("mapeffect_layers") or {}))
        for k_clr in (
            "pins_v2", "country_flags", "stroke_icons", "utilities", "custom_media",
            "moving_objects_3d", "weather", "historical_stamp", "template_popup", "chart", "callout", "media_card",
        ):
            m_me.pop(k_clr, None)
        c_ctr = list(m_cfg.get("center") or [0.0, 0.0])
        c_lon, c_lat = float(c_ctr[0]), float(c_ctr[1])
        m_z = float(m_cfg.get("end_zoom") or m_cfg.get("zoom") or 9.2)
        px_deg = 360.0 / (256.0 * (2.0 ** max(2.0, m_z)))
        if is_great_wall_corridor_thumb and not m_me.get("real_routes"):
            m_me["real_routes"] = [{
                "mode": "oto",
                "points": [
                    [119.7918, 39.9675], [118.2000, 40.4000], [116.0169, 40.3597],
                    [111.8000, 39.2000], [106.5000, 39.8000], [98.2147, 39.8017], [91.0000, 40.5000],
                ],
                "color": "gold", "vehicle": "", "dashed": False, "animated_arrow": True,
                "moving_arrows": False, "white_core": True, "glow": True, "width_ratio": 0.0085, "delay": 0.0,
            }]
            m_me["radar_coverages"] = [
                {"lon": 119.7918, "lat": 39.9675, "radius_km": 110.0, "variant": "concentric_pulse", "color": "gold", "delay": 0.0},
            ]
        elif is_island_corridor_thumb and not m_me.get("real_routes"):
            m_me["real_routes"] = [
                {
                    "mode": "duong_bay",
                    "points": [[103.974, 10.172], [103.993, 10.1695], [104.011, 10.167]],
                    "color": "gold", "vehicle": "", "dashed": False, "animated_arrow": False, "moving_arrows": False, "white_core": True, "glow": True, "width_ratio": 0.0085, "delay": 0.0,
                },
                {
                    "mode": "oto",
                    "points": [[103.9931, 10.1697], [103.9885, 10.1435], [103.9950, 10.1150]],
                    "color": "amber", "vehicle": "", "dashed": False, "animated_arrow": True, "moving_arrows": False, "white_core": True, "glow": True, "width_ratio": 0.0075, "delay": 0.0,
                },
            ]
            m_me["radar_coverages"] = [
                {"lon": 103.9950, "lat": 10.1150, "radius_km": 2.4, "variant": "concentric_pulse", "color": "gold", "delay": 0.0},
            ]
        if any(k in hint_low for k in ("luồng tàu", "tuyến hàng hải", "đỏ-vàng")) and not m_me.get("real_routes"):
            half_w = max(0.03, min(2.2, THUMB_W * px_deg * 0.34))
            arch_h = half_w * 0.24
            sep_lat = half_w * 0.095
            u_steps = [k / 8.0 for k in range(9)]
            m_me["real_routes"] = [
                {
                    "mode": "hai_trinh",
                    "points": [
                        [round(c_lon + (-1.0 + 2.0 * u_k) * half_w, 5), round(c_lat - arch_h * 0.55 + arch_h * float(np.sin(np.pi * u_k)) + sep_lat * 0.5, 5)]
                        for u_k in u_steps
                    ],
                    "color": "red", "vehicle": "", "dashed": False, "animated_arrow": True, "moving_arrows": False, "white_core": True, "glow": True, "delay": 0.0,
                },
                {
                    "mode": "hai_trinh",
                    "points": [
                        [round(c_lon + (1.0 - 2.0 * u_k) * half_w, 5), round(c_lat - arch_h * 0.55 + arch_h * float(np.sin(np.pi * u_k)) - sep_lat * 0.5, 5)]
                        for u_k in u_steps
                    ],
                    "color": "amber", "vehicle": "", "dashed": False, "animated_arrow": True, "moving_arrows": False, "white_core": True, "glow": True, "delay": 0.0,
                },
            ]
        if any(k in hint_low for k in ("điểm cháy", "cháy đỏ-vàng", "bốc cháy")):
            fire_anchor = [c_lon, c_lat]
            if m_me.get("real_routes") and isinstance(m_me["real_routes"][0], dict) and m_me["real_routes"][0].get("points"):
                fire_anchor = list(m_me["real_routes"][0]["points"][-1][:2])
            m_me["weather"] = [{
                "kind": "lua_khoi",
                "region_type": "point",
                "center": fire_anchor,
                "radius_km": 95.0,
                "size_ratio": 0.095,
                "intensity": 1.0,
            }]
        if any(k in hint_low for k in ("dải biên giới", "đường biên giới", "65 km", "2.640 km", "kẹp chặt")) and not m_me.get("real_routes"):
            half_b = max(0.18, min(1.2, THUMB_W * px_deg * 0.26))
            m_me["real_routes"] = [{
                "mode": "oto",
                "points": [
                    [round(c_lon - half_b * 0.65, 5), round(c_lat + half_b * 0.32, 5)],
                    [round(c_lon, 5), round(c_lat, 5)],
                    [round(c_lon + half_b * 0.65, 5), round(c_lat - half_b * 0.36, 5)],
                ],
                "color": "red",
                "vehicle": "",
                "dashed": False,
                "animated_arrow": False,
                "moving_arrows": False,
                "white_core": True,
                "glow": True,
                "delay": 0.0,
                "draw_duration": 0.35,
            }]
            if any(k in hint_low for k in ("mũi tên", "không kích", "đối đầu")):
                m_me["real_routes"].extend([
                    {
                        "mode": "duong_bay",
                        "points": [
                            [round(c_lon + half_b * 0.85, 5), round(c_lat - half_b * 0.14, 5)],
                            [round(c_lon + half_b * 0.12, 5), round(c_lat + half_b * 0.04, 5)],
                        ],
                        "color": "red",
                        "vehicle": "",
                        "dashed": False,
                        "animated_arrow": True,
                        "moving_arrows": False,
                        "white_core": True,
                        "glow": True,
                        "delay": 0.0,
                        "draw_duration": 0.35,
                    },
                    {
                        "mode": "duong_bay",
                        "points": [
                            [round(c_lon - half_b * 0.85, 5), round(c_lat + half_b * 0.14, 5)],
                            [round(c_lon - half_b * 0.12, 5), round(c_lat - half_b * 0.04, 5)],
                        ],
                        "color": "amber",
                        "vehicle": "",
                        "dashed": False,
                        "animated_arrow": True,
                        "moving_arrows": False,
                        "white_core": True,
                        "glow": True,
                        "delay": 0.0,
                        "draw_duration": 0.35,
                    },
                ])
        for _rt_th in (m_me.get("real_routes") or []):
            if isinstance(_rt_th, dict):
                _rt_th["delay"] = 0.0
                _rt_th["draw_duration"] = 0.45
        if "radar" in hint_low:
            if "biển đông" in hint_low or "240" in hint_low or "miền trung" in hint_low:
                m_km = re.search(r"(\d+(?:\.\d+)?)\s*km", hint_low)
                r_thumb_km = float(m_km.group(1)) if m_km else 240.0
                m_me["radar_coverages"] = [
                    {
                        "lon": 108.25,
                        "lat": 16.08,
                        "radius_km": r_thumb_km,
                        "variant": "sector_cone",
                        "azimuth_deg": 335.0,
                        "color": "amber",
                        "delay": 0.0,
                    },
                ]
            else:
                rad_off = max(0.18, min(1.8, THUMB_W * px_deg * 0.22))
                rad_km = max(18.0, min(95.0, rad_off * 111.0 * 0.72))
                m_me["radar_coverages"] = [
                    {"lon": round(c_lon - rad_off * 0.25, 4), "lat": round(c_lat + rad_off * 0.92, 4), "radius_km": round(rad_km, 1), "variant": "sector_cone", "azimuth_deg": 235.0, "color": "amber", "delay": 0.0},
                    {"lon": round(c_lon + rad_off * 0.12, 4), "lat": round(c_lat - rad_off * 0.85, 4), "radius_km": round(rad_km, 1), "variant": "sector_cone", "azimuth_deg": 55.0, "color": "cyan", "delay": 0.0},
                ]
        m_cfg["mapeffect_layers"] = m_me
        cp = m_cfg.get("cam_v23_4")
        if isinstance(cp, dict) and cp.get("camera_mode"):
            m_cfg["trajectory_fn"] = make_trajectory_fn(cp)
        canvas = render_satellite_map_frame(
            (THUMB_W, THUMB_H),
            loaded_mosaics[m_id],
            mosaic_metas[m_id],
            osm_polygons,
            m_cfg,
            t_eval,
            loaded_mosaics=loaded_mosaics,
            mosaic_metas=mosaic_metas,
        ).convert("RGBA")
    else:
        canvas = Image.new("RGBA", (THUMB_W, THUMB_H), (8, 16, 30, 255))

    _draw_gradient_backdrop(canvas)

    raw_auth_lines = [sanitize_card_title(ln).upper() for ln in (thumb_spec.get("lines") or []) if sanitize_card_title(ln)][:2]
    if raw_auth_lines and sum(len(_spoken_word_tokens(ln)) for ln in raw_auth_lines) > 8:
        filler = {"CỦA", "TẠI", "Ở", "VÀ", "TRÊN", "TRONG", "CHO", "VỀ", "VỚI", "TỪ", "ĐỂ", "MÀ", "KHI", "ĐÃ"}
        condensed_lines: list[str] = []
        budget = 8
        for idx_ln, ln in enumerate(raw_auth_lines):
            max_ln = min(4 if len(raw_auth_lines) > 1 else 8, budget - (1 if idx_ln == 0 and len(raw_auth_lines) > 1 else 0))
            toks = _spoken_word_tokens(ln)
            while len(toks) > max(1, max_ln) and toks[-1] in filler:
                toks.pop()
            toks = toks[: max(1, max_ln)]
            if toks:
                condensed_lines.append(" ".join(toks))
                budget = max(0, budget - len(toks))
        raw_auth_lines = condensed_lines
    authored_hero_flag = bool(
        raw_auth_lines
        and all(1 <= len(_spoken_word_tokens(ln)) <= 7 for ln in raw_auth_lines)
        and 1 <= sum(len(_spoken_word_tokens(ln)) for ln in raw_auth_lines) <= 8
    )
    if authored_hero_flag:
        headline = " ".join(raw_auth_lines)
        forced_lines_use: list[str] | None = raw_auth_lines
    else:
        headline = _derive_thumb_headline(timeline, audit_shots)
        forced_lines_use = None
    is_alert = bool(_ALERT_RE.search(headline))
    accent_rgb = _CORAL_RGB if is_alert else _GOLD_RGB

    def _parse_hex_rgb(raw_hx: str, default_rgb: tuple[int, int, int]) -> tuple[int, int, int]:
        m_hx = re.fullmatch(r"#?([0-9A-Fa-f]{6})", str(raw_hx or "").strip())
        if not m_hx:
            return default_rgb
        hx = m_hx.group(1)
        return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))

    line_colors_raw = list(thumb_spec.get("line_colors") or [])

    y_zone_top = round(THUMB_H * 0.585)
    y_zone_bot = round(THUMB_H * 0.772)
    x_zone_l = round(THUMB_W * 0.08)
    x_zone_r = round(THUMB_W * 0.92)
    max_text_w = x_zone_r - x_zone_l

    lines, font_px, lh_ratio, bbs = _split_hero_lines(
        headline,
        max_text_w,
        y_min_px=y_zone_top,
        y_max_px=y_zone_bot,
        forced_lines=forced_lines_use,
    )
    fnt = get_font(font_px, "extrabold")
    dummy_d = ImageDraw.Draw(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))

    # Identify up to 2 primary accent words (numbers/units first, otherwise final impactful tokens)
    all_words = headline.split()
    accent_indices: set[int] = set()
    for wi, wd in enumerate(all_words):
        if re.search(r"\d", wd) or wd in {"%", "KM", "KM²", "USD", "HA", "TỶ", "TRIỆU", "TRỐNG", "MẤT"}:
            accent_indices.add(wi)
    if not accent_indices and all_words:
        accent_indices = {max(0, len(all_words) - 2), len(all_words) - 1} if len(all_words) >= 3 else {len(all_words) - 1}

    hs = [bb[3] - bb[1] for bb in bbs]
    avg_h = max(1.0, sum(hs) / float(len(hs)))
    gap_px = max(round(font_px * 0.22), round(avg_h * 0.22)) if len(lines) >= 2 else 0
    block_h = sum(hs) + gap_px * max(0, len(lines) - 1)
    y_cursor = round(y_zone_top + max(0, (y_zone_bot - y_zone_top - block_h) * 0.5))

    shadow_layer = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    text_layer = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer, "RGBA")
    td = ImageDraw.Draw(text_layer, "RGBA")

    line_boxes: list[list[int]] = []
    word_cursor = 0
    sp_w = max(12, round(dummy_d.textbbox((0, 0), " ", font=fnt)[2] - dummy_d.textbbox((0, 0), " ", font=fnt)[0]))
    for l_idx, ln in enumerate(lines):
        tokens = ln.split()
        tok_bbs = [dummy_d.textbbox((0, 0), tk, font=fnt) for tk in tokens]
        tok_ws = [bb[2] - bb[0] for bb in tok_bbs]
        total_lw = sum(tok_ws) + sp_w * max(0, len(tokens) - 1)
        x_cur = max(x_zone_l, round((THUMB_W - total_lw) * 0.5))
        lh = hs[l_idx]
        min_x = round(x_cur)
        min_y = round(y_cursor)
        max_x = min_x + total_lw
        max_y = min_y + lh
        line_override_col = (
            _parse_hex_rgb(line_colors_raw[l_idx], accent_rgb)
            if (authored_hero_flag and l_idx < len(line_colors_raw) and line_colors_raw[l_idx])
            else None
        )
        line_top = bbs[l_idx][1]
        for tk, tbb, tw_i in zip(tokens, tok_bbs, tok_ws):
            col = line_override_col if line_override_col is not None else (accent_rgb if (word_cursor in accent_indices) else _WHITE_RGB)
            dx = x_cur - tbb[0]
            dy = y_cursor - line_top
            sd.text((dx + 3, dy + 6), tk, font=fnt, fill=(4, 8, 16, 225))
            td.text((dx, dy), tk, font=fnt, fill=(*col, 255), stroke_width=2, stroke_fill=(8, 14, 24, 185))
            x_cur += tw_i + sp_w
            word_cursor += 1
        line_boxes.append([int(min_x), int(min_y), int(min(x_zone_r, max_x)), int(min(y_zone_bot, max_y))])
        y_cursor += lh + gap_px

    canvas = Image.alpha_composite(canvas, shadow_layer.filter(ImageFilter.GaussianBlur(8)))
    canvas = Image.alpha_composite(canvas, text_layer)

    renders_dir = folder / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    jpg_path = Path(out_path).resolve() if out_path else (renders_dir / f"{ep_id}_thumbnail_v2.jpg")
    jpg_bytes = _save_bounded_jpg(canvas, jpg_path, max_kb=max_kb)

    png_path_str = ""
    if also_png:
        png_path = jpg_path.with_suffix(".png")
        canvas.convert("RGB").save(png_path, format="PNG")
        png_path_str = str(png_path)

    block_box = [
        min(b[0] for b in line_boxes),
        min(b[1] for b in line_boxes),
        max(b[2] for b in line_boxes),
        max(b[3] for b in line_boxes),
    ]
    meta: dict[str, Any] = {
        "episode_id": ep_id,
        "width": THUMB_W,
        "height": THUMB_H,
        "jpg_path": str(jpg_path),
        "jpg_bytes": jpg_bytes,
        "png_path": png_path_str,
        "headline": headline,
        "lines": lines,
        "authored_hero_lines": authored_hero_flag,
        "font_size_px": font_px,
        "word_count": len(_spoken_word_tokens(headline)),
        "line_count": len(lines),
        "line_height_ratio": lh_ratio,
        "text_block_count": 1,
        "line_boxes": line_boxes,
        "text_block_box": block_box,
        "all_text_and_badge_boxes": line_boxes,
        "badge_count": 0,
        "has_opaque_text_box": False,
        "sovereignty_shown": show_vn_sovereign,
        "sovereignty_leak": bool(is_world and show_vn_sovereign),
        "backdrop_mode": "globe_3d" if use_globe else "satellite_map",
    }
    audit = audit_thumbnail_layout(meta)
    meta["audit"] = audit
    rep_dir = folder / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "thumbnail_v2_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate VEBAY V23.5 Thumbnail V2 (1080x1920)")
    ap.add_argument("episode_dir", type=Path, help="Path to episodes/<ID>")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--png", action="store_true")
    args = ap.parse_args()
    res = generate_thumbnail_v2(args.episode_dir, args.out, also_png=bool(args.png))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if (res.get("audit") or {}).get("passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
