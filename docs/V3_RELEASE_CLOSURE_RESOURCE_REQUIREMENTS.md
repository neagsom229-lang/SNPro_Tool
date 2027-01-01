# V3 Release Closure — Resource Requirements (8 blocked tools)

| Tool | Missing resource | Source/provider | Offline alternative in codebase? | Local install possible? | Size/license/cost | Auth needed | Exact next action |
|---|---|---|---|---|---|---|---|
| Video Downloader | Network access + remote media URL | yt-dlp / remote hosts | No (by nature) | n/a | Network/bandwidth; respect content rights | User-approved test URL/policy | Provide approved URL and network permission; run isolated download test |
| Text to Speech | gTTS network OR ElevenLabs API | Google gTTS / ElevenLabs | No local TTS engine found in code | No (without adding engine) | ElevenLabs may be billable; gTTS needs internet | API key + billing approval for ElevenLabs, or network permission for gTTS | Authorize one provider; test in isolated env |
| AI Background Remover | rembg u2net model cache (not present) OR Replicate API | rembg/u2net / Replicate | Local path exists (rembg) but model missing | Possible if model file provided/cached locally | Model size varies (tens-hundreds MB); check rembg/u2net license before use | Permission to download/cache model, or provide local model file | Place approved u2net model in cache; rerun real test |
| AI Background Replacer | Same as BG remover (depends on rembg cutout) | same | Partial (compositing local) but cutout needs rembg model | same | same | same | Unblock BG remover model first |
| Photo Repair | Optional Replicate Real-ESRGAN; local OpenCV pipeline exists | OpenCV local / Replicate | **Yes — local pipeline executed PASS** | Already local | n/a | none for local | Real local PASS completed; AI upscale remains optional/blocked |
| Video Enhancer | Optional Replicate upscale/interpolate; local ffmpeg path exists | ffmpeg local / Replicate | **Yes — local ffmpeg path executed PASS** | Already local | n/a | none for local | Real local PASS completed; AI upscale remains optional/blocked |
| Speech Translator | Translation network/API + TTS network/API (Whisper local cached) | googletrans/deepl + gTTS/ElevenLabs | Partial (Whisper local OK) | No offline translator/TTS in code | API/network; possible cost | API keys/network permission | Authorize translator+TTS provider; test isolated |
| Video Speech Translator | Same as Speech Translator + ffmpeg local | same | Partial | same | same | same | Same as Speech Translator |

## Summary
- Real local PASS now (10): QR, Combine PDF, PDF to Word, Video to Frames, Images to Video, Audio Remover, Speech to Text, Auto-Edit Video, Photo Repair (local pipeline), Video Enhancer (local ffmpeg).
- Still blocked for real external/model execution (6): Video Downloader, Text to Speech, BG Remover, BG Replacer, Speech Translator, Video Speech Translator.
- No secrets requested/exposed. No downloads performed.