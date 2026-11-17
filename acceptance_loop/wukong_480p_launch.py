"""Wukong EP001 V4 480p review-draft launcher: validate -> analyze
-> preflight -> draft (enrich_v1 ON). Proceeds past preflight ONLY
when every failing check is the advisory prop_kinds check (generic
prop boxes -- visible in the review draft, fixed after Mai's
review); any other failure aborts. Saves the job id to
wukong_480p_job_id.txt. Poll separately (wukong_480p_poll.py)."""
import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8788"
SCRIPT = open("/home/hatch/workspace/acceptance_loop/wukong_check/"
              "WUKONG_EP001_V4.studio.md", encoding="utf-8").read()
ADVISORY_ONLY = {"prop_kinds"}


def post(path, payload):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=600) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


status, val = post("/api/production/validate", {"script": SCRIPT})
print("validate:", status, "valid=", val.get("valid"),
      "errors=", (val.get("errors") or [])[:3], flush=True)
if not val.get("valid"):
    sys.exit(1)

status, ana = post("/api/production/analyze", {"script": SCRIPT})
aid = ana["analysis_id"]
print("analyze:", status, "analysis_id=", aid,
      "planner=", ana.get("planner"), flush=True)

status, pre = post("/api/production/preflight",
                   {"script": SCRIPT, "analysis_id": aid})
print("preflight:", status, "passed=", pre.get("passed"), flush=True)
failed = [c.get("name") for c in pre.get("checks", [])
          if not c.get("passed")]
print("failed checks:", failed, flush=True)
for c in pre.get("checks", []):
    if not c.get("passed"):
        print("  FAIL:", c.get("name"),
              (c.get("detail") or "")[:200], flush=True)
if set(failed) - ADVISORY_ONLY:
    print("BLOCKING PREFLIGHT FAILURES -- draft not started")
    sys.exit(2)

status, draft = post("/api/production/draft",
                     {"script": SCRIPT, "analysis_id": aid,
                      "language": "vi-VN", "aspect_ratio": "16:9",
                      "enrich_v1": True})
print("draft:", status, draft, flush=True)
open("/home/hatch/workspace/acceptance_loop/wukong_480p_job_id.txt",
     "w").write(draft["job_id"])
