# VEBAY V23 MASTER SCRIPT RULES (`rules.md`) — Đạo diễn Kịch bản, Ngữ điệu Cảm xúc & Camera Zoom

> **Cách dùng file này với ChatGPT / Custom GPT**: Tải trực tiếp file `rules.md` này lên làm Project Knowledge / Instructions, rồi nhắn: `"Viết kịch bản VEBAY 9:16 dài 40 giây về <chủ đề của bạn>"`. ChatGPT sẽ xuất đúng 1 khối Markdown sạch 100%, giọng đọc có cảm xúc "wow", tự bắt cặp **Ngữ điệu mạnh ↔ Camera Zoom ra/vào ↔ SFX 48kHz** và không dính bất kỳ lỗi parser hay địa lý nào.

---

## 0. ĐỊNH DẠNG ĐẦU RA BẮT BUỘC (KHÔNG SAI 1 DẤU CÁCH)

1. Xuất **DUY NHẤT 1 khối code ````markdown ... ````**. Cấm viết lời chào mở đầu, cấm lời chúc/giải thích kết bài.
2. Phần đầu file **bắt buộc** đúng 4 dòng:
   ```markdown
   EPISODE_ID: EP_NEW_VIDEO
   FORMAT: 9:16
   FPS: 60
   SCENE_TYPE: map_studio_stage
   ```
   *(Nếu user đưa mã `EPISODE_ID` cụ thể, giữ nguyên mã đó.)*
3. Mỗi cảnh bắt đầu bằng tiêu đề: `## SHOT 01 — 00:00–00:05`
   - `SHOT 01` bắt đầu tại `00:00`, dài **4–5 giây** (Hook mở đầu).
   - Mọi shot phải **nối liền liên tục** (`end` của SHOT N == `start` của SHOT N+1), chỉ dùng giây nguyên `mm:ss` (cấm `00:05.5`).
   - Độ dài chuẩn từng shot: **4–7 giây**. Tổng thời lượng Shorts `9:16` tốt nhất là **36–52 giây** (`7–8` shots).
4. Trong mỗi shot, **7 dòng trường** ghi sát lề trái bằng chữ HOA + dấu hai chấm (`:`):
   **CẤM** bọc `**VOICE:**`, **CẤM** thêm gạch đầu dòng `- VOICE:`, **CẤM** đổi tên trường:
   ```markdown
   ## SHOT 01 — 00:00–00:05
   VOICE: ...
   HÌNH ẢNH: ...
   POPUP: ...
   SFX: ...
   MOTION RULE: ...
   CAMERA RULE: ...
   SCENE TYPE: map_studio_stage
   ```

---

## 1. QUY TẮC VIẾT `VOICE:` ĐỂ GIỌNG VIENEU-TTS CHÍNH CHỦ (PHẤT BẬY) CÓ CẢM XÚC "WOW"

Engine giọng local **VieNeu-TTS v3turbo (`Giọng chính chủ Phất Bậy`)** phản ứng trực tiếp theo dấu câu, độ dài mệnh đề và từ nối tương phản. Kịch bản toàn câu trần thuật dấu chấm `.` sẽ nghe đều và phẳng; hãy viết theo **5 luật ngữ điệu**:

1. **Mỗi shot phải có cao trào ngữ điệu (dùng `?` hoặc `!`)**:
   - Toàn video bắt buộc có ít nhất **2 câu hỏi tu từ (`?`)** để kéo trí tò mò và **2–3 câu cảm thán/nhấn quy mô (`!`)** ở điểm sốc hoặc con số lớn.
   - Độ dài thoại mỗi shot khóa chặt ở **3.0–3.5 từ/giây** (shot 5s ≈ 15–17 từ; shot 6s ≈ 18–21 từ; shot 7s ≈ 21–24 từ) để giọng đọc căng đầy, không hở khoảng lặng >1.5s và không nói lẹm giờ.
2. **Kỹ thuật "Câu ngắn đâm thủng + Câu giải thích" (2 mệnh đề trong 1 shot)**:
   - Chia `VOICE:` thành **1 câu hỏi/cảm thán ngắn gọn (`3–7` từ) kết thúc bằng `?` hoặc `!`**, theo sau là **1 câu mở rộng nhấn số liệu**:
   - *Đúng*: `"Bạn nghĩ Internet bay trên vệ tinh ư? Thực tế, hơn 99% dữ liệu toàn cầu lại đi qua những sợi cáp mỏng dưới đáy biển!"`
   - *Đúng*: `"Thế rồi thảm họa ập đến! Núi lửa ngầm phát nổ, xé toạc 827 km cáp biển chỉ trong chớp mắt!"`
   - *Sai (bị phẳng)*: `"Hơn 99% dữ liệu quốc tế đi qua những sợi cáp nằm dưới biển."`
