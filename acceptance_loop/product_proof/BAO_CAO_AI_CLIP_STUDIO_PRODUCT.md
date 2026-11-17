# BÁO CÁO — AI CLIP STUDIO: SẢN PHẨM TỔNG THỂ (UNIVERSAL PRODUCT)

**Ngày:** 2026-11-11 → 2026-11-12 (overnight)
**Người thực hiện:** Subagent B — Pipeline / Audio / Frontend Integration (agent f74d5f8c)
**Trạng thái:** xem mục Kết quả bên dưới — báo cáo trung thực, không tự chấm Creative PASS.

---

## 1. Luồng chuẩn ("luồng chuẩn" — Mai xác nhận 2026-11-11 22:54)

```
FRONTEND (product server http://127.0.0.1:8788 — UI 6 bước, xem mục 3)
[1] DÁN KỊCH BẢN → [2] PHÂN TÍCH SCRIPT (Gemini; fallback chỉ khi không có key,
     ghi nhãn rõ ràng) → [3] CẤU HÌNH VIDEO (16:9 1920×1080, vi-VN mặc định)
→ [4] STORYBOARD PREVIEW (ảnh thật từng shot, từ plan data)
→ [5] PREFLIGHT VALIDATION (universal — mọi kịch bản, không Episode01/Munich/Eiffel)
→ NHẤN TẠO DRAFT
        ↓
UNIVERSAL PRODUCTION PIPELINE (đúng thứ tự, đúng data handoff):
Script Snapshot → Scene Package → Character Design → Rig → Animation
→ Vietnamese TTS → Audio Timeline → SFX / Music → Subtitle → Renderer
→ FFmpeg → MP4 → Technical QA → Creative QA → Google Drive Upload
        ↓
[6] XEM VIDEO DRAFT → QA FAILED → SỬA VÀ RENDER (loop, tối đa 2 lần)
→ QA PASSED → NGƯỜI DÙNG DUYỆT → RENDER MASTER → GOOGLE DRIVE
```

Quy tắc: mọi bước đều thật (storyboard là ảnh render thật từ plan, preflight
kiểm tra plan thật, QA FAILED loop thật, Master chỉ sau khi người dùng duyệt
trong UI — không bao giờ tự động sau QA passed).

## 2. Cái gì là thật, cái gì là fallback

| Stage | Trạng thái | Ghi chú |
|---|---|---|
| Script Snapshot | THẬT | hash SHA-256 của script, hash chain trong ProductionRequest |
| Scene Package | THẬT (Gemini) | Gemini `gemini-3.5-flash-lite` / `gemini-flash-lite-latest` / `gemini-3.1-flash-lite` (fallback chain, retry khi 503). Key chỉ qua env `GEMINI_API_KEY`, không ghi file/log. Khi không có key: fallback planner có nhãn rõ `fallback` |
| Character Design | THẬT | PREMIUM_STICKMAN v4 (headRatio 0.34, Mai đã duyệt 2026-11-11 23:05) |
| Rig | THẬT | 12-joint rig, validation xương + tiếp xúc chân |
| Animation | THẬT | primitives của engine v8 (walk/run/kneel_pick/give/wave/idle/turn_to) |
| Vietnamese TTS | THẬT (thay thế) | `/opt/hatch/bin/tts` với `--language vi`. VieNeu chưa có trên VM này — xem mục 7 |
| Audio Timeline | THẬT | đo độ dài WAV thật, timeline kéo dài theo giọng, không cắt dòng cuối |
| SFX / Music | THẬT (rút gọn) | event theo cue thật, dedup, rain bed tổng hợp bằng ffmpeg (pink noise, lowpass 800 Hz, volume 0.10), fade-out 0.5 s, không kết thúc đột ngột |
| Subtitle | THẬT | tách cụm ngắn theo nhịp nói, tối đa 2 dòng, một cỡ chữ 64 px cố định |
| Renderer | THẬT (fallback) | code renderer frame-by-frame (12-joint rig, 24 fps). Motion Canvas + Three.js KHÔNG chạy được trên VM này (Chrome bị chặn bởi Hatch WebGL policy) — xem mục 7 |
| FFmpeg | THẬT | libx264 12M draft / 20M master, AAC 192k, `-t` đúng thời lượng |
| MP4 | THẬT | probe 1920×1080, 24 fps, H.264 + AAC, có audio |
| Technical QA | THẬT | TechnicalGate (timeline_sync, audio_not_cut, script_hash, frames_real, no_errors) |
| Creative QA | TRUNG THỰC — KHÔNG TỰ PASS | CreativeGate với scores None + evidence → `CREATIVE_REVIEW_REQUIRED` / `CREATIVE_REVIEW_PENDING`. Mai là người chấm cuối |
| Drive Upload | THẬT | upload + verify bằng `drive files get` (id, name, size, parents) |

