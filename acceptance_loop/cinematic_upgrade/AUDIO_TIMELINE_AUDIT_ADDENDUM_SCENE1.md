# CORRECTION ADDENDUM — Audio Timeline Audit, Scene 1 (Ep1)

Ngày: 2026-11-13. Liên quan: `audio_timeline_audit.json` (job cũ, Drive 10_QA_REPORTS `1Pto2eBmWGaDh6wP1lRRghJ4i_Cs9qeqr`).

## Nội dung bị thay thế

Các phân loại KEEP ở cảnh 1 của audit cũ là SAI và bị thay thế hoàn toàn bởi addendum này:

- Shot 0: "walk in rain toward the wallet on the ground; scripted opening beat" — KEEP.
- Shot 1: "Bend down / pick up the wallet — scripted mandatory moment" (cue `bend_pick`) — KEEP.
- Shot 2: "Take the wallet (object insert)" — KEEP.

Kịch bản Ep1 KHÔNG có mưa ở cảnh 1, KHÔNG có nhặt ví dưới đất. Cảnh 1 đúng: đi bộ trên vỉa hè khô, hơi cúi đầu, dừng lại, LẤY VÍ TỪ TÚI ÁO, mở ví bằng hai tay, nhìn vào ví gần như trống, đóng ví, cất vào túi.

## Nguyên nhân sai (đã chứng minh)

Điều tra contamination (báo cáo Drive 10_QA_REPORTS `1AkN5cmer9RyPXscO_TcCSrmeF2mflD2e`): keyword map cũ (`\bcúi\b` → bend_pick) viết lại cảnh 1 (lấy ví từ túi → nhặt ví dưới đất), và rain leak ở cấp job (mưa cảnh 6 → toàn timeline). Audit cũ đo trên cue đã nhiễm độc nên KEEP nhầm staging sai.

## Bằng chứng ở bản render đã sửa (job req_2d272798ce5e)

- Compile: 52 events, **0 BEND_PICK** trong toàn job. Cảnh 1: WALK, HEAD_TILT, STOP, TAKE_OUT, OPEN_WALLET, LOOK_AT, CLOSE_WALLET, PUT_AWAY, BREATHE — đúng kịch bản từng chữ.
- TAKE_OUT span [0.644, 1.45]; SFX_001 "Wallet opening" neo tại 1.45s (cuối event). Contact audit: 2/2 tương tác ví PASS (gap 0.0, holder đúng).
- Cảnh 1 khô ráo (không mưa) — xem contact sheet frame 0/296; mưa chỉ ở cảnh 6 (frame 1776).
- Trạng thái job: TECHNICAL_PASS 10/10, §19 verification PASSED, 2073 frames, 86.38s.

## Phần audit cũ VẪN đứng

Phần hạch toán non-speech (26.30s) và các phân loại ngoài cảnh 1 không bị ảnh hưởng bởi contamination này và vẫn đứng. Flag "shot 17 walk lead 3.0s" vẫn mở (chưa xác minh lại trên bản render mới).

## Kết luận

Mọi trích dẫn audit cũ về cảnh 1 phải đọc kèm addendum này. KEEP duy nhất đúng cho cảnh 1 là: walk (khô) + head_tilt + take-from-pocket + open/look/close/put-away.
