# BÁO CÁO KIỂM THỬ THAM CHIẾU — ANIMATION / GÓC QUAY / NHÂN VẬT / ĐỊA ĐIỂM
## Motion test v4 → v5 (engine v5) — so với phong cách RicksClips

- Ngày: 2026-11-11
- Trạng thái cuối: **CHARACTER_ART_REVIEW_REQUIRED** — chờ Mai xem motion test v5 + báo cáo này.
- Không Master, không tự tuyên bố Creative PASS. Đây là báo cáo kiểm thử tham chiếu, không phải chứng nhận chất lượng.
- Motion test v5: `motion_test_v5_minh_lan.mp4` — 8,0 s, 192 frame, 1920×1080, 24 fps, 2.768.179 byte.
- Contact sheet trước/sau: `contact_sheet_v4_vs_v5.png` (6 động tác, cùng thời điểm, v4 trái / v5 phải).
- Regression: **228/228 test pass** (217 ai_clip_studio + 11 youtube_16x9), trong đó 26 test mới cho engine v5.

---

## 1. PHƯƠNG PHÁP ĐO (không chấm bằng cảm tính)

Mọi kết luận dưới đây đều đo bằng code trên quỹ đạo khớp thật, không phải nhìn rồi đoán:

- **Replay quỹ đạo v4:** chạy lại đúng các hàm pose của `render_motion_test_v4.py`, ghi vị trí mọi khớp từng frame (24 fps) vào `audit_v4_traj.json` (GROUND_Y=892, CHAR_H=783).
- **Replay quỹ đạo v5:** `render_motion_test_v5.py` ghi `audit_v5_traj.json` cùng format trong lúc render.
- **Đo bằng `measure_v5.py`:** trượt chân khi "đặt", độ dài sải, nhịp bước, bob (nhún thân), flight phase khi chạy, góc gập lưng, tay giữ ví bao nhiêu frame, trục + tần số vẫy tay, độ dịch chuyển của nhân vật đứng yên, jump lớn nhất trong 1 frame.
- **Silhouette:** render 3 nhân vật (Minh / Lan / Lustig) đen hoàn toàn (không màu, không mặt), tính IoU mặt nạ.
- **Góc quay:** trích 15 frame giữa các shot trong Chiếc Ví v4 + Eiffel v5, xem từng frame; kiểm tra nhân vật có bị cắt mép không.
- **Tham chiếu RicksClips:** tìm kiếm công khai không ra phân tích walk-cycle riêng của kênh; các nguyên tắc dùng để đối chiếu là nguyên tắc walk-cycle chuẩn (5 tư thế chính Contact–Down–Passing–Up–Contact, chạy khác đi ở lean + flight phase, thân thấp nhất lúc chạm đất) — kết luận dựa trên số đo của mình, không dựa trên tìm kiếm.
- **Xem frame thật:** f0024 (đi), f0062 (chạy), f0096 (cúi nhặt), f0125 (đi bộ cầm ví), f0151 (trao ví), f0178 (vẫy tay) của cả v4 và v5.

---

## 2. BẢNG AUDIT TRƯỚC / SAU (từng hạng mục)

### 2.1. Đi bộ (walk)

| Chỉ số | v4 (trước) | v5 (sau) | Chuẩn tham chiếu |
|---|---|---|---|
| Chân "đặt" trượt bao nhiêu | chân trái 481,3 px, chân phải 525,5 px trong lúc "đặt" (18/43 và 28/43 frame) — **đi như trượt băng / moonwalk** | **0,3 / 0,3 px** — chân đặt đúng 1 điểm, không trượt | chân đặt chắc, không trượt |
| Độ dài sải chân | ~56 px (7,1% chiều cao 783) — bước nhỏ li ti | **125,5 px** (16% chiều cao) | 0,35–0,45 × độ dài chân (~118–151 px) |
| Nhịp bước | ~234–267 bước/phút — bước nhanh như chạy tại chỗ | **115 bước/phút** | 100–120 bước/phút |
| Nhún thân (bob) | **NGƯỢC**: thân CAO nhất đúng lúc chân chạm đất; biên độ 10 px (1,3% chiều cao); **0 frame** có cả 2 chân chạm đất cùng lúc (không có double support) | **ĐÚNG CHIỀU**: thân thấp lúc chạm đất, cao lúc mid-stance (+7,6 px, đo lại +9,6 px ở bản render cuối); double support có thật | thân thấp nhất lúc heel-strike, cao nhất lúc mid-stance, biên độ ~5% độ dài chân |
| Tay đung đưa | ngược pha đúng (corr = −1,00) nhưng khuỷu cố định 0,25 rad — tay cứng | ngược pha, **khuỷu gập thêm khi tay vung về trước** | tay thả lỏng, khuỷu thay đổi theo nhịp |
| Anticipation / follow-through | không có — bước bắt đầu đột ngột, dừng đột ngột | **crouch 0,2 s trước khi bước** (chân giữ nguyên vị trí), **settle 0,2 s khi dừng** (chân đóng băng ở tư thế bước dở — tư thế dừng tự nhiên) | có lấy đà trước, có settle sau |
| Easing | tốc độ đều đều (phase gắn với x đã smoothstep → bước không đều: chân trái nhấc ở frame 14, 21, 29, 41) | **ease-in/out 15% đầu/cuối, giữa tuyến tính**; bước cách đều trong không gian | bước đều, không robot |

