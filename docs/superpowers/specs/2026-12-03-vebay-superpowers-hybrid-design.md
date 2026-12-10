# VEBAY Studio — Superpowers Hybrid Operating Policy

## Intent

Áp dụng Superpowers nhất quán cho toàn bộ VEBAY Studio, không sửa riêng từng
episode và không biến skill thành một renderer mới. Mục tiêu là mọi thay đổi
pipeline đều có thiết kế, kế hoạch, kiểm thử và QA video trước khi bàn giao.

## Goals

- Dùng plugin Superpowers toàn cục khi làm việc trong Codex.
- Giữ bản vendored trong `.codex-plugin/` để repo vẫn có workflow khi đổi tài khoản.
- Áp dụng cùng một quy trình cho frontend, backend, engine, assets và render.
- Bảo vệ các thay đổi hiện tại; không reset, xóa hoặc thay thế mã đang có.
- Bắt buộc xác minh pipeline và media thực tế trước mọi tuyên bố hoàn tất.

## Non-goals

- Không viết lại renderer, frontend, backend hoặc TTS chỉ để cài Superpowers.
- Không hardcode episode, quốc gia, animation hay asset vào policy.
- Không tự động commit, push, upload hoặc publish.

## Anti-goals

- Không báo PASS chỉ dựa trên unit test nếu chưa kiểm tra output video.
- Không fallback âm thầm sang renderer cũ khi pipeline chính lỗi.
- Không coi bản kế hoạch của AI là đã thực thi nếu chưa có bằng chứng từ log,
  `ffprobe` và frame representative.

## Approaches considered

1. **Plugin-only:** đơn giản nhưng phụ thuộc tài khoản Codex, không đủ bền khi
   đổi account.
2. **Repo-only:** bền trong repo nhưng không áp dụng được cho các phiên Codex
   ngoài repo.
3. **Hybrid (được chọn):** plugin toàn cục + bản vendored + policy repo-level.
   Đây là lựa chọn cân bằng, không thay đổi công nghệ dựng hiện tại.

## Operating policy

Mọi thay đổi có hành vi mới đi theo chuỗi:

`brainstorming → design approval → writing-plans → TDD/implementation →
technical tests → render smoke/preview → ffprobe + frame/audio QA → review`

Bug phải bắt đầu bằng systematic debugging. Hoàn tất phải qua verification-
before-completion. Các task độc lập chỉ tách agent khi có lợi và không chia sẻ
trạng thái gây xung đột.

## Integration points

- `.codex-plugin/plugin.json` và `.codex-plugin/skills/` là bản vendored.
- `AGENTS.md` sẽ bổ sung policy vận hành, không thay đổi các ràng buộc media
  hiện có.
- Các script kiểm tra hiện hữu được tái sử dụng; không tạo renderer benchmark
  mới.

## Acceptance

Policy được xem là áp dụng xong khi:

1. Policy xuất hiện ở cấp repo và không mâu thuẫn với AGENTS hiện tại.
2. Có kiểm tra tự động xác nhận các skill vendored tồn tại.
3. Có smoke check pipeline không render episode mới và không sửa asset hiện tại.
4. Báo cáo phân biệt rõ test kỹ thuật, preview video và artistic review.

