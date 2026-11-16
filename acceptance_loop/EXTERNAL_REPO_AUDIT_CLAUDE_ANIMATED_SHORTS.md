# BÁO CÁO AUDIT: Repo ngoài `mromidev/claude-animated-shorts`

**Ngày:** 2026-11-12 · **Người thực hiện:** External Repo Audit agent (subagent của ATLAS)
**Repo ngoài (read-only):** `~/workspace/external/claude-animated-shorts/` (commit `e3b817b`)
**URL:** https://github.com/mromidev/claude-animated-shorts.git
**Working tree:** `~/workspace/video-16x9-v2/` (package `ai_clip_studio`)
**Ngôn ngữ báo cáo:** tiếng Việt, thuật ngữ kỹ thuật giữ tiếng Anh.

> **Kết luận ngắn:** Repo này KHÔNG phải skill của RicksClips và KHÔNG liên quan tới RicksClips.
> Đây là một Claude skill độc lập của Mr omi, làm phim ngắn dọc (vertical) bằng three.js
> trong Remotion, không dùng AI video generator. Phần có giá trị nhất cho AI Clip Studio là
> **phương pháp đo đạc** (measured numbers) và **kỹ thuật tổng hợp** (ink pass, thin-lens DOF,
> colour grade, pure-synthesis audio, frame QA detection) — còn **nội dung** của nó (nhân vật
> bean-head, camera lướt/creep, tiếng Anh, không caption, truyện cây cầu) thì **xung đột trực
> tiếp với các rule đã khóa của Mai** và bị REJECT. Đã tích hợp 3 module mới (new files only),
> 63/63 tests pass, chưa wire vào pipeline/renderer/server.

---

## 1. Repo này là gì — và không phải là gì

### 1.1. Mai đã hỏi gì

Ngày 2026-11-12 11:10, Mai gửi link repo và viết: *"tích hợp thêm cái này nếu có gì hay thì
tích hợp vào cho tôi vì nó là skipl edit của rickclip thì phải"* — tức Mai tin rằng đây là một
skill liên quan tới RicksClips ("skill edit" của RicksClips).

### 1.2. Thực tế đã xác minh bằng cách đọc code

| Hạng mục | Kết quả xác minh |
|---|---|
| Tác giả | **Mr omi** (độc lập). Không có affiliation nào với RicksClips trong README, SKILL.md, LICENSE, hay bất kỳ file nào. |
| Loại repo | Một **Claude skill** tên `cartoon-3d-short`: hướng dẫn + template code để Claude tự build phim ngắn hoạt hình. |
| Sản phẩm đã chứng minh | **Một** phim ngắn duy nhất: *"The Bridge That Fell for a Song"* (67 giây, cầu Broughton 1831, 74 lính). Composition `BridgeShort`, 1080×1920, 30 fps, export cuối 2K dọc 1440×2560. |
| Render stack | **three.js (r175) trong Remotion 4.0.290** + `@react-three/fiber` + `postprocessing` 6.37.2, chạy trên máy của user. **Không dùng AI video generator.** |
| Phương pháp | Tác giả nghiên cứu **riêng tư (privately)** 20 phim ngắn của **một channel không nêu tên** (không phải RicksClips — SKILL.md cấm nêu tên channel đó), đo đạc từng khung hình, viết thành 7 báo cáo số liệu, rồi tái tạo "look" đó bằng code của riêng mình. |
| Nhân vật | Nhân vật 2D phẳng (flat cards) vẽ bằng Canvas2D, đặt trong thế giới 3D (billboards). |
| Âm thanh | **100% tổng hợp bằng numpy/scipy** (không sample tải về, không network) + voice đọc ngoài repo. |
| Quy mô | 36 MB, 127 files. Text: 12.522 dòng (không tính `.git`, `references/frames`, `references/sheets`). 1 commit duy nhất. |

### 1.3. Những gì repo KHÔNG có (đã xác minh — quan trọng)

| Thứ còn thiếu | Bằng chứng |
|---|---|
| **Kenney CC0 assets** | **Zero file `.glb`/`.gltf`/`.fbx`/`.obj` trong repo.** `world.ts:loadKit()` load 26 file GLB từ `staticFile('bridge/kenney/<name>.glb')` — tức thư mục `public/` của Remotion project bên ngoài repo. Lỗi load bị nuốt lặng (`.catch(() => [n, null])`) nên prop thiếu sẽ **biến mất âm thầm** khỏi render. Cây/cỏ/bụi/hàng rào/banner đã được thay bằng procedural geometry (MAT pass); còn lantern/stall/cart/windmill/canoe/hoa/lily sẽ mất hẳn nếu không có file ngoài. |
| **Voice files** | Không có thư mục `voice/`. `mix.py` đòi `voice/voice.wav` + `voice/words.json` từ bên ngoài. Không có voice thì không mix được. |
| **Measurement scripts** | Các báo cáo trích dẫn scripts/crops/CSV đo đạc nhưng **chỉ có file `.md` được ship** — không thể chạy lại phép đo để kiểm chứng. Số liệu được tin ở mức "đọc báo cáo", không phải "tái tạo". |
| **Tests** | Repo không có test nào. Mọi con số "verified" trong báo cáo của họ đều là self-reported. |
| **Remotion project** | Không có `package.json`, không có `src/`, không có `public/`. Đây là **templates + docs**, không phải project chạy được ngay. |

### 1.4. Hai frame reference đã xem (read-only, local, không copy)

Đã xem 2/38 frame trong `references/frames/` (`short01_0060.jpg`, `short01_0180.jpg`) để
ground các verdict về look. Quan sát trực tiếp: nhân vật bean-head đầu tròn trắng, outline dày,
caption một từ ("steer", "And up", chữ trắng viền đen, giữa-dưới), thế giới 3D vẽ tay có ink
lines, DOF làm mờ background, grade xanh tím mạnh ở cảnh đêm. Tất cả khớp với số liệu trong
các báo cáo. **Không copy, không upload, không đưa frame nào vào working tree.**

---

## 2. License

- **LICENSE (15 dòng, đã đọc):** MIT, **Copyright (c) 2026 Mr omi**. Code + docs đều MIT.
- **Reference frames:** README nói rõ *"included for style study only"*; SKILL.md: video của
  channel được nghiên cứu là *"private study material. Never upload, publish or send them"*,
  cấm copy scripts/characters/shots của channel đó, cấm nêu tên channel trong voice-over hay
  description. README: *"Story, characters and voice should always be your own. Use the
  references for the look, not the content."*
- **Tuân thủ trong audit này:** chỉ adapt **techniques + measured values**; mọi file mới đều
  mang MIT attribution header; file NOTICE đầy đủ tại
  `~/workspace/video-16x9-v2/THIRD_PARTY_NOTICES.md` (ghi rõ từng file lấy/adapt gì + loại trừ
  explicit `references/frames/` + `references/sheets/`).
