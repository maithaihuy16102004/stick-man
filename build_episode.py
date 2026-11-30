"""Build any episode from its own Markdown, configuration, and assets."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from engine.production_pipeline import audit, lock_timeline_to_spoken_wav, render
from engine.production_acceptance import evaluate_episode
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import synthesize_episode


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", required=True)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--accept", choices=("SMOKE_TEST", "REGRESSION", "PRODUCTION_RELEASE"))
    args = parser.parse_args()
    if not re.fullmatch(r"EP_[A-Za-z0-9_]+", args.episode):
        parser.error("episode ID must use EP_ followed by letters, digits or underscores")
    folder = ROOT / "episodes" / args.episode
    if not folder.is_dir():
        parser.error(f"missing episode folder: {folder}")
    if args.accept:
        print(json.dumps(evaluate_episode(folder, args.accept), ensure_ascii=False, indent=2))
        return
    timeline = parse_script(folder)
    report = audit(folder, timeline)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.audit:
        return
    voice_config = folder / "audio" / "voice_config.json"
    missing_voice = any(not (folder / "audio" / f"{shot['id']}.wav").is_file() for shot in timeline["shots"])
    if missing_voice and voice_config.is_file():
        print("VOICE_SYNTHESIS VieNeu-TTS: generating real shot WAV files", flush=True)
        synthesize_episode(folder)
    elif missing_voice:
        missing = [shot["id"] for shot in timeline["shots"] if not (folder / "audio" / f"{shot['id']}.wav").is_file()]
        raise FileNotFoundError(
            f"missing spoken WAV for {missing}; add audio/voice_config.json for VieNeu-TTS or upload real WAV files"
        )
    timeline = lock_timeline_to_spoken_wav(folder, timeline)
    lock = timeline["voice_timeline_lock"]
    extended = [item for item in lock["shots"] if item["extended_frames"]]
    print(
        f"VOICE_TIMELINE_LOCK {lock['locked_total_frames']}/{timeline['fps']} frames; "
        f"extended_shots={len(extended)}",
        flush=True,
    )
    result = render(folder, timeline)
    print(f"Rendered: {result}")


if __name__ == "__main__":
    main()
