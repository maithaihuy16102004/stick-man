"""Wukong EP001 V4 480p review-draft driver: standard flow
(validate -> analyze -> preflight -> draft) with enrich_v1 ON so
Gemini decides the crawl pop-up moments. The pipeline renders
1920x1080 internally (locked format); the poller downscales to
854x480 and delivers ONLY the 480p file to Drive for Mai's review.
Saves the job id to wukong_480p_job_id.txt. Poll separately."""
import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8788"
SCRIPT = open("/home/hatch/workspace/acceptance_loop/wukong_check/"
              "WUKONG_EP001_V4.studio.md", encoding="utf-8").read()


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
print("  detail:", ana.get("planner_detail"), flush=True)

status, pre = post("/api/production/preflight",
                   {"script": SCRIPT, "analysis_id": aid})
print("preflight:", status, "passed=", pre.get("passed"), flush=True)
for c in pre.get("checks", []):
    print("  check:", c.get("name"), c.get("passed"),
          (c.get("detail") or "")[:120], flush=True)
if not pre.get("passed"):
    print("PREFLIGHT FAILED -- draft not started")
    sys.exit(2)

status, draft = post("/api/production/draft",
                     {"script": SCRIPT, "analysis_id": aid,
                      "language": "vi-VN", "aspect_ratio": "16:9",
                      "enrich_v1": True})
print("draft:", status, draft, flush=True)
open("/home/hatch/workspace/acceptance_loop/wukong_480p_job_id.txt",
     "w").write(draft["job_id"])
