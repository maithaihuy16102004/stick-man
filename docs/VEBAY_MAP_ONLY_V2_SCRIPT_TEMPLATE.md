# VEBAY MAP-ONLY V2 — MASTER SCRIPT TEMPLATE

> **BẢN MẪU CHUẨN DUY NHẤT** dùng cho mọi kịch bản VEBAY MAP-ONLY V2.  
> Thay toàn bộ nội dung trong `[DẤU NGOẶC VUÔNG]`. Giữ nguyên 10 mục và thứ tự. Xóa các dòng hướng dẫn sau khi điền, nhưng không xóa các trường parser bắt buộc.

---

## CÁCH DÙNG TEMPLATE

1. Chọn một chủ đề mới, không mặc định là chiến tranh hay lịch sử. Ưu tiên câu hỏi giả định tương lai có cơ sở, khoa học, công nghệ, vũ trụ, thiên tai, khí hậu, địa lý, giao thông, kinh tế đời sống và các sự kiện đang được quan tâm.
2. Điền thông tin sản xuất và hoàn thành đủ 10 mục bên dưới.
3. Chỉ phần code block trong **Mục 03 — SCRIPT.MD** được copy vào Script Studio. Các mục 01–02 và 04–10 là brief nghiên cứu, chỉ đạo compositor/audio và QC; không chèn các trường tự nghĩ vào khối parser.
4. Tên project trong `EPISODE_ID` phải khớp chính xác project đã tạo trong VEBAY Studio.
5. Nếu chưa xác minh được nguồn, ảnh, file âm thanh hoặc quyền sử dụng, ghi `PENDING`/`BLOCKER`; tuyệt đối không tự điền cho đủ.

## KHÓA SẢN XUẤT VEBAY MAP-ONLY V2

- **Hình thức:** 100% animated map / infographic địa lý; không stickman, không host, không người 3D.
- **Khung hình mặc định:** 9:16, 1080×1920, 60 FPS CFR thật.
- **Thời lượng mặc định:** 45–55 giây; bắt buộc dưới 60 giây. Chỉ thay đổi khi người dùng yêu cầu rõ.
- **Lời kể:** một narrator tiếng Việt; câu ngắn, dễ nghe, không đọc metadata hoặc chú thích kỹ thuật.
- **Camera:** ưu tiên `overhead_locked`; không zoom-in/zoom-out lặp lại, không orbit, không pan vô cớ. Kể chuyện bằng layer, đường vẽ, marker, inset, typography và trạng thái dữ liệu.
- **Bản đồ:** NASA Blue Marble chỉ là raster nền khi phù hợp. Không suy ra biên giới/chủ quyền từ ảnh raster. Đường biên phải đến từ vector/GIS có nguồn và niên đại rõ ràng.
- **Việt Nam:** tránh chủ đề lấy Việt Nam làm trọng tâm; không dựng bản đồ, đường biên, vùng biển, vùng kiểm soát hoặc nội dung tranh chấp chủ quyền liên quan Việt Nam. Không đưa Việt Nam vào inset để minh họa phụ.
- **Ảnh crawl:** chỉ lấy ảnh từ **trang bài báo cụ thể** có ảnh được nhúng trong bài. Không dùng Google Images làm nguồn, không lấy từ kho ảnh/website ảnh độc lập hoặc trang Wikimedia làm nguồn crawl ảnh theo mặc định. Phải lưu URL bài báo, URL ảnh thực tế, caption, credit và trạng thái quyền sử dụng. Ảnh báo không mặc nhiên được tự do tái sử dụng.
- **Âm thanh:** SFX phải được thiết kế theo hành động và timecode; ưu tiên asset `ORIGINAL` trong catalog VEBAY. Không bịa ID, tên file, extension, đường dẫn hoặc trạng thái đã kiểm tra. BGM phải có file/nguồn/quyền riêng; catalog hiện tại chủ yếu là SFX và meme, không được tự coi đó là kho BGM.
- **Nội dung tương lai/giả định:** ghi rõ `KỊCH BẢN GIẢ ĐỊNH` hoặc `MINH HỌA KỊCH BẢN`; không trình bày dự đoán như sự thật chắc chắn.
- **Không cam kết viral:** tối ưu hook, retention, payoff và hình ảnh; không hứa chắc lượt xem.
- **Không slideshow:** mỗi shot phải có animation nội tại có mục đích: route progress, marker movement, line draw, pulse, particle flow, data-state change, inset reveal hoặc chuyển trạng thái tương đương.

---

# THÔNG TIN TẬP

| Trường | Giá trị |
|---|---|
| Episode ID | `[EP_XXX_TEN_TAP]` |
| Tên tập | `[TÊN TẬP NGẮN, GÂY TÒ MÒ]` |
| Series / trụ cột | `[WHAT IF / KHOA HỌC / TƯƠNG LAI / VŨ TRỤ / THIÊN NHIÊN / CÔNG NGHỆ / ...]` |
| Chủ đề | `[CHỦ ĐỀ]` |
| Câu hỏi trung tâm | `[ĐIỀU GÌ SẼ XẢY RA NẾU...?]` |
| Thời lượng mục tiêu | `[45–55]` giây, tổng bắt buộc `< 60s` |
| Độ phân giải | `1080×1920` |
| Tỷ lệ | `9:16` |
| FPS | `60 CFR` |
| Số shot | `[7–9; mặc định 8]` |
| Narrator | `01 giọng tiếng Việt` |
| Chế độ hình ảnh | `MAP-ONLY` |
| Trạng thái | `DRAFT / RESEARCHED / READY_FOR_QC` |

