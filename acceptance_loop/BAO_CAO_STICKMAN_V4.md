# BÁO CÁO STICKMAN v4 — SO SÁNH VỚI ẢNH THAM KHẢO RICKCLIPS

**Ngày:** 2026-11-11
**Trạng thái:** `CHARACTER_ART_REVIEW_REQUIRED` — chờ Mai duyệt bằng mắt.
**Không** tự tuyên bố Creative PASS, không Master, không clip AI, không push GitHub.

## 1. Ảnh tham khảo — đo bằng code (không ước lượng bằng mắt)

File: `~/workspace/user/media_library/image/image.png` (1024×1024).
Script đo: `acceptance_loop/stickman_v4/measure_reference.py` →
`reference_measurements.json`. Phương pháp: mặt nạ mực (luminance < 150),
connected components (scipy), fit hình tròn đại số cho viền đầu
(median residual 0,62 px — đúng là hình tròn). Tổng chiều cao vẽ 774 px
(đỉnh đầu y=130 → đáy chân y=903).

| Hạng mục | Số đo tham khảo | Ghi chú |
|---|---|---|
| headRatio (đường kính đầu / chiều cao) | **0,3388** | Đầu Ø 262,2 px; tâm (509,6; 260,5), r=131,1. Con số ~0,36 đoán trước đây là **sai** |
| Nét viền đầu | 22 px = **0,0284H** | Mực median (nửa tối nhất) **#14222B**; giấy #F9FAFA |
| Mắt | oval đặc 28×64 / 24×59 px = **0,20r rộng × 0,47r cao**; tâm cách nhau 82,8 px = **0,631r**; y = đường tâm đầu (+0,014r); khe trong 57 px | Không lông mày |
| Miệng | 33×7 px = **0,252r rộng**, **0,362r dưới** tâm đầu, lệch phải +8 px | Nhỏ, ngang |
| Thân | 179 px = **0,231H**; rộng trên ~53 px (0,0685H) → dưới 67 px (0,0866H) | **Rộng dần xuống hông** |
| Chân | 332 px = **0,429H**; dày 20 px = **0,0258H**; dang ~80 px | |
| Tay | tổng ~219 px = **0,283H** (trên 0,124H + dưới 0,158H); dày 20 px = 0,0258H | Tay vẫy giơ cao, tay buông dài 0,285H |
| Bàn tay | 3 ngón riêng biệt (tay vẫy); ngón ~20 px dày, xòe quạt | Tối giản nhưng có ngón rõ |
| Bàn chân | ellipse dẹt ~90–97 px rộng (**0,12H**) × ~42 px cao (0,054H), hướng ra ngoài | Đặt trên đất |
| Đất / bóng | **Không có bóng blob**; nét phác ngang y 884–897, x 212–793 + cụm cỏ ở x 304–396, y 851–890 | |

## 2. Bảng gap v3 (đo bằng cùng phương pháp)

Script: `stickman_v4/measure_v3.py` → `v3_measurements.json`.
(Tỷ lệ tính theo chiều cao vẽ; cột cuối = v3 / tham khảo.)

| Hạng mục | Tham khảo | v3 | v3 / ref |
|---|---|---|---|
| headRatio | 0,3388 | 0,1544 | **0,46× — đầu chưa bằng một nửa** |
| Nét viền đầu | 0,0284H | 0,0187H | 0,66× |
| Mắt (rộng / cao) | 0,20r / 0,47r | 0,18r / 0,33r | 0,89× / **0,67×** |
| Thân dài | 0,231H | 0,332H | **1,44× — quá dài** |
| Thân rộng (trên / dưới) | 0,0685H / 0,0866H | 0,075H / 0,056H | 1,09× / **0,65× — thuôn NGƯỢC** |
| Chân dài / dày | 0,429H / 0,0258H | 0,478H / 0,0147H | 1,11× / **0,57× — quá mảnh** |
| Tay dài / dày | 0,285H / 0,0258H | 0,404H / 0,0147H | **1,42×** / **0,57×** |
| Bàn chân (rộng / cao) | 0,125H / 0,054H | 0,082H / 0,025H | 0,65× / 0,46× |
| Ngón tay | ~0,06–0,07H | 0,038H | ngắn |