**Nguyên nhân gốc (code):** `walk_to` cũ đặt mục tiêu chân x = x ± 65·sin(phase) với phase gắn với x — chân đang "đặt" vẫn bị kéo lùi ~75 px mỗi bước trong khi thân tiến 55 px. V5 định nghĩa bước **trong không gian**: chân chạm đất tại 1 điểm cố định, giữ nguyên cho tới khi nhấc lên; thân đi với tốc độ không đổi.

### 2.2. Chạy (run)

| Chỉ số | v4 | v5 |
|---|---|---|
| Flight phase (cả 2 chân rời đất) | **0/24 frame** — `run_to` chỉ là `walk_to` + nghiêng thân 0,22 → trông như đi nhanh | **4/26 frame** |
| Sải / lean | sải như đi bộ | sải dài hơn (stride 0,22H), lean 0,22, hông nhô cao hơn khi bay |

### 2.3. Cúi nhặt ví (bend_pick)

| Chỉ số | v4 | v5 |
|---|---|---|
| Gập lưng | tối đa 71°, **gối thẳng 0,0** (chỉ cong qua IK vì hông tụt 222 px = 93% độ dài chân — gần như ngồi bệt xuống đất) | **77,3°**, hông tụt **168,6 px (50% độ dài chân)** — squat thật, gối gập |
| Đầu có nhìn xuống ví không | `head_look` kẹt ở giới hạn 0,6 suốt | **đầu track theo ví** (đã sửa bug `head_track`: góc cũ dùng `atan2` thô nên đầu đảo ±60 px/frame khi qua đường thẳng đứng của mục tiêu) |
| Tay giữ ví | chạm ví chính xác (0,9 px) nhưng chỉ **3 frame** trong 15 px — chạm thoáng qua, không phải cầm | **9 frame liên tục** trong 15 px; sau khi nhặt, ví đi theo tay (offset cố định 17,2 px) |

**Lưu ý thẳng thắn:** 77° là mức **hình học bắt buộc** cho rig này (tay chỉ dài 0,283H; gập 40–50° như đề xuất ban đầu thì tay không thể chạm đất — đã kiểm chứng bằng IK clamp). Trên frame f0096 tư thế đọc được là "cúi sâu nhặt ví", tay chạm ví đúng, đầu cúi xuống ví — nhưng trông hơi cực đoan, gần như nằm ngang. Đây là giới hạn của tỷ lệ rig, không phải bug; muốn cúi tự nhiên hơn cần biến thể "quỳ gối" hoặc tay dài hơn trong tư thế cúi (việc tương lai, không làm trong đợt này).

### 2.4. Trao ví (handover)

| Chỉ số | v4 | v5 |
|---|---|---|
| Hai tay gặp nhau | đúng điểm (1308,328)/(1312,329), ví ở (1308,342) trong khung ví 76×50 | vẫn đúng; **không còn teleport**: v4 tay phải nhảy 170,4 px khi bắt đầu handover (tay đặt y = chiều cao gặp nhau ngay frame đầu); v5 `give_to`/`reach_to`/`point_at` **lerp cả x và y từ vị trí tay hiện tại** |

### 2.5. Vẫy tay (wave)

