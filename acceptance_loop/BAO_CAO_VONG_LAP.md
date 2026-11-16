# Báo cáo vòng lặp tự đánh giá video 16:9 — Victor Lustig / Eiffel Tower
Ngày: 2026-11-11. Ngưỡng: tổng có trọng số >= 8.0, mọi hạng mục >= 7.0, không hard fail.
Câu chuyện: Victor Lustig bán tháp Eiffel hai lần (1925). Phong cách Ricks Clips, 16:9, 1920x1080, 24 fps.
Giới hạn đã tuân thủ: tối đa 3 vòng; không sửa code gốc trong ~/workspace/video-upstream/; không push GitHub;
không dùng media.generate_video (0 video AI); chỉ dùng media.generate_image (6 ảnh keyframe) + FFmpeg + TTS.

## Điểm từng vòng (thang 0-10)
| Hạng mục (trọng số) | Vòng 1 | Vòng 2 | Vòng 3 |
|---|---|---|---|
| character_consistency (15%) | 4.0 | 7.0 | 7.0 |
| scene_environment (15%) | 7.0 | 8.0 | 8.0 |
| camera_framing_16x9 (10%) | 10.0 | 10.0 | 10.0 |
| motion_smoothness (10%) | 5.0 | 6.0 | 7.0 |
| story_hook_twist_payoff (15%) | 3.0 | 8.0 | 8.0 |
| voice_narration_timing (15%) | 5.0 | 5.0 | 8.0 |
| sfx_music_sync (10%) | 4.0 | 5.0 | 6.0 |
| captions_legibility (10%) | 6.0 | 9.0 | 9.0 |
| **Tổng có trọng số** | **5.35** | **7.20** | **7.85** |
| Kết quả | FAIL | FAIL | FAIL (sát ngưỡng) |

## Lỗi đã sửa mỗi vòng
- Vòng 1 -> 2: lỗi render zoompan d=90 khiến video chỉ lặp shot 1 suốt 15s, twist không xuất hiện (story 3.0).
  Sửa: zoompan d=1, zoom theo frame 'on'; làm lại shot twist (đầu đen -> đúng thiết kế dealer ở shot 2);
  thêm shot tàu; twist dời về đúng 70.0%. Story 3.0 -> 8.0, character 4.0 -> 7.0, captions 6.0 -> 9.0.
- Vòng 2 -> 3: audio chỉ là tone placeholder, không có lời thoại thật (voice 5.0).
  Sửa: TTS thật 5 câu (giọng avocado_v2:MAI_03, tốc độ 1.00x), đo thời lượng thật từng câu
  (3.552 / 3.768 / 3.600 / 3.792 / 3.792 giây), kéo timeline từ 15.0s lên 21.404s cho vừa audio
  thay vì cắt câu cuối (đúng nguyên tắc sửa lỗi V51); twist giữ ở 70.2%; thêm pan ngang + SFX
  tiếng tàu và tiếng giấy. Voice 5.0 -> 8.0, motion 6.0 -> 7.0, sfx 5.0 -> 6.0.

## Bản cuối cùng — v3
- File: eiffel_16x9_v3.mp4, 21.5s, 1920x1080, 24 fps, H.264 High, AAC 48kHz, -14 LUFS.
- Drive: file ID 1qfKSv6rO0iuaRbxQPYHtZdmOckpuqaeO — https://drive.google.com/file/d/1qfKSv6rO0iuaRbxQPYHtZdmOckpuqaeO/view
- Evaluation JSON trên Drive: file ID 1CQp-MTcGHd0C7ym70k6CFUGVeYRwf_Ot — https://drive.google.com/file/d/1CQp-MTcGHd0C7ym70k6CFUGVeYRwf_Ot/view
- Evaluation JSON trong workspace: ~/workspace/acceptance_loop/v3/out/eiffel_16x9_v3_evaluation.json
- Không có hard fail nào: đúng tỉ lệ/độ phân giải, không viền đen (cropdetect 1920:1080:0:0),
  có hook/twist/payoff, câu cuối kết thúc ở 21.204s trong timeline 21.404s (không bị cắt), có audio.

