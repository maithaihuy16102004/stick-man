# BÁO CÁO AUDIT ANIMATION v6 — Nhân vật "đi ngược"

**Ngày:** 2026-11-11
**Trạng thái:** `CHARACTER_ART_REVIEW_REQUIRED` — chờ Mai xem motion test v6 và phán xét
**Phạm vi:** chỉ sửa shared engine (`ai_clip_studio/animation/`), không prototype, không video dài, không Master, không tự chấm Creative PASS, không push GitHub (parent push sau)

---

## 1. Kết luận trước tiên — Mai nói đúng, nhưng không phải ở mặt

**Verdict: CONFIRMED — nhân vật "đi ngược" là có thật, nhưng mặt thì đúng, CHÂN TAY mới đi ngược.**

Đo trên motion test v5 (192 khung, 8.0s) bằng 3 cách độc lập:

| Cách đo | Kết quả v5 |
|---|---|
| Rig-level: `facing` vs hướng di chuyển (từ joint trajectory) | **0 khung ngược.** Walk 125→570, run 570→918, walk_hold 918→1113 đều `facing=+1` đi sang phải; reverse walk 1113→570 `facing=−1`; handover Minh `+1` hướng Lan, Lan `−1` hướng Minh |
| Mắt vẽ trên khung PNG thật (eye-centroid − head-centre, chỉ tính trong đĩa đầu) | Walk/run/bend **+21…+32px** (mặt hướng PHẢI, đi PHẢI); walk_hold/handover/wave **+3.0…+7.6px** (vẫn dương; nhỏ hơn vì mắt happy là cung khép). Một lần đo âm ở f0125/f0140 là nhiễm từ biển bus-stop tối sau đầu — đo lại sạch thì dương |
| Xem trực tiếp f0030 / f0125 / f0151 | Mặt hướng phải, rõ ràng |

**Cái nhìn "đi ngược" đến từ chân tay — 2 lỗi gốc:**

### Lỗi 1 — Đầu gối gập NGƯỢC (nghiêm trọng nhất)

`rig.py` `joints()`: leg IK dùng `bend=f`, đặt đầu gối sai phía đường hông→bàn chân.
Số liệu trajectory v5:

| Khung | Chân | Đầu gối lệch sau đường hông→bàn chân |
|---|---|---|
| f24 | trái (chống) / phải (đung đưa) | 59px sau / 110px sau |
| f30 | trái (đung đưa) / phải (chống) | 68px sau / 60px sau |
| f36 | trái (đung đưa) / phải (chống) | 90px sau / 64px sau |

Gối phải ở TRÊN đường khi chống, ở TRƯỚC khi đung đưa. Kiểm chứng bằng tính IK trực tiếp: với hông→bàn chân đi xuống-trước, `bend=+1` đẩy gối về phía (−uy,+ux) = phía SAU; `bend=−1` mới đẩy về phía trước. Nhìn f0125/f0151: gối chĩa ra sau thân như hồng hạc. Vì sao lọt qua audit v5: kiểm tra độ dài xương vẫn pass bất kể phía gập — không có test nào kiểm tra phía gập của gối.

### Lỗi 2 — Tay đung đưa CÙNG PHÍA với chân trước (ipsilateral)

Từ `audit_v5_traj.json`: walk **37/51 khung ipsilateral vs 5 contralateral** (9 khung không quyết định); run **22/26 vs 2**; walk_hold 10 vs 11. Đi bộ đúng phải là contralateral (tay ngược phía chân). Gốc rễ trong `_locomote`: `arm_l=-arm_amp*cyc, arm_r=+arm_amp*cyc` với `cyc=cos(π·s/step)` — tại lúc chân phải chạm đất (s=0, cyc=1) thì tay PHẢI ở phía trước. Helper `walk_pose` cũ trong rig.py lại dùng quy ước contralateral đúng — hai helper mâu thuẫn nhau.

### Cũng bị lỗi 1: bản rig đóng băng của Eiffel v5

`~/workspace/acceptance_loop/v4/rig.py` dòng 139–141 cũng dùng `bend=f` — nên **Chiếc Ví v4 (rig chung) và Eiffel v5 (bản copy đóng băng) ĐỀU có gối gập ngược trong video đã render**. Bản đóng băng được giữ nguyên (đóng băng để tái tạo được); khi re-render Eiffel phải đồng bộ/thay bằng rig chung — ghi chú ở mục 7.

