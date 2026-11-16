# BÁO CÁO — Tách hai cổng QA + Nâng cấp điện ảnh (QA v2)

Ngày: 2026-11-11. Trạng thái cuối: **TECHNICAL_PASS_CREATIVE_FAIL**
(Không có Master cho video nào cho tới khi Mai xem frame và duyệt.)

> Mai đã đúng khi bác điểm 8,70/10. Lỗi là thiết kế hệ thống QA, không
> phải lỗi một video. Báo cáo này không tự chấm PASS sáng tạo: điểm
> Creative dưới đây là **điểm tư vấn của người làm**, Mai xem frame
> trực tiếp mới là quyết định cuối (chỉ đạo 14:05 cùng ngày).

## 1. Hai cổng QA mới — `ai_clip_studio/qa_gates.py`

**Technical QA** (đo bằng code, không nói gì về mỹ thuật): video hợp lệ,
codec H.264, 24 fps, 1920×1080, có audio, đồng bộ timeline (±0,6s),
audio không cắt (đo RMS từng cửa sổ thoại), script hash khớp, frame
render thật (motion report: số frame = duration × fps), không lỗi pipeline.
Chỉ PASS khi cả 10 check đều PASS.

**Creative QA** (10 tiêu chí, mỗi tiêu chí cần bằng chứng riêng, thiếu
bằng chứng → `CREATIVE_REVIEW_REQUIRED`, không tự bịa PASS):
character_art, environment_art, cinematography, animation_quality,
acting_expressions, visual_storytelling, composition, lighting,
audio_experience, subtitle_readability. Trọng số: cinematography 14%,
character/environment/storytelling/animation 12% mỗi cái.

**Luật cứng trong code:**
- (a) Thiếu bằng chứng → tiêu chí = None → CREATIVE_REVIEW_REQUIRED.
- (b) CẤM dùng ffprobe, RMS, độ phân giải, số frame, motion delta làm
  bằng chứng cho camera/mỹ thuật. Cinematography phải đo từ shot list +
  contact sheet; mỹ thuật phải đo từ frame inspection có timestamp.
- (c) Giọng: chưa kiểm chứng phát âm thì audio_experience tối đa 7,0.
- (d) Phụ đề: phải đo cỡ chữ thật từng cụm, không được thu nhỏ.

**Chấm lại v3/v4 bằng hệ thống mới** (`rescore_chiec_vi_v3.json`,
`rescore_eiffel_v4.json`):

| Hạng mục cũ | Điểm cũ | Điểm mới | Vì sao cũ sai |
|---|---|---|---|
| Camera (cả 2 video) | 10,0 | **4,0** | Chấm bằng ffprobe/RMS/độ phân giải; thực tế chỉ có 1 loại shot (wide) suốt video, không có close-up/insert/reaction |
| Giọng Việt / narration | 10,0 | **7,0** | Chỉ đo thời lượng+RMS, chưa từng kiểm tra phát âm → cap 7,0 theo luật (c) |
| Nhân vật | 8,0 | 6,0 | Chỉ chấm rig/tỉ lệ/màu, chưa từng xem khối, mặt, biểu cảm, trang phục lớp |
| Bối cảnh | 8,0 | 6,0 | Chỉ vì "có đèn/mưa/trạm", chưa từng xem foreground/midground/background, ánh sáng, chiều sâu |
| Animation | 8,0 | 7,0 | Chỉ đo motion delta (chuyển động), không đo diễn xuất |
| Phụ đề | 9,0 | 7,0 | Chưa từng đo cỡ chữ thật từng cụm |
| Kể chuyện | 7,0–9,0 | 7,0 | Chấm theo tổng thời lượng, không theo hook/twist/payoff |

Cả hai video cũ đều về trạng thái **CREATIVE_REVIEW_REQUIRED**
(thiếu bằng chứng acting_expressions, composition — và Eiffel thiếu cả
lighting). Không còn gọi là DRAFT_PASSED_QA.

