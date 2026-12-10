# DANH MỤC TOÀN BỘ FILE ĐÃ GẮN NHÃN TRONG DỰ ÁN VEBAY (`stick-man`)

- **Tổng cộng toàn dự án**: **4,881** bản ghi đã gắn nhãn trên **11 manifest/catalog**.
- **Bản xuất đầy đủ 100% từng dòng (mở bằng Excel / Google Sheets)**: `docs/ALL_LABELED_ASSETS_FULL_DUMP.csv`.

## 1. Kho 26 SFX Chuẩn Production 48kHz (`assets/sfx/manifest.json` — GÕ TRỰC TIẾP VÀO `SFX:`)

| # | SFX ID (dùng trong `SFX:`) | File | Vai trò (`role`) | Thời lượng | Gợi ý điểm rơi Viral |
|---|---|---|---|---|---|
| 1 | `whoosh` | `whoosh.wav` | `transition` | `0.42s` | Lướt nhanh qua tuyến biển / đổi tỷ lệ bản đồ lớn |
| 2 | `pop` | `pop.wav` | `foreground_accent` | `0.14s` | Bật nhãn địa danh / điểm chốt ngắn gọn |
| 3 | `tick` | `tick.wav` | `foreground_accent` | `0.075s` | Đếm `count_up` số km / % (chỉ dùng 1 lần, tránh rải dày) |
| 4 | `bass_drop` | `bass_drop.wav` | `foreground_accent` | `0.65s` | Cú rơi trầm nhấn quy mô khổng lồ (dùng tiết chế, không đè giọng Hải Đăng) |
| 5 | `riser` | `riser.wav` | `transition` | `0.92s` | Đẩy căng thẳng 0.9s trước khi tung con số gây sốc hoặc twist |
| 6 | `hit` | `hit.wav` | `foreground_accent` | `0.32s` | Cú đóng dấu va chạm / sự cố chặn đứng tuyến đường |
| 7 | `route_trace` | `route_trace.wav` | `foreground_accent` | `0.48s` | Vẽ đường biên giới `border_trace` hoặc nối tuyến hàng hải |
| 8 | `location_ping` | `location_ping.wav` | `foreground_accent` | `0.28s` | Ghim tọa độ nút thắt địa lý / đảo / cảng chiến lược |
| 9 | `water_flow` | `water_flow.wav` | `ambience` | `2.4s` | Nền nước chảy cho sông lớn (Nile, Mê Kông, kênh đào) |
| 10 | `gate_mech` | `gate_mech.wav` | `foreground_accent` | `0.75s` | Khóa âu thuyền (Panama), đóng/mở cửa ngõ chiến lược |
| 11 | `train_pass` | `train_pass.wav` | `movement_bed` | `1.65s` | Tàu cao tốc Shinkansen / hành lang đường sắt xuyên lục địa |
| 12 | `ship_wake` | `ship_wake.wav` | `ambience` | `2.6s` | Rẽ sóng tàu container 400m đi qua eo biển hẹp |
| 13 | `aircraft_hum` | `aircraft_hum.wav` | `ambience` | `2.4s` | Không gian đường bay xuyên cực / hàng không |
| 14 | `wind_sweep` | `wind_sweep.wav` | `ambience` | `2.2s` | Gió lộng đại dương, sa mạc Sahara, Bắc Cực |
| 15 | `comic_pop` | `comic_pop.wav` | `foreground_accent` | `0.22s` | Nhấn nhịp dí dỏm nhẹ (tự tắt khi chủ đề nhạy cảm/lịch sử) |
| 16 | `soft_pop` | `soft_pop.wav` | `foreground_accent` | `0.16s` | Bật `POPUP` 2–4 từ hoặc huy hiệu cờ tròn quốc gia |
| 17 | `marimba_accent` | `marimba_accent.wav` | `foreground_accent` | `0.38s` | Nhấn con số chủ đạo ở Hook hoặc bước ngoặt nhận thức |
| 18 | `water_plop` | `water_plop.wav` | `foreground_accent` | `0.24s` | Điểm rơi giữa đại dương (Điểm Nemo, hố sâu Mariana) |
| 19 | `tiny_chime` | `tiny_chime.wav` | `foreground_accent` | `0.34s` | Điểm sáng sự thật / chốt Payoff cuối video + 0.6s nghỉ |
| 20 | `soft_swoosh` | `soft_swoosh.wav` | `transition` | `0.32s` | Chuyển cảnh mượt, bay camera `smooth_fly_to`, mở J-cut |
| 21 | `cloth_anticipation` | `cloth_anticipation.wav` | `transition` | `0.18s` | Nhịp lấy đà nhẹ trước khi nhân vật/thẻ bật ra |
| 22 | `wood_pop` | `wood_pop.wav` | `foreground_accent` | `0.12s` | Tiếng gõ mộc tinh tế khi hiện thẻ dữ liệu Toybook |
| 23 | `metal_latch` | `metal_latch.wav` | `foreground_accent` | `0.2s` | Chốt khóa cơ khí sắc gọn khi đóng khung kết luận |
| 24 | `scissors_snip` | `scissors_snip.wav` | `foreground_accent` | `0.16s` | Cắt đứt tuyến đường / rút ngắn quãng đường (Suez, Kra...) |
| 25 | `comic_boing_soft` | `comic_boing_soft.wav` | `foreground_accent` | `0.28s` | Nhịp nảy đàn hồi vui mắt cho nghịch lý bất ngờ (chủ đề nhẹ) |
| 26 | `breath_swell` | `breath_swell.wav` | `transition` | `0.26s` | Nhịp thở mở không gian địa cầu / chuyển pha sâu lắng |

## 2. Kho 100 Mô Hình 3D Tỷ Lệ & Diorama Kit V2 (`assets/3d/registry.json` — CC0-1.0)

> **Bản đồ vệ tinh là nhân vật chính (75–85% khung hình)**: tối đa `1 landmark/phương tiện/thiên nhiên + 1 FX chiến lược` mỗi shot (không đặt nhân vật người khối lên bản đồ); tự động tắt ở `SHOT 01`, shot rút toàn cảnh (`wide_establish` / `pull_back_context`) và **mọi shot bản đồ Việt Nam / chủ quyền Hoàng Sa – Trường Sa**.