Lỗi khác ở v3 (đã biết): chân nổi ~10 px ở tile nhỏ (hông đặt ở
`ground − full leg length` trong khi chân dang làm mục tiêu ngoài tầm với
→ IK kẹp lại, bàn chân không chạm đất); tay vẫy của Lan hơi gắt (mục tiêu
vẫy ở giới hạn tầm với); nhân vật trong motion test nhỏ so với khung
(~44% chiều cao khung) và có lúc bị hộp nền che; góc 3/4 và nghiêng gần
như giống hệt nhau.

## 3. Template v4 — xây lại theo số đo tham khảo

**HEAD_RATIO mới = 0,34** (min 0,33, max 0,35; nằm trong schema 0,20–0,35).
Quyết định dứt khoát câu hỏi đầu to / đầu nhỏ: **theo ảnh tham khảo — đầu to.**

Thay đổi trong code (`ai_clip_studio/animation/rig.py`,
`animation/character_art.py` — STYLE_VERSION v4, `animation/primitives.py`):

- `rig.py`: HEAD_RATIO 0,146 → **0,34**; TORSO_FRAC 0,32 → **0,231**;
  UPPER/LOWER_LEG 0,23/0,23 → **0,2145/0,2145**; UPPER/LOWER_ARM
  0,20/0,19 → **0,13/0,153**. Tâm đầu chỉ còn **1,0r trên vai**
  (trước 1,5r) — đáy đầu đúng bằng vai — nên tổng chiều cao vẽ =
  2r + thân + chân = (0,34 + 0,231 + 0,429)H = 1,0H (trước đây với
  hình học cũ, headRatio vẽ tối đa chỉ ~0,272 dù thân/chân đã đúng).
- `plant_feet()`: kẹp độ dang chân theo tầm với thực của chân (98%) —
  mục tiêu ngoài tầm thì thu hẹp độ dang thay vì để chân nổi.
- `character_art.py` (STYLE_LOCK v4): outline 0,028H; nét tay/chân
  0,026H (một độ dày duy nhất); thân trên 0,034H → dưới **0,043H
  (rộng dần xuống hông — đúng tham khảo)**; mắt 0,10r × 0,235r,
  cách nhau 0,315r, y = đường tâm đầu; miệng 0,25r, +0,36r dưới tâm;
  ngón tay 0,07H; bàn chân 0,12H × 0,05H, hướng ra ngoài.
  Mực giữ #172033 (≈ #14222B đo được).
- Biểu cảm: biên độ lớn hơn để đọc được ở cỡ nhỏ (vui: mắt 0,45,
  miệng 1,40; ngạc nhiên: mắt 1,60 × 1,30; giận: lông mày 0,28;
  buồn: miệng −1,00; suy nghĩ/nghi ngờ: lông mày lệch −0,20/−0,18).
- **Mặt trung tính không lông mày** — đúng tham khảo (chỉ vẽ lông mày
  khi biểu cảm thực sự di chuyển chúng).
- Tóc: `_hair_cap()` bám đúng vòng tròn đầu (trước: pieslice ellipse
  phồng ~0,2r ra ngoài, đọc như mũ nồi, chôn lông mày); tóc dài của
  Lan rút từ tới đầu gối → **tới giữa thân** (hy+1,6r).
- Đất: bỏ ellipse bóng đặc; chỉ nét phác ngang + cụm cỏ (đúng tham khảo).
- `wave()` mềm hơn (tần số 3,0 → 2,0; biên độ có biên an toàn so với
  tầm với) — tay vẫy Lan không còn gắt.
- `draw_character_v3` là alias của v4 (cùng chữ ký) để code cũ vẫn chạy;
  `draw_character_v2` giữ nguyên, không động vào.

## 4. Kết quả từng vòng lặp

### Vòng 1 — Xây lại theo số đo
Đo lại v4 bằng cùng phương pháp (`measure_v4.py` → `v4_measurements.json`):
đầu fit tròn tâm (511,5; 274,5) vs khớp (512; 274,86), r=131,5 vs rig 131,6,
median residual 0,20 px.

