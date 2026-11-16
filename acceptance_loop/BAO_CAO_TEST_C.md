# BÁO CÁO TEST C — "CHIẾC Ô ĐỎ" + CHẨN ĐOÁN V12 (PHASE 1)

Ngày: 2026-11-12. Người thực hiện: subagent chẩn đoán (Phase 1 — chỉ đo, chưa sửa engine).
Trạng thái: **PHASE 1 HOÀN THÀNH — chờ ATLAS cho phép mới làm Phase 2.**
Không có Creative PASS tự cấp. Không có Master.

## 1. Tóm tắt

- **TEST C chạy thành công end-to-end** qua đúng luồng chuẩn của Subagent B
  (`run_flow.py`): phân tích → storyboard → preflight (12/12 PASS) → draft →
  QA → upload Drive. MP4 30.46s, 1920×1080, 24fps, TECHNICAL_PASS,
  CREATIVE_REVIEW_REQUIRED, câu cuối không bị cắt, language gate OK.
- **CẢNH BÁO QUAN TRỌNG — planner là FALLBACK, không phải Gemini:**
  `GEMINI_API_KEY` không có trong môi trường của subagent này, nên bản draft
  TEST C được lập kế hoạch bởi deterministic local planner (đã ghi nhãn rõ
  ràng trong QA_REPORT). Muốn chạy lại bằng Gemini thật, ATLAS cần cấp lại key
  qua biến môi trường (như đã làm cho agent `f74d5f8c`). Chẩn đoán về
  walk/scene/face không phụ thuộc planner nên vẫn có giá trị đầy đủ.
- **Chẩn đoán xác nhận cả hai phê bình của Mai bằng số đo trên frame thật:**
  (1) dáng đi/quỳ khó đọc — do tư thế quỳ gập sâu + khung hình phóng to nhân
  vật + tay/chân hợp thành một khối đen; (2) scene quá đơn giản — pipeline
  dùng layout phố cũ (v7), KHÔNG dùng gói `rainy_street_night` 16 chi tiết
  của v9.
- **TEST C tái hiện TOÀN BỘ các lỗi trên một kịch bản chưa từng thấy** (nhân
  vật khác, câu chuyện khác) → lỗi ở tầng engine/pipeline chung, không phải
  lỗi riêng của Chiếc Ví. Ngoài ra phát hiện thêm: ô đỏ (đạo cụ trung tâm của
  truyện) hoàn toàn không xuất hiện; Bà Cụ không có nét già nào (giống hệt An
  chỉ khác màu áo).

## 2. TEST C — kết quả chạy

| Hạng mục | Giá trị |
|---|---|
| Script | `acceptance_loop/product_proof/script_a_chiec_o_do.txt` — "Chiếc Ô Đỏ", An + Bà Cụ, 2 cảnh, 7 dòng thoại |
| Script hash | `cbca96d522c8049b103f9e7f19ca14062c3a25256b89125b9d36668fcd133216` |
| Job | `req_9019feeee23b` (server 8788, pid 14023, khởi động lại vì server đã chết) |
| Planner | **fallback** (GEMINI_API_KEY not set — xem §1) |
| Preflight | 12/12 PASS (lỗi voices của lần chạy cũ đã được B sửa — voices check PASS) |
| MP4 local | `/home/hatch/workspace/video-16x9-v2/jobs/req_9019feeee23b/draft.mp4` |
| ffprobe | H.264 + AAC, **30.46s, 1920×1080, 24fps, 731 frames**, 14,325,586 B |
| Timeline sync | video − timeline = 0.006s; dòng cuối kết thúc ở 29.61s trong timeline → **không bị cắt** |
| Language gate | OK — 11 kiểm tra, 0 vi phạm; phụ đề tiếng Việt |
| Technical QA | **TECHNICAL_PASS** (10/10 kiểm tra) |
| Creative QA | **CREATIVE_REVIEW_REQUIRED** (không tự PASS; Mai là người phán xét) |
| Shots | 9 shots: tracking 1.0×, establishing 1.0×, medium ×4 (1.0×), close_up ×2 (2.6×), action medium 1.0×; location `street` cho tất cả |
| Lỗi pipeline | 0 |

