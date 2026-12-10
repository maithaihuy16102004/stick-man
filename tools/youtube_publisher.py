"""Official YouTube Data API v3 publisher & updater for VEBAY episodes."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

from tools.thumbnail_generator import YOUTUBE_MAX_THUMBNAIL_BYTES
from tools.viral_pack_builder import (
    normalize_youtube_tags,
    sanitize_youtube_description,
    sanitize_youtube_title,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_AUTH_DIR = REPO_ROOT / ".vebay" / "youtube"
DEFAULT_CLIENT_SECRETS = DEFAULT_AUTH_DIR / "client_secrets.json"
DEFAULT_TOKEN_PATH = DEFAULT_AUTH_DIR / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _import_google_libs() -> tuple[Any, Any, Any, Any]:
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError as exc:
        raise RuntimeError(
            "Missing YouTube API dependencies. Install with: "
            "pip install google-api-python-client google-auth-oauthlib"
        ) from exc
    return Request, Credentials, InstalledAppFlow, (build, MediaFileUpload)


def resolve_auth_paths(
    client_secrets: Path | None = None, token_path: Path | None = None
) -> tuple[Path, Path]:
    """Resolve client_secrets.json and token.json outside tracked source control."""
    cs = client_secrets or Path(os.environ.get("VEBAY_YOUTUBE_CLIENT_SECRETS") or DEFAULT_CLIENT_SECRETS)
    tk = token_path or Path(os.environ.get("VEBAY_YOUTUBE_TOKEN") or DEFAULT_TOKEN_PATH)
    return cs, tk


def run_oauth_flow(client_secrets: Path, token_path: Path) -> Path:
    """Perform one-time desktop browser OAuth consent and persist refresh token."""
    if not client_secrets.exists():
        raise FileNotFoundError(
            f"OAuth client secrets not found at {client_secrets}. "
            "Download Desktop App OAuth JSON from Google Cloud Console (YouTube Data API v3)."
        )
    _, _, InstalledAppFlow, _ = _import_google_libs()
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
    creds = flow.run_local_server(port=0)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return token_path


def get_authenticated_service(client_secrets: Path, token_path: Path) -> tuple[Any, Any]:
    """Load, refresh if needed, and return an authenticated YouTube Data API v3 client."""
    Request, Credentials, _, (build, MediaFileUpload) = _import_google_libs()
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json(), encoding="utf-8")
        else:
            raise RuntimeError(
                f"YouTube OAuth token missing or invalid at {token_path}. "
                "Run `python tools/youtube_publisher.py auth` once to authorize."
            )
    return build("youtube", "v3", credentials=creds), MediaFileUpload


def wait_for_processing(
    youtube: Any,
    video_id: str,
    *,
    timeout_s: float = 600.0,
    poll_interval_s: float = 5.0,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Poll videos.list until processingDetails.processingStatus reaches 'succeeded'."""
    deadline = time.monotonic() + timeout_s
    last_status = "unknown"
    while True:
        resp = youtube.videos().list(part="processingDetails,status", id=video_id).execute()
        items = resp.get("items") or []
        if items:
            proc = items[0].get("processingDetails") or {}
            last_status = str(proc.get("processingStatus") or "unknown")
            if last_status == "succeeded":
                return items[0]
            if last_status in {"failed", "terminated"}:
                raise RuntimeError(f"YouTube processing failed for {video_id}: {proc}")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for YouTube processing ({video_id}, last={last_status})")
        sleep_fn(poll_interval_s)


def find_or_create_playlist(
    youtube: Any, title: str, *, privacy_status: str = "public"
) -> str:
    """Return existing channel playlist ID matching title, or create a new one."""
    page_token: str | None = None
    target_norm = title.strip().casefold()
    while True:
        resp = youtube.playlists().list(
            part="snippet", mine=True, maxResults=50, pageToken=page_token
        ).execute()
        for item in resp.get("items") or []:
            pl_title = str((item.get("snippet") or {}).get("title") or "").strip()
            if pl_title.casefold() == target_norm:
                return str(item["id"])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    created = youtube.playlists().insert(
        part="snippet,status",
        body={
            "snippet": {"title": title.strip(), "defaultLanguage": "vi"},
            "status": {"privacyStatus": privacy_status},
        },
    ).execute()
    return str(created["id"])