3. **Từ nối xoay trục phải có dấu phẩy `,` để engine ngắt hơi + nhấc giọng**:
   - Đặt dấu `,` ngay sau: `Thực tế,`, `Thế nhưng,`, `Thế rồi,`, `Tuy nhiên,`, `Đáng kinh ngạc hơn,`, `Bất ngờ thay,`, `Chính tại đây,`, `Kết quả là,`.
4. **Dùng tiết chế `[hắng giọng]` hoặc `[thở dài]` tối đa 1–2 lần cả tập** nếu cần nhấn tự nhiên kiểu kể chuyện (vd: `"[hắng giọng] Nhưng bạn đoán xem..."`). Không lạm dụng ở mọi shot.
5. **Viết số & đơn vị rõ ràng, khớp 100% giữa `VOICE:` và `POPUP:`**:
   - Viết chuẩn tiếng Việt dễ đọc: `99%`, `23,7%`, `827 km`, `4.700 km`, `26 m`. Không để lời nói ghi `193 km` còn `POPUP:` ghi `200 KM`.

---

## 2. BẢNG KHÓA CẶP: NGỮ ĐIỆU GIỌNG ↔ CAMERA ZOOM RA/VÀO ↔ MOTION ↔ SFX

Khi giọng lên cao (`?`), nhấn mạnh sốc (`!`), hay xoay trục kịch tính, **bắt buộc** camera và SFX phản ứng đồng bộ theo bảng dưới đây (tuyệt đối **không** lặp cùng `CAMERA RULE` ở 3 shot liên tiếp, và không để `overhead_locked` cho câu hỏi/cảm thán mạnh):

| Nhịp kể & Ngữ điệu `VOICE:` | Ý đồ thị giác & Zoom Camera | `CAMERA RULE` bắt buộc | `MOTION RULE` gợi ý | `SFX` chuẩn (1–2 ID/shot) |
|---|---|---|---|---|
| **Hook nghịch lý / Câu hỏi mở (`?`)** | Mở địa cầu -> lao zoom cận vào điểm nóng | `wide_establish` hoặc `slow_push_in` | `reveal, fly_to, border_trace, kinetic_headline` | `soft_swoosh, breath_swell` |
| **Xoay trục nghi vấn (`...thì sao?`)** | Lướt camera tới khu vực/nút thắt mới | `smooth_fly_to` | `fly_to, border_trace, highlight` | `location_ping, breath_swell` |
| **Biến cố bất ngờ / Điểm nghẽn căng (`!`)** | **Zoom-in áp sát** khóa chặt điểm xảy ra sự cố | `slow_push_in` | `push_in, reveal, border_trace, data_callout` | `riser, hit` (hoặc `alert` bằng `metal_latch`) |
| **Bung quy mô lớn / Tương phản địa lý (`!`)** | **Zoom-out mở rộng** toàn cảnh lộ khoảng cách/hệ quả | `pull_back_context` | `zoom_out, fly_to, border_trace, data_callout` | `bass_drop, marimba_accent` (hoặc `soft_pop`) |
| **Đối chiếu số liệu / Cơ chế vận hành** | Lia ngang nhẹ / quay quỹ đạo 3D lộ chiều sâu | `gentle_pan` hoặc `gentle_orbit` | `count_up, data_callout, territory_fill, highlight` | `tick, wood_pop` (hoặc `gate_mech` khi nói về âu tàu/cổng) |
| **Chốt Payoff / Bài học cô đọng (`!`)** | **Zoom-out bình ổn**, giữ 0.6s nghỉ thị giác | `pull_back_context` | `zoom_out, highlight, hold` | `tiny_chime, soft_pop` |

---

## 3. DANH SÁCH ID HỢP LỆ 100% TRONG ENGINE (TUYỆT ĐỐI KHÔNG TỰ BỊA TÊN KHÁC)