## 3. Frontend → Backend

- **Product server** `ai_clip_studio/server.py` (stdlib, port 8788):
  `GET /` — UI 6 bước (paste → analyze → config → storyboard → preflight →
  TẠO DRAFT → xem draft → rerender / approve-master); `GET /health`;
  `POST /api/production/analyze`; `GET .../storyboard`;
  `POST /api/production/preflight` (validate plan thật);
  `POST /api/production/draft` (202 + chạy nền, tiến độ live theo từng stage);
  `GET /api/production/jobs/{id}` (+ artifacts, video với Range support);
  `POST .../rerender` (chỉ khi QA_FAILED/FAILED);
  `POST .../approve-master` (409 nếu draft chưa sẵn; chỉ sau duyệt);
  `POST .../retry-upload`.
- **Next.js frontend** (`sites/ai-clip-studio/`): patch 01 (universal preflight)
  đã `git apply --check` đạt trên bản sao upstream, CHƯA áp dụng/chạy thử trên
  máy thật; patch 02 (6-step flow) chưa viết — UI đang chạy là product server
  :8788. Mai chạy frontend trên máy Windows của mình; backend cần
  `GEMINI_API_KEY` trong environment ở đó.

## 4. Các lỗi đã sửa trong đợt này

1. **Timeline/TTS 15 s (V5.1 bug) — đã xác minh không còn trong code cải tiến:**
   `timeline.py`/`orchestrator.py` đo độ dài thật, không cap. Regression tests
   trong `tests/test_product_flow.py` (TestNoTruncation).
2. **Preflight voices bug:** server truyền voice ID (`avocado_v2:MAI_01`) làm
   `available_voices` trong khi `required_voices` là tên speaker → mọi script
   đều fail preflight. Sửa: resolve voice vi-VN theo từng speaker rồi truyền
   tên speaker.
3. **Parser:** dedup nhân vật (cast lặp lại mỗi cảnh); `CHARACTER_RE` nhận tên
   2 từ ("Bà Cụ", "Tay Buôn" trước đây bị rớt khỏi cast).
4. **Tốc độ render:** `render_frame` chạy GaussianBlur toàn khung cho ~30 box
   mỗi frame (~15 s/frame). Workaround trong product renderer (không sửa
   engine): background tĩnh render 1 lần/shot, shadow tile nhỏ blur sẵn,
   bỏ resize khi scale = 1.0, PNG `compress_level=1` → **~0.6 s/frame**
   (nhanh ~20×). Fix đúng thuộc về engine (Subagent A) — xem mục 7.
5. **Shot plan — một shot hành động cho MỖI cue (không phải một shot/cảnh):**
   trước đây 1 lead/cảnh chỉ chạy action đầu tiên (walk) nên bend_pick / board
   không bao giờ xuất hiện, và lead bị clamp 3.5 s làm video ngắn hơn timeline
   tới ~16 s (timeline_sync FAIL). Nay: split lead theo tỉ lệ
   `ACTION_LEAD_SECONDS`, tổng đúng bằng lead; line shot = voice + 0.35 s beat;
   video − timeline = **0.006 s** (tolerance 0.6 s). Tests TestShotPlanSync.
