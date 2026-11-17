# Kiểm thử trực quan — Hitler Ep1 bản draft đã sửa (req_2d272798ce5e)

- File kiểm thử: `~/workspace/agent/jobs/req_2d272798ce5e/draft.mp4` (86.38 giây, 2073 frames, 1920x1080, 24fps)
- Ngày kiểm thử: 2026-11-13. Vai trò: kiểm thử viên, chỉ xem và báo cáo — không sửa code, không render lại.
- Phương pháp: trích frame GIỮA của cả 33 shot theo `timeline.json` (ranh giới shot tính bằng cộng dồn `duration`), cộng thêm 15 frame dày đặc ở cảnh 1 (0.30–15.50s) và các dải kiểm tra phụ đề ở line 8/line 9. Tất cả frame đều trích từ chính file MP4 đã giao, không phải từ thư mục frame rời.
- Lưu ý phương pháp: lần trích đầu tiên bị lỗi trộn stdin của ffmpeg khiến một số frame sai thời điểm; lỗi đã được phát hiện khi frame không khớp nhãn shot, toàn bộ frame đã xóa và trích lại sạch. Các sheet dưới đây đều từ lần trích lại.
- Đối chiếu: `RICKSCLIPS_REFERENCE_DOSSIER.md` (đầu tròn trắng lớn, mắt chấm, không ngón tay, cắt cứng giữa các shot tĩnh, nền 3 lớp chi tiết) và kịch bản `hitler_ep01_munich_1914.studio.md`.

## Bảng shot (ranh giới theo timeline.json)

| # | Cảnh | Loại shot | Thời gian | Ghi chú nhanh |
|---|---|---|---|---|
| 0 | SC1 | close_up | 0.00–2.90 | Đầu khổng lồ, ví gần như ngoài khung hình |
| 1 | SC1 | reaction | 2.90–5.80 | Đầu khổng lồ, khung hình giống hệt #0 |
| 2 | SC1 | establishing | 5.80–9.06 | Nhân vật nhỏ, nền đá trống |
| 3 | SC1 | tracking | 9.06–12.32 | Đi bộ đọc được |
| 4 | SC1 | close_up | 12.32–15.94 | Đầu khổng lồ gần như tĩnh |
| 5 | SC2 | medium | 15.94–16.74 | Bản đồ, không phụ đề |
| 6 | SC2 | establishing | 16.74–19.78 | Bản đồ, giống hệt #5 |
| 7 | SC2 | medium | 19.78–22.82 | Bản đồ, giống hệt #5 |
| 8 | SC2 | close_up | 22.82–26.21 | Bản đồ, giống hệt #5 |
| 9 | SC3 | object_insert | 26.21–27.26 | Đầu bị cắt mép trên, tay+bút ở mép trái |
| 10 | SC3 | medium | 27.26–29.05 | Cầm thư, đọc được |
| 11 | SC3 | object_insert | 29.05–29.61 | Trừu tượng, không đọc được |
| 12 | SC3 | medium | 29.61–32.79 | Ngồi viết; phụ đề tách "công dân" |
| 13 | SC3 | object_insert | 32.79–35.97 | Đầu bị cắt mép trên, giống #9 |
| 14 | SC3 | medium | 35.97–39.51 | Đứng sau bàn, bố cục khó đọc |
| 15 | SC4 | tracking | 39.51–42.51 | Hai nhân vật, đọc tốt |
| 16 | SC4 | medium | 42.51–44.78 | Hai nhân vật, đọc tốt |
| 17 | SC4 | shot_reverse_shot | 44.78–46.40 | Người lính, chân bị cắt mép dưới |
| 18 | SC4 | over_the_shoulder | 46.40–49.22 | Đầu sau là đĩa tròn tối |
| 19 | SC4 | reaction | 49.22–51.66 | Hai nhân vật cận, đọc được |
| 20 | SC5 | tracking | 51.66–54.26 | Hành quân; không thấy túi; bóng đổ tách khỏi chân |
| 21 | SC5 | establishing | 54.26–56.93 | Nhân vật đứng TRÊN bản đồ |
| 22 | SC5 | tracking | 56.93–59.60 | Nhân vật đứng TRÊN bản đồ |
| 23 | SC5 | object_insert | 59.60–62.27 | Nhân vật đứng TRÊN bản đồ |
| 24 | SC5 | medium | 62.27–65.29 | Nhân vật đứng TRÊN bản đồ |
| 25 | SC6 | tracking | 65.29–67.69 | Chiến hào, mưa; nhân vật sát mép phải |
| 26 | SC6 | close_up | 67.69–68.89 | Đầu khổng lồ |
| 27 | SC6 | close_up | 68.89–71.89 | Đầu khổng lồ, giống hệt #26 |
| 28 | SC6 | establishing | 71.89–74.55 | Chiến hào rộng; phụ đề tách "đoàn quân" |
| 29 | SC6 | tracking | 74.55–77.21 | Chiến hào, đi bộ đọc được |
| 30 | SC6 | medium | 77.21–79.87 | Giống hệt #29 |
| 31 | SC6 | close_up | 79.87–82.87 | Đầu khổng lồ |
| 32 | SC6 | end_card | 82.87–85.87 | Có disclaimer, chữ lệch trái |

