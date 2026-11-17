"""Consolidation deletes (2026-11-12): move dead code + regenerable outputs
into a staging dir (later trash.put as ONE entry), with a manifest.

Usage: python3 consolidate_delete.py --dry-run   (report only)
       python3 consolidate_delete.py              (move for real)

Guards: refuses the two DELETE-CONFIRM dirs, zeus_ep01, affiliate dirs,
external/, video-upstream/, drive_review/, language_work/, out/ dirs,
proof_frames/, headscan_stills/, and any .mp4/.json/.md/.srt file.
"""
import json
import shutil
import sys
from pathlib import Path

WS = Path.home() / "workspace"
STAGING = WS / ".consolidation-trash-2026-11-12"
DRY = "--dry-run" in sys.argv

# (relative path, reason) — whole files/dirs moved as-is.
MOVES = [
    # R1 code deletes D1/D2/D3/D4/D5
    ("agent/ai_clip_studio/animation/environment_art.py", "R1-D1 dead module"),
    ("agent/ai_clip_studio/overnight_delivery.py", "R1-D2 one-off script"),
    ("acceptance_loop/build_comparison.py", "R1-D3 one-off QA script"),
    ("acceptance_loop/evaluate_qa2.py", "R1-D4 one-off QA script"),
    ("acceptance_loop/test_chiec_vi_trong_mua/render_cv.py", "R1-D5 dead CV renderer"),
    ("acceptance_loop/test_chiec_vi_trong_mua/audio_cv.py", "R1-D5 dead CV renderer"),
    ("acceptance_loop/test_chiec_vi_trong_mua/backgrounds_cv.py", "R1-D5 dead CV renderer"),
    ("acceptance_loop/test_chiec_vi_trong_mua/encode_cv.py", "R1-D5 dead CV renderer"),
    ("acceptance_loop/test_chiec_vi_trong_mua/evaluate_cv.py", "R1-D5 dead CV renderer"),
    ("acceptance_loop/test_chiec_vi_trong_mua/run_e2e.py", "R1-D5 dead loop runner"),
    ("acceptance_loop/test_chiec_vi_trong_mua/run_round4.py", "R1-D5 dead loop runner"),
    # R4 jobs/ whole-dir deletes (verified: 0 mp4, 0 manifest)
    ("agent/jobs/req_bceec192ddc7", "R4 aborted render, no MP4"),
    ("agent/jobs/req_050a73f4a9fb", "R4 failed job, no render outputs"),
    ("agent/jobs/req_99d4f31ea4d9", "R4 early-stage-only job"),
    ("agent/jobs/affiliate", "R4 empty dir"),
    ("acceptance_loop/product_proof/jobs/req_00bf8c5042c4", "R4 failed, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_85484d6b5c1a", "R4 failed, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_04d81cae8e4c", "R4 abandoned, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_1857d9cae577", "R4 abandoned, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_b6f131c341f2", "R4 abandoned, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_df70e45947ba", "R4 abandoned, no MP4"),
    ("acceptance_loop/product_proof/jobs/req_f43e860c6b2d", "R4 abandoned, no MP4"),
    # R4 frame dirs
    ("acceptance_loop/test_chiec_vi_trong_mua/frames", "R4 frame PNGs"),
    ("acceptance_loop/test_chiec_vi_trong_mua/round4/frames", "R4 frame PNGs"),
    ("acceptance_loop/v1/keyframes", "R4 keyframe images"),
    ("acceptance_loop/v2/keyframes", "R4 keyframe images"),
    ("acceptance_loop/v3/narration", "R4 narration wavs"),
    ("acceptance_loop/v4/frames", "R4 frame PNGs"),
    ("acceptance_loop/v4/audio_tmp", "R4 temp audio"),
    ("acceptance_loop/v4/v5/frames", "R4 frame PNGs"),
    ("acceptance_loop/camera_audit/sequences", "R4 re-renderable audit frames"),
    ("acceptance_loop/camera_audit/headscan_tmp", "R4 discarded-method tmp"),
    ("acceptance_loop/visual_recovery/proof_clips/frames", "R4 proof frames (MP4s on Drive)"),
    ("acceptance_loop/visual_recovery/proof_clips/frames_zeus", "R4 proof frames (MP4s on Drive)"),
]
# motion/camera/scene frames/ dirs
for d in ["motion_test", "motion_test_v4", "motion_test_v5", "motion_test_v6",
          "motion_test_v7", "motion_test_v8", "motion_test_v9",
          "camera_test_v9", "scene_test_v9"]:
    MOVES.append((f"acceptance_loop/{d}/frames", "R4 frame PNGs (MP4+reports kept)"))
