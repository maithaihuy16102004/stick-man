# BÁO CÁO BÀN GIAO — AI AFFILIATE STUDIO (SHOPEE EDITION)

Ngày: 2026-11-12. Điều phối tích hợp: ATLAS (điều phối viên tích hợp).
Phạm vi báo cáo: tích hợp Giai đoạn 1 (Stage 1) — nối hai nửa Phase 1
(Subagent A: xử lý hình ảnh/video; Subagent B: giao diện/ngôn ngữ/âm
thanh) thành hệ thống chạy được đầu-cuối, kiểm chứng bằng video thật.

## Kết luận tổng thể (nói thẳng)

- **Luồng tích hợp CHẠY ĐƯỢC:** 12 bước chạy đầu-cuối trên fixture
  tổng hợp bằng lệnh gọi module trực tiếp (không qua server), xuất
  được video TikTok 1080x1920 thật, đã kiểm chứng bằng ffprobe và xem
  frame thật.
- **QA KHÔNG ĐẠT:** QA phía B FAIL 1/26 kiểm tra (`smooth_fades` —
  trường hợp biên của kiểm tra, không phải lỗi âm thanh), và xem frame
  thật phát hiện **1 lỗi hình ảnh: chữ quảng cáo trượt (moving text)
  bị mờ không hết ở t=4.5s** (xem §9). Không có Creative PASS.
- **Video Douyin thật CHƯA LÀM ĐƯỢC:** không tải được video về
  (yt-dlp bị chặn, cần cookie — cookie bị cấm). Xem §13.
- **Gắn lên server (Stage 2) CHƯA LÀM:** đang chờ ATLAS cho phép,
  vì nhóm V1 đang nối dây `server.py` cho video Ep1. Giao diện
  link-paste đã viết xong nhưng chưa gắn — **chưa có ảnh chụp màn
  hình giao diện thật** (nói rõ, không dựng ảnh giả).
- **Chưa có Master, chưa push GitHub** (module này cấm push khi chưa
  có phê duyệt rõ ràng của Mai).

## 1. Luồng đã xác nhận (Mai, 2026-11-12 09:59)

Dán link Douyin (người bán đã cho phép) → cổng kiểm tra quyền →
tải video → Gemini dịch bám sát nghĩa gốc → lồng tiếng hài hước →
xuất video. **Dán link là đầu vào CHÍNH, tải file lên là phụ.**
Giao diện và code đều giữ thứ tự này.

## 2. Tính năng đã triển khai

### 2.1. Nửa A — xử lý hình ảnh/video (Phase 1, đã kiểm chứng)

`ai_clip_studio/affiliate/video/`: probe (ffprobe + SHA-256), phân
tích (cắt cảnh/tĩnh lặng/chuyển động/ watermark), OCR (adapter
PaddleOCR + RapidOCR, theo dõi, phân loại, hàng đợi duyệt, cổng phê
duyệt), thay thế chữ (overlay/blur/crop/mask/inpaint + SubtitleSlot),
biến đổi (21 phép biến đổi có kiểm chứng, cảnh báo an toàn khi lật),
xuất (TikTok/Facebook/Master, một lượt mã hoá, cổng quyền trước),
QA video, ingest (cổng quyền trước mọi truy cập mạng, trình tải
được tiêm vào, kho lưu trữ bất biến theo checksum).

### 2.2. Nửa B — giao diện/ngôn ngữ/âm thanh (Phase 1, đã kiểm chứng)

`ai_clip_studio/affiliate/`: schema AFFILIATE_PROJECT_V1 + validator
(AFF001–AFF024 + mã cổng), sản phẩm (chỉ sự thật do người dùng nhập),
nguồn media, ASR tiếng Trung (faster-whisper + nhãn người nói),
dịch (Gemini 3 chế độ × 2 phong cách + fallback có nhãn), sinh kịch
bản (4 biến thể gồm `dubbed_translation` + vòng phê duyệt), giọng
đọc (preset + giọng theo người nói, TTS thật), timeline âm thanh +
trộn, phụ đề ASS/SRT + vùng an toàn, gói marketing, QA (dịch/giọng/
phụ đề/âm thanh/thương mại), kho dự án JSON, API gắn sẵn, giao diện
tiếng Việt một trang, 5 tài liệu, patch Next.js 02.

