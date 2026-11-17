# BÁO CÁO KIỂM THỬ — AI Clip Studio

- Ngày kiểm thử: 2026-11-13 (buổi sáng, giờ +07)
- Vai trò: kiểm thử viên — chỉ chạy thử, soi lỗi, báo cáo kèm bằng chứng. **Không sửa code, không render lại ngoài một bản draft kiểm thử luồng, không push.**
- Đối tượng:
  1. Bản draft Hitler Ep1 đã giao — job `req_2d272798ce5e` (86.38s, 2073 frames, 33 shot).
  2. Bản draft Zeus Ep1 v3 đã giao — job `req_b2287c8ab641` (284.71s, 6833 frames, 88 shot).
  3. Luồng sản phẩm qua API `:8788` (validate → analyze → preflight → draft) + một bản draft Ep1 mới render qua đúng luồng (`req_d3791f47e661`).
- Phương pháp: trích frame giữa của MỌI shot từ chính file MP4 đã giao, xem trực tiếp từng contact sheet; kiểm tra các điểm then chốt ở độ phân giải đầy đủ; đối chiếu hồ sơ `subtitles.json` / `timeline.json` / `action_trace.json` của từng job. Các lỗi nghiêm trọng nhất đều do ATLAS xem lại trực tiếp frame gốc trước khi ghi vào báo cáo này.

## Kết quả tổng quan

| Hạng mục | Kết quả |
|---|---|
| Luồng API (9 kiểm thử) | ĐẠT 9/9, 1 quan sát cần Mai quyết định (mục 1.3) |
| Draft Ep1 mới qua luồng API | TECHNICAL_PASS, §19 PASSED (9/9 câu, sai số tối đa 0.02s), đã up Drive |
| Kiểm thử trực quan Ep1 | **23 lỗi: 5 nghiêm trọng, 11 trung bình, 7 nhẹ** |
| Kiểm thử trực quan Zeus v3 | **39 lỗi; 12 shot có lỗi nghiêm trọng; 67/88 shot có ít nhất 1 vấn đề** |
| Lỗi hệ thống chung | Framing insert, lặp khung hình, tách từ ghép phụ đề, đầu OTS thành đĩa, phụ đề che dòng ghi công bản đồ |

Kết luận của kiểm thử viên: **luồng sản phẩm chạy đúng đầu-cuối; chất lượng hình ảnh của cả hai bản draft đều chưa đạt để giao.** Các lỗi nặng nhất đều là lỗi kể chuyện bằng hình ảnh: hành động quan trọng không thấy được, nhân vật đứng trên bản đồ, cảnh chuyền tay không đọc được là chuyền tay.

**Tự sửa hai kết luận cũ của ATLAS (nói rõ để khỏi hiểu lầm):**
1. "TEST C framing PASS" trước đây chỉ đúng ở nghĩa hẹp: tia sét có đọc được và nằm giữa khung hình. Nhưng toàn bộ shot chuyền tay thì KHÔNG đọc được hành động chuyền (chỉ thấy chân, khối đen, glow loang). Về kể chuyện, shot này vẫn hỏng.
2. "Map shot đã kiểm tra trực quan" trước đây chỉ xem các shot bản đồ ở cảnh 2. Đợt soi toàn bộ này phát hiện cảnh 5 có nhân vật đứng TRÊN bản đồ (D2) và phụ đề che dòng ghi công (D4) — hai lỗi mà lần kiểm tra hẹp trước đó đã bỏ sót.

---

## 1. Kiểm thử luồng sản phẩm (API :8788)

Server khởi động lại lúc 08:21 (PID 11659) chỉ để phục vụ kiểm thử. Toàn bộ endpoint đều trả lời.

### 1.1. Kiểm thử API — 9/9 đạt