### Audit v5 đã bỏ sót những gì (nói thẳng)

Audit v5 đo foot slide (0.3px), cadence, pha bob, flight phase, trục wave, idle, teleport — nhưng **KHÔNG BAO GIỜ kiểm tra**: (1) facing-vs-travel, (2) phía gập của gối, (3) pha tay-chân. "0.3px slip" của nó chỉ tính trong đoạn walk; slide ở biên blend walk→run / kneel→walk_hold chưa từng được đo. Báo cáo này sửa cả 3 lỗ hổng đó bằng test + đo lường mới.

---

## 2. Tham chiếu RicksClips — áp dụng cái gì, không áp dụng cái gì

Nguồn: parent agent xem 6 video trên kênh (Ancient Jar 33M, Railroads 28M, Job Nobody Wants in Japan 17M, Sailors 15M, Burglar 9.1M, Everyone Ignores The Sign 7M), signed-out, không tương tác. **Không có walk/run cycle kéo dài nào trên kênh** — di chuyển chỉ là insert 2–5s (vài bước, leo, kéo, đi xa trong wide shot) rồi cắt sang tư thế đứng/ngồi. "Chạy" được kể bằng lời, không quay thành cycle. Walk/run của chúng ta phải TỰ PHÁT MINH theo phong cách này, không sao chép cycle — báo cáo này không claim so sánh cycle trực tiếp nào.

| Quan sát từ kênh | Áp dụng vào v6 | Không áp dụng / lý do |
|---|---|---|
| Facing luôn cùng hướng di chuyển (profile/3/4). Đổi hướng bằng CUT, không bao giờ quay người trong shot hay flip tức thì | ✅ Facing fix: gối trước + tay đối phía; `turn_to` mới quay qua mặt chính diện (profile → 3/4 → front → 3/4 → profile), facing đổi ở giữa; `_locomote` tự quay trong anticipation nếu đang quay sai hướng | — |
| Bước NGẮN ~1/4–1/3 chiều cao; chân đung đưa gập gối, chân chống THẲNG; nhịp chậm rãi ~70–90 bước/phút (ước lượng, không phải đo) | ✅ Bước 0.25H (~196px), nhịp ~80/phút (tính theo thời gian di chuyển; xem mục 5); chân chống thẳng qua IK mới | Nhịp 58/phút theo cách đếm lift-event là artifact của đoạn walk ngắn (2.1s, chỉ ~2.3 bước) — xem mục 5 |
| Đầu GẦN NHƯ KHÔNG bob; trọng lượng bán bằng LEAN về trước, không phải bob | ✅ Bob 0.04→0.015 (~5px, vẫn giữ pha đúng: thấp nhất lúc chạm đất, cao nhất giữa stance); lean 0.08→0.12 | Không giữ bob +9.6px của v5 chỉ vì audit v5 gọi nó là "pha đúng" |
| Tay KHÔNG đung đưa — cả hai tay bận việc (kéo dây, cầm đồ, chỉ, chống hông). Nếu có đung đưa thì nhỏ, ngược phía chân, tay là chấm | ✅ arm_amp 0.45→0.25 (đung đưa nhỏ), contralateral; walk_hold tay phải giữ ví | — |
| Bàn chân chống giữ nguyên trên đường đất nhìn thấy được; gót nhấc khi đung đưa, đặt phẳng khi chống; bàn chân là tick nhỏ | ✅ Foot planting giữ nguyên (slip 0.2px walk); run là shot NGẮN với bước dài hơn, không phải walk cycle tua nhanh | — |
| Camera CỐ ĐỊNH mỗi shot; medium/medium-close cho thoại (chân thường bị crop), wide cố định cho di chuyển; khoảng cách bán bằng phối cảnh 1 điểm + parallax lớp + scale (nhân vật foreground ~3x background). Không tracking shot theo người đi bộ | ⚠️ Áp dụng một phần: motion test vẫn dùng camera wide cố định (đúng); nhưng **chưa có** moving camera / parallax lớp trong motion test — giới hạn còn lại (mục 7) | Không tracking shot |
| Đầu oval trắng lớn ~30–35% chiều cao, outline đen dày, thân là khối màu phẳng (không phải thân que), chân que đen mảnh ~35–40% chiều cao, không shading trên nhân vật | ✅ Đã có từ stickman v4 (HEAD_RATIO 0.34) — không đổi trong vòng này | — |
| Phân biệt nhân vật bằng MÀU TRANG PHỤC, mũ, tóc — KHÔNG bằng gait. Mọi nhân vật đi cùng một kiểu bước ngắn, đầu level | ✅ **Gait dùng chung** (`walk_to`/`run_to` chỉ dùng `GAIT_DEFAULT`/`GAIT_RUN`, bỏ qua `char.gait`) | ⚠️ **XUNG ĐỘT với chỉ đạo trước của Mai (v5: per-template gait — Minh bước dài, Lan bước ngắn, cụ già lê bước).** Theo chỉ đạo mới nhất ("lấy rickclip làm tham chiếu") + tham chiếu, gait dùng chung được ưu tiên; dữ liệu per-template gait vẫn giữ trên character object nhưng không còn điều khiển locomotion. Cờ xung đột này cũng ghi trong docstring của test `TestGaitIdentity` đã viết lại. **Mai quyết định cuối cùng.** Identity giờ nằm ở trang phục/mũ/tóc (Minh suit `#2E5FA3` tóc ngắn, Lan suit `#47BD75` tóc dài, Lustig mũ bowler + ria) |
| "Everyone Ignores The Sign" là video duy nhất có walk đọc được, nhưng là REPOST của Brad Jonas (họa sĩ khác, đầu ~1/7 chiều cao) | ⚠️ Chỉ dùng foot-plant mechanics của nó (bàn chân đặt phẳng và giữ nguyên, bước ~nửa chiều cao); KHÔNG dùng làm mẫu tỉ lệ | — |