## Còn thiếu gì để đạt 8.0
- Chỉ còn sfx_music_sync 6.0 (< 7.0) và tổng thiếu 0.15 điểm. Cần: SFX thật khớp hành động từng shot
  (tiền giấy, hơi nước tàu, cửa khách sạn, đám đông) thay vì SFX tổng hợp, và nhạc nền duck -14 dB dưới lời thoại.
- Giới hạn cấu trúc của phương pháp keyframe + Ken Burns: nhân vật là tư thế tĩnh, không có animation tay/chân thật;
  motion chỉ đạt 7.0 nhờ pan/zoom. Muốn lên 8.0+ cần animation nhân vật thật (Motion Canvas / Three.js như pipeline V5.1)
  hoặc generate_video.
- Lưu ý trung thực: narration v3 chưa được nghe kiểm chứng bằng tai (faster_whisper chưa cài, pip bị chặn PEP 668);
  chỉ xác minh bằng thời lượng đo được, md5 khác nhau từng câu, và RMS có năng lượng giọng nói trong cả 5 cửa sổ câu thoại.

## Các bản đã upload lên Drive (folder 1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm)
- v1: mp4 11xdWc_kkaAGCVIgfIhHsftTWnnV8_J2K ; eval 1KFYgugOOxobvLX3oDKVOnrXd43Ff5rlS
- v2: mp4 17cjr56lbaWvZEbeKSgjoP7JGwk5JNlyB ; eval 1MZKrkXBxB8vj2XzGCyLUE3oleeaZXUyR
- v3: mp4 1qfKSv6rO0iuaRbxQPYHtZdmOckpuqaeO ; eval 1CQp-MTcGHd0C7ym70k6CFUGVeYRwf_Ot

## Vòng 4 (2026-11-11) — animation thật frame-by-frame — 8.75/10 — PASS

Phương pháp: renderer frame-by-frame bằng code (`~/workspace/acceptance_loop/v4/`),
không phải keyframe + Ken Burns, không clip AI (0 clip media.generate_video).
Motion Canvas đã thử trước (timebox, /tmp/mc-test): npm install OK, Vite chạy được,
nhưng Chrome duy nhất trên VM `/opt/meta-chromium/chrome` không launch được làm
puppeteer executable — lỗi `Hatch WebGL domain policy is required for browser
startup` (kiểm chứng bằng chạy trực tiếp); không có chromium/google-chrome nào khác.
Vì vậy dùng renderer dự phòng với báo cáo kỹ thuật rõ ràng (đúng chỉ đạo mục 1).

- Rig: stickman 12 khớp V51 (headRatio 0.146), IK 2-bone tay/chân, hip height
  0.43H + clamp reach 98% để không giãn xương (lỗi này do unit test phát hiện:
  chân dài 257.6 px nhưng hông cao 258 px → test bone-length invariant fail,
  đã sửa). Walk cycle, handoff, wave, shrug, cover-face, arms-up.
- Motion (out/motion_report.json, ngưỡng > 1.5 px/frame): SH01 18.64, SH02 4.22
  (vòng render đầu chỉ 0.63 — FAIL, đã sửa: đi bộ vào từ cửa + đếm tiền + gật đầu),
  SH03 18.81, SH04 2.44, SH05 10.81. Tất cả 5 shot PASS.
- Audio: TTS thật v3 giữ nguyên (21.404s, không cắt câu cuối); 7 SFX THẬT trong
  catalog (bell/money/whoosh/boom/violin/wow, RMS đo được từng cửa sổ); nhạc nền
  BGM thật nhưng file gốc quá nhỏ (RMS 0.0024, peak -40 dBFS) nên normalize về
  bed RMS 0.02, duck -14.2 dB dưới lời thoại (đo được 0.0072 vs narration 0.037).
  Footstep/paper/train-chug tổng hợp, đã ghi rõ. Stems: narration/foley/memes/
  ambience/music/master_mix.
