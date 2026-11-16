# BÁO CÁO TỔNG HỢP — NÂNG CẤP 2.5D / CHARACTER v3 (AI Clip Studio)

Ngày: 2026-11-11. Agent tổng hợp + motion test (bước cuối của đợt này).
Trạng thái cuối: **CHARACTER_ART_REVIEW_REQUIRED** — chưa có Creative PASS,
chưa có DRAFT_PASSED_QA, chưa có Master. Mọi video trong đợt này chỉ là
motion test và bằng chứng kỹ thuật, không phải bản dựng để duyệt chất lượng.

> **Đọc trước — đợt này CHƯA CÓ prototype 12–15s.** Theo đúng thứ tự Mai
> giao (design sheet trước, prototype sau), character sheet vẫn đang chờ
> Mai duyệt nên **không render prototype 12–15s hay bất kỳ video dài nào**
> trong đợt này. Thay vào đó đợt này có: design sheet (đã xong từ agent
> character) + motion test 9,0s đứng riêng (mới, §4) + engine 2.5D
> (đã xong từ agent renderer). Prototype chỉ render sau khi Mai duyệt sheet.

---

## 1. Hạn chế của renderer cũ

Renderer frame-by-frame cũ (dùng cho Chiếc Ví v3/v4, Eiffel v4) là **2D
phẳng**: nền vẽ tay (gradient/vignette giả chiều sâu), nhân vật đặt trên
một mặt phẳng, camera chỉ crop/zoom — không có không gian 3D thật, không
có phối cảnh, không có parallax giữa các lớp, không có bóng đổ theo
nguồn sáng, không có phân lớp tiền cảnh / trung cảnh / hậu cảnh theo độ
sâu. Hệ quả thấy rõ trên các bản cũ: cảnh đêm hơi tối và phẳng, nhân vật
đôi khi lệch tỉ lệ với cảnh (Lustig hơi chồng lên tháp ở frame cuối
Eiffel v4; Minh bị cắt nửa người ở S02 Chiếc Ví v4), ví có lúc trông như
bay vì tay–vật không kiểm chứng bằng rig.

Về nhân vật, art v2 cũ là kiểu "lai": stickman + búp bê hình học + nhân
vật 2D ghép lại — tay là chấm trắng, áo jacket ghép khối, chân tay dày
không đều, mặt là ký hiệu dán lên đầu. Mai đã kết luận: **không phải
thêm chi tiết cho đẹp, mà là thiết kế sai phong cách ngay từ đầu.**

## 2. Kiến trúc 2.5D mới

```
Scene Package → Character 2D/2.5D + Environment 3D → Cinematic Camera
  + Motion Canvas Timeline → 24 FPS Render → FFmpeg
  → Technical QA + Creative Review (hai cổng độc lập)
```

Hai đường render, một scene package:

- **Đường chính — Motion Canvas + Three.js** (`ai_clip_studio/motioncanvas25d/`):
  thế giới 3D thật (`World25D.ts`: ground plane + mesh hộp
  `MeshStandardMaterial`, key `DirectionalLight` có shadow map 2048
  PCFSoft, `HemisphereLight`, fog, tone mapping ACES; camera keyframes
  nội suy smoothstep), nhân vật 2D gắn vào không gian 3D qua
  `characterScreenBoxes()`. Render bằng `render25d.mjs` (puppeteer-core),
  đường dẫn Chrome **không hardcode** (`$CHROME_PATH` → PATH → đường dẫn
  Windows quen thuộc, có launch-probe). **Chưa chạy được frame thật nào
  trên VM này** (xem §9).
- **Đường dự phòng — frame-by-frame 2.5D** (`ai_clip_studio/renderer25d/`):
  `PerspectiveCamera` (tiêu cự từ FOV dọc, look-at, chia phối cảnh
  `focal/depth`), `LightRig` (suy giảm `1/(1+k·d²)` + Lambert),
  `contact_shadow()` (bóng tiếp xúc theo chiều cao vật), `Scene25D`
  (mặt đất y=0, `Box3D` 6 mặt có normal, `CharacterAnchor`),
  `render_frame()` (trời → lưới đất chiếu phối cảnh → bóng tiếp xúc →
  hộp/nhân vật xa→gần, mỗi mặt tô sáng theo light rig). Nhân vật thật
  cắm qua callback `draw_character` — art thuộc character engine, không
  vẽ lại ở đây. **Motion test §4 dùng đúng đường này.**

