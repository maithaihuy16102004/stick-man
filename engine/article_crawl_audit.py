"""Strict legal-first article crawl QC audit for research bundles carrying CRAWL_MANIFEST.

Never bypasses paywalls, CAPTCHAs, or bot challenges, and never downloads
unlicensed press photos into render assets when rights are pending or unclear.
Instead records factual verification metadata in ``assets/crawled/article_crawl_qc.json``
plus schema-valid provenance in ``assets/crawled/source.json``.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


USER_AGENT = "VEBAY-Research-Audit/1.0 (+https://github.com/maithaihuy16102004/stick-man)"
_OG_TITLE_RE = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', re.I)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_OG_IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.I)
_OPEN_LICENSE_RE = re.compile(r"\b(?:CC0|CC[\s-]BY(?:[\s-]SA)?\s*[234]\.0|Public\s+Domain)\b", re.I)


def _fetch_article_meta(url: str, timeout_s: float = 12.0) -> dict[str, Any]:
    if not url.startswith(("http://", "https://")):
        return {"url": url, "status": "INVALID_URL"}
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            status_code = int(getattr(resp, "status", 200) or 200)
            body = resp.read(256_000).decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return {
            "url": url,
            "status": "FETCH_UNAVAILABLE",
            "error": f"{type(exc).__name__}: {exc}",
        }

    m_title = _OG_TITLE_RE.search(body) or _TITLE_RE.search(body)
    m_img = _OG_IMAGE_RE.search(body)
    m_lic = _OPEN_LICENSE_RE.search(body)
    return {
        "url": url,
        "http_status": status_code,
        "status": "FETCHED_PAGE_METADATA",
        "page_title": html.unescape(m_title.group(1)).strip() if m_title else "",
        "og_image_url": html.unescape(m_img.group(1)).strip() if m_img else "",
        "open_commercial_license_detected": bool(m_lic),
        "detected_license_token": m_lic.group(0) if m_lic else "",
    }


def run_article_crawl_qc(folder: Path, crawl_policy: dict[str, Any]) -> dict[str, Any]:
    """Audit cited article URLs safely without downloading copyrighted press photos."""
    ep_dir = Path(folder)
    crawled_dir = ep_dir / "assets" / "crawled"
    crawled_dir.mkdir(parents=True, exist_ok=True)

    article_urls = [
        str(u).strip()
        for u in (crawl_policy.get("article_urls") or [])
        if str(u).strip().startswith(("http://", "https://"))
    ]
    rights_status = str(crawl_policy.get("rights_status") or "RIGHTS_PENDING")
    allow_wiki = bool(crawl_policy.get("allow_wikimedia_fallback", True))

    url_audits: list[dict[str, Any]] = []
    for url in article_urls:
        meta = _fetch_article_meta(url)
        if rights_status == "RIGHTS_PENDING" or not meta.get("open_commercial_license_detected"):
            meta["image_reuse_decision"] = "RIGHTS_PENDING_EXCLUDED_FROM_RENDER"
        else:
            meta["image_reuse_decision"] = "OPEN_LICENSE_DECLARED"
        url_audits.append(meta)

    payload = {
        "schema": "vebay.article-crawl-qc.v1",
        "rights_status": rights_status,
        "allow_wikimedia_fallback": allow_wiki,
        "articles": url_audits,
        "note": (
            "Press/article images remain RIGHTS_PENDING unless explicit commercial open license "
            "is verified; excluded from final render in favor of procedural vector charts/badges."
        ),
    }
    qc_path = crawled_dir / "article_crawl_qc.json"
    qc_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    qc_path.write_bytes(qc_bytes)
    qc_sha = hashlib.sha256(qc_bytes).hexdigest()

    # Bind inside assets/crawled/source.json cleanly without disturbing cached geosearch files
    source_path = crawled_dir / "source.json"
    files_list: list[dict[str, Any]] = []
    if source_path.is_file():
        try:
            existing_src = json.loads(source_path.read_text(encoding="utf-8"))
            files_list = [
                f for f in (existing_src.get("files") or [])
                if isinstance(f, dict) and f.get("path") != qc_path.name
            ]
        except (OSError, ValueError):
            files_list = []

    first_url = article_urls[0] if article_urls else "https://www.abc.net.au/news"
    files_list.append({
        "path": qc_path.name,
        "sha256": qc_sha,
        "source_url": first_url,
        "license": "Audit metadata only (article images excluded: RIGHTS_PENDING)",
    })
    src_payload = {
        "schema": "vebay.asset-source.v1",
        "provider": "article_crawl_qc",
        "license": "Audit metadata only",
        "url": first_url,
        "files": files_list,
    }
    source_path.write_text(json.dumps(src_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload
