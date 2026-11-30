"""Episode-local source ledger and publication credits.

Visual credits live beside the rendered episode unless a source explicitly
requires an on-video credit. This keeps final frames clean without losing the
provenance chain.
"""
from __future__ import annotations

import json
from pathlib import Path


def write_source_credits(episode: Path, config: dict, sources: dict) -> dict:
    policy = str(config.get("attribution_policy", "metadata"))
    if policy not in {"metadata", "on_video"}:
        raise ValueError("attribution_policy must be metadata or on_video")
    nasa = sources["nasa"]
    boundaries = sources["boundaries"]
    entries = [{
        "id": "nasa_blue_marble",
        "title": nasa["manifest"]["asset_name"],
        "creator": nasa["manifest"]["owner"],
        "source_url": nasa["manifest"]["source_page"],
        "license_or_guideline": nasa["manifest"]["usage_guidelines"],
        "credit": nasa["manifest"]["credit_line"],
        "sha256": nasa["record"]["sha256"],
        "placement": "video_frame" if policy == "on_video" else "metadata_and_description",
    }, {
        "id": "country_boundaries",
        "title": boundaries["manifest"]["dataset"],
        "creator": boundaries["manifest"].get("owner", "Natural Earth"),
        "source_url": boundaries["manifest"]["source_url"],
        "license_or_guideline": boundaries["manifest"]["license"],
        "credit": boundaries["manifest"].get("credit_line", boundaries["manifest"]["dataset"]),
        "sha256": boundaries["record"]["sha256"],
        "placement": "metadata_and_description",
    }]
    for flag in config.get("flags") or []:
        entries.append({"id": f"flag_{flag['id'].lower()}", "title": f"Flag {flag['id']}",
                        "creator": flag.get("creator", "Wikimedia Commons contributor"),
                        "source_url": flag["source_url"],
                        "license_or_guideline": flag["license"], "credit": flag.get("credit", ""),
                        "sha256": flag["sha256"], "placement": "metadata_and_description"})
    for imagery in config.get("imagery_assets") or []:
        entries.append({"id": f"imagery_{imagery['id']}", "title": imagery.get("title", imagery["id"]),
                        "creator": imagery.get("creator", imagery.get("credit", "")),
                        "source_url": imagery["source_url"],
                        "license_or_guideline": imagery.get("license", "NASA media usage guidelines"),
                        "credit": imagery.get("credit", ""), "sha256": imagery["sha256"],
                        "placement": "metadata_and_description"})
    for index, overlay in enumerate(config.get("overlays") or []):
        if overlay.get("type") in {"reference_photo", "flag_badge"}:
            entries.append({"id": f"reference_{index + 1}", "title": overlay.get("caption", "Reference image"),
                            "creator": overlay.get("credit", ""), "source_url": overlay["source_url"],
                            "license_or_guideline": overlay["license"], "credit": overlay.get("credit", ""),
                            "sha256": overlay["sha256"], "placement": "metadata_and_description"})
    ledger = {"schema": "vebay.source-ledger.v1", "episode_id": episode.name,
              "attribution_policy": policy, "clean_frame": policy == "metadata", "sources": entries}
    metadata = episode / "metadata"
    metadata.mkdir(parents=True, exist_ok=True)
    (metadata / "sources.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Nguồn và bản quyền", ""]
    description = ["Nguồn hình ảnh và dữ liệu:"]
    for entry in entries:
        credit = f" — {entry['credit']}" if entry.get("credit") else ""
        lines += [f"- **{entry['title']}**{credit}",
                  f"  - Nguồn: {entry['source_url']}",
                  f"  - Quyền sử dụng: {entry['license_or_guideline']}"]
        description.append(f"• {entry['title']}{credit}: {entry['source_url']}")
    (metadata / "credits.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (metadata / "video_description.txt").write_text("\n".join(description) + "\n", encoding="utf-8")
    return ledger
