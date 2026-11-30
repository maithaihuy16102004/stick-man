"""Make original acceptance inputs; the engine itself has no episode content."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from vieneu import Vieneu


root = Path(__file__).resolve().parent
previous = root.parent / "EP_VISUAL_ACCEPTANCE"
characters = root / "characters" / "ACTOR_A"
characters.mkdir(parents=True, exist_ok=True)
for source in (previous / "characters" / "ACTOR_A").glob("*.png"):
    shutil.copy2(source, characters / source.name)

config = json.loads((previous / "episode_config.json").read_text(encoding="utf-8"))
config["scene"]["character_rigs"] = {
    "ACTOR_A": {"shoulder": [.625, .383], "upper": .58, "lower": .58,
                "bend": 1, "stroke": .038, "ink": [19, 17, 19]}
}
config["scene"]["character_light_id"] = "activation wash"
config["scene"]["character_light_reference_energy"] = 1800
for prop in config["scene"]["props"]:
    prop["model"] = {"console body": "control_console", "console button": "push_button",
                     "lit display": "display", "reactor column": "reactor"}.get(prop["id"], "block")
    prop["hero"] = prop["model"] != "block"
config["scene"]["effect_timeline"] = [
    {"object": "console button", "start_frame": 144, "end_frame": 152, "emission": [.05, 1.5]},
    {"object": "lit display glass", "start_frame": 147, "end_frame": 161, "emission": [.25, 2.3]},
    {"object": "reactor column", "start_frame": 152, "end_frame": 182, "emission": [0, .65]},
    {"object": "activation wash", "start_frame": 148, "end_frame": 174, "energy": [0, 580]},
]
config["cameras"] = {
    "SHOT_01": {"position": [3.4, -8.7, 4.2], "end_position": [2.8, -7.8, 3.8],
                "target": [0, 0, 1.45], "lens": 32},
    "SHOT_02": {"position": [-2.6, -5.9, 2.8], "end_position": [.6, -5.3, 2.7],
                "target": [-.8, -.8, 1.0], "end_target": [-.35, -.4, 1.1], "lens": 40},
    "SHOT_03": {"position": [-1.2, -4.4, 2.4], "end_position": [-.8, -3.7, 2.1],
                "target": [-.75, -.55, 1.25], "lens": 50, "end_lens": 54},
    "SHOT_04": {"position": [-1.5, -4.2, 2.6], "end_position": [-.9, -4.0, 2.5],
                "target": [-.85, -.1, 1.4], "lens": 49},
    "SHOT_05": {"position": [2.6, -6.3, 3.4], "end_position": [3.9, -9.2, 4.5],
                "target": [0, 0, 1.6], "lens": 36, "end_lens": 29},
}
config["actions"] = {
    "SHOT_01": {"ACTOR_A": [
        {"at": 0, "action": "idle", "world": [-1.25, -1.8, 0]},
        {"at": .45, "action": "walk", "world": [-.95, -1.6, 0]},
        {"at": .88, "action": "look", "world": [-.85, -1.3, 0]}]},
    "SHOT_02": {"ACTOR_A": [
        {"at": 0, "action": "look", "world": [-.85, -1.3, 0]},
        {"at": .22, "action": "walk", "world": [-.9, -.75, 0]},
        {"at": .83, "action": "reach", "world": [-.87, -.05, 0]}]},
    "SHOT_03": {"ACTOR_A": [
        {"at": 0, "action": "reach", "world": [-.87, -.05, 0]},
        {"at": .32, "action": "press", "interaction": "press", "target": "console button",
         "world": [-.87, -.05, 0]},
        {"at": .58, "action": "react", "world": [-.87, -.05, 0]}]},
    "SHOT_04": {"ACTOR_A": [
        {"at": 0, "action": "react", "world": [-.87, -.05, 0]},
        {"at": .62, "action": "look", "world": [-.87, -.05, 0]}]},
    "SHOT_05": {"ACTOR_A": [
        {"at": 0, "action": "look", "world": [-.87, -.05, 0]},
        {"at": .4, "action": "point", "target": "lit display", "world": [-.52, 0, 0]},
        {"at": .9, "action": "idle", "world": [-.52, 0, 0]}]},
}
config["overlays"] = {
    "SHOT_01": [{"type": "kinetic_popup", "text": "ÁP SUẤT THẤP", "top": .1, "delay": .45}],
    "SHOT_04": [{"type": "kinetic_popup", "text": "HỆ THỐNG ĐÃ CHẠY", "top": .1, "delay": .3}],
    "SHOT_05": [{"type": "kinetic_popup", "text": "MỘT NÚT — CẢ HỆ THỐNG", "top": .1, "delay": .3}],
}
config["audio"]["sfx_offsets"] = {"SHOT_01": {"step": .7},
                                    "SHOT_03": {"click": .7},
                                    "SHOT_04": {"activate": .2},
                                    "SHOT_05": {"chime": .3}}
(root / "episode_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

audio = root / "audio"
(audio / "sfx").mkdir(parents=True, exist_ok=True)
shutil.copy2(previous / "audio" / "bgm.wav", audio / "bgm.wav")
for name in ("step", "click", "activate", "chime"):
    shutil.copy2(previous / "audio" / "sfx" / f"{name}.wav", audio / "sfx" / f"{name}.wav")
lines = [
    "Đèn báo áp suất đang nhấp nháy.",
    "Cậu ấy tìm thấy nút khởi động.",
    "Một cú nhấn, máy bắt đầu chạy.",
    "Luồng khí mát tràn vào căn phòng.",
    "Chỉ một nút, cả hệ thống hồi sinh.",
]
tts = Vieneu(mode="v3nano")
for index, line in enumerate(lines, 1):
    output = audio / f"SHOT_{index:02d}.wav"
    if not output.exists():
        tts.save(tts.infer(text=line, voice="Hữu Quân"), str(output))
    import wave
    with wave.open(str(output)) as source:
        seconds = source.getnframes() / source.getframerate()
    print(output.name, round(seconds, 3), flush=True)
    if seconds > 2.1:
        raise ValueError(f"voice too long for shot: {output.name}")
