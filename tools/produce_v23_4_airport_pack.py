"""Produce Full-HD 1080x1920@60fps master, <8 MB preview MP4, <1 MB 4x4 contact sheet, and geo-audit pack for VEBAY V23.4 Airport series."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.delivery_policy import DELIVERY_FPS
from engine.editor_nhieuchuyen import build_editor_nhieuchuyen_episode
from engine.vieneu_provider import synthesize_episode
from tools.export_v23_4_review_pack import (
    _build_contact_sheet_4x4,
    _measure_ebur128,
    _probe_media,
)

DEFAULT_EPISODES: tuple[str, ...] = (
    "EP_AIRPORT_01_LONG_THANH_VS_GIA_BINH_TIEN_DO_50S_V23_4",
    "EP_AIRPORT_02_GIA_BINH_VS_NOI_BAI_50S_V23_4",
    "EP_AIRPORT_03_LONG_THANH_VS_TAN_SON_NHAT_50S_V23_4",
    "EP_AIRPORT_04_VIET_NAM_DAU_CHANGI_BANGKOK_50S_V23_4",
)


def _transcode_light_preview(master_mp4: Path, preview_mp4: Path, *, max_mb: float = 7.4) -> Path:
    probe = _probe_media(master_mp4)
    dur_s = max(1.0, float((probe.get("format") or {}).get("duration") or 40.0))
    audio_br = 128_000
    budget_bps = int((float(max_mb) * 0.86 * 8.0 * 1024.0 * 1024.0) / dur_s)
    v_kbps = max(240, (budget_bps - audio_br) // 1000)
    tmp = preview_mp4.with_suffix(".tmp.mp4")

    for attempt in range(2):
        kbps_use = v_kbps if attempt == 0 else max(220, int(v_kbps * 0.78))
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(master_mp4),
                "-vf", "scale=540:960:flags=lanczos",
                "-r", str(DELIVERY_FPS),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium",
                "-profile:v", "high", "-level:v", "4.2",
                "-b:v", f"{kbps_use}k",
                "-maxrate", f"{int(kbps_use * 1.22)}k",
                "-bufsize", f"{int(kbps_use * 1.85)}k",
                "-c:a", "copy", "-movflags", "+faststart",
                str(tmp),
            ],
            check=True,
        )
        if tmp.stat().st_size < int(7.85 * 1024 * 1024):
            break
    os.replace(tmp, preview_mp4)
    if preview_mp4.stat().st_size >= 8 * 1024 * 1024:
        raise RuntimeError(f"Preview MP4 exceeds 8 MB: {preview_mp4.stat().st_size} bytes")
    return preview_mp4


def produce_episode_pack(ep_id: str, *, force_tts: bool = True) -> dict[str, Any]:
    ep_dir = ROOT / "episodes" / ep_id
    if not (ep_dir / "script.md").is_file():
        raise FileNotFoundError(f"Missing script.md for {ep_id}")

    if force_tts:
        synthesize_episode(ep_dir, force=True, allow_preset_fallback=False)

    master_mp4 = build_editor_nhieuchuyen_episode(
        ep_dir,
        profile="D",
        preview=False,
        preset_name="vebay_signature",
        allow_preset_fallback=False,
    )

    pack_dir = ep_dir / "reports" / "v23_4_review_pack"
    pack_dir.mkdir(parents=True, exist_ok=True)
    preview_mp4 = _transcode_light_preview(master_mp4, pack_dir / f"{ep_id}_preview_540x960_v23_4.mp4", max_mb=7.2)
    contact_jpg = _build_contact_sheet_4x4(preview_mp4, pack_dir / f"{ep_id}_contact_4x4_v23_4.jpg", max_kb=950)
    audit_src = ep_dir / "reports" / "audit_camera_report.json"
    audit_dst = pack_dir / f"{ep_id}_audit_camera_report.json"
    shutil.copy2(audit_src, audit_dst)

    audit_doc = json.loads(audit_dst.read_text(encoding="utf-8"))
    if audit_doc.get("overall_status") != "PASS":
        raise RuntimeError(f"Geo audit failed for {ep_id}: {audit_doc.get('errors')}")

    ebur_master = _measure_ebur128(master_mp4)
    lufs = ebur_master.get("integrated_lufs")
    lra = ebur_master.get("lra_lu")
    tp = ebur_master.get("true_peak_dbtp")
    if lufs is None or not (-14.5 <= float(lufs) <= -13.5):
        raise RuntimeError(f"{ep_id} EBU R128 Integrated out of [-14.5, -13.5]: {ebur_master}")
    if lra is None or not (3.5 <= float(lra) <= 5.0):
        raise RuntimeError(f"{ep_id} EBU R128 LRA out of [3.5, 5.0]: {ebur_master}")
    if tp is None or float(tp) > -1.0:
        raise RuntimeError(f"{ep_id} EBU R128 True Peak > -1.0: {ebur_master}")

    probe_master = _probe_media(master_mp4)
    probe_prev = _probe_media(preview_mp4)
    summary = {
        "episode_id": ep_id,
        "master_mp4": str(master_mp4),
        "master_bytes": master_mp4.stat().st_size,
        "master_mb": round(master_mp4.stat().st_size / (1024 * 1024), 3),
        "preview_mp4": str(preview_mp4),
        "preview_bytes": preview_mp4.stat().st_size,
        "preview_mb": round(preview_mp4.stat().st_size / (1024 * 1024), 3),
        "contact_jpg": str(contact_jpg),
        "contact_bytes": contact_jpg.stat().st_size,
        "contact_kb": round(contact_jpg.stat().st_size / 1024, 1),
        "audit_json": str(audit_dst),
        "audit_bytes": audit_dst.stat().st_size,
        "ebur128": ebur_master,
        "master_format": probe_master.get("format"),
        "master_streams": probe_master.get("streams"),
        "preview_format": probe_prev.get("format"),
        "geo_audit_summary": {
            "overall_status": audit_doc.get("overall_status"),
            "shot_count": audit_doc.get("shot_count"),
            "camera_modes_used": audit_doc.get("camera_modes_used"),
            "transitions_used": audit_doc.get("transitions_used"),
        },
    }
    (pack_dir / "production_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Produce Full-HD + <8MB preview + contact sheet + geo audit for VEBAY V23.4 Airport episodes.")
    parser.add_argument("--episodes", nargs="*", default=list(DEFAULT_EPISODES))
    parser.add_argument("--no-force-tts", action="store_true")
    args = parser.parse_args()
    results = [produce_episode_pack(ep, force_tts=not args.no_force_tts) for ep in args.episodes]
    print(json.dumps({"episodes": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