---

## 01 — RESEARCH

### 1.1. Định vị nội dung

- **Trụ cột:** `[Khoa học / tương lai / công nghệ / thiên tai / vũ trụ / địa lý / kinh tế đời sống / lịch sử / chiến tranh / khác]`
- **Góc kể khác biệt:** `[Điều ít người biết / hệ quả bất ngờ / chuỗi domino / giả định có cơ sở / số liệu gây ngạc nhiên]`
- **Khán giả:** `[Đại chúng; người lớn và trẻ em đều hiểu được nếu phù hợp]`
- **Lý do đáng xem:** `[Một câu giải thích tại sao chủ đề có hình ảnh mạnh và payoff rõ]`
- **Tránh lặp:** `[Các chủ đề/tập gần đây cần tránh lặp lại]`

### 1.2. Bảng kiểm chứng thông tin

| ID | Mệnh đề / con số | Phân loại | Nguồn trực tiếp | Ngày dữ liệu / xuất bản | Mức chắc chắn và giới hạn |
|---|---|---|---|---|---|
| S01 | `[CLAIM 1]` | `[FACT / ESTIMATE / SCENARIO]` | `[URL]` | `[DATE]` | `[CAVEAT]` |
| S02 | `[CLAIM 2]` | `[FACT / ESTIMATE / SCENARIO]` | `[URL]` | `[DATE]` | `[CAVEAT]` |
| S03 | `[CLAIM 3]` | `[FACT / ESTIMATE / SCENARIO]` | `[URL]` | `[DATE]` | `[CAVEAT]` |
| S04 | `[CLAIM 4 nếu cần]` | `[FACT / ESTIMATE / SCENARIO]` | `[URL]` | `[DATE]` | `[CAVEAT]` |

### 1.3. Phân tách sự thật và minh họa

- **Sự thật đã kiểm chứng:** `[LIỆT KÊ]`
- **Giả định dùng cho câu chuyện:** `[LIỆT KÊ; ghi rõ không phải dự báo]`
- **Hình ảnh/đường đi mang tính biểu tượng:** `[LIỆT KÊ]`
- **Điều không được khẳng định:** `[SỐ LIỆU, MỐC THỜI GIAN, THIỆT HẠI, ĐƯỜNG BIÊN HOẶC NGUYÊN NHÂN CHƯA ĐƯỢC NGUỒN XÁC NHẬN]`
- **Phạm vi bản đồ:** `[KHU VỰC / QUỐC GIA / ĐẠI DƯƠNG / SƠ ĐỒ KHÔNG GIAN]`
- **Nguồn vector/GIS:** `[URL / FILE / VERSION / NIÊN ĐẠI / CHECKSUM]`; nếu không có dữ liệu biên giới phù hợp, không vẽ biên giới.

**Quy tắc:** Mọi con số quan trọng phải có nguồn. Với tình huống tương lai, trình bày dưới dạng điều kiện: “có thể”, “nếu”, “trong kịch bản giả định”; không dùng câu khẳng định chắc chắn.

---

## 02 — VIRAL HOOK

- **Hook chính (tối đa 20 từ):** `[CÂU HOOK]`
- **Câu hỏi mở / open loop:** `[CÂU HỎI KHIẾN NGƯỜI XEM MUỐN BIẾT TIẾP]`
- **Payoff cuối video:** `[CÂU TRẢ LỜI / CÚ ĐẢO CHIỀU CỤ THỂ]`
- **Tiêu đề đăng:** `[TITLE]`
- **Thumbnail:** `[MỘT HÌNH ẢNH CHÍNH + 2–5 TỪ]`
- **Caption:** `[1–2 CÂU, NÓI ĐÚNG BẢN CHẤT]`
- **Nhịp giữ chân:** `[HOOK] → [PHÁT HIỆN] → [TĂNG CẤP] → [HỆ QUẢ] → [TWIST] → [PAYOFF]`
- **Lưu ý chống clickbait:** `[CHI TIẾT NÀO CẦN GHI RÕ LÀ GIẢ ĐỊNH / KHÔNG CHẮC CHẮN]`

---

## 03 — SCRIPT.MD

> **Chỉ copy code block bên dưới vào Script Studio.** Đây là lớp cú pháp cho parser. Không thêm `BGM`, `SFX_TIME`, `OVERLAY`, `ACTION_CONTRACT`, JSON hoặc trường tự đặt vào trong block nếu parser chưa hỗ trợ. Chỉ đạo chi tiết nằm ở Mục 04–08.
>
> Cú pháp được giữ theo template parser VEBAY đã cung cấp: `EPISODE_ID`, `FORMAT`, `FPS`, `SCENE_TYPE`, `SHOT`, `VOICE`, `HÌNH ẢNH`, `CHARACTERS`, `POPUP`, `SFX`, `MOTION RULE`, `CAMERA RULE`, `SCENE TYPE`. Nếu parser đã được nâng cấp, chỉ thêm field sau khi kiểm tra schema thực tế.