- **Kenney assets (nếu dùng sau này):** CC0 — nhưng assets không có trong repo, nên chưa có
  gì để ghi nhận. Nếu Phase 2 muốn dùng Kenney kit thì phải tự sourcing + ghi NOTICE riêng
  (xem verdict V48, FLAG-FOR-MAI).

---

## 3. Phương pháp audit — đã xác minh bằng gì, chưa chạy gì

### 3.1. Đã đọc toàn bộ (static analysis)

| Nhóm | Files (tất cả đã đọc full) |
|---|---|
| Docs | `README.md`, `SKILL.md`, `LICENSE`, `references/STYLE_BIBLE.md`, `references/reports/CONTEXT.md` + 7 reports (`motion`, `depth`, `characters`, `lighting`, `outlines`, `grade`, `textures` — tổng ~4.100 dòng) |
| Bridge TS | `story.ts` (348), `lights.ts` (63), `shade.ts` (77), `cardshade.ts` (85), `ink.ts` (393), `lensblur.ts` (139), `grade.ts` (179), `toon.ts` (909), `cast.ts` (473), `build.ts` (703), `paint.ts` (720), `world.ts` (578), `Bridge.tsx` (116) |
| Audio Python | `timeline.py` (169), `dsp.py` (350), `sfx.py` (348), `sfx_gen.py` (570), `music.py` (389), `instruments.py` (291), `mix.py` (354), `cues.md` (442, generated output) |
| Scripts + templates | `short_qa.py`, `sbs_sheet.py`, `bridge_merge.py`, `bridge_shots.py`, `bridge-stills.mjs`, `SCRIPT_example.md`, `sandbox_index_example.tsx` |
| AI Clip Studio (đối chiếu) | `product_renderer.py`, `camera_planner.py`, `qa_gates.py`, `audio_events.py`, `animation/rig.py`, `animation/character_art.py`, `motioncanvas25d/World25D.ts`, `youtube_16x9/pipeline/evaluate_16x9.py` — xem §7 để biết hash/mtime tại thời điểm đối chiếu |

### 3.2. Đã chạy

- **63 unit tests mới** cho 3 module tích hợp (xem §5): 63/63 pass, cả dotted-name lẫn discovery.
- **1 integration test** encode video thật bằng ffmpeg (`testsrc` + sine) và chạy decode + analyze.
- Lệnh `grep`/`find`/`stat`/`sha256sum` để xác minh Kenney/voice absence và ghi hash file đối chiếu.

### 3.3. KHÔNG chạy (theo hard exclusions + tính chất repo)

- **Không chạy bất kỳ code nào của repo ngoài** (không Remotion/Node render — skill tự cảnh báo
  mỗi bundle ~1.3 GB; không chạy `mix.py`/`sfx.py` — cần voice files không tồn tại và sẽ ghi
  file ra ngoài scratch dir).
- **Không network call nào từ code của repo.** Tính pure-synthesis của audio được xác minh bằng
  đọc imports: `dsp.py`/`sfx_gen.py`/`instruments.py` chỉ import `numpy`/`scipy` (+ `wave` cho
  I/O); không import network, không đọc sample files, không có URL. `mix.py` chỉ đọc
  `voice/voice.wav` + `words.json` local và gọi ffmpeg cho ebur128 cross-check.
- **Không Drive upload, không GitHub push, không copy `references/frames` hay `references/sheets`.**
- **Không sửa bất kỳ file hiện có nào.** Chỉ tạo file mới (3 modules + 3 test files + NOTICE + báo cáo này).

### 3.4. Lưu ý về độ tin cậy của số liệu nguồn

- `motion.md` tự **đính chính** STYLE_BIBLE: mô tả "ease-out burst" của bible là sai do lỗi
  integer phase correlation; camera moves thực tế là symmetric ease-in-out. Báo cáo này dùng
  số liệu của `motion.md`, không dùng bible, cho camera.
- `grade.ts` tự cảnh báo: preset fitted **over-correct** sau khi world được relight; preset
  gentle round-2 (`GRADE_DAY2`/`GOLDEN2`) mới là preset đang dùng. Module `look_targets.py`
  giữ cả hai và ghi rõ điều này.
- Các báo cáo ghi "ours computed from code, not rendered" ở một số chỗ (motion.md) — tức một
  phần số liệu "ours" là tính từ code, không phải đo từ render thật.

---

## 4. Bảng verdicts (50 items)

Quy ước: **ADOPT** = đã tích hợp (new files only, có tests) · **ADAPT** = có giá trị, cần
rework/port, để Phase 2 · **REJECT** = xung đột rule hoặc story-specific, không lấy ·
**FLAG-FOR-MAI** = cần Mai quyết trước khi đụng tới. "Rule" tham chiếu tới standing rules của
Mai (§2 trong task): 16:9/1080p/24fps · vi-VN + subtitles bắt buộc · character art LOCKED
(PREMIUM_STICKMAN, head_ratio 0.34) · camera FIXED trong shot, đổi góc BY CUT, F2 standing-box ·
không AI video · first-person, không narrator · general reusable code · không Master khi chưa
duyệt. Thêm tham chiếu: channel study `@giaothucngay30` rules R1–R10
(`CHANNEL_STUDY_GIAOTHUCNGAY30.md`).

