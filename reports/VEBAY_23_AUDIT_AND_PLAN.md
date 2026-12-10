# VEBAY V23 — "Animated Editorial Earth" · Phase A Audit & Plan

> Trạng thái: **PHASE A (read-only). Chưa sửa một dòng code engine/preset/test nào.** Chờ người dùng trả lời `APPROVE V23`.
> Ngày audit: 2026-12-06. Mọi số đo bên dưới là số thực đo trong phiên này; số nào là *ước lượng từ timeline* đều ghi rõ.

---

## 1. Files and videos actually inspected (và những gì KHÔNG kiểm tra được)

### 1.1 Đã đọc / xem thật
| Nhóm | File / video | Cách kiểm tra |
|---|---|---|
| Instruction | `AGENTS.md`, `GEMINI.md` (nạp qua rule hệ thống), `.agents/skills/caveman`, `.codex-plugin/skills/using-superpowers/SKILL.md`, `.agents/skills/vebay-editorial-qa`, `.agents/skills/vebay-reference-mastery` | đọc nguyên văn |
| Báo cáo | `reports/VEBAY_19_ROOT_CAUSE_AUDIT.md`, `VEBAY_20_SUBAGENT_QA_AND_REFERENCE_UPGRADE.md`, `VEBAY_22_CURIOUS_EARTH_REPORT.md` | đọc đầy đủ |
| Docs tham chiếu | `docs/GEOGLOBETALES_REFERENCE_STUDY.md`, `docs/FIVE_CHANNELS_EDIT_STUDY_2026-12-03.md` | đọc đầy đủ |
| 4 preview V22 (`540x960@30`) | `episodes/EP_V19_PREVIEW_{A_POINT_NEMO,B_MALACCA,C_NILE}`, `EP_V22_GENERALIZATION_SUEZ` → `renders/animatic_540p30.mp4` | giải mã bằng ffmpeg; **16-frame contact sheet + 12-frame strip 0–3 s** mỗi video; xem bằng mắt (`read_file` ảnh) |
| 2 video dài trên Drive | `EP_VIRAL_001_Eo_Bien_Malacca_geoglobe.mp4` (162.5 MB, 84.15 s), `EP_VIRAL_002_Vet_Nut_Dong_Phi_varykhampha.mp4` (163.5 MB, 84.72 s) — tải về bằng `gdrive readonly download` | 16-frame sheet + strip 0–3 s, xem bằng mắt; đo frame-diff; ghép với `episode_timeline.json` + `shot_edit_plan.json` tương ứng |
| 6 Shorts tham chiếu (cache cục bộ) | `cache/reference_geoglobetales/{iZS0b9U9UPs,fkAESEp1ZiA,_t8ujQL3xnY}.mp4`; `output/reference_research/varykhampha/{EIwDvHUEqaM,nxTP_BTowYI,V2xD-hf3LU0}.mp4` | strip 0–3 s (12 frame) + contact sheet 20 frame có sẵn của từng video, xem bằng mắt; đo frame-diff |
| Code | `build_episode.py` (900–1300, 1800–1995), `engine/director_animation_compiler.py` (1–520), `engine/art_direction_v19.py` (1–200, 380–580), `engine/curious_earth_vectors.py`, `engine/overlay_engine.py` (1–220), `engine/sfx_engine.py`, `engine/production_pipeline.py`, `engine/vieneu_provider.py`, `engine/character_design.py`/`character_animator.py`, `engine/editorial_engine.py`, `engine/cinematic_earth_renderer.py` (105–160), `engine/cinematic_earth_web/runtime.js` (480–615, 845–935), `tools/benchmark_comparator.py` (420–546), `presets/vebay_master.json`, `frontend/src/main.tsx` (grep) | đọc đoạn liên quan |
| Baseline | `python -m unittest discover -s tests` → **294 tests OK (178.1 s)**; render lại `EP_V19_PREVIEW_A_POINT_NEMO` `--profile B` | xem §2.9 |

### 1.2 Không kiểm tra được / cần đọc đúng nghĩa
1. **`CLAUDE.md` không tồn tại** trong repo (đã liệt kê toàn bộ `*.md` ở root: `AGENTS.md`, `GEMINI.md`, `ENGINE_ARCHITECTURE.md`, `PROJECT_MEMORY.md`, `README.md`… không có `CLAUDE.md`).
2. **Không mở trực tiếp YouTube** (`@GeoGlobeTales/shorts`, `@varykhampha/shorts`). Tôi chỉ dùng 6 Shorts đã cache cục bộ từ các phiên trước; việc 6 file này đúng của kênh nào dựa vào tên thư mục + `docs/*REFERENCE_STUDY*.md`, tôi không tự xác minh lại trên YouTube.
3. **Hai video Drive `EP_VIRAL_001_*_geoglobe.mp4` và `EP_VIRAL_002_*_varykhampha.mp4` KHÔNG phải footage gốc của hai kênh.** Chúng là **render của chính engine VEBAY** dùng preset `geoglobe` / `varykhampha` (có HUD tiến trình `1/12`, nhãn `TUYẾN MINH HỌA`, gauge/banner — kiểu dashboard V18). Chúng có `episode_timeline.json` + `shot_edit_plan.json` trong `episodes/EP_VIRAL_00{1,2}_*/` với thời lượng khớp tuyệt đối (`delta = 0.0 s`). Vì vậy chúng là baseline "VEBAY cũ", không phải bằng chứng về kênh tham chiếu.
4. **Chưa nghe âm thanh** của bất kỳ video nào (không có cách nghe). Mọi nhận định về giọng/SFX chỉ dựa vào manifest, stems report, plan sự kiện SFX và vị trí frame.
5. Bản phân tích "GeoGlobeTales vs Vary Discover" (7 vấn đề) do người dùng cung cấp là *giả thuyết cần kiểm chứng*, không phải dữ kiện; kết quả kiểm chứng ở §2.

---

## 2. Evidence-based diagnosis

### 2.1 Bảng baseline (đo thật trong phiên này)
Ký hiệu: **[T]** = ước lượng từ timeline/`shot_edit_plan.json` đã biên dịch (không đo pixel); **[V]** = đo từ video đã giải mã (frame-diff 10 fps, thu nhỏ 72×128, gray — chỉ là tín hiệu phụ, video tham chiếu 360p có nhiễu nén nên không so tuyệt đối).

