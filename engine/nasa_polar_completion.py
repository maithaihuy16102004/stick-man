"""Complete missing Arctic pixels in NASA Blue Marble with NASA GIBS imagery.

The January equirectangular BMNG base has a uniform dark disk above about
85 degrees north. GIBS serves NASA Blue Marble shaded relief and bathymetry
in EPSG:3413. This
module reprojects only that polar disk into an episode-local texture and keeps
the original equirectangular raster everywhere else.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from PIL import Image


POLAR_BBOX = 4194304.0
POLAR_SIZE = 4096
POLAR_URL = "https://gibs.earthdata.nasa.gov/wms/epsg3413/best/wms.cgi?" + urlencode({
    "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.3.0",
    "LAYERS": "BlueMarble_ShadedRelief_Bathymetry", "CRS": "EPSG:3413",
    "BBOX": f"{-POLAR_BBOX:g},{-POLAR_BBOX:g},{POLAR_BBOX:g},{POLAR_BBOX:g}",
    "WIDTH": POLAR_SIZE, "HEIGHT": POLAR_SIZE, "FORMAT": "image/jpeg", "STYLES": "",
})
PATCH_VERSION = "nasa-gibs-arctic-bathymetry-3413-v1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _needs_arctic(shot_cameras: dict) -> bool:
    for camera in shot_cameras.values():
        if not isinstance(camera, dict) or str(camera.get("projection", "")).lower() == "globe":
            continue
        for name in ("framing_start", "framing_end"):
            framing = camera.get(name) or {}
            if isinstance(framing, dict) and float(framing.get("lat_max", -90)) >= 82:
                return True
        if max(float(camera.get("center_lat_start", -90)),
               float(camera.get("center_lat_end", -90))) >= 75:
            return True
    return False


def _has_polar_gap(source: Image.Image) -> bool:
    if source.width != 2 * source.height:
        return False
    row = max(1, round(source.height * .02))
    sample = np.asarray(source.crop((0, row, source.width, row + 2)).convert("RGB"), dtype=np.float32)
    return float(sample.std(axis=(0, 1)).max()) < 5 and float(sample.mean()) < 25


def _polar_source(cache_root: Path) -> Path:
    target = cache_root / "nasa_gibs_blue_marble_bathymetry_arctic_3413_4096.jpg"
    if not target.is_file():
        cache_root.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".download")
        try:
            with urlopen(POLAR_URL, timeout=45) as response, temporary.open("wb") as output:
                if response.headers.get_content_type() != "image/jpeg":
                    raise RuntimeError("NASA GIBS Arctic WMS did not return JPEG imagery")
                while block := response.read(1024 * 1024):
                    output.write(block)
            with Image.open(temporary) as image:
                if image.size != (POLAR_SIZE, POLAR_SIZE):
                    raise RuntimeError(f"NASA GIBS Arctic WMS returned {image.size}, expected 4096x4096")
                image.verify()
            os.replace(temporary, target)
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"NASA GIBS Arctic polar imagery unavailable: {exc}") from exc
    return target


def _reproject_cap(source: Image.Image, polar: Image.Image) -> Image.Image:
    width, height = source.size
    rows = int(np.ceil((90 - 82.5) / 180 * height))
    longitude = (np.arange(width, dtype=np.float64) + .5) * (2 * np.pi / width) - np.pi
    latitude = np.pi / 2 - (np.arange(rows, dtype=np.float64) + .5) * (np.pi / height)
    longitude = longitude[None, :]
    latitude = latitude[:, None]

    # EPSG:3413: WGS84 polar stereographic, true scale at 70 N, lon_0=-45.
    eccentricity = 0.08181919084262149
    true_scale = np.deg2rad(70.0)
    def conformal_t(phi):
        sine = np.sin(phi)
        return np.tan(np.pi / 4 - phi / 2) / (
            (1 - eccentricity * sine) / (1 + eccentricity * sine)
        ) ** (eccentricity / 2)
    scale_m = np.cos(true_scale) / np.sqrt(1 - eccentricity**2 * np.sin(true_scale)**2)
    radius = 6378137.0 * scale_m * conformal_t(latitude) / conformal_t(true_scale)
    angle = longitude + np.pi / 4
    x = radius * np.sin(angle)
    y = -radius * np.cos(angle)
    sample_x = np.clip((x + POLAR_BBOX) * POLAR_SIZE / (2 * POLAR_BBOX) - .5, 0, POLAR_SIZE - 1)
    sample_y = np.clip((POLAR_BBOX - y) * POLAR_SIZE / (2 * POLAR_BBOX) - .5, 0, POLAR_SIZE - 1)

    source_pixels = np.asarray(source.convert("RGB"), dtype=np.uint8).copy()
    polar_pixels = np.asarray(polar.convert("RGB"), dtype=np.uint8)
    x0 = sample_x.astype(np.int32)
    y0 = sample_y.astype(np.int32)
    x1 = np.minimum(x0 + 1, POLAR_SIZE - 1)
    y1 = np.minimum(y0 + 1, POLAR_SIZE - 1)
    dx = (sample_x - x0)[..., None]
    dy = (sample_y - y0)[..., None]
    sampled = (
        polar_pixels[y0, x0] * (1 - dx) * (1 - dy)
        + polar_pixels[y0, x1] * dx * (1 - dy)
        + polar_pixels[y1, x0] * (1 - dx) * dy
        + polar_pixels[y1, x1] * dx * dy
    )
    lat_degrees = np.rad2deg(latitude)
    blend = np.clip((lat_degrees - 82.5) / 2.0, 0, 1)
    blend = blend * blend * (3 - 2 * blend)
    source_pixels[:rows] = np.clip(
        source_pixels[:rows] * (1 - blend[..., None]) + sampled * blend[..., None], 0, 255
    ).astype(np.uint8)
    return Image.fromarray(source_pixels, "RGB")


def _sync_nasa_source_manifest(nasa_dir: Path, extra_paths: tuple[Path, ...]) -> None:
    """Record generated Arctic completion files in assets/nasa/source.json so artifact provenance passes."""
    src_json = nasa_dir / "source.json"
    if not src_json.is_file():
        return
    try:
        payload = json.loads(src_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    files_list = [dict(f) for f in (payload.get("files") or []) if isinstance(f, dict)]
    by_path = {Path(str(f.get("path") or "")).name: f for f in files_list}
    changed = False
    for p in extra_paths:
        if not p.is_file():
            continue
        sha = _sha256(p)
        rel_str = p.relative_to(nasa_dir.parents[1]).as_posix()
        cur = by_path.get(p.name)
        if cur is None or cur.get("sha256") != sha or cur.get("path") != rel_str:
            entry = {
                "path": rel_str,
                "sha256": sha,
                "url": POLAR_URL,
                "license": "NASA Open Data / Blue Marble Next Generation",
                "derived_from": PATCH_VERSION,
            }
            if p.name in by_path:
                idx = next(i for i, f in enumerate(files_list) if Path(str(f.get("path") or "")).name == p.name)
                files_list[idx] = entry
            else:
                files_list.append(entry)
            by_path[p.name] = entry
            changed = True
    if changed:
        payload["files"] = files_list
        src_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def complete_arctic_if_needed(folder: Path, source: Path, shot_cameras: dict) -> Path:
    nasa_dir = folder / "assets" / "nasa"
    output = nasa_dir / "polar_completed_earth.jpg"
    manifest = output.with_suffix(".json")
    existing_extras = tuple(p for p in (output, manifest) if p.is_file())
    if existing_extras:
        _sync_nasa_source_manifest(nasa_dir, existing_extras)
    if not _needs_arctic(shot_cameras):
        return source
    with Image.open(source) as image:
        if not _has_polar_gap(image):
            return source
        cache_root = folder.parents[1] / "cache"
        polar_path = _polar_source(cache_root)
        source_hash = _sha256(source)
        polar_hash = _sha256(polar_path)
        expected = {"method": PATCH_VERSION, "source_sha256": source_hash,
                    "polar_sha256": polar_hash, "polar_source_url": POLAR_URL}
        if output.is_file() and manifest.is_file():
            try:
                existing = json.loads(manifest.read_text(encoding="utf-8"))
                if all(existing.get(key) == value for key, value in expected.items()) and \
                        existing.get("output_sha256") == _sha256(output):
                    _sync_nasa_source_manifest(output.parent, (output, manifest))
                    return output
            except (OSError, ValueError):
                pass
        with Image.open(polar_path) as polar:
            completed = _reproject_cap(image, polar)
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(".tmp.jpg")
        completed.save(temporary, "JPEG", quality=95, subsampling=0)
        os.replace(temporary, output)
        expected.update({"output_sha256": _sha256(output),
                         "source_path": str(source), "polar_source_path": str(polar_path),
                         "latitude_patch": "82.5-90 N; full NASA GIBS at 84.5 N"})
        manifest.write_text(json.dumps(expected, ensure_ascii=False, indent=2), encoding="utf-8")
        _sync_nasa_source_manifest(output.parent, (output, manifest))
        return output
