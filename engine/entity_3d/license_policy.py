"""Strict fail-closed provenance and license policy enforcement for V23 3D."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from . import EntityAsset

ROOT = Path(__file__).resolve().parents[2]

_FORBIDDEN_LICENSE_RE = re.compile(
    r"(?<![a-z0-9])(nc|nd|non[-_ ]?commercial|no[-_ ]?deriv\w*|unknown|proprietary|restricted|nasa[-_ ]?3d[-_ ]?pd|all[-_ ]?rights[-_ ]?reserved)(?![a-z0-9])",
    re.IGNORECASE,
)
_VISIBLE_CREDIT_RE = re.compile(
    r"(?<![a-z0-9])(cc[-_ ]?by(?:[-_ ]?sa|[-_ ]?\d\.\d)?|odbl|by[-_ ]?sa|in[-_ ]?video[-_ ]?attribution)(?![a-z0-9])",
    re.IGNORECASE,
)
ALLOWED_QUARANTINE_STATUSES = {"approved", "verified_cc0"}
ALLOWED_ENTITY_LICENSES_ZERO_CREDIT = {
    "cc0-1.0",
    "cc0",
    "public-domain-verified",
    "mit",
}
ALLOWED_ENTITY_LICENSES_WITH_CREDIT = ALLOWED_ENTITY_LICENSES_ZERO_CREDIT | {
    "cc-by-4.0",
    "nasa-media-guidelines-verified",
}
ALLOWED_GEO_PROVIDERS_ZERO_CREDIT = {
    "nasa_bmng_legacy",
    "nasa_gibs_blue_marble",
    "natural_earth_v512",
    "flag_icons_mit",
}
ALLOWED_GEO_LICENSES_ZERO_CREDIT = {
    "nasa_open_data_no_endorsement",
    "public domain",
    "public-domain",
    "cc0-1.0",
    "mit",
}
BLOCKED_PROVIDERS_WITHOUT_IN_VIDEO_CREDIT = {
    "google_photorealistic_3d_tiles",
    "cesium_ion",
    "cesium_world_terrain",
    "osm_odbl",
    "openstreetmap",
    "sketchfab_cc_by",
    "wikimedia_cc_by",
}
FORBIDDEN_BRAND_STRINGS = (
    "a350",
    "a380",
    "airbus",
    "boeing",
    "yang ming",
    "yangming",
    "zim",
    "maersk",
    "msc",
    "evergreen",
    "cosco",
    "hapag",
    "cma cgm",
    "cma_cgm",
)

MIN_HERO_QUALITY_SCORE = 75.0


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class LicensePolicyError(PermissionError):
    """Raised when an asset or map source violates commercial, brand, or attribution policy."""


class LicensePolicyEngine:
    """Evaluates 3D assets and geospatial providers fail-closed."""

    def __init__(self, *, in_video_attribution: bool = False, root: Path = ROOT) -> None:
        self.in_video_attribution = bool(in_video_attribution)
        self.root = Path(root)

    def _resolve_contained_3d_asset_path(self, rel_path: str, asset_id: str) -> Path:
        raw = str(rel_path or "").strip()
        if not raw or ":" in raw or raw.startswith(("/", "\\")):
            raise LicensePolicyError(f"asset {asset_id} model_rel_path must be a safe relative path under assets/3d: {rel_path!r}")
        rel_obj = Path(raw)
        if rel_obj.is_absolute() or ".." in rel_obj.parts:
            raise LicensePolicyError(f"asset {asset_id} model_rel_path escapes containment: {rel_path!r}")

        root_res = self.root.resolve()
        approved_3d_root = (root_res / "assets" / "3d").resolve()
        candidate = self.root / rel_obj
        for ancestor in (candidate, candidate.parent, *candidate.parents):
            if ancestor.exists() and (
                ancestor.is_symlink() or bool(getattr(ancestor.lstat(), "st_reparse_tag", 0))
            ):
                raise LicensePolicyError(f"asset {asset_id} path contains symlink/reparse point: {ancestor}")
            if ancestor.resolve() == root_res or ancestor == ancestor.parent:
                break

        resolved = candidate.resolve()
        if resolved == approved_3d_root or not resolved.is_relative_to(approved_3d_root):
            raise LicensePolicyError(
                f"asset {asset_id} path {resolved} escapes approved 3D root {approved_3d_root}"
            )
        if resolved.suffix.lower() != ".glb":
            raise LicensePolicyError(f"asset {asset_id} must reference a .glb file, got {resolved.name}")
        return resolved

    def validate_entity_asset(
        self,
        asset: EntityAsset | dict[str, Any],
        *,
        intended_role: str = "hero",
        verify_checksum: bool = True,
    ) -> EntityAsset:
        record = EntityAsset(**asset) if isinstance(asset, dict) else asset
        q_status = str(record.quarantine_status or "").strip().lower()
        if q_status not in ALLOWED_QUARANTINE_STATUSES:
            raise LicensePolicyError(
                f"asset {record.asset_id} has non-approved quarantine_status={record.quarantine_status!r}"
            )

        lic_lower = record.license_id.strip().lower()
        allowed_lics = (
            ALLOWED_ENTITY_LICENSES_WITH_CREDIT
            if self.in_video_attribution
            else ALLOWED_ENTITY_LICENSES_ZERO_CREDIT
        )
        if not lic_lower or _FORBIDDEN_LICENSE_RE.search(lic_lower) or lic_lower not in allowed_lics:
            raise LicensePolicyError(
                f"asset {record.asset_id} license {record.license_id!r} is outside strict allowlist"
            )
        if not record.commercial_allowed:
            raise LicensePolicyError(f"asset {record.asset_id} is not commercially cleared")

        provider_lower = record.source_provider.strip().lower()
        if provider_lower in BLOCKED_PROVIDERS_WITHOUT_IN_VIDEO_CREDIT and not self.in_video_attribution:
            raise LicensePolicyError(
                f"asset {record.asset_id} provider {record.source_provider} requires visible attribution while in_video_attribution=false"
            )

        requires_credit = bool(record.attribution_required_in_video) or bool(
            _VISIBLE_CREDIT_RE.search(lic_lower)
        )
        if requires_credit and not self.in_video_attribution:
            raise LicensePolicyError(
                f"asset {record.asset_id} ({record.license_id}) requires visible in-video credit, forbidden when in_video_attribution=false"
            )

        if record.has_brand_logo:
            raise LicensePolicyError(f"asset {record.asset_id} rejected: carries corporate brand/logo")

        raw_searchable = " ".join(
            [
                record.asset_id,
                record.category,
                record.attribution_text,
                record.model_rel_path,
                record.license_notes,
            ]
        ).lower()
        norm_searchable = re.sub(r"[_-]+", " ", raw_searchable)
        brand_hits = [
            tok for tok in FORBIDDEN_BRAND_STRINGS
            if tok in raw_searchable or tok in norm_searchable
        ]
        if brand_hits:
            raise LicensePolicyError(f"asset {record.asset_id} rejected for brand tokens: {brand_hits}")

        if intended_role == "hero" and (
            record.documentary_fit.strip().lower() != "high" or "quaternius" in provider_lower
        ):
            raise LicensePolicyError(
                f"asset {record.asset_id} (provider={record.source_provider}, fit={record.documentary_fit}) cannot be used as hero asset"
            )

        if not record.source_url or not record.checksum_sha256:
            raise LicensePolicyError(f"asset {record.asset_id} missing source_url or checksum_sha256")

        score = float((record.quality_scores or {}).get("weighted_total", 0.0))
        min_score = MIN_HERO_QUALITY_SCORE if intended_role == "hero" else 60.0
        if score < min_score:
            raise LicensePolicyError(f"asset {record.asset_id} quality score {score} < {min_score}")

        glb_path = self._resolve_contained_3d_asset_path(record.model_rel_path, record.asset_id)
        lod_paths: dict[str, Path] = {}
        for lod_key, lod_rel in (record.lod_variants or {}).items():
            if lod_rel:
                lod_paths[str(lod_key)] = self._resolve_contained_3d_asset_path(str(lod_rel), record.asset_id)

        lod_checksums = {
            str(k): str(v or "").strip().lower()
            for k, v in (record.lod_checksums_sha256 or {}).items()
        }
        for lod_key in lod_paths:
            expected_lod_sha = lod_checksums.get(lod_key, "")
            if not re.fullmatch(r"[0-9a-f]{64}", expected_lod_sha):
                raise LicensePolicyError(
                    f"asset {record.asset_id} missing or invalid lod_checksums_sha256[{lod_key!r}]"
                )

        if verify_checksum:
            if not glb_path.is_file():
                raise FileNotFoundError(f"3D GLB asset missing: {glb_path}")
            actual_sha = _sha256_file(glb_path)
            if actual_sha != record.checksum_sha256.lower():
                raise ValueError(f"3D asset SHA-256 mismatch for {record.asset_id}: {actual_sha} != {record.checksum_sha256}")
            for lod_key, lod_path in lod_paths.items():
                if not lod_path.is_file():
                    raise FileNotFoundError(f"3D LOD GLB asset missing ({lod_key}): {lod_path}")
                actual_lod_sha = _sha256_file(lod_path)
                expected_lod_sha = lod_checksums[lod_key]
                if actual_lod_sha != expected_lod_sha:
                    raise ValueError(
                        f"3D LOD asset SHA-256 mismatch for {record.asset_id}[{lod_key}]: {actual_lod_sha} != {expected_lod_sha}"
                    )

        return record

    def validate_geospatial_source(self, source: dict[str, Any]) -> dict[str, Any]:
        pid = str(source.get("provider_id") or "").strip().lower()
        lic = str(source.get("license_id") or source.get("license_status") or "").strip().lower()
        req_visible = bool(source.get("requires_visible_credit", False)) or bool(
            _VISIBLE_CREDIT_RE.search(lic)
        )
        if not pid or not lic or _FORBIDDEN_LICENSE_RE.search(lic):
            raise LicensePolicyError(f"disallowed geospatial provider {pid!r} ({lic})")
        if pid in BLOCKED_PROVIDERS_WITHOUT_IN_VIDEO_CREDIT and not self.in_video_attribution:
            raise LicensePolicyError(
                f"geospatial provider {pid} requires visible attribution and cannot run when in_video_attribution=false"
            )
        if req_visible and not self.in_video_attribution:
            raise LicensePolicyError(
                f"geospatial source {pid} requires visible attribution while in_video_attribution=false"
            )
        if not self.in_video_attribution and (
            pid not in ALLOWED_GEO_PROVIDERS_ZERO_CREDIT or lic not in ALLOWED_GEO_LICENSES_ZERO_CREDIT
        ):
            raise LicensePolicyError(
                f"geospatial source {pid!r} ({lic}) is outside zero-credit allowlist"
            )
        return dict(source)

    def write_provenance_reports(
        self,
        *,
        out_dir: Path,
        assets: list[EntityAsset],
        map_sources: list[dict[str, Any]],
        episode_id: str,
    ) -> dict[str, Path]:
        validated_assets = [self.validate_entity_asset(a, intended_role=a.role, verify_checksum=True) for a in assets]
        validated_maps = [self.validate_geospatial_source(s) for s in map_sources]
        out_dir.mkdir(parents=True, exist_ok=True)

        p_3d = out_dir / "3d_asset_provenance.json"
        p_map = out_dir / "map_data_provenance.json"
        p_txt = out_dir / "attribution_description.txt"

        p_3d.write_text(
            json.dumps(
                {
                    "schema": "vebay.3d-provenance.v1",
                    "episode_id": episode_id,
                    "in_video_attribution": self.in_video_attribution,
                    "policy_note": "Zero-on-screen credit mode uses only CC0/original self-authored PBR GLBs and public-domain / NASA media-compliant data.",
                    "assets": [a.to_dict() for a in validated_assets],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        p_map.write_text(
            json.dumps(
                {
                    "schema": "vebay.map-provenance.v1",
                    "episode_id": episode_id,
                    "in_video_attribution": self.in_video_attribution,
                    "engine": {
                        "name": "CesiumJS 1.148.0",
                        "license": "Apache-2.0",
                        "cesium_ion_enabled": False,
                        "terrain_provider": "Cesium.EllipsoidTerrainProvider (WGS84 mathematical ellipsoid) + Natural Earth 1:10m coastal bathymetry/relief extrusion",
                    },
                    "providers": validated_maps,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        lines = [
            f"VEBAY V23 Source & Attribution Summary — {episode_id}",
            f"in_video_attribution={str(self.in_video_attribution).lower()}",
            "",
            "Geospatial Engine & Layers:",
            "- Rendering Engine: CesiumJS 1.148.0 (Apache-2.0; Cesium ion data disabled)",
            "- Ellipsoid & Coastal Geometry: WGS84 Mathematical Ellipsoid + Natural Earth 1:10m Admin-0 Countries & Bathymetry (Public domain)",
        ]
        for ms in validated_maps:
            lines.append(f"- {ms.get('display_name', ms.get('provider_id'))}: {ms.get('attribution_text', ms.get('attribution', ''))} [{ms.get('license_id', ms.get('license_status', ''))}]")
        lines += ["", "3D Models & Materials:"]
        for asset in validated_assets:
            lines.append(f"- {asset.asset_id}: {asset.attribution_text} [{asset.license_id}, sha256={asset.checksum_sha256[:12]}]")
        p_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return {
            "asset_provenance": p_3d,
            "map_provenance": p_map,
            "attribution_description": p_txt,
        }


def load_approved_registry(registry_path: Path = ROOT / "assets" / "3d" / "registry.json") -> dict[str, EntityAsset]:
    if not registry_path.is_file():
        raise FileNotFoundError(f"3D asset registry missing: {registry_path}")
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    out: dict[str, EntityAsset] = {}
    for row in data.get("assets") or []:
        asset = EntityAsset(**row)
        out[asset.asset_id] = asset
    return out