### 4.1. Look system (ink / DOF / grade / light / textures / world)

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V1 | InkPass (world ink lines, separate Pass, normal+depth re-render) | **ADAPT** | Cơ chế đúng và đo đạc kỹ, nhưng three.js/R3F-only — không port được sang 2D `product_renderer`. Chỉ dùng được cho `motioncanvas25d` Three.js path. Không xung đột rule nào nếu áp cho world geometry. | `ink.ts` (393), `outlines.md` |
| V2 | LensBlur thin-lens DOF (2-stage, 64-tap Vogel disc, CoC) | **ADAPT** | Như V1: three.js-only. Bảng C_inf + "NO rack focus inside shots" đã đưa vào `look_targets.py` làm target đo. DOF trong shot tĩnh không vi phạm fixed-camera. | `lensblur.ts`, `depth.md` §6, `story.ts` DOF table |
| V3 | GradeEffect + presets (7-knot Hermite + zone sat + 3-way tint + vignette) | **ADAPT** | Math port được (đã port curve + tangents vào `look_targets.py`), nhưng preset fitted cho renderer khác — source tự cảnh báo over-correct. Cần re-fit trên renderer của AI Clip Studio trước khi áp. Hướng grade là creative call (V49). | `grade.ts`, `grade.md` |
| V4 | Two-tone shading + LIGHTS presets (lit/shade/lift) | **ADAPT** | Values portable (đã freeze vào `look_targets.py`). Cơ chế `shade.ts` là LFB string-replace hack, **fragile theo đúng three r175** (throw nếu chunk đổi) — không port nguyên xi. | `shade.ts`, `lights.ts`, `lighting.md` |
| V5 | Sky 5-stop shader + fog = horizon colour | **ADAPT** | Values đã freeze. Sky 2-stop mix qua grey là bug đã đo — bài học áp dụng được cho cả 2D sky gradient. Cơ chế shader thuộc 25D path. | `world.ts` skyMat, `lights.ts` LOOK, `depth.md`, `textures.md` §5.2 |
| V6 | Painted texture painters (planksHD/stoneHD/cobbleHD/roofHD/grassHD/facadeHD/water/cloud) | **ADAPT** | Kỹ thuật + texel-density targets có giá trị cho F5/V1 environments, nhưng là TS Canvas2D — cần port. Số đo (gap ΔL* 40–48, mortar 2.8–4.5px, joint ΔL* 10) làm target QA được. Không lấy layout/sheet cụ thể. | `paint.ts` (720), `textures.md` |
| V7 | Batch merging + Strand + sight-line culling | **ADAPT** | Kỹ thuật chung tốt: 1 mesh/material, tube dọc path rebuild mỗi frame, ray-AABB test để prop không chắn lens. Áp cho 25D + scene dressing (F5). Không xung đột rule. | `build.ts` Batch/Strand/inTheWay, `world.ts` sightLines |
| V8 | Procedural vegetation + houses (clustered spheres, gabled houses + relief) | **ADAPT** | Pattern generator chung có giá trị cho LOCATION system; STYLES palette + relief notes hữu ích. KHÔNG lấy tọa độ town Broughton (V11). | `build.ts` addVeg/house/houseDetail |
| V9 | Water shader (depression-angle gradient + R/G/B mark data textures) | **ADAPT** | Cơ chế + thống kê marks (area far 1.5–5%, crest +8..+13 L*) portable sang 25D. Bản 2D hiện tại không có water shader — để Phase 2. | `world.ts` WATER_COL, `paint.ts` waterMarks |
| V10 | Cloud sprites 3 tones, flat soft bottom, no outline | **ADAPT** | Values (lit/mid/shade palettes day + golden) + cấu trúc layer. Dễ port sang cả 2D. Không xung đột. | `paint.ts` cloudHD, `textures.md` |
| V11 | Bridge town layout + `buildTown` coordinates | **REJECT** | Story-specific hoàn toàn (Broughton 1831: quay, mill, church, park). Vi phạm general-code boundary nếu lấy. | `build.ts` buildTown |
| V12 | `story.ts` bridge physics + shot plan (deck bounce, collapse, SHOTS) | **REJECT** | Story-specific + per-story hardcoding. Chỉ đọc để hiểu, không lấy code. | `story.ts` |

### 4.2. Camera system

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V13 | Per-shot camera keys `{pos, look, fov, roll}` + `cut: true` keys | **ADAPT** | Geometry của key (position/target/fov/roll) đúng hướng F9 yêu cầu (real per-shot viewpoint change). Chỉ lấy **keys có `cut: true`** + keyEnd stability; bỏ mọi glide nối giữa keys. F9 sở hữu wiring. | `story.ts` Key/run/keyEnd, `world.ts` update() |
| V14 | Glide/creep grammar: mọi framing đều push-in, `pushK`, `dolly`/`zoom`, crane Bézier, whip pans, roll moves | **REJECT** | **Xung đột trực tiếp verdict camera của Mai** (fixed trong shot, đổi góc by cut) + channel study R9 (camera STATIC trong shot, không pan/tilt/dolly/zoom/tracking nào được quan sát). "Every hold creeps" chính là thứ Mai bảo review. | `story.ts` CAMS/pushK/rolled/S15c, `motion.md` |
| V15 | XFADE crossfades (6–8f) + FLASH_AT white flash | **REJECT** | Crossfade giữa shots xung đột hard-cut rhythm (R8: ~2–5s/shot, hard cuts). Flash là story device của riêng phim cầu. QA module hỗ trợ planned-flash exclusion nhưng không áp flash vào render. | `story.ts` XFADE/FLASH_AT/layersAt, `Bridge.tsx` |
| V16 | Impact kicks (7-frame sign-flip shake, ~3px @720p, roll ±0.004 rad) | **FLAG-FOR-MAI** | Là within-shot camera effect → cần Mai duyệt trước khi dùng (fixed-camera rule). Values đã ghi vào `look_targets.TIMING` để tham khảo, không wire. | `story.ts` KICKS/kickAt, `motion.md` |
| V17 | FOREGROUND framing props (near objects, không qua sight-line filter) | **ADAPT** | Cơ chế map thẳng sang R5/R10 (foreground occlusion thay cho shot-reverse-shot). Cần F9 staging + LOCATION data (Gemini traits), không hardcode cart/bush. | `story.ts` FOREGROUND, `world.ts` fgs, `build.ts` kitClone |
| V18 | DOF table per-shot + focus on eyes/boots | **ADAPT** | Đã freeze vào `look_targets.DOF_CINF`. Không rack focus — khớp fixed-camera. Wiring thuộc 25D post chain. | `story.ts` dofAt, `Bridge.tsx` focus |
| V19 | Camera height / headroom / horizon values | **ADOPT** | Giá trị đo thuần túy, không xung đột: camera height 0.79× character height, 82% eye level, headroom CU 0.28 / MS 0.35 / FS 0.38 / WS 0.50, horizon y 0.45. Đã đưa vào `look_targets.py` làm measurement targets. | `depth.md` §2–3 |

