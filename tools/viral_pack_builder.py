"""Generic viral metadata sanitizer, TikTok transcode prep, and pack builder."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from tools.thumbnail_generator import extract_video_frame, generate_thumbnail

MAX_YOUTUBE_TITLE_CHARS = 100
MAX_YOUTUBE_DESC_CHARS = 5000
MAX_YOUTUBE_TAG_CHARS = 500
MAX_HASHTAGS = 5
SAFE_UPLOAD_MIB = 46.0  # safely below 50 MiB browser upload sandbox cap


def sanitize_youtube_title(title: str, title_hashtags: list[str] | None = None) -> str:
    """Normalize whitespace, append optional hashtags cleanly, and clamp to 100 chars."""
    cleaned = re.sub(r"\s+", " ", title.lstrip("\ufeff").replace("<", "").replace(">", "")).strip()
    if title_hashtags:
        existing_lower = {tok.casefold() for tok in cleaned.split() if tok.startswith("#")}
        for raw_tag in title_hashtags:
            tag = "#" + raw_tag.lstrip("#").strip()
            if len(tag) <= 1 or tag.casefold() in existing_lower:
                continue
            candidate = f"{cleaned} {tag}".strip()
            if len(candidate) <= MAX_YOUTUBE_TITLE_CHARS:
                cleaned = candidate
                existing_lower.add(tag.casefold())
    if len(cleaned) <= MAX_YOUTUBE_TITLE_CHARS:
        return cleaned
    clipped = cleaned[: MAX_YOUTUBE_TITLE_CHARS - 1].rsplit(" ", 1)[0].strip()
    return f"{clipped}…" if clipped else cleaned[:MAX_YOUTUBE_TITLE_CHARS]


def sanitize_youtube_description(
    description: str, max_hashtags: int = MAX_HASHTAGS, reserved_hashtags: int = 0
) -> str:
    """Strip forbidden angle brackets/em-dashes and cap total hashtag count."""
    text = description.lstrip("\ufeff").replace("<", "").replace(">", "")
    text = text.replace(" — ", ", ").replace("—", ", ")

    allowed = max(0, max_hashtags - max(0, reserved_hashtags))
    seen_tags = 0
    kept_tokens: list[str] = []
    for line in text.splitlines():
        if "#" in line:
            parts = line.split()
            filtered: list[str] = []
            for tok in parts:
                if tok.startswith("#") and len(tok) > 1:
                    if seen_tags < allowed:
                        seen_tags += 1
                        filtered.append(tok)
                else:
                    filtered.append(tok)
            kept_tokens.append(" ".join(filtered).strip())
        else:
            kept_tokens.append(line.rstrip())

    normalized = "\n".join(kept_tokens).strip()
    if len(normalized) > MAX_YOUTUBE_DESC_CHARS:
        normalized = normalized[:MAX_YOUTUBE_DESC_CHARS].rstrip()
    return normalized


def normalize_youtube_tags(raw_tags: list[str] | str, max_total_chars: int = MAX_YOUTUBE_TAG_CHARS) -> list[str]:
    """Deduplicate tags and enforce YouTube's 500-char combined tag quota cleanly."""
    items = [t.strip() for t in (raw_tags.split(",") if isinstance(raw_tags, str) else raw_tags)]
    out: list[str] = []
    seen: set[str] = set()
    used_chars = 0

    for tag in items:
        clean = re.sub(r"\s+", " ", tag.replace("<", "").replace(">", "")).strip()
        if not clean:
            continue
        key = clean.casefold()
        if key in seen:
            continue
        # YouTube counts multi-word tags with quotes plus separating comma
        cost = len(clean) + (2 if " " in clean else 0) + (1 if out else 0)
        if used_chars + cost > max_total_chars:
            continue
        seen.add(key)
        out.append(clean)
        used_chars += cost
    return out


