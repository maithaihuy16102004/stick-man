"""Complexity-dwell proof driver (CYCLE_13): crawl_proof_01 through the full pipeline with
upload=False (the documented test-run path -- the server draft
endpoint hardcodes upload=True, and the complexity-dwell re-render must NOT
upload to Drive; the parent verifies and delivers). Same code path
as the server job: run_product_job with the same config the
crawl_proof_driver posts. Prints status + popup windows."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.product_flow import run_product_job  # noqa: E402

SCRIPT = Path("/home/hatch/workspace/agent/examples/"
              "crawl_proof_01.studio.md").read_text(encoding="utf-8")
JOB_DIR = Path("/home/hatch/workspace/agent/jobs/complexity_dwell_proof_01")

job = run_product_job(
    SCRIPT, JOB_DIR,
    config={"language": "vi-VN", "aspect_ratio": "16:9",
            "burn_subtitles": False, "enrich_v1": False},
    upload=False, job_id="complexity_dwell_proof_01")
print("STATUS:", job.status, flush=True)
print("ERRORS:", job.errors, flush=True)
print("MP4:", job.mp4_path, job.mp4_size, flush=True)
recs = json.loads((JOB_DIR / "reference_popups.json").read_text())
for r in recs["records"]:
    print("POPUP shot", r["shot_index"], repr(r["trigger"]),
          "window", r["window"], "dwell",
          round(r["window"][1] - r["window"][0], 3), flush=True)
print("DROPPED:", [(d["reason"], (d.get("record") or {}).get("trigger"))
                   for d in recs["dropped"]], flush=True)
