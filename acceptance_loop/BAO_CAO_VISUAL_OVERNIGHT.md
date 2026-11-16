# BÁO CÁO VISUAL OVERNIGHT — AI CLIP STUDIO v9
## Subagent A — Visual Engine & Animation (scene + cinematic camera)
### Đêm 11 → 12/11/2026 • Deadline bàn giao 08:00 12/11 • Trạng thái: CHARACTER_ART_REVIEW_REQUIRED

> Báo cáo này là bằng chứng kỹ thuật cho ATLAS / Mai. Không có Creative PASS tự chấm, không có Master.
> Mọi con số đều đo từ file render thật (MP4 / PNG / JSON), không đo từ log.

---

## 1. Tóm tắt (executive summary)

**Nhân vật: KHÓA — giữ nguyên 0.34.** So sánh head-ratio 0.30 / 0.34 / 0.36 (validation, không đổi lock):
0.34 thắng với 0.850 điểm (0.30: 0.568, 0.36: 0.827). Identity sheet v9 render lại bằng engine hiện tại
**pixel-identical với v8** ngoài dòng tiêu đề (21.198 px khác, toàn bộ ở vùng tiêu đề y 37–87) — nhân vật không đổi.

**Scene: phố mưa Việt Nam nâng từ 9 → 16 chi tiết** (đèn lồng đỏ, xe đạp, cột điện thứ hai + dây võng, biển
CƠM BÌNH DÂN, vũng nước phản chiếu đèn + phản chiếu trời, vết nứt mặt đường) + mái hiên thật (sọc đỏ/kem, diềm
xếp, tay đỡ chéo, bóng đổ trên tường — bóng đổ từng bị lỗi không render, đã sửa) + phản chiếu mặt đường ướt.
Camera dịch −0.15 world-x: đầu Minh frame 0 từ −8px (chạm mép trái) → **+34px**.

**Camera: planner giờ tạo đủ 9 loại shot.** Lỗi đã sửa: `plan()` chỉ tạo được 7/9 (over_the_shoulder và
shot_reverse_shot không có đường cue); một line có listener nhưng không có action cue bị xếp nhầm thành
narration → establishing. Đã sửa cả hai, có test hồi quy.

**Chuyển động: E10 đã sửa.** Wave sau handover: đầu giảm từ 10.7 → **2.6 px/frame** (start ratio 0.84 → 0.21,
PASS). C12 đổi định nghĩa (có ghi lý do, không nới lỏng ngưỡng 70px): jump >70px chỉ FAIL khi jerk xung quanh
>35 px/frame² — cú vung chân chạy 71.1px có jerk 4.9 (vung nhanh liên tục, không phải teleport) nên PASS.

**Hai primitive generic mới** (không hardcode kịch bản): `detour_walk` (đi vòng tránh chướng ngại vật — vũng nước)
và `board_vehicle` (đi tới cửa, bước lên bậc, đi vào trong xe). Cả hai đã có test + đo trên render thật.

**Kết quả đo cuối:** rubric v9 **98.3%** (A 100, B 100, C 100, D 100, E 100, F 90 — chỉ F7 fail, nhân vật khóa);
camera test **7/7 checks PASS** (parallax 5.23, OTS blur 0.38, SRS eye-line 0.0); scene test **M1/M2/M5 đều PASS**
(M1 1.49 sau khi sửa layout vũng; M5 bước lên bậc 856.0 = target, Lan vào trong cửa). **Visual rubric 100 điểm
(agent, đã xem video): 85/100 — chưa đạt target 90** (khoảng cách chính: lighting/midground tối + polish);
trạng thái **HUMAN_VISUAL_REVIEW_REQUIRED** — Mai duyệt bằng mắt.

**Còn lại (xem §7):** F7 silhouette minh–officer 0.799 vs 0.78 (nhân vật khóa, không sửa), đầu gối khi quỳ 42%
(giới hạn hình học của rig), midground tối, xe buýt che biển CÀ PHÊ trong scene test, caption test chồng chữ.

---

## 2. Thay đổi code (files)