- Lỗi đã sửa trong vòng: tay khuất sau thân (offset vai ±12px), khuỷu tay gập
  ngược khi đưa đồ (đổi bend -f → f), dealer đứng che đèn (dời x=1300),
  dealer2 hai tay trùng nhau khi giơ (arm_l -2.35 / arm_r -1.85), nhạc câm.

Điểm v4 (rubric 8 hạng mục, trọng số):
| Hạng mục | Điểm | Bằng chứng |
|---|---|---|
| character_consistency | 8.0 | cùng rig/màu 5 shot; trừ nhẹ: Lustig chồng tháp ở f0500 |
| scene_environment | 8.0 | 3 bối cảnh riêng (phố Paris / khách sạn / ga tàu + hoàng hôn) |
| camera_framing_16x9 | 10.0 | evaluator: 1920x1080, cropdetect 1920:1080:0:0 |
| motion_smoothness | 8.0 | motion report 5/5 PASS; SH04 là shot lặng nhất |
| story_hook_twist_payoff | 9.0 | hook 0s, twist 70.2%, payoff cuối |
| voice_narration_timing | 10.0 | evaluator: planned 21.404 = real 21.404 |
| sfx_music_sync | 8.0 | 7 SFX thật + nhạc duck -14.2 dB (RMS đo được) |
| captions_legibility | 9.0 | 64px, 2 dòng, safe title, đọc được mọi frame |
| **Tổng có trọng số** | **8.75** | **PASS (>= 8.0, mọi hạng mục >= 7.0, không hard fail)** |

Ổn định: chạy lại evaluator + kiểm tra motion trên cùng file → camera 10.0,
voice 10.0, 0 errors, motion 5/5 PASS (giữ điểm, xác nhận ổn định).

- File: eiffel_16x9_v4.mp4, 21.42s, 1920x1080, 24 fps, 3,684,989 bytes.
- Drive: mp4 1GHeD4Siibtz2fx2FXLV1DaKjCWk6zaWp — https://drive.google.com/file/d/1GHeD4Siibtz2fx2FXLV1DaKjCWk6zaWp/view
- Evaluation JSON trên Drive: 1r47a-u85d4kesQ-3zzcwGKkjDasXvdXi
- Contact sheet: 1kXMfV0dd_o78pUClrksojLjfE6Fjh05k ; package: 1BNEzI8F8wKXw5Av5m0YawF7fTZhCHTf0
- Evaluation JSON trong workspace: ~/workspace/acceptance_loop/v4/out/eiffel_16x9_v4_evaluation.json
- Lưu ý trung thực: giọng TTS vẫn chưa được nghe kiểm chứng bằng tai (như v3);
  điểm voice 10.0 là điểm timing kỹ thuật (độ dài khớp chính xác), không phải
  điểm nghe giọng.

## Các bản đã upload lên Drive (folder 1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm) — cập nhật
- v1: mp4 11xdWc_kkaAGCVIgfIhHsftTWnnV8_J2K ; eval 1KFYgugOOxobvLX3oDKVOnrXd43Ff5rlS
- v2: mp4 17cjr56lbaWvZEbeKSgjoP7JGwk5JNlyB ; eval 1MZKrkXBxB8vj2XzGCyLUE3oleeaZXUyR
- v3: mp4 1qfKSv6rO0iuaRbxQPYHtZdmOckpuqaeO ; eval 1CQp-MTcGHd0C7ym70k6CFUGVeYRwf_Ot
- v4: mp4 1GHeD4Siibtz2fx2FXLV1DaKjCWk6zaWp ; eval 1r47a-u85d4kesQ-3zzcwGKkjDasXvdXi
