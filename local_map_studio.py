"""Local entrypoint for the reusable NASA war-map system."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

from engine.local_map_compiler import compile_script_file


ROOT = Path(__file__).resolve().parent


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def doctor() -> dict:
    files = {
        "nasa_master": ROOT / "library/maps/nasa/world.200401.3x21600x10800.jpg",
        "nasa_proxy": ROOT / "library/maps/nasa/world.200401.3x5400x2700.jpg",
        "nasa_manifest": ROOT / "library/maps/nasa/source.json",
        "natural_earth_10m": ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson",
        "natural_earth_manifest": ROOT / "library/maps/natural_earth/source.json",
        "meme_manifest": ROOT / "library/memes/original/manifest.json",
        "sfx_manifest": ROOT / "library/audio/original_sfx/manifest.json",
    }
    checks = {name: {"path": str(path), "exists": path.is_file(),
                     "bytes": path.stat().st_size if path.is_file() else 0}
              for name, path in files.items()}
    expected = {
        "nasa_master": "c2f2c80a352518cfea23d462dad6f6e778375ddd74bbec5786bcfc85cc49c61d",
        "nasa_proxy": "99f5faad74efe985fbf1714c8be7296ca9999759a1215b65f99b7f1df278dde5",
        "natural_earth_10m": "239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255",
    }
    for name, expected_hash in expected.items():
        path = files[name]
        actual = _hash(path) if path.is_file() else ""
        checks[name]["sha256"] = actual
        checks[name]["checksum_ok"] = actual.lower() == expected_hash
    tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe", "blender", "node")}
    configured_blender = os.environ.get("BLENDER_PATH")
    env_file = ROOT / ".env"
    if not configured_blender and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("BLENDER_PATH="):
                configured_blender = line.partition("=")[2].strip().strip('"')
                break
    if configured_blender and Path(configured_blender).is_file():
        tools["blender"] = configured_blender
    python_modules = {
        "Pillow": importlib.util.find_spec("PIL") is not None,
        "numpy": importlib.util.find_spec("numpy") is not None,
        "faster_whisper_optional": importlib.util.find_spec("faster_whisper") is not None,
        "vieneu": importlib.util.find_spec("vieneu") is not None,
    }
    required_ok = (all(item["exists"] for item in checks.values())
                   and all(item.get("checksum_ok", True) for item in checks.values())
                   and all(tools[name] for name in ("ffmpeg", "ffprobe", "blender", "node"))
                   and python_modules["Pillow"] and python_modules["numpy"])
    return {"status": "PASS" if required_ok else "FAIL", "assets": checks,
            "tools": tools, "python_modules": python_modules,
            "caption_note": ("word alignment ready" if python_modules["faster_whisper_optional"]
                             else "missing optional faster-whisper; captions must use supplied word timestamps")}


def compile_command(args) -> int:
    plan = compile_script_file(args.script, map_data_path=args.map_data,
                               strict_geometry=args.strict)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"plan": str(args.output), "renderable": plan["renderable"],
                      "missing_dependencies": plan["missing_dependencies"]},
                     ensure_ascii=False, indent=2))
    return 0 if plan["renderable"] or not args.strict else 2


def main() -> None:
    parser = argparse.ArgumentParser(description="Local NASA war-map compiler and doctor")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    compile_parser = sub.add_parser("compile")
    compile_parser.add_argument("--script", type=Path, required=True)
    compile_parser.add_argument("--map-data", type=Path)
    compile_parser.add_argument("--output", type=Path, required=True)
    compile_parser.add_argument("--strict", action="store_true",
                                help="fail when sourced factual geometry is missing")
    sample_parser = sub.add_parser("sample")
    sample_parser.add_argument("--output", type=Path,
                               default=ROOT / "output/local_map_capability")
    args = parser.parse_args()
    if args.command == "doctor":
        result = doctor()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["status"] == "PASS" else 2)
    if args.command == "compile":
        raise SystemExit(compile_command(args))
    command = [shutil.which("python") or "python", "-m", "engine.render_war_capability_samples",
               "--output", str(args.output)]
    raise SystemExit(subprocess.run(command, cwd=ROOT).returncode)


if __name__ == "__main__":
    main()

