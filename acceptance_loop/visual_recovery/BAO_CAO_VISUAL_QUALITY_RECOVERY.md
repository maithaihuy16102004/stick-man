# BÁO CÁO — VISUAL QUALITY RECOVERY (P1–P9)

Ngày: 2026-11-12. Nhiệm vụ: cải thiện ENGINE dùng chung, không sửa tay một video.
Bản draft Ep1 v2 (TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED) vẫn là video đầy đủ
duy nhất. Không có Master. Không tự nhận Creative PASS. Không push GitHub.

## 1. Engine đã thay đổi gì (đã nối vào pipeline thật, server :8788 đã chạy code mới)

| Ưu tiên | Thay đổi | Bằng chứng |
|---|---|---|
| P1 Hành động ngữ nghĩa | `action_compiler.py`: biên dịch ACTION thành event có actor/target/prop/thời gian; đại từ ngôi thứ nhất → nhân vật chính; KHÔNG thay idle lặng lẽ; 33 primitive (ngồi/viết/ký/đưa/vác túi/đi bùn…) | Ep1: 52 events + 19 unsupported, 0 UNCLEAR, 0 NO_ACTOR; 87/87 test |
| P2 Đạo cụ | `prop_system.py`: state machine 7 trạng thái; đạo cụ gắn đúng tay, theo rig; bút chạm giấy; RELEASED trượt về chỗ nghỉ, không teleport | Ví trong tay mọi frame; bút tip 0.0 px ngoài giấy; ví không còn nằm đất |
| P3 Môi trường V2 | `environment_v2.py`: 10 archetype (thêm INTERIOR_GENERIC, COUNTRYSIDE_ROAD); mặt tiền có mái/gắn cửa sổ/cửa; FG/MG/BG; kiểm tra anachronism | 6/6 địa điểm Ep1 chọn đúng archetype; 75/75 test |
| P4 Bản đồ lịch sử | `map_renderer.py`: Natural Earth 110m (public domain) cho chế độ modern, ghi rõ "không phải 1914"; chế độ 1914 FAIL TO — không dataset đã kiểm chứng | Xem §4 — CHƯA CÓ bản đồ 1914 |
| P5 Diễn xuất | `expression_library.py`: blend biểu cảm, phủ định ("không sợ" → neutral), blink + speech envelope; gaze theo mục tiêu | 4 view × 4 biểu cảm, khác nhau rõ |
| P6 Camera | `camera_planner.plan_coverage` + accounting trong pipeline: 17/17 directive được hạch toán, 4 override chuyển động ghi rõ | Xem §3 — kiểm toán độc lập W8 |
| P7 Motion Canvas | Emitter dùng cùng EnvironmentPackage; `--scene N` cho job spec; README Windows cập nhật | Xem §5 — vẫn CHƯA có frame nào |
| P8 Âm thanh | Voice assignment riêng theo VOICE_ID; chuẩn hoá giọng −20 dB; chuẩn hoá SFX synth; mute end-card; đo audibility | Xem §6 |
| P9 Coverage audit | `coverage_audit.py` + stage 13b: mọi item → IMPLEMENTED/PARTIAL/UNSUPPORTED/FAILED + frame range | Xem §2 |

Hồi quy cuối: **1492/1492 test** (ai_clip_studio) + **11/11** (youtube_16x9). Zero hardcode
theo kịch bản trong code engine mới (grep hitler/munich/zeus/cronus/ep01 = 0).

## 2. Kiểm toán coverage (P9) — Ep1, trạng thái sau recovery (probe, stills + dữ liệu thật)

IMPLEMENTED 69 / PARTIAL 1 / UNSUPPORTED 19 / FAILED 27.

- 5/6 scene; 9/9 lời thoại verbatim; 18/18 cue âm thanh (chạy 1, job cũ).
- Directive camera: 13 rendered / 4 not_rendered (SC01_SH03, SC03_SH03, SC06_SH03, SC06_SH04).
- Hành động: 33 dispatched / 19 FAILED = 15 thuộc 4 directive không render (gồm HAND_OVER
  trong SC03_SH03) + 4 event tràn của SC05_SH02 (5 event trong 1 shot dẫn 1.6 giây).
- Đạo cụ: ví + bút IMPLEMENTED (được cầm); thư PARTIAL (chỉ nằm nghỉ); túi FAILED (CARRY tràn).
- Địa điểm: 5/6; LOC_EUROPE_MAP FAILED (bản đồ bị chặn — xem §4).
- Nguyên nhân gốc chung: `plan_shots` sinh shot dẫn có độ dài không theo nội dung hành động
  và sinh shot trùng. Sửa cấu trúc này là 1 quyết định dành cho Mai (§7c).