| # | Kiểm thử | Kết quả |
|---|---|---|
| T1 | Validate kịch bản Ep1 | 200, `valid=true`, hash `709ef2f0…` đúng |
| T2 | Validate kịch bản Zeus | 422, đúng 1 lỗi V1E009 (HEAD_RATIO 0.30 của Cronus) — đúng thiết kế parser nghiêm ngặt |
| T3 | Validate văn bản linh tinh | 200, `format=freeform`, `valid=true` — xem quan sát 1.3 |
| T4 | Validate kịch bản rỗng | 400, `script too short (min 10 chars)` |
| T5 | Validate thiếu trường script | 400, cùng thông báo |
| T6 | Analyze Ep1 | 200, `analysis_id` được cấp, planner `v1` (adapter xác định, ghi rõ "no Gemini enrichment") |
| T7 | Preflight Ep1 | 200, `passed=true`, 17 kiểm tra gồm đủ 5 kiểm tra ngữ nghĩa |
| T8 | Preflight Zeus | 200, `passed=true` qua luật scale-variant (ghi rõ độ lệch) |
| T9 | Job không tồn tại | 404, thông báo rõ ràng |

Trang demo ở `/` phục vụ đủ 4 bước Validate / Analyze / Preflight / Draft.

### 1.2. Draft Ep1 mới qua đúng luồng API — ĐẠT kỹ thuật

- Job `req_d3791f47e661`, 202 queued → `CREATIVE_REVIEW_REQUIRED` sau ~11.5 phút, không lỗi.
- TECHNICAL_PASS; kiểm tra MP4 §19 PASSED, failures rỗng, 9/9 câu thoại đúng vị trí, sai số tối đa 0.02 giây; isolation PASSED; 1920×1080, 24fps, h264, 86.38 giây, 39,108,180 bytes.
- Drive upload: file `1O5cHm1Z8474qDSpbJI6ZOJReY7no4Afs` (đã xác minh) + QA report + manifest + contact sheet + motioncanvas_spec.
- Hai quan sát từ hồ sơ của job mới (không phải lỗi chặn, nhưng cần ghi nhận):
  - **2 event không tới được renderer** (`action_trace.json`: GAP_AT_renderer): `SC03_SH02_ACT03` "Cổ tay chuyển động tự nhiên" và `SC03_SH02_ACT04` "Hitler ký tên". Hành động ký tên trong kịch bản không có dispatch render nào. 11 gap còn lại thuộc họ compiler-mapped bypass đã biết.
  - Contact audit vẫn 2/4 như bản trước (thư 87% + túi treo — giới hạn đo lường đã biết, không phải lỗi render mới).
- **Kiểm chứng chéo bằng mắt:** 2 frame trích từ bản render mới (t=1.45s và t=60.94s) cho thấy lỗi D1 (đầu khổng lồ mở đầu) và D2+D4 (đứng trên bản đồ + phụ đề che ghi công) **vẫn còn trong code hiện tại** — không phải lỗi chỉ của bản cũ.

### 1.3. Quan sát cần Mai quyết định (không kết luận là lỗi)

- **Validate chấp nhận văn bản tự do:** dán văn bản không theo format STUDIO SCRIPT V1 vẫn được báo `valid: true` dạng "freeform" và đi vào luồng phân tích cũ. Đây là hành vi có chủ đích của luồng legacy, nhưng một người dùng dán nhầm nội dung sẽ không nhận được cảnh báo nào. Mai quyết định có cần chặn/cảnh báo hay giữ nguyên.

### 1.4. Giới hạn của đợt kiểm thử luồng

- Giao diện Next.js thật chưa chạy trong môi trường này (chỉ kiểm thử API + trang demo nhúng trong server). Không kết luận gì về UI.
- Chất lượng giọng đọc chưa được nghe kiểm chứng trong đợt này (kiểm tra §19 chỉ đo vị trí/đầy đủ, không đo phát âm).

---

## 2. Kiểm thử trực quan — Hitler Ep1 (req_2d272798ce5e)

Chi tiết đầy đủ: `ep1/FINDINGS.md` (kèm 5 contact sheet + sheet chuỗi cảnh 1 + sheet kiểm tra phụ đề).

### 2.1. Lỗi nghiêm trọng (5)

