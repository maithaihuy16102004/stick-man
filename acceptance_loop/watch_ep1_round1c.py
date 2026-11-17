import json, time, urllib.request, sys
JOB = "req_ede439b89b4d"
LOG = "/home/hatch/workspace/acceptance_loop/ricksclips_loop/round1/ep1_rerun3_watch.log"
TERMINAL = {"qa_failed", "creative_review_required", "draft_passed_qa",
            "technical_pass_creative_fail", "failed", "error", "completed", "done"}
def status():
    with urllib.request.urlopen(f"http://127.0.0.1:8788/api/production/jobs/{JOB}", timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))
with open(LOG, "a", encoding="utf-8") as f:
    for i in range(180):
        try:
            j = status()
        except Exception as e:
            f.write(f"{time.strftime('%H:%M:%S')} POLL_ERROR {e}\n"); f.flush()
            time.sleep(30); continue
        st = str(j.get("status", "")).lower()
        stage = j.get("stage") or j.get("current_stage") or ""
        f.write(f"{time.strftime('%H:%M:%S')} {st} stage={stage}\n"); f.flush()
        if st in TERMINAL or "fail" in st or "pass" in st:
            f.write("FINAL " + json.dumps(j, ensure_ascii=False)[:2000] + "\n"); f.flush()
            print("TERMINAL", st); sys.exit(0)
        time.sleep(30)
    print("WATCH_TIMEOUT")