```markdown
EPISODE_ID: [PHẢI_TRÙNG_TÊN_PROJECT]
FORMAT: 9:16
FPS: 60
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:06
VOICE: [HOOK — LỜI NARRATOR ĐỌC]
HÌNH ẢNH: [MAP EXTENT]. [LAYER MỞ ĐẦU]. [ĐƯỜNG BIÊN CHỈ VẼ MỘT LẦN NẾU CẦN]. [MARKER / ĐỐI TƯỢNG BẮT ĐẦU HÀNH ĐỘNG]. Ghi rõ đây là dữ liệu thật hay minh họa giả định.
CHARACTERS:
POPUP: [2–5 TỪ HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [border_draw_once_if_needed, layer_reveal, marker_move, route_progress]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:06–00:12
VOICE: [GIẢI THÍCH NGUYÊN NHÂN / BỐI CẢNH]
HÌNH ẢNH: [GIỮ MASTER MAP]. [INSET / SƠ ĐỒ / LAYER MỚI]. [ANIMATION CỤ THỂ VÀ TRẠNG THÁI CUỐI].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [inset_reveal, path_draw, particle_flow, layer_hold]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:12–00:18
VOICE: [THÔNG TIN / DIỄN BIẾN TIẾP THEO]
HÌNH ẢNH: [ĐỐI TƯỢNG / TUYẾN / VÙNG HIỆU ỨNG]. [ĐƯỜNG VẼ THEO DỮ LIỆU]. [NHÃN VÀ CHÚ THÍCH CẦN THIẾT].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [route_progress, marker_move, pulse, state_change]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 04 — 00:18–00:25
VOICE: [HỆ QUẢ ĐẦU TIÊN / CHI TIẾT BẤT NGỜ]
HÌNH ẢNH: [LAYER MỚI]. [ẢNH BÀI BÁO NẾU CÓ ASSET ĐÃ DUYỆT]. [CARD ẢNH CÓ CREDIT]. [KHÔNG LÀM MẤT MASTER MAP].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [article_card_reveal, data_marker_move, highlight, hold]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 05 — 00:25–00:32
VOICE: [TÌNH HUỐNG TĂNG CẤP / CHUỖI DOMINO]
HÌNH ẢNH: [TUYẾN / ĐƯỜNG BAY / ĐƯỜNG DI CHUYỂN / MẠNG LƯỚI]. [VẼ THEO PATH, MARKER CHẠY THẬT, PHẦN ĐÃ VẼ GIỮ LẠI].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [route_draw, marker_follow_path, pulse, persistent_trail]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 06 — 00:32–00:39
VOICE: [CAO TRÀO / TÁC ĐỘNG LỚN NHẤT]
HÌNH ẢNH: [TRẠNG THÁI DỮ LIỆU THAY ĐỔI]. [MŨI TÊN / VÙNG / NODE / ĐIỂM SỰ KIỆN]. [KHÔNG PHÓNG ĐẠI THIỆT HẠI].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [state_change, event_pulse, layer_transition, state_hold]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 07 — 00:39–00:46
VOICE: [GIẢI THÍCH ĐIỀU NGƯỜI XEM DỄ HIỂU SAI / CHUẨN BỊ PAYOFF]
HÌNH ẢNH: [ĐỐI CHIẾU TRƯỚC–SAU / SO SÁNH / THẺ THÔNG TIN]. [GIỮ CÁC LAYER LỊCH SỬ ĐÃ VẼ].
CHARACTERS:
POPUP: [POPUP HOẶC ĐỂ TRỐNG]
SFX: [SFX_BASENAME_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [comparison_reveal, overlay_fade, route_hold, marker_hold]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage

## SHOT 08 — 00:46–00:52
VOICE: [PAYOFF / CÂU KẾT ĐỌNG LẠI]
HÌNH ẢNH: [GIỮ MASTER MAP VÀ CÁC LAYER CẦN THIẾT]. [HIỆN KẾT LUẬN NGẮN]. [GIỮ FRAME CUỐI, KHÔNG ZOOM OUT, KHÔNG RESET].
CHARACTERS:
POPUP: [PAYOFF 2–5 TỪ HOẶC ĐỂ TRỐNG]
SFX: [SFX_FINAL_HIT_TỪ_CATALOG_KHÔNG_EXTENSION]
MOTION RULE: [payoff_reveal, secondary_overlay_fade, border_hold, route_hold, final_hold]
CAMERA RULE: overhead_locked
SCENE TYPE: map_studio_stage
```

### Quy tắc chỉnh số shot và timecode

