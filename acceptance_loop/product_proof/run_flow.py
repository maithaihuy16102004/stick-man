"""Drive one script through the product API's standard flow.

Usage: python3 run_flow.py <script.txt> <out.json>
Steps (exactly the flow the UI calls):
  analyze -> storyboard (poll) -> preflight -> draft -> poll job.
Prints a one-line summary; writes the full job record to out.json.
"""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8788"


def post(path, body, timeout=300):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def get(path, timeout=60):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def main():
    script_path, out_path = sys.argv[1], sys.argv[2]
    script = open(script_path, encoding="utf-8").read()
    t0 = time.time()
    print(f"[{time.time()-t0:6.1f}s] analyze...", flush=True)
    status, analysis = post("/api/production/analyze", {"script": script})
    assert status == 200, analysis
    analysis_id = analysis["analysis_id"]
    print(f"[{time.time()-t0:6.1f}s] planner={analysis['planner']}: "
          f"{analysis['planner_detail']}", flush=True)
    print(f"[{time.time()-t0:6.1f}s] storyboard polling...", flush=True)
    stills = []
    for _ in range(40):
        _, sb = get(f"/api/production/analyze/{analysis_id}/storyboard")
        stills = sb.get("stills") or []
        if stills:
            break
        if "failed" in str(sb.get("status", "")):
            print("storyboard FAILED:", sb, flush=True)
            break
        time.sleep(5)
    print(f"[{time.time()-t0:6.1f}s] storyboard stills: {len(stills)}",
          flush=True)
    print(f"[{time.time()-t0:6.1f}s] preflight...", flush=True)
    status, pre = post("/api/production/preflight",
                       {"script": script, "analysis_id": analysis_id})
    assert status == 200, pre
    print(f"[{time.time()-t0:6.1f}s] preflight passed={pre['passed']}",
          flush=True)
    for c in pre["checks"]:
        print("   ", c["name"], c["passed"], "-", c.get("detail", ""),
              flush=True)
    if not pre["passed"]:
        print("PREFLIGHT FAILED — not creating a draft", flush=True)
        json.dump({"analysis": analysis, "preflight": pre},
                  open(out_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        return
    print(f"[{time.time()-t0:6.1f}s] create draft...", flush=True)
    status, draft = post("/api/production/draft",
                         {"script": script, "analysis_id": analysis_id})
    assert status == 202, draft
    job_id = draft["job_id"]
    print(f"[{time.time()-t0:6.1f}s] job {job_id}", flush=True)
    job = None
    for _ in range(240):  # up to ~80 min
        _, job = get(f"/api/production/jobs/{job_id}")
        stages = [(s["stage"], s["status"]) for s in job.get("stages", [])]
        done = [s for s in stages if s[1] in ("done", "failed", "skipped")]
        print(f"[{time.time()-t0:6.1f}s] {job.get('status')} "
              f"stages {len(done)}/{len(stages)} "
              f"last={stages[-1] if stages else None}", flush=True)
        if job.get("status") not in ("queued", "running"):
            break
        time.sleep(20)
    json.dump({"analysis": analysis, "preflight": pre, "job": job},
              open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"FINAL status={job.get('status')} "
          f"mp4={job.get('mp4')} drive={job.get('drive')}", flush=True)
    print(f"QA: {json.dumps(job.get('qa', {}).get('verdict', {}), ensure_ascii=False)}",
          flush=True)
    print(f"errors: {job.get('errors')}", flush=True)


if __name__ == "__main__":
    main()
