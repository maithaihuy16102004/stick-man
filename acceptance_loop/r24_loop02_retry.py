"""R24 Loop 02 retry: the first Loop 02 job (req_fb0b37a31a39) was
interrupted mid-render by a runtime restart (server died at stage
14/25, no job.json, partial draft.mp4). Re-submit Loop 02 fresh
through the standard-flow driver and poll to a terminal status.
Loop 01 (req_81a9776af221) already completed; it is NOT re-run.
"""
import json
import subprocess
import sys
import time
import urllib.request

AL = "/home/hatch/workspace/acceptance_loop"
TERMINAL = {"CREATIVE_REVIEW_REQUIRED", "COMPLETED", "FAILED",
            "TECHNICAL_FAILED", "CANCELLED"}


def poll(job_id, tag):
    url = f"http://127.0.0.1:8788/api/production/jobs/{job_id}"
    last = None
    last_stage = None
    for _ in range(160):  # 160 x 30s = 80 min cap
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                job = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            print(f"[{tag}] poll error: {exc}", flush=True)
            time.sleep(30)
            continue
        status = job.get("status")
        stages = job.get("stages") or []
        done = [s.get("stage") for s in stages if s.get("status") == "done"]
        failed = [s for s in stages if s.get("status") == "failed" and s.get("stage") not in ("contact_audit", "staging_duplication_audit")]
        if failed:
            print(f"[{tag}] STAGE FAILED: {failed[0].get('stage')}: "
                  f"{(failed[0].get('detail') or '')[:200]}", flush=True)
            return job
        if done != last_stage:
            print(f"[{tag} {time.strftime('%H:%M:%S')}] stages done: "
                  f"{len(done)}/{len(stages)} last={done[-1] if done else None}",
                  flush=True)
            last_stage = done
        if status != last:
            detail = {k: job.get(k) for k in (
                "status", "progress", "stage", "error", "qa_status",
                "duration_sec", "shot_count") if job.get(k) is not None}
            print(f"[{tag} {time.strftime('%H:%M:%S')}] {detail}",
                  flush=True)
            last = status
        if status in TERMINAL:
            print(f"[{tag}] TERMINAL: {status}", flush=True)
            return job
        time.sleep(30)
    print(f"[{tag}] POLL TIMEOUT", flush=True)
    sys.exit(3)


print("=== LOOP02: submitting via loop02_standard_flow.py ===", flush=True)
res = subprocess.run([sys.executable, f"{AL}/loop02_standard_flow.py"],
                     capture_output=True, text=True, timeout=900)
print(res.stdout, flush=True)
if res.returncode != 0:
    print(res.stderr, flush=True)
    sys.exit(res.returncode)
job_id = open(f"{AL}/loop02_job_id.txt").read().strip()
print(f"=== LOOP02: job {job_id} ===", flush=True)
job = poll(job_id, "LOOP02")
print(f"=== LOOP02 DONE: {job.get('status')} "
      f"qa={job.get('qa_status')} ===", flush=True)
print("LOOP02 RETRY COMPLETE", flush=True)
