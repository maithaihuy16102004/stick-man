"""Crawl the explicitly authorized VEBAY media source collections.

Scope is finite and reproducible: the two registered Myinstants locale index
pages and every paginated Memekoo collection registered below. The report
states this scope; it never claims to mirror the whole public internet.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import ipaddress
import json
import mimetypes
import os
import re
import socket
import tempfile
import time
import sys
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.media_warehouse import import_asset, initialize, list_items
REPORTS = ROOT / "reports"
AUTHORIZATION = "User asserted explicit crawl/use permission on 2026-12-01"
LICENSE_NAME = "User-authorized source crawl/use (asserted 2026-12-01)"
UA = "VEBAY-Authorized-Media-Crawler/1.0 (+local production archive)"
MAX_BYTES = 24 * 1024 * 1024

MYINSTANTS = (
    ("myinstants_vn", "https://www.myinstants.com/en/index/vn/"),
    ("myinstants_us", "https://www.myinstants.com/en/index/us/"),
)
MEMEKOO = (
    ("memekoo_generators", "https://vn.memekoo.com/meme-generators"),
    ("memekoo_resources", "https://vn.memekoo.com/resources"),
    ("memekoo_gif_makers", "https://vn.memekoo.com/gif-makers"),
)


def _labels(title: str, media_type: str) -> tuple[str, list[str], list[str]]:
    text = title.casefold()
    rules = {
        "impact": ("boom", "impact", "hit", "punch", "explosion", "crash", "đấm", "nổ"),
        "surprise": ("wow", "shock", "surprise", "huh", "what", "bất ngờ", "ngạc nhiên"),
        "comedy": ("laugh", "funny", "fart", "bruh", "comic", "cười", "hài", "meme"),
        "awkward": ("awkward", "cricket", "silence", "quê", "khó xử"),
        "error": ("error", "fail", "buzzer", "wrong", "lỗi", "thất bại"),
        "notification": ("ding", "bell", "alarm", "ring", "notification", "chuông"),
        "movement": ("whoosh", "swoosh", "swish", "speed", "run", "transition", "chuyển"),
        "reveal": ("reveal", "dramatic", "suspense", "riser", "tiết lộ", "kịch tính"),
        "reaction": ("reaction", "scream", "cry", "cat", "mèo", "khóc", "hét"),
        "naval": ("ocean", "sea", "ship", "wave", "naval", "biển", "tàu"),
        "communications": ("radio", "telegraph", "morse", "wireless", "điện báo"),
    }
    matches = [name for name, words in rules.items() if any(word in text for word in words)]
    if not matches:
        matches = ["general"]
    category = matches[0]
    return category, matches, [f"{media_type}:{name}" for name in matches]


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


_BLOCKED_NETS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("::/96"),
    ipaddress.ip_network("::ffff:0:0/96"),
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("64:ff9b:1::/48"),
    ipaddress.ip_network("100::/64"),
    ipaddress.ip_network("2001::/32"),
    ipaddress.ip_network("2001:2::/48"),
    ipaddress.ip_network("2001:db8::/32"),
    ipaddress.ip_network("2002::/16"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("fec0::/10"),
    ipaddress.ip_network("ff00::/8"),
)


def _is_public_ip_obj(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return _is_public_ip_obj(ip.ipv4_mapped)
        if ip.sixtofour is not None and not _is_public_ip_obj(ip.sixtofour):
            return False
    if any(ip in net for net in _BLOCKED_NETS if ip.version == net.version):
        return False
    return bool(
        ip.is_global
        and not ip.is_multicast
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _resolve_host_ips(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos if info and len(info) >= 5 and info[4]]


def _validate_public_http_url(url: str) -> None:
    parsed = urlparse(url)
    scheme = parsed.scheme.casefold()
    if scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"disallowed URL scheme or missing host: {url}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"credentials in URL are disallowed: {url}")
    host = parsed.hostname.rstrip(".").casefold()
    if not host or host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"disallowed local host in URL: {url}")
    try:
        ip = ipaddress.ip_address(host.split("%", 1)[0])
        if not _is_public_ip_obj(ip):
            raise ValueError(f"disallowed non-public IP literal in URL: {url}")
        return
    except ValueError as exc:
        if "disallowed non-public IP literal" in str(exc):
            raise
    try:
        packed = socket.inet_aton(host)
    except OSError:
        packed = None
    if packed is not None:
        ipv4 = ipaddress.IPv4Address(packed)
        if not _is_public_ip_obj(ipv4):
            raise ValueError(f"disallowed non-public IPv4 form in URL: {url}")
        return
    port = parsed.port or (443 if scheme == "https" else 80)
    try:
        ips = _resolve_host_ips(host, port)
    except OSError as exc:
        raise ValueError(f"hostname resolution failed for URL: {url}") from exc
    if not ips:
        raise ValueError(f"hostname returned no IPs for URL: {url}")
    for addr in ips:
        clean = addr.split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(clean)
        except ValueError as exc:
            raise ValueError(f"invalid resolved IP in URL: {url}") from exc
        if not _is_public_ip_obj(resolved_ip):
            raise ValueError(f"disallowed resolved non-public IP {clean} in URL: {url}")


def _get(session: requests.Session, url: str, *, binary: bool = False) -> requests.Response:
    _validate_public_http_url(url)
    error = None
    for attempt in range(4):
        current_url = url
        hops = 0
        while True:
            response = None
            try:
                _validate_public_http_url(current_url)
                response = session.get(current_url, timeout=18, stream=binary, allow_redirects=False)
                _validate_public_http_url(getattr(response, "url", None) or current_url)
                status_code = int(getattr(response, "status_code", 0) or 0)
                location = response.headers.get("location") if hasattr(response, "headers") else None
                if status_code in {301, 302, 303, 307, 308} and location:
                    next_url = urljoin(current_url, location)
                    response.close()
                    response = None
                    hops += 1
                    if hops > 5:
                        raise ValueError(f"too many redirects for URL: {url}")
                    _validate_public_http_url(next_url)
                    current_url = next_url
                    continue
                response.raise_for_status()
                if not binary:
                    _ = getattr(response, "content", None)
                    response.close()
                return response
            except ValueError:
                if response is not None:
                    response.close()
                raise
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else getattr(response, "status_code", 0)
                if response is not None:
                    response.close()
                if 400 <= status < 500:
                    raise RuntimeError(f"request rejected: {current_url}: HTTP {status}") from exc
                error = exc
                time.sleep(.7 * (attempt + 1))
                break
            except requests.RequestException as exc:
                if response is not None:
                    response.close()
                error = exc
                time.sleep(.7 * (attempt + 1))
                break
            except BaseException:
                if response is not None:
                    response.close()
                raise
    raise RuntimeError(f"request failed after retries: {url}: {error}")


class _HtmlIndex(HTMLParser):
    """Minimal stdlib HTML extractor for <a> and <img> tags without external dependencies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[tuple[str, str]] = []
        self.images: list[tuple[str, str, str]] = []
        self._a_stack: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.casefold()
        attr_map = {k.casefold(): (v or "") for k, v in attrs if k}
        if tag == "a":
            self._a_stack.append((attr_map.get("href", ""), []))
        elif tag == "img":
            src = attr_map.get("src", "")
            if src:
                parent_href = next((href for href, _ in reversed(self._a_stack) if href), "")
                self.images.append((src, attr_map.get("alt", ""), parent_href))

    def handle_data(self, data: str) -> None:
        if self._a_stack and data:
            self._a_stack[-1][1].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() == "a" and self._a_stack:
            href, parts = self._a_stack.pop()
            if href:
                text = " ".join(" ".join(parts).split())
                self.anchors.append((href, text))

    def flush(self) -> None:
        while self._a_stack:
            href, parts = self._a_stack.pop()
            if href:
                text = " ".join(" ".join(parts).split())
                self.anchors.append((href, text))


