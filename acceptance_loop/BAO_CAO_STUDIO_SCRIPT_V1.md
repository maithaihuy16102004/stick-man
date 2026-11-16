# BÁO CÁO STUDIO SCRIPT V1 — PHASE B, STAGE 3 (HOÀN THÀNH + TÍCH HỢP + RE-RENDER)

**Ngày:** 12/11/2026 · **Người nhận:** Mai · **Người thực hiện:** ATLAS (điều phối Stage 3 tiếp nối)
**Kịch bản:** HITLER_EP01_MUNICH_1914 (bản v2 do Mai gửi 10:20 ngày 12/11/2026, 22.532 byte, SHA-256 `709ef2f0…`, không chỉnh sửa)

---

## 1. VIDEO — XEM TRƯỚC HẾT

**Job `req_c4f037b79499` — TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED** (không tự chấm Creative PASS — Mai là người phán quyết cuối cùng bằng mắt).

| Hạng mục | Kết quả đo được |
|---|---|
| Video | 1920×1080, 24 fps, 83,33 giây, 2.000 frame, 22.202.968 byte, codec h264, có audio |
| Kịch bản | 6 cảnh / 22 shot / 9 dòng thoại (5 narration ngôi thứ nhất + 4 dialogue, LIP_SYNC) / 0 dòng narrator ngoài |
| Timeline | timeline 83,612 s so với video 83,333 s — chênh 0,279 s (dung sai 0,6 s) ✓ |
| Dòng cuối | kết thúc ở 79,50 s, trong timeline, **không bị cắt** ✓ |
| Phụ đề | 9/9 dòng khớp nguyên văn kịch bản, 64 px thống nhất, tách cụm ngắn ✓ |
| Âm thanh | 18/18 cue V1 render (7 SFX + 5 ambience + 6 BGM), giọng nói hiện diện ở cả 9 cửa sổ thoại |
| Planner | Gemini thật (`gemini-3.5-flash-lite`, 4.503 token, qua connector — key không nằm trong code/env/log) |
| Chuỗi hash | snapshot `709ef2f0…` xuất hiện nhất quán trong snapshot/manifest/QA report/Motion Canvas spec |

**Drive (thư mục dự án `HITLER_EP01_MUNICH_1914`, ID `1D3mCOAV_sZQ4FG5_7i5Ugf-Vqj2cB-Gp`):**

| Thư mục | Nội dung | Drive ID |
|---|---|---|
| 04_DRAFT | `hitler_ep01_draft.mp4` (22.202.968 byte) | `1JP5pgDs3f3T9e-noDi-OKACnmLt-NUXJ` |
| 01_SCRIPT | kịch bản v2 nguyên văn (22.532 byte) | `1-vNpxaBj-_3XhWtFug9qMtjN6_zuehu7` |
| 02_STORYBOARD | contact sheet 8 frame | `16oZJU17SdCJ3VWR-f9Nhxd1XMHYa37iO` |
| 03_AUDIO | `mix.wav` (bản mix cuối) | `1kQNGUz09WHdVkww2jDqcTQUXVQhsoH9S` |
| 05_QA_REPORTS | QA report, manifest, Motion Canvas spec, số đo camera, bảng chứng minh camera | xem §8 |
| 06_MASTER | **TRỐNG** — không có Master, Master chỉ render sau khi Mai duyệt | `1dmVv8Xc15oMZkQo8biCjlXRDJhoa5xc3` |

Bản sao pipeline tự upload vào thư mục TEST: MP4 `1PCtRq7b5v6K6KJf7FJ3kXVuusLjbMRpr` + QA `1uQ995rFnCXZMBRd4RMD8_81zXSK3_y55` + manifest `1HW6rEuyiK0J9dx-W1D8n5mXu_MOABw-M` + contact sheet `1bZzEqjg9HCvuTw60WlkxiDnWh9A0LOmQ` + Motion Canvas spec `1-byaCGp7kb4VMannji_KDUPljjpVZj8K`.

**Đã xem bằng mắt (frame thật từ MP4 cuối):** ria mép CHỈ ở Hitler (đặc điểm ảnh 1914), người lính Bavaria KHÔNG có ria; 6 địa điểm đọc khác nhau rõ rệt (phố Munich ban ngày sáng, bảng bản đồ châu Âu 6 nhãn đọc được, văn phòng tuyển quân, sân doanh trại, bản đồ hành quân, chiến hào Ypres tối + mưa + bao cát); ban ngày KHÔNG bị tối; end card + disclaimer đúng; phụ đề tiếng Việt rõ, một cỡ.

