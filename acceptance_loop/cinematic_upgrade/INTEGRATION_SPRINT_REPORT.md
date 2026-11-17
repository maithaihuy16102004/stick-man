# BÁO CÁO INTEGRATION SPRINT — AI CLIP STUDIO

Ngày: 2026-11-13. Phạm vi: chỉ thị Integration Sprint §§1–22 của Mai (00:34).
Nguyên tắc: hoàn thiện những gì đã xây, không mở rộng kiến trúc mới, không Master, không push GitHub.

## 1. Kết quả tổng quan

| Hạng mục | Trạng thái |
|---|---|
| §3 Đóng băng contract chung | Giữ nguyên; mọi thay đổi có migration test + lý do ghi lại |
| §4 Truy vết source-to-render | XONG (action_trace.py, stage 13c) |
| §5 Phân giải vai trò ngữ nghĩa | XONG — lỗi giver/receiver đã sửa, 37 tests |
| §6 Lan truyền lỗi | XONG — fail-fast + lỗi có cấu trúc; 1 quyết định chờ Mai (§6 dưới đây) |
| §7 Scene graph chuẩn | Đã tích hợp từ trước sprint; wiring 2b/7a/preflight giữ nguyên |
| §8 Timeline checksum | XONG (SHA-256 + version, đóng dấu 15 artifact) |
| §9 Cô lập âm thanh theo cảnh | XONG (isolation_audit.py, stage 13d; 52/52 trên stem Zeus thật) |
| §10 Đo tiếp xúc tay–đạo cụ | XONG phần code (telemetry + contact_audit.py, stage 13e); ngưỡng hiệu chuẩn trên 2 bản render mới |
| §11 Gói bản đồ OHM 1914 | XONG — 8/8 artifact, đã lên Drive 03_HISTORICAL_MAP |
| §12 Hồi quy đầy đủ | XANH: 2281/2281 tests (2026-11-13, 493.7s, EXIT 0); chạy lại sau vòng sửa — xem mục 12 |
| §14 Proof A–E | Chờ 2 bản render chính |
| §15–16 Hai tập đầy đủ | Zeus req_ef48e0b385c0 đã render xong + pass mọi đo lường kỹ thuật (mục 12); đang re-render sau fix bus. Ep1 req_8fd22b663dd1 lỗi crash ví (mục 12) — đang re-render sau fix |
| §17 Kiểm chứng MP4 cuối | Verifier stage 12b: 2 lỗi đo lường đã tìm + sửa (mục 12); re-verify Zeus: PASSED, failures rỗng |
| §18 Creative review | CREATIVE_REVIEW_PENDING — Mai là người chấm cuối; audit mắt 6 contact sheet đã xong (mục 12) |
| §19 Motion Canvas | UNVERIFIED — không thay đổi |
| §20 Drive 11_FINAL_INTEGRATION | Cấu trúc 10 thư mục con đã tạo; gói bản đồ + dossier đã lên |
| §21 Frontend validation | Chuẩn bị xong (patch 01+04); chạy thật sau khi server ổn định |

## 2. §5 — Lỗi phân giải vai trò: đã tìm và sửa

**Lỗi (đo bằng compile probe, không phải suy đoán):** câu "Một Cyclops đưa tia sét thần thánh cho Zeus" biên dịch thành giver = ZEUS, không có recipient. Câu "Rhea đưa bọc khăn cho Cronus" bị đảo ngược (giver = Cronus). Câu "Đưa cốc cho Cronus" lấy recipient làm actor.

**Nguyên nhân:** `_resolve_actor_mention` chọn tên dài nhất trong toàn câu, không biết vị trí; "Cyclops" không khớp key nào trong char_map (tên khai báo là "Cyclopes").

**Sửa (quy tắc chung, không hardcode tên nào):** `resolve_sentence_roles` — actor là mention/generic-subject gần nhất TRƯỚC đầu động từ; mention trong bổ ngữ recipient ("cho/tặng/đến/tới") sau động từ không bao giờ là actor; đại từ ngôi thứ nhất sau động từ là object. Bản ghi handover Zeus nay đúng hoàn toàn: actor CHAR_CYCLOPS, recipient CHAR_ZEUS, prop_lightning, ownership CYCLOPS→ZEUS, tay phải. Test: 37 tests gồm tên nhân vật chưa từng thấy + guard "trao đổi / quà tặng / mang tên" không bị nhận nhầm là give/carry. Số lượng compile không đổi: Zeus 62/50, Ep1 52/41.

