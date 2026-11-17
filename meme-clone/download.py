import json, subprocess, time, os
from pathlib import Path
sounds = json.loads(Path("sounds.json").read_text(encoding="utf-8"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
ok, fail = 0, []
for i, s in enumerate(sounds, 1):
    fn = f"meme_vn_{i:03d}_{s['slug']}.mp3"
    # slug already ends with -<id>; keep it, it guarantees uniqueness
    dest = Path("audio") / fn
    s["filename"] = fn
    if dest.exists() and dest.stat().st_size > 0:
        ok += 1
        continue
    r = subprocess.run(["curl", "-sL", "-A", UA, f"https://www.myinstants.com{s['mp3']}", "-o", str(dest)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not dest.exists() or dest.stat().st_size == 0:
        fail.append(s["slug"])
        continue
    ok += 1
    time.sleep(0.25)
print("downloaded:", ok, "failed:", fail)
Path("sounds.json").write_text(json.dumps(sounds, ensure_ascii=False, indent=1), encoding="utf-8")