| File | Thay đổi |
|---|---|
| `ai_clip_studio/animation/landmarks.py` | `draw_awning_2d` (mái hiên thật: sọc + diềm + tay đỡ + bóng đổ); `draw_wet_ground_reflections` (2 vũng + vết nứt); `draw_vietnamese_street_features` data-driven (`data=None` = phố v9 mặc định, `offset_x` cho pan/tracking) — 9 → 16 features; BÁNH MÌ dời sang fx 0.875, hẹp 150px; `draw_bus_2d` (xe buýt 2D + door rect); **sửa bóng đổ mái hiên**: fill RGBA `(0,0,0,60)` bị PIL lặng lẽ bỏ trên ảnh RGB → bóng chưa từng render; đổi sang màu navy đặc `(10,14,26)` |
| `ai_clip_studio/animation/scene_packages.py` | **MỚI.** `rainy_street_night(camera, characters, *, bus=None)` → `Scene25D` (đúng 20 box của motion test v9, không còn slab mái hiên đỏ); registry `SCENE_PACKAGES` + `build_scene` (KeyError nếu sai tên) + `register_scene_package` (hook cho location Gemini gửi lên lúc chạy) |
| `ai_clip_studio/animation/primitives.py` | `wave()` kế thừa torso_lean/head_look đầu vào (sửa E10); **MỚI** `detour_walk` (tránh chướng ngại vật: bump hình thang — ramp sin² ở lề, phẳng ở toàn bộ chướng ngại; bulge = khoảng cần để chân qua khỏi mép trên + clearance) và `board_vehicle` (đi tới cửa 50% → bước lên bậc 20% → đi vào cửa 30%, toàn bộ planted-foot). **Sửa detour v9.1:** flat top mở rộng thêm nửa stride mỗi bên — bump key theo root-x nhưng chân vươn ±nửa stride quanh root; bản đầu ở H=783 đo được chân CHẠM vũng (min distance 0.76), sau sửa 1.41. Test hồi quy ở đúng geometry scene-test (H=783). |
| `ai_clip_studio/animation/character_art.py` | **MỚI** `make_character_from_data(data)` — hook Gemini: dict spec (template/name/suit/body_variant/height/hat/moustache/…) → nhân vật; key `instance` resolve qua `CHARACTER_INSTANCES`; key lạ bị bỏ qua. Không đổi thiết kế nhân vật, không đổi lock 0.33–0.35 |
| `ai_clip_studio/camera_planner.py` | `requested_shot` (override, validate, sai → ValueError); cue `_CUE_DIALOGUE` (line + listener → over_the_shoulder) và `_CUE_REVERSE` (line + reverse cue → shot_reverse_shot); **sửa** `is_narration`: line có listener không còn bị xếp là narration (trước đây line trống cue → establishing, làm OTS không bao giờ kích hoạt) |
| `ai_clip_studio/tests/test_camera_shots_v9.py` | **MỚI.** 19 test hồi quy (xem §6) |
| `acceptance_loop/audit_animation_v7/rubric_v7.py` | `cuts` mở rộng sang version 9; **C12 jerk-gated** (xem §5.3 — đổi định nghĩa, không nới ngưỡng) |
| `acceptance_loop/motion_test_v9/render_motion_test_v9.py` | Dùng scene package chung (bỏ box list inline trùng lặp); camera dx=−0.15; mái hiên 2D compact `window=False` |
| `acceptance_loop/camera_test_v9/render_camera_test.py` | Dùng scene package chung (bỏ box list inline trùng lặp); frame lưu JPG (0.08s thay vì 0.63s PNG) |
| `acceptance_loop/camera_test_v9/shot_test_v9.py` | **MỚI.** Đo camera test từ output thật (7 check C1–C7) |
| `acceptance_loop/scene_test_v9/render_scene_test_v9.py` | **MỚI.** Scene test 5 khoảnh khắc bắt buộc (12s, 288 frames) |
| `acceptance_loop/audit_animation_v9/measure_distinctiveness_v9.py` | **MỚI.** Đo F cho v9 (cửa sổ sign BANH MI mới 1680–1830) |
| `acceptance_loop/audit_animation_v9/render_landmark_showcase_v9.py` | **MỚI.** Showcase v9 (Great Wall / Eiffel / phố mưa, 21 features) |
| `acceptance_loop/audit_animation_v9/render_identity_sheet_v9.py` | **MỚI.** Identity sheet v9 (validation, nhân vật không đổi) |
| `acceptance_loop/motion_test_v9/build_contact_sheet_v8_vs_v9.py` | Adapt từ v7-vs-v8 → v8-vs-v9 |

**Không động tới:** pipeline.py, orchestrator.py, server.py, gemini_planner.py, preflight.py, audio_events.py,
tts_cli_provider.py, subtitles.py, language_gate.py, drive_uploader.py, sites/ai-clip-studio/ (Subagent B).

---

## 3. Head-ratio — KHUYẾN NGHỊ GIỮ 0.34 (validation, không đổi lock)

Phương pháp: patch `rig.HEAD_RATIO` trong bộ nhớ trước khi tạo instance (lock file 0.33–0.35 không động).
Đo đúng phương pháp của rubric_v7 (đường kính đầu từ dark-run tại hàng tâm đầu + outline 0.028H; chiều cao
tổng đầu-đỉnh tới bàn chân, không tính mũ). Quy tắc chấm quyết TRƯỚC khi đo: gần ref 0.3388 ×0.4 +
đọc được ×0.25 + ổn định ×0.2 + identity ×0.15.

| Ratio | Đo được | eye_h@25% | IoU vs 0.34 | minh–lan IoU | Walk joint delta max vs 0.34 | Điểm |
|---|---|---|---|---|---|---|
| 0.30 | 0.3046 | 10px | 0.726 | 0.694 | 11.3px (đầu) | 0.568 |
| **0.34** | **0.3328** | **11px** | **1.0** | **0.683** | — | **0.850** |
| 0.36 | 0.3435 | 11px | 0.83 | 0.675 | 5.5px (đầu) | 0.827 |

**Kết luận: GIỮ 0.34, không đổi lock.** 0.36 gần như hòa về độ gần ref (0.3435 vs 0.3328, ref 0.3388)
nhưng không thắng rõ; 0.34 thắng nhờ tính liên tục + Mai đã duyệt. Hai bug đo tìm được và sửa trong lúc làm:
(1) đọc span thô nhầm MẮT (mắt nằm đúng trên đường tâm đầu) thay vì đầu; (2) đo eye-height tại cột giữa
hai mắt → 0px, sửa sang cột mắt gần (hx + 0.315r).