| # | Asset ID | Loại (`category`) | Vai trò | Kích thước (m) | File `.glb` | Từ khóa kích hoạt trong `HÌNH ẢNH:` |
|---|---|---|---|---|---|---|
| 1 | `vebay_container_ship_generic_400m` | `maritime_container_ship` | `hero` | `400.0×59.0×60.0m` | `assets/3d/models/vebay_container_ship_generic_400m.glb` | tàu container 400m, siêu tàu hàng, luồng tàu biển (PBR) |
| 2 | `vebay_container_ship_generic_lod_low` | `maritime_container_ship` | `background` | `400.0×59.0×58.0m` | `assets/3d/models/vebay_container_ship_generic_lod_low.glb` | maritime_container_ship |
| 3 | `vebay_passenger_twinjet_widebody` | `aviation_passenger_twinjet` | `hero` | `66.0×62.0×18.0m` | `assets/3d/models/vebay_passenger_twinjet_widebody.glb` | máy bay thương mại, đường bay, hành lang bay (PBR) |
| 4 | `vebay_passenger_twinjet_widebody_lod_low` | `aviation_passenger_twinjet` | `background` | `66.0×62.0×18.0m` | `assets/3d/models/vebay_passenger_twinjet_widebody_lod_low.glb` | máy bay thương mại, đường bay, hành lang bay (PBR) |
| 5 | `vebay_orbital_satellite_generic` | `space_orbital_satellite` | `hero` | `10.0×28.0×6.0m` | `assets/3d/models/vebay_orbital_satellite_generic.glb` | vệ tinh quỹ đạo, trạm vũ trụ ISS (PBR) |
| 6 | `vebay_orbital_satellite_generic_lod_low` | `space_orbital_satellite` | `background` | `10.0×28.0×6.0m` | `assets/3d/models/vebay_orbital_satellite_generic_lod_low.glb` | vệ tinh quỹ đạo, trạm vũ trụ ISS (PBR) |
| 7 | `vebay_highspeed_train_generic` | `rail_highspeed_trainset` | `hero` | `100.0×4.0×5.2m` | `assets/3d/models/vebay_highspeed_train_generic.glb` | tàu cao tốc Shinkansen, đường sắt (PBR) |
| 8 | `vebay_highspeed_train_generic_lod_low` | `rail_highspeed_trainset` | `background` | `100.0×4.0×5.2m` | `assets/3d/models/vebay_highspeed_train_generic_lod_low.glb` | tàu cao tốc Shinkansen, đường sắt (PBR) |
| 9 | `vebay_orbital_rocket_generic` | `space_launch_rocket` | `hero` | `64.0×10.0×10.0m` | `assets/3d/models/vebay_orbital_rocket_generic.glb` | tên lửa phóng quỹ đạo, bãi phóng Kourou (PBR) |
| 10 | `vebay_orbital_rocket_generic_lod_low` | `space_launch_rocket` | `background` | `64.0×10.0×10.0m` | `assets/3d/models/vebay_orbital_rocket_generic_lod_low.glb` | tên lửa phóng quỹ đạo, bãi phóng Kourou (PBR) |
| 11 | `vebay_deepsea_submersible_generic` | `subsea_research_vessel` | `hero` | `16.0×6.4×5.6m` | `assets/3d/models/vebay_deepsea_submersible_generic.glb` | tàu lặn biển sâu, rãnh Mariana (PBR) |
| 12 | `vebay_deepsea_submersible_generic_lod_low` | `subsea_research_vessel` | `background` | `16.0×6.4×5.6m` | `assets/3d/models/vebay_deepsea_submersible_generic_lod_low.glb` | tàu lặn biển sâu, rãnh Mariana (PBR) |
| 13 | `vebay_urban_car_generic` | `road_vehicle` | `hero` | `4.6×1.9×1.4m` | `assets/3d/models/vebay_urban_car_generic.glb` | ô tô đô thị, cầu vượt biển (PBR) |
| 14 | `vebay_urban_car_generic_lod_low` | `road_vehicle` | `background` | `4.6×1.9×1.4m` | `assets/3d/models/vebay_urban_car_generic_lod_low.glb` | ô tô đô thị, cầu vượt biển (PBR) |
| 15 | `vebay_street_motorbike_generic` | `two_wheeler` | `hero` | `2.2×0.84×1.36m` | `assets/3d/models/vebay_street_motorbike_generic.glb` | xe máy, giao thông đô thị (PBR) |
| 16 | `vebay_street_motorbike_generic_lod_low` | `two_wheeler` | `background` | `2.2×0.84×1.36m` | `assets/3d/models/vebay_street_motorbike_generic_lod_low.glb` | xe máy, giao thông đô thị (PBR) |
| 17 | `vebay_sports_car_vice` | `road_sports_car` | `hero` | `4.5×2.0×1.25m` | `assets/3d/models/vebay_sports_car_vice.glb` | road_sports_car |
| 18 | `vebay_sports_car_vice_lod_low` | `road_sports_car` | `background` | `4.5×2.0×1.25m` | `assets/3d/models/vebay_sports_car_vice_lod_low.glb` | road_sports_car |
| 19 | `vebay_pickup_suv_offroad` | `road_offroad_suv` | `hero` | `5.1×2.1×1.9m` | `assets/3d/models/vebay_pickup_suv_offroad.glb` | road_offroad_suv |
| 20 | `vebay_pickup_suv_offroad_lod_low` | `road_offroad_suv` | `background` | `5.1×2.1×1.9m` | `assets/3d/models/vebay_pickup_suv_offroad_lod_low.glb` | road_offroad_suv |
| 21 | `vebay_heavy_truck_industrial` | `road_heavy_truck` | `hero` | `8.8×2.6×3.4m` | `assets/3d/models/vebay_heavy_truck_industrial.glb` | road_heavy_truck |
| 22 | `vebay_heavy_truck_industrial_lod_low` | `road_heavy_truck` | `background` | `8.8×2.6×3.4m` | `assets/3d/models/vebay_heavy_truck_industrial_lod_low.glb` | road_heavy_truck |
| 23 | `vebay_cruise_speedboat` | `maritime_speedboat` | `hero` | `11.5×3.2×2.8m` | `assets/3d/models/vebay_cruise_speedboat.glb` | maritime_speedboat |
| 24 | `vebay_cruise_speedboat_lod_low` | `maritime_speedboat` | `background` | `11.5×3.2×2.8m` | `assets/3d/models/vebay_cruise_speedboat_lod_low.glb` | maritime_speedboat |
| 25 | `vebay_naval_patrol_vessel` | `maritime_naval_patrol` | `hero` | `125.0×16.0×26.0m` | `assets/3d/models/vebay_naval_patrol_vessel.glb` | maritime_naval_patrol |
| 26 | `vebay_naval_patrol_vessel_lod_low` | `maritime_naval_patrol` | `background` | `125.0×16.0×26.0m` | `assets/3d/models/vebay_naval_patrol_vessel_lod_low.glb` | maritime_naval_patrol |
| 27 | `vebay_rescue_helicopter` | `aviation_rotorcraft` | `hero` | `14.5×12.0×4.4m` | `assets/3d/models/vebay_rescue_helicopter.glb` | aviation_rotorcraft |
| 28 | `vebay_rescue_helicopter_lod_low` | `aviation_rotorcraft` | `background` | `14.5×12.0×4.4m` | `assets/3d/models/vebay_rescue_helicopter_lod_low.glb` | aviation_rotorcraft |
| 29 | `vebay_wildlife_alligator` | `wildlife_reptile` | `hero` | `4.2×1.4×0.72m` | `assets/3d/models/vebay_wildlife_alligator.glb` | wildlife_reptile |
| 30 | `vebay_wildlife_alligator_lod_low` | `wildlife_reptile` | `background` | `4.2×1.4×0.72m` | `assets/3d/models/vebay_wildlife_alligator_lod_low.glb` | wildlife_reptile |
| 31 | `vebay_char_explorer_presenter` | `character_explorer` | `hero` | `0.52×0.72×1.78m` | `assets/3d/models/vebay_char_explorer_presenter.glb` | character_explorer |
| 32 | `vebay_char_explorer_presenter_lod_low` | `character_explorer` | `background` | `0.52×0.72×1.78m` | `assets/3d/models/vebay_char_explorer_presenter_lod_low.glb` | character_explorer |
| 33 | `vebay_char_worker_engineer` | `character_worker` | `hero` | `0.52×0.72×1.78m` | `assets/3d/models/vebay_char_worker_engineer.glb` | character_worker |
| 34 | `vebay_char_worker_engineer_lod_low` | `character_worker` | `background` | `0.52×0.72×1.78m` | `assets/3d/models/vebay_char_worker_engineer_lod_low.glb` | character_worker |
| 35 | `vebay_scenery_tropical_trees` | `scenery_vegetation` | `hero` | `12.0×12.0×11.0m` | `assets/3d/models/vebay_scenery_tropical_trees.glb` | scenery_vegetation |
| 36 | `vebay_scenery_tropical_trees_lod_low` | `scenery_vegetation` | `background` | `12.0×12.0×11.0m` | `assets/3d/models/vebay_scenery_tropical_trees_lod_low.glb` | scenery_vegetation |
| 37 | `vebay_scenery_pine_forest` | `scenery_vegetation` | `hero` | `12.0×12.0×13.0m` | `assets/3d/models/vebay_scenery_pine_forest.glb` | rừng thông vùng cao (scenery PBR) |
| 38 | `vebay_scenery_pine_forest_lod_low` | `scenery_vegetation` | `background` | `12.0×12.0×13.0m` | `assets/3d/models/vebay_scenery_pine_forest_lod_low.glb` | rừng thông vùng cao (scenery PBR) |
| 39 | `vebay_scenery_town_houses` | `scenery_architecture` | `hero` | `14.0×16.0×11.5m` | `assets/3d/models/vebay_scenery_town_houses.glb` | nhà thị trấn ven tuyến (scenery PBR) |
| 40 | `vebay_scenery_town_houses_lod_low` | `scenery_architecture` | `background` | `14.0×16.0×11.5m` | `assets/3d/models/vebay_scenery_town_houses_lod_low.glb` | nhà thị trấn ven tuyến (scenery PBR) |
| 41 | `vebay_infra_apartment_tower` | `infra_apartment_tower` | `hero` | `20.0×40.0×54.2m` | `assets/3d/models/vebay_infra_apartment_tower.glb` | tòa nhà, toà nhà, chung cư, cao tầng, tòa tháp, 14 tầng, nhà cao |
| 42 | `vebay_infra_apartment_tower_lod_low` | `infra_apartment_tower` | `background` | `20.0×40.0×54.2m` | `assets/3d/models/vebay_infra_apartment_tower_lod_low.glb` | tòa nhà, toà nhà, chung cư, cao tầng, tòa tháp, 14 tầng, nhà cao |
| 43 | `vebay_infra_brick_townhouses` | `infra_townhouses` | `hero` | `11.2×25.4×13.6m` | `assets/3d/models/vebay_infra_brick_townhouses.glb` | thị trấn, phố cổ, dãy nhà, ngôi làng, khu phố, ngôi nhà |
| 44 | `vebay_infra_brick_townhouses_lod_low` | `infra_townhouses` | `background` | `11.2×25.4×13.6m` | `assets/3d/models/vebay_infra_brick_townhouses_lod_low.glb` | thị trấn, phố cổ, dãy nhà, ngôi làng, khu phố, ngôi nhà |
| 45 | `vebay_infra_tunnel_portal` | `infra_tunnel_portal` | `hero` | `76.0×48.0×19.1m` | `assets/3d/models/vebay_infra_tunnel_portal.glb` | đường hầm, hầm xuyên, hầm đường bộ, cửa hầm |
| 46 | `vebay_infra_tunnel_portal_lod_low` | `infra_tunnel_portal` | `background` | `76.0×48.0×19.1m` | `assets/3d/models/vebay_infra_tunnel_portal_lod_low.glb` | đường hầm, hầm xuyên, hầm đường bộ, cửa hầm |
| 47 | `vebay_infra_bridge_span` | `infra_bridge` | `hero` | `12.0×120.0×15.6m` | `assets/3d/models/vebay_infra_bridge_span.glb` | cây cầu, cầu vượt, cầu treo, cầu dây văng, cầu dài |
| 48 | `vebay_infra_bridge_span_lod_low` | `infra_bridge` | `background` | `12.0×120.0×15.6m` | `assets/3d/models/vebay_infra_bridge_span_lod_low.glb` | cây cầu, cầu vượt, cầu treo, cầu dây văng, cầu dài |
| 49 | `vebay_infra_port_crane` | `infra_port` | `hero` | `64.2×28.1×35.4m` | `assets/3d/models/vebay_infra_port_crane.glb` | bến cảng, cảng biển, cảng container, cần cẩu, cảng nước sâu, quân cảng |
| 50 | `vebay_infra_port_crane_lod_low` | `infra_port` | `background` | `64.2×28.1×35.4m` | `assets/3d/models/vebay_infra_port_crane_lod_low.glb` | bến cảng, cảng biển, cảng container, cần cẩu, cảng nước sâu, quân cảng |
| 51 | `vebay_infra_airport_tower` | `infra_airport` | `hero` | `220.0×85.0×42.45m` | `assets/3d/models/vebay_infra_airport_tower.glb` | sân bay, phi trường, đường băng, cảng hàng không |
| 52 | `vebay_infra_airport_tower_lod_low` | `infra_airport` | `background` | `220.0×85.0×42.45m` | `assets/3d/models/vebay_infra_airport_tower_lod_low.glb` | sân bay, phi trường, đường băng, cảng hàng không |
| 53 | `vebay_infra_factory` | `infra_factory` | `hero` | `28.0×48.0×34.0m` | `assets/3d/models/vebay_infra_factory.glb` | nhà máy, khu công nghiệp, xưởng sản xuất, lò luyện |
| 54 | `vebay_infra_factory_lod_low` | `infra_factory` | `background` | `28.0×48.0×34.0m` | `assets/3d/models/vebay_infra_factory_lod_low.glb` | nhà máy, khu công nghiệp, xưởng sản xuất, lò luyện |
| 55 | `vebay_infra_pagoda` | `infra_pagoda` | `hero` | `18.0×18.0×21.4m` | `assets/3d/models/vebay_infra_pagoda.glb` | ngôi chùa, chùa , đền , pagoda, tháp chuông |
| 56 | `vebay_infra_pagoda_lod_low` | `infra_pagoda` | `background` | `18.0×18.0×21.4m` | `assets/3d/models/vebay_infra_pagoda_lod_low.glb` | ngôi chùa, chùa , đền , pagoda, tháp chuông |
| 57 | `vebay_infra_lighthouse` | `infra_lighthouse` | `hero` | `17.55×18.0×35.2m` | `assets/3d/models/vebay_infra_lighthouse.glb` | hải đăng |
| 58 | `vebay_infra_lighthouse_lod_low` | `infra_lighthouse` | `background` | `17.55×18.0×35.2m` | `assets/3d/models/vebay_infra_lighthouse_lod_low.glb` | hải đăng |
| 59 | `vebay_infra_hospital` | `infra_hospital` | `hero` | `25.4×40.8×26.5m` | `assets/3d/models/vebay_infra_hospital.glb` | bệnh viện, phòng khám |
| 60 | `vebay_infra_hospital_lod_low` | `infra_hospital` | `background` | `25.4×40.8×26.5m` | `assets/3d/models/vebay_infra_hospital_lod_low.glb` | bệnh viện, phòng khám |
| 61 | `vebay_infra_library` | `infra_library` | `hero` | `24.0×32.0×18.6m` | `assets/3d/models/vebay_infra_library.glb` | thư viện, trường học, đại học, bảo tàng |
| 62 | `vebay_infra_library_lod_low` | `infra_library` | `background` | `24.0×32.0×18.6m` | `assets/3d/models/vebay_infra_library_lod_low.glb` | thư viện, trường học, đại học, bảo tàng |
| 63 | `vebay_infra_military_base` | `infra_military_base` | `hero` | `60.0×80.0×19.05m` | `assets/3d/models/vebay_infra_military_base.glb` | căn cứ quân sự, căn cứ không quân, trạm radar, căn cứ hải quân, doanh trại |
| 64 | `vebay_infra_military_base_lod_low` | `infra_military_base` | `background` | `60.0×80.0×19.05m` | `assets/3d/models/vebay_infra_military_base_lod_low.glb` | căn cứ quân sự, căn cứ không quân, trạm radar, căn cứ hải quân, doanh trại |
| 65 | `vebay_infra_flagpole_vn` | `infra_flagpole` | `hero` | `1.71×6.1×14.35m` | `assets/3d/models/vebay_infra_flagpole_vn.glb` | cờ đỏ sao vàng, quốc kỳ, lá cờ tổ quốc, cắm cờ |
| 66 | `vebay_infra_flagpole_vn_lod_low` | `infra_flagpole` | `background` | `1.71×6.1×14.35m` | `assets/3d/models/vebay_infra_flagpole_vn_lod_low.glb` | cờ đỏ sao vàng, quốc kỳ, lá cờ tổ quốc, cắm cờ |
| 67 | `vebay_mil_fighter_jet` | `military_fighter_jet` | `hero` | `21.15×15.2×4.93m` | `assets/3d/models/vebay_mil_fighter_jet.glb` | máy bay chiến đấu, tiêm kích, không kích, F-35, Su-30 |
| 68 | `vebay_mil_fighter_jet_lod_low` | `military_fighter_jet` | `background` | `21.15×15.2×4.93m` | `assets/3d/models/vebay_mil_fighter_jet_lod_low.glb` | máy bay chiến đấu, tiêm kích, không kích, F-35, Su-30 |
| 69 | `vebay_mil_cruise_missile` | `military_cruise_missile` | `hero` | `7.52×2.8×1.5m` | `assets/3d/models/vebay_mil_cruise_missile.glb` | tên lửa hành trình, tên lửa đạn đạo, drone tự sát |
| 70 | `vebay_mil_cruise_missile_lod_low` | `military_cruise_missile` | `background` | `7.52×2.8×1.5m` | `assets/3d/models/vebay_mil_cruise_missile_lod_low.glb` | tên lửa hành trình, tên lửa đạn đạo, drone tự sát |
| 71 | `vebay_mil_aircraft_carrier` | `military_aircraft_carrier` | `hero` | `336.0×64.0×50.0m` | `assets/3d/models/vebay_mil_aircraft_carrier.glb` | tàu sân bay, hàng không mẫu hạm, nhóm tác chiến |
| 72 | `vebay_mil_aircraft_carrier_lod_low` | `military_aircraft_carrier` | `background` | `336.0×64.0×50.0m` | `assets/3d/models/vebay_mil_aircraft_carrier_lod_low.glb` | tàu sân bay, hàng không mẫu hạm, nhóm tác chiến |
| 73 | `vebay_infra_wind_turbine` | `infra_wind_turbine` | `hero` | `10.7×87.15×131.1m` | `assets/3d/models/vebay_infra_wind_turbine.glb` | điện gió, tua-bin gió, tuabin gió, năng lượng gió |
| 74 | `vebay_infra_wind_turbine_lod_low` | `infra_wind_turbine` | `background` | `10.7×87.15×131.1m` | `assets/3d/models/vebay_infra_wind_turbine_lod_low.glb` | điện gió, tua-bin gió, tuabin gió, năng lượng gió |
| 75 | `vebay_fx_explosion_fireball` | `fx_explosion` | `hero` | `34.0×34.0×42.0m` | `assets/3d/models/vebay_fx_explosion_fireball.glb` | vụ nổ, phát nổ, nổ tung, không kích, đánh bom |
| 76 | `vebay_fx_explosion_fireball_lod_low` | `fx_explosion` | `background` | `34.0×34.0×42.0m` | `assets/3d/models/vebay_fx_explosion_fireball_lod_low.glb` | vụ nổ, phát nổ, nổ tung, không kích, đánh bom |
| 77 | `vebay_fx_map_pin_star` | `fx_map_pin` | `hero` | `4.4×4.4×8.6m` | `assets/3d/models/vebay_fx_map_pin_star.glb` | tọa độ, đánh dấu, điểm đến, mục tiêu |
| 78 | `vebay_fx_map_pin_star_lod_low` | `fx_map_pin` | `background` | `4.4×4.4×8.6m` | `assets/3d/models/vebay_fx_map_pin_star_lod_low.glb` | tọa độ, đánh dấu, điểm đến, mục tiêu |
| 79 | `vebay_env_volcano_mountain` | `env_volcano_mountain` | `hero` | `46.89×48.5×30.0m` | `assets/3d/models/vebay_env_volcano_mountain.glb` | núi lửa, everest, mauna kea, yellowstone, andes, dãy núi, đỉnh núi, ngọn núi, vành đai lửa |
| 80 | `vebay_env_volcano_mountain_lod_low` | `env_volcano_mountain` | `background` | `46.89×48.5×30.0m` | `assets/3d/models/vebay_env_volcano_mountain_lod_low.glb` | núi lửa, everest, mauna kea, yellowstone, andes, dãy núi, đỉnh núi, ngọn núi, vành đai lửa |
| 81 | `vebay_env_tree_cluster` | `env_tree_cluster` | `hero` | `22.83×24.0×22.72m` | `assets/3d/models/vebay_env_tree_cluster.glb` | khu rừng, rừng thông, cây thông, dây leo, rừng rậm, rừng xanh, cánh rừng, trồng rừng |
| 82 | `vebay_env_tree_cluster_lod_low` | `env_tree_cluster` | `background` | `22.83×24.0×22.72m` | `assets/3d/models/vebay_env_tree_cluster_lod_low.glb` | khu rừng, rừng thông, cây thông, dây leo, rừng rậm, rừng xanh, cánh rừng, trồng rừng |
| 83 | `vebay_env_iceberg` | `env_iceberg` | `hero` | `25.0×33.0×22.0m` | `assets/3d/models/vebay_env_iceberg.glb` | tảng băng, băng trôi, bắc cực, băng tan, đóng băng, băng hà, mặt trời tắt, tuyết phủ |
| 84 | `vebay_env_iceberg_lod_low` | `env_iceberg` | `background` | `25.0×33.0×22.0m` | `assets/3d/models/vebay_env_iceberg_lod_low.glb` | tảng băng, băng trôi, bắc cực, băng tan, đóng băng, băng hà, mặt trời tắt, tuyết phủ |
| 85 | `vebay_landmark_pyramid` | `landmark_pyramid` | `hero` | `42.0×42.0×26.7m` | `assets/3d/models/vebay_landmark_pyramid.glb` | kim tự tháp, ai cập, pharaoh, 10.000 năm |
| 86 | `vebay_landmark_pyramid_lod_low` | `landmark_pyramid` | `background` | `42.0×42.0×26.7m` | `assets/3d/models/vebay_landmark_pyramid_lod_low.glb` | kim tự tháp, ai cập, pharaoh, 10.000 năm |
| 87 | `vebay_infra_hydro_dam` | `infra_hydro_dam` | `hero` | `20.5×50.0×24.2m` | `assets/3d/models/vebay_infra_hydro_dam.glb` | thủy điện, đập thủy điện, đê biển, đê chắn, đập tam hiệp, con đập, đập nước, đê điều |
| 88 | `vebay_infra_hydro_dam_lod_low` | `infra_hydro_dam` | `background` | `20.5×50.0×24.2m` | `assets/3d/models/vebay_infra_hydro_dam_lod_low.glb` | thủy điện, đập thủy điện, đê biển, đê chắn, đập tam hiệp, con đập, đập nước, đê điều |
| 89 | `vebay_veh_container_ship` | `vehicle_container_ship` | `hero` | `56.01×12.4×18.92m` | `assets/3d/models/vebay_veh_container_ship.glb` | tàu container, tàu hàng, tàu chở hàng, eo biển, luồng tàu, cảng hàng |
| 90 | `vebay_veh_container_ship_lod_low` | `vehicle_container_ship` | `background` | `56.01×12.4×18.92m` | `assets/3d/models/vebay_veh_container_ship_lod_low.glb` | tàu container, tàu hàng, tàu chở hàng, eo biển, luồng tàu, cảng hàng |
| 91 | `vebay_veh_car_blocky` | `vehicle_car_blocky` | `hero` | `5.2×2.68×2.5m` | `assets/3d/models/vebay_veh_car_blocky.glb` | ô tô, xe hơi, xe cứu hỏa, cứu hỏa, đường cao tốc, lái xe |
| 92 | `vebay_veh_car_blocky_lod_low` | `vehicle_car_blocky` | `background` | `5.2×2.68×2.5m` | `assets/3d/models/vebay_veh_car_blocky_lod_low.glb` | ô tô, xe hơi, xe cứu hỏa, cứu hỏa, đường cao tốc, lái xe |
| 93 | `vebay_space_satellite` | `space_satellite` | `hero` | `7.17×24.0×4.78m` | `assets/3d/models/vebay_space_satellite.glb` | vệ tinh, quỹ đạo, trạm vũ trụ |
| 94 | `vebay_space_satellite_lod_low` | `space_satellite` | `background` | `7.17×24.0×4.78m` | `assets/3d/models/vebay_space_satellite_lod_low.glb` | vệ tinh, quỹ đạo, trạm vũ trụ |
| 95 | `vebay_bio_blue_whale` | `bio_blue_whale` | `hero` | `22.57×13.6×6.8m` | `assets/3d/models/vebay_bio_blue_whale.glb` | cá voi xanh, cá voi, đại dương hồi sinh, sinh vật biển |
| 96 | `vebay_bio_blue_whale_lod_low` | `bio_blue_whale` | `background` | `22.57×13.6×6.8m` | `assets/3d/models/vebay_bio_blue_whale_lod_low.glb` | cá voi xanh, cá voi, đại dương hồi sinh, sinh vật biển |
| 97 | `vebay_fx_hud_ring` | `fx_hud_ring` | `hero` | `31.2×31.2×0.64m` | `assets/3d/models/vebay_fx_hud_ring.glb` | chiến lược, kiểm soát, radar, vòng vây, tâm điểm, nút thắt |
| 98 | `vebay_fx_hud_ring_lod_low` | `fx_hud_ring` | `background` | `31.2×31.2×0.64m` | `assets/3d/models/vebay_fx_hud_ring_lod_low.glb` | chiến lược, kiểm soát, radar, vòng vây, tâm điểm, nút thắt |
| 99 | `vebay_fx_red_cross` | `fx_red_cross` | `hero` | `15.44×15.44×2.97m` | `assets/3d/models/vebay_fx_red_cross.glb` | vùng cấm bay, cấm bay, phong tỏa, chặn đứng, dấu x, cắt đứt |
| 100 | `vebay_fx_red_cross_lod_low` | `fx_red_cross` | `background` | `15.44×15.44×2.97m` | `assets/3d/models/vebay_fx_red_cross_lod_low.glb` | vùng cấm bay, cấm bay, phong tỏa, chặn đứng, dấu x, cắt đứt |
| 101 | `vebay_mil_battle_tank` | `military_armored_vehicle` | `hero` | `9.17×3.60×2.75m` | `assets/3d/models/vebay_mil_battle_tank.glb` | xe tăng, thiết giáp, đoàn xe tăng, tank, mũi tiến công (PBR) |
| 102 | `vebay_mil_battle_tank_lod_low` | `military_armored_vehicle` | `background` | `9.17×3.60×2.75m` | `assets/3d/models/vebay_mil_battle_tank_lod_low.glb` | xe tăng, thiết giáp, đoàn xe tăng, tank, mũi tiến công (PBR) |

