# BÁO CÁO AUDIT ANIMATION v7 — 90% Rubric (RicksClips làm tham chiếu)

**Ngày:** 2026-11-11 · **Trạng thái:** `CHARACTER_ART_REVIEW_REQUIRED` (không tự chấm Creative PASS, không có Master)
**Chỉ thị của Mai:** sửa tiếp với RicksClips làm tham chiếu cho nhân vật và cảnh, cho đến khi kiểm thử góc quay / nhân vật / hoạt ảnh / hiệu ứng đạt 90%; nếu chưa đạt thì báo cáo phải nói rõ còn thiếu gì.
**Kết quả:** rubric v7 đạt **100.0%** (v6: 68.1%), **target_met = True** — nhưng 100% này là điểm trên 48 checks đã định nghĩa TRƯỚC khi sửa (2 checks chưa đo được), không phải tuyên bố video giống hệt RicksClips. Mai vẫn là người phán xét cuối cùng bằng mắt. Các điểm sát ngưỡng và giới hạn còn lại được liệt kê trung thực ở mục 6–7.

---

## 1. Rubric 90% — định nghĩa trước, đo sau

File: `acceptance_loop/audit_animation_v7/rubric_v7.py` (48 checks: A 10, B 12, C 17 incl. C14 mới, D 10).
Overall = trung bình 4 category; mục tiêu ≥ 90% overall VÀ ≥ 85% mỗi category.
Check không đo được thì ghi unmeasured, **không bao giờ tính là pass**.

| Category | v6 baseline | v7 | Thay đổi |
|---|---|---|---|
| **A. Camera angles** (10 checks) | 55.6% (5/9, A9 chưa đo) | **100.0% (10/10)** | +44.4 |
| **B. Character** (12 checks) | 75.0% (9/12) | **100.0% (12/12)** | +25.0 |
| **C. Animation** (17 checks, v6: 16) | 75.0% (12/16) | **100.0% (17/17)** | +25.0 |
| **D. Effects** (10 checks, D2 chưa đo) | 66.7% (6/9) | **100.0% (9/9)** | +33.3 |
| **OVERALL** | **68.1%** | **100.0%** | **+31.9** |

Baseline v6 được đo bằng CÙNG rubric (`rubric_v7_v6.json`, overall 68.1%).
Lưu ý: `measure_character` / `measure_silhouette` đo từ engine đang chạy, nên khi chạy lại rubric v6 sau khi code v7 đã vào, mục B của v6 sẽ hiện 100% — đó là B của code v7, không phải baseline thật. File baseline 68.1% đã được giữ nguyên, không ghi đè.

### 1.1 Từng check v6 FAIL → v7 (14 check v6 FAIL, v7 0 FAIL)

| Check | v6 (FAIL) | v7 (PASS) |
|---|---|---|
| A5 Chiếc Ví v4 re-frame: 0 head-cut | 8/22 shots lỗi | 0/22 |
| A6 Eiffel v5 re-frame: 0 head-cut | 5/14 shots lỗi | 0/14 |
| A7 inserts: 0 nhân vật bị cắt nửa | 7 inserts cắt nửa | 0 |
| A8 reactions fit (0 'do not fit') | 5 shots không vừa | 0 |
| A9 close-up headroom ≥ 5% | chưa đo | min 0.05 — **đúng ngưỡng** (xem mục 6) |
| B6 silhouette IoU Minh–Lan ≤ 0.78 | 0.796 | **0.673** |
| B7 silhouette IoU Minh–Lustig ≤ 0.78 | 0.795 (body 1.0) | **0.747** (body 0.879) |
| B9 identity markers (váy Lan) | váy 37 px (không có váy) | **váy 5951 px** |
| C5 run slip ≤ 5 px (walk→run) | R = 62.4 px | **L = 0.0, R = 0.0** |
| C9 kneel: lean ≤ 55°, đầu ≥ 40% | lean 63°, đầu 0.346 | **lean 52.7°, đầu 0.424** |
| C12 jump trong shot ≤ 70 px | Minh 84.5 px (knee) | **Minh 66.1 px, Lan 64.5 px** |
| C13 kneel foot slip ≤ 5 px | L = 78.4, R = 205.2 px | **L = 0.2, R = 0.2 px** |
| C14 cut continuity ≤ 70 px (MỚI, xem 1.2) | — (v6 không có cut) | **Minh 17.9 px, Lan 0.5 px** |
| D6 FG/MG/BG đủ 3 lớp | FG = 0 boxes | **FG = 5, MG = 7, BG = 9** |
| D9 chữ biển đọc được | 0 px vàng | **943 px vàng** |
| D10 mưa + quầng sáng đèn | mưa 0, glow 0 | **mưa 122 px, glow 21147 px** |