Ma trận trung thực (chi tiết trong `BAO_CAO_RENDERER25D.md` §2c):
fallback chứng minh được **hình học** 2.5D (phối cảnh, parallax, bóng
tiếp xúc theo chiều cao, ánh sáng theo góc/khoảng cách) nhưng **không**
tương đương Motion Canvas về chất lượng hình ảnh: bóng chỉ là ellipse mờ
giải tích (không shadow map, không bóng lên tường, không self-shadow);
vật liệu chỉ là màu phẳng + Lambert (không roughness/metalness, không
texture); che khuất chỉ là painter's order theo tâm vật.

## 3. Module đã sửa và module tái sử dụng

**Mới trong đợt này (đã kiểm chứng tồn tại + import được, §8):**

| Module | Vai trò |
|---|---|
| `ai_clip_studio/animation/character_art.py` (viết lại, v3) | `PREMIUM_STICKMAN` v3: 1 hệ tỷ lệ, 1 ngôn ngữ nét; 8 biểu cảm nội suy; template nam/nữ/trẻ em/người lớn tuổi + 3 vóc dáng; `draw_character_v3` |
| `ai_clip_studio/animation/rig.py` (sửa) | Rig 12 khớp: `walk_pose`, IK 2-bone, `plant_feet`, `head_track`, `check_bone_lengths` / `check_foot_contact` / `check_hand_contact` |
| `ai_clip_studio/animation/primitives.py` (tái dùng, có sẵn) | `walk_to`, `run_to`, `wave`, `give_to`, `reach_to`… — motion test dùng trực tiếp, không viết lại |
| `ai_clip_studio/renderer25d/` (mới) | `camera.py`, `lighting.py`, `scene.py`, `render.py`, `README.md` + proof frames |
| `ai_clip_studio/motioncanvas25d/` (mới) | `World25D.ts`, `ThreeWorld25DNode.ts`, `scene25d.tsx`, `render25d.mjs`, `example_spec.json`, `package.json`, `README_WINDOWS.md` |
| `ai_clip_studio/camera_planner.py` (mở rộng) | Thêm `ShotDirector`: enrich shot 1:1 (không tăng số shot), mỗi shot đủ 9 khóa direction (attention_target, main_action, emotion, angle, shot_size, character_positions, lighting, camera_move, cut_point) |
| `ai_clip_studio/language_gate.py` (mới) | Mặc định vi-VN; caption/narration giống tiếng Anh → FAIL; `resolve_voice()` không có fallback giọng Anh (raise `ValueError`) |
| `ai_clip_studio/framing_9x16.py` (mới) | Framing 9:16 riêng (re-render từ scene 3D + fallback crop theo focus), chưa tích hợp render |
| `ai_clip_studio/qa_gates.py` (Character Art Gate, mới) | Cổng art độc lập: silhouette, proportion, line quality, joint quality, expression, style consistency, small-size readability, animation compatibility |
| `ai_clip_studio/language_work/` (mới) | `eiffel_vi_script.json`, voice test `eiffel_vi/`, `retake/`, `retake_wer.jsonl` |
| `acceptance_loop/motion_test/` (mới, đợt này) | `render_motion_test.py`, `motion_report.json`, `shot_report.json`, `frames/` (216 frame), `proof_frames/`, `build_contact_sheet.py` |

**Tái sử dụng, không sửa:** code gốc V5.1 ở `~/workspace/video-upstream/`
(chỉ đọc), `draw_character_v2` (đóng băng để tái tạo v4), `subtitles.py`,
pipeline 19-stage, Drive uploader. **Không push GitHub trong đợt này.**

