"""Build persistent Phase 1 3D audit evidence pack under reports/qa_runs/<run_id>/audit_3d/."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

AUDITED_EPISODES = (
    {
        "id": "EP_V19_PREVIEW_A_POINT_NEMO",
        "mp4": "episodes/EP_V19_PREVIEW_A_POINT_NEMO/renders/animatic_540p30.mp4",
        "sheet": "v22_nemo_sheet.png",
        "hero_frames": [
            {"frame": 96, "filename": "nemo_f96_boat_3_20s.png", "note": "POINT_NEMO_MARK 2D SVG boat (~2.5% frame height)"},
            {"frame": 240, "filename": "nemo_f240_iss_8_00s.png", "note": "ISS_ORBIT_PASS 2D billboard SVG (~75px)"},
        ],
    },
    {
        "id": "EP_V19_PREVIEW_B_MALACCA",
        "mp4": "episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4",
        "sheet": "v22_malacca_sheet.png",
        "hero_frames": [
            {"frame": 281, "filename": "malacca_f281_cutaway_9_37s.png", "note": "strait_width_caliper flat 2D block ship (TAU 400 M)"},
            {"frame": 328, "filename": "malacca_f328_svgship_10_93s.png", "note": "2D ship SVG (<6% height) + Phillip Channel pill"},
            {"frame": 422, "filename": "malacca_f422_photo_14_06s.png", "note": "Oval feathered 2D photo sticker (YANG MING LINE + CC pill)"},
        ],
    },
    {
        "id": "EP_V22_GENERALIZATION_SUEZ",
        "mp4": "episodes/EP_V22_GENERALIZATION_SUEZ/renders/animatic_540p30.mp4",
        "sheet": "v22_suez_sheet.png",
        "hero_frames": [
            {"frame": 444, "filename": "suez_f444_photo_14_80s.png", "note": "Oval feathered 2D photo sticker (ZIM + CC BY pill)"},
        ],
    },
    {
        "id": "EP_VIRAL_002_V2_RIFT_261205_183632",
        "mp4": "episodes/EP_VIRAL_002_V2_RIFT_261205_183632/renders/prototype_2shots_vebay_master.mp4",
        "sheet": "viral_002_rift_sheet.png",
        "hero_frames": [],
    },
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _ffprobe(mp4: Path) -> dict[str, Any]:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(proc.stdout)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    return {
        "width": int(v.get("width") or 0),
        "height": int(v.get("height") or 0),
        "avg_frame_rate": v.get("avg_frame_rate"),
        "nb_frames": int(v.get("nb_frames") or 0),
        "duration_s": round(float(data.get("format", {}).get("duration") or 0.0), 4),
    }


def _extract_frame(mp4: Path, frame_idx: int, dest: Path) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(mp4))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    idx = max(0, min(total - 1, frame_idx))
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, bgr = cap.read()
    cap.release()
    if not ok or bgr is None:
        raise RuntimeError(f"failed to decode frame {idx} from {mp4}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(rgb)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return {
        "frame": idx,
        "timecode_s": round(idx / max(1.0, fps), 3),
        "fps": fps,
        "size": [img.width, img.height],
    }


def _build_contact_sheet(mp4: Path, dest: Path, cols: int = 4, rows: int = 3) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(mp4))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    n_tiles = cols * rows
    indices = [min(total - 1, round(i * (total - 1) / max(1, n_tiles - 1))) for i in range(n_tiles)]
    tw, th = 270, 480
    sheet = Image.new("RGB", (cols * tw, rows * th), (12, 16, 24))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    sampled: list[dict[str, Any]] = []
    for pos, idx in enumerate(indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, bgr = cap.read()
        if not ok or bgr is None:
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        tile = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
        x0, y0 = (pos % cols) * tw, (pos // cols) * th
        sheet.paste(tile, (x0, y0))
        t_s = idx / max(1.0, fps)
        draw.rectangle((x0 + 4, y0 + 4, x0 + 136, y0 + 22), fill=(8, 12, 20))
        draw.text((x0 + 8, y0 + 7), f"f{idx:04d} ({t_s:.2f}s)", fill=(255, 224, 102), font=font)
        sampled.append({"frame": idx, "t_s": round(t_s, 3)})
    cap.release()
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    return {"tiles": len(sampled), "sampled": sampled}


def _read_camera_telemetry(ep_dir: Path) -> dict[str, Any]:
    browser_path = ep_dir / "reports" / "cinematic_earth_browser.json"
    if not browser_path.is_file():
        return {"available": False}
    data = json.loads(browser_path.read_text(encoding="utf-8"))
    traces = data.get("camera_trace") or []
    pitches_deg = [round(math.degrees(float(t["pitch"])), 2) for t in traces if "pitch" in t]
    ranges_km = [round(float(t["range"]) / 1000.0, 2) for t in traces if "range" in t]
    return {
        "available": True,
        "status": data.get("status"),
        "info": data.get("info"),
        "trace_frames": len(traces),
        "pitch_deg_min": min(pitches_deg) if pitches_deg else None,
        "pitch_deg_max": max(pitches_deg) if pitches_deg else None,
        "range_km_min": min(ranges_km) if ranges_km else None,
        "range_km_max": max(ranges_km) if ranges_km else None,
        "entities_3d_count": int((data.get("info") or {}).get("entities_3d", 0)),
    }


RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,79}$")


def _safe_audit_out_dir(run_id: str) -> Path:
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id.strip()):
        raise ValueError(f"Invalid QA run_id (must match {RUN_ID_RE.pattern}): {run_id!r}")
    clean_id = run_id.strip()
    qa_root = (ROOT / "reports" / "qa_runs").resolve()
    out_dir = (qa_root / clean_id / "audit_3d").resolve()
    if not out_dir.is_relative_to(qa_root) or out_dir == qa_root:
        raise ValueError(f"audit_3d path escapes qa_runs root: {out_dir}")
    cur = out_dir
    while True:
        if cur.exists() and (cur.is_symlink() or bool(getattr(cur.lstat(), "st_reparse_tag", 0))):
            raise ValueError(f"Refusing symlink/reparse ancestor in audit_3d path: {cur}")
        if cur == qa_root or cur == cur.parent:
            break
        cur = cur.parent
    return out_dir


def build_audit_3d_pack(run_id: str) -> Path:
    out_dir = _safe_audit_out_dir(run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    telemetry: dict[str, Any] = {}
    artifacts: dict[str, Any] = {}
    source_videos: dict[str, Any] = {}

    for item in AUDITED_EPISODES:
        ep_id = item["id"]
        ep_dir = ROOT / "episodes" / ep_id
        mp4 = ROOT / item["mp4"]
        if not mp4.is_file():
            raise FileNotFoundError(f"missing audited MP4: {mp4}")
        probe = _ffprobe(mp4)
        source_videos[ep_id] = {
            "path": item["mp4"],
            "sha256": _sha256(mp4),
            "bytes": mp4.stat().st_size,
            **probe,
        }
        sheet_path = out_dir / item["sheet"]
        sheet_info = _build_contact_sheet(mp4, sheet_path)
        artifacts[item["sheet"]] = {
            "kind": "contact_sheet",
            "episode": ep_id,
            "sha256": _sha256(sheet_path),
            "bytes": sheet_path.stat().st_size,
            **sheet_info,
        }
        for hf in item["hero_frames"]:
            f_path = out_dir / hf["filename"]
            meta = _extract_frame(mp4, int(hf["frame"]), f_path)
            artifacts[hf["filename"]] = {
                "kind": "timecoded_frame",
                "episode": ep_id,
                "note": hf["note"],
                "sha256": _sha256(f_path),
                "bytes": f_path.stat().st_size,
                **meta,
            }
        telemetry[ep_id] = {
            "ffprobe": probe,
            "camera": _read_camera_telemetry(ep_dir),
        }

    tel_path = out_dir / "camera_telemetry.json"
    tel_path.write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")
    artifacts["camera_telemetry.json"] = {
        "kind": "telemetry",
        "sha256": _sha256(tel_path),
        "bytes": tel_path.stat().st_size,
    }
    manifest = {
        "schema": "vebay.audit-3d-evidence.v1",
        "run_id": run_id,
        "disposable": False,
        "note": "Persistent Phase 1 audit evidence preserved across QA runs (never listed in disposables.json).",
        "source_videos": source_videos,
        "artifacts": artifacts,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    out_dir = build_audit_3d_pack(args.run_id)
    print(json.dumps({"audit_3d_dir": str(out_dir)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