---

## 2. BẰNG CHỨNG CAMERA (F9) — GÓC QUAY THẬT, KHÔNG PHẢI ZOOM

**Kết luận:** video này ĐỔI GÓC QUAY THẬT theo từng shot, camera ĐỨNG YÊN trong shot, góc đổi BẰNG CÚT CẮT — đúng quy tắc RicksClips và đúng phán quyết của Mai ("không phải thay đổi góc quay mà là zoom in out thôi" — nay đã sửa). **Trạng thái: TẠM THỜI (PROVISIONAL)** — xem lưu ý audit ở cuối mục này.

### 2.1. Đo trên MP4 thật (không phải ảnh dựng riêng)

**Camera đứng yên trong shot** — dải trời (0–150 px, trên đầu nhân vật) giữa đầu và cuối cùng một shot gần như không đổi, trong khi nửa dưới frame chuyển động (nhân vật diễn):

| Shot | Dải trời MAD | Nửa dưới MAD | Kết luận |
|---|---|---|---|
| Shot 4 (establishing, 10,1 s) | 0,000 | 5,06 | nền giống hệt từng pixel, nhân vật chuyển động |
| Shot 10 (medium, 9,9 s) | 0,197 | 5,09 | nền gần như không đổi |
| Shot 20 (establishing, 11,0 s) | 0,284 | 11,94 | nền không đổi, nhân vật + mưa chuyển động |

**Góc đổi khi cắt** — dải nền giữa shot cuối và shot đầu kế tiếp khác rõ ở hầu hết các điểm cắt (MAD 11–123; ví dụ establishing→medium 53,9; medium→object_insert 122,5; tracking→establishing 104,3). Ba điểm cắt có MAD nhỏ (~0) là các shot dẫn hành động liên tiếp trong cùng cảnh dùng chung một directive (xem giới hạn §6.3) — cùng một góc quay, đổi hành động. Đó là hành vi thật của pipeline, được ghi nhận chứ không giấu.

**Quy tắc F2 (không bơm cỡ đầu):** đầu nhân vật 221–223 px ổn định ở mọi shot medium/tracking; 134–138 px ở establishing (shot rộng hơn nên nhỏ hơn — đúng). Không có hiện tượng đầu phình/thu giữa các shot cùng loại.

### 2.2. Ba shot liên tiếp trong cảnh 4 — nhìn là thấy khác góc

Bảng chứng minh: `camera_proof_sheet.png` (05_QA_REPORTS, Drive `17E7Zis2874K0bPfgn_zXndmLsmGENGUh`).

- **Shot 13 — shot_reverse_shot:** một nhân vật (người lính) ở giữa khung, chân trời cao, nền dịch hẳn so với two-shot trước đó.
- **Shot 14 — over_the_shoulder:** Hitler ở giữa-trái nhìn thẳng camera; người lính là **hình lưng lớn ở tiền cảnh phải** (sau đầu, không mặt) — bằng chứng góc quay sau vai rõ ràng nhất. Đường chân trời NGHIÊNG (góc phương vị thật trong không gian 3D), tấm ván tiền cảnh chạy chéo. Đây KHÔNG thể là crop/zoom.
- **Shot 15 — reaction:** two-shot chặt hơn, cả hai đầu lớn, người lính có biểu cảm lo lắng (lông mày xếch + miệng mím — hệ biểu cảm hoạt động).

Bằng chứng độc lập trên ảnh dựng riêng (engine agent, đã kiểm chứng lại): độ lệch mốc nền so với shot medium — establishing 25,4 px, OTS 60,2 px, SRS 15,6/42,7 px, low 75,4 px, high 110,5 px; cặp góc phương vị ~69 px so với đối chứng crop tổng hợp 4,7 px (gấp 3–23 lần nền nhiễu); thị sai near 293 px / far 591 px khi lật phương vị; chân trời dịch theo độ cao (low 738, medium 402, OTS 386, establishing 412).

### 2.3. Từ vựng kênh @giaothucngay30 (R1–R10) — đã đưa vào engine dưới dạng khả năng chung