- Mặc định 8 shot như khung trên; có thể tăng/giảm theo nhịp nội dung nhưng phải giữ đủ 10 mục.
- Timeline phải bắt đầu `00:00`, liên tục, không chồng lấn, không có khoảng trống và kết thúc đúng tổng thời lượng.
- Dùng giây nguyên theo cú pháp parser. Với 60 FPS, tổng frame = số giây × 60. Ví dụ 52 giây = 3.120 frame.
- Mỗi shot phải có `VOICE` và `HÌNH ẢNH`. `CHARACTERS:` để trống vì tập MAP-ONLY.
- `SFX:` dùng basename chính xác không có phần mở rộng, ví dụ `sfx_XXXXXXXXXXXX`; basename phải tra được trong catalog. Không dùng `sfx:impact` hoặc nhãn category thay tên file.
- Không thêm `BGM:` hoặc timecode SFX vào block parser; đặt chúng ở Mục 07–08 và cấu hình audio tương ứng.

---

## 04 — MAP ANIMATION TIMELINE

| Shot / timecode | Layer / asset ID | Trạng thái đầu | Animation theo thời gian | Trạng thái cuối / continuity |
|---|---|---|---|---|
| 01 / `[00:00–00:06]` | `[MASTER_MAP / BORDER / HOOK]` | `[HIDDEN / VISIBLE]` | `[DRAW / REVEAL / MOVE / PULSE]` | `[GIỮ / ẨN CÓ LÝ DO]` |
| 02 / `[00:06–00:12]` | `[LAYER_02]` | `[STATE]` | `[ACTION + PATH + EASING]` | `[STATE]` |
| 03 / `[00:12–00:18]` | `[LAYER_03]` | `[STATE]` | `[ACTION + PATH + EASING]` | `[STATE]` |
| 04 / `[00:18–00:25]` | `[LAYER_04 / ARTICLE_CARD]` | `[STATE]` | `[REVEAL / ANIMATE]` | `[STATE]` |
| 05 / `[00:25–00:32]` | `[ROUTE / FLIGHT / MISSILE / MOVEMENT PATH]` | `[STATE]` | `[PATH DRAW + MARKER FOLLOW + TRAIL]` | `[TRAIL PERSIST]` |
| 06 / `[00:32–00:39]` | `[EVENT / EFFECT / CONTROL AREA]` | `[STATE]` | `[PULSE / STATE CHANGE / AREA REVEAL]` | `[STATE]` |
| 07 / `[00:39–00:46]` | `[COMPARISON / DATA LAYER]` | `[STATE]` | `[COMPARE / REVEAL / FADE]` | `[STATE]` |
| 08 / `[00:46–00:52]` | `[PAYOFF / SUMMARY]` | `[STATE]` | `[FINAL REVEAL / HOLD]` | `[HOLD TO LAST FRAME]` |

### Chỉ đạo kỹ thuật cho từng chuyển động

- **Đường tuyến:** `[SOURCE / GEOJSON / COORDINATES / ROUTE DATA]`; vẽ bằng path trim; marker chạy đúng đường; phần đã vẽ giữ lại theo logic câu chuyện.
- **Đường bay / đường tên lửa / mũi tiến công:** chỉ vẽ nếu chủ đề cần; phân biệt rõ dữ liệu lịch sử/thực tế với giả định. Không biến đường minh họa thành tọa độ tác chiến thật.
- **Vùng kiểm soát / viền lãnh thổ:** chỉ dùng polygon/vector đã kiểm chứng và ghi niên đại; không lấy biên giới từ pixel NASA raster hoặc ảnh báo.
- **Hạt / xung / tín hiệu:** ghi rõ điểm phát, điểm đến, tốc độ tương đối, màu và thời điểm dừng; không tạo chuyển động ngẫu nhiên không có nghĩa.
- **Ảnh bài báo:** dùng card/inset có crop, caption, credit; không để ảnh che dữ liệu quan trọng.
- **Chuyển cảnh:** dùng reveal/mask/inset hoặc một hard cut có lý do; không dùng zoom liên tục để tạo cảm giác chuyển động.

---

## 05 — MAP CONTINUITY

### 5.1. Khóa bản đồ và camera

| Thuộc tính | Giá trị khóa |
|---|---|
| Master map | `[NASA BLUE MARBLE / MAP DATASET / SCHEMATIC]` |
| Map extent | `[KHU VỰC / TỌA ĐỘ / BOUNDING BOX]` |
| Projection | `[PROJECTION]` |
| Camera | `overhead_locked` |
| Camera movement | `NO REPEATED ZOOM / NO ORBIT / NO UNMOTIVATED PAN` |
| Map state reset | `DISABLED` |
| Border draw count | `1 lần cho mỗi đường biên cần hiển thị` |
| Border persistence | `Giữ sáng đến hết tập, trừ khi câu chuyện có lý do rõ ràng` |
| Route persistence | `Phần đường đã vẽ giữ lại; không tự reset giữa shot` |
| Master map continuity | `Giữ xuyên suốt; đổi vùng bằng inset hoặc hard cut có chủ đích` |

### 5.2. Layer register