**Kiểm chứng phát âm bằng transcription thật** (faster-whisper 1.2.1,
cài lại vào `~/workspace/.venvs/whisper` vì /tmp bị dọn; model `small`
đã cache; workaround: decode WAV bằng stdlib `wave` → mảng numpy 16kHz
vì av 19.0.2 không nhận kwarg `metadata_errors`):
- Chiếc Ví (tiếng Việt): ngôn ngữ `vi`, prob 1,0; **WER trung bình 0,094**
  (10 câu; 4 câu khớp tuyệt đối). Phần lớn lỗi là ASR nhầm thanh/dấu
  trên tên riêng (Minh→mình, ví→vĩ, Lan→Lang).
- Eiffel (tiếng Anh): 4/5 câu khớp tuyệt đối; câu 5 "So Lustig" bị ASR
  nghe thành "Soloustegh" (lỗi tên riêng của ASR).
- **2 câu cần Mai nghe kiểm chứng:** line09 "May quá." bị nghe thành
  "Mày quá," (có thể là lỗi phát âm thật của TTS — "may" vs "mày" đổi
  nghĩa); line03 "hốt hoảng" nghe thành "hốt khoảng". Vì vậy
  pronunciation_verified vẫn = False, audio cap 7,0 — không tự chấm 10.

## 2. Camera planner — `ai_clip_studio/camera_planner.py`

Planner điều khiển bằng dữ liệu (action cues + speaker + kind), không
hardcode tên nhân vật/cảnh. Loại shot: establishing, medium, close-up,
extreme close-up, over-the-shoulder, reaction, object_insert, tracking,
shot/reverse-shot. Quy tắc chung theo action type: trao vật → 3 shot
(establishing 2 người → insert vật → reaction người nhận); đi/chạy →
tracking; nhặt/mở → insert; nhìn/tìm → medium + reaction; lên xe →
establishing + medium; thoại → medium người nói / insert vật đang nói /
reaction cảm xúc (narrator + cue vật → insert, narrator + cue cảm xúc →
reaction). Mỗi shot có narrative purpose, subject, shot type, camera
transform (scale), focus target, composition rules, transition, duration.

Ba lỗi planner đã sửa trong lúc test (kèm test mới):
- Từ "bus" là danh từ địa điểm, không phải hành động lên xe → bỏ khỏi
  nhóm board (cảnh 1 ở trạm xe buýt từng bị nhận nhầm thành boarding).
- Segment thoại (kind="line") không áp dụng cue di chuyển; narrator +
  cue board được ưu tiên trước cue pick (cảnh 4 từng bị insert vật 9,7s
  thay vì xe buýt đến).
- Ghép chuỗi đa hành động: đi + nhặt → tracking + insert; chạy + tìm +
  mở → tracking + medium + insert (tối đa 3 shot).

**Shot list mới (đo từ shot plan thật, xem trong `shot_report.json`):**
- Chiếc Ví v4: **22 shot, 5 loại** — establishing 3, medium 10,
  object_insert 6, tracking 2, reaction 1. (v3: 1 loại wide suốt video.)
  Ví dụ: cảnh 1 tracking → medium → insert ví; cảnh 3 establishing →
  insert ví → reaction Lan nhận ví; cảnh 4 establishing xe buýt →
  medium lên xe.
- Eiffel v5: **14 shot, 5 loại** — tracking 4, medium 3, establishing 2,
  object_insert 1, reaction 4. Ví dụ: shot 2 chuỗi trao phong bì
  (establishing → insert phong bì → reaction dealer); shot 4 medium →
  reaction dealer xấu hổ; shot 5 tracking → reaction dealer 2 ngạc nhiên.
- Renderer frame-by-frame áp dụng thật từng shot (crop theo scale 1,0 /
  1,6 / 2,6 / 3,4 + focus vào đầu/vật thể/điểm giữa 2 nhân vật, resize
  LANCZOS), caption vẽ SAU khi crop nên close-up không phóng to chữ.
  Contact sheet theo shot đính kèm chứng minh đa dạng góc trong MP4 thật.

## 3. Character art + Environment art