| Chỉ số | V22 A Nemo | V22 B Malacca | V22 C Nile | V22 D Suez | Drive "geoglobe" Malacca (VEBAY cũ) | Drive "varykhampha" Rift (VEBAY cũ) |
|---|---:|---:|---:|---:|---:|---:|
| Thời lượng / số shot / TB shot **[T]** | 17.75 s / 3 / 5.92 s | 17.32 s / 3 / 5.77 s | 16.60 s / 3 / 5.53 s | 18.23 s / 3 / 6.08 s | 84.15 s / 12 / 7.01 s | 84.72 s / 12 / 7.06 s |
| Stage map (không có diagram/ảnh) **[T]** | 53.7 % | 49.7 % | 57.8 % | 53.3 % | 100 % | 100 % |
| Cutaway / ảnh tư liệu **[T]** | 46.3 % / 0 % | 23.1 % / 27.2 % | 19.3 % / 22.9 % | 20.3 % / 26.4 % | 0 / 0 | 0 / 0 |
| Streak map-stage liên tục dài nhất **[T]** | 7.9 s | 6.8 s | 8.0 s | 7.9 s | 84.1 s | 84.7 s |
| Khoảng cách sự kiện lớn nhất (không tính exit) **[T]** | 4.70 s | 3.18 s | 3.93 s | 4.35 s | 1.56 s | 1.73 s |
| Sự kiện "có nghĩa"/phút (không tính exit) **[T]** | 67.6 | 41.6 | 57.8 | 46.1 | 72.7 | 85.7 |
| Lớp thị giác đồng thời (TB / max) **[T]** | 5.2 / 11 | 11.5 / 13 | 9.6 / 14 | 6.3 / 8 | 4.8 / 8 | 4.4 / 8 |
| Số từ hiển thị đồng thời (TB / max) **[T]** | 15.4 / 25 | 14.4 / 22 | 12.0 / 21 | 12.0 / 22 | 10.6 / 23 | 8.5 / 18 |
| Hero text dài nhất (1 overlay) **[T]** | 6 từ | 9 từ | 7 từ | 6 từ | 4 từ | 5 từ |
| Tỉ lệ thời lượng có character/mascot **[T]** | **0 %** | **0 %** | **0 %** | **0 %** | 0 % | 0 % |
| Reaction beat | **0** | **0** | **0** | **0** | 0 | 0 |
| Shot scale (continental / regional) **[T]** | 32 / 68 % | 0 / 100 % | 40 / 60 % | 0 / 100 % | 58 % globe / 42 % cont. | 100 % cont. |
| Frame-diff TB / p95 **[V]** | 2.38 / 9.74 | 2.99 / 8.98 | 4.41 / 14.59 | 2.77 / 8.34 | 3.20 / 14.07 | 3.66 / 10.83 |
| Đoạn ít chuyển động liên tục dài nhất **[V]** | 0.7 s | 0.4 s | 0.3 s | 0.6 s | 1.2 s | 0.9 s |

Lớp thị giác = hero/diagram/ảnh overlay + mỗi quốc gia được tính 3 lớp (texture cờ, badge tròn, pill tên) + marker + route. Đây là số đo *độ chen chúc thị giác*, không phải "focal ngữ nghĩa".

### 2.2 Bảng baseline của 6 Shorts tham chiếu (**[V]** — chỉ tín hiệu phụ)
| Short | Thời lượng | Frame-diff TB / p95 | Đỉnh cắt cảnh (s) | Ít chuyển động dài nhất |
|---|---:|---:|---|---:|
| GGT Dingo `iZS0b9U9UPs` | 62.1 s | 5.38 / 17.33 | 1.7, 4.0, 34.8 | 1.7 s |
| GGT Asia `fkAESEp1ZiA` | 98.0 s | 8.22 / 22.22 | 3.2–3.3, 5.3, 10.5 | 1.1 s |
| GGT Brazil `_t8ujQL3xnY` | 79.8 s | 5.71 / 17.42 | 2.9–3.1, 10.9–11.2, 56.3–56.5, 70.5–70.6 | 1.9 s |
| VKP `EIwDvHUEqaM` | 81.0 s | 5.46 / 16.99 | 34.5, 41.2–41.3 | 1.2 s |
| VKP `nxTP_BTowYI` | 81.6 s | 4.88 / 13.98 | 18.6–18.9 | 0.2 s |
| VKP `V2xD-hf3LU0` | 75.9 s | 5.90 / 14.89 | — | 0.6 s |

Frame-diff TB của V22 (2.4–4.4) thấp hơn 4.9–8.2 của các Short tham chiếu, nhưng chênh lệch này bị nhiễu bởi nén 360p và không phản ánh "thú vị". Không dùng làm tiêu chí.

### 2.3 Kiểm chứng 8 giả thuyết (kết luận từng cái)

