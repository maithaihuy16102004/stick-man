# Nghiên cứu Lỗi Nạp Kịch Bản & Chiến Lược Prompt Tối Ưu Cho ChatGPT (VEBAY Studio)

## 1. Có cần gửi hết 2.600+ asset gắn nhãn vào ChatGPT không?

**KẾT LUẬN: KHÔNG — TUYỆT ĐỐI KHÔNG ĐỔ THÔ DANH SÁCH FILE VÀO CHATGPT.**

Theo kiểm kê thực tế trên repository hiện tại:
- `library/media_warehouse`: **2.319** file đã gắn nhãn (gồm meme phản ứng + SFX bổ sung).
- `assets/vendor/flag-icons`: **271** file SVG quốc kỳ ISO (`MIT`).
- `assets/vendor`: **11** model/sprite phương tiện CC0 (`tank`, `cruise_ship`, `sail_ship`, `sailboat`, `viking_boat`, `boat`, `lifeboat`).
- `assets/sfx`: **26** hiệu ứng âm thanh gốc chuẩn WAV 48kHz (`manifest.json`, mở rộng tự động khi thêm cue mới).
- Tổng kho tham chiếu trên đĩa: **2.627** asset (`2.319 + 271 + 11 + 26`).

### Vì sao gửi thô ~2.600+ dòng asset (~45.000 token) phản tác dụng?
1. **Engine không đọc ID `wh_...` hay `flag_vn.svg` trong `SCRIPT.MD`**:
   - Quốc kỳ & biên giới được `engine/script_country_flags.py` tự động tra từ **tên quốc gia tiếng Việt/Anh** trong `HÌNH ẢNH:` đối chiếu Natural Earth 10m.
   - Warehouse media được `engine/script_media_resolver.py` tự động ánh xạ qua **12 ý đồ ngữ nghĩa** (`impact`, `movement`, `surprise`, `awkward`, `reveal`, `bounce`, `error`, `comedy`, `dramatic`, `notification`, `tension`, `stop`), và bản documentary map mặc định tắt `automatic_memes` để không dính meme sai ngữ cảnh.
