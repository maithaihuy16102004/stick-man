# Facebook Reference Study — "Càng Già Càng Giàu"

Date: 2026-11-14. Shared by Mai as an additional style reference for the
RicksClips loop, with her note: "đây 1 trang tương tự rickclips nhưng
không chất lượng bằng có thể tham khảo" — a page similar to RicksClips
but NOT as good quality; usable as reference only.

## Outcome: identity resolved, content PARTIALLY viewed (live-browser visit 2026-11-14 23:32–23:36 +07)

A live-browser visit (logged out, login dialog dismissed via its
Close button; no sign-in, no likes/comments/shares/follows) DID
reach the page and its Reels tab. The page has only 4 reels in
total and 2 feed posts (the same videos as reels 2 and 4), so 4
distinct videos is the full visible sample. Reels 1–3 would not
play (black "Loading reel" screen); only reel 4 played. Video
durations and narration voice/language could NOT be verified
(player showed 0:00/0:00; audio not capturable). Findings below
are evidence from what was actually seen; the earlier
"content NOT visible" outcome is superseded by this section.

## Verified findings (live browser, 2026-11-14)

- Category: "Personal blog". Followers: "9.9K followers · 35
  following". Cover photo: "TÂM LÝ HỌC TÀI CHÍNH" / "Càng Già
  Càng Giàu" / "Hiểu tâm trí mình trước, rồi mới làm chủ dòng
  tiền.", rising chart labelled 20–60 tuổi. Bio: finance
  literacy — how money works, spending management, avoiding
  financial mistakes, building a wealth mindset.
- Format: "TẠI SAO…?" paradox-question finance hooks, answered
  with a simple stickman story. All on-screen text Vietnamese.
- Characters: minimal 2D stick figures — round white heads with
  a black wedge of hair, thin black limbs, dot/line eyes, plain
  clothes — composited into 3D low-poly rendered rooms and
  street scenes (bookshelves, desks, parking lots).
- On-screen text: large bold yellow/white Vietnamese with black
  outline, plus small white amount labels.
- Camera (as observable): static wide shots with cuts between
  scene setups; no smooth tracking/panning observed.
- The 4 reels:
  1. "TẠI SAO CÓ NHÀ CHO THUÊ, THÁNG NÀO CŨNG NHẬN TIỀN NHƯNG
     VẪN CÓ THỂ LỖ?" — 42K views, 419 reactions, 6 comments,
     43 shares. Thumbnail: stick figure in a kitchen labelled
     "Bếp", money imagery. Did not play.
  2. "CHIẾC Ô TÔ ĐẦU TIÊN – MÓN TÀI SẢN HAY CỖ MÁY HÚT TIỀN?"
     — 5.7K views, 72 reactions, 1 comment, 6 shares; feed
     post dated 1 day ago. Thumbnail: stick figure at a desk
     with lamp and sticky notes. Did not play.
  3. "TẠI SAO CỬA HÀNG ĐÔNG NGHỊT KHÁCH, NHƯNG VẪN BỊ PHÁ SẢN?"
     — 312K views, 4,840 reactions, 54 comments, 479 shares.
     Thumbnail: stick figure with orange cap behind a shop
     counter, menu board, red banner "giờ cao điểm = mất doanh
     thu", price tags 32k / 35k / 25k. Did not play.
  4. "TẠI SAO NGƯỜI LƯƠNG 15 TRIỆU LẠI GIÀU HƠN NGƯỜI LƯƠNG 50
     TRIỆU?" — 1.9M views, 28,741 reactions, 495 comments,
     2,139 shares; feed post dated 3 days ago. PLAYED. Frames
     seen: stick figure holding a green box under "HAI NGUỒN
     TÍCH LŨY RIÊNG" with "Đầu tư 5 triệu/tháng" / "Tiền mặt
     riêng" and teal 3D bar charts; a wide 3D low-poly parking
     lot with cars, buildings and a tiny stick figure; a closer
     motorbike-parking scene with a helmeted stick figure
     labelled "15 TRIỆU/THÁNG".

## Lower-quality markers (specific, as seen)

- Stiff, expressionless stick figures; the same face reused
  across scenes.
- Visible 2D/3D mismatch: flat characters pasted into low-poly
  3D rooms, inconsistent scale (a tiny figure lost in the
  parking-lot wide shot).
- Text-heavy, cluttered frames (reel 3's thumbnail stacks a red
  banner, price tags and a menu board).
- Generic stock-like 3D backgrounds.
- Uneven performance: newest reels 5.7K / 42K views vs one
  viral 1.9M outlier.

## Worth referencing (despite lower quality)

- The paradox-question hook formula ("TẠI SAO…?" + a
  counter-intuitive finance situation).
