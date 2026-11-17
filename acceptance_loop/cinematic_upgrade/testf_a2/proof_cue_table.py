"""A2 proof (c): cue-extraction before/after table on the 4 texts.

BEFORE side, two evidence grades (labelled in the output):
  * Hitler SC01: the RECORDED old cue list from the real job
    record (jobs/req_b741afd59822/scene_package.json, SC01
    action_cues) on the verbatim scene action_text -- measured,
    not reconstructed.
  * The other 3 texts: RECONSTRUCTED old behaviour from the two
    old map entries quoted verbatim in CONTAMINATION_INVESTIGATION.md
    (r"\\bcúi\\b|\\bnhặt\\b" -> bend_pick,
    r"\\bnhận\\b|\\blấy\\b" -> take). The full old map was not
    preserved (no git history), so only the DECISIVE cues
    (bend_pick / take presence; take_out / head_tilt did not exist
    in the old map) are claimed for these rows, not the full list.

AFTER side: the new phrase-aware extractor, run live.

Outputs: cue_before_after.md, cue_before_after.json.
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))
HERE = os.path.dirname(os.path.abspath(__file__))

from ai_clip_studio.vi_script_parser import extract_action_cues  # noqa: E402

AGENT = os.path.expanduser("~/workspace/agent")

# The two old map entries, quoted verbatim from the investigation
# record (CONTAMINATION_INVESTIGATION.md §3).
OLD_BEND_PICK = re.compile(r"\bcúi\b|\bnhặt\b")
OLD_TAKE = re.compile(r"\bnhận\b|\blấy\b")

TEXTS = {
    "hitler_sc01": None,  # verbatim job action_text, read live
    "minh_lan_pickup": "Minh cúi xuống nhặt chiếc ví dưới đất.",
    "zeus_forge": ("Một Cyclops đưa tia sét thần thánh cho Zeus. "
                   "Zeus nhận bằng tay phải. Cyclops đập búa."),
    "office_fixture": ("An cúi đầu chào khách. "
                       "Cô lấy điện thoại từ túi quần. "
                       "Cô mỉm cười và vẫy tay."),
}


def old_decisive(text):
    """Decisive old-map cues from the two documented entries."""
    normed = text.lower()
    return {
        "bend_pick": bool(OLD_BEND_PICK.search(normed)),
        "take": bool(OLD_TAKE.search(normed)),
        "take_out": False,  # did not exist in the old map
        "head_tilt": False,  # did not exist in the old map
    }


def main():
    import json as _json
    with open(os.path.join(
            AGENT, "jobs/req_b741afd59822/scene_package.json"),
            encoding="utf-8") as fh:
        package = _json.load(fh)
    scene = package["scenes"][0]
    TEXTS["hitler_sc01"] = scene["action_text"]
    recorded_old = list(scene["action_cues"])

    rows = []
    for key, text in TEXTS.items():
        new_cues = extract_action_cues(text)
        new_decisive = {
            "bend_pick": "bend_pick" in new_cues,
            "take": "take" in new_cues,
            "take_out": "take_out" in new_cues,
            "head_tilt": "head_tilt" in new_cues,
        }
        row = {
            "text_id": key,
            "text": text,
            "old_decisive": old_decisive(text),
            "new_cues": new_cues,
            "new_decisive": new_decisive,
        }
        if key == "hitler_sc01":
            row["old_recorded_cues"] = recorded_old
            row["old_evidence"] = (
                "RECORDED: jobs/req_b741afd59822/scene_package.json "
                "SC01 action_cues")
        else:
            row["old_evidence"] = (
                "RECONSTRUCTED from the two old map entries quoted "
                "in CONTAMINATION_INVESTIGATION.md §3 (full old "
                "map not preserved); decisive cues only")
        rows.append(row)

    # Verdicts (asserted, not narrated).
    hitler, minh, zeus, office = rows
    assert hitler["old_decisive"]["bend_pick"] is True
    assert hitler["new_decisive"]["bend_pick"] is False
    assert hitler["new_decisive"]["take_out"] is True
    assert minh["old_decisive"]["bend_pick"] is True
    assert minh["new_decisive"]["bend_pick"] is True
    assert zeus["new_decisive"]["bend_pick"] is False
    assert office["old_decisive"]["bend_pick"] is True
    assert office["new_decisive"]["bend_pick"] is False
    assert office["new_decisive"]["take_out"] is True

    def _yn(value):
        return "YES" if value else "no"

    lines = [
        "# Cue extraction before / after (A2 proof c)",
        "",
        "BEFORE evidence grades: the Hitler row uses the RECORDED old",
        "cue list from the real job record; the other rows reconstruct",
        "the old behaviour from the two old map entries quoted verbatim",
        "in CONTAMINATION_INVESTIGATION.md §3 (the full old map was not",
        "preserved -- no git history -- so only decisive cues are",
        "claimed there). AFTER is the new phrase-aware extractor,",
        "run live on the same texts.",
        "",
        "| Text | OLD bend_pick | OLD take | NEW cues |",
        "|---|---|---|---|",
    ]
    for row in rows:
        old = row["old_decisive"]
        lines.append(
            f"| {row['text_id']} | {_yn(old['bend_pick'])} | "
            f"{_yn(old['take'])} | `{', '.join(row['new_cues'])}` |")
    lines += [
        "",
        "## Hitler SC01, full lists (both measured)",
        "",
        f"OLD (recorded): `{', '.join(recorded_old)}`",
        "",
        f"NEW (live): `{', '.join(hitler['new_cues'])}`",
        "",
        "The old list invents `bend_pick` and loses the pocket source",
        "(`take` instead of `take_out`); the new list has `head_tilt`",
        "for the bow and `take_out` for the pocket take, and no",
        "`bend_pick`. The genuine ground pickup (Minh/Lan row) keeps",
        "`bend_pick` under both extractors: the true case is preserved.",
        "",
        "## Decisive-cue detail",
        "",
        "| Text | OLD bend_pick / take / take_out / head_tilt | "
        "NEW bend_pick / take / take_out / head_tilt |",
        "|---|---|---|",
    ]
    for row in rows:
        old, new = row["old_decisive"], row["new_decisive"]
        fmt = lambda d: (f"{_yn(d['bend_pick'])} / {_yn(d['take'])} / "
                         f"{_yn(d['take_out'])} / {_yn(d['head_tilt'])}")
        lines.append(f"| {row['text_id']} | {fmt(old)} | {fmt(new)} |")
    lines += ["", f"Old evidence, Hitler row: {hitler['old_evidence']}",
              "", f"Old evidence, other rows: {minh['old_evidence']}", ""]

    with open(os.path.join(HERE, "cue_before_after.md"),
              "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    with open(os.path.join(HERE, "cue_before_after.json"),
              "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=2, ensure_ascii=False)
    print("cue table written")
    for row in rows:
        print(row["text_id"], "| old:", row["old_decisive"],
              "| new:", row["new_cues"])


if __name__ == "__main__":
    main()
