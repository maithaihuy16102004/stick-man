# VEBAY SCRIPT — TEMPLATE DÙNG CHO AI

Template này khớp với parser hiện tại của VEBAY Studio. Có thể sao chép phần
`PROMPT GỬI AI` để yêu cầu ChatGPT/Gemini/Claude viết kịch bản, sau đó dán riêng
phần `script.md` mà AI trả về vào **Script Studio**.

## 1. Thông tin cần đưa cho AI

Trước khi gửi prompt, thay các giá trị trong ngoặc vuông:

- Chủ đề/câu chuyện: `[CHỦ ĐỀ]`
- Thời lượng: `[SỐ GIÂY]`
- Khung hình: `9:16` hoặc `16:9`
- FPS: `24`, `30` hoặc `60` (khuyến nghị `30`)
- Mã project đã tạo trong VEBAY Studio: `[EPISODE_ID]`
- Nhân vật có sẵn: `[CHARACTER_ID]` — phải trùng tên file PNG hoặc tên thư mục
  trong `episodes/[EPISODE_ID]/characters/`
- Bối cảnh: `[BỐI CẢNH]`
- Đạo cụ quan trọng: `[ĐẠO CỤ]`
- Giọng kể/phong cách: `[GIỌNG KỂ]`
- Mục tiêu cảm xúc và punchline: `[CẢM XÚC / PUNCHLINE]`

## 2. Prompt gửi AI

```text
Bạn là biên kịch kiêm đạo diễn hoạt hình cho VEBAY Studio.

Hãy viết một kịch bản hoàn chỉnh bằng tiếng Việt theo đúng cú pháp script.md
bên dưới. Chỉ trả về nội dung script.md trong một code block Markdown, không
giải thích bên ngoài.

THÔNG TIN SẢN XUẤT
- EPISODE_ID: [EPISODE_ID]
- Chủ đề/câu chuyện: [CHỦ ĐỀ]
- Tổng thời lượng: [SỐ GIÂY] giây
- FORMAT: [9:16 hoặc 16:9]
- FPS: 30
- Nhân vật được phép dùng: [CHARACTER_ID hoặc danh sách ID]
- Bối cảnh 3D: [BỐI CẢNH]
- Đạo cụ: [ĐẠO CỤ]
- Giọng kể: [GIỌNG KỂ]
- Cảm xúc/punchline: [CẢM XÚC / PUNCHLINE]

QUY TẮC BẮT BUỘC
1. SHOT đánh số liên tục từ 01. Timeline bắt đầu 00:00, không có khoảng trống,
   không chồng thời gian và kết thúc đúng tổng thời lượng.
2. Timecode chỉ dùng giây nguyên theo mẫu 00:00–00:03; không dùng số lẻ.
3. Mỗi shot bắt buộc có VOICE và HÌNH ẢNH.
4. VOICE chỉ chứa lời thực sự được đọc. Viết vừa đủ để đọc tự nhiên trong
   thời lượng shot; không nhét hướng dẫn diễn xuất vào VOICE.
5. HÌNH ẢNH phải ghi rõ: nhân vật nào, đang làm gì, nhìn về đâu, biểu cảm,
   chuyển trọng lượng, tương tác đạo cụ, vị trí/bối cảnh và phản ứng môi trường.
6. CHARACTERS chỉ dùng đúng ID đã cung cấp, phân cách bằng dấu phẩy.
7. MOTION RULE viết các hành động ngắn theo thứ tự, phân cách dấu phẩy, ví dụ:
   notice, anticipate, walk, reach, contact, react, recover.
8. CAMERA RULE mô tả một camera có mục đích, ví dụ: side_tracking,
   low_angle_insert, three_quarter_dolly, reaction_close_up, wide_reveal.
9. POPUP là chữ ngắn xuất hiện trên màn hình; để trống nếu không cần.
10. Mặc định ghi SFX: none. Engine sẽ tự đọc ngữ nghĩa của VOICE, HÌNH ẢNH và
    POPUP để chọn meme/SFX. Chỉ ghi tên SFX thủ công khi được cung cấp chính xác
    tên file WAV đã có trong audio/sfx/; không ghi nhãn nội bộ như sfx:impact.
11. Dùng từ mô tả chính xác sự kiện âm thanh/hình ảnh như “va chạm”, “chạy”,
    “tăng tốc”, “bất ngờ”, “hoảng”, “ngơ ngác”, “phát hiện”, “nảy”, “dừng gấp”,
    “hài”, “căng thẳng” để hệ thống tự chọn media phù hợp.
12. Không tạo slideshow, không trượt sprite toàn thân, không đổi nhân vật thành
    chibi. Mỗi shot phải có hành động, phản ứng hoặc thay đổi trạng thái rõ ràng.

CÚ PHÁP PHẢI GIỮ NGUYÊN
EPISODE_ID: [EPISODE_ID]
FORMAT: [9:16 hoặc 16:9]
FPS: 30
SCENE_TYPE: [tên_bối_cảnh_dạng_snake_case]

## SHOT 01 — 00:00–00:03
VOICE: [lời được đọc]
HÌNH ẢNH: [mô tả hình ảnh và diễn xuất]
CHARACTERS: [CHARACTER_ID]
POPUP: [chữ ngắn hoặc để trống]
SFX: none
MOTION RULE: [chuỗi hành động]
CAMERA RULE: [camera có mục đích]
SCENE TYPE: [tên_bối_cảnh_dạng_snake_case]
```

