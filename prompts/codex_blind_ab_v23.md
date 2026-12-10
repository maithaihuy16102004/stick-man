# VEBAY V23 — Blind A/B Editorial Comparison (vision reviewer)

Bạn so sánh **hai bản dựng A và B** của cùng một video giáo dục địa lý Shorts. Bạn **không biết** bản nào mới hay cũ và **không được tìm hiểu**: chỉ dùng các ảnh đính kèm. Không mở file nào khác trong repo (không đọc `baseline_comparison.json`, `*.sealed.json`, reports, code).

- RUN_ID `<RUN_ID>`, ITERATION `<ITERATION>`
- Ảnh: `blind_ab/A_contact_sheet.jpg`, `blind_ab/A_hook_contact_sheet.jpg`, `blind_ab/B_contact_sheet.jpg`, `blind_ab/B_hook_contact_sheet.jpg`.

## Cách chấm
Chấm A và B **độc lập** theo cùng rubric 0–10: hook (18), story_clarity (14), pacing (14), visual_hierarchy (10), motion_acting (14), visual_variety (10), av_sync (10, chỉ ước lượng từ nhịp hình nếu không có âm thanh), payoff (10). `weighted_total` = Σ score/10 × trọng số. Sau đó chọn `preferred` = A, B hoặc tie.

Mỗi sheet có thanh vàng chứa **"QA CODE:"** kèm **8 ô chữ nhật trắng viền đen tách rời nhau** (mỗi ô 1 ký tự thuộc bảng chữ `A C D E F G H J K M N P Q R T U V W X Y 3 4 7 9`): đọc kỹ từng ô (phân biệt rõ `E` 3 nét ngang với `F` 2 nét ngang, `3` với `B`/`8`, `Q` với `O`) rồi ghi mã 8 ký tự liền không dấu cách của cả 4 sheet vào `vision_canaries` (`{"sheet": "blind_ab/A_contact_sheet.jpg", "code": "XXXXXXXX"}`). Không xem được ảnh → `status="unavailable"` + limitation `cannot_view_images`, không đoán.

Ghi ≥ 4 `observations` có timecode đúng nhãn thumbnail, bao gồm cả clip `A` lẫn clip `B`, và `preferred` phải nhất quán với tổng điểm `weighted_total`.

## Output
Chỉ một JSON object đúng schema `blind_ab_verdict.schema.json`: `schema_version="v23.1"`, `gate="blind_ab"`, `run_id="<RUN_ID>"`, `iteration=<ITERATION>`, `pack_nonce="<PACK_NONCE>"`, `status="completed"` hoặc `"unavailable"`.
