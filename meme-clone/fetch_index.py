import re, json, html, sys
from pathlib import Path
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
seen, sounds = {}, []
for p in range(1, 7):
    f = Path(f"index_p{p}.html")
    if not f.exists():
        import subprocess
        subprocess.run(["curl", "-sL", "-A", UA, f"https://www.myinstants.com/en/index/vn/?page={p}", "-o", str(f)], check=True)
    h = f.read_text(encoding="utf-8")
    for block in h.split('<div class="instant">')[1:]:
        m = re.search(r"play\('(/media/sounds/[^']+\.mp3)', '[^']+', '([^']+)'\)", block)
        t = re.search(r'class="instant-link[^"]*">([^<]+)</a>', block)
        if not m or not t:
            continue
        mp3, slug = m.group(1), m.group(2)
        title = html.unescape(t.group(1)).strip()
        if mp3 in seen:
            continue
        seen[mp3] = True
        sounds.append({"mp3": mp3, "slug": slug, "title": title, "page": p,
                       "source_url": f"https://www.myinstants.com/en/instant/{slug}/"})
print(f"unique sounds: {len(sounds)}")
Path("sounds.json").write_text(json.dumps(sounds, ensure_ascii=False, indent=1), encoding="utf-8")