## 4. Prototype MP4 thực tế

**Không có prototype 12–15s trong đợt này** — character sheet chưa được
Mai duyệt, và theo thứ tự đã giao thì prototype chỉ render sau khi sheet
được duyệt. Nội dung thay thế, đã làm xong:

### 4a. Character design sheet (agent character, đã xong)

- PNG: `acceptance_loop/character_sheet/character_design_sheet.png`
  — Drive `1M_YJkACI3_-Asr19EhSZsLGztW88qvad` (423.114 byte, đã xác minh).
- PDF: `acceptance_loop/character_sheet/character_design_sheet.pdf`
  — Drive `1okJB0mASh0gmgcRtW4CGVxUJTLp-XT5v` (806.705 byte, đã xác minh).
- Nội dung: 4 góc nhìn, 4 template + 3 vóc dáng, 8 biểu cảm, 6 tư thế
  hành động, 2 panel tương tác đạo cụ (cầm ví / trao ví).
- Cả hai file nằm trong folder TEST `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`.

### 4b. Motion test 9,0s đứng riêng (mới trong đợt này)

- File: `acceptance_loop/motion_test/motion_test_v3_minh_lan.mp4`
  — Drive `1lyifnge1t7MFiX1ST_IRUq-gHqgS94sn` (441.193 byte, đã xác minh
  ID + dung lượng + parent TEST).
- Thông số (ffprobe): **9,000s, 1920×1080, 24fps, h264, yuv420p**,
  216 frame render thật bằng code, không có audio (motion test câm theo
  thiết kế — không có thoại/SFX).
