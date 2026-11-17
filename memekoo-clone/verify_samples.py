"""Verify the memekoo full-file extraction pattern on 3 samples per
section BEFORE bulk: detail page -> full URL + provider, HTTP status,
download to /tmp, PIL dims. Uses curl (python requests stalls through
the egress proxy on repeat connections; curl does not). Prints a
table; exits non-zero on any miss. STOPS on 429/403.
"""
import re
import subprocess
import sys
import time
from io import BytesIO

from PIL import Image

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/126.0 Safari/537.36")

SECTIONS = {
    "templates": ("meme-generators", "user-template", ".png"),
    "resources": ("resources", "user-resource", ".png"),
    "gifs": ("gif-makers", "user-maker", ".gif"),
}
SAMPLES = {
    "templates": [67880, 68042, 67839],
    "resources": [32042, 32060, 32114],
    "gifs": [21917, 21957, 21868],
}

PROVIDER_RE = re.compile(
    r'<a\s+href="/users/(\d+)"[^>]*>\s*([^<]{1,60}?)\s*</a>')


def curl(url, head=False):
    """Returns (http_code, bytes). Retries transient curl failures
    3x; raises on 429/403."""
    cmd = ["curl", "-sL", "-A", UA, "--max-time", "40",
           "-w", "\n%{http_code}", url]
    if head:
        cmd = ["curl", "-sI", "-A", UA, "--max-time", "40",
               "-w", "\n%{http_code}", url]
    last = None
    for attempt in range(3):
        p = subprocess.run(cmd, capture_output=True)
        out = p.stdout
        try:
            body, code = out.rsplit(b"\n", 1)
            code = int(code.strip())
        except ValueError:
            code, body = 0, out
        if p.returncode == 0 and code == 200:
            return code, body
        if code in (429, 403):
            raise RuntimeError(f"BLOCKED: {code} {url}")
        last = (p.returncode, code)
        time.sleep(2.0 * (attempt + 1))
    return last[1], b""


def provider_of(html_text):
    for _uid, name in PROVIDER_RE.findall(html_text):
        name = name.strip()
        if name:
            return name
    return None


failures = 0
for section, ids in SAMPLES.items():
    slug, prefix, ext = SECTIONS[section]
    for item_id in ids:
        url = f"https://vn.memekoo.com/{slug}/{item_id}"
        code, body = curl(url)
        html_text = body.decode("utf-8", "replace")
        urls = re.findall(
            r"https://[^\s\"'()<>]+" + re.escape(prefix) + r"/[a-f0-9]+"
            + re.escape(ext), html_text)
        full = urls[0] if urls else None
        if full is None:  # GIFs: derive same-hash full URL
            m = re.search(r"user-maker-thumbnail/([a-f0-9]+)\.", html_text)
            if m:
                full = ("https://memeprod.ap-south-1.linodeobjects.com/"
                        f"user-maker/{m.group(1)}.gif")
        prov = provider_of(html_text)
        ok = bool(full) and bool(prov) and code == 200
        hcode, dl = (None, b"")
        dims, nbytes = "?", 0
        if full:
            time.sleep(0.5)
            hcode, _ = curl(full, head=True)
            if hcode == 200:
                time.sleep(0.5)
                _c, dl = curl(full)
                nbytes = len(dl)
                try:
                    im = Image.open(BytesIO(dl))
                    im.load()
                    dims = (f"{im.size[0]}x{im.size[1]} "
                            f"frames={getattr(im, 'n_frames', 1)}")
                except Exception as e:  # noqa: BLE001
                    dims = f"BAD IMAGE: {e}"
                    ok = False
            else:
                ok = False
        else:
            ok = False
        if not ok:
            failures += 1
        print(f"{section:9s} id={item_id} provider={prov!r} "
              f"page={code} head={hcode} bytes={nbytes} dims={dims}\n  {full}")
        time.sleep(0.5)

print("FAILURES:", failures)
sys.exit(1 if failures else 0)
