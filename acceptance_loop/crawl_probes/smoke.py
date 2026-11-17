import json, sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from pathlib import Path
from ai_clip_studio.reference_crawl import fetch_reference

cache = Path("/home/hatch/workspace/acceptance_loop/crawl_probes/cache")
for q in ["ancient Greek amphitheatre", "Colosseum Rome"]:
    rec = fetch_reference(q, cache)
    print("QUERY:", q)
    print(json.dumps(rec, ensure_ascii=False, indent=1) if rec else "NONE")
    if rec:
        p = cache / rec["file"]
        from PIL import Image
        with Image.open(p) as im:
            print("FILE:", p, p.stat().st_size, "bytes,", im.size, im.format)