| Chỉ số | v4 | v5 |
|---|---|---|
| Trục vẫy | **x không đổi** (1225 Minh / 1615 Lan); y dao động ±21 px | **x dao động ±22 px, y = 0** — lắc ngang đúng nghĩa |
| Tần số | **3,3 Hz** (4 chu kỳ trong 1,2 s) — vẫy gắt như quạt | **1,85 Hz** — vẫy chào thân thiện |
| Cách vẫy | tay đặt x = hx+80 cố định, y lắc theo sin | **giơ lên 1 lần (0,5 s) rồi mới lắc ngang**, khuỷu gập 0,6 để cẳng tay xoay; bắt đầu từ vị trí tay hiện tại (không teleport) |

Trên frame f0178 cả 2 nhân vật đều giơ tay vẫy rõ, ngón tay xòe, mặt cười — khác hẳn v4 (tay gần như ở bên hông).

### 2.6. Đứng yên / idle

| Chỉ số | v4 | v5 |
|---|---|---|
| Lan trong lúc Minh đi/chạy (2,8 s) | **tổng dịch chuyển khớp = 0,000** — tượng đá | **37,8 px** — thở (~15 lần/phút), chuyển trọng tâm (~12 s/chu kỳ), đầu khẽ xoay; đỉnh < 2 px/frame (bình tĩnh, không bồn chồn) |

### 2.7. Nhảy khung (teleport) ở biên đoạn

| Vị trí | v4 | v5 |
|---|---|---|
| Lớn nhất | tay trái **238,8 px** (bắt đầu cúi), tay phải 179,2 px (đứng lên), 170,4 px (handover), 107,8 px (chạy→cúi), 100,4 px (handover→vẫy) | **87,8 px** — khuỷu phải trong lúc giơ tay vẫy nhanh; **liên tục, không phải teleport** (profile vận tốc mượt, không spike). Tay trái Minh 132 px ở settle của run (bản render v5 đầu tiên) đã được sửa bằng cách lerp tay/khuỷu/bob ở anticipation/settle |
| Độ dài xương | sai lệch tối đa **0,01 px** / 192 frame (đúng) | vẫn **0,01 px** — rig không bị phá |

### 2.8. Góc quay (Chiếc Ví v4 + Eiffel v5 + motion test)

| Vấn đề | Trước | Sau (đợt này) |
|---|---|---|
| Loại shot | mỗi video chỉ 5 loại (establishing/medium/object_insert/reaction/tracking); **không có face close-up, extreme close-up, OTS**, dù báo cáo ghi `has_close_up: true` | Chưa render lại video dài trong đợt này — **lỗi này vẫn còn trong Chiếc Ví v4 / Eiffel v5**. Đã thêm `CameraPlanner.validate_framing()` vào engine: kiểm tra đầu/chân/mép của mọi nhân vật trong crop, trả về vị trí focus đã sửa; nhân vật rộng hơn crop thì báo "cần zoom-out" (không sửa được bằng cách dịch khung). Có test. Video dài sẽ dùng validator này khi render lại. |
| Nhân vật bị cắt | Lan bị cắt nửa người ở mép phải (CV f400); người chia bài bị cắt nửa (Eiffel f152); đầu Minh bị cắt trong object_insert (CV f166); tay Lustig bị cắt ở mép trái (Eiffel f490); shot reaction Eiffel f385 là bức tường nâu trống lớn | Validator trên ngăn các lỗi này tái diễn ở mức code. Trong motion test v5: nhân vật đủ lớn (~73% khung), không ai bị cắt mép (đã xem frame). |
| Camera | cả 2 video dùng "camera" kiểu crop-by-scale (1,0/1,6/2,6/3,4), không phải camera 3D di chuyển | Motion test v5 vẫn dùng camera tĩnh theo thiết kế; parallax đã chứng minh bằng proof frame riêng (foreground ~435 px/bước vs background ~66 px/bước, ~6,6×) — chưa tích hợp camera di chuyển vào motion test. |
| Bố cục motion test | biển trạm nằm ngay sau đầu Lan (đọc như mũ đen); ghế cắt ngang ống chân Lan; nhà quá tối/to với bóng lớn; cột đèn nửa ngoài mép trái | **Đã sửa trong script render v5:** nhà nhỏ/sáng/xa hơn (z −11..−14), biển dời ra giữa-phía sau (0,2; 2,7; −2,0), ghế dời xa (2,6; 0,22; −2,5), đèn dời sang phải (4,8; −1,5). Frame f0024/f0178 xác nhận. Còn lại: cột đèn vẫn chạm mép phải (đạo cụ nền, không phải nhân vật); nhà vẫn là hộp trơn chưa có cửa sổ sáng — motion test cố ý giữ gọn. |