## 3. Kho 14 Tuyến Hành Lang Địa Lý WGS84 Đã Khóa Tọa Độ (`corridor_gazetteer.json`)

| # | Bộ từ khóa kích hoạt tự động (`keywords`) | Số điểm mốc WGS84 |
|---|---|---|
| 1 | `mariana, challenger, tàu lặn` | 4 tọa độ |
| 2 | `kourou, tên lửa, bệ phóng` | 4 tọa độ |
| 3 | `mercator, greenland, laea, úc` | 4 tọa độ |
| 4 | `nile, sahara, khartoum, hợp lưu` | 4 tọa độ |
| 5 | `samoa, đổi ngày, dateline, tonga` | 5 tọa độ |
| 6 | `iceland, reykjavik, tách mảng, kiến tạo` | 4 tọa độ |
| 7 | `point nemo, nemo, iss, trạm vũ trụ` | 4 tọa độ |
| 8 | `shinkansen, tokaido, osaka, núi phú sĩ` | 6 tọa độ |
| 9 | `suez, kênh đào suez, hảo vọng` | 4 tọa độ |
| 10 | `panama, gatun, miraflores` | 4 tọa độ |
| 11 | `gibraltar, ma-rốc, ma rốc, morocco, tây ban nha` | 4 tọa độ |
| 12 | `bắc cực, arctic, polar, london, tokyo, vòng cung lớn` | 5 tọa độ |
| 13 | `cái mép, vũng tàu, việt nam, hải phòng, biển đông` | 5 tọa độ |
| 14 | `malacca, singapore, phillip` | 4 tọa độ |

## 4. Toàn Bộ 65 Âm Thanh Meme Viral Đã Cấp Quyền Trong `media_warehouse` (Myinstants VN & US)

| # | ID | Tên hiệu ứng (`title`) | Nguồn | Nhãn tự động (`labels`) | File |
|---|---|---|---|---|---|
| 1 | `sfx_a08e404f2c0f` | 10 điểm | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_a08e404f2c0f.mp3` |
| 2 | `sfx_997bd31d304e` | ối dồi ôi | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_997bd31d304e.mp3` |
| 3 | `sfx_80e9767ff7de` | baby laughing meme | `myinstants_vn` | `sfx:comedy` | `files/sfx/sfx_80e9767ff7de.mp3` |
| 4 | `sfx_6690c938e308` | Gòi gòi tới công chuyện | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_6690c938e308.mp3` |
| 5 | `sfx_0866ddc19e70` | trời ơi cứu tui trời ơi | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_0866ddc19e70.mp3` |
| 6 | `sfx_1e75b31ae5d8` | trời ơi khoan, hahaha | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_1e75b31ae5d8.mp3` |
| 7 | `sfx_a568a77f58e4` | cái jz bà nội, jz | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_a568a77f58e4.mp3` |
| 8 | `sfx_8df356d05a0e` | VINE BOOM SOUND | `myinstants_vn` | `sfx:impact` | `files/sfx/sfx_8df356d05a0e.mp3` |
| 9 | `sfx_cbee6fe14b41` | Anime Wow | `myinstants_vn` | `sfx:surprise` | `files/sfx/sfx_cbee6fe14b41.mp3` |
| 10 | `sfx_f9a24a01616d` | chưa gặp bao giờ luôn | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_f9a24a01616d.mp3` |
| 11 | `sfx_18c0353557bf` | Ghê chưa ghê chưa | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_18c0353557bf.mp3` |
| 12 | `sfx_768a8204f358` | boy laugh (cậu bé cười) | `myinstants_vn` | `sfx:comedy` | `files/sfx/sfx_768a8204f358.mp3` |
| 13 | `sfx_2def24b4f49c` | Ái ố sì mà | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_2def24b4f49c.mp3` |
| 14 | `sfx_d25d645d1f10` | Among Us role reveal sound | `myinstants_vn` | `sfx:reveal` | `files/sfx/sfx_d25d645d1f10.mp3` |
| 15 | `sfx_1dfdba3f2169` | Fart | `myinstants_vn` | `sfx:comedy` | `files/sfx/sfx_1dfdba3f2169.mp3` |
| 16 | `sfx_a203e9624ddc` | chắc là cậu mệt mỏi lắm | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_a203e9624ddc.mp3` |
| 17 | `sfx_fd255e5e0f53` | Tiếng vỗ tay | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_fd255e5e0f53.mp3` |
| 18 | `sfx_984325fa5e07` | FAAAH | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_984325fa5e07.mp3` |
| 19 | `sfx_82d939078a98` | goi goi may xong goi | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_82d939078a98.mp3` |
| 20 | `sfx_16d9168fce07` | atumalaca hahahahaha | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_16d9168fce07.mp3` |
| 21 | `sfx_c3fa28e4e074` | backgroundmusic | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_c3fa28e4e074.mp3` |
| 22 | `sfx_5f0f66fa6b27` | Nhạc xổ số | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_5f0f66fa6b27.mp3` |
| 23 | `sfx_93ed7beb3459` | thôi thôi mày đừng có bốc phét | `myinstants_vn` | `sfx:reaction` | `files/sfx/sfx_93ed7beb3459.mp3` |
| 24 | `sfx_0b581df9bfd0` | oh no no no laugh | `myinstants_vn` | `sfx:comedy` | `files/sfx/sfx_0b581df9bfd0.mp3` |
| 25 | `sfx_b8d6ffba34ee` | Mac Quack | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_b8d6ffba34ee.mp3` |
| 26 | `sfx_1e6163749cac` | trời trời nó làm gì khó coi trời | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_1e6163749cac.mp3` |
| 27 | `sfx_304895b06ea8` | ủa j zợ | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_304895b06ea8.mp3` |
| 28 | `sfx_baf202f9f872` | dun dun dunnnnnnnn | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_baf202f9f872.mp3` |
| 29 | `sfx_eba288cfeea3` | meme violin (sad violin) | `myinstants_vn` | `sfx:comedy` | `files/sfx/sfx_eba288cfeea3.mp3` |
| 30 | `sfx_b4dae10c7808` | romanceeeeeeeeeeeeee | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_b4dae10c7808.mp3` |
| 31 | `sfx_a3788ccc307c` | dramatic tiktok | `myinstants_vn` | `sfx:reveal` | `files/sfx/sfx_a3788ccc307c.mp3` |
| 32 | `sfx_93445b6b9684` | bing bing bing | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_93445b6b9684.mp3` |
| 33 | `sfx_a00f499cc452` | asian meme huh? | `myinstants_vn` | `sfx:comedy, sfx:surprise` | `files/sfx/sfx_a00f499cc452.mp3` |
| 34 | `sfx_ef2d62353548` | Punch Sound | `myinstants_vn` | `sfx:impact` | `files/sfx/sfx_ef2d62353548.mp3` |
| 35 | `sfx_9b291687bac6` | Shocked sound | `myinstants_vn` | `sfx:surprise` | `files/sfx/sfx_9b291687bac6.mp3` |
| 36 | `sfx_594457d8923a` | Maa tari oo bhai | `myinstants_vn` | `sfx:general` | `files/sfx/sfx_594457d8923a.mp3` |
| 37 | `sfx_c3545c0baf98` | FAHHHHHHHHHHHHHH | `myinstants_us` | `sfx:general` | `files/sfx/sfx_c3545c0baf98.mp3` |
| 38 | `sfx_2b00fd66383e` | Yo phone is ringing your phone was ringing | `myinstants_us` | `sfx:notification` | `files/sfx/sfx_2b00fd66383e.mp3` |
| 39 | `sfx_952c7489ac56` | HUSS HUSS HUSS Phonk | `myinstants_us` | `sfx:general` | `files/sfx/sfx_952c7489ac56.mp3` |
| 40 | `sfx_4662af5be66c` | Slip Fart - Cuffem | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_4662af5be66c.mp3` |
| 41 | `sfx_9faee0fdafeb` | rizz sound effect | `myinstants_us` | `sfx:general` | `files/sfx/sfx_9faee0fdafeb.mp3` |
| 42 | `sfx_e5f69d827793` | CapCut explosion sound | `myinstants_us` | `sfx:impact` | `files/sfx/sfx_e5f69d827793.mp3` |
| 43 | `sfx_19d9313e3aa1` | Dexter meme | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_19d9313e3aa1.mp3` |
| 44 | `sfx_844329684eb8` | Huss Huss Huss | `myinstants_us` | `sfx:general` | `files/sfx/sfx_844329684eb8.mp3` |
| 45 | `sfx_ef0b16b78820` | bark&fart | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_ef0b16b78820.mp3` |
| 46 | `sfx_e5aa681f412e` | Buzzer | `myinstants_us` | `sfx:error` | `files/sfx/sfx_e5aa681f412e.mp3` |
| 47 | `sfx_ddd20ccf5a37` | Fart Button | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_ddd20ccf5a37.mp3` |
| 48 | `sfx_a3e2ad227ef9` | Apple Pay | `myinstants_us` | `sfx:general` | `files/sfx/sfx_a3e2ad227ef9.mp3` |
| 49 | `sfx_5f1ea8d49484` | Fahhh | `myinstants_us` | `sfx:general` | `files/sfx/sfx_5f1ea8d49484.mp3` |
| 50 | `sfx_b512a3b7b580` | peppa pig BOOSTED | `myinstants_us` | `sfx:general` | `files/sfx/sfx_b512a3b7b580.mp3` |
| 51 | `sfx_0b7381078e3c` | BRUH | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_0b7381078e3c.mp3` |
| 52 | `sfx_36da9f7577e4` | SpongeBob Fail | `myinstants_us` | `sfx:error` | `files/sfx/sfx_36da9f7577e4.mp3` |
| 53 | `sfx_6322ceeda0ba` | Samsung Bass Boosted Alarm | `myinstants_us` | `sfx:notification` | `files/sfx/sfx_6322ceeda0ba.mp3` |
| 54 | `sfx_0ba1e2f3d2ad` | Chicken on tree screaming | `myinstants_us` | `sfx:reaction` | `files/sfx/sfx_0ba1e2f3d2ad.mp3` |
| 55 | `sfx_e3767cbf5632` | Bone Crack | `myinstants_us` | `sfx:general` | `files/sfx/sfx_e3767cbf5632.mp3` |
| 56 | `sfx_8176708feb43` | anime ahh | `myinstants_us` | `sfx:general` | `files/sfx/sfx_8176708feb43.mp3` |
| 57 | `sfx_106049d1761c` | HUH? Cat meme | `myinstants_us` | `sfx:comedy, sfx:reaction, sfx:surprise` | `files/sfx/sfx_106049d1761c.mp3` |
| 58 | `sfx_55ef9693e024` | cat laugh meme 1 | `myinstants_us` | `sfx:comedy, sfx:reaction` | `files/sfx/sfx_55ef9693e024.mp3` |
| 59 | `sfx_372a1895f2c9` | Metal pipe clang | `myinstants_us` | `sfx:general` | `files/sfx/sfx_372a1895f2c9.mp3` |
| 60 | `sfx_42e5274a3cca` | ding sound effect | `myinstants_us` | `sfx:notification` | `files/sfx/sfx_42e5274a3cca.mp3` |
| 61 | `sfx_333bb7a25c72` | M e o w ~ | `myinstants_us` | `sfx:general` | `files/sfx/sfx_333bb7a25c72.mp3` |
| 62 | `sfx_ed18e483b4be` | spiderman meme song | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_ed18e483b4be.mp3` |
| 63 | `sfx_50e826072ffe` | The Undertaker Bell | `myinstants_us` | `sfx:notification` | `files/sfx/sfx_50e826072ffe.mp3` |
| 64 | `sfx_551223e859cd` | KEYS KEYS KEYS O ALGO! O ALGO! | `myinstants_us` | `sfx:general` | `files/sfx/sfx_551223e859cd.mp3` |
| 65 | `sfx_4da4c2ea032b` | Gunshot meme | `myinstants_us` | `sfx:comedy` | `files/sfx/sfx_4da4c2ea032b.mp3` |

