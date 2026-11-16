# BÁO CÁO TEST C PHASE 2 — Sửa 6 lỗi đi/quỳ/mặt/tay/xe buýt/chạy

Ngày: 2026-11-12. Người thực hiện: agent chuyên trách TEST C Phase 2 (b8288a85).
Phạm vi: F1–F4, F6, F10 theo danh sách sửa của Phase 1. F5/F7/F8/F9 thuộc về
STUDIO SCRIPT V1 Phase B — **không đụng tới trong đợt này**.

**Trạng thái: TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED cho cả 2 video render lại.
Không có Creative PASS (Mai là người duyệt mỹ thuật), không có Master, không push GitHub.**

## 1. Tóm tắt

Cả 6 lỗi đều đã sửa trong **engine dùng chung** (không code riêng theo truyện),
có test hồi quy đo bằng số, và đã chứng minh bằng 2 video render lại qua
pipeline thật (frontend flow: analyze → storyboard → preflight → draft →
pipeline → QA → Drive). Người viết đã **tự xem từng frame** trước khi kết luận.

| Lỗi | Trước | Sau (đo trên render thật) | Kết luận |
|---|---|---|---|
| F1 Quỳ nhặt đồ | Nghiêng 52,7°, gối sau gập 33°, khe ống chân 43px — đọc như nút | Nghiêng 47,0°, gối trước 101°, khe ống chân 87px, 2 chân tách rõ | Đọc được là quỳ nhặt đồ. Gối sau vẫn 33° — xem §3.1 (bất khả thi hình học, có chứng minh) |
| F2 Zoom phồng | Đầu 358px = 33% khung hình, phồng 224→358px trong 1 shot | Đầu 225–226px = 21%, độ lệch 1px trong mọi shot 1.0x (30 shot) | Hết zoom-pump |
| F3 Tay dính nhau | Khoảng cách tay 0px, 6 ngón đan thành 1 búi | 2 tay tách 35px, ngón ngắn/mảnh, đọc rõ từng tay | Đã sửa; khuỷu tay không di chuyển (xem §3.3) |
| F4 Mặt ngạc nhiên | Miệng "O" chạm mắt (−0,13r); lông mày lạc trên đỉnh đầu (0,74–0,78r) | Miệng cách mắt +0,06r; lông mày trên trán; cả 8 biểu cảm sạch | Đã sửa + hết hiểu nhầm từ khóa |
| F6 Xe buýt | Đọc như tòa nhà (khối xanh + 3 cửa sổ), shot lên xe không thấy xe | Biển 01 + khung cửa + vạch hông + đèn pha + 2 bánh + đèn hậu — đo pixel khớp 100% | Không thể nhầm với tòa nhà |
| F10 Chạy | Đọc như đi bộ: thân đứng, không flight phase | Nghiêng 23°, flight 24% số frame, tay đánh 42°; frame f0028 cả 2 chân rời đất | Đọc rõ là chạy |

**Lưu ý về planner:** cả 2 lần render đều dùng **fallback planner có ghi nhãn**
(`GEMINI_API_KEY not set — deterministic local planner used`), vì key Gemini
không có trong môi trường này. Không tìm, không lưu key. Kế hoạch shot của
Chiếc Ví đợt này do fallback lập nên khác kế hoạch Gemini của v12 (cùng 21
shot, chia cảnh khác nhau) — so sánh trước/sau đo trên từng frame tương đương,
không so sánh shot-by-shot mù quáng.

## 2. Video render lại (pipeline thật, server :8788 đã khởi động lại để nhận code mới)

| Video | Job | Kịch bản (hash) | Thời lượng | Kỹ thuật | Câu cuối |
|---|---|---|---|---|---|
| Chiếc Ô Đỏ (TEST C) | `req_4ef86d16c0d4` | `cbca96d5…` (giống Phase 1) | 30,46s, 1920×1080, 24fps | TECHNICAL_PASS | Không bị cắt (kết thúc 29,61s trong timeline) |
| Chiếc Ví Trong Mưa | `req_01375ee123e9` | `160b2aca…` (giống v12) | 76,46s, 1920×1080, 24fps | TECHNICAL_PASS | Không bị cắt (kết thúc 75,62s trong timeline) |