def add_video_to_playlist(youtube: Any, playlist_id: str, video_id: str) -> str | None:
    """Add video_id to playlist_id if not already present."""
    page_token: str | None = None
    while True:
        resp = youtube.playlistItems().list(
            part="snippet", playlistId=playlist_id, maxResults=50, pageToken=page_token
        ).execute()
        for item in resp.get("items") or []:
            res_id = ((item.get("snippet") or {}).get("resourceId") or {}).get("videoId")
            if res_id == video_id:
                return str(item["id"])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    added = youtube.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            }
        },
    ).execute()
    return str(added["id"])


def post_top_comment(youtube: Any, video_id: str, comment_text: str) -> str:
    """Post a top-level comment on video_id."""
    resp = youtube.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {"snippet": {"textOriginal": comment_text}},
            }
        },
    ).execute()
    return str(resp["id"])


def _validate_thumbnail(thumbnail_path: Path | None) -> Path | None:
    if not thumbnail_path:
        return None
    if not thumbnail_path.exists():
        raise FileNotFoundError(f"Thumbnail file not found: {thumbnail_path}")
    size = thumbnail_path.stat().st_size
    if size > YOUTUBE_MAX_THUMBNAIL_BYTES:
        raise ValueError(
            f"Thumbnail {thumbnail_path} is {size} bytes, exceeding YouTube 2 MiB limit."
        )
    return thumbnail_path


