EPISODE_ID: EP_VEBAY_INTEGRATED_NORWAY_15S
FORMAT: 9:16
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Từ Na Uy, hai tuyến dân sự nối bán đảo Scandinavia với phần còn lại của châu Âu.
HÌNH ẢNH: Mở bằng Trái Đất NASA lớn trong khung dọc, xoay nhẹ rồi fly-to Bắc Âu. Chuyển thành mặt vệ tinh toàn khung không lộ mép imagery. Vẽ viền Na Uy đúng một lần, giữ sáng; cờ Na Uy neo đúng lãnh thổ. Hiện nhãn SƠ ĐỒ MINH HỌA vì các tuyến tiếp theo là tuyến trình bày giản lược, không phải dữ liệu vận hành thời gian thực.
CHARACTERS:
POPUP: HAI TUYẾN KẾT NỐI
SFX: route_trace
MOTION RULE: globe_orbit, fly_to, boundary_reveal, flag_reveal, hold
CAMERA RULE: continuous_geographic_fly_to
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:10
VOICE: Trên không, máy bay tiến về Trung Âu; dưới biển, tàu hàng hướng tới cảng Bắc Hải.
HÌNH ẢNH: Giữ nguyên master map và đường biên đã vẽ. Vẽ một đường bay dân sự minh họa từ Oslo tới Trung Âu; máy bay SVG nhỏ bám đúng geodesic, hướng theo tiếp tuyến và không đổi kích thước đột ngột. Đồng thời chỉ sau khi máy bay đã đọc được, vẽ tuyến hàng hải minh họa từ bờ tây Na Uy qua Bắc Hải; tàu hàng nhỏ bám đường nước, không cắt qua đất liền. Không cho hai thực thể xuất hiện cùng một nhịp.
CHARACTERS:
POPUP: KHÔNG VÀ BIỂN
SFX: aircraft_pass_designed, naval_engine_designed
MOTION RULE: route_draw, aircraft_follow_path, route_hold, ship_follow_path, destination_pulse
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:10–00:15
VOICE: Điều quan trọng không phải hiệu ứng, mà là nhìn thấy cả mạng lưới vận tải trong một câu chuyện thống nhất.
HÌNH ẢNH: Giữ đường biên, đường bay, đường biển, máy bay và tàu ở trạng thái kết thúc. Hiện một ảnh tư liệu hoặc pictogram logistics đã xác minh dạng side-card có connector địa lý, không full màn hình; giữ tối thiểu hai giây. Kết bằng hai điểm đến phát sáng nhẹ và headline ngắn, không zoom-out, không reset bản đồ.
CHARACTERS:
POPUP: MỘT MẠNG LƯỚI
SFX: impact_low, atmospheric_tail
MOTION RULE: evidence_popup, geographic_connector, comparison_reveal, destination_pulse, final_hold
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage
