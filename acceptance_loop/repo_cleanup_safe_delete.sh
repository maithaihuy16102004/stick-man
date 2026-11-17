#!/bin/bash
# Repo cleanup — SAFE-TO-DELETE set only (revised 2026-11-16).
# Generated from the remote tree dump acceptance_loop/repo_tree.json
# (2491 files, captured 2026-11-16 03:39 UTC). 257 files, ~6.8 MB.
#
# HELD BACK for Mai to decide (NOT deleted by this script):
#   remotion-engine/ (60 files, ~15.2 MB) — pipeline/video_quality_gate.py
#     reads remotion-engine/src/RicksStyleDraft.tsx at runtime, and
#     pipeline/studio_api.py (old :8787 backend) writes voice.wav + cache
#     into remotion-engine/public/ricks-draft/. Safe only if studio_api.py
#     is retired on her Windows machine (live flow uses server.py :8788).
#   references/ (7 PNGs, ~0.3 MB) — pipeline/universal/research/provenance.py
#     references all 7 by path (references/maps/..., locations/..., etc.).
#   scripts/production_render_service.mjs — ai_clip_studio/upstream.py
#     check_render_available() reports Motion Canvas missing without it.
#   .agent/skills/ (1091 files), motioncanvas/ (26), 6 docs/ files, 12 root
#     files — undecided group from the 10:42 inventory message.
#
# HOW TO RUN (on Mai's Windows machine, in the video repo clone):
#   1. git pull            (make sure the clone is up to date first)
#   2. bash repo_cleanup_safe_delete.sh
#   3. git status          (review the staged deletions)
#   4. git commit -m "chore: remove unused folders and test files"
#   5. git push            (ONLY when Mai says to push)
# Recovery: everything stays in git history — git log --diff-filter=D,
# and any single file comes back with: git checkout HEAD -- <path>
set -euo pipefail

TOP="$(git rev-parse --show-toplevel)" || { echo "Not inside a git repo."; exit 1; }
cd "$TOP"
BRANCH="$(git branch --show-current)"
[ "$BRANCH" = "main" ] || { echo "Expected branch main, found: $BRANCH"; exit 1; }
if [ -n "$(git status --porcelain)" ]; then
  echo "Working tree is not clean. Commit or stash first, then re-run."
  git status --short | head -20
  exit 1
fi
if [ "${1:-}" = "--dry-run" ]; then DRY="--dry-run"; else DRY=""; fi

git rm -r $DRY -- ai-engine
git rm -r $DRY -- projects
git rm -r $DRY -- charmotion
git rm -r $DRY -- ai-video-editor
git rm -r $DRY -- context-optimizer
git rm -r $DRY -- tts