- Một take liên tục, camera tĩnh; 6 đoạn: đi bộ 0,0–2,0s → chạy 2,0–3,2s
  → cúi xuống nhặt ví 3,2–4,8s → đi bộ cầm ví 4,8–6,6s → trao ví
  Minh → Lan 6,6–7,8s → vẫy tay 7,8–9,0s. Hai nhân vật Minh (nam,
  áo #2E5FA3) + Lan (nữ, áo #47BD75) trên cùng template v3.
- Script render: `acceptance_loop/motion_test/render_motion_test.py`
  (renderer 2.5D + character v3 + rig hiện tại; primitives `walk_to` /
  `run_to` / `wave` / `give_to` tái dùng nguyên vẹn; chỉ thêm biến thể
  `walk_hold` — đi bộ mà tay phải giữ ví ở hông bằng IK — vì `walk_to`
  gốc xóa hand target).

## 5. Contact sheet

- `acceptance_loop/motion_test/contact_sheet_v3_vs_v4.png`
  — Drive `1axaNRVSsmk1yT7bGfz6hoCTeXNujXGCA` (341.581 byte, đã xác minh).
- Hàng trên: 5 frame motion test v3 (đi 1,0s / chạy 2,6s / cúi nhặt 4,4s /
  trao ví 7,2s / vẫy tay 8,5s). Hàng dưới: 5 frame Chiếc Ví v4 (art v2
  cũ, cảnh bến xe buýt đêm, f0200/f0600/f1000/f1400/f1700) — cùng Minh/Lan
  để so sánh trực tiếp: v3 nét đều một cỡ, tay 3 ngón rõ, bàn chân có
  hình; v2 tay chấm trắng, thân mảnh không đều, chân tay dày khác nhau.
- Cận cảnh biểu cảm: `acceptance_loop/motion_test/expression_closeups_v3.png`
  — Drive `1xHB_ikOppI37m8uf5Uyl0kfzxZqEpe7x` (96.187 byte, đã xác minh):
  4 crop đầu (không phóng to giả) — Minh cúi nhặt (suy nghĩ), Lan trao
  ví (ngạc nhiên), Lan + Minh vẫy tay (vui vẻ).

## 6. Bằng chứng camera perspective / parallax

- **Số đo từ phép chiếu thật** (`shot_report.json`, camera tại
  `(0, 2.0, 4.8)`, target `(0, 1.2, 0)`, FOV 46°, khung 960×540):
  cùng một bước lia camera ±1,5 đơn vị thế giới, góc thùng tiền cảnh
  (z=2,8) dịch **1306,0 → 871,3 → 436,5 px** (≈435 px mỗi bước), trong
  khi góc nhà hậu cảnh (z=−10,0) chỉ dịch **786,7 → 721,0 → 655,3 px**
  (≈66 px mỗi bước) — lớp gần dịch nhanh gấp ~6,6 lần lớp xa, đúng tỉ
  lệ nghịch đảo độ sâu của phép chiếu phối cảnh, không phải hệ số giả
  theo lớp.
- **Frame so sánh:** `acceptance_loop/motion_test/proof_frames/
  cam_left.png`, `cam_center.png`, `cam_right.png` — cùng scene, 3 vị
  trí camera; ghế giữa dịch nhiều, nhà xa dịch ít, lưới mặt đất hội tụ
  về chân trời. Giới hạn: ở 2 frame biên, nhân vật nằm ngoài khung 960px
  (chỉ còn bóng tiếp xúc của họ) — proof frames chứng minh parallax
  **môi trường**, không chứng minh parallax nhân vật.
- **Trích render thật:** `shot_report.json` (camera, 6 đoạn, world dict
  đầy đủ hộp/nhân vật/đèn) + `motion_report.json` (216 frame).
- Lưu ý staging: bản render đầu có 2 lỗi dàn cảnh thật (ghế đặt ngay sau
  lưng Lan làm thân cô bị cắt đôi; 2 nhà nền quá to che 2/3 khung) — đã
  sửa và render lại: nhà lùi xa + hẹp lại, ghế chuyển sang trái, thùng
  tiền cảnh đưa vào mép phải khung. Bản MP4 trên Drive là bản đã sửa.

## 7. Bằng chứng nhân vật diễn xuất và tương tác

- **Biểu cảm:** 8 trạng thái (neutral / happy / sad / surprised /
  worried / angry / thinking / doubtful) trên design sheet, chuyển bằng
  nội suy smoothstep từng tham số — motion test dùng 3 trạng thái thật
  trong chuyển động: thinking → surprised lúc cúi nhặt ví, surprised →
  happy lúc trao ví, happy lúc vẫy tay. Cận cảnh đầu xem §5.
- **Cầm / trao vật:** ví vẽ bằng cùng ngôn ngữ nét (chữ nhật bo góc,
  một màu + viền ink), vị trí ví lấy từ **khớp tay thật** mỗi frame
  (không đặt tay theo ví): lúc nhặt, tay phải Minh IK tới đúng vị trí ví
  trên đất; lúc trao, `give_to` cho cả hai tay hội tụ tại midpoint và ví
  đi theo midpoint; lúc vẫy, Lan giữ ví ở tay trái trong khi tay phải
  vẫy. Kiểm chứng bằng rig ở frame cuối trao: cả hai tay cách ví ≤12px
  (không có vi phạm nào, §8).
- **Chân chạm đất:** kiểm chứng mọi frame (xem §8). Một lỗi thật đã bắt
  được trong lúc làm: tư thế đứng đặt hông ở đúng một chiều dài chân
  (hệ số 1,00) khiến IK chân không với tới mục tiêu khi chân dang ra →
  cả hai bàn chân nổi 6,2px khỏi đất trong 57 frame. Đã sửa bằng hệ số
  0,93 (như `walk_to` dùng) và render lại: **0 frame vi phạm**.
  Lưu ý: cùng mẫu `standing()` đó cũng có trong script làm design sheet
  — sheet có thể bị nổi chân ~5px ở các tile nhỏ; cần sửa trước khi dùng
  lại mẫu đó, nhưng không ảnh hưởng nội dung sheet Mai đang duyệt.

## 8. Kết quả Technical QA

Kiểm chứng lại toàn bộ đợt này (không tin mù báo cáo):

- **Regression: 186 test `ai_clip_studio` + 11 test `youtube_16x9` =
  197 test, 0 fail** (`python3 -m unittest discover`, pytest không có
  sẵn). Khớp với con số agent renderer báo; baseline trước đợt là 123+11.
- **Module/file mới đều tồn tại và import được:** `renderer25d`
  (camera/lighting/scene/render), `motioncanvas25d` (6 file TS/JS/JSON),
  `language_gate.py`, `framing_9x16.py`,
  `language_work/eiffel_vi_script.json`, `BAO_CAO_RENDERER25D.md`,
  character sheet PNG/PDF (Drive ID đã xác minh ở §4a).
- **Technical Gate trên motion test MP4** (`qa_gates.TechnicalGate.run`,
  timeline 9,0s + motion report 216 frame): **7/10 check PASS** —
  video_valid, codec_h264, fps_24, resolution_1920x1080, timeline_sync
  (diff 0,000s), frames_rendered_real (216 = 9,0s × 24fps),
  pipeline_no_errors. **3 check FAIL là ngoài phạm vi của motion test,
  không phải lỗi:** has_audio (motion test câm theo thiết kế),
  audio_not_cut (không có thoại để cắt), script_hash_match (không có
  kịch bản — đây là motion test, không phải bản dựng theo truyện).
  Vì vậy **không kết luận "Technical PASS" cho motion test như một bản
  dựng** — gate tổng thể báo `passed: False` do 3 check không áp dụng
  được, và báo cáo này ghi đúng như vậy.
- **Rig validation từng frame** (`motion_report.json`): 0/216 frame vi
  phạm — độ dài xương đúng (tol 2px), không chân nào lún dưới đất,
  hai chân chạm đất ở các đoạn đứng/trao/vẫy, tay chạm ví ở cuối đoạn
  trao. Độ dịch chuyển khớp trung bình mỗi frame (bằng chứng frame
  không tĩnh): đi 8,31px / chạy 5,92px / cúi nhặt 5,15px / đi cầm ví
  8,86px / trao 1,72px / vẫy 3,50px — mọi đoạn đều chuyển động thật,
  không có frame tĩnh, không slideshow, không Ken Burns.

## 9. Những giới hạn Creative QA chưa thể xác minh

**Không có Creative PASS nào trong đợt này — và không được tự chấm
Creative bằng chỉ số kỹ thuật.** Những điều sau chưa thể xác minh:

1. **Motion Canvas + Three.js chưa chạy được lần nào.** Chrome trên VM
   bị chặn bởi policy "Hatch WebGL domain policy is required for browser
   startup" (đã probe lại: không có trình duyệt khác, không có
   playwright). Code TS mới chỉ qua kiểm tra cú pháp Node, chưa qua
   `tsc`, chưa render 1 frame thật nào. Cần Mai chạy smoke test trên
   Windows theo `motioncanvas25d/README_WINDOWS.md`.