### 1.2 C14 — check mới, phát hiện từ lần render v7 đầu tiên

Lần render v7 đầu tiên đạt 98.5% nhưng C12 FAIL (Minh 234 px ở frame đầu walk) và có một lỗi mà rubric cũ KHÔNG bắt được: bàn chân teleport **327 px** qua cut walk→run, trong khi C5 vẫn PASS (vì C5 chỉ đo trượt khi chân chạm đất, còn chân teleport đang ở trên không) và C12 loại trừ boundary của cut. Đó là lỗ hổng đo lường, không phải thành tích. C14 được thêm vào để đóng lỗ hổng này: jump lớn nhất của bất kỳ joint nào qua cut ≤ 70 px. Sau khi sửa engine (mục 2.2), C14 = 17.9 px (Minh) / 0.5 px (Lan) — PASS.

---

## 2. Đã sửa gì (shared engine only, không hardcode truyện)

### 2.1 Kneel — đầu cao hơn, không còn cúi gập (C9, C13)

`animation/primitives.py` — `kneel_pick`:
- Hip 0.72×u_leg → **0.55×u_leg**, lean 63° → **52.7°**, `head_track` max_angle 0.6 → **0.25** (clamp cũ kéo đầu xuống thêm ~46 px).
- Back-foot tuck 0.30×l_leg → **0.16×l_leg** (ở hip mới, tuck cũ đẩy gối sau xuống 30 px DƯỚI đất; 0.16 cho gối chạm đất đúng 1.2 px).
- Chân đi trên cung nâng (lift arc 0.05H) khi hạ/xuống thay vì lerp dọc đất (v6: trượt 78/205 px → v7: **0.2/0.2 px**).
- **Giới hạn hình học của rig (đã đo bằng toán IK, không làm giả):** đầu ở full kneel chỉ đạt **42.4%** chiều cao đứng (v6: 34.6%). Nâng hip cao hơn nữa thì vai→ví vượt 98% tầm với của tay 0.283H, IK sẽ clamp và tay không chạm ví. 42% là trần của rig hiện tại — muốn đầu cao hơn nữa phải đổi rig (tay dài hơn hoặc kneel kiểu khác), xem mục 7.

### 2.2 Anticipation — 3 bug tìm ra từ lần render đầu (C12, C14)

`animation/primitives.py` — `_locomote` anticipation:

