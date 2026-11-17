# BÁO CÁO CUỐI — CINEMATIC ENGINE UPGRADE

> Bản nháp — các mục [CHỜ KẾT QUẢ] được điền sau khi render Zeus
> hoàn tất và sau quyết định bản đồ của Mai. Không có mục nào ở
> đây được coi là đã kiểm chứng cho tới khi số liệu thật được ghi vào.

Ngày: 2026-11-12. Người thực hiện: ATLAS (điều phối) + 2 chuyên viên
(A: chuyển động/diễn xuất, B: môi trường/điện ảnh).

## 1. Thay đổi code (đã kiểm chứng, suite 1768/1768)

- `animation/locomotion.py` (mới): engine di chuyển chuẩn duy nhất,
  máy trạng thái 9 trạng thái, gait profiles theo từng loại nhân vật
  (chuẩn/elderly/soldier/giant). `footfall_times` cho thời điểm chạm đất.
- `animation/silhouette.py` (mới): cổng giữ bản sắc nhân vật ở mức dữ liệu.
- `product_renderer.py`: đóng băng crop theo shot (D2 — một standing-box
  crop cho cả shot, không bám theo đầu); `plan_shots` V2 (mọi SHOT
  directive tạo đúng một shot; giọng >6s tách thành đoạn 2–5s trên một
  lời thoại không ngắt; cảnh báo pairing/duration/framing lặp; ghi
  camera mode dạng ý định + thực thi static); ghi footfalls vào báo cáo shot.
- `environment_v2.py` + `paint_textures.py` + `lighting.py`:
  lưới cửa sổ chung, thảm thực vật đa thùy, kiểm chứng gắn kết +
  loại trừ tầm nhìn, archetype FORGE + SHOPHOUSE_STREET, chọn archetype
  theo ngữ nghĩa (diệt lỗi "street" hijack).
- `camera_planner.py`: Camera Director API (6 chế độ, pose theo kế hoạch).
- `audio_events.py`: neo ngữ nghĩa cho SFX (trigger → sự kiện hành động
  đã biên dịch, tại thời điểm tiếp xúc); `product_flow.py`: bước foley
  footsteps sau renderer, với giới hạn kiềm chế tuyệt đối.
- `qa_measurements.py` (mới): đo lường tách bạch theo loại hộp
  (head/hair/costume/full), head_ratio từ chối hộp không phải đầu,
  silhouette IoU (max 0.78), báo cáo phủ sóng camera chỉ từ transform
  đã ghi.
- `motioncanvas_spec.py`: emitter đã kiểm chứng — dung nạp mọi key môi
  trường mới (nhưng chưa truyền layout cửa sổ/landmark sang 3D).

## 2. Quyết định kiến trúc

- D1: một engine di chuyển chuẩn + gait profiles tham số.
- D2: crop bám đầu TẮT mặc định; khung hình neo; tĩnh + cắt cứng là
  ngữ pháp mặc định; chuyển động scripted giữ làm khả năng.
- D3: head ratio 0.34 khóa; biến thể giant (Cronus) kẹp về 0.34 +
  scale thân 1.8x, có ghi deviation.
- D4: RicksClips là benchmark nguyên tắc, không phải giới hạn cứng.
- Q1: dual-path — Unified Scene Timeline → Renderer25D + Motion Canvas.

## 3. Tests A–G

- A (đi bộ chuẩn): step 0.290 / stride 0.579 / cadence 80.0, head disp
  0.001H, 0 vi phạm. Video đã giao.
- B (4 biến thể gait): cadence 80 / 60 / 102.9 / 55.4. Video đã giao.
- C (7 loại shot): sau đóng băng crop, sky MAD close-up 44.92→0.00,
  SRS 3.44→0.00, reaction 1.58→0.00; nhân vật vẫn chuyển động
  (full MAD 27.06). Video đã giao (bản trước + sau đóng băng).
- D (môi trường Munich): 217 phần tử, kiểm chứng sạch. Video đã giao.
- E (chuỗi đạo cụ): pen-tip 0.0px ngoài giấy, handover gap 0.46px.
  Video đã giao.
- F (lò rèn Zeus): [CHỜ KẾT QUẢ — job req_e0b777f729a5]
- G (một lời thoại không ngắt qua ≥4 shot): [CHỜ — bị chặn cùng Ep1]

## 4. Render lại episode

- Ep1: [BỊ CHẶN — quyết định bản đồ 1914, xem §7]. Job
  req_b741afd59822 chạy sạch 11 bước rồi dừng đúng thiết kế ở cảnh bản đồ.
- Zeus: [CHỜ KẾT QUẢ — job req_e0b777f729a5, timeline 283.61s,
  40 lời thoại, 56 sự kiện + 100 unsupported đã ghi]

## 5. Trước / sau

[CHỜ KẾT QUẢ — bảng so sánh frame Ep1 v2 ↔ re-render sau quyết định bản đồ;
so sánh Test C trước/sau đóng băng đã có trong Drive.]

## 6. Khuyết điểm còn lại + hành động không hỗ trợ

- Close-up đóng băng trên shot đang đi bộ: đầu có thể ra nửa khung ở
  cuối shot — sửa ở phía planner (pairing), không bật lại tracking.
- 100 hành động Zeus unsupported (sét, biến hình, thần thoại) — đã ghi,
  không thay thế lén.
- Emitter Motion Canvas bỏ dữ liệu layout cửa sổ/landmark (xem §1).
- Map mode historical: chưa có dataset (xem §7).
- Khuyết điểm cũ chưa sửa: palace pediment sky-gap, trench smoke-blob,
  subtitle split Ep1 ("…Munich. Dù là công dân / Áo,").

## 7. Quyết định đang chờ Mai

- (a) Bản đồ 1914: CShapes CC BY-NC-SA (phi thương mại) / kiểm chứng
  bản đồ GPL draft / bản đồ hiện đại + ghi chú + override đã ghi.
  Đang chặn Ep1 + Test G.
- (e) Verdict của Mai về các clip proof RECOVERY (khác với lời khen
  checkpoint cinematic ngày 12/11 ~18:13).
- 6 mục FLAG từ audit repo ngoài (camera shake, cadence, nhạc, vocal
  tổng hợp, Kenney props, grade direction).
- Cặp DELETE-CONFIRM (~940 MB MP4 local-only).

## 8. Motion Canvas

Gói Windows đã kiểm chứng tới mức VM cho phép (npm install OK,
typecheck strict 0 lỗi, bundle build OK, spec khớp contract, render
script thất bại trung thực khi không có Chrome). Chưa có frame nào
được render — cần máy Windows của Mai. VM Chrome vẫn bị chặn
(exit 13, Hatch WebGL domain policy, kiểm chứng lại 18:46).

## 9. Âm thanh

Provider trên VM là stand-in đã ghi nhãn (không phải VieNeu);
VieNeu chạy trên máy Windows của Mai. 2 giọng riêng cho 2 nhân vật
Ep1; 4 giọng cho Zeus. SFX neo ngữ nghĩa (G); footsteps tổng hợp
(synth_sfx) — chất lượng nghe còn chờ Mai nghe thử. Lời thoại bất biến.

## 10. Drive

Thư mục CINEMATIC_ENGINE_UPGRADE: 1qrqDKVhl-M_dzlv-YqqbFx6-o6gGplmC
(10 thư mục con; 12 file đã tải: proofs A–E + báo cáo A/B/F/G/H +
contracts). [Bổ sung link Ep1/Zeus/before-after sau khi có kết quả.]