| # | Giả thuyết | Kết luận | Bằng chứng (file/timecode/code) |
|---|---|---|---|
| 1 | Bản đồ chiếm gần như toàn bộ thời lượng; biến đổi chủ yếu là zoom/pan/đổi nhãn/màu | **Đúng một phần** | V22: stage map 49.7–57.8 % thời lượng; phần còn lại là cutaway/ảnh *nằm trên nền map mờ* (`strait_width_caliper`, `river_confluence_diagram`, `documentary_photo_callout`). Streak map liên tục 6.8–8.0 s, trong đó chỉ có đếm số + reveal cờ/route/marker. Chỉ có **2–3/4 stage mode** được dùng, không có `story_stage` thật. Hai video Drive cũ: 100 % map trong 84 s. |
| 2 | Quốc gia là dữ liệu, không phải diễn viên | **Đúng** | Cả 4 `episode_timeline.json` có **0 shot chứa character** (số đo); `character_policy: "disabled_map_only"` được kiểm trực tiếp ở Nemo `SHOT_01` và được đặt cố định trong `universal_script_parser.py:346`. `curious_earth_vectors.draw_mini_astronaut` chỉ được gọi **một lần**, trong `orbital_altitude_diagram` (`editorial_overlays_v18.py:1251`), tức chỉ trong cutaway Point Nemo. Nhận diện quốc gia = texture + badge + pill (Malacca: 3 nước × 3 lớp, strip 1.64–3.0 s). |
| 3 | Text/badge/cờ/đường nối/marker tranh tiêu điểm | **Đúng** | Malacca 1.91–3.00 s (strip): số `23,7%` + thanh pictogram + 3 cờ phủ + 3 badge + 3 pill + tên cạnh nhau; lớp đồng thời TB 11.5, max 13. Nile 2.45–3.0 s: số `6.650` + subtitle + 3 cờ phủ + 3 badge + pill `Khartoum` + route. Số từ đồng thời max 21–25 (Malacca hero 9 từ). |
| 4 | `soft_pop`, Baloo 2, màu sáng, SFX vui chưa tạo diễn xuất | **Đúng** | Chỉ có **một** easing popup toàn cục (`presets/vebay_master.json` `animation.popup_easing: "soft_pop"`, `soft_pop_keyframes [0.15,1.12,0.96,1.0]`); `overlay_engine.motion_ease` (`56–76`) chỉ có tên đường cong, không có profile theo ý định (anticipation/overshoot/reaction). Vector character không có API biểu cảm/pose: astronaut chỉ có `wave_phase`, mắt là 2 chấm cố định. |
| 5 | Shot quá dài, chia theo câu; chưa có visual beat | **Đúng** | 3 shot/episode, TB 5.5–6.1 s; mỗi shot = **1 câu nguyên** 20–31 từ (Nile: `Giữa sa mạc Sahara… nuôi sống hàng chục triệu người?`). `lock_timeline_to_spoken_wav` (`production_pipeline.py:170`) khoá shot theo WAV, không có đơn vị dưới shot. Hook cả 4 tập dùng cùng một cơ chế: **đếm số 0→giá trị trong ~2 s** (Nemo `969→2.688`, Malacca `10→23,7%`, Nile `1.809→6.650`, Suez `56→193`). |
| 6 | QA đo đúng kỹ thuật, không đo hấp dẫn | **Đúng, và có lỗ hổng chống gian lận** | `tools/benchmark_comparator.py:431–503`: 5 pillar = mật độ/nhịp (gap, inactivity), easing phi tuyến, A/V sync + LUFS, safe zone/overlap/contrast, delivery/style; `art_direction_v19.evaluate_artistic_and_semantic_qa` = 10 gate ngữ nghĩa/địa lý. **Không có** gate focal/diễn xuất/reaction/payoff. Ngoài ra `director_animation_compiler.py:128–147` **tự sinh sự kiện `badge_reveal` giả** (`…:subtitle` và `…:payoff_lock:N`) cho overlay đang giữ: mỗi tập V22 có **đúng 3** sự kiện giả trên tổng 26/17/22/17 sự kiện plan (11.5 % / 17.6 % / 13.6 % / 17.6 %). Chúng được tính vào gap/pacing và được map sang SFX (`badge_reveal → soft_pop`): Malacca có `soft_pop` lúc **2.10 s** từ sự kiện giả; strip 1.91 s / 2.18 s / 2.45 s hoàn toàn không đổi → **SFX không gắn với hành động nhìn thấy**. |
| 7 | Mâu thuẫn V19 (subtle_outline) vs V22 (territory_texture 0.52–0.54 + badge 72 px) | **Đúng, là mâu thuẫn thật trong code/tài liệu** | `reports/VEBAY_19_ROOT_CAUSE_AUDIT.md` §2: "Switched default territory styling to `subtle_outline` (`alpha: 0.16`)". `engine/art_direction_v19.py:28–32`: `default_flag_render_mode: "territory_texture"`, `default_territory_alpha: 0.52`, `max_auto_territory_alpha: 0.65`; `presets/vebay_master.json:55–73`: `territory_texture`, `0.54`, badge `72`, pill. Gate `FLAG_RESTRAINT` (`art_direction_v19.py:508–521`) chỉ chặn `alpha > 0.65` ⇒ blanket 0.54 qua gate. Cần chính sách theo ngữ cảnh + thời gian (§4.5). |
| 8 | 90/100 + PASS + 0 defect ≠ video hay | **Đúng** | 90 = `20+20+20+20+10`; điểm 10/20 của pillar Delivery là trần do `540p` (không phải nội dung). Không pillar nào đo câu chuyện. `publication_status` luôn `PENDING_LISTENING_REVIEW`. |

### 2.4 Quan sát từ video tham chiếu (điều chỉnh giả thuyết gốc)
Những điều *nhìn thấy* trong 12 frame đầu (0–3 s) và contact sheet 20 frame:

1. **Hook 0–3 s của 3/3 Short GeoGlobeTales đã cache chủ yếu vẫn là bản đồ + phụ đề** (Dingo: `Look at Australia → Okay → that's better`, có cắt scale/blur lúc ~1.7 s; Asia: chữ `Asia` to rồi tô trắng cả vùng Nga + dồn nhãn quốc gia lúc ~1.4–1.9 s; Brazil: đa giác xanh pop với overshoot chữ `Braz..` lúc 0.55 s và đảo hạng `#1 → #4 → #5` lúc 2.45–3.0 s). Tức là *"hình ảnh kỳ quặc/xung đột trong 0–2 s"* **chỉ đúng một phần** (Brazil có reversal; Dingo/Asia chưa).
2. **Diễn xuất xuất hiện giữa video, không phải ở hook**: Dingo ~5–30 s có kính lúp + bàn tay, chó/rắn cartoon, sơ đồ blueprint xanh (chó, kangaroo, máy chạy bộ), người định cư + cừu + đàn dingo cutout, rồi quay lại bản đồ với vùng đỏ phát sáng. Brazil giữa video: Tây Ban Nha/Bồ Đào Nha là đa giác **có mắt** "đòi dịch chuyển", mũi tên, cờ, giấy `Treaty of Tordesillas`.
3. **Vary Khám Phá (3/3 Short)**: trong 0.3–0.6 s đã có **tiêu đề lớn + props emoji** (bát cơm, khoai tây chiên vs chai nước mắm, mặt em bé); `EIwDvHUEqaM` có **setup→reversal trong 3 s** (viền VN vẽ ra, bát cơm pop, rồi `SAI BÉT!` + dấu X đỏ lúc 2.45–3.0 s). Họ dùng props/biểu tượng và đảo ngược, không có nhân vật diễn xuất.
4. Tất cả 6 Short đều **mỗi cảnh một ý chính**, text ≤ ~6 từ, một màu nhấn; không có progress HUD hay gauge.