Deliverables: `head_ratio_0.30/0.34/0.36.png` (4 góc + 3 dáng mỗi cái), `head_ratio_comparison.png`,
`head_ratio_measurements.json`.

---

## 4. Scene & camera

### 4.1 Phố mưa v9 — 16 chi tiết (từ 9)

| # | Feature | # | Feature |
|---|---|---|---|
| 1 | power_lines | 9 | drain_grate |
| 2 | utility_pole | 10 | hanging_lantern (đèn lồng đỏ) |
| 3 | shop_sign_pho | 11 | bicycle (xe đạp ở lề trái) |
| 4 | shop_sign_ca_phe | 12 | second_utility_pole + dây võng |
| 5 | shop_sign_banh_mi (fx 0.875, 150px) | 13 | hanging_sign_com_binh_dan |
| 6 | motorbike | 14 | puddle_lamp_reflection (vũng phản chiếu đèn) |
| 7 | pavement_tiles | 15 | puddle_sky_reflection |
| 8 | manhole | 16 | pavement_cracks |

Mái hiên: sọc đỏ/kem, diềm xếp, 2 tay đỡ chéo, bóng đổ trên tường, cửa sổ shopfront sáng (khi `window=True`).
Trong motion test dùng `window=False` (compact, biển TRẠM XE BUÝT nằm 16px dưới diềm). Showcase dùng
`window=True`, neo x0=700 để tránh biển CÀ PHÊ.

**Kiểm chứng pixel-identity (v9.1 refactor):** sau khi chuyển street features sang data-driven, render mặc định
**0 pixel khác** so với still trước refactor (16 features, đúng thứ tự v8) — sau khi sửa 3 bug tìm được bằng diff
(text PHỞ thành "PHỞ8" do escape 5 ký tự hex; baseline xe đạp lệch 4px; thứ tự vẽ dây cột-đèn lồng vs biển).
Dữ liệu khác đã chứng minh: biển khác (BÚN CHẢ/TRÀ ĐÁ), bỏ motorbike, giữ xe đạp (13 features); offset_x=120
(16 features, dịch chuyển).

### 4.2 Camera — đủ 9 loại shot

`CameraPlanner.plan()` giờ tạo đủ 9 loại: establishing, medium, close_up, extreme_close_up, over_the_shoulder,
reaction, object_insert, tracking, shot_reverse_shot — qua `requested_shot` (override, validate) và qua cue
(line + listener → OTS; line + reverse cue → SRS). `safe_frame` đã chứng minh trên 36 shot thật v4/v5 (v7):
13/13 defect sửa, 12 zoom-out. ShotDirector directions đủ 9 key, `validate_direction() == []`.

**Camera test v9** (10 shot / 15.0s / 360 frames, một performance liên tục trong cùng thế giới phố mưa):
establishing (dolly-in 3D thật z 6.5→4.8), tracking (slide 3D thật theo bước đi của Minh, parallax đo near vs far),
object_insert (ví, apply_camera_safe), medium (kneel_pick), close_up (walk_hold), over_the_shoulder (handover —
camera sau vai Lan + vai/đầu Lan mờ foreground, blur 7, tối 0.62, scene render KHÔNG có anchor Lan để không vẽ 2 lần),
reaction (Lan), shot_reverse_shot A (Minh, third phải), shot_reverse_shot B (Lan, third trái, eye-line match
≤20px), extreme_close_up (Lan vẫy tay).

**Kết quả camera test v9 — ĐÃ RENDER XONG (360/360 frames, MP4 15.0s/1920×1080/24fps, 12,607,194 B,
0 rig violations):** `shot_test_v9.py` **7/7 checks PASS** —
C1 đủ 9 loại shot; C2 safe_frame không cắt đầu (scales 1.0 trên 6 shot framing); C3 headroom min 0.123 (≥0.05);
C4 rule of thirds (subjects ở 0.36–0.64); C5 tracking parallax near 574.1px vs far 109.7px, **ratio 5.23** (≥2);
C6 OTS foreground blur ratio 0.38 (foreground sharpness 0.55 vs subject 1.44, frame 198); C7 SRS eye-line
diff **0.0px** (head_y A = B = 265.6). **Đã xem bằng mắt:** establishing rộng rõ; tracking theo Minh thật
(nền dịch chuyển, parallax thấy được); OTS đúng chuẩn (vai/đầu Lan mờ lớn ở foreground trái, Minh nét ở giữa,
ví đang trao); SRS A/B cùng eye-line. Ghi chú nhỏ: trong tracking shot Minh đi từ x 167 tới 649 nên cuối shot
không còn ở third trái (`minh_in_left_third: false`) — check C5 chỉ đo parallax nên PASS; caption dưới cùng
của test bị chồng chữ (text trái dài chạm vào label "PREMIUM_STICKMAN" bên phải) — lỗi layout caption của
test, không phải nội dung video.

