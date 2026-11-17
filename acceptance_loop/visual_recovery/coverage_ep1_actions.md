# Coverage note — Ep1 ACTION directives (Subagent A)

Generated deterministically by `ai_clip_studio/action_compiler.py`
from job `req_c4f037b79499` (`scene_package.json` + `timeline.json`, read-only).
Script hash `709ef2f0...`. Every ACTION sentence is accounted for exactly once:
**52 events + 19 unsupported = 71 sentences.**
No idle substitution: zero IDLE events. All event times are `time_source: estimated`
(the job timeline carries no V1 shot ids/spans — see the handoff limits).

## Unsupported categories (explicit, never dropped)

- AUDIO: 1
- CAMERA: 2
- COSTUME_STATE: 1
- DIALOGUE: 2
- ENVIRONMENT: 5
- MAP: 8

## Rows

| action_id | status | type/category | actor | prop | directive |
|---|---|---|---|---|---|
| SC01_SH01_ACT01 | EVENT | WALK | CHAR_HITLER |  | Hitler đi bộ trên vỉa hè |
| SC01_SH01_ACT02 | EVENT | WALK | CHAR_HITLER |  | Hai tay chuyển động theo bước chân |
| SC01_SH01_ACT03 | EVENT | WALK | CHAR_BACKGROUND_CIVILIANS |  | Người dân đi ngang tự nhiên |
| SC01_SH01_ACT04 | EVENT | HEAD_TILT | CHAR_HITLER |  | Hitler hơi cúi đầu |
| SC01_SH02_ACT01 | EVENT | STOP | CHAR_HITLER |  | Hitler dừng bước |
| SC01_SH02_ACT02 | EVENT | TAKE_OUT | CHAR_HITLER | prop_wallet | Lấy ví từ túi áo |
| SC01_SH02_ACT03 | EVENT | OPEN_WALLET | CHAR_HITLER | prop_wallet | Mở ví bằng hai tay |
| SC01_SH02_ACT04 | EVENT | LOOK_AT | CHAR_HITLER | prop_wallet | Nhìn vào chiếc ví gần như trống rỗng |
| SC01_SH03_ACT01 | EVENT | CLOSE_WALLET | CHAR_HITLER | prop_wallet | Hitler đóng ví |
| SC01_SH03_ACT02 | EVENT | PUT_AWAY | CHAR_HITLER | prop_wallet | Cất ví vào túi |
| SC01_SH03_ACT03 | EVENT | LOOK_AT | CHAR_HITLER |  | Nhìn về phía cuối con phố |
| SC01_SH03_ACT04 | EVENT | BREATHE | CHAR_HITLER |  | Thở nhẹ |
| SC02_SH01_ACT01 | UNSUPPORTED | MAP | — | — | Hiển thị bản đồ châu Âu năm 1914 |
| SC02_SH01_ACT02 | UNSUPPORTED | MAP | — | — | Làm nổi bật các quốc gia liên quan theo diễn biến lịch sử |
| SC02_SH01_ACT03 | UNSUPPORTED | MAP | — | — | Hiển thị các đường kết nối có kiểm chứng |
| SC02_SH01_ACT04 | UNSUPPORTED | CAMERA | — | — | Camera mở rộng để thể hiện quy mô cuộc chiến |
| SC02_SH01_ACT05 | UNSUPPORTED | MAP | — | — | Giữ bản đồ dễ đọc |
| SC03_SH01_ACT01 | EVENT | SIT_AT_DESK | CHAR_HITLER |  | Hitler ngồi trước bàn gỗ |
| SC03_SH01_ACT02 | EVENT | LOOK_AT | CHAR_HITLER | prop_letter | Nhìn tờ đơn |
| SC03_SH01_ACT03 | EVENT | HOLD_PEN | CHAR_HITLER | prop_pen | Cầm bút |
| SC03_SH01_ACT04 | EVENT | WRITE | CHAR_HITLER | prop_pen | Bắt đầu viết |
| SC03_SH02_ACT01 | UNSUPPORTED | CAMERA | — | — | Cận cảnh bàn tay |
| SC03_SH02_ACT02 | EVENT | WRITE | CHAR_HITLER | prop_pen | Ngòi bút tiếp xúc mặt giấy |
| SC03_SH02_ACT03 | EVENT | WRITE | CHAR_HITLER | prop_pen | Cổ tay chuyển động tự nhiên |
| SC03_SH02_ACT04 | EVENT | SIGN | CHAR_HITLER | prop_pen | Hitler ký tên |
| SC03_SH03_ACT01 | EVENT | RELEASE | CHAR_HITLER | prop_pen | Hitler đặt bút xuống |
| SC03_SH03_ACT02 | EVENT | PICK_UP | CHAR_HITLER | prop_letter | Cầm tờ đơn lên |
| SC03_SH03_ACT03 | EVENT | STAND_FROM_CHAIR | CHAR_HITLER |  | Đứng dậy |
| SC03_SH03_ACT04 | EVENT | HAND_OVER | CHAR_HITLER | prop_letter | Đưa đơn về phía người tiếp nhận ngoài khung hình |
| SC04_SH01_ACT01 | EVENT | WALK | CHAR_SOLDIER |  | Hitler bước đến gần người lính |
| SC04_SH01_ACT02 | EVENT | STOP | CHAR_SOLDIER |  | Dừng lại ở khoảng cách trò chuyện tự nhiên |
| SC04_SH01_ACT03 | EVENT | LOOK_AT | CHAR_BACKGROUND_SOLDIERS |  | Nhìn hàng tân binh |
| SC04_SH01_ACT04 | EVENT | TURN | CHAR_SOLDIER |  | Quay sang người lính |
| SC04_SH02_ACT01 | EVENT | LOOK_AT | CHAR_SOLDIER |  | Người lính nhìn Hitler |
| SC04_SH02_ACT02 | EVENT | SHRUG | CHAR_SOLDIER |  | Nhún vai nhẹ |
| SC04_SH02_ACT03 | UNSUPPORTED | DIALOGUE | — | — | Trả lời với vẻ thờ ơ |
| SC04_SH03_ACT01 | EVENT | HEAD_TILT | CHAR_HITLER |  | Hitler nghiêng đầu |
| SC04_SH03_ACT02 | EVENT | BROW_RAISE | CHAR_HITLER |  | Nhướng mày |
| SC04_SH03_ACT03 | EVENT | RAISE_HAND | CHAR_HITLER |  | Đưa một tay lên khi đặt câu hỏi |
| SC04_SH04_ACT01 | EVENT | WAIT | CHAR_SOLDIER |  | Người lính im lặng một nhịp |
| SC04_SH04_ACT02 | EVENT | LOOK_AT | CHAR_SOLDIER |  | Nhìn sang bên |
| SC04_SH04_ACT03 | EVENT | TURN | CHAR_HITLER |  | Quay mắt lại phía Hitler |
| SC04_SH04_ACT04 | UNSUPPORTED | DIALOGUE | — | — | Trả lời ngắn gọn |
| SC05_SH01_ACT01 | UNSUPPORTED | MAP | — | — | Hiển thị vị trí Bavaria |
| SC05_SH01_ACT02 | UNSUPPORTED | MAP | — | — | Làm nổi bật khu vực Tây Flanders |
| SC05_SH01_ACT03 | UNSUPPORTED | MAP | — | — | Hiển thị tuyến di chuyển minh họa |
| SC05_SH01_ACT04 | UNSUPPORTED | MAP | — | — | Không khẳng định tuyến đường chính xác khi chưa có tư liệu |
| SC05_SH02_ACT01 | EVENT | MARCH | CHAR_BACKGROUND_SOLDIERS |  | Đoàn binh lính hành quân trên đường đất |
| SC05_SH02_ACT02 | EVENT | MARCH | CHAR_HITLER |  | Hitler đi giữa đội hình |
| SC05_SH02_ACT03 | EVENT | MARCH | CHAR_HITLER |  | Tay và chân chuyển động đúng chu kỳ |
| SC05_SH02_ACT04 | EVENT | CARRY | CHAR_HITLER | prop_military_bag | Túi hành quân dao động nhẹ |
| SC05_SH02_ACT05 | EVENT | MARCH | CHAR_BACKGROUND_SOLDIERS |  | Các binh lính bước lệch pha tự nhiên |
| SC06_SH01_ACT01 | UNSUPPORTED | ENVIRONMENT | — | — | Hiển thị chiến hào trong mưa |
| SC06_SH01_ACT02 | EVENT | WALK_MUD | CHAR_BACKGROUND_SOLDIERS |  | Binh lính di chuyển khó khăn |
| SC06_SH01_ACT03 | UNSUPPORTED | ENVIRONMENT | — | — | Nước đọng trong các vũng bùn |
| SC06_SH01_ACT04 | UNSUPPORTED | ENVIRONMENT | — | — | Khói xuất hiện ở xa |
| SC06_SH02_ACT01 | EVENT | WALK_MUD | CHAR_HITLER |  | Hitler bước qua lối đi đầy bùn |
| SC06_SH02_ACT02 | EVENT | WALK_MUD | CHAR_HITLER |  | Giày lún nhẹ khi tiếp xúc mặt đất |
| SC06_SH02_ACT03 | EVENT | WALK_MUD | CHAR_HITLER |  | Cơ thể nghiêng để giữ thăng bằng |
| SC06_SH02_ACT04 | EVENT | WALK_MUD | CHAR_HITLER |  | Tay chuyển động tự nhiên |
| SC06_SH02_ACT05 | UNSUPPORTED | COSTUME_STATE | — | — | Quần áo bám bùn |
| SC06_SH03_ACT01 | UNSUPPORTED | AUDIO | — | — | Tiếng pháo vọng từ xa |
| SC06_SH03_ACT02 | EVENT | REACT | CHAR_HITLER |  | Hitler giật mình |
| SC06_SH03_ACT03 | EVENT | REACT | CHAR_HITLER |  | Vai co lại |
| SC06_SH03_ACT04 | EVENT | REACT | CHAR_HITLER |  | Nhân vật cúi người theo phản xạ |
| SC06_SH03_ACT05 | UNSUPPORTED | ENVIRONMENT | — | — | Khói xuất hiện ở hậu cảnh |
| SC06_SH04_ACT01 | EVENT | HEAD_TILT | CHAR_HITLER |  | Hitler từ từ ngẩng đầu |
| SC06_SH04_ACT02 | UNSUPPORTED | ENVIRONMENT | — | — | Mưa rơi trên khuôn mặt |
| SC06_SH04_ACT03 | EVENT | LOOK_AT | CHAR_HITLER |  | Nhân vật nhìn về phía xa |
| SC06_SH04_ACT04 | EVENT | BLINK | CHAR_HITLER |  | Chớp mắt nhẹ |
| SC06_SH04_ACT05 | EVENT | EXPRESSION_HOLD | CHAR_HITLER |  | Giữ biểu cảm mệt mỏi |

## Shot expressions (negation-aware, via expression_library)

- SC01_SH01: raw='Thoughtful' -> thinking (negated=False, label=thinking)
- SC01_SH02: raw='Disappointed' -> sad (negated=False, label=sad)
- SC01_SH03: raw='Uncertain' -> doubtful (negated=False, label=doubtful)
- SC03_SH01: raw='Focused' -> thinking (negated=False, label=focused)
- SC03_SH03: raw='Determined' -> angry (negated=False, label=determined)
- SC04_SH01: raw='Curious' -> surprised (negated=False, label=curious)
- SC04_SH02: raw='Deadpan' -> neutral (negated=False, label=deadpan)
- SC04_SH03: raw='Hopeful, naive' -> happy (negated=False, label=hopeful)
- SC04_SH04: raw='Skeptical' -> doubtful (negated=False, label=doubtful)
- SC05_SH02: raw='Tired, serious' -> sad (negated=False, label=sad)
- SC06_SH02: raw='Exhausted' -> sad (negated=False, label=sad)
- SC06_SH03: raw='Fear, exhaustion' -> worried (negated=False, label=worried)
- SC06_SH04: raw='Grim, reflective' -> sad (negated=False, label=sad)
