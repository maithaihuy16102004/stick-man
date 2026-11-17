import json, time, urllib.request, urllib.error
JOB = "req_d3791f47e661"
TERMINAL = {"completed","failed","error","qa_failed","draft_passed_qa","technical_pass_creative_fail","creative_review_required"}
t0 = time.time()
last = ""
while time.time() - t0 < 2400:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:8788/api/production/jobs/{JOB}", timeout=30) as r:
            d = json.loads(r.read().decode())
    except Exception as e:
        print("poll error:", e, flush=True); time.sleep(30); continue
    st = str(d.get("status", "")).lower()
    stage = ""
    stages = d.get("stages") or []
    if stages: stage = stages[-1].get("stage", "")
    if (st, stage) != last:
        print(f"[{int(time.time()-t0)}s] status={st} stage={stage}", flush=True); last = (st, stage)
    if st in TERMINAL:
        json.dump(d, open("/home/hatch/workspace/acceptance_loop/qa_testing/draft_watch_result.json", "w"), indent=2)
        print("TERMINAL:", st, flush=True); break
    time.sleep(30)
else:
    print("WATCHER TIMEOUT 40min", flush=True)