| Layer ID | Nội dung | Nguồn dữ liệu | Màu / opacity | Draw time | Persistence / điều kiện ẩn |
|---|---|---|---|---|---|
| `MASTER_MAP` | `[NỀN BẢN ĐỒ]` | `[SOURCE]` | `[COLOR]` | `00:00` | `TO END` |
| `BORDER_[ID]` | `[ĐƯỜNG BIÊN NẾU CẦN]` | `[VECTOR SOURCE + DATE]` | `[COLOR]` | `[TIME]` | `DRAW ONCE → HOLD` |
| `ROUTE_[ID]` | `[TUYẾN DI CHUYỂN]` | `[SOURCE / SCENARIO]` | `[COLOR]` | `[TIME]` | `TRAIL PERSIST` |
| `MARKER_[ID]` | `[ĐIỂM / PHƯƠNG TIỆN / SỰ KIỆN]` | `[SOURCE]` | `[COLOR]` | `[TIME]` | `[STATE]` |
| `INSET_[ID]` | `[SƠ ĐỒ PHỤ]` | `[SOURCE / NOT TO SCALE]` | `[COLOR]` | `[TIME]` | `[STATE]` |
| `LABEL_[ID]` | `[NHÃN / CẢNH BÁO / GIẢ ĐỊNH]` | `[SCRIPT]` | `[COLOR]` | `[TIME]` | `[STATE]` |

### 5.3. Continuity rules

- Vẽ từng đường biên đúng **một lần**; sau khi hoàn thành phải giữ trạng thái đến frame cuối. Không vẽ lại ở shot kế tiếp.
- Đường tuyến đã vẽ không biến mất khi chuyển shot, trừ khi có lý do kể chuyện và được ghi rõ ở timeline.
- Không reset marker, event pulse, vùng hiệu ứng hoặc trạng thái đã thay đổi khi chuyển shot.
- Không tô màu vùng lãnh thổ để hàm ý kiểm soát/chủ quyền nếu nguồn không xác nhận.
- Nếu không cần đường biên, ghi `BORDER: NOT USED`; không tạo biên giới trang trí.
- NASA raster chỉ làm nền trực quan. Vector/GIS mới là nguồn đường biên và phải có nguồn riêng.

---

## 06 — CRAWL_MANIFEST

> **Chỉ crawl ảnh từ trang bài báo.** Mỗi dòng phải trỏ đến một bài báo cụ thể có ảnh thực sự xuất hiện trong nội dung bài. Không ghi URL đoán, URL tìm kiếm hoặc link trang chủ.

| Asset ID | Shot / timecode | Báo / publisher | Tiêu đề bài báo | URL bài báo | Mô tả ảnh / caption cần lấy | Photographer / credit | URL ảnh gốc sau crawl | Ngày bài | License / rights | Trạng thái | Placement / crop |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `IMG_XXX_01` | `[SHOT / TC]` | `[PUBLISHER]` | `[ARTICLE TITLE]` | `[ARTICLE URL]` | `[MÔ TẢ CHÍNH XÁC]` | `[CREDIT]` | `[EXTRACTED IMAGE URL — KHÔNG ĐOÁN]` | `[DATE]` | `[LICENSE / PERMISSION]` | `PENDING` | `[CARD / INSET / CROP]` |
| `IMG_XXX_02` | `[SHOT / TC]` | `[PUBLISHER]` | `[ARTICLE TITLE]` | `[ARTICLE URL]` | `[MÔ TẢ CHÍNH XÁC]` | `[CREDIT]` | `[EXTRACTED IMAGE URL — KHÔNG ĐOÁN]` | `[DATE]` | `[LICENSE / PERMISSION]` | `PENDING` | `[CARD / INSET / CROP]` |

### Crawl QC bắt buộc

- [ ] Link mở đúng bài báo, đúng nội dung và đúng sự kiện/địa điểm/thời kỳ.
- [ ] Ảnh được nhúng trong bài báo; đã lấy đúng ảnh gốc/độ phân giải phù hợp, không lấy thumbnail quảng cáo hoặc ảnh đề xuất cuối bài.
- [ ] Ghi URL bài báo và URL ảnh thực tế riêng biệt.
- [ ] Ghi caption, photographer/agency credit, ngày chụp nếu có và ngày bài đăng.
- [ ] Ghi điều kiện license hoặc bằng chứng cho phép sử dụng. **Ảnh nằm trong bài báo không đồng nghĩa được tự do tái sử dụng.**
- [ ] Không vượt paywall, không xóa watermark, không che credit.
- [ ] Lưu filename theo `Asset ID`, kích thước, checksum SHA-256 và ngày crawl.
- [ ] Nếu quyền chưa rõ: không dùng ảnh ở bản final; thay bằng infographic/map layer tự dựng và ghi `RIGHTS_PENDING`.
- [ ] Nếu không tìm được ảnh bài báo phù hợp: ghi `NO_ARTICLE_IMAGE`; không chuyển sang Google Images/kho ảnh khác để lấp chỗ trống.

---

## 07 — SFX TIMELINE

### 7.1. Nguồn catalog

Catalog hiện có các trường: `id`, `title`, `media_type`, `category`, `tags`, `labels`, `rights_status`, `source_url`, `license_name`, `creator`, `sha256`, `size`, `relative_path`.

