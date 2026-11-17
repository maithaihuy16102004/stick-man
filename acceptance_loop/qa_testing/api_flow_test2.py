import json, urllib.request, urllib.error
BASE = "http://127.0.0.1:8788"
def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {"raw": "unparsable"}
def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, r.read().decode()[:300]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
ep1 = open("/home/hatch/workspace/agent/examples/hitler_ep01_munich_1914.studio.md", encoding="utf-8").read()
zeus = open("/home/hatch/workspace/agent/examples/zeus_ep01_fall_of_cronus.studio.md", encoding="utf-8").read()
s, r = post("/api/production/validate", {"script": ep1}); print("T1 Ep1:", s, "valid=", r.get("valid"), "hash=", str(r.get("snapshot_hash"))[:8], "errs=", r.get("errors"))
s, r = post("/api/production/validate", {"script": zeus}); print("T2 Zeus:", s, "valid=", r.get("valid"), "errs=", json.dumps(r.get("errors"), ensure_ascii=False)[:300])
s, r = post("/api/production/validate", {"script": "hello world, no format at all"}); print("T3 garbage:", s, json.dumps(r, ensure_ascii=False)[:300])
s, r = post("/api/production/validate", {"script": ""}); print("T4 empty:", s, json.dumps(r, ensure_ascii=False)[:300])
s, r = post("/api/production/validate", {}); print("T5 no-field:", s, json.dumps(r, ensure_ascii=False)[:300])
s, r = post("/api/production/analyze", {"script": ep1}); print("T6 analyze:", s, "analysis_id=", r.get("analysis_id"), "keys=", sorted(r.keys()))
s, r = post("/api/production/preflight", {"script": ep1}); print("T7 preflight Ep1:", s, "passed=", r.get("passed"), json.dumps({k: v for k, v in r.items() if k != "plan"}, ensure_ascii=False)[:400])
s, r = post("/api/production/preflight", {"script": zeus}); print("T8 preflight Zeus:", s, "passed=", r.get("passed"), json.dumps({k: v for k, v in r.items() if k != "plan"}, ensure_ascii=False)[:400])
s, r = get("/api/production/jobs/req_doesnotexist123"); print("T9 unknown job:", s, r[:200])