2 loại shot mới (`medium_close_up`, `graphic_insert`), dàn dựng chiều sâu lớp + vật tiền cảnh che, split-screen, `character_view` theo shot, ECU 3,04×, thẻ đồ họa, đổi trạng thái mắt BẰNG CÚT CẮT, giữ SRS (±18°). R3/R7/R8 thuộc phía planner (chưa thực thi). Không sao chép artwork/nhân vật/tiền đề của kênh.

### 2.4. Lưu ý audit — ĐỌC KỸ

Một agent audit camera độc lập (chỉ đọc) được giao viết `CAMERA_AUDIT_REPORT.md` + số đo dưới `acceptance_loop/camera_audit/`. **Thư mục này TRỐNG ở mọi lần kiểm tra** (lần cuối: ngay trước khi viết báo cáo này); agent audit bị gián đoạn và không thuộc quyền điều phối của Stage 3 nên không thể nối lại. Theo brief, F9 phải giữ trạng thái TẠM THỜI cho đến khi audit đối chiếu — **báo cáo này không tuyên bố audit đồng ý**. Mọi bằng chứng F9 ở trên là do Stage 3 tự đo và tự xem frame; Mai xem video là phán quyết cuối cùng.

---

## 3. NHỮNG GÌ ĐÃ XÂY / SỬA TRONG STAGE 3

### 3.1. Ngôi thứ nhất — quy tắc tiên quyết (đã mã hóa, đã kiểm chứng)

Parser + adapter đọc trường `meta.*` (`storytelling_mode=FIRST_PERSON_ROLEPLAY`, `primary_character=CHAR_HITLER`, `external_narrator=NONE`). Không có sentinel narrator nào được chèn: quét đệ quy toàn bộ package = 0 lần xuất hiện "narrator"; 9 dòng thoại đều thuộc CHAR_HITLER/CHAR_SOLDIER; `narrator_check` qua API = 0 dòng narrator ngoài. NARRATION dùng VOICE_ID của nhân vật chính (Đức Trí).

### 3.2. Dữ liệu / Planner / Gemini (§15)

- Trait block chung một hình dạng cho cả 3 đường (Gemini / fallback / V1); fallback được gắn nhãn rõ ở envelope (`planner == "fallback"` + lý do).
- Gemini thật chỉ qua helper của connector `custom.gemini` (subprocess) — helper được ưu tiên hơn biến môi trường khi cờ connector bật; đường env-var/HTTPS trực tiếp được giữ lại + ghim bằng test cho máy không có helper (Windows).
- Kiểm chứng Gemini mới (2 lần gọi, `gemini-3.5-flash-lite`): SFX 7/7, nhạc 6/6, 0 cue bị rơi; Hitler → ria bàn chải, lính → không ria; 4 nhân vật, 6 địa điểm, 6 hành động. Danh sách `unmapped` trung thực: ~47 vi-hành động không có ánh xạ PRIMITIVES + 11 biểu cảm không có ánh xạ hệ mặt — được ghi lại, không lặng lẽ bỏ.
- F8: đặc điểm nhân vật từ dữ liệu (trang phục/ngoại hình/tuổi, gồm người già qua marker ranh giới từ + AGE ≥ 60). Từ vựng biểu cảm gồm họ "sững" → `surprised`, khớp ranh giới từ. Giới hạn: không xử lý phủ định.
- C9: 17 directive, đúng 13 khóa; góc eye_level 11 / high_angle 3 / birds_eye 2 / over_shoulder 1; chuyển động STATIC 13 / DOLLY_IN 2 / TRACKING 1 / PAN_RIGHT 1. Nhãn chuyển động được giữ làm provenance — KHÔNG tạo chuyển động trong shot (R9).
- Đường deterministic ánh xạ 0/7 cue SFX (ghi trong `unmapped_cues`, không bao giờ rơi). Đường Gemini ánh xạ 7/7.
- **Lưu ý:** enrichment của Gemini THAY THẾ 23 directive hành động deterministic bằng 6 (chỉ khi ≥1 hành động của model qua được kiểm chứng). Không ảnh hưởng render: renderer dùng `action_cues` từ document, không dùng `trait_blocks["actions"]`. Hành vi này đã được ghi trong docstring.

### 3.3. Âm thanh / SFX