Drive (pipeline tự upload vào thư mục TEST `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`):

| File | Drive ID | Size |
|---|---|---|
| draft.mp4 | `1D4io24d4jPMH04OKK8VJ2gLJJtUTxbon` | 14,325,586 B |
| QA_REPORT.md | `1ToFyStUlL4jv0-NTcy1x0PVbo8Gb7nUZ` | 2,749 B |
| manifest.json | `1Wn4V2P_PwjS8QcurIfJU7denmmoaJ1o4` | 16,552 B |
| contact_sheet.png | `1exIlaibdy9g-95KgneC0GuBqWdyrbpse` | 227,870 B |

## 3. Chẩn đoán — phê bình 1: "đi trông méo mó khó hiểu"

Đo trên frame thật của v12 (`jobs/req_f4cfa36ada2d/draft.mp4`, 76.46s) và trên
quỹ đạo khớp của chính rig/primitive dùng để render (mẫu `traj_only.py` của
audit v9). File số liệu: `acceptance_loop/test_c_diag/measure_v12.json`.
Ảnh bằng chứng: `acceptance_loop/test_c_diag/evidence_sheet.png`.

### 3.1 Tư thế quỳ (kneel_pick) gập quá sâu → đọc thành "nút thắt"

Đo tại điểm giữ (hold, u=0.55 của thời lượng):

| Số đo | Giá trị |
|---|---|
| Góc nghiêng thân (lean) | **52.7°** so với phương đứng |
| Đỉnh đầu so với chiều cao đứng | **50.9%** (đầu chỉ còn một nửa chiều cao) |
| Góc gối chân sau | **33.3°** (180° = thẳng) — gập gần như khép kín |
| Góc gối chân trước | 75.9° |
| Khoảng cách nhỏ nhất giữa hai cẳng chân | 42.5px ở thang H=783 (chân dày ~20px → chỉ cách nhau ~2 bề dày chân) |
| Khoảng cách hai gối / hai bàn chân | 163.8px / 211.6px |
| Tay phải → ví (đo lại với staging đúng của product renderer) | **0.0px — tay chạm ví chính xác, KHÔNG phải lỗi** |

Kết luận: hai cẳng chân không cắt nhau về mặt hình học, nhưng với thân nghiêng
53°, gối sau gập 33°, tất cả chi đều cùng màu xanh navy đậm, cùng độ dày, trên
nền đen — mắt người đọc thành một khối đen duy nhất. Ảnh zoom (evidence sheet,
ô 2) cho thấy: thân là tấm chéo xanh, hai chân tạo thành hình tam giác/chữ X,
hai bàn chân là hai ellipse đen chồng lên nhau, bàn tay chìm trong khối chân.

### 3.2 Khung hình phóng nhân vật quá to trong shot toàn thân

Đo đường kính đầu bằng connected-component trên pixel kem (vòng tròn đầu):

| Frame | Shot / scale danh nghĩa | Đường kính đầu | % chiều cao khung hình | Chiều cao nhân vật suy ra |
|---|---|---|---|---|
| v12 t=3s (quỳ) | medium, 1.0× | **358px** | **33.1%** | ~1053px = **97%** khung hình |
| v12 t=8s (đi) | establishing, 1.0× | 224px | 20.7% | ~659px = 61% (hợp lý) |
| v12 t=30s (hai người) | reaction, 1.6× | **358px** (cả hai đầu) | **33.1%** | ~1053px, chân bị cắt khỏi khung |
| Motion test v9 (để so sánh) | wide | 266px | 24.6% | 783px = 73% |

→ **Vấn đề KHÔNG phải zoom cận 2.6×** (shot quỳ chỉ 1.0×). Vấn đề là logic
subject-box crop + resize của product renderer phóng nhân vật đang quỳ lên
~97% chiều cao khung hình. Ở kích thước đó, tư thế quỳ gập sâu (§3.1) chiếm
toàn bộ khung hình và không còn không gian để đọc được tư thế. Motion test v9
trông tốt vì nhân vật chỉ 73% khung hình và toàn thân nhìn thấy được.