1. **Walk start 234 px:** render pre-warm mọi segment, nên ở frame đầu của walk, rig vẫn đang ở pose pre-warm CUỐI (đứng ở x handover), chân cách stand split ~1000 px. Re-capture cũ (`a < 0.05`) tin pose đó và vung chân 234 px trong 1 frame. **Sửa:** guard — chỉ tin chân được capture khi nó ĐANG ở trên đất (±4 px) VÀ trong vòng 1 step của stand split; chân stale/không đặt thì dùng thẳng stand split.
2. **Cut teleport 327 px:** với run 1.1 s, `t_ant` chỉ 0.165 s nên ở frame run đầu (lt = 0.025) `a = 0.062` — KHÔNG re-capture, run bước từ capture stale của pre-warm (chân ở x bắt đầu walk), IK clamp kéo chân tới (285, 747). **Sửa:** trigger re-capture theo thời gian local `t < 0.05` thay vì `a < 0.05`, để frame thực đầu tiên luôn re-capture dù `t_ant` ngắn.
3. **Chân chụm nhau (FK default):** nhân vật chưa pose có 2 chân chụm dưới hông (cùng x = 500, y = 919.24) — guard cũ chấp nhận vì "gần đất và trong 1 step", làm hỏng test v3 (`test_walk_stance_foot_touches_ground`, xem 2.5). **Sửa:** guard thêm điều kiện 2 chân phải TÁCH nhau (> 0.15×step); chân chụm = pose mặc định chưa đặt, dùng stand split. Spread thực ở cuối segment là 154–208 px, default là 0 px — ngưỡng an toàn.
4. **Run first stride 77 px knee pop (v6: 84.5 px):** `_foot_state` với run (overlap âm) có điểm lift của chu kỳ đầu < 0, nên ở s = 0 chân trái đã ở 23% cú swing — nhảy 62 px khỏi stand split, gối pop 77 px. **Sửa:** swing đầu tiên bắt đầu ở s = 0 (`lift0 = max(s_lift, 0)` cho vị trí; `s_lift` gốc vẫn giữ cho flight detection). Walk (overlap dương) không đổi. Knee max còn **57.3 px** trong test đơn lẻ; trong video full là 66.1 px (xem 3.2).
5. **Settle crossing 72.3 px:** walk_hold đi ~1 step nên cuối travel 2 chân ĐỔI BÊN (foot_l trước, foot_r sau); settle cũ gom foot_l về vạch sau và foot_r về vạch trước — 2 chân bắt chéo nhau 196 px trong 4 frame. **Sửa:** settle gom mỗi chân về vị trí split GẦN NHẤT (tổng quãng đường nhỏ nhất); chân đã ở đúng split (chỉ đổi bên) thì gần như không di chuyển. Handover blend sau đó đổi chân lại về chuẩn trong 0.2 s, peak 60.2 px/frame (dưới ngưỡng 70, xem mục 6).

### 2.3 Silhouette — identity bằng costume, không bằng gait (B6, B7, B9)

`animation/character_art.py` — đúng cách của reference (identity bằng đồ/hair/hat, không phải dáng đi):
- Minh `body_variant="sturdy"`, Lan `body_variant="slim"` + `costume="dress"`, Lustig giữ nguyên (bowler + ria).
- IoU Minh–Lan 0.796 → **0.673**; Minh–Lustig 0.795 → **0.747** (body vẫn 0.879 — 2 nam cùng body theo thiết kế, đúng reference); Lan–Lustig 0.661 → 0.588.
- Váy Lan: 37 px → **5951 px** dưới hông. Limb widths: Minh 16, Lan 12, Lustig 13 (đúng target theo variant). headRatio vẫn 0.332.

### 2.4 Scene — góc phố có thật, không còn hộp trơn (D6, D8, D9, D10)

`renderer25d/scene.py` + `render.py` + motion test scene:
- `Box3D.label`: chữ vàng trên mặt trước (+z), font DejaVu Sans Bold (có dấu tiếng Việt), co lại cho vừa mặt. Biển bus-stop giờ đọc **"TRẠM XE BUÝT"** — 943 px vàng (v6: biển đen trống, 0 px).
- Foreground (v6: 0 box): crate góc phải dưới + lan can góc trái + path strip. Kerb strip + 6 ô cửa sổ sáng (255,200,90) trên 3 mặt tiền + mái hiên. Location signatures 4/8 → **8/8** (building, window, lamp, bench, sign, kerb/path, awning, foreground).
- Mưa: 44 vệt/frame, rơi 19 px/frame, xác định theo frame (không nhấp nháy ngẫu nhiên), 122 px ở dải trời (ngưỡng > 20). Quầng sáng đèn: ellipses ấm (255,190,80) quanh chân đèn + halo ở đầu đèn, 21147 px ấm (ngưỡng > 200).
- Parallax: near 532.4 px vs far 127.9 px, ratio **4.16** (v6: 6.48 — giảm vì near point giờ là crate ở z = 1.5 thay vì điểm đất z = 2.8; vẫn ≥ 2.0). Ground lines: 24083 px sáng (kerb + path + grid).
- Sửa vị trí theo đo projection thực (không đoán): đèn x 4.8 → 4.0 (đầu đèn v6 chiếu ra ngoài frame x = 1978); crate (2.2, 2.8) → (2.2, 1.5) (v6 chiếu ra ngoài frame 2207, 1276); path z 1.8 → 1.0 (đất ở z = 1.8 chiếu dưới frame); lan can z 3.2 → 1.2 (v6 chiếu ra ngoài frame trái −1271).

### 2.5 Camera planner — insert không cắt đầu nữa (A5–A8)