- `resolve_v1_cues`: cả 7 cue SFX từ thời điểm trigger đo được; không giải quyết được → lỗi V1E022, không bao giờ đoán; tôn trọng SFX: NONE; không whoosh/meme/bước chân tự động.
- Bus riêng, ducking −6 dB, fade; đo trên mix thật: giọng −24,6 dB (cửa sổ), foley −47,5 dB (cách 22,9 dB), ambience −41,9 dB (cách 17,3 dB).
- **Sửa rò rỉ end card:** nhạc nền mưa trước đây vẫn nghe dưới end card (−36,1 dB). Nay span end card [79,85–82,85] bị tắt tiếng ở cả 4 bus (sfx/ambience/bgm/meme). Đo trên MP4 cuối: **cả 4 stem đều −inf dB (im lặng số) trong end card.** ✓
- Năng lượng SFX tại đúng thời điểm cue: SFX_001 (mở ví) −39,1 dB, SFX_002 (hiện bản đồ) −38,6 dB, SFX_007 (pháo xa) −31,9 dB so với nền im lặng −inf. SFX_005 (bước chân 0,18 s) chỉ −55,4 dB — gần như không nghe được (ghi nhận trung thực).
- **Giới hạn âm nhạc (quan trọng):** pad nhạc mẫu chỉ −65,5 dB (cách giọng ~41 dB) — **thực tế không nghe được**, dù script yêu cầu BGM thấp hơn giọng 12–18 dB. Nguyên nhân: pad sine mẫu quá nhỏ + giọng không chuẩn hóa. Không chỉnh fixture để "đạt điểm". Cần asset nhạc thật + chuẩn hóa giọng — công việc tiếp theo.
- SFX_004 dùng fallback bắt đầu cảnh (đã ghi lại). SFX cấp shot: NONE không khôi phục được từ output adapter (parser gộp thành cờ cấp cảnh) — bảo vệ dựa vào không-cue + quy tắc cùng tồn tại.

### 3.4. Engine — ria mép / ban ngày tối / chồng lấp chiều sâu / F5 / F7

- **Ria mép (theo trait):** "Bavarian" → không ria (997 px tối = baseline); trait explicit `full` → có ria (2.990 px); văn bản trait ảnh 1914 của Hitler → có ria; explicit "none" thắng; nữ → template nữ, không bao giờ mặc định nam lặng lẽ. Trên frame thật: Hitler có ria, lính không — xem §1.
- **Ban ngày tối:** độ sáng trời 38,6 → 163,4 trên cùng phố ban ngày. Nguyên nhân gốc: bóng tiếp xúc dạng tấm phẳng + ellipse bóng không cắt. Đã xem trực quan: trời đen → xanh sáng.
- **Chồng lấp:** alpha lớp tiền cảnh trong dải tấm = 0; pixel chân 8.093 → 10.527; vật tiền cảnh vẫn che đúng.
- **F5 — địa điểm từ dữ liệu:** 6 địa điểm → 6 loại riêng (street/map_panel/interior/barracks/rural/trench); MAD cặp tối thiểu 26,83. Bản đồ = 9 hộp, 6 nhãn vùng từ dữ liệu kịch bản. **Quy tắc map-frontal (mới):** shot bản đồ render frontal eye-level (birds_eye render 95% mặt đất, bảng nghiêng) — góc yêu cầu được ghi là `camera_angle_requested` + ghi chú `camera_limitation`, không bao giờ bỏ lặng. Tì vết có sẵn đã công khai: bóng đen quá khổ, cửa sổ doanh trại lơ lửng, cây xanh trong chiến hào.
- **F7 — prop chung:** cả 12 `PROP_KINDS` riêng biệt; ví/thư/bút/túi của Ep1 đều resolve; gắn tay đã chứng minh A/B trên ảnh dựng.

### 3.5. Motion Canvas / spec 3D — CHƯA BAO GIỜ RENDER, NÓI RÕ

Pipeline V1 nay **phát ra spec Motion Canvas chung từ dữ liệu kịch bản** (`world25d_spec.json`, 6 spec cảnh, hash snapshot `709ef2f0…`, 54.288 byte, đã upload lên Drive). Emitter `motioncanvas_spec.py`: một spec mỗi cảnh; preset ánh sáng theo (time_of_day, mood); hộp xác định từ cụm đặc điểm; hình học camera cầu gương `camera_planner.viewpoint_for_shot` (cùng bán kính/góc/FOV 46, kiểm chứng đồng bộ) — với MỘT khác biệt có chủ ý: close-up/reaction 2,9, object-insert 2,2, ECU 1,9 (trong 3D, khoảng cách CHÍNH là framing; FOV không đổi, không zoom); mọi shot phát keyframe bắt đầu+kết thúc giống hệt (đứng yên trong shot) + `cut: true` ở đầu shot sau shot đầu; nhãn chuyển động giữ làm provenance, không tạo chuyển động trong shot.

