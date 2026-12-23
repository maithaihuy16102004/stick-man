"""Fail-closed image and claim evidence checks used by every release."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def shot_evidence_sha256(shot: dict) -> str:
    fields = ("voice", "popup", "visual", "asset_caption", "visual_spec", "zoom_location", "location", "map")
    payload = {key: shot.get(key) for key in fields}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def image_evidence_errors(folder: Path, shots: list[dict]) -> list[str]:
    manifest = folder / "assets" / "script_links" / "source.json"
    needed = [s for s in shots if s.get("asset_url") or
              any(o.get("type") == "reference_photo" for o in s.get("overlays", []))]
    if not manifest.is_file():
        return ["missing_image_source_manifest"] if needed else []
    try:
        rows = json.loads(manifest.read_text(encoding="utf-8"))["files"]
        if not isinstance(rows, list):
            raise ValueError("files must be a list")
    except (OSError, ValueError, KeyError, TypeError):
        return ["invalid_image_source_manifest"]
    errors = []
    required = ("origin_page", "real_location", "capture_date", "rights_holder", "license_terms", "attribution")
    by_shot = {str(s["id"]): s for s in shots}
    covered = set()
    for row in rows:
        if not isinstance(row, dict):
            errors.append("invalid_image_source_row")
            continue
        name = str(row.get("path") or "unnamed")
        sid = str(row.get("shot") or Path(name).stem)
        covered.add(sid)
        for field in required:
            value = str(row.get(field) or "").strip()
            if not value or value.casefold() in {"unknown", "n/a", "tbd", "chưa rõ"}:
                errors.append(f"{name}:missing_{field}")
        page = urlsplit(str(row.get("origin_page") or ""))
        if page.scheme not in {"https", "http"} or not page.hostname or re.search(r"\.(jpe?g|png|webp)$", page.path, re.I) and "wiki/File:" not in page.path:
            errors.append(f"{name}:origin_page_is_not_documentary_page")
        file_path = (manifest.parent / name).resolve()
        if not file_path.is_relative_to(manifest.parent.resolve()) or not file_path.is_file():
            errors.append(f"{name}:missing_or_unsafe_image_path")
        elif row.get("sha256") != sha256_file(file_path):
            errors.append(f"{name}:image_hash_mismatch")
        shot = by_shot.get(sid) or {}
        # Rights and factual identity are independent evidence. A Commons page
        # proves neither that an unrelated weapon is this weapon nor a 2017
        # conference photograph depicts a future meeting.
        relevance = row.get("relevance") or {}
        caption = str(shot.get("asset_caption") or "")
        if not (relevance.get("verified") is True and relevance.get("evidence_url")
                and relevance.get("caption") == caption and relevance.get("image_sha256") == row.get("sha256")
                and relevance.get("shot_evidence_sha256") == shot_evidence_sha256(shot)):
            errors.append(f"{name}:subject_place_date_review_required")
        if relevance.get("usage") == "archive" and not relevance.get("visible_archive_label"):
            errors.append(f"{name}:archive_label_required")
    errors.extend(f"{s['id']}:missing_image_source_row" for s in needed if s["id"] not in covered)
    return errors


def build_claim_table(folder: Path, shots: list[dict]) -> dict:
    """One reviewable narration claim per sentence; retain only exact-text evidence.

    `claims_verified.json` is an evidence input, never auto-filled from an image
    URL, file date, narrator emphasis or a search-result snippet.
    """
    verified_path = folder / "assets" / "claims_verified.json"
    verified = json.loads(verified_path.read_text(encoding="utf-8")) if verified_path.is_file() else {}
    approved = {(r.get("shot"), r.get("claim")): r for r in verified.get("claims", [])}
    rows = []
    for shot in shots:
        voice = str(shot.get("voice") or "").strip()
        # Do not split decimal/grouping dots in a number.
        for claim in re.split(r"(?<!\d)[.!?]+\s*|(?<=\d)[!?]+\s*", voice):
            claim = claim.strip(" \"…")
            if not claim:
                continue
            if not re.search(r"\d|nghìn|ngàn|triệu|tỷ|phần trăm|cây số|ki.lô.mét|lần thứ|tháng|năm \w+", claim, re.I):
                continue
            old = approved.get((shot["id"], claim)) or {}
            evidence_ok = all(old.get(k) for k in ("source", "effective_date", "supporting_excerpt")) and old.get("verified") is True
            row = {"shot": shot["id"], "claim": claim,
                   "source": old.get("source"), "effective_date": old.get("effective_date"),
                   "supporting_excerpt": old.get("supporting_excerpt"),
                   "status": "VERIFIED" if evidence_ok else "RECHECK_REQUIRED",
                   "start_frame": shot.get("start_frame"), "end_frame": shot.get("end_frame")}
            rows.append(row)
    report = {"schema": "claim-source-date-shot.v1", "claims": rows,
              "status": "PASS" if rows and all(r["status"] == "VERIFIED" for r in rows) else "RECHECK_REQUIRED"}
    path = folder / "reports" / "claim_source_table.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