## Danh sách lỗi

### Nghiêm trọng

**D1 — Hành động ví ở cảnh mở đầu gần như hoàn toàn ngoài khung hình; 2 shot đầu giống hệt nhau.**
Shot #0 (SC1, 0.00–2.90s) và #1 (SC1, 2.90–5.80s). Cả hai shot chỉ cho thấy một cái đầu khổng lồ chiếm hơn nửa khung hình, trên nền nhà phố giống hệt nhau. Ví chỉ ló ra ở mép dưới khung hình tại t=2.60s (một hình chữ nhật nâu bị cắt một nửa, cùng bàn tay). Người xem KHÔNG thấy được: lấy ví từ túi áo, mở ví bằng hai tay, nhìn vào ví, đóng ví, cất ví vào túi — toàn bộ nhịp truyện mở đầu của kịch bản (SC01_SH02/SH03) đều diễn ra ngoài khung hình. Bằng chứng: `sheet_1.png`, `sheet_sc1_sequence.png`, `frames/sc1_t2.60.png`.

**D2 — Nhân vật đứng TRÊN bản đồ châu Âu trong 4 shot liên tiếp.**
Shot #21–#24 (SC5, 54.26–65.29s). Hitler được vẽ toàn thân đứng trên bản đồ, chân đặt lên khu vực Balkan/Biển Adriatic, che khu vực Áo-Hung/Serbia. Kịch bản (SC05_SH01, LOCATION_OVERRIDE bản đồ) yêu cầu shot bản đồ sạch: hiển thị vị trí Bavaria, vùng Tây Flanders, tuyến di chuyển minh họa — không có nhân vật. Trái ngược hẳn với các shot bản đồ ở cảnh 2 (#5–#8) vốn không có nhân vật. Bằng chứng: `sheet_3.png`, `sheet_4.png`.

**D3 — 4 shot bản đồ liên tiếp có khung hình giống hệt nhau, đọc như hình tĩnh.**
Shot #5–#8 (SC2, 15.94–26.21s, ~10 giây). Cả 4 frame giữa đều cho thấy cùng một khung bản đồ, cùng tỉ lệ, không thấy thay đổi highlight quốc gia hay zoom giữa các frame. Shot #8 mang loại `close_up` nhưng khung hình giống hệt các shot `medium`/`establishing`. Bằng chứng: `sheet_1.png`, `sheet_2.png`.

**D4 — Phụ đề che dòng ghi công nguồn bản đồ (attribution) trong mọi shot bản đồ có lời thoại.**
Shot #6, #7, #8, #21–#24. Dòng "Map data © OpenHistoricalMap contributors (CC0, unless noted); boundary segments © … (CC BY 4.0)" nằm ở mép dưới khung hình, đúng vị trí phụ đề; phụ đề che phần giữa của dòng ghi công, có lúc (phụ đề 2 dòng ở ~62.5s) che gần hết. Dòng ghi công chỉ đọc trọn vẹn ở shot #5 (không có phụ đề). Đây là dòng bắt buộc theo giấy phép CC BY 4.0 của dữ liệu biên giới. Bằng chứng: `sheet_1.png`, `sheet_2.png`, `sheet_3.png`, `sheet_4.png`, `sheet_subbands.png`.

