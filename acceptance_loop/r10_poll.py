"""Poll the R10 draft job until a terminal status, printing transitions."""
import json
import sys
import time
import urllib.request

JOB = open("/home/hatch/workspace/acceptance_loop/r10_job_id.txt").read().strip()
URL = f"http://127.0.0.1:8788/api/production/jobs/{JOB}"
TERMINAL = {"CREATIVE_REVIEW_REQUIRED", "COMPLETED", "FAILED",
            "TECHNICAL_FAILED", "CANCELLED"}

last = None
for _ in range(80):  # 80 x 30s = 40 min cap
    try:
        with urllib.request.urlopen(URL, timeout=30) as resp:
            job = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # server hiccup: keep polling
        print(f"poll error: {exc}", flush=True)
        time.sleep(30)
        continue
    status = job.get("status")
    detail = {k: job.get(k) for k in (
        "status", "progress", "stage", "error", "qa_status",
        "duration_sec", "shot_count") if job.get(k) is not None}
    if status != last:
        print(f"[{time.strftime('%H:%M:%S')}] {detail}", flush=True)
        last = status
    if status in TERMINAL:
        print("TERMINAL:", json.dumps(job, indent=1)[:2000], flush=True)
        sys.exit(0)
    time.sleep(30)
print("POLL TIMEOUT -- job still not terminal", flush=True)
sys.exit(3)
