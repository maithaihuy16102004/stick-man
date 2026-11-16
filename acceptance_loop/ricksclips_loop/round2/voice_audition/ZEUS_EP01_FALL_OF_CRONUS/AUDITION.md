# Voice audition — ZEUS_EP01_FALL_OF_CRONUS

Job: `req_4d4db02aaef5`. Engine: tts_cli (/opt/hatch/bin/tts, Meta Shortwave) — VM stand-in, NOT VieNeu-TTS.

Nghe từng file MP3 bên dưới và cho biết: giọng có tự nhiên
không? Có đúng giới tính / độ tuổi của nhân vật không? Có
từ nào phát âm sai không? Không có điểm số ở đây — sóng âm
không chứng minh được giọng tự nhiên. Mai là người chấm.

Không có reuse: mỗi người nói dùng một giọng riêng.

Tổng số giọng riêng biệt: 4.

## 1. Zeus — `01_Zeus.mp3`

- Script VOICE_ID: `Đức Trí`
- Giọng máy (VM): `avocado_v2:ronan`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 1 (narration, 5.23s)
- Lời thoại: Gia đình bạn có thể hơi phức tạp. Nhưng ít nhất, cha bạn chưa từng nuốt sống năm anh chị em của bạn.

## 2. Cronus — `02_Cronus.mp3`

- Script VOICE_ID: `Mạnh Dũng`
- Giọng máy (VM): `avocado_v2:MAI_03`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 4 (dialogue, 4.68s)
- Lời thoại: Nếu không có đứa con nào lớn lên… thì làm sao chúng lật đổ được ta?

## 3. Rhea — `03_Rhea.mp3`

- Script VOICE_ID: `AUTO_SELECT_VI_FEMALE`
- Giọng máy (VM): `avocado_v2:paloma`
- Gợi ý giọng: giọng nữ
- Dòng mẫu: dòng 8 (dialogue, 4.75s)
- Lời thoại: Con phải sống. Một ngày nào đó, con sẽ cứu các anh chị của mình.

## 4. Metis — `04_Metis.mp3`

- Script VOICE_ID: `AUTO_SELECT_VI_FEMALE_DISTINCT`
- Giọng máy (VM): `avocado_v2:MAI_01`
- Gợi ý giọng: giọng nữ
- Dòng mẫu: dòng 17 (dialogue, 5.09s)
- Lời thoại: Cho cha anh uống thứ này. Phần còn lại, dạ dày của ông ấy sẽ tự giải quyết.

---

The VM stand-in synthesises Vietnamese via the shared TTS CLI. On Mai's Windows machine the VieNeu provider replaces this module and maps each script VOICE_ID to its VieNeu voice directly; the script_voice_id column is the key that mapping uses.

Các file MP3 là bản chuyển đổi trực tiếp từ file WAV đã
chuẩn hoá âm lượng mà bản draft dùng — đúng thứ người xem
nghe thấy. Không tổng hợp lại, không thay thế.