## 3. Template `script.md` trống

```markdown
EPISODE_ID: [PHẢI_TRÙNG_TÊN_PROJECT]
FORMAT: 9:16
FPS: 30
SCENE_TYPE: [street_slope / laboratory / office / ...]

## SHOT 01 — 00:00–00:03
VOICE: [Lời kể hoặc lời thoại được đọc]
HÌNH ẢNH: [CHARACTER_ID] [hành động], [hướng nhìn], [biểu cảm], [chuyển trọng lượng], [tương tác đạo cụ] trong [bối cảnh].
CHARACTERS: [CHARACTER_ID]
POPUP:
SFX: none
MOTION RULE: notice, anticipate, action, follow_through
CAMERA RULE: establishing_tracking
SCENE TYPE: [scene_type]

## SHOT 02 — 00:03–00:06
VOICE: [Lời được đọc]
HÌNH ẢNH: [Mô tả diễn biến mới và phản ứng cụ thể]
CHARACTERS: [CHARACTER_ID]
POPUP: [TỐI ĐA MỘT CỤM NGẮN]
SFX: none
MOTION RULE: react, reach, contact
CAMERA RULE: three_quarter_dolly
SCENE TYPE: [scene_type]

## SHOT 03 — 00:06–00:10
VOICE: [Lời kết hoặc punchline]
HÌNH ẢNH: [Cao trào, hậu quả và recovery của nhân vật]
CHARACTERS: [CHARACTER_ID]
POPUP:
SFX: none
MOTION RULE: impact, lose_balance, recover, reaction
CAMERA RULE: reaction_close_up
SCENE TYPE: [scene_type]
```

## 4. Ví dụ hoàn chỉnh — 10 giây

Ví dụ này minh họa cú pháp; `MINH_057` chỉ dùng được nếu asset tương ứng thực sự
có trong thư mục `characters/` của project.

```markdown
EPISODE_ID: EP_TEST_057
FORMAT: 9:16
FPS: 30
SCENE_TYPE: stylized_hilly_street

## SHOT 01 — 00:00–00:02
VOICE: Minh tưởng kéo vali xuống dốc sẽ nhẹ hơn.
HÌNH ẢNH: MINH_057 bước tự tin xuống con đường dốc, thân nghiêng nhẹ theo bước chân, mắt nhìn về phía trước; tay phải giữ tay kéo của chiếc vali teal đang lăn sát phía sau.
CHARACTERS: MINH_057
POPUP:
SFX: none
MOTION RULE: confident_walk, weight_shift, hold_prop
CAMERA RULE: side_tracking_with_parallax
SCENE TYPE: stylized_hilly_street

## SHOT 02 — 00:02–00:04
VOICE: Nhưng chiếc vali bất ngờ tăng tốc.
HÌNH ẢNH: Bánh vali lăn nhanh xuống dốc; MINH_057 nhìn xuống, mắt mở lớn, vai giật lên và chân đổi nhịp để chạy theo.
CHARACTERS: MINH_057
POPUP: ỦA?
SFX: none
MOTION RULE: notice, surprise, anticipate_run
CAMERA RULE: low_angle_wheel_then_focus_character
SCENE TYPE: stylized_hilly_street

## SHOT 03 — 00:04–00:07
VOICE: Chưa kịp hiểu chuyện gì, Minh đã bị nó kéo đi!
HÌNH ẢNH: MINH_057 hoảng hốt chạy theo chiếc vali, thân nghiêng về trước, tay vươn căng nhưng không giãn hình; bàn tay bám đúng tay kéo, chân đạp đất rõ và áo tóc có follow-through.
CHARACTERS: MINH_057
POPUP:
SFX: none
MOTION RULE: run, reach, contact, acceleration, follow_through
CAMERA RULE: three_quarter_dolly_tracking
SCENE TYPE: stylized_hilly_street

## SHOT 04 — 00:07–00:10
VOICE: Ai ngờ người kéo vali lại thành người bị vali kéo.
HÌNH ẢNH: Vali va chạm vỉa hè rồi dừng gấp; MINH_057 chúi người, loạng choạng, lấy lại thăng bằng và nhìn chiếc vali ngơ ngác trước khi quay sang camera.
CHARACTERS: MINH_057
POPUP: AI KÉO AI?
SFX: none
MOTION RULE: impact, lose_balance, overshoot, recover, awkward_reaction
CAMERA RULE: medium_reaction_close_up
SCENE TYPE: stylized_hilly_street
```