## 3. §6 — Lỗi biên dịch nay fail-fast, không render lén

Trước sprint: stage 2b nuốt exception và tiếp tục với events rỗng + fallback legacy; stage 7a ghi `_compile_error` rồi vẫn render. Nay: exception/rejection (UnauthorizedStoryChange, GraphValidationError, ForbiddenPropTransition, NO_ACTOR, prop bắt buộc không rõ kind, xung đột timeline) đều fail job với `production_error.json` đủ 10 trường (error_code, stage, source_scene_id, source_shot_id, source_directive_id, affected_entity, severity, recoverability, diagnostic_message, suggested_resolution). Preflight có check thứ 5: actor_resolution. Nhãn renderer đã sửa thật: luôn "code_renderer" (trước đây ghi sai "motion_canvas" khi có Chrome).

**Phân loại unsupported (đo trên script thật):** Zeus 94 = 58 VOCABULARY_GAP + 5 CONSTRAINT + 28 ROUTED + 3 EXPRESSION_STAGED; Ep1 19 = toàn ROUTED.

**QUYẾT ĐỊNH CHỜ MAI:** 58 câu hành động của Zeus chưa có động từ trong vốn từ 34 loại (tiếp cận, uống, nâng đinh ba, phóng tia sét, nhảy, leo, khuấy, nghiền, giải phóng xiềng xích…). Hiện tại chúng là warning có phân loại + liệt kê từng shot trong coverage report, production vẫn chạy. Đọc nghiêm bảng §6 ("mandatory action unsupported → STOP") thì cả hai tập đều dừng. ATLAS giữ cách warning vì dừng sẽ chặn cả hai tập và ép mở rộng vốn từ mà Mai đã hoãn — nhưng quyết định thuộc về Mai.

## 4. §4 — Truy vết: không hành động bắt buộc nào biến mất lặng lẽ

`action_trace.py` (stage 13c) truy vết mọi event qua 8 chặng: script → semantic parser → adapter → scene graph → compiler → planner → renderer → video, kèm frame range thật. Trên job Zeus cũ: 12 event "gap ở parser" là đúng thiết kế — họ event IDLE/biểu cảm/ghi chú dáng đi do compiler tự map, không qua semantic resolver; trace báo cáo trung thực, không bịa record ngữ nghĩa.

## 5. §8 — Timeline checksum

UnifiedTimeline có version + checksum SHA-256 (version không nằm trong hash). 15 artifact được đóng dấu timeline_ref (6 trước freeze, 4 sau render, 5 lúc ghi). Verifier §19 kiểm tra tính nhất quán; timeline cũ (trước §8) được bỏ qua, không bịa ref ngược.

## 6. §9 — Cô lập âm thanh: đo trên stem đã render, không chỉ unit test

Phát hiện đo lường: `_rms_db_windows` (ffmpeg aselect) rò ~0.1s qua mép cửa sổ — mọi cửa sổ đo lùi vào 0.25s; tranh chấp onset phải đọc sample-accurate (module wave). Ngưỡng hiệu chuẩn trên stem Zeus thật: span có tiếng −33..−39 dB, span im −120 dB; AUDIBLE −50 dB, SILENT −70 dB. Audit trên job req_1dd4aed1b2e1: 52 checks, 0 failures (bed trong đúng span cảnh, end card câm). Audit là non-gating cho đến khi ngưỡng được hiệu chuẩn trên thêm bản render.

## 7. §10 — Tiếp xúc tay–đạo cụ: đo cả chuỗi, không một frame

Bằng chứng cũ (gap 2.69 px) chỉ là một frame cuối event — không đủ. Renderer nay ghi telemetry mỗi frame (vị trí tay, draws đạo cụ, góc, grip_repaint). `contact_audit.py` đo: gap chuẩn hoá theo cỡ bàn tay, xuyên hình học so với spec đã vẽ, thời điểm chuyển ownership, độ ổn định góc, tỷ lệ grip-repaint, đạo cụ trùng lặp, độ mở ví. **Giới hạn trung thực:** không có articulation ngón tay riêng lẻ (tay là 3 nét vẽ); góc máy không được render trong path 2D nên metric góc chỉ là kiểm tra nhất quán nội bộ; pen-on-paper mới kiểm chứng ở mức "cầm bút", chưa có kiểm tra đầu bút chạm bàn.

