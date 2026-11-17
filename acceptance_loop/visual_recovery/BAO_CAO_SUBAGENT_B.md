# BÁO CÁO SUBAGENT B — Visual Quality Recovery: Environment V2, Map, Lighting, Camera

Ngày: 2026-11-12. Phạm vi: P3 (Environment Engine V2), P4 (Historical
map renderer), Lighting, P6 (Camera composition). Không chạm code của
Subagent A, không chạm product_renderer/product_flow/server, không
chạy pipeline render, không restart :8788, không push GitHub, không
Master, không tự chấm điểm sáng tạo.

## 1. FILE THAY ĐỔI

Mới (4 module + 4 test + dữ liệu):

- `ai_clip_studio/environment_v2.py` — Environment Engine V2.
- `ai_clip_studio/map_renderer.py` — Map renderer + provenance.
- `ai_clip_studio/lighting.py` — Lighting contract + shadow cap +
  đo độ sáng.
- `ai_clip_studio/data/natural_earth_110m_europe.json` — 51 nước
  châu Âu, Natural Earth 110m, public domain, tọa độ làm tròn 0.01°.
- `ai_clip_studio/data/MAP_DATASETS.md` — hồ sơ nghiên cứu dataset.
- `ai_clip_studio/tests/test_environment_v2.py` (26 tests),
  `test_map_renderer.py` (16), `test_lighting.py` (13),
  `test_camera_composition.py` (20).

Mở rộng (giữ nguyên API cũ):

- `ai_clip_studio/camera_planner.py` — thêm section P6 ở cuối file:
  `plan_shot`, `plan_coverage`, `sky_band_mad`, `frame_mad`,
  `head_width_stability`. Không sửa hàm cũ nào.

Bằng chứng (không phải code pipeline):

- `acceptance_loop/visual_recovery/proofs_B/` — script
  `make_proofs_B.py` + 15 frame/bảng/số đo (xem §6).
- `acceptance_loop/visual_recovery/coverage_note_B.md` — 17
  directive → pose.

## 2. P3 — ENVIRONMENT ENGINE V2

API đúng hợp đồng:

```python
pkg = build_environment(location_traits, period, time_of_day, style)
img = render_environment(pkg, camera, size=(1920, 1080))
boxes = to_box_dicts(pkg)  # [Box3D(**d) for d in boxes]
```

- Chọn archetype CHỈ từ trait text (features/FG/MG/BG/type/
  geography/architecture), bằng từ vựng chung (tiếng Việt + Anh),
  không bao giờ dùng id/name/project. 8 archetype:
  EUROPEAN_STREET_1900, GREEK_PALACE, MEDITERRANEAN_ISLAND, CAVE,
  BARRACKS, TRENCH, FOREST, MODERN_CITY + GENERIC_NEUTRAL khi
  không khớp từ nào (không bịa identity).
- Facade: tường + mái gable (prism thật) + lưới cửa sổ + cửa ra
  vào. Mọi cửa sổ/cửa/mái mang `attachment` (local_rect trên
  tường); `validate_attachments` tính lại vị trí từ tường cha và
  báo lỗi nếu cửa sổ lệch tường, cửa không chạm đất, mái không
  ngồi trên tường. Cả 8 archetype validate sạch (test assert).
- Layer FG/MG/BG thật: FG occluder (cột đèn gần, lan can, bao cát
  gần, cột đá cắt khung), MG staging, BG depth (dãy mái xa,
  đường chân trời). Đất: mặt phẳng + lưới phối cảnh mờ.
- Deterministic: seed từ hash trait JSON — cùng trait → cùng
  package (test assert).
- `validate_period`: 12 quy tắc anachronism có tài liệu
  (LED ≥1962, neon ≥1910, ô tô ≥1885, máy bay ≥1903, kính curtain
  wall ≥1950, smartphone ≥2007, ...). Archetype có period_range;
  build ngoài range thì ghi vào `period_errors`, không sửa lén.
  Period "mythological"/không parse được = không ràng buộc.
- Trait loại map → package `map_deferred`, bắt buộc dùng
  map_renderer. Không bao giờ vẽ "bản đồ" bằng hộp chữ nhật.
- Biển hiệu chỉ xuất hiện khi trait/style có text thật; không
  text → không biển (không bịa chữ).
