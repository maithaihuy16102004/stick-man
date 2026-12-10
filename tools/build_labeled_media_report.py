"""Build a reviewable, episode-agnostic media/effect label report."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def main() -> None:
    warehouse = load("library/media_warehouse/catalog.json")
    sfx = load("library/audio/original_sfx/manifest.json")
    memes = load("library/memes/original/manifest.json")
    items = warehouse.get("items", [])
    by_type = Counter(item.get("media_type", "unknown") for item in items)
    by_category = Counter(item.get("category", "general") for item in items)
    animation_labels = {
        "map": ["earth_reveal", "fly_to", "orbit", "surface_tracking", "hold", "pull_back"],
        "geography": ["border_trace", "territory_fill", "flag_territory", "marker_ping", "location_connector"],
        "routes": ["flight_path", "shipping_flow", "attack_route", "supply_route", "missile_arc", "ground_movement", "frontline_spread"],
        "motion_graphics": ["trim_path", "mask_reveal", "line_draw", "soft_fill", "slide", "fade", "count_up", "tracking_label", "kinetic_headline", "data_callout", "photo_popup"],
        "entities": ["aircraft", "ship", "tank", "unit", "logistics_marker", "route_pulse", "wake_trail"],
        "transitions": ["hard_cut", "match_cut", "whip_pan", "speed_ramp", "mask_reveal", "j_cut", "l_cut"],
    }
    report = {
        "schema": "vebay.labeled-media-report.v1",
        "generated_from": [
            "library/media_warehouse/catalog.json",
            "library/audio/original_sfx/manifest.json",
            "library/memes/original/manifest.json",
        ],
        "summary": {
            "warehouse_total": len(items),
            "warehouse_by_type": dict(by_type),
            "warehouse_by_category": dict(by_category),
            "original_sfx_total": len(sfx.get("items", [])),
            "original_meme_templates_total": len(memes.get("items", [])),
            "rights_status": dict(Counter(item.get("rights_status", "UNKNOWN") for item in items)),
        },
        "animation_labels": animation_labels,
        "original_sfx": sfx.get("items", []),
        "original_meme_templates": memes.get("items", []),
        "warehouse_items": [
            {
                key: item.get(key)
                for key in ("id", "title", "media_type", "category", "tags", "relative_path", "rights_status", "license_name", "creator", "source_url", "labels")
                if key in item
            }
            for item in items
        ],
    }
    out = ROOT / "reports" / "LABELED_MEDIA_SFX_MEME_ANIMATION_REPORT.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ROOT / "reports" / "LABELED_MEDIA_SFX_MEME_ANIMATION_REPORT.md"
    lines = [
        "# VEBAY — Labeled Media, SFX, Meme & Animation Report",
        "",
        f"Generated from the current local catalogs. Warehouse: **{len(items)} items** ({by_type.get('sfx', 0)} SFX, {by_type.get('meme', 0)} meme assets).",
        f"Original designed SFX: **{len(sfx.get('items', []))}**. Original meme templates: **{len(memes.get('items', []))}**.",
        "",
        "## Rights and usage gate",
        "",
        "The resolver may use only items whose catalog rights status is approved/original/cleared; source URL, license and creator remain attached to every item.",
        "",
        "## Animation labels",
        "",
    ]
    for group, labels in animation_labels.items():
        lines.append(f"- **{group}**: " + ", ".join(f"`{label}`" for label in labels))
    lines += ["", "## SFX categories in warehouse", ""]
    for category, count in by_category.most_common():
        lines.append(f"- `{category}`: {count}")
    lines += ["", "## Original SFX kit", "", "| ID | Role | File | Source |", "|---|---|---|---|"]
    for item in sfx.get("items", []):
        lines.append(f"| `{item['id']}` | {item.get('role', '')} | `{item.get('path', '')}` | {item.get('source', '')} |")
    lines += ["", "## Original meme templates", "", "| ID | Contexts | File |", "|---|---|---|"]
    for item in memes.get("items", []):
        contexts = ", ".join(item.get("allowed_contexts", []))
        lines.append(f"| `{item['id']}` | {contexts} | `{item.get('path', '')}` |")
    lines += ["", "## Full warehouse index", "", "The complete machine-readable index with every item, label, tag, source and rights field is in the adjacent JSON report."]
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out)
    print(md)


if __name__ == "__main__":
    main()
