"""Single-command automated multi-platform publishing orchestrator & deduplication ledger."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.viral_pack_builder import SAFE_UPLOAD_MIB, derive_viral_pack_from_episode
from tools.youtube_publisher import (
    get_authenticated_service,
    publish_video,
    resolve_auth_paths,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY_PATH = REPO_ROOT / ".vebay" / "published_history.json"


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a media artifact."""
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_history(history_path: Path = DEFAULT_HISTORY_PATH) -> dict[str, Any]:
    """Load persistent publishing deduplication ledger."""
    if not history_path.exists():
        return {"episodes": {}}
    return json.loads(history_path.read_text(encoding="utf-8"))


def save_history(history: dict[str, Any], history_path: Path = DEFAULT_HISTORY_PATH) -> Path:
    """Persist publishing deduplication ledger."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
    return history_path


def is_already_published(
    history: dict[str, Any], episode_id: str, mp4_sha256: str, platform: str
) -> dict[str, Any] | None:
    """Return existing platform record if episode_id or mp4_sha256 was already published."""
    episodes = history.get("episodes") or {}
    if episode_id in episodes and episodes[episode_id].get(platform):
        return episodes[episode_id]
    for rec in episodes.values():
        if rec.get("mp4_sha256") == mp4_sha256 and rec.get(platform):
            return rec
    return None


def record_publication(
    history_path: Path,
    *,
    episode_id: str,
    mp4_sha256: str,
    youtube: dict[str, Any] | None = None,
    tiktok: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record or update published URLs and metadata in deduplication ledger."""
    history = load_history(history_path)
    episodes = history.setdefault("episodes", {})
    entry = dict(episodes.get(episode_id) or {"episode_id": episode_id})
    entry["mp4_sha256"] = mp4_sha256
    entry["updated_at"] = datetime.now(timezone.utc).isoformat()
    if youtube:
        entry["youtube"] = youtube
    if tiktok:
        entry["tiktok"] = tiktok
    episodes[episode_id] = entry
    save_history(history, history_path)
    return entry


