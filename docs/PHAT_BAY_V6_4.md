# Phất Bậy V6.4

Bản khóa cho Gemini Task và Studio. Các mục dưới đây trích từ [rules sản xuất](https://docs.google.com/document/d/1uWADatInG4mBTNOEUsh_9-PBLscWBs_rK3KJ5w150g0/edit) theo phiên bản V6.4 người dùng chọn.

Esri World_Imagery dùng cho cả globe, khu vực và cận cảnh. Reproject tile z5 thành texture globe 8192×4096, đánh dấu no-data ngoài phạm vi Web Mercator. Tải tile gốc đến z17 khi cần, giữ tỷ lệ texel/pixel ≥ 1, mosaic 4:4:4, supersampling 1.35×, bốn mip trilinear, khử răng cưa và CAS. So khung toàn cầu, khu vực và cận cảnh trên cùng hành trình.

0. Core Engine & Tài nguyên Gốc (Không được rời)
* Bản đồ vệ tinh là nhân vật chính: Mọi clip địa lý / giả tưởng / địa chính trị / thương hiệu có lãnh thổ đều dựng trên map vệ tinh thật + zoom đa dạng + edit đa dạng. Không thay core bằng dashboard, slideshow ảnh, nhân vật hoạt hình hay cảnh gen linh tinh.
* Nguồn map duy nhất: Tile thật Esri World Imagery, hillshade_strength = 0.0, cấm bản đồ AI vẽ. Thang tile chống mờ tuyệt đối: cấm dùng ảnh z=5 (world_tex_8192.jpg) phóng to tới z=7.5; mọi nấc zoom bắt buộc phủ đủ tile thật tương ứng: z 2.5–5.5 (z=5 8K) | z 5.5–7.5 (z=7 thật) | z 7.5–9.5 (z=9 thật) | z 9.5–11.5 (z=11 thật) | z 11.5–13.5 (z=13 thật) | z >=13.5 (z=15 thật) + biên giới Natural Earth 10m ADM0 (ne_10m_admin_0_countries.geojson) + 232/235 cờ quốc gia thật.
* Tỷ trọng chất lượng (đã cải tiến hợp nhất): Nội dung & Hình ảnh 50% (tách rõ khi chấm QA: Nội dung/Fact-check 25% + Hình ảnh vệ tinh/Asset thật 25%) · Edit/Nhịp zoom 40% · SFX/Âm thanh 10%. SFX yếu thì sửa SFX, không bù bằng hiệu ứng hình.
* Động cơ camera: Một clip = một hành trình camera có động cơ (Địa cầu → Lục địa/Khu vực → Chủ thể → Chi tiết/Cơ chế → Kéo ra kết). Zoom phải trả lời được "zoom để người xem thấy thêm điều gì?", không phô diễn kỹ thuật.
1. Nghiên cứu Trước khi Viết & Fact-Check (Bắt buộc)
* Nguồn quốc tế (Reuters / IEA / USGS / NASA / cơ quan gốc) cộng nguồn Việt Nam khi clip móc nối Việt Nam. Số liệu tài chính/khoa học chưa verify độc lập thì không khẳng định trong thoại lẫn chữ trên hình.
* Mỗi kịch bản kèm mục FACT CHECK + SOURCES: từng số neo, năm, tọa độ, tên riêng đều có nguồn; điểm mô hình/giả thuyết phải nói rõ "mô hình" trong thoại, không nói như sự thật đã chốt.
* Cấm bịa chi tiết cho hay. Clip giả tưởng (PL-A) phải có tín hiệu mô phỏng/giả thuyết ngay trong hook hoặc chữ trên hình.
* Kiểm tra trùng chủ đề với clip đã đăng/đã hẹn (vd Gibraltar trùng WOW01 Địa Trung Hải); trùng thì phải có góc + số neo khác hẳn hoặc bỏ.
2. Cấu trúc Kịch bản — Sườn 7 Beat & Chuẩn Thời lượng
* 1 clip = 1 số neo + 1 nghịch lý. Hook ≤ 12 từ, nghịch lý xuất hiện trong 3 giây đầu, số neo lên hình đúng lúc thoại nói số đó.
* Số phụ chỉ nhắc 1 lần, không thành số neo thứ hai. Chữ trên hình và thoại phải khớp từng chữ số (cấm lặp lỗi cũ kiểu hình 732.107 USD nhưng thoại 750.000 USD).
* Thân clip 3–5 mốc hành trình, mỗi mốc 1 thông tin mới (không lặp lại hook bằng lời khác).
* Twist "cái giá" ở 75–85% thời lượng: hệ quả, đánh đổi hoặc sự thật lật ngược — không phải nhồi thêm 1 số liệu nữa.
* Kết: Callback/Loop biên tập nối mượt về khung hook hoặc câu hỏi mở dân sự. Cấm CTA kiểu "bình luận ngay phía dưới", cấm engagement bait mọi hình thức.
* Thời lượng & chuẩn xuất (V6.4):
   * Full Final (Render thẳng, không cần preview): Khi Huy giao kịch bản, render thẳng bản Final trong khoảng 90–150 giây (≥ 1 phút 30 giây và ≤ 2 phút 30 giây — đủ sâu để triển khai đủ hook, bối cảnh, giải mã khoa học, cú twist và hệ quả mà vẫn giữ nhịp cuốn viral), 1080×1920 (9:16), TRUE Native 60fps thực, ~15 Mbps CBR, âm thanh Fenrir (vi-VN) cảm xúc 100% chuẩn -14.0 LUFS / -1.0 dBTP. Không cần gen bản Preview trước nữa.
* Voice từng câu viết sẵn trong storyboard, đo thời lượng thoại thật rồi khóa timeline theo thoại, không ép thoại theo khung giờ đoán.
3. Storyboard Chi tiết — Bảng 6 Cột Bắt buộc
Không gửi prompt mơ hồ. Mỗi đoạn trong storyboard bắt buộc có đủ 6 cột:
* Thời gian: Mốc giây bắt đầu–kết thúc, khóa theo thoại đã đo.
* Voice: Nguyên văn từng câu thoại của đoạn.
* Zoom: Cấp zoom Esri (Mục 4), điểm bắt đầu → điểm dừng, tốc độ, lý do zoom.
* Hình/Edit: Chủ thể lên hình, lớp thông tin duy nhất của đoạn, chuyển cảnh.
* Chữ trên hình: Headline/nhãn/số đúng nguyên văn, vị trí safe-area.
* SFX: Âm thanh cụ thể của đoạn, hoặc ghi rõ "im lặng".
* Entity coverage ±0,5 giây: Thoại nhắc địa danh / vật / con số nào thì thứ đó phải lên hình trong vòng 0,5 giây.
* Đúng mẫu thật của chủ thể: Ưu tiên 80–90% ảnh thật crawl (>= 1080px, sạch watermark); ≤10% gen asset vật thể chuyên biệt (tàu, máy bay, tim cá voi đúng mẫu thật, đúng tỉ lệ theo mức zoom địa cầu). Sai asset = fail dù map đẹp.
4. Luật Zoom + Map Đẹp & Safe-Area (V6.4 Rule #37 ZOOM_MIX_GATE)
* Cấp 1 — Toàn cầu (z 2.4–5.5): Hook mở màn + kết zoom ngược; bắt buộc có min_zoom ≤ 5.5.
* Cấp 2 — Khu vực/Quốc gia (z 5.6–8.8): Bật cờ lãnh thổ thật + viền sáng + pin; chỉ hiện cờ nền trên vùng lãnh thổ — KHÔNG viết tên quốc gia đè lên lá cờ (riêng khi Việt Nam là chủ thể vẫn hiển thị rõ Hoàng Sa (VN), Trường Sa (VN)).
* Cấp 3 — Chuyển giao (z 8.0–9.4): Làm mờ dần lớp overlay cờ (chỉ mờ lớp cờ, tuyệt đối không cross-fade 2 ảnh bản đồ rời nhau) để lộ ảnh vệ tinh Esri thật, không hard cut.
* Tối thiểu 80% khung hình là bản đồ thoáng; mỗi thời điểm chỉ 1 lớp thông tin duy nhất. Cấm chồng inset + thang đo + contour + heatmap + bảng số cùng lúc. Dữ liệu hiện rồi tan, không ở lại chồng lớp.
* Tối đa 3 nhãn cùng lúc, chữ trắng viền tối, đọc rõ ở cỡ lưới điện thoại. Safe-area: Headline cách mép trên ≥ 6%, chữ/chủ thể cách đáy ≥ 15%, tránh 15% phải (action rail TikTok), lề hai bên ≥ 8%.
* Cấm tuyệt đối: hard cut, thanh tiến trình video (Progress Bar mỏng ở cạnh trên/dưới), đường nối mảnh từ ảnh popup vào ghim, thanh sáng mờ lướt dọc, reticle, neon/glow rác, heatmap phủ kín biển, bẻ méo góc nhìn, kéo giãn tile, zoom vượt độ phân giải nguồn, wrap qua đường đổi ngày, stick-man/sticker rối.
* Lớp lãnh thổ/viền vẽ một lần thành ảnh rồi cache hiện ổn định suốt clip (không vẽ lại mỗi frame).
* Chủ quyền: Việt Nam là chủ thể thì Việt Nam phải to, nổi bật, có nhãn Hoàng Sa (VN), Trường Sa (VN), Biển Đông (cùng tên tỉnh/thành sau 06/2025 theo NQ 202/2025/QH15). Clip không về Việt Nam thì dùng bản đồ lãnh thổ của chủ thể đó, không ép bản đồ Việt Nam vào.