2. **Renderer dự phòng không tương đương Motion Canvas** (§2): bóng giải
   tích, màu phẳng, che khuất painter's order. Mọi kết luận về "đẹp"
   từ motion test chỉ áp dụng cho bản dự phòng, không suy ra bản
   Motion Canvas.
3. **Character Art Gate chưa được chạy lấy điểm trên motion test** —
   gate tồn tại trong `qa_gates.py` nhưng điểm Creative chỉ có ý nghĩa
   khi có frame inspection của người (Mai) hoặc bằng chứng ảnh; các con
   số kỹ thuật ở §8 (độ dịch chuyển khớp, 0 vi phạm rig) **không phải**
   điểm Creative và không được dùng để bù cho art xấu.
4. **9:16 mới ở mức framing/config** (`framing_9x16.py`): chưa tích hợp
   vào pipeline render, chưa có video mẫu.
5. **Eiffel tiếng Việt mới có script + voice test** (WER 0,254 — lỗi tập
   trung ở tên riêng Eiffel/Lustig/Paris và mất dấu thanh; SH04 đúng
   100%): chưa render video; tên riêng cần Mai nghe tai kiểm chứng.
6. **Môi trường motion test còn sơ sài**: nhà chỉ là hộp trơn không cửa
   sổ, thùng tiền cảnh gần như ngoài khung, bóng tiếp xúc của nhà toà
   lớn và tối; tay vẫy của Lan có khúc khuỷu hơi gắt ở một số frame.
   Đây là sân khấu test, không phải cảnh phim.