## 5. Toàn Bộ 200 Sound Meme Việt Nam (`assets/memes_vn/catalog.json`)

| # | ID | Tên meme âm thanh (`title`) | Nhóm (`category`) | Thời lượng | File |
|---|---|---|---|---|---|
| 1 | `meme_vn_001` | VINE BOOM SOUND | `impact` | `1.25s` | `meme_vn_001_vine-boom-sound-70972.mp3` |
| 2 | `meme_vn_002` | ối dồi ôi | `surprise` | `0.95s` | `meme_vn_002_oi-doi-oi-32780.mp3` |
| 3 | `meme_vn_003` | Anime Wow | `surprise` | `4.18s` | `meme_vn_003_anime-wow.mp3` |
| 4 | `meme_vn_004` | Fart | `comedy` | `0.31s` | `meme_vn_004_fart.mp3` |
| 5 | `meme_vn_005` | Among Us role reveal sound | `comedy` | `4.57s` | `meme_vn_005_among-us-role-reveal-sound-34956.mp3` |
| 6 | `meme_vn_006` | baby laughing meme | `laugh` | `6.59s` | `meme_vn_006_baby-laughing-meme-56428.mp3` |
| 7 | `meme_vn_007` | FAAAH | `scared` | `1.93s` | `meme_vn_007_faaah-63455.mp3` |
| 8 | `meme_vn_008` | 10 điểm | `happy` | `4.09s` | `meme_vn_008_10-diem-64132.mp3` |
| 9 | `meme_vn_009` | Gòi gòi tới công chuyện | `comedy` | `2.29s` | `meme_vn_009_goi-goi-toi-cong-chuyen-6492.mp3` |
| 10 | `meme_vn_010` | FAHHHHHHHHHHHHHH | `scared` | `1.93s` | `meme_vn_010_fahhhhhhhhhhhhhh-3525.mp3` |
| 11 | `meme_vn_011` | trời ơi cứu tui trời ơi | `scared` | `6.22s` | `meme_vn_011_troi-oi-cuu-tui-troi-oi-73577.mp3` |
| 12 | `meme_vn_012` | Mac Quack | `animal` | `1.15s` | `meme_vn_012_mac-quack-83896.mp3` |
| 13 | `meme_vn_013` | Shocked sound | `surprise` | `1.42s` | `meme_vn_013_shocked-sound-37548.mp3` |
| 14 | `meme_vn_014` | trời ơi khoan, hahaha | `laugh` | `15.18s` | `meme_vn_014_troi-oi-khoan-hahaha-96915.mp3` |
| 15 | `meme_vn_015` | chắc là cậu mệt mỏi lắm | `sad` | `16.83s` | `meme_vn_015_chac-la-cau-met-moi-lam-56028.mp3` |
| 16 | `meme_vn_016` | CapCut explosion sound | `impact` | `3.2s` | `meme_vn_016_capcut-explosion-sound-62266.mp3` |
| 17 | `meme_vn_017` | anime ahh | `surprise` | `0.84s` | `meme_vn_017_anime-ahh-73606.mp3` |
| 18 | `meme_vn_018` | asian meme huh? | `surprise` | `0.62s` | `meme_vn_018_asian-meme-huh-49043.mp3` |
| 19 | `meme_vn_019` | dramatic tiktok | `dramatic` | `12.63s` | `meme_vn_019_dramatic-tiktok-63207.mp3` |
| 20 | `meme_vn_020` | HAha funny laugh | `laugh` | `5.55s` | `meme_vn_020_haha-funny-laugh-93061.mp3` |
| 21 | `meme_vn_021` | boy laugh (cậu bé cười) | `laugh` | `5.8s` | `meme_vn_021_boy-laugh-cau-be-cuoi-19204.mp3` |
| 22 | `meme_vn_022` | Ghê chưa ghê chưa | `comedy` | `5.13s` | `meme_vn_022_ghe-chua-ghe-chua-91478.mp3` |
| 23 | `meme_vn_023` | Punch Sound | `impact` | `1.53s` | `meme_vn_023_punch-sound-86161.mp3` |
| 24 | `meme_vn_024` | 30 Mins | `comedy` | `29.06s` | `meme_vn_024_30-mins-40603.mp3` |
| 25 | `meme_vn_025` | romanceeeeeeeeeeeeee | `happy` | `5.81s` | `meme_vn_025_romanceeeeeeeeeeeeee-29042.mp3` |
| 26 | `meme_vn_026` | ding sound effect | `happy` | `2.95s` | `meme_vn_026_ding-sound-effect.mp3` |
| 27 | `meme_vn_027` | BRUH | `comedy` | `0.82s` | `meme_vn_027_bruh.mp3` |
| 28 | `meme_vn_028` | linda jz má | `comedy` | `1.28s` | `meme_vn_028_linda-jz-ma-81809.mp3` |
| 29 | `meme_vn_029` | Ái ố sì mà | `comedy` | `3.39s` | `meme_vn_029_ai-o-si-ma-1541.mp3` |
| 30 | `meme_vn_030` | chưa gặp bao giờ luôn | `surprise` | `4.05s` | `meme_vn_030_chua-gap-bao-gio-luon-52345.mp3` |
| 31 | `meme_vn_031` | ACK | `comedy` | `5.02s` | `meme_vn_031_ack-87763.mp3` |
| 32 | `meme_vn_032` | dun dun dunnnnnnnn | `dramatic` | `5.12s` | `meme_vn_032_dun-dun-dunnnnnnnn-68584.mp3` |
| 33 | `meme_vn_033` | backgroundmusic | `music` | `14.97s` | `meme_vn_033_backgroundmusic-23710.mp3` |
| 34 | `meme_vn_034` | rizz sound effect | `comedy` | `1.93s` | `meme_vn_034_rizz-sound-effect-54189.mp3` |
| 35 | `meme_vn_035` | bing bing bing | `happy` | `1.12s` | `meme_vn_035_bing-bing-bing-41584.mp3` |
| 36 | `meme_vn_036` | loading.. | `sfx` | `2.69s` | `meme_vn_036_loading-3234.mp3` |
| 37 | `meme_vn_037` | metal gear alert sound effect | `scared` | `1.93s` | `meme_vn_037_metal-gear-alert-sound-effect-82026.mp3` |
| 38 | `meme_vn_038` | Metal pipe clang | `impact` | `2.79s` | `meme_vn_038_metal-pipe-clang-80894.mp3` |
| 39 | `meme_vn_039` | buy | `sfx` | `1.2s` | `meme_vn_039_buy.mp3` |
| 40 | `meme_vn_040` | atumalaca hahahahaha | `laugh` | `30.37s` | `meme_vn_040_atumalaca-hahahahaha-10396.mp3` |
| 41 | `meme_vn_041` | Correct Answer GameShow | `happy` | `1.27s` | `meme_vn_041_correct-answer-gameshow.mp3` |
| 42 | `meme_vn_042` | goi goi may xong goi | `comedy` | `5.15s` | `meme_vn_042_goi-goi-may-xong-goi-2026.mp3` |
| 43 | `meme_vn_043` | shocking! | `surprise` | `2.39s` | `meme_vn_043_shocking-74303.mp3` |
| 44 | `meme_vn_044` | cat laugh meme 1 | `laugh` | `3.63s` | `meme_vn_044_cat-laugh-meme-1-15761.mp3` |
| 45 | `meme_vn_045` | slap hard | `impact` | `1.35s` | `meme_vn_045_slap-hard-84097.mp3` |
| 46 | `meme_vn_046` | Dexter meme | `comedy` | `10.71s` | `meme_vn_046_dexter-meme-26140.mp3` |
| 47 | `meme_vn_047` | YAAAAAAAAY | `happy` | `8.15s` | `meme_vn_047_yaaaaaaaay.mp3` |
| 48 | `meme_vn_048` | bonk doge | `impact` | `0.43s` | `meme_vn_048_bonk-doge-81934.mp3` |
| 49 | `meme_vn_049` | trời trời nó làm gì khó coi trời | `comedy` | `5.28s` | `meme_vn_049_troi-troi-no-lam-gi-kho-coi-troi-76906.mp3` |
| 50 | `meme_vn_050` | meme violin (sad violin) | `sad` | `4.55s` | `meme_vn_050_meme-violin-sad-violin-1460.mp3` |
| 51 | `meme_vn_051` | Quick Ting | `happy` | `0.94s` | `meme_vn_051_quick-ting-57430.mp3` |
| 52 | `meme_vn_052` | Oh My God Meme | `surprise` | `1.64s` | `meme_vn_052_oh-my-god-meme-88573.mp3` |
| 53 | `meme_vn_053` | Nhạc chuông zalo cuộc gọi đến | `sfx` | `8.5s` | `meme_vn_053_nhac-chuong-zalo-cuoc-goi-den-29627.mp3` |
| 54 | `meme_vn_054` | Meme mp3 | `comedy` | `10.18s` | `meme_vn_054_meme-mp3-37545.mp3` |
| 55 | `meme_vn_055` | thôi thôi mày đừng có bốc phét | `comedy` | `8.03s` | `meme_vn_055_thoi-thoi-may-dung-co-boc-phet-67028.mp3` |
| 56 | `meme_vn_056` | Wow Anime meme | `surprise` | `4.2s` | `meme_vn_056_wow-anime-meme-55752.mp3` |
| 57 | `meme_vn_057` | spiderman meme song | `music` | `12.4s` | `meme_vn_057_spiderman-meme-song-37638.mp3` |
| 58 | `meme_vn_058` | a few moments later sponge bob sfx fun | `sfx` | `2.02s` | `meme_vn_058_a-few-moments-later-sponge-bob-sfx-fun-80331.mp3` |
| 59 | `meme_vn_059` | Tununuuuu | `comedy` | `3.67s` | `meme_vn_059_tununuuuu-67224.mp3` |
| 60 | `meme_vn_060` | Money SoundFX | `sfx` | `3.06s` | `meme_vn_060_money-soundfx-72186.mp3` |
| 61 | `meme_vn_061` | Tiếng vỗ tay | `happy` | `7.13s` | `meme_vn_061_tieng-vo-tay-87231.mp3` |
| 62 | `meme_vn_062` | bark&fart | `comedy` | `1.22s` | `meme_vn_062_bark-fart-38489.mp3` |
| 63 | `meme_vn_063` | The Undertaker Bell | `dramatic` | `4.21s` | `meme_vn_063_the-undertaker-bell-30938.mp3` |
| 64 | `meme_vn_064` | Bone Crack | `impact` | `1.07s` | `meme_vn_064_bone-crack-23901.mp3` |
| 65 | `meme_vn_065` | Ayooogima | `comedy` | `8.36s` | `meme_vn_065_ayooogima-91567.mp3` |
| 66 | `meme_vn_066` | Nhạc xổ số | `music` | `17.4s` | `meme_vn_066_nhac-xo-so-46894.mp3` |
| 67 | `meme_vn_067` | Thầy Giáo Ba Cười | `laugh` | `10.76s` | `meme_vn_067_thay-giao-ba-cuoi-91990.mp3` |
| 68 | `meme_vn_068` | Hồi chiều trời mưa | `music` | `13.92s` | `meme_vn_068_hoi-chieu-troi-mua-3573.mp3` |
| 69 | `meme_vn_069` | Maa tari oo bhai | `comedy` | `9.94s` | `meme_vn_069_maa-tari-oo-bhai-7312.mp3` |
| 70 | `meme_vn_070` | Звук фотоаппарата | `sfx` | `0.7s` | `meme_vn_070_zvuk-fotoapparata-61186.mp3` |
| 71 | `meme_vn_071` | Fahhh | `scared` | `2.28s` | `meme_vn_071_fahhh-42300.mp3` |
| 72 | `meme_vn_072` | Pop SFX | `sfx` | `0.29s` | `meme_vn_072_pop-sfx-75405.mp3` |
| 73 | `meme_vn_073` | Chan Drama | `dramatic` | `1.93s` | `meme_vn_073_chan-drama.mp3` |
| 74 | `meme_vn_074` | M e o w ~ | `animal` | `1.88s` | `meme_vn_074_m-e-o-w-82698.mp3` |
| 75 | `meme_vn_075` | among us role reveal sound effect | `comedy` | `4.25s` | `meme_vn_075_among-us-role-reveal-sound-effect-3925.mp3` |
| 76 | `meme_vn_076` | Pistol-shot | `impact` | `1.85s` | `meme_vn_076_pistol-shot-83692.mp3` |
| 77 | `meme_vn_077` | Fart Meme Sound | `comedy` | `1.93s` | `meme_vn_077_fart-meme-sound-46799.mp3` |
| 78 | `meme_vn_078` | Illuminati Confirmed Meme | `dramatic` | `7.84s` | `meme_vn_078_illuminati-confirmed-meme-99730.mp3` |
| 79 | `meme_vn_079` | Ngon thí | `comedy` | `13.43s` | `meme_vn_079_ngon-thi-53594.mp3` |
| 80 | `meme_vn_080` | Hí chào cậu | `happy` | `2.35s` | `meme_vn_080_hi-chao-cau-98210.mp3` |
| 81 | `meme_vn_081` | cái jz bà nội, jz | `comedy` | `1.28s` | `meme_vn_081_cai-jz-ba-noi-jz-19528.mp3` |
| 82 | `meme_vn_082` | Cartoon Slip | `sfx` | `0.2s` | `meme_vn_082_cartoon-slip-89839.mp3` |
| 83 | `meme_vn_083` | ta-da! | `happy` | `2.07s` | `meme_vn_083_ta-da-35796.mp3` |
| 84 | `meme_vn_084` | Fart Button | `comedy` | `0.34s` | `meme_vn_084_fart-button.mp3` |
| 85 | `meme_vn_085` | indian song | `music` | `7.01s` | `meme_vn_085_indian-song-26519.mp3` |
| 86 | `meme_vn_086` | running sound | `sfx` | `2.12s` | `meme_vn_086_running-sound-50715.mp3` |
| 87 | `meme_vn_087` | Whoosh Wind | `sfx` | `0.65s` | `meme_vn_087_whoosh-wind-64105.mp3` |
| 88 | `meme_vn_088` | GAY- | `comedy` | `5.5s` | `meme_vn_088_gay-99817.mp3` |
| 89 | `meme_vn_089` | RUN vine | `comedy` | `8.26s` | `meme_vn_089_run-vine.mp3` |
| 90 | `meme_vn_090` | Ki kore | `comedy` | `11.49s` | `meme_vn_090_ki-kore-56705.mp3` |
| 91 | `meme_vn_091` | Luminati Confirmed? | `dramatic` | `7.73s` | `meme_vn_091_luminati-confirmed.mp3` |
| 92 | `meme_vn_092` | tiếng xì hơi vang vọng | `comedy` | `1.87s` | `meme_vn_092_tieng-xi-hoi-vang-vong-4027.mp3` |
| 93 | `meme_vn_093` | Awkward cricket | `comedy` | `4.44s` | `meme_vn_093_awkward-cricket-74642.mp3` |
| 94 | `meme_vn_094` | Tiki tiki boosted | `music` | `16.75s` | `meme_vn_094_tiki-tiki-boosted-78336.mp3` |
| 95 | `meme_vn_095` | Chicken on tree screaming | `animal` | `5.74s` | `meme_vn_095_chicken-on-tree-screaming-53890.mp3` |
| 96 | `meme_vn_096` | Camera Flash Sound Effect | `sfx` | `2.02s` | `meme_vn_096_camera-flash-sound-effect-89976.mp3` |
| 97 | `meme_vn_097` | AAAAAAAAAAAAAAAAAAAA é lutador | `scared` | `6.45s` | `meme_vn_097_aaaaaaaaaaaaaaaaaaaa-e-lutador-57357.mp3` |
| 98 | `meme_vn_098` | Arkh | `comedy` | `0.48s` | `meme_vn_098_arkh-73456.mp3` |
| 99 | `meme_vn_099` | Ayyy ayyy ayyy scream | `scared` | `17.27s` | `meme_vn_099_ayyy-ayyy-ayyy-scream-30969.mp3` |
| 100 | `meme_vn_100` | Đéo tin | `comedy` | `2.8s` | `meme_vn_100_deo-tin-18478.mp3` |
| 101 | `meme_vn_101` | Nani what!? | `surprise` | `1.46s` | `meme_vn_101_nani-what-93247.mp3` |
| 102 | `meme_vn_102` | oh no no no laugh | `laugh` | `10.89s` | `meme_vn_102_oh-no-no-no-laugh-56694.mp3` |
| 103 | `meme_vn_103` | chuông chùa | `sfx` | `1.91s` | `meme_vn_103_chuong-chua-18461.mp3` |
| 104 | `meme_vn_104` | Reload Gun Sound | `sfx` | `1.28s` | `meme_vn_104_reload-gun-sound-21869.mp3` |
| 105 | `meme_vn_105` | Yo phone is ringing your phone was ringing | `sfx` | `17.24s` | `meme_vn_105_yo-phone-is-ringing-your-phone-was-ringing-78391.mp3` |
| 106 | `meme_vn_106` | Ocean meme | `music` | `10.89s` | `meme_vn_106_ocean-meme-81622.mp3` |
| 107 | `meme_vn_107` | Hello, i'm Verity! | `comedy` | `12.52s` | `meme_vn_107_hello-im-verity-60112.mp3` |
| 108 | `meme_vn_108` | BRUH sound effect! | `comedy` | `0.82s` | `meme_vn_108_bruh-sound-effect-26614.mp3` |
| 109 | `meme_vn_109` | oohh chinese man | `comedy` | `2.0s` | `meme_vn_109_oohh-chinese-man-96248.mp3` |
| 110 | `meme_vn_110` | khá bảnh ảo thật đấy | `comedy` | `0.91s` | `meme_vn_110_kha-banh-ao-that-day-15605.mp3` |
| 111 | `meme_vn_111` | magic fairy | `sfx` | `1.63s` | `meme_vn_111_magic-fairy-3490.mp3` |
| 112 | `meme_vn_112` | ROBLOX oof | `comedy` | `1.0s` | `meme_vn_112_roblox-oof.mp3` |
| 113 | `meme_vn_113` | Duck toy sound | `comedy` | `0.96s` | `meme_vn_113_duck-toy-sound-18073.mp3` |
| 114 | `meme_vn_114` | oh my god bro oh hell nah man | `surprise` | `10.8s` | `meme_vn_114_oh-my-god-bro-oh-hell-nah-man-42939.mp3` |
| 115 | `meme_vn_115` | Dog Laughing Hihihi | `laugh` | `8.87s` | `meme_vn_115_dog-laughing-hihihi-2470.mp3` |
| 116 | `meme_vn_116` | Popular Riser metallic sound effect | `sfx` | `2.76s` | `meme_vn_116_popular-riser-metallic-sound-effect-41559.mp3` |
| 117 | `meme_vn_117` | Punch Effect | `impact` | `0.37s` | `meme_vn_117_punch-effect-75919.mp3` |
| 118 | `meme_vn_118` | Cash registere sound | `sfx` | `1.04s` | `meme_vn_118_cash-registere-sound-74680.mp3` |
| 119 | `meme_vn_119` | con cai nit | `comedy` | `0.9s` | `meme_vn_119_con-cai-nit-49149.mp3` |
| 120 | `meme_vn_120` | Tuco: GET OUT | `comedy` | `1.03s` | `meme_vn_120_tuco-get-out-30566.mp3` |
| 121 | `meme_vn_121` | Angry Cat Meow | `animal` | `1.44s` | `meme_vn_121_angry-cat-meow.mp3` |
| 122 | `meme_vn_122` | Get Out Meme | `comedy` | `1.03s` | `meme_vn_122_get-out-meme-91882.mp3` |
| 123 | `meme_vn_123` | Duck Sound Meme | `animal` | `0.17s` | `meme_vn_123_duck-sound-meme-96975.mp3` |
| 124 | `meme_vn_124` | Awkward Moment | `comedy` | `1.46s` | `meme_vn_124_awkward-moment-64361.mp3` |
| 125 | `meme_vn_125` | Old Church Bell Meme | `dramatic` | `3.81s` | `meme_vn_125_old-church-bell-meme-49205.mp3` |
| 126 | `meme_vn_126` | -999 Social Credit Siren | `comedy` | `6.25s` | `meme_vn_126_999-social-credit-siren-82729.mp3` |
| 127 | `meme_vn_127` | sad meow song | `sad` | `25.04s` | `meme_vn_127_sad-meow-song-88771.mp3` |
| 128 | `meme_vn_128` | Mario Jump | `sfx` | `0.86s` | `meme_vn_128_mario-jump.mp3` |
| 129 | `meme_vn_129` | SpongeBob Fail | `comedy` | `3.38s` | `meme_vn_129_spongebob-fail-11236.mp3` |
| 130 | `meme_vn_130` | Ambatukam | `comedy` | `10.31s` | `meme_vn_130_ambatukam-40634.mp3` |
| 131 | `meme_vn_131` | Math meme | `comedy` | `6.76s` | `meme_vn_131_math-meme-49767.mp3` |
| 132 | `meme_vn_132` | ủa j zợ | `surprise` | `6.99s` | `meme_vn_132_ua-j-zo-3027.mp3` |
| 133 | `meme_vn_133` | Transition (whoosh) | `sfx` | `2.16s` | `meme_vn_133_transition-whoosh-87155.mp3` |
| 134 | `meme_vn_134` | Mambo曼波 诗歌剧Matikanetannhauser | `music` | `0.88s` | `meme_vn_134_mamboman-bo-shi-ge-ju-matikanetannhauser-9173.mp3` |
| 135 | `meme_vn_135` | Hub Intro Sound | `comedy` | `4.17s` | `meme_vn_135_hub-intro-sound-55662.mp3` |
| 136 | `meme_vn_136` | Gõ bàn phím | `sfx` | `17.63s` | `meme_vn_136_go-ban-phim-62972.mp3` |
| 137 | `meme_vn_137` | Mouse Click Sound | `sfx` | `3.07s` | `meme_vn_137_mouse-click-sound-63406.mp3` |
| 138 | `meme_vn_138` | danger alarm sound effect meme | `scared` | `15.19s` | `meme_vn_138_danger-alarm-sound-effect-meme-98361.mp3` |
| 139 | `meme_vn_139` | correct (ding) | `happy` | `2.95s` | `meme_vn_139_correct-ding.mp3` |
| 140 | `meme_vn_140` | Khoan dừng khoảng chừng là 2 giây | `comedy` | `2.9s` | `meme_vn_140_khoan-dung-khoang-chung-la-2-giay-9044.mp3` |
| 141 | `meme_vn_141` | Michael Jackson Hee Hee | `happy` | `1.42s` | `meme_vn_141_michael-jackson-hee-hee-40277.mp3` |
| 142 | `meme_vn_142` | Cute squeaky toy noise | `sfx` | `1.07s` | `meme_vn_142_cute-squeaky-toy-noise-6062.mp3` |
| 143 | `meme_vn_143` | Huh? Ceeday | `surprise` | `1.16s` | `meme_vn_143_huh-ceeday-65118.mp3` |
| 144 | `meme_vn_144` | omg wow! | `surprise` | `4.43s` | `meme_vn_144_omg-wow-49521.mp3` |
| 145 | `meme_vn_145` | Bone crack meme | `impact` | `1.07s` | `meme_vn_145_bone-crack-meme-29466.mp3` |
| 146 | `meme_vn_146` | Long brain fart | `comedy` | `11.86s` | `meme_vn_146_long-brain-fart-60967.mp3` |
| 147 | `meme_vn_147` | GGEZ song | `comedy` | `7.58s` | `meme_vn_147_ggez-song-2119.mp3` |
| 148 | `meme_vn_148` | Cringe Sus Anime Girl | `comedy` | `0.84s` | `meme_vn_148_cringe-sus-anime-girl-99264.mp3` |
| 149 | `meme_vn_149` | women bu yi yang | `music` | `12.7s` | `meme_vn_149_women-bu-yi-yang-85152.mp3` |
| 150 | `meme_vn_150` | blush (rizz) sound effect | `comedy` | `1.93s` | `meme_vn_150_blush-rizz-sound-effect-74091.mp3` |
| 151 | `meme_vn_151` | Bomman chửi cuộc đời | `comedy` | `7.22s` | `meme_vn_151_bomman-chui-cuoc-doi-95796.mp3` |
| 152 | `meme_vn_152` | What The Hell Meme Sound Effect | `surprise` | `7.65s` | `meme_vn_152_what-the-hell-meme-sound-effect-95969.mp3` |
| 153 | `meme_vn_153` | FAHHHHHHHHH!!! | `scared` | `2.58s` | `meme_vn_153_fahhhhhhhhh-75211.mp3` |
| 154 | `meme_vn_154` | AUUGHHH | `scared` | `9.47s` | `meme_vn_154_auughhh-79002.mp3` |
| 155 | `meme_vn_155` | Fart with echo and reverb | `comedy` | `1.81s` | `meme_vn_155_fart-with-echo-and-reverb-70361.mp3` |
| 156 | `meme_vn_156` | Chicken tree scream | `animal` | `12.0s` | `meme_vn_156_chicken-tree-scream-26381.mp3` |
| 157 | `meme_vn_157` | Dramatic Boomer | `dramatic` | `1.34s` | `meme_vn_157_dramatic-boomer-29428.mp3` |
| 158 | `meme_vn_158` | Bongo Run (SFX) | `sfx` | `1.66s` | `meme_vn_158_bongo-run-sfx-43340.mp3` |
| 159 | `meme_vn_159` | Munch (eating / biting) | `sfx` | `0.95s` | `meme_vn_159_munch-eating-biting-35751.mp3` |
| 160 | `meme_vn_160` | Vine Boom (meme) | `impact` | `1.25s` | `meme_vn_160_vine-boom-meme-7639.mp3` |
| 161 | `meme_vn_161` | đồ ngu đồ ăn hại | `comedy` | `4.39s` | `meme_vn_161_do-ngu-do-an-hai-34513.mp3` |
| 162 | `meme_vn_162` | Discord Notification | `sfx` | `0.48s` | `meme_vn_162_discord-notification-38119.mp3` |
| 163 | `meme_vn_163` | hmm china | `comedy` | `1.04s` | `meme_vn_163_hmm-china-69680.mp3` |
| 164 | `meme_vn_164` | NO, Meme | `comedy` | `0.37s` | `meme_vn_164_no-meme-85618.mp3` |
| 165 | `meme_vn_165` | Keyboard Typing Sound | `sfx` | `10.06s` | `meme_vn_165_keyboard-typing-sound-16012.mp3` |
| 166 | `meme_vn_166` | nope | `comedy` | `0.37s` | `meme_vn_166_nope.mp3` |
| 167 | `meme_vn_167` | báo thức | `sfx` | `17.53s` | `meme_vn_167_bao-thuc-2666.mp3` |
| 168 | `meme_vn_168` | Explosion meme | `impact` | `1.51s` | `meme_vn_168_explosion-meme-33169.mp3` |
| 169 | `meme_vn_169` | iPhone Notification | `sfx` | `4.62s` | `meme_vn_169_iphone-notification-71441.mp3` |
| 170 | `meme_vn_170` | formula 1 box box | `sfx` | `1.28s` | `meme_vn_170_formula-1-box-box-27468.mp3` |
| 171 | `meme_vn_171` | Cashh Money | `sfx` | `1.37s` | `meme_vn_171_cashh-money-77765.mp3` |
| 172 | `meme_vn_172` | Apple Pay | `sfx` | `1.41s` | `meme_vn_172_apple-pay-45496.mp3` |
| 173 | `meme_vn_173` | omg bruh oh hell nah | `surprise` | `10.4s` | `meme_vn_173_omg-bruh-oh-hell-nah-1993.mp3` |
| 174 | `meme_vn_174` | whoosh sfx | `sfx` | `0.98s` | `meme_vn_174_whoosh-sfx-32736.mp3` |
| 175 | `meme_vn_175` | nuagghhhh scream | `scared` | `3.55s` | `meme_vn_175_nuagghhhh-scream-41566.mp3` |
| 176 | `meme_vn_176` | UH PUBG | `comedy` | `0.42s` | `meme_vn_176_uh-pubg-37303.mp3` |
| 177 | `meme_vn_177` | oh my god, wow! | `surprise` | `6.6s` | `meme_vn_177_oh-my-god-wow-47646.mp3` |
| 178 | `meme_vn_178` | *Snore* mimimimimimi | `sfx` | `5.67s` | `meme_vn_178_snore-mimimimimimi-76562.mp3` |
| 179 | `meme_vn_179` | fart with reverb | `comedy` | `3.2s` | `meme_vn_179_fart-with-reverb-17715.mp3` |
| 180 | `meme_vn_180` | alo vu ha em | `comedy` | `8.78s` | `meme_vn_180_alo-vu-ha-em-59872.mp3` |
| 181 | `meme_vn_181` | ENRIQUE! | `comedy` | `1.46s` | `meme_vn_181_enrique-34762.mp3` |
| 182 | `meme_vn_182` | discord join call | `sfx` | `1.28s` | `meme_vn_182_discord-join-call-94215.mp3` |
| 183 | `meme_vn_183` | Wow Guy | `surprise` | `0.67s` | `meme_vn_183_wow-guy.mp3` |
| 184 | `meme_vn_184` | Fading Scream | `scared` | `5.04s` | `meme_vn_184_fading-scream-39621.mp3` |
| 185 | `meme_vn_185` | Mày không thoát được đâu con trai | `dramatic` | `5.43s` | `meme_vn_185_may-khong-thoat-duoc-dau-con-trai-31729.mp3` |
| 186 | `meme_vn_186` | idea (ding sound effect) | `happy` | `2.95s` | `meme_vn_186_idea-ding-sound-effect-18595.mp3` |
| 187 | `meme_vn_187` | Nothing beats a jet2 holiday | `comedy` | `11.05s` | `meme_vn_187_nothing-beats-a-jet2-holiday-41694.mp3` |
| 188 | `meme_vn_188` | heavenly musiic | `music` | `11.73s` | `meme_vn_188_heavenly-musiic-80491.mp3` |
| 189 | `meme_vn_189` | DJ Stop | `sfx` | `1.28s` | `meme_vn_189_dj-stop-24379.mp3` |
| 190 | `meme_vn_190` | Crying Baby | `sad` | `1.72s` | `meme_vn_190_crying-baby-32053.mp3` |
| 191 | `meme_vn_191` | outro song | `music` | `18.7s` | `meme_vn_191_outro-song-77850.mp3` |
| 192 | `meme_vn_192` | hello sound effect(rare) | `happy` | `1.11s` | `meme_vn_192_hello-sound-effect-rare-68375.mp3` |
| 193 | `meme_vn_193` | Chinese Meme Song | `music` | `7.88s` | `meme_vn_193_chinese-meme-song-47857.mp3` |
| 194 | `meme_vn_194` | A day in my life (mp3) | `music` | `3.9s` | `meme_vn_194_a-day-in-my-life-mp3-28137.mp3` |
| 195 | `meme_vn_195` | Censor Beep 1 | `comedy` | `0.25s` | `meme_vn_195_censor-beep-1.mp3` |
| 196 | `meme_vn_196` | Minecraft Click | `sfx` | `0.84s` | `meme_vn_196_minecraft-click.mp3` |
| 197 | `meme_vn_197` | Ngon quá hà Linda | `comedy` | `7.73s` | `meme_vn_197_ngon-qua-ha-linda-14384.mp3` |
| 198 | `meme_vn_198` | moving stone | `sfx` | `1.75s` | `meme_vn_198_moving-stone-4179.mp3` |
| 199 | `meme_vn_199` | iPhone Camera Shutter Sound | `sfx` | `0.91s` | `meme_vn_199_iphone-camera-shutter-sound-86357.mp3` |
| 200 | `meme_vn_200` | Error glitch | `impact` | `1.33s` | `meme_vn_200_error-glitch-99192.mp3` |

