#!/usr/bin/env python3
"""Build WUKONG_EP001 V3 (Gen Z edition) from the V2 source script.

Rule (Mai's 2026-11-16 23:52 order): replace ONLY the TEXT for each
LINE_ID; keep CHARACTER, LOCATION, PROP, CAMERA, ACTION, SFX, VFX,
CRAWL and QA. The 5 dialogue lines (resolved against the 76-shot
version's dialogue blocks) change kind NARRATION -> DIALOGUE with
their speakers. QA count lines for narration/dialogue are updated
to match the new body (49/5); EXPECTED_EXPLICIT_SFX stays 31 --
V2 really has 31 non-NONE SFX fields, and the 24 in Mai's
VALIDATION block is flagged to her in the build report instead of
silently dropping 7 SFX fields.

Verbatim source: WUKONG_EP001_V3_update.md (TEXTS BY LINE_ID),
verified word-for-word against Mai's message at build time.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
V2 = HERE / "WUKONG_EP001_source_script.studio.md"
UPDATE = HERE / "WUKONG_EP001_V3_update.md"
OUT = HERE / "WUKONG_EP001_V3.studio.md"

TEXT_RE = re.compile(
    r'^L(\d{3}):\s*"(.*)"(?:\s*\[DIALOGUE\s+(CHAR_\d+)\])?\s*$')


def load_texts():
    in_section = False
    texts = {}
    dialogue = {}
    for line in UPDATE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## TEXTS BY LINE_ID"):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if not in_section:
            continue
        m = TEXT_RE.match(line)
        if m:
            lid = f"L{m.group(1)}"
            assert lid not in texts, f"duplicate {lid} in update doc"
            assert '"' not in m.group(2), f"inner quote in {lid}"
            texts[lid] = m.group(2)
            if m.group(3):
                dialogue[lid] = m.group(3)
    assert len(texts) == 54, f"expected 54 texts, got {len(texts)}"
    assert sorted(texts) == [f"L{i:03d}" for i in range(1, 55)], \
        "LINE_ID set is not L001..L054"
    assert dialogue == {
        "L026": "CHAR_007", "L031": "CHAR_008", "L042": "CHAR_011",
        "L046": "CHAR_011", "L053": "CHAR_001",
    }, f"dialogue resolution drifted: {dialogue}"
    return texts, dialogue


def main():
    texts, dialogue = load_texts()
    lines = V2.read_text(encoding="utf-8").splitlines(keepends=True)

    # Pass 1: locate every spoken-line block.
    blocks = {}  # lid -> {header_idx, speaker_idx, text_idx}
    header_idx = speaker_idx = None
    current_lid = None
    for i, line in enumerate(lines):
        stripped = line.rstrip("\n")
        if stripped in ("NARRATION:", "DIALOGUE:"):
            header_idx = i
            speaker_idx = None
            current_lid = None
        elif stripped.startswith("SPEAKER:"):
            # SPEAKER follows LINE_ID inside the block.
            speaker_idx = i
            if current_lid is not None:
                blocks[current_lid]["speaker_idx"] = i
        elif stripped.startswith("LINE_ID:"):
            current_lid = stripped.split(":", 1)[1].strip()
            assert current_lid not in blocks, \
                f"duplicate LINE_ID {current_lid}"
            blocks[current_lid] = {"header_idx": header_idx,
                                   "speaker_idx": None,
                                   "id_idx": i}
        elif stripped.startswith("TEXT:") and current_lid:
            assert "text_idx" not in blocks[current_lid], \
                f"second TEXT in {current_lid}"
            blocks[current_lid]["text_idx"] = i
    assert len(blocks) == 54, f"expected 54 blocks, got {len(blocks)}"
    assert sorted(blocks) == [f"L{i:03d}" for i in range(1, 55)], \
        "V2 LINE_ID set is not L001..L054"
    for lid, b in blocks.items():
        assert lines[b["header_idx"]].rstrip("\n") == "NARRATION:", \
            f"{lid}: V2 is not all-narration"
        assert b.get("text_idx") is not None, f"{lid}: no TEXT line"
        assert b.get("speaker_idx") is not None, f"{lid}: no SPEAKER"

    # Pass 2: apply edits.
    changed = []
    for lid, b in blocks.items():
        ti = b["text_idx"]
        old = lines[ti].rstrip("\n")
        assert old.startswith('TEXT: "') and old.endswith('"'), old
        lines[ti] = f'TEXT: "{texts[lid]}"\n'
        changed.append((ti + 1, "TEXT"))
        if lid in dialogue:
            hi = b["header_idx"]
            lines[hi] = "DIALOGUE:\n"
            changed.append((hi + 1, "DIALOGUE"))
            si = b["speaker_idx"]
            lines[si] = f"SPEAKER: {dialogue[lid]}\n"
            changed.append((si + 1, "SPEAKER"))
    # QA counts: narration/dialogue only; SFX stays 31 (flagged).
    qa_edits = {"EXPECTED_NARRATION_LINES: 54":
                "EXPECTED_NARRATION_LINES: 49",
                "EXPECTED_DIALOGUE_LINES: 0":
                "EXPECTED_DIALOGUE_LINES: 5"}
    for i, line in enumerate(lines):
        key = line.rstrip("\n")
        if key in qa_edits:
            lines[i] = qa_edits[key] + "\n"
            changed.append((i + 1, "QA"))
    assert sum(1 for _, k in changed if k == "QA") == 2, changed

    OUT.write_text("".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({len(lines)} lines, "
          f"{len(changed)} changed lines: "
          f"{sum(1 for _, k in changed if k == 'TEXT')} TEXT, "
          f"{sum(1 for _, k in changed if k == 'DIALOGUE')} kind, "
          f"{sum(1 for _, k in changed if k == 'SPEAKER')} speaker, "
          f"2 QA)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