Drive (thư mục TEST `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`, đã kiểm tra ID + dung lượng + thư mục cha):

- Chiếc Ô Đỏ Phase 2: MP4 `1YsgMqA6AblGtmj9MJbsIjwfGBxtWhIoG` (12.539.238 B),
  QA report `1J0_VoLWS8mzEd7btSpGEfFQmvnEy1jOg`, manifest `14Jz_6vyxPyyIOLIfPYti7P7T655HBBvh`
- Chiếc Ví Phase 2: MP4 `1-yEKXLwAi8KuVwVlsmT6yF7jgkJBNok_` (37.040.195 B),
  QA report `164pdDeFXbUgaemzHVok68ZlczuD-oUss`, manifest `1WtbdA6aoibp3-frFde1qjWyGo0esa4Lh`
- Ảnh so sánh trước/sau (5 tấm, xem §7):
  quỳ `16OF9um-SUglS51FNGsBd38C4-_MLUL9Z`, xe buýt `1ecLn9V9EUjXxhi-wh3wmUV3KjAossdbi`,
  chạy `1pdXFoEdbCkb0O2CwrdsbiFzmGt8YoFh8`, biểu cảm `19O5Urlck2z65P9BJaHE49RW28gPCbsOe`,
  mặt `1PEHOOtforiWG6kzKHcnsJAtMvAIJoaAx`

Script đo trên render thật: `~/workspace/acceptance_loop/test_c_diag/measure_phase2.py`
(cùng phương pháp đo cream-blob như Phase 1, lấy mẫu mỗi 4 frame).
Kết quả: `testc_phase2_measure.json`, `chiecvi_phase2_measure.json`.

## 3. Từng lỗi: nguyên nhân gốc, cách sửa, số đo

### 3.1 F1 — Quỳ (`animation/primitives.py::kneel_pick`, `animation/character_art.py`)

**Nguyên nhân gốc:** góc nghiêng 52,7° + gối sau gập 33° + 2 ống chân chỉ cách
nhau 43px + chân xa tô đậm hơn nên chìm vào nền đêm → mắt đọc thành 1 nút.

**Cách sửa:**
- Nghiêng 0,92 → 0,82 rad (52,7° → 47,0°); bàn chân trước ra xa hơn
  (0,55 → 0,72 chiều dài chân, tính từ vị trí gốc cuối cùng).
- Thêm bước chân thích ứng: nhân vật tự bước tới khi với đồ ở xa
  (`shift` tối đa 0,20H, tăng lúc hạ người, trả về lúc đứng lên — vị trí cuối
  không đổi), nên tay vẫn chạm đồ mà không cần nghiêng quá sâu.
- Chân xa dùng mực **sáng hơn** (`_blend` về phía xám-xanh, ra màu 49,61,84)
  thay vì đậm hơn — chân xa đậm chìm hẳn vào nền đêm.

**Số đo (rig thật, H=783):** nghiêng 47,0°; gối trước 75,9° → **100,8°**;
khe ống chân 42,6 → **87,1px**; đầu gối sau chạm đất (1,2px); tay–ví 0,0px;
đỉnh đầu 0,531 → 0,562 chiều cao đứng; bước tới 63px ở staging sản phẩm,
tay với còn dư 5,9px trước giới hạn khớp.

**Nói thật về gối sau — KHÔNG sửa được lên ≥55°:** đã chứng minh bằng tìm kiếm
hình học trên rig thật (144 tổ hợp nghiêng/hông/gập): **0 tổ hợp** thỏa mãn
đồng thời nghiêng ≤40° + gối sau ≥55° + đầu gối chạm đất + tay chạm đồ trên
đất, vì cánh tay chỉ dài 0,283H. Gối sau gập ~33° là đúng giải phẫu khi quỳ
(ống chân nằm phẳng trên đất); vấn đề đọc được hay không nằm ở nút chân, không
phải góc gập. Báo cáo ghi rõ giới hạn này thay vì nhận đã sửa. Test hồi quy
ghim đúng hình học 33° này để không ai "sửa" mù quáng về sau.

