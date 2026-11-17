# VieNeu voice audition for Wukong EP001 — run on Mai's Windows PC.
#
# Mai's casting rules (2026-11-17): Northern (mien Bac) voices only,
# male voices for male characters, female voices for female
# characters, non-human voices flexible per story. ATLAS cannot hear,
# so Mai judges "hay + tron vanh ro chu" (good-sounding, crisp and
# clear) by ear from these clips.
#
# Candidates are picked from the documented VieNeu-TTS v3 Turbo roster
# only: editors' picks (naturalness/stability) + News voices
# (clearest articulation). Quang Son (Central) and Thuy Dung
# (Southern) are deliberately NOT here.
#
# Requirements: `pip install vieneu` (CPU/ONNX build is fine).
# Run:  python vieneu_audition.py
# Output: ./vieneu_audition/*.wav + SHEET.md
#
# The script never substitutes a voice: a candidate missing from the
# installed SDK is reported and skipped. Old voice names are accepted
# as aliases (SDK 3.8.2 renames: Anh Khoi -> Thien Minh,
# Minh Quan Pro -> Hai Dang, Manh Dung -> Quoc Tuan).
from __future__ import annotations

import sys
from pathlib import Path

# (line_id -> text) — verbatim V3/V4 script lines, full diacritics.
LINES_DIACRITICS = {
    "L001": "Ta thua đúng một ván cược. Cái giá? Năm trăm năm dưới cục đá này.",
    "L019": ("Nặng một vạn ba nghìn năm trăm cân mà cất vừa bên tai! Mấy vị Long Vương "
             "còn tặng ta cả giáp vàng, mũ phượng và hài đi mây. Full đồ rồi!"),
    "L031": "Hội Bàn Đào sắp mở. Nhưng trong danh sách khách mời không có Đại Thánh.",
    "L042": ("Nếu ngươi nhảy ra khỏi lòng bàn tay ta, Ngọc Hoàng sẽ nhường ngôi. "
             "Nếu thua, hãy trở về tu luyện."),
}

# (clip tag, line_id, voice candidates in preference order)
CLIPS = [
    ("ngokhong_L001", "L001", ["Thiện Minh", "Anh Khôi"]),
    ("ngokhong_L001", "L001", ["Hải Đăng", "Minh Quân Pro", "Minh Quân"]),
    ("ngokhong_L001", "L001", ["Minh Đức"]),
    ("ngokhong_L019", "L019", ["Thiện Minh", "Anh Khôi"]),
    ("ngokhong_L019", "L019", ["Hải Đăng", "Minh Quân Pro", "Minh Quân"]),
    ("ngokhong_L019", "L019", ["Minh Đức"]),
    ("tiennu_L031", "L031", ["Trúc Ly"]),
    ("tiennu_L031", "L031", ["Mai Anh"]),
    ("tiennu_L031", "L031", ["Ngọc Huyền"]),
    ("nhulai_L042", "L042", ["Hải Đăng", "Minh Quân Pro", "Minh Quân"]),
    ("nhulai_L042", "L042", ["Minh Đức"]),
    # One clip with an inline emotion cue (VieNeu EXPERIMENTAL):
    # the [cười] tag must be heard, not assumed to work.
    ("ngokhong_L019_cuoi", "L019", ["Thiện Minh", "Anh Khôi"]),
]

OUT = Path(__file__).resolve().parent / "vieneu_audition"


def _installed_voices(tts):
    try:
        listed = tts.list_preset_voices()
    except Exception as exc:  # noqa: BLE001 - report, don't crash
        print(f"list_preset_voices() failed: {exc}")
        return None
    names = set()
    for item in listed:
        if isinstance(item, (list, tuple)):
            names.update(str(x) for x in item)
        else:
            names.add(str(item))
    return names


def main() -> int:
    try:
        from vieneu import Vieneu
    except ImportError:
        print("The 'vieneu' package is not installed.")
        print("Install it first:  pip install vieneu")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    tts = Vieneu()
    installed = _installed_voices(tts)
    if installed is not None:
        print(f"Installed preset voices: {len(installed)}")
    sheet = ["# VieNeu audition — Wukong EP001 (Northern voices only)",
             "",
             "Judge by ear: hay + tron vanh ro chu. Male voices for male",
             "characters, female voices for female characters.",
             "",
             "| File | Line | Voice | Note |",
             "|---|---|---|---|---|"]
    made = 0
    for tag, line_id, candidates in CLIPS:
        voice = None
        for cand in candidates:
            if installed is None or cand in installed:
                voice = cand
                break
        if voice is None:
            print(f"SKIP {tag}: none of {candidates} is installed; "
                  "no substitute voice used.")
            continue
        text = LINES_DIACRITICS[line_id]
        note = ""
        if tag.endswith("_cuoi"):
            text = "[cười] " + text
            note = "inline [cười] cue test (experimental)"
        fname = f"{tag}_{voice.replace(' ', '_')}.wav"
        out_path = OUT / fname
        print(f"synthesizing {fname} ...")
        audio = tts.infer(text, voice=voice)
        tts.save(audio, str(out_path))
        sheet.append(f"| {fname} | {line_id} | {voice} | {note} |")
        made += 1
    (OUT / "SHEET.md").write_text("\n".join(sheet) + "\n",
                                  encoding="utf-8")
    print(f"done: {made} clips in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