def publish_video(
    youtube: Any,
    media_upload_cls: Any,
    *,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str] | str,
    thumbnail_path: Path | None = None,
    playlist: str = "",
    comment_text: str = "",
    privacy_status: str = "public",
    category_id: str = "27",
    language: str = "vi",
    made_for_kids: bool = False,
    poll_timeout_s: float = 600.0,
    poll_interval_s: float = 5.0,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Upload MP4, wait for processing, attach thumbnail, add to playlist, and comment."""
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    thumb = _validate_thumbnail(thumbnail_path)

    clean_title = sanitize_youtube_title(title)
    clean_desc = sanitize_youtube_description(description)
    clean_tags = normalize_youtube_tags(tags)

    body = {
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": clean_tags,
            "categoryId": category_id,
            "defaultLanguage": language,
            "defaultAudioLanguage": language,
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": made_for_kids,
        },
    }

    media = media_upload_cls(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    video_id = str(resp["id"])

    wait_for_processing(
        youtube,
        video_id,
        timeout_s=poll_timeout_s,
        poll_interval_s=poll_interval_s,
        sleep_fn=sleep_fn,
    )

    thumb_applied = False
    if thumb:
        mime = "image/png" if thumb.suffix.lower() == ".png" else "image/jpeg"
        youtube.thumbnails().set(
            videoId=video_id, media_body=media_upload_cls(str(thumb), mimetype=mime)
        ).execute()
        thumb_applied = True

    playlist_id = None
    if playlist.strip():
        playlist_id = find_or_create_playlist(youtube, playlist.strip(), privacy_status="public")
        add_video_to_playlist(youtube, playlist_id, video_id)

    comment_id = None
    if comment_text.strip() and privacy_status == "public":
        comment_id = post_top_comment(youtube, video_id, comment_text.strip())

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://youtube.com/shorts/{video_id}",
        "privacy_status": privacy_status,
        "thumbnail_applied": thumb_applied,
        "playlist_id": playlist_id,
        "comment_id": comment_id,
        "title": clean_title,
        "tag_count": len(clean_tags),
    }


def update_existing_video(
    youtube: Any,
    media_upload_cls: Any,
    *,
    video_id: str,
    title: str | None = None,
    description: str | None = None,
    tags: list[str] | str | None = None,
    thumbnail_path: Path | None = None,
    playlist: str = "",
    comment_text: str = "",
    privacy_status: str | None = None,
    category_id: str | None = None,
    language: str | None = None,
    made_for_kids: bool | None = None,
    poll_timeout_s: float = 300.0,
    poll_interval_s: float = 5.0,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Update metadata/privacy, apply custom thumbnail, playlist, and comment on an existing video ID."""
    thumb = _validate_thumbnail(thumbnail_path)
    existing = youtube.videos().list(part="snippet,status,processingDetails", id=video_id).execute()
    items = existing.get("items") or []
    if not items:
        raise ValueError(f"Video ID {video_id!r} not found on authenticated channel.")

    cur_snippet = dict(items[0].get("snippet") or {})
    cur_status = dict(items[0].get("status") or {})

    if title is not None:
        cur_snippet["title"] = sanitize_youtube_title(title)
    if description is not None:
        cur_snippet["description"] = sanitize_youtube_description(description)
    if tags is not None:
        cur_snippet["tags"] = normalize_youtube_tags(tags)
    if category_id is not None:
        cur_snippet["categoryId"] = category_id
    if language is not None:
        cur_snippet["defaultLanguage"] = language
        cur_snippet["defaultAudioLanguage"] = language

    if privacy_status is not None:
        cur_status["privacyStatus"] = privacy_status
    if made_for_kids is not None:
        cur_status["selfDeclaredMadeForKids"] = made_for_kids

    youtube.videos().update(
        part="snippet,status",
        body={
            "id": video_id,
            "snippet": {
                "title": cur_snippet["title"],
                "description": cur_snippet.get("description", ""),
                "tags": cur_snippet.get("tags", []),
                "categoryId": cur_snippet.get("categoryId", "27"),
                "defaultLanguage": cur_snippet.get("defaultLanguage", "vi"),
                "defaultAudioLanguage": cur_snippet.get("defaultAudioLanguage", "vi"),
            },
            "status": {
                "privacyStatus": cur_status.get("privacyStatus", "private"),
                "selfDeclaredMadeForKids": bool(cur_status.get("selfDeclaredMadeForKids", False)),
            },
        },
    ).execute()

    proc_status = str((items[0].get("processingDetails") or {}).get("processingStatus") or "unknown")
    if proc_status != "succeeded":
        wait_for_processing(
            youtube,
            video_id,
            timeout_s=poll_timeout_s,
            poll_interval_s=poll_interval_s,
            sleep_fn=sleep_fn,
        )

    thumb_applied = False
    if thumb:
        mime = "image/png" if thumb.suffix.lower() == ".png" else "image/jpeg"
        youtube.thumbnails().set(
            videoId=video_id, media_body=media_upload_cls(str(thumb), mimetype=mime)
        ).execute()
        thumb_applied = True

    playlist_id = None
    if playlist.strip():
        playlist_id = find_or_create_playlist(youtube, playlist.strip(), privacy_status="public")
        add_video_to_playlist(youtube, playlist_id, video_id)

    final_privacy = cur_status.get("privacyStatus", "private")
    comment_id = None
    if comment_text.strip() and final_privacy == "public":
        comment_id = post_top_comment(youtube, video_id, comment_text.strip())

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://youtube.com/shorts/{video_id}",
        "privacy_status": final_privacy,
        "thumbnail_applied": thumb_applied,
        "playlist_id": playlist_id,
        "comment_id": comment_id,
    }


def _load_pack(pack_path: Path) -> dict[str, Any]:
    return json.loads(pack_path.read_text(encoding="utf-8"))