**Giày giữ nguyên:** đã đo giày 94×39px, cách nhau 211px — không hề chồng nhau.
Khối đen trước đây là do nút chân + zoom, đã xử lý bằng hình học + F2. Không
đổi kích thước giày để giữ style lock đã đo từ reference.

### 3.2 F2 — Zoom phồng (`camera_planner.py::safe_frame`, `product_renderer.py::_render_shot`)

**Nguyên nhân gốc (đã xác minh, sửa lại nhận định của Phase 1):** tỉ lệ zoom
KHÔNG cố định trong shot. `safe_frame` chạy theo từng frame với khung bao
phụ thuộc tư thế: lúc đứng, khung toàn thân (~783px) không vừa khung crop 1.6x
→ 1.0x; lúc quỳ, khung co lại (~400px) → ở lại 1.6x. Shot "zoom-pump"
1.0→1.6→1.0 khi nhân vật quỳ rồi đứng lên, đầu phồng lên 358px giữa shot.
Nhãn "1.0x" của Phase 1 là tỉ lệ ở frame cuối shot, không phải lúc quỳ.

**Cách sửa (tận gốc, 2 lớp):**
1. Khung bao toàn thân dùng **kích thước lúc đứng** (đỉnh đầu = GROUND_Y − CHAR_H,
   chân = GROUND_Y) — không phụ thuộc tư thế → tỉ lệ không đổi trong shot.
2. Shot toàn thân (medium/tracking/establishing) truyền `max_scale=1.0` vào
   `safe_frame` (tham số mới, tương thích ngược). Close-up/reaction/object_insert
   KHÔNG bị chặn — zoom là ý đồ của chúng.

**Số đo trên render thật:** mọi shot 1.0x ở cả 2 video (30 shot) có đầu
**225–226px, độ lệch 1px** (trước: 224→358px, lệch 134px). Đầu = 20,9% chiều
cao khung hình (giới hạn 26%); nhân vật = 72,5% (giới hạn 75%). Close-up 2.6x
ổn định 583–586px, lệch 2–3px (zoom có chủ đích, không pump).

**Ngoại lệ ghi nhận:** shot_010 (give, object_insert 2.6x) có đầu 359–586px —
đây là đầu nhân vật **di chuyển vào/ra khung crop cố định** của insert (tỉ lệ
2.6x không đổi, khung chủ thể là hộp ví cố định), không phải zoom-pump. Dàn
cảnh give/take thuộc F7/F9, không thuộc phạm vi đợt này.

### 3.3 F3 — Tay dính nhau (`animation/character_art.py::_separate_close_hands`, `_draw_hand`)

**Nguyên nhân gốc:** khi 2 tay buông gần nhau, khoảng cách rig = 0px; 2 chùm
3 ngón dài 55px xòe ±35° đan vào nhau thành búi 6 ngón.

**Cách sửa (chỉ lúc vẽ, rig không đổi — đạo cụ ở tay gần vẫn thẳng hàng):**
tay xa bị đẩy ra 35px (0,045H) theo hướng lùi + lên; cả 2 tay ngắn còn 0,6×
và mảnh còn 0,7× trong lúc gần nhau; chùm ngón giữ nguyên độ xòe. Đã thử lưới
tham số (4 tổ hợp) và chọn bằng mắt: chùm hẹp lại biến ngón thành cục tròn;
ngắn + mảnh + xòe đủ mới đọc ra 2 bàn tay, mỗi tay 3 ngón riêng.

**Khuỷu tay KHÔNG di chuyển** — bài học từ 1 test hỏng: đẩy khuỷu làm cánh tay
xa lộ ra vệt sáng giữa thân áo, phá test "thân áo đặc". 2 cẳng tay tạo chữ V
từ khuỷu chung; cánh tay trên vẫn trùng và nấp sau cánh tay gần.

