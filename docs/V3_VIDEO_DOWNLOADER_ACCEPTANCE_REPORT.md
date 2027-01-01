# V3 Video Downloader Acceptance Report

## Approved URL
- Env var `SNPRO_TEST_VIDEO_URL` was not visible in this shell session.
- Used explicitly authorized candidate from mission: `https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4` (MDN CC0 sample).
- HEAD check: HTTP 200, `video/mp4`, Content-Length 1128375.

## Execution
- Ran actual `task_download_video.run(job_id, url, 'video', out_dir)` in isolated temp SQLite app context (no Celery worker).
- yt-dlp version: `2026.08.30.232658`.
- Result: job success, message `Done`.

## Output validation
- File: `qa-screenshots/v3/release-closure/tool-outputs/video_downloader_flower.mp4`
- Size: 1,128,375 bytes
- ffprobe: mp4/mov, duration 5.055s, bit_rate 1785756, video h264 960x540, audio aac 48000Hz stereo
- ffmpeg full decode: exit 0

## Limitation
- This verifies direct media URL / generic download path only. It does not prove all site-specific extractors (YouTube/TED/etc.) or authenticated/paywalled/DRM flows.

## Status
**REAL_LOCAL_PASS** for approved direct CC0 URL.