### 2.9. Nhân vật — có đặc trưng riêng không?

| Kiểm tra | Kết quả |
|---|---|
| Silhouette tĩnh (đen hoàn toàn, H=560) | IoU Minh–Lan **0,812**, Minh–Lustig **0,811** (thân 0,885), Lan–Lustig 0,682. Không màu thì Minh vs Lan chỉ khác tóc dài; Minh vs Lustig chỉ khác mũ bowler + ria (đầu IoU 0,000, thân 0,885). **Nói thẳng: silhouette tĩnh vẫn chưa đủ phân biệt** — thân hình 3 nhân vật dùng chung 1 template. |
| Đã bổ sung gì | **Tham số gait riêng theo template** (không hardcode tên nhân vật): nam sải 0,16 / tay 0,45 / lean 0,08; nữ 0,145 / 0,32 / 0,05; trẻ em 0,13 / 0,55 / 0,06; người già 0,12 / 0,25 / 0,12; Lustig override sải 0,15 + lean 0,12 (swagger). Cách đi giờ khác nhau theo nhân vật — nhưng đây là đặc trưng **động** (chỉ thấy khi nhân vật di chuyển), silhouette tĩnh vẫn giống nhau. Cần thêm khác biệt hình thể/tư thế đứng để phân biệt khi đứng yên — việc tương lai. |
| Mũ tóc đen template nam | Đã đo lại: mũ cao **0,23 đường kính đầu** (ước đoán "~1/3" trước đây là quá cao). **Đã sửa: mỏng còn 0,14 đường kính đầu** (chord 0,55→0,72, đường tóc cong bow 0,12; 0,28r ở 2 bên, 0,16r ở giữa). Đầu giờ chủ yếu trắng, gần ảnh tham khảo hơn. Mũ tóc vẫn là đặc trưng nhận diện của nam (khác tóc dài của Lan, mũ bowler của Lustig) — giữ lại ở dạng mỏng này. |
| Biểu cảm ngạc nhiên | Đã làm mềm: eye_h 1,60→1,45; eye_w 1,30→1,15; mouth_open 1,00→0,85; mouth_w 0,85→1,00. |
| Thân hình | Đo lại: thân v4 trên 0,0721H vs tham khảo 0,0685H, dưới 0,0876 vs 0,0866 — hình học đúng; cảm giác "hình chữ nhật nặng" là do **tô đặc**, không phải hình dáng. Không đổi hình học thân trong đợt này. |

### 2.10. Địa điểm — có đặc trưng riêng không?

| Bối cảnh | Đánh giá |
|---|---|
| Phố mưa đêm (Chiếc Ví v4) | **Đạt** — có dấu hiệu riêng: nhà có cửa sổ sáng, đèn đường, mưa, biển + ghế trạm xe buýt, xe buýt. Nhưng cùng 1 góc phố dùng cho cả 4 cảnh; biển hiệu **trống** (không chữ). |
| Trạm xe buýt / Sân ga / Công viên | Engine cũ chỉ có 5 loại nền với đạo cụ chung chung. **Đã bổ sung:** `LOCATION_SIGNATURES` — mỗi loại ≥ 3 đạo cụ nhận diện; `SIGN_TEXT` mặc định (trạm "TRẠM XE BUÝT", ga "SÂN GA", công viên "CÔNG VIÊN"); `_sign_board` giờ vẽ chữ thật (DejaVuSans-Bold, co vừa khung); `_shop_awning` mới cho phố đêm. Có test (≥3 đạo cụ/loại, nền khác nhau, chữ trên biển có pixel thật). |
| Paris / Eiffel (v5) | Có lattice tháp, biển "GARE · PARIS", tàu đỏ, nội thất có tháp ngoài cửa sổ — đạt. (Phụ đề tiếng Anh trong v5 vẫn là lỗi ngôn ngữ đã biết, không thuộc đợt này.) |
| Motion test v4 → v5 | v4 trống theo thiết kế (trời + lưới). v5 có nhà/biển/ghế/đèn nhưng **nhà vẫn là hộp trơn** — cố ý giữ gọn để nhân vật làm trung tâm; chi tiết giàu (cửa sổ sáng, mái hiên) nằm ở `environment_art.py` dùng cho video dài, chưa đưa vào motion test. |

