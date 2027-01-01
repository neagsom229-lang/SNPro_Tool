# SNPro V3 Tool Execution Matrix

Date: 2027-01-01 (local workspace audit)
Branch: `feature/snpro-v3-workspace` (HEAD `dcf45a0`)

## Status legend
- **PASS**: verified by actual test/run evidence.
- **FAIL**: executed/checked and failed.
- **BLOCKED**: cannot execute due to missing dependency/service/credential/model.
- **NOT VERIFIED**: not executed in this pass (no fake result).

## Environment (checked)
- FFmpeg: present
- FFprobe: present
- Redis ping: OK (`redis_ping ok`)
- Celery broker/backend env vars: set
- Celery worker activity: NOT fully verified
- OPENAI_API_KEY: not set
- GOOGLE_API_KEY: not set
- ELEVENLABS_API_KEY: set (value not recorded)

## Matrix

| # | Tool | Slug | A. Page render | B. Form contract (form+CSRF) | C. Real backend execution | D. Output validation | Evidence / blocker |
|---|---|---|---|---|---|---|---|
| 1 | Video Downloader | video-downloader | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. Execution not run; depends on yt-dlp/network/runtime/worker path. |
| 2 | Speech to Text | speech-to-text | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. STT/worker/model deps not executed end-to-end. |
| 3 | Video to Frames | video-to-frames | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. ffmpeg present but full job pipeline not executed. |
| 4 | PDF to Word | pdf-to-word | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. Local libs likely present; end-to-end not executed. |
| 5 | Images to Video | images-to-video | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. Media pipeline not executed end-to-end. |
| 6 | QR Code Generator | qr-code | PASS | PASS | PASS | PASS | GET 200 + form+CSRF. Real local POST created job; job reached `success`; `result_path` present (test client run, cleaned up). |
| 7 | Text to Speech | text-to-speech | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. May use external TTS service; not executed. |
| 8 | AI Background Remover | background-remover | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. AI/model dependency not executed. |
| 9 | AI Background Replacer | background-replacer | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. AI/model dependency not executed. |
| 10 | Photo Repair | photo-repair | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. AI/model dependency not executed. |
| 11 | Remove / Replace Audio | audio-remover | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. ffmpeg present but job pipeline not executed. |
| 12 | Video Enhancer | video-enhancer | PASS | PASS | BLOCKED | NOT VERIFIED | GET 200 + form+CSRF. Heavy AI/video pipeline; worker/model/runtime not verified for safe execution. |
| 13 | Speech Translator | speech-translator | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. STT+translation+TTS deps not executed. |
| 14 | Combine to PDF | combine-pdf | PASS | PASS | NOT VERIFIED | NOT VERIFIED | GET 200 + form+CSRF. Combine PDF reorder regression test passed; full end-to-end output not executed in this pass. |
| 15 | Video Speech Translator | video-speech-translator | PASS | PASS | BLOCKED | NOT VERIFIED | GET 200 + form+CSRF. Heavy pipeline/external services/worker not verified. |
| 16 | Auto-Edit Video | auto-edit-video | PASS | PASS | BLOCKED | NOT VERIFIED | GET 200 + form+CSRF. Heavy AI editing pipeline/worker/model not verified. |

## Notes
- Page/contract checks were performed with authenticated Flask test client against real routes.
- QR Code execution was real local execution (no external API). No expensive GPU/model/external-billable jobs were run.
- "PASS" is not claimed for blocked/unexecuted tools.
