---
name: vebay-viral-air-production
description: Use when staging, validating, or rendering VEBAY V23 aviation megaproject documentaries (Long Thành, Tân Sơn Nhất, Nội Bài, Gia Bình, airport expressways & bridges) to enforce exact airfield/terminal coordinates, Wikimedia URL unwrapping, VNM polygon gating, and metric Big Stats.
---

# VEBAY V23 Viral Aviation & Megaproject Production

## 1. Mandatory Pre-Stage Checks
1. **Unwrap Google-wrapped Wikimedia URLs:** Never pass `https://www.google.com/search?q=...` into `IMAGE_URL` — unwrap to direct `https://upload.wikimedia.org/...` and verify image resolution >= 800px wide.
2. **Exact Airfield & Corridor Coordinates:**
   - **Sân bay Long Thành:** `(107.0785, 10.7755)` (khu nhà ga hoa sen & đường băng số 1, Đồng Nai).
   - **Sân bay Tân Sơn Nhất:** `(106.6519, 10.8188)` (Tân Bình, TP.HCM).
   - **Nút giao An Phú / Cao tốc TP.HCM – Long Thành:** `(106.7540, 10.7935)` / `(106.8200, 10.8050)`.
   - **Sân bay quốc tế Gia Bình (Bắc Ninh):** `(106.1920, 21.0580)`.
   - **Sân bay quốc tế Nội Bài (Hà Nội):** `(105.8067, 21.2212)`.
   - **Cầu vượt sông Đuống / Nút giao Ninh Hiệp:** `(105.9445, 21.0840)` / `(105.9480, 21.1020)`.
3. **Vietnam Map & Hoàng Sa / Trường Sa Rule:**
   - Only enable `VNM` polygon + **Quần đảo Hoàng Sa (Việt Nam) & Quần đảo Trường Sa (Việt Nam)** on regional/macro shots (`SHOT_07` / `Toàn cảnh Việt Nam`), NEVER on tight airfield/runway close-ups (`SHOT_01..06, 08`).
4. **Voice & Audio Lock:**
   - Always render via `build_episode.py --preset vebay_signature --profile D` with locked owner voice (`Phất Bậy` / `owner_cloned_v3turbo` / `v23_2_multipref_presence_pause`).
   - Verify `-15.5 <= LUFS <= -12.5` and `TP <= -1.15 dBTP`.
5. **Drive Upload Target:**
   - Upload completed batches directly to `Draft video` (`1__WSlg21KsTiq3ELrXcSWGm3cYRyqsag`) in dedicated subfolders with rate-limit retry backoff and byte-size verification.