---

## 3. Cái gì đã sửa trong engine (shared engine only)

**`ai_clip_studio/animation/rig.py`:**
- Leg IK `bend=f` → `bend=-f` (gối gập về trước; tay giữ `bend=f` — khuỷu tay treo dưới/sau đường vai→tay, đúng với reach về trước). Bone-length checks vẫn pass.
- Pose thêm `turn_u` (mặc định 0.0; 0 = chưa quay, 1 = quay xong, 0.5 = chính diện).

**Gait chỉnh theo tham chiếu (`GAIT_DEFAULT` / `GAIT_RUN`):**
- `GAIT_DEFAULT`: stride_frac 0.16→0.25 (~196px/bước, ~80 bước/phút vs v5 115/phút), arm_amp 0.45→0.25, lean 0.08→0.12, bob_frac 0.04→0.015 (~5px), lift_frac 0.08→0.05.
- `GAIT_RUN`: stride_frac 0.22→0.28, arm_amp 0.60→0.45, bob_frac 0.05→0.02, lift_frac 0.10→0.06, overlap −0.30 giữ nguyên, flight giữ nguyên. Run là shot ngắn, không phải walk cycle tua nhanh.

**`ai_clip_studio/animation/primitives.py`:**
- `_locomote`: pha tay đổi sang contralateral khi di chuyển, trong anticipation và settle (kể cả số hạng bend-side của khuỷu tay); tự quay trong anticipation khi nhân vật đang quay sai hướng (capture lười ở lần gọi đầu; `turn_u` ease 0→1 trong 0.2s anticipation, facing đổi ở giữa, `turn_u` reset về 0 sau đó); chân đứng khi dừng đổi từ spread cố định ±45px sang ±step/2 (spread cố định chỉ khớp bước 0.16H của v5; với 0.25H nó sẽ nhảy chân ~35px lúc bắt đầu di chuyển).
- **`turn_to(char, new_facing, duration=0.35)` mới:** quay nhìn thấy được qua mặt chính diện, facing đổi ở giữa, dip nhỏ + lean vào cú quay; no-op nếu đã đúng hướng; đăng ký trong `PRIMITIVES` và `compile_actions`.
- **`wave` rise ease 0.5s → 0.7s** (v5 khuỷu tay 87.8px/khung lúc giơ tay).
- **`kneel_pick(char, target, duration, ground_y, hand="r")` mới** (thay cúi 77°): lunge-quỳ sâu — hông hạ tới 0.72·chiều dài đùi trên mặt đất, gối sau CHẠM đất (bàn chân sau tuck ngay sau hông ở −0.30·l_leg, cẳng chân nằm phẳng), bàn chân trước đặt trước ở +0.55·leg, thân lean 1.10 rad (~63°), tay với tới ở 50% và giữ, lúc đứng lên chân trở về split ±step/2 của walk để walk tiếp không bị blend slide. Lưu ý hình học (kiểm chứng bằng toán IK-clamp, không đoán): quỳ kiểu sách vở (hông cao một đùi, gối dưới hông) vẫn cần lean ~83° mới với tới vật trên đất với cánh tay 0.283H của rig — tệ hơn cả cúi 77°; lunge-quỳ sâu mới với tới được ở 63°.
- **`_start_moved` guard mới (phát hiện trong lúc đo v6, xem mục 5):** primitive capture trạng thái bắt đầu ở lần gọi đầu ("tay bắt đầu từ vị trí HIỆN TẠI") — nhưng renderer có thể PRE-WARM primitive ở một tư thế rồi chạy nó sau, khi segment khác đã di chuyển nhân vật: capture lúc đó bị stale và tay teleport ở khung đầu tiên. Guard re-capture khi khớp xa >50px so với chỗ primitive đặt nó lần trước, chỉ trong 0.25s đầu (sau đó tay di chuyển là do chính primitive này). Áp dụng cho `wave`, `point_at`, `reach_to`, `give_to`. Render script v6 cũng sửa: tay trái Lan giữ ví ease xuống từ midpoint handover trong 0.3s đầu của wave thay vì snap thẳng về eo.