## 6. Bảng Phân Bổ Nhãn Ngữ Nghĩa Trong `library/media_warehouse/catalog.json` (2,319 File)

| Nhãn (`label`) | Số lượng file | Cơ chế kích hoạt trong `engine/script_media_resolver.py` |
|---|---|---|
| `meme:general` | 1476 | Nhãn phân loại mở rộng trong kho |
| `meme:reaction` | 137 | Nhãn phân loại mở rộng trong kho |
| `meme:comedy` | 86 | hài, buồn cười, cười, trò đùa, punchline, funny, joke |
| `meme:impact` | 51 | va chạm, đâm, đập, chạm, rơi, ngã, dừng gấp, impact, hit, crash |
| `meme:movement` | 47 | chạy, lao, tăng tốc, trượt, lăn nhanh, vút, run, rush, speed, whoosh |
| `meme:surprise` | 44 | bất ngờ, ngạc nhiên, hoảng, giật mình, sững, surprise, shocked, panic |
| `meme:notification` | 40 | thông báo, điện thoại, tin nhắn, notification, message |
| `meme:awkward` | 37 | ngơ ngác, bối rối, lúng túng, im lặng, awkward, confused |
| `meme:reveal` | 36 | nhìn thấy, phát hiện, xuất hiện, lộ ra, mở ra, reveal, discover |
| `meme:tension` | 36 | căng thẳng, hồi hộp, chờ đợi, tension, suspense |
| `sfx:general` | 35 | Nhãn phân loại mở rộng trong kho |
| `sfx:comedy` | 31 | hài, buồn cười, cười, trò đùa, punchline, funny, joke |
| `sfx:reaction` | 21 | Nhãn phân loại mở rộng trong kho |
| `sfx:surprise` | 21 | bất ngờ, ngạc nhiên, hoảng, giật mình, sững, surprise, shocked, panic |
| `sfx:impact` | 20 | va chạm, đâm, đập, chạm, rơi, ngã, dừng gấp, impact, hit, crash |
| `sfx:notification` | 20 | thông báo, điện thoại, tin nhắn, notification, message |
| `sfx:reveal` | 19 | nhìn thấy, phát hiện, xuất hiện, lộ ra, mở ra, reveal, discover |
| `sfx:error` | 19 | sai, thất bại, lỗi, hỏng, fail, error |
| `sfx:movement` | 17 | chạy, lao, tăng tốc, trượt, lăn nhanh, vút, run, rush, speed, whoosh |
| `sfx:transition` | 17 | Nhãn phân loại mở rộng trong kho |
| `sfx:sparkle` | 17 | Nhãn phân loại mở rộng trong kho |
| `sfx:awkward` | 17 | ngơ ngác, bối rối, lúng túng, im lặng, awkward, confused |
| `sfx:bounce` | 17 | nảy, bật, lấy lại thăng bằng, recovery, bounce, landing |
| `sfx:dramatic` | 16 | kịch tính, drama, cao trào, dramatic |
| `sfx:swish` | 16 | Nhãn phân loại mở rộng trong kho |
| `sfx:glitch` | 16 | Nhãn phân loại mở rộng trong kho |
| `sfx:stop` | 16 | dừng, phanh, khựng, stop, brake |
| `sfx:tension` | 16 | căng thẳng, hồi hộp, chờ đợi, tension, suspense |
| `sfx:fail` | 16 | Nhãn phân loại mở rộng trong kho |
| `meme:naval` | 13 | Nhãn phân loại mở rộng trong kho |
| `meme:error` | 3 | sai, thất bại, lỗi, hỏng, fail, error |