**Character art v2** (`ai_clip_studio/animation/character_art.py`,
`draw_character_v2`): áo khoác có cấu trúc (cổ áo, ve áo, cúc, sơ mi,
cà vạt), tay/chân dày có khối thay vì nét thẳng, giày, tóc có khối,
mặt thiết kế rõ (lông mày, mắt có con ngươi, mũi, miệng theo trạng
thái: neutral / worried / smile / speak / relief — Lan lo lắng có miệng
chúc xuống + lông mày nhướn + giọt mồ hôi; nhẹ nhõm có mắt cong + má
hồng), túi đeo vai, bóng đổ dưới chân, mũ bowler + ria mép từ rig
(đã sửa bug: `hat="none"` là chuỗi truthy nên dealer từng bị vẽ mũ).
Giữ nguyên rig V51 12 khớp, headRatio 0,146.

**Environment art** (`ai_clip_studio/animation/environment_art.py`,
`draw_layered_background`): 3 lớp foreground/midground/background,
horizon 52%, ground 85%, đèn chính + đèn phụ (glow), bóng đổ, màu theo
cảm xúc (cold/warm), kiến trúc/đạo cụ có chi tiết (nhà cửa sổ sáng, cột
đèn, mái che, ghế, biển trạm, vũng nước, lề đường). Thêm foreground
sau camera: lan can mờ dưới khung + cành cây mờ góc phải + vignette
(đã cache vì blur mỗi frame làm render chậm 10 lần).

**Còn yếu (ghi thật):** nhân vật vẫn là flat vector đơn giản — chân
còn gầy, bàn tay là chấm tròn, áo khoác ít nếp gấp; nhà cửa là hình chữ
nhật + ô cửa vàng, chưa có kiến trúc chi tiết; chỉ có 1 reaction shot
trong Chiếc Ví (planner chưa trích được cue cảm xúc "thở phào/mỉm cười"
từ kịch bản — cần cải thiện deterministic planner).

## 4. Phụ đề — `ai_clip_studio/subtitles.py`

**Đã xóa hẳn thang thu nhỏ font cũ** (64→32px, từng cắt mất "ấm hơn.").
Giờ: `split_subtitle` chia câu dài thành cụm ngắn theo dấu câu rồi theo
từ (không cắt giữa từ, tối đa 42 ký tự/cụm), `phrase_windows` chia thời
lượng theo số ký tự, `draw_phrase` vẽ **cố định 64px, tối đa 2 dòng**,
không bao giờ thu nhỏ. Câu cuối Chiếc Ví 132 ký tự chia 3 cụm:
"Giữa một đêm mưa lạnh," / "một hành động nhỏ đã khiến lòng người ấm" /
"hơn." — kiểm chứng trên frame: f1800 hiện "ấm", f1810 hiện "hơn." đầy đủ.
**Kiểm tra điện thoại:** render frame 720p (1280×720), font còn 42,7px
= 5,9% chiều cao khung (tối thiểu 3%) → PASS, đọc rõ trên màn hình nhỏ.
Eiffel giữ 64px cố định, wrap 42 ký tự, tối đa 2 dòng.

## 5. Kết quả test lại (Technical và Creative RIÊNG)

Regression: **123/123 test ai_clip_studio + 11/11 test youtube_16x9 pass**
(trước là 51 + 11; thêm 72 test mới cho qa_gates, camera planner đa
hành động + line/board, character art, subtitles; 1 test fail thoáng qua
do chạy đúng lúc file test đang ghi — chạy lại pass).

**Chiếc Ví Trong Mưa v4** (render lại bằng engine mới, dùng lại package
và 10 file giọng TTS thật của job v3 — cùng script hash
`d906c135…adac38`, không đổi kịch bản):
- Technical QA: **PASS 10/10** — 1920×1080, 24 fps, H.264, 75,46s
  (timeline 75,476s, lệch 0,018s), 1811 frame khớp, cả 10 cửa sổ thoại
  đều có tiếng (RMS > 0,005), câu cuối kết thúc trong timeline, script
  hash khớp, không lỗi pipeline.
- Motion: 4/4 cảnh pass (top3: S01 14,12; S02 8,39; S03 1,71; S04 5,81).
- Creative tư vấn: **7,36/10 → CREATIVE_FAIL** (character 7,0;
  environment 7,0; cinematography 8,0; animation 7,0; acting 7,0;
  storytelling 8,0; composition 7,0; lighting 7,0; audio 7,0 — cap;
  subtitles 9,0). Tất cả tiêu chí ≥ 7,0 nhưng tổng < 8,0.