**`ai_clip_studio/animation/character_art.py`:**
- **`resolve_view(char, default="profile")` mới:** map `turn_u` sang view (0/1 → profile, ~0.5 → front, giữa → three_quarter). Render script v6 dùng `resolve_view(ch)` thay vì hardcode `"profile"`.

---

## 4. Tests — 248 pass, 0 fail

- Baseline v5: 229 (218 ai_clip_studio + 11 youtube_16x9).
- Mới `ai_clip_studio/tests/test_animation_v6.py` — 19 tests, tất cả pass:
  - facing-vs-travel theo từng khung cho walk/run trái/phải (test lẽ ra đã bắt được bug "đi ngược" từ đầu);
  - gối không bao giờ ở sau đường hông→bàn chân quá −15px;
  - tay contralateral;
  - `turn_to` đổi facing ở giữa / `resolve_view` front ở giữa cú quay / walk tự quay không snap ở t=0;
  - kneel: gối sau trên đất ≤20px, lean <70° và >55°, tay giữ ≥9 khung;
  - wave elbow <70px/khung;
  - **stale pre-warm capture**: wave pre-warm ở tư thế đứng rồi chạy sau khi tay đã di chuyển — tay không được nhảy >70px/khung;
  - `bend_pick` cũ vẫn giữ được ví.
- Cập nhật `test_animation_v5.py`: step/cadence (0.25H, 65–95/phút), bob range giờ 2–8px (trước >8px), wave steady-state từ 0.7s với duration 1.5s, khoảng cách test run-stride kéo dài 500→1300/2.0s, `TestGaitIdentity` viết lại để assert gait dùng chung (cùng bước cho Minh/Lan/elder) với cờ xung đột trong docstring.
- **Tổng: 248 tests pass (237 ai_clip_studio + 11 youtube_16x9, 0 fail).**

---

## 5. Motion test v6 — số liệu (đo bằng `audit_animation_v6/measure_v6.py`)

Cùng 6 động tác, cùng 8.0s / 192 khung / 1920×1080 / 24fps, cùng camera/world/timing grid với v5 — chỉ khác engine. File: `motion_test_v6_minh_lan.mp4` (2,599,079 B), 0 violation frames.