## 7. Meme Vector Gốc (`library/memes/original`), Toybook Sprites & Vendor CC0 (`assets/vendor`)

### 7.1. 4 Meme Vector Gốc Sạch Bản Quyền 100% (`library/memes/original/manifest.json`)

- `deadpan_pause` (`01_deadpan_pause.png`) — Ngữ cảnh cho phép: `situational_irony, awkward_reaction, unexpected_failure` | Cấm: `important_combat, civilian_harm, emotional_climax`
- `confusion_burst` (`02_confusion_burst.png`) — Ngữ cảnh cho phép: `situational_irony, awkward_reaction, unexpected_failure` | Cấm: `important_combat, civilian_harm, emotional_climax`
- `impact_freeze` (`03_impact_freeze.png`) — Ngữ cảnh cho phép: `situational_irony, awkward_reaction, unexpected_failure` | Cấm: `important_combat, civilian_harm, emotional_climax`
- `awkward_error` (`04_awkward_error.png`) — Ngữ cảnh cho phép: `situational_irony, awkward_reaction, unexpected_failure` | Cấm: `important_combat, civilian_harm, emotional_climax`

### 7.2. 8 Vector Sprite `Curious Earth` 2x-Supersampled (`engine/curious_earth_vectors.py`)

- `draw_mini_astronaut`, `draw_explorer_boat`, `draw_blue_whale`, `draw_cargo_ship`, `draw_water_droplet`, `draw_eiffel_mini`, `draw_oasis_trees_and_houses`, `draw_cargo_pictogram_grid`

### 7.3. 11 Vendor Sprites & Low-Poly Models CC0 (`assets/vendor/catalog.json`)

- `kenney_tank_beige` — Tank Beige · top-down (`kenney_top_down_tanks/PNG/Tanks/tankBeige.png`, `CC0`, `render_ready=True`)
- `kenney_tank_black` — Tank Black · top-down (`kenney_top_down_tanks/PNG/Tanks/tankBlack.png`, `CC0`, `render_ready=True`)
- `kenney_tank_blue` — Tank Blue · top-down (`kenney_top_down_tanks/PNG/Tanks/tankBlue.png`, `CC0`, `render_ready=True`)
- `kenney_tank_green` — Tank Green · top-down (`kenney_top_down_tanks/PNG/Tanks/tankGreen.png`, `CC0`, `render_ready=True`)
- `kenney_tank_red` — Tank Red · top-down (`kenney_top_down_tanks/PNG/Tanks/tankRed.png`, `CC0`, `render_ready=True`)
- `quaternius_boat` — Boat · 3D model (`quaternius_ships/OBJ/Boat.obj`, `CC0`, `render_ready=False`)
- `quaternius_boat_sail` — Boat with sail · 3D model (`quaternius_ships/OBJ/BoatWSail.obj`, `CC0`, `render_ready=False`)
- `quaternius_cruise_ship` — Cruise ship · 3D model (`quaternius_ships/OBJ/CruiseShip.obj`, `CC0`, `render_ready=False`)
- `quaternius_lifeboat` — Lifeboat · 3D model (`quaternius_ships/OBJ/Lifeboat.obj`, `CC0`, `render_ready=False`)
- `quaternius_sail_ship` — Sail ship · 3D model (`quaternius_ships/OBJ/Sail ship.obj`, `CC0`, `render_ready=False`)
- `quaternius_viking_boat` — Viking boat · 3D model (`quaternius_ships/OBJ/Viking boat.obj`, `CC0`, `render_ready=False`)

## 8. Toàn Bộ 271 Quốc Kỳ ISO Tự Động Gắn Huy Hiệu Tròn (`assets/vendor/flag-icons/catalog.json`)

