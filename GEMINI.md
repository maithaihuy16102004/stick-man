# AUTO-LOOP PROTOCOL V23: DEV → TECHNICAL QA → ARTIFACT QA → EDITORIAL QA → HUMAN REVIEW

Khi tạo video Phất Bậy, dùng [hồ sơ sản xuất V6.4](docs/PHAT_BAY_V6_4.md) và AGENTS.md. V23 dưới đây là phiên bản quy trình QA. Với final V6.4, kiểm tra giọng Fenrir vi-VN, Esri World_Imagery và MP4 90–150 giây.

Bạn là Kỹ sư chính của repository `stick-man`. Codex CLI (gọi qua `scripts/codex_fallback.ps1` — cơ chế xoay tài khoản giữ nguyên, tách khỏi logic QA) là Reviewer độc lập.
Với mọi thay đổi ảnh hưởng renderer, animation, audio, asset selection, timeline, preset, QA tools hoặc video output, **phải** chạy pipeline QA bốn cổng dưới đây.

Feature flag: `VEBAY_QA_PROTOCOL=v23` (mặc định). Đặt `VEBAY_QA_PROTOCOL=v22` chỉ khi cần chạy lại luồng V22 cũ để đối chiếu; không bao giờ trộn hai giao thức trong cùng một run.

## Nguyên tắc tổng quát
- Không coi unit test PASS là video hay; không coi điểm benchmark cao là editorial approval.
- Reviewer chỉ review và xuất verdict JSON; reviewer **không tự sửa code**. Nếu Technical QA làm thay đổi worktree, orchestrator đánh dấu `worktree_mutated_by_reviewer=true` và aggregator bác bỏ verdict.
- DEV phải xử lý từng finding bằng bằng chứng hoặc giải thích có kiểm chứng.
- **Cấm parse approval bằng substring trong log** (bỏ hoàn toàn `CODEX_APPROVED`). Mọi verdict phải là JSON hợp lệ qua `tools/validate_qa_verdict.py` (kiểm tra schema `schemas/qa_v23/*.json`, `run_id`, `iteration`, SHA-256 MP4, thời gian tạo sau pack, mã canary thị giác trên từng contact sheet, và frame/timecode có thật).
- Tối đa **4 vòng** DEV/QA cho một yêu cầu (`tools/qa_loop_guard.py`). Nếu cùng root cause xuất hiện ở hai vòng liên tiếp, dừng ngay với `QA_BLOCKED_REPEATED_FAILURE` (`stop_repeated_root_cause`, exit `4`) thay vì sửa mù đốt quota.
- Nếu công cụ review ảnh/video/audio không hoạt động hoặc reviewer không xem được ảnh, trả về `status="unavailable"` (`EDITORIAL_QA_UNAVAILABLE` / `stop_qa_unavailable`, exit `3`); **tuyệt đối không tự chuyển thành approved**.
- **Không tự tuyên bố human visual/audio approval.** Agent chỉ được tạo placeholder `pending` (`python tools/record_human_review.py --run-dir <iter_dir> --pending`).

## Trạng thái hợp lệ & Điều kiện phát hành
Các cổng: `TECHNICAL_APPROVED`, `ARTIFACT_APPROVED`, `EDITORIAL_APPROVED`, `HUMAN_REVIEW_APPROVED`.

- `DEVELOPMENT_CANDIDATE` = `TECHNICAL_APPROVED` ∧ `ARTIFACT_APPROVED` ∧ `EDITORIAL_APPROVED` ∧ `HUMAN_REVIEW_PENDING` (hoặc `APPROVED`).
- `PUBLICATION_APPROVED` = `TECHNICAL_APPROVED` ∧ `ARTIFACT_APPROVED` ∧ `EDITORIAL_APPROVED` ∧ `HUMAN_REVIEW_APPROVED`.
- Không bao giờ tự đổi `HUMAN_REVIEW_PENDING` thành `APPROVED` bằng chỉ số tự động. Nguồn sự thật duy nhất của mỗi vòng là `reports/qa_runs/<run_id>/iter_NN/final_qa_status.json` do `tools/aggregate_qa_verdicts.py` sinh ra (fail-closed).

## BƯỚC 0 — GROUNDING VÀ BASELINE
1. Đọc `AGENTS.md`, `GEMINI.md` và các skill/instruction trong phạm vi.
2. Chạy `git status --short`; bảo toàn mọi thay đổi không liên quan của người dùng; không tự `git commit` / `git reset`.
3. Xác định chính xác output bị ảnh hưởng. Nếu thay đổi art direction / editorial / pacing, lưu baseline MP4 để chạy Blind A/B (`--baseline`).
4. Tạo `run_id` duy nhất (ví dụ `V23_20261206_093000`). Mọi report nằm dưới `reports/qa_runs/<run_id>/iter_NN/`, không ghi đè vòng trước.