def _parse_html(text: str) -> _HtmlIndex:
    parser = _HtmlIndex()
    parser.feed(text)
    parser.close()
    parser.flush()
    return parser


def _max_page(parsed: _HtmlIndex, base_path: str) -> int:
    values = [1]
    for href, _text in parsed.anchors:
        if base_path in href:
            match = re.search(r"[?&]page=(\d+)", href)
            if match:
                values.append(int(match.group(1)))
    return max(values)


def _discover_myinstants(session: requests.Session) -> list[dict]:
    found: dict[str, dict] = {}
    for source_id, url in MYINSTANTS:
        parsed = _parse_html(_get(session, url).text)
        for href, text in parsed.anchors:
            if "/instant/" not in href:
                continue
            detail = urljoin(url, href)
            title = text or detail.rstrip("/").rsplit("/", 1)[-1]
            found.setdefault(detail, {"source_id": source_id, "detail_url": detail, "title": title})
    records = []
    for index, row in enumerate(found.values(), 1):
        parsed = _parse_html(_get(session, row["detail_url"]).text)
        download = next((urljoin(row["detail_url"], href) for href, _text in parsed.anchors
                         if ".mp3" in href.casefold()), "")
        if download:
            records.append({**row, "media_type": "sfx", "asset_url": download})
        if index % 20 == 0:
            print(f"DISCOVERY_MYINSTANTS {index}/{len(found)}", flush=True)
        time.sleep(.08)
    return records


