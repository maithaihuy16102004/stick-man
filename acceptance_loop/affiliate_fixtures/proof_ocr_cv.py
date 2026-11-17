"""Proof run (venv): real RapidOCR + cv2 paths on the synthetic fixture.

Run with: ~/workspace/.venvs/affiliate_cv/bin/python proof_ocr_cv.py
from this directory. First RapidOCR use downloads ONNX models (~100MB)
to the user cache — that download, or its failure, is part of the
proof and is reported honestly. No result is fabricated: if the
engine fails, this script exits non-zero with the reason.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture.mp4"
sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))

from ai_clip_studio.affiliate.video.analysis import (  # noqa: E402
    detect_faces, extract_frame_sequence)
from ai_clip_studio.affiliate.video.capabilities import cv2_info  # noqa: E402
from ai_clip_studio.affiliate.video.ocr import (  # noqa: E402
    get_ocr_engine, run_ocr_on_frames, track_detections)


def main() -> int:
    info = cv2_info()
    print(f"cv2: {info}")
    print(f"fixture: {FIXTURE} exists={FIXTURE.is_file()}")
    engine, status = get_ocr_engine()
    print(f"ocr status: {json.dumps(status, indent=1, ensure_ascii=False)}")
    if engine is None:
        print("PROOF FAILED: no OCR engine available", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="aff_ocr_proof_") as tmp:
        times = [float(t) for t in range(9)]
        detections = run_ocr_on_frames(FIXTURE, times, engine,
                                       work_dir=Path(tmp) / "ocr")
        for t in times:
            print(f"  t={t:.0f}s: {len(detections.get(t, []))} detections")
        result = track_detections(detections, (1280, 720))
        print(f"tracks: {len(result.regions)}, "
              f"dropped flicker: {len(result.dropped_flicker)}")
        for region in result.regions:
            print(f"  [{region.start_time:.0f}-{region.end_time:.0f}s] "
                  f"{region.classification.value} conf="
                  f"{region.ocr_confidence:.2f} "
                  f"box={region.bbox.to_dict()} "
                  f"text={region.original_text!r} "
                  f"review={region.needs_review}")
        for drop in result.dropped_flicker:
            print(f"  dropped: {drop}")

        # cv2 face detection path (fixture has no faces: expect 0 + ok).
        import cv2
        print(f"cv2 version: {cv2.__version__}")
        frames = extract_frame_sequence(FIXTURE, 1.0, Path(tmp) / "frames")
        faces, face_status, face_detail = detect_faces(
            frames, (1280, 720), info.get("haar_cascade"))
        print(f"faces: {len(faces)} status={face_status} detail={face_detail}")

    summary = {
        "engine": status.get("engine"),
        "tracks": [r.to_ocr_track_dict() for r in result.regions],
        "dropped_flicker": result.dropped_flicker,
        "faces_found": len(faces),
        "faces_status": face_status,
    }
    out = HERE / "proof_ocr_cv_result.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