# Individual files (scripts/ minus production_render_service.mjs, stray files, test mp3s, root files)
git rm $DRY -- OpenMontage
git rm $DRY -- V5_ANIMATION_CAPABILITY_MATRIX.md
git rm $DRY -- V5_CHARACTER_ASSET_LIBRARY.md
git rm $DRY -- V5_ENGINE_ARCHITECTURE.md
git rm $DRY -- V5_ENVIRONMENT_ASSET_LIBRARY.md
git rm $DRY -- V5_FRONTEND_E2E_TEST_REPORT.md
git rm $DRY -- V5_GENERALIZATION_TEST_REPORT.md
git rm $DRY -- V5_KNOWN_LIMITATIONS.md
git rm $DRY -- V5_PRODUCTION_SCENE_SCHEMA.json
git rm $DRY -- V5_RENDERER_PROVENANCE.json
git rm $DRY -- V5_SOURCE_FREEZE_VALIDATION.json
git rm $DRY -- V5_VISUAL_STYLE_BIBLE.md
git rm $DRY -- ai_clip_studio/animation/environment_art.py
git rm $DRY -- ai_clip_studio/overnight_delivery.py
git rm $DRY -- assets/t1.mp3
git rm $DRY -- assets/t2.mp3
git rm $DRY -- assets/t3.mp3
git rm $DRY -- assets/test_ducked.mp3
git rm $DRY -- assets/test_fail.mp3
git rm $DRY -- assets/test_haru_voice.mp3
git rm $DRY -- assets/test_nm.mp3
git rm $DRY -- assets/test_norate.mp3
git rm $DRY -- assets/test_rate.mp3
git rm $DRY -- assets/test_tts.mp3
git rm $DRY -- assets/test_voice.mp3
git rm $DRY -- assets/test_voice_auto.mp3
git rm $DRY -- assets/test_voice_clean.mp3
git rm $DRY -- assets/test_voice_hm.mp3
git rm $DRY -- assets/test_voice_nm.mp3
git rm $DRY -- edo_script_raw.txt
git rm $DRY -- extract_v3.py
git rm $DRY -- frontend_preflight_panel_proof.png
git rm $DRY -- frontend_preflight_passed_proof.png
git rm $DRY -- motioncanvas_upstream_integration_audit.json
git rm $DRY -- myinstants_sample.html
git rm $DRY -- negative_render_test_report.md
git rm $DRY -- project_drive_manifest.json
git rm $DRY -- scripts/add_edo_package_to_engine.py
git rm $DRY -- scripts/build_and_render_drafts.py
git rm $DRY -- scripts/build_blob_head_16x9_draft.py
git rm $DRY -- scripts/build_blob_head_documentary_draft.py
git rm $DRY -- scripts/build_episode01_munich_draft.py
git rm $DRY -- scripts/build_v421_provenance_and_qa_reports.py
git rm $DRY -- scripts/build_v421_visual_sheets.py
git rm $DRY -- scripts/build_v422_capability_sheets.py
git rm $DRY -- scripts/build_v423_capability_sheets.py
git rm $DRY -- scripts/build_v42_audio_and_reports.py
git rm $DRY -- scripts/build_v42_production_reports.py
git rm $DRY -- scripts/build_v42_visual_and_production_deliverables.py
git rm $DRY -- scripts/capture_frontend_proof.mjs
git rm $DRY -- scripts/check_max_pages.py
git rm $DRY -- scripts/cleanup-rebuildable-artifacts.ps1
git rm $DRY -- scripts/cleanup-test-media.ps1
git rm $DRY -- scripts/clone_myinstants_memes.py
git rm $DRY -- scripts/find_matches.py
git rm $DRY -- scripts/generate_edo_voice.py
git rm $DRY -- scripts/generate_sound_assets.py
git rm $DRY -- scripts/generate_v41_reports.py
git rm $DRY -- scripts/generate_v42_phase0_audit.py
git rm $DRY -- scripts/generate_v51_rig_verification_suite.mjs
git rm $DRY -- scripts/inspect_instant.py
git rm $DRY -- scripts/list_v5_drive.py
git rm $DRY -- scripts/parse_sample.py
git rm $DRY -- scripts/patch_universal_engine_edo.py
git rm $DRY -- scripts/peek.py
git rm $DRY -- scripts/prepare_unseen_scripts_audio.py
git rm $DRY -- scripts/prepare_v41_audio.py
git rm $DRY -- scripts/prepare_v421_proof_audio.py
git rm $DRY -- scripts/render_all_v423_proofs.mjs
git rm $DRY -- scripts/render_cinematic_sequence_v41.py
git rm $DRY -- scripts/render_edo_courier_master.py
git rm $DRY -- scripts/render_odeonsplatz_proof.py
git rm $DRY -- scripts/run_v41_quality_gates.py
git rm $DRY -- scripts/run_v423_quality_gates.py
git rm $DRY -- scripts/run_v51_stabilization_acceptance.py
git rm $DRY -- scripts/run_v5_generalization_test.py
git rm $DRY -- scripts/test_camera_composition_and_overhead.py
git rm $DRY -- scripts/test_canonical_rig.mjs
git rm $DRY -- scripts/test_depth_sort_and_occlusion.py
git rm $DRY -- scripts/test_dialogue_plan.js
git rm $DRY -- scripts/test_dialogue_plan.mjs
git rm $DRY -- scripts/test_draft_variant_divergence.py
git rm $DRY -- scripts/test_fetch_myinstants.py
git rm $DRY -- scripts/test_frontend_ui.mjs
git rm $DRY -- scripts/test_gemini.py
git rm $DRY -- scripts/test_gemini_edo.py
git rm $DRY -- scripts/test_headless_webgl.mjs
git rm $DRY -- scripts/test_pages.py
git rm $DRY -- scripts/test_pre_upload_quality_gate.py
git rm $DRY -- scripts/test_prop_hand_bone_attachment.py
git rm $DRY -- scripts/test_render_sample_frames.mjs
git rm $DRY -- scripts/test_story_world_api.py
git rm $DRY -- scripts/test_studio_api_v42.py
git rm $DRY -- scripts/test_subtitle_wrapping_and_scaling.py
git rm $DRY -- scripts/test_threejs_canvas_render.mjs
git rm $DRY -- scripts/test_transform_consistency.mjs
git rm $DRY -- scripts/test_v2_spec_compilation.py
git rm $DRY -- scripts/upload_edo_courier_to_drive.py
git rm $DRY -- scripts/upload_motioncanvas_proofs.py
git rm $DRY -- scripts/upload_v41_artifacts_to_drive.py
git rm $DRY -- scripts/upload_v421_to_drive.py
git rm $DRY -- scripts/upload_v422_to_drive.py
git rm $DRY -- scripts/upload_v423_to_drive.py
git rm $DRY -- scripts/upload_v42_artifacts_to_drive.py
git rm $DRY -- scripts/upload_v51_acceptance_to_drive.py
git rm $DRY -- scripts/upload_v51_final_stabilization_to_drive.py
git rm $DRY -- scripts/upload_v51_proofs_to_drive.py
git rm $DRY -- scripts/upload_v51_stabilized_winners.py
git rm $DRY -- scripts/upload_v5_to_drive.py
git rm $DRY -- scripts/verify_render_instrumentation.mjs
git rm $DRY -- scripts/verify_v2_art_direction_compliance.py
git rm $DRY -- scripts/verify_v51_drafts.py
git rm $DRY -- v3_prompt_extracted.txt
git rm $DRY -- v421_hardcoding_audit_report.md
git rm $DRY -- v421_render_forensic_report.md
git rm $DRY -- v422_art_and_integration_root_cause_report.md
git rm $DRY -- v422_visual_style_bible.md
git rm $DRY -- v5_master_prompt.txt

echo ""
echo "Staged deletions: $(git status --porcelain | wc -l) paths."
echo "Review with: git status"
echo "Then commit when ready; push only when Mai says so."