6. **Prop holder:** ví được theo dõi qua các shot (bend_pick → người nhặt giữ,
   give → người nhận giữ, put_away → cất đi), vẽ ở tay đúng người trong shot
   thoại; thêm verb `put_away` ("cất", "bỏ") cho `action_actor` (trước đây
   fallback sai sang nhân vật đầu tiên).
7. **Scene-cast visibility:** nhân vật chỉ xuất hiện từ cảnh đầu tiên họ nói
   hoặc hành động (Lan không còn đứng sẵn trong cảnh 1 trước khi chạy vào
   cảnh 2). Tests TestShotPlanSync.
8. **Tiến độ live:** job cập nhật từng stage qua callback `on_stage` (trước
   đây job hiển thị "queued, 0 stages" cho tới khi xong hẳn).
9. **FFmpeg mux (lỗi làm fail toàn bộ job v4 ở stage cuối):** lệnh mux dùng
   `-framerate 24` với `-f concat` — concat demuxer KHÔNG có option
   `-framerate` (đó là của image2) → ffmpeg báo "Option framerate not
   found". Sửa: mỗi ảnh cần directive `duration 0.041667`, file cuối lặp
   lại một lần, và `-r 24` ở phía output (không có nó, stream bị khai
   25 fps). Đã kiểm chứng bằng mux tay trên frames thật của job v4:
   1920×1080, H.264 + AAC, 75.88 s, r_frame_rate 24/1. Helper
   `build_concat_file()` + test TestConcatMux.
10. **Framing — safe_frame đẩy subject ra mép crop (lỗi engine, workaround
    ở product renderer):** `validate_framing` tính focus đã sửa bằng cách
    đặt mép crop trái = `need_l`, nên subject đơn ở slot trái bị đầu cắt
    ở mép trái (đo được: bend_pick medium, focus bị đẩy +498 px so với
    đầu). Product renderer giữ nguyên scale do safe_frame chọn, nhưng
    căn lại focus vào giữa cửa sổ required window rồi gọi `apply_camera`
    trực tiếp (test pixel-level: đầu không bị cắt). Engine gap cho
    Subagent A: corrected focus nên căn giữa required window.
11. **bend_pick không dùng object_insert:** insert 3.4× trên một subject
    đang quỳ cắt đầu; kneel là hành động toàn thân → medium.
12. **Server chết giữa chừng ở job v7 (không traceback):** job render xong
    1821 frames, server biến mất trong lúc mux (nghi OOM: cell giới hạn
    ~6 GB, ffmpeg x264 1080p + 4 render workers + camera test của Subagent A
    chạy song song). Mitigation: render workers 4 → 2, ffmpeg `-threads 2`.
    Cần theo dõi ở job v8 — nếu còn chết thì phải tách mux ra khỏi server
    process.
14. **Technical QA failed ở job v8 — `frames_rendered_real` (không phải do
    gate sai):** motion report có 1821 frames nhưng `round(75.97 s × 24)` =
    1823. Hai nguyên nhân thật: (a) mỗi shot làm tròn frame riêng nên tổng
    thiếu 2 frames; (b) video bị cắt ở cuối shot, bỏ luôn 0.5 s audio tail
    nên fade-out bị cắt ở âm lượng đầy — kết thúc đột ngột. Sửa đúng:
    frame count theo cumulative clock (tổng đúng bằng
    `round(duration×FPS)`), render thêm 12 frames tail giữ frame cuối,
    mux bằng image2 + symlinks (concat demuxer thêm 1 frame ma — đã
    kiểm chứng 240→240 frames, 24 fps). Không hề nới lỏng gate.