| Metric | v5 | v6 | Đánh giá |
|---|---|---|---|
| Facing-vs-travel (walk/run/walk_hold) | không đo | **0 khung ngược** (mặt +20…+31px trên PNG thật, hướng phải = hướng đi) | ✅ SỬA |
| Gối sau đường hông→bàn chân (walk/run/walk_hold) | 35 walk / 29 run khung sai phía, tới 110px sau | **0 khung, worst offset 0.0px** | ✅ SỬA |
| Tay ipsilateral (walk) | 37 ipsi / 5 contra | **0 ipsi / 41 contra** (10 khung không quyết định) | ✅ SỬA |
| Tay ipsilateral (run) | 22 ipsi / 2 contra | **2 ipsi / 19 contra** | ✅ SỬA |
| Tay (walk_hold) | 10 contra / 11 ipsi | 11 contra / 14 ipsi | ⚠️ N/A — tay phải GHIM GIỮ VÍ nên metric đung đưa không áp dụng được (xem dưới) |
| Foot slide (walk) | 0.3 / 0.3 px (L/R) | **0.2 / 0.0 px** | ✅ giữ |
| Foot slide (run) | không đo | **L 0.0 / R 62.4 px** | ⚠️ slide ở biên blend walk→run (mục 7) |
| Stride (walk) | 125.5px | **196px (0.25H)** | ✅ theo tham chiếu |
| Cadence (walk) | 115/phút | **58/phút (đếm lift) / ~80/phút (theo thời gian di chuyển)** | ⚠️ xem dưới |
| Bob (walk) | +9.6px mid-stance | **~3.6px** (hip 298.5–312.4; double-support mean 303.6, mid-stance mean 307.2) | ✅ đầu gần như level |
| Run flight | 4/26 khung | **3/26 khung** | ✅ giữ |
| Bend → kneel | 77.3°, hip drop 50%, tay giữ 9 khung | **lean 63.0°, hip drop 192.1px, gối sau cách đất 1.0px, tay giữ 9/9 khung** | ✅ SỬA |
| Wave | x ±22px @ 1.85 Hz, y ~0; khuỷu tay 87.8px/khung | **x ±27px, trục x, 1.8 Hz (by construction); khuỷu tay Minh 4.4px/khung, Lan 52.5px/khung** | ✅ SỬA (Minh 87.8→4.4) |
| Lan idle | 37.8px | **37.8px** | ✅ giữ (vẫn sống) |
| Largest single-frame jump | 87.8px (khuỷu tay lúc giơ tay wave) | **84.5px (knee_l Minh, t=2.25→2.29s, biên blend walk→run); Lan lớn nhất 64.5px (elbow_l, t=7.04→7.08s, đầu wave)** | xem dưới |
| Violation frames | 0 | **0** | ✅ |

### Ghi chú đọc số liệu (không giấu artifact)

- **Largest jump còn lại — 84.5px (knee_l, biên blend walk→run) và 64.5px (elbow_l Lan, đầu wave):** cả hai đều là swing nhanh LIÊN TỤC cùng một hướng, không phải teleport (knee đi 558→641→657→687→724, đơn điệu về trước; tay Lan ease xuống liên tục). Gốc rễ của 84.5px: walk kết thúc với chân trái đang đung đưa trên không (mid-swing); anticipation 0.2s của run đặt nó xuống đất ở split của run, và gối — qua IK — mở ra nhanh khi chân duỗi thẳng. Cùng sự kiện với run slip 62.4px, nhìn ở hai khớp khác nhau. 64.5px của Lan: tay trái ease ví từ midpoint handover xuống eo trong 0.3s; khuỷu tay (IK leverage) nhanh hơn bàn tay. Trong video thật, chuyển walk→run là CUT theo tham chiếu — motion test continuous-take mới bắt buộc blend.
- **Câu chuyện guard `_start_moved` (ghi lại để QA sau khỏi mắc lại):** lần sửa đầu tiên cho wave (guard re-capture + hold lerp) ĐO LẠI VẪN Y NGUYÊN 94.1px — số liệu không cải thiện. Điều tra bằng cách tái tạo đúng chuỗi gọi (standing → give_fn(1.2) → wave_fn) trong isolation mới thấy: hàm `_start_moved` chỉ có docstring mà **không có thân hàm** (trả về `None` — guard không bao giờ fire), và test hồi quy viết cho nó cũng có điểm mù (prev=None ở khung 0 nên không đo được cú nhảy ở khung đầu tiên — test pass trong khi guard hỏng). Cả hai đã sửa: `_start_moved` có thân thật, test đo từ vị trí tay TRƯỚC khi primitive tiếp quản. Sau khi sửa thật: khuỷu tay Minh lúc wave 92.5→4.4px/khung, tay không còn dip xuống vị trí treo (hand_r giữ (1308,328)→(1306,326)→(1301,323), 2–8px/khung ở biên handover→wave). Bài học: test phải đo được đúng cái nó claim là bắt, và số liệu không cải thiện thì phải điều tra, không được "chỉnh lại cho qua".