### 4.3. Character system

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V20 | Bean-head construction + FACE table + superellipse heads + 14 expressions vẽ sẵn | **REJECT** | **Xung đột locked character art**: H/W 0.93, 3.5 head-heights, brows luôn vẽ, lidded eyes — khác PREMIUM_STICKMAN đã duyệt (head_ratio 0.34, round head, neutral face không brows). Không redesign nhân vật. | `toon.ts` headBlob/FACE/faceFront, `characters.md` |
| V21 | Pen API shading mechanisms (shadedFill crescent, gradFill, inkRing thick-thin `w(θ)=w0(1+k·cos)`) | **ADAPT** | Cơ chế shading/outline tổng quát, không gắn proportions. Tham khảo cho `character_art.py`/`environment_art.py` nếu cần crescent shading — nhưng line language hiện tại (even outline 0.028H) đã khóa, nên chỉ dùng khi Mai duyệt thay đổi art. | `toon.ts` Pen class |
| V22 | Walk mechanisms: stance foot planted, swing cycloid, hip height từ leg geometry, lean curve | **ADAPT** | Cơ chế IK đúng đắn, khớp hướng rig hiện tại (`ik_2bone` đã có). Lấy mechanism, KHÔNG lấy số cadence (V24). So sánh với rig v6/v7 trước khi sửa gì. | `toon.ts` bodySide/ik, `motion.md` |
| V23 | Blink timing + reaction lead + anticipation timing | **ADAPT** | Micro-values không xung đột drawing: blink 4f half/shut/shut/half, gaps 0.5–2.3s, blink qua expression swap; LEAD 2f trước word onset; anticipation 2–3f crouch / 3f+6f+1f thrust. Đã ghi PROPOSED vào `look_targets.TIMING` kèm hàm đổi fps. Rig/character_art hiện chưa có blink mechanism — cần implement mới, không sửa art. | `cast.ts` lidAt/LEAD/hammerK, `motion.md` |
| V24 | Walk cadence numbers (2–3.3 steps/s, bob 3–7% H, lean 1→5–7°) | **FLAG-FOR-MAI** | Số liệu từ **channel khác** (không phải RicksClips). Rig hiện tại khóa theo ước lượng RicksClips (70–90 steps/min, stride 0.25H, lean 0.12 rad, bob 0.015). Hai reference mâu thuẫn — Mai quyết reference nào govern trước khi đổi số nào. | `motion.md`, `rig.py` gait comments |
| V25 | Contact-shadow blobs (multiply, tight pool + tail away from sun, length ~1.6/tan(el)) | **ADAPT** | Cơ chế tốt, khớp "feet on ground, không float". `product_renderer` đã có contact shadows — so sánh và nâng cấp, không thay thế mù quáng. | `cast.ts` blob/fxShadow/fxContact, `lighting.md` |
| V26 | Canvas Pool dedup + distance tiers (3.0×/1.8×/0.8×/0.4×) | **ADAPT** | Kỹ thuật performance chung (cache drawing theo key, resolution theo khoảng cách). Áp cho 25D/billboard path nếu có; 2D path vẽ trực tiếp nên chưa cần. | `cast.ts` Pool/tier |
| V27 | Crowd/stage structure (`stage()`/`column()`/`sitters()` per-shot staging) | **ADAPT** | Pattern tổ chức staging theo shot là chung; code thì story-specific (74 lính, tọa độ cầu). Tham khảo cấu trúc cho planner, không lấy code. | `cast.ts` stage/column |
| V28 | Effect sprites (burst/splash/puff/stars/ring/note/cloud) | **ADAPT** | Kỹ thuật procedural effect sprites 2D là chung; nội dung effect phải theo script data (Gemini traits), không hardcode sign/plank/drum của cầu. | `toon.ts` fx* |

### 4.4. Audio system

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V29 | Pure synthesis đã xác minh (numpy-only, không sample, không network) | **ADOPT** | Đã verify bằng đọc imports toàn bộ audio files. Prototype `synth_sfx.py` (modal/thump/clink/footstep/noise_burst + WAV out) chứng minh kỹ thuật đứng một mình. Chỉ sinh sound khi gọi explicit — không invent cue, không auto-place. | `dsp.py`, `sfx_gen.py`, `instruments.py` imports |
| V30 | DSP kit: filters, reverb IR, BS.1770-4 loudness, limiter, WAV I/O | **ADAPT** | Giá trị cao cho Stage 3 SFX wiring + QA (hiện không có loudness metering nào trong tree). Cần scipy port đầy đủ — prototype hiện tại cố tình numpy-only. Ưu tiên Phase 2: loudness kit trước (đo), limiter sau. | `dsp.py` (350), `mix.py` limiter |
| V31 | Cue-list SFX architecture + voice-relative LU normalization + distance FX | **ADAPT** | Kiến trúc tốt: mỗi event có naive level (LU vs voice), applied = naive −6dB + distance/intensity offsets, beds đo integrated. Tham khảo cho Stage 3 SFX wiring — nhưng cue PHẢI từ script data, không tự sinh. Distance FX (gain/LPF/reverb theo khoảng cách camera) là kỹ thuật chung. | `sfx.py` Cue/render, `timeline.py` dist_fx |
| V32 | Music ducking keyed từ word timings (−3 dB, pre 0.08/post 0.12, att 0.07/rel 0.45) + per-section targets | **ADAPT** | Cơ chế duck theo word spans (không theo audio) là đúng hướng cho audio-driven timeline. Số −3dB KHÔNG lấy nguyên: `audio_events.py` đang duck −14dB, music targets −9.5..−12 LU — hai convention khác nhau, cần đối chiếu khi wire, không áp số mù quáng. | `mix.py` duck_db/MUSIC_TARGET/DIPS, `audio_events.py` DUCKING_DB |
| V33 | Instrument synthesizers (brass/mallets/winds/drums/strings/pad/whistle) | **FLAG-FOR-MAI** | Toolkit tổng hợp nhạc cụ đầy đủ và original, nhưng **hướng music** (nhạc tổng hợp vs nhạc library/licensed vs Gemini-spec) là quyết định của Mai + V1 §15 (Gemini supply music traits). Không build score generator khi chưa có quyết định. | `instruments.py` (291) |
| V34 | `music.py` march composition (Bb major, 120 bpm, sections theo phim cầu) | **REJECT** | Sáng tác gắn chặt story cầu + beat grid = step grid của riêng phim đó. Lấy làm nhạc cho script khác là vi phạm general-code + invent content. | `music.py` THEME/build/SECTIONS |
| V35 | Formant English voices (`hurrah`/`babble` — "hurrah", "hooray", "hey") | **REJECT** | Nội dung tiếng Anh, xung đột vi-VN. Cơ chế formant (`vox`) thì chung nhưng vowel tracks là tiếng Anh — không dùng cho dialogue/crowd Việt. | `sfx_gen.py` vox/babble/hurrah, VOW table |
| V36 | Non-verbal vocalizations (`oof`/`ugh`/`oh`/`ow`/`whoa`, groans) | **FLAG-FOR-MAI** | Không phải dialogue, là SFX giọng người (impact/grunt). Có thể chấp nhận làm SFX tổng hợp, nhưng Mai cần quyết: SFX giọng người tổng hợp có được dùng, hay chỉ dùng recorded/meme SFX? Chưa implement. | `sfx_gen.py` oof/whoa, `sfx.py` _oofs/_groans |
| V37 | Camera-move whooshes (whoosh tự động cho MỌI camera move + crossfade) | **REJECT** | **Xung đột rule "no automatic whooshes"** của Stage 3 SFX wiring. Whoosh chỉ khi script cue yêu cầu. Prototype cố tình không implement whoosh. | `sfx.py` whoosh_cam/whoosh_xfade cues |
| V38 | Ambience beds synthesis (breeze/water/birds/crickets/flag flutter) | **ADAPT** | Cơ chế bed tổng hợp tốt (beds đo integrated, không bị −6dB event rule). Chỉ đặt bed khi script/location data yêu cầu; không tự thêm bed. | `sfx_gen.py` breeze/water_bed/bird_chirps/crickets, `sfx.py` amb_* |