7. **2 câu TTS nghi sai chưa có phán quyết cuối** (xem §10).

## 10. Link Google Drive

Folder TEST `1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu` và folder gốc
`1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm` (báo cáo này upload cả hai folder).

| File | Drive ID | Dung lượng |
|---|---|---|
| `character_design_sheet.png` (TEST) | `1M_YJkACI3_-Asr19EhSZsLGztW88qvad` | 423.114 byte |
| `character_design_sheet.pdf` (TEST) | `1okJB0mASh0gmgcRtW4CGVxUJTLp-XT5v` | 806.705 byte |
| `motion_test_v3_minh_lan.mp4` (TEST) | `1lyifnge1t7MFiX1ST_IRUq-gHqgS94sn` | 441.193 byte |
| `contact_sheet_v3_vs_v4.png` (TEST) | `1axaNRVSsmk1yT7bGfz6hoCTeXNujXGCA` | 341.581 byte |
| `expression_closeups_v3.png` (TEST) | `1xHB_ikOppI37m8uf5Uyl0kfzxZqEpe7x` | 96.187 byte |
| `BAO_CAO_25D.md` (TEST) | `17kGXTpyHhRXdEjKUg2jwgzw0Kjm6jrHb` | 23.461 byte |
| `BAO_CAO_25D.md` (gốc) | `12XJxecTr81kh27NGduYbrpUtaqKdvg12` | 23.461 byte |

---

## Phụ lục A. Character sheet + Character Art Gate + câu hỏi headRatio

**Sheet giữ headRatio 0.146 theo chuẩn V51** (khóa trong `STYLE_LOCK`,
cho phép 0,142–0,155; `compile_v2` cũ mặc định 0,42 và schema cho
0,20–0,35 — hai giá trị lệch này đã có patch chờ duyệt từ đợt trước,
chưa áp dụng). **Ảnh tham khảo Mai gửi có đầu RẤT lớn: đường kính đầu
≈ 0,36 chiều cao** (đầu tròn to, viền dày đều, mắt oval, miệng nhỏ, tay
chân mảnh liền mạch, tay nhỏ có ngón rõ, chân có hình + bóng đất) —
đã xem trực tiếp file `~/workspace/user/media_library/image/image.png`
để xác nhận. Sheet v3 hiện tại **không** giống ảnh tham khảo ở tỉ lệ
đầu: đầu nhỏ, người cao, giống chuẩn V51 hơn là giống ảnh mẫu.

**Câu hỏi cần Mai quyết (chọn 1):**
- **(a) Giữ 0.146** — đầu nhỏ theo chuẩn V51; sheet hiện tại dùng được
  luôn, chỉ cần Mai duyệt art.
- **(b) Đổi sang đầu to như ảnh tham khảo (~0,36)** — chỉ cần đổi 1 hằng
  số `HEAD_RATIO`, nhưng toàn bộ sheet + template + rig phải render lại
  và duyệt lại, vì tỉ lệ thân/tay/chân đều ăn theo H.

Không tự ý chọn thay Mai: motion test và sheet trong đợt này đều dùng
**(a) 0.146**. Nếu Mai chọn (b), mọi art phải làm lại từ đầu.

Character Art Gate (`qa_gates.py`, class `CharacterArtGate`) chấm độc
lập 8 tiêu chí: silhouette, proportion, line quality, joint quality,
expression, style consistency, small-size readability, animation
compatibility — điểm Technical không được bù cho art xấu. Gate này chưa
chạy lấy điểm trên motion test (xem §9.3); nó chờ frame inspection của
Mai trên sheet + motion test.

## Phụ lục B. Kết luận 2 câu TTS nghi sai (Chiếc Ví v4)

**Chưa xác nhận là TTS sai. Không thu lại, không thay giọng.**