def probe_media(video_path: Path) -> dict[str, Any]:
    """Read video duration, dimensions, fps, size, and audio bitrate via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,bit_rate",
        "-of",
        "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {video_path}: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    return {
        "duration_s": float(fmt.get("duration") or 0.0),
        "size_bytes": int(fmt.get("size") or video_path.stat().st_size),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "r_frame_rate": str(v_stream.get("r_frame_rate") or "60/1"),
        "audio_bps": int(a_stream.get("bit_rate") or 192000),
    }


def ensure_under_size_mp4(
    src_mp4: Path, out_mp4: Path, target_mib: float = SAFE_UPLOAD_MIB
) -> Path:
    """Return src_mp4 if already <= target_mib, else 2-pass H.264 encode copying AAC audio."""
    max_bytes = int(target_mib * 1024 * 1024)
    if src_mp4.stat().st_size <= max_bytes:
        return src_mp4

    meta = probe_media(src_mp4)
    duration_s = max(1.0, meta["duration_s"])
    audio_kbps = max(96, meta["audio_bps"] // 1000)
    total_kbps = int((target_mib * 8192.0) / duration_s)
    video_kbps = max(1500, min(9000, total_kbps - audio_kbps - 120))
    maxrate_kbps = int(video_kbps * 1.25)
    bufsize_kbps = int(video_kbps * 2.0)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    passlog = out_mp4.parent / f"._ffmpeg2pass_{out_mp4.stem}"
    common_v = [
        "-c:v", "libx264",
        "-b:v", f"{video_kbps}k",
        "-maxrate", f"{maxrate_kbps}k",
        "-bufsize", f"{bufsize_kbps}k",
        "-preset", "medium",
        "-profile:v", "high",
        "-level", "4.2",
        "-pix_fmt", "yuv420p",
        "-passlogfile", str(passlog),
    ]
    null_sink = "NUL" if Path.cwd().drive else "/dev/null"
    try:
        p1 = ["ffmpeg", "-y", "-i", str(src_mp4), *common_v, "-pass", "1", "-an", "-f", "mp4", null_sink]
        p2 = ["ffmpeg", "-y", "-i", str(src_mp4), *common_v, "-pass", "2", "-c:a", "copy", "-movflags", "+faststart", str(out_mp4)]
        for cmd in (p1, p2):
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg 2-pass encode failed: {res.stderr.strip()}")
    finally:
        for f in out_mp4.parent.glob(f"{passlog.name}*"):
            f.unlink(missing_ok=True)

    return out_mp4


def _infer_aspect(video_path: Path) -> str:
    meta = probe_media(video_path)
    return "16:9" if meta["width"] >= meta["height"] else "9:16"


def pick_clean_bg_time(episode_dir: Path) -> float:
    """Choose a crisp establishing/payoff timestamp from episode_timeline.json avoiding HUD clutter."""
    tl_path = episode_dir / "episode_timeline.json"
    if not tl_path.exists():
        return 2.4
    tl = json.loads(tl_path.read_text(encoding="utf-8-sig"))
    fps = float(tl.get("fps") or 60.0)
    shots = tl.get("shots") or []
    if not shots:
        return 2.4
    # Final payoff shot early window usually shows full geography + routes before closing popup
    target = shots[-1] if len(shots) >= 2 else shots[0]
    start_s = float(target.get("start_frame") or 0) / max(1.0, fps)
    end_s = float(target.get("end_frame") or (start_s + 4.0) * fps) / max(1.0, fps)
    offset = min(1.6, max(0.4, (end_s - start_s) * 0.28))
    return round(start_s + offset, 2)


def _compact_headline_pair(text: str) -> tuple[str, str]:
    """Split a short uppercase Vietnamese popup/hook into two balanced thumbnail lines."""
    clean = re.sub(r"[^\w\sÀ-ỹ.,?!%-]", "", text.upper(), flags=re.UNICODE).strip()
    words = clean.split()
    if len(words) <= 3:
        return clean, ""
    mid = (len(words) + 1) // 2
    return " ".join(words[:mid]), " ".join(words[mid:])


def derive_viral_pack_from_episode(
    episode_dir: Path,
    video_path: Path | None = None,
    *,
    playlist: str = "Vẽ Bậy 3D — Địa Lý & Chuyện Có Thật",
    prepare_tiktok_mp4: bool = True,
) -> dict[str, Any]:
    """Automatically build a viral publish pack from episode_dir files without per-story hardcoding."""
    if video_path is None:
        renders = sorted(
            (episode_dir / "renders").glob("*Master*.mp4"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not renders:
            renders = sorted(
                (episode_dir / "renders").glob("*.mp4"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
        if not renders:
            raise FileNotFoundError(f"No MP4 found under {episode_dir / 'renders'}")
        video_path = renders[0]

    meta_override_path = episode_dir / "viral_metadata.json"
    if meta_override_path.exists():
        ov = json.loads(meta_override_path.read_text(encoding="utf-8-sig"))
        return build_publish_pack(
            episode_dir,
            video_path,
            title=str(ov["title"]),
            title_hashtags=ov.get("title_hashtags"),
            description=str(ov["description"]),
            tags=ov.get("tags", []),
            tiktok_caption=str(ov.get("tiktok_caption", ov["description"])),
            tiktok_hashtags=list(ov.get("tiktok_hashtags", ["LearnOnTikTok", "dialy", "kienthuc"])),
            playlist=str(ov.get("playlist", playlist)),
            pinned_comment=str(ov.get("pinned_comment", "")),
            thumbnail_spec=ov.get("thumbnail_spec"),
            prepare_tiktok_mp4=prepare_tiktok_mp4,
        )

    tl_path = episode_dir / "episode_timeline.json"
    tl = json.loads(tl_path.read_text(encoding="utf-8-sig")) if tl_path.exists() else {}
    shots = tl.get("shots") or []

    first_voice = str((shots[0] if shots else {}).get("voice") or "").strip()
    mid_voice = str((shots[len(shots) // 2] if len(shots) >= 3 else (shots[-1] if shots else {})).get("voice") or "").strip()
    last_voice = str((shots[-1] if shots else {}).get("voice") or "").strip()

    first_popup = str((shots[0] if shots else {}).get("popup") or "").strip()
    second_popup = str((shots[1] if len(shots) > 1 else {}).get("popup") or "").strip()
    last_popup = str((shots[-1] if shots else {}).get("popup") or "").strip()

    map_path = episode_dir / "map_data.json"
    country_names: list[str] = []
    if map_path.exists():
        mdata = json.loads(map_path.read_text(encoding="utf-8-sig"))
        for c in ((mdata.get("layers") or {}).get("countries") or []):
            dn = str(c.get("display_name") or "").strip()
            if dn:
                country_names.append(dn)

    # Compact mobile-safe hook title
    raw_hook = first_voice.split(".")[0].strip() or last_popup or episode_dir.name
    if len(raw_hook) > 58:
        raw_hook = raw_hook[:57].rsplit(" ", 1)[0].strip() + "?!"
    title = raw_hook.upper()

    desc_parts = [p for p in (first_voice, mid_voice, last_voice) if p]
    body_text = "\n\n".join(desc_parts[:2])
    source_line = "Dữ liệu bản đồ: NASA Earth Observatory, Natural Earth."
    cta_line = "Nhớ đăng ký kênh để xem thêm chuyện lạ địa lý, lịch sử mỗi ngày nha!"
    description = f"{body_text}\n\n{cta_line}\n{source_line}\n\n#kienthuc #bando3d"

    h1, h2 = _compact_headline_pair(first_popup or raw_hook)
    thumb_spec = {
        "bg_time": pick_clean_bg_time(episode_dir),
        "eyebrow": (second_popup or "BẢN ĐỒ 3D KỲ LẠ").upper()[:28],
        "headline_top": h1,
        "headline_accent": h2,
        "bottom_badge": (last_popup or "SỰ THẬT BẤT NGỜ").upper()[:30],
    }

    base_tags = [
        "bản đồ 3d", "địa lý", "chuyện có thật", "kiến thức thú vị",
        "vẽ bậy", "vebay", "shorts",
    ] + [cn.casefold() for cn in country_names[:4]]

    tiktok_tags = ["LearnOnTikTok", "dialy", "kienthuc", "bando3d"]
    if country_names:
        slug = re.sub(r"\s+", "", country_names[0].casefold())
        if slug.isascii():
            tiktok_tags.append(slug)
        else:
            tiktok_tags.append("vietnam")
    else:
        tiktok_tags.append("thegioi")

    pinned_q = f"Bạn nghĩ sao về chi tiết: {mid_voice or last_voice} 👇" if (mid_voice or last_voice) else ""

    return build_publish_pack(
        episode_dir,
        video_path,
        title=title,
        title_hashtags=["shorts", "dialy", "khampha"],
        description=description,
        tags=base_tags,
        tiktok_caption=f"{first_voice}\n\n{last_voice}".strip(),
        tiktok_hashtags=tiktok_tags[:5],
        playlist=playlist,
        pinned_comment=pinned_q,
        thumbnail_spec=thumb_spec,
        prepare_tiktok_mp4=prepare_tiktok_mp4,
    )


def build_publish_pack(
    episode_dir: Path,
    video_path: Path,
    *,
    title: str,
    title_hashtags: list[str] | None = None,
    description: str,
    tags: list[str] | str,
    tiktok_caption: str,
    tiktok_hashtags: list[str],
    playlist: str = "",
    pinned_comment: str = "",
    thumbnail_spec: dict[str, Any] | None = None,
    prepare_tiktok_mp4: bool = True,
) -> dict[str, Any]:
    """Assemble validated metadata, custom thumbnail, and TikTok-sized MP4 for an episode."""
    renders_dir = episode_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    aspect = _infer_aspect(video_path)

    spec = dict(thumbnail_spec or {})
    spec_file = episode_dir / "thumbnail_spec.json"
    if spec_file.exists() and not spec:
        spec = json.loads(spec_file.read_text(encoding="utf-8"))

    cover_path = renders_dir / f"{video_path.stem}_cover_{aspect.replace(':', 'x')}.png"
    bg_image = Path(spec["bg_image"]) if spec.get("bg_image") else None
    tmp_frame: Path | None = None
    if not bg_image or not bg_image.exists():
        tmp_frame = renders_dir / f"._cover_bg_{video_path.stem}.png"
        bg_image = extract_video_frame(video_path, float(spec.get("bg_time", 2.4)), tmp_frame)

    try:
        final_cover = generate_thumbnail(
            bg_image,
            cover_path,
            aspect=aspect,
            eyebrow=str(spec.get("eyebrow", "")),
            headline_top=str(spec.get("headline_top", "")),
            headline_accent=str(spec.get("headline_accent", "")),
            bottom_badge=str(spec.get("bottom_badge", "")),
            subline=str(spec.get("subline", "")),
            markers=spec.get("markers"),
        )
    finally:
        if tmp_frame and tmp_frame.exists():
            tmp_frame.unlink(missing_ok=True)

    tiktok_mp4 = video_path
    if prepare_tiktok_mp4:
        tiktok_mp4 = ensure_under_size_mp4(
            video_path, renders_dir / f"{video_path.stem}_tiktok_web.mp4"
        )

    clean_tiktok_tags = [t.lstrip("#").strip() for t in tiktok_hashtags if t.strip()][:MAX_HASHTAGS]
    final_title = sanitize_youtube_title(title, title_hashtags=title_hashtags)
    title_tag_count = sum(1 for tok in final_title.split() if tok.startswith("#") and len(tok) > 1)

    pack = {
        "episode_dir": str(episode_dir),
        "aspect": aspect,
        "master_mp4": str(video_path),
        "tiktok_mp4": str(tiktok_mp4),
        "thumbnail": str(final_cover),
        "youtube": {
            "title": final_title,
            "description": sanitize_youtube_description(description, reserved_hashtags=title_tag_count),
            "tags": normalize_youtube_tags(tags),
            "category_id": "27",  # Education
            "language": "vi",
            "made_for_kids": False,
            "playlist": playlist.strip(),
            "pinned_comment": pinned_comment.strip(),
        },
        "tiktok": {
            "caption_body": tiktok_caption.strip(),
            "hashtags": clean_tiktok_tags,
            "note": "Type each #tag and click dropdown suggestion so TikTok links the hashtag.",
        },
    }
    pack_path = episode_dir / "publish_pack.json"
    pack_path.write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    return pack


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build validated multi-platform publish pack.")
    p.add_argument("--episode-dir", type=Path, required=True)
    p.add_argument("--video", type=Path, required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--title-hashtags", default="", help="Comma-separated title hashtags (2-3 max).")
    p.add_argument("--description-file", type=Path, required=True)
    p.add_argument("--tags", required=True, help="Comma-separated YouTube tags.")
    p.add_argument("--tiktok-caption", required=True)
    p.add_argument("--tiktok-hashtags", required=True, help="Comma-separated max 5 hashtags.")
    p.add_argument("--playlist", default="Vẽ Bậy 3D — Địa Lý & Chuyện Có Thật")
    p.add_argument("--pinned-comment", default="")
    p.add_argument("--skip-tiktok-transcode", action="store_true")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    desc = args.description_file.read_text(encoding="utf-8-sig")
    pack = build_publish_pack(
        args.episode_dir,
        args.video,
        title=args.title,
        title_hashtags=[t.strip() for t in args.title_hashtags.split(",") if t.strip()],
        description=desc,
        tags=args.tags,
        tiktok_caption=args.tiktok_caption,
        tiktok_hashtags=[t.strip() for t in args.tiktok_hashtags.split(",") if t.strip()],
        playlist=args.playlist,
        pinned_comment=args.pinned_comment,
        prepare_tiktok_mp4=not args.skip_tiktok_transcode,
    )
    print(json.dumps({"publish_pack": str(args.episode_dir / "publish_pack.json"), "thumbnail": pack["thumbnail"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
