import json, urllib.request, urllib.error
BASE = "http://127.0.0.1:8788"
def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {"raw": "unparsable"}
def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, r.read().decode()[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
ep1 = open("/home/hatch/workspace/agent/examples/hitler_ep01_munich_1914.studio.md", encoding="utf-8").read()
zeus = open("/home/hatch/workspace/agent/examples/zeus_ep01_fall_of_cronus.studio.md", encoding="utf-8").read()
print("T1 validate Ep1:", post("/api/production/validate", {"script": ep1}))
print("T2 validate Zeus:", post("/api/production/validate", {"script": zeus}))
print("T3 validate garbage:", post("/api/production/validate", {"script": "hello world, no format at all"}))
print("T4 validate empty:", post("/api/production/validate", {"script": ""}))
print("T5 validate missing-field:", post("/api/production/validate", {}))
print("T6 analyze Ep1:", post("/api/production/analyze", {"script": ep1}))
print("T7 preflight Ep1:", post("/api/production/preflight", {"script": ep1}))
print("T8 preflight Zeus:", post("/api/production/preflight", {"script": zeus}))
print("T9 unknown job:", get("/api/production/jobs/req_doesnotexist123"))