### 3.3 Dáng đi: số đo gần reference, nhưng tay hợp nhất + ví ở ngang háng

Quỹ đạo `walk_to` (H=783): góc kéo hai đùi tối đa 46.0°, sải chân tối đa
195.8px (25% chiều cao — đúng kiểu bước ngắn của reference), chân vung cao
tối đa 39.1px, đầu nhấp nhô 15.0px. Các số này KHÔNG tệ.

Vấn đề là **hai bàn tay đi xuyên qua nhau: khoảng cách tay nhỏ nhất = 0.0px**
trong chu kỳ đi. Ở góc nhìn profile, hai cánh tay vẽ chồng lên nhau tại đường
giữa thân; khi một tay cầm ví, chiếc ví nằm ngay ngang háng, giữa hai bàn tay
hợp nhất — đúng như những gì Mai thấy ở t=8s. Cánh tay còn lại chìm sau tấm
thân. Chân dày 28px + giày là hai ellipse đen chồng nhau (32×18 và 28×14)
khiến bước đi đọc thành hai thanh đen nặng nề thay vì chân stickman mảnh.

### 3.4 Bàn tay: 6 ngón chụm thành "hình vẽ nguệch ngoạc" ở thắt lưng

`_draw_hand` vẽ 3 ngón dài (0.07H = 55px) xòe từ cổ tay, bằng mực đậm. Khi
hai tay buông gần nhau trước thân (đứng, đi, đối thoại), 6 ngón đan vào nhau
thành một vệt scribble ở thắt lưng — thấy rõ ở ảnh zoom tay của Lan (t=30s)
và ở cả hai nhân vật TEST C (t=23s). Reference yêu cầu "bàn tay tối giản,
ngón rõ ràng" — hiện tại ngón quá dài và hai tay không tách nhau.

### 3.5 Khuôn mặt "ngạc nhiên" bị lỗi vẽ — tái hiện trên 2 nhân vật, 2 kịch bản

Đo từ code `_draw_face` + pixel trên frame (Lan v12 t=30s, An TEST C t=15s —
cả hai đều hiện cùng hai lỗi):

1. **Miệng "O" chạm vào mắt xa:** miệng mở của `surprised` (ellipse 33×37px
   ở scale 1.0) có đỉnh ở hy+0.22r, trong khi đáy mắt ở hy+0.354r → **chồng
   lấn dọc 0.13r**; theo chiều ngang miệng dịch về phía mắt xa (mx = hx +
   f·face_dx·0.28r) nên chạm mép mắt. Trên frame, miệng đọc thành một "chấm
   tròn" dính dưới mắt trái — mặt mất đối xứng.
2. **Lông mày bay lên đỉnh đầu:** brow_y = eye_y − 0.52r, cộng thêm đầu trong/
   ngoài nhấc lên (−0.26r/−0.22r) → lông mày nằm ở **0.74–0.78r trên tâm đầu**,
   tức 3/4 đường lên đỉnh đầu, tách rời khỏi mắt. Trên frame chỉ thấy một vạch
   ngang ngắn lạ lùng gần đỉnh đầu (lông mày còn lại chìm dưới mũ tóc).
3. Cả hai lỗi bị **phóng đại bởi zoom cận** (reaction 1.6×, close_up 2.6×):
   đầu chiếm 33–60% khung hình nên lỗi vẽ đập vào mắt. Mặt neutral (không lông
   mày, miệng vạch) đọc sạch ở cùng các shot — lỗi chỉ thuộc về biểu cảm
   `surprised` (và các biểu cảm vẽ lông mày khác).
4. Chọn biểu cảm theo từ khóa thô: An nói "Bà ơi, bà cầm ô của cháu đi." (câu
   nhẹ nhàng) nhưng mặt hiện `surprised` (mắt to + miệng O = sốc).

### 3.6 Chạy đọc thành đi (TEST C t=1s)

An "chạy vào trạm" nhưng một frame tĩnh cho thấy tư thế giống đi bộ: thân
đứng thẳng, chân sải bước đi, không thấy nghiêng người về trước rõ rệt.
(Cần xem chuyển động mới kết luận chắc chắn về flight phase; riêng tư thế
tĩnh đã không đọc ra "chạy".)