## 5. Cú pháp SFX và meme

### Chế độ tự động — khuyến nghị

```text
SFX: none
```

`none` nghĩa là không yêu cầu file thủ công. Media tự động vẫn hoạt động. Engine
đọc `VOICE`, `HÌNH ẢNH`, `POPUP`, sau đó tự thêm tối đa 2 SFX và 1 meme overlay
cho mỗi shot từ kho đã được duyệt quyền.

Các nhóm từ khóa hiện được nhận biết:

| Ý định | Từ mô tả nên có trong shot |
|---|---|
| Va chạm | va chạm, đâm, đập, chạm, rơi, ngã, dừng gấp |
| Chuyển động | chạy, lao, tăng tốc, trượt, lăn nhanh, vút |
| Bất ngờ | bất ngờ, ngạc nhiên, hoảng, giật mình, sững |
| Ngượng/ngơ | ngơ ngác, bối rối, lúng túng, im lặng |
| Phát hiện | nhìn thấy, phát hiện, xuất hiện, lộ ra, mở ra |
| Nảy/recovery | nảy, bật, lấy lại thăng bằng |
| Lỗi/thất bại | sai, thất bại, lỗi, hỏng |
| Hài | hài, buồn cười, cười, trò đùa |
| Căng thẳng | căng thẳng, hồi hộp, chờ đợi |
| Dừng | dừng, phanh, khựng |

### Chỉ định file WAV thủ công

```text
SFX: footstep_stone, suitcase_roll, curb_hit
```

Khi dùng cách này, các file sau phải tồn tại thật:

```text
audio/sfx/footstep_stone.wav
audio/sfx/suitcase_roll.wav
audio/sfx/curb_hit.wav
```

Không ghi phần mở rộng `.wav` trong dòng `SFX`. Không ghi URL. Không ghi nhãn
kho như `sfx:impact`; nhãn đó do engine quản lý nội bộ.

## 6. Các trường parser hiện hỗ trợ

| Trường | Bắt buộc | Ý nghĩa |
|---|---:|---|
| `EPISODE_ID` | Có | Phải trùng chính xác tên thư mục/project |
| `FORMAT` | Có | Chỉ `9:16` hoặc `16:9` |
| `FPS` | Có | Chỉ `24`, `30`, `60` |
| `SCENE_TYPE` | Không | Bối cảnh mặc định toàn tập |
| `SHOT` + timecode | Có | Đánh số liên tục, timeline liền mạch |
| `VOICE` | Có | Nội dung VieNeu-TTS sẽ đọc |
| `HÌNH ẢNH` | Có | Diễn xuất, bối cảnh, đạo cụ, hành động |
| `CHARACTERS` | Nên có | Danh sách ID asset, phân cách dấu phẩy |
| `POPUP` | Không | Typography ngắn; để trống nếu không dùng |
| `SFX` | Không | `none` hoặc danh sách tên WAV không có đuôi |
| `MOTION RULE` | Không | Chuỗi hành động; mặc định `idle_breathing` |
| `CAMERA RULE` | Không | Ý đồ camera; mặc định `gentle_orbit` |
| `SCENE TYPE` | Không | Ghi đè bối cảnh riêng cho shot |

`BGM`, vị trí SFX chính xác, camera tọa độ, ánh sáng chi tiết và action keyframe
không phải trường trực tiếp của `script.md` hiện tại; chúng thuộc
`episode_config.json` hoặc được VEBAY Studio/engine tạo ở bước phân tích.

## 7. Lỗi thường gặp

- `EPISODE_ID` khác tên project: parser từ chối.
- Timecode có khoảng trống/chồng nhau hoặc dùng `00:02.5`: parser từ chối.
- Thiếu `VOICE` hoặc `HÌNH ẢNH`: parser từ chối.
- Ghi một `CHARACTER_ID` chưa có asset: parser báo thiếu character PNG.
- Ghi `SFX: click.wav`: sai; phải ghi `SFX: click`.
- Ghi `SFX: sfx:impact`: sai; đây là nhãn nội bộ, không phải tên file.
- Thêm các trường tự nghĩ ra như `BGM:` trong shot: parser hiện không sử dụng.

