"""Resolve explicitly licensed image URLs authored inside SCRIPT.MD.

Only the shot's own URL is eligible.  No search result or guessed image may
silently become documentary evidence for a different place or period.
"""
from __future__ import annotations

import hashlib
import html
import ipaddress
import json
import os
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

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "VEBAY-Studio/1.0 (+https://github.com/maithaihuy16102004/stick-man)"
LINK_CACHE_DIR = ROOT / "cache" / "script_links"


class _PreviewImageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.image_url = ""

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        fields = dict(attrs)
        if fields.get("property", fields.get("name", "")).lower() in {"og:image", "twitter:image"}:
            self.image_url = self.image_url or fields.get("content", "")


def _public_https(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError(f"linked image requires a public HTTPS URL: {url}")
    for item in socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(item[4][0])
        if not address.is_global:
            raise ValueError(f"linked image host is not public: {parsed.hostname}")
    return url


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        _public_https(newurl)
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def _strip_html_plain(raw: Any) -> str:
    txt = html.unescape(re.sub(r"<[^>]+>", " ", str(raw or "")))
    return " ".join(txt.split()).strip()


_OFFICIAL_VN_PRESS_DOMAINS: tuple[tuple[str, str], ...] = (
    ("cdnchinhphu.vn", "Cổng Thông tin điện tử Chính phủ"),
    ("chinhphu.vn", "Cổng Thông tin điện tử Chính phủ"),
    ("vnecdn.net", "VnExpress"),
    ("vnexpress.net", "VnExpress"),
    ("dantri.com.vn", "Báo Dân trí"),
    ("hnm.1cdn.vn", "Báo Hànộimới"),
    ("hanoimoi.vn", "Báo Hànộimới"),
    ("nhandan.vn", "Báo Nhân Dân"),
)


def _infer_press_provenance(url: str, shot: dict[str, Any], license_name: str) -> dict[str, str]:
    """Retain declared evidence; a CDN hostname/date is not photographic provenance."""
    evidence = shot.get("asset_provenance") or {}
    return {field: str(evidence.get(field) or "").strip() for field in
            ("origin_page", "real_location", "capture_date", "rights_holder", "license_terms", "attribution")}


def _press_publisher_hint(url: str) -> str:
    """Publisher hint for research only; never used as ownership/capture evidence."""
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    publisher = ""
    for suffix, name in _OFFICIAL_VN_PRESS_DOMAINS:
        if host == suffix or host.endswith(f".{suffix}"):
            publisher = name
            break
    if not publisher:
        return {}
    return publisher


def _fetch_wikimedia_info(url: str) -> dict[str, str]:
    """Fetch and cache 1600px thumburl + authentic 6-field Wikimedia Commons provenance."""
    parsed = urllib.parse.urlsplit(url)
    if "wikimedia.org" not in (parsed.hostname or "").lower():
        return {}
    name = urllib.parse.unquote(
        (Path(parsed.path).parent.name if "/thumb/" in parsed.path else Path(parsed.path).name) or ""
    ).strip()
    if not name:
        return {}
    cache_key = hashlib.sha256(f"wm_v1:{name}".encode("utf-8")).hexdigest()[:24]
    cache_p = LINK_CACHE_DIR / f"{cache_key}.wm.json"
    if cache_p.is_file():
        try:
            cached = json.loads(cache_p.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and cached.get("origin_page") and cached.get("capture_date"):
                return {str(k): str(v) for k, v in cached.items()}
        except (OSError, ValueError):
            pass

    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "titles": f"File:{name}",
        "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata",
        "iiurlwidth": "1600",
    })
    api_url = f"https://commons.wikimedia.org/w/api.php?{params}"
    opener = urllib.request.build_opener(_SafeRedirect())
    info: dict = {}
    for attempt in range(4):
        try:
            req = urllib.request.Request(_public_https(api_url), headers={"User-Agent": USER_AGENT})
            with opener.open(req, timeout=20) as resp:
                info = json.loads(resp.read(2_000_000).decode("utf-8", errors="replace"))
            break
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 502, 503, 504} and attempt < 3:
                ra = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait_s = min(15.0, max(3.5 * (attempt + 1), float(ra))) if ra else (3.5 * (attempt + 1))
                except (TypeError, ValueError):
                    wait_s = 3.5 * (attempt + 1)
                time.sleep(wait_s)
                continue
            return {}
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return {}
    for page in (info.get("query") or {}).get("pages", {}).values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        em = ii.get("extmetadata") or {}
        thumb = str(ii.get("thumburl") or ii.get("url") or "").strip()
        origin = str(ii.get("descriptionurl") or "").strip()
        capture = _strip_html_plain((em.get("DateTimeOriginal") or {}).get("value")) or _strip_html_plain((em.get("DateTime") or {}).get("value"))
        holder = _strip_html_plain((em.get("Artist") or {}).get("value")) or _strip_html_plain((em.get("Credit") or {}).get("value"))
        lic = _strip_html_plain((em.get("LicenseShortName") or {}).get("value")) or _strip_html_plain((em.get("UsageTerms") or {}).get("value"))
        loc = _strip_html_plain((em.get("ImageDescription") or {}).get("value")) or _strip_html_plain((em.get("ObjectName") or {}).get("value")) or Path(name).stem.replace("_", " ")
        attr = f"{holder} / Wikimedia Commons ({lic})" if (holder and lic) else (holder or "")
        out = {
            "thumburl": thumb if thumb.startswith("https://") else "",
            "origin_page": origin,
            "real_location": loc,
            "capture_date": capture,
            "rights_holder": holder,
            "license_terms": lic,
            "attribution": attr,
        }
        try:
            LINK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cache_p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
        return out
    return {}