- Ngôn ngữ: tiếng Việt thật, kiểm chứng bằng transcription (WER 0,094).
- SFX: **đã sửa lỗi SFX lấn thoại** — đo được mưa to hơn giọng Minh
  (-6,6 dB) trong 7/10 cửa sổ thoại vì mưa không duck. Đã sửa
  `audio_cv.py`: chuẩn hóa từng câu thoại về RMS 0,10; duck mưa 0,35x
  và foley 0,35x trong cửa sổ thoại; giảm tiếng xe buýt lúc rời bến
  0,3 → 0,15. Sau sửa: **giọng ≥ 6,4 dB trên phi-thoại trong cả 10 cửa
  sổ** (tệ nhất 6,4 dB, phần lớn ~10 dB). (Cũng vector hóa
  `lowpass_noise` — mix nhanh hơn ~100 lần.)

**Eiffel v5** (render lại bằng engine mới, dùng lại master audio v4 —
cùng narration + SFX):
- Technical QA: **PASS 10/10** — 1920×1080, 24 fps, H.264, 21,42s
  (timeline 21,404s, lệch 0,013s), 514 frame khớp, 5 cửa sổ thoại đều
  có tiếng, script hash khớp, không lỗi pipeline.
- Motion: 5/5 shot pass (SH01 18,64; SH02 4,22; SH03 18,81; SH04 2,44;
  SH05 10,80).
- Creative tư vấn: **7,48/10 → CREATIVE_FAIL** (character 7,0;
  environment 7,0; cinematography 8,0; animation 8,0; acting 7,0;
  storytelling 8,0; composition 7,0; lighting 7,0; audio 7,0 — cap;
  subtitles 9,0).
- Ngôn ngữ: tiếng Anh thật (đúng thiết kế Eiffel), kiểm chứng bằng
  transcription (4/5 câu khớp tuyệt đối).
- SFX: sự kiện ngắn (bước chân, phong bì, tàu), BGM duck -14,2 dB,
  không có ambience liên tục lấn thoại.

Cả hai video đều render bằng code frame-by-frame (rig V51 12 khớp,
24 fps), không dùng clip AI có sẵn. Eiffel v5 KHÔNG qua Motion Canvas
(Chrome trên VM này không chạy được) — ghi rõ như v4.

## 6. Link Drive

