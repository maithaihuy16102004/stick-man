"""Render the first N compiled shots through the real NASA map-only MP4 path."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.production_pipeline import render


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", required=True, type=Path)
    parser.add_argument("--shots", type=int, default=1)
    args = parser.parse_args()
    episode = args.episode.resolve()
    timeline = json.loads((episode / "episode_timeline.json").read_text(encoding="utf-8"))
    if not timeline.get("shots"):
        raise ValueError("episode timeline has no shots")
    count = max(1, min(int(args.shots), len(timeline["shots"])))
    timeline["shots"] = timeline["shots"][:count]
    timeline["total_frames"] = int(timeline["shots"][-1]["end_frame"])
    output = render(episode, timeline)
    print(output)


if __name__ == "__main__":
    main()