## 8. §11 — Gói bản đồ: hoàn tất, kèm giới hạn topology

8/8 artifact trong `assets/maps/historical/europe_1914/` + đã lên Drive 03_HISTORICAL_MAP (12 file gồm LICENSES + văn bản giấy phép). Archive nguồn được xác minh byte-identical với hash đã ghim (c61c0cf1…). **Topology (đo bằng shapely trên geometry đã đơn giản hoá): 29/35 valid; 6 invalid** — 5 chỉ do lỗ trong (hole) suy biến sau Douglas-Peucker (vòng ngoài vẫn valid), 1 tự cắt thật: đảo Aegean của Ý (44 điểm). Không sửa lặng lẽ: sửa = geometry phái sinh mới = checksum mới = chạy lại toàn bộ 53 probe. Ghi nhận là limitation; cần Mai quyết định có sửa hay giữ.

Bản đồ preview đã xem trực tiếp: biên giới 1914 đúng, highlight + nhãn tiếng Việt, dòng attribution trên khung hình rõ ràng. Animation 6s/144 frame, hard cuts giữa các trạng thái highlight.

## 9. Tính tổng quát của engine (trả lời câu hỏi của Mai)

Code là engine TỔNG THỂ, không phải code cho một dự án: Ep1 + Zeus + fixture vườn chưa từng thấy + fixture role-resolution chưa từng thấy đều chạy cùng một pipeline, không sửa code. Giới hạn thật: script phải đúng format STUDIO SCRIPT V1; hành động ngoài vốn từ 34 loại được báo cáo trung thực là unsupported; chỉ rig hình người (rig động vật / nhân vật nhiều tay được báo cáo rõ, không thay bằng rig người generic). Thử thách quyết định: Mai dán một kịch bản mới bất kỳ đúng format — engine phải chạy được.

## 10. Các phần chờ bản render (cập nhật khi có kết quả)

- [x] §16: Zeus full draft req_ef48e0b385c0 — §19 verifier PASSED sau sửa lỗi đo (mục 12); checklist 10 điểm: 9/10, chỉ còn lỗi bus (đang re-render)
- [x] §16: Zeus re-render req_8cdd4014e941 — TECHNICAL_PASS 10/10, §19 PASSED, contact 4/4, bus GONE (13/13 shots); TEST C mechanics PASS, visual PARTIAL (insert legs-crop — mục 14)
- [x] §15: Ep1 re-render req_2d272798ce5e — TECHNICAL_PASS 10/10, §19 PASSED, map shot đã xem trực tiếp (mục 13); TEST D = §19 9/9 onset
- [x] Addendum sửa audit audio cảnh 1 (KEEP cũ bị thay thế — mục 13)
- [ ] §14: Proof A–E qua server.py → product_flow.py
- [ ] §18: Creative review — đo theo từng hạng mục so với RicksClips; không tự chấm 90%
- [ ] §21: Chạy thật flow frontend (validate → analyze → storyboard → preflight → draft → artifacts) + `git apply --check` patch 01+04

## 12. Vòng sửa sau render đầu (2026-11-13 ~02:45–03:35) — nói thẳng lỗi đo của mình

**QA_FAILED của Zeus là lỗi thước đo, không phải lỗi render.** Job req_ef48e0b385c0 (88 shots, 6843 frames, 285.125s, SHA-256 MP4 `091e020d…`) bị QA_FAILED trong khi TechnicalGate 10/10 và mọi onset ≤25 ms. Hai lỗi trong code đo: (1) tail-control của line 14 đặt 1s trước onset, rơi vào speech của line 13 (gap 0.308s, cùng giọng) → sửa bằng cách bước lùi 1–5s tìm cửa sổ sạch, không thì bỏ control; (2) check SFX_009 ghi đè measured_onset cho mọi segment của cue nhiều hit → sửa bằng cách ghép từng segment với record của nó theo planned_sec. Contact audit cũng có 2 lỗi (test đầu ngón tay thay vì đoạn nét vẽ; tính gap cả frame TRANSIT) — đã sửa, kết quả 4/4. **Re-verify trên đúng file MP4 cũ (hash không đổi): verifier PASSED, failures rỗng; isolation 52/52.** Không re-render — chỉ thước đo sai.

