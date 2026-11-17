"""Enumerate all 3 memekoo sections from listing HTML, then fetch each
item's detail page to extract the full-size file URL + provider.

Method (verified 2026-11-17): listing pages are server-rendered HTML,
36 items/page (templates/resources), 24/page (GIFs). Item blocks carry
<header><b>TITLE</b></header>, detail link /<section>/<ID>, thumbnail
<img>. Detail HTML contains the full-size URL (user-template/ or
user-resource/ PNG, same hash as the thumbnail). GIF detail pages
carry only the thumbnail: the full GIF is the same-hash
user-maker/<hash>.gif URL, HEAD-verified on samples + the first 10
bulk items.

Transport is curl subprocess (python requests stalls through the
egress proxy on repeat connections). Polite rate: 0.5s between
requests (max 2/s). STOPS the whole run on HTTP 429/403. Transient
errors retry 3x with backoff; persistent per-item failures are
recorded and counted (systematic failure >5% of a section aborts).

Checkpoints: listing HTML saved per page; index_<section>.json after
enumeration; details_<section>.json updated every 50 detail fetches.
Re-running resumes from checkpoints (use --fresh to restart).
"""
import argparse
import html as htmlmod
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/126.0 Safari/537.36")
BASE = "https://vn.memekoo.com"
HERE = Path(__file__).resolve().parent

SECTIONS = {
    "templates": {"slug": "meme-generators", "prefix": "user-template",
                  "ext": ".png", "per_page": 36},
    "resources": {"slug": "resources", "prefix": "user-resource",
                  "ext": ".png", "per_page": 36},
    "gifs": {"slug": "gif-makers", "prefix": "user-maker",
             "ext": ".gif", "per_page": 24},
}

ITEM_RE = re.compile(
    r"<b>([^<]+)</b>\s*</header>\s*"
    r'<a href="/(meme-generators|resources|gif-makers)/(\d+)">\s*'
    r'<img src="([^"]+)"', re.S)
# Item blocks start at this grid div in all 3 sections. The layouts
# differ after the header -- templates link the thumbnail to
# /memes?template=<id> (detail link lives in the footer), GIF
# anchors carry a title attribute -- so parse per block instead of
# one rigid regex: first <b> title, first id-bearing link, first img.
BLOCK_SPLIT = '<div class="col-6 col-sm-4 col-md-3 col-lg-2">'
BLOCK_ID_RE = re.compile(r"(?:/memes\?template=|/meme-generators/|"
                         r"/resources/|/gif-makers/)(\d+)")
BLOCK_TITLE_RE = re.compile(r"<b>([^<]+)</b>")
BLOCK_IMG_RE = re.compile(r'<img src="([^"]+)"')
PROVIDER_RE = re.compile(
    r'<a\s+href="/users/(\d+)"[^>]*>\s*([^<]{1,60}?)\s*</a>')


class Blocked(RuntimeError):
    pass


def curl(url, head=False):
    """(http_code, body_bytes). Raises Blocked on 429/403."""
    cmd = ["curl", "-sL", "-A", UA, "--max-time", "40",
           "-w", "\n%{http_code}", url]
    if head:
        cmd = ["curl", "-sI", "-A", UA, "--max-time", "40",
               "-w", "\n%{http_code}", url]
    last = None
    for attempt in range(3):
        p = subprocess.run(cmd, capture_output=True)
        out = p.stdout or b""
        try:
            body, code = out.rsplit(b"\n", 1)
            code = int(code.strip())
        except ValueError:
            code, body = 0, out
        if p.returncode == 0 and code == 200:
            return code, body
        if code in (429, 403):
            raise Blocked(f"HTTP {code} on {url}")
        last = (p.returncode, code, body)
        time.sleep(2.0 * (attempt + 1))
    return last[1], last[2]


def pace():
    time.sleep(0.5)