`camera_planner.py` — `safe_frame()` + `apply_camera_safe()` (đã có từ đầu vòng v7, chứng minh ở mục 4):
- Thử scale đã plan; nếu subject không vừa thì bước XUỐNG thang (3.4→2.6→1.6→1.0). Mọi nhân vật KHÁC phải hoàn toàn TRONG hoặc hoàn toàn NGOÀI crop (không cắt nửa) — sửa bằng cách dịch crop để bao trọn hoặc đẩy hẳn ra, nếu không thì zoom out. Type shot giữ nguyên, scale áp dụng ghi lại.
- **Lỗi đã sửa trong rubric (không phải engine):** `new_frame_fn` giải nén sai `safe_frame` — hàm này trả về `(safe_shot, safe_focus, notes)`, không phải `(issues, focus, scale)`; bản đầu trả notes list làm "scale" và crash `framing_check`. Đã sửa: unpack đúng, re-validate shot đã sửa bằng cùng bộ lọc real-defect như baseline, và note "NO SCALE FIXES" được đưa lên thành issue (không nuốt). Đã kiểm chứng baseline v6 không đổi sau refactor (A 55.6 / C 75.0 / D 66.7 giữ nguyên).

### 2.6 Hồi quy — test suite

- **261 ai_clip_studio + 11 youtube_16x9 = 272 tests, 0 fail.**
- Mới: `tests/test_animation_v7.py` giờ 24 tests (+5 so với 19 ban đầu): 3 anticipation stale-capture, 1 run first-stride, 1 settle nearest-split.
- `test_animation_v6.py`: bound lean kneel 55–70° → **45–55°**.
- **Hồi quy v3 đã bắt được 1 lỗi có sẵn:** `test_walk_stance_foot_touches_ground` FAIL cả với code v7 cũ (chân 919.24 thay vì 920) — lỗi này có từ khi v7 thêm anticipation capture, không phải do fix lần này; đã sửa bằng split guard ở 2.2(3). Không có test nào bị sửa ngưỡng để cho qua.

---

## 3. Proof — motion test v7 (render thật bằng code, không AI video)

- **File:** `motion_test_v7_minh_lan.mp4` — **8.0 s, 192 frames, 1920×1080, 24 fps, 4,054,405 bytes.**
- Cùng 6 động tác, cùng timing/camera/world với v5/v6 (walk 0–2.1 s, run 2.1–3.2 s, kneel_pick 3.2–4.6 s, walk_hold 4.6–5.7 s, handover 5.7–6.9 s, wave 6.9–8.0 s) để so sánh trực tiếp từng frame.
- **Walk→run là CUT, không blend** (theo reference: locomotion inserts được cắt, không blend). Các boundary khác blend 0.2 s snapshot.
- Render lại **3 lần** (mỗi lần ~13 phút): lần 1 lộ C12 234 px + teleport cut 327 px; lần 2 sửa anticipation nhưng lộ knee pop 77 px + settle crossing 72.3 px; lần 3 (final) sửa cả 2. File MP4 hiện tại là lần 3.

### 3.1 v7 measurements — mọi chỉ số motion (từ `audit_v7_traj.json`)

| Metric | v6 | v7 |
|---|---|---|
| Facing-vs-travel (backwards frames) | 0 | **0** (walk dx 445, run dx 348) |
| Knees behind line (walk/run/walk_hold) | 0 frames | **0 frames** (worst offset 0.0 px) |
| Arms contralateral (walk) | 41/0/10 | **41/0/10** |
| Arms contralateral (run) | 19/2/5 (v6 run) | **21/1/4** |
| Foot slide walk | L 0.2 / R 0.0 px | **L 0.2 / R 0.0 px** |
| Run slip (walk→run) | R 62.4 px | **L 0.0 / R 0.0 px** |
| Cadence | 81/min | **81/min** |
| Bob | 3.6 px | **3.6 px** |
| Run flight | 3/26 frames | **10/26 frames** |
| Kneel lean / head / back-knee / hold | 63° / 0.346 / 1.0 px / 9 fr | **52.7° / 0.424 / 1.2 px / 9 fr** |
| Kneel foot slip | L 78.4 / R 205.2 px | **L 0.2 / R 0.2 px** |
| Wave elbows (Minh/Lan) | 4.4 / 52.5 px/fr | **4.4 / 52.5 px/fr** |
| Lan idle (walk+run) | 37.8 px | **30.5 px** |
| Max within-shot jump | 84.5 px (knee) | **66.1 px (foot_l run, t 2.50–2.54)** |
| Cut jump walk→run (C14) | — (blend, 62.4 px slip) | **Minh 17.9 px, Lan 0.5 px** |

