"""S9 verification case 2: NEW synthetic moving-text video.

Different from the fixture promo in every motion respect:
  * direction: LEFT -> RIGHT (fixture: right -> left), plus a slow
    downward drift (diagonal path; fixture: horizontal only).
  * speed: 240 px/s horizontal (fixture: ~850 px/s), continuous for
    3.5 s with NO hold phase (fixture: slides then holds), then the
    promo pops out. (3.5 s keeps the track inside the existing
    PROMOTIONAL_OVERLAY rule, which requires duration < 4.0 s: a
    first run with a 6 s moving track classified it PRODUCT_LABEL —
    mid-frame, long-lived — and the gate correctly preserved it, so
    no blur ran. That classifier-rule interaction is pre-existing
    behaviour, out of scope for this fix; the case respects it.)
  * text/panel: "新品上市" on a teal panel (fixture: "限时优惠", red).
  * also present: a STATIC subtitle (static blur path must be
    unchanged) and a STATIC protected product label placed mid-box
    (rel_y 0.55, so the existing rules classify it PRODUCT_LABEL;
    must be preserved, never blurred).

Pipeline exercised end-to-end with the real modules: RapidOCR at
8 fps in the CV venv -> track_detections (dense samples) ->
ReplacementSpec LOCAL_BLUR -> export_video (tracked blur) -> frames
extracted for human viewing. Nothing is faked: OCR boxes, tracking,
and blur all come from the fixed code.

Outputs in this script's directory: the source video, the export,
the OCR payload, before/after frames, and evidence JSON.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = Path.home() / "workspace" / "video-16x9-v2"
sys.path.insert(0, str(REPO))

WIDTH, HEIGHT, FPS, DURATION = 1280, 720, 30, 6.0
CJK_FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MOVING_TEXT = "新品上市"
SUBTITLE_TEXT = "这件衣服质量很好"
LABEL_TEXT = "净含量：250ml"
# Diagonal motion: left -> right 240 px/s, down 20 px/s, 0-3.5 s.
X0, Y0, VX, VY = 60.0, 150.0, 240.0, 20.0
MOVING_END = 3.5
CV_VENV_PYTHON = Path.home() / "workspace/.venvs/affiliate_cv/bin/python"
INTERVAL = 0.125


def load_cjk(size: int) -> ImageFont.FreeTypeFont:
    last: Exception | None = None
    for index in range(5):
        try:
            return ImageFont.truetype(CJK_FONT, size, index=index)
        except Exception as exc:  # noqa: BLE001 - try next face
            last = exc
    raise RuntimeError(f"CJK font unavailable: {last}")


def text_box(draw: ImageDraw.ImageDraw, text: str,
             font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=2)
    return box[2] - box[0], box[3] - box[1]


def generate_video(out: Path) -> dict:
    """Render the case video; return ground-truth motion data."""
    font_big = load_cjk(56)
    font_sub = load_cjk(44)
    font_label = load_cjk(26)
    probe = Image.new("RGB", (WIDTH, HEIGHT))
    draw0 = ImageDraw.Draw(probe)
    tw, th = text_box(draw0, MOVING_TEXT, font_big)
    frames = HERE / "_nc_frames"
    frames.mkdir(exist_ok=True)
    for i in range(int(FPS * DURATION)):
        t = i / FPS
        img = Image.new("RGB", (WIDTH, HEIGHT), (226, 220, 205))
        draw = ImageDraw.Draw(img)
        # Product box, static.
        draw.rounded_rectangle([470, 300, 810, 560], radius=18,
                               fill=(52, 110, 168), outline=(30, 30, 30),
                               width=4)
        # Protected product label on the box (static, must survive).
        # Mid-box (rel_y ~0.55) so the existing rules classify it
        # PRODUCT_LABEL; at the bottom it would read as SUBTITLE.
        ltw, lth = text_box(draw, LABEL_TEXT, font_label)
        lx, ly = 470 + (340 - ltw) // 2, 390
        draw.rounded_rectangle([lx - 10, ly - 6, lx + ltw + 10,
                                ly + lth + 6], radius=6, fill=(255, 255, 255))
        draw.text((lx, ly), LABEL_TEXT, font=font_label, fill=(20, 20, 20))
        # Moving promo: teal panel + white text, diagonal path, 0-3.5 s.
        if t < MOVING_END:
            x, y = X0 + VX * t, Y0 + VY * t
            draw.rounded_rectangle([x - 14, y - 8, x + tw + 14, y + th + 14],
                                   radius=12, fill=(23, 126, 120))
            draw.text((x, y), MOVING_TEXT, font=font_big,
                      fill=(255, 255, 255), stroke_width=2,
                      stroke_fill=(10, 60, 58))
        # Static subtitle bar (bottom).
        stw, sth = text_box(draw, SUBTITLE_TEXT, font_sub)
        bar_y = HEIGHT - sth - 64
        draw.rectangle([0, bar_y, WIDTH, bar_y + sth + 28],
                       fill=(0, 0, 0, 150))
        draw.text(((WIDTH - stw) // 2, bar_y + 12), SUBTITLE_TEXT,
                  font=font_sub, fill=(255, 255, 255), stroke_width=2,
                  stroke_fill=(0, 0, 0))
        img.save(frames / f"f_{i:04d}.jpg", quality=92)
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-framerate", str(FPS),
         "-i", str(frames / "f_%04d.jpg"),
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-y", str(out)],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"case video render failed: {proc.stderr}")
    import shutil
    shutil.rmtree(frames, ignore_errors=True)
    return {"text": MOVING_TEXT, "x0": X0, "y0": Y0, "vx": VX, "vy": VY,
            "tw": tw, "th": th, "duration": DURATION,
            "label": LABEL_TEXT, "subtitle": SUBTITLE_TEXT}


OCR_WORKER = '''
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))
from ai_clip_studio.affiliate.video.ocr import (
    get_ocr_engine, run_ocr_on_frames, track_detections)
video, out_path = sys.argv[1], Path(sys.argv[2])
interval, duration = float(sys.argv[3]), float(sys.argv[4])
times = [round(i * interval, 4) for i in range(int(duration / interval))]
engine, status = get_ocr_engine()
if engine is None:
    print(json.dumps({"error": "no OCR engine", "status": status}))
    raise SystemExit(1)
detections = run_ocr_on_frames(video, times, engine,
                               work_dir=out_path.parent / "ocr_work")
result = track_detections(detections, (1280, 720),
                          sample_interval_sec=interval)
out_path.write_text(json.dumps({
    "engine_status": status, "sample_times": times,
    "regions": [r.to_dict() for r in result.regions],
    "dropped_flicker": result.dropped_flicker,
}, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"tracks": len(result.regions)}))
'''


def run_case() -> dict:
    from ai_clip_studio.affiliate.pipeline_run import regions_from_ocr_payload
    from ai_clip_studio.affiliate.video.export import (
        export_profile_for, export_video)
    from ai_clip_studio.affiliate.video.models import (
        ReplacementMode, ReplacementSpec, TextClassification)
    from ai_clip_studio.affiliate.video.ocr import approve_removal
    from ai_clip_studio.affiliate.video.probe import probe_source

    src = HERE / "moving_case_source.mp4"
    truth = generate_video(src)
    worker = HERE / "nc_ocr_worker.py"
    worker.write_text(OCR_WORKER, encoding="utf-8")
    payload_path = HERE / "nc_ocr_result.json"
    proc = subprocess.run(
        [str(CV_VENV_PYTHON), str(worker), str(src), str(payload_path),
         str(INTERVAL), str(DURATION)],
        capture_output=True, text=True, timeout=900)
    if proc.returncode != 0:
        raise RuntimeError(f"OCR worker failed: {proc.stderr[-500:]}")
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    regions = regions_from_ocr_payload(payload)

    moving = [r for r in regions if r.original_text == MOVING_TEXT]
    specs: list[ReplacementSpec] = []
    preserved: list[str] = []
    for region in regions:
        if region.classification in (TextClassification.SUBTITLE,
                                     TextClassification.PROMOTIONAL_OVERLAY):
            approve_removal(region, "SYNTHETIC_FIXTURE", True, "s9s8 fix")
            specs.append(ReplacementSpec(
                region=region, mode=ReplacementMode.LOCAL_BLUR,
                approved=True, approval_note="s9 verification case"))
        else:
            preserved.append(
                f"{region.text_id} ({region.classification.value}) "
                f"{region.original_text!r}")
    profile = export_profile_for("TIKTOK_REELS")
    out = HERE / "moving_case_export.mp4"
    result = export_video(src, out, profile, "SYNTHETIC_FIXTURE", True,
                          replacements=specs)
    info = probe_source(out)

    evidence = {
        "ground_truth": truth,
        "ocr_engine": payload["engine_status"]["engine"],
        "tracks": [{"text_id": r.text_id, "text": r.original_text,
                    "class": r.classification.value,
                    "window": [r.start_time, r.end_time],
                    "samples": len(r.track_samples),
                    "median_box": r.bbox.to_dict()}
                   for r in regions],
        "moving_tracks_found": len(moving),
        "moving_track_samples": [len(r.track_samples) for r in moving],
        "dropped_flicker": payload["dropped_flicker"],
        "blur_specs": len(specs),
        "preserved": preserved,
        "export": {"path": str(out), "size": info.file_size_bytes,
                   "resolution": f"{info.width}x{info.height}",
                   "fps": info.fps, "duration": info.duration_sec,
                   "sha256": info.sha256},
    }
    (HERE / "new_case_evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    return evidence


if __name__ == "__main__":
    print(json.dumps(run_case(), ensure_ascii=False, indent=2))
