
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
