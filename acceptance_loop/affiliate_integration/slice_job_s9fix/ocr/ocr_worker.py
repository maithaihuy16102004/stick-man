
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))
from ai_clip_studio.affiliate.video.ocr import (
    get_ocr_engine, run_ocr_on_frames, track_detections, review_queue)
video, out_path, width, height = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
interval, duration = float(sys.argv[5]), float(sys.argv[6])
times = [round(i * interval, 4) for i in range(int(duration / interval))]
engine, status = get_ocr_engine()
if engine is None:
    print(json.dumps({"error": "no OCR engine", "status": status}, ensure_ascii=False))
    raise SystemExit(1)
work = out_path.parent / "ocr_work"
detections = run_ocr_on_frames(video, times, engine, work_dir=work)
result = track_detections(detections, (width, height),
                          sample_interval_sec=interval)
payload = {
    "engine_status": status,
    "sample_times": times,
    "detection_counts": {str(t): len(detections.get(t, [])) for t in times},
    "regions": [r.to_dict() for r in result.regions],
    "tracks": [r.to_ocr_track_dict() for r in result.regions],
    "dropped_flicker": result.dropped_flicker,
    "review_queue": review_queue(result.regions),
}
out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"tracks": len(result.regions),
                  "dropped_flicker": len(result.dropped_flicker)}))