- Palette trait (tên màu) pha 30% vào màu archetype.

## 3. P4 — HISTORICAL MAP RENDERER

```python
img, report = render_map(map_spec)
```

- Vẽ polygon thật từ GeoJSON/SVG path. Không có đường code nào vẽ
  "thẻ chữ nhật quốc gia".
- Mode `modern`: Natural Earth 110m (public domain, đã verify
  download 2026-11-12). Report + nhãn TRÊN FRAME đều ghi "modern
  boundaries — not 1914". Không bao giờ trình bày biên hiện đại
  như biên lịch sử.
- Mode `historical`: KHÔNG có dataset nhúng. Không có file dataset
  verified → raise `MissingHistoricalMapData` (named error), nêu
  rõ 2 ứng viên đã nghiên cứu + license + cách cung cấp file:
  - CShapes 2.0 (ETH Zürich, 1886–2019): CC BY-NC-SA 4.0 —
    NonCommercial, cần quyết định license của Mai trước khi dùng
    cho video có thể monetize. KHÔNG download vào repo.
  - historical-basemaps (Ourednik, có `world_1914.geojson`, 142
    nước — đã verify tồn tại): GPL-3.0 + tác giả cảnh báo "draft,
    verify before use". KHÔNG nhúng.
  Quyết định license + verify dataset là việc của Mai/ATLAS; module
  đã sẵn sàng nhận `dataset_path` + `provenance` (test chứng minh
  render được khi có file).
- Mode `supplied`: GeoJSON hoặc SVG path (M/L/Z) do caller cung
  cấp; provenance không có → report ghi "caller-supplied,
  unverified".
- Route: polyline theo tọa độ thật, `progress_t` ∈ [0,1] hoặc từ
  `timeline_sync {t, duration}`; phần đã đi đậm, phần chưa đi mờ,
  marker tại vị trí hiện tại. Mặc định `schematic: True` + ghi chú
  "không phải đường hành quân khảo sát".
- Chiếu: equirectangular + hiệu chỉnh cos(vĩ độ trung bình), căn
  giữa. Label tại centroid polygon hoặc lon/lat explicit; label
  vẽ SAU route nên không bị route che.
- Mọi render trả về MapReport: dataset, source URL, license, ngày,
  boundary note, regions/labels đã vẽ, route, framing.

## 4. LIGHTING

- Bảng palette theo (time_of_day, mood): day/dusk/night/interior ×
  warm/cold/neutral. Mưa/u ám → cold (sáng phẳng, bóng mờ), KHÔNG
  tối thành đêm.
- `DAY_LUMINANCE_FLOOR = 90.0`: mean luminance tối thiểu của frame
  môi trường ban ngày. Số đo thật (960×540): street 109, palace
  158, island 157, barracks 109, trench-ngày 106, forest 103,
  city 103. Lỗi dark-daytime của Stage 3 đo được ~28 → floor bắt
  được. CAVE miễn (tối theo bản chất, đo 39.5).
- Shadow cap (sửa defect blob quá khổ): shadow tính từ footprint
  của chính object: rộng ≤ 1.3× footprint, cao ≤ 0.31× rộng,
  alpha ≤ 0.55, cộng thêm cap theo CHIỀU SÂU footprint (tường
  rộng 10.6 → shadow thành dải mỏng 742×50px thay vì blob khổng
  lồ), slab mặt đất (path/kerb) KHÔNG có shadow, clip dưới đường
  chân trời. Độ đậm giảm theo layer: BG 0.5, MG 0.8, FG 1.0.
- LƯU Ý QUAN TRỌNG: cap này sống trong `lighting.py` +
  `render_environment`. Defect blob trong video Ep1 v2 đến từ
  `shadow_tile` cố định 320×48 của product_renderer — module mới
  KHÔNG sửa nó; ATLAS phải wire cap vào product_renderer (xem §7).

## 5. P6 — CAMERA COMPOSITION

Mở rộng `camera_planner.py` (không sửa API cũ):

```python
entry = plan_shot(directive, scene=None, prev_entry=None)
coverage = plan_coverage(directives, scene=None)
sky_band_mad(img_a, img_b, band_h=150)
frame_mad(img_a, img_b, region=None)
head_width_stability(head_boxes)
```

