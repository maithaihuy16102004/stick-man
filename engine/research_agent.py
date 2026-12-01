"""Licensed-first research execution for a validated Gemini director plan."""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from ai_clip_studio.reference_crawl import (
    fetch_openverse_audio,
    fetch_reference_candidates,
    fetch_transparent_png,
    license_allows_commercial,
    title_is_relevant,
)
from ai_clip_studio.gemini_client import DEFAULT_MODEL, GEMINI_API_URL
from engine.gemini_asset_generator import _api_key


ROOT = Path(__file__).resolve().parents[1]


def _historical_period_candidate(record: dict, request: dict) -> bool:
    """Reject obvious modern commemorations for period-photo requests."""
    if request.get("kind") != "historical_photo":
        return True
    requested = " ".join(str(request.get(key) or "") for key in
                         ("query", "purpose", "spoken_trigger")).casefold()
    if any(term in requested for term in ("commemoration", "anniversary", "memorial visit",
                                          "reenactment", "re-enactment")):
        return True
    title = str(record.get("title") or "").casefold()
    modern_terms = ("commemoration", "anniversary", "reenactment", "re-enactment",
                    "historic walk", "memorial visit", "takes historic walk")
    return not any(term in title for term in modern_terms)


def _indexed_cached_candidates(cache: Path, request: dict,
                               used_hashes: set[str], limit: int = 4) -> list[dict]:
    """Reuse verified episode-local assets when Gemini rephrases a query.

    Director asset IDs and wording are intentionally free to change between
    runs. Provenance, entity relevance, rights and pixel quality—not an exact
    query string—determine whether an existing candidate remains reusable.
    """
    manifest_path = cache / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    trigger = str(request.get("spoken_trigger") or "").strip()
    query = str(request.get("query") or trigger).strip()
    rows: list[dict] = []
    for record in manifest.values():
        if not isinstance(record, dict) or not record.get("file"):
            continue
        path = cache / str(record["file"])
        digest = str(record.get("sha256") or "")
        if (not path.is_file() or digest in used_hashes or
                int(record.get("width") or 0) < 720 or
                int(record.get("height") or 0) < 720 or
                not license_allows_commercial(record.get("license"))):
            continue
        title = str(record.get("title") or "")
        if not (title_is_relevant(title, query, trigger) or
                title_is_relevant(title, trigger, trigger)):
            continue
        rows.append(record)
        if len(rows) >= limit:
            break
    return rows