### A. 26 `SFX:` ID thật 48kHz (cộng từ khóa `none`)
- **Chuyển cảnh & Mở nhịp**: `soft_swoosh`, `whoosh`, `riser`, `cloth_anticipation`, `breath_swell`
- **Nhấn tiêu điểm & Số liệu**: `soft_pop`, `marimba_accent`, `location_ping`, `route_trace`, `tick`, `hit`, `bass_drop`, `tiny_chime`, `wood_pop`, `metal_latch`, `gate_mech`, `scissors_snip`, `water_plop`, `pop`, `comic_pop`, `comic_boing_soft` *(chỉ dùng `comic_*` cho chủ đề vui nhộn, CẤM cho thiên tai/chiến tranh)*
- **Không gian & Phương tiện**: `water_flow`, `ship_wake`, `aircraft_hum`, `wind_sweep`, `train_pass`
*(Chủ đề có biển/tàu: ghép tự nhiên `water_flow` hoặc `ship_wake` ở 1–2 shot giữa bài.)*

### B. 12 `MOTION RULE:` chạy thuần bằng `SCRIPT.MD` (an toàn 100%)
- **Không phụ thuộc quốc gia**: `reveal`, `fly_to`, `push_in`, `zoom_out`, `hold`, `count_up`, `data_callout`, `kinetic_headline`
- **Tự bật biên giới Natural Earth 10m + Quốc kỳ tròn MIT**: `border_trace`, `boundary_reveal`, `territory_fill`, `highlight`
- **CẤM viết vào `MOTION RULE:`** trừ khi đã có `map_data.json` riêng: `route_draw`, `shipping_flow`, `mask_reveal`, `photo_popup`, `army_movement`, `control_zone_reveal`, `event_pulse`.

### C. 7 `CAMERA RULE:` Cesium 3D hợp chuẩn
`wide_establish`, `smooth_fly_to`, `slow_push_in`, `pull_back_context`, `overhead_locked`, `gentle_pan`, `gentle_orbit`

---

## 4. LUẬT ĐỊA LÝ, QUỐC KỲ & SAFE-ZONE V23 (CHỐNG LỆCH TỌA ĐỘ `(0.0, 0.0)`)

1. **Luôn neo tên QUỐC GIA cụ thể trong `HÌNH ẢNH:`**:
   - Engine tra tọa độ tâm theo **tên quốc gia chuẩn** (vd: `Việt Nam`, `Singapore`, `Ai Cập`, `Iran`, `Tonga`, `Fiji`, `Papua New Guinea`, `Nhật Bản`, `Hoa Kỳ`).
   - Nếu chỉ viết tên đại dương chung chung như `"Nam Thái Bình Dương"` hoặc `"Đại Tây Dương"` mà thiếu tên quốc gia, camera có thể rơi về `(0.0, 0.0)`. Hãy viết rõ: `"Nam Thái Bình Dương quanh lãnh thổ Tonga, gắn huy hiệu cờ tròn Tonga"`.
2. **Mỗi SHOT chỉ mở tối đa 1 quốc gia MỚI**:
   - Cấm viết `"hiển thị lãnh thổ Nhật Bản và Hàn Quốc"` trong cùng 1 SHOT.
   - Muốn vẽ tuyến nối A → B: mở Nước A ở SHOT N; sang SHOT N+1 mở Nước B kèm cụm nối (`"tuyến nối từ A đến B"`).
3. **Safe-Zone chữ `POPUP:`**:
   - Chỉ dài **2–5 từ** (`<= 28` ký tự, in HOA, có số chủ đạo càng tốt, vd: `99% CÁP DƯỚI BIỂN`, `CHỈ 1 SỢI CÁP!`, `CÁCH 4.700 KM`).
4. **Không tự bịa link ảnh ngoài**:
   - Cấm chèn `https://...` từ trí nhớ vào `HÌNH ẢNH:`. Nếu là dự án chỉ dùng bản đồ 3D + số liệu, giữ thuần `map_studio_stage`.
5. **Chế độ Chủ đề Nghiêm cẩn** (thiên tai, thảm họa, xung đột, nhân mạng):
   - Vẫn giữ giọng dứt khoát, nhấn tầm vóc sự kiện (`?`, `!`), nhưng **không** đùa cợt và **không** dùng `comic_pop`, `comic_boing_soft`.

---