**7 lỗi thật đã sửa trong code `motioncanvas25d/`** (3 lỗi chết người): không tra Chrome qua PATH; import tĩnh `puppeteer-core` chết trước khi dò Chrome; main guard không khớp trên Windows; import tương đối 404 (nay qua HTTP server nội bộ, route allowlist); không preflight khi thiếu `World25D.js`; lỗi `view.props`/`useTime` + vòng lặp generator vô hạn trong `scene25d.tsx` (nay `configureScene25D({spec, durationSeconds})` + signal tween); ma trận camera cũ trong `projectToScreen` (chân y 1070 thay vì 837 đúng); thiếu `@types/three`+`typescript` + script `typecheck`; không có cơ chế hard-cut (nay `cut?: boolean` tùy chọn trên `CameraKeyframe`, tương thích ngược).

**TRUNG THỰC:** code Motion Canvas mới này **CHƯA BAO GIỜ tạo được một frame nào đã kiểm chứng trên bất kỳ máy nào**. Mai xác nhận Motion Canvas + Three.js chạy thoải mái trên PC Windows của Mai — đó là xác nhận về nền tảng, KHÔNG phải bằng chứng code mới này đã render. Không tuyên bố có render Motion Canvas nào tồn tại. Xem thẻ chạy Windows ở §7.

---

## 4. HAI LỖI PIPELINE THẬT DO VÒNG RE-RENDER PHÁT HIỆN (ĐÃ SỬA)

1. **Job 1 `req_050a73f4a9fb` — FAILED ở stage 8, lỗi `"None"`.** Vòng lặp đồng hồ ở stage 8 coi shot `end_card` (kind `end_card`, `line_index=None`) như shot thoại → `KeyError(None)`. Lỗi có sẵn từ trước, chưa từng lộ vì chưa job end-to-end nào có end card chạy qua. **Sửa:** vòng lặp nay coi `("action", "end_card")` là shot không-dòng vẫn tiến đồng hồ. Không có unit test nào phủ vòng lặp này với end card (không có harness TTS giả) — re-render chính là bằng chứng hồi quy; ghi nhận khoảng trống trung thực.
2. **Job 2 `req_2e1ce3f767ba` — QA_FAILED chỉ ở `timeline_sync`.** Render tốt (90,33 s) nhưng timeline 87,596 s LOẠI 3 s end card trong khi shot cộng 89,84 s; chênh 2,24 s > dung sai 0,6 s. **Sửa có nguyên tắc:** `build_timeline` thêm tham số `end_card_sec` (mặc định 0,0; trường `Timeline.end_card_sec` mới); `run_product_job` truyền `_end_card_seconds(package)` (ưu tiên `duration_sec`, parse chuỗi `"3s"`, 0,0 khi vắng/không hợp lệ). 4 test mới. Sau sửa: chênh 0,279 s ✓.

Job 3 `req_bceec192ddc7` bị giết giữa chừng khi máy chủ :8788 chết cùng đợt xóa `/tmp` của runtime (không phải lỗi code) — job 4 `req_c4f037b79499` chạy lại từ đầu và PASS.

---

## 5. TÍCH HỢP & KIỂM CHỨNG