def _full_memekoo_url(url: str) -> str:
    return (url.replace("user-resource-thumbnail/", "user-resource/")
               .replace("user-maker-thumbnail/", "user-maker/"))


def _discover_memekoo(session: requests.Session) -> list[dict]:
    found: dict[str, dict] = {}
    for source_id, base in MEMEKOO:
        first = _parse_html(_get(session, base).text)
        pages = _max_page(first, urlparse(base).path)
        for page in range(1, pages + 1):
            url = base if page == 1 else f"{base}?page={page}"
            parsed = first if page == 1 else _parse_html(_get(session, url).text)
            for src, alt, parent_href in parsed.images:
                if "memeprod." not in src or not any(token in src for token in
                        ("user-resource", "user-maker", "user-template")):
                    continue
                title = alt.strip() or Path(urlparse(src).path).stem
                detail = urljoin(url, parent_href) if parent_href else url
                full = _full_memekoo_url(src)
                found.setdefault(full, {"source_id": source_id, "detail_url": detail,
                                        "title": title, "media_type": "meme", "asset_url": full,
                                        "fallback_asset_url": src})
            print(f"DISCOVERY_MEMEKOO {source_id} {page}/{pages} total={len(found)}", flush=True)
            time.sleep(.08)
    return list(found.values())