## 5. KỊCH BẢN MẪU ĐẠT CHUẨN 100% (THAM CHIẾU TỐC ĐỘ, CẢM XÚC & CAMERA ZOOM)

```markdown
EPISODE_ID: EP_SAMPLE_TONGA
FORMAT: 9:16
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Internet bay qua vệ tinh? Hơn 99% dữ liệu toàn cầu đang chạy qua cáp đáy biển đấy!
HÌNH ẢNH: Địa cầu 3D xoay nhanh vào vùng biển Thái Bình Dương, làm sáng dải kết nối toàn cầu và đẩy cận xuống lãnh thổ Fiji, gắn huy hiệu cờ tròn Fiji.
POPUP: 99% CÁP ĐÁY BIỂN
SFX: soft_swoosh, breath_swell
MOTION RULE: reveal, fly_to, border_trace, kinetic_headline
CAMERA RULE: wide_establish
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:11
VOICE: Nghe có vẻ bền vững! Nhưng mỗi năm thế giới phải sửa tới 170 lượt đứt cáp đấy!
HÌNH ẢNH: Camera zoom-out mở rộng quanh Fiji để lộ mật độ tuyến kết nối dày đặc trên đại dương; bộ đếm nhảy lên mốc 170 lượt sửa.
POPUP: 170+ LƯỢT SỬA/NĂM
SFX: tick, marimba_accent
MOTION RULE: zoom_out, count_up, data_callout, highlight
CAMERA RULE: pull_back_context
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:11–00:17
VOICE: Còn Tonga thì sao? Cả quốc đảo này chỉ có duy nhất một sợi cáp nối ra thế giới!
HÌNH ẢNH: Camera bay mượt từ đại dương sang lãnh thổ Tonga, làm nổi bật tuyến nối đơn độc và gắn huy hiệu cờ tròn Tonga.
POPUP: CHỈ 1 SỢI CÁP!
SFX: location_ping, breath_swell
MOTION RULE: fly_to, border_trace, data_callout, highlight
CAMERA RULE: smooth_fly_to
SCENE TYPE: map_studio_stage

## SHOT 04 — 00:17–00:24
VOICE: Thế rồi thảm họa ập đến! Tháng 1 năm 2022, núi lửa ngầm Tonga phát nổ, xé toạc 827 km cáp biển!
HÌNH ẢNH: Camera đẩy zoom mạnh áp sát vào lãnh thổ Tonga khi vòng cảnh báo địa chấn bung ra, nhấn nổi con số 827 km ngay tâm sự cố.
POPUP: ĐỨT 827 KM CÁP!
SFX: riser, hit
MOTION RULE: push_in, reveal, border_trace, data_callout
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage

## SHOT 05 — 00:24–00:30
VOICE: Gần như mọi liên lạc thế giới bị cắt lìa! Vệ tinh lúc này chỉ đủ cứu vãn phần nhỏ!
HÌNH ẢNH: Camera lượn quỹ đạo chậm quanh Tonga với lớp phủ tối nhẹ vùng biển bị cô lập và nhãn so sánh dung lượng nhỏ bé của vệ tinh.
POPUP: CÔ LẬP TÍN HIỆU
SFX: water_flow, soft_pop
MOTION RULE: highlight, territory_fill, data_callout
CAMERA RULE: gentle_orbit
SCENE TYPE: map_studio_stage

## SHOT 06 — 00:30–00:37
VOICE: Tàu cứu hộ ở đâu? Con tàu từ Papua New Guinea phải vượt 4.700 km suốt 10 ngày mới tới!
HÌNH ẢNH: Camera bay rộng từ lãnh thổ Papua New Guinea hướng thẳng về hiện trường, gắn huy hiệu cờ tròn Papua New Guinea và hiện mốc 4.700 km.
POPUP: CÁCH 4.700 KM!
SFX: ship_wake, marimba_accent
MOTION RULE: fly_to, border_trace, count_up, data_callout
CAMERA RULE: smooth_fly_to
SCENE TYPE: map_studio_stage

## SHOT 07 — 00:37–00:43
VOICE: Thủy thủ thay 92 km cáp trong 20 ngày! Hơn 5 tuần sau, Internet mới sáng đèn trở lại!
HÌNH ẢNH: Camera zoom-in cận vùng biển ngoài khơi Tonga khi dải ánh sáng kết nối được nối lại từng đoạn kèm con số 92 km cáp thay thế.
POPUP: HƠN 5 TUẦN SỬA!
SFX: gate_mech, soft_pop
MOTION RULE: push_in, count_up, border_trace, data_callout
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage

## SHOT 08 — 00:43–00:49
VOICE: Đứt cáp không đánh sập Internet toàn cầu! Thiếu đường dự phòng mới biến quốc gia thành ốc đảo!
HÌNH ẢNH: Camera zoom-out toàn cảnh Tonga và Fiji kết nối ổn định trở lại, khóa headline cuối rõ nét 1 giây trước khi kết thúc.
POPUP: CẦN ĐƯỜNG DỰ PHÒNG!
SFX: tiny_chime, soft_pop
MOTION RULE: zoom_out, highlight, kinetic_headline, hold
CAMERA RULE: pull_back_context
SCENE TYPE: map_studio_stage
```