- **Hợp đồng C1–C9** đã đối chiếu: trường first-person `meta.*`, đồng bộ từ vựng PROP_KINDS/SFX, đồng bộ từ vựng loại shot (2 loại mới của engine thêm vào parser + `trait_derivation` + adapter + cả 2 prompt Gemini + schema + SPEC §5.5: "chín" → "mười một" + 2 hàng + ghi chú "Resolved in Stage 3"). Test đồng bộ: `HONOURED_SHOT_TYPES` của adapter phải bằng khóa `SHOT_SCALE` của renderer. Mở rộng C9 (`staging_mode`, `occluder_side`, `character_view`, `split_screen`, `insert_card`) vẫn là khả năng engine mà adapter chưa phát; giá trị không hợp lệ suy giảm về None.
- **M2 (srs_side):** entry directive trong `plan_shots` nay mang `srs_side`; nhánh SRS ưu tiên giá trị directive (bool→int), fallback sang bộ đếm theo cảnh. 2 test. Ep1 có đúng MỘT directive SRS (SC04_SH02, `srs_side=False`) — không đổi hành vi Ep1.
- **M1 (voice_id):** giữ nguyên theo thiết kế — adapter bảo toàn `voice_id` nguyên văn cho đường VieNeu; `voice_hint` chỉ suy từ giới tính; CLI `tts` trên VM không tiêu thụ được ID VieNeu (Đức Trí/Mạnh Dũng). Cast đã kiểm chứng trực tiếp.
- **M3 (shot nhiều dòng):** không ảnh hưởng Ep1 — cả 17 directive mang tối đa một dòng. Dòng sau của shot nhiều dòng sẽ nhận shot_type qua `gemini_shots` nhưng không có directive camera/subject. Ghi nhận làm giới hạn.
- **Test bus cũ đã sửa:** `test_board_cue_implies_bus_in_render` nay dựng lại đúng camera shot từ báo cáo render thay vì `CAM` cũ; assert `applied_scale == 1.0`. PASS.
- **Harness orchestrator:** import phẳng → try/except (dotted trước, phẳng fallback). 5/5 ở CẢ HAI chế độ.
- **Cờ `enrich_v1` (mới, opt-in):** `run_product_job` truyền vào `resolve_plan` (mặc định tắt; chỉ ảnh hưởng V1); server dựng từ body request. Lỗi → fallback deterministic có ghi lý do, job không bao giờ fail ở đây.
- **API qua :8788 đã khởi động lại:** validate → hợp lệ, 0 lỗi/cảnh báo, snapshot `709ef2f0…`, `narrator_check` 0 dòng, 9 dòng thoại; analyze → planner `v1` deterministic; preflight → **12/12 PASS** (timeline ước tính 87,36 s, hook+twist).
- **Test suite (chạy lại đầy đủ sau mọi sửa đổi, 12/11/2026): `unittest discover` 1218/1218 OK; gọi tên dotted 1218/1218 OK (56 module, gồm test affiliate); `youtube_16x9` 11/11 OK.** 1218 = 1214 (chứng nhận trước) + 4 test end-card/timeline mới.
- **UI:** giao diện :8788 (dán → validate → review → pipeline → tiến độ/artifact, tiếng Việt, gồm `narrator_check`) có trong `server.py`; patch Next.js `04-studio-script-v1-validate-review.patch` áp sạch SAU patch 01 trên bản sao (kiểm tra `git apply --check` OK; áp một mình fail ở `page.tsx:421` — đúng như kỳ vọng). `test_server_validate` 14/14, 0 skipped.
- **Đồng thời:** agent Zeus (chat khác) vẫn chạy cùng workspace; Stage 3 không chạm file Zeus; kiểm tra mtime/nội dung trước khi sửa file engine chung.

---

## 6. GIỚI HẠN & KHUYẾT ĐIỂM CÒN LẠI — NÓI THẲNG

### 6.1. Khuyết điểm nhìn thấy trên frame thật

1. **Prop-holder (ví nằm dưới đất):** cả 4 prop của Ep1 có `owner: ''`, mọi shot `prop_holder` = None — đại từ ngôi thứ nhất ("Tôi…") không resolve qua `action_actor` → prop suy giảm về vị trí mặt đất trong shot narration (thấy rõ: ví cam nằm dưới chân nhân vật ở shot establishing t≈11,9 s, dù thoại là "Tôi mở ví"). Sửa đúng là resolve đại từ → nhân vật chính cho script FIRST_PERSON_ROLEPLAY — một thay đổi hành vi chung cần test riêng + re-render; **không sửa vội trong Stage 3**. Ghi nhận làm công việc tiếp theo, có cơ chế và phạm vi rõ ràng.
2. **Bản đồ bị che:** ở cảnh 5, nhân vật đứng trước bảng che một phần nhãn vùng.
3. **Tì vết nền:** bóng ellipse đen quá khổ dưới hộp, tấm đen lớn trống (biển), cây xanh đầy đủ trong chiến hào, cửa sổ lơ lửng, thảm đỏ khổ lớn. Nền vẫn đơn giản — Mai đã nhận xét "scene thì đơn giản quá" ở v12; F5 đã làm 6 địa điểm khác nhau nhưng độ giàu chi tiết vẫn là công việc tiếp theo.
4. **Tay:** ngón tay đọc như gai nhọn ở shot cận (F3 đã tách tay + ngón ngắn hơn, vẫn là phong cách tối giản).
5. **Chia cụm phụ đề:** có chỗ ngắt cụm vụng ("...những đoàn quân / hùng") — tách cụm theo độ dài, chưa theo ngữ nghĩa.