**Số đo:** khoảng cách tay vẽ ≥35px khi rig trùng nhau; test chu trình đi bộ:
tay vẽ không bao giờ gần nhau dưới 10px; tách ra liên tục, không nhảy cục.

### 3.4 F4 — Mặt ngạc nhiên + hiểu nhầm từ khóa (`character_art.py::_draw_face`, `product_renderer.py::expression_for`)

**Lỗi vẽ (đã xác minh từ hằng số code, tái hiện trên cả Lan và An):**
- Miệng "O" của ngạc nhiên: đỉnh miệng ở +0,22r, đáy mắt ở +0,34r → chồng
  0,12r, đọc như chấm dính vào mắt.
- Lông mày ngạc nhiên ở −0,74…−0,78r, **trên** đường chân tóc (−0,72r) → vệt
  lạc trên đỉnh đầu.

**Cách sửa:**
- Lông mày kẹp vào [hy−0,55r, đỉnh mắt−0,03r] theo từng mắt — giữ trên trán,
  dưới chân tóc, trên mắt, ở MỌI biểu cảm, vẫn giữ độ nghiêng (giận vẫn nghiêng
  mạnh; ngạc nhiên thành ngang-cao, đọc là nhướn mày).
- Miệng mở được đẩy xuống tới khi cách đáy mắt 0,05r — chỉ ảnh hưởng ngạc nhiên
  (miệng → +0,53r, khe hở **+0,06r** thay vì −0,13r); các biểu cảm khác vốn đã
  đủ khe hở, không đổi.

**Kiểm tra:** cả 8 biểu cảm × 3 góc nhìn × 2 hướng mặt — không còn mực lông mày
trong dải trên trán; lông mày vẫn hiện diện ở 7/7 biểu cảm có mày (neutral
không mày, đúng thiết kế). Đã kiểm tra đảo ngược: tắt 2 chỗ sửa thì 3/4 test F4
hỏng — test thực sự bắt được lỗi.

**Hiểu nhầm từ khóa:** `expression_for` dùng so khớp chuỗi con — "của" chứa
"ủa" nên gần như câu nào có "của" cũng thành mặt shocked. Đã đổi sang so khớp
ranh giới từ (regex). Kiểm tra 11 câu: "Bà ơi, bà cầm ô của cháu đi." → neutral;
"Ủa, sao lại thế?" → surprised (giữ đúng); "Cái ví của Lan." → neutral.
Hệ quả tốt, đã xác minh cơ chế: `plan_shots` nâng câu phi-neutral thành
close-up — sửa hiểu nhầm cũng sửa luôn việc câu nhẹ bị quay cận cảnh 2.6x
(shot 4 TEST C: close-up shocked → medium neutral).

**Khoảng trống từ vựng (ghi nhận, không sửa — thuộc V1):** "sững người" không
có trong bảng từ cảm xúc nên vẫn ra neutral, trước và sau như nhau. Thêm từ
vựng thuộc công việc từ điển của V1 Phase B.

### 3.5 F6 — Xe buýt (`product_renderer.py::_draw_bus_details` + hằng số BUS_*)

**Nguyên nhân gốc:** hộp 3D chỉ có thân xanh + 3 cửa sổ vàng; bánh bị ghế/kerb
che; cửa là tấm tối; không đèn. Trong shot lên xe của v12, xe buýt không đọc
được. Ngoài ra có lỗi tiềm ẩn: điều kiện hiện xe `"bus" in (scene_cues or
action_cues)` bỏ qua action_cues khi scene_cues không rỗng.

**Cách sửa:** lớp phủ 2D vẽ 1 lần lên nền tĩnh (trước nhân vật, nên nhân vật
lên xe che xe đúng chiều sâu), mọi vị trí suy từ `CAM.project` trên góc hộp
xe — không pixel cứng: vạch hông sáng, khung cửa + đường chia giữa, 2 bánh
(đĩa tối + vành sáng, ôm mép dưới thân), đèn pha + quầng sáng, đèn hậu đỏ,
biển số tuyến "01" màu hổ phách (chung chung, không nội dung truyện). Xe hiện
khi có cue "bus" HOẶC "board" (lên xe thì phải có xe). Kích thước/tỉ lệ hộp 3D
không đổi (mở rộng sẽ đụng cột đèn).