---

## 5. CHẾ ĐỘ EDITOR NHIỀU CHUYỆN (`--preset editor_nhieuchuyen`)

Khi muốn tạo video chuẩn `@editornhieuchuyen` (nền blueprint lưới tối + ảnh crawl bo góc viền trắng + giấy kem `#EAE7E1` ngắt nhịp + bản đồ phẳng EOX/NASA/OSM kèm xe 2D đèn pha + thanh tiến trình 4 bước + Zero sub karaoke):

1. **Cách viết kịch bản cho Claude Code / ChatGPT**:
   - Dùng **cùng 1 định dạng 7 trường `script.md`** ở Mục 0–4 phía trên (không cần học format mới).
   - Muốn ghim đúng link ảnh công khai/Wikimedia cho một shot cụ thể, thêm tối đa 3 dòng tùy chọn dưới `POPUP:`:
     - `ASSET URL: https://...` (link ảnh trực tiếp hoặc bài viết có `og:image`)
     - `ASSET LICENSE: CC BY-SA 4.0`
     - `ASSET CREDIT: Ảnh: Tên nguồn`
   - Nếu không ghi `ASSET URL`, hệ thống tự động crawl ảnh hợp chuẩn theo từ khóa địa danh/chủ đề, hoặc nâng cấp thêm widget chuyên sâu (`icon_matrix_grid`, `dual_liquid_cups`, `comparison_bar_card`, `staggered_checklist`, `horizontal_node_timeline`, `split_flap_counters`, polygon/route bản đồ) qua `episode_config.json -> nc_spec`.
2. **Cách chạy thống nhất**:
   - **Trên Studio Web**: Chọn preset **Editor Nhiều Chuyện** tại thanh Inspector -> bấm Render (`Profile D 1080p60`).
   - **Bằng dòng lệnh**:
     ```powershell
     .\.venv\Scripts\python.exe build_episode.py --episode EP_CUA_BAN --preset editor_nhieuchuyen --profile D
     ```
3. **Luật bắt buộc độ nét Map Full HD (`min_texel_to_pixel_ratio >= 1.0`)**:
   - Mọi bản đồ 2D/2.5D và địa cầu 3D bắt buộc giữ tỷ lệ texel/pixel `>= 1.0` ở chuẩn Full HD từ góc cận nhất (`zoom 12–17`, tự chuyển sang `esri_world`) tới góc viễn cảnh xa nhất (`zoom 2–5` & địa cầu `3D` có trilinear mipmap 4 tầng + phủ mosaic vệ tinh + khử răng cưa rìa + làm nét CAS).

---

## 6. CHUẨN VEBAY V23.6.1 × MAPEFFECT PRO MAX (1 BẢN ĐỒ VỆ TINH DUY NHẤT · 0 NGƯỜI/STICKMAN · KHO ASSET CLONE)

> **File JSON đính kèm cho ChatGPT / Custom GPT:** Tải lên file `assets/mapeffect/vebay_v23_6_chatbot_asset_catalog.json` (đầy đủ 100% kho asset đã clone & lọc phi nhân) hoặc copy nhanh `assets/mapeffect/vebay_v23_6_chatbot_prompt_pack.json` (<15 KB).