### 4.5. QA + workflow

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V39 | Frame QA detection: black/white/frozen/pop + per-shot stats | **ADOPT** | **Lấp đúng gap của QA hiện tại**: `qa_gates.py` + `evaluate_16x9.py` không inspect pixel từng frame (chỉ ffprobe/RMS/motion report/cropdetect). Đã tích hợp `frame_qa.py` (parameterized 16:9/24fps, planned-frame exclusions). Chưa wire thành gate — Phase 2. | `short_qa.py`, `qa_gates.py`, `evaluate_16x9.py` |
| V40 | Loudness + silence checks (ffmpeg ebur128 + silencedetect −45dB/0.3s) | **ADAPT** | Trivial ffmpeg, giá trị thật (hiện không có loudness/silence check nào). Để Phase 2 cùng V30 — đo trước, chưa đặt threshold PASS/FAIL. | `short_qa.py` LOUDNESS/SILENCES |
| V41 | `sbs_sheet.py` (side-by-side review sheet) | **REJECT** | Redundant: evidence/contact sheets đã tồn tại trong workflow (`product_flow.py`, `overnight_delivery.py`, các before/after sheets của TEST C Phase 2). Không thêm utility trùng. | `sbs_sheet.py`, `product_flow.py` |
| V42 | `bridge_merge.py` / `bridge_shots.py` / `bridge-stills.mjs` | **REJECT** | Project-specific (hard-code Remotion paths, regex parse `story.ts` của cầu). `bridge-stills.mjs` hard-code Chrome Windows + bundle 1.3GB — đúng thứ bị cấm chạy. | 3 files scripts/ |
| V43 | Sandbox-owner merge workflow (file ownership + backup + merge theo owner) | **ADAPT** | Process note, không phải code: ownership theo file + scoped manifests đã là cách Stage 3 đang làm việc. Ghi nhận để giữ discipline khi Phase 2 wire. | `bridge_merge.py` OWN map |

### 4.6. Format / rules / dependencies

| # | Item | Verdict | Lý do + rule | Bằng chứng file |
|---|---|---|---|---|
| V44 | Vertical 9:16 / 30 fps / 2K vertical export | **REJECT** | Xung đột format đã khóa: Story Studio 16:9, 1920×1080, 24fps. 9:16 chỉ là export phụ riêng. | SKILL.md, `sandbox_index_example.tsx`, `story.ts` FPS=30 |
| V45 | English-only / no captions / one-word-at-a-time captions | **REJECT** | Xung đột vi-VN + subtitles bắt buộc (short phrases, một cỡ 64px). Caption một từ của reference không áp dụng. | SKILL.md user rules, STYLE_BIBLE.md |
| V46 | Narrator voice + `SCRIPT_example.md` (truyện cầu, giọng narrator) | **REJECT** | Vi phạm first-person rule (không narrator ngoài) + story content của người khác. Không lấy script. | `SCRIPT_example.md`, `cues.md` (voice = narrator) |
| V47 | SKILL.md fixed mix rules ("music +3dB, SFX −6dB, voice unchanged" như luật) | **REJECT** | Convention của project khác; AI Clip Studio có convention riêng (duck −14dB, stems riêng). Lấy số mù quáng sẽ phá mix hiện tại. Chỉ tham khảo kiến trúc (V31/V32). | SKILL.md, `sfx.py` SFX_DB, `mix.py` |
| V48 | Kenney CC0 GLB dependency (26 props, load ngoài repo, silent-drop) | **FLAG-FOR-MAI** | Assets không có trong repo; silent-drop là footgun (prop mất không báo). Nếu 25D path muốn dùng Kenney kit thì cần: Mai duyệt, sourcing explicit, license record, fail-loud thay vì silent-drop. Chưa lấy gì. | `world.ts` KENNEY/loadKit, `build.ts` prop/kitClone |
| V49 | Grade direction làm creative target (warm-rose shadows, violet golden) | **FLAG-FOR-MAI** | Measurement targets đã có trong `look_targets.py`, nhưng "AI Clip Studio có nên grade theo hướng look này không" là creative call của Mai — người duy nhất duyệt art. Không áp grade khi chưa duyệt. | `grade.md`, `lighting.md` |
| V50 | GrainEffect (film grain) | **REJECT** | Reference đo được là không có grain; code nguồn cũng OFF mặc định (grain làm file to gấp 4). Không thêm. | `lensblur.ts` GrainEffect, `Bridge.tsx` grain:false |

**Tổng: ADOPT 3 · ADAPT 26 · REJECT 15 · FLAG-FOR-MAI 6 = 50 items.**

---

## 5. Đã tích hợp (B) — new files only, chưa wire

| File mới | Dòng | Nội dung | Tests |
|---|---|---|---|
| `ai_clip_studio/frame_qa.py` | ~330 | Detection black/white/frozen/pop + per-shot stats + planned-frame exclusions + ffmpeg decode/probe helpers. Thresholds từ `short_qa.py`, parameterized cho 16:9/24fps. | `tests/test_frame_qa.py` — 20 tests |
| `ai_clip_studio/synth_sfx.py` | ~280 | Prototype tổng hợp SFX numpy-only: `modal`, `thump`, `clink`, `footstep`, `noise_burst`, `pan`, `mix_at`, `write_wav16`, `peak_db`/`rms_db`. Explicit calls only. | `tests/test_synth_sfx.py` — 19 tests |
| `ai_clip_studio/look_targets.py` | ~340 | Constants đo được: grade curves + tangents + curve eval, light presets, sky/fog, DOF table, headroom/horizon, ink widths, luma targets, shadow ratios, TIMING (PROPOSED) + blink/fps helpers + frame measurement. | `tests/test_look_targets.py` — 24 tests |
| `ai_clip_studio/tests/test_frame_qa.py` | — | Tests mới (không copy test của nguồn — nguồn không có tests). | — |
| `ai_clip_studio/tests/test_synth_sfx.py` | — | Tests mới. | — |
| `ai_clip_studio/tests/test_look_targets.py` | — | Tests mới. | — |
| `THIRD_PARTY_NOTICES.md` | — | MIT attribution + file-by-file record + exclusions (xem §2). | — |

**Test results (2026-11-12, chạy tại `~/workspace/video-16x9-v2/`):**

```
python3 -m unittest ai_clip_studio.tests.test_frame_qa \
    ai_clip_studio.tests.test_synth_sfx ai_clip_studio.tests.test_look_targets
Ran 63 tests in 0.674s — OK
```

Cả 3 files cũng pass riêng lẻ qua `unittest discover`. Một test ban đầu fail do lỗi số học
trong expectation của chính test (widening của planned spans) — đã sửa test, module không đổi.
Không file hiện có nào bị sửa; không chạy full suite (Stage 3 đang sửa files concurrently —
full suite là việc của ATLAS/coordinator khi cần).

**Ranh giới rõ ràng:** 3 modules đứng độc lập, import được, test được. Không module nào được
import bởi pipeline/renderer/server/`__init__.py`. Wiring là Phase 2 (§6).

---

## 6. Bảng so sánh số liệu (numbers, not adjectives)

### 6.1. Format & pipeline

