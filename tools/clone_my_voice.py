"""One-command local VieNeu-TTS v3 owner voice cloner (1-file or 3-mood), 5-context suite, & Drive publisher.

Replaces the built-in Hải Đăng slot locally with the channel owner's voice
(8-12s sentence-locked Northern reference with verified ref_text and 1-file/3-mood
fallback), applies Studio EQ + mild de-esser + 1.5:1 compression,
masters a voice preview suite at -14.0 LUFS / -1.0 dBTP / LRA 3.5-5.0 LU / 48 kHz,
and optionally uploads to Google Drive (no video render needed).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.universal_script_parser import parse_script  # noqa: E402
from engine.vieneu_provider import (  # noqa: E402
    ALL_OWNER_MOOD_PROFILES,
    DEFAULT_VOICE,
    OWNER_MOOD_PROFILES,
    OWNER_VOICE_DISPLAY,
    OWNER_VOICE_PROFILE,
    PHONETIC_ENGINE_VERSION,
    _owner_voice_dir,
    install_owner_voice,
    install_owner_voice_profiles,
    owner_voice_status,
    package_status,
    restore_builtin_haidang_voice,
    synthesize,
    wav_info,
)

_AUDIO_EXTS = (".wav", ".m4a", ".mp3", ".flac", ".ogg", ".aac")

DEFAULT_SAMPLE_TEXT = (
    "67 tỷ đô cho 1.541 km đường sắt 350 km mỗi giờ của Việt Nam! "
    "Khi tàu chạy, bạn muốn đi chuyến đầu tiên tới tỉnh nào nhất?"
)

FIVE_CONTEXT_SUITE: tuple[tuple[str, int, int, str], ...] = (
    (
        "01_hook_bung_no",
        0,
        5,
        "67 tỷ đô cho 1.541 km đường sắt 350 km/h của Việt Nam! Chỉ hơn 5 tiếng để đi xuyên từ thủ đô Hà Nội vào tới Thành phố Hồ Chí Minh!",
    ),
    (
        "02_dan_chuyen_ban_do",
        1,
        5,
        "Toàn tuyến đi qua 15 tỉnh thành trọng điểm, bố trí 23 ga hành khách và 5 ga hàng hóa kết nối trực tiếp các hành lang kinh tế dọc dải đất hình chữ S.",
    ),
    (
        "03_so_lieu_su_that_kich_tinh",
        2,
        5,
        "Tại Nam Mỹ, siêu cảng nước sâu Chancay của Peru vừa rút ngắn hải trình vượt Thái Bình Dương sang Thượng Hải xuống còn 23 ngày. Nhưng sự thật là, con tàu đó chỉ phát huy sức mạnh khi nối liền mạng lưới đường sắt nội địa!",
    ),
    (
        "04_chuyen_mach_kich_tinh",
        3,
        5,
        "Thế nhưng, điểm đắt giá nhất không nằm ở những con tàu khổng lồ, mà nằm ở mạng lưới đường sắt khổ tiêu chuẩn 1.435 mm kết nối thông suốt xuyên 5 quốc gia!",
    ),
    (
        "05_cau_hoi_ket_tuong_tac",
        4,
        5,
        "Theo bạn, khi siêu trục giao thông này chính thức vận hành toàn tuyến, vùng kinh tế nào sẽ bứt phá mạnh mẽ nhất?",
    ),
)


def _measure_ebur128(wav_path: Path) -> dict[str, float]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {}
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(wav_path), "-filter:a", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    txt = (proc.stderr or "") + "\n" + (proc.stdout or "")
    lufs_m = re.findall(r"\bI:\s*([-+]?\d+(?:\.\d+)?)\s*LUFS\b", txt)
    tp_m = re.findall(r"\bPeak:\s*([-+]?\d+(?:\.\d+)?)\s*dBFS\b", txt)
    lra_m = re.findall(r"\bLRA:\s*([-+]?\d+(?:\.\d+)?)\s*LU\b", txt)
    out: dict[str, float] = {}
    if lufs_m:
        out["integrated_lufs"] = round(float(lufs_m[-1]), 2)
    if tp_m:
        out["true_peak_dbtp"] = round(float(tp_m[-1]), 2)
    if lra_m:
        out["lra_lu"] = round(float(lra_m[-1]), 2)
    return out


def _trim_stitch_edge_silence(pcm: np.ndarray, sr: int) -> np.ndarray:
    """Keep onset-safe 32ms head / 28ms tail margins so stitched gaps stay 0.18-0.26s without clipping consonants."""
    if pcm.size < round(0.08 * sr):
        return pcm
    mag = np.abs(pcm.astype(np.int32))
    peak = int(mag.max())
    if peak < 400:
        return pcm
    thr = max(80, int(peak * 0.008))
    act = np.flatnonzero(mag >= thr)
    if act.size == 0:
        return pcm
    start = max(0, int(act[0]) - round(0.032 * sr))
    end = min(pcm.size, int(act[-1]) + 1 + round(0.028 * sr))
    if end - start < round(0.06 * sr):
        return pcm
    return pcm[start:end].astype(np.float32) / 32768.0


def _stitch_and_master_suite(
    clip_paths: list[Path],
    out_wav: Path,
    *,
    gap_sec: float = 0.16,
    profiles: list[str] | None = None,
) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Thiếu ffmpeg để ghép & master voice test 48 kHz")
    sr = 48000
    clips_f32: list[np.ndarray] = []
    for cp in clip_paths:
        with wave.open(str(cp), "rb") as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2")
            if wf.getnchannels() > 1:
                pcm = pcm.reshape(-1, wf.getnchannels())[:, 0]
        clips_f32.append(_trim_stitch_edge_silence(pcm, sr))

    head_pad = np.zeros(int(round(0.08 * sr)), dtype=np.float32)
    gap_pad = np.zeros(int(round(max(0.14, min(0.21, float(gap_sec))) * sr)), dtype=np.float32)
    tail_pad = np.zeros(int(round(0.16 * sr)), dtype=np.float32)

    def _write_concat(gains_db: list[float], target_path: Path) -> None:
        chunks: list[np.ndarray] = [head_pad]
        for idx, arr in enumerate(clips_f32):
            gain = float(10.0 ** (gains_db[idx] / 20.0))
            chunks.append(np.clip(arr * gain, -0.99, 0.99))
            chunks.append(gap_pad if idx < len(clips_f32) - 1 else tail_pad)
        merged = np.concatenate(chunks)
        pcm_i16 = np.clip(np.round(merged * 32767.0), -32768, 32767).astype("<i2")
        with wave.open(str(target_path), "wb") as dst:
            dst.setnchannels(1)
            dst.setsampwidth(2)
            dst.setframerate(sr)
            dst.writeframes(pcm_i16.tobytes())

    def _base_arc_gains() -> list[float]:
        n = len(clips_f32)
        if n <= 1:
            return [0.0] * n
        out_g: list[float] = []
        for idx in range(n):
            prof = str(profiles[idx] if profiles and idx < len(profiles) else "").strip().lower()
            if idx == 0 or prof in {"hook_engaging", "urgent_climax", "wow_exclamation"}:
                out_g.append(1.6)
            elif idx == n - 1 or prof == "finale_payoff":
                out_g.append(-0.4)
            elif idx % 2 == 1:
                out_g.append(-1.7)
            else:
                out_g.append(1.1)
        mean_g = sum(out_g) / float(len(out_g))
        return [round(g - mean_g, 3) for g in out_g]

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_raw = out_wav.with_name(f".{out_wav.stem}.{uuid.uuid4().hex[:8]}.raw.wav")
    tmp_master = out_wav.with_name(f".{out_wav.stem}.{uuid.uuid4().hex[:8]}.master.wav")
    tmp_trim = out_wav.with_name(f".{out_wav.stem}.{uuid.uuid4().hex[:8]}.trim.wav")
    try:
        base_gains = [0.0] * len(clips_f32)
        _write_concat(base_gains, tmp_raw)
        raw_loud = _measure_ebur128(tmp_raw)
        raw_lra = float(raw_loud.get("lra_lu") or 0.0)
        if len(clips_f32) >= 3 and raw_lra < 3.55:
            arc = _base_arc_gains()
            for scale in (0.9, 1.15, 1.4, 1.65):
                scaled_g = [round(g * scale, 3) for g in arc]
                _write_concat(scaled_g, tmp_raw)
                cand_loud = _measure_ebur128(tmp_raw)
                cand_lra = float(cand_loud.get("lra_lu") or 0.0)
                if 3.65 <= cand_lra <= 4.85:
                    raw_loud = cand_loud
                    break
                if cand_lra > raw_lra:
                    raw_loud = cand_loud
                    raw_lra = cand_lra

        in_i = float(raw_loud.get("integrated_lufs") or -14.0)
        gain_db = max(-18.0, min(18.0, -14.0 - in_i))
        master_filter = (
            "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume={gain_db:.4f}dB,"
            "aresample=192000,alimiter=limit=0.887:attack=3:release=45:level=false,aresample=48000"
        )
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(tmp_raw),
            "-filter:a", master_filter,
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(tmp_master),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode or not tmp_master.is_file():
            raise RuntimeError(f"ffmpeg master failed: {res.stderr[-500:]}")
        post_loud = _measure_ebur128(tmp_master)
        post_i = float(post_loud.get("integrated_lufs") or -14.0)
        if abs(post_i - (-14.0)) > 0.10:
            trim_db = max(-6.0, min(6.0, -14.0 - post_i))
            trim_filter = (
                f"volume={trim_db:.4f}dB,"
                "aresample=192000,alimiter=limit=0.887:attack=3:release=45:level=false,aresample=48000"
            )
            res2 = subprocess.run(
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(tmp_master),
                    "-filter:a", trim_filter,
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                    str(tmp_trim),
                ],
                capture_output=True,
                text=True,
            )
            if res2.returncode == 0 and tmp_trim.is_file():
                tmp_trim.replace(tmp_master)
        tmp_master.replace(out_wav)
    finally:
        tmp_raw.unlink(missing_ok=True)
        tmp_master.unlink(missing_ok=True)
        tmp_trim.unlink(missing_ok=True)
    info = wav_info(out_wav)
    loud = _measure_ebur128(out_wav)
    return {**info, **loud}


def _discover_mood_sources(scan_dir: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    if not scan_dir.is_dir():
        return found
    for mood in ALL_OWNER_MOOD_PROFILES:
        for stem in (f"ref_{mood}", f"huy_{mood}"):
            matched = False
            for ext in _AUDIO_EXTS:
                cand = scan_dir / f"{stem}{ext}"
                if cand.is_file():
                    found[mood] = cand.resolve()
                    matched = True
                    break
            if matched:
                break
    return found


def _upload_to_drive(local_path: Path, folder_id: str) -> dict[str, Any]:
    import time

    def _list_folder() -> list[dict[str, Any]]:
        for att in range(4):
            proc = subprocess.run(
                ["gdrive", "readonly", "ls", folder_id, "--json", "--max", "200"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if proc.returncode == 0:
                return json.loads(proc.stdout)
            err_t = (proc.stdout or "") + "\n" + (proc.stderr or "")
            if any(tok in err_t for tok in ("rateLimitExceeded", "Quota exceeded", "429", "403")) and att < 3:
                time.sleep(15 * (att + 1))
                continue
            raise RuntimeError(f"gdrive ls failed: {err_t.strip()}")
        return []

    items = _list_folder()
    matches = [it for it in items if isinstance(it, dict) and it.get("name") == local_path.name]
    existing_id = None
    if matches:
        matches.sort(key=lambda x: str(x.get("modifiedTime") or ""), reverse=True)
        existing_id = matches[0].get("id")

    last_err = ""
    for attempt in range(5):
        cmd = (
            ["gdrive", "mutate", "update", str(existing_id), str(local_path)]
            if existing_id
            else ["gdrive", "mutate", "upload", str(local_path), "--parent", folder_id]
        )
        up_proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        out_txt = (up_proc.stdout or "") + "\n" + (up_proc.stderr or "")
        if up_proc.returncode == 0:
            fid = existing_id
            if not fid:
                found = [
                    it for it in _list_folder()
                    if isinstance(it, dict) and it.get("name") == local_path.name
                ]
                if found:
                    found.sort(key=lambda x: str(x.get("modifiedTime") or ""), reverse=True)
                    fid = found[0].get("id")
            if fid:
                try:
                    info = json.loads(
                        subprocess.check_output(["gdrive", "readonly", "info", fid, "--json"], cwd=ROOT, text=True, encoding="utf-8")
                    )
                    url = subprocess.check_output(["gdrive", "readonly", "url", fid], cwd=ROOT, text=True, encoding="utf-8").strip()
                    return {"id": fid, "name": info.get("name") or local_path.name, "size": info.get("size"), "url": url}
                except subprocess.CalledProcessError:
                    return {
                        "id": str(fid),
                        "name": local_path.name,
                        "size": str(local_path.stat().st_size),
                        "url": f"https://drive.google.com/file/d/{fid}/view",
                    }
        last_err = out_txt.strip()
        if any(tok in out_txt for tok in ("rateLimitExceeded", "Quota exceeded", "429", "403")) and attempt < 4:
            time.sleep(15 * (attempt + 1))
            for it in _list_folder():
                if it.get("name") == local_path.name and str(it.get("size")) == str(local_path.stat().st_size):
                    fid = str(it["id"])
                    url = subprocess.check_output(["gdrive", "readonly", "url", fid], cwd=ROOT, text=True, encoding="utf-8").strip()
                    return {"id": fid, "name": it["name"], "size": it.get("size"), "url": url}
            continue
        raise RuntimeError(f"gdrive upload failed: {last_err}")
    raise RuntimeError(f"gdrive upload failed after retries: {last_err}")


def _run_clips_suite(
    entries: list[tuple[str, int, int, str]],
    *,
    enrolled: dict[str, Any],
    owner_dir: Path,
    clips_dir: Path,
    master_wav: Path,
    report_path: Path,
    gap_sec: float,
    upload_folder: str,
) -> dict[str, Any]:
    clips_dir.mkdir(parents=True, exist_ok=True)
    suite_clips: list[Path] = []
    clip_reports: list[dict[str, Any]] = []
    for slug_i, s_idx, s_tot, text_i in entries:
        clip_p = clips_dir / f"{slug_i}.wav"
        syn = synthesize(
            text_i,
            clip_p,
            mode="v3turbo",
            voice=DEFAULT_VOICE,
            shot_index=s_idx,
            total_shots=s_tot,
            use_cache=False,
        )
        suite_clips.append(clip_p)
        clip_reports.append({
            "context": slug_i,
            "path": str(clip_p),
            "duration_seconds": syn.get("duration_seconds"),
            "expressive_profile": syn.get("expressive_profile"),
            "effective_speed": syn.get("effective_speed"),
            "temperature": syn.get("temperature"),
            "clause_roles": syn.get("clause_roles"),
            "owner_mood_requested": syn.get("owner_mood_requested"),
            "owner_mood_resolved": syn.get("owner_mood_resolved"),
            "shock_pause_count": syn.get("shock_pause_count"),
            "shock_pauses_sec": syn.get("shock_pauses_sec"),
            "micropause_pivots_sec": syn.get("micropause_pivots_sec"),
            "shaped_text": syn.get("shaped_text"),
        })
    master_metrics = _stitch_and_master_suite(
        suite_clips,
        master_wav,
        gap_sec=gap_sec,
        profiles=[str(r.get("expressive_profile") or "") for r in clip_reports],
    )
    report_payload: dict[str, Any] = {
        **enrolled,
        "master_wav": str(master_wav),
        "master_metrics": master_metrics,
        "contexts": clip_reports,
    }
    if upload_folder:
        report_payload["drive_upload"] = _upload_to_drive(master_wav, upload_folder)
    report_path.write_text(json.dumps(report_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return report_payload


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Clone personal voice (1-file or 3-mood hook/story/finale) and lock Giọng chính chủ (Phất Bậy) in VieNeu-TTS"
    )
    ap.add_argument("audio", nargs="?", type=Path, help="Optional single fallback recording (.wav/.mp3/.m4a/.flac/.ogg)")
    ap.add_argument("--hook", type=Path, default=None, help="Path to hook owner recording (huy_hook.* / ref_hook.*)")
    ap.add_argument("--climax", type=Path, default=None, help="Path to climax owner recording (huy_climax.* / ref_climax.*)")
    ap.add_argument("--story", type=Path, default=None, help="Path to main storytelling owner recording (huy_story.*)")
    ap.add_argument("--finale", type=Path, default=None, help="Path to question/finale owner recording (huy_finale.*)")
    ap.add_argument("--ref-text", default="", help="Exact verbatim transcript matching the sliced 8-12s owner reference WAV")
    ap.add_argument(
        "--scan-dir",
        nargs="?",
        const="",
        default=None,
        help="Scan directory (default: active owner voice dir) for huy_hook.*, huy_story.*, huy_finale.* to upgrade to 3 moods automatically",
    )
    ap.add_argument("--text", default=DEFAULT_SAMPLE_TEXT, help="Single sample sentence when not running --full-suite")
    ap.add_argument("--out", type=Path, default=None, help="Output WAV path for single preview")
    ap.add_argument(
        "--out-slug",
        default="VEBAY_VOICE_TEST_CLONE_3_SAC_THAI_48KHZ",
        help="Filename stem for mastered WAV",
    )
    ap.add_argument("--full-suite", action="store_true", help="Synthesize 5 professional narration contexts and master to -14.0 LUFS / -1.0 dBTP")
    ap.add_argument("--episode-script", type=Path, default=None, help="Optional episode dir whose script VO shots are rendered directly to one voice-only WAV")
    ap.add_argument("--upload-drive-folder", default="", help="Optional Google Drive folder ID to upload the generated test WAV")
    ap.add_argument("--no-denoise", action="store_true", help="Disable AI denoiser during voice enrollment")
    ap.add_argument("--restore-haidang", action="store_true", help="Remove cloned voice override and explicitly restore built-in Hải Đăng")
    args = ap.parse_args()

    if args.restore_haidang:
        res = restore_builtin_haidang_voice()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    denoise = not bool(args.no_denoise)
    scan_root = Path(args.scan_dir).resolve() if (args.scan_dir is not None and str(args.scan_dir).strip()) else _owner_voice_dir()
    mood_sources: dict[str, Path] = {}
    mood_sources.update(_discover_mood_sources(scan_root))

    for mood_key, arg_path in (("hook", args.hook), ("climax", args.climax), ("story", args.story), ("finale", args.finale)):
        if arg_path is not None:
            mood_sources[mood_key] = arg_path.resolve()

    ref_texts: dict[str, str] = {}
    for m_k, s_p in mood_sources.items():
        for txt_cand in (s_p.with_suffix(".txt"), scan_root / f"ref_{m_k}.txt", scan_root / f"huy_{m_k}.txt"):
            if txt_cand.is_file():
                rt_val = " ".join(txt_cand.read_text(encoding="utf-8", errors="ignore").split()).strip()
                if rt_val:
                    ref_texts[m_k] = rt_val
                    break

    enrolled: dict[str, Any]
    if mood_sources:
        if args.audio is not None:
            mood_sources["default"] = args.audio.resolve()
        enrolled = install_owner_voice_profiles(
            mood_sources,
            denoise=denoise,
            replace_all=False,
            ref_text=args.ref_text,
            ref_texts=ref_texts or None,
        )
    elif args.audio is not None:
        enrolled = install_owner_voice(args.audio.resolve(), denoise=denoise, ref_text=args.ref_text)
    else:
        status = owner_voice_status()
        if status.get("owner_voice_active"):
            enrolled = {
                "voice_id": DEFAULT_VOICE,
                "voice_label": OWNER_VOICE_DISPLAY,
                "owner_voice_active": True,
                "voice_profile": OWNER_VOICE_PROFILE,
                "phonetic_engine": PHONETIC_ENGINE_VERSION,
                "voice_source": "owner_cloned_voice",
                "owner_voice_dir": str(ROOT / "cache" / "vieneu_owner_voice"),
                "ref_sha256": status.get("owner_voice_sha256"),
                "three_mood_ready": status.get("three_mood_ready"),
                "active_profiles": status.get("active_profiles"),
                "profiles": status.get("profiles"),
            }
            if args.scan_dir is None and not args.full_suite and args.episode_script is None:
                print(json.dumps({**enrolled, "package_status": package_status(use_cache=False)}, ensure_ascii=False, indent=2))
                return 0
            if args.scan_dir is not None and not args.full_suite and args.episode_script is None:
                print(json.dumps({**enrolled, "note": "No new huy_hook/huy_story/huy_finale files found; keeping existing active profile", "package_status": package_status(use_cache=False)}, ensure_ascii=False, indent=2))
                return 0
        else:
            ap.error("Pass <audio>, --hook/--story/--finale, --scan-dir, --episode-script, or --restore-haidang")

    owner_dir = Path(enrolled["owner_voice_dir"])

    if args.episode_script is not None:
        ep_dir = args.episode_script.resolve()
        timeline = parse_script(ep_dir)
        shots = [s for s in (timeline.get("shots") or []) if str(s.get("voice") or "").strip()]
        if not shots:
            raise RuntimeError(f"Không có shot VO trong {ep_dir}")
        entries = [
            (str(s.get("id") or f"SHOT_{idx + 1:02d}"), idx, len(shots), str(s.get("voice") or "").strip())
            for idx, s in enumerate(shots)
        ]
        slug = str(args.out_slug or f"VEBAY_VOICE_TEST_{ep_dir.name}_48KHZ").strip()
        master_wav = (args.out or (owner_dir / f"{slug}.wav")).resolve()
        report_payload = _run_clips_suite(
            entries,
            enrolled=enrolled,
            owner_dir=owner_dir,
            clips_dir=owner_dir / "ep_preview" / ep_dir.name,
            master_wav=master_wav,
            report_path=owner_dir / f"{slug}_report.json",
            gap_sec=0.16,
            upload_folder=args.upload_drive_folder.strip(),
        )
        print(json.dumps(report_payload, ensure_ascii=False, indent=2))
        return 0

    if args.full_suite:
        master_wav = (args.out or (owner_dir / f"{args.out_slug}.wav")).resolve()
        report_payload = _run_clips_suite(
            list(FIVE_CONTEXT_SUITE),
            enrolled=enrolled,
            owner_dir=owner_dir,
            clips_dir=owner_dir / "suite",
            master_wav=master_wav,
            report_path=owner_dir / "voice_clone_test_report.json",
            gap_sec=0.16,
            upload_folder=args.upload_drive_folder.strip(),
        )
        print(json.dumps(report_payload, ensure_ascii=False, indent=2))
        return 0

    out_wav = (args.out or (owner_dir / "sample_preview.wav")).resolve()
    sample = synthesize(
        args.text,
        out_wav,
        mode="v3turbo",
        voice=DEFAULT_VOICE,
        use_cache=False,
    )
    payload: dict[str, Any] = {
        **enrolled,
        "sample_wav": str(out_wav),
        "sample_duration_sec": sample.get("duration_seconds"),
        "sample_rate": sample.get("sample_rate"),
        "owner_mood_requested": sample.get("owner_mood_requested"),
        "owner_mood_resolved": sample.get("owner_mood_resolved"),
        "shaped_text": sample.get("shaped_text"),
    }
    if args.upload_drive_folder.strip():
        payload["drive_upload"] = _upload_to_drive(out_wav, args.upload_drive_folder.strip())
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