- **Cadence 58 vs ~80:** đoạn walk chỉ 2.1s với ~2.3 bước — chỉ 2 lift-event được đếm → 2/2.08×60 = 58/phút. Tính theo thời gian di chuyển (2.27 bước / 1.7s) = ~80/phút, nằm trong khoảng tham chiếu 70–90. Con số lift-count bị thiếu do đoạn test quá ngắn, không phải walk quá chậm. Tốc độ di chuyển 445px/2.1s ≈ 0.27H/s — chậm, deliberate, đúng tham chiếu.
- **walk_hold arms 11/14 "ipsi":** tay phải bị ghim giữ ví ở eo nên x của nó gần như đi theo root; metric "tay nào ở trước" trở thành nhiễu. Không phải lỗi — tay đang bận giữ đồ, đúng như tham chiếu (tay committed to a task).
- **Wave frequency:** cửa sổ sway chỉ 0.4s (wave 1.1s − rise 0.7s) nên đo zero-crossing cho 3.0 Hz là artifact cửa sổ ngắn; tần số thật là 1.8 Hz theo code (sway = sin(2π·1.8·(t−0.7))). Báo cáo tần số theo construction, không claim đo được 1.8 Hz từ 0.4s dữ liệu.
- **Kneel lean 63°** vẫn gập sâu, nhưng là lunge-quỳ (gối sau trên đất, hông thấp) chứ không phải cúi gập người nằm ngang — xem contact sheet hàng 3 để phán bằng mắt.

---

## 6. Framing audit — lỗi còn trong Chiếc Ví v4 / Eiffel v5

Chạy `CameraPlanner.validate_framing()` trên shot list đã render (subject tái tạo bằng cách chạy lại `render_v4.POSE_FNS` / `render_cv.SCENES` ở giữa mỗi shot, với focus logic của chính renderer). Chỉ tính subject ĐƯỢC ĐỊNH của shot (nhân vật focus cho single-subject, cả hai cho two-shot, vật cho insert); nhân vật trong insert chỉ tính khi bị cắt NỬA, không tính khi ra khỏi khung sạch. "Feet cut at bottom" ở medium/tracking/reaction là **by design (waist-up framing) — KHÔNG tính là lỗi**, nhưng hệ quả: chân không thấy được trong hầu hết medium shot, nên footwork chỉ đọc được qua lean/bob.

**Motion test v5 (camera wide cố định, scale 1.0): cả 6 segment OK.**

**Eiffel v5 (14 shots) — 5 shot lỗi, vẫn còn trong video:**
- SH02 object_insert 6.15–6.55s: **Lustig bị cắt nửa** (head_y=344, cx=760) **VÀ dealer bị cắt nửa** (head_y=361, cx=1230) — lỗi "Lustig head cut in insert SH02" đã biết, nay xác nhận thêm dealer cũng bị.
- SH02 reaction 6.55–6.95s: subject bị cắt ở cạnh trái (cx=760) + subjects không fit crop.
- SH02 reaction 6.95–8.92s, SH04 reaction 15.02–17.11s, SH05 reaction 19.51–21.40s: subjects không fit crop ở scale này.
- Các shot còn lại OK. Lưu ý: 3 cờ "do not fit" ở reaction là borderline — crop 2.6x không chứa được full body là đúng với head close-up, nhưng kết hợp với vấn đề "reaction shot bị tường nâu trống chiếm" đã biết ở v5, các reaction này cần re-frame (focus đầu, căn giữa, đủ headroom).

**Chiếc Ví v4 (22 shots) — 8 shot lỗi, vẫn còn trong video:**
- S01 object_insert 2.80–4.20s và 4.20–9.66s: Minh cắt nửa (head_y≈360–366, cx=1000) + Lan cắt nửa (head_y=592, cx=960).
- S02 medium 14.65–16.81s: subject bị cắt ở cạnh phải (cx=1300) — lỗi "Minh half-cut in S02 medium" đã biết.
- S02 object_insert 16.81–18.98s và 18.98–25.40s: Minh cắt nửa (head_y=359, cx=720).
- S03 object_insert 34.01–35.71s: Lan cắt nửa (head_y=380, cx=1240).
- S03 reaction 35.71–37.41s: subjects không fit.
- S03 object_insert 41.50–47.20s: Minh cắt nửa (head_y=359, cx=760) + Lan cắt nửa (head_y=382, cx=1150).
- Các shot còn lại OK. Pattern hệ thống: insert ở 3.4x căn giữa ví/ảnh cứ cắt nửa đầu nhân vật — insert cần focus vật nhưng giữ đầu nhân vật ngoài khung sạch hoặc trong khung đủ.