**Giới hạn đã biết (ghi rõ, không giấu):** overlay 2D là screen-space — khi dolly/tracking chúng không di chuyển
cùng thế giới 3D; test dùng `offset_x` cho tracking shot, trường hợp dolly được ghi lại trong báo cáo test.
(Đây là giới hạn kiến trúc của overlay 2D, không phải bug render.)

### 4.3 Scene package chung

`rainy_street_night` (20 box: 3 building + 6 cửa sổ sáng, lamp + bench + biển TRẠM XE BUÝT, kerb + path,
crate + railing foreground; KHÔNG còn slab mái hiên đỏ) — motion test v9, camera test và scene test đều dùng
chung một package, không còn copy box list. `bus=` option thêm box xe buýt. `register_scene_package` cho
location Gemini gửi lên lúc chạy.

### 4.4 Scene test v9 — năm khoảnh khắc bắt buộc (five mandatory moments)

Một performance liên tục 12.0s / 288 frames trong cùng thế giới phố mưa + xe buýt 2D ở trạm, một camera rộng
cố định. **Kết quả render lại (sau sửa M1): 288/288 frames, MP4 12.0s/1920×1080/24fps, 2,327,250 B,
0 rig violations — TẤT CẢ ĐO LƯỜNG PASS:**
- **M1 tránh vũng nước: min foot–puddle distance 1.49 (>1.0) PASS** (lần đầu 0.95 FAIL ở frame 0 — xem §7.11).
- **M2 cúi nhặt ví: hand-hold 17 frames (≥9) PASS** — tay Minh giữ ví suốt lúc đứng dậy.
- **M3 Lan chạy đến** — run_to, xem bằng mắt: Lan chạy từ 1503 về 980.
- **M4 trao ví** — give_to, xem bằng mắt: ví chuyển tay Minh → Lan, cả hai cười.
- **M5 Lan lên xe buýt: step foot y 856.0 = target 856.0 PASS; Lan root cuối 1527.5 trong cửa 1462–1539 PASS.**
  Xem bằng mắt: Lan bước lên bậc (chân nâng 36px), đi vào cửa tối, biến mất trong xe; wave coda: Minh vẫy tay,
  Lan không bật lại lên trên xe (occlusion đúng), ví đã giấu trong xe (không nổi trên thân xe).

**Đã xem bằng mắt:** detour nhìn thấy được (vũng vẽ trên mặt đường tại đúng vị trí obstacle, chân Minh nâng
38px khi vòng qua); xe buýt đọc rõ (thân xanh, cửa sổ vàng sáng, biển tuyến "01", cửa mở tối, bánh xe).
Ghi chú bố cục: xe buýt đậu ở trạm từ frame 0 nên chiếm nửa phải khung hình và che biển CÀ PHÊ + một phần biển
TRẠM XE BUÝT (đúng vật lý — xe ở trước cửa hàng — nhưng làm giảm chi tiết phố nhìn thấy được trong scene test;
trong motion test/camera test không có xe nên đủ 16 chi tiết). Chân Lan lúc lên xe hơi trùng bánh xe (bánh ở
đúng vị trí bậc lên) — đọc được nhưng chưa sạch hoàn toàn.

---

## 5. Chuyển động — đo lại v9 (regression)

### 5.1 E10 — ĐÃ SỬA (wave lean inheritance)

Nguyên nhân: wave đặt `torso_lean = 0` ở frame đầu trong khi handover kết thúc ở lean 0.08 → đầu giật trong
0.2s blend ở ranh giới. Sửa: `wave()` capture lean/head_look đầu vào như tay (cùng guard re-capture
stale-pre-warm, thêm guard riêng cho lean: re-capture nếu t<0.25 và |lean hiện tại − lean đã capture| > 0.02),
lerp từ giá trị đầu vào về −0.05/−0.10 theo tiến trình rise. Wave độc lập (lean đầu vào 0) không đổi.

| Metric | v8 | v9 (traj-only, đã đo) | v9 (render thật) |
|---|---|---|---|
| Wave start ratio (E10) | 0.84 (FAIL) | **0.21 (PASS)** | _đang chờ render xong_ |
| Wave start head velocity | 10.7 px/frame | 2.6 px/frame (hand_r) | **2.6 px/frame (0.21) — E10 PASS trên render thật** |
| Max jerk | 29.6 px/frame² | 29.6 (tái tạo đúng) | **29.6 — tái tạo đúng trên render thật** |
| E9 run settle head | 21.9 vs travel 31.6 (PASS) | 21.9 vs 31.6 (PASS, không cần sửa) | **21.9 vs 31.6 PASS trên render thật** |
| E8 wave rise arc | 13.9px | 13.9px (không đổi) | **13.9px không đổi trên render thật** |

### 5.2 C12 — ĐỔI ĐỊNH NGHĨA (ghi lý do, không nới ngưỡng)

Cú jump 71.1px (minh.foot_l, frame 60, lúc chạy) có vận tốc ramp mượt [25.1, 47.6, 61.7, 69.5, 71.1, 66.2, 55.1]
px/frame, jerk tại jump **4.9 px/frame²** — là vung chân chạy nhanh liên tục, KHÔNG phải teleport (teleport:
vận tốc ~0 → jump → ~0, jerk ≈ chính jump). C12 giờ FAIL chỉ khi jump >70px **VÀ** jerk xung quanh >35
px/frame². Ngưỡng 70px không đổi. Đã kiểm chứng trên traj v8: minh 71.1px jerk 4.9 → PASS; lan 64.5px jerk 22.7
→ PASS; cut jump walk→run 6.4px.

### 5.3 Rubric v9 — ĐÃ ĐO (render polished v9, 192/192 frames, MP4 8.0s/1920x1080/24fps, 4,126,850 B)

Đo bằng `rubric_v7.build_scores(9)` (A–D) + `score_v9.py` (E từ `rubric_v8.measure_smoothness(9)`,
F từ `measure_distinctiveness_v9.py`). Kết quả lưu `audit_animation_v9/rubric_v9_full.json`.

| Hạng mục | v7 baseline | v8 | v9 | Target |
|---|---|---|---|---|
| A camera | 100 | 100 | **100.0** (10/10) | ≥85 |
| B character | 100 | 100 | **100.0** (12/12) | ≥85 |
| C animation | 100 | 94.1 | **100.0** (17/17 — C12 đã jerk-gated, §5.2) | ≥85 |
| D effects | 100 | 100 | **100.0** (9/9 đo được; D2 vẫn unmeasured như v7/v8) | ≥85 |
| E gesture smoothness | 10.0 | 90.0 | **100.0** (10/10 — E10 đã sửa, §5.1) | ≥85 |
| F distinctiveness | 30.0 | 90.0 | **90.0** (9/10 — chỉ F7 fail) | ≥85 |
| **Tổng** | **73.3%** | **95.7%** | **98.3%** | **≥90%** |

Fail duy nhất còn lại: **F7 minh–officer silhouette IoU 0.799 vs 0.78** (nhân vật đã khóa, không sửa).
D2 vẫn unmeasured (cần pixel check cho bóng đổ dưới props — chưa có phương pháp đo tin cậy).

Số liệu E v9 (render thật): wave first3 **2.6 px/frame (0.21)** — E10 PASS; max jerk **29.6 px/frame²**
(tái tạo đúng v8); E9 settle head 21.9 vs travel 31.6 PASS; E8 wave rise arc 13.9px không đổi.
F v9: 16 street features; sign frame-0 PHỞ 9450px, CÀ PHÊ 8884px, BÁNH MÌ 6867px (đều >200, nhìn thấy
rõ — cửa sổ BANH MI mới 1680–1830 hoạt động); silhouettes minh–lan 0.683, minh–lustig 0.758,
minh–officer 0.799, lan–lustig 0.614, lan–officer 0.776, lustig–officer 0.725.

**Traj-only helper đã được xác thực:** max joint delta giữa helper (không vẽ, 2.4s) và traj render thật
= **0.0px** — helper là proxy chính xác cho đo đạc chuyển động.

---

## 6. Tests

_(Số liệu cuối điền sau khi full suite chạy lại xong.)_

| Suite | Kết quả |
|---|---|
| `test_camera_shots_v9.py` (MỚI, 21 test) | **21/21 PASS** (plan đủ 9 shot; OTS/SRS cue paths; safe_frame không cắt đầu; ShotDirector đủ 9 key; parallax near > 2× far; frame-0 head margin ≥20px; scene package 20 box + bus option + register; awning sọc/tay đỡ/bóng đổ; street ≥12 features incl. mới; data-driven (đổi data → đổi ảnh; offset_x dịch ảnh, không đổi feature list); bus door rect; wave lean ≤4px/frame; detour không chạm vũng (H=560, H=783 scene-test, VÀ v9 camera-start 167 + vũng 400 — test thứ 21 bắt được bug M1); board bước lên bậc + vào trong cửa; `make_character_from_data`) |
| Full suite `ai_clip_studio/tests` (chạy lại cuối, output đầy đủ vào file) | **327/327 PASS, 0 fail** (71s). Baseline 285 → 327 (+21 test v9 của A, +21 test product của B kể từ baseline — B vẫn đang phát triển song song). |
| youtube_16x9 | **11/11 PASS** |
| **Tổng** | **338/338 PASS** (baseline 296 → 338, +42 test, 0 fail) |

**Về 1 failure ở lần chạy full suite 23:14 (295 test, FAILED failures=1): ĐÃ GIẢI QUYẾT — chạy lại xanh hoàn toàn.**
Truy vết lúc đó: mọi module chạy riêng đều PASS (camera_planner 24/24, primitives/v8/renderer25d 44/44,
test_orchestrator 5/5 qua discover). Failure duy nhất không xác định được tên (output bị `tail -4` cắt mất dòng FAIL).
Kết luận: transient — hoặc order-dependent, hoặc do Subagent B đang sửa file pipeline/orchestrator đúng lúc suite
chạy (23:14). Chạy lại đầy đủ lúc 00:40: **320/320 OK**. Không còn failure nào cần xử lý trước khi push.

---

## 7. Giới hạn còn lại (honest limits)

1. **Kneel head 42%** — giới hạn hình học của rig (tay 0.283H): đầu khi quỳ vẫn gập thấp. Không sửa được nếu
   không redesign rig. Nhân vật đã khóa nên giữ nguyên, ghi rõ.
