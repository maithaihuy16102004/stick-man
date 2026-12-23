"""VEBAY V23.5 Automated 5-Gate Pre/Post-Render QA Release Gate.

Blocks rendering or batch release whenever ANY of the 5 invariants fail:
1. Geo Accuracy & Sovereignty Isolation (`audit_shot_geo_accuracy`)
2. Safe-Zone & Camera Diversity (no dup camera_mode, 3D globe < 5.8, zero trim-path leak, no zoom replay)
3. Editorial Cards & Clean UI (no "BẢN ĐỒ TÀI LIỆU", no trailing '·', <=7w card caption, non-dup sublabel)
4. EBU R128 (-14.0 +/- 0.5 LUFS, LRA 3.5..5.0 LU, TP <= -1.0 dBTP) + Zero Trailing Audio Artifact
5. Thumbnail V2 Layout Audit (`audit_thumbnail_layout`)
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone
import json
import os
import re
import subprocess
import sys
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.delivery_policy import (DELIVERY_FPS, DELIVERY_POLICY_VERSION, DELIVERY_LUFS,
                                    DELIVERY_LUFS_TOLERANCE, DELIVERY_LRA_RANGE,
                                    DELIVERY_TRUE_PEAK, DELIVERY_TAIL_DBFS,
                                    compute_code_sha256)
from engine.editor_nhieuchuyen.geo_accuracy_audit import (
    FORBIDDEN_SOURCE_TEXT_RE,
    GeoAccuracyError,
    audit_shot_geo_accuracy,
)
from engine.editor_nhieuchuyen.renderer import _default_nc_plan
from engine.editor_nhieuchuyen.tokens import SAFE_B_RATIO, SAFE_L_RATIO, SAFE_R_RATIO, SAFE_T_RATIO
from engine.universal_script_parser import parse_script
from tools.export_v23_4_review_pack import _measure_ebur128, _probe_media
from tools.generate_thumbnail_v2 import _spoken_word_tokens, audit_thumbnail_layout

_CORRIDOR_OR_ROUTE_HINT_RE = re.compile(
    r"(?:tuyến|hành\s*lang|cao\s*tốc|đại\s*lộ|biên\s*giới|nối\s+từ|bay\s+từ|chạy\s+từ|đường\s*tàu|xích\s*đạo|sống\s*núi\s*lửa|"
    r"sông\s+|kênh\s+|đường\s*(?:sắt|biển|nối|vành\s*đai)|10\s*làn|40\s*km|tonle\s*sap|funan)",
    re.IGNORECASE,
)


def _norm_txt(txt: Any) -> str:
    return re.sub(r"[^0-9a-zA-ZÀ-ỹ]+", " ", str(txt or "")).strip().upper()


def _audit_image_sources(folder: Path) -> list[str]:
    source_path = folder / "assets" / "script_links" / "source.json"
    if not source_path.is_file():
        return []
    try:
        rows = json.loads(source_path.read_text(encoding="utf-8")).get("files", [])
    except (OSError, ValueError, AttributeError):
        return ["invalid_image_source_manifest"]
    errors = []
    required = ("origin_page", "real_location", "capture_date", "rights_holder", "license_terms", "attribution")
    episode_name = folder.name.casefold()
    for row in rows:
        name = str(row.get("path") or "unnamed")
        for field in required:
            if not str(row.get(field) or "").strip():
                errors.append(f"{name}:missing_{field}")
        evidence = f"{row.get('source_url', '')} {row.get('origin_page', '')} {row.get('real_location', '')}".casefold()
        if "phu_quoc" in episode_name and re.search(r"da[-_ ]nang", evidence):
            errors.append(f"{name}:location_conflict_da_nang_vs_phu_quoc")
    return errors


def _audit_voice_contract(folder: Path) -> tuple[list[str], list[dict[str, Any]]]:
    errors, review = [], []
    try:
        manifest = json.loads((folder / "audio" / "tts_manifest.json").read_text(encoding="utf-8"))
        timing = json.loads((folder / "reports" / "voice_edit_timeline.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"missing_or_invalid_voice_evidence:{exc}"], []
    for row in manifest.get("shots", []):
        sid = str(row.get("shot_id") or "")
        requested, resolved = row.get("owner_mood_requested"), row.get("owner_mood_resolved")
        if requested not in {"hook", "story", "climax", "finale"} or requested != resolved:
            errors.append(f"{sid}:mood_mismatch:{requested}:{resolved}")
        evidence = timing.get("shots", {}).get(sid, {})
        wav = folder / "audio" / f"{sid}.wav"
        if not wav.is_file() or evidence.get("wav_sha256") != hashlib.sha256(wav.read_bytes()).hexdigest():
            errors.append(f"{sid}:word_timings_wav_hash_mismatch")
        if not evidence.get("word_timings"):
            errors.append(f"{sid}:missing_measured_word_timings")
        review.extend({"shot_id": sid, **flag} for flag in evidence.get("suspected_terms", []))
    if not manifest.get("shots"):
        errors.append("empty_tts_manifest")
    return errors, review


def _check_audio_tail_clean(media_path: Path) -> dict[str, Any]:
    """Extract final 0.35s of rendered audio via ffmpeg and detect hard trailing syllable/click cutoffs."""
    ffmpeg_bin = "ffmpeg"
    tmp_wav = media_path.with_name(f".{media_path.stem}.{uuid.uuid4().hex[:8]}.tail.wav")
    try:
        proc = subprocess.run(
            [
                ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
                "-sseof", "-0.35", "-i", str(media_path),
                "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                str(tmp_wav),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not tmp_wav.is_file():
            return {"passed": False, "reason": "ffmpeg_tail_extract_failed", "tail_last_12ms_dbfs": None}
        with wave.open(str(tmp_wav), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            sr = wf.getframerate() or 48000
        samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        if samples.size == 0:
            return {"passed": True, "reason": "empty_tail", "tail_last_12ms_dbfs": -90.0}
        n_end = max(1, min(samples.size, round(0.012 * sr)))
        tail_seg = samples[-n_end:]
        rms = float(np.sqrt(np.mean(tail_seg * tail_seg)))
        last_db = round(20.0 * np.log10(max(rms, 1e-7)), 2)
        end_peak = float(np.max(np.abs(tail_seg[-min(tail_seg.size, round(0.004 * sr)):])))
        # Hard abrupt syllable cutoff at boundary exceeds -22 dBFS or leaves loud boundary transient > 0.14
        clean = (last_db <= DELIVERY_TAIL_DBFS) and (end_peak <= 10 ** (DELIVERY_TAIL_DBFS / 20))
        return {
            "passed": clean,
            "tail_last_12ms_dbfs": last_db,
            "tail_end_4ms_peak": round(end_peak, 4),
            "reason": "ok" if clean else f"trailing_audio_cutoff:last_12ms={last_db}dBFS,peak={end_peak:.3f}",
        }
    finally:
        tmp_wav.unlink(missing_ok=True)


def run_pre_render_qa_gate(ep_dir: Path) -> dict[str, Any]:
    """Run Gates 1-3 strictly from compiled episode timeline + V23.5 scene specs before rendering."""
    folder = Path(ep_dir).resolve()
    timeline = parse_script(folder)
    ep_id = str(timeline.get("episode_id") or folder.name).strip()
    plan = _default_nc_plan(timeline, folder, preset_name="vebay_signature")
    audit_shots = list(plan.get("geo_audit_shots") or [])
    maps = {str(m.get("id")): m for m in (plan.get("maps") or []) if isinstance(m, dict) and m.get("id")}
    globes = {str(g.get("id")): g for g in (plan.get("globes") or []) if isinstance(g, dict) and g.get("id")}
    nc_shots = dict(plan.get("shots") or {})

    try:
        cam_rep = audit_shot_geo_accuracy(
            audit_shots,
            episode_id=ep_id,
            ep_dir=folder,
            write_report=True,
        )
    except GeoAccuracyError as exc:
        rep_path = folder / "reports" / "audit_camera_report.json"
        if rep_path.is_file():
            try:
                cam_rep = json.loads(rep_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cam_rep = {"overall_status": "FAIL", "errors": [str(exc)], "shots": []}
        else:
            cam_rep = {"overall_status": "FAIL", "errors": [str(exc)], "shots": []}

    # Gate 1: Geo Accuracy & Sovereignty Isolation
    g1_errors = list(cam_rep.get("errors") or [])
    if cam_rep.get("overall_status") != "PASS":
        g1_errors = g1_errors or ["geo_accuracy_audit_failed"]
    gate1 = {"passed": len(g1_errors) == 0, "errors": g1_errors, "shot_count": len(audit_shots)}

    # Gate 2: Safe-Zone, Camera Diversity, 3D Globe Coverage & Zero Route Leak
    g2_errors: list[str] = []
    prev_mode = ""
    prev_iso = ""
    prev_ll: tuple[float, float] | None = None
    prev_z_end: float | None = None
    sh_by_id = {str(s.get("id")): s for s in (timeline.get("shots") or []) if isinstance(s, dict)}
    n_shots = len(audit_shots)
    for idx, sh in enumerate(audit_shots):
        sid = str(sh.get("shot_id") or f"SHOT_{idx + 1:02d}")
        scfg = nc_shots.get(sid) or {}
        cm = str(sh.get("camera_mode") or "")
        tr = str(sh.get("transition_in") or "")
        z_start = float(sh.get("zoom_start", 6.0))
        z_min = float(sh.get("zoom_min", z_start))
        z_end = float(sh.get("zoom_end", 6.0))
        cur_iso = str(sh.get("country_iso") or "")
        cur_ll = (float(sh.get("lon", 0.0)), float(sh.get("lat", 0.0)))
        end_ll = (float(sh.get("end_lon", cur_ll[0])), float(sh.get("end_lat", cur_ll[1])))
        b0_deg = float(sh.get("bearing_start", sh.get("bearing", 0.0)))
        b1_deg = float(sh.get("bearing", b0_deg))

        if (
            abs(z_end - z_start) < 0.04
            and abs(end_ll[0] - cur_ll[0]) < 1e-4
            and abs(end_ll[1] - cur_ll[1]) < 1e-4
            and abs(b1_deg - b0_deg) < 0.4
        ):
            g2_errors.append(f"{sid}:dead_camera_interval")

        if cm == prev_mode and prev_mode:
            g2_errors.append(f"{sid}:consecutive_duplicate_camera_mode:{cm}")
        prev_mode = cm

        if z_min < 5.8:
            g_id = str(scfg.get("globe_id") or scfg.get("hybrid_globe_id") or "")
            g_spec = globes.get(g_id)
            if not g_spec or str(g_spec.get("projection") or "") != "globe":
                g2_errors.append(f"{sid}:zoom_below_5_8_missing_3d_globe")

        if prev_ll is not None:
            dist = float(np.hypot(((cur_ll[0] - prev_ll[0] + 540.0) % 360.0) - 180.0, cur_ll[1] - prev_ll[1]))
            same_country = bool(cur_iso and prev_iso and cur_iso == prev_iso)
            same_site = same_country and dist < 0.08
            if same_site and tr in {"speed_ramp_zoom", "globe_arc"}:
                g2_errors.append(f"{sid}:same_site_zoom_replay_transition:{tr}")
            tier_now = str(sh.get("zoom_tier") or "")
            if same_country and dist < 12.0 and 0 < idx < n_shots - 1 and tier_now not in {"globe", "macro_globe"} and cm != "orbital_pullout":
                continuous_from_prev_globe = bool(z_start < 5.8 and prev_z_end is not None and prev_z_end < 5.8 and z_min >= z_start - 0.05)
                if z_min < 5.8 and not continuous_from_prev_globe:
                    g2_errors.append(f"{sid}:domestic_mid_shot_space_bounce:z_min={z_min:.2f}")
        prev_iso = cur_iso
        prev_ll = cur_ll
        prev_z_end = z_end

        # Check trim-path routes: no Finale route leak, and no unmotivated single-point route
        m_spec = maps.get(str(scfg.get("map_id") or ""))
        g_spec = globes.get(str(scfg.get("globe_id") or scfg.get("hybrid_globe_id") or ""))
        active_routes = list((m_spec or {}).get("routes") or (g_spec or {}).get("routes") or [])
        raw_sh = sh_by_id.get(sid) or {}
        vspec = dict(raw_sh.get("v23_4_spec") or {}) if isinstance(raw_sh.get("v23_4_spec"), dict) else {}
        has_explicit_route = bool(vspec.get("route_points")) or (vspec.get("from_lon") is not None and vspec.get("from_lat") is not None)
        if idx == n_shots - 1 and active_routes and not vspec.get("route_points"):
            g2_errors.append(f"{sid}:finale_trim_path_route_leak")
        for r_idx, rt in enumerate(active_routes):
            pts = list(rt.get("points") or []) if isinstance(rt, dict) else []
            if len(pts) < 2:
                g2_errors.append(f"{sid}:route_{r_idx}_fewer_than_2_points")
            elif not has_explicit_route and cm != "corridor_tracking":
                txt_blob = f"{raw_sh.get('popup', '')} {raw_sh.get('voice', '')} {raw_sh.get('visual', '')}"
                if not _CORRIDOR_OR_ROUTE_HINT_RE.search(txt_blob) and float(sh.get("zoom_end", 6.0)) >= 13.0:
                    g2_errors.append(f"{sid}:closeup_non_corridor_route_leak")

        wboxes = [b for b in (sh.get("widget_boxes_norm") or []) if isinstance(b, (list, tuple)) and len(b) >= 4]
        for b_idx, box in enumerate(wboxes):
            x0_n, y0_n, x1_n, y1_n = [float(v) for v in box[:4]]
            if x0_n < SAFE_L_RATIO - 0.015 or x1_n > SAFE_R_RATIO + 0.015 or y0_n < SAFE_T_RATIO - 0.015 or y1_n > SAFE_B_RATIO + 0.015:
                g2_errors.append(f"{sid}:widget_{b_idx}_outside_safe_zone:{box}")
        for i_b in range(len(wboxes)):
            ax0, ay0, ax1, ay1 = [float(v) for v in wboxes[i_b][:4]]
            for j_b in range(i_b + 1, len(wboxes)):
                bx0, by0, bx1, by1 = [float(v) for v in wboxes[j_b][:4]]
                ix0, iy0 = max(ax0, bx0), max(ay0, by0)
                ix1, iy1 = min(ax1, bx1), min(ay1, by1)
                if ix1 > ix0 and iy1 > iy0:
                    inter = (ix1 - ix0) * (iy1 - iy0)
                    union = max(1e-6, (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter)
                    iou = inter / union
                    if iou > 0.02:
                        g2_errors.append(f"{sid}:widget_box_collision_iou={iou:.2f}")

    gate2 = {
        "passed": len(g2_errors) == 0,
        "errors": g2_errors,
        "camera_modes_used": cam_rep.get("camera_modes_used", []),
        "transitions_used": cam_rep.get("transitions_used", []),
    }

    # Gate 3: Editorial Card Text, Compound Units, Non-Duplicate Sublabels & Clean UI
    g3_errors: list[str] = []
    for sh in audit_shots:
        sid = str(sh.get("shot_id") or "")
        kicker = str(sh.get("header_kicker") or "").strip()
        if "bản đồ tài liệu" in kicker.lower():
            g3_errors.append(f"{sid}:forbidden_default_kicker_ban_do_tai_lieu")

        c_title = str(sh.get("card_title") or "").strip()
        if c_title and re.search(r"[·|\-:]$", c_title):
            g3_errors.append(f"{sid}:stray_trailing_punctuation_in_card_title:{c_title}")

        c_cap = str(sh.get("card_caption") or "").strip()
        if c_cap:
            lex_cap_words = [wd for wd in c_cap.split() if re.search(r"[\wÀ-ỹ]", wd)]
            raw_sh_chk = sh_by_id.get(sid) or {}
            has_explicit_cap = bool(
                ((raw_sh_chk.get("v23_4_spec") or {}).get("inset_card") or {}).get("card_caption")
                or raw_sh_chk.get("card_caption")
            )
            max_cap_lex = 8 if has_explicit_cap else 7
            if len(lex_cap_words) > max_cap_lex:
                g3_errors.append(f"{sid}:card_caption_exceeds_word_budget:{len(lex_cap_words)}>{max_cap_lex}")

        headline_n = _norm_txt(sh.get("headline"))
        sub_n = _norm_txt(sh.get("stat_sublabel"))
        if headline_n and sub_n and sub_n == headline_n:
            g3_errors.append(f"{sid}:stat_sublabel_duplicates_headline:{sh.get('stat_sublabel')}")

        raw_sh = sh_by_id.get(sid) or {}
        for txt_field in (
            raw_sh.get("voice"),
            raw_sh.get("popup"),
            sh.get("headline"),
            c_title,
            c_cap,
            sh.get("stat_sublabel"),
            *(sh.get("overlay_texts") or []),
        ):
            t_str = str(txt_field or "").strip()
            if t_str and FORBIDDEN_SOURCE_TEXT_RE.search(t_str):
                g3_errors.append(f"{sid}:forbidden_source_attribution:{t_str[:60]}")
                break

    from engine.editorial_evidence import image_evidence_errors, build_claim_table
    g3_errors.extend(image_evidence_errors(folder, timeline.get("shots") or []))
    claims = build_claim_table(folder, timeline.get("shots") or [])
    g3_errors.extend(f"{row['shot']}:claim_source_date_unverified:{row['claim'][:90]}"
                     for row in claims["claims"] if row["status"] != "VERIFIED")
    context_errors = []
    for scene in list(maps.values()) + list(globes.values()):
        layers = scene.get("mapeffect_layers") or {}
        context_errors.extend(f"{scene['id']}:{issue}" for issue in layers.get("context_errors", []))
    g3_errors.extend(context_errors)
    gate3 = {"passed": len(g3_errors) == 0, "errors": g3_errors}
    all_errs = g1_errors + g2_errors + g3_errors
    return {
        "episode_id": ep_id,
        "phase": "pre_render",
        "status": "PASS" if not all_errs else "BLOCK",
        "passed": len(all_errs) == 0,
        "blocked_reasons": all_errs,
        "gates": {
            "geo_accuracy_and_sovereignty": gate1,
            "safe_zone_and_camera_diversity": gate2,
            "editorial_cards_and_clean_ui": gate3,
        },
        "camera_report": cam_rep,
        "visual_context_errors": context_errors,
        "claim_source_table": claims,
    }


def _audit_render_report_gates(folder: Path) -> tuple[list[str], dict[str, Any]]:
    """Verify nc_render_report photo warnings (white-BG rejection) and <=2.5s visual event gaps."""
    rep_path = folder / "reports" / "nc_render_report.json"
    if not rep_path.is_file():
        return [], {"present": False, "white_bg_rejected": 0, "dead_visual_gaps": []}
    try:
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"invalid_nc_render_report:{exc}"], {"present": True, "parse_error": str(exc)}

    errors: list[str] = []
    white_rej = 0
    for warn in (rep.get("photo_warnings") or []):
        if not isinstance(warn, dict):
            continue
        reason = str(warn.get("reason") or warn.get("warning") or "")
        if "white_background_diagram_rejected" in reason:
            white_rej += 1
            sid = str(warn.get("shot_id") or "SHOT")
            pid = str(warn.get("photo_id") or "")
            errors.append(f"{sid}:white_background_diagram_rejected:{pid}")

    events_by_shot: dict[str, list[float]] = {}
    raw_events = rep.get("visual_events") or []
    for ev in raw_events:
        if not isinstance(ev, dict):
            continue
        sid = str(ev.get("shot_id") or "").strip()
        if sid and ev.get("at_seconds") is not None:
            events_by_shot.setdefault(sid, []).append(float(ev["at_seconds"]))

    dead_gaps: list[dict[str, Any]] = []
    if raw_events:
        tl: dict[str, Any] = {}
        fps = max(1.0, float(rep.get("fps") or DELIVERY_FPS))
        rep_total_frames = int(rep.get("total_frames") or 0)
        tl_json_path = folder / "episode_timeline.json"
        if tl_json_path.is_file():
            try:
                tl_cand = json.loads(tl_json_path.read_text(encoding="utf-8"))
                cand_shots = tl_cand.get("shots") or []
                cand_end = int(cand_shots[-1].get("end_frame", 0)) if cand_shots else 0
                if cand_shots and (rep_total_frames <= 0 or abs(cand_end - rep_total_frames) <= 2):
                    tl = tl_cand
                    fps = max(1.0, float(rep.get("fps") or tl.get("fps") or DELIVERY_FPS))
            except Exception:
                tl = {}
        if not tl and events_by_shot:
            ordered_sids: list[str] = []
            for ev in raw_events:
                sid = str((ev or {}).get("shot_id") or "").strip() if isinstance(ev, dict) else ""
                if sid and sid not in ordered_sids:
                    ordered_sids.append(sid)
            if len(ordered_sids) >= 2 and rep_total_frames > 0:
                total_dur_s = rep_total_frames / fps
                starts_s = [min(events_by_shot[sid]) for sid in ordered_sids]
                # Only trust event-derived shot windows when first/last spans stay ordered and bounded.
                if all(starts_s[i] <= starts_s[i + 1] + 0.05 for i in range(len(starts_s) - 1)) and starts_s[-1] < total_dur_s:
                    tl = {
                        "fps": fps,
                        "shots": [
                            {
                                "id": sid,
                                "start_frame": round(starts_s[idx] * fps),
                                "end_frame": round((starts_s[idx + 1] if idx + 1 < len(ordered_sids) else total_dur_s) * fps),
                            }
                            for idx, sid in enumerate(ordered_sids)
                        ],
                    }
        if not tl:
            try:
                tl = parse_script(folder)
                fps = max(1.0, float(rep.get("fps") or tl.get("fps") or DELIVERY_FPS))
            except Exception:
                tl = {}
        for sh in (tl.get("shots") or []):
            if not isinstance(sh, dict):
                continue
            sid = str(sh.get("id") or "")
            t0 = float(sh.get("start_frame", 0)) / fps
            t1 = float(sh.get("end_frame", 0)) / fps
            if (t1 - t0) <= 2.55:
                continue
            pts = sorted({t0, t1, *[t for t in events_by_shot.get(sid, []) if t0 - 0.05 <= t <= t1 + 0.05]})
            max_gap = max((pts[i + 1] - pts[i] for i in range(len(pts) - 1)), default=(t1 - t0))
            if max_gap > 2.55:
                dead_gaps.append({"shot_id": sid, "max_gap_s": round(max_gap, 3)})
                errors.append(f"{sid}:dead_visual_interval_gt_2_5s:{max_gap:.2f}s")

    return errors, {"present": True, "white_bg_rejected": white_rej, "dead_visual_gaps": dead_gaps}


def run_post_render_qa_gate(
    ep_dir: Path,
    video_path: Path,
    thumbnail_meta: dict[str, Any] | None = None,
    *,
    mode: str = "preview",
    strict_lra: bool = True,
) -> dict[str, Any]:
    """Run all 5 Release QA Gates after render & write <ep_dir>/reports/audit_release_report.json."""
    folder = Path(ep_dir).resolve()
    vid = Path(video_path).resolve()
    video_sha256 = ""
    if vid.is_file():
        digest = hashlib.sha256()
        with vid.open("rb") as media_stream:
            for chunk in iter(lambda: media_stream.read(1024 * 1024), b""):
                digest.update(chunk)
        video_sha256 = digest.hexdigest()
    pre = run_pre_render_qa_gate(folder)
    ep_id = pre["episode_id"]

    # Gate 4: EBU R128 & Zero Trailing Audio Artifact + Media Stream Verification
    g4_errors: list[str] = []
    ebur: dict[str, Any] = {}
    probe: dict[str, Any] = {}
    tail_chk: dict[str, Any] = {}
    vid_bytes = 0
    if not vid.is_file():
        g4_errors.append(f"missing_rendered_video:{vid}")
    else:
        vid_bytes = int(vid.stat().st_size)
        if mode == "preview" and vid_bytes >= 8 * 1024 * 1024:
            g4_errors.append(f"preview_video_exceeds_8mb:{vid_bytes}")
        ebur = _measure_ebur128(vid)
        probe = _probe_media(vid)
        tail_chk = _check_audio_tail_clean(vid)

        lufs = ebur.get("integrated_lufs")
        lra = ebur.get("lra_lu")
        tp = ebur.get("true_peak_dbtp")
        if lufs is None or abs(float(lufs) - DELIVERY_LUFS) > DELIVERY_LUFS_TOLERANCE:
            g4_errors.append(f"integrated_lufs_out_of_target[-14.2,-13.8]:{lufs}")
        if strict_lra and (lra is None or not (DELIVERY_LRA_RANGE[0] <= float(lra) <= DELIVERY_LRA_RANGE[1])):
            g4_errors.append(f"lra_out_of_target[3.8,4.5]:{lra}")
        if tp is None or float(tp) > DELIVERY_TRUE_PEAK:
            g4_errors.append(f"true_peak_exceeds_minus_1_5_dbtp:{tp}")
        if not tail_chk.get("passed"):
            g4_errors.append(str(tail_chk.get("reason") or "trailing_audio_cutoff"))

        streams = list(probe.get("streams") or [])
        v_st = next((s for s in streams if s.get("codec_type") == "video"), None)
        a_st = next((s for s in streams if s.get("codec_type") == "audio"), None)
        if not v_st or not a_st:
            g4_errors.append("missing_audio_or_video_stream")
        else:
            if mode == "production" and (int(v_st.get("width") or 0), int(v_st.get("height") or 0)) != (1080, 1920):
                g4_errors.append(f"production_resolution_mismatch:{v_st.get('width')}x{v_st.get('height')}")
            if mode == "preview" and (int(v_st.get("width") or 0), int(v_st.get("height") or 0)) != (540, 960):
                g4_errors.append(f"preview_resolution_mismatch:{v_st.get('width')}x{v_st.get('height')}")
            if int(a_st.get("sample_rate") or 0) != 48000 or int(a_st.get("channels") or 0) != 2:
                g4_errors.append(f"audio_format_mismatch:{a_st.get('sample_rate')}Hz/{a_st.get('channels')}ch")
            r_fps_raw = str(v_st.get("r_frame_rate") or "0/1")
            fps_num, _, fps_den = r_fps_raw.partition("/")
            try:
                fps_val = float(fps_num) / max(1.0, float(fps_den or 1.0))
            except ValueError:
                fps_val = 0.0
            if abs(fps_val - float(DELIVERY_FPS)) > 0.25:
                g4_errors.append(f"fps_not_locked_{DELIVERY_FPS}:{r_fps_raw}")

    gate4 = {
        "passed": len(g4_errors) == 0,
        "errors": g4_errors,
        "video_path": str(vid),
        "video_bytes": vid_bytes,
        "video_mb": round(vid_bytes / (1024 * 1024), 3),
        "ebur128": ebur,
        "audio_tail": tail_chk,
    }

    # Gate 5: Thumbnail V2 Layout Audit
    meta_use = thumbnail_meta
    if meta_use is None:
        meta_p = folder / "reports" / "thumbnail_v2_meta.json"
        if meta_p.is_file():
            meta_use = json.loads(meta_p.read_text(encoding="utf-8"))
    if meta_use is None:
        gate5: dict[str, Any] = {"passed": False, "status": "FAIL", "errors": ["missing_thumbnail_v2_meta"]}
    else:
        t_aud = audit_thumbnail_layout(meta_use)
        t_errs = list(t_aud.get("failures") or [])
        t_words = _spoken_word_tokens(str(meta_use.get("headline") or ""))
        if len(t_words) > 8 or int(meta_use.get("word_count") or 0) > 8:
            msg = f"thumbnail_word_count_exceeds_8:{max(len(t_words), int(meta_use.get('word_count') or 0))}"
            if msg not in t_errs:
                t_errs.append(msg)
        g5_passed = bool(t_aud.get("passed")) and not t_errs
        gate5 = {
            "passed": g5_passed,
            "status": "PASS" if g5_passed else "FAIL",
            "errors": t_errs,
            "meta": {
                "headline": meta_use.get("headline"),
                "lines": meta_use.get("lines"),
                "jpg_path": meta_use.get("jpg_path"),
                "jpg_bytes": meta_use.get("jpg_bytes"),
                "word_count": meta_use.get("word_count"),
                "line_count": meta_use.get("line_count"),
                "line_height_ratio": meta_use.get("line_height_ratio"),
            },
        }

    all_errors = list(pre["blocked_reasons"]) + g4_errors + list(gate5["errors"])
    render_rep_errors, render_rep_audit = _audit_render_report_gates(folder)
    all_errors.extend(render_rep_errors)
    voice_errors, voice_review = _audit_voice_contract(folder)
    all_errors.extend(voice_errors)
    sfx_onset_review = []
    try:
        ducking = json.loads((folder / "reports" / "audio_ducking_report.json").read_text(encoding="utf-8"))
        voice_timing = json.loads((folder / "reports" / "voice_edit_timeline.json").read_text(encoding="utf-8"))
        if ducking.get("sfx_masking_vo"):
            all_errors.append("sfx_masking_voice_after_ducking")
        words = [word for row in voice_timing.get("shots", {}).values() for word in row.get("word_timings", [])]
        for cue in ducking.get("cue_alignment", []):
            at = float(cue.get("at_seconds", 0))
            for word in words:
                if abs(at - float(word["start_s"])) <= 0.08:
                    sfx_onset_review.append({"at_seconds": at, "cue": cue.get("cue"),
                                             "word": word["word"], "post_rms_db": cue.get("post_rms_db"),
                                             "reason": "near_word_onset_requires_human_listening"})
    except (OSError, ValueError, KeyError) as exc:
        all_errors.append(f"missing_or_invalid_ducking_evidence:{exc}")
    transition_review = []
    if vid.is_file() and probe.get("format", {}).get("duration"):
        from tools.transition_review import extract_transition_review
        try:
            dur_vid = float(probe["format"]["duration"])
            eff_lock: Path | None = None
            prev_lock = folder / "reports" / "preview_timeline_lock.json"
            if prev_lock.is_file():
                try:
                    pl_data = json.loads(prev_lock.read_text(encoding="utf-8"))
                    pl_dur = float(pl_data.get("locked_total_frames", 0)) / max(1.0, float(pl_data.get("fps", 60)))
                    if abs(pl_dur - dur_vid) <= 1.2:
                        eff_lock = prev_lock
                except (OSError, ValueError, TypeError):
                    eff_lock = None
            transition_review = extract_transition_review(folder, vid, dur_vid, lock_path=eff_lock)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            all_errors.append(f"transition_review_failed:{exc}")
    code_sha256 = compute_code_sha256(ROOT)
    human_listening_review = {
        "status": "PENDING_HUMAN_LISTENING_REVIEW",
        "requires_human_check": bool(
            voice_review
            or sfx_onset_review
            or any("WARNING" in str(fr.get("review") or "") for fr in transition_review)
        ),
        "voice_terms_count": len(voice_review),
        "sfx_onsets_count": len(sfx_onset_review),
        "transition_frames_count": len(transition_review),
        "items": [
            *[{"category": "voice_term", **it} for it in voice_review],
            *[{"category": "sfx_onset", **it} for it in sfx_onset_review],
        ],
    }
    report: dict[str, Any] = {
        "voice_terms_for_human_review": voice_review,
        "sfx_onsets_for_human_review": sfx_onset_review,
        "voice_contract_errors": voice_errors,
        "transition_frames_for_human_review": transition_review,
        "human_listening_review": human_listening_review,
        "render_report_audit": render_rep_audit,
        "video_sha256": video_sha256,
        "code_sha256": code_sha256,
        "delivery_policy_version": DELIVERY_POLICY_VERSION,
        "delivery_fps": DELIVERY_FPS,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": "VEBAY_V23_5_PRODUCTION_LOCK",
        "episode_id": ep_id,
        "mode": mode,
        "status": "PASS" if not all_errors else "BLOCK",
        "passed": len(all_errors) == 0,
        "blocked_reasons": all_errors,
        "gates": {
            **pre["gates"],
            "audio_ebur128_and_clean_tail": gate4,
            "thumbnail_v2_layout": gate5,
        },
        "camera_audit_summary": {
            "overall_status": (pre["camera_report"] or {}).get("overall_status"),
            "shot_count": (pre["camera_report"] or {}).get("shot_count"),
            "camera_modes_used": (pre["camera_report"] or {}).get("camera_modes_used"),
            "transitions_used": (pre["camera_report"] or {}).get("transitions_used"),
        },
        "ffprobe_format": probe.get("format"),
        "ffprobe_streams": probe.get("streams"),
    }
    rep_dir = folder / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    out_json = rep_dir / "audit_release_report.json"
    tmp = out_json.with_name(f".{out_json.stem}.{uuid.uuid4().hex[:8]}.tmp.json")
    try:
        tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, out_json)
    finally:
        tmp.unlink(missing_ok=True)
    report["report_path"] = str(out_json)
    return report


def validate_release_report(report: dict[str, Any], video_path: Path) -> dict[str, Any]:
    """A prior PASS is valid only for the exact current encoded file, code SHA-256, and policy."""
    if not video_path.is_file():
        return {"status": "STALE / RECHECK_REQUIRED", "reason": "video_missing"}
    digest = hashlib.sha256()
    with video_path.open("rb") as media_stream:
        for chunk in iter(lambda: media_stream.read(1024 * 1024), b""):
            digest.update(chunk)
    video_digest = digest.hexdigest()
    code_digest = compute_code_sha256(ROOT)
    reasons: list[str] = []
    if report.get("video_sha256") != video_digest:
        reasons.append("video_sha256_mismatch")
    if report.get("code_sha256") != code_digest:
        reasons.append("code_sha256_mismatch")
    if report.get("delivery_policy_version") != DELIVERY_POLICY_VERSION:
        reasons.append("policy_version_mismatch")
    if report.get("delivery_fps") != DELIVERY_FPS:
        reasons.append("delivery_fps_mismatch")
    if not report.get("checked_at_utc"):
        reasons.append("missing_checked_at_utc")
    valid = not reasons
    return {
        "status": report.get("status") if valid else "STALE / RECHECK_REQUIRED",
        "reason": "current" if valid else ",".join(reasons),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="VEBAY V23.5 Pre/Post-Render QA Release Gate")
    ap.add_argument("episode_dir", type=Path, help="Path to episodes/<ID>")
    ap.add_argument("--video", type=Path, default=None, help="Rendered MP4 path (omit for pre-render check only)")
    ap.add_argument("--mode", choices=("preview", "production"), default="preview")
    args = ap.parse_args()
    if args.video is None:
        res = run_pre_render_qa_gate(args.episode_dir)
    else:
        res = run_post_render_qa_gate(args.episode_dir, args.video, mode=args.mode)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
