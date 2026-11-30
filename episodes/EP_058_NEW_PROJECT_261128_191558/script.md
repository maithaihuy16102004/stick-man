EPISODE_ID: EP_058_NEW_PROJECT_261128_191558
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Napoleon đã chiếm được Moscow. Vậy tại sao ông vẫn thua thảm hại?
HÌNH ẢNH: Mở đầu bằng bản đồ NASA khu vực châu Âu năm 1812. Camera zoom nhanh về Moscow. Biểu tượng quân Pháp xuất hiện, thành phố được đánh dấu bằng vòng xung màu vàng. Camera đột ngột dừng lại, tạo cảm giác chiến thắng trước khi chuyển sang câu chuyện quá khứ.
CHARACTERS:
POPUP: CHIẾM ĐƯỢC MOSCOW, VẪN THUA?
SFX: none
MOTION RULE: zoom_in, event_pulse, highlight, sudden_stop
CAMERA RULE: cinematic_fast_push_in
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:12
VOICE: Tháng sáu năm 1812, Napoleon đưa một đội quân khổng lồ tiến vào Đế quốc Nga.
HÌNH ẢNH: Camera zoom out về Đông Âu. Hiển thị biên giới lịch sử năm 1812. Quân Pháp màu xanh lam, quân Nga màu đỏ sẫm. Tuyến chiến dịch lịch sử xuất hiện dần trên bản đồ, biểu tượng đội quân di chuyển theo thời gian. Timeline tháng 6 năm 1812 hiện ở góc trên.
CHARACTERS:
POPUP: THÁNG 6/1812
SFX: none
MOTION RULE: zoom_out, boundary_reveal, route_draw, army_movement
CAMERA RULE: oblique_map_tracking
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:12–00:19
VOICE: Nhưng càng tiến sâu, quân Pháp càng thiếu lương thực, kiệt sức và mắc bệnh.
HÌNH ẢNH: Camera theo chuyển động chiến dịch trên bản đồ. Dải biểu diễn binh lực Pháp thu hẹp dần theo dữ liệu lịch sử. Các biểu tượng lương thực và hậu cần chuyển từ vàng sang đỏ. Địa hình rừng, đồng bằng và sông hồ giữ nguyên theo nền NASA.
CHARACTERS:
POPUP: HẬU CẦN SUY KIỆT
SFX: none
MOTION RULE: route_follow, strength_decrease, supply_warning, pan
CAMERA RULE: continuous_map_tracking
SCENE TYPE: map_studio_stage

## SHOT 04 — 00:19–00:27
VOICE: Đến tháng chín, Napoleon vào Moscow. Nhưng phần lớn cư dân đã rời đi, và thành phố chìm trong hỏa hoạn.
HÌNH ẢNH: Camera fly-to Moscow rồi chuyển từ bản đồ sang thành phố 3D năm 1812. Những mái nhà gỗ, đường đá và khói bao phủ không gian. SOLDIER_FR_1812 đứng giữa con phố vắng, đầu quay sang hai bên, vai hạ xuống, tay chấm tròn giữ chiếc túi hành quân. Ánh lửa phản chiếu lên môi trường nhưng nhân vật vẫn là stickman 2D phẳng.
CHARACTERS: SOLDIER_FR_1812
POPUP: MOSCOW — 9/1812
SFX: none
MOTION RULE: fly_to, reveal, head_turn, weight_shift, confused_reaction
CAMERA RULE: map_to_street_match_cut
SCENE TYPE: moscow_1812_burning_city

## SHOT 05 — 00:27–00:35
VOICE: Napoleon chờ Nga đầu hàng. Nhưng lời đề nghị hòa bình mà ông mong đợi không bao giờ đến.
HÌNH ẢNH: NAPOLEON_1812 đứng cạnh bàn gỗ trong phòng chỉ huy, nhìn bản đồ giấy. Nhân vật chuyển trọng lượng, đặt bàn tay chấm lên mép bàn rồi ngước nhìn cửa sổ. Chuyển cảnh sang lịch thời gian trên bản đồ, các ngày trôi qua và biểu tượng hậu cần suy giảm.
CHARACTERS: NAPOLEON_1812
POPUP: NGA KHÔNG ĐẦU HÀNG
SFX: none
MOTION RULE: wait, look_down, prop_contact, head_turn, time_lapse
CAMERA RULE: slow_three_quarter_dolly
SCENE TYPE: napoleon_command_room

## SHOT 06 — 00:35–00:43
VOICE: Tháng mười, quân Pháp buộc phải rút lui. Nhưng mùa đông đang đến gần.
HÌNH ẢNH: Trở lại bản đồ NASA. Tuyến tiến quân cũ chuyển thành màu xám mờ. Tuyến rút lui lịch sử xuất hiện bằng màu xanh nhạt. Màu sắc môi trường chuyển dần từ mùa thu sang mùa đông. Dải binh lực tiếp tục thu hẹp, camera bám theo diễn biến chiến dịch ở cấp độ tổng quan.
CHARACTERS:
POPUP: THÁNG 10/1812
SFX: none
MOTION RULE: route_fade, retreat_route_draw, seasonal_transition, strength_decrease
CAMERA RULE: reverse_map_tracking
SCENE TYPE: map_studio_stage

## SHOT 07 — 00:43–00:52
VOICE: Cái đói, bệnh tật, những đợt giao tranh và giá rét khiến đội quân ngày càng tan rã.
HÌNH ẢNH: SOLDIER_FR_1812 bước khó nhọc qua con đường phủ tuyết. Thân nghiêng về trước, chân lún nhẹ, hai tay ôm sát người. Một chiếc xe hành quân bỏ lại nằm bên đường. Gió thổi tuyết qua nhiều lớp chiều sâu. Camera lùi ra, chuyển trở lại bản đồ với dải binh lực thu hẹp rõ rệt.
CHARACTERS: SOLDIER_FR_1812
POPUP: ĐÓI — BỆNH — GIÁ RÉT
SFX: none
MOTION RULE: slow_walk, weight_shift, shiver, fatigue, pull_back
CAMERA RULE: ground_level_tracking_to_map
SCENE TYPE: winter_retreat_1812

## SHOT 08 — 00:52–01:00
VOICE: Napoleon chiếm được thành phố, nhưng đánh mất phần lớn đội quân. Chiếm được đất không có nghĩa là thắng cuộc chiến.
HÌNH ẢNH: Camera zoom out toàn bộ khu vực chiến dịch. Hai tuyến tiến quân và rút lui hiện đồng thời, độ rộng thể hiện sự suy giảm binh lực theo dữ liệu Minard. Timeline dừng tại tháng 12 năm 1812. Ánh sáng sân khấu giảm dần, chỉ còn bản đồ và hai dải chiến dịch tương phản.
CHARACTERS:
POPUP: CHIẾM ĐẤT KHÔNG CÓ NGHĨA LÀ THẮNG
SFX: none
MOTION RULE: zoom_out, route_compare, timeline_stop, final_hold
CAMERA RULE: dramatic_wide_reveal
SCENE TYPE: map_studio_stage