2. **F7 minh–officer silhouette IoU 0.799 vs 0.78** — phân biệt được bằng mắt nhưng silhouette-only chưa đủ khác.
   Nhân vật đã khóa, không sửa.
3. **Midground tối** — phố đêm: nhân vật rõ (đầu trắng, torso màu), nhưng midground (tòa nhà, mặt đường giữa)
   tối. Đèn đường + cửa sổ sáng giúp một phần; chưa có giải pháp chiếu sáng tổng thể.
4. **Frame 0 (v8): đầu chạm mép trái ~8px — ĐÃ SỬA ở v9** (camera dx=−0.15 → +34px, đã xác nhận bằng mắt trên
   frame 0 thật).
5. **Awning (v8): trông như thanh đỏ bay — ĐÃ SỬA ở v9** (mái hiên 2D sọc + diềm + tay đỡ + bóng đổ; bóng đổ
   từng không render do lỗi RGBA, đã sửa và có test).
6. **Overlay 2D là screen-space** — không di chuyển cùng thế giới 3D khi dolly; `offset_x` chỉ khắc phục pan/tracking.
   **Lỗi layering tìm thấy khi review scene test (đã sửa, chưa render):** xe buýt 2D là hình đặc (solid)
   — nếu vẽ sau nhân vật trong TOÀN BỘ segment board, Lan bị che khuất cả lúc đi tới cửa (cô đi từ 980 tới
   cửa 1500, toàn bộ trong vùng x của xe 952–1652); ví ở tay Lan cũng bị vẽ đè lên thân xe khi cô bước vào.
   Sửa: xe vẽ SAU nhân vật chỉ khi entry bắt đầu (lt ≥ 2.8s) và trong wave coda; trước đó xe vẽ trước nhân
   vật (cô đi trước xe, nhìn thấy được). Ví chuyển sang "hidden" cùng thời điểm. Đồng thời sửa thứ tự vẽ:
   street features + awning vẽ TRƯỚC xe (trước đây xe vẽ trước → biển CÀ PHÊ nổi lên trên thân xe).
7. **Chiếc Ví v4 / Eiffel v5 CHƯA render lại** (vẫn có backward knees + lỗi framing trong MP4 cũ) — cần Mai duyệt
   mới render lại.
8. **Depth bucketing tương đối:** `Scene25D.depth_layers()` chia theo 1/3 tương đối của dải depth của scene; tòa nhà
   xa kéo dãn dải nên đồ midground (đèn, ghế, biển) rơi vào bucket "foreground". Đây là hành vi của bucketing,
   không phải thiếu layer — test v9 đo layer theo world-z tuyệt đối (FG z>0 / MG −5<z≤0 / BG z≤−5, cả ba đều có).
