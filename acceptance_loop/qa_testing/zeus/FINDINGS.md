# Kiểm thử trực quan — Zeus Ep1 bản v3 (req_b2287c8ab641)

- File: `~/workspace/agent/jobs/req_b2287c8ab641/draft.mp4` — 284,71 giây, 6833 frames, 1920×1080, 24fps.
- Phương pháp: trích frame giữa của cả 88 shot (theo `timeline.json`), xem trực tiếp 8 contact sheet + frame phóng to ở các điểm then chốt (chuyền tia sét 197/198/199s, shot #51, end card, OTS #40, lò rèn, 4 dải walk). Đối chiếu với audit cũ (`ZEUS_FRAME_AUDIT.md`, job req_e0b777f729a5) và dossier RicksClips.
- Vai trò: chỉ kiểm thử, không sửa code, không render lại. Không chấm điểm số — chỉ mô tả những gì đã thấy.

## Tóm tắt

- Không còn xe buýt ở cảnh 10, không còn hộp nâu, đủ 14 nhân vật (Cyclopes có mặt ở lò rèn), hang động đọc được, end card + disclaimer đúng.
- Nhóm lỗi nặng nhất còn lại: **framing của các shot object_insert** (chỉ thấy chân, hoặc chỉ thấy đầu khổng lồ, hoặc không thấy vật gì), **shot #51 nhân vật đi ra khỏi khung hình** để lại khung hình trống, **tia sét chuyền tay không đọc được hành động chuyền**, **4 đạo cụ không được vẽ** (đinh ba, mũ tàng hình, xích, tảng đá) trong khi lời thoại nêu tên chúng, **Cyclopes có 2 mắt** trong khi lời thoại nói "một mắt".
- Đếm theo shot: 67/88 shot có ít nhất một vấn đề được ghi nhận (kể cả lỗi nhẹ như dải nền trống). 12 shot có lỗi nghiêm trọng. Chi tiết theo mã lỗi ở bảng cuối.

## Danh sách lỗi

Mức độ: **Nghiêm trọng** = người xem thấy ngay là sai/hỏng; **Trung bình** = thấy rõ khi xem kỹ, làm giảm chất lượng; **Nhẹ** = tì vết.

### Nghiêm trọng

1. **Shot #51, cảnh 7, extreme_close_up, 160.14–163.62s — nhân vật đi ra khỏi khung hình, nửa sau shot là khung hình trống.** Xem 3 frame trong shot: lúc 160.5s đầu to ở mép trái dưới; lúc 162.0s và 163.4s chỉ còn một lát đầu ở mép phải + một ngọn đuốc, còn lại là nền tối trống. Đây là shot ECU đặt trên một shot nhân vật đang đi — khung hình đóng băng trong khi nhân vật đi ra ngoài. Bằng chứng: `detail_exit51_strip.png`, `sheet_5.png`.
2. **Shot #17, cảnh 3, object_insert, 50.71–52.05s — chỉ thấy chân.** Đầu bị cắt khỏi khung hình, chân chiếm gần hết khung hình, hòn đá nhỏ nằm gần hông. Người xem không hiểu shot này nói về vật gì. Bằng chứng: `sheet_2.png`.
3. **Shot #20, cảnh 3, object_insert, 56.60–59.14s — chỉ thấy chân.** Hai chân khổng lồ chiếm 2/3 khung hình, đầu bị cắt, hòn đá nhỏ ở hông. Bằng chứng: `sheet_2.png`.
4. **Shot #30, cảnh 4, object_insert, 85.55–86.72s — chỉ thấy chân.** Thân trên bị cắt, chân + hòn đá ở giữa khung hình, không thấy đầu. Bằng chứng: `sheet_3.png`.
5. **Shot #47, cảnh 6, object_insert, 146.30–148.88s — chỉ thấy chân của 3 người.** Đầu của cả 3 nhân vật đều bị cắt ở mép trên, chân chiếm khung hình, hòn đá nhỏ ở hông người giữa. Bằng chứng: `sheet_4.png`.
6. **Shot #76, cảnh 10, object_insert, 246.23–247.56s — một cái chân + sàn trống, không có vật gì.** Cả shot là nền gạch lát với một chân và một bàn tay buông thõng ở giữa. Insert không có đối tượng. Bằng chứng: `sheet_7.png`.
7. **Shot #42, cảnh 6, object_insert, 129.44–132.00s — 4 cái đầu khổng lồ, vật thì bé tí.** Hòn đá chỉ là một hình lục giác nhỏ kẹp giữa hai đầu; đầu trái và đầu phải đều bị cắt ở mép. Insert không cho xem vật. Bằng chứng: `sheet_4.png`.
8. **Shot #62, cảnh 8, object_insert, 196.60–199.90s (cảnh chuyền tia sét) — không đọc được hành động chuyền tay; khối đen dưới tia sét; glow vàng phủ gần hết khung hình.** Đã xem frame đầy đủ ở 197/198/199s: tia sét vàng hình zigzag CÓ đọc được, nằm gần giữa khung hình — nhưng nó cắm trên một khối đen đặc (to hơn cả tia sét, trông như một cái bao đen chứ không phải bàn tay); cả khung hình phủ một quầng vàng làm mờ tường gạch; trong khung hình chỉ có chân, không thấy tay, không thấy người cho và người nhận — người xem không thể biết đây là cảnh hai người chuyền tay. Bằng chứng: `detail_handover_198.0.png`, `detail_handover_strip.png`, `sheet_6.png`.
9. **Cyclopes có 2 mắt, cảnh 8, shot #57–#65 — mâu thuẫn trực tiếp với lời thoại.** Lời thoại nói "những người khổng lồ một mắt, gọi là Cyclopes" nhưng tất cả nhân vật ở lò rèn đều có 2 mắt oval như mọi nhân vật khác. Đã phóng to kiểm tra đầu của 2 Cyclopes ở shot #60. Bằng chứng: `detail_forge60_heads.png`, `sheet_5.png`, `sheet_6.png`.
10. **Đinh ba không được vẽ — shot #62, lời thoại "Poseidon nhận cây đinh ba" nhưng trong khung hình không có cây đinh ba nào** (cũng không xuất hiện ở bất kỳ frame giữa nào trong cả 88 shot). Bằng chứng: `sheet_6.png`.
11. **Mũ tàng hình không được vẽ — shot #63, lời thoại "Còn Hades nhận chiếc mũ…" nhưng không nhân vật nào đội mũ** (không xuất hiện ở bất kỳ frame giữa nào). Bằng chứng: `sheet_6.png`.
12. **Xích và tảng đá không được vẽ — không xuất hiện ở bất kỳ frame giữa nào trong cả 88 shot.** (Hòn đá nhỏ hình lục giác xám thì có vẽ và xuất hiện nhiều lần; tảng đá lớn thì không.) Bằng chứng: `sheet_1.png`–`sheet_8.png`.

### Trung bình

13. **ENV-BLOB: ellipse magenta phẳng trên bệ trắng — shot #19 (cảnh 3, 54.06s), #21 (59.14s), #37 (cảnh 4, 108.62s).** Một hình ellipse màu magenta/hồng đậm đặt trên hộp trắng, rất nổi ở góc dưới-trái khung hình, không đọc được là vật gì. Ở #37 nó bị cắt ở mép trái và chiếm một mảng lớn. Bằng chứng: `sheet_2.png`, `sheet_4.png`.
14. **ENV-BLOB: vòm ellipse xanh dương trên mái nhà — shot #36, #37, #38, #39, #40, #41 (cảnh 4–5).** Một ellipse xanh đậm phẳng nằm trên mái các ngôi nhà trắng ven biển; nhìn rõ nhất ở frame phóng to của shot #40. Bằng chứng: `detail_ots40.png`, `sheet_4.png`.
15. **Shot #40, cảnh 5, over_the_shoulder, 120.22–125.37s — đầu nhìn từ sau lưng là một đĩa hai màu.** Nửa trên của đầu đặc màu xanh navy đậm, nửa dưới màu trắng — trông như một cái mũ/một lỗi tô màu chứ không phải sau gáy. Đã xem frame đầy đủ. Bằng chứng: `detail_ots40.png`, `sheet_4.png`.
16. **Shot #57, cảnh 8, object_insert, 185.27–187.09s — 2 đầu khổng lồ che gần hết khung hình**, tia sét chỉ là ký hiệu nhỏ trên một cái hòm gỗ ở giữa. Bằng chứng: `sheet_5.png`.
17. **Shot #68, cảnh 9, extreme_close_up, 213.83–219.77s (dài 5.94s) — 3 đầu khổng lồ**, đầu phải bị cắt ở mép. Bằng chứng: `sheet_6.png`.
18. **Shot #74, cảnh 9, close_up, 239.29–245.16s (dài 5.87s) — 3 đầu to**, đầu phải bị cắt ở mép. Bằng chứng: `sheet_7.png`.
19. **Shot #79, cảnh 10, extreme_close_up, 250.76–254.16s — 2 đầu khổng lồ trên nền tối trơn.** Bằng chứng: `sheet_7.png`.
20. **Shot #85, cảnh 10, close_up, 271.54–276.86s — 2 đầu to chồng lên nhau thành hình số 8** (xem thêm lỗi chồng hình #26). Bằng chứng: `sheet_8.png`.
21. **Shot #56, cảnh 7, object_insert, 179.69–185.27s (dài 5.58s) — insert không có vật gì.** Chỉ có 2 nhân vật đứng, không thấy đối tượng nào. Bằng chứng: `sheet_5.png`.
22. **Shot #58, cảnh 8, object_insert, 187.09–188.31s — khung hình cắt thân/chân**, tia sét vàng nhỏ ở vùng tay/hông, đọc được nhưng bé. Bằng chứng: `sheet_5.png`.
23. **Phụ đề tách từ ghép qua 2 dòng (line wrap):**
    - Shot #3 (5.52s): "cha bạn chưa từng nuốt sống năm anh / chị em" — tách cụm "anh chị em".
    - Shot #54 (170.78s): "Và còn có những người khổng lồ sở / hữu một" — tách từ "sở hữu".
    Bằng chứng: `sheet_1.png`, `sheet_5.png`. (Quy tắc chống mồ côi vẫn giữ được: dòng cuối luôn ≥ 2 token; nhưng cụm từ vẫn bị tách.)
24. **Phụ đề tách từ ghép qua 2 lần hiển thị liên tiếp (phrase tiling) — 9 trường hợp trong `subtitles.json`, từ lẻ hiện một mình chỉ 0.16–0.32 giây:**
    - "điều tương" + "tự." (L3, 24.78–27.36s, thấy ở shot #9)
    - "quyền" + "lực." (L3, 21.62s)
    - "vị" + "thần," (L2, 11.95s)
    - "đánh" + "bại bởi một hòn đá." (L11, 79.87s)
    - "được giải" + "thoát." (L21, 147.37s, thấy ở shot #46–47)
    - "trăm tay tham" + "chiến," (L32, 229.15s, thấy ở shot #71)
    - "có thể tạo" + "ra." (L27, 196.09s)
    - "Olympus bắt" + "đầu." (L36, 257.32s, thấy ở shot #80)
    - "để mặc" + "áo mỗi sáng." (L25, 178.53s)
    Đây là lỗi hệ thống của việc chia cụm phụ đề, chưa từng được ghi nhận ở audit cũ.
25. **Nhân vật chồng lên nhau (đầu chồng đầu, đọc như một người hai đầu) — 11 shot:** #31, #33, #43, #44, #46, #49, #73, #77, #83, #84, #85. Nặng nhất: #84 (người thứ hai có hai đầu chồng nhau), #85 (hai đầu chồng thành hình số 8), #31/#33 (hai đầu dính nhau ở hang tối). Bằng chứng: `sheet_3.png`–`sheet_8.png`.
26. **Framing lặp lại giống hệt ở các shot liên tiếp:** #0/#1 (gần như cùng một khung hình, 1.20s mỗi shot), #10/#11, #12/#13 (close_up và medium nhưng framing y hệt nhau), #75/#78 (cùng đội hình 5 người). Người xem không cảm nhận được cú cắt. Bằng chứng: `sheet_1.png`, `sheet_2.png`, `sheet_7.png`.
27. **Loại shot ghi một đằng, framing một nẻo:** #8 ghi close_up nhưng framing rộng, nhân vật nhỏ; #12 ghi close_up nhưng y hệt medium #13; #45 ghi close_up nhưng 6 nhân vật đứng xa. Bằng chứng: `sheet_1.png`, `sheet_2.png`, `sheet_4.png`.
28. **Nhân vật bị cắt ở mép khung hình — 10 shot:** #5 (người phải), #22 (đầu bị cắt ở mép trên), #32 (người phải), #41 (đầu phải), #61 (nửa đầu phải), #63 (nửa đầu phải), #74 (đầu phải), #82 (nửa người phải), #86 (nửa người phải), #18 (chi khổng lồ ở mép phải). Bằng chứng: các sheet tương ứng.
29. **Titanomachy đọc tĩnh — shot #69 (tracking, 219.77s) và #70 (reaction, 223.27s).** Dải 5 frame của #69 cho thấy các nhân vật gần như đứng yên suốt shot; #70 lời thoại nói "vẫn đang ném sét vào họ hàng" nhưng hình ảnh chỉ có 5 người đứng thành hàng, không tư thế ném, không thấy tia sét trong tay. Bằng chứng: `walk_strips.png`, `sheet_6.png`.
30. **Shot tracking nhưng nhân vật đi tại chỗ, không di chuyển — shot #44 (134.74–140.68s).** Dải 5 frame cho thấy 6 nhân vật gần như giữ nguyên vị trí, chân chỉ nhúc nhích nhẹ — đọc như đứng yên chứ không phải đang đi. (Ngược lại, shot #16 và #50 có nhân vật di chuyển thật qua khung hình và đọc được là đang đi.) Bằng chứng: `walk_strips.png`.
31. **Búa rèn không đọc rõ.** Đe + tia lửa ở lò rèn đọc tốt (shot #59–#65), nhưng không frame giữa nào cho thấy rõ cây búa trong tay Cyclopes. (Chỉ kết luận trên frame giữa — búa có thể xuất hiện ở thời điểm khác trong shot.)

### Nhẹ

32. **Dải nền trước trống (foreground trống, nhân vật nhỏ ở nửa trên) — 12 shot:** #4, #7, #8, #40, #55, #66, #71, #72, #73, #76, #81, #83. Dạng nhẹ nhất của họ FR-EMPTY; khung hình trông trống trải, phụ đề nằm trơ trọi trong dải trống.
33. **Mây ellipse xám phẳng trên trời — cảnh 9, shot #66–#74.** Các ellipse xám trơn lơ lửng, đọc như hình khối chứ không như mây (mức độ nhẹ hơn blob magenta/xanh).
34. **Khối hộp đen trơn lớn ở tiền cảnh trong hang — shot #31, #35, #55.** Một hình chữ nhật đen không chi tiết chiếm góc phải khung hình.
35. **Hecatoncheires (người khổng lồ trăm tay) vẽ như người thường 2 tay — shot #75.** Lời thoại trước đó nhấn mạnh "một trăm cánh tay" nhưng nhân vật không có dấu hiệu nào khác biệt.
36. **Chiếc cốc chỉ đọc được lờ mờ.** Cốc xuất hiện như một hình chữ nhật trắng nhỏ ở tay nhân vật giữa trong shot #44/#45; cảnh trao cốc không đọc rõ qua các shot insert #42/#47 (hai shot này lần lượt chỉ thấy đầu và chân).
37. **Vòng tròn vàng lơ lửng không rõ là gì — shot #65**, giữa hai nhân vật ở lò rèn (có thể là một đạo cụ/vòng hào quang nhưng người xem không đọc ra).
38. **Shot #29 (84.14s): nhân vật cúi nhặt đồ nhưng đầu vẫn giữ ngang** trong khi thân gập xuống — tư thế hơi lệch khớp, mức nhẹ.
39. **Shot #18 (52.05s): một chi khổng lồ màu xanh đậm chiếm mép phải khung hình**, khó hiểu là bộ phận của ai.

## Đối chiếu các lỗi đã biết từ trước (xác nhận / bác bỏ)

| Lỗi đã biết | Kết quả ở bản v3 |
|---|---|
| Khối đen dưới tia sét (dark grip mass) | XÁC NHẬN — shot #62, frame 198s: khối đen đặc to hơn tia sét |
| Glow loang khi zoom (glow wash) | XÁC NHẬN — shot #62: quầng vàng phủ gần hết khung hình |
| ENV-BLOB | XÁC NHẬN — ellipse magenta (#19, #21, #37), vòm xanh (#36–#41), mây xám (#66–#74) |
| 4 đạo cụ không vẽ (đinh ba, mũ, xích, tảng đá) | XÁC NHẬN — vắng mặt ở cả 88 frame giữa |
| Đầu OTS thành đĩa đen | XÁC NHẬN — shot #40: đĩa hai màu navy/trắng |
| Titanomachy tĩnh | XÁC NHẬN — shot #69, #70 |
| Lỗi framing close-up | XÁC NHẬN — #51 (ra khỏi khung), #22 (cắt đầu), FR-HEAD #68/#74/#79/#85 |
| Xe buýt ở cảnh 10 | ĐÃ HẾT — 0/13 shot cảnh 10 có xe buýt (đã kiểm tra từng shot #75–#87) |
| Hộp nâu (brown-box props) | ĐÃ HẾT — không còn hộp nâu; đá/bolt/cốc đều là hình học |
| Thiếu nhân vật (cast 4/14) | ĐÃ HẾT — đủ 14 nhân vật, Cyclopes có mặt ở lò rèn, anh chị em có mặt ở cảnh 6 |
| Hang tối không đọc được | ĐÃ HẾT — các shot hang (#16, #25–#35, #50–#56) đều đọc được nhân vật |
| Tách từ "tiết / kiệm" | ĐÃ HẾT — "tiết kiệm" giờ nằm chung một dòng (shot #13) |
| End card + disclaimer | ĐẠT — shot #87, chữ căn giữa, đọc rõ |

## Lỗi MỚI chưa từng được ghi nhận

- Tách từ ghép qua 2 lần hiển thị phụ đề liên tiếp (9 trường hợp, mục 24).
- Tách từ ghép qua line wrap "sở / hữu" (#54) và "năm anh / chị em" (#3).
- Cyclopes 2 mắt mâu thuẫn lời thoại "một mắt" (mục 9).
- Chồng hình: 11 shot có nhân vật chồng lên nhau, đọc như hai đầu (mục 25).
- Framing lặp giống hệt ở shot liên tiếp (mục 26) và loại shot/framing không khớp (mục 27).
- Tracking shot đi tại chỗ (#44) và tĩnh hoàn toàn (#69).
- Insert #76: chân + sàn trống, không vật gì.
- Vòng vàng lơ lửng #65; Hecatoncheires 2 tay #75.

## Nhận xét theo hạng mục

- **Camera:** Yếu nhất. Insert là điểm hỏng hệ thống: 7/13 shot object_insert có framing chân/đầu/không vật; 1 shot ECU mất nhân vật khỏi khung (#51); nhiều shot lặp framing và nhiều nhân vật bị cắt mép. Các shot medium/establishing nhìn chung ổn, camera đứng yên và cắt cứng đúng nguyên tắc.
- **Nhân vật:** Thiết kế nhất quán (đầu tròn, mắt oval, chân tay mảnh, bóng dưới chân), chân thường đặt đúng mặt đất, không thấy chân lơ lửng hay chìm rõ rệt ở frame giữa. Điểm trừ: đầu OTS hai màu (#40), Cyclopes thiếu đặc điểm một mắt, Hecatoncheires thiếu đặc điểm trăm tay, và các shot chồng hình làm nhân vật đọc như hai đầu.
- **Animation:** Đi bộ có di chuyển thật thì đọc được (#16, #50: chân xen kẽ, bàn chân đặt đất, không thấy gối gập ngược ở mẫu đã xem). Nhưng nhiều shot "tracking" thực chất đứng yên hoặc đi tại chỗ (#44, #69); cảnh đánh nhau Titanomachy không có động tác đánh; cảnh chuyền tia sét không đọc được hành động chuyền. Tư thế cúi nhặt ở #29 hơi lệch.
- **Môi trường:** Lò rèn là môi trường đọc tốt nhất (lò, đe, tia lửa, hòm gỗ). Đền, thị trấn ven biển, chiến trường đọc được nhưng phẳng và lặp lại; dải nền trước trống xuất hiện ở 12 shot. Blob magenta/vòm xanh vẫn còn ở 6 shot; hang tối đã đọc được nhưng đơn điệu (sàn gạch + hộp đen + một đuốc). Không còn xe buýt.
- **Đạo cụ:** Tia sét đọc được (zigzag vàng, có glow) nhưng tay cầm đọc thành khối đen; hòn đá đọc được (lục giác xám, thấy khi cầm và khi nằm đất); cốc chỉ lờ mờ; đe đọc tốt; đinh ba, mũ tàng hình, xích, tảng đá vắng mặt hoàn toàn; búa không đọc rõ.
- **Phụ đề:** Có mặt suốt phần thoại, một cỡ chữ nhất quán, không tràn khung, không thiếu phụ đề ở frame đã xem. Lỗi còn lại: tách từ ghép — 2 chỗ qua line wrap và 9 chỗ qua chia cụm theo thời gian (từ lẻ hiện một mình 0.16–0.32s). Không còn dòng mồ côi một token ở line wrap.

## Đếm theo mã lỗi (88 frame giữa)

| Mã | Số shot |
|---|---|
| FR-LEG (chân chiếm khung / đầu bị cắt, insert) | 7 (#17, #20, #23, #30, #47, #58, #76) |
| FR-HEAD (đầu khổng lồ) | 6 (#42, #57, #68, #74, #79, #85) |
| FR-EXIT (nhân vật ra khỏi khung) | 1 (#51) |
| FR-EMPTY (nền trống / nhân vật bé) | 12 |
| FR-EDGE (bị cắt ở mép) | 10 |
| PROP-BOX (hộp nâu) | 0 |
| ENV-BLOB (magenta/xanh) | 6 shot (#19, #21, #36, #37, #38, #39, #40, #41 — một số shot có cả hai loại) |
| ENV-BUS | 0 |
| ENV-DARK (hang không đọc được) | 0 |
| SUB-SPLIT (tách từ qua dòng) | 2 (#3, #54) + 9 tách qua chia cụm thời gian |
| STAGE (dàn dựng không cho thấy nội dung shot) | 5 (#42, #56, #62, #70, #76) |
| CAST/trait (thiếu đặc điểm, thiếu đạo cụ) | Cyclopes 2 mắt (#57–#65); 4 đạo cụ vắng mặt toàn bộ |
| OVERLAP (chồng hình) | 11 |
| REPEAT (framing lặp) | 4 cặp |

## File bằng chứng

- `sheet_1.png` … `sheet_8.png`: frame giữa của 88 shot, có nhãn (số shot, cảnh, loại shot, thời gian bắt đầu, event_ids).
- `frames/mid_00.png` … `frames/mid_87.png`: frame giữa từng shot ở độ phân giải đầy đủ.
- `detail_handover_197.0.png`, `detail_handover_198.0.png`, `detail_handover_199.0.png`, `detail_handover_strip.png`: cảnh chuyền tia sét.
- `detail_exit51_strip.png`: shot #51 ở 160.5/162.0/163.4s.
- `detail_endcard.png`: end card + disclaimer ở 282s.
- `detail_ots40.png`: shot OTS #40 ở 122.8s.
- `detail_forge60.png`, `detail_forge60_heads.png`: lò rèn, đầu Cyclopes.
- `walk_strips.png`: dải 5 frame của 4 shot tracking (#16, #44, #50, #69).