**Cả hai video KHÔNG được re-render trong vòng này** (theo giới hạn). Các lỗi framing trên vẫn còn trong file đã upload trước đó.

---

## 7. Giới hạn còn lại — nói thẳng

1. **Run slip 62.4px (chân phải, biên blend walk→run):** chân phải trượt ~62px trong 0.2s blend khi chuyển từ walk sang run (walk settle đóng băng chân ở tư thế mid-stride không đối xứng; run anticipation muốn split ±step/2 của riêng nó). Trơn tru, không phải moonwalk (chân không trượt TRONG lúc di chuyển), nhưng vẫn nhìn thấy được nếu soi. Hướng sửa cho vòng sau: settle gom chân về split đối xứng, hoặc — đúng tham chiếu hơn — chuyển walk→run bằng CUT trong video thật (motion test continuous-take mới bắt buộc blend). Audit v5 chưa từng đo slide ở biên; v6 đo và báo cáo.
2. **Kneel lean 63°** vẫn gập sâu — lunge-quỳ là giải pháp hình học tốt nhất với cánh tay 0.283H của rig (quỳ kiểu sách vở cần ~83°). Trên contact sheet hàng 3: v6 rõ ràng là quỳ-nhặt (không còn nằm ngang như v5), nhưng đầu vẫn rất thấp, gần đất — đọc như cúi chào sâu hơn là quỳ gọn. Muốn đứng thẳng hơn nữa cần variant quỳ khác hoặc cánh tay dài hơn — chưa làm.
3. **Largest jump còn lại:** 84.5px knee_l ở biên blend walk→run (swing liên tục cùng hướng, không teleport — xem mục 5) và 64.5px elbow_l Lan ở đầu wave. Cả hai đều là artifact biên của format continuous-take; trong video thật các chuyển đoạn này là CUT theo tham chiếu.
4. **Static silhouette vẫn chưa đủ phân biệt (IoU 0.812 từ v5, chưa đo lại):** khác biệt gait chỉ thấy khi chuyển động; identity dựa vào trang phục/mũ/tóc. Đây là giới hạn của character art, không phải animation.
5. **Motion test vẫn môi trường hộp trơn** (nay có signpost/bench signatures), **không moving camera**, **không so sánh trực tiếp cycle RicksClips** (theo thiết kế — kênh không có cycle kéo dài).
6. **Chiếc Ví v4 / Eiffel v5 CHƯA re-render** — gối ngược + lỗi framing ở mục 6 vẫn còn trong các video đó. Khi re-render phải đồng bộ rig đóng băng của Eiffel với rig chung.
7. **Xung đột per-template gait** (mục 2) chờ Mai quyết định.
8. **Không có Creative PASS tự chấm.** Trạng thái vẫn `CHARACTER_ART_REVIEW_REQUIRED` — Mai xem motion test v6 và phán xét xem còn "đi ngược" không.

---

## 8. Deliverables (Drive TEST folder + report cả ở root)

| File | Drive ID | Size |
|---|---|---|
| motion test v6 MP4 | 174GcUfSTXIWWUyMMLAqBWLx7Mk52C-08 | 2,599,079 B |
| contact sheet v5-vs-v6 PNG | 1UrBVxXQPkmu3dmCjkf4LTkpNUtyNm4eX | 885,218 B |
| BAO_CAO_AUDIT_ANIMATION_V6.md (TEST folder) | 11_PSEy-TZZz9CrFj1XHIhC7-wdYj40Fj | 25,044 B |
| BAO_CAO_AUDIT_ANIMATION_V6.md (root folder) | 17Lax_afpIbV4f6E6ebhFsGxYen03equg | 25,044 B |

Tất cả đã verify bằng `drive files get` (id + name + size + parents).
