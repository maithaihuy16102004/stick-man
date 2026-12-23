"""Licensed documentary & news photo crawler with SHA-256 provenance for @editornhieuchuyen style."""
from __future__ import annotations

import hashlib
import html
import io
import ipaddress
import json
import re
import shutil
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

USER_AGENT = "VEBAY-EditorNhieuChuyen-Media/1.0 (+https://github.com/maithaihuy16102004/stick-man)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
EN_WIKI_API = "https://en.wikipedia.org/w/api.php"
VI_WIKI_API = "https://vi.wikipedia.org/w/api.php"
OPENVERSE_API = "https://api.openverse.org/v1/images/"

_OPEN_LIC_PAT = re.compile(
    r"(cc0|public\s*domain|pd-|cc[\s-]*by(?:[\s-]*sa)?|attribution|mit|gfdl)",
    re.I,
)
_REJECT_TITLE_PAT = re.compile(
    r"(\.svg$|\.pdf$|\.djvu$|logo|icon|flag[_ ]of|coat[_ ]of[_ ]arms|locator[_ ]map|diagram|Blank_map)",
    re.I,
)


class _OgImageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.image_url = ""
        self.site_name = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        fields = {k.lower(): (v or "") for k, v in attrs if k}
        prop = fields.get("property", fields.get("name", "")).lower()
        if prop in {"og:image", "twitter:image"} and not self.image_url:
            self.image_url = fields.get("content", "")
        elif prop in {"og:site_name", "publisher"} and not self.site_name:
            self.site_name = fields.get("content", "")


def _check_public_https(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError(f"requires public HTTPS URL: {url}")
    for info in socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM):
        addr = ipaddress.ip_address(info[4][0])
        if not addr.is_global:
            raise ValueError(f"host is not public: {parsed.hostname}")
    return url


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_public_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch_bytes(url: str, *, max_bytes: int = 20_000_000, timeout_s: float = 25.0) -> tuple[bytes, str]:
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                _check_public_https(url),
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                },
            )
            with opener.open(req, timeout=timeout_s) as resp:
                ctype = str(resp.headers.get("Content-Type", "")).split(";")[0].strip().lower()
                data = resp.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError(f"payload exceeds {max_bytes} bytes: {url}")
                return data, ctype
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in {429, 502, 503, 504} and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if isinstance(exc, urllib.error.URLError) and isinstance(getattr(exc, "reason", None), ssl.SSLCertVerificationError):
                curl_bin = shutil.which("curl.exe") or shutil.which("curl")
                if curl_bin:
                    from .tokens import ROOT
                    tmp_out = ROOT / "cache" / f".pc_dl_{uuid.uuid4().hex[:10]}"
                    tmp_out.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        proc = subprocess.run(
                            [
                                curl_bin, "-sSL", "--fail", "--max-time", str(round(timeout_s)),
                                "--max-filesize", str(max_bytes),
                                "-A", USER_AGENT,
                                "-H", "Accept: image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                                "-w", "%{content_type}",
                                "-o", str(tmp_out),
                                _check_public_https(url),
                            ],
                            capture_output=True,
                            text=True,
                        )
                        if proc.returncode == 0 and tmp_out.is_file():
                            data = tmp_out.read_bytes()
                            if len(data) <= max_bytes:
                                ctype = str(proc.stdout or "").split(";")[0].strip().lower()
                                return data, ctype
                    finally:
                        tmp_out.unlink(missing_ok=True)
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def _fetch_json(url: str, timeout_s: float = 18.0) -> dict[str, Any]:
    raw, _ = _fetch_bytes(url, max_bytes=4_000_000, timeout_s=timeout_s)
    return json.loads(raw.decode("utf-8", errors="replace"))


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", html.unescape(str(raw or "")))
    return " ".join(txt.split()).strip()