def _select_photo_with_gemini(request: dict, candidates: list[dict], cache: Path,
                              *, model: str = DEFAULT_MODEL,
                              model_candidates: list[str] | None = None) -> tuple[dict, dict]:
    """Use Gemini Vision to choose the most useful licensed candidate.

    This is deliberately a hard AI-mode dependency: silently choosing search
    result #1 is exactly the failure mode this production path must avoid.
    """
    key = _api_key()
    if not key:
        raise FileNotFoundError("GEMINI_API_KEY missing: documentary asset selection requires Gemini Vision")
    parts = [{"text": (
        "You are selecting one licensed documentary image for a vertical geographic video. "
        "Choose the image that most directly proves the spoken trigger, has a strong subject, "
        "survives a 9:16 crop, and is not a generic map/diagram unless explicitly requested. "
        "For historical_photo requests, require a genuine period/archive image from the event era; "
        "reject modern commemorations, reenactments, memorial visits, plaques and anniversary walks "
        "unless the request explicitly asks for those modern subjects. "
        "Reject candidates with stock/social watermarks, large embedded foreign subtitles, visible "
        "Getty/Shutterstock/TikTok marks, or a subject unrelated to the exact spoken entity. "
        "Return JSON only: {\"selected_index\": integer, \"reason\": string, "
        "\"watermark_free\": boolean, \"exact_entity_match\": boolean, "
        "\"crop_anchor\": [x,y], \"presentation\": \"side_card\" or \"split_screen_top\"}.\n"
        f"KIND: {request['kind']}\nQUERY: {request['query']}\nSPOKEN: {request['spoken_trigger']}\nPURPOSE: {request['purpose']}"
    )}]
    for index, candidate in enumerate(candidates):
        path = cache / candidate["file"]
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        parts.extend([
            {"text": f"CANDIDATE {index}: {candidate.get('title', '')} | {candidate.get('width')}x{candidate.get('height')}"},
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode("ascii")}},
        ])
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {
        "temperature": .1, "maxOutputTokens": 1024, "responseMimeType": "application/json",
    }}).encode("utf-8")
    failures = []
    for candidate_model in list(dict.fromkeys(model_candidates or [model])):
        api_request = urllib.request.Request(f"{GEMINI_API_URL}/{candidate_model}:generateContent", data=body,
                                             headers={"Content-Type": "application/json", "x-goog-api-key": key},
                                             method="POST")
        try:
            with urllib.request.urlopen(api_request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            raw = payload["candidates"][0]["content"]["parts"][0]["text"]
            decision = json.loads(raw)
            selected_index = int(decision["selected_index"])
            if not 0 <= selected_index < len(candidates):
                raise ValueError(f"selected_index out of range: {selected_index}")
            if decision.get("watermark_free") is not True:
                raise ValueError("selected image failed watermark/text hygiene gate")
            if decision.get("exact_entity_match") is not True:
                raise ValueError("selected image failed exact-entity relevance gate")
            anchor = decision.get("crop_anchor") or [.5, .5]
            decision["crop_anchor"] = [max(0.0, min(1.0, float(anchor[0]))),
                                       max(0.0, min(1.0, float(anchor[1])))]
            if decision.get("presentation") not in {"marker_expansion", "full_bleed_cutaway"}:
                decision["presentation"] = "marker_expansion"
            decision["model_used"] = candidate_model
            decision["failed_models"] = failures
            return candidates[selected_index], decision
        except Exception as exc:
            failures.append(f"{candidate_model}: {exc}")
    raise RuntimeError(f"GEMINI_KEY_REQUIRED: every compatible Gemini Vision model failed "
                       f"while selecting documentary asset {request['id']}: " + " | ".join(failures))


def _commons_flag(request: dict, staged: Path) -> dict | None:
    """Resolve an official flag image through Wikimedia Commons metadata."""
    # Prefer a country name that exists in the staged Natural Earth dataset.
    # This is more robust than trying to enumerate every decorative search
    # token Gemini may append (icon, high-resolution, texture, etc.).
    corpus = " ".join(str(request.get(key, "")) for key in
                      ("id", "query", "spoken_trigger", "purpose")).casefold()
    subject = ""
    datasets = list((staged.parents[0] / "natural_earth").glob("*.geojson"))
    if datasets:
        try:
            data = json.loads(datasets[0].read_text(encoding="utf-8"))
            names = {str((feature.get("properties") or {}).get(key, "")).strip()
                     for feature in data.get("features", [])
                     for key in ("NAME", "NAME_EN", "ADMIN")}
            subject = max((name for name in names if name and name.casefold() in corpus),
                          key=len, default="")
        except (OSError, json.JSONDecodeError):
            subject = ""
    if not subject:
        subject = re.sub(r"\b(?:national|official|country|flag|vector|svg|image|texture|transparent|png|icon|high|resolution)\b", " ",
                         str(request.get("query", "")), flags=re.I)
    subject = " ".join(subject.split()).strip() or str(request.get("query", ""))
    common = {"action": "query", "format": "json", "prop": "imageinfo",
              "iiprop": "url|size|extmetadata", "iiurlwidth": "1200", "origin": "*"}
    queries = [dict(common, titles=f"File:Flag of {subject}.svg"),
               dict(common, generator="search", gsrsearch=f'intitle:"Flag of {subject}" filetype:svg',
                    gsrnamespace="6", gsrlimit="8")]
    pages: list[dict] = []
    for params in queries:
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VEBAY/7.2 asset research"})
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
        except Exception:
            continue
        resolved = list((payload.get("query", {}).get("pages") or {}).values())
        pages.extend(page for page in resolved if "missing" not in page)
        if pages:
            break
    safe = ("public domain", "cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa")
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        license_name = str((meta.get("LicenseShortName") or {}).get("value") or "").strip()
        if not any(token in license_name.casefold() for token in safe):
            continue
        download = info.get("thumburl") or info.get("url")
        if not download:
            continue
        target = staged / f"{request['id']}.png"
        try:
            image_req = urllib.request.Request(download, headers={"User-Agent": "VEBAY/7.2 asset research"})
            with urllib.request.urlopen(image_req, timeout=45) as source, target.open("wb") as sink:
                shutil.copyfileobj(source, sink)
        except Exception:
            continue
        import hashlib
        return {
            "id": request["id"], "status": "READY", "kind": "flag",
            "required": bool(request.get("required")),
            "path": target.relative_to(staged.parents[1]).as_posix(),
            "provider": "wikimedia_commons", "title": page.get("title"),
            "page_url": info.get("descriptionurl"), "image_url": download,
            "license": license_name,
            "author": re.sub(r"<[^>]+>", "", str((meta.get("Artist") or {}).get("value") or "")),
            "width": info.get("thumbwidth") or info.get("width"),
            "height": info.get("thumbheight") or info.get("height"),
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        }
    return None


def playwright_available() -> dict:
    """Probe the Playwright metadata path without launching a browser.

    VEBAY 8.5 §4.6 asks for Playwright crawl, but the existing
    ``_playwright_metadata`` path needs ALL of: node
    ``playwright-core``, an installed Chrome/Edge, and
    ``scripts/playwright_research.mjs``. On this Linux VM none of
    those exist (no python ``playwright`` either, no
    ``~/.cache/ms-playwright``), so Playwright discovery is
    UNAVAILABLE here and the licensed-API crawl below is the real
    path — this probe reports that honestly instead of pretending
    a browser ran. On Huy's Windows machine (Chrome installed +
    ``npm install playwright-core``) the same probe returns
    AVAILABLE and ``_playwright_metadata`` can run.
    """
    try:
        import playwright  # noqa: F401
        python_playwright = True
    except ImportError:
        python_playwright = False
    script = ROOT / "scripts/playwright_research.mjs"
    core = ROOT / "node_modules/playwright-core"
    browser = _browser_executable()
    missing = []
    if not python_playwright and not core.is_dir():
        missing.append("playwright-core (python package or node_modules) missing")
    if not script.is_file():
        missing.append("scripts/playwright_research.mjs missing")
    if not browser:
        missing.append("no installed Chrome/Edge executable found")
    if missing:
        return {"status": "UNAVAILABLE", "reason": "; ".join(missing),
                "python_playwright": python_playwright,
                "playwright_core": core.is_dir(), "script": script.is_file(),
                "browser": browser.name if browser else None}
    return {"status": "AVAILABLE", "browser": browser.name,
            "python_playwright": python_playwright,
            "playwright_core": core.is_dir(), "script": script.is_file()}


def crawl_beat_assets(episode: Path) -> dict:
    """Map already-researched assets back onto narrative beats.

    The director plan's beats reference assets by id through their
    graphics (``asset_id``) and the research report resolves each
    request id to a READY record (path + license + sha256). This
    groups that resolution per beat, so a beat can prove its photo
    / flag / transparent icon / SFX actually landed in the
    timeline — crawl output is never just files in a folder. Pure
    mapping over ``ai/director_plan.json`` +
    ``ai/research_report.json``; no network, no Gemini.
    """
    director_path = episode / "ai/director_plan.json"
    report_path = episode / "ai/research_report.json"
    if not director_path.is_file() or not report_path.is_file():
        raise FileNotFoundError("director_plan.json / research_report.json missing; run AI Director + research first")
    director = json.loads(director_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assets = {str(item.get("id")): item for item in report.get("assets", [])}
    beats: dict[str, dict] = {}
    for beat in director.get("plan", {}).get("beats", []):
        beat_id = str(beat.get("id"))
        referenced = [str(graphic.get("asset_id")) for graphic in beat.get("graphics", [])
                      if graphic.get("asset_id")]
        rows = [assets[identifier] for identifier in referenced if identifier in assets]
        beats[beat_id] = {
            "spoken_trigger": beat.get("spoken_trigger") or beat.get("narration") or "",
            "assets": rows,
            "ready": sum(1 for item in rows if item.get("status") == "READY"),
            "missing": [item.get("id") for item in rows if item.get("status") != "READY"],
            "photo_popup": any(item.get("kind") in {"documentary_photo", "historical_photo"}
                               and item.get("status") == "READY" for item in rows),
            "flag": any(item.get("kind") == "flag" and item.get("status") == "READY"
                        for item in rows),
        }
    return {"schema": "vebay.beat-assets.v1",
            "beats": beats,
            "beats_with_ready_asset": sum(1 for row in beats.values() if row["ready"]),
            "beats_total": len(beats)}


def _browser_executable() -> Path | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    return next((path for path in candidates if path.is_file()), None)


def _playwright_metadata(episode: Path, urls: list[str]) -> dict:
    browser = _browser_executable()
    script = ROOT / "scripts/playwright_research.mjs"
    if not browser or not script.is_file() or not (ROOT / "node_modules/playwright-core").is_dir():
        return {"status": "UNAVAILABLE", "reason": "playwright-core or installed Chrome/Edge missing"}
    request = episode / "ai/playwright_request.json"
    request.write_text(json.dumps({"executablePath": str(browser), "urls": urls[:6]}, indent=2), encoding="utf-8")
    completed = subprocess.run(["node", str(script), str(request)], cwd=ROOT, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=90)
    if completed.returncode:
        return {"status": "FAILED", "reason": completed.stderr[-500:]}
    return {"status": "COMPLETE", "browser": browser.name, **json.loads(completed.stdout)}


def execute_asset_research(episode: Path) -> dict:
    director = episode / "ai/director_plan.json"
    if not director.is_file():
        raise FileNotFoundError("Gemini director_plan.json missing; run AI Director first")
    record = json.loads(director.read_text(encoding="utf-8"))
    if record.get("provider") != "gemini" or record.get("fallback_used") is not False:
        raise ValueError("research requires a verified real-Gemini director record")
    cache = episode / "assets/research_cache"
    staged = episode / "assets/research"
    staged.mkdir(parents=True, exist_ok=True)
    results = []
    capability_path = episode / "ai/gemini_capability_audit.json"
    capability = json.loads(capability_path.read_text(encoding="utf-8")) if capability_path.is_file() else {}
    vision_model = capability.get("routing", {}).get("multimodal") or DEFAULT_MODEL
    vision_models = capability.get("routing_candidates", {}).get("multimodal") or [vision_model]
    used_hashes: set[str] = set()
    for request in record["plan"].get("asset_requests", []):
        if request["kind"] == "flag":
            resolved = _commons_flag(request, staged)
            results.append(resolved or {"id": request["id"], "status": "MISSING",
                                        "required": request["required"], "kind": "flag"})
            continue
        if request["kind"] == "boundary":
            boundary_manifest = episode / "assets" / "natural_earth" / "source.json"
            boundary_files = list((episode / "assets" / "natural_earth").glob("*.geojson"))
            if boundary_manifest.is_file() and boundary_files:
                manifest = json.loads(boundary_manifest.read_text(encoding="utf-8"))
                results.append({"id": request["id"], "status": "READY", "kind": "boundary",
                                "required": bool(request.get("required")),
                                "path": boundary_files[0].relative_to(episode).as_posix(),
                                "provider": "natural_earth", "license": manifest.get("license"),
                                "page_url": manifest.get("source_url")})
            else:
                results.append({"id": request["id"], "status": "MISSING",
                                "required": request["required"], "kind": "boundary"})
            continue
        if request["kind"] == "transparent_png":
            record = fetch_transparent_png(request["query"], cache)
            if record is None:
                # fetch_transparent_png has no trigger gate; apply the
                # same relevance gate the photo path uses, on the title.
                results.append({"id": request["id"], "status": "MISSING",
                                "required": request["required"], "kind": "transparent_png",
                                "reason": "no licensed transparent PNG passed the alpha gate"})
                continue
            if not title_is_relevant(str(record.get("title") or ""), request["query"],
                                     str(request.get("spoken_trigger") or "")):
                (cache / record["file"]).unlink(missing_ok=True)
                results.append({"id": request["id"], "status": "MISSING",
                                "required": request["required"], "kind": "transparent_png",
                                "reason": "transparent PNG failed the relevance gate"})
                continue
            target = staged / f"{request['id']}.png"
            shutil.copy2(cache / record["file"], target)
            results.append({"id": request["id"], "status": "READY",
                            "required": bool(request.get("required")),
                            "path": target.relative_to(episode).as_posix(), **record,
                            "kind": "transparent_png"})
            continue
        if request["kind"] in {"sfx", "bgm"}:
            # Sourced recordings only: Openverse audio, CC commercial
            # license, sha256 + provenance like every other asset.
            # When nothing passes, the sound plan falls back to the
            # deterministic procedural kit (engine.original_sfx_kit)
            # and procedural bed (engine.original_bgm) — never to an
            # unlicensed download.
            record = fetch_openverse_audio(request["query"], cache)
            if record is None:
                results.append({"id": request["id"], "status": "MISSING",
                                "required": request["required"], "kind": request["kind"],
                                "reason": "no licensed Openverse audio passed the commercial/duration gate; "
                                          "procedural fallback applies"})
                continue
            target = staged / f"{request['id']}{Path(record['file']).suffix.lower()}"
            shutil.copy2(cache / record["file"], target)
            results.append({"id": request["id"], "status": "READY",
                            "required": bool(request.get("required")),
                            "path": target.relative_to(episode).as_posix(), **record,
                            "kind": request["kind"]})
            continue
        if request["kind"] not in {"documentary_photo", "historical_photo"}:
            results.append({"id": request["id"], "status": "DEFERRED_TO_SPECIALIZED_RESOLVER",
                            "kind": request["kind"]})
            continue
        query = request["query"]
        broad = re.sub(
            r"\b(?:\d{1,2}(?:st|nd|rd|th)\s+century|1[0-9]{3}|2[0-9]{3})\b|"
            r"\b(?:archival|archive|historical|documentary|photo|aerial|view|century)\b|"
            r"\s+or\s*$",
            " ", query, flags=re.I,
        )
        broad = " ".join(broad.split()).strip(" -,")
        variants = [query,
                    query.replace(" documentary photo", ""),
                    query.replace(" aerial view", ""),
                    " ".join(word for word in query.split() if word.lower() not in {"documentary", "photo", "view"}),
                    broad,
                    f"{broad} landmark".strip()]
        # Historical labels often use the modern locality or archive wording
        # instead of the script's descriptive phrase. Expand the search
        # semantically while retaining the spoken entity as the relevance gate.
        lowered = query.casefold()
        if any(token in lowered for token in ("ruins", "destroyed", "battle", "historical")):
            variants.extend([
                f"{request['spoken_trigger']} ruins",
                f"Battle of {request['spoken_trigger']} ruins",
                f"{request['spoken_trigger']} destroyed city archival photo",
                f"{request['spoken_trigger']} memorial historical photograph",
            ])
        if request["kind"] == "historical_photo":
            variants.extend([
                re.sub(r"\b(?:historical|documentary|photo)\b", "", query,
                       flags=re.I).strip() + " archival photograph",
                broad + " period archive",
                broad + " wartime photograph",
            ])
        candidates = fetch_reference_candidates(
            query, cache, trigger=request["spoken_trigger"],
            query_variants=variants[1:], limit=30,
            max_candidates=12 if request["kind"] == "historical_photo" else 4,
        )
        candidates = [item for item in candidates
                      if int(item.get("width") or 0) >= 720
                      and int(item.get("height") or 0) >= 720
                      and str(item.get("sha256") or "") not in used_hashes
                      and _historical_period_candidate(item, request)]
        if not candidates:
            candidates = [item for item in _indexed_cached_candidates(cache, request, used_hashes, 12)
                          if _historical_period_candidate(item, request)]
        candidates = candidates[:4]
        if not candidates:
            results.append({"id": request["id"], "status": "MISSING", "required": request["required"],
                            "reason": "no unique licensed candidate passed 720p clean-asset gate"})
            continue
        asset, selection = _select_photo_with_gemini(request, candidates, cache,
                                                     model=vision_model,
                                                     model_candidates=vision_models)
        used_hashes.add(str(asset.get("sha256") or ""))
        source = cache / asset["file"]
        target = staged / f"{request['id']}{source.suffix.lower()}"
        shutil.copy2(source, target)
        results.append({"id": request["id"], "status": "READY",
                        "required": bool(request.get("required")),
                        "path": target.relative_to(episode).as_posix(), **asset,
                        "selection": {**selection, "provider": "gemini_vision",
                                      "model": selection.get("model_used", vision_model),
                                      "candidate_count": len(candidates),
                                      "candidates": [{key: item.get(key) for key in
                                                      ("title", "page_url", "license", "width", "height", "sha256")}
                                                     for item in candidates]}})
    source_pages = [item["page_url"] for item in results if item.get("status") == "READY" and item.get("page_url")]
    discovery = _playwright_metadata(episode, source_pages) if source_pages else {"status": "NOT_RUN_NO_READY_ASSETS"}
    report = {"schema": "vebay.research-report.v1", "director_model": record["model"],
              "fallback_used": False, "assets": results,
              "playwright": playwright_available(),
              "playwright_discovery": discovery}
    target = episode / "ai/research_report.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    args = parser.parse_args()
    report = execute_asset_research(args.episode.resolve())
    print("RESEARCH_COMPLETE", flush=True)
    print(json.dumps({"ready": sum(x["status"] == "READY" for x in report["assets"]),
                      "missing": sum(x["status"] == "MISSING" for x in report["assets"])}, ensure_ascii=False))
    missing_required = [item["id"] for item in report["assets"]
                        if item.get("status") == "MISSING" and item.get("required")]
    if missing_required:
        raise RuntimeError(f"required researched assets missing: {', '.join(missing_required)}")


if __name__ == "__main__":
    main()
