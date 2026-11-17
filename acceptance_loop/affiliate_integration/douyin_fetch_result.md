# Douyin fetch result — AI Affiliate Studio integration

## Outcome: FAILED (yt-dlp: Unsupported URL — no file downloaded)

- Date: 2026-11-12 09:59:47 +07 (2026-11-12T02:59:47Z)
- Worker: fetch-only worker, yt-dlp CLI only, per parent task.
- No video file was downloaded. No file exists in `douyin_source/`.
- No retry was performed: the failure is `ERROR: Unsupported URL` (deterministic extractor mismatch, not a transient-looking error), so the single user-agent retry allowed only for transient-looking errors did not apply.
- No alternative methods were attempted: no cookies, no credential tricks, no browser automation, no unofficial mirrors, no third-party download sites, no alternate URL forms.

## Video requested

- URL: https://so.douyin.com/video/detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msite&search_entrance=aweme_top_bar&traffic_source=ZY1114&original_source=1&in_tfs=OS1&in_ogs=1&group_id=7698375090295314417&author_id=7651944253896262705&enter_from=general_search
- aweme_id: 7698375090295314417
- author_id: 7651944253896262705
- Authorization: SELLER_AUTHORIZED, confirmed by Mai on 2026-11-12 09:34 ("Người bán đã cho phép mình dùng") — this specific video is authorized for this test.
- Intended destination: `~/workspace/acceptance_loop/affiliate_integration/douyin_source/douyin_7698375090295314417.%(ext)s` (directory exists, empty)

## Tool

- Binary: `/home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp` (exact binary specified in the task)
- Version: 2026.10.26 (verified via `yt-dlp --version` before the attempt)

## Exact command executed (single attempt)

Working directory: `~/workspace/acceptance_loop/affiliate_integration/douyin_source/`

```
 /home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp --no-playlist --no-warnings -o 'douyin_7698375090295314417.%(ext)s' 'https://so.douyin.com/video/detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msite&search_entrance=aweme_top_bar&traffic_source=ZY1114&original_source=1&in_tfs=OS1&in_ogs=1&group_id=7698375090295314417&author_id=7651944253896262705&enter_from=general_search'
```

## Full output (stdout + stderr combined, verbatim)

```
[generic] Extracting URL: https://so.douyin.com/video/detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msit..._from=general_search
[generic] detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msite&search_entrance=aweme_top_bar&traffic_source=ZY1114&original_source=1&in_tfs=OS1&in_ogs=1&group_id=7698375090295314417&author_id=7651944253896262705&enter_from=general_search: Downloading webpage
[generic] detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msite&search_entrance=aweme_top_bar&traffic_source=ZY1114&original_source=1&in_tfs=OS1&in_ogs=1&group_id=7698375090295314417&author_id=7651944253896262705&enter_from=general_search: Extracting information
ERROR: Unsupported URL: https://so.douyin.com/video/detail?aweme_id=7698375090295314417&awemeType=0&X-TT-ENV=ppe_mid_msite&search_entrance=aweme_top_bar&traffic_source=ZY1114&original_source=1&in_tfs=OS1&in_ogs=1&group_id=7698375090295314417&author_id=7651944253896262705&enter_from=general_search
YTDLP_EXIT_CODE=1
```

## Failure summary

- Exit code: 1
- Error: `ERROR: Unsupported URL: <the share URL above>`
- yt-dlp handled the URL with the `generic` extractor (not a Douyin extractor): it downloaded the webpage and extracted information, then rejected the URL as unsupported. No media formats were listed and no download started.
- Directory listing after the attempt: empty (`total 0`, no files).
- No SHA-256 / ffprobe metadata: no file was downloaded.
- No retry, per the task rule (retry only on a transient-looking error; this error is deterministic).

## Files

- This result file: `~/workspace/acceptance_loop/affiliate_integration/douyin_fetch_result.md`
- Download directory (empty): `~/workspace/acceptance_loop/affiliate_integration/douyin_source/`
- No video file, no partial file, no other files created by this worker.

## Second attempt (coordinator, canonical URL form) — FAILED, cookies required

- Date: 2026-11-12 ~10:00 +07. Same yt-dlp binary (2026.10.26), same rules: plain CLI, no cookies, no credentials, no mirrors. The only change: the canonical Douyin video URL for the same video, which yt-dlp's Douyin extractor supports (the share URL above is not a supported form).
- Command (working directory `~/workspace/acceptance_loop/affiliate_integration/douyin_source/`):
```
 /home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp --no-playlist --no-warnings -o 'douyin_7698375090295314417.%(ext)s' 'https://www.douyin.com/video/7698375090295314417'
```
- Full output (verbatim):
```
[Douyin] Extracting URL: https://www.douyin.com/video/7698375090295314417
[Douyin] 7698375090295314417: Downloading web detail JSON
ERROR: [Douyin] 7698375090295314417: Fresh cookies (not necessarily logged in) are needed
```
- Exit code: 1. Directory still empty. No file downloaded.
- Conclusion: yt-dlp cannot fetch this video from this environment without cookies, and supplying cookies is explicitly forbidden by the task. FETCH STOPPED. The remaining routes are (a) a live-browser fetch arranged by ATLAS, or (b) Mai supplying the video file directly. No further fetch attempts were made.