- Mỗi directive → đúng 1 pose thật qua `viewpoint_for_shot`
  (position/target/FOV + azimuth/elevation/radius suy từ camera).
  FOV cố định 46°. Bán kính không-establishing cố định → cùng cỡ
  đầu (F2). Establishing radius 7.5.
- F2: full-body types báo crop_scale capped 1.0.
- Movement request (TRACKING/DOLLY/PAN/...) → executed STATIC +
  lý do ghi trong entry (fixed within shot, đổi góc bằng cut).
  Không áp dụng lén dưới dạng crop.
- OTS azimuth ±28° theo phía counterpart; SRS ±18° theo srs_side.
- `screen_direction` LTR/RTL/centered + continuity notes (axis
  flip, repeated framing, location override).
- `frame_range: None` + note "ATLAS điền lúc render" — không đoán.
- Đo lường cho audit độc lập: MAD dùng PIL thuần (không numpy).

Kết quả trên 17 directive Ep1 thật: 17/17 mapped, 0 lỗi, 4
movement override có tài liệu, 4 cặp repeated framing bị flag
trung thực, 1 location override. Chi tiết:
`coverage_note_B.md` + `proofs_B/camera_accounting.{json,md}`.

## 6. BẰNG CHỨNG (đã xem bằng mắt + đo)

Thư mục: `acceptance_loop/visual_recovery/proofs_B/`

| File | Nội dung | Kết quả đo |
|---|---|---|
| `sheet_street_before_after.png` | TRƯỚC generic boxes vs SAU Environment V2, cùng trait SC01, cùng camera | Facade/mái/cửa sổ/cửa/FG rõ ràng; luminance sau 109.2 (floor 90 ✓) |
| `palace.png` | Greek palace (establishing pose) | Colonnade + pediment + bậc + cánh + altar; lum 157.7 |
| `trench.png` | Trench corridor (night) | Tường bao cát 2 bên lùi xa + ván + tường cuối + xà gồ; lum 50.3 (đêm) |
| `map_modern_route.png` | Map hiện đại + route Munich→Ypres t=0.5 | 51 regions, 7 label VN, route đậm/mờ + marker; nhãn "not 1914" trên frame |
| `map_route_strip.png` | Route t=0 / 0.5 / 1.0 | Progress tham số hóa đúng |
| `map_historical_failure.txt` | Historical mode không dataset | Fail loudly, nêu CShapes + historical-basemaps + license |
| `viewpoint_establishing.png` / `_medium` / `_ots` / `_high` | Cùng street, 4 pose | Cut MAD 25.2–30.2 (đổi góc thật); high_angle explicit = ground-heavy (ghi nhận trung thực) |
| `within_shot_a/b.png` | Cùng pose, marker di chuyển | Sky-band MAD 0.000, lower-frame MAD 2.24 → camera cố định trong shot |
| `measurements.json` | Mọi số đo | Head width 151.1px × 13 pose, deviation 0.0 (F2 ✓); shadow cap: tường 10.6 → dải 742×50 |
| `camera_accounting.json/.md` | 17 directive → pose | 17/17, 0 lỗi, 4 override, 4 repeated |

## 7. ATLAS PHẢI WIRE (không thuộc phạm vi B)

1. `product_flow`/`product_renderer`: gọi `build_environment`
   với trait block §15.3 của từng LOCATION (đã có trong
   scene_package `trait_blocks.locations` / `v1_locations`), rồi
   EITHER (a) `to_box_dicts` → `Box3D` cho background layer hiện
   tại (chỉ box; prism/blob cần render riêng), OR (b) dùng
   `render_environment` cho background layer. Khuyến nghị: (b)
   cho proof, (a)+prism/blob cho pipeline dài hạn. Map-type
   location → `render_map`, không đi qua environment.
2. Shadow cap vào `product_renderer`: thay `shadow_tile` cố định
   bằng `lighting.shadow_ellipse_spec` (truyền đúng footprint
   của từng box + `footprint_half_depth_px`), clip dưới horizon.
   Đây mới là chỗ sửa defect blob trong video thật.