def _save_receipt(pack_path: Path | None, receipt: dict[str, Any]) -> None:
    if pack_path:
        rep_dir = pack_path.parent / "reports"
        rep_dir.mkdir(parents=True, exist_ok=True)
        (rep_dir / "youtube_publish_receipt.json").write_text(
            json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
        )


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="YouTube Data API v3 publisher for VEBAY.")
    p.add_argument("--client-secrets", type=Path)
    p.add_argument("--token", type=Path)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("auth", help="Run one-time OAuth consent flow.")
    sub.add_parser("status", help="Check OAuth credential & channel status.")

    pub = sub.add_parser("publish", help="Upload & publish a video from publish_pack.json or flags.")
    pub.add_argument("--pack", type=Path)
    pub.add_argument("--video", type=Path)
    pub.add_argument("--title")
    pub.add_argument("--description-file", type=Path)
    pub.add_argument("--tags")
    pub.add_argument("--thumbnail", type=Path)
    pub.add_argument("--playlist", default="")
    pub.add_argument("--comment", default="")
    pub.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")

    upd = sub.add_parser("update", help="Update an existing video/draft (e.g., set thumbnail & publish).")
    upd.add_argument("--video-id", required=True)
    upd.add_argument("--pack", type=Path)
    upd.add_argument("--thumbnail", type=Path)
    upd.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    upd.add_argument("--playlist", default="")
    upd.add_argument("--comment", default="")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    cs, tk = resolve_auth_paths(args.client_secrets, args.token)

    if args.cmd == "auth":
        saved = run_oauth_flow(cs, tk)
        print(json.dumps({"status": "authorized", "token_path": str(saved)}, ensure_ascii=False))
        return 0

    if args.cmd == "status":
        out: dict[str, Any] = {
            "client_secrets_exists": cs.exists(),
            "client_secrets_path": str(cs),
            "token_exists": tk.exists(),
            "token_path": str(tk),
        }
        if cs.exists() and tk.exists():
            try:
                yt, _ = get_authenticated_service(cs, tk)
                ch = yt.channels().list(part="snippet,statistics", mine=True).execute()
                items = ch.get("items") or []
                if items:
                    out["channel_id"] = items[0]["id"]
                    out["channel_title"] = items[0]["snippet"]["title"]
                    out["authenticated"] = True
            except Exception as exc:
                out["authenticated"] = False
                out["error"] = str(exc)
        else:
            out["authenticated"] = False
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("authenticated") else 1

    yt, media_cls = get_authenticated_service(cs, tk)

    if args.cmd == "publish":
        pack = _load_pack(args.pack) if args.pack else {}
        yt_cfg = pack.get("youtube") or {}
        video_path = args.video or Path(pack["master_mp4"])
        title = args.title or yt_cfg["title"]
        desc = args.description_file.read_text(encoding="utf-8-sig") if args.description_file else yt_cfg["description"]
        tags = args.tags if args.tags is not None else yt_cfg.get("tags", [])
        thumb = args.thumbnail or (Path(pack["thumbnail"]) if pack.get("thumbnail") else None)
        playlist = args.playlist or yt_cfg.get("playlist", "")
        comment = args.comment or yt_cfg.get("pinned_comment", "")

        receipt = publish_video(
            yt,
            media_cls,
            video_path=video_path,
            title=title,
            description=desc,
            tags=tags,
            thumbnail_path=thumb,
            playlist=playlist,
            comment_text=comment,
            privacy_status=args.privacy,
            category_id=str(yt_cfg.get("category_id", "27")),
            language=str(yt_cfg.get("language", "vi")),
            made_for_kids=bool(yt_cfg.get("made_for_kids", False)),
        )
        _save_receipt(args.pack, receipt)
        print(json.dumps(receipt, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "update":
        pack = _load_pack(args.pack) if args.pack else {}
        yt_cfg = pack.get("youtube") or {}
        thumb = args.thumbnail or (Path(pack["thumbnail"]) if pack.get("thumbnail") else None)
        receipt = update_existing_video(
            yt,
            media_cls,
            video_id=args.video_id,
            title=yt_cfg.get("title"),
            description=yt_cfg.get("description"),
            tags=yt_cfg.get("tags"),
            thumbnail_path=thumb,
            playlist=args.playlist or yt_cfg.get("playlist", ""),
            comment_text=args.comment or yt_cfg.get("pinned_comment", ""),
            privacy_status=args.privacy,
            category_id=str(yt_cfg["category_id"]) if yt_cfg.get("category_id") else None,
            language=str(yt_cfg["language"]) if yt_cfg.get("language") else None,
            made_for_kids=yt_cfg.get("made_for_kids"),
        )
        _save_receipt(args.pack, receipt)
        print(json.dumps(receipt, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