| Hạng mục | claude-animated-shorts | AI Clip Studio (hiện tại) | Ghi chú |
|---|---|---|---|
| Aspect / resolution | 9:16, 1080×1920 (export 1440×2560) | **16:9, 1920×1080** | Rule đã khóa; V44 REJECT |
| Frame rate | 30 fps | **24 fps** | Mọi frame-count của nguồn phải đổi qua thời gian (helpers trong `look_targets.py`) |
| Duration đã chứng minh | 67 s (1 short) | 30–93 s (Chiếc Ví v12 76.46 s, Ep1 92.71 s) | — |
| Renderer | three.js trong Remotion (GPU, Chrome) | Code frame-by-frame 2D (PIL) đang chạy; Motion Canvas/Three.js 25D viết xong nhưng **chưa render được frame thật nào trên VM này** | Post-chain của nguồn chỉ áp cho 25D path |
| Ngôn ngữ / captions | English only, **no captions** (user rule) | **vi-VN, subtitles bắt buộc** (short phrases, 64px) | V45 REJECT |
| Voice | 1 male narrator, 3.5–4.1 words/s, bắt đầu frame 1–4 | First-person character voice (VOICE_ID), **không narrator** | V46 REJECT |
| Camera grammar | Glide liên tục, push-in mọi hold, whip pan, crane, crossfade | Zoom-only hiện tại (crop+resize) — **defect đã xác nhận, F9 đang sửa thành fixed-by-cut** | V14 REJECT; channel study R9 ủng hộ F9 |
| Loudness | −14 LUFS (reference), mix −15.0 LUFS / −1.2 dBTP / LRA 2.6 | Không có loudness metering trong tree | V30/V40 ADAPT |

### 6.2. Character

| Hạng mục | Reference đo được (nguồn) | AI Clip Studio (locked) | Ghi chú |
|---|---|---|---|
| Head ratio | H/W 0.93 (rộng hơn cao), 3.5 head-heights/body | **head_ratio 0.34 (0.33–0.35)**, round head | V20 REJECT — không redesign |
| Outline | Dark plum `#201628–#2f1d28`, median 5.0% W, thick/thin 2.9–3.5, dày nhất ~64° | Ink `#172033`, even outline 0.028×H, limbs 0.026×H | Line language khác; V21 chỉ tham khảo mechanism |
| Mặt | Lidded half-disc eyes, brows 0.17–0.18 wide, mouth y +0.19, **blush 0/40, catchlights 0/40** | Oval eyes đơn giản, **neutral face không brows**, 8 expressions nội suy | FACE table REJECT; expression mechanism đã có sẵn dạng bảng |
| Tay/chân | Tay = ink dots 0.08–0.15W (không ngón), chân = strokes 0.15–0.25W | 3-finger hands, flat feet, 12-joint rig + IK | Khác hệ hoàn toàn |
| Walk cadence | Step 9–12f @30fps (2.5–3.3 steps/s); march 2 steps/s | Ước lượng RicksClips 70–90 steps/min; stride 0.25H, lean 0.12 rad, bob 0.015 | V24 FLAG — hai reference mâu thuẫn |
| Walk bob / lean | Bob 3–7% H (thấp nhất lúc contact); lean 1° passing → 5–7° contact | Bob 0.015 leg length, lean 0.12 rad (~6.9°) | Lean khớp nhau; bob/cadence khác |
| Stance foot | Planted ≤1.1 px/f trong khi ground moves 7.2 px/f | `plant_feet` + IK đã có | V22 ADAPT mechanism |
| Blink | 4f half/shut/shut/half @30fps, gaps 0.5–2.3s, blink qua expression swap | **Chưa có blink mechanism** | V23 ADAPT (PROPOSED constants) |
| Reaction timing | Land 0–3f TRƯỚC word onset (LEAD = 2f) | Chưa có lead rule explicit | V23 ADAPT |
| Ground shadow | Cast + contact blob 0.5W × 0.06W, alpha 0.3 | Contact shadows đã có trong renderer | V25 ADAPT (so sánh) |

### 6.3. Look (ink / depth / grade / light)

| Hạng mục | Nguồn (đo/fitted) | AI Clip Studio | Ghi chú |
|---|---|---|---|
| World ink width | 3.4→2.2px (6→90m, log); final DEF 5.1→3.3px @1920h; creases từ 35°, depth jumps từ 1% | Không có ink pass (2D vẽ outline trực tiếp; 25D chưa có post chain) | V1 ADAPT (25D only) |
| DOF C_inf (px @1080p) | CU/MS 12–14, FS 8, WS 5, foreground 15–24; disc radius ≈ 3× sigma720 | Không có DOF | V2/V18 ADAPT; values trong `look_targets.py` |
| DOF behaviour | **NO rack focus** trong shot; blur pulse ở cuts | — | Khớp fixed-camera |
| Grade day median Y' | 0.571 (p99 0.967, non-ink p5 0.234) | Chưa đo theo chuẩn này | `look_targets.compare_luma_to_target()` |
| Grade golden median Y' | 0.516 | Chưa đo | — |
| Vignette | Corner/centre 0.86; grade k 0.10–0.16 | Không có vignette | V3 ADAPT |
| Shadow/lit Y (day) | 0.49–0.52 (wood), hơi đỏ hơn + saturated hơn | Chưa có two-tone shading | V4 ADAPT |
| Sunset shadow | Y 0.15–0.27, **B ratio 1.35–3.04** (violet-blue replacement) | — | Không đạt được bằng additive light — lưu ý khi design golden |
| Sky | Day upper `#5e93d9` → horizon `#9fb6e6` (ratio 1.28); golden `#9a7e7f` → `#ffd18a` (1.55); **≥4 stops** | Sky gradient đơn giản trong `build_scene` | V5 ADAPT |
| Fog | Horizon colour; day 25→420m, golden 20→360m (tuned 25→300 / 50→380) | 25D fog 30→80 (World25D.ts) | Khác scale — re-fit theo scene scale |
| Headroom / horizon | Head-top y CU 0.28 / MS 0.35 / FS 0.38 / WS 0.50; horizon 0.45 | F2 standing-box rule (heads 225–226px full-body shots) | V19 ADOPT làm targets |
| Camera height | 0.79× character height; 82% eye level, 11% high, 3% low, 3% top-down | Một CAM cố định (0, 2.0, 4.8), FOV 46° không đổi | F9 sở hữu thay đổi viewpoint |
| Texture texel density | Reference magnification 2–6 px/texel; target M≤6 closest, M≤3 working; planksHD 1024 texels/m | Không có painted texture system | V6 ADAPT |
| Painted lines | 3–5px @1080p, ~0.7–0.9× ink width, nửa contrast của ink | — | V6 ADAPT |

### 6.4. Audio