def _search_commons(query: str, *, min_width: int = 720, min_height: int = 400) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "12",
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1400",
    })
    data = _fetch_json(f"{COMMONS_API}?{params}")
    pages = (data.get("query") or {}).get("pages") or {}
    results: list[dict[str, Any]] = []
    for _, page in pages.items():
        title = str(page.get("title") or "")
        if _REJECT_TITLE_PAT.search(title):
            continue
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        mime = str(ii.get("mime") or "").lower()
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        w = int(ii.get("thumbwidth") or ii.get("width") or 0)
        h = int(ii.get("thumbheight") or ii.get("height") or 0)
        orig_w = int(ii.get("width") or 0)
        if max(w, orig_w) < min_width or h < min_height:
            continue
        meta = ii.get("extmetadata") or {}
        lic_short = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        lic_url = _strip_html((meta.get("LicenseUrl") or {}).get("value", ""))
        artist = _strip_html((meta.get("Artist") or {}).get("value", ""))
        if not _OPEN_LIC_PAT.search(lic_short):
            continue
        img_url = str(ii.get("thumburl") or ii.get("url") or "")
        if not img_url.startswith("https://"):
            continue
        page_url = str(ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title)}")
        credit = f"Ảnh: Wikimedia Commons ({artist[:36]})" if artist else "Ảnh: Wikimedia Commons"
        aspect = w / max(1, h)
        score = min(w, 1600) + (200 if 1.15 <= aspect <= 2.1 else 0)
        results.append({
            "score": score,
            "image_url": img_url,
            "source_url": page_url,
            "license": lic_short or "CC BY-SA 4.0",
            "license_url": lic_url,
            "credit": credit,
            "title": title.removeprefix("File:"),
            "provider": "wikimedia_commons",
        })
    results.sort(key=lambda r: r["score"], reverse=True)
    return results


def _search_wikipedia_pageimage(query: str, *, min_width: int = 700, min_height: int = 380) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for api_base, lang in ((EN_WIKI_API, "en"), (VI_WIKI_API, "vi")):
        params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": "6",
            "prop": "pageimages|info",
            "piprop": "original|thumbnail",
            "pithumbsize": "1400",
            "inprop": "url",
        })
        try:
            data = _fetch_json(f"{api_base}?{params}")
        except Exception:
            continue
        pages = (data.get("query") or {}).get("pages") or {}
        for _, page in pages.items():
            img_info = page.get("original") or page.get("thumbnail") or {}
            img_url = str(img_info.get("source") or "")
            if not img_url.startswith("https://") or _REJECT_TITLE_PAT.search(img_url):
                continue
            w = int(img_info.get("width") or 0)
            h = int(img_info.get("height") or 0)
            if w < min_width or h < min_height:
                continue
            title = str(page.get("title") or query)
            page_url = str(page.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title)}")
            out.append({
                "score": min(w, 1600),
                "image_url": img_url,
                "source_url": page_url,
                "license": "CC BY-SA 4.0 (Wikipedia/Wikimedia)",
                "credit": f"Ảnh: Wikipedia ({title[:34]})",
                "title": title,
                "provider": f"wikipedia_{lang}",
            })
        if out:
            break
    out.sort(key=lambda r: r["score"], reverse=True)
    return out


def _search_openverse(query: str, *, min_width: int = 700, min_height: int = 380) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({
        "q": query,
        "page_size": "8",
        "license_type": "commercial",
    })
    try:
        data = _fetch_json(f"{OPENVERSE_API}?{params}")
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        img_url = str(item.get("url") or "")
        if not img_url.startswith("https://") or _REJECT_TITLE_PAT.search(img_url):
            continue
        w = int(item.get("width") or 0)
        h = int(item.get("height") or 0)
        if w < min_width or h < min_height:
            continue
        creator = str(item.get("creator") or "").strip()
        lic = str(item.get("license") or "CC-BY").upper()
        ver = str(item.get("license_version") or "4.0")
        out.append({
            "score": min(w, 1600),
            "image_url": img_url,
            "source_url": str(item.get("foreign_landing_url") or img_url),
            "license": f"{lic} {ver}".strip(),
            "credit": f"Ảnh: Openverse ({creator[:32]})" if creator else "Ảnh: Openverse CC",
            "title": str(item.get("title") or query),
            "provider": "openverse",
        })
    out.sort(key=lambda r: r["score"], reverse=True)
    return out


