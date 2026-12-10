"""Export lightweight V23.4 review pack (<8 MB MP4 preview + <1 MB 4x4 timestamped JPG + audit_camera_report.json)."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.editor_nhieuchuyen.geo_accuracy_audit import audit_shot_geo_accuracy
from engine.editor_nhieuchuyen.renderer import _default_nc_plan, build_editor_nhieuchuyen_episode
from engine.editor_nhieuchuyen.tokens import get_font
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import synthesize_episode


def _measure_ebur128(media_path: Path) -> dict[str, Any]:
    null_sink = "NUL" if os.name == "nt" else "/dev/null"
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats",
            "-i", str(media_path),
            "-filter:a", "ebur128=peak=true",
            "-f", "null", null_sink,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    txt = proc.stderr or ""
    # Summary block sits at end of stderr
    summary_pos = txt.rfind("Summary:")
    tail = txt[summary_pos:] if summary_pos >= 0 else txt[-1200:]

    def _grab(pat: str) -> float | None:
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None

    return {
        "integrated_lufs": _grab(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS"),
        "lra_lu": _grab(r"LRA:\s*(-?\d+(?:\.\d+)?)\s*LU"),
        "true_peak_dbtp": _grab(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS"),
    }


def _probe_media(media_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels",
            "-of", "json", str(media_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def _build_contact_sheet_4x4(mp4_path: Path, jpg_path: Path, *, max_kb: int = 980) -> Path:
    cap = cv2.VideoCapture(str(mp4_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video for contact sheet: {mp4_path}")
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n_frames <= 0 or fps <= 0:
            raise RuntimeError(f"Empty video stream in {mp4_path}")
        first_idx = min(n_frames - 1, max(1, round(0.15 * fps)))
        last_idx = max(first_idx + 1, n_frames - max(2, round(0.18 * fps)))
        indices = [round(first_idx + (last_idx - first_idx) * (k / 15.0)) for k in range(16)]

        cell_w, cell_h = 330, 586
        pad = 10
        header_h = 44
        sheet_w = 4 * cell_w + 5 * pad
        sheet_h = header_h + 4 * cell_h + 5 * pad
        sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 14, 22))
        drw = ImageDraw.Draw(sheet)
        fnt_hdr = get_font(20, "extrabold")
        fnt_ts = get_font(16, "extrabold")
        drw.text((16, 12), f"VEBAY V23.4 PREVIEW CONTACT SHEET (4x4) · {mp4_path.name}", font=fnt_hdr, fill=(248, 250, 252))

        for k, fidx in enumerate(indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(fidx))
            ok, bgr = cap.read()
            if not ok or bgr is None:
                continue
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            tile = Image.fromarray(rgb).resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            col_i = k % 4
            row_i = k // 4
            x0 = pad + col_i * (cell_w + pad)
            y0 = header_h + pad + row_i * (cell_h + pad)
            sheet.paste(tile, (x0, y0))
            ts_s = fidx / fps
            mm, ss = int(ts_s // 60), ts_s % 60.0
            tag = f"#{k + 1:02d} {mm:02d}:{ss:04.1f}"
            drw.rounded_rectangle((x0 + 6, y0 + 6, x0 + 132, y0 + 30), radius=6, fill=(8, 12, 20))
            drw.text((x0 + 12, y0 + 9), tag, font=fnt_ts, fill=(255, 212, 0))
    finally:
        cap.release()

    jpg_path.parent.mkdir(parents=True, exist_ok=True)
    for q in (88, 82, 76, 70, 62):
        sheet.save(jpg_path, format="JPEG", quality=q, optimize=True)
        if jpg_path.stat().st_size <= max_kb * 1024:
            break
    return jpg_path


def export_review_pack(
    ep_id: str,
    *,
    also_audit_ep: str = "EP_VIRAL_GEO_04_BIEN_GIOI_BAARLE_50S_V23",
    force_tts: bool = True,
    max_size_mb: float = 7.6,
) -> dict[str, Any]:
    ep_dir = ROOT / "episodes" / ep_id
    if not (ep_dir / "script.md").is_file():
        raise FileNotFoundError(f"Episode script missing: {ep_dir / 'script.md'}")

    extra_audit_status: dict[str, Any] = {}
    if also_audit_ep and (ROOT / "episodes" / also_audit_ep / "script.md").is_file():
        ep2_dir = ROOT / "episodes" / also_audit_ep
        tl2 = parse_script(ep2_dir)
        plan2 = _default_nc_plan(tl2, ep2_dir, preset_name="vebay_signature")
        rep2 = audit_shot_geo_accuracy(plan2["geo_audit_shots"], episode_id=also_audit_ep, ep_dir=ep2_dir, write_report=True)
        extra_audit_status[also_audit_ep] = {
            "overall_status": rep2["overall_status"],
            "shot_count": rep2["shot_count"],
            "camera_modes_used": rep2["camera_modes_used"],
            "transitions_used": rep2["transitions_used"],
        }

    if force_tts:
        synthesize_episode(ep_dir, force=True)

    mp4_name = f"{ep_id}_preview_540x960_v23_4.mp4"
    out_mp4 = build_editor_nhieuchuyen_episode(
        ep_dir,
        profile="B",
        preview=False,
        master_name=mp4_name,
        preset_name="vebay_signature",
        max_size_mb=max_size_mb,
    )
    out_jpg = ep_dir / "reports" / f"{ep_id}_contact_4x4_v23_4.jpg"
    _build_contact_sheet_4x4(out_mp4, out_jpg, max_kb=960)
    audit_json = ep_dir / "reports" / "audit_camera_report.json"

    pack_dir = ep_dir / "reports" / "v23_4_review_pack"
    pack_dir.mkdir(parents=True, exist_ok=True)
    for src in (out_mp4, out_jpg, audit_json):
        if src.is_file():
            shutil.copy2(src, pack_dir / src.name)

    ebur128 = _measure_ebur128(out_mp4)
    probe = _probe_media(out_mp4)
    audit_doc = json.loads(audit_json.read_text(encoding="utf-8"))
    summary = {
        "episode_id": ep_id,
        "preview_mp4": str(pack_dir / out_mp4.name),
        "preview_mp4_bytes": out_mp4.stat().st_size,
        "preview_mp4_mb": round(out_mp4.stat().st_size / (1024 * 1024), 3),
        "contact_sheet_jpg": str(pack_dir / out_jpg.name),
        "contact_sheet_bytes": out_jpg.stat().st_size,
        "contact_sheet_kb": round(out_jpg.stat().st_size / 1024, 1),
        "audit_camera_report_json": str(pack_dir / audit_json.name),
        "ebur128": ebur128,
        "ffprobe_format": probe.get("format"),
        "ffprobe_streams": probe.get("streams"),
        "geo_audit_summary": {
            "overall_status": audit_doc.get("overall_status"),
            "camera_modes_used": audit_doc.get("camera_modes_used"),
            "transitions_used": audit_doc.get("transitions_used"),
            "shot_count": audit_doc.get("shot_count"),
        },
        "secondary_geo_audit": extra_audit_status,
    }
    (pack_dir / "review_pack_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Export VEBAY V23.4 lightweight preview pack (<8 MB MP4 + 4x4 JPG + camera audit JSON).")
    parser.add_argument("--episode", default="EP_VIRAL_GEO_05_AUSTRALIA_95_TRONG_50S_V23")
    parser.add_argument("--also-audit", default="EP_VIRAL_GEO_04_BIEN_GIOI_BAARLE_50S_V23")
    parser.add_argument("--no-force-tts", action="store_true")
    parser.add_argument("--max-size-mb", type=float, default=7.6)
    args = parser.parse_args()
    res = export_review_pack(
        args.episode,
        also_audit_ep=args.also_audit,
        force_tts=not args.no_force_tts,
        max_size_mb=args.max_size_mb,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