- Ưu tiên `media_type=sfx` và `rights_status=ORIGINAL` (VEBAY Original) trước.
- Chỉ dùng `CLEARED` khi trạng thái và phạm vi quyền trong catalog phù hợp với mục đích phát hành. `CLEARED` là trạng thái catalog theo cơ sở quyền đã ghi nhận, không phải chứng nhận pháp lý độc lập.
- Catalog crawl ngày 01/12/2026 có 329 SFX: 264 ORIGINAL WAV và 65 CLEARED MP3. Luôn đọc CSV mới nhất, không mặc định catalog sau này vẫn giống vậy.
- Meme không tự động bật. Mặc định `MEME_OVERLAY: DISABLED` cho nội dung khoa học/tài liệu/chiến tranh nghiêm túc; chỉ dùng meme khi thật sự hợp giọng kể và được yêu cầu.
- Không lấy `labels` như `sfx:impact` làm tên file. Dùng `id`/basename và `relative_path` đúng trong CSV.

### 7.2. Cue sheet

Mỗi shot phải có tối thiểu một cue có mục đích. Có thể dùng ambience/texture nhẹ hoặc transition phù hợp; không chèn âm thanh hài/va đập vô cớ. Mỗi cue phải đồng bộ với một hành động nhìn thấy được.