Thư mục test Chiếc Ví: `TEST_CHIEC_VI_TRONG_MUA`
(https://drive.google.com/drive/folders/1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu)
- Video v4 (full 75,46s): `chiec_vi_trong_mua_v4.mp4` — ID
  `1BJyUkGynCR61vIeveU_pysqmIRLm1j-f` (31.584.775 bytes, đã xác minh)
- Clip test 15s cảnh 3 (trao ví + nhẹ nhõm, 32,31–47,20s):
  `chiec_vi_v4_testclip_s03_handoff.mp4` — ID
  `17WHXhytuBuzNpDebegaZtvjcbFivL-zx` (7.652.265 bytes, đã xác minh) —
  xem clip này trước để so frame với v3
- Contact sheet 22 shot: `chiec_vi_v4_contact_shots.png` — ID
  `1MD16xkOhJqY6mXwE6ha6neYunvyYoF2k`
- Báo cáo QA v2 (cả 2 video): `qa_v2_evaluation.json` — ID
  `1PNJiAgUsuZOsMeATlLTnOkpGu20Iy1UA`
- Báo cáo này: `BAO_CAO_QA2.md` — ID `1Hyl_RSQEa8VB34ZesXAKf6lg5eKHJd80`

Thư mục gốc: https://drive.google.com/drive/folders/1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm
- Video Eiffel v5 (21,42s): `eiffel_16x9_v5.mp4` — ID
  `15Xnx67AJ3UzXa8yNLtl8R0NhFUnFmb39` (18.662.105 bytes, đã xác minh)
- Contact sheet 14 shot: `eiffel_v5_contact.png` — ID
  `1ICh0JEBx_ioMmsvEjx7CImd59myuf5Ti`
- Package v5: `eiffel_16x9_v5_package.json` — ID
  `1nMosU1Y3Ns3YaVGkHgVANIuUOP7-nNn7`
- Báo cáo QA v2 + báo cáo này: `qa_v2_evaluation.json` — ID
  `1NOrazwcOetE0SAJsSoKDsEAMtW2dsTZs`; `BAO_CAO_QA2.md` — ID
  `1OS6bugdHZLX36FWWqlTKVNsHXG4MXQBT`

## 7. Còn thiếu gì để Creative PASS

1. **Mai xem frame và cho điểm nghệ thuật** — đây là bước quyết định;
   không có PASS tự chấm. So sánh trực tiếp v4/v5 với v3/v4 cũ
   (đặc biệt clip test 15s cảnh 3).
2. **Nghe kiểm chứng 2 câu:** Chiếc Ví line09 "May quá." (TTS có thể
   nói thành "Mày quá") và line03 "hốt hoảng" — nếu TTS sai thật thì
   cần thu lại giọng đó; Eiffel line5 "So Lustig" (ASR nghe nhầm tên).
3. **Nhân vật cần đẹp hơn nữa:** tay có ngón/cầm vật rõ (hiện tay là
   chấm tròn, ví trông như lơ lửng), chân và nếp gấp áo khoác chi tiết
   hơn, mặt có thêm trạng thái (xấu hổ, ngạc nhiên đã có nhưng còn đơn
   giản).
4. **Bối cảnh cần chi tiết hơn:** kiến trúc nhà cửa hiện chỉ là hình
   chữ nhật + ô cửa vàng; cần thêm chi tiết phố (biển hiệu, cây, xe
   đỗ) và bóng đổ rõ hơn; cảnh đêm còn tối.
5. **Thêm reaction shot:** Chiếc Ví chỉ có 1 reaction; cần planner
   trích cue cảm xúc từ kịch bản ("thở phào", "mỉm cười") để có
   close-up nhẹ nhõm của Lan và close-up mở ví/xem ảnh.
6. **Một số lỗi khung hình nhỏ:** medium Lan cắt nửa người Minh ở mép
   trái; insert phong bì Eiffel cắt đầu Lustig ở mép trên; vignette
   hơi nặng trên cảnh sáng.

## 8. Trạng thái cuối

**TECHNICAL_PASS_CREATIVE_FAIL** — cả hai video đều PASS Technical
(10/10 check) nhưng Creative tư vấn 7,36 (Chiếc Ví v4) và 7,48
(Eiffel v5), dưới ngưỡng 8,0. Không có Master. Chờ Mai xem frame
(clip test 15s + contact sheet + video đầy đủ) và duyệt hoặc yêu cầu
sửa tiếp.

### File code đã thay đổi / tạo mới (để push GitHub bổ sung sau)
- Mới: `ai_clip_studio/qa_gates.py`, `ai_clip_studio/camera_planner.py`,
  `ai_clip_studio/subtitles.py`,
  `ai_clip_studio/animation/character_art.py`,
  `ai_clip_studio/animation/environment_art.py`,
  `ai_clip_studio/tests/test_qa_gates.py`,
  `test_camera_planner.py`, `test_character_art.py`, `test_subtitles.py`,
  `acceptance_loop/evaluate_qa2.py`, `acceptance_loop/transcribe_check.py`
- Sửa: `ai_clip_studio/animation/character_art.py` (hat "none"),
  `acceptance_loop/test_chiec_vi_trong_mua/render_cv.py` (v2 + camera +
  phụ đề cụm + cache background/vignette),
  `acceptance_loop/test_chiec_vi_trong_mua/audio_cv.py` (ducking SFX +
  chuẩn hóa giọng + vector hóa lowpass),
  `acceptance_loop/v4/render_v4.py` (--v5 + camera + nhân vật v2),
  `acceptance_loop/v4/encode_v5.py` (mới, sửa bug tile contact sheet),
  `acceptance_loop/test_chiec_vi_trong_mua/run_round4.py` (mới).
- Venv faster-whisper bền vững: `~/workspace/.venvs/whisper`
  (faster-whisper 1.2.1; model small/tiny đã cache).

---

## BỔ SUNG (14:50 +07, sau chỉ đạo 14:05 của Mai) — Contact sheet so sánh frame cũ/mới

Chỉ đạo 14:05 yêu cầu mọi nâng cấp phải nhìn thấy trong MP4 thật và có
contact sheet so sánh frame với v3/v4. Đã bổ sung 2 sheet, lấy frame từ
**render thật** (cùng số frame, cùng timeline, không vẽ lại):

### Chiếc Ví — `chiec_vi_v3_vs_v4_comparison.png`
- Drive TEST folder: ID `1B5Bociv21mY_zmSK9wHY_r4-BQ4RAM5g` (873.652 bytes, đã xác minh)
- 4 khoảnh khắc cùng thời điểm: S01 t=10,00s (Minh medium kể lại),
  S02 t=27,08s (Lan hỏi, medium), S03 t=41,67s (Lan mở ví xem ảnh),
  S04 t=70,83s (Lan lên xe buýt).
- Nhìn thấy rõ: v3 nhân vật là stickman tí hon nét thẳng, xa, không rõ
  mặt; v4 medium/insert thấy rõ mặt (Minh ngạc nhiên há miệng, Lan lo
  lắng nhíu mày + giọt mồ hôi, Lan nhẹ nhõm cười), áo khoác có cấu trúc
  (cổ áo, cúc, túi), ví/tấm ảnh lớn trong khung hình.
- Phụ đề: v3 dòng cuối S04 bị thu nhỏ li ti (lỗi cũ); v4 cụm ngắn 64px
  "Giữa một đêm mưa lạnh," đọc rõ — lỗi đã sửa, nhìn thấy trong sheet.
- Lưu ý trung thực: frame S01 v4 đầu tiên chọn (f0114, insert ví) chỉ
  thấy chân + ví, khó so sánh — đã đổi sang f0240 (medium Minh) để so
  sánh công bằng. Insert ví vẫn đúng nhiệm vụ của nó (tập trung vật thể),
  chỉ không phải frame so sánh tốt.

### Eiffel — `eiffel_v4_vs_v5_comparison.png`
- Drive folder gốc: ID `1Lk2IvASrZu2vJF1TX_eZQaTp9V7V59P-` (1.066.447 bytes, đã xác minh)
- 4 khoảnh khắc: SH01 t=1,71s (tracking), SH02 t=6,25s (trao phong bì),
  SH04 t=15,33s (dealer xấu hổ), SH05 t=20,42s (dealer 2 ngạc nhiên).
- Nhìn thấy rõ: v4 toàn wide, 2 nhân vật stickman nhỏ; v5 Lustig lớn,
  vest có cấu trúc + mũ top hat + nụ cười nhếch, phong bì lớn trong khung,
  dealer xấu hổ cận cảnh thấy rõ biểu cảm.
- Lỗi còn thấy trong sheet (không giấu): đầu Lustig bị cắt ở mép trên
  trong SH02 insert; vignette hơi nặng ở góc các shot sáng (SH01, SH04).

### Về "đoạn thử 10–15s trước khi render dài"
- Chỉ đạo yêu cầu render đoạn thử trước rồi mới render video dài. Ở đợt
  này thứ tự đã làm ngược: video dài 75s được render trước, đoạn thử
  15s (S03, 32,31–47,20s) được cắt ra sau từ chính MP4 v4
  (`chiec_vi_v4_testclip_s03_handoff.mp4`, Drive ID
  `17WHXhytuBuzNpDebegaZtvjcbFivL-zx`). Đoạn thử vẫn là frame từ renderer
  thật, không phải video mẫu — nhưng quy trình đúng phải là: đoạn thử
  đứng riêng render trước, Mai xem, rồi mới render dài. **Từ lần sau sẽ
  làm đúng thứ tự này.** Trong đợt này, việc kiểm tra frame giữa chừng
  (f0114, f0432, f0650) đã đóng vai trò kiểm tra trước khi render xong.
- Trạng thái cuối KHÔNG đổi: **TECHNICAL_PASS_CREATIVE_FAIL**. Hai sheet
  so sánh là bằng chứng để Mai tự đánh giá, không phải bằng chứng tự
  chấm Creative PASS.
