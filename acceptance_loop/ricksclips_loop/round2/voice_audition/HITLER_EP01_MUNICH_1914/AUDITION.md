# Voice audition — HITLER_EP01_MUNICH_1914

Job: `req_ede439b89b4d`. Engine: tts_cli (/opt/hatch/bin/tts, Meta Shortwave) — VM stand-in, NOT VieNeu-TTS.

Nghe từng file MP3 bên dưới và cho biết: giọng có tự nhiên
không? Có đúng giới tính / độ tuổi của nhân vật không? Có
từ nào phát âm sai không? Không có điểm số ở đây — sóng âm
không chứng minh được giọng tự nhiên. Mai là người chấm.

Không có reuse: mỗi người nói dùng một giọng riêng.

Tổng số giọng riêng biệt: 2.

## 1. Adolf Hitler — `01_Adolf_Hitler.mp3`

- Script VOICE_ID: `Đức Trí`
- Giọng máy (VM): `avocado_v2:ronan`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 1 (narration, 8.40s)
- Lời thoại: Năm 1914, tôi hai mươi lăm tuổi. Sự nghiệp… chưa có gì đáng kể. Tiền… cũng chẳng có bao nhiêu. Tương lai… khá mù mịt.

## 2. Người lính Bavaria — `02_Người_lính_Bavaria.mp3`

- Script VOICE_ID: `Mạnh Dũng`
- Giọng máy (VM): `avocado_v2:MAI_03`
- Gợi ý giọng: giọng nam
- Dòng mẫu: dòng 5 (dialogue, 1.25s)
- Lời thoại: Gần như vậy.

---

The VM stand-in synthesises Vietnamese via the shared TTS CLI. On Mai's Windows machine the VieNeu provider replaces this module and maps each script VOICE_ID to its VieNeu voice directly; the script_voice_id column is the key that mapping uses.

Các file MP3 là bản chuyển đổi trực tiếp từ file WAV đã
chuẩn hoá âm lượng mà bản draft dùng — đúng thứ người xem
nghe thấy. Không tổng hợp lại, không thay thế.
