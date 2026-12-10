"""Vendor the pinned flag-icons SVG set and build an offline provenance catalog."""
from __future__ import annotations

import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

from engine.script_country_flags import FLAG_ICONS_COMMIT


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "vendor" / "flag-icons"
ARCHIVE_URL = f"https://codeload.github.com/lipis/flag-icons/zip/{FLAG_ICONS_COMMIT}"


def main() -> None:
    request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "VEBAY/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        archive_bytes = response.read(30_000_000)
    archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    flags_dir = DEST / "flags" / "4x3"
    flags_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for entry in archive.infolist():
        parts = Path(entry.filename).parts
        if len(parts) != 4 or parts[1:3] != ("flags", "4x3") or not parts[3].endswith(".svg"):
            continue
        iso2 = Path(parts[3]).stem.upper()
        data = archive.read(entry)
        if not data.lstrip().startswith(b"<svg") and b"<svg" not in data[:1000]:
            raise ValueError(f"invalid SVG: {entry.filename}")
        (flags_dir / parts[3]).write_bytes(data)
        items.append({"iso_a2": iso2, "path": f"flags/4x3/{parts[3]}",
                      "sha256": hashlib.sha256(data).hexdigest(),
                      "source_url": f"https://raw.githubusercontent.com/lipis/flag-icons/{FLAG_ICONS_COMMIT}/flags/4x3/{parts[3]}",
                      "license": "MIT (flag-icons)"})
    if len(items) < 200:
        raise RuntimeError(f"expected full flag set, got {len(items)}")
    license_entry = next(item for item in archive.infolist() if Path(item.filename).name == "LICENSE")
    license_data = archive.read(license_entry)
    if b"MIT License" not in license_data:
        raise ValueError("unexpected flag license")
    (DEST / "LICENSE").write_bytes(license_data)
    geography = next(ROOT.glob("episodes/*/assets/natural_earth/ne_10m_admin_0_countries.geojson"), None)
    if geography:
        by_iso2 = {}
        for feature in json.loads(geography.read_text(encoding="utf-8"))["features"]:
            props = feature.get("properties") or {}
            iso2 = next((str(props.get(key)).upper() for key in ("ISO_A2", "ISO_A2_EH")
                         if len(str(props.get(key) or "")) == 2 and str(props.get(key)).isalpha()), None)
            if iso2:
                by_iso2[iso2] = {"iso_a3": props.get("ADM0_A3"),
                                 "name": props.get("ADMIN"), "name_vi": props.get("NAME_VI")}
        for item in items:
            item.update(by_iso2.get(item["iso_a2"], {}))
    catalog = {"schema": "vebay.flags.v1", "source_repo": "https://github.com/lipis/flag-icons",
               "commit": FLAG_ICONS_COMMIT, "license": "MIT", "count": len(items),
               "geography_source": geography.relative_to(ROOT).as_posix() if geography else None,
               "items": sorted(items, key=lambda item: item["iso_a2"])}
    (DEST / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Vendored {len(items)} SVG flags to {DEST}")


if __name__ == "__main__":
    main()