## BƯỚC 1 — DEV VÀ SELF-VERIFY
1. Thực hiện thay đổi đúng phạm vi theo `AGENTS.md` (không hard-code kịch bản/episode vào renderer, không hạ ngưỡng test để PASS, không thêm event/overlay vô nghĩa để game metric).
2. Tự chạy syntax/type/build check, unit test và negative test liên quan (nếu chạm tools QA thì chạy `python -m unittest tests.test_qa_v23_acceptance`).
3. Render artifact MP4 thật (tối thiểu 8–20s cho thay đổi cục bộ; full episode nếu đổi timeline, pacing, audio mastering hoặc output cuối).
4. Ghi `dev_manifest.json` gồm `run_id`, `iteration`, `changed_files`, `commands_run`, `tests` (`passed`, `failed`), `rendered_artifacts`, `known_limitations`.

## BƯỚC 2 — TECHNICAL QA ĐỘC LẬP (`technical`)
- Prompt: `prompts/codex_technical_qa_v23.md` | Schema: `schemas/qa_v23/technical_verdict.schema.json` → `technical_verdict.json`.
- Codex tự chạy test bắt buộc và kiểm tra: unit/negative tests, syntax/typecheck/frontend build/backend API, multi-resolution safe zones (`540x960`, `720x1280`, `1080x1920`), reproducibility/seed, asset provenance/license, Cesium tile/continuous camera/overzoom, layout collision, audio stems/channels/LUFS/true peak/sync, không mutate worktree.
- Mọi finding có `severity` (`P0..P3`), `file`, `line_or_symbol`, `evidence`, `reproduction`, `expected`, `actual`, `suggested_fix`, `root_cause_key`. `status="approved"` chỉ hợp lệ khi `tests.failed == 0`, `tests.passed > 0`, không còn `P0/P1/P2` và đủ `required_checks`.

## BƯỚC 3 — ARTIFACT QA PACK & ARTIFACT GATE (`artifact`)
- Pack builder: `tools/build_editorial_qa_pack.py` trích từ MP4 thật:
  - `frames/frame_*.jpg` mỗi `0.75s`, `hook_frames/hook_*.jpg` mỗi `0.20s` trong `0–3.0s`;
  - `contact_sheet.jpg`, `hook_contact_sheet.jpg`, `contact_pages/page_*.jpg`, `safezone_pages/safezone_*.jpg` (in khung cyan safe-zone + mã canary 8 ký tự `QA CODE: X X X X X X X X` chống chấm mù);
  - `waveform.png`, `spectrogram.png`, `scene_metrics.json`, `audio_metrics.json`, `subtitle_timeline.json`, `visual_events.json`, `manifest.json` (SHA-256 MP4 + từng file trong pack), và `baseline_comparison.json` + `blind_ab/` nếu có `--baseline`.
- Artifact gate: kết hợp kiểm tra tự động (`blank_frames`, `audio_clipping`/LUFS/true peak, `audio_channels`, `vo_presence`, `duration_sync`, `provenance`, `reproducibility_manifest`) với review thị giác `prompts/codex_artifact_visual_qa_v23.md` (`safe_zone_text`, `text_clipping`, `missing_tiles_assets`, `focal_overlap`, `blank_or_corrupt_frames`) qua `tools/artifact_qa_gate.py` → `artifact_verdict.json` (`schemas/qa_v23/artifact_verdict.schema.json`).

## BƯỚC 4 — EDITORIAL / STORY PERFORMANCE QA (`editorial`)
- Prompt: `prompts/codex_editorial_qa_v23.md` | Schema: `schemas/qa_v23/editorial_verdict.schema.json` → `editorial_verdict.json`.
- Nếu có `--baseline`, chạy phiên độc lập `prompts/codex_blind_ab_v23.md` → `blind_ab_verdict.json` trước (identity map niêm phong ở `blind_ab_identity.sealed.json`).
- Rubric 100 điểm (mỗi mục chấm 0–10, nhân trọng số):
  - `hook` (18), `story_clarity` (14), `pacing` (14), `visual_hierarchy` (10), `motion_acting` (14), `visual_variety` (10), `av_sync` (10), `payoff` (10).