def _resolve_wikimedia_thumb(url: str) -> str | None:
    """Resolve exact-filename 1600px Wikimedia Commons thumbnail URL when direct file hits 429/404/oversize."""
    thumb = _fetch_wikimedia_info(url).get("thumburl", "")
    return thumb if thumb.startswith("https://") else None


def _resolve_flickr_commons_mirror(url: str) -> str | None:
    """Resolve exact 1:1 Wikimedia Commons mirror of a Flickr photo ID when staticflickr returns 403/429."""
    m = re.search(r"staticflickr\.com/\d+/(\d{7,15})_[0-9a-f]+|flickr\.com/photos/[^/]+/(\d{7,15})", url)
    if not m:
        return None
    photo_id = m.group(1) or m.group(2)
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": photo_id,
        "gsrlimit": "5",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "1400",
    })
    api_url = f"https://commons.wikimedia.org/w/api.php?{params}"
    opener = urllib.request.build_opener(_SafeRedirect())
    req = urllib.request.Request(_public_https(api_url), headers={"User-Agent": USER_AGENT})
    with opener.open(req, timeout=20) as resp:
        info = json.loads(resp.read(2_000_000).decode("utf-8", errors="replace"))
    for page in (info.get("query") or {}).get("pages", {}).values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        if str(ii.get("mime") or "").lower() not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        em = ii.get("extmetadata") or {}
        meta_blob = " ".join(
            str((em.get(k) or {}).get("value") or "")
            for k in ("Credit", "ImageDescription", "Source", "Artist")
        ).lower()
        if "flickr.com" not in meta_blob or f"/{photo_id}" not in meta_blob:
            continue
        thumb = str(ii.get("thumburl") or ii.get("url") or "").strip()
        if thumb.startswith("https://"):
            return thumb
    return None