| ISO2 | ISO3 | Tên tiếng Việt (`name_vi`) | Tên quốc tế (`name`) | File SVG |
|---|---|---|---|---|
| `AD` | `AND` | Andorra | Andorra | `flags/4x3/ad.svg` |
| `AE` | `ARE` | Các Tiểu vương quốc Ả Rập Thống nhất | United Arab Emirates | `flags/4x3/ae.svg` |
| `AF` | `AFG` | Afghanistan | Afghanistan | `flags/4x3/af.svg` |
| `AG` | `ATG` | Antigua và Barbuda | Antigua and Barbuda | `flags/4x3/ag.svg` |
| `AI` | `AIA` | Anguilla | Anguilla | `flags/4x3/ai.svg` |
| `AL` | `ALB` | Albania | Albania | `flags/4x3/al.svg` |
| `AM` | `ARM` | Armenia | Armenia | `flags/4x3/am.svg` |
| `AO` | `AGO` | Angola | Angola | `flags/4x3/ao.svg` |
| `AQ` | `ATA` | Châu Nam Cực | Antarctica | `flags/4x3/aq.svg` |
| `AR` | `ARG` | Argentina | Argentina | `flags/4x3/ar.svg` |
| `ARAB` | `None` | None | None | `flags/4x3/arab.svg` |
| `AS` | `ASM` | Samoa thuộc Mỹ | American Samoa | `flags/4x3/as.svg` |
| `ASEAN` | `None` | None | None | `flags/4x3/asean.svg` |
| `AT` | `AUT` | Áo | Austria | `flags/4x3/at.svg` |
| `AU` | `ATC` | Quần đảo Ashmore và Cartier | Ashmore and Cartier Islands | `flags/4x3/au.svg` |
| `AW` | `ABW` | Aruba | Aruba | `flags/4x3/aw.svg` |
| `AX` | `ALD` | Åland | Aland | `flags/4x3/ax.svg` |
| `AZ` | `AZE` | Azerbaijan | Azerbaijan | `flags/4x3/az.svg` |
| `BA` | `BIH` | Bosna và Hercegovina | Bosnia and Herzegovina | `flags/4x3/ba.svg` |
| `BB` | `BRB` | Barbados | Barbados | `flags/4x3/bb.svg` |
| `BD` | `BGD` | Bangladesh | Bangladesh | `flags/4x3/bd.svg` |
| `BE` | `BEL` | Bỉ | Belgium | `flags/4x3/be.svg` |
| `BF` | `BFA` | Burkina Faso | Burkina Faso | `flags/4x3/bf.svg` |
| `BG` | `BGR` | Bulgaria | Bulgaria | `flags/4x3/bg.svg` |
| `BH` | `BHR` | Bahrain | Bahrain | `flags/4x3/bh.svg` |
| `BI` | `BDI` | Burundi | Burundi | `flags/4x3/bi.svg` |
| `BJ` | `BEN` | Bénin | Benin | `flags/4x3/bj.svg` |
| `BL` | `BLM` | Saint-Barthélemy | Saint Barthelemy | `flags/4x3/bl.svg` |
| `BM` | `BMU` | Bermuda | Bermuda | `flags/4x3/bm.svg` |
| `BN` | `BRN` | Brunei | Brunei | `flags/4x3/bn.svg` |
| `BO` | `BOL` | Bolivia | Bolivia | `flags/4x3/bo.svg` |
| `BQ` | `None` | None | None | `flags/4x3/bq.svg` |
| `BR` | `BRI` | Đảo Brazilian | Brazilian Island | `flags/4x3/br.svg` |
| `BS` | `BHS` | Bahamas | The Bahamas | `flags/4x3/bs.svg` |
| `BT` | `BTN` | Bhutan | Bhutan | `flags/4x3/bt.svg` |
| `BV` | `None` | None | None | `flags/4x3/bv.svg` |
| `BW` | `BWA` | Botswana | Botswana | `flags/4x3/bw.svg` |
| `BY` | `BLR` | Belarus | Belarus | `flags/4x3/by.svg` |
| `BZ` | `BLZ` | Belize | Belize | `flags/4x3/bz.svg` |
| `CA` | `CAN` | Canada | Canada | `flags/4x3/ca.svg` |
| `CC` | `None` | None | None | `flags/4x3/cc.svg` |
| `CD` | `COD` | Cộng hòa Dân chủ Congo | Democratic Republic of the Congo | `flags/4x3/cd.svg` |
| `CEFTA` | `None` | None | None | `flags/4x3/cefta.svg` |
| `CF` | `CAF` | Cộng hòa Trung Phi | Central African Republic | `flags/4x3/cf.svg` |
| `CG` | `COG` | Cộng hòa Congo | Republic of the Congo | `flags/4x3/cg.svg` |
| `CH` | `CHE` | Thụy Sĩ | Switzerland | `flags/4x3/ch.svg` |
| `CI` | `CIV` | Bờ Biển Ngà | Ivory Coast | `flags/4x3/ci.svg` |
| `CK` | `COK` | Quần đảo Cook | Cook Islands | `flags/4x3/ck.svg` |
| `CL` | `CHL` | Chile | Chile | `flags/4x3/cl.svg` |
| `CM` | `CMR` | Cameroon | Cameroon | `flags/4x3/cm.svg` |
| `CN` | `CHN` | Trung Quốc | China | `flags/4x3/cn.svg` |
| `CO` | `COL` | Colombia | Colombia | `flags/4x3/co.svg` |
| `CP` | `None` | None | None | `flags/4x3/cp.svg` |
| `CR` | `CRI` | Costa Rica | Costa Rica | `flags/4x3/cr.svg` |
| `CU` | `CUB` | Cuba | Cuba | `flags/4x3/cu.svg` |
| `CV` | `CPV` | Cabo Verde | Cabo Verde | `flags/4x3/cv.svg` |
| `CW` | `CUW` | Curaçao | Curaçao | `flags/4x3/cw.svg` |
| `CX` | `None` | None | None | `flags/4x3/cx.svg` |
| `CY` | `CYP` | Cộng hòa Síp | Cyprus | `flags/4x3/cy.svg` |
| `CZ` | `CZE` | Cộng hòa Séc | Czechia | `flags/4x3/cz.svg` |
| `DE` | `DEU` | Đức | Germany | `flags/4x3/de.svg` |
| `DG` | `None` | None | None | `flags/4x3/dg.svg` |
| `DJ` | `DJI` | Djibouti | Djibouti | `flags/4x3/dj.svg` |
| `DK` | `DNK` | Đan Mạch | Denmark | `flags/4x3/dk.svg` |
| `DM` | `DMA` | Dominica | Dominica | `flags/4x3/dm.svg` |
| `DO` | `DOM` | Cộng hòa Dominica | Dominican Republic | `flags/4x3/do.svg` |
| `DZ` | `DZA` | Algérie | Algeria | `flags/4x3/dz.svg` |
| `EAC` | `None` | None | None | `flags/4x3/eac.svg` |
| `EC` | `ECU` | Ecuador | Ecuador | `flags/4x3/ec.svg` |
| `EE` | `EST` | Estonia | Estonia | `flags/4x3/ee.svg` |
| `EG` | `EGY` | Ai Cập | Egypt | `flags/4x3/eg.svg` |
| `EH` | `SAH` | Tây Sahara | Western Sahara | `flags/4x3/eh.svg` |
| `ER` | `ERI` | Eritrea | Eritrea | `flags/4x3/er.svg` |
| `ES` | `ESP` | Tây Ban Nha | Spain | `flags/4x3/es.svg` |
| `ES-CT` | `None` | None | None | `flags/4x3/es-ct.svg` |
| `ES-GA` | `None` | None | None | `flags/4x3/es-ga.svg` |
| `ES-PV` | `None` | None | None | `flags/4x3/es-pv.svg` |
| `ET` | `ETH` | Ethiopia | Ethiopia | `flags/4x3/et.svg` |
| `EU` | `None` | None | None | `flags/4x3/eu.svg` |
| `FI` | `FIN` | Phần Lan | Finland | `flags/4x3/fi.svg` |
| `FJ` | `FJI` | Fiji | Fiji | `flags/4x3/fj.svg` |
| `FK` | `FLK` | Quần đảo Falkland | Falkland Islands | `flags/4x3/fk.svg` |
| `FM` | `FSM` | Micronesia | Federated States of Micronesia | `flags/4x3/fm.svg` |
| `FO` | `FRO` | Quần đảo Faroe | Faroe Islands | `flags/4x3/fo.svg` |
| `FR` | `CLP` | Clipperton | Clipperton Island | `flags/4x3/fr.svg` |
| `GA` | `GAB` | Gabon | Gabon | `flags/4x3/ga.svg` |
| `GB` | `GBR` | Vương quốc Liên hiệp Anh và Bắc Ireland | United Kingdom | `flags/4x3/gb.svg` |
| `GB-ENG` | `None` | None | None | `flags/4x3/gb-eng.svg` |
| `GB-NIR` | `None` | None | None | `flags/4x3/gb-nir.svg` |
| `GB-SCT` | `None` | None | None | `flags/4x3/gb-sct.svg` |
| `GB-WLS` | `None` | None | None | `flags/4x3/gb-wls.svg` |
| `GD` | `GRD` | Grenada | Grenada | `flags/4x3/gd.svg` |
| `GE` | `GEO` | Gruzia | Georgia | `flags/4x3/ge.svg` |
| `GF` | `None` | None | None | `flags/4x3/gf.svg` |
| `GG` | `GGY` | Guernsey | Guernsey | `flags/4x3/gg.svg` |
| `GH` | `GHA` | Ghana | Ghana | `flags/4x3/gh.svg` |
| `GI` | `GIB` | Gibraltar | Gibraltar | `flags/4x3/gi.svg` |
| `GL` | `GRL` | Greenland | Greenland | `flags/4x3/gl.svg` |
| `GM` | `GMB` | Gambia | Gambia | `flags/4x3/gm.svg` |
| `GN` | `GIN` | Guinée | Guinea | `flags/4x3/gn.svg` |
| `GP` | `None` | None | None | `flags/4x3/gp.svg` |
| `GQ` | `GNQ` | Guinea Xích Đạo | Equatorial Guinea | `flags/4x3/gq.svg` |
| `GR` | `GRC` | Hy Lạp | Greece | `flags/4x3/gr.svg` |
| `GS` | `SGS` | Nam Georgia và Quần đảo Nam Sandwich | South Georgia and the Islands | `flags/4x3/gs.svg` |
| `GT` | `GTM` | Guatemala | Guatemala | `flags/4x3/gt.svg` |
| `GU` | `GUM` | Guam | Guam | `flags/4x3/gu.svg` |
| `GW` | `GNB` | Guiné-Bissau | Guinea-Bissau | `flags/4x3/gw.svg` |
| `GY` | `GUY` | Guyana | Guyana | `flags/4x3/gy.svg` |
| `HK` | `HKG` | Hồng Kông | Hong Kong S.A.R. | `flags/4x3/hk.svg` |
| `HM` | `HMD` | Đảo Heard và quần đảo McDonald | Heard Island and McDonald Islands | `flags/4x3/hm.svg` |
| `HN` | `HND` | Honduras | Honduras | `flags/4x3/hn.svg` |
| `HR` | `HRV` | Croatia | Croatia | `flags/4x3/hr.svg` |
| `HT` | `HTI` | Haiti | Haiti | `flags/4x3/ht.svg` |
| `HU` | `HUN` | Hungary | Hungary | `flags/4x3/hu.svg` |
| `IC` | `None` | None | None | `flags/4x3/ic.svg` |
| `ID` | `IDN` | Indonesia | Indonesia | `flags/4x3/id.svg` |
| `IE` | `IRL` | Cộng hòa Ireland | Ireland | `flags/4x3/ie.svg` |
| `IL` | `ISR` | Israel | Israel | `flags/4x3/il.svg` |
| `IM` | `IMN` | Đảo Man | Isle of Man | `flags/4x3/im.svg` |
| `IN` | `IND` | Ấn Độ | India | `flags/4x3/in.svg` |
| `IO` | `IOT` | Lãnh thổ Ấn Độ Dương thuộc Anh | British Indian Ocean Territory | `flags/4x3/io.svg` |
| `IQ` | `IRQ` | Iraq | Iraq | `flags/4x3/iq.svg` |
| `IR` | `IRN` | Iran | Iran | `flags/4x3/ir.svg` |
| `IS` | `ISL` | Iceland | Iceland | `flags/4x3/is.svg` |
| `IT` | `ITA` | Ý | Italy | `flags/4x3/it.svg` |
| `JE` | `JEY` | Jersey | Jersey | `flags/4x3/je.svg` |
| `JM` | `JAM` | Jamaica | Jamaica | `flags/4x3/jm.svg` |
| `JO` | `JOR` | Jordan | Jordan | `flags/4x3/jo.svg` |
| `JP` | `JPN` | Nhật Bản | Japan | `flags/4x3/jp.svg` |
| `KE` | `KEN` | Kenya | Kenya | `flags/4x3/ke.svg` |
| `KG` | `KGZ` | Kyrgyzstan | Kyrgyzstan | `flags/4x3/kg.svg` |
| `KH` | `KHM` | Campuchia | Cambodia | `flags/4x3/kh.svg` |
| `KI` | `KIR` | Kiribati | Kiribati | `flags/4x3/ki.svg` |
| `KM` | `COM` | Comoros | Comoros | `flags/4x3/km.svg` |
| `KN` | `KNA` | Saint Kitts và Nevis | Saint Kitts and Nevis | `flags/4x3/kn.svg` |
| `KP` | `PRK` | Cộng hòa Dân chủ Nhân dân Triều Tiên | North Korea | `flags/4x3/kp.svg` |
| `KR` | `KOR` | Hàn Quốc | South Korea | `flags/4x3/kr.svg` |
| `KW` | `KWT` | Kuwait | Kuwait | `flags/4x3/kw.svg` |
| `KY` | `CYM` | Quần đảo Cayman | Cayman Islands | `flags/4x3/ky.svg` |
| `KZ` | `KAB` | Baikonur | Baykonur Cosmodrome | `flags/4x3/kz.svg` |
| `LA` | `LAO` | Lào | Laos | `flags/4x3/la.svg` |
| `LB` | `LBN` | Liban | Lebanon | `flags/4x3/lb.svg` |
| `LC` | `LCA` | Saint Lucia | Saint Lucia | `flags/4x3/lc.svg` |
| `LI` | `LIE` | Liechtenstein | Liechtenstein | `flags/4x3/li.svg` |
| `LK` | `LKA` | Sri Lanka | Sri Lanka | `flags/4x3/lk.svg` |
| `LR` | `LBR` | Liberia | Liberia | `flags/4x3/lr.svg` |
| `LS` | `LSO` | Lesotho | Lesotho | `flags/4x3/ls.svg` |
| `LT` | `LTU` | Litva | Lithuania | `flags/4x3/lt.svg` |
| `LU` | `LUX` | Luxembourg | Luxembourg | `flags/4x3/lu.svg` |
| `LV` | `LVA` | Latvia | Latvia | `flags/4x3/lv.svg` |
| `LY` | `LBY` | Libya | Libya | `flags/4x3/ly.svg` |
| `MA` | `MAR` | Maroc | Morocco | `flags/4x3/ma.svg` |
| `MC` | `MCO` | Monaco | Monaco | `flags/4x3/mc.svg` |
| `MD` | `MDA` | Moldova | Moldova | `flags/4x3/md.svg` |
| `ME` | `MNE` | Montenegro | Montenegro | `flags/4x3/me.svg` |
| `MF` | `MAF` | Saint-Martin | Saint Martin | `flags/4x3/mf.svg` |
| `MG` | `MDG` | Madagascar | Madagascar | `flags/4x3/mg.svg` |
| `MH` | `MHL` | Quần đảo Marshall | Marshall Islands | `flags/4x3/mh.svg` |
| `MK` | `MKD` | Bắc Macedonia | North Macedonia | `flags/4x3/mk.svg` |
| `ML` | `MLI` | Mali | Mali | `flags/4x3/ml.svg` |
| `MM` | `MMR` | Myanma | Myanmar | `flags/4x3/mm.svg` |
| `MN` | `MNG` | Mông Cổ | Mongolia | `flags/4x3/mn.svg` |
| `MO` | `MAC` | Ma Cao | Macao S.A.R | `flags/4x3/mo.svg` |
| `MP` | `MNP` | Quần đảo Bắc Mariana | Northern Mariana Islands | `flags/4x3/mp.svg` |
| `MQ` | `None` | None | None | `flags/4x3/mq.svg` |
| `MR` | `MRT` | Mauritanie | Mauritania | `flags/4x3/mr.svg` |
| `MS` | `MSR` | Montserrat | Montserrat | `flags/4x3/ms.svg` |
| `MT` | `MLT` | Malta | Malta | `flags/4x3/mt.svg` |
| `MU` | `MUS` | Mauritius | Mauritius | `flags/4x3/mu.svg` |
| `MV` | `MDV` | Maldives | Maldives | `flags/4x3/mv.svg` |
| `MW` | `MWI` | Malawi | Malawi | `flags/4x3/mw.svg` |
| `MX` | `MEX` | México | Mexico | `flags/4x3/mx.svg` |
| `MY` | `MYS` | Malaysia | Malaysia | `flags/4x3/my.svg` |
| `MZ` | `MOZ` | Mozambique | Mozambique | `flags/4x3/mz.svg` |
| `NA` | `NAM` | Namibia | Namibia | `flags/4x3/na.svg` |
| `NC` | `NCL` | Nouvelle-Calédonie | New Caledonia | `flags/4x3/nc.svg` |
| `NE` | `NER` | Niger | Niger | `flags/4x3/ne.svg` |
| `NF` | `NFK` | Đảo Norfolk | Norfolk Island | `flags/4x3/nf.svg` |
| `NG` | `NGA` | Nigeria | Nigeria | `flags/4x3/ng.svg` |
| `NI` | `NIC` | Nicaragua | Nicaragua | `flags/4x3/ni.svg` |
| `NL` | `NLD` | Hà Lan | Netherlands | `flags/4x3/nl.svg` |
| `NO` | `NOR` | Na Uy | Norway | `flags/4x3/no.svg` |
| `NP` | `NPL` | Nepal | Nepal | `flags/4x3/np.svg` |
| `NR` | `NRU` | Nauru | Nauru | `flags/4x3/nr.svg` |
| `NU` | `NIU` | Niue | Niue | `flags/4x3/nu.svg` |
| `NZ` | `NZL` | New Zealand | New Zealand | `flags/4x3/nz.svg` |
| `OM` | `OMN` | Oman | Oman | `flags/4x3/om.svg` |
| `PA` | `PAN` | Panama | Panama | `flags/4x3/pa.svg` |
| `PC` | `None` | None | None | `flags/4x3/pc.svg` |
| `PE` | `PER` | Peru | Peru | `flags/4x3/pe.svg` |
| `PF` | `PYF` | Polynésie thuộc Pháp | French Polynesia | `flags/4x3/pf.svg` |
| `PG` | `PNG` | Papua New Guinea | Papua New Guinea | `flags/4x3/pg.svg` |
| `PH` | `PHL` | Philippines | Philippines | `flags/4x3/ph.svg` |
| `PK` | `PAK` | Pakistan | Pakistan | `flags/4x3/pk.svg` |
| `PL` | `POL` | Ba Lan | Poland | `flags/4x3/pl.svg` |
| `PM` | `SPM` | Saint-Pierre và Miquelon | Saint Pierre and Miquelon | `flags/4x3/pm.svg` |
| `PN` | `PCN` | Quần đảo Pitcairn | Pitcairn Islands | `flags/4x3/pn.svg` |
| `PR` | `PRI` | Puerto Rico | Puerto Rico | `flags/4x3/pr.svg` |
| `PS` | `PSX` | Palestine | Palestine | `flags/4x3/ps.svg` |
| `PT` | `PRT` | Bồ Đào Nha | Portugal | `flags/4x3/pt.svg` |
| `PW` | `PLW` | Palau | Palau | `flags/4x3/pw.svg` |
| `PY` | `PRY` | Paraguay | Paraguay | `flags/4x3/py.svg` |
| `QA` | `QAT` | Qatar | Qatar | `flags/4x3/qa.svg` |
| `RE` | `None` | None | None | `flags/4x3/re.svg` |
| `RO` | `ROU` | Romania | Romania | `flags/4x3/ro.svg` |
| `RS` | `SRB` | Serbia | Republic of Serbia | `flags/4x3/rs.svg` |
| `RU` | `RUS` | Nga | Russia | `flags/4x3/ru.svg` |
| `RW` | `RWA` | Rwanda | Rwanda | `flags/4x3/rw.svg` |
| `SA` | `SAU` | Ả Rập Saudi | Saudi Arabia | `flags/4x3/sa.svg` |
| `SB` | `SLB` | Quần đảo Solomon | Solomon Islands | `flags/4x3/sb.svg` |
| `SC` | `SYC` | Seychelles | Seychelles | `flags/4x3/sc.svg` |
| `SD` | `SDN` | Sudan | Sudan | `flags/4x3/sd.svg` |
| `SE` | `SWE` | Thụy Điển | Sweden | `flags/4x3/se.svg` |
| `SG` | `SGP` | Singapore | Singapore | `flags/4x3/sg.svg` |
| `SH` | `SHN` | Saint Helena | Saint Helena | `flags/4x3/sh.svg` |
| `SH-AC` | `None` | None | None | `flags/4x3/sh-ac.svg` |
| `SH-HL` | `None` | None | None | `flags/4x3/sh-hl.svg` |
| `SH-TA` | `None` | None | None | `flags/4x3/sh-ta.svg` |
| `SI` | `SVN` | Slovenia | Slovenia | `flags/4x3/si.svg` |
| `SJ` | `None` | None | None | `flags/4x3/sj.svg` |
| `SK` | `SVK` | Slovakia | Slovakia | `flags/4x3/sk.svg` |
| `SL` | `SLE` | Sierra Leone | Sierra Leone | `flags/4x3/sl.svg` |
| `SM` | `SMR` | San Marino | San Marino | `flags/4x3/sm.svg` |
| `SN` | `SEN` | Sénégal | Senegal | `flags/4x3/sn.svg` |
| `SO` | `SOM` | Somalia | Somalia | `flags/4x3/so.svg` |
| `SR` | `SUR` | Suriname | Suriname | `flags/4x3/sr.svg` |
| `SS` | `SDS` | Nam Sudan | South Sudan | `flags/4x3/ss.svg` |
| `ST` | `STP` | São Tomé và Príncipe | São Tomé and Principe | `flags/4x3/st.svg` |
| `SV` | `SLV` | El Salvador | El Salvador | `flags/4x3/sv.svg` |
| `SX` | `SXM` | Sint Maarten | Sint Maarten | `flags/4x3/sx.svg` |
| `SY` | `SYR` | Syria | Syria | `flags/4x3/sy.svg` |
| `SZ` | `SWZ` | Eswatini | eSwatini | `flags/4x3/sz.svg` |
| `TC` | `TCA` | Quần đảo Turks và Caicos | Turks and Caicos Islands | `flags/4x3/tc.svg` |
| `TD` | `TCD` | Tchad | Chad | `flags/4x3/td.svg` |
| `TF` | `ATF` | Vùng đất phía Nam và châu Nam Cực thuộc Pháp | French Southern and Antarctic Lands | `flags/4x3/tf.svg` |
| `TG` | `TGO` | Togo | Togo | `flags/4x3/tg.svg` |
| `TH` | `THA` | Thái Lan | Thailand | `flags/4x3/th.svg` |
| `TJ` | `TJK` | Tajikistan | Tajikistan | `flags/4x3/tj.svg` |
| `TK` | `None` | None | None | `flags/4x3/tk.svg` |
| `TL` | `TLS` | Đông Timor | East Timor | `flags/4x3/tl.svg` |
| `TM` | `TKM` | Turkmenistan | Turkmenistan | `flags/4x3/tm.svg` |
| `TN` | `TUN` | Tuy-ni-di | Tunisia | `flags/4x3/tn.svg` |
| `TO` | `TON` | Tonga | Tonga | `flags/4x3/to.svg` |
| `TR` | `TUR` | Thổ Nhĩ Kỳ | Turkey | `flags/4x3/tr.svg` |
| `TT` | `TTO` | Trinidad và Tobago | Trinidad and Tobago | `flags/4x3/tt.svg` |
| `TV` | `TUV` | Tuvalu | Tuvalu | `flags/4x3/tv.svg` |
| `TW` | `TWN` | Đài Loan | Taiwan | `flags/4x3/tw.svg` |
| `TZ` | `TZA` | Tanzania | United Republic of Tanzania | `flags/4x3/tz.svg` |
| `UA` | `UKR` | Ukraina | Ukraine | `flags/4x3/ua.svg` |
| `UG` | `UGA` | Uganda | Uganda | `flags/4x3/ug.svg` |
| `UM` | `UMI` | Các tiểu đảo xa của Hoa Kỳ | United States Minor Outlying Islands | `flags/4x3/um.svg` |
| `UN` | `None` | None | None | `flags/4x3/un.svg` |
| `US` | `USA` | Hoa Kỳ | United States of America | `flags/4x3/us.svg` |
| `UY` | `URY` | Uruguay | Uruguay | `flags/4x3/uy.svg` |
| `UZ` | `UZB` | Uzbekistan | Uzbekistan | `flags/4x3/uz.svg` |
| `VA` | `VAT` | Thành Vatican | Vatican | `flags/4x3/va.svg` |
| `VC` | `VCT` | Saint Vincent và Grenadines | Saint Vincent and the Grenadines | `flags/4x3/vc.svg` |
| `VE` | `VEN` | Venezuela | Venezuela | `flags/4x3/ve.svg` |
| `VG` | `VGB` | Quần đảo Virgin thuộc Anh | British Virgin Islands | `flags/4x3/vg.svg` |
| `VI` | `VIR` | Quần đảo Virgin thuộc Mỹ | United States Virgin Islands | `flags/4x3/vi.svg` |
| `VN` | `VNM` | Việt Nam | Vietnam | `flags/4x3/vn.svg` |
| `VU` | `VUT` | Vanuatu | Vanuatu | `flags/4x3/vu.svg` |
| `WF` | `WLF` | Wallis và Futuna | Wallis and Futuna | `flags/4x3/wf.svg` |
| `WS` | `WSM` | Samoa | Samoa | `flags/4x3/ws.svg` |
| `XK` | `KOS` | Kosovo | Kosovo | `flags/4x3/xk.svg` |
| `XX` | `None` | None | None | `flags/4x3/xx.svg` |
| `YE` | `YEM` | Yemen | Yemen | `flags/4x3/ye.svg` |
| `YT` | `None` | None | None | `flags/4x3/yt.svg` |
| `ZA` | `ZAF` | Cộng hòa Nam Phi | South Africa | `flags/4x3/za.svg` |
| `ZM` | `ZMB` | Zambia | Zambia | `flags/4x3/zm.svg` |
| `ZW` | `ZWE` | Zimbabwe | Zimbabwe | `flags/4x3/zw.svg` |