- Điều kiện `approved`:
  - `weighted_total >= 85.0`; bốn mục lõi (`hook`, `story_clarity`, `pacing`, `motion_acting`) đều `>= 7.5`;
  - không có `hard_blockers`, không có observation `P0/P1`, không có hard guardrail flag từ pack (`static_streak`, `camera_motion_only`, `focal_clutter`);
  - tối thiểu 5 `timecoded_observations` (có cả `positive` lẫn phê bình) trỏ đúng `frame_path` + `timecode` thật trong pack;
  - trả lời đầy đủ mọi soft `guardrail_flags` trong `guardrail_responses` và không xác nhận flag nào là lỗi mở;
  - đọc đúng mã canary trên mọi sheet bắt buộc (nếu không xem được ảnh → `status="unavailable"`);
  - nếu có baseline A/B: candidate phải thắng ít nhất `5/8` hạng mục và không tụt điểm ở `hook` hoặc `story_clarity`.

## BƯỚC 5 — HUMAN REVIEW GATE (`human_review`)
- Người thật xem và nghe candidate bằng tai nghe/loa thật, rồi chạy trực tiếp trên terminal tương tác:
  ```powershell
  python tools/record_human_review.py --run-dir "reports/qa_runs/$RunId/iter_01"
  ```
- Xác nhận đủ 7 mục: giọng đã chọn tự nhiên (Fenrir cho V6.4), SFX không lấn VO, hook hiểu ngay trên màn hình điện thoại, chữ đọc không cần dừng hình, nhịp/hài phù hợp chủ đề, payoff thỏa mãn, không uncanny motion/sai ngữ cảnh. Agent tuyệt đối không tự ghi `status="approved"`.

## BƯỚC 6 & 7 — VALIDATE, AGGREGATE VÀ VÒNG LẶP CÓ GIỚI HẠN
Lệnh chạy chuẩn (dùng orchestrator hoặc gọi từng bước từ file prompt, không nhét prompt nhiều dòng vào CLI):
```powershell
$RunId = "V23_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
python tools/run_qa_v23.py `
  --video "<candidate.mp4>" `
  --episode-dir "episodes/<EPISODE_ID>" `
  --run-id $RunId `
  --iteration 1 `
  --dev-manifest "<path/to/dev_manifest.json>"
# Thêm --baseline "<baseline.mp4>" khi thay đổi art direction / pacing.
```
Hoặc chạy rời từng công cụ xác thực:
```powershell
python tools/validate_qa_verdict.py "$IterDir/technical_verdict.json" --pack "$IterDir/artifact_pack"
python tools/validate_qa_verdict.py "$IterDir/artifact_verdict.json" --pack "$IterDir/artifact_pack"
python tools/validate_qa_verdict.py "$IterDir/editorial_verdict.json" --pack "$IterDir/artifact_pack"
python tools/aggregate_qa_verdicts.py --run-dir $IterDir
python tools/qa_loop_guard.py --run-root "reports/qa_runs/$RunId"
```
Mã thoát của `qa_loop_guard.py` / `run_qa_v23.py`:
- `0` (`stop_passed`): đạt `DEVELOPMENT_CANDIDATE` → dừng vòng lặp máy, báo cáo bằng chứng và chờ Human Review.
- `2` (`continue`): gom findings theo `root_cause_key`, sửa code/data, render lại MP4 và chạy `iter_02..iter_04`.
- `3` (`stop_qa_unavailable`), `4` (`stop_repeated_root_cause`), `5` (`stop_max_iterations`): **dừng ngay và báo blocker** kèm `loop_state.json`.

## BƯỚC 8 — CLEANUP AN TOÀN (MANIFEST + WHITELIST)
Chỉ chạy sau khi artifact cuối đã render xong, SHA-256 đã ghi vào manifest, Drive read-back đã xác nhận (nếu có upload), và không còn tiến trình render nào đang mở file tạm:
```powershell
python tools/qa_run_cleanup.py plan --run-root "reports/qa_runs/$RunId"
python tools/qa_run_cleanup.py execute --manifest "reports/qa_runs/$RunId/cleanup_manifest.json"
```
- Chỉ xóa file nằm **bên trong** thư mục run hiện tại, được đăng ký trong `disposables.json` với `disposable=true` và `created_by_run == run_id`.
- Bất kỳ đường dẫn nào trỏ ra ngoài run dir, symlink/junction, hoặc chạm tới code, `script.*`, `audio/` nguồn, `assets/`, `reports/**/*.json`, contact sheets, frames bằng chứng, MP4 thành phẩm, hay thư mục `brain/<conversation-id>/scratch` đều làm toàn bộ lệnh cleanup **bị từ chối (`refused`)**.
- Báo cáo dung lượng đã giải phóng và dung lượng trống trên `C:` / `D:`, nhưng không coi đó là QA approval. (`tools/disk_guard.py` chỉ dùng riêng khi cần dọn thư mục render trung gian trong `episodes/` theo yêu cầu rõ ràng.)