| Hạng mục | Tham khảo | v4 | v4 / ref |
|---|---|---|---|
| headRatio | 0,3388 | **0,3389** | **1,00×** |
| Nét viền đầu | 0,0284H | 0,0283H | 1,00× |
| Mắt (rộng / cao / khoảng cách / y) | 0,20r / 0,47r / 0,631r / +0,014r | 0,205r / 0,479r / 0,631r / −0,003r | 0,96× / 0,98× / 1,00× / ~0 |
| Miệng (rộng / y) | 0,252r / +0,362r | 0,257r / +0,365r | 1,02× / 1,01× |
| Thân dài / rộng trên / dưới | 0,231H / 0,0685H / 0,0866H | 0,231H / 0,072H / 0,087H | 1,00× / 1,05× / 1,01× |
| Chân dài / dày | 0,429H / 0,0258H | 0,429H / 0,0245H | 1,00× / 0,95× |
| Tay dài / dày | 0,285H / 0,0258H | 0,282H / 0,0245H | 0,99× / 0,95× |
| Bàn chân (rộng / cao) | 0,125H / 0,054H | 0,107H / 0,050H | **0,86×** / 0,92× |

Hầu hết trong ~5%; chỉ bàn chân rộng còn 0,86× — số đo tham khảo bị
nhiễm nét đất (nét phác ngang chạm vào bàn chân khi đo), nên khóa 0,12H
là điểm giữa hợp lý. Xem trực tiếp sheet v4 + motion test: đầu to,
nét dày, biểu cảm phân biệt rõ ở cỡ nhỏ, tư thế đọc tốt, chân chạm đất.

### Vòng 2 — Góc 3/4 vs nghiêng + 2 lỗi nhỏ
Sau vòng 1, 3/4 và nghiêng khác nhau nhưng còn nhẹ: mặt gần như đối xứng
ở mọi góc (mắt gần +0,33r, mắt xa −0,28r ở cả hai góc), chỉ thân khác.
Sửa: mặt **xoay theo góc** — tâm mặt dịch về phía nhìn (+0,18r ở
nghiêng), mắt xa foreshorten về phía tâm (`_face_eye_xs()`); thân 3/4
nén 0,85 → **0,80** (cả độ rộng thân). Giờ 3/4 (mặt còn gần giữa, thân
hẹp) và nghiêng (mặt dồn về mép, thân hoàn toàn ngang) khác nhau rõ.
- Sửa thêm: check cuối handover trong motion test đo tay tới **tâm** ví
  (sai số 14 px ở scale v4) → đổi sang kiểm tra tay chạm **hình chữ
  nhật ví** (tay vốn chạm mép trên ví; 12 px ở v3 chỉ qua được vì
  scale nhỏ hơn).
- Sửa layout sheet: tile tư thế thứ 6 (380 px) tràn mép phải sheet
  2400 px (lỗi thừa hưởng từ v3) → thu tile còn 366 px, viền đầy đủ.

Sau vòng 2: regression **192/192 ai_clip_studio + 11/11 youtube_16x9 PASS**
(có 1 test phải cập nhật theo đúng thay đổi mặt: điểm lấy mẫu fill mặt
dời từ tâm đầu sang +0,20r vì mắt xa ở nghiêng giờ nằm gần tâm đầu).
Sheet v4 + motion test v4 + sheet so sánh render lại với mặt mới.

## 5. Checklist tương đồng (v4 vs tham khảo)

| Mục | Kết quả | Bằng chứng |
|---|---|---|
| Silhouette | **MATCH** | headRatio 1,00×; thân/chân/tay 0,99–1,00× (đo bằng code) |
| Cỡ đầu | **MATCH** | 0,3389 vs 0,3388 |
| Độ dày nét | **Gần** | viền 1,00×; tay/chân 0,95× |
| Tỷ lệ | **MATCH** | thân, chân, tay trong 1% |
| Mặt | **Gần** | mắt 0,96–1,00×, miệng 1,01–1,02×, trung tính không lông mày ✓; template nam có tóc ngắn trong khi tham khảo không có tóc (đặc điểm nhận diện của Minh, không phải lỗi đo) |
| Tay | **Gần** | 3 ngón, ngón 0,07H, xòe quạt; tay vẫy mềm hơn |
| Chân | **Gần** | rộng 0,86× (số đo tham khảo nhiễm nét đất), cao 0,92×; hướng ra ngoài; chạm đất, không nổi |
| Biểu cảm đọc được ở cỡ nhỏ | **MATCH** | 8 biểu cảm phân biệt rõ trên sheet (xem trực tiếp) |
| Diễn xuất | **Gần** | đi / chạy / cúi nhặt / trao / vẫy đều đọc rõ trong motion test; Lan đứng chờ tới đoạn trao (theo kịch bản); cúi nhặt hơi sâu (thân ~72°) nhưng đọc được là cúi nhặt |

