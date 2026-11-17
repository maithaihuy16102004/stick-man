import json, urllib.request, urllib.error
BASE = "http://127.0.0.1:8788"
def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}
ep1 = open("/home/hatch/workspace/agent/examples/hitler_ep01_munich_1914.studio.md", encoding="utf-8").read()
s, r = post("/api/production/analyze", {"script": ep1})
print("analyze planner:", r.get("planner"), "| detail:", json.dumps(r.get("planner_detail"), ensure_ascii=False)[:200])
print("analyze note:", r.get("note"))
s, r = post("/api/production/preflight", {"script": ep1})
print("preflight checks:", [c["name"] for c in r.get("checks", [])])
print("preflight semantic checks present:", [c["name"] for c in r.get("checks", []) if "semantic" in c["name"] or "actor" in c["name"] or "prop" in c["name"]])