- Line03 "hốt hoảng" (MAI_01) và line09 "May quá." (ronan): Whisper
  `small` nghe thành "hốt khoảng" / "Mày quá," — nhưng thu lại bằng
  đúng giọng cũ và bằng giọng khác (MAI_03) đều bị nghe sai y hệt, và
  trong **cùng các câu đó** Whisper cũng sai hàng loạt từ có dấu khác
  ("ví"→"vĩ", "đã"→"đả", "cũ"→"củ", "Bên trong"→"Bên tròng") — mẫu lỗi
  kinh điển của ASR tiếng Việt, không phải lỗi phát âm.
- Bằng chứng phân biệt F0 ("May" vs "Mày" cố ý, cùng giọng ronan):
  "May quá" nghi sai có onset ~123 Hz gần như phẳng (124→113 Hz), còn
  "Mày quá" cố ý có onset ~107 Hz và rơi (107→95 Hz) — đúng thanh
  huyền. TTS **phân biệt được** hai thanh này, nên khả năng cao TTS đọc
  "May quá" đúng và Whisper nghe nhầm. Với "hốt hoảng", phép đo năng
  lượng cao tần ở onset không phân biệt được (0,062 vs 0,040, ngược
  hướng giả thuyết) → **không kết luận được** bằng phép đo này.
- Việc còn lại cần tai người: **Mai nghe trực tiếp 2 file wav gốc**
  (`acceptance_loop/test_chiec_vi_trong_mua/jobs/req_d25bab7756d5/voices/
  line03_narrator.wav`, `line09_Minh.wav`) để phán quyết cuối.
  Chi tiết đầy đủ: `BAO_CAO_RENDERER25D.md` §4a,
  `ai_clip_studio/language_work/retake_wer.jsonl`.

## Phụ lục C. Những gì còn chờ Mai

1. **Duyệt / không duyệt character design sheet** (PNG + PDF ở §10).
   Chỉ sau khi duyệt mới được render prototype 12–15s.
2. **Quyết headRatio: giữ 0.146 (a) hay đầu to ~0,36 như ảnh tham khảo (b)**
   (Phụ lục A). Nếu chọn (b), sheet + template + motion test làm lại.
3. **Nghe trực tiếp 2 wav gốc** line03 / line09 để phán quyết TTS đúng
   hay sai (Phụ lục B).
4. **Chạy smoke test Motion Canvas trên Windows** theo
   `ai_clip_studio/motioncanvas25d/README_WINDOWS.md` (npm install →
   smoke test 5s) — VM này không chạy được Chrome.
5. Xem motion test 9,0s + contact sheet và cho nhận xét art (đặc biệt:
   tay vẫy của Lan, độ tối của bóng nhà, nhân vật còn nhỏ so với khung).

## Phụ lục D. Ghi chú kỹ thuật cho đợt sau

- Lệnh upload Drive thực tế trên VM này là
  `hatch_gws_cli drive +upload <file> --parent <folder-id>`
  (`+upload` là subcommand của `drive`, **không** phải của
  `drive files` — cú pháp `drive files +upload` trong brief bị CLI từ
  chối `unrecognized subcommand`). Xác minh metadata bằng
  `drive files get --params '{"fileId":"…","fields":"id,name,size,mimeType,parents"}'`.
- Lỗi dàn cảnh / rig đã sửa trong đợt này (để đợt sau không lặp lại):
  đừng đặt đạo cụ lớn ngay sau lưng nhân vật; kiểm tra đạo cụ tiền cảnh
  có thật sự trong khung hình ở độ sâu đó không (tính half-width theo
  depth); tư thế đứng phải để hông thấp hơn một chiều dài chân đầy đủ
  (hệ số 0,93) nếu không IK chân sẽ kẹp và bàn chân nổi khỏi đất.
- Không sửa `video-upstream/`, không push GitHub trong đợt này.
  Mọi file mới nằm trong `video-16x9-v2/ai_clip_studio/` và
  `acceptance_loop/` (motion test + báo cáo này).