**Kết luận vòng này:** v4 khớp tham khảo về số đo ở hầu hết hạng mục
(1,00×). Không tự tuyên bố "tương đồng hoàn toàn": còn 2 mục "gần"
(bàn chân rộng, tóc nam) và diễn xuất còn chỗ cải thiện. **Mai duyệt
bằng mắt trên sheet so sánh + sheet v4 + motion test v4** trước khi
làm tiếp.

## 6. File đã upload (Drive folder TEST)

Folder TEST: `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`
(Xác minh bằng `drive files get` với id + size + parent trước khi báo cáo.)

| File | Drive ID | Dung lượng |
|---|---|---|
| `character_design_sheet_v4.png` | 1yBBay0AlMSkjvelxLbwvRpTw8z9Utbrj | 444.774 B |
| `character_design_sheet_v4.pdf` | 1pJZvSImtW_wXwiS-SxvQugA5yA5AWFwG | 909.135 B |
| `motion_test_v4_minh_lan.mp4` | 1AV4TvYEeqhrA7Efcbk-Q3W1zwp1MbH2c | 1.965.976 B |
| `comparison_v4.png` (tham khảo vs v3 vs v4) | 1M-F51z6jL3S_LSfSooycaZMkIhzOH1zo | 797.079 B |
| `BAO_CAO_STICKMAN_V4.md` (báo cáo này) | _(điền sau khi upload)_ | — |

Báo cáo này cũng upload lên folder gốc `1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm`.

- Sheet v4: 2400×4300, 4 góc nhìn, 4 template, 3 biến thể, 8 biểu cảm,
  6 tư thế, 2 panel tương tác ví.
- Motion test v4: 8,0 s, 1920×1080, 24 fps, 192 khung, nhân vật cao
  783 px (~73% chiều cao khung, v3 chỉ ~44%), nền trống sạch (không hộp
  nền), **0 frame vi phạm** (chân chạm đất, tay chạm ví, tay trong tầm với).
- Sheet so sánh: 3 hàng — chính diện toàn thân (cùng chiều cao chuẩn),
  biểu cảm cận mặt (cùng cỡ đầu), vẫy tay.

## 7. Regression

`python3 -m unittest discover -s ai_clip_studio/tests` → **192/192 OK**
(baseline 186 + 6 test v4 mới).
`python3 -m unittest discover -s youtube_16x9/tests` → **11/11 OK**.
Tổng **203/203 PASS**.

## 8. Giới hạn còn lại

- Bàn chân rộng 0,86× so với số đo tham khảo (số đo tham khảo nhiễm
  nét đất; khóa 0,12H là điểm giữa).
- Template nam có tóc ngắn; tham khảo không có tóc (lựa chọn nhận diện
  nhân vật, không phải lỗi đo).
- Miệng ngạc nhiên là oval đặc lớn — đọc tốt ở cỡ sheet, hơi nặng ở cỡ
  rất nhỏ.
- Lan đứng yên chờ tới đoạn trao ví trong motion test (theo kịch bản).
- Thay đổi rig (đầu thấp hơn 0,5r so với vai) ảnh hưởng các lần render
  sau của `render_cv.py` (dùng chung rig ai_clip_studio); video đã
  render trước đây không bị ảnh hưởng.
- Vòng lặp đã dùng: **2/3 vòng** trong đợt này. Nếu Mai vẫn thấy chưa
  giống, còn 1 vòng nữa cho: bàn chân rộng hơn, tóc, hoặc diễn xuất.
