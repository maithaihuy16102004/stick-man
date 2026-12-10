"""Audit an encoded VEBAY preview; report measured evidence and unknowns.

This checks the exported MP4, not only the in-memory timeline. OCR cannot
prove artistic quality or that a map feature means what the narration says.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import subprocess
import unicodedata
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageStat
import numpy as np
from scipy.signal import correlate


TESSERACT = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")


def command(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
    if check and result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr[-1000:]}")
    return result


def words(text: str) -> set[str]:
    plain = unicodedata.normalize("NFD", text.casefold())
    plain = "".join(char for char in plain if unicodedata.category(char) != "Mn")
    return {word for word in re.findall(r"[a-z0-9]+", plain) if len(word) > 1}


def sampled_frames(folder: Path, video: Path, shots: list[dict], fps: int) -> list[dict]:
    output = folder / "reports" / "cli_preview_frames"
    output.mkdir(parents=True, exist_ok=True)
    first = int(shots[0]["start_frame"])
    points: dict[int, set[str]] = {}
    for shot in shots:
        start = int(shot["start_frame"]) - first
        end = int(shot["end_frame"]) - first
        if end <= start:
            raise ValueError(f"invalid shot range: {shot['id']}")
        for frame, label in ((start + min(12, end - start - 1), "entry"),
                             (start + min(fps, (end - start) // 2), "text"),
                             (start + (end - start) // 2, "element"),
                             (end - 1, "exit")):
            points.setdefault(frame, set()).add(f"{shot['id']}:{label}")
        if start > 0:
            transition = shot.get("transition_in") or shot.get("editorial", {}).get("transition_in") or {}
            duration = min(24, max(1, int(transition.get("duration_frames", 4))))
            for frame in [start - 1, *(start + local for local in range(min(duration + 1, end - start)))]:
                points.setdefault(frame, set()).add(f"{shot['id']}:transition")
    samples = []
    for frame, labels in sorted(points.items()):
        path = output / f"frame_{frame:05d}.png"
        command(["ffmpeg", "-y", "-v", "error", "-i", str(video),
                 "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", str(path)])
        if not path.is_file():
            raise RuntimeError(f"missing decoded frame {frame}")
        samples.append({"frame": frame, "seconds": round(frame / fps, 3),
                        "labels": sorted(labels), "path": str(path)})
    return samples


def contact_sheet(folder: Path, samples: list[dict]) -> Path:
    columns = 5
    cell = (216, 384)
    sheet = Image.new("RGB", (cell[0] * columns,
                              cell[1] * math.ceil(len(samples) / columns)), "#080c12")
    for index, row in enumerate(samples):
        with Image.open(row["path"]) as source:
            sheet.paste(source.convert("RGB").resize(cell, Image.Resampling.LANCZOS),
                        ((index % columns) * cell[0], (index // columns) * cell[1]))
    target = folder / "reports" / "cli_preview_contact_sheet.jpg"
    sheet.save(target, quality=90)
    return target


def ocr(path: Path) -> list[dict]:
    if not TESSERACT.is_file():
        raise FileNotFoundError(f"Vietnamese OCR engine missing: {TESSERACT}")
    rows = []
    observations = [(path, 1, 0, "11")]
    with Image.open(path) as source:
        cropped = source.crop((0, round(source.height * .055),
                               source.width, round(source.height * .27)))
        crop_path = path.with_name(path.stem + "_headline.png")
        cropped.resize((cropped.width * 2, cropped.height * 2),
                       Image.Resampling.LANCZOS).save(crop_path)
        observations.append((crop_path, 2, round(source.height * .055), "6"))
    for image_path, scale, top_offset, segmentation in observations:
        result = command([str(TESSERACT), str(image_path), "stdout", "-l", "vie+eng",
                          "--psm", segmentation, "tsv"])
        for row in csv.DictReader(result.stdout.splitlines(), delimiter="\t"):
            if not row.get("text", "").strip():
                continue
            try:
                confidence = float(row["conf"])
                if confidence < 25:
                    continue
                x, y, width, height = (int(row[key]) for key in
                                       ("left", "top", "width", "height"))
                rows.append({"text": row["text"], "conf": confidence,
                             "box": [round(x / scale), round(y / scale) + top_offset,
                                     round(width / scale), round(height / scale)]})
            except (KeyError, ValueError):
                continue
    return rows


def detect_video_span(video: Path, filter_name: str) -> list[str]:
    result = command(["ffmpeg", "-hide_banner", "-i", str(video),
                      "-vf", filter_name, "-an", "-f", "null", "NUL"], check=False)
    if result.returncode:
        raise RuntimeError(f"{filter_name}: {result.stderr[-1000:]}")
    pattern = "black_start:" if filter_name.startswith("blackdetect") else "freeze_start:"
    return [line.strip() for line in result.stderr.splitlines() if pattern in line]


def decode_audio(path: Path, rate: int = 16_000) -> np.ndarray:
    result = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path),
                             "-ac", "1", "-ar", str(rate), "-f", "f32le", "pipe:1"],
                            capture_output=True)
    if result.returncode:
        raise RuntimeError(f"audio decode failed: {path}: {result.stderr[-300:]!r}")
    return np.frombuffer(result.stdout, dtype="<f4")


def loudness(video: Path) -> dict[str, float]:
    result = command(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video),
                      "-filter_complex", "ebur128=peak=true", "-f", "null", "NUL"])
    summary = result.stderr[result.stderr.rfind("Summary:"):]
    integrated = re.search(r"I:\s*(-?\d+(?:\.\d+)?) LUFS", summary)
    peak = re.search(r"Peak:\s*(-?\d+(?:\.\d+)?) dBFS", summary)
    if not integrated or not peak:
        raise RuntimeError("EBU R128 summary missing integrated loudness or true peak")
    return {"integrated_lufs": float(integrated.group(1)),
            "true_peak_dbtp": float(peak.group(1))}


def audio_match(mix: np.ndarray, source: np.ndarray, expected: float,
                tolerance: float = .18, rate: int = 16_000) -> dict:
    # Compare waveform, not just RMS presence. This identifies a real cue
    # embedded in the exported AAC mix even under narration and BGM.
    if source.size < rate // 20:
        return {"matched": False, "reason": "source shorter than 50 ms"}
    template = source[:min(source.size, rate * 2)].astype(np.float64)
    if np.linalg.norm(template) < 1e-6:
        return {"matched": False, "reason": "source audio is silent"}
    lower = max(0, round((expected - tolerance) * rate))
    upper = min(mix.size, round((expected + tolerance) * rate) + template.size)
    candidate = mix[lower:upper].astype(np.float64)
    if candidate.size < template.size:
        return {"matched": False, "reason": "source extends beyond encoded audio"}
    numerators = correlate(candidate, template, mode="valid", method="fft")
    squares = np.concatenate(([0.0], np.cumsum(candidate * candidate)))
    energy = np.maximum(0.0, squares[template.size:] - squares[:-template.size])
    scores = numerators / np.maximum(1e-8, np.sqrt(energy) * np.linalg.norm(template))
    best = int(np.argmax(np.abs(scores)))
    actual = (lower + best) / rate
    peak = float(abs(scores[best]))
    return {"matched": peak >= .12 and abs(actual - expected) <= tolerance,
            "correlation": round(peak, 4), "expected_seconds": round(expected, 3),
            "actual_seconds": round(actual, 3), "drift_seconds": round(actual - expected, 3)}


def audit(folder: Path, video: Path, log: Path) -> dict:
    selection = json.loads((folder / "reports" / "script_preview_selection.json").read_text(encoding="utf-8"))
    timeline = json.loads((folder / "episode_timeline.json").read_text(encoding="utf-8"))
    selected = [shot for shot in timeline["shots"] if shot["id"] in selection["shot_ids"]]
    selected.sort(key=lambda row: selection["shot_ids"].index(row["id"]))
    fps = int(timeline["fps"])
    expected_frames = sum(int(s["end_frame"]) - int(s["start_frame"]) for s in selected)
    probe = json.loads(command(["ffprobe", "-v", "error", "-show_entries",
                                "format=duration:stream=codec_type,codec_name,width,height,nb_frames,avg_frame_rate,duration",
                                "-of", "json", str(video)]).stdout)
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    picture = streams.get("video", {})
    sound = streams.get("audio", {})
    checks = {
        "frame_count": int(picture.get("nb_frames", -1)) == expected_frames,
        "fps": Fraction(picture.get("avg_frame_rate", "0")) == fps,
        "portrait_canvas": (picture.get("width"), picture.get("height")) == (720, 1280),
        "has_audio": bool(sound),
        "duration": abs(float(probe["format"]["duration"]) - expected_frames / fps) <= 1 / fps + .02,
    }
    if sound.get("duration"):
        checks["audio_duration"] = abs(float(sound["duration"]) - expected_frames / fps) <= .05
    meters = loudness(video)
    checks["delivery_loudness"] = -16 <= meters["integrated_lufs"] <= -12
    checks["true_peak_safe"] = meters["true_peak_dbtp"] <= -1
    mix = decode_audio(video)
    first_frame = int(selected[0]["start_frame"])
    audio_events = []
    for shot in selected:
        start = (int(shot["start_frame"]) - first_frame) / fps
        voice_path = folder / "audio" / f"{shot['id']}.wav"
        voice = audio_match(mix, decode_audio(voice_path), start)
        audio_events.append({"kind": "voice", "shot": shot["id"], **voice})
        offsets = timeline.get("audio", {}).get("sfx_offsets", {}).get(shot["id"], {})
        for ordinal, cue in enumerate(shot.get("sfx", [])):
            offset = float(offsets[cue]) if cue in offsets else min(.36 * ordinal, .72)
            path = folder / "audio" / "sfx" / f"{cue}.wav"
            result = audio_match(mix, decode_audio(path), start + offset)
            audio_events.append({"kind": "sfx", "shot": shot["id"], "cue": cue, **result})
    checks["voice_waveform_sync"] = all(row["matched"] for row in audio_events
                                        if row["kind"] == "voice")
    checks["sfx_waveform_sync"] = all(row["matched"] for row in audio_events
                                      if row["kind"] == "sfx")
    samples = sampled_frames(folder, video, selected, fps)
    sheet = contact_sheet(folder, samples)
    for sample in samples:
        with Image.open(sample["path"]) as frame:
            grey = frame.convert("L").resize((160, 284), Image.Resampling.BILINEAR)
            sample["luma"] = round(ImageStat.Stat(grey).mean[0], 2)
            sample["contrast"] = round(ImageStat.Stat(grey).stddev[0], 2)
            sample["size"] = list(frame.size)
    checks["sampled_frames_visible"] = all(row["contrast"] >= 5 for row in samples)
    transitions = []
    transition_sharp_enough = True
    for shot in selected[1:]:
        boundary = int(shot["start_frame"]) - int(selected[0]["start_frame"])
        before = next(row for row in samples if row["frame"] == boundary - 1)
        after = next(row for row in samples if row["frame"] == boundary)
        with Image.open(before["path"]) as left, Image.open(after["path"]) as right:
            difference = ImageStat.Stat(ImageChops.difference(
                left.convert("L").resize((160, 284)),
                right.convert("L").resize((160, 284)))).mean[0]
        spec = shot.get("transition_in") or shot.get("editorial", {}).get("transition_in") or {}
        clarity = None
        if spec.get("kind") == "whip_pan":
            duration = min(24, int(spec.get("duration_frames", 0)))
            sampled = [row for row in samples if boundary <= row["frame"] < boundary + duration]
            def sharpness(path: str) -> float:
                with Image.open(path) as image:
                    edges = image.convert("L").filter(ImageFilter.FIND_EDGES)
                    return ImageStat.Stat(edges).stddev[0]
            reference = max(1.0, sharpness(before["path"]))
            clarity = min(sharpness(row["path"]) / reference for row in sampled)
            transition_sharp_enough = transition_sharp_enough and clarity >= .55
        transitions.append({"shot": shot["id"], "boundary_frame": boundary,
                            "frame_difference": round(difference, 3),
                            "minimum_clarity_ratio": round(clarity, 3) if clarity is not None else None})
    checks["transition_clarity"] = transition_sharp_enough
    black = detect_video_span(video, "blackdetect=d=0.016:pix_th=0.05:pic_th=0.98")
    frozen = detect_video_span(video, "freezedetect=n=-55dB:d=2.5")
    checks["no_black_spans"] = not black
    checks["no_long_frozen_spans"] = not frozen
    text_checks = []
    for shot in selected:
        expected = " ".join(str(item.get("text", "")) for item in shot.get("overlays", [])
                            if item.get("type") in {"kinetic_popup", "kinetic_headline"}).strip()
        if not expected:
            continue
        row = next((item for item in samples if f"{shot['id']}:text" in item["labels"]), None)
        if row is None:
            continue
        detected = ocr(Path(row["path"]))
        expected_words = words(expected)
        seen = set().union(*(words(item["text"]) for item in detected)) if detected else set()
        recall = len(expected_words & seen) / max(1, len(expected_words))
        # Check every detected top headline word, including any word at an edge.
        top_words = [item for item in detected if item["box"][1] < 1280 * .35
                     and words(item["text"]) & expected_words]
        safe = all(36 <= item["box"][0] and item["box"][0] + item["box"][2] <= 684
                   for item in top_words)
        text_checks.append({"shot": shot["id"], "expected": expected,
                            "ocr_recall": round(recall, 3), "safe_box": safe,
                            "detected": top_words})
    checks["headline_ocr_visible"] = all(item["ocr_recall"] >= .5 for item in text_checks)
    checks["headline_safe_area"] = all(item["safe_box"] for item in text_checks)
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    issues = [line for line in lines if re.search(r"\b(?:warning|error|traceback|failed)\b", line, re.I)]
    checks["render_log_no_errors"] = not any(re.search(r"error|traceback|failed", line, re.I) for line in issues)
    checks["render_log_has_media_qa"] = any(line.startswith("MEDIA_QA") for line in lines)
    report = {"schema": "vebay.cli-preview-qa.v1", "status": "PASS" if all(checks.values()) else "FAIL",
              "checks": checks, "video": str(video), "probe": probe, "expected_frames": expected_frames,
              "samples": samples, "contact_sheet": str(sheet),
              "transitions": transitions, "text": text_checks,
              "audio_events": audio_events, "loudness": meters,
              "black_spans": black, "frozen_spans": frozen, "render_log_issues": issues,
              "limits": ["OCR cannot prove geographic accuracy, aesthetic quality, or semantic audio sync.",
                         "Without tracked object boxes, text versus map-element overlap is unverified."]}
    target = folder / "reports" / "cli_preview_qa.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("video", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    result = audit(args.episode.resolve(), args.video.resolve(), args.log.resolve())
    print(json.dumps({"status": result["status"], "checks": result["checks"],
                      "report": str((args.episode / "reports" / "cli_preview_qa.json").resolve())},
                     ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