| Hạng mục | Nguồn | AI Clip Studio | Ghi chú |
|---|---|---|---|
| SFX source | 100% numpy/scipy synthesis, 0 sample files | Meme catalog mp3 (188 memes/188 mp3) + trait-block cues; **không có synthesis** | V29 ADOPT prototype |
| Voice handling | Gain only (no EQ/compression/pitch) | VieNeu-TTS (provider abstraction trên VM) | — |
| Mix convention | Events: naive LU −6dB; beds integrated, không giảm; music −9.5..−12 LU dưới voice theo section | Ducking −14dB dưới speech; stems riêng; `bgm_ducking_db` −6.0 trong trait dialect | V31/V32/V47 — conventions khác, đừng trộn số |
| Ducking | −3dB keyed từ words.json spans | −14dB (DUCKING_DB) | V32 ADAPT mechanism |
| Loudness target | −15.0 LUFS integrated, −1.2 dBTP, limiter 4× oversampled look-ahead | Không có limiter mặc định ("no master limiter" khi không có GLOBAL_AUDIO block) | V30 ADAPT |
| Reverb | Synthetic IRs (valley RT60 1.1s, hall 1.5s, yard 0.9s) | Không có reverb | V30 ADAPT |
| Distance FX | Gain −14·log10(d/3.5), LPF 17000·(3.5/d)^0.55 (clamp 1800–17000), reverb send 0.06–0.51 | Không có distance FX | V31 ADAPT |
| Music | Original march tổng hợp (Bb, 120bpm) + 15 instrument synths | Chưa có music generation; Gemini supply music traits (V1 §15) | V33 FLAG, V34 REJECT |
| Whooshes | Tự động cho mọi camera move + crossfade | **Cấm automatic whooshes** | V37 REJECT |

### 6.5. QA

| Check | Nguồn (`short_qa.py`) | AI Clip Studio | Gap |
|---|---|---|---|
| Black frames (mean luma < 0.04) | ✅ | ❌ | **V39 ADOPT — đã tích hợp** |
| White frames (mean luma > 0.93, trừ planned) | ✅ | ❌ | **V39 ADOPT — đã tích hợp** |
| Frozen spans (diff < 0.02, ≥0.4s) | ✅ | ❌ (chỉ motion report tổng) | **V39 ADOPT — đã tích hợp** |
| Pop spikes (> 3× local median + 1.0) | ✅ | ❌ | **V39 ADOPT — đã tích hợp** |
| Per-shot colour stats | ✅ | ❌ | **V39 ADOPT — đã tích hợp** |
| Loudness (ebur128) + silences | ✅ | ❌ | V40 ADAPT |
| Specs (ffprobe) / black bars (cropdetect) | ✅ specs | ✅ cả hai | Đã có, không trùng |
| Caption overflow / cut-off line / hook-twist | ❌ (no captions) | ✅ | Điểm mạnh riêng của AI Clip Studio |
| Contact sheets | ✅ 2s sheets, frame numbers | ✅ evidence sheets | Đã có (V41 redundant) |
| Creative QA (shot/art/pronunciation) | ❌ (chỉ technical) | Tách 2 gates, Creative cần Mai duyệt | Không lấy gì thêm |

---

## 7. Files đối chiếu — mtime + hash (concurrency note)

Stage 3 đang sửa files concurrently. Bảng dưới ghi trạng thái file **tại thời điểm audit đọc
chúng** (2026-11-12, giờ UTC). Nếu file đổi sau đó, verdicts vẫn đứng trên nội dung đã đọc;
ATLAS nên re-check hash trước khi wire Phase 2.

| File | mtime (UTC) | sha256 (16 ký tự đầu) |
|---|---|---|
| `ai_clip_studio/product_renderer.py` | 2026-11-12 04:09:14 | `aacd3b724912179c` |
| `ai_clip_studio/camera_planner.py` | 2026-11-12 03:45:01 | `1347c65373907304` |
| `ai_clip_studio/audio_events.py` | 2026-11-12 04:01:21 | `f767da647d6dfdfe` |
| `ai_clip_studio/qa_gates.py` | 2026-11-11 08:11:32 | `a624f22c34cdef1e` |
| `ai_clip_studio/animation/rig.py` | 2026-11-12 01:48:37 | `a61e56f82264ef08` |
| `ai_clip_studio/animation/character_art.py` | 2026-11-12 02:09:05 | `90d62696843ea446` |
| `ai_clip_studio/motioncanvas25d/World25D.ts` | 2026-11-11 08:10:55 | `7bcfc2a471b5ec02` |
| `youtube_16x9/pipeline/evaluate_16x9.py` | 2026-11-11 03:36:35 | `620295a3da649c61` |

Không file nào trong số này bị audit agent sửa. Các file mới của audit không trùng tên với
file Stage 3 đang sở hữu (`server.py`, engine files, adapter, UI).

**Thay đổi giữa chừng (ghi nhận, không giả định):** khi kiểm tra lại sau khi viết xong báo
cáo (2026-11-12 ~04:25 UTC), hai file đã đổi hash do Stage 3 sửa concurrently trong lúc audit
đang chạy — `product_renderer.py` (`aacd3b72…` → `ceb9f24b…`, mtime 04:24:04 UTC) và
`camera_planner.py` (`1347c653…` → `3e2b3d6e…`, mtime 04:22:23 UTC). Sáu file còn lại giữ
nguyên hash. Các verdicts trong báo cáo này đứng trên nội dung đã đọc tại thời điểm ghi ở
bảng trên; ATLAS nên re-check hai file này trước khi wire Phase 2. 63 tests mới vẫn pass
(OK) trên trạng thái tree cuối cùng.

---

## 8. Kế hoạch tích hợp Phase 2 (sau khi Stage 3 lands)

**Nguyên tắc sequencing:** Stage 3 sở hữu `server.py` + engine files cho tới khi lands. Audit
agent không wire gì. Thứ tự dưới đây tôn trọng ownership hiện tại (F9 = camera, V1 = LOCATION/
CHARACTER + environments, Stage 3 audio = SFX wiring, ATLAS = QA gates).