---

## 3. DANH SÁCH SỬA TRONG CODE (chỉ engine dùng chung, không hardcode truyện)

Tất cả trong `~/workspace/video-16x9-v2/ai_clip_studio/`:

- **`animation/primitives.py` — viết lại `_locomote` (walk/run):** bước định nghĩa trong không gian (chân đặt tại điểm cố định, không trượt); root tốc độ không đổi; bob thấp lúc chạm đất / cao lúc mid-stance; tay ngược pha + khuỷu gập khi vung trước; anticipation crouch 0,2 s (chân giữ nguyên) + settle 0,2 s (chân đóng băng ở tư thế bước dở, tay/khuỷu/bob lerp từ giá trị cuối hành trình — sửa lỗi snap 132 px ở bản v5 đầu); `run_to` dùng gait run (sải dài, flight phase, hông nhô). **Sửa 2 bug phát hiện khi render v5:** (1) offset chân anticipation bị ngược làm 2 chân hoán đổi vị trí (trượt 126 px); (2) settle kéo chân về giữa làm trượt thêm.
- **`animation/primitives.py` — `wave` viết lại:** giơ 1 lần (0,5 s) rồi lắc ngang ±22 px ở 1,8 Hz, khuỷu gập 0,6; bắt đầu từ vị trí tay hiện tại.
- **`animation/primitives.py` — `bend_pick` mới:** stoop + squat (hông tụt 50% chân, gập 77°), 4 pha anticipate 12% / hạ 12–50% / giữ 50–65% / đứng lên 65–100% (đứng lên được chia dài nhất); tay chạm mục tiêu ở u=0,50 và giữ, rồi nâng lên 60 px khi đứng dậy; đầu track theo vật. `idle` mới (thở, chuyển trọng tâm, đầu khẽ xoay). `give_to`/`point_at`/`reach_to` lerp cả x và y từ tay hiện tại (sửa teleport 100–180 px). `snapshot`/`apply_snapshot` — blend ở biên đoạn; sửa bug target None (khuỷu Lan nhảy 147,8 px ở biên handover→wave).
- **`animation/rig.py`:** `GAIT_DEFAULT` / `GAIT_RUN` (stride, arm_amp, lean, bob, lift, overlap, flight); `Stickman(gait=...)`; sửa `head_track` (góc cũ `atan2` thô làm đầu đảo khi qua đường thẳng đứng của mục tiêu → clamp `wrap(angle − lean)` trong ±0,6); bob cũ `10·|cos|` đảo ngược → `10·|sin|`.
- **`animation/character_art.py`:** gait riêng theo template (nam/nữ/trẻ/già) + override Lustig; mũ tóc mỏng còn 0,14 đường kính đầu; biểu cảm ngạc nhiên làm mềm.
- **`animation/environment_art.py`:** `LOCATION_SIGNATURES`, `SIGN_TEXT`, `_sign_board(text)`, `_shop_awning`, `draw_layered_background(..., sign_text=None)`.
- **`camera_planner.py`:** `CameraPlanner.validate_framing()` — kiểm tra đầu/chân/mép nhân vật trong crop, sửa focus, báo zoom-out.
- **`animation/__init__.py`:** export `GAIT_DEFAULT`, `GAIT_RUN`.

**Test mới — `ai_clip_studio/tests/test_animation_v5.py` (26 test):** chân đặt không trượt (< 2 px); sải/nhịp bước (100–130/phút); bob đúng pha (so sánh trung bình, không so frame đơn — lấy mẫu 24 fps cho phép lệch ~8 px ở cuối cửa sổ); độ dài xương; run có flight ≥ 2 frame + sải dài hơn; wave lắc ngang (x > 30, y < 5, tần số 1,2–2,4 Hz); idle sống nhưng bình tĩnh (tổng > 5 px, đỉnh < 2 px/frame); bend (hông tụt 40–60% chân, gập 1,1–1,5 rad, tay giữ ≥ 80% pha giữ, đầu nhìn xuống); give_to không teleport (< 40 px/frame); snapshot blend liên tục + fade-in target None (< 60 px); **không teleport ở 2 đầu walk/run (đo bằng spike vận tốc, không đo vận tốc tuyệt đối — tay chạy nhanh tới ~90 px/frame nhưng profile mượt, không phải teleport)**; gait theo template; mũ tóc < 0,18 đường kính đầu; framing (cắt mép + sửa, cắt đầu, pass sạch, zoom-out); location signatures (≥ 3/loại, nền khác nhau, chữ biển có pixel). 2 test cũ trong `test_character_v3.py` cập nhật theo hành vi v5 có chủ đích.