## 9. Thống Kê 1,739 Meme Hình/GIF Tiếng Việt (`assets/memes_visual/catalog.json`)

> Danh sách chi tiết nằm đầy đủ trong `docs/ALL_LABELED_ASSETS_FULL_DUMP.csv`.

| Chuyên mục (`category`) | Số lượng file | Ví dụ tiêu biểu |
|---|---|---|
| `comedy` | 1353 | Vỗ trán; Vàng Đen Tony Lương Gia Huy Ai ủng hộ ai phản đối; Leonardo giành giải thưởng |
| `animal` | 200 | Sự trỗi dậy của hành tinh khỉ; Chiếc mũ đi mưa đột phá tai thỏ "Gee Kawa" của Usagi dễ thương; Thùng đập chim cánh cụt |
| `happy` | 62 | Cô bé vui vẻ giơ ngón tay cái lên; Chúc mừng sinh nhật; Không thích chó |
| `sad` | 27 | Mương chó buồn; Phóng viên, trẻ em, phỏng vấn, khóc; Người da đen khóc |
| `laugh` | 26 | Cười bên trái; người da đen cười; Cuối cùng tôi đã xem được Sanxiao |
| `impact` | 22 | đánh đập; Shiba Inu đập vỡ bát; nổ tung |
| `surprise` | 14 | thật kinh ngạc; Chúa tể các vì sao WOW; Ôi trời ơi |
| `music` | 14 | Sống lâu; Chó nhảy múa; Chán quá! Tôi muốn thấy những dòng sông máu |
| `dramatic` | 12 | Sự nguy hiểm; Quý tộc khinh thường; so sánh nghiêm trọng |
| `sfx` | 7 | Kính râm/kính râm Thug Life; kính râm; kính râm |
| `scared` | 2 | Mèo sợ hãi; Robot theo dõi loli run rẩy |