**Số đo trên render thật (shot_002 Chiếc Ví, cả frame đầu và giữa):** cả 7 đặc
điểm khớp màu **chính xác 100%** tại vị trí chiếu: vành bánh (200,205,215) ×2,
đèn pha (255,244,200), đèn hậu (255,80,70), biển (255,200,90), vạch (220,230,240),
khung cửa (220,230,240). Shot lên xe (shot_019): 6/7 chính xác, bánh trái bị
váy Lan che (đúng chiều sâu — người đứng trước xe). Đã tự xem: không thể nhầm
với tòa nhà.

**Đánh đổi đã ghi:** bánh xe có thể chồng lên ghế/kerb phía trước xe (đổi lấy
việc xe đọc được ngay từ cái nhìn đầu tiên; bánh chỉ-3D thì vô hình).

### 3.6 F10 — Chạy (`animation/rig.py::GAIT_RUN`)

**Cách sửa:** nghiêng 0,22 → 0,40 rad; biên độ tay 0,45 → 0,60; nhấc chân
0,06 → 0,09; nhấc flight 0,03 → 0,05; giữ overlap −0,30.

**Sải chân GIỮ 0,28 — không nâng lên 0,34:** lần thử đầu hỏng 3 test. Sải chân
kéo theo tốc độ "settle" của bàn chân (đo quét: 0,28 → 27,5 px/frame, đạt giới
hạn ≤30; 0,29 → 32,3; 0,34 → 46,6) và độ nhấc anticipation. Khả năng đọc đến từ
nghiêng/tay/flight/gập gối, không phải sải chân. Ghi rõ ràng buộc này trong
comment code.

**Số đo (frame giữa hành trình, rig thật):** nghiêng tối đa 22,9° (đi bộ 6,9°);
tỉ lệ flight 0,24 (đi bộ 0,00); tay tối đa 41,9° (đi bộ 22,1°); gối vung gập
tối thiểu 90,4° (đi bộ 105,9°). Trên render TEST C shot_000 frame f0028: cả 2
chân rời đất, thân nghiêng, tay đánh đối xứng — đọc rõ là chạy, không phải đi.

## 4. Test

- **24 test hồi quy mới** (`ai_clip_studio/tests/test_testc_phase2.py`), mỗi
  lỗi đều có số đo: góc quỳ/khe chân, tỉ lệ đầu/khung hình + độ ổn định tỉ lệ
  trên render thật, khoảng cách tay, hình học mặt (cả 8 biểu cảm), phát hiện
  đặc điểm xe buýt, flight phase khi chạy.
- **Toàn bộ: 448/448 PASS** — 437 test `ai_clip_studio` (gồm 86 test V1 Phase A
  + 24 test mới) + 11 test `youtube_16x9`. Baseline 424, không test cũ nào hỏng.
  (1 lần hỏng giữa chừng ở test thân áo — do đẩy khuỷu tay, đã sửa tận gốc bằng
  cách không di chuyển khuỷu, xem §3.3; không hề nới lỏng test.)
- Head ratio giữ 0,34 (khóa, Mai đã duyệt). Không thay đổi bản sắc/silhouette
  nhân vật ngoài 6 lỗi trên.

## 5. File đã sửa (diff tối thiểu, đúng phạm vi)