| Bước | Việc | Owner | Files chạm tới | Phụ thuộc |
|---|---|---|---|---|
| P2-1 | Wire `frame_qa` vào Technical QA: chạy `analyze_frames` trên draft MP4, planned frames từ shot plan + flash/crossfade list của pipeline; report black/white/frozen/pop vào QA JSON. Chưa đặt hard-fail mới khi chưa có baseline trên 2–3 videos thật. | ATLAS / QA | `qa_gates.py` (sửa — cần Stage 3 lands), `frame_qa.py` (đã có) | Stage 3 lands; shot-plan export có frame ranges |
| P2-2 | Thêm loudness + silence measurement (V30/V40): port BS.1770 kit từ `dsp.py` (cần scipy — quyết dependency) hoặc ffmpeg ebur128/silencedetect. Đo trước, threshold sau. | Audio / QA | File mới `loudness.py` (port), `qa_gates.py` | P2-1; quyết scipy dependency |
| P2-3 | Mở rộng `synth_sfx` theo cue của Stage 3 SFX wiring: thêm filter bank (scipy) + creak engine + beds, **chỉ render khi cue từ script data**. Không whoosh tự động. Đối chiếu levels với `audio_events.py` (duck −14dB) trước khi mix. | Stage 3 audio | `synth_sfx.py` (mở rộng), `audio_events.py` | Stage 3 SFX wiring lands; V36 flag (nếu dùng vocalizations) |
| P2-4 | `look_targets` làm measurement trong QA: `compare_luma_to_target` trên contact-sheet frames, log deltas (không verdict) qua 2–3 drafts để lấy baseline trước khi đặt target nào. | QA | `look_targets.py` (đã có), QA report | P2-1 |
| P2-5 | F9 camera: dùng V13 key geometry (cut keys) + V17 foreground staging + V19 framing targets. V16 kicks chỉ khi Mai duyệt. Không lấy V14 glide. | F9 / engine | `camera_planner.py`, `product_renderer.py` | Stage 3 lands; Mai duyệt V16 nếu muốn kicks |
| P2-6 | 25D post chain (chỉ khi 25D render được frame thật): InkPass + LensBlur + GradeEffect tham khảo V1/V2/V3, re-fit grade trên renderer thật. LFB hack (V4) cần pin three version hoặc viết lại shading. | 25D / engine | `motioncanvas25d/*` (mới), `World25D.ts` | 25D render thật chạy được; V49 flag (grade direction) |
| P2-7 | Environments (V1/F5): texture painters + vegetation/house generators + sight-line culling (V6/V7/V8) theo LOCATION trait data từ Gemini. Không hardcode layout cầu. | V1 | Files mới dưới `animation/` | V1 §15 trait contract; Stage 3 lands |
| P2-8 | Music direction: Mai quyết V33 trước khi build bất kỳ score generator nào. Nếu duyệt synthesis: port `instruments.py` + Band architecture, compose từ Gemini music traits (không lấy march của cầu). | Mai → Audio | Files mới | **Mai quyết V33** |
| P2-9 | Kenney decision: Mai quyết V48 trước khi sourcing prop nào. Nếu duyệt: download explicit, NOTICE riêng, fail-loud khi thiếu (không silent-drop như nguồn). | Mai → 25D | Files mới + NOTICE | **Mai quyết V48** |

**Không làm trong Phase 2 (đã REJECT, không mở lại khi chưa có quyết định mới của Mai):**
V11, V12, V14, V15, V20, V34, V35, V37, V41, V42, V44, V45, V46, V47, V50.

---

## 9. Danh sách "không tích hợp" (explicit)

| Nhóm | Không tích hợp | Lý do (ngắn) |
|---|---|---|
| Nội dung story cầu | Shot plan, bridge physics, town layout, script, march composition, SFX cue list của cầu | Story-specific; general-code boundary |
| Character art | Bean-head construction, FACE table, proportions 3.5HH, superellipse heads | Locked art đã duyệt; REJECT V20 |
| Camera grammar | Glide/creep, push-in mọi hold, whip pan, crane, crossfade, flash | Xung đột fixed-by-cut; REJECT V14/V15 |
| Format/rules nguồn | 9:16/30fps, English-only, no captions, narrator, fixed mix rules, grain | Xung đột standing rules; REJECT V44–V47, V50 |
| Audio content | English formant voices, automatic whooshes, march của cầu | Xung đột vi-VN + no-auto-whoosh; REJECT V34/V35/V37 |
| Workflow scripts | `bridge_merge.py`, `bridge_shots.py`, `bridge-stills.mjs`, `sbs_sheet.py` | Project-specific / redundant / disk-risk; REJECT V41/V42 |
| Reference imagery | `references/frames/` (38), `references/sheets/` (1.200 frames) | Study-only, cấm upload/publish/send; **không copy dưới mọi hình thức** |
| External deps | Kenney GLBs, voice files | Không có trong repo; chưa sourcing; FLAG V48 |
| ADAPT items (26) | InkPass, DOF, grade apply, two-tone apply, sky/fog apply, texture painters, walk mechanisms, blink mechanism, contact-shadow upgrade, DSP full kit, cue architecture, ducking, beds, loudness, v.v. | Cần port/rework/re-fit + đúng owner + đúng sequencing (§8). Đã ghi constants/mechanisms tham khảo vào 3 modules mới, nhưng **chưa implement apply**. |
| FLAG items (6) | Impact kicks, walk cadence numbers, instrument synths/score, vocalizations, Kenney sourcing, grade direction | Cần Mai quyết trước (§4.6, §8). |

---

## 10. Rủi ro & caveats còn lại

1. **Số liệu nguồn không tái tạo được.** Measurement scripts không ship kèm repo; số liệu được
   tin ở mức đọc báo cáo. Bất kỳ target nào dùng làm QA threshold đều cần baseline trên chính
   renderer của AI Clip Studio trước (P2-1/P2-4).
2. **Hai reference khác nhau.** Nguồn đo channel A (giấu tên); Mai reference RicksClips (+
   `@giaothucngay30` cho camera). Số walk/cadence mâu thuẫn nhau (V24) — đừng trộn.
3. **three.js version fragility.** `shade.ts` LFB hack throw nếu three chunk đổi (đã ghi trong
   code nguồn). `motioncanvas25d` hiện tại cần kiểm tra three version trước khi tham khảo V4.
4. **Grade presets fitted cho renderer khác.** Đừng áp `GRADE_DAY`/`GOLDEN` trực tiếp — dùng
   gentle re-fit làm starting point và re-fit (nguồn tự cảnh báo).
5. **Kenney silent-drop.** Nếu Phase 2 dùng Kenney: fail-loud, không copy hành vi nuốt lỗi của
   `loadKit()`.
6. **Không Creative PASS nào từ audit này.** Mọi verdict chỉ là technical assessment. Art/camera/
   grade cuối cùng do Mai duyệt bằng mắt, như mọi khi.
7. **Concurrency.** Stage 3 + Zeus production agent đang chạy cùng tree. Audit không sửa file
   hiện có; hash tại §7 là snapshot lúc đọc.

---

## 11. Kết luận cho ATLAS

- **Nói với Mai:** repo này không phải của RicksClips — là skill độc lập của Mr omi, nghiên cứu
  một channel khác. Phần hay đã lấy: frame QA detection, SFX tổng hợp, và bộ số đo look — cả ba
  đều ở dạng module mới, có tests, chưa ảnh hưởng pipeline hiện tại. Phần xung đột (nhân vật,
  camera lướt, tiếng Anh, dọc) đã loại rõ ràng.
- **Cần Mai quyết (6 flags):** V16 kicks · V24 walk cadence reference · V33 hướng music ·
  V36 vocalizations tổng hợp · V48 Kenney sourcing · V49 grade direction.
- **Phase 2 bắt đầu sau Stage 3 lands**, theo thứ tự §8. Không cần action ngay từ Mai trừ 6 flags.
- **Files giao:** báo cáo này + `THIRD_PARTY_NOTICES.md` + 3 modules + 3 test files (63/63 pass).
  Không Drive upload, không GitHub push (theo task).