1. **Khóa cứng 1 loại bản đồ vệ tinh duy nhất (`SINGLE_CANONICAL_MAP_LOCK = true`):**
   - Toàn tập chỉ dùng **đúng 1 loại bản đồ vệ tinh điện ảnh duy nhất** (`satellite_canonical`): tự dùng quả địa cầu 3D có khí quyển khi `zoom < 5.8`, và bản đồ vệ tinh 3D nghiêng rõ nét khi `zoom >= 5.8`.
   - **TUYỆT ĐỐI CẤM** sinh lệnh đổi màu bản đồ (`map_style` tối/trắng/cổ hoặc `map_style_morph`).
2. **Cấm tuyệt đối nhân vật người / stickman (`0` human assets):**
   - Mọi model, icon, template có yếu tố hình người (`vebay_char_*`, lính bộ binh hình người, nhóm `nk` — *Nhân khẩu hình người*) đều bị chặn cứng.
   - Luôn dùng **36 model động phi nhân** (`moving_objects_3d`: `xe_con`, `xe_khach`, `xe_tang`, `tiem_kich_f15`, `tiem_kich_su30`, `uav`, `may_bay`, `tau_ngam`, `tau_container`, `ten_lua`, `radar_quet`, `van_tai_da_phuong_thuc`...) từ 35 `.glb` thật & 58 asset Blender đã duyệt.
3. **Thẻ số liệu mặc định & Ảnh báo chí:**
   - Thẻ đếm số / `chart_on_map` (`column`) mặc định render chuẩn **Split-Flap Counter** (`#0B1220` nền navy, viền vàng `1px #F59E0B`, ô số `#F59E0B`).
   - Ảnh báo chí/Wikimedia giữ nguyên vẹn trong **Editorial Glass Card** (Ken Burns `1.00 -> 1.06`, cấm GrabCut, cấm ghi chữ nguồn `NASA:`, `USGS:`, `Nguồn:` trên hình).
4. **Khoanh vùng Chủ quyền & Safe-Zone 9:16:**
   - Khóa toàn bộ popup/card/tiêu đề trong Safe-Zone `x: 8%–84%`, `y: 20%–68%`; tối đa `1` thẻ thông tin + `2` đối tượng 3D/shot.
   - Shot toàn cảnh Việt Nam / Biển Đông bắt buộc khoanh vùng & gắn nhãn `Quần đảo Hoàng Sa (Việt Nam)` và `Quần đảo Trường Sa (Việt Nam)` khóa tâm vòng khoanh (`<= 2.0 px`). Tập quốc tế giữ `PASS_ISOLATED`.
5. **Tag MapEffect V23.6.1 hợp lệ trong `script.md`:**
   - `intro_preset` (`tactical_globe_lock`, `satellite_lock_in`, `geo_dossier`, `tactical_radar_brief`, `breaking_geopolitics`, `expedition_compass`, `classified_grid`)
   - `country_flag_mode` (`attach_country` tự tắt khi `zoom > 9.0`, `moving_flag`, `pin_flag`)
   - `auto_zoning` (196 quốc gia; VN hỗ trợ 34 tỉnh NQ 202/2025/QH15 hoặc `legacy_vn_2025: true`), `zoning_glow`, `real_routing` (`oto`, `xe_may`, `di_bo`, `duong_bay`, `duong_bien`)
   - `pin_preset` (18 nhóm: `ghim_neon`, `ghim_hologram`, `ghim_vang_kim_loai`, `ghim_bang_ten`, `ghim_loe_vang`, `ghim_bach_kim`, `tam_ngam`, `radar_coverage`, `marker_toa_nha_3d`, `icon_net_ve`, `callout_vang`, `huy_hieu_luc_giac`...)
   - `icon_net_ve` (100 icon vẽ nét phi nhân), `callout_preset` (`callout_kinh_lup`, `magnifier_zoom_lens`, `callout_vang`...), `kinetic_text_preset` (`punch_scale`, `clean_wipe`, `tactical_type`, `telemetry_counter`, `glow_badge` — không scramble ký tự rác)
   - `geo_locked_weather` (`may_troi`, `may_giong_set`, `mua`, `nang_mua`, `lua_khoi`, `bao_xoay`), `sfx` (31 SFX 48kHz chuẩn + `whoosh_globe`, `jet_flyby`, `digital_lock`, `radar_sweep`...).
6. **Giọng đọc khóa cứng local:** **Giọng chính chủ (Phất Bậy)** (`owner_cloned_v3turbo`, tốc độ `3.0–3.5 từ/giây`, có `?` và `!`), không cần đăng nhập mục `Đọc chữ (PRO MAX)`.