**D5 — Shot insert #11 trừu tượng, người xem không hiểu đó là gì.**
Shot #11 (SC3, 29.05–29.61s, chỉ 0.56 giây). Frame cho thấy: một bề mặt đỏ chiếm 2/3 khung hình, một chân + bàn chân dẹt thò từ mép trên, vài vạch mảnh, và một cây bút nằm chéo với ngòi trắng. Không có bàn tay, không có giấy, không có bối cảnh đọc được. Đây là một "flash" gây khó hiểu giữa cảnh văn phòng. Bằng chứng: `sheet_2.png`, `frames/shot_11_mid.png` (xem full-res).

### Trung bình

**D6 — Shot insert #9 và #13 cắt đầu ở mép trên, vật thể không nằm ở trung tâm.**
Shot #9 (SC3, 26.21–27.26s) và #13 (SC3, 32.79–35.97s). Cả hai đều là `object_insert` cho cảnh viết đơn, nhưng khung hình cho thấy đầu khổng lồ bị cắt ở mép trên, còn tay cầm bút + giấy nằm ở mép trái, nhỏ và khuất một phần. Insert không cho người xem thấy rõ "ngòi bút tiếp xúc mặt giấy" như kịch bản yêu cầu. Bằng chứng: `sheet_2.png`.

**D7 — Hai close-up #26/#27 gần như giống hệt nhau; hành động không đọc được.**
Shot #26 (SC6, 67.69–68.89s) và #27 (SC6, 68.89–71.89s). Cùng một cái đầu lớn, cùng nền chiến hào, cùng 2 hình ellipse xám trên trời. Hành động "giật mình, vai co lại, cúi người" (#26) và "từ từ ngẩng đầu, mưa rơi trên mặt" (#27) đều không đọc được từ khung hình — chỉ thấy đầu. Bằng chứng: `sheet_4.png`.

**D8 — Shot #29 và #30 gần như giống hệt nhau.**
Shot #29 (SC6, 74.55–77.21s) và #30 (SC6, 77.21–79.87s). Cùng góc, cùng vị trí nhân vật trong chiến hào, chỉ khác zoom rất nhẹ. Cắt cảnh không tạo ra góc nhìn mới. Bằng chứng: `sheet_4.png`.

**D9 — Shot #4 gần như tĩnh trong 3.6 giây.**
Shot #4 (SC1, 12.32–15.94s). Ba frame mẫu (12.80s, 14.13s, 15.50s) cho thấy cái đầu ở cùng vị trí, nền giống hệt, chỉ vài nét trên mặt thay đổi rất ít. Người xem cảm nhận như hình đứng yên. Bằng chứng: `sheet_1.png`, `sheet_sc1_sequence.png`.