## 3. Kiểm toán camera độc lập (W8) — F9: PARTIALLY CONFIRMED

- Camera 3D CỐ ĐỊNH trong shot: xác nhận (sky-band MAD 0.0; vùng nền không nhân vật MAD 0.0).
- Cắt cảnh = đổi góc nhìn thật: 19/21 đường biên (MAD 7.4–65.8; OTS 43.3, SRS 45.1).
  2 cặp trùng framing: shot 8→9 (MAD 0.74, frame đầu giống hệt) và 2→3.
- Không zoom pump (F2): xác nhận 3 cách (applied_scale hằng số; eye-span ổn định; cơ chế).
- **PHÁT HIỆN MỚI: shot cận mặt (close_up / reaction / SRS…) TRACK THEO ĐẦU trong shot.**
  Crop 2D bám theo vị trí đầu từng frame → nền CHUYỂN ĐỘNG trong shot (sky MAD 32–38,
  shot 1 v2: 86.9 giữa shot, camera chúc xuống đất rồi quay lại — xem anomaly_sheet.png).
  Đây là code hiện tại, recovery không sửa. Cách sửa đề xuất: neo crop theo vị trí đầu
  lúc đứng, đủ rộng cho cả chuyển động — cần quyết định của Mai (§7b) trước khi gọi F9 đóng.

## 4. Bản đồ 1914 (Test 3) — BỊ CHẶN, fail to

`MissingHistoricalMapData: No verified historical-border dataset is available for year
'1914'.` — đây là kết quả ĐÚNG theo chỉ thị (không được nhận vơ độ chính xác lịch sử).
Ứng viên: CShapes 2.0 (CC BY-NC-SA 4.0 — NonCommercial, cần quyết định license của Mai
cho nội dung monetized) hoặc historical-basemaps world_1914.geojson (GPL-3.0, tác giả
đánh dấu draft). **Chưa có quyết định → không render lại Ep1 đầy đủ, không Test 3.**
Frame bản đồ modern (ghi rõ không phải 1914) có trong proofs_B.

## 5. Motion Canvas (P7) — blocker VM không đổi, emitter đã nối

- Blocker tái hiện chính xác 2026-11-12: Chrome exit 13, stdout 0 byte,
  `Hatch WebGL domain policy is required for browser startup`. Lỗi policy môi trường.
- Emitter giờ dùng CÙNG EnvironmentPackage với renderer 2D (82 box đường phố, 19 nội thất,
  38 doanh trại, 32 đường quê, 128 chiến hào; scene bản đồ → fallback có ghi chú).
- **Vẫn chưa có 1 frame Motion Canvas / Three.js nào từ code này trên bất kỳ máy nào.**
  Gói test Windows đã cập nhật (README §2b, `--scene N`). Chờ bằng chứng từ máy của Mai.

## 6. Âm thanh (P8) — trạng thái draft đã giao + sửa chữa

Trạng thái draft Ep1 v2 đã giao (đo trên file thật):
- TTS trên VM = `/opt/hatch/bin/tts` (Meta Shortwave) — KHÔNG phải VieNeu (VieNeu là
  engine trên máy Windows của Mai). Cả 2 nhân vật đều nhận hint "giọng nam" → **cùng 1
  giọng ronan**; VOICE_ID trong script (Đức Trí / Mạnh Dũng) không được dùng. Không có
  voices manifest.
- Nhạc: mean −63.3 dB, chênh giọng 40.8 dB — thực tế không nghe được. Chuỗi pad:
  raw −40.2 dB + base −18 + extra −6 + duck −6 ≈ −64. Vòng restraint chỉ GIẢM stem quá to,
  không bao giờ tăng stem quá nhỏ.
- Foley đo được tại cue (SFX_001 −39.1, SFX_007 −32.1 dB vs nền −91); rain bed −36.2 dB.
- Đuôi 0.48 s sau end-card có tiếng mưa (−28 dB) trên MP4 cuối.

Đã sửa (17/17 test P8): gán giọng riêng theo VOICE_ID (pool giọng đã biết, cảnh báo khi
tái dùng); chuẩn hoá mỗi line về mean −20 dB (tăng tối đa +12 dB, trần peak −1 dB);
ghi `voices_manifest.json` (engine, assignment, cảnh báo); chuẩn hoá segment synth về
RMS −12 dB (tăng tối đa +30 dB); end-card mute ambience+BGM (foley không mute); báo cáo
audibility (foley peak < −45 dB → likely_inaudible; nhạc trong khoảng lặng < −50 dB →
không nghe được). Đây là heuristic hiện diện, KHÔNG phải bằng chứng phát âm.