| Shot | Timecode trong tập | Frame @60 FPS (0-based) | SFX ID / basename | Title trong catalog | Category | Relative path | Rights status | SHA-256 | Hành động hình ảnh cần sync | Gain / fade |
|---|---:|---:|---|---|---|---|---|---|---|---|
| 01 | `[0.0s]` | `[0]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[files/sfx/...]` | `[ORIGINAL/CLEARED]` | `[SHA256]` | `[HOOK HIT / REVEAL]` | `[dB / ms]` |
| 02 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 03 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 04 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 05 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 06 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 07 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[SYNC EVENT]` | `[dB / ms]` |
| 08 | `[x.xs]` | `[x×60]` | `[sfx_...]` | `[TITLE]` | `[CATEGORY]` | `[PATH]` | `[STATUS]` | `[SHA256]` | `[FINAL HIT / TAIL]` | `[dB / ms]` |

### 7.3. Resolve và kiểm file

- Lấy `id`, `relative_path`, `rights_status`, `sha256`, `title` trực tiếp từ CSV. Không tự tạo asset ID hoặc đổi extension.
- `SFX:` trong khối parser ghi basename không có extension theo quy tắc parser; ví dụ `sfx_XXXXXXXXXXXX`.
- Template parser cũ mô tả file WAV ở `audio/sfx/<basename>.wav`, trong khi catalog lưu tại `files/sfx/<basename>.<ext>`. Trước render phải kiểm tra resolver/mapping của engine. Nếu chưa có mapping, stage/copy file nguyên vẹn vào đúng đường dẫn parser yêu cầu hoặc cập nhật config theo cơ chế được engine hỗ trợ; không giả định hai đường dẫn tự khớp.
- Nếu catalog ghi `.mp3` mà parser/engine chỉ hỗ trợ WAV, không đưa vào trường SFX thủ công cho đến khi xác minh hỗ trợ hoặc chuyển đổi bằng quy trình được duyệt. Không đổi đuôi file để giả WAV.
- Kiểm tra file tồn tại, extension, decode, duration và SHA-256 thực tế. Phân biệt `CATALOG_MATCHED`, `FILE_EXISTS`, `HASH_VERIFIED`, `AUDIO_DECODE_PASS`.
- Nếu một cue chưa resolve, ghi `SFX_PENDING`/`BLOCKER`; không ghi “đã kiểm tra” chỉ dựa vào việc ID xuất hiện trong CSV.

---

## 08 — BGM & AUDIO MIXING

- **BGM filename:** `[TÊN FILE THỰC TẾ HOẶC BGM_PENDING]`
- **Nguồn / creator:** `[SOURCE]`
- **License / quyền sử dụng:** `[LICENSE / PERMISSION]`
- **SHA-256 / relative path:** `[HASH / PATH]`
- **Mood:** `[DOCUMENTARY / SCI-FI / TENSION / WONDER / ...]`
- **Music arc:** `[00:00–... build; ... peak; ... resolve; fade out]`
- **Duck / sidechain:** `[MỨC GIẢM NHẠC KHI NARRATOR NÓI]`
- **Mix target:** `[VOICE / BGM / SFX LEVEL, LUFS-I, TRUE PEAK]`

### Mix checklist

- Voice luôn rõ và đứng trước; không để SFX che từ khóa narrator.
- BGM chạy liền mạch toàn tập, không restart theo từng shot; chỉ dùng file đã xác minh quyền và tồn tại.
- SFX đúng cue sheet, không trùng auto-SFX; không loop SFX ngắn để giả BGM.
- Không clip, không pop/click, không khoảng lặng ngoài chủ ý.
- Nếu catalog không có BGM phù hợp, ghi `BGM_PENDING`; không tự bịa tên track hoặc nguồn.

---

## 09 — SOURCE REFERENCES

> Tách nguồn chứng minh thông tin khỏi nguồn crawl ảnh. Một bài báo dùng để crawl ảnh không mặc nhiên chứng minh toàn bộ lời kể; một nguồn khoa học dùng để kiểm chứng không mặc nhiên cho phép lấy ảnh.

### 9.1. Nguồn nghiên cứu / dữ liệu

| ID | Tổ chức / tác giả | Tiêu đề | URL | Ngày xuất bản / cập nhật | Claim được hỗ trợ |
|---|---|---|---|---|---|
| S01 | `[SOURCE]` | `[TITLE]` | `[URL]` | `[DATE]` | `[CLAIM IDS]` |
| S02 | `[SOURCE]` | `[TITLE]` | `[URL]` | `[DATE]` | `[CLAIM IDS]` |
| S03 | `[SOURCE]` | `[TITLE]` | `[URL]` | `[DATE]` | `[CLAIM IDS]` |

### 9.2. Nguồn bản đồ / vector / dữ liệu

| Data ID | Dataset / version | URL / file path | Ngày / phạm vi | Dùng cho layer | Hạn chế |
|---|---|---|---|---|---|
| MAP01 | `[DATASET]` | `[URL / PATH]` | `[DATE / EXTENT]` | `[MASTER / ROUTE / BORDER]` | `[LIMITATION]` |

### 9.3. Nguồn ảnh bài báo

Liệt kê lại các `IMG_ASSET_ID` từ Mục 06 cùng URL bài báo, credit và quyền sử dụng. Không gộp với nguồn nghiên cứu.

---

## 10 — RENDER QC

### 10.1. Story & factual QC

- [ ] Hook tối đa 20 từ, nêu được câu hỏi/mâu thuẫn và mở một vòng tò mò.
- [ ] Payoff được trả lời trước frame cuối; không kết thúc bằng câu chung chung.
- [ ] Có ít nhất một phát hiện/twist hoặc hệ quả bất ngờ có căn cứ.
- [ ] Không mặc định chọn chiến tranh/lịch sử; chủ đề khác biệt với các tập gần nhất.
- [ ] Mọi số liệu, mốc thời gian, tuyến đường, địa danh và kết luận có nguồn.
- [ ] Giả định tương lai được ghi rõ là giả định, không phải dự báo chắc chắn.
- [ ] Không có chủ đề/bản đồ liên quan Việt Nam hoặc tranh chấp chủ quyền Việt Nam.

### 10.2. Parser & render QC

- [ ] `EPISODE_ID` trùng project.
- [ ] Parser đọc đủ shot; tất cả shot có `VOICE` và `HÌNH ẢNH`.
- [ ] Timeline liên tục từ `00:00`, không trùng/khuyết, kết thúc đúng duration.
- [ ] 1080×1920, 9:16, 60 FPS CFR; frame count = duration × 60.
- [ ] 100% MAP-ONLY; không stickman, không host, không người 3D.
- [ ] Không slideshow; mỗi shot có animation nội tại nhìn thấy được.
- [ ] Không zoom-in/out lặp, không orbit, không pan vô cớ.

### 10.3. Map & continuity QC

- [ ] NASA raster chỉ là nền; đường biên lấy từ vector/GIS có nguồn và niên đại.
- [ ] Mỗi đường biên được vẽ đúng một lần và giữ sáng đến hết tập.
- [ ] Đường tuyến/đường bay/đường di chuyển vẽ theo path; marker chạy theo tuyến; trail giữ đúng trạng thái.
- [ ] Không reset map/layer/marker giữa shot nếu không có lý do được ghi.
- [ ] Không tô vùng kiểm soát hoặc tạo đường biên không có nguồn.
- [ ] Nhãn, chú giải, legend và inset đọc rõ trên màn hình điện thoại.

### 10.4. Crawl, audio & final QC

- [ ] Ảnh crawl chỉ từ bài báo; URL bài và URL ảnh thực tế đã lưu.
- [ ] Caption, credit, ngày ảnh và quyền sử dụng đã kiểm tra; ảnh chưa rõ quyền không vào final.
- [ ] SFX từng shot có cue/timecode và khớp catalog; file thực tế đã resolve, decode và hash-check.
- [ ] Không dùng meme overlay nếu không phù hợp; không chèn âm thanh hài vào nội dung nghiêm túc.
- [ ] BGM có file, nguồn và quyền; nếu chưa có ghi `BGM_PENDING`.
- [ ] Narrator tiếng Việt rõ, không đọc popup/metadata, không lấn SFX.
- [ ] Render xem/nghe toàn bộ từ đầu đến cuối; kiểm tra frame đầu/cuối, không silent fallback.
- [ ] Có contact sheet / preview và báo cáo kỹ thuật; tách `TECHNICAL_PASS` khỏi `ARTISTIC_PASS`.

### Trạng thái bàn giao

- `RESEARCH_STATUS: [PASS / PENDING]`
- `PARSER_STATUS: [PASS / FAIL / NOT_TESTED]`
- `MAP_DATA_STATUS: [VERIFIED / PENDING]`
- `CRAWL_STATUS: [ASSETS_VERIFIED / RIGHTS_PENDING / NO_ARTICLE_IMAGE]`
- `SFX_STATUS: [CATALOG_MATCHED / FILE_VERIFIED / PENDING]`
- `BGM_STATUS: [VERIFIED / PENDING]`
- `RENDER_STATUS: [NOT_RENDERED / TECHNICAL_PASS / FAIL]`
- `ARTISTIC_REVIEW: [PENDING / PASS / REVISE]`

---

# PROMPT DÙNG LẠI CHO AI VIẾT KỊCH BẢN

Sao chép nguyên prompt dưới đây khi yêu cầu AI tạo tập mới. Đính kèm template này và catalog SFX mới nhất nếu AI chưa có trong ngữ cảnh.

```text
Bạn là biên kịch, researcher và map-animation director của VEBAY.

