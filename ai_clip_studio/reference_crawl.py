"""Reference-image crawl for pop-up visuals (general system).

When a script mentions a real place, thing or object, Gemini decides
whether the moment earns a visual reference pop-up; this module
fetches the image. Providers are LICENSED-FIRST:

1. Wikimedia Commons API (no key; license + author in metadata).
2. Openverse API (CC-licensed aggregation; no key for basic use).

Every fetched asset records its source URL, page URL, license,
author, provider and sha256 in the cache manifest, so a human can
review rights before publish. No image is ever silently
substituted: a failed fetch returns no asset, and the caller
renders without the pop-up -- never a wrong image.

Stdlib only (urllib), matching the rest of the tree. Network
failures, bad payloads and undersized images all degrade to
``None``; a crawl problem must never fail a render job.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .constraint_specs import (
    forbidden_image_bans,
    title_matches_ban,
)
from .meme_crawl_policy import (
    CRAWL_MIN_HEIGHT_PX,
    license_allows_commercial,
    meets_quality_floor,
)

USER_AGENT = (
    "AIClipStudio/1.0 (reference pop-up fetcher; "
    "https://github.com/maithaihuy16102004/stick-man)"
)

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
OPENVERSE_AUDIO_API = "https://api.openverse.org/v1/audio/"

# Openverse audio: CC-licensed recordings only (same commercial-use
# allowlist as images — NC/ND rejected by license_allows_commercial).
# A cue must be short enough to sit on one visual event; anything
# longer is a bed candidate, not a cue, and is rejected here.
AUDIO_CUE_MAX_SECONDS = 30.0
AUDIO_CUE_MIN_SECONDS = 0.2

# A pop-up card renders at ~640px wide; anything below 800px source
# width upscales visibly soft. The height floor rejects thin
# panorama strips that would render as a sliver in the card.
# Both floors come from the standing meme/crawl policy.
MIN_WIDTH_PX = 800
MIN_HEIGHT_PX = CRAWL_MIN_HEIGHT_PX
DEFAULT_TIMEOUT_S = 20.0

# Words too generic to prove a candidate image is about the named
# place/thing: articles, prepositions, and media words ("map",
# "photo") that any unrelated image title can share. The relevance
# gate drops these before comparing title tokens against the
# query + trigger tokens.
_STOPWORDS = frozenset("""
the a an of in on at and or for to from with by near old new
map maps photo photos photograph photographs image images picture
pictures view views illustration illustrations drawing drawings
file
cua va o tai tren duoi mot cai cac nhung la de cho voi tu den
khi nhu ve theo trong
""".split())


def _fold_diacritics(text: str) -> str:
    """Strip combining marks (NFD): "quả" -> "qua", "café" -> "cafe"."""
    decomposed = unicodedata.normalize("NFD", text or "")
    return "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _content_tokens(text: str) -> set[str]:
    """Diacritics-stripped lowercase word tokens, stopwords dropped."""
    stripped = _fold_diacritics(text)
    words = re.findall(r"[a-z0-9]+", stripped.lower())
    return {w for w in words if w not in _STOPWORDS}


def _content_tokens_exact(text: str) -> set[str]:
    """Word tokens preserving diacritics (exact orthography).

    Unlike :func:`_content_tokens`, "quả" and "qua" stay distinct
    words here. A token is dropped when its exact form OR its
    folded form is a stopword, so stopword filtering stays
    consistent across regimes ("của" is as generic as "cua").
    """
    words = re.findall(r"[^\W_]+", (text or "").lower(),
                       flags=re.UNICODE)
    return {w for w in words
            if w not in _STOPWORDS
            and _fold_diacritics(w) not in _STOPWORDS}


def _has_diacritics(text: str) -> bool:
    """True when the text carries non-ASCII letters (diacritics).

    Such a title was written in an orthography that distinguishes
    words folding erases ("quả" vs "qua"), so folded evidence
    about it is lossy and needs to be stronger (see
    :func:`title_is_relevant`).
    """
    return any(ord(ch) > 127 and ch.isalpha() for ch in (text or ""))


def _gate_rule(shared_query: set, shared_trigger: set,
               query_tokens: set, trigger_tokens: set,
               min_shared: int) -> bool:
    """The count rule: ``min_shared`` shared tokens with the query
    or the trigger, or a single shared token when it IS the whole
    (single-token) query or trigger."""
    if len(shared_query) >= min_shared:
        return True
    if len(shared_trigger) >= min_shared:
        return True
    if len(query_tokens) == 1 and shared_query:
        return True
    if len(trigger_tokens) == 1 and shared_trigger:
        return True
    return False


def title_is_relevant(title: str, query: str, trigger: str) -> bool:
    """True when a candidate title shares real evidence with the
    query or the spoken trigger.

    One shared token is evidence ONLY when it is the whole query
    or the whole trigger (a single-token name like "Munich").
    Otherwise at least TWO shared content tokens are required:
    job req_9e34a777e4a2 passed a 19th-century "North American
    Indians ... eight years of travel" illustration for the query
    "Five hundred years stone mountain" on the single generic
    token "years" -- a wrong photo in the opening shot. The
    trigger carries the evidence the query may lack: the spoken
    words "núi Ngũ Hành" match a title naming "Ngu Hanh Son"
    where the English query "Marble Mountains Vietnam" shares
    nothing. Conversely a title sharing nothing with either
    ("1795 D'Anville Wall Map of South America" for "Hoa Quả
    Sơn" / "Flower Fruit Mountain legend") is an unrelated
    image and must never become the card.

    Diacritic-aware matching (job req_e8bfb7fea8e7): folding
    merges DISTINCT short words -- "Hoa khổ qua" (bitter-melon
    flowers) passed for "Hoa Quả Sơn" because "quả" folds to
    "qua", sharing "hoa"+"qua" with the trigger. When the title
    itself preserves diacritics, its orthography distinguishes
    those words, so a two-token folded match of only short
    words is collision-prone and insufficient: the title must
    then match EXACTLY (diacritics preserved), or share THREE
    folded tokens, or share a folded token of 4+ letters
    (collisions concentrate in 1-3 letter words; "café" still
    matches "cafe"). An ASCII title (no diacritics to consult)
    keeps the plain two-token folded rule.
    """
    title_clean = re.sub(
        r"^file:\s*", "",
        re.sub(r"\.(jpg|jpeg|png|webp|svg|tif|tiff)$", "",
               (title or "").strip(), flags=re.I), flags=re.I)
    f_title = _content_tokens(title_clean)
    f_query = _content_tokens(query)
    f_trigger = _content_tokens(trigger)
    f_shared_q = f_title & f_query
    f_shared_t = f_title & f_trigger
    folded_ok = _gate_rule(f_shared_q, f_shared_t,
                           f_query, f_trigger, 2)
    if folded_ok and not _has_diacritics(title_clean):
        return True
    if folded_ok and _has_diacritics(title_clean):
        # Strong folded evidence survives the lossy comparison:
        # three shared tokens, or a long shared token.
        if len(f_shared_q) >= 3 or len(f_shared_t) >= 3:
            return True
        if any(len(t) >= 4 for t in f_shared_q | f_shared_t):
            return True
    # Exact-orthography comparison: diacritics preserved, so
    # "quả" never matches "qua" here.
    e_title = _content_tokens_exact(title_clean)
    e_query = _content_tokens_exact(query)
    e_trigger = _content_tokens_exact(trigger)
    return _gate_rule(e_title & e_query, e_title & e_trigger,
                      e_query, e_trigger, 2)


def _get_json(url: str, timeout: float):
    # Openverse/Commons occasionally abort a chunked response mid-read
    # (http.client.IncompleteRead). Retry transient transport failures;
    # a genuine 4xx/5xx or bad payload still fails fast after retries.
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError,
                http.client.IncompleteRead, http.client.RemoteDisconnected) as exc:
            last_error = exc
            time.sleep(1.0 * (attempt + 1))
    raise last_error  # type: ignore[misc]


def _strip_html(text: str) -> str:
    """Plain text from a metadata HTML fragment (Commons authors)."""
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _candidates_commons(payload: dict) -> list[dict]:
    """Normalize a Commons generator=search response to candidates."""
    out = []
    pages = (payload.get("query") or {}).get("pages") or {}
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        license_name = ((meta.get("LicenseShortName") or {}).get("value")
                        or "unknown")
        artist = _strip_html(
            (meta.get("Artist") or {}).get("value") or "")
        # Prefer the thumbnail URL (iiurlwidth): originals can be
        # 20+ MB, while a pop-up card renders at ~640px wide. The
        # thumbnail keeps the same image, license and page.
        image_url = info.get("thumburl") or info.get("url", "")
        width = int(info.get("thumbwidth") or info.get("width") or 0)
        height = int(info.get("thumbheight") or info.get("height") or 0)
        out.append({
            "provider": "commons",
            "title": page.get("title", ""),
            "image_url": image_url,
            "page_url": info.get("descriptionurl", ""),
            "width": width,
            "height": height,
            "license": license_name,
            "author": artist,
        })
    return out


def search_commons(query: str, limit: int = 8,
                   timeout: float = DEFAULT_TIMEOUT_S) -> list[dict]:
    """Search Wikimedia Commons for file pages matching ``query``."""
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": "filetype:bitmap {}".format(query),
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": "1600",
        "format": "json",
    }
    url = COMMONS_API + "?" + urllib.parse.urlencode(params)
    return _candidates_commons(_get_json(url, timeout))


def _candidates_openverse(payload: dict) -> list[dict]:
    out = []
    for item in payload.get("results") or []:
        out.append({
            "provider": "openverse",
            "title": item.get("title") or "",
            "image_url": item.get("url") or "",
            "page_url": item.get("foreign_landing_url") or "",
            "width": int(item.get("width") or 0),
            "height": int(item.get("height") or 0),
            "license": item.get("license") or "unknown",
            "author": item.get("creator") or "",
        })
    return out


def search_openverse(query: str, limit: int = 8,
                     timeout: float = DEFAULT_TIMEOUT_S) -> list[dict]:
    """Search Openverse (CC-licensed images) for ``query``."""
    params = {
        "q": query,
        "page_size": str(limit),
        "license_type": "commercial",
        "filter_dead": "false",
    }
    url = OPENVERSE_API + "?" + urllib.parse.urlencode(params)
    return _candidates_openverse(_get_json(url, timeout))


def _candidates_openverse_audio(payload: dict) -> list[dict]:
    out = []
    for item in payload.get("results") or []:
        out.append({
            "provider": "openverse_audio",
            "title": item.get("title") or "",
            "audio_url": item.get("url") or "",
            "page_url": item.get("foreign_landing_url") or "",
            "duration": float(item.get("duration") or 0) / 1000.0,  # API returns ms
            "license": item.get("license") or "unknown",
            "author": item.get("creator") or "",
        })
    return out


def search_openverse_audio(query: str, limit: int = 4,
                           timeout: float = DEFAULT_TIMEOUT_S) -> list[dict]:
    """Search Openverse audio (CC-licensed recordings) for ``query``.

    Same license regime as images: ``license_type=commercial`` on the
    request plus the :func:`license_allows_commercial` gate on every
    candidate before download. No key is needed for basic use. The
    default page size is kept small (4): the VM egress path truncates
    larger chunked responses from this endpoint, and the retry in
    :func:`_get_json` covers the remaining flakes.
    """
    params = {
        "q": query,
        "page_size": str(limit),
        "license_type": "commercial",
        "filter_dead": "false",
    }
    url = OPENVERSE_AUDIO_API + "?" + urllib.parse.urlencode(params)
    return _candidates_openverse_audio(_get_json(url, timeout))


def _download_audio(url: str, dest: Path, timeout: float) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = (resp.headers.get("Content-Type") or "")
            if "audio" not in content_type and "octet-stream" not in content_type:
                return False
            data = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    if len(data) < 1024 or len(data) > 20_000_000:
        return False
    dest.write_bytes(data)
    return True


def fetch_openverse_audio(query: str, cache_dir, *,
                          timeout: float = DEFAULT_TIMEOUT_S,
                          limit: int = 8) -> dict | None:
    """Fetch one licensed short audio cue for ``query`` (Openverse).

    Returns the manifest record ``{query, file, provider, title,
    audio_url, page_url, license, author, duration, sha256,
    fetched_at}`` or ``None``. Every candidate must pass the
    commercial-use license allowlist and the cue-duration window
    (0.2–30 s); NC/ND, over-long and unplayable files are skipped,
    never served. The file is a sourced recording, NOT a procedural
    substitute — when nothing passes, the caller falls back to the
    deterministic procedural kit in ``engine.original_sfx_kit``.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    try:
        candidates = search_openverse_audio(query, limit=limit, timeout=timeout)
    except Exception:
        return None
    for cand in candidates:
        if not license_allows_commercial(cand.get("license")):
            continue
        duration = float(cand.get("duration") or 0)
        if not (AUDIO_CUE_MIN_SECONDS <= duration <= AUDIO_CUE_MAX_SECONDS):
            continue
        audio_url = str(cand.get("audio_url") or "")
        if not audio_url:
            continue
        key = _query_key(query + "\n" + audio_url)
        ext = Path(urllib.parse.urlparse(audio_url).path).suffix.lower()
        if ext not in (".mp3", ".wav", ".ogg", ".flac"):
            ext = ".mp3"
        filename = f"audio_{key}{ext}"
        dest = cache / filename
        if not dest.is_file() and not _download_audio(audio_url, dest, timeout):
            continue
        record = {
            "query": query,
            "file": filename,
            "provider": cand["provider"],
            "title": cand["title"],
            "audio_url": audio_url,
            "page_url": cand["page_url"],
            "license": cand["license"],
            "author": cand["author"],
            "duration": duration,
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
        }
        manifest[f"audio:{key}"] = record
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        return record
    return None


def _has_real_alpha(path: Path) -> bool:
    """True when a PNG carries a genuine alpha channel (not opaque)."""
    try:
        from PIL import Image
    except ImportError:
        return False
    try:
        with Image.open(path) as img:
            if img.mode not in ("RGBA", "LA") and "transparency" not in img.info:
                return False
            rgba = img.convert("RGBA")
            alpha = rgba.getchannel("A")
            lo, hi = alpha.getextrema()
            return lo < 255 and hi > 0
    except Exception:
        return False


def fetch_transparent_png(query: str, cache_dir, *,
                          timeout: float = DEFAULT_TIMEOUT_S,
                          limit: int = 8) -> dict | None:
    """Fetch one transparent PNG for ``query`` (Wikimedia Commons).

    Commons has no transparency filter, so candidates are searched
    as PNG files and verified locally: the downloaded file must
    decode as a PNG with a real (partially transparent) alpha
    channel. Opaque PNGs are skipped, never relabelled transparent.
    Same license + relevance gates as photos. Returns the manifest
    record (same shape as :func:`fetch_reference`) or ``None``.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query} filemime:png",
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": "1600",
        "format": "json",
    }
    try:
        candidates = _candidates_commons(
            _get_json(COMMONS_API + "?" + urllib.parse.urlencode(params), timeout))
    except Exception:
        return None
    for cand in candidates:
        if not license_allows_commercial(cand.get("license")):
            continue
        if not cand.get("image_url"):
            continue
        key = _query_key(query + "\n" + str(cand["image_url"]))
        filename = f"transparent_{key}.png"
        dest = cache / filename
        if not dest.is_file() and not _download(cand["image_url"], dest, timeout):
            continue
        if not _valid_image(dest, MIN_WIDTH_PX, MIN_HEIGHT_PX):
            dest.unlink(missing_ok=True)
            continue
        if not _has_real_alpha(dest):
            dest.unlink(missing_ok=True)
            continue
        record = {
            "query": query,
            "file": filename,
            "provider": cand["provider"],
            "title": cand["title"],
            "image_url": cand["image_url"],
            "page_url": cand["page_url"],
            "license": cand["license"],
            "author": cand["author"],
            "width": cand["width"],
            "height": cand["height"],
            "transparent": True,
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
        }
        manifest[f"transparent:{key}"] = record
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        return record
    return None


_SEARCHERS = {
    "commons": search_commons,
    "openverse": search_openverse,
}


def _download(url: str, dest: Path, timeout: float) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = (resp.headers.get("Content-Type") or "")
            if "image" not in content_type:
                return False
            data = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    if len(data) < 1024:
        return False
    dest.write_bytes(data)
    return True


def _valid_image(path: Path, min_width: int,
                 min_height: int = MIN_HEIGHT_PX) -> bool:
    try:
        from PIL import Image
    except ImportError:
        return False
    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            return (img.width >= min_width
                    and img.height >= min_height)
    except Exception:
        return False


def _query_key(query: str) -> str:
    norm = " ".join(query.strip().lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _looks_like_map(title: str) -> bool:
    """True when a candidate title says the image is a map or
    diagram rather than a photo (English "map"/"diagram" or
    Vietnamese "bản đồ", matched on the folded title). Maps are
    deprioritized, never rejected: a map of the named place is
    relevant, but a photo reads better as a pop-up card, so a
    passing photo wins over a passing map (job req_e8bfb7fea8e7
    showed the district administration map first for Ngũ Hành
    Sơn while photos of the place exist)."""
    folded = _fold_diacritics(title or "").lower().replace("đ", "d")
    if re.search(r"\bmaps?\b", folded):
        return True
    if re.search(r"\bdiagrams?\b", folded):
        return True
    if "ban do" in folded:
        return True
    return False


def _fetch_single_query(attempt: str, gate_query: str, cache,
                        manifest: dict, manifest_path,
                        providers, min_width: int, timeout: float,
                        limit: int, gated: bool,
                        trigger: str | None,
                        min_height: int = MIN_HEIGHT_PX,
                        forbidden_bans=()) -> dict | None:
    """One crawl attempt for ``attempt`` (one query variant).

    The cache key and the record's ``query`` field use the
    attempt text (honest provenance of what was searched), but
    the relevance gate ALWAYS uses ``gate_query`` -- the
    decision's primary query -- plus the trigger: a variant's
    generic suffixes ("film still", "movie scene") must never
    count as relevance evidence, or the gate would pass any
    film still regardless of the named place. Returns the
    manifest record or None. Mutates ``manifest`` in place.

    Standing policy (meme_crawl_policy): every candidate and
    every cached record must ALSO pass the commercial-use
    license allowlist and the quality floor. A cached record
    failing either is purged and re-fetched, exactly like a
    stale irrelevant entry -- rights and quality are not
    grandfathered in.
    """
    key = _query_key(attempt)
    record = manifest.get(key)
    if record:
        cached_file = cache / record.get("file", "")
        if cached_file.exists() and _valid_image(
                cached_file, min_width, min_height):
            if title_matches_ban(str(record.get("title") or ""),
                                 forbidden_bans):
                # A cached record naming a FORBIDDEN-banned subject
                # is purged and re-fetched, exactly like a
                # non-commercial record: script bans are not
                # grandfathered in.
                cached_file.unlink(missing_ok=True)
                manifest.pop(key, None)
                manifest_path.write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=1),
                    encoding="utf-8")
            elif not license_allows_commercial(record.get("license")):
                cached_file.unlink(missing_ok=True)
                manifest.pop(key, None)
                manifest_path.write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=1),
                    encoding="utf-8")
            elif not gated or title_is_relevant(
                    str(record.get("title") or ""), gate_query,
                    str(trigger)):
                return record
            else:
                # Stale irrelevant cache entry (e.g. fetched before
                # the gate existed): purge file + key, then re-fetch.
                cached_file.unlink(missing_ok=True)
                manifest.pop(key, None)
                manifest_path.write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    for provider in providers:
        searcher = _SEARCHERS.get(provider)
        if searcher is None:
            continue
        try:
            candidates = searcher(attempt, limit=limit, timeout=timeout)
        except Exception:
            continue
        # Gate + license + quality first, then rank: photos before
        # maps (a passing map still wins when no photo passes).
        # The ungated legacy path keeps first-match order, but
        # license + quality apply to every path: rights are never
        # optional, gated or not.
        passing = []
        for cand in candidates:
            if gated and not title_is_relevant(
                    str(cand.get("title") or ""), gate_query,
                    str(trigger)):
                continue
            if title_matches_ban(str(cand.get("title") or ""),
                                 forbidden_bans):
                continue
            if not license_allows_commercial(cand.get("license")):
                continue
            if not meets_quality_floor(cand.get("width"),
                                       cand.get("height"),
                                       min_width, min_height):
                continue
            if not cand["image_url"]:
                continue
            passing.append(cand)
        if gated:
            ordered = [c for c in passing
                       if not _looks_like_map(str(c.get("title") or ""))]
            ordered += [c for c in passing
                        if _looks_like_map(str(c.get("title") or ""))]
        else:
            ordered = passing
        for cand in ordered:
            ext = Path(urllib.parse.urlparse(
                cand["image_url"]).path).suffix.lower()
            if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                ext = ".jpg"
            filename = "ref_{}{}".format(key, ext)
            dest = cache / filename
            if not _download(cand["image_url"], dest, timeout):
                continue
            if not _valid_image(dest, min_width, min_height):
                dest.unlink(missing_ok=True)
                continue
            record = {
                "query": attempt,
                "file": filename,
                "provider": cand["provider"],
                "title": cand["title"],
                "image_url": cand["image_url"],
                "page_url": cand["page_url"],
                "license": cand["license"],
                "author": cand["author"],
                "width": cand["width"],
                "height": cand["height"],
                "sha256": hashlib.sha256(
                    dest.read_bytes()).hexdigest(),
                "fetched_at": time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.gmtime()),
            }
            manifest[key] = record
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=1),
                encoding="utf-8")
            return record
    return None


def fetch_reference(query: str, cache_dir,
                    providers=("commons", "openverse"),
                    min_width: int = MIN_WIDTH_PX,
                    timeout: float = DEFAULT_TIMEOUT_S,
                    limit: int = 8,
                    trigger: str | None = None,
                    query_variants=None,
                    min_height: int = MIN_HEIGHT_PX,
                    forbidden=None) -> dict | None:
    """Fetch (or reuse a cached) reference image for ``query``.

    Returns the manifest record ``{query, file, provider, title,
    image_url, page_url, license, author, width, height, sha256,
    fetched_at}`` or ``None`` when nothing usable was found. The
    first candidate passing the width filter wins, in provider
    order; a cached record for the same normalized query is
    reused without re-downloading (the file must still exist and
    validate). Never raises for network/content problems.

    Standing policy gates apply to EVERY path (gated or legacy):
    the commercial-use license allowlist and the quality floor
    (``min_width`` x ``min_height``). A candidate or cached
    record failing either is skipped/purged, never served.

    When ``trigger`` (the spoken words) is given, the relevance
    gate applies: a candidate whose title shares no content
    token with the query or the trigger is skipped, iterating
    up to ``limit`` candidates per provider, and a cached
    record failing the gate is purged and re-fetched -- an
    unrelated image must never become the card. Without a
    trigger the legacy first-match behavior is kept.

    ``query_variants``: additional queries tried IN ORDER after
    the primary query (name, aliases, film/still-oriented
    forms -- see ``reference_popups.popup_query_variants``).
    Every attempt is gated against the PRIMARY query + trigger,
    never against its own text, so a variant can only broaden
    the search pool, never weaken the gate. Duplicates of the
    primary query (normalized) are skipped. The returned
    record's ``query`` names the attempt that found it.

    ``forbidden``: raw LOCATION FORBIDDEN bullets (or any bullet
    list). Image bans parsed from them veto candidates AND cached
    records whose titles name a banned subject, on every path:
    a script ban is a hard veto, never a preference.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    gated = trigger is not None and str(trigger).strip() != ""
    bans = forbidden_image_bans(forbidden)
    attempts = [query]
    seen = {_query_key(query)}
    for variant in query_variants or []:
        text = str(variant or "").strip()
        if not text:
            continue
        key = _query_key(text)
        if key in seen:
            continue
        seen.add(key)
        attempts.append(text)
    for attempt in attempts:
        record = _fetch_single_query(
            attempt, query, cache, manifest, manifest_path,
            providers, min_width, timeout, limit, gated, trigger,
            min_height, bans)
        if record is not None:
            return record
    return None


def fetch_reference_candidates(query: str, cache_dir, *, trigger: str,
                               query_variants=None, providers=("commons", "openverse"),
                               min_width: int = MIN_WIDTH_PX,
                               min_height: int = MIN_HEIGHT_PX,
                               timeout: float = DEFAULT_TIMEOUT_S,
                               limit: int = 20, max_candidates: int = 4) -> list[dict]:
    """Download distinct licensed candidates for Gemini Vision selection.

    Unlike :func:`fetch_reference`, this does not stop at the first passing
    search result. Every returned record retains source, rights and checksum.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    attempts = []
    seen_queries = set()
    for value in [query, *(query_variants or [])]:
        value = " ".join(str(value or "").split()).strip()
        key = _query_key(value) if value else ""
        if value and key not in seen_queries:
            attempts.append(value)
            seen_queries.add(key)
    results: list[dict] = []
    seen_hashes: set[str] = set()
    for attempt in attempts:
        for provider in providers:
            searcher = _SEARCHERS.get(provider)
            if searcher is None:
                continue
            try:
                candidates = searcher(attempt, limit=limit, timeout=timeout)
            except Exception:
                continue
            candidates = sorted(candidates, key=lambda item: _looks_like_map(str(item.get("title") or "")))
            for candidate in candidates:
                if not title_is_relevant(str(candidate.get("title") or ""), query, trigger):
                    continue
                if not license_allows_commercial(candidate.get("license")):
                    continue
                if not meets_quality_floor(candidate.get("width"), candidate.get("height"),
                                           min_width, min_height):
                    continue
                image_url = str(candidate.get("image_url") or "")
                if not image_url:
                    continue
                cache_key = _query_key(attempt + "\n" + image_url)
                ext = Path(urllib.parse.urlparse(image_url).path).suffix.lower()
                if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                    ext = ".jpg"
                filename = f"candidate_{cache_key}{ext}"
                dest = cache / filename
                if not dest.is_file() and not _download(image_url, dest, timeout):
                    continue
                if not _valid_image(dest, min_width, min_height):
                    dest.unlink(missing_ok=True)
                    continue
                digest = hashlib.sha256(dest.read_bytes()).hexdigest()
                if digest in seen_hashes:
                    continue
                seen_hashes.add(digest)
                record = {"query": attempt, "file": filename, **candidate,
                          "sha256": digest,
                          "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())}
                manifest[f"candidate:{cache_key}"] = record
                results.append(record)
                if len(results) >= max_candidates:
                    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
                    return results
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return results
