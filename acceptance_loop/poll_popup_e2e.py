"""Poll the pop-up E2E job until terminal; print the stage summary.

Terminal statuses include the QA verdicts: a draft whose technical
gate passed lands on CREATIVE_REVIEW_REQUIRED (no self-awarded
creative PASS), which IS the finished state -- the first version of
this poller waited 30 min for "completed" and timed out on it.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8788"
TERMINAL = ("completed", "failed", "error", "CREATIVE_REVIEW_REQUIRED",
            "DRAFT_PASSED_QA", "TECHNICAL_FAILED", "QA_FAILED")
job_id = open("/home/hatch/workspace/acceptance_loop/"
              "popup_e2e_job_id.txt").read().strip()
url = f"{BASE}/api/production/jobs/{job_id}"
seen = set()
status = None
conn_errors = 0
for _ in range(90):  # 30 min cap
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            job = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        conn_errors += 1
        print(f"server unreachable ({conn_errors}): {exc}", flush=True)
        if conn_errors >= 5:
            print("SERVER_DOWN: giving up", flush=True)
            sys.exit(3)
        time.sleep(20)
        continue
    conn_errors = 0
    status = job.get("status")
    for st in job.get("stages", []):
        key = (st.get("name"), st.get("status"))
        if key not in seen:
            seen.add(key)
            print(f"stage {st.get('name')}: {st.get('status')} "
                  f"{(st.get('detail') or '')[:160]}", flush=True)
    if status in TERMINAL:
        print("FINAL:", status, flush=True)
        print("video:", job.get("video_path") or job.get("draft_path"),
              flush=True)
        print("error:", (job.get("error") or "")[:500], flush=True)
        sys.exit(0 if status in ("completed", "CREATIVE_REVIEW_REQUIRED",
                                 "DRAFT_PASSED_QA") else 1)
    time.sleep(20)
print("TIMEOUT: job still", status, flush=True)
sys.exit(2)
