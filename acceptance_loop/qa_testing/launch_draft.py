import json, urllib.request
ep1 = open("/home/hatch/workspace/agent/examples/hitler_ep01_munich_1914.studio.md", encoding="utf-8").read()
req = urllib.request.Request("http://127.0.0.1:8788/api/production/draft",
    data=json.dumps({"script": ep1}).encode(), headers={"Content-Type": "application/json"}, method="POST")
with urllib.request.urlopen(req, timeout=120) as r:
    print(r.status, r.read().decode()[:500])
