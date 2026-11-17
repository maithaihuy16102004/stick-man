"""Proof: blur-and-subtitle default handling, driven by REAL OCR output.

Chains the RapidOCR tracks from proof_ocr_cv_result.json into
LOCAL_BLUR replacements + subtitle slots + a 9:16 TikTok export + QA.
Only SUBTITLE / PROMOTIONAL_OVERLAY tracks are blurred; the
WATERMARK and PRODUCT_LABEL tracks are preserved (no specs, no
slots). Runs under system python (ffmpeg only, no cv2/OCR needed).

Run with: python3 proof_blur_subtitle.py  (from this directory)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture.mp4"
FRAME = (1280, 720)
sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))

from ai_clip_studio.affiliate.video.export import export_video  # noqa: E402
from ai_clip_studio.affiliate.video.models import (  # noqa: E402
    BBox, ReplacementMode, ReplacementSpec, TextClassification,
    TextRegion)
from ai_clip_studio.affiliate.video.ocr import approve_removal  # noqa: E402
from ai_clip_studio.affiliate.video.qa import qa_export  # noqa: E402
from ai_clip_studio.affiliate.video.text_replace import (  # noqa: E402
    replacement_subtitle_slots)

BLUR_CLASSES = {"SUBTITLE", "PROMOTIONAL_OVERLAY"}


def main() -> int:
    ocr = json.loads((HERE / "proof_ocr_cv_result.json").read_text())
    print(f"ocr engine: {ocr['engine']}, tracks: {len(ocr['tracks'])}")
    specs: list[ReplacementSpec] = []
    preserved: list[str] = []
    for track in ocr["tracks"]:
        cls = track["text_classification"]
        if cls not in BLUR_CLASSES:
            preserved.append(f"{track['text_id']} ({cls})")
            continue
        nx, ny, nw, nh = track["bounding_box"]
        region = TextRegion(
            text_id=track["text_id"], track_id=track["track_id"],
            original_text=track["original_text"],
            start_time=track["start_time"], end_time=track["end_time"],
            bbox=BBox(round(nx * FRAME[0], 1), round(ny * FRAME[1], 1),
                      round(nw * FRAME[0], 1), round(nh * FRAME[1], 1)),
            frame_size=FRAME,
            classification=TextClassification(cls),
            classification_reason="real RapidOCR track (proof run)",
            ocr_confidence=track["ocr_confidence"])
        approve_removal(region, "SYNTHETIC_FIXTURE", True, "blur-proof")
        specs.append(ReplacementSpec(
            region=region, mode=ReplacementMode.LOCAL_BLUR,
            approved=True, approval_note="blur-and-subtitle proof"))
    print(f"blur specs: {len(specs)}, preserved: {preserved}")

    slots, skipped = replacement_subtitle_slots(
        specs, "SYNTHETIC_FIXTURE", True)
    print(f"subtitle slots: {len(slots)}, skipped: {len(skipped)}")
    for slot in slots:
        print(f"  {slot.slot_id} [{slot.start_time:.0f}-{slot.end_time:.0f}s] "
              f"{slot.classification.value} box={slot.bbox.to_dict()}")

    out_path = HERE / "proof_blur_subtitle_tiktok.mp4"
    result = export_video(FIXTURE, out_path, "TIKTOK_REELS",
                          "SYNTHETIC_FIXTURE", True, replacements=specs)
    print(f"export: {result.width}x{result.height} {result.fps}fps "
          f"{result.video_codec}+{result.audio_codec} "
          f"{result.duration_sec:.2f}s {result.file_size_bytes} bytes "
          f"sha256={result.sha256[:16]}... encode={result.encode_seconds:.1f}s")

    report = qa_export(out_path, "TIKTOK_REELS", 1080, 1920,
                       expected_fps=30.0, source_path=FIXTURE,
                       reframe_strategy="blur_fill")
    for check in report.checks:
        print(f"  QA {check.name}: {check.status} — {check.evidence}")

    summary = {
        "ocr_engine": ocr["engine"],
        "blur_specs": len(specs),
        "preserved_tracks": preserved,
        "subtitle_slots": [s.to_dict() for s in slots],
        "skipped": skipped,
        "export": {
            "path": str(out_path), "width": result.width,
            "height": result.height, "fps": result.fps,
            "video_codec": result.video_codec,
            "audio_codec": result.audio_codec,
            "duration_sec": round(result.duration_sec, 3),
            "file_size_bytes": result.file_size_bytes,
            "sha256": result.sha256,
            "encode_seconds": round(result.encode_seconds, 1),
            "warnings": result.warnings,
        },
        "qa": [{"name": c.name, "status": c.status,
                "measured": c.measured, "evidence": c.evidence}
               for c in report.checks],
    }
    out_json = HERE / "proof_blur_subtitle_result.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False)
                        + "\n", encoding="utf-8")
    print(f"wrote {out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