## 7. Kết quả Tests 1–6 (proof clips câm — không TTS cho timing ước lượng)

- **Test 1 — Ví / ngồi viết / đưa tài liệu: ĐẠT MỘT PHẦN.** Ví trong tay (không còn nằm
  đất); ngồi + viết đọc rõ, bút chạm giấy; HAND_OVER KHÔNG render (directive SC03_SH03
  không được render — xem §2). Clip: test1_street_wallet.mp4 (7.0 s),
  test1_office_write.mp4 (6.7 s).
- **Test 2 — Phố Munich lịch sử: ĐẠT MỘT PHẦN.** Mặt tiền, mái, cửa sổ/cửa gắn đúng,
  đèn, ghế, bóng đổ mỏng — khác hẳn 3 hộp tối của v2. CÒN LỖI: shot establishing có
  mặt tiền "treo" lơ lửng ở mép trên khung hình và nhân vật đi ra mép phải giữa shot
  (căn horizon/staging chưa khớp). Clip: test2_munich_street.mp4 (3.3 s).
- **Test 3 — Bản đồ châu Âu 1914: BỊ CHẶN** (xem §4). Không có clip.
- **Test 4 — Zeus nhận tia sét từ Cyclops: KHÔNG ĐẠT.** (a) Lò rèn stage thành PHỐ CHÂU ÂU
  — nguyên nhân: shot block mang `location_keyword: "street"` mặc định, selector match
  1 hit "street" và thắng GENERIC_NEUTRAL (0 hit); không có archetype lò rèn. (b) Không
  có event tia sét nào: việc trao vũ khí nằm trong NARRATION, compiler chỉ đọc ACTION;
  Cyclopes chỉ là extra, không được stage thành actor. Clip cho thấy đúng thực trạng:
  test4_zeus_forge.mp4 (3.0 s). Cần: archetype lò rèn + sửa keyword mặc định + staging
  từ narration/extra (quyết định thiết kế).
- **Test 5 — Zeus + Cronus trong cung điện: ĐẠT.** Cung điện đọc rõ (cột, đầu hồi, bậc,
  cánh); Cronus 1.797× Zeus ở tư thế đứng (khai báo 1.8; đo trên joints, tư thế idle);
  cùng 1 đường chân. Còn lỗi thẩm mỹ: đầu hồi vẫn hở khe trời (đã biết từ B). Clip:
  test5_zeus_cronus_palace.mp4 (4.5 s).
- **Test 6 — Truyện hiện đại không liên quan: CHƯA CHẠY.** Theo chỉ thị 09:33, không tự
  bịa kịch bản test. Chờ Mai cung cấp/duyệt kịch bản.

## 8. Lỗi còn lại đã thấy trên frame (không giấu)

- Mặt tiền treo + nhân vật ra mép phải ở establishing (Test 2).
- Vài frame mặt trông lạ (mắt hợp thành khối tối — nghi blink/gaze giữa frame).
- Đầu hồi cung điện hở khe trời; ô tường đen lơ lửng trong văn phòng; thảm đỏ quá lớn.
- Object insert ở lò rèn (Test 4) khung hình vô nghĩa (chân + hộp nâu).
- BGM pad vẫn là synth, chưa phải nhạc thật; phát âm chưa được nghe kiểm chứng.

## 9. Quyết định cần Mai (kèm delivery này)

(a) License dataset bản đồ 1914 (CShapes CC BY-NC-SA vs historical-basemaps GPL-3.0
    draft) — chặn Test 3 + mọi render lại Ep1 đầy đủ.
(b) Crop cận mặt: giữ head-tracking, hay neo crop theo vị trí đứng (crop cố định)?
    — chặn việc đóng F9 hoàn toàn.
(c) Sửa cấu trúc `plan_shots` (độ dài shot dẫn theo nội dung hành động + hết shot trùng)
    — chữa 1 lần: 19 action FAILED, 4 directive không render, tràn, shot trùng.
(d) Lò rèn: thêm archetype FORGE + sửa keyword "street" mặc định? Staging Cyclopes/bolt
    từ narration có phải yêu cầu không?
(e) Verdict của Mai trên các proof clip + sheet trước/sau.

## 10. File giao kèm (thư mục VISUAL_QUALITY_RECOVERY)

5 proof MP4, sheet trước/sau Ep1, sheet Zeus, đo scale, báo cáo này, kiểm toán camera
W8 + anomaly sheet, báo cáo blocker Motion Canvas, coverage P9 (2 lần chạy), contact
sheet + đo của proofs_A/proofs_B, log hồi quy 1492 test.