### 2.3. Tích hợp Stage 1 (mới, trong đợt này)

- **Keo nối lát cắt dọc** `affiliate/pipeline_run.py` (mới, 784
  dòng): chỉ điều phối, gọi hàm của A/B, không sao chép logic.
  Chạy 12 bước đầu-cuối bằng lệnh gọi trực tiếp, có CLI tái chạy.
- **Provider seams** `affiliate/providers.py` (mới, 940 dòng):
  4 seam có giao diện tài liệu hoá (`Downloader`, `OCREngine`,
  `TTSProvider`, `GeminiClient` dạng Protocol + adapter mỏng +
  registry + fake cho test). Không sao chép logic OCR/TTS/Gemini.
  Seam tải xuống **không có hỗ trợ cookie/thông tin đăng nhập, theo
  thiết kế**.
- **Đầu vào dán link** `affiliate/link_input.py` (mới, 487 dòng):
  khối HTML dán link nổi bật (tiếng Việt, ô URL lớn, chọn quyền
  4 giá trị, checkbox xác nhận quyền thương mại, nút "Dán link và
  tải video", vùng trạng thái, ghi chú tải file là phụ) +
  `handle_link_submit` ép thứ tự: kiểm tra URL (400) → tra dự án
  (404) → **cổng quyền TRƯỚC (403, chưa hề gọi trình tải)** →
  `ingest_source` với trình tải được tiêm → ánh xạ lỗi trung thực
  → thành công thì tạo `SourceVideo` thật cho pipeline hiện có.
  Endpoint mới: `POST /api/affiliate/projects/{id}/link-fetch`.
  Cách gắn Stage 2 được ghi chính xác trong báo cáo link-input
  (chưa áp dụng).
- **Patch Next.js 03** `frontend_patches/03-link-paste-input.patch`:
  cùng khối dán link cho trang affiliate Next.js, theo mẫu của
  patch 02; đã kiểm chứng `git apply --check` trên bản sao mới của
  `c4832c8` sau khi áp patch 02 + kiểm tra cú pháp TSX bằng esbuild.
  `npm run build` đầy đủ vẫn cần máy Windows của Mai.
- **Thư mục Drive** `AI_AFFILIATE_STUDIO` + 9 thư mục con theo §26
  (xem §12).
- **Tài liệu kiến trúc** `docs/AFFILIATE_STUDIO_ARCHITECTURE.md`
  viết lại theo cấu trúc cuối cùng: bản đồ module đầy đủ, 4 seam +
  quy trình bật Gemini thật (đổi default registry duy nhất), luồng
  dữ liệu, bảng API + cách gắn Stage 2, backlog tái cấu trúc
  D1–D3/S1–S10, ghi chú môi trường, giới hạn.

### 2.4. Quy tắc đứng của Mai — đã thực thi trong code

- Cổng quyền: từ chối UNKNOWN/chưa xác nhận **trước mọi lệnh gọi
  mạng** (test khẳng định số lần gọi trình tải giả = 0) và trước
  xuất file (403).
- Không xoá watermark/quyền tác giả; nhãn/thương hiệu/quyền tác giả
  được giữ, trừ khi có quyền + phê duyệt rõ ràng.
- Mirror TẮT mặc định, kèm cảnh báo nhãn/logo.
- Không bịa giá/tuyên bố/chứng thực/link. Gói marketing ghi
  `facts_source=user_input_only`; thông tin sản phẩm + link affiliate
  đang là MISSING (chờ Mai).
- Dịch bám sát nghĩa gốc; phong cách hài hước/viral/review chỉ ở
  cách dùng từ, không ở sự thật. Lồng tiếng theo từng người nói
  (nhãn người nói chảy ASR → dịch → kịch bản → giọng).
- Chữ Trung trên màn hình: MỜ vùng chữ rồi PHỦ phụ đề tiếng Việt
  lên trên (`blur_and_subtitle` là mặc định).

## 3. Thay đổi kiến trúc

Xem `docs/AFFILIATE_STUDIO_ARCHITECTURE.md` (nguồn duy nhất). Tóm tắt:
ranh giới A/B giữ sạch (A: điểm ảnh; B: ngôn ngữ/âm thanh); keo nối
mỏng, chỉ điều phối; 4 provider seam có giao diện + registry; export
profile theo cấu hình (preset dữ liệu); mỗi module có test riêng.
Quy tắc "URL chỉ ghi nguồn, không bao giờ tải" của bản nháp Phase 1
đã được thay bằng luồng dán link có cổng kiểm tra theo xác nhận của
Mai ngày 09:59.

## 4. File đã tạo / đã sửa

**Mới trong đợt tích hợp (không sửa file hiện có):**

| File | Nội dung |
|---|---|
| `ai_clip_studio/affiliate/pipeline_run.py` | keo nối lát cắt dọc + CLI |
| `ai_clip_studio/affiliate/providers.py` | 4 provider seam + registry + fake |
| `ai_clip_studio/affiliate/link_input.py` | khối dán link + handler có cổng |
| `ai_clip_studio/tests/test_affiliate_providers.py` | 25 test seam/registry |
| `ai_clip_studio/tests/test_affiliate_link_input.py` | 25 test đầu vào link |
| `ai_clip_studio/frontend_patches/03-link-paste-input.patch` | patch Next.js 03 |
| `acceptance_loop/affiliate_integration/SLICE_REPORT.md` | báo cáo lát cắt |
| `acceptance_loop/affiliate_integration/LINK_INPUT_REPORT.md` | báo cáo link-input |
| `acceptance_loop/affiliate_integration/douyin_fetch_result.md` | kết quả tải Douyin |
| `acceptance_loop/affiliate_integration/drive_folders.json` | ID thư mục Drive |
| `acceptance_loop/affiliate_integration/slice_job/` | toàn bộ artifact lát cắt |
| `acceptance_loop/BAO_CAO_AFFILIATE_STUDIO.md` | báo cáo này |

**Sửa duy nhất theo yêu cầu rõ ràng:** `docs/AFFILIATE_STUDIO_ARCHITECTURE.md`
(viết lại theo cấu trúc cuối cùng). **Không sửa** `server.py`,
`product_flow.py`, pipeline, animation, renderer, camera, V1, hay
bất kỳ module A/B nào. Không khởi động lại server :8788. Không push
GitHub. `video-upstream/` không động tới.

## 5. Phụ thuộc đã cài đặt

- **yt-dlp 2026.10.26** trong venv riêng `~/workspace/.venvs/ytdlp`
  (mới cài trong đợt này; môi trường trước đó không có yt-dlp).
- Đã có sẵn từ trước, dùng lại: `~/workspace/.venvs/affiliate_cv`
  (opencv-headless 5.0.0, rapidocr-onnxruntime 1.4.4),
  `~/workspace/.venvs/whisper` (faster-whisper 1.2.1),
  FFmpeg 8.1.2, `/opt/hatch/bin/tts`.
- **Không cài:** PaddleOCR (nặng, chưa thử — adapter viết sẵn chưa
  được kiểm chứng), pyannote.audio (chưa có — chỉ nhãn người nói
  thủ công), VieNeu (vắng — dùng TTS CLI qua seam preset).

## 6. Test thực tế đã chạy (số liệu thật)

- **Toàn bộ test affiliate: 318/318 ĐẠT**, điều phối viên chạy lại
  độc lập (`python3 -m unittest discover -s ai_clip_studio/tests -p
  "test_affiliate*.py"`, 164.8s, OK) — gồm 268 test Phase 1
  (121 A + 147 B) + 50 test tích hợp mới (25 seam + 25 link-input).
  Không lỗi, không hồi quy.
- **Lát cắt dọc:** 12/12 bước chạy thật trên fixture (xem §7–§10).
- **Patch Next.js:** `git apply --check` đạt cho patch 02 rồi patch
  03 trên bản sao scratch (điều phối viên kiểm chứng lại); kiểm tra
  cú pháp TSX bằng esbuild đạt. Chưa chạy `npm run build`.
- **Cổng quyền:** test khẳng định từ chối trước khi gọi trình tải
  (0 lần gọi), SELLER_AUTHORIZED + đã xác nhận thì qua cổng.
- **Không test nào chạm mạng** (trừ 2 lần thử tải Douyin, xem §13).

## 7. Video đầu ra thật (lát cắt dọc)

File: `affiliate_slice_tiktok.mp4` — xuất từ fixture tổng hợp
(`fixture.mp4`, 1280x720, 9.0s, 3 cảnh, phụ đề/phần quảng cáo/nhãn/
watermark tiếng Trung + âm thanh tone/tĩnh lặng).

| Thuộc tính | Đo được (ffprobe, điều phối viên kiểm chứng lại) |
|---|---|
| Phân giải / tỷ lệ | 1080x1920, 9:16 |
| FPS | 30.000 (giữ fps nguồn) |
| Codec | H.264 + AAC 48 kHz ~124 kbps |
| Thời lượng | 9.000 s |
| CRF / faststart | CRF 18, moov@36 < mdat@11212 |
| Kích thước | 436,543 byte |
| SHA-256 | `756114bc38e30c832d2a87a308582c12b5a3afce44cf65876452b7fd5dca0312` |
| Số lượt mã hoá | 2 (xem §10 — thiếu seam S1) |

Drive: 06_DRAFT `1acVmkhUA6yKcVSO2RwtaJ_P25ifDiXJ-`,
08_EXPORT `1Y0s03IdgsXAZWz0nS-tNBrA95OX-VUPy` (cùng file, SHA giống
hệt, ID khác nhau — bản draft chính là bản xuất cuối của lát cắt).
Nguồn bất biến: SHA-256 `711d4047…` khớp bản gốc, bản gốc không bị
sửa. Điều phối viên đã kiểm chứng lại ffprobe + SHA + faststart và
xem 3 frame thật.

## 8. So sánh trước/sau (xem frame thật)

"Trước" theo ground truth của fixture (manifest + ảnh preview của
Phase 1 A); "sau" là 3 frame điều phối viên tự trích và xem từ video
xuất:

| Thời điểm | Trước | Sau (đã xem) |
|---|---|---|
| t=1.0s (cảnh 1) | Phụ đề Trung `这款收纳盒非常实用` rõ | Dải phụ đề Trung mờ không đọc được; phụ đề Việt "Chiếc hộp đựng đồ này rất tiện dụng" hiện rõ, dấu đúng; watermark `SYNTHETIC 样品` + thẻ cảnh giữ nguyên, sắc nét; hộp sản phẩm nguyên vẹn. TỐT. |
| t=4.5s (cảnh 2) | Quảng cáo trượt `限时优惠` | **LỖI: `限时优` vẫn đọc được**, chỉ ký tự cuối bị mờ — quảng cáo đã trượt khỏi hộp mờ tĩnh giữa đoạn. Không có phụ đề Việt ở đúng thời điểm này là ĐÚNG (khoảng nghỉ giữa 2 câu). Xem §9 (S9). |
| t=7.5s (cảnh 3) | Nhãn `净含量：500ml` + phụ đề Trung | Nhãn giữ nguyên, đọc được (đúng — track được bảo vệ); dải phụ đề mờ; watermark giữ nguyên. TỐT. |

## 9. Kết quả OCR (RapidOCR thật)

Chạy trong venv `affiliate_cv`, lấy mẫu 1 fps. PaddleOCR không được
dùng (chưa cài; adapter chưa kiểm chứng). **8 track, 0 track bị loại
do nhấp nháy**, độ tin cậy 0.98–1.00:

| Track | Thời gian | Loại | Chữ | Conf |
|---|---|---|---|---|
| txt-001 | 0–3s | SUBTITLE | 这款收纳盒非常实用 | 0.9968 |
| txt-002 | 0–9s | WATERMARK | SYNTHETICFIXTURE-SCENE2 | 0.9836 |
| txt-003 | 0–9s | WATERMARK | SYNTHETIC样品 | 0.9954 |
| txt-004/005/006 | 3–4/4–5/5–6s | PROMOTIONAL_OVERLAY ×3 | 限时优惠 (3 mảnh) | 0.9966/0.9965/0.9956 |
| txt-007 | 6–9s | PRODUCT_LABEL | 净含量：500ml | 0.9969 |
| txt-008 | 6–9s | SUBTITLE | 质量很好，值得购买 | 0.9973 |

Hàng đợi duyệt: 6 vùng. Quảng cáo trượt nhanh tách thành 3 track
mảnh ở 1 fps (hộp không chồng nhau giữa các mẫu) — nguyên nhân trực
tiếp của lỗi t=4.5s. **Phải sửa S9** (lấy mẫu dày hơn + hộp mờ bám
theo chuyển động + QA OCR lại video xuất) trước khi tin tưởng độ phủ
mờ trên video Douyin thật, nơi chữ động rất phổ biến.

## 10. Kết quả dịch, giọng đọc, xuất file

**Dịch:** không có key Gemini. Fallback đã thăm dò trước: trả về
0 đoạn dịch + `needs_human_review=True` (không dùng làm bản dịch).
Bản dịch dùng trong lát cắt là bản ghi **human_review** (ghi rõ
`engine=human_review`, KHÔNG phải đầu ra Gemini), 3 câu bám sát
nghĩa gốc, không thêm thắt hài hước, không đổi sự thật:

- 这款收纳盒非常实用 → "Chiếc hộp đựng đồ này rất tiện dụng" (0–3s)
- 限时优惠 → "Ưu đãi có thời hạn" (3–6s, 3 mảnh gộp 1)
- 质量很好，值得购买 → "Chất lượng rất tốt, đáng mua" (6–9s)

Nhãn sản phẩm không dịch để lồng tiếng (track được giữ). Kịch bản
`dubbed_translation` 3 đoạn, phê duyệt rõ ràng trong code, hash
snapshot lúc phê duyệt đã ghi. Giọng hài hước/viral cho video Douyin
cần key Gemini thật (qua connector) + dịch Gemini.

**ASR:** âm thanh fixture (tone/tĩnh lặng) → `has_speech=False`,
0 đoạn, không bịa lời. File demo tiếng Trung riêng → `zh` @ 1.0,
`留產品非常好用,大家可以看一下` (mấy ký tự đầu nghe sai, giống
Phase 1 B đã đo; phần còn lại đúng). Không có diarization
(pyannote vắng); không bịa người nói.

**Giọng đọc:** một người dẫn, preset `female_review`
(`avocado_v2:paloma`) qua `tts_cli_provider` (VieNeu vắng). Thời
lượng đo thật: 2.232s / 1.440s / 2.088s. Lời dẫn 6.76s vừa trong
9.0s phim, không cắt, không tăng tốc. Mix `REPLACE_ALL` (âm thanh
gốc là tone tổng hợp nên loại bỏ là đúng), dài 9.0s = timeline,
tối đa −10.7 dB, không vỡ. Không nhạc (không có nhạc được phép),
không SFX. **Kiểm tra phát âm bằng tai: PENDING — chưa ai nghe.**

**Xuất file:** lượt 1 `export_video` (mờ + reframe blur-fill, CRF 18,
faststart, 23.16s mã hoá); lượt 2 (giải pháp tạm vì thiếu seam S1:
`export_video` không nhận đường dẫn ASS hay file mix) đốt phụ đề ASS
+ ghép mix WAV, cùng preset (CRF 18, AAC 192k/48kHz, faststart,
bt709). Không upscale (reframe letterbox, hệ số scale ≤ 1).

**QA:** Video QA 8 PASS / 3 PENDING / 0 FAIL (PENDING: khung đông
cứng 3 đoạn/3.77s do cảnh tĩnh của fixture; sharpness/blockiness là
proxy, không ngưỡng). QA phía B 25/26, **FAIL duy nhất
`smooth_fades`**: hai cửa sổ cuối đều ở sàn tĩnh lặng −91.0 dB (lời
dẫn hết ở 6.76s) nên phép so `<` nghiêm ngặt thất bại trên hai giá
trị tĩnh lặng bằng nhau — lỗi ở kiểm tra (S8), không phải lỗi âm
thanh; mix có fade thật, fade-in đã đạt. Không sửa code QA trong
Stage 1. Creative QA: REVIEW_REQUIRED. Không điểm số bịa.

**Gói marketing:** `facts_source=user_input_only`, tên sản phẩm là
placeholder `[THÔNG TIN SẢN PHẨM CHƯA CUNG CẤP]`,
`affiliate_link: null`, hashtag chung chung, CTA trung tính, không
có disclosure (không có link), 0 phát hiện bịa tuyên bố,
`auto_publish: false`. Gói này KHÔNG được đăng nguyên trạng — chỉ
dùng được sau khi Mai cung cấp thông tin sản phẩm + link thật.

## 11. Tính năng chưa kiểm chứng bằng nội dung thật

- Lồng tiếng theo từng nhân vật với lời nói thật (ASR → người nói →
  giọng): code đã xong (Phase 1 B) nhưng fixture không có lời nói/
  mặt/nhiều người nói nên chưa được thử. Cần video Douyin thật.
- Dịch Gemini thật + phong cách hài hước/viral: cần key (qua
  connector).
- Gắn server + điều hướng hai chế độ + API export 501 → nối render:
  Stage 2, chờ go-ahead.
- Giao diện Next.js: chỉ kiểm chứng `git apply --check` + cú pháp
  TSX; `npm run build` cần máy Windows của Mai.

## 12. Link Drive (đã kiểm chứng ID + thư mục cha + kích thước)

Thư mục gốc `AI_AFFILIATE_STUDIO`: `1UwhjOZZ6tiZdNmeHmRKjbVIUa5tnY750`
(trong thư mục gốc `1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm`).

| Thư mục con | ID |
|---|---|
| 01_SOURCE | `1Xzy1MvyiTrKhKAXlk2R2hp_FcAF7hvGy` |
| 02_ANALYSIS | `1WTNZQANZfMk3SCLM_UloqYsFltpLQ40y` |
| 03_SCRIPT | `1Pxwi5k45uZ9w4Y21Laqw8v3H1l8xRxIc` |
| 04_AUDIO | `1mJUefo2gqsadHI2GApfT679lpG1-KkIo` |
| 05_PREVIEW | `1OP-idJP0mq6m34ckF6J6iGi4vl3jXvD8` |
| 06_DRAFT | `10mXOD7EjmSspXeCmIjWFg0VJOJYbe941` |
| 07_QA_REPORTS | `1mXnfTo-1diFGQ9nIxgL8ExJ-Smkc5bNu` |
| 08_EXPORT | `1B9ZDCqwmCyep6i4jGFFCmcgo8hN7hscg` |
| 09_MARKETING_PACKAGE | `13S0VtkADmmZRy-0vWVhxTk4BhTyK-2N7` |

17 file lát cắt đã tải lên và kiểm chứng (điều phối viên kiểm chứng
điểm 5 file: 2 MP4, báo cáo QA, báo cáo lát cắt, gói marketing):

| Thư mục | File | Drive ID |
|---|---|---|
| 01_SOURCE | intake_manifest.json | `1ZRrAHql-nqwoRMKQmuJhajeOIkp9uyMU` |
| 01_SOURCE | fixture.mp4 | `1qWsied67lndrHkcli-gZ8qvLx4_y_L6e` |
| 02_ANALYSIS | analysis_report.json | `1oJ55wa54-q7oUs1KMBZY5b2M71lcdUm9` |
| 02_ANALYSIS | ocr_result.json | `1jCWA7gongTiA3SsqVDaJ8c7f6CotvDXK` |
| 03_SCRIPT | translation_records.json | `1iQ4BXjNESjBFlIBepZ8rfEgV9wRbpRWG` |
| 03_SCRIPT | approved_script.json | `1JU2AorRRkZWdM34lgkEZ2PfWV5wtNP9E` |
| 03_SCRIPT | captions.ass | `1CKlkIkdqR8aLBlFbo4cK9X5Kz3feh34c` |
| 03_SCRIPT | captions.srt | `1QvdRWbA7bt_UIqePazoXjI3oIaDK1GI5` |
| 04_AUDIO | voice_stem.wav | `1iARD6vVJLUzdfCcDcOabB4yDYYPkZnSp` |
| 04_AUDIO | mix.wav | `1llzDECAJUBM4QuG4Atl6zzlqDOG3q10H` |
| 05_PREVIEW | preview_frame.jpg | `1d7g5RtKF_11G89wKgweHcUxwhAvMEPDf` |
| 06_DRAFT | affiliate_slice_tiktok.mp4 | `1acVmkhUA6yKcVSO2RwtaJ_P25ifDiXJ-` |
| 07_QA_REPORTS | qa_report.json | `1P_rnfq1u42dGk7LxeIbU2QTpc-zF9Fqi` |
| 07_QA_REPORTS | SLICE_REPORT.md | `1qTypnm5NfAWKUp6iW_6UeojunOwMEFSS` |
| 07_QA_REPORTS | job_manifest.json | `1uuUNZS7sH_3i0t0wWA_3uT6vHjPyIrdh` |
| 08_EXPORT | affiliate_slice_tiktok.mp4 | `1Y0s03IdgsXAZWz0nS-tNBrA95OX-VUPy` |
| 09_MARKETING_PACKAGE | marketing_package.json | `17d7_8YYZ0oDBXbdpjYlioUSk6k2QW6d8` |

Báo cáo này cũng được tải lên 07_QA_REPORTS (xem chân trang bản
local để biết ID).

## 13. Blocker còn lại

1. **Không tải được video Douyin** (aweme_id 7698375090295314417,
   SELLER_AUTHORIZED, Mai xác nhận 09:34). Hai lần thử bằng yt-dlp
   2026.10.26, không cookie, không thủ thuật:
   - Link chia sẻ `so.douyin.com/...`: `ERROR: Unsupported URL`
     (extractor generic).
   - Link chuẩn `www.douyin.com/video/7698375090295314417`:
     `ERROR: [Douyin] Fresh cookies (not necessarily logged in) are
     needed` — cần cookie, mà cookie bị cấm nên DỪNG.
   Toàn văn lỗi ghi trong `douyin_fetch_result.md`. Hướng còn lại:
   (a) ATLAS sắp xếp tải bằng trình duyệt trực tiếp, hoặc (b) Mai
   gửi file video trực tiếp. **Cho tới khi có file, video Douyin
   thật không thể chạy.**
2. **Chưa có key Gemini.** Mọi bản dịch/kịch bản vẫn là fallback có
   nhãn hoặc human_review. Khi Mai lưu key qua link truy cập API an
   toàn, ATLAS nối backend theo tài liệu connector; code chỉ cần đổi
   default registry `labelled_unavailable` → `translation_adapter`.
3. **Lỗi mờ chữ động (S9).** Xem §8–§9. Phải sửa trước video Douyin.
4. **Stage 2 chưa được phép.** Gắn API/UI + điều hướng hai chế độ +
   nối render vào endpoint export + kiểm tra hồi quy Story Studio
   448/448 — chờ ATLAS go-ahead sau khi dây V1 lên server xong.
5. **Chưa có thông tin sản phẩm + link Shopee Affiliate** cho video
   test. Gói marketing đang là placeholder; không bịa.

## 14. Giới hạn đã biết

- PaddleOCR chưa cài (adapter chưa kiểm chứng); RapidOCR là mặc
  định đã chứng minh. Không nhận diện mặt (thiếu cascade XML);
  không nhận diện tay; độ hiển thị sản phẩm là heuristic có nhãn.
- Không có diarization tự động (pyannote vắng) — nhãn người nói
  thủ công.
- VieNeu vắng — TTS qua CLI; giọng VieNeu thật áp dụng trên máy
  của Mai qua seam preset.
- Không có nhạc được phép — mix chỉ có giọng. Không SFX trong lát
  cắt. Mã hoá CPU (không GPU).
- Xuất 2 lượt (thiếu seam S1). Phụ đề ASS đặt theo vùng an toàn,
  không theo hộp SubtitleSlot (S7). Timeline bỏ qua cửa sổ thời
  gian lồng tiếng gốc (S4). Hash snapshot đổi sau TTS (S5). Hai
  đường intake (S10). Trùng lặp D1–D3 chưa dọn. Chi tiết + vị trí
  chính xác trong tài liệu kiến trúc (§ "Refactor backlog").
- Test case §28 của chỉ thị: mới chạy TEST 01 dạng fixture tổng
  hợp (phụ đề tĩnh + quảng cáo trượt + nhãn + watermark). Các test
  02–10 (chữ động thật, không lời nói, mirror + bao bì bất đối
  xứng, ngang → 9:16, nguồn thấp, nhiều demo, TTS dài hơn đoạn
  hình, batch có video lỗi, hồi quy Story Studio) chưa chạy —
  phần lớn cần video thật + Stage 2.

## 15. Ưu tiên tiếp theo (theo thứ tự)

1. Có file video Douyin (trình duyệt/ATLAS hoặc Mai gửi) → chạy
   video thật qua pipeline với đúng phong cách Douyin (dịch bám
   sát + hài hước, mờ chữ + phụ đề Việt, lồng tiếng theo nhân
   vật), sau khi sửa S9.
2. Sửa S9 (mờ chữ động) + S8 (kiểm tra fade) trước video thật.
3. Key Gemini qua connector → dịch/kịch bản thật, duyệt bản dịch
   trước TTS.
4. Stage 2 (khi ATLAS cho phép): gắn mount + điều hướng hai chế
   độ, nối render vào endpoint export, kiểm tra khói cả hai chế
   độ, hồi quy Story Studio 448/448.
5. Dọn backlog D1–D3/S1–S7/S10 theo tài liệu kiến trúc (sửa code
   hiện có — cần phê duyệt riêng vì Stage 1 cấm).
6. Mai cung cấp thông tin sản phẩm + link Shopee Affiliate → tạo
   lại gói marketing từ sự thật + disclosure.
7. Mai nghe kiểm tra phát âm + xem video → quyết định Creative.
   Không Master khi chưa có phê duyệt của Mai.
8. Chạy đủ test case §28 + batch + hồi quy Story Studio, rồi mới
   nói tới "hoàn thành".

---

*Báo cáo này chỉ nêu những gì đã đo/kiểm chứng được. Mọi giới hạn
đều ghi rõ; không có điểm Creative tự chấm, không có video nào
được tuyên bố đạt khi chưa qua xem/xét thật.*

## Chân trang chỉ có ở bản local

Báo cáo này đã tải lên 07_QA_REPORTS với Drive ID
`1NgLg-uSBrUWMMfRCJECFqEugx-xh-0hs` (đã kiểm chứng: đúng thư mục cha,
kích thước 24,589 byte khớp bản local). Bản tải lên không có chân
trang này, còn lại giống hệt.
