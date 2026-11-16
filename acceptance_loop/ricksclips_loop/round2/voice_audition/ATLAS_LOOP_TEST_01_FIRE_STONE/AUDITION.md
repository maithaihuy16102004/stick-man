# Voice audition — ATLAS_LOOP_TEST_01_FIRE_STONE

Job: `req_1a67b15fbcda`. Engine: tts_cli (/opt/hatch/bin/tts, Meta Shortwave) — VM stand-in, NOT VieNeu-TTS.

Nghe từng file MP3 bên dưới và cho biết: giọng có tự nhiên
không? Có đúng giới tính / độ tuổi của nhân vật không? Có
từ nào phát âm sai không? Không có điểm số ở đây — sóng âm
không chứng minh được giọng tự nhiên. Mai là người chấm.

Không có reuse: mỗi người nói dùng một giọng riêng.

Tổng số giọng riêng biệt: 3.

## 1. Linh — `01_Linh.mp3`

- Script VOICE_ID: `Thu Hà`
- Giọng máy (VM): `avocado_v2:paloma`
- Gợi ý giọng: giọng nữ
- Dòng mẫu: dòng 1 (narration, 5.76s)
- Lời thoại: Tôi là Linh, thợ rèn trẻ nhất làng. Sáng hôm đó, tôi tìm thấy một viên đá lạ ngay giữa đường.

## 2. Ông Ba — `02_Ông_Ba.mp3`

- Script VOICE_ID: `Mạnh Dũng`
- Giọng máy (VM): `avocado_v2:ronan`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 4 (dialogue, 4.27s)
- Lời thoại: Đặt nó xuống đi, nhẹ tay thôi. Nó đã chờ ở đây lâu lắm rồi.

## 3. Bé Nam — `03_Bé_Nam.mp3`

- Script VOICE_ID: `Minh Quân`
- Giọng máy (VM): `avocado_v2:MAI_03`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 6 (dialogue, 4.13s)
- Lời thoại: Vì đó là hòn bi ve của con! Con đánh rơi nó xuống lò rèn tuần trước!

---

The VM stand-in synthesises Vietnamese via the shared TTS CLI. On Mai's Windows machine the VieNeu provider replaces this module and maps each script VOICE_ID to its VieNeu voice directly; the script_voice_id column is the key that mapping uses.

Các file MP3 là bản chuyển đổi trực tiếp từ file WAV đã
chuẩn hoá âm lượng mà bản draft dùng — đúng thứ người xem
nghe thấy. Không tổng hợp lại, không thay thế.