**Audit mắt (6 contact sheet, frame giữa của 88 shot):** nhân vật sạch, môi trường đền/biển/lò rèn đọc tốt, Cyclopes đã thấy, tia sét PHÁT SÁNG trong tay, end card + disclaimer đủ. Còn lỗi: **(1) xe buýt hiện đại trong cả 12 shot cảnh 10** — nguyên nhân đã chứng minh đầu-cuối: pattern cue `bước lên` (không cần xe) match "bước lên bậc thang Olympus" + scene-cue union + gate `_has_bus` — đã sửa 4 chỗ (pattern cần xe, gate theo shot-level `_shot_has_bus`, VERB_FOR_CUE) + 4 tests; **(2) tách từ ghép trong subtitle** (8 chỗ: "tiết / kiệm", "phương / pháp", "chị / em"…) — mọi trường hợp đều là 1 token lẻ ở dòng 2 của wrap → sửa bằng orphan prevention trong `_wrap_lines` + test 4 cụm thật; **(3) shot object_insert crop nhầm vào chân** — nguyên nhân: crop đóng băng neo theo vị trí đạo cụ ở frame 0 (vị trí nghỉ), đạo cụ di chuyển trong shot; probe giữa shot đã thử và PHẢI REVERT vì frame construction có state (give_to latch hand starts ở lần gọi đầu — probe đọc GRASPED tại (1640,622) trong khi loop đọc ATTACHED tại (948,540) cùng thời điểm) — giữ lại `others=[]` để safe_frame không kéo crop khỏi đạo cụ; fix thật (two-pass render hoặc standing-hand anchor) là việc của vòng RicksClips, đã ghi trong code; **(4)** close-up cắt đầu (#23, #52); **(5)** ENV-BLOB (ellipse tím/xanh); **(6)** trident/helmet/chain/boulder không vẽ (không có action event — coverage FAILED trung thực).

**Ep1 req_8fd22b663dd1 FAILED ở render:** `ValueError` trong `_draw_prop` nhánh ví mở — `rounded_rectangle` cần width ≥ 2·radius+2, flap_w khi open_u nhỏ chỉ 2–14px, PSM nội suy mượt nên crash xác định ở SH02. Đã sửa (clamp radius + guard flap_w ≥ 3) + test sweep open_u; **repro đầy đủ in-process: RENDER OK 1948 frames** (50 violation nhẹ: bàn chân chìm 3.7px). Server :8788 đã restart với toàn bộ fix (PID 14610); full suite chạy lại sau vòng sửa; 2 bản re-render qua /draft tiếp theo.

## 11. Quyết định đang chờ Mai (không hỏi lại riêng lẻ — gom ở đây)

1. §6 strict-stop cho vocabulary gap (mục 3).
2. Dossier RicksClips: lông mày (reference dùng lông mày làm biểu cảm chính; thiết kế đã duyệt không có)? ngón tay (reference không có; ta có 3 ngón)? subtitle karaoke từng từ vs cụm ngắn 64px? head-ratio biến thiên theo nhân vật?
3. §11 topology: giữ 6 feature invalid đã ghi nhận, hay sửa + re-verify toàn bộ?
4. DELETE-CONFIRM pair (~940 MB MP4 local-only) + 6 FLAG item external-repo + verdict proof recovery — vẫn mở từ trước.

## 13. Lỗi render-plan divergence + Ep1 PASS (2026-11-13 ~04:00–04:53)

**Job req_9a42a97b04e6 QA_FAILED vì lỗi THẬT của pipeline (không phải lỗi đo):** render ra 81.17s trong khi frozen timeline 86.375s (lệch 5.205s), line 9 không tìm thấy trong MP4, 2 contact fail. Nguyên nhân đã chứng minh bằng số học: `render_product_video` tự re-plan bên trong KHÔNG có scene graph (80.67s) trong khi stage 7 plan CÓ graph + duration đo thật (85.87s); mux `-t render_duration` cắt mix 86.38s xuống 81.17s, chặt đuôi line 9 (kết thúc 82.507s). Zeus không bị (diff 0.000) — nhạy cảm theo plan của Ep1, nhưng cả class lỗi phải diệt.

**Fix:** `render_product_video` + `render_storyboard_stills` nhận `shots=` (plan frozen của stage 7, render nguyên văn, copy list của caller); product_flow stage 10 truyền `shots`. 2 regression test (TestRenderUsesFrozenShots). Full suite chạy lại sau fix (xem log full_suite_frozen_plan.log).

**Job req_2d272798ce5e (re-render qua /draft, server PID 33287 → restart PID 1855 sau VM restart):** CREATIVE_REVIEW_REQUIRED, TECHNICAL_PASS 10/10 (timeline_sync diff 0.005s; 2073 frames; line cuối kết thúc 82.52s trong timeline), §19 verifier PASSED failures rỗng, isolation 52/52, drive_upload done (MP4 `1dLSEzLcah5DdxSrY7c3mbcG5DDIOCuGo`, 38,324,590 bytes, 86.38s). Contact audit 2/4: wallet TAKE_OUT + PUT_AWAY PASS (gap 0.0); letter HAND_OVER 87% visibility (thiếu 2 frame ở rìa span — marginal, ghi nhận); bag CARRY fail 2 check grip — ĐÓ LÀ GIỚI HẠN CỦA THƯỚC ĐO: túi treo 68px dưới tay theo thiết kế (handle ở tay, thân túi ở dưới), check ngón tay của audit không mô hình hoá hanging carry (visibility 100%, holder 100%, gap 1.7 hand-size trong giới hạn). Không sửa vội audit trong vòng này — ghi nhận trung thực.

**Xem trực tiếp contact sheet (8 frame):** map 1914 đúng (nhãn Anh/Pháp/Đức/Áo-Hung/Serbia/Bỉ + Nga, attribution trên khung hình), văn phòng + đối thoại + hào chiến (mưa chỉ ở cảnh 6) + end card/disclaimer đều đọc tốt; cụm subtitle line 1 sạch (không tách từ ghép, không orphan). **Còn lỗi mở đầu: 2 shot đầu là close_up/reaction crop 2.6× chỉ thấy đầu khổng lồ, cùng một framing** — planner ĐÃ cảnh báo (pairing_warning + repeated_framing_warning "the cut changes nothing") nhưng warning không bắt buộc. Đây là việc của vòng RicksClips (calibration camera: shot mở đầu phải establish trước, close_up 2.6× quá chặt với đầu 0.34, ép đa dạng framing giữa các shot liên tiếp) — không sửa vội trước khi Zeus re-render.

**Addendum audit audio:** `AUDIO_TIMELINE_AUDIT_ADDENDUM_SCENE1.md` — các KEEP cảnh 1 của audit cũ (rain walk, bend_pick) bị thay thế hoàn toàn; bằng chứng compile mới: 0 BEND_PICK, cảnh 1 đúng WALK/HEAD_TILT/TAKE_OUT/OPEN_WALLET/PUT_AWAY, SFX_001 neo 1.45s. Phần hạch toán non-speech của audit cũ vẫn đứng.

## 15. Insert two-pass + Zeus re-render lần 2 (2026-11-13 ~06:00–06:13)

**Fix:** object_insert multi-frame render 2 pass — pass 1 khung hình đầy + telemetry, pass 2 đóng băng crop theo MEDIAN vị trí đạo cụ + re-frame frame đã lưu (không build lại frame — construction có state). 9 test mới, full suite 2302/2302 GREEN. **Job req_a15b3f41660e:** TECHNICAL_PASS 10/10, §19 PASSED, contact 4/4, 6833 frames, Drive `1J-V01xOKhdnN_w0s6qipUHyoaikpzzBE`. Shot 62 (handover) chạy two-pass; xem trực tiếp 197/198/199s: **tia sét nằm trong tay, ở giữa khung hình, cả 3 frame** — khoảnh khắc chuyền tay đã thấy được. TEST C: mechanics PASS + framing PASS. Còn lại: bolt geometry nhỏ/tối + glow wash ở crop zoom (calibration, vòng tiếp theo).

## 16. Bolt outline + Zeus re-render lần 3 (2026-11-13 ~06:25–06:51)

**Fix:** outline của geometry prop co theo footprint (max(1, round(3*scale))) — đo được bolt ở footprint mặc định từ 392 ink/48 gold → 153 ink/179 gold. 1 test mới, full suite 2303/2303 GREEN. **Job req_b2287c8ab641:** TECHNICAL_PASS 10/10, §19 PASSED, contact 4/4, 6833 frames. Xem trực tiếp 197/198/199s: **tia sét vàng hình zigzag đọc rõ trong tay, cả 3 frame**. Còn lại: khối tối dưới tia sét (ngón tay grip), glow wash ở crop zoom, opening-shot Ep1, ENV-BLOB, 4 đạo cụ chưa vẽ (đinh ba/mũ/xích/tảng đá).
