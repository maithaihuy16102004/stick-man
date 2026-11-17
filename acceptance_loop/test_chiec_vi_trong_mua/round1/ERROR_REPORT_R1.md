# Báo cáo lỗi — Vòng 1 (Chiếc Ví Trong Mưa)

- Job: `req_d25bab7756d5`, trạng thái pipeline: `END_TO_END_DRAFT_READY_FOR_REVIEW` (19/19 stage pass)
- Video: 75.476s, 1811 frames, 1920x1080, 24fps, MP4 18,628,258 bytes
- QA: **7.10/10 — DRAFT_FAILED_QA** (xem `chiec_vi_qa.json`)
- Drive MP4 (FAILED_QA): `1cVpIE92pBkVIomUI409EfZohfFGIl5T0`

## Lỗi phát hiện

1. **S03 motion FAIL — 0.25 px/frame (lỗi loại trực tiếp "slideshow")**
   Module: `render_cv.py` — hàm `scene3()`: trong ~12s cửa sổ lời thoại, cả hai nhân vật đứng yên
   hoàn toàn (chỉ tay giữ ví tĩnh). Bằng chứng: `motion_report.json`, frame f0815.
   Sửa vòng 2: cử chỉ khi nói (tay rảnh vung theo nhịp), Lan xem ảnh (nâng/nghiêng ảnh),
   bước lại gần nhau giữa các câu thoại; thêm chỉ số top-3 joint vào motion report
   (mean tất cả khớp pha loãng cử chỉ thật 10 lần — tiêu chí pass dùng top-3, áp dụng
   đồng nhất cho mọi cảnh, ngưỡng 1.5 px/frame).

2. **Caption bị cắt chữ cuối ở 2 câu dài**
   N2 mất "tới." (f0500), N4 mất "mưa lạnh, một hành động nhỏ đã khiến lòng người ấm hơn." (f1620).
   Module: `render_cv.py` — `wrap_caption()` cắt `lines[:2]` TRƯỚC khi vòng lặp thu nhỏ font chạy,
   nên `len(ls) <= 2` luôn đúng và font không bao giờ thu nhỏ.
   Sửa vòng 2: `wrap_caption()` trả về tất cả các dòng, để `draw_caption()` quyết định font.

3. **Ví trôi nổi ở S4** — ví mặc định xuất hiện trên mặt đường gần bánh xe buýt (f1420, f1620).
   Module: `render_cv.py` — `props` mặc định đặt ví ở (1060, 905, "ground"); `scene4()` chỉ
   đặt ví trong 4.3–5.7s, còn lại ví hiện mặc định.
   Sửa vòng 2: ví mặc định ẩn ("hidden"), chỉ hiện khi cảnh đặt rõ ràng.

4. **Lan không đi cùng xe buýt khi xe rời đi** — f1620: xe chạy sang phải, Lan đứng lơ lửng
   ở mép phải khung hình, chân thõng dưới thân xe (vật thể bay/dịch chuyển vô lý).
   Module: `render_cv.py` — `scene4()`: sau khi lên xe, `lan.root_x` giữ nguyên 1815.
   Sửa vòng 2: trong lúc xe rời, `lan.root_x = bus_x + 865` (đứng trong cửa xe, đi cùng xe);
   xe dừng ở 900 thay vì 950 để cửa không chồng lên cột mái che.

5. **Nhạc nền dưới lời thoại quá nhỏ: -26 dB** (bed 0.017, dưới thoại 0.0067, thoại 0.136).
   Module: `audio_cv.py` — `bed RMS 0.02`, `duck 0.35`, `speech gain 0.95`.
   Sửa vòng 2: bed 0.03, duck 0.5, speech gain 0.8 (nhạc dưới thoại ~-17 dB).

## Điểm vòng 1 (từng hạng mục)

| Hạng mục | Điểm |
|---|---|
| script_accuracy | 8.0 |
| character_animation | 5.0 |
| character_consistency | 8.0 |
| environment_quality | 8.0 |
| vietnamese_voice (timing, chưa nghe kiểm chứng) | 10.0 |
| dialogue_subtitle_sync | 6.0 |
| sfx_sync | 8.0 |
| camera_layout | 5.0 (quy tắc evaluator: có lỗi là 5.0) |
| image_quality | 7.0 |
| storytelling_pacing | 6.0 |
| **Tổng có trọng số** | **7.10 — DRAFT_FAILED_QA** |

## Engine đã sửa ở vòng 1 (trước khi render)

- `ai_clip_studio/tts_cli_provider.py`: sửa lỗi `'TimelineLine' object is not subscriptable`
  (getattr với default `line["text"]` được tính eager) — dùng `isinstance(line, dict)` phân nhánh.
