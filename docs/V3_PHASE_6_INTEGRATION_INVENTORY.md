# V3 Phase 6 — Integration Inventory

| Integration | Evidence in codebase | Credentials/network | Risk | Local boundary test | Live test |
|---|---|---|---|---|---|
| Redis/Celery broker | `CELERY_BROKER_URL`, celery tasks, admin redis ping | Redis URL/network | shared/prod connection risk | Isolated tests use memory:// | NOT TESTED |
| SMTP/email | auth email flows/config | SMTP creds | real email risk | NOT TESTED (no real SMTP) | BLOCKED |
| Google OAuth | OAuth routes/config flags | OAuth creds | account/provider risk | Config-gated UI only | BLOCKED |
| YouTube/yt-dlp download | video downloader tool | external network | external dependency | NOT TESTED | BLOCKED |
| gTTS/TTS providers | tts tool | network/provider | external dependency/cost | mocked tests only | BLOCKED |
| AI models (whisper/rembg/Gemini/ElevenLabs etc.) | tool pipelines | models/keys | cost/heavy deps | NOT TESTED | BLOCKED |

No secrets exposed. No live calls made.