**Regression: 228/228 pass** (217 ai_clip_studio + 11 youtube_16x9; baseline 203/203).

---

## 4. BẰNG CHỨNG FRAME (xem trong contact sheet + MP4)

| Động tác | v4 | v5 |
|---|---|---|
| 1. Đi bộ | f0024 | f0024 — chân đặt phẳng, chân kia nhấc gối cong, tay đung đưa ngược pha |
| 2. Chạy | f0055 | f0062 — lean về trước, có frame cả 2 chân rời đất |
| 3. Cúi nhặt ví | f0094 | f0096 — squat sâu, tay chạm ví đúng, đầu cúi xuống ví |
| 4. Đi bộ cầm ví | f0120 | f0125 — ví ở hông, không lơ lửng |
| 5. Trao ví | f0149 | f0151 — 2 tay gặp nhau tại ví |
| 6. Vẫy tay | f0178 | f0178 — tay giơ cao, ngón xòe, mặt cười |

---

## 5. GIỚI HẠN CÒN LẠI — NÓI THẲNG

1. **Cúi nhặt quá sâu (77°).** Đọc được nhưng hơi cực đoan — giới hạn tỷ lệ rig (tay ngắn). Cần biến thể quỳ gối hoặc tay dài hơn khi cúi.
2. **Silhouette tĩnh vẫn chưa phân biệt đủ.** Minh/Lan/Lustig chỉ khác nhau khi di chuyển (gait) hoặc nhờ tóc/mũ/màu. Cần khác biệt hình thể/tư thế đứng.
3. **Chiếc Ví v4 / Eiffel v5 chưa render lại** — các lỗi góc quay (cắt mép, thiếu close-up/OTS) vẫn còn trong 2 video đó. Validator framing đã có trong engine nhưng chưa có video dài nào chứng minh.
4. **Khuỷu vung nhanh khi giơ tay vẫy** (tối đa 87,8 px/frame) — liên tục, không teleport, nhưng vẫn là chuyển động nhanh nhất trong clip; nếu Mai thấy gắt thì cần làm chậm rise hơn nữa (hiện 0,5 s).
5. **Môi trường motion test vẫn đơn giản** — nhà là hộp trơn, chưa có cửa sổ sáng; đèn vẫn chạm mép phải. Chi tiết giàu nằm ở engine video dài, chưa đưa vào motion test.
6. **Chưa có camera di chuyển trong motion test** — parallax chỉ chứng minh bằng proof frame riêng.
7. **Thân hình "tô đặc"** vẫn tạo cảm giác nặng dù hình học đã đúng tỷ lệ tham khảo.
8. **Chưa so sánh trực tiếp với frame RicksClips** — không tìm được phân tích walk-cycle riêng của kênh; đối chiếu dựa trên nguyên tắc walk-cycle chuẩn + số đo của mình.

---

## 6. FILE

| File | Vị trí |
|---|---|
| Motion test v5 MP4 (8,0 s, 1920×1080, 24 fps, 2.768.179 B) | `~/workspace/acceptance_loop/motion_test_v5/motion_test_v5_minh_lan.mp4` |
| Contact sheet v4 vs v5 (1920×3588) | `~/workspace/acceptance_loop/motion_test_v5/contact_sheet_v4_vs_v5.png` |
| Báo cáo này | `~/workspace/acceptance_loop/BAO_CAO_AUDIT_ANIMATION.md` |
| Quỹ đạo v4 / v5 (JSON khớp từng frame) | `~/workspace/acceptance_loop/audit_animation/audit_v4_traj.json`, `~/workspace/acceptance_loop/motion_test_v5/audit_v5_traj.json` |
| Script đo | `~/workspace/acceptance_loop/audit_animation/measure_v5.py` |
| Script render v5 | `~/workspace/acceptance_loop/motion_test_v5/render_motion_test_v5.py` |
| Script contact sheet | `~/workspace/acceptance_loop/motion_test_v5/build_contact_sheet.py` |

Trạng thái: **CHARACTER_ART_REVIEW_REQUIRED**. Dừng ở đây, chờ Mai xem motion test v5 + báo cáo.