⇒ Hướng V23 đúng, nhưng "diễn xuất" phải được hiểu rộng: **đảo ngược/misdirection + props + reaction + chuyển stage mode có chủ đích**, không chỉ nhân hoá quốc gia.

### 2.5 Root cause theo code path (file:dòng)
1. **Shot = câu → không có beat**: `universal_script_parser.parse_script` → `production_pipeline.lock_timeline_to_spoken_wav` (`170`) → mỗi shot một `voice`. `build_episode.apply_preset_to_timeline` (`≈900–1300`) chỉ sinh **1 hero + 1 proof (diagram/ảnh)** mỗi shot (`primary_hero`, `supporting_proof`, `is_curious_earth`), không có đơn vị beat.
2. **Hook đồng dạng**: `kinetic_headline`/`editorial_stat_hero` count-up (`editorial_overlays_v18.editorial_stat_hero`, 2-beat lock `0.28..0.46`) áp cho mọi tập có số.
3. **Không có character trong map episodes**: `universal_script_parser.py:346` đặt `character_policy = "disabled_map_only"`; `engine/character_animator.py` + `character_design.py` (15 cảm xúc `EMOTION_LIBRARY`: neutral, confident, curious, thinking, skeptical, confused, happy, excited, worried, scared, angry, shocked, disappointed, sarcastic, focused; `draw_expressive_face`, `ACTION_EMOTION_MAP`) tồn tại nhưng chỉ dành cho stickman sprite raster, **không nối vào stage bản đồ**.
4. **Identity quốc gia tĩnh**: `engine/script_country_flags.py` (mặc định `territory_texture`, `0.52`, `persist_after_reveal: True`) + `runtime.js:480–548` (texture + badge + pill đồng thời, `persist_across_shots: true`), không có cửa sổ thời gian theo beat.
5. **Sự kiện giả & SFX theo loại sự kiện**: `director_animation_compiler.py:128–147` (payoff_lock/subtitle) + `sfx_engine.plan_event_sfx` (`457–592`): cue chọn theo `event_type → event_map`, `boundary` cue mỗi 2 shot, `max_total_sfx: 12`, `min_sfx_gap_seconds: 2.6`; không biết vật liệu/hành động.
6. **Giọng theo chỉ số shot**: `vieneu_provider._expressive_prosody_params` chọn profile theo `shot_index == 0` và từ khoá, không theo beat.
7. **QA thiếu tầng câu chuyện**: `benchmark_comparator.compare_benchmark` + `art_direction_v19.evaluate_artistic_and_semantic_qa` (xem 2.3 #6).
8. **Cutaway/identity chỉ biết `cutaway_windows`**: `cinematic_earth_renderer.py:113–138` sinh `cutaway_windows` từ overlay; không có `identity_windows`/`stage_style` theo beat.

### 2.6 Tài sản tái dùng được (tránh viết lại)
- `engine/character_design.py` — `EmotionState`, `EMOTION_LIBRARY`, `draw_expressive_face`, `ACTION_EMOTION_MAP`.
- `engine/character_interaction.solve_arm` — IK 2 xương cho tay chỉ/kéo/đẩy.
- `engine/viral_captions.py` — căn chỉnh **từ-theo-từ bằng `faster-whisper`** (`word_timestamps=True`), đã dùng trong `audio_validation.py`/`local_map_compiler.py` ⇒ giải quyết bài toán "text xuất hiện theo ý nghĩa câu nói".
- `audio/speech_envelope.json` (30 fps, danh sách biên độ) — phát hiện khoảng lặng/nhịp.
- `engine/universal_script_parser.py:187` (từ vựng chủ đề nghiêm trọng) + `content_policy.serious_subject` ⇒ nền cho `SENSITIVE_HUMOR_SUPPRESSION`.
- `engine/curious_earth_vectors.py` (`_paste_2x` supersampling) + `curious_earth_tokens.py` palette/`soft_pop_scale`.
- `editorial_overlays_v18` diagrams (`strait_width_caliper`, `river_confluence_diagram`, `orbital_altitude_diagram`, `ocean_depth_profile`) làm `cutaway` mode.

### 2.7 Chưa có trong repo (blocker thật)
- **Không có file mascot Vary Discover** (tìm `*mascot*`, `*astronaut*`, `*banner*`, `*logo*` ngoài `node_modules`/`.venv`/`dist`: **0 kết quả**). Chỉ có `draw_mini_astronaut` do VEBAY tự vẽ (không phải mascot gốc của kênh).

### 2.8 Điểm tự phê bình về định nghĩa số đo
- "Khoảng cách sự kiện lớn nhất" của tôi **không tính exit** nên lớn hơn `max_event_gap_seconds` trong `shot_edit_plan.json` (V20 báo ≤ 3.8 s, có tính exit). Hai số đo trả lời hai câu hỏi khác nhau; V23 sẽ dùng định nghĩa nghiêm hơn (không tính exit, không tính sự kiện giả).
- Số "lớp thị giác" và "từ đồng thời" là **ước lượng từ dữ liệu soạn**, không phải đo pixel; V23 sẽ thêm kiểm tra pixel (§6).

### 2.9 Tái lập môi trường (baseline)
- `python -m unittest discover -s tests`: **294 tests OK trong 178.137 s** (phiên trước 57.8–63 s; chênh do tải máy).
- Render lại `EP_V19_PREVIEW_A_POINT_NEMO --profile B`: `MEDIA_QA frames=532 fps=30/1 resolution=540x960`, audio AAC `2ch 48000 Hz`, `17.733 s`, `BUILD_EXIT=0`.
- **Không bit-identical**: SHA256 trước `BC5B6EA1…8472` (5,373,156 B) ≠ sau `3AEFE813…6D0C` (5,363,358 B). Video giải mã: **PSNR trung bình 49.45 dB** (min 43.48 dB), MD5 luồng video khác; **PCM âm thanh giải mã MD5 giống hệt** (`99490e6b…`). ⇒ H.264 từ frame WebGL không tất định ở mức byte. **Hệ quả thiết kế V23: test tái lập phải ở tầng IR/beat/phép tính (tất định theo seed), còn MP4 chỉ so sánh có dung sai (PSNR/SSIM).** Bản MP4 gốc đã được khôi phục từ bản sao (SHA256 khớp lại bản đã upload Drive).

---

## 3. Current V22 architecture map

```mermaid
flowchart TD
    A["script.md / map_data.json"] --> B["universal_script_parser.parse_script (shot = 1 cau)"]
    B --> C["vieneu_provider v3turbo Hai Dang (profile theo shot_index)"]
    C --> D["lock_timeline_to_spoken_wav (shot khoa theo WAV)"]
    D --> E["build_episode.apply_preset_to_timeline"]
    E --> E1["1 hero (stat/headline) + 1 proof (diagram hoac anh) moi shot"]
    E --> E2["country_identity: territory_texture 0.54 + badge 72px + pill (persist)"]
    E1 --> F["director_animation_compiler.compile_reference_edit_plan (events + payoff_lock gia)"]
    E2 --> F
    F --> G["sfx_engine.plan_event_sfx (event_type -> cue)"]
    F --> H["cinematic_earth_renderer + runtime.js (Cesium WebGL, cutaway_windows)"]
    H --> I["overlay_engine.compose (soft_pop, overlays 2D)"]
    G --> J["production_pipeline mix (stereo, loudnorm -14 LUFS)"]
    I --> J
    J --> K["MP4 540p30 / 1080p60"]
    K --> L["benchmark_comparator: technical (5 pillar) + artistic V19 (10 gate)"]
```

---

## 4. V23 target architecture

Nguyên tắc: **thêm module + adapter mỏng sau feature flag**, V19–V22 chạy đường cũ khi `enable_v23` không bật. Không hard-code dữ liệu 4 episode vào core; dữ liệu cảnh/beat nằm trong `episodes/<ID>/narrative_beats.json` (đúng quy tắc `AGENTS.md`).

```mermaid
flowchart TD
    S["script.md + map_data.json + narrative_beats.json (tuy chon)"] --> P["parse_script (khong doi)"]
    P --> V["VieNeu Hai Dang + faster-whisper word timings"]
    V --> L["lock_timeline_to_spoken_wav (khong doi)"]
    L --> BC["NarrativeBeatCompiler (engine/v23)"]
    BC -->|"NarrativeBeat[] 0.45-2.2s"| SD["AdaptiveStageDirector"]
    BC --> FB["FocalBudget + typography"]
    BC --> CI["ContextualCountryIdentityPolicy"]
    BC --> CP["CharacterPerformanceSystem"]
    BC --> MP["MotionPerformanceDirector"]
    SD --> R["adapters: cinematic_earth_renderer / runtime.js (identity_windows, story_stage) + overlay_engine.compose (v23 layers)"]
    CI --> R
    CP --> R
    MP --> R
    FB --> R
    BC --> SO["EventDrivenSoundDirector"]
    SO --> M["production_pipeline mix (khong doi)"]
    R --> M
    M --> Q["engagement_qa: technical + editorial_semantic + story_performance (3 tang doc lap)"]
    Q --> H["human_review_signoff.json (PENDING, khong tu APPROVED)"]
```

### 4.1 `NarrativeBeatCompiler` (`engine/v23/beat_schema.py`, `beat_compiler.py`)
- `NarrativeBeat` dataclass đúng schema yêu cầu (`id, shot_id, start_s, duration_s, narrative_role, focal_subject, visual_verb, stage_mode, camera_intent, character_actions, expression_cues, props, map_evidence, text_cue, sfx_cues, transition_intent, factual_source`) + `timing_confidence` (`word_aligned | envelope_estimated`) + `sensitivity` (`normal | serious`).
- Đầu vào: câu của shot, word timings (faster-whisper nếu có; nếu không có → ước lượng theo độ dài âm tiết + cực tiểu `speech_envelope`, gắn `timing_confidence`), `map_data.json`, `narrative_beats.json` (nếu có thì **ưu tiên dữ liệu soạn tay**).
- Tách **`spoken_fact`** (nguyên văn, bất biến, có `factual_source`) khỏi **`visual_verb`** (cách diễn). Compiler không bao giờ sửa/tạo fact.
- Hook beat 0.45–1.40 s, giải thích 0.8–2.2 s; timeline beat **liền mạch, không chồng lấn, không khe hở > 1 frame**, tổng khít shot.
- Fallback: không tìm được `visual_verb` đáng tin → `reveal`/`evidence_map` (không bịa hài).
- Bảng `visual_verb` (tập đóng): `pull, push, block, split, lock, chase, swallow, bridge, compare, reveal, shrink, stack, flow, squeeze`.

### 4.2 `AdaptiveStageDirector` (`engine/v23/stage_director.py`)
- Bốn mode: `evidence_map`, `story_stage`, `cutaway`, `photo_evidence`.
- `story_stage`: bản đồ stylize (giảm texture nhiễu/độ thật ~25 %, sát màu `curious_earth`) để character/prop sống cùng một "thế giới" (qua tham số grade mới trong `runtime.js` + `overlay_engine.apply_map_depth_grade` — **chỉ khi V23 bật**).
- Cap: một mode không quá **45 %** tổng thời lượng và không quá một ngưỡng liên tục trừ khi có `editorial_reason`.
- Chuyển mode giữ **continuity anchor** (cùng tọa độ địa lý, cùng màu nhấn hoặc cùng hướng chuyển động).

### 4.3 `CharacterPerformanceSystem` (`engine/v23/character_performance.py`, `characters/` vector modules)
- **Mascot** `VaryAstronautRig` vector (2× supersampling, tái dùng `_paste_2x`/palette) — thiết kế **gốc**, không sao chép asset kênh nào (xem câu hỏi §8).
- 8 biểu cảm yêu cầu (`neutral, curious, surprised, worried, proud, annoyed, skeptical, relieved`) ánh xạ lên `EmotionState` hiện có (`curious`, `shocked→surprised`, `worried`, `confident→proud`, `angry→annoyed`, `skeptical`, `happy/focused→relieved`…) để tái dùng `draw_expressive_face`.
- 10 pose/action (`point, inspect, pull, push, hold, dodge, compare, celebrate, facepalm, recoil`) dùng `solve_arm` IK; **eye gaze khóa vào `focal_subject`** (tọa độ màn hình của beat), có blink tất định theo seed.
- `CountryActor` (mắt/lông mày/cử chỉ cho đa giác quốc gia — chỉ khi beat khai báo) và `EntityActor` (tàu, vệ tinh, giọt nước, hàng rào, khóa, tiền, mũi tên) có trạng thái + phản ứng.
- Silhouette đọc được ở 540×960: kiểm tra kích thước tối thiểu (≥ 7 % chiều rộng) và tương phản viền `#203B53`.
- **Humor guard**: beat `sensitivity=serious` (chiến tranh, thiên tai, tử vong, tranh chấp — mở rộng từ `universal_script_parser.py:187`) chỉ được dùng biểu cảm `neutral/worried/skeptical` + reaction tiết chế, cấm `celebrate/facepalm/recoil` hài.

### 4.4 `MotionPerformanceDirector` (`engine/v23/motion_director.py`)
- Pha hành động: `anticipation → fast_action → overshoot (5–10 %) → settle → reaction_hold`, stagger subject/prop/camera, squash/stretch bảo toàn thể tích có giới hạn, blink/eye-dart/secondary motion, parallax 3 lớp.
- 8 profile: `curious_peek, comic_recoil, confident_point, heavy_block, tiny_surprise, mechanism_explain, dramatic_reveal, calm_evidence`; mỗi profile là tập tham số (thời lượng pha, overshoot, độ trễ stagger), chọn theo `narrative_role`/`visual_verb`/`sensitivity`.
- **Camera phải có `camera_intent` ∈ {reveal, follow, compare, react}**; camera trôi vô mục đích bị gate `MOTION_PROFILE_DIVERSITY`/`MAP_ONLY_STREAK` bắt.

### 4.5 `ContextualCountryIdentityPolicy` (`engine/v23/country_identity_policy.py`)
`identity_mode ∈ {none, outline, accent_fill, flag_badge, character_skin, short_reveal}` theo **beat**:
- `outline`: nền địa lý; `accent_fill`: alpha **0.12–0.28**, chỉ nước đang được nói; `flag_badge`: nhận diện nhanh, không lặp lại liên tục; `character_skin`/`short_reveal`: **0.6–1.3 s** cho beat nhân hoá/reveal.
- **Cấm** full-polygon flag blanket kéo dài trong beat giải thích và cấm đồng thời `flag fill + badge + pill` nếu không có `editorial_reason` (xử lý đúng mâu thuẫn V19 vs V22).
- Runtime: `runtime.js` nhận `identity_windows` theo từng quốc gia (mảng `{start,end,mode,alpha}`); khi V23 tắt hành vi cũ giữ nguyên.

### 4.6 `FocalBudget` + typography (`engine/v23/focal_budget.py`)
- Mỗi beat: `primary_focal` + tối đa 1 `secondary_focal`; **tối đa 2 focal quan trọng**.
- Hero text 5–8 từ/lần; dedup số xuyên **mọi lớp** (overlay + Cesium marker/measurement label + diagram), mở rộng `art_direction_v19.extract_fact_numbers`.
- Không progress HUD/dashboard; ưu tiên khác nhau cho subtitle/map label/hero; tôn trọng safe zone Shorts (đã có `editorial.safe_text_zone`) và không đặt thông tin chính sát UI phải/dưới; text xuất hiện **theo mệnh đề** (word timings) thay vì bật cả block.

### 4.7 `EventDrivenSoundDirector` (`engine/v23/sound_director.py`)
- Cue sinh từ **hành động của beat** (`anticipation` riser/cloth/inhale, `action` pop/whoosh/impact/water/metal theo vật liệu prop, `reaction` micro-accent hoặc *khoảng lặng có chủ đích*, `reveal` tonal lift, `mechanism` tối giản), chuyển thành `sfx_events` cùng schema hiện tại để `materialize_episode_sfx` + mix cũ chạy tiếp.
- Mọi cue phải trỏ về một `beat.id` có thay đổi nhìn thấy (kiểm `SFX_ACTION_ALIGNMENT`); không rải theo timer; cấm cue từ sự kiện giả.
- Giữ **Hải Đăng `VieNeuAI v3turbo`**; thêm chẩn đoán nhịp thở/tốc độ câu hook/khoảng lặng trước payoff (từ `speech_envelope`); `AUDIO_LISTENING_PENDING` luôn giữ nguyên tới khi con người duyệt.

### 4.8 Engagement QA 3 tầng độc lập (`engine/v23/engagement_qa.py`)
`technical_compliance` (giữ nguyên comparator), `editorial_semantic_quality` (gate V19 hiện có), `story_performance_quality` (mới). **Không lấy trung bình.** Publication PASS chỉ khi cả ba PASS **và** `HUMAN_VISUAL_REVIEW == APPROVED` (mặc định `VISUAL_REVIEW_PENDING`). Hợp đồng Studio đã thống nhất với Track A (§7.3).

12 gate `story_performance_quality` và cách đo **chống gian lận**:

| Gate | Đo cái gì | Ngưỡng khởi điểm | Chống gian lận |
|---|---|---|---|
| `FOCAL_CLARITY` | số focal quan trọng đồng thời / beat | ≤ 2 | đếm từ IR **và** kiểm tra pixel (vùng focal phải có biến thiên ≥ δ) |
| `VISUAL_VERB_COVERAGE` | % beat có `visual_verb` thực sự vẽ ra | ≥ 70 % (trừ `calm_evidence`) | verb phải có entity/prop/character thay đổi vị trí/trạng thái đo được |
| `CHARACTER_REACTION_COVERAGE` | % thời lượng có character/entity biểu cảm | 25–45 % (chủ đề phù hợp) | tính thời lượng *nhìn thấy* ≥ kích thước tối thiểu |
| `MAP_ONLY_STREAK` | streak thụ động (không đổi focal/stage/identity/character) | ≤ 1.8 s trong 8 s đầu, ≤ 2.8 s phần giải thích | đổi nhãn/đếm số/camera trôi **không** tính là thay đổi |
| `VISUAL_MODE_DIVERSITY` | % một mode | ≤ 45 % | — |
| `TEXT_DENSITY` | từ hero đồng thời + từ tổng | ≤ 8 hero | cộng cả label Cesium + diagram |
| `SHOT_SCALE_DIVERSITY` | số bậc scale khác nhau / 8 s | ≥ 2 | phân loại theo framing thật |
| `HOOK_TRANSFORMATION_RATE` | thay đổi **nghĩa** trong 3 s đầu | ≥ 2 | một thay đổi "có nghĩa" = đổi focal / reversal / stage / expression / vị trí entity vượt δ / từ vựng mới ≥ 2 token |
| `PAYOFF_CADENCE` | reveal/reversal/mini-payoff | mỗi 7–10 s ≥ 1 | payoff phải đổi nghĩa so với beat trước |
| `MOTION_PROFILE_DIVERSITY` | số profile khác nhau | ≥ 3 / 15 s | cấm cùng profile liên tiếp > 2 beat |
| `SFX_ACTION_ALIGNMENT` | cue ↔ thay đổi nhìn thấy trong ±80 ms | 100 % cue foreground | cue mồ côi ⇒ FAIL (bắt đúng lỗi `badge_reveal` giả) |
| `HUMAN_VISUAL_REVIEW` | con người duyệt | `APPROVED` | không thể tự điền |
| *(thêm)* `ANTI_BENCHMARK_GAMING` | beat/sự kiện không đổi pixel | 0 | so ảnh đầu/cuối beat trong vùng focal; phát hiện sự kiện giả/lặp |

---

## 5. Exact change list by file/module

**Mới (không đụng file cũ):**
- `engine/v23/__init__.py`, `beat_schema.py`, `beat_compiler.py`, `stage_director.py`, `character_performance.py`, `characters/{mascot.py,country_actor.py,entity_actor.py,expressions.py,poses.py}`, `motion_director.py`, `country_identity_policy.py`, `focal_budget.py`, `sound_director.py`, `engagement_qa.py`, `pipeline.py` (adapter chính `apply_v23(timeline, preset, folder)`), `render_layers.py` (vẽ layer V23 lên canvas).
- `presets/vebay_v23.json` (`enable_v23: true`, `editorial_mode: "v23_story_performance"`, `art_direction_profile: "animated_editorial_earth_v23"`), `presets/art_direction/animated_editorial_earth_v23.json`.
- `tests/test_v23_*.py` (xem §6).
- `episodes/<ID>/narrative_beats.json` cho 4 episode benchmark (dữ liệu episode-local, suy ra từ script có sẵn — **không thêm fact mới**).
- `reports/VEBAY_23_IMPLEMENTATION_REPORT.md`.

**Adapter mỏng, được cổng bởi `enable_v23` (V19–V22 không đổi hành vi):**
- `build_episode.py`: 1 điểm dispatch trong `apply_preset_to_timeline` (`if preset.get("enable_v23"): return apply_v23(...)`) + ghi `narrative_beats`, `editorial_mode`, `art_direction_profile` vào `episode_timeline.json`.
- `engine/director_animation_compiler.py`: nhận `narrative_beats` để dựng `reference_edit_plan` (events từ beat) và **bỏ sự kiện `payoff_lock`/`subtitle` giả khi V23 bật**.
- `engine/cinematic_earth_renderer.py` + `engine/cinematic_earth_web/runtime.js`: `identity_windows`, `story_stage` grade, `cutaway_windows` suy từ beat (mặc định giữ nguyên).
- `engine/overlay_engine.py`: gọi `engine/v23/render_layers.py` khi timeline có `narrative_beats`; thêm profile easing mới (không đổi `motion_ease` cũ).
- `engine/sfx_engine.py`: nhận `sfx_events` từ `sound_director` (không đổi `plan_event_sfx` cũ).
- `engine/vieneu_provider.py`: nhận `prosody_hint` theo beat (mặc định giữ nguyên, **giữ Hải Đăng**).
- `engine/script_country_flags.py`: xuất `identity_mode` mặc định `outline` khi V23 bật.
- `tools/benchmark_comparator.py`: khi `editorial_mode == v23_story_performance` gọi `engine/v23/engagement_qa.py` để thêm `editorial_semantic_quality` + `story_performance_quality`; giữ nguyên khoá cũ (`technical_compliance`, `artistic_semantic_review`) cho tương thích.
- `engine/art_direction_v19.py`: chỉ thêm hàm dedup số mở rộng (không đổi gate cũ).
- `.vebay/agent_coordination.json`: cập nhật owner file.

**Không đụng (Track A):** `backend/*`, `scripts/render_cinematic_earth.mjs`, `scripts/codex_fallback.ps1`, `engine/openrouter_client.py`, `requirements.txt`, `.gitignore`, `.env.example`, `Dockerfile`, `.dockerignore`, `DEPLOY.md`, `tests/test_studio_preset_api.py`, `tests/test_overlay_engine.py`, `tests/test_codex_fallback.py`. **`frontend/src/*`**: Track A đang tách `main.tsx` ⇒ Track B chỉ thêm UI V23 vào `frontend/src/components/*` sau khi Track A xong và sau APPROVE.

---

## 6. Test and render plan

### 6.1 Lát cắt dọc (mỗi lát: test liên quan → render 8–20 s → xem bằng mắt)
1. **Narrative schema + beat compiler** — `tests/test_v23_beats.py`
2. **Adaptive map/story stage** — `tests/test_v23_stage.py` (+ preview 540p)
3. **Character & expression system** — `tests/test_v23_character.py`
4. **Motion performance director** — `tests/test_v23_motion.py`
5. **Typography/focal-budget + contextual country identity** — `tests/test_v23_focal_identity.py`
6. **Event-driven sound design** — `tests/test_v23_sound.py`
7. **Engagement QA + comparator** — `tests/test_v23_engagement_qa.py`
8. **Render 4 episode benchmark A/B (V22 vs V23)**.

### 6.2 Test bắt buộc (đủ danh sách yêu cầu)
beat schema + không overlap/gap; mapping `narrative_role → motion/stage profile`; focal budget; text density + dedup số; contextual country identity; sensitive-topic humor suppression; map-only streak; character reaction coverage; event-driven SFX alignment; **tất định theo seed (ở tầng IR, không so byte MP4)**; tương thích ngược V19–V22 (`vebay_master` render không đổi IR/plan); đa độ phân giải `540x960 / 720x1280 / 1080x1920` (safe zone, kích thước tối thiểu silhouette); không tile thiếu/overzoom/label collision (dùng lại test hiện có); **test chống gian lận** (beat/sự kiện không đổi pixel phải FAIL; sự kiện giả `payoff_lock` bị bắt).

### 6.3 A/B công bằng
Cùng `script.md` của Point Nemo / Malacca / Nile / Suez; V22 dùng bản `animatic_540p30.mp4` đã upload (đã có), V23 render mới `540x960@30`; candidate cuối `1080x1920@60` (profile D). Với mỗi episode xuất: MP4, contact sheet ≥ 12 frame, **hook strip 0–3 s dày**, JSON metrics 3 tầng, bảng before/after, lỗi còn lại, `human_review_signoff.json` ở trạng thái thật (`PENDING`). Sau mỗi lần render + upload: chạy `python tools/disk_guard.py --cleanup --purge-drafts --clean-system-temp` (render `1080p60` sinh hàng GB frame).

---

## 7. Risks and rollback

### 7.1 Rủi ro
| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Chất lượng mascot/character vector ở 540p (nhìn "overlay", không hòa cảnh) | Cao | grade `story_stage`, viền/bóng/tint thống nhất, review bằng mắt từng lát; chấp nhận lặp thiết kế |
| Khoảng trống: không có mascot Vary gốc | Cao | câu hỏi §8; mặc định thiết kế gốc |
| Beat tự suy ra (heuristic tiếng Việt) bịa visual verb sai/hài sai | Cao | ưu tiên `narrative_beats.json` soạn tay; fallback `reveal`; humor guard; human review |
| Gate bị "game" bằng sự kiện vô nghĩa | Cao | `ANTI_BENCHMARK_GAMING` + kiểm pixel + loại bỏ sự kiện giả hiện có |
| H.264 không tất định (PSNR 49.45 dB giữa 2 lần render cùng input) | Trung | test tất định ở tầng IR; MP4 so sánh có dung sai |
| Thời gian render tăng, GPU tranh với Track A | Trung | khóa GPU qua `.vebay/agent_coordination.json`, dọn đĩa sau mỗi render |
| `faster-whisper` thiếu/chậm | Thấp | fallback ước lượng envelope + `timing_confidence` |
| Va chạm file với Track A (`main.tsx`, `local_studio_api.py`) | Trung | chỉ ghi artifact theo hợp đồng; UI V23 sau khi Track A tách xong |

### 7.2 Rollback
- Toàn bộ V23 sau `enable_v23`; tắt cờ ⇒ đường V22 nguyên vẹn. Tập sửa file cũ ≤ 9 điểm adapter, mỗi điểm bọc `if enable_v23`.
- Module mới nằm trong `engine/v23/`, `presets/*v23*`, `tests/test_v23_*`, `episodes/<ID>/narrative_beats.json` ⇒ xóa là xong.
- Không `git commit`/`reset` (rule dự án); rollback bằng bỏ cờ hoặc `git checkout -- <file adapter>` do người dùng quyết.

### 7.3 Hợp đồng Studio với Track A (đã nhận)
`reports/benchmarks/<preset>/benchmark_report.json` có 3 tầng độc lập; `hook_contact_strip.png` tại `reports/benchmarks/<preset>/` hoặc `reports/`; `episode_timeline.json` có `editorial_mode`, `art_direction_profile`, `narrative_beats`; `reports/human_review_signoff.json` mặc định `PENDING`/`AUDIO_LISTENING_PENDING`, không bao giờ tự `APPROVED`, tự về `PENDING` khi MP4 đổi.

---

## 8. Acceptance criteria (kiểm chứng được)
1. `python -m unittest discover -s tests` **0 fail** (≥ 294 test cũ + test V23 mới); render V22 `vebay_master` sau thay đổi cho IR/plan **giống hệt** trước (test tương thích ngược).
2. 4 episode V23: `story_performance_quality` PASS đủ 12 gate + `technical_compliance` PASS + `editorial_semantic_quality` PASS; **không** có cue SFX mồ côi; **không** có sự kiện giả; `HUMAN_VISUAL_REVIEW` ở trạng thái thật (`PENDING` tới khi người duyệt).
3. 3 giây đầu mỗi tập có ≥ 2 thay đổi **có nghĩa** (đo bằng IR + kiểm pixel), và hook **không** đồng dạng 4/4 (không cùng cơ chế đếm số).
4. Character/entity biểu cảm hiện diện 25–45 % thời lượng ở chủ đề phù hợp; beat `serious` không có hài.
5. Không có full-polygon flag blanket kéo dài; không có `flag fill + badge + pill` đồng thời nếu thiếu `editorial_reason`.
6. Overzoom `false`, tile thiếu `0`, label collision `0`, safe zone đạt ở 540p/720p/1080p.
7. Giọng **Hải Đăng (`vieneu`/`v3turbo`)**, stereo 48 kHz, `[-15,-13] LUFS`, `AUDIO_LISTENING_PENDING` giữ nguyên.
8. Không dùng từ "surpass reference" trước khi có so sánh mù bởi người; báo cáo cuối nêu rõ giới hạn.

---

## 9. Questions / blockers (chỉ những câu đổi kiến trúc đáng kể)

1. **Mascot gốc**: repo **không có** file mascot phi hành gia của Vary Discover. (a) Bạn cung cấp file/ảnh tham chiếu + xác nhận bản quyền để V23 dựng rig vector bám theo; hay (b) cho phép V23 tự thiết kế một phi hành gia **gốc** (mặc định, dựa trên `draw_mini_astronaut` nhưng thêm biểu cảm/pose)?
2. **Mô hình tác giả hóa beat**: V23 lấy beat từ `episodes/<ID>/narrative_beats.json` **soạn tay** (tôi viết cho 4 episode benchmark, chỉ diễn lại fact đã có trong script, bạn duyệt) + compiler tự suy fallback — hay muốn compiler tự suy hoàn toàn (kém tin cậy hơn, dễ hài sai)? Mặc định đề xuất: **hybrid**.
3. *(Không chặn, có mặc định)* Căn chỉnh từ-theo-từ dùng `faster-whisper` (đã có trong repo) nếu import được; nếu không thì ước lượng từ `speech_envelope` và gắn `timing_confidence`.

---

## 10. Trạng thái
**Chờ `APPROVE V23`.** Chưa có thay đổi nào ở `engine/`, `presets/`, `tools/`, `backend/`, `frontend/`, `scripts/`, `tests/`, `build_episode.py`. File duy nhất tạo trong Phase A: báo cáo này.
