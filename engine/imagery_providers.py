"""Licensed satellite imagery provider registry and deterministic resolver.

Provider facts are code-owned and trace back to official documentation.  The
Gemini director may choose among available provider IDs, but it never authors
URLs, licensing claims, zoom limits, credentials, or native resolution.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal


def _load_env_file() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_env_file()


Scale = Literal["earth", "continental", "regional", "city", "local"]


@dataclass(frozen=True)
class ImageryProvider:
    provider_id: str
    display_name: str
    access_mode: str
    tile_size: int
    min_zoom: int
    max_zoom: int
    tile_format: str
    tile_url: str | None
    metadata_url: str
    credential_env: str | None
    attribution: str
    license_status: str
    caching_policy: str
    commercial_usage: str
    availability: str
    allowed_scales: tuple[Scale, ...]
    programmatic: bool = True

    def public_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["credential_configured"] = bool(
            self.credential_env and os.environ.get(self.credential_env)
        )
        # Never expose a credential-bearing URL in plans, logs, or Gemini input.
        result["tile_url"] = None if self.credential_env else self.tile_url
        return result


PROVIDERS: dict[str, ImageryProvider] = {
    "nasa_gibs_blue_marble": ImageryProvider(
        provider_id="nasa_gibs_blue_marble",
        display_name="NASA GIBS Blue Marble",
        access_mode="official_nasa_wmts",
        tile_size=256,
        min_zoom=0,
        max_zoom=8,
        tile_format="jpeg",
        tile_url=(
            "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/"
            "BlueMarble_ShadedRelief_Bathymetry/default/"
            "GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg"
        ),
        metadata_url=(
            "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/1.0.0/"
            "WMTSCapabilities.xml"
        ),
        credential_env=None,
        attribution="NASA EOSDIS GIBS — Blue Marble Shaded Relief and Bathymetry",
        license_status="nasa_open_data_with_source_acknowledgement",
        caching_policy="episode cache of official NASA GIBS WMTS tiles",
        commercial_usage="follow NASA media usage guidelines and preserve attribution",
        availability="public_official_nasa_service",
        allowed_scales=("earth", "continental", "regional", "city", "local"),
    ),
    "nasa_bmng_legacy": ImageryProvider(
        provider_id="nasa_bmng_legacy",
        display_name="NASA Blue Marble Next Generation",
        access_mode="episode_local_verified_raster",
        tile_size=0,
        min_zoom=0,
        max_zoom=3,
        tile_format="jpg",
        tile_url=None,
        metadata_url="https://earthobservatory.nasa.gov/features/BlueMarble",
        credential_env=None,
        attribution="NASA Earth Observatory — Blue Marble Next Generation",
        license_status="source_manifest_required",
        caching_policy="episode-local verified copy",
        commercial_usage="follow NASA media usage guidelines and source manifest",
        availability="bundled_global_raster",
        allowed_scales=("earth", "continental"),
    ),
}


def provider_catalog() -> list[dict[str, Any]]:
    return [provider.public_dict() for provider in PROVIDERS.values()]


def provider(provider_id: str) -> ImageryProvider:
    try:
        return PROVIDERS[provider_id]
    except KeyError as exc:
        raise ValueError(f"unknown imagery provider: {provider_id}") from exc


def resolve_provider(*, visual_scale: Scale, requested_provider: str = "auto") -> dict[str, Any]:
    """Resolve an authorized provider without silently accepting low detail."""
    if visual_scale not in {"earth", "continental", "regional", "city", "local"}:
        raise ValueError(f"unsupported imagery visual scale: {visual_scale}")
    candidates = ([requested_provider] if requested_provider != "auto" else
                  ["nasa_gibs_blue_marble", "nasa_bmng_legacy"])
    blockers = []
    for provider_id in candidates:
        item = provider(provider_id)
        if visual_scale not in item.allowed_scales:
            blockers.append(f"{provider_id}: scale {visual_scale} is outside allowed coverage")
            continue
        if item.credential_env and not os.environ.get(item.credential_env):
            blockers.append(f"{provider_id}: missing {item.credential_env}")
            continue
        return {"status": "READY", "provider": item.public_dict(), "blockers": blockers}
    return {
        "status": "BLOCKED",
        "provider": None,
        "blockers": blockers,
        "missing_dependency": (
            "NASA GIBS imagery at the requested scale; reduce camera detail when the official "
            "NASA layer cannot supply enough native pixels"
        ),
    }