# analysis-* dirs in both jobs trees
for base in ["agent/jobs", "acceptance_loop/product_proof/jobs"]:
    for p in sorted((WS / base).glob("analysis-*")):
        MOVES.append((f"{base}/{p.name}", "R4 analyze-only, regenerable"))
# Trim subdirs of delivered/Drive-backed jobs (keep MP4 + JSONs + reports)
TRIM_SUBDIRS = ["frames", "flat_frames", "audio", "voices", "storyboard", "qa_frames"]
for base, req in [
    ("agent/jobs", "req_c4f037b79499"), ("agent/jobs", "req_8faa5a8dd9e2"),
    ("agent/jobs", "req_01375ee123e9"), ("agent/jobs", "req_9019feeee23b"),
    ("agent/jobs", "req_4ef86d16c0d4"),
    ("acceptance_loop/product_proof/jobs", "req_814b755d8820"),
    ("acceptance_loop/product_proof/jobs", "req_a9f1917a642f"),
    ("acceptance_loop/product_proof/jobs", "req_cedc064d2e8b"),
    ("acceptance_loop/product_proof/jobs", "req_f4cfa36ada2d"),
]:
    for sub in TRIM_SUBDIRS:
        MOVES.append((f"{base}/{req}/{sub}", "R4 trim: regenerable frames/stems"))

REFUSE_SUBSTRINGS = [
    "req_2e1ce3f767ba", "req_b41aeb9f0315", "zeus_ep01",
    "affiliate_integration", "affiliate_fixtures", "external/",
    "video-upstream", "drive_review", "language_work", "/out/",
    "proof_frames", "headscan_stills",
]
REFUSE_SUFFIXES = (".mp4", ".json", ".md", ".srt")


def _size(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def _guard(rel: str, p: Path):
    for bad in REFUSE_SUBSTRINGS:
        assert bad not in rel, f"REFUSED (guard): {rel}"
    if p.is_file():
        assert not rel.endswith(REFUSE_SUFFIXES), f"REFUSED (file type): {rel}"


def main():
    manifest = []
    total = 0
    # Whole moves.
    for rel, reason in MOVES:
        p = WS / rel
        _guard(rel, p)
        if not p.exists():
            print(f"SKIP (missing): {rel}")
            continue
        size = _size(p)
        total += size
        manifest.append({"original": rel, "bytes": size, "reason": reason})
        if not DRY:
            dest = STAGING / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest))
    # File-pattern moves: *.png/*.wav under tcvtm jobs/ + round1-4 (not out/),
    # except sheet/contact evidence images.
    tcvtm = WS / "acceptance_loop" / "test_chiec_vi_trong_mua"
    kept = []
    for sub in ["jobs", "round1", "round2", "round3", "round4"]:
        base = tcvtm / sub
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in (".png", ".wav"):
                continue
            rel = str(f.relative_to(WS))
            _guard(rel, f)
            low = f.name.lower()
            if "sheet" in low or "contact" in low:
                kept.append(rel)
                continue
            size = f.stat().st_size
            total += size
            manifest.append({"original": rel, "bytes": size,
                             "reason": "R4 tcvtm frame PNG / intermediate wav"})
            if not DRY:
                dest = STAGING / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
    print(f"kept-by-name (sheet/contact): {len(kept)}")
    for k in kept:
        print(f"  KEEP {k}")
    print(f"items: {len(manifest)}, total bytes: {total} "
          f"({total / 1e9:.2f} GB), dry_run={DRY}")
    if not DRY:
        (STAGING / "MANIFEST.json").write_text(
            json.dumps(manifest, indent=1, ensure_ascii=False),
            encoding="utf-8")
        copy = WS / "acceptance_loop" / "consolidation" / "DELETE_MANIFEST.json"
        copy.write_text(json.dumps(manifest, indent=1, ensure_ascii=False),
                        encoding="utf-8")
        print(f"manifest written: {len(manifest)} entries")


if __name__ == "__main__":
    main()