### 3.2 Đọc frame bằng mắt (đã xem trực tiếp)

- **Frame 0:** Minh đứng đúng split (chân 27/223, y 892) — không còn chân lơ lửng ở (435, 688) như lần render đầu. (Lưu ý nhỏ: đầu Minh chạm mép trái frame ~8 px vì bắt đầu ở x = 125 — giống v5/v6, xem mục 7.)
- **Frame 24 (walk):** biển "TRẠM XE BUÝT" đọc được, cửa sổ sáng, mưa rơi, quầng sáng đèn, kerb/path, crate + lan can tiền cảnh, váy Lan rõ.
- **Frame 62 (run):** lean về trước, chân trụ thẳng, chân swing gập gối về trước.
- **Frame 96 (kneel):** quỳ gối, tay chạm ví, đầu cao hơn v6 rõ rệt — đọc là "quỳ nhặt đồ", không còn như "cúi gập".
- **Frame 150–178:** handover + wave, Lan váy xanh, cả 2 vẫy tay.

---

## 4. Proof — shot/framing test (planner fix, không render lại video dài)

- **Input:** danh sách shot Chiếc Ví v4 (22) + Eiffel v5 (14) = 36 shots, reconstruct như audit v6.
- **Phương pháp:** mỗi shot lỗi render 2 crop từ CÙNG 1 frame thật của motion test v7 (frame 24/96/150 theo scene): BEFORE = planner cũ (`validate_framing` shift-only + `apply_camera` đúng scale plan); AFTER = v7 (`safe_frame` + `apply_camera_safe`). Quyết định framing lấy từ chính `old_frame_fn` / `new_frame_fn` của rubric nên 2 bên khớp nhau hoàn toàn.
- **Kết quả: 13 shots lỗi dưới planner cũ (8 Chiếc Ví + 5 Eiffel — đúng audit v6) → 13/13 sạch sau `safe_frame`, 0 còn lỗi.**
  - 12 zoom out: 7 inserts 3.4→1.6, 5 reactions 2.6→1.6. 1 medium (1.6→1.6) sửa bằng shift.
  - Headroom sau sửa: min **0.05** (2 reaction Eiffel đúng ngưỡng — do planner enforce tối thiểu 5%, xem mục 6), max 0.808.
- **KHÔNG re-render Chiếc Ví v4 / Eiffel v5** trong vòng này (đúng giới hạn). 2 video đó vẫn còn backward knees + lỗi framing cũ trong file MP4.

---

## 5. Files — deliverables (đã upload Drive, xem mục 8)

| File | Nội dung | Local |
|---|---|---|
| `motion_test_v7_minh_lan.mp4` | Motion test v7 final, 8.0 s / 1920×1080 / 24 fps | `motion_test_v7/` |
| `contact_sheet_v6_vs_v7.png` | So sánh v6 vs v7, 6 động tác | `motion_test_v7/` |
| `shot_test_v7_before_after.png` | 13 shots lỗi, before/after | `shot_test_v7/` |
| `BAO_CAO_AUDIT_ANIMATION_V7.md` | Báo cáo này | `motion_test_v7/` |
| `rubric_v7.py`, `rubric_v7_v6.json`, `rubric_v7_v7.json` | Rubric + baseline + kết quả | `audit_animation_v7/` |
| `render_motion_test_v7.py`, `audit_v7_traj.json`, `shot_report.json`, `motion_report.json` | Script render + traj + report | `motion_test_v7/` |
| `run_shot_test_v7.py`, `shot_test_report.json`, `headroom.json` | Shot test | `shot_test_v7/` |

Code engine (shared only): `ai_clip_studio/animation/primitives.py` (`_locomote` anticipation guard + `_foot_state` lift0 + settle nearest-split), `animation/character_art.py` (Minh sturdy, Lan slim+dress), `renderer25d/scene.py` + `render.py` (`Box3D.label`), `camera_planner.py` (`safe_frame` — đã có từ đầu vòng). **Không push GitHub trong vòng này (parent push sau).**