def enumerate_section(section, fresh):
    cfg = SECTIONS[section]
    index_path = HERE / f"index_{section}.json"
    if index_path.exists() and not fresh:
        items = json.loads(index_path.read_text(encoding="utf-8"))
        print(f"[{section}] resumed index: {len(items)} items")
        return items
    items, seen = [], set()
    page = 1
    while page <= 60:
        url = f"{BASE}/{cfg['slug']}?page={page}"
        code, body = curl(url)
        if code != 200:
            raise RuntimeError(
                f"listing {url} failed after retries (HTTP {code})")
        html_text = body.decode("utf-8", "replace")
        (HERE / f"list_{section}_p{page}.html").write_text(
            html_text, encoding="utf-8")
        found = 0
        for block in html_text.split(BLOCK_SPLIT)[1:]:
            t = BLOCK_TITLE_RE.search(block)
            i = BLOCK_ID_RE.search(block)
            im = BLOCK_IMG_RE.search(block)
            if not (t and i and im):
                continue
            item_id = int(i.group(1))
            if item_id in seen:
                continue
            seen.add(item_id)
            found += 1
            items.append({
                "section": section,
                "id": item_id,
                "title": htmlmod.unescape(t.group(1)).strip(),
                "detail_url": f"{BASE}/{cfg['slug']}/{item_id}",
                "thumbnail_url": im.group(1),
                "page": page,
            })
        print(f"[{section}] page {page}: {found} new "
              f"(total {len(items)})")
        if found == 0:
            break
        page += 1
        pace()
    index_path.write_text(json.dumps(items, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    return items


def detail_of(item, gif_head_checks):
    cfg = SECTIONS[item["section"]]
    code, body = curl(item["detail_url"])
    if code != 200:
        return None, f"detail HTTP {code}"
    html_text = body.decode("utf-8", "replace")
    thumb_host = urlparse(item["thumbnail_url"]).netloc
    pattern = (r"https://[^\s\"'()<>]+" + re.escape(cfg["prefix"])
               + r"/[a-f0-9]+" + re.escape(cfg["ext"]))
    urls = re.findall(pattern, html_text)
    full = None
    if urls:
        same_host = [u for u in urls
                     if urlparse(u).netloc == thumb_host]
        full = same_host[0] if same_host else urls[0]
    elif item["section"] == "gifs":
        m = re.search(r"user-maker-thumbnail/([a-f0-9]+)\.",
                      item["thumbnail_url"])
        if m:
            full = ("https://memeprod.ap-south-1.linodeobjects.com/"
                    f"user-maker/{m.group(1)}.gif")
            # HEAD-verify the derived pattern on the first 10 GIFs.
            if gif_head_checks[0] < 10:
                pace()
                hcode, _ = curl(full, head=True)
                gif_head_checks[0] += 1
                if hcode != 200:
                    return None, f"derived GIF HEAD HTTP {hcode}"
    if not full:
        return None, "no full-size URL found"
    provider = None
    for _uid, name in PROVIDER_RE.findall(html_text):
        name = name.strip()
        if name:
            provider = name
            break
    return {
        **item,
        "full_url": full,
        "provider": provider,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--sections", nargs="+",
                    choices=list(SECTIONS), default=list(SECTIONS))
    ap.add_argument("--max-new", type=int, default=0,
                    help="max NEW detail fetches per section per run "
                         "(0 = unlimited); resume with repeat runs")
    args = ap.parse_args()
    grand_failures = []
    for section in args.sections:
        items = enumerate_section(section, args.fresh)
        details_path = HERE / f"details_{section}.json"
        done = {}
        if details_path.exists() and not args.fresh:
            for d in json.loads(details_path.read_text(encoding="utf-8")):
                done[d["id"]] = d
        failures = []
        gif_head_checks = [0]
        todo = [it for it in items if it["id"] not in done]
        if args.max_new:
            todo = todo[:args.max_new]
        print(f"[{section}] detail fetch: {len(todo)} to do, "
              f"{len(done)} already done")
        for n, item in enumerate(todo, 1):
            pace()
            try:
                rec, err = detail_of(item, gif_head_checks)
            except Blocked as e:
                _save(details_path, done)
                print(f"BLOCKED, progress saved: {e}")
                return 2
            if rec is None:
                failures.append({"id": item["id"], "title": item["title"],
                                 "reason": err})
                print(f"[{section}] FAIL id={item['id']}: {err}")
            else:
                done[item["id"]] = rec
            if n % 50 == 0:
                _save(details_path, done)
                print(f"[{section}] checkpoint: {len(done)}/{len(items)}")
        _save(details_path, done)
        rate = len(failures) / max(len(items), 1)
        print(f"[{section}] done: {len(done)}/{len(items)} details, "
              f"{len(failures)} failures ({rate:.1%})")
        grand_failures.extend({**f, "section": section}
                              for f in failures)
        if rate > 0.05:
            print(f"[{section}] SYSTEMATIC FAILURE rate {rate:.1%} > 5% "
                  f"-- aborting remaining sections")
            (HERE / "index_failures.json").write_text(
                json.dumps(grand_failures, ensure_ascii=False, indent=1),
                encoding="utf-8")
            return 3
    (HERE / "index_failures.json").write_text(
        json.dumps(grand_failures, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"ALL SECTIONS DONE, total failures: {len(grand_failures)}")
    return 0


def _save(path, done):
    recs = [done[k] for k in sorted(done)]
    path.write_text(json.dumps(recs, ensure_ascii=False, indent=1),
                    encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