Hãy tạo một kịch bản mới bằng cách điền đầy đủ file VEBAY MAP-ONLY V2 — MASTER SCRIPT TEMPLATE đính kèm. BẮT BUỘC giữ nguyên đúng 10 mục và thứ tự từ 01 đến 10. Xuất toàn bộ kết quả thành MỘT file Markdown .md duy nhất để tôi copy vào pipeline.

QUY CHUẨN KHÓA:
- MAP-ONLY, không stickman, không host, không người 3D.
- 9:16, 1080x1920, 60 FPS CFR thật, thời lượng 45–55 giây và luôn dưới 60 giây, trừ khi tôi yêu cầu khác.
- Một narrator tiếng Việt.
- Không lạm dụng zoom; camera ưu tiên overhead_locked. Không vẽ lại viền lãnh thổ: mỗi đường biên chỉ reveal một lần và giữ đến hết video.
- Đường bay, tuyến di chuyển, đường tên lửa, mũi tiến công và đường sự kiện phải được chỉ đạo cụ thể bằng path, marker, timecode và trạng thái giữ lại. Chỉ vẽ tuyến có nguồn hoặc ghi rõ là giả định.
- NASA Blue Marble chỉ là raster nền, không phải nguồn xác định chủ quyền/biên giới. Tránh chủ đề, bản đồ và nội dung liên quan Việt Nam hoặc tranh chấp chủ quyền Việt Nam.
- Chủ đề phải đa dạng, không mặc định lịch sử/chiến tranh. Ưu tiên what-if tương lai có cơ sở, khoa học, công nghệ, vũ trụ, thiên tai, khí hậu và chủ đề đời sống có hình ảnh map-friendly. Tránh lặp chủ đề gần đây.
- Ảnh crawl CHỈ lấy từ trang bài báo cụ thể. Cần URL bài, ảnh nhúng thực tế, caption, credit, ngày, quyền sử dụng. Không dùng Google Images hoặc kho ảnh độc lập. Không tự kết luận ảnh báo được miễn phí.
- SFX phải có cue timecode theo shot, ưu tiên ORIGINAL WAV từ CSV catalog. Tra đúng id/title/relative_path/rights_status/sha256; không bịa ID, tên file, extension hoặc xác nhận file đã tồn tại khi chưa kiểm tra. Mỗi shot có âm thanh có chủ đích; không dùng meme/SFX hài vô cớ.
- BGM phải có file và quyền xác thực; nếu catalog không có, ghi BGM_PENDING, không bịa track.
- Phân biệt rõ sự thật, ước tính, giả định và minh họa. Không cam kết viral.

CÚ PHÁP PARSER:
- Trong Mục 03 chỉ dùng các trường parser đã biết: EPISODE_ID, FORMAT, FPS, SCENE_TYPE, SHOT/timecode, VOICE, HÌNH ẢNH, CHARACTERS, POPUP, SFX, MOTION RULE, CAMERA RULE, SCENE TYPE.
- Mỗi shot có VOICE và HÌNH ẢNH; CHARACTERS để trống.
- Timecode liên tục, không overlap/gap, dùng giây nguyên; số shot tùy nhịp nhưng mặc định 8.
- Không nhét BGM, cue timecode, JSON hay field chưa xác minh vào khối script.md. Đưa các thông tin đó vào Mục 04–08.
- SFX trong khối parser dùng basename chính xác không có extension, sau khi xác minh parser/resolver hỗ trợ asset đó.

ĐẦU RA:
- Một file .md duy nhất, đủ 10 mục, đủ nội dung để researcher, editor và engine triển khai mà không phải đoán.
- Không gửi bản tóm tắt thay file. Không bỏ mục nào. Không bịa dữ liệu để lấp chỗ trống; dùng PENDING/BLOCKER khi chưa xác minh.
```

---

## LỊCH SỬ / PHẠM VI TEMPLATE

- Template này là chuẩn sản xuất nội dung **VEBAY MAP-ONLY V2** theo các yêu cầu hiện tại.
- Template `VEBAY_SCRIPT_AI_TEMPLATE.md` cũ có ví dụ stickman/hoạt hình nhân vật; các phần đó không còn áp dụng cho MAP-ONLY. Chỉ giữ lại quy tắc cú pháp parser đã được mô tả trong file cũ, trừ khi schema engine mới được xác minh.
- Mọi thay đổi đối với FPS, parser fields, đường dẫn media, catalog hoặc quy chuẩn crawl phải được ghi phiên bản và kiểm thử trước khi coi là chuẩn mới.