### 6.2. Giới hạn pipeline

- **Phủ directive:** chỉ directive KHÔNG-dòng ĐẦU TIÊN của mỗi cảnh điều khiển các shot dẫn hành động. 4/17 directive không bao giờ điều khiển shot nào: SC01_SH03 (reaction), SC03_SH03 (medium), SC06_SH03/SH04 (close_up). Các shot vẫn tồn tại (tách theo cue) nhưng cùng chia một góc quay. Cần thiết kế lại ánh xạ directive→shot dẫn.
- **TTS không xác định:** cùng 9 dòng, job 2 cho giọng 64,3 s, job 3/4 cho 57,3 s (provider `/opt/hatch/bin/tts` thay đổi nhịp). Độ dài video vì vậy dao động giữa các lần chạy. Timeline luôn dựng từ độ dài giọng đo thật — không cắt, không đệm.
- **Thay thế hành động của Gemini** (xem §3.2): chỉ ảnh hưởng tài liệu, không ảnh hưởng render.
- **Khoảng trống `type` của adapter:** block trait địa điểm không mang `type`; engine làm giàu từ `v1_locations`, bản sao không bao giờ mutate. Chấp nhận, ghi nhận tiếp theo.
- **Registry carve-out không đổi:** `minh`, `lan`, `lustig`, `officer` bỏ qua mọi trait explicit. Ep1 không bị ảnh hưởng.
- **Không có negation** trong khớp biểu cảm; "sững" đã có nhưng "không sững" vẫn khớp.

### 6.3. Giới hạn engine / camera

- Đầu gối sau 33° (đã chứng minh không thể sửa với rig này về mặt hình học); sải chạy 0,28; Dutch tilt không áp dụng; nhân vật là billboard (không foreshortening/xoay thật); đảo ngược 180° thật là không thể (thế giới một mặt); bản đồ trừu tượng, không phải biên giới chính xác; quy tắc map-frontal (§3.4).
- Nữ + từ "moustache" trong văn bản tự do + KHÔNG có trait explicit vẫn thêm ria qua fallback (luồng V1 luôn mang trait explicit nên không ảnh hưởng Ep1).
- R3/R7/R8 (kênh @giaothucngay30) thuộc phía planner, chưa thực thi.

### 6.4. Chưa kiểm chứng

- **Motion Canvas: chưa một frame nào.** Xem §3.5 + §7.
- **Nghe kiểm chứng:** phát âm tiếng Việt, độ rõ giọng, SFX nghe có đúng lúc không — cần Mai nghe. Điểm giọng bị giới hạn 7,0 trừ khi phát âm được kiểm tra thật.
- **Creative QA:** `CREATIVE_REVIEW_REQUIRED`. Không có điểm số sáng tạo tự chấm.

---

## 7. CHẠY TRÊN WINDOWS — THẺ CHẠY & BẰNG CHỨNG CẦN TRẢ LẠI

### 7.1. Smoke test Motion Canvas (README_WINDOWS.md §2 — lệnh không đổi)

```bat
cd <repo>\ai_clip_studio\motioncanvas25d
npm install
npm run build-world
node render25d.mjs --spec example_spec.json --out frames --fps 24
```

**Kết quả kỳ vọng:** 120 file `frame_0000.png` … `frame_0119.png`, 1920×1080; camera x −2,5→+2,5 trong khi dolly z 12→9 và FOV 46→42 (đây là chuyển động demo liên tục, KHÔNG phải shot); console in `Chrome:... launches OK` rồi `rendered 120 frames @ 24fps to frames`.

**Bằng chứng Mai trả lại:** số lượng frame; 3 frame mẫu (đầu, ~frame_0060, cuối); toàn bộ console output gồm dòng `Chrome:`; nếu lỗi — toàn bộ văn bản `RENDER BLOCKED:` + mã thoát; tùy chọn output `npm run typecheck` (im lặng = sạch).

### 7.2. Chạy end-to-end trên máy Mai (chưa làm)

Cài pydantic/vieneu, chạy backend 8787+8788, áp patch frontend, chạy pipeline với kịch bản Ep1 v2 qua UI. Render Motion Canvas thật từ `world25d_spec.json` của job này là bước kiểm chứng F9 3D thật — chưa ai làm.