| File | Thay đổi |
|---|---|
| `ai_clip_studio/animation/primitives.py` | F1: `kneel_pick` — nghiêng, chân trước, bước tới thích ứng |
| `ai_clip_studio/animation/character_art.py` | F1b: mực chân xa sáng hơn; F3: tách tay + ngón; F4: kẹp lông mày + khe miệng |
| `ai_clip_studio/animation/rig.py` | F10: `GAIT_RUN` (nghiêng/tay/nhấc; sải giữ 0,28) |
| `ai_clip_studio/camera_planner.py` | F2: tham số `max_scale` cho `safe_frame` (tương thích ngược) |
| `ai_clip_studio/product_renderer.py` | F2: khung đứng + chặn 1.0x cho shot toàn thân; F4c: so khớp ranh giới từ; F6: hằng số BUS_* + `_draw_bus_details` + sửa điều kiện cue |
| `ai_clip_studio/tests/test_testc_phase2.py` | MỚI: 24 test hồi quy |
| `acceptance_loop/test_c_diag/measure_phase2.py` | MỚI: script đo trên render thật |

Không đụng: `server.py`, `product_flow.py`, `pipeline.py`, `orchestrator.py`,
`gemini_planner.py`, `planner_fallback.py`, mọi file STUDIO SCRIPT V1. Không
code riêng theo truyện/nhân vật. Một lần sửa nhầm `bend_pick` trong lúc edit
đã được hoàn tác ngay và kiểm tra bằng grep + test — `bend_pick` không thay đổi.

## 6. Giới hạn còn lại (nói thật)

1. **Gối sau quỳ vẫn 33°** — bất khả thi hình học, xem §3.1. Quỳ đã đọc được
   nhờ tách chân + giảm nghiêng + chân xa sáng hơn, nhưng góc gập không lên 55°.
2. **Sải chân chạy giữ 0,28** — ràng buộc tốc độ settle, xem §3.6.
3. **"Sững người" chưa có trong từ điển cảm xúc** — neutral cả trước và sau;
   chờ công việc từ điển của V1 Phase B (§3.4).
4. **Bánh xe buýt chồng ghế/kerb** trong vài frame — đánh đổi có chủ đích (§3.5).
5. **Bàn tay dưới ví lúc quỳ** hơi rối ở chỗ chồng hình puddle — nhỏ, chấp nhận
   được; tay–ví vẫn chạm đúng 0px.
6. **Cảnh vẫn đơn giản** (F5), **không ô/vé số** (F7), **Bà Cụ chưa có nét già**
   (F8), **shot chưa đa dạng** (F9) — tất cả thuộc V1 Phase B, không phải việc
   của đợt này. Dàn cảnh give/take (shot_010/011) cũng vậy.
7. Cả 2 video dùng fallback planner (không có key Gemini). Khi có key, kế hoạch
   shot sẽ khác (Gemini lập), nhưng 6 lỗi engine đã sửa là chung cho mọi kế hoạch.

## 7. Ảnh so sánh trước/sau (Drive TEST, đã kiểm tra)

1. Quỳ: `sheet1_kneel_before_after.png` — `16OF9um-SUglS51FNGsBd38C4-_MLUL9Z`
2. Xe buýt: `sheet1b_bus_before_after.png` — `1ecLn9V9EUjXxhi-wh3wmUV3KjAossdbi`
3. Chạy: `sheet2_run_before_after.png` — `1pdXFoEdbCkb0O2CwrdsbiFzmGt8YoFh8`
4. Hiểu nhầm biểu cảm: `sheet2b_expression_before_after.png` — `19O5Urlck2z65P9BJaHE49RW28gPCbsOe`
5. Mặt ngạc nhiên + 8 biểu cảm: `sheet3_faces_before_after.png` — `1PEHOOtforiWG6kzKHcnsJAtMvAIJoaAx`

## 8. Bàn giao cho V1 Phase B

- Engine đã sửa xong, test xanh, không còn chặn sửa engine. V1 Phase B có thể
  tích hợp F5/F7/F8/F9 lên trên.
- Chú ý khi tích hợp: khung bao toàn thân dùng kích thước đứng (F2) — shot mới
  phải tôn trọng; `_draw_bus_details` giả định xe ở `BUS_BODY_CENTER` — scene
  package mới (F5) nếu dời xe phải dời cả hằng số; từ điển cảm xúc cần thêm
  "sững" và các từ tương tự (F4/F8).
- Không Creative PASS. Mai xem 2 video + 5 ảnh so sánh và cho nhận xét.