- **D1 — Hành động ví ở cảnh mở đầu gần như hoàn toàn ngoài khung hình.** Shot #0–#1 (0–5.8s) chỉ thấy một cái đầu khổng lồ, khung hình giống hệt nhau. Toàn bộ nhịp truyện mở đầu (lấy ví từ túi áo, mở ví bằng hai tay, nhìn vào ví, đóng ví, cất ví) diễn ra ngoài khung hình; ví chỉ ló ra ở mép dưới tại t=2.60s. Đã xem lại trực tiếp: ĐÚNG.
- **D2 — Nhân vật đứng TRÊN bản đồ châu Âu trong 4 shot liên tiếp.** Shot #21–#24 (54.26–65.29s): Hitler toàn thân đứng trên bản đồ, chân đặt lên khu vực Balkan/Biển Adriatic, che Áo-Hung/Serbia. Kịch bản yêu cầu shot bản đồ sạch. Trái ngược với các shot bản đồ cảnh 2 (không có nhân vật). Đã xem lại trực tiếp: ĐÚNG.
- **D3 — 4 shot bản đồ liên tiếp có khung hình giống hệt nhau.** Shot #5–#8 (~10 giây): cùng một khung bản đồ, không thấy highlight quốc gia hay zoom thay đổi; shot #8 mang loại `close_up` nhưng khung hình giống hệt `medium`/`establishing`.
- **D4 — Phụ đề che dòng ghi công nguồn bản đồ (bắt buộc theo CC BY 4.0)** trong mọi shot bản đồ có lời thoại (#6–#8, #21–#24). Dòng ghi công chỉ đọc trọn vẹn ở shot #5 (không phụ đề). Đã xem lại trực tiếp: ĐÚNG.
- **D5 — Shot insert #11 (0.56s) là hình ảnh trừu tượng**: bề mặt đỏ + một chân + cây bút nằm chéo, không tay, không giấy, không bối cảnh đọc được.

### 2.2. Lỗi trung bình (11) — tóm tắt

- D6: insert #9/#13 cắt đầu ở mép trên, bút+giấy nằm ở mép trái, không thấy "ngòi bút tiếp xúc mặt giấy".
- D7: close-up #26/#27 gần như giống hệt nhau; hành động giật mình/ngẩng đầu không đọc được.
- D8: #29/#30 gần như giống hệt nhau; cắt cảnh không tạo góc nhìn mới.
- D9: shot #4 gần như tĩnh trong 3.6 giây (chỉ thấy đầu đứng yên).
- D10: mặt Hitler khó đọc ở cận cảnh — ria mép thành thanh ngang đậm, mắt gần như không thấy, biểu cảm không phân biệt được; mặt người lính đọc rõ hơn hẳn. Đã xem lại trực tiếp: ĐÚNG.
- D11: phụ đề tách 3 từ ghép: "công / dân", "đoàn / quân" + "hùng / dũng" (tách qua cả dòng lẫn lần hiển thị), "số / 16".
- D12: **thời điểm phụ đề trên hình lệch khỏi hồ sơ `subtitles.json` tới ~2.5 giây ở line 8.** Hồ sơ ghi cụm "Cuối năm 1914," kết thúc ở 59.986s, nhưng trên hình nó còn tới ~62.2s; cụm tiếp theo chỉ xuất hiện từ ~62.5s. Đã đối chiếu hồ sơ và frame: ĐÚNG là hồ sơ và hình ảnh không khớp. Chưa kết luận có lệch với LỜI ĐỌC thật hay không — cần nghe kiểm chứng.
- D13: shot OTS #18 — đầu sau của người lính là đĩa tròn tối đặc. Đã xem lại trực tiếp: ĐÚNG.
- D14: thiếu túi hành quân ở cảnh hành quân/chiến hào; không có dân thường nào ở cảnh 1 dù kịch bản yêu cầu.
- D15: end card chữ lệch trái, nửa phải khung hình trống.
- D16: shot #14 — nhân vật trông như "mặc" cái bàn; bút nằm lẻ loi trên thảm.

### 2.3. Lỗi nhẹ (7) — tóm tắt

D17 nền đá trống ở establishing #2; D18 bóng đổ tách khỏi chân ~300px ở #20; D19 ellipse xám/cam trừu tượng trên trời chiến hào; D20 cột đèn nghiêng cắt góc + cờ bị cắt; D21 nhãn "Bỉ" rất nhỏ, "Nga" sát mép; D22 chân lính bị cắt ở #17; D23 nhân vật sát mép phải ở #25.

### 2.4. Những điểm đã kiểm tra và KHÔNG thấy lỗi

- Cảnh 1 đúng truyện ở 3 điểm từng bị lỗi nhiễm: **không ví trên mặt đất, không mưa, không cúi nhặt** (15 frame cảnh 1).
- Bản đồ đủ 7 nhãn, có dòng ghi công (khi không bị phụ đề che), không thấy biên giới hiện đại.
- Không có yếu tố hiện đại nào (ô tô, đèn LED, biển quảng cáo, điện thoại, xe tăng, quân phục WWII).
- End card + disclaimer có mặt, đúng nội dung. Phụ đề không có dòng mồ côi 1 token, cỡ chữ nhất quán, không tràn khung. Đi bộ đọc được ở các shot trung/cận trung. Thư đọc được ở #10.

### 2.5. Nhận xét theo hạng mục (Ep1)

- **Camera:** vấn đề lớn nhất. Lạm dụng close-up đầu to, nhiều cặp shot lặp khung hình, insert thường cắt mất vật thể hoặc đầu nhân vật. Các shot medium/two-shot ở cảnh 4 là tốt nhất.
- **Nhân vật:** thiết kế nhất quán; mặt Hitler khó đọc ở cận cảnh; tay 3 ngón đọc được ở khoảng cách trung bình.
- **Animation:** đi bộ đọc được; nhiều shot gần như tĩnh; hành động quan trọng không đọc được vì khung hình.
- **Môi trường:** đọc đúng bối cảnh ở mức tối thiểu; phẳng, thưa, thiếu lớp tiền cảnh và chi tiết so với tham chiếu RicksClips.
- **Đạo cụ:** ví gần như không thấy; thư/bút đọc được một phần; túi hành quân vắng mặt.
- **Phụ đề:** chữ rõ, nhất quán; còn tách từ ghép, che ghi công, lệch hồ sơ ở line 8.
- **Đúng kịch bản:** đi đúng thứ tự 6 cảnh, đủ 9 lời thoại, không có người dẫn chuyện ngoài. Lệch nhìn thấy được: ví mở đầu không thấy, đứng trên bản đồ, thiếu dân thường/túi, bản đồ cảnh 2 không thấy highlight thay đổi, cảnh hành quân chỉ có một mình.

---

## 3. Kiểm thử trực quan — Zeus Ep1 v3 (req_b2287c8ab641)

Chi tiết đầy đủ: `zeus/FINDINGS.md` (39 lỗi, kèm 8 contact sheet + frame phóng to then chốt + dải walk).

### 3.1. Lỗi nghiêm trọng (12 shot)

- **Shot #51 (cảnh 7, ECU, 160.14–163.62s) — nhân vật đi ra khỏi khung hình, nửa sau shot là khung hình trống.** Lúc 160.5s đầu to ở mép trái dưới; lúc 162.0s và 163.4s chỉ còn một lát đầu ở mép phải + ngọn đuốc. Đã xem lại trực tiếp: ĐÚNG.
- **Shot #62 (cảnh 8, insert chuyền tia sét, 196.60–199.90s) — không đọc được hành động chuyền tay.** Tia sét zigzag vàng CÓ đọc được và nằm giữa khung hình, nhưng nó cắm trên một khối đen đặc (to hơn cả tia sét, trông như cái bao chứ không phải bàn tay); quầng vàng phủ gần hết khung hình; trong khung hình chỉ có chân — không tay, không người cho, không người nhận. Đã xem lại trực tiếp ở 197/198/199s: ĐÚNG.
- **Insert chỉ thấy chân / chỉ thấy đầu (7 shot):** #17, #20, #30, #47 chỉ thấy chân, đầu bị cắt; #76 chỉ một chân + sàn trống, không có vật gì; #42 có 4 đầu khổng lồ, hòn đá bé tí kẹp giữa; #57 có 2 đầu khổng lồ. Lỗi framing insert là hệ thống, không phải một shot lẻ.
- **Cyclopes có 2 mắt (shot #57–#65)** trong khi lời thoại nói "những người khổng lồ một mắt". Đã phóng to kiểm tra đầu 2 Cyclopes ở shot #60: ĐÚNG, cả hai đều có 2 mắt oval.
- **4 đạo cụ không được vẽ ở bất kỳ frame giữa nào trong cả 88 shot:** đinh ba (lời thoại nêu tên ở #62), mũ tàng hình (#63), xích, tảng đá lớn. Hòn đá nhỏ, tia sét, chiếc cốc CÓ vẽ; búa rèn không đọc rõ ở frame giữa nào.

### 3.2. Lỗi trung bình và nhẹ — tóm tắt (xem FINDINGS.md để có đủ 39 lỗi)

- ENV-BLOB còn ở 6 shot: ellipse magenta (#19/#21/#37), vòm xanh trên mái (#36–#41), mây ellipse xám (#66–#74).
- OTS #40: đầu sau là đĩa hai màu navy/trắng. Chồng hình: 11 shot có đầu chồng đầu, đọc như người hai đầu (nặng nhất #84/#85).
- Framing lặp giống hệt ở 4 cặp shot liên tiếp (#0/#1, #10/#11, #12/#13, #75/#78); loại shot ghi một đằng, framing một nẻo (#8/#12/#45 ghi close_up nhưng framing rộng).
- 10 shot có nhân vật bị cắt ở mép. 12 shot có dải nền trước trống.
- Titanomachy đọc tĩnh (#69/#70: đứng thành hàng, không tư thế ném, không tia sét trong tay dù lời thoại nói đang ném sét). Tracking #44 đi tại chỗ, không di chuyển.
- Phụ đề: 2 chỗ tách từ qua line wrap ("sở / hữu", "năm anh / chị em") + **9 chỗ tách từ ghép qua 2 lần hiển thị liên tiếp** (tương/tự, quyền/lực, vị/thần, đánh/bại, giải/thoát, tham/chiến, tạo/ra, bắt/đầu, mặc/áo) — từ lẻ hiện một mình chỉ 0.16–0.32 giây. **Đã đối chiếu trực tiếp `subtitles.json`: 9/9 trường hợp đều có thật trong hồ sơ.** Đây là lỗi hệ thống của việc chia cụm phụ đề, chưa từng được ghi nhận trước đây.
- Hecatoncheires vẽ như người thường 2 tay (#75) dù lời thoại nhấn mạnh "một trăm cánh tay". Vòng tròn vàng lơ lửng không rõ là gì (#65). Hộp đen trơn ở hang (#31/#35/#55). Tư thế cúi nhặt hơi lệch khớp (#29). Chi khổng lồ ở mép (#18).

### 3.3. Những điểm đã hết / đã đúng (đối chiếu audit cũ)

- **Đã hết:** xe buýt ở cảnh 10 (0/13 shot), hộp nâu, thiếu nhân vật (đủ 14, Cyclopes có mặt ở lò rèn), hang tối không đọc được, tách từ "tiết / kiệm".
- **Đạt:** end card + disclaimer (shot #87, căn giữa, đọc rõ). Đi bộ có di chuyển thật thì đọc được (#16/#50: chân xen kẽ, bàn chân đặt đất, không thấy gối gập ngược ở mẫu đã xem). Lò rèn là môi trường đọc tốt nhất. Phụ đề có mặt suốt, một cỡ chữ, không tràn, không thiếu, không còn dòng mồ côi 1 token ở line wrap.

### 3.4. Nhận xét theo hạng mục (Zeus)

- **Camera:** yếu nhất. Insert hỏng hệ thống; 1 ECU mất nhân vật; nhiều framing lặp và cắt mép. Shot medium/establishing nhìn chung ổn, camera đứng yên + cắt cứng đúng nguyên tắc.
- **Nhân vật:** thiết kế nhất quán, chân thường đặt đúng đất; trừ đầu OTS hai màu, thiếu đặc điểm một mắt/trăm tay, chồng hình hai đầu.
- **Animation:** đi bộ có di chuyển thật đọc được; nhiều shot "tracking" đứng yên/đi tại chỗ; không có động tác đánh ở cảnh chiến trận; chuyền tay không đọc được.
- **Môi trường:** lò rèn tốt nhất; đền/biển/chiến trường đọc được nhưng phẳng, lặp; blob còn ở 6 shot; không còn xe buýt.
- **Đạo cụ:** tia sét/đá/cốc có; đinh ba/mũ/xích/tảng đá vắng mặt; đe tốt; búa không rõ.
- **Phụ đề:** nhất quán, không tràn — lỗi còn lại là tách từ ghép (dòng + thời gian).

---

## 4. Lỗi hệ thống chung (cả hai bản)

1. **Framing object_insert hỏng hệ thống:** insert thường cho thấy chân, đầu khổng lồ, hoặc không có vật gì — ở cả hai bản, nhiều shot.
2. **Lặp khung hình ở shot liên tiếp:** cắt cảnh không tạo góc nhìn mới (Ep1: #0/#1, #5–#8, #26/#27, #29/#30; Zeus: 4 cặp).
3. **Lạm dụng close-up đầu to**, đặc biệt ở đầu tập Ep1 và các shot ECU Zeus.
4. **Đầu nhìn từ sau lưng (OTS) thành đĩa tối đặc** — cả hai bản (#18 Ep1, #40 Zeus).
5. **Phụ đề tách từ ghép** — cả qua line wrap lẫn qua chia cụm theo thời gian (9 trường hợp Zeus đã đối chiếu hồ sơ; 3 trường hợp Ep1). Quy tắc chống mồ côi vẫn giữ được nhưng cụm từ vẫn bị tách.
6. **Nhân vật/đạo cụ theo kịch bản vắng mặt:** dân thường + túi hành quân (Ep1); đinh ba/mũ/xích/tảng đá + đặc điểm một mắt/trăm tay (Zeus).
7. **Shot "tracking" nhưng nhân vật đứng yên/đi tại chỗ** (Zeus #44/#69; Ep1 #4 gần như tĩnh).

## 5. Hạn chế của đợt kiểm thử này (nói rõ)

- Kết luận về đạo cụ vắng mặt dựa trên frame giữa của mỗi shot + frame then chốt; về lý thuyết một đạo cụ có thể xuất hiện ở thời điểm khác trong shot, nhưng không frame mẫu nào trong toàn bộ thời lượng cho thấy chúng.
- D12 (lệch phụ đề line 8): chỉ kết luận được hồ sơ và hình ảnh không khớp; có lệch với lời đọc thật hay không cần nghe kiểm chứng.
- Chất lượng giọng đọc (phát âm) không được nghe kiểm chứng trong đợt này.
- Giao diện Next.js thật chưa được kiểm thử (chỉ API + trang demo).
- Không chấm điểm số. Mọi nhận xét đều mô tả những gì đã thấy, kèm thời điểm và bằng chứng.

## 6. Bằng chứng đính kèm

- `ep1/FINDINGS.md` + 5 contact sheet + sheet chuỗi cảnh 1 + sheet kiểm tra phụ đề.
- `zeus/FINDINGS.md` + 8 contact sheet + frame phóng to (chuyền tia sét, shot #51, đầu Cyclopes, OTS, end card, dải walk).
- `newrender_check.png` + `newrender_t60.94b.png`: 2 frame từ bản draft kiểm thử luồng mới, xác nhận D1/D2/D4 vẫn còn trong code hiện tại.
- Hồ sơ job kiểm thử luồng: `draft_watch_result.json`, `api_flow_test*.py` (kịch bản kiểm thử API, không phải code sản phẩm).