def stage_tiktok_bundle(
    pack: dict[str, Any], stage_dir: Path
) -> dict[str, str]:
    """Copy TikTok-ready MP4 (<=46 MiB) and custom cover PNG to browser_sandbox/uploads."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    tiktok_mp4 = Path(pack["tiktok_mp4"])
    cover_png = Path(pack["thumbnail"])
    max_bytes = int(50 * 1024 * 1024)
    if tiktok_mp4.stat().st_size > max_bytes:
        raise ValueError(
            f"TikTok MP4 {tiktok_mp4} exceeds 50 MiB browser upload cap ({tiktok_mp4.stat().st_size} bytes)."
        )
    dst_mp4 = stage_dir / tiktok_mp4.name
    dst_cover = stage_dir / cover_png.name
    shutil.copy2(tiktok_mp4, dst_mp4)
    shutil.copy2(cover_png, dst_cover)
    return {"tiktok_mp4_name": dst_mp4.name, "cover_name": dst_cover.name}


def download_from_drive(file_id: str, dest_dir: Path) -> Path:
    """Download an episode artifact from Google Drive via sanctioned gdrive CLI."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    info = subprocess.run(
        ["gdrive", "readonly", "info", file_id],
        capture_output=True,
        text=True,
        check=True,
    )
    name = f"{file_id}.mp4"
    for line in info.stdout.splitlines():
        if line.lower().startswith("name:"):
            name = line.split(":", 1)[1].strip() or name
            break
    out_path = dest_dir / name
    subprocess.run(
        ["gdrive", "readonly", "download", file_id, "--out", str(out_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return out_path


def run_episode_pipeline(
    episode_dir: Path,
    *,
    video_path: Path | None = None,
    history_path: Path = DEFAULT_HISTORY_PATH,
    tiktok_stage_dir: Path | None = None,
    privacy: str = "public",
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Build viral pack, stage TikTok assets, and publish YouTube via API if authorized."""
    pack_file = episode_dir / "publish_pack.json"
    if pack_file.exists():
        pack = json.loads(pack_file.read_text(encoding="utf-8-sig"))
    else:
        pack = derive_viral_pack_from_episode(
            episode_dir, video_path=video_path, prepare_tiktok_mp4=True
        )

    master_mp4 = Path(pack["master_mp4"])
    mp4_sha256 = compute_sha256(master_mp4)
    episode_id = episode_dir.name
    history = load_history(history_path)

    staged = None
    if tiktok_stage_dir:
        staged = stage_tiktok_bundle(pack, tiktok_stage_dir)

    dup_yt = None if force else is_already_published(history, episode_id, mp4_sha256, "youtube")
    yt_result: dict[str, Any]
    if dup_yt:
        yt_result = {"status": "skipped_duplicate", "existing": dup_yt["youtube"]}
    elif dry_run:
        yt_result = {"status": "dry_run_ready", "title": pack["youtube"]["title"]}
    else:
        cs, tk = resolve_auth_paths()
        if not (cs.exists() and tk.exists()):
            yt_result = {
                "status": "blocked_oauth_missing",
                "client_secrets_exists": cs.exists(),
                "token_exists": tk.exists(),
                "next_step": f"Place Desktop OAuth JSON at {cs} and run `python -m tools.youtube_publisher auth`.",
            }
        else:
            yt, media_cls = get_authenticated_service(cs, tk)
            yt_cfg = pack["youtube"]
            receipt = publish_video(
                yt,
                media_cls,
                video_path=master_mp4,
                title=yt_cfg["title"],
                description=yt_cfg["description"],
                tags=yt_cfg["tags"],
                thumbnail_path=Path(pack["thumbnail"]),
                playlist=yt_cfg.get("playlist", ""),
                comment_text=yt_cfg.get("pinned_comment", ""),
                privacy_status=privacy,
                category_id=str(yt_cfg.get("category_id", "27")),
                language=str(yt_cfg.get("language", "vi")),
                made_for_kids=bool(yt_cfg.get("made_for_kids", False)),
            )
            record_publication(
                history_path,
                episode_id=episode_id,
                mp4_sha256=mp4_sha256,
                youtube=receipt,
            )
            yt_result = {"status": "published", "receipt": receipt}

    report = {
        "episode_id": episode_id,
        "mp4_sha256": mp4_sha256,
        "pack_path": str(episode_dir / "publish_pack.json"),
        "thumbnail": pack["thumbnail"],
        "tiktok_mp4": pack["tiktok_mp4"],
        "tiktok_staged": staged,
        "tiktok_caption_body": pack["tiktok"]["caption_body"],
        "tiktok_hashtags": pack["tiktok"]["hashtags"],
        "youtube": yt_result,
    }
    rep_dir = episode_dir / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "publish_all_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Automated VEBAY multi-platform publisher.")
    p.add_argument("--history", type=Path, default=DEFAULT_HISTORY_PATH)
    sub = p.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Build pack, stage TikTok, and publish to YouTube.")
    run_p.add_argument("--episode-dir", type=Path, required=True)
    run_p.add_argument("--video", type=Path)
    run_p.add_argument("--tiktok-stage-dir", type=Path)
    run_p.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    run_p.add_argument("--force", action="store_true")
    run_p.add_argument("--dry-run", action="store_true")

    rec_p = sub.add_parser("record", help="Record an already-published episode in the ledger.")
    rec_p.add_argument("--episode-dir", type=Path, required=True)
    rec_p.add_argument("--youtube-url")
    rec_p.add_argument("--tiktok-url")

    sub.add_parser("status", help="Print published episodes ledger.")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    if args.cmd == "status":
        print(json.dumps(load_history(args.history), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "record":
        pack = json.loads((args.episode_dir / "publish_pack.json").read_text(encoding="utf-8-sig"))
        sha = compute_sha256(Path(pack["master_mp4"]))
        yt_rec = {"shorts_url": args.youtube_url} if args.youtube_url else None
        tt_rec = {"url": args.tiktok_url} if args.tiktok_url else None
        entry = record_publication(
            args.history, episode_id=args.episode_dir.name, mp4_sha256=sha, youtube=yt_rec, tiktok=tt_rec
        )
        print(json.dumps(entry, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "run":
        rep = run_episode_pipeline(
            args.episode_dir,
            video_path=args.video,
            history_path=args.history,
            tiktok_stage_dir=args.tiktok_stage_dir,
            privacy=args.privacy,
            force=args.force,
            dry_run=args.dry_run,
        )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