---

## 6. Những điểm sát ngưỡng — đọc kỹ trước khi kết luận 100%

100% là điểm trên các check đã định nghĩa, với các lưu ý sau (không giấu):

- **A9 headroom = 0.05, đúng ngưỡng.** 2 reaction Eiffel có headroom đúng 0.05 (tối thiểu planner enforce). PASS theo luật ≥ 0.05, nhưng không có biên. Nếu Mai muốn headroom tối thiểu cao hơn (vd 8%), 2 shots này sẽ FAIL và planner phải enforce ngưỡng mới.
- **C12 = 66.1 px / 70 px (Minh), 64.5 px (Lan).** Jump lớn nhất giờ là bước chạy nhanh (foot_l ở t 2.50–2.54, chân đang swing trên không) và khuỷu tay Lan khi vẫy — đều là chuyển động nhanh liên tục, không phải teleport. Biên chỉ ~4–6 px. Nếu ngưỡng hạ xuống 60 px, 2 chỗ này FAIL.
- **Handover blend đổi chân lại: peak 60.2 px/frame.** Walk_hold kết thúc chân đổi bên (đúng split nhưng ngược), handover `standing()` đổi lại về chuẩn trong blend 0.2 s. Đây là chuyển động mượt (smoothstep, 5 frames), không phải pop, nhưng là điểm nhanh nhất ở boundary đó. Muốn hết hẳn thì `plant_feet`/`standing()` phải giữ nguyên arrangement chân thay vì ép foot_l sau — chưa làm trong vòng này.
- **D2 chưa đo được (unmeasured, không tính pass).** Code renderer CÓ vẽ contact shadow dưới box (`_draw_contact_shadow`), nhưng ở cảnh đêm, nền đất tối + kerb/path/glow kề bên nên không tách được shadow bằng ngưỡng brightness (thử đo: band dưới bench sáng HƠN nền tham chiếu vì dính kerb/glow). Cần render có/không shadow rồi diff, hoặc đo ở cảnh ngày — để vòng sau.
- **Mưa thưa ở 14/192 frames.** Mưa ở dải đo (y 20–100) dao động 76–160 px theo frame (trung bình 122.8); 14 frame dưới 100 px (tệ nhất 76 px). Frame rubric đo (f0024) là 122 px — PASS. Mưa vẫn nhìn thấy trong video, nhưng mật độ không đều.
- **Insert sau zoom-out thành medium.** 7 inserts 3.4→1.6: không còn cắt đầu, nhưng ví/đồ vật nhỏ lại trong frame (đánh đổi có chủ ý: không cắt đầu quan trọng hơn insert chặt). Nếu Mai muốn insert vẫn chặt mà không cắt đầu, cần planner đặt lại vị trí subject (dời nhân vật) thay vì chỉ zoom out — chưa làm.

---

## 7. Giới hạn còn lại — trung thực (không làm giả)

1. **Kneel đầu 42% là trần hình học của rig.** Tay 0.283H không với tới ví nếu hip cao hơn. Muốn đầu cao hơn: tay dài hơn, hoặc kneel kiểu khác (gối trước chạm đất thay vì gối sau), hoặc hạ ví lên bệ. Cần quyết định thiết kế, không phải fix bug.
2. **Silhouette tĩnh Minh–Lustig body IoU vẫn 0.879.** 2 nam cùng body theo thiết kế (đúng reference: identity bằng costume/hat/hair). Phân biệt khi đứng yên chủ yếu nhờ mũ bowler + ria (Lustig) vs tóc + áo xanh đậm (Minh). Muốn tách hơn nữa: đổi màu/tone áo, thêm phụ kiện khác biệt rõ hơn (cà vạt, áo khoác).
3. **Môi trường vẫn là hộp 3D đơn giản** (dù đã có cửa sổ sáng, biển chữ, kerb, tiền cảnh). Chưa có: texture/brick/tile thật, cây/cột điện chi tiết, người nền, xe cộ. Parallax ratio 4.16 (v6: 6.48) — vẫn tốt nhưng near point giờ gần hơn.
4. **Mái hiên (awning) trông như thanh đỏ lơ lửng** ở mép trên frame, đầu trái có mặt bên tam giác lạ. Thêm màu nhưng chưa đẹp. Cân nhắc bỏ hoặc vẽ lại dạng mái vòm.
5. **Frame 0: đầu Minh chạm mép trái ~8 px** (bắt đầu ở x = 125, đầu rộng 266 px). Giống v5/v6. Motion test là character study nên chấp nhận được, nhưng video thật không nên bắt đầu nhân vật sát mép như vậy.
6. **Chiếc Ví v4 / Eiffel v5 CHƯA re-render** — backward knees + framing cũ vẫn nằm trong 2 file MP4 đó. Cần re-render sau khi Mai duyệt v7 (và sync rig copy đóng băng của Eiffel v5).
7. **D2 chưa đo được** (xem mục 6). **A9/C12 sát ngưỡng** (xem mục 6).
8. **Không có camera chuyển động trong motion test** (camera cố định theo reference — đúng, không phải thiếu sót; nhưng tracking/OTS/SRS chưa được proof bằng video, chỉ bằng planner).
9. **Chưa có so sánh walk-cycle trực tiếp với frame RicksClips** (kênh không có walk cycle dài để so; đã dùng 6 video làm reference định tính).