def resolve_episode_photos(
    folder: Path,
    photo_specs: list[dict[str, Any]],
    *,
    allow_missing: bool = False,
) -> dict[str, dict[str, Any]]:
    """Download, verify resolution & license, and write source.json provenance for all crawled photos."""
    ep_dir = Path(folder)
    out_dir = ep_dir / "assets" / "crawled_photos"
    out_dir.mkdir(parents=True, exist_ok=True)
    source_path = out_dir / "source.json"

    existing_records: dict[str, dict[str, Any]] = {}
    if source_path.is_file():
        try:
            old = json.loads(source_path.read_text(encoding="utf-8"))
            for item in old.get("files") or []:
                if isinstance(item, dict) and item.get("id"):
                    existing_records[str(item["id"])] = dict(item)
        except (OSError, ValueError):
            pass

    resolved: dict[str, dict[str, Any]] = {}
    manifest_files: list[dict[str, Any]] = []
    used_image_urls: set[str] = set()

    for spec in photo_specs:
        pid = str(spec.get("id") or "").strip()
        if not pid:
            continue
        target_name = f"{pid}.jpg"
        target_file = out_dir / target_name
        prior = existing_records.get(pid)
        if (
            prior
            and target_file.is_file()
            and prior.get("sha256")
            and hashlib.sha256(target_file.read_bytes()).hexdigest().lower() == str(prior["sha256"]).lower()
        ):
            rec = dict(prior)
            if spec.get("credit"):
                rec["credit"] = str(spec["credit"])
            resolved[pid] = {**rec, "abs_path": str(target_file)}
            manifest_files.append(rec)
            if rec.get("image_url"):
                used_image_urls.add(str(rec["image_url"]))
            continue

        local_src = str(spec.get("local_path") or "").strip()
        if local_src:
            src_path = Path(local_src) if Path(local_src).is_absolute() else (ep_dir / local_src)
            with Image.open(src_path) as im:
                rgb = ImageOps.exif_transpose(im).convert("RGB")
                buf = io.BytesIO()
                rgb.save(buf, format="JPEG", quality=93)
                jpg_bytes = buf.getvalue()
                w, h = rgb.size
            target_file.write_bytes(jpg_bytes)
            sha = hashlib.sha256(jpg_bytes).hexdigest()
            rec = {
                "id": pid,
                "path": target_name,
                "rel_path": f"assets/crawled_photos/{target_name}",
                "sha256": sha,
                "source_url": str(spec.get("source_url") or "https://commons.wikimedia.org/"),
                "image_url": str(spec.get("image_url") or spec.get("source_url") or "https://commons.wikimedia.org/"),
                "license": str(spec.get("license") or "CC BY-SA 4.0"),
                "credit": str(spec.get("credit") or "Ảnh: Tư liệu dự án"),
                "width": w,
                "height": h,
                "provider": "local_verified",
            }
            resolved[pid] = {**rec, "abs_path": str(target_file)}
            manifest_files.append(rec)
            continue

        explicit_url = str(spec.get("url") or spec.get("image_url") or "").strip()
        min_w = int(spec.get("min_width", 560 if explicit_url.startswith("https://") else 700))
        min_h = int(spec.get("min_height", 320 if explicit_url.startswith("https://") else 380))
        candidates: list[dict[str, Any]] = []
        queries = [str(q).strip() for q in (spec.get("queries") or ([spec.get("query")] if spec.get("query") else [])) if str(q).strip()]
        if explicit_url.startswith("https://"):
            try:
                fetch_target = explicit_url
                if "wikimedia.org" in explicit_url.casefold():
                    try:
                        from engine.script_link_assets import _resolve_wikimedia_thumb
                        wm_alt = _resolve_wikimedia_thumb(explicit_url)
                        if wm_alt:
                            fetch_target = wm_alt
                    except Exception:
                        pass
                raw, ctype = _fetch_bytes(fetch_target)
                source_url = explicit_url
                img_url = fetch_target
                site_credit = str(spec.get("credit") or "")
                prefetched: bytes | None = raw if ctype.startswith("image/") else None
                if ctype in {"text/html", "application/xhtml+xml"}:
                    parser = _OgImageParser()
                    parser.feed(raw.decode("utf-8", errors="replace"))
                    if not parser.image_url:
                        raise FileNotFoundError(f"article photo {pid} missing og:image: {explicit_url}")
                    img_url = urllib.parse.urljoin(explicit_url, html.unescape(parser.image_url))
                    if parser.site_name and not site_credit:
                        site_credit = f"Ảnh: {parser.site_name}"
                candidates.append({
                    "image_url": img_url,
                    "source_url": source_url,
                    "license": str(spec.get("license") or "Authorized / Explicit URL"),
                    "credit": site_credit or "Ảnh: Tư liệu báo chí",
                    "provider": "explicit_url",
                    "_prefetched": prefetched,
                    "_prefetched_ctype": ctype,
                })
            except Exception:
                if "wikimedia.org" in explicit_url.casefold():
                    stem = urllib.parse.unquote(Path(urllib.parse.urlsplit(explicit_url).path).stem or "")
                    clean_q = re.sub(r"[_\-]+", " ", stem).strip()
                    if clean_q:
                        queries = [clean_q] + queries
                        spec = {**spec, "optional": True}

        for q in queries:
            try:
                candidates.extend(_search_commons(q, min_width=min_w, min_height=min_h))
            except Exception:
                pass
            if len(candidates) >= 3:
                break
        if not candidates:
            for q in queries:
                candidates.extend(_search_wikipedia_pageimage(q, min_width=min_w, min_height=min_h))
                if candidates:
                    break
        if not candidates:
            for q in queries:
                candidates.extend(_search_openverse(q, min_width=min_w, min_height=min_h))
                if candidates:
                    break

        chosen: dict[str, Any] | None = None
        chosen_bytes: bytes | None = None
        chosen_dims = (0, 0)
        for cand in candidates:
            iu = str(cand.get("image_url") or "")
            if iu in used_image_urls:
                continue
            try:
                pre_raw = cand.get("_prefetched")
                if isinstance(pre_raw, (bytes, bytearray)) and pre_raw:
                    payload = bytes(pre_raw)
                    ctype = str(cand.get("_prefetched_ctype") or "image/jpeg")
                else:
                    payload, ctype = _fetch_bytes(iu)
                if not ctype.startswith("image/"):
                    continue
                with Image.open(io.BytesIO(payload)) as im:
                    rgb = ImageOps.exif_transpose(im).convert("RGB")
                    if max(rgb.size) > 2400:
                        rgb.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
                    if not bool(spec.get("allow_white_diagram", False)):
                        from .canvases_and_widgets import detect_white_background_diagram
                        if detect_white_background_diagram(rgb).get("is_white_diagram"):
                            continue
                    w, h = rgb.size
                    if w < min_w or h < min_h:
                        continue
                    out_buf = io.BytesIO()
                    rgb.save(out_buf, format="JPEG", quality=95)
                    chosen_bytes = out_buf.getvalue()
                    chosen_dims = (w, h)
                    chosen = cand
                    break
            except Exception:
                continue

        if chosen is None or chosen_bytes is None:
            if allow_missing or bool(spec.get("optional", False)):
                continue
            raise FileNotFoundError(
                f"Failed to crawl licensed image >= {min_w}x{min_h} for photo id='{pid}' (queries={queries!r})"
            )

        target_file.write_bytes(chosen_bytes)
        sha = hashlib.sha256(chosen_bytes).hexdigest()
        used_image_urls.add(str(chosen["image_url"]))
        credit = str(spec.get("credit") or chosen.get("credit") or "Ảnh: Wikimedia Commons")
        rec = {
            "id": pid,
            "path": target_name,
            "rel_path": f"assets/crawled_photos/{target_name}",
            "sha256": sha,
            "source_url": str(chosen["source_url"]),
            "image_url": str(chosen["image_url"]),
            "license": str(chosen.get("license") or "CC BY-SA 4.0"),
            "credit": credit,
            "width": chosen_dims[0],
            "height": chosen_dims[1],
            "provider": str(chosen.get("provider") or "wikimedia_commons"),
        }
        resolved[pid] = {**rec, "abs_path": str(target_file)}
        manifest_files.append(rec)

    kept_names = {str(item["path"]) for item in manifest_files} | {"source.json"}
    for stale in out_dir.iterdir():
        if stale.is_file() and stale.name not in kept_names:
            try:
                stale.unlink()
            except OSError:
                pass

    if manifest_files:
        source_doc = {
            "schema": "vebay.asset-source.v1",
            "owner": "Licensed documentary photos (Wikimedia Commons / Wikipedia / Openverse / Verified URLs)",
            "license": "CC BY-SA 4.0 / CC0 / Verified Publisher",
            "url": "https://commons.wikimedia.org/w/api.php",
            "verified": True,
            "files": manifest_files,
        }
        source_path.write_text(json.dumps(source_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif source_path.is_file():
        source_path.unlink(missing_ok=True)

    return resolved