16. **V9 framing — đầu nhân vật bị cắt (KHÔNG phải lỗi thiết kế nhân
    vật):** xem trực tiếp các frame v9: bend_pick (shot 1), reaction
    (shot 13), give/take (shot 10/11), board (shot 19) đều cắt nửa trên
    của đầu. Nguyên nhân thật (trong code product, không phải engine):
    subject box truyền cho safe_frame dùng J["head"] — khớp đầu, tức
    TÂM vòng tròn đầu — làm head_y, trong khi validate_framing hiểu
    head_y là ĐỈNH của subject; đầu vẽ ra cao hơn khớp ~133 px
    (head_r) nên safe_frame tưởng vừa ở 1.6×/2.6×/3.4×. Sửa:
    head_y = head joint − head_r, half_w = max(tay, head_r+20); ghi
    applied_scale vào motion report. Test TestFramingHeadNotCut:
    FAIL khi chưa sửa, PASS khi đã sửa; full suite 21 tests pass.
    V10 re-render với fix này (job req mới, xem kết quả bên dưới).
17. **V9 give/take (moment 4) khó đọc:** shot 10 (object_insert) ví
    lơ lửng ngang tầm đầu, dính vào tường nhà; shot 11 Minh vẫn cầm
    ví ở hông. Chỉ shot 13 mới thấy Lan cầm ví — chuyển tay chỉ thấy
    ở before/after, không thấy trong hành động. (give_to arc của
    engine — xem mục engine gaps.)
19. **V10 — tất cả 21 shots về 1.0× (mất ngôn ngữ shot):** fix head_y
    đúng làm safe_frame bước xuống 1.0× cho mọi shot vì subject box
    luôn là toàn thân (~950 px) không vừa crop 1.6× (675 px). Sửa
    tiếp theo từng loại shot: close_up → box đầu của speaker,
    reaction → box đầu của cả hai, object_insert → box quanh ví
    (others chỉ là box đầu — tay cầm ví ĐƯỢC ở trong insert, còn
    đầu thì không được nửa cắt), medium/tracking → toàn thân.
    Đồng thời bỏ override re-centre của product (nó ghi đè focus
    của safe_frame và đưa đầu đã bị loại trở lại khung) — dùng
    safe_focus của engine trực tiếp. Test TestFramingHeadNotCut mở
    rộng: đầu không cắt + close_up/insert phải zoom thật (>1.0×);
    full suite 21 tests pass. V11 re-render với fix này.
21. **V11 kneel — áo khoác bị cắt ở x=0:** đầu đã đủ nhưng kneel lunge
    ~250 px về phía sau root (staging trái ~250 px) nên áo/lưng vượt
    mép trái (đo bằng pixel: jacket (46,95,163) x: 0–85). Sửa ở product:
    clamp staging của actor khi bend_pick vào [380, 1540] (prop đi theo
    ax+220) + subject box gồm cả chân (half_w lấy max cả khoảng cách
    chân–đầu). Test kneel mở rộng: jacket không chạm mép trái.
    V12 re-render với fix này.

## 5. Kết quả production tests

### TEST A — "CHIẾC VÍ TRONG MƯA" (ƯU TIÊN SỐ 1)

- Script: `~/workspace/acceptance_loop/test_chiec_vi_trong_mua/script.txt`
- Hash (SHA-256 thực của file, đính chính): `160b2acadb067aeb21f964c8627da38d635a108734655419f0d6022143d37952`
  (hash `d906c135…` trong ghi chú cũ là của bản script trước đó).
- 4 cảnh, 10 dòng thoại, Minh + Lan, mưa, trạm xe buýt.
- Planner: **Gemini thật** — v9/v10/v11/v12 đều dùng Gemini
  (`gemini-3.5-flash-lite` hoặc `gemini-flash-lite-latest`, xem job.json).
