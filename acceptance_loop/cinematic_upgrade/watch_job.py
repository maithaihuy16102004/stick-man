"""Poll a :8788 production job until terminal; log stage progress."""
import json
import sys
import time
import urllib.request

JOB_ID = sys.argv[1]
LOG = sys.argv[2]
POLL_SEC = 60
MAX_POLLS = 75

seen = set()
with open(LOG, "a", encoding="utf-8") as log:
    for i in range(MAX_POLLS):
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:8788/api/production/jobs/{JOB_ID}",
                    timeout=30) as r:
                job = json.loads(r.read())
        except Exception as exc:  # noqa: BLE001 - transient; retry
            log.write(f"[{i}] poll error: {exc}\n")
            log.flush()
            time.sleep(POLL_SEC)
            continue
        status = str(job.get("status", "")).upper()
        stages = job.get("stages") or []
        for st in stages:
            key = (st.get("stage"), st.get("status"))
            if key not in seen:
                seen.add(key)
                log.write(f"[{i}] {st.get('stage')}: {st.get('status')} "
                          f"-- {st.get('message', '')[:160]}\n")
        log.flush()
        if status in ("COMPLETED", "FAILED", "CANCELLED", "ERROR"):
            log.write(f"TERMINAL: {status}\n")
            log.write(json.dumps(
                {k: job.get(k) for k in
                 ("job_id", "status", "errors", "qa")},
                indent=2, ensure_ascii=False) + "\n")
            break
        time.sleep(POLL_SEC)
    else:
        log.write("WATCHER TIMEOUT: job still running after "
                  f"{MAX_POLLS * POLL_SEC}s\n")
print("watcher done")
