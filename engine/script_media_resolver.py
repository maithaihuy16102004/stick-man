"""Automatically label and stage cleared meme/SFX assets for parsed shots."""
from __future__ import annotations

import json
import hashlib
import re
from pathlib import Path
from typing import Any

from .media_warehouse import get_item, list_items, stage_for_episode

SAFE_RIGHTS = {"ORIGINAL", "USER_OWNED", "CLEARED", "CC0"}

INTENTS: list[tuple[str, tuple[str, ...]]] = [
    ("impact", ("va chạm", "đâm", "đập", "chạm", "rơi", "ngã", "dừng gấp", "vỉa hè", "impact", "hit", "crash")),
    ("movement", ("chạy", "lao", "tăng tốc", "trượt", "lăn nhanh", "vút", "run", "rush", "speed", "whoosh")),
    ("surprise", ("bất ngờ", "ngạc nhiên", "hoảng", "giật mình", "sững", "surprise", "shocked", "panic")),
    ("awkward", ("ngơ ngác", "bối rối", "lúng túng", "im lặng", "awkward", "confused")),
    ("reveal", ("nhìn thấy", "phát hiện", "xuất hiện", "lộ ra", "mở ra", "reveal", "discover")),
    ("bounce", ("nảy", "bật", "lấy lại thăng bằng", "recovery", "bounce", "landing")),
    ("error", ("sai", "thất bại", "lỗi", "hỏng", "fail", "error")),
    ("comedy", ("hài", "buồn cười", "cười", "trò đùa", "punchline", "funny", "joke")),
    ("dramatic", ("kịch tính", "drama", "cao trào", "dramatic")),
    ("notification", ("thông báo", "điện thoại", "tin nhắn", "notification", "message")),
    ("tension", ("căng thẳng", "hồi hộp", "chờ đợi", "tension", "suspense")),
    ("stop", ("dừng", "phanh", "khựng", "stop", "brake")),
]

SFX_PRIORITY = ("impact", "movement", "surprise", "reveal", "awkward", "bounce", "error", "comedy", "dramatic", "notification", "tension", "stop")
MEME_PRIORITY = ("impact", "surprise", "awkward", "movement", "reveal", "comedy", "tension", "notification")


def _intents(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text.casefold())
    return [name for name, words in INTENTS if any(word in normalized for word in words)]


def _asset_for_label(label: str, selector: str) -> dict[str, Any] | None:
    candidates = [item for item in list_items() if label in item.get("labels", []) and item["rights_status"] in SAFE_RIGHTS]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item["id"])
    index = int(hashlib.sha256(f"{selector}:{label}".encode()).hexdigest()[:8], 16) % len(candidates)
    return candidates[index]


def resolve_timeline_media(folder: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    """Mutate timeline with automatically staged, reusable media cues.

    Selection is semantic and deliberately sparse: at most two SFX and one
    visual meme accent per shot. Explicit script SFX remain untouched.
    """
    report: dict[str, Any] = {"episode_id": timeline["episode_id"], "status": "READY", "shots": [], "missing_labels": []}
    audio = timeline.setdefault("audio", {})
    offsets = audio.setdefault("sfx_offsets", {})
    policy = timeline.get("content_policy", {})
    serious_subject = bool(policy.get("serious_subject", False))
    automatic_memes = bool(policy.get("automatic_memes", False))
    for shot_index, shot in enumerate(timeline["shots"]):
        text = " ".join((shot.get("voice", ""), shot.get("visual", ""), shot.get("popup", "")))
        intents = _intents(text)
        labels: list[str] = []
        staged: list[dict[str, Any]] = []
        shot_offsets = offsets.setdefault(shot["id"], {})
        duration = (shot["end_frame"] - shot["start_frame"]) / timeline["fps"]

        map_directed = str(shot.get("scene_type", "")).casefold() == "map_studio_stage"
        # Gemini's map director owns foreground sound for map-only episodes.
        # The older generic action classifier otherwise piles movement/reveal
        # cues on top of scripted and director cues.
        selected_sfx = ([] if shot.get("sfx_policy") == "explicit_none" or map_directed
                        else [name for name in SFX_PRIORITY if name in intents][:1])
        for order, name in enumerate(selected_sfx):
            label = f"sfx:{name}"
            labels.append(label)
            asset = _asset_for_label(label, shot["id"])
            if not asset:
                report["missing_labels"].append({"shot": shot["id"], "label": label})
                continue
            cue = f"AUTO_{shot['id']}_{name}_{asset['id'][-6:]}"
            target = stage_for_episode(asset["id"], folder, f"{cue}{Path(asset['relative_path']).suffix}")
            if cue not in shot["sfx"]:
                shot["sfx"].append(cue)
            shot_offsets[cue] = round(min(max(.08, duration * (.48 + order * .18)), max(.08, duration - .12)), 3)
            staged.append({"label": label, "asset_id": asset["id"], "path": target.relative_to(folder).as_posix(), "offset_sec": shot_offsets[cue]})

        transition = dict(shot.get("transition_in") or {})
        if (shot_index > 0 and shot.get("sfx_policy") == "auto" and not map_directed
                and not selected_sfx
                and transition.get("kind") not in {None, "hard_cut"}):
            label = "sfx:transition"
            labels.append(label)
            asset = _asset_for_label(label, shot["id"])
            if asset:
                cue = f"AUTO_{shot['id']}_transition_{asset['id'][-6:]}"
                target = stage_for_episode(asset["id"], folder, f"{cue}{Path(asset['relative_path']).suffix}")
                if cue not in shot["sfx"]:
                    shot["sfx"].append(cue)
                shot_offsets[cue] = 0.0
                staged.append({"label": label, "asset_id": asset["id"],
                               "path": target.relative_to(folder).as_posix(), "offset_sec": 0.0})
            else:
                report["missing_labels"].append({"shot": shot["id"], "label": label})

        selected_meme = (None if serious_subject or not automatic_memes else
                         next((name for name in MEME_PRIORITY if name in intents), None))
        if selected_meme:
            label = f"meme:{selected_meme}"
            labels.append(label)
            asset = _asset_for_label(label, shot["id"])
            if asset:
                target = stage_for_episode(asset["id"], folder)
                overlay = {
                    "type": "meme_asset", "path": target.relative_to(folder).as_posix(),
                    "label": label, "delay": .46, "reveal": .12, "width": .28,
                    "x": .76, "y": .24,
                }
                if not any(item.get("type") == "meme_asset" and item.get("label") == label for item in shot["overlays"]):
                    shot["overlays"].append(overlay)
                staged.append({"label": label, "asset_id": asset["id"], "path": target.relative_to(folder).as_posix()})
            else:
                report["missing_labels"].append({"shot": shot["id"], "label": label})

        shot["media_labels"] = labels
        report["shots"].append({"shot": shot["id"], "intents": intents, "labels": labels, "assets": staged})

    if report["missing_labels"]:
        report["status"] = "PARTIAL"
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "auto_media_plan.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