- The salary-comparison framing ("15 triệu vs 50 triệu").
- The cheap production recipe: one reusable stickman + low-poly
  3D scene + big captioned text — fast, low-effort, but
  visibly cruder than a polished stickman channel. Reference
  for HOOK/TOPIC angles only; do NOT copy the 2D-pasted-into-3D
  staging, the reused expressionless face, or the cluttered
  text stacking.

## Still unverified

- Video durations; narration voice/language; full motion/pacing
  of reels 1–3; any reels beyond the 4 listed; posts older
  than the two feed items (logged-out feed stopped there).

## Resolved identity (verified)

- Page/profile name: **Càng Già Càng Giàu** ("The Older, The Richer")
- URL: https://facebook.com/people/C%C3%A0ng-Gi%C3%A0-C%C3%A0ng-Gi%C3%A0u/61596564955146/
- Profile ID: 61596564955146
- Account type: professional
- Followers: 9,949 (as returned by the page crawl on 2026-11-14)
- Share link supplied by Mai:
  https://www.facebook.com/share/1DqjHWjAV6/?mibextid=wwXIfr
- The link points to the PROFILE itself, not to a specific post/reel
  (the social lookup returned only the profile ID, no caption/media).

## What was tried (all read-only, no login, no contact)

1. `facebook-cli link-sharing decode-url` — FAILED: "facebook connector
   is not connected; reconnect required." The Facebook account is not
   linked in this environment, so no CLI read was possible.
2. `browser.open` on the share link — resolved to the profile stub
   above (name, URL, account type, follower count). No posts, bio,
   videos, or thumbnails were returned.
3. `browser.open` on the resolved profile URL — same 6-line stub only.
4. `social.search` with the exact share link as `post_url` — returned
   only the profile ID; caption, media, counts all empty.
5. `social.search` with authors = "Càng Già Càng Giàu" — 0 results.
6. Four `browser.search` queries (page name + ID, name + "hoạt hình /
   stickman / người que", name + "reel") — returned only OTHER pages
   using the same Vietnamese phrase (zodiac/fortune-telling content);
   nothing authored by profile 61596564955146 was found.

## What could NOT be seen

- Any video, reel, thumbnail, or still from this page.
- Post captions, topics, posting cadence, or engagement per post.
- Character art style, camera vocabulary, caption style, pacing,
  hooks, voice/narration style, or subtitle treatment.
- Whether the page actually posts stickman animation at all.

Consequence: the requested 10–15 evidence-based reference bullets and
do-not-copy points CANNOT be written yet. Writing them from the
lookalike pages would attribute other creators' work to this page.

## Lookalikes found — NOT this page (do not confuse)

Web search for the phrase "càng già càng giàu" is dominated by
unrelated Vietnamese zodiac/fortune content (e.g. Hà Nhung Tử Vi,
Bông Tuyết, Bác sĩ Hoa, Tử Vi Đời Sống) — mostly talking-head or
static-graphic "3 con giáp càng già càng giàu" posts. None of these
is profile 61596564955146, and none is evidence about it. A separate
search also surfaced Vietnamese stickman moral-story pages (Không
Nói Đạo Lý, Lạnh Vcl, Chuyện nhân sinh, Lặng Yêu) — again, different
authors, listed here only because the same queries returned them.
They are NOT this reference and must not be cited as such.

## What to check when the page IS viewable (checklist, not findings)

For whoever runs the live-browser (signed-in) visit or after the
Facebook connector is linked — sample 5–6 recent reels and record:

1. Format: vertical reel or horizontal video? Typical duration?
2. Story shape: one story per video? Hook in the first 3 seconds?
   Twist/ending? First-person or external narrator?
3. Character style: stickman proportions, head ratio, line weight,
   face detail, costume/distinguishing traits per character?
4. Camera: fixed per shot with hard cuts (RicksClips rule) or
   pans/zooms/tracking inside shots?
5. Animation: articulated joints with walk cycles, or static poses
   with camera moves / Ken Burns?
6. Captions/subtitles: on-screen text style, size, position,
   karaoke vs phrase blocks?
7. Voice: Vietnamese TTS/AI voice or human? One voice or per
   character? Music/SFX beds present?
8. Topics: moral/life-lesson stories, true stories, zodiac, other?
9. What reads as LOWER quality than RicksClips (Mai's own verdict):
   inconsistent character identity, stiff poses, cluttered frames,
   noisy captions, flat lighting, weak hooks — with timestamps.
10. What, if anything, is worth referencing despite the lower
    quality (e.g. topic angles for older Vietnamese audiences,
    hook phrasing, episode cadence).

## Recommended next step

- DONE 2026-11-14 23:32–23:36: live-browser visit (logged out)
  sampled all 4 visible reels; findings recorded above. The
  "UNVERIFIED" status is lifted for the page identity, format,
  art style and the 4 listed reels; durations, voice and reels
  1–3 motion stay unverified. A signed-in visit or a direct
  reel link from Mai would be needed to verify those.
- This reference informs HOOK/TOPIC angles only; it must not
  lower the RicksClips bar on character, camera or staging.