def _fetch_via_os_schannel(url: str, limit: int) -> tuple[bytes, str] | None:
    """Use OS curl (Windows Schannel AIA intermediate fetch, strict TLS verification) when OpenSSL lacks AIA intermediates."""
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    if not curl_bin:
        return None
    safe_url = _public_https(url)
    LINK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_out = LINK_CACHE_DIR / f".tmp_dl_{uuid.uuid4().hex[:10]}"
    try:
        proc = subprocess.run(
            [
                curl_bin, "-sSL", "--fail", "--max-time", "25",
                "--max-filesize", str(limit),
                "-A", USER_AGENT,
                "-H", "Accept: image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "-w", "%{content_type}",
                "-o", str(tmp_out),
                safe_url,
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and tmp_out.is_file():
            data = tmp_out.read_bytes()
            if 128 <= len(data) <= limit:
                ctype = str(proc.stdout or "").split(";")[0].strip().lower()
                return data, ctype
    except (OSError, ValueError):
        return None
    finally:
        tmp_out.unlink(missing_ok=True)
    return None


def _fetch(url: str, limit: int) -> tuple[bytes, str]:
    safe_url = _public_https(url)
    url_hash = hashlib.sha256(safe_url.encode("utf-8")).hexdigest()[:24]
    cache_bin = LINK_CACHE_DIR / f"{url_hash}.bin"
    cache_meta = LINK_CACHE_DIR / f"{url_hash}.json"
    if cache_bin.is_file() and cache_meta.is_file():
        try:
            meta = json.loads(cache_meta.read_text(encoding="utf-8"))
            cached = cache_bin.read_bytes()
            if 128 <= len(cached) <= limit and meta.get("mime"):
                return cached, str(meta["mime"])
        except (OSError, ValueError):
            pass

    opener = urllib.request.build_opener(_SafeRedirect())
    cur_url = safe_url
    last_exc: Exception | None = None
    for attempt in range(5):
        try:
            request = urllib.request.Request(
                cur_url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                },
            )
            with opener.open(request, timeout=25) as response:
                kind = response.headers.get("Content-Type", "").split(";")[0].lower()
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError(f"linked media exceeds {limit} bytes: {url}")
                if kind.startswith("image/"):
                    try:
                        LINK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                        tmp_b = cache_bin.with_suffix(".tmp")
                        tmp_b.write_bytes(data)
                        tmp_b.replace(cache_bin)
                        cache_meta.write_text(json.dumps({"url": safe_url, "resolved_url": cur_url, "mime": kind}), encoding="utf-8")
                    except OSError:
                        pass
                return data, kind
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in {403, 404, 429} and attempt == 0:
                try:
                    alt = _resolve_wikimedia_thumb(cur_url) or _resolve_flickr_commons_mirror(cur_url)
                    if alt and alt != cur_url:
                        cur_url = _public_https(alt)
                        time.sleep(1.2)
                        continue
                except Exception:
                    pass
            if exc.code in {429, 502, 503, 504} and attempt < 4:
                ra = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait_s = min(15.0, max(3.5 * (attempt + 1), float(ra))) if ra else (3.5 * (attempt + 1))
                except (TypeError, ValueError):
                    wait_s = 3.5 * (attempt + 1)
                time.sleep(wait_s)
                continue
            raise
        except ValueError:
            thumb = None
            try:
                thumb = _resolve_wikimedia_thumb(cur_url)
            except Exception:
                thumb = None
            if thumb and thumb != cur_url:
                cur_url = _public_https(thumb)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt >= 1 or (isinstance(exc, urllib.error.URLError) and isinstance(getattr(exc, "reason", None), ssl.SSLCertVerificationError)):
                schannel_res = _fetch_via_os_schannel(cur_url, limit)
                if schannel_res is not None:
                    data, kind = schannel_res
                    if kind.startswith("image/"):
                        try:
                            LINK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                            tmp_b = cache_bin.with_suffix(".tmp")
                            tmp_b.write_bytes(data)
                            tmp_b.replace(cache_bin)
                            cache_meta.write_text(json.dumps({"url": safe_url, "resolved_url": cur_url, "mime": kind}), encoding="utf-8")
                        except OSError:
                            pass
                    return data, kind
            if attempt < 3:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def resolve_script_images(folder: Path, shots: list[dict]) -> list[dict]:
    records = []
    source_manifest = folder / "assets" / "script_links" / "source.json"
    previous_sources = json.loads(source_manifest.read_text(encoding="utf-8")).get("files", []) if source_manifest.is_file() else []
    relevance_by_hash = {r.get("sha256"): r.get("relevance") for r in previous_sources if isinstance(r, dict) and r.get("relevance")}
    report = folder / "reports" / "script_link_assets.json"
    previous = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else []
    cached = {(item.get("shot"), item.get("source_url"), item.get("license")): item
              for item in previous if isinstance(item, dict)}
    for shot in shots:
        url = str(shot.get("asset_url", "")).strip().rstrip(".,;)")
        if not url:
            continue
        url = url.replace(r"\_", "_")
        m_gs = re.match(r"^https?://(?:www\.)?google\.com/search\?[^#]*\bq=(https?://.+)$", url, re.I)
        if m_gs:
            url = urllib.parse.unquote(m_gs.group(1)).split("&", 1)[0].replace(r"\_", "_")
        wm_info = _fetch_wikimedia_info(url) if "wikimedia.org" in url else {}
        if "wikimedia.org/wikipedia/commons/" in url and wm_info.get("thumburl"):
            url = wm_info["thumburl"]
        license_name = str(wm_info.get("license_terms") or shot.get("asset_license") or "").strip()
        if not license_name:
            raise ValueError(f"{shot['id']}: ASSET LICENSE is required for linked documentary imagery")
        source_url = url
        prior = cached.get((shot["id"], source_url, license_name)) or cached.get((shot["id"], source_url, str(shot.get("asset_license") or "").strip()))
        prior_path = (folder / str(prior.get("path", ""))).resolve() if prior else None
        if (prior_path and prior_path.is_relative_to(folder.resolve()) and prior_path.is_file()
                and hashlib.sha256(prior_path.read_bytes()).hexdigest() == prior.get("sha256")):
            payload = prior_path.read_bytes()
            url = str(prior["image_url"])
            kind = {".jpg": "image/jpeg", ".png": "image/png",
                    ".webp": "image/webp"}.get(prior_path.suffix.lower(), "")
        else:
            payload, kind = _fetch(url, 20_000_000)
            if kind in {"text/html", "application/xhtml+xml"}:
                parser = _PreviewImageParser()
                parser.feed(payload.decode("utf-8", errors="replace"))
                if not parser.image_url:
                    raise FileNotFoundError(f"{shot['id']}: article has no og:image; supply a direct IMAGE URL")
                url = urllib.parse.urljoin(source_url, html.unescape(parser.image_url))
                payload, kind = _fetch(url, 20_000_000)
        if kind not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError(f"{shot['id']}: unsupported linked image type {kind or 'unknown'}")
        suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[kind]
        target = folder / "assets" / "script_links" / f"{shot['id']}{suffix}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        with Image.open(target) as image:
            image.verify()
        with Image.open(target) as image:
            width, height = image.size
        if min(width, height) < 320 or max(width, height) < 480:
            target.unlink(missing_ok=True)
            raise ValueError(f"{shot['id']}: linked image {width}x{height} is below 320px short / 480px long edge")
        digest = hashlib.sha256(payload).hexdigest()
        relative = target.relative_to(folder).as_posix()
        fallback_info = {} if wm_info else _infer_press_provenance(source_url, shot, license_name)
        meta_info = wm_info or fallback_info
        origin_page = str(meta_info.get("origin_page") or (prior or {}).get("origin_page") or "").strip()
        real_location = str(meta_info.get("real_location") or (prior or {}).get("real_location") or "").strip()
        capture_date = str(meta_info.get("capture_date") or (prior or {}).get("capture_date") or "").strip()
        rights_holder = str(meta_info.get("rights_holder") or (prior or {}).get("rights_holder") or "").strip()
        license_terms = str(meta_info.get("license_terms") or (prior or {}).get("license_terms") or "").strip()
        attribution = str(meta_info.get("attribution") or (prior or {}).get("attribution") or "").strip()
        shot_credit = str(attribution or rights_holder or shot.get("asset_credit") or "Wikimedia Commons")
        overlay = {"type": "reference_photo", "path": relative,
                   "source_url": source_url, "image_url": url,
                   "license": license_name, "credit": shot_credit,
                   "sha256": digest, "caption": shot.get("asset_caption", ""),
                   "presentation": "side_card", "delay": .10, "reveal": .20,
                   "end": .88, "width": .83, "height": .37}
        shot["overlays"].append(overlay)
        records.append({
            "shot": shot["id"],
            "source_url": source_url,
            "image_url": url,
            "path": relative,
            "sha256": digest,
            "width": width,
            "height": height,
            "license": license_name,
            "credit": shot_credit,
            "origin_page": origin_page,
            "real_location": real_location,
            "capture_date": capture_date,
            "rights_holder": rights_holder,
            "license_terms": license_terms,
            "attribution": attribution,
            "scheduled_overlay": "reference_photo",
            "relevance": relevance_by_hash.get(digest),
        })
    if records:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        links_dir = folder / "assets" / "script_links"
        links_dir.mkdir(parents=True, exist_ok=True)
        (links_dir / "source.json").write_text(
            json.dumps({
                "provider": "script_link_assets",
                "files": [
                    {
                        "path": Path(r["path"]).name,
                        "source_url": r["source_url"],
                        "image_url": r["image_url"],
                        "license": r["license"],
                        "credit": r["credit"],
                        "origin_page": r["origin_page"],
                        "real_location": r["real_location"],
                        "capture_date": r["capture_date"],
                        "rights_holder": r["rights_holder"],
                        "license_terms": r["license_terms"],
                        "attribution": r["attribution"],
                        "sha256": r["sha256"],
                        "relevance": r.get("relevance"),
                    }
                    for r in records
                ],
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return records