---

## 8. BẢN ĐỒ DELIVERABLE

**Code (không push GitHub — ATLAS quyết định):** `ai_clip_studio/` trong `~/workspace/video-16x9-v2/` — parser, adapter, gemini_planner, trait_derivation, product_flow, product_renderer, camera_planner, audio_events, timeline, motioncanvas_spec, motioncanvas25d, server, schema/SPEC/template, frontend patch 04. Zeus không bị chạm.

**Drive — thư mục dự án `HITLER_EP01_MUNICH_1914` (`1D3mCOAV_sZQ4FG5_7i5Ugf-Vqj2cB-Gp`):**

| Thư mục (ID) | File (ID) |
|---|---|
| 01_SCRIPT (`1frgnfleODiWGiYSCtccCKnngrXG0sdmy`) | `hitler_ep01_munich_1914.studio.md` (`1-vNpxaBj-_3XhWtFug9qMtjN6_zuehu7`, 22.532 B) |
| 02_STORYBOARD (`1WCOPyLoQNgmFrJ1ZeRUAIS0htu2ZnMLh`) | `contact_sheet.png` (`16oZJU17SdCJ3VWR-f9Nhxd1XMHYa37iO`) |
| 03_AUDIO (`1T8sLCgqW-87DwaFi9b0IVMnFGmXqCbnF`) | `mix.wav` (`1kQNGUz09WHdVkww2jDqcTQUXVQhsoH9S`) |
| 04_DRAFT (`1EKILfjWocVD_flD_o-kQOXSr2D_-0VOZ`) | `hitler_ep01_draft.mp4` (`1JP5pgDs3f3T9e-noDi-OKACnmLt-NUXJ`, 22.202.968 B) |
| 05_QA_REPORTS (`1H1dImZV4jQ57bRdogOGBF73-q-rwmRdA`) | `QA_REPORT.md` (`155EF06pCGVtg2zvDgofPZSDLu5us7bU3`), `manifest.json` (`135EoS1dqfxZRu2rAyWrAVVREbwLiPoyh`), `world25d_spec.json` (`13xGJ_E8ysh0JA-IiERbY4f4PtBXvE2br`), `qa_measure.json` (`13hZCI_lKEWQMwp1NLf7knII3E1wPSzLi`), `camera_proof_sheet.png` (`17E7Zis2874K0bPfgn_zXndmLsmGENGUh`), báo cáo này (`1y4pZ-P8FHid0RXmN2Un6JnD9nAJACuOP`) |
| 06_MASTER (`1dmVv8Xc15oMZkQo8biCjlXRDJhoa5xc3`) | TRỐNG |

**Báo cáo này:** `~/workspace/acceptance_loop/BAO_CAO_STUDIO_SCRIPT_V1.md` (+ bản Drive trong 05_QA_REPORTS).

**Bằng chứng đo đạc:** `~/workspace/acceptance_loop/stage3_qa/qa_measure.py` + `qa_measure.json`; frame cuối tại `stage3_qa/frames_final/`; frame job 2 tại `stage3_qa/frames_prev/`; bằng chứng engine tại `acceptance_loop/engine_stage3/`.

---

## 9. CÔNG VIỆC TIẾP THEO (ĐỀ XUẤT, CHƯA LÀM)

1. Mai xem video + nghe giọng/SFX, cho verdict sáng tạo.
2. Audit camera độc lập đối chiếu F9 (khi agent audit chạy lại được).
3. Smoke test Motion Canvas trên Windows + render thật từ `world25d_spec.json`.
4. Sửa prop-holder (resolve đại từ ngôi thứ nhất → nhân vật chính) + thiết kế lại phủ directive cho shot dẫn hành động + re-render.
5. Asset nhạc thật + chuẩn hóa giọng (BGM 12–18 dB dưới giọng, nghe được).
6. Giàu chi tiết nền (FG/MG/BG, ánh sáng, bóng, chiều sâu) — vẫn là nút thắt nghệ thuật.
7. Tách cụm phụ đề theo ngữ nghĩa.
8. End-to-end trên máy Mai (pydantic/vieneu/Chrome thật/backend + frontend).

---

*Không có video Master nào. Không có Creative PASS tự chấm nào. Không có render Motion Canvas nào được tuyên bố. Mọi con số trong báo cáo này đều đo từ artifact thật.*