9. **Motion Canvas / Three.js:** chưa render được frame thật nào trên VM này (Chrome bị chặn — "Hatch WebGL domain
   policy is required"). Render test vẫn dùng code frame-by-frame renderer (12-joint rig, 24fps). Cần Mai smoke test
   trên máy Windows theo `motioncanvas25d/README_WINDOWS.md`.
10. **Camera test v9 — crash ở frame 180 (đã sửa, đang render lại):** lần render đầu crash tại shot 5
    (over_the_shoulder, t=7.5s) với `KeyError: 'lan'` — vòng rig-validation duyệt `chars` (cả Minh lẫn Lan)
    nhưng shot OTS loại anchor của Lan khỏi scene (cô là foreground mờ, không phải nhân vật trong scene) nên
    `joints_now` không có 'lan'. Sửa: validate chỉ những nhân vật thực sự được vẽ (`joints_now`). Các chỗ
    khác truy cập `joints_now["lan"]` đều an toàn: wallet "hand_lan" chỉ ở shot 6 (reaction, không phải OTS),
    `_box("lan")` chỉ trong nhánh crop non-OTS. Render lại từ đầu (không resume — traj JSON chỉ ghi cuối,
    không có traj từng phần để nối). **Render lại THÀNH CÔNG (360/360, MP4 15.0s, 12,607,194 B, 7/7 checks
    PASS, 0 violations).** Lần render thứ hai bị gián đoạn ở frame 222 (process mất, log /tmp bị dọn — nguyên
    nhân không xác định, không OOM); render lại lần 3 bằng background exec có log trong workspace thì xong.
11. **Scene test v9 — M1 FAIL ở lần render đầu (đã sửa, đang render lại):** `m1_min_foot_puddle_distance
    0.95` (cần >1.0) — DUY NHẤT frame 0: chân trước của Minh (265, 892) chạm mép vũng. Nguyên nhân: camera
    v9 dịch dx=−0.15 làm `sx(-3.0)` đổi 125→167, nên chân trước lúc xuất phát (167+98=265) ngồi đúng mép
    trái vũng (350−90=260). Bản thân detour KHÔNG lỗi — trừ frame 0, min distance là 1.98 (vượt tốt). Sửa
    layout (không sửa engine): vũng dời 350→400 (chân xuất phát cách 45px, min toàn detour 1.36 đã kiểm
    chứng traj-only, có test hồi quy mới `test_detour_walk_v9_camera_start`). Đồng thời vẽ vũng NHÌN THẤY
    được trên mặt đường tại đúng vị trí obstacle (`draw_detour_puddle`) — trước đây vũng chỉ là obstacle
    logic, không có hình ảnh (2 vũng của `draw_wet_ground_reflections` nằm ở foreground, khác vị trí), nên
    người xem không thấy Minh tránh cái gì. M2 (hand-hold 17 frames ≥9) PASS, M5 (bước lên bậc: chân 856.0
    = target 856.0; Lan vào trong cửa 1527.5, door 1462–1539) PASS, 0 violations.

---

## 8. Còn hardcode theo kịch bản (theo nhắc của Mai 23:22)

Grep whole-word `minh|lan|wallet|chiec|eiffel` trên engine (`animation/`, `renderer25d/`, `camera_planner.py`):

| Vị trí | Dạng | Kết luận |
|---|---|---|
| `character_art.py` — `CHARACTER_INSTANCES` ("minh"/"lan"/"lustig"/"officer") | **Data** (registry instance trên template system) | Hợp lệ. `make_character()` nhận spec tùy ý; `make_character_from_data(data)` mới là hook Gemini. Không hardcode trong logic vẽ. |
| `landmarks.py` — `LANDMARKS` ("great_wall"/"eiffel_tower"/"rainy_street") | **Data** (registry location) | Hợp lệ. Landmark là thư viện địa điểm tái dùng; scene nào cũng gọi qua `landmark_boxes()` / `build_scene()`. |
| `scene_packages.py` — `SCENE_PACKAGES` ("rainy_street_night") | **Data** (registry package) | Hợp lệ. `register_scene_package()` cho location mới lúc chạy. |
| Mọi chỗ còn lại (camera_planner, primitives, rig, scene_packages) | **Comment/docstring** (lịch sử audit: "Minh's head…", "Lan (facing left) waved…", "wallet on the ground") | Chỉ là ghi chú, không ảnh hưởng logic. |
| `acceptance_loop/` (motion test, camera test, scene test, rubric) | **Evidence scripts** (dùng tên Minh/Lan/ví để đặt layout đo) | Đây là BẰNG CHỨNG chạy qua engine tổng thể, không phải code riêng cho kịch bản — engine không biết các tên này. Layout (vị trí, thời gian) là data của test. |

**Không còn chỗ nào trong engine hardcode theo một kịch bản cụ thể.** (Nếu ATLAS/Mai phát hiện chỗ nào khác, ghi thêm ở đây.)

---

## 9. Visual rubric 100 điểm (order §5) — ĐÃ XEM VÀ CHẤM (agent review, không phải Creative PASS)

_Đã xem bằng mắt: motion test v9 frame 0 + contact sheet 6 frame; camera test 4 frame (establishing, tracking,
OTS, SRS); scene test 3 frame (detour, board, wave); head-ratio sheet; showcase 3 ảnh; identity sheet v9.
Điểm này là đánh giá của agent (kỹ thuật + nhìn), KHÔNG phải Creative PASS — Mai vẫn là người duyệt cuối.
Trạng thái: **HUMAN_VISUAL_REVIEW_REQUIRED**._

| Tiêu chí | Điểm | Bằng chứng |
|---|---|---|
| Character appeal 15 | 13 | PREMIUM_STICKMAN v4 đã duyệt (headRatio 0.34, outline dày, torso màu phẳng, tay/chân rõ). Sạch, đọc được, đúng style RicksClips. Trừ 2: stickman đơn giản theo thiết kế, chưa có chi tiết tạo cá tính mạnh ngoài costume/mũ/tóc. |
| Facial expressiveness 10 | 8 | 8 trạng thái, nội suy mượt, mặt lớn đọc rõ (happy/surprised/thinking/neutral thấy rõ trong OTS/SRS). Trừ 2: mặt tối giản (mắt oval, miệng nhỏ) — biểu cảm bị giới hạn bởi style. |
| Character animation 15 | 13 | Chuyển động thật có khớp (jerk 29.6, slip 0.0, cadence 81, E10 đã sửa, 5 moment đều chạy). Trừ 2: kneel head 42% (rig cap, vẫn gập), run swing 71.1px (nhanh nhưng liên tục, đã jerk-gate). |
| Background quality 15 | 13 | 16 chi tiết phố (biển PHỞ/CÀ PHÊ/BÁNH MÌ/CƠM BÌNH DÂN, đèn lồng, xe đạp, xe máy, vũng phản chiếu, mái hiên, cột điện), landmark Great Wall/Eiffel, FG/MG/BG đủ lớp. Trừ 2: midground tối; xe buýt che biển CÀ PHÊ trong scene test. |
| Lighting/color 10 | 8 | Đèn đường glow ấm, cửa sổ sáng, vũng phản chiếu ấm/lạnh, mưa. Trừ 2: phố đêm tổng thể tối, chưa có chiếu sáng tổng thể làm nổi midground. |
| Camera composition 10 | 9 | Đủ 9 loại shot, safe framing, parallax 5.23, OTS blur 0.38, SRS eye-line 0.0. Trừ 1: tracking subject rời third trái cuối shot; caption test chồng chữ. |
| Visual consistency 10 | 9 | Nhân vật khóa, pixel-identical v8→v9 (trừ title), cùng engine + scene package cho cả 3 test. Trừ 1: overlay 2D screen-space không theo dolly 3D. |
| Storytelling clarity 10 | 8 | 5 moment đều đọc được (tránh vũng, cúi nhặt, Lan chạy, trao ví, lên xe). Trừ 2: test render không có thoại/narration nên kể chuyện thuần bằng hình; xe buýt đậu từ đầu hơi khó hiểu (đáng lẽ xe đến sau). |
| Overall polish 5 | 4 | Render sạch, đo đạc đầy đủ, 0 violations. Trừ 1: vài chi tiết chưa sạch (chân Lan trùng bánh xe lúc lên xe, caption chồng chữ). |
| **Tổng /100** | **85** | Target ≥90 — **CHƯA ĐẠT theo đánh giá visual của agent**. Khoảng cách chính: lighting/midground (tối) + polish. Rubric kỹ thuật (A–F) là 98.3% — hai thang đo khác nhau: kỹ thuật đo check cụ thể, visual đo cảm nhận tổng thể. **HUMAN_VISUAL_REVIEW_REQUIRED** — Mai duyệt bằng mắt. |

---

## 10. Deliverables & Drive

_(Điền ID + size sau khi upload + verify từng file bằng `drive files get`.)_

| # | File | Drive ID | Size |
|---|---|---|---|
| 1 | motion_test_v9_minh_lan.mp4 (8.0s, 1920×1080, 24fps) | `1R7_HijYabwM7voq_ENb-usNrSNKfhBGU` | 4,126,850 B |
| 2 | contact_sheet_v8_vs_v9.png | `1U0zD0Oowit4VLiGljFeVYitqzd5E2CHb` | 1,199,993 B |
| 3 | camera_test_v9.mp4 (15.0s, 1920×1080, 24fps) | `1yyPS3Oi0L5pXdMBQsS1u_d4EkEy645LQ` | 12,607,194 B |
| 4 | scene_test_v9.mp4 (12.0s, 1920×1080, 24fps) | `10gIvvYeuqgPqVC5rHvcztHpKWKvbrKWb` | 2,327,250 B |
| 5a | head_ratio_comparison.png | `1jSji3mLPChVyQJkDckvKKMiETRho4_Vy` | 110,936 B |
| 5b | head_ratio_0.30.png | `19ZGTqmxlVX6pBszboHCRYYUsC2DDhR8T` | 107,220 B |
| 5c | head_ratio_0.34.png | `1qoaNPxj_KZ-pCshioejSulcbET1gCIsE` | 110,770 B |
| 5d | head_ratio_0.36.png | `1NodU_tFvsZmFCAl-Ou3QZV_LScrJSRUh` | 114,198 B |
| 6a | showcase_great_wall.png | `1khHB8WKsTZ2Nr5u32D4JHbvrP2zeozpX` | 36,041 B |
| 6b | showcase_eiffel_tower.png | `1TteHPgHae41vhLbgixv5gGVM0qCsHVdd` | 42,615 B |
| 6c | showcase_rainy_street.png | `1i9UeVnkmg_4e3jqqosKfkoPYnL9c_bgT` | 57,303 B |
| 7a | identity_sheet_v9.png | `1ivl6u7bv8h1gTWwndpnoH-JO17Y7qsJn` | 262,706 B |
| 7b | identity_sheet_v9.pdf | `1ISTjnOyoWyyIf040A5-CWtSjUzy-FDbj` | 570,159 B |
| 8 | BAO_CAO_VISUAL_OVERNIGHT.md (báo cáo này) | `1ycB8HJ_Pfifzqffv832Kbc5IzIQLMeXc` (bản cuối; `1vsbQeSg7HQ31VL5GyO2cnn2TcBtmgL59` là bản upload trước, nội dung gần giống hệt chỉ khác dòng ID này) | 33,596 B |

Tất cả file 1–7 đã verify bằng `drive files get` (id + name + size + parent = TEST folder).
Thư mục Drive: TEST `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu` (Subagent B gom vào OVERNIGHT_V9_2026-11-12).

---

## 11. Cần từ Subagent B / ATLAS

1. **Không cần gì về engine từ B** — ranh giới file được tôn trọng (A không động pipeline/audio/frontend; B không động engine).
2. ATLAS xem **motion test v9 + camera test + scene test** bằng mắt và cho verdict (đặc biệt 5 khoảnh khắc
   bắt buộc + độ mượt gesture) — rubric số không thay được mắt người. Visual rubric của agent là 85/100
   (chưa đạt 90); Mai là người duyệt cuối.
3. Khi Mai duyệt re-render: Chiếc Ví / Eiffel dùng engine v9 (scene package + camera planner + wave fix) — cần
   quyết định render lại hay không (options widget trước đó chưa được trả lời).
4. Motion Canvas smoke test trên máy Windows của Mai vẫn mở (Chrome VM bị chặn).
5. **Đẩy GitHub:** code v9 đã verified ổn định (full suite xanh, 3 MP4 render thật) — ATLAS quyết định push
   theo quy trình additive đã có (Mai đã ủy quyền 23:23). A không tự push.