---

## 8. Verdict — cần Mai quyết

- **Rubric v7: 100.0% (A 100 / B 100 / C 100 / D 100), target ≥ 90% ĐẠT.** Mọi check đã định nghĩa đều pass, 1 check chưa đo được (D2).
- **Nhưng:** 100% rubric ≠ video giống RicksClips. Rubric đo những gì đo được bằng code; cảm nhận "có giống không" chỉ Mai xem mới biết. **Status giữ `CHARACTER_ART_REVIEW_REQUIRED`. Không tự Creative PASS. Không Master.**
- **Đề nghị Mai xem:** motion test v7 MP4 (đặc biệt walk start, cut walk→run, kneel, và cảnh đêm) + contact sheet v6-vs-v7 + shot test before/after, rồi cho biết: (a) đã ưng chưa, (b) nếu chưa thì chỗ nào còn chưa giống, (c) có duyệt re-render Chiếc Ví / Eiffel bằng engine v7 không.
- **Nếu Mai duyệt v7:** bước tiếp theo là re-render Chiếc Ví (bằng engine v7 + `safe_frame`) và Eiffel full Vietnamese, rồi prototype 2.5D 12–15 s (vẫn đang chờ duyệt design sheet v4).
- **Nếu Mai chưa ưng:** vòng sau ưu tiên (theo mục 7): kneel kiểu mới / tay dài hơn (đầu cao hơn 42%), silhouette nam tách rõ hơn, D2 đo bằng render diff, mưa đều hơn, và/hoặc headroom tối thiểu cao hơn.

---

## Phụ lục — tham chiếu nhanh

- Repo làm việc: `~/workspace/video-16x9-v2/` (additive, không sửa code gốc V5.1).
- Test: `PYTHONPATH=~/workspace/video-16x9-v2 python3 -m unittest discover -s ai_clip_studio/tests` → **261 OK**; `youtube_16x9/tests` → **11 OK**. Tổng **272, 0 fail**.
- Drive: xem ID đã verify ở cuối báo cáo này (upload sau khi viết báo cáo — cập nhật bên dưới).
- Drive (đã verify id + size + parent, 2026-11-11):
  - Motion test v7 MP4: `1M00ThAgLYZmWHiEYOTVfOa_lbgHRQSjX` — `motion_test_v7_minh_lan.mp4`, 4,054,405 B, TEST folder.
  - Contact sheet v6-vs-v7: `19DK0bS9lrO7urlx8Gb4TgzWN7G1ty1iz` — `contact_sheet_v6_vs_v7.png`, 1,220,834 B, TEST folder.
  - Shot test before/after: `1wvArGcXnaQA9R8HMF7XJUu4MJGGAP2Y2` — `shot_test_v7_before_after.png`, 975,226 B, TEST folder.
  - Báo cáo này (TEST): `19JxE2FLfx5BUdqT7Al1GRz3co_GsETZP` — 23,132 B.
  - Báo cáo này (Drive root): `1uJvJAXPDBFW-4qcURYg3diM5ZLtVgA84` — 23,132 B.
