# V3 Phase 0.5 — Tool Workflow Matrix (Read-Only Audit)

Date: 2027-01-01 (local workspace audit)
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`
Scope: static/source verification only. No app code changed. No production DB/Redis/external AI/billable calls executed in this phase.

## Status legend
- SOURCE_VERIFIED: registry/route/template/handler code inspected.
- ROUTE_VERIFIED: Flask route decorator/path exists in source.
- TEMPLATE_VERIFIED: template file exists.
- TEST_VERIFIED: relevant automated tests exist in tree (not re-run in this phase unless stated elsewhere).
- EXECUTION_VERIFIED: real end-to-end execution observed in this workspace evidence.
- OUTPUT_VERIFIED: real output artifact/result validated.
- BLOCKED: cannot verify safely/without external dependency.
- UNKNOWN: not proven by inspected evidence.

## Registry source
- `app/main/routes.py` defines `TOOLS` (16 entries), `TOOL_META`, category/job-name/benefit maps.
- `app/tools/routes.py` imports `TOOLS` from `app.main.routes` and implements tool/job routes.

## 16-tool matrix

| # | Tool | Slug | Job tool name | Category | Endpoint (source) | Template | Processing model (source) | Auth/ownership (source) | Tests present | Verification status |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Video Downloader | `video-downloader` | `video_download` | Video | `GET/POST /tools/video-downloader` (`app/tools/routes.py:413`) | `tools/video_downloader.html` | Background task via Celery task path (see routes/tasks); progress via job/SSE model | `@login_required` route; job routes user-scoped checks (`job_view/status/events/download/preview/cancel/delete`) | `tests/test_tools_e2e.py` (mocked), route/page tests | SOURCE_VERIFIED, ROUTE_VERIFIED, TEMPLATE_VERIFIED, TEST_VERIFIED; EXECUTION_VERIFIED=BLOCKED (needs network/yt-dlp source), OUTPUT_VERIFIED=BLOCKED |
| 2 | Speech to Text | `speech-to-text` | `speech_to_text` | Audio | `GET/POST /tools/speech-to-text` (439) | `tools/speech_to_text.html` | Background/AI transcription task (Whisper path in tasks) | login + user-scoped job access | `test_tools_e2e.py` (mocked transcribe) | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec/output BLOCKED (model/runtime) |
| 3 | Video to Frames | `video-to-frames` | `video_to_frames` | Video | `GET/POST /tools/video-to-frames` (473) | `tools/video_to_frames.html` | Background job, ffmpeg/frame extraction | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; EXECUTION_VERIFIED=NOT RUN in this phase |
| 4 | PDF to Word | `pdf-to-word` | `pdf_to_word` | Document | `GET/POST /tools/pdf-to-word` (517) | `tools/pdf_to_word.html` | Background conversion task | login + ownership | `test_tools_e2e.py`, validation tests | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; EXECUTION_VERIFIED=NOT RUN |
| 5 | Images to Video | `images-to-video` | `images_to_video` | Video | `GET/POST /tools/images-to-video` (549) | `tools/images_to_video.html` | Background task (optional AI/voiceover/captions metadata in registry) | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED (heavy/media deps) |
| 6 | QR Code Generator | `qr-code` | `qr_code` | Document | `GET/POST /tools/qr-code` (620) | `tools/qr_code.html` | Local generation (qrcode/PIL), result stored as job/output | login + ownership | `test_tools_e2e.py` (`test_qr_code` passed in targeted run) | SOURCE/ROUTE/TEMPLATE/TEST/EXECUTION/OUTPUT_VERIFIED (local targeted e2e) |
| 7 | Text to Speech | `text-to-speech` | `text_to_speech` | Audio | `GET/POST /tools/text-to-speech` (660) | `tools/text_to_speech.html` | gTTS/ElevenLabs paths (source says gTTS/AI option) | login + ownership | `test_tools_e2e.py` (mocked gTTS passed) | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real external/provider exec BLOCKED |
| 8 | AI Background Remover | `background-remover` | `background_remover` | Image | `GET/POST /tools/background-remover` (715) | `tools/background_remover.html` | Background image processing (rembg/on-device model path) | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED (model/runtime) |
| 9 | AI Background Replacer | `background-replacer` | `background_replacer` | Image | `GET/POST /tools/background-replacer` (745) | `tools/background_replacer.html` | Background replace/composite task | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED |
| 10 | Photo Repair | `photo-repair` | `photo_repair` | Image | `GET/POST /tools/photo-repair` (783) | `tools/photo_repair.html` | Image repair/restore task (optional Real-ESRGAN) | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED (heavy model) |
| 11 | Audio Remover | `audio-remover` | `audio_remover` | Audio | `GET/POST /tools/audio-remover` (813) | `tools/audio_remover.html` | ffmpeg/media task | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; EXECUTION_VERIFIED=NOT RUN in this phase |
| 12 | Video Enhancer | `video-enhancer` | `video_enhancer` | Video | `GET/POST /tools/video-enhancer` (858) | `tools/video_enhancer.html` | Background ffmpeg/AI enhancement task | login + ownership | `test_tools_e2e.py` | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED (heavy) |
| 13 | Speech Translator | `speech-translator` | `speech-translator` | Audio | `GET/POST /tools/speech-translator` (906), status `GET /tools/speech-translator/status/<job_id>` (962) | `tools/speech_translator.html` | Background AI translation pipeline (Whisper/translate/TTS) | login + ownership | `test_tools_e2e.py` (mocked) | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED |
| 14 | Combine to PDF | `combine-pdf` | `combine_pdf` | Document | `GET/POST /tools/combine-pdf` (1489) | `tools/combine_pdf.html` | File merge to PDF task | login + ownership | `test_tools_e2e.py` (passed targeted) | SOURCE/ROUTE/TEMPLATE/TEST/EXECUTION/OUTPUT_VERIFIED (local targeted e2e) |
| 15 | Video Speech Translator | `video-speech-translator` | `video_speech_translator` | Video | `GET/POST /tools/video-speech-translator` (1554) | `tools/video_speech_translator.html` | Background AI dub/subtitle task | login + ownership | `test_tools_e2e.py` (mocked) | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED |
| 16 | Auto-Edit Video | `auto-edit-video` | `auto_edit_video` | Video | `GET/POST /tools/auto-edit-video` (1666) | `tools/auto_edit_video.html` | Background AI edit task (Whisper captions etc.) | login + ownership | e2e coverage exists in tree | SOURCE/ROUTE/TEMPLATE/TEST_VERIFIED; real exec BLOCKED |

## Shared job/workflow routes (source)
- Job detail: `GET /tools/job/<id>` (`routes.py:1048`)
- Job status JSON: `GET /tools/job/<id>/status.json` (`1083`)
- Job events SSE: `GET /tools/job/<id>/events` (`1116`)
- Job download: `GET /tools/job/<id>/download` (`1211`)
- Job preview: `GET /tools/job/<id>/preview` (`1240`)
- Job subtitles: `GET /tools/job/<id>/subtitles` (`1611`)
- Active jobs: `GET /tools/active` (`1262`)
- History: `GET /tools/history` (`1306`)
- Job delete/cancel: `POST /tools/job/<id>/delete`/`cancel` (`1334`,`1442`)
- Generic tool slug page: `GET /tools/<slug>` (`1474`)

## Verification summary
- 16/16 tools have registry entries, source routes, and templates.
- 2/16 have local targeted execution/output evidence in this workspace (QR Code, Combine to PDF). Others are test-covered/mocked or blocked by external/runtime/heavy deps.
- No external AI/billable/network production jobs executed in this phase.
