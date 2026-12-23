"""Render existing episodes with one shared revision; never rewrite their scripts.

Outputs remain review renders when evidence gates fail. No publishing, report
reuse, resolution downgrade, benchmark substitution or background retries.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.delivery_policy import DELIVERY_POLICY_VERSION, compute_code_sha256
from engine.editorial_evidence import sha256_file


def code_fingerprint() -> str:
    return compute_code_sha256(ROOT)


def export_native_review_frames(
    folder: Path,
    video: Path,
    shot_ids: list[str] | None = None,
) -> list[dict]:
    import cv2
    from PIL import Image
    prev_lock = folder / "reports" / "preview_timeline_lock.json"
    audio_lock = folder / "audio" / "timeline_lock.json"
    if shot_ids and prev_lock.is_file():
        timeline = json.loads(prev_lock.read_text(encoding="utf-8"))
    elif audio_lock.is_file():
        timeline = json.loads(audio_lock.read_text(encoding="utf-8"))
    else:
        timeline = json.loads((folder / "episode_timeline.json").read_text(encoding="utf-8"))
    output = folder / "renders" / "context_review_100pct"
    output.mkdir(parents=True, exist_ok=True)
    for stale in output.glob("*.png"):
        stale.unlink()
    cap = cv2.VideoCapture(str(video))
    rows = []
    try:
        fps = max(1.0, float(cap.get(cv2.CAP_PROP_FPS) or 60.0))
        total_vid_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
        for shot in timeline.get("shots", []):
            sid = str(shot.get("id") or shot.get("shot_id") or "")
            if not sid or (shot_ids and sid not in shot_ids):
                continue
            raw_mid = int((int(shot["start_frame"]) + int(shot["end_frame"])) / 2)
            frame_idx = max(0, min(total_vid_frames - 1, raw_mid))
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, bgr = cap.read()
            if not ok:
                raise RuntimeError(f"Failed native review extraction: {sid} frame {frame_idx}")
            im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            if im.size not in {(540, 960), (1080, 1920)}:
                raise RuntimeError(f"Unsupported native review resolution: {im.size}")
            sx, sy = im.width/1080, im.height/1920
            boxes = {key: tuple(round(v*(sx if idx%2 == 0 else sy)) for idx,v in enumerate(box))
                     for key,box in {"title": (0,160,1080,500), "map_subject": (90,520,990,1420)}.items()}
            full_path = output / f"{sid}_frame_{frame_idx}.png"
            im.save(full_path)
            crops = {}
            for label, box in boxes.items():
                path = output / f"{sid}_{label}_100pct.png"
                im.crop(box).save(path)
                crops[label] = {"path": str(path), "bbox": box, "scale": 1.0}
            rows.append({"shot": sid, "frame": frame_idx, "time_s": frame_idx / fps,
                         "native_resolution": list(im.size),
                         "full_frame": str(full_path), "crops": crops,
                         "note": "Native regions; confirm actual model/weather presence by visual review."})
    finally:
        cap.release()
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episodes", nargs="+", type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--mode", choices=("preview", "production"), default="production")
    parser.add_argument("--shots", default="", help="Optional comma-separated shot IDs for short review slices")
    parser.add_argument("--output-name", default="", help="Optional MP4 output filename inside renders/")
    args = parser.parse_args()
    shot_ids = [s.strip() for s in str(args.shots or "").split(",") if s.strip()] or None
    is_preview = args.mode == "preview"
    resolution_tag = "540p60" if is_preview else "1080p60"
    from engine.editor_nhieuchuyen.renderer import build_editor_nhieuchuyen_episode
    from tools.qa_release_gate import run_pre_render_qa_gate, run_post_render_qa_gate
    from tools.export_v23_4_review_pack import _build_contact_sheet_4x4
    from tools.generate_thumbnail_v2 import generate_thumbnail_v2
    revision = code_fingerprint()
    failed = False
    for episode in args.episodes:
        folder = episode.resolve()
        script = folder / "script.md"
        if not script.is_file():
            script = folder / "script.json"
        before_script = sha256_file(script)
        report_dir = folder / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        out_name = str(args.output_name or "").strip() or (
            f"{folder.name}_context_{resolution_tag}.mp4" if shot_ids else f"context_scale_review_{resolution_tag}.mp4"
        )
        report = {"episode_id": folder.name, "code_sha256": revision,
                  "script_sha256": before_script, "delivery_policy_version": DELIVERY_POLICY_VERSION,
                  "rendered_shots": shot_ids or "all",
                  "mode": args.mode,
                  "started_at_utc": datetime.now(timezone.utc).isoformat(), "status": "RUNNING"}
        checkpoint = report_dir / "context_acceptance.json"
        checkpoint.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            if code_fingerprint() != revision:
                raise RuntimeError("Shared code changed during acceptance; restart all episodes on one revision")
            print(f"ACCEPTANCE_PREFLIGHT {folder.name}", flush=True)
            pre = run_pre_render_qa_gate(folder)
            report["preflight"] = pre
            if args.preflight_only:
                report["status"] = pre["status"]
                failed |= not pre["passed"]
                continue
            # Evidence failures stay visible. A local review render cannot confer
            # release approval; post-render QA repeats all gates on its exact hash.
            print(f"ACCEPTANCE_RENDER {folder.name} {resolution_tag} shots={shot_ids or 'all'} preflight={pre['status']}", flush=True)
            output = build_editor_nhieuchuyen_episode(folder, profile="B" if is_preview else "D", preview=is_preview,
                master_name=out_name, preset_name="vebay_signature",
                allow_preset_fallback=False, shot_ids=shot_ids)
            if code_fingerprint() != revision:
                raise RuntimeError("Shared code changed during render; artifact is STALE / RECHECK_REQUIRED")
            report["video"] = str(output)
            report["video_sha256"] = sha256_file(output)
            cs_out = folder / "renders" / f"{folder.name}_contact_sheet_4x4.jpg"
            report["contact_sheet"] = str(_build_contact_sheet_4x4(output, cs_out))
            _build_contact_sheet_4x4(output, folder / "renders" / "contact_sheet_4x4.jpg")
            report["native_frames"] = export_native_review_frames(folder, output, shot_ids=shot_ids)
            thumbnail = generate_thumbnail_v2(folder, folder / "renders" / f"{folder.name}_context_thumbnail_v2.jpg")
            audit = run_post_render_qa_gate(folder, output, thumbnail, mode=args.mode)
            if audit["code_sha256"] != revision:
                raise RuntimeError("Shared code changed during QA; artifact is STALE / RECHECK_REQUIRED")
            (report_dir / "audit_release_report.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            report["audit"] = audit
            report["status"] = audit["status"]
            failed |= not audit["passed"]
            print(f"ACCEPTANCE_FINISHED {folder.name} {report['status']} SHA256={report['video_sha256']}", flush=True)
        except Exception as exc:
            failed = True
            report.update(status="FAILED", error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
            print(f"ACCEPTANCE_FAILED {folder.name}: {exc}", flush=True)
        finally:
            if sha256_file(script) != before_script:
                report.update(status="FAILED", script_changed=True)
                failed = True
            report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
            checkpoint.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 2 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