def _suffix(response: requests.Response, url: str) -> str:
    suffix = Path(urlparse(response.url).path).suffix.casefold()
    allowed = {".wav", ".mp3", ".ogg", ".flac", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
    if suffix in allowed:
        return suffix
    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip()
    guessed = mimetypes.guess_extension(content_type) or ""
    return ".jpg" if guessed == ".jpe" else guessed


def _download_import(
    session: requests.Session,
    row: dict,
    temp: Path,
    known_sha256: set[str] | None = None,
) -> tuple[str, dict | None]:
    try:
        response = _get(session, row["asset_url"], binary=True)
    except RuntimeError:
        fallback = row.get("fallback_asset_url")
        if not fallback or fallback == row["asset_url"]:
            raise
        response = _get(session, fallback, binary=True)
    target: Path | None = None
    try:
        length = int(response.headers.get("content-length", "0") or 0)
        if length > MAX_BYTES:
            raise ValueError(f"file exceeds {MAX_BYTES} bytes")
        suffix = _suffix(response, row["asset_url"])
        if not suffix:
            raise ValueError(f"unsupported content type: {response.headers.get('content-type')}")
        target = temp / f"{hashlib.sha256(row['asset_url'].encode()).hexdigest()[:20]}{suffix}"
        size = 0
        with target.open("wb") as sink:
            for chunk in response.iter_content(64 * 1024):
                if not chunk:
                    continue
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError(f"stream exceeds {MAX_BYTES} bytes")
                sink.write(chunk)
        if size < 128:
            raise ValueError("downloaded payload is too small")
    except BaseException:
        if target is not None:
            target.unlink(missing_ok=True)
        raise
    finally:
        response.close()
    assert target is not None
    category, tags, labels = _labels(row["title"], row["media_type"])
    before = known_sha256 if known_sha256 is not None else {item["sha256"] for item in list_items()}
    item = import_asset(target, title=row["title"], media_type=row["media_type"],
                        category=category, tags=[*tags, row["source_id"]], labels=labels,
                        rights_status="CLEARED", source_url=row["detail_url"],
                        license_name=LICENSE_NAME, creator=row["source_id"])
    seen = item["sha256"] in before
    if known_sha256 is not None:
        known_sha256.add(item["sha256"])
    return ("deduplicated" if seen else "imported"), item


def _write_reports(stats: dict, failures: list[dict]) -> tuple[Path, Path, Path]:
    REPORTS.mkdir(parents=True, exist_ok=True)
    items = sorted(list_items(), key=lambda x: (x["media_type"], x["category"], x["title"].casefold()))
    stats = dict(stats)
    authorized = [item for item in items if item.get("license_name") == LICENSE_NAME]
    stats.update({
        "catalog_total": len(items),
        "authorized_unique_assets": len(authorized),
        "authorized_sfx": sum(item["media_type"] == "sfx" for item in authorized),
        "authorized_memes": sum(item["media_type"] == "meme" for item in authorized),
    })
    stamp = "2026-12-01"
    json_path = REPORTS / f"media_warehouse_crawl_{stamp}.json"
    csv_path = REPORTS / f"media_warehouse_crawl_{stamp}.csv"
    md_path = REPORTS / f"media_warehouse_crawl_{stamp}.md"
    payload = {"schema": "vebay.media-crawl-report.v1", "generated_at": datetime.now(timezone.utc).isoformat(),
               "authorization_basis": AUTHORIZATION,
               "scope": "All assets reachable at run time from the two registered Myinstants locale indexes and all pagination of the three registered Memekoo collections.",
               "stats": stats, "failures": failures, "items": items}
    _atomic_write_bytes(json_path, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
    fields = ["id", "title", "media_type", "category", "tags", "labels", "rights_status",
              "source_url", "license_name", "creator", "sha256", "size", "relative_path"]
    csv_buf = io.StringIO()
    writer = csv.DictWriter(csv_buf, fieldnames=fields, lineterminator="\r\n")
    writer.writeheader()
    for item in items:
        writer.writerow({key: "; ".join(item.get(key, [])) if isinstance(item.get(key), list)
                         else item.get(key, "") for key in fields})
    _atomic_write_bytes(csv_path, csv_buf.getvalue().encode("utf-8-sig"))
    by_type = Counter(item["media_type"] for item in items)
    by_rights = Counter(item["rights_status"] for item in items)
    lines = ["# Báo cáo kho SFX & meme VEBAY", "", f"- Thời điểm: {payload['generated_at']}",
             f"- Cơ sở quyền: **{AUTHORIZATION}**", f"- Phạm vi: {payload['scope']}",
             f"- Tổng catalog: **{len(items)}** ({dict(by_type)})", f"- Trạng thái quyền: {dict(by_rights)}", "",
             "## Kết quả crawl", "", "```json", json.dumps(stats, ensure_ascii=False, indent=2), "```", "",
             f"- Lỗi tải: {len(failures)} (chi tiết trong file JSON)", "", "## Danh mục", "",
             "| ID | Loại | Nhãn | Tiêu đề | Quyền | Nguồn | SHA256 |", "|---|---|---|---|---|---|---|"]
    for item in items:
        title = item["title"].replace("|", "\\|")
        labels = ", ".join(item.get("labels", [])).replace("|", "\\|")
        source = item.get("source_url") or "local"
        lines.append(f"| {item['id']} | {item['media_type']} | {labels} | {title} | {item['rights_status']} | {source} | {item['sha256'][:12]} |")
    _atomic_write_bytes(md_path, ("\n".join(lines) + "\n").encode("utf-8"))
    return json_path, csv_path, md_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-myinstants", action="store_true")
    parser.add_argument("--skip-memekoo", action="store_true")
    parser.add_argument("--retry-failures", type=Path,
                        help="Retry only asset URLs listed in a previous JSON report")
    args = parser.parse_args()
    initialize()
    known_sha256 = {item["sha256"] for item in list_items()}
    rows = []
    stats = Counter()
    failures = []
    with requests.Session() as session:
        session.headers.update({"User-Agent": UA, "Accept": "*/*"})
        if not args.skip_myinstants:
            rows.extend(_discover_myinstants(session))
        if not args.skip_memekoo:
            rows.extend(_discover_memekoo(session))
        all_unique = {row["asset_url"]: row for row in rows}
        unique = all_unique
        if args.retry_failures:
            previous = json.loads(args.retry_failures.read_text(encoding="utf-8"))
            retry_urls = {row["asset_url"] for row in previous.get("failures", [])}
            unique = {url: row for url, row in all_unique.items() if url in retry_urls}
        stats.update(discovered=len(all_unique), selected=len(unique))
        with tempfile.TemporaryDirectory(prefix="vebay-authorized-media-") as directory:
            temp = Path(directory)
            for index, row in enumerate(unique.values(), 1):
                try:
                    state, _ = _download_import(session, row, temp, known_sha256=known_sha256)
                    stats[state] += 1
                except Exception as exc:
                    stats["failed"] += 1
                    failures.append({"source_url": row["detail_url"], "asset_url": row["asset_url"], "error": str(exc)})
                if index % 25 == 0 or index == len(unique):
                    print(f"IMPORT_MEDIA {index}/{len(unique)} imported={stats['imported']} deduped={stats['deduplicated']} failed={stats['failed']}", flush=True)
    paths = _write_reports(dict(stats), failures)
    print(json.dumps({"reports": [str(p) for p in paths], "stats": dict(stats)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