- Shot plan: 21 shots (11 action + 10 line), timeline 76.476 s (đo từ TTS thật).
- **Lịch sử chạy qua pipeline (luồng chuẩn, không render script riêng):**
  - v7: render xong 1821 frames nhưng server chết trong lúc mux (nghi OOM,
    không traceback) — không có MP4.
  - v8: MP4 57,027,499 B / 75.97 s nhưng **QA_FAILED** (`frames_rendered_real`:
    1821 frames vs `round(75.97×24)`=1823 — làm tròn từng shot + thiếu tail).
  - v9 (job `req_b41aeb9f0315`): MP4 57,105,992 B / 76.46 s, 1835 frames,
    **TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED**, Drive MP4
    `1UGEVBo2ZWxLAVXbwVDZtqzvo-7jQJ0qu`. Xem trực tiếp các frame: đầu bị cắt
    ở bend_pick / reaction / give / board (nguyên nhân: subject box dùng
    khớp đầu thay vì đỉnh đầu — xem mục 4.16).
  - v10 (job `req_cedc064d2e8b`): MP4 23,005,432 B / 76.46 s, 1835 frames,
    **TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED**, Drive MP4
    `1zF8XY5ZM7xRvxt15m-4nssCnPi7zoQ42`. Đầu không cắt nữa nhưng tất cả
    21 shots về 1.0× (mất ngôn ngữ shot — xem mục 4.19).
  - v11 (job `req_814b755d8820`): MP4 34,486,399 B / 76.46 s, 1835 frames,
    **TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED**, Drive MP4
    `1w9Oz4qlrJnOmIpTcKDWaA7LladrI9cT-`. Shot language trở lại:
    close_up 2.6× (2), reaction 1.6× (2), object_insert 2.6×/3.4× (2),
    medium/tracking 1.0×. Đầu không cắt; give insert thấy rõ ví.
    Còn lỗi: áo khoác Minh bị cắt ở x=0 trong shot bend_pick (kneel lunge
    vượt mép trái — xem mục 4.21).
  - v12 (job `req_f4cfa36ada2d` — **BẢN GIAO OVERNIGHT**): MP4
    34,706,058 B / 76.46 s, 1835 frames, **TECHNICAL_PASS /
    CREATIVE_REVIEW_REQUIRED**, Drive TEST MP4
    `1XbauE6p8EAkJMu0rKFY9hPNSoGEERtSG`. Kneel shot đo bằng pixel:
    face x 349–701 (đủ, trong khung), jacket min x = 82 (v11 là 0 —
    clamp staging có tác dụng), wallet visible. Shot language:
    close_up 2.6× (2), reaction 1.6× (2), object_insert 2.6×/3.4× (2),
    medium/tracking/establishing 1.0×. Giao vào OVERNIGHT (xem §8):
    04_DRAFT MP4 `1euF4oQgRg8X6ZR0iF5ezjwaFEj6uDQ0p` (34,706,058 B),
    01_SCRIPT (script.txt + script_hash.txt), 02_STORYBOARD (21 stills
    + contact sheet), 03_AUDIO (mix.wav + audio_plan.json + 10 voice
    wavs), 05_QA_REPORTS (QA_REPORT.md, manifest.json, renderer_info.json,
    job.json, scene_package.json, timeline.json); **06_MASTER TRỐNG**.
    Lưu ý: delivery gặp 2 lần Google 502 (transient, "try again in 30
    seconds") — đã retry idempotent (skip file đã có theo name+size)
    và xong hết; `deliver_project` gốc không retry — cần thêm retry
    vào uploader (xem §7).
- **Bản giao OVERNIGHT là v12** (điền số sau khi xong): MP4 ffprobe
  (1920×1080, 24 fps, 1835 frames, H.264+AAC), QA verdict, Drive IDs.
- **Timeline/TTS (kiểm chứng ở v9, giữ nguyên ở v10–v12 — cùng timeline):**
  timeline 76.476 s vs video 76.46 s (chênh 0.016 s); line 10 dài 9.432 s,
  RMS −18.96 dB ở 1.9 s cuối của file voice (câu cuối không bị cắt);
  mix 74.5–76.0 s RMS −20.30 dB (voice còn), tail 76.0–76.4 s RMS
  −40.20 dB (fade-out hoạt động). Subtitle line 10 có đủ 5 phrase, kết
  thúc bằng "hơn.". Lưu ý: faster-whisper trong venv lỗi
  (`av.container` — `metadata_errors`) nên chưa kiểm chứng từng từ bằng
  transcription ở vòng này; chỉ có bằng chứng RMS + subtitle.
- **Năm khoảnh khắc bắt buộc (xem trực tiếp frame v9/v11):**
  (1) Minh tránh vũng nước — ví nằm trên mép puddle, Minh quỳ bên cạnh,
  không bước vào ✓; (2) Minh cúi nhặt ví — kneel_pick, tay chạm ví ✓
  (v9 đầu cắt, v11 đầu đủ nhưng áo cắt ở mép trái — v12 sửa);
  (3) Lan chạy tới — run, tư thế chạy rõ ✓; (4) trao ví — give/take:
  v9 ví lơ lửng ngang đầu, v11 insert thấy rõ ví ở tay Minh, shot 13
  Lan cầm ví ✓ (chuyển tay thấy ở before/after; hành động trao vẫn
  có cung bay của engine); (5) Lan lên xe buýt — board: Lan đi tới
  cửa xe và đứng ở cửa xe ở shot sau ✓, nhưng xe đọc như tòa nhà
  (khối xanh + 3 cửa sổ vàng, bánh xe không nổi bật) — cần ATLAS/
  Subagent A đánh giá có cần làm xe rõ hơn không.
- QA chung: Technical PASS (video hợp lệ, timeline sync, frames thật,
  script hash khớp, tiếng Việt pass, 0 rig violations); Creative
  **CREATIVE_REVIEW_REQUIRED** (không tự PASS — Mai xem và chấm);
  Character Art **CHARACTER_ART_REVIEW_REQUIRED** (mặc dù Mai đã duyệt
  thiết kế nhân vật 23:05 — trạng thái này là của gate, không phải
  phủ định duyệt đó); `draft_passed_qa=false` (đúng — chưa có Creative
  PASS của người).

### TEST B — "EIFFEL" (tiếng Việt)

- KHÔNG chạy trong đêm nay: TEST A chiếm toàn bộ thời gian (v7–v12, 4 lần
  sửa framing + mux). Script đã sẵn:
  `~/workspace/acceptance_loop/product_proof/script_b_eiffel_vi.txt`
  (5 cảnh, 7 dòng, Lustig + Tay Buôn, tiếng Việt hoàn toàn — KHÔNG dùng
  bản tiếng Anh). Tính tổng thể của pipeline đã được chứng minh bằng
  test hai-scripts (xem §6) + TEST C smoke test trước đó; TEST B là
  việc tiếp theo khi có thời gian, không phải blocker của TEST A.

### TEST C — "CHIẾC Ô Đỏ" (unseen generalization)

- Script mới: `~/workspace/acceptance_loop/product_proof/script_a_chiec_o_do.txt`
  (An + Bà Cụ, 2 cảnh, 7 dòng). Chạy qua đúng cùng flow; bản chạy đầu (job
  `req_df70e45947ba`) dùng code renderer cũ (chậm, ~15 s/frame) nên đã dừng
  để dồn CPU cho TEST A; KHÔNG chạy lại trong đêm nay (cùng lý do TEST B).
  Tính tổng thể được chứng minh bằng test hai-scripts trong §6.

## 6. Tests

- Baseline: 296 (285 ai_clip_studio + 11 youtube_16x9), 0 fail.
- `tests/test_product_flow.py` — **21 tests, 0 fail** (chạy cuối 06:35):
  no-truncation (timeline >15 s, measured WAV drives timeline),
  planner labelling (fallback được gắn nhãn, `_merge` loại nội dung bịa),
  universal preflight (non-Episode01 pass), language gate (EN fail,
  không fallback voice EN), SFX dedup, shot-plan sync (timeline diff
  0.006 s), prop holder, visibility (chỉ xuất hiện sau khi được giới thiệu),
  two-scripts-same-pipeline render, concat/image2 mux exact (240→240),
  frame-count exact (cumulative clock + tail), framing head-not-cut
  (FAIL khi chưa sửa, PASS khi đã sửa — cả head_y lẫn per-type subject).
- Full suite (chạy lại 07:15): **ai_clip_studio 327 tests + youtube_16x9
  11 tests = 338 tests, 0 fail.** (Baseline 296; tăng do 21 product-flow
  tests mới + các test v9 của Subagent A.)

## 7. Còn hardcode theo kịch bản / cần làm tiếp

(a) `map_character` ưu tiên instance có sẵn của engine khi tên script trùng
    registry (minh/lan/lustig/officer) — generic builder cho tên khác; không
    có logic truyện nào phụ thuộc vào đó.
(b) Từ vựng prop/cue là generic nhưng nhỏ: ví (prop), puddle khi bend_pick,
    xe buýt khi có cue bus, biển hiệu PHỞ/CÀ PHÊ — engine chưa có hệ thống
    prop tổng quát.
(c) Từ vựng `location_keyword` của Gemini giới hạn: 3 landmark (great_wall,
    eiffel_tower, rainy_street) + street/generic.
(d) Motion Canvas / Three.js không chạy được trên VM này (Chrome bị chặn bởi
    Hatch WebGL policy); renderer đang dùng là code renderer fallback.
(e) VieNeu-TTS chưa có; đang dùng `/opt/hatch/bin/tts` thay thế.
(f) Frontend Next.js: patch 01 verified nhưng chưa áp dụng trên máy thật;
    patch 02 (6-step flow) chưa viết — UI đang chạy là product server :8788.
(g) Engine gaps (thuộc Subagent A, không sửa ở đây): `render_frame` blur
    toàn khung mỗi frame; `give_to` cho prop bay theo cung lên tới ngang đầu
    ở giữa handover (đỉnh cung ~y=285 trong still) — cần xem lại chiều cao
    điểm gặp nhau; `kneel_pick` vẫn bị cap hình học (đầu chỉ ~42% chiều cao
    đứng); `validate_framing` tính corrected focus đẩy subject ra mép crop
    (đã workaround ở product renderer, xem mục 4.10).
(h) QA v2: Creative QA không tự PASS — cần Mai xem video và chấm.

## 8. Drive delivery

- Thư mục overnight: `OVERNIGHT_V9_2026-11-12` — ID `1RQFlPa4ui2YsHewFLtbQ8EaYpBCH5058`
  (dưới root `1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm`).
- Dự án `CHIEC_VI_TRONG_MUA` — ID `11Nl7Rq7JSG-ugnRnPZQh37lMsWzoL_U5`:
  01_SCRIPT `1qSssYMqNkRXJ0chuqfkemNY-KVsQbeG2`,
  02_STORYBOARD `1RqZdkaDn0CpjCo1dUGgVu1OY9O75eQVc`,
  03_AUDIO `1GPtvTpnU50acNqfhUkpF1FQJi2khH0Qz`,
  04_DRAFT `1CB8XS-W0SewZWkBzHBefjJpS9DQWYYaD`,
  05_QA_REPORTS `1imBs90UA7DnYGK9npxSHCmK909ishlss`,
  06_MASTER `1GOvOw5oxZyzLgWTiRhwU3w0sKBPY6Lt3` — **ĐỂ TRỐNG** (không Master
  khi chưa có duyệt của Mai).
- Mọi file upload đều verify bằng `drive files get` (id, name, size, parents).
- Bản báo cáo này cũng được upload vào thư mục overnight + TEST folder.

## 9. Ghi chú cho máy Windows của Mai

- Backend cần `GEMINI_API_KEY` trong environment (key đã dùng transiently
  trong task này, không ghi vào file/log/report nào).
- Cài `pydantic` + VieNeu-TTS; Chrome để chạy Motion Canvas (auto-detect,
  không hardcode đường dẫn).
- Frontend Next.js: áp dụng patch 01 rồi chạy `npm install && npm run dev`
  (port theo repo; product server chạy ở 8788 trên VM này).
