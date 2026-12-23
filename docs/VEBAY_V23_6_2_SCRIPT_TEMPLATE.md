# TEMPLATE MẪU CHUẨN VEBAY V23.6.2 (SAU CẬP NHẬT 28 FILE JSON & KHÓA SIZE ASSET)

* **Mã tập:** `EP_<CHU_DE>_<TEN_TAP>_V23_6_2`
* **Tiêu đề video:** **`<TIÊU ĐỀ BẮT MẮT, NGẮN GỌN, CHỮ HOA>`**
* **Thời lượng mục tiêu:** `~52–56 giây` (`7 shots`, `~175–190 chữ`, tốc độ giọng chính chủ **Phất Bậy** `3.0–3.5` từ/giây).
* **Khóa hệ thống bắt buộc:**
  * `render_spec`: `1080x1920`, **`fps: 60`** (khóa cứng `60fps` toàn hệ thống).
  * `map_lock`: `satellite_canonical` (`auto_globe_below_zoom: 5.8`, **0 đổi màu map**).
  * `metric_card_default`: `Split-Flap Counter` (`#0B1220` navy, viền `#F59E0B` 1px, số vàng cam `#F59E0B`).
  * `heading_lock`: `tangent_screen_bearing` (mọi phương tiện di chuyển xoay mũi chuẩn theo tiếp tuyến đường đi trên màn hình).
  * `xoa_nen_media`: `off` cho ảnh báo chí/tư liệu (giữ nguyên nét 100% trong `editorial_glass_card`).
  * `human_filter`: `strict_block` (**0** nhóm `Con người`, **0** `vnguoi`, **0** `nk`, **0** stickman).
  * `safe_zone`: `x: 8%–84%`, `y: 20%–68%`; `tracking_tolerance <= 2.0 px`.

---

## BẢNG KHÓA TỶ LỆ KÍCH THƯỚC ASSET (`ASSET_SIZE_LOCK` — CHỐNG TO QUÁ HOẶC NHỎ QUÁ)

*(Tính theo `%` chiều rộng khung hình `W` — `540px` preview / `1080px` master)*

| Loại Asset | Cảnh toàn / Trung (`zoom < 12.5`) | Cảnh cận (`zoom >= 12.5`) | Ghi chú chống khó chịu mắt |
| :--- | :---: | :---: | :--- |
| **Phương tiện động** (`may-bay-phan-luc`, `jetsu30`, `tank`, `tau-cho-hang`, `o-to-con`) | **`6% – 9% W`** | **`8% – 11% W`** | Kèm bóng đổ mềm `18–24px` dưới thân máy bay; tuyệt đối không to che kín sân bay hay bé dưới `5% W`. |
| **Công trình 3D `.GLB`** (`nha-ga-san-bay`, `cau-day-vang`, `benh-vien`, `hang-rao-bien-gioi`) | **`7% – 10% W`** | **`12% – 18% W`** | Neo cố định vào tọa độ thực, đặt lệch bên trái nếu bên phải có thẻ ảnh / `Split-Flap`. |
| **Ghim & Tâm ngắm** (`Ghim hologram`, `Ghim neon`, `Tâm ngắm`, `Ghim bảng tên`) | Icon `6% – 8% W` · Nhãn `<= 32% W` | Icon `7% – 9% W` · Nhãn `<= 34% W` | Tối đa `2` ghim/shot, cách nhau tối thiểu `18% H` để không bao giờ đè nhau. |
| **Thẻ số liệu / Ảnh báo chí** (`Split-Flap Counter`, `ca_congNghe`, `ca_vangKim`) | **`34% – 42% W`** | **`36% – 44% W`** | Tối đa **`1` thẻ/shot**, luôn đặt ở nửa phải Safe-Zone (`x: 44%–82%`). |

---

## KHUNG CẤU TRÚC KỊCH BẢN 7 SHOTS CHUẨN

### THUMBNAIL V2
* **Nền:** Quả địa cầu 3D hoặc bản đồ 3D (`satellite_canonical`) sáng rõ, đường tia/vùng khoanh nổi khối, gradient tối mượt nửa dưới.
* **Hero Text (tối đa 2 dòng, tối đa 8 từ tổng, tối đa 4 từ mỗi dòng; ưu tiên dễ đọc trên điện thoại):**
  * Dòng 1: **`<TỪ KHÓA HOOK CHÍNH>`** (`#FACC15`)
  * Dòng 2: **`<BỐI CẢNH / CON SỐ CHỐT>`** (`#FFFFFF`)

### TOÀN VĂN VOICE (`~175–190 chữ`)
> **SHOT_01 (Hook · 1.04x · +1.2 dB):** `<Câu hỏi nghịch lý hoặc con số gây tò mò chạm thẳng người xem trong 7 giây đầu>`
>
> **SHOT_02 (Story · 1.00x):** `<Bối cảnh địa lý rộng — KHÔNG bắt đầu bằng "Đó là...">`
>
> **SHOT_03 (Story · 1.00x):** `<Zoom vào thực địa/công trình chính — đặt model 3D .GLB + 1 thẻ ảnh/tư liệu>`
>
> **SHOT_04 (Story · 1.02x):** `<Diễn biến chuyển động — phương tiện chạy dọc tuyến hoặc vòng phong tỏa/radar>`
>
> **SHOT_05 (Climax · 1.02x):** `<Cú lật kỹ thuật / cao trào — kết hợp thời tiết hoặc hồ sơ/bằng chứng>`
>
> **SHOT_06 (Story · 1.01x · Hóm hỉnh tinh tế):** `<Chốt các con số biết nói bằng Split-Flap Counter + nhận xét sắc sảo>`
>
> **SHOT_07 (Finale · 0.96x):** `<Kết mở kích thích tranh luận — CẤM bắt đầu bằng "Theo bạn...?">`

### CÚ PHÁP TỪNG SHOT (AGENT PARSE TRỰC TIẾP)
* **`SHOT_0X` (`00:XX–00:XX`)** — `<Mô tả cảnh ngắn>`
  * **Camera:** `lat: ..., lon: ..., country_iso: ..., zoom: ... -> ..., camera_mode: ..., transition_in: ...`
  * **VO:** `"<Lời thoại chuẩn của Shot>"`
  * **Title (`hieu_ung_chu: <mã thật>`, font `Be Vietnam Pro`):** `<Dòng 1>` **`<Dòng 2>`**
  * **Asset thật (từ 28 JSON):**
    * `<Chủ quyền / Ranh giới (chỉ bật ở shot VN/Biển Đông)>`
    * **Model 3D `.GLB` / Đối tượng (`them_file_3d` / `doi_tuong`):** `<mã thật>` (`asset_size_ratio: ...% W`, `heading_lock: tangent_screen_bearing`)
    * **Tiện ích / Ghim (`tien_ich`):** `<mã thật>` (`asset_size_ratio: ...% W`)
    * **Thẻ số liệu / Callout (`bieu_do` / `call_out` / `templates`):** `<mã thật>` (`asset_size_ratio: ...% W`)
    * **Âm thanh (`am_thanh`):** `/sfx/SFX132/<nhóm>/<file>.wav`
