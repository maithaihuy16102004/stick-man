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

from engine.delivery_policy import DELIVERY_FPS
from engine.editor_nhieuchuyen.geo_accuracy_audit import (
    FORBIDDEN_SOURCE_TEXT_RE,
    GeoAccuracyError,
    audit_shot_geo_accuracy,
)
from engine.editor_nhieuchuyen.renderer import _default_nc_plan
from engine.editor_nhieuchuyen.tokens import SAFE_B_RATIO, SAFE_L_RATIO, SAFE_R_RATIO, SAFE_T_RATIO
from engine.universal_script_parser import parse_script
from tools.export_v23_4_review_pack import _measure_ebur128, _probe_media
from tools.generate_thumbnail_v2 import audit_thumbnail_layout

_CORRIDOR_OR_ROUTE_HINT_RE = re.compile(
    r"(?:tuyến|hành\s*lang|cao\s*tốc|đại\s*lộ|biên\s*giới|nối\s+từ|bay\s+từ|chạy\s+từ|đường\s*tàu|xích\s*đạo|sống\s*núi\s*lửa|"
    r"sông\s+|kênh\s+|đường\s*(?:sắt|biển|nối|vành\s*đai)|10\s*làn|40\s*km|tonle\s*sap|funan)",
    re.IGNORECASE,
)


def _norm_txt(txt: Any) -> str:
    return re.sub(r"[^0-9a-zA-ZÀ-ỹ]+", " ", str(txt or "")).strip().upper()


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
        clean = (last_db <= -22.0) and (end_peak <= 0.14)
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

        for b_idx, box in enumerate(sh.get("widget_boxes_norm") or []):
            if len(box) >= 4:
                x0_n, y0_n, x1_n, y1_n = [float(v) for v in box[:4]]
                if x0_n < SAFE_L_RATIO - 0.015 or x1_n > SAFE_R_RATIO + 0.015 or y0_n < SAFE_T_RATIO - 0.015 or y1_n > SAFE_B_RATIO + 0.015:
                    g2_errors.append(f"{sid}:widget_{b_idx}_outside_safe_zone:{box}")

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
    }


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
        if lufs is None or not (-14.5 <= float(lufs) <= -13.5):
            g4_errors.append(f"integrated_lufs_out_of_target[-14.5,-13.5]:{lufs}")
        if strict_lra and (lra is None or not (3.5 <= float(lra) <= 5.0)):
            g4_errors.append(f"lra_out_of_target[3.5,5.0]:{lra}")
        if tp is None or float(tp) > -1.0 + 0.05:
            g4_errors.append(f"true_peak_exceeds_minus_1_0_dbtp:{tp}")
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
        gate5 = {
            "passed": bool(t_aud.get("passed")),
            "status": t_aud.get("status"),
            "errors": list(t_aud.get("failures") or []),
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
    report: dict[str, Any] = {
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
