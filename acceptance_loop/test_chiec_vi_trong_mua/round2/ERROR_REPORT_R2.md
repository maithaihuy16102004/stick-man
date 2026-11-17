# Báo cáo lỗi — Vòng 2 (Chiếc Ví Trong Mưa)

- Job: `req_664d1e2b5f17`, trạng thái pipeline: `END_TO_END_DRAFT_READY_FOR_REVIEW` (19/19 stage pass)
- Video: 75.476s, 1811 frames, 1920x1080, 24fps, MP4 18,984,842 bytes
- QA: **8.35/10 — DRAFT_PASSED_QA** (xem `chiec_vi_qa.json`), không lỗi, không hard fail
- Drive MP4 (TEST folder): `1H1BpSwOSAVVHNQr7xJrzs539ZfMk-uDc`
- Drive MP4 (orchestrator 04_DRAFT): `1GpWnDlz0070pD3gHc7b44v0oih3gCitQ`

## Đã sửa so với vòng 1 (đều PASS)

- S03 motion: 0.25 → top3 1.71 (all-joint 0.55), cả 4 cảnh PASS.
- Caption N2 đầy đủ ("...chạy tới.").
- Ví không còn trôi nổi ở S4; Lan đi cùng xe buýt trong cửa xe.
- Nhạc dưới thoại -26 dB → -17.9 dB; bước chân S3 đồng bộ; tiếng xe kéo dài cả câu thoại.

## Lỗi còn lại duy nhất (borderline, sửa ở vòng 3)

**Caption câu cuối N4 (132 ký tự) vẫn mất 2 từ cuối "ấm hơn."** (f1700).
Module: `render_cv.py` — `draw_caption()`: thang font dừng ở 40px; câu này ở 40px
vẫn wrap thành 3 dòng nên fallback cắt còn 2 dòng.
Sửa vòng 3: thang font mở rộng xuống 36/32px (đã đo: ở 36px câu này vừa 2 dòng).
Hạng mục bị ảnh hưởng: dialogue_subtitle_sync = 7.0 (đúng ngưỡng tối thiểu),
script_accuracy = 9.0. Các hạng mục khác ≥ 7.0.

## Điểm vòng 2 (từng hạng mục)

| Hạng mục | Điểm |
|---|---|
| script_accuracy | 9.0 |
| character_animation | 8.0 |
| character_consistency | 8.0 |
| environment_quality | 8.0 |
| vietnamese_voice (timing, chưa nghe kiểm chứng) | 10.0 |
| dialogue_subtitle_sync | 7.0 |
| sfx_sync | 8.0 |
| camera_layout | 10.0 |
| image_quality | 7.0 |
| storytelling_pacing | 7.0 |
| **Tổng có trọng số** | **8.35 — DRAFT_PASSED_QA** |

Vòng 2 đạt ngưỡng nhưng dialogue_subtitle_sync đúng 7.0 và câu cuối bị cắt chữ —
vòng 3 sẽ sửa caption và render lại để xác nhận điểm giữ ổn định, theo quy tắc
"đạt ngưỡng rồi test lại 1 lần mới done".