3. Camera: `plan_coverage(shot_directives, scene=staging)` ở tầng
   plan; điền `frame_range` từ timeline; truyền staging thật
   (`character_positions`) cho OTS/SRS; dùng `sky_band_mad` /
   `frame_mad` / `head_width_stability` trong audit độc lập.
4. Map: quyết định license dataset 1914 với Mai (CShapes NC vs
   historical-basemaps GPL/draft) rồi mới render historical mode.
   Trước đó, map shot chỉ dùng modern mode có nhãn, hoặc supplied
   GeoJSON verified.
5. `motioncanvas_spec`: emit package environment (elements +
   light + camera pose) sang spec 3D — ngoài phạm vi B, cần
   mapping element→Three.js (box/prism/blob đã có geometry rõ).

## 8. CÒN HARDCODE

- KHÔNG có hardcode location/story/script/project ID nào trong 4
  module + camera extension. Archetype chọn bằng từ vựng chung;
  biển hiệu chỉ từ data; period rule là công nghệ chung.
- Proof script (`make_proofs_B.py`) đọc dữ liệu Ep1 thật
  (scene_package + trait block) để làm before/after — đó là dữ
  liệu test, không phải code engine; engine không biết gì về Ep1.
- `proof staging` (Hitler x=-0.8, soldier x=+0.8) chỉ tồn tại
  trong proof/coverage note, có ghi chú rõ; engine nhận staging
  qua tham số `scene`.
- Sentinel nội bộ `"BACK"` trong `_build_trench` để xoay bao cát
  tường cuối — là chi tiết builder, không phải hardcode nội dung.

## 9. GIỚI HẠN — NÓI THẲNG

- Đây là renderer chiếu 2D (box/prism/blob qua PerspectiveCamera),
  KHÔNG phải mesh 3D. Tán cây/khói/mái vòm là blob phẳng có chủ
  đích. Đường 3D thật vẫn là Motion Canvas + Three.js.
- Khói trench vẫn đọc như "bong bóng xám" ở cỡ nhỏ — blob smoke
  là stylization, cần particle/VFX thật nếu muốn hơn.
- Ground grid là gợi ý bề mặt, chưa phải texture đá lát/ván thật.
- Pediment palace: mặt tam giác trước đọc như mái phẳng từ eye
  level (đúng hình học, nhưng ít "điêu khắc" hơn mong muốn).
- High_angle establishing theo đúng directive SC01_SH01 cho frame
  ~80% đất — đó là điều directive yêu cầu; default eye_level
  (R3) mới là establishing đọc được. Planner/ATLAS quyết định có
  giữ explicit angle hay không; accounting ghi cả hai.
- Không có dataset biên 1914 verified nào được nhúng (lý do
  license + độ chính xác, xem §3). Map lịch sử thật cần Mai
  quyết định.
- Shadow cap chưa chạm tới video thật (product_renderer) — xem §7.2.
- Character staging cho OTS/SRS phải do ATLAS truyền lúc render;
  không có staging thì OTS mặc định phía +x.
- Chưa test trên Windows/Chrome; mọi proof chạy trên VM Linux này.

## 10. TEST

- Module mới: 75/75 tests pass (dotted-name):
  test_lighting 13, test_environment_v2 26, test_map_renderer 16,
  test_camera_composition 20.
- Full suite `python3 -m unittest discover -s ai_clip_studio/tests`
  (chạy cuối 2026-11-12 ~13:5x): **1326 tests, 1 failure — KHÔNG
  thuộc phạm vi B.** Failure duy nhất:
  `test_trait_derivation.TestSyncWithEngine.test_primitives_match_registry`
  — Subagent A đã thêm 17 primitive mới vào engine registry
  (`sit_at_desk`, `stand_from_chair`, `pick_up`, `open_wallet`,
  `close_wallet`, `hold_pen`, `write_on_paper`, `sign_document`,
  `hand_over`, `walk_mud`, `carry_bag`, `look_at_point`,
  `react_event`, `raise_hand`, `put_away`, `breathe`, `head_tilt`)
  nhưng `PRIMITIVE_NAMES` trong trait_derivation chưa sync kịp
  (công việc đang làm của A, thuộc file của A — B không sửa).
  Cả 75 test của B đều pass trong lần chạy full này.
- Không có test nào của B đọc/ghi jobs/, server, hay affiliate.
