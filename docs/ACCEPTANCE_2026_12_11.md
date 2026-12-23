# Kiểm chứng tiếp nối 2026-12-11

## Biên dịch

`py_compile` cho parser, renderer, map_tiles_and_osm và hai file test được yêu cầu: PASS, exit code0.

## Nhóm test tools

`python -m unittest discover -s tools -p 'test_*.py'`: 38 tests, 29.617s, PASS.
Log đầy đủ: `docs/test_tools_2026_12_11.log`.

## Nhóm tracking và phạm vi sửa đổi

`python -m unittest tests.test_vebay_v23_6_1_tracking_and_assets tests.test_vebay_v23_5_2_mapeffect_engine.ZeroFrontendBackendTouchTests`:
20 tests, 100.021s, PASS.
Log đầy đủ: `docs/test_tracking_2026_12_11.log`.

Có DeprecationWarning của Pillow ở svg_rasterizer; không phải FAIL/ERROR.

## Nghiệm thu video

Đã khởi chạy `tools/render_context_acceptance.py` cho toàn bộ Phú Quốc, Sông Mã và Suwałki, không dùng `--shots`, profileD,1080×1920,60fps.
Log: `docs/fullhd_acceptance_2026_12_11.log`.

Các MP4 và báo cáo trước đó chỉ kiểm chứng một số shot, dùng code SHA `3e8fcc646eeea4151360ec77492e05e95753fe04b44ab14ee804dc01b16ec2c5`; không thay thế nghiệm thu toàn tập trên code hiện tại.

Trạng thái render và QA mới sẽ cập nhật khi tiến trình kết thúc. Chưa có kết luận PASS cho video mới.

## Lỗi thực tế phát hiện khi render toàn tập

Phú Quốc khóa được5120frames nhưng lỗi cấp phát RAM trong `_drape_mosaic_on_sphere` ngay khi bắt đầu encode. Thư mục chứa119mosaic, tổng17,31GiB RGB sau giải nén; pipeline cũ nạp toàn bộ ảnh trước khi render và chạy8worker.

Bản sửa dùng chung:

- `engine/render_resources.py`: nạp mosaic khi truy cập, cache có ngân sách bộ nhớ; giới hạn worker theo RAM, tối đa2ởFull-HD.
- `renderer.py` và `generate_thumbnail_v2.py`: dùng chung cách nạp ảnh này.
- `map_tiles_and_osm.py`: chọn LOD theo metadata trước khi giải nén, giới hạn cache mảng/mipmap, chia sampling globe thành từng nhóm65.536pixel. Không đổi độ phân giải hoặc phương trình màu.
- Kiểm chứng: nhóm tools42testsPASS(19,982s), tracking20testsPASS(99,361s); sau bổ sung kiểm thử không giải nén LOD ngoài shot, nhóm memory+visual21testsPASS(21,693s).

Đã khởi chạy lại cả3toàn tập. Log mới: `docs/fullhd_acceptance_memory_fix_2026_12_11.log`. Chờ kết quả thực tế trước khi kết luận lỗi RAM đã hết trên toàn batch.

## Chuyển sang preview theo yêu cầu mới

Người dùng yêu cầu kiểm thử preview trước, chưa render Full-HD. Lượt Full-HD thứ hai đã dừng sau khi vượt mốc120frame; file `.tmp.mp4` chưa hoàn chỉnh, không phải sản phẩm nghiệm thu.

Đang chạy cùng phiên bản code ở540×960,60fps:

- Phú Quốc: SHOT_04, SHOT_05, SHOT_06.
- Sông Mã và Suwałki: SHOT_03, SHOT_04, SHOT_05.

Log: `docs/preview_phu_quoc_2026_12_11.log` và `docs/preview_song_ma_suwalki_2026_12_11.log`. Crop kiểm tra giữ nguyên pixel540p; kết quả này không chứng nhận độ nét1080p.

Đã sửa lỗi công cụ nghiệm thu tính code SHA khác cổng QA: cả hai dùng `compute_code_sha256`; không ghi đè SHA của báo cáo QA. Kiểm thử đối chiếu SHA từ FAIL thành MATCH, nhóm visual contract16testsPASS(24,819s).

Cả ba lượt truyền `--shots` tường minh. Review chỉ ra nhánh preview không truyền `--shots` còn ghi nhãn crop theo timeline toàn tập; nhánh đó không được dùng cho đợt kiểm thử này.