2. **Loãng ngữ cảnh (Context Dilution)**: Đẩy 2.500+ nhãn meme vào prompt khiến ChatGPT bị phân tán, viết VOICE rời rạc và cố nhét meme hài vào chủ đề địa chính trị/lịch sử nghiêm túc.
3. **Giải pháp chuẩn (~1.800 token) + `rules.md`**: Dùng nút **"Lấy Prompt ChatGPT chuẩn"** trong `Script Studio` (`GET /api/v1/prompt-template`) hoặc đính kèm file gốc [rules.md](file:///d:/stick-man/rules.md) (`GET /api/v1/prompt-rules/download`) để khóa:
   - Đủ danh sách **SFX ID thật** (26 cues) + **MOTION RULE / CAMERA RULE** an toàn cho `SCRIPT.MD`.
   - Quy tắc **Ngữ điệu Cảm xúc (`?`/`!`) ↔ Camera Zoom Ra/Vào ↔ SFX** giúp VieNeu-TTS Hải Đăng lên xuống nhấn giọng đúng lúc `slow_push_in` / `pull_back_context`.
   - Quy tắc **1 quốc gia mới / 1 SHOT** + luôn neo tên nước chuẩn (không viết mỗi tên đại dương chung chung gây lệch camera `(0.0, 0.0)`).
   - Danh sách file riêng nếu người dùng đã upload thêm vào `episodes/<ID>/assets/`.

---

## 2. Toàn bộ 13 lỗi kịch bản thực tế đã phát hiện trong log & engine

| # | Nguyên nhân lỗi khi paste từ ChatGPT | Hậu quả ở engine cũ | Đã xử lý trong `script_preflight.py` & Studio UI |
|---|---|---|---|
| 1 | ChatGPT bọc `**VOICE:**`, `- **HÌNH ẢNH:**`, `VISUAL:`, `ÂM THANH:` | `universal_script_parser.FIELD` bỏ qua dòng -> `VOICE and HÌNH ẢNH are required` | Tự động bóc `**`, bullet `-/*`, quy đổi nhãn tiếng Việt/Anh về chuẩn |
| 2 | Header `### **SHOT 1 (00:00 - 00:05.4)**` hoặc `Cảnh 2 (5s - 11s)` | `SHOT` regex hoặc `CLOCK` lệch format / nhảy số | Chuẩn hóa thành `## SHOT 01 — 00:00–00:05`, làm tròn giây lẻ, đánh số liên tục |
| 3 | Timecode hở khoảng (`00:00–00:05` rồi `00:07–00:12`) hoặc không bắt đầu từ `00:00` | `SHOT 02: timeline must be contiguous and positive` | Nối liền timecode tự động `start = prev_end`, giữ nguyên thời lượng từng shot |
| 4 | Ghi `FORMAT: 9:16 (1080x1920)` hoặc `FPS: 60fps` | Crash `unsupported format` / `invalid literal for int()` | Cắt gọn thành `FORMAT: 9:16` và `FPS: 60` |
| 5 | ChatGPT thêm lời dẫn đầu hoặc `"Hy vọng kịch bản này hữu ích..."` ở cuối ngoài/trong block | Dòng cuối bị nối thẳng vào trường `SFX:` của shot cuối | Tách block ```` ```markdown ```` kể cả khi thiếu `EPISODE_ID`, cắt lời chào thừa |
| 6 | ChatGPT tự bịa tên SFX (`whoosh_transition`, `ding`, `boom`, `splash`) | Crash `missing required assets: sfx={...: False}` + không tự copy WAV vào episode | Map đồng nghĩa -> 26 SFX thật + tự copy `.wav` sang `episodes/<ID>/audio/sfx/` |
| 7 | Bật `route_draw`, `shipping_flow`, `army_movement`, `control_zone_reveal` mà chưa có `map_data.json` | Crash `NEEDS_SOURCED_GEOMETRY` khi render production | Cảnh báo ngay trước render + hướng dẫn dùng `fly_to, border_trace, highlight` |
| 8 | Gộp 2 nước ngang nhau vào 1 shot (`"hiển thị lãnh thổ Nhật Bản và Hàn Quốc"`) | Crash `ambiguous border_trace country` trong `script_country_flags.py` | Bắt lỗi ngay trong Preflight + chỉ rõ cách tách 1 nước / 1 shot |
| 9 | ChatGPT tự bịa link `https://...` ảnh minh họa hoặc thiếu `ASSET LICENSE:` | Crash `ASSET LICENSE is required` hoặc HTTP 404 / `<720px` | Cấm trong prompt + chặn ngay nếu có URL thiếu `ASSET LICENSE:` |
| 10 | `SHOT 01` dài `>18s` | Nút `Preview biên tập ≤18s` fail do không chọn được subset shot hoàn chỉnh `<=18s` | Cảnh báo `PREVIEW_OVER_18S` ngay tại editor |
| 11 | `VOICE:` quá dài so với khung giờ (`>4.2 từ/s`) | Giọng Hải Đăng (`~3.2–3.5 từ/s`) đọc lẹm quá thời lượng shot `>100ms` -> crash render | Đo nhịp đọc theo từng shot trong Preflight & tab `SHOT` |
| 12 | `POPUP:` dài >7 từ | Chữ tràn safe-zone dọc 9:16, rớt điểm Visual QA | Cảnh báo `POPUP_TOO_LONG` khi vượt 7 từ |
| 13 | Mẫu `script.md` mặc định khi tạo project mới chứa `[HOOK — LỜI NARRATOR ĐỌC]` và `[border_draw_once_if_needed]` | Bấm Render ngay project mới tạo là crash lập tức | Project mới tạo giờ khởi sinh kịch bản 2 shot 12s sạch, đủ SFX WAV, trạng thái `READY` |

---

## 3. Nhịp Dựng Độc Quyền VEBAY Signature Master (Hợp nhất & Vượt @VaryKhamPha · @MapMath · @GeoGlobeTales)

Thay vì tách 3 phong cách rời rạc, VEBAY khóa 1 chuẩn duy nhất **`vebay_master` — Nhịp Sóng 4 Pha**:
1. **Pha 1 · Hook Nghịch Lý 4–5s (vượt `@VaryKhamPha`)**: mở nghịch lý/câu hỏi ngay `00:00`, `POPUP` `2–4` từ nảy `soft_pop`, âm thanh `marimba_accent` / `soft_swoosh`; **bỏ** cắt vụn `1.0s`, rung camera và `bass_drop` chát lấn giọng.
2. **Pha 2 · Định Vị & Số Liệu Tinh Gọn (vượt `@MapMath`)**: gắn dữ liệu thật (`km`, `%`, quy mô) bằng `count_up` / `data_callout` 1 tiêu điểm rõ nét; **bỏ** HUD bảng biểu chồng chéo và `tick` dày đặc.
3. **Pha 3 · Chuỗi Tỷ Lệ 3D & J-cut 0.14s (vượt `@GeoGlobeTales`)**: luân phiên cấp độ tỷ lệ `wide_establish` → `smooth_fly_to` → `slow_push_in` → `pull_back_context`, giữ cờ tròn ISO & biên giới sáng `Curious Earth` xuyên suốt; **bỏ** đoạn giữ tĩnh `>6s` và vignette tối.
4. **Pha 4 · Kết Đọng Payoff 4–6s**: chốt lời giải rõ ràng + `0.6s` nghỉ thị giác cuối cảnh với `tiny_chime` / `soft_pop`.

> Dùng trực tiếp nút **"Lấy Prompt ChatGPT chuẩn"** trong **Script Studio** để nhận prompt có sẵn khung timecode & chuyển động từng shot đồng bộ với `EPISODE_ID`, `FORMAT`, `FPS`, file upload của project và chủ đề bạn gõ vào.