**D10 — Mặt của Hitler khó đọc: ria mép thành thanh ngang đậm, mắt gần như không thấy.**
Nhiều shot (#0, #4, #20, #26, #27, #31). Ở full-res, ria mép vẽ thành một thanh ngang đậm với hai đầu tròn, đọc giống vật lạ hơn là ria mép; mắt không thấy hoặc chỉ là một vạch rất nhỏ trong nhiều frame. Biểu cảm (suy tư, thất vọng, mệt mỏi, sợ hãi) gần như không phân biệt được. Đối chiếu: mặt người lính ở #17/#19 có 2 mắt oval + miệng, đọc rõ hơn hẳn. Bằng chứng: `frames/sc1_t2.60.png`, `frames/shot_20_mid.png`, `sheet_3.png`.

**D11 — Phụ đề tách từ ghép qua dòng/cụm.**
- #12 (SC3, 31.67–34.45s): cụm "tôi đang sống ở Munich. Dù là công dân Áo," xuống dòng thành "…Dù là công / dân Áo," — tách "công dân".
- #28 (SC6, 71.89–74.24s): cụm "Nếu ai đó tưởng tượng những đoàn quân hùng" xuống dòng thành "…những đoàn / quân hùng" — tách "đoàn quân"; đồng thời cụm tiếp theo bắt đầu bằng "dũng tiến qua đồng cỏ," — tách "hùng dũng" qua hai lần hiển thị phụ đề.
- #23/#24 (SC5, ~62.5s): cụm "Trung đoàn Bộ binh Dự bị Bavaria số 16 của" xuống dòng thành "…Bavaria số / 16 của" — tách "số 16".
Bằng chứng: `sheet_2.png`, `sheet_4.png`, `sheet_subbands.png`.

**D12 — Thời điểm phụ đề trên hình lệch khỏi hồ sơ subtitles.json tới ~2.5 giây ở line 8 (cần nghe kiểm chứng).**
Cụm "Cuối năm 1914," vẫn còn trên màn hình ở 59.80s, 60.20s, 60.80s, 61.20s, 61.80s và 62.20s, trong khi `subtitles.json` ghi cụm này kết thúc ở 59.99s; cụm "Trung đoàn Bộ binh Dự bị Bavaria số 16 của" (hồ sơ ghi 59.99–62.69s) chỉ xuất hiện từ ~62.50s. Chưa kết luận lệch với LỜI ĐỌC thật hay không — vì phụ đề có thể bám theo nhịp nói thực của TTS thay vì chia đều theo hồ sơ; cần nghe kiểm chứng. Điều chắc chắn: hồ sơ và hình ảnh không khớp nhau. Bằng chứng: `sheet_subcheck.png`, `sheet_subbands.png`.

**D13 — Shot OTS #18: đầu sau của người lính là đĩa tròn tối đặc.**
Shot #18 (SC4, 46.40–49.22s). Phần đầu sau ở tiền cảnh phải là một đĩa tròn màu xanh đậm, gần như đặc, với một vầng trắng ở dưới — không đọc ra là sau đầu người, trông như một vật thể lạ che khung hình. Bằng chứng: `sheet_3.png`.

**D14 — Thiếu đạo cụ/diễn viên phụ theo kịch bản: không thấy túi hành quân; không thấy dân thường ở cảnh 1.**
- Túi hành quân: kịch bản yêu cầu trang phục quân sự có "Túi hành quân bằng vải" và SC05_SH02 yêu cầu "Túi hành quân dao động nhẹ", nhưng ở frame giữa của #20 (hành quân) và các shot chiến hào #25, #28–#31, không thấy túi nào trên người Hitler — hai tay trống.
- Dân thường: kịch bản SC01_SH01 yêu cầu "Người dân đi ngang tự nhiên", nhưng 15 frame cảnh 1 chỉ có một mình Hitler trên phố trống.
Bằng chứng: `sheet_1.png`, `sheet_3.png`, `sheet_4.png`, `frames/shot_20_mid.png`.

**D15 — End card: chữ lệch trái, nửa phải khung hình trống.**
Shot #32 (82.87–85.87s). Dòng disclaimer và dòng tên tập đều nằm ở nửa trái khung hình, căn trái, nửa phải là nền đen trống. Nội dung đọc được, nhưng bố cục lệch. Bằng chứng: `sheet_5.png`.

**D16 — Shot #14: nhân vật trông như "mặc" cái bàn.**
Shot #14 (SC3, 35.97–39.51s). Hitler đứng sau bàn gỗ nhưng bàn che khuất chân và nằm sát thân, khiến nhân vật trông như dính liền với bàn; một cây bút nằm lẻ loi trên thảm ở góc dưới phải. Bố cục khó đọc. Bằng chứng: `sheet_2.png`.

### Nhẹ

**D17 — Shot establishing #2 chủ yếu là nền đá trống.**
Shot #2 (SC1, 5.80–9.06s). Hơn 2/3 khung hình là nền đá lát lặp lại; nhân vật nhỏ ở giữa-phải; nhà ở mép trên bị cắt chỉ còn chân tường. Phố Munich đọc giống quảng trường trống hơn là đường phố có cửa hàng. Bằng chứng: `sheet_1.png`.

**D18 — Bóng đổ tách khỏi chân; vết lạ dưới chân ở #20.**
Shot #20 (SC5, 51.66–54.26s). Bóng ellipse tối nằm trên bãi cỏ, cách chân nhân vật khoảng 300px về phía trái — không nằm dưới chân. Dưới chân có một vết hình "v" nhỏ và vài vạch ngang lạ trên mặt đường. Bằng chứng: `frames/shot_20_mid.png`.

**D19 — Hình ellipse xám phẳng lơ lửng trên trời chiến hào; vệt cam ở mép.**
Shot #25–#27: hai hình ellipse xám phẳng lơ lửng trên trời, đọc như vật lạ (không rõ là mây hay khói). Shot #28: hai vệt ellipse màu cam ở mép phải khung hình, bị cắt một phần. Bằng chứng: `sheet_4.png`.

**D20 — Cột đèn nghiêng cắt góc khung hình; cờ bị cắt.**
Shot #2/#3: cột đèn đen nghiêng chéo cắt qua góc trái khung hình, trông như vạch lạ. Shot #15: lá cờ đỏ ở mép trên-phải bị cắt. Bằng chứng: `sheet_1.png`, `sheet_2.png`.

**D21 — Nhãn "Bỉ" trên bản đồ rất nhỏ và chen chúc; "Nga" sát mép.**
Các shot bản đồ: nhãn "Bỉ" nhỏ, nằm chen giữa Pháp/Đức, khó đọc ở kích thước xem thường; nhãn "Nga" nằm sát mép trên-phải. Các nhãn còn lại (Anh, Pháp, Đức, Áo-Hung, Serbia) đọc rõ. Bằng chứng: `sheet_1.png`.

**D22 — Shot #17: chân người lính bị cắt ở mép dưới.**
Shot #17 (SC4, 44.78–46.40s). Khung medium cắt ở cẳng chân, không thấy bàn chân. Chấp nhận được với medium shot nhưng hơi cụt. Bằng chứng: `sheet_3.png`.

**D23 — Shot #25: nhân vật sát mép phải, khung hình trống nhiều.**
Shot #25 (SC6, 65.29–67.69s). Hitler đứng sát mép phải, nhỏ; phần lớn khung hình là chiến hào trống ở bên trái. Bằng chứng: `sheet_4.png`.

## Những điểm đã kiểm tra và KHÔNG thấy lỗi

- **Cảnh 1 đúng truyện ở 3 điểm từng bị lỗi nhiễm:** không có ví trên mặt đất ở bất kỳ frame cảnh 1 nào; không có mưa ở cảnh 1; không có cúi người nhặt đồ ở cảnh 1. (15 frame cảnh 1, `sheet_sc1_sequence.png`.)
- **Bản đồ:** đủ 7 nhãn Anh/Pháp/Đức/Áo-Hung/Serbia/Bỉ/Nga; có dòng ghi công nguồn trên khung hình (chỉ bị che khi có phụ đề — xem D4). Không thấy biên giới hiện đại.
- **Không có yếu tố hiện đại:** không thấy ô tô hiện đại, đèn LED, biển quảng cáo hiện đại, điện thoại, xe tăng, quân phục Thế chiến thứ hai trong các frame đã xem.
- **End card + disclaimer:** có mặt, đọc được, đúng nội dung kịch bản (xem D15 về bố cục).
- **Phụ đề:** không thấy dòng mồ côi 1 token; cỡ chữ 64px nhất quán; không tràn khung hình; nội dung khớp lời thoại trong kịch bản ở các cụm đã xem. (Các lỗi tách từ xem D11; lệch thời điểm xem D12.)
- **Đi bộ:** ở #3, #20, #29, chân chuyển động theo chu kỳ và nhân vật tiến lên; không thấy trượt chân rõ rệt hay chân lún sâu. (Chân có lún nhẹ 3.7px theo hồ sơ kỹ thuật — ở mức không nhìn thấy bằng mắt thường trong các frame mẫu.)
- **Đạo cụ thư và bút (mức đọc được):** #10 nhân vật cầm thư trước ngực, đọc được; #9/#13 tay cầm bút gần giấy (dù ở mép khung — xem D6).

## Kết luận theo hạng mục (mô tả những gì đã thấy, không chấm điểm)

- **Camera:** Vấn đề lớn nhất của bản draft. Nhiều shot close-up phóng quá sát (chỉ thấy đầu), nhiều cặp shot liên tiếp có khung hình giống hệt nhau (#0/#1, #5–#8, #26/#27, #29/#30), object insert thường cắt mất vật thể hoặc cắt đầu nhân vật. Các shot medium/two-shot ở cảnh 4 (#15–#17, #19) là những shot có khung hình tốt nhất. So với tham chiếu RicksClips (cắt cứng giữa các shot tĩnh có góc khác nhau, medium/full là chủ đạo, close-up dùng cho biểu cảm), bản này lạm dụng close-up đầu to và lặp khung hình.
- **Nhân vật:** Thiết kế tổng thể nhất quán (đầu tròn trắng, viền dày, tay chân mảnh). Điểm yếu: mặt Hitler khó đọc ở cận cảnh (ria mép thành thanh đậm, mắt gần như không thấy, biểu cảm không phân biệt được); mặt người lính đọc rõ hơn. Tay có 3 ngón xòe, đọc được ở khoảng cách trung bình. Chân/bàn chân tiếp đất nhìn chung ổn ở các frame mẫu, trừ bóng đổ lệch ở #20.
- **Animation:** Đi bộ đọc được ở các shot trung/cận trung; chuyển động tay chân có chu kỳ. Điểm yếu: nhiều shot gần như tĩnh (đầu đứng yên nhiều giây ở #4, #26, #27); các hành động quan trọng (mở ví, giật mình, ngẩng đầu) không đọc được vì khung hình hoặc vì nhân vật ít chuyển động; không thấy dân thường/lính phụ di chuyển như kịch bản mô tả.
- **Môi trường:** Đọc đúng bối cảnh ở mức tối thiểu: phố Munich (nhà kem, mái đỏ, đá lát), văn phòng (bàn gỗ, tủ), doanh trại (nhà gạch, hàng rào, thùng gỗ), chiến hào (bao cát, ván gỗ, bùn, mưa). Điểm yếu: môi trường phẳng, thưa, thiếu lớp tiền cảnh và chi tiết nền so với tham chiếu (nền 3D chi tiết, 3 lớp sâu, tiền cảnh mờ); đường phố đọc như quảng trường trống; đồng quê chỉ có hộp xanh và đường đất phẳng; vài hình ellipse trừu tượng trên trời chiến hào.
- **Đạo cụ:** Ví chỉ thấy ló ở mép khung trong cảnh mở đầu; thư đọc được ở #10; bút đọc được một phần ở #9/#13 và nằm lẻ loi ở #11/#14; túi hành quân không thấy ở cảnh hành quân/chiến hào. Tiếp xúc tay–vật: ở những chỗ thấy được thì tay đặt đúng vật, nhưng phần lớn tương tác quan trọng bị khung hình che mất nên không đánh giá trọn vẹn được bằng mắt.
- **Phụ đề:** Chữ rõ, nhất quán, không tràn. Lỗi: tách 3 từ ghép ("công dân", "đoàn quân"/"hùng dũng", "số 16"); phụ đề che dòng ghi công bản đồ; thời điểm phụ đề lệch khỏi hồ sơ ở line 8 (cần nghe kiểm chứng có lệch với lời đọc thật hay không).
- **Đúng kịch bản:** Cốt truyện tổng thể đi đúng thứ tự 6 cảnh, đủ 9 lời thoại, không có người dẫn chuyện ngoài. Lệch truyện nhìn thấy được: (1) hành động ví mở đầu không thấy được; (2) nhân vật đứng trên bản đồ ở cảnh 5; (3) thiếu dân thường ở cảnh 1 và thiếu túi hành quân ở cảnh 5–6; (4) bản đồ cảnh 2 không thấy highlight quốc gia hay tuyến di chuyển thay đổi giữa các shot; (5) cảnh hành quân chỉ có một mình Hitler, không thấy "đoàn binh lính" hay "đội hình".

## Bằng chứng đính kèm (trong thư mục này)

- `sheet_1.png` … `sheet_5.png`: frame giữa của 33 shot, có nhãn (số shot, cảnh, loại shot, thời gian, event_ids).
- `sheet_sc1_sequence.png`: 15 frame dày đặc ở cảnh 1 (0.30–15.50s).
- `sheet_subcheck.png`: 5 frame kiểm tra phụ đề line 8 (58.50–62.00s).
- `sheet_subbands.png`: dải dưới của 10 frame kiểm tra phụ đề line 8/line 9.
- `frames/`: toàn bộ frame gốc 1920x1080 đã trích.
- `shot_table.json`: bảng ranh giới shot dùng để trích frame.
