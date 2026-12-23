"""VEBAY V23.5 Dual-Mode (--mode preview | --mode production) Resume-Safe Batch Pipeline."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.delivery_policy import DELIVERY_FPS
from engine.editor_nhieuchuyen.renderer import build_editor_nhieuchuyen_episode
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import synthesize_episode, voice_outputs_current
from tools.clone_my_voice import _upload_to_drive
from tools.export_v23_4_review_pack import _build_contact_sheet_4x4, _probe_media
from tools.generate_thumbnail_v2 import generate_thumbnail_v2
from tools.produce_v23_4_airport_pack import _transcode_light_preview
from tools.qa_release_gate import run_post_render_qa_gate, run_pre_render_qa_gate, validate_release_report

DEFAULT_CHECKPOINT_PATH = ROOT / "reports" / "v23_5_batch_checkpoint.json"


def _load_checkpoint(cp_path: Path) -> dict[str, Any]:
    if not cp_path.is_file():
        return {"episodes": {}}
    try:
        data = json.loads(cp_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("episodes"), dict):
            return data
    except (OSError, ValueError, TypeError):
        pass
    return {"episodes": {}}


def _save_checkpoint(cp_path: Path, data: dict[str, Any]) -> None:
    cp_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cp_path.with_name(f".{cp_path.stem}.{uuid.uuid4().hex[:8]}.tmp.json")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, cp_path)
    finally:
        tmp.unlink(missing_ok=True)


def _ensure_production_60fps_192k(src_mp4: Path, dst_mp4: Path) -> Path:
    """Guarantee Full-HD 1080x1920 High Profile @ 60fps, 48kHz stereo AAC 192 kbps."""
    probe = _probe_media(src_mp4)
    streams = list(probe.get("streams") or [])
    v_st = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_st = next((s for s in streams if s.get("codec_type") == "audio"), {})
    r_fps_raw = str(v_st.get("r_frame_rate") or f"{DELIVERY_FPS}/1")
    num, _, den = r_fps_raw.partition("/")
    fps_val = float(num) / max(1.0, float(den or 1.0)) if num.isdigit() else float(DELIVERY_FPS)
    if (
        (int(v_st.get("width") or 0), int(v_st.get("height") or 0)) == (1080, 1920)
        and abs(fps_val - float(DELIVERY_FPS)) <= 0.1
        and int(a_st.get("sample_rate") or 0) == 48000
        and int(a_st.get("channels") or 0) == 2
    ):
        if src_mp4.resolve() != dst_mp4.resolve():
            dst_mp4.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src_mp4, dst_mp4)
        return dst_mp4

    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst_mp4.with_suffix(".prod.tmp.mp4")
    try:
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(src_mp4),
                "-vf", "scale=1080:1920:flags=lanczos",
                "-r", str(DELIVERY_FPS),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high", "-level:v", "4.2",
                "-crf", "16", "-preset", "medium",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart",
                str(tmp),
            ],
            check=True,
        )
        os.replace(tmp, dst_mp4)
    finally:
        tmp.unlink(missing_ok=True)
    return dst_mp4


_ensure_production_30fps_192k = _ensure_production_60fps_192k


def _is_resume_ready(cp_entry: dict[str, Any] | None, *, mode: str) -> bool:
    if not isinstance(cp_entry, dict):
        return False
    mode_rec = cp_entry.get(mode)
    if not isinstance(mode_rec, dict) or mode_rec.get("status") != "PASS":
        return False
    req_paths = [
        mode_rec.get("video_path"),
        mode_rec.get("thumbnail_jpg"),
        mode_rec.get("report_path"),
    ]
    if mode == "preview":
        req_paths.append(mode_rec.get("contact_sheet_jpg"))
    elif mode == "production":
        req_paths.append(mode_rec.get("thumbnail_png"))
    if not all(bool(p) and Path(str(p)).is_file() for p in req_paths):
        return False
    try:
        from engine.delivery_policy import compute_code_sha256

        expected_code_sha = compute_code_sha256(ROOT)
        if mode_rec.get("code_sha256") != expected_code_sha:
            return False
        report = json.loads(Path(mode_rec["report_path"]).read_text(encoding="utf-8"))
        return validate_release_report(report, Path(mode_rec["video_path"]))["status"] == "PASS"
    except (OSError, ValueError, TypeError, KeyError):
        return False


def process_episode_v23_5(
    ep_dir: Path,
    *,
    mode: str = "preview",
    force_tts: bool = True,
    upload_drive_folder: str = "",
) -> dict[str, Any]:
    """Run pre-gate -> TTS -> render -> Thumbnail V2 -> post-gate (+ optional Drive upload) for 1 episode."""
    folder = Path(ep_dir).resolve()
    timeline = parse_script(folder)
    ep_id = str(timeline.get("episode_id") or folder.name).strip()

    pre = run_pre_render_qa_gate(folder)
    if not pre.get("passed"):
        return {
            "episode_id": ep_id,
            "mode": mode,
            "status": "BLOCK",
            "passed": False,
            "phase": "pre_render",
            "blocked_reasons": pre.get("blocked_reasons") or ["pre_render_gate_failed"],
            "report": pre,
        }

    if force_tts or not voice_outputs_current(folder, timeline):
        synthesize_episode(folder, force=force_tts, allow_preset_fallback=False)

    renders_dir = folder / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    if mode == "preview":
        video_path = renders_dir / f"{ep_id}_preview_540x960.mp4"
        rendered = build_editor_nhieuchuyen_episode(
            folder,
            profile="B",
            preview=False,
            master_name=video_path.name,
            preset_name="vebay_signature",
            allow_preset_fallback=False,
            max_size_mb=7.4,
        )
        if rendered.stat().st_size >= 8 * 1024 * 1024:
            _transcode_light_preview(rendered, video_path, max_mb=7.3)
        contact_jpg = _build_contact_sheet_4x4(
            video_path,
            renders_dir / f"{ep_id}_contact_sheet_4x4.jpg",
            max_kb=960,
        )
        thumb_meta = generate_thumbnail_v2(
            folder,
            renders_dir / f"{ep_id}_thumbnail_v2.jpg",
            also_png=False,
            max_kb=960,
        )
    else:
        raw_master = build_editor_nhieuchuyen_episode(
            folder,
            profile="D",
            preview=False,
            master_name=f"{ep_id}_production_1080x1920_raw.mp4",
            preset_name="vebay_signature",
            allow_preset_fallback=False,
        )
        video_path = _ensure_production_60fps_192k(
            raw_master,
            renders_dir / f"{ep_id}_production_1080x1920_60fps.mp4",
        )
        if raw_master.exists() and raw_master.resolve() != video_path.resolve():
            raw_master.unlink(missing_ok=True)
        contact_jpg = _build_contact_sheet_4x4(
            video_path,
            renders_dir / f"{ep_id}_contact_sheet_4x4.jpg",
            max_kb=960,
        )
        thumb_meta = generate_thumbnail_v2(
            folder,
            renders_dir / f"{ep_id}_thumbnail_v2.jpg",
            also_png=True,
            max_kb=960,
        )

    report = run_post_render_qa_gate(folder, video_path, thumb_meta, mode=mode)
    result: dict[str, Any] = {
        "episode_id": ep_id,
        "mode": mode,
        "status": report["status"],
        "passed": bool(report["passed"]),
        "video_path": str(video_path),
        "video_sha256": str(report.get("video_sha256") or ""),
        "code_sha256": str(report.get("code_sha256") or ""),
        "video_bytes": int(video_path.stat().st_size),
        "contact_sheet_jpg": str(contact_jpg),
        "thumbnail_jpg": str(thumb_meta.get("jpg_path") or ""),
        "thumbnail_png": str(thumb_meta.get("png_path") or ""),
        "report_path": str(report.get("report_path") or ""),
        "blocked_reasons": list(report.get("blocked_reasons") or []),
        "ebur128": (report.get("gates") or {}).get("audio_ebur128_and_clean_tail", {}).get("ebur128"),
    }

    if upload_drive_folder and report.get("passed"):
        up_targets = [
            video_path,
            contact_jpg,
            Path(str(thumb_meta["jpg_path"])),
            Path(str(report["report_path"])),
        ]
        if mode == "production" and thumb_meta.get("png_path"):
            up_targets.append(Path(str(thumb_meta["png_path"])))
        uploads: list[dict[str, Any]] = []
        for f_p in up_targets:
            if f_p.is_file():
                uploads.append(_upload_to_drive(f_p, upload_drive_folder.strip()))
        result["drive_uploads"] = uploads
    return result


def run_batch(
    episode_ids: list[str] | None = None,
    *,
    mode: str = "preview",
    force_tts: bool = True,
    resume: bool = True,
    upload_drive_folder: str = "",
    checkpoint_path: Path = DEFAULT_CHECKPOINT_PATH,
) -> dict[str, Any]:
    """Process one or more episodes in preview or production mode with checkpoint resume."""
    if episode_ids:
        ep_dirs = [ROOT / "episodes" / eid for eid in episode_ids]
    else:
        ep_dirs = sorted(p.parent for p in (ROOT / "episodes").glob("*/script.md"))

    cp = _load_checkpoint(checkpoint_path) if resume else {"episodes": {}}
    results: list[dict[str, Any]] = []
    any_failed = False

    for ep_dir in ep_dirs:
        if not (ep_dir / "script.md").is_file():
            results.append({
                "episode_id": ep_dir.name,
                "mode": mode,
                "status": "BLOCK",
                "passed": False,
                "blocked_reasons": [f"missing_script_md:{ep_dir}"],
            })
            any_failed = True
            continue
        eid_key = ep_dir.name
        if resume and _is_resume_ready(cp["episodes"].get(eid_key), mode=mode):
            skipped = dict(cp["episodes"][eid_key][mode])
            skipped["resumed_skip"] = True
            results.append(skipped)
            continue

        res = process_episode_v23_5(
            ep_dir,
            mode=mode,
            force_tts=force_tts,
            upload_drive_folder=upload_drive_folder,
        )
        results.append(res)
        ep_slot = cp["episodes"].setdefault(eid_key, {})
        ep_slot[mode] = res
        _save_checkpoint(checkpoint_path, cp)
        if not res.get("passed"):
            any_failed = True

    return {
        "mode": mode,
        "total": len(results),
        "passed_count": sum(1 for r in results if r.get("passed")),
        "blocked_count": sum(1 for r in results if not r.get("passed")),
        "all_passed": not any_failed,
        "results": results,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="VEBAY V23.5 Dual-Mode Batch Renderer & QA Pipeline")
    ap.add_argument("--mode", choices=("preview", "production"), default="preview")
    ap.add_argument("--episodes", nargs="*", default=None, help="Episode IDs under episodes/ (default: all)")
    ap.add_argument("--no-force-tts", action="store_true", help="Reuse up-to-date owner voice WAVs")
    ap.add_argument("--no-resume", action="store_true", help="Do not skip previously PASSed episodes")
    ap.add_argument("--upload-drive-folder", default="", help="Optional Google Drive folder ID for PASSed packs")
    args = ap.parse_args()

    out = run_batch(
        args.episodes,
        mode=args.mode,
        force_tts=not args.no_force_tts,
        resume=not args.no_resume,
        upload_drive_folder=args.upload_drive_folder,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("all_passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