## 4. Chẩn đoán — phê bình 2: "scene đơn giản quá"

### 4.1 Nguyên nhân gốc (code, đã xác minh bằng đọc source)

`product_renderer.py:250` `build_scene()` dùng layout phố **cũ từ v7** cho
`rainy_street`: 3 tòa nhà, 6 cửa sổ sáng, 2 biển (PHỞ, CÀ PHÊ), cột đèn, ghế,
biển trạm + **tấm mái hiên đỏ cũ** (`Box3D` màu (120,40,40) — chính là "thanh
đỏ lơ lửng" từ v8), lề đường, thùng gỗ, lối đi, lan can. **Grep xác nhận
product renderer KHÔNG BAO GIỜ gọi** `draw_vietnamese_street_features`,
`draw_awning_2d`, `draw_wet_ground_reflections`, hay gói `rainy_street_night`
của v9 (`animation/scene_packages.py`, 20 box + 16 chi tiết 2D). `landmark_boxes`
chỉ dùng cho `great_wall`/`eiffel_tower`. Vì vậy video từ pipeline trông thưa
hơn hẳn các motion/camera/scene test v9 — dù cùng một engine.

### 4.2 Đếm chi tiết nhìn thấy được trên từng frame v12

| Frame | Chi tiết nhìn thấy được | Đếm |
|---|---|---|
| t=3s | biển PHỞ, biển CÀ PHÊ, thanh mái hiên đỏ, quầng đèn, lề đường, 3 hộp nhà, vũng nước + ví, vệt mưa | ~9 |
| t=8s | thanh mái hiên đỏ, quầng đèn, hộp nhà, lề đường, vệt mưa | ~6–7 |
| t=20s | biển TRẠM XE BUÝT + cột, thanh mái hiên đỏ, cột đèn + đầu đèn, 3 nhà + 3 cửa sổ, hộp ghế, lề đường, vỉa hè, thùng gỗ, hộp nhỏ | ~10 |
| t=30s | biển TRẠM, hộp nhà, lề đường (crop 1.6× cắt phần lớn scene) | ~6 |
| t=45s | giống t=20s | ~10 |
| t=60s | giống t=20s + hộp xe buýt + 3 cửa sổ vàng + quầng sáng đèn + mưa rõ | ~12 |

**So với scene test v9 (16 chi tiết):** v12 KHÔNG có — đèn lồng đỏ, xe đạp,
cột điện thứ hai + dây võng, biển CƠM BÌNH DÂN, 2 vũng phản chiếu, vết nứt vỉa
hè, mái hiên sọc (có diềm + thanh chéo + bóng đổ), phản chiếu mặt đất ướt,
lan can, lối đi. Phần lớn khung hình là **khoảng đen trống**: ~40% phía trên
là trời đêm trống, giữa cảnh là khoảng đen trống giữa các hộp nhà.

### 4.3 Các vấn đề scene khác

- **Xe buýt đọc thành tòa nhà** (t=60s): hộp xanh đậm + 3 cửa sổ vàng, không
  bánh xe, không cửa, không đèn pha, không biển tuyến. (B đã ghi nhận; vẫn
  chưa sửa.)
- **Mái hiên vẫn là "thanh đỏ lơ lửng"** — mái hiên sọc thật của v9 không được
  dùng.
- **Mọi kịch bản dùng chung một con phố giống hệt nhau:** TEST C ("trạm xe
  buýt đêm mưa") và Chiếc Ví có cùng một scene — location `street` cho mọi
  shot, không có bản sắc riêng theo kịch bản.
- **Camera tĩnh trong các đoạn dài:** frame t=20s và t=45s (cách nhau 25 giây)
  gần như giống hệt nhau — cùng góc máy, cùng staging, tư thế gần như không
  đổi. Không có chuyển động máy trong shot, ít đa dạng shot trong đoạn đối
  thoại/kể chuyện.
- **Ghế đọc thành hộp nâu** (không chân, không lưng tựa).

## 5. Lỗ hổng hệ thống chung lộ ra từ kịch bản chưa thấy (TEST C)

1. **Đạo cụ chung quá hẹp:** ô đỏ (vật trung tâm của truyện) và vé số không
   bao giờ xuất hiện. Hệ đạo cụ chỉ biết ví/vũng nước/xe buýt/biển PHỞ/CÀ PHÊ.
   Không có hệ đạo cụ tổng quát từ dữ liệu kịch bản.
2. **Đặc điểm nhân vật theo kịch bản không tới được render:** Bà Cụ (già, tóc
   bạc) có silhouette giống hệt An, chỉ khác màu áo — không tóc bạc, không
   còng, không gậy, không khăn. Dữ liệu đặc điểm (tuổi/tóc) không được áp dụng.
3. **Cue hành động không được thể hiện:** "run run" (run rẩy) không thấy rung;
   "cười" của Bà Cụ không rõ; "ôm chặt ô" không có ô để ôm.
4. **Từ vựng `location_keyword` hẹp:** chỉ 3 landmark + street/generic.

## 6. Đề xuất sửa — Phase 2 (tầng engine chung, tái dùng, không hack theo truyện)

Chờ ATLAS cho phép mới thực hiện. Mỗi mục đều sửa ở code chung và kiểm chứng
bằng frame trước/sau + số đo.

**F1. Tư thế quỳ dễ đọc (primitives.py — `kneel_pick`):** giảm lean 52.7° →
~40°; mở gối sau 33° → ≥55°; tách hai cẳng chân (tăng khoảng cách tối thiểu
giữa hai cẳng chân lên ≥3 bề dày chân); tách màu chân xa/chân gần rõ hơn trên
nền tối; thu nhỏ giày (ellipse giày hiện tại quá to so với chân). Kiểm chứng:
đo lại góc gối/lean/khoảng cách cẳng chân + frame trước/sau.

**F2. Giới hạn zoom cho shot hành động toàn thân (product renderer /
camera_planner):** shot có `bend_pick`/`walk`/`run`/`give`/`board` (toàn
thân) không được crop sát làm nhân vật vượt quá ~75% chiều cao khung hình;
đầu không vượt quá ~26% chiều cao khung hình trong shot toàn thân. Kiểm chứng:
đo đường kính đầu trên frame trước/sau (mục tiêu t=3s: 358px → ≤280px).

**F3. Tách hai tay (rig/draw):** khi hai tay ở gần nhau (khoảng cách < 1 bề
dày cánh tay), tách chúng theo chiều ngang ở góc nhìn front/3-4 (tay xa lệch
về phía sau, tay gần lệch về phía trước); rút ngắn ngón khi hai tay gần nhau;
giữ ví/đạo cụ ở tay cầm rõ ràng, không để ví nằm ngang háng. Kiểm chứng:
hand_gap_min > 0 trong chu kỳ đi; frame t=8s trước/sau.

**F4. Sửa mặt `surprised` (_draw_face):** hạ miệng "O" xuống để không chạm mắt
(đỉnh miệng dưới đáy mắt ít nhất 0.05r); hạ lông mày về sát mắt (~0.30r trên
tâm mắt thay vì 0.74r); kiểm tra mọi biểu cảm vẽ lông mày ở zoom 2.6×.
Kiểm chứng: đo chồng lấn miệng–mắt = 0; frame cận mặt trước/sau trên cả Lan
và An.

**F5. Dùng gói scene v9 trong pipeline (product_renderer.build_scene):** thay
layout v7 bằng `rainy_street_night` (20 box + 16 chi tiết 2D: đèn lồng, xe
đạp, cột điện + dây võng, biển CƠM BÌNH DÂN, vũng phản chiếu, vết nứt, mái
hiên sọc + diềm + bóng đổ, phản chiếu mặt đất ướt); lấp khoảng đen trống bằng
lớp FG/MG/BG + ánh sáng. Kiểm chứng: đếm chi tiết/frame trước/sau (mục tiêu
≥14 chi tiết nhìn thấy được ở shot establishing).

**F6. Xe buýt đọc ra xe buýt (scene/props chung):** thêm bánh xe, cửa, đèn
pha, biển tuyến vào xe buýt chung; kiểm chứng bằng một frame tĩnh (nhìn một
ảnh phải nhận ra xe buýt).

**F7. Hệ đạo cụ tổng quát (từ dữ liệu kịch bản):** đạo cụ vẽ từ dữ liệu có
cấu trúc (tên + màu + hình dạng cơ bản) thay vì danh sách hardcode; tối thiểu:
ô (dù), vé/giấy, túi, mũ — ô đỏ của TEST C phải xuất hiện và được cầm. Kiểm
chứng: render lại TEST C, ô đỏ nhìn thấy được trong tay An.

**F8. Đặc điểm nhân vật từ dữ liệu (character_art — `make_character_from_data`):**
áp dụng tuổi/tóc/phụ kiện từ dữ liệu Gemini/fallback (tóc bạc + búi tóc + còng
nhẹ cho người già; các đặc điểm khác theo template). Kiểm chứng: Bà Cụ khác
biệt rõ với An trong một frame tĩnh (silhouette + tóc).

**F9. Đa dạng shot + chuyển động máy trong đoạn dài (camera planner):** xen
kẽ shot (establishing/medium/close-up/OTS/reaction) theo đoạn thoại dài; thêm
chuyển động máy nhẹ (pan/dolly chậm) trong shot tĩnh dài. Kiểm chứng: hai
frame cách nhau 25s không còn giống hệt nhau.

**F10. Chạy phải đọc ra chạy:** tăng nghiêng người về trước + flight phase
rõ hơn trong `run_to`; kiểm chứng bằng frame giữa chu kỳ chạy.

## 7. Hạn chế & lưu ý trung thực

- TEST C dùng **fallback planner** (không có GEMINI_API_KEY trong môi trường
  subagent). Cần chạy lại bằng Gemini thật sau khi ATLAS cấp key để kiểm chứng
  planner Gemini trên kịch bản chưa thấy.
- faster-whisper không chạy được trong đợt này (lỗi `av.container` từ đợt B),
  nên không có kiểm chứng phiên âm từng từ cho TEST C; chỉ có bằng chứng RMS
  + phụ đề cho dòng cuối.
- Số đo quỳ/đi lấy từ quỹ đạo khớp ở thang motion test (H=783, view profile);
  số đo pixel lấy trực tiếp trên frame v12/TEST C. Hai nguồn nhất quán với
  nhau (đầu 358px, tay hợp nhất, mặt lỗi).
- Lần đo đầu tiên của tay→ví (540.7px) là LỖI STAGING trong script đo của
  chính subagent (nhân vật chưa đi tới ví); đã đo lại đúng staging của product
  renderer: 0.0px. Không có lỗi tiếp xúc tay–ví.
- Không sửa bất kỳ file nào dưới `ai_clip_studio/` trong Phase 1 (đúng lệnh).
  Mọi file mới đều nằm dưới `~/workspace/acceptance_loop/`.

## 8. Files & liên kết

- Báo cáo này: `~/workspace/acceptance_loop/BAO_CAO_TEST_C.md`
- Số đo: `~/workspace/acceptance_loop/test_c_diag/measure_v12.json`
  (script: `measure_v12.py`)
- Ảnh bằng chứng: `~/workspace/acceptance_loop/test_c_diag/evidence_sheet.png`
- Frame v12: `~/workspace/acceptance_loop/test_c_diag/v12_frames/` (t=3/8/20/30/45/60 + crop mặt/tay/chân)
- Frame TEST C: `~/workspace/acceptance_loop/test_c_diag/testc_frames/` (t=1/8/15/19/23/27)
- Log chạy TEST C: `~/workspace/acceptance_loop/product_proof/test_c_v2.log`,
  kết quả: `test_c_v2_result.json`, log server: `server_testc.log`
- TEST C draft (Drive TEST): https://drive.google.com/file/d/1D4io24d4jPMH04OKK8VJ2gLJJtUTxbon/view
- QA_REPORT TEST C (Drive TEST): `1ToFyStUlL4jv0-NTcy1x0PVbo8Gb7nUZ`

---
*Phase 2 (sửa engine + render lại + chứng minh trước/sau) chỉ bắt đầu sau khi
ATLAS nói "go".*
