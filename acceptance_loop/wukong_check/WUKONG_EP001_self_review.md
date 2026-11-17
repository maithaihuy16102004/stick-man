# WUKONG_EP001 — self-review trước khi duyệt draft

## Trạng thái

- STUDIO SCRIPT V1: cấu trúc đầy đủ, 21 scene, 54 shot, 54 narration line.
- Plan endpoint: `APPROVED`; thời lượng ước tính **528.6 giây** (~8:49).
- Gemini content review: 93/100, nhưng có các nhận xét kỹ thuật không đáng tin và đã được hiệu chỉnh bên dưới.
- Draft render: **FAILED tại ProductionRenderService V5** sau khi hoàn tất voice/audio staging; chưa có MP4 đạt QA để upload.

## Điểm giữ lại

- Hook mở bằng nghịch lý: một kẻ từng nghĩ mình bất tử nay bị núi đè 500 năm.
- Cấu trúc tăng cấp tốt: Hoa Quả Sơn → học đạo → Long Cung → Âm phủ → Thiên đình → Như Lai → Ngũ Hành Sơn.
- Action có actor, prop, state và constraint khá rõ; đây là nền tốt cho continuity.
- Nhân vật Tôn Ngộ Không có silhouette, costume state, tail/face/prop capabilities rõ.
- SFX semantic trigger có ID và chủ ý; các cảnh nghiêm túc không chèn meme.
- Cú reveal năm ngón tay Như Lai là payoff hình ảnh mạnh, phù hợp thumbnail và retention.

## Vấn đề cần sửa trước master

1. **Quá dài cho một video viral:** 528.6 giây vượt vùng 55–95 giây của format Ricks-style. Nên chia thành 3 tập 2–3 phút hoặc giữ bản 8:49 nhưng thêm chapter, cold-open 10–15 giây và payoff định kỳ mỗi 45–60 giây.
2. **Camera contract chưa nhất quán:** nhiều shot mô tả “lia”, “đẩy”, “lùi”, “bay mãi”. Pipeline 16:9 hiện khóa camera `STATIC_ANCHORED` trong từng shot. Cần chuyển các chuyển động này thành hard cut, parallax/staging hoặc tách shot; không crop hay dùng zoom giả.
3. **Quá nhiều nhân vật trong một tập:** 12 character IDs làm tăng rủi ro giọng, rig và identity drift. Với bản pilot nên ưu tiên Tôn Ngộ Không, Bồ Đề, Long Vương, Diêm Vương, Ngọc Hoàng, Như Lai; thiên binh/tiên nữ dùng ensemble không lời.
4. **SFX chưa phủ đủ nhịp cắt:** 31 explicit SFX cho 54 shot là hợp lý về mặt tự nhiên nhưng cần bổ sung transition cue/ambience continuity cho những cut quan trọng, tránh “cắt im lặng” ở cao trào.
5. **BGM ducking:** các line dài cần duck BGM theo speech envelope, đặc biệt SC16–SC19; không chỉ giảm gain cố định theo scene.
6. **Lịch sử/nguyên tác:** đây là mythology, không cần historical verification; nên giữ disclaimer “chuyển thể sáng tạo”, tránh trình bày lời thoại là trích dẫn nguyên tác.

## Hiệu chỉnh reviewer tự động

Reviewer nói “PyCairo vector” và “nghệ thuật PyCairo”. Đây là nhận xét sai đối với hạ tầng hiện tại. Frame production phải đi qua Motion Canvas + Three.js WebGL; PyCairo/Pillow/OpenCV không được dùng làm renderer cuối. Không coi nhận xét đó là tiêu chí chất lượng.

## Quyết định

- **Không duyệt master / không upload MP4** từ job hiện tại vì render service failed.
- Đã upload source script, storyboard plan và content review JSON để lưu vết.
- Bước tiếp theo nên là sửa camera motion contract và chia duration trước khi chạy lại render.